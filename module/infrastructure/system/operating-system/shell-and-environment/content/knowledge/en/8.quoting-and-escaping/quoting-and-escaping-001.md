# What Problems Do Quoting and Escaping Solve?

## 1. When Data Is Interpreted as Syntax by the Shell

Consider these two invocations in Bash:

~~~bash
file='bao cao thang 12.txt'
printf '<%s>\n' $file
printf '<%s>\n' "$file"
~~~

The first command can print four lines: <code>&lt;bao&gt;</code>, <code>&lt;cao&gt;</code>, <code>&lt;thang&gt;</code>, and <code>&lt;12.txt&gt;</code>. The second command prints **one** value: <code>&lt;bao cao thang 12.txt&gt;</code>. When a path is split into multiple arguments, a program can fail to find the file, write to the wrong file, or process data incorrectly.

**Quoting** (enclosing in quote characters) and **escaping** (escaping characters) solve this problem: they distinguish characters acting as **shell syntax** from characters that must be passed as **data**. They let you control spaces, quotes, asterisks, dollar signs, semicolons, backslashes, and other special characters.

In the **Quoting and Characters** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this skill connects directly to paths, environment variables, PATH, I/O streams, pipelines, exit codes, and writing Bash/PowerShell scripts. Understanding quoting properly helps automate work with reliable, testable inputs, especially when filenames or data are provided by someone else.

After this lesson, you will be able to:

- Explain why shells need quoting/escaping and identify the bugs they prevent.
- Distinguish single quotes, double quotes, and escapes in **Bash** and **PowerShell**.
- Pass arguments containing spaces, wildcard characters, empty values, and filenames starting with <code>-</code> correctly.
- Explain when variables are interpolated and when characters are preserved literally.
- Choose the appropriate way to handle files, JSON strings, regexes, and command parameters for each shell.
- Recognize the risks of <code>eval</code>, <code>Invoke-Expression</code>, and building commands via string concatenation.

## 2. Three Main Problem Areas

### 2.1. Preserving Boundaries Between Arguments

The shell must build arguments to pass to a program. A path containing spaces must be one argument, not multiple arguments.

~~~bash
filename='data/bao cao.csv'
printf 'File: <%s>\n' "$filename"
~~~

In Bash, **not** quoting a variable expansion can trigger *word splitting* and *pathname expansion* (matching filenames by pattern). Simple examples like filenames with spaces show the difference most clearly.

### 2.2. Preventing Data Characters from Being Interpreted as Operators

The following characters can carry special meaning in the shell, depending on position and syntax:

| Character / Pattern | Possible Meaning in Bash | Desired Behavior as Data |
| --- | --- | --- |
| Space or Tab | Separates words/arguments | Remains intact inside a single argument |
| <code>*</code>, <code>?</code>, <code>[...]</code> | Filename-matching pattern (*glob*) | Literal character sequence to search for or pass unchanged |
| <code>$name</code> | Variable expansion | Literal text <code>$name</code> |
| <code>$(...)</code> | Executes command substitution when appearing as shell syntax | Plain text content to display/store |
| <code>;</code>, <code>&amp;</code>, <code>|</code> | Separates commands, runs in background, or builds a pipeline | Literal character inside a data string |
| <code>&gt;</code>, <code>&lt;</code> | Stream redirection | Literal character in text |
| <code>\</code> | Escapes a character in certain contexts | Actual backslash character |

**Key point:** These marks do not act as operators in every position. The shell parses syntax according to specific rules. Quoting chooses how the shell interprets characters **when reading the command**, while the input parser of the receiving program itself still has its own rules.

### 2.3. Preserving Data Meaning and Safety

A program can misinterpret a value containing spaces, asterisks, or a leading hyphen. Concatenating external data into a string and then parsing that string **again as a command** can also cause *command injection*. Proper quoting is one part of defense; passing structured parameters, validating inputs, and avoiding re-interpreting strings are the remaining parts.

## 3. How Do Quoting, Escaping, and Expansion Differ?

- **Quoting:** using quote characters to protect a segment of text according to shell rules.
- **Escaping:** using an escape character to change how one or more subsequent characters are interpreted.
- **Expansion:** the shell replaces special syntax with a value, such as a variable value, command output, filename pattern, or arithmetic expression.
- **Quote removal:** after the appropriate parsing/expansion steps, the shell strips quotes that served as syntax; the program normally receives the data inside, **not** those syntactic quote characters themselves.

Bash example:

~~~bash
name='An'
printf '<%s>\n' 'Xin chao $name'
printf '<%s>\n' "Xin chao $name"
~~~

Output:

~~~text
<Xin chao $name>
<Xin chao An>
~~~

Single quotes preserve <code>$name</code> literally; double quotes still allow variable expansion while keeping the entire result as a single argument.

**Do not equate quoting with "freezing" all processing.** In Bash, double quotes still allow expansions such as <code>$name</code> and <code>$(command)</code>; in PowerShell, double quotes also interpolate variables and subexpressions.

## 4. Three Main Quoting Tools in Bash

### 4.1. Unquoted: the shell can still perform word splitting and globbing

~~~bash
value='mot hai'
printf '[%s]\n' $value
~~~

Output:

~~~text
[mot]
[hai]
~~~

In this example, Bash splits the result of variable expansion because of the space. If the value also contains characters like <code>*</code>, the resulting words can be expanded into matching filenames in the current directory.

Practical rule: when passing a **data value** held in a variable as a Bash command argument, you should normally write <code>"$value"</code>. Cases where word splitting or globbing is intentional should be expressed explicitly using arrays, loops, or clear pattern syntax.

### 4.2. Single quotes: preserve almost all characters literally

~~~bash
printf '%s\n' '$HOME'
printf '%s\n' 'mot hai * ? ; | >'
printf '%s\n' '$(printf hello)'
~~~

The output consists of the exact character strings written between the single quotes. In Bash, **you cannot place a single quote directly inside a single-quoted segment** by adding <code>\</code> without closing the quoted segment.

You can concatenate adjacent segments:

~~~bash
printf '%s\n' 'It'\''s working'
printf '%s\n' "It's working"
~~~

Both print <code>It's working</code>. In the first approach, the word consists of the single-quoted segment <code>'It'</code>, an escaped single quote outside quotes, and the single-quoted segment <code>'s working'</code>.

### 4.3. Double quotes: preserve a single argument while still expanding variables/commands

~~~bash
person='Lan Anh'
printf '<%s>\n' "Xin chao $person"
printf '<%s>\n' "Thu muc: $HOME"
printf '<%s>\n' "Ket qua: $(printf done)"
~~~

In Bash, inside double quotes the following can still occur:

- Variable expansion: <code>$person</code>.
- Command substitution: <code>$(printf done)</code>.
- Arithmetic expansion, for example <code>$((2 + 3))</code>.

However, word splitting and globbing **do not apply in the usual way to the results of quoted expansions**. Therefore <code>"$person"</code> remains a single argument even though the name consists of two words.

Backslash inside Bash double quotes only escapes certain special characters such as <code>$</code>, double quote, backslash, and backtick (plus line continuation before a newline). It is not a general escape character for arbitrary letters.

~~~bash
price='$12'
printf '%s\n' "$price"
printf '%s\n' "\$HOME"
printf '%s\n' "She said: \"Hello\""
~~~

The second line prints the literal text <code>$HOME</code> instead of the value of the HOME variable because the dollar sign was escaped.

### 4.4. Escaping with a backslash outside quotes

~~~bash
printf '<%s>\n' hello\ world
printf '<%s>\n' file\*.txt
printf '<%s>\n' \$HOME
~~~

Output:

~~~text
<hello world>
<file*.txt>
<$HOME>
~~~

A <code>\</code> outside quotes keeps a single character as data; it is **not** the most convenient way to protect an entire long path. For filenames received from a variable or a user, use double quotes in the right places.

In Bash, a <code>\</code> at the end of a command line, immediately before a newline, normally continues the syntactic line:

~~~bash
printf '%s %s\n' \
  'mot' \
  'hai'
~~~

The output prints <code>mot hai</code>. This is command line continuation, which differs from <code>\</code> as a character inside a Windows path.

## 5. First Problem: Paths and Data Containing Spaces

This is a common mistake when starting out with the shell. Suppose there is a file named <code>bao cao cuoi nam.txt</code>:

~~~bash
file='./bao cao cuoi nam.txt'
wc -l "$file"
~~~

Here <code>"$file"</code> passes one exact path. If you write <code>wc -l $file</code>, Bash can turn it into multiple arguments such as <code>./bao</code>, <code>cao</code>, <code>cuoi</code>, <code>nam.txt</code> and then report errors or process the wrong files.

With multiple parameters:

~~~bash
source_file='./du lieu/dau vao.csv'
target_file='./ket qua/ban sao.csv'
cp -- "$source_file" "$target_file"
~~~

The example uses Unix <code>cp</code> which supports <code>--</code>; <code>--</code> marks the end of options, while double quotes keep each path as one argument. These two mechanisms solve **two different problems**.

Quoting does not automatically turn a relative path into an absolute one. <code>"./ket qua/ban sao.csv"</code> is still resolved from the **current working directory**. Scripts need to specify paths and the working directory as part of the execution environment.

### 5.1. Empty data must still be one argument when needed

~~~bash
value=''
set -- "$value"
printf 'So doi so khi da quote: %s\n' "$#"

set -- $value
printf 'So doi so khi bo quote: %s\n' "$#"
~~~

First <code>"$value"</code> creates **one empty argument**; then unquoted <code>$value</code> can produce **zero arguments**. This is a crucial difference when scripts use optional parameters or when an empty value carries meaning.

Bash can modify <code>$1</code>, <code>$2</code>... in the current shell when calling <code>set --</code>. Run the example in a test session or subshell if you need to preserve the positional parameters of a script under development.

## 6. Second Problem: Globs and Wildcards

Bash can expand patterns like <code>*.log</code> into a list of matching filenames.

~~~bash
printf '%s\n' *.log
printf '%s\n' '*.log'
~~~

- The first command can print the names of <code>.log</code> files in the current directory.
- The second command always passes one literal string <code>*.log</code>.

Note: if no file matches, Bash by default normally keeps the unmatched pattern as-is; shell options such as <code>nullglob</code> or <code>failglob</code> can change that outcome. Do not rely on that default behavior to test whether files exist.

**When should a glob intentionally be left unquoted?**

~~~bash
for file in ./*.log; do
  printf 'Ung vien: %s\n' "$file"
done
~~~

This is an intentional case to let the shell expand <code>./*.log</code>. If you want the loop to skip when no file matches, you need to handle that case explicitly; merely leaving it unquoted does not guarantee the loop only runs when files exist.

**When must a wildcard be quoted?**

~~~bash
find . -type f -name '*.log'
~~~

In this example, the <code>find</code> program needs to receive the **pattern string** <code>*.log</code> to match filenames itself. Quoting prevents the shell from expanding the pattern before <code>find</code> receives it.

In Bash, the pattern on the right-hand side of a <code>[[ ... == pattern ]]</code> condition also has special meaning:

~~~bash
filename='report.log'
if [[ $filename == *.log ]]; then
  printf 'La file log\n'
fi
~~~

Do not automatically quote every character inside **pattern syntax that you intend to use as a pattern**. The rule "quote Bash variables" remains useful, but you must understand the specific position where the variable and operator are used.

## 7. Third Problem: Preserving Shell Control Characters Literally

Characters such as <code>;</code>, <code>|</code>, <code>&gt;</code>, and <code>&amp;</code> carry syntactic meaning in Bash when written directly in operator positions.

~~~bash
printf '%s\n' 'a;b|c>d& e'
printf '%s\n' "text with | and >"
~~~

When quoted, they are passed as text. Compare:

~~~bash
printf '%s\n' first; printf '%s\n' second
~~~

On the line above, <code>;</code> **actually separates two commands**. In the next example, it is part of the data:

~~~bash
printf '%s\n' 'first; second'
~~~

**An important safety point:** if a variable already contains text like <code>;</code> or <code>$(...) </code>, Bash **does not automatically re-parse** the result of variable expansion as new command syntax in normal cases. For example:

~~~bash
text='$(printf NOT_EXECUTED)'
printf '%s\n' "$text"
~~~

This command only prints the literal string. Execution risk arises when a program **deliberately parses data back into code**, such as using <code>eval</code> or building a command string and passing it to <code>bash -c</code>. At the same time, omitting quotes can still cause data to undergo word splitting or become an unintended argument/option.

## 8. Fourth Problem: Passing Variables, Arrays, and Multiple Arguments

### 8.1. Putting variables in double quotes is a useful default for Bash

~~~bash
query='bao cao 2026'
printf '<%s>\n' "$query"
~~~

To reliably inspect the number of arguments a program receives, we can use a child script:

~~~bash
value='hai tu'
bash -c 'printf "So doi so: %s\n" "$#"; printf "<%s>\n" "$@"' _ "$value"
~~~

In Bash, the first argument after the <code>-c</code> command string becomes <code>$0</code> of the child shell; here <code>_</code> is used as a placeholder name. The value <code>"$value"</code> becomes **one** exact argument in <code>$1</code> of the child shell. Therefore the printed argument count is 1.

Wrapping the command string in single quotes at the <code>-c</code> position ensures <code>$#</code> and <code>$@</code> are expanded **inside the child shell**, not in the parent shell.

### 8.2. Use arrays instead of concatenated command strings

A common design mistake is building a string containing both a program and its arguments:

~~~bash
args='--name Lan Anh'
# Do not pass $args to a command and expect it to preserve argument boundaries on its own.
~~~

When multiple arguments are needed, a Bash array is the clear choice:

~~~bash
args=(--name 'Lan Anh' --mode test)
printf 'Doi so: <%s>\n' "${args[@]}"
~~~

Each array element remains one argument. When invoking a program:

~~~bash
args=(--name 'Lan Anh' --mode test)
./my-program "${args[@]}"
~~~

The command <code>./my-program</code> is just an illustrative example assuming the program exists. With <code>"${args[@]}"</code>, Bash expands **each array element into a separate argument**, including elements containing spaces.

Comparing positional parameters:

| Bash | When inside double quotes |
| --- | --- |
| <code>"$@"</code> | Preserves each positional parameter as a separate argument |
| <code>"$*"</code> | Joins all parameters into **one** string, using the first character of IFS as the delimiter |
| <code>$@</code> unquoted | Subject to word splitting and globbing; does not preserve boundaries |
| <code>"${args[@]}"</code> | Preserves each element of a Bash array |

When you want to forward arguments received from a caller intact, commonly use:

~~~bash
run_next() {
  bash ./next-task.sh "$@"
}
~~~

Bash preserves count, order, spaces, and empty arguments. This is an important principle when writing wrapper scripts and CI pipelines.

### 8.3. Storing tool paths and invoking via argv

If a script needs to invoke a tool at a path containing spaces:

~~~bash
tool='/opt/my tools/bin/report'
"$tool" --format csv --output './out/bao cao.csv'
~~~

Quoting ensures <code>"$tool"</code> is **the name of one program**, while each parameter below has its own boundary. The example only runs if the tool actually exists.

There is no need—and you should not—build a "complete command line" in a variable and pass it through <code>eval</code> just to handle spaces.

## 9. Fifth Problem: Regex, JSON, and Strings with Many Special Characters

### 9.1. Regex containing asterisks, brackets, and dollar signs

A regular expression often contains characters that the shell also interprets specially. For example, finding lines starting with <code>ERROR</code>:

~~~bash
grep -E '^ERROR[[:space:]]+[0-9]+$' ./app.log
~~~

Single quotes keep the regex intact for **grep** to interpret according to regex syntax. Without quotes, some characters can be treated by the shell as syntax, globs, or argument separators.

However, shell quoting only protects data **before grep receives it**. It does not change grep's regex rules; to match a literal dot in a regex, you still must escape it according to regex syntax, such as <code>\.</code>.

### 9.2. JSON: prefer a JSON-generating tool

JSON contains double quotes, backslashes, and characters with **JSON's own** escaping rules. If you only need to pass a fixed JSON string in Bash:

~~~bash
json='{"user":"Lan Anh","enabled":true}'
printf '%s\n' "$json"
~~~

But if JSON values come from variables, do not concatenate strings manually without proper JSON escaping:

~~~bash
name='Lan "QA"'
# Manual string concatenation easily breaks when name contains quotes or control characters.
~~~

Use a proper JSON builder/serializer (such as <code>jq</code> when available) to guarantee standards-compliant escaping:

~~~bash
name='Lan "QA"'
jq -n --arg name "$name" '{user: $name, enabled: true}'
~~~

In this example, Bash quotes to preserve the argument <code>"$name"</code>; **jq** handles JSON escaping. Two different processing layers.

### 9.3. Here-documents for multi-line content

Bash provides *here-documents* to feed multi-line text into a command's stdin. If you want the content **not to expand variables or command substitutions**, quote the delimiter:

~~~bash
cat <<'END_TEXT'
Gia tri literal: $HOME
Chuoi literal: $(printf hello)
Ky tu * va ? giu nguyen
END_TEXT
~~~

Conversely, if the delimiter is unquoted, the here-document body can be expanded by Bash according to its rules:

~~~bash
name='Lan'
cat <<END_TEXT
Xin chao $name
END_TEXT
~~~

Here-documents are suited for multi-line templates. Do not confuse them with quoting a regular argument: a here-document **supplies stdin**, whereas <code>"$value"</code> **supplies one argument**.

## 10. PowerShell: Same Goal, Different Syntax from Bash

PowerShell also distinguishes syntax from data, but **does not follow all of Bash's rules**. In particular, PowerShell generally does not split a variable's string value into multiple arguments just because the value contains spaces, unlike unquoted variable expansion in Bash. PowerShell also uses a different escape character.

### 10.1. Single quotes keep strings literal

~~~powershell
$name = 'Lan Anh'
Write-Output 'Xin chao $name'
Write-Output 'C:\Program Files\Example'
~~~

The first line preserves the literal text <code>$name</code>, and the backslashes in the Windows path are preserved. To place a single quote inside a single-quoted string, **double the single quote**:

~~~powershell
Write-Output 'It''s working'
~~~

The result is <code>It's working</code>.

### 10.2. Double quotes interpolate variables and expressions

~~~powershell
$name = 'Lan Anh'
Write-Output "Xin chao $name"
Write-Output "Hom nay: $(Get-Date -Format yyyy-MM-dd)"
~~~

Inside PowerShell double quotes, <code>$name</code> is replaced by the variable's value; <code>$(...) </code> evaluates an expression or invokes a command and embeds the result into the string. Double quotes keep the text as a single string value, but **do not mean all interpolation is disabled**.

If you need to clarify a variable name boundary from text immediately following it, you can use the <code>${name}</code> syntax:

~~~powershell
$name = 'Lan'
Write-Output "${name}_report.csv"
~~~

Wrapping the variable name in braces prevents PowerShell from misparsing when the character immediately after the variable name could belong to a variable name or special syntax.

### 10.3. PowerShell escaping uses the backtick

PowerShell uses the **backtick** as its escape character in contexts where escaping is needed, such as inside double-quoted strings:

~~~powershell
Write-Output "She said: `"Hello`""
Write-Output "Literal dollar: `$HOME"
Write-Output "Dong 1`nDong 2"
~~~

In the code above, the character preceding the double quote, dollar sign, and letter <code>n</code> is the PowerShell backtick; it differs from Bash's <code>\</code>. The pair **backtick + n** represents a newline under PowerShell's escape semantics.

In PowerShell, an ordinary <code>\</code> is **not** the shell escape character for double quotes:

~~~powershell
$path = 'C:\Data Files\input.txt'
Write-Output $path
~~~

You can pass a path containing spaces via a string variable as shown above. Do not copy Bash's <code>\"</code> rule and expect PowerShell to behave identically.

### 10.4. Here-strings in PowerShell

For multi-line text, PowerShell provides *here-strings*. The single-quoted form keeps content literal:

~~~powershell
$json = @'
{"user":"Lan Anh","pattern":"$HOME"}
'@

Write-Output $json
~~~

The double-quoted form allows variable and expression interpolation:

~~~powershell
$name = 'Lan Anh'
$message = @"
Xin chao $name
Day la dong thu hai.
"@

Write-Output $message
~~~

The here-string opening marker must follow PowerShell syntax on its own line before the content, and the closing marker must be placed in the proper position according to the PowerShell version's rules. These here-strings are suitable for writing long templates, but when generating JSON with dynamic values, use a **JSON serializer**:

~~~powershell
$name = 'Lan "QA"'
@{ user = $name; enabled = $true } | ConvertTo-Json -Compress
~~~

This time PowerShell escapes properly according to JSON, without relying on manual quote concatenation.

### 10.5. Quoting a string does not guarantee a cmdlet will not treat it as a wildcard

In PowerShell, many cmdlets have a <code>-Path</code> parameter that allows wildcards. For example:

~~~powershell
Get-ChildItem -Path '*.log'
~~~

Even though <code>'*.log'</code> is in single quotes, **Get-ChildItem** can still interpret that string as a wildcard because of the semantics of the <code>-Path</code> parameter.

If you truly want to target a path containing <code>*</code>, <code>?</code>, or square brackets as **literal filename characters**, use the <code>-LiteralPath</code> parameter when the cmdlet supports it:

~~~powershell
Get-Content -LiteralPath './data[backup].txt'
~~~

This is especially useful with <code>[...]</code> in filenames: PowerShell does not have to infer them as a wildcard pattern if you choose the literal parameter.

## 11. Bash and PowerShell: Comparing Common Differences

| Need | Bash | PowerShell |
| --- | --- | --- |
| Keep string literal | <code>'$HOME *.txt'</code> | <code>'$HOME *.txt'</code> |
| Interpolate variable in string | <code>"$HOME"</code> | <code>"$HOME"</code> for PowerShell variables; environment variables are <code>"$env:HOME"</code> |
| Escape dollar sign in double quotes | <code>"\$HOME"</code> | Backtick before <code>$</code> in a double-quoted string |
| Escape double quote in double quotes | <code>"\""</code> | Backtick before the double quote |
| Single quote inside single quotes | Close quote, escape quote, reopen quote | Double it: <code>''</code> |
| Path with spaces from variable | <code>"$path"</code> | <code>$path</code> is a single string value; use <code>&amp; $exe</code> if it is a program path |
| Variable value containing glob | Unquoted expansion can undergo pathname expansion | String variables are not automatically split/globbed Bash-style; cmdlets may interpret wildcards via <code>-Path</code> |
| Multiple arguments | Arrays and <code>"$@"</code>, <code>"${args[@]}"</code> | Arrays and *array splatting* <code>@args</code> |
| Literal file search pattern | Quote the pattern when passing to commands like <code>find</code> | Use <code>-LiteralPath</code> if the cmdlet supports it |

In this table, <code>$HOME</code> in Bash is a common environment or shell variable; in PowerShell, <code>$HOME</code> is an automatic variable for the HOME directory, while environment variables are accessed via <code>$env:HOME</code>. Do not conflate the two variable management mechanisms even if their displayed results may look the same.

### 11.1. Invoking a program by path in PowerShell

In PowerShell, you can use the **call operator** <code>&amp;</code> to invoke an executable whose path is in a variable:

~~~powershell
$exe = 'C:\Program Files\Example\tool.exe'
& $exe --version
~~~

If you want to pass arguments as an array:

~~~powershell
$exe = 'C:\Program Files\Example\tool.exe'
$toolArgs = @('--input', 'C:\Data Files\input.csv', '--mode', 'test')
& $exe @toolArgs
~~~

The paths above are examples and will only run if the file actually exists. In PowerShell, <code>&amp;</code> is the command invocation operator, **not** the background execution operator as in Bash.

Do not concatenate the program name and all parameters into one variable and call <code>&amp; $fullCommand</code>. The call operator expects a program path/name; it does not automatically parse an arbitrary string into a command plus multiple arguments.

### 11.2. Some native tools on Windows have their own rules

When PowerShell invokes an external program, arguments must cross the boundary to a **native process**. The PowerShell version, platform, and how the target program processes its command line can create differences, especially with nested quotes or empty parameters.

Modern PowerShell has an improved argument-passing mechanism for native commands compared to Windows PowerShell 5.1. For critical CLIs, test against the actual target program instead of assuming Bash and PowerShell rules are identical. Avoid solving issues via trial-and-error escape insertion without knowing which layer is parsing the string.

## 12. What Does Quoting Solve in Pipelines and Scripts?

### 12.1. Do not lose parameter boundaries in a Bash wrapper

A wrapper receiving user parameters should forward them intact:

~~~bash
#!/usr/bin/env bash

printf 'Wrapper nhan %s doi so\n' "$#"
bash ./worker.sh "$@"
status=$?
exit "$status"
~~~

When <code>"$@"</code> is used properly, filenames with spaces and empty parameters do not have their count altered. The wrapper also returns the child program's exit code for the caller or CI to check.

Do not write <code>bash ./worker.sh $*</code> when you want to preserve the caller's argv boundaries.

### 12.2. Redirection and pipelines are syntax; paths are data

~~~bash
input='./du lieu/input.txt'
output='./ket qua/output.txt'
grep -F 'ERROR' "$input" > "$output"
~~~

- The <code>&gt;</code> character is **intentionally left unquoted** so the shell performs redirection.
- <code>"$input"</code> and <code>"$output"</code> are quoted because they are filenames.
- <code>'ERROR'</code> is the string for grep to search for.
- Quoting **does not replace** error checking, read/write permissions, tool PATH, or command exit codes.

Similarly, if you quote <code>'|'</code>, it is a text argument and is no longer a pipeline operator.

### 12.3. Parameters starting with a hyphen

Suppose a file is named <code>-report.txt</code>. Even if you quote it, a program can still interpret a value starting with <code>-</code> as an option:

~~~bash
filename='-report.txt'
cat -- "$filename"
~~~

For programs that support <code>--</code>, this marker ends the options list so the following argument is treated as data. Another approach is using a path prefixed with <code>./</code> when appropriate.

**Quoting solves argument splitting; <code>--</code> solves the program parsing an argument as an option.** These are two separate layers that need checking independently. Not every tool supports <code>--</code> in the same way.

## 13. Quoting and Safety When Receiving External Data

### 13.1. Avoid passing data into eval and Invoke-Expression

You should not build command code from input values and then ask the shell to re-interpret it:

~~~bash
# Not recommended:
user_input='...'
# eval "some_tool $user_input"
~~~

~~~powershell
# Not recommended:
$userInput = '...'
# Invoke-Expression "some_tool $userInput"
~~~

These mechanisms allow data to be read back as command syntax, opening the door to command injection if inputs are not strictly controlled. Trying to sprinkle quotes in ad-hoc places is usually insufficient for protection when multiple string-parsing layers exist.

The proper approach is to pass parameters as **values**, not to assemble shell source code from untrusted strings:

~~~bash
pattern='some text'
grep -F -- "$pattern" ./input.txt
~~~

~~~powershell
$pattern = 'some text'
Select-String -LiteralPath './input.txt' -SimpleMatch -Pattern $pattern
~~~

Bash quotes to preserve a single parameter; <code>grep -F</code> requests a fixed-string search instead of regex; <code>--</code> ends options on grep versions that support it. PowerShell uses <code>-SimpleMatch</code> and <code>-LiteralPath</code> to state intent explicitly. The examples assume the input file exists.

### 13.2. Quoting does not automatically check permissions or valid data

Even when a path is passed accurately, a program can still write to the wrong location if the caller is allowed to choose an inappropriate path. Depending on the goal, verify allowed directories, data shapes, tool versions, and access permissions.

If an application needs to generate SQL, JSON, regex, HTML, or URLs, use the API or escaping function **of the target format itself**. Shell-layer quoting does not replace prepared statements, JSON serialization, or HTML encoding.

### 13.3. There is no single escape string that works across all layers

A real workflow can pass through these layers:

~~~text
User
  → Parent shell
  → Child shell: bash -c / pwsh -Command
  → CLI program
  → JSON / regex / SQL / path
~~~

Each layer has its own syntax and escaping rules. The more layers you concatenate into a single command string, the easier bugs appear. Reduce re-parsing steps by:

1. Passing argv with clear boundaries.
2. Passing scripts via <code>-c</code>/<code>-Command</code> only when there is a valid reason.
3. Keeping external data in parameters or stdin/files, not embedded inside command code.
4. Using a parser/serializer for the target format.

Example of Bash properly passing data to a child Bash:

~~~bash
value='Lan Anh; $(printf text)'
bash -c 'printf "Nhan duoc: <%s>\n" "$1"' _ "$value"
~~~

The parent shell only passes <code>"$value"</code> as an argument; the child shell reads it via <code>"$1"</code>. The <code>;</code> and <code>$(...)</code> characters remain **inside the data value** and are not parsed as new commands.

## 14. Common Mistakes and How to Diagnose Them

| Symptom | Common Cause | Fix |
| --- | --- | --- |
| File with spaces is treated as multiple files | Bash unquoted variable expansion | Use <code>"$file"</code> |
| <code>*</code> turns into a list of files | Globbing occurs before the program receives the parameter | Quote the pattern when you want the target program to handle it |
| String <code>$HOME</code> is replaced with a path | Using double quotes when literal was desired | Use single quotes or escape the dollar sign |
| Variable inside string is not replaced | Using single quotes when interpolation was desired | Use double quotes in the appropriate context |
| Script drops empty arguments | Forwarding unquoted <code>$@</code> | Use <code>"$@"</code> |
| PowerShell command treats filename with brackets as a pattern | Cmdlet accepts wildcard-enabled <code>-Path</code> | Choose <code>-LiteralPath</code> |
| Program treats filename as an option | Name begins with <code>-</code> | Use <code>--</code> if the tool supports it or a <code>./...</code> path |
| Nested quotes behave differently across shells | Bash and PowerShell escaping rules differ | Check the executing shell and pass structured argv |
| Errors or odd behavior when concatenating input into a command | Data is re-parsed via <code>eval</code>/<code>Invoke-Expression</code> | Invoke the program directly and pass parameters |

To diagnose in Bash, <code>printf '<%s>\n' "$@"</code> inside a script helps inspect each received argument. To diagnose in PowerShell, you can print parameter values and types, inspect array element counts, or test with an argv-printing test program before calling the real tool.

## 15. Self-Check Practice

### Exercise 1. Predict the argument count in Bash

~~~bash
value='a b'
set -- $value
printf 'Khong quote: %s\n' "$#"

set -- "$value"
printf 'Co quote: %s\n' "$#"
~~~

**Expected result:** 2 then 1. Explain using *word splitting*.

### Exercise 2. Preserve special characters literally

Predict the output:

~~~bash
printf '<%s>\n' '*'
printf '<%s>\n' "$HOME"
printf '<%s>\n' '$HOME'
printf '<%s>\n' hello\ world
~~~

**Hint:** the first line passes a literal asterisk; the second expands HOME; the third keeps the literal text <code>$HOME</code>; the last preserves one string containing a space.

### Exercise 3. Test globs vs. patterns meant for the target program

In a test directory, create two files:

~~~bash
touch a.log b.log
printf 'Shell mo rong: <%s>\n' ./*.log
printf 'Mau literal: <%s>\n' './*.log'
~~~

**Question:** why can the first line print two filenames while the second prints exactly one pattern? If you need to find files across subdirectories using <code>find</code>, should you quote <code>'*.log'</code>?

**Guided answer:** yes. <code>find</code> needs to receive the pattern to apply it during directory traversal.

### Exercise 4. Forward multiple arguments properly

~~~bash
bash -c 'printf "argc=%s\n" "$#"; printf "<%s>\n" "$@"' _ \
  'mot hai' '' 'ba*bon'
~~~

**Expected:** the argument count is 3; the second element is an empty string; the asterisk in the third element is preserved literally. Try removing the double quotes around <code>$@</code> **inside** the child command string yourself to observe what changes.

### Exercise 5. Compare PowerShell literal and interpolated strings

~~~powershell
$name = 'Lan Anh'
Write-Output 'Hello $name'
Write-Output "Hello $name"
Write-Output 'It''s working'
Write-Output "Duong dan: C:\Data Files\input.txt"
~~~

**Expected:** the single-quoted string preserves <code>$name</code>; the double-quoted string prints the value <code>Lan Anh</code>; doubling two single quotes produces one single quote; backslashes in the path are preserved.

### Exercise 6. Choose argument passing over command concatenation

Suppose the input is:

~~~text
Lan Anh; $(printf hello)
~~~

Write a Bash command that passes that entire content as **one** argument to <code>bash -c</code> without using <code>eval</code>. Then explain why passing via <code>"$1"</code> in the child shell does not execute the string <code>$(printf hello)</code> as command code.

**Hint:** refer to the argv-passing example in section 13.3. Compare the output and exit code against a simple string without special characters.

## 16. Checklist When Writing Commands and Scripts

1. **Which shell is running?** Bash, PowerShell, and CMD have different quoting/escaping rules.
2. **Is this data or syntax?** Data should normally be passed as values/argv; leave shell operators like pipelines or redirections unquoted when you genuinely intend to use them.
3. **What does the variable contain?** Spaces, glob characters, empty values, quotes, or backslashes?
4. **Does Bash need to preserve parameter boundaries?** Use <code>"$var"</code>, <code>"$@"</code>, and <code>"${array[@]}"</code> where appropriate.
5. **Does PowerShell have -Path or -LiteralPath parameters?** Choose literal when the data is a filename containing wildcard characters.
6. **Could a filename start with a hyphen?** Use <code>--</code> when the program supports it, or represent the path appropriately.
7. **Are you concatenating data into command code?** Avoid <code>eval</code>, <code>Invoke-Expression</code>, and unnecessary re-parsing layers.
8. **What is the target format?** JSON/regex/SQL need their own escaping handlers outside the shell quoting layer.
9. **Have you tested edge cases?** Filenames with spaces, quotes, asterisks, empty arguments, and relative paths.
10. **Have you checked output and exit codes?** Even with correct quoting, a command can still fail due to missing files, permissions, PATH, or the target program.

---

**Remember:** Quoting and escaping help the shell distinguish **data to preserve** from **syntax to interpret**. In Bash, pay attention to word splitting, pathname expansion, and how double quotes preserve argument boundaries; in PowerShell, distinguish single/double quotes, the backtick escape character, and parameters such as <code>-LiteralPath</code>. For automation, passing explicit argv and avoiding re-parsing data into commands makes results more accurate, secure, and testable.
