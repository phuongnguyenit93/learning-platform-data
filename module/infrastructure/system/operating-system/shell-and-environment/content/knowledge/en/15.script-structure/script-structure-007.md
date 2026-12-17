# Organizing Configuration, Arguments, and the Main Flow

A script can consist of three commands and still solve a simple task. Yet once a script gains multiple options, paths, environment variables, I/O operations, error handling, and CI execution, placing all statements sequentially from top to bottom easily creates unpredictable behavior. In particular, an empty argument or a changed current directory can make the script read from the wrong data source or write to an unintended location.

This lesson belongs to the **Script Structure** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module: mastering the command-line environment via shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes; practicing Bash and PowerShell organization for safe, easily verifiable automation.

**Core focus:** clearly separate **configuration**, **arguments/parameters**, and **the main execution flow**. A well-structured script must answer: which configuration is used, why that value was chosen, when work is permitted to begin, which errors must halt execution, and how the caller knows the outcome.

After this lesson, you will be able to:

- Distinguish default values, environment variables, command-line arguments, and configuration files.
- Build a clear configuration precedence rule without silently dropping empty values or corrupting paths.
- Design the structure `usage` → `load_config` → `parse_args` → `validate` → `main` → `cleanup`.
- Use Bash functions, `"$@"`, arrays, `return`/`exit`, and consistent error codes.
- Use PowerShell `param(...)`, advanced functions, `$PSBoundParameters`, `try/catch/finally`, object pipelines, and exit codes.
- Separate data processing from logging and filesystem side effects, making testing easier.
- Distinguish "no results found," "input error," and "incomplete execution."
- Evaluate script structure using realistic test scenarios.

## 1. Why Does Structure Matter?

Consider a hastily written Bash script:

~~~bash
# Anti-pattern example; do not use for important data.
folder=$1
echo Processing $folder
find $folder -name *.log
echo Done
~~~

This short snippet holds multiple reliability flaws:

1. Never checks whether the caller supplied `$1`.
2. Unquoted `$folder` expansion can split paths containing spaces.
3. Unquoted `*.log` pattern can be globbed by the shell in the **working directory** before reaching `find`.
4. Defines no default configuration or environment override mechanism.
5. Does not check `find`'s exit code; still prints `Done` if the search fails.
6. Does not separate informational logs from result data emitted to stdout.
7. Provides no `--help` explaining the usage contract.
8. Cannot easily unit-test parsing, validation, and core processing separately.

Good structure need not be verbose; it **clarifies boundaries of responsibility**.

### 1.1. Recommended Structure Diagram

~~~text
                Caller / CI / Terminal
                          |
                          v
                 Command-line arguments
                 Environment variables
                 Default configuration
                          |
                          v
                 Load base configuration
                          |
                          v
                   Parse arguments
                          |
                          v
                  Normalize values
                  Validate inputs
                          |
                   +------+------+
                   |             |
                 Error         Valid
                   |             |
             stderr + non-zero   v
                   exit code   Main flow
                                   |
                        +----------+----------+
                        |                     |
                 Data processing        I/O operations
                        |                     |
                        +----------+----------+
                                   |
                                Results
                                   |
                        stdout / object pipeline
                                   |
                           Clean up resources
                                   |
                               Exit status
~~~

Structure may vary with project scale, yet must preserve the contract that **errors are never masked** and **main does not run while configuration is invalid**.

## 2. Three Groups of Responsibility: Config, Args, and Main

| Group | Question to Answer | Examples | What Not to Do |
| --- | --- | --- | --- |
| **Configuration** | Which defaults/settings does the script use? | Root directory, file type, log level | Read a file and immediately delete data |
| **Arguments** | What did the caller request for this run? | `--root`, `--type`, `--help` | Concatenate values into command code via `eval` |
| **Main flow** | Once inputs are valid, how does work proceed? | Scan files, summarize, emit report | Silently continue when a required step fails |
| **Validation** (boundary) | Is everything present and safe to run? | Check directory, option enum, permissions | Assume input arguments are always valid |
| **Error/cleanup** (cross-cutting) | How are failures reported and resources cleaned? | stderr, trap, catch, exit code | Print "Success" before knowing the outcome |

Even for read-only scripts, main must verify completeness of results. For mutating scripts (copy/move/delete/deploy), main especially needs a **preview** phase, scope confirmation, and an error-handling plan.

A useful design rule is: **parse and validate inputs as early as possible, perform side effects as late as possible**. This ensures usage errors return before touching the filesystem or network.

## 3. Define the Execution Contract Before Writing Code

Suppose we want a script reporting `.log` or `.txt` files under a directory. Intended interface:

~~~text
inventory-files [--root DIRECTORY] [--type log|txt] [--verbose] [--help]
~~~

Questions that must be answered upfront:

- If `--root` is omitted, where does the directory come from?
- Is the `INVENTORY_ROOT` environment variable supported?
- If the environment has a value and CLI passes a different root, which wins?
- Which values does `--type` accept? Are arbitrary patterns allowed?
- How are roots with spaces, newlines, or `[` characters passed?
- Are zero matching files **success with count 0**, or an error?
- If read permission is lacking on a subtree, may the script report "scan succeeded"?
- Does output emit filenames on stdout or only summary statistics? Where does debug output go?
- What exit codes apply for bad arguments, invalid root, or I/O errors?

An illustrative contract:

| Condition | Handling | Exit code |
| --- | --- | ---: |
| `--help` | Display usage, do not run main | `0` |
| Valid root, scan complete, files found | Output file list and count | `0` |
| Valid root, scan complete, no matches | Output `count=0` | `0` |
| Option missing value, unknown option, invalid type | Report usage error | `2` |
| Root does not exist / is not a directory | Report input error | `3` |
| Unable to create temporary resource or scan failed | Report runtime error; do not claim completion | `4` |

This is an **example internal convention**, not a universal code table for all CLIs. When integrating with other programs or CI systems, stay consistent and document the exit-code contract clearly.

## 4. Configuration Precedence: Defaults → Environment → CLI

An easy rule to remember:

~~~text
Defaults < Environment Variables < CLI Arguments
               increasing precedence
~~~

Example for the same root parameter:

| Source | Value |
| --- | --- |
| Script default | `./logs` |
| `INVENTORY_ROOT` in environment | `/srv/app-logs` |
| `--root` for this invocation | `./my logs` |

If the user passes `--root './my logs'`, CLI should win. Without CLI, if the environment sets `INVENTORY_ROOT`, use the environment variable. If both are absent, use `./logs`.

Important nuance: **precedence determines only which source is picked, not whether the value is valid**. An environment variable that is set yet empty is a condition that must be handled explicitly.

### 4.1. Do Not Conflate Unset and Empty

In Bash:

~~~bash
# Use default ONLY when the variable is unset.
root=${INVENTORY_ROOT-./logs}

# Use default when the variable is unset OR empty string.
root=${INVENTORY_ROOT:-./logs}
~~~

The two forms are not equivalent. For a path that must be non-empty, silently replacing an empty string with a default can make the script scan the wrong directory. Therefore, the examples in this lesson choose `${INVENTORY_ROOT-./logs}` and then **check for an empty root and error** if the variable was explicitly set to empty.

### 4.2. Do Not Let Defaults Depend Accidentally on CWD

`./logs` is relative to the **current working directory**, not automatically relative to the script's location. Running from cron, CI, or another directory can change the result.

Three reasonable policies exist; pick and document one:

1. Root is relative to the **caller's working directory**.
2. Root is relative to the **script's directory**.
3. Require root to be passed as an absolute or already-resolved path.

Never blindly change CWD with `cd` just to mask an unclear assumption. When a script genuinely needs its own location, Bash offers `BASH_SOURCE` and PowerShell offers `$PSScriptRoot`, though those mechanisms have edge cases with symlinks, modules, sourcing, and execution context.

## 5. Recommended Bash Script File Layout

A small-to-medium Bash script can be organized in this order:

~~~bash
#!/usr/bin/env bash
# 1. Introduction and script execution contract.

# 2. Shell options and default configuration.
set -u
set -o pipefail

# 3. Helper functions, logging, cleanup.
usage() { :; }
log_info() { :; }
cleanup() { :; }

# 4. Input parsing and validation functions.
load_config() { :; }
parse_args() { :; }
validate_config() { :; }

# 5. Business logic functions.
run_inventory() { :; }

# 6. Coordinating entry point.
main() { :; }

# 7. Invoke entry point when run as a script.
main "$@"
exit $?
~~~

The `:` function bodies here are Bash syntax placeholders, **not a complete program**. The goal is to illustrate structure rather than provide a template pretending to perform real work.

Why is this layout useful?

- **Usage** can run before touching the filesystem.
- **Parse** focuses on understanding CLI flags without unintended I/O.
- **Validate** catches errors before entering the main flow.
- **Business logic** does not need to know how CLI flags are spelled.
- **Cleanup** is defined centrally and easy to audit.
- **Main** solely orchestrates steps and determines the status.

### 5.1. Shebang and Target Shell

~~~bash
#!/usr/bin/env bash
~~~

This shebang asks to run via Bash located through `env` on `PATH`. It suits scripts needing arrays, `[[ ... ]]`, `read -d`, or `BASH_SOURCE`. On systems with an untrusted PATH, interpreter lookup must be controlled; in strict environments, use a verified Bash path.

Do not place a Bash shebang and then run `sh script.sh`: invoking `sh` directly picks the interpreter via the command, not the shebang. Likewise, avoid Bash-specific syntax in scripts labeled POSIX `sh` when portability is required.

## 6. The `usage` Function and stdout/stderr Channels

`usage` should let users inspect syntax without mutating data:

~~~bash
usage() {
    cat <<'USAGE'
Usage: inventory-files [--root DIRECTORY] [--type log|txt]
                       [--verbose] [--help]

Priority: CLI > INVENTORY_ROOT/INVENTORY_TYPE > defaults.
--root DIRECTORY   Directory to scan recursively.
--type log|txt     Choose one allowed extension.
--verbose          Print diagnostics to stderr.
--help             Show this help text.
USAGE
}
~~~

In this example, quoting `<<'USAGE'` keeps the here-document literal: variables, command substitutions, and expansions are not evaluated inside the help text.

When the user explicitly requests help:

~~~bash
usage
return 0
~~~

This is logic inside `main` or a function. When **arguments are invalid**, send the error message and usage guide to **stderr**, and return a non-zero code:

~~~bash
printf 'Error: --root requires a directory\n' >&2
usage >&2
return 2
~~~

Why separate stdout and stderr?

- `stdout` is suited for primary data or explicitly requested help.
- `stderr` is suited for error messages and diagnostic logs that must not pollute data meant for downstream programs.
- A command like `inventory-files ... > result.txt` must not turn "processing..." messages into data inside `result.txt`.

## 7. Parsing Bash Arguments with `while`/`case`/`shift`

For a small option set, writing an explicit `while`/`case` parser is easier to verify than string concatenation.

~~~bash
parse_args() {
    while (( $# > 0 )); do
        case "$1" in
            --root)
                if (( $# < 2 )); then
                    printf 'Missing value for --root\n' >&2
                    return 2
                fi
                ROOT=$2
                shift 2
                ;;
            --type)
                if (( $# < 2 )); then
                    printf 'Missing value for --type\n' >&2
                    return 2
                fi
                FILE_TYPE=$2
                shift 2
                ;;
            --verbose)
                VERBOSE=true
                shift
                ;;
            --help)
                SHOW_HELP=true
                shift
                ;;
            --)
                shift
                if (( $# > 0 )); then
                    printf 'Unexpected positional arguments\n' >&2
                    return 2
                fi
                ;;
            *)
                printf 'Unknown argument: %s\n' "$1" >&2
                return 2
                ;;
        esac
    done
}
~~~

Meaning:

1. `"$1"` is the argument at the current position.
2. `"$2"` is the option's value, read only after confirming `$#` is large enough.
3. `shift 2` consumes both the option and its value.
4. `shift` consumes a valueless flag.
5. `--` is the end-of-options convention. Since the example CLI **accepts no positional arguments**, any remaining items afterward are treated as invalid.
6. Values with spaces remain **a single value**, since the caller passes `--root "my logs"` and the script does not split `$2`.
7. Do not use `eval` to rebuild the argument list.

**Example policy:** This CLI disallows positional arguments. The `--` branch runs `shift` and errors if anything remains; when nothing remains, the `while` loop naturally exits. The complete script also includes `break` to state intent clearly. If designing a CLI with positional arguments, process the remaining `"$@"` per its own contract without re-parsing strings.

### 7.1. Values Starting with a Hyphen

Invocation:

~~~bash
inventory-files --root '-logs' --type log
~~~

With the parser above, `-logs` is assigned to `ROOT` because it sits at `$2` right after `--root`. It is not re-parsed as an option. Whether an actual directory name starts with a hyphen is a separate filesystem/CLI concern; when passing it to external tools, use an appropriate path prefix or `--`.

### 7.2. Equals Signs and Short Options

Some programs support `--root=DIR`, `-r DIR`, or `-rv`. Those are **different contracts**, not automatically present when a parser accepts only `--root DIR`. Never document `--root=...` unless code supports it.

For many options, complex types, or subcommands, consider an appropriate parser for your language and environment portability. Even when using a library, keep a dedicated validation phase.

## 8. Configuration in Bash: Load Values Without Running Business Logic

A config-loading function can simply assign variables for the run:

~~~bash
load_config() {
    ROOT=${INVENTORY_ROOT-./logs}
    FILE_TYPE=${INVENTORY_TYPE-log}
    VERBOSE=false
    SHOW_HELP=false
}
~~~

This function:

- Sets defaults with clear provenance.
- Does not invoke `find`, `rm`, `cp`, or fetch data.
- Does not change the current working directory.
- Does not assume environment values are already valid.
- Lets the CLI parser override values per **CLI takes precedence over environment**.

If the script is `source`d into an active shell, these variables can affect the current shell's environment. A complete script should therefore state clearly whether it is designed to **run as a separate process** or as a library to be `source`d. Each form carries a different side-effect contract.

### 8.1. Do Not Source Untrusted `.env` Files

Some people write:

~~~bash
# Illustrates risk only; do not run with untrusted files.
# source ./settings.env
~~~

`source` **executes the file contents as shell code**, not merely reading key=value pairs. If the file comes from users, untrusted repositories, or external apps, this can inject unwanted commands into your execution environment.

When configuration files are needed, choose a data format and dedicated parser (JSON, TOML, YAML, or syntax-restricted key=value), validate schema and permissions, and define precedence. Never use `eval` to "parse config" containing untrusted data.
## 9. Validation Is a Dedicated Phase, Not Scattered `if` Statements

Once configuration is loaded and CLI flags parsed, the script knows **the final values**. Now is the time to validate:

~~~bash
validate_config() {
    if [[ -z "$ROOT" ]]; then
        printf 'Error: root must not be empty\n' >&2
        return 3
    fi

    case "$FILE_TYPE" in
        log|txt) ;;
        *)
            printf 'Error: --type must be log or txt\n' >&2
            return 2
            ;;
    esac

    if [[ ! -d "$ROOT" ]]; then
        printf 'Error: not a directory: <%s>\n' "$ROOT" >&2
        return 3
    fi

    return 0
}
~~~

This structure checks sequentially:

1. Reject an empty root path instead of turning it into an unintended default path.
2. Restrict file type to an **allowed value set**, preventing arbitrary input from injecting patterns into `find`.
3. Verify root exists and is a directory.
4. Return consistent error codes matching the defined contract.

`[[ -d "$ROOT" ]]` does not guarantee every subtree is readable, does not guarantee root will not change, and does not prove write/delete permission. Permission and I/O errors **must be checked at the actual operation**, not only during validation.

### 9.1. Validate by Data Type, Not Just String Presence

| Input | Validation Example | Risk If Skipped |
| --- | --- | --- |
| Directory | Non-empty, is a directory, allowed by policy | Scans wrong directory or fails midway |
| Enum | Only `log`/`txt` | Unexpected pattern injection |
| Count | Integer within min/max bounds | Infinite loop, excessive allocation |
| Time window | Timestamp, timezone, start/end order | Incorrect reporting window |
| Destination path | Parent directory, permissions, overwrite, symlink | Data loss or writing to wrong target |
| Command name | Verified executable path | PATH hijacking or wrong tool execution |
| Secret | Present, yet never printed to logs | Exposure of sensitive information |

A value that **parsed cleanly** is not necessarily **valid to use**.

### 9.2. Path Transformations Need a Policy

Some scripts convert every pathname into an absolute path. That can be useful, yet requires awareness:

- `pwd -P` in Bash reports the physical current directory in applicable cases.
- `realpath` is absent on some minimal Unix systems and options vary.
- Resolving symlinks may take a path outside the intended root.
- Paths containing spaces or newlines must be **quoted when used**, whether absolute or not.
- Validating root at one point in time does not eliminate post-check changes (*TOCTOU*).

In the read-only example, we keep root per CLI semantics without risky normalization. For mutating scripts, add policies for root, mounts, symlinks, and write destinations.

## 10. Main: Orchestrate, Don't Absorb Every Detail

A well-written `main` reads like an **execution plan**:

~~~bash
main() {
    load_config

    if parse_args "$@"; then
        :
    else
        local status=$?
        usage >&2
        return "$status"
    fi

    if [[ "$SHOW_HELP" == true ]]; then
        usage
        return 0
    fi

    if validate_config; then
        :
    else
        return $?
    fi

    run_inventory
}
~~~

The steps are clear:

1. **Load:** apply defaults and environment.
2. **Parse:** apply CLI requests; on error, emit usage error and stop.
3. **Help:** show usage and exit before touching the filesystem.
4. **Validate:** proceed only when configuration is accepted.
5. **Run:** execute business flow and propagate status to caller.

Here we use `if command; then ... else ... fi` rather than hiding failures with `|| true`. Crucially, capture `$?` **in the else branch immediately after the command**, never after a print or check that changes status.

### 10.1. Do Not Confuse `return` with `exit`

- `return N` leaves a **function** and returns a status code to its caller.
- `exit N` terminates the shell/script in the corresponding context and sets the exit code.
- `"$@"` forwards **all positional parameters** with intact boundaries; `"$*"` joins arguments into one string.
- `$?` holds the status of the **most recent command**, so save it immediately when needed.
- Bash's `set -e` is not a complete exception-handling mechanism: `if`, `while`, `&&`, `||`, subshells, and functions all have special rules that must be understood before relying on it.

A steady pattern is: **functions return status, entry point sets exit status**. In larger products, `main` can be decoupled so functions can be unit-tested without terminating the test runner.

## 11. Business Logic Function: Preserve Filename Boundaries and Scan Status

Suppose `main` scans regular files ending in `.log` or `.txt`. A read-only Bash version:

~~~bash
run_inventory() {
    local count=0
    local path=''

    if TEMP_FILE=$(mktemp); then
        :
    else
        printf 'Error: cannot create temporary file\n' >&2
        return 4
    fi

    # -name takes a pattern, yet Bash does not glob it because it is quoted.
    if find "$ROOT" -type f -name "*.$FILE_TYPE" -print0 > "$TEMP_FILE"; then
        :
    else
        printf 'Error: directory scan incomplete\n' >&2
        return 4
    fi

    while IFS= read -r -d '' path; do
        if ! printf 'file=%q\n' "$path"; then
            printf 'Error: cannot write inventory output\n' >&2
            return 4
        fi
        count=$((count + 1))
    done < "$TEMP_FILE"

    printf 'count=%d\n' "$count" || return 4
}
~~~

Design notes:

- `find -name "*.$FILE_TYPE"` receives **one pattern** after `FILE_TYPE` was restricted to `log`/`txt`. Double quotes here prevent **Bash globbing**, while `find` applies the wildcard itself.
- `find -print0` emits each pathname NUL-terminated, not newline-terminated.
- Bash's `IFS= read -r -d ''` preserves filenames containing spaces or newlines.
- `printf '%q'` produces an escaped form for **human inspection**; it is not a pathname format for another machine to parse by line-splitting.
- `TEMP_FILE` stores NUL-delimited temporary output. We read it only after `find` completes successfully, rather than treating partial results as complete.
- `find` returning `0` with zero files is still a **successful scan with count 0**.
- The function only reads file info and writes a text report; it never deletes or moves source files.

### 11.1. Why Not `find | while read ...`?

~~~bash
# Do not use for arbitrary filenames:
# find "$ROOT" -type f | while read path; do ...; done
~~~

For filenames containing newlines, line-oriented `read` breaks boundaries. Even `find ... -print0 | while ...` requires accounting for the loop's **subshell** in Bash and `find`'s exit status on the left side of the pipeline.

In the example above, **completing the scan before reading the temp file** distinguishes scan failures from empty lists. Protect temporary file permissions as well, since it may contain sensitive paths.

### 11.2. Preserving Output Data Also Has Limits

If a pipeline needs machine-readable output, use NUL-delimited pathnames or a structured format with an explicit schema instead of `file=%q`. For instance, a filename with a newline is not naturally a single "line."

Even after collecting a file list, files can change between scanning and reading metadata or writing data. For high-atomicity or security-critical operations, use file-descriptor handles or transactions; `find` alone does not remove TOCTOU risks.

## 12. Cleanup: Cleaning Up Only Script-Owned Resources

The sample script creates a temporary file. Specify **which resources are owned by the script and allowed to be deleted**:

~~~bash
TEMP_FILE=''

cleanup() {
    if [[ -n "$TEMP_FILE" ]]; then
        # Delete only the temp file created by the script itself.
        rm -f -- "$TEMP_FILE" ||
            printf 'Warning: cannot remove temporary file\n' >&2
    fi
}
~~~

Never write cleanup like `rm -rf "$ROOT"/*` simply because the script processes that root. Root is **user source data**, not a temporary script resource.

When the script runs as a standalone process:

~~~bash
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
~~~

- `EXIT` triggers `cleanup` when the shell exits per trap rules.
- `INT` and `TERM` are mapped to standard signal-style exit codes in this example, triggering cleanup via `EXIT` where possible.
- `SIGKILL` and power-loss crashes cannot be trapped reliably.
- In a `source`d script, traps can alter the caller's shell. Clarify that **the script is meant to be executed**, not implicitly sourced as a library.
- Cleanup can fail; decide whether a cleanup warning affects business success.

### 12.1. Do Not Hide All Cleanup Errors

Using `rm -f -- "$TEMP_FILE"` on a specific file narrows impact. Still, if removal fails due to permissions or I/O, a warning message is better than silently swallowing errors. When handling sensitive data, leftover temp files are also a risk to log and address.

### 12.2. Proactively Manage Temporary File Lifecycle

`mktemp` is widespread on Linux/macOS, yet not all environments share identical flags or temp directory policies. On Unix-like systems, it usually creates files with restricted permissions; scripts should set `umask 077` when pathname or log privacy is required. Avoid predictable names like `/tmp/report.$$` due to race/collision risks.

## 13. Complete Example: `inventory-files.sh`

The example below is **a standalone, read-only Bash script**. It follows load → parse → help → validate → run → cleanup, uses contract-based exit codes, and preserves pathname boundaries during scans. Use it to practice in an isolated folder; do not create extra files in this lesson's workspace.

~~~bash
#!/usr/bin/env bash

# Bash is required: arrays, [[ ]], read -d and printf %q.
set -u
set -o pipefail
umask 077

ROOT=''
FILE_TYPE=''
VERBOSE=false
SHOW_HELP=false
TEMP_FILE=''

usage() {
    cat <<'USAGE'
Usage: inventory-files.sh [--root DIR] [--type log|txt]
                          [--verbose] [--help]

Priority: CLI > INVENTORY_ROOT / INVENTORY_TYPE > defaults.
Defaults: root=./logs, type=log.
USAGE
}

log_verbose() {
    if [[ "$VERBOSE" == true ]]; then
        printf 'INFO: %s\n' "$*" >&2
    fi
}

load_config() {
    ROOT=${INVENTORY_ROOT-./logs}
    FILE_TYPE=${INVENTORY_TYPE-log}
}

parse_args() {
    while (( $# > 0 )); do
        case "$1" in
            --root)
                if (( $# < 2 )); then
                    printf 'Missing value: --root\n' >&2
                    return 2
                fi
                ROOT=$2
                shift 2
                ;;
            --type)
                if (( $# < 2 )); then
                    printf 'Missing value: --type\n' >&2
                    return 2
                fi
                FILE_TYPE=$2
                shift 2
                ;;
            --verbose)
                VERBOSE=true
                shift
                ;;
            --help)
                SHOW_HELP=true
                shift
                ;;
            --)
                shift
                if (( $# > 0 )); then
                    printf 'Positional arguments are not supported\n' >&2
                    return 2
                fi
                break
                ;;
            *)
                printf 'Unknown argument: %s\n' "$1" >&2
                return 2
                ;;
        esac
    done
    return 0
}

validate_config() {
    if [[ -z "$ROOT" ]]; then
        printf 'Root must not be empty\n' >&2
        return 3
    fi

    case "$FILE_TYPE" in
        log|txt) ;;
        *)
            printf 'Type must be log or txt\n' >&2
            return 2
            ;;
    esac

    if [[ ! -d "$ROOT" ]]; then
        printf 'Root is not a directory: <%s>\n' "$ROOT" >&2
        return 3
    fi
    return 0
}

cleanup() {
    if [[ -n "$TEMP_FILE" ]]; then
        rm -f -- "$TEMP_FILE" ||
            printf 'Warning: cannot remove temp file\n' >&2
    fi
}

run_inventory() {
    local count=0
    local path=''

    if TEMP_FILE=$(mktemp); then
        :
    else
        printf 'Cannot create temp file\n' >&2
        return 4
    fi

    log_verbose "Scanning root: $ROOT"

    if find "$ROOT" -type f -name "*.$FILE_TYPE" -print0 > "$TEMP_FILE"; then
        :
    else
        printf 'Scan failed or incomplete\n' >&2
        return 4
    fi

    while IFS= read -r -d '' path; do
        if ! printf 'file=%q\n' "$path"; then
            printf 'Cannot write inventory output\n' >&2
            return 4
        fi
        count=$((count + 1))
    done < "$TEMP_FILE"

    printf 'count=%d\n' "$count" || return 4
}

main() {
    load_config

    if parse_args "$@"; then
        :
    else
        local status=$?
        usage >&2
        return "$status"
    fi

    if [[ "$SHOW_HELP" == true ]]; then
        usage
        return 0
    fi

    if validate_config; then
        :
    else
        return $?
    fi

    run_inventory
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

main "$@"
exit $?
~~~

The script above **does not need to be executed to understand it**. When practicing, place it into `inventory-files.sh` in a test directory and run `bash inventory-files.sh ...`. Remember that reading the file list can still fail if access permissions change mid-run.

### 13.1. What Happens If the User Supplies Invalid Input?

~~~bash
# Assumes the script was created in a test directory.
bash inventory-files.sh --type pdf
bash inventory-files.sh --root
bash inventory-files.sh --unknown
~~~

All three cases are caught by parsing/validation **before `find` runs**. Codes `2` and `3` belong to the script's own contract, not a mandatory standard across all applications.

### 13.2. Environment Configuration and CLI Overrides

~~~bash
# Bash shell; replace with an existing test directory.
INVENTORY_ROOT='./logs' INVENTORY_TYPE=txt \
    bash inventory-files.sh --type log --verbose
~~~

`--type log` overrides `INVENTORY_TYPE=txt`. To use the environment type, omit `--type` from the invocation. Paths with spaces must be quoted:

~~~bash
INVENTORY_ROOT='./demo logs' \
    bash inventory-files.sh --root './another logs' --type txt
~~~

The script passes root via `"$ROOT"`, without splitting on spaces.

### 13.3. What If a Directory Name Starts with a Hyphen?

Bash quotes do not stop an external command from parsing options. For a relative pathname starting with a hyphen, supply the `./` prefix:

~~~bash
# Assumes a real directory named -my-logs exists in the working directory.
bash inventory-files.sh --root './-my-logs'
~~~

Do not pass `--root '-my-logs'` and assume every program (`find` or others) will treat a leading-hyphen argument as a pathname. In this example, `find "$ROOT"` may interpret such an argument as part of an expression rather than a starting point, depending on implementation. Using a prefix or verified absolute path is much clearer.

### 13.4. Intentional Limitations of This Example

- Relies on Bash and common `find -print0`, `mktemp`, and `rm --`; **not a pure POSIX `sh` script**.
- Does not follow directory symlinks under `find`'s common default policy; does not enforce mount-point boundaries.
- Outputs `file=%q` for easy visual inspection in Bash; not JSON or a machine-readable NUL list.
- Results can be very large. If storing the full list in a temp file is unnecessary, use `find -exec ... {} +` for reading tools or stream safely with exit-code capture.
- `trap` temp cleanup is best-effort; not guaranteed under forced kills or host crashes.
- Never modifies or deletes source data. Adding mutating operations requires a preview phase, scope checks, symlink policy, and idempotency.
- Does not rely on `set -e` to skip status checks: the example **explicitly checks** critical steps, making failure points easy to trace.
## 14. PowerShell Shares the Structure, Yet Parameters Are Declarative

PowerShell supports **parameter binding** via `param(...)`, data types, validation attributes, and common parameters. Consequently, PowerShell scripts do not need manual `while/case/shift` loops for basic flags like Bash does.

Suggested layout:

~~~powershell
<#
.SYNOPSIS
    Describes script functionality.
.PARAMETER Root
    Directory to process.
#>
[CmdletBinding()]
param(
    [string] $Root,
    [string] $Type
)

# 1. Resolve config from CLI/environment/defaults.
# 2. Validate selected values.
# 3. Run the main task inside try/catch.
# 4. Emit data on Success, diagnostics on other streams.
# 5. Set exit status at the script/process boundary.
~~~

`[CmdletBinding()]` enables common parameters such as `-Verbose`, `-Debug`, and `-ErrorAction` where appropriate. `param(...)` must appear in a valid syntactic position near the top of the script, after comment help and attributes, without executable statements inserted arbitrarily before it.

### 14.1. Named Parameters, Types, and Switch Flags

~~~powershell
function Show-SampleParameters {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [ValidateNotNullOrEmpty()]
        [string] $Root,

        [ValidateSet('log', 'txt')]
        [string] $Type = 'log',

        [switch] $IncludeHidden
    )

    [pscustomobject]@{
        Root          = $Root
        Type          = $Type
        IncludeHidden = $IncludeHidden.IsPresent
    }
}

Show-SampleParameters -Root './my logs' -Type log
~~~

`[Parameter(Mandatory)]` requires a parameter, `[ValidateSet]` restricts values, and `[switch]` represents a boolean flag. On interactive hosts, an omitted mandatory parameter can trigger a prompt; CI jobs should supply all required parameters and fail explicitly.

When PowerShell needs to account for **deliberate empty values**, distinguish "caller omitted parameter" from "caller passed an empty string." The binder and validation attributes can reject empty strings before the function body runs.

### 14.2. Diagnostic Logs Must Not Mix with Data

~~~powershell
function Get-CalculatedValue {
    [CmdletBinding()]
    param([int] $Count)

    Write-Verbose "Processing count=$Count"
    $Count * 2
}

Get-CalculatedValue -Count 3 -Verbose |
    Measure-Object
~~~

Data objects flow through the **Success stream**; Verbose belongs to stream `4`. In Bash, scripts commonly use stderr (`>&2`) for logs. Regardless of shell, keep primary output clean so the next stage never has to "strip out Processing... lines" before parsing.

## 15. PowerShell: Apply Environment Only When CLI Does Not Supply a Value

`$PSBoundParameters` contains the parameters bound by the invocation. Example:

~~~powershell
[CmdletBinding()]
param(
    [string] $Root,
    [string] $Type
)

if (-not $PSBoundParameters.ContainsKey('Root')) {
    if (Test-Path Env:INVENTORY_ROOT) {
        $Root = $env:INVENTORY_ROOT
    }
    else {
        $Root = './logs'
    }
}

if (-not $PSBoundParameters.ContainsKey('Type')) {
    if (Test-Path Env:INVENTORY_TYPE) {
        $Type = $env:INVENTORY_TYPE
    }
    else {
        $Type = 'log'
    }
}
~~~

The rule remains **CLI > environment > default**. If the caller passes `-Root ''`, the parameter was bound and must not be silently replaced by the default; validation will catch it.

Some runtimes/OSes differ when assigning an empty string to an environment variable: an empty string may remove the variable. When distinguishing unset from empty matters, verify on the target PowerShell version and OS.

### 15.1. `$PSScriptRoot` Differs from `Get-Location`

In a PowerShell script, `$PSScriptRoot` usually references the directory containing the script, whereas `Get-Location` reflects the session's **working directory**.

~~~powershell
# Inside .ps1:
$configPath = Join-Path -Path $PSScriptRoot -ChildPath 'settings.json'
~~~

`'./settings.json'` is normally relative to the working directory. State clearly which policy the script adopts; never change the whole session's CWD just so a file happens to be found.

### 15.2. Reading Configuration Does Not Mean Executing a Config File

Dot-sourcing `. ./settings.ps1` runs **PowerShell code** and can mutate the current scope. When you only want data, use a schema-backed format and parser, such as JSON via `Get-Content -Raw | ConvertFrom-Json`, along with validation and access control policies.

Never use `Invoke-Expression` to evaluate untrusted config files. Even parsed JSON objects must be checked for types, required fields, and value ranges.

## 16. PowerShell: Validate Before Running the Main Flow

A validation advanced function:

~~~powershell
function Assert-InventoryConfig {
    [CmdletBinding()]
    param(
        [AllowEmptyString()]
        [string] $Root,

        [AllowEmptyString()]
        [string] $Type
    )

    if ([string]::IsNullOrWhiteSpace($Root)) {
        throw [System.ArgumentException]::new(
            'Root must not be empty'
        )
    }

    if ($Type -cnotin @('log', 'txt')) {
        throw [System.ArgumentException]::new(
            'Type must be log or txt'
        )
    }

    if (-not (Test-Path -LiteralPath $Root -PathType Container `
        -ErrorAction Stop)) {
        throw [System.IO.DirectoryNotFoundException]::new(
            "Directory does not exist: $Root"
        )
    }
}
~~~

`[AllowEmptyString()]` lets empty strings enter the function so **validation can raise a domain-specific error message**. Null/empty values and parameter binding follow specific rules; test on the target runtime if strict distinctions are needed.

Usage inside the main flow:

~~~powershell
try {
    Assert-InventoryConfig -Root $Root -Type $Type

    Write-Verbose "Scanning: $Root"

    $items = @(
        Get-ChildItem -LiteralPath $Root -Recurse -File -Force `
            -Filter "*.$Type" -ErrorAction Stop
    )

    foreach ($item in $items) {
        [pscustomobject]@{
            FullName = $item.FullName
            Bytes    = $item.Length
        }
    }
}
catch {
    Write-Error "Inventory failed: $($_.Exception.Message)" `
        -ErrorAction Continue
    throw
}
~~~

`-ErrorAction Stop` converts eligible non-terminating errors from `Get-ChildItem` so they enter `catch`. In reusable library functions, `throw` lets the caller decide how to react; avoid calling `exit` deep inside reusable functions.

**Partial-data risk:** if a function emits some objects before an error occurs, consumers may already receive partial results. When a workflow requires "scan completely before publishing," buffer/verify completion first or use a staging/commit process.

## 17. Complete Example: `inventory-files.ps1`

The PowerShell script below only scans and emits metadata objects, **without modifying source files**. It is designed to run as a script in a separate PowerShell process to demonstrate exit codes. For reusable libraries, design functions that do not call `exit`.

~~~powershell
<#
.SYNOPSIS
    Report .log or .txt files in a directory.
.DESCRIPTION
    CLI parameters override INVENTORY_ROOT and INVENTORY_TYPE.
    Defaults: Root=./logs, Type=log.
.PARAMETER Root
    Directory to scan recursively.
.PARAMETER Type
    Extension: log or txt.
#>
[CmdletBinding()]
param(
    [string] $Root,
    [string] $Type
)

# Stage 1: config resolution.
if (-not $PSBoundParameters.ContainsKey('Root')) {
    if (Test-Path Env:INVENTORY_ROOT) {
        $Root = $env:INVENTORY_ROOT
    }
    else {
        $Root = './logs'
    }
}

if (-not $PSBoundParameters.ContainsKey('Type')) {
    if (Test-Path Env:INVENTORY_TYPE) {
        $Type = $env:INVENTORY_TYPE
    }
    else {
        $Type = 'log'
    }
}

try {
    # Stage 2: validation.
    if ([string]::IsNullOrWhiteSpace($Root)) {
        throw [System.ArgumentException]::new(
            'Root must not be empty'
        )
    }

    if ($Type -cnotin @('log', 'txt')) {
        throw [System.ArgumentException]::new(
            'Type must be log or txt'
        )
    }

    if (-not (Test-Path -LiteralPath $Root -PathType Container `
        -ErrorAction Stop)) {
        throw [System.IO.DirectoryNotFoundException]::new(
            "Directory does not exist: $Root"
        )
    }

    # Stage 3: main work.
    Write-Verbose "Scanning root: $Root"

    $files = @(
        Get-ChildItem -LiteralPath $Root -Recurse -File -Force `
            -Filter "*.$Type" -ErrorAction Stop
    )

    # Stage 4: Success stream carries data objects only.
    foreach ($file in $files) {
        [pscustomobject]@{
            FullName = $file.FullName
            Bytes    = $file.Length
        }
    }

    Write-Verbose "Matched $($files.Count) files"
    exit 0
}
catch [System.ArgumentException] {
    Write-Error "Invalid parameter: $($_.Exception.Message)" `
        -ErrorAction Continue
    exit 2
}
catch [System.IO.DirectoryNotFoundException] {
    Write-Error "Invalid directory: $($_.Exception.Message)" `
        -ErrorAction Continue
    exit 3
}
catch {
    Write-Error "Scan failed: $($_.Exception.Message)" `
        -ErrorAction Continue
    exit 4
}
~~~

The four stages mirror Bash: resolve configuration source → validate → scan data → emit results. `Get-ChildItem -LiteralPath` avoids wildcard expansion in the root name; `-Filter` remains a **filter pattern** handled by the FileSystem provider. `-Force` includes hidden items per provider rules, without bypassing access permissions.

### 17.1. How to Run and Capture the Exit Code

This snippet runs only after `inventory-files.ps1` has been saved in a test folder and `pwsh` is available:

~~~powershell
& pwsh -NoProfile -File './inventory-files.ps1' `
    -Root './demo logs' -Type log -Verbose

$exitCode = $LASTEXITCODE
"Exit code: $exitCode"
~~~

On Windows PowerShell 5.1, the executable is typically `powershell.exe` instead of `pwsh`.

`exit` in this illustrative script sets the status code at the script/process boundary. Do not paste top-level `exit` lines into an interactive terminal as they can close the session; reusable functions/modules should signal errors with `throw` or return structured results so the caller decides exit behavior.

### 17.2. PowerShell Pipeline Objects Differ from Process stdout

When a PowerShell cmdlet emits `[pscustomobject]`, commands in the same session receive typed objects with properties. Yet when running a script via `pwsh -File` from another process, the outside receives **text/byte stdout**, not live PowerShell objects across the process boundary.

For machine consumption and inter-process communication, agree on a serialization contract (JSON, CSV, NUL pathnames, or a protocol), define encoding, and prevent diagnostics from mixing into data.

### 17.3. Same Structure, Yet Matching Is Not 100% Identical

The Bash example uses `find -name`, while PowerShell uses the FileSystem provider's `-Filter`. Case sensitivity, dotfiles/hidden files, symlinks, mount-point traversal, and pattern matching can vary across OSes and versions. The takeaway here is **organizing configuration, arguments, validation, and main**, not assuming file enumeration matches identically across runtimes on every machine.

## 18. Additional Configuration: Files, Schema, and Access Control

For small scripts, defaults and environment variables usually suffice. When a configuration file is needed, choose a **clear precedence order** and separate data from executable code:

~~~text
Defaults < Config file < Environment < CLI
                increasing precedence
~~~

This is only a suggested policy; applications may use a different order if documented and tested. Never change precedence silently across versions.

A JSON file with a simple schema:

~~~json
{
  "root": "./logs",
  "type": "log",
  "verbose": false
}
~~~

After the parser reads the file, still verify:

- Is `root` a valid, non-empty string within the permitted scope?
- Is `type` within `{log, txt}`?
- Is `verbose` actually a boolean, not the string `"yes"`?
- Are unknown fields accepted or rejected?
- If the file is missing or corrupt, does the script fall back to defaults or fail?
- Does the config file have appropriate permissions and avoid logging secrets?

Never `source` an untrusted shell file or dot-source an untrusted PowerShell file just to load configuration; those operations **execute code**. Never use `eval` or `Invoke-Expression` to parse data.

### 18.1. Freeze Configuration Once Before `main`

Once config is resolved, pass the final values to `main` or business functions rather than repeatedly re-reading files/env at every step. If **hot reload** is needed, treat it as a separate feature with versioning, validation, synchronization, and application rules.

Log only the **configuration source** when helpful for support, such as "ROOT provided by CLI"; avoid printing secret values or full config files to Verbose or CI logs.

## 19. Separate Value Processing from I/O Operations

An easily testable organization typically separates:

1. **Pure logic functions:** take values, return results, perform no external reads/writes.
2. **System access functions:** perform filesystem ops, call executables, or write logs.
3. **Main/orchestrator:** decides ordering, validation, and error handling.

Enum check example in Bash:

~~~bash
is_allowed_type() {
    case "$1" in
        log|txt) return 0 ;;
        *)       return 1 ;;
    esac
}

if is_allowed_type log; then
    printf 'Allowed\n'
fi
~~~

Equivalent in PowerShell:

~~~powershell
function Test-AllowedType {
    param([string] $Type)

    return ($Type -cin @('log', 'txt'))
}

Test-AllowedType 'log'
Test-AllowedType 'pdf'
~~~

In Bash, `return` typically sets the function's **status code**. In PowerShell, `return expression` emits the value to the **Success stream** and exits the function; do not mistake a pipeline boolean for an executable's exit code.

### 19.1. Reduce Global Variable Coupling

The Bash example uses script-level `ROOT` and `FILE_TYPE` for readability, yet larger programs should pass dependencies as parameters:

~~~bash
scan_files() {
    local root=$1
    local type=$2

    # Caller already validated; still check exit code when running.
    find "$root" -type f -name "*.$type" -print0
}
~~~

In PowerShell:

~~~powershell
function Get-FileSample {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string] $Root
    )

    Get-ChildItem -LiteralPath $Root -File -ErrorAction Stop |
        Select-Object -First 5 FullName, Length
}
~~~

Functions with explicit dependencies make it easy to swap in a test folder during testing and avoid reading environment variables across every application layer.

## 20. Output, Error, and Exit Code Contracts

A script must define both data and status:

| Category | Bash | PowerShell |
| --- | --- | --- |
| Primary data | stdout (`1`) | Success stream (`1`), usually objects |
| Diagnostics and errors | stderr (`2`) | Error/Warning/Verbose/Debug/Information |
| Command status | Exit status via `$?` | `$?`, `$LASTEXITCODE` for native, terminating errors, exit code at process boundary |
| Cleanup | `trap`, explicit code | `finally`, `Dispose()`, cleanup functions |

Bash:

~~~bash
if some_command; then
    printf 'Command completed\n'
else
    status=$?
    printf 'Failed with code %d\n' "$status" >&2
    return "$status"  # When inside a function.
fi
~~~

Note: `status=$?` must sit **immediately in the else branch after the command**; any intervening command overwrites `$?`.

PowerShell invoking a native executable:

~~~powershell
& git --version
$nativeCode = $LASTEXITCODE

if ($nativeCode -ne 0) {
    throw "git failed with exit code $nativeCode"
}
~~~

`$LASTEXITCODE` is not a universal status for cmdlets. For PowerShell cmdlets, non-terminating errors may require `-ErrorAction Stop` to enter `try/catch`. `Write-Warning` and redirections do not automatically become terminating errors.

### 20.1. Do Not Announce Success While Unchecked Errors Remain

A command can emit partial results and then fail halfway through, especially when scanning filesystems. If `main` prints "completed" solely because some lines hit stdout, the caller may trust an **incomplete** report.

For strict workflows, separate **collection and verification** from **publishing or committing**. For workflows that allow partial results, include status fields such as `Complete=false` or an error count instead of silently reporting `count=0` on an incomplete scan.

## 21. Predictable Cleanup and Failure States

| Situation | Recommended Behavior |
| --- | --- |
| Option missing value | Usage error, main does not run |
| Root does not exist | Input error, no scan |
| No matching files | Success with count 0 per example contract |
| Cannot read a required subtree | Runtime error, do not claim complete scan |
| Cannot create temp file | Runtime error, do not start work depending on it |
| Stop signal received | Best-effort cleanup and appropriate exit status |
| Native command exits non-zero | Handle per target CLI contract |
| File modified after validation | Detect and handle error at actual read/action step |

Bash's `set -e` has many contextual exceptions (`if`, `&&`, `||`, functions, pipelines). It is not a general `try/catch` system. PowerShell's `$ErrorActionPreference = 'Stop'` also does not guarantee non-zero native executables automatically throw terminating exceptions.

### 21.1. Cleanup Is Not Rollback

`trap cleanup EXIT` or `finally { ... }` cleans up resources **owned by the script**, yet does not automatically undo partially written target data. For mutating operations, consider staging, atomic renames where applicable, transactions, bounded retries, and idempotency.

Never let a cleanup function wipe an entire data root simply because the script operates on that root. Temp files, handles, or locks created by the script must have an explicit lifecycle.

## 22. Layered Testing

| Layer | Test Scenario | Expected Outcome |
| --- | --- | --- |
| Config | Neither env nor CLI set | Uses defaults |
| Config | Only env set | Uses env |
| Config | CLI overrides env | CLI wins |
| Config | Explicitly empty value | Validation errors per policy |
| Parser | `--root` missing value | Usage error |
| Parser | Unknown option | Usage error |
| Parser | `--help` | Prints usage, does not scan |
| Validation | Type is `pdf` | Rejected before main |
| Validation | Root is not a directory | Input error |
| Main | No match | count=0, exit 0 |
| Main | Path with spaces/newlines | Not improperly split |
| Main | Subtree lacks read permission | Does not declare complete scan |
| Main | File changes mid-scan | Clear error/partial policy |
| Cleanup | Failure after temp file created | Does not delete source files |
| Exit | Parser/IO error | Returns code per contract |

You can create a dedicated directory for Bash testing:

~~~bash
lab=$(mktemp -d) || exit 1

mkdir -p "$lab/subdir"
touch "$lab/app.log" "$lab/server error.log"
touch "$lab/subdir/old.log" "$lab/report[final].txt"

# Run only if inventory-files.sh was created for practice.
bash inventory-files.sh --root "$lab" --type log --verbose
~~~

Never run tests that could delete or move real data. After practice, clean up only the directory you created after verifying its path and contents.

Distinguish three test types:

- **Unit tests:** check `validate_config` or `Test-AllowedType` without requiring a real filesystem.
- **Integration tests:** run on test directories with hidden files, spaced names, invalid paths, and I/O failures.
- **Contract tests:** verify stdout/stderr, PowerShell output types, exit codes, JSON/encoding, and zero-match behavior.

## 23. Anti-Patterns to Avoid

| Common Mistake | Consequence | Better Approach |
| --- | --- | --- |
| Calling `rm`, `mv`, or writing files at top of script | Side effects happen before validation | Resolve/parse/validate before main |
| Reading `$1` immediately under `set -u` when optional | Confusing error | Check `$#` and parser contract |
| Unquoted `$ROOT` expansion | Splits pathname or triggers unintended globs | `"$ROOT"` |
| Using `eval "command $args"` | Data can become shell code | Bash arrays, `"$@"`, explicit parameters |
| Sourcing/dot-sourcing untrusted config | Executes unintended code | Data formats and parsers |
| Storing all args in one string and splitting | Loses empty strings / whitespace paths | argv arrays or parameter binder |
| Printing "Processing..." logs to stdout | Pollutes data for `jq`/JSON/CSV | stderr or Verbose/Information |
| Re-reading env inside every function | Inconsistent state within a single run | Resolve config once |
| Relying solely on `set -e` instead of checks | Misses failures in special contexts | Check status of required steps |
| Catching errors and only running `Write-Warning` | Job may report false success | Rethrow or set exit code |
| Calling `exit` inside library functions | Caller loses control flow on errors | `return`/`throw` |
| Using predictable temp names like `/tmp/report.$$` | Collisions/races or data leaks | `mktemp` / safe temp file APIs |
| Cleanup wiping entire data root | Risk of destroying user data | Clean only script-owned resources |
| Printing "Success" before all steps finish | Downstream consumes partial data | Verify completion before announcing |
| Treating every zero-match case as an error | Unstable jobs on empty datasets | Clear "empty vs failed" rule |

## 24. Practice Exercises

### Exercise 1 — Determine Precedence Order

A script has default `ROOT=./logs`, environment `INVENTORY_ROOT=./old-logs`, and CLI `--root './new logs'`. What is the final root?

**Answer:** `./new logs` if the policy is **CLI > environment > default**. The space in `./new logs` is pathname data; quote it when passing to commands.

### Exercise 2 — Unset and Empty Are Not the Same

Compare:

~~~bash
unset INVENTORY_ROOT
root=${INVENTORY_ROOT-./logs}
printf '<%s>\n' "$root"

INVENTORY_ROOT=''
root=${INVENTORY_ROOT-./logs}
printf '<%s>\n' "$root"
~~~

**Answer:** the first uses `./logs`; the second yields an empty string because the variable is set. Validation should reject an empty root rather than scanning CWD unexpectedly.

### Exercise 3 — Parser Missing Value

When invoking `inventory-files.sh --root`, why must `parse_args` check `$# < 2` before accessing `$2`?

**Guidance:** when the value is omitted, the second positional parameter does not exist, and under `set -u` it can trigger a confusing unbound-variable error; the parser must return a usage error without running main.

### Exercise 4 — Separating Logs from Data

What is the design flaw in this PowerShell function?

~~~powershell
function Get-ReportBad {
    'Processing input...'
    [pscustomobject]@{ Count = 3 }
}

Get-ReportBad | ConvertTo-Json
~~~

**Answer:** `'Processing input...'` also emits on the **Success stream** and gets serialized as data. Move it to `Write-Verbose` or `Write-Information` so Success carries only business objects.

### Exercise 5 — Sketching the Main Flow

Given a script with `load_config`, `parse_args`, `validate_config`, and `run_inventory`, write pseudocode for `main` such that:

1. `--help` prints help and exits 0;
2. Invalid arguments return code 2;
3. Invalid root returns code 3;
4. Main runs only after validation;
5. Scan errors return code 4.

**Suggested Answer:** run load → parse → handle help → validate → run sequentially, and propagate error codes to the entry point without masking status via a trailing `echo`.

### Exercise 6 — Filenames Containing Newlines

Why are `files=$(find "$ROOT" -type f)` followed by `for f in $files` unsuitable if filenames contain spaces or newlines?

**Guidance:** command substitution produces one string, and word splitting on `IFS` plus globbing breaks boundaries. Use `find -print0` + `read -r -d ''` or `find -exec ... {} +` in supporting runtimes.

### Exercise 7 — Choosing Exit Codes

A script finishes scanning and finds no `.log` files; on another run, it cannot read a subtree due to permission denied. Should both cases share the same exit code?

**Answer:** no, if the contract requires complete results. Zero matches on a completed scan can return `0`; a scan failure returns non-zero, such as `4` in this lesson.

### Exercise 8 — PowerShell with Empty Arguments

If the environment sets `INVENTORY_ROOT=./logs` yet the caller passes `-Root ''`, why should you not simply write:

~~~powershell
if (-not $Root) {
    $Root = $env:INVENTORY_ROOT
}
~~~

**Guidance:** that expression fails to distinguish an omitted `Root` from an **explicitly passed empty string**. Use `$PSBoundParameters.ContainsKey('Root')` to pick the source, then validate for emptiness.

### Exercise 9 — Cleanup on Failure

A script creates a temporary file and then encounters a scan error. Describe a structure ensuring the temp file is cleaned up in cases the script can handle.

**Guidance:** Bash `trap cleanup EXIT` with a variable holding the temp pathname created by the script; PowerShell `try/finally`/`Dispose()`. Not guaranteed on `SIGKILL` or host crashes, and never clean up the user's root by mistake.

### Exercise 10 — Testing the Full Workflow

Build a test matrix for a read-only `.txt` scanner covering: missing input, bad input, path with spaces, path starting with a hyphen, hidden files, unreadable subtree, 0-file result, and missing helper command.

**Guidance:** test parser, validation, quoting, hidden-file/symlink policy, error reporting, and exit codes. Check results from the consumer's perspective, not merely what appears on screen.

## 25. Pre-Release Script Checklist

- [ ] Does the script have a clear **CLI contract** and `--help`/`Get-Help` documentation?
- [ ] Have I defined the precedence order across **defaults, config file, env, and CLI**?
- [ ] Are **unset** and **empty** values handled according to documented policy?
- [ ] Are working directory and script directory clearly distinguished?
- [ ] Are all parameters parsed and validated **before critical I/O operations**?
- [ ] Are `ROOT`, `FILE_TYPE`, and enums restricted to valid sets rather than arbitrary patterns?
- [ ] Are Bash pathname variables quoted, and argv lists passed with `"$@"` or arrays?
- [ ] Does PowerShell use named parameters and `-LiteralPath` for literal pathnames?
- [ ] Does `main` orchestrate single-purpose functions instead of absorbing all logic?
- [ ] Are primary data and diagnostic messages separated rather than mixed on stdout/Success stream?
- [ ] Do exit codes or terminating errors reflect **real outcomes**, not merely printed messages?
- [ ] Is zero-match separated from **scan errors or incomplete results**?
- [ ] Are temp files, handles, and locks cleaned up strictly according to ownership?
- [ ] Does the script enforce bounds on file counts, argv sizes, memory, and runtime?
- [ ] Tested filenames with spaces/newlines, literal wildcards, symlinks, and leading `-`?
- [ ] Free of `eval`, `Invoke-Expression`, or sourcing untrusted configs?
- [ ] Are secrets kept out of logs, command lines, and unprotected artifacts?
- [ ] Do mutating steps, if any, include previews, scope checks, and overwrite policies?
- [ ] Are there tests for **success, zero-match, usage error, validation error, and runtime error**?
- [ ] Tested on the exact target Bash/PowerShell version and OS?

**Summary:** a maintainable script converts ambiguous inputs into **final validated configuration** before running a **main flow** with an explicit output contract. Bash can use `load_config → parse_args → validate_config → main` with `"$@"`, proper quoting, status checks, and `trap`. PowerShell uses `param(...)`, `$PSBoundParameters`, object pipelines, and `try/catch/finally`. Regardless of shell, separate **data, diagnostics, and status**, announce success only after all mandatory steps finish, and clean up only resources the script itself owns.
