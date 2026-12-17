# Default Values, Required Values, and String Operations

## 1. Why Is Expression Expansion Needed?

When writing scripts, many operations occur right before a program runs: choosing a default value for a configuration variable, failing fast if input is missing, joining paths, extracting a filename, or transforming a label into a usable string. Bash calls one family of these operations **parameter expansion**.

For example, a task might use `${REPORT_DIR:-./reports}` to get a default directory, `${INPUT_FILE:?Thiếu INPUT_FILE}` to require input, and `${filename%.csv}` to strip a suffix. These expressions are processed by Bash while building arguments, **before the target program executes**.

This lesson belongs to the **Expression Expansion** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, tied to mastering the shell, paths, quoting, environment variables, stdin/stdout, pipelines, exit codes, and Bash/PowerShell scripting for safe, testable automation.

After this lesson, you will be able to:

- Distinguish **unset** variables, **set-empty** variables, and whitespace-only variables.
- Correctly use all eight Bash forms: `-`, `:-`, `=`, `:=`, `?`, `:?`, `+`, `:+`.
- Understand which operators **only select** a value and which **modify the variable**.
- Obtain lengths, slice strings, strip prefixes/suffixes, and substitute substrings in Bash.
- Translate processing intent to PowerShell using `??`, `??=`, conditionals, validation, and string methods.
- Avoid bugs from quoting, globs, regex, paths, version differences, and untrusted data.

## 2. Three Input States That Are Not the Same

Consider these Bash values:

```bash
unset LP_MODE
LP_EMPTY=''
LP_SPACES='   '
LP_DEFINED='production'

printf 'Chưa đặt: <%s>\n' "${LP_MODE-<unset>}"
printf 'Đã đặt nhưng rỗng: <%s>\n' "$LP_EMPTY"
printf 'Chỉ có khoảng trắng: <%s>\n' "$LP_SPACES"
printf 'Có giá trị: <%s>\n' "$LP_DEFINED"
```

| State | Example | Meaning |
|---|---|---|
| Unset | `unset LP_MODE` | No current value assignment exists |
| Set but empty | `LP_MODE=''` | Value has length 0 |
| Whitespace only | `LP_MODE='   '` | Contains three spaces; not an empty string |
| Non-empty | `LP_MODE='production'` | Contains content to process |

**Unset** and **empty** are technically different. Some business features treat both as "missing configuration," whereas others must preserve an empty string as an intentional setting. Bash's colon and non-colon operators express this distinction.

```mermaid
flowchart TD
    A["Configuration value needed"] --> B{"Does the variable exist?"}
    B -->|"No"| C["Fallback / required error"]
    B -->|"Yes"| D{"Is the string empty?"}
    D -->|"Yes"| E["Decide: keep empty or fallback / error"]
    D -->|"No"| F{"Whitespace only?"}
    F -->|"Yes"| G["Check per business rules"]
    F -->|"No"| H["Use valid value"]
```

PowerShell also distinguishes `$null` from the empty string `''`; therefore, checks in PowerShell should be chosen by **value policy** rather than purely by operator name.

## 3. Bash: Default Values with `-` and `:-`

The two most common expansion forms:

```bash
${variable-word}   # fallback only when unset
${variable:-word}  # fallback when unset or empty
```

Bash uses `word` when the corresponding condition holds. Neither form **assigns** the new value back into the variable.

```bash
unset mode
printf 'unset, -  : <%s>\n' "${mode-default}"
printf 'unset, :- : <%s>\n' "${mode:-default}"

mode=''
printf 'empty, -  : <%s>\n' "${mode-default}"
printf 'empty, :- : <%s>\n' "${mode:-default}"

mode='release'
printf 'value, -  : <%s>\n' "${mode-default}"
printf 'value, :- : <%s>\n' "${mode:-default}"
```

Results by state:

| Value of `mode` | `${mode-default}` | `${mode:-default}` |
|---|---|---|
| Unset | `default` | `default` |
| Empty string `''` | Empty string | `default` |
| `'release'` | `release` | `release` |
| Three spaces | Three spaces | Three spaces |

Configuration usage example:

```bash
unset REPORT_DIR
chosen_dir=${REPORT_DIR:-./reports}
printf 'Dùng đường dẫn: %s\n' "$chosen_dir"
printf 'REPORT_DIR vẫn là: <%s>\n' "${REPORT_DIR-<chưa đặt>}"
```

`chosen_dir` gets `./reports`, while `REPORT_DIR` remains unset. This lets you pick a value for a task without mutating the configuration of the entire shell session.

**Note:** `:-` does not treat a string of spaces as missing. If an application forbids whitespace-only values, add separate validation.

## 4. Bash: Default Assignment with `=` and `:=`

Bash also provides forms that **assign the variable if needed**:

| Form | When Is `word` Used? | Assigns to Variable? |
|---|---|---|
| `${v=word}` | Only when unset | Yes |
| `${v:=word}` | When unset or empty | Yes |
| `${v-word}` | Only when unset | No |
| `${v:-word}` | When unset or empty | No |

Example:

```bash
unset target_dir
: "${target_dir:=./output}"
printf 'Đường dẫn đã được gán: %s\n' "$target_dir"

target_dir=''
: "${target_dir=./fallback}"
printf 'Vẫn rỗng: <%s>\n' "$target_dir"
```

The `:` builtin does nothing with its arguments, yet Bash still expands the following expression, allowing `:=` to assign the value. Double quotes prevent issues when the expansion result contains spaces or special characters.

A practical case:

```bash
(
  unset LP_OUTPUT
  : "${LP_OUTPUT:=./result.txt}"
  printf 'Trong subshell: <%s>\n' "$LP_OUTPUT"
)
printf 'Shell cha: <%s>\n' "${LP_OUTPUT-<chưa đặt>}"
```

The `(...)` subshell ensures that testing default assignment does not modify variables in the parent shell.

### Not Every Parameter Type Can Be Assigned

Positional parameters such as `$1` are not ordinary variables that can be assigned via `:=`. To capture a default value from a script parameter, store it in a separate variable:

```bash
input_file=${1:-./input.csv}
```

Avoid using `:=` carelessly on `PATH`, `IFS`, or critical environment variables: the assignment can affect the behavior of subsequent commands in the session.

## 5. Bash: Requiring Mandatory Values with `?` and `:?`

When a configuration value is required, Bash supports:

```bash
: "${INPUT_FILE:?Thiếu biến INPUT_FILE}"
```

- `${v?message}`: raises an error if `v` is **unset**.
- `${v:?message}`: raises an error if `v` is **unset or empty**.

| Value of `v` | `${v?message}` | `${v:?message}` |
|---|---|---|
| Unset | Error | Error |
| Empty | Produces empty result | Error |
| Non-empty | Produces value of `v` | Produces value of `v` |

In a non-interactive Bash script, a failing `:?` expansion typically writes the message to stderr and exits the shell. In an interactive session, the shell may continue accepting new commands; do not rely on that difference as an assumption about background script error handling.

Example requiring the first positional parameter:

```bash
#!/usr/bin/env bash
input_file=${1:?Cách dùng: script.sh INPUT_FILE}
printf 'Đã nhận input: <%s>\n' "$input_file"
```

This statement only verifies **that an input string is present**; it does not guarantee that the file exists or is readable. After validating the variable, the script should still check the path and file type.

### `set -u` Is Not Equivalent to Requiring Non-Empty

```bash
(
  set -u
  mode=''
  printf 'Chuỗi rỗng vẫn có thể tồn tại: <%s>\n' "$mode"
  printf 'Fallback: <%s>\n' "${MISSING_VALUE:-default}"
)
```

`set -u` (*nounset*) catches many accesses to unset variables, but it does not treat an empty string as an error. The `:?` operator lets you supply an application-specific message.

## 6. Bash: Conditional Expansion with `+` and `:+`

The remaining two forms:

- `${v+word}`: returns `word` if `v` **is set**, even if empty; returns empty if unset.
- `${v:+word}`: returns `word` if `v` **is set and non-empty**; returns empty if unset/empty.

```bash
unset feature
printf 'Unset: <%s>\n' "${feature+enabled}"

feature=''
printf 'Đã đặt nhưng rỗng / +: <%s>\n' "${feature+enabled}"
printf 'Đã đặt nhưng rỗng / :+: <%s>\n' "${feature:+enabled}"

feature='0'
printf 'Khác rỗng: <%s>\n' "${feature:+enabled}"
```

Strings like `'0'` or `'false'` are still **non-empty** values. These operators do not interpret application-level Booleans.

Example adding a CLI option only when a config variable has content:

```bash
args=(--format text)
if [[ -n ${REPORT_LABEL-} ]]; then
  args+=(--label "$REPORT_LABEL")
fi
printf 'Đối số: <%s>\n' "${args[@]}"
```

Argument arrays are generally easier to verify than building command-line strings with text substitutions.

## 7. Cheat Sheet for the Eight Default and Validation Operators

Assume `word` is `fallback`:

| Form | Unset | Empty | Non-empty | Assigns or Errors? |
|---|---|---|---|---|
| `${v-word}` | `fallback` | Empty | Value of `v` | No |
| `${v:-word}` | `fallback` | `fallback` | Value of `v` | No |
| `${v=word}` | Assigns `fallback` | Stays empty | Keeps `v` | May assign |
| `${v:=word}` | Assigns `fallback` | Assigns `fallback` | Keeps `v` | May assign |
| `${v?word}` | Error | Stays empty | Value of `v` | May abort |
| `${v:?word}` | Error | Error | Value of `v` | May abort |
| `${v+word}` | Empty | `fallback` | `fallback` | No |
| `${v:+word}` | Empty | Empty | `fallback` | No |

Tip: across these four pairs, **having `:`** generally means also handling the **empty** case, while omitting `:` checks only **unset**.

The `word` part can itself contain other Bash expansions. Example:

```bash
fallback=${HOME}/reports
output_dir=${OUTPUT_DIR:-$fallback}
printf 'output_dir=<%s>\n' "$output_dir"
```

If an author places a command substitution inside `word`, the shell can execute it when that branch is selected. Therefore, use **controlled** fallback values and never build dynamic shell code from untrusted data.

## 8. Bash: String Length and Array Length

Length of a string:

```bash
name='report-2026'
printf 'Độ dài: %s\n' "${#name}"
```

`${#name}` counts characters according to the current locale; with UTF-8, the result does not necessarily equal the **byte** count. Check byte count separately:

```bash
name='Tiếng Việt'
printf 'Độ dài shell: %s\n' "${#name}"
printf 'Số byte: '
printf '%s' "$name" | wc -c
```

Do not equate byte count, Unicode code point count, and **grapheme cluster** (user-perceived character) count in all cases, especially with emoji and combining marks.

For arrays:

```bash
items=('report 2026.csv' 'notes.txt')
printf 'Số phần tử: %s\n' "${#items[@]}"
printf 'Độ dài phần tử đầu: %s\n' "${#items[0]}"
```

`${#items[@]}` is the number of currently set array elements, not string length; meanwhile, the special parameter `$#` is the **count of positional parameters** of a script or function.

## 9. Bash: Slicing Strings by Offset and Length

Syntax:

```text
${parameter:offset}
${parameter:offset:length}
```

For ordinary strings, offsets are 0-based.

```bash
code='ABC-2026-XYZ'

printf 'Từ vị trí 4: <%s>\n' "${code:4}"      # 2026-XYZ
printf 'Bốn ký tự: <%s>\n' "${code:4:4}"    # 2026
printf 'Ba ký tự cuối: <%s>\n' "${code: -3}" # XYZ
```

**The space in `${code: -3}` is critical.**

- `${code: -3}`: extracts the last three characters using a negative offset.
- `${code:-3}`: the **default-value operator `:-`**, meaning use the string `3` if the variable is unset/empty.

You can also use a negative offset inside arithmetic parentheses:

```bash
printf 'Ba ký tự cuối: <%s>\n' "${code:(-3)}"
```

Behavior with arrays/positional parameters and negative offsets has separate rules; the examples above focus on **strings**. With Unicode, slicing by Bash's character count does not guarantee preserving grapheme clusters; if you need to slice by user-perceived characters, use a dedicated Unicode library.

## 10. Bash: Stripping Prefixes and Suffixes by Pattern

Bash provides four common forms:

| Syntax | Removed Part |
|---|---|
| `${v#pattern}` | **Shortest** matching prefix |
| `${v##pattern}` | **Longest** matching prefix |
| `${v%pattern}` | **Shortest** matching suffix |
| `${v%%pattern}` | **Longest** matching suffix |

`pattern` is a **Bash glob pattern**, not a regex. Example:

```bash
path='/srv/app/archive/report.2026.csv'
printf 'Tên file: <%s>\n' "${path##*/}"     # report.2026.csv
printf 'Thư mục: <%s>\n' "${path%/*}"    # /srv/app/archive

filename='report.2026.csv'
printf 'Bỏ đuôi cuối: <%s>\n' "${filename%.*}"   # report.2026
printf 'Bỏ từ dấu chấm đầu: <%s>\n' "${filename%%.*}" # report
```

An example clarifying **shortest** vs. **longest**:

```bash
value='a:b:c:d'
printf '#  : <%s>\n' "${value#*:}"   # b:c:d
printf '## : <%s>\n' "${value##*:}"  # d
printf '%% (một): <%s>\n' "${value%:*}"   # a:b:c
printf '%% (hai): <%s>\n' "${value%%:*}" # a
```

When the pattern does not match, Bash normally leaves the value unchanged; for example, `${filename%.csv}` on `'notes.txt'` returns `notes.txt`. If input is required to have a suffix, add an explicit conditional check.

For Windows paths or URLs, do not assume splitting on `/` with string patterns is equivalent to a path API. When cross-platform support is needed, choose an API suited to the path type.

## 11. Bash: Replacing Once or All Occurrences

Common forms:

```text
${parameter/pattern/replacement}   # replace first match
${parameter//pattern/replacement}  # replace all matches
```

Example:

```bash
message='red red blue'
printf 'Thay lần đầu: <%s>\n' "${message/red/green}"
printf 'Thay tất cả: <%s>\n' "${message//red/green}"

filename='report 2026.csv'
label=${filename// /_}
printf 'Nhãn: <%s>\n' "$label"
```

Warning: Bash's `pattern` uses **glob matching**, not regex. For instance, `*` matches any sequence of characters; `.` does not mean "any single character" as in regex.

If `pattern` comes from user input, characters like `*`, `?`, or `[...]` can broaden matches beyond what you expect. When you need literal substring replacement on arbitrary strings, consider a literal-replacement API in a programming language or escape the pattern per Bash rules.

Fixed suffix removal example:

```bash
filename='invoice.csv'
stem=${filename%.csv}
printf 'Tên gốc: %s\n' "$stem"
```

This is purely a **string transformation**; it does not rename any real file on disk.

## 12. Bash: Case Conversion and Limits of String Operations

Bash 4+ supports several case-conversion operators:

```bash
value='Release-ABC'
printf 'Thường: %s\n' "${value,,}"
printf 'Hoa: %s\n' "${value^^}"
```

These operators depend on the Bash version and locale. Bash 3.2 found on some older macOS machines **does not support** `,,`/`^^`; do not copy them into POSIX `sh`. For complex Unicode text, shell case conversion does not replace a dedicated Unicode library.

An example converting ASCII spaces to `-`:

```bash
label='My Report 2026'
label=${label// /-}
printf 'Nhãn: %s\n' "$label"
```

This is **not a complete slug generator or safe-filename sanitizer**: tabs, LFs, punctuation, Unicode equivalents, and many filename rules still need handling. Do not use simple substitution as the sole input validation control.

## 13. Quoting and Argument Boundaries After Expansion

An expansion yields a **value**, but how that value is passed to other commands still determines whether the script is safe.

```bash
file='report 2026.csv'

# Unsafe due to word splitting and pathname expansion:
# wc -c $file

# Safe: one filename argument:
wc -c -- "$file"
```

`"$file"` preserves the argument boundary, while `--` tells `wc` to end option parsing, preventing filenames starting with `-` from being treated as flags. These are two separate layers of protection.

Forwarding an argument list with an array:

```bash
files=('report 2026.csv' '-notes.txt')
printf 'Tên file: <%s>\n' "${files[@]}"
```

`"${files[@]}"` produces separate arguments, preserving spaces, tabs, or LFs inside each element. If all arguments were concatenated into one string and passed to `eval`, data could be re-parsed by the shell as command syntax and introduce injection risk.

Example building an argument list conditionally:

```bash
args=(--format csv)
if [[ -n ${REPORT_LABEL-} ]]; then
  args+=(--label "$REPORT_LABEL")
fi
printf 'Đối số: <%s>\n' "${args[@]}"
```

The example only prints arguments; it does not require installing or running any external tool.

## 14. PowerShell 7+: `??` and `??=` Check Null Only

PowerShell 7+ supports **null-coalescing** operators:

```powershell
$mode = $null
$chosen = $mode ?? 'development'
Write-Output $chosen
```

The result is `development` because the left-hand side is `$null`. However:

```powershell
$mode = ''
$chosen = $mode ?? 'development'
Write-Output "Kết quả: <$chosen>"
```

An empty string **is not null**; `??` preserves the empty value. If you need a fallback for both null and empty, use an explicit check.

```powershell
$mode = ''
if ([string]::IsNullOrEmpty($mode)) {
    $mode = 'development'
}
Write-Output $mode
```

`??=` assigns the right-hand side only when the left-hand side is `$null`:

```powershell
$mode = $null
$mode ??= 'development'
Write-Output $mode
```

Do not confuse PowerShell's `??=` with Bash's `${v:=default}`: Bash checks unset/empty, whereas PowerShell checks null. Neither `??` nor `??=` is **supported in Windows PowerShell 5.1**.

## 15. PowerShell 5.1 and 7+: Broadly Compatible Fallbacks

If a script must run on Windows PowerShell 5.1, use an `if` construct instead of `??`:

```powershell
$rawMode = $env:APP_MODE

if ([string]::IsNullOrWhiteSpace($rawMode)) {
    $mode = 'development'
}
else {
    $mode = $rawMode
}

Write-Output "Mode: $mode"
```

`IsNullOrWhiteSpace` treats `$null`, empty strings, and whitespace-only strings as missing. If you want to treat whitespace as valid data while falling back on empty strings, use `[string]::IsNullOrEmpty`.

Checking null only:

```powershell
$value = $null
if ($null -eq $value) {
    $value = 'fallback'
}
```

In PowerShell, when comparing against `$null`, place `$null` on the left-hand side; some comparison operators behave specially when the left-hand operand is a collection.

### Function Parameter Defaults and Caller Intent

```powershell
function Show-Config {
    param([string]$Mode = 'development')

    [pscustomobject]@{
        Mode = $Mode
        Supplied = $PSBoundParameters.ContainsKey('Mode')
    }
}

Show-Config
Show-Config -Mode ''
Remove-Item Function:Show-Config
```

The first call has `Supplied` as `False` even though `Mode` has a default value. The second has `Supplied` as `True` because the caller explicitly passed the parameter, even though an empty string may fail business validation. `$PSBoundParameters` distinguishes "explicitly provided" from "using default."

## 16. PowerShell: Required Parameters and Error Messages

When a required environment variable must be non-empty:

```powershell
$inputPath = $env:INPUT_FILE
if ([string]::IsNullOrWhiteSpace($inputPath)) {
    throw 'Cần cung cấp biến môi trường INPUT_FILE.'
}
Write-Output "Đã nhận đầu vào: $inputPath"
```

`throw` creates a **terminating error** to halt the task or be handled by `try/catch`. It matches Bash's `${var:?message}` in **business intent**, though not in syntax or full error-handling semantics.

Inside a function:

```powershell
function Show-RequiredPath {
    param(
        [Parameter(Mandatory = $true)]
        [ValidateNotNullOrEmpty()]
        [string]$InputPath
    )
    Write-Output "Nhận: $InputPath"
}

Show-RequiredPath -InputPath './input.csv'
Remove-Item Function:Show-RequiredPath
```

`Mandatory` can cause PowerShell to prompt the user when a parameter is missing in certain interactive contexts. When running in CI/services, pass inputs explicitly and handle constraint errors; having a parameter does not mean the file actually exists, has valid format, or has sufficient permissions.

When whitespace-only values are disallowed, add an `IsNullOrWhiteSpace` check in the function body before performing any side effects.

## 17. PowerShell: Length, Substrings, and Replacement

PowerShell uses `System.String` and .NET methods:

```powershell
$text = 'report-2026.csv'

Write-Output $text.Length
Write-Output $text.Substring(7, 4)       # 2026
Write-Output $text.Replace('-', '_')    # report_2026.csv
Write-Output $text.ToUpperInvariant()
```

**`$text.Length` is measured in UTF-16 code units**, not necessarily Unicode code points or user-perceived characters. Bash `${#text}` has different locale-dependent rules; do not assume the two counts always match for Unicode text.

### `.Replace()` vs. `-replace`

`.Replace(old, new)` replaces **literal strings**. The `-replace` operator uses **regex**:

```powershell
$text = 'report  2026.csv'
Write-Output $text.Replace(' ', '_')    # report__2026.csv
Write-Output ($text -replace '\s+', '_') # report_2026.csv
```

In regex, `\s+` matches one or more whitespace characters; it is not equivalent to replacing ASCII spaces in Bash `${v// /_}`.

PowerShell's `-replace` is case-insensitive by default; use `-creplace` when case sensitivity is needed. If user input is a **literal string**, do not place it directly in a regex position without escaping; choose `.Replace()` or `[regex]::Escape(...)` as appropriate.

### Check Length Before Slicing

```powershell
$code = 'ABC-2026-XYZ'
if ($code.Length -ge 3) {
    $tail = $code.Substring($code.Length - 3)
    Write-Output $tail
}
```

`Substring` throws an exception if the offset or length is out of bounds, unlike some Bash slicing behaviors. With emoji and combining Unicode characters, UTF-16 slicing can split a single display unit; use appropriate Unicode APIs if grapheme boundaries must be preserved.

## 18. PowerShell: Split, Join, Trim, and Paths

```powershell
$parts = 'alpha,beta,gamma' -split ','
Write-Output ($parts -join ' | ')

$raw = '  some value  '
Write-Output ('<' + $raw.Trim() + '>')
```

`-split` follows regex rules, unlike the literal `.Split()` method in many cases. When delimiters contain `.`, `|`, or `?`, handle/escape regex properly.

`Trim()` removes leading and trailing whitespace according to .NET rules. Do not use it if leading/trailing spaces are meaningful, such as text values that must be preserved verbatim.

For paths, prefer path APIs:

```powershell
$path = Join-Path -Path './reports' -ChildPath 'report 2026.csv'
$leaf = Split-Path -Path $path -Leaf
$parent = Split-Path -Path $path -Parent

Write-Output "Tên file: $leaf"
Write-Output "Thư mục: $parent"
```

Across Windows and Unix, path separators and provider mechanisms can differ. File-handling cmdlets support `-LiteralPath` to avoid interpreting wildcards when filenames contain special characters.

## 19. Quick Comparison Table Between Bash and PowerShell

| Goal | Bash | PowerShell |
|---|---|---|
| Fallback only when unset | `${v-default}` | Check existence/source then use `if` |
| Fallback when unset or empty | `${v:-default}` | `IsNullOrEmpty` with `if` |
| Fallback when null | No exact `$null` type equivalent | `$v ?? 'default'` (PS7+) |
| Default assignment when unset/empty | `${v:=default}` | `if` + assignment |
| Default assignment when null | Different model | `$v ??= 'default'` (PS7+) |
| Require non-empty | `${v:?message}` | `throw`/validation |
| Length | `${#v}` | `$v.Length` |
| Substring | `${v:offset:length}` | `$v.Substring(offset,length)` |
| Strip file suffix by pattern | `${v%pattern}` | Check `EndsWith`, `Substring`, or path APIs |
| Replace by Bash glob | `${v//pattern/repl}` | No direct equivalent |
| Replace literal string | Mind Bash pattern rules | `$v.Replace(old,new)` |
| Replace by regex | Not basic parameter expansion | `-replace` |
| Case conversion | `${v,,}` / `${v^^}` (Bash 4+) | `ToLowerInvariant` / `ToUpperInvariant` |

Use the table to choose by **intent**, rather than trying to translate operators mechanically one-to-one.

## 20. Bash Lab: Checking Three Variable States

The following exercise modifies no files or profiles; variables are manipulated inside a subshell:

```bash
(
  unset LP_REPORT_DIR
  LP_FORMAT=''

  report_dir=${LP_REPORT_DIR:-./reports}
  format_if_unset=${LP_FORMAT-text}
  format_if_empty=${LP_FORMAT:-text}

  printf 'report_dir=<%s>\n' "$report_dir"
  printf 'format-if-unset=<%s>\n' "$format_if_unset"
  printf 'format-if-empty=<%s>\n' "$format_if_empty"

  filename='report 2026.csv'
  stem=${filename%.csv}
  label=${stem// /_}
  printf 'label=<%s>\n' "$label"
)
```

Expected output:

```text
report_dir=<./reports>
format-if-unset=<>
format-if-empty=<text>
label=<report_2026>
```

Explanation: `LP_REPORT_DIR` is unset so it receives the default; `LP_FORMAT` is set but empty, so `-` preserves empty while `:-` picks `text`.

Test required-variable behavior in a **child shell** to avoid terminating your active shell:

```bash
bash -c 'unset INPUT_FILE; : "${INPUT_FILE:?Thiếu INPUT_FILE}"'
child_status=$?
printf 'Bash con kết thúc với mã: %s\n' "$child_status"
```

The child command is expected to report missing `INPUT_FILE` and return a nonzero exit code. No real input file is needed to practice this error.

## 21. PowerShell Lab: Fallbacks and Output Name Processing

The snippet below uses local exercise variables and does not modify OS environment variables:

```powershell
$inputName = 'report 2026.csv'
$rawFormat = ''

if ([string]::IsNullOrEmpty($rawFormat)) {
    $format = 'text'
}
else {
    $format = $rawFormat
}

if ([string]::IsNullOrWhiteSpace($inputName)) {
    throw 'InputName không được rỗng.'
}

if ($inputName.EndsWith('.csv', [StringComparison]::OrdinalIgnoreCase)) {
    $stem = $inputName.Substring(0, $inputName.Length - 4)
}
else {
    $stem = $inputName
}

$label = $stem.Replace(' ', '_')
Write-Output "Format: $format"
Write-Output "Label: $label"
```

Expected output:

```text
Format: text
Label: report_2026
```

This is a **string-level label transformation**, not renaming a real file. If an application will create a file based on the label, validate the path, permissions, and OS filename rules before writing.

## 22. Common Mistakes

| Symptom | Cause to Check | Remediation |
|---|---|---|
| Empty variable does not get default | Used `-` instead of `:-` | Clarify unset/empty policy |
| Variable modified unintentionally | Used `:=` instead of `:-` | Use a separate result variable if only fallback is desired |
| Script stops due to missing variable | `:?` or `set -u` | Check variable state, error message, and expansion site |
| Whitespace-only string accepted | `:-` does not auto-trim whitespace | Add validation per business rules |
| Extracting last three chars fails | Confused `${v: -3}` with `${v:-3}` | Add a space or use `${v:(-3)}` |
| Suffix removal strips too much | Confused `%`/`%%` or pattern too broad | Test on sample data |
| Regex pattern fails to match in Bash | Parameter expansion uses globs | Rewrite pattern in glob syntax |
| Filename with spaces gets split | Missing quotes after expansion | Use `"$var"` and arrays |
| PowerShell `??` keeps empty string | Operator checks null, not empty | Use `IsNullOrEmpty` |
| PowerShell 5.1 syntax error on `??` | Operator requires 7+ | Use compatible `if` |
| `Substring` throws exception | Invalid offset/length | Check `Length` first |
| Unicode string lengths differ | Bash locale differs from .NET UTF-16 | Specify the unit of measurement |
| Default path points to wrong place | Working directory differs in terminal/CI | Use an explicitly anchored root directory |
| Input parsed as a command | Concatenated strings then called `eval`/`Invoke-Expression` | Pass data as separate arguments |

Diagnose in order: **unset vs. empty → fallback/required policy → operator side effects → shell and version → resulting string → quoting and receiving program → exit status**.

## 23. Principles for Safe and Testable Scripting

1. **Define policy for all three cases: unset/empty/non-empty.** Add whitespace handling if the application rejects whitespace-only strings.
2. **Do not misuse default assignments with side effects.** Bash `:-` returns a value, whereas `:=` mutates the variable; do not mix them up.
3. **Fail clearly before operating on resources.** Validate required strings, then verify file existence, file type, and permissions before writing/deleting/moving.
4. **Preserve argument boundaries.** In Bash, quote variables or use arrays; in PowerShell, use named parameters and appropriate APIs.
5. **Distinguish globs from regex and literal replacement.** These mechanisms have different semantics even when expressions look similar.
6. **Use path APIs when cross-platform support is needed.** Slicing on `/` is not a universal parser for every path format.
7. **Do not expose secrets in logged defaults.** Avoid enabling `set -x` when handling access keys; minimize logging sensitive arguments.
8. **Never re-evaluate data as command code.** Do not use `eval` or `Invoke-Expression` to process defaults, paths, or user strings.
9. **Check versions.** Bash `,,`/`^^` require Bash 4+; PowerShell `??`/`??=` require PowerShell 7+.
10. **Test with boundary data.** Test empty strings, whitespace, filenames with spaces, wildcard characters, Unicode, missing suffixes, and out-of-range offsets.

## 24. Self-Check Questions

1. How do `${x-default}` and `${x:-default}` differ when `x=''`?
2. When should you use `${x:=default}` instead of `${x:-default}`?
3. In what situation do `${x?Missing}` and `${x:?Missing}` differ?
4. What does `${x:+word}` return if `x='0'`? Why?
5. Why does `set -u` not replace checking for empty variables?
6. How does `${v: -3}` differ from `${v:-3}`?
7. Given `v='a:b:c'`, what do `${v#*:}` and `${v##*:}` return?
8. Does `${filename%.csv}` use glob or regex? What happens if there is no `.csv` suffix?
9. Does `${text// /_}` automatically replace tabs and Unicode whitespace?
10. Why must filenames be quoted after parameter expansion?
11. Does `$v ?? 'fallback'` in PowerShell 7 fall back when `$v=''`?
12. How do you write a null/empty fallback compatible with Windows PowerShell 5.1?
13. What does `$PSBoundParameters.ContainsKey('Mode')` tell you beyond reading `$Mode`?
14. How do `.Replace(' ', '_')` and `-replace '\s+', '_'` differ?
15. Do Bash's `${#text}` and .NET's `$text.Length` always count the same units?
16. Why should `eval` and `Invoke-Expression` be avoided with untrusted data?

**Suggested answers:** (1) `-` keeps empty while `:-` picks default; (2) when you want to mutate the variable itself; (3) for empty strings, `:?` errors whereas `?` accepts it; (4) returns `word` because `'0'` is non-empty; (5) `set -u` primarily checks unset; (6) slicing the last three characters vs. fallback; (7) `b:c` and `c`; (8) glob, leaves string unchanged if no match; (9) no, replaces ASCII spaces only; (10) prevents word splitting/globbing; (11) no, checks null only; (12) `if` with `IsNullOrEmpty`; (13) whether the caller explicitly supplied the parameter; (14) literal replacement vs. regex; (15) no, Bash depends on locale while .NET uses UTF-16 code units; (16) risk of turning data into executable code.

**Remember:** default values, required parameters, and string operations all start with identifying **the exact variable state, the right operator, the right pattern language, and the right argument boundaries**. Once you understand the differences between Bash expansions and PowerShell expressions, you can write concise scripts that remain reliable, debuggable, and safe in automation environments.
