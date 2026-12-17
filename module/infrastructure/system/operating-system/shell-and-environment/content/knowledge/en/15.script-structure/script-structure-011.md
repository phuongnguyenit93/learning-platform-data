# Writing Help Information and Output Contracts

A script might run properly on its author's machine yet still be difficult to use in CI or integrate with other programs. Users do not know which arguments to pass; when invoked wrongly, the script merely says "failed"; when invoked with `--help`, it modifies files; and when data flows through a pipeline, "Processing..." lines mix with results and break downstream parsers.

Those problems do not necessarily lie in the algorithm. They lie in the **command-line interface (CLI)**. A sound CLI needs both **clear help information for humans** and a **stable output contract for programs**: what the command accepts, what it prints to stdout, what it reports on stderr, which exit codes it returns, and what side effects it produces.

In the **Script Structure** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson guides you in writing `-h`/`--help`, `Usage` lines, command examples, stdout/stderr separation rules, exit codes, and stable output formats. These skills tie into mastering shells, paths, quoting, environment variables, pipelines, and Bash/PowerShell scripts for safe, easily verifiable automation.

## 1. Learning Objectives

After this lesson, you will be able to:

- Treat a **CLI as an interface with a contract**, rather than merely a runnable list of commands.
- Write help output containing **invocation syntax, options, default values, positional arguments, examples, and exit codes**.
- Design `-h`/`--help` to **skip main work** and exit `0` when help prints successfully.
- Separate **stdout for data emission** from **stderr for errors and diagnostics**, especially when stdout is piped.
- Specify machine-readable formats, including **schema, delimiters, special characters, encoding, newlines, and record ordering**.
- Write a Bash script featuring help, parsing, input validation, `text`/`tsv` formatting, and explicit exit codes.
- Test stdout, stderr, exit status, and absence of unintended file writes independently.
- Contrast these principles with PowerShell and CMD without mechanically copying syntax across shells.

## 2. A CLI Is Also an API

Treat a command-line program as an interface that external applications can invoke:

```text
                          CLI
 ┌──────────────────────────────────────────────┐
 │ Inputs                                       │
 │ - Command name, options, positional args     │
 │ - stdin, environment, config if supported    │
 ├──────────────────────────────────────────────┤
 │ Outputs                                      │
 │ - stdout: data, results                      │
 │ - stderr: errors, warnings, diagnostics      │
 │ - exit status: execution outcome             │
 ├──────────────────────────────────────────────┤
 │ Side effects if documented                   │
 │ - File read/write, network calls, state edits│
 └──────────────────────────────────────────────┘
```

| Component | Contract Question to Answer |
| --- | --- |
| Command & interpreter | What name is it, does it run on Bash or PowerShell, which version is required? |
| Options | Accepts `-h`, `--help`, `--format`, `--output`...? Are short flags or combined flags allowed? |
| Positional arguments | How many are required? Are empty strings, spaces, or leading `-` allowed? |
| Stdin | Does it read piped input or only arguments/files? |
| Stdout | Which fields are in data, what structure per line, is there a header? |
| Stderr | When are warnings, errors, and progress emitted; are secrets ever printed? |
| Exit status | What does `0` mean? What do non-zero codes mean? |
| Side effects | Does it create/edit files, call APIs, or update system state? |
| Compatibility | Which parts are stable across versions, and which are purely human-readable? |

**Example:** a script promises TSV with two fields per line, then prepends "Completed 10 records" to stdout. Humans can still read it, yet a TSV parser breaks. **The output contract was broken even though the script exited with success.**

### 2.1. Two Audiences for the Same Tool

- **Humans** need example commands, error guidance, option explanations, and illustrations.
- **Other programs** need schema-compliant stdout, accurate exit codes, zero unexpected messages, and minimal breaking changes across versions.

A well-designed CLI serves both without forcing downstream tools to strip introductory prose with regex.

## 3. `Usage` Is a Syntax Summary

Example:

```text
Usage: demo-report.sh [-h|--help] [-f text|tsv] [--] ITEM...
```

Per **standard documentation notation**:

| Notation | Common Meaning |
| --- | --- |
| `[-h]` | **Optional** element |
| `ITEM` | One required argument |
| `ITEM...` | One or more ITEMs |
| `[ITEM...]` | Zero or more ITEMs |
| `text|tsv` | Choose one of the listed values |
| `<PATH>` | Placeholder for a path |
| `[--]` | Optional end-of-options marker if supported by parser |

Brackets `[` and `]` here **are not characters to type**; they describe structure. The Usage line does not replace explaining what `-f` means, how `text` and `tsv` differ, or which characters ITEM allows.

### 3.1. Do Not Promise Syntax the Parser Does Not Support

Documentation might say:

```text
Usage: sample [-q] [--format text|jsonl] [--] SOURCE...
```

Yet if the code only supports `--format=jsonl` and rejects `--format jsonl`, help must reflect reality. Likewise, clarify whether **options may appear after positional arguments** or parsing stops at the first positional argument.

Points to specify:

- Are both `--format=tsv` and `--format tsv` accepted?
- If an option appears multiple times, is it rejected, last-wins, or accumulated?
- Is `--` consumed as end-of-options?
- When an option is omitted, what is the **default**?
- Which working directory resolves relative pathnames?
- Is the CLI Bash-only or must it run on POSIX `sh`?

`Usage` is a **commitment about how to invoke the tool**, not a wishlist of planned features.

## 4. What Should a Useful `--help` Page Contain?

A layout used by many CLIs:

```text
demo-report.sh — Generate status reports from item codes

Usage:
  demo-report.sh [-h|--help]
  demo-report.sh [-f text|tsv] [--] ITEM...

Arguments:
  ITEM                  One or more ASCII codes, without spaces.

Options:
  -h, --help            Print help and exit.
  -f, --format FORMAT   Select text or tsv (default: text).
      --format=FORMAT   Attached-value form of the long option.
      --                End of options.

Output:
  text                  Each line: item=NAME status=ok.
  tsv                   Each line: NAME<TAB>ok, no header.
  stderr                Errors and diagnostic messages only.

Exit status:
  0                     Success, or help printed successfully.
  2                     Invalid option or input value.
  non-zero              I/O failure or other runtime error.

Examples:
  demo-report.sh api worker
  demo-report.sh --format=tsv -- api worker
  demo-report.sh -f tsv -- -internal
```

Not every CLI needs these exact English headings, yet **a new user must be able to invoke it successfully without reading source code**. For tools with subcommands, each subcommand can have its own help.

### 4.1. Describe Concrete Behavior, Not Vague Labels

**Vague:** "`--quiet`: turns off output."

**Specific:** "`--quiet`: suppresses progress messages on stderr; data stdout is unchanged."

If the CLI actually suppresses stdout as well, say so accurately. Whenever a flag affects pipelines, users must know **which stream changes**.

### 4.2. Publish Constraints and Units

Example for a tool with timeouts:

```text
--timeout SECONDS    Maximum wait time in seconds (default 30).
--retries N          Retry count, 0..5 (default 2).
--output PATH        Write result to PATH; refuses overwrite without --force.
```

Never state that the script refuses overwrites unless the parser and file-writing logic actually enforce that safeguard. Documentation must reflect **actual tested behavior and limits**.

## 5. `--help` Should Not Run Main Work

A valuable convention:

1. `-h`/`--help` must not require positional arguments meant for main execution.
2. Help output is printed **before** the script creates/edits files, calls APIs, loads secrets, or starts the main job.
3. If help prints cleanly, the exit status is `0`.
4. If printing help fails due to I/O, that failure must be reflected in the exit status.

Bash illustration:

```bash
case "${1-}" in
  -h|--help)
    print_help
    exit "$?"
    ;;
esac

# Business logic starts here.
```

`exit "$?"` sits **immediately after** `print_help` so a logging command cannot overwrite a help-printing failure. This is only a sketch; a full parser appears later.

Design to avoid:

```bash
# Do not perform side effects before checking help:
prepare_output_directory
load_credentials
parse_help_option
```

**`-h` and `--help` are application conventions, not built-in Bash features generated for every script.** PowerShell commonly uses `Get-Help`; many CMD/Windows commands use `/?`. Match the ecosystem and document accurately.

## 6. Separate Data stdout from Diagnostic stderr

In Unix/Bash, three standard file descriptors are typically described as:

| Stream | FD | Common Contract |
| --- | --- | --- |
| **stdin** | `0` | Input passed via file or pipe if supported by CLI |
| **stdout** | `1` | Results/data intended for downstream consumers |
| **stderr** | `2` | Errors, warnings, diagnostics |

```text
                 Script or CLI
 stdin (0) ──────────────►│
                          ├────────► stdout (1): DATA
                          └────────► stderr (2): ERRORS / LOGS

 exit status: single status returned when program terminates
```

Bash example:

```bash
printf 'item=api status=ok\n'              # Write stdout
printf 'error: dữ liệu không hợp lệ\n' >&2  # Write stderr
```

When running:

```bash
bash demo-report.sh --format=tsv api | cut -f1
```

`cut` receives only the script's **stdout** through the pipe. A "Processing..." line accidentally printed to stdout gets treated by `cut` as data and breaks the pipeline.

### 6.1. Progress Must Not Leak into Machine-Readable Schemas

**Fragile output:**

```text
Đang quét các mục...
api	ok
worker	ok
Hoàn thành!
```

If `tsv` promises **exactly two fields per line**, the two Vietnamese lines at the top and bottom violate the schema.

**Better design:**

```text
stdout:
api	ok
worker	ok

stderr:
progress: đã xử lý 2 mục
```

Not every CLI needs progress output. Many tools show progress only when stderr is attached to a terminal or `--verbose` is enabled. What matters is **a clear rule that never pollutes data stdout**.

### 6.2. Argument Errors Go to stderr

Suppose a user runs:

```bash
bash demo-report.sh --format=xml api
```

A script can write:

```text
error: định dạng không hỗ trợ: xml
Usage: demo-report.sh [-h|--help] [-f text|tsv] [--] ITEM...
Try 'demo-report.sh --help' for details.
```

to **stderr**, produce no data on stdout, and exit non-zero. Common convention: **explicitly requested help** goes to stdout with code `0`, whereas **usage on invalid invocation** goes to stderr with an error code.

This is a widespread design policy, not an OS-enforced rule across every existing CLI.

## 7. Exit Status Is Also Part of the Contract

A script returns more than text; calling programs also inspect the **exit status**.

Example contract:

| Scenario | Stdout | Stderr | Exit status |
| --- | --- | --- | --- |
| Valid `--help` | Help text | Empty | `0` if printed cleanly |
| Two valid ITEMs | Two data lines | Empty | `0` if emitted cleanly |
| Missing ITEM | Empty | Error + Usage | `2` |
| Unknown option | Empty | Error + Usage | `2` |
| Unsupported format | Empty | Error + Usage | `2` |
| Error writing stdout midway | Potentially **partial data** | Potentially error message | Non-zero or signal termination |

**Code `2` is this demo's choice**, not a universal rule across all programs. Other CLIs may use `1`, `64`, or custom business codes. Document only codes **actually implemented**, rather than copying another tool's table.

### 7.1. Stderr Does Not Imply Failure

A program can print warnings to stderr and still exit `0`. Conversely, another CLI may exit non-zero while printing nothing. Check all three signals:

```bash
if bash demo-report.sh --format=tsv api; then
  printf 'Lệnh đã thành công\n' >&2
else
  status=$?
  printf 'Lệnh đã thất bại với mã %s\n' "$status" >&2
fi
```

In Bash, `if command; then` captures status directly; in the `else` branch, save `$?` **before any logging command**. Never run `echo debug` first and check `$?` afterward, or you will read `echo`'s status.

### 7.2. Is an Empty Result Set an Error?

For example, `grep` typically returns `1` when no lines match. Another reporting CLI may treat zero matches as **success with empty stdout**.

Decide explicitly:

- **Empty set is valid:** empty stdout, exit `0`.
- **Business logic requires at least one result:** choose non-zero and an explicit message.
- **Unable to read source:** I/O error, never conflated with "not found."

Across every case, help, tests, and code must agree.

## 8. Output Formats for Humans vs. Machines

**Human-readable** mode prioritizes readability; **machine-readable** mode prioritizes a stable, parseable schema.

| Property | `text` mode | `tsv` mode |
| --- | --- | --- |
| Purpose | Direct human reading | Pipeline consumer |
| Each line | `item=api status=ok` | `api<TAB>ok` |
| Header | None in demo | None in demo |
| Ordering | Preserves argument order | Preserves argument order |
| Status value | `ok` | `ok` |
| Delimiter | Per text format | Exactly one TAB |
| Stdout progress | None | None |
| Newline in Bash/Unix demo | LF | LF |

If `text` mode is not advertised as machine-readable, wording can be improved for clarity. Changing column counts or value formats in `tsv` mode, however, breaks consumers even if the table still looks fine to humans.

### 8.1. Special Characters and Delimiters

A TSV format requires a policy for values containing:

- TAB.
- Newline.
- Control characters.
- Empty fields.
- Strings that may contain delimiters.

The demo script below **restricts ITEM to ASCII codes** made of letters, digits, `_`, and `-`. With no tabs or newlines, they fit safely into TSV columns. That is a **demo constraint**; production CLIs permitting Unicode and free-form strings need proper escaping or another format.

### 8.2. CSV, JSON, and JSON Lines Require Serializers

CSV can contain:

```csv
service,message
api,"timeout, retry"
```

The comma in the second field is **data**, not a field separator. `awk -F,` is not a complete CSV parser.

For JSON, statements such as:

```bash
# UNSAFE for arbitrary unescaped strings:
printf '{"name":"%s"}\n' "$name"
```

can produce invalid JSON or alter meaning when `name` contains `"`, backslashes, or newlines. Use a proper JSON library/serializer or **strict schema validation** before emitting output.

### 8.3. Encoding, Newlines, Ordering, Locale

A machine-readable contract should specify:

- Exact encoding, e.g., UTF-8 without BOM.
- Record separator, e.g., LF (`\n`).
- Whether headers exist, field count, and column order.
- How empty values are represented.
- Numeric decimal separators, date/time formats, and timezones.
- Whether ANSI colors, symbols, or progress lines ever appear.
- Whether **ordering is guaranteed** or consumers must sort.

PowerShell 5.1, PowerShell 7, CMD, and Unix shells can differ in **default encoding/line endings** when redirecting to files. For cross-system interfaces, inspect actual bytes on the target environment.

## 9. Designing a Parser So Help and Output Stay Aligned

A parser with a clear contract:

```text
Receive argv
    │
    ▼
-h or --help? ──Yes───► Print help and exit 0
    │ No
    ▼
Read documented options
    │
    ├─ Unknown/missing value ──► stderr + Usage, exit 2
    │
    ▼
Encounter --? ────────────────► Stop reading options
    │
    ▼
Validate positional ITEM...
    │
    ├─ Invalid ────────────────► stderr + Usage, exit 2
    │
    ▼
Validate all input data
    │
    ▼
Emit schema-compliant stdout
    │
    ▼
Return code per actual result
```

**`--` is a target-program parser convention**, not quoting syntax and not automatically supported by every CLI. It allows values starting with `-` to be treated as positional arguments.

```bash
bash demo-report.sh --format=tsv -- -internal
```

Here, when supported by the parser, `--` is consumed and `-internal` becomes an ITEM.

### 9.1. Are Options Accepted After Positional Arguments?

Two commands:

```text
demo-report.sh -f tsv api worker
demo-report.sh api -f tsv
```

are not necessarily equivalent. The demo parser below **only accepts options before the first positional argument**; from the first positional argument onward, remaining arguments are treated as ITEMs. Help must state this clearly.

### 9.2. Quoting Preserves Arguments, It Does Not Disable Parsing

```bash
file='-internal'
bash demo-report.sh -- "$file"
```

`"$file"` preserves a single argument, while `--` tells the parser to stop reading options. The two mechanisms solve **two different problems**. Never build a command string containing data and run `eval`; when passing lists in Bash, prefer arrays and `"${array[@]}"`.

## 10. Complete Example: Bash CLI with Help and Output Contract

This script **only prints data**; it reads/writes no files, makes no network calls, and needs no administrative rights. It illustrates CLI design, **not real service status checks**.

Published contract:

1. Accepts `-h`, `--help`, `-f FORMAT`, `--format FORMAT`, `--format=FORMAT`, `--`.
2. FORMAT accepts only `text` or `tsv`, defaulting to `text`.
3. Requires at least one ITEM. ITEM must be non-empty and contain only ASCII letters, digits, `_`, `-`.
4. Options are parsed **only before the first positional argument**. Use `--` if the first ITEM starts with `-`.
5. Each valid ITEM emits **one line** in input order, with no header or progress.
6. `text`: `item=NAME status=ok`; `tsv`: `NAME<TAB>ok`.
7. Successful help returns `0`; invalid arguments return `2`; stdout write errors return a non-zero error status.

### 10.1. Full `demo-report.sh` File

```bash
#!/usr/bin/env bash

# Interface demo; omits set -e to handle errors explicitly.
set -u

print_usage() {
  printf 'Usage: demo-report.sh [-h|--help] [-f text|tsv] [--] ITEM...\n'
}

print_help() {
  cat <<'HELP'
demo-report.sh — Minh họa hợp đồng đầu ra cho CLI Bash

Usage:
  demo-report.sh -h|--help
  demo-report.sh [-f text|tsv] [--] ITEM...

Arguments:
  ITEM                   Mã không rỗng: A-Z, a-z, 0-9, _ và -.
                         Cần ít nhất một ITEM; giữ thứ tự đầu vào.

Options:
  -h, --help             In trợ giúp và thoát thành công.
  -f, --format FORMAT    Chọn text hoặc tsv (mặc định: text).
      --format=FORMAT    Dạng viết liền của tùy chọn dài.
      --                 Kết thúc phần tùy chọn.

Output:
  text                   Mỗi ITEM: item=NAME status=ok
  tsv                    Mỗi ITEM: NAME<TAB>ok
                         Không header hoặc progress trên stdout.
  stderr                 Thông báo lỗi và usage khi đối số sai.

Exit status:
  0                      Thành công hoặc in help thành công.
  2                      Sai tùy chọn/giá trị hoặc thiếu ITEM.
  khác 0                 Lỗi ghi stdout hay lỗi chạy ngoài dự kiến.

Examples:
  demo-report.sh api worker
  demo-report.sh -f tsv -- api worker
  demo-report.sh --format=tsv -- -internal

Options must precede the first positional ITEM.
HELP
}

fail_usage() {
  printf 'error: %s\n' "$1" >&2
  print_usage >&2
  printf "Try 'demo-report.sh --help' for details.\n" >&2
  exit 2
}

format=text

while (($# > 0)); do
  case "$1" in
    -h|--help)
      print_help
      exit "$?"
      ;;
    -f|--format)
      if (($# < 2)); then
        fail_usage "$1 cần giá trị text hoặc tsv"
      fi
      format=$2
      shift 2
      ;;
    --format=*)
      format=${1#--format=}
      shift
      ;;
    --)
      shift
      break
      ;;
    -*)
      fail_usage 'tùy chọn không được hỗ trợ'
      ;;
    *)
      # Options must precede the first positional argument.
      break
      ;;
  esac
done

case "$format" in
  text|tsv) ;;
  *) fail_usage 'FORMAT chỉ được là text hoặc tsv' ;;
esac

if (($# == 0)); then
  fail_usage 'cần ít nhất một ITEM'
fi

# Validate all inputs before printing so invalid inputs never produce
# incomplete success lines.
for item in "$@"; do
  case "$item" in
    ''|*[!abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-]*)
      fail_usage 'ITEM chỉ được gồm chữ ASCII, số, _ hoặc -'
      ;;
  esac
done

for item in "$@"; do
  if [[ $format == tsv ]]; then
    if printf '%s\tok\n' "$item"; then
      :
    else
      status=$?
      printf 'error: không ghi được stdout\n' >&2
      exit "$status"
    fi
  else
    if printf 'item=%s status=ok\n' "$item"; then
      :
    else
      status=$?
      printf 'error: không ghi được stdout\n' >&2
      exit "$status"
    fi
  fi
done

exit 0
```

**Platform:** this script uses Bash, not pure POSIX `sh`; `(($# > 0))` and `[[ ... ]]` are Bash syntax. Calling `bash demo-report.sh` picks the interpreter explicitly. For direct execution on Unix, `#!/usr/bin/env bash` works only if `/usr/bin/env` exists and Bash is on PATH; the file also needs execute permission.

### 10.2. Why Does `print_help` Use a Quoted Heredoc?

```bash
cat <<'HELP'
Nội dung nguyên văn $PATH và $(some_command)
HELP
```

Quotes around `<<'HELP'` tell Bash **not to expand variables or run command substitutions** inside the help text. Strings like `$PATH` and `$(some_command)` print literally as text examples rather than running as commands.

When using `printf`, likewise use a fixed format string. Never pass user-supplied strings directly as the **format string**, because `%`, backslashes, and format specifiers alter formatting.

### 10.3. Why Validate All ITEMs Before Printing?

```bash
bash demo-report.sh --format=tsv api 'tên có dấu cách'
```

The script rejects **the entire invocation** because the last ITEM breaks the rules. If it validated and printed item-by-item in a single loop, it would already emit `api<TAB>ok` before noticing the error. Validating all inputs upfront **prevents partial stdout from bad argument data**.

Note that I/O write errors **can still occur mid-stream**: closed pipes, full disks, or consumer failures. If business logic demands "all or nothing," use buffering/staging or a transactional protocol; `printf` alone does not provide atomicity.

### 10.4. Why Not Enable `set -e` Mechanically?

`set -e` has contextual exceptions in Bash, especially inside `if`, `&&`, `||`, functions, and pipelines. The demo checks `printf` explicitly:

```bash
if printf '%s\n' 'data'; then
  :
else
  status=$?
  printf 'error: ghi thất bại\n' >&2
  exit "$status"
fi
```

In the `else` branch, `status=$?` must be the first statement to capture the code **before** an error log overwrites `$?`. If a pipe closes and the process receives SIGPIPE on Unix, it can terminate by signal **before** the `else` branch executes; the caller's status depends on the environment and signal handling.

## 11. Sample Invocations and Expected Outputs

Assuming the entire script is saved as `demo-report.sh` in a test directory. Below we invoke **Bash explicitly** so `+x` on the file is unnecessary.

### 11.1. Printing Help

```bash
bash demo-report.sh --help
```

Output is the help text, **no `item=...` records**, no files created, and exit status `0` when printed cleanly.

### 11.2. Default Format

```bash
bash demo-report.sh api worker
```

Stdout:

```text
item=api status=ok
item=worker status=ok
```

Stderr is normally **empty**; each ITEM produces exactly one line.

### 11.3. TSV Format

```bash
bash demo-report.sh -f tsv api worker
```

Stdout holds two records with **a literal TAB character** between fields:

```text
api	ok
worker	ok
```

On Unix, extract the first column:

```bash
bash demo-report.sh --format=tsv api worker | cut -f1
```

Output:

```text
api
worker
```

Because stdout contains no progress or error messages, `cut` receives only valid data lines.

### 11.4. Codes Starting with a Hyphen `-`

```bash
bash demo-report.sh --format=tsv -- -internal
```

The parser consumes `--`, after which `-internal` is treated as an ITEM and produces `-internal<TAB>ok`. Conversely:

```bash
bash demo-report.sh -internal
```

is rejected as an unsupported option. **Quoting `'-internal'` does not replace `--`** because Bash strips quotes before the parser sees the string.

### 11.5. Argument Errors Emit No Data

```bash
bash demo-report.sh --format=xml api
bash demo-report.sh
bash demo-report.sh --unknown api
bash demo-report.sh --format=tsv api 'có dấu cách'
```

Under the demo contract, each prints an error/Usage on stderr, leaves stdout **empty**, and exits `2`. Rejecting Vietnamese characters in ITEM here is an **illustrative constraint to keep the TSV schema simple**, not a limitation of Bash or TSV itself.

## 12. Testing stdout, stderr, and Exit Status Independently

Watching terminal output **is not enough** to verify a CLI honors its contract. Capture stdout, stderr, and the exit code separately.

Bash example using an **isolated temporary directory**, avoiding overwriting project files:

```bash
(
  demo_dir="$(mktemp -d)" || exit 1
  trap 'rm -r -- "$demo_dir"' EXIT

  # Run only when ./demo-report.sh is the verified illustrative script.
  bash ./demo-report.sh --format=tsv api worker \
    > "$demo_dir/stdout.txt" \
    2> "$demo_dir/stderr.txt"
  status=$?

  printf 'Exit status: %s\n' "$status"
  printf 'Số dòng stdout: '
  wc -l < "$demo_dir/stdout.txt"
  printf 'Số byte stderr: '
  wc -c < "$demo_dir/stderr.txt"
)
```

Expected result:

```text
Exit status: 0
Số dòng stdout: 2
Số byte stderr: 0
```

`wc -l` counts **newline characters**, not whether TSV fields are valid. Contract tests should also inspect **column values** and exact byte formatting.

### 12.1. Invalid Argument Case

```bash
(
  demo_dir="$(mktemp -d)" || exit 1
  trap 'rm -r -- "$demo_dir"' EXIT

  bash ./demo-report.sh --format=xml api \
    > "$demo_dir/stdout.txt" \
    2> "$demo_dir/stderr.txt"
  status=$?

  printf 'Exit status: %s\n' "$status"
  printf 'Số byte stdout: '
  wc -c < "$demo_dir/stdout.txt"
  printf 'Nội dung stderr:\n'
  cat < "$demo_dir/stderr.txt"
)
```

Expect `status=2`, zero stdout bytes, and stderr containing a format error and Usage line. Avoid locking down exact stderr punctuation as a **machine-readable API** unless the tool deliberately publishes a stable error-message schema.

### 12.2. Help Page Must Have No Side Effects

For real tools capable of reading secrets or calling networks, test `--help` in an isolated environment:

1. Run inside a temporary directory containing no sensitive files.
2. Supply dummy config and test environment variables without real credentials.
3. Verify no files or external state were altered.
4. Confirm stdout holds help and stderr is empty under normal conditions.
5. Confirm exit code `0` when help prints successfully.

Never assume an unverified tool's `--help` is safe simply because it accepts `--help`. The demo above creates no files or network calls; the test harness writes files solely **to capture test output** inside a temporary folder, distinct from CLI side effects.

### 12.3. Suggested Test Matrix

| Case | Invocation | What to Check |
| --- | --- | --- |
| Short help | `-h` | stdout help, status `0` |
| Long help | `--help` | stdout help, status `0` |
| Default | `api` | One text line |
| TSV | `--format=tsv api` | One line, two tab-separated fields |
| Separated option form | `--format tsv api` | Equivalent to `=` form |
| Multiple items | `api worker` | Two lines in order |
| `--` marker | `-- -internal` | `-internal` treated as ITEM |
| Missing ITEM | No arguments | stderr, status `2`, empty stdout |
| Unknown option | `--unknown` | stderr, status `2` |
| Missing format value | `--format` | stderr, status `2` |
| Bad format | `--format=xml api` | stderr, status `2` |
| Empty ITEM | `''` | stderr, status `2` |
| ITEM with tab/newline | Control characters | stderr, status `2` |
| ITEM with space | `'a b'` | stderr, status `2` |

Do not rely on **interleaved ordering when merging stdout and stderr** into a single log; the two streams have independent buffering. Inspect them separately.

## 13. Dynamic Script Names in Help Output

Some tools want to display their actual invoked command name:

```bash
script_name=${0##*/}
printf 'Usage: %s [OPTIONS] ITEM...\n' "$script_name"
```

`${0##*/}` extracts everything after the last `/` in `$0` via **Bash/POSIX sh parameter expansion**, avoiding calling `basename` just to print Usage.

However:

- When invoked through a wrapper or symlink, `$0` may reflect the invoked name rather than the underlying file path.
- When **sourcing** a script, `$0` usually remains the parent shell/script name, not the sourced file's path.
- For an installed command like `mytool`, using the **canonical interface name** is often clearer than long paths or internal names.
- Use `printf 'Usage: %s ...\n' "$script_name"` so dynamic values are never parsed as a **format string**.

The demo keeps the fixed name `demo-report.sh` for test predictability. In real products, choose display naming matching your installation and documentation.

## 14. Separating Human Mode from Machine Mode

A real-world CLI might offer:

```text
mytool --help
mytool --version
mytool --format=jsonl ...
mytool --verbose ...
mytool --quiet ...
```

Not every CLI needs all of these flags. **Document only implemented options**, and clarify which streams or exit codes each affects.

### 14.1. `--verbose` and Progress

When adding `--verbose`, decide:

- Do logs go to **stderr**, stdout, or a separate file?
- Could logs reveal sensitive paths, tokens, environment variables, or usernames?
- Should timestamps and timezones be included, and is log schema fixed?
- Are lines capped when processing millions of items?
- If piped, are ANSI color codes omitted from data?

Progress output adds overhead, risks exposing info, and alters outputs if mixed into stdout. Never assume pretty terminal display means downstream machine consumers parse valid data.

### 14.2. `--quiet` Must Not Hide Real Errors

A sound design allows `--quiet` to suppress progress and unnecessary success messages on stderr while **preserving data stdout and critical errors**. Completely silencing stderr requires an explicit flag or contract, as it heavily impacts diagnostics.

Never scatter `2>/dev/null` or `|| true` to make failing tasks appear successful. Exit codes, data, and diagnostics must be handled deliberately.

### 14.3. `--version` Is Also an Interface

Example:

```text
mytool 1.2.0
```

Specify which stream it prints to, whether build metadata appears, and its success exit status. If dependency-checking scripts parse version output, **never silently alter its format** and break automated checks.

### 14.4. Help Can Be Translated; Schemas Must Not Shift Arbitrarily

"Examples" can be translated to "Ví dụ" or polished for readability. Consumers, however, must rely on published `tsv`, `jsonl`, or object APIs, **never parsing `--help` text as a data source**.

## 15. Contracts and Cross-Version Compatibility

When external systems depend on a CLI, the following changes can be **breaking changes**:

| Change | Potential Consequence |
| --- | --- |
| Adding progress lines to TSV stdout | Consumer mistakes prose for a record |
| Changing `ok` to `OK` | Case-sensitive filters fail |
| Adding a third column unannounced | Column-count checks or schema parsers fail |
| Changing default record ordering | Diff tests and order-dependent consumers break |
| Changing empty-set status from `0` to `1` | `&&`, `||`, and retry branches flip behavior |
| Allowing unescaped tabs/newlines in ITEM | Corrupts field and record delimiters |
| Switching LF/UTF-8 to CRLF/UTF-16LE | Consumers receive incompatible bytes |
| Renaming `--format` to `--output-format` | Scripts calling old option fail |

### 15.1. Safe Evolution Practices

1. Treat help, output schemas, and exit statuses as **public tool documentation**.
2. Update code, help, and tests **in the same change**.
3. When a schema must change, **version the format** or add a new option instead of changing silently.
4. Preserve backward compatibility during migration periods if consumers depend on it.
5. Test on the exact target interpreter, shell options, locale, encoding, and CI runner.

Small internal scripts carry lighter obligations than public services. Even internally, though, one unexpected line on stdout can break a colleague's automation job.

## 16. PowerShell: Help and Object Pipeline Contracts

PowerShell has its own help system for cmdlets and functions. Instead of parsing `--help` manually like Bash, use **comment-based help** and `Get-Help` for functions.

Example:

```powershell
function Get-DemoReport {
    <#
    .SYNOPSIS
    Returns illustrative status information for each item.

    .DESCRIPTION
    Emits objects with Item and Status properties.
    Does not read or modify files.

    .PARAMETER Item
    One or more item codes to output.

    .EXAMPLE
    Get-DemoReport -Item 'api', 'worker'
    #>
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [string[]]$Item
    )

    foreach ($name in $Item) {
        [pscustomobject]@{
            Item   = $name
            Status = 'ok'
        }
    }
}

Get-Help Get-DemoReport -Full
Get-DemoReport -Item 'api', 'worker'
```

This function emits **PowerShell objects**, not TSV lines. Downstream PowerShell pipelines should inspect **properties** rather than parsing column-aligned text:

```powershell
Get-DemoReport -Item 'api', 'worker' |
    Where-Object { $_.Status -eq 'ok' } |
    Select-Object -ExpandProperty Item
```

Output is the two strings `api`, `worker`. Rendering objects as a table in a terminal is a **host formatting step**, not an immutable byte schema.

### 16.1. Success, Error, and Verbose Streams

| Need | Typical PowerShell Mechanism |
| --- | --- |
| Emit objects into success pipeline | Emit objects directly or use `Write-Output` |
| Report non-terminating error | `Write-Error` per error contract |
| Raise terminating error | `throw`, or `-ErrorAction Stop` on relevant cmdlet |
| Log when verbose is enabled | `Write-Verbose` |
| View function/cmdlet help | `Get-Help Command-Name -Full` |

**Never use `Write-Host` as a data API for downstream parsing.** It targets host display and interacts with the information stream in modern PowerShell, unlike returning objects through the success pipeline.

For cmdlets, a **non-terminating** error may bypass normal `try/catch` unless promoted to a terminating error. Design error contracts around **PowerShell's error mechanics**, rather than copying Unix exit-code assumptions.

### 16.2. Exporting Data Outside PowerShell

PowerShell provides `ConvertTo-Json`, `ConvertTo-Csv`, `Export-Csv`, `Set-Content`, `Out-File`, etc. Example:

```powershell
Get-DemoReport -Item 'api', 'worker' |
    ConvertTo-Json
```

`ConvertTo-Json` serializes objects into JSON text. When feeding JSON to external systems, specify **serialization depth, array representation, encoding, and newlines**, and verify on the real PowerShell edition.

**Windows PowerShell 5.1 and PowerShell 7+ differ in default encodings** when redirecting or writing files. Any CLI promising stable output bytes must pick encoding deliberately rather than trusting terminal display.

### 16.3. PowerShell Error Status Is Not Just `$LASTEXITCODE`

- `$?` is a Boolean indicating whether the last PowerShell command/pipeline succeeded under PowerShell rules.
- `$LASTEXITCODE` holds the exit code of the last native program or eligible script call.
- A function emitting `{ Status = 'failed' }` **does not automatically make `$LASTEXITCODE` non-zero**.
- For scripts run via `pwsh -File`, authors can use `exit N` to return a process code per policy. `Get-Help` or a function normally does not share the same exit-code contract as a native executable.

When integrating PowerShell with Bash/CMD, distinguish **objects in a PowerShell pipeline**, **serialized text**, **error records**, and **process exit codes**.

## 17. CMD/Batch: Implementing Help Using Batch Mechanics

Many CMD/Windows commands use `/?` to display help; a `.cmd` file can implement `/?`, `--help`, or other flags itself.

Minimal `.cmd` example:

```bat
@echo off

if /I "%~1"=="/?" goto help
if /I "%~1"=="--help" goto help
if "%~1"=="" goto missing

echo item=%~1 status=ok
exit /b 0

:help
echo Usage: demo-report.cmd [/?] NAME
echo   NAME   Ten mot muc.
exit /b 0

:missing
echo error: missing NAME 1>&2
echo Usage: demo-report.cmd [/?] NAME 1>&2
exit /b 2
```

This illustrates **branching and exit codes only**, not a parser safe for arbitrary inputs or full quoting/special-character cases. It handles one argument, defines no TSV schema, and does not guard against metacharacters such as `&`, `|`, `>`, `<`, `%`, or `!`.

**Key differences from Bash:**

- `%1`, `%~1`, and `%*` belong to batch parameter mechanics, not `"$@"`.
- `1>&2` in CMD redirects messages to stderr.
- `exit /b N` returns a code from the batch/calling context.
- Inside `(...)` blocks, `%VAR%` may be **expanded at block parse time**; delayed expansion `!VAR!` has different rules and can alter data containing `!`.
- CMD does not auto-generate help for `.cmd` files. Options like `/?` are implemented by the target command or script.

If parsing complex untrusted arguments and producing standard JSON/CSV on Windows is needed, a dedicated program or PowerShell is far easier to test than pure batch.

## 18. Common Errors and Diagnostic Guide

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| `--help` demands database connection | Help checked too late | Handle help before business logic |
| `--help` creates empty output file | Output opened/redirected before mode decision | Avoid side effects when printing help |
| Argument errors appear on stdout | Diagnostics mixed onto data stream | Print errors and Usage to stderr, exit non-zero |
| TSV contains "Processing..." | Progress printed to stdout | Move to stderr or suppress in machine mode |
| Parser rejects `--format=tsv` | Only one value-passing form implemented | Align help and parser; test both forms |
| ITEM `-demo` parsed as option | `--` not supported or omitted | Implement and document end-of-options |
| TSV columns shift on tabs | Content not validated/escaped | Disallow control chars or choose escaping format |
| JSON breaks on strings containing `"` | Hand-concatenated JSON strings | Use standard serializer or strict validation |
| Exits `0` despite main failure | `printf`/cleanup overwrote `$?` | Save status immediately and return saved code |
| Zero matches treated as I/O error | Did not separate no-match from I/O failure | Define empty-result policy explicitly |
| Column change breaks legacy consumers | Machine format changed unexpectedly | Preserve schema or version it |
| Help documents unimplemented option | Docs maintained separately without regression tests | Verify help and parser parity |
| Secrets leak into stderr | Printed raw tokens, arguments, or env vars | Restrict error details, mask sensitive values |
| PowerShell output has wrong encoding | PS 5.1 vs 7+ default encoding differences | Pick encoding explicitly and inspect bytes on target |
| Batch mishandles `!` or `%` | CMD delayed expansion and quoting rules | Test edge data; avoid batch for complex parsing |
| CI sees help pass yet runtime fail | Business execution path untested | Test help, success, errors, and dependencies separately |

### 18.1. Six-Step Review Checklist

1. **Read help as a newcomer:** can you invoke it accurately without inspecting source code?
2. **Compare help with parser:** do options, defaults, positionals, `--`, and constraints match?
3. **Separate stdout/stderr:** does a pipeline receive only schema-compliant data?
4. **Capture status immediately:** what codes return on success, missing args, zero data, and I/O errors?
5. **Test edge inputs:** empty strings, spaces, leading `-`, Unicode, control characters, early closed pipes.
6. **Check side effects and environment:** does `--help` leave data untouched; are paths/files/network allowed?

## 19. Practice Exercises with Solutions

### Exercise 1 — What Must a CLI Publish?

A script parses arguments yet lacks documentation.

**Question:** For others to integrate safely, which minimum areas must be described?

**Answer:** Input syntax (options, positionals, stdin), stdout/schema, stderr/diagnostics, exit status, and any side effects. For machine-readable formats, add encoding, newlines, field boundaries, and ordering.

### Exercise 2 — Reading Usage Notation

```text
Usage: tool [-v] [--format text|tsv] [--] ITEM...
```

**Answer:** `-v` is optional; `--format` accepts `text` or `tsv`; `[--]` is an optional end-of-options marker; `ITEM...` requires at least one ITEM. `[` and `]` are documentation symbols, not literal characters to type.

### Exercise 3 — What Should Successful Help Return?

A user runs `tool --help`; help prints completely.

**Answer:** A standard CLI contract prints help to **stdout** and exits `0` without running main business logic. If an I/O error prevents printing help, it must not report success.

### Exercise 4 — Why Does Progress Break Data?

```text
Starting...
api	ok
worker	ok
Done.
```

**Answer:** If the TSV contract demands two fields per line, `Starting...` and `Done.` violate the schema. Move progress to stderr or suppress it in machine output.

### Exercise 5 — Invalid Input on the Final ITEM

```bash
bash demo-report.sh --format=tsv api worker 'có dấu cách'
```

**Question:** Why does the parser validate every ITEM before printing?

**Answer:** So it does not print `api`/`worker` records before failing on the third ITEM. Under the demo contract, argument errors keep stdout empty and exit `2`. Mid-stream stdout I/O errors can still leave partial output.

### Exercise 6 — ITEM Starting with a Hyphen

```bash
bash demo-report.sh --format=tsv -- -internal
```

**Answer:** The parser consumes `--` to end options; `-internal` becomes an ITEM and outputs one record. No record is emitted for `--` itself.

### Exercise 7 — Designing Argument Error Signals

`tool --format=xml api` is unsupported. Specify the three response signals.

**Suggested Answer:** Empty stdout; stderr stating unsupported format plus Usage; exit `2` per the illustrative tool's contract. A successful `printf` writing the error must not turn a usage error into exit `0`.

### Exercise 8 — Why Not Build JSON from Arbitrary Strings?

```bash
printf '{"name":"%s"}\n' "$name"
```

**Answer:** Quotes, backslashes, and control characters inside `$name` must be escaped properly; otherwise JSON becomes syntactically invalid or alters meaning. Use a standard serializer or strict schema validation.

### Exercise 9 — Checking All Three Outputs Independently

**Task:** Run a script, capturing stdout, stderr, and exit status without overwriting project files.

**Suggested Answer:**

```bash
(
  tmp="$(mktemp -d)" || exit 1
  trap 'rm -r -- "$tmp"' EXIT

  bash ./demo-report.sh --format=tsv api \
    > "$tmp/out" 2> "$tmp/err"
  status=$?

  printf 'Exit status: %s\n' "$status"
  printf 'Số byte stdout: '
  wc -c < "$tmp/out"
  printf 'Số byte stderr: '
  wc -c < "$tmp/err"
)
```

Run only after verifying `demo-report.sh` is the intended sample script. `status` is captured immediately before logging or counting commands.

### Exercise 10 — How Do PowerShell Objects Differ from Text Tables?

**Question:** Why is a function emitting `[pscustomobject]` usually easier to integrate than printing column-aligned tables?

**Answer:** Downstream PowerShell can read `.Item` and `.Status` properties directly without measuring whitespace in formatted tables. When data leaves PowerShell, serialize it into a published format.

### Exercise 11 — Is an Empty Set a Failure?

A log filter receives a valid pattern yet finds no matching lines.

**Answer:** Depends on business rules. If empty results are normal, emit empty stdout and exit `0`. If at least one record is mandatory, use a non-zero code. Always separate **not found** from **unreadable source**.

### Exercise 12 — What Is a Breaking Change?

A new version appends `Report completed!` to the end of `--format=tsv` stdout.

**Answer:** This is a breaking change because stdout was contracted to emit **only two-field TSV records**. The added line violates the schema. Move it to stderr per contract or restrict it to human-readable mode.

## 20. Summary

- **A CLI is an API:** help, parameters, stdin, stdout, stderr, exit codes, and side effects are all commitments.
- **Help must be self-contained:** include Usage, options, defaults, positionals, examples, schema, and exit codes. `--help` should cause zero side effects and exit `0` when printed cleanly.
- **Stdout is for data; stderr is for errors/diagnostics.** Never mix progress prose into CSV, TSV, or JSONL unless permitted by contract.
- **Machine-readable schemas must be explicit:** field counts, delimiters, escaping, headers, newlines, encoding, ordering, and empty-data representation. Never hand-concatenate strings instead of using CSV or JSON parsers/serializers.
- **Exit status is an independent signal.** Exit codes do not automatically mirror whether stderr was written; check and capture status immediately.
- **Help and parser must agree:** long/short options, `--`, values, positional ordering, and constraints all need tests.
- **PowerShell has help and object pipelines; CMD has its own batch parser.** When crossing platforms, account for streams, error codes, and encoding.
- **Test contracts like an integrator:** verify success, usage errors, help, edge data, early closed pipes, shell versions, and CI runners before release.
