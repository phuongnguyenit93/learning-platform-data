# Argument Arrays, Splatting, and the Call Operator

## 1. Why Passing Arguments in PowerShell Is Not Just String Concatenation

Suppose a tool takes the path `C:\Work Files\report 2026.txt`. If you write a script by concatenating command names, filenames, and options into **a single string**, you frequently run into bugs with spaces, quotes, hyphens, or accidentally executing part of the data as code. PowerShell offers three dedicated tools with distinct purposes:

- **Argument arrays:** store *multiple values* in a structured form instead of packing words into a single string.
- **Splatting:** uses `@varName` to supply a collection of arguments or parameters to a command invocation.
- **Call operator `&`:** invokes a command name or script block stored in an expression or variable, **without re-parsing an entire string as a new script**.

Pure PowerShell example requiring no external tools:

```powershell
$items = @('one', 'two words', 'three')

function Show-Arguments {
    param([string[]]$Values)
    foreach ($value in $Values) {
        "VALUE=[$value]"
    }
}

$command = 'Show-Arguments'
& $command -Values $items
```

Illustrative output:

```text
VALUE=[one]
VALUE=[two words]
VALUE=[three]
```

`'two words'` is **one array element**, even though it contains a space. Here `-Values` is a **declared parameter** of the function, and `&` uses the function name stored in `$command` to invoke it. Do not assume every native Windows program receives arrays identically to a PowerShell function: the **PowerShell → native executable** boundary adds an argument-encoding step that also varies by PowerShell version.

This lesson belongs to the **PowerShell** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. It connects directly to shells, paths, quoting, environment variables, stdin/stdout/stderr, pipelines, and exit status; the goal is writing safe, testable Windows automation and properly distinguishing PowerShell, Bash, and CMD.

**After this lesson, you will be able to:**

1. Distinguish a single string, an `object[]` array, and a typed array like `string[]` when used as arguments.
2. Construct arrays properly with `@(...)`, understanding `,`, the unary comma, and why PowerShell does not split strings on whitespace automatically.
3. Distinguish PowerShell's *argument mode* from *expression mode*, named/positional parameters, and the automatic `$args` variable.
4. Use **array splatting** `@array` and **hashtable splatting** `@hashtable` appropriately, avoiding duplicate parameter binding.
5. Invoke cmdlets, functions, scripts, and native executables safely with `&`, understanding differences from dot-sourcing `.` and `Invoke-Expression`.
6. Explain native argument limitations in Windows PowerShell 5.1 and the improved behavior in PowerShell 7.3+.
7. Choose between `Start-Process` and direct invocation, check stdout/stderr/exit codes, prevent command injection, and test cases with spaces, quotes, and empty strings.

## 2. The Big Picture: Commands, Parameters, and Arguments

A PowerShell invocation can be broken down into layers:

```mermaid
flowchart TD
    A["Command name or command expression"] --> B["PowerShell command discovery"]
    B --> C{"Command type?"}
    C -->|"Cmdlet / function / script"| D["Parameter binder: named, positional, type conversion"]
    C -->|"Native executable"| E["Native argument passing / Windows process launch"]
    F["Array / hashtable + splatting"] --> D
    F --> E
    G["Call operator &"] --> A
    D --> H["Executes inside PowerShell runtime"]
    E --> I["External process receives arguments per its runtime"]
```

| Concept | Example | Meaning |
|---|---|---|
| **Command name** | `Get-ChildItem` | Cmdlet resolved by PowerShell command discovery |
| **Parameter name** | `-LiteralPath` | Name matched by the binder against cmdlet/function declarations |
| **Parameter argument** | `'C:\Work Files'` | Value bound to a parameter |
| **Positional argument** | `'hello'` | Value bound by position (if declared by the command) |
| **Argument array** | `@('a','b')` | An array object usable as a single value or splatted |
| **Splat** | `@options` | Expands a collection of values into items for the invocation |
| **Call operator** | `& $cmd @options` | Invokes a dynamically resolved command and passes arguments |

Key point: **an array is data**; `@arr` in the argument position of a call is **splatting** syntax. The two forms are not interchangeable in every situation.

### 2.1. PowerShell Is Neither CMD Nor Bash

In CMD, `%NAME%` expands variables and `&` chains commands sequentially. In Bash, `"$@"` passes positional arguments intact and `&` backgrounds a job. In PowerShell:

- `$name` references a variable.
- `@argsArray` in a call position performs **splatting**.
- `& $command` is the **call operator**, not a leading background marker.
- `&` can serve as a background operator at the end of a pipeline in **PowerShell 6+** in supporting contexts; do not confuse it with the prefix call operator.
- `|` between cmdlets typically passes **objects**, not Unix-style byte streams in all situations.

A line that looks similar across the three shells can carry three completely different meanings. For automation, always confirm the shell and version before using special operators.

## 3. Two Parsing Modes: Expression Mode and Argument Mode

PowerShell uses **expression mode** when parsing expressions and **argument mode** when parsing command arguments. That is why visually similar statements parse differently depending on position.

Example:

```powershell
$sum = 2 + 3
Write-Output (2 + 3)
Write-Output 2 + 3
```

The first two lines evaluate `2 + 3` as math (5). The last line in argument mode passes **separate arguments/tokens** (to `Write-Output`) rather than computing a sum; do not write it intending addition. When passing a computed result as an argument, use **grouping parentheses**:

```powershell
Write-Output (2 + 3)
```

### 3.1. A String Containing Spaces Does Not Auto-Split into Multiple Parameters

```powershell
$path = 'C:\Work Files\my report.txt'

# One string value; no need to embed quotes inside the variable.
Write-Output $path
```

When a string variable is passed as **an argument**, PowerShell does not split it on spaces like unquoted word splitting in Bash. Avoid doing:

```powershell
# Wrong goal if you want the data to be a path rather than a string containing quotes:
$path = '"C:\Work Files\my report.txt"'
```

The two `"` characters here become **literal characters inside the string**. Place quotes **in source code around string literals** or pass variables directly; do not stuff quotes into data unless the target API explicitly demands them.

### 3.2. Never Concatenate a Whole Command Line into One String

```powershell
$path = 'C:\Work Files\my report.txt'
$commandLine = "Get-Item -LiteralPath $path"

# Wrong: & treats the whole string as a single command name rather than re-parsing as script.
# & $commandLine
```

Better:

```powershell
$command = 'Get-Item'
& $command -LiteralPath $path
```

Only when `$command` itself is a script block does the call operator run statements **already parsed as code** inside that block. Understanding this distinction keeps you from reaching for `Invoke-Expression` as a "fix" for paths with spaces.

## 4. Creating Argument Arrays in PowerShell

Arrays preserve boundaries between values, especially when values contain spaces, commas, special characters, or are generated at runtime.

```powershell
$names = @('alpha', 'two words', 'gamma')

"Type: $($names.GetType().FullName)"
"Count: $($names.Count)"
"First: $($names[0])"
"Second: $($names[1])"
```

`@(...)` is an **array subexpression**: output objects inside are collected into an array. With comma-separated string literals, this usually creates a `System.Object[]` or engine-inferred array type; do not assume elements have an exact subtype when data comes from cmdlets.

### 4.1. Commas Build Lists, Not Separators Inside One String

```powershell
$a = 'red', 'green', 'blue'
$b = 'red,green,blue'

"a.Count=$($a.Count)"
"b.Count=$($b.Count)"
```

`$a` has three elements; `$b` is a single string. A program expecting three positional arguments **cannot** be invoked properly by building `'red green blue'` and hoping PowerShell splits it cleanly.

### 4.2. Mind the Unary Comma Operator

```powershell
$one = , 'alpha'
$many = @('alpha', 'beta')

"one.Count=$($one.Count)"
"many.Count=$($many.Count)"
```

A leading `,` before an expression creates **a single-element array containing that expression**. This is handy for preventing pipeline/parameter binding from unrolling a collection, yet can accidentally produce **nested arrays**:

```powershell
$nested = , @('a', 'b')
"Outer count: $($nested.Count)"
"Inner count: $($nested[0].Count)"
```

Here the outer count is 1 and the inner count is 2. Declaring an array **holding one element that is itself an array** differs from an array of two strings. When designing splatting, know whether the target command expects *two arguments* or *one array object*.

### 4.3. Updating Arrays and Performance

```powershell
$argsList = @('-LiteralPath', 'C:\Work Files\doc.txt')
$argsList += '-ErrorAction'
$argsList += 'Stop'
```

`+=` on a PowerShell array allocates a new array and copies all elements; convenient for a handful of arguments, but inefficient inside loops of tens of thousands of items. For large sets, consider `System.Collections.Generic.List[object]`:

```powershell
$argsList = [System.Collections.Generic.List[object]]::new()
$argsList.Add('-LiteralPath')
$argsList.Add('C:\Work Files\doc.txt')
$argsList.Add('-ErrorAction')
$argsList.Add('Stop')

# A variable holding a List can be splatted where IEnumerable is supported,
# though an explicit array is often easier to test.
$argumentArray = $argsList.ToArray()
```

This example demonstrates building the data structure and **does not** require `doc.txt` to exist. Use version-appropriate APIs: `::new()` works in modern PowerShell versions such as 5.0+, while older hosts may require `New-Object`.

### 4.4. Empty Arrays, `$null`, and Empty Strings Differ

```powershell
$none = @()
$oneNull = @($null)
$oneEmpty = @('')

"none: $($none.Count)"
"oneNull: $($oneNull.Count)"
"oneEmpty: $($oneEmpty.Count)"
```

At the data-structure level, these hold 0, 1, and 1 elements. Yet **when passed as arguments to a native executable**, `$null` and `''` may be handled differently depending on PowerShell version and argument-passing mode. If a native app needs **a meaningful empty argument**, test on the target runtime rather than inferring from `.Count` in PowerShell.

## 5. Functions and Scripts: Declared Parameters vs. Automatic `$args`

PowerShell encourages `param(...)` declarations for named parameters, positional parameters, types, validation, and clear documentation:

```powershell
function Publish-Message {
    param(
        [Parameter(Mandatory)]
        [string]$Text,

        [ValidateSet('Info', 'Warning', 'Error')]
        [string]$Level = 'Info'
    )

    "[$Level] $Text"
}

Publish-Message -Text 'Hello'
Publish-Message -Text 'Needs attention' -Level Warning
```

The parameter binder maps `-Text` and `-Level` to their variables, performing validation and type conversion. Valid option names and positions come from **the function/cmdlet declaration**, not from an array imposing a generic rule.

### 5.1. `$args` Is an Automatic Variable, Not an "Array of All Parameters"

In simple functions lacking full parameter declarations, the automatic variable `$args` typically holds arguments **not bound** to declared parameters:

```powershell
function Show-Remainder {
    param([string]$First)

    "First=[$First]"
    "OtherCount=$($args.Count)"
    foreach ($item in $args) {
        "Other=[$item]"
    }
}

Show-Remainder 'A' 'B' 'two words'
```

Typical output has `First=[A]` and the remaining two items `B` and `two words`. However, in an **advanced function** with `[CmdletBinding()]`, unrecognized parameters cause a binding error instead of "falling into" `$args`; avoid `$args` when building clean public APIs.

**Never name your own variable `$args` to hold an argument array for another command:** it is a reserved automatic name with special scope/context rules. Use `$commandArgs`, `$nativeArgs`, or `$fileArgs` instead.

### 5.2. `ValueFromRemainingArguments` and Positional Binding

A function can declare remaining arguments as an explicit parameter:

```powershell
function Show-Names {
    param(
        [Parameter(Position = 0)]
        [string]$Category,

        [Parameter(ValueFromRemainingArguments)]
        [string[]]$Names
    )

    "Category=$Category"
    foreach ($name in $Names) {
        "Name=[$name]"
    }
}

Show-Names 'team' 'Lan Anh' 'Minh'
```

This is a **PowerShell function** example, not a contract for native executables. Exact binding behavior can vary across PowerShell versions; for critical APIs, prefer named parameters or explicit arrays.

### 5.3. Positional Arguments Are Ordered, While Switch Parameters Have Their Own Type

```powershell
function Invoke-DemoTask {
    param(
        [string]$Name,
        [switch]$DryRun
    )

    if ($DryRun) {
        "DRY RUN: $Name"
    } else {
        "EXECUTE DEMO: $Name"
    }
}

Invoke-DemoTask -Name 'task-01' -DryRun
Invoke-DemoTask -Name 'task-02' -DryRun:$false
```

`-DryRun` is a **switch parameter**, not the string `'true'`. When using hashtable splatting, assign Boolean `$true`/`$false` to the key; never pass `'false'` as a string hoping the binder treats it as Boolean false.

## 6. Array Splatting: `@array` Expands Arguments in Order

When an array appears in a command's argument position using `@variableName`, PowerShell **splats** the elements in order:

```powershell
function Show-Triplet {
    param(
        [string]$First,
        [string]$Second,
        [string]$Third
    )
    "1=[$First] 2=[$Second] 3=[$Third]"
}

$triplet = @('alpha', 'two words', 'gamma')
Show-Triplet @triplet
```

Output: `1=[alpha] 2=[two words] 3=[gamma]`. `@triplet` differs from `$triplet`: in some cmdlets, passing `$triplet` to a single array-typed first parameter works fine, yet it does not bind three strings into three separate parameters the way splatting does.

### 6.1. Array Splatting Fits Positional Arguments Best

```powershell
$arguments = @('Get-Date')

Get-Command @arguments
```

The first element is bound to positional parameter `-Name`. **Do not pack strings** like `'-ErrorAction'` and `'Stop'` into an array assuming they will behave as named parameters across all versions and contexts. When passing named parameters, **hashtable splatting** provides the proper contract (next section).

### 6.2. Combining Splatting with Explicit Arguments

```powershell
function Show-Items {
    param(
        [string]$Category,
        [string]$First,
        [string]$Second
    )

    "$Category : [$First] [$Second]"
}

$values = @('a b', 'c')
Show-Items -Category 'example' @values
```

Here `Category` is passed by name, while the two elements of `@values` bind to the remaining positional parameters. For commands with multiple parameter sets or optional positional parameters, **avoid relying on complex implicit ordering**; prefer named parameters for clarity.

### 6.3. Splatting Does Not "Flatten Every Nested Array"

If an array element is itself an array, the binder may receive **an array object** or unroll/convert it per the target parameter's rules. Do not assume `@outer` recursively flattens nested levels.

When a `[string[]]` parameter expects a list, passing it directly by name is clearer:

```powershell
$names = @('Lan Anh', 'Minh')
Show-Arguments -Values $names
```

`Show-Arguments` was defined in Section 1; this snippet assumes the same practice session. Separating "one array-typed parameter" from "multiple positional parameters" is a core rule.

## 7. Hashtable Splatting: `@hashtable` for Named Parameters

When supplying **named parameters**, use a hashtable whose keys are **parameter names without the leading hyphen**:

```powershell
$options = @{
    Name        = 'Get-Date'
    ErrorAction = 'Stop'
}

Get-Command @options
```

Equivalent in intent to `Get-Command -Name 'Get-Date' -ErrorAction Stop`. PowerShell's binder validates parameter names, types, positional/name conflicts, and parameter sets against **the target command**. An invalid key causes a binding error—it is not silently added to the environment or passed as an unrecognized option.

### 7.1. Parameter Names Without `-`

```powershell
# Correct: keys are parameter names.
$p = @{ Name = 'Get-Process' }
Get-Command @p

# Do not build keys with CLI '-' prefixes:
# $p = @{ '-Name' = 'Get-Process' }
```

Keep them distinct: `-Name` is a syntactic token in direct calls, whereas `Name` is the key in hashtable splatting.

### 7.2. Switch Parameters Take Explicit Booleans

```powershell
function Invoke-SafeDemo {
    param(
        [string]$Label,
        [switch]$VerboseOutput
    )
    if ($VerboseOutput) {
        "Verbose demo: $Label"
    } else {
        "Demo: $Label"
    }
}

$params = @{
    Label         = 'sample'
    VerboseOutput = $true
}
Invoke-SafeDemo @params

$params.VerboseOutput = $false
Invoke-SafeDemo @params
```

Here `$false` disables the switch, unlike the string `'false'`. A hashtable is **inspectable and mutable data prior to invocation**, making optional flags clean without duplicating `if` branches over full command calls.

### 7.3. Adding Parameters Conditionally

```powershell
$params = @{
    Name = 'Get-Date'
}

$stopOnError = $true
if ($stopOnError) {
    $params.ErrorAction = 'Stop'
}

Get-Command @params
```

Every key added must be **valid for the target command**. If a dictionary comes from JSON or untrusted input, never splat it raw into sensitive administrative commands: keys like `Force`, `Recurse`, or `WhatIf` can alter the operation's behavior if supported by the command.

### 7.4. Hashtables Do Not Preserve Positional Argument Order

A hashtable does not guarantee entries apply **in insertion order** for positional parameters. When splatting a hashtable, the binder matches **parameter keys**, not key–value insertion order:

```powershell
$params = @{
    Text  = 'an important message'
    Level = 'Warning'
}

Publish-Message @params
```

`Publish-Message` from Section 5 must be defined in the session. You do not need `[ordered]@{ ... }` to preserve order when splatting named parameters; ordered dictionaries serve other purposes.

### 7.5. Combining Splatting with Inline Arguments

```powershell
$params = @{
    Name = 'Get-Date'
}

Get-Command @params -ErrorAction Stop
```

Combining them is valid when parameters are distinct. If **the same parameter** appears in both the splat and inline, conflict resolution can vary across versions and contexts; PowerShell 7.1+ changed precedence between inline arguments and splatted parameters. **Never write scripts relying on implicit duplicate overrides** across versions: remove the old key or update the hashtable **before** the call so each parameter is supplied once.

### 7.6. Type Checks and Binding Errors Before Execution

```powershell
function Test-BatchInput {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [ValidateNotNullOrEmpty()]
        [string]$Name,

        [ValidateRange(1, 100)]
        [int]$Count = 1
    )

    "Name=$Name, Count=$Count"
}

$params = @{ Name = 'demo'; Count = 3 }
Test-BatchInput @params
```

This function only prints values without modifying the system. Passing `@params` with `Count = 200` causes the binder/validation to reject it before the body executes. Still, type validation **does not** protect sensitive operations on its own; check permissions, paths, postconditions, and data provenance as well.

## 8. The Call Operator `&`: Dynamic Commands Without String Eval

In PowerShell, the call operator `&` invokes a command identified by **an expression**, such as a string command name, script/executable path, or script block:

```powershell
$cmd = 'Get-Date'
& $cmd

$another = 'Get-Command'
& $another -Name 'Get-Date'
```

**Important limit:** `&` **does not** re-parse a string containing both command and arguments as PowerShell code. Always build the command and argument list as **two separate pieces**.

### 8.1. Scripts with Spaces in the Path

Suppose `C:\Work Files\tool.ps1` actually exists:

```powershell
$scriptPath = 'C:\Work Files\tool.ps1'
$scriptArgs = @('-Mode', 'Preview')

& $scriptPath @scriptArgs
```

Do not write `$scriptPath = '"C:\Work Files\tool.ps1"'`; quotes around the path belong to **string literal syntax**, not the file path content. The sample script only applies when the path exists and the caller is permitted to run scripts under system policy.

### 8.2. `&` with a Script Block

```powershell
$task = {
    param([string]$Subject, [int]$Times)

    for ($i = 1; $i -le $Times; $i++) {
        "Hello $Subject ($i)"
    }
}

& $task -Subject 'Lan Anh' -Times 2
```

A script block is **a code object already parsed by PowerShell**, not a string assembled from arbitrary input. It can declare `param` and have arguments bound by the binder. Use script blocks for author/application-provided logic; never construct script blocks from untrusted strings.

### 8.3. Calling Functions Dynamically with Splatting

```powershell
function Get-DemoRecord {
    param(
        [string]$Id,
        [switch]$Summary
    )

    if ($Summary) {
        "Record: $Id"
    } else {
        [pscustomobject]@{ Id = $Id; State = 'Ready' }
    }
}

$commandName = 'Get-DemoRecord'
$options = @{
    Id      = 'R-001'
    Summary = $true
}
& $commandName @options
```

This is a classic combination: **dynamically chosen command name**, **structured named parameters**. If the command name is user-supplied, enforce an allowlist or resolve a trusted command object—never let users pick arbitrary administrative executables.

## 9. `&` Differs from Dot-Sourcing `.`, Pipelines, and `Invoke-Expression`

### 9.1. Running a Script with `&` Creates Its Own Script Scope

When running a PowerShell script file with `&`, the script generally runs in its own **script scope**; regular PowerShell variables created inside do not leak into the caller as they do with dot-sourcing:

```powershell
$block = {
    $localDemo = 'inside block'
    "Inside=[$localDemo]"
}

& $block
"Outside=[$localDemo]"
```

With a script block invoked via `&`, `$localDemo` is created in the call's child scope, so outside the block it is typically empty (assuming the caller had no same-named variable). **Do not equate PowerShell scope with OS processes**: `& $block` does not launch a new Windows process.

### 9.2. Dot-Sourcing Intentionally Executes in the Current Scope

```powershell
$localDemo = 'outside'
$block = { $localDemo = 'changed from block' }

. $block
"After dot-source: $localDemo"
```

A dot `.` followed by a **space** and an expression/script path performs dot-sourcing: the code runs **inside the caller's scope**, allowing it to modify or define variables and functions there. This is meant for intentionally loading libraries and configuration into the session, **not** as a safe way to try unfamiliar code.

A dot-sourced script can also alter aliases, functions, or the process environment. Only dot-source **verified** content.

### 9.3. `Invoke-Expression` Is a Different, Risky Operation

```powershell
$inputPath = 'C:\Work Files\report.txt'

# Not recommended: building code from strings and re-evaluating it.
# Invoke-Expression "Get-Item $inputPath"

# Use data APIs instead of concatenating command code.
Get-Item -LiteralPath $inputPath
```

`Invoke-Expression` parses and executes a **string as PowerShell code**. If the string includes untrusted data, `;`, `|`, `$()`, or other script syntax can turn it into **command injection**. `&` does not do this to a string like `'Get-Item -Path ...'`, which is one reason `&` with separate arguments is generally far safer.

### 9.4. `&` Does Not Send Output Straight to the Terminal Only

```powershell
$command = 'Get-Date'
$result = & $command

$result.GetType().FullName
```

Command output still flows through the **PowerShell success stream**, where it can be assigned, piped, or redirected. `&` only governs how the command is invoked; it **does not** prevent pipeline output, guarantee cmdlet success, or change warning/error emission.

## 10. Arguments to Native Executables: The Most Important Boundary

With PowerShell cmdlets/functions, the binder receives **PowerShell objects** and converts types per parameter declarations. With **native executables** such as `git.exe`, `python.exe`, `robocopy.exe`, or `curl.exe`, PowerShell must launch an OS process and pass **arguments decoded by the target program**.

```mermaid
flowchart LR
    A["PowerShell array: item[0], item[1], ..."] --> B["Native argument marshalling<br/>by version/mode"]
    B --> C["Windows process creation<br/>command line"]
    C --> D["Native runtime/program<br/>decodes argv"]
    D --> E["Option semantics"]
```

On Windows, the underlying `CreateProcessW` API takes a **command-line string**; there is no universal kernel interface passing `argv[]` directly the way POSIX `execve` does. Most C/C++/.NET runtimes apply standard rules to split the command line into arguments, while some programs—notably CMD/batch files and custom-parsing tools—follow **their own rules**.

Thus, keep three layers distinct:

1. **The PowerShell argument array** — elements constructed by your script.
2. **How PowerShell encodes them when launching the native process** — depends on version/mode.
3. **How the target program parses options** — depends on executable/runtime.

### 10.1. Native Invocations Should Separate Command Path and Argument Array

Suppose `$exe` holds the path to a trusted executable:

```powershell
$nativeArgs = @(
    '--input',
    'C:\Work Files\input data.txt',
    '--format',
    'json'
)

& $exe @nativeArgs
```

`$exe` here is a **placeholder the caller must initialize**, not a predetermined program. In real code, check that the command/executable exists and that its options match before invoking. Paths containing spaces stay **one array element** on the PowerShell side; still verify how the native program receives arguments on your target version.

### 10.2. Empty Strings and Embedded Quotes Can Change Across Versions

```powershell
$nativeArgs = @(
    '--label',
    '',
    '--note',
    'She said "hello"'
)
```

On the PowerShell side, this is four values, including **one empty string** and **one string containing double quotes**. However, Windows PowerShell 5.1 uses legacy native argument passing that can **drop empty arguments or alter embedded quotes** in some cases; PowerShell 7.3+ introduced a newer mechanism designed to preserve them better. Never treat `$nativeArgs.Count` as proof that the native executable receives **exactly 4 arguments** on every version.

| Case | Windows PowerShell 5.1 | PowerShell 7.3+ |
|---|---|---|
| Simple string | Generally passed as expected | Generally passed as expected |
| Argument with spaces | Usually quoted; still test per executable | New rules preserve boundaries better |
| Empty string argument | Can be dropped under legacy passing | `Standard`/`Windows` preserve much better |
| Embedded quotes | Can be lost/altered by legacy command-line quoting | Improved under new modes |
| Running `.bat/.cmd` or `cmd.exe` | CMD parser applies its own rules | `Windows` mode falls back to legacy for specific executables |

**Do not assume PowerShell 7.3+ makes every Windows program interpret arguments identically.** It improves the marshalling layer, while the target program may still use a custom parser.

### 10.3. The `$PSNativeCommandArgumentPassing` Option

In PowerShell 7.3+, the preference variable `$PSNativeCommandArgumentPassing` controls the native argument passing mode. Key modes:

- `Standard`: uses the new passing mechanism, preserving empty strings and embedded quotes.
- `Windows`: common default on Windows; uses the new mechanism with fallback to legacy for certain executables/scripts such as CMD and Windows script hosts.
- `Legacy`: historical compatibility behavior.

```powershell
$PSVersionTable.PSVersion

# PowerShell 7.3+:
$PSNativeCommandArgumentPassing
```

In Windows PowerShell 5.1, no equivalent preference mechanism exists. If a script adjusts the preference for a legacy tool, **keep the change tightly scoped** and restore the previous setting; never edit global profiles as a blanket "fix" for quoting bugs.

PowerShell 7.3+ example scoped to a block:

```powershell
$originalMode = $PSNativeCommandArgumentPassing
try {
    $PSNativeCommandArgumentPassing = 'Standard'
    # Invoke verified native executable here.
}
finally {
    $PSNativeCommandArgumentPassing = $originalMode
}
```

Do not set `Standard` in a script assuming `.bat`/CMD tools still behave the same as under `Windows` mode fallback. Log both version and mode in diagnostics when troubleshooting argument-passing differences.

### 10.4. Verify Arguments Using the Target Program, Not Joined Strings

A native tool used to inspect argv should print **the argument count** and each **delimited value**, for instance via JSON or escaped formatting. Never simply print:

```powershell
$nativeArgs -join ' '
```

because `@('one', 'two words')` and `@('one two', 'words')` produce indistinguishable joined strings despite having different boundaries. Arguments containing newlines, quotes, empty strings, or Unicode also make naive raw logs unreadable.

If Python is already installed and confirmed on `PATH` as the intended executable, an **optional** check:

```powershell
$python = (Get-Command python -CommandType Application -ErrorAction Stop).Source
$script = 'import json,sys; print(json.dumps(sys.argv[1:], ensure_ascii=False))'
$argsToTest = @('-c', $script, '', 'two words', 'a"b', 'Tiếng Việt')

& $python @argsToTest
"Native exit code: $LASTEXITCODE"
```

The JSON output typically shows four arguments after `-c script` (empty string, spaced string, quoted string, Unicode string). **This does not require installing Python**; it merely demonstrates inspecting argv when an existing tool is present. Where tests expect different tooling, record OS/PowerShell/version/mode and inspect what the actual native program receives.

### 10.5. `--%`: PowerShell's Limited Stop-Parsing Token

On Windows, PowerShell supports `--%` to stop most PowerShell parsing for the remainder of **a native call's arguments**. It can help with commands using CMD-like syntax:

```powershell
# Windows illustration: text after --% bypasses normal PowerShell parsing.
cmd.exe --% /d /c echo Hello
```

This illustrates `native.exe --% literal arguments`. After the token, PowerShell variables like `$name` no longer expand normally, though `%NAME%` environment syntax can still be expanded specially. Never treat `--%` as a universal way to pass dynamic arguments or bypass all CMD parsing layers.

For scripts building arguments from runtime data, **argument arrays and structured APIs** are clearer than `--%`. This token has line-position, platform, and executable restrictions; test on the target Windows PowerShell version.

## 11. `Start-Process -ArgumentList` Differs from Direct Native Calls

`Start-Process` is a process-launching cmdlet offering `-Wait`, `-PassThru`, `-WorkingDirectory`, and stream redirection. It is not a drop-in equivalent of `&`.

Windows example spawning a child CMD returning exit code 7:

```powershell
$proc = Start-Process -FilePath $env:ComSpec -ArgumentList '/d', '/c', 'exit /b 7' -Wait -PassThru
"Child PID=$($proc.Id)"
"Native exit code=$($proc.ExitCode)"
```

`-PassThru` returns a `System.Diagnostics.Process`; `-Wait` waits for completion before reading `ExitCode`. Note: `-ArgumentList` on `Start-Process` takes `string[]`, yet its internal construction of the **argument string** for the new process does not guarantee each array element preserves exact boundaries the way `& $exe @nativeArgs` does under modern native argument passing.

### 11.1. Paths Containing Spaces

```powershell
$nativeArgs = @('--input', 'C:\Work Files\input.txt')

# Do not assume the following always keeps two exact argv tokens as above:
# Start-Process -FilePath $exe -ArgumentList $nativeArgs
```

When strict control over native arguments is required:

1. **Prefer `& $exe @nativeArgs`** when running synchronously in PowerShell and checking `$LASTEXITCODE`.
2. If `Start-Process` is needed for process lifecycle control, test against the real executable, quote the argument string per your PowerShell version's documentation, and read `Process.ExitCode`.
3. In modern .NET, `ProcessStartInfo.ArgumentList` adds arguments individually via API support. Windows PowerShell 5.1 runs on .NET Framework and lacks full modern API parity, so PowerShell 7 code may not run unchanged on 5.1.

### 11.2. Native Process Exit Codes vs. Terminating Exceptions

```powershell
& $env:ComSpec /d /c 'exit /b 9'
$code = $LASTEXITCODE

if ($code -ne 0) {
    Write-Warning "Native command returned code $code"
}
```

`$LASTEXITCODE` holds the exit code of the most recently invoked direct native command per PowerShell rules. `$?` is a Boolean success/failure status for the last operation and changes **after every command**. In Windows PowerShell 5.1, a native command returning nonzero does not automatically raise a terminating exception for `try/catch`. When business logic treats nonzero as a failure, check the exit code explicitly and `throw` or `exit` per contract.

### 11.3. `Start-Process`, `Start-Job`, and `Process.Id`

`Start-Job`, `Wait-Job`, and `Receive-Job` manage PowerShell background jobs and collect output under job semantics. `Job.Id` is **not** `Process.Id`. When managing a native process, retain the process object/handle to wait and read exit status; never pass a `Job.Id` to kill a Windows PID.

## 12. Paths, Command Names, and Quoting on Windows

### 12.1. Executable Paths with Spaces

```powershell
$exe = 'C:\Program Files\ExampleTool\tool.exe'
$arguments = @('--version')

# Call only if the demo file actually exists.
if (Test-Path -LiteralPath $exe -PathType Leaf) {
    & $exe @arguments
} else {
    Write-Verbose 'Demo executable not present on this machine'
}
```

Quotes around a path in **source code** delimit a string literal; they are not embedded inside `$exe`. `&` invokes the path stored in a spaced string so you never have to craft nested quotes combining both the `exe` and its options.

### 12.2. `-Path` and `-LiteralPath`

```powershell
$file = 'C:\Work\[draft] report.txt'

# [ ] are literal path characters, not a wildcard pattern.
Get-Item -LiteralPath $file -ErrorAction Stop
```

This example requires `$file` to exist; otherwise the cmdlet errors. `-LiteralPath` prevents wildcard interpretation on many FileSystem cmdlets. **It is not a universal parameter for native executables**: a native program may expect `--input`, `/file`, or a positional filename. Keep cmdlet calls and external program invocations separate in wrappers.

### 12.3. Controlling Command Discovery

```powershell
$command = Get-Command -Name 'Get-Date' -CommandType Cmdlet -ErrorAction Stop
& $command
```

`Get-Command` resolves commands by type: Alias, Function, Cmdlet, Application, ExternalScript. A user-supplied command name could resolve to an unexpected function, alias, or executable. When automation executes sensitive actions, **restrict commands via an allowlist** and verify `CommandType` and source/path before calling.

For native tools, `Get-Command git` returning a hit does not prove the binary is trustworthy: `PATH` might contain an untrusted directory near the front. Verify the executable source/path when privileges and impact demand high trust.

### 12.4. Arguments Starting with a Hyphen

```powershell
$fileName = '-draft.txt'
Get-Item -LiteralPath $fileName
```

A value `-draft.txt` may be parsed as an option by a native program. Many CLIs support `--` to mark end-of-options before positional filenames, yet **this rule does not apply to every Windows executable**. Read the target program's CLI syntax; splatting alone does not make a leading-dash string safe if the target parser reads it as a flag.

### 12.5. Adding `cmd /c` Adds Another Parser Layer

```powershell
$value = 'a&b'
"Value=[$value]"

# Do not concatenate $value into cmd /c to be interpreted as a command line.
```

In CMD, `&` separates commands, `|` pipes, `%VAR%` expands variables, `^` escapes, and `!VAR!` can trigger delayed expansion. Invoking `cmd.exe /c` with a string built from data intentionally passes input through **a second parser**: data can become executable syntax if concatenated or quoted poorly.

**Never use `Invoke-Expression` or `cmd /c "$input"` with untrusted data.** Invoke the executable directly using a verified path and separate arguments, or use appropriate APIs/cmdlets.

## 13. `$PSBoundParameters` and Forwarding Parameters Between Functions

PowerShell populates `$PSBoundParameters` inside functions/scripts with declared parameters, holding the **parameters explicitly bound by the caller**. This is useful for writing wrappers:

```powershell
function Write-DemoRecord {
    param(
        [string]$Name,
        [int]$Count = 1
    )
    "Name=$Name Count=$Count"
}

function Invoke-DemoRecord {
    [CmdletBinding()]
    param(
        [string]$Name,
        [int]$Count = 1
    )

    Write-DemoRecord @PSBoundParameters
}

Invoke-DemoRecord -Name 'alpha' -Count 3
```

`@PSBoundParameters` splats bound key–value pairs to the inner function. **Default values not explicitly passed by the caller** normally do not appear in `$PSBoundParameters`; the inner command falls back to **its own** defaults. Thus, never assume `$PSBoundParameters` contains every effective parameter value.

### 13.1. Filter Keys Before Forwarding

In an advanced function, `$PSBoundParameters` can include common parameters like `Verbose` or `ErrorAction` if supplied by the caller. If the inner function does not support all of them, splatting the raw dictionary can fail or alter behavior unexpectedly.

```powershell
function Invoke-DemoRecordSafe {
    [CmdletBinding()]
    param(
        [string]$Name,
        [int]$Count = 1
    )

    $forward = @{}
    foreach ($key in 'Name', 'Count') {
        if ($PSBoundParameters.ContainsKey($key)) {
            $forward[$key] = $PSBoundParameters[$key]
        }
    }

    Write-DemoRecord @forward
}

Invoke-DemoRecordSafe -Name 'beta' -Count 2 -Verbose
```

Only `Name` and `Count` are forwarded. This keeps the wrapper API clean and prevents accidentally passing `Force`, `Recurse`, or sensitive flags just because they appeared in a dictionary.

### 13.2. Never Splat Raw `$PSBoundParameters` to a Native Executable

Common parameters like `-ErrorAction Stop` apply to supporting cmdlets/functions, not native executables. Native programs expect their own flags such as `--format`, `--input`, or `/Q`, and have no PowerShell parameter binder.

Therefore, wrappers calling native CLIs should implement an **explicit translation layer**:

```powershell
function Get-NativeOptionsDemo {
    param(
        [ValidateSet('text', 'json')]
        [string]$Format = 'text',

        [string]$InputPath
    )

    $native = @('--format', $Format)
    if ($PSBoundParameters.ContainsKey('InputPath')) {
        $native += @('--input', $InputPath)
    }
    return ,$native
}

# Illustrates the constructed object/array; no native executable invoked yet.
$generated = Get-NativeOptionsDemo -Format json -InputPath 'C:\Work Files\doc.txt'
$generated | ForEach-Object { "ARG=[$_]" }
```

`return ,$native` uses a unary comma to keep the pipeline from unrolling the array on return, though **callers must still understand how PowerShell pipelines transfer collections**. Functions strictly returning argument arrays to wrappers should document the return type and use `Write-Output -NoEnumerate` as appropriate.

### 13.3. Why Is Explicit Mapping Safer?

A wrapper's `-InputPath` parameter need not match a native tool's `--input` flag. Explicit mapping lets you:

1. Validate paths and value domains at the API boundary.
2. Keep each argument as a **distinct element**.
3. Restrict which flags callers may control.
4. Enforce ordering or guard against conflicting native options.
5. Avoid leaking PowerShell common parameters or admin flags the native tool does not accept.

## 14. Sample Function: Controlled Flexible Invocations

A practical wrapper should **separate command selection**, **argument construction**, and **execution**. The following example uses a **read-only PowerShell cmdlet**, so no demo file needs to exist to understand its structure.

```powershell
function Get-SafeDirectoryInventory {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [ValidateNotNullOrEmpty()]
        [string]$Root,

        [switch]$IncludeHidden,
        [switch]$Recurse
    )

    if (-not (Test-Path -LiteralPath $Root -PathType Container)) {
        throw "Directory not found: $Root"
    }

    $cmd = Get-Command Get-ChildItem -CommandType Cmdlet -ErrorAction Stop
    $params = @{
        LiteralPath  = $Root
        File         = $true
        Recurse      = [bool]$Recurse
        ErrorAction  = 'Stop'
    }
    if ($IncludeHidden) {
        $params.Force = $true
    }

    & $cmd @params | Select-Object -Property FullName, Length
}

# Example: lists files under current directory only, modifies nothing.
Get-SafeDirectoryInventory -Root (Get-Location).Path
```

**Structure walkthrough:**

- `-Root` is supplied by the caller and verified to be a directory.
- `Get-ChildItem` is resolved strictly as a cmdlet, not an arbitrary native executable.
- `@params` passes parameters **by name**, independent of hashtable order.
- `LiteralPath` avoids wildcard interpretation of the directory path.
- `File = $true` requests files from the FileSystem provider (a provider-dependent dynamic parameter); `Recurse` and `Force` have explicit intent.
- Output consists of objects with `FullName` and `Length`, without polluting the success stream with prompts or debug text.

**Limitations:** On Windows PowerShell 5.1/PowerShell 7 with the FileSystem provider, `-File` is supported; do not assume all PowerShell providers support `-File`. There is a TOCTOU window between `Test-Path` and enumeration, so `ErrorAction Stop` handles runtime errors during execution.

### 14.1. Array Splatting for Positional Arguments

```powershell
function Show-ThreeItems {
    param([string]$One, [string]$Two, [string]$Three)
    "[$One] [$Two] [$Three]"
}

$values = @('A', 'B C', 'D')
$callTarget = 'Show-ThreeItems'
& $callTarget @values
```

An array works cleanly here because all three parameters bind **positionally**. By contrast, `Get-SafeDirectoryInventory` uses a hashtable to select conditional named parameters.

### 14.2. Never Build a "Command String" and Re-Parse It

Anti-pattern:

```powershell
$root = 'C:\Work Files'
$commandLine = "Get-ChildItem -LiteralPath $root -Recurse"

# Do not execute the following with untrusted input:
# Invoke-Expression $commandLine
```

Neither example above needs string re-parsing. Arrays, hashtables, `&`, and the parameter binder preserve command structure without turning data into code.

## 15. Common Pitfalls Combining Arrays, Splatting, and `&`

### 15.1. "The term ... is not recognized" Even Though the Command Exists

```powershell
$commandLine = 'Get-Date -Format yyyy-MM-dd'

# Wrong: & does not re-parse the string into command name + parameters.
# & $commandLine
```

Fix by keeping command name and parameters separate:

```powershell
$command = 'Get-Date'
$parameters = @{ Format = 'yyyy-MM-dd' }
& $command @parameters
```

If the command name is a path, likewise keep it as **one string containing the path**, without inserting literal quotes into the value.

### 15.2. Splatting a Hashtable with an Invalid Key

```powershell
$params = @{
    Name = 'Get-Date'
    UnknownOption = 'value'
}

# Calling risks a binding error because UnknownOption is invalid:
# Get-Command @params
```

PowerShell's binder validates declared parameters. For wrappers accepting external data, allowlist keys and validate values instead of splatting unvetted dictionaries.

### 15.3. Splatting an Array When the Parameter Expects an Array

```powershell
function Measure-DemoGroup {
    param([string[]]$Names)
    "Count: $($Names.Count)"
}

$names = @('A', 'B', 'C')

# Clear intent: Names receives one array.
Measure-DemoGroup -Names $names

# Do not assume @names is always equivalent to -Names $names.
# Measure-DemoGroup @names
```

`Measure-DemoGroup` takes one `[string[]]` parameter, so `-Names $names` is far clearer than expanding elements into multiple positional arguments. Using `@names` forces the binder to resolve multiple positional values that may not match the signature.

### 15.4. Nested Arrays Producing the Wrong Argument Count

```powershell
$flat = @('a', 'b')
$nested = , @('a', 'b')

"Flat count=$($flat.Count)"
"Nested outer count=$($nested.Count)"
"Nested first element type=$($nested[0].GetType().FullName)"
```

If the target command expects **two** positional arguments, do not pass a one-element array holding an inner array expecting recursive flattening. Test with a helper function printing each received argument's **type** to verify what the binder actually gets.

### 15.5. Returning Arrays via `Write-Output` Inside Argument-Builder Functions

In PowerShell, function outputs traverse the pipeline, where collections can be **enumerated** into separate output objects:

```powershell
function New-Options {
    @('--name', 'two words')
}

$values = @(New-Options)
"Count=$($values.Count)"
```

The caller can wrap the call in `@(...)` to re-collect output objects into an array. However, when you need **a single object that is an array**, control enumeration explicitly (e.g., unary comma or `Write-Output -NoEnumerate`) and test its type. Pipeline-callable helpers should clearly state whether they emit one collection or multiple items.

### 15.6. Native Program Still Receives Broken Quotes

```powershell
$nativeArgs = @('--name', 'A "quoted" word', '--empty', '')
```

First confirm the PowerShell array truly has 4 elements. Next, run a tool that **prints the actual received argv**, checking empty strings and quotes while noting PowerShell version, OS, and passing mode. Never "fix" issues by wrapping every element in manual quotes: that can pass literal quote characters to the target or trip up a second parser.

### 15.7. CMD/Batch Files Are Exceptions to Standard Native EXEs

A `.cmd` script is not a C/C++ executable receiving argv like typical native binaries. When PowerShell spawns `cmd.exe` or `.bat`/`.cmd`, the CMD parser, `%VAR%` expansion, `^` escaping, quoting, and `&` command separators all take effect.

Unless you fully control all input, **never construct complex CMD commands from strings**. For common filesystem work, prefer PowerShell cmdlets like `Get-ChildItem`, `Copy-Item`, `Join-Path`, and `Test-Path` instead of routing input unnecessarily through CMD.

## 16. Security: Command Injection and Parameter Injection Are Two Layers

### 16.1. Command Injection via String Re-Interpretation

```powershell
$userText = 'report.txt; Write-Output MALICIOUS'

# DO NOT do this with untrusted input:
# Invoke-Expression "Get-Item $userText"

# Pass data via contracted parameters:
Get-Item -LiteralPath $userText -ErrorAction SilentlyContinue
```

`Invoke-Expression` evaluates the concatenated input **as PowerShell code**, letting `;`, pipes, and subexpressions execute unintended commands. `Get-Item -LiteralPath` treats the string strictly as a path name; if no such file exists, it errors or returns nothing without executing a new command.

**Using `&` does not automatically make everything safe:** if an attacker can choose `$commandName`, `&` will happily execute a dangerous command. Validate and allowlist **both the command path and its arguments**.

### 16.2. Parameter Injection via Target Program Options

Suppose a native tool supports `--delete` and untrusted user input is passed unrestricted as an argument:

```powershell
$userValue = '--delete'
$nativeArgs = @($userValue)

# Do not call the native tool without confirming whether userValue is allowed as an option or data.
```

An argument array preserves argument boundaries, yet **does not stop the target application from parsing a string as an option**. When users may only supply filenames:

- Use explicit option flags like `--input` with the value in the documented slot.
- Use `--` if the **specific target program** supports option termination.
- Validate domains/paths and restrict operations.
- Never forward raw user hashtable keys into commands supporting `-Force`, `-Recurse`, or destructive actions.

### 16.3. Splatting Is Not a Sandbox

```powershell
$options = @{
    LiteralPath = 'C:\Data'
    Recurse = $true
    Force = $true
}

# Never splat an untrusted user-built dictionary into Remove-Item.
# Remove-Item @options
```

This is a **read-only anti-pattern**; do not run it: with deletion commands, those switches take real effect. Wrappers should expose a minimal allowlisted option set, test `-WhatIf`/dry-run in test environments, verify ownership and scope, and require independent confirmation for destructive impacts.

### 16.4. Script Blocks and Code Signing

`& { ... }` invokes code inside an application-authored script block. If a string is turned into code via `[scriptblock]::Create($untrustedString)` and invoked with `&`, you are still **turning data into code**, carrying risks similar to string eval.

Nor is an external `.ps1` script safe merely because you call it with `&`; verify its source, contents, permissions, and script execution policy. Execution policy **is not an absolute security boundary** and never replaces code review or access control.

### 16.5. Never Log Secrets via Argument Lists

Arguments and command-line text of native processes can be observed via administrative/process inspection tools under appropriate privileges. Argument arrays **do not encrypt secrets**. If a CLI accepts secrets over stdin, a credential manager, or a permission-protected config file, prefer that over `--password VALUE` and avoid logging raw argument arrays.

When debugging, log **option names and argument counts**, redacting sensitive values; never print raw `$nativeArgs` containing tokens, passwords, personal emails, or internal secrets.

## 17. Output, Errors, and Status When Invoking with `&`

The call operator does not turn every command into a function that "returns a string." PowerShell has **multiple output streams**, while native processes have OS **stdout/stderr**. Observing results requires matching the command type.

### 17.1. PowerShell Cmdlets and the Success Stream

```powershell
$command = 'Get-Date'
$value = & $command

"Type: $($value.GetType().FullName)"
$value.ToString('yyyy-MM-dd')
```

`Get-Date` typically emits a `DateTime` object to the success stream. Variable assignment captures the live object, not text printed by a subshell.

`Get-ChildItem` can emit **multiple objects**. Assigning pipeline output to a variable yields `$null`, a scalar object, or an array depending on item count; to guarantee a uniform collection:

```powershell
$items = @(Get-ChildItem -LiteralPath (Get-Location).Path -ErrorAction Stop)
"Item count: $($items.Count)"
```

`@(...)` guarantees an array for iteration; it does not alter item contents or guarantee filesystem access succeeds if the cmdlet errors.

### 17.2. Non-Terminating Errors and `-ErrorAction Stop`

Many cmdlets emit **non-terminating errors** on the Error stream and keep running. When a wrapper must abort immediately:

```powershell
try {
    $result = Get-Item -LiteralPath 'C:\missing-demo-file.txt' -ErrorAction Stop
    "Found: $($result.FullName)"
}
catch {
    Write-Warning "Không đọc được file demo: $($_.Exception.Message)"
}
```

The path here is illustrative and need not exist. `-ErrorAction Stop` applies to supporting cmdlets/functions and **does not automatically guarantee** a native nonzero exit code becomes a caught exception.

### 17.3. Native Executable Exit Codes and Automatic Variables

```powershell
& $env:ComSpec /d /c 'exit /b 4'
$rc = $LASTEXITCODE

if ($rc -ne 0) {
    "Native process failed with code $rc"
}
```

Run this example only on Windows with a valid `ComSpec`. Save `$LASTEXITCODE` **immediately after the native call**. `$?` tracks Boolean success/failure of the most recent command and gets overwritten by subsequent statements; it does not replace reading `$LASTEXITCODE`.

When a PowerShell script is invoked from CI/CD, the wrapper should define **the script's own exit code**:

```powershell
& $env:ComSpec /d /c 'exit /b 0'
$rc = $LASTEXITCODE

if ($rc -ne 0) {
    Write-Error "Step failed: $rc"
    exit $rc
}

'Step passed'
```

Assume this runs inside a test script/process, not pasted into an active interactive PowerShell session with unsaved work. This example uses `0`; changing it to `9` propagates the failure out to the runner.

### 17.4. Do Not Assume Pipes Are Byte Streams Across All Commands

```powershell
$paths = @('C:\Temp', 'C:\Work Files')

# Each string travels through the pipeline as an object.
$paths | ForEach-Object { "Path=[$_]" }
```

Between cmdlets/functions, pipelines generally carry **objects**. Across native executables, PowerShell converts data to **text/bytes** under runtime/version encoding rules. For binary files or byte-exact payloads, avoid ad-hoc text pipelines and use APIs, files, or streams with explicit encoding contracts.

### 17.5. `&` Does Not Change Working Directory or Environment

```powershell
$here = (Get-Location).Path
$env:LESSON_FLAG = 'demo'

& Get-Date

"Location remains: $((Get-Location).Path)"
```

The call operator does not launch a new Windows process for a cmdlet, nor create a new shell or environment; it only invokes the target. If calling an **external executable**, the OS spawns a process with launcher-configured environment; if calling a **function/script block**, code runs inside the PowerShell runtime per scope rules. In this snippet, `$env:LESSON_FLAG` is set in the **current process**; restore it afterward if practicing in a shared session.

## 18. Comparison Table: PowerShell, Bash, and CMD

| Goal | PowerShell | Bash/POSIX sh | CMD |
|---|---|---|---|
| Value array | `$a = @('x','two words')` | Bash `a=('x' 'two words')`; POSIX sh lacks general arrays | Batch lacks equivalent typed arrays |
| Positional parameters | `param(...)`, `$args` | `$1`, `$2`, `"$@"` | `%1`, `%2`, `%*` |
| Expand array as arguments | `Command @a` | Bash `command "${a[@]}"` | No equivalent mechanism |
| Named parameters | `Command -Name value` | Program-specific, getopt/CLI | Program-specific |
| Named parameter splatting | `Command @hashtable` | No common equivalent syntax | No common equivalent syntax |
| Call command stored in variable | `& $cmd @a` | `"$cmd" "${a[@]}"` (Bash, when cmd is a name/path) | Depends on batch parser/escaping |
| Load code in current scope | `. .\script.ps1` (dot-source) | `. ./script.sh` / `source` in supporting shells | `call script.cmd` uses different model |
| Command string treated as data | `&` does not auto-eval | `"$cmd"` does not parse multiple commands | CMD performs multiple expansion passes |
| Execute code from string | `Invoke-Expression` (risky) | `eval` (risky) | `cmd /c` with string (risky) |
| Native exit code | `$LASTEXITCODE` | `$?` | `%ERRORLEVEL%` |
| Cmdlet/function output | Objects on success stream | Typically bytes/text on stdout | Text/bytes |

This table does not endorse "character-for-character syntax translation." Shell semantics differ, so translate **intent and contracts**: one command name, separate arguments, explicit output/errors, and proper exit-status checks.

### 18.1. Similarities and Differences with Bash `"$@"`

In Bash, `"$@"` expands into individual positional arguments preserving quoted boundaries. In PowerShell, `@myArray` similarly passes multiple arguments, yet:

- **PowerShell parameter binding** rules apply separately when the target is a cmdlet/function.
- Windows native processes rely on **command-line marshalling** governed by PowerShell and the executable's parser.
- PowerShell arrays are **object collections** capable of holding numbers, Booleans, and nested arrays—not strings only.
- `@hashtable` provides named parameter splatting, which has no direct equivalent in Bash `"$@"`.

Never treat a working Bash `"$@"` script as proof that every native argument passing case works identically on Windows PowerShell 5.1.

## 19. Test Matrix Before Shipping a Wrapper to CI/CD

Arrays and splatting work smoothly on simple inputs, yet break easily on quotes, empty strings, nested arrays, or parameter sets. Verify **argument count**, **values**, **types**, **exit status**, and **resolved target command**.

| Scenario | Input | What to Verify |
|---|---|---|
| Simple string | `alpha` | One argument, content intact |
| Whitespace | `two words` | Not split into two |
| Empty string | `''` | Whether native argv preserves or drops it by version |
| Embedded quote | `a"b` | Whether native argv retains quote |
| Comma | `a,b` | One string vs. two elements per declaration |
| Shell metacharacters | `a&b`, `x;y` | Not evaluated as extra commands |
| Leading hyphen | `-draft.txt` | Whether native parser treats it as a flag |
| Path with brackets | `C:\Work\[draft].txt` | Cmdlets use `-LiteralPath` |
| Unicode | `Tiếng Việt` | Actual encoding received by native executable |
| Wrong hashtable key | `UnknownParameter` | Binder rejects it rather than ignoring silently |
| Boolean switch | `$true`, `$false` | Toggles accurately |
| Nested array | `, @('a','b')` | One nested object vs. two arguments |
| Command path with spaces | `C:\Program Files\tool.exe` | `& $exe` invokes exact path |
| CMD/batch | `tool.cmd` | Extra CMD parser layer involved |
| PowerShell 5.1 vs. 7.3+ | Same native arguments | Whether argv delivery differs |
| Native exit code | Process returns 7 | Wrapper fails instead of only printing stdout |

### 19.1. Pure PowerShell Unit Tests Modifying No Files

```powershell
function Assert-TextEqual {
    param(
        [string]$Expected,
        [string]$Actual,
        [string]$Label
    )
    if ($Expected -cne $Actual) {
        throw "FAIL $Label: expected=[$Expected], actual=[$Actual]"
    }
}

function Join-DemoArgs {
    param([string]$First, [string]$Second, [string]$Third)
    "[$First]|[$Second]|[$Third]"
}

function Format-Demo {
    param([string]$Label, [switch]$Upper)
    if ($Upper) {
        $Label.ToUpperInvariant()
    } else {
        $Label
    }
}

$target = 'Join-DemoArgs'
$arr = @('alpha', 'two words', 'a&b')
$actual = & $target @arr
Assert-TextEqual '[alpha]|[two words]|[a&b]' $actual 'array splatting'

$target = 'Format-Demo'
$p = @{ Label = 'safe'; Upper = $true }
$actual = & $target @p
Assert-TextEqual 'SAFE' $actual 'hashtable splatting'

$p.Upper = $false
$actual = & $target @p
Assert-TextEqual 'safe' $actual 'switch false'

$nested = , @('a', 'b')
if ($nested.Count -ne 1 -or $nested[0].Count -ne 2) {
    throw 'FAIL nested array'
}

'PASS: pure PowerShell tests'
```

This script only defines functions and checks outputs without touching the Registry, files, or external programs. It **proves PowerShell parameter binding**, **not how a native executable receives argv**.

### 19.2. Native Tests Require an Executable That Prints Received `argv`

A good native test prints **the decoded element count** and each element in escaped form (such as JSON). A dedicated argv-printer or the Python snippet from Section 10.4 works if Python is already installed.

```text
ARG_COUNT=4
ARG[0]=<empty string>
ARG[1]=two words
ARG[2]=a"b
ARG[3]=Tiếng Việt
```

This is only **an expected test format**, not a guaranteed result in every environment. When testing, record:

1. `$PSVersionTable.PSVersion` and `$PSVersionTable.PSEdition`.
2. Windows/Unix OS and native executable runtime.
3. `$PSNativeCommandArgumentPassing` if supported.
4. Executable path, argument count, each value, exit code, and stderr.
5. Cases covering quotes, empty strings, spaces, leading hyphens, and Unicode.

Never include real secrets in process command lines, test snapshots, or CI logs.

### 19.3. Testing Missing Command Handling

```powershell
$name = 'Not-A-Real-Command-For-This-Demo'
try {
    $cmd = Get-Command -Name $name -ErrorAction Stop
    & $cmd
}
catch {
    'Command not found or not usable'
}
```

In real suites, no arbitrary name can be guaranteed absent on every host; use deterministic test fixtures. The rule is **resolve and fail early**, never pass an unvetted input string to `Invoke-Expression`.

## 20. Practice Exercises with Answers

### Exercise 1 — One String or Two Array Items?

```powershell
$a = 'red', 'two words'
$b = 'red two words'
```

**Answer:** `$a` has two elements, the second containing a space; `$b` is one string. A space inside a string does not create another argument.

### Exercise 2 — `@(...)` When Output Has 0 or 1 Object

```powershell
$items = @(Get-ChildItem -LiteralPath (Get-Location).Path)
```

**Answer:** The array subexpression collects output into an array even when 0 or 1 object is returned. `$items.Count` behaves uniformly for collection logic; filesystem errors still need handling.

### Exercise 3 — Unary Comma and Nested Arrays

```powershell
$nested = , @('x', 'y')
```

**Answer:** The outer array has one element, which is an inner two-element array. Never assume `@nested` recursively flattens every level.

### Exercise 4 — Splatting Three Positional Arguments

```powershell
function Show-Triplet {
    param([string]$A, [string]$B, [string]$C)
    "$A|$B|$C"
}

$items = @('one', 'two words', 'three')
Show-Triplet @items
```

**Answer:** Output is `one|two words|three`. `@items` binds each element sequentially to positional parameters; `'two words'` remains **one argument**.

### Exercise 5 — Should Hashtable Keys Include Leading Hyphens?

```powershell
$params = @{ Name = 'Get-Date'; ErrorAction = 'Stop' }
Get-Command @params
```

**Answer:** No. Keys are `Name` and `ErrorAction`, not `'-Name'`. The PowerShell binder maps keys to `Get-Command` parameters.

### Exercise 6 — Boolean False vs. String `'false'` for Switches

**Question:** For `[switch]$DryRun`, should a hashtable use `DryRun = $false` or `DryRun = 'false'`?

**Answer:** Use Boolean `$false`. A string containing `false` is not a clean or consistent way to disable a switch across all binding scenarios.

### Exercise 7 — Why Doesn't `&` Run a Whole Command String?

```powershell
$commandLine = 'Get-Date -Format yyyy'
& $commandLine
```

**Answer:** `&` treats the string as **a command name** rather than re-parsing it into `Get-Date` and options. Correct form:

```powershell
$command = 'Get-Date'
$params = @{ Format = 'yyyy' }
& $command @params
```

### Exercise 8 — Calling a Script Path with Spaces

Suppose `C:\Work Files\Demo\demo.ps1` exists and must be called with `-Name 'Lan Anh'`.

```powershell
$scriptPath = 'C:\Work Files\Demo\demo.ps1'
& $scriptPath -Name 'Lan Anh'
```

**Answer:** `&` invokes the path stored in a string; never embed double quotes **inside the variable value itself**. The script must exist and be permitted by execution policy.

### Exercise 9 — Call Operator vs. Dot-Sourcing

**Question:** How does `& $block` differ from `. $block`?

**Answer:** `&` runs the script block in its own scope per PowerShell rules; dot-sourcing runs in the **current** scope, allowing it to alter the caller's variables/functions. Neither spawns a new Windows process by default.

### Exercise 10 — Empty Strings Passed to Native Executables

```powershell
$nativeArgs = @('--label', '', '--note', 'a"b')
```

**Question:** Does `$nativeArgs.Count` equal to 4 prove the executable receives all four arguments?

**Answer:** No. The PowerShell array holds four elements, yet native argument passing may drop empty strings or alter embedded quotes depending on version and mode. Verify with an argv-inspecting executable, especially comparing Windows PowerShell 5.1 against PowerShell 7.3+.

### Exercise 11 — Does `Start-Process -ArgumentList` Preserve Boundaries Like `&`?

**Answer:** Do not assume so. `Start-Process` constructs an argument string under its own contract; its `-ArgumentList` array does not behave identically to native argument marshalling in `& $exe @nativeArgs`. For paths with spaces or quotes, test against the target program.

### Exercise 12 — Does `$PSBoundParameters` Contain Default Values?

```powershell
function Test-Default {
    param([string]$Name = 'default')
    "EffectiveName=$Name"
    "WasBound=$($PSBoundParameters.ContainsKey('Name'))"
}

Test-Default
Test-Default -Name 'explicit'
```

**Answer:** When `-Name` is omitted, the effective value is `default`, yet `$PSBoundParameters` normally does not contain that key. When the caller passes `-Name`, the key is explicitly bound and present in the dictionary.

### Exercise 13 — Is `Invoke-Expression` a Fix for Quoting Errors?

A user supplies:

```powershell
$path = 'C:\Work Files\data.txt'
```

**Question:** Should you write `Invoke-Expression "Get-Item $path"`?

**Answer:** No. It turns a string into PowerShell code, risking command injection if the path is untrusted. Use `Get-Item -LiteralPath $path`. To choose the cmdlet dynamically, use `& $cmd -LiteralPath $path` after validating `$cmd`.

### Exercise 14 — Splatting Untrusted Data

A caller sends a hashtable:

```powershell
$userOptions = @{
    LiteralPath = 'C:\Work'
    Recurse = $true
    Force = $true
}
```

**Question:** Should you pass `@userOptions` straight to `Remove-Item`?

**Answer:** No. Splatting is not a sandbox; `Recurse` and `Force` alter the scope and confirmation of the action. Wrappers must allowlist options, restrict paths, check permissions, and require independent confirmation. **Do not run the deletion command in this exercise.**

### Exercise 15 — Why Is `-LiteralPath` Useful?

```powershell
$path = 'C:\Work\[draft].txt'
Get-Item -LiteralPath $path
```

**Answer:** `-LiteralPath` treats `[draft]` as literal path characters instead of a wildcard expression. This is a cmdlet parameter where supported; never assume native tools also support `-LiteralPath`.

### Exercise 16 — Native Command Exit Code

```powershell
# Windows with cmd.exe:
& $env:ComSpec /d /c 'exit /b 5'
$rc = $LASTEXITCODE
```

**Answer:** `$rc` is typically 5, indicating a nonzero native exit. `try/catch` does not automatically catch this as a terminating exception in Windows PowerShell 5.1. Wrappers must check the code and raise errors or exit per contract.

### Exercise 17 — The CMD Parser Can Alter Arguments

A PowerShell script needs to pass a filename containing `&` to an external tool. **Question:** Is `& $exe @nativeArgs` enough if `$exe` is actually `cmd.exe` receiving `/c` and a command string?

**Answer:** Not enough to bypass the CMD parser. PowerShell prepares arguments for `cmd.exe`, after which CMD **re-parses the command string**. Whenever possible, invoke the actual target executable **directly**; if CMD is unavoidable, apply CMD escaping/quoting and strictly restrict data.

### Exercise 18 — Choosing the Right Splatting Form

**Task:** Choose the best approach: (a) two positional values passed in order; (b) three optional named parameters; (c) a function taking one `[string[]]` parameter.

**Answer:** (a) Array splatting `@values`. (b) Hashtable splatting `@parameters`. (c) Call `-Names $values` explicitly to pass **one array-typed argument** to the parameter instead of assuming splatting binds the same way.

## 21. Summary: Four Rules for Building Correct PowerShell Calls

### 21.1. Rule 1 — Separate Command Name from Arguments

```powershell
$command = 'Get-Date'
$options = @{ Format = 'yyyy-MM-dd' }
& $command @options
```

Never build `'Get-Date -Format yyyy-MM-dd'` and pass it to `&` expecting PowerShell to tokenize it. For dynamic invocation, command name and arguments must remain **two distinct structures**.

### 21.2. Rule 2 — Choose the Right Splatting Form

- **Array splatting `@array`:** suited for ordered positional arguments.
- **Hashtable splatting `@hashtable`:** suited for cmdlet/function named parameters.
- **Passing array variable directly:** suited for a single array-typed parameter, e.g., `-Names $names`.
- **Never use a space-delimited string as an "argument array"** or split it with `-split ' '` when valid data contains spaces or quotes.

### 21.3. Rule 3 — Verify the PowerShell/Native Boundary

Windows PowerShell 5.1 uses legacy native argument passing; PowerShell 7.3+ provides `Standard`, `Windows`, and `Legacy` modes. The same array can be interpreted differently by a **native process**, especially with quotes, empty strings, or CMD/batch scripts. Use an argv-printing executable, check mode/version, and read exit status.

### 21.4. Rule 4 — Splatting Does Not Replace Validation

`&` avoids re-evaluating **an entire command string** like `Invoke-Expression`, yet an untrusted command name can still invoke a dangerous executable. A hashtable containing `Recurse`/`Force` still has full impact, and native programs still treat leading-`-` strings as flags. Validate **command provenance, keys, paths, values, and postconditions**.

In short, PowerShell provides data arrays, splatting, and the call operator to **preserve invocation structure instead of concatenating strings**. Understanding the scope of each tool keeps scripts consistent across cmdlets, functions, script blocks, and native executables—especially on Windows and in CI/CD.

### Technical References

- [Microsoft Learn — about_Splatting](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_splatting).
- [Microsoft Learn — about_Operators](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_operators).
- [Microsoft Learn — about_Parsing](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing).
- [Microsoft Learn — about_Quoting_Rules](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_quoting_rules).
- [Microsoft Learn — about_Arrays](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_arrays).
- [Microsoft Learn — about_Hash_Tables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_hash_tables).
- [Microsoft Learn — about_Automatic_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_automatic_variables).
- [Microsoft Learn — about_Functions_Advanced_Parameters](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_functions_advanced_parameters).
- [Microsoft Learn — about_Command_Precedence](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_command_precedence).
- [Microsoft Learn — about_Preference_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_preference_variables).
- [Microsoft Learn — Start-Process](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/start-process).
- [Microsoft Learn — Get-Command](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/get-command).
- [Microsoft Learn — ProcessStartInfo.ArgumentList](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.processstartinfo.argumentlist).
- [Microsoft Learn — ProcessStartInfo.Arguments](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.processstartinfo.arguments).
