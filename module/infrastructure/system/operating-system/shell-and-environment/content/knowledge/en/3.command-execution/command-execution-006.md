# Variable and Expression Expansion Timing

In a terminal, the command you type **is not necessarily executed verbatim as the characters you see**. The shell reads and parses syntax, expands variables or expressions at the appropriate time, and only then invokes the command or program. Those steps determine whether spaces split into multiple arguments, whether `*` matches filenames, whether `$(...)` runs, and why a variable inside a loop sometimes displays an old value.

In the **Command Execution** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson explains **variable and expression expansion timing** in Bash and PowerShell, while also clarifying the special behavior of CMD on Windows. This is foundational knowledge when writing scripts, handling quoting and paths, passing environment variables, redirecting I/O streams, using pipelines, and checking exit codes.

## 1. Objectives

After learning this lesson, you will be able to:

- Distinguish **parsing**, **expansion/evaluation**, and **execution**.
- Predict when Bash substitutes `$name`, `$((...))`, `$(...)`, and the wildcard `*`; and when quoting prevents argument splitting.
- Use appropriate quotes in Bash and PowerShell to control variables and expressions.
- Explain why `%name%` inside a CMD command block can retain an old value, whereas `!name!` updates on each iteration.
- Avoid unnecessary re-evaluation of command strings; capture values and exit codes at the right moment.

## 2. Three Moments to Distinguish

Imagine a user enters:

```bash
name='Lan'
printf 'Hello, %s\n' "$name"
```

Conceptually, the shell processes this as follows:

```text
Command source / input line
          │
          ▼
Parsing
  ├─ Find command boundaries, quotes, operators, control structures
  └─ Identify expandable positions
          │
          ▼
Expansion / evaluation at time of use
  ├─ $name  → Lan
  ├─ Build argument list for the command
  └─ Quoting affects how results are split
          │
          ▼
Execute command with the formed arguments
          │
          ▼
Receive output and exit status
```

This is a general model; **it does not mean Bash, PowerShell, and CMD share the exact same rule set**. For instance, Bash performs parameter expansion and may then perform word splitting and filename matching; PowerShell evaluates expressions and passes objects down pipelines; CMD also has a mechanism that expands `%var%` when reading **an entire parenthesized block**.

What they share is: **a string stored inside a variable does not automatically become new shell syntax every time it is used**. If you want to execute a command, use explicit command-invocation syntax; never treat an input value as a valid command merely because it contains command-like characters.

## 3. Bash: Expansion When the Statement Executes

### 3.1. Reading Values When Used, Not When Defining the Variable

```bash
name='Lan'
printf '%s\n' "$name"   # Lan

name='Mai'
printf '%s\n' "$name"   # Mai
```

`"$name"` is expanded when the corresponding `printf` statement is processed for execution. If you construct **a new value based on a variable**, that assignment captures the value **at the moment the assignment runs**:

```bash
name='Lan'
message="Hello, $name"

name='Mai'
printf '%s\n' "$message"  # Hello, Lan
printf '%s\n' "$name"     # Mai
```

The variable `message` already received the string `Hello, Lan`; Bash does not store a dynamic expression to recompute when `name` changes. Distinguish **building a string once** from **using a variable on each loop iteration**:

```bash
count=0
for label in A B C; do
  count=$((count + 1))
  printf 'Turn %s: %s\n' "$count" "$label"
done
```

On each iteration, Bash executes the loop body again, evaluating `$((count + 1))` with `count`'s value on that turn. The output is sequentially `1`, `2`, `3`.

### 3.2. Major Expansion Types in Bash

In contexts where expansions apply, Bash performs them in roughly this order:

| Type | Example | When / How Processed |
| --- | --- | --- |
| Brace expansion | `a{1,2}.txt` | Generates alternative strings from syntax before variable expansion; does not inspect files |
| Tilde expansion (`~`) | `~/logs` | Has specific rules by position and quoting, typically at the start of a word |
| Parameter expansion | `"$name"`, `"${HOME}"` | Reads parameter value when the command or assignment is evaluated |
| Arithmetic expansion | `$((count + 1))` | Computes an integer expression at expansion time |
| Command substitution | `$(date)` | Runs the inner command and uses its output as the value |
| Word splitting | unquoted `$value` | In eligible contexts, unquoted expansion results are split according to `IFS` |
| Pathname expansion (globbing) | `*.txt` | Pattern characters can match filenames in the target directory |
| Quote removal | `"..."`, `\` | Syntactic quotes serving the shell are stripped from the final argument |

This describes the order **for general Bash contexts**; not every form runs in every position. For instance, the right-hand side of `name="$value"` does not undergo word splitting and globbing like an unquoted argument to an ordinary command. Brace expansion has its own syntax and does not generate `if` constructs or new pipelines from variable contents.

### 3.3. Single Quotes, Double Quotes, and Unquoted

```bash
name='Lan'

printf '%s\n' '$name'   # Prints literal $name
printf '%s\n' "$name"   # Prints Lan
printf '%s\n' $name     # May print Lan; error-prone if value has spaces or *
```

| Bash Syntax | Do parameters/expressions expand? | Word splitting and globbing on result? |
| --- | --- | --- |
| `'$name'` | No | No |
| `"$name"` | Yes | No (aside from special rules for `"$@"`) |
| `$name` | Yes | Potentially yes |
| `\` escaping `$` | Prevents expansion of the escaped `$` | Depends on the rest of the word |

A common source of bugs:

```bash
value='one two'
printf '[%s]\n' "$value"
# [one two]

printf '[%s]\n' $value
# [one]
# [two]
```

If the value also contains `*`, leaving it unquoted can **read filenames in the current directory for globbing**, making output depend on where the command runs. There is no need to test unquoted expansion in a directory with important data: the safe rule for scripts is to **quote variables when passing them as arguments**, unless you intentionally want word splitting or globbing.

For multiple arguments, Bash has a much better structure—**arrays**:

```bash
files=('report 1.txt' 'report 2.txt')
printf '<%s>\n' "${files[@]}"
```

`"${files[@]}"` produces **one argument per element**, preserving spaces inside filenames. A single string variable holding space-separated paths cannot safely replace an array.

### 3.4. Conditional Parameter Expansion: Branches Are Evaluated Only When Needed

```bash
name=''
printf '%s\n' "${name:-guest}"    # guest because name is empty

name='Lan'
printf '%s\n' "${name:-guest}"    # Lan
```

Common forms:

| Syntax | Meaning |
| --- | --- |
| `${var:-fallback}` | If `var` is unset or empty, use `fallback` without assigning |
| `${var:=fallback}` | If `var` is unset or empty, assign and then use `fallback` |
| `${var:?message}` | If `var` is unset or empty, fail with `message` |
| `${var:+alternative}` | If `var` is set and non-empty, use `alternative` |

Difference between including `:` and omitting `:`: `${var-default}` uses the default only when **unset**, whereas `${var:-default}` also uses the default when the variable is **empty**.

The `fallback`/`alternative` part of these expansions can contain further expansions and is evaluated **only when that branch is selected**:

```bash
label='available'
printf '%s\n' "${label:-$(printf 'default')}"
# Does not need to execute the command substitution in the default branch.
```

This is useful for avoiding unnecessary computation or command execution. In scripts using `set -u`, `${maybe_unset:-}` is also a way to access a variable that might be unset without triggering an error for a missing variable.

### 3.5. Arithmetic and Command Substitution: They Actually Run During Expansion

```bash
a=2
b=3
sum=$((a + b))
printf 'Sum: %s\n' "$sum"
```

`$((...))` performs **Bash arithmetic expansion**, rather than executing a program file named `((...))`. The arithmetic value is computed before the outer command receives its arguments.

With command substitution:

```bash
result="$(printf 'line one\n')"
printf '<%s>\n' "$result"
# <line one>
```

Bash **executes the command inside `$(...)` during expansion**, captures standard output (stdout) as the string content, and strips consecutive trailing newlines from the **end** of the output. Exit code and stderr remain separate concepts; `$(...)` does not capture stderr by default. Changes such as `cd` inside command substitution also do not directly alter the parent shell's working directory.

Compare:

```bash
literal='$(printf "running")'
printf '%s\n' "$literal"
# Prints literal $(printf "running"); does not execute printf inside the string.

value="$(printf 'running')"
printf '%s\n' "$value"
# Prints running; command substitution executed when assigning value.
```

**Do not use `eval` to force a variable string into executable code** just because you want another round of variable interpolation. `eval` re-parses data as shell syntax and can execute unintended operations. When you need to choose a program and parameters dynamically, keep **command name and arguments as separate components**, typically an array or function call.

### 3.6. Timing of Saving Exit Codes and Expanding Redirection Paths

In Bash, `$?` is the exit code of the most recent command or pipeline; save it immediately after the command you want to track:

```bash
printf 'Hello\n'
status=$?
printf 'printf exit code is %s\n' "$status"
```

In a command with redirection:

```bash
log_file='run.log'
printf 'One data line\n' >> "$log_file"
```

`"$log_file"` is expanded when Bash prepares to execute the redirected command in order to resolve the **target file**. `>>` appends to the file (or creates it if absent); `>` can overwrite existing content. Therefore, validate path values and quote them before redirecting, especially when the target file comes from an environment variable.

## 4. PowerShell: Values Are Evaluated When Expressions Run

PowerShell parses input into expressions, commands, and arguments, but **does not use Bash's word-splitting/globbing pipeline in the same way**. PowerShell has its own object system, properties, pipelines, and quoting rules.

### 4.1. String Evaluation at String-Creation Time

```powershell
$name = 'Lan'
$message = "Hello, $name"

$name = 'Mai'
$message      # Hello, Lan
"Hello, $name"  # Hello, Mai
```

When creating `$message`, PowerShell evaluates the double-quoted string immediately. Afterward `$message` holds only the resulting string value; changing `$name` does not automatically update `$message`.

PowerShell also distinguishes string types:

```powershell
$name = 'Lan'

'Hello, $name'  # Prints literal $name
"Hello, $name"  # Substitutes Lan
```

| Syntax | Result |
| --- | --- |
| `'value $name'` | Literal, does not interpolate `$name` |
| `"value $name"` | Expandable string, interpolates simple variables |
| `"value $($obj.Property)"` | Runs subexpression to get property/expression result |
| ``"`$name"`` | Escapes `$` with backtick to output `$name` |

In PowerShell, the standard escape character is the **backtick** (`` ` ``), not the backslash used to escape `$` in Bash. `'$name'` and `"$name"` are two string forms with different behaviors.

### 4.2. Property Interpolation Requires the `$()` Subexpression

```powershell
$user = [pscustomobject]@{ Name = 'Lan' }

"Hello, $($user.Name)"  # Hello, Lan
"Hello, $user.Name"     # May print the representation of $user followed by literal .Name
```

Inside an expandable string, `$user.Name` does not automatically perform property access the way `$user.Name` does outside a string. Use `$($user.Name)` so PowerShell evaluates the expression properly and inserts the result.

When characters adjacent to a variable might be read as part of the variable name, delimit the boundary explicitly:

```powershell
$name = 'Lan'
"${name}_report.txt"     # Lan_report.txt
```

**The `$()` subexpression executes at the moment the enclosing string is evaluated**, even when it calls a function or cmdlet:

```powershell
$x = 2
"Value: $($x + 1)"  # Value: 3

$x = 7
"Value: $($x + 1)"  # Value: 8
```

If the result is a collection of multiple objects, embedding it inside a string **converts it to text** according to PowerShell's formatting/joining rules. For commands handling files, automation scripts, or pipelines that need to preserve data structures, pass objects/arrays directly rather than turning everything into strings.

### 4.3. Here-Strings and Script Block Execution Timing

PowerShell supports multi-line here-strings. The double-quoted form performs interpolation:

```powershell
$name = 'Lan'
$greeting = @"
Hello, $name
"@

$greeting  # Hello, Lan
```

Conversely, the single-quoted form preserves literal characters:

```powershell
$literal = @'
Hello, $name
'@

$literal  # Prints literal $name
```

For here-string syntax compatible with Windows PowerShell 5.1, the opening `@"` / `@'` must end the line and the closing `"@` / `'@` must sit at column 1 of its line.

A **script block** `{ ... }` stores code to execute **when invoked**, rather than executing immediately when created:

```powershell
$count = 1
$show = { "count = $count" }

$count = 2
& $show               # count = 2
```

In contrast to creating the string `"count = $count"` earlier, the code inside the script block evaluates `$count` when you apply the call operator `&`. Variable scope and execution context still matter if the script block is passed to a background job or remote process.

### 4.4. Variable Values, Command Invocation, and the `&` Operator

PowerShell does not treat a string containing spaces as a command line to re-parse:

```powershell
$commandText = 'Write-Output Hello'

# & requires a program/function/script name; this is not a valid call to
# Write-Output with two arguments as one might expect.
# & $commandText

$commandName = 'Write-Output'
& $commandName 'Hello'
```

The latter approach passes **command name** and **arguments** separately, which is easier to test than re-evaluating strings with `Invoke-Expression`. When calling external applications, inspect argument passing across PowerShell versions and operating systems; Bash quoting rules do not automatically apply to PowerShell.

### 4.5. Exit Codes and Evaluation Scope

```powershell
# A simple PowerShell command
Write-Output 'done'
$ok = $?                 # Immediately save the success flag of the previous statement
"Succeeded: $ok"
```

`$?` in PowerShell carries a Boolean indicating whether the last command/pipeline succeeded, differing from Bash's integer exit code `$?`. After an external program (native command), read **`$LASTEXITCODE`** when you need the integer exit code; capture it immediately at the point of evaluation. Do not run additional statements first and then guess the earlier command's status.

## 5. CMD: `%var%` Can Expand Before the Entire Loop Runs

Windows **Command Prompt (`cmd.exe`)** has a subtle trap: for command blocks enclosed in `(...)`, variables written as **`%name%` can be substituted as soon as CMD reads/parses the whole block**, before the inner statements execute one by one.

### 5.1. Example in a `.bat` / `.cmd` File

```bat
@echo off
setlocal
set "count=0"

for /L %%i in (1,1,3) do (
    set /a count+=1 >nul
    echo percent expansion: %count%
)

echo After loop: %count%
endlocal
```

Inside the `for (...) do (...)` block, all three `echo percent expansion: %count%` calls can print **`0`** because `%count%` was already replaced with its value before the loop ran. The line after the loop prints **`3`**, because it is a separate statement read after the loop completes.

This example is **for a batch file**. If typed directly in interactive CMD, the loop variable uses `%i` instead of `%%i`.

### 5.2. Delayed Expansion: `!name!` Reads the Changing Value

```bat
@echo off
setlocal EnableDelayedExpansion
set "count=0"

for /L %%i in (1,1,3) do (
    set /a count+=1 >nul
    echo percent: %count%, delayed: !count!
)

endlocal
```

In this example, `%count%` inside the block can still print `0` on every turn, whereas `!count!` prints `1`, `2`, `3` in order, because CMD performs **delayed expansion** when each line runs. `setlocal` scopes environment changes to the current batch block; `endlocal` ends that scope.

**Warning when handling data containing `!`:** Enabling delayed expansion can cause exclamation marks in input data to be treated as syntax, altering intended content. When data consists of arbitrary paths or strings containing `!`, consider disabling delayed expansion while reading the data, or redesigning how variables are passed.

### 5.3. Comparing Variable Syntax Across Three Shells

| Intent | Bash | PowerShell | CMD |
| --- | --- | --- | --- |
| Read `PATH` variable | `"$PATH"` | `$env:PATH` | `%PATH%` |
| Set ordinary variable | `name='Lan'` | `$name = 'Lan'` | `set "name=Lan"` |
| Read variable inside string | `"Hi $name"` | `"Hi $name"` | `echo Hi %name%` |
| Fresh value on each loop turn | Expands when command runs | Evaluates when command runs | Often requires `!name!` and delayed expansion |
| Prevent interpolation in typical syntax | `'$name'` | `'$name'` | Quoting does not prevent `%name%` substitution in CMD |

**Do not apply CMD rules to PowerShell** just because both run on Windows. Only commands actually interpreted by `cmd.exe` follow CMD's `%var%` and delayed expansion mechanics.

## 6. Common Traps When Mixing Data and Syntax

### 6.1. Variable Contents Do Not Automatically Become New Syntax

**Bash:**

```bash
text='$(printf DO_NOT_RUN)'
printf '%s\n' "$text"
```

The output is the literal string `$(printf DO_NOT_RUN)`; command substitution inside a stored string does not automatically execute. Likewise, a `;` inside a **variable value** does not automatically become a command separator during normal expansion. However, failing to quote a Bash value can still cause **argument splitting or filename matching**, producing different bugs.

**PowerShell:**

```powershell
$text = '$($x + 1)'
"Content: $text"
```

The output keeps `$($x + 1)` literally as the value of `$text`, rather than evaluating a new addition. Even so, calling `Invoke-Expression` or `eval` explicitly requests re-parsing syntax and can execute unintended commands. Avoid building automation on re-evaluating input strings.

### 6.2. Interpolation Time and Command-Passing Time Can Differ

```bash
name='Lan'
early="Hello $name"

name='Mai'
printf '%s\n' "$early"        # Hello Lan
printf '%s\n' "Hello $name"   # Hello Mai
```

The difference is **when the string was created**, not anything special about `printf` syntax. The same principle applies to PowerShell:

```powershell
$name = 'Lan'
$early = "Hello $name"
$name = 'Mai'
$early                  # Hello Lan
"Hello $name"           # Hello Mai
```

### 6.3. Expanding in the Wrong Context Breaks Paths and Argument Lists

```bash
target='final report.txt'

# Correct: one argument representing the entire path
printf 'Filename: <%s>\n' "$target"

# Wrong when one argument is intended; can split into two
printf 'Filename: <%s>\n' $target
```

In PowerShell, use parameters such as `-LiteralPath` to keep PowerShell from interpreting wildcard characters in **path arguments** when the cmdlet supports it. For example, `Get-Item -LiteralPath $target` references an exact filename containing `[` or `*` rather than treating it as a `-Path` pattern. Wildcard handling on PowerShell cmdlet parameters differs from Bash's **pre-invocation globbing**.

### 6.4. Quotes Affect Both Storage Time and Usage Time

**Bash:**

```bash
name='Lan'
literal='$name'           # Stores literal five characters $name
expanded="$name"          # Stores Lan

printf '%s\n' "$literal"  # $name
printf '%s\n' "$expanded" # Lan
```

**PowerShell:**

```powershell
$name = 'Lan'
$literal = '$name'
$expanded = "$name"

$literal                 # $name
$expanded                # Lan
```

Quoting at string-creation time decides whether interpolation happens **at that moment**. Quoting when using the variable later governs how the value is passed (especially in Bash), but **does not make the string's contents re-interpolate themselves**.

## 7. Workflow for Determining Expansion Timing When Reading Scripts

When encountering a snippet whose result is hard to predict, ask in order:

1. **Which shell reads the command?** Bash, PowerShell, CMD, or another shell? Do not guess from the terminal application name.
2. **Is the shell reading one statement or an entire block?** In CMD, parentheses `(...)` can determine when `%var%` gets replaced.
3. **When is the variable set?** Before or after creating the string, before or inside the loop? Is it a string snapshot or an expression evaluated later?
4. **Is it quoted?** In Bash, `'...'`, `"..."`, and unquoted differ sharply; in PowerShell, `'...'` and `"..."` govern string interpolation.
5. **Is there an expression that executes?** `$(...)` and `$((...))` in Bash, `$()` in PowerShell, or `!var!` in CMD with delayed expansion.
6. **Where is the result used?** Argument, path, redirection target, log message, or conditional? Each context has its own rules.
7. **Does the exit code still reflect the command being checked?** Save `$?` in Bash, or `$?` / `$LASTEXITCODE` in PowerShell, right when needed.

| Symptom | Common Mistake | Fix |
| --- | --- | --- |
| Bash prints `$name` literally | Used single quotes `'...'` | Use double quotes `"..."` if expansion is desired |
| Bash splits a filename with spaces | Used an unquoted variable | Use `"$path"` or an array `"${items[@]}"` |
| Bash executes unwanted command substitution | Used `$(...)` in a double-quoted string | Use single quotes when storing literal text |
| PowerShell prints `.Name` after an object | Wrote `"$obj.Name"` | Use `"$($obj.Name)"` |
| PowerShell string keeps old value | String interpolated at assignment time | Rebuild the string after updating the variable, or use a script block when appropriate |
| CMD prints `0` on every loop turn | `%count%` expanded when reading the whole block | Use `setlocal EnableDelayedExpansion` and `!count!` if data allows |
| CMD strips `!` from data | Delayed expansion interferes with strings | Disable delayed expansion when literal data must stay intact |

## 8. Guided Practice Exercises

### Exercise 1 — Predict Snapshot vs. Updated Value in Bash

```bash
x=4
snapshot="Value $x"
x=9

printf '%s\n' "$snapshot"
printf 'Value %s\n' "$x"
```

**Question:** What do the two lines print? **Answer:** `Value 4` then `Value 9`. `snapshot` captured the string containing 4 at assignment time, whereas the final statement reads `x` at execution time.

### Exercise 2 — Predict Argument Count

```bash
text='one two'
printf '<%s>\n' "$text"
printf '<%s>\n' $text
```

**Question:** How do the two `printf` calls differ? **Answer:** The first receives one argument `one two`. The second receives two arguments `one` and `two` due to word splitting, so it prints two lines. When passing filenames/strings, use the quoted form.

### Exercise 3 — Property Interpolation in PowerShell

```powershell
$item = [pscustomobject]@{ Count = 3 }
"Count: $($item.Count)"
```

**Question:** Why is `$()` needed? **Answer:** So PowerShell evaluates the property expression `$item.Count` and inserts `3` into the string, instead of interpolating only `$item` and leaving `.Count` as literal text.

### Exercise 4 — Variable Expansion in a Batch Block

```bat
@echo off
setlocal EnableDelayedExpansion
set "n=10"
(
    set "n=20"
    echo A=%n%
    echo B=!n!
)
endlocal
```

**Question:** What are `A` and `B`? **Answer:** `A=10`, `B=20`. CMD reads and expands `%n%` when parsing the block; `!n!` reads the post-`set` value when the line executes.

### Exercise 5 — Choose How to Represent Commands and Parameters

You receive a tool name and a path containing spaces. Choose an invocation that does not re-parse a command string:

**Bash:**

```bash
tool='printf'
args=('%s\n' 'final report.txt')
"$tool" "${args[@]}"
```

**PowerShell:**

```powershell
$tool = 'Write-Output'
& $tool 'final report.txt'
```

**Explanation:** In both examples, command name and arguments are separated cleanly. There is no need for `eval`, `Invoke-Expression`, or string concatenation for the shell to re-parse. In Bash, an external program can receive each argument distinctly via an array; in PowerShell, the `&` operator calls the exact command with the passed parameters.

## 9. Takeaways

- **Variable values are normally read when the corresponding expression/command is evaluated; previously built string values do not update automatically.**
- **Bash:** Parsing differs from parameter expansion; quotes govern how arguments are formed. `$(...)` executes commands, `$((...))` computes arithmetic, and unquoted variables can undergo word splitting and globbing.
- **PowerShell:** Single-quoted strings are literal, double-quoted strings interpolate; use `$()` to evaluate properties/expressions inside strings; script blocks evaluate when called.
- **CMD:** `%var%` inside `(...)` blocks can expand early; `!var!` with delayed expansion reads values during execution, though care is needed with data containing `!`.
- **When automating**, separate commands from data, quote paths appropriately for the shell, capture exit codes right where needed, and avoid re-parsing strings supplied by users or external sources.
