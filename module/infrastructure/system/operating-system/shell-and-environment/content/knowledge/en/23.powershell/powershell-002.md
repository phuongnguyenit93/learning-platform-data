# Expression Mode and Argument Mode

## 1. The Problem: PowerShell Can Interpret the Same Symbols Differently

Consider two statements:

```powershell
2 + 3
Write-Output 2+3
```

The first is an arithmetic expression, producing `5`. The second invokes the `Write-Output` cmdlet and passes the text argument `2+3`; it **does not automatically evaluate to 5**. If you want to pass the result of the addition, use:

```powershell
Write-Output (2 + 3)
```

All three contain similar characters, yet their **syntactic contexts** differ. This is the key to the lesson: PowerShell has an **expression mode** and an **argument mode**. The parser can switch between the two modes within a single line.

This lesson belongs to the **PowerShell** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The module aims to build mastery of command-line environments across shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes; practicing scripting, process control, `PATH`, and comparing Bash with PowerShell for safe, verifiable automation.

**Learning objectives:** After this lesson, you will be able to:

1. Recognize when the parser is interpreting an **expression** versus reading **command arguments**.
2. Explain the evaluation of literals, operators, variables, quotes, parentheses, arrays, and hashtables.
3. Distinguish cmdlet parameter names from argument values and PowerShell operators.
4. Invoke commands from variables, use splatting, and pass untrusted data without executing it as code.
5. Separate the PowerShell parser from the argument-passing step to native executables, which also depends on PowerShell version and OS.
6. Write examples runnable in PowerShell 5.1 or 7+, with version limits clearly stated.

## 2. Concept Map: Where Does the Parser Switch Modes?

```mermaid
flowchart TD
    A["Read statement / pipeline"] --> B["Parse in expression context"]
    B --> C{"Command invocation syntax encountered?"}
    C -->|"No"| D["Expression: literals, operators, variables, calculations"]
    C -->|"Yes"| E["Command name / call operator / command invocation"]
    E --> F["Arguments: parameters, barewords, quoting, expansion"]
    F --> G{"Parentheses / subexpression present?"}
    G -->|"Yes"| H["Parse inner part under matching expression/command syntax"]
    H --> F
    G -->|"No"| I["Parameter binding / native argument passing"]
    D --> I
    I --> J["Execute cmdlet/function/script/native command"]
```

This diagram is a **mental model**, not a full replacement for PowerShell's grammar. Upon encountering a command call, the parser switches to reading arguments under command invocation rules. However, tokens such as `(...)` and `$(...)` establish **their own parsing context**, so a single line does not stay in "one single mode" from start to finish.

Ask three questions before fixing a syntax error:

- At this position, is PowerShell expecting **an expression** or **a command name/argument**?
- Is `-Something` an **operator** or a **command parameter name**?
- Will PowerShell **evaluate this value to an object**, **expand it into a string**, or **forward it as argv to a native executable**?

## 3. Expression Mode

In **expression mode**, syntax resembles a programming language: numbers are numbers, variables are evaluated, operators perform operations, and parentheses set precedence.

```powershell
1 + 2 * 3
(1 + 2) * 3

$price = 12
$quantity = 4
$total = $price * $quantity

$total
$total -gt 40
'Power' + 'Shell'
```

The outputs in order are `7`, `9`, variable assignment, `48`, `True`, and the string `PowerShell`. The `-gt` comparison operator is understood inside an **expression**; it is not a cmdlet parameter name.

Common expression contexts:

- Right-hand side of assignment: `$n = 2 + 3`.
- Conditionals: `if ($n -gt 4) { ... }`.
- Parenthesized calculations: `(2 + 3)`.
- Array elements, hashtable values, or explicitly constructed expressions.
- A standalone expression like `1 + 2` where PowerShell permits it.

**Do not infer from the presence of digits that a command argument will be calculated.** Expression parsing depends on **syntactic position**, not character type alone.

## 4. Argument Mode

Once PowerShell recognizes a command call, it reads what follows under **argument** rules. Many barewords are treated as expandable strings rather than arithmetic expressions.

```powershell
Write-Output hello
Write-Output hello-world
Write-Output 2+3
Write-Output '2+3'
```

Here `hello`, `hello-world`, and `2+3` are all passed as input data to `Write-Output`. The single-quoted case is also the string `2+3`; single quotes make the intent clearer.

Quick mental test:

| Syntax | Primary Context | Meaningful Result |
|---|---|---|
| `2 + 3` | Expression | Number 5 |
| `Write-Output 2+3` | Command argument | String `2+3` |
| `Write-Output (2 + 3)` | Argument containing grouping expression | Number 5 |
| `$x = 2 + 3` | Right-hand side of assignment | `$x` is 5 |
| `Write-Output "$x"` | Argument is expandable string | String `5` after assignment |

PowerShell may also perform **parameter binding and type conversion** after parsing. A parameter typed as `[int]` can convert a numeric string into an integer; that does not mean the parser evaluates every piece of text as an expression.

## 5. Line Start and Command Position Decide a Lot

A standalone string in expression mode does not turn into a command call:

```powershell
'Get-Date'
```

This outputs the string `Get-Date` itself. By contrast:

```powershell
Get-Date -Format 'yyyy-MM-dd'
```

PowerShell recognizes `Get-Date` as a command name; `-Format` is bound as a parameter name, and the date format string is its value. To invoke a command name stored in a variable or containing spaces in a path, you must use the **call operator** `&` (covered later).

```powershell
$commandName = 'Get-Date'
& $commandName -Format 'yyyy-MM-dd'
```

**There is no rule saying "put quotes around a command name to execute it."** Putting a name in quotes simply creates a string; to **invoke** it, you need invocation syntax such as `&`.

## 6. Arithmetic: What Happens to `+`, `*`, and Spaces?

Compare:

```powershell
# Expression mode:
10 + 5
10 * 5

# Argument mode:
Write-Output 10+5
Write-Output 10*5

# Force the part to evaluate back to expression mode:
Write-Output (10 + 5)
Write-Output (10 * 5)
```

In the `Write-Output` calls, `10+5` and `10*5` are text arguments, not addition or multiplication. Adding space-separated tokens also **does not make PowerShell infer arithmetic** in argument mode.

To pass a computed result, **wrap the expression in `(...)`** or compute it beforehand:

```powershell
$calculated = 10 * 5
Write-Output $calculated
```

This is useful when calling a cmdlet that expects a numeric option, such as `-Seconds (1 + 2)`, instead of writing `-Seconds 1+2` and expecting addition to occur.

## 7. Barewords Do Not Have a "Fixed Type"

An unquoted value in argument mode may be parsed as a string, whereas in expression mode similar syntax might be a command name or an expression error.

```powershell
Write-Output report-2026
Write-Output ready
Write-Output 'report-2026'
Write-Output 'ready'
```

Do not assume every bareword means a variable or command invocation. PowerShell has specific rules for token-leading characters such as `$`, `@`, and quotes. Several punctuation marks also have syntactic roles outside strings.

**Readable practice:** when a value is text data—especially strings containing spaces, brackets, special characters, or math symbols—quote it explicitly. When a value is the result of an expression, put it in a variable or `(...)`.

## 8. Parentheses Create a Clear Boundary for Expression Evaluation

An argument written as `(...)` uses its inner evaluated result as an object computed under PowerShell syntax:

```powershell
Write-Output (4 + 6)
Write-Output ('a' + 'b')

$items = @('a', 'b', 'c')
Write-Output ($items.Count)
```

The results are `10`, `ab`, and `3`, respectively. Advantages:

- The parser has a clear signal that the interior is not a bareword.
- Operators, member access, and method calls can be used in the proper context.
- The cmdlet receives the **resulting object** instead of an unevaluated source string.

`(...)` does not mean only arithmetic can occur inside; a command call can also reside inside parentheses when the grammar allows:

```powershell
Write-Output (Get-Date -Format 'yyyy')
```

In this case, PowerShell executes `Get-Date` inside the grouping expression, obtains the command's result, and passes it to `Write-Output`.

## 9. Single Quotes: Literal Strings Without Variable Interpolation

In PowerShell, a single-quoted string generally preserves `$` and escape-like sequences verbatim; it **does not automatically expand variables**:

```powershell
$name = 'Lan'

Write-Output 'Hello $name'
Write-Output 'Line1\nLine2'
```

The outputs are the literal characters, without replacing `$name` with `Lan` or turning `\n` into a newline. This differs from what developers used to C/JavaScript expect: **backslash is not the general escape character of PowerShell strings**.

To include a single quote inside a single-quoted string, double the single quote:

```powershell
Write-Output 'It''s a literal string.'
```

Single quotes are convenient when displaying strings containing `$`, double quotes, backslashes, or content where you **do not want PowerShell interpolation**.

## 10. Double Quotes: Expandable Strings

Double-quoted strings typically **expand simple variables** and support escape sequences under PowerShell syntax:

```powershell
$name = 'Lan'
$count = 3

Write-Output "Hello $name"
Write-Output "Count: $count"
Write-Output "Path example: C:\Temp\report.txt"
```

With `$name='Lan'`, the first line outputs `Hello Lan`. Backslashes in the Windows path are preserved normally. Do not confuse this with Bash, where `\` acts as an escape character in many contexts.

PowerShell uses the **backtick (ASCII 0x60)** as its escape character. Inside an expandable string:

```powershell
Write-Output "First`nSecond"
Write-Output "Literal dollar: `$name"
Write-Output "Quote: `"hello`""
```

The backticks before `n`, `$`, and double quotes in the code are **real PowerShell syntax**, not backslashes.

## 11. Backtick: Escaping and Line Continuation

PowerShell uses the backtick (ASCII 0x60) to escape special characters or continue statements across lines, rather than backslash as in many Bash syntaxes.

```powershell
Write-Output "A`tB"
Write-Output "First`nSecond"
Write-Output "Literal dollar sign: `$"

# Two physical lines belonging to one command:
Write-Output -InputObject `
    'ready'
```

A trailing backtick at the end of a line breaks easily if there is **trailing whitespace or a comment after it**. For line wrapping, prefer parentheses, arrays, or splatting. Inside a single-quoted string, a backtick normally remains literal.

## 12. Whitespace, Semicolons, and Pipelines

```powershell
Write-Output 'alpha beta'
Write-Output 'alpha','beta'

Write-Output 'first'; Write-Output 'second'
Write-Output 'first; second'

Write-Output 'x|y'
Write-Output 'x' | ForEach-Object { $_.ToUpperInvariant() }
```

Whitespace usually separates arguments in a command invocation. Outside strings, `;` separates statements; `|` connects pipeline stages. Inside quoted strings, those characters are **data**, not control syntax.

In the example above, `Write-Output 'alpha','beta'` passes a two-element list; **not every cmdlet accepts multiple space-separated positional arguments**. Specifically, `Write-Output 'alpha' 'beta'` can trigger a binding error because `Write-Output` does not declare two separate positional parameters.

Do not rely on a "just add spaces" rule to turn a bareword with operators into an expression; to perform calculation, place the operation inside `(...)` or compute it beforehand.

## 13. `$` Variables and Barewords Are Not Synonymous

`$name` is a PowerShell variable, whereas the bareword `name` in an argument position is usually a string:

```powershell
$name = 'Lan'
Write-Output name
Write-Output $name
Write-Output "$name"
Write-Output '$name'
```

The outputs are `name`, `Lan`, `Lan`, and `$name`. When placing a variable name right next to a suffix, use brace-delimited syntax:

```powershell
$name = 'report'
Write-Output "${name}-final"
```

The final form uses dollar + braces (`$` + `{name}`), telling the parser where the variable name ends before `-final`. `$env:PATH` reads the environment through a PowerShell provider/drive and is not equivalent to a Bash-style `$PATH` variable.

## 14. Member Access: Passing an Object vs. Printing a Property

```powershell
$record = [pscustomobject]@{
    Name = 'report'
    Count = 3
}
$record.Name
Write-Output ($record.Count)
Write-Output "Name=$($record.Name); Count=$($record.Count)"
```

A dot in expression mode accesses a property. Inside an expandable string, to interpolate a property or expression, use `$(...)`. A string like `"$record.Name"` does not automatically evaluate member access that way.

You can also use the format operator inside an expression:

```powershell
Write-Output ('Name={0}; Count={1}' -f $record.Name, $record.Count)
```

When a property must be passed as an **object argument**, `($record.Count)` or a precomputed variable makes the intent clearer.

## 15. `$(...)`: Subexpressions and Conversion to Text

```powershell
$x = 7
Write-Output "Double=$($x * 2)"
Write-Output "Date=$(Get-Date -Format 'yyyy-MM-dd')"

$values = @(1, 2, 3)
Write-Output "Values=$($values -join ',')"
```

`$(...)` evaluates the statements inside and captures their output. Inside a double-quoted string, the result must be **converted to text**. A multi-object collection may be joined according to string conversion rules; do not use string interpolation when a cmdlet needs an object/array with its type intact.

PowerShell's `$(...)` is not fully equivalent to Bash's command substitution, because object/string boundaries, parsing, and expansion differ.

## 16. Comparison Operators and Named Parameters Are Different

```powershell
5 -gt 3
'cat' -eq 'cat'
'report.txt' -like '*.txt'
'abc123' -match '\d+'

Write-Output (5 -gt 3)
Write-Output ('report.txt' -like '*.txt')
```

These examples return Boolean `True`. The `-gt` operator has logical meaning in an expression context, whereas `-Format` in `Get-Date -Format 'yyyy'` is a named parameter of a cmdlet. Do not write `Write-Output 5 -gt 3` expecting the parser to evaluate it: it can cause a **parameter binding** error.

## 17. Named Parameters and Argument Values Have Distinct Roles

A cmdlet accepts parameters by name, position, and type:

```powershell
Get-Date -Format 'yyyy-MM-dd'

$text = '-Format'
Write-Output $text
Write-Output '-InputObject'
```

- `-Format` after `Get-Date` is a **parameter name** recognized by the binder.
- `'yyyy-MM-dd'` is the argument value.
- `'-InputObject'` in quotes is a **string value**; it is not automatically converted into a parameter name when passed as data.

A common mistake is an unquoted value starting with `-` being interpreted as a parameter:

```powershell
Write-Output '-Warning'
```

**Type conversion occurs after parsing**: if a parameter is declared as `[int]`, the binder can convert a numeric string into an integer, but it will not automatically evaluate `'2+3'` as addition.

## 18. `--`: End-of-Parameters, Does Not Disable the Parser

PowerShell supports the **end-of-parameters token** `--` where applicable: tokens after it are no longer treated as cmdlet parameter names.

```powershell
# Illustrating a value that looks like a parameter name:
Write-Output -- -InputObject

# Explicit quoting, usually easier to read:
Write-Output '-InputObject'
```

Do not confuse `--` with `--%` (the Windows-limited stop-parsing token). `--` does not disable all PowerShell **variable expansion, quoting, or argument parsing** rules.

When calling a native executable, `--` is typically passed to the target program as an argument, and the program itself decides whether it means "end of options."

## 19. Arrays: Commas, `@(...)`, and Object Output

A comma creates an array in expression mode:

```powershell
$numbers = 1, 2, 3
$letters = @('a', 'b', 'c')

$numbers.GetType().Name
$numbers.Count
$letters[0]
```

The PowerShell pipeline usually **enumerates** array elements when emitted to the Success stream:

```powershell
Write-Output @(1, 2, 3)
Write-Output -NoEnumerate @(1, 2, 3)
```

Although terminal rendering may look similar, `-NoEnumerate` preserves the array as a single object in `Write-Output` output. A downstream consumer can then distinguish a collection object from individually emitted elements.

`@(...)` is an array subexpression; it does not mean every character inside is literal argument text.

## 20. Hashtable Literals `@{...}`

```powershell
$settings = @{
    Name = 'report'
    Enabled = $true
    RetryCount = 3
}

$settings['Name']
$settings.Enabled
Write-Output -InputObject $settings
```

`@{...}` creates a hashtable; newlines or `;` separate hashtable entries. This is a **data/expression context**, not a shell command automatically executed because of curly braces.

Distinguish three forms:

| Form | Meaning |
|---|---|
| `@('a', 'b')` | Array subexpression / array literal |
| `@{ Name = 'a' }` | Hashtable literal |
| `@options` in a command call | Splatting a variable containing a hashtable or array |

If you need machine-readable JSON, serialize the object with `ConvertTo-Json`; do not treat the default formatter output of a hashtable as a stable schema.

## 21. Script Blocks `{ ... }` Do Not Auto-Run Immediately

A script block is an object containing statements that can be executed when invoked or passed to a cmdlet that accepts a script block:

```powershell
$work = { 2 + 3 }

# Printing a script-block object does not invoke it:
$work.GetType().Name

# Deliberately executing the script block:
& $work

# Element-wise command receiving a script block:
1, 2, 3 | ForEach-Object { $_ * 2 }
```

The result of `& $work` is 5. Braces `{...}` are commonly used in `if`, `function`, `ForEach-Object`, and other PowerShell constructs, which **does not mean every block executes as soon as the parser sees it**.

Never construct a script block from untrusted text and invoke it with `&`: that is code execution. Keep data as objects or strings and execute only reviewed logic.

## 22. Splatting: `@name` Is Structured Argument Expansion

Splatting passes a hashtable variable as **named parameters**, or an array as **positional arguments**:

```powershell
$options = @{
    Format = 'yyyy-MM-dd'
}

Get-Date @options

# Positional splatting example with a function having two positional parameters:
$values = @('alpha', 'beta')
& {
    function Show-Pair {
        param([string]$First, [string]$Second)
        Write-Output "$First + $Second"
    }

    Show-Pair @values
}
```

`@options` in the call above is not a string containing `@`. PowerShell expands hashtable entries into parameter/value pairs via the binder.

**Benefit:** clean code structure when passing many options; avoids building a command string and re-parsing it. However, it is not automatically safe if the *command name* or *parameter names* themselves come from an unauthorized source.

When using user-supplied data, **allow only keys predefined by the program**, validating types and values before splatting.

## 23. The Call Operator `&`: Invoking a Command Name Stored in a Variable

`&` tells PowerShell to **invoke** a command name, command path, or script block:

```powershell
$commandName = 'Get-Date'
& $commandName -Format 'yyyy'

$operation = { 6 * 7 }
& $operation
```

`& $commandName` invokes `Get-Date` and binds `-Format` as a parameter. `& $operation` runs the script block and outputs 42.

If you write:

```powershell
$commandName
```

PowerShell only outputs **the variable's contents** (a string) and does not turn it into a command. Likewise, a quoted path to an executable does not run automatically when merely evaluated as a string.

## 24. `&` Does Not Split a Command String into Name and Arguments

Common incorrect pattern:

```powershell
$commandLine = 'Get-Date -Format yyyy'

# DO NOT do this; it tries to find a command whose name is the entire string:
# & $commandLine
```

**The call operator does not re-parse string contents as PowerShell source code.** It treats the string as the identifier of *the command to invoke*. Proper design:

```powershell
$command = 'Get-Date'
$format = 'yyyy'

& $command -Format $format
```

When calling a native executable, pass **the executable path and a separate argument list**. Never concatenate raw user input into a source string and feed it to `Invoke-Expression`; that creates a command injection risk.

## 25. Call Operator `&` and Dot-Sourcing `.` Differ in Scope

When invoking a script block with `&`, PowerShell typically executes it in a **child scope**; dot-sourcing `.` typically executes it in the current scope:

```powershell
$x = 'before'
$block = { $x = 'inside' }

& $block
Write-Output "After &: $x"

. $block
Write-Output "After dot-source: $x"
```

With this simple script block, after `&` the caller's `$x` remains `before`; after dot-sourcing, it becomes `inside`. **Scope** is not a kind of token quoting; it is how invoking code affects state.

A dot-sourced file can modify the caller's variables/functions/aliases and run commands immediately. Only dot-source **trusted** files that belong to a script library designed to be loaded this way.

## 26. `&` and Invocations Whose Names Contain Spaces

Suppose an executable or script has a path containing spaces. **Quotes simply create a path string**, while the call operator uses that string as the command name:

```powershell
# Structural example; do not run an unverified file:
# $exe = 'C:\Program Files\Example\example.exe'
# & $exe '-mode' 'safe'
```

Do not embed double quotes inside every argument out of Bash habit when passing values to PowerShell cmdlets. For native executables, PowerShell also has a **native argument passing** layer, discussed below.

## 27. Parser Modes in a Multi-Stage Pipeline

Each command in a pipeline has its own **argument positions**. An expression at the start of a pipeline can produce values for downstream commands:

```powershell
1, 2, 3 | ForEach-Object { $_ * 10 }

$numbers = @(4, 5, 6)
$numbers | Where-Object { $_ -gt 4 }
```

In `ForEach-Object { $_ * 10 }`, the curly braces form a script block executed by the cmdlet; `$_ * 10` inside is an expression. After the pipeline bar, `ForEach-Object` is parsed as a command name and `{ ... }` as an argument per grammar rules.

This is why you should never label an entire line as "argument mode" or "expression mode."

## 28. Wildcards: The Parameter Decides What `*` Means

In PowerShell, `*` in a path argument **does not guarantee the shell automatically expands it into a file list** as in POSIX shells. A cmdlet whose parameter supports wildcards interprets the pattern according to its own rules.

```powershell
# Read-only metadata of the current directory, modifies no files:
Get-ChildItem -Path '.'

# Illustrative examples, results depend on actual files:
# Get-ChildItem -Path '*.txt'
# Get-Content -LiteralPath './report[1].txt'
```

- `-Path` on many FileSystem cmdlets accepts wildcards.
- `-LiteralPath` indicates a literal path, important when filenames contain `[`, `]`, or `*`.
- A native executable may receive `*.txt` as **a literal string** if the executable itself does not expand wildcards; do not assume Bash behavior.

Quoting prevents some syntactic interpretation at the parser layer, but **does not automatically disable wildcard semantics on a `-Path` parameter**. To target an exact file, use `-LiteralPath` when the cmdlet supports it.

## 29. Redirection and Pipelines Are Syntax, Not Literal Arguments

PowerShell has operators to redirect output streams, such as `>` or `2>`, and `|` to connect stages. These symbols **are not merely characters in an argument** when placed in syntactic positions.

```powershell
# Writes no files:
Write-Output 'a>b'
Write-Output 'a|b'

# Syntax examples, for reference only:
# Get-Date > './date-output.txt'
# Get-Item './not-found' 2> './errors.txt'
```

To pass `>`, `<`, `|`, or `;` as data, quote the string. In PowerShell, `<` is not a supported input-redirection operator equivalent to Bash's `<` in the same way.

**Do not treat safe redirection as a consequence of incidental quoting.** Controlling stdout/stderr requires understanding streams and the type of program invoked. PowerShell cmdlet pipelines carry objects, whereas native commands usually emit byte/text streams.

## 30. The Third Boundary: Invoking a Native Program

After the PowerShell parser recognizes a command, PowerShell must **pass arguments to the native executable** if the command is an external program. This is a different layer from parsing a PowerShell expression and different from cmdlet parameter binding.

```mermaid
flowchart LR
    A["PowerShell source"] --> B["Parser: expression / argument mode"]
    B --> C["Evaluated PowerShell arguments"]
    C --> D{"Command type"}
    D -->|"Cmdlet/function"| E["Parameter binder: named, positional, type conversion"]
    D -->|"Native executable"| F["Native argument marshalling: argv/command line by OS/version"]
    E --> G["PowerShell objects/streams"]
    F --> H["Executable parses its own argument flags"]
```

For example, if a native executable expects an **argv array**, it is best to keep the executable path and each argument separate:

```powershell
# Illustrative template; do not run without a verified executable:
# $exe = '/absolute/path/to/trusted-tool'
# $arguments = @('--name', 'alpha beta', '--count', '3')
# & $exe @arguments
```

PowerShell handles syntax first; preserving argument boundaries afterward depends on PowerShell/OS and the target program. **Do not manually build command-line text** when you can pass arguments separately.

## 31. Windows PowerShell 5.1 and PowerShell 7.3+ Have Different Native Argument Passing

Key issues when invoking native executables:

| Environment | Notable Behavior |
|---|---|
| Windows PowerShell 5.1 | Legacy native argument passing; quotes and empty args have legacy limitations |
| PowerShell 7.0–7.2 | Some legacy behaviors may still apply; verify the specific build |
| PowerShell 7.3+ | Improved native argument passing and `$PSNativeCommandArgumentPassing` preference |
| Windows in PowerShell 7.3+ | `Windows` mode includes compatibility handling for certain special commands/files |
| Linux/macOS with modern PowerShell | Typically passes argv via Unix-appropriate native process mechanisms |

`$PSNativeCommandArgumentPassing` supports modes such as `Legacy`, `Standard`, and `Windows` depending on version and platform. Do not assume this variable exists in Windows PowerShell 5.1.

Safe, read-only check:

```powershell
$PSVersionTable.PSVersion

if ($PSVersionTable.PSVersion -ge [version]'7.3') {
    Write-Output "Native passing mode: $PSNativeCommandArgumentPassing"
}
```

Edge cases that must be tested when upgrading versions: **empty-string arguments**, **embedded double quotes**, whitespace, non-ASCII/Unicode, and native tools using custom parsers such as `cmd.exe` or batch files.

## 32. `--%`: Stop-Parsing Token with Narrow Scope

PowerShell supports the **stop-parsing token** `--%` for certain native command scenarios on Windows. It causes the remainder of the command line to be handled more literally, with exceptions such as Windows-style `%ENVVAR%` expansion.

```powershell
# Illustrative example for Windows ONLY; do not run blindly:
# native-tool.exe --% /special:(value) &literal
```

Important distinctions:

- `--%` **is not meant for cmdlets/functions**.
- On non-Windows platforms, **do not rely on it**.
- Using it limits your ability to use PowerShell variable/expression syntax to build trailing arguments.
- It is not safer for input if the target executable has its own parser and untrusted data is spliced in.
- Do not confuse it with the `--` end-of-parameters token.

For portable scripts, prefer **argument arrays**, explicit quoting, and testing how the native executable receives argv rather than using `--%` as a universal workaround.

## 33. Native argv with Spaces, Quotes, and Empty Arguments

Values:

```powershell
$arguments = @(
    'alpha beta'
    'quoted "value"'
    ''
    'C:\Temp\report.txt'
)
```

Logically, this is **four elements** in a PowerShell array. When passed to a native executable, the PowerShell version and OS determine whether the arguments are preserved as expected.

Do not deduce from an array having 4 elements that the executable receives exactly 4 argv items across all PowerShell/Windows versions, especially under legacy native argument passing. When an API requires exact boundaries, **test argv with a trusted project argument-echo executable** on the target PowerShell version and OS.

**Do not manually wrap each array element in double quotes** without understanding marshalling. Literal quotes inside data differ from source-code token delimiters; manual double-quoting can introduce extra quote characters or break parsing.

## 34. PowerShell Arguments and the `cmd.exe` Parser Must Not Be Conflated

A command like:

```powershell
# Structural illustration only, do not execute:
# & 'cmd.exe' '/c' 'echo hello & echo world'
```

passes through **two parsers**: first PowerShell parses the arguments, then `cmd.exe` interprets the command text after `/c` under its own grammar. The `&` inside the command text acts as a `cmd.exe` command separator, even though PowerShell passed the entire string as one argument.

Similarly:

- `bash -c 'source text'`: Bash parses the text again.
- `pwsh -Command 'source text'`: the child PowerShell process parses the text again.
- `Invoke-Expression`: PowerShell parses a string as code.
- An SQL interpreter, template engine, or config interpreter: each has its own grammar.

Therefore, **no single quoting mechanism prevents injection across all parser layers**. Avoid passing raw user input into a "command text" parameter; use structured data APIs/arguments, allowlists, and clear boundaries.

## 35. Format Operator `-f`: Place Inside an Expression

PowerShell provides the `-f` string formatting operator:

```powershell
'Total={0}' -f (2 + 3)
'Name={0}, Count={1}' -f 'report', 3

Write-Output ('Total={0}' -f (2 + 3))
```

Results include `Total=5` and `Name=report, Count=3`. The `Write-Output` version wraps the `-f` expression in parentheses so the parser does not mistake it for a cmdlet argument/parameter token.

To avoid operator precedence bugs, use **explicit parentheses** when the format operator involves multiple values and calculations:

```powershell
$name = 'report'
$count = 2 + 3
Write-Output ('{0}: {1}' -f $name, $count)
```

## 36. Booleans and Null: `$true`, `$false`, and `$null` Are Special Values

In PowerShell:

```powershell
$enabled = $true
$disabled = $false
$missing = $null

Write-Output $enabled
Write-Output 'true'
Write-Output ($null -eq $missing)
```

`$true` is a Boolean, whereas bareword/quoted `true` in argument mode is typically a string. `$null` is the null sentinel, not the string `'null'`.

In conditionals, use `if ($enabled) { ... }`; to pass Boolean data to a cmdlet, pass `$true`/`$false`. Avoid relying on the parameter binder converting arbitrary strings to Booleans under rules unclear to readers.

An expression at the start of a statement has its own syntax, and the bare word `true` without a dollar sign is not an equivalent PowerShell Boolean literal.

## 37. The Comma Operator and Object Enumeration

In expression mode, the comma builds an array:

```powershell
$pair = 10, 20
$pair.Count
$pair[1]

$singleArray = ,42
$singleArray.Count
```

`,42` uses the **unary comma** to construct a single-element array. This is useful when you must keep an object inside a one-element collection.

Unlike Bash command argument splitting, a PowerShell array having 2 elements does not mean every place it appears will pass exactly two arguments. Behavior depends on **cmdlet parameter binding**, **pipeline enumeration**, splatting, and native argument passing.

## 38. One Statement Can Contain Multiple Parsing Contexts

```powershell
$threshold = 10

$values = @(3, 12, 5, 20)
$values |
    Where-Object { $_ -gt $threshold } |
    ForEach-Object { "Value=$($_ * 2)" }
```

Layer-by-layer breakdown:

1. `$threshold = 10`: assignment in expression context.
2. `@(...)`: array expression.
3. `Where-Object`: command name after pipeline.
4. `{ $_ -gt $threshold }`: script block argument; comparison expression inside.
5. `ForEach-Object`: command name in the next stage.
6. `"Value=$($_ * 2)"`: expandable string containing a subexpression.

Data stays as PowerShell objects between stages; only when building the final string is presentation text formed. **Do not look for a single parsing rule that governs every token across the entire pipeline.**

## 39. Comparison with Bash: Do Not Translate Token by Token

| Goal | Bash | PowerShell |
|---|---|---|
| Add two numbers | `$((2 + 3))` | `2 + 3` |
| Pass result to command | `printf '%s\n' "$((2 + 3))"` | `Write-Output (2 + 3)` |
| Literal string with dollar sign | `'$HOME'` | `'$HOME'` |
| Environment variable | `$PATH` | `$env:PATH` |
| Escape outside quotes | Backslash commonly used | Backtick is the dedicated escape character |
| Command substitution | `$(command)` | `$(...)` subexpression, with object semantics |
| Command options | `-x`/`--long` interpreted by executable | Cmdlet named parameters handled by PowerShell binder |
| Array | `items=(a b)` | `$items = @('a','b')` |
| Invoke command from variable | `"$command" "$arg"` | `& $command $arg` |
| Pass array arguments | `"${items[@]}"` | `@items` splatting at invocation |
| Redirect output | `>`, `2>` | `>`, `2>` (different stream semantics) |
| Wildcard expansion | Shell performs filename expansion | Depends on parameter/cmdlet or native executable |
| Source library | `source file` or `. file` | `. ./file.ps1` (dot sourcing scope) |

Some symbols look alike yet differ in semantics (such as `$()` and `-Name`). Ask **which shell is parsing the code** before porting an example.

## 40. Security: Treat Data as Data, Never "Test Run" via eval

Dangerous mistake:

```powershell
# Do not do this with user-supplied data:
# $cmdText = "Get-Item $untrustedPath"
# Invoke-Expression $cmdText
```

`Invoke-Expression` parses and executes text as PowerShell code. If input contains `;`, `|`, `$()`, or other constructs, data can become statements. No ad-hoc quoting strategy guarantees safety when continually assembling command source from untrusted text.

Correct approach for authorized paths:

```powershell
# Illustration only; the file must be a path authorized by the application:
# Get-Item -LiteralPath $trustedFilePath -ErrorAction Stop
```

Correct approach when a command must be chosen dynamically—**allowlist plus separate argument values**:

```powershell
$allowed = @{
    today = 'Get-Date'
}
$key = 'today'

if (-not $allowed.ContainsKey($key)) {
    throw 'Lệnh không được cho phép.'
}

& ($allowed[$key]) -Format 'yyyy-MM-dd'
```

Do not pass an executable name/path from untrusted input directly to `&`. An allowlist is only one layer; you must also control executable permissions and arguments capable of selecting files, scripts, or subcommands.

## 41. Distinguishing Parse Errors, Binding Errors, and Runtime Errors

Three error layers behave differently:

| Layer | Illustrative Example | What to Look For |
|---|---|---|
| **Parser** | Missing double quote, parenthesis, or unclosed script block | `ParserError` before any valid statement runs |
| **Parameter binding** | Wrong parameter name, missing value, failed type conversion | `ParameterBindingException` or related binder error |
| **Runtime/command** | File not found, permission denied, nonzero native exit | Exception/error record/`$LASTEXITCODE` depending on command type |

```powershell
# Valid syntax, though the file may not exist depending on environment:
# Get-Item -LiteralPath './missing-file.txt' -ErrorAction Stop

# Valid syntax, but the parameter name does not belong to Write-Output:
# Write-Output -DefinitelyNotAParameter 1

# Invalid parse syntax, for identification only:
# Write-Output "unfinished
```

Do not conclude the parser mode is wrong just because a cmdlet throws `ParameterBindingException`: the parser may have parsed the statement validly, while **the cmdlet simply lacks that parameter**.

PowerShell cmdlets can emit **non-terminating errors**; when failing fast is needed, pass `-ErrorAction Stop` to supporting cmdlets. For native executables, `$LASTEXITCODE` reflects the exit code per invocation mechanism and version, and must not be equated with `$?` or a terminating exception in every context.

## 42. Observing the Parser Without Executing Commands

PowerShell exposes a .NET API to parse source code into an AST and tokens. This is an **observation method** that does not run the analyzed source command:

```powershell
$source = 'Write-Output 2+3'

$tokens = $null
$parseErrors = $null

$ast = [System.Management.Automation.Language.Parser]::ParseInput(
    $source,
    [ref]$tokens,
    [ref]$parseErrors
)

$tokens | Select-Object Kind, Text
Write-Output "Parser errors: $($parseErrors.Count)"
Write-Output "AST root: $($ast.GetType().Name)"
```

`Parser.ParseInput` only **parses text**; it does not execute `Write-Output 2+3`. You can replace `$source` with any permitted string to compare tokens/AST without running the code.

**Limitation:** a token list does not explain all runtime semantics. Type conversion, dynamic parameters, command discovery, culture, and native argv marshalling live at other layers. In practice, use the parser API to verify **syntax**, then use pure side-effect-free cmdlets to inspect runtime results.

## 43. Practice A — Predict Output Before Running

Run in PowerShell 5.1 or 7+:

```powershell
2 + 3
Write-Output 2+3
Write-Output (2 + 3)

7 * 4
Write-Output 7*4
Write-Output (7 * 4)
```

**Task:** write down the expected result type (number or string) before running each line.

| Expression | Prediction |
|---|---|
| `2 + 3` | Number 5 |
| `Write-Output 2+3` | String `2+3` |
| `Write-Output (2 + 3)` | Number 5 |
| `7 * 4` | Number 28 |
| `Write-Output 7*4` | String `7*4` |
| `Write-Output (7 * 4)` | Number 28 |

**Explanation:** during a command invocation, bareword arguments are typically treated as expandable strings; grouping with `(...)` creates an expression context to evaluate math before passing the result.

## 44. Practice B — Quoting and Variable Interpolation

```powershell
$name = 'Mai'

Write-Output 'Hi $name'
Write-Output "Hi $name"
Write-Output "Hi $($name.ToUpperInvariant())"
Write-Output "Literal: `$name"
```

**Expected:** the single-quoted string keeps `$name` literal; the double-quoted string substitutes `Mai`; the subexpression invokes the method producing `MAI`; the backtick before `$` inside double quotes displays `$name` literally.

**Extension:** replace `$name` with a string containing spaces or quotes. Why is holding data in variables and passing objects directly safer and easier to test than rebuilding code as strings?

## 45. Practice C — Arrays, Hashtables, and Parameter Splatting

```powershell
$numbers = @(4, 7, 10)
Write-Output ($numbers.Count)
Write-Output ($numbers[1] * 2)

$options = @{
    Format = 'yyyy-MM-dd'
}
Get-Date @options
```

**Expected:** three elements, `7 * 2` equals 14, date formatted per splatted parameter. Arrays have their own type and values; `@options` in command position turns hashtable entries into named arguments.

**Question:** if you write `Get-Date '$options'`, do you get the same result? No; that is just a literal string. If you write `Get-Date -Format 1+2`, `1+2` is seen as a string, not addition yielding 3.

## 46. Practice D — Invoking a Command from a Variable Without eval

```powershell
$commands = @{
    date = 'Get-Date'
}
$selected = 'date'
$format = 'yyyy'

if (-not $commands.ContainsKey($selected)) {
    throw 'Unknown command key.'
}

& ($commands[$selected]) -Format $format
```

**Expected:** prints the current year as a string. No `Invoke-Expression`: the code selects from pre-approved cmdlets and passes parameters separately.

**Extension:** intentionally change `$selected` to a key not in the map; the script throws per the allowlist instead of attempting to run the input value as a command name.

## 47. Practice E — Object Properties vs. Text

```powershell
$item = [pscustomobject]@{
    Name = 'inventory'
    Count = 12
}

Write-Output ($item.Count)
Write-Output "Count=$($item.Count)"
Write-Output ('Count={0}' -f $item.Count)
```

All three lines display the count information, yet their **output types** differ:

- `($item.Count)` passes an integer object (12).
- `"Count=$($item.Count)"` is an expandable string.
- `('Count={0}' -f $item.Count)` is the string formatting result in an expression.

In a pipeline, object type matters: a cmdlet computing a sum will not treat the string `Count=12` as the number 12 without explicit parsing.

## 48. Practice F — Inspecting AST and Tokens of Two Forms

```powershell
$examples = @(
    '2 + 3'
    'Write-Output 2+3'
    'Write-Output (2 + 3)'
)

foreach ($source in $examples) {
    $tokens = $null
    $errors = $null

    $ast = [System.Management.Automation.Language.Parser]::ParseInput(
        $source,
        [ref]$tokens,
        [ref]$errors
    )

    Write-Output "SOURCE: $source"
    Write-Output "AST: $($ast.GetType().Name); Errors: $($errors.Count)"
    $tokens | Select-Object Kind, Text
}
```

**Observation:** the strings are parsed but **not executed**. Compare token `Kind`/`Text` and AST structure to see how the parser distinguishes command/argument positions from expressions.

If a token "looks like a number" or "looks like an operator," do not rely solely on the token label to predict final cmdlet output types: you must still consider the AST, parameter binder, and runtime semantics.

## 49. Practice G — Diagnosing Native Argument Passing Issues

This is an **analytical** exercise requiring no unavailable executable. Suppose a native tool `trusted-tool` expects arguments:

```text
argv[0] = --title
argv[1] = alpha beta
argv[2] = --tag
argv[3] = x"y
argv[4] = (empty string)
```

A PowerShell structure representing this **intent** is:

```powershell
$nativeArgs = @(
    '--title'
    'alpha beta'
    '--tag'
    'x"y'
    ''
)

# Template only; DO NOT run an unverified executable:
# & $trustedExecutable @nativeArgs
```

**Tasks:**

1. Count the array elements and identify those containing spaces, quotes, or an empty string.
2. Explain why joining `$nativeArgs -join ' '` destroys the ability to distinguish argument boundaries.
3. Check the version with `$PSVersionTable.PSVersion`. On PowerShell 7.3+, check `$PSNativeCommandArgumentPassing`; do not assume this preference exists in Windows PowerShell 5.1.
4. If `trusted-tool` were replaced by `cmd.exe /c ...`, what additional parser is involved? How must input be protected then?

**Guided answer:** there are 5 elements; joining into one text line loses argv shape; marshalling must be tested per OS/version; `cmd.exe` or an embedded shell inside a native executable can re-parse text, so avoid passing command source derived from untrusted data.

## 50. Troubleshooting Table for PowerShell Parser and Arguments

| Symptom | Common Cause | Resolution |
|---|---|---|
| `Write-Output 2+3` does not return 5 | Bareword in argument mode | `Write-Output (2 + 3)` |
| `Write-Output 5 -gt 3` errors | `-gt` placed in argument/parameter context | `Write-Output (5 -gt 3)` |
| `'$name'` does not expand variable | Single-quoted literal string | Double quotes or pass variable directly |
| `"$item.Name"` fails to print property | Member access is not evaluated directly in interpolation | `"$($item.Name)"` |
| `-Format` misinterpreted | Incorrect name/value/positional binding | Use explicit named parameters |
| Space-containing argument gets split | Missing quotes or unexpected native marshalling | Quote/pass array args, test argv |
| `'Get-Date'` only prints text | Quoted string is an expression, not an invocation | `& 'Get-Date'` |
| `& $commandLine` fails to run | String containing both command and args treated as command name | Separate command and arguments |
| `@options` not recognized | Splatting only applies in valid command invocation positions | Ensure variable is a hashtable/array |
| `@{...}` behaves differently from `@options` | Hashtable literal vs. splatting | Understand parsing context |
| `Write-Output $obj.Property` behaves unexpectedly | Member access/argument parsing differs by context | `Write-Output ($obj.Property)` |
| Array output split into multiple items | Success stream enumeration | `-NoEnumerate` or API accepting array object |
| `Get-Content 'name[1].txt'` picks wrong file | `-Path` parameter uses wildcard semantics | `-LiteralPath` |
| Native call with quotes or empty arg fails | Legacy native argument passing | Test 5.1/7.3+, check argv mode |
| `$PSNativeCommandArgumentPassing` missing | PowerShell version too old | Version-guard; do not depend on the preference |
| `--%` fails on Unix | Stop-parsing token is Windows-scoped | Do not use by default in portable scripts |
| `--` fails to block nested command parser | Native executable still parses options/source | Use API/data per command contract |
| Passing `;` to child shell runs extra commands | Child shell parses argument as source text | Never pass untrusted input in command-text arguments |
| `Invoke-Expression` runs unintended code | String re-parsed as code | Use `&` + separate args/data and allowlist |
| Syntax valid but cmdlet fails on parameter | Parameter binder, not necessarily parser | Check parameter names, types, and parameter sets |
| Code works on 7.4 but fails on 5.1 | Different syntax/host/native semantics | Test on exact version and provide fallback |
| Format operator `-f` misinterpreted | Operator placed in argument position | Wrap in `(...)` or compute beforehand |
| Pipe alters data shape | Object enumeration/formatting | Check object type and stream |
| Quotes inside filenames break | Wrong quoting/path literal layer | Pass variable and use `-LiteralPath` where supported |

**Diagnostic workflow:** identify version/OS → check whether position expects command or expression → distinguish tokens and argument boundaries → check binder/type → if native, inspect argv received by executable → only then check runtime errors. Never choose `Invoke-Expression` as a syntax "fix."

## 51. Checklist When Writing PowerShell with Many Arguments

1. **Identify parser context** at every position: expression vs. command/argument.
2. **Use `(...)` for calculations/properties**, instead of expecting barewords to evaluate.
3. **Quote text data containing special characters** and use variables for dynamic values.
4. **Distinguish single and double quotes**: literal vs. expansion.
5. **Use `$(...)` for properties/expressions inside expandable strings**.
6. **Do not use backslash as a general escape** in PowerShell; mind backticks and line-continuation pitfalls.
7. **Distinguish `-gt` operators from `-Format` cmdlet parameters**.
8. **Do not confuse `@(...)`, `@{...}`, and `@options` splatting**.
9. **Use `&` to call a command path/name from a variable**, rather than evaluating a command-text string.
10. **Never use `Invoke-Expression` to concatenate user input into a command**.
11. **Splat named arguments when passing many options**; allowlist permitted keys.
12. **Use `-LiteralPath` for literal filenames**; do not rely on quoting to disable wildcard parameters.
13. **Preserve objects and types in the pipeline** until serialization/presentation.
14. **Understand array enumeration**; use `-NoEnumerate` when an array object must stay intact.
15. **Capture native exit codes promptly** and distinguish parse/binder/runtime errors.
16. **Test the exact PowerShell version**: WinPS 5.1 vs. PowerShell 7.3+ for native argv.
17. **Do not treat `--%` as portable escaping**; use only when Windows/native constraints are understood.
18. **Do not join an argv array into one string** when argument boundaries matter.
19. **Avoid nested shells where possible**; every `-c`, `/c`, or `-Command` introduces a new grammar.
20. **Never run side-effecting commands to diagnose parsing**; use `ParseInput` or pure cmdlets.
21. **Test empty args, quotes, Unicode, and whitespace** on the real OS before deploying native calls.
22. **Use trusted executable paths** and prevent input from choosing arbitrary commands.
23. **Write examples with expected outputs** to verify string vs. number/object distinctions.
24. **Never equate successful parsing with successful command execution**.

## 52. Review Questions

1. Why does `2 + 3` differ from `Write-Output 2+3`?
2. Where does expression mode typically appear?
3. When does PowerShell switch to argument mode?
4. Can PowerShell switch back to an expression context within the same command?
5. Does `Write-Output (2 + 3)` pass a number or the literal text `2 + 3`?
6. Why does `'Get-Date'` not execute the command?
7. What is the role of the call operator `&`?
8. Why is `& 'Get-Date -Format yyyy'` not equivalent to `Get-Date -Format yyyy`?
9. When do `$name` and `'name'` yield different results?
10. How do single quotes and double quotes differ in interpolation?
11. Which character is PowerShell's standard escape character?
12. Why is a trailing backtick at the end of a line fragile?
13. How do you interpolate `$obj.Name` inside a double-quoted string?
14. What is `$(...)`? Does it always produce text?
15. Are `-eq` and `-Format` the same because both start with `-`?
16. What can `;` do outside a string?
17. How are `--` and `--%` similar and how do they differ?
18. What is the difference between `@(...)` and `@{...}`?
19. What does splatting `@params` do?
20. What does a comma create in expression mode?
21. Is an array object always preserved intact when emitted through a pipeline?
22. Do curly braces `{...}` automatically execute everywhere?
23. How do dot-sourcing and the call operator differ in scope?
24. Why is `-LiteralPath` helpful for filenames containing `[` and `]`?
25. Does the PowerShell shell always perform wildcard expansion itself?
26. After the parser, what does the cmdlet parameter binder do?
27. What layer is native argument passing?
28. Which PowerShell 7.3+ preference lets you view/select the native argument passing mode?
29. What is tricky about empty-string args on legacy Windows PowerShell?
30. Why should PowerShell array args not be joined into a single string?
31. If passing text to `cmd.exe /c`, what other parser participates?
32. What risk does `Invoke-Expression` carry when given untrusted data?
33. How can you parse PowerShell source without executing it?
34. When encountering `ParameterBindingException`, is it definitely a parse error?
35. Give a safe pattern for invoking an allowlisted command with named arguments.
36. Which parsing contexts appear in a pipeline containing `Where-Object { $_ -gt 4 }`?

**Hints:** (1) addition vs. bareword argument; (2) RHS of assignment/conditionals/parentheses; (3) upon encountering an invocation; (4) yes, parentheses and subexpressions; (5) number; (6) literal string; (7) invokes command name/path/script block; (8) `&` does not re-parse a string as command source; (9) variable vs. literal/bareword; (10) single does not interpolate, double does; (11) backtick; (12) trailing space/comment after escape; (13) `"$($obj.Name)"`; (14) subexpression, can return objects; (15) no, operator vs. parameter; (16) statement separator; (17) both relate to arguments, but `--%` is Windows/native-specific; (18) array vs. hashtable; (19) expands arguments; (20) array; (21) no; (22) no; (23) child scope vs. current scope; (24) avoids wildcard parsing; (25) no; (26) binds names/positions/types; (27) marshals args to executable; (28) `$PSNativeCommandArgumentPassing`; (29) may be dropped/interpreted differently; (30) destroys boundaries; (31) `cmd.exe`'s parser; (32) code injection; (33) `Parser.ParseInput`; (34) no; (35) `& ($allowlist[$key]) -Name $value` after validation; (36) command invocation and script block expression.

## 53. Four Principles for Verifiable Automation Code

1. **Expressions evaluate where syntax permits**, not by the author's subjective intent. Group math and member access with `(...)` or precompute them.
2. **PowerShell command arguments go through parameter binding**, whereas native arguments go through the argv passing mechanism to another process; they are two distinct layers.
3. **Command names, args, and source code must stay separate**. Use `&` with trusted commands and separate argument values; never turn data into code via `Invoke-Expression`.
4. **Version and OS are part of the contract** when invoking native executables, especially with quotes, empty strings, command-text executables, and options.

Minimum tests for CLI automation should include: strings with spaces, quotes, `$` signs, Unicode, empty arguments, file paths containing `[`/`]`, and native exit codes. Results must preserve object/argv boundaries per contract rather than merely "looking right" in the terminal.

## 54. Conclusion

PowerShell cannot be understood accurately by treating everything after a command name as plain text or by treating an entire line as a single expression. **Expression mode** enables numbers, operations, member access, and data structures to evaluate. **Argument mode** serves command invocations with barewords, variables, quoted strings, parameters, and parser-recognized boundaries. Parentheses, subexpressions, script blocks, and pipelines can establish distinct contexts even within one statement.

When designing scripts for the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, ask clearly: *What is PowerShell parsing? What types does the binder receive? What arguments does the native executable actually see?* Those three questions prevent quoting bugs, confusing operators with parameters, lost argument boundaries, and injection. **Separating data from execution syntax, testing on the exact version, and keeping output strongly typed** form the foundation for safe, readable, and verifiable PowerShell automation.
