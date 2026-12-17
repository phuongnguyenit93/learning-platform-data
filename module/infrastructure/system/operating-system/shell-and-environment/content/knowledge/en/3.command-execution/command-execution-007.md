# Simple Commands, Command Groups, and Command Lists

## 1. Why Does How Commands Are Combined Directly Affect Results?

A shell command can look as simple as `pwd`, yet a real-world task usually involves multiple operations: checking conditions, choosing a directory, running a program, writing output, and handling errors. When you combine them with `;`, `&&`, `||`, `|`, or brackets, **the shell decides which operation runs, in what context it runs, and which status is used to proceed**.

Consider three Bash examples:

```bash
false; printf 'Still runs\n'
false && printf 'Does not run\n'
false || printf 'Runs on failure\n'
```

All three contain the `false` command (which returns exit code 1), yet they differ completely in how the next command is chosen. This is foundational knowledge in the **Command Execution** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, enabling predictable control flow, accurate error checking, and safe automation in Bash/PowerShell scripts.

In this lesson, distinguish:

| Concept | Meaning |
| --- | --- |
| **Simple command** | A single command unit with a command name, arguments, assignments, and/or redirections per shell syntax. |
| **Command list** | Commands or pipelines joined sequentially by separators or conditional operators. |
| **Command group** | Grouping multiple commands into one unit to control order, apply redirection, or define execution scope. |
| **Pipeline** | Connecting the output of one command/group to the input of another; distinct from merely running sequentially. |

These mechanisms are not identical between Bash and PowerShell. Always verify the **target shell and version** before copying syntax from one environment to another.

## 2. Simple Commands: The Shell Parses and Executes One Command Unit

### 2.1. Structure of a Simple Command in Bash

A Bash simple command typically consists of a **command name**, **arguments**, and optionally **variable assignments** or **stream redirections**:

```bash
printf 'Hello, %s\n' 'Lan'
APP_MODE=dev printenv APP_MODE
printf 'Content\n' > output.txt
```

In these examples:

- `printf` and `printenv` are command names; the strings following them are arguments. Quoting determines which parts form **one argument**, even when spaces appear inside.
- `APP_MODE=dev` sets an environment value for that invocation of `printenv`; it is not equivalent to exporting the variable permanently in the session.
- `> output.txt` instructs the shell to redirect stdout to a file. Write permissions on the file and target directory are still checked by the operating system; when executed, the command can create or overwrite the file.

The shell performs parsing, expansion, command lookup, and redirection setup according to specific rules. For instance, `"hello world"` is one argument in Bash, whereas `hello world` is two argument words. Quoting is not merely cosmetic; it protects data from unwanted word splitting or character expansion.

A command can be a **builtin** (e.g., `cd`, `printf`), a shell function, or an external program (e.g., `git`, `find`). A builtin typically modifies or reads the state of the current shell; an external program typically executes in a new process with an inherited initial environment.

```bash
type cd
type printf
command -v git
```

A line can also contain only an assignment or redirection under Bash syntax; therefore do not rigidly define a "simple command" as always having exactly one program name. A pipeline can contain multiple simple commands, and a line of text can hold multiple command units.

### 2.2. Command Execution Status

In Bash, the exit status is read via `$?` immediately after the command just run:

```bash
false
result=$?
printf 'Exit code: %s\n' "$result"
# Exit code: 1
```

By widespread convention, `0` indicates success; non-zero codes must be interpreted according to the command's documentation. Crucially: **every new command can overwrite `$?`**. If you want to record a failure, save the status immediately as shown above.

```bash
false
printf 'This printf succeeds\n'
printf 'Current exit code: %s\n' "$?"
# Usually 0, because the most recent command is printf
```

This behavior determines how `&&` and `||` operate.

## 3. Command Lists: Sequential or Conditional Execution

### 3.1. Semicolons and Newlines

In Bash, `;` separates commands executed sequentially in the order written. A newline also typically terminates a command in valid syntactic positions:

```bash
printf 'Step A\n'; printf 'Step B\n'

printf 'Step A\n'
printf 'Step B\n'
```

Both produce the same print order. A semicolon `;` **has no mechanism to stop when the previous command fails**:

```bash
false; printf 'Next step still executes\n'
```

In `cmd_1; cmd_2`, the exit status of the **completed list** is normally the exit status of the last command executed. If an earlier command fails while the final command succeeds, inspecting only the final status can miss the error.

Do not read `;` as "proceed only on success"; it is merely a separator between execution units.

### 3.2. `&&`: Continue Only If the Preceding Part Succeeds

In Bash, `cmd_A && cmd_B` runs B only when A returns exit code `0`:

```bash
true && printf 'Executed\n'
false && printf 'Not executed\n'
```

File check example:

```bash
test -f ./config.yml && printf 'Found config.yml\n'
```

If the file does not exist, `test -f` returns a non-zero code so the message is skipped. In Bash, `test`/`[ ... ]`/`[[ ... ]]` are standard ways to convert a condition check into a success/failure exit status.

**Limitation:** `&&` expresses a condition on **exit codes**, not on text output or a Boolean string printed by a program.

### 3.3. `||`: Continue Only If the Preceding Part Fails

In Bash, `cmd_A || cmd_B` runs B only when A returns a non-zero status:

```bash
false || printf 'Executing fallback\n'
true  || printf 'Not executed\n'
```

This syntax is commonly used to report errors or handle missing prerequisites:

```bash
test -r ./config.yml || printf 'Cannot read config.yml\n' >&2
```

In this example, the branch after `||` **only prints a warning**. Because `printf` can succeed, the final status of the list may be `0` even though the file check failed. For a script to actually signal failure, exit explicitly where appropriate:

```bash
test -r ./config.yml || {
    printf 'Cannot read config.yml\n' >&2
    exit 1
}
```

In a standalone Bash script, `exit 1` terminates the script with an error code; if you type this block directly in an interactive terminal, `exit` closes your active shell. Practice code containing `exit` inside a script or a separate test shell.

### 3.4. Chaining Multiple Conditional Operators

```bash
true  && printf 'A\n' && printf 'B\n'
false || printf 'Fallback 1\n' || printf 'Fallback 2\n'
```

In Bash, `&&` and `||` have **equal precedence** and associate left-to-right:

```bash
true || printf 'Skipped\n' && printf 'Still runs\n'
```

Bash evaluates this effectively as `(true || printf 'Skipped\n') && printf 'Still runs\n'`. Because `true || ...` succeeds, the final command still runs. Readers accustomed to "AND always binds tighter than OR" in other programming languages can mispredict this.

A classic trap:

```bash
test -f ./config.yml && grep 'enabled' ./config.yml || printf 'Not set\n'
```

`Not set` appears if **the file is missing** or `grep` finds no match. When the two cases need distinct handling, write an explicit `if`:

```bash
if test -f ./config.yml; then
    if grep -q 'enabled' ./config.yml; then
        printf 'enabled config present\n'
    else
        printf 'enabled not found\n'
    fi
else
    printf 'config.yml missing\n'
fi
```

`grep -q` only checks whether a matching line exists without needing to print matched content. When processing arbitrary files, a non-zero exit status can indicate "no match" or a real error; consult the program's exit-code documentation when distinguishing them matters.

## 4. Command Groups in Bash: Two Very Different Syntaxes

Bash has two common ways to group commands:

| Syntax | How It Runs in Bash | Effect on Calling Shell State |
| --- | --- | --- |
| `( cmd_1; cmd_2 )` | Executes in a **subshell environment**. | Variable, CWD, and shell option changes inside do not return to the outer shell. |
| `{ cmd_1; cmd_2; }` | Executes as a **brace group** in the current shell context in normal cases. | Changes can persist after the group finishes. |

Both constructs bundle multiple commands into **one syntactic unit**, which can follow `&&` or `||` or share I/O redirection. However, their differing execution scopes are decisive.

### 4.1. Parentheses `( ... )`: Subshell

```bash
CURRENT_LABEL=before
(
    CURRENT_LABEL=inside
    cd /
    printf 'Inside subshell: %s, %s\n' "$CURRENT_LABEL" "$PWD"
)
printf 'Outside subshell: %s, %s\n' "$CURRENT_LABEL" "$PWD"
```

Inside the group, `CURRENT_LABEL` becomes `inside` and CWD changes to `/`. Outside, the variable remains `before` and CWD stays unchanged. Because Bash executes the block in a subshell environment, this is a handy way to isolate directory or option changes without manually restoring every value.

```bash
( cd /tmp && pwd )
pwd
```

This example assumes a Unix system with `/tmp`. Parentheses in Bash are not function-call syntax; here they indicate a subshell environment for a command list.

### 4.2. Curly Braces `{ ...; }`: Brace Group

```bash
CURRENT_LABEL=before
{
    CURRENT_LABEL=inside
    printf 'Inside group: %s\n' "$CURRENT_LABEL"
}
printf 'After group: %s\n' "$CURRENT_LABEL"
# After group: inside
```

With `{ ...; }` on a single line, **spaces** are required so Bash recognizes the braces as reserved words, and a `;` or newline is required before `}`:

```bash
{ printf 'A\n'; printf 'B\n'; }
```

Syntax like `{printf 'A\n';}` is not equivalent and can cause a parse error. Braces `{ }` for grouping commands are also distinct from **brace expansion** like `file-{a,b}.txt`: the two mechanisms serve different purposes.

**Important exception:** When a brace group is placed inside a pipeline, backgrounded, or in any context that inherently creates a subshell, changes inside may no longer affect the original shell. Thus "curly braces always modify the parent shell's variables" is an inaccurate generalization; consider the surrounding context too.

### 4.3. Combining Groups with Redirection and Conditional Operators

Redirection placed **after a group** applies to the entire group's output:

```bash
{
    printf 'Start\n'
    printf 'Complete\n'
} > ./execution.log
```

This creates or overwrites `execution.log` in CWD. To keep errors separate:

```bash
{
    printf 'Info\n'
    printf 'Simulated error\n' >&2
} > ./stdout.log 2> ./stderr.log
```

You can group multiple steps under a single condition:

```bash
test -r ./config.yml && {
    printf 'Config is readable\n'
    printf 'Proceeding to next step\n'
}
```

A group's exit status is normally the status of the **last command actually executed** inside the group. If an intermediate command inside the group fails yet the group continues and runs a succeeding command, the group's status may be success; do not treat grouping as automatic error handling.

### 4.4. When to Choose Which Group?

- Use `( ... )` when you want to run operations with temporary CWD, variables, or options and automatically return to the outer context.
- Use `{ ...; }` when you want to combine commands into one conditional branch, share a redirection, or intentionally update the current shell's state.
- Use `if ...; then ...; fi` or named functions when logic branches or needs clear error messages. These are easier to read than overly long `&&`/`||` chains.

## 5. How Does a Command List Differ from a Pipeline?

A list `A; B` runs commands sequentially, whereas a pipeline `A | B` connects a data stream between them:

```bash
printf 'z\na\n' | sort
```

`sort` receives `printf`'s stdout as its stdin, so the output is ordered `a` then `z`. This is a **pipeline**, not two independent commands both printing to the terminal. Either side of a pipeline can be a command group:

```bash
{ printf 'bananas\n'; printf 'apples\n'; } | sort
```

In Bash, the default status of a pipeline is the status of the **last command**; an error in an earlier stage can be masked if you only check `$?`:

```bash
set +o pipefail
false | cat
printf 'Without pipefail: %s\n' "$?"
# Usually: 0

set -o pipefail
false | cat
printf 'With pipefail: %s\n' "$?"
# 1
```

`pipefail` is a Bash option that makes a pipeline return the non-zero status of the rightmost failing command (if any). You can inspect every stage's status via the `PIPESTATUS` array immediately after the pipeline, before running another command:

```bash
false | true
statuses=( "${PIPESTATUS[@]}" )
printf 'Exit code per stage: %s\n' "${statuses[*]}"
```

Here `statuses` captures the array before `printf` overwrites the shell's stored status. In Bash pipelines, stages often execute in separate subshell environments; do not rely on an assignment on the left side of `|` to update an outer shell variable.

Besides `;`, `&&`, `||`, and `|`, Bash also has `&` for **asynchronous/background execution**, e.g.:

```bash
sleep 1 &
background_pid=$!
wait "$background_pid"
```

Here `&` coordinates process execution, not success/failure branching. A background list has its own lifecycle and I/O considerations; use `wait` when subsequent work depends on its completion.

## 6. PowerShell: Command Lists and Code Blocks Have Their Own Rules

PowerShell supports multiple statements in a `.ps1` file or at the prompt, yet differs from Bash in **object pipelines**, **variable scoping**, and bracket interpretation. Moreover, syntax in **Windows PowerShell 5.1** and **PowerShell 7+** is not completely identical.

### 6.1. Semicolons and Newlines in PowerShell

In both Windows PowerShell 5.1 and PowerShell 7+, `;` or newlines can separate multiple statements:

```powershell
Write-Output 'Step A'; Write-Output 'Step B'

Write-Output 'Step A'
Write-Output 'Step B'
```

Subsequent statements still run when an earlier command emits a **non-terminating error** under normal settings. To make operations halt or catch errors, specify explicit error behavior such as `-ErrorAction Stop` and `try/catch`.

### 6.2. `&&` and `||` Exist Only in PowerShell 7 and Later

**Pipeline chain operators** `&&` and `||` were introduced in PowerShell 7. Windows PowerShell 5.1 does not support this syntax.

```powershell
# PowerShell 7+
Get-Item -LiteralPath './config.json' && 'Read next step'
Get-Item -LiteralPath './config.json' || 'Previous command failed'
```

They check the **execution success status of the preceding pipeline**, tied to `$?`. For native commands, `$LASTEXITCODE` records the integer exit code of the last native program; `$?` is a Boolean indicating whether the last command/pipeline succeeded. For cmdlets, consider PowerShell's error model and *non-terminating errors*.

A difference very easily confused with Bash:

```powershell
# PowerShell 7+
Test-Path -LiteralPath './missing-file.txt' && 'Test-Path ran successfully'
```

`Test-Path` can **return the Boolean data `$false`** to report that the file does not exist, yet **the cmdlet itself still succeeded**, so the `&&` branch can still execute. If you want to branch on the Boolean value, use `if`:

```powershell
if (Test-Path -LiteralPath './config.json') {
    'Found config.json'
} else {
    'config.json missing'
}
```

This contrasts with `test -f ./config.json` in Bash, where the condition is conveyed via an **exit code** rather than an emitted Boolean object.

### 6.3. Script Blocks `{ ... }`, Call Operator `&`, and Dot-Sourcing

In PowerShell, `{ ... }` creates a **script block**; it can be assigned to a variable, passed to another command, or invoked with `&`:

```powershell
$steps = {
    Write-Output 'Step 1'
    Write-Output 'Step 2'
}
& $steps
```

A script block **does not run** when merely declared. `& $steps` invokes the code block. When invoked via `&`, the script block runs in a **child scope** of the same PowerShell process under normal circumstances:

```powershell
$mode = 'before'
& {
    $mode = 'inside'
    Write-Output "Inside block: $mode"
}
Write-Output "After block: $mode"
# After block: before
```

If you need to execute the script block in the **caller's scope**, PowerShell supports dot-sourcing:

```powershell
$mode = 'before'
. {
    $mode = 'inside'
}
Write-Output "After dot-sourcing: $mode"
# After dot-sourcing: inside
```

**PowerShell variable scope differs from process boundaries.** A script block called with `&` can modify `$env:NAME` environment variables of the current PowerShell process, even though ordinary PowerShell variables created in a child scope do not appear in the parent scope:

```powershell
& { $env:LESSON_MODE = 'demo' }
Write-Output $env:LESSON_MODE
Remove-Item Env:LESSON_MODE
```

This is a key difference from Bash's `( ... )` subshell. To create a **separate PowerShell process**, invoke `pwsh -File ./script.ps1` where PowerShell 7 is installed or `powershell.exe -File .\script.ps1` on Windows PowerShell.

### 6.4. Parentheses `( ... )` Are Not a Subshell in PowerShell

Parentheses `( ... )` in PowerShell **group expressions or commands when evaluating values**; they do not create a Bash-like subshell environment:

```powershell
$value = (2 + 3) * 4
Write-Output $value
# 20

$mode = 'before'
($mode = 'inside') | Out-Null
Write-Output $mode
# inside
```

PowerShell also has `$( ... )` for **subexpression evaluation** when inserting results into strings or larger expressions:

```powershell
$today = Get-Date
Write-Output "Date: $($today.ToString('yyyy-MM-dd'))"
```

Do not directly translate `( )` or `{ }` between Bash and PowerShell solely because they look visually similar. They have different execution models and scoping rules.

### 6.5. Collecting Output and Error Handling in PowerShell

PowerShell has distinct streams such as Success, Error, Warning, Verbose, and Debug. Redirection can be applied to an **entire invoked script block**, for example:

```powershell
& {
    Write-Output 'Start'
    Write-Warning 'Needs review'
} *> ./execution.log
```

The `*>` operator redirects all redirectable streams to a file. Unlike Bash, pipelines across PowerShell cmdlets normally carry **.NET objects** rather than just text:

```powershell
Get-Process | Where-Object { $_.CPU -gt 10 } |
    Select-Object ProcessName, CPU
```

For reliable error handling across both Windows PowerShell 5.1 and PowerShell 7+, use `try/catch` with `-ErrorAction Stop` when a cmdlet may emit non-terminating errors:

```powershell
try {
    $content = Get-Content -LiteralPath './config.json' -ErrorAction Stop
    Write-Output "Read $($content.Count) lines"
} catch {
    Write-Error "Failed to read config.json: $($_.Exception.Message)"
}
```

This example expects `config.json` in CWD. `catch` handles only terminating errors; `-ErrorAction Stop` promotes errors on cmdlets supporting it into catchable terminating errors. When a script must report failure to an external caller, choose an appropriate exit code or failure mechanism rather than merely printing an error message.

## 7. Comparison Table of Common Structures

| Purpose | Bash | PowerShell |
| --- | --- | --- |
| Run commands sequentially | `A; B` or newlines | `A; B` or newlines |
| Run B when A succeeds | `A && B` | `A && B` in PowerShell 7+; 5.1 uses `if` or error handling |
| Run B when A fails | `A \|\| B` | `A \|\| B` in PowerShell 7+; 5.1 uses `if`/`try-catch` |
| Group and isolate variable/CWD changes | `( A; B )`: subshell | No direct equivalent from `( )`; create an appropriate scope/process for the need |
| Group in same shell/caller scope | `{ A; B; }` | Dot-source script block `. { A; B }` when caller scope is needed |
| Invoke a group containing multiple statements | `{ A; B; }` | `& { A; B }` (child scope) |
| Redirect stdout for a group | `{ A; B; } > file` | `& { A; B } > file` |
| Connect data through a pipeline | `A \| B`: typically byte/text streams | `A \| B`: typically objects between cmdlets |
| Check status right after command | `$?` (exit code) | `$?` (Boolean); `$LASTEXITCODE` for native commands |

In this table, `A` and `B` represent valid commands. `|` and `||` each have distinct meanings; do not confuse **piping data** with **branching on status**.

## 8. Integrated Example: Combining Commands for Controlled File Processing

Requirement: if the input file is readable, count its lines and write the result to `count.txt`; if that fails, report an error and exit the script with a non-zero code.

### 8.1. Bash Script

Save as `count-lines.sh` and run `bash count-lines.sh` from a directory containing `input.txt`:

```bash
#!/usr/bin/env bash

input_file='./input.txt'
output_file='./count.txt'

if ! test -r "$input_file"; then
    printf 'Cannot read: %s\n' "$input_file" >&2
    exit 2
fi

if {
    wc -l < "$input_file"
} > "$output_file"; then
    printf 'Wrote result to: %s\n' "$output_file"
else
    printf 'Failed to write: %s\n' "$output_file" >&2
    exit 1
fi
```

Here:

1. `test -r` performs an initial readability check; it does not replace handling actual read errors.
2. `!` negates the check's status in the `if` condition.
3. The brace group wraps the counting step as one unit and redirects stdout to `count.txt`.
4. `if ...; then ...; else ...; fi` uses the group's execution status to branch; `exit` terminates the **script**.
5. Input/output paths resolve relative to the **current working directory**, not automatically relative to the script's directory.

In shell scripts, file operations can fail due to permissions, a file removed between steps, a full disk, or other causes. The `-r` check only gives an early warning; the error branch after the write operation reflects actual execution. Furthermore, `wc -l` counts **newline characters**: if the last line lacks a trailing newline, the count may be one less than the number of text lines a reader sees. For strict line-counting requirements, clarify trailing-newline handling and choose the right tool.

### 8.2. Equivalent PowerShell Script

Save as `count-lines.ps1`, run with PowerShell in a directory containing `input.txt`:

```powershell
$inputFile = './input.txt'
$outputFile = './count.txt'

if (-not (Test-Path -LiteralPath $inputFile -PathType Leaf)) {
    Write-Error "File not found: $inputFile"
    exit 2
}

try {
    $lineCount = @(Get-Content -LiteralPath $inputFile -ErrorAction Stop).Count
    Set-Content -LiteralPath $outputFile -Value $lineCount -ErrorAction Stop
    Write-Output "Wrote result to: $outputFile"
} catch {
    Write-Error "Failed to process file: $($_.Exception.Message)"
    exit 1
}
```

This example uses `if` and `try/catch`, making it suitable for both Windows PowerShell 5.1 and PowerShell 7+. In PowerShell, `Test-Path` returns a Boolean, whereas `Get-Content` and `Set-Content` can throw errors caught via `-ErrorAction Stop`. This lesson illustrates command composition and error control; for very large files or special encodings, choose a streaming line-counting approach to avoid loading the entire file into memory.

## 9. Common Errors and Self-Checks

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Command after `;` still runs even though prior step failed | `;` only separates commands | Use `&&`, `if`, or explicit error handling. |
| `||` branch runs unexpectedly | Earlier command returned non-zero; or `&&`/`||` evaluated left-to-right | Check each command's status, group explicitly, or switch to `if`. |
| Variable/CWD changes inside `( ... )` vanish afterward | Bash executes the group in a subshell environment | Use a brace group when you intend to modify the current Bash session. |
| `{ ... }` triggers a syntax error in Bash | Missing spaces or `;`/newline before `}` | Write properly formatted `{ A; B; }`. |
| PowerShell 5.1 rejects `&&`/`||` | Chain operators require PowerShell 7+ | Use `if` or `try/catch` on 5.1. |
| `Test-Path ... && ...` still runs when the file is missing | The cmdlet succeeded while returning `$false` data | Use `if (Test-Path ...)`. |
| `( ... )` in PowerShell still modifies outer variables | PowerShell parentheses do not create a subshell | Use a child-scope script block or launch a separate process when isolation is required. |
| Pipeline reports success despite first command failing | Bash defaults to the status of the last command | Enable `pipefail` or inspect each stage's status. |
| Script writes to the wrong file | Relative paths depend on CWD | Print and verify CWD, and use explicitly configured paths. |

When investigating, verify the **shell and version**, copy **the entire compound expression**, observe **stdout/stderr**, check **exit code/status**, and determine **the scope in which variables or CWD are modified**. Looking only at the failing command while ignoring surrounding chaining operators often leads to wrong conclusions.

## 10. Self-Check Exercises

### Exercise A: Which Commands Actually Run?

Predict which lines print when running in Bash:

```bash
false && printf 'A\n' || printf 'B\n'
true  || printf 'C\n' && printf 'D\n'
```

**Answer:** `B` and `D`. The first expression runs the fallback branch after `||`. The second evaluates left-to-right: `true || printf C` returns success, so `&& printf D` executes.

### Exercise B: Does the Variable Change Persist After the Group?

```bash
answer=0
( answer=1 )
{ answer=2; }
printf '%s\n' "$answer"
```

**Answer:** `2`. The assignment inside the subshell does not alter the outer shell's `answer`; the following brace group updates the variable in the current shell.

### Exercise C: How Do These Two PowerShell Statements Differ?

```powershell
$value = 0
& { $value = 1 }
Write-Output $value
. { $value = 2 }
Write-Output $value
```

**Answer:** `0` then `2`. The `&` operator runs the script block in a child scope; dot-sourcing runs in the caller's scope. This is a **scoping** model, not spawning a new process like a Bash subshell.

### Exercise D: Spot the Flaw in the Conditional Statement

Someone writes in PowerShell 7:

```powershell
Test-Path -LiteralPath './result.txt' && Write-Output 'File exists'
```

**Question:** Is the message guaranteed to appear only when the file actually exists?

**Answer:** No. `Test-Path` can succeed while returning `$false`; the chain operator inspects execution status, not the returned Boolean value. Fix with:

```powershell
if (Test-Path -LiteralPath './result.txt') {
    Write-Output 'File exists'
}
```

## 11. Principle for Connecting the Three Execution Levels

When reading a script, analyze from the **inside out**: which program a simple command calls and what status it returns; how a command group alters scope or applies redirection; and how a command list decides whether to invoke the next step. Then look at how pipelines connect data and how the shell handles errors.

For Bash, remember `;` runs unconditionally, `&&` continues on success, `||` branches on failure, `( ... )` creates a subshell environment, and `{ ...; }` groups commands in the current context under normal conditions. For PowerShell, separate **Boolean command output** from **pipeline execution status**, distinguish parentheses from script blocks, and check the version before using `&&`/`||`. Keeping these boundaries clear makes command execution, stream handling, exit-code checking, and scripting predictable.
