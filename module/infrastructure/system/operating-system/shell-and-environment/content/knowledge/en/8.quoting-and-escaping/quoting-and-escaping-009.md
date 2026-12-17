# Nested Quoting Across Multiple Parsers

When a command line passes through Bash, `bash -c`, SSH, PowerShell, `cmd /c`, or a CI configuration file, it can be **parsed multiple times** before the final program receives the data. A pair of quotes protecting a string with spaces in the first shell is not guaranteed to protect it in the second shell, because the first shell normally already stripped those quotes.

This lesson belongs to the **Quoting and Characters** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. It focuses on *nested quoting* in command-line environments, controlling variables, quotes, backslashes, and arguments across multiple parsers to make Bash and PowerShell automation **safe and verifiable**. Examples clarify when escaping is needed, when data should pass through parameters, and why concatenating dynamic data into a command string is dangerous.

> Core principle: **If you can pass data as an argument or via stdin, do not turn it into a code string and ask a shell to parse it a second time.**

## 1. How Many Parsers Can a Command Pass Through?

Common layers:

1. **Container format** such as JSON or YAML processes its own escape characters.
2. **Calling shell** (Bash, PowerShell, CMD) expands variables, processes quotes, and builds arguments.
3. **Downstream shell** (such as `bash -c`, `sh -c`, `pwsh -Command`, `cmd /c`, or a remote shell via SSH) parses the **code string** it receives.
4. **Final program** may further parse regex, JSON filters, globs, or a custom language.

```text
Config file / terminal
        │
        ▼
JSON / YAML parser (if any)
        │
        ▼
Caller Bash / PowerShell / CMD
        │
        ├─────────────► Invoke native executable directly
        │                         │
        ▼                         │
bash -c / cmd /c / SSH / pwsh      │
        │                         │
        ▼                         ▼
Child shell splits code into argv ─► Target program
                                  │
                                  ▼
                         Application's own parser
```

**Not every command goes through every layer.** When Bash invokes an executable directly, it ordinarily passes the processed arguments to the process without launching another Bash. However, `bash -c` actively creates a new code-parsing pass.

Quotes are **syntax** of a specific parser. Once a parser uses them to establish argument boundaries, quotes are normally stripped. Therefore, the next parser **does not automatically see quotes that were consumed by the preceding parser**.

## 2. `argv` Arguments vs. a Command String

Suppose you want to print these exact three values:

```text
A B
x*y
literal $HOME
```

In Bash:

```bash
printf '<%s>\n' 'A B' 'x*y' 'literal $HOME'
```

Output:

```text
<A B>
<x*y>
<literal $HOME>
```

The three values are **three data arguments**. `*` is not expanded into filenames; `$HOME` is not replaced with the home directory because they were inside single quotes when Bash **parsed the command line**.

In a native application, we care about:

```text
program = printf
arg[0]  = <%s>\n
arg[1]  = A B
arg[2]  = x*y
arg[3]  = literal $HOME
```

The key difference: **an argument array** already has clear boundaries and needs no second shell parser. **A command string** must be read again by a new parser, where quotes or control characters inside the string can change meaning.

## 3. Bash Quoting Recap

| Written in Bash | Primary Meaning |
| --- | --- |
| Unquoted `$value` | Subject to word splitting and globbing after expansion |
| `'$value'` | Preserves text literally; no variable expansion |
| `"$value"` | Expands variable while keeping value as one argument |
| `'text'"$value"'more'` | Concatenates adjacent segments into one argument |
| `My\ Folder` | Backslash protects space in unquoted context |
| `"$(command)"` | Command substitution still runs inside double quotes |

Example:

```bash
name='An Bình'
printf '%s\n' '$name'
printf '%s\n' "$name"
printf '%s\n' 'Xin chào, '"$name"'!'
```

Output:

```text
$name
An Bình
Xin chào, An Bình!
```

Bash single quotes **cannot nest directly** inside a single-quoted string. To produce the value `O'Brien`:

```bash
printf '%s\n' "O'Brien"
printf '%s\n' 'O'\''Brien'
```

The second approach joins three segments into the same word. This technique is useful for writing **static** commands, not a reason to concatenate untrusted data into shell code.

## 4. Observing Argument Boundaries to Debug

Instead of guessing, use a program that prints argument counts and contents:

```bash
bash -c '
  index=0
  for arg in "$@"; do
    printf "arg[%d]=<%s>\n" "$index" "$arg"
    index=$((index + 1))
  done
' _ 'A B' 'x*y' 'literal $HOME'
```

Output:

```text
arg[0]=<A B>
arg[1]=<x*y>
arg[2]=<literal $HOME>
```

The `bash -c 'script' name arg1 arg2` syntax means:

- `script` is the **code string** parsed by the new Bash.
- The first `name` after the code becomes `$0` inside the new Bash; `_` is commonly used as a dummy name.
- Subsequent parameters become `$1`, `$2`, and `"$@"`.

Using `"$@"` in Bash preserves argument boundaries, including empty arguments. This is an essential tool when crossing multiple layers.

## 5. `bash -c` Creates a New Parsing Pass

Example:

```bash
bash -c 'printf "inner=<%s>\n" "$1"' _ 'A B'
```

**Pass 1 – Outer Bash:** single quotes preserve the code snippet `printf "inner=<%s>\n" "$1"` as **one argument** to `bash -c`; `'A B'` is passed as a separate data argument.

**Pass 2 – Inner Bash:** parses the code snippet, expands `$1` to `A B` inside double quotes, and calls `printf`.

Output:

```text
inner=<A B>
```

If you omit the single quotes around the code part in the outer shell, `$1` could be expanded too early by the outer shell, or inner quotes could be processed incorrectly.

### 5.1. Errors when injecting data into a code string

Suppose data contains a single quote:

```bash
name="O'Brien"

# Do not concatenate input into code syntax like this:
# bash -c "printf '%s\n' '$name'"
```

The outer Bash expands `$name`, and then the child Bash sees an unmatched `'` inside the code string, causing an error. More complex data can introduce **shell injection** risks.

Use **fixed code, data via arguments**:

```bash
name="O'Brien"
bash -c 'printf "name=<%s>\n" "$1"' _ "$name"
```

Output:

```text
name=<O'Brien>
```

The single quote in the name is **data**. The child Bash does not re-parse the contents of `$1` as shell code.

### 5.2. Do not confuse `$0` and `$1`

```bash
first='a b'
second='x*y'

bash -c '
  printf "first=<%s>\n" "$1"
  printf "second=<%s>\n" "$2"
' _ "$first" "$second"
```

`_` holds the `$0` slot, while the data is properly received by `$1` and `$2`. Forgetting the `$0` position shifts parameters off by one from what was intended.

## 6. Three Layers of Bash and the Rapidly Growing Difficulty of Nested Quoting

The following example is only for understanding the mechanism:

```bash
value='a "quoted" value'

bash -c 'bash -c '\''printf "<%s>\n" "$1"'\'' _ "$1"' _ "$value"
```

Expected output:

```text
<a "quoted" value>
```

Each level must preserve enough quotes for the next level:

1. Outer Bash builds the code string for middle Bash and passes `value` as an argument.
2. `'\''` puts a **literal single quote** into the code string intended for middle Bash.
3. Middle Bash parses its code and builds the `bash -c` invocation for the innermost Bash.
4. Innermost Bash prints `$1` as data.

This approach is **hard to maintain**. In real projects, prefer named script files, forwarding arguments with `"$@"`, or stdin instead of nesting multiple `bash -c` layers.

## 7. Choose a Data-Passing Protocol Instead of Code Concatenation

| Invocation | How Does Data Travel? | Remarks |
| --- | --- | --- |
| `bash -c "$code"` with `code` built from input | Parsed as code | Hard to quote, injection risk |
| `bash -c 'code "$1"' _ "$value"` | Positional parameter | Static code, clear data boundary |
| `bash ./job.sh "$value"` | Script file argument | Easy to maintain and test |
| `program -- "$value"` | Direct program argument | No second shell; `--` must be supported by the program |
| `printf '%s\n' "$value" \| program` | Data via stdin | Suitable when the program has a stdin protocol |

**Do not assume `--` works with every executable.** It is simply an end-of-options convention in tools that support it. When a program has its own parser, read its documentation to choose the right data-passing mechanism.

## 8. SSH: Local Shell and Remote Shell

SSH normally adds a parser boundary. When running a remote command, the **local** shell first parses the `ssh` command. SSH then passes the remote command content to the **remote shell** for processing. Paths, environment variables, and quoting rules on the two machines can differ.

Example from local Bash:

```bash
ssh dev@example.org 'printf "remote HOME=%s\n" "$HOME"'
```

- Single quotes make **local Bash** keep `$HOME` literal inside the command string.
- The **remote** shell receives `printf "remote HOME=%s\n" "$HOME"` and expands `$HOME` on the remote machine.
- `dev@example.org` is only an illustrative hostname and account, not an address to connect to while studying.

If you use double quotes at the outer layer:

```bash
ssh dev@example.org "printf 'client HOME=%s\n' '$HOME'"
```

`$HOME` is expanded by **local Bash** before SSH sends the string. The two commands are not equivalent. This pattern is only to distinguish parsers; do not use it with arbitrary values because a single quote inside data can break the remote shell's syntax.

### 8.1. Quoted here-document: sending a static script via stdin

```bash
ssh dev@example.org 'bash -s' <<'REMOTE_SCRIPT'
printf 'Remote HOME=%s\n' "$HOME"
printf 'Literal text=%s\n' '$HOME'
REMOTE_SCRIPT
```

When the here-document delimiter is quoted (`<<'REMOTE_SCRIPT'`), **local Bash does not expand** variables and command substitutions inside the body. Data is sent over stdin to remote Bash; **remote Bash** parses the code.

Condition: the remote machine must have Bash and allow the SSH session. This makes scripts much clearer than many layers of quotes, yet **does not mean dynamic data is safe** if interpolated directly into the script body.

### 8.2. Do not assume SSH preserves argument arrays

```bash
# Do not assume data boundaries are preserved on remote:
# ssh dev@example.org some-tool "$user_value"
```

A remote SSH command is normally represented as a **command string** for the remote shell to process. Local double quotes were already consumed by local Bash; data with spaces or quotes can be handled differently by the remote shell.

If you need to pass arbitrary values over SSH, design a **data** protocol (stdin, transferred file, application API, or a well-defined escaping mechanism for the remote shell), rather than just quoting locally and assuming the remote sees the same syntax.

## 9. Docker: Direct Invocation vs. Running `sh -c` in a Container

Docker clearly shows the boundary between native arguments and a code string requiring a shell:

```bash
# Invoke executable directly inside container:
docker exec demo-container /usr/bin/printf '<%s>\n' 'A B'
```

If `demo-container` has `/usr/bin/printf` and is running, host Bash builds the arguments and Docker forwards them to the executable in the container. This example **does not require a shell inside the container** to re-parse code.

Conversely:

```bash
# Invoke a shell inside container:
docker exec demo-container /bin/sh -c 'printf "<%s>\n" "$1"' _ 'A B'
```

Here:

1. Host Bash parses the `docker exec` command.
2. Docker passes one code argument to `/bin/sh -c` inside the container.
3. `sh` inside the container parses `printf "<%s>\n" "$1"`; `$1` is `A B`.

Verify the actual image: minimal images may not contain `/usr/bin/printf` or `/bin/sh` at the illustrated paths. **Reducing the number of parser layers** by invoking programs directly lowers the chance of data being interpreted as code.

## 10. JSON: JSON Escapes Are Not Bash Escapes

A command string stored in **JSON** must go through a JSON parser **before** the application decides how to execute it.

Illustrative config example:

```json
{
  "command": "bash -c 'printf \"<%s>\\n\" \"$1\"' _ \"A B\""
}
```

Order if the application uses the `command` property to invoke Bash:

1. **JSON parser** turns `\"` into literal double quotes and `\\` into a literal backslash.
2. **Outer Bash** processes the string into arguments for `bash -c`; single quotes preserve the code content.
3. **Inner Bash** parses the code string `printf "<%s>\n" "$1"`, and prints `A B`.

Do not confuse things: **JSON is only a data format**. The application consuming JSON decides whether to invoke a shell. If it calls `exec` directly with arguments, there is no outer Bash; if it uses `sh -c`, another parser exists.

### 10.1. Better design when you control the application reading JSON

Instead of storing a command string:

```json
{
  "program": "/usr/bin/printf",
  "args": ["<%s>\\n", "A B"]
}
```

The application can read `program` and `args`, then use a process-creation API **without a shell**. This keeps data boundaries clean. The field names above are an **illustrative design**, not a mandatory format for any specific product.

**Note:** In JSON, `\\n` becomes the two characters `\` and `n` after the JSON parser runs. Afterward, `printf` can interpret them according to `printf`'s format-string rules. Those are **two independent levels of escape processing**.

## 11. YAML CI: Block Scalars Reduce Errors at the Config Layer

Many CI systems use YAML and allow writing code as a **block scalar**:

```yaml
run: |
  name='A "quoted" value'
  bash -c 'printf "name=<%s>\n" "$1"' _ "$name"
```

Assuming the runner passes the `run` content to **Bash**:

- The YAML parser only handles the block scalar structure; it does not need JSON string escapes.
- The runner's Bash expands `$name` when passing arguments to the child Bash.
- The child Bash receives `$1` and prints the exact value, including double quotes inside the data.

**Block scalars only solve the YAML layer**; they do not eliminate quoting requirements for Bash and `bash -c`. Each CI platform has its own shell-selection rules; never assume the Bash snippet above also runs identically under PowerShell or CMD.

An illustrative **PowerShell** block:

```yaml
run: |
  $name = 'A "quoted" value'
  Write-Output $name
```

Here the shell parser will be PowerShell **only if the runner is configured accordingly**. YAML does not execute commands itself. Some tools also support direct argument arrays or bypass shells altogether; inspect your system's execution interface.

## 12. PowerShell: Quoting Rules Differ from Bash

In PowerShell:

| Example | Behavior |
| --- | --- |
| `'$env:PATH'` | Literal string, no variable expansion |
| `"$env:PATH"` | Expands the value of the environment variable |
| `'I''m here'` | Inner single quote represented by doubling single quotes |
| `"Length=$($name.Length)"` | Contains subexpression `$(...)` |
| `& $exe --name $name` | Invokes executable and passes separate arguments |
| `& "$exe --name $name"` | Usually wrong intent: whole string becomes command name/path |

Example:

```powershell
$name = 'An Bình'

Write-Output '$name'
Write-Output "$name"
Write-Output "Length: $($name.Length)"
```

In PowerShell, the primary escape character in expandable strings is the **backtick**, not the backslash seen in Bash or JSON examples. `\"` should not be assumed as PowerShell's double-quote escape across all cases.

### 12.1. Invoking executables and preserving arguments with arrays

```powershell
$toolExe = 'C:\Tools\reporter.exe'
$name = 'A "quoted" value'
$toolArgs = @('--name', $name, '--mode', 'test')

& $toolExe @toolArgs
```

`&` is the call operator, and `@toolArgs` is array splatting. Data and options remain separate elements; do not join them into one code string to re-evaluate.

**Version limitations:** PowerShell 5.1 and PowerShell 7 differ in how they pass certain arguments (such as embedded double quotes and empty strings) to **native Windows applications**. PowerShell 7.3+ provides `$PSNativeCommandArgumentPassing` to control behavior. When exact precision matters with a native application, test inside the real PowerShell session and Windows environment; do not infer from shell syntax that every executable receives identical characters.

## 13. `pwsh -Command`, `-File`, and a Child PowerShell

`pwsh -Command` asks the **new PowerShell to parse a code snippet**, adding another parser layer.

Example in PowerShell, with `pwsh.exe` present at a verified path:

```powershell
$pwshExe = 'C:\Program Files\PowerShell\7\pwsh.exe'
$childCode = 'Write-Output $env:PATH'

& $pwshExe -NoProfile -Command $childCode
```

`$childCode` is **static code**, not concatenated user input. `$env:PATH` is evaluated by the child PowerShell in its own process environment. The example will not run if `pwsh.exe` is absent.

If the code already resides in a file, prefer **`-File`**:

Illustrative file `C:\Scripts\child.ps1`:

```powershell
param([string] $Name)
Write-Output "Received: $Name"
```

From the PowerShell caller:

```powershell
$name = 'A B'
& $pwshExe -NoProfile -NonInteractive -File 'C:\Scripts\child.ps1' -Name $name
```

A script file's parameter interface is far easier to read than nesting multiple quote layers inside a `-Command` string. When running native programs, you still must understand PowerShell version differences in argv handling as noted in section 12.

## 14. CMD and `cmd /c` Are a Different Quoting Language

In Command Prompt, `&`, `|`, `<`, `>`, `^`, and `%` follow their own rules. Calling `cmd /c` from PowerShell causes code to be parsed **twice by two different languages**.

Example from PowerShell on Windows:

```powershell
& $env:ComSpec /d /c 'echo ready'
& $env:ComSpec /d /c 'echo %TEMP%'
```

At the PowerShell layer, single quotes preserve `echo %TEMP%` literally. At the CMD layer, `%TEMP%` is expanded in the child CMD environment. `$env:ComSpec` normally holds the path to `cmd.exe`; verify it in the actual runtime environment.

### 14.1. Pitfalls to remember when CMD is involved

- `%NAME%` can be expanded while **parsing an entire parenthesized batch block**, before individual statements execute.
- When delayed expansion is enabled, `!NAME!` follows new rules and `!` in data requires care.
- `^` is CMD's escape character in many contexts, yet the required escape layers can shift across `cmd /c`.
- `cmd /c`'s quote-stripping syntax is more complex than a simple `echo` example, especially when executable paths contain spaces.

Do not try to write one "universal string escaper" for CMD, Bash, and PowerShell. For Windows scripts with non-trivial logic, fixed `.cmd`/`.bat` or `.ps1` files receiving data via clear parameters are much easier to maintain than nesting `cmd /c "..."`.

## 15. Dedicated Parsers in `grep`, `find`, and `jq`

Not every parser is a shell. After Bash builds the arguments, the target program can continue interpreting **its own language** such as regex, globs, or JSON filters.

### 15.1. `grep`: Bash quoting does not turn regex into literal

Suppose you need to match the exact string `a.*b` in a file, not treating `.*` as regex.

```bash
pattern='a.*b'
file='./sample.txt'

grep -F -- "$pattern" "$file"
```

- `"$pattern"` ensures Bash passes the pattern as **one argument** without word splitting or globbing.
- `-F` tells `grep` to use **fixed strings**, so `.` and `*` are treated as literal data characters.
- `--` prevents a pattern starting with a hyphen from being mistaken for an option, on tools supporting that convention.

If you only write `grep "$pattern" "$file"`, Bash quotes correctly yet **grep still interprets the pattern as regex**. Those are two distinct processing layers.

### 15.2. `find`: who expands the glob?

```bash
find . -name '*.log' -print
```

Single quotes protect `*.log` from being expanded by Bash against files in the current directory. `find` itself receives and processes the pattern according to its rules.

If you write unquoted `find . -name *.log`, Bash can expand `*.log` before `find` sees it, changing the argument count or yielding unexpected results.

### 15.3. `jq`: data parameters instead of concatenating into filter code

With `jq` installed:

```bash
message='A "quoted" value'

jq -n --arg message "$message" '{message: $message}'
```

At the **Bash layer**, the filter `'{message: $message}'` is kept intact inside single quotes. `--arg message "$message"` passes the expanded Bash variable value as a data argument.

At the **jq layer**, `$message` is a **jq variable** supplied by `--arg`, not a Bash variable. Double quotes inside the value are escaped by jq into valid JSON syntax.

Lesson: **pass values through the target program's parameter interface** whenever available. Do not concatenate arbitrary data into filter expressions for the program's parser to read as code.

## 16. Shell Injection: When Data Is Parsed as Code

A shell injection vulnerability typically occurs when **untrusted data** is placed inside **a code string** about to be evaluated by a shell. Even if the outer Bash used quotes, the child shell can re-read special characters inside the data as new syntax.

Pattern to avoid:

```bash
# Not recommended: data appears inside a code string that gets re-parsed.
# user_input='...'
# bash -c "some-tool --name '$user_input'"
```

A single quote in `O'Brien` is enough to break that concatenation syntactically. Malicious input containing shell control characters can cause unintended execution.

Switch to **fixed code + arguments**:

```bash
user_input="O'Brien"
bash -c 'some-tool --name "$1"' _ "$user_input"
```

`some-tool` is an illustrative tool name; do not run the example if it does not exist. If no child Bash is needed, the simpler form is:

```bash
some-tool --name "$user_input"
```

Passing parameters does not mean data needs zero validation: `some-tool` itself might interpret its own language or have dangerous options. Validate inputs against **the target program's own contract**.

### 16.1. Approaches to avoid

- Bash `eval` or PowerShell `Invoke-Expression` are **not** required tools to pass arguments containing spaces; they turn strings into code.
- Replacing every space with `\ ` fails to handle quotes, newlines, `$`, globs, and downstream parsers.
- Wrapping everything in one pair of double quotes `"program --option value"` usually makes the shell treat the entire string as **one word**, not splitting it into executable plus multiple arguments.
- A "shell escape" function written for Bash **is not automatically valid** for PowerShell, CMD, JSON, SQL, regex, or a remote SSH shell.
- Base64-encoding data can help transport, yet **does not prevent injection** if after decoding the data is concatenated into code to run.

## 17. Debugging Layer by Layer Using Actual Output

When a multi-layered command fails, check in order:

1. **List the parsers:** JSON/YAML, calling shell, child shell, remote shell, and application parser.
2. **Separate code from data:** which variables hold content that may contain quotes or control characters?
3. **Inspect output after each parser:** what code string is passed, and how many arguments does the target program receive?
4. **Use argument-printing tests** instead of commands that modify data.
5. **Test boundary inputs:** empty strings, spaces, `'` and `"`, `$`, `*`, newlines, and `\`.
6. **Check stderr and exit codes** when commands fail; do not check only stdout.
7. **Reduce layer count** whenever possible by using static scripts or direct argument-passing APIs.

In Bash:

```bash
bash -c '
  printf "argc=%d\n" "$#"
  printf "arg=<%s>\n" "$@"
' _ 'A B' '' 'x*y'
```

Expected output:

```text
argc=3
arg=<A B>
arg=<>
arg=<x*y>
```

Crucially, **an empty argument is still an argument**. If the program receives two arguments instead of three, some quoting layer likely lost boundaries or dropped the empty string.

### 17.1. PowerShell: use a scriptblock or loop to inspect values

Example without calling external tools:

```powershell
$values = @('A B', '', 'x*y', 'literal $HOME')

foreach ($value in $values) {
    Write-Output ("arg=<{0}> length={1}" -f $value, $value.Length)
}
```

This only inspects values **inside PowerShell**. It does not prove a native Windows application will receive identical characters after argv marshaling, especially under PowerShell 5.1. For that class of bug, test with an executable built to print its received arguments in the target session.

### 17.2. Avoid exposing secrets while debugging

Bash's `set -x` mode and verbose runner logging can print **variables after expansion**, including tokens or passwords. Do not enable them on jobs with secrets unless you understand the risk. Use test values and log only argument counts/types when needed.

## 18. Multi-Parser Comparison Table

| Boundary | Which Parsers Appear? | Preferred Pattern |
| --- | --- | --- |
| Bash → executable | Bash, usually no extra shell | `program "$value"`, array `"${args[@]}"` |
| Bash → `bash -c` | Outer Bash then inner Bash | Static code, data via `$1` and `"$@"` |
| Bash → SSH command | Local Bash then remote shell | Static script via stdin or explicit data protocol |
| Bash → Docker exec native | Host Bash, executable in container | Pass executable and individual argv |
| Bash → Docker exec `sh -c` | Host Bash and `sh` in container | Static code + positional parameters |
| JSON → application → shell | JSON and whichever parsers app chooses | Separate program + args if possible |
| YAML CI → shell | YAML then runner shell | Block scalar and explicitly configured shell |
| PowerShell → native | PowerShell building process arguments | `& $exe @args`, test target version |
| PowerShell → `pwsh -Command` | Caller PowerShell and child PowerShell | Static code, prefer `-File` for parameterized scripts |
| PowerShell → `cmd /c` | PowerShell and CMD | Minimize `/c` strings; use fixed commands/scripts |
| Bash → `grep` / `find` / `jq` | Bash then program's own parser | `-F`, quoted patterns, `--arg` instead of code concatenation |

**Note:** the table lists **parsers that may participate**; it does not claim every corresponding tool handles input identically across OSes or versions.

## 19. Practice Exercises and Answers

### Exercise A — At which layer is the variable expanded?

```bash
local_home='/tmp/local-home'
bash -c 'printf "inner=<%s>\n" "$1"' _ "$local_home"
```

**Answer:** Outer Bash expands `$local_home` into a data argument; inner Bash expands `$1`. Output is `inner=</tmp/local-home>`. No `export` is needed because data does not travel through environment variables.

### Exercise B — Preserving values with single quotes

```bash
name="O'Brien"
bash -c 'printf "name=<%s>\n" "$1"' _ "$name"
```

**Answer:** `name=<O'Brien>`. Inner Bash receives the data via `$1`; the `'` inside the name is not re-interpreted as syntax.

### Exercise C — Distinguishing direct Docker exec vs. via shell

```bash
docker exec demo-container /usr/bin/printf '%s\n' 'A B'
docker exec demo-container /bin/sh -c 'printf "%s\n" "$1"' _ 'A B'
```

**Answer:** the second command invokes `/bin/sh -c` and adds a new parser layer in the container; the first attempts to invoke the executable directly. Both work only if the container, paths, and respective programs exist.

### Exercise D — `$` in PowerShell

```powershell
$name = 'An Bình'
Write-Output '$name'
Write-Output "$name"
```

**Answer:** the first line prints literal `$name`, the second prints `An Bình`. This is a **PowerShell** rule, not proof that all PowerShell escaping rules match Bash.

### Exercise E — Does JSON execute commands itself?

```json
{
  "command": "bash -c 'printf \"<%s>\\n\" \"$1\"' _ \"A B\""
}
```

**Answer:** no. JSON only holds data. Only if an application reads `command` and asks Bash to parse it do outer Bash and inner Bash come into play. If the application uses an argv API or ignores the field, the flow differs.

### Exercise F — Regex or literal string?

```bash
pattern='a.*b'
grep -F -- "$pattern" ./sample.txt
```

**Answer:** Bash preserves one argument containing `a.*b`, while `-F` tells `grep` to treat `.` and `*` as **literal text**, not regex.

### Exercise G — Choosing which parser expands `HOME` over SSH

```bash
ssh dev@example.org 'printf "%s\n" "$HOME"'
```

**Answer:** Local Bash preserves `$HOME` literally in the command string; the remote shell expands it. Do not run the example without an authorized remote machine.

## 20. Self-Check Questions

1. **Why do quotes in the outer shell not guarantee safety in the inner shell?** Quotes are normally consumed and stripped by the outer shell before the inner shell receives the code string.
2. **What does `_` do in `bash -c 'script' _ data`?** Holds the `$0` slot so `data` becomes `$1`.
3. **What does `"$@"` do in Bash?** Preserves the boundary of each argument, including empty strings.
4. **With `ssh host 'echo "$HOME"'`, where is `HOME` expanded?** Normally in the remote shell.
5. **Does `docker exec` always run through `sh -c`?** No, only when you specify a shell or the program invokes a shell itself.
6. **Is JSON's `\"` the same as Bash's `\"`?** No; different parsers process them at different stages.
7. **Does a YAML block scalar eliminate the shell parser?** No, it only helps represent text cleanly in YAML.
8. **Which quotes does PowerShell use to avoid expanding variables?** Single quotes in ordinary strings.
9. **What does `& $exe @args` help with?** Specifies the executable and passes separate argument values in PowerShell.
10. **Why does `cmd /c` add quoting traps?** CMD has its own percent expansion, carets, delayed expansion, and control character rules.
11. **Why does `grep -F -- "$pattern"` have two layers of protection?** Bash preserves argument boundaries; `grep -F` avoids regex interpretation.
12. **Does Base64 prevent shell injection by itself?** No, if after decoding the data is concatenated back into code.
13. **When should you use `-File` instead of `-Command`?** When the code is already known ahead of time and only needs dynamic parameters.
14. **How do you verify quoting is correct?** Inspect actually received arguments, test edge cases, and check stderr and exit codes.
15. **Should `set -x` be enabled in CI jobs containing secrets?** No, because it can write sensitive values to logs.

## 21. Pre-Automation Checklist

- [ ] Have all parsers been listed in processing order, including JSON/YAML and application parsers?
- [ ] Have **static code** and **user data** been cleanly separated?
- [ ] Can a layer of `bash -c`, `pwsh -Command`, or `cmd /c` be eliminated?
- [ ] If `bash -c` is unavoidable, is data passed through `$1`/`"$@"` instead of concatenated into code?
- [ ] With SSH, is it clear whether variables expand locally or remotely?
- [ ] Has the CI runner's actual shell been verified before using Bash/PowerShell syntax?
- [ ] Has data been tested with spaces, empty strings, single/double quotes, `$`, `*`, and `\`?
- [ ] Have `eval`/`Invoke-Expression` been avoided as shortcuts for concatenating commands?
- [ ] Have argument arrays, errors, and exit codes been checked in the target environment?
- [ ] Has debug logging been confirmed not to expose tokens or sensitive variables?

**Remember:** when crossing multiple parsers, **each parser consumes its own quoting syntax**, so a quote protecting an outer layer does not automatically remain active in an inner layer. Using **fixed code with data passed via arguments or stdin**, observing actual argv, avoiding concatenating data into code, and minimizing how many times a string is re-parsed will make Bash, PowerShell, SSH, and CI scripts safer and far more predictable.
