# Distinguishing Stdout Output Values from Return Status Codes

## 1. Why Can a Function That Prints "42" Still Fail?

In the shell, a function can simultaneously:

- Write **data** to the standard output stream (*stdout*).
- Write **diagnostic messages** to the standard error stream (*stderr*).
- Terminate with a **success/failure status** (*return status* or *exit status*).

These three outputs **do not substitute for one another**. A Bash function can print `42` and then `return 7`: its data is `42`, while the status of the call is `7`. Conversely, a function might print zero bytes yet `return 0`, meaning it successfully completed a task that produces no data.

In particular, the `return` keyword **differs between Bash and PowerShell**:

- In **Bash**, `return N` exits the function and sets a **numeric status**, without sending the value `N` to stdout.
- In **PowerShell**, `return expression` exits the function/script block and can emit the **expression value onto the Success output stream**. It is not how you set a native exit code `N`.

This lesson is part of the **Functions and Libraries** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. Its goal is mastering the command line across shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes—while writing scripts, controlling processes, configuring `PATH`, and distinguishing Bash from PowerShell for safe, testable automation.

After this lesson, you will be able to:

1. Design output–error–status contracts for shell functions and libraries.
2. Return Bash data via stdout, return status via `return`, and capture both at the right moment.
3. Avoid the pitfalls of `local x="$(func)"`, `$(...)`, pipelines, and `set -e`.
4. Distinguish `return`, `Write-Output`, `throw`, and `exit` in PowerShell.
5. Understand how `$?` in Bash differs from `$?` in PowerShell, and when to use `$LASTEXITCODE`.
6. Write testable CI wrappers/entry points without mixing data and logs.

## 2. The Three-Channel Contract of a Function

| Channel | Bash/Unix | PowerShell | Purpose |
|---|---|---|---|
| **Success data** | Bytes written to stdout, FD 1 | Objects via Success stream 1; converted when crossing to native | Values for the next step to process |
| **Errors/diagnostics** | Bytes written to stderr, FD 2 | ErrorRecord via Error stream 2; separate Warning/Information streams | Explaining failures and operational details |
| **Execution status** | Numeric code from function/command, read via `$?` | Boolean `$?` for last command; native code via `$LASTEXITCODE` | Deciding whether to continue, retry, or abort |

```mermaid
flowchart TD
    A["Caller invokes function / command"] --> B["Function processes"]
    B --> C["Output: data"]
    B --> D["Diagnostics: warnings / errors"]
    B --> E["Status: success or failure"]
    C --> F["Caller parses / saves result"]
    D --> G["Caller logs / diagnoses"]
    E --> H{"Continue workflow?"}
    H -->|"Yes"| I["Next step"]
    H -->|"No"| J["Handle error / return code to CI"]
```

A well-defined library API typically commits to:

- **Structured Success output without banners or progress noise.**
- **A dedicated diagnostic channel** so log lines are never misparsed as data.
- **Status reflecting the function's business contract.** Never infer failure merely from empty output, nor infer success just because partial output was emitted.
- **Callers checking both status and data** before proceeding.

## 3. Stdout, Stderr, and Status Are Two Streams Plus One Result, Not Three Strings

On Unix, a process normally has these file descriptors:

```text
FD 0 = stdin  → incoming data
FD 1 = stdout → result data
FD 2 = stderr → error/diagnostic messages

Exit status = execution outcome received by the shell / OS
              (does not travel on FD 1 or FD 2)
```

Example of a Bash function:

```bash
example() {
  printf '42\n'
  printf 'Diagnostic warning\n' >&2
  return 7
}

example
status=$?
printf 'Status=<%s>\n' "$status"
unset -f example
```

Observations:

- `42` goes through stdout.
- `Diagnostic warning` goes through stderr, which the terminal also typically displays.
- `$?` after `example` is **7**; `return 7` does not print the number `7`.
- The final `printf` returns a new status of `printf` itself, so you must **capture status before logging**.

Terminals usually display stdout and stderr together on screen. Therefore, "seeing text on screen" does not tell you which channel produced it.

## 4. Bash: `return N` Sets Status Code, Not Data

A Bash function uses `return` to end an invocation with a numeric status:

```bash
check_positive() {
  local n=${1-}

  # Accept decimal digits only; do not evaluate arbitrary expressions.
  [[ $n =~ ^[0-9]+$ ]] || return 2

  if (( 10#$n > 0 )); then
    return 0
  fi

  return 2
}

if check_positive 5; then
  printf 'Valid positive number\n'
else
  status=$?
  printf 'Invalid, code %s\n' "$status" >&2
fi

unset -f check_positive
```

Here `check_positive` emits no data and only reports status. `if` in Bash tests the **command's exit status**: `0` generally means "true/success," and nonzero means "false/failure" in a shell conditional.

Key points to remember:

- `return 0` means success; it **does not** emit the string `0` to stdout.
- `return 2` reports status `2` to the caller; the meaning of `2` must be defined by the function's API.
- `return 'hello'` is **not** string-return syntax as in many programming languages; Bash expects a numeric argument in the status range.
- A Bash function does not return an object or string directly through `return` like Python or PowerShell functions.

### Code Range and Portability

In many POSIX shells, exit statuses are observed in the 0–255 range and can be truncated to the low byte. Avoid defining codes like `256` or `1000` and expecting callers on all platforms to preserve them. Pick small, documented codes and avoid colliding with shell conventions for signals or command-not-found when possible.

## 5. Bash: Without `return`, Status Is the Last Command's Status

```bash
greet() {
  printf 'Hello\n'
}

greet
status=$?
printf 'Status=%s\n' "$status"

unset -f greet
```

When `printf` succeeds, `greet` normally returns status `0`, even without writing `return 0`. If the last command fails, the function carries that last command's status.

**Major trap:** an earlier step fails, but a trailing message-printing command succeeds:

```bash
run_steps_bad() {
  false
  printf 'Reached end of function\n'
}

run_steps_bad
status=$?
printf 'Observed status: %s\n' "$status"

unset -f run_steps_bad
```

Normally `status` is `0`, because `printf` succeeded. That **does not prove all steps in the function succeeded**.

Check every required step explicitly and return an intentional status:

```bash
run_steps_good() {
  if ! false; then
    printf 'Required step failed\n' >&2
    return 7
  fi

  printf 'Task completed\n'
  return 0
}

run_steps_good
status=$?
printf 'Status: %s\n' "$status"
unset -f run_steps_good
```

`! false` inverts the status of `false`; this example merely simulates failure. When you need to **preserve the original error code**, never read `$?` after `! command` because it has been inverted; use `if command; then ... else code=$?; ... fi`.

## 6. Bash Functions Return Data via Stdout, Status via `return`

A simple API returning a text record:

```bash
make_label() {
  local name=${1-}

  if [[ -z $name ]]; then
    printf 'Missing input name\n' >&2
    return 2
  fi

  printf 'label:%s\n' "$name"
  return 0
}

make_label 'alpha beta'
status=$?
printf 'Status=%s\n' "$status"

unset -f make_label
```

`printf 'label:%s\n'` emits data. `return 0` indicates the call succeeded. With an empty name, the function writes diagnostics only to stderr and returns status `2`.

**There is no rule requiring a failing function to emit zero bytes.** A streaming function might output several lines before hitting an error at the end. Therefore, the caller must **check status before treating the output as a complete artifact**.

### Why Avoid `echo` for Arbitrary Data?

`echo` behaves inconsistently across shells when arguments start with `-n` or contain backslash escapes; for machine-readable data, `printf '%s\n' "$value"` is far more predictable. When exact bytes must be preserved without adding LF, use `printf '%s'` together with an explicit length- or delimiter-based protocol.

## 7. Bash: Stdout Can Be Empty on Success and Non-Empty on Failure

```bash
do_nothing_successfully() {
  return 0
}

produce_then_fail() {
  printf 'partial-result\n'
  return 9
}

do_nothing_successfully
first_status=$?

produce_then_fail
second_status=$?

printf 'First=%s Second=%s\n' "$first_status" "$second_status"

unset -f do_nothing_successfully produce_then_fail
```

Results:

| Function | stdout | Status | Meaning |
|---|---|---|---|
| `do_nothing_successfully` | No data | `0` | Succeeded with empty output |
| `produce_then_fail` | `partial-result` | `9` | Produced *incomplete* data, yet the operation failed |

Never adopt the rule **"empty stdout means error,"** because a valid check might need to print nothing. Nor adopt the rule **"non-empty stdout means success,"** because output may only be partially generated.

For APIs requiring **atomic/all-or-nothing** output, the function should stage output temporarily and publish it only after all steps succeed, or the caller should hold output in a staging area and commit only after checking status and validation.

## 8. Bash: Stderr Is for Diagnostics, Never Mixed into Data

```bash
emit_record() {
  printf 'id=42\n'
  printf 'INFO: loaded fallback configuration\n' >&2
  return 0
}

emit_record
status=$?
printf 'Status=%s\n' "$status"
unset -f emit_record
```

If a downstream parser expects every stdout line to have the form `key=value`, the `INFO:...` message on stderr will not pollute the data. However, if invoked as:

```bash
emit_both() {
  printf 'id=42\n'
  printf 'WARNING: diagnostic\n' >&2
}

emit_both 2>&1
unset -f emit_both
```

`2>&1` merges stderr into stdout (at redirection time), making it impossible for downstream parsers to distinguish byte origins. In Bash, this operator **duplicates the file descriptor target**, without propagating exit status down the pipe.

Do not confuse "messages" with "failure": a command can write warnings to stderr and still `return 0`; a command can fail without writing anything to stderr. **Status and data are two independent contracts**.

## 9. Bash: Capturing Data via Command Substitution

To capture a function's stdout into a variable:

```bash
get_name() {
  printf 'Lan Minh\n'
  return 0
}

name="$(get_name)"
status=$?

printf 'Data=<%s>\n' "$name"
printf 'Status=<%s>\n' "$status"

unset -f get_name
```

Here:

1. `$(get_name)` executes the function in a command-substitution context and captures **stdout**.
2. `name=...` stores the captured string in a Bash variable.
3. An assignment containing **only a command substitution** takes the exit status of the last substitution, so `$?` immediately afterward normally reflects `get_name`'s status.
4. Quote `"$name"` so its content is not split into multiple arguments or globbed.

**If you run `printf` before saving `$?`, the status variable will reflect `printf` instead of the assignment/substitution.**

Simple APIs can use this approach, though it does not fit every byte payload or very large stdout streams.

## 10. Trap: `local value="$(func)"` Can Mask Error Codes

In Bash, `local` is itself a builtin that returns a status; combining variable declaration with command substitution can allow `local`'s status to **mask a failure status from the called function**.

```bash
fail_with_data() {
  printf 'partial\n'
  return 7
}

bad_wrapper() {
  local value="$(fail_with_data)"
  local status=$?

  printf 'bad_wrapper sees status=%s\n' "$status"
}

bad_wrapper
unset -f bad_wrapper fail_with_data
```

In many cases `local` succeeds in declaring the variable, turning `status` into `0` instead of `7`. This is a dangerous bug when wrapping library functions.

**The right way: separate declaration and assignment into two statements**:

```bash
fail_with_data() {
  printf 'partial\n'
  return 7
}

good_wrapper() {
  local value
  local status

  value="$(fail_with_data)"
  status=$?

  printf 'Data=<%s>\n' "$value"
  printf 'Status=%s\n' "$status"

  return "$status"
}

good_wrapper
wrapper_status=$?
printf 'Wrapper returned %s\n' "$wrapper_status"

unset -f good_wrapper fail_with_data
```

Keep the same rule in mind for `export`, `readonly`, and other declaration/assignment builtins: **never assume a declaration's exit status equals the command substitution's status**.

## 11. Bash: Prefer `if result="$(func)"; then ... else ... fi`

A clear way to structure control flow:

```bash
lookup_key() {
  case ${1-} in
    alpha) printf 'A-001\n'; return 0 ;;
    beta)  printf 'B-002\n'; return 0 ;;
    *)    printf 'Key not found\n' >&2; return 4 ;;
  esac
}

if value="$(lookup_key alpha)"; then
  printf 'Found=<%s>\n' "$value"
else
  code=$?
  printf 'Lookup failed: code=%s\n' "$code" >&2
fi

if value="$(lookup_key missing)"; then
  printf 'Should not run for missing key\n'
else
  code=$?
  printf 'Missing: code=%s\n' "$code" >&2
fi

unset -f lookup_key
```

`if` inspects the **exit status** of the substitution assignment, not whether the output string is empty. In the `else` branch, capture the error code **immediately**.

**Avoid** `if ! value="$(lookup_key x)"; then code=$?; ...` when the original error code is needed, because `!` inverts the status; `$?` would hold the inverted code. Use `if value="$(...)"; then ... else code=$?; fi`.

## 12. Bash: Command Substitution Drops Trailing LFs and NUL Bytes

This is a **data pitfall**, independent of status:

```bash
get_lines() {
  printf 'alpha\n\n'
}

captured="$(get_lines)"
printf 'Captured bytes: '
printf '%s' "$captured" | od -An -tx1
unset -f get_lines
```

Bash command substitution strips **consecutive trailing LF newline characters** from captured stdout. The result typically contains only the bytes for `alpha`, without the two LFs. If byte-for-byte preservation is required, do **not** choose `$(func)` as the transport channel.

Bash variables also **cannot store NUL bytes** as characters in a string; Bash may warn or strip NUL bytes encountered during command substitution. Unix pipes and file descriptors, on the other hand, transfer NUL bytes normally.

Observable example:

```bash
printf 'A\0B\n' | od -An -tx1
```

The hex output is normally `41 00 42 0a`. That is a byte stream; do not run `captured="$(printf 'A\0B\n')"` expecting the variable to keep all four bytes intact.

**When output is binary, many megabytes, or records with complex LFs**, use pipes, files, or byte-oriented APIs instead of stuffing data into Bash variables.

## 13. Bash: Multi-Line Output Is a Stream, Not Automatically an Array List

```bash
get_names() {
  printf 'Lan Minh\n'
  printf 'An\n'
  printf '\n'
  return 0
}

get_names
status=$?
printf 'Status=%s\n' "$status"
unset -f get_names
```

The function emits only a **text byte stream**; Bash does not know whether a record may contain spaces, newlines, or must be parsed as CSV. Capturing output into a variable and looping `for name in $captured` can split data on whitespace and expand globs, breaking boundaries.

If the protocol truly defines **one record per line**, read with `IFS= read -r` and decide explicitly how to handle a final line without LF. For arbitrary POSIX filenames that may contain LF, use NUL delimiters or `argv` APIs instead of newline-delimited text.

Bash example consuming lines from **known simulated input**:

```bash
printf 'alpha\nbeta gamma\n' |
while IFS= read -r line; do
  printf 'Item=<%s>\n' "$line"
done
```

Note that a `while` loop inside a pipeline normally runs in a Bash subshell, so variables assigned inside may not persist outside; do not use it to demonstrate preserving caller state.

## 14. Bash: Pipeline Status Differs from Individual Function Statuses

Example:

```bash
producer() {
  printf 'data\n'
  return 7
}

producer | cat
pipeline_status=$?
printf 'Default pipeline status=%s\n' "$pipeline_status"

unset -f producer
```

By default in Bash, a pipeline's status is normally the **status of its last command** (`cat`), so it can be `0` even though `producer` returned `7`. The `data` still passes through the pipe.

Bash provides `PIPESTATUS` to inspect each component, though it must be captured **immediately after the pipeline**:

```bash
producer() { printf 'data\n'; return 7; }

producer | cat
parts=("${PIPESTATUS[@]}")
printf 'producer=%s; cat=%s\n' "${parts[0]}" "${parts[1]}"

unset -f producer
```

`pipefail` makes the overall pipeline status reflect a failure code rather than only the final command:

```bash
(
  set -o pipefail
  producer() { printf 'data\n'; return 7; }
  producer | cat
  code=$?
  printf 'Pipeline with pipefail=%s\n' "$code"
)
```

Wrapping in a subshell avoids mutating options in the parent shell. `pipefail` is a Bash feature (also in some other shells); **do not assume it is portable across every POSIX `sh`**.

## 15. Bash: Do Not Substitute `set -e` for Intentional Error Handling

Bash `set -e` (*errexit*) has many context-dependent exceptions: `if` conditions, `&&`/`||` lists, pipelines, `!` negation, and certain function call contexts.

Do not assume:

```bash
# Not an "every error is caught" mechanism in all contexts:
# set -e
```

Write branches explicitly:

```bash
validate() {
  [[ -n ${1-} ]] || return 2
  return 0
}

if validate 'abc'; then
  printf 'OK\n'
else
  code=$?
  printf 'Validation failed: %s\n' "$code" >&2
fi

unset -f validate
```

If a function invokes multiple mandatory operations, check **each step** and return a documented final status rather than expecting a trailing stdout message to imply "all checks passed."

## 16. Bash: Structuring an API So Stdout Contains Only Machine-Readable Data

A testable design:

```bash
get_user_record() {
  local id=${1-}

  if [[ $id != user-001 ]]; then
    printf 'Valid id not found\n' >&2
    return 4
  fi

  # Simple predetermined protocol data.
  printf 'id,name\n'
  printf 'user-001,Lan\n'
  return 0
}

if csv="$(get_user_record user-001)"; then
  printf 'Received data:\n%s\n' "$csv"
else
  code=$?
  printf 'Error fetching record: %s\n' "$code" >&2
fi

unset -f get_user_record
```

This example generates static CSV with no embedded commas, quotes, or LFs inside fields. If data comes from users or external sources, **use a real CSV/JSON serializer**; never build arbitrary CSV by joining commas. On error branches, never emit stack traces or banners onto data stdout.

A contract can be documented clearly:

| Case | stdout | stderr | Status |
|---|---|---|---|
| Record found | Valid CSV | May be empty | `0` |
| Record not found | Empty | Informative message may be printed | `4` |
| Invalid input | Empty | Error explanation | `2` |
| System error | May be empty or partial, per spec | Diagnostics | Nonzero |

The caller must still validate the schema before publishing the artifact. Status `0` only confirms the function finished according to its implemented logic, not that the data satisfies downstream business rules.

## 17. Bash: Use a Target Parameter Instead of Stdout When Exact Data Must Be Preserved

Sometimes a result must preserve trailing LFs or avoid spawning command substitution. In Bash, the `printf -v` builtin can assign into a **trusted variable name** without writing to stdout:

```bash
set_label() {
  local destination=$1
  local name=$2

  # Destination variable name must be controlled by the program.
  printf -v "$destination" '%s' "label:$name"
}

result=''
set_label result 'Lan Minh'

printf 'result=<%s>\n' "$result"
unset -f set_label
```

This pattern requires understanding Bash's **dynamic scoping**: if the destination variable sits in the caller's scope, assigning by name can target that variable. Never accept destination variable names from untrusted data, do not let the destination name collide with `local` variables inside the function, and follow strict naming conventions.

Bash 4.3+ also offers `local -n` (*nameref*) for output parameters, though it is not POSIX `sh`, has version constraints, and carries similar risks if variable names are uncontrolled.

**Choose the appropriate approach:**

- Short text where stripping trailing LFs is harmless: `value="$(func)"` and capture status.
- Data requiring intact LFs/NULs/bytes: use pipes, files, or byte APIs.
- Typed multi-field data: choose a schema-backed format or PowerShell object pipeline.
- Output parameter via variable name: only when caller/callee are controlled and scoping is tested.

## 18. Bash: `source` on a Library Does Not Create a Child Process

Bash functions can reside in a library file:

```bash
# Illustrative contents of lib-example.sh:
get_version() {
  printf '1.0.0\n'
  return 0
}
```

When Bash executes `source ./lib-example.sh` (or `. ./lib-example.sh`), the file runs **in the current shell**. Functions become available; top-level statements in the library can also alter variables, shell options, working directory, and the caller's stdout.

A well-designed library should:

1. Not print banners to stdout when sourced.
2. Not `exit` or `cd` unexpectedly.
3. Use `local` inside Bash functions to scope temporary variables.
4. Not enable session-wide `set -e`/`pipefail` unless explicitly contracted.
5. Document what stdout contains and what error statuses exist.
6. Test sourcing failures and how the caller handles them.

```bash
# Avoid these side effects at library top level:
# printf 'Library loaded\n'
# cd /some/directory
# set -e
# exit 0
```

Do not treat lines printed during `source` as the output of a function. `source` executes code inside the caller's session, and stdout remains a shared channel.

### POSIX `sh` Has a Different Feature Set from Bash

POSIX `sh` supports `name() { ...; }`, `return`, `printf`, and `. file`, but does **not** require Bash indexed arrays or `local` under the POSIX standard. If a library uses Bash syntax, invoke Bash explicitly; changing the shebang to `#!/bin/sh` does not make the code portable.

## 19. Bash: `return` in a Function vs. `exit` in a Script

```bash
get_status() {
  return 3
}

get_status
code=$?
printf 'Function status=%s, shell still running\n' "$code"
unset -f get_status
```

`return 3` leaves only the **function**. `exit 3` requests terminating the shell/script according to context, making it unsuitable for libraries sourced into interactive sessions.

If a script serves as a CLI entry point for CI, have the entry point call functions and translate status into the exit code:

```bash
# Sample script content; do not paste directly into an interactive terminal:
# main() {
#   if run_required_steps; then
#     return 0
#   else
#     code=$?
#     printf 'Job failed: %s\n' "$code" >&2
#     return "$code"
#   fi
# }
# main "$@"
# exit $?
```

At the library layer, use `return` to report to the caller. At the process entry-point layer, use `exit` per the CLI contract. **Never use `exit` merely to skip a loop iteration or signal an error on a single record**.

## 20. Bash: Mutually Calling Functions Must Keep Stdout Clean

A data-producing function calling a helper to log:

```bash
log_progress() {
  printf 'INFO: preparing\n' >&2
}

calculate_total() {
  log_progress
  printf '%s\n' 42
  return 0
}

if total="$(calculate_total)"; then
  printf 'Total=<%s>\n' "$total"
else
  code=$?
  printf 'Calculation failed: %s\n' "$code" >&2
fi

unset -f log_progress calculate_total
```

Because `log_progress` writes to stderr, `total` receives only `42`. If the log went to stdout, the caller would capture both `INFO` and `42` in a single string and break parsers even though `calculate_total` returned status `0`.

Across multi-layered libraries, **every layer must respect the same contract**: which functions emit data, which emit diagnostics, and which only return status.

### Logging Does Not Replace Status

```bash
validate_id() {
  if [[ ${1-} != id-001 ]]; then
    printf 'Invalid ID\n' >&2
    return 2
  fi
  return 0
}

if validate_id id-001; then
  printf 'Validation OK\n'
fi
unset -f validate_id
```

Callers must check status; grepping logs for the word `Invalid` is not a reliable error-control protocol.

## 21. Bash: Executable Wrappers Must Preserve Error Codes

```bash
run_check() {
  local code

  # false simulates a failing executable.
  if false; then
    printf 'OK\n'
    return 0
  else
    code=$?
    printf 'External check failed: %s\n' "$code" >&2
    return "$code"
  fi
}

if result="$(run_check)"; then
  printf 'Data=<%s>\n' "$result"
else
  code=$?
  printf 'Wrapper failure=%s\n' "$code" >&2
fi

unset -f run_check
```

A wrapper function must not unconditionally `return 0` after logging an error. If downstream steps need the executable's verbatim output, do not merge stderr into stdout or arbitrarily alter bytes.

If an executable uses multiple nonzero codes for normal conditions such as "no matches found," the wrapper must **classify codes according to the executable's documentation** rather than treating every nonzero exit code as identical failure.

## 22. PowerShell: Functions Emit Objects onto the Success Stream

In PowerShell, a function's result can be a **.NET object**, not merely bytes/text:

```powershell
function Get-SampleRecord {
    [pscustomobject]@{
        Id = 42
        Name = 'Lan'
        Active = $true
    }
}

$record = Get-SampleRecord
Write-Output "Name: $($record.Name)"
Write-Output "Id type: $($record.Id.GetType().Name)"

Remove-Item Function:Get-SampleRecord
```

Because `[pscustomobject]@{...}` stands alone, it is emitted onto the **Success output stream**. A function needs neither `return` nor `Write-Output` to produce output. The caller can read `Name` and `Id` properties directly instead of parsing formatted text tables.

In PowerShell, the Success stream normally passes objects between cmdlets. When invoking native executables or writing text files, runtime serialization, formatting, and encoding come into play. Thus **object output** is not identical to a Unix command's FD 1 stdout.

## 23. PowerShell: `return expression` Is Not Like Bash `return N`

```powershell
function Get-Number {
    return 42
}

$value = Get-Number
Write-Output "Value=$value"
Write-Output "Type=$($value.GetType().Name)"

Remove-Item Function:Get-Number
```

`return 42` exits the function and emits **the value `42` onto the Success stream**. It does not make the process exit code `42`, nor does it directly set `$LASTEXITCODE=42`.

| Statement | Language | Meaning |
|---|---|---|
| `return 42` | Bash | Exits function, returns numeric status `42` |
| `printf '42\n'; return 0` | Bash | Emits data on stdout, status `0` |
| `return 42` | PowerShell | Emits value `42`, exits function |
| `Write-Output 42` | PowerShell | Emits `42` without automatically exiting the function |
| `exit 42` | PowerShell entry point | Ends script/process per context with code `42` |

**Never port a Bash function using `return N` directly to PowerShell `return N` without redesigning the contract.** Determine whether `N` represents data or an error status.

## 24. PowerShell: `return` Does Not Erase Previously Emitted Output

PowerShell emits any unassigned or undiscarded expression values:

```powershell
function Get-Values {
    10
    20
    return 30
}

$result = @(Get-Values)

Write-Output "Count=$($result.Count)"
Write-Output "Values=$($result -join ',')"

Remove-Item Function:Get-Values
```

The caller receives **three items**: `10`, `20`, and `30`. The first two expressions generate Success output even without `Write-Output`. `return 30` does not retract previously emitted data.

### Avoiding Unwanted Output from Internal Commands

```powershell
function Get-SingleValue {
    $temporary = 10 + 20
    $null = $temporary
    return 42
}

$single = Get-SingleValue
Write-Output "Single=$single"

Remove-Item Function:Get-SingleValue
```

In complex functions, cmdlets with unused output must be discarded intentionally using `$null = ...`, `[void](...)`, or `Out-Null`. Be careful **not to discard the actual return data**. Do not assume each function has only a single return value as in Java/C#.

## 25. PowerShell: `Write-Output`, `Write-Host`, and Diagnostic Streams

| Mechanism | PowerShell Stream | Purpose |
|---|---|---|
| `Write-Output value` | Success stream 1 | Emits objects to caller |
| Unassigned expression | Success stream 1 | Emits objects, potentially unintentionally |
| `return value` | Success stream 1 and exits function | Returns a value when leaving the function |
| `Write-Information message` | Information stream 6 | Operational information |
| `Write-Warning message` | Warning stream 3 | Warnings |
| `Write-Verbose message` | Verbose stream 4 | Detailed diagnostics controlled by preference |
| `Write-Error message` | Error stream 2 | Emits an ErrorRecord |
| `Write-Host message` | Host/Information, integration varies by version | User-facing display, never return data |

Example:

```powershell
function Get-ReportCount {
    Write-Information 'Calculating result' -InformationAction Continue
    Write-Output 3
}

$count = Get-ReportCount
Write-Output "Count=$count"

Remove-Item Function:Get-ReportCount
```

`$count` receives the number `3` from the Success stream. In modern PowerShell versions, `Write-Host` writes to the Information stream in a specific way, yet it should never be used to return machine-readable data.

**Warning:** when redirecting/merging streams such as `2>&1` or `*>&1`, the caller may receive ErrorRecord or Information records; do not assume the output remains clean JSON/CSV text.

## 26. PowerShell: `$?` Is a Boolean Status, Not Data Boolean

```powershell
function Test-DemoPredicate {
    return $false
}

$result = Test-DemoPredicate
$executionSucceeded = $?

Write-Output "Predicate result=$result"
Write-Output "Execution succeeded=$executionSucceeded"

Remove-Item Function:Test-DemoPredicate
```

In normal operation:

- `$result` is `False`: the **business result** checked by the function.
- `$executionSucceeded` is `True`: the function executed without errors and emitted valid data.

| Situation | Bash `$?` | PowerShell `$?` |
|---|---|---|
| Command succeeded | Number `0` | Boolean `$true` |
| Native executable returned `7` | Number `7` if captured immediately | Typically Boolean `$false` |
| Need exact native code `7` | Read `$?` immediately | Read `$LASTEXITCODE` immediately |
| Function emits `false` as data | Byte string if printed | Can be a Boolean object; does not make status `False` |

PowerShell's `$?` indicates whether the **last command/pipeline** succeeded, without providing a numeric failure code. `Test-Path` returns `$false` for a nonexistent file while the check itself completes successfully.

## 27. PowerShell: Non-Terminating and Terminating Errors

PowerShell distinguishes:

- **Non-terminating error:** emits an ErrorRecord while normally allowing execution to continue, such as `Write-Error -ErrorAction Continue`.
- **Terminating error:** halts control flow; can be caught with `try/catch`, such as `throw` or `-ErrorAction Stop` on supporting cmdlets.

Observing a non-terminating error:

```powershell
Write-Error 'Sample non-terminating error' -ErrorAction Continue
$afterWriteError = $?

Write-Output "Status after Write-Error=$afterWriteError"
Write-Output 'This line can still run.'
```

Normally `$afterWriteError` is `False`, yet the shell continues. Do not infer from the presence of an ErrorRecord that the process or CI runner will automatically return nonzero.

Using a terminating error when a function must report failure:

```powershell
function Assert-Valid {
    param([bool]$Valid)

    if (-not $Valid) {
        throw 'Invalid input'
    }

    [pscustomobject]@{ Valid = $true }
}

try {
    $record = Assert-Valid -Valid $false
}
catch {
    Write-Output "Caught: $($_.Exception.Message)"
}

Remove-Item Function:Assert-Valid
```

`throw` is caught by `catch`. For cmdlets that emit non-terminating errors the caller wants to catch, use `-ErrorAction Stop` where supported. For native programs, do not assume the executable understands PowerShell's `-ErrorAction Stop` parameter.

## 28. PowerShell: `$LASTEXITCODE` Is a Native Code, Not Set by Every Function

On a machine with the PowerShell 7 executable `pwsh`:

```powershell
& pwsh -NoProfile -NonInteractive -Command 'exit 7'
$nativeSucceeded = $?
$nativeCode = $LASTEXITCODE

Write-Output "Native success=$nativeSucceeded"
Write-Output "Native exit code=$nativeCode"
```

Under normal configuration, `$nativeCode` is `7` and `$nativeSucceeded` is `False`. `$LASTEXITCODE` can **retain a stale value** after a succeeding PowerShell cmdlet or function; it is not the status of every recent command.

```powershell
Write-Output 'Cmdlet after native call completed.'
$cmdletSucceeded = $?
$storedCode = $LASTEXITCODE

Write-Output "Cmdlet=$cmdletSucceeded; retained native code=$storedCode"
```

On Windows with Windows PowerShell 5.1, use `powershell.exe` instead of `pwsh` if PowerShell 7 is not installed. Native stderr handling and native error-action preferences vary by version; test on your deployment environment.

**Never inspect `$LASTEXITCODE` as the error status of a cmdlet**; it may still hold an old `7` even though the cmdlet just succeeded.

## 29. PowerShell: `return 7` Differs from `exit 7`

```powershell
function Get-CodeAsData {
    return 7
}

$data = Get-CodeAsData
Write-Output "Data=$data"

Remove-Item Function:Get-CodeAsData
```

This function outputs the value `7`. It **does not** cause the PowerShell process to return exit code `7`.

Only when writing an **entry point** for CI should you consider `exit n`:

```powershell
# Sample contents of job.ps1; do not paste directly into a terminal:
# param([string]$InputPath)
# if ([string]::IsNullOrWhiteSpace($InputPath)) {
#     [Console]::Error.WriteLine('Missing InputPath')
#     exit 2
# }
# exit 0
```

`exit n` terminates the script/process per context and reports the code to the caller. Do not use `exit` inside a reusable library function or module merely to signal a business condition. Keep three layers distinct:

1. **Library function:** emits valid data or throws an error.
2. **Workflow caller:** catches errors, retries, or processes records.
3. **Entry point:** translates the final outcome into a CI exit code.

## 30. PowerShell: Arrays Can Be Enumerated Through the Pipeline

```powershell
function Get-Letters {
    return @('A', 'B', 'C')
}

$result = @(Get-Letters)
Write-Output "Count=$($result.Count)"
Write-Output "Values=$($result -join ',')"

Remove-Item Function:Get-Letters
```

Normally the caller receives three items: `A`, `B`, `C`. When emitting an array onto the pipeline, PowerShell can **unroll each element** rather than keeping the array as a single item.

If you need to send **the whole array** as one object, investigate the unary comma or `Write-Output -NoEnumerate` and verify the actual consumer. For structured records, `[pscustomobject]` usually expresses intent better than positional array indices.

### Empty Output vs. a Single `$null` Value

A function emitting no output differs semantically from a function emitting a single `$null`, though pipeline enumeration, assignment, and consumers can blur them if the contract is unclear. When an API must distinguish "zero records" from "an empty record," use an explicit schema or result type and test `@()`, `$null`, and single-empty-element arrays.

## 31. PowerShell: Importing a Module Can Pollute Caller Output

A PowerShell library may be a dot-sourced `.ps1` file or a `.psm1` module loaded with `Import-Module`. When code running at import time evaluates expressions that produce output, the caller may see unwanted objects.

A good module should:

1. Export public functions intentionally, such as via `Export-ModuleMember`.
2. Keep import-time side effects minimal.
3. Never print a "Loaded" banner via `Write-Output` as primary data.
4. Never call `exit` or change session-wide error preferences on import.
5. Suppress extraneous output from setup cmdlets.
6. Document which functions return objects and which may `throw` or emit ErrorRecords.

Completely in-memory example:

```powershell
function Get-ConfiguredName {
    param([string]$Name = 'demo')
    [pscustomobject]@{
        Name = $Name
        Ready = $true
    }
}

Get-ConfiguredName -Name 'alpha' |
    Select-Object Name, Ready

Remove-Item Function:Get-ConfiguredName
```

When porting a Bash library to a PowerShell module, do not treat `return N` in the two languages as having the same meaning.

## 32. PowerShell: Native Wrappers Must Keep Numeric Codes and Data Separate

A PowerShell wrapper around a trusted executable might follow this outline:

```powershell
# Illustrative outline; executable/arguments managed by the application.
# function Invoke-TrustedTool {
#     param(
#         [string]$Executable,
#         [string[]]$Arguments
#     )
#
#     & $Executable @Arguments
#     $code = $LASTEXITCODE
#
#     if ($code -ne 0) {
#         throw "Native tool failed with exit code $code"
#     }
# }
```

`& $Executable @Arguments` invokes the executable via `argv`, avoiding string concatenation and `Invoke-Expression`. Capture `$LASTEXITCODE` immediately when the process finishes. If the workflow must classify codes or return the **exact native code** to CI, retain `$code`; `throw` can leave the runner with a different code than the native program returned.

If the executable writes to stdout and then exits nonzero, the wrapper must not treat that output as a complete record. Use staging, validation, or return a schema object containing `Success`, `Code`, and `Data`.

Modern PowerShell 7 includes `$PSNativeCommandUseErrorActionPreference`: when supported/enabled, nonzero native exits can be turned into errors per preference. That **does not replace capturing numeric codes** for APIs targeting multiple versions. For cmdlets, use `-ErrorAction Stop` and `try/catch` appropriately instead of `$LASTEXITCODE`.

## 33. Mental Translation Table: Bash ↔ PowerShell

| Goal | Bash | PowerShell |
|---|---|---|
| Function emits data string | `printf '%s\n' "$value"` | `Write-Output $value` or object expression |
| Function signals success | `return 0` | Completes without error; optional `return` to exit |
| Function signals caller-handled error | `return N` then check `$?` | `throw` or ErrorRecord per policy |
| Function emits `7` as data | `printf '7\n'; return 0` | `return 7` or `Write-Output 7` |
| Capture data | `value="$(func)"` (text, strips trailing LFs) | `$value = Function-Name` (object output) |
| Status right after function | `code=$?` (number) | `$?` (Boolean) or error handling |
| Native exit code | `code=$?` | `code=$LASTEXITCODE` |
| Log separate from data | `printf ... >&2` | `Write-Verbose`/`Write-Warning`/`Write-Information` |
| Script returns code to CI | `exit N` at entry point | `exit N` at entry point |
| Library loaded into session | `source file.sh` | Dot-source or `Import-Module` |

**Same word "return," different contracts.** When porting a Bash function to PowerShell, determine whether `N` is data, status, or a control-flow-terminating failure; never equate constructs simply because they look alike.

## 34. Designing the Function Contract Before Writing Code

Before publishing a function in a library, document:

| Question | Contract Example |
|---|---|
| What input does the function take? | One ID string, required non-empty |
| What does success output? | One `UserRecord` object (PowerShell) or valid CSV/JSON (Bash) |
| Are zero records possible? | Zero records is a successful result, not an error |
| What errors can occur? | Invalid input, record not found, I/O error |
| Where do diagnostics go? | Stderr / PowerShell Error or Information stream |
| How is success determined? | Bash status `0`; PowerShell function does not throw and data is valid |
| Are there side effects? | Reads permitted files; does not change `PATH`/cwd/config |
| How does the caller catch errors? | Bash `if func ...; then`; PowerShell `try/catch` |
| Is partial output allowed? | On failure, partial records are not published |
| Supported environments? | Bash 4+, or PowerShell 5.1/7+; documented encoding |

If the API must distinguish "not found" from "I/O error," specify the two cases separately. In Bash, you might use code `4` for not found and `5` for I/O error, or status `0/1` alongside another protocol error code. In PowerShell, you can return a result object with `Found`/`Value` for normal lookups and `throw` when I/O genuinely fails.

**There is no single universally right design**; what matters is that callers never have to guess meaning from the presence or absence of a stdout line or an arbitrary stderr message.

## 35. Practice A: Bash Returning Data and Status Simultaneously

Runs standalone in Bash; creates no files:

```bash
get_item() {
  case ${1-} in
    10)
      printf 'item-10\n'
      return 0
      ;;
    20)
      printf 'partial-item-20\n'
      printf 'Record incomplete\n' >&2
      return 7
      ;;
    *)
      printf 'Item not found\n' >&2
      return 4
      ;;
  esac
}

for id in 10 20 30; do
  if value="$(get_item "$id")"; then
    printf 'id=%s success=<%s>\n' "$id" "$value"
  else
    code=$?
    printf 'id=%s failed code=%s partial=<%s>\n' \
      "$id" "$code" "$value" >&2
  fi
done

unset -f get_item
```

**Expected observations:**

- `id=10` succeeds with data `item-10`.
- `id=20` produces stdout `partial-item-20` yet status `7`; the caller does not treat the data as a success.
- `id=30` produces no stdout data and status `4` (not found).

Try swapping the order of `code=$?` and `printf` in the `else` branch and explain why the captured code changed. Then try `if [[ -n $value ]]` and explain why string-length checks cannot replace status checking.

## 36. Practice B: Bash Testing the `local` Status Trap

Deterministic example using no filesystem resources:

```bash
work_that_fails() {
  printf 'partial\n'
  return 9
}

bad() {
  local value="$(work_that_fails)"
  code=$?
  printf 'Bad status=%s, value=<%s>\n' "$code" "$value"
}

good() {
  local value
  local code

  value="$(work_that_fails)"
  code=$?
  printf 'Good status=%s, value=<%s>\n' "$code" "$value"
  return "$code"
}

bad
bad_wrapper_status=$?

good
good_wrapper_status=$?

printf 'Bad wrapper=%s; good wrapper=%s\n' \
  "$bad_wrapper_status" "$good_wrapper_status"

unset -f work_that_fails bad good
```

**Expected:** `bad` typically reports status `0` because `local` succeeded; `good` sees status `9` from `work_that_fails`. Furthermore, `bad` ends by executing a succeeding `printf`, so the `bad` wrapper returns `0` without an explicit `return`.

**Self-fix:** declare `local code` upfront, capture `code=$?` in the right spot, and prevent `printf` from overwriting business status. Remember: `local value="$(...)"` is a separate issue from the trailing `return` at the end of a function.

## 37. Practice C: Bash Preserving Pipeline Status and Separating Logs from Data

```bash
producer() {
  printf 'first\n'
  printf 'second\n'
  printf 'WARN: producer incomplete\n' >&2
  return 7
}

printf '%s\n' '--- Per-command pipeline statuses ---'
producer | cat
parts=("${PIPESTATUS[@]}")
printf 'producer=%s; cat=%s\n' "${parts[0]}" "${parts[1]}"

printf '%s\n' '--- Combined status with pipefail ---'
(
  set -o pipefail
  producer | cat
  code=$?
  printf 'pipeline=%s\n' "$code"
)

unset -f producer
```

Expected output shows two data lines `first` and `second`, one `WARN` line on stderr, and default codes `producer=7`, `cat=0`. With `pipefail`, the pipeline returns nonzero.

**Question:** if the consumer only checks whether stdout has two lines, will it detect the incomplete output? Why does `cat` succeeding fail to prove the producer succeeded?

## 38. Practice D: PowerShell `return`, Implicit Output, and Booleans

Runs on Windows PowerShell 5.1 and PowerShell 7+, no files needed:

```powershell
function Get-Three {
    'one'
    Write-Output 'two'
    return 'three'
}

$values = @(Get-Three)
Write-Output "Count=$($values.Count)"
Write-Output "Values=$($values -join ',')"

function Test-Something {
    return $false
}

$businessResult = Test-Something
$commandStatus = $?

Write-Output "Business value=$businessResult"
Write-Output "Command status=$commandStatus"

Remove-Item Function:Get-Three
Remove-Item Function:Test-Something
```

**Expected:**

- `Get-Three` emits **three** strings despite having only one `return` statement.
- `Test-Something` emits `False` **as data**.
- `$commandStatus` still typically remains `True` because the function call succeeded.

**Self-fix:** if `Get-Three` is supposed to return only a single string, remove or suppress internal non-data outputs. If three structured elements are intended, document the contract as returning a three-string collection rather than "a single return value."

## 39. Practice E: PowerShell Distinguishing ErrorRecord from Terminating Errors

```powershell
function Get-CheckedNumber {
    param([int]$Number)

    if ($Number -lt 0) {
        throw 'Number must not be negative.'
    }

    return ($Number * 2)
}

try {
    $valid = Get-CheckedNumber -Number 5
    Write-Output "Valid=$valid"

    $invalid = Get-CheckedNumber -Number (-1)
    Write-Output 'Not executed because throw ran.'
}
catch {
    Write-Output "Caught: $($_.Exception.Message)"
}

Remove-Item Function:Get-CheckedNumber
```

**Expected:** value `10` is returned for `5`. The second call throws a terminating error handled by `catch`; `return` is not used to pass an "error code 2" in PowerShell.

Try replacing `throw` with `Write-Error '...' -ErrorAction Continue; return` and observe the difference in control flow. For APIs that must report failure, do not alter the contract merely to avoid `try/catch`.

## 40. Practice F: One Native Process, Two Status Models

Bash example, in an environment with Bash:

```bash
bash -c 'printf "data\n"; exit 7'
code=$?
printf 'Bash observes code=%s\n' "$code"
```

PowerShell example, on a machine with `pwsh`:

```powershell
& pwsh -NoProfile -NonInteractive -Command 'Write-Output "data"; exit 7'
$success = $?
$code = $LASTEXITCODE

Write-Output "PowerShell success=$success; native code=$code"
```

In both environments, the child process prints `data` and then exits with code `7`. The Bash caller uses `$?` to retrieve `7`; the PowerShell caller uses `$LASTEXITCODE` to retrieve `7` and `$?` to observe the Boolean failure. **Never use the presence of a data line to conclude the child process succeeded.**

Do not run `exit 7` directly in your parent shell during practice unless you intend to close the session; here it runs inside a child process invoked with `-c` or `-Command`.

## 41. Troubleshooting Table for Functions Returning Data and Status

| Symptom | Common Cause | Resolution |
|---|---|---|
| Bash function prints `42` yet caller reports failure | Stdout data differs from `return N` status | Capture `$?` right after the call |
| Bash function prints error yet status is `0` | Trailing log/`printf` command succeeded | Use explicit `return N` |
| `local x="$(func)"` reports `0` though `func` failed | `local` builtin masked substitution status | Separate declaration and assignment |
| Variable from `$(func)` loses trailing LF | Command substitution strips trailing LF | Use pipes/files if bytes must be preserved |
| Binary through Bash variable loses NUL | Bash variables cannot hold NUL | Use byte streams, not `$(...)` |
| Bash pipeline succeeds despite producer error | Default status follows last command | Capture `PIPESTATUS` / use `pipefail` |
| JSON/CSV output contains `INFO` lines | Internal logs written to stdout | Log to stderr or a dedicated stream |
| Caller parses errors as data records | Merged `2>&1` into data output | Keep diagnostics separate |
| Sourced Bash library prints banner | Top-level side effect | Print no stdout on library load |
| PowerShell function returns unexpected extra records | Implicit output, `Write-Output`, and `return` all emit | Suppress auxiliary output |
| PowerShell `return 7` does not fail CI | `return` emits data, not process exit code | Entry point uses `exit n` |
| PowerShell `$false` treated as execution error | Confusing data Boolean with `$?` | Check business result separately |
| `try/catch` ignores `Write-Error` | Non-terminating error | Use `-ErrorAction Stop` where appropriate |
| `$LASTEXITCODE` stays `7` after succeeding cmdlet | Native code variable retains stale state | Capture immediately after native call |
| PowerShell API loses whole array | Array enumerated across pipeline | Try `-NoEnumerate` / unary comma |
| Partial output file yet job shows green | Checked only file existence, ignored status | Publish only after status and validation |
| Bash function fails under POSIX `sh` | Used non-portable `[[ ]]`, arrays, or `local` | Specify Bash explicitly or write POSIX-compatible code |
| Function calling `exit` closes terminal | Library layer used entry-point mechanism | Use `return` / `throw` appropriately |

When debugging, ask in order: **what was emitted to Success/stdout → what was written to stderr/Error → what was the actual status → when did the caller capture status → did any wrapper or pipeline mask an error?**

## 42. Design Checklist for Automation Functions and Libraries

1. **Document output and status contracts separately.** A Boolean output value is not execution status.
2. **Bash `return N` is strictly for status.** To return data, use stdout or an intentional output-parameter API.
3. **PowerShell `return expression` emits data.** To report mandatory failure, use `throw` / error contracts.
4. **Separate diagnostics from machine-readable data.** Stdout/Success streams must not mix banners or unformatted logs.
5. **Capture status immediately:** Bash `$?` or `PIPESTATUS`; PowerShell `$?` and `$LASTEXITCODE` matched to command type.
6. **Never use `local result="$(func)"` to capture substitution status.** Separate declaration and assignment.
7. **Do not pass binary data through Bash variables.** Command substitution strips trailing LFs and cannot store NULs.
8. **Do not assume a pipeline reports producer failures** when the final consumer succeeds.
9. **Define partial output behavior.** If a producer fails midway, is the caller allowed to use data produced so far?
10. **Handle nonzero statuses according to API docs.** Code `1` from a search tool may mean "no matches," not an infrastructure failure.
11. **Keep side effects minimal when sourcing/importing libraries.** Never `exit` or unexpectedly alter cwd or shell options.
12. **PowerShell functions should emit only needed objects.** Suppress unrelated output and avoid `Format-Table` before property access.
13. **Do not misuse `Write-Host` to return data.** Choose Success, Information, Error, or Warning streams intentionally.
14. **Never concatenate untrusted data into shell code.** Pass explicit `argv`, quote Bash variables, and avoid `eval`/`Invoke-Expression`.
15. **The CI entry point determines the final exit code.** Libraries return data/errors; runners inspect the process exit code.
16. **Test on target shells and versions.** Bash differs from POSIX `sh`; Windows PowerShell 5.1 differs from PowerShell 7+ on some native and output behaviors.

## 43. Self-Check Questions and Guided Answers

1. Does Bash `return 7` print `7` to stdout?
2. When a Bash function has no `return`, where does its status usually come from?
3. Why can a function printing `printf 'ERROR'` and returning `0` mislead the caller?
4. Is a function with empty stdout and status `0` necessarily a failure?
5. Has a function with non-empty stdout and status `9` succeeded?
6. Why is `printf` preferred over `echo` for data that must be parsed accurately?
7. When using `value="$(func)"`, when must status be captured?
8. Why can `local value="$(func)"` mask `func`'s true status?
9. How does `"${array[@]}"` differ from multi-line text on stdout?
10. What does command substitution do to trailing LFs on output?
11. Can a Bash variable store NUL bytes?
12. Why can `producer | cat` report status `0` even if `producer` returned `7`?
13. How do `PIPESTATUS` and `pipefail` differ in providing status?
14. Should `set -e` replace all error checks in Bash functions?
15. Why shouldn't a sourced library print a banner to stdout?
16. How do `return` and `exit` differ in scope in Bash?
17. Does PowerShell `return 7` emit data or set a native exit code?
18. Why can a PowerShell function emit three values even with only one `return`?
19. Do `Write-Output` and `Write-Host` serve the same data role?
20. How does PowerShell `$?` differ in type from Bash `$?`?
21. Does returning `$false` from a PowerShell function automatically make `$?` False?
22. What does `$LASTEXITCODE` store, and does it reset automatically when a cmdlet runs?
23. Why doesn't `try/catch` automatically handle a default `Write-Error`?
24. To make PowerShell callers catch mandatory errors from a library function, what should you use?
25. Why shouldn't `Format-Table` sit in the middle of a data pipeline?
26. Why can a PowerShell array become multiple output objects?
27. When should you consider a Bash output parameter instead of command substitution?
28. Why can JSON stdout accompanied by an `INFO` line break parsers?
29. How does a CI entry point obtain a function's status to return a process exit code?
30. Describe a test that verifies output, status, and diagnostics of the same function.

**Answer guide:** (1) no; (2) status of the last command; (3) logging does not change status; (4) no; (5) no, status must be checked; (6) `printf` has explicit formatting; (7) immediately after the call/assignment; (8) `local`'s status masks the substitution; (9) arrays preserve element boundaries while text needs parsing; (10) strips trailing LFs; (11) no; (12) pipeline status normally follows the last command; (13) per-command array vs. overall status policy; (14) no; (15) avoids polluting caller data; (16) function vs. shell/process; (17) emits data; (18) implicit output and `Write-Output` both emit objects; (19) no; (20) Bash integer vs. PowerShell Boolean; (21) no; (22) native code, can retain stale values; (23) non-terminating error; (24) `throw` or escalate with `-ErrorAction Stop`; (25) creates formatting records; (26) pipeline enumerates arrays; (27) when strict scope/byte precision is needed without text capture; (28) output is no longer pure JSON; (29) entry point checks and then calls `exit n`; (30) measure data, status, and stderr/Error independently for both success and error cases.

**Key takeaway:** **returned data and execution status are two different things**. In Bash, functions emit data via stdout and use `return N` to report status; callers retrieve data via pipes/`$(...)` when appropriate and read `$?` immediately. In PowerShell, `return expression` emits objects onto the Success stream, `$?` is a Boolean status, and `$LASTEXITCODE` is the native exit code. A good library makes all three contracts—**data, diagnostics, and status**—explicit while letting the entry point / CI determine the final outcome.
