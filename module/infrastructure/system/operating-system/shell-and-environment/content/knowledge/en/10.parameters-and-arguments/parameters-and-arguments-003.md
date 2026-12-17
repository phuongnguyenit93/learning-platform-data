# Preserving Argument Boundaries with Arrays

## 1. Why Is an Argument List Different from a Command String?

Suppose you need to invoke a tool with three values: the `--output` option, the path `./kết quả cuối.txt`, and the filename `báo cáo tháng 12.txt`. If you concatenate everything into the string `tool --output ./kết quả cuối.txt báo cáo tháng 12.txt` and let the shell split it again on spaces, the tool may receive **several wrong arguments**. If the input contains `*`, newlines, quotes, or shell control characters, the risk is even greater.

The robust approach is to keep **each argument as a separate element from start to finish**, rather than holding the entire invocation as a single string waiting to be re-parsed. Bash has arrays and the `"$@"` positional parameter syntax; PowerShell has arrays and *splatting*; many process-spawning APIs such as Python's `subprocess.run([...])` accept an argument list.

This lesson belongs to the **Parameters and Arguments** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. This technique connects directly to quoting, paths, environment variables, pipelines, exit codes, scripting, process management, and Bash/PowerShell differences in safe, testable automation.

**Learning objectives:**

- Distinguish a **command string** from a **bounded `argv` list**.
- Construct, append, and pass arguments using Bash arrays, `"${args[@]}"`, and `"$@"`.
- Preserve names with spaces/tabs/LF, wildcards, leading hyphens, and **empty arguments**.
- Use PowerShell arrays, array splatting, and hashtable splatting in the right contexts.
- Understand limitations when PowerShell passes arguments to native executables, especially between Windows PowerShell 5.1 and PowerShell 7.3+.
- Avoid concatenating strings and passing them to `eval`, `Invoke-Expression`, or `shell=True` with untrusted data.
- Distinguish preserving argument boundaries from **option parsing** and **argument validation**.

## 2. The `argv` Model: Boundaries Exist Independently of Content

On POSIX systems, a program typically receives an array of strings called `argv`. `argv[0]` normally represents the program name; subsequent elements are values passed by the caller.

| Application Argument | Desired Value | What Must Be Preserved |
|---|---|---|
| 1 | `--output` | Option name |
| 2 | `./kết quả cuối.txt` | A path containing spaces |
| 3 | `-notes.txt` | A filename starting with `-` |
| 4 | `''` | **One** argument of length 0 |
| 5 | `a*b` | Asterisk as literal data |

You cannot use the number of spaces in a string to infer those boundaries. The spaces in argument 2 are **not** separators between arguments; conversely, arguments 1–2 are two distinct elements even though users normally type them side by side.

```mermaid
flowchart TD
    A["Input values: output, input, pattern"] --> B{"Choose representation"}
    B -->|"Array / list"| C["Each value is one element"]
    B -->|"Single command-line string"| D["Must re-parse to guess boundaries"]
    C --> E["Pass individual arguments to process"]
    D --> F["May split wrongly, glob, or inject command syntax"]
    E --> G["Target program parses options and data itself"]
```

**Three layers to separate:** the shell builds the arguments; the process API delivers them to the program; the program receives the arguments and decides which ones are options. A filename `-notes.txt` can be preserved cleanly as a single element yet **still be interpreted as an option by the target program**.

On Windows, `CreateProcessW` takes a command-line string; many runtimes then parse this string into `argv`. When using PowerShell or process-creation APIs, how accurately boundaries survive depends on the version and target program. Do not assume every native program uses the same parser.

## 3. Bash: How Do Word Splitting and Globbing Break Boundaries?

```bash
filename='báo cáo 2026.txt'

# Does not preserve a single argument:
printf '<%s>\n' $filename

# Preserves exactly one argument:
printf '<%s>\n' "$filename"
```

In the first command, the unquoted variable expansion is subject to **word splitting** according to `IFS`. Bash may also perform **pathname expansion** afterward when the result contains `*`, `?`, or `[...]`.

```bash
pattern='*.txt'

# May expand into multiple filenames in the current directory:
# printf '<%s>\n' $pattern

# Passes the exact literal string *.txt:
printf '<%s>\n' "$pattern"
```

Placing quotes at **assignment time** (`filename='...'`) does not guarantee that all subsequent **uses** are safe. You must quote at the **point where the variable expands into an argument**.

## 4. Bash: Creating and Appending Elements to an Indexed Array

```bash
args=(--format csv)
args+=(--output './kết quả cuối.txt')
args+=('báo cáo tháng 12.txt')
args+=('')
args+=('a*b')
```

In Bash, `(...)` initializes an array; `+=(...)` appends elements. Each quoted string is **one element** even when it contains spaces. The element `''` represents an actual empty argument, not "no argument."

Inspection:

```bash
printf 'Element count: %s\n' "${#args[@]}"

index=0
for arg in "${args[@]}"; do
  printf 'args[%d]=<%q>\n' "$index" "$arg"
  ((index+=1))
done
```

- `${#args[@]}` is the number of assigned array elements.
- `"${args[@]}"` produces **one argument per element**.
- `%q` prints a Bash-escaped representation for inspecting hard-to-see characters.

`%q` is a debugging aid, not a general data exchange format for arbitrary systems; do not use `eval` to reload `%q` output from untrusted sources.

### Four Non-Equivalent Expansion Forms

| Syntax | Typical Effect |
|---|---|
| `"${args[@]}"` | Each element becomes a separate argument |
| `"${args[*]}"` | Joins all elements into **one** argument; the first character of `IFS` is typically used as the delimiter |
| `${args[@]}` unquoted | Subject to word splitting and globbing |
| `"$args"` | Normally retrieves only element at index 0 of an indexed array |

**Working rule:** if the program needs every array element as an independent argument, choose `"${args[@]}"`.

## 5. A Boundary-Inspection Function for Self-Testing

Example requiring no external program:

```bash
show_argv() {
  printf 'argc=%s\n' "$#"

  local i=1
  local item
  for item in "$@"; do
    printf 'argv[%d]=<%q>\n' "$i" "$item"
    ((i+=1))
  done
}

values=('a b' '' '-n' 'a*b' $'dòng 1\ndòng 2')
show_argv "${values[@]}"

unset -f show_argv
```

**Expected:** `argc=5`. The second argument exists but is empty; the asterisk in `a*b` is not globbed; the newline in the final element does not create an extra argument. The `%q` representation may differ from raw printing, but the logical values and element count must remain intact.

If you omit quotes around `"${values[@]}"`, the result may undergo word splitting and pathname expansion. **Arrays only solve the problem when expanded properly.**

## 6. Bash: Zero Arguments Differs from One Empty Argument

```bash
no_args=()
one_empty=('')

printf 'no_args = %s\n' "${#no_args[@]}"   # 0
printf 'one_empty = %s\n' "${#one_empty[@]}" # 1

count_args() { printf 'argc=%s\n' "$#"; }
count_args "${no_args[@]}"     # argc=0
count_args "${one_empty[@]}"   # argc=1
unset -f count_args
```

Do not rely solely on `printf '%s\n' "${no_args[@]}"` to check count: Bash's `printf` can still print an empty line with that format string when no data arguments are supplied. Always check `${#array[@]}` or `$#` at the receiving side.

A program might interpret **no file** as reading stdin, whereas **an empty-string filename** is an error. Preserving boundaries therefore includes distinguishing these two cases.

## 7. Bash: Forwarding Script Parameters with `"$@"`

Suppose you run a script:

```bash
bash ./wrapper.sh 'file có dấu cách.txt' '-draft' ''
```

Inside the script:

| Symbol | Meaning |
|---|---|
| `$0` | Name/invocation string of the script or shell depending on context |
| `$1` | `file có dấu cách.txt` |
| `$2` | `-draft` |
| `$3` | Empty string |
| `$#` | `3` |
| `"$@"` | Three separate arguments, unmerged |

Example contents of `wrapper.sh`:

```bash
#!/usr/bin/env bash

printf 'Argument count: %s\n' "$#"
for arg in "$@"; do
  printf 'Argument: <%q>\n' "$arg"
done
```

Use `"$@"` when a wrapper needs to invoke another program with parameters intact. Conversely, `"$*"` merges parameters into a single string, losing the ability to recover boundaries reliably—especially when empty arguments exist.

### Example Inside a Function

```bash
relay() {
  printf 'Received argument count: %s\n' "$#"
  for x in "$@"; do
    printf '<%q>\n' "$x"
  done
}

relay 'a b' '' '-x'
unset -f relay
```

A function has its own positional parameter set during execution. They should not be concatenated into a string and re-parsed for forwarding.

## 8. `set --` Can Build a Positional Parameter List

In Bash, `set --` replaces the positional parameters of the current context. To practice without affecting the parent shell, use a subshell:

```bash
(
  set -- 'a b' '' '-n'
  printf 'argc=%s\n' "$#"
  for value in "$@"; do
    printf '<%q>\n' "$value"
  done
)
```

You can convert an array into positional parameters:

```bash
(
  arr=('file một.txt' '-n' '')
  set -- "${arr[@]}"
  printf 'argc=%s\n' "$#"
)
```

If the array has 0 elements, `set -- "${arr[@]}"` sets the positional parameter count to 0; it does not create an empty argument. In POSIX `sh`, array syntax `arr=(...)` is unavailable, yet **positional parameters and `"$@"` still exist**. This is an important option when writing portable scripts that do not depend on Bash.

## 9. Building a Dynamic Command Array from Structured Options

Suppose a tool has the syntax:

```text
tool --format FORMAT --output PATH [--verbose] INPUT
```

Build the array:

```bash
format='json'
output='./kết quả cuối.json'
input='báo cáo tháng 12.txt'
verbose=false

args=(--format "$format" --output "$output")

if [[ $verbose == true ]]; then
  args+=(--verbose)
fi

args+=("--" "$input")

printf 'Element count: %s\n' "${#args[@]}"
for arg in "${args[@]}"; do
  printf '  <%q>\n' "$arg"
done

# Only invoke when the tool actually supports these options and --:
# tool "${args[@]}"
```

Here **options** and **option values** occupy separate positions. `--verbose` is a flag added only when requested; do not blindly pass `--verbose false` if the tool's parser does not understand that form.

The `--` element is placed before the input to protect filenames starting with `-` in tools that support an end-of-options marker. Intended options must appear **before `--`**. Sample calls still require checking the specific tool's documentation because not every CLI recognizes `--`.

## 10. Preserving `argv` Does Not Automatically Prevent Option Injection

When writing:

```bash
filename='-notes.txt'
args=("$filename")
printf 'Filename in array: <%q>\n' "${args[0]}"
```

Bash has preserved the value `-notes.txt`. Yet `cat "${args[@]}"` or `ls "${args[@]}"` may interpret the leading `-` as the start of an option rather than a path.

Two common techniques when the tool allows them:

```bash
ls -l -- -notes.txt
ls -l ./-notes.txt
```

- `--`: end-of-options marker of the target tool, **if supported**.
- `./-notes.txt`: relative path representation so the argument starts with `.` rather than `-`.

A filename consisting of a single `-` character can also be interpreted by many programs as stdin/stdout even after `--`; when referring to a file literally named `-`, `./-` is usually clearer.

Therefore, a safe invocation requires **three separate checks**: `argv` boundaries, the program's option syntax, and path validity/permissions.

## 11. Do Not Build an Array by Re-Splitting a Command-Line String

Suppose incoming data looks like:

```bash
options='--output "kết quả cuối.txt" --format json'

# Do not do this:
# args=($options)
```

Bash does not treat quote characters **inside a variable's value** as new quoting syntax. When `$options` expands unquoted, the shell may split on spaces and leave those quote characters behind as literal data.

The right way is to construct the structure when receiving the data:

```bash
args=(--output 'kết quả cuối.txt' --format json)
```

If receiving configuration from an external source, **define an allowed format** (JSON array, parsed CLI parameters, config file with a proper parser) rather than assuming spaces mark boundaries. Do not try to work around it with:

```bash
# Unsafe with externally supplied strings:
# eval "tool $options"
```

`eval` re-parses the data as **shell code**; characters such as `;`, `|`, `>`, or `$()` can alter execution flow. Arrays and direct invocation eliminate the need for such re-parsing.

## 12. Bash Arrays Are Not Automatically Inherited Like the Process Environment

```bash
args=('a b' '' '-x')
```

An array exists inside the current Bash process. It does not automatically turn into an environment variable capable of expressing full boundaries to arbitrary child processes. However, you can pass the **elements as positional parameters** to a child Bash:

```bash
bash -c '
  printf "argc=%s\n" "$#"
  for value in "$@"; do
    printf "value=<%s>\n" "$value"
  done
' _ "${args[@]}"
```

In `bash -c 'script' name arg1 ...`, the `name` token becomes `$0`. In the example above, `_` is a placeholder so that the three array elements land in `$1`, `$2`, `$3`.

When you need to pass a list through a file or another protocol, use a structured representation such as a JSON array or a delimiter scheme strict enough for the data domain. Do not use a space-joined string to store arbitrary filenames.

## 13. Collecting File Lists from Globs or `find` Without Breaking Names

On Unix, filenames can contain spaces, tabs, and LF. Therefore do not use:

```bash
# Wrong for arbitrary filenames:
# files=($(ls))
```

`ls` outputs human-readable text; command substitution combined with word splitting can corrupt filenames.

Use a glob directly:

```bash
files=(./*.txt)

for path in "${files[@]}"; do
  # Skip if the glob matched nothing and remained literal text.
  [[ -e "$path" || -L "$path" ]] || continue
  printf 'File: <%q>\n' "$path"
done
```

In default Bash, an unmatched glob can remain literal; when `nullglob`/`failglob` is enabled, behavior differs. Production scripts must handle the no-match case appropriately.

For recursive traversal, you can read a **NUL-delimited list**:

```bash
files=()

while IFS= read -r -d '' path; do
  files+=("$path")
done < <(find . -type f -name '*.txt' -print0)

printf 'Found %s filenames\n' "${#files[@]}"
for path in "${files[@]}"; do
  printf '  <%q>\n' "$path"
done
```

POSIX filenames cannot contain NUL; hence `find -print0` and `read -d ''` preserve boundaries even when names contain LF. `< <(...)` is Bash process substitution, not portable `sh`. Production workflows should also check `find` for errors rather than trusting the collected file count alone.

## 14. PowerShell: Object Arrays and String Values

PowerShell uses `@(...)` to create arrays, where each element can be a .NET object:

```powershell
$values = @(
    'a b'
    ''
    '-n'
    'a*b'
)

Write-Output "Element count: $($values.Count)"

for ($i = 0; $i -lt $values.Count; $i++) {
    $item = [string]$values[$i]
    Write-Output ("[{0}] len={1} value=<{2}>" -f $i, $item.Length, $item)
}
```

Four elements hold four values; the empty string is an element of length 0. For **PowerShell cmdlets**, passing an array of values is governed by PowerShell parameter binding; for **native executables**, the array must be converted into string arguments through the native-command passing mechanism.

Appending:

```powershell
$arguments = @('--format', 'json')
$arguments += @('--output', 'kết quả cuối.json')
```

`+=` on a PowerShell array typically allocates a new array because .NET arrays have fixed size. For very large numbers of elements, consider `System.Collections.Generic.List[object]` and appropriate `Add`/`AddRange` methods.

## 15. PowerShell: Array Splatting Passes Positional Parameters

In PowerShell, **splatting** is the syntax of using `@variable_name` in argument position of a command call.

```powershell
function Show-Three {
    param(
        [string]$First,
        [string]$Second,
        [string]$Third
    )

    Write-Output "First=<$First>"
    Write-Output "Second=<$Second>"
    Write-Output "Third=<$Third>"
}

$positional = @('a b', '', '-n')
Show-Three @positional
Remove-Item Function:Show-Three
```

Here **array splatting** passes the three array elements as **three positional arguments**; `a b` is not split. Distinguish this from a cmdlet/function that declares a single parameter of array type:

```powershell
function Show-Array {
    param([string[]]$Values)
    Write-Output "Count: $($Values.Count)"
}

$values = @('a b', '', '-n')
Show-Array -Values $values
Remove-Item Function:Show-Array
```

In the second example, `$values` itself is the **array-typed value of one parameter**. Both patterns can be right, depending on the target function's signature. Do not splat automatically just because you have an array: choose based on the receiver's parameter contract.

## 16. PowerShell: Hashtable Splatting for Named Parameters

When you want to specify cmdlet parameter names explicitly, use **hashtable splatting**:

```powershell
$options = @{
    Format = 'yyyy-MM-dd'
}

Get-Date @options
```

The `Format` key is bound by PowerShell to `Get-Date`'s `-Format` parameter, while `'yyyy-MM-dd'` is the data. This differs from passing an entire hashtable as a single object to one parameter.

Example building conditional options:

```powershell
$options = @{
    Format = 'yyyy-MM-dd HH:mm'
}

# Only add keys that the cmdlet actually supports.
Get-Date @options
```

You can combine array splatting and hashtable splatting in appropriate invocations, while avoiding duplicate parameters or wrong positions. For cmdlets with multiple parameter sets, inspect `Get-Command CommandName -Syntax` when needed.

### PowerShell's `$args` Is Not a Mandatory "General Array"

`$args` is an **automatic variable** containing arguments not bound to declared parameters in applicable contexts. It does not always contain **all** parameters passed by the caller.

```powershell
function Show-Unbound {
    foreach ($item in $args) {
        Write-Output "Unbound: <$item>"
    }
}

Show-Unbound 'a b' '-x'
Remove-Item Function:Show-Unbound
```

In wrappers with an explicit interface, prefer declaring `param(...)` or a mechanism matching the call contract rather than relying on `$args` for everything. When building your own array, use a clear name like `$forwardArgs` to avoid confusion with the automatic variable.

## 17. PowerShell Calling Native Executables: Mind the Version

PowerShell has specific **native argument passing** rules when forwarding parameters to external executables:

| Environment | Point to Verify |
|---|---|
| **Windows PowerShell 5.1** | Legacy mechanism can affect quotes, backslashes, and preserving empty arguments |
| **PowerShell 7.3+** | Has `$PSNativeCommandArgumentPassing` modes such as `Standard`, `Windows`, and `Legacy` |
| **Windows mode in newer PowerShell** | Certain targets like batch/cmd may use the Legacy compatibility branch under PowerShell rules |
| **Linux/macOS** | Process invocation normally relies on POSIX `argv`, yet calls still pass through PowerShell's mechanism |
| **Native apps with custom command-line parsers** | May not follow standard `argv` rules that callers expect |

Example when Python is installed and the `python` command resolves properly:

```powershell
$forwardArgs = @('a b', '', '-n', 'a*b')
& python -c 'import sys; print(repr(sys.argv[1:]))' @forwardArgs
```

On a PowerShell and Python setup supporting modern `argv` passing, Python prints four values, including an empty string. On Windows PowerShell 5.1, the output may differ due to Legacy argument passing. Test with the **actual program** and target deployment version rather than inferring from PowerShell's array representation.

```powershell
$PSVersionTable.PSVersion.ToString()
Get-Variable PSNativeCommandArgumentPassing -ErrorAction SilentlyContinue
```

PowerShell's `--%` is a *stop-parsing token* with platform/context limitations, **not** a general replacement for arrays and splatting. Do not route through `cmd.exe /c` just to "fix quotes" unnecessarily, as that adds another command-line parsing layer.

## 18. Python `subprocess`: An Argument List Is Clearer Than a String

In Python, `subprocess.run` defaults to `shell=False`. Passing a list expresses independent values cleanly:

```python
import subprocess
import sys

values = ["a b", "", "-n", "a*b", "dòng 1\ndòng 2"]

result = subprocess.run(
    [
        sys.executable,
        "-c",
        "import sys; print(repr(sys.argv[1:]))",
        *values,
    ],
    capture_output=True,
    check=True,
    text=True,
)

print(result.stdout.strip())
```

The child Python receives five arguments, including the empty string and the string containing LF. The example requires no shell to re-parse a command string.

Pattern to avoid with untrusted data:

```python
# Do not do this:
# subprocess.run("mytool --output " + filename, shell=True)
```

`shell=True` asks a shell to process the string, creating **shell injection** risks if data becomes syntax. `shell=False` with a list mitigates that risk, yet **does not automatically prevent option injection**: a filename `--help` can still be treated as an option by the target program's parser.

On Windows, Python must encode the list into a command line for the process-creation API; an executable using a non-standard parser may behave unexpectedly. For binary data containing NUL, use files/pipes/streams since `argv` cannot represent an embedded NUL byte inside a POSIX argument.

## 19. Writing an Argument Parser: Preserving Boundaries Is Not Enough for Validity

Arrays deliver parameters intact but **do not validate them automatically**:

- Is `--output` allowed and how many values does it take?
- Is `--verbose` a valueless flag or does it accept a Boolean?
- Are repeated options permitted?
- Is an empty string a valid filename?
- Does the path exist, lie within an allowed directory, and have required permissions?
- Is `--` actually the end-of-options syntax of that specific program?

A simple Bash parser example accepting `--label VALUE` followed by exactly one input:

```bash
parse_demo() {
  local label=''
  local input=''

  while (( $# > 0 )); do
    case $1 in
      --label)
        if (( $# < 2 )); then
          printf 'Missing value for --label\n' >&2
          return 2
        fi
        label=$2
        shift 2
        ;;
      --)
        shift
        break
        ;;
      -*)
        printf 'Unsupported option: <%s>\n' "$1" >&2
        return 2
        ;;
      *)
        break
        ;;
    esac
  done

  if (( $# != 1 )); then
    printf 'Exactly one input is required\n' >&2
    return 2
  fi

  input=$1
  printf 'label=<%s>; input=<%s>\n' "$label" "$input"
}

parse_demo --label 'bản 1' -- '-input.csv'
unset -f parse_demo
```

`--` is a boundary **explicitly supported by this parser**. The example neither opens files nor alters data; it only demonstrates processing each parameter without re-splitting strings.

In PowerShell, to build a clear user interface, normally use `param(...)`, `[Parameter()]`, `[ValidateNotNullOrEmpty()]`, and named parameter binding instead of manually parsing a line of text.

## 20. Failure Matrix and Diagnostic Order

| Symptom | Cause | Resolution |
|---|---|---|
| Path with spaces becomes multiple `argv` entries | Unquoted Bash expansion | `"$file"` or `"${args[@]}"` |
| `a*b` expands to multiple filenames | Globbing after unquoted expansion | Quote variables/arrays |
| Empty argument disappears | String concatenation or legacy native parser | Check `argv` count and target runtime |
| `"${args[*]}"` yields only one `argv` entry | Used `*` instead of `@` | `"${args[@]}"` |
| Wrapper loses parameter structure | Used `$*` or unquoted `$@` | Use `"$@"` |
| Filename `-n` is treated as a flag | Program's option parser | `--` if supported, or `./-n` |
| Filename containing LF splits into two | Parsing list by newline | Globbing or NUL-delimited stream |
| PowerShell splatting reports invalid parameter | Confusing positional vs. named parameters | Use `@array`/`@hashtable` matching contract |
| Native tool misses empty argument | Legacy native quoting | Check PowerShell version and test actual `argv` |
| User string becomes command syntax | `eval`, `Invoke-Expression`, `shell=True` | Invoke directly with structured data |
| Script works in terminal but fails in CI | Different shell/version, CWD, or `PATH` | Identify runtime and log `argv` safely |

**Diagnostic order:** (1) count and content of each `argv` entry; (2) shell and native argument passing mechanism; (3) tool option grammar; (4) working directory, paths, and permissions; (5) exit code and stderr. Do not skip verifying the actual values received by the target program.

## 21. Bash Practice: Five Arguments Different from Five Space-Separated Words

```bash
print_args() {
  printf 'argc=%s\n' "$#"
  local i=1
  local value

  for value in "$@"; do
    printf '%d => <%q>\n' "$i" "$value"
    ((i+=1))
  done
}

data=('tên có dấu cách' '' '-n' '*.txt' $'dòng 1\ndòng 2')
print_args "${data[@]}"

unset -f print_args
```

**Expected:** `argc=5`, the empty string remains the second argument, the `*.txt` wildcard is not globbed, and LF does not increase the argument count. Changing to `"${data[*]}"` yields **one** merged argument; that is the key difference to remember.

You can add an element containing a tab `$'a\tb'` to the array and check the count yourself. The goal is not to memorize `%q`'s output format, but to confirm **data boundaries**.

## 22. PowerShell Practice: Array and Hashtable Splatting

```powershell
function Show-Three {
    param(
        [string]$A,
        [string]$B,
        [string]$C
    )

    Write-Output ("A=<{0}> len={1}" -f $A, $A.Length)
    Write-Output ("B=<{0}> len={1}" -f $B, $B.Length)
    Write-Output ("C=<{0}> len={1}" -f $C, $C.Length)
}

$positional = @('a b', '', '-x')
Show-Three @positional
Remove-Item Function:Show-Three

$named = @{
    Format = 'yyyy-MM-dd'
}
Get-Date @named
```

**Expected:** the three parameters receive `a b`, empty string, and `-x` respectively; the empty string has length 0. The hashtable uses the `Format` key as a named parameter of `Get-Date`.

When working with native executables, results also depend on the PowerShell version's argument passing and the target program's parser. Verify with an `argv`-printing program like the Python example whenever exact confirmation is needed.

## 23. Security and Reproducibility Rules

1. **Build `argv` from structured data from the outset.** Do not use a command string to represent an arbitrary list.
2. **Bash:** use `"${array[@]}"` and `"$@"` at the point of passing arguments; do not confuse with `*`.
3. **PowerShell:** choose array splatting for positional parameters and hashtable splatting for named parameters; know the receiver's data types.
4. **Native executables:** verify the PowerShell version and how the target program receives quotes/empty strings when high precision is required.
5. **Preserving boundaries does not equal validation.** Check options, values, paths, permissions, and data scope.
6. **Do not re-parse data as code.** Avoid `eval`, `Invoke-Expression`, and invoking a shell with strings containing user content.
7. **Do not put secrets in `argv` if a safer alternative exists.** On many systems, command lines can be recorded by process-monitoring tools.
8. **Write tests that count arguments.** Include zero args, one empty arg, spaces, wildcards, LF, and names starting with `-`.
9. **Respect shell differences.** POSIX `sh` lacks Bash-style indexed arrays; PowerShell splatting is not Bash expansion.
10. **Check exit codes at the right moment.** In Bash use `$?`; in PowerShell use `$?`/`$LASTEXITCODE` depending on command type; subsequent debug commands can overwrite the status being checked.

## 24. Scenario and Self-Check Questions

A report-export task has the following data:

```text
output = "./kết quả quý 4.csv"
inputs = ["-notes.csv", "báo cáo.csv", ""]
```

You need to invoke the tool in the order `--output`, the output value, `--` (if the tool supports it), then the inputs. The Bash array or argument list must preserve all three inputs separately; however, **whether an empty input is valid must be decided by the application**. Do not silently drop it just to make the call "look tidy."

**Answer these questions yourself:**

1. Why is a string containing pre-written quotes not equivalent to an `argv` array?
2. How does `"${args[@]}"` differ from `"${args[*]}"`?
3. Which two transformations can Bash apply when expanding an unquoted variable?
4. How does an empty array differ from an array with one `''` element?
5. Should a wrapper use `"$@"` or `"$*"` to preserve three arguments where one is an empty string?
6. Which positional parameter scope does `set --` affect?
7. Why should you not use `args=($options)` when `options` is a pre-concatenated string?
8. Does an array guarantee that `-notes.txt` is treated as a file by the target program?
9. Why does `files=($(ls))` fail with filenames containing LF?
10. What makes NUL suitable as a POSIX filename delimiter?
11. In what intent do PowerShell array splatting and hashtable splatting differ?
12. Does PowerShell's automatic `$args` always contain all bound parameters?
13. Why might a native executable receive different `argv` between Windows PowerShell 5.1 and PowerShell 7.3+?
14. How does `subprocess.run([program, *values])` differ from `shell=True` with a string?
15. Why does avoiding shell injection not necessarily avoid option injection?
16. When debugging a program in CI, why should you know both the shell version and the actual `argv`?

**Hints:** (1) a string has to be re-parsed; (2) `@` keeps individual elements, `*` joins into one; (3) word splitting and pathname expansion; (4) 0 vs. 1 element; (5) `"$@"`; (6) the current invocation scope; (7) quotes inside data do not become syntax automatically; (8) no, the option parser still runs; (9) LF is a valid character in POSIX filenames; (10) filenames cannot contain NUL; (11) positional vs. named; (12) no; (13) different native argument passing mechanisms; (14) pre-bounded list vs. string requiring shell parsing; (15) they are two separate parser layers; (16) because the argument-delivery path depends on the environment.

**Takeaway:** keep each argument as a **separate element** from the moment data is received until the command is invoked. Bash uses arrays and `"${array[@]}"`/`"$@"`; PowerShell uses arrays and splatting; process-spawning APIs use argument lists. Quoting, end-of-options markers, and input validation still need to be handled **at their respective layers** so scripts remain safe and testable.
