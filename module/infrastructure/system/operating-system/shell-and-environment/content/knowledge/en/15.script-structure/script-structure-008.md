# Validating Input Conditions and Required Tools

## 1. Why Must a Script Check Conditions Before Processing?

A script may run properly on the author's machine yet fail when deployed to a server, CI/CD, or a teammate's computer: missing `git` or `curl`; missing environment variables; invoked with the wrong number of arguments; unreadable source file; or accidentally overwriting critical data. Discovering an error only after writing files or altering configuration makes recovery far more complex.

In the **Script Structure** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module, this lesson focuses on **validating input conditions and required tools** (*preflight validation*). It bridges shell fundamentals, paths, quoting, environment variables, pipelines, and exit codes with **safe, easily verifiable** task automation across Bash, PowerShell, and CMD.

After this lesson, you will be able to:

1. Define an **input contract**: required parameters, optional flags, data types, paths, permissions, and environment variables.
2. Detect missing tools with `command -v` (POSIX sh/Bash) or `Get-Command` (PowerShell), while understanding `PATH` effects.
3. Check conditions **before operations with side effects**, while still handling actual runtime errors when using resources.
4. Write error messages to **stderr**, return stable exit codes, and distinguish usage errors from operational failures.
5. Write a complete Bash script with `--help`, argument parsing, file/tool checks, and temporary output handling.
6. Apply similar ideas to PowerShell and CMD batch without copying syntax across incompatible shells.

### Motivating Scenario

```bash
# NOT a pattern to use in production:
sed 's/ERROR/WARN/g' "$1" > "$2"
```

This single line contains numerous hidden assumptions: `$1` and `$2` were supplied; `sed` is in PATH; the source file is readable; destination differs from source; output path is valid; and errors are handled. In particular, if `$1` and `$2` point to the same file, `>` redirection can **truncate the file before `sed` reads it**.

The goal of preflight checks is not to "guarantee nothing will ever fail," but to **catch identifiable bad conditions early** and handle runtime errors properly during execution.

## 2. Where Does Preflight Fit in Script Structure?

A common layout:

```mermaid
flowchart TD
    A["Start script"] --> B["Handle --help and parse arguments"]
    B --> C{"Input contract valid?"}
    C -->|"No"| X["Message on stderr + exit code"]
    C -->|"Yes"| D["Check environment, PATH, and tools"]
    D --> E{"Ready to run?"}
    E -->|"No"| X
    E -->|"Yes"| F["Check resources and create temp workspace"]
    F --> G["Execute main operation"]
    G --> H{"Exit code and postconditions met?"}
    H -->|"No"| I["Clean temp, report error, return proper code"]
    H -->|"Yes"| J["Write/rename result, clean temp, finish"]
```

| Stage | What to Verify | Examples |
|---|---|---|
| CLI interface | Sufficient arguments, no unknown flags, valid values | `--input file --output file` |
| Environment | Right shell, required env vars, configuration | `APP_MODE`, `PATH` |
| Dependencies | Tools exist, run, and support needed features | `sed`, `git` |
| Resources | Paths, file types, permissions, disk/quota if needed | `-f`, `-r`, destination folder |
| Main operation | Command succeeds per program policy | Exit code and stderr |
| Post-check | Output content is valid, not just code 0 | Valid structure, checksum, record count |

**Order matters:** process `--help` before requiring input files or heavy tools; detect argument errors before opening/truncating outputs; create temp files only after easy checks pass.

## 3. Define the Input Contract Before Writing Statements

Document clearly in docs or the script's `usage` section:

- **Required:** arguments that cannot be omitted, e.g., `--input` and `--output`.
- **Optional:** flags with defaults, e.g., `--mode strict` or `--dry-run`.
- **Types and domains:** integers in range, enumerated strings, permitted URL formats.
- **Cross-parameter rules:** whether input and output may be identical; whether two flags must appear together.
- **System constraints:** minimum tools, network config, working directory, and shell version.
- **Exit codes:** `0` only upon completion; non-zero codes documented for humans and orchestrators.

Example contract for a text-processing tool:

```text
Usage: transform.sh --input FILE --output FILE

--input  Path to existing, readable text file
--output Destination path; parent directory must exist
--help   Print help and exit with code 0

Requirements: Bash, sed, mktemp, and file utilities used in the script.
Input and output must not be the same file.
```

Users must know **what is checked** and **what is not guaranteed**. For instance, checking write permission in preflight is only a point-in-time snapshot; the filesystem can change immediately afterward.

## 4. Checking Argument Count and Values in POSIX sh / Bash

### 4.1. Positional Parameters: `$#`, `$1`, `$2`, and `"$@"`

Minimal example accepting **exactly two arguments**:

```sh
#!/bin/sh

usage() {
    printf 'Cách dùng: %s INPUT OUTPUT\n' "$0" >&2
}

if [ "$#" -ne 2 ]; then
    usage
    exit 2
fi

input=$1
output=$2

if [ -z "$input" ] || [ -z "$output" ]; then
    printf 'INPUT và OUTPUT không được rỗng\n' >&2
    exit 2
fi

printf 'Nguồn: <%s>; đích: <%s>\n' "$input" "$output"
```

Where:

| Expression | Meaning |
|---|---|
| `$#` | Number of positional arguments passed |
| `$1`, `$2` | Values of first and second arguments |
| `"$@"` | Preserves each argument's boundary, including spaces |
| `"$*"` | When quoted, joins arguments into one string using the first character of IFS |
| `shift` | Discards the first argument to process remaining arguments |

**Quoting is critical:** `"$input"` keeps a path like `./bao cao thang 12.txt` as **one argument**. Never use `$*` or join `"$@"` into a single string and run `eval` to "re-run" the command.

### 4.2. Optional Arguments with `getopts`

POSIX sh supports the `getopts` builtin for **short** flags such as `-i`, `-o`:

```sh
#!/bin/sh

input=
output=

while getopts ':i:o:h' opt; do
    case "$opt" in
        i) input=$OPTARG ;;
        o) output=$OPTARG ;;
        h) printf 'Dùng: %s -i INPUT -o OUTPUT\n' "$0"; exit 0 ;;
        :) printf 'Thiếu giá trị cho -%s\n' "$OPTARG" >&2; exit 2 ;;
        ?) printf 'Tùy chọn không hợp lệ: -%s\n' "$OPTARG" >&2; exit 2 ;;
    esac
done

shift "$((OPTIND - 1))"

if [ "$#" -ne 0 ] || [ -z "$input" ] || [ -z "$output" ]; then
    printf 'Cần -i INPUT và -o OUTPUT, không nhận đối số thừa\n' >&2
    exit 2
fi

printf 'input=%s; output=%s\n' "$input" "$output"
```

The leading `:` in the optstring lets the script **handle `getopts` errors itself**. When a value is missing, `opt` is typically `:`; when an unknown flag is seen, `opt` is `?`. POSIX `getopts` **does not parse long options** like `--input`; use a custom `case` loop or an appropriate parser library.

If the application accepts filenames starting with `-`, clarify the **boundary between options and data**, typically using `--` where supported. Do not assume all utilities interpret `--` identically.

## 5. Checking Files, Directories, and Access Permissions

In POSIX sh / Bash, `test` (or `[ ... ]`) verifies basic conditions:

| Expression | Question |
|---|---|
| `[ -f "$path" ]` | Is the path a regular file? |
| `[ -d "$path" ]` | Is it a directory? |
| `[ -r "$path" ]` | Appears readable per current check? |
| `[ -w "$path" ]` | Appears writable per current check? |
| `[ -x "$path" ]` | Appears executable / directory traversable per current check? |
| `[ -e "$path" ]` | Exists? Common, though absent on very old POSIX sh |
| `[ -L "$path" ]` | Is a symbolic link? Check support on target shell |

Example validating a source file:

```sh
input='./source data.csv'

if [ ! -f "$input" ]; then
    printf 'Tệp nguồn không tồn tại hoặc không phải tệp thường: %s\n' "$input" >&2
    exit 3
fi

if [ ! -r "$input" ]; then
    printf 'Không thể đọc tệp nguồn: %s\n' "$input" >&2
    exit 3
fi
```

**Important limitation:** `-r` or `-w` only predicts access at check time. Permissions, mounts, ACLs, disk space, or files can change between check and action (**TOCTOU — time of check to time of use**). Always check the exit code of the **actual open/read/write operation**.

### 5.1. Checking Destination Directory and Avoiding Overwriting Source

```bash
input='./logs/2026 errors.log'
output='./reports/filtered.log'

output_dir=$(dirname -- "$output")
[[ -d "$output_dir" ]] || {
    printf 'Thư mục đích không tồn tại: %s\n' "$output_dir" >&2
    exit 3
}
[[ -w "$output_dir" ]] || {
    printf 'Không thể ghi vào thư mục đích: %s\n' "$output_dir" >&2
    exit 3
}

# Bash supports -ef: whether two paths point to the same existing file.
if [[ -e "$output" && "$input" -ef "$output" ]]; then
    printf 'Nguồn và đích trỏ tới cùng tệp\n' >&2
    exit 3
fi
```

This uses **Bash**, since `[[ ... ]]` and `-ef` are not universal POSIX sh `[ ... ]` syntax. `-ef` detects whether two pathnames refer to the same file (such as hard links or symlinks to an existing file); comparing **path strings** alone is insufficient.

Even when preflight confirms distinct files, another process can swap symlinks or files between steps. For untrusted paths or privileged operations, use controlled file-opening APIs, symlink policies, and sandboxes; simple shell checks **do not completely eliminate race or security issues**.

### 5.2. Paths Containing Spaces, Wildcards, and Newlines

```sh
input='./Bao cao quy 4/data 01.txt'

# CORRECT: preserves a single path value.
cat -- "$input"

# AVOID: unquoted, allows word splitting and globbing.
cat $input
```

`cat --` works in GNU/BSD and many utilities, though `--` is not supported by every POSIX utility. For portability with leading-hyphen names, prefix `./` where appropriate or check the specific utility's syntax.

Never validate files by parsing `ls` output and splitting on spaces: Unix filenames can contain spaces, tabs, newlines, or special characters. Use direct path checks, and for multiple files use safe iteration methods per tool/shell.

## 6. Checking Environment Variables and Configuration

Scripts are often configured via variables such as `APP_MODE`, `DATA_DIR`, or `API_ENDPOINT`. Distinguish:

- **Unset:** variable does not exist in the shell environment.
- **Set but empty:** variable exists with an empty string value.
- **Non-empty:** verify that the value belongs to the permitted domain.

In POSIX sh/Bash, `${VAR:-default}` uses the default when unset **or empty**; `${VAR-default}` uses it only when **unset**. `${VAR:?message}` errors when unset or empty; in non-interactive scripts, this expansion usually terminates the shell with a non-zero code.

```sh
mode="${APP_MODE:-safe}"
case "$mode" in
    safe|strict) ;;
    *)
        printf 'APP_MODE phải là safe hoặc strict\n' >&2
        exit 2
        ;;
esac

if [ -z "${DATA_DIR:-}" ]; then
    printf 'Cần khai báo DATA_DIR và không được để rỗng\n' >&2
    exit 2
fi
```

Illustrating how to require a mandatory variable:

```sh
: "${API_ENDPOINT:?Thiếu API_ENDPOINT hoặc giá trị rỗng}"
```

Here `:` is the no-op builtin, while the check happens inside **parameter expansion**. If you need custom error formatting or exit codes, use explicit `if` statements rather than relying on shell expansion abort behavior.

**Never print secrets:** if variables hold tokens, passwords, or API keys, avoid logging `env`, `set`, variable values, or running `set -x` over sensitive data. A script can verify **presence** without printing values to logs.

### `set -u` Does Not Replace an Input Contract

Bash `set -u` catches some unset variable expansions, yet never verifies whether a variable holds a **valid value**. For optional variables use `${VAR:-}`; for mandatory ones use explicit checks or `${VAR:?}`. A variable set to `0`, `false`, or a bad path still passes an "is set" check, so you must validate **value semantics**.

## 7. Detecting Required Programs in `PATH`

### 7.1. POSIX sh/Bash: `command -v`

When a script depends on external tools, check first:

```sh
require_command() {
    name=$1
    if ! command -v "$name" >/dev/null 2>&1; then
        printf 'Thiếu công cụ bắt buộc: %s\n' "$name" >&2
        return 1
    fi
}

require_command git || exit 4
require_command curl || exit 4
```

`command -v` is provided by the shell and is more portable than `which`: `which` may be missing, format output inconsistently, or handle functions/aliases unreliably. Redirecting `>/dev/null 2>&1` keeps diagnostics out of business stdout.

**Limitation:** `command -v` can match a shell builtin, function, alias, or executable in PATH. It proves the shell **resolves the command name**, not that it found the exact right binary, version, or a working program. For sensitive dependencies, use controlled executable paths and verify at runtime.

### 7.2. Checking Multiple Tools and Reporting All Missing Ones

```sh
missing=0
for tool in sed mktemp mv dirname rm; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        printf 'Thiếu công cụ: %s\n' "$tool" >&2
        missing=1
    fi
done

if [ "$missing" -ne 0 ]; then
    printf 'Dừng trước thao tác ghi vì chưa đủ phụ thuộc\n' >&2
    exit 4
fi
```

This pattern reports every missing utility **in a single pass**. In POSIX sh scripts, `printf`, `command`, and `case` are shell/syntax components supplied by the interpreter; they do not all need to be external executables.

### 7.3. `PATH` Is Part of the Environment Contract

```sh
printf 'PATH đang có %s ký tự\n' "${#PATH}"
command -v git
command -v sed
```

On Unix, PATH entries are typically separated by colons `:`. A command like `git` may point to different installations between a developer laptop and CI. Never prepend directories writable by untrusted users to **the front of PATH** for privileged scripts: that risks **PATH hijacking**.

When an exact binary must be guaranteed:

```sh
tool='/usr/bin/git'  # illustrative path only
if [ ! -x "$tool" ]; then
    printf 'Không thực thi được chương trình đã chỉ định: %s\n' "$tool" >&2
    exit 4
fi
"$tool" --version
```

`/usr/bin/git` does not exist at that path on every system; choosing between PATH lookup and absolute paths must be a deliberate design choice. `-x` remains a point-in-time check, so always check **the exit code when actually invoking it**.

## 8. Checking Versions, Capabilities, and Interpreters

Merely having a command name **exist** does not guarantee the required **capabilities**. For instance:

- A script using Bash arrays or `[[ ... ]]` is not guaranteed to run under `/bin/sh`.
- `sed -i` varies between GNU and BSD; avoid untested dialect dependencies.
- `git` may exist, yet an old release may lack a newer option.
- `python` may be Python 2, Python 3, or missing; `python3` is not present on all Windows setups.
- A `curl` build may lack specific protocols or compile-time features despite printing a valid version.

### 8.1. Test Capabilities Instead of Comparing Version Strings Alone

```sh
if ! command -v git >/dev/null 2>&1; then
    printf 'Thiếu Git\n' >&2
    exit 4
fi

if ! git --version >/dev/null 2>&1; then
    printf 'Tìm thấy tên git nhưng không khởi chạy được\n' >&2
    exit 4
fi
```

`git --version` proves the tool launches in that context, **not** that all Git operations will succeed. When minimum versions must be compared, use a controlled parser matching that tool's format, or test the **needed capability** directly with a safe probe. Never compare version strings lexicographically: `"2.9"` and `"2.10"` do not sort properly by plain string order.

### 8.2. Shebang and the Actual Launched Shell

```sh
#!/bin/sh
# Requires POSIX sh syntax.
```

```bash
#!/usr/bin/env bash
# Requires Bash and Bash features used by the script.
```

A shebang only applies when the OS executes the file directly through a supporting mechanism; if a user types `sh script.sh`, they **explicitly chose `sh`**, so an internal Bash shebang cannot rescue Bash-specific syntax. `/usr/bin/env bash` locates Bash via PATH—flexible, yet requires trusting PATH.

In Bash, you can enforce a minimum version with `BASH_VERSINFO`, provided the script **is parsed by Bash** before reaching newer Bash syntax:

```bash
#!/usr/bin/env bash

if (( BASH_VERSINFO[0] < 4 )); then
    printf 'Script này yêu cầu Bash 4 trở lên\n' >&2
    exit 4
fi
```

This example requires Bash from the start and checks only **the major version**. Some macOS machines default to Bash 3.2; never assume Bash 4+ is pre-installed.

## 9. Validating Data Against Permitted Domains

Checking "has a value" is insufficient. Numeric arguments must be validated for **format** and **range** before use:

```sh
limit=$1
case "$limit" in
    ''|*[!0-9]*)
        printf 'LIMIT phải là số nguyên không âm\n' >&2
        exit 2
        ;;
esac

# Prevent overly large numbers from overflowing shell arithmetic: limit digit count.
if [ "${#limit}" -gt 5 ]; then
    printf 'LIMIT không được dài quá 5 chữ số\n' >&2
    exit 2
fi
```

This checks ASCII digits and length only, not full business rules. If you need `1..1000`, reject `0` and enforce bounds; to accept `+10`, decimals, or scientific notation, write an appropriate parser. Never pass unvalidated values into shell integer arithmetic or dangerous program flags.

For fixed choice lists, `case` is often clearer than regex:

```sh
mode=$1
case "$mode" in
    check|convert|preview) ;;
    *)
        printf 'MODE phải là check, convert hoặc preview\n' >&2
        exit 2
        ;;
esac
```

When validating URLs, Git branch names, filenames, or parameters that may carry special characters, **keep data as data** via quoting and individual arguments. Never use `eval`, concatenate commands into `sh -c`, or embed untrusted input directly into shell code.

## 10. A Complete Bash Script with Preflight Checks

The following example performs an illustrative task: accepts `--input FILE` and `--output FILE`, replaces every `ERROR` with `WARN`, and saves to the destination. The script **never writes directly to the source file**; output is written to a temp file before replacing destination. If the destination already exists, the caller must pass `--overwrite`.

**Execution scope:** Bash on GNU/Linux with GNU-compatible `sed`, `mktemp`, `dirname`, `mv`, and `rm`. The script does not claim drop-in compatibility with POSIX sh, default macOS tools, or Windows. Test only on files **without important real data**.

```bash
#!/usr/bin/env bash
set -euo pipefail

usage() {
    printf '%s\n' \
        "Usage: ${0##*/} --input FILE --output FILE [--overwrite]" \
        '  --input FILE   Tệp văn bản cần xử lý, phải đọc được và không rỗng' \
        '  --output FILE  Tệp kết quả; thư mục cha phải tồn tại' \
        '  --overwrite    Cho phép thay tệp đích đã tồn tại' \
        '  --help         In hướng dẫn rồi thoát'
}

die() {
    local code=$1
    shift
    printf 'ERROR: %s\n' "$*" >&2
    exit "$code"
}

# 1. Parse CLI before any write operations
input=
output=
overwrite=false

while (( $# > 0 )); do
    case "$1" in
        --help|-h)
            usage
            exit 0
            ;;
        --input|--output)
            flag=$1
            (( $# >= 2 )) || die 2 "Thiếu giá trị sau $flag"
            value=$2
            [[ -n "$value" ]] || die 2 "$flag không được rỗng"
            if [[ "$flag" == '--input' ]]; then
                input=$value
            else
                output=$value
            fi
            shift 2
            ;;
        --overwrite)
            overwrite=true
            shift
            ;;
        *)
            die 2 "Tham số không hợp lệ: $1 (dùng --help)"
            ;;
    esac
done

[[ -n "$input" && -n "$output" ]] ||
    die 2 'Cần đủ --input FILE và --output FILE'

# 2. Check that required tools can be found
missing=()
for tool in sed mktemp mv dirname rm; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        missing+=( "$tool" )
    fi
done
if (( ${#missing[@]} > 0 )); then
    die 4 "Thiếu công cụ: ${missing[*]}"
fi

# 3. Check input file and destination directory
[[ -f "$input" ]] || die 3 "Nguồn không phải tệp thường: $input"
[[ -r "$input" ]] || die 3 "Không đọc được nguồn: $input"
[[ -s "$input" ]] || die 3 "Nguồn rỗng, tác vụ này không hỗ trợ: $input"

output_dir=$(dirname -- "$output")
[[ -d "$output_dir" ]] || die 3 "Thiếu thư mục đích: $output_dir"
[[ -w "$output_dir" ]] || die 3 "Không thể ghi thư mục đích: $output_dir"
[[ ! -d "$output" ]] || die 3 "Đích là thư mục: $output"

# Example policy: disallow symbolic links as output target
[[ ! -L "$output" ]] || die 3 "Đích symbolic link không được hỗ trợ"

# If both exist, check whether they refer to the same file
if [[ -e "$output" && "$input" -ef "$output" ]]; then
    die 3 'Nguồn và đích là cùng một tệp'
fi

if [[ -e "$output" && "$overwrite" != true ]]; then
    die 3 'Đích đã tồn tại; cần thêm --overwrite nếu muốn thay thế'
fi

# 4. Run main operation into temp file, NEVER truncate source file
temp=$(mktemp "$output_dir/.transform.XXXXXXXX") ||
    die 5 'Không tạo được tệp tạm'
trap 'rm -f -- "$temp"' EXIT

if ! sed 's/ERROR/WARN/g' -- "$input" > "$temp"; then
    die 5 'sed không xử lý được dữ liệu'
fi
[[ -s "$temp" ]] || die 5 'Kết quả rỗng, không thay thế đích'

# 5. Replace destination only after producing and post-checking output
mv -f -- "$temp" "$output" ||
    die 5 "Không thay thế được tệp đích: $output"
trap - EXIT
printf 'OK: đã tạo %s\n' "$output"
```

### 10.1. Testing Without Touching Real Data

Create a test directory using appropriate terminal commands (Bash here):

```bash
mkdir -p './demo-script'
printf '%s\n' 'OK: first' 'ERROR: sample' > './demo-script/input.txt'

# Save the example as transform.sh and add execute permission if needed.
bash './transform.sh' \
    --input './demo-script/input.txt' \
    --output './demo-script/output.txt'

cat './demo-script/output.txt'
```

After a successful run, expected output:

```text
OK: first
WARN: sample
```

`input.txt` keeps the `ERROR: sample` line. Running again with the same destination and **without** `--overwrite` will be rejected. To replace the output file in testing, explicitly pass `--overwrite`.

### 10.2. What the Sample Script Checks — and What It Does Not Guarantee

| Checked | Not Guaranteed |
|---|---|
| Parses options and rejects missing/invalid args | Does not support every CLI style or `--key=value` syntax |
| Detects missing tool names in PATH | Does not verify install origin, hash, or version compatibility |
| Verifies source is regular, readable, non-empty file | Cannot prevent file/permission edits after preflight |
| Rejects destination matching source or being a symlink | Does not completely prevent races on paths controlled by others |
| Requires `--overwrite` if destination already exists | Existence check + `mv -f` is **not** an atomic "no-clobber" primitive |
| Writes temp in same folder and checks before `mv` | Does not preserve all metadata, hard links, ACLs, or power-loss durability |
| Checks exit codes of `sed` and `mv` | Does not validate full content semantics; checks only non-empty output |

**Safety note:** The script uses `mv -f` after an existence check. In environments where another process can create the destination file between preflight and `mv`, overwriting **can still occur even without `--overwrite`**. This template fits **controlled** working directories, not an airtight fail-if-exists mechanism for untrusted paths. When atomic "create new or fail" is required, use exclusive-create APIs, locking, or transactions.

### 10.3. Why Write to a Temporary File Before Replacing?

With `sed ... > "$temp"`, if `sed` fails, truncation/writes affect only **the temp file**, neither the source nor an existing destination. By the time `mv` runs, the script has verified `sed` exited 0 and produced non-empty output.

Even so, `mv` can fail due to permissions, locks, mounts, or system errors. Error handling remains mandatory. Renaming within the same filesystem is often atomic at the filename level where supported, yet **does not guarantee data was synced to disk**. Add backups, metadata preservation, checksums, or transactions if higher durability is required.

## 11. Standard Error Reporting and Consistent Exit Codes

When preflight fails, a script should:

- State **which condition was not met** and how the user can fix it.
- Write messages to **stderr** so pipelines consuming stdout data are not corrupted by error text.
- Return a **non-zero exit code**; never print "ERROR" and then exit 0 because a trailing `printf` succeeded.
- Avoid leaking passwords, tokens, secret file contents, or unnecessary internal paths.
- Clean up any created temporary files without damaging existing destination files.

An illustrative convention, not a universal standard for all programs:

| Exit code | Illustrative script's convention |
|---:|---|
| 0 | Completed successfully |
| 2 | Invalid CLI syntax, missing argument, or invalid value |
| 3 | File, directory, or permission condition not met |
| 4 | Missing tool or unsuitable execution environment |
| 5 | Processing or output writing failure |

Example:

```sh
printf 'ERROR: thiếu --input FILE\n' >&2
exit 2
```

The shell may return 126 when a command is found yet not executable, and 127 when a command is not found. When a child program returns non-zero, **that code does not automatically become the script's exit code** if the script keeps logging or running subsequent commands. Explicitly call `exit "$code"` or `return "$code"` where appropriate.

### 11.1. `set -e` and Pipelines Do Not Replace Explicit Checks

```bash
#!/usr/bin/env bash
set -euo pipefail
```

This Bash configuration is often helpful, yet:

- `set -e` (*errexit*) has exceptions inside `if`, `while`, `&&`/`||`, certain function contexts, subshells, and pipelines.
- `set -u` catches some unset variables, **not** invalid formatting or domain errors.
- `pipefail` captures failures of upstream pipeline stages, yet can surface `SIGPIPE` when a downstream reader exits early by design.
- Do not copy `set -euo pipefail` verbatim to `#!/bin/sh`; `pipefail` is not guaranteed by POSIX sh.

Example handling `grep`:

```sh
grep -q 'READY' './status.txt'
rc=$?
case "$rc" in
    0) printf 'Đã sẵn sàng\n' ;;
    1) printf 'Chưa có READY, không phải lỗi đọc\n' ;;
    *) printf 'Lỗi grep, mã %s\n' "$rc" >&2; exit "$rc" ;;
esac
```

With `set -e` enabled, to check `grep`'s exit codes fully as shown above, place `grep` in an appropriately handled **conditional context**; avoid letting the script abort **before** inspecting a valid exit code `1`. Never lazily write `grep ... || true` since that masks read or syntax errors too.

### 11.2. Input from `stdin` and Non-Interactive Mode

When a script needs terminal or stdin input, decide explicitly **whether non-interactive execution is allowed**. Bash example:

```bash
if [[ ! -t 0 ]]; then
    printf 'Script này yêu cầu stdin gắn với terminal\n' >&2
    exit 2
fi
```

`-t 0` checks whether descriptor stdin is a terminal. However, **automated pipeline scripts** typically need to accept non-terminal stdin; do not put this check into every script. When accepting piped input, document a `--input -` mode clearly and avoid reading from the wrong tty or pipe.

## 12. PowerShell: Parameters, Environment, and Dependencies

PowerShell features a **parameter binder**, .NET types, validation attributes, and path-checking cmdlets. It differs from Bash in quoting, object pipelines, and error generation; `[ -f ]` or `command -v` cannot be copied verbatim.

### 12.1. Declaring a Parameter Contract in `.ps1`

```powershell
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$InputPath,

    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$OutputPath,

    [ValidateSet('safe', 'strict')]
    [string]$Mode = 'safe',

    [switch]$Overwrite
)

"Mode=$Mode; Overwrite=$Overwrite"
```

This snippet demonstrates **interface declaration** only, without file operations. `Mandatory` can make PowerShell **prompt for missing parameters** in interactive sessions; in unattended jobs, prompting can hang or fail the job. If "missing means fail immediately" is required, use non-Mandatory `[string]` parameters and **check for emptiness explicitly**.

```powershell
if ([string]::IsNullOrWhiteSpace($InputPath) -or
    [string]::IsNullOrWhiteSpace($OutputPath)) {
    throw 'Thiếu InputPath hoặc OutputPath'
}
```

`ValidateSet`, `ValidatePattern`, `ValidateRange`, and `ValidateScript` help enforce type constraints. However, a regex-valid URL may still be unreachable, and a syntactically valid path may lack open permissions.

### 12.2. Detecting Native Applications with `Get-Command`

```powershell
$tool = Get-Command -Name 'git.exe' -CommandType Application -ErrorAction SilentlyContinue

if ($null -eq $tool) {
    throw 'Thiếu Git trong PATH'
}

"Executable: $($tool.Source)"
```

`Get-Command` can match aliases, functions, cmdlets, or Applications; `-CommandType Application` restricts lookup to native programs rather than same-named aliases. When a name collides with a cmdlet, invoke `.exe` explicitly or call the executable path returned by `Get-Command`.

To check PowerShell version:

```powershell
$PSVersionTable.PSVersion
if ($PSVersionTable.PSVersion.Major -lt 7) {
    throw 'Tác vụ này yêu cầu PowerShell 7 trở lên'
}
```

Do not include that check if the script targets **Windows PowerShell 5.1**; write using syntax and APIs supported by that version.

### 12.3. Files, Directories, and Environment Variables in PowerShell

```powershell
$InputPath = '.\Bao cao quy 4\data.txt'
$OutputPath = '.\output.txt'

if (-not (Test-Path -LiteralPath $InputPath -PathType Leaf)) {
    throw "Tệp đầu vào không tồn tại: $InputPath"
}

$fullOutput = [System.IO.Path]::GetFullPath($OutputPath)
$outputDir = Split-Path -Path $fullOutput -Parent
if (-not (Test-Path -LiteralPath $outputDir -PathType Container)) {
    throw "Thiếu thư mục đích: $outputDir"
}

if ([string]::IsNullOrWhiteSpace($env:APP_MODE)) {
    throw 'APP_MODE chưa được cấu hình'
}
```

`-LiteralPath` prevents PowerShell from interpreting `*` or `?` in filenames as wildcards. `Test-Path` **does not guarantee** the file still exists or remains accessible when opened; wrap actual operations with `-ErrorAction Stop` and `try/catch`.

**Caution when comparing paths:** `GetFullPath` normalizes strings against syntax and working directory, yet does not resolve all symbolic links, hard links, or race conditions. Comparing two normalized path strings **is not** absolute proof they point to distinct files.

### 12.4. Preflight-Only PowerShell Script

The example below is syntax-compatible with **Windows PowerShell 5.1 and PowerShell 7 on Windows**. It modifies no files; it only checks parameters, source, destination, and `git.exe`:

```powershell
[CmdletBinding()]
param(
    [string]$InputFile,
    [string]$OutputFile
)

$ErrorActionPreference = 'Stop'
try {
    if ([string]::IsNullOrWhiteSpace($InputFile) -or
        [string]::IsNullOrWhiteSpace($OutputFile)) {
        throw 'Cần -InputFile và -OutputFile'
    }

    $source = Get-Item -LiteralPath $InputFile -ErrorAction Stop
    if ($source.PSIsContainer) {
        throw 'Đầu vào phải là tệp, không phải thư mục'
    }

    $outputFull = [System.IO.Path]::GetFullPath($OutputFile)
    $parent = [System.IO.Path]::GetDirectoryName($outputFull)
    if (-not (Test-Path -LiteralPath $parent -PathType Container)) {
        throw "Thư mục đầu ra không tồn tại: $parent"
    }

    if ([string]::Equals($source.FullName, $outputFull,
        [System.StringComparison]::OrdinalIgnoreCase)) {
        throw 'Đầu vào và đầu ra trùng đường dẫn'
    }

    $git = Get-Command -Name 'git.exe' -CommandType Application -ErrorAction SilentlyContinue
    if ($null -eq $git) {
        throw 'Không tìm thấy git.exe trong PATH'
    }

    Write-Output 'PREFLIGHT OK: đủ điều kiện cơ bản để thử chạy'
    exit 0
}
catch {
    [Console]::Error.WriteLine("PREFLIGHT ERROR: $($_.Exception.Message)")
    exit 2
}
```

This is a **minimal Windows check**, not a symlink/hard-link resolver, does not verify Git feature support, and does not perform production writes. Real scripts must still wrap reads/writes in `try/catch`, use temp-write/replace strategies, and check native tool exit codes.

### 12.5. Native Exit Codes Are Not Cmdlet Errors

```powershell
$git = Get-Command -Name 'git.exe' -CommandType Application -ErrorAction Stop
$exe = $git.Source
& $exe --version
$nativeCode = $LASTEXITCODE
if ($nativeCode -ne 0) {
    throw "Git thất bại: exit code $nativeCode"
}
```

`$LASTEXITCODE` holds the exit code of the **most recent native program**; `$?` is the Boolean status of the latest PowerShell operation and can be overwritten by intervening commands. Cmdlets can raise **non-terminating** errors that do not automatically enter `catch`. Use `-ErrorAction Stop` on relevant cmdlets and `try/catch` for exception-based handling.

PowerShell 7.4+ adds `$PSNativeCommandUseErrorActionPreference`, affecting how error action preferences apply to native commands; do not assume identical behavior across all editions and settings. If targeting both 5.1 and 7+, explicitly inspect `$LASTEXITCODE` right after native invocations.

## 13. CMD and Batch: Checking with `if`, `where`, and `ERRORLEVEL`

On Windows, `.cmd` and `.bat` use **Command Prompt** syntax, not POSIX sh or PowerShell. Preliminary argument count and dependency checks look like:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

rem .cmd sample: accepts exactly INPUT OUTPUT, rejects extra arguments
if "%~1"=="" goto :usage
if "%~2"=="" goto :usage
if not "%~3"=="" goto :usage

rem Requires findstr.exe to be found
where.exe /q findstr.exe
if errorlevel 1 (
    echo ERROR: thieu findstr.exe trong PATH 1>&2
    exit /b 4
)

rem Check source path and parent directory of OUTPUT
if not exist "%~1" (
    echo ERROR: khong tim thay INPUT 1>&2
    exit /b 3
)
if not exist "%~dp2" (
    echo ERROR: thu muc OUTPUT khong ton tai 1>&2
    exit /b 3
)

rem Check normalized path strings (does not resolve symlinks)
if /I "%~f1"=="%~f2" (
    echo ERROR: INPUT va OUTPUT trung duong dan 1>&2
    exit /b 3
)

echo PREFLIGHT OK
exit /b 0

:usage
echo Usage: %~nx0 INPUT OUTPUT 1>&2
exit /b 2
```

**Note:** this illustrates **controlled arguments**, not a CMD parser safe against arbitrary untrusted strings. The batch parser interprets characters like `&`, `|`, `^`, `"`, `%`, `!`, and parentheses contextually. Values with double quotes or special characters can break checks like `if "%~1"==""`. For untrusted input, use a dedicated program or PowerShell/.NET with proper argument parsing.

In batch, `%~1` strips outer quotes from the first argument, `%~f1` produces a full path per CMD rules, and `%~dp2` extracts drive and parent directory of the second argument. These expansions **do not** prove target paths do not point to the same file via symlinks, hard links, or reparse points.

### 13.1. `if errorlevel N` Does Not Mean Equal to N

```bat
where.exe /q absent_program_98765.exe
if errorlevel 1 (
    echo Khong tim thay hoac where.exe loi 1>&2
    exit /b 4
)
```

In CMD, `if errorlevel N` tests for an error level **greater than or equal to N**. Some tools return bitmask codes or special codes; do not use `>=1` blindly for every tool. When a batch file calls a child batch and must continue afterward, use `call child.cmd` to return control.

### 13.2. Variable Expansion Inside CMD Blocks

```bat
@echo off
set "COUNT=0"
(
    set "COUNT=1"
    echo Gia tri co the van la %COUNT%
)
```

CMD can expand `%COUNT%` when parsing the entire block, **before** assignments inside execute. The same applies to `%ERRORLEVEL%` going stale inside a block. Use `if errorlevel` appropriately or controlled delayed expansion; keep in mind delayed expansion `!NAME!` also affects data containing literal exclamation marks.

## 14. Quick Cross-Shell Comparison Table

| Requirement | POSIX sh / Bash | PowerShell | CMD |
|---|---|---|---|
| Count arguments | `$#` | `param(...)`, `$args.Count` for unbound args | `%1`, `%2`...; no direct count equivalent |
| Require non-empty value | `[ -n "$x" ]` or parameter expansion | `ValidateNotNullOrEmpty`, `IsNullOrWhiteSpace` | `if "%~1"==""` (parser caveats) |
| Is regular file? | `[ -f "$p" ]` | `Test-Path -LiteralPath $p -PathType Leaf` | `if exist` only checks existence, not file vs dir |
| Directory exists? | `[ -d "$p" ]` | `Test-Path -PathType Container` | `if exist "%~dp1"` (argument-dependent) |
| Tool available? | `command -v tool` | `Get-Command -CommandType Application` | `where.exe /q tool.exe` |
| Environment variable | `$NAME`, parameter expansion | `$env:NAME` | `%NAME%` |
| Write error | `printf '...' >&2` | `Write-Error` or `[Console]::Error.WriteLine` | `echo ... 1>&2` |
| Exit with code | `exit N` | `exit N` or `throw` per contract | `exit /b N` |
| Last native status | `$?` | `$LASTEXITCODE` (numeric), `$?` (Boolean) | `ERRORLEVEL` |
| Avoids overwriting by default? | No; `>` normally truncates | No; `>` or `Set-Content` can overwrite | No; `>` normally truncates |

This table is a **conceptual** comparison and does not mean tools are strictly identical. In PowerShell, `$args` holds only arguments unbound by the parameter binder; in scripts with `param(...)`, never use `$args.Count` as a total count of declared parameters.

## 15. Testing Preflight Against a Condition Matrix

Before moving a script to CI, test both success paths and rejection paths. For the Bash script in section 10, examples:

| Scenario | How to Reproduce in Demo Folder | Expected Outcome |
|---|---|---|
| No arguments | `bash transform.sh` | Code 2; reports missing input/output |
| `--input` only | `bash transform.sh --input` | Code 2; missing value |
| Unknown flag | `bash transform.sh --unknown` | Code 2; rejects unknown flag |
| View help | `bash transform.sh --help` | Code 0; prints usage; requires no tools/files |
| Missing source | `--input ./demo/missing.txt` | Code 3; creates no destination |
| Source is directory | `--input ./demo` | Code 3 |
| Empty source | Create `empty.txt` in demo | Code 3 per sample contract |
| Filename with spaces | `--input './demo/bao cao.txt'` | Single argument preserved; processes cleanly |
| Missing output directory | `--output ./missing-dir/out.txt` | Code 3 |
| Destination exists | Re-run same `--output` without `--overwrite` | Code 3; unchanged |
| Source and destination identical | Pick same path for `--input` and `--output` | Code 3 |
| Missing tool | Run in test env with controlled PATH | Code 4; names missing dependency |
| Processing tool fails | Simulate controlled failure without editing real binaries | Non-zero code; destination not updated |

**Never test by altering the real system PATH** or deleting binaries to simulate missing tools. Use an isolated container/test environment or dependency injection with a stub executable in an unprivileged test directory. Add tests only after understanding which paths and files they touch.

### 15.1. Verify Exit Code, stderr, and Side Effects Together

Seeing `ERROR` on screen is not enough to prove proper failure handling. In Bash, inspect exit codes and streams separately:

```bash
bash './transform.sh' --unknown > './stdout-demo.txt' 2> './stderr-demo.txt'
code=$?

printf 'Exit code: %s\n' "$code"
cat './stderr-demo.txt'
```

Run in a test directory. Under the sample script contract, expect code 2, an invalid-argument message on stderr, and an empty stdout without business data. If `set -e` is active in the **outer test shell**, a failing command may exit the test shell before reading `$?`. Wrap test calls in a controlled conditional (`if ...; then ... else ... fi`) when needed.

### 15.2. Every Check Must Define Its Failure Action

Good preflight never silently returns `false`. For every condition, decide:

1. **Reject:** bad syntax, missing required file, missing essential tool.
2. **Supply default:** unset optional value with a documented default.
3. **Intentionally create resource:** create output directory if CLI permits and write scope is known.
4. **Warn and continue:** only for optional conditions that do not compromise correctness.
5. **Fall back to alternative:** when a tested fallback tool or feature exists.

Avoid throwing failures into `|| true`, which hides genuine errors. Likewise, never blindly run `mkdir -p` to "fix" every path without confirming the target directory is authorized to be created.

## 16. Practice Exercises and Answers

### Exercise A — Counting Arguments: Non-Empty Value Differs from Exact Count

In POSIX sh, you write:

```sh
if [ -n "$1" ]; then
    printf 'Đủ tham số\n'
fi
```

**Question:** Why is this condition inadequate preflight for a program requiring exactly two arguments? **Answer:** it only tests whether the first argument is non-empty, never checks `$2`, never rejects extra arguments, and can fail under `set -u` if `$1` is unset. Check `[ "$#" -eq 2 ]` first, then validate each value.

### Exercise B — Quoting Inputs with Spaces

The path is `./Bao cao thang 12.txt`. Choose the invocation:

```sh
file='./Bao cao thang 12.txt'

# Option 1
grep 'READY' $file

# Option 2
grep 'READY' "$file"
```

**Answer:** option 2 keeps the path as a single argument. Option 1 suffers word splitting into multiple arguments followed by pathname expansion. Quoting must be maintained from assignment through tool invocation.

### Exercise C — Detecting a Missing Tool

You want to check for `curl` before running without relying on `which`. Complete:

```sh
if ! command -v curl >/dev/null 2>&1; then
    printf 'Cần cài curl hoặc bổ sung PATH\n' >&2
    exit 4
fi
```

**Answer:** this is the standard POSIX sh pattern. Still, it verifies only that the shell resolves `curl`; also verify version/features or perform a **side-effect-free probe** if the task depends on them.

### Exercise D — Unset vs. Empty Variables

Read and predict:

```sh
unset APP_MODE
printf '<%s>\n' "${APP_MODE:-safe}"
APP_MODE=
printf '<%s>\n' "${APP_MODE-safe}"
printf '<%s>\n' "${APP_MODE:-safe}"
```

**Answer:** first line prints `<safe>`, second prints `<>` because the variable exists yet is empty, and last prints `<safe>` again. Distinguish `:-` from `-` to avoid accidentally accepting empty configuration.

### Exercise E — Write Permission Does Not Guarantee a Write Will Succeed

You check:

```sh
if [ -w './reports' ]; then
    printf 'Có thể ghi\n'
fi
```

**Question:** Can you skip error handling on the write command? **Answer:** no. Permissions or filesystems can change, disk can fill up, quotas may hit, destination files can be locked, or programs can fail. `-w` is only a point-in-time prediction, never a substitute for **checking exit codes and postconditions**.

### Exercise F — Different Pathnames, Same File

Suppose `origin.txt` and `alias.txt` are hard links to the same inode. You check:

```bash
if [[ "$input" == "$output" ]]; then
    echo 'Hai tệp trùng'
fi
```

**Question:** Does this detect the same file? **Answer:** no, because the name strings differ. In Bash on supporting filesystems, `[[ "$input" -ef "$output" ]]` tests whether two existing paths refer to the same file. Even so, all such checks remain subject to **TOCTOU**.

### Exercise G — The `--help` Rule

A script supports `--help`, yet validates `-f "$input"` before printing help. A user runs `script.sh --help` and gets "missing input."

**Answer:** parse the CLI interface first so `--help` prints usage and exits `0` **without** requiring data or tools meant solely for main processing. This allows docs/CI systems to query usage even when runtime dependencies are absent.

### Exercise H — PowerShell: Boolean Value Differs from Command Status

```powershell
Test-Path -LiteralPath '.\khong-ton-tai.txt'
```

**Question:** If the output is `False`, did the cmdlet fail? **Answer:** no. `Test-Path` succeeded and returned **Boolean false** because the path does not exist. To check a file, use `if (Test-Path -LiteralPath ... -PathType Leaf) { ... }`. Never confuse Boolean output with pipeline status `$?`.

### Exercise I — CMD: Meaning of `if errorlevel 1`

```bat
some_tool.exe
if errorlevel 1 echo Tool returned a positive errorlevel
```

**Question:** Is this condition true when errorlevel equals 2? **Answer:** yes, because CMD checks **greater than or equal to 1**. If a tool uses bitmasks or non-zero codes meaning success with warnings, follow that tool's specific contract.

### Exercise J — Fixing Preflight with Data-Loss Risk

Bash snippet:

```bash
input=$1
output=$2
sed 's/ERROR/WARN/g' "$input" > "$output"
```

**Task:** List at least five conditions to check. **Suggested Answer:** exactly two arguments, non-empty names, `sed` available, source exists/is regular file/readable, destination directory exists, source and destination are distinct, overwrite policy for existing destination, non-empty output if required by business logic, and exit-code checks during actual execution. **Never point `>` directly at the source**; write to a temp file and verify before replacing.

## 17. Summary and Reference Documentation

A script with sound input validation typically:

1. **Declares an explicit CLI contract**, with `--help` and usage messages.
2. **Rejects early** on missing, mistyped, or out-of-range arguments.
3. **Verifies environment**: shell/version, mandatory variables, PATH, and executables.
4. **Verifies resources** without mistaking pre-checks for use-time guarantees.
5. **Avoids side effects before success**, especially opening/truncating output files.
6. **Checks exit codes and postconditions**, cleans up temp artifacts on error, and returns accurate codes.
7. **Distinguishes Bash/POSIX sh, PowerShell, and CMD**; each family has its own syntax, error model, and tooling.

**Conclusion:** Preflight makes scripts transparent and lowers risk, yet cannot prevent runtime environment changes mid-execution. The durable approach is **validate inputs upfront, execute with proper quoting and argument boundaries, handle real operational errors, verify results**, and only then declare success.

### Technical References for Further Study

- [POSIX Shell Command Language — Parameters, Command Search, Exit Status](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html).
- [POSIX `getopts`](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/getopts.html).
- [GNU Bash Manual — Shell Parameters](https://www.gnu.org/software/bash/manual/html_node/Shell-Parameters.html).
- [GNU Bash Manual — Bash Conditional Expressions](https://www.gnu.org/software/bash/manual/html_node/Bash-Conditional-Expressions.html).
- [GNU Bash Manual — Bourne Shell Builtins (`getopts`)](https://www.gnu.org/software/bash/manual/html_node/Bourne-Shell-Builtins.html).
- [Microsoft Learn — about_Functions_Advanced_Parameters](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_functions_advanced_parameters).
- [Microsoft Learn — about_Parameter_Attributes](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parameter_attributes).
- [Microsoft Learn — Get-Command](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/get-command).
- [Microsoft Learn — Test-Path](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/test-path).
- [Microsoft Learn — Windows CMD IF](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/if).
