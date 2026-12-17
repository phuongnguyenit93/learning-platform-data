# Distinguishing Quote Characters in Source Code from Quote Characters in Data

> **Chapter:** Quoting and Characters  
> **Scope:** Quotes `'` and `"` can be **syntax** helping the shell understand a command, or **actual data characters** that must travel to a program, file, JSON, CSV, or another system. This lesson focuses on POSIX sh/Bash and PowerShell, explaining quoting, escaping, variable expansion, argument boundaries, and how to avoid misinterpreting data as command code.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **source quoting** (syntactic quotes), **literal quotes** (data characters), **display representation**, and **the receiving application's grammar**.
2. Predict when quotes are stripped during shell processing, and when they remain part of the passed value.
3. Write strings containing spaces, single quotes, double quotes, `$` signs, backslashes, and control characters clearly in POSIX sh/Bash.
4. Understand why quotes inside a **variable** do not automatically become syntactic quotes during ordinary shell variable expansion.
5. Contrast PowerShell's quoting, escaping, and interpolation rules with Bash; recognize exceptions when calling native programs.
6. Pass strings containing real quotes to files, JSON, CSV, regexes, and external programs without altering argument boundaries.
7. Avoid `eval` and `Invoke-Expression` when data is untrusted; prefer structured arguments and parameters.
8. Experiment on your own with `printf`, positional parameters, variables, and script blocks to test assumptions.

**Prerequisites:** Know how to open a shell, assign variables, use paths, and run basic commands. Examples use dummy data and require no administrative privileges.

## 2. Three Different Layers in One Command

Suppose you type:

~~~sh
printf '[%s]\n' "hello world"
~~~

Processing can be visualized as:

~~~text
LAYER 1: SOURCE CODE
        printf '[%s]\n' "hello world"
                          ^         ^
                        SYNTACTIC quotes
                    |
                    v
LAYER 2: ARGUMENT VALUES
        format: [%s]\n
        data:   hello world
                no quotes at either end
                    |
                    v
LAYER 3: PROGRAM OUTPUT
        [hello world]
~~~

The two double quotes in source code helped the shell keep `hello world` as **one word**. They are not characters inside the word's value.

Compare:

~~~sh
printf '[%s]\n' '"hello world"'
~~~

Output:

~~~text
["hello world"]
~~~

In the second command, **the two single quotes** are shell syntax. **The two inner double quotes** are data, passed to `printf` and appearing in the output.

### 2.1. Four concepts very easily confused

| Concept | Diagnostic Question | Illustration |
|---|---|---|
| **Source quotes** | Does the shell use those marks to group a word, prevent splitting, or control expansion? | `"a b"` keeps one argument. |
| **Data quotes** | Does the value after shell processing contain real quote characters? | `'"a b"'` yields the value `"a b"`. |
| **Escaped display format** | Is the tool printing raw data or a human-readable representation? | A debugger may show `"a b"` to represent a string. |
| **Receiving application syntax** | Do quotes carry meaning in JSON, CSV, or another parser? | `"` in `{"name":"Lan"}` is JSON syntax. |

**Remember:** "I see a quote character" is not enough to conclude it belongs to the value. You must determine whether you are looking at **source code**, **argument value**, or **output representation**.

## 3. POSIX sh/Bash: How Are Syntactic Quotes Processed?

### 3.1. Single quotes, double quotes, and backslashes

| Syntax | Primary Meaning | Data Result |
|---|---|---|
| `'hello world'` | Protects content verbatim; no variable expansion. | `hello world`. |
| `"hello world"` | Keeps one word; still allows certain expansions. | `hello world`. |
| `hello\ world` | Backslash protects the space. | `hello world`. |
| `'$HOME'` | `$` is data because it sits inside single quotes. | `$HOME`. |
| `"$HOME"` | Expands variable value inside double quotes. | Session's home value, if set. |

~~~sh
name='Lan'
printf '<%s>\n' 'hello $name'
printf '<%s>\n' "hello $name"
printf '<%s>\n' hello\ world
~~~

Output:

~~~text
<hello $name>
<hello Lan>
<hello world>
~~~

In the example, `<` and `>` are characters printed by `printf`'s format string. They do not appear simply because the shell used quotes.

### 3.2. Quote removal does not mean "delete every quote"

The shell runs the appropriate parsing and expansion steps, then strips quote/escape characters recognized **as syntax** (commonly called **quote removal**). It does not arbitrarily delete quotes that are **data**.

~~~sh
printf '[%s]\n' "hello world"
printf '[%s]\n' '"hello world"'
printf '[%s]\n' "'hello world'"
printf '[%s]\n' \"hello\ world\"
~~~

Output:

~~~text
[hello world]
["hello world"]
['hello world']
["hello world"]
~~~

Analysis:

1. `"hello world"`: the two double quotes wrapping the word are syntax, so they are gone from the data.
2. `'"hello world"'`: the two double quotes **inside** single quotes are real data characters.
3. `"'hello world'"`: the two single quotes **inside** double quotes are real data characters.
4. `\"hello\ world\"`: backslashes protect the two double quotes and the space; the two double quotes become data.

### 3.3. Two adjacent quoted segments can be one word

~~~sh
printf '[%s]\n' 'hello'"world"
printf '[%s]\n' 'hello' 'world'
~~~

Output:

~~~text
[helloworld]
[hello]
[world]
~~~

On the first line, two **adjacent** quoted segments merge into one word. The second line has whitespace **outside quotes**, creating two words. Quotes do not automatically create argument boundaries.

### 3.4. Putting a single quote into a value

In POSIX shells, you cannot write a literal single quote directly between a pair of single quotes and expect it to stay as data. You can concatenate three parts:

~~~sh
printf '%s\n' 'It'\''s ready'
printf '%s\n' "It's ready"
~~~

Output of both:

~~~text
It's ready
~~~

The first command has the structure `'It'` + `\'` + `'s ready'`. The `\` sits **outside** single quotes to protect one data single quote.

To put literal double quotes into data:

~~~sh
printf '%s\n' 'He said "ready".'
printf '%s\n' "He said \"ready\"."
~~~

Both print `He said "ready".`. Prefer whichever form has fewer escapes and reads most clearly.

## 4. Quotes Inside a Variable Do Not Automatically Become Syntax

This is an essential rule when processing text from parameters, files, or environment variables.

~~~sh
value='"two words"'
printf '<%s>\n' "$value"
~~~

Output:

~~~text
<"two words">
~~~

`value` **contains** double quotes at both ends. The quotes in the **source code** of `"$value"` protect the expansion as one argument; the quotes **inside the value** are kept as data.

### 4.1. Storing quotes in a variable does not replace quoting

~~~sh
value='"two words"'
printf '<%s>\n' $value
~~~

With normal `IFS`, the output can be:

~~~text
<"two>
<words">
~~~

Reason: `$value` is unquoted, so POSIX shell/Bash can perform **field splitting** on whitespace, and then **pathname expansion** if applicable. The two `"` characters coming from data **are not re-parsed by the shell** as source quotes.

**Practical rule:** If you want to pass a variable value as one argument in POSIX sh/Bash, prefer `"$value"`. Do not set `value='"some string"'` and expect unquoted `$value` to group itself properly.

### 4.2. Characters that look like operators are still just data

~~~sh
text='hello | cat'
printf '<%s>\n' "$text"
~~~

Output:

~~~text
<hello | cat>
~~~

The `|` inside the variable's data does not automatically create a pipeline. Likewise, expansion results containing `;`, `>`, `"`, or a string looking like `$(...)` do not automatically turn into shell syntax during a normal expansion pass.

**Do not overgeneralize:** Even though operators are not re-parsed, using an **unquoted** variable can still trigger field splitting and pathname expansion, altering the argument count or picking unintended filenames.

### 4.3. Only a second parse turns data into code

Constructs like `eval` in POSIX/Bash or concatenating a command line and passing it to another `sh -c` can cause a **second syntax parse**.

~~~sh
# Do not run with untrusted input:
# eval "some_tool $user_text"
~~~

If `user_text` contains special characters, the new parse can interpret them as code. The right approach is keeping command structure fixed and passing values through arguments, stdin, or a data interface.

## 5. Argument Boundaries vs. How Arguments Are Displayed

~~~sh
(
    set -- "first part" '"quoted part"' third
    printf 'count=%s\n' "$#"
    printf '[%s]\n' "$@"
)
~~~

Output:

~~~text
count=3
[first part]
["quoted part"]
[third]
~~~

`"$@"` keeps each positional parameter as a separate argument, even when values contain spaces. The double quotes around the positional parameter expansion in source code protect the forwarding; the double quotes **inside the second parameter** are data.

### 5.1. Arguments do not necessarily get printed with quotes

A debugging tool might print:

~~~text
args: ["first part", "second part"]
~~~

Those quotes may only be a **display representation of a string list**, not part of the real arguments. To know whether a string has quotes at its ends, know the tool's format or inspect data unambiguously.

In Bash, `printf '%q'` can display **a representation of the value valid in Bash syntax**, though it is neither POSIX-standard nor a raw byte dump. Backslashes/quotes added by the tool in that representation are not necessarily in the original data.

### 5.2. Shell builtins and process argv are two layers

`printf` in many shells is a builtin, so it does not necessarily spawn an external process or OS `argv`. In this lesson, `printf` examples are used to demonstrate **logical argument counts and values received by the command**. When running a native program, how the OS and runtime marshal data into argv can differ between Unix and Windows.

## 6. JSON, CSV, and Regex Have Their Own Quoting Rules

### 6.1. Quotes in JSON are data that the shell must preserve

~~~sh
payload='{"name":"Lan Nguyen","active":true}'
printf '%s\n' "$payload"
~~~

Output:

~~~json
{"name":"Lan Nguyen","active":true}
~~~

The two **single quotes wrapping the text** are shell syntax. The **double quotes inside the curly braces** belong to the value and also belong to **JSON grammar**.

Do not manually concatenate JSON strings from untrusted data; when building real payloads, use your language's serializer or a compatible JSON generator tool.

### 6.2. CSV quotes are not shell quotes

~~~csv
name,description
Lan,"hello, world"
~~~

In CSV, two `"` characters enclose a field containing a comma. When passing a whole CSV row through a shell, those characters must be preserved in the **value**; shell quoting does not automatically produce valid CSV syntax.

### 6.3. Shell quoting does not disable regex

~~~sh
printf '%s\n' 'a.b' | grep -F 'a.b'
~~~

`-F` tells `grep` to search for the literal string `a.b`. If replaced with `grep -E 'a.b'`, the dot carries **regular expression** meaning and can match any single character. Quoting a pattern in the shell is not equivalent to regex escaping.

Similarly in PowerShell, `Select-String -SimpleMatch` differs from merely putting `-Pattern` inside quotes.

### 6.4. A filename actually containing quotes differs from a quoted name

~~~sh
filename='report "final".txt'
printf 'filename=<%s>\n' "$filename"
~~~

The `filename` value contains **real** double quotes as part of the filename. By contrast, `"report final.txt"` in source code merely uses two quotes to group a word, without putting quotes in the filename.

## 7. POSIX sh and Bash-Specific Extensions

### 7.1. Backslashes inside double quotes have specific rules

In POSIX shells, a backslash outside quotes ordinarily protects the following character. Inside double quotes, a backslash is handled specially only before certain characters such as `$`, `"`, backslash, backtick, and newline under standard rules.

~~~sh
printf '[%s]\n' a\ b
printf '[%s]\n' "a b"
printf '[%s]\n' "a\"b"
printf '[%s]\n' 'a"b'
~~~

Output:

~~~text
[a b]
[a b]
[a"b]
[a"b]
~~~

Do not apply the rule "backslashes are always stripped" to every position. Additionally, `printf` has its own format/escape rules; for instance, `\n` in the format string is not equivalent to every occurrence of `\n` inside data arguments.

### 7.2. Globs can expand when variables are unquoted

~~~sh
pattern='*.txt'
printf 'pattern=<%s>\n' "$pattern"
~~~

The command prints literal `*.txt`. However, if you use unquoted `$pattern`, the shell can replace `*.txt` with filenames ending in `.txt` in the CWD. That is glob processing, not quotes in a value turning into code.

### 7.3. Bash has ANSI-C quoting

~~~bash
printf '%s\n' $'line 1\nline 2'
~~~

In Bash, `$'...'` can turn the `\n` escape into a newline. POSIX `sh` is not required to support this syntax. When writing portable scripts, use `printf` with an appropriate format or another data-passing method.

### 7.4. Here-document: quoting the delimiter vs. quotes in the body

~~~sh
name='Lan'

cat <<'DATA'
Hello $name
{"name":"Lan"}
DATA
~~~

Output:

~~~text
Hello $name
{"name":"Lan"}
~~~

Quotes around `DATA` on the here-document opening line **control whether expansion runs in the body**; they are not part of the data. Double quotes inside the JSON string belong to the **body data**.

If you write `cat <<DATA` with an unquoted delimiter, the shell can perform expansions in the body according to its rules. Determine whether the body is literal data or an interpolated template rather than guessing from quotes appearing inside the content.

## 8. Nested Shell Invocations: Two Syntax Parses Occur

`sh -c` launches another shell to parse **a new piece of source code**. This is where you must clearly distinguish quotes of the **parent shell**, quotes of the **child shell**, and quotes **inside data**.

~~~sh
value='"two words"'
sh -c 'printf "<%s>\n" "$1"' _ "$value"
~~~

Output:

~~~text
<"two words">
~~~

~~~text
Parent shell reads:
  sh -c 'printf "<%s>\n" "$1"' _ "$value"
          |                         |
          | child shell source code +-- one data argument
          v
Child shell parses:
  printf "<%s>\n" "$1"
  $0 = _
  $1 = "two words"  (has two data " characters)
~~~

The single-quote layer wrapping `printf ...` source code is processed by the **parent shell**. The double-quote layer around `$1` sits inside source code parsed by the **child shell**. The `value` with two literal quotes is passed intact into the first parameter.

**Good design pattern:** When `sh -c` is needed, keep the **child source code fixed** and pass data via positional parameters like `$1`, `$2`. Never put untrusted data into the child command's **source code string** itself.

## 9. PowerShell: Quoting Syntax and String Data

PowerShell has a different grammar from POSIX/Bash: its parser has expression mode, argument mode, and its own forms of interpolation and escaping.

### 9.1. Single quotes and double quotes

~~~powershell
$name = 'Lan'
Write-Output 'Hello $name'
Write-Output "Hello $name"
Write-Output '"hello world"'
Write-Output "'hello world'"
~~~

Output:

~~~text
Hello $name
Hello Lan
"hello world"
'hello world'
~~~

In PowerShell, single quotes create literal strings (aside from doubling an inner single quote), whereas double quotes allow variable or subexpression interpolation. Quotes **wrapping the source string** are not part of the data; quotes **of the opposite kind inside the string** are data characters.

### 9.2. Literal single quotes inside a PowerShell string

Inside a PowerShell single-quoted string, write **two consecutive single quotes** to represent one data single quote:

~~~powershell
$message = 'It''s ready'
Write-Output $message
~~~

Output:

~~~text
It's ready
~~~

This rule **differs** from POSIX sh/Bash, where the equivalent is usually written `'It'\''s ready'` or `"It's ready"`.

### 9.3. Literal double quotes inside a double-quoted string

PowerShell normally uses the **backtick** character to escape in appropriate contexts:

~~~powershell
$message = "He said `"ready`" today."
Write-Output $message
~~~

Output:

~~~text
He said "ready" today.
~~~

In the code above, the backticks preceding the double quotes play a syntactic role, while the protected double quotes become data. **Do not replace backticks with backslashes out of Bash habit** when writing PowerShell strings.

### 9.4. Interpolated expressions are not literal text

~~~powershell
$name = 'Lan'
$count = 2
Write-Output "User=$name; total=$($count + 1)"
Write-Output 'User=$name; total=$($count + 1)'
~~~

Output:

~~~text
User=Lan; total=3
User=$name; total=$($count + 1)
~~~

`$($count + 1)` inside a double-quoted string is evaluated by PowerShell as a **subexpression**. Inside a single-quoted string it is merely data.

### 9.5. Strings from variables are not automatically re-parsed as commands by PowerShell

~~~powershell
$value = '"two words"'
$text = 'hello | Get-Date'

Write-Output $value
Write-Output "$value"
Write-Output $text
~~~

Output:

~~~text
"two words"
"two words"
hello | Get-Date
~~~

The quotes and the `|` operator inside variables are only data in this example. Unlike POSIX sh/Bash, PowerShell does not automatically perform **IFS-style field splitting** on a variable string just because you wrote `$value` unquoted.

PowerShell quoting still matters when writing literals in source code, interpolating variables, choosing cmdlet parameters, or invoking native programs. You cannot take a Bash quoting recipe and apply it verbatim to PowerShell.

## 10. PowerShell: Here-Strings and Multi-Line Data

PowerShell has literal and expandable here-strings:

~~~powershell
$name = 'Lan'

$literal = @'
Hello $name
{"name":"Lan"}
'@

$expanded = @"
Hello $name
{"name":"Lan"}
"@

Write-Output $literal
Write-Output $expanded
~~~

Output:

~~~text
Hello $name
{"name":"Lan"}
Hello Lan
{"name":"Lan"}
~~~

Here:

- A literal here-string uses opening `@'` and closing `'@`; these are **syntax**, not part of the value, and the body does not interpolate `$name`.
- An expandable here-string uses opening `@"` and closing `"@`; these are **syntax** and allow variable interpolation.
- The double quotes inside the JSON remain **real data**, not the here-string closing marker.

Here-strings have rules on opening/closing marker line placement and minor variations across PowerShell versions; for cross-version scripts, use the standard layout shown above (closing marker on its own line).

## 11. PowerShell: Application Data and Calling External Programs

### 11.1. Quoting in source does not replace literal parameters

~~~powershell
$path = './report [final].txt'
Get-Content -LiteralPath $path
~~~

`-LiteralPath` tells the **cmdlet** to resolve the filename literally without interpreting square brackets as wildcards. If you merely put the path in single quotes and pass it to `-Path`, many cmdlets can still treat wildcards at the **parameter-processing layer**.

Text search example:

~~~powershell
Select-String -LiteralPath './notes.txt' -SimpleMatch -Pattern 'a.b'
~~~

`-SimpleMatch` chooses literal matching, not regex. Putting `a.b` in quotes only protects the string at the PowerShell layer; it does not itself change `-Pattern`'s semantics.

### 11.2. Native commands have their own argument-passing layer

When PowerShell invokes an external executable, data passes through the platform's argument-passing mechanism and the target program's runtime. PowerShell 7.3+ includes improvements for native argument passing; Windows PowerShell 5.1 and older versions can behave differently when values contain double quotes or are empty strings.

To test a tricky case:

1. Identify **the exact executable** being invoked.
2. Check the **PowerShell version** via `$PSVersionTable.PSVersion` and the platform.
3. Pass each argument separately; do not build a command string and evaluate it.
4. Use an argument-testing tool or the target program to verify **the actual values it receives**, rather than inferring solely from quotes shown in the terminal.

Do not assume every Windows application's argv parser works identically. A properly constructed PowerShell string does not guarantee every native application interprets it the same way.

### 11.3. Call operator vs. evaluating a code string

~~~powershell
$tool = 'Get-Date'
& $tool

$path = './notes.txt'
Get-Content -LiteralPath $path
~~~

`&` invokes a command by the supplied name or path. For paths containing spaces, you can use:

~~~powershell
$toolPath = 'C:\Program Files\Example\tool.exe'
# Run only when the executable actually exists:
# & $toolPath --version
~~~

Do not use `Invoke-Expression` to turn a command string combined with untrusted data into PowerShell code:

~~~powershell
# Do not run with untrusted data:
# Invoke-Expression "Get-Content $path"
~~~

**Rule:** Commands/parameters are code structure; filenames, text, tokens, and user-supplied arguments are **data**, not new code to parse.

## 12. Preserving Dynamic Argument Boundaries Without Building One "Command" String

### 12.1. POSIX sh: use positional parameters

~~~sh
(
    set -- --label '"two words"' --path './my notes.txt'
    printf '[%s]\n' "$@"
)
~~~

Output:

~~~text
[--label]
["two words"]
[--path]
[./my notes.txt]
~~~

`"$@"` forwards each separate argument while accurately preserving both spaces and data quotes. This is the portable solution when positional parameters are already available in POSIX sh.

### 12.2. Bash: use arrays when an argument list is needed

~~~bash
label='"two words"'
path='./my notes.txt'

args=(--label "$label" --path "$path")
printf '[%s]\n' "${args[@]}"
~~~

The output matches the POSIX pattern. Arrays and `"${args[@]}"` are **Bash-specific**; each element in the array is passed as a separate argument.

Do not use concatenation like:

~~~sh
# Do not do this with arbitrary data:
# command_text='tool --label "two words" --path ...'
# eval "$command_text"
~~~

The string above mixes syntax with data, then tries to rely on the parser to recover argument boundaries. Prefer **structured argument lists** over ad-hoc quoting on untrusted strings.

## 13. Quick Comparison: Bash/POSIX and PowerShell

| Goal | POSIX sh/Bash | PowerShell | Value After Parse |
|---|---|---|---|
| String with spaces **without data quotes** | `"two words"` | `'two words'` | `two words` |
| String **with** `"` at both ends | `'"two words"'` | `'"two words"'` | `"two words"` |
| String **with** `'` at both ends | `"'two words'"` | `"'two words'"` | `'two words'` |
| Keep `$` literal in source | `'$HOME'` | `'$HOME'` | `$HOME` |
| Variable interpolation | `"$name"` | `"$name"` | Depends on value and shell. |
| `'` inside text | `'It'\''s'` | `'It''s'` | `It's` |
| `"` inside text | `"He said \"hi\""` | PowerShell: use a double-quoted string, escaping literal quotes with a backtick | `He said "hi"` |
| JSON payload | `'{"name":"Lan"}'` | `'{"name":"Lan"}'` | `"` characters belong to JSON data. |
| Variable looking like an operator | `printf '%s\n' "$value"` | `Write-Output $value` | Does not automatically re-parse data as commands. |
| Path with literal wildcards | Quote the path and pass the tool's right option. | Use `-LiteralPath` on supporting cmdlets. | Filename is interpreted accurately. |

In this table, "Value After Parse" refers to **the value at the shell layer**. The receiving program may still use a JSON parser, CSV reader, regex, cmdlet binder, or its own native argv parser. Do not use shell quoting as a substitute for escaping/parameterization at those layers.

## 14. Diagnosing When Quotes "Disappear" or "Appear"

| Symptom | Which Layer to Check? | Possible Cause |
|---|---|---|
| Typed `"a b"`, yet program does not receive the two `"` marks. | Shell syntax. | The two quotes only grouped one word and were stripped when creating the value. |
| Typed `'"a b"'` and the program sees quotes. | Argument data. | Double quotes sat inside a literal single-quoted word. |
| Assigned `value='"a b"'`, then `$value` splits into two arguments. | POSIX sh/Bash expansion. | Quotes from data are not re-parsed; unquoted variable undergoes field splitting. |
| File with spaces reports "not found". | Word boundaries and file-open call. | Used unquoted variable or wrote the wrong path. |
| `grep -E 'a.b'` also matches `axb`. | Regex grammar. | `.` has regex meaning; shell quoting does not make it literal. |
| JSON lacks `"` around property names. | How the JSON payload was built. | Quotes were only used to protect the shell word, not put as real quotes inside JSON data. |
| Debugging tool prints extra backslashes/quotes. | Output representation. | The tool prints an *escaped representation*, not raw data. |
| Data gets executed as commands. | Re-parsing the string elsewhere. | Used `eval`, `Invoke-Expression`, or a dynamically concatenated child command string. |
| Bash and PowerShell yield different results. | Shell rules or native argument passing. | The two shells have different escaping/parameter binding rules. |

### 14.1. Four-step workflow

1. **Identify the shell** and, if invoking native commands, the platform/shell version.
2. **Underline quotes in source code:** which quotes open/close a string, which are escaped, and which are merely literal characters.
3. **Check argument counts and values:** POSIX sh/Bash can use `set --` + `printf '[%s]\n' "$@"`; PowerShell can use `Write-Output` with unambiguous strings.
4. **Check the receiving application's grammar:** JSON serializer, CSV writer, regex literal mode, cmdlet parameters, or native argv parser. Only then fix the actual command.

Do not fix issues by randomly adding extra layers of quotes. That can change argument counts or introduce literal quotes the program does not expect.

## 15. Preserving Data Without Turning Data into Source Code

### 15.1. Shell quoting does not replace data checks at other layers

If an application uses SQL, shell quoting only helps deliver the right text to the application; it does **not** replace parameterized queries. If an application uses JSON, proper JSON serialization/escaping is required. If an application uses paths, control permissions and scope; if using regex, use literal mode or proper regex escaping for the target.

### 15.2. Do not build command strings to "insert the right quotes"

Data can contain:

~~~text
; | > " ' $() [ ] *
~~~

These characters do not automatically become shell operators in a properly quoted normal variable expansion. However, if you concatenate them into a string and invoke a parser again, they can be treated as **syntax**. Keep commands fixed and pass data via arguments, parameter binders, stdin, or properly serialized config files.

### 15.3. Do not print secrets just to check quoting

Do not use `set -x`, `export -p`, environment dumps, or log raw arguments containing tokens/passwords just to inspect whether quotes remain. Traces can expose values after expansion. Use dummy sample strings sharing the same characteristics (spaces, quotes, slashes), then apply the verified handling.

### 15.4. Proper quoting does not guarantee a safe path

`"$path"` in Bash and `-LiteralPath $path` in PowerShell preserve syntactic interpretation of the path. However, they do **not** restrict which files may be read or written. For untrusted data, verify directory scope, permissions, symbolic links, and operation impact.

## 16. POSIX sh/Bash Lab: Testing Source Quotes and Data Quotes

**Goal:** directly observe quotes stripped as syntax and quotes preserved as data. No files or admin privileges required. Run the entire block in POSIX sh or Bash; the outer subshell avoids altering the interactive session's positional parameters.

### 16.1. Which quotes are inside the value?

~~~sh
(
    printf '%s\n' '--- source quotes versus data quotes ---'
    printf '[%s]\n' "two words"
    printf '[%s]\n' '"two words"'
    printf '[%s]\n' "'two words'"
    printf '[%s]\n' \"two\ words\"

    printf '%s\n' '--- count arguments ---'
    set -- "two words" '"two words"'
    printf 'count=%s\n' "$#"
    printf '[%s]\n' "$@"

    printf '%s\n' '--- variable with quote characters ---'
    value='"two words"'
    printf '[%s]\n' "$value"
    printf '[%s]\n' $value
)
~~~

**Expected output** in a shell with default `IFS`:

~~~text
--- source quotes versus data quotes ---
[two words]
["two words"]
['two words']
["two words"]
--- count arguments ---
count=2
[two words]
["two words"]
--- variable with quote characters ---
["two words"]
["two]
[words"]
~~~

Key takeaway to explain: the final section using unquoted `$value` splits on whitespace; the double quotes inside the **value** are not re-treated by the parser as word delimiters. If your shell has customized `IFS` or glob settings, test in a clean session with default configuration to compare.

### 16.2. Sample directory lab: globs vs. a literal string

**Preparation:** pick a directory where you have write permission and **no** `quote-data-lab` subdirectory exists yet. The commands create files only inside the lab directory; if `mkdir` fails due to a name collision, switch workspaces instead of deleting existing data.

~~~sh
(
    mkdir './quote-data-lab' || exit 1
    cd './quote-data-lab' || exit 1
    : > 'a.txt'
    : > 'b.txt'

    pattern='*.txt'
    printf 'quoted: <%s>\n' "$pattern"
    printf 'unquoted: <%s>\n' $pattern

    filename='report "final".txt'
    printf 'filename data: <%s>\n' "$filename"

    payload='{"title":"a b","valid":true}'
    printf 'JSON data: %s\n' "$payload"
)
~~~

Core output:

~~~text
quoted: <*.txt>
unquoted: <a.txt>
unquoted: <b.txt>
filename data: <report "final".txt>
JSON data: {"title":"a b","valid":true}
~~~

Here `pattern` did not change its value, yet **how the variable was used** caused the shell to handle globbing differently. The two double quotes in `filename` are filename data. The double quotes around JSON property names are likewise data passed along by the shell.

### 16.3. Child shell lab: passing data via parameters

~~~sh
(
    value='"data with quotes"'
    sh -c 'printf "child got: <%s>\n" "$1"' _ "$value"
)
~~~

Output:

~~~text
child got: <"data with quotes">
~~~

You just used **the quoting syntax of two shells** to preserve **a value containing literal quotes**, without needing `eval`.

## 17. PowerShell Lab: Literals, Interpolation, and Data Quotes

**Goal:** contrast PowerShell syntax with POSIX sh/Bash. Test in PowerShell using sample data; use a script block to limit variable changes in the caller's scope.

~~~powershell
& {
    $name = 'Lan'
    $value = '"two words"'
    $singleQuote = 'It''s ready'

    Write-Output '--- source quotes ---'
    Write-Output "Hello $name"
    Write-Output 'Hello $name'
    Write-Output '"two words"'
    Write-Output "'two words'"

    Write-Output '--- data stored in variables ---'
    Write-Output $value
    Write-Output "$value"
    Write-Output $singleQuote

    Write-Output '--- JSON as data ---'
    $json = '{"name":"Lan Nguyen","active":true}'
    Write-Output $json

    Write-Output '--- data that looks like a pipeline ---'
    $text = 'hello | Get-Date'
    Write-Output $text
}
~~~

Expected output:

~~~text
--- source quotes ---
Hello Lan
Hello $name
"two words"
'two words'
--- data stored in variables ---
"two words"
"two words"
It's ready
--- JSON as data ---
{"name":"Lan Nguyen","active":true}
--- data that looks like a pipeline ---
hello | Get-Date
~~~

You should be able to explain:

- Source double quotes interpolate `$name`; source single quotes preserve `$name` literally.
- Quotes inside `$value` are printed because they are data.
- A string containing `| Get-Date` does not create a pipeline when merely passed to `Write-Output`.
- JSON retains the quotes belonging to JSON syntax.

### 17.1. Paths are data, not word delimiters

~~~powershell
& {
    $filename = 'report "final".txt'
    $path = './report [draft].txt'
    Write-Output "Filename: $filename"
    Write-Output "Literal path value: $path"
}
~~~

The name `report "final".txt` has two real double quotes in its data, assuming a file is created with that name. Meanwhile, `[` and `]` inside `$path` can be treated as wildcards by cmdlets if you use the `-Path` parameter; `-LiteralPath` specifies the filename literally. These are **two separate problem layers**.

## 18. Self-Check Questions

1. In a POSIX shell, does `printf '%s\n' "hello world"` pass the two double quotes to `printf`?
2. How does `printf '%s\n' '"hello world"'` differ from question 1?
3. Why is `'hello'"world"` one word, while `'hello' 'world'` is two words?
4. Does `value='"a b"'` automatically protect the space when using unquoted `$value`?
5. Why is `"$value"` normally better than `$value` when passing a string as one argument in Bash?
6. Does a `|` taken from a variable string automatically create a pipeline during an ordinary expansion?
7. Which layer do the `"` characters in `'{"name":"Lan"}'` belong to after the shell processes it?
8. Why does `grep -E 'a.b'` not have the same semantics as `grep -F 'a.b'`?
9. In PowerShell, what value does `'It''s ready'` produce?
10. In PowerShell, which character is normally used to escape double quotes inside a double-quoted string?
11. Why does `Write-Output $value` with `$value = '"a b"'` still print the two double quotes?
12. When invoking a native program from PowerShell, what must be considered besides source quotes?
13. Is POSIX sh required to support Bash's `$'...'` syntax?
14. Why are a Bash array and `"${args[@]}"` better than concatenating a string and running `eval`?
15. Why does a quote appearing in debugger output not prove it exists inside the original string?
16. If a real filename contains double quotes, should you strip those quotes from the filename value before opening the file?

### 18.1. Short answers

1. No. The two quotes are shell syntax.
2. Question 2 has two **data** double quotes inside the passed value.
3. Adjacent quoted segments join into one word; whitespace outside quotes creates a word boundary.
4. No. Quotes from data do not turn back into quoting syntax.
5. Double quotes keep one value intact, avoiding unintended field splitting and pathname expansion.
6. No; operators coming from data via expansion are not automatically parsed as shell operators.
7. They belong to the **JSON value**; afterward the JSON parser uses them as JSON syntax.
8. `-E` interprets regex; `-F` searches for a literal string.
9. `It's ready`.
10. **Backtick**, per PowerShell's escaping rules.
11. Because quotes inside the variable are data characters, not new string delimiters for the parser.
12. PowerShell version, platform, native argv passing behavior, and the target program's parser.
13. No; it is an extension of Bash and other supporting shells.
14. Arrays preserve argument boundaries; `eval` re-parses data as code and creates injection risk.
15. A debugger may print an escaped/quoted *representation* to make the data readable.
16. No. When quotes belong to the real filename, removing them changes which file you try to access.

## 19. Checklist Before Passing Data to a Command

| Question | How to Handle |
|---|---|
| **Which shell is in use?** | Identify POSIX sh, Bash, PowerShell, or cmd.exe; do not mix escape syntaxes. |
| **Is this quote syntax or data?** | Distinguish word-delimiting quotes from characters that must survive parsing. |
| **How many arguments does the value need?** | POSIX: `"$@"`; Bash: arrays if needed; PowerShell: explicit parameters/values. |
| **Does the variable have spaces or globs?** | POSIX/Bash: use `"$value"` to keep one argument. |
| **Does the receiving app have its own grammar?** | Use a JSON serializer, CSV writer, literal regex mode, `-LiteralPath`, or appropriate API. |
| **Is there a child shell or second parse?** | Keep child source code fixed; pass data via parameters. |
| **Calling a native command from PowerShell?** | Check version and actual argv values if quotes or empty arguments are present. |
| **Is sensitive data involved?** | Test with dummy data; do not use traces/logs to print real secrets. |
| **Does it affect real files?** | Verify paths, permissions, and parsers before write/delete commands. |

**Lesson takeaway:** **Quotes in source code** help the shell understand word boundaries and control expansion, so they are normally stripped when forming values. **Quotes in data** are real characters that must be preserved when passing, displaying, or saving into formats like JSON/CSV. Existing quotes inside a variable do not automatically become new syntax during ordinary expansion. Clearly separating **source code → argument values → application data** will help you write Bash and PowerShell scripts that are accurate, testable, and secure.
