# Distinguishing Input Data from Executable Code

A string like `report 2026.csv` may simply be a filename. However, when a developer concatenates that string into a shell command and asks the shell to parse it again, the same set of characters can be interpreted as **control syntax** instead of a data value. The boundary between **input data** and **executable code** is therefore the foundation of writing safe scripts, invoking programs, and building secure automation.

The lesson **"Distinguishing Input Data from Executable Code"** belongs to the **Security** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The module helps you master shells, paths, quoting, environment variables, I/O streams, pipelines, exit codes, scripts, and processes, while distinguishing Bash from PowerShell for safe, testable automation. This lesson focuses on **how to identify data and code across each parser layer**, especially when using Bash, PowerShell, CMD, or a program launching child processes. Do not assume a single escaping rule works across all shells and languages.

**After this lesson, you will be able to:**

- Explain what **code**, **data**, **parser**, **trust boundary**, and **command injection** are.
- Know when a string is literal data and when it is treated as syntax interpreted by a specific parser.
- Pass paths, filenames, patterns, and user-supplied strings as **separate arguments**, rather than concatenating them into a shell command string.
- Understand how quoting and expansion differ across Bash, PowerShell, and CMD; clearly understand the limits of escaping.
- Avoid `eval`, untrusted `source`, `Invoke-Expression`, `sh -c`, `cmd /c`, or string-based shell execution APIs when unnecessary.
- Distinguish **shell injection**, **option injection**, **path traversal**, **logic abuse**, **configuration injection**, and other parser risks.
- Use Bash arrays, PowerShell argument arrays, and Python `subprocess.run([...], shell=False)` to preserve argument boundaries.
- Design validation, allowlists, least privilege, secret handling, logs, and exit codes in the right places.
- Self-verify with an inspector program that only prints `argv` instead of running data-mutating operations.
- Identify and fix common anti-patterns during code review.

**Overarching principle:** keep external input as **data** for as long as possible; use **structured APIs** to declare executables, arguments, paths, and options; only execute code from **trusted and controlled** sources.

## 1. How Does Data Differ from Executable Code?

A program can process the same text string in multiple ways.

~~~text
Text: hello; echo world

Case A: filename data
  -> "hello; echo world" is a single string

Case B: an argument sent directly to an executable
  -> the executable receives a string containing a semicolon

Case C: source content fed into a shell
  -> the shell may interpret ; as the boundary between two commands
~~~

What decides this is not whether a character is inherently "dangerous", but **which parser is invoked, at which step, and whether the text becomes source code for that parser**.

### 1.1. What Is Code Within the Shell Scope?

Code consists of constructs that the shell is authorized to interpret into actions: command names, the pipeline operator `|`, redirection `>`, the command separator `;`, command substitution `$(...)`, conditionals, loops, function declarations, etc.

### 1.2. What Is Data?

Data consists of values processed by a program as **arguments, filenames, file contents, configuration values, display strings, or payloads**. Data can contain characters that look like syntax and still remain purely data if it is never passed through a parser that interprets them as code.

### 1.3. A Quote Does Not Automatically Protect Every Context

Single and double quotes only have meaning **within a specific parser language**. Quoting that is valid in Bash does not guarantee safety in CMD, PowerShell, SQL, URLs, YAML, or a command string parsed twice.

### 1.4. Code and Data Can Switch Roles Across a New Layer

In JSON, a field `{"name":"a;b"}` is data. If an application reads that field and concatenates it into `sh -c "... "`, it has **promoted data back into a source code position**. This is the exact point where the trust boundary must be controlled.

## 2. Parsers and Parsing Layers

Consider one possible path:

~~~text
User input
    |
    v
Application string construction
    |
    v
Shell parser (if any)  ----> commands, redirects, expansions
    |
    v
OS process creation
    |
    v
Executable's CLI parser ----> options, positionals
    |
    v
Business logic ----> file/network/database operations
~~~

Each layer has different syntax and guarantees. An **argument list** eliminates shell parsing of data into syntax along a direct invocation path, but it **does not remove** the target tool's option parser or business validation.

### 2.1. Examples of the Same Value Across Different Layers

| Value | In Bash source | In native argv | In file path logic |
| --- | --- | --- | --- |
| `a b` | May split into two words if unquoted during expansion | One argument if the API preserves boundaries | Can be a single filename |
| `a;b` | `;` can separate commands if in shell source | One literal argument | Filename containing `;` if the OS supports it |
| `*.log` | May undergo pathname expansion | A literal pattern when the shell does not expand it | The tool may glob it itself if designed to |
| `--delete` | A single word | One literal argument | The CLI parser may treat it as an option |
| `$(date)` | Can be command substitution when in source | Just literal text in direct argv | A filename with special characters if permitted |

### 2.2. A Global Character Blocklist Is Never Enough

Blocking `;` still leaves other shell/logic syntax exposed; blocking all special characters breaks valid filenames and international data. Instead, design **structural boundaries** and validate by type and intent, rather than relying on a "blacklist of dangerous characters".

### 2.3. You Do Not Need a Shell to Run an Executable

Most applications have direct process-creation APIs. For example, Python's `subprocess.run(["mytool", "--name", value], shell=False)` keeps `value` as a single argument without asking Bash or CMD to parse a combined string.

### 2.4. Not Invoking a Shell Does Not Mean "Completely Safe"

Even without a shell parser, a tool might support options such as `--output`, `--config`, `--plugin`, or a positional path to open sensitive files. You must examine the **tool's contract** and the child process's privileges.

## 3. Trust Boundary: Where Does Data Come From?

A **trust boundary** is the boundary between zones or actors with different privileges and trust levels. Data must be evaluated before it is used to decide a higher-privilege action.

### 3.1. Data Sources That Should Not Automatically Be Treated as Trusted Code

- HTTP input, forms, query strings, upload paths, and user-chosen filenames.
- Branch names, commit messages, tags, and issue titles from CI/VCS.
- Configuration files pulled from repositories or directories writable by other parties.
- Environment variables configured by a launcher, CI, or user.
- Output from external commands, logs, SSH, clipboard, APIs, or another service.
- JSON/YAML/CSV/INI content read from a source with a different trust level.
- Directory/file names on a shared filesystem, including names an attacker could create.

### 3.2. Internal Data Can Also Be Untrusted

A variable already in application memory is **not automatically trusted** if it originated from an external source. "Not entered directly by the user" is not enough; evaluate **origin/provenance**.

### 3.3. Who Holds What Privileges?

A web application running under a service account can read/write more resources than the user sending a request. If input is turned into commands executed by that account, the sender of the input can cause the program to exercise **the service's privileges** for an unauthorized operation.

### 3.4. Reducing Privileges Reduces Impact, It Does Not Fix Syntax Flaws

Running a child under a low-privilege user, a restricted container, or a path allowlist helps limit consequences. However, they do not turn command injection into a valid design; **proper API design and validation** are still required.

## 4. How Does Shell Injection Happen?

A common anti-pattern is concatenating an external value into a **command source string**:

~~~python
# Code illustrating flawed design; DO NOT execute this command.
user_label = "alpha; echo SECOND"
command = "mytool --label " + user_label
# subprocess.run(command, shell=True)  # Do not run.
~~~

If the command string is parsed by a shell, `;` can act as a **command separator**; `user_label` is no longer just a value. Here `echo SECOND` is merely a harmless example to show how the parser changes meaning, not a payload to execute.

### 4.1. Fix Using an API That Takes an Argument List

~~~python
import subprocess

label = "alpha; echo SECOND"

# Run only if the mytool executable has been verified and permitted:
# subprocess.run(["mytool", "--label", label], shell=False, check=True)
~~~

`label` reaches the program as a single argument when invoking the executable directly. The `;` does not turn into shell syntax.

### 4.2. Do Not Fix by Manually "Adding Quotes"

~~~python
# Not a general-purpose safe quoting mechanism:
# command = 'mytool --label "' + label + '"'
~~~

The value may contain quotes, newlines, expansions, or characters with different semantics. On Windows, command-line string/CRT/CMD rules also differ from POSIX. It is better **not to build a command string** if you only need to invoke a native executable.

### 4.3. When Is a Shell Actually Needed?

A shell may be needed for pipelines, redirection, compound commands, shell builtins, or scripts written in a shell language. In that case, **the source command should be static, reviewed code**, while external data is passed via arguments, stdin, or files and handled by a trusted parser/logic.

### 4.4. Injection Does Not Only Come from User Forms

A CI step interpolating a branch name into `bash -c`, a job reading a filename from the filesystem, or a script trusting data returned by an API can also be affected. Look for **paths from an untrusted source to a code execution sink**.

### 4.5. The Danger Point Is an Additional Parse Pass

A string from the first parsing pass may be passed to `eval` or `sh -c` so the shell parses it **again**. Characters that were previously just data can become code in the new parse pass.

## 5. Bash Quoting: Keeping a Value as a Single Argument

In Bash, special characters can be analyzed at two points: when the shell reads **source code**, and when **expansion** produces data. Quoting helps control word splitting and pathname expansion.

### 5.1. Single Quotes

~~~bash
# Single quotes preserve nearly every character literally.
printf '%s\n' 'hello; $(date) *.txt'
~~~

Bash prints the exact text `hello; $(date) *.txt`. Inside single quotes, `$`, `*`, and `;` are not processed by the shell as control syntax.

### 5.2. Double Quotes

~~~bash
name='Alice Smith'
printf '%s\n' "Hello, $name"
~~~

Double quotes **still allow** parameter expansion and certain other expansions if written in the source itself, while keeping the expansion result as a single word (except for documented special cases). This differs from single quotes, which do not expand `$name`.

### 5.3. Unquoted Expansion Can Change the Argument Count

~~~bash
filename='Q1 Report.csv'

# Wrong if a single argument is intended:
# mytool --input $filename

# Correct for preserving word boundaries:
# mytool --input "$filename"
~~~

The unquoted case can undergo word splitting into `Q1` and `Report.csv`, followed by pathname expansion. This causes data errors or option confusion, even without creating a new command.

### 5.4. A Semicolon Produced from a Variable Does Not Automatically Become a Command Separator

~~~bash
value='a;b'
printf '%s\n' $value
~~~

Point to remember: Bash **does not automatically re-parse** `;` text produced from parameter expansion as a command separator during normal execution. It can participate in word splitting/globbing, but it does not automatically create a second command. That danger arises if `eval`, `bash -c`, or an equivalent mechanism is used to **re-parse** the text.

### 5.5. Even a Quoted String Depends on the Target Application's Contract

~~~bash
name='--delete'

# This is a single argument, but the tool's CLI parser may treat it as an option.
# mytool --name "$name"
~~~

If the tool expects a value after `--name`, the parser may handle it properly; if the input is a positional argument starting with `-`, it may be interpreted as a flag. Quoting only preserves **shell word boundaries**, not the tool's semantics.

## 6. Bash Arrays and Positional Parameters

For multiple optional arguments, use an array instead of concatenating a command string.

### 6.1. Boundary-Safe Arrays

~~~bash
#!/usr/bin/env bash

tool='/usr/local/bin/mytool' # Illustrative path.
file='reports/Quarter 1.csv'
label='a&b;c|d'
args=(--input "$file" --label "$label" --format json)

# Run only if the binary has been verified:
# "$tool" "${args[@]}"
~~~

`"${args[@]}"` produces **one argument per element**, including empty string elements. There is no need to manually quote an entire command string.

### 6.2. Do Not Use a String to Pretend to Be an Array

~~~bash
args='--input "Quarter 1.csv" --format json'

# Anti-pattern: stored quotes are data, not original quoting.
# mytool $args
~~~

Bash does not re-interpret quotes inside a variable's text as original quoting syntax. Unquoted expansion triggers word splitting and globbing again. Use a real array.

### 6.3. Positional Parameters and "$@"

~~~bash
#!/usr/bin/env bash

tool='/usr/local/bin/mytool'
# "$tool" "$@"
~~~

`"$@"` preserves each argument passed into the script; unlike `"$*"`, which joins them into one argument using the appropriate separator. For a CLI wrapper, preserving `"$@"` is usually the right choice.

### 6.4. Adding Flags Conditionally

~~~bash
args=(--format json)

if [[ "${VERBOSE-0}" == 1 ]]; then
    args+=(--verbose)
fi

filename='a b.csv'
args+=(--input "$filename")

# Do not print args if it may contain secrets; demo uses dummy data only.
# mytool "${args[@]}"
~~~

Place each flag in one element and its value in another according to the tool's contract. Do not store `'--input "a b.csv"'` as a single array entry unless the tool genuinely accepts that as **one** argument.

### 6.5. Do Not Choose the Executable from Arbitrary Input Values

Even when using an array, if `tool` comes from an untrusted request or filename and the application has high privileges, an external party can select a different program. **Allowlist executables or map operation → trusted path**, and only then attach validated arguments.

## 7. Bash Expansion: Splitting, Globbing, and Command Substitution

Distinguishing **syntax written in shell source** from **data generated by expansion** is key.

### 7.1. Word Splitting Alters Data Boundaries

~~~bash
value='alpha beta'

# Two words after splitting under common IFS:
# mytool $value

# One argument:
# mytool "$value"
~~~

This can cause file-not-found errors or cause the tool to receive the wrong number of arguments, even without command injection.

### 7.2. Pathname Expansion (Globbing) Also Transforms Data

~~~bash
pattern='*.log'

# Unquoted: may expand into filenames in cwd.
# mytool $pattern

# Quoted: sends literal "*.log".
# mytool "$pattern"
~~~

Use globbing only when it is an **intended feature**, rather than accidentally triggering it from external input. If you want to find files by pattern, establish a contract restricting the directory and file types, and consider filesystem APIs or properly used `find`.

### 7.3. Command Substitution in Source Code

~~~bash
# This statement runs the "date" command because $(...) syntax is in source:
today="$(date +%Y-%m-%d)"
printf '%s\n' "$today"
~~~

If the data `literal='$(date)'` is passed via `"$literal"`, Bash **does not run** `date` merely because the string contains that notation. A re-parse step such as `eval` or `bash -c` is required to turn text into code.

### 7.4. Arithmetic Expansion Has Its Own Parser

The `$(( ... ))` syntax is a **shell expression context**. Do not feed untrusted input into arithmetic code without validating type/range; variable names themselves can also carry special meaning inside expressions. When numeric processing is needed, use a defined numeric parser rather than assuming "it is just text so there is no risk".

### 7.5. Is a Newline Data or Syntax?

~~~bash
label=$'line1\nline2'
printf '%s\n' "$label"
~~~

The newline is created as **content inside a string** and is quoted, so it is not a new shell command. However, if this text is embedded back into Bash source by building a script string, the newline can become a **command separator** in the subsequent parse pass.

## 8. Bash eval, bash -c, and source: Points Where Data Becomes Code

### 8.1. eval Re-parses Text as Shell Source

~~~bash
# Illustrating an anti-pattern only, DO NOT run:
user_text='echo hello'
# eval "$user_text"
~~~

`eval` instructs Bash to parse and execute text as code. If the text comes from untrusted input, the logic has crossed the data/code boundary. Do not try to patch it with a `;` blacklist or a couple of quote replacements.

### 8.2. bash -c Accepts a Source String

~~~bash
# Anti-pattern if statement comes from user:
# bash -c "$statement"
~~~

If the goal is simply to run an executable with args, invoke the command directly or use a process API with an argument list; do not use `bash -c` just "to make calling easier".

### 8.3. Passing Data into bash -c via Positional Parameters

When a **static shell script is truly needed**, data can be passed into separate arguments:

~~~bash
# Example only prints a string, without using the value to write code:
value='a;b $(date)'
bash -c 'printf "%s\n" "$1"' _ "$value"
~~~

- The code `printf "%s\n" "$1"` is literal source controlled by the author.
- `_` is the value of `$0` in the invoked Bash shell.
- `"$value"` is positional argument `$1`, never substituted into source text to be re-parsed.
- `;` and `$(date)` in the input remain **data** because `$1` is quoted when used.

Do not use this pattern if a shell is not needed; this is only a way to preserve boundaries when intentionally invoking a shell.

### 8.4. source or Dot Executes a File as Code

~~~bash
# Use only with trusted configuration scripts:
# source ./approved-setup.sh
# . ./approved-setup.sh
~~~

`source` **executes** file contents in the current shell, rather than safely parsing an arbitrary key=value file. Do not `source .env` from an untrusted location assuming it only contains data; the file can contain shell commands and expansions.

### 8.5. .env Files Must Be Parsed According to an Appropriate Grammar

If a tool uses dotenv, choose the application's dotenv parser or a supported library with clear quoting/escaping/newline rules; do not equate every file named `.env` with a Bash script. Also protect permissions and do not commit secrets.

## 9. Filenames Are Data: Paths, Hyphens, and Newlines

Filenames coming from users or directory scans can contain whitespace, Unicode characters, newlines, glob symbols, and leading `-`, depending on the OS/filesystem.

### 9.1. Quote Filenames in the Shell

~~~bash
file='Quarter 1.csv'
# cat -- "$file"   # Use when cat supports -- and reading the file is permitted.
~~~

`"$file"` keeps the name as a single word; `--` (if supported by the command) ends options parsing so a positional filename is not treated as a flag.

### 9.2. Option Injection Is a Different Risk from Shell Injection

Suppose the filename is `-n`. Even though Bash passes it as a single argument, the tool may interpret `-n` as an option if the path is placed in a positional slot. Mitigations:

- Use `--` if the **target tool supports it**.
- Use an explicit path prefix such as `./-n` when appropriate.
- Use an API accepting a separate file descriptor/path or a value-taking flag according to the contract.
- Validate the allowed operation and real permissions on the file.

### 9.3. Do Not Parse Filenames from Line-Split Output When Safety Matters

~~~bash
# Avoid processing a file list from "ls" and splitting on whitespace:
# for f in $(ls); do ...; done
~~~

Filenames with newlines/spaces break such loops. On GNU/Linux and Bash, you can use `find -print0` with `read -r -d ''` to pass boundaries using NUL when needed:

~~~bash
# Example prints names only, does not modify files:
find . -maxdepth 1 -type f -print0 |
while IFS= read -r -d '' file; do
    printf 'File: %q\n' "$file"
done
~~~

`%q` is a Bash `printf` format specifier to display a shell-escaped representation for observation; **never feed that display string back into `eval` as code**. `-print0` and `read -d` are not present on all POSIX shells/tools; check your environment.

### 9.4. Path Traversal and Symlinks Are Not in the Same Class as Shell Injection

Even with a proper argument list, a path like `../private/data` or a symbolic link can point to a resource outside the allowed scope. You must check the root directory, canonicalization, access control, and handle races at the **actual operation**; do not treat quoting as filesystem protection.

### 9.5. Effective Process Permissions Still Govern Operations

Another process user may not be able to read a file even if the path is valid. Do not "fix" it habitually with `chmod 777` or `sudo`; verify identity, group, ACLs, mount policy, and least privilege.

## 10. PowerShell: Expressions, Strings, and Command Invocation

PowerShell has different syntax from Bash. A string stored in a variable **does not automatically become a script** just because it contains code-like characters. How source is written and which cmdlet is called determine whether code executes.

### 10.1. Single-Quoted and Double-Quoted Strings

~~~powershell
$name = 'Alice Smith'
$literal = '$name; Get-Date'
$expanded = "Hello, $name"

Write-Output $literal
Write-Output $expanded
~~~

In PowerShell, single-quoted strings keep characters literal (following single-quote escaping rules), while double-quoted strings support variable and subexpression expansion when **the syntax appears in source code**.

### 10.2. Subexpressions in Source vs. Subexpressions in Data

~~~powershell
$sourceExpression = "Today: $(Get-Date -Format yyyy-MM-dd)"
$dataExpression = 'Today: $(Get-Date -Format yyyy-MM-dd)'

Write-Output $sourceExpression
Write-Output $dataExpression
~~~

The `$(...)` expression in double-quoted source executes `Get-Date`. The single-quoted string contains only text. If you pass the literal string through data-processing APIs, PowerShell does not execute that text on its own.

### 10.3. Parsing Modes and Quoting Differ from Bash

PowerShell distinguishes expression mode from argument mode and has its own rules for quotes, spaces, and expandable strings. CMD is different yet again. Do not reuse an arbitrary `escapeForShell` helper without specifying the interpreter/version.

### 10.4. Call Operator `&` Is Not Like Invoke-Expression

~~~powershell
$exe = 'pwsh'
# Execute only when the executable has been verified:
# & $exe --version
~~~

The call operator `&` invokes the executable/command identified by the expression. It **does not parse an entire string containing multiple commands** like an arbitrary script. If external input is allowed to choose `$exe`, there is still a risk of **arbitrary program selection**; executables must be allowlisted.

### 10.5. Executable Paths with Spaces

~~~powershell
$exe = 'C:\Program Files\TrustedTool\tool.exe'
$arguments = @('--input', 'Quarter 1.csv', '--format', 'json')

# Invoke only if the tool has been verified:
# & $exe @arguments
~~~

`& $exe` separates the executable path from its arguments without building a command string. However, native argument passing behavior varies by PowerShell version, especially for empty strings and embedded quotes on Windows.

## 11. PowerShell: Invoke-Expression, ScriptBlock, and External Data

### 11.1. Invoke-Expression Executes a String as Code

~~~powershell
$userInput = 'Write-Output "hello"'

# Anti-pattern: do not execute external data!
# Invoke-Expression $userInput
# iex $userInput
~~~

`Invoke-Expression` parses a string as PowerShell code. This is a clear injection sink if the text comes from an untrusted source.

### 11.2. Concatenating Quotes Manually Is Not a Safe Fix

~~~powershell
# Anti-pattern:
# Invoke-Expression ('mytool --name "' + $name + '"')
~~~

If `$name` contains quotes or special syntax, a downstream parser may misinterpret it. Choose the call operator + argument array for native tools, or parameter binding for cmdlets.

### 11.3. Fixed ScriptBlock and Data Parameters

~~~powershell
# ScriptBlock written ahead of time by the developer:
$trustedAction = { param($label) Write-Output $label }

# Input is data:
& $trustedAction 'a; Get-Date'
~~~

`a; Get-Date` is only printed as a string. Do not create a script block with `[scriptblock]::Create($userInput)` from untrusted data: that is parsing data into code.

### 11.4. Hashtable Splatting Still Carries Parameter Injection Risk

~~~powershell
$opts = @{
    LiteralPath = '.\reports\Q1.csv'
    ErrorAction = 'Stop'
}

# Example calling a file-reading cmdlet, when the file is permitted:
# Get-Item @opts
~~~

If external parties can supply arbitrary key names splatted into a cmdlet with dangerous options, they can alter the **semantics of the operation** without command injection. Validate **parameter names** and **values** using an allowlist/schema.

### 11.5. Write-Output Does Not Run a String as Code

~~~powershell
$inputValue = 'Get-Date; Write-Output EXTRA'
Write-Output $inputValue
~~~

The data is printed as text. `Get-Date` only runs if code executes from another source or if the string is passed into `Invoke-Expression` or a similar source-parsing mechanism.

## 12. PowerShell: Literal Paths and Native Argument Boundaries

### 12.1. `-Path` May Process Wildcards

~~~powershell
$path = '.\reports\[draft].txt'

# Cmdlets with -Path can often interpret wildcards:
# Get-Item -Path $path
~~~

When a filename contains `[`, `]`, `*`, or `?`, wildcard matching can alter resource selection. If the cmdlet supports it, use `-LiteralPath` for a specific path:

~~~powershell
# Only when the file exists and reading is permitted:
# Get-Item -LiteralPath $path
~~~

`-LiteralPath` avoids wildcard interpretation on that parameter; it **does not** prevent symlink traversal, fix filesystem permissions, or perform business validation.

### 12.2. Native Executables Differ from PowerShell Cmdlets

When calling a native executable, PowerShell still has to pass arguments through OS APIs. On Windows, there is the `CreateProcess` command-line string and the target program's parser. Do not equate a PowerShell array with POSIX `argv` at the kernel level.

### 12.3. Native Argument Passing Modes Vary by Version

Modern PowerShell (especially 7.3+) has `$PSNativeCommandArgumentPassing` per platform/runtime with modes such as `Standard`, `Windows`, and `Legacy`. Windows PowerShell 5.1 handles certain empty arguments and embedded quotes differently. Always test on the **exact deployment version**.

### 12.4. Start-Process -ArgumentList Does Not Guarantee Absolute argv Preservation

~~~powershell
# Interface illustration only:
# Start-Process -FilePath $exe -ArgumentList @('--input', 'Quarter 1.csv')
~~~

Depending on runtime/version, `Start-Process -ArgumentList` may join elements into a single command-line string. Therefore, do not assume array syntax automatically preserves every empty argument or quote.

### 12.5. ProcessStartInfo.ArgumentList on Modern .NET

~~~powershell
# Build ProcessStartInfo only, do not execute.
$psi = [System.Diagnostics.ProcessStartInfo]::new()
$psi.FileName = 'C:\Tools\trusted-tool.exe'
$psi.UseShellExecute = $false
$psi.ArgumentList.Add('--input')
$psi.ArgumentList.Add('Quarter 1.csv')
$psi.ArgumentList.Add('')
~~~

`ArgumentList` specifies each argument element; the runtime encodes them for the OS. Do not simultaneously use the `Arguments` string and `ArgumentList` if the API treats them as mutually exclusive. Windows PowerShell 5.1 on .NET Framework does not necessarily have this API.

### 12.6. Stop-Parsing Token `--%` Is Not a Cross-Platform Shield

PowerShell on Windows has the `--%` token for some native arguments; its expansion behavior and scope are very specific. It does not replace validation/allowlists, is not a general anti-injection measure, and is not portable across all OSes/hosts.

### 12.7. Shell Output Differs from Exit Status

`$LASTEXITCODE` holds the exit code of the last native command that updated it; `$?` is a boolean, not a number. Capture the code immediately after the command, check stdout/stderr separately, and do not infer success just because "OK" was printed.

## 13. CMD/Batch: Expansion and Command Parsing Follow Different Rules

CMD uses syntax such as `%VAR%`, redirection `>`, pipeline `|`, separator `&`, escape `^`, and delayed expansion `!VAR!`. These rules cannot be ported directly from Bash or PowerShell.

### 13.1. CMD Syntax and Command Source

~~~bat
@echo off
rem Static example, prints text only:
echo FIRST
echo SECOND
~~~

This is batch code. If an application builds a `cmd.exe /c ...` string from external input, the new text can be parsed by CMD as syntax. Do not use this pattern just to run an executable with arguments.

### 13.2. Percent Expansion Usually Happens Before the Command Runs

~~~bat
@echo off
setlocal DisableDelayedExpansion
set "NAME=Alice Smith"
echo %NAME%
endlocal
~~~

CMD expands `%NAME%` according to its rules. Inside a `(...)` block, percent expansion can happen **when the entire block is parsed**, before `set` statements inside the block take effect as beginners might expect.

### 13.3. Delayed Expansion Carries Different Risks

If `EnableDelayedExpansion` is enabled, `!VAR!` syntax can be evaluated at a different phase. Data containing `!` can be altered or lost when carelessly writing scripts that process filenames and variables. Do not enable delayed expansion simply because "it makes quoting easier".

### 13.4. CALL Can Introduce an Extra Parsing Layer

In batch, `CALL` is commonly used to transfer control to another batch script and return, and in certain situations it can trigger additional expansion/re-parsing steps. Do not build general escaping logic by inserting `CALL` and trusting all data to remain intact.

### 13.5. Windows Batch Is Not Like a Native .exe

`.bat`/`.cmd` files are processed by CMD; a process launcher API may route batch files through CMD depending on OS/runtime behavior. `shell=False` with a native binary does not provide the exact same guarantee for batch files. With untrusted input, prefer a real executable or a controlled API; if running batch is unavoidable, account for the CMD parser and test specifically.

### 13.6. Be Careful with Quotes, Percent Signs, and Paths

In CMD, quotes mainly affect grouping and do not "disable all" expansion/re-parsing mechanisms. Do not apply Windows C runtime escaping rules and assume a string passing through `cmd /c` is protected; those are **two different parsers**.

### 13.7. Preserving Status When Calling Native Commands

~~~bat
@echo off
setlocal DisableDelayedExpansion

rem Do not run without a trusted executable:
rem trusted-tool.exe --version
rem set "rc=%ERRORLEVEL%"

rem After actual execution, caller must propagate code per contract:
rem endlocal & exit /b %rc%
~~~

In real batch scripts, capture the status right after the process being checked; `if errorlevel N` tests **>= N**. A user-created environment variable named `ERRORLEVEL` can shadow dynamic expansion. Exit codes serve control flow; they do not confirm input was parsed properly without further checks.

## 14. Multiple Shells and Multiple Machines: Data Can Be Re-parsed

Automation does not run just one shell. A string may pass through a local shell, SSH, a remote shell, a container runtime, and then an application's CLI parser.

~~~text
User input
  -> CI/YAML expression or application templating
  -> local Bash / PowerShell / CMD parser
  -> SSH client / Docker / Kubernetes CLI
  -> remote shell, if invoked
  -> native executable argument parser
  -> business operation
~~~

Each parser adds another chance for data to be **turned into syntax** if the design loses boundaries.

### 14.1. SSH Remote Commands May Pass Through a Remote Shell

~~~bash
# Do not run production commands from lab exercises:
# ssh approved-host 'pwd'
~~~

In many common SSH configurations, remote command text is processed by the remote user's shell. A command that looks safe inside local Bash single quotes is not automatically safe if input is concatenated into a **source string** for the remote shell.

### 14.2. Multi-Argument SSH Calls Do Not Default to End-to-End execve Preservation

The SSH client may concatenate remote command arguments into a string sent to the server; the remote execution path then adds shell parsing. Do not assume `ssh remote mytool "$untrusted"` always preserves boundaries like direct `subprocess.run([exe, arg])`. For complex data, choose a controlled transport protocol: stdin/JSON/files or a remote API with structured arguments.

### 14.3. Docker exec Can Invoke an Executable Directly

~~~bash
# Syntax pattern, no need to run in the lab:
# docker exec APPROVED_CONTAINER /usr/bin/mytool --name "$value"
~~~

At the container runtime layer, Docker exec normally creates a new process with an executable and arguments; however, **the local shell still parses the command line before the Docker CLI receives the arguments**. Using `sh -c` inside introduces another shell parser inside the container.

### 14.4. Kubectl exec and the Separator

~~~bash
# Syntax pattern:
# kubectl exec POD -n NAMESPACE -c CONTAINER -- /app/mytool --name "$value"
~~~

`--` separates kubectl's options from the command to execute in the container; it **does not replace** `--` for `/app/mytool`'s own CLI parser if that tool supports it. Do not confuse the two option layers.

### 14.5. CI Config Interpolation Before the Shell Runs

In CI, an expression engine may substitute variables into a script block **before the shell parser reads the source**. If a branch name or PR title from an external source is injected directly as code inside the block, the risk differs from passing data via environment variables or a schema-parsed file. Choose CI-provided input channels with clear boundaries and do not log secrets.

### 14.6. The Number of Parser Layers Should Be Documented During Code Review

For example, note:

~~~text
Input source: API field user_label
Sink: Python subprocess shell=False
Executable: approved-tool (absolute path)
Argument: --label, user_label
Further parser: tool CLI parser
No shell between application and native executable
~~~

Or if a remote shell is unavoidable, state the **layer** and rationale explicitly, rather than merely saying "the string was escaped".

## 15. Python: Calling Programs with Argument Lists, Not String Concatenation

Python's `subprocess` provides APIs to pass the executable and args separately.

### 15.1. Recommended Way for Native Executables

~~~python
import subprocess

file_name = "Quarter 1.csv"

# Run only if the tool is verified and permitted:
# subprocess.run(
#     ["/usr/local/bin/trusted-tool", "--input", file_name],
#     shell=False,
#     check=True,
# )
~~~

In the list, `file_name` is **one argument**; there is no need to add literal quotes manually, even when it contains spaces.

### 15.2. Risky Pattern When Concatenating Command Strings

~~~python
file_name = "Quarter 1.csv"
command = "trusted-tool --input " + file_name

# Anti-pattern with external data:
# subprocess.run(command, shell=True)
~~~

A command string loses the boundary between options and values; running through a shell lets the parser process the source string. Do not use it thinking "the shell will quote it automatically".

### 15.3. shell=False Does Not Replace Tool-Specific Validation

~~~python
filename = "--output=/protected/path"

# Still one argument; the tool may treat it as an option if position allows:
# subprocess.run(["trusted-tool", filename], shell=False)
~~~

The tool receives the argument with intact boundaries but may interpret it as an option or a permitted/disallowed path. Ensure operations, positional args, and path allowlists match the contract.

### 15.4. Executable Path and env/cwd Must Have Clear Provenance

~~~python
import os
import subprocess
from pathlib import Path

trusted = Path("/opt/company/tools/report-cli")
working_dir = Path("/srv/workspace")
env = os.environ.copy()
env["REPORT_MODE"] = "summary"

# Run only on a system with verified paths and permissions:
# subprocess.run(
#     [str(trusted), "--format", "json"],
#     cwd=str(working_dir),
#     env=env,
#     shell=False,
#     check=True,
# )
~~~

`env` is the child environment and `cwd` is the child working directory; they are not shell source fragments. Copying the entire environment can expose secrets to the child, so real applications should define an allowlist of variables plus required OS variables.

### 15.5. Windows Batch Has a Parser Exception

On Windows, `.bat` and `.cmd` files may be executed via CMD depending on API/OS behavior even when the application does not specify `shell=True`. Do not treat an argument list for a batch file as a guarantee against a CMD parser. Prefer calling a real executable/structured API; if batch is required, consult specific guidance on CMD arguments and input trust.

### 15.6. Executable Not Found Differs from Child Returning an Error Code

`FileNotFoundError` or `PermissionError` can occur **before a child process exists**. `CalledProcessError` when `check=True` typically means the child ran and returned nonzero. Do not collapse both cases and return 0.

### 15.7. Timeout, stdout/stderr, and Process Tree Are Separate Boundaries

`subprocess.run` has `timeout`, `capture_output`, and `check`; timeout normally handles the direct child and does not guarantee every grandchild is stopped. Stdout can be data while stderr is diagnostic. Do not rely on the word "Success" if the exit code or schema does not match.

## 16. Node.js, Java, Go: Structured APIs by Ecosystem

### 16.1. Node.js: spawn/execFile vs. exec

~~~javascript
const { spawn } = require('node:child_process');

const label = 'a; echo SECOND';

// Run only when the native executable is verified:
// const child = spawn('/opt/company/bin/tool', ['--label', label], {
//   shell: false,
// });
~~~

`spawn(file, args, {shell:false})` and `execFile(file, args)` pass arguments without using a shell by default for native executables. Conversely, `exec(commandString)` runs through a shell. Never concatenate external input into `exec`.

### 16.2. Java ProcessBuilder

~~~java
// Initialization snippet only; do not call start() in the lab.
ProcessBuilder builder = new ProcessBuilder(
    "/opt/company/bin/tool",
    "--label",
    "a; echo SECOND"
);
~~~

Each string is a command list entry; do not build a single string and `split(" ")` because that breaks on quotes and whitespace. `ProcessBuilder` still requires controlling the executable, environment, cwd, permissions, and draining stderr/stdout to avoid deadlock.

### 16.3. Go exec.Command

~~~go
// Illustrative snippet inside a function importing os/exec.
cmd := exec.Command("/opt/company/bin/tool", "--label", "a; echo SECOND")
// Call cmd.Run() only when the executable is approved.
~~~

`os/exec.Command` does not automatically use a shell to expand `;` or `*`. `exec.CommandContext` can manage deadlines/child cancellation, but it is not a sandbox and does not guarantee all descendants stop.

### 16.4. Argument-Style Data Has Limits

On POSIX, argument strings cannot contain NUL bytes, and total argument/environment size limits depend on the system. On Windows, `CreateProcess` takes a command-line string with a length limit; each runtime handles encoding/parsing differently. For binary, long, or complex data, use stdin/files/IPC with a clear format instead of cramming everything into `argv`.

## 17. Structured Data: JSON, YAML, and Dotenv Are Not Scripts

A structured file must be read by a **data parser**. However, a safe parser only solves the syntactic layer; you must validate the schema and the actions using the parsed values.

### 17.1. JSON Strings Are Only Data

~~~json
{"user_label":"a; echo SECOND","format":"json","limit":10}
~~~

To a JSON parser, `;` is a character inside a string; it does not create a Bash command. Risk arises if the application **takes the `user_label` field and concatenates it into shell source**.

~~~python
import json

obj = json.loads('{"user_label":"a; echo SECOND","limit":10}')
print(obj["user_label"])
~~~

`json.loads` parses JSON; it does not execute Python source text. Never use `eval(user_json)` or `exec(user_json)`.

### 17.2. YAML Requires a Controlled Parser

Some YAML libraries support tags/constructors that instantiate objects with side effects. In Python PyYAML, prefer `yaml.safe_load` for ordinary data instead of an unrestricted loader on external input; schema validation, size limits, and dependency policy are still required.

### 17.3. Dotenv Is Not Automatically Bash Source

~~~text
APP_MODE=summary
REPORT_TITLE=Quarter One
~~~

Dotenv parsers have their own grammar and escaping. `source ./untrusted.env` **executes the file as shell code**, rather than simply "reading key=value". Choose a parser matching the format, control owner/permissions, and do not commit secrets to the repository.

### 17.4. Config Data Can Still Select Executables or Plugins

~~~json
{"plugin_path":"/tmp/untrusted/plugin"}
~~~

JSON does not run code by itself, but an application using that field to load a plugin can execute code under application logic. You need allowlists, provenance, and authorization—not merely checking that the string is valid JSON.

### 17.5. Parser and Sink Table

| Input | How to handle when data is needed | Risky sink to avoid |
| --- | --- | --- |
| JSON | JSON parser + schema | `eval` on content |
| YAML | Safe loader + schema | Arbitrary object/tag loader |
| Dotenv | Approved dotenv parser | `source` on untrusted file |
| Arguments | Process argument list | Shell command string |
| CSV | CSV parser | Manual splitting ignoring quoting |
| SQL value | Parameterized query | Concatenating SQL source |
| Path | Filesystem API + permissions | Concatenating into shell source |

## 18. Option Injection Differs from Command Injection

- **Command injection:** input becomes syntax/source code of an interpreter.
- **Option injection:** a single string argument is interpreted by the target tool's CLI parser as a flag/option instead of data.

### 18.1. Filenames Starting with a Hyphen

~~~text
requested file: -report.txt
argument list: ["mytool", "-report.txt"]
~~~

The argument list preserves one exact string, yet the CLI parser may treat it as an option. This is a **parser/operation** bug in the target tool, not the shell splitting one command into two.

### 18.2. `--` Only Works When the Tool Supports It

~~~text
["mytool", "--mode", "summary", "--", "-report.txt"]
~~~

Many CLIs understand `--` as ending options, though some tools do not support it. `./-report.txt` can be used for relative filenames in appropriate cases. Always verify the actual contract.

### 18.3. Combined vs. Separate Flag/Value Depends on the Parser

~~~text
["mytool", "--name", "-abc"]
["mytool", "--name=-abc"]
~~~

Do not assume these are equivalent by default. Verify whether the tool allows values starting with `-` and whether the parser has specific rules for equals signs.

### 18.4. Do Not Let External Input Choose Option Names

~~~python
# Anti-pattern:
# arguments = ["mytool", "--" + untrusted_key, untrusted_value]
~~~

If external input can choose flag names, it can request changing the output directory, plugin, or sensitive actions. Map public options through a **fixed allowlist** and authorize operations.

### 18.5. Stdin Also Has Its Own Contract

Passing JSON via stdin can be a better data channel than a command string, but a tool that **intentionally reads stdin as script source** still involves an interpreter. Know whether the tool expects data or code before designing the call.

## 19. Path Traversal, Symlinks, and TOCTOU

Even a properly quoted pathname can point outside the permitted area.

### 19.1. Allowed Paths and Traversal

~~~text
Allowed root: /srv/uploads
User path:    ../../private/config
~~~

If an app simply joins and opens the path, data can cause it to read the wrong resource. Blocking the substring `..` or forbidding `/` with a simple regex can still fall short against symlinks, drive/UNC paths, or canonicalization differences.

### 19.2. Canonicalization and Races

`Path.resolve` or `realpath` resolves the path at check time; it does not guarantee a symlink or filesystem entry will not change **before open**. When protecting resources, use OS APIs that open files safely relative to a trusted directory handle, handle symlinks/races per OS semantics, and handle errors on the real operation.

### 19.3. String Prefix Is Not Equivalent to Path Containment

`/srv/uploads-other` shares the text prefix `/srv/uploads` yet is not inside that directory. Compare **path components**, and account for filesystem semantics, ownership, and potential path swaps between steps.

### 19.4. Windows and POSIX Have Different Rules

Windows has drive letters, UNC paths, reparse points, and case/normalization rules; Linux/Unix has its own mounts and symlinks. Never treat a path regex or shell quoting as a cross-platform file-access security solution.

### 19.5. Permissions and Least Privilege Are Still Necessary

An application should not have read/write access beyond its job scope. Reducing privileges limits the blast radius when validation fails, but it **does not replace** preventing path traversal and enforcing authorization.

## 20. Validation by Data Type and Business Semantics

Validation should be based on **intended use**: ID, label, path, timeout, operation type, or executable. A character blacklist both misses parser semantics and breaks valid data.

| Field | Type | Example value | Rule |
| --- | --- | --- | --- |
| `operation` | Enum | `report`, `preview` | Allowlist + authorization |
| `format` | Enum | `json`, `csv` | Exact allowlist |
| `limit` | Integer | 0–1000 | Parse type/range |
| `timeout_ms` | Integer | 100–60000 | Resource bound |
| `filename` | Path | `Q1 Report.csv` | Root, file type, access |
| `label` | Unicode string | `Nguyễn An` | Length, control chars as needed |
| `program_id` | Internal enum | `report` | Map to trusted executable |

### 20.1. Parse Numbers Instead of Inferring from Truthiness

~~~python
def parse_limit(raw: str) -> int:
    if not raw.isascii() or not raw.isdecimal():
        raise ValueError("limit must use ASCII decimal digits")
    value = int(raw)
    if value < 0 or value > 1000:
        raise ValueError("limit out of range")
    return value
~~~

The string `"0"` differs from integer `0`; in Python, `bool("false")` is `True`. Distinguish absent/empty/null/false/zero by schema rather than guessing with truthiness.

### 20.2. Mapping Operations to Executables

~~~python
APPROVED_TOOLS = {
    "report": "/opt/company/bin/report-cli",
    "preview": "/opt/company/bin/preview-cli",
}

def resolve_tool(name: str) -> str:
    try:
        return APPROVED_TOOLS[name]
    except KeyError as exc:
        raise ValueError("unsupported operation") from exc
~~~

The code only returns a path without executing it. The binary must reside in a trusted directory/installation, match the expected version, and not be modifiable by unauthorized parties; the user must also be **authorized for the operation**.

### 20.3. Do Not Forbid Whitespace Because of a Quoting Bug

A filename like `Quarter 1.csv` can be completely valid. If a shell script handles it incorrectly, fix the argument boundaries instead of forcing users to rename files to dodge a bug.

### 20.4. Control Characters and Unicode Require Per-Field Policies

A log label may need restrictions on newlines, ANSI escapes, and length to prevent log forging. File contents or JSON strings, by contrast, may legitimately contain newlines. There is no single "strip all special characters" filter suitable for every channel.

### 20.5. Type Validation Differs from Authorization

`mode=delete` may be a syntactically valid enum, yet the user might not be authorized to delete. `/srv/uploads/a.txt` may sit inside the root yet the process might not be permitted to read it. Check permissions against the real identity and operation.

### 20.6. Validate Before Acting, Handle Errors at the Operation

A path present during checking is not guaranteed to be openable afterward; the filesystem can change. Handle read/write/open errors, timeouts, and races rather than relying solely on preflight checks.

## 21. Secrets, Environment, and Logs

Sensitive data can leak even when there is no command injection.

### 21.1. Arguments Can Be Observed

`--token secret` may appear in process listings, telemetry, crash reports, or CI logs depending on OS and permissions. An argument list **does not keep secrets secret**; use an approved secret store, identity, FD, or stdin per contract.

### 21.2. Environment Can Be Inherited by Children

Passing the parent's entire environment to an untrusted executable can expose credentials to the child. Scope/allowlist variables, avoid printing the full environment, and retain required OS/runtime variables when using a custom environment.

### 21.3. stderr Is Not a Private Channel by Default

A tool might print URLs containing keys, stack traces, customer paths, or request bodies to stderr. CI/log aggregation systems typically collect both stdout and stderr. Redact at the source and manage retention/access.

### 21.4. Log Injection Differs from Command Injection

A label containing a newline can forge extra log lines when printed raw. Use structured logging (JSON serializer), escape control characters, cap sizes, and include correlation IDs; never run `eval` on log text.

### 21.5. A Display String for a Command Is Not an Executable File

You can log executable ID/version, option names, argument count, and status after redaction. A "quoted command" formatted for display should never be fed back as shell source to execute; use controlled arrays/structured records if reproducibility is needed.

### 21.6. Exposed Secrets Require Dedicated Incident Handling

Follow policy: report the incident, restrict access, revoke/rotate tokens/keys, and review audit logs and retention. Deleting a log line in a new report does not invalidate a credential that was already exposed.

## 22. stdout, stderr, and Exit Codes Are Also Data Boundaries

Automation that passes argv properly can still misreport success with serious consequences.

~~~text
Parent application
   +--> trusted executable + arguments
   +--> stdin data
   +<-- stdout (structured result)
   +<-- stderr (redacted diagnostics)
   +<-- exit status / termination reason
~~~

### 22.1. Exit Code Differs from "OK" Text

A tool might print "OK" while returning nonzero because one step failed; or emit warnings on stderr with exit code 0. Callers must follow the contract rather than guessing from text alone.

### 22.2. Launch Failure Differs from Child Failure

In Python, `FileNotFoundError`/`PermissionError` can occur before a child is created; `CalledProcessError` with `check=True` typically means the child ran and exited nonzero. Handle them separately.

### 22.3. Bash Pipelines Can Mask Producer Errors

~~~bash
bash -c 'exit 7' | cat >/dev/null
statuses=("${PIPESTATUS[@]}")
printf 'left=%s right=%s\n' "${statuses[0]}" "${statuses[1]}"
~~~

`PIPESTATUS` must be captured immediately after the pipeline. `set -o pipefail` alters pipeline status in Bash, though it is not a POSIX `sh` feature. A tool returning 1 for "no match" can be a valid business outcome; read the manual before interpreting it.

### 22.4. PowerShell/CMD Have Distinct Semantics

PowerShell `$LASTEXITCODE` holds the last native command's exit code that updated it, while `$?` is boolean. CMD `%ERRORLEVEL%` has dynamic expansion and `if errorlevel N` checks `>= N`. Wrappers must capture the status of the **exact process**, without letting logging or cleanup commands overwrite it.

### 22.5. Validate Output, Not Just the Exit Code

A process returning 0 with invalid JSON schema or an empty result file may fail business expectations. Parse structured stdout and verify counts, types, completeness, and artifacts before automatically proceeding.

### 22.6. Timeout Is Not Rollback

A child may have modified data before being killed, or grandchildren may still be running. For critical workflows, use staging/commit, idempotency/recovery, resource/time limits, and OS-appropriate process-tree management.

## 23. Safe Lab: Observing Child Arguments

This lab uses a Python program that **only prints JSON containing the arguments it received**, makes no network calls, and does not delete or write files outside saving scripts in the lab directory. The goal is to prove **data resembling shell code can still be transported as string literals**.

### 23.1. The Inspector Program

Save `inspect_argv.py`:

~~~python
#!/usr/bin/env python3
"""Print arguments as JSON without executing them."""

import json
import sys

record = {
    "count": len(sys.argv[1:]),
    "arguments": sys.argv[1:],
}
print(json.dumps(record, ensure_ascii=True, allow_nan=False))
~~~

`json.dumps` handles quotes, newlines, and Unicode per JSON grammar without executing arguments. `ensure_ascii=True` makes escaped Unicode easy to inspect across terminals with different encodings.

### 23.2. Python Caller Without a Shell

Save `try_safe_args.py` in the same directory:

~~~python
#!/usr/bin/env python3

import json
import subprocess
import sys
from pathlib import Path

inspector = Path(__file__).with_name("inspect_argv.py").resolve(strict=True)

examples = [
    "Quarter 1.csv",
    "a; echo SECOND",
    '$(date)',
    "a&b|c",
    "",
    "--looks-like-option",
    "dòng 1\ndòng 2",
    "tiếng Việt",
]

result = subprocess.run(
    [sys.executable, str(inspector), *examples],
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
    encoding="utf-8",
    check=True,
    timeout=5,
)

data = json.loads(result.stdout)
assert data["count"] == len(examples)
assert data["arguments"] == examples
print("Argument boundaries preserved")
~~~

Expected result: `count=8` and all values preserved under a compatible Python/runtime. `$(date)` and `a; echo SECOND` do not execute Bash because there is no shell source parser in this invocation.

### 23.3. Why Use JSON?

An argument containing newlines, whitespace, quotes, or an empty string is hard to inspect with a single `echo` line. A JSON array and count show **each element** clearly.

### 23.4. The Lab Does Not Prove Everything Is Safe

The inspector only verifies argument transport in a specific runtime/OS. It does not verify binary trust, authorization, another tool's CLI parser, path traversal, file permissions, or child process trees.

### 23.5. Empty Differs from Omitted

~~~text
["--label", ""] -> two arguments; label has an empty value
["--label"]     -> one argument; may be missing a value
[]              -> flag not passed
~~~

PowerShell/Windows native argument passing can vary by version when passing empty strings or embedded quotes; test on the deployed runtime version.

### 23.6. NUL Cannot Appear Inside a Typical Argument

On POSIX, NUL terminates argument strings; NUL cannot be passed as an embedded character. For binary or large data, use stdin, files, or a schema-defined IPC protocol.

## 24. Bash Lab: Arrays and Command Source Boundaries

### 24.1. Bash Arrays Preserve Each Argument

~~~bash
#!/usr/bin/env bash

args=(
    'Quarter 1.csv'
    'a; echo SECOND'
    '$(date)'
    'a&b|c'
    ''
)

python3 ./inspect_argv.py "${args[@]}"
rc=$?
printf 'Inspector exit=%s\n' "$rc" >&2
exit "$rc"
~~~

`"${args[@]}"` keeps each array element as one argument. `$(date)` inside single-quoted Bash source is just text.

### 24.2. Wrapper Using Positional Arguments

~~~bash
#!/usr/bin/env bash

python3 ./inspect_argv.py "$@"
rc=$?
exit "$rc"
~~~

`"$@"` forwards the script's arguments without needing `eval`. In production, verify the executable path and cwd rather than trusting an externally controlled `PATH`.

### 24.3. printf Must Have a Literal Format

~~~bash
label='a%b\c'

printf '%s\n' "$label"

# Anti-pattern: using data as format parser source.
# printf "$label"
~~~

`printf` has a formatting mini-language (with `%`/escapes). The format `'%s\n'` is controlled by the developer; `label` is purely a data value.

### 24.4. Use stdout for Data, stderr for Diagnostics

~~~bash
python3 ./inspect_argv.py 'hello world'
rc=$?
printf 'Exit=%s\n' "$rc" >&2
exit "$rc"
~~~

JSON output from the inspector goes to stdout, while exit diagnostics from the wrapper go to stderr. Consumers parsing stdout are not polluted by lines like "Starting...".

### 24.5. Do Not Use eval to "Restore" Quotes

~~~bash
raw='--name "Alice Smith"'

# Do not eval a command string from input:
# eval "python3 inspect_argv.py $raw"
~~~

Quotes contained inside a string do not behave as original shell-parse quoting. Construct arrays or individual positional arguments from the start.

### 24.6. Text with Command Substitution Does Not Run Automatically

~~~bash
value='$(date)'
printf '%s\n' "$value"
~~~

Prints literal `$(date)`, without executing `date`. The risk changes if the code uses `eval`, `bash -c`, or another re-parsing mechanism.

## 25. PowerShell Lab: Strings Are Data Until You Choose to Execute

### 25.1. Do Not Use Invoke-Expression to Print Input

~~~powershell
$label = 'Get-Date; Write-Output SECOND'
Write-Output $label
~~~

`Get-Date` is not called. If replaced with `Invoke-Expression $label`, the text will be parsed as PowerShell code. The lab does not need to run that dangerous step.

### 25.2. Calling the Inspector with an Argument Array

~~~powershell
# Requires Python installed and the inspector script in the lab directory.
$python = (Get-Command python -CommandType Application -ErrorAction Stop).Source
$values = @(
    'Quarter 1.csv',
    'a; echo SECOND',
    '$(Get-Date)',
    'a&b|c'
)

& $python .\inspect_argv.py @values
$rc = $LASTEXITCODE
"Inspector exit: $rc"
~~~

In modern PowerShell, argument arrays keep values separate according to native passing rules. In Windows PowerShell 5.1, watch for empty string and embedded quote edge cases; **test on the actual runtime**.

### 25.3. ProcessStartInfo.ArgumentList When Compatible .NET Is Available

~~~powershell
# Configure only, do not call Start().
$psi = [Diagnostics.ProcessStartInfo]::new()
$psi.FileName = 'C:\Tools\trusted-python.exe'
$psi.UseShellExecute = $false
$psi.ArgumentList.Add('.\inspect_argv.py')
$psi.ArgumentList.Add('a; echo SECOND')
$psi.ArgumentList.Add('')
~~~

`C:\Tools\trusted-python.exe` is illustrative and not guaranteed to exist. Choose a verified executable and never mix the `Arguments` string with `ArgumentList`.

### 25.4. LiteralPath Differs from Path When Wildcards Are Present

~~~powershell
$filename = '.\reports\[draft].txt'

# When the file exists and reading is permitted:
# Get-Item -LiteralPath $filename
~~~

`-LiteralPath` passes a literal path to a supporting cmdlet, avoiding `-Path` wildcard interpretation. It does not check the root or authorization on its own.

### 25.5. Watch Streams and Errors When Using PowerShell Cmdlets

`Write-Error` can emit a non-terminating error; for native executables use `$LASTEXITCODE` for numeric status. Do not treat red console lines as proof that a process returned nonzero.

## 26. Designing a Safe Command Invocation Interface

An application should accept a **schema-defined business request**, not arbitrary shell source code.

### 26.1. Business Interface

~~~json
{
  "operation": "report",
  "format": "json",
  "limit": 10,
  "label": "Quarter 1"
}
~~~

The caller validates fields, authorizes the operation, and maps to a fixed executable/args. The system should not ask users to send `"command":"..."` when they only want to generate a report.

### 26.2. Processing Map

~~~text
Request data
  -> Parse JSON (no eval)
  -> Validate schema/type/size
  -> Authorize operation
  -> Resolve approved executable
  -> Build arguments as list
  -> Launch with shell disabled for native executable
  -> Capture stdout/stderr/exit
  -> Validate result schema/business invariant
  -> Return outcome
~~~

### 26.3. Separate Three Kinds of Identity

- **Caller identity:** who requested the action, and what permissions do they have?
- **Service/process identity:** under which OS credentials do the app and child run?
- **Resource identity:** which specific file, endpoint, DB record, or output path is accessed?

A user authorized to invoke `report` does not automatically get to pick an arbitrary output path or execute any binary under the service's privileges.

### 26.4. Empty and Missing Data Must Have Distinct Meanings

A field `label=""` may be valid, a missing field may use a default, and `null` may be rejected. Without clear rules, wrappers can silently turn data values into options or drop arguments.

### 26.5. Tool Output Is Also Input from Another Source

Child stdout should never be concatenated directly into shell code for the next step. Parse JSON or line protocols properly, validate results, and never run `eval "$(tool)"` or `Invoke-Expression $toolOutput` on uncontrolled text.

### 26.6. Lack of Process-Creation Privileges Does Not Guarantee Resource Safety

A tool using only internal libraries can still suffer from path traversal, SQL injection, or excessive resource consumption. The data/code boundary applies at **every parser**, not just the shell.

### 26.7. Test Success and Failure Paths Against the Contract

The test suite should include normal input, whitespace, quotes, Unicode, empty strings, leading dashes, newlines, unknown operations, permission denied, missing tools, nonzero exits, timeouts, invalid output schemas, and redaction. This is a test matrix, not a claim that every case was executed in this lesson.

## 27. Ten Real-World Scenarios on the Data/Code Boundary

### 27.1. Scenario A — Building a Command from a CI Branch Name

A pipeline concatenates a branch name into Bash script source instead of passing it via a quoted environment variable or argument.

**Analysis:** Branch names can come from less-trusted sources. If injected into source before the shell parses it, special characters can alter syntax. **Design:** pass the branch name as data through a CI-supported channel, never template it into shell source, and validate naming/operation policies.

### 27.2. Scenario B — Bash Expanding a Variable Containing a Semicolon

~~~bash
value='alpha; echo SECOND'
printf '%s\n' "$value"
~~~

**Analysis:** There is no second command; the text is printed literally. Even normal unquoted parameter expansion **does not re-parse `;` into a control operator**, despite splitting/globbing. Command injection risk arises if `eval` or `bash -c` is used with a string derived from input.

### 27.3. Scenario C — Paths Containing Spaces

A script runs `mytool --input $file` with `file='Quarter One.csv'` and the tool reports a missing file.

**Analysis:** The shell splits the name into multiple words. **Design:** `mytool --input "$file"` or an argument list in a process API. Do not force users to rename valid files.

### 27.4. Scenario D — Filename Starting with a Hyphen

A user is allowed to upload `-draft.csv`; the tool receives it in a positional slot and reports "unknown option".

**Analysis:** The CLI parser treats the value as a flag; this is **option injection**, not necessarily command injection. **Design:** use `--` if the tool supports it, `./-draft.csv` when appropriate, or a dedicated path-accepting API.

### 27.5. Scenario E — PowerShell Using Invoke-Expression

A PowerShell script concatenates an environment name and filename and runs them with `Invoke-Expression` to "handle spaces easily".

**Analysis:** The script turned data into PowerShell source. **Design:** use `& $exe @args` or cmdlets with parameter binding/`-LiteralPath`; test across versions when empty arguments are involved.

### 27.6. Scenario F — Python App Calling Batch on Windows

An app calls `subprocess.run([batch_path, user_name], shell=False)` and assumes no shell parser is involved.

**Analysis:** `.bat`/`.cmd` files run via CMD under Windows/runtime rules, unlike native PE executables. **Design:** avoid batch for untrusted input when possible; if required, control the command wrapper, input, quoting, and test CMD behavior.

### 27.7. Scenario G — Sourcing an Uncontrolled .env File

A pipeline takes a `.env` file editable by many contributors and runs `source .env` with deployment privileges.

**Analysis:** `source` executes contents as shell source rather than just reading config. **Design:** use a dotenv/data parser + schema, protect file permissions, and never grant deployment privileges to untrusted source.

### 27.8. Scenario H — Path Traversal Despite Proper Quoting

An API receives `../../private/config` and opens the path directly via filesystem APIs without a shell.

**Analysis:** There is no command injection, yet the path can still escape the allowed root. **Design:** trusted root, proper canonicalization, symlink/race protection, OS permissions, and authorization.

### 27.9. Scenario I — JSON Output Turned into Shell Code

A program returns valid JSON, and a wrapper pulls a `script` field out of the JSON and passes it to `eval`.

**Analysis:** Data was safely parsed at the JSON layer, then re-injected into shell code at the next layer. **Design:** use structured operation enums/parameters instead of accepting arbitrary code when business logic only needs known actions.

### 27.10. Scenario J — Logs Containing a Command String with a Token

An application prints the entire command line for debugging, and the CI system retains logs long-term.

**Analysis:** No injection is needed to cause a data leak. **Design:** apply redaction, log only executable IDs/option names/statuses, use a secret store, and follow incident response if credentials were exposed.

## 28. Diagnostic Runbook and Symptom Matrix

### 28.1. Boundary-Based Investigation Procedure

1. Identify where data originates, who can influence it, and which user/service identity consumes it.
2. Identify the intended action: file read, search, report generation, or executable invocation.
3. Explicitly note the **first parser**: Bash, PowerShell, CMD, JSON, YAML, CLI parser, or filesystem API.
4. Locate every step that **converts data back into source**, such as `eval`, `bash -c`, `Invoke-Expression`, `cmd /c`, or arbitrary script loaders.
5. Determine whether the executable path comes from an allowlist or external input.
6. Determine whether data is passed as discrete `argv` elements or as a command string.
7. For Bash, check quoting, `"$@"`, arrays, splitting, globbing, and `source`.
8. For PowerShell, check `-LiteralPath`, `&`, `Invoke-Expression`, parameter names, and native argv version behavior.
9. For CMD, check percent/delayed expansion, batch targets, and `CALL`/`cmd /c` layers.
10. For SSH/CI/containers, count local/remote parsers and how data passes between them.
11. Distinguish command injection from option injection and path traversal.
12. Check input schemas, allowlists, lengths/ranges, and authorization.
13. Check output/status, timeouts, and real process privileges.
14. Never print tokens or sensitive data while reproducing; use dummy data and an inspector.
15. Fix at the **architectural boundary** (structured API), not by patching a single escaped character.
16. Retest success, empty strings, quotes, Unicode, leading dashes, unexpected options, and errors.
17. Record root cause along with executable/version/shell/runtime, not just "bad user input".
18. If side effects occurred, inspect resource state, rollback/recovery, and redacted logs.

### 28.2. Symptom Matrix

| Symptom | Likely boundary mistake | What to check |
| --- | --- | --- |
| Input with spaces splits | Bash word splitting | Quoting/arrays/argv inspector |
| `*` expands into multiple files | Pathname expansion | Quote variable or use intentional globbing |
| `;` text only prints literally | No re-parse occurred | Do not mislabel as shell injection |
| `;` text executes an extra command | Source string was parsed | `eval`/`sh -c`/command templates |
| PowerShell runs commands from text | PowerShell source parser | `Invoke-Expression`/ScriptBlock.Create |
| CMD receives wrong values | CMD expansion/re-parse | `%VAR%`/`!VAR!`/batch quoting |
| Empty argument disappears | Native argv runtime | PowerShell version/Windows API |
| Filename `-x` becomes an option | CLI parser | `--` if supported, positional contract |
| Valid path reads outside root | Filesystem traversal | Canonicalization/dir handle/ACL |
| JSON parses cleanly then runs code | App loads/execs value | Data-to-code sink after parser |
| Command runs a different binary | PATH shadowing | Trusted absolute executable |
| CLI returns 0 with bad output | Result validation | Schema/business invariants |
| Token appears in logs | Observability boundary | Secrets/redaction/retention |
| stdout mixed with progress | Output protocol | Stderr/structured output |
| Container shell differs from app env | Process boundary | Launcher/app effective config |
| CI behaves differently from local | Runner/shell/version | Parser count and runtime provenance |

### 28.3. Do Not Confuse Indicators with Conclusions

An unusual character in input **does not prove injection**. A failing command **does not prove an attack succeeded**. Verify which parser ran, whether text was handled as source or data, and which privileges/resources were affected.

### 28.4. Fix the Root Cause Instead of Filtering Output

If source code concatenates user text into a shell string, do not use `sed` to strip `;` and keep the flawed design. Switch to argument lists or parameter binding, validate semantics, and test across all parser layers.

## 29. Exercises and Answers

These exercises distinguish **data sources, parsers, and authorized actions**. They do not require running real payloads, modifying permissions, or touching production data.

### Exercise A — Code or Data?

~~~text
User label: a; echo SECOND
~~~

**Question:** If passed as a single argument into `sys.argv`, is `;` a command separator?

**Answer:** No. It is a character inside a string argument. If the string is embedded into shell source and parsed, its meaning can change.

### Exercise B — Does Bash Expansion Re-parse?

~~~bash
value='a;b'
printf '%s\n' $value
~~~

**Answer:** `;` originating from a variable is **not automatically** re-interpreted by Bash as a command separator. Unquoted expansion can still cause word splitting/globbing, so quote `"$value"` to preserve boundaries.

### Exercise C — Single Quotes and Command Substitution

~~~bash
printf '%s\n' '$(date)'
~~~

**Answer:** Prints literal `$(date)` because the text sits inside single quotes in source. Does not execute `date`.

### Exercise D — Double Quotes and Values with Spaces

~~~bash
name='Nguyễn An'
printf '%s\n' "$name"
~~~

**Answer:** The value remains a single argument; Bash does not split `Nguyễn` and `An` during quoted expansion.

### Exercise E — Array with an Empty Argument

~~~bash
args=(--name 'a b' --label '')
# mytool "${args[@]}"
~~~

**Answer:** Four arguments: `--name`, `a b`, `--label`, and an empty string. This preserves boundaries properly when the tool accepts this contract.

### Exercise F — Risk of eval

User input is assigned by the app to a string, then passed to `eval "$input"`.

**Answer:** `eval` parses text as Bash code. This is a data-to-code sink; replace it with an operation schema + argument list or a fixed trusted script taking data parameters.

### Exercise G — Sourcing a .env File

A pipeline runs `source` on a `.env` file that external parties can edit.

**Answer:** `source` executes Bash source rather than just reading data. Use a dotenv parser + schema with clear file provenance/permissions.

### Exercise H — PowerShell Single Quotes

~~~powershell
$input = '$(Get-Date)'
Write-Output $input
~~~

**Answer:** Prints literal `$(Get-Date)`. No PowerShell code executes when merely passing a string to `Write-Output`.

### Exercise I — Invoke-Expression with an Untrusted String

**Question:** Why is `Invoke-Expression $requestBody` risky?

**Answer:** It turns request text into PowerShell source. There is no reason to invoke an interpreter if the application only needs a schema-defined label, path, or operation.

### Exercise J — LiteralPath

The real filename is `[draft].txt`, and a PowerShell cmdlet receives `-Path`.

**Answer:** `-Path` can wildcard-match brackets. If supported by the cmdlet, use `-LiteralPath` for a specific path; permissions and file scope must still be checked.

### Exercise K — CMD Expansion

**Question:** Can a Bash escaping function be used for `cmd /c`?

**Answer:** No. CMD has percent/delayed expansion, `^`, and different batch/control syntax; each parser must be handled separately, preferably avoiding CMD altogether when invoking native executables.

### Exercise L — Windows Batch with shell=False

**Question:** Does `subprocess.run([batch, userArg], shell=False)` guarantee no CMD parsing?

**Answer:** You should not assume that for `.bat`/`.cmd` on Windows. Batch files are interpreted by CMD under OS/runtime rules; choose a native executable if possible or design a dedicated wrapper/input contract.

### Exercise M — CLI Flag Starting with a Hyphen

Input filename `-report.txt` is passed as a single argv element, yet the tool reports an unknown option.

**Answer:** This is usually **option injection/parser confusion**, not necessarily command injection. Use `--` if the tool supports it, or another safe path/positional mechanism.

### Exercise N — Filename with Spaces

A Python app calls `subprocess.run(["mytool", "--input", "Q1 Report.csv"], shell=False)`.

**Answer:** The filename is a separate argument; no literal quotes are needed. The tool must also have read permissions and accept `--input` per its contract.

### Exercise O — Path Traversal Without a Shell

A user sends `../../private/file`, and the app uses a filesystem API directly.

**Answer:** There is no shell injection, yet the path can still escape the permitted root. Path-component containment, symlink/race handling, OS permissions, and authorization are required.

### Exercise P — Flawed String Prefix Check

**Question:** Does `"/srv/uploads-other".startswith("/srv/uploads")` prove the path lies inside `uploads`?

**Answer:** No. Two different directories share a text prefix; you must compare path components and filesystem semantics.

### Exercise Q — JSON as Data, Then eval

An app parses JSON safely and then takes the `"script"` field and calls `eval`.

**Answer:** The boundary is breached at the `eval` step, not during JSON parsing. Do not accept arbitrary scripts if the business need can be expressed via enums/parameters.

### Exercise R — YAML Loader

**Question:** Why should untrusted YAML data use an appropriate safe loader and schema validation?

**Answer:** Some loaders support tags/constructors for special objects; a safe parser reduces unintended behavior, while schema validation prevents invalid options or paths.

### Exercise S — String Boolean

~~~python
bool("false")
~~~

**Answer:** Evaluates to `True` in Python because the string is non-empty. Use an explicit boolean/enum parser, not truthiness, to interpret input.

### Exercise T — Arbitrary Executable

An API uses `shell=False`, yet lets users choose an arbitrary `program` on the machine.

**Answer:** Not safe. The caller can run another executable with the service's privileges. Map operation IDs to trusted executables and enforce authorization.

### Exercise U — Credentials in argv

**Question:** If a token is passed in an argument array, is the token automatically kept secret?

**Answer:** No. Arguments can be captured or inspected depending on the OS and logging. Use approved credential channels and redaction.

### Exercise V — Log Line Containing Newlines

A user label containing a newline and text resembling an `INFO` line is printed raw to logs.

**Answer:** This can be **log injection/forgery**, without needing a shell. Use structured logging/escaping and restrict size and control characters.

### Exercise W — Multi-Parser via SSH

**Question:** Why might a quoted argument passed to SSH not be equivalent to calling a native process directly?

**Answer:** An SSH remote command is typically text parsed by a remote shell; multiple parsing passes can occur. Use a separate data channel/protocol or a reviewed wrapper when needed.

### Exercise X — Pipeline Status

A Bash producer returns 7, and the final consumer returns 0. `pipefail` is not enabled.

**Answer:** Pipeline status normally reflects the final consumer and may be 0. Use `pipefail` or capture `PIPESTATUS` immediately after the pipeline if every component's status matters.

### Exercise Y — Read-Only Data with High Privileges

A service has write access to critical filesystem areas; users may only request reports, yet can choose an arbitrary output path.

**Answer:** Risk of **authorization/path abuse** despite no shell injection. Restrict output root, permissions, and operations, and audit/review write side effects.

### Exercise Z — When Are Security Conditions Satisfied?

A CLI receives separated arguments, an allowlisted executable, and a valid path, yet its JSON output violates the schema.

**Answer:** Cannot be marked successful. Input/command boundaries are only part of the picture; consumers need exit codes, parsed/validated output, and business invariants.

### 29.1. True/False Table

| Statement | True/False | Explanation |
| --- | --- | --- |
| "Input containing `;` is inherently command injection" | False | Depends on parser/source context |
| "Bash automatically re-parses `;` after normal parameter expansion" | False | Does not become a control operator automatically |
| "`eval` turns text into shell code" | True | Adds a shell parsing layer |
| "Quoting a variable in Bash keeps it as one argument" | True | Prevents corresponding splitting/globbing |
| "Quotes inside a variable automatically act as source quotes" | False | They are literal data |
| "`"$@"` preserves each Bash positional argument" | True | When quoted |
| "PowerShell `Write-Output` string executes that string as code" | False | Only outputs data |
| "`Invoke-Expression` can safely accept arbitrary data" | False | Parses PowerShell source |
| "`Start-Process -ArgumentList` always preserves every element strictly" | False | Depends on API/version |
| "PowerShell `-LiteralPath` skips wildcard interpretation when supported" | True | Literal path parameter |
| "CMD and Bash share the same escaping rules" | False | Different parsers |
| "Windows batch can add a CMD parser layer" | True | Unlike native PE executables |
| "`shell=False` eliminates all CLI risks" | False | Option/path/logic abuse remain |
| "A filename `-n` can be parsed as an option by a tool" | True | Option injection |
| "Every tool supports `--`" | False | Must verify the contract |
| "A standard JSON parser runs Bash code inside strings" | False | Strings are data |
| "`source` on an untrusted file only reads key=value" | False | Executes shell source |
| "Path traversal can happen without a shell" | True | Filesystem APIs still act on paths |
| "A string prefix check suffices against symlinks/path traversal" | False | Component/race issues |
| "A user allowed to run `report` can choose an arbitrary executable" | False | Authorization differs |
| "Env and argv can leak secrets" | True | Depending on runtime/logging/security |
| "`stderr` is a private channel needing no redaction" | False | Logs can capture stderr |
| "Process returning 0 proves JSON output is valid" | False | Schema/business validation needed |
| "Information from tool output must also be treated as input" | True | Never `eval` stdout |
| "Least privilege replaces preventing injection" | False | Defense in depth |
| "Structured APIs help preserve the data/code boundary" | True | Tool contract/validation still needed |

## 30. Checklist Before Using External Input in Scripts or Automation

- [ ] Have I identified who provided the input, through which systems, and at what trust level?
- [ ] Do I know the exact operation needed, avoiding arbitrary shell source when one operation suffices?
- [ ] Do I distinguish **data text**, **source code**, **parser**, and **execution privileges**?
- [ ] Have I identified every parser data crosses: Bash, PowerShell, CMD, CLI parser, JSON/YAML, file API?
- [ ] Have I checked for any **re-parsing** steps like `eval`, `bash -c`, `Invoke-Expression`, `cmd /c`?
- [ ] Am I avoiding `eval` or `Invoke-Expression` on untrusted input?
- [ ] Am I avoiding running `source` on an untrusted config file assuming it is just data?
- [ ] Am I using properly typed JSON/YAML/dotenv parsers and disabling unsafe loaders?
- [ ] Am I avoiding Python `eval` to parse JSON or client-supplied data?
- [ ] Am I avoiding concatenating filenames, branch names, or labels into shell command strings?
- [ ] When only a native executable is needed, am I using an argument-list API without a shell?
- [ ] Do I understand `shell=False` does not validate flags or authorization for the target executable?
- [ ] Am I using an executable allowlist/mapping instead of letting users pick arbitrary program paths?
- [ ] Have I verified the binary/version/source and write permissions on the binary's directory?
- [ ] Am I avoiding a single shared quote/escape helper for Bash, CMD, and PowerShell?
- [ ] Do I distinguish text produced by Bash parameter expansion from original shell source?
- [ ] Do I know `;` from a regular Bash variable does not automatically become a command separator?
- [ ] Am I quoting `"$var"` to prevent unwanted word splitting/pathname expansion?
- [ ] When passing multiple arguments in Bash, am I using `"${args[@]}"`?
- [ ] In a Bash wrapper, am I using `"$@"` to forward arguments intact?
- [ ] Am I avoiding storing a quoted command string, expanding it unquoted, and expecting it to work?
- [ ] Am I avoiding `eval` to "fix" quoting or word-splitting bugs?
- [ ] Do I understand single/double quotes in PowerShell differ from Bash?
- [ ] Am I avoiding `Invoke-Expression` when `& $exe @args` is what is needed?
- [ ] Do I treat `[scriptblock]::Create` on external data as a code execution sink?
- [ ] Do I control parameter names when splatting a PowerShell hashtable from input?
- [ ] Am I using `-LiteralPath` for literal pathnames when the cmdlet supports it?
- [ ] Have I tested native argument passing on the deployed PowerShell version?
- [ ] Do I avoid assuming `Start-Process -ArgumentList` guarantees preserving all empty args/quotes?
- [ ] For CMD/batch, have I checked percent/delayed expansion and re-parse layers?
- [ ] Am I avoiding POSIX quoting rules with `cmd /c`?
- [ ] If using Windows batch, do I avoid assuming it behaves like a native executable bypassing CMD?
- [ ] For SSH/remote shells, have I identified the separate local and remote parsing layers?
- [ ] In CI, am I avoiding injecting branch/PR titles directly into shell source templates?
- [ ] For Docker/kubectl exec, do I separate the CLI's arguments from the inner command?
- [ ] Do I recognize `--` may belong to kubectl's parser or the target tool's parser at two layers?
- [ ] Have I verified whether the target CLI supports `--` to end options?
- [ ] Do I prevent arbitrary values from choosing flag names like `--config`, `--plugin`, or output paths?
- [ ] Do I understand command injection differs from option injection, path traversal, and logic abuse?
- [ ] Do I restrict pathnames to allowed roots using **path components**, not just prefix strings?
- [ ] Have I accounted for symlinks/reparse points, canonicalization, and TOCTOU at the real operation?
- [ ] Have I checked OS ownership/ACLs/capabilities and avoided unnecessary privilege elevation?
- [ ] Am I using schemas for enums, booleans, integers, sizes, timeouts, paths, and strings?
- [ ] Am I avoiding truthiness to parse strings like `"false"` or `"0"`?
- [ ] Am I bounding input size and control characters by context rather than blocking valid characters arbitrarily?
- [ ] Do I validate authorization separately from syntactic validation?
- [ ] Am I avoiding using input strings as `printf` formats or template code?
- [ ] Am I avoiding taking a tool's stdout and passing it to `eval` or `Invoke-Expression`?
- [ ] Do I separate stdout data, stderr diagnostics, and exit status?
- [ ] Do I check returncode, timeout, launch errors, and schema before proceeding?
- [ ] For Bash pipelines, do I consider `pipefail`/`PIPESTATUS` so upstream errors are not lost?
- [ ] Do I avoid treating exit code 0 as automatic proof of valid business logic or file output?
- [ ] Do I handle stdin/argv limits, Unicode, empty arguments, and embedded NUL limitations?
- [ ] Do I know arguments and environments can be logged/inspected and are not automatically secret-safe?
- [ ] Am I avoiding dumping tokens, private keys, full env, or raw argv into logs?
- [ ] Do I apply redaction, log access control, retention, and secret rotation per policy?
- [ ] Am I avoiding writing unescaped user-controlled newlines/ANSI controls into raw logs?
- [ ] Do I test with a safe inspector rather than running impactful "attack payloads"?
- [ ] Do I have test cases for whitespace, quotes, `;`, `*`, `&`, leading `-`, and empty strings?
- [ ] Do I test missing tools, permission denied, timeouts, and nonzero exits?
- [ ] Do I have a rollback/recovery plan if a child already caused partial side effects?
- [ ] Can I point to the **exact line** where data becomes source code if a risk exists?
- [ ] Can I explain the fix in terms of parser/argument boundaries rather than just "escaping strings"?
- [ ] Do I avoid extending privileges from a learning context into a production environment?

### 30.1. Short Decision Table

| Goal | Preferred interface | What still must be checked |
| --- | --- | --- |
| Print a Bash string | `printf '%s\n' "$value"` | Keep format literal, prevent log injection |
| Run an executable with input | Argument list / Bash array / `"$@"` | Executable trust, tool options, authorization |
| Read JSON | JSON parser | Schema, types, size, permissions |
| Read dotenv | Dotenv parser | File trust, config precedence, secrets |
| Read a file by name | Filesystem API / `-LiteralPath` | Root, symlinks/races, ACLs |
| Invoke a remote job | Structured API or stdin/file protocol | Remote parser, identity, logging |
| Shell genuinely needed | **Static** script source, separate data arguments | Shell type/version, security boundary |
| Log request details | Structured logger, redaction | Newlines/control chars, secret exposure |

### 30.2. Three Core Questions Before Execution

1. **Who controls this data?** If it is not reviewed code, never let it become command source.
2. **Which parser reads it next?** Bash, PowerShell, CMD, CLI parsers, JSON parsers, pathname resolvers, and template engines have different semantics.
3. **What will the program do with its privileges?** A value that is a literal argument can still point to sensitive files, choose plugins, or alter operations; validation, authorization, and least privilege are required.

**Conclusion:** **input data** is not **executable code** merely because it contains characters resembling shell syntax; risk arises when an application, shell, or subsequent parser **interprets data as control syntax**. In Bash, quote variable expansions, use arrays, and avoid re-parsing via `eval`/`bash -c`; in PowerShell, keep strings separate from `Invoke-Expression`/dynamic script blocks, use the call operator/parameter binding and `-LiteralPath`; in CMD, respect its distinct expansion mechanics; in Python/Node/Java/Go code, prefer APIs accepting **executable + individual arguments**. This reduces **command injection** risk, though it does not by itself solve **option injection, path traversal, config abuse, or access control**. Combining data schemas, allowlists, authorization, least privilege, secret management, exit-code/output verification, and labs observing actual received arguments makes scripts and automation safer, verifiable, and maintainable.
