# Value Assignment and Expansion Timing

## 1. Why are "assigning a variable" and "expanding a variable" not the same thing?

In a shell, a line like `name=An` or `$name = 'An'` creates or updates a value; whereas `"$name"` is usually **an expression that reads and expands the value** at a specific execution time. When these two operations happen at different points in time, the same variable name can produce different results:

```bash
name='An'
greeting="Hello $name"
name='Binh'
printf '%s\n' "$greeting"       # Hello An
printf 'Hello %s\n' "$name"      # Hello Binh
```

In the assignment `greeting="Hello $name"`, Bash **expands** `$name` to `An` right when the assignment line executes, and then stores the resulting string. Changing `name` afterward does not automatically update the `greeting` string.

Understanding how the shell parses, assigns, and expands variables helps solve bugs such as: data containing spaces splitting into multiple arguments; `*.log` unexpectedly turning into a list of filenames; a command reading an old value even with an assignment "right before the command name"; a `$(...)` result being evaluated too early; or variables inside a child script failing to update the parent shell.

This lesson belongs to the **Variables and Scope** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The concepts here connect shell usage, paths, quoting, environment variables, pipelines, exit codes, and writing Bash/PowerShell scripts with stable, verifiable results.

## 2. Distinguishing values, variable names, and expansion expressions

| Component | In Bash | In PowerShell |
| --- | --- | --- |
| Value assignment | `name='An'` | `$name = 'An'` |
| Reading variable value | `"$name"`, `"${name}"` | `$name` |
| Expansion inside string | `"Hello $name"` | `"Hello $name"` |
| String preserving literal `$` | `'Hello $name'` | `'Hello $name'` |
| Process environment | `export NAME=value` | `$env:NAME = 'value'` |
| Runtime-evaluated expression | `$((2 + 3))`, `$(command)` | `(2 + 3)`, `$(expression)` |

Here "expansion" means the shell **replaces a placeholder syntax with its computed value** during execution. This differs from *re-evaluating a string as code*. If a variable contains the characters `$other`, reading that variable normally **does not** expand `$other` a second time.

Bash example:

```bash
name='An'
template='Hello $name'
printf '%s\n' "$template"
# Hello $name
```

`printf` receives the **data string** `Hello $name`. Never use `eval` just to "expand a second time": `eval` interprets data as shell code and risks unintended execution if the data is not completely controlled.

## 3. Bash: expansion occurs when the shell prepares to run a command

In Bash, a command does not have its variables substituted all at once when the entire script is loaded into memory. The shell parses the command structure and performs the necessary expansions **when that command is executed**.

Example:

```bash
status='draft'
printf 'Pass 1: %s\n' "$status"
status='ready'
printf 'Pass 2: %s\n' "$status"
```

The output is `Pass 1: draft` and `Pass 2: ready`. The two references to `$status` are evaluated at two different points in time.

### 3.1. Basic Bash expansion order

At a high level, for ordinary command words, Bash performs these steps:

1. **Brace expansion** (where applicable), e.g., `file-{a,b}.txt` produces the words `file-a.txt` and `file-b.txt`.
2. **Tilde expansion**, e.g., `~/docs` based on the user's home directory.
3. **Parameter expansion**, **arithmetic expansion**, **command substitution**, and **process substitution** (when supported); mechanisms in this group are performed according to Bash's rules, generally left-to-right when applicable.
4. **Word splitting** on unquoted expansions, following `IFS` rules.
5. **Filename expansion** (globbing) on matching character patterns.
6. **Quote removal** to strip quoting characters used for syntax.

This is an essential model for predicting a program's inputs. Not every step happens in every context: in particular, **the right-hand side of a regular `name=value` assignment in Bash does not undergo word splitting and filename expansion** the way ordinary command arguments do.

Example:

```bash
pattern='*.txt'
printf 'Original data: %s\n' "$pattern"
printf 'Unquoted: %s\n' $pattern
```

The first line always prints the string `*.txt`. On the second line, if the CWD contains files matching `*.txt`, Bash can replace the pattern with **multiple filename arguments**. If no files match, the default configuration typically keeps the pattern literal, though options like `nullglob` or `failglob` can change the outcome.

### 3.2. When values are captured during assignment

```bash
source_value='old'
snapshot="$source_value"
source_value='new'

printf 'snapshot=%s; source=%s\n' "$snapshot" "$source_value"
# snapshot=old; source=new
```

Bash stores the **expanded result** at the moment the assignment executes. The variable `snapshot` does not store a "live link" to `source_value`.

Similarly, `current_dir="$PWD"` saves the path at the time of assignment. If the script runs `cd` afterward, `current_dir` does not automatically change to the new directory.

### 3.3. Assignment right-hand side differs from command arguments

```bash
value='two words'
copy=$value
printf 'Single argument: <%s>\n' "$copy"
printf 'Multiple arguments if unquoted: <%s>\n' $copy
```

In `copy=$value`, the content including the space is assigned intact as **one string**; Bash does not split it into two variables or multiple command words. In the unquoted `printf ... $copy`, the expanded result can be split into two arguments `two` and `words`.

Another example:

```bash
pattern=*.md
printf 'Stored value: %s\n' "$pattern"  # *.md
```

The `*` on the right-hand side of an assignment is usually stored as a literal character in the string. When the variable is later **used** as an unquoted argument, filename expansion can take place.

## 4. Quoting determines what gets expanded

Quoting is the mechanism that decides which characters retain syntactic meaning and whether expanded results can be split.

### 4.1. Single quotes in Bash

```bash
user='An'
printf '%s\n' 'Hello $user'
# Hello $user
```

Single quotes `'...'` preserve content literally. Inside them, `$user` is not expanded and backslashes do not act as escape characters.

### 4.2. Double quotes in Bash

```bash
user='An'
printf '%s\n' "Hello $user"
# Hello An
```

Double quotes `"..."` still allow parameter expansion, command substitution, and arithmetic expansion, while keeping the expanded result as a single argument in most cases—suppressing word splitting and filename expansion on that content.

To place a variable name next to alphanumeric characters, use braces:

```bash
prefix='build'
printf '%s\n' "${prefix}_output"
# build_output
```

Do not write `"$prefix_output"` if your intent is to join the variable `prefix` with `_output`; Bash interprets that as a reference to a **variable named `prefix_output`**.

### 4.3. Unquoted: a variable can become multiple arguments

```bash
file='my report.txt'
printf 'Quoted: <%s>\n' "$file"
printf 'Unquoted: <%s>\n' $file
```

The quoted line prints one pair of angle brackets containing `my report.txt`. The unquoted line may print twice, once for `my` and once for `report.txt`. In a file-processing script, `cat $file` risks accidentally attempting to read two different files.

**Practical rule:** quote string variable expansions when passing them as Bash arguments, unless you intentionally want word splitting or globbing and have controlled the data.

## 5. Parameter expansion in Bash and default values

Bash allows writing parameter expansion expressions inside `${...}`. The following forms have an important distinction between **unset** and **set to empty**:

| Bash expression | When variable is unset | When variable is empty | Side effect |
| --- | --- | --- | --- |
| `"${x-default}"` | Uses `default` | Preserves empty value | Does not assign `x` |
| `"${x:-default}"` | Uses `default` | Uses `default` | Does not assign `x` |
| `"${x:=default}"` | Uses and assigns `default` | Uses and assigns `default` | Can modify `x` |
| `"${x:+alternate}"` | Returns empty string | Returns empty string | Returns `alternate` when `x` is non-empty |

Standalone runnable example:

```bash
unset setting
printf 'Unset: %s\n' "${setting:-fallback}"

setting=''
printf 'Empty with -: <%s>\n' "${setting-fallback}"
printf 'Empty with :-: <%s>\n' "${setting:-fallback}"

printf 'Assign default: %s\n' "${setting:=fallback}"
printf 'After assignment: %s\n' "$setting"
unset setting
```

Key takeaway: `${setting:=fallback}` has the **side effect of assigning the variable when the expression itself is expanded**. Even when appearing inside an argument to `printf`, it can still alter shell state. Use it when you intentionally want to initialize a default value, and avoid overusing it inside hard-to-read expressions.

When `set -u` (*nounset*) is enabled in Bash, directly referencing an undeclared variable raises an error. `"${name:-fallback}"` is typically a safe way to read variables that might not be set. You should not enable `set -u` in an interactive terminal just for exercises; test it in a dedicated script if needed.

## 6. Temporary prefix assignments: looks assigned first, yet arguments may use the old value

Bash allows placing assignments at the start of a simple command:

```bash
MODE='old'
MODE='new' bash -c 'printf "In child Bash: %s\n" "$MODE"'
printf 'In parent Bash: %s\n' "$MODE"
```

In this example, the child Bash receives `MODE=new` via the environment for this invocation, while the variable in the parent shell remains `old`. This passes configuration **for a single invocation** without changing the variable for the entire session.

However, consider:

```bash
MODE='old'
MODE='new' printf 'Expanded argument: %s\n' "$MODE"
# Expanded argument: old
```

The shell expands the `"$MODE"` argument using the value `old` while preparing the simple command. The temporary assignment `MODE='new'` does not retroactively alter arguments already expanded before execution. The invoked command receives its own temporary environment, but the argument string passed by the shell still carries the old value.

If you want to print the temporary value **inside a child shell**, let the child shell perform the expansion itself:

```bash
MODE='old'
MODE='new' bash -c 'printf "Expanded in child: %s\n" "$MODE"'
# Expanded in child: new
```

Note: special cases such as assignments before **special builtins**, functions, or a shell in POSIX mode may have different persistence rules. For passing variables to external programs, the "temporary value for the invoked process" model is the standard and safe mental model.

## 7. Command substitution: evaluated when the expansion executes

In Bash, `$(command)` runs a command or command list and replaces the expression with that command's **stdout**:

```bash
result="$(printf 'line1\nline2\n')"
printf '%s\n' "$result"
```

`$(...)` executes when the command containing it undergoes expansion; it is not deferred to run on every subsequent use of `result`. Bash strips **trailing** newlines from command substitution output, so `result` in the example no longer contains the final newline.

### 7.1. Store the result now or recompute when needed?

```bash
state='before'
snapshot="$(printf '%s' "$state")"
state='after'

printf 'Saved: %s\n' "$snapshot"
printf 'Computed now: %s\n' "$(printf '%s' "$state")"
# Saved: before
# Computed now: after
```

`snapshot` holds the string computed at assignment time; `$(printf ... "$state")` on the last line is evaluated when that last line executes.

If you need dynamic recomputation without repeating an expression, define a function:

```bash
state='one'
show_state() { printf '%s\n' "$state"; }
show_state
state='two'
show_state
```

The function is called twice, and `"$state"` inside the function expands on **each call**, unlike saving a static result string beforehand.

### 7.2. Variable side effects inside command substitution

In Bash, command substitution typically runs in a **subshell environment**. Therefore, assignments inside it do not update parent shell variables:

```bash
counter=0
captured="$(counter=99; printf 'ready')"
printf 'counter=%s; captured=%s\n' "$counter" "$captured"
# counter=0; captured=ready
```

This illustrates the difference between "evaluating an expression for its output" and "running in the parent shell's variable context". If you need to update a parent variable, assign in the parent shell or communicate explicitly via stdout, files, or an IPC mechanism.

### 7.3. Do not mask exit status during assignment

An assignment containing command substitution can carry the substitution's exit status, whereas wrapping it with another builtin can mask a failure status:

```bash
output="$(false)"
status=$?
printf 'Assignment status: %s\n' "$status"
# Assignment status: 1
```

If you need both `export` and error checking, separate them into two statements:

```bash
if output="$(some_command)"; then
    export output
else
    printf 'some_command failed\n' >&2
    exit 1
fi
```

The last example uses an illustrative command name `some_command`; replace it with an actual program in a test script. When you place `export output="$(some_command)"` in the same statement, the success exit code of `export` can hide a non-zero exit code from `some_command`.

## 8. Expansion timing with redirections and here-documents in Bash

Where you place quotes also affects whether the shell expands data fed into stdin.

With a here-document, if the **delimiter is quoted**, the body is generally not expanded:

```bash
name='An'

cat <<'EOF'
Hello $name
EOF
# Hello $name
```

If the delimiter is **unquoted**, the shell can expand variables and command substitutions inside the body per here-document rules:

```bash
name='An'

cat <<EOF
Hello $name
EOF
# Hello An
```

This is a common source of bugs when generating configuration files containing `$` characters, especially content that might include passwords, templates, or code in another language. Quote the delimiter if you want literal output.

Another case is redirection paths:

```bash
target='./result file.txt'
printf 'OK\n' > "$target"
```

Use `"$target"` to keep a filename containing spaces as a single path. Output redirection `>` creates or overwrites the target file; when testing, choose a dedicated path to avoid losing existing data.

## 9. PowerShell: assignment, strings, and evaluation timing

PowerShell has an **expression and object** model. Variables like `$name` do not need `export` to be read within the same PowerShell session, though ordinary PowerShell variables differ from environment variables `$env:NAME`. Do not apply Bash word-splitting or globbing rules directly to PowerShell.

### 9.1. Assigning and reading at call time

```powershell
$name = 'An'
$message = "Hello $name"
$name = 'Binh'

Write-Output $message   # Hello An
Write-Output "Hello $name"  # Hello Binh
```

Like Bash, `$message` holds the string created at assignment time. When `Write-Output "Hello $name"` runs later, PowerShell expands `$name` again with its new value.

PowerShell also has single-quoted and double-quoted strings:

```powershell
$name = 'An'
'Hello $name'     # Preserves literal $
"Hello $name"     # Expands to Hello An
```

Inside double-quoted strings, simple variable references are expanded; **property access or complex expressions** should use `$(...)`:

```powershell
$person = [pscustomobject]@{ Name = 'An'; Age = 20 }
"Name: $($person.Name), age: $($person.Age)"
# Name: An, age: 20
```

If you only write `"$person.Name"`, PowerShell does not automatically treat the whole string as accessing the `Name` property as intended. `$($person.Name)` explicitly communicates **which part must be evaluated**.

### 9.2. Quotes and multiline strings in PowerShell

PowerShell uses here-strings to store multiline content:

```powershell
$name = 'An'

$literal = @'
Hello $name
'@

$expanded = @"
Hello $name
"@

Write-Output $literal
Write-Output $expanded
```

Single-quoted here-strings do not expand variables; double-quoted here-strings do. When storing templates or generating configuration text, quote choice affects **string creation timing** immediately. Note that the opening and closing lines of a here-string must follow PowerShell syntax; in the example, `'@` and `"@` are placed at the start of the line.

### 9.3. Evaluation timing of `$(...)` and script blocks

In PowerShell, `$(expression)` is the **subexpression operator**, and does not spawn a child shell process like Bash's `$(command)`. It evaluates an expression or command within the PowerShell context:

```powershell
$name = 'An'
$greeting = "Hello $($name.ToUpperInvariant())"
# $greeting is 'Hello AN'
```

If you want to **defer** evaluation until needed, store a **script block**:

```powershell
$mode = 'draft'
$showMode = { "Mode=$mode" }
$snapshot = "Mode=$mode"

$mode = 'ready'
& $showMode    # Mode=ready
$snapshot     # Mode=draft
```

When assigning `$showMode = { ... }`, PowerShell creates an object holding code; the code inside is evaluated when `& $showMode` is called. Meanwhile, `$snapshot` is a string already expanded at assignment time.

In PowerShell, `& { ... }` typically executes the script block in a child scope **of the same process**; if you need to update a PowerShell variable in the calling scope, dot-sourcing `. { ... }` can be used when appropriate. This is a **scope rule**, distinct from Bash's process/subshell boundary.

### 9.4. PowerShell environment variables are also read at runtime

```powershell
$env:LESSON_MODE = 'staging'
$line = "Mode=$env:LESSON_MODE"
$env:LESSON_MODE = 'production'

Write-Output $line                   # Mode=staging
Write-Output "Mode=$env:LESSON_MODE" # Mode=production
Remove-Item Env:LESSON_MODE
```

`$env:LESSON_MODE` resides in the PowerShell process environment. Child programs launched after the variable is set usually inherit the corresponding environment at process creation time. A child program modifying its own environment does not automatically change the parent PowerShell session's environment.

## 10. Default values and differences between PowerShell 5.1 and 7+

PowerShell 7 supports the null-coalescing operator `??`:

```powershell
# PowerShell 7+
$value = $null
$result = $value ?? 'default'
Write-Output $result   # default
```

This operator uses the right-hand value only when the left-hand side is **`$null`**. If the variable is an empty string `''`, `??` keeps the empty string. Thus it is not strictly equivalent to Bash's `${value:-fallback}`, which also selects the default when the variable is empty.

Windows PowerShell 5.1 **does not support** `??`. You can use a compatible `if` statement:

```powershell
$value = $null
if ($null -eq $value) {
    $result = 'default'
} else {
    $result = $value
}
Write-Output $result
```

For data from the environment, you must also distinguish empty strings, missing variables, `$null`, and differences across PowerShell versions and OSes. Avoid relying on vague assumptions about an "empty variable" when that value drives script branching.

## 11. Comparing common mistakes between Bash and PowerShell

| Symptom | Why it happens | How to check/fix |
| --- | --- | --- |
| Bash prints old value with `X=new command "$X"` | Argument `"$X"` is expanded by the shell before the invoked command uses the temporary assignment | Assign in a separate statement if you want to change the shell; or let the child shell perform the expansion. |
| Bash passes a filename with spaces as two arguments | Unquoted `$path` undergoes word splitting | Use `"$path"` when passing a single path. |
| Bash replaces `*.txt` with multiple filenames | Filename/glob expansion on an unquoted command word | Quote when literal characters are needed; consider arrays for lists. |
| Variables inside a template string do not auto-update | The string was expanded at assignment and stored | Recompute the string when needed; use a function/script block if you want deferral. |
| Bash `$(...)` fails to modify outer shell variables | Command substitution runs in a subshell environment | Assign in the parent shell or pass results explicitly. |
| PowerShell `"$obj.Prop"` produces odd output | Only simple variable names expand directly | Use `"$($obj.Prop)"`. |
| Single-quoted PowerShell string prints literal `$name` | Single quotes create literal strings | Use double quotes if expansion is desired. |
| Using `??` on Windows PowerShell 5.1 causes a syntax error | Operator exists only in PowerShell 7+ | Use `if ($null -eq $value)` for compatibility. |
| Value from `$(command)` is missing trailing newline | Bash strips trailing newlines in command substitution | Do not use command substitution to preserve exact binary data or trailing newlines. |
| Script reads a different variable value than expected | Shell/process was launched with a different environment or scope | Print non-sensitive values, and verify the shell, scope, CWD, and process creation timing. |

When debugging an expansion issue, answer in order: **where was the variable assigned?** → **when was the expression evaluated?** → **was it inside quotes?** → **which shell/scope/process executed the command?**. This is usually the fastest way to locate the root cause rather than staring only at the final printed output.

## 12. Self-check exercises

### Exercise A — Stored string vs. changing variable

Predict the Bash output:

```bash
word='one'
first="value=$word"
word='two'
printf '%s | %s\n' "$first" "value=$word"
```

**Answer:** `value=one | value=two`. Assigning `first` stored the string with the old value; the second expression expands when `printf` executes.

### Exercise B — Difference between quotes

```bash
user='Lan'
printf '%s\n' 'Hello $user'
printf '%s\n' "Hello $user"
```

**Answer:** first line is `Hello $user`, second line is `Hello Lan`. Single quotes preserve characters literally; double quotes enable parameter expansion.

### Exercise C — Expansion in the same command as a temporary assignment

```bash
TAG='old'
TAG='new' printf '%s\n' "$TAG"
TAG='new' bash -c 'printf "%s\n" "$TAG"'
printf '%s\n' "$TAG"
```

**Answer:** `old`, `new`, `old` respectively. The first `printf` receives the argument expanded from the initial environment; the child Bash expands `TAG` in its temporary environment; the parent shell's `TAG` remains unchanged.

### Exercise D — Default value with side effect

```bash
unset option
printf 'One: %s\n' "${option:-safe}"
printf 'Two: %s\n' "${option:=stored}"
printf 'Three: %s\n' "$option"
unset option
```

**Answer:** `One: safe`, `Two: stored`, `Three: stored`. `:-` only returns the fallback value; `:=` also assigns the value into the variable upon expansion.

### Exercise E — PowerShell eager vs. deferred evaluation

```powershell
$count = 1
$saved = "count=$count"
$render = { "count=$count" }
$count = 2
Write-Output $saved
& $render
```

**Answer:** `count=1` then `count=2`. `$saved` is a snapshot at assignment time; `$render` evaluates its body only when the script block is invoked.

### Exercise F — Two multiline string forms

In PowerShell:

```powershell
$name = 'Ha'
$a = @'
Hello $name
'@
$b = @"
Hello $name
"@
Write-Output $a
Write-Output $b
```

**Answer:** `$a` contains literal `Hello $name`; `$b` contains `Hello Ha`. The quote style of a here-string determines whether variables expand when the string is created.

## 13. Organizing scripts for predictable expansion

A clean script should separate **configuration inputs**, **variables holding results computed at a point in time**, and **functions or code blocks recomputed when called**. Choose variable names that reflect intent: `config_path` is the selected path; `initial_mode` is a snapshot of initial state; `get_current_mode` is a function reading current state.

When writing Bash, quote expanded data values and use arrays when you truly want to pass multiple arguments. When writing PowerShell, prefer variables/objects and `$()` syntax for property access inside double-quoted strings; avoid confusing a result string with code stored for later execution. In particular, never use `eval`, invoke extra shells, or concatenate strings to build command code when data only needs to be passed as an argument.

Whenever you see `$name`, `${name}`, `$(...)`, or `"$($object.Property)"`, determine **when that expression is evaluated** and **what data its result becomes**. Mastering those two questions makes value assignment, defaults, variable expansion, environment setup, and flow control in scripts much more predictable.
