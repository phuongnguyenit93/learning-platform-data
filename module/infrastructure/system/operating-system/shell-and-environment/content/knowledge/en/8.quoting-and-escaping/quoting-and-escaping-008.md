# Empty Strings and Nonexistent Arguments

The two invocations `tool ""` and `tool` look almost identical, yet they **do not pass the same argument list**. The first call normally sends **one argument that is a 0-character string**; the second call sends **zero arguments**. For programs that need to distinguish "the user intentionally supplied an empty value" from "the user did not supply a value," this difference directly affects configuration handling, parameter validation, and automation.

In the **Quoting and Characters** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson guides you through distinguishing empty strings, unset values, nonexistent arguments, and whitespace-only strings. The practical examples use Bash, POSIX `sh`, PowerShell, and CMD, emphasizing how **quoting and escaping** determine whether an argument is passed at all.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **no argument**, **one empty argument**, **one whitespace-only argument**, and **an unset variable**.
- Use `"$var"`, `"$@"`, arrays, and parameter expansion operators in Bash without losing empty arguments.
- Distinguish **unset** from **empty** in Bash, including when `set -u` is enabled.
- Check parameter presence in PowerShell with `$PSBoundParameters` and distinguish `''`, `$null`, and an omitted parameter.
- Understand limitations when passing empty strings to **native programs** from different PowerShell versions or from CMD.
- Design scripts that do not confuse valid empty values with missing-parameter errors, and do not expose or corrupt data due to bad quoting.

## 2. Four Commonly Confused States

Suppose the program `tool` accepts a configuration name as its first parameter. Distinguish:

| Command or Value | Intended Meaning | Typical Argument Count |
| --- | --- | --- |
| `tool` | No argument supplied | `0` |
| `tool ""` | One empty string supplied | `1`, length `0` |
| `tool " "` | One space supplied | `1`, length `1` |
| `tool "a b"` | One argument containing a space supplied | `1`, length `3` |

The two `""` characters in the command are **quoting syntax**: they tell the shell there is a valid word/argument even though its content has zero characters. Those quote characters themselves are **not data** received by the final program in Bash's standard argument-passing mechanism.

```text
Shell invocation                      Argument list received by program

tool                        ────────► []
tool ""                     ────────► [""]
tool " "                    ────────► [" "]
tool "x" "" "y"              ────────► ["x", "", "y"]
```

**Distinguish three concepts:**

1. **Nonexistent argument:** there is no element at that position in the argument list.
2. **Empty string:** an element exists, but its length is `0`.
3. **Unset variable:** the variable name has no value in the current scope; how expanding that variable translates into arguments depends on the shell and quoting.

An application may treat all three as equivalent under its business logic, yet that is **the application's decision**, not something forced by the shell.

## 3. Bash: Inspecting Argument Count and Content

To observe the argument list **without installing external tools**, define a Bash function:

```bash
show_args() {
  printf 'Số đối số: %d\n' "$#"

  local index=0
  local arg
  for arg in "$@"; do
    index=$((index + 1))
    printf '  [%d] độ dài=%d, giá trị=<%s>\n' \
      "$index" "${#arg}" "$arg"
  done
}

show_args
show_args ""
show_args " "
show_args "đầu" "" "cuối"
```

Key output:

```text
Số đối số: 0

Số đối số: 1
  [1] độ dài=0, giá trị=<>

Số đối số: 1
  [1] độ dài=1, giá trị=< >

Số đối số: 3
  [1] độ dài=3, giá trị=<đầu>
  [2] độ dài=0, giá trị=<>
  [3] độ dài=4, giá trị=<cuối>
```

`$#` is the number of arguments passed to the function; `"$@"` expands to **one separate argument per present parameter**, including empty parameters. If no parameters are present, `"$@"` expands to **0 arguments**, not one empty string.

**Note on character counts:** lengths `đầu = 3` and `cuối = 4` in the example assume Bash is running with an appropriate Unicode/UTF-8 locale. When `LC_ALL=C` or another locale is active, `${#arg}` can count differently for multi-byte Unicode characters. The key point of the lesson is the **argument count** and the fact that an empty element has length `0`.

### 3.1. Both `""` and `''` in Bash produce one empty argument

```bash
show_args ""
show_args ''

# A space inside quotes is NOT an empty string
show_args " "
```

In the first two calls, the shell strips the quoting syntax while **preserving the presence of an empty word**. Single and double quotes differ when expansion characters such as `$` appear inside, yet both `''` and `""` represent an empty string.

Example with escape character:

```bash
value='abc'
show_args '$value'   # 6-character content: $value
show_args "$value"   # Content abc
show_args "\$value"  # Content $value
```

A backslash before `$` inside double quotes stops Bash from expanding the variable. Do not assume `\` follows the same rule in PowerShell or CMD.

## 4. Bash: Why Can an Empty Variable Produce 0 or 1 Argument?

```bash
empty=''

show_args "$empty"  # 1 argument, empty string
show_args $empty    # 0 arguments
show_args ""        # 1 argument, empty string
```

When `$empty` is **unquoted**, in an ordinary command invocation, the empty expansion can be dropped during word/argument creation (*word splitting/field removal*). When using `"$empty"`, Bash preserves **one argument**, even for an empty value.

An unset variable behaves similarly when Bash does not have error-on-unset mode enabled:

```bash
unset missing

show_args "$missing"  # Normally: 1 empty argument
show_args $missing    # Normally: 0 arguments
```

**Do not conflate the two states:** `empty=''` means the variable **is set** to an empty string; `unset missing` means the variable **is not set**. They may produce the same result after an expansion, yet they do not share the same configuration meaning.

### 4.1. A word with a non-empty part still exists

```bash
empty=''
show_args "prefix${empty}suffix"  # One argument: prefixsuffix
show_args prefix${empty}suffix    # Can also be one argument: prefixsuffix
```

Expanding an empty variable **does not delete the entire word** if that word contains other characters. However, for arbitrary data with spaces or wildcards, unquoted syntax can still trigger word splitting or globbing. Quote when you want to preserve argument boundaries.

### 4.2. Whitespace-only is not an empty value

```bash
space=' '
show_args "$space"    # 1 argument containing one space
show_args $space      # Can become 0 arguments due to word splitting
show_args "  "        # 1 argument containing two spaces
```

For path parameters, CLI options, CSV lines, or configuration fields, **length 0** and **one or more spaces** can carry different meanings. Do not arbitrarily `trim` data if the program contract requires keeping it intact.

## 5. Bash: `"$@"`, `"$*"`, and Empty Arrays

When writing scripts that accept multiple parameters, the biggest difference lies between `"$@"` and `"$*"`:

```bash
(
  set -- "đầu" "" "cuối"

  show_args "$@"  # 3 arguments, preserves empty element in the middle
  show_args "$*"  # 1 argument, joins all elements
)
```

In Bash, `"$*"` joins positional parameters into **one string**, typically using the first character of `IFS` as the separator. It destroys the original list structure, so **never use `"$*"` to forward arguments intact**.

Two boundary examples:

```bash
(
  set --
  show_args "$@"  # 0 arguments

  set -- ""
  show_args "$@"  # 1 empty argument
)
```

This is a strong check to distinguish **no elements** from **one element with an empty value**.

### 5.1. Bash arrays must also preserve empty elements

```bash
values=('alpha' '' 'omega')
show_args "${values[@]}"  # 3 arguments

values=()
show_args "${values[@]}"  # 0 arguments
```

`"${values[@]}"` preserves the element count and each element's content. This is the right way to pass parameter lists, including filenames containing spaces and intentional empty fields.

```bash
file='báo cáo cuối.txt'
args=('--output' "$file" '--label' '')
show_args "${args[@]}"
```

The output has **4 arguments**, with the last argument being an empty string. If you serialize an array into one long string and let the shell split it, you cannot reliably recover boundaries and empty elements.

**Note:** `values=(...)` examples use **Bash** syntax, not POSIX `sh`. Software needing POSIX compatibility should use positional parameters and `"$@"`.

## 6. Bash: Is a Parameter "Absent" or "Present but Empty"?

Suppose a function takes an optional first argument. Do not rely solely on `-z "$1"` to test whether it **was passed**: that check normally only asks whether the expanded string has length 0.

**Approach 1: check argument count**

```bash
inspect_first() {
  if (( $# == 0 )); then
    printf 'Không truyền đối số thứ nhất\n'
  elif [[ -z $1 ]]; then
    printf 'Đã truyền đối số thứ nhất, nhưng là chuỗi rỗng\n'
  else
    printf 'Đối số thứ nhất: <%s>\n' "$1"
  fi
}

inspect_first
inspect_first ""
inspect_first " "
inspect_first "hello"
```

`$#` tells whether any argument was supplied. The `[[ -z $1 ]]` condition is evaluated only **after** confirming at least one argument exists. In Bash, `-z` only tests for **zero string length**; `" "` is not empty.

**Approach 2: use parameter expansion to test presence**

```bash
inspect_presence() {
  if [[ -n ${1+x} ]]; then
    printf 'Có đối số thứ nhất (có thể rỗng)\n'
  else
    printf 'Không có đối số thứ nhất\n'
  fi
}

inspect_presence
inspect_presence ""
```

`${1+x}` returns `x` if positional parameter 1 **is set**, even when it holds an empty string; if the parameter is absent, the result is empty. This is a useful technique to separate **presence** from **value**.

### 6.1. Unset variable vs. set but empty variable

```bash
unset config
printf 'config có được đặt? <%s>\n' "${config+x}"    # <>

config=''
printf 'config có được đặt? <%s>\n' "${config+x}"    # <x>
printf 'Độ dài config: %d\n' "${#config}"             # 0
```

In modern Bash, `[[ -v config ]]` also checks whether a variable is set. Do not use `[[ -z $config ]]` to conclude definitively that a variable does not exist, because an empty variable also satisfies it.

## 7. Bash: Default Value `-` Differs from `:-`

Parameter expansions allow intentional handling of **unset** and **empty** states:

| Syntax | When variable is **unset** | When variable is set to `''` | When variable has a value |
| --- | --- | --- | --- |
| `${v-default}` | Uses `default` | Keeps `''` | Keeps value |
| `${v:-default}` | Uses `default` | Uses `default` | Keeps value |
| `${v+x}` | `''` | `x` | `x` |
| `${v:+x}` | `''` | `''` | `x` |
| `${v:=default}` | Assigns and uses `default` | Assigns and uses `default` | Keeps value |
| `${v:?message}` | Reports error | Reports error | Keeps value |

Practice:

```bash
unset label
printf 'Unset / - : <%s>\n' "${label-mặc_định}"
printf 'Unset / :-: <%s>\n' "${label:-mặc_định}"

label=''
printf 'Empty / - : <%s>\n' "${label-mặc_định}"
printf 'Empty / :-: <%s>\n' "${label:-mặc_định}"
```

Output after `label=''`: `${label-mặc_định}` produces an **empty string**, whereas `${label:-mặc_định}` produces `mặc_định`.

This is an important distinction in configuration design:

- An **absent** variable can mean "use the default setting."
- A **present but empty** variable can mean "intentionally disable the option."
- If you use `:-` in the second case, you will accidentally **override the user's intent** with the default value.

### 7.1. Be careful with `set -u`

```bash
(
  set -u
  unset missing

  # Use a controlled fallback value:
  printf '<%s>\n' "${missing-}"

  # Check positional parameter without reading $1 directly:
  set --
  printf 'Có arg1? <%s>\n' "${1+x}"
)
```

With `set -u` (`nounset`), directly reading an unset variable like `"$missing"` or `"$1"` when no argument exists **can cause Bash to error and exit the script**. Forms like `${missing-}` and `${1+x}` inspect safely without invalid access.

The example uses `(...)` to enable `set -u` **only inside a test subshell**, avoiding altering the working terminal's behavior after running the example.

`"$@"` remains safe for forwarding positional parameters when **no arguments exist**; it expands to 0 arguments. When enabling `set -u` in production scripts, check required variables upfront and provide clear error messages.

## 8. POSIX `sh`: Preserving Empty Arguments When Forwarding

POSIX `sh` lacks Bash-style indexed arrays, yet supports positional parameters and `"$@"`:

```sh
show_posix_args() {
  printf 'Số đối số: %s\n' "$#"
  index=0
  for value in "$@"; do
    index=$((index + 1))
    printf '[%s] <%s>\n' "$index" "$value"
  done
}

show_posix_args
show_posix_args ''
show_posix_args 'a' '' 'b'
```

If a function or script accepts a variable number of arguments, forward with:

```sh
# Pass each argument as a separate component
some_command "$@"
```

`some_command` is only an illustrative name and must be replaced by a real command. Do not use `$*` or **unquoted** `$@` when you need to preserve every empty element and space. In POSIX `sh`, the presence check `${1+x}` is also useful when handling an optional first parameter.

## 9. Command Substitution: A Command Can Print Nothing Yet the Argument Still Exists

In Bash, `$(...)` executes the inner command and substitutes its **stdout**:

```bash
show_args "$(printf '')"   # 1 empty argument
show_args $(printf '')     # Usually 0 arguments
```

This follows the exact same rule as empty variables: **quoting** determines whether an empty result remains an argument.

```bash
value="$(printf 'abc\n\n')"
show_args "$value"
```

Bash strips **trailing** newline characters from command substitution output, so the example above receives `abc`, not `abc` with two newlines. If data must preserve every byte, **do not use command substitution as a channel for binary data**: shell variables cannot hold NUL bytes.

For filenames containing spaces, newlines, or unusual characters, do not build lists with `files=$(find ...)` and split the string. Use a tool-safe delimiter protocol (such as NUL-delimited data with supporting utilities) and an appropriate reader, or process each file directly.

## 10. PowerShell: `''`, `$null`, and Omitted Parameters

In PowerShell, `''` is **an empty string object**, while `$null` indicates no value. **Not passing a parameter** is yet another state: a parameter may be unbound or using its default value.

```powershell
$empty = ''
$nothing = $null
$space = ' '

$empty.Length                  # 0
$null -eq $nothing             # True
$empty -eq ''                   # True
$space.Length                  # 1
[string]::IsNullOrEmpty($empty)   # True
[string]::IsNullOrEmpty($nothing) # True
```

`[string]::IsNullOrEmpty(...)` intentionally **treats** `$null` and `''` identically. That is appropriate when the check is simply "has no content," yet **insufficient** to tell whether a parameter was supplied by the user.

### 10.1. Observing undeclared arguments in a function

```powershell
function Show-Args {
    "Số đối số: $($args.Count)"

    for ($i = 0; $i -lt $args.Count; $i++) {
        $value = $args[$i]
        if ($null -eq $value) {
            "  [$($i + 1)] <NULL>"
        }
        else {
            "  [$($i + 1)] độ dài=$($value.ToString().Length), giá trị=<$value>"
        }
    }
}

Show-Args
Show-Args ''
Show-Args ' '
Show-Args 'đầu' '' 'cuối'
```

In this example, `$args` is an **automatic variable** containing positional arguments **not bound to declared parameters**. Because the function does not declare `param(...)`, it can use `$args` to demonstrate argument count and empty values.

Once a function declares **named parameters**, do not use `$args.Count` to deduce how many parameters were passed; values bound to declared parameters do not necessarily appear in `$args`.

### 10.2. Checking whether a parameter was passed via `$PSBoundParameters`

```powershell
function Inspect-Value {
    param([AllowNull()][object]$Value)

    if (-not $PSBoundParameters.ContainsKey('Value')) {
        'Không truyền parameter Value'
    }
    elseif ($null -eq $Value) {
        'Đã truyền Value, giá trị là $null'
    }
    elseif ($Value -is [string] -and $Value.Length -eq 0) {
        'Đã truyền Value, giá trị là chuỗi rỗng'
    }
    else {
        "Đã truyền Value: <$Value>"
    }
}

Inspect-Value
Inspect-Value -Value ''
Inspect-Value -Value $null
Inspect-Value -Value ' '
```

`$PSBoundParameters.ContainsKey('Value')` answers whether **the caller bound this parameter**. Only afterward do you check `$null` or string length. This technique is also helpful when a function has a default value: **a variable's current value does not prove the user supplied the parameter**.

For a parameter typed as `[string]`, PowerShell may perform **type conversion during binding** (for example, an `$null` object is not identical to a primitive in every context). The example uses `[object]` to distinguish the states clearly. With mandatory parameters or validation attributes, the shell can also reject empty strings before function code runs; design validation rules per your API requirements.

### 10.3. Whitespace is not empty

```powershell
$blank = '   '
[string]::IsNullOrEmpty($blank)      # False
[string]::IsNullOrWhiteSpace($blank) # True
```

`IsNullOrWhiteSpace` fits when you want to treat whitespace-only strings as having no content. If whitespace is valid data, using this check erases the distinction between an empty field and a field containing spaces.

## 11. PowerShell: Empty Arrays and Passing Arguments via Splatting

```powershell
$noArguments = @()
$threeArguments = @('đầu', '', 'cuối')

Show-Args @noArguments     # Passes zero elements
Show-Args @threeArguments  # Three elements, including the empty string
```

`@name` in the call position above is **splatting**: PowerShell unpacks array elements as separate arguments to the command. This is preferable when you want to keep list structure rather than concatenating an entire command into one text string.

In pipelines, there is another distinction: an **empty array** normally emits zero items, whereas `''` is **one empty string value**. If a function/command needs **a collection as a single object** instead of enumerating each item, account for how PowerShell handles output and return/pass appropriately (such as `Write-Output -NoEnumerate` when suitable).

**Do not equate PowerShell functions with native programs.** Binding and passing parameters to `.exe` or external programs varies by version.

### 11.1. Passing empty strings to native programs on Windows

In PowerShell 7.3 and newer, native argument passing was improved to preserve **empty string arguments** under supported modes. Modes are controlled via `$PSNativeCommandArgumentPassing` (such as `Standard`, `Windows`, `Legacy`).

Windows PowerShell 5.1 and `Legacy` mode have older native argument/quoting rules under which **an empty argument may not reach the target program as you expect**. Under `Windows` mode in modern PowerShell, certain file types invoked through compatibility handling—such as `.cmd` and `.bat`—can still use legacy passing.

To test in practice when Python is installed:

```powershell
# Python is only an optional test tool; skip if not installed.
python -c 'import sys; print(repr(sys.argv[1:]))' '' 'x'
```

Ideally the output is `['', 'x']`: two arguments, with the first element empty. If the result differs, check your PowerShell version, `Get-Command python`, native argument passing mode, and how Python is invoked on the machine. **Do not extrapolate from calling a PowerShell function to calling arbitrary native executables.**

In PowerShell 7.3+, you can inspect the configuration variable:

```powershell
$PSVersionTable.PSVersion
Get-Variable -Name PSNativeCommandArgumentPassing -ErrorAction SilentlyContinue
```

On Windows PowerShell 5.1, the second configuration variable may not exist. When empty-argument accuracy matters in cross-platform automation, **test argv directly inside the target program**.

## 12. CMD: `%1` Differs from `%~1`, Yet Quoting Has Limits

Inside a `.cmd` or `.bat` batch file, `%1` is the textual representation of the first argument; `%~1` strips one layer of surrounding quotes if present.

Example test file named `show-arg.cmd`:

```bat
@echo off
setlocal
echo Raw argument 1 = [%1]
echo Unquoted arg 1 = [%~1]
if "%~1"=="" echo Argument 1 is missing or empty
endlocal
```

Call from interactive CMD:

```bat
show-arg.cmd
show-arg.cmd ""
show-arg.cmd " "
```

Observations:

| Invocation | `%1` in batch | `%~1` in batch |
| --- | --- | --- |
| No argument passed | Empty string | Empty string |
| Passed `""` | Usually retains quotes `""` | Empty string |
| Passed `" "` | Usually `" "` | One space |

Therefore, `if "%~1"==""` **merges the no-argument case and the empty-argument case**. If a program needs to tell them apart, inspect the raw argument, invocation syntax, and the program's own parser rules; do not try to turn `%~1` into a presence test.

**Important CMD note:** `%1` and `%~1` are **batch** syntax, not how every `.exe` program reads arguments. Windows passes a **command-line string** to a native program; the program's runtime parses it into an argument list under its own rules. Escaping/quoting can differ across CMD, PowerShell, and the target library.

In CMD, `set "NAME="` normally **deletes** the environment variable `NAME`, rather than representing a set environment variable with an empty string as Bash's `export NAME=''` does. Do not use CMD's environment variable syntax to infer how many arguments a program receives.

## 13. Common Mistakes When Handling Optional Parameters

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Bash sees `argc=0` despite wanting to send an empty string | Unquoted `$empty` expansion | Use `"$empty"` when one empty argument is needed |
| Bash drops empty elements from the middle of a list | Joining array to string or using `"$*"` | Use `"${array[@]}"` or `"$@"` |
| Bash throws unbound variable error | `set -u` and reading nonexistent variable/`$1` | Check `$#`, `${1+x}`, `${name-}` before reading |
| Empty config value gets replaced by default | Using `${v:-default}` when empty has its own meaning | Use `${v-default}` if default applies only when unset |
| Script treats `" "` as empty | Auto-trimming/normalizing before validation | Clarify whether whitespace is valid |
| PowerShell does not distinguish `$null` and `''` | Using `IsNullOrEmpty` everywhere | Check `$null` and length separately when needed |
| PowerShell function cannot tell if parameter was passed | Inferring from variable value or `$args.Count` | Use `$PSBoundParameters.ContainsKey(...)` |
| Empty PowerShell array produces no pipeline output | Collection is enumerated as 0 items | Distinguish a collection object from its elements |
| PowerShell calling `.exe` drops empty arguments | Legacy native argument rules or Legacy mode | Check version, mode, and argv at the target program |
| CMD merges `""` with omitted argument | `%~1` strips quotes | Inspect raw `%1` and the application's parsing contract |

### 13.1. Do not substitute fake arguments for empty strings without a contract

Some scripts "fix" bugs by replacing `''` with a hyphen `-`, a space `" "`, or the string `NONE`. This is safe only if the target program **explicitly documents** that convention. Otherwise it corrupts data: for example, an empty path might mean "no file selected," whereas `" "` is a filename containing a space.

Ideally, an application has an explicit contract: what **omitted option** means, what **option with empty value** means, and whether **whitespace values** are accepted.

## 14. Designing Parameter-Receiving Functions Safely

In Bash, a function can handle all three states intentionally:

```bash
process_label() {
  if (( $# == 0 )); then
    printf 'Dùng nhãn mặc định\n'
    return 0
  fi

  if [[ -z $1 ]]; then
    printf 'Đã truyền nhãn rỗng: cố ý không có nhãn\n'
    return 0
  fi

  printf 'Nhãn được chọn: <%s>\n' "$1"
}

process_label
process_label ''
process_label 'alpha'
```

The check order is deliberate: **presence** first, then **value**. The function does not have to guess the argument count from reading an empty string.

In PowerShell, use named parameters to express the same contract:

```powershell
function Set-DemoLabel {
    param([AllowNull()][object]$Label)

    if (-not $PSBoundParameters.ContainsKey('Label')) {
        'Dùng nhãn mặc định'
    }
    elseif ($null -eq $Label) {
        'Đã truyền null: xử lý theo hợp đồng'
    }
    elseif ($Label -is [string] -and $Label.Length -eq 0) {
        'Đã truyền nhãn rỗng: cố ý không có nhãn'
    }
    else {
        "Nhãn được chọn: <$Label>"
    }
}

Set-DemoLabel
Set-DemoLabel -Label ''
Set-DemoLabel -Label 'alpha'
```

This illustrates API design, not a universal rule that "empty label = disable label" for all apps. For parameters with stricter type checks, add validation as needed and write tests for edge cases.

## 15. Exercises with Solutions

### Exercise 1 — Predict `argc` in Bash

```bash
value=''
show_args
show_args "$value"
show_args $value
```

**Question:** How many arguments do the three calls receive?

**Answer:** **0, 1, 0**, respectively. Double quotes keep one empty argument; unquoted expansion can be removed from the list.

### Exercise 2 — Preserving an empty element in the middle of a list

```bash
set -- 'A' '' 'C'
show_args "$@"
show_args "$*"
```

**Question:** How do the two calls differ?

**Answer:** `"$@"` passes **3 arguments**, including an empty argument in the middle. `"$*"` passes **1 argument** containing the elements joined by `IFS`; original list boundaries are no longer preserved.

### Exercise 3 — Unset vs. empty configuration

```bash
unset mode
printf '<%s>\n' "${mode-default}"
mode=''
printf '<%s>\n' "${mode-default}"
printf '<%s>\n' "${mode:-default}"
```

**Answer:** Prints `<default>`, then `<>`, finally `<default>`. `${mode-default}` chooses the default only when `mode` is unset; `${mode:-default}` also chooses the default when `mode` is empty.

### Exercise 4 — Was the PowerShell parameter bound?

```powershell
function Check-Demo {
    param([AllowNull()][object]$Value)
    $PSBoundParameters.ContainsKey('Value')
}

Check-Demo
Check-Demo -Value ''
Check-Demo -Value $null
```

**Answer:** Results are `False`, `True`, `True`, respectively. `ContainsKey` checks whether the parameter was **supplied**, not whether its content is empty or `$null`.

### Exercise 5 — Is a single space considered empty?

**Bash:**

```bash
show_args ' '
```

**PowerShell:**

```powershell
' '.Length
[string]::IsNullOrWhiteSpace(' ')
```

**Answer:** Bash passes one argument of length **1**. PowerShell likewise sees length **1**, even though `IsNullOrWhiteSpace` returns `True`. "Has no meaningful content" under whitespace rules differs from "zero-length string."

### Exercise 6 — Checking empty arguments in a native program

A Python program is called from PowerShell:

```powershell
python -c 'import sys; print(repr(sys.argv[1:]))' '' 'test'
```

**Question:** Why might some environments return `['test']` instead of `['', 'test']`?

**Answer:** Some older PowerShell versions/modes have native argument-passing rules that drop empty strings. Check the PowerShell version, native argument passing mode, how the program is resolved via `PATH`, and the actual argv list on the target side. If Python is not installed, do not install it solely for this exercise; test with any available program capable of printing argument counts.

### Exercise 7 — Batch files and `%~1`

A `.cmd` file uses:

```bat
if "%~1"=="" echo Khong co noi dung
```

**Question:** Is this conditional sufficient to distinguish passing no argument from passing `""`?

**Answer:** No. `%~1` strips surrounding quotes, so it can be empty in both cases. To distinguish them, also inspect how `%1` is represented and the batch/program parsing contract, without relying solely on `%~1`.

## 16. Takeaways

- **No argument** and **one empty argument** are two distinct states. Quoting with `""` or `''` in Bash preserves the presence of a 0-length argument.
- **Bash:** `"$var"` keeps one argument even if the variable is empty, whereas unquoted `$var` can disappear; `"$@"` and `"${array[@]}"` preserve element counts and empty arguments.
- **Unset differs from empty.** Use `$#`, `${1+x}`, `${v-default}`, and `${v:-default}` appropriately; with `set -u`, do not read unset variables or positional parameters directly.
- **PowerShell:** Distinguish `''`, `$null`, and unbound parameters using `$PSBoundParameters`. Native programs may receive empty arguments differently depending on version and argument-passing mode.
- **CMD:** `%~1` can erase the distinction between missing arguments and `""` arguments; Windows command-line parsing also depends on the target program.
- **When automating**, verify argument counts and values at the target program itself; never arbitrarily replace `''` with spaces or dummy strings, and never re-evaluate input data as shell commands.
