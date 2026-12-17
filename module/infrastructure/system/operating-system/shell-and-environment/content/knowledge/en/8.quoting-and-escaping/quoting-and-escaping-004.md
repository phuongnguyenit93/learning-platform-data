# Literal Strings and Expandable Strings in PowerShell

The two lines `'Xin chào, $name'` and `"Xin chào, $name"` look very similar, but they do not have the same meaning in PowerShell. The first line preserves the characters `$name` literally. The second finds the variable named `name` and replaces the reference with the variable's value. If you cannot distinguish these two ways of creating strings, you can print wrong messages, assemble broken paths, corrupt regex patterns, or send unintended arguments to programs.

In the **Quoting and Characters** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson dives into PowerShell's **literal strings** and **expandable strings**. This is the foundation for using quoting, environment variables, paths, pipelines, and scripts safely and testably. Later sections compare PowerShell with Bash because the two shells have different escaping rules.

After this lesson, you will be able to:

- Choose the right single quotes, double quotes, or here-string for each kind of data.
- Distinguish literal characters, variable references, expression interpolation, and escape characters.
- Use doubled quotes, backticks, `$(...)`, and `${name}` in the right context.
- Preserve Windows paths, regexes, JSON, or multi-line text templates when needed.
- Pass strings as arguments to cmdlets and external programs without re-parsing data as commands.
- Diagnose quoting bugs and verify the actual characters a program receives.

## 1. Opening Experiment: Same Source String, Two Results

Open a PowerShell session and run:

```powershell
$name = 'Linh'

Write-Output 'Xin chào, $name'
Write-Output "Xin chào, $name"
```

Output:

```text
Xin chào, $name
Xin chào, Linh
```

PowerShell has these key string-creation syntaxes:

| Syntax | String Type | Main Behavior |
| --- | --- | --- |
| `'content'` | Literal string, single-quoted | Preserves `$` and most content as data |
| `"content"` | Expandable string, double-quoted | Can interpolate variables and expressions |
| `@' ... '@` | Literal here-string | Multi-line content, no interpolation |
| `@" ... "@` | Expandable here-string | Multi-line content, can interpolate |

Single quotes or double quotes are part of **source code syntax**. Once the string is constructed, the outer delimiter quotes themselves are ordinarily **not** part of the final string value.

Even more importantly: **"literal" only describes the step where PowerShell creates the string**. When the value is passed to a JSON parser, regex engine, wildcard-supporting cmdlet, or external program, the next processing layer can still interpret characters inside it.

## 2. Single-Quoted Strings: Preserving Variables, Slashes, and Character Patterns

Single quotes are suitable when you want content unchanged by PowerShell references:

```powershell
$fileName = 'Báo cáo tháng 12.txt'
$priceText = 'Giá: $100'
$pattern = '^\d{4}-\d{2}$'

Write-Output $fileName
Write-Output $priceText
Write-Output $pattern
```

Output:

```text
Báo cáo tháng 12.txt
Giá: $100
^\d{4}-\d{2}$
```

PowerShell does not try to read a variable named `100` and does not turn `\d` into PowerShell syntax. When `$pattern` is passed to a regex engine, the **regex engine** can interpret `\d` and `$` according to its own regex rules.

To place a single quote **inside** a single-quoted string, use two consecutive single quotes:

```powershell
$author = 'O''Reilly'
Write-Output $author
```

Output:

```text
O'Reilly
```

PowerShell treats `''` inside a single-quoted string as a single `'` character. Do not use `\'` out of habit from other languages: backslash is not a general string escape in PowerShell.

## 3. Double-Quoted Strings: Variable Interpolation

With double quotes, PowerShell finds variable references and replaces them with their values when creating the string:

```powershell
$project = 'Atlas'
$build = 42

Write-Output "Dự án $project đang ở bản build $build"
```

Output:

```text
Dự án Atlas đang ở bản build 42
```

For simple variables, `$variable` syntax is usually enough. However, PowerShell does not automatically evaluate arbitrary operations or access arbitrary properties just because they appear immediately after a variable name:

```powershell
$count = 2
Write-Output "Số lượng: $count"
Write-Output "Số lượng tiếp theo: $($count + 1)"
```

Output:

```text
Số lượng: 2
Số lượng tiếp theo: 3
```

In the example above, `$($count + 1)` is a **subexpression**: PowerShell evaluates the expression inside parentheses and inserts the result into the string. That is a clean way to perform calculations inside a message.

## 4. Object Properties Require `$(...)`

PowerShell routinely works with **objects**, not just plain strings. Suppose:

```powershell
$item = [pscustomobject]@{
    Name = 'report.txt'
    Count = 3
}
```

Compare:

```powershell
Write-Output 'Nguyên văn: $item.Name'
Write-Output "Chỉ biến đơn: $item.Name"
Write-Output "Thuộc tính: $($item.Name)"
Write-Output "Tính toán: $($item.Count + 1)"
```

The last two commands print:

```text
Thuộc tính: report.txt
Tính toán: 4
```

In `"Chỉ biến đơn: $item.Name"`, PowerShell can expand only `$item` and keep `.Name` literally, converting the object value to a string via its stringification rules. To **read a property**, write `$($item.Name)`.

You can use this syntax with more complex expressions:

```powershell
Write-Output "Tên tệp: $($item.Name.ToUpperInvariant())"
Write-Output "Tổng: $($item.Count * 2)"
```

A subexpression can contain commands, arithmetic, or method calls. It is **actually evaluated**, not merely character substitution. Avoid placing commands that mutate system state inside a subexpression just to construct a message.

## 5. Variable Names Adjacent to Other Characters: Use `${name}`

Sometimes PowerShell needs to know where a variable name ends. Given a variable:

```powershell
$name = 'Linh'
```

If you want to place a colon immediately after the name, the clear syntax is:

```powershell
Write-Output "${name}: sẵn sàng"
```

Output:

```text
Linh: sẵn sàng
```

Writing `"$name: sẵn sàng"` can cause a parse error because PowerShell tries to interpret the colon as part of scoped or drive-qualified variable syntax. Curly braces in `${name}` clearly delimit **the variable name**.

Similarly, if characters to the right might be treated as part of the name:

```powershell
$version = 'v2'
Write-Output "${version}_final"
```

The result is `v2_final`. When you only need a simple variable with a clear boundary, use `${name}`; when you need property access or an expression, use `$(...)`.

## 6. Interpolating Environment Variables

In PowerShell, regular variables `$name` and environment variables `$env:NAME` belong to different scopes/namespaces:

```powershell
$mode = 'local'
$env:APP_MODE = 'development'

Write-Output "Biến PowerShell: $mode"
Write-Output "Biến môi trường: $env:APP_MODE"
```

Output:

```text
Biến PowerShell: local
Biến môi trường: development
```

If you replace double quotes with single quotes:

```powershell
Write-Output 'Biến môi trường: $env:APP_MODE'
```

PowerShell preserves the characters `$env:APP_MODE` literally instead of reading the environment. When you need to call a method on an environment variable's value inside a string, use a subexpression:

```powershell
Write-Output "Chế độ viết hoa: $($env:APP_MODE.ToUpperInvariant())"
```

In cross-platform scripts, note that environment variable names are generally **case-insensitive on Windows**, but **case-sensitive on Linux/macOS**. Quoting rules do not change that.

## 7. The Backtick Is PowerShell's Escape Character

Unlike Bash, PowerShell uses the **backtick** to represent many escape characters. Inside double-quoted strings, a backtick can protect `$`, double quotes, and produce control characters:

```powershell
$name = 'Linh'

Write-Output "Có nội suy: $name"
Write-Output "Không nội suy: `$name"
Write-Output "Có dấu nháy: `"PowerShell`""
Write-Output "Dòng một`nDòng hai"
Write-Output "Cột A`tCột B"
```

Illustrative output:

```text
Có nội suy: Linh
Không nội suy: $name
Có dấu nháy: "PowerShell"
Dòng một
Dòng hai
Cột A    Cột B
```

Some commonly used escapes in expandable strings:

| PowerShell Syntax | Effect |
| --- | --- |
| ``"` | Inserts a double quote |
| ``$` | Inserts `$` without starting interpolation |
| ```` | Inserts one backtick character |
| ``n` | Newline (*line feed*) |
| ``r` | Carriage return |
| ``t` | Tab |
| ``0` | NUL character |

Common point of confusion: `\n` and `\t` are **not** PowerShell string escapes for newline and tab. Backslashes in PowerShell strings are normally kept as data. For a newline in an expandable string, use a backtick followed by `n`.

A backtick also appears in PowerShell's **line continuation** syntax when placed at the end of a line under specific conditions. That style is error-prone if spaces follow the backtick or the syntax is edited. For long commands, prefer clear multi-line structures where the syntax allows rather than overusing backtick line continuation.

## 8. Inside Single-Quoted Strings, Backticks Usually Do Not Trigger Escapes

Compare:

```powershell
Write-Output 'A`nB'
Write-Output "A`nB"
```

The first command creates a single line with four characters: `A`, backtick, `n`, and `B`. The second creates `A`, a real newline, and then `B`.

Similarly:

```powershell
Write-Output 'Giá $10'
Write-Output "Giá `$10"
```

Both produce the value `Giá $10`. If most of the text **does not need interpolation**, single quotes are usually simpler because you do not need to escape multiple `$` characters.

**Do not rely on terminal appearance** to distinguish a real tab, a real newline, or a two-character string. Later sections use string length and character codes to verify.

## 9. Placing Quotes Inside a String

A single-quoted string can contain double quotes without escaping:

```powershell
$message = 'Cô ấy nói "Xin chào"'
```

A double-quoted string can contain single quotes:

```powershell
$author = "O'Reilly"
```

If you must include the **same kind of quote** inside, follow PowerShell's rules:

```powershell
# Double the single quote
$author = 'O''Reilly'

# Backtick before double quote
$message = "Cô ấy nói `"Xin chào`""
```

In both cases, the escape mechanism belongs to **PowerShell source syntax**, not to the final string value.

A common mistake is copying `\"` from JavaScript, Python, or JSON into PowerShell. In PowerShell strings, a backslash is not a general escape for double quotes. When interpolation is unnecessary, wrapping text containing double quotes in single quotes is usually much easier to read.

## 10. Windows Paths and Backslashes

A typical Windows path does not need doubled `\` characters just because it appears in a PowerShell string:

```powershell
$folder = 'C:\Work Files\Reports'
$fileName = 'Báo cáo cuối kỳ.txt'
$filePath = Join-Path -Path $folder -ChildPath $fileName

Write-Output $filePath
```

In PowerShell on Windows, the output is typically:

```text
C:\Work Files\Reports\Báo cáo cuối kỳ.txt
```

Expandable strings also preserve backslashes:

```powershell
$folderName = 'Reports'
Write-Output "C:\Work Files\$folderName\2026"
```

The result is `C:\Work Files\Reports\2026`. PowerShell interpolates `$folderName`, while the backslashes are not string escapes.

However, **string construction** differs from **how a cmdlet processes a path**:

```powershell
$file = '.\report[1].txt'

# May interpret [1] as a wildcard
Get-Item -Path $file

# Accurately handles names containing brackets
Get-Item -LiteralPath $file
```

`-LiteralPath` tells the cmdlet not to interpret wildcards in that path parameter. Single quotes by themselves **cannot replace** `-LiteralPath` when a cmdlet applies wildcard rules.

## 11. Literal Here-Strings for Multi-Line Text

When data is long and contains many quotes, PowerShell provides **here-strings**. A literal here-string uses the pair `@'` and `'@`:

```powershell
$template = @'
Xin chào, $name
Đường dẫn: C:\Reports\report[1].txt
Văn bản này chứa "nháy kép" và $schema.
'@

Write-Output $template
```

`$name` and `$schema` are preserved verbatim without interpolation. This is a good choice when storing a template for later processing or displaying verbatim text.

Key points to remember:

1. The opening `@'` must be followed immediately by a **newline**.
2. Content is written on subsequent lines; ordinary quotes in the body need no escaping.
3. Place the closing `'@` on its own line, typically at column 1 for broad compatibility across PowerShell versions.
4. Whitespace and line breaks inside the body are **string data**; verify carefully if the target format requires exact formatting.

A here-string only creates a string value. It does not automatically run PowerShell commands appearing as text in its body.

## 12. Expandable Here-Strings for Templates with Variables

To inject dynamic values into a multi-line block, use `@"` ... `"@`:

```powershell
$name = 'Linh'
$project = 'Atlas'

$message = @"
Xin chào, $name!
Dự án: $project
Ngày tạo: $(Get-Date -Format 'yyyy-MM-dd')
"@

Write-Output $message
```

Variables and subexpressions are evaluated when the expandable here-string is constructed. The actual date depends on when it runs.

| Form | Expands `$name`? | Typical Use Case |
| --- | --- | --- |
| `@' ... '@` | No | Verbatim templates, JSON with `$schema` keys, regex patterns |
| `@" ... "@` | Yes | Multi-line emails/reports containing dynamic data |

Inside an expandable here-string, to interpolate **properties**, still use `$($object.Property)` rather than assuming `$object.Property` will be parsed as a whole. When a text block contains many literal `$` signs not meant for interpolation, choose the literal form to reduce errors.

## 13. A String Can Pass Through Multiple Syntax Layers

A PowerShell string is often not the end of processing. It can be passed to a JSON parser, regex engine, or external program:

```mermaid
flowchart TD
    A[PowerShell code] --> B[PowerShell creates string value]
    B --> C[Cmdlet or program receives string]
    C --> D[JSON / regex / CLI / path parser]
    D --> E[Result]
```

For example, JSON has its own **backslash** escaping rules:

```powershell
$json = @'
{
  "price": "$100",
  "folder": "C:\\Work Files\\Reports"
}
'@

$data = $json | ConvertFrom-Json
Write-Output $data.price
Write-Output $data.folder
```

The literal here-string preserves the exact `$100` and `\\` characters you wrote. When the JSON parser processes the string, `\\` inside a JSON string produces one backslash, so the `folder` property becomes `C:\Work Files\Reports`. The doubled backslashes in the JSON source are required by **JSON**, not by PowerShell.

For regular expressions:

```powershell
$pattern = '^\d{4}-\d{2}$'
'2026-12' -match $pattern
```

The command returns `True`. Single quotes preserve the regex syntax; then the **regex engine** interprets `\d`, `{4}`, and the `$` anchor. If double quotes were used carelessly, PowerShell interpolation could alter the pattern.

**Rule:** know **which layer** interprets each character. A string constructed properly in PowerShell can still be interpreted differently by a downstream parser.

## 14. Passing Strings to External Programs

Suppose you need to run a tool whose path contains spaces and pass an input file whose path also contains spaces:

```powershell
$tool = 'C:\Tools Folder\tool.exe'
$inputFile = 'C:\Work Files\Báo cáo cuối kỳ.txt'

& $tool '--input' $inputFile
```

`&` is PowerShell's **call operator**; `$tool` is the program path and `$inputFile` is the argument value. The paths here are illustrative and must be replaced with real files on your machine.

If you need to build a flexible argument list:

```powershell
$arguments = @('--input', 'C:\Work Files\Báo cáo cuối kỳ.txt')
& $tool @arguments
```

`@arguments` in a command invocation position is **splatting** syntax to pass array elements individually. This differs from concatenating everything into one command string to be re-parsed.

Avoid doing this with untrusted data:

```powershell
# Do not use Invoke-Expression to run a string concatenated from paths/arguments
$commandText = "$tool --input $inputFile"
```

Passing a data-concatenated string to `Invoke-Expression` can cause special characters to be re-interpreted as **command code**. Prefer specifying the program explicitly and passing arguments as data.

Additional note: how PowerShell passes arguments to **native programs** on Windows differs between Windows PowerShell 5.1 and newer PowerShell versions, especially with empty arguments or embedded quotes. When suspecting quoting bugs at this layer, check the PowerShell version and the actual arguments received by the target program; do not treat `Write-Output` output as the sole proof.

## 15. Comparing with Bash: Do Not Copy Escaping Rules

Bash and PowerShell both support single and double quotes, but differ in many ways:

| Need | PowerShell | Bash |
| --- | --- | --- |
| Keep `$name` literal | `'$name'` | `'$name'` |
| Interpolate variable `name` | `"$name"` | `"$name"` |
| Single quote inside single-quoted string | `'I''m ready'` | Can use `"I'm ready"` when appropriate |
| Insert newline into string | `"A`nB"` | `$'A\nB'` |
| Read object property in string | `"$($item.Name)"` | No equivalent object property interpolation |
| Common escape | Backtick | Backslash in appropriate contexts |

Specifically, `$(...)` does not have the same meaning:

- In **PowerShell**, this is a **subexpression** to evaluate an expression/pipeline.
- In **Bash**, this is **command substitution**, capturing a command's output.

Furthermore, in Bash `"$path"` is usually necessary to keep a variable's value as a single argument and avoid word splitting/globbing; in PowerShell, word splitting and argument passing work differently, so you cannot mechanically copy Bash syntax.

## 16. Common Errors and How to Fix Them

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| Prints literal `$name` instead of value | Used single quotes | Use double quotes when interpolation is needed |
| `$` character treated as a variable | Used double quotes when literal was wanted | Use single quotes or escape with a backtick |
| `"$item.Name"` does not print property | Only `$item` was expanded | Use `"$($item.Name)"` |
| `"$name: ..."` causes error | Variable name boundary unclear | Use `"${name}: ..."` |
| `\n` does not create a newline | Used another language's escape | Use backtick + `n` in an expandable string |
| `-Path` treats `[1]` as a wildcard | Cmdlet parses pattern after string creation | Use `-LiteralPath` if supported |
| JSON containing Windows path is invalid | JSON has its own escaping rules | Escape backslashes per JSON syntax |
| Concatenated command string parsed wrong | Re-evaluated string as a command | Use `&` and separate arguments |
| Here-string fails to close | Opening/closing markers on wrong lines | Put markers on their own lines with valid syntax |

Many errors in the table cannot be fixed merely by adding more quotes. Determine whether the cause lies in the **PowerShell parser**, the cmdlet, the native program, or a downstream data format.

## 17. Inspecting Strings to Verify Actual Characters

For tabs and newlines, terminal display alone is sometimes unclear. You can inspect string length and character codes:

```powershell
$text = "A`tB"

Write-Output "Độ dài: $($text.Length)"
$text.ToCharArray() |
    ForEach-Object { [int][char]$_ }
```

The example creates a three-character string: `A`, tab, and `B`. Its length is **3**; the corresponding character codes are `65`, `9`, and `66`.

When verifying interpolation:

```powershell
$name = 'Linh'
$literal = 'Xin chào, $name'
$expanded = "Xin chào, $name"

$literal -eq 'Xin chào, $name'
$expanded -eq 'Xin chào, Linh'
```

Both comparisons return `True`. PowerShell's `-eq` operator is ordinarily case-insensitive for string comparisons; if you need a **case-sensitive** check, use `-ceq`.

Do not print the entire environment or tokens to debug quoting. Inspect **lengths**, data types, and non-sensitive test values rather than exposing secrets.

## 18. Diagnostic Workflow for Interpolation Bugs

When a command produces the wrong string, trace step by step:

1. **Identify the exact shell and version:** PowerShell, legacy Windows PowerShell, or Bash?
2. **Look at the string delimiters:** single quotes, double quotes, literal here-string, or expandable here-string?
3. **Identify where interpolation is needed:** which text should keep literal `$`, and which variables should be substituted?
4. **Check expressions:** use `$(...)` for properties/calculations; use `${name}` to separate a variable name from trailing characters.
5. **Check escapes:** PowerShell's backtick differs from the backslash of Bash, JSON, and many other languages.
6. **Identify the next layer:** does the cmdlet support wildcards, or does the string enter a regex/JSON/other parser?
7. **Inspect the final value:** print a test value, measure length, or inspect character codes if tabs/newlines are present.
8. **Verify native argument passing:** avoid `Invoke-Expression`; pass individual arguments and inspect the value received by the program.

If an error happens only inside an IDE integrated terminal or Run/Debug configuration, also check the **CWD**, process environment, and the PowerShell version used by that execution path. Proper quoting cannot substitute for an unset process variable or a mislocated relative path.

## 19. Practice Exercises

**Exercise 1 — Predict the output.** Assign `$name = 'Minh'`. Predict the results of `'Hello $name'` and `"Hello $name"` before running them.

**Exercise 2 — Inner quotes.** Construct the exact string `O'Reilly nói "Hello"` in two ways: using outer single quotes and using outer double quotes. Explain which characters must be escaped.

**Exercise 3 — Properties.** Create an object with `Name = 'report.txt'`. Compare `"$item.Name"` and `"$($item.Name)"`.

**Exercise 4 — Variable name boundaries.** Given `$name = 'An'`, construct the exact string `An: sẵn sàng` using `${name}`.

**Exercise 5 — Literal dollar sign.** Construct a string containing `Giá $10` using both single quotes and double quotes; explain why the double-quoted version requires escaping.

**Exercise 6 — Inspecting a tab.** Compare `'A`tB'` with `"A`tB"` by checking string lengths and character codes.

**Exercise 7 — Here-string.** Create a multi-line JSON block containing `"$schema"` and a Windows path. Explain why a literal here-string avoids unwanted interpolation while JSON still requires backslash escaping.

**Exercise 8 — Path with brackets.** Assuming `.\report[1].txt` exists, write a command to read that exact file with `Get-Content` without letting `[1]` act as a wildcard.

**Exercise 9 — Invoking an external program.** With a tool at `C:\Tools Folder\tool.exe` and data at `C:\Work Files\report.txt`, use `&` to pass two arguments `--input` and the file path; explain why `Invoke-Expression` should not be used.

**Exercise 10 — Comparing two shells.** Name three differences in escaping between Bash and PowerShell, including the meaning of `$(...)`.

## 20. Takeaways

- **Single quotes create literal strings**: preserve `$name` and backslashes; double `''` to include a single quote.
- **Double quotes create expandable strings**: interpolate variables, support `$(...)`, and escape using backticks.
- **Properties/calculations require `$(...)`**; variable boundaries adjacent to characters can be written `${name}`.
- **Backtick is PowerShell's escape**: `\n` is not equivalent to PowerShell's newline syntax.
- **Literal here-strings** `@' ... '@` suit text needing no interpolation; **expandable here-strings** `@" ... "@` suit multi-line templates with variables.
- **Quoting does not disable downstream parsers**: cmdlet `-Path`, JSON, regex, and native programs each have their own rules.
- **Pass arguments as data**, do not use `Invoke-Expression` with strings concatenated from untrusted input.
- **Verify actual values** with test runs, string lengths, and character codes when content contains tabs, newlines, or special characters.

Mastering literal and expandable strings helps you write clearer PowerShell, pass variables and paths accurately, reduce quoting bugs, and keep automation scripts safe and diagnosable when coordinating with Bash or external programs.
