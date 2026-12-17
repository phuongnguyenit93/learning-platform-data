# Pipeline Exit Status and the `pipefail` Option

A pipeline like `generate-report | filter | save` looks clean: data flows from one program to the next without creating intermediate files. Yet if `generate-report` fails, `filter` receives incomplete data, and `save` still reports success, **is the pipeline considered successful?** Under default Bash behavior, the answer can be **yes**, because a pipeline's exit status normally comes from the **last command**. That is why the `pipefail` option is especially important in automation scripts.

This lesson belongs to the **Pipelines and Command Chaining** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. We will explore pipeline exit status, how to enable and inspect `pipefail`, how to read `PIPESTATUS`, the impact of `&&`/`||` and `set -e`, cases involving `grep`, `head`, `tee`, and `SIGPIPE`, and contrast Bash, POSIX `sh`, PowerShell, and Command Prompt so you can write **safe, verifiable** CI/CD scripts.

> **Principle:** When a job's success depends on **all steps** in a pipeline, never inspect only the default exit code of the last command. Use mechanisms that surface component failures and handle errors intentionally.

## 1. What Is a Pipeline and How Does Each Step Have Its Own Status?

In Unix shells, the `|` symbol normally connects **stdout** of one command to **stdin** of the next:

```bash
printf 'apple\nbanana\navocado\n' | grep '^a' | sort
```

Result:

```text
apple
avocado
```

Diagram:

```text
printf              grep                 sort
  |                  |                     |
  +--- stdout ------>+--- stdout --------->+---> terminal
       stdin              stdin
    [exit ?]            [exit ?]           [exit ?]
```

Each process/command in the pipeline can have its **own exit code**. In Bash, exit code `0` normally indicates success, while non-zero values indicate an error or a specific condition defined by the program.

For example, `grep` follows a common convention:

- `0`: at least one matching line found.
- `1`: no lines matched (sometimes a normal outcome).
- `2` or another code depending on system/version: a processing error occurred.

Crucially, **a non-zero code does not always mean "system failure"**. The shell merely forwards a status value; the script must understand the emitting program's contract.

### 1.1. Stderr does not automatically enter the pipeline

```bash
bash -c '
  printf "apple\nbanana\n"
  printf "WARNING: sample diagnostic\n" >&2
' | grep apple
```

`grep` receives the child Bash's stdout, not its stderr by default. The warning line typically still appears on the terminal. Conversely, intentionally merging stderr with `2>&1` lets `grep` read diagnostics as data, yet **merging streams does not change the underlying definition of pipeline exit status**.

## 2. Default Bash: Pipeline Status Is the Last Command's Status

Run:

```bash
false | true
printf 'pipeline status: %s\n' "$?"
```

In default Bash (with `pipefail` off), pipeline status is normally `0` because the final `true` succeeds, even though the first `false` failed.

An example with a message:

```bash
bash -c 'printf "ERROR: source failed\n" >&2; exit 7' | cat
printf 'pipeline status: %s\n' "$?"
```

Illustrative output:

```text
ERROR: source failed
pipeline status: 0
```

Explanation:

1. The left child Bash prints an error to stderr and exits with code `7`.
2. `cat` on the right simply reads stdin, hits EOF, and exits successfully.
3. The parent Bash takes the status of the **last command** (`cat`), so `$?` equals `0`.

**Never conclude** "the data source succeeded" from `$?=0` on a default pipeline alone.

### 2.1. `$?` reflects only the most recently completed status

```bash
false | true
status=$?
printf 'saved status: %s\n' "$status"
```

Assign `status=$?` **immediately after the pipeline** to preserve the status. If you run another command first and read `$?` afterward, you get the new command's status rather than the pipeline's.

### 2.2. Three commands with three different exit codes

Suppose a pipeline:

```text
command-A | command-B | command-C

A exit = 8
B exit = 3
C exit = 0
```

Default Bash returns **0** for the entire pipeline because command C succeeded. That is valid under the default rule, even though the data reaching C may be incomplete or wrong.

## 3. `pipefail` in Bash: Detecting Upstream Failures

Bash supports the `pipefail` option:

```bash
set -o pipefail
```

When `pipefail` is enabled, the pipeline status is the **non-zero status of the rightmost failing command**, or `0` if every command succeeds.

Test in a **subshell** to avoid altering your current interactive session:

```bash
(
  set -o pipefail
  bash -c 'exit 7' | cat
  printf 'pipeline with pipefail: %s\n' "$?"
)
```

If `cat` succeeds, the output is normally `pipeline with pipefail: 7`.

Key point: `pipefail` **does not change which commands run**, does not merge stderr, does not retry tasks, and does not guarantee stdout contents are valid. It **changes how the shell computes the exit code of the overall pipeline**.

### 3.1. Why "the rightmost failing command"?

Consider:

```bash
(
  set -o pipefail

  bash -c 'exit 7' | bash -c 'exit 4' | bash -c 'exit 0'
  printf 'pipeline status: %s\n' "$?"
)
```

The codes are `7`, `4`, and `0`. `pipefail` picks `4` because it is the non-zero status of the **rightmost command that failed**. It does **not** pick the largest number, sum codes, or always pick the first command's code.

| Individual component exit codes (left to right) | Default Bash | Bash with `pipefail` |
| --- | ---: | ---: |
| `0, 0` | 0 | 0 |
| `7, 0` | 0 | 7 |
| `0, 4` | 4 | 4 |
| `7, 4, 0` | 0 | 4 |
| `7, 4, 9` | 9 | 9 |
| `0, 0, 5` | 5 | 5 |

**Note:** The rule is **rightmost non-zero**, not "on any error always return 1". This helps when a script logs real codes without losing failure signals.

## 4. Inspecting and Toggling `pipefail`

In Bash:

```bash
set -o | grep '^pipefail'
```

Output normally shows `pipefail off` or `pipefail on`. You can check the option state directly:

```bash
if set -o | grep -q '^pipefail[[:space:]]*on$'; then
  printf 'pipefail is enabled\n'
else
  printf 'pipefail is not enabled\n'
fi
```

Printing state relies on `set -o` formatting in Bash; when deterministic behavior is needed, **explicitly set the option** where the script runs rather than parsing display output.

Enable:

```bash
set -o pipefail
```

Disable:

```bash
set +o pipefail
```

Scoped in a subshell:

```bash
(
  set -o pipefail
  false | true
  printf 'inside status: %s\n' "$?"
)

false | true
printf 'outside status (assuming pipefail off): %s\n' "$?"
```

When the outer session has `pipefail` off, this shows **subshell options do not alter the parent shell**.

### 4.1. Why set it at the top of a script?

Non-interactive scripts can run in environments different from your terminal. To apply `pipefail` consistently, **specify Bash** and enable it in the script:

```bash
#!/usr/bin/env bash
set -o pipefail

# Subsequent pipelines use the pipefail policy.
```

The shebang `#!/usr/bin/env bash` locates Bash via `PATH`; it does not pin a specific Bash version. In CI, verify the runner's actual shell and supported version instead of relying solely on a `.sh` filename.

## 5. `PIPESTATUS`: Inspecting Each Component's Exit Code in Bash

`pipefail` reports **one aggregate status**, yet sometimes you need to know **which step** failed. Bash provides the special array `PIPESTATUS`: each element is the exit code of a command in the just-completed pipeline, **from left to right**.

Example:

```bash
bash -c 'exit 7' | bash -c 'exit 4' | bash -c 'exit 0'
codes=( "${PIPESTATUS[@]}" )

printf 'A=%s B=%s C=%s\n' "${codes[0]}" "${codes[1]}" "${codes[2]}"
```

Result:

```text
A=7 B=4 C=0
```

`PIPESTATUS` values explain the pipeline regardless of whether `pipefail` is on or off. With `pipefail` on, the aggregate status is `4`; with it off, `0`.

### 5.1. Capture `PIPESTATUS` immediately after the pipeline

**Very common trap:**

```bash
false | true
printf 'pipeline status: %s\n' "$?"
printf 'PIPESTATUS now: %s\n' "${PIPESTATUS[*]}"
```

The first `printf` is **a new command**, updating `PIPESTATUS`. Therefore, `PIPESTATUS` printed on the next line **no longer reflects `false | true`**.

Correct pattern:

```bash
false | true
codes=( "${PIPESTATUS[@]}" )  # Copy immediately into your own array

printf 'left=%s right=%s\n' "${codes[0]}" "${codes[1]}"
```

An array assignment is itself a Bash command, yet when expanding `"${PIPESTATUS[@]}"`, it reads the pipeline's statuses **before** the assignment completes. Use `codes` for all later checks.

### 5.2. Capturing aggregate vs. per-stage codes: pick a clear strategy

If you need **aggregate status**, read `$?` right after the pipeline. If you need **per-stage codes**, capture `PIPESTATUS` right after the pipeline. Do not run other commands in between.

If both are needed in a simple Bash script, use `PIPESTATUS` as the source of truth and derive any desired aggregate rule:

```bash
bash -c 'exit 7' | bash -c 'exit 4' | bash -c 'exit 0'
codes=( "${PIPESTATUS[@]}" )

# Compute pipefail rule manually: rightmost non-zero code.
combined=0
for code in "${codes[@]}"; do
  if (( code != 0 )); then
    combined=$code
  fi
done

printf 'component codes: %s\n' "${codes[*]}"
printf 'pipefail-equivalent code: %s\n' "$combined"
```

This example aims to **illustrate the rule**, not encourage re-implementing `pipefail` manually over using the built-in option. `PIPESTATUS` is **Bash-specific**; never use it in `#!/bin/sh` scripts as if it were a POSIX variable.

### 5.3. When a stage is a command group, which code is recorded?

```bash
( printf 'data\n'; exit 6 ) | cat
codes=( "${PIPESTATUS[@]}" )
printf 'producer=%s consumer=%s\n' "${codes[0]}" "${codes[1]}"
```

Here the left stage is **a group/subshell**; `PIPESTATUS` sees the exit code of the group, **not** every individual command inside it. If inner command details are needed, design custom logging or status reporting inside that stage.

## 6. `&&` and `||` Operators Act on **Pipeline Status**

Bash uses:

- `A && B`: run B when A returns `0`.
- `A || B`: run B when A returns non-zero.
- `A; B`: run B after A regardless of A's exit code, if the shell continues.

With a pipeline in position A, **the chaining operator reads the status of the whole pipeline**, without inspecting individual stages automatically.

```bash
# Assuming pipefail is not enabled:
false | true && printf 'Next step runs\n'
```

In default Bash, the final `true` succeeds, so the next step **still runs**.

With `pipefail` enabled:

```bash
(
  set -o pipefail
  false | true && printf 'Next step runs\n'
  printf 'This independent command still runs\n'
)
```

Now the pipeline has a failing status; the command right after `&&` **does not run**, though the independent `printf` below still runs (since `set -e` is not used here).

### 6.1. Failure branch with `||`

```bash
(
  set -o pipefail
  false | true || printf 'Pipeline failed\n' >&2
)
```

The diagnostic line prints because the pipeline failed under `pipefail`.

**Trap:** if you must preserve the original error code, avoid merely doing:

```bash
# Fails to preserve original error code as final status of the list:
# failing-pipeline || printf 'ERROR\n' >&2
```

`printf` can succeed, leaving the final status of the `||` list as `0`. For CI to fail accurately, **save and re-return the code**.

### 6.2. `if` pattern captures failures and preserves exit codes

```bash
(
  set -o pipefail

  if bash -c 'printf "ERROR: source unavailable\n" >&2; exit 7' | cat; then
    printf 'Pipeline succeeded\n'
  else
    code=$?
    printf 'Pipeline failed with status %s\n' "$code" >&2
    exit "$code"
  fi
)
```

`if` tests the status **after the pipeline finishes**, while `else` captures the exact code the pipeline returned. This pattern controls both messaging and failure reporting.

**Do not misuse** `if ! pipeline; then code=$?` to capture the original code: `!` **inverts the status** for the condition, so `$?` inside the branch may become `0` instead of the initial error code.

## 7. `set -e` and `pipefail` Are Not the Same Option

Bash has two features often paired together:

- `set -e` (also called `errexit`): tells the shell to stop in **certain contexts** when a statement returns failure.
- `set -o pipefail`: changes **how a pipeline's status is calculated**.

`set -e` **does not automatically turn an early-stage error into a pipeline failure** while `pipefail` is off.

Example launching two separate child Bash instances so your terminal does not close:

```bash
# Child Bash 1: errexit on, pipefail off.
bash -c 'set +o pipefail; set -e; false | true; printf "continued\n"'

# Child Bash 2: errexit and pipefail both on.
bash -c 'set -e; set -o pipefail; false | true; printf "continued\n"'
```

In Child Bash 1, the pipeline normally returns `0` and prints `continued`. Child Bash 2 normally exits before `printf` because `pipefail` makes the pipeline return a failure status.

### 7.1. Important `errexit` exceptions

`set -e` behaves differently by context:

- Conditions of `if` and `while` normally do not trigger immediate shell exit on non-zero.
- In `&&`/`||` lists, commands used to decide branching do not trigger `errexit` on their own.
- Pipelines have special rules: `set -e` does not simply check every component independently.
- Command substitution, subshells, functions, and Bash compatibility modes add nuances scripts must verify for complex error handling.

Thus, saying "`set -e` + `pipefail` catches all errors" is **an overstatement**. When failure must trigger specific actions (retry, rollback, logging, exit code), use explicit conditionals and result checks rather than trusting automatic exit mode alone.

### 7.2. Familiar script header pattern

```bash
#!/usr/bin/env bash
set -euo pipefail
```

The three parts mean different things:

| Flag | Purpose |
| --- | --- |
| `-e` | Exit in certain contexts on command error |
| `-u` | Report an error when expanding certain unset variables |
| `-o pipefail` | Let pipelines report failures from non-last stages |

`-u` is unrelated to pipeline exit codes; when using it, handle optional variables safely like `"${VAR:-}"`. Although `set -euo pipefail` is widespread, it is **not a complete exception-handling mechanism**; always define clearly which errors are acceptable, which must stop execution, and how to log safely.

## 8. The `!` Operator Negates the Aggregate Pipeline Status

Bash/POSIX shells allow `! pipeline` to invert the logical status of a pipeline:

```bash
! false | true
printf 'negated pipeline status: %s\n' "$?"
```

With `pipefail` off, `false | true` succeeds, so `!` flips status to failure. With `pipefail` on, `false | true` fails, so `!` flips status to success.

`!` **does not alter the actual exit codes of individual programs** inside the pipeline; it modifies the status of the **overall pipeline expression** reported to shell control flow.

Therefore, when needing the **original code of a failing step**, avoid reading `$?` on a negated `!` expression; capture status before negating or use `if pipeline; then ... else code=$?; fi`.

## 9. `grep` No-Match: Business Error or Normal Case?

A subtle case is that `grep` returns `1` when **no lines match**. For optional searches, that can be a valid outcome rather than a system error.

Suppose `sample.txt` exists:

```bash
grep 'needle' sample.txt | sort
```

If no lines match:

- `grep` normally returns `1`.
- `sort` receives empty input and can return `0`.
- Default Bash may report pipeline success (`0`).
- Bash with `pipefail` may report pipeline failure (`1`).

**Do not turn off `pipefail` just because `grep` returns 1.** Decide whether "0 matches" is an expected state and handle it explicitly.

### 9.1. Distinguishing no-match from file read errors

In Bash, inspect each step's code:

```bash
grep 'needle' ./sample.txt | sort
codes=( "${PIPESTATUS[@]}" )

grep_code=${codes[0]}
sort_code=${codes[1]}

if (( sort_code != 0 )); then
  printf 'ERROR: sorting failed (status %d)\n' "$sort_code" >&2
elif (( grep_code == 0 )); then
  printf 'Search found matches\n'
elif (( grep_code == 1 )); then
  printf 'Search completed; no matches\n'
else
  printf 'ERROR: grep failed (status %d)\n' "$grep_code" >&2
fi
```

`./sample.txt` must exist when testing; create a demo file in your test directory. This example keeps statuses distinct so a `grep` file-read error is never mistaken for "no matches".

**Warning:** `grep` may encounter a read error after already finding matches, and specific builds/versions have their own nuances. In real diagnostics, read both stderr and exit codes per tool documentation.

### 9.2. Checking for a match without a pipeline

If you only need to check **whether a matching line exists**, use `grep -q` and explicit branching:

```bash
if grep -q 'needle' ./sample.txt; then
  printf 'Found a matching line\n'
else
  code=$?
  if (( code == 1 )); then
    printf 'No matching line\n'
  else
    printf 'ERROR: grep could not complete (status %d)\n' "$code" >&2
    exit "$code"
  fi
fi
```

This **does not test a pipeline**; it shows that when a requirement is purely yes/no, you do not need an unnecessary pipeline and `pipefail` workarounds for `grep`'s status.

## 10. `head`, `grep -q`, and SIGPIPE: `pipefail` Can Surface Expected "Errors"

A consumer like `head -n 1` normally **stops reading early** after receiving enough data. If the producer is still writing, the pipe loses all readers and the producer receives **SIGPIPE** (or a corresponding write error).

Illustrative example using runtime-generated data:

```bash
(
  set -o pipefail

  seq 1 1000000 | head -n 1
  printf 'pipeline status: %s\n' "$?"
)
```

Expected stdout contains `1`, yet pipeline status **can be non-zero** if `seq` was terminated by SIGPIPE after `head` closed the pipe. On many Unix environments, the exit code reported for SIGPIPE termination is `141` (= 128 + 13), **yet never treat 141 as invariant across all systems**.

### 10.1. Why does SIGPIPE sometimes not happen?

The outcome depends on:

- Whether the producer finished writing before the consumer closed the pipe.
- Data size, pipe capacity, CPU scheduling, and buffering.
- How the producer handles signals and write errors.
- Operating system and program implementation.

Thus, `seq | head` can produce **different exit codes** across laptops, CI runners, and containers. That does not mean `pipefail` is buggy: it is reporting the actual status of the commands.

### 10.2. `grep -q` can also close a pipe early

Example:

```bash
(
  set -o pipefail
  seq 1 1000000 | grep -q '^1$'
  printf 'pipeline status: %s\n' "$?"
)
```

`grep -q` can exit immediately upon seeing one match while the producer still has data. If the producer receives SIGPIPE, `pipefail` can make **the whole pipeline non-zero** even though the goal "find `1`" succeeded.

**Design solution:** when searching a single file, prefer `grep -q pattern file` rather than feeding an unnecessarily long producer. When a consumer intentionally stops early, **explicitly document which codes are allowed and why**; never disable `pipefail` script-wide or discard all non-zero codes without evaluating the cause.

## 11. `tee` and Pipelines: Saving Data While Displaying It

`tee` reads stdin and writes to stdout and files. It is commonly used in CI to show logs live while saving a copy:

```bash
printf 'first\nsecond\n' | tee output.log
```

If you only want the final stage's stdout, this pattern is simple. However, with:

```bash
bash -c 'printf "PARTIAL\n"; printf "ERROR\n" >&2; exit 7' | tee output.log
```

- `tee` can save `PARTIAL` and return `0` because writing the file succeeded.
- The producer on the left returned `7`.
- Default Bash may report **pipeline `0`**, whereas Bash with `pipefail` reports `7`.

Hence, **the existence of `output.log` does not prove the source step succeeded**. Contents may be partial data.

### 11.1. Safer `tee` pattern in CI

```bash
(
  set -o pipefail

  if bash -c '
    printf "DATA: partial export\n"
    printf "ERROR: export failed\n" >&2
    exit 7
  ' | tee ./report.log; then
    printf 'Export completed successfully\n'
  else
    code=$?
    printf 'ERROR: export pipeline failed with %d\n' "$code" >&2
    exit "$code"
  fi
)
```

- `tee` still lets output stream while running.
- `pipefail` checks the producer's condition.
- The error branch preserves the pipeline code instead of merely checking `report.log`.
- The report may be **incomplete** when the pipeline fails; never use it directly as verified output.

When producing critical artifacts, consider writing to a **uniquely named temp file**, renaming or publishing only after the pipeline succeeds and data passes validation. Never treat `tee` itself as transactional.

## 12. Redirection and `pipefail`: Two Different Jobs

Redirection decides **which stream goes where**, while `pipefail` decides the **aggregate exit code**. Example:

```bash
(
  set -o pipefail

  bash -c '
    printf "DATA: one row\n"
    printf "ERROR: simulated\n" >&2
    exit 6
  ' 2> producer.err.log | tee producer.out.log

  printf 'pipeline exit code: %s\n' "$?"
)
```

`producer.err.log` captures the producer's stderr; `producer.out.log` captures stdout via `tee`; `pipefail` lets the pipeline reflect exit code `6` from the producer when `tee` succeeds.

**Limitation:** `2> producer.err.log` above attaches only to the **producer command**, not `tee`'s stderr. If `tee` fails writing its file, it can still print to terminal stderr. To redirect stderr for **an entire pipeline** into one file, wrap the pipeline in a command group with redirection at the group boundary.

```bash
(
  set -o pipefail
  {
    bash -c 'printf "DATA\n"; printf "WARN\n" >&2' | tee combined-data.log
  } 2> all-errors.log
)
```

Here `all-errors.log` receives stderr messages from inside the group while stdout still flows through `tee`. Remember that **merging stderr into stdout** with `2>&1` is a different mechanism; it can corrupt JSON/CSV pipeline data with error messages.

## 13. Portability: Bash, POSIX `sh`, Zsh, and Other Unix Shells

Never see a `.sh` filename and assume Bash is running it.

| Environment | What to expect | Notes |
| --- | --- | --- |
| Bash | `set -o pipefail` and `PIPESTATUS` | Two direct features for aggregating and reading stage codes |
| POSIX `sh` on many current systems | Default pipeline status from last command | Do not assume every `/bin/sh` implements `pipefail` or `PIPESTATUS` |
| Dash (often `/bin/sh` on some Linux distros) | Typically lacks Bash-style `pipefail` | Scripts calling `set -o pipefail` may fail |
| Zsh | Has `PIPE_FAIL`/`setopt pipefail` per Zsh | Do not assume Bash-identical `PIPESTATUS` array |
| Ksh and certain other shells | Some implementations support `pipefail` | Varies by version and syntax; verify |
| Fish | Has its own pipeline status mechanism (e.g., `$pipestatus`) | Do not treat Bash `set -o pipefail` as universal syntax |

**Key takeaway:** `pipefail` may exist in some shells besides Bash, yet **support and per-stage status access are inconsistent**. A `#!/bin/sh` script intended for broad portability must not simply add `set -o pipefail` without checking the actual shell.

### 13.1. To guarantee Bash, specify it explicitly

Example `run-report.sh` file contents:

```bash
#!/usr/bin/env bash
set -o pipefail

generate-report | filter-report
```

`generate-report` and `filter-report` are placeholder names—replace with real tools. Running `bash run-report.sh` uses Bash; explicitly invoking `sh run-report.sh` selects `sh` and ignores the shebang.

Specifying the right interpreter prevents scripts from passing on a Bash laptop yet failing in a minimal `sh`-only container.

### 13.2. When forced to write POSIX `sh`

You can **separate the stages** instead of depending on `pipefail`. Illustrative example with two programs `producer` and `consumer`:

```sh
#!/bin/sh

# Use real program names in actual deployment.
temporary_file=./intermediate-output.txt

if ! producer > "$temporary_file"; then
  printf 'ERROR: producer failed\n' >&2
  exit 1
fi

if ! consumer < "$temporary_file"; then
  printf 'ERROR: consumer failed\n' >&2
  exit 1
fi
```

This shows **step-by-step checking**, though it is not yet a complete production pattern: a fixed filename can collide/overwrite, faces symlink risks, and requires cleanup. In real code, use **safely created temporary files/directories** such as `mktemp` per target rules, with cleanup and permission controls.

To preserve the **original exit code** in POSIX shell without `!`:

```sh
if producer > "$temporary_file"; then
  :
else
  status=$?
  printf 'ERROR: producer status=%s\n' "$status" >&2
  exit "$status"
fi
```

This is explicit, yet trades streaming pipelines for intermediate files with storage, security, and performance consequences. On minimal POSIX systems, rethink **data architecture** rather than trying to emulate `pipefail` using unavailable syntax.

## 14. PowerShell: Object Pipelines and Error Rules Differ from Bash

PowerShell uses pipelines to pass **objects** between cmdlets, differing from the classic Unix byte-stream model. Example:

```powershell
Get-ChildItem -LiteralPath '.' -File |
    Where-Object { $_.Length -gt 0 } |
    Sort-Object Length
```

PowerShell has no direct `$PIPESTATUS` array equivalent to Bash's `PIPESTATUS` listing exit codes for every cmdlet in a pipeline. When a cmdlet raises a **non-terminating error**, the rest of the pipeline can continue processing other items.

### 14.1. Reading `$?` and `$LASTEXITCODE` in proper context

- `$?` reflects the success/failure of the **most recently executed PowerShell command** per PowerShell rules.
- `$LASTEXITCODE` stores the exit code of the **most recent native application** in the relevant session, not an array of all pipeline stages.
- `Write-Error`, `throw`, `-ErrorAction`, and `$ErrorActionPreference` govern cmdlet/PowerShell error handling.
- PowerShell 7 adds settings controlling how native application errors interact with error actions; behavior can differ from Windows PowerShell 5.1.

Never read `$LASTEXITCODE` after a pipeline mixing cmdlets and native executables and assume it is an **aggregate status across all stages**. Isolate steps needing strict control and check each command kind appropriately.

### 14.2. When a PowerShell step must succeed

Pattern with terminating errors and `try/catch`:

```powershell
try {
    $files = Get-ChildItem -LiteralPath '.\reports' -File -ErrorAction Stop
    $filtered = $files | Where-Object { $_.Length -gt 0 }
    $filtered | Sort-Object Length
}
catch {
    Write-Error ("Pipeline task failed: {0}" -f $_.Exception.Message)
    throw
}
```

If `.\reports` does not exist or `Get-ChildItem` hits an error convertible to a terminating error, `-ErrorAction Stop` routes it to `catch`. `throw` re-raises the error to the caller; do not interpret this example as guaranteeing every native app error triggers `catch`.

**Limitation:** For other cmdlets, if a non-terminating error must become terminating, apply the appropriate ErrorAction setting **at that step** or in scope. Do not apply `try/catch` as an exact clone of `pipefail`.

### 14.3. Native applications in PowerShell

If you need exact exit codes from two native programs, invoke **each sequentially** instead of piping directly, checking immediately:

```powershell
$toolA = 'C:\Tools\producer.exe'
$toolB = 'C:\Tools\consumer.exe'

# Design pattern only; requires real executables and proper data protocol.
& $toolA --help
$firstStatus = $LASTEXITCODE
if ($firstStatus -ne 0) {
    throw "Producer failed with exit code $firstStatus"
}

& $toolB --help
$secondStatus = $LASTEXITCODE
if ($secondStatus -ne 0) {
    throw "Consumer failed with exit code $secondStatus"
}
```

This is not a pipeline; it illustrates **capturing native exit codes right after each call**. If direct streaming between two native processes is required, verify the PowerShell version, pipeline passing behavior, and per-process status collection.

## 15. Command Prompt: `ERRORLEVEL` Is Not `PIPESTATUS`

In CMD, `%ERRORLEVEL%` is commonly used to check the last command's status:

```bat
@echo off
cmd /d /c "exit /b 7"
echo status=%ERRORLEVEL%
```

For `commandA | commandB`, CMD uses its own pipeline execution mechanism; never assume `ERRORLEVEL` guarantees **every component** succeeded. CMD also lacks Bash's `set -o pipefail`.

For sequential chains, use `&&` or `||` **per CMD rules**:

```bat
@echo off

cmd /d /c "exit /b 7" && echo This should not run
cmd /d /c "exit /b 7" || echo The command failed
```

This illustrates **status-based command chaining**, not that CMD has `pipefail`. Also note how CMD expands `%ERRORLEVEL%` inside parenthesized blocks when delayed expansion is involved; when checking each step, check directly at step boundaries and avoid ambiguous pipeline chains.

## 16. Quick Comparison Table

| Situation | Bash | PowerShell | CMD |
| --- | --- | --- | --- |
| Pipeline linking commands | `a \| b` pipes stdout to stdin | `a \| b` usually cmdlet object pipeline, with native bridging | `a \| b` uses CMD pipeline mechanism |
| Default pipeline status | Usually last command's code | PowerShell command success rules, not identical to Bash | No Bash-style `PIPESTATUS` |
| Detecting upstream failure | `set -o pipefail` | Terminating errors, ErrorAction/try-catch, separate native checks | Check per step, split tasks appropriately |
| Per-stage status | `PIPESTATUS` | No direct equivalent array for all cmdlets | No direct equivalent array |
| Most recent native code | `$?` right after simple/pipeline command (aggregate) | `$LASTEXITCODE` | `%ERRORLEVEL%` |
| Chain on success | `A && B` | `A && B` in PowerShell 7+, not Windows PowerShell 5.1 | `A && B` |
| Chain on failure | `A \|\| B` | `A \|\| B` in PowerShell 7+, not Windows PowerShell 5.1 | `A \|\| B` |

**Do not copy syntax between shells** just because `|` or `&&` looks alike. Bash tracks exit statuses, PowerShell adds error streams and objects, and CMD has its own execution rules.

## 17. CI Pattern: Pipeline with Error and Output Control

In CI, a pipeline usually has two requirements:

1. Data must pass through every step **successfully** before counting as valid output.
2. Any error needs a **status code** and sufficient diagnostics without leaking secrets.

Illustrative Bash pattern, writing only to demo files in the current directory:

```bash
#!/usr/bin/env bash

set -o pipefail

log_file='./job-output.log'
error_file='./job-errors.log'

# Simulated code is fixed; data does not come from user input.
if {
  bash -c '
    printf "apple\navocado\nbanana\n"
    printf "ERROR: simulated producer failure\n" >&2
    exit 6
  ' | grep '^a' | tee "$log_file"
} 2> "$error_file"; then
  printf 'Pipeline succeeded; output saved to %s\n' "$log_file"
else
  pipeline_status=$?
  printf 'ERROR: pipeline failed (status %d)\n' "$pipeline_status" >&2
  printf 'Diagnostics saved to %s\n' "$error_file" >&2
  exit "$pipeline_status"
fi
```

Walkthrough:

- `set -o pipefail` surfaces code `6` from the producer in the overall pipeline status even when right-hand stages succeed.
- `grep '^a'` selects lines starting with `a`, while `tee` displays and writes filtered data.
- Braces `{ ...; }` apply `2> "$error_file"` to **the group's stderr**, avoiding mixing errors into stdout data.
- Because the producer intentionally errored, `job-output.log` is **only a partial artifact**. Do not promote it to the target system when the `else` branch runs.
- `pipeline_status=$?` captures the group's exit code **immediately inside `else`**, and `exit "$pipeline_status"` propagates failure to the CI runner.

This example can **create/overwrite** both files. In real jobs, use per-run filenames, set proper permissions, and avoid logging tokens, passwords, or private data.

### 17.1. Separating output production from publish decisions

A pipeline may write partial data before failing. Therefore, for important artifacts:

```text
Run pipeline + check status
              |
       +------+------+
       |             |
    Success        Failure
       |             |
Verify content   Keep error log
       |             |
Publish output   Do not publish
```

**Never treat "file exists" as proof of success.** Combine exit codes, format validation, and business rules. When the final file must never hold partial data, write safely to a temporary file and publish only after all steps meet requirements.

### 17.2. When is only the last command's code needed?

If upstream stages are designed to exit early or non-zero codes are **normal results**, failing the whole pipeline may be inappropriate. No single policy fits all tasks. However, "check only the last command" should be **intentional and documented**, not an accidental result of forgetting `pipefail`.

## 18. Common Diagnostic Scenarios

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Pipeline prints errors yet `$?` is 0 | Upstream stage failed, last stage succeeded | Enable `pipefail` in Bash or inspect `PIPESTATUS` |
| CI stays green though producer returned 7 | Only consumer exit code checked | Review pipeline exit-status policy |
| Enabling `pipefail` breaks pipeline when `grep` finds no match | `grep` returns 1 on zero matches | Distinguish valid 0-match from processing errors |
| `head` displays first line yet pipeline fails | Producer hit SIGPIPE when `head` closed pipe early | Verify intentional early exit; check each code |
| `tee` created file yet job failed | Producer or another step failed | Do not publish incomplete output |
| `set -e` didn't stop after an error | Inside `if`/`&&`/`||`, or default pipeline hid upstream failure | Review `errexit` exceptions and enable `pipefail` properly |
| `PIPESTATUS` has only one element | Another command ran before capturing it | Copy to array immediately after pipeline |
| `sh: set: Illegal option -o pipefail` | Executing shell does not support option | Check shebang; pick Bash or redesign |
| PowerShell `catch` skips error | Non-terminating error or native exit code | Use `-ErrorAction Stop` on cmdlet and check native exit code |
| CMD `%ERRORLEVEL%` misses which step failed | No Bash-style `PIPESTATUS` | Split steps and check each command's status immediately |
| Multi-failure pipeline reports unexpected code | `pipefail` picks **rightmost** failure | Read `PIPESTATUS` to see all codes |
| Stage failed yet stderr missing | Redirected to `/dev/null` or another log | Check exit code and inspect the actual log target |

### 18.1. Practical diagnostic checklist

When a pipeline gives puzzling results:

1. Identify the executing shell: Bash, `sh`, Zsh, PowerShell, or CMD.
2. List exact stages and arguments; identify producer and consumer.
3. Verify each tool's **exit-code contract**, e.g., `grep` returning 1 for no match.
4. Confirm whether `pipefail` is on or off in **the exact Bash process**.
5. In Bash, capture `PIPESTATUS` **right after the pipeline** before any other command.
6. Trace where stderr goes; terminal messages did not necessarily pass through the pipe.
7. Check `set -e` exceptions and `&&`/`||` or `!` chaining.
8. For `head`/`grep -q`, check if the consumer closed the pipe early and triggered SIGPIPE.
9. Check whether an output file could hold **partial data** after a failure.
10. Test with simulated stages returning explicit codes before deploying to production jobs.

## 19. Practice Exercises with Answers

The following exercises use non-destructive commands except for `tee` demo files. Run them in Bash or a child Bash process—**never use PowerShell/CMD** to predict results for the same syntax.

### Exercise A — Default rule

```bash
false | true
printf 'status=%s\n' "$?"
```

**Answer:** In Bash with `pipefail` off, normally `status=0` because the final `true` succeeds.

### Exercise B — Enabling `pipefail` in a small scope

```bash
(
  set -o pipefail
  false | true
  printf 'status=%s\n' "$?"
)
```

**Answer:** `status=1`. `false`'s failure is reflected even though the trailing `true` succeeded.

### Exercise C — Multiple stages with distinct codes

```bash
(
  set -o pipefail
  bash -c 'exit 8' | bash -c 'exit 4' | true
  printf 'status=%s\n' "$?"
)
```

**Answer:** `status=4` because `pipefail` picks the rightmost failing command, not the largest code.

### Exercise D — Capturing all three codes

```bash
bash -c 'exit 8' | bash -c 'exit 4' | true
codes=( "${PIPESTATUS[@]}" )
printf '%s\n' "${codes[@]}"
```

**Answer:** prints `8`, `4`, `0` from left to right. If any command sits between the pipeline and the `codes` assignment, the result is no longer reliable.

### Exercise E — Does `&&` run the next step?

```bash
(
  set -o pipefail
  false | true && printf 'AFTER\n'
  printf 'DONE\n'
)
```

**Answer:** `AFTER` is not printed because the pipeline fails; `DONE` still prints because it is an independent statement and `set -e` is not enabled.

### Exercise F — Exit code when using `!`

```bash
(
  set -o pipefail
  if ! false | true; then
    printf 'inside status=%s\n' "$?"
  fi
)
```

**Answer:** inside `then`, `$?` is normally `0` because `!` inverted the status. You cannot use it as `false`'s original code. To capture the real error code, use `if pipeline; then ... else code=$?; fi`.

### Exercise G — No match from `grep`

Suppose `./sample.txt` exists and is readable, yet lacks `needle`:

```bash
(
  set -o pipefail
  grep 'needle' ./sample.txt | sort
  printf 'status=%s\n' "$?"
)
```

**Answer:** usually `status=1` because `grep` returns `1` even though `sort` succeeded. This can be a valid "0 matches" state requiring explicit handling.

### Exercise H — `head` can trigger SIGPIPE

```bash
(
  set -o pipefail
  seq 1 1000000 | head -n 1
  printf 'status=%s\n' "$?"
)
```

**Answer:** Line `1` is normally printed; status **can be 0 or non-zero** depending on whether the producer received SIGPIPE after the consumer closed the pipe. Never write tests hardcoding a fixed code across all systems.

### Exercise I — `tee` and partial files

```bash
(
  set -o pipefail
  bash -c 'printf "PARTIAL\n"; exit 9' | tee ./exercise-output.log
  printf 'status=%s\n' "$?"
)
```

**Answer:** `tee` may write `PARTIAL` to the file and succeed, yet the pipeline still returns `9` under `pipefail`. File existence **does not mean** the whole task succeeded.

### Exercise J — Difference between `pipefail` and `set -e`

```bash
bash -c 'set +o pipefail; set -e; false | true; printf "CONTINUES\n"'
bash -c 'set -e; set -o pipefail; false | true; printf "CONTINUES\n"'
```

**Answer:** the first child Bash normally prints `CONTINUES` because the default pipeline returns `0`; the second normally exits before printing because `pipefail` makes the pipeline return non-zero.

### Exercise K — Error branch preserving the original code

```bash
(
  set -o pipefail
  if bash -c 'exit 6' | cat; then
    printf 'SUCCESS\n'
  else
    code=$?
    printf 'FAIL: %s\n' "$code" >&2
    exit "$code"
  fi
)
```

**Answer:** prints `FAIL: 6` to stderr and the subshell exits with `6`. This is a verifiable pattern when CI needs the exact status.

## 20. Self-Check Questions

1. **Which streams does `a | b` normally connect?** Stdout of `a` into stdin of `b`.
2. **How does default Bash calculate pipeline status?** Usually takes the last command's code.
3. **What does `false | true` return when `pipefail` is off?** Usually `0`.
4. **What does `pipefail` change?** Pipeline status becomes the non-zero code of the rightmost failing stage, or `0` if all stages succeed.
5. **Does `pipefail` merge stdout and stderr?** No, that is stream redirection's job.
6. **If stages return `7, 4, 0`, what does `pipefail` report?** `4`.
7. **How does Bash inspect per-stage codes?** The `PIPESTATUS` array.
8. **Why capture `PIPESTATUS` right after the pipeline?** The next command updates this special state.
9. **What code does `&&` after a pipeline evaluate?** The pipeline's aggregate code under the active option.
10. **Does `set -e` automatically catch upstream errors when `pipefail` is off?** Not necessarily; the pipeline may return 0 because the last stage succeeded.
11. **Why can `if ! pipeline` lose the original error code?** `!` inverts the status, so `$?` of the expression is no longer the original code.
12. **What code does `grep` normally return on no match?** `1`; may be a normal result.
13. **Why can `head` fail a pipeline even after printing the wanted line?** The producer may get SIGPIPE after the consumer closes the pipe early.
14. **Does `tee` saving a file guarantee the pipeline succeeded?** No; the source could have returned an error and the file may hold partial data.
15. **Should `set -o pipefail` be put into every `#!/bin/sh` script?** No; some `sh` environments do not support it.
16. **Does PowerShell have Bash's `PIPESTATUS` array?** No; it has its own status and error mechanisms.
17. **Is `$LASTEXITCODE` in PowerShell the code of every stage?** No; it relates to the most recent native application.
18. **How do you preserve errors for CI?** Check pipelines explicitly, save status in the error branch, and exit with the appropriate code.

## 21. Advanced Cases That Easily Lose Error Status

### 21.1. Command substitution: exit codes can be hidden by outer commands

In Bash, command substitution `$(...)` captures stdout into a string. If a pipeline runs inside it, `pipefail` rules still apply:

```bash
if result=$(
  set -o pipefail
  bash -c 'printf "PARTIAL\n"; exit 8' | cat
); then
  printf 'Received: %s\n' "$result"
else
  code=$?
  printf 'Command substitution failed: %s\n' "$code" >&2
fi
```

Here `result=$(...)` is a **pure assignment statement**, so its status reflects the final command substitution. With `pipefail` enabled **inside the command substitution**, error `8` reaches the `else` branch.

A trap inside Bash functions:

```bash
get_result() {
  # Never combine local declaration with a command substitution whose exit code you must check:
  local result=$(bash -c 'exit 8')
  printf 'local returned status=%s\n' "$?"
}

get_result
```

The `local` builtin can return success for declaring the variable, **masking the command substitution's error code**. To avoid this, split into two statements:

```bash
get_result() {
  local result
  if result=$(bash -c 'exit 8'); then
    printf 'result=%s\n' "$result"
  else
    code=$?
    printf 'Source failed with status %s\n' "$code" >&2
    return "$code"
  fi
}
```

**Limitation:** Command substitution strips trailing newlines from output per Bash rules. When **exact binary data** or large streams must be preserved, do not treat string variables as a lossless transfer mechanism; use files, pipes, or appropriate APIs.

### 21.2. Process substitution is not an ordinary pipeline

Bash supports syntax such as:

```bash
# Illustrative example: cat reads data from process substitution.
cat <(printf 'hello\n')
```

`<(...)` creates a data source produced by a subprocess. The status of the process inside process substitution **does not automatically become `cat`'s exit code**. Thus:

```bash
cat <(bash -c 'printf "PARTIAL\n"; exit 9')
printf 'cat status: %s\n' "$?"
```

can print `PARTIAL` and report `cat status: 0` even though the producer inside `<(...)` returned `9`. Do not assume `set -o pipefail` propagates process-substitution errors to the receiving command's status; it is **not the same construct** as `producer | consumer`.

When every step must be verified, design explicit synchronization points and status capture, or use a controlled pipeline rather than picking shorter syntax blindly.

### 21.3. Valid output is not enough to prove success

A program can print data before failing:

```bash
bash -c 'printf "READY\n"; exit 9'
```

The `READY` line does not guarantee the process succeeded. Likewise, a consumer may receive the needed data and stop early, giving the producer SIGPIPE. Therefore, concluding **"pipeline succeeded"** must rely on explicit contracts across stages, exit codes, and data requirements—not merely seeing an expected stdout line.

## 22. Script and CI/CD Checklist

- [ ] Clearly identified the **exact shell** running the pipeline (Bash, `sh`, PowerShell, or CMD)?
- [ ] Understood the **default exit code** of pipelines in that shell?
- [ ] If using Bash and needing all-stage error detection, enabled `set -o pipefail` in the right process?
- [ ] If needing to know which step failed, captured `PIPESTATUS` **right after the pipeline**?
- [ ] Understood `pipefail` picks the **rightmost non-zero code**, not the maximum value?
- [ ] Distinguished non-zero codes that can be **normal outcomes**, such as `grep` no-match?
- [ ] Does the pipeline have early-closing consumers like `head` or `grep -q`? If yes, accounted for SIGPIPE?
- [ ] If using `tee`, ensured output files are not published before status and data are verified?
- [ ] Separated data stdout from diagnostic stderr when preserving machine-readable formats?
- [ ] Avoided losing original error codes due to `!`, `|| printf`, `local output=$(...)`, or an intervening command?
- [ ] Accounted for `set -e` exceptions and used explicit error branches on critical steps?
- [ ] If running `#!/bin/sh`, avoided Bash-only `PIPESTATUS`/`pipefail` without support?
- [ ] In PowerShell, distinguished `$?`, `$LASTEXITCODE`, and terminating/non-terminating errors?
- [ ] In CMD, checked `ERRORLEVEL` at the right time without assuming `pipefail`?
- [ ] Addressed log security, file permissions, partial data, exit status, and release rules?
- [ ] Tested in the **actual target runner/container/account**, not only a personal terminal?

**Takeaway:** in default Bash, the status of `A | B | C` is normally **C**'s code. Enabling `set -o pipefail` makes the pipeline report the **rightmost failing stage's non-zero code**, or `0` if all succeed. Use `PIPESTATUS` to inspect every stage's code immediately after the pipeline, and never let `&&`, `||`, `!`, or `set -e` obscure status meaning. With `grep`, `head`, `tee`, and non-Bash shells, always understand the program contract and handle errors intentionally before trusting results.
