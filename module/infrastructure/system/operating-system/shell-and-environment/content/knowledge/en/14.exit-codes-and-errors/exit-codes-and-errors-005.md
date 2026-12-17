# Conditions to Continue, Stop, or Take a Recovery Branch

> **Chapter:** Exit Codes and Errors  
> **Focus:** A reliable script does not merely "run commands in order"; it must know **which command succeeded, which failed, which errors are recoverable, which require stopping**, and the final result must be reflected in the **exit code**. This lesson builds control-flow thinking and patterns for POSIX sh/Bash and PowerShell in the context of CLI automation, file handling, environment configuration, processes, and CI.

## 1. Learning Objectives

After this lesson, you can:

1. Explain exit code `0`, non-zero codes, the `$?` variable in POSIX sh/Bash, and how they differ from messages printed to stdout/stderr.
2. Design the three decisions—**continue**, **stop with error**, and **take a recovery branch**—based on verifiable statuses.
3. Properly use `if command; then ... else ... fi`, `&&`, `||`, `case`, and `exit N`; recognize the logical pitfall of `cmd && next || recover`.
4. Read the exit code immediately after the command to check; avoid losing status when another command overwrites `$?` or via the negation operator `!`.
5. Understand the limitations of `set -e`, `set -u`, `pipefail`, and pipeline statuses; do not treat them as an error-handling strategy replacing explicit branches.
6. Distinguish input errors, environment errors, transient errors, and partial failures; choose appropriately among **fail fast**, **bounded retry**, **fallback**, **cleanup**, and **compensation**.
7. Write PowerShell with `try/catch/finally`, `throw`, `-ErrorAction Stop`, `$?`, and `$LASTEXITCODE`; recognize that cmdlet errors differ from native exit codes.
8. Practice two safe, predictable-output labs that verify exit codes in Bash/POSIX or PowerShell.

**Prerequisites:** Familiarity with shells, variables, quoting, parameters/arguments, stdin/stdout/stderr, pipelines, and launching scripts. Examples use only simulated commands or sample data; they require no admin privileges and make no changes to real systems.

## 2. Exit Code Is a Control Signal, Not an On-Screen Message

In POSIX sh/Bash, a command finishes with an **exit status**; normally:

- `0`: success per that command's convention.
- **Non-zero**: an unsuccessful status, non-match, error, or special condition per the **program's own convention**.
- On Unix/POSIX, status codes are represented by the shell within a finite range; choose small positive documented codes for scripts, and do not infer a single universal meaning for all non-zero codes.

Example:

~~~sh
(
    true
    printf 'true status=%s\n' "$?"
    false
    printf 'false status=%s\n' "$?"
)
~~~

Output:

~~~text
true status=0
false status=1
~~~

`true` and `false` are status-simulating utilities/builtins requiring no real files. They are well suited for practicing error branches.

### 2.1. Three Separate Information Channels

~~~text
                     Program / command
                            |
          +-----------------+-----------------+
          |                 |                 |
          v                 v                 v
      stdout (fd 1)     stderr (fd 2)     exit status
      normal data      diagnostics/err    0, 1, 2, ...
          |                 |                 |
          v                 v                 v
      pipe / file       terminal/log      if/&&/||/CI
~~~

**Do not equate** "no error lines on screen" with exit status `0`. A program can:

- Print an error message to stderr and return a non-zero code.
- Return a non-zero code **yet print nothing**, such as an unmatched condition.
- Print a warning to stderr yet still return `0`.
- Print text that looks like an error to stdout yet return `0`.

In automation, **each tool's exit code contract** determines the execution branch, rather than merely grepping output for the word "error."

### 2.2. Is "Not Found" Necessarily a Failure?

For example, `grep` typically distinguishes:

| `grep` Exit Status | Practical Meaning |
|---|---|
| `0` | At least one matching line found. |
| `1` | No matching lines found; can be a **normal** result depending on the problem. |
| Greater than `1` | Processing error in common implementations; check docs for the tool in use. |

If you are checking whether a `ready` field exists, `grep` returning `1` may simply mean "not ready yet," leading to a wait/diagnostic branch. If a step strictly requires finding the marker, that same status can require stopping the **entire script**.

**Conclusion:** "Non-zero" does not automatically mean "system broken"; deciding to continue or stop must be tied to the **semantics of the operation**.

## 3. Decision Matrix Before Writing Branches

Before coding, classify outcomes:

| Situation | Example | Appropriate Branch | Reason |
|---|---|---|---|
| Success | Input file matches schema; command completes | **Continue** | Preconditions for the next step are met. |
| Non-matching condition that is normal | No records match filter | **Continue on an alternate branch** | This is a valid outcome. |
| Missing required input | Needed path or configuration is absent | **Stop early (fail fast)** | Retrying will not conjure the data. |
| Syntax or configuration error | Invalid parameter value | **Stop and report clearly** | The request or config must be fixed. |
| Transient error | Resource briefly busy, momentary network hiccup | **Bounded retry** | Likely to succeed on a later attempt. |
| Error with a defined fallback | Optional config file not found | **Use controlled defaults** | Allowed to continue by contract. |
| Partial write followed by failure | Temp file created, validation step fails | **Cleanup/compensate then stop** | Do not let incomplete results appear finished. |
| Unknown error cause | Unexpected status | **Stop and preserve evidence** | Guessing can corrupt data further. |

General control diagram:

~~~text
               Execute step A
                      |
                      v
                Check status
                      |
          +-----------+-----------+
          |           |           |
        Success    Expected    Unexpected
          |       condition       error
          v           |             |
       Step B     Choose branch   Is retry safe?
                      |             |
                      v       +-----+-----+
                   Fallback   |           |
                          Bounded?       No
                              |           |
                              v           v
                            Retry      Clean up,
                                       report error,
                                       exit nonzero
~~~

**Two core questions:** "If we ignore this error, will subsequent data/state still be valid?" and "Could retrying cause duplicate side effects?". If you lack answers to those, prefer **not continuing automatically**.

## 4. POSIX sh/Bash: Branching on Command Status with `if`

### 4.1. Check the Outcome Directly Instead of Inspecting stdout

~~~sh
(
    if true; then
        printf '%s\n' 'step A: continue'
    else
        printf '%s\n' 'step A: failed'
    fi

    if false; then
        printf '%s\n' 'step B: continue'
    else
        printf '%s\n' 'step B: choose recovery'
    fi
)
~~~

Output:

~~~text
step A: continue
step B: choose recovery
~~~

`if` checks the **exit status of the condition command/command group**; it does not require that command to print the strings `true` or `false`.

### 4.2. File Conditions Are Simply Status Checks

~~~sh
(
    config='./optional-config.txt'

    if [ -f "$config" ]; then
        printf '%s\n' 'Use existing config'
    else
        printf '%s\n' 'Use documented defaults'
    fi
)
~~~

`[ -f "$config" ]` succeeds when it is a regular file (per `test`'s check) and fails when the condition does not hold. Checking **does not open the file** or modify configuration.

**TOCTOU warning:** The file can change between the `-f` check and the subsequent command opening it. For critical data, the actual read/write operation must still handle errors rather than treating an existence check as a guarantee.

### 4.3. Validate Argument Count Before Accessing Parameters

~~~sh
if [ "$#" -ne 1 ]; then
    printf 'Usage: %s INPUT\n' "$0" >&2
    exit 2
fi

input=$1
~~~

The pattern above is intended for **scripts**; do not paste it directly into an interactive terminal since `exit` can close the shell. Checking for missing/invalid parameters before doing work surfaces configuration errors early.

### 4.4. Writing a Bounded Recovery Branch

~~~sh
(
    available=no

    if [ "$available" = yes ]; then
        printf '%s\n' 'Use primary source'
    else
        printf '%s\n' 'Primary source unavailable'
        printf '%s\n' 'Use approved sample fallback'
    fi
)
~~~

In real applications, a fallback is valid only if **business requirements allow it**. For example, using documented default config is acceptable; automatically falling back to stale data to compute financial reports when the primary source fails can be wrong behavior.

## 5. `$?`: Capture Status in Time Without Losing Errors

`$?` reflects the exit status of the **most recent command/pipeline** in the corresponding context. A new command can immediately overwrite that value.

### 5.1. Correct Pattern

~~~sh
(
    false
    rc=$?
    printf 'recorded status=%s\n' "$rc"
)
~~~

Output:

~~~text
recorded status=1
~~~

### 5.2. Incorrect Pattern

~~~sh
(
    false
    printf '%s\n' 'This line ran'
    printf 'wrong status=%s\n' "$?"
)
~~~

The final `$?` reflects the **preceding `printf` command**, usually `0`, rather than `false`'s status.

**Rule:** If you need a specific error code, save it into a variable **immediately after** the command to inspect; or use `if command; then ... else ... fi` to avoid depending on check ordering.

### 5.3. An `if` Branch Still Captures the Original Code

~~~sh
(
    if false; then
        printf '%s\n' 'unexpected success'
    else
        rc=$?
        printf 'failure status=%s\n' "$rc"
    fi
)
~~~

Output:

~~~text
failure status=1
~~~

Upon entering the `else` branch, before any other command runs, `$?` still reflects the failed condition. By contrast, when writing `if ! command; then`, the `!` operator **inverts the status**, so `$?` inside that branch is no longer the command's original code (see section 8).

## 6. `&&`, `||`, and the Meaning of Short-Circuiting

### 6.1. Run the Next Step Only If the Previous Step Succeeded

~~~sh
true && printf '%s\n' 'run next'
false && printf '%s\n' 'this is skipped'
~~~

Only `run next` is printed. The `&&` operator does not turn the previous step into success; it **skips the right-hand side when the left-hand side fails**.

### 6.2. Run a Fallback If the Previous Step Failed

~~~sh
false || printf '%s\n' 'perform fallback'
true || printf '%s\n' 'this is skipped'
~~~

Only `perform fallback` is printed. The `||` operator evaluates the right-hand side when the left-hand side returns non-zero.

### 6.3. The `A && B || C` Pitfall

~~~sh
(
    true &&
        false ||
        printf '%s\n' 'recovery branch also ran'
)
~~~

Output:

~~~text
recovery branch also ran
~~~

Because `A` succeeded, `B` ran; **`B` failed**, causing `C` to run. The pattern `A && B || C` is **not strictly equivalent to `if A; then B; else C; fi`** if `B` can fail.

In POSIX sh, `&&` and `||` have equal precedence and associate **left to right**. For clear semantics:

~~~sh
if prerequisite; then
    perform_main_step
else
    perform_fallback
fi
~~~

The snippet above is a **structural pattern**; placeholder command names must be replaced with real functions/commands before running. For multi-branch business logic, `if` is generally easier to read, test, and preserve error codes with than chaining operators.

### 6.4. Avoid Letting `|| true` Mask Important Errors

~~~sh
# Appropriate only if failure is genuinely acceptable to ignore:
# optional_command || true
~~~

If a required command is wrapped with `|| true`, the final status can become `0`, tricking CI into thinking everything succeeded. Use suppression only when **which error classes may be ignored is explicitly defined**, with appropriate logging and observability.

## 7. Choosing Error Codes and Messages When a Script Must Stop

### 7.1. Three Outcome Categories to Distinguish

A CLI typically needs to define:

1. **Success:** valid result, status `0`.
2. **Input or configuration rejection:** caller/script invocation must be fixed; non-zero status with clear guidance.
3. **Execution failure:** a required operation failed; non-zero status with a concise message identifying the failing step.

There is no **single mandatory error-code table** for every tool. Many CLIs use `2` for syntax/usage errors, but that is a **per-tool convention**. When writing scripts for CI, document the codes you choose and do not assume `2` means the same thing in every application.

### 7.2. Usage and Error Functions in POSIX sh

~~~sh
#!/bin/sh
# Example file: check-input.sh

usage() {
    printf 'Usage: %s INPUT\n' "$0"
}

if [ "$#" -ne 1 ]; then
    printf '%s\n' 'ERROR: expected exactly one INPUT' >&2
    usage >&2
    exit 2
fi

input=$1
if [ ! -r "$input" ]; then
    printf '%s\n' 'ERROR: input cannot be read' >&2
    exit 3
fi

printf '%s\n' 'Input is available for the next step'
exit 0
~~~

This is a syntax demonstration script. It only checks whether the file is readable, without reading or processing its contents. In real programs, **opening the file can still fail after the check**, so the subsequent read step must also check for errors.

**Avoid printing raw user-supplied paths into public logs** if paths may contain sensitive information or control characters; here the error message is standardized.

### 7.3. Exit Code vs. `return` Are Not Synonymous

- `exit N` terminates the **current shell/script** with code `N`. In an interactive terminal, misusing `exit` can close the session.
- `return N` terminates a **shell function** or a sourced/dot-included script per shell rules, returning status to the caller without necessarily terminating the whole script.

~~~sh
(
    validate_demo() {
        [ "$1" = approved ] || return 2
        return 0
    }

    if validate_demo rejected; then
        printf '%s\n' 'continue'
    else
        rc=$?
        printf 'validation failed: %s\n' "$rc"
    fi

    printf '%s\n' 'outer script still running'
)
~~~

Output:

~~~text
validation failed: 2
outer script still running
~~~

The function returns `2`, yet the caller **chooses** the handling branch instead of being forced to exit. This explicitness enables recovery where permitted.

### 7.4. Some Codes Must Be Understood per Target Program

On Unix shells, statuses `126` and `127` usually relate to unexecutable or not-found commands, while signal terminations may be encoded by the shell per its own convention. Do not treat those numbers as a universal code table across all programs and platforms.

When receiving an unexpected error code, preserve the **original code if appropriate** or map it with documentation to your CLI's code. Do not arbitrarily turn every failure into `0` just to make a "green job."

## 8. The Negation Operator `!` and Cases Where the Original Code Disappears

The `!` operator inverts the success/failure result of a pipeline according to shell rules.

~~~sh
(
    if ! false; then
        printf 'inverted status=%s\n' "$?"
    fi
)
~~~

Output:

~~~text
inverted status=0
~~~

`false` returns `1`, so `! false` succeeds with status `0`. Inside the `then` body, `$?` is not the original failure code.

### 8.1. When You Only Want a Boolean, `!` Can Fit

~~~sh
if ! [ -e './optional.txt' ]; then
    printf '%s\n' 'Optional file is absent'
fi
~~~

Here the original error code is unnecessary; you only need the **negation** of a check.

### 8.2. When You Need to Inspect the Code, Use `else`

~~~sh
(
    if false; then
        printf '%s\n' 'success'
    else
        rc=$?
        printf 'original code=%s\n' "$rc"
    fi
)
~~~

When a command has multiple error types and the original code matters for retry/cleanup, do not use `if ! command; then rc=$?` to obtain the original code; it will usually have become `0`.

### 8.3. Classifying Multiple Error Codes with `case`

~~~sh
(
    sample_lookup() { return 1; }

    if sample_lookup; then
        printf '%s\n' 'Found'
    else
        rc=$?
        case $rc in
            1)
                printf '%s\n' 'Not found: use empty result'
                ;;
            2)
                printf '%s\n' 'Input error: stop'
                ;;
            *)
                printf 'Unexpected failure: %s\n' "$rc" >&2
                ;;
        esac
    fi
)
~~~

This is a **simulated contract** for `sample_lookup`. Only use the mapping `1` = not found, `2` = input error when the target program **actually defines** them that way.

## 9. `set -e`: Useful Fail-Fast Aid, Not "Catch All Errors"

In POSIX sh/Bash, `set -e` (*errexit*) tells the shell to exit when certain commands fail, yet it has **many syntactic-context exceptions**. Thus it cannot replace an explicit error-handling strategy.

### 9.1. Illustrating a Stop Case

~~~sh
sh -c '
    set -e
    printf "%s\n" "before"
    false
    printf "%s\n" "after (not printed)"
' || printf '%s\n' 'child stopped because a required command failed'
~~~

Output:

~~~text
before
child stopped because a required command failed
~~~

Here `sh -c` runs in a **child shell process** for demonstration, without enabling `set -e` in the parent terminal.

### 9.2. Common Exempt Contexts

`errexit` behavior is affected when a command is the test part of `if`, `while`, or `until`, on the left-hand side of `&&` / `||`, inside a pipeline, and in certain `!` negation contexts.

~~~sh
sh -c '
    set -e
    if false; then
        printf "%s\n" "not printed"
    fi
    printf "%s\n" "still running"
'
~~~

Output:

~~~text
still running
~~~

This is **not a bug in `set -e`**: a command returning non-zero in an `if` condition is used to **choose a branch**, not necessarily as an error forcing script termination.

### 9.3. Do Not Rely on `set -e` Inside Complex Functions

A function called in a condition, `&&/||` list, or other context can cause `errexit` logic inside the function to behave non-intuitively. Shells also differ around command substitution, subshells, and pipelines.

**Principle:** For each critical step (reading input, creating files, writing output, starting services), write a status check **right at the call site**:

~~~sh
# Structural pattern in a script; critical_step must be a real command.
if critical_step; then
    printf '%s\n' 'required step passed'
else
    rc=$?
    printf 'required step failed with status=%s\n' "$rc" >&2
    exit "$rc"
fi
~~~

That way behavior does not implicitly depend on every `set -e` exception.

### 9.4. `set -u` Differs from `set -e`

`set -u` (*nounset*) turns certain unset parameter expansions into errors, useful for catching variable typos. It **does not** check every application error, does not mean an empty variable is wrong, and may require safe checks:

~~~sh
if [ -n "${OPTIONAL_VALUE-}" ]; then
    printf '%s\n' 'Optional value is set and nonempty'
fi
~~~

The syntax `${OPTIONAL_VALUE-}` expands to an empty string if the variable is unset, avoiding an unbound parameter error in typical situations under `set -u`. In the example, only non-emptiness is checked; the variable's value is not printed.

**Remember:** `set -e` governs reactions to command failures; `set -u` governs unset parameters. Neither mechanism can automatically decide which errors deserve retry or fallback.

## 10. Pipelines: Upstream Step Errors Can Be Masked

In standard POSIX sh, the status of `A | B` reflects the **final command `B`**, aside from negation contexts and shell-specific options.

~~~sh
(
    false | true
    printf 'pipeline status=%s\n' "$?"
)
~~~

Output:

~~~text
pipeline status=0
~~~

`false` failed, while `true` at the end of the pipeline succeeded. If `false` represents producing critical data that failed to complete, looking only at the pipeline's `0` status is very dangerous.

### 10.1. Bash `pipefail`: Useful, Not POSIX sh

In Bash:

~~~bash
(
    set -o pipefail
    false | true
    printf 'with pipefail=%s\n' "$?"
)
~~~

Output:

~~~text
with pipefail=1
~~~

When `pipefail` is enabled in Bash, pipeline status is usually the status of the **rightmost failing command** (or `0` if all succeed). It helps detect upstream errors, yet it is **not a POSIX standard** and cannot know which errors are allowed to be ignored.

**Do not** put `set -o pipefail` into a portable `#!/bin/sh` script unless you have confirmed the target shell supports it.

### 10.2. Bash `PIPESTATUS`: Inspecting Every Step

~~~bash
false | true
codes=("${PIPESTATUS[@]}")
printf 'first=%s second=%s\n' "${codes[0]}" "${codes[1]}"
~~~

Output:

~~~text
first=1 second=0
~~~

`PIPESTATUS` is a special Bash array storing the component statuses of the just-completed pipeline. **Even the very next command** updates this array, so copy it immediately as shown. Bash array syntax will not run in POSIX `sh`.

### 10.3. Controlling Pipeline Errors in Portable Scripts

For critical steps, consider **splitting the pipeline into individually checked stages**. Descriptive example:

~~~sh
# Pseudocode using illustrative function names:
# if ! produce_data > "$temp"; then
#     handle_failure
# fi
# if ! transform_data < "$temp" > "$output"; then
#     handle_failure
# fi
~~~

In a real script, use a temporary file **in a dedicated workspace** with appropriate permissions, non-colliding names, and cleanup on failure. Splitting steps makes each command's exit code explicit rather than relying solely on the last pipeline command's status.

### 10.4. Do Not Confuse Pipeline Status with Pipe Data

A pipe forwards one command's **stdout** to the next command's **stdin**. It does not automatically forward stderr or structured errors. If you need to know **why** step A failed, maintain a proper logging/diagnostic strategy instead of just piping `| grep Error` and relying on output text.

## 11. Retry: Retry Only on Transient Errors and Safe-to-Repeat Operations

Retry is a specialized **recovery branch**: when a step fails, the script waits or adjusts conditions and tries again. Retry cannot fix every problem.

### 11.1. Conditions for Retrying Properly

| Question | Retryable Example | Example **Not** to Auto-Retry |
|---|---|---|
| Is the error likely transient? | File lock briefly held by another process. | Option syntax error, permanent permission denial. |
| Is the operation **idempotent**? | Status checks, file reads, safe conditional overwrites. | Creating a new payment/order per call without an idempotency key. |
| Is there an attempt limit? | Max 3 attempts, then report error. | Infinite loop hanging the job. |
| Is there a wait policy? | Bounded backoff, adding jitter if spreading load is needed. | Tight retry loop overloading the system. |
| Are error types checked? | Retry only tool-defined "transient" codes. | Retrying every non-zero including bad arguments. |
| Is the final outcome recorded? | Return `0` on success, non-zero when attempts run out. | Printing "failed" yet accidentally exiting `0`. |

Especially in deployment pipelines, **do not retry tasks with hard-to-reverse side effects** if the API provides no deduplication guarantee.

### 11.2. POSIX sh Retry with a Simulated Operation

~~~sh
(
    simulated_step() {
        # Fail for attempts 1, 2; succeed on attempt 3.
        [ "$1" -ge 3 ]
    }

    attempt=1
    maximum=3

    while [ "$attempt" -le "$maximum" ]; do
        if simulated_step "$attempt"; then
            printf 'attempt %s: success\n' "$attempt"
            break
        else
            rc=$?
            printf 'attempt %s: failed (%s)\n' "$attempt" "$rc"

            if [ "$attempt" -ge "$maximum" ]; then
                printf '%s\n' 'retry budget exhausted' >&2
                exit "$rc"
            fi
        fi

        attempt=$((attempt + 1))
    done
)
~~~

Output:

~~~text
attempt 1: failed (1)
attempt 2: failed (1)
attempt 3: success
~~~

No network or file access occurs; `simulated_step` simply returns a status based on the attempt number. In real scripts, replace the mock function with a command whose **exit status contract has been verified** and add bounded wait times per policy.

### 11.3. Why Avoid Unbounded Retries?

~~~sh
# Bad design example, do not run:
# until important_operation; do :; done
~~~

The loop above has no bound, no delay, no distinction between transient and permanent errors, and no exit path when the system keeps failing. A CI job can hang forever or hammer a service.

If using `sleep` in a real script, wait durations must be bounded and accounted for in the job's total timeout budget. With rate-limited APIs, follow service-supported retry policies rather than picking arbitrary retry intervals.

### 11.4. Retry Is Not Fallback

Retry **attempts the same operation again**. Fallback **switches to an alternative approach**:

~~~sh
(
    primary_available=no

    if [ "$primary_available" = yes ]; then
        source_name=primary
    else
        source_name=documented-default
    fi

    printf 'using=%s\n' "$source_name"
)
~~~

Result `using=documented-default`. This is a choice with a **pre-defined contract**. Do not silently switch to stale data or another endpoint just to keep the script from failing when data accuracy or provenance matters.

## 12. Controlled Continuation: Optional Errors, Empty Results, and Warnings

### 12.1. Empty Results Are Not Always Errors

~~~sh
(
    if printf '%s\n' alpha beta | grep -Fq 'gamma'; then
        printf '%s\n' 'match found: continue main branch'
    else
        rc=$?
        case $rc in
            1) printf '%s\n' 'no match: continue with empty result' ;;
            *) printf 'search error: %s\n' "$rc" >&2; exit "$rc" ;;
        esac
    fi
)
~~~

Output:

~~~text
no match: continue with empty result
~~~

`-F` selects literal string matching; `-q` suppresses printing matched lines. This pattern separates **no match** from **search error**, based on `grep`'s contract. Avoid `grep ... || true` when you need to tell those two cases apart.

### 12.2. Optional Commands Allowed to Be Absent

If a **secondary optimization step** may be skipped, state so explicitly:

~~~sh
(
    optional_feature_enabled=no

    if [ "$optional_feature_enabled" = yes ]; then
        printf '%s\n' 'Run optional enhancement'
    else
        printf '%s\n' 'Skip optional enhancement by policy'
    fi

    printf '%s\n' 'Continue required workflow'
)
~~~

An optional step **skipped by policy** is different from a required step that **ran and failed**. Never use `|| true` to erase failure traces of required tasks.

### 12.3. Cases Where You Must Stop Even with Partial Data

If a file-reading step returns non-zero yet printed **partial output**, do not assume that fragment is complete data for calculations. For transactions, migrations, or state updates, partial results can be more dangerous than stopping and reporting an error.

When a program returns **partial success**, document the error types, completed record count, consistency guarantees, and next action. If you lack sufficient information to recover safely, **fail closed** is the prudent choice.

## 13. Cleanup and Rollback: Releasing Resources Does Not Undo All Changes

In a multi-step script, an operation may create temporary files, hold locks, open sessions, or perform partial writes. On failure, distinguish:

- **Cleanup:** closing/ending temporary resources, cleaning up script scratch artifacts.
- **Rollback:** restoring state to pre-transaction condition, feasible only if the underlying system supports it.
- **Compensation:** executing a compensating action when atomic rollback does not exist; may require monitoring/approval.

### 13.1. POSIX sh Cleanup Pattern Using `trap`

In POSIX shell, `trap ... 0` registers an action to run when the shell exits normally per trap rules. Example **without deleting files**:

~~~sh
(
    cleanup() {
        printf '%s\n' 'cleanup: release simulated resources'
    }

    trap 'cleanup' 0
    printf '%s\n' 'start'
    false
    rc=$?
    printf 'main status=%s\n' "$rc"
    exit "$rc"
)
printf 'caller continues after subshell: %s\n' "$?"
~~~

Output:

~~~text
start
main status=1
cleanup: release simulated resources
caller continues after subshell: 1
~~~

Here `exit 1` only terminates the **parenthesized subshell**. The cleanup trap runs before the subshell exits, and the parent terminal continues. Do not enable complex traps directly in an interactive session before understanding their scope.

### 13.2. Cleanup Can Also Fail

A tricky issue: a failing cleanup command can **mask the original error code** if the script uses the wrong ordering or ignores statuses. In important scripts, capture the primary error code before cleanup, report cleanup errors separately, then determine the final status per the application contract.

A clear organizational pattern:

~~~sh
# Pseudocode: function names below only illustrate architecture.
# if perform_main_work; then
#     primary_rc=0
# else
#     primary_rc=$?
# fi
# if release_resources; then
#     cleanup_rc=0
# else
#     cleanup_rc=$?
# fi
# if [ "$primary_rc" -ne 0 ]; then exit "$primary_rc"; fi
# if [ "$cleanup_rc" -ne 0 ]; then exit "$cleanup_rc"; fi
# exit 0
~~~

If choosing traps, consider signal handling, cleanup failures, exit codes inside traps, and avoiding duplicate cleanup. POSIX `trap` details vary across shells and contexts; do not treat traps as automatic **transactions**.

### 13.3. Staged Output Before Publishing

Prudent workflow when generating reports:

~~~text
Validate input
      |
      v
Create staging output in an owned workspace
      |
      v
Check status + schema + row counts
      |
      +-- ERROR --> cleanup staging --> exit nonzero
      |
      v
Commit/publish result using a controlled operation
      |
      +-- ERROR --> report incomplete publication
      |
      v
Exit 0 only after required postconditions pass
~~~

Do not write unverified output straight into a valuable destination file. Whether a file replacement is "atomic" still depends on the filesystem, rename semantics, permissions, platform, and how applications hold files; do not take this simple diagram as an atomicity guarantee on every system.

### 13.4. Termination Signals and Child Processes

A script can be stopped by signals, user cancellation, CI timeouts, or process crashes. `trap` can assist cleanup for **catchable signals**, yet is not guaranteed to run in all scenarios, especially when a process is forcibly killed.

For reliable recovery, design tasks to be **restartable after interruption**: save appropriate checkpoints/state, detect already-completed outputs, and avoid repeating hazardous side effects. Never stake all safety guarantees on a single trap at the end of a script.

## 14. PowerShell: `$?` and `$LASTEXITCODE` Are Not the Same

PowerShell has distinct error handling for **cmdlets**, **scripts/functions**, and **native programs**. Do not copy Bash rules verbatim into PowerShell.

### 14.1. `$?` Variable: Most Recent Success at the PowerShell Level

~~~powershell
& {
    Write-Output 'sample'
    $first = $?
    Write-Output "last-command-success=$first"
}
~~~

Output:

~~~text
sample
last-command-success=True
~~~

`$?` is a Boolean reflecting the outcome of the most recent operation under PowerShell semantics. It is **not a POSIX numeric code** and can also be updated by the next command you run. When saving is needed, capture it right after the observed command.

### 14.2. `$LASTEXITCODE` Variable: Native Status or Scripts Using `exit`

When invoking an external program (*native executable*) from PowerShell, `$LASTEXITCODE` is typically used to read that program's last exit code:

~~~powershell
# Structural pattern: run only if $program is a real executable.
# & $program --check
# $code = $LASTEXITCODE
# if ($code -ne 0) {
#     throw "Native command failed with exit code $code"
# }
~~~

**Important:**

- Running a **PowerShell cmdlet** does not necessarily reset `$LASTEXITCODE`; it may still hold the code of a **prior** native program.
- A native program returning `0` can still print warnings, while one returning non-zero may print nothing.
- How automatically PowerShell converts native exit codes into errors depends on **version and configuration** (especially newer behaviors in PowerShell 7); do not assume `try/catch` catches every non-zero native exit across all machines.
- When verification is needed, read `$LASTEXITCODE` right after the native command and turn failures into `throw` or handling branches per your defined policy.

### 14.3. Side-by-Side Comparison Table

| Outcome | POSIX sh/Bash | PowerShell |
|---|---|---|
| Most recent status | `$?` is **a number**. | `$?` is a **Boolean**. |
| Native exit code | Usually inspect `$?` right after the call. | Usually inspect `$LASTEXITCODE` right after the native call. |
| Cmdlet failure | No equivalent cmdlet model. | Non-terminating / terminating errors, depending on cmdlet and parameters. |
| Stop script | `exit N`. | `exit N` in appropriate script/process contexts. |
| Exit a function | `return N` sets numeric status. | `return VALUE` returns a **value**, not equivalent to numeric exit status convention. |
| Branch on error | `if command; then ... else`. | `try/catch` for terminating errors, `if` for conditions/bools, or native code checks. |
| Cleanup | `trap`, explicit branches. | `finally` and explicit branches. |

Do not write `if ($LASTEXITCODE -ne 0)` after a series of cmdlets assuming it reflects the last cmdlet's result. Instead, use cmdlet error handling and reserve `$LASTEXITCODE` for applicable native commands.

## 15. PowerShell: `try/catch/finally` and Catchable Error Types

### 15.1. `throw` Generates a Terminating Error

~~~powershell
& {
    try {
        Write-Output 'before'
        throw 'simulated failure'
        Write-Output 'after (not reached)'
    }
    catch {
        Write-Output 'caught: choose recovery branch'
    }
    finally {
        Write-Output 'finally: perform cleanup'
    }
}
~~~

Output:

~~~text
before
caught: choose recovery branch
finally: perform cleanup
~~~

`throw` creates a *terminating* error; `catch` handles it, and `finally` runs when leaving the `try/catch` structure per PowerShell rules. If `catch` finishes handling without rethrowing, execution can **continue**; this must be a deliberate decision.

### 15.2. Non-Terminating Errors Do Not Automatically Enter `catch`

Many PowerShell cmdlets report **non-terminating errors**: writing a record to the error stream while continuing execution. Therefore:

~~~powershell
# Pattern: require file-read errors to become terminating so catch runs.
try {
    Get-Content -LiteralPath './required.txt' -ErrorAction Stop |
        Out-Null
}
catch {
    Write-Warning 'Required input could not be read'
}
~~~

`-ErrorAction Stop` on cmdlets supporting this common parameter converts non-terminating errors in that call into terminating errors, allowing `catch` to handle them.

**Note:** This snippet is illustrative only; `required.txt` may or may not exist, so behavior depends on the workspace. When you want an example with deterministic output, use `throw 'simulated failure'` as in the prior section.

### 15.3. Escalate Error Action at the Right Scope

PowerShell provides `$ErrorActionPreference` to adjust error-handling behavior within an appropriate scope, yet setting it globally can affect many unrelated calls. For an operation whose error you need to catch, prefer the per-command parameter:

~~~powershell
# A single specific call:
# Get-Item -LiteralPath $path -ErrorAction Stop
~~~

Do not apply `-ErrorAction SilentlyContinue` across every command to hide required failures. "No error displayed" is completely different from "properly recovered and final status succeeded."

### 15.4. `catch` Should Distinguish Recoverable from Unrecoverable Errors

~~~powershell
& {
    $fallbackAllowed = $true

    try {
        throw 'simulated optional lookup failure'
    }
    catch {
        if ($fallbackAllowed) {
            Write-Output 'use documented fallback'
        }
        else {
            throw
        }
    }
    finally {
        Write-Output 'release simulated resources'
    }
}
~~~

Output:

~~~text
use documented fallback
release simulated resources
~~~

In real systems, do not classify errors solely by checking whether `$_.Exception.Message` contains a substring like `'timeout'`. Use **exception types, structured error codes, or API contracts**, and fall back only for permitted scenarios.

### 15.5. `finally` Is Not Automatic Rollback

`finally` is suited for closing connections or releasing resources owned by that code block. It does not automatically undo transactions already written to external systems. Cleanup inside `finally` can itself throw; if it overwrites/suppresses the original exception, diagnostics become difficult. Design code to record both the **primary error** and **cleanup error** appropriately.

### 15.6. `return` and `exit` in PowerShell

Inside a PowerShell function, `return` primarily **outputs a value and exits the function**:

~~~powershell
function Get-SampleDecision {
    param([bool]$Approved)

    if (-not $Approved) {
        return 'Rejected'
    }

    return 'Approved'
}

Get-SampleDecision -Approved:$false
~~~

Output:

~~~text
Rejected
~~~

Do not infer that a PowerShell function returning the string `Rejected` sets the process exit status to an error code. When CI must detect failure, establish a **clear error propagation path or exit code** at the script/process boundary, depending on the invocation mechanism.

**Practice safety:** Never paste `exit 2` casually into an interactive PowerShell session. Place it in a sample script file or a child PowerShell process when you truly need to observe an exit code.

## 16. PowerShell: Bounded Retries and Checking Final Results

The PowerShell example below **makes no network calls**; every attempt below 3 simulates an error, and the third attempt succeeds.

~~~powershell
& {
    function Invoke-SimulatedStep {
        param([int]$Attempt)

        if ($Attempt -lt 3) {
            throw "temporary problem at attempt $Attempt"
        }

        return 'ok'
    }

    $maximum = 3
    $success = $false

    for ($attempt = 1; $attempt -le $maximum; $attempt++) {
        try {
            $value = Invoke-SimulatedStep -Attempt $attempt
            Write-Output ('attempt {0}: success ({1})' -f $attempt, $value)
            $success = $true
            break
        }
        catch {
            Write-Output ('attempt {0}: failed' -f $attempt)

            if ($attempt -eq $maximum) {
                Write-Output 'retry budget exhausted'
                throw
            }
        }
    }

    if ($success) {
        Write-Output 'workflow may continue'
    }
}
~~~

Output:

~~~text
attempt 1: failed
attempt 2: failed
attempt 3: success (ok)
workflow may continue
~~~

**Explanation:**

- `throw` sends the simulated error into `catch`.
- `$maximum` caps the number of invocations.
- `break` exits the loop on success.
- When attempts are exhausted, `throw` inside `catch` rethrows the error so execution does not continue as if it succeeded.
- Format strings with `-f` avoid variable-interpolation ambiguity when placing `:` right after a variable name.
- In real tasks, retries must classify **retryable** errors, check idempotency, and include bounded delays. Do not retry every PowerShell error just because it entered `catch`.

### 16.1. Native Program Non-Zero Is Not Retried via `catch` by Default

If the target command is a native executable, do not blindly rely on `catch`. An explicit check pattern:

~~~powershell
# Sample code only; $program must point to a real executable.
# & $program --check
# $code = $LASTEXITCODE
# if ($code -ne 0) {
#     throw "Native command failed with code $code"
# }
~~~

In PowerShell 7.x, settings governing native stderr/non-zero handling can vary across releases. Capturing and checking `$LASTEXITCODE` right after the command keeps the **explicit decision** visible to readers.

### 16.2. Do Not Swallow Exceptions When Attempts Are Exhausted

~~~powershell
# Broken contract if the required step fails:
# try { Invoke-RequiredOperation } catch { Write-Output 'ignored' }
# Write-Output 'workflow succeeded'
~~~

If a required step exhausts its retry budget, the script must **let the failure propagate outward**, or turn it into a structured error outcome that the caller/CI understands and exits non-zero on. `catch` is not a "guarantee everything succeeds" statement; it is simply where you **make a decision** after an error occurs.

## 17. POSIX sh/Bash Lab: Continue, Fallback, Retry, and Stop

**Goal:** create a simulated CLI in a dedicated directory, invoke it across multiple scenarios, and observe exit codes from the **parent shell**. The lab makes no network calls, touches no system config, deletes no real files, and performs no side-effectful business actions.

**Preparation:** open POSIX sh or Bash in a writable directory and verify that `exit-policy-lab` **does not already exist**. If it exists, switch workspaces; do not use `rm -rf` for a "quick cleanup."

### 17.1. Create and Run the Simulated Script

~~~sh
(
    if [ -e './exit-policy-lab' ]; then
        printf '%s\n' 'ERROR: lab directory already exists' >&2
        exit 1
    fi

    mkdir './exit-policy-lab' || exit 1
    cd './exit-policy-lab' || exit 1

    cat > './decision.sh' <<'SCRIPT'
#!/bin/sh
# Training script: no network access or real file operations.

usage() {
    printf 'Usage: %s ok|fallback|retry|fatal\n' "$0" >&2
}

if [ "$#" -ne 1 ]; then
    usage
    exit 2
fi

mode=$1

case $mode in
    ok)
        printf '%s\n' 'primary: success'
        exit 0
        ;;
    fallback)
        # Simulate the primary source being temporarily absent.
        printf '%s\n' 'primary: unavailable'
        printf '%s\n' 'fallback: approved default'
        exit 0
        ;;
    retry)
        attempt=1
        maximum=3

        while [ "$attempt" -le "$maximum" ]; do
            if [ "$attempt" -ge 3 ]; then
                printf 'attempt %s: success\n' "$attempt"
                exit 0
            fi

            printf 'attempt %s: transient failure\n' "$attempt"
            attempt=$((attempt + 1))
        done

        printf '%s\n' 'ERROR: attempts exhausted' >&2
        exit 7
        ;;
    fatal)
        printf '%s\n' 'ERROR: invalid required configuration' >&2
        exit 2
        ;;
    *)
        usage
        exit 2
        ;;
esac
SCRIPT

    printf '%s\n' '--- success ---'
    sh './decision.sh' ok
    printf 'exit=%s\n' "$?"

    printf '%s\n' '--- approved fallback ---'
    sh './decision.sh' fallback
    printf 'exit=%s\n' "$?"

    printf '%s\n' '--- bounded retry ---'
    sh './decision.sh' retry
    printf 'exit=%s\n' "$?"

    printf '%s\n' '--- fatal error ---'
    sh './decision.sh' fatal
    printf 'exit=%s\n' "$?"
)
~~~

### 17.2. Expected Output

~~~text
--- success ---
primary: success
exit=0
--- approved fallback ---
primary: unavailable
fallback: approved default
exit=0
--- bounded retry ---
attempt 1: transient failure
attempt 2: transient failure
attempt 3: success
exit=0
--- fatal error ---
ERROR: invalid required configuration
exit=2
~~~

Note: the error message in the `fatal` scenario is written to **stderr**, while the labels and exit code are printed to **stdout**. If a system merges or redirects the two streams differently, display ordering may vary; however, the **status values** remain as above.

### 17.3. Why Are These Outcomes Reasonable?

1. `ok`: required step succeeded, so continue and return `0`.
2. `fallback`: primary source is unavailable, yet an **approved illustrative fallback policy** exists, so it still returns `0` after using the default.
3. `retry`: the first two attempts failed transiently, and the final attempt succeeded within the limit of `3`, so it returns `0`.
4. `fatal`: required configuration is invalid with no recovery mechanism, so stop and return `2`.
5. The `exit` code displayed after each run is the **status of the child shell process** `sh ./decision.sh`; the parent terminal remains open because we avoided pasting `exit` at the top level of the interactive shell.

### 17.4. Modification Exercises with Answers

1. **Change `maximum=3` to `2`.** When does the script stop? Both attempts fail, it prints that attempts are exhausted, and returns `7`.
2. **Change the `fatal` branch to `exit 0`.** What is the danger? Caller/CI may record success despite invalid configuration.
3. **Replace `sh ./decision.sh fatal` with `sh ./decision.sh fatal || true`.** What will the overall expression's status be? Usually `0` because of `true`; the error was masked.
4. **Use `if sh ./decision.sh fatal; then ... else rc=$?; fi`.** Can you recover code `2`? Yes, by saving `$?` before any other command.
5. **Try passing a new mode not listed in `case`.** What does the parser do? Prints usage to stderr and returns `2`.

The lab intentionally makes retries **side-effect free**. Do not swap in overwriting/deleting operations or API calls that create real resources before verifying idempotency and permissions.

## 18. PowerShell Lab: Three Decisions and `finally`

**Goal:** observe success, recoverable error with fallback, and fatal stop branches in PowerShell, with cleanup always attempted. Creates no files or new processes.

### 18.1. Run the Simulated Script Block

~~~powershell
& {
    foreach ($scenario in @('success', 'recoverable', 'fatal')) {
        try {
            if ($scenario -eq 'success') {
                Write-Output 'success: continue'
            }
            elseif ($scenario -eq 'recoverable') {
                throw [System.IO.IOException]::new('simulated temporary failure')
            }
            else {
                throw [System.ArgumentException]::new('simulated invalid input')
            }
        }
        catch [System.IO.IOException] {
            Write-Output 'recoverable: use approved fallback'
        }
        catch {
            Write-Output 'fatal: stop this operation'
        }
        finally {
            Write-Output ('{0}: cleanup' -f $scenario)
        }
    }
}
~~~

### 18.2. Expected Output

~~~text
success: continue
success: cleanup
recoverable: use approved fallback
recoverable: cleanup
fatal: stop this operation
fatal: cleanup
~~~

**Interpretation:** This is a **decision-simulation** exercise, not a final CI error-reporting script. In the `fatal` branch, `catch` handled the exception by printing a message and **not rethrowing**; therefore the script block can complete successfully. If `fatal` truly is a mandatory failure, you must **rethrow or set a non-zero exit code at the script/process boundary** after cleanup, instead of merely printing `fatal`.

### 18.3. Turning the Exercise into a Workflow with Real Status

In production environments, separate **processing outcome** from display output:

~~~powershell
function Invoke-SampleWorkflow {
    param([ValidateSet('ok', 'fail')][string]$Mode)

    try {
        if ($Mode -eq 'fail') {
            throw 'required work failed'
        }

        return 'completed'
    }
    catch {
        throw
    }
    finally {
        # Real cleanup would be called here.
        Write-Verbose 'cleanup has been considered'
    }
}

try {
    Invoke-SampleWorkflow -Mode ok
}
catch {
    Write-Warning 'The required workflow failed'
}
~~~

The result of the example call is `completed`. Changing `-Mode ok` to `-Mode fail` causes the function to throw and the caller to enter `catch`. In a real CI script, the caller must decide whether to continue or exit with an error status, never letting a warning message alter the success contract.

### 18.4. Reasoning Exercises

1. Replace `catch [System.IO.IOException]` with a generic `catch`. Can you still tell which error type permits fallback? Not without inspecting the exception manually.
2. Add `throw` at the end of the fatal branch. Will `finally` still be attempted? Yes, per standard `try/catch/finally` semantics.
3. If a cmdlet emits only a non-terminating error, will it automatically enter `catch`? No; check `-ErrorAction Stop` and the cmdlet's contract.
4. If a native executable returns code `5`, should you assume `catch` catches it in every PowerShell version? No; check `$LASTEXITCODE` depending on version/configuration.
5. If cleanup inside `finally` also fails, what must you preserve? Both the **primary error** and **cleanup error** details, along with a documented final-status decision.

## 19. Common Mistakes When Deciding to Continue or Stop

### 19.1. "A command failed, yet the script kept running"

**Cause:** The shell does not automatically stop on every non-zero code; `set -e` has exceptions, or the script never checked `$?`. **Fix:** Check the status of **required steps** with `if command; then ... else ... fi` and return non-zero when no valid alternative exists.

### 19.2. "`set -e` is enabled, yet the conditional branch kept running"

**Cause:** The command is in a test context of `if`, `while`, `&&`, or `||`. **Fix:** Determine whether this is a normal condition or a failure to handle, and write explicit branches rather than relying on `errexit`.

### 19.3. "Checking `$?` shows 0 even though the prior command failed"

**Cause:** `printf`, `echo`, or another command ran before checking; or `!` inverted the status. **Fix:** Capture `rc=$?` immediately after the command to check, or use `else rc=$?`.

### 19.4. "`A && B || C` ran branch C even though A succeeded"

**Cause:** B failed. `&&` and `||` perform short-circuiting, not balanced if/else branching. **Fix:** Use `if A; then B; else C; fi` and handle B's error separately.

### 19.5. "Pipeline reported success even though the data source failed"

**Cause:** POSIX pipelines usually return the last command's status. **Fix:** Bash provides `pipefail` and `PIPESTATUS`, or split steps in POSIX scripts and check each command.

### 19.6. "Script called `grep`, found no lines, and failed CI"

**Cause:** `grep` status `1` usually means "no match," not a file read error. **Fix:** If no match is a valid condition, distinguish `0` / `1` / other errors and pick the right branch. If matching data is **mandatory**, failing may be completely right.

### 19.7. "Wrapped command in `|| true`, so CI is always green"

**Cause:** Ignored all failures and turned the final status into `0`. **Fix:** Ignore only well-defined cases; every unexpected error must be reported and fail required steps.

### 19.8. "Retries never terminate"

**Cause:** Missing attempt cap, missing timeout, unincremented counter, or retrying all errors. **Fix:** Set a maximum attempt count, bounded delay, retryable-error filter, and non-zero stop when exhausted.

### 19.9. "Retries created duplicate data"

**Cause:** Non-idempotent side effects—for example, sending a create request twice after a timeout of unknown outcome. **Fix:** Use idempotency keys/checkpoints or query true state before resending; when unverifiable, stop for controlled handling.

### 19.10. "Cleanup ran, yet the script lost the primary error code"

**Cause:** A cleanup or log command overwrote `$?`, or PowerShell `finally` threw a new error. **Fix:** Save the primary error, handle cleanup in a separate branch, preserve both pieces of info, and set the final status per policy. Never report success merely because cleanup succeeded.

### 19.11. "PowerShell showed a red error, yet `catch` did not run"

**Cause:** The cmdlet emitted a **non-terminating error**. **Fix:** Use `-ErrorAction Stop` on the operation to catch, or inspect `$?` / error records per the appropriate model.

### 19.12. "`$LASTEXITCODE` still holds an old error code"

**Cause:** The newly executed PowerShell cmdlet does not necessarily update `$LASTEXITCODE`. **Fix:** Use that variable **right after applicable native calls**; for cmdlets, use cmdlet error handling.

### 19.13. "`catch` only printed a warning and CI still succeeded"

**Cause:** The exception was caught and **swallowed**; no rethrow or failure-status path existed. **Fix:** If this is a mandatory failure, rethrow or convert into an explicit error result that the caller checks and exits non-zero on.

### 19.14. "Saw no stderr, so assumed there was no error"

**Cause:** stderr was redirected to another file, hidden with `2>/dev/null` or `SilentlyContinue`, while status went unchecked. **Fix:** Keep appropriate diagnostic streams, check status, and avoid leaking sensitive info in logs.

### 19.15. "The file was partially modified even though the script returned an error"

**Cause:** Earlier operations already had side effects; exit codes only report final status and do not auto-rollback. **Fix:** Use staging, postcondition checks, appropriate transactional/compensation mechanisms, and clear state for the next run.

### 19.16. "Child script reported an error, yet the caller still succeeded"

**Cause:** Caller ran another succeeding command after the child script returned non-zero, or ignored its status. **Fix:** Check the child process code immediately, map it appropriately, and never turn mandatory errors into `0`.

## 20. Self-Check Questions

1. In POSIX sh/Bash, what does `0` usually mean? Do all non-zero statuses have the same meaning?
2. Why is seeing empty stderr insufficient to conclude a command succeeded?
3. Distinguish stdout, stderr, and exit status in a pipeline.
4. Why can `grep` returning `1` be a normal outcome?
5. When should you use `if command; then ... else ... fi` instead of checking output text?
6. What happens if you run `false; printf x; echo "$?"`?
7. Why doesn't `if ! false; then printf '%s\n' "$?"; fi` print `false`'s original error code?
8. Why is `A && B || C` not always equivalent to `if A; then B; else C; fi`?
9. When is `exit 2` reasonable, and why isn't there a mandatory error code table for every CLI?
10. How does `return N` in a POSIX function differ from `exit N`?
11. Does `set -e` guarantee every non-zero command halts the script immediately? Give exceptions.
12. Which error class does `set -u` guard against, and which does it not handle?
13. In POSIX, what is the usual status of `false | true`?
14. How do Bash `pipefail` and `PIPESTATUS` differ?
15. If you cannot use Bash `pipefail`, how do you check an error in the first step of a critical pipeline in POSIX sh?
16. What limits/conditions should retries have to prevent hung jobs or repeated side effects?
17. What are the differences among retry, fallback, cleanup, rollback, and compensation?
18. Why can a file-writing task return an error yet still leave behind an incomplete file?
19. In PowerShell, how do `$?` and `$LASTEXITCODE` differ?
20. Why might a cmdlet emit a red error while PowerShell `catch` still does not run?
21. When should you use `-ErrorAction Stop`?
22. How does PowerShell `throw` differ from `Write-Warning` in control flow?
23. If a PowerShell `catch` only prints "fatal" without rethrowing, is the caller guaranteed to see a failure status?
24. Does `finally` guarantee rolling back all side effects of a program?
25. When should you not automatically retry an API that creates a new resource after a timeout?

### 20.1. Suggested Answers

1. `0` usually means success per contract. Non-zero has many meanings depending on the tool; consult the program's documentation.
2. A command may fail without writing to stderr, or stderr may be redirected; you must check the status.
3. Stdout is normal data, stderr is diagnostics/errors, and status is the state signal; a pipe by default forwards only stdout to the next step's stdin.
4. For `grep`, `1` usually means "no matching lines," which can be a valid condition.
5. When making decisions from success/failure status; `if` checks status directly.
6. `$?` at `echo` reflects the most recent succeeding `printf`, usually `0`, no longer `false`'s code.
7. `!` inverted the success status, so the entire condition's code is `0`.
8. If A succeeds yet B fails, C still runs; it is a short-circuit chain rather than an equivalent if/else.
9. Reasonable when the CLI chose `2` for usage errors. There is no rule forcing all CLIs and systems to use `2` the same way.
10. `return` exits the function and returns status to its caller; `exit` terminates the current shell/script.
11. No. Conditions in `if`, `while`, `&&/||` lists, and pipelines have contextual exceptions.
12. It helps catch unset parameter expansions; it does not solve application logic errors, retries, schema checks, or business validity.
13. Usually `0`, because the final command `true` succeeded.
14. `pipefail` changes how overall pipeline status is computed; Bash's `PIPESTATUS` provides each status of the just-completed components.
15. Split steps into separate commands whose statuses are checked individually, with safely managed intermediate files/sources.
16. Must have max attempts, suitable timeout/backoff, transient-error classification, idempotency, and a final failure status.
17. Retry tries again; fallback uses an alternative; cleanup releases resources; rollback restores transaction state; compensation offsets side effects.
18. Exit codes do not undo earlier writes; staging, validation, and appropriate replacement/rollback mechanisms are needed.
19. `$?` is the Boolean of the most recent PowerShell outcome; `$LASTEXITCODE` holds the numeric code of applicable native/script calls and can retain stale values.
20. Because many cmdlets emit non-terminating errors that do not interrupt flow to enter `catch`.
21. When a cmdlet supports the common parameter and you need errors in that call turned into terminating errors for `catch` to handle.
22. `throw` generates a terminating error; `Write-Warning` merely emits a warning and does not stop the script by default.
23. No. If the error was swallowed without explicit status/error propagation, the script may be treated as succeeding.
24. No. `finally` is where cleanup runs; it does not provide automatic transactional rollback.
25. When there is no idempotency key or you cannot verify whether the prior call already created the resource; retrying can create duplicates.

## 21. Checklist Before Putting Error Handling into Production Scripts

| Question | Rule to Apply |
|---|---|
| **Which steps are mandatory?** | Clearly mark skippable steps versus steps that must succeed. |
| **What does the target error code mean?** | Read the program's contract/docs; do not treat all non-zero codes identically. |
| **Is status read at the right moment?** | POSIX/Bash: `$?` right after command. PowerShell native: `$LASTEXITCODE` right after call. |
| **Are status and stdout/stderr confused?** | Never guess success from absence of terminal errors. |
| **Is the continuation branch valid?** | Continue only when preconditions/postconditions still hold, including fallbacks. |
| **Is `A && B || C` used?** | If logic is not truly short-circuiting, replace with explicit `if/else`. |
| **Is `set -e` enabled?** | Know its exceptions; explicitly check every critical step. |
| **Is there a multi-step pipeline?** | Check each step's status; Bash has `pipefail`, POSIX needs a portable strategy. |
| **Are there retries?** | Retry only transient errors, with attempt/time caps and idempotency checks. |
| **Is there a fallback?** | Fallbacks must be business-approved, never silently substituting stale data. |
| **Are real files or resources written?** | Use staging and verify before publishing; never overwrite inputs in place. |
| **Is there cleanup/rollback?** | Distinguish cleanup from rollback; preserve both primary and cleanup error details. |
| **Is there secret-leak risk?** | Do not log tokens or sensitive parameters; use standardized error codes and step names. |
| **PowerShell catching cmdlet errors?** | Use `-ErrorAction Stop` where appropriate; do not treat warnings as terminating errors. |
| **PowerShell calling native executables?** | Check native codes per version/config; do not expect all non-zero codes to throw automatically. |
| **Do caller/CI see the final failure?** | When a required step fails, propagate the exception or return a documented non-zero exit code. |
| **Have multiple scenarios been tested?** | Test success, no-match, missing arguments, unrecoverable error, retry exhaustion, cleanup failure, and job cancellation. |

## 22. Summary

Good error-control logic does not rely on `exit` alone; it implements a **status policy**: on success, **continue**; on valid non-matching conditions, **take a dedicated branch**; on recoverable errors, **retry or use an approved fallback**; on unrecoverable errors, **clean up resources, report clearly, and stop with a non-zero code**.

For POSIX sh/Bash, the foundation consists of `if`, `$?`, `return`, `exit`, `&&/||`, pipeline status, and `trap`. `set -e` and Bash `pipefail` are supporting tools, not replacements for explicit conditionals. For PowerShell, distinguish `$?`, `$LASTEXITCODE`, non-terminating errors, `try/catch/finally`, and native exit codes.

**Lesson takeaway:** Before choosing "continue, stop, or recover," always answer three questions: **What does this error mean? Is continuing/retrying safe? Will the caller receive an honest final result?** Once these three questions are answered and verified, your scripts will be easier to operate, easier to diagnose, and far more reliable in Bash/PowerShell automation.
