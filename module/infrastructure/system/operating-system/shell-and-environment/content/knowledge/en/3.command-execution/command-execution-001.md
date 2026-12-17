# Reading Commands, Tokenization, and Parsing

> **Chapter:** Command Execution  
> **Scope:** How a shell receives a command line, recognizes tokens and syntactic structures, expands values, and then dispatches the request to the executing command. This lesson uses Bash and PowerShell to illustrate general rules, differences, and how to read commands safely before writing scripts.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **input characters**, **tokens**, **words**, **arguments**, **operators**, **command structures**, and **exit codes**.
2. Split a command line into components without confusing spaces inside quotes with argument delimiters.
3. Explain the general sequence: **read → lexical analysis → parsing → expansion/evaluation → execution**, and recognize how these steps differ between Bash and PowerShell.
4. Read simple commands, compound commands, pipelines, redirections, and basic conditional execution.
5. Diagnose errors caused by incorrect quoting, escaping, whitespace, variable expansion, paths, and shell differences.
6. Write clear commands, avoid evaluating untrusted input strings as source code, and verify results using sample data.

**Prerequisites:** Know how to open a terminal and identify whether you are using Bash or PowerShell. Administrative privileges are not required; the hands-on exercises only create data in a dedicated directory.

## 2. Mental Model: An Input Line Does Not Go Straight to the Program

When you type:

~~~bash
grep -n "ERROR CODE" "./log app.txt" > matches.txt
~~~

You see a string of characters. The shell does not send that raw string directly to `grep`. It must determine which part is the command name, which parts are words/arguments, and which parts are shell operators; then the shell performs the necessary steps to invoke the program.

~~~text
Text entered by the user
  |
  v
Recognize special characters, word boundaries, and operators
  |      e.g., > is an operator; "ERROR CODE" is one word
  v
Parse into a command structure
  |      e.g., one simple command + stdout redirection
  v
Expand values / evaluate expressions per shell rules
  |      e.g., variables, quotes, globs, substitutions (shell-dependent)
  v
Resolve command name and prepare input/output
  |      e.g., locate grep, open matches.txt as the stdout target
  v
Execute command, receive data and exit status
~~~

This is a **learning model**, not an identical list of stages in every shell. Bash has its own expansion and word splitting rules; PowerShell has a parser that recognizes expression mode, argument mode, commands, pipelines, and .NET objects. A shell can also re-parse generated content in special cases such as nested commands or dynamic evaluation.

### 2.1. Six Commonly Confused Terms

| Term | Exact Meaning in This Lesson | Example |
|---|---|---|
| **Character** | Unit of text typed in. | `g`, space, `|`, `"`. |
| **Token** | Unit recognized by the syntactic reader; usually a word or operator. | `grep`, `"a b"`, `|`, `>`. |
| **Word** | A syntactic component that can become a command name, argument, redirection target, or variable assignment. | `"ERROR CODE"` is **one** word. |
| **Operator** | Symbol used by the shell to connect, separate, or control structure. | `|`, `>`, `&&` in Bash. |
| **Argument** | Value handed to a command after the necessary processing steps; the program/cmdlet itself interprets the meaning of that value. | `-n` is an argument that `grep` interprets as an option. |
| **Parsing** | Building a valid structure from tokens based on the shell's grammar. | Identifying two commands connected by a pipeline. |

**Important distinction:** `-n` is usually read by the shell as a word. Whether it means "show line numbers" is decided by **the `grep` program**. Similarly, the shell usually does not know what `--output` means to an external program; it simply passes the processed argument.

## 3. Practice Reading a Bash Line from Left to Right

Consider the command:

~~~bash
printf '[%s]\n' "xin chào" ban\ moi | sed -n '1,2p' > result.txt
~~~

### 3.1. Identify Token Boundaries

| Position | Token Seen in Source | Initial Role |
|---|---|---|
| 1 | `printf` | Word in the first command name position. |
| 2 | `'[%s]\n'` | Word containing print format; single quotes protect the content. |
| 3 | `"xin chào"` | One word despite containing a space. |
| 4 | `ban\ moi` | One word because `\` protects the space. |
| 5 | `|` | Pipeline operator. |
| 6 | `sed` | Word in the second command name position. |
| 7 | `-n` | Word that `sed` interprets as an option. |
| 8 | `'1,2p'` | Word that `sed` interprets as a processing expression. |
| 9 | `>` | Stdout redirection operator. |
| 10 | `result.txt` | Word used as the redirection target path. |

### 3.2. Build the Syntactic Structure

~~~text
Pipeline
  |
  +-- Command 1: printf
  |     +-- argument: '[%s]\n'
  |     +-- argument: "xin chào"
  |     +-- argument: ban\ moi
  |
  +-- Operator: |
  |
  +-- Command 2: sed
        +-- argument: -n
        +-- argument: '1,2p'
        +-- redirect stdout: > result.txt
~~~

After the shell processes quoting, `printf` receives the format string and **two** values: `xin chào`, `ban moi`. It prints two lines `[xin chào]` and `[ban moi]`. That data goes into `sed`, and `sed`'s stdout is written to `result.txt`.

When reading a pipeline, you must attach **the redirection to the right command**. Here, `> result.txt` is the redirection of the second command. Conversely, in `cmd1 > file | cmd2`, stdout of `cmd1` is redirected to the file so normally no data remains on the pipe for `cmd2`.

### 3.3. A Token Does Not Necessarily Equal One Argument After Expansion

In Bash:

~~~bash
name='Lan Nguyen'
printf '<%s>\n' "$name"
printf '<%s>\n' $name
~~~

Output:

~~~text
<Lan Nguyen>
<Lan>
<Nguyen>
~~~

In the first command, `"$name"` remains **one** argument. In the second command, `$name` is unquoted: under typical settings, Bash performs **word splitting** on `IFS` and turns it into **two** arguments. If an unquoted result contains wildcard characters, it can also undergo **pathname expansion**. Therefore, you must distinguish between *a word written in source code* and *the argument list after expansion*.

## 4. How Does Bash Recognize Syntax?

### 4.1. What Creates Boundaries

In Bash, unquoted spaces and tabs normally separate words; newlines can terminate commands. Some symbols such as `|`, `&`, `;`, `<`, `>`, `(`, `)` have specific syntactic roles when outside a protected context. Not every symbol needs spaces on both sides:

~~~bash
printf '%s\n' ready>output.txt
~~~

Bash still reads `>` as the redirection operator, not as part of the word `ready`. Usually you can put spaces on both sides of an operator to make inspection easier.

Compare:

~~~bash
printf '%s\n' "a|b"    # | is inside quotes: data
printf '%s\n' a\|b     # | is escaped: data
printf '%s\n' a | cat  # | is unprotected: pipeline operator
~~~

When teaching or reviewing commands, ask: **Is that symbol inside a protected string, or is the shell treating it as an operator?**

### 4.2. Quoting Determines Boundaries and Expansion Timing

| Bash Syntax | Main Effect | Illustration |
|---|---|---|
| `'...'` | Preserves literal content; does not expand variables inside. | `'$name'` gives literal `$name`. |
| `"..."` | Keeps one word while still allowing variable expansion and certain other expansions. | `"$name"` normally preserves spaces in the value. |
| `\x` | Protects a single character per Bash escaping rules; double quotes have exceptions. | `one\ two` is one word. |
| Adjacent fragments | Quoted and unquoted segments can concatenate into a single word. | `pre"$name"post` is still one word. |

Example:

~~~bash
name='An'
printf '%s\n' 'Hello $name'    # Hello $name
printf '%s\n' "Hello $name"    # Hello An
printf '%s\n' pre"$name"post  # preAnpost
~~~

When a variable expansion sits right next to other identifier characters, you can use Bash's curly-brace syntax to clarify the variable name boundary, such as writing the value of `name` followed by `post`. Bash variable expansion syntax must be learned according to Bash; do not extrapolate from PowerShell's `$env:NAME` syntax.

**Quoting is not just for filenames with spaces.** It also prevents unintended word splitting and pathname expansion, preserves user data boundaries, and prevents special characters from being interpreted as shell syntax.

### 4.3. Comments and Newlines

~~~bash
printf '%s\n' ready  # Comment after command
printf '%s\n' 'a#b'   # # inside a string is data
printf '%s\n' a#b     # # in the middle of a word usually remains data
~~~

In standard Bash mode, `#` starts a comment when it appears at the beginning of a word, outside quotes, and unescaped; therefore `a#b` is not the same as `a # b`. When a command string has an unclosed quote, the shell may display a secondary prompt and wait for continuation rather than running immediately.

### 4.4. From Structure to Value Expansion

According to Bash's general model, after reading and parsing, the shell processes the expansions applicable to each word: brace expansion, tilde expansion, parameter/variable expansion, command substitution, arithmetic expansion, process substitution (if supported), word splitting, pathname expansion, and quote removal. Not every word goes through every step, and some contexts such as assignments have their own rules.

~~~bash
folder='demo files'
printf '<%s>\n' "$folder"
printf '<%s>\n' $folder
printf '<%s>\n' *.txt
printf '<%s>\n' '*.txt'
~~~

- Line 1 prints one value `demo files`.
- Line 2 typically splits into `demo` and `files` due to unquoted variable expansion.
- Line 3 may receive `.txt` filenames in the current directory, depending on glob settings and existing files.
- Line 4 prints literal `*.txt`, because quotes prevent pathname expansion.

In Bash, `$(command)` is **command substitution**: the shell runs the subcommand and places the appropriate stdout output into the word position (with certain newline handling). This syntax differs from how PowerShell evaluates expressions via `$(...)`; do not treat them as completely identical mechanisms.

### 4.5. Variable Assignment Has Its Own Syntax

~~~bash
project='my workspace'
export APP_MODE=development
printf '%s\n' "$project"
~~~

`project='my workspace'` is Bash variable assignment syntax; spaces around `=` change how the parser interprets the line. Specifically, `project = 'my workspace'` is a request to invoke a command named `project` with arguments, not an assignment. `export` marks an environment variable to be passed to child processes upon launch.

## 5. Where Does PowerShell Parse Differently from Bash?

### 5.1. Expression Mode and Argument Mode

PowerShell has a full grammar for expressions, statements, and pipelines. In the general model, the parser switches between **expression mode** (positions where expressions are evaluated) and **argument mode** (after a command name, where command arguments are interpreted by their own rules).

~~~powershell
$total = 2 + 3
Write-Output $total
Write-Output (2 + 3)
~~~

In the assignment, `2 + 3` is evaluated to the number `5`. In `Write-Output (2 + 3)`, the parentheses instruct PowerShell to evaluate the expression before passing the result to the cmdlet. Do not assume that every arithmetic-looking sequence after a command name will automatically compute the same way.

PowerShell supports syntactic elements such as variables `$name`, strings, arrays `@(...)`, hashtables `@{...}`, script blocks `{ ... }`, and property access `$object.Name`. These are not Bash constructs.

### 5.2. Quoting and String Interpolation

~~~powershell
$name = 'An'
Write-Output 'Hello $name'           # Hello $name
Write-Output "Hello $name"           # Hello An
Write-Output "Length=$($name.Length)" # Length=2
~~~

| PowerShell Syntax | Meaning |
|---|---|
| `'...'` | Literal string; variables inside are not interpolated. |
| `"..."` | Expandable string with variable interpolation; use `$(...)` to interpolate complex expressions. |
| Backtick | PowerShell's characteristic escape character in appropriate contexts. |
| `-LiteralPath` | Parameter on many cmdlets to treat a path literally without interpreting wildcards. |

Although both shells have single and double quotes, **escaping rules are not the same**. For example, Bash commonly uses a backslash to escape characters outside quotes; PowerShell commonly uses a backtick in contexts that require escaping syntactic characters. For filenames containing spaces, wrapping the entire path in quotes is usually easier to read and less error-prone than escaping individual spaces.

### 5.3. Same Character, Different Semantics

~~~bash
# Bash: & outside quotes can send a job to the background.
sleep 1 &
~~~

~~~powershell
# PowerShell: & is the call operator, invoking a command via an expression.
$command = 'Get-Date'
& $command
~~~

Do not mechanically copy operators from Bash to PowerShell. For example, `&&` and `||` conditionally chain commands in Bash; PowerShell **7 and later** has corresponding pipeline chain operators, whereas **Windows PowerShell 5.1 does not support them**. Check the version before using them:

~~~powershell
$PSVersionTable.PSVersion
~~~

### 5.4. Cmdlet Parameters and External Program Arguments

~~~powershell
Get-ChildItem -Path '*.txt'
Get-ChildItem -LiteralPath './report[final].txt'
~~~

PowerShell parses the cmdlet call and **binds parameters** such as `-Path` and `-LiteralPath` according to the cmdlet definition. `-Path` on many cmdlets allows wildcards; `-LiteralPath` uses the path string literally. This is cmdlet/provider handling, not simply Bash-style pathname expansion before invoking a program.

When calling an **external program** from PowerShell, how tokens/values are turned into operating system parameters also depends on PowerShell, the platform, and the version. PowerShell 7.3+ includes improvements related to native argument passing; do not assume all external programs receive arguments identically to cmdlets or identically to Bash.

To see what a command name resolves to:

~~~powershell
Get-Command Get-ChildItem
Get-Command ls -All
~~~

In PowerShell, `ls` is commonly an alias for `Get-ChildItem`; Unix `ls` program options do not automatically become valid parameters for the cmdlet.

## 6. Reading Common Syntactic Structures

### 6.1. A Simple Command with Multiple Arguments

~~~bash
grep -F -n -- 'server ready' './app log.txt'
~~~

Read this as: invoke `grep`, use option `-F` (literal string matching), `-n` (line numbers), `--` (stop reading options per program convention), and pass two values `server ready` and `./app log.txt`. The shell only preserves word boundaries; `grep` itself determines what the options mean.

In PowerShell, searching for a literal string can be expressed more explicitly:

~~~powershell
Select-String -LiteralPath './app log.txt' -SimpleMatch -Pattern 'server ready'
~~~

`-SimpleMatch` requests simple string matching instead of regular expressions, and `-LiteralPath` treats the path literally.

### 6.2. Sequential or Conditional Command Lists

~~~bash
printf '%s\n' start; printf '%s\n' done
test -f './config.txt' && printf '%s\n' 'config exists'
test -f './config.txt' || printf '%s\n' 'config missing or check failed'
~~~

| Bash Symbol | How to Read It |
|---|---|
| `;` | End the preceding command, then move to the next; does not require the first command to succeed. |
| `&&` | Run the next part only if the preceding part returns a success status. |
| `||` | Run the next part only if the preceding part returns a non-success status. |
| `|` | Create a pipeline, connecting stdout to stdin between consecutive commands. |

**Do not confuse `||` with a complete "else".** In the `test -f` example, both "file does not exist" and other check errors can lead to the second branch. For complex control flow, write an explicit `if`.

### 6.3. Pipelines Connecting Results Across Steps

~~~bash
printf 'alpha\nbeta\n' | grep -F 'beta'
~~~

Bash typically connects the **stdout (bytes/text)** of the first command to the **stdin** of the next command. A pipeline is a shell construct; `|` is not an argument passed to `printf`.

~~~powershell
Get-Process |
    Where-Object { $_.ProcessName -like 'p*' } |
    Select-Object -Property ProcessName, Id
~~~

PowerShell passes **objects** through the pipeline between cmdlets; `Where-Object` runs a script block to inspect each object. An object does not turn into plain text just because the console renders it as a table. When PowerShell integrates with native commands, data crossing the boundary between the two worlds may need conversion.

### 6.4. Input and Output Redirection

~~~bash
grep -F 'ERROR' './app log.txt' > './matches.txt'
grep -F 'ERROR' './app log.txt' 2> './errors.txt'
grep -F 'ERROR' './app log.txt' >> './matches.txt'
~~~

In Bash, `>` typically writes stdout to a file and **overwrites** it if the file exists; `>>` appends; `2>` redirects stderr to a separate file. Common stream numbers are `0` = stdin, `1` = stdout, `2` = stderr. You can write `command < input.txt` when a command reads stdin.

PowerShell also supports redirection operators, including `>` and `2>`, but they operate within **PowerShell's stream model**, which includes additional streams such as Warning, Verbose, and Debug. File writing/encoding behavior and integration with native programs can differ from Bash and across PowerShell versions.

### 6.5. Control Grouping

~~~bash
( cd './demo' && printf '%s\n' "$PWD" )
printf '%s\n' "$PWD"
~~~

In Bash, parentheses create a group of commands running in a **subshell**; changing the CWD inside this group does not change the parent shell's CWD. Parentheses in PowerShell can represent an **expression**, with different execution rules. Identical-looking symbols are not enough to conclude that two shells create the same structure.

## 7. Common Traps When Reading and Writing Commands

### Trap 1: Assuming Every Space Produces a New Argument

~~~bash
printf '[%s]\n' 'one two'
printf '[%s]\n' one\ two
~~~

Both commands send **one** value `one two` to `printf`. Quoted or escaped spaces do not become word boundaries.

### Trap 2: Assuming Two Adjacent Quoted Segments Are Two Arguments

~~~bash
printf '[%s]\n' 'hello'"world"
~~~

Bash concatenates adjacent segments into **one** word `helloworld`. To pass two arguments, there must be an actual delimiter:

~~~bash
printf '[%s]\n' 'hello' 'world'
~~~

### Trap 3: Believing the Shell Automatically Recognizes Paths with Spaces

~~~bash
# Easily split into two words:
cat ./my notes.txt

# Correct when the filename is literally "my notes.txt":
cat './my notes.txt'
~~~

In PowerShell, prefer cmdlets with `-LiteralPath`:

~~~powershell
Get-Content -LiteralPath './my notes.txt'
~~~

### Trap 4: Confusing a String with an Executable Statement

~~~powershell
$tool = 'Get-Date'
$tool       # Outputs the string Get-Date.
& $tool     # Call operator executes the command named in the variable.
~~~

In Bash, a variable containing a command name can participate in word expansion, but building an arbitrary command string and re-evaluating it with `eval` is a different, risky matter. It is better to represent the command and its arguments separately.

### Trap 5: Confusing Syntax Error Messages with Program Errors

A **parse** error occurs when the shell cannot build a valid command structure (for example, an unclosed quote). A **command not found** error occurs after the shell understands the structure but cannot resolve the command name. A **file not found** error can happen when the shell prepares redirection or when the program itself opens a file. You must identify which layer the error belongs to in order to fix the right place.

### Trap 6: Forgetting That the Shell and the Program Have Two Sets of Rules

~~~bash
grep -n -- 'ready' './status.txt'
~~~

Bash builds and passes the arguments; `grep` decides `-n`, `--`, and the meaning of `ready`. The shell documentation explains how arguments are constructed; the program documentation explains how those arguments are used.

### Trap 7: Treating Input as Shell Code

If `userText` contains untrusted data, do not concatenate it into a command string to call `eval` (Bash) or `Invoke-Expression` (PowerShell). Those functions turn content into **executable syntax**; ad-hoc quoting or checks cannot replace passing data through arguments and parameters.

## 8. Reading Syntax Errors by Layer

When a command fails to run properly, check in order:

| Question | Symptom | How to Verify |
|---|---|---|
| Are you in the right shell? | Bash commands pasted into PowerShell raise operator errors, or vice versa. | Check the name and version of the open shell. |
| Is there an unclosed quote or bracket? | Shell waits for continuation; missing terminator message, `ParserError`. | Check every pair of `'`, `"`, `(`, `)`, `{`, `}`. |
| Is an operator outside quotes? | Pipeline does not happen or splits incorrectly. | Mark every `|`, `>`, `&&` outside strings. |
| Was a path split into multiple words? | File not found or extra parameter errors. | Quote the entire path; in PowerShell prefer `-LiteralPath`. |
| What does the variable expand to? | Argument count changes; glob expands unexpectedly. | Print values with delimiter markers before calling the command. |
| How is the command name resolved? | "command not found", alias invokes wrong tool. | Bash: `command -v` / `type`; PowerShell: `Get-Command`. |
| Did the program understand the parameters? | "unknown option", "missing argument". | Read help for the actual **program/cmdlet** invoked. |
| Is there an I/O or downstream error? | Empty target file, messages on stderr, unexpected status. | Check redirections, pipeline, and exit codes. |

Comparing status signals:

~~~bash
# Bash: capture the exit code immediately after the command being checked.
grep -Fq 'ready' './status.txt'
code=$?
printf 'exit code: %s\n' "$code"
~~~

~~~powershell
# PowerShell: $? is the Boolean status of the last operation.
Get-Item -LiteralPath './status.txt' -ErrorAction Stop
$?

# When calling a native program, $LASTEXITCODE stores the most recent exit code
# from the native program, not the code of every cmdlet.
~~~

Do not confuse Bash's `$?` (integer status of the most recent command) with PowerShell's `$?` (Boolean status of the last operation). For a Bash pipeline, the default status usually comes from the last command; `pipefail` can be enabled when you need to detect errors in earlier steps. PowerShell error handling also depends on terminating vs. non-terminating errors and `-ErrorAction`.

## 9. Lab: Split Words, Predict Output, Then Verify

**Setup:** Choose a working directory where you have write permission. Make sure no `parse-lab` subdirectory exists there yet. Follow **one** branch matching your actual shell. The commands below only create new sample data inside the lab directory.

### 9.1. Bash Branch

~~~bash
mkdir parse-lab
cd parse-lab

# Create a file with a space in its name.
printf 'alpha beta\ngamma\n' > 'two words.txt'

# Predict how many lines each command prints.
printf '[%s]\n' 'red blue'
printf '[%s]\n' red\ blue
printf '[%s]\n' 'red' 'blue'
printf '[%s]\n' 'red'"blue"

# Predict whether the filename is split into two arguments.
grep -F 'alpha beta' './two words.txt'

# Analyze the structure: one pipeline, two commands, one redirection.
cat './two words.txt' | grep -F 'alpha' > selected.txt
cat selected.txt

# Separate shell syntax from the program's condition check.
grep -Fq 'gamma' './two words.txt'
result=$?
printf 'match status: %s\n' "$result"

# Observe how the shell resolves a command name.
type printf
command -v grep

# Return to the parent directory after the lab.
cd ..
~~~

Expected output for the four `printf` commands:

~~~text
[red blue]
[red blue]
[red]
[blue]
[redblue]
~~~

In this example, `'red'"blue"` is one word, whereas `'red' 'blue'` has two words. The file `selected.txt` contains the line `alpha beta`. `grep -Fq` finds `gamma`, so the status is `0`. `type printf` may report that `printf` is a built-in; `command -v grep` may return the program path or another resolution depending on the system.

### 9.2. PowerShell Branch

~~~powershell
New-Item -ItemType Directory -Path './parse-lab' -ErrorAction Stop | Out-Null
Set-Location -LiteralPath './parse-lab'

# Create a file with a space in its name.
Set-Content -LiteralPath './two words.txt' -Value @('alpha beta', 'gamma')

# Recognize literal strings, interpolated strings, and expressions.
$word = 'blue'
Write-Output 'red $word'
Write-Output "red $word"
Write-Output (2 + 3)

# Distinguish wildcards from literal paths.
Get-Content -LiteralPath './two words.txt'
Select-String -LiteralPath './two words.txt' -SimpleMatch -Pattern 'alpha beta'

# Pipeline passes strings/objects between cmdlets.
Get-Content -LiteralPath './two words.txt' |
    Where-Object { $_ -like 'alpha*' } |
    Set-Content -LiteralPath './selected.txt'
Get-Content -LiteralPath './selected.txt'

# Observe how commands are actually resolved.
Get-Command Get-Content
Get-Command ls -All

Set-Location ..
~~~

Expected output of the three `Write-Output` commands: `red $word`, `red blue`, and `5`. The file `selected.txt` contains `alpha beta`. `Get-Command` shows the command type (cmdlet, alias, function, or executable), depending on the command name.

**Lab note:** In PowerShell, `-like` uses wildcards according to PowerShell matching rules; in Bash, `grep -F` matches literal strings. Both examples search sample data but use different filtering mechanisms.

### 9.3. Practice "Sight-Reading" Before Running

For each line below, write down: how many commands there are, which operators exist, how many value arguments there are, whether there is redirection, and which shell can understand that syntax.

~~~bash
printf '<%s>\n' "a b" c\ d > out.txt
test -f './ready.txt' && printf '%s\n' 'found'
grep -F 'WARN' './app.log' | sed -n '1,3p'
~~~

~~~powershell
Get-ChildItem -LiteralPath './my folder'
Get-Process | Select-Object -First 3 -Property ProcessName, Id
& 'Get-Date'
~~~

You do not need all the sample files referenced in these sight-reading lines. The goal is accurate analysis before deciding whether to execute. The `>` operators can overwrite real data if run in a different directory.

## 10. Sample Analysis Answers

**Bash Line 1:**

~~~bash
printf '<%s>\n' "a b" c\ d > out.txt
~~~

One `printf` command, three arguments passed to the command (format string and two values), one `>` operator, and one file target `out.txt`. Output sent to the file contains `<a b>` and `<c d>`; the two spaces inside the data are protected so they do not create extra arguments.

**Bash Line 2:** Two commands separated by `&&`. `printf` runs only when `test -f './ready.txt'` succeeds.

**Bash Line 3:** A pipeline consisting of `grep` and `sed`. `'WARN'` and `'1,3p'` are data/expressions for the two programs; the `|` operator belongs to the shell.

**PowerShell Line 1:** One `Get-ChildItem` cmdlet call with the named parameter `-LiteralPath` and a path value. Spaces inside the string do not split the path.

**PowerShell Line 2:** A pipeline consisting of `Get-Process` and `Select-Object`. The second tool selects the first three objects and their properties; the pipeline passes objects.

**PowerShell Line 3:** `&` is the call operator in PowerShell, invoking the `Get-Date` command from a command-name string. If pasted into Bash, a leading `&` has no equivalent interpretation.

## 11. From Reading Commands to Writing Safe Scripts

Before putting commands into a script, clearly separate **data** from **execution structure**. Untrusted data must be passed as arguments/parameters, not interpreted as new commands.

Bash example searching for a user-supplied literal string:

~~~bash
#!/usr/bin/env bash
# Run: bash search-literal.sh PATTERN FILE

if [ "$#" -ne 2 ]; then
    printf 'Usage: %s PATTERN FILE\n' "$0" >&2
    exit 2
fi

pattern=$1
file=$2

# -- prevents a pattern starting with - from being read as a grep option.
grep -F -- "$pattern" "$file"
status=$?

if [ "$status" -eq 0 ]; then
    exit 0    # Match found.
elif [ "$status" -eq 1 ]; then
    exit 1    # No match found.
else
    exit 2    # File read error or other execution error.
fi
~~~

PowerShell example with the equivalent goal:

~~~powershell
# Run: ./search-literal.ps1 -Pattern 'alpha beta' -FilePath './two words.txt'
param(
    [Parameter(Mandatory = $true)]
    [string]$Pattern,

    [Parameter(Mandatory = $true)]
    [string]$FilePath
)

try {
    if (-not (Test-Path -LiteralPath $FilePath -PathType Leaf)) {
        [Console]::Error.WriteLine("File not found: $FilePath")
        exit 2
    }

    $foundLines = Select-String -LiteralPath $FilePath -SimpleMatch -Pattern $Pattern -ErrorAction Stop

    if ($foundLines) {
        $foundLines | ForEach-Object { $_.Line }
        exit 0
    }

    exit 1
}
catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 2
}
~~~

**Design intent:** In both scripts, `pattern`/`Pattern` is search data and `file`/`FilePath` is a path. Quoting in Bash and `-LiteralPath` with `-SimpleMatch` in PowerShell ensure data preserves its intended meaning. Both scripts use an explicit status contract (0 = found, 1 = not found, 2 = error/invalid invocation) so upstream callers can handle outcomes properly. In production applications, you also need to handle unreadable files, binary data, encoding, and version compatibility.

In Bash, do not build a command by concatenating a string and calling `eval`. If you need a dynamic set of arguments, use a Bash array and pass each element with `"$@"` or an appropriately quoted array expansion. In PowerShell, use named parameters or **splatting** to pass structured data, avoiding `Invoke-Expression`.

## 12. Self-Check Questions

1. In `printf '%s\n' "a b"`, how many arguments is `a b`? Why?
2. In Bash, is `'hello'"world"` one word or two words?
3. Is `>` in `tool > out.txt` interpreted by the shell as an argument to `tool` or as a syntactic operator?
4. Why do `grep -n` and `Select-String -Pattern` both have a hyphen yet use different interpretation mechanisms?
5. Give an example where one word in Bash source code becomes two arguments after expansion.
6. What is the fundamental difference between a Bash pipeline and a PowerShell pipeline?
7. In Bash, how is the string `a|b` interpreted when placed inside quotes?
8. Does `&` mean the same thing in Bash and PowerShell?
9. Does a missing quote error belong to the parse stage or the program's file-processing stage?
10. How must spaces in the path `two words.txt` be handled in each shell?
11. When a user-supplied variable contains special data, why is passing it via arguments safer than calling `eval` / `Invoke-Expression`?
12. In the Bash example `cmd1 | cmd2 > out.txt`, which command's stdout does `out.txt` receive?

**Mastery criteria:** Correctly mark words/operators for at least three command lines; explain why expansion results change the argument count in Bash; accurately predict the roles of quoting, redirection, and pipelines; and fix an example containing a path with spaces. Once you have mastered these points, you can move on to deeper lessons on quoting, environment variables, I/O streams, pipelines, exit codes, and scripting.

## 13. Quick-Apply Summary

| When reading a command, ask… | Action to take |
|---|---|
| "Is this Bash or PowerShell?" | Identify the shell and version before predicting semantics. |
| "How many commands are there?" | Find command boundaries, pipelines, conditionals, and groupings. |
| "Which symbols are syntax?" | Identify unquoted operators, then attach redirections to the right command. |
| "How many words and arguments are there?" | Mark quotes/escapes; trace expansion and parameter binding per shell. |
| "Who interprets `-n` / `-Path`?" | Distinguish shell syntax from program/cmdlet option rules. |
| "Could data become code?" | Pass data via arguments; avoid `eval`/dynamic string evaluation. |
| "Is the result trustworthy?" | Check stdout, stderr, exit codes, and target files on sample data. |

**Key takeaway:** Before a shell executes a task, it has already decided what is syntax and what is data. Quoting, escaping, expansion, and operators alter that decision. Reading command structure accurately is a prerequisite for writing scripts that are testable, handle errors properly, and run safely across Bash or PowerShell environments.
