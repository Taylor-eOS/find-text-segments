import os
import json

FIELD_NAME = 'writings_path'
SETTINGS_FILE = 'settings_file'
MAX_SEGMENT_LINES = 100
DEDUP_CHARS = 80
_state = {
    SETTINGS_FILE: '.script_settings.json',
    FIELD_NAME: ''
}

def _prompt_and_save_path():
    user_path = input("Settings file or entry not found. Enter default path: ").strip()
    try:
        with open(_state[SETTINGS_FILE], 'r') as f:
            settings_data = json.load(f)
    except (json.JSONDecodeError, FileNotFoundError):
        settings_data = {}
    settings_data[FIELD_NAME] = user_path
    with open(_state[SETTINGS_FILE], 'w') as f:
        json.dump(settings_data, f, indent=2)
    _state[FIELD_NAME] = user_path

def load_writings_path():
    if not os.path.exists(_state[SETTINGS_FILE]):
        _prompt_and_save_path()
        return
    with open(_state[SETTINGS_FILE], 'r') as f:
        try:
            settings_data = json.load(f)
            _state[FIELD_NAME] = settings_data.get(FIELD_NAME, '')
        except json.JSONDecodeError:
            _state[FIELD_NAME] = ''
    if not _state[FIELD_NAME]:
        _prompt_and_save_path()

def get_yes_no(prompt, default=False):
    resp = input(f"{prompt} [{'Y/n' if default else 'y/N'}]: ").strip().lower()
    if not resp:
        return default
    return resp in ('y', 'yes')

def sanitize_filename(term):
    term = term.lower().strip()
    out_chars = []
    prev_underscore = False
    for c in term:
        if c.isalnum():
            out_chars.append(c)
            prev_underscore = False
        elif c in ' _-':
            if not prev_underscore:
                out_chars.append('_')
                prev_underscore = True
        else:
            continue
    name = ''.join(out_chars).strip('_')
    return name or "search"

def truncate_segment(segment, max_lines):
    if max_lines is None:
        return segment
    lines = segment.split('\n')
    if len(lines) <= max_lines + 1:
        return segment
    return '\n'.join(lines[:max_lines + 1])

def get_mtime(file_path):
    try:
        return os.path.getmtime(file_path)
    except OSError:
        return 0

def list_text_files(main_folder):
    file_paths = []
    for dir_path, _, filenames in os.walk(main_folder):
        for filename in filenames:
            if filename.lower().endswith('.txt'):
                file_paths.append(os.path.join(dir_path, filename))
    return sorted(file_paths, key=get_mtime)

def read_file(file_path):
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read().strip()
    except Exception as e:
        print(f"Warning: could not read {file_path}, skipping. Error: {e}")
        return None

def split_segments(content):
    raw_parts = content.replace('\n\n', '\n---\n').split('---')
    return [part.strip() for part in raw_parts if part.strip()]

def segment_is_wanted(segment, search_terms, include_assistant, include_user):
    segment_lower = segment.lower()
    if not all(term in segment_lower for term in search_terms):
        return False
    if segment_lower.startswith('assistant:') and not include_assistant:
        return False
    if segment_lower.startswith('user:') and not include_user:
        return False
    return True

def segment_dedup_key(segment):
    segment_lower = segment.lower()
    for prefix in ('user:', 'assistant:'):
        if segment_lower.startswith(prefix):
            segment = segment[len(prefix):]
            break
    return segment.strip()[:DEDUP_CHARS]

def default_output_path(first_term):
    desktop_dir = os.path.join(os.path.expanduser('~'), 'Desktop')
    os.makedirs(desktop_dir, exist_ok=True)
    return os.path.join(desktop_dir, sanitize_filename(first_term) + "_segments.txt")

def write_segments(found_segments, output_file):
    try:
        with open(output_file, 'w', encoding='utf-8') as out:
            out.write('\n\n'.join(found_segments))
    except Exception as e:
        print(f"Error writing file {output_file}: {e}")
        return False
    return True

def collect_matching_segments(main_folder=None, output_file=None):
    raw_input = input("Enter AND search strings (comma-separated): ").strip()
    if main_folder is None:
        main_folder = input("Where to search? (default): ").strip() or _state[FIELD_NAME]
    if not raw_input:
        print("No search string given.")
        return
    search_terms = [term.strip().lower() for term in raw_input.split(',') if term.strip()]
    if not search_terms:
        print("No valid search terms found.")
        return
    include_user = get_yes_no("Include User segments?", True)
    include_assistant = get_yes_no("Include Assistant segments?", True)
    if not os.path.isdir(main_folder):
        print(f"Main folder not found: {main_folder}")
        return
    output_file = output_file or default_output_path(search_terms[0])
    seen_segments = set()
    found_segments = []
    for file_path in list_text_files(main_folder):
        content = read_file(file_path)
        if content is None:
            continue
        for segment in split_segments(content):
            if not segment_is_wanted(segment, search_terms, include_assistant, include_user):
                continue
            key = segment_dedup_key(segment)
            if key in seen_segments:
                continue
            seen_segments.add(key)
            found_segments.append(truncate_segment(segment, MAX_SEGMENT_LINES))
    if not found_segments:
        print(f"No segments found containing all of: {', '.join(search_terms)}")
        return
    if write_segments(found_segments, output_file):
        print(f"Found {len(found_segments)} unique matching segments.")
        print(f"Results written to {output_file}")

if __name__ == '__main__':
    load_writings_path()
    collect_matching_segments()
