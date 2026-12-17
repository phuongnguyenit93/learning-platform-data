# How Pipelines Affect Variable Scope

In Bash, `count=0; printf 'a\nb\n' | while read -r line; do ((count += 1)); done; echo "$count"` normally prints **`0`**, not `2`. The loop read and processed two lines, yet the variable change seems to have "vanished". This is one of the most confusing bugs when moving from standalone commands to **pipelines** in the shell.

In the **Pipelines and Command Chaining** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson explains why pipelines can alter **variable scope and execution environment**, how to avoid losing state in Bash, how `|` differs from `&&`/`||`/`;`, and how PowerShell compares. Understanding this mechanism helps you write scripts, control processes, handle I/O streams and exit codes safely and testably across Linux, macOS, Windows, IDEs, and CI systems.

After this lesson, you will be able to:

- Explain why a `while read` loop on the **right side of a pipeline** usually does not update a parent shell variable in Bash.
- Distinguish **subshell**, **child process**, **shell variable scope**, and **inherited environment**.
- Use input redirection, process substitution, here-strings, or `mapfile` to keep results in the right scope in Bash.
- Understand the limits and conditions of the `lastpipe` option, and differences between Bash and POSIX `sh`/ksh.
- Distinguish the scope effects of pipeline `|` from command chaining `;`, `&&`, and `||`.
- Check per-component exit codes with `PIPESTATUS` and `pipefail`, avoiding confusing lost variables with data errors.
- Predict PowerShell behavior across object pipelines, regular `ForEach-Object`, `-Parallel`, and jobs.

## 1. Distinguishing a Variable Value from Data Flowing Through a Pipe

In the shell, a **variable** is state held by the shell environment, whereas a **pipe** connects output data from one command to the input of another:

```bash
producer | consumer
```

Example:

```bash
printf '%s\n' 'alpha' 'beta' | wc -l
```

The result is `2` because `wc -l` counts two newline characters in the data it reads. `wc` does not need to modify variables in the calling shell.

By contrast, when using a loop to update `count`:

```bash
count=0

printf '%s\n' 'alpha' 'beta' |
while IFS= read -r line; do
  ((count += 1))
done

printf 'Lines outside pipeline: %s\n' "$count"
```

In **default Bash on many systems**, the output is:

```text
Lines outside pipeline: 0
```

That does not mean the loop failed to run. It incremented `count` in **another execution environment** and then exited; the parent shell's `count` was never updated.

## 2. Pipelines Can Create Subshell Environments for Components

In a Bash pipeline, normally **each component** executes in its own subshell environment. A component can be an external command, builtin, command group, or `while` construct.

```mermaid
flowchart TD
    A["Parent Bash: count=0"] --> B["Pipeline"]
    B --> C["Left component: printf"]
    B --> D["Right component: while read"]
    C -->|"stdout -> stdin"| D
    D --> E["count in subshell: 0 -> 1 -> 2"]
    A --> F["Parent Bash after pipeline: count stays 0"]
```

In Bash, a **subshell environment** is an execution context with an isolated copy of shell state, typically implemented in a child process. It receives initial values from the calling shell, yet variable updates normally **do not propagate back**.

Do not equate these two statements:

- "A child command **can read** parent shell variables" — this can be true depending on invocation, `export`, and variable kind.
- "A child command **can modify** parent shell variables" — this is normally **false**.

In the `while` example, Bash sets up a subshell environment for the pipeline component even though `while` is a shell construct rather than a standalone executable file.

## 3. Verifying the Loop Actually Incremented the Variable

Print the variable both **inside** and **after** the loop:

```bash
count=0

printf 'A\nB\n' |
while IFS= read -r line; do
  ((count += 1))
  printf 'Inside loop: line=%s count=%s\n' "$line" "$count"
done

printf 'After loop: count=%s\n' "$count"
```

In Bash under typical pipeline configuration:

```text
Inside loop: line=A count=1
Inside loop: line=B count=2
After loop: count=0
```

Notice **the same variable name** exists in **two contexts**. The name `count` does not represent shared memory between child process and parent shell.

Do not use outer `echo "$count"` to conclude the pipeline processed zero lines; inspect data **and variable scope** separately.

## 4. Subshells with Parentheses: The Same State-Loss Principle

Pipelines are not the only cause. In Bash, commands grouped in parentheses execute in a subshell environment:

```bash
mode=parent

(
  mode=child
  printf 'Inside subshell: %s\n' "$mode"
)

printf 'In parent shell: %s\n' "$mode"
```

Result:

```text
Inside subshell: child
In parent shell: parent
```

Parentheses `( ... )` differ from brace command groups `{ ...; }` when run **standalone**:

```bash
mode=parent

{
  mode=changed
  printf 'Inside group: %s\n' "$mode"
}

printf 'After group: %s\n' "$mode"
```

Both prints output `changed`. Because the brace group runs in the current context in this example, the variable change persists.

**However, braces do not solve pipelines by themselves:** if you put `{ ...; }` as a component in `producer | { ...; }`, Bash by default can still run the entire group in a subshell. Execution scope depends on **pipeline context**, not just brackets.

## 5. Why Can `producer | { ...; }` Still Lose Variable Updates?

Try:

```bash
count=0

printf 'a\nb\n' | {
  while IFS= read -r line; do
    ((count += 1))
  done
  printf 'Inside pipeline group: %s\n' "$count"
}

printf 'Outside pipeline: %s\n' "$count"
```

In typical Bash:

```text
Inside pipeline group: 2
Outside pipeline: 0
```

Braces merely combine commands into **one pipeline element**; they do not guarantee that element runs in the parent shell.

This is a common pitfall when someone knows `{ ...; }` does not create a subshell on its own and infers every brace group preserves parent variables. Whether **the group sits inside a pipeline** also decides.

## 6. Approach 1: Read from a File via Input Redirection

If the data source is already in a file, the straightforward solution in Bash is redirecting stdin for the **whole loop**:

```bash
file='./records.txt'
count=0

while IFS= read -r line || [[ -n $line ]]; do
  ((count += 1))
done < "$file"

printf 'Read %s lines\n' "$count"
```

In this example:

- `< "$file"` changes the loop's stdin **without making the loop a pipeline stage**.
- `IFS=` preserves leading/trailing whitespace; `read -r` preserves backslashes.
- `|| [[ -n $line ]]` handles a final line lacking a trailing newline if non-empty.
- Quotes around `"$file"` protect paths containing spaces.

The loop runs in the current shell and `count` keeps its value afterward, **provided no outer subshell wraps it**.

When using `set -e`, avoid incrementing with `((count++))` as a standalone statement: because `((count++))` returns a failure status when the old value is `0`, it can make the script exit unexpectedly. With counters starting at 0, `((count += 1))` is simpler.

## 7. Approach 2: Process Substitution When the Source Is a Command

If data comes from a program instead of a file, Bash supports **process substitution**:

```bash
count=0

while IFS= read -r line; do
  ((count += 1))
done < <(printf 'alpha\nbeta\n')

printf 'After loop: %s\n' "$count"
```

Result:

```text
After loop: 2
```

`<(command)` provides a data source for the loop to read like a file/stream. The `while` body runs **in the current shell** because redirection applies to the loop rather than placing the loop after a pipe.

Compare the two forms:

| Syntax | Where does `while` run in typical Bash? | `count` after loop |
| --- | --- | --- |
| `producer \| while ...; done` | Pipeline element, usually subshell | Changes lost |
| `while ...; done < file` | Current shell | Changes preserved |
| `while ...; done < <(producer)` | Current shell; producer runs separately | Loop changes preserved |

**Note:** `<(...)` is a feature of Bash and certain other shells, **not POSIX `sh`**. Furthermore, **the producer's exit code inside process substitution does not automatically become the loop's exit code**. If the producer can fail and you must detect that failure, use a separate checking strategy.

## 8. Approach 3: Here-String When Data Is Already a String

If data already lives in a Bash variable, pass the string content to stdin via a here-string:

```bash
text=$'alpha\nbeta'
count=0

while IFS= read -r line; do
  ((count += 1))
done <<< "$text"

printf 'Line count: %s\n' "$count"
```

The loop runs in the current shell, so `count` is `2` here.

However, Bash's here-string `<<<` **appends a trailing LF** to the data. If `text` already ended with LF, an extra blank line may appear when reading. Thus it is convenient for short strings, not a byte-for-byte transfer mechanism.

When processing **binary data** or preserving exact file bytes, use streams/files directly. Bash variables cannot hold NUL bytes.

## 9. Approach 4: `mapfile` or `readarray`

Bash has the `mapfile` builtin (also named `readarray`) to read lines into an **array**. If stdin comes from redirection rather than a pipeline, the array is populated in the current shell:

```bash
mapfile -t records < './records.txt'

printf 'Element count: %s\n' "${#records[@]}"
printf 'First line: <%s>\n' "${records[0]-}"
```

`-t` strips the trailing newline from each line when storing elements. Each line becomes one array element; elements with spaces are not word-split like unquoted variable expansions.

When data comes from a program:

```bash
mapfile -t records < <(printf 'alpha\nbeta\n')
printf 'Element count: %s\n' "${#records[@]}"
```

`mapfile` runs in the parent shell so `records` persists afterward. However, just like `while ... < <(producer)`, **the producer's exit code does not automatically propagate to `mapfile`'s status**.

Because `mapfile` reads all data into memory, for very large outputs or infinite sources consider a streaming loop or stream-processing tool.

## 10. Approach 5: Return Results via Stdout Instead of Mutating Parent Variables

Another design avoids asking a pipeline component to mutate a parent shell variable. Instead, that component **explicitly outputs the result**:

```bash
count=$(
  printf 'alpha\nbeta\n' |
  awk 'END { print NR }'
)

printf 'Read %s lines\n' "$count"
```

Here, `awk` counts records and prints `2`. Command substitution `$(...)` captures stdout into `count` in the parent shell.

Advantages:

- Separates **data computation** from **parent shell state updates**.
- Does not depend on whether pipeline components run in subshells.
- Easy to swap `awk` for another program with a clear output contract.

Known drawback: Bash command substitution **strips all trailing LF characters** from stdout. Suitable for short values like a count, unsuitable when preserving trailing blank lines verbatim.

When multiple structured results are needed, avoid stuffing them into one string and splitting on spaces. Use temporary files, a well-defined line format, or tools/languages supporting proper data structures.

## 11. Bash `lastpipe` Option: An Exception to Know

Bash has a `lastpipe` option letting the **last component of a pipeline** run in the current shell under suitable conditions rather than always in a subshell.

Test in a **standalone Bash script**, not relying on interactive terminal settings:

```bash
#!/usr/bin/env bash
set +m
shopt -s lastpipe

count=0

printf 'a\nb\n' |
while IFS= read -r line; do
  ((count += 1))
done

printf 'Result: %s\n' "$count"
```

In Bash versions supporting `lastpipe`, when **job control is inactive** (such as in many non-interactive scripts), the result is `2`. This option was introduced in Bash 4.2; never assume it exists on every older Bash.

Important limitations:

- `lastpipe` can only affect the **last component**; it does not run all pipeline elements in the parent shell.
- It requires **job control to be inactive**; in interactive terminals with job control enabled, results may differ.
- It is not a mandatory POSIX `sh` feature.
- Running `set +m` in an interactive session changes job management; never alter interactive session settings just to make one example work.

**Portability recommendation:** use `done < file` redirection or explicit data-passing contracts instead of relying on `lastpipe`.

## 12. POSIX `sh`, Dash, ksh: Never Assume Identical Scope

POSIX defines pipeline execution with rules for subshell environments, yet permits shell implementations to run some or all pipeline commands in the current environment as an extension. This creates differences across shells and versions.

Example:

```sh
count=0
printf 'a\nb\n' | while IFS= read -r line; do
  count=$((count + 1))
done
printf '%s\n' "$count"
```

With Dash or typical Bash, the output is normally `0`. Some `ksh` variants can execute the last pipeline element in the current shell and yield a different result.

Therefore, **never write POSIX `sh` scripts that depend on variables being updated on the right side of a pipeline**.

Widely compatible input-file pattern:

```sh
count=0
while IFS= read -r line || [ -n "$line" ]; do
  count=$((count + 1))
done < "./records.txt"
printf '%s\n' "$count"
```

Syntax like `[[ ... ]]`, `mapfile`, `<(...)`, and `lastpipe` belongs to Bash or specific shells; do not carry it blindly into `#!/bin/sh`.

## 13. How Pipelines Differ from `;`, `&&`, and `||`

In Bash, command-chaining operators have different effects:

| Operator | Function | Creates pipeline/subshell for entire chain automatically? |
| --- | --- | --- |
| `\|` | Connects previous stdout to next stdin | Usually creates subshell environments for Bash stages |
| `;` | Sequential execution regardless of success/failure | Not a pipeline |
| `&&` | Runs next command if previous succeeded | Not a pipeline by itself |
| `\|\|` | Runs next command if previous failed | Not a pipeline by itself |

Example:

```bash
count=0
count=$((count + 1)); printf 'count=%s\n' "$count"
```

Output is `1` because assignment happens directly in the current shell; `;` merely separates two commands.

Conditional example:

```bash
count=0
true && count=$((count + 1))
false || count=$((count + 1))
printf 'count=%s\n' "$count"
```

Output is `2`, because both assignments ran in the same shell.

**However**, chained commands can still run in a subshell if you **wrap the snippet in parentheses, command substitution, or a pipeline stage**. `&&`, `||`, and `;` do not guarantee shared scope in all contexts.

## 14. Losing Variable Updates Differs from Losing Output Data

A pipeline stage running in a subshell can still **read initial variables**, process data, and write stdout. Example:

```bash
prefix='REPORT'

printf 'alpha\nbeta\n' |
while IFS= read -r line; do
  printf '%s:%s\n' "$prefix" "$line"
done
```

Result:

```text
REPORT:alpha
REPORT:beta
```

The loop **can read** `prefix` in its shell environment. Reading initial values is different from updating parent shell variables.

Similarly, a child process can write files or make network requests. **A subshell does not isolate external side effects**; it primarily isolates shell state such as variables, CWD, and certain options.

Working directory example:

```bash
printf 'Parent CWD: %s\n' "$PWD"

(
  cd /tmp || exit 1
  printf 'Subshell CWD: %s\n' "$PWD"
)

printf 'Parent CWD afterward: %s\n' "$PWD"
```

`cd` inside parentheses does not change the parent shell's CWD. Never infer that every side effect of a child process vanishes like shell variable state.

## 15. Using `BASHPID` and `BASH_SUBSHELL` to Observe

In Bash:

- `BASHPID` reports the PID of the Bash process executing the code.
- `BASH_SUBSHELL` reports the nesting level of subshell environments.
- `$$` normally retains the original shell's PID even inside a subshell, so do not use `$$` alone to prove two contexts are the same.

Example:

```bash
printf 'Parent: BASHPID=%s BASH_SUBSHELL=%s\n' \
  "$BASHPID" "$BASH_SUBSHELL"

printf 'one\n' |
while IFS= read -r line; do
  printf 'In pipe: BASHPID=%s BASH_SUBSHELL=%s\n' \
    "$BASHPID" "$BASH_SUBSHELL"
done
```

When the last pipeline element runs in a subshell, `BASHPID` normally differs from the parent shell's PID and `BASH_SUBSHELL` increments. With `lastpipe` qualifying, results can differ.

These variables are **Bash-specific**, not a portable interface across shells. Check version, `lastpipe`, and job control when results surprise you.

## 16. Pipeline Exit Status Is Separate from Variable Scope

Two distinct issues exist:

1. The loop processes data yet the parent shell variable stays unchanged due to **scope**.
2. The data-producing command fails yet the pipeline reports **success** due to exit-code calculation.

In default Bash, pipeline status is normally the **last component's** status:

```bash
false | true
status=$?
printf 'Pipeline status: %s\n' "$status"
```

Output is `0` because the trailing `true` succeeded even though `false` on the left failed.

Bash offers `pipefail` to detect pipeline failures:

```bash
set -o pipefail

if false | true; then
  printf 'Pipeline succeeded\n'
else
  printf 'Pipeline failed\n'
fi
```

With `pipefail` enabled, pipeline status is the status of the **rightmost failing component**, or `0` if all succeed.

**`pipefail` does not propagate variable changes from a subshell back to the parent shell.** It fixes **exit code** aggregation, not **variable scope**.

## 17. `PIPESTATUS`: Observing Per-Element Status in Bash

The `PIPESTATUS` array holds the exit code of each component in the **most recent** pipeline, from left to right:

```bash
false | true
statuses=("${PIPESTATUS[@]}")

printf 'Left command: %s\n' "${statuses[0]}"
printf 'Right command: %s\n' "${statuses[1]}"
```

Result:

```text
Left command: 1
Right command: 0
```

**Save `PIPESTATUS` right after the pipeline.** Even a single subsequent command, including an assignment, can update the recorded state.

You may see every element in `PIPESTATUS` equal `0` while the parent shell's `count` stays unchanged: that is **execution success** plus **lost update from subshell**, with no contradiction.

## 18. `set -e` and `pipefail` Do Not Fix Scope Bugs

Many Bash scripts begin with:

```bash
set -euo pipefail
```

These options have distinct roles:

- `-e` (*errexit*) has exceptions in `if`/`while` conditions, `&&`/`||` lists, and pipelines.
- `-u` helps catch unset variable references in applicable contexts.
- `pipefail` adjusts pipeline exit codes.

**None of these options enables a variable in a Bash pipeline stage to update the parent shell.**

Error-prone example:

```bash
set -e
count=0
((count++))
printf 'May not run\n'
```

In Bash, `((count++))` returns non-zero when the expression's previous value was `0`. With `set -e`, the script can exit right there. For counters starting at 0, use:

```bash
((count += 1))
```

For source commands that can fail, prefer explicit checks `if command; then ... else ... fi` rather than expecting `set -e` to catch every error in every syntactic position.

## 19. Process Substitution Can Hide Data-Source Errors

This approach:

```bash
while IFS= read -r line; do
  process_line "$line"
done < <(producer)
```

keeps the `while` loop in the parent shell, yet **does not automatically make `producer`'s exit code the loop's status**. The producer may print partial data and fail; the loop can still exit normally.

When data may only be processed **after the source succeeds**, one easy-to-verify approach uses a temporary file:

```bash
#!/usr/bin/env bash

tmp=$(mktemp) || exit 1
trap 'rm -f -- "$tmp"' EXIT

# Replace producer with real source.
if producer > "$tmp"; then
  count=0
  while IFS= read -r line || [[ -n $line ]]; do
    ((count += 1))
  done < "$tmp"
  printf 'Read %s lines\n' "$count"
else
  status=$?
  printf 'Source failed, code %s\n' "$status" >&2
  exit "$status"
fi
```

This checks producer status before reading the temp file while keeping variables in the parent shell. Control disk usage, permissions, and temp-file cleanup; `mktemp` details vary across platforms.

For huge sources or real-time streams, temp files may be unsuitable. Design an error-reporting protocol or use tools with APIs managing individual processes and streams.

## 20. PowerShell: Pipelines Are Not Bash Subshells by Default

PowerShell also uses `|`, yet pipelines between cmdlets normally pass **objects**, and sequential `ForEach-Object` does not by default spawn a child process like the last stage of a Bash pipeline.

Example in a PowerShell session:

```powershell
$count = 0

1..3 | ForEach-Object {
    $count += 1
}

Write-Output "Count: $count"
```

Typical output:

```text
Count: 3
```

Here `ForEach-Object`'s scriptblock executes in **the appropriate scope of the current call**, allowing `$count` to update. Never transfer Bash's "right side of pipe runs in a subshell" rule mechanically to PowerShell.

Normal `foreach` loops in PowerShell also update variables in the current scope:

```powershell
$total = 0
foreach ($n in 1..4) {
    $total += $n
}
Write-Output $total
```

Result is `10`. Still, **functions, scriptblocks invoked with `&`, jobs, and parallel pipelines** can establish different scopes/contexts. Examine how code is invoked, not just whether a pipe symbol appears.

## 21. PowerShell Has Its Own Scopes for Functions and Scriptblocks

Example with a scriptblock invoked via the `&` operator:

```powershell
$state = 'parent'

& {
    $state = 'child'
    Write-Output "Inside scriptblock: $state"
}

Write-Output "After scriptblock: $state"
```

Normally, `&` invokes the scriptblock in a child scope. Assigning `$state = 'child'` creates or updates a variable in the child scope, so the parent scope's variable remains `parent`.

Conversely, **dot-sourcing** executes the scriptblock in the current scope:

```powershell
$state = 'parent'

. {
    $state = 'changed'
}

Write-Output "After dot-sourcing: $state"
```

Result is `changed`. However, dot-sourcing lets code directly mutate variables and definitions in the current scope; do not overuse it just to update a counter.

For complex functions or scripts, an **explicit return value/output object** is usually easier to test than forcing code to mutate caller variables directly.

## 22. PowerShell `ForEach-Object -Parallel` and Jobs Are Different Cases

PowerShell 7 and later provide `ForEach-Object -Parallel` to run code across **separate runspaces**. Do not confuse it with sequential `ForEach-Object` in Section 20.

```powershell
$factor = 2

1..4 | ForEach-Object -Parallel {
    $_ * $using:factor
}
```

Results can be `2`, `4`, `6`, `8`, yet **completion order is not guaranteed**. `$using:factor` lets you pass a value from the caller via PowerShell's data-passing mechanism; it does not mean you can freely update ordinary parent-scope `$factor` from every runspace.

**Collect results** instead of relying on a shared counter variable:

```powershell
$results = 1..4 | ForEach-Object -Parallel {
    $_ * 2
}

Write-Output "Result count: $($results.Count)"
```

PowerShell jobs (such as `Start-Job`) have separate contexts; variable assignments inside a job do not update ordinary caller-session variables. Use **job result retrieval** mechanisms rather than assuming shared variables.

**Concurrency safety note:** PowerShell variable scopes, runspaces, and process environment are distinct. If multiple runspaces in the same process modify process-level environment variables or shared objects, race conditions can still occur. Never assume "ordinary variables aren't shared" isolates every kind of state.

## 23. PowerShell: Compute Results from the Pipeline Rather Than Mutating Shared Variables

PowerShell pipelines are convenient for transforming and **aggregating output**:

```powershell
$sum = (1..4 | Measure-Object -Sum).Sum
Write-Output "Sum: $sum"
```

Result:

```text
Sum: 10
```

Filtering and counting:

```powershell
$numbers = 1..10
$countEven = ($numbers |
    Where-Object { $_ % 2 -eq 0 } |
    Measure-Object).Count

Write-Output "Even count: $countEven"
```

Result is `Even count: 5`. No need to maintain `$count` inside a scriptblock that might later be moved to a parallel environment.

Output-driven design clarifies **data**, **transformations**, and **results**. Still, when an app needs sequential state (e.g., assigning sequence numbers in input order), a local counter in a sequential loop remains completely reasonable.

## 24. Command Chaining in PowerShell Is Not a Pipeline

In PowerShell, `;` separates statements. PowerShell 7 and later also have **pipeline chain operators** `&&` and `||` controlling subsequent execution based on success or failure status.

```powershell
$count = 0
$count += 1
Write-Output $count
```

Result is `1`, no pipeline needed.

In PowerShell 7:

```powershell
Write-Output 'first' && Write-Output 'second'
```

PowerShell 5.1 lacks `&&`/`||` syntax like PowerShell 7; when scripts must support both, use `if` or compatible conditionals.

**Never infer scope from the shape of an operator.** How a scriptblock/function/job is invoked and how the pipeline processes objects determine which context updates variables.

## 25. Bash vs. PowerShell Comparison Table

| Situation | Typical Bash | Typical PowerShell |
| --- | --- | --- |
| Data-processing loop right of `\|` | `while read` usually in subshell; parent variable unchanged | Sequential `ForEach-Object` usually updates caller-scope variable |
| Read file and maintain counter | `while ...; done < file` | `Get-Content file \| ForEach-Object { ... }` |
| Data-emitting command in separate process | Yes, e.g., `producer \| consumer` | Native programs are also external processes |
| Last element runs in parent shell | `lastpipe` is a conditional exception | Does not use Bash's `lastpipe` mechanism |
| Feeding data via process substitution | `<(producer)` can keep loop in parent shell | No direct Bash-equivalent syntax |
| Parallel / job | Separate processes or execution environments | Runspace/job with separate scope or process |
| Pipeline status | `PIPESTATUS`, `pipefail`, `$?` | `$?`, cmdlet errors, native exit codes per PowerShell rules |
| Verifiable design | Read in parent shell or emit output data | Collect object output and aggregate |

These descriptions reflect **typical behavior**. Shells, versions, job-control modes, and invocation methods can introduce exceptions. Test in the real target environment before relying on a specific execution model.

## 26. Case Study: Counting Error Lines in a Log

Suppose `app.log` contains:

```text
INFO start
ERROR connection
INFO retry
ERROR timeout
```

An error-prone Bash approach:

```bash
errors=0
grep 'ERROR' './app.log' |
while IFS= read -r line; do
  ((errors += 1))
done

printf 'Errors: %s\n' "$errors"
```

In typical Bash, output can be `Errors: 0` despite two matching lines.

**Approach A — read file directly in the current shell:**

```bash
errors=0

while IFS= read -r line || [[ -n $line ]]; do
  if [[ $line == *ERROR* ]]; then
    ((errors += 1))
  fi
done < './app.log'

printf 'Errors: %s\n' "$errors"
```

Output is `Errors: 2`. Fits when complex per-line logic is needed.

**Approach B — let a tool aggregate and print the result:**

```bash
errors=$(awk '/ERROR/ { count += 1 } END { print count + 0 }' './app.log')
printf 'Errors: %s\n' "$errors"
```

`awk` produces a count value; command substitution assigns it to the parent shell variable. Concise when only a single numeric result is needed.

**Approach C — PowerShell counting filtered items:**

```powershell
$errors = (Get-Content -LiteralPath '.\app.log' |
    Where-Object { $_ -match 'ERROR' } |
    Measure-Object).Count

Write-Output "Errors: $errors"
```

PowerShell processes string objects in the pipeline and then counts matching items.

If you only need to count `ERROR` lines on a system with `grep`, `grep -c ERROR app.log` is also reasonable. This case study used a loop specifically to highlight **parent shell state** vs. **data transferred through a pipe**.

## 27. Commonly Confused Bugs

| Symptom | Likely cause | Check / resolution |
| --- | --- | --- |
| `count` stays 0 after `producer \| while read` | Loop ran in Bash subshell | Print inside/outside loop; use redirection to keep variable |
| Reading from file keeps variable, via pipe loses it | Execution context changed | Compare `done < file` with `producer \| while` |
| `{ ...; }` group still loses variable in pipeline | Group is a pipeline component, subshell by default | Test standalone group or use redirection |
| Keeps variable on one host, fails on another | Different shell/`lastpipe`/job control | Check shebang, `shopt -p lastpipe`, and session mode |
| Process substitution keeps variable yet misses source error | Producer exit code does not become loop exit code | Check producer separately or use temp file |
| Pipeline returns 0 though left command failed | Takes last command's exit code | `PIPESTATUS` or `pipefail` |
| Script stops at `((count++))` | Initial expression value 0 yields non-zero exit code | Use `((count += 1))` for counters starting at 0 |
| PowerShell `ForEach-Object` keeps variable yet `-Parallel` doesn't | Different runspace/scope | Collect outputs; avoid relying on shared regular variables |
| PowerShell job doesn't update parent variable | Job executes in isolated context | Retrieve results via job API |
| `read` loop drops last line missing LF | `read` reports EOF | Use `read -r line \|\| [[ -n $line ]]` if needed |

## 28. Diagnostic Workflow When a Variable Does Not Change After a Pipeline

1. **Identify the actual shell:** Bash, Dash, ksh, zsh, or PowerShell; do not guess from the terminal window.
2. **Locate the variable assignment:** inside a function, loop, pipe, parentheses, command substitution, job, or runspace?
3. **Print values before–during–after** using non-sensitive test data to pinpoint where mutation happens.
4. **In Bash, check for subshells** via `BASHPID`, `BASH_SUBSHELL`, or comparing input redirection.
5. **Check `lastpipe` and job control** if behavior differs across machines.
6. **Verify the data source** actually prints lines, has trailing LFs, and `read` does not drop them.
7. **Check exit codes and stderr** of pipeline components; separate source failure from lost scope.
8. **In PowerShell, distinguish sequential, function/scriptblock, and `-Parallel`/job.**
9. **Choose a clean design:** read in parent scope, capture results via stdout, or aggregate pipeline objects.
10. **Test in the target environment:** IDE integrated terminals, Run/Debug, CI, and containers can use different shells/versions.

Do not rush to global variables to "fix" every case. A command interface that **explicitly returns results** depends far less on execution context than a pipeline stage trying to secretly mutate caller variables.

## 29. Practice Exercises

**Exercise 1 — Predict the value.** In typical Bash, what does `count=0; printf 'a\nb\n' | while read -r line; do ((count += 1)); done; printf '%s\n' "$count"` print? Explain the mechanism.

**Exercise 2 — Print inside/outside the loop.** Modify the snippet above to print `count` after every line inside the loop and once after the pipeline. Why do the values differ?

**Exercise 3 — Command grouping.** Set `mode=parent`, change it to `child` inside `( ... )` and `{ ...; }`. Compare when the group runs standalone vs. as the right side of a pipe.

**Exercise 4 — Reading a file.** Create a three-line test file. Use `while IFS= read -r line || [[ -n $line ]]` with `done < file` to count directly in the parent shell; test a final line missing LF.

**Exercise 5 — Process substitution.** Write `while ... done < <(printf 'a\nb\n')`. Why is the variable preserved yet you do not automatically know whether the producer succeeded?

**Exercise 6 — Arrays.** Read a file into an array with `mapfile -t`. Compare array element count with line count and memory limits.

**Exercise 7 — `lastpipe`.** In a Bash script supporting this option, compare behavior with `lastpipe` off vs. on and job control disabled. Why shouldn't `#!/bin/sh` scripts rely on this?

**Exercise 8 — `PIPESTATUS`.** Run `false | true`, save `PIPESTATUS` immediately into an array, and print both exit codes. Then enable `pipefail` to compare the overall status.

**Exercise 9 — Command chaining.** Write examples modifying `count` using `;`, `&&`, and `||`. Why don't they create pipelines on their own?

**Exercise 10 — Sequential PowerShell.** Set `$count = 0`, run `1..3 | ForEach-Object { $count += 1 }`, and print the variable. Compare with Bash `while` after a pipe.

**Exercise 11 — Parallel PowerShell.** In PowerShell 7+, use `ForEach-Object -Parallel` to double four numbers and collect results in an array. Why shouldn't you expect ordinary session variables to update from each runspace?

**Exercise 12 — Counting log errors.** Using the four lines from Section 26, implement three approaches: Bash reading the file in the parent shell, Bash using an aggregating tool, and PowerShell using `Where-Object`/`Measure-Object`.

**Exercise 13 — Failing source.** A producer prints two lines and returns non-zero. Explain why `while ... < <(producer)` can count 2 yet fail to prove the producer succeeded.

**Exercise 14 — Choosing a design.** When should you read a file directly, use process substitution, receive results via command substitution, or aggregate an object pipeline? Compare portability and error-checking capability.

## 30. Key Takeaways

- **In typical Bash, pipeline stages run in subshells**; variables changed in `producer | while read` usually do not update the parent shell.
- **Braces do not bypass pipelines**: a `{ ...; }` group after a pipe can still run in a subshell.
- **Use `done < file` or `done < <(producer)` to keep the loop in the parent shell** in Bash, yet check producer failures separately for process substitution.
- **`mapfile -t` reads lines into an array in the parent shell; `$(command)` captures short stdout results while stripping trailing LFs.**
- **`lastpipe` is a conditional Bash exception**, not a universal POSIX `sh` rule.
- **`;`, `&&`, and `||` are command-chaining operators**, not synonymous with `|`.
- **`pipefail` and `PIPESTATUS` inspect errors**, rather than propagating variable state across subshell boundaries.
- **Sequential PowerShell `ForEach-Object` differs from Bash pipelines**, while `-Parallel`/jobs and functions/scriptblocks have their own contexts.
- **Sustainable design passes data and returns results explicitly**, rather than relying on a pipeline stage mutating parent shell variables.

Understanding how **pipelines affect variable scope** helps you avoid wrong counts or lost state, inspect exit codes step by step, and write reliable Bash–PowerShell scripts across terminals, IDEs, containers, and CI/CD.
