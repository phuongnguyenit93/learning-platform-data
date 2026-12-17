# Command Grouping in the Current Shell vs. Subshells

In Bash, the two code snippets below look very similar:

~~~bash
count=0
{ count=1; }
printf 'count=%s\n' "$count"
~~~

~~~bash
count=0
( count=1 )
printf 'count=%s\n' "$count"
~~~

Yet the first snippet prints `count=1`, while the second prints `count=0`. Braces `{ ...; }` group commands in the **current shell environment**; parentheses `( ... )` create a **subshell environment** so changes inside do not return to the parent shell.

That is one of the most important distinctions when writing scripts: both look like "grouping multiple commands together", yet **variables, working directories, shell options, exit codes, and pipeline behavior** can differ. Misunderstanding this causes automation scripts that work when run command-by-command to fail inside pipelines, functions, subshells, or background jobs.

This lesson belongs to the **Pipelines and Command Chaining** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. Beyond Bash syntax, it clarifies process scope, environment variables, redirection, pipeline loops, exit status checking, and equivalent—though non-identical—constructs in PowerShell.

> **Scope:** Primary examples target Bash on Unix-like systems. `{ list; }` and `( list )` are also POSIX shell constructs, whereas features like `BASH_SUBSHELL`, `BASHPID`, `[[ ... ]]`, arrays, and `lastpipe` are Bash-specific. PowerShell and `cmd.exe` examples follow their own rules, not a literal character-for-character translation from Bash.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **grouping commands in the current shell** `{ list; }` from **grouping in a subshell environment** `( list )`.
- Explain why variable assignments, `cd`, `umask`, or toggling shell options inside the two groups affect the enclosing shell differently.
- Understand that a **subshell environment** does not mean "launching a new terminal window", nor should you always rely on PIDs alone to determine semantics.
- Group multiple commands under **one redirection**, one pipeline, or one `if`/`&&`/`||` condition.
- Read the **exit status** of command groups properly and handle early errors without masking earlier step failures.
- Recognize why a `while read` loop in a pipeline can lose variable updates in the parent shell, and know the remedies.
- Distinguish shell variables, `export` attributes, and the environment of **external processes**.
- Compare with PowerShell: `& { ... }` (child scope in same process), `. { ... }` (current scope), jobs/child processes; and `setlocal/endlocal` in Windows batch.
- Structure multi-step commands safely with paths containing spaces, log files, and temporary resources.

## 2. How Does "Command Grouping" Differ from "Spawning a Process"?

A **command group** is a syntactic construct that makes the shell treat multiple statements as **one compound command** when applying redirections, conditionals, or pipelines.

Example:

~~~bash
{ printf '%s\n' alpha; printf '%s\n' beta; } | wc -l
~~~

On the left of `|` is **one command group**; both `printf` commands write to the stdout connected to `wc -l`. `wc` receives two lines and normally prints `2`.

However, putting two commands in the same group **does not mean** everything runs in a single process:

- `{ ...; }` itself **does not require spawning a subshell merely to group commands**.
- An **external** command inside the group can still spawn its own process, such as `sort` or `git`.
- If the group sits in a **pipeline**, runs in the background, or appears in another context requiring a subshell, Bash may use a subshell environment even when grouped with `{ ...; }`.
- `( ... )` specifies **subshell environment semantics**: internal environment modifications do not return to the parent shell.
- Subshell semantics do not promise that every POSIX environment must allocate a distinct OS PID under all shell optimizations.

Overview:

~~~mermaid
flowchart TD
    A["Command group in Bash"] --> B{"Group syntax?"}
    B -->|" { list; } "| C["Does not require subshell merely for grouping"]
    B -->|" ( list ) "| D["Executes in a subshell environment"]
    C --> E["Builtins can modify the current shell"]
    D --> F["Variable/cwd/option changes do not return to parent"]
    E --> G["If in pipeline/background, context may create subshell"]
~~~

**Core insight:** Distinguish **grouping syntax**, **shell scope**, and **OS processes** instead of using a single word "subprocess" for every situation.

## 3. Brace Grouping: `{ list; }`

Basic form in Bash:

~~~bash
{
  printf '%s\n' 'Step 1'
  printf '%s\n' 'Step 2'
}
~~~

Or single-line:

~~~bash
{ printf '%s\n' 'Step 1'; printf '%s\n' 'Step 2'; }
~~~

`{` and `}` are **reserved words** in shell grammar, not arbitrary grouping symbols that can touch adjacent text. Typical syntax requirements:

1. Include **spaces or valid delimiters** around braces so the shell recognizes the reserved words.
2. Terminate the command list **properly before `}`**: with `;` or a newline.
3. Multiple lines inside do not require extra `;` at line ends since newlines already separate commands.
4. Braces for command grouping **are not** braces in `${variable}` or `{a,b}`.

Example table:

| Syntax | Meaning |
| --- | --- |
| `{ echo one; echo two; }` | Valid: group of two commands |
| `{ echo one; }` | Valid: single command in group |
| `{ echo one; echo two }` | Usually a **syntax error**, missing terminator before `}` |
| `{echo one;}` | Not standard grouping: reserved words not separated |
| `{ echo one;` then newline `}` | Valid: closing brace on next line |
| `${name}` | Parameter expansion, **not** a command group |
| `{one,two}` | Brace expansion in valid contexts, **not** grouping |

### No subshell merely from using braces

~~~bash
color='blue'

{
  color='green'
  printf 'Inside group: %s\n' "$color"
}

printf 'After group: %s\n' "$color"
~~~

Result:

~~~text
Inside group: green
After group: green
~~~

The assignment inside the group modifies the **currently running shell's variable**. Braces only group statements; they **do not create function-style local variable scope**.

## 4. Parenthesis Grouping: `( list )`

Bash executes this form in a **subshell environment**:

~~~bash
(
  printf '%s\n' 'Step 1'
  printf '%s\n' 'Step 2'
)
~~~

Or:

~~~bash
( printf '%s\n' 'Step 1'; printf '%s\n' 'Step 2' )
~~~

In the single-line form, no `;` is required right before `)` if grammar unambiguously ends the list. `(` and `)` are syntax operators with different tokenization rules from braces.

### Variable changes do not return to the parent shell

~~~bash
color='blue'

(
  color='green'
  printf 'Inside subshell: %s\n' "$color"
)

printf 'After subshell: %s\n' "$color"
~~~

Result:

~~~text
Inside subshell: green
After subshell: blue
~~~

The subshell **inherits enough initial state from the parent shell** to execute the group's code, yet assignments inside modify only the **subshell environment**.

Note: initial state includes **unexported shell variables**, not only environment variables visible to external programs. This is an important difference between "forking a shell environment" and "launching an external program with only the exported environment".

### Parentheses are not arithmetic evaluation

Distinguish:

~~~bash
( printf '%s\n' 'subshell group' )

value=$((2 + 3))
printf '%s\n' "$value"
~~~

`( list )` is a subshell group. `$((expression))` is **arithmetic expansion** returning the calculated value. Do not confuse the two because of similar parentheses.

## 5. Quick Comparison: Current-Shell Group vs. Subshell

| Property | `{ list; }` | `( list )` |
| --- | --- | --- |
| Purpose | Group commands in current context | Group commands in subshell environment |
| Creates new environment semantics automatically? | **No** | **Yes** |
| Shell variable assignments | Can affect enclosing shell | Never return to enclosing shell |
| `cd` changing working directory | Can change enclosing shell | Changes only inside subshell |
| `export` / `unset` | Alters enclosing shell state | Alters only subshell environment |
| `umask` / shell options | Can persist after group | Normally do not return to parent |
| Apply redirection to whole group | Yes | Yes |
| Can be a pipeline component | Yes | Yes |
| Normal exit status | Status of last command executed in group | Status of last command executed in subshell |
| Portable to POSIX `sh` | Yes | Yes |
| Isolates file/network side effects automatically? | No | **No** — isolates shell state only, does not undo side effects |

The last row is critical: **a subshell is not a sandbox**. Deleting files, writing logs, calling networks, or creating resources inside a subshell still produces real external effects.

## 6. Variable Scope: Values, `export`, and External Programs

Test both kinds of variables:

~~~bash
local_text='from-parent'
export APP_MODE='staging'

(
  printf 'Shell variable: %s\n' "$local_text"
  printf 'Exported variable: %s\n' "$APP_MODE"
)
~~~

In Bash, the subshell can read both `local_text` (unexported) and `APP_MODE` (exported), because it starts from the parent shell's state.

However, an **external program launched with a normal environment** sees only variables placed in the environment. Example:

~~~bash
unset DEMO_ONLY
DEMO_ONLY='private-shell-value'

bash -c 'printf "Child Bash env: <%s>\n" "${DEMO_ONLY-}"'
# Child Bash env: <>

export DEMO_ONLY
bash -c 'printf "Child Bash env: <%s>\n" "${DEMO_ONLY-}"'
# Child Bash env: <private-shell-value>
~~~

First, `DEMO_ONLY` is an **internal variable of the parent shell** and unexported, so a fresh `bash -c` process does not receive it via environment. Second, `export` places the variable in child processes' environments.

### Combining subshell and `export` to isolate temporary configuration

~~~bash
APP_MODE='development'

(
  export APP_MODE='test'
  bash -c 'printf "Child inside subshell: %s\n" "$APP_MODE"'
)

printf 'Parent Bash: %s\n' "$APP_MODE"
~~~

Output:

~~~text
Child inside subshell: test
Parent Bash: development
~~~

A subshell supplies a custom environment to processes launched **inside it**, without keeping the `APP_MODE` change in the parent shell.

**Remember:** `export` does not spawn a process by itself. It marks the variable so subsequent child programs receive it in their environment.

## 7. Working Directory: `cd` Is the Easiest Test to See

`cd` is a shell builtin because it must change the **calling shell's working directory**. Compare:

~~~bash
start_dir=$PWD

{
  cd /tmp || exit 1
  printf 'Inside brace group: %s\n' "$PWD"
}

printf 'After group: %s\n' "$PWD"
~~~

On systems with `/tmp`, the shell's `PWD` **changed to `/tmp`** after the group. If running in an interactive session, you must return to `"$start_dir"` manually; to avoid altering an important session, run brace-group tests **inside an outer test subshell** as in later examples.

Same operation with parentheses:

~~~bash
start_dir=$PWD

(
  cd /tmp || exit 1
  printf 'Inside subshell: %s\n' "$PWD"
)

printf 'After subshell: %s\n' "$PWD"
~~~

Result:

~~~text
Inside subshell: /tmp
After subshell: <initial directory>
~~~

### Safe pattern for running multiple commands in another directory

~~~bash
project_dir='/home/lan/My Project'

(
  cd -- "$project_dir" || exit 1
  printf 'Working in: %s\n' "$PWD"
  git status --short
)
status=$?

printf 'Subgroup exit=%s; parent shell at %s\n' "$status" "$PWD"
~~~

The path and Git command are illustrative—substitute an actual repository. Useful traits:

- Quoting `"$project_dir"` protects paths with spaces.
- `cd -- "$project_dir" || exit 1` prevents **running Git in the wrong directory** if `cd` fails.
- `exit 1` exits only the parenthesis subshell, **without forcing the parent terminal to close**.
- `$?` afterward reflects the subshell's exit status, not merely what printed on screen.

### Careful with `exit` inside braces

The line below is an **example to avoid in interactive shells**:

~~~bash
# Do not run directly in a terminal if you do not want to exit the shell:
# { cd /invalid-path || exit 1; printf 'never\n'; }
~~~

Because `{ ...; }` does not create a subshell for grouping, `exit` can **terminate your active shell**. Inside functions, consider `return`; when isolation is desired, use `( ... )` and inspect its return status.

## 8. `umask`, Shell Options, `IFS`, and Other Shell State

Not only variables and `cd`: many shell state changes persist or stay isolated accordingly.

### `umask`

`umask` affects default permissions for files/directories created by the shell and child processes per system rules.

~~~bash
before=$(umask)

(
  umask 077
  printf 'Umask in subshell: %s\n' "$(umask)"
)

printf 'Umask after subshell: %s\n' "$(umask)"
~~~

The value afterward remains the parent shell's configuration. Yet with braces:

~~~bash
# Test inside an outer subshell so the real session isn't altered.
(
  {
    umask 077
    printf 'Umask after brace group: %s\n' "$(umask)"
  }
  printf 'Still in same outer subshell: %s\n' "$(umask)"
)
~~~

the `umask 077` change remains active **in the outer subshell** after the brace group ends.

### Shell options

~~~bash
(
  set -u
  printf 'nounset option enabled in subshell\n'
)

# Parent shell does not have nounset enabled by the subgroup.
~~~

With braces, `set -u`, `set -e`, or `set -o pipefail` can continue affecting commands **after `}`** in the current shell. When using a brace group to "try an option", restore state afterward or wrap the whole test inside `( ... )`.

### `IFS` and shell-behavior control variables

`IFS` affects word splitting and input parsing in Bash. Changing it in `{ ...; }` can break subsequent commands if not restored. Inside `( ... )`, that change stays isolated to the subshell.

**Note:** Even when shell state is isolated, created files, network calls, or launched external programs are not automatically "rolled back".

## 9. One Redirection for Multiple Commands

This is one of the most practical uses of grouping.

### Writing stdout of an entire group to one file

~~~bash
{
  printf 'Timestamp: %s\n' "$(date -u)"
  printf 'Mode: %s\n' "${APP_MODE-development}"
  printf 'Done\n'
} > report.txt
~~~

All three commands write stdout to the **same target `report.txt`**. No need to repeat `> report.txt` on every line.

By default, `> report.txt` **creates or overwrites** the target file. To append instead, use:

~~~bash
{
  printf 'Start\n'
  printf 'End\n'
} >> report.txt
~~~

### Redirection does not create a subshell

~~~bash
flag='before'

{
  flag='after'
  printf 'Flag inside group: %s\n' "$flag"
} > /dev/null

printf 'Flag after group: %s\n' "$flag"
~~~

The final output is `Flag after group: after`. Attaching `> /dev/null` only changes the group's stdout for its duration—it **does not alter variable-scoping behavior** of `{ ...; }`.

### Redirecting stderr separately

~~~bash
{
  printf 'DATA\n'
  printf 'ERROR\n' >&2
} > output.log 2> error.log
~~~

- Group stdout goes into `output.log`.
- Group stderr goes into `error.log`.
- Both files may be written even if a step fails; check status separately.

This syntax follows the same left-to-right redirection rules as simple commands. When saving stderr for diagnostics, **never accidentally merge stderr into CSV/JSON stdout data**.

## 10. Command Groups as One Side of a Pipeline

Example:

~~~bash
{
  printf '%s\n' 'info: start'
  printf '%s\n' 'error: broken'
  printf '%s\n' 'info: done'
} | grep -F 'error:'
~~~

Output:

~~~text
error: broken
~~~

`|` connects the stdout of the **entire group** to `grep`'s stdin. Yet here is a special twist: **the brace group is now an element of a pipeline**.

In typical Bash, each element of a multi-command pipeline runs in a **subshell environment** (with exceptions for the last element when `lastpipe` is enabled and its conditions hold). Therefore:

~~~bash
flag='before'

{ flag='after'; printf '%s\n' "data"; } | cat

printf 'Flag after pipeline: %s\n' "$flag"
~~~

Normally:

~~~text
data
Flag after pipeline: before
~~~

Even though the left syntax is `{ ...; }`, the group ran in a **pipeline context** with a subshell environment; the `flag='after'` assignment does not return to the parent shell.

**Important conclusion:** Saying "braces do not create a subshell" is true **of the grouping syntax itself**, yet **never ignore surrounding context** such as pipelines or background jobs.

## 11. `while read` Loops at the End of a Pipeline and Counters

This is a classic Bash mistake:

~~~bash
count=0

printf '%s\n' alpha beta |
  while IFS= read -r line; do
    count=$((count + 1))
  done

printf 'count=%s\n' "$count"
~~~

In default typical Bash operation, the final output is `count=0`. The `while` loop is the **last pipeline element**, yet usually runs in a subshell environment. The outer `count` stays unchanged.

### Does wrapping the loop in braces fix it?

~~~bash
count=0

printf '%s\n' alpha beta | {
  while IFS= read -r line; do
    count=$((count + 1))
  done
}

printf 'count=%s\n' "$count"
~~~

Usually **still `count=0`**. Braces do not eliminate pipeline subshell behavior.

### Option 1: Bash process substitution

~~~bash
count=0

while IFS= read -r line; do
  count=$((count + 1))
done < <(printf '%s\n' alpha beta)

printf 'count=%s\n' "$count"
~~~

Typical output: `count=2`. The `while` loop runs in the current shell context while the producer feeds `<(...)`.

**Limitation:** The exit status of the producer inside process substitution **is not automatically rolled into** the loop's exit status. If verifying the producer succeeded is mandatory, design a separate check.

### Option 2: Capture results via stdout instead of mutating parent variables

~~~bash
count=$(
  printf '%s\n' alpha beta |
    wc -l
)
printf 'count=%s\n' "$count"
~~~

With the sample data, `wc -l` prints `2` and command substitution returns the result for assignment. This is often simplest when the goal is just **counting lines**. For production pipelines, consider `pipefail` and component error checks.

### Option 3: Bash `lastpipe` — not portable by default

Bash supports:

~~~bash
shopt -s lastpipe
~~~

Under suitable conditions when job control is inactive, the **last** element of a pipeline can run in the **current shell**. That allows `count` to update as hoped.

However:

- `lastpipe` is Bash-specific, not POSIX `sh`.
- Depends on job-control configuration/shell context.
- Applies only to the last element; does not unify all pipeline elements into one scope.
- Automation scripts should not implicitly assume hosts have this option enabled.

When predictable behavior across environments is needed, prefer an explicit mechanism rather than relying on a hidden shell option.

## 12. Command Substitution `$(...)` Also Has Its Own Environment

Command substitution captures a command group's stdout as a **text value**:

~~~bash
current_dir=$(
  cd /tmp || exit 1
  pwd
)

printf 'Computed: %s\n' "$current_dir"
printf 'Current shell still at: %s\n' "$PWD"
~~~

Bash executes `$(...)` contents in a **subshell environment**. Even though `cd` inside changes directories for commands within the substitution, it does not change the parent shell's working directory.

Additionally:

- `$(...)` expands to the **stdout** of the command/group.
- **Trailing** newline characters in output are stripped per Bash command-substitution rules.
- If expanded **unquoted**, the result undergoes word splitting and pathname expansion.
- The substitution's exit code can be observed in contexts like a plain assignment, yet is easily masked if mixed with other commands or variable declarations in the same statement.

Example:

~~~bash
if output=$(printf '%s\n' alpha beta); then
  printf 'Output: <%s>\n' "$output"
else
  printf 'Failed to capture output\n' >&2
fi
~~~

Note on `set -e`: Bash has special rules during command substitution and under certain modes can alter `errexit` inheritance. Do not rely on `set -e` as a guarantee that any error inside `$(...)` automatically terminates the whole script.

## 13. Background Jobs and `&`: Do Not Confuse with Current-Shell Groups

In Bash:

~~~bash
( sleep 1; printf 'Job finished\n' ) &
job_pid=$!

wait "$job_pid"
status=$?
printf 'Background job status=%s\n' "$status"
~~~

`( ... )` puts multiple commands into a subshell environment; `&` tells the shell to run the group **in the background**. `$!` normally holds the PID associated with the most recently launched background job, and `wait` waits and collects its status.

Even when using braces:

~~~bash
flag='parent'

{ flag='background'; printf 'Background work\n'; } &
wait "$!"

printf 'Flag after background group: %s\n' "$flag"
~~~

`flag` in the parent shell normally remains `parent`. Because **background execution** puts the group in a context with no direct path to update parent shell variables.

### Background does not mean errors are automatically reported back

Without calling `wait` or properly collecting status, a script can keep moving while the job still runs or miss its failure. Jobs and process substitutions have different PID rules; never assume `$!` is a universal tracker for every auxiliary process.

**Do not confuse** trailing `&` with `&>` (redirecting stdout and stderr in Bash) or `|&` (piping stdout and stderr).

## 14. Command Groups in `if`, `&&`, and `||`

A group has an **exit status** like other compound commands: on normal completion, the status is typically the **exit code of the last command executed in the group**.

~~~bash
{ false; true; }
printf 'status=%s\n' "$?"
~~~

Result:

~~~text
status=0
~~~

`false` failed yet `true` succeeded, so the group's status is 0. This holds for subshells too:

~~~bash
( false; true )
printf 'status=%s\n' "$?"
~~~

Key takeaway: **grouping does not automatically require every command in the group to succeed**.

### Use `&&` to require all necessary steps to succeed

~~~bash
if {
  test -r ./input.txt &&
  grep -F 'READY' ./input.txt > /dev/null
}; then
  printf 'Input valid and READY present\n'
else
  printf 'Missing file, unreadable, or no READY\n' >&2
fi
~~~

Because `test ... && grep ...` returns 0 only when **both conditions** succeed, `if` accurately reflects the example's contract. If the file exists yet `grep` finds no `READY`, that may be a business "no match" condition rather than a system error.

### `set -e` has many exceptions

~~~bash
set -e
~~~

`errexit` can exit the shell on command failures, yet **does not apply uniformly** in contexts like `if` conditions, `&&`/`||` lists, and pipelines. Never assume:

~~~bash
{ step1; step2; step3; }
~~~

automatically verifies all three steps succeeded just because you used braces or `set -e`. When results matter, use **explicit conditionals**, record statuses, and handle errors at each meaningful step.

## 15. `return` and `exit` Do Not Do the Same Thing

In Bash:

- `exit N` terminates the **shell executing it** (or subshell if inside a subshell).
- `return N` exits a **function** or **sourced** script when used in a valid context.
- `break`/`continue` control **loops**, not "exiting a brace group on its own" by default.

### Inside a function

~~~bash
check_project() {
  {
    [[ -d "$1" ]] || return 2
    printf 'Directory found: %s\n' "$1"
  }
}

if check_project /tmp; then
  printf 'Check succeeded\n'
else
  printf 'Check failed\n' >&2
fi
~~~

`return 2` inside a brace group inside a **function** returns from the function rather than continuing to the subsequent `printf` in the group. If you replace the braces with `( ... )`, execution scope and `return`/exit handling must be evaluated per context; never treat `return` as a universal subshell-exit command.

### Do not use `exit` in a current-shell group just to "skip remaining steps"

Running `exit 1` inside `{ ...; }` in an interactive shell can **close your terminal session**. For temporary tasks needing error isolation, use `( ... )` or a **function** with explicit return codes.

## 16. Grouping Does Not Create Function-Style "Local Variables"

Terms easily confused:

- **Group**: `{ ...; }` only groups commands; creates no local variable scope.
- **Subshell**: `( ... )` creates an environment with its own state copy.
- **Function**: a Bash function can use `local` to declare variables scoped to the function.
- **Environment variable**: a variable marked with `export` so external programs receive it via environment.
- **Process**: an OS execution entity with its own PID and resources.

Function local variable example:

~~~bash
value='outer'

demo() {
  local value='inner'
  {
    value='updated-inner'
  }
  printf 'Inside function: %s\n' "$value"
}

demo
printf 'Outside function: %s\n' "$value"
~~~

Result:

~~~text
Inside function: updated-inner
Outside function: outer
~~~

Here **`local` creates the function's variable boundary**; the brace group merely operates on the existing local variable. The `local` keyword is a feature of Bash and certain other shells, **not guaranteed by POSIX `sh`**.

When data must return from a function or subshell, pick an explicit transfer path: stdout, a variable assigned in the same scope, or another communication channel. Never expect a variable in a child process to directly mutate a parent variable.

## 17. Observing Subshells with `BASHPID`, `$$`, and `BASH_SUBSHELL`

Bash provides special variables to observe the execution environment:

~~~bash
printf 'Parent: $$=%s, BASHPID=%s, BASH_SUBSHELL=%s\n' \
  "$$" "$BASHPID" "$BASH_SUBSHELL"

(
  printf 'Child:  $$=%s, BASHPID=%s, BASH_SUBSHELL=%s\n' \
    "$$" "$BASHPID" "$BASH_SUBSHELL"
)
~~~

In typical Bash:

- `$$` can keep the **root shell's PID** even when code runs inside `( ... )`.
- `BASHPID` reports the PID of the **executing Bash process** and can differ from `$$` inside subshells.
- `BASH_SUBSHELL` reports the nesting depth of subshell environments as tracked by Bash; it normally increments inside `( ... )` and related contexts.

**Never use `$$` alone to conclude "there is no subshell"**: it can hold the exact same value in parent and child. Furthermore, optimizations, Bash versions, and command contexts can affect PID details. When reasoning about script correctness, prioritize **variable/cwd isolation semantics** over guessing from a PID number.

### A subshell is not a new terminal window

Running `( ... )` **does not open a new terminal**. It is a shell execution mechanism for isolating command environments. Opening a separate terminal is a GUI application task, not a built-in effect of parentheses.

## 18. Traps, Signal Handling, and Cleanup

Bash lets you use `trap` to define handlers for signals or events such as `EXIT`:

~~~bash
(
  tmpdir=$(mktemp -d) || exit 1
  trap 'rm -rf -- "$tmpdir"' EXIT

  printf 'Working in %s\n' "$tmpdir"
  printf 'example\n' > "$tmpdir/output.txt"
)
~~~

This pattern creates and cleans up **only the temp directory created by the subshell itself**. In real scripts, ensure `tmpdir` succeeded and cannot be overwritten before deletion. Never copy `rm -rf` onto arbitrary paths or unverified user inputs.

**Why register `trap` inside the subshell:** inheritance/reset rules for trap handlers across subshells have many subtleties depending on trap type, Bash version, and context. When a child job owns its own resources, set up **cleanup inside the execution scope owning those resources**, rather than assuming a parent shell's trap will handle cleanup for the child.

### When should you avoid subshells for "rollback"?

A subshell isolates only shell state such as variables or working directory; it **does not undo** file writes/deletions, HTTP requests, database mutations, or side-effecting programs. If a workflow needs real rollback, design application-level transactions or compensating actions.

## 19. Bash vs. POSIX `sh`: Which Parts Are Portable?

Both primary constructs are POSIX shell syntax:

~~~sh
{ printf '%s\n' one; printf '%s\n' two; }

( cd /tmp || exit 1; pwd )
~~~

Basic portable points:

- `{ list; }` groups commands without requiring a subshell on its own.
- `( list )` uses a subshell environment.
- Redirections can attach to a group.
- Both can serve as pipeline elements or conditions.

However, **never assume** all Bash-specific features are portable:

| Feature | Bash | POSIX `sh` |
| --- | --- | --- |
| `{ list; }` | Yes | Yes |
| `( list )` | Yes | Yes |
| `NAME=value`, `export`, `cd` | Yes | Yes per POSIX |
| `[[ ... ]]` | Yes | Not guaranteed |
| Bash indexed arrays | Yes | Not guaranteed |
| `BASH_SUBSHELL`, `BASHPID` | Yes | No |
| `lastpipe` | Yes | No |
| `PIPESTATUS` | Yes | No |
| `< <(producer)` | Yes in Bash | No |
| `local` inside functions | Yes | Not guaranteed |

If a script uses Bash-specific features, declare the interpreter explicitly:

~~~bash
#!/usr/bin/env bash
~~~

On Unix-like systems, execute with `bash ./script.sh` or run an executable script directly. If you run `sh ./script.sh`, you are asking **`sh` to interpret the code**, which will not switch to Bash solely because of the shebang.

### POSIX subshell environment does not guarantee a new OS PID

The standard primarily specifies **effects on shell state**, not how many processes an implementation forks in every case. When evaluating portability, care about **whether variables/cwd/options mutate the parent** rather than counting OS `fork` calls.

## 20. PowerShell: `& { }` and `. { }` Are Not Fully Equivalent

In PowerShell, `{ ... }` creates a **script block**. When invoking a script block, the invocation operator determines **scope**.

### Call operator `&`: child scope in the same PowerShell process

~~~powershell
$value = 'outer'

& {
    $value = 'inner'
    Write-Output "Inside: $value"
}

Write-Output "After: $value"
~~~

Normally:

~~~text
Inside: inner
After: outer
~~~

`& { ... }` runs the script block in a **child scope**, so variable assignments generally do not modify parent-scope variables. However, this **does not spawn a new PowerShell process** and is **not fully equivalent to Bash `( ... )`**.

### Dot-sourcing `. { }`: current scope

~~~powershell
$value = 'outer'

. {
    $value = 'inner'
    Write-Output "Inside: $value"
}

Write-Output "After: $value"
~~~

Normally:

~~~text
Inside: inner
After: inner
~~~

A dot followed by a space `. { ... }` runs the script block in the **current scope**. This resembles the "assignments persist outward" idea of Bash `{ ...; }`, though PowerShell's full scoping rules differ from Bash.

### Important: child scope does not isolate `$env:...`

In PowerShell, `$env:NAME` belongs to the **PowerShell process's environment**. Therefore, environment changes persist after `& { ... }` finishes even though ordinary PowerShell variable assignments do not leak to the parent scope.

~~~powershell
$previous = [Environment]::GetEnvironmentVariable(
    'DEMO_SCOPE', 'Process'
)

try {
    & {
        $env:DEMO_SCOPE = 'inside-scriptblock'
    }

    Write-Output "After scriptblock: $env:DEMO_SCOPE"
}
finally {
    [Environment]::SetEnvironmentVariable(
        'DEMO_SCOPE', $previous, 'Process'
    )
}
~~~

This snippet explicitly restores the environment value after testing. It illustrates **child scope ≠ child process**: `& { ... }` creates a PowerShell variable scope, not an OS environment copy like a Bash subshell.

### PowerShell `( ... )` is not a Bash subshell

In PowerShell, parentheses are mainly used for **expression grouping**:

~~~powershell
$result = (2 + 3) * 4
Write-Output $result
~~~

Do not use PowerShell `( ... )` like Bash `( list )` to isolate variables and `cd`. For a child scope, use a script block with `&`; for an **isolated process environment**, launch a separate process with an appropriate mechanism.

## 21. PowerShell: Child Scope, Child Process, and Jobs

Comparison table:

| PowerShell mechanism | Variable scope | Spawns new process? | Affects `$env:NAME` in parent PowerShell? |
| --- | --- | --- | --- |
| `& { ... }` | Child scope | **No** new process required | Yes, because same process |
| `. { ... }` | Current scope | **No** | Yes |
| `Start-Job -ScriptBlock { ... }` | Job with own execution environment | Usually uses separate PowerShell process for standard process jobs | Does not mutate parent's environment |
| `Start-Process ...` | Program launched outside current PowerShell | Yes | Does not mutate parent's environment |
| `& git ...` | Invoke native executable | Runs native program per runtime | Native program does not mutate parent's environment |

`Start-Job` has its own environment, version, and result-serialization details. Never expect variable assignments inside a job to appear in the calling script automatically. To retrieve data from a job, use `Receive-Job` or a job-specific protocol.

### Example job returning results

~~~powershell
$job = Start-Job -ScriptBlock {
    $number = 21
    $number * 2
}

try {
    Wait-Job $job | Out-Null
    Receive-Job $job
}
finally {
    Remove-Job $job -Force
}
~~~

Output is normally `42`. This **returns data via job output**, not by assigning `$number` into the caller's scope.

### Do not confuse PowerShell pipelines with Bash subshells

Pipelines between PowerShell cmdlets normally pass **objects** and have different scoping behavior from Bash pipelines. Never assume that because Bash `cmd | while` can run a subshell, PowerShell `Get-Content | ForEach-Object` must use a child process the same way. Check the scope/runtime behavior of the specific PowerShell cmdlet.

## 22. Windows Command Prompt: Parentheses Group Commands Without Creating Scope

In `cmd.exe`, a command block:

~~~bat
@echo off
set "MODE=outer"

(
    set "MODE=inner"
)

echo MODE=%MODE%
~~~

normally produces `MODE=inner`, because **parentheses in batch do not automatically isolate the environment**. They resemble current-context grouping more than Bash's `( ... )` subshell.

To isolate environment changes **in batch**, use `setlocal` and `endlocal`:

~~~bat
@echo off
set "MODE=outer"

setlocal
set "MODE=inner"
echo In local environment: %MODE%
endlocal

echo After endlocal: %MODE%
~~~

Typical output:

~~~text
In local environment: inner
After endlocal: outer
~~~

**Note on `cmd.exe` parenthesized blocks:** `%MODE%` inside a parenthesized block can be expanded **when the entire block is parsed**, before inner commands update the variable. To read updated values step-by-step inside a block, learn *delayed expansion* `!MODE!` and the risks of literal `!` characters in data.

`setlocal/endlocal` is a **batch/`cmd.exe`** mechanism, unlike Bash `local` in functions or `( ... )` subshells.

## 23. Grouping Syntax in Pipelines and Operator Precedence

Bash operators must be parsed by **syntactic structure**, not merely read left-to-right like prose.

### A group feeding a pipeline

~~~bash
{ printf '%s\n' first; printf '%s\n' second; } | sort
~~~

Both commands connect to `sort`.

### Only the last command enters the pipeline if not grouped properly

~~~bash
printf '%s\n' first
printf '%s\n' second | sort
~~~

`sort` receives only the second command's stdout. `first` goes directly to the shell/terminal's stdout; it does not enter `sort`.

### Grouping multiple steps into a single condition

~~~bash
if (
  printf '%s\n' 'phase: start'
  test -r ./config.txt
); then
  printf 'Configuration available\n'
else
  printf 'Configuration unavailable\n' >&2
fi
~~~

`test -r` is the last command in the subshell group, so its exit code decides the `if` branch. `phase: start` still prints to stdout, yet its printing success does not decide the conditional branch.

When **all** steps must succeed, use `&&` or separate conditionals; never treat the last command's status as proof every earlier step succeeded.

## 24. Practical Pattern: CLI Report Without Altering Parent Environment

Example of a Bash script that works inside a project directory, sets a temporary environment variable, runs two checks, saves combined stdout/stderr, and reports status to the parent shell.

~~~bash
#!/usr/bin/env bash
set -u

project_dir="${1:?Project directory required}"
report_file="${2:?Report path required}"

if (
  cd -- "$project_dir" || exit 2
  export APP_MODE='diagnostic'

  printf 'PWD=%s\n' "$PWD"
  printf 'APP_MODE=%s\n' "$APP_MODE"

  git status --short || exit 3
  git rev-parse --show-toplevel || exit 4
) > "$report_file" 2>&1; then
  printf 'Report succeeded: %s\n' "$report_file"
else
  status=$?
  printf 'Report failed with code %s; see %s\n' \
    "$status" "$report_file" >&2
  exit "$status"
fi
~~~

Explanation:

1. `project_dir` and `report_file` come from positional parameters and require non-empty values.
2. `( ... )` isolates `cd` and `APP_MODE` from the calling shell **inside script execution**. Even if the script is `source`d into the current shell, it avoids leaving those changes behind.
3. `cd ... || exit 2` prevents Git commands from running in the wrong directory.
4. `git ... || exit N` checks each operation rather than trusting only the last command's status.
5. `> "$report_file" 2>&1` applies to the **entire subshell group**, collecting stdout and stderr into one file.
6. `if (...) ; then ... else ...` reads the group's exit status to print clear messages.
7. Quotes around paths preserve spaces when passed to `cd` or redirections.

**Limitation to note:** Redirection opens `report_file` before the group runs and can **overwrite an existing file**, even if the group fails. When report data is critical, use a temp file and rename after successful completion. Never set `report_file` to a source file or important repository file.

**Security:** Never write environment variables containing tokens/passwords into reports. Diagnostic mode can print sensitive information; select paths and log permissions carefully.

## 25. Brace-Group Pattern: Logging in the Current Session

When you **want assignments to remain active**, yet want to redirect multiple commands' output to one destination:

~~~bash
last_stage='not-started'

{
  last_stage='prepare'
  printf 'Stage: %s\n' "$last_stage"

  last_stage='complete'
  printf 'Stage: %s\n' "$last_stage"
} >> progress.log

printf 'Last stage in current shell: %s\n' "$last_stage"
~~~

The final value is `complete` because the brace group does not isolate variables. Use this pattern when preserving shell state is **intentional**, not when testing temporary changes.

In production scripts, if failure can happen between `prepare` and `complete`, define policies for state and exit codes; logging does not guarantee transactional completion.

## 26. Common Pitfalls and How to Diagnose Them

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Variable changed after `{ ...; }` | Braces run in current shell | Use `( ... )` to isolate; or declare `local` in a function |
| Variable **unchanged** after `( ... )` | Subshell has its own state copy | Return data via stdout/file or redesign |
| Variable unchanged despite brace group in pipeline | Pipeline can run group in subshell | Look at `lastpipe`; use process substitution or return stdout |
| `cd` leaves terminal in new directory unexpectedly | Used `{ cd ...; }` in current session | Wrap temporary work in `( cd ...; ... )` |
| Terminal closes on error | `exit` in brace group in interactive shell | Use subshell/function/`return` appropriately |
| Group reports success though first step failed | Normal exit status is last command's | Check every step using `&&`/`if` |
| Grouping syntax error at `}` | Missing `;`/newline or space separating reserved word | Write `{ command; }` |
| `source`ing a script alters current environment | `source` runs in current shell | Check contract; use subshell or execute as separate process |
| PowerShell `& { ... }` still alters env var | PowerShell child scope shares same process | Restore `$env:...` or use a true child process |
| `( ... )` in PowerShell doesn't isolate vars like Bash | Parentheses group expressions | Use `& { ... }` or separate process as needed |
| `cmd.exe` `(...)` block keeps `set` changes | Parentheses do not isolate environment | Use `setlocal/endlocal` |
| Batch reads old value inside parenthesized block | `%var%` expanded when block is parsed | Learn delayed expansion and proper quoting |
| Group in pipeline loses failure info | Default pipeline status omits non-last errors | Bash `pipefail`/`PIPESTATUS` or check steps individually |
| Subshell ran yet files still changed | Subshell is not a sandbox | Design rollback/atomic writes if required |

### Quick diagnostic workflow

1. Identify the **shell** running: Bash, POSIX `sh`, PowerShell, or `cmd.exe`.
2. Identify the grouping construct: `{ ...; }`, `( ... )`, function, script block, or batch block.
3. Check whether the group sits inside a **pipeline**, **background**, **command substitution**, or **function**.
4. Identify what must be isolated: **variables**, **cwd**, **umask**, **shell options**, **environment**, or **file/network side effects**.
5. Log state before/after with `printf` while **never printing secrets**.
6. Check **exit status** right after the group and statuses of critical individual steps.
7. Verify whether redirection **overwrites files** or mixes stderr into structured data.
8. Check portability if the script may run under another interpreter.

## 27. Practice Exercises with Answers

### Exercise 1 — Variable mutation

Predict the output:

~~~bash
value=1
{ value=2; }
( value=3 )
printf '%s\n' "$value"
~~~

**Answer:** `2`. The brace group changes the value in the current shell. The parenthesis subshell receives `value=2`, yet changing it to `3` does not propagate back to the parent.

### Exercise 2 — Effect of `cd`

~~~bash
base=$PWD

(
  cd /tmp || exit 1
  printf '%s\n' "$PWD"
)

printf '%s\n' "$PWD"
~~~

**Answer:** The first line is normally `/tmp` (if present). The second line is the initial directory saved in `base`, unchanged by the subshell.

### Exercise 3 — Exit status semantics

~~~bash
{ false; true; }
printf '%s\n' "$?"

( false; true )
printf '%s\n' "$?"
~~~

**Answer:** Normally both print `0` because the last command executed in each group is `true`. Grouping does not aggregate errors across commands.

### Exercise 4 — Pipeline and variables

~~~bash
flag=old
{ flag=new; printf '%s\n' data; } | cat
printf '%s\n' "$flag"
~~~

**Answer:** Normally prints `data` then `old`. The brace group is a pipeline component and runs in a subshell environment under normal Bash behavior.

### Exercise 5 — Redirection of an entire group

What is written to `report.txt`?

~~~bash
{
  printf '%s\n' A
  printf '%s\n' B
} > report.txt
~~~

**Answer:** Two lines `A` and `B`. A redirection after `}` applies to stdout of the entire compound command.

### Exercise 6 — Difference between `local` and `( ... )`

A function:

~~~bash
name=outer

f() {
  local name=inner
  printf '%s\n' "$name"
}

f
printf '%s\n' "$name"
~~~

**Answer:** Prints `inner` then `outer`. `local` creates Bash function variable scope; this is **not** a subshell just because it uses local variables.

### Exercise 7 — PowerShell child scope

~~~powershell
$x = 10
& { $x = 20 }
Write-Output $x
~~~

**Answer:** Normally prints `10`. The call operator runs the script block in a child scope. Replacing it with `. { $x = 20 }` mutates `$x` in the current scope and prints `20`.

### Exercise 8 — PowerShell environment

**Question:** Why can `& { $env:TEST_MODE = 'on' }` leave the caller's `$env:TEST_MODE` equal to `on` even though `& { $x = ... }` does not change the caller's `$x`?

**Answer:** `& { ... }` creates a **PowerShell variable child scope** while staying in the **same process**. `$env:TEST_MODE` accesses the process environment, not script-block variable scope. Restore the environment variable or spawn a separate process if environment isolation is required.

### Exercise 9 — Windows Batch

~~~bat
@echo off
set "X=outer"
(
    set "X=inner"
)
echo %X%
~~~

**Answer:** Normally prints `inner`. Parentheses in batch group commands without isolating the environment. To restore state, use `setlocal/endlocal`.

### Exercise 10 — Choosing the right construct per requirement

Pick an appropriate construct for each goal:

1. Run two commands and save all stdout to one file **while keeping variable assignments in the current shell**.
2. Temporarily `cd` into another folder, run Git, and return to the old folder without writing a return `cd`.
3. Feed stdout of two commands sequentially into one program reading one stdin.
4. Run a group in the background and wait for completion status.

**Suggested answers:** (1) `{ ...; } > file`; (2) `( cd dir && git ... )`; (3) `{ producer1; producer2; } | consumer`; (4) `( ... ) & pid=$!; wait "$pid"`. For all patterns, handle exit codes, quoting, and side-effect bounds per task.

## 28. Script Automation Checklist

Before putting a command group into CI, login scripts, or admin tasks, verify:

- **Desired impact:** should variables, `PWD`, `umask`, or shell options inside the group remain effective outside?
- **Syntax:** do braces have spaces/delimiters and `;`/newline before `}`?
- **Context:** is the group in a pipeline, background job, command substitution, or function?
- **Child environment:** are variables needed by external programs `export`ed?
- **Errors:** does the group's exit status truly reflect all mandatory steps succeeding?
- **Output:** does group redirection overwrite files or mix stderr into structured data?
- **Resources:** are there temp files, locks, sockets, or network actions needing explicit cleanup?
- **Quoting:** are all dynamic paths and arguments protected properly?
- **Compatibility:** is the interpreter actually Bash if using `lastpipe`, `[[ ... ]]`, arrays, or process substitution?
- **Security:** could logs/tracing expose sensitive environment variables?

This checklist makes choosing current-shell grouping vs. subshell a **design decision**, not a guess about brackets.

## 29. Key Takeaways

In Bash, **`{ list; }` groups multiple commands in the current shell environment**, so variable assignments, `cd`, `export`, or shell option changes can persist after the group. **`( list )` creates a subshell environment**, so internal shell state changes **do not return** to the parent shell. Both can accept redirections and participate in pipelines; **the normal exit status is that of the last command in the group**, not proof that every step succeeded.

More importantly, **context determines actual behavior**: a brace group inside a pipeline or background job can still execute in a subshell environment. A subshell is not a sandbox and does not undo side effects on files, networks, or systems. When a script needs data back in the parent, use stdout, check exit status, or define a clear protocol instead of expecting child variables to mutate parent variables.

In PowerShell, `& { ... }` creates a **child scope** and `. { ... }` runs in the **current scope**, yet both can share the **same process**; `$env:NAME` mutations therefore need separate handling. In `cmd.exe`, parentheses do not isolate environments; `setlocal/endlocal` isolates changes in batch.

Mastering the boundaries between **command grouping**, **shell scope**, **process environment**, **I/O streams**, and **exit codes** lets you chain commands safely, predict status accurately, and write testable Bash/PowerShell automation.
