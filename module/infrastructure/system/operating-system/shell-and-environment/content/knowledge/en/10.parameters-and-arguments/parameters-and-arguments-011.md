# Avoiding Building a Command String Instead of an Argument List

You need to run a tool with the input file `Báo cáo cuối kỳ.txt`. Writing `command="tool --input $file"` and trying to run `$command` looks convenient, yet you lose track of what is the program name and what is each individual argument. Filenames with spaces can split into multiple arguments; quotes stored inside a variable do not restore quoting syntax; and when using `eval` or `Invoke-Expression`, data can be **re-parsed into commands**.

Within the **Parameters and Arguments** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson teaches a core practical rule: **do not build a command as a text string when you actually have a program and an argument list**. Keep each argument as a separate element, using the right invocation mechanism in Bash, PowerShell, or your programming language. This principle underpins mastering quoting, paths, `PATH`, environment variables, I/O streams, and exit codes when writing safe, testable automation scripts.

After this lesson, you will be able to:

- Distinguish a command **parsed as code** by the shell from **argument values** received by the program.
- Explain why concatenating a program and arguments into one string causes bugs with spaces, wildcards, empty arguments, and special characters.
- Use **Bash arrays** and `"$@"` to build and forward argument lists intact.
- Use **PowerShell arrays**, the `&` call operator, and splatting appropriately when invoking external programs.
- Use `subprocess.run([...], shell=False)` in Python when launching programs without constructing a shell command.
- Recognize data-reinterpretation risks with `eval`, `Invoke-Expression`, `bash -c`, and `shell=True`.
- Verify the actual arguments at the receiving process, distinguishing them from environment variables, stdin/stdout, and exit codes.

## 1. The Right Model: Program + Multiple Arguments, Not a Sentence

Consider converting a file to JSON format:

```text
Program:    /usr/local/bin/data-tool
Argument 1: --input
Argument 2: Báo cáo cuối kỳ.txt
Argument 3: --format
Argument 4: json
Argument 5: --output
Argument 6: Kết quả cuối.json
```

Conceptually, the command consists of one **executable** and one **list of elements**:

```text
executable = "/usr/local/bin/data-tool"
argv = [
  "data-tool",
  "--input",
  "Báo cáo cuối kỳ.txt",
  "--format",
  "json",
  "--output",
  "Kết quả cuối.json"
]
```

In POSIX-style APIs, `argv[0]` is normally used as the program label, while subsequent elements are the arguments. In many languages and libraries, the caller supplies the program name and **only the following arguments**, and the library handles `argv[0]`. Do not treat `argv[0]` as reliable proof of the real executable path.

Conversely, a string:

```text
/usr/local/bin/data-tool --input Báo cáo cuối kỳ.txt --format json --output Kết quả cuối.json
```

**cannot preserve boundaries** between a space-containing filename and other words. Handing this string to a shell to parse also introduces syntax rules such as `;`, `|`, `>`, `$(...)`, and wildcards. When invoking programs from code, avoid routing data through an unnecessary parsing layer.

## 2. Three Layers with Distinct Responsibilities

```mermaid
flowchart TD
    A[Caller script or program code] --> B[Select executable file]
    A --> C[Prepare bounded argument list]
    A --> D[Prepare process environment]
    B --> E[Launch API]
    C --> E
    D --> E
    E --> F[Child process]
    F --> G[Application parses arguments]
    F --> H[Application reads environment variables or stdin]
```

When a **shell reads command code directly**, it must parse quoting, redirections, pipelines, and expansions. Once code has produced a **string value** (such as a filename read from a variable), however, that value should flow onward as argument data, **without needing to be re-parsed** as shell code.

Two non-equivalent examples:

```bash
# Command written directly in Bash code; quotes take effect:
data-tool --input "Báo cáo cuối kỳ.txt"

# Merely a variable containing text; preserves no argv structure:
command_text='data-tool --input "Báo cáo cuối kỳ.txt"'
```

On the second line, the double quotes are simply **characters inside the variable's value**. Expanding `$command_text` later does not cause Bash to treat those quotes as string delimiters from original source code.

## 3. The Basic Bug of Command Strings in Bash

Suppose you have a variable:

```bash
file='Báo cáo cuối kỳ.txt'
command_text="python3 ./inspect_args.py --input $file"
```

If you run:

```bash
$command_text
```

Bash may split the variable's value into words based on `IFS` after unquoted expansion. The `Báo cáo cuối kỳ.txt` argument is no longer one element; it can become three elements: `Báo cáo`, `cuối`, and `kỳ.txt`.

If you change it to:

```bash
"$command_text"
```

then Bash tries to treat the **entire string**—including program name, spaces, and options—as **one single command name**, usually resulting in "command not found." Putting quotes around the string cannot turn it into an argument list.

If you embed quotes into the text:

```bash
command_text='python3 ./inspect_args.py --input "Báo cáo cuối kỳ.txt"'
$command_text
```

the quotes **originating from variable expansion** are still not re-parsed by Bash as quoting syntax. Normal variable expansion does not run a fresh pass of shell source-code parsing.

Remember this: **quotes matter when the shell parses source code; quotes pulled out of variable data do not turn into argument-delimiting syntax**.

## 4. Data `;` or `|` Does Not Automatically Become an Operator After Expansion

Distinguish two bugs:

1. **Expanding an unquoted variable** can expose data to word splitting and pathname expansion.
2. **Re-interpreting the entire string as shell code** via `eval` or `bash -c` can cause `;`, `|`, `>`, or `$(...)` inside the string to be parsed as real operators.

Example:

```bash
value='one;two'
printf '<%s>\n' $value
```

In default Bash, the printed argument still contains `;` as data; a semicolon emerging from variable expansion **does not create a second command**.

By contrast, if you run:

```bash
# Illustrates a risky pattern: re-evaluating data as code.
command_text='printf "FIRST\n"; printf "SECOND\n"'
eval "$command_text"
```

`eval` asks Bash to re-parse the string, so `;` becomes a command separator and both commands run. The example itself merely prints two test strings; danger strikes when `command_text` includes content controlled by users or external sources.

Never solve argument-splitting bugs with `eval`. It trades a data-correctness bug for **unintended code execution** risk.

## 5. The Right Way in Bash: Argument Arrays

In Bash, **arrays** store each argument as an independent element:

```bash
file='Báo cáo cuối kỳ.txt'
out='Kết quả cuối.json'

program='data-tool'
args=(--input "$file" --format json --output "$out")

"$program" "${args[@]}"
```

Here:

- `program` stores only the **program name or path**.
- `args` is an array of **six elements**.
- `"${args[@]}"` expands into **each individual argument element**, even when elements have spaces or are empty.
- Program selection still depends on `PATH` if `program` is a bare name; a verified absolute path can be used to avoid picking the wrong executable.

`data-tool` is an illustrative name and must be replaced with a real tool. You can practice with `inspect_args.py` in a later section.

Adding conditional options:

```bash
args=(--input "$file" --output "$out")

if [[ $verbose == true ]]; then
  args+=(--verbose)
fi

"$program" "${args[@]}"
```

When `verbose` is `true`, the array gains exactly **one element** `--verbose`. There is no need to glue text fragments together and wrestle with quotes.

## 6. Building and Forwarding Arguments in a Bash Wrapper

A wrapper script often accepts user arguments and passes them unchanged to the real program:

```bash
#!/usr/bin/env bash

program='data-tool'

# Prepend one fixed flag, then forward all arguments passed to the script.
"$program" --verbose "$@"
```

In Bash:

- `$1`, `$2`, ... are positional arguments.
- `$#` counts positional arguments.
- `"$@"` produces each argument individually, **preserving empty arguments**.
- `"$*"` typically merges all arguments into **one single string** delimited by the first character of `IFS`; it is unsuitable for forwarding a list accurately.

Example script:

```bash
#!/usr/bin/env bash
printf 'count=%s\n' "$#"
index=0
for value in "$@"; do
  printf 'arg[%s]=<%s>\n' "$index" "$value"
  ((index += 1))
done
```

When invoked with `bash ./show_args.sh "one two" "" '*.csv'`, expect three elements:

```text
count=3
arg[0]=<one two>
arg[1]=<>
arg[2]=<*.csv>
```

Specifically, use `"$@"` whenever a wrapper must preserve inputs; **do not** use unquoted `$*` or unquoted `$@` unless you want an extra word-splitting/globbing pass.

## 7. Bash Arrays: Empty Strings, Asterisks, and Newlines

Argument-list accuracy shines on error-prone values:

```bash
args=(
  '--name'
  'Minh Anh'
  '--empty'
  ''
  '--pattern'
  '*.csv'
  '--multiline'
  $'dòng một\ndòng hai'
)

for arg in "${args[@]}"; do
  printf 'value=<%s>\n' "$arg"
done
```

The array holds eight elements: one with spaces, one empty, one containing `*`, and one with an interior literal LF. None gets split automatically as long as you iterate via `"${args[@]}"` and quote `"$arg"`.

In Bash, `$'...'` is ANSI-C quoting capable of turning `\n` into LF; it is not PowerShell syntax. Do not copy this syntax verbatim into PowerShell expecting the same behavior.

**Limitation:** Process arguments on POSIX systems cannot contain NUL bytes. Bash variables cannot store NUL bytes either. Arrays do not turn arguments into an arbitrary binary channel; for large or binary payloads, use stdin, files, or appropriate APIs.

## 8. Self-Verifying with an `argv`-Printing Program

Create `inspect_args.py` in your practice directory:

```python
import os
import sys

print("executable:", repr(sys.executable))
print("cwd:", repr(os.getcwd()))
print("argc-for-script:", len(sys.argv) - 1)

for index, value in enumerate(sys.argv[1:], start=1):
    print(f"arg[{index}]={value!r}")

print("LESSON_MODE:", repr(os.environ.get("LESSON_MODE")))
```

The program prints **only one test environment variable**, avoiding dumping all environment variables so private data is not exposed.

In Bash:

```bash
args=('--input' 'Báo cáo cuối kỳ.txt' '--empty' '' '--pattern' '*.csv')
LESSON_MODE=test python3 ./inspect_args.py "${args[@]}"
```

Argument output:

```text
argc-for-script: 6
arg[1]='--input'
arg[2]='Báo cáo cuối kỳ.txt'
arg[3]='--empty'
arg[4]=''
arg[5]='--pattern'
arg[6]='*.csv'
LESSON_MODE: 'test'
```

The `executable` and `cwd` lines depend on your machine. `sys.argv[0]` when running a Python script is normally the script path, so the example counts remaining items with `len(sys.argv) - 1`.

**Verification principle:** if you suspect a script invokes a command wrongly, print **each element the receiving process gets**, not merely the "intended command string."

## 9. PowerShell: The Call Operator and Arrays

PowerShell should likewise keep the program name separate from arguments. Example:

```powershell
$program = 'C:\Tools Folder\data-tool.exe'
$inputFile = 'C:\Work Files\Báo cáo cuối kỳ.txt'
$outputFile = 'C:\Work Files\Kết quả cuối.json'

$arguments = @('--input', $inputFile, '--format', 'json', '--output', $outputFile)
& $program @arguments
```

Here:

- `$program` is **a single executable path string**. The `&` operator invokes that program.
- `$arguments` is an **array of values**, each element matching one desired argument.
- `@arguments` in command position is splatting syntax, passing array elements to the command.

`C:\Tools Folder\data-tool.exe` is illustrative and must exist on the machine. Do not put the entire `'data-tool.exe --input file.txt'` into `$program` expecting `&` to split program name from arguments.

With Python in PowerShell:

```powershell
$program = 'python'
$arguments = @('.\inspect_args.py', '--name', 'Minh Anh', '--pattern', '*.csv')
& $program @arguments
```

This call maintains the "program name + argument list" structure. For sensitive edge cases like empty arguments or embedded quotes, still mind the PowerShell version and native argument passing mechanism on the target platform.

## 10. PowerShell: Why Not Use `Invoke-Expression`?

A common mistake:

```powershell
$inputFile = 'C:\Work Files\Báo cáo cuối kỳ.txt'
$commandText = "C:\Tools Folder\data-tool.exe --input $inputFile"

# Do not use to run strings concatenated from data:
# Invoke-Expression $commandText
```

`Invoke-Expression` parses the string as **PowerShell code**. It introduces risk whenever paths or arguments contain characters with special meaning such as `;`, `|`, quotes, or `$`. Like `eval` in Bash, it is the wrong way to handle an argument list.

Instead:

```powershell
$program = 'C:\Tools Folder\data-tool.exe'
$arguments = @('--input', $inputFile)
& $program @arguments
```

The `&` operator **does not re-parse a string containing both command name and arguments into PowerShell statements**. It takes a specific command name/path and treats the remainder of the invocation as arguments.

For data from users, config files, environment variables, or APIs, this separation reduces the risk of turning data into executable syntax. However, a program receiving strings may still apply its own option-parsing rules; do not mistakenly assume "using an array makes all inputs safe."

## 11. PowerShell Has Differences in Native Argument Passing

When calling a **native program** on Windows, the command path and argument list pass through PowerShell's layers and the program's runtime. The Windows process-creation API takes a command-line string at the OS level, differing from `execve` taking an argument array on POSIX systems.

Key points to remember:

| Context | Characteristic |
| --- | --- |
| PowerShell with cmdlets/functions | Has parameter binding and object passing under PowerShell rules |
| PowerShell invoking native applications | Must translate arguments into a form suited to the external program |
| Windows PowerShell 5.1 | Has historical limitations with empty arguments and embedded quotes |
| PowerShell 7.3 and later | Features improved native argument passing via `$PSNativeCommandArgumentPassing` |
| Linux/macOS | Underlying execution API differs from Windows, yet how PowerShell passes arguments must still be verified |

In modern PowerShell, arrays paired with direct program invocation are usually the simplest choice. Still, **empty arguments** or literal quotes can behave differently across versions or modes.

When verification is needed, use `inspect_args.py` as the receiving process:

```powershell
$arguments = @('.\inspect_args.py', '--empty', '', '--name', 'Minh Anh')
& python @arguments
```

If `--empty` is no longer followed by an empty string element, check your PowerShell version rather than concluding "empty strings cannot be arguments."

## 12. Why Is `Start-Process -ArgumentList` Not Always a Perfect `argv` Array?

In PowerShell, `Start-Process` is useful when you need specialized process control such as waiting or redirecting output. Yet the `-ArgumentList` parameter name can mislead: on common versions, passed array elements may be **joined into a single command-line string**, creating quoting requirements at the next layer.

An example that easily sets wrong expectations:

```powershell
$args = @('--input', 'C:\Work Files\report.txt')

# Do not assume this preserves argv for every program:
# Start-Process -FilePath 'C:\Tools\tool.exe' -ArgumentList $args
```

When you simply need to run an app and collect its exit code in the same session, **direct invocation** via `& $program @arguments` is usually easier to verify. When advanced launch APIs are needed, use an interface supporting **individual arguments** in the appropriate runtime.

Example with modern .NET (on PowerShell 7 using a runtime supporting `ProcessStartInfo.ArgumentList`):

```powershell
$startInfo = [System.Diagnostics.ProcessStartInfo]::new()
$startInfo.FileName = 'C:\Tools\tool.exe'
$startInfo.UseShellExecute = $false

[void]$startInfo.ArgumentList.Add('--input')
[void]$startInfo.ArgumentList.Add('C:\Work Files\report.txt')

# When the tool file actually exists, it can be executed via the API:
# $process = [System.Diagnostics.Process]::Start($startInfo)
# $process.WaitForExit()
```

The snippet illustrates configuration and **does not launch anything** because the execution lines are commented out. `ProcessStartInfo.ArgumentList` is not present in older .NET Framework runtimes of Windows PowerShell 5.1. Never port this API blindly to unsupported versions.

## 13. Python: Using a List and `shell=False`

In Python, `subprocess.run` cleanly embodies the "program + argument list" principle:

```python
import subprocess
import sys

arguments = [
    sys.executable,
    "inspect_args.py",
    "--name",
    "Minh Anh",
    "--file",
    "Báo cáo cuối kỳ.txt",
    "--empty",
    "",
]

subprocess.run(arguments, shell=False, check=True)
```

Here, the first element is the path to the running Python interpreter; subsequent elements are its arguments. Using `shell=False` (the default in `subprocess.run`) tells the library to launch the program **without invoking a shell command interpreter** like `/bin/sh -c` or `cmd.exe /c` as `shell=True` does.

Python constructs the process launch appropriately for the platform. On Windows, the library may have to encode the list into a command-line string following standard rules; that **does not mean** every Windows program uses identical parsing rules.

More error-prone approach:

```python
import subprocess

file_name = "Báo cáo cuối kỳ.txt"
command_text = f"python inspect_args.py --file {file_name}"

# Do not prefer this approach:
# subprocess.run(command_text, shell=True, check=True)
```

With `shell=True`, the string passes through a shell parser, allowing data to alter command structure. **Never use this with untrusted data.**

## 14. Changing Environment Variables Without Gluing Them into Commands

Configuration data can be supplied through the **process environment** rather than embedded in a command string. In Bash:

```bash
LESSON_MODE=test python3 ./inspect_args.py --name "Minh Anh"
```

`LESSON_MODE=test` here is environment-assignment syntax preceding an external program call. It is not an argument to Python.

In PowerShell:

```powershell
$env:LESSON_MODE = 'test'
& python '.\inspect_args.py' '--name' 'Minh Anh'
```

PowerShell's `$env:LESSON_MODE` is set in the shell process's environment, and child processes typically inherit it at launch time. Ordinary `$LESSON_MODE` does not automatically become an environment variable.

In Python, you can even supply an isolated environment for a child call:

```python
import os
import subprocess
import sys

child_env = os.environ.copy()
child_env["LESSON_MODE"] = "test"

subprocess.run(
    [sys.executable, "inspect_args.py", "--name", "Minh Anh"],
    env=child_env,
    check=True,
)
```

**The environment is not an argument list.** It works well for per-process configuration, yet is not inherently secure for secrets: values can be inherited by child processes or read by tools with suitable privileges. Pass only needed variables and never dump the entire environment to logs.

## 15. The Program Receives Data; It May Still Parse Options Itself

An **argument list with intact boundaries** can still cause a program to misinterpret data when a value starts with `-`. For example, a file named `-draft.txt`:

```bash
# For programs supporting --:
cat -- '-draft.txt'

# Or pass an explicit path avoiding a leading -:
cat ./-draft.txt
```

In this example, `--` is an **argument** that `cat` recognizes as ending options. Single quotes merely tell Bash to preserve `-draft.txt`; they cannot force `cat` to treat it as a filename.

Similarly, `*` can be passed verbatim via quoting while the receiving app still interprets it as a search pattern itself. For PowerShell cmdlets supporting path wildcards, `-LiteralPath` may be needed so `[1]` in a filename is not treated as a wildcard pattern.

**Guard against two bug layers:** `argv` boundaries at the shell layer and how `argv` elements are interpreted at the application layer.

## 16. Avoid Gluing Redirections, Pipelines, and Control Operators

A command string is often misused to tack on `>`, `|`, or `2>&1`:

```bash
command_text="tool --input $file > report.log"
```

In reality, redirection is **shell syntax**, not an `argv` element of `tool`. Direct syntax in Bash:

```bash
file='Báo cáo cuối kỳ.txt'
args=(--input "$file")

tool "${args[@]}" > report.log 2> errors.log
status=$?
printf 'Exit status: %s\n' "$status"
```

Individual arguments stay separate while stdout/stderr redirect via explicit syntax. When a pipeline is needed:

```bash
tool "${args[@]}" | another_tool
```

Never put `|` into the argument array expecting the shell to build a pipeline. If `'|'` is passed as an argument, the application receives that literal character.

In PowerShell:

```powershell
$arguments = @('--input', 'Báo cáo cuối kỳ.txt')
& 'C:\Tools\tool.exe' @arguments 1> report.log 2> errors.log
```

This illustrates **separating arguments from stream control**. Note that redirection, text encoding, and stderr representation for native programs can vary across PowerShell versions.

## 17. Watch Exit Codes, Not Just stdout

If a program fails to launch or returns an error, the argument list may still have been constructed properly. After invoking a program in Bash:

```bash
if tool "${args[@]}"; then
  printf 'Success\n'
else
  status=$?
  printf 'Tool failed with code %s\n' "$status" >&2
fi
```

In PowerShell when calling a native program:

```powershell
& python '.\inspect_args.py' '--name' 'Minh Anh'
$exitCode = $LASTEXITCODE
Write-Output "Exit code: $exitCode"
```

`$LASTEXITCODE` typically captures the exit code of the last native program. For PowerShell cmdlets, error status is also expressed via error records and `$?`; do not treat `$LASTEXITCODE` as a universal mechanism for every command type.

In Python:

```python
subprocess.run(
    [sys.executable, "inspect_args.py", "--name", "Minh Anh"],
    check=True,
)
```

`check=True` causes Python to raise `CalledProcessError` when the process exits non-zero. That separates "invoked with the right arguments" from "the program succeeded."

## 18. Arguments Are Not a Default Channel for Binary Data or Secrets

A proper argument list cannot replace every data-passing mechanism:

| Need | Usually Suitable Channel | Reason |
| --- | --- | --- |
| File paths, ports, short modes | CLI arguments | Explicit, easy to verify |
| Per-process configuration | Environment variables if app supports them | Easy to supply from runners/IDEs, though not inherently secret |
| Long text or multi-line content | stdin or files | Avoids quoting/printing constraints of arguments |
| Binary data | stdin, files, or byte APIs | `argv` and env vars cannot contain NUL bytes on POSIX |
| Sensitive tokens/passwords | Secret manager or app-supported secure channel | Avoids exposure in command history, process lists, logs |

Do not assume moving a password from arguments to the environment is a complete security solution. The environment can be inherited by child processes, dumped in crash reports, or read by tools with appropriate permissions. Apply protections matching your deployment platform and application requirements for secrets.

## 19. Practical Scenario: Wrapper Invoking a Report-Processing Tool

Requirement: a wrapper takes a report path, always uses JSON format, optionally enables verbose mode, and preserves names containing spaces.

In Bash:

```bash
#!/usr/bin/env bash
set -euo pipefail

if (( $# < 2 )); then
  printf 'Usage: %s INPUT OUTPUT [--verbose]\n' "$0" >&2
  exit 2
fi

input=$1
output=$2
shift 2

args=(--input "$input" --format json --output "$output")

if (( $# > 0 )); then
  if [[ $1 == --verbose && $# -eq 1 ]]; then
    args+=(--verbose)
  else
    printf 'Unsupported options\n' >&2
    exit 2
  fi
fi

tool='data-tool'
"$tool" "${args[@]}"
```

`data-tool` is an illustrative tool name. The wrapper checks argument count and options before running, avoiding assembling an ad-hoc string. Space-containing paths in `input` and `output` remain independent elements. For a real tool, check its documentation to confirm how it handles `--input`, `--format`, and `--output`.

Before running the real task, you can swap in the test program:

```bash
tool=python3
args=(./inspect_args.py --input "$input" --format json --output "$output")
"$tool" "${args[@]}"
```

This lets you observe the **exact** arguments passed and catch bugs early without performing real data conversions.

## 20. Diagnostic Workflow When a Wrapper Receives Wrong Parameters

When a program receives wrong values or reports "unknown option":

1. **Identify the actual shell:** Bash, PowerShell, `cmd.exe`, WSL, or a CI runner?
2. **Identify the selected program:** inspect `PATH`, `type -a`, or `Get-Command -All`; avoid same-name collisions.
3. **Check the command-invocation structure:** are you using an argument array or a space-joined command string?
4. **Inspect each element:** use a program printing `sys.argv` or equivalent probe tool; watch empty arguments and literal quotes.
5. **Verify quoting:** in Bash, do `"${args[@]}"` and `"$@"` preserve boundaries?
6. **Hunt down code re-parsing layers:** are `eval`, `bash -c`, `Invoke-Expression`, or `shell=True` present? Can they be removed?
7. **Check application rules:** do leading `-`, `--`, wildcards, and options carry special meaning?
8. **Check the process environment:** was the needed variable exported/set in the exact launch branch?
9. **Check streams and exit codes:** do stdout/stderr and CLI errors point to a cause other than quoting?
10. **Review safety:** avoid logging tokens, avoid commands concatenated from untrusted data, and verify executable sources.

A classic mistake is **printing the intended command string** and treating that as proof the program received the right inputs. Text concatenated into a string never reliably reveals the final `argv` element count.

## 21. Practice Exercises

**Exercise 1 — Distinguishing data from code.** Given `file='Báo cáo cuối kỳ.txt'`, explain why `command_text="tool --input $file"` no longer preserves clear argument boundaries. Rewrite using a Bash array.

**Exercise 2 — Quotes inside variables.** Create a string `'python3 script.py "a b"'` and expand it unquoted in Bash. Why do quotes inside the variable fail to keep `a b` as a single argument?

**Exercise 3 — The `eval` trap.** Explain the difference between expanding `$value` and running `eval "$value"` when the value contains `;`. Do not use untrusted data in experiments.

**Exercise 4 — Arrays and empty arguments.** Use `inspect_args.py` to test a Bash array containing `'a b'`, `''`, and `'*.csv'`. Predict the element count, then run to verify.

**Exercise 5 — Forwarding arguments.** Write a Bash wrapper that adds a single `--verbose` flag and forwards all caller arguments with `"$@"`. Compare the result with `"$*"`.

**Exercise 6 — PowerShell.** Use `$arguments = @('--name', 'Minh Anh')` and `& python @arguments` (adding the Python script in the right position) to inspect how many arguments the child program receives.

**Exercise 7 — `Start-Process`.** Explain why passing strings to `-ArgumentList` does not automatically guarantee `argv` boundaries across all versions/platforms. State when to prefer `&` and when advanced process APIs are needed.

**Exercise 8 — Python `subprocess`.** Write a `subprocess.run` call using a list containing a path with spaces and an empty argument, `shell=False`, `check=True`. Explain the benefits over a string with `shell=True`.

**Exercise 9 — Arguments starting with a hyphen.** Pass `-draft.txt` to `cat`. Why is quoting alone insufficient? When can `--` or `./-draft.txt` be used?

**Exercise 10 — Pipelines and redirection.** Write a Bash command invoking a program from an argument array, redirecting stdout to one file and stderr to another. Distinguish shell operators from real arguments.

**Exercise 11 — Security and logging.** A wrapper takes both a report path and an access token. Analyze the risks of logging the full command or all environment variables. Propose how to inspect arguments without leaking the token.

**Exercise 12 — IDE/CI scenario.** A wrapper succeeds in a terminal yet fails in CI. Outline a procedure to verify executable, `PATH`, CWD, argument list, environment, and exit code before deciding to tweak quoting.

## 22. Key Takeaways

- **Programs and arguments are structured data, not prose for the shell to guess how to split.**
- **Bash:** use arrays and `"${args[@]}"`; use `"$@"` to forward arguments intact.
- **PowerShell:** use arrays, `&`, and splatting; mind version differences in native argument passing.
- **Python:** prefer `subprocess.run([program, arg1, ...], shell=False)`; never glue commands into a string and turn on `shell=True` with untrusted data.
- **Never use `eval` or `Invoke-Expression` to "fix quoting."** Both ask the shell to re-parse data as code.
- **Quotes inside variable values do not automatically become Bash quoting syntax.**
- **A valid argument list does not eliminate all risks:** apps can still interpret `-draft.txt` as an option or apply wildcards under their own rules.
- **Environment variables, stdin/stdout/stderr, and exit codes are separate channels** that should not be crammed into one command string.
- **Diagnose using actual `argv` values at the receiving program**, rather than looking at a concatenated text command.

Keeping program, arguments, and environment as separate structures makes scripts readable, resilient to special characters and space-containing paths, and safer across Bash, PowerShell, IDEs, CI/CD, and process orchestrators.
