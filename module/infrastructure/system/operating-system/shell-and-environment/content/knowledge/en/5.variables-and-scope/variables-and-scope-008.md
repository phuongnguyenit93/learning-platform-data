# Strings, Numbers, Arrays, and Maps Across Shell Capabilities

When automating command-line tasks, a variable might hold a filename, retry count, argument list, or *name → value* configuration. Yet each shell's data representation capabilities differ markedly: **Bash works primarily with strings**, plus integer arithmetic and two array types; **PowerShell works with .NET objects**, including numeric types, arrays, lists, and hashtables; **POSIX `sh` and CMD** offer fewer built-in data structures. Choosing the wrong structure often leads to split arguments, lost elements, unintended type coercion, or incorrect variable passing to child processes.

In the **Variables and Scope** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson explains how to store, access, and modify **strings, numbers, arrays, and maps** in Bash and PowerShell, along with equivalent approaches in `sh` and CMD. The examples focus on writing maintainable scripts, handling paths and quoting, configuring `PATH`, passing arguments, checking status, and structuring data cleanly.

## 1. Learning objectives

After this lesson, you can:

- Distinguish **string**, **number**, **ordered list**, and **key–value map** values.
- Create and manipulate strings, integers, indexed arrays, and associative arrays in Bash; identify which Bash version supports each feature.
- Use strings, numeric types, arrays, hashtables, and ordered dictionaries in PowerShell while controlling type conversions.
- Explain how **shell variables differ from environment variables** and why arrays/hashtables do not automatically pass intact across to child programs.
- Select appropriate alternatives for POSIX `sh` or CMD when native arrays/maps are unavailable.
- Spot bugs involving quoting, elements with spaces, duplicate keys, variable scope, loops, and data types.

## 2. Four data needs and how shells represent them

| Need | Example value | Bash | PowerShell | POSIX `sh` / CMD |
| --- | --- | --- | --- | --- |
| **String** | Filename `final report.txt` | Scalar variable, stored as string | `[string]` | String-based shell / environment variable |
| **Number** | Retry count `3` | String evaluated in integer arithmetic context `$(())` | `[int]`, `[long]`, `[double]`, `[decimal]`… | `sh` supports integer arithmetic per implementation; CMD has `set /a` |
| **Array** | `['build', 'test', 'deploy']` | Indexed array (requires Bash) | Object array, typed array, .NET list | POSIX `sh` has positional parameters; CMD lacks native arrays |
| **Map** | `{dev: 8080, prod: 80}` | Associative array (Bash 4+) | Hashtable, ordered dictionary, .NET dictionary | No standard native map structure |

In the table above, data types describe **values and operations**. This differs from **scope**: where a variable is visible, how long it lives, and whether it is passed to child processes.

```text
                    DATA IN SCRIPTS
                           │
                ┌──────────┴───────────┐
                ▼                      ▼
          Single value           Multiple values
                │                      │
        ┌───────┴──────┐       ┌───────┴─────────┐
        ▼              ▼       ▼                 ▼
     String       Arithmetic  Ordered array   Map: key → value
```

Shells typically accept **text input from the user**, yet how they store and return results varies. Thus, an example that works in Bash may have no direct syntactic counterpart in PowerShell, and vice versa.

## 3. Bash: strings are the default representation

### 3.1. Declaring, concatenating, and reading variables

```bash
name='Lan'
folder='final reports'
message="Hello, $name"
full_path="${folder}/results.txt"

printf '%s\n' "$message"
printf 'Path: <%s>\n' "$full_path"
```

In Bash:

- Assignments `name=value` **have no spaces around `=`**. Writing `name = value` makes the shell parse it as a command invocation.
- Single quotes `'...'` preserve literal content without expanding `$name`; double quotes `"..."` allow variable expansion while keeping the result as a single argument.
- `${name}` clarifies variable name boundaries when concatenating text, e.g., `"${name}_backup"`; without braces, `$name_backup` refers to **a different variable**.
- Variables can contain newlines and spaces; shell variables cannot normally store NUL bytes (`\0`).

Compare:

```bash
file='final report.txt'

# One argument, even when containing spaces
printf '<%s>\n' "$file"

# Split on IFS into multiple arguments; do not use for passing filenames
printf '<%s>\n' $file
```

In the second case, Bash can split the value into two arguments `final` and `report.txt` on whitespace separators. If the data also contains `*`, filename expansion (*globbing*) may occur. **The default scripting rule is to wrap `"$variable"` in double quotes** when keeping a value as a single argument.

### 3.2. String operations do not always require external programs

```bash
filename='report.final.txt'

printf 'Character count: %s\n' "${#filename}"
printf 'Strip last extension: %s\n' "${filename%.*}"
printf 'After first dot: %s\n' "${filename#*.}"
printf 'Replace final with draft: %s\n' "${filename/final/draft}"
```

These are Bash **parameter expansions**. They manipulate strings without spawning `sed` or `cut` for simple operations. Syntaxes like `${filename%.*}` use shell pattern-matching rules; do not mistake them for *regular expressions (regex)*.

## 4. Bash: numbers are computations in arithmetic context

Bash normally stores variables as strings. However, inside an **integer arithmetic context**, you can perform math:

```bash
count=2
count=$((count + 1))
remaining=$((10 - count))

printf 'Completed: %d; remaining: %d\n' "$count" "$remaining"
```

`$((...))` is **arithmetic expansion**, supporting addition, subtraction, multiplication, integer division, modulo, and other operators. Simply assigning `count=2` does not create an immutable numeric type in the Python or C# sense.

```bash
value='7'
printf 'Add 1: %s\n' "$((value + 1))"    # 8

text='7'
printf 'Concatenate: %s\n' "${text}1"     # 71
```

### 4.1. Common pitfalls with arithmetic

| Case | What to remember |
| --- | --- |
| `7 / 2` in `$(( ))` | Integer division: result is `3`, not `3.5` |
| Leading zero numbers like `08` | Bash applies base rules; `08` can error because digit `8` is invalid in octal |
| Very large numbers | Integer arithmetic has architecture/implementation limits; overflow can occur |
| `((count++))` | Exit status is `1` if the expression evaluates to `0`, even though the increment occurred |
| Calculations requiring exact decimals | Bash is not a general floating-point arithmetic tool; use PowerShell or an appropriate program |

If an input is an unsigned decimal string with leading zeros like `08`, you can explicitly specify base 10:

```bash
raw='08'
result=$((10#$raw + 1))
printf '%s\n' "$result"  # 9
```

This example is suitable only for **validated digit strings**. Never pass arbitrary unvalidated input into arithmetic expressions; operands and variable names inside arithmetic expressions follow special evaluation rules, unlike reading a benign string.

In scripts using `set -e`, be particularly careful with the exit status of `((...))`. If the goal is simply incrementing a counter, `count=$((count + 1))` is usually more predictable than `((count++))` because the post-increment expression value can be `0`.

## 5. Bash: indexed arrays for argument lists

An **indexed array** uses integer indices starting at `0`:

```bash
steps=('build' 'test' 'deploy')

printf 'First element: %s\n' "${steps[0]}"
printf 'Second element: %s\n' "${steps[1]}"
printf 'Element count: %s\n' "${#steps[@]}"

steps+=('verify')

for step in "${steps[@]}"; do
  printf 'Step: %s\n' "$step"
done
```

`"${steps[@]}"` is the single most important syntax when **keeping exactly one argument per element**. `steps` or `"${steps[*]}"` is not a drop-in replacement for `"$@"` in all situations:

| Bash syntax | Common effect |
| --- | --- |
| `"${items[0]}"` | Retrieves element at index `0` |
| `"${items[@]}"` | Expands to **separate arguments**, preserving spaces inside each element |
| `"${items[*]}"` | Joins elements into **one string** using the first character of `IFS` |
| `"${#items[@]}"` | Number of assigned elements in the array |
| `"${!items[@]}"` | List of currently assigned indices |
| `items+=("new")` | Appends element to an indexed array |

Bash arrays can be **sparse** when elements are deleted or assigned at high indices. Thus `${#items[@]}` is the **count of assigned elements**, not necessarily the last index plus one.

### 5.1. Never concatenate an argument list into a string

```bash
target='final report.txt'
args=('--input' "$target" '--mode' 'safe')

# Illustrates argument count and each element without calling an external program
printf 'arg=<%s>\n' "${args[@]}"
```

The output has four lines: `--input`, `final report.txt`, `--mode`, `safe`. If replaced by a single string `args="--input $target --mode safe"` and invoked unquoted as `$args`, filenames with spaces get split. If quoted as `"$args"`, the entire string becomes **one single argument**. An array is the proper structure to preserve boundaries.

### 5.2. `"$@"` is the positional parameter list

In Bash functions and scripts, `"$@"` represents the arguments passed in:

```bash
show_args() {
  printf 'Argument count: %s\n' "$#"
  printf '<%s>\n' "$@"
}

show_args 'one two' 'three'
```

The argument count is `2`, and `one two` stays one argument. This is also the portable way in POSIX `sh` to forward parameter lists without indexed arrays.

## 6. Bash: associative arrays for key → value data

Bash **4.0 and newer** supports **associative arrays**, using string keys:

```bash
declare -A endpoints=(
  [development]='localhost:3000'
  [staging]='staging.example.test:8080'
  [production]='prod.example.test:443'
)

printf 'Staging environment: %s\n' "${endpoints[staging]}"
printf 'Config entries: %s\n' "${#endpoints[@]}"

for key in "${!endpoints[@]}"; do
  printf 'Key=%s; Value=%s\n' "$key" "${endpoints[$key]}"
done
```

Do not rely on iteration **order** when looping over an associative array; maps are for key lookup and do not guarantee declaration order.

Check whether a key exists using the syntax supported in modern Bash:

```bash
if [[ -v 'endpoints[staging]' ]]; then
  printf 'Staging config is present\n'
fi
```

`[[ -v 'endpoints[staging]' ]]` exists in newer Bash versions; syntax and edge-case key behavior can vary across versions. For portability, explicitly document the **required Bash version** in your script and test against the target interpreter.

**Do not confuse with indexed arrays:** `declare -a` creates an integer-indexed array; `declare -A` creates a string-keyed map. Keys `"dev"` and `"DEV"` in an associative array are distinct according to Bash key rules, even if the filesystem hosting the script is case-insensitive.

### 6.1. Check Bash version before using maps

```bash
printf 'Current Bash: %s\n' "$BASH_VERSION"
printf 'Major: %s\n' "${BASH_VERSINFO[0]}"
```

On some macOS systems, the default `/bin/bash` is still **Bash 3.2**, which **does not support `declare -A`**. If compatibility with Bash 3.2 is needed, use parallel lists with a lookup helper or choose a different data format/tool; for projects allowed to require Bash 4+, state the requirement clearly and verify the interpreter.

## 7. Bash: variable scope and environment variables do not carry array structures

Shell variables live in the Bash session. You can use `local` in functions to restrict scope and `export` to pass **string environment variables** to child processes:

```bash
name='outside function'

demonstrate_scope() {
  local name='inside function'
  printf 'Inside: %s\n' "$name"
}

demonstrate_scope
printf 'Outside: %s\n' "$name"
```

With a child program:

```bash
# Use a subshell to avoid modifying the original session's environment variables
(
  export DEMO_MODE='safe'
  bash -c 'printf "Child received DEMO_MODE=%s\n" "$DEMO_MODE"'
)
```

The child process receives the **string** value `safe`. By contrast, an array `items=(...)` or `declare -A config=(...)` **cannot be passed with its data type intact** through the OS's standard environment variable interface. If another process needs an entire list or map, define an explicit transport format such as separate arguments, JSON, or a config file.

**Note:** `local` is specific to Bash and certain similar shells, not guaranteed by POSIX `sh`. In some Bash pipeline or subshell situations, variable mutations may exist only in the child process. Lessons on shell scope must always go hand-in-hand with **process** knowledge.

## 8. PowerShell: strings are .NET objects

PowerShell also uses strings for filenames, commands, and messages, yet variables can hold **objects of many types**:

```powershell
$name = 'Lan'
$pathText = 'final report.txt'
$message = "Hello, $name"

$name.GetType().FullName     # System.String
$message
$pathText.Length
```

PowerShell quoting:

```powershell
$name = 'Lan'

'Hello $name'              # Literal: Hello $name
"Hello $name"              # Interpolated: Hello Lan
"Length: $($name.Length)"  # Subexpression for property
"${name}_report.txt"       # Variable boundary delimiting
```

PowerShell uses the backtick (`` ` ``) as its escape character within PowerShell contexts; do not copy Bash backslash rules verbatim. In PowerShell, `"${name}"` is still an interpolated string; when you need a literal `$`, use single quotes or context-appropriate escaping.

### 8.1. Data types are determined by value and casting

```powershell
$text = '12'       # String
$number = 12       # Integer

$text.GetType().Name
$number.GetType().Name

"$text + 3"                  # Just string interpolation and literal text
$number + 3                  # 15
[int]$text + 3               # 15
```

PowerShell applies type-conversion rules when operators execute. For instance, `+` with a string on the left performs string concatenation, whereas two numbers perform arithmetic addition:

```powershell
'12' + '3'   # '123'
12 + 3      # 15
```

Do not rely on implicit coercion when reading data from parameters, the environment, or files. If you need a number, validate/cast explicitly and handle invalid strings.

## 9. PowerShell: integers, decimals, and explicit types

```powershell
$count = 3
$count += 1

[int]$port = 8080
[long]$large = 3000000000
[double]$ratio = 7 / 2
[decimal]$price = 19.95

"Count=$count, Port=$port, Ratio=$ratio"
```

Unlike Bash, PowerShell natively supports decimals and multiple .NET numeric types. **The numeric type** determines value range and precision:

| Type | Typical use | Notes |
| --- | --- | --- |
| `[int]` (`Int32`) | Counters, ports, ordinary retry counts | 32-bit limit; oversized values fail to cast |
| `[long]` (`Int64`) | Large counters | 64-bit limit |
| `[double]` | General floating-point calculations | Binary floating-point has representation rounding errors |
| `[decimal]` | Values needing exact base-10 decimal precision | Has its own range and precision limits |

Decimal example:

```powershell
[decimal]$a = 0.1
[decimal]$b = 0.2
$sum = $a + $b
$sum  # 0.3
```

When parsing numbers from text with locale-dependent separators, pay attention to **culture** and parsing methods; never assume `,` or `.` means the same thing across all inputs. When values may be invalid, use `TryParse` or proper validation instead of letting the script fail on an unexpected cast.

## 10. PowerShell: arrays and typed lists

### 10.1. Basic arrays

```powershell
$steps = @('build', 'test', 'deploy')

$steps[0]       # build
$steps.Count    # 3
$steps[-1]      # deploy (last element)

foreach ($step in $steps) {
    "Step: $step"
}
```

PowerShell arrays can hold **objects of mixed types**:

```powershell
$values = @(1, 'two', $true)

foreach ($value in $values) {
    "{0} : {1}" -f $value, $value.GetType().Name
}
```

To restrict elements to strings, use a typed array:

```powershell
[string[]]$names = @('Lan', 'Mai')
$names[0]
```

### 10.2. Appending elements: distinguishing arrays from lists

```powershell
$steps = @('build', 'test')
$steps += 'deploy'
```

`+=` is convenient for short lists, yet **.NET arrays are fixed-size**; appending to an array like this typically allocates a new array. For large loops, use a generic list:

```powershell
$tasks = [System.Collections.Generic.List[string]]::new()
$tasks.Add('build')
$tasks.Add('test')
$tasks.Add('deploy')

$tasks.Count
$tasks[1]
```

`List[string]` supports flexible appending and type constraints. If a script requires portability across PowerShell versions, check the actual version with `$PSVersionTable.PSVersion`.

### 10.3. Arrays and pipelines are not like single arguments

PowerShell generally **unrolls/enumerates each collection item into the pipeline** when outputting results:

```powershell
$items = @('a', 'b')
$items | ForEach-Object { "item=$_" }
```

This is helpful for per-object processing, yet if a function genuinely intends to return **an array object**, understand pipeline enumeration rules:

```powershell
function Get-DemoArray {
    $result = @('a', 'b')
    Write-Output -NoEnumerate $result
}

$received = Get-DemoArray
$received.GetType().Name
```

In PowerShell, many statements or methods can produce **a scalar value when only one result is returned**, unless you wrap with `@(...)` to guarantee array shape:

```powershell
$names = @(
    'Lan' | Where-Object { $_.Length -gt 2 }
)

$names.Count  # 1, still an array
```

Therefore, when an API/function needs a stable list, decide **whether to stream individual items into the pipeline or return a single collection object**. This is a major difference from Bash's `"${items[@]}"`, which passes *multiple string arguments* to a program.

## 11. PowerShell: hashtables and ordered dictionaries

A **hashtable** uses `@{ key = value; ... }` syntax, ideal for configuration and key lookup:

```powershell
$settings = @{
    Environment = 'development'
    Retries     = 3
    Enabled     = $true
}

$settings['Environment']
$settings['Retries'] = 4
$settings['Timeout'] = 30

foreach ($key in $settings.Keys) {
    "{0} = {1}" -f $key, $settings[$key]
}
```

Unlike Bash associative arrays (string values), values in a PowerShell hashtable **can be numbers, Booleans, arrays, objects, or nested hashtables**:

```powershell
$config = @{
    Name    = 'demo'
    Ports   = @(8080, 8081)
    Logging = @{
        Enabled = $true
        Level   = 'info'
    }
}

$config['Ports'][0]             # 8080
$config['Logging']['Enabled']  # True
```

### 11.1. Case sensitivity and key ordering

Hashtables created with `@{}` in PowerShell are normally **case-insensitive for string keys**:

```powershell
$envMap = @{ Name = 'demo' }
$envMap['name']      # demo
```

If your data must distinguish keys `Name` and `name`, use a structure with a case-sensitive comparer instead of defaulting to `@{}`. This pertains to **key matching behavior**, distinct from filesystem filename rules.

Hashtables do not generally guarantee preserving insertion order. When display order matters, use:

```powershell
$ordered = [ordered]@{
    First  = 'build'
    Second = 'test'
    Third  = 'deploy'
}

foreach ($key in $ordered.Keys) {
    $ordered[$key]
}
```

`[ordered]@{}` creates an ordered dictionary that preserves key insertion order for predictable iteration and output. Still, if the task is simply a **sequence of execution steps**, an array/list is more direct and clearer than a map.

### 11.2. Hashtables vs. PSCustomObject

```powershell
$row = [pscustomobject]@{
    Name   = 'Lan'
    Status = 'Ready'
}

$row.Name
$row | Format-Table Name, Status
```

`PSCustomObject` is ideal when presenting **object-shaped data fields** for pipelines, tables, and exports. Hashtables excel at dynamic lookup by **key**. Do not blindly use `$map.Name` to access arbitrary keys: if a key collides with a hashtable property or method name, dot access can mislead; **`$map['Name']` is unambiguous for arbitrary keys**.

## 12. Variable scope in PowerShell

PowerShell has scopes such as `Local`, `Script`, and `Global`. Functions can create local variables:

```powershell
$name = 'outside function'

function Show-DemoScope {
    $name = 'inside function'
    "Inside: $name"
}

Show-DemoScope
"Outside: $name"
```

Normally, assigning `$name` inside a function creates/updates the variable in function scope, so the outer variable remains `outside function`. You can explicitly qualify `$script:variable` or `$global:variable` when genuinely targeting another scope; avoid overusing them since they introduce hard-to-trace side effects.

**PowerShell variables and environment variables are two separate groups:**

```powershell
$name = 'PowerShell variable only'
$name

# Read an environment variable belonging to the current PowerShell process
$env:PATH
```

An assignment such as `$env:DEMO_MODE = 'safe'` changes the environment variable of the **current PowerShell process** and is normally inherited by child processes. It does not automatically persist to the machine's permanent environment settings, nor does it alter the parent process that launched PowerShell.

If you need an example that modifies an environment variable while **restoring it afterward**, save the original value and revert in `finally`:

```powershell
$previous = [Environment]::GetEnvironmentVariable('DEMO_MODE', 'Process')
try {
    $env:DEMO_MODE = 'safe'
    "In current session: $env:DEMO_MODE"
}
finally {
    [Environment]::SetEnvironmentVariable('DEMO_MODE', $previous, 'Process')
}
```

**Note:** A script block invoked with `& { ... }` still runs in the **same PowerShell process**; setting an environment variable there can **persist after the script block finishes**. If full isolation is required, use a separate PowerShell process. While regular PowerShell variables follow scope rules, environment variables **do not automatically obey `local` scope that way**.

A PowerShell array or hashtable is not passed as an intact object into **environment variables**. Most process-boundary environment variables are **name–string pairs**. When exchanging multi-field structures with another program, use a typed serialization format such as JSON and agree on encoding/decoding rules.

## 13. POSIX `sh`: strings and positional parameters

**POSIX `sh`** may be Dash, Ash, or another shell. Bash arrays `arr=(...)`, `${arr[0]}`, and `declare -A` **are not POSIX `sh` syntax**.

```sh
name='Lan'
count=2
count=$((count + 1))

printf '%s: %s\n' "$name" "$count"
```

To hold a **parameter list**, POSIX `sh` uses positional parameters:

```sh
set -- 'report one.txt' 'report two.txt' 'summary.txt'

printf 'Argument count: %s\n' "$#"
for file in "$@"; do
  printf 'File=<%s>\n' "$file"
done
```

`"$@"` preserves element boundaries, including names containing spaces. However, positional parameters **are not a map structure** and do not support string-key lookups. For complex data, use a clearly formatted file or hand processing off to an appropriate tool/language rather than trying to emulate hashtables by joining and splitting strings.

In POSIX `sh`, arithmetic is specified for signed integers; exact ranges and edge behaviors can vary by shell. If a script uses Bash-only features, declare the Bash interpreter rather than using `#!/bin/sh`.

## 14. CMD: string variables and integer math via `set /a`

CMD uses environment variables with `%name%` syntax; it lacks native arrays or maps like Bash and PowerShell:

```bat
@echo off
setlocal
set "name=Lan"
set "count=2"
set /a count=count+1 >nul

echo Name=%name%
echo Count=%count%
endlocal
```

`set "name=value"` is the standard idiom to avoid accidentally appending trailing spaces to the value. `set /a` performs **integer** arithmetic per CMD rules.

### 14.1. Common mistake reading variables inside CMD parenthesized blocks

```bat
@echo off
setlocal EnableDelayedExpansion
set "count=0"

for /L %%i in (1,1,3) do (
    set /a count+=1 >nul
    echo old=%count% new=!count!
)

endlocal
```

Inside the `for (...)` block, `%count%` is expanded **when CMD parses the entire block**, printing the initial value. With **delayed expansion** enabled, `!count!` reads the updated value during each iteration. `%%i` is for **batch files**; interactive CMD uses `%i`.

Delayed expansion can alter data strings containing `!`. When handling paths, passwords, or arbitrary strings, design input handling carefully rather than enabling delayed expansion indiscriminately.

CMD can simulate an array by setting variables `item[0]`, `item[1]` and looking up dynamic names, but the syntax is complex, error-prone around quoting/expansion, and **not a true array**. For tasks involving structured data, PowerShell or a dedicated program is far easier to maintain.

## 15. Structure selection table by use case

| Practical need | Bash | PowerShell | Reason |
| --- | --- | --- | --- |
| Single filename or path | String `path='...'`, used as `"$path"` | String `$path = '...'`, with `-LiteralPath` where applicable | Protects spaces and special characters |
| Small counter | `count=$((count + 1))` | `[int]$count`, `$count++` | Controls arithmetic and command status |
| Ratios/decimals | Call an appropriate calculation tool | `[double]` or `[decimal]` | Bash lacks general floating-point arithmetic |
| CLI argument list | Indexed array + `"${args[@]}"` | Array/list + separate argument passing | Preserves boundaries between arguments |
| Config lookup by name | `declare -A` (Bash 4+) | `@{}` or .NET dictionary | Fast key-based lookup |
| Ordered steps | Indexed array | Array/list, or `[ordered]@{}` when an ordered map is needed | Execution order matters |
| Sharing config with another process | String environment variables, files, JSON | String environment variables, JSON, arguments | Process boundaries do not carry native arrays/maps |
| Script must run in POSIX `sh` | Positional parameters `"$@"` | Not applicable | Avoids Bash-only syntax |

A good design habit is to **choose the data structure based on how it will be consumed later**, not out of quick-typing habit. If you need an argument list, use an array; if you need `key → value` lookups, use a map; if a child process just needs a config flag, use a clearly defined environment string.

## 16. Common errors and how to diagnose them

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Bash reports `syntax error near unexpected token '('` on `items=(...)` | Running the script with `sh`, which lacks Bash arrays | Run with Bash and set the right interpreter, or rewrite in POSIX `sh` |
| Bash reports `declare: -A: invalid option` | Older Bash, commonly Bash 3.2 | Check `$BASH_VERSION`; require Bash 4+ if associative arrays are needed |
| Filename `final report.txt` splits into multiple arguments | Unquoted variable or array expansion | Use `"$file"` or `"${files[@]}"` |
| `08` triggers a Bash arithmetic error | Leading-zero number parsed in octal base | Validate input and explicitly specify base 10 |
| PowerShell array after pipeline has unexpected type/length | PowerShell unrolls collections and can unwrap single-item results | Wrap with `@(...)` or explicitly control pipeline enumeration |
| PowerShell `+=` on an array is slow in large loops | Reallocates a new array repeatedly | Use generic `List[T]` |
| PowerShell hashtable treats `Name` and `name` as the same key | `@{}` uses case-insensitive string key matching by default | Choose a case-sensitive comparer when needed |
| CMD prints old numbers inside a `for` loop | `%var%` expands when the block is parsed | Use delayed expansion carefully |
| Array/map variable missing in child process | Environment variables do not carry structured types automatically | Pass arguments, files, or JSON per an explicit contract |
| PowerShell `$env:NAME` persists after a script block call | Environment variables belong to the process and do not roll back with local scope | Explicitly restore the old value or run in a separate process |

### 16.1. Quick inspection commands

**Bash:**

```bash
printf 'Bash: %s\n' "$BASH_VERSION"
declare -p name 2>/dev/null
declare -p items 2>/dev/null
```

`declare -p` displays how Bash declared a variable if it exists; output can contain sensitive data, so run it only on test variables and avoid dumping environment variables wholesale in shared logs.

**PowerShell:**

```powershell
$PSVersionTable.PSVersion
Get-Variable -Name name -ErrorAction SilentlyContinue |
    Select-Object Name, Value
```

For object-valued variables, `$value.GetType().FullName` can be used when the variable is **not `$null`**. To inspect structure details, use `Get-Member`, while avoiding printing sensitive values directly to logs.

## 17. Guided practice exercises

### Exercise 1 — Choosing string vs. indexed array in Bash

A script needs to invoke a tool with three arguments: `--output`, filename `final report.txt`, and `--force`. Choose a structure that **keeps exactly three arguments**.

```bash
args=('--output' 'final report.txt' '--force')
printf '<%s>\n' "${args[@]}"
```

**Answer:** Indexed array. Use `"${args[@]}"` when invoking the real program rather than joining all parameters into one string and hoping the shell splits them accurately.

### Exercise 2 — Arithmetic vs. string concatenation

```bash
value=4
printf '%s\n' "${value}2"
printf '%s\n' "$((value + 2))"
```

**Question:** What are the two results? **Answer:** `42` (string concatenation) and `6` (integer addition).

### Exercise 3 — Mixed-type key lookups in PowerShell

```powershell
$data = @{
    Owner   = 'Lan'
    Retries = 3
    Enabled = $true
}

$data['owner']
$data['Retries'].GetType().Name
```

**Question:** What are the expected results? **Answer:** Accessing `owner` normally returns `Lan` even though the key was declared `Owner`, because default hashtables are case-insensitive for string keys. The value of `Retries` has integer type (`Int32`) rather than being forced into a string.

### Exercise 4 — Spotting the environment boundary

In Bash:

```bash
items=('a' 'b')
export DEMO_LABEL='example'
```

**Question:** Does a child process automatically receive the `items` array with two elements? Does it receive `DEMO_LABEL`?

**Answer:** There is no default mechanism to export an indexed array intact through environment variables. A normal child process receives the string environment variable `DEMO_LABEL=example`. If it needs a list, pass separate arguments or serialize in a shared format.

### Exercise 5 — Comparing `sh` and Bash

A script contains:

```sh
#!/bin/sh
steps=('build' 'test')
```

**Question:** Why might this run on Bash yet fail on a machine using `dash` for `/bin/sh`?

**Answer:** The `(...)` syntax for initializing an indexed array is a Bash feature, not part of POSIX `sh` syntax. You can move the list to positional parameters:

```sh
set -- 'build' 'test'
for step in "$@"; do
  printf '%s\n' "$step"
done
```

Or switch the interpreter to Bash if project requirements allow.

### Exercise 6 — Variable state inside a PowerShell function

```powershell
$count = 1
function Show-Demo {
    $count = 9
    "Inside function: $count"
}

Show-Demo
"Outside function: $count"
```

**Question:** Does `$count` outside necessarily become `9`? **Answer:** No. Under normal conditions, an assignment inside a function modifies the variable in function scope; the outer variable stays `1`. The outer scope changes only if you explicitly use a scope modifier.

## 18. Key takeaways

- **Bash:** Scalars are strings; integer arithmetic uses `$(())`; indexed arrays store index-based lists; associative arrays store key–value pairs and require **Bash 4+**. When passing items as arguments, use `"$var"` and `"${array[@]}"`.
- **PowerShell:** Variables can hold objects of many types, including decimals, typed arrays, generic lists, hashtables, and ordered dictionaries. Data passing through pipelines follows specific enumeration rules.
- **POSIX `sh` and CMD:** Provide strings and limited arithmetic, without equivalent native arrays/maps; choose suitable data-passing approaches rather than forcing Bash or PowerShell syntax.
- **Environment variables** are an interface for passing **strings** to child processes. Arrays and maps do not preserve their structure across process boundaries automatically.
- Pick the structure for the job: **strings for single values, numbers for math, arrays for ordered lists, maps for key lookups**; check versions and scopes before putting scripts into automation.
