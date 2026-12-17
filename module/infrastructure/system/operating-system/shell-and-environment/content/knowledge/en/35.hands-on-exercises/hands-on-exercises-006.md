# Writing a Script That Accepts Parameters and Produces Clear Output

A reliable automation script must answer three questions: **what data it accepts**, **what data it emits**, and **how it reports success or failure**. A script that works only when run manually with a familiar set of arguments is not ready for CI, pipelines, cron, SSH, or invocation from other programs. For instance, `./report.sh alpha beta` might print two lines cleanly, yet will it preserve `"alpha beta"` as one value, report missing parameters properly, write errors to stderr, and return stable exit codes?

In the **Hands-On Exercises** chapter of module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, we build a small, testable CLI program: accepting options and positional arguments, preserving quoting, managing environment/`PATH`, separating stdout from stderr, and using transparent exit codes. The lesson applies module skills: shells, paths, quoting, environment variables, I/O streams, pipelines, and testing. The primary track uses **Bash**, then compares **POSIX `sh`** and **PowerShell**; never assume a Bash script runs in CMD or Fish merely because they all show a prompt.

> **Practice safety:** Strings like `alpha`, `report final.txt`, and `DEMO_VALUE` are dummy data. The main examples write only to **stdout/stderr**, without modifying the system, making network calls, or touching files. When creating script files, create them only in a private directory you are authorized to use, without overwriting existing scripts or profiles. Never pass real passwords/tokens as arguments because they can appear in shell history, process inspection, and logs.

## 1. Objectives and completion criteria

After this lesson, you can:

1. Write a **CLI contract** before coding: invocation syntax, option names, ordering, valid inputs, outputs, and exit codes.
2. Receive positional arguments accurately with `"$@"` and `$#`; distinguish **no argument** from **passing `""`**.
3. Parse `--prefix VALUE`, `--prefix=VALUE`, `--format lines|count`, `-h`/`--help`, and `--` in Bash.
4. Emit syntax errors to **stderr**, provide `--help`, and return conventional exit codes.
5. Use `printf` with **fixed format strings** to avoid `echo -e`, word splitting, and format-string surprises.
6. Validate inputs before emitting output, avoiding partial output when inputs are already known to be invalid.
7. Set clear limits for line-based output: detect control characters and recommend JSON/encoding when data needs newlines.
8. Test success paths, error paths, empty arguments, option-like values, Unicode, and pipeline consumers.
9. Distinguish stdout/stderr, data vs diagnostic messages, and understand pipeline status and `pipefail`.
10. Write an idiomatic PowerShell alternative instead of literally translating Bash grammar into PowerShell.
11. Know when to pick Bash, POSIX `sh`, PowerShell, or an external program with a parser library.
12. Self-evaluate the clarity, safety, and reusability of a script.

**Passing criteria:** Callers never have to guess usage; the script preserves argument boundaries; every error path has deterministic behavior; stdout has a stable schema; stderr is reserved for diagnostics; automated tests verify both **content and exit codes**.

## 2. Running exercise: the `args-report` CLI

You will build an illustrative Bash script named `args-report.sh`. It reports caller-supplied strings **without accessing files bearing those names**. For example, `report final.txt` here is merely **an argument**, not a file required to exist.

### 2.1. Required syntax

```text
args-report.sh [--prefix VALUE | --prefix=VALUE]
               [--format lines|count | --format=lines|count]
               [--] ITEM...
args-report.sh -h
args-report.sh --help
```

Options appear **before** positional arguments. After `--`, every string is treated as a positional item, even strings beginning with `-`. `ITEM...` means **at least one** element, and an empty string `""` is a valid element. `--help` is recognized only while still in the option-parsing section.

| Element | Default | Meaning |
| --- | --- | --- |
| `--prefix VALUE` | Empty string | Prepends prefix to each item in `lines` mode |
| `--prefix=VALUE` | Empty string | Equivalent `=`-attached form |
| `--format lines` | `lines` | Writes count and each item to stdout |
| `--format count` | — | Writes only `count=N` to stdout |
| `--format=VALUE` | `lines` | Attached `=` form |
| `-h`, `--help` | — | Prints usage to stdout, exits `0` |
| `--` | — | Ends options section |
| `ITEM...` | Required | At least one item; preserves spaces and empty strings |

### 2.2. Stdout contract

For invocation:

```bash
bash ./args-report.sh --prefix 'demo:' 'alpha beta' ''
```

stdout must be **exact**:

```text
count=2
item[1]=demo:alpha beta
item[2]=demo:
```

For:

```bash
bash ./args-report.sh --format=count alpha beta gamma
```

stdout must be:

```text
count=3
```

Add no banners, timestamps, debug logs, or greetings on success. Every stdout record ends with a newline. The 1-based `item[n]` index follows our CLI contract, not because Bash arrays were 1-indexed.

### 2.3. Stderr and exit code contract

| Scenario | stdout | stderr | Exit status |
| --- | --- | --- | ---: |
| Valid options and data | Per selected format | Empty | `0` |
| `--help`/`-h` | Usage text | Empty | `0` |
| Missing item | Empty | Error line | `2` |
| Unsupported option | Empty | Error line | `2` |
| `--prefix`/`--format` missing value | Empty | Error line | `2` |
| `--format` not in `lines|count` | Empty | Error line | `2` |
| Value has disallowed control character | Empty | Error line | `2` |
| Stdout write failure (broken pipe / I/O error) | Possibly partial | Possibly diagnostic | Nonzero; exact code not guaranteed across OSes |

We reserve **`2` for CLI usage errors**, `0` for success, and `1` for explicitly caught print/execution errors. However, signals or runtime failures can yield other nonzero codes. **Do not claim every execution failure always exits `1`.**

### 2.4. Data constraints of the exercise

The `item[n]=VALUE` format puts one item per line. It **cannot unambiguously represent** an item containing a newline, carriage return, tab, or other control characters. Thus the script rejects **control characters** in `ITEM` and `--prefix` before writing stdout; empty strings and ordinary Unicode remain allowed.

This is a deliberate design choice. If multiline text, arbitrary bytes, or complex untrusted payloads are needed, use a schema/escaped format like JSON with a tested serializer, or a length-prefixed/NUL-delimited protocol supported by both ends. **A NUL byte cannot be placed inside a POSIX `argv` string.**

## 3. Execution diagram and testing scope

```text
                   Bash parser
  user/script: command + quotes + variables
                          |
                          v
                       argc/argv
                          |
                          v
                Bash script main "$@"
                          |
                  option parsing
                          |
                   validation
                    /         \
               invalid       valid
                  |             |
             stderr + rc=2     stdout schema
                                |
                           exit status
                                |
                            CI/caller
```

The calling program passes shell-split arguments. **Bash does not automatically understand `--prefix`**: the script defines what it means. When a caller passes a path with spaces, quoting at the caller keeps it as **one** argument; inside the script, boundaries must be preserved using `"$@"`.

### 3.1. Which layer is responsible?

| Layer | Responsibility |
| --- | --- |
| Caller shell | Quoting and expansion before invocation |
| Script interpreter | Reads shebang/body, supplies positional parameters |
| Script parser | Recognizes options, values, and operands |
| Validator | Rejects data violating the contract |
| Formatter | Writes stable output matching the schema |
| Caller/CI | Checks exit code **and** data, never only one |

### 3.2. Inputs do not imply input files

Because the script only prints argument strings, `item` can be `report final.txt`, `-x`, `*`, or `""` without any matching file existing. Conversely, if a real tool opens files, you must add **existence/permission/path-type checks and race handling** per business rules. Do not add file I/O to this exercise, as it muddies lessons on arguments and streams.

## 4. Small design before writing code

A clean CLI splits into five responsibilities:

1. `usage`: **prints usage only** to stdout; callers decide whether to redirect to stderr.
2. `usage_error`: prints fixed `error: ...` message to stderr, returns `2`.
3. `main`: parses options in order; never uses `eval`.
4. Validates **all input** before emitting the first output line.
5. Uses `printf` to emit `count=N` and `item[n]=...`, then returns the proper code.

### 4.1. Why not use `echo "$@"`?

`echo` behaves inconsistently when strings start with `-n` or contain backslashes, and printing all at once obscures argument boundaries. `"$@"` preserves each element when passing to a function/command, whereas the formatter needs to **iterate element by element** and print with a fixed format:

```bash
printf 'item[%d]=%s\n' "$index" "$value"
```

In the main CLI, we also include the prefix via `item[%d]=%s%s\n` so input is never spliced into the format string.

### 4.2. Why not use `getopts` for the main example?

`getopts` is well-suited for parsing POSIX **short options**, whereas our main options include `--prefix`, `--format`, `--key=value`, and `--`. A concise, clearly tested `while` + `case` loop is more appropriate here. A separate `getopts` example for POSIX CLI appears later; never try to force `getopts` to parse standard long options when it is not designed for that.

## 5. Complete Bash sample solution: `args-report.sh`

This is a **complete script** with no external config files, `jq`, network, or administrator privileges needed. To save and run it, create a new file `args-report.sh` in your own practice directory, enter this **exact code block** using UTF-8 and LF endings where possible; do not overwrite existing files.

```bash
#!/usr/bin/env bash
# args-report.sh - report positional arguments without changing files.
# Contract: valid => stdout + status 0; usage error => stderr + status 2.

set -u

usage() {
    printf '%s\n' \
        'Usage: args-report.sh [--prefix VALUE|--prefix=VALUE]' \
        '                      [--format lines|count|--format=lines|--format=count]' \
        '                      [--] ITEM...' \
        '       args-report.sh -h|--help' \
        '' \
        'ITEM may be empty or contain spaces; control characters are rejected.' \
        'Options must precede positional ITEM arguments.' \
        'Use -- before an ITEM that begins with a hyphen.'
}

usage_error() {
    printf 'error: %s\n' "$1" >&2
    return 2
}

main() {
    local prefix=''
    local format='lines'
    local item
    local index

    while (( $# > 0 )); do
        case "$1" in
            -h|--help)
                usage
                return 0
                ;;
            --prefix)
                if (( $# < 2 )); then
                    usage_error '--prefix needs a value'
                    return 2
                fi
                prefix=$2
                shift 2
                ;;
            --prefix=*)
                prefix=${1#--prefix=}
                shift
                ;;
            --format)
                if (( $# < 2 )); then
                    usage_error '--format needs a value'
                    return 2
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
                usage_error 'unknown option; use -- before a hyphen-leading ITEM'
                return 2
                ;;
            *)
                break
                ;;
        esac
    done

    if (( $# == 0 )); then
        usage_error 'at least one ITEM is required'
        return 2
    fi

    case "$format" in
        lines|count) ;;
        *)
            usage_error '--format must be lines or count'
            return 2
            ;;
    esac

    # Validate everything BEFORE the first result is printed.
    if [[ $prefix == *[[:cntrl:]]* ]]; then
        usage_error '--prefix contains a control character'
        return 2
    fi

    for item in "$@"; do
        if [[ $item == *[[:cntrl:]]* ]]; then
            usage_error 'ITEM contains a control character'
            return 2
        fi
    done

    if [[ $format == count ]]; then
        printf 'count=%d\n' "$#" || return 1
        return 0
    fi

    printf 'count=%d\n' "$#" || return 1
    index=1
    for item in "$@"; do
        printf 'item[%d]=%s%s\n' "$index" "$prefix" "$item" || return 1
        ((index += 1))
    done
    return 0
}

main "$@"
```

### 5.1. Recommended way to run

```bash
# Once created inside your authorized private directory:
bash ./args-report.sh --prefix 'demo:' 'alpha beta' ''
```

`bash ./args-report.sh` does not require the executable bit on Unix, though it requires Bash and read permission on the file. Running `./args-report.sh` directly relies on the **shebang** and file permissions on Unix-like systems; in Git Bash/Windows, consider the launcher and actual filesystem. Do not place scripts inside sensitive data directories just to test wildcards.

### 5.2. `set -u` and opting out of `set -e` in the example

`set -u` catches undeclared variable usage in applicable contexts. The script **omits `set -e`** so error paths return **explicitly** without relying on `errexit`'s complex exceptions. In Bash, `pipefail` applies only when pipelines exist; the main example needs no pipeline for data processing.

When `printf` hits a write error, the return status becomes nonzero via `|| return 1`. If a consumer closes the pipe early, signals/OS can make the process exit with another code; callers should treat **any nonzero outside the usage contract** as an execution failure, rather than forcing every case to `1`.

### 5.3. No persistent state changes

The script calls neither `export`, `source`, `eval`, `cd`, `rm`, nor `chmod`, opens no files, saves no history, and leaves `PATH` untouched. `--prefix` is only a local value in the script process, not an environment variable for the caller. Thus you can **experiment with dummy strings** without special privileges.

### 5.4. Why not use `$*` directly to print all items?

`"$*"` joins positional arguments into a single string, destroying boundaries when items contain spaces or are empty. `for item in "$@"` preserves **each argument** as one loop iteration. Counting `$#` is independent of string content, so `"alpha beta"` remains a single element.

## 6. Explaining each section of the script

### 6.1. The `while` loop reads options only at the start

```bash
while (( $# > 0 )); do
    case "$1" in
        --) shift; break ;;
        *)  break ;;
    esac
done
```

This abbreviated sketch shows the idea: `shift` removes one positional argument from `$1`, `$2`, ...; `break` stops option parsing. In the full script, `case` matches option branches before these two. **Once the first positional ITEM appears**, the parser stops looking for options; a later `--help` is treated as an ordinary ITEM.

### 6.2. `--prefix VALUE` requires a following argument

```bash
if (( $# < 2 )); then
    usage_error '--prefix needs a value'
    return 2
fi
prefix=$2
shift 2
```

This distinguishes a **missing value** (`$# < 2`) from an **empty string value** (`--prefix ""`, where two arguments exist). Never test `[[ -z $2 ]]` to conclude a missing argument, because an empty value can be valid per contract.

When passing an option value that looks like another option, `--prefix=--help` is less ambiguous. In the separated form, the script takes the **next argument** unconditionally as the value, even if it starts with `-`; that is an explicit design rule, not a bug.

### 6.3. `--prefix=VALUE` needs no `eval`

```bash
prefix=${1#--prefix=}
shift
```

Parameter expansion `#` with this pattern strips the **literal prefix `--prefix=`** from the front of `$1`. It executes no code inside the value. `--prefix=` yields a valid empty value. Never use `eval` or string-assembled commands to “parse” options.

### 6.4. `--` is the option/positional argument boundary

Example:

```bash
bash ./args-report.sh -- '-weird-name' '--help' ''
```

After `--`, the parser exits the option loop, so `-weird-name`, `--help`, and `""` are all items; neither help nor unknown-option errors fire. `--` is a **convention implemented by our script**, not magic built into every arbitrary CLI.

### 6.5. Validate `--format` before emitting output

```bash
case "$format" in
    lines|count) ;;
    *) usage_error '--format must be lines or count'; return 2 ;;
esac
```

Never write `count=...` before checking whether `--format` is valid. This rule is crucial when callers consume `stdout` as machine-readable data: if a script prints half a payload and then errors on a parameter, consumers might mistake truncated output for valid data.

### 6.6. Why reject control characters?

```bash
if [[ $item == *[[:cntrl:]]* ]]; then
    usage_error 'ITEM contains a control character'
    return 2
fi
```

Bash pattern `[[:cntrl:]]` matches characters in the current locale's control class, typically covering newline, carriage return, tab, and other control chars. The sample demonstrates a **human-readable line-oriented contract**, not a guarantee against every Unicode formatting or log-injection issue. Strict audit pipelines should use **structured encoding and schema validation** instead of plain text.

### 6.7. `printf` never interprets input as a format string

```bash
printf 'item[%d]=%s%s\n' "$index" "$prefix" "$item"
```

The format string is a **constant controlled by the author**. If an item contains `%s`, `%n`, backslashes, or quotes, they stay **data** for `%s`; they never become `printf` format directives. By contrast, `printf "$item"` is a common bug letting input act as a format string.

### 6.8. Exit code from the function returns from `main`

Last line:

```bash
main "$@"
```

In a Bash script run as its own process, the last command's status normally sets the script's exit status unless `exit` is called explicitly. `main "$@"` returns `0`, `1`, or `2` per our branches. If you **source** the script instead of running it as a separate process, it **executes `main` directly in the caller's shell**, altering status/defining functions; never `source` this CLI to invoke it.

## 7. Hands-on script calls: manual test cases

The commands below assume you saved section 5's code in your private practice directory as `args-report.sh`. All strings are dummy data; the script **never reads files named by those strings**.

### 7.1. Simple case

```bash
bash ./args-report.sh alpha beta
```

Stdout:

```text
count=2
item[1]=alpha
item[2]=beta
```

No stderr output on success. Inside another script, check **status immediately after the command** rather than only looking at output.

### 7.2. One space-containing argument and one empty argument

```bash
bash ./args-report.sh "report final.txt" ""
```

Stdout:

```text
count=2
item[1]=report final.txt
item[2]=
```

The quotes `""` are not part of the value; they instruct the caller shell to pass an **empty argument**. Without the empty string, `count` would be `1`.

### 7.3. Separated and `=` forms of `--prefix`

```bash
bash ./args-report.sh --prefix 'dev:' alpha
bash ./args-report.sh --prefix=dev: alpha
```

Both invocations must produce identical stdout:

```text
count=1
item[1]=dev:alpha
```

A prefix containing `%`, `$`, or spaces is **data**, not a format string or Bash code. For example, `--prefix='%-'` is valid, whereas a prefix with a tab or newline is rejected per contract.

### 7.4. `count` mode omits items

```bash
bash ./args-report.sh --format count 'a b' '' c
```

Stdout:

```text
count=3
```

Do not assume the script “skipped checking data” just because count mode omits item values. **Validation still checks every item** before emitting the count.

### 7.5. Inputs beginning with a hyphen

```bash
bash ./args-report.sh -- '-n' '--prefix' '--help'
```

Expected: `count=3`, with `item[n]` preserving `-n`, `--prefix`, `--help`. Without `--`, a leading `-n` would be rejected as an **unknown option** with exit `2`.

### 7.6. Using `--help` without items

```bash
bash ./args-report.sh --help
```

Prints usage to **stdout**, exits `0`; emits no `error:` message. In this CLI, `-h` behaves identically to `--help`. If `--help` appears **after** an item or after `--`, it is treated as a positional value.

### 7.7. Missing item

```bash
bash ./args-report.sh --format=count
```

Empty stdout; stderr:

```text
error: at least one ITEM is required
```

Exit status is `2`. A CI job must never treat this run as successful merely because stderr printed a readable message.

### 7.8. Missing option value

```bash
bash ./args-report.sh --prefix
```

Stderr:

```text
error: --prefix needs a value
```

Exit `2`. By contrast, `--prefix '' alpha` is **not missing a value**: it supplies an empty string as the prefix. Distinguish via **argument count**, not just checking if the value string is empty.

### 7.9. Invalid format

```bash
bash ./args-report.sh --format json alpha
```

Stderr:

```text
error: --format must be lines or count
```

Exit `2`, empty stdout. The script does not guess `json` just because the format name sounds reasonable; update spec, encoder, and tests before adding features.

### 7.10. Item with newline rejected before emitting output

```bash
bash ./args-report.sh alpha $'second\nline'
```

In Bash, `$'...'` can create an argument containing a newline. The script validates **all** items before printing `count`, so stderr prints `error: ITEM contains a control character`, exit is `2`, and stdout is empty. `$'...'` syntax is Bash-specific; do not assume POSIX `sh`, Fish, or PowerShell interpret it the same way.

## 8. Testing the CLI in Bash: measure both output and status

The goal is not “run it and see text appear,” but writing executable assertions. The cases below run against a **pure test script**, so it can be re-invoked to inspect each stream. **Never re-run a program with side effects solely to inspect stderr.**

### 8.1. Success case: exact stdout comparison

```bash
expected=$(printf 'count=2\nitem[1]=alpha beta\nitem[2]=\n')
actual=$(bash ./args-report.sh 'alpha beta' '')
rc=$?

if [[ $rc -eq 0 && $actual == "$expected" ]]; then
    printf 'PASS: valid arguments\n'
else
    printf 'FAIL: stdout or status mismatch\n' >&2
fi
```

Command substitution `$(...)` in Bash strips **trailing newlines** from stdout. That works in this simple example because both `expected` and `actual` normalize identically, yet it is **not a byte-for-byte comparison**. When trailing newlines matter strictly, use a test runner comparing **bytes** rather than command substitution alone.

### 8.2. Usage error: status and empty stdout

```bash
actual=$(bash ./args-report.sh --format broken value 2>/dev/null)
rc=$?

if [[ $rc -eq 2 && -z $actual ]]; then
    printf 'PASS: invalid format rejected\n'
else
    printf 'FAIL: expected usage error and empty stdout\n' >&2
fi
```

Here stderr is **intentionally discarded in a single check** to verify stdout in isolation—not advice to silence error logs in production. To verify stderr content as well, run a dedicated case on a **deterministic fixture** or use a test harness that captures both channels in one run.

### 8.3. Checking stderr message for a deterministic invocation

```bash
error_text=$(bash ./args-report.sh --prefix 2>&1 >/dev/null)
rc=$?

if [[ $rc -eq 2 &&
      $error_text == 'error: --prefix needs a value' ]]; then
    printf 'PASS: stable error message\n'
else
    printf 'FAIL: error message or status mismatch\n' >&2
fi
```

The order `2>&1 >/dev/null` is critical in Bash: stderr is pointed to where stdout **originally** went, then stdout is redirected to `/dev/null`. Inside command substitution, the captured text is **stderr**. Conversely, `>/dev/null 2>&1` discards both streams.

### 8.4. Do not detect failure merely by checking output

```bash
# ANTI-PATTERN: line output does not reveal command success or failure.
count=$(bash ./args-report.sh --format=count alpha)
printf 'got %s\n' "$count"
```

This pattern fails to capture `$?`; if the script errors after emitting partial output, the caller can misread it. Capture status **immediately after the command substitution assignment** before `printf`, or use `if output=$(command); then ... else ... fi`.

### 8.5. Checking `--` and option-shaped tokens

```bash
actual=$(bash ./args-report.sh -- '-n' '--help')
rc=$?
if [[ $rc -eq 0 &&
      $actual == *'item[1]=-n'* &&
      $actual == *'item[2]=--help'* ]]; then
    printf 'PASS: option terminator\n'
else
    printf 'FAIL: -- terminator was not respected\n' >&2
fi
```

Inside `[[ ... ]]`, pattern matching `*...*` is fine for checking fragments of **dummy data**; for more complex machine-readable formats, parse the schema instead of relying on collision-prone substring checks.

### 8.6. Testing that errors produce no partial stdout

```bash
actual=$(bash ./args-report.sh alpha $'bad\nitem' 2>/dev/null)
rc=$?

if [[ $rc -eq 2 && -z $actual ]]; then
    printf 'PASS: validated all input before output\n'
else
    printf 'FAIL: partial output on invalid input\n' >&2
fi
```

This pattern verifies a key requirement: even though the first element `alpha` is valid, the subsequent element containing a newline causes **the entire invocation to be rejected** before printing `count=2` or `item[1]`.

## 9. Testing error paths systematically

A solid test suite covers more than the happy path. Define expected **status, stdout, stderr, and zero side effects** for each case.

| Case | Arguments passed | Expected exit | What to verify |
| --- | --- | ---: | --- |
| Default | `alpha` | `0` | `count=1`, `item[1]=alpha` |
| Two items | `alpha beta` | `0` | Two `item[n]` lines in order |
| One item with space | `'alpha beta'` | `0` | `count=1`, not split in two |
| One empty item | `''` | `0` | `count=1`, `item[1]=` |
| Empty prefix | `--prefix '' alpha` | `0` | Preserves empty value, no missing-value error |
| Attached form | `--prefix=dev: alpha` | `0` | Attached matches separated form |
| Count | `--format=count alpha beta` | `0` | Only `count=2` |
| Help | `--help` | `0` | Usage on stdout, no ITEM required |
| No args | None | `2` | Empty stdout, error on stderr |
| Unknown option | `--unknown alpha` | `2` | Option not treated as item |
| Missing value | `--prefix` | `2` | Does not access `$2` when absent |
| Missing value | `--format` | `2` | Meaningful stderr |
| Bad format | `--format json alpha` | `2` | Does not guess format |
| After `--` | `-- -n --help` | `0` | All values treated as positional |
| Empty `--` | `--` | `2` | Still missing ITEM |
| `count` format with newline | `--format=count $'a\nb'` | `2` | Still validates data |
| Prefix with tab | `--prefix $'a\tb' alpha` | `2` | No partial stdout |
| Percent literal | `'100% done'` | `0` | Input not treated as format |
| Unicode | `'Tiếng Việt'` | `0` | Preserved under matching locale |
| Multiple options | `--prefix=P: --format=lines x` | `0` | Parsed in order |

### 9.1. Do not confuse `status` with stdout line count

A failing invocation can emit **no stdout** and still obey the contract (exit `2`, message on stderr). A successful run in count mode can likewise emit only one line `count=...`. Callers should check **status first**, then parse stdout according to the format.

### 9.2. Testing boundary cases

Most importantly, `""` differs from **no argument**, `--` differs from `--help`, and a path `"report final.txt"` must remain one value. Write tests at both the start and end of the list:

```bash
bash ./args-report.sh '' alpha
bash ./args-report.sh alpha ''
bash ./args-report.sh -- '' ''
bash ./args-report.sh --prefix= '' '100% done'
```

Never log full script outputs in CI if arguments on real systems could be secrets. Here, every string is dummy data.

### 9.3. What to check when a test fails?

When an assertion fails, isolate:

1. Which shell did the caller use, and did quoting alter the **argument count**?
2. Did the script actually run under Bash, or was it mistakenly run with `sh`/Fish/PowerShell?
3. Did the parser capture options/values and stop after `--`?
4. Did the validator reject bad input before output started?
5. Were stdout/stderr redirected or merged?
6. Did another command run before checking status and overwrite `$?`?

Never fix by adding random quotes. Measure **argc and each argument** in a test session with dummy data, then fix the exact faulty layer.

## 10. `"$@"`, `$*`, arrays, and forwarding arguments

Suppose a wrapper invokes the main CLI. The wrapper must preserve the boundaries of the arguments it received:

```bash
#!/usr/bin/env bash
# Illustrative wrapper; works only when args-report.sh exists.
exec bash ./args-report.sh "$@"
```

`"$@"` expands each positional argument into **a separate argument** when forwarding, including empty strings. `exec` replaces the wrapper process with the target command if successful, passing status/streams cleanly; it **does not alter the parent process's environment**.

### 10.1. Counterexample: losing boundaries with `$*`

```bash
# ANTI-PATTERN: can split one path into multiple arguments.
# bash ./args-report.sh $*
```

If the caller passes `"alpha beta"` and `""`, unquoted `$*` drops empty elements and splits on `IFS`, producing different data. Use `"$@"` instead of manual concatenation/splitting.

### 10.2. Bash arrays when adding extra options

```bash
options=(--prefix 'ci:' --format lines)
items=('report final.txt' '' '-weird')

bash ./args-report.sh "${options[@]}" -- "${items[@]}"
```

`"${options[@]}"` and `"${items[@]}"` preserve every element's boundary. Array elements **are not re-parsed as shell code**; `-weird` becomes an item because it follows `--`.

If data originates from users or the network, still validate against the contract before passing into applications. Arrays **prevent shell syntax bugs**, not SQL, JSON, path-traversal, or business-rule vulnerabilities.

### 10.3. Never use `eval` to execute a string

```bash
# ANTI-PATTERN: never do this with untrusted input.
# command_text="bash ./args-report.sh $user_input"
# eval "$command_text"
```

`eval` instructs the shell to parse **a second time** and can execute command substitutions, redirects, or commands embedded in input. Use arrays or structured spawn APIs to keep exact arguments without an unwanted second parser pass.

### 10.4. `--` is also part of the protocol

In a wrapper, `--` must be placed according to the **receiving application's** contract. Not every program supports the end-of-options marker; in our script, the `case` parser itself defines that behavior. When swapping receivers, read the real receiver's `--help`.

## 11. Stdout, stderr, pipelines, and exit codes

A well-behaved script emits a **data stream** clean enough for other tools to consume. Stdout should never contain progress banners, prompts, or debug messages; usage errors belong on stderr.

### 11.1. Consumers process only stdout

```bash
bash ./args-report.sh --format=count alpha beta | cat
```

`cat` receives the script's stdout, e.g., `count=2`. The script's stderr still goes to the terminal/CI log per current setup, not into the pipe. Never merge stderr via `2>&1` ahead of a parser expecting `count=N`, because on CLI errors `error: ...` turns into **schema-invalid input**.

### 11.2. Pipelines can mask script failures

```bash
# Even if the script exits 2, cat can still exit 0.
bash ./args-report.sh --format broken alpha | cat
```

In Bash without `pipefail`, `$?` immediately after the pipeline is normally the **last command's** status, so `cat` succeeding masks `args-report.sh`'s error.

To check all stages:

```bash
bash ./args-report.sh --format broken alpha | cat
stages=( "${PIPESTATUS[@]}" )
printf 'script=%s consumer=%s\n' "${stages[0]}" "${stages[1]}"
```

Expected: `script=2`, `consumer=0`. Snapshot `PIPESTATUS` **immediately after the pipeline**, before `printf` or another assignment.

### 11.3. `pipefail` and `set -e` exceptions

```bash
(
    set -o pipefail
    if bash ./args-report.sh --format broken alpha | cat; then
        printf 'UNEXPECTED SUCCESS\n'
    else
        printf 'PASS: failure detected\n'
    fi
)
```

With `pipefail`, aggregate pipeline status is nonzero whenever any stage fails per Bash rules; it does not preserve **every** code if multiple stages fail. If `set -e` is active, wrap expected failures in `if` or explicit status handling so the test script does not exit before assertions run.

### 11.4. Stdout write errors and early downstream close

A program already writing stdout can have its pipe closed early by a consumer such as `head -n 1`. On Unix-like OSes, `SIGPIPE`/`EPIPE` and buffering depend on timing. **Do not hardcode a single exit code** across platforms, and never treat a pipeline as successful just because the consumer read the first line.

### 11.5. When output must be machine-parsed reliably

The example's line format is easy to learn, not JSON. For complex output APIs or inputs with newlines/Unicode controls, use a proper encoder/schema and version your output contract. Never force callers to parse with brittle whitespace splits or fragile regexes. If extending the CLI, consider a `json` format backed by a serializer library instead of hand-concatenated quotes.

### 11.6. Saving output to a file is outside the script's scope

Callers may redirect:

```bash
# ILLUSTRATES WRITE/TRUNCATE SIDE EFFECT if executed:
# bash ./args-report.sh alpha > report-output.txt
```

`>` is handled by the **caller shell** and can create/overwrite the file before the script runs. The script itself never opens `report-output.txt`. When practicing, write outputs only to your private test directory and check targets to avoid overwriting real data.

## 12. POSIX `sh` variant with `getopts`: same goal, narrower scope

When targeting a system with only `/bin/sh`, write true **POSIX shell syntax**, rather than just changing the Bash shebang. The variant below is **simpler than the main CLI**: it supports only `-p VALUE`, `-h`, and positional items, without `--prefix`, `--format`, or full control-character checks. It illustrates receiving arguments via `getopts` and preserving stdout/exit codes. **Do not advertise it as sharing the Bash version's input contract.**

```sh
#!/bin/sh
# posix-args-report.sh - minimal POSIX-style CLI.

usage() {
    printf '%s\n' 'Usage: posix-args-report.sh [-p PREFIX] [--] ITEM...'
}

prefix=
OPTIND=1

while getopts ':hp:' opt; do
    case "$opt" in
        h)
            usage
            exit 0
            ;;
        p)
            prefix=$OPTARG
            ;;
        :)
            printf 'error: an option needs a value\n' >&2
            exit 2
            ;;
        \?)
            printf 'error: unknown option\n' >&2
            exit 2
            ;;
    esac
done

shift "$((OPTIND - 1))"

if [ "$#" -eq 0 ]; then
    printf 'error: at least one ITEM is required\n' >&2
    exit 2
fi

printf 'count=%s\n' "$#" || exit 1
index=1
for item do
    printf 'item[%s]=%s%s\n' "$index" "$prefix" "$item" || exit 1
    index=$((index + 1))
done
```

### 12.1. Invoking the POSIX variant

```sh
sh ./posix-args-report.sh -p 'dev:' 'alpha beta' ''
sh ./posix-args-report.sh -- '-strange' ''
```

**Note on `-p=demo:`:** With `getopts`, this attached syntax typically sets **`OPTARG` to `=demo:`**, **unlike** long option `--prefix=demo:`. To observe this difference using dummy data, run `sh ./posix-args-report.sh -p=demo: alpha`; this is a **semantic test case**, not recommended usage. Use `-p demo:` for clarity. POSIX `getopts` parses short options per its own grammar and does not natively understand `=`-style long options.

### 12.2. Role of `OPTIND` and `shift`

`getopts` updates `OPTIND` to point to the next unprocessed argument index. `shift "$((OPTIND - 1))"` discards parsed options so positional parameters retain **ITEM...**. Resetting `OPTIND=1` at top level sets clean state for standalone execution; inside sourced/repeated function calls, watch `OPTIND` scope rules per shell.

### 12.3. `getopts` does not enforce the data contract

In this POSIX variant, `ITEM` values containing newlines **are not rejected**. When machine-oriented line output is required, add validation or use a tested escaping protocol. Do not treat omitting validation as a production optimization merely because the snippet is shorter.

### 12.4. Why use `for item do`?

In POSIX shell, `for item do ... done` iterates over positional parameters when `in` is omitted. It matches `for item in "$@"; do ...; done` in intent, preserving every argument including spaces and empty strings.

### 12.5. Must test on real `/bin/sh`

A script with `#!/bin/sh` may run under `dash`, `ash`, Bash in POSIX mode, or another shell depending on OS. `sh -n` checks syntax only, proving neither runtime behavior, `getopts` edge cases, utility availability, nor encoding. Never use Bash arrays `("${args[@]}")`, `[[ ... ]]`, `local`, or `shopt` in the POSIX version.

## 13. PowerShell variant: parameter binding and object output

PowerShell does not use `"$@"`, `shift`, or Bash `case` grammar. Instead of mimicking raw `--prefix` tokens, provide an **idiomatic PowerShell function** with runtime-bound named parameters:

```powershell
function Invoke-ArgumentReport {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [AllowEmptyCollection()]
        [AllowEmptyString()]
        [string[]] $Item,

        [string] $Prefix = '',

        [ValidateSet('lines', 'count')]
        [string] $Format = 'lines'
    )

    if ($null -eq $Item -or $Item.Count -lt 1) {
        throw [System.ArgumentException]::new(
            'At least one Item is required.'
        )
    }

    if ($Prefix -match '\p{Cc}') {
        throw [System.ArgumentException]::new(
            'Prefix contains a control character.'
        )
    }

    foreach ($value in $Item) {
        if ($null -eq $value -or $value -match '\p{Cc}') {
            throw [System.ArgumentException]::new(
                'Item contains a control character or is null.'
            )
        }
    }

    'count={0}' -f $Item.Count
    if ($Format -eq 'count') {
        return
    }

    for ($index = 0; $index -lt $Item.Count; $index++) {
        'item[{0}]={1}{2}' -f ($index + 1), $Prefix, $Item[$index]
    }
}

# Safe calls with dummy strings in the current PowerShell session:
Invoke-ArgumentReport -Item @('alpha beta', '') -Prefix 'dev:'
Invoke-ArgumentReport -Item @('alpha', 'beta') -Format count
```

This snippet **defines the function inside the current PowerShell session** and calls it with dummy data. It creates no files and alters no environment variables. `-Item @('alpha beta', '')` is a two-element array. PowerShell parameter binding differs from Bash positional arguments: `-Item`, `-Prefix`, and `-Format` are resolved by the PowerShell runtime before the function body executes.

### 13.1. Same contract, different invocation syntax

| Concept | Bash CLI | PowerShell function |
| --- | --- | --- |
| Item list | Remaining `"$@"` after parsing | `[string[]] $Item` |
| Prefix | `--prefix value` | `-Prefix 'value'` |
| Format selection | `--format=count` | `-Format count` |
| Preserving spaces | `"$var"` and arrays | `@('alpha beta', '')` |
| Help form | Hand-written `--help` | `Get-Help` if comment-based help exists; general mechanism is not `--help` |
| Invalid format | `status=2` | `[ValidateSet]` raises parameter-binding error |
| Returning data | Byte/text stdout | PowerShell success output stream (objects/strings) |
| Reporting errors | `printf ... >&2`, `return 2` | `throw` terminating error; error stream |

This solves the **same problem** with each shell's native API, not a promise that every error path inside PowerShell produces **exit code `2`**. In a PowerShell function, `throw` is typically handled by `try/catch`. If packaged for CI via `pwsh -File`, add **explicit exit-status mapping** in a wrapper.

### 13.2. Why `throw` instead of just `Write-Error`?

`Write-Error` normally creates a **non-terminating error** in PowerShell; the script/caller may keep running and emit output despite the error record. When validation must halt before emitting any data, `throw` raises a **terminating error** for `try/catch` handling. Do not assume native `.exe` tools obey `-ErrorAction Stop` or match cmdlet behavior.

### 13.3. PowerShell regex for control characters

In .NET regex, `\p{Cc}` is the Unicode *Control* category. It catches characters such as tab, CR, LF, and other control codes inside strings. This is a **single-line output policy**, not a universal filter for all Unicode spoofing or bidi controls. When output feeds audits/JSON, use a supported serializer and schema.

### 13.4. Object-style PowerShell assertion

```powershell
$expected = @(
    'count=2'
    'item[1]=dev:alpha beta'
    'item[2]=dev:'
)

$actual = @(
    Invoke-ArgumentReport -Item @('alpha beta', '') -Prefix 'dev:'
)

$sameCount = $actual.Count -eq $expected.Count
$sameLines = $sameCount
if ($sameCount) {
    for ($i = 0; $i -lt $expected.Count; $i++) {
        if ($actual[$i] -cne $expected[$i]) {
            $sameLines = $false
            break
        }
    }
}

if ($sameCount -and $sameLines) {
    'PASS: PowerShell output contract'
}
else {
    throw 'FAIL: PowerShell output contract'
}
```

The `for` loop checks **every index** with `-cne` (case-sensitive not equal), avoiding unordered comparisons or duplicates slipping through. Missing, extra, differently cased, or reordered lines fail the assertion.

### 13.5. PowerShell versions and native commands

Windows PowerShell 5.1 and PowerShell 7+ differ when invoking **native executables**, passing empty arguments, and handling quotes. The sample function uses **PowerShell parameter binding**, so it does not prove every `.exe` receives an identical `argv` array. When invoking external tools, use `&`/array splatting and test on the actual target runtime; with `Start-Process -ArgumentList`, never assume array boundaries survive intact across all versions.

### 13.6. PowerShell wrapper when deterministic exit status is required

If packaging this function into a `.ps1` running in a **separate PowerShell process** for CI, a wrapper can use:

```powershell
# PSEUDOCODE .ps1 entrypoint structure; call only once function is defined.
try {
    Invoke-ArgumentReport -Item @('alpha', 'beta')
    exit 0
}
catch [System.ArgumentException] {
    [Console]::Error.WriteLine('error: invalid arguments')
    exit 2
}
catch {
    [Console]::Error.WriteLine('error: internal failure')
    exit 1
}
```

`exit` belongs in the **process/script entrypoint** where you intend to terminate and return a code to the caller; avoid running this block directly in an interactive PowerShell session if you don't want the session to close. In library functions, use `throw`/return and let the caller decide the exit code.

## 14. Testing PowerShell: data and terminating errors

After defining `Invoke-ArgumentReport` from section 13 inside a test PowerShell session, check the same cases as Bash using **PowerShell data types**.

### 14.1. Two items including an empty string

```powershell
$actual = @(Invoke-ArgumentReport -Item @('a b', ''))
$expected = @('count=2', 'item[1]=a b', 'item[2]=')

if ($actual.Count -ne $expected.Count) {
    throw 'Wrong number of output records'
}

for ($i = 0; $i -lt $expected.Count; $i++) {
    if ($actual[$i] -cne $expected[$i]) {
        throw ('Wrong output at index {0}' -f $i)
    }
}

'PASS: PowerShell preserves input items'
```

Wrap output in `@(...)` so single-item or multi-item outputs do not suffer from PowerShell scalar-unwrapping breaking `.Count`. In this example, results are **PowerShell success output strings**, not native `argv`.

### 14.2. Testing rejection before output

```powershell
$caught = $false

try {
    $null = @(
        Invoke-ArgumentReport -Item @('good', "bad`nvalue")
    )
}
catch [System.ArgumentException] {
    $caught = $true
}

if ($caught) {
    'PASS: invalid newline was rejected'
}
else {
    throw 'Expected validation failure was not raised'
}
```

In PowerShell, the double-quoted string `"bad`nvalue"` contains a newline because `` `n `` is an escape sequence; single-quoted `'bad`nvalue'` is a different literal string. **Do not substitute `Write-Error` for `throw`** when the contract demands halting immediately with zero output.

### 14.3. Parameter-binding errors can occur before the body runs

```powershell
try {
    Invoke-ArgumentReport -Item @('ok') -Format unsupported
    throw 'Unexpected success'
}
catch {
    'PASS: invalid Format did not complete successfully'
}
```

This illustrates the concept, yet a broad `catch` can **catch the `throw 'Unexpected success'` itself**, causing a false pass. A tighter test is:

```powershell
$unexpectedSuccess = $false
try {
    $null = Invoke-ArgumentReport -Item @('ok') -Format unsupported `
        -ErrorAction Stop
    $unexpectedSuccess = $true
}
catch [System.Management.Automation.ParameterBindingException] {
    # Expected: ValidateSet rejected "unsupported".
}

if ($unexpectedSuccess) {
    throw 'FAIL: invalid format was accepted'
}
'PASS: format validation'
```

When testing a function capable of raising multiple error types, catch the **specific exception type and expected condition**; never use a catch-all returning PASS for any exception.

### 14.4. Checking PowerShell stdout vs transcripts

`Write-Host`, `Write-Verbose`, `Write-Debug`, `Write-Warning`, `Write-Error`, and success output have **distinct streams** in PowerShell. A script may return objects that the console formatter renders as lines, while a transcript may record extra session noise. For machine-readable output contracts, prefer **success output as strings or schema-defined objects**, keeping diagnostics on appropriate error/verbose streams.

### 14.5. Choosing PowerShell process vs function

If a user opens PowerShell and calls a function, `throw` is handled via caller `try/catch` in the same process. If CI invokes `pwsh -NoProfile -File ./Report.ps1 ...`, that is a **separate process** and the runner receives a native exit code. Document the `.ps1` entrypoint contract: translate validation exceptions to `2` and other failures to `1`; never assume PowerShell returns those codes automatically across all launch modes.

## 15. Managing environment, PATH, and execution location

A script can pass on a laptop and fail in CI due to differences in **shell, CWD, `PATH`, locale, permissions, or executable versions**.

### 15.1. Rely on Bash explicitly

The script's shebang:

```bash
#!/usr/bin/env bash
```

selects Bash from the launcher's `PATH` on Unix-like systems with `/usr/bin/env`. `bash ./args-report.sh` invokes Bash explicitly even when the user's terminal runs Zsh or Fish. Never put Bash syntax (arrays, `[[ ... ]]`, `local`) into a file with `#!/bin/sh` hoping `sh` happens to be Bash.

### 15.2. CI `PATH` can differ from your terminal

`/usr/bin/env bash` may resolve Bash from a different `PATH` than an interactive session. In CI, declare dependencies and verify executable/version **without printing the full environment**. A check from Bash:

```bash
command -v bash
bash --version
```

`command -v` can match shell builtins/functions depending on name; when targeting an external executable, verify the actual path. In Windows PowerShell:

```powershell
Get-Command bash -ErrorAction SilentlyContinue
$PSVersionTable.PSVersion
```

Do not modify system-wide `PATH` just to run an exercise; use the launcher/runtime configured for the job.

### 15.3. CWD and relative paths

In `bash ./args-report.sh`, `./` depends on the **caller process's working directory**. If CI launches from another directory, the script can fail with `No such file or directory` before any code is parsed. Set `working-directory` or pass the script path relative to the actual workspace rather than assuming the developer's local path.

When a real script needs files located beside it, use the **specific interpreter's** script-location mechanism, mindful of path/symlink resolution edge cases; never treat a one-line `dirname "$0"` trick as an absolute guarantee across all shells, symlinks, and launchers.

### 15.4. Execute permissions and invocation style

On Unix-like systems, `./args-report.sh` normally requires execute permission and a valid shebang; `bash ./args-report.sh` requires read permission on the script and the Bash executable. On Windows/Git Bash, NTFS/ACLs, line endings, and launchers differ from Linux; CRLF can break shebangs on Unix. Never run blanket `chmod` across a repository to “fix all scripts.”

### 15.5. Encoding and locale

The exercise uses `printf` and Vietnamese UTF-8 strings. Terminal/locale encoding can affect display. `count=N` is the **argument count**, not byte count, code point count, or grapheme cluster count; the script computes no string lengths. When a byte-level protocol is needed, design and test an **explicit encoding**, rather than judging by terminal appearance.

### 15.6. No environment input required for this CLI

The script needs neither `HOME`, tokens, nor profile configs to define its output. That is a strength: identical arguments produce identical stdout/status whenever the shell and environment satisfy the contract. If adding environment fallbacks later, document precedence clearly—**CLI args > environment > config file > default** (or another documented order)—and test unset vs empty.

## 16. Security for parameterized scripts

### 16.1. `argv` and command history can leak secrets

Never invoke the script with real passwords, API tokens, private keys, or cookies as `ITEM` or `--prefix`. Even when properly quoted, `argv` can be exposed via process inspection, audits, CI logs, or shell history. For instance, `--prefix "$PASSWORD"` does not make a password invisible.

When a task requires credentials, prefer an **OS credential store/secret manager/workload identity** or a supported stdin/FD protocol with minimal access scope. Do not add `--password` merely because the parser already has a `case` loop.

### 16.2. Do not echo arbitrary input in errors

The unknown-option branch prints only a **generic message**, never echoing `$1`. That prevents an internal value starting with `-` from being echoed to stderr. Here, success output intentionally prints dummy items; for real apps handling secrets, output must be **redacted per policy**.

### 16.3. Never turn input into a format string

```bash
# ANTI-PATTERN (never use with untrusted data):
# printf "$item"

# Better:
printf '%s\n' "$item"
```

A fixed format string stops `%` characters in input from being parsed by `printf` as placeholders or escapes. That **does not eliminate** every terminal/log-injection hazard from Unicode controls or ANSI escapes; the exercise script rejects control characters, while production software needs proper output encoding.

### 16.4. Never use `eval`, never `source` user data

When forwarding `ITEM` to an external program, use arrays/`"$@"` rather than building a command string for `eval`. `source` runs file contents as shell code inside the caller's context, so it is never a safe “config reader” for untrusted files.

### 16.5. No elevated privileges needed

The script only prints strings; run as a normal user. Never reach for `sudo`/Run as Administrator to fix quoting or option-parsing bugs. If CI needs elevated privileges for other steps, keep privileges in the launcher and grant only the minimum required capability.

### 16.6. Add resource bounds if promoting to a real tool

The sample puts no cap on `ITEM` length or count beyond OS `argv` limits and shell memory. In production, enforce request size limits, item count caps, timeouts, and resource limits to prevent log flooding or DoS. Never print millions of untrusted items merely because the parser accepts them.

### 16.7. Handling partial writes

All inputs are validated before output, so *parameter* errors never produce partial stdout. Still, runtime write errors during `printf`, downstream closing the pipe, or process termination can leave partial output. If a consumer commits data, add **staging/transaction/validation** at the consumer rather than treating status `0` of the final pipeline command as proof the producer succeeded.

## 17. Organizing reproducible practice and CI

### 17.1. Safe development workflow

1. Pick a private writable exercise directory; never overwrite existing files.
2. Copy the Bash script from section 5 verbatim into `args-report.sh` with proper encoding.
3. Run a **syntax check** with `bash -n ./args-report.sh` before invoking.
4. Run success cases with dummy data and compare stdout.
5. Run failure cases, verifying **exit code and stderr**, not only message text.
6. Run tests for empty arguments, spaces, `--`, `%`, Unicode, and control characters.
7. Integrate tests into CI with pinned Bash version/toolchain.
8. When adding features, update usage help, schema, errors, and regression tests alongside the code.

### 17.2. `bash -n` does not execute code

```bash
# Syntax-checks an existing file without running main.
bash -n ./args-report.sh
```

`bash -n` catches Bash syntax errors, yet proves nothing about `--help`, argument boundaries, streams, or return codes. Conversely, `bash ./args-report.sh alpha` passing does not prove an unexecuted rare branch is free of syntax errors.

### 17.3. Minimum compatibility matrix

| Aspect | Main Bash script | POSIX `sh` variant | PowerShell function |
| --- | --- | --- | --- |
| Interpreter | `bash` | Target POSIX `sh` | Windows PS 5.1 or PS 7+ |
| Options | `--prefix`, `--format`, `--` | `getopts -p`, `-h`, `--` | Named parameters |
| Empty item | Yes | Yes | Yes with tested array binding |
| Spaces in item | Uses `"$@"` | Uses positional parameters | Uses `[string[]]` |
| Stdout lines | Formatted text | Minimal text | Success output string objects |
| CLI usage error | `2` | `2` in handled branches | Terminating error; wrapper mapping if needed |
| Reject control chars | Yes | No in short variant | Yes |
| `--help` | Yes | `-h` | PowerShell help semantics |
| CI syntax check | `bash -n` | `sh -n` | PowerShell parser |
| Execution tests | On target Bash | On target `sh` | On target PowerShell runtime |

**Do not treat the matrix as a portability certificate:** it is a checklist of things to test, not test results across all OSes. A Bash script on Git Bash/WSL/Linux faces differing filesystems, newlines, process signals, and executable lookup.

### 17.4. Keep test fixtures separate from real data

In CI, all tests use `"alpha beta"`, `""`, `'-n'`, `"100% done"`, and controlled strings. Never pull values from secret files, dump environments, or enable `set -x` around credential flows. If a secret-like marker is needed to test redaction, use a **test-generated dummy value**.

### 17.5. Never turn tests “green” by masking errors

A CI step like `bash args-report.sh --format broken x || true` makes the job succeed **even though the script exited `2`**. For tests expecting failure, assert the exact target exit code (e.g., `2`) and verify stdout is empty; any other nonzero code or unexpected output must **FAIL**.

### 17.6. Minimal regression suite for every parser edit

At minimum include: help, no args, separated/attached prefix, `lines`/`count` formats, `--`, empty string, spaces, bad format, unknown option, missing value, one control character, Unicode, and output ordering. For every case, verify **status** and **stdout schema**; for error cases, check **stderr** has accurate diagnostics and no partial output.

## 18. Diagnostic table for exercise errors

| Symptom | Possible cause | Where to check/fix |
| --- | --- | --- |
| Running Bash script in Fish errors on syntax | Fish is parsing Bash code | Run `bash ./args-report.sh`, not `fish ./args-report.sh` |
| Running via `sh` fails on `[[ ... ]]` or `local` | `/bin/sh` is not Bash | Invoke shebang interpreter or rewrite for POSIX |
| `./args-report.sh: not found` | CWD/path, execute bit, line endings, interpreter | Check location/launcher/shebang; don't guess from filename |
| `bash: command not found` | `PATH`/Bash missing in launcher | Check CI version and dependencies |
| Path with space splits into two items | Caller left variable unquoted | Use `"$path"` or quoted arrays |
| Empty argument vanishes | Wrapper used `$*` or string concat | Use `"$@"`, check `$#` and receiver |
| `--help` becomes an item | Appeared after first item or `--` | Review options-before-items contract |
| `-file` treated as an option | Hyphen-leading token before `--` | Put `--` before positional items |
| `--prefix` reports missing value | No `$2` supplied | Pass `--prefix ''` for empty value |
| `--prefix=foo` works, `-p=foo` behaves differently | Different parsers/option syntaxes | Distinguish Bash long options vs POSIX `getopts` |
| `--format json` errors | `json` unsupported | Use `lines|count`, or extend code and tests |
| `count` valid yet output unparseable | Control char, schema mismatch | Define valid data/encoding, use structured format |
| Newline errors even in `count` mode | Script validates all inputs | Intended requirement, not a bug |
| Stdout contains error text | Wrapper used `echo` without `>&2` | CLI errors belong on stderr |
| Error text mixed into piped data | Caller used `2>&1` inappropriately | Keep channels separate; merge only when consumer supports it |
| CI reports pipeline success when script exits `2` | Last consumer exited `0` | Enable `pipefail`/capture `PIPESTATUS` in Bash |
| `$?` differs after `printf` debug | Status overwritten | Save immediately after tested command |
| Script prints partial data then errors on input | Validating item-by-item while printing | Validate **all inputs upfront** |
| `echo -e` differs across machines | Echo implementation/shell differs | Use `printf` with fixed format |
| `printf "$item"` misinterprets `%s` | Data treated as format string | Use `printf '%s\n' "$item"` |
| PowerShell `-Format` fails before function body | `[ValidateSet]`/binding rejection | Catch parameter-binding error per intent |
| PowerShell `.exe` gets different empty args than function | Native argument serialization/version | Test real receiver and PowerShell mode |
| `Write-Error` does not stop PowerShell output | Non-terminating error | Use `throw`, or `-ErrorAction Stop` where suitable |
| `Get-Help` lacks full help | Function lacks comment-based help | Write PowerShell help comments |
| Bash `--help` ignored on `x --help` | Parser stopped at first item | Matches options-before-items contract |
| Test checks stdout while ignoring status | Script can exit nonzero despite output | Assert both exit code and output |
| Unicode displays corrupted on Windows | Console encoding/locale/font | Verify UTF-8/PowerShell version; don't alter input by guessing |
| CI hides stderr messages | Runner redirects/suppresses logs | Check stderr capture config and log permissions |
| Secrets leaked in output | Script prints real values | Stop debugging, rotate if exposed, redact and use dummy inputs |

### 18.1. Isolation workflow

```text
CLI gives unexpected outcome
                 |
                 v
   Verify actual shell + interpreter
                 |
                 v
   Measure argument count & boundaries
                 |
                 v
  Compare option syntax vs help/contract
                 |
                 v
    Separate stdout, stderr, exit code
                 |
                 v
    Test on minimal dummy payload
                 |
                 v
        Fix one layer accurately
                 |
                 v
    Re-run regression cases / CI
```

### 18.2. Temporary Bash probe for debugging boundaries

```bash
inspect_arguments() {
    local i=1
    local arg
    printf 'argc=%s\n' "$#"
    for arg in "$@"; do
        printf 'arg[%d]=<%q>\n' "$i" "$arg"
        ((i += 1))
    done
}

inspect_arguments 'a b' '' '-n'
```

`%q` is a Bash-specific format producing a quoted representation; it **does not protect secrets**. Never enable this probe with API tokens, passwords, or sensitive production payloads; use dummy strings only. Remove the probe before production runs so the stdout contract stays clean.

### 18.3. Do not confuse syntax errors with execution errors

A script exiting `2` for a missing item is an **API invocation error**, not a file-processing error; exiting `1` because an output pipe closed early is an **execution error**, not missing input. Proper classification helps callers decide whether to fix parameters, retry, or alert per policy. However, if a process exits due to a signal, other nonzero codes can occur: document codes **committed by the application**, rather than trying to standardize OS-controlled codes you do not control.

### 18.4. Improvements for a production-grade version

If promoting this small CLI into a shared tool, consider adding:

- Schema versioning or `--format=json` backed by a real encoder, never hand-concatenated JSON strings.
- Maximum caps on item count/size and timeouts.
- Detailed help with examples and machine-readable error codes.
- Tests for Unicode normalization, CRLF/encoding, and terminal control sequences.
- Structured logging **free of secrets**, using correlation IDs instead of raw `argv`.
- Atomicity guarantees if switching from stdout text to writing files/DBs.
- Compatibility across Bash versions or migrating to another language if parser/logic grows complex.
- Testing across Linux/macOS/Git Bash/WSL/PowerShell per actually supported platforms.

## 19. Practice exercises with solutions

The exercises below are based on the **complete Bash script in section 5**. No production data is needed. If you haven't created the file yet, solve by inspecting the code first; hands-on commands apply once `args-report.sh` is saved in an authorized test directory. Questions stating expected output assume normal Bash execution and a Unicode-capable locale.

### Exercise 1 — Writing the contract before coding

**Prompt:** A teammate wants a script to print an argument list without deciding stdout/stderr/status rules. Write four minimal rules.

**Solution:** (1) Inputs are remaining `ITEM`s after options, requiring at least one item; (2) on success, stdout follows `count=N`, `item[n]=VALUE`; (3) on CLI usage error, stdout is empty, stderr has one clear message, exit `2`; (4) help goes to stdout, exit `0`. Also specify behavior for empty arguments and hyphen-leading items, then add tests.

### Exercise 2 — A string with spaces

**Prompt:** Compare two calls:

```bash
bash ./args-report.sh 'alpha beta'
bash ./args-report.sh alpha beta
```

**Solution:** The first passes **one** argument `alpha beta`, producing `count=1` and `item[1]=alpha beta`. The second passes **two** arguments, producing `count=2`, `item[1]=alpha`, `item[2]=beta`. Quotes only preserve boundaries while the caller shell parses.

### Exercise 3 — Empty argument or no argument?

**Prompt:** Compare `bash ./args-report.sh` and `bash ./args-report.sh ''`.

**Solution:** The first lacks an `ITEM`, so stderr gets `error: at least one ITEM is required`, exit `2`, empty stdout. The second passes **one empty argument**, so exit `0`, stdout:

```text
count=1
item[1]=
```

### Exercise 4 — When does the script emit help?

**Prompt:** Predict the behavior of `bash ./args-report.sh --help` and `bash ./args-report.sh alpha --help`.

**Solution:** The first prints usage and exits `0`. The second sees `alpha` as the first positional item, so the parser stops reading options and treats `--help` as a **literal item**, per the options-before-items contract. Output is `count=2`, second item is `--help`.

### Exercise 5 — The `--` marker

**Prompt:** Pass the exact strings `-debug` and `--format` as two items without the parser treating them as options.

**Solution:**

```bash
bash ./args-report.sh -- '-debug' '--format'
```

After `--`, all remaining arguments are items; stdout is `count=2`, `item[1]=-debug`, `item[2]=--format`. No escaping of `-` is needed inside quoted strings.

### Exercise 6 — Two ways to set prefix

**Prompt:** Write two commands yielding the same `item[1]=env:alpha`.

**Solution:**

```bash
bash ./args-report.sh --prefix 'env:' alpha
bash ./args-report.sh --prefix=env: alpha
```

`--prefix VALUE` reads from `$2`, while `--prefix=VALUE` strips `--prefix=` using `${1#--prefix=}`. Both preserve the literal `:` in the prefix.

### Exercise 7 — Missing option value

**Prompt:** What status does `bash ./args-report.sh --format` return? Why not test `[[ -z $2 ]]` instead of `$#`?

**Solution:** Returns **`2`**, stderr `error: --format needs a value`, empty stdout. Checking `$# < 2` distinguishes **absent `$2`** from `$2=""`. Testing `[[ -z $2 ]]` would misclassify a present empty value as missing, and under `set -u` could error when `$2` does not exist.

### Exercise 8 — `count` format

**Prompt:** Output of:

```bash
bash ./args-report.sh --format=count 'alpha beta' '' gamma
```

**Solution:** A single line `count=3`, exit `0`; the empty argument is still counted. `count` format does not print items, yet the validator still checks every item.

### Exercise 9 — Invalid input mid-list

**Prompt:** If the second item contains a newline, can the script print `item[1]=alpha` and then report the error?

**Solution:** **No.** The script validates **all items** before the first data-emitting `printf`. Thus stdout is **empty**, stderr reports `ITEM contains a control character`, status `2`. This prevents partial output on invalid input.

### Exercise 10 — Input containing `%`

**Prompt:** Does `bash ./args-report.sh '100% done'` make `printf` treat `% d` as a format specifier?

**Solution:** No. Format `item[%d]=%s%s\n` is a constant; `100% done` is passed as **an argument to `%s`**, never re-parsed as a format string. Writing `printf "$item"` would be dangerous and produce broken output.

### Exercise 11 — Redirecting errors without polluting stdout

**Prompt:** Verify status and stdout for `--format unsupported` without printing stderr in a test case using dummy data.

**Solution:**

```bash
actual=$(bash ./args-report.sh --format unsupported alpha 2>/dev/null)
rc=$?
if [[ $rc -eq 2 && -z $actual ]]; then
    printf 'PASS\n'
else
    printf 'FAIL\n' >&2
fi
```

`2>/dev/null` in the test **only isolates stdout for assertion**. Never swallow all error messages in production, as losing diagnostics makes troubleshooting harder.

### Exercise 12 — Writing to stderr cleanly without mixing into stdout

**Prompt:** Why is `printf 'error: %s\n' "$message" >&2` better than `echo "error: $message"` in a machine-readable CLI?

**Solution:** `>&2` sends the message to **stderr**, keeping stdout purely for data. `printf` uses a fixed format and avoids `echo -e`/`-n` implementation differences. When callers pipe stdout, error text never turns into data records.

### Exercise 13 — Wrapper preserving arguments

**Prompt:** A wrapper receives `"a b"` and `""` and needs to pass them intact to the Bash CLI. Use `"$@"` or `$*`?

**Solution:** Use:

```bash
# Inside a wrapper that received positional parameters:
bash ./args-report.sh "$@"
```

`"$@"` preserves two separate elements; unquoted `$*` splits on `IFS`, drops empty strings, and triggers globbing. This is about **argument preservation**, not pretty output.

### Exercise 14 — Testing pipeline error propagation

**Prompt:** Can `bash ./args-report.sh --format wrong x | cat` give a pipeline status of `0`?

**Solution:** Yes, if Bash has not enabled `pipefail` and `cat` finishes cleanly. `args-report.sh` exits `2`, yet the final stage `cat` exits `0`. Use:

```bash
bash ./args-report.sh --format wrong x | cat
stages=( "${PIPESTATUS[@]}" )
printf 'script=%s consumer=%s\n' "${stages[0]}" "${stages[1]}"
```

`PIPESTATUS` must be snapshotted right after the pipeline. `pipefail` makes the combined status nonzero, though it does not retain every individual stage code.

### Exercise 15 — How `getopts` handles prefix in POSIX shell

**Prompt:** Why did the POSIX version use `-p demo:` rather than `--prefix=demo:`?

**Solution:** `getopts` in the example parses **short option `-p` with a value**. It does not natively parse GNU-style long options. Writing `-p=demo:` yields `OPTARG` equal to `=demo:` instead of `demo:`; use separated `-p demo:` per the POSIX variant's contract.

### Exercise 16 — PowerShell function taking a list

**Prompt:** Write a PowerShell call passing two items `alpha beta` (one item with a space) and `''`, plus prefix `dev:`.

**Solution:**

```powershell
Invoke-ArgumentReport -Item @('alpha beta', '') -Prefix 'dev:'
```

Once section 13's function is defined, the success stream emits `count=2`, `item[1]=dev:alpha beta`, `item[2]=dev:`. PowerShell uses `[string[]]` and parameter binding rather than Bash `"$@"`.

### Exercise 17 — PowerShell errors must halt before output

**Prompt:** Why use `throw` for validation errors instead of `Write-Error` in the PowerShell example?

**Solution:** `Write-Error` typically raises a non-terminating error so execution could continue emitting output; `throw` raises a **terminating error** handled by `try/catch`. In a CI PowerShell CLI, a wrapper can translate validation errors to exit `2` and internal failures to `1`; do not confuse function return behavior with process exit codes.

### Exercise 18 — Adding a new option under contract

**Prompt:** You want `--no-count-line` for `lines` mode only, omitting `count=N`. What must change without breaking existing users?

**Proposed solution:** (1) Document the option in usage with default **off**, (2) declare `show_count=1`, (3) add parser branch `--no-count-line) show_count=0; shift ;;`, (4) before output, if `format=count` and `show_count=0`, report a clear usage error rather than silently printing nothing, (5) guard the `printf 'count=%d\n'` line in `lines` mode with:

```bash
if ((show_count)); then
    printf 'count=%d\n' "$#" || return 1
fi
```

Finally, add tests for default, new option, format conflict, and empty items. This is a **proposed extension**; the base script lacks this option, so `--no-count-line` cannot be run until you edit the code in your practice directory.

### Exercise 19 — Writing a test that fails if output order is reversed

**Prompt:** In PowerShell, why not merely check “both sets have the same elements” when the contract preserves order?

**Solution:** If output is `item[2]` then `item[1]`, an unordered set comparison falsely passes. Compare **element counts and each index** using an exact string comparison, e.g.:

```powershell
if ($actual.Count -ne $expected.Count) {
    throw 'Wrong record count'
}
for ($i = 0; $i -lt $expected.Count; $i++) {
    if ($actual[$i] -cne $expected[$i]) {
        throw ('Wrong output order/content at {0}' -f $i)
    }
}
```

This snippet assumes `$actual`/`$expected` are arrays built from fixtures; it touches no real data.

### Exercise 20 — Capstone: handing off the CLI to CI

**Scenario:** A team needs to accept a variable-length list of artifact names from a pipeline—names may include spaces or empty values—without reading or writing artifact files. The tool must report clear errors so CI stops properly on misuse.

**Synthesis solution:**

1. Adopt the section 2 contract: items are **strings**, no file I/O; at least one item; options before items; `--` separates options/operands.
2. Choose Bash explicitly as the interpreter; use `#!/usr/bin/env bash` or `bash ./args-report.sh`, documenting dependency/version.
3. Parse options with `while`/`case` and `shift`, checking `$#` to separate missing values from empty values.
4. Preserve arguments with `"$@"` and Bash arrays through wrappers; never use `eval`/`$*`.
5. Validate all inputs **before printing**; reject control characters so line formatting cannot break.
6. Emit `count=N` and `item[n]=...` via `printf` with fixed formats; emit no debug banners on stdout.
7. Send usage errors to stderr and exit `2`, help to stdout and exit `0`, write/execution errors nonzero.
8. Write tests comparing exact output lines and exit statuses across success, help, errors, empty values, spaces, `-`, `%`, Unicode, and newlines.
9. In CI pipelines, keep stderr separate; enable `pipefail` or capture `PIPESTATUS` when downstream consumers exist.
10. Never pass passwords/tokens as items; logs and process arguments are not secret stores.
11. For consumers writing artifacts, apply validation/staging and publish only when both **script status and output contract** pass checks.
12. Verify zero undeclared side effects; review and run the regression matrix on the target runtime before adopting.

**Passing criteria:** Every valid command produces consistent stdout, every CLI misuse is caught with zero partial stdout, help uses the right stream, no sensitive data is logged, and callers reliably distinguish success/error via status.

## 20. Takeaways and pre-handoff checklist

### 20.1. Core principles to remember

- **Define the CLI contract before coding.** A solid script states options, positional arguments, help, defaults, stdout, stderr, and exit codes upfront.
- **Never conflate an empty argument with a missing argument.** `"$@"` preserves each value; `$#` gives the count; `""` is still an argument.
- **Quote properly in the caller shell.** `"report final.txt"` is one argument; unquoted `$path` in Bash suffers word splitting and globbing.
- **`--` is an option boundary implemented by the CLI.** It lets you pass items starting with `-` without the script's parser mistaking them for options.
- **Use `while`/`case` for small long-option parsers and `getopts` for POSIX short options.** Never expect `getopts` to parse `--prefix=value`.
- **Validate before output.** Reject bad data upfront rather than printing half a report before discovering invalid input.
- **Use `printf` with fixed format strings.** Never treat untrusted data as a format string, shell code, or `eval` input.
- **Stdout is data; stderr is diagnostics.** Never mix banners, debug lines, or exceptions into machine-readable output.
- **Exit codes carry meaning.** `0` success, `2` usage error guaranteed by this CLI, execution errors nonzero; callers must capture `$?` or equivalent immediately.
- **Error policy belongs to the application, not the shell.** Bash doesn't natively know `--format`; PowerShell's parameter binder has different semantics.
- **`pipefail` does not replace data validation.** Even if a downstream consumer exits `0`, the producer may have failed; track per-stage statuses or use structured orchestration.
- **Help is an interface.** `--help` is worthless if documentation drifts from the parser and examples go untested.
- **Practice with dummy data.** Keep tokens/passwords out of `argv`, history, CI logs, and verbose diagnostics.
- **Decouple business logic from interactive shells.** CI lacks personal terminal aliases, prompts, and interactive configs.
- **Shell, OS, version, and runtime govern portability.** POSIX `sh`, Bash, PowerShell, CMD, Zsh, and Fish do not share a single grammar.
- **Tests must verify both success and failure.** Syntax checks, output assertions, stderr assertions, and exit-code checks reinforce one another.

### 20.2. Self-assessment checklist

| Pre-handoff question | Required result |
| --- | --- |
| Is Usage syntax clear and aligned with the parser? | Yes |
| Does Help work without any positional ITEM? | Exit `0`, help on stdout |
| Does an empty item differ from a missing item? | Yes, tested |
| Are paths with spaces/Unicode and `-`-leading items handled? | Yes, per contract |
| Does the missing-option-value branch check `$#`? | Yes |
| Is the `--` option terminator supported? | Yes, tested |
| Is all input validated before printing stdout? | Yes |
| Is stdout free of debug/error text? | Yes |
| Does stderr emit safe messages without secrets? | Yes |
| Is return status checked by callers? | Yes |
| Is there at least one pipeline consumer test? | Yes |
| Are output format and control chars validated? | Yes |
| Are permission boundaries respected without unauthorized file/env edits? | Yes |
| Does a target version/OS/runtime matrix exist? | Yes |
| Are there regression tests for core failure cases? | Yes |

### 20.3. Final mental model

```text
Who is calling?        Bash / POSIX sh / PowerShell / CI / another app
       |
       v
Arguments?             Count, order, empty, quotes, wildcards
       |
       v
Options?               Defaults, key/value, --, unknown, help
       |
       v
Validation?            All data checked before stdout
       |
       v
Execution?             Clear helpers, no eval, no reckless file writes
       |
       v
Output?                Stdout schema / stderr errors / explicit status
       |
       v
Tests?                 Success + failure + edge cases + CI
```

## References

The sources below serve to verify **interpreter and utility semantics**, not as proof that every snippet was tested across every version/OS:

- [GNU Bash Reference Manual — Shell Parameters](https://www.gnu.org/software/bash/manual/html_node/Shell-Parameters.html): `$1`, `$#`, `"$@"`, positional parameters, and `shift`.
- [GNU Bash Reference Manual — The Set Builtin](https://www.gnu.org/software/bash/manual/html_node/The-Set-Builtin.html): `set -u`, `errexit`, `pipefail`, and shell state.
- [GNU Bash Reference Manual — Shell Expansions](https://www.gnu.org/software/bash/manual/html_node/Shell-Expansions.html): quoting, parameter expansion, word splitting, pathname expansion.
- [GNU Bash Reference Manual — Bourne Shell Builtins](https://www.gnu.org/software/bash/manual/html_node/Bourne-Shell-Builtins.html): `getopts`, `shift`, `printf`, and builtins.
- [The Open Group — POSIX `getopts`](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/getopts.html): standard short-option parsing and `OPTIND`.
- [The Open Group — POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html): POSIX quoting, parameters, and shell parsing.
- [Microsoft Learn — about_Functions](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_functions): defining PowerShell functions.
- [Microsoft Learn — about_Functions_Advanced_Parameters](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_functions_advanced_parameters): `[CmdletBinding()]`, mandatory parameters, and validation.
- [Microsoft Learn — about_Parameter_Binding](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parameter_binding): PowerShell parameter binding.
- [Microsoft Learn — about_Output_Streams](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_output_streams): success, error, warning, verbose, and debug streams.
- [Microsoft Learn — about_Parsing](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing): PowerShell argument mode, strings, and native commands.
- [Microsoft Learn — about_Preference_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_preference_variables): error preferences and version-specific native argument passing.
- [OWASP Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html): allowlists, input boundaries, and data validation principles.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): protecting credentials and keeping secrets out of arguments and logs.

**Conclusion:** Writing a script that takes parameters is not hard in lines of code; the challenge is making **every case predictable for callers**. Define the API, preserve argument boundaries, validate before emitting data, separate stdout/stderr, return explicit statuses, and test edge cases on the exact target interpreter. Done consistently, a small script becomes an automation building block that is **testable, reusable, and far safer**.
