# Designing Default Parameters and Configuration Overrides

An automation function often needs to work even when the caller **does not supply every option**. For example, a report-generation script defaults to writing into `./reports`, retrying up to three times, and suppressing verbose logs. When running in CI, operators want to override the directory with an environment variable; during manual testing, they want to override it on the command line. Without clearly defining **default values, precedence order, and empty-value handling**, the same script can behave differently across Bash, PowerShell, terminals, and CI/CD pipelines.

Within the **Functions and Libraries** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson guides you in designing **default parameters and configuration overrides** so they are consistent, verifiable, and safe. The material connects directly to quoting, paths/CWD, `PATH`, environment variables, arguments, pipelines, stdout/stderr streams, and exit codes—the pieces that determine whether a CLI tool is easy to integrate and maintain.

After this lesson, you will be able to:

- Design a **configuration contract** specifying names, types, defaults, override sources, and precedence order.
- Distinguish **unset/omitted**, **supplied as empty**, `0`, `false`, and invalid values.
- Use Bash parameter expansions `${x-default}`, `${x:-default}`, `${x=default}`, `${x:=default}`, and error-checking forms.
- Write Bash functions with optional parameters without polluting global variables and while preserving `"$@"`.
- Merge defaults, config files, environment variables, and CLI flags in an intentional order.
- Use `param(...)`, `$PSBoundParameters`, and validation in PowerShell to detect explicitly supplied parameters.
- Handle quoting, paths, sensitive configuration, and overridden values safely.
- Test configuration precedence matrices, empty/bad-type edge cases, and error states.

## 1. Why Are Default Parameters Part of a Function's Interface?

A function works with **less required input** when sensible defaults are chosen:

```bash
# Expected usage:
generate_report
generate_report "./build-output"
```

The first call needs a default output directory; the second allows overriding it. When moving into CI, the tool might also accept `REPORT_DIR` from the environment. That is a real-world need of functions and libraries: **one implementation**, multiple configuration sources, without duplicating code per environment.

Defaults are not merely "fallback values." They are **operational decisions**:

- Is the target directory safe and present?
- Does `retries=0` mean zero retries, or an invalid value?
- Should `verbose=false` be distinct from "not selected"?
- If a user deliberately passes an empty string, do they intend to clear the default?
- When config files and CLI flags conflict, which wins?
- On bad input, should the command fail loudly or silently revert to a default?

Good design **publishes those rules explicitly** rather than letting them emerge accidentally from statement ordering.

## 2. Three Distinct States: Missing, Empty, and Populated

Suppose `OUTPUT_DIR` defaults to `./reports`. There are three distinct scenarios:

| State | Example | Required Interpretation |
| --- | --- | --- |
| **Not provided** | Omitted argument, unset env var | Use lower-precedence source or default |
| **Provided as empty** | `--output ""` or `OUTPUT_DIR=''` | Reject, clear, or fall back—must decide explicitly |
| **Populated** | `--output "./Final Summary"` | Validate and use if valid |

Similarly for booleans and numbers:

- `0` is a **real numeric value**, not "not provided."
- The string `'false'` is five characters of text, not automatically Boolean `false`.
- An environment variable that exists with value `''` differs from an **unset** variable.
- In PowerShell, `$null`, `''`, and an **unbound parameter** are distinct cases to differentiate.

A common design bug is using "truthy/falsy" checks to select configuration sources. Whenever `0` or `false` is valid, truthiness checks **break overrides**.

## 3. Define Precedence Order Before Writing Code

An intuitive rule for CLI tools:

**Program defaults < config file < environment variables < command-line arguments.**

Example:

| Source | Output Directory Value | Precedence |
| --- | --- | --- |
| Default | `./reports` | 1 — lowest |
| Config file | `./shared-reports` | 2 |
| Environment | `REPORT_DIR=./ci-artifacts` | 3 |
| CLI | `--output "./Release Report"` | 4 — highest |

When all four exist, the final value is `./Release Report`.

```mermaid
flowchart TD
    A["Documented defaults"] --> B["Load valid config file"]
    B --> C["Apply set environment variables"]
    C --> D["Apply explicit CLI arguments"]
    D --> E["Validate types and constraints"]
    E --> F{"Configuration valid?"}
    F -->|Yes| G["Execute with resolved config"]
    F -->|No| H["Report error on stderr; nonzero exit code"]
```

This is a **design policy**, not a mandatory rule of Bash or PowerShell. Some organizations place organizational governance policies above CLI flags or disallow overriding certain keys. Any rule works as long as it is **documented, enforced, and tested consistently**.

Most importantly: **override only when the higher-precedence source actually supplied a value per contract**. Never let an accidental `null` overwrite a valid setting from a lower layer.

## 4. Sample Configuration Contract for a Reporting Tool

Before implementing, list every key:

| Key | Type & Default | Overrides | Validation |
| --- | --- | --- | --- |
| `output_dir` | Path, `./reports` | File / `REPORT_DIR` / `--output` | Must be non-empty; create/write only within allowed scope |
| `retries` | Integer, `3` | File / `REPORT_RETRIES` / `--retries` | In range `0..10` |
| `verbose` | Boolean, `false` | File / `REPORT_VERBOSE` / `--verbose` / `--quiet` | Accepts only documented true/false values |
| `config_file` | No mandatory default | `--config` | Must be readable/parseable if specified |

Two decisions to publish explicitly:

1. **Empty values:** for `output_dir` and `retries`, passing an empty value **raises an error** rather than silently falling back to defaults.
2. **Optional config file:** if the user **omits** the file, skip that source. If **specified** and missing or malformed, **report an error** rather than silently ignoring it.

This distinction is vital in CI: a typo in a config path must never make a script silently run with defaults into the wrong directory.

## 5. Bash: `${parameter-word}` Falls Back Only When Unset

In Bash and POSIX shell, the expansion:

```sh
result=${VALUE-default}
```

means: use `default` **if `VALUE` is unset**. If `VALUE` is set to empty, it stays empty.

Bash example:

```bash
unset VALUE
printf '<%s>\n' "${VALUE-default}"

VALUE=''
printf '<%s>\n' "${VALUE-default}"

VALUE='custom'
printf '<%s>\n' "${VALUE-default}"
```

Output:

```text
<default>
<>
<custom>
```

This form is essential whenever **an empty string is an intentional value** that must not be replaced by a default.

## 6. Bash: `${parameter:-word}` Falls Back When Unset or Empty

Adding a colon `:`:

```sh
result=${VALUE:-default}
```

uses `default` when the variable is **unset OR set to empty**.

```bash
unset VALUE
printf '<%s>\n' "${VALUE:-default}"

VALUE=''
printf '<%s>\n' "${VALUE:-default}"

VALUE='custom'
printf '<%s>\n' "${VALUE:-default}"
```

Output:

```text
<default>
<default>
<custom>
```

Quick reference table:

| State of `VALUE` | `${VALUE-default}` | `${VALUE:-default}` |
| --- | --- | --- |
| Unset | `default` | `default` |
| Set, empty | `''` | `default` |
| Set, `custom` | `custom` | `custom` |

**Do not blindly use `:-` everywhere.** If CLI or environment semantics state "provided as empty is an error," `:-` **masks the error** behind an apparently valid default.

## 7. Bash: `=` and `:=` Are Default Assignments with Side Effects

The next two forms not only yield a value, they also **assign into the variable** in applicable contexts:

```bash
unset RETRIES
printf '%s\n' "${RETRIES=3}"
printf 'Afterward RETRIES=%s\n' "$RETRIES"
```

`${RETRIES=3}` assigns `3` when `RETRIES` is unset. If `RETRIES=''`, it **does not overwrite**.

```bash
RETRIES=''
printf '%s\n' "${RETRIES:=3}"
printf 'Afterward RETRIES=%s\n' "$RETRIES"
```

`${RETRIES:=3}` assigns when unset **or empty**.

| Expression | When Unset | When Empty | Mutates Variable? |
| --- | --- | --- | --- |
| `${x-word}` | Returns `word` | Returns empty string | No |
| `${x:-word}` | Returns `word` | Returns `word` | No |
| `${x=word}` | Assigns `word` | Keeps empty | Yes, when unset |
| `${x:=word}` | Assigns `word` | Assigns `word` | Yes, when missing or empty |

Never use `:=` to silently mutate global environment variables inside a **reusable library function**. Use a `local` variable for the resolved configuration so subsequent calls keep clean behavior.

Moreover, the `word` part is expanded only when actually needed in these fallback/assignment forms. If `word` contains a command substitution invoking a program, **the default itself can cause side effects**, so avoid expensive or risky operations inside default expressions unless intentional.

## 8. Bash: `?` and `:?` Fail When Required Config Is Missing

When a key is **mandatory**, never supply a fake default.

In Bash/POSIX shell:

```sh
: "${API_URL:?Missing or empty API_URL}"
```

`${API_URL:?message}` errors when `API_URL` is unset **or empty**. `${API_URL?message}` errors only when **unset**.

Distinction:

| Expression | Unset | Set but Empty |
| --- | --- | --- |
| `${x?message}` | Error | Accepts empty |
| `${x:?message}` | Error | Error |

These help enforce **preconditions that cannot proceed**. However, in non-interactive shells an expansion error can terminate the script before your own error handler runs; in reusable libraries or CLIs needing custom exit codes, prefer an explicit `if` check printing to stderr and calling `return`/`exit`.

Example:

```bash
require_input() {
    if [[ -z ${1-} ]]; then
        printf 'ERROR: INPUT_FILE is required\n' >&2
        return 2
    fi
}
```

The function returns status `2`, letting **the caller decide** whether to abort or continue. Not every library function should call `exit`.

## 9. `set -u` and Defaults for Positional Parameters

In Bash, with `set -u` (*nounset*) active, directly referencing an unset variable or positional parameter raises an error:

```bash
set -u

# Fails if argument 1 was not passed:
# printf '%s\n' "$1"

printf 'Fallback: %s\n' "${1-default}"
```

For a function with optional parameters:

```bash
greet() {
    local name=${1:-Friend}
    printf 'Hello, %s\n' "$name"
}

greet
greet 'Minh Anh'
```

Here both an omitted argument and passing `''` use `Friend` because of the colon `:`. If you want to **allow the caller to pass an explicit empty string**, switch to `${1-Friend}` and decide how empty strings should render.

`local` is a Bash builtin for function variable scope; it is not portable across all POSIX `sh`. Portable POSIX functions can use positional parameters and assignments, keeping scoping limits in mind since POSIX shells do not require `local`.

## 10. Designing Bash Functions: Inputs, Outputs, Avoiding Hidden State

Library functions need an **explicit contract**: how many parameters, which are optional, what goes to stdout, what errors go to stderr, and which exit codes indicate failure.

Example:

```bash
format_label() {
    if (( $# > 2 )); then
        printf 'ERROR: at most two parameters allowed\n' >&2
        return 2
    fi

    local name=${1:-anonymous}
    local prefix=${2:-USER}

    printf '%s:%s\n' "$prefix" "$name"
}

format_label
format_label 'Minh Anh'
format_label 'Minh Anh' 'ADMIN'
```

Output:

```text
USER:anonymous
USER:Minh Anh
ADMIN:Minh Anh
```

Using `:-` here is intentional: both omitted and empty parameters use defaults. If empty string carried a special meaning (such as "no prefix"), you would need `${2-USER}` instead of `${2:-USER}`.

**Keeping variables local** prevents one call from altering another call's variables:

```bash
prefix='GLOBAL'
format_label 'Linh' 'LOCAL'
printf 'Outer prefix: %s\n' "$prefix"
```

`prefix` inside the function is `local`, leaving outer `prefix` intact. Still, actions such as file writes or external commands cause real side effects; `local` governs only **shell variable scope**, not function purity.

## 11. Never Let `local` Mask Errors in Default Computation

In Bash, `local` is a builtin with its own exit status. Combining declaration with command substitution makes it **hard to catch failures from the inner command**:

```bash
# Discouraged when producer errors must be caught:
# local output=$(producer)
```

To preserve errors, separate declaration and assignment:

```bash
read_config_value() {
    local value

    if value=$(some_producer); then
        printf '%s\n' "$value"
    else
        local status=$?
        printf 'ERROR: producer failed, code %s\n' "$status" >&2
        return "$status"
    fi
}
```

`some_producer` is an illustrative name for a data-producing program; replace it with a real command. Bash command substitution `$(...)` strips **consecutive trailing LFs from stdout**, so it also cannot preserve arbitrary file bytes.

**Never use output strings** as a substitute for checking **execution status**. Library functions should report errors clearly and let callers decide whether to continue.

## 12. Designing CLI Parameters: `--output DIR` and `--retries N`

Command-line flags typically form the highest override layer because they express the user's **intent for a single run**.

A Bash pattern for named options:

```bash
parse_args() {
    local output_dir='./reports'
    local retries='3'

    while (( $# > 0 )); do
        case $1 in
            --output)
                if (( $# < 2 )); then
                    printf 'ERROR: --output requires a path\n' >&2
                    return 2
                fi
                output_dir=$2
                shift 2
                ;;
            --retries)
                if (( $# < 2 )); then
                    printf 'ERROR: --retries requires an integer\n' >&2
                    return 2
                fi
                retries=$2
                shift 2
                ;;
            --)
                shift
                if (( $# > 0 )); then
                    printf 'ERROR: positional arguments not accepted\n' >&2
                    return 2
                fi
                ;;
            *)
                printf 'ERROR: unknown option: %s\n' "$1" >&2
                return 2
                ;;
        esac
    done

    printf 'output=<%s> retries=<%s>\n' "$output_dir" "$retries"
}

parse_args --output './Final Report' --retries 0
```

This shows how **not to split a path containing spaces into multiple words**. Callers quote the path; the script preserves a single argument when reading `$2`.

Inside the loop, `shift 2` consumes the option name and its value. Every iteration branch must consume arguments, or you risk an infinite loop.

**Note:** this snippet does not yet validate the numeric range of `retries`. Parsing arguments and **validating final resolved values** should remain two distinct steps.

## 13. When to Use POSIX `getopts`?

`getopts` is built into POSIX `sh` to parse **short options** like `-o DIR` or `-r N` instead of hand-writing large `case` blocks:

```sh
#!/bin/sh

output_dir='./reports'
retries='3'

while getopts 'o:r:' opt; do
    case "$opt" in
        o) output_dir=$OPTARG ;;
        r) retries=$OPTARG ;;
        ?) printf 'ERROR: invalid option\n' >&2; exit 2 ;;
    esac
done

shift $((OPTIND - 1))

if [ "$#" -ne 0 ]; then
    printf 'ERROR: positional arguments not accepted\n' >&2
    exit 2
fi

printf 'Output=%s, retries=%s\n' "$output_dir" "$retries"
```

In `'o:r:'`, a colon after a letter indicates the option **requires an argument**. `OPTARG` holds the value; `OPTIND` tracks the index of the next argument after parsing.

Key points:

- POSIX `getopts` is not a general parser for long options like `--output`/`--retries`.
- If a function calls `getopts` multiple times, manage/reset `OPTIND` according to target shell rules; never assume parser state resets automatically across calls.
- Define a contract for repeated options: **last wins**, first wins, or error? This example uses **last wins**.
- Before using `retries` or `output_dir`, validate types and bounds.

For CLIs with many long options and complex relationships, a dedicated parsing library or a language like Python with `argparse` is often more maintainable.

## 14. Configuration Files Are Data, Not Shell Code

A common yet risky shortcut is loading config files as scripts:

```bash
# NEVER source untrusted files as a way to parse config:
# source "./settings.conf"
# . "./settings.conf"
```

`source` and `.` **execute file contents** in the current shell. If the file contains `rm`, command substitution, `PATH` mutations, or other commands, they execute with the script's privileges.

Define an **explicit data format**. This example specifies one `key=value` per line, no escaping, `#` line comments, and values preserved verbatim after the first `=`:

```text
# settings.conf — simplified format specific to this tool
output_dir=./shared-reports
retries=2
verbose=false
```

Bash parser:

```bash
load_config() {
    local config_file=$1
    local line key value

    if [[ ! -r $config_file ]]; then
        printf 'ERROR: cannot read config: %s\n' "$config_file" >&2
        return 2
    fi

    while IFS= read -r line || [[ -n $line ]]; do
        case $line in
            ''|'#'*) continue ;;
            *=*) ;;
            *)
                printf 'ERROR: config line missing =\n' >&2
                return 2
                ;;
        esac

        key=${line%%=*}
        value=${line#*=}
        case $key in
            output_dir) output_dir=$value ;;
            retries) retries=$value ;;
            verbose) verbose=$value ;;
            *)
                printf 'ERROR: unsupported config key: %s\n' "$key" >&2
                return 2
                ;;
        esac
    done < "$config_file"
}
```

**Scope of this example:** `load_config` intentionally assigns into `output_dir`, `retries`, and `verbose` declared `local` in the caller, relying on Bash **dynamic scoping** for `local` variables. If called standalone without those locals in scope, assignments affect global variables unintentionally. Use `load_config` only as an **internal helper with an explicit scope contract**, never as a public library API without a clean return mechanism.

For complex configurations, choose JSON/INI/TOML with a **proper parser** instead of inventing fragile custom quoting/escaping rules. The snippet above is not a general parser for those formats.

## 15. Deciding When to Load the Configuration File

Under **defaults < file < environment < CLI**, you must know the **config file path** before applying later layers. Two clear policies exist:

**A. Fixed location:** e.g., `./report.conf` in a predetermined directory. Document whether relative paths resolve from CWD or script directory, and decide whether a missing file is ignored or an error.

**B. `--config FILE` option:** users specify the file per run. To allow `--config` **anywhere** on the command line, a pre-parse pass is typically needed to locate `--config`, load the file, apply environment variables, and then parse all CLI options.

For smaller tools, you can **require `--config FILE` to appear first**, avoiding a two-pass parser—provided `--help` documents this constraint:

```text
report-tool [--config FILE] [--output DIR] [--retries N]
```

This grammar puts `--config` (if present) ahead of override options. **Never silently reload the config file after applying CLI flags**, or the lowest-precedence source will overwrite user intent.

## 16. Environment Variables Apply Only When Inherited

In Bash:

```bash
REPORT_DIR='./ci-artifacts' bash ./report.sh
```

supplies `REPORT_DIR` to that child `bash` invocation. Whereas:

```bash
REPORT_DIR='./ci-artifacts'
```

sets the variable in the current shell without **exporting** it to child processes. To pass it to child commands:

```bash
export REPORT_DIR='./ci-artifacts'
bash ./report.sh
```

At runtime, the environment is also shaped by `PATH`, user, shell, container, and CI tools. **Environment variables are not inherently trusted config sources**: anyone controlling the launch environment can override them.

When reading a variable:

```bash
if [[ ${REPORT_DIR+x} ]]; then
    output_dir=$REPORT_DIR
fi
```

`${REPORT_DIR+x}` expands to `x` whenever the variable is set (even if empty), and empty when unset. This distinguishes **"supplied as empty"** from **"not supplied"** so errors can be reported accurately.

Using `output_dir=${REPORT_DIR:-$output_dir}` would silently replace an empty string with the old value—valid only if your policy states **"empty means ignore."**

## 17. Validate After Merging Sources, Without Ignoring Source Errors

A clean, workable rule is:

1. Parse **each source** and report syntax/format errors immediately.
2. Merge sources in **precedence order**.
3. Validate **final values** for type, range, path constraints, and cross-field rules.
4. Where needed, verify resource/permission conditions **right before performing the operation**.

Example validating retry count in Bash:

```bash
validate_retries() {
    local retries=${1-}

    if [[ ! $retries =~ ^(0|[1-9][0-9]?)$ ]]; then
        printf 'ERROR: retries must be an integer 0..10\n' >&2
        return 2
    fi
    if (( retries > 10 )); then
        printf 'ERROR: retries must not exceed 10\n' >&2
        return 2
    fi
}
```

The regex matches `0` or one- to two-digit numbers with no leading zero; the numeric comparison bounds `0..10`. It **rejects** `''`, `'-1'`, `'3.5'`, `'03'`, and `'abc'`.

In another contract, `03` might be permitted and normalized to `3`. Whichever rule you pick, enforce it consistently—especially to avoid Bash's arithmetic trap of interpreting leading-zero integers as octal.

## 18. Complete Bash Example: File < Environment < CLI

Below is a **configuration simulation program** that only prints resolved configuration **without creating or deleting files**. Its concrete rules are:

- Defaults: `./reports`, `3` retries, `verbose=false`.
- Loads config only when the caller puts `--config FILE` **first**.
- Config file uses Section 14's simplified `key=value` format.
- Environment variables `REPORT_DIR`, `REPORT_RETRIES`, `REPORT_VERBOSE` override the file whenever **set**, even if empty.
- CLI flags `--output`, `--retries`, `--verbose`, `--quiet` apply last; if repeated, **last wins**.
- Invalid final values raise errors rather than reverting to defaults.

Save as `report-config.bash`:

```bash
#!/usr/bin/env bash
set -u

usage() {
    printf '%s\n' \
      'Usage: report-config.bash [--config FILE] [OPTIONS]' \
      'OPTIONS: --output DIR --retries N --verbose --quiet --help' \
      'Note: --config FILE (if provided) must appear first.'
}

error() {
    printf 'ERROR: %s\n' "$1" >&2
    return 2
}

main() {
    local output_dir='./reports'
    local retries='3'
    local verbose='false'
    local config_file=''
    local config_provided='false'
    local line key value

    # Step 1: check for config file at the documented position.
    if [[ ${1-} == --config ]]; then
        (( $# >= 2 )) || { error '--config requires FILE'; return 2; }
        config_file=$2
        config_provided='true'
        shift 2
    fi

    # Step 2: apply file; never source the config file.
    if [[ $config_provided == true ]]; then
        [[ -n $config_file && -f $config_file && -r $config_file ]] ||
            { error 'config missing or unreadable'; return 2; }

        while IFS= read -r line || [[ -n $line ]]; do
            case $line in
                ''|'#'*) continue ;;
                *=*) ;;
                *) error 'config line missing ='; return 2 ;;
            esac

            key=${line%%=*}
            value=${line#*=}
            case $key in
                output_dir) output_dir=$value ;;
                retries) retries=$value ;;
                verbose) verbose=$value ;;
                *) error "unknown config key: $key"; return 2 ;;
            esac
        done < "$config_file"
    fi

    # Step 3: environment — set to empty still counts as an override.
    if [[ ${REPORT_DIR+x} ]]; then
        output_dir=$REPORT_DIR
    fi
    if [[ ${REPORT_RETRIES+x} ]]; then
        retries=$REPORT_RETRIES
    fi
    if [[ ${REPORT_VERBOSE+x} ]]; then
        verbose=$REPORT_VERBOSE
    fi

    # Step 4: CLI arguments — highest precedence.
    while (( $# > 0 )); do
        case $1 in
            --output)
                (( $# >= 2 )) ||
                    { error '--output requires DIR'; return 2; }
                output_dir=$2
                shift 2
                ;;
            --retries)
                (( $# >= 2 )) ||
                    { error '--retries requires N'; return 2; }
                retries=$2
                shift 2
                ;;
            --verbose) verbose='true'; shift ;;
            --quiet) verbose='false'; shift ;;
            --help) usage; return 0 ;;
            --config)
                error '--config must appear first'
                return 2
                ;;
            --)
                shift
                if (( $# > 0 )); then
                    error 'positional arguments not accepted'
                    return 2
                fi
                ;;
            *)
                error "unsupported option: $1"
                return 2
                ;;
        esac
    done

    # Step 5: validate final values after all overrides.
    [[ -n $output_dir ]] ||
        { error 'output_dir must not be empty'; return 2; }

    [[ $retries =~ ^(0|[1-9][0-9]?)$ ]] ||
        { error 'retries must be an integer 0..10'; return 2; }
    (( retries <= 10 )) ||
        { error 'retries exceeds 10'; return 2; }

    case $verbose in
        true|false) ;;
        *) error 'verbose must be true or false'; return 2 ;;
    esac

    # Dry-print resolved config only; do not write files.
    printf 'output_dir=<%s>\n' "$output_dir"
    printf 'retries=<%s>\n' "$retries"
    printf 'verbose=<%s>\n' "$verbose"
}

main "$@"
```

Sample runs:

```bash
bash ./report-config.bash
REPORT_DIR='./ci-results' bash ./report-config.bash --retries 0
bash ./report-config.bash --output './Quarterly Report' --verbose
```

The first prints the three defaults. The second uses the environment directory and permits `0` retries. The third keeps the folder name with spaces as **a single argument**.

To test the file source, create `report.conf` with `output_dir=./shared`, `retries=2`, `verbose=false` as in Section 14, and run:

```bash
REPORT_DIR='./from-env' \
    bash ./report-config.bash --config './report.conf' \
    --output './from-cli' --retries 0
```

Precedence result:

```text
output_dir=<./from-cli>
retries=<0>
verbose=<false>
```

**Limitations of this example:** the `key=value` syntax is a custom minimal format that does not support spaces around key names, escapes, or inline comments; paths containing newlines also do not fit this `<...>` line output. In real products, specify a formal format/schema and enforce permissions on config files. Checking `-f`/`-r` upfront does not replace catching actual I/O errors if the file changes.

## 19. PowerShell: Parameters with Defaults in `param(...)`

PowerShell has built-in syntax for named, typed parameters:

```powershell
param(
    [string]$OutputDir = './reports',
    [ValidateRange(0, 10)]
    [int]$Retries = 3,
    [switch]$VerboseOutput
)

Write-Output "OutputDir: $OutputDir"
Write-Output "Retries: $Retries"
Write-Output "VerboseOutput: $VerboseOutput"
```

Save as `report.ps1` and call in PowerShell:

```powershell
.\report.ps1
.\report.ps1 -OutputDir '.\Final Report' -Retries 0
.\report.ps1 -VerboseOutput
```

`[ValidateRange(0, 10)]` constrains the integer parameter during binding. `[switch]` models a boolean toggle; its default when omitted is false, and callers can pass `-VerboseOutput:$false` to **turn it off explicitly**.

**Note:** the example uses `VerboseOutput` rather than PowerShell's common parameter `-Verbose`. When writing advanced functions with `[CmdletBinding()]`, common parameters like `-Verbose` carry built-in semantics and reserved names; distinguish them from custom application flags.

## 20. PowerShell: `$PSBoundParameters` Detects Explicit Overrides

Seeing a parameter value **equal to its default** does not prove the caller omitted it. A caller might deliberately pass `-Retries 3` even though the default is `3`.

Inside a PowerShell function:

```powershell
function Show-RetryPolicy {
    param([int]$Retries = 3)

    if ($PSBoundParameters.ContainsKey('Retries')) {
        Write-Output "Caller supplied: $Retries"
    }
    else {
        Write-Output "Using default: $Retries"
    }
}

Show-RetryPolicy
Show-RetryPolicy -Retries 3
Show-RetryPolicy -Retries 0
```

`$PSBoundParameters` is a dictionary of explicitly bound parameters in that function/script invocation, not a list of all parameters with defaults. It preserves **override intent**, including `0` or `$false`.

In particular, when distinguishing **omitted** from **passed `$null` or empty string**, never test just `if ($OutputDir)`. For `[string]` parameters, type conversion during binding can alter values; prefer `ContainsKey` combined with explicit validation such as `[ValidateNotNullOrEmpty()]` where appropriate.

## 21. PowerShell: Merging JSON, Environment, and CLI in Order

Instead of sourcing a PowerShell file of arbitrary code, store configuration in **JSON**:

```json
{
  "outputDir": "./from-config",
  "retries": 2,
  "verbose": false
}
```

A PowerShell function can execute these steps **without creating config files**:

```powershell
function Resolve-ReportOptions {
    param(
        [string]$ConfigPath,
        [string]$OutputDir,
        [Nullable[int]]$Retries,
        [Nullable[bool]]$VerboseOutput
    )

    $resolved = [ordered]@{
        OutputDir = './reports'
        Retries = 3
        VerboseOutput = $false
    }

    if ($PSBoundParameters.ContainsKey('ConfigPath')) {
        if (-not (Test-Path -LiteralPath $ConfigPath -PathType Leaf)) {
            throw "Config not found: $ConfigPath"
        }
        $config = Get-Content -LiteralPath $ConfigPath -Raw |
            ConvertFrom-Json -ErrorAction Stop

        if ($null -ne $config.outputDir) {
            $resolved.OutputDir = $config.outputDir
        }
        if ($null -ne $config.retries) {
            $resolved.Retries = $config.retries
        }
        if ($null -ne $config.verbose) {
            $resolved.VerboseOutput = $config.verbose
        }
    }

    if (Test-Path Env:REPORT_DIR) {
        $resolved.OutputDir = $env:REPORT_DIR
    }
    if (Test-Path Env:REPORT_RETRIES) {
        $resolved.Retries = $env:REPORT_RETRIES
    }
    if (Test-Path Env:REPORT_VERBOSE) {
        $resolved.VerboseOutput = $env:REPORT_VERBOSE
    }

    if ($PSBoundParameters.ContainsKey('OutputDir')) {
        $resolved.OutputDir = $OutputDir
    }
    if ($PSBoundParameters.ContainsKey('Retries')) {
        $resolved.Retries = $Retries
    }
    if ($PSBoundParameters.ContainsKey('VerboseOutput')) {
        $resolved.VerboseOutput = $VerboseOutput
    }

    [pscustomobject]$resolved
}
```

**This demonstrates source ordering**, not complete validation. Final types must be parsed and validated: environment variables are **strings**, while JSON can contain strings, numbers, booleans, `null`, or arrays; never use `[bool]'false'` to convert config text because non-empty strings coerce to `true`. Parse `'true'`/`'false'` explicitly and reject everything else.

If you need a policy where "JSON `null` clears a setting," do not rely on `$null -ne ...` above; distinguish a **missing property** from a **present property whose value is null**, and define what it means. For specified configs, read/parse errors must fail loudly rather than being silently ignored.

## 22. PowerShell: Validate Final Values Instead of Relying on Truthy/Falsy

In PowerShell, environment and JSON inputs can arrive with different types than bound parameters. Never write `if ($env:REPORT_RETRIES)` to check whether an override exists; separate **detecting whether a source provided a value** from **parsing the final value**.

Validation function example:

```powershell
function Assert-ReportOptions {
    param([Parameter(Mandatory)]$Options)

    if ([string]::IsNullOrWhiteSpace([string]$Options.OutputDir)) {
        throw 'OutputDir must not be empty'
    }

    $parsedRetries = 0
    $retriesText = [string]$Options.Retries
    if (-not [int]::TryParse($retriesText, [ref]$parsedRetries)) {
        throw 'Retries must be an integer'
    }
    if ($parsedRetries -lt 0 -or $parsedRetries -gt 10) {
        throw 'Retries must be in range 0..10'
    }

    $verboseText = [string]$Options.VerboseOutput
    if ($verboseText -notin @('True', 'False')) {
        throw 'VerboseOutput must be true or false'
    }

    [pscustomobject]@{
        OutputDir = [string]$Options.OutputDir
        Retries = $parsedRetries
        VerboseOutput = [bool]::Parse($verboseText)
    }
}
```

Run after defining `Resolve-ReportOptions` from Section 21:

```powershell
$rawOptions = Resolve-ReportOptions -Retries 0
$options = Assert-ReportOptions -Options $rawOptions
$options
```

`-Retries 0` is preserved as a **valid** override. The function returns an object with strong types instead of coercing `'false'` to Boolean via truthiness.

`[string]::IsNullOrWhiteSpace` rejects whitespace-only strings—a sound rule for output paths. Paths with **internal** spaces like `C:\Final Report` remain valid.

## 23. PowerShell: Empty Environment Variables and CLI Switches

In PowerShell:

```powershell
$env:REPORT_RETRIES = '0'
$env:REPORT_VERBOSE = 'false'
```

Environment variables store **strings**. Never write `[bool]$env:REPORT_VERBOSE`: the non-empty string `'false'` evaluates to `true` under PowerShell truthiness rules.

`Test-Path Env:REPORT_RETRIES` is commonly used to check variable existence. Note, however, that **empty environment variables** behave differently between Windows PowerShell 5.1 and PowerShell 7+ on some platforms. If distinguishing **unset** from **empty** is critical, verify on your target runtime and prefer explicit configuration interfaces over guessing.

With `[switch]`, you can distinguish omitted, explicitly enabled, and explicitly disabled:

```powershell
function Show-VerboseChoice {
    param([switch]$VerboseOutput)

    if ($PSBoundParameters.ContainsKey('VerboseOutput')) {
        Write-Output "Provided: $($VerboseOutput.IsPresent)"
    }
    else {
        Write-Output 'Switch not provided'
    }
}

Show-VerboseChoice
Show-VerboseChoice -VerboseOutput
Show-VerboseChoice -VerboseOutput:$false
```

`if ($VerboseOutput)` checks only on/off state, while `ContainsKey` reveals whether the caller **explicitly supplied** the parameter—essential when applying precedence over an earlier config layer.

## 24. Python `argparse`: Preserving Intent When Callers Pass `0`

Python's `argparse` parses long options and generates help text. When you must know **whether a user passed an option**, use `default=None`:

```python
import argparse
import os

parser = argparse.ArgumentParser()
parser.add_argument("--output", default=None)
parser.add_argument("--retries", type=int, default=None)
args = parser.parse_args()

defaults = {"output": "./reports", "retries": 3}
config = {"output": "./shared", "retries": 2}  # Already parsed

resolved = defaults.copy()
resolved.update(config)

if "REPORT_DIR" in os.environ:
    resolved["output"] = os.environ["REPORT_DIR"]

if "REPORT_RETRIES" in os.environ:
    # Keep raw value; CLI can override this source.
    resolved["retries"] = os.environ["REPORT_RETRIES"]

if args.output is not None:
    resolved["output"] = args.output

if args.retries is not None:
    resolved["retries"] = args.retries

if not isinstance(resolved["output"], str) or not resolved["output"].strip():
    parser.error("output must not be empty")

try:
    if isinstance(resolved["retries"], bool):
        raise ValueError("boolean is not a retry count")
    resolved["retries"] = int(resolved["retries"])
except (TypeError, ValueError):
    parser.error("retries must be an integer")

if not 0 <= resolved["retries"] <= 10:
    parser.error("retries must be within 0..10")

print(resolved)
```

This matches the Bash/PowerShell precedence model. `config` is just a **pre-parsed** dictionary, not a real file loader; real apps must validate config files separately. Parsing `retries` into an integer happens **after applying CLI flags**, allowing valid CLI overrides to supersede malformed environment values, consistent with the Bash example's final-value validation policy. If your app requires every present source to be valid, validate each source immediately upon loading and document that stricter policy. Note also that Python accepts `'03'` as `3`, whereas the earlier Bash example rejects leading zeros—a **parsing policy difference that must be aligned if two tools share a contract**.

A classic mistake is writing `if args.retries:`, which ignores `0` even though it is valid. `is not None` accurately detects provided options whenever `None` is not a valid user value. If `None` itself is a valid override, use a **dedicated sentinel** or check option presence explicitly.

## 25. Do Default Paths Resolve Relative to CWD or Script Location?

`./reports` is a **relative** path, normally resolved from the process's **current working directory (CWD)**. It does not automatically mean "a `reports` folder beside the script file."

Example:

```bash
cd /tmp
bash /opt/tools/report.sh --output ./reports
```

Unless the script changes CWD, `./reports` points to `/tmp/reports`, not `/opt/tools/reports`.

When designing the interface, pick a consistent rule:

1. User-supplied paths resolve **relative to the caller's CWD**.
2. Internal script resources resolve relative to the **script's directory**.
3. Application data uses an OS-appropriate configured location.

In Bash, a common way to locate the script's directory:

```bash
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
printf 'Script dir: %s\n' "$script_dir"
```

This relies on Bash-specific `BASH_SOURCE` and has limitations with symlinks and sourcing. In PowerShell scripts, `$PSScriptRoot` points to the script's directory; in Python, use `pathlib.Path(__file__)` where `__file__` is defined.

Never resolve paths using `eval` or command-string concatenation. If inputs contain spaces, wildcards, leading `-`, or symlinks, preserve argument boundaries and check each tool's path rules.

## 26. Dynamic Defaults: When Are They Computed, and in Which Time Zone?

Defaults sometimes depend on the current time, CWD, username, or command output:

```bash
generate_name() {
    local prefix=${1:-report}
    local day
    day=$(date +%Y%m%d) || return 1
    printf '%s-%s\n' "$prefix" "$day"
}
```

This function computes the date **on every call**. If multiple steps in a workflow must share the same date, freeze the value **once** and pass it as a parameter:

```bash
generate_name_fixed() {
    local prefix=${1:-report}
    local day=${2:?Missing run day}
    printf '%s-%s\n' "$prefix" "$day"
}

run_day=$(date -u +%Y%m%d) || exit 1
generate_name_fixed report "$run_day"
```

`date -u` uses UTC on standard Unix tools. In real applications, specify both time zone and timestamp pinning explicitly. When CI runs cross midnight or span machines in different local time zones, unpinned dynamic defaults can scatter outputs across different folders.

Defaults containing command substitutions can also run **code with side effects**. Avoid fallback expressions that delete files, transmit data, or make network calls unintentionally; compute defaults separately and check errors explicitly.

## 27. Defaults and Precedence Are Part of the Versioned API

Once other scripts depend on your function/library, changing defaults or override precedence alters behavior **even when callers change nothing**:

| Change | Risk |
| --- | --- |
| Default `retries` changed from `3` to `10` | Increases request load and runtime |
| Default `output_dir` changed from `./reports` to a shared folder | Can write into unintended locations |
| Environment beats CLI instead of CLI beating environment | Explicit user overrides get ignored |
| Empty string changed from "error" to "fallback" | Masks CI misconfigurations |
| Key `output_dir` renamed to `destination` | Old configs silently stop working |

Document defaults and precedence in `--help` and API docs, test **zero-argument invocations**, adopt deprecation policies for key renames, and consider `schema_version` for multi-field configs.

A **default** is part of the API contract, not a mere implementation detail. Above all, **never silently ignore unknown configuration keys** when users might assume their settings took effect.

## 28. CLI Overrides and Paths with Special Characters

Even after resolving the right configuration value, you must still pass it to external programs while preserving **argument boundaries**, especially when paths contain spaces.

In Bash:

```bash
destination='./Final Report'
args=(--output "$destination" --retries 0)

# Illustrative program name; must exist in a real environment:
report-tool "${args[@]}"
```

The `args` array keeps `./Final Report` as **one argument**, and `0` is passed as `'0'` per standard CLI convention.

Never do this:

```bash
# RISK: concatenating program and arguments into a string to re-parse
# command_text="report-tool --output $destination"
# eval "$command_text"
```

When a filename starts with `-`, some CLIs require `--` to end option parsing:

```bash
file='./-draft.txt'
grep -F -- 'ERROR' "$file"
```

`--` is a convention in many GNU/BSD utilities, **not guaranteed across all programs**. Check each target command's interface rather than assuming every CLI shares the same end-of-options marker.

PowerShell should likewise keep arguments structured and use the call operator:

```powershell
$program = 'report-tool'
$arguments = @('--output', '.\Final Report', '--retries', '0')
& $program @arguments
```

Argument passing to **native executables** in PowerShell differs in edge cases between Windows PowerShell 5.1 and PowerShell 7+. For tricky inputs containing double quotes, empty strings, or control characters, test with a small program that prints actual `argv`.

## 29. Configuration Security: Never Treat Files, Env Vars, or CLI Flags as Secret Vaults

Clean precedence **does not replace** source and access control:

- **Config files:** never `source` or `eval` external files; files holding secrets require minimal permissions and secure storage locations.
- **Environment variables:** convenient in CI, yet inspectable by same-user processes, diagnostic tools, crash dumps, or observability collectors depending on platform; not a secret vault.
- **CLI arguments:** can appear in shell history, execution logs, and process listings on some systems; avoid `--password=...` whenever a safer channel exists.
- **Error messages:** never dump full config files, tokens, or passwords on format errors.
- **Output paths:** never create or delete outside allowed directories merely because an env var or CLI flag points there.
- **Interpreter and `PATH`:** callers can trick scripts into running an untrusted binary if `PATH` is manipulated.

Defaults for dangerous actions should follow **least-impact** principles:

```text
dry_run = true     # Design example, not universal config syntax
overwrite = false
delete_existing = false
```

Never allow a display flag like `--verbose` to silently trigger writes/deletes, or let `--output ''` resolve to CWD and overwrite uncontrolled files.

In centrally managed environments, certain policies—like **allowed directory allowlists**, max retries, or target endpoints—may need to **forbid CLI overrides**. In that case, separate **mandatory policy** from **user-configurable options** rather than simply inverting source order.

## 30. Error Messages, Stdout, and Exit Codes on Bad Config

Tools emitting machine-readable output must keep **stdout clean**; config validation errors belong on stderr with a nonzero exit code.

Bash pattern:

```bash
validate_output_dir() {
    local directory=${1-}

    if [[ -z $directory ]]; then
        printf 'ERROR: --output must not be empty\n' >&2
        return 2
    fi

    # Validate only; do not create or delete directories here.
    return 0
}

if validate_output_dir './results'; then
    printf '%s\n' '{"ok":true}'
else
    status=$?
    printf 'Cannot proceed, code %s\n' "$status" >&2
    exit "$status"
fi
```

By application-defined convention, you might use:

| Status | Meaning |
| --- | --- |
| `0` | Valid configuration, task succeeded |
| `2` | Invalid CLI/config syntax |
| `1` | Operational error or other runtime failure |

These are **illustrative conventions**, not universal codes across every CLI. When calling external tools, follow each tool's documented exit statuses.

With pipelines:

```bash
set -o pipefail
producer | consumer
```

`pipefail` detects upstream failures per Bash rules, yet does not verify config validation ran cleanly. Validate **during parsing**, **after overrides**, **before opening resources**, and **after operations**—never inspect stdout alone.

In PowerShell, `throw` and errors follow PowerShell mechanics; check `$LASTEXITCODE` for native executables and error records/`$?` for cmdlets. Propagate failures per runner/CI contract rather than ignoring errors simply because a message printed to the terminal.

## 31. Precedence and Boundary-Value Test Matrix

Suppose:

- Default `output_dir=./reports`, `retries=3`.
- Config `output_dir=./shared`, `retries=2`.
- Env `REPORT_DIR=./ci`, `REPORT_RETRIES=1`.
- CLI `--output ./run --retries 0`.

Verify every scenario:

| Scenario | Expected Outcome |
| --- | --- |
| No config/env/CLI | `./reports`, `3` |
| Config only | `./shared`, `2` |
| Config + env | `./ci`, `1` |
| Config + env + CLI | `./run`, `0` |
| Env `REPORT_RETRIES=0` | `0`, **never** falls back to `3` |
| Env `REPORT_DIR=''`, no CLI override | **Error** because directory is empty |
| Env `REPORT_DIR=''`, valid CLI `--output` | Uses CLI if validation runs after overrides |
| CLI `--retries abc` | **Error**, does not fall back to `3` |
| CLI `--retries -1` or `11` | **Out-of-range error** |
| Repeated CLI `--retries 2 --retries 0` | `0` under "last wins" policy |
| Config file specified yet missing | **Error**, not ignored |
| Config contains unsupported key | **Parse error**, catches typos |
| Directory name with spaces | Preserved as **a single value** |
| Bash 3 / POSIX `sh` running `[[` script | Compatibility not guaranteed; require proper Bash version |

**Testing tip:** never verify only that the right string printed—verify **stdout, stderr, and exit status**. For empty-config error cases, confirm the script **never wrote into the default directory** when the policy treats empty as an error.

When multiple sources exist, toggle **one source at a time** to confirm the expected winner instead of testing only one happy path.

## 32. Case Study: A Backup Function for Terminal and CI

**Requirement:** a backup tool uses safe defaults, while CI needs to override destination path and retry count.

Proposed interface:

```text
backup-tool [--config FILE] [--destination DIR] [--retries N] [--dry-run]
```

Contract definition:

- `destination` defaults to a defined app folder; relative paths resolve from CWD or a documented location, stated explicitly.
- `retries` defaults to `2`; overridable within `0..5`.
- `dry-run` defaults to `true` during testing, switching to real execution only via a controlled explicit flag.
- Config file is optional; `BACKUP_DIR` and `BACKUP_RETRIES` configure CI runs.
- CLI is the final, highest source for **override-permitted** keys.

Execution flow:

```mermaid
flowchart TD
    A["Read argv, env, and config"] --> B["Resolve precedence"]
    B --> C["Validate path and retries range"]
    C --> D{"Dry-run?"}
    D -->|Yes| E["Print plan without writing/deleting"]
    D -->|No| F["Execute with least privilege"]
    F --> G["Check exit code, report result"]
    E --> G
```

Cases to test before enabling real writes:

1. No arguments passed: script only prints the safe default plan.
2. CI sets `BACKUP_DIR` containing spaces: not split into multiple arguments.
3. Operator passes `--retries 0`: keeps `0`, does not revert to default.
4. CLI specifies empty directory or path outside allowed root: **fails before any write**.
5. Malformed config file: fails loudly instead of silently using other sources.
6. Run under an unsupported interpreter syntax: reports environment requirement without touching target files.

This study shows that **defaults, precedence, validation, and operational safety** are separate layers. Getting override order right alone does not make a backup command safe.

## 33. Troubleshooting When Config Overrides "Have No Effect"

When a user supplies a value yet the tool still uses a default or different value, diagnose in order:

1. **Verify interpreter and version.** Is it Bash, POSIX `sh`, PowerShell 5.1, or `pwsh` 7+? Are `[[ ... ]]`, `local`, or `$PSBoundParameters` supported?
2. **Check exact key names.** Does CLI take `--output` or `--output-dir`? Does the file use `output_dir` or `outputDir`? Is the env var spelled `REPORT_DIR`?
3. **Verify the source was actually supplied.** Was the env var `export`ed to the child process? Is the PowerShell parameter inside `$PSBoundParameters`?
4. **Distinguish unset from empty.** Bash `${x-word}` differs from `${x:-word}`; PowerShell must separate unbound from `$null` and empty strings.
5. **Verify application order.** Is any code **reloading config after CLI** or reapplying defaults after overrides?
6. **Check final validation.** Is `0` accepted for retries? Is `'false'` coerced to Boolean true? Are paths quoted properly?
7. **Check relative paths.** Do CI/IDE and dev terminal share the same CWD? Are spaces or symlinks involved?
8. **Inspect external program calls.** Are `"${args[@]}"` in Bash or PowerShell splatting used properly? Could filenames starting with `-` look like flags?
9. **Check streams and exit codes.** Do parse errors go to stderr with nonzero status? Does a pipeline mask an upstream failure?
10. **Inspect without leaking secrets.** You can print the **winning source name** and non-sensitive values, never tokens, passwords, or entire config files.

In real tools, a diagnostic mode can display:

```text
output_dir: <./from-cli> (source: cli)
retries:    <0>          (source: cli)
verbose:    <false>      (source: default)
```

This is a **human-readable report format**; in machine-readable APIs, emit a JSON object with explicit field names and never mix logs into data.

## 34. Practice Exercises

**Exercise 1 — Precedence.** Given default `retries=3`, file `2`, environment `1`, and CLI `0`, what is the final value under default < file < env < CLI?

**Exercise 2 — Unset vs. Empty.** In Bash, `unset X` and compare `${X-default}` with `${X:-default}`. Repeat with `X=''` and `X='value'`.

**Exercise 3 — Assign or Not?** Explain the difference between `${RETRIES=3}` and `${RETRIES:=3}` when the variable is set to empty. Inspect the variable's value afterward.

**Exercise 4 — Mandatory vs. Optional.** Design a mandatory `API_URL` and optional `TIMEOUT`. When should you use `${API_URL:?message}`, and when should a function return an error status instead?

**Exercise 5 — Bash Function.** Write `greet NAME [PREFIX]` defaulting to `PREFIX=Hello`. Clarify whether passing `''` means "no prefix" or "use default."

**Exercise 6 — Local Variables.** Call a Bash function declaring `local output_dir`, then print the calling shell's `output_dir`. Explain why the two values need not match.

**Exercise 7 — Command Substitution Exit Code.** Write a function calling a simulated failing producer and capturing stdout. Compare `local value=$(producer)` with separating `local value; value=$(producer)` when catching errors.

**Exercise 8 — CLI Parser.** Implement `--output DIR` and `--retries N` using `while`/`case`/`shift`. Test `./Final Report`, unknown flags, and missing values.

**Exercise 9 — `getopts`.** Write a POSIX `sh` version with `getopts 'o:r:'`. Why doesn't this parser natively support `--output`/`--retries` like modern libraries?

**Exercise 10 — Safe Config Files.** Create a valid `key=value` file with comments and an unknown key. Explain why you must not `source` an untrusted config file.

**Exercise 11 — Source Ordering.** Run Section 18's Bash script with config, environment, and CLI all setting `output_dir`. Prove CLI wins even when the environment variable is exported.

**Exercise 12 — Empty Values.** Set `REPORT_DIR=''` with no `--output`. Why must the script error under the example contract? Then pass `--output ./results` and observe the result.

**Exercise 13 — Zero Retries.** Set `REPORT_RETRIES=0`. Explain why truthy/falsy logic must not control overrides; test in Bash, PowerShell, and Python.

**Exercise 14 — Validation.** For `retries` values `''`, `-1`, `0`, `3`, `03`, `11`, and `abc`, identify which are accepted by the Bash sample and why.

**Exercise 15 — PowerShell Defaults.** Write a function `param([int]$Retries = 3)` and test calling with no args, `-Retries 3`, and `-Retries 0`. Use `$PSBoundParameters.ContainsKey('Retries')` to distinguish them.

**Exercise 16 — PowerShell Switches.** Compare `Show-VerboseChoice`, `Show-VerboseChoice -VerboseOutput`, and `Show-VerboseChoice -VerboseOutput:$false`. Why is a plain `if` test on a switch insufficient for precedence?

**Exercise 17 — JSON + Environment + CLI.** Create a JSON report config, combine `ConvertFrom-Json`, environment variables, and `$PSBoundParameters` per Section 21, then run `Assert-ReportOptions` to validate final types.

**Exercise 18 — Paths and CWD.** Invoke the same script with `--output ./reports` from two different directories. Explain the difference and propose a predictable path policy.

**Exercise 19 — String Booleans.** Why is `[bool]'false'` in PowerShell unsafe for parsing environment values? Write logic accepting only `'true'` or `'false'`.

**Exercise 20 — Versioning.** A tool changes default `retries` from `3` to `10`. Although parameter names stayed identical, how can existing CI jobs be impacted?

**Exercise 21 — Security.** A user passes an out-of-bounds directory and a token via CLI arguments. List the checks needed before writing and how to protect sensitive values.

**Exercise 22 — Comprehensive Design.** Design a backup CLI with `--config`, `--destination`, `--retries`, `--dry-run`, two environment variables, and safe defaults. Write out the precedence table, test matrix, and stdout/stderr/exit-status conventions before coding.

## 35. Key Takeaways

- **Defaults are part of the function/CLI contract**: names, types, units, empty-value semantics, and override order must be explicit.
- **Define a consistent precedence order**, e.g., defaults < config file < environment < CLI (adjusted if organizational policy requires).
- **Never conflate unset, empty, `0`, and `false`**. Each state can carry distinct meaning.
- In Bash, **`${x-word}`** falls back when unset; **`${x:-word}`** falls back when unset or empty; **`=`/`:=`** also assign; **`?`/`:?`** fail when values are missing per corresponding rules.
- **Use `local` and `"$@"`/`"${args[@]}"` in Bash functions** to avoid unintended variable mutation and preserve argument boundaries.
- **CLI options and environment values must be parsed and validated**, never trusted raw; config files must never be `source`d if untrusted.
- **PowerShell `param(...)` and `$PSBoundParameters`** distinguish defaults from explicitly bound parameters, including `0` and `$false`.
- **Never coerce `'false'` to Boolean** via truthiness; parse explicitly and reject invalid values.
- **Relative paths, CWD, `PATH`, and active interpreters** determine outcomes across terminals, IDEs, CI, and containers.
- **Validate final configuration before use**, while still handling real I/O errors when touching files or external programs.
- **Write errors to stderr, return documented exit codes, and keep stdout clean** when tools emit machine-readable output.
- **Test precedence order and boundary values**, not only ideal calls supplying every valid argument.

Good design of **default parameters and configuration overrides** makes CLI functions and libraries reusable, reduces hidden environment coupling, and clarifies why a final value was chosen—a core foundation for safe, testable, maintainable Bash and PowerShell automation.
