# Why One Shell's Escaping Rules Do Not Apply to Every Shell

## 1. One String of Characters, Many Ways to Interpret It

When writing commands, we must distinguish **the data content we want to pass** from **the syntax the shell uses to control command execution**. Spaces, single quotes, double quotes, dollar signs, backslashes, carets, or backticks can be ordinary data in one context and control characters in another. Because each shell has its own set of parsing rules, there is no universal escape formula that works correctly across every shell.

For example, the three lines below all aim to keep a string containing a space as **one argument**, yet the syntax belongs to different environments:

```bash
# Bash
printf '<%s>\n' 'bao cao.txt'
```

```powershell
# PowerShell
Write-Output 'bao cao.txt'
```

```bat
rem cmd.exe on Windows: double quotes are commonly used to group paths
echo "bao cao.txt"
```

They are not entirely synonymous: Bash `printf` applies a format string, PowerShell `Write-Output` writes objects to the success stream, while `echo` in `cmd.exe` is an internal command and double quotes can be retained in the printed text. The goal is not to memorize a "character translation table," but to understand **which shell is parsing, which quoting context the string is in, and how data will be turned into arguments**.

This lesson belongs to the **Quoting and Characters** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. It connects shell usage, quoting, paths, environment variables, I/O streams, pipelines, exit codes, and writing safe, verifiable Bash/PowerShell scripts, while also introducing key points when commands pass through `cmd.exe` on Windows.

## 2. Before Escaping, Know What You Want to Protect

A string like `report 2026 (final).txt` can appear in many places:

| Context | What Can Happen | Goal |
| --- | --- | --- |
| A path argument | Spaces split into multiple words; parentheses carry syntactic meaning | Pass the entire filename as **one argument** |
| Inside a string with variables | `$HOME` or `$env:HOME` expands to a value | Explicitly choose whether to **keep characters literal** or **read variable values** |
| Inside a command expression | `&`, pipe, and `;` can chain commands, run in background, or build pipelines | Prevent data from accidentally becoming **control syntax** |
| Inside a regular expression | `.`, `*`, `[`, `]` have regex meaning | Escape per **regex language**, not just per shell |
| Inside JSON, YAML, or URL | Quotes, backslashes, percent signs have their own rules | Encode per the **target data format** |
| Across two consecutive shells | String is parsed on caller side and parsed again on receiver side | Identify **each interpretation layer** |

A filename properly quoted for the shell can still be treated by an application as an **option** if it starts with `-`. Conversely, a syntactically valid regex can still be altered by the shell before reaching the receiving program. Therefore, **escaping rules always depend on context as well**.

### 2.1. Three concepts that must not be lumped together

- **Quoting:** using quote characters to define string boundaries and control certain expansions.
- **Escaping:** using a special character/sequence to strip syntactic meaning from another character in a specific context.
- **Encoding:** transforming data into a format or protocol representation, such as JSON escaping or URL percent-encoding.

For example, quoting a path when invoking a command **does not replace** string escaping if you also embed that path into a JSON document. For JSON data, the proper approach is normally using a JSON serializer rather than manually concatenating quotes and backslashes.

## 3. Bash: Backslashes, Single Quotes, and Double Quotes

### 3.1. Unquoted: the shell performs multiple expansion layers

Consider in Bash:

```bash
file='bao cao.txt'
printf 'Co quote: <%s>\n' "$file"
printf 'Khong quote: <%s>\n' $file
```

On the first line, `"$file"` keeps `bao cao.txt` as one argument. On the next line, unquoted `$file` expansion can undergo **word splitting**, so `printf` receives two arguments `bao` and `cao.txt`, producing two lines of output. If glob characters like `*` or `?` are present, filename expansion can further turn data into filenames.

**Practical Bash rule:** when passing a variable's value as **one data argument**, use `"$variable"`; do not omit quotes simply because the current value happens to lack spaces.

### 3.2. Backslashes outside quotes

In Bash, `\` can strip special meaning from the immediately following character when outside quotes:

```bash
printf '<%s>\n' bao\ cao.txt
printf '<%s>\n' 'bao cao.txt'
```

Both produce one argument `bao cao.txt`. However, **this use of `\` does not automatically apply to PowerShell**; in PowerShell, `\` is usually an ordinary character or path separator.

A backslash at the end of a line in Bash can continue the line if a newline immediately follows it:

```bash
printf '%s\n' \
  'Noi dung'
```

`\` must sit directly before the newline; if spaces follow `\`, behavior changes. This is why you should be careful copying multi-line command snippets between shells.

### 3.3. Bash single quotes: preserve content verbatim

In Bash, `'...'` keeps inner characters nearly verbatim:

```bash
name='Lan'
printf '%s\n' 'Xin chao $name'
# Xin chao $name
```

Single quotes **cannot directly contain another single quote** by placing a backslash inside:

```bash
# Safe representation in Bash by concatenating adjacent segments:
printf '%s\n' 'can'\''t'
# can't
```

Breaking down `'can'\''t'`: `'can'` is single-quoted, followed by `\'` representing a single quote outside quotes, and `'t'` continues single-quoted. Adjacent segments become **one command word**.

A string written like `'can\'t'` is not a solution: `\` inside Bash single quotes is an ordinary character, so the next single quote still closes the string.

### 3.4. Bash double quotes: still expand variables and command substitution

In Bash, `"..."` still allows parameter expansion `$name`, command substitution `$(...)`, and arithmetic expansion `$((...))`, while preventing word splitting and pathname expansion on the expanded result:

```bash
name='Lan'
printf '%s\n' "Xin chao $name"
# Xin chao Lan
```

Inside Bash double quotes, backslash **does not turn every combination into an escape**. It carries special meaning before certain characters such as `$`, `"`, `\`, backtick, and newline:

```bash
name='Lan'
printf '%s\n' "Gia tri: \$name"
# Gia tri: $name
printf '%s\n' "Dau nhay: \""
# Dau nhay: "
```

For instance, `"\n"` in Bash **does not automatically become a newline**. If you print a newline with `printf`, that is a rule of **`printf`'s format string**:

```bash
printf 'Dong 1\nDong 2\n'
```

Do not confuse Bash escapes used for **command parsing** with escapes supported by a command or data format.

### 3.5. Bash ANSI-C strings are not universal syntax

Bash supports `$'...'`-style strings that process certain ANSI-C escapes:

```bash
printf '%s' $'Dong 1\nDong 2\n'
```

This is a **feature of Bash and certain other shells**, not universally compatible syntax for every `/bin/sh` or PowerShell. If your goal is generating text with newlines in a POSIX shell script, `printf` is usually easier to control.

## 4. PowerShell: Backticks, Strings, and Expressions

### 4.1. Backslash is not the string escape character

PowerShell uses the **backtick** as its escape character in many contexts, rather than `\` as in Bash:

```powershell
$name = 'Lan'
Write-Output "Xin chao $name"
Write-Output "Gia tri: `$name"
```

In the snippet above, the character placed right before `$name` in the second `Write-Output` statement is a **PowerShell backtick**, causing `$name` to be kept as literal text. Outputs are `Xin chao Lan` and `Gia tri: $name`, respectively.

PowerShell example for a newline character:

```powershell
Write-Output "Dong 1`nDong 2"
```

Inside a PowerShell double-quoted string, **backtick followed by the letter n** is the escape that produces a newline. This directly contrasts with Bash, where `\n` inside double quotes has no such effect; Bash uses `printf`'s format string or another representation.

**Important syntax note:** the backtick in PowerShell code blocks is an actual PowerShell language character, not a Bash backslash or a display placeholder.

### 4.2. PowerShell single quotes and writing inner single quotes

PowerShell has literal single-quoted strings:

```powershell
$name = 'Lan'
Write-Output 'Xin chao $name'
# Xin chao $name

Write-Output 'can''t'
# can't
```

Unlike Bash, inside a PowerShell single-quoted string, **two consecutive single quotes** `''` represent one literal single quote. Do not copy `'can'\''t'` verbatim from Bash into PowerShell expecting the same output.

### 4.3. PowerShell double quotes and subexpressions

In PowerShell, double-quoted strings expand variables such as `$name`. When accessing an object property or computing a complex expression, use `$(...)`:

```powershell
$person = [pscustomobject]@{ Name = 'Lan'; Age = 20 }
Write-Output "Ten: $($person.Name); tuoi: $($person.Age)"
```

This is a **PowerShell subexpression**, not Bash's subshell command substitution `$(...)`. Looking like the same characters does not mean having the same process, variable scope, or output behavior.

To write a literal dollar sign inside a PowerShell double-quoted string:

```powershell
Write-Output "Day la ky tu do la: `$"
```

### 4.4. Line continuation in PowerShell

PowerShell can also use a backtick at the end of a line to continue a command, yet it easily breaks if a space follows the backtick or during copy/paste. Prefer relying on syntactic positions that naturally allow line breaks (after `|`, after commas in suitable constructs, or inside parentheses/braces) instead of depending on a continuation character:

```powershell
Get-Process |
    Select-Object ProcessName, Id
```

Do not replace the backtick with `\` merely out of habit from Bash line continuation.

## 5. cmd.exe: Caret and Percent Have Different Rules

On Windows, `cmd.exe` is a different shell from PowerShell. In many `cmd.exe` command contexts, **`^`** escapes certain special characters, while **`%NAME%`** is the standard environment variable expansion syntax.

Example in an interactive `cmd.exe` window:

```bat
echo A ^& B
echo %USERNAME%
```

The first command prints `&` as data instead of treating it as a separator between two commands. The second uses percent syntax to read the `USERNAME` environment variable.

Compare with PowerShell:

```powershell
Write-Output 'A & B'
Write-Output $env:USERNAME
```

Do not bring `%USERNAME%` or `^&` syntax into PowerShell as a general escaping method. In PowerShell, `&` is the **call operator** for executing a specified command/path, and `^` is not a general escape equivalent to the backtick.

### 5.1. Differences between the cmd.exe prompt and batch files

In batch files, how `%` is written also depends on context. For instance, a `for` loop variable is written with one percent sign at the prompt, yet normally uses **two percent signs** inside `.bat`/`.cmd` files:

```bat
rem Example placed in a .bat file:
for %%F in (*.txt) do echo %%F
```

Do not copy `for %%F` verbatim to an interactive prompt assuming identical behavior. Even within the same shell, **command entry context** matters.

### 5.2. Delayed expansion and the exclamation mark

`cmd.exe` has *delayed environment variable expansion*, typically using `!NAME!` when enabled. Thus, a string containing an exclamation mark can undergo different transformations when running in a script with delayed expansion enabled versus disabled.

In interactive Bash, the exclamation mark can relate to **history expansion** if that feature is enabled; in many non-interactive Bash scripts, history expansion is off by default. You cannot solve both cases by adding one universal escape character for `!`.

### 5.3. Double quotes in cmd.exe are not like Bash

`cmd.exe` has its own rules for parsing strings, `^`, `%`, delimiters, and internal commands. Single quotes normally **do not** act as a general string quote like in Bash or PowerShell. Double quotes can group paths with spaces, yet **do not guarantee every special character inside becomes literal data**.

When passing arguments to native programs on Windows, you must also consider the target program's command-line parsing rules. Hence, do not build an ad-hoc escape routine and assume it suffices for every `.exe`.

## 6. Quick Comparison Table: Same Characters, Different Meanings

| Character or Pattern | Bash | PowerShell | cmd.exe |
| --- | --- | --- | --- |
| `'...'` | Single quote, preserves content almost verbatim | Single quote; double `''` to represent one quote | Not a general quoting mechanism like the other two shells |
| `"..."` | Still expands variables, `$(...)`; preserves many word boundaries | Still expands variables, `$()` | Used to group some arguments; metacharacter handling has different rules |
| `\` | Can escape next character outside quotes | Usually not a string escape | Not cmd's general escape character |
| Backtick (grave accent) | Can be used for legacy command substitution; prefer `$(...)` | Escape character in many contexts | Not a general escape |
| `^` | Not a common Bash escape | Not a common PowerShell escape | Commonly cmd's special-character escape |
| `$name` | Shell variable expansion | PowerShell variable expansion | Not standard environment variable syntax |
| `%NAME%` | Not Bash variable expansion syntax | Not `$env:NAME` syntax | Environment variable expansion syntax |
| `!NAME!` | Can relate to history expansion, not env vars | Not standard environment variable syntax | Delayed expansion when enabled |
| `&` | Asynchronous list operator in valid syntactic positions | Call operator in command position | Can separate commands |
| Pipe symbol | Byte/text data pipeline | Object pipeline between cmdlets | cmd-style pipeline |

This table is only an **orientation map**, not a rulebook replacing full syntax documentation. Meaning also changes depending on whether the character is **outside quotes, inside quotes, inside a here-document, inside a batch file, inside a nested command layer, or inside another program's arguments**.

## 7. Problems Do Not Stop at the Shell: Programs Also Parse Arguments

### 7.1. From command line to argument list

On Unix systems, the shell normally builds an **argument list** and invokes a program via a mechanism like `execve`. Each element of the list already has its own boundary; the program does not need to infer from spaces where one argument ends.

```bash
file='bao cao 2026.txt'
printf 'Mot doi so: <%s>\n' "$file"
```

On Windows, native process creation normally passes a **command-line string** to the program, and then the runtime or program parses it into arguments. Some runtimes have special rules for quotes and backslashes; other programs may parse differently.

PowerShell tries to pass arguments according to PowerShell semantics; details of passing arguments to **native commands** can differ between Windows PowerShell 5.1, PowerShell 7+, and `$PSNativeCommandArgumentPassing` settings in newer versions. Therefore, never assume a test escape snippet tried on one version works identically for every Windows program.

### 7.2. Windows paths containing backslashes

In PowerShell, the path:

```powershell
$file = 'C:\Work Files\report.txt'
Write-Output $file
```

is an ordinary path string. By contrast, copying `C:\Work Files\report.txt` directly into Bash without quotes makes Bash treat `\` as an escape and split on spaces. If you genuinely need to pass a path containing `\` through Bash, separate **path data** from the receiving shell's syntax.

On Linux/macOS, `\` is not a universal directory separator as on Windows. Properly escaping for a shell does not turn a Windows path into a valid Unix path.

### 7.3. A properly quoted path can still be treated as an option

Suppose a file is named `-draft.txt`. Quoting in Bash keeps the name as one argument, yet some programs can still treat it as an **option** because the first character is `-`:

```bash
file='-draft.txt'
# When the tool supports an end-of-options marker:
# some_tool -- "$file"
```

`--` is an end-of-options convention in **many** tools, not guaranteed for every program or cmdlet. To read a file from CWD with a compatible tool, the path `./-draft.txt` also clarifies that it is a path rather than an option flag.

Thus, **safe quoting is a necessary condition, not necessarily a sufficient one**: you must also understand the target program's parameter interface.

## 8. Multiple Shell Layers: Escaped Here, What Layer Comes Next?

A command can pass through two or more parsers:

```text
Terminal / calling shell
           |
           v
Child shell or intermediate program
           |
           v
Remote shell, CLI parser, or data format
```

Each layer can consume or retain quote characters. A quote may serve only the **outer shell** and no longer exist when the string reaches the **inner shell**.

### 8.1. Bash calling Bash: passing data as arguments

Proper example of passing a value containing spaces to a child Bash:

```bash
name='Lan Anh'
bash -c 'printf "Nhan duoc: <%s>\n" "$1"' _ "$name"
```

Explanation:

1. Outer Bash uses single quotes to keep the **code string** passed to `bash -c` intact.
2. The value of `name` is passed separately as an argument via `"$name"`.
3. Inside child Bash, `_` takes the `$0` slot while `name`'s value is `$1`.
4. Child Bash quotes `"$1"` so `Lan Anh` stays **one argument** to `printf`.

This pattern is easier to control than **concatenating data into shell code**:

```bash
# Do not build code for a shell to re-parse by concatenating data:
# bash -c "printf '%s\n' $name"
```

Especially never place data from users, config files, or other programs' output into a `bash -c` code string when you can pass it via **arguments or stdin**. "Escaping again" via string concatenation is fragile and easily leads to unintended execution bugs.

### 8.2. Invoking cmd.exe from PowerShell is two consecutive languages

Illustrative example on Windows:

```powershell
# PowerShell passes a command string to cmd.exe:
cmd.exe /c 'echo %USERNAME%'
```

Single quotes here are used by **PowerShell** to pass `echo %USERNAME%` literally; `cmd.exe` then interprets `%USERNAME%`. In pure PowerShell, to read the same environment variable use `$env:USERNAME`, not percent syntax.

If the command string also contains `&`, `|`, `^`, quotes, or untrusted data, the interpretation layers multiply. **Do not treat `cmd.exe /c` as the default way** to run native programs from PowerShell; prefer invoking programs directly with `&` and passing individual arguments.

### 8.3. Running commands over SSH

With a command like:

```bash
# Syntax illustration; no need to execute without a target host:
# ssh user@host 'printf "%s\n" "$HOME"'
```

Local Bash preserves the single-quoted block, and SSH then passes a command string to the remote environment for processing. **The remote machine's shell is not necessarily Bash**, and how SSH/the server launches commands depends on configuration.

For complex tasks, transfer a controlled script, use clear data/argument-passing mechanisms, or an appropriate API, instead of stacking multiple layers of quotes to cram dynamic data into one remote command string.

## 9. Here-Documents, Here-Strings, and Data Formats

### 9.1. Bash here-document: quote the delimiter to stay literal

In Bash, a heredoc with a quoted delimiter ordinarily **does not expand variables or command substitutions inside the body**:

```bash
name='Lan'
cat <<'EOF'
Gia tri duoc viet nguyen van: $name
EOF
```

If the delimiter is unquoted, the shell can perform the corresponding expansions:

```bash
name='Lan'
cat <<EOF
Gia tri da mo rong: $name
EOF
```

Do not confuse this behavior with PowerShell: PowerShell uses **here-strings**, not Bash's `<<'EOF'` syntax.

### 9.2. PowerShell here-string: single-quoted vs. double-quoted

```powershell
$name = 'Lan'
$literal = @'
Gia tri duoc viet nguyen van: $name
'@
$expanded = @"
Gia tri da mo rong: $name
"@
Write-Output $literal
Write-Output $expanded
```

Single-quoted here-strings keep content literal; double-quoted here-strings expand variables. Here-string opening/closing markers follow PowerShell's own newline rules; do not copy Bash heredoc syntax into them.

### 9.3. Shell escaping is not JSON escaping

Suppose you need to produce JSON containing `C:\Work Files\report.txt`. In JSON, **backslashes must be encoded under JSON rules**, and quotes belong to JSON syntax as well. Simply using Bash or PowerShell quotes **does not guarantee** valid JSON output.

PowerShell provides object serialization tools:

```powershell
$record = [pscustomobject]@{
    File = 'C:\Work Files\report.txt'
    Message = 'Xin chao'
}
$record | ConvertTo-Json
```

In Bash, a good approach is usually using a tool that supports the target format (such as a data-processing language's serializer) rather than concatenating JSON strings with `echo`. That is also why escaping rules for regex, SQL, HTML, URLs, or YAML **cannot substitute for one another**.

## 10. Passing Data Safely: Prefer Structure Over Command Concatenation

### 10.1. In Bash: use arrays to preserve argument boundaries

```bash
input_file='bao cao 2026.txt'
output_file='ket qua 2026.txt'

args=(--input "$input_file" --output "$output_file")
printf 'Doi so: <%s>\n' "${args[@]}"
```

A Bash array stores each argument independently. When calling the actual program:

```bash
# Syntax example — run only with a verified program:
# /opt/trusted/bin/report-tool "${args[@]}"
```

Quoting `"${args[@]}"` preserves element count and individual argument boundaries. Do not use `$args` or `"${args[*]}"` when you need to pass multiple separate elements.

### 10.2. In PowerShell: invoke programs with separate path and arguments

```powershell
$inputFile = 'bao cao 2026.txt'
$outputFile = 'ket qua 2026.txt'
$arguments = @('--input', $inputFile, '--output', $outputFile)

# Syntax example, uncomment only if a trusted tool exists:
# $exe = 'C:\Tools\report-tool.exe'
# & $exe @arguments
```

The call operator `&` and array splatting `@arguments` separate the program name from parameter values. When invoking a specific native program, still check the PowerShell version and how that Windows program parses arguments; do not assume all cases with quotes and backslashes behave identically.

### 10.3. When should you use stdin or a data file?

If data is long, contains many quotes, newlines, or complex structure, stuffing everything into a shell string easily adds escaping layers. Instead, if the target program supports it:

- Pass content via **stdin** or a data pipeline.
- Pass data using a properly formatted **config file** generated by a suitable serializer.
- Use **separately delimited arguments** rather than concatenating them into a code string executed by `bash -c`, `sh -c`, or `cmd /c`.

In PowerShell, pipelines between cmdlets typically pass **objects**, whereas Bash pipelines typically pass byte/text streams. That difference also affects how strings, quotes, and parameter passing are handled.

## 11. Common Bugs When Carrying Syntax from One Shell to Another

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| PowerShell prints `\` or fails to escape `$` | Used Bash-style backslash | Use single quotes for literal text or PowerShell backtick where needed |
| Using PowerShell's backtick + n combination in Bash | Bash has no such escape rule; unquoted backticks can start command substitution | Use `printf` format or proper Bash syntax |
| PowerShell displays single quotes incorrectly | Used Bash's `'can'\''t'` pattern | In PowerShell single-quoted strings use `'can''t'` |
| `cmd.exe` does not understand `$env:PATH` | Using PowerShell variable syntax | In cmd use `%PATH%`; in PowerShell use `$env:PATH` |
| Batch command with `%%F` fails when run at prompt | `.bat` and interactive cmd contexts differ | Write `for` syntax matching the context |
| Bash variable with spaces gets split | Unquoted `$name` expansion | Use `"$name"` or an array for multiple arguments |
| Windows path gets mangled when used in Bash | Backslashes treated as escape characters by Bash | Preserve content with quotes and check the environment's path style |
| String passed through `bash -c` changes unexpectedly | Data re-interpreted inside child shell | Pass data via `"$1"` and separate arguments |
| JSON built with `echo` is invalid | Shell quoting rules are not JSON escaping | Use a JSON serializer |
| Same native call behaves differently on another machine | Different PowerShell version, runtime, or target program | Verify argument boundaries in the actual deployment environment |

### Layer-by-layer diagnostic workflow

When a command with special characters fails, answer in order:

1. **What is the current shell?** Bash, `sh`, PowerShell 5.1/7+, or `cmd.exe`?
2. **Where does the string sit?** Unquoted, inside single/double quotes, heredoc, here-string, or re-invoked by another shell?
3. **What outcome is intended?** One data argument, multiple arguments, a variable expansion, or a shell control expression?
4. **Who parses next?** Native program, regex engine, JSON parser, `cmd.exe`, child Bash, or remote shell?
5. **Can code string concatenation be avoided?** Use arrays, separate argument passing, absolute paths, stdin, or an appropriate data file.

To observe how Bash represents an argument, you can use the **Bash-specific** feature `printf '%q\n' "$value"` to print a Bash-reusable quoted form. That output is **not** a universal escape string for PowerShell, `cmd.exe`, JSON, or URLs.

## 12. Output Prediction Exercises

### Exercise A — Preserving dollar signs literally

In Bash:

```bash
name='Lan'
printf '%s\n' '$name'
printf '%s\n' "$name"
```

**Answer:** prints `$name` and `Lan`, respectively. Single quotes keep literals; double quotes allow variable expansion.

In PowerShell:

```powershell
$name = 'Lan'
Write-Output '$name'
Write-Output "$name"
```

**Answer:** also `$name` and `Lan`, respectively, yet this does not mean all other escapes match between the two shells.

### Exercise B — Representing a single quote inside a string

Requirement: print `can't` as one argument.

```bash
printf '%s\n' 'can'\''t'
```

```powershell
Write-Output 'can''t'
```

**Explanation:** Bash concatenates quoted segments and an escaped quote; PowerShell doubles the single quote inside a single-quoted string.

### Exercise C — Do not confuse newlines

```bash
printf 'A\nB\n'
```

```powershell
Write-Output "A`nB"
```

**Answer:** both produce two lines containing A and B, yet the newlines come from **different mechanisms**. The `\n` escape inside Bash `printf`'s format string is not PowerShell's backtick + n combination.

### Exercise D — Two layers of expansion

```bash
value='hai tu'
bash -c 'printf "<%s>\n" "$1"' _ "$value"
```

**Answer:** prints `<hai tu>` on one line; `"$value"` preserves one argument in the outer shell and `"$1"` continues preserving one argument in the inner shell. There is no need to embed the value into `bash -c`'s code string.

### Exercise E — Environment variable syntax does not transfer verbatim

Requirement: read the `USERNAME` environment variable on Windows:

```powershell
$env:USERNAME
```

```bat
echo %USERNAME%
```

**Answer:** PowerShell uses the `env:` namespace; `cmd.exe` uses `%NAME%` syntax. Both can access the same environment variable, yet the syntax differs because the command parsers differ.

### Exercise F — Does shell quoting already protect JSON?

In PowerShell, if you need JSON data containing the path `C:\Reports\new file.txt`, is placing the string in single quotes sufficient?

**Answer:** it is only sufficient for PowerShell to hold the path as a literal string. When producing JSON, you must also follow JSON escaping rules. Use `ConvertTo-Json` or an equivalent serializer instead of concatenating strings manually.

## 13. Conclusion and Principles to Apply

Do not learn quoting as a "when seeing character X, add character Y" table without knowing which shell you are in. **Bash commonly uses `\` to escape outside quotes; PowerShell uses the backtick in many contexts; `cmd.exe` commonly uses the caret, percent signs, and batch-specific rules.** Even single quotes or double quotes do not carry the exact same meaning everywhere.

When building scripts and automation pipelines, clarify **the arguments to pass**, **expansion timing**, **shell boundaries**, **target data format**, and **execution account/process**. Prefer passing arguments as structured data; avoid concatenating strings for a shell to re-parse; use dedicated serializers for JSON, URLs, or other formats. That is how you reduce quoting bugs, prevent unintended execution, and keep Bash/PowerShell programs testable across environments.
