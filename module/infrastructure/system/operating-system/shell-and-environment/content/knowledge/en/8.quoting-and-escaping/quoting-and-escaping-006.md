# Whitespace, Newlines, and Control Characters

## 1. Why Do "Invisible" Characters Matter?

A command-line bug can come from characters the naked eye cannot tell apart: spaces, tabs, newlines, carriage returns, or terminal control codes. Two paths that look identical can contain different bytes; a variable thought to hold one line can contain a newline; a harmless-looking log entry can contain control sequences that alter how the terminal displays text.

Example in Bash:

```bash
filename='báo cáo cuối năm.txt'
printf '<%s>\n' "$filename"
```

The double quotes around `"$filename"` keep the entire filename as **one argument**. Without quotes, Bash can split the value on spaces, tabs, or newlines, and then apply filename pattern expansion.

This lesson sits in the **Quoting and Characters** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. While mastering shells, paths, quoting, environment variables, I/O streams, pipelines, exit codes, and Bash/PowerShell automation, you need to understand precisely when the shell interprets characters, when data is kept intact, and when an application or terminal interprets data at another layer.

After this lesson, you will be able to:

- Distinguish space, tab, LF, CR, CRLF, NUL, and several terminal control characters.
- Use quoting/escaping appropriately for the context in Bash and PowerShell.
- Create and inspect real newline characters, avoiding confusing the literal text `\n` with a newline byte.
- Read line by line without losing backslashes or unwanted whitespace.
- Handle filenames containing spaces, tabs, or newlines using NUL-delimited path lists when appropriate.
- Recognize CRLF issues in scripts and data files without blindly converting files and losing data.
- Prevent untrusted content from manipulating terminal display or breaking log structure.

## 2. Character Reference Table

| Character | Common Notation | Byte Value in ASCII/UTF-8 | Role |
|---|---|---|---|
| Ordinary space | SPACE | `0x20` | Separates words in many shell syntaxes |
| Horizontal tab | TAB, `\t` | `0x09` | Whitespace; sometimes delimits columns |
| Line feed | LF, `\n` | `0x0A` | Line terminator on Unix; used in many protocols |
| Carriage return | CR, `\r` | `0x0D` | Returns to start of line; paired with LF in CRLF |
| Line-ending pair | CRLF, `\r\n` | `0x0D 0x0A` | Commonly found in Windows text files |
| Null byte | NUL, `\0` | `0x00` | Safe delimiter in certain filename-handling protocols |
| Escape | ESC, `\x1b` | `0x1B` | Begins many ANSI terminal control sequences |
| Bell | BEL, `\a` | `0x07` | Historical audio/bell signal |
| Backspace | BS, `\b` | `0x08` | Moves cursor backward in some contexts |

Notations like `\n` or `\t` **do not automatically turn into real characters in every language**. They are documentation notations and escape syntax **only when supported by the corresponding parser**. For example, in Bash `'a\nb'` contains ordinary `\` and `n` characters, whereas `$'a\nb'` contains a real LF.

Beyond ASCII, there are Unicode whitespace characters such as non-breaking space (NBSP, U+00A0), narrow no-break space, ideographic space, and invisible formatting characters. They are not necessarily treated like an ASCII space by every shell, tool, or field-splitting rule. Do not judge two values equal based solely on how they look on screen.

**Note on encoding:** the table above lists ASCII characters inside UTF-8 text. A Vietnamese character typically uses multiple UTF-8 bytes, yet does not magically become a tab/LF or control character. Unicode code points, bytes, and displayed characters are distinct concepts.

## 3. Four Layers That Can Change Character Meaning

| Layer | Situation | What to Distinguish |
|---|---|---|
| **Shell parser** | You enter commands, quotes, `;`, `|`, backslashes | Determines word splitting, variable expansion, and operator recognition |
| **Argument passing** | Shell or process-creation API passes parameters | An argument can contain spaces/real LF and still remain one value |
| **Application data processing** | `read`, `grep`, CSV/JSON parser, custom program | The application decides what constitutes a column, line, or value |
| **Output device/terminal** | Printing text with CR, ESC, backspace | Terminal can move cursor, change colors, or overwrite displayed text |

```mermaid
flowchart TD
    A["Input data contains special characters"] --> B["Shell reads syntax and quoting"]
    B --> C["Arguments / stdin passed to program"]
    C --> D["Application parses data per its own format"]
    D --> E["stdout / stderr"]
    E --> F["Terminal or log tool interprets output"]
    B -. "quotes preserve argument boundaries" .-> C
    D -. "LF/CRLF depends on format" .-> E
```

Quoting prevents the shell from misinterpreting data as **shell syntax**, but does not necessarily stop the **target application** from interpreting a string as an option, a newline as a record boundary, or a terminal from interpreting ESC sequences as control codes.

## 4. Bash: Unquoted, Single Quotes, and Double Quotes

Compare three ways of passing data in Bash:

```bash
name='tệp có dấu cách.txt'

printf '<%s>\n' $name       # usually becomes multiple arguments
printf '<%s>\n' "$name"     # one argument
printf '<%s>\n' '$name'     # prints literal $name
```

- **Unquoted:** the result of many expansions can undergo *word splitting* and *pathname expansion* (globbing).
- **Single quotes `'...'`:** keeps content verbatim; no variable expansion or command substitution. A single quote cannot appear directly inside a standard Bash single-quoted string without appropriately closing/reopening it.
- **Double quotes `"..."`:** allows expansion of certain expressions such as `$name`, while keeping the result as one field per Bash rules; does not split on variable whitespace as unquoted expansion does.

Another example:

```bash
value='alpha beta'
printf '[%s]\n' "$value"   # [alpha beta]
printf '[%s]\n' '$value'   # [$value]
```

Putting double quotes around variables is an important habit for paths and script parameters. Yet when writing scripts handling lists, understand that `"$@"` has special behavior: it preserves **each positional parameter as a separate argument**, without merging them all into one string.

### Backslash outside quotes in Bash

Bash lets a backslash escape the immediately following character in many contexts:

```bash
printf '<%s>\n' file\ name.txt
```

That command passes one argument `file name.txt`. For data coming from variables, avoid "manually inserting backslashes into the string" hoping Bash will re-parse them like hand-typed input. The shell normally **does not re-run full syntax parsing** on the result of a variable expansion. Using quotes at the variable expansion site or an argument array is clearer.

## 5. Bash: Literal `\n` Text vs. Real LF Differ

This is the easiest mistake to make when handling strings:

```bash
literal='a\nb'      # characters a, backslash, n, b
with_lf=$'a\nb'     # characters a, LF, b

printf '<%s>\n' "$literal"
printf '<%s>\n' "$with_lf"
```

In Bash, `$'...'` syntax is called **ANSI-C quoting**, supporting escapes like `\n`, `\r`, `\t`, `\\`, `\xHH`, and some Unicode forms. Ordinary Bash double quotes do **not** convert the two characters `\` and `n` into LF.

To generate one or multiple lines, prefer `printf` with a **fixed format string**:

```bash
printf 'dong mot\ndong hai\n'
name='Lan'
printf 'ten=<%s>\n' "$name"
```

`printf`'s format string interprets escapes like `\n`; values passed to `%s` are printed as data, not re-interpreted as a **format string**.

Avoid:

```bash
# Unsafe if format is controlled by someone else:
# printf "$untrusted_value"
```

If input contains `%s`, `%b`, or other format specifiers, it can alter `printf`'s behavior. The safe pattern to print a value is `printf '%s\n' "$untrusted_value"`.

### Why shouldn't you rely on `echo -e`?

Depending on the shell and system, `echo` can treat `-n`, `-e`, and backslashes under different rules. In scripts needing consistency, `printf` is much easier to verify. For instance, `printf '%s\n' "$value"` prints the exact data followed by one LF, whereas `printf '%b' "$value"` **intentionally interprets backslash escapes inside the argument** and should only be used when that behavior is desired on trusted data.

## 6. Bash: Tab, CR, LF, and Observing Bytes

You can use `%s` to print values containing control characters and inspect bytes with a tool like `od`:

```bash
text=$'A\tB\r\nC\n'
printf '%s' "$text" | od -An -tx1
```

The expected bytes at the start are:

```text
41 09 42 0d 0a 43 0a
```

In the example, `A` is `0x41`, tab is `0x09`, `B` is `0x42`, CRLF is `0x0D 0x0A`, and the trailing LF is `0x0A`. `od` displays bytes to verify differences invisible to the eye. Spacing or column formatting in the output can vary by tool.

Using `LC_ALL=C` with some byte-processing tools can keep character-classification behavior consistent with the C locale, but **you should not change the entire session's locale** just to inspect bytes, nor assume all Unicode character operations behave identically under the C locale.

### Intentionally creating CRLF

```bash
printf 'first\r\nsecond\r\n' > ./lesson-crlf.txt
```

This file has CRLF between and at the end of lines. On Unix, if read by a simple tool that splits only on LF, a `\r` character remains at the end of each data line. If the file is only for practice, delete it deliberately after inspecting; do not run bulk conversion commands on real unbacked-up data.

## 7. IFS and Word Splitting: Why Whitespace Easily Breaks Data

Bash uses the `IFS` (*Internal Field Separator*) variable in several field-splitting operations, notably processing **unquoted** expansion results and the `read` builtin.

By default, `IFS` usually contains space, tab, and LF. However, that **does not mean** Bash splits every string everywhere: splitting depends on context and quoting.

```bash
value=$'mot\thai\nba'

printf '<%s>\n' $value      # fields can be split apart
printf '<%s>\n' "$value"    # exactly one argument containing real tab and LF
```

The two usages mean different things: the first lets the expansion undergo word splitting, while the second explicitly preserves the data intact.

**Be careful changing IFS session-wide:** many loops and reads can be affected. When you need to adjust it for a single read, assign `IFS=` right on the `read` command rather than mutating the global variable.

### Do not use whitespace splitting to handle path lists

For a filename `báo cáo năm 2026.txt`, a loop like this fails easily:

```bash
# Do not use for arbitrary filenames:
# for f in $(ls); do ...; done
```

Command substitution can cause output to be split on IFS and globbed. Filenames with spaces, tabs, or newlines will not be preserved. More reliable methods are proper path globbing or NUL-delimited lists.

## 8. Bash: Reading Line by Line While Preserving Whitespace and Backslashes

The `read` builtin is commonly used to get one line from stdin. To preserve leading/trailing whitespace and not interpret backslashes, use:

```bash
while IFS= read -r line || [[ -n $line ]]; do
  printf 'Dòng: <%s>\n' "$line"
done < ./input.txt
```

Breakdown of each part:

- `IFS=`: prevents stripping leading/trailing whitespace via IFS rules during this read.
- `read -r`: prevents `read` from treating backslashes as escapes.
- `line`: stores the line content **without the delimiting LF character**.
- `|| [[ -n $line ]]`: handles a final line that lacks a trailing LF yet still has content.
- `< ./input.txt`: redirects the file into the loop's stdin without reading `cat`'s output and splitting it.

This pattern suits ordinary line-based text files, not preserving **arbitrary bytes**. Notably, lines with CRLF keep `\r` before LF inside `line` when using Bash on Unix; variables can store other control characters, but Bash variables cannot hold NUL.

### When should you strip trailing CR?

If the input format is **known** to use CRLF and you need each line's content without CR, you can strip a trailing CR:

```bash
while IFS= read -r line || [[ -n $line ]]; do
  line=${line%$'\r'}
  printf 'Nội dung: <%s>\n' "$line"
done < ./input-crlf.txt
```

`${line%$'\r'}` removes only one CR **at the end of the value**, if present; unlike deleting every CR in a file. However, if a trailing CR is actually meaningful protocol data, this operation also loses data. Normalize only after confirming the file format.

## 9. Command Substitution and the Disappearance of Trailing LF

In Bash, `$(...)` captures a command's stdout as a value. However, **command substitution strips consecutive trailing LFs from the output**. This is a shell rule, not a `printf` bug:

```bash
captured="$(printf 'first\n\n')"
printf '%s' "$captured" | od -An -tx1
```

`captured` contains only `first`; the two trailing LFs were removed when command substitution completed. Internal LFs inside the string can still be kept.

If a program must pass data **byte-for-byte**, do not capture arbitrary output via command substitution expecting to recover every trailing LF or NUL. Instead, use files, pipes, or an appropriate stream/byte API.

When the goal is simply capturing a single-line text value, Bash stripping trailing LFs can be convenient. Still, distinguish **capturing a text value** from **copying raw data verbatim**.

## 10. NUL Is Not LF: Special Boundaries of Unix Filenames

On POSIX-style filesystems, a single path component's name can contain spaces, tabs, and even LF; the two bytes **that cannot exist inside a component name** are NUL (`0x00`) and `/` (`0x2F`). Thus, a file list delimited **only by LF** is unsafe for arbitrary valid filenames.

NUL is typically chosen to delimit paths because a filename cannot contain NUL. This differs from a text file whose lines are separated by LF.

| Way of Passing File Lists | Preserves Names with LF? | Remarks |
|---|---|---|
| `ls` then split by line | Unreliable | Output is for human reading and varies by format |
| `find ... -print` then `read` line by line | No | LF in a name is treated as end of record |
| `find ... -print0` then NUL-delimited read | Yes, when both tools support it | Suitable for arbitrary POSIX paths |
| Globbing in Bash then handling each quoted element | Yes | Use when recursive traversal is unnecessary |
| argv array of a process-creation API | Yes, except NUL is forbidden in arguments | Does not collapse list into a string to re-split |

### Bash example processing NUL-delimited paths

```bash
find . -type f -print0 |
while IFS= read -r -d '' path; do
  printf 'File: <%q>\n' "$path"
done
```

In Bash, `read -d ''` uses NUL as the delimiter. `printf '%q'` produces a Bash-escaped representation for observation instead of printing a filename's raw LF or control characters straight to the terminal. The output is still a **debug representation** and should not automatically be re-parsed with `eval`.

Because the loop above receives input via a pipeline, it can run in a subshell depending on Bash settings; incrementing a counter inside does not necessarily update the variable in the parent shell. If you need loop state preserved in the current shell, in Bash you can use process substitution:

```bash
count=0
while IFS= read -r -d '' path; do
  ((count+=1))
done < <(find . -type f -print0)
printf 'Đếm được %s file\n' "$count"
```

Process substitution `< <(...)` is Bash syntax, not general POSIX `sh` syntax. `find -print0` is supported by many implementations, though you should check on the target platform. Do not use this count result as the basis for deleting files without verifying the exact traversal scope.

## 11. NUL and Limitations of Variables, Arguments, and Environment

Bash variables **cannot store NUL bytes** as part of a value. Likewise, in the usual process argument/environment string model, NUL is reserved as the string terminator. You cannot use an environment variable to pass an arbitrary binary buffer containing NUL and expect the data to remain intact.

Example:

```bash
# The following only illustrates that NUL is unsuitable as variable data:
# binary="$(printf 'A\0B')"
```

For binary data, pass it through a pipe, file descriptor, file, or an API accepting a byte array. Do not convert NULs to newlines to store Unix filenames: LF can be a valid part of a filename, making the list ambiguous.

PowerShell has .NET strings and can represent null characters in some contexts, yet that **does not mean** every native argument-passing API or process environment accepts strings containing NUL. When bytes must be passed, use streams/byte arrays rather than relying on command-line strings.

## 12. PowerShell: Single Quotes, Double Quotes, and Backtick Escapes

PowerShell does not use Bash's ANSI-C quoting `$'...'`. Basic rules:

- Single quotes `'...'` create **literal strings**: no variable interpolation; to include a single quote inside, double it `''`.
- Double quotes `"..."` allow variable interpolation and **backtick** escape sequences, such as backtick + `n`, `r`, or `t`.
- In PowerShell, the backtick is the escape character in certain contexts; it is **not** identical to Bash's backslash and is easily obscured at the end of a line.

```powershell
$name = 'Lan'
Write-Output 'Xin chào $name'  # literal $name
Write-Output "Xin chào $name"  # interpolates to Lan

$literal = 'A`tB'
$tabbed = "A`tB"
$withLf = "Dòng 1`nDòng 2"
$withCrLf = "Dòng 1`r`nDòng 2"
```

After PowerShell parses these, `$literal` contains a backtick and `t`, whereas `$tabbed` contains a real tab. `$withLf` has a real LF and `$withCrLf` has CRLF. In PowerShell syntax, the backtick acts as an escape inside **double-quoted** strings, completely different from literal single quotes.

### Expression interpolation in PowerShell

To access properties or complex expressions inside a double-quoted string, use `$(...)`:

```powershell
$person = [pscustomobject]@{ Name = 'Lan' }
Write-Output "Tên: $($person.Name)"
```

This is **PowerShell syntax**, not Bash's command substitution `$(...)`. Trying to copy Bash quoting verbatim into PowerShell easily produces strings containing unwanted escapes.

### Avoid trailing backticks when cleaner options exist

PowerShell allows backticks for line continuation in some cases, yet a single space after a trailing backtick breaks it. In scripts with pipelines, commas, parentheses, or suitable operators, you can usually wrap lines naturally without trailing backtick continuations. Prefer readable, testable expressions.

## 13. PowerShell: Control Characters in Strings and Observing Bytes

To inspect UTF-8 bytes, use .NET libraries:

```powershell
$text = "A`tB`r`nC`n"
$bytes = [System.Text.Encoding]::UTF8.GetBytes($text)
$hex = ($bytes | ForEach-Object { $_.ToString('X2') }) -join ' '
Write-Output $hex
```

Expected output:

```text
41 09 42 0D 0A 43 0A
```

Converting to bytes confirms actual data rather than guessing from terminal rendering. Non-ASCII Unicode input produces multi-byte UTF-8 sequences; do not confuse byte count with character length or visible character count.

To include literal double quotes inside an expandable string, escape with a backtick or use outer single quotes:

```powershell
Write-Output "Người dùng nói: `"Xin chào`""
Write-Output 'Người dùng nói: "Xin chào"'
Write-Output 'That''s correct'
```

Do not pass untrusted user strings through `Invoke-Expression` just to "decode escapes." If input is string data, pass it as a parameter or use an appropriate API.

## 14. PowerShell: Reading File Lines with Get-Content and Preserving Content

PowerShell provides ways to read files with varying degrees of line preservation.

```powershell
# Assumes file exists: ./example.txt
$lines = Get-Content -LiteralPath './example.txt'
$text = Get-Content -LiteralPath './example.txt' -Raw
```

- By default, `Get-Content` outputs **line by line** and strips line-ending characters from the resulting string objects.
- `Get-Content -Raw` reads content as **one string** (per the decoded encoding), typically preserving existing line-ending characters in the file.
- Both are **text** reading methods, not mechanisms to preserve every raw byte—especially with varying encodings or binary data.
- When exact bytes are needed, you can use `[System.IO.File]::ReadAllBytes(path)`.

If data may contain mixed LF or CRLF, distinguish line counting from byte counting. Use `-Raw` when you need to verify line format before modifying data.

A CRLF file read with `-Raw` can be checked:

```powershell
$content = Get-Content -LiteralPath './example.txt' -Raw
$hasCrLf = $content.Contains("`r`n")
Write-Output "Có CRLF: $hasCrLf"
```

If you want to split text into lines intentionally, define a clear policy for LF, CRLF, and lone CR. Using regex `-split '\r?\n'` handles LF and CRLF, but does not recognize all line-ending forms and can yield a trailing empty element when text ends with LF.

## 15. LF, CRLF, and Scripts That "Look Right Yet Fail to Run"

On Unix, a script with CRLF can fail with a confusing error:

```text
/usr/bin/env: 'bash\r': No such file or directory
```

This is an example message when the shebang or interpreter path is affected by a CR from a CRLF line. If the actual file starts with `#!/usr/bin/env bash` ending with CRLF, some execution paths pass the interpreter name with trailing CR to `env`, reporting not found. The exact message depends on the environment.

In Bash, a variable read from a CRLF file can contain a trailing CR:

```bash
IFS= read -r value < ./value-crlf.txt
printf '%s' "$value" | od -An -tx1
```

If the file contains `hello` with CRLF, the last byte of `value` can be `0d`. The string `hello\r` does not equal `hello`, even if the terminal makes them hard to tell apart.

### Do not convert CRLF to LF blindly

Before altering line endings, know whether a file is a **script**, **text config**, **CSV**, **network protocol payload**, or **binary data**. HTTP, certain file formats, and many protocols explicitly specify CRLF; replacing every `\r\n` with `\n` can break the format.

When converting text whose encoding and newline rules are confirmed, inspect the diff and output data. Avoid running commands that strip every CR across arbitrary files, because standalone CRs can be valid data or required formatting.

In PowerShell, some cmdlets write files with differing default encodings and line endings between Windows PowerShell 5.1 and PowerShell 7+. `Set-Content`/`Out-File` can append a newline by default; use `-NoNewline` when needed and supported, and specify encoding explicitly to reduce platform differences.

## 16. Terminal Control Characters: Data Can Affect Display

Control characters do not exist only inside files. A string printed to a terminal can contain:

- `CR`: returns cursor to start of line; useful for progress indicators, yet can make a line look different from its raw bytes.
- `BS`: moves cursor back one position in some terminals; can hide or overwrite previously displayed text.
- `ESC`: begins many ANSI control sequences such as coloring, cursor movement, or other terminal-dependent actions.
- `BEL`: requests an audible/visual bell in some terminals.
- `NUL`: normally produces no visible glyph, yet is not automatically stripped from every file or data stream.

Example of an ANSI color sequence, for use only in compatible terminals:

```bash
# Temporarily changes text color in terminals supporting ANSI.
printf '\033[31mChu mau do\033[0m\n'
```

In the example, `\033` is the octal representation of ESC in `printf`'s format string. `[31m` requests red text and `[0m` resets formatting. Even though the display shows only text, stdout carries the extra control bytes.

### Terminal injection risk through logs

If untrusted data—such as downloaded filenames or error messages from external sources—is printed directly, it can contain control sequences causing the terminal to:

- Reposition output so command results look different from actual content.
- Obscure or corrupt logs being read.
- Create hyperlinks/formatting or other terminal behaviors depending on the terminal emulator.

This is a **display-layer risk**, distinct from shell injection (where data is parsed as shell syntax). Keep data as data; when logging, display an escaped representation or sanitize/transform control characters in a controlled manner as needed.

In Bash, you can inspect a value using its escaped representation:

```bash
value=$'A\tB\nC'
printf 'Giá trị đã escape: %q\n' "$value"
```

`%q` produces a Bash-compatible representation, making tabs/LFs visible without printing them raw. Do not use `eval` to re-execute escaped strings from untrusted sources.

## 17. Characters in Filenames: Unix vs. Windows Differences

On Unix-like systems, **filenames can contain LF, tab, CR, and many control characters**, provided they do not contain NUL or `/` within a single name component. Such names are uncommon in practice, yet can appear via automated output or external data.

On Windows, standard filename APIs have stricter rules, including forbidden characters such as `<`, `>`, `:`, `"`, `/`, `\`, `|`, `?`, `*`, and control characters U+0001 through U+001F under common Win32 rules. Thus, POSIX examples creating filenames with LF cannot be applied directly to Windows as a universal case.

| Case | Bash/POSIX | PowerShell/Windows |
|---|---|---|
| Name with spaces | Valid; quote when passing to shell | Valid; pass path as a single value |
| Name with real tab or LF | Generally valid at the POSIX filename level | Restricted/forbidden under common Windows filename rules |
| Name starting with `-` | Valid; programs may mistake it for an option | Can be valid; depends on cmdlet/program |
| `/` inside a name component | Invalid; path separator | Also used as a separator in many APIs |
| NUL | Invalid in filenames | Not valid as a filename character |
| Reading special names accurately | Quoting, argument arrays, NUL delimiter | `-LiteralPath` if supported; file APIs with explicit paths |

If a script must support multiple platforms, design portable filenames and encoding rules from the outset rather than trying to escape arbitrary strings just to "make it run" on each machine.

## 18. Bash Lab: Safely Creating Data in a Temporary Directory

This lab runs on systems with Bash, `mktemp`, and `find` supporting `-print0`. No profile or files outside the newly created temporary directory need to be modified.

```bash
practice_dir="$(mktemp -d)" || exit 1
printf 'Thư mục thực hành: %s\n' "$practice_dir"

space_file="$practice_dir/report 2026.txt"
newline_file="$practice_dir/"$'file\nxuong-dong.txt'

printf 'mot\thai\r\nhai\tba\n' > "$space_file"
printf 'file ten co LF\n' > "$newline_file"

printf '%s\n' '--- Byte của file nội dung ---'
od -An -tx1 "$space_file"

printf '%s\n' '--- Danh sách file được escape ---'
find "$practice_dir" -maxdepth 1 -type f -print0 |
while IFS= read -r -d '' path; do
  printf 'Path: %q\n' "$path"
done

# Inspect the two specific paths carefully before cleanup:
# rm -- "$space_file" "$newline_file"
# rmdir -- "$practice_dir"
```

The creation of `newline_file` concatenates the directory path with a **filename containing a real LF**. When listed, the script prints an escaped representation rather than printing the name raw across multiple lines. Cleanup commands are commented out so learners can inspect the directory and filenames before deleting.

**Do not run a `for file in $(ls)` loop** on this dataset: the LF in the filename will split the result into pieces that do not belong to the same path.

## 19. PowerShell Lab: Reading CRLF and Inspecting Bytes Without Altering Source Data

This lab uses a new temporary directory with a random name and requires no persistent environment variable changes.

```powershell
$dir = Join-Path ([IO.Path]::GetTempPath()) (
    'control-chars-' + [guid]::NewGuid().ToString('N')
)
$file = Join-Path $dir 'report 2026.txt'

try {
    New-Item -ItemType Directory -Path $dir -ErrorAction Stop | Out-Null

    $content = "mot`thai`r`nhai`tba`n"
    [IO.File]::WriteAllText(
        $file,
        $content,
        [Text.UTF8Encoding]::new($false)
    )

    $raw = Get-Content -LiteralPath $file -Raw -ErrorAction Stop
    Write-Output "Có CRLF: $($raw.Contains("`r`n"))"

    $bytes = [IO.File]::ReadAllBytes($file)
    $hex = ($bytes | ForEach-Object { $_.ToString('X2') }) -join ' '
    Write-Output "Bytes: $hex"
}
finally {
    if (Test-Path -LiteralPath $file) {
        Remove-Item -LiteralPath $file
    }
    if (Test-Path -LiteralPath $dir -PathType Container) {
        Remove-Item -LiteralPath $dir
    }
}
```

Byte output usually begins with `6D 6F 74 09 68 61 69 0D 0A`, corresponding to `mot` + tab + `hai` + CRLF. `UTF8Encoding($false)` writes UTF-8 without a BOM in this example. Across Windows PowerShell 5.1 and PowerShell 7+, using .NET APIs provides tighter control over output bytes than relying on a cmdlet's default encoding.

The cleanup section deletes only the specific created file and directory, without recursively deleting an arbitrary folder. In production tasks, add error handling if the file or directory is locked by another process.

## 20. Troubleshooting Table for Common Errors

| Symptom | Cause to Check | Resolution |
|---|---|---|
| Path with spaces split into multiple arguments | Bash unquoted variable expansion | Use `"$path"` or an argument array |
| Prints literal `\n` instead of a newline | Literal string not decoded by that parser | Bash `$'...'` or `printf` format; PowerShell double-quoted string with backtick |
| File shows `^M` or string comparison fails | Remaining CR from CRLF | Inspect bytes first; strip trailing CR only when format permits |
| Unix script reports interpreter with `\r` | CRLF in shebang/script | Verify encoding/line endings and convert to proper format |
| File whose name contains LF processed as two files | Using line-delimited list | Quoted globbing or `find -print0` + NUL read |
| Command substitution output loses trailing blank lines | Bash strips consecutive trailing LFs from `$(...)` | Use pipes/files to preserve bytes if needed |
| Log shows colors, cursor jumps, or hidden text | Data contains ESC/CR/BS or ANSI sequences | Escape/sanitize data when displaying |
| PowerShell `Get-Content` line count differs from byte count | Reading and splitting text, not a byte stream | Use `-Raw` or `ReadAllBytes` depending on goal |
| Command prints an unwanted extra newline | Using `echo`/`Write-Output` when exact bytes needed | Use byte/file APIs or `printf '%s'` as appropriate |
| Filename works on Unix yet cannot be created on Windows | Filename rules and allowed control characters differ | Choose portable names or an alternate storage format |

When unsure where a bug happens, check in order: **what characters are in the value → how many arguments the shell passes → what format the application expects → what bytes are written → how the terminal displays them**. Do not convert all line endings or strip control characters before knowing which data must stay intact.

## 21. Safe Practice Rules

1. **Keep data as data.** Pass paths and parameters as individual arguments; do not concatenate user strings into commands for `eval` or `Invoke-Expression`.
2. **Quote at the right layer.** Bash uses single/double quotes and ANSI-C quoting; PowerShell has backtick escapes in expandable strings. Do not apply one escape style to both.
3. **Use fixed formats when printing.** In Bash, prefer `printf '%s\n' "$value"`; avoid using untrusted data as a `printf` format string.
4. **Handle arbitrary paths with suitable mechanisms.** On POSIX, filenames can contain LF; `-print0` and NUL-delimited input prevent splitting bugs.
5. **Do not use shell variables as binary buffers.** To preserve NULs or raw bytes, use files/pipes/streams.
6. **Do not assume line endings are LF or CRLF.** Inspect bytes and format specs before converting.
7. **Avoid logging raw control characters.** User data can distort terminal display even without shell injection.
8. **Test tricky boundaries:** empty strings, names with spaces/tabs, final lines without LF, CRLF, Unicode, and names starting with `-`.
9. **Do not modify real resources while learning.** Practice inside a temporary directory and verify names/bytes before deleting.
10. **Distinguish text from bytes in APIs.** UTF-8, newlines, BOMs, and decoding can alter observations; text readers are not binary copiers.

## 22. Self-Check Questions

1. Why does `file name.txt` typically require quoting in Bash, and can it be passed as one argument despite containing a space?
2. In Bash, what is the difference between `'a\nb'`, `"a\nb"`, and `$'a\nb'`?
3. Why is `printf '%s\n' "$value"` safer than using `$value` itself as the format string?
4. Does `IFS` affect every string in Bash or only specific splitting contexts?
5. Why should you use `IFS= read -r line` when preserving backslashes and line whitespace?
6. Why is command substitution `$(...)` unsuitable for preserving all trailing LFs in output?
7. On Unix, can filenames contain LF? Why is NUL chosen to delimit filename lists?
8. Why can `find ... -print` followed by LF splitting fail? Which read syntax should Bash use with `-print0`?
9. Can Bash variables and environment variables store NUL as a data byte?
10. In PowerShell, how does `'A`nB'` differ from `"A`nB"`?
11. How do PowerShell's `Get-Content -Raw` and default `Get-Content` differ?
12. Why can CRLF cause an "interpreter with `\r`" error in Unix scripts?
13. Is an ESC code in stdout shell injection? What effect can it have in a terminal?
14. Why must a loop handling a final line without LF include an extra check after `read`?
15. When converting line endings, why must you confirm the format and encoding first?

**Suggested answers:** (1) quote to preserve one argument; (2) the first two contain literal backslash and n, `$'...'` creates LF; (3) avoids interpreting data as format specifiers; (4) depends on context; (5) avoids trimming whitespace and interpreting backslashes; (6) Bash strips consecutive trailing LFs; (7) yes, NUL is invalid in POSIX filenames; (8) LF can be part of a filename, use `read -r -d ''`; (9) no, string-based variables/environment entries do not carry raw NUL; (10) single quotes keep literal, double quotes interpret backtick+n; (11) `-Raw` returns text as one string preserving line endings; (12) CR affects the shebang or interpreter token; (13) not directly, though it can alter display or logs; (14) so the last line's content is not dropped; (15) to avoid corrupting data/protocols.

**Remember:** spaces, tabs, LF, CRLF, NUL, and control characters are not just formatting details. They define **argument boundaries, record boundaries, bytes, and terminal behavior**. When you properly distinguish the parsers of Bash, PowerShell, programs, and terminals, you can write scripts that process data intact, debug accurately, and automate safely.
