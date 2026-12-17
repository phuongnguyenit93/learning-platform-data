# `set -e` and Cases Requiring Explicit Checks

In an automated Bash script, the statement `set -e` looks like a simple way to "stop immediately if any error happens." Yet a script can still **keep running even when an inner command fails**, or **stop unexpectedly** when a utility returns a non-zero code to express a normal outcome, such as "pattern not found." The reason is that `set -e` (*errexit*) is **not an exception-catching mechanism**: it follows specific syntactic rules, has exempt contexts, and depends on command structure.

This lesson belongs to the **Exit Codes and Errors** chapter of module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. It helps learners manage exit codes, stdout/stderr, pipelines, quoting, and processes in Bash; recognize the limits of `set -e`; decide when **explicit checks** via `if`, `case`, `wait`, `PIPESTATUS`, or status variables are needed; and distinguish Bash from PowerShell and Windows CMD for safe, testable automation.

## 1. Exit Code Is a Control Signal, Not an Error Message

In Unix-like shells, every command completes with an **exit status**:

- `0` usually indicates success.
- A **non-zero** value indicates an unsuccessful status per the **command's contract**.
- Some commands use non-zero codes for **expected outcomes**, not necessarily system failures.

Examples:

| Command | Scenario | Common Code |
| --- | --- | --- |
| `true` | Success | `0` |
| `false` | Intentionally reports failure | `1` |
| `grep -q 'ERROR' file` | Matching line found | `0` |
| `grep -q 'ERROR' file` | No matching line found | `1` |
| `grep -q 'ERROR' file` | Read or processing error | Usually greater than `1`; depends on `grep` implementation |
| `test -f file` | File exists and is a regular file | `0` |
| `test -f file` | Condition is false | `1` |
| Custom program | Returns codes per its own contract | Defined by the program's author |

In Bash, the special variable **`$?`** holds the status of the **just-completed command/pipeline**. You must read or save it **immediately after the command to check**:

```bash
bash -c 'exit 7'
status=$?
printf 'Exit status: %s\n' "$status"
```

`printf` also has its own status, so without `status=$?`, printing a message first and reading `$?` afterward loses the original status.

**Do not confuse these three concepts**:

1. **stdout**: normal output data.
2. **stderr**: diagnostic/error stream, not necessarily written only when exit status is non-zero.
3. **exit status**: integer result used to decide execution branches and report status to the caller.

A program can print a warning to stderr yet return `0`; or return code `7` without printing a single line. **`set -e` observes status**, not stderr content.

## 2. What Does `set -e` Actually Do?

In Bash, enable `errexit` with:

```bash
set -e
```

Or when invoking a script:

```bash
bash -e script.sh
```

In qualifying contexts, when a command/pipeline is considered failed by the shell, the shell can **exit immediately before running the next command**. However, important exception rules make the statement "every error stops execution" false.

Example run in a **child Bash** so it does not terminate the current session:

```bash
bash -c '
  set -e
  printf "before\n"
  false
  printf "after\n"
'
printf 'Shell cha tiep tuc\n'
```

In the child Bash, `false` has status `1` and appears as a normal simple command, so `printf "after\n"` does **not** run. The parent shell, if `set -e` is not enabled there, continues after the child Bash exits.

To read the child Bash's status **before the next command**:

```bash
bash -c 'set -e; false; printf "unreachable\n"'
status=$?
printf 'Child exited: %s\n' "$status"
```

Do not put experimental `set -e` tests directly into production scripts that perform multi-step file writes or deletions. Use a child Bash or isolated test area to observe behavior.

### 2.1. Commonly Confused Goals

`set -e` can help in simple linear scripts, but by itself it **does not**:

- Catch every command returning non-zero across every syntactic structure.
- Distinguish "no data found" from system errors.
- Tell whether multiple pipeline components succeeded.
- Validate parameters, paths, data formats, and access permissions.
- Roll back writes, close resources, or delete temporary files on error.
- Catch errors from all background processes or process substitutions.
- Ensure a file was written completely, is readable, or is durably flushed.
- Turn stderr into an accurate failure indicator.
- Replace native program result checking in PowerShell.

**Design principle:** use `set -e` as an optional supporting layer, while business decision points, data mutations, and expected failure handling must have **explicit check branches**.

## 3. Table of Cases Where Bash *Does Not* Apply `errexit` as Beginners Expect

This is the most important part of the lesson. When a command fails, Bash usually **does not exit under `set -e`** if the command's status is being used as a **control-flow condition**, or if the command sits in an exempt position.

| Construct | Example | Why It Does Not Stop on Non-Zero Status |
| --- | --- | --- |
| Condition of `if` or `elif` | `if grep -q x file; then ...; fi` | The status is being used to choose a branch. |
| Condition of `while` or `until` | `while read -r line; do ...; done` | A false result is normally how the loop terminates. |
| **Non-final** command in an `&&` / `||` list | `false && echo skipped` | Commands before `&&`/`||` participate in short-circuiting. |
| Command whose status is negated with `!` | `if ! command; then ...; fi` | `!` inverts status; `errexit` does not treat the negated part like a normal simple command. |
| **Non-final** pipeline component | `false \| cat` | Default pipeline status follows the last command unless `pipefail` is enabled. |
| Function or compound command called in an exempt position | `if my_function; then ...; fi` | Ignoring `errexit` can apply **throughout the entire body** of the function/compound command. |

The rule in the last rows is especially surprising. **Having `set -e` inside a function does not guarantee it will exit immediately** if the function call itself sits inside a condition where `errexit` is disabled.

### 3.1. Purpose of the Exemptions

The `if`, `while`, `&&`, and `||` constructs are designed to **test statuses**. If Bash always exited immediately whenever a condition returned false, you could never write `if test -f file; then ... else ... fi` or a `while read` loop as intended.

Thus, this is a **language rule**, not Bash "accidentally missing an error." Problems arise when authors **use non-zero codes as critical error signals**, yet inadvertently place the command in a position where `set -e` no longer guards it.

## 4. `if`, `while`, `until`: Checking Expected Situations

File checks should be written as a **condition**, not as a standalone command that `set -e` treats as a fatal error.

```bash
if [[ -f $input_file ]]; then
  printf 'Regular file: %s\n' "$input_file"
else
  printf 'File khong ton tai hoac khong phai regular file\n' >&2
  exit 2
fi
```

In Bash, `[[ ... ]]` returns `0` when true and usually `1` when false. Under `set -e`, `[[ -f $input_file ]]` standing alone on a line can stop the script if the condition is false, before you can print a specific message.

### 4.1. Checking Inside a `while` Loop

```bash
while IFS= read -r line; do
  printf 'Line: %s\n' "$line"
done < "$input_file"
```

When `read` hits EOF, it returns a non-zero status. That is how `while` **terminates normally**, not a reason for `set -e` to halt the entire script.

If the file **lacks a trailing newline on the last line**, `read` can still assign the final data segment to the variable while returning false because no delimiter was seen. In that case you can use:

```bash
while IFS= read -r line || [[ -n $line ]]; do
  printf 'Line: %s\n' "$line"
done < "$input_file"
```

This handles an unterminated final line in common text scenarios. It is **not** a general byte-stream parser, and I/O read errors themselves still need consideration if data integrity is critical.

### 4.2. `grep`: Not Found Differs from Unreadable File

Suppose you need to check whether a log contains the literal string `ERROR`:

```bash
if grep -Fq -- 'ERROR' "$log_file"; then
  printf 'Log co chuoi ERROR\n'
else
  grep_status=$?
  case $grep_status in
    1)
      printf 'Khong tim thay ERROR\n'
      ;;
    *)
      printf 'Khong kiem tra duoc log (grep=%s)\n' "$grep_status" >&2
      exit "$grep_status"
      ;;
  esac
fi
```

In the example:

- `-F` performs literal search, not treating `ERROR` as a regex.
- `-q` suppresses printing matched lines; the program returns status.
- `--` prevents subsequent arguments from being parsed as options if the `grep` build supports it.
- Code `1` is treated as **no results**, not automatically as a broken script.
- Other codes are handled separately; exact details depend on the `grep` implementation.

`grep -q` on some implementations can return `0` as soon as a match is found, even if errors occur elsewhere while reading data. If a task requires **detecting every read error and verifying completeness**, design stricter checks instead of relying on `-q`.

### 4.3. Arithmetic Expressions Can Return Code `1` Even When Math Succeeds

In Bash, `(( expression ))` returns status **`0` if the expression evaluates to non-zero** and **`1` if the expression evaluates to 0**. This is how the shell converts *numeric values* into *true/false*, not necessarily a calculation failure.

```bash
bash -c '
  set -e
  counter=0
  ((counter++))
  printf "counter=%s\n" "$counter"
'
```

`counter++` increments the variable from `0` to `1`, yet **the value of the expression is the old value `0`**, so `((counter++))` returns status `1`. In this standalone command context, `set -e` can terminate the child Bash **before** the `printf` line.

If your goal is simply to increment a variable without using the result as a condition, you can write:

```bash
counter=$((counter + 1))
```

This is an **assignment**, usually returning status `0` when performed successfully. `((++counter))` also returns status based on the **post-increment value**, so it normally succeeds for counters going up from `0`, though it still does not solve arbitrary expressions that can evaluate to `0`. If you **deliberately** use arithmetic as a test, place the expression inside `if (( ... )); then` to handle a false outcome as a normal branch.

## 5. Pitfalls of `&&` and `||`

These two operators depend on **command status**:

- `A && B`: run `B` only when `A` succeeds.
- `A || B`: run `B` only when `A` fails.

They are very useful, yet should not be viewed as a general-purpose error-handling mechanism.

### 5.1. A Command Before `&&`/`||` Can Fail Without Exiting

```bash
bash -c '
  set -e
  false && printf "not executed\n"
  printf "still running\n"
'
```

`false` is in the test position deciding whether to run the right side of `&&`, so Bash can still print `still running`. This **does not** contradict `set -e`; it is an exempt case.

Similarly:

```bash
bash -c '
  set -e
  false || printf "fallback\n"
  printf "continue\n"
'
```

The `false` command does not stop the script; `printf "fallback"` runs because of the `||` branch.

**Note:** for commands at the **end** of an `&&`/`||` list, if they fail they can still trigger `errexit`, depending on the enclosing context. Do not apply "having `&&` or `||` completely disables `set -e`" to every position.

### 5.2. Why `A && B || C` Is Not Exactly Like `if/else`

Example:

```bash
test_condition && do_work || recover
```

If `test_condition` succeeds **but `do_work` fails**, `recover` still runs. Therefore, `C` does not necessarily mean "condition A was false"; it can be the branch taken when **B failed**.

Clearer version:

```bash
if test_condition; then
  if do_work; then
    printf 'Work completed\n'
  else
    rc=$?
    printf 'Work failed: %s\n' "$rc" >&2
    exit "$rc"
  fi
else
  printf 'Condition false\n'
fi
```

`test_condition` and `do_work` here are **placeholders** for real commands. Separating branches clarifies the meaning of each status and prevents unintended recovery or overwriting data.

### 5.3. `!` Loses the Original Exit Code If Misused

In Bash:

```bash
if ! false; then
  status=$?
  printf 'Status in negated branch: %s\n' "$status"
fi
```

This prints `0`, because `$?` is the status of the expression **inverted by `!`**, **not `false`'s original code `1`**.

When you need the **original error code**, write:

```bash
if some_command; then
  printf 'Success\n'
else
  status=$?
  printf 'Original status: %s\n' "$status" >&2
fi
```

Use `!` when you only need a true/false condition; use the `else` branch to **capture the exact failing status code**.

## 6. Pipelines: `set -e` Misses Upstream Errors If Overall Status Is Still `0`

This is one of the issues that most often causes false CI results.

```bash
bash -c '
  set -e
  false | cat
  printf "pipeline appears successful\n"
'
```

Bash defaults to using the **last command's** status as the pipeline's status. `false` returns `1`, `cat` still reads stdin to EOF and can return `0`, so the pipeline is considered successful and Bash continues.

### 6.1. `pipefail` Changes How Pipeline Status Is Computed

In Bash:

```bash
bash -c '
  set -e
  set -o pipefail
  false | cat
  printf "unreachable with pipefail\n"
'
```

With `pipefail`, pipeline status is the **non-zero code of the rightmost failing component**, or `0` if every component succeeds. In the example, the pipeline status is `1`, and the child Bash stops before the final `printf` line.

**`pipefail` is not part of basic POSIX `sh`.** Do not put `set -o pipefail` into a script claiming compatibility across every `/bin/sh` without checking the actual shell.

### 6.2. Pipelines Inside `if` Conditions Are Still Not Stopped by `errexit`

```bash
(
  set -e
  set -o pipefail

  if false | cat; then
    printf 'Pipeline success\n'
  else
    status=$?
    printf 'Pipeline failed: %s\n' "$status"
  fi

  printf 'Can xu ly tiep sau khi da kiem tra\n'
)
```

Even though `pipefail` makes the aggregate status `1`, the **pipeline is in the test position of `if`**; `set -e` does not stop there on its own. The `else` branch is where the author must decide to **retry, ignore, or exit**.

This is usually an advantage: the error is **deliberately handled** instead of silently killing the process.

### 6.3. Checking Both the Source Program and `tee`

For a build step in Bash:

```bash
(
  set +e

  bash -c 'printf "Building\n"; exit 7' | tee /dev/null
  statuses=( "${PIPESTATUS[@]}" )

  printf 'Producer: %s\n' "${statuses[0]}"
  printf 'tee: %s\n' "${statuses[1]}"

  if (( statuses[0] != 0 || statuses[1] != 0 )); then
    printf 'Build hoac ghi log loi\n' >&2
    exit 1
  fi
)
```

Why is **`statuses=( "${PIPESTATUS[@]}" )` needed right after the pipeline**?

- Bash maintains the special array `PIPESTATUS` holding each component's status from the **just-finished foreground pipeline**.
- Another command or assignment can change `PIPESTATUS`, so copy it **before `printf` or other checks run**.
- `tee=0` **does not prove** the producer succeeded. Writing logs and succeeding at the build are **two independent conditions**.

`PIPESTATUS` is a Bash feature and cannot be used in POSIX `sh`. In workflows needing only an aggregate outcome, `set -o pipefail` suffices; when accurate reporting per component is required, preserve individual statuses.

### 6.4. `pipefail` and Unintended `SIGPIPE` Errors

Consider:

```bash
printf 'a\nb\nc\n' | head -n 1
```

`head` only needs the first line and may close the pipe before upstream finishes. If upstream keeps writing, it can receive **`SIGPIPE`** or a **broken pipe** error. With small data like this example, upstream may finish writing before `head` closes, so an error is **not guaranteed**.

When `pipefail` is enabled, a pipeline with a downstream command intentionally reading only partially (like `head -n 1`) can report a non-zero status even though grabbing the first line was the desired goal. Hence, **do not interpret every non-zero pipeline status as the same kind of error**. Choose checking structures suited to early consumption.

## 7. Bash Functions: When `errexit` Is Ignored Throughout the Function Body

This is a subtle yet very important pitfall.

### 7.1. Function Called as a Simple Command

```bash
bash -c '
  set -e

  work() {
    printf "start\n"
    false
    printf "done\n"
  }

  work
  printf "after work\n"
'
```

Because `work` is invoked in a normal simple-command position, `false` can cause the child Bash to exit **before** `done` and `after work`.

### 7.2. Same Function Called Inside an `if` Condition

```bash
bash -c '
  set -e

  work() {
    printf "start\n"
    false
    printf "done\n"
  }

  if work; then
    printf "work reported success\n"
  else
    printf "work reported failure\n"
  fi
'
```

Surprising output: Bash can print **`start`**, **`done`**, and **`work reported success`**. Why:

1. The call `work` is the condition of `if`.
2. In this case where Bash disables `errexit` for the call, commands **inside the function body** are not automatically halted by `set -e` as in the previous example.
3. `false` fails, yet `printf "done"` continues and succeeds.
4. Without an explicit `return`, the function's status is usually that of the **last command**, which is `0`.

**Consequence:** "wrapping a function in `if` to handle its error" can change how the function's body executes, allowing internal failures to be masked by a subsequent succeeding command.

### 7.3. Writing Functions with an Explicit Return Contract

If an inner step **must** succeed, check it right at that step:

```bash
run_step() {
  local input_file=$1

  if ! [[ -r $input_file ]]; then
    printf 'File khong doc duoc: %s\n' "$input_file" >&2
    return 2
  fi

  if grep -Fq -- 'READY' "$input_file"; then
    printf 'Ready\n'
  else
    local grep_status=$?
    case $grep_status in
      1)
        printf 'Chua co READY\n' >&2
        return 3
        ;;
      *)
        printf 'Grep error: %s\n' "$grep_status" >&2
        return "$grep_status"
        ;;
    esac
  fi

  return 0
}

if run_step "$input_file"; then
  printf 'Input passed\n'
else
  status=$?
  printf 'Input failed with status %s\n' "$status" >&2
  exit "$status"
fi
```

This function can be called **inside or outside an `if` condition** while preserving its core semantics, because critical steps self-check and `return` when unable to continue.

Here `if ! [[ -r $input_file ]]` only needs a Boolean result so using `!` loses no critical info; for `grep`, code `1` and non-`1` errors must be distinguished, so **`else` captures `$?`**.

## 8. Command Substitution: Errors Easily Get Lost Inside `$(...)`

Command substitution captures the stdout of a command or group into a string:

```bash
value=$(some_command)
```

It is very convenient, yet has **two layers of status**: the commands executed **inside the substitution** and the **outer variable assignment**.

### 8.1. Bash Often Clears `errexit` Inside Command Substitution

In many default Bash configurations (without POSIX mode or `inherit_errexit`), Bash **clears the `-e` option in the command substitution environment**. Thus:

```bash
bash -c '
  set -e
  value=$(false; printf "fallback\n")
  printf "Captured: [%s]\n" "$value"
'
```

The child Bash can print **`Captured: [fallback]`**: `false` failed inside the substitution, yet `printf` succeeded and was the last command, so the outer assignment has status `0`.

This does not mean **every** assignment with command substitution returns `0`. If the last command in the substitution returns non-zero, a plain assignment like `value=$(false)` usually has a non-zero status and can make `set -e` exit.

### 8.2. `inherit_errexit` and Bash POSIX Mode

Bash 4.4 and later provide the option:

```bash
shopt -s inherit_errexit
```

It causes command substitutions to inherit `errexit` state in applicable contexts. Bash running in POSIX mode also has related inheritance rules. **This option does not exist in every Bash version**, and it **does not remove** the exemptions for `if`, `&&`, `||`, `!`, or other contexts.

Therefore, portable scripts should not rely entirely on this detail. **Explicitly check the status** of critical steps.

### 8.3. `local`, `export`, and `readonly` Can Mask Substitution Status

A classic bug inside functions:

```bash
get_value() {
  local value=$(false)
  printf 'Value: [%s]\n' "$value"
}
```

`local` is a **builtin with its own status**. `local value=$(false)` can return `0` because the variable declaration succeeded, **masking `false`'s error**. Similarly, combining command substitution into an `export` or `readonly` call can let the builtin's status override the child command's status.

To check accurately:

```bash
get_value() {
  local value

  if value=$(some_command); then
    printf 'Value: [%s]\n' "$value"
  else
    local status=$?
    printf 'some_command failed: %s\n' "$status" >&2
    return "$status"
  fi
}
```

Declare the variable **separately**, then perform the **assignment to check**. Use an `if` branch to handle failure proactively; do not rely on `set -e` to "guess" status from a compound declaration-assignment.

### 8.4. Command Substitution Does Not Preserve All Output Bytes

Besides exit code, command substitution **strips trailing newlines** from stdout, and Bash string variables cannot store NUL bytes. Therefore, never use `files=$(find . -print0)` to keep a NUL-delimited pathname list. That is a **data-integrity bug**, even if every command returns `0`.

When you need a list of filenames, use `find -exec`, NUL-aware pipelines, or appropriate arrays/read loops; do not let input processing depend on an assignment that broke record boundaries.

## 9. Process Substitution and Background Processes: Do Not Rely Only on `set -e`

Bash offers process substitution:

```bash
while IFS= read -r line; do
  printf 'Line: %s\n' "$line"
done < <(some_producer)
```

This keeps the `while` loop in the current shell in suitable cases, yet the status of **`some_producer` running inside process substitution** does not automatically become the loop's status. `set -e` in the calling shell is **not a reliable mechanism** for collecting producer errors hidden behind `<(...)`.

If the source can fail and receiving complete data matters, consider a **pipeline combined with `pipefail`**, an explicitly managed temporary file/stream, or process APIs that collect the producer's status separately.

### 9.1. Background Commands `&` Do Not Report Errors to the Next Statement

```bash
bash -c 'exit 7' &
pid=$!

printf 'Launched PID: %s\n' "$pid"
```

Launching a background command successfully **does not mean the child process will succeed**. To get its actual status, use `wait`:

```bash
if wait "$pid"; then
  printf 'Background job succeeded\n'
else
  status=$?
  printf 'Background job failed: %s\n' "$status" >&2
fi
```

`wait` can return the child's failure code or another code due to scheduling, signals, or an invalid PID. **Explicitly check `wait`** before declaring the work complete. Running `wait "$pid"` as a bare command under `set -e` may cause Bash to exit before you capture and interpret the status.

### 9.2. Variant with Multiple Parallel Jobs

When running multiple background jobs, each job has its own PID and outcome. `set -e` does not provide a job status table automatically. Manage the list of PIDs, call checked `wait` for each PID, and define a policy:

- If one job fails, cancel remaining jobs?
- Wait for all jobs to finish to release resources?
- Preserve individual job exit codes or only an aggregate code?
- Delete incomplete output artifacts after a failure?

Avoid writing bare `wait` in critical scripts and assuming every job succeeded.

## 10. `set -e`, `set -u`, `pipefail`, and `ERR trap` Are Not One Single Feature

A commonly seen line in Bash:

```bash
set -euo pipefail
```

It combines **three distinct mechanisms**:

| Setting | Primary Effect | Limitation |
| --- | --- | --- |
| `set -e` | Exits on non-exempt command failures. | Has syntax, function, and substitution exemptions. |
| `set -u` (*nounset*) | Certain references to unset variables become shell errors. | Does not validate values or catch empty strings. |
| `set -o pipefail` | Pipeline reflects errors in non-final components. | Does not show all component codes if reading only `$?`. |

These settings can assist scripts, yet also require controlling values **permitted to be absent**. For optional environment variables, for example, you can use:

```bash
mode=${APP_MODE:-test}
```

`:-` uses the default value when the variable is unset **or empty**. If you need to distinguish the two cases, use an appropriate expression/check rather than inferring from `set -u`.

### 10.1. `trap ERR` for Logging, Not Replacing Handling Branches

In Bash:

```bash
bash -c '
  set -e
  trap '\''printf "ERR on line %s, status=%s\n" "$LINENO" "$?" >&2'\'' ERR
  false
'
```

The `ERR` trap can fire when a command fails in an applicable position. However, **exemptions for the `ERR` trap closely mirror `errexit`**: it is not a hook invoked for every non-zero status.

When you want to propagate the `ERR` trap into functions, command substitutions, and subshells in appropriate Bash contexts, there is `set -E` (*errtrace*); yet even then syntactic limitations and exemptions remain. Do not use traps as an automatic state-recovery mechanism for all business errors.

**Do not rely solely on traps for resource cleanup:** certain signals and conditions like `SIGKILL` or sudden power loss prevent the shell from running cleanup. For temporary files and FDs, design around cases where traps cannot run.

### 10.2. `trap EXIT` and Preserving the Exit Code

A cleanup handler running after a failure must not **accidentally overwrite** the failure status the caller needs to see. In scripts with complex cleanup, **save the status first**, clean up resources, then decide which status to return per policy. If cleanup itself fails, also decide whether to report a new error or keep the original error.

Bash skeleton example (architectural only):

```bash
cleanup() {
  local original_status=$?

  if [[ -n ${temp_file:-} && -f $temp_file ]]; then
    rm -f -- "$temp_file" || {
      printf 'Cleanup failed: %s\n' "$temp_file" >&2
    }
  fi

  return "$original_status"
}

trap cleanup EXIT
```

`temp_file` must be created/verified reliably before use; **do not pass arbitrary user paths to `rm -f`**. In Bash, returning from the trap handler in this example is kept for diagnostic clarity, yet **do not treat this as a universal way to override or guarantee the exit status of every script**. When explicit exit policy is required, calling `exit "$status"` along the main execution path is preferable.

## 11. When Must You Check Explicitly Instead of Leaving It to `set -e`?

Place check logic at **every decision point**:

| Situation | Why `set -e` Is Not Enough | Handling Pattern |
| --- | --- | --- |
| `grep`/`test` yields no match | Non-zero can be a normal branch. | `if ...; then ... else ... fi`, classify status. |
| Command returns multiple meaningful error codes | Need retry/abort depending on specific code. | Save `$?`, use `case`. |
| Multi-stage pipeline | Default sees only last command's status. | `pipefail`, `PIPESTATUS` right after pipeline. |
| Function called inside `if`/`&&` | Errors inside function body may not halt. | Check each required step and `return` explicitly. |
| `$(...)` capturing stdout | `-e` may not be inherited; `local` masks errors. | Separate declaration, `if value=$(command); then ...`. |
| Process substitution `<(...)` | Producer errors are not reflected directly on the loop. | Design separate status collection. |
| Background jobs | Launching a job does not reflect completion. | `wait "$pid"` and check status. |
| Path/file before writing | Exit code alone does not verify target, permissions, or content. | Validate input, scope, file type, and API usage. |
| Logging with `tee` | Logging succeeds while producer fails. | Check both producer and `tee`. |
| Retry / transient failure | Should not exit immediately if contract allows retries. | Loop structure with bounded attempts. |
| Deleting/moving/replacing data | Must preserve data integrity and clean up. | Staging, verify outcome, decide rollback. |
| Native programs in PowerShell | `set -e` is Bash syntax and does not control PowerShell. | `$LASTEXITCODE`, cmdlet errors/exceptions. |

### 11.1. Error Checking with `if command; then ... else ...`

This is the fundamental pattern, minimally dependent on `errexit`:

```bash
if some_program --input "$file"; then
  printf 'Success\n'
else
  status=$?
  printf 'Program failed: %s\n' "$status" >&2
  exit "$status"
fi
```

`some_program` is only a placeholder, and `--input` is valid only if the real CLI supports it. Paths are quoted to stay a **single argument**. For names starting with `-`, apply **option-injection prevention** suited to the program's interface, not just quoting.

### 11.2. Retrying with an Explicit Limit

Suppose a program can fail transiently; try at most three times:

```bash
attempt=1
max_attempts=3

while (( attempt <= max_attempts )); do
  if some_program --check; then
    printf 'Success at attempt %s\n' "$attempt"
    break
  else
    status=$?
    printf 'Attempt %s failed: %s\n' "$attempt" "$status" >&2
  fi

  if (( attempt == max_attempts )); then
    printf 'Giving up after %s attempts\n' "$attempt" >&2
    exit "$status"
  fi

  attempt=$((attempt + 1))
done
```

The snippet above demonstrates **how to structure the check**, without filtering which errors are retryable. In real systems, never blindly retry permanent errors (such as bad arguments, insufficient permissions, or non-idempotent mutations). Choose retryable codes, time budgets, backoff, and idempotency policies per the API.

### 11.3. Do Not Let Logging Overwrite the Status to Report

Wrong:

```bash
some_program
printf 'Finished\n'
status=$?
```

`status` here is `printf`'s status, not `some_program`'s. Right:

```bash
if some_program; then
  status=0
else
  status=$?
fi

printf 'Program status: %s\n' "$status"
exit "$status"
```

When using `set -e`, do not place a potentially failing command standalone and expect the subsequent `$?`-saving line to always run; use `if`/`else` right at the call.

## 12. Real-World Scenario: Checking and Classifying Before Deployment

A script must verify whether a config file exists and contains the literal string `READY` before invoking a deployment step. Business decisions:

- Missing or unreadable file: **stop**, do not deploy.
- Readable file lacking `READY`: **do not deploy**, return a specific code.
- `grep` hits an I/O error: **stop**, report appropriate code.
- `READY` present: allow proceeding.
- Deploy command fails: **return the target command's code**.

Bash example illustrating the checks; **`deploy_tool` is a placeholder name** and must not be run unless replaced with a known real executable:

```bash
#!/usr/bin/env bash
set -u
set -o pipefail

if (( $# != 1 )); then
  printf 'Usage: %s <config-file>\n' "$0" >&2
  exit 2
fi

config_file=$1

if [[ ! -f $config_file || ! -r $config_file ]]; then
  printf 'Config missing or unreadable: %s\n' "$config_file" >&2
  exit 2
fi

if grep -Fq -- 'READY' "$config_file"; then
  printf 'Config is ready\n'
else
  status=$?
  case $status in
    1)
      printf 'Config not ready\n' >&2
      exit 3
      ;;
    *)
      printf 'Cannot inspect config (grep=%s)\n' "$status" >&2
      exit "$status"
      ;;
  esac
fi

if deploy_tool --config "$config_file"; then
  printf 'Deployment succeeded\n'
else
  status=$?
  printf 'Deployment failed: %s\n' "$status" >&2
  exit "$status"
fi
```

This example **does not enable `set -e`** to show that explicit checks alone establish a clear error contract. You can also enable `-e` in suitable scripts, but **never delete the check branches** thinking behavior stays identical.

Real deployment scripts must also verify executable paths, permissions, non-repeatable operations, and safety conditions. Checking a file before use does not completely prevent **time-of-check to time-of-use (TOCTOU)**: file contents can change after the check. For critical deployments, use snapshots/versions/hashes, transactions, or proper APIs to ensure the exact validated input is consumed.

## 13. Comparing Bash, POSIX `sh`, PowerShell, and CMD

`set -e` is an option in many Bourne-style shells, yet details and edge cases can **differ across shells and versions**. Do not mechanically port a Bash solution using `[[ ... ]]`, arrays, `PIPESTATUS`, or `pipefail` to POSIX `sh`.

| Environment | How Errors Are Represented | How to Check |
| --- | --- | --- |
| Bash | `$?` codes, `errexit`, pipelines, `PIPESTATUS`. | `if command; then ... else status=$?; fi`; `set -o pipefail` when appropriate. |
| POSIX `sh` | Exit status and `set -e` with standardized rules, still differing across implementations. | `if`, `case`, `wait`, checking `$?`; do not assume `PIPESTATUS` or `pipefail`. |
| PowerShell | Cmdlets have terminating/non-terminating errors; native programs have exit codes. | `try/catch` with `-ErrorAction Stop` when appropriate; `$LASTEXITCODE` for native. |
| Windows CMD | `ERRORLEVEL` and process exit codes. | `if errorlevel N`, `%ERRORLEVEL%`, `&&`, `||` with CMD semantics. |

### 13.1. PowerShell: Cmdlet Errors Differ from Native Program Errors

In PowerShell, cmdlet error-handling example:

```powershell
try {
    $item = Get-Item -LiteralPath '.\missing-file.txt' -ErrorAction Stop
    "Found: $($item.FullName)"
}
catch {
    Write-Error "Cannot read item: $($_.Exception.Message)"
}
```

`-ErrorAction Stop` turns the cmdlet's applicable non-terminating error into a terminating error so `catch` can handle it. **`$ErrorActionPreference = 'Stop'`** can affect PowerShell errors, yet you should not assume it handles every non-zero exit code of native applications identically to exceptions, especially between Windows PowerShell 5.1 and PowerShell 7.x versions.

Example capturing a native application's code **on Windows**:

```powershell
& cmd.exe /d /c 'exit /b 7'
$nativeCode = $LASTEXITCODE

if ($nativeCode -ne 0) {
    Write-Error "Native program failed: $nativeCode"
}
```

For native applications:

- Save **`$LASTEXITCODE` right after the call** if you need the exact numeric code.
- `$?` is the success status of a PowerShell command/pipeline, usually Boolean, **not an integer exit code**.
- If the caller must receive the exact numeric code, explicitly `exit $nativeCode` per the script contract.
- Some newer PowerShell versions have mechanisms around `$PSNativeCommandUseErrorActionPreference`; verify version and configuration before relying on it.

### 13.2. CMD: `if errorlevel` Is a Threshold Comparison

In Command Prompt:

```bat
@echo off
cmd /d /c exit /b 7

if errorlevel 1 (
    echo Child failed 1>&2
    exit /b 1
)

echo Child succeeded
```

`if errorlevel 1` means the current status is **greater than or equal to 1**, not "strictly equal to 1." Thus in the example where the child returns `7`, the error branch runs.

When you need to preserve the original code in batch:

```bat
@echo off
cmd /d /c exit /b 7
set "RC=%ERRORLEVEL%"

if not "%RC%"=="0" (
    echo Exit status: %RC% 1>&2
    exit /b %RC%
)
```

Because CMD has the rule of **early `%VAR%` expansion inside parenthesized blocks**, save the status in the right place and avoid intervening statements that alter `ERRORLEVEL`. If you need updated variable values inside a block, delayed expansion has its own rules and affects data containing `!`.

Bash's `set -e` **cannot be used directly** in CMD or PowerShell. Despite sharing the term "exit code," the syntax governing when to check and halt execution differs.

## 14. Security, Consistency, and Error Observability

A script that "fails fast" is not automatically a safe script:

1. **Validate inputs before calling external programs.** Check argument count, data types, path boundaries, and permissions. `set -e` does not check these.
2. **Quote path/argument variables properly in Bash.** Use `"$file"`, `"$@"`, or Bash arrays; avoid unintended word splitting and globbing.
3. **Never construct command strings and pass them to `eval`/`sh -c` from untrusted input.** An accurate exit status does not undo command injection that already happened.
4. **Do not trust isolated logs.** `tee` can return success even if the producer failed; stderr can hold warnings that did not change status.
5. **For partially written data, have a rollback/recovery strategy.** `set -e` does not automatically roll back files, database rows, or deployments.
6. **Use reliable temporary files and controlled cleanup.** Never delete arbitrary user paths in traps; guard against symlinks and race conditions.
7. **Do not print secrets for diagnostics.** Log status and step names instead of dumping all environment variables or tokens.
8. **When running in CI, identify which shell the runner uses.** `bash -e`, `bash -eo pipefail`, `sh -e`, `pwsh`, and `cmd` behave differently.
9. **Do not treat "missing data" as success merely because of code `0`.** A program can write an empty file and still return `0`; check the output contract separately.
10. **Classify errors based on the tool's interface.** Code `1` from `grep` means "no match" in common usage, whereas code `1` from another application may be a fatal error.

## 15. Diagnostic Workflow When `set -e` "Doesn't Work"

When a Bash script keeps running after an error or exits unexpectedly:

1. **Verify the exact shell and version.** Is the script running under Bash or actually via `/bin/sh`, PowerShell, or another CI runner?
2. **Verify whether `-e` is enabled at that point.** Check whether earlier code ran `set +e` or launched a child shell.
3. **Trace the syntactic position of the failing command.** Is it in `if`, `while`, `until`, before `&&`/`||`, after `!`, or a non-final pipeline component?
4. **If inside a function, check how the function was called.** Was the call inside an `if` condition or an `&&`/`||` list?
5. **If inside `$(...)`, check the last command's status and assignment form.** Is `local`/`export` masking the status, or is Bash not inheriting `errexit`?
6. **If inside a pipe, check `pipefail` and each stage.** Save `PIPESTATUS` right after the pipeline if detail is needed.
7. **If inside background/process substitution, locate where the producer status is collected.** Is there a `wait "$pid"`?
8. **Distinguish expected errors from critical errors.** `grep` not matching, `read` hitting EOF, or `test` evaluating false can be normal branches.
9. **Save the code before printing or running other commands.** An `echo`, `printf`, or new assignment can change `$?`/`PIPESTATUS`.
10. **Minimize the reproducer in a child Bash.** Use `false`, `true`, `bash -c 'exit 7'` instead of file-modifying/deleting operations.
11. **Check both output results and resource state.** Status `0` alone does not prove log files are complete, target files are valid, or cleanup finished.

## 16. Practice Exercises

### Exercise A — `set -e` in a Simple Command vs. `if`

Compare two child Bash calls:

```bash
bash -c 'set -e; false; printf "A: after\n"'
bash -c 'set -e; if false; then :; fi; printf "B: after\n"'
```

Predict which child Bash prints `after`, why, and each child Bash's exit status. Do not infer status from the fact that the parent shell can still run the next line.

### Exercise B — `&&`, `||`, and `!`

```bash
bash -c 'set -e; false && printf "skip\n"; printf "continue\n"'
bash -c 'set -e; false || printf "fallback\n"; printf "continue\n"'
```

Explain why `false` does not stop immediately in either example. Then write an `if/else` pattern that captures the original failure status **without** using `if ! command; then status=$?`.

### Exercise C — Pipelines, `pipefail`, and `PIPESTATUS`

```bash
bash -c 'set -e; false | cat; printf "without pipefail\n"'
bash -c 'set -e; set -o pipefail; false | cat; printf "with pipefail\n"'
```

Predict which lines appear. Also write an example under `set +e` using `statuses=( "${PIPESTATUS[@]}" )` right after the pipeline to capture both `false` and `cat` codes.

### Exercise D — Function Behavior Changing Inside `if`

```bash
bash -c '
  set -e
  run() {
    printf "first\n"
    false
    printf "last\n"
  }
  if run; then printf "success branch\n"; fi
'
```

Predict the output. Explain why the same function can stop midway when called standalone yet run to completion when used as a condition. Fix `run` using **explicit checking and `return`** at `false`.

### Exercise E — Command Substitution and `local`

Compare:

```bash
bash -c 'set -e; value=$(false; printf "ok"); printf "[%s]\n" "$value"'
```

with a function declaring a variable:

```bash
f() {
  local value=$(false)
  printf 'Value: [%s]\n' "$value"
}
```

Why can both constructs mask errors? Rewrite the function with a separate `local value` and `if value=$(some_command); then ... else status=$?; ... fi`. If Bash supports `inherit_errexit`, explain which issue that option addresses and which issues **still require manual checks**.

### Exercise F — `grep` with Three Meaningful Statuses

A script checks `grep -Fq -- 'READY' "$file"`. Describe the action when:

- Status `0`: target string found.
- Status `1`: target string not found.
- Status other than `0` and `1`: error or other condition per program.

Write an `if/else` + `case` classification before invoking any side-effectful step. Why would relying on `set -e` to exit on every status `1` lose the "not ready yet" semantics?

### Exercise G — Background Processes

```bash
bash -c 'exit 7' &
pid=$!
```

Add `if wait "$pid"; then ... else status=$?; ... fi`. Why are launching a background process successfully and the job finishing successfully two different statuses? If there are multiple PIDs, what policy is needed to collect and aggregate failures?

### Exercise H — PowerShell and CMD

In PowerShell, distinguish a cmdlet's `-ErrorAction Stop` from a native program's `$LASTEXITCODE`. In CMD, explain why `if errorlevel 1` is true when the exit code is `7` and why `%ERRORLEVEL%` expansion inside parenthesized blocks requires attention.

### Exercise I — Designing CI with Logs Without Losing Errors

A Bash CI script contains:

```bash
build-tool 2>&1 | tee build.log
printf 'Build finished\n'
```

Identify at least **three potential bugs**: producer status can be masked by `tee`, `tee` itself can fail to write the log, and `Build finished` can create a false impression of success. Propose two solutions: using `set -o pipefail` to catch the combined status, or saving `PIPESTATUS` to separate producer/`tee` statuses. Note that `build-tool` is only a placeholder and `build.log` will be overwritten if actually tested.

**Target outcome:** learners understand that `set -e` **is not a catch-all error handler**, accurately recognize exempt contexts, avoid masking codes in functions/command substitutions/pipelines, and proactively design `if`/`case`/`wait`/`PIPESTATUS` checks for critical operations. As a result, Bash, PowerShell, and CMD scripts accurately reflect errors, avoid unintended data corruption, and are easy to diagnose in automation.
