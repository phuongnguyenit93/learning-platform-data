# Restricting eval and String-Based Execution Mechanisms

> **Chapter:** Security  
> **Module:** OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT — Mastering the command-line environment via shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes; practicing scripting, process control, PATH configuration, and distinguishing Bash from PowerShell for safe, verifiable automation.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **data strings**, **command arguments**, **shell source code**, and **command lines interpreted by a parser**.
2. Explain why `eval` introduces the risk of **re-interpreting data as code**, even when the author quoted variables during the first pass.
3. Identify similar risky surfaces: `sh -c`, `bash -c`, PowerShell `Invoke-Expression`, `ScriptBlock::Create()`, Python `subprocess(..., shell=True)`, Node.js `exec()`, and `spawn(..., {shell: true})`.
4. Choose safer alternatives: **argv arrays**, specific executables, `case`/allowlists, structured data, data parsers, and standard APIs.
5. Understand why **quoting a string** does not automatically make that string safe when parsed **a second time**.
6. Design trust boundaries when data comes from environment variables, configuration files, CI parameters, filenames, APIs, networks, or user input.
7. Handle differences among POSIX sh, Bash, PowerShell, Python, Node.js, and Java without confusing their execution mechanics.
8. Protect sensitive information from `set -x`, command history, process arguments, and logs.
9. Test inputs containing spaces, quotes, `;`, `$()`, and special characters **using harmless examples**.
10. Establish strict policies for rare cases where dynamic code must actually run: trusted sources, execution boundaries, least privilege, and change control.

**Scope:** This lesson focuses on **preventing command/code injection in automation**, and does not provide destructive commands, secret-stealing techniques, or control-bypass methods. Labs print dummy strings only and do not touch real data. "Avoid eval" is a design priority, not a claim that every `eval` statement is wrong in every context.

## 2. A String Can Be Data or Code — Never Mix the Two Roles

Consider a value from a user:

~~~text
Bao cao thang 12; printf SECOND
~~~

Depending on the path it takes, it can be processed in two completely different ways:

~~~text
        String received from outside
                    |
          +---------+----------+
          |                    |
          v                    v
         DATA                 CODE
          |                    |
     printf '%s' "$x"      eval "$x"
          |                    |
     one text value       shell re-parses it
          |                    |
          v                    v
   Does not run ';'       ';', '$()', '|', '>' can
                          become executable syntax
~~~

In the first case, semicolons, quotes, or spaces are only **data characters** because the shell finalized command structure before expanding variables. In the second case, `eval` instructs the parser to **re-examine the resulting string as source code**, giving those characters a chance to become operators.

### 2.1. Shells Execute Based on Structure, Not on How "Benign" Text Looks

The following two statements mean very different things:

~~~sh
value='hello; printf SECOND'
printf '%s\n' "$value"

# DO NOT use with untrusted input:
# eval "$value"
~~~

`printf` does not re-parse `;` in `value`. Conversely, `eval` can treat that string as a program consisting of multiple commands. The fact that characters look "harmless" in a demo proves nothing about safety with real input.

### 2.2. Four Boundaries Commonly Conflated

| Concept | What is the data treated as? | Question to ask |
|---|---|---|
| **Text value** | Sequence of bytes/characters | Does it ever need to be parsed as code? |
| **argv** | Separated list of arguments | How does the target program interpret each argument? |
| **Shell command source** | Full syntax for a parser to process | Who controls the entire source content? |
| **Config/data format** | JSON, YAML, key=value, CSV... | Does the data parser execute code or templates? |

An API accepting an **argv list** avoids unintended shell tokenization/expansion, yet does not automatically make every program safe: for instance, the target program might still accept an option with dangerous side effects. **Selecting allowed executables, privileges, and valid arguments** is a separate layer of protection.

### 2.3. "Internal-Looking" Sources Can Still Be Untrusted

Dangerous data can arrive from:

- Filenames or directories created by others.
- Git branches, tag names, commit messages, artifact names, and CI job parameters.
- Terminal input lines, `.env` files, or configs downloaded over a network.
- Environment variables supplied by a runner or parent process.
- Output from another tool, or JSON received from an API.
- Database records, webhooks, or template-generated text.

**Trust is determined by source control and verification processes**, not by whether text sits inside the same repository or host.

## 3. What Does `eval` in POSIX Shell Actually Do?

### 3.1. Operation Definition

`eval` is a POSIX shell special builtin: it takes its arguments, joins them into the text of a command, and instructs the shell to parse and execute that text **in the current shell environment**.

~~~sh
name=sample
eval 'printf "value=%s\n" "$name"'
~~~

The example above uses a **static, trusted** source string, so it prints the variable's value. Yet it offers no meaningful advantage over:

~~~sh
printf 'value=%s\n' "$name"
~~~

Every use of `eval` must answer: **Why can't this requirement be expressed with fixed shell syntax and data passed via arguments?**

### 3.2. Two Parsing Passes Cause Non-Intuitive Bugs

Visualize:

~~~text
Script source           -> shell parse pass 1
Command argument        -> variable expansion; produces text
eval receives text      -> shell parse pass 2
Effects                 -> redirection, command substitution, pipes...
~~~

A string properly quoted in pass 1 can still contain operators that take effect in **pass 2**. Quoting preserves argument boundaries for the current pass; it **does not grant permanent immunity from re-parsing**.

### 3.3. `eval` Runs in the Current Shell

Unlike an independent executable running in a child process, `eval` can mutate the calling shell:

- Assign variables or change shell options.
- Change the current working directory.
- Set traps, aliases, or functions depending on the shell.
- Create files, write output, and invoke external processes.
- Affect subsequent code running in the script after `eval`.

Placing `eval` in a subshell `(...)` can limit **some parent-shell state changes**, yet it **does not** block side effects to the filesystem, network, or process account.

### 3.4. Never Mix `eval` with Unverified Data

~~~sh
# UNSAFE PATTERN — read only, never put into projects:
# user_input=$(read_from_request)
# eval "process_report $user_input"
~~~

Along this path, user input can introduce new syntax in the second parse pass. The fix is not adding quotes around `$user_input` in pass 1, but **eliminating the second parse pass**:

~~~sh
# process_report is a pre-defined command/function.
# Pass text as a single argument:
process_report "$user_input"
~~~

## 4. Why Doesn't Adding Quotes Cure `eval` Bugs?

### 4.1. Quoting Protects the Current Parse Pass

Example in POSIX shell:

~~~sh
payload='hello; printf OTHER'
printf 'input=[%s]\n' "$payload"
~~~

The output is just one line:

~~~text
input=[hello; printf OTHER]
~~~

No `printf OTHER` executes: the `;` comes from expanding `$payload` and **is not treated as a command separator by the current statement's parser**.

### 4.2. `eval` Destroys That Boundary with a New Parse Pass

By contrast, the following code is an **intentional example for lab observation only**, never for handling external input:

~~~sh
payload='hello; printf OTHER'
eval "printf 'first=%s\n' $payload"
~~~

The `eval` pass can assemble two commands:

~~~text
printf 'first=%s\n' hello
printf OTHER
~~~

Output from **the second command** therefore appears, even though `payload` started out strictly as data. Both commands here merely print harmless markers to demonstrate **crossing a trust boundary**.

### 4.3. Even `eval "$data"` Does Not Mean Safe

~~~sh
input='printf "LAB MARKER\n"'
# DO NOT feed user strings here:
# eval "$input"
~~~

`eval "$input"` still means **execute the input's contents as shell source**. The quotes only prevent word splitting and globbing when passing the argument to `eval`; they do not disable `eval`'s re-parsing.

### 4.4. Manual Escaping Is Not the Default Strategy

Inserting `\`, `'`, or `"` to "filter dangerous characters" is frequently incomplete because shells have many expansions and contexts:

- Single and double quotes follow different rules.
- Command substitutions `$(...)`, arithmetic expansions, and parameter expansions.
- Here-documents, redirections, comments, newlines, and shell metacharacters.
- Locales, unusual byte sequences, newlines in data, and multiple shell/runner layers.
- Subsequent decoding or parsing passes in wrappers, SSH, CI, or target programs.

The sustainable approach is **avoiding embedding data into shell source**. When text must cross multiple layers, use **separate arguments/standard input** instead of trying to build a "string escaped for every shell".

### 4.5. Do Not Confuse Script Quoting with Target CLI Quoting

When running:

~~~sh
tool --label "$label"
~~~

The shell preserves argument boundaries safely at its layer. However, the tool still decides how to interpret `label` under its own format, and `--label` must be a supported option. If `label` can act as an option or a command string in an **internal tool language**, validation against the tool's contract is still required.

## 5. String Execution Paths with Equivalent Risk

`eval` is not the only mechanism that executes dynamically constructed text. The core risk is **turning an untrusted string into source code for a parser**.

| Platform | Mechanism | What to understand? |
|---|---|---|
| POSIX sh | `eval "..."` | Parses and runs shell source in the current shell. |
| POSIX sh | `sh -c "..."` | Parses shell source in a child shell process. |
| Bash | `bash -c "..."` | Parses Bash source; adds Bash-specific grammar/expansions. |
| PowerShell | `Invoke-Expression $text` | Parses and executes PowerShell code from text. |
| PowerShell/.NET | `[scriptblock]::Create($text)` then invoke | Builds a dynamic PowerShell code block; still requires source control. |
| Python | `subprocess.run(command, shell=True)` | Uses a shell to process a command string, OS-dependent. |
| Node.js | `child_process.exec(command)` | Runs string through a shell; callback usually buffers output. |
| Node.js | `spawn(command, args, { shell: true })` | Runs through a shell; argument boundaries depend on the shell. |
| Java | `ProcessBuilder("sh", "-c", command)` | Explicitly asks a shell to parse the command string. |
| CI/system automation | Dynamic `run:` script / `-Command` | Text can become a script parsed by the runner/interpreter. |

These APIs are not identical in grammar, platform, or lifecycle. The **common point to guard** is the path carrying data into code. Never conclude that every API accepting a `String` automatically invokes a shell.

### 5.1. A Correct Example Using `sh -c`

When forced to use a shell to run **static** logic, pass data via positional arguments:

~~~sh
value='Bao cao; $(printf NOT_EXECUTED)'
sh -c 'printf "value=[%s]\n" "$1"' safe-shell "$value"
~~~

In `sh -c`, the first argument after the script string becomes `$0` (here `safe-shell`); `$1` receives the exact text `$value`. Because the script source is a **fixed literal**, `$(...)` inside `value` **is not re-parsed**. The output is a single line with the intact text, with no unintended command substitution.

### 5.2. Wrong When Injecting Data into `-c`

~~~sh
# WRONG PATTERN — never inject data into source:
# sh -c "printf '%s\n' $value"
~~~

The `-c` snippet receives text already expanded by the parent shell, so the child shell parses the data text as well. Nesting two shells makes quoting even harder to reason about.

### 5.3. `sh -c` Is Not Always Needed

If the goal is simply calling an executable with arguments:

~~~sh
tool --output "$output_path" --name "$name"
~~~

then invoking directly is usually clearer than `sh -c`. When Java/Python/Node applications call a tool, build an **argv list** to avoid an intermediate shell; a shell should appear only when pipelines, globs, redirections, or shell functions are **genuinely needed** and the entire source code is under control.

### 5.4. A Child Shell Is Not a Sandbox

`sh -c` creates an additional process, yet that process typically inherits the same filesystem/network/credential permissions as the parent (unless isolated separately). Do not believe switching from `eval` to `sh -c` **automatically blocks dangerous effects** if the source string still contains untrusted input.

## 6. Primary Replacement Strategy: Fix the Command and Pass `argv`

### 6.1. Simple Rule

> **The command is code decided by the developer; input variables are data passed via arguments.**

~~~sh
#!/bin/sh
name=$1
printf 'name=%s\n' "$name"
~~~

If filenames need to be passed:

~~~sh
# Syntax example with an actually verified tool:
some_tool --input "$input_file" --output "$output_file"
~~~

Quotes keep spaces as one argument. `--input` and `--output` are **hypothetical** options of an illustrative tool; never paste and run without knowing the contract.

### 6.2. Arguments Starting with a Hyphen Still Need Attention

If a user supplies a file named `-report.txt`, a tool may treat it as an option. Many commands support `--` to end options:

~~~sh
grep -F -- "$pattern" "$file"
~~~

However, not every executable supports `--`. Check the tool's documentation; for filenames, use a valid path or `./-report.txt` when appropriate to avoid flag confusion.

### 6.3. Never Turn an Argument List into a Single Command String

Risky pattern:

~~~sh
# BAD: mixes code with data and relies on eval to recover spaces:
# line="tool --name $name --out $path"
# eval "$line"
~~~

POSIX approach without arrays when argument counts are simple:

~~~sh
set -- --name "$name" --out "$path"
# tool "$@"   # Once the real tool is verified.
printf 'arg-count=%s\n' "$#"
~~~

`"$@"` preserves argument boundaries. `set --` replaces positional parameters in the current shell; if only a temporary scope is needed, place it in a subshell or function so the caller's parameters remain untouched.

## 7. Replace `eval` with an Allowlist of Permitted Commands

### 7.1. Never Build Command Names Arbitrarily from User Input

~~~sh
# WRONG PATTERN: user decides the operation
# eval "$operation \$argument"
~~~

If choosing among a few operations, use `case`:

~~~sh
#!/bin/sh
operation=$1
value=$2

case "$operation" in
    show)
        printf 'value=[%s]\n' "$value"
        ;;
    length)
        count=$(printf '%s' "$value" | wc -c)
        printf 'bytes=%s\n' "$count"
        ;;
    *)
        printf 'unknown operation\n' >&2
        exit 2
        ;;
esac
~~~

The caller can only choose `show` or `length`. `value` is handled as text, never becoming source. `wc -c` counts bytes, not Unicode characters.

### 7.2. Choosing an Allowed Command Is Not Enough if Options Are Arbitrary

If an executable has both read and write modes, letting callers pick arbitrary flags can still cause unintended effects. Proper design includes **fixed executables, operation allowlists, schema-validated parameters, locked sensitive flags, least privilege, and postcondition checks**.

### 7.3. `case` Matches Data Without Executing Data

~~~sh
case "$mode" in
    dev|test) printf 'nonproduction\n' ;;
    prod)     printf 'production\n' ;;
    *)        printf 'invalid mode\n' >&2; exit 2 ;;
esac
~~~

Patterns are **literals in trusted source**; `$mode` is merely text to match against. `;` or `$(...)` inside `mode` does not spawn commands.

### 7.4. Never Use a Substring "Whitelist"

A check like "accept if the string contains `list`" does not guarantee the entire command string is an approved command. Instead, parse **an independent enum**, compare exact names, and never accept a general command string.

## 8. Use Data Structures Instead of Dynamic Code

### 8.1. Bash Arrays Preserve Argument Boundaries

When Bash is chosen:

~~~bash
#!/usr/bin/env bash
name='file name; $(printf NOT_EXECUTED)'
args=(--label "$name" --format json)
for arg in "${args[@]}"; do
    printf 'arg=[%s]\n' "$arg"
done
~~~

Each element is a separate argument; `"${args[@]}"` never asks to re-parse data as shell source.

### 8.2. POSIX `sh` Uses Positional Parameters

~~~sh
(
    label='Gia tri co dau ; va khoang trang'
    set -- --label "$label" --format json
    for arg do
        printf 'arg=[%s]\n' "$arg"
    done
)
~~~

`set --` is POSIX; place it in a subshell to avoid modifying the calling shell's positional parameters.

### 8.3. Look Up Configuration via Tables Instead of `eval`

Instead of `eval "result=\$CONFIG_$name"`:

~~~sh
case "$name" in
    timeout) result=$timeout_value ;;
    retries) result=$retries_value ;;
    *) printf 'unknown config key\n' >&2; exit 2 ;;
esac
~~~

If many keys need dynamic lookup, choose a dictionary/map in Bash, Python, JavaScript, Java, or PowerShell.

### 8.4. Bash Indirect Expansion Still Requires Name Control

`D@@!name}` and `declare -n` do not directly execute strings like `eval`, yet they can read/write the wrong variables if the key is user-controlled. Allow only identifiers in an **allowlist**, never exposing access to variables holding secrets or uncontrolled array/index references.

### 8.5. `printf -v` in Bash Solves a Narrow Case

~~~bash
key='app_label'
value='Van ban ; khong thuc thi'
case "$key" in
    app_label|app_mode) printf -v "$key" '%s' "$value" ;;
    *) printf 'invalid key\n' >&2; exit 2 ;;
esac
printf 'app_label=[%s]\n' "$app_label"
~~~

`printf -v` is a Bash feature, not POSIX. Do not let unverified input pick arbitrary target variables; maintain an allowlist and control scope.

## 9. Input Validation by Business Semantics

### 9.1. Check Type, Range, and Contract

If `mode` accepts only `dev`, `test`, `prod`, use an enum. If `timeout` is numeric, verify **integer and range**. If accepting a path, verify path/permissions in the filesystem context. Do not merely forbid `;`.

### 9.2. Character Blacklists Are Not a Primary Strategy

Shell syntax also includes newlines, `&&`, `||`, `$()`, backticks, and redirections. A blacklist is hard to make complete and breaks valid characters in text/filenames. The proper method is **keeping data out of parsed source positions**.

### 9.3. Resource Limits

Even without injection, oversized inputs, huge lists, or unusual filenames can trigger `ARG_MAX` errors (OS-dependent), memory pressure, or log saturation. Set appropriate byte/count bounds, timeouts, and output limits.

### 9.4. Path Validation Is More Than Stripping ".."

Symlinks, canonicalization, mount points, permissions, and races between check and use (TOCTOU) all matter. Use platform-appropriate filesystem APIs and restrict operations to allowed directories.

### 9.5. Never Load Config Data as Shell Source

If a config file contains `mode=test` and `timeout=15`, use a key–value or JSON/YAML parser with a **schema**. Never run `eval`/`source`/`. config` on an untrusted file: sourcing a file into a shell is **code execution**, not pure data loading.

## 10. PowerShell: `Invoke-Expression` and `ScriptBlock::Create`

### 10.1. `Invoke-Expression` Is a String-Execution Boundary

PowerShell has `Invoke-Expression` (alias `iex`): it takes a string and interprets it as PowerShell commands.

~~~powershell
$label = 'Bao cao; Write-Output OTHER'

# Safe: prints value as data.
Write-Output $label

# DO NOT do this with untrusted data:
# Invoke-Expression "Write-Output $label"
~~~

PowerShell also has many meaningful tokens (`;`, `|`, `$()`, expandable strings, script blocks, splatting). A string supplied by a request does not become trusted merely because it lives in a PowerShell variable.

### 10.2. Call Operator `&` Does Not Parse a Whole String as a Command Line

In PowerShell:

~~~powershell
$executable = 'git'
$arguments = @('--version')
& $executable @arguments
~~~

`&` invokes the selected executable/command, and `@arguments` splats the argument list. Do not manually construct `$command = "git --version"` and pass it to `Invoke-Expression $command`.

**Note:** When `$executable` is determined by arbitrary input, you still risk running the wrong tool. Allowlist executables and options, and control `PATH` and executable paths.

### 10.3. Dynamic Script Blocks Are Also Code

~~~powershell
# NEVER accept script source from requests:
# $block = [scriptblock]::Create($untrustedText)
# & $block
~~~

`[scriptblock]::Create()` parses a string into a PowerShell script block. It is **not a JSON/data parser**. If code source originates externally, invoking the block carries code injection risk; even creating the script block applies PowerShell grammar rather than turning text into safe data.

### 10.4. Fixed Script Blocks with Parameters Are a Good Approach

~~~powershell
$display = {
    param([string]$Message)
    Write-Output "message=[$Message]"
}

$data = 'hello; Write-Output NOT_EXECUTED'
& $display -Message $data
~~~

Here the code block is **written statically** in source, while `$data` is bound to a parameter. `;` remains purely string content.

### 10.5. Never Use `Invoke-Expression` to "Expand Variables in Text"

For example, substituting `{name}` in an email template does not require evaluating PowerShell expressions. Use the `-f` format operator, `-replace` carefully regarding regex/replacement semantics, or a template engine **that does not evaluate code**. If a template engine supports arbitrary expressions, treat it as a separate execution boundary.

### 10.6. Environment Variables and PowerShell Providers Do Not Replace Validation

`$env:APP_MODE` may be supplied by a parent. If you only need to check:

~~~powershell
switch ($env:APP_MODE) {
    'dev'  { 'development' }
    'test' { 'testing' }
    'prod' { 'production' }
    default { throw 'APP_MODE is not allowed' }
}
~~~

there is no reason to use `Invoke-Expression`. Running PowerShell scripts with `-NoProfile` reduces profile dependencies, yet **does not isolate privileges/filesystem/network** and does not validate input safety.

### 10.7. PowerShell and POSIX Differ

PowerShell has its own object pipeline, parser, and native argument passing, differing notably between Windows PowerShell 5.1 and PowerShell 7+. Do not port `sh` quoting to `pwsh` expecting it to work. Use **structured arguments and typed cmdlet parameters**, and check `$LASTEXITCODE` immediately after native commands when numeric exit codes are needed.

## 11. Python `subprocess`: Avoid `shell=True` When Unneeded

### 11.1. Risky Pattern

~~~python
import subprocess

user_value = "Bao cao; printf OTHER"
# DO NOT DO THIS:
# subprocess.run("printf %s " + user_value, shell=True)
~~~

With `shell=True`, Python asks a platform shell to interpret the command string. Directly concatenated user strings can become shell syntax.

### 11.2. Good Pattern: Executable and `argv` List

~~~python
import subprocess
import sys

value = "Bao cao; $(printf NOT_EXECUTED)"
program = (
    "import sys; "
    "print('argument=[' + sys.argv[1] + ']')"
)

result = subprocess.run(
    [sys.executable, "-c", program, value],
    shell=False,
    capture_output=True,
    text=True,
    encoding="utf-8",
    timeout=5,
    check=False,
)
print(result.stdout.strip())
print("exit:", result.returncode)
~~~

Expected output:

~~~text
argument=[Bao cao; $(printf NOT_EXECUTED)]
exit: 0
~~~

`sys.executable` selects the child Python interpreter, `program` is static code controlled by the author, and `value` is a separate argument. `$(...)` is not parsed by a shell; `shell=False` also avoids treating the string as a shell command line.

### 11.3. Do Not Equate `-c` with Fixed Code to `-c` with Dynamic Code

In the example above, `-c` still executes Python code, yet it is **static code written in the test**, not source supplied by a request. If you build `program = "print(" + user_value + ")"`, you move input into Python source and reintroduce **code injection** — even without a shell.

### 11.4. Calling `subprocess` with a String Is Not Always `shell=True`

In Python, `subprocess.run("tool --flag", shell=False)` is not treated as a shell command string on all OSes. On POSIX, a string is normally treated as the **executable name** rather than split into an argument list by shell syntax; on Windows, command-line construction follows separate rules. For clarity and cross-platform behavior, prefer a **list of arguments**.

### 11.5. Pass Large Data via `stdin` Instead of Inserting into Commands

~~~python
result = subprocess.run(
    [sys.executable, "-c",
     "import sys; print(len(sys.stdin.buffer.read()))"],
    input=b"ABC" * 1000,
    capture_output=True,
    timeout=5,
    check=False,
)
print(result.stdout.decode("ascii").strip())
~~~

Output:

~~~text
3000
~~~

Data goes through **stdin**, avoiding shell source or process `argv`; suitable for large or binary payloads, though input/output caps, timeouts, and trusted executable selection are still needed.

### 11.6. Do Not Rely on Manual Quoting with `shlex.quote` Across All OSes

`shlex.quote()` helps in specific situations where you need **one token in POSIX shell syntax**, yet it does not make assembling whole shell commands safe across all environments, does not apply to CMD/PowerShell parsers, and does not replace `shell=False` + an `argv` list. When given a choice, **avoid needing shell quoting in the first place**.

## 12. Node.js: `exec` vs. `spawn`/`execFile`

### 12.1. `exec` Takes a Source String for a Shell

In Node.js, `child_process.exec(command, callback)` runs a command string via a shell per configuration/platform. Risky example:

~~~javascript
const { exec } = require("node:child_process");
const label = "Bao cao; printf OTHER";

// NEVER take label from a user and concatenate it into shell source:
// exec("printf '%s\\n' " + label, callback);
~~~

Beyond code injection, callback-based `exec` has `maxBuffer` and normally buffers output in memory. That is a separate resource concern, not a replacement for shell-parsing risk.

### 12.2. `spawn` with `shell:false` Preserves `argv`

~~~javascript
const { spawn } = require("node:child_process");

const value = "Bao cao; $(printf NOT_EXECUTED)";
const source = "console.log('value=[' + process.argv[1] + ']')";

const child = spawn(process.execPath, ["-e", source, value], {
  shell: false,
  stdio: ["ignore", "pipe", "pipe"]
});

child.stdout.on("data", chunk => process.stdout.write(chunk));
child.stderr.on("data", chunk => process.stderr.write(chunk));
child.on("error", err => {
  process.stderr.write("spawn error: " + err.message + "\n");
});
child.on("close", (code, signal) => {
  process.stdout.write("exit=" + code + ", signal=" + signal + "\n");
});
~~~

Input `value` is passed via an argument list to the Node child; the `-e` source is **static** code. Across Node versions, `process.argv` indexing with `-e` should be checked against your target Node contract; common Node versions place the first argument after the source at `process.argv[1]`.

### 12.3. `execFile` When Calling an Executable with Small Output

~~~javascript
const { execFile } = require("node:child_process");

execFile(process.execPath, ["--version"], { timeout: 5000 }, (err, out) => {
  if (err) {
    process.stderr.write("failed: " + err.message + "\n");
    return;
  }
  process.stdout.write(out);
});
~~~

`execFile` normally **does not run through a shell by default** on Unix; it takes a file and argument list. However, platforms have special rules for `.bat`/`.cmd` files on Windows. If batch execution is required, understand the CMD parser rather than concatenating untrusted input "for convenience".

### 12.4. `spawn` `shell:true` Must Be Treated as a New Parse Step

~~~javascript
// DO NOT use when arguments contain untrusted data without dedicated design:
// spawn("some-command", [userValue], { shell: true });
~~~

Even though the API still accepts `args` as an array, `shell: true` can route data through an intermediate shell. Due to Node/platform/version differences, never assume the array keeps the same semantics as `shell: false`.

### 12.5. Specify Executable and Working Directory

If calling `spawn("tool", args)`, the process `PATH` can pick an unexpected binary. For critical workflows, pick a verified absolute executable or an allowlisted `PATH`; set an explicit `cwd` and an approved `env`. This defends against **executable shadowing**, independent of command-string injection.

### 12.6. Node Streams Also Need Draining and Deadlines

Even with safer `argv` via `spawn`, when `stdout`/`stderr` are `pipe`, the parent must read both. Ignoring a pipe with heavy output can block the child; set deadlines, cap output, and handle `error`/`close`. Separate **injection safety** from **process lifecycle safety**.

## 13. Java: `ProcessBuilder` Does Not Use a Shell by Default

### 13.1. Prefer List `argv`

~~~java
import java.util.List;
import java.util.concurrent.TimeUnit;

public class FixedExecutableDemo {
    public static void main(String[] args) throws Exception {
        String javaExe = java.nio.file.Path.of(
            System.getProperty("java.home"), "bin",
            System.getProperty("os.name", "").startsWith("Windows")
                ? "java.exe" : "java"
        ).toString();

        ProcessBuilder builder =
            new ProcessBuilder(List.of(javaExe, "-version"));
        builder.inheritIO();

        Process child = builder.start();
        if (!child.waitFor(10, TimeUnit.SECONDS)) {
            child.destroyForcibly();
            child.waitFor();
            throw new IllegalStateException("child timeout");
        }
        System.out.println("exit=" + child.exitValue());
    }
}
~~~

This Java 11+ example has no intermediate shell. Each `List` element is an argument/element of the process launch. `inheritIO()` uses the parent's streams, avoiding separate capture pipes to drain; even so, the parent or external runner must consume its own logs.

### 13.2. When Does Java Use a Shell?

~~~java
// DANGEROUS PATTERN when commandString accepts untrusted data:
// new ProcessBuilder("sh", "-c", commandString).start();
~~~

Here the programmer **manually added** `sh -c`; Java merely launches the shell executable, and the shell parses `commandString`. If the code only needs to run a tool, replace with:

~~~java
// Example not to run if the tool does not exist:
// new ProcessBuilder("some-tool", "--name", userValue).start();
~~~

### 13.3. `Runtime.exec(String)` Has an Important Distinction

`Runtime.getRuntime().exec(String)` in Java **does not invoke a shell by default to parse operators** like `;` or `|`. However, Java can **tokenize** a command string into tokens via its own rules, making spaces/quotes in paths and arguments error-prone; thus prefer `ProcessBuilder(List<String>)` or `exec(String[])` to define argument boundaries explicitly.

Never claim `Runtime.exec(String)` is automatically equivalent to `sh -c` — that is the wrong mental model.

### 13.4. Avoid Passing Sensitive Data in Args When Alternatives Exist

Process `argv` can be visible via process-inspection utilities, crash reports, or logs depending on OS and permissions. If a tool supports receiving secrets via **stdin, file descriptors, protected files, or service identities** per its contract, prefer that mechanism. Use `ProcessBuilder.environment()` to scope variables passed to children when appropriate, though environment can also be exposed via same-user process introspection and debug tools; do not treat it as a secret vault.

### 13.5. Java Property Injection Is Not Shell Injection

`-Dkey=value` defines a **JVM system property**, not a command shell. If a property allows loading code/config/classpath from an untrusted location, risk still exists at the **runtime/application** layer even without `sh -c`. Identify which parser consumes the data and what privileges that parser has.

## 14. CI Configs, Build Scripts, and Template Engines

### 14.1. CI `run` Is a Zone Subject to Shell Parsing

Many CI systems take a `run` block or script body and hand it to `sh`/Bash/PowerShell. Directly inserting an expression from an event or branch name into that source allows data values to become command syntax.

~~~yaml
# DESCRIPTION NOT TIED TO A SPECIFIC CI VENDOR.
# RISKY PATTERN: substituting event placeholder into shell source:
# run: printf "%s\n" {{ untrusted_branch_name }}
~~~

**Better direction:** have the CI runner pass the value as an **environment variable or data input**, and have a fixed script quote the variable when used. Never turn event text into part of a shell command.

### 14.2. Environment Variables Alone Do Not Solve Every Risk

A value in `$BRANCH_NAME` quoted when passed to `argv` will not be parsed into shell syntax by itself. Yet if the script runs `eval "$BRANCH_NAME"`, `sh -c "$BRANCH_NAME"`, or uses the branch name as an executable, the risk returns. Review **the entire path from input to sink**.

### 14.3. Config Files Need Parsers, Not Execution as Source

If YAML/JSON includes template interpolation or expression evaluation, inspect whether config snippets can execute code in the reading tool. "File in the repo" does not mean safe against pull requests from outsiders. Even if the parser handles data only, it can trigger privileged build/deploy actions; review and restrict event permissions.

### 14.4. Make, npm Scripts, and Build Runners

Make recipes, npm package scripts, Taskfiles, and many build systems ultimately invoke a shell. A variable passed into a recipe may undergo **multiple expansion passes** (for example, tool templating first, shell second). Avoid concatenating untrusted text straight into command source; use input files, safe environment-to-argv passing, or runner APIs separating executables from arguments when supported.

### 14.5. Nested Shells Increase Complexity

~~~text
CI expression substitution
          |
          v
shell script generated by runner
          |
          v
sh -c / bash -c
          |
          v
tool with its own mini-language/parser
~~~

Quoting for the first parser **does not prove** safety for the second or third parser. For each parsing pass, verify who authored the code, who controls the data, whether data is promoted back to code, and what privileges the tool holds.

## 15. Secret Exposure: Not Just Command Injection

### 15.1. `set -x` Can Expose Arguments After Expansion

~~~sh
# NEVER enable trace on commands containing secrets:
# set -x
# some_tool --token "$API_TOKEN"
# set +x
~~~

With `set -x`, the shell prints arguments **after expansion**, including tokens or sensitive paths, to stderr/CI logs. Disable tracing around sections handling secrets, avoid printing the full environment, and do not treat automatic CI redaction as an absolute guarantee.

### 15.2. Command Arguments, Environment, and stdin Have Different Exposure Levels

| Way to pass secret | Benefit | Limitations/risks |
|---|---|---|
| Command-line argument | Easy to implement | Can leak via process lists, diagnostics, logs, audit data. |
| Environment variable | Avoids some argv logs | Can leak via debug dumps, child inheritance, process introspection per permissions. |
| Dedicated stdin/pipe | Absent from raw argv | Needs protocol, must not echo/log, must manage pipe/lifecycle. |
| Permission-protected file | Fits some tools | Needs permissions, cleanup, rotation; never embed secrets in repo. |
| Secret manager / identity | Manages lifecycle and authorization | Still must prevent logging/exfiltration and keep process least-privileged. |

No method is completely safe solely due to **transmission format**. Control permissions, scope, storage, lifetime, and the consuming tool.

### 15.3. `eval` Magnifies Impact When Credentials Are Already Present

A script holding tokens or cloud identities in its environment that runs `eval` on untrusted content lets the parsed code exercise **the privileges of that very process**. Risk does not depend on whether the input contains a token; privileges available at runtime are what matter.

### 15.4. Do Not Try to "Hide" Secrets Using Escaping

Shell-quoting/escaping mechanisms do not encrypt or conceal secrets. An escaped token is still a token visible in process arguments or logs. For secrets, use tool-supported channels and disable command tracing around sensitive blocks.

### 15.5. Protect Both Errors and Output

Tools may print request URLs, command arguments, environment snippets, or exception traces to stderr on failure. Collect **bounded** diagnostics and scrub information before sharing. Disabling `set -x` does not guarantee child tools will not log secrets.

## 16. Rare Cases Where Dynamic Code May Be Justified

### 16.1. Operator-Authored and Reviewed Source Code

An automation system may run **script source owned by the organization and already reviewed** to perform an administrative task. In such cases, invoking the script with the proper interpreter is reasonable; still, it is usually better to store it as a **versioned script file** rather than constructing runtime source via concatenation and `eval`.

### 16.2. Minimum Conditions Before Executing Dynamic Code

If a problem genuinely requires evaluating code at runtime:

1. **The code source must be identified**, trusted, and tightly write-restricted.
2. Code and input data **are cleanly separated**; never concatenate user input into code templates.
3. **Review, versioning, or signatures/checksums** match the risk level.
4. Execution privileges are lowered to the minimum necessary.
5. Deadlines, memory/CPU/output caps, and cleanup are enforced.
6. Unnecessary secrets/credentials are withheld.
7. File/network access is controlled by OS/container policies when applicable.
8. Auditing records **code identifier/version**, not full source dumps that may contain secrets.
9. Fail-closed behavior applies when source or inputs are invalid.
10. Regression tests and adverse-case checks run prior to deployment.

### 16.3. A Sandbox Cannot Be a "Regex Rule"

You cannot build a safe sandbox for shell source by banning a few words like `rm`, `curl`, or `;`. Shells offer many ways to cause side effects via commands and redirections. You need **boundaries enforced by the OS, hypervisor, container, or runtime** when running untrusted code, and even then you must verify the threat model and escape surface.

### 16.4. Restricted Shells Do Not Replace Authorization

Some shells provide restricted modes or flags limiting behavior. They are not reliable isolation for arbitrary untrusted code, especially when code can launch other programs. Use least-privilege user/service accounts, filesystem/OS policies, and workload separation when required.

### 16.5. When Business Requirements Allow Customization, Prefer a Bounded DSL

If users only need to "filter data by field X", do not give them an input box saying "write shell code". Design a **small configuration language** with a clear schema, dedicated parser, and allowed operations:

~~~text
filter:
  field: status
  operator: equals
  value: success
~~~

A data parser maps this to pre-programmed logic; it never interprets `value` as shell source. If a DSL supports expressions, functions, or plugin hooks, assess that language's risks separately.

## 17. Layered Defense Model

Do not rely on a single "anti-injection" filter. Maintain independent barriers:

~~~text
Untrusted input
      |
      v
Schema validation (type, size, enum, path)
      |
      v
Trusted command selection / fixed script source
      |
      v
Separate argv or stdin data channel
      |
      v
Least privilege + controlled cwd/PATH/env
      |
      v
Timeout, stream draining, output limits
      |
      v
Exit-code + output + side-effect validation
      |
      v
Sanitized logs and auditable result
~~~

### 17.1. What Directly Prevents Shell Injection?

**Not constructing shell source from untrusted input** and **not enabling re-parsing** on regions containing data are the direct barriers. Validation, timeouts, and least privilege reduce error likelihood and impact, but do not replace that barrier.

### 17.2. Least Privilege Reduces Damage Scope

A tool that only reads reports does not need write access to production configs, access to privileged cloud APIs, or visibility into every environment secret. Running the tool under a restricted account shrinks unintended impact even if a logic bug occurs.

### 17.3. Executable Identity Is Part of the Trust Boundary

Avoid letting `PATH` prioritize directories writable by untrusted users, or using names easily shadowed by fake executables. Even an "argv-safe" call can launch the wrong binary if command resolution is uncontrolled.

### 17.4. Timeouts and Output Caps Do Not Replace Input Validation

Timeouts prevent infinite hangs in many situations, yet do not prove a task caused no side effects before cancellation. Output caps prevent OOM, yet can yield truncated data; report quota exhaustion explicitly rather than parsing truncated output as complete.

### 17.5. Reproducibility Helps Verify Risk

Record the executable path/version, sanitized argv schema, working directory, environment allowlist, timeout, exit status, and postconditions. Never store secret inputs or untrusted raw command source in public logs.

## 18. Quick Selection by Goal

| Goal | Avoid | Prefer |
|---|---|---|
| Print user string | `eval "echo $input"` | `printf '%s\n' "$input"`. |
| Pick one of three actions | Concatenate function name then `eval` | `case` or allowlist mapping. |
| Pass multiple arguments | Concatenate a command string | POSIX `set --` or Bash array `"${args[@]}"`. |
| Read key/value config | `eval`, `source` untrusted file | Data parser + schema. |
| Python calling CLI | Unnecessary `subprocess(..., shell=True)` | `subprocess.run([exe, *args], shell=False)`. |
| Node calling CLI | `exec("tool " + input)` | `spawn(exe, args, {shell:false})`. |
| Java calling CLI | `ProcessBuilder("sh","-c",dynamic)` | `ProcessBuilder(List<String>)`. |
| PowerShell running command | `Invoke-Expression $cmd` | `& $exe @args` or typed cmdlet API. |
| CI receiving event text | Embed event directly in `run:` | Pass as data/env/arg, static script. |
| Template/DSL | Arbitrary expression `eval` | Data schema + operation-bounded interpreter. |
| Run org-owned script | Concatenate source from strings | Versioned/reviewed script file, explicit interpreter. |

**Right mindset:** The question is not "How do I escape strings to `eval` safely?", but **"Do I need to turn strings into code at all?"**. For most shell automation tasks, the answer is **no**.

## 19. Lab 1 — Distinguishing Printing Data from `eval` in POSIX `sh`

**Goal:** Observe firsthand the difference between **one string argument** and **two commands created by a second parse pass**. The lab uses only `printf` with harmless markers. Run only in a test shell/directory, never changing payloads into file write/delete or network commands.

### 19.1. Part A: Handled as Data, No Code Generated

~~~sh
(
    payload='A; printf "SECOND\n"'
    printf 'safe=[%s]\n' "$payload"
)
~~~

Expected result:

~~~text
safe=[A; printf "SECOND\n"]
~~~

`;`, quotes, and `\n` remain text characters. The shell already parsed the structure `printf ... "$payload"` before expanding `$payload`'s value.

### 19.2. Part B: Observing `eval` with **Dummy, Completely Harmless** Content

~~~sh
(
    payload='A; printf "SECOND\n"'
    eval "printf 'first=[%s]\n' $payload"
)
~~~

Typical result:

~~~text
first=[A]
SECOND
~~~

**Observation:** Once `eval` joins text into command source, `;` acts as a command separator. `SECOND` is a marker from the second command, rather than literal data printed intact as in Part A.

**Lab limits:** This is an intentional simulation using static source and text-printing markers. Never pass random network/user input into `eval` to "test injection". Other strings could carry operations far beyond printing markers.

### 19.3. Reasoning Questions

1. If `eval` is replaced with `printf`, is there still a second command? **No**.
2. If using `eval "$payload"`, does the string become safe data automatically? **No**; `eval` still parses source.
3. If `eval` runs inside a subshell, can generated commands still write files? **Yes** if permissions allow; a subshell is not a sandbox.
4. Should you filter `;` and keep using `eval`? **No**; shell syntax offers many ways to trigger side effects.
5. Thorough fix principle? **Keep commands static and pass data via arguments or stdin**.

## 20. Lab 2 — Command Dispatch via Allowlist, Without `eval`

**Goal:** Implement a selector for three simulated actions using `case`. Inputs with metacharacters must be **printed verbatim**, unable to become a second command.

### 20.1. POSIX `sh` Script

~~~sh
#!/bin/sh

if [ "$#" -ne 2 ]; then
    printf 'usage: %s ACTION VALUE\n' "$0" >&2
    exit 2
fi

action=$1
value=$2

case "$action" in
    show)
        printf 'show=[%s]\n' "$value"
        ;;
    size)
        bytes=$(printf '%s' "$value" | wc -c)
        printf 'bytes=%s\n' "$bytes"
        ;;
    kind)
        case "$value" in
            *' '*) printf 'contains-space\n' ;;
            *)     printf 'no-space\n' ;;
        esac
        ;;
    *)
        printf 'unknown action\n' >&2
        exit 2
        ;;
esac
~~~

Save as `safe-dispatch.sh` **only inside a new lab directory you own**. If the file already exists, choose another name; do not overwrite anyone else's file.

### 20.2. Testing Inputs

~~~sh
sh -n ./safe-dispatch.sh
sh ./safe-dispatch.sh show 'A; printf OTHER'
sh ./safe-dispatch.sh size 'A B'
sh ./safe-dispatch.sh kind 'A B'
sh ./safe-dispatch.sh unknown 'value'
~~~

Expected output:

~~~text
show=[A; printf OTHER]
bytes=3
contains-space
unknown action
~~~

The last invocation exits 2 and writes to stderr; the three valid calls exit 0. `OTHER` in the first output is purely **argument content**, not output from a new command.

### 20.3. Additional Checks

| Input | Expected |
|---|---|
| `show` with text containing `;` | Prints exact text. |
| `show` with `$(printf OTHER)` inside caller's **single quotes** | Does not execute substitution. |
| `size` with text containing spaces | Counts bytes, does not split into multiple arguments. |
| `kind` with text without spaces | `no-space`. |
| Action outside allowlist | Exits 2, does not call arbitrary action. |
| Missing or extra argument count | Exits 2 from validation. |

### 20.4. Trust Boundary Analysis

Executable code is limited to three pre-written branches. Callers control `action` only as an enum and `value` only as a string. There is no `eval`, `sh -c "$value"`, or source concatenation step.

### 20.5. Lab Limitations

This is **simulated logic**, calling no databases, APIs, or critical tools. When replacing `printf` with a real program, you must validate operations/flags, select the right executable, and verify permissions/cwd/exit status.

## 21. Lab 3 — Python Passing Command-Looking Strings via `argv`

**Goal:** Observe that strings containing `;`, `$()`, and spaces arrive **intact** in a Python child without a shell.

### 21.1. Python 3 Code

~~~python
import subprocess
import sys

values = [
    "normal",
    "two words",
    "data; printf EXTRA",
    "$(printf NOT_EXECUTED)",
    "quote ' and double-quote \"",
]

child_code = "import sys; print('received=[' + sys.argv[1] + ']')"

for value in values:
    result = subprocess.run(
        [sys.executable, "-c", child_code, value],
        shell=False,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=5,
        check=False,
    )
    if result.returncode != 0:
        raise AssertionError("child failed")
    expected = "received=[" + value + "]"
    actual = result.stdout.strip()
    if actual != expected:
        raise AssertionError((expected, actual))
    print("PASS:", repr(value))
~~~

Result:

~~~text
PASS: 'normal'
PASS: 'two words'
PASS: 'data; printf EXTRA'
PASS: '$(printf NOT_EXECUTED)'
PASS: 'quote \' and double-quote "'
~~~

`repr` quote-formatting details can differ across Python versions; the **important assertion** is that the child receives the exact input string.

### 21.2. Why Choose `sys.executable`?

It avoids relying on where `python` on `PATH` points; it also needs no `shell=True`. The `-c` source is a literal controlled by the lab. If a developer concatenated `value` into `child_code`, **Python code injection** would appear at the interpreter layer instead of the shell.

### 21.3. Why Not Run an Example with `shell=True`?

The lab aims to show that input **is not treated as a command**. Enabling `shell=True` changes the contract and lets operator-containing data be processed by a shell. You do not need a live exploit to prove the right API choice.

### 21.4. An Independent Issue: Output Can Be Large

`capture_output=True` buffers output in RAM; the lab prints only a short line. When a child produces large output, use streaming or appropriate redirection, cap stdout/stderr, and manage timeouts/cancellation.

## 22. Lab 4 — Fixed PowerShell Script Blocks and Typed Parameters

**Goal:** Clearly see how to pass data containing `;` without using `Invoke-Expression`.

~~~powershell
$safeDisplay = {
    param([string]$Value)
    Write-Output ('data=[' + $Value + ']')
}

$inputs = @(
    'hello'
    'A; Write-Output NOT_EXECUTED'
    '$(Write-Output NOT_EXECUTED)'
    'two words'
)

foreach ($item in $inputs) {
    & $safeDisplay -Value $item
}
~~~

Output:

~~~text
data=[hello]
data=[A; Write-Output NOT_EXECUTED]
data=[$(Write-Output NOT_EXECUTED)]
data=[two words]
~~~

This is a **script block defined with static source**. The input strings sit inside PowerShell single quotes, with no expansion at declaration; they are passed into parameter `$Value` and printed as text. Never use `[scriptblock]::Create($item)` or `Invoke-Expression $item`.

**Exercise:** Write a `switch` accepting one of two actions `show` and `len`, rejecting all others. You may use `$Value.Length` to illustrate UTF-16 code-unit count; do not equate it with Unicode grapheme cluster count or byte count.

## 23. Common Mistakes When Handling Dynamic Strings

### 23.1. "`eval "$input"` is quoted so it is safe"

Quotes protect the argument passed to `eval`, yet `eval` still parses its contents as source. **Fix:** Never evaluate input as code; pass `argv` or data.

### 23.2. "Semicolons in data are always dangerous"

`;` is a command separator **when parsed as source**, yet harmless when merely a character inside a text argument. **Identify parse boundaries** instead of judging by isolated characters.

### 23.3. "Stripping `;` prevents injection"

Shells still have newlines, `&&`, `||`, `$()`, pipes, redirections, and many other constructs. **Keep data out of source positions**.

### 23.4. "Replacing `eval` with `sh -c` makes it safe"

`sh -c` still parses a command string. The child process usually holds the same OS privileges. **Use static source + positional arguments** or call executables directly.

### 23.5. "`sh -c` reads `$1` and gets an empty value"

In `sh -c 'script' name arg1`, `name` is `$0` and `arg1` is `$1`. **Supply a placeholder for `$0`** and pass data in the right position.

### 23.6. "I concatenated a string and used `eval` to preserve spaces"

Unnecessary. **Use `"$@"` in POSIX sh, or Bash arrays `"${args[@]}"`** to preserve argument boundaries.

### 23.7. "Filenames with spaces split the command"

Caused by word splitting on unquoted expansion. **Use `"$filename"`** and separate-`argv` APIs.

### 23.8. "Filenames starting with '-' are parsed as options"

This is option injection, distinct from shell injection. **Use `--` if supported by the tool** or an appropriate path prefix; check the contract.

### 23.9. "Executable is allowlisted, yet callers can pass `--apply`"

Allowlisting the executable alone is insufficient. **Allowlist operations, flags with side effects, and argument types/bounds**.

### 23.10. "Bash `eval` helps read dynamically named variables"

Most cases can use `case`, associative arrays, or indirect expansion and `printf -v` with controlled names. **Avoid generating source text**.

### 23.11. "`printf -v` does dynamic variable assignment so it is always safe"

No. The assignment target must be controlled to prevent overwriting critical variables or special scopes. `printf -v` only avoids one form of source parsing.

### 23.12. "Bash indirect expansion is identical to `eval`"

`D@@!name}` is indirect referencing; it does not parse a full script. You still must control names and targets to avoid reading sensitive variables.

### 23.13. "I sourced a `.env` file downloaded from an API"

`source`/`. file` executes shell code. **Use a data parser**, never `source` an untrusted file.

### 23.14. "Config only has key=value so I can `eval` the whole file"

Text looking like assignments can still contain command substitutions/commands. **Use a schema and a data parser**.

### 23.15. "CI embeds branch names into a `run` script"

Branch/event text can be influenced externally. **Pass it as environment or argument data**, keeping the script static.

### 23.16. "Putting input into the environment eliminates all risk"

If the script runs `eval "$BRANCH"` or `sh -c "$BRANCH"`, code injection remains. **Audit the entire path from input to sink**.

### 23.17. "`Invoke-Expression` is easier than passing arguments"

It forces PowerShell to parse a new command string. **Use `& $tool @args` or typed cmdlet parameters**, and control the tool name.

### 23.18. "`ScriptBlock::Create(text)` only parses data"

No. It creates a **PowerShell source block**. Use `ConvertFrom-Json` or a data parser for JSON text.

### 23.19. "PowerShell `& $commandString` behaves like `Invoke-Expression`"

No; `&` invokes the selected executable/script block and does not split raw command text into PowerShell syntax. **Separate the executable from arguments**.

### 23.20. "Python `shell=False` yet user input is concatenated into `-c` source"

You avoided shell injection but created **Python code injection**. Keep source static and pass text via `sys.argv` or stdin.

### 23.21. "`subprocess.run('tool --flag', shell=False)` always splits argv properly"

Not guaranteed across OSes. **Use a list `[executable, arg1, ...]`** instead of a single string.

### 23.22. "`shlex.quote` is safe for CMD/PowerShell"

No. `shlex.quote()` primarily serves POSIX shell token syntax. **Prefer avoiding the shell** and match each parser's contract.

### 23.23. "Node `exec` works so I don't need `spawn`"

`exec` uses a shell string and buffers output. **Use `spawn` or `execFile`** with executable + `argv`, and cap output.

### 23.24. "Node `spawn` takes an args array so `shell:true` is like `shell:false`"

No. `shell:true` can pass input through a shell parser depending on Node version/OS. **Use `shell:false`** whenever shell syntax is not needed.

### 23.25. "Java `Runtime.exec(String)` automatically invokes `/bin/sh`"

Not by default; it tokenizes the command string via its own mechanism, unlike `sh -c`. **Prefer `ProcessBuilder(List<String>)`**.

### 23.26. "Using `ProcessBuilder` yet still running dynamic `sh -c`"

Java explicitly introduced a shell parse layer. **Invoke the executable directly** and pass each argument.

### 23.27. "An absolute executable path solves all injection"

It mitigates executable shadowing, yet tools still have options, DSLs, or side effects. **Validate operations and arguments against the contract**.

### 23.28. "I ran a regex blacklist before calling `eval`"

Blacklists struggle to model full shell grammar. **Define fixed operations**; never expose an arbitrary mini-shell in UIs.

### 23.29. "Putting `eval` in a subshell protects the filesystem"

No. Subshells typically keep the same UID and permissions. **OS isolation and least privilege** are what limit side effects.

### 23.30. "A timeout proves the command caused no side effects"

No. The tool may have acted before being terminated. **Idempotency, postconditions, and retry policies are required**.

### 23.31. "Removed shell injection yet the command still hangs"

Likely un-drained stdout/stderr pipes, child waiting on stdin/EOF, or other resources. **Manage process lifecycles separately**.

### 23.32. "`PATH` changes caused the wrong binary to run"

This is an executable-resolution risk. **Use a controlled `PATH` or absolute executables** and verify identity/version.

### 23.33. "Enabled `set -x` to debug and tokens appeared in CI logs"

Shell tracing prints expanded arguments. **Disable tracing near secrets, avoid logging raw environment**, and check child logs.

### 23.34. "Secrets passed via environment cannot be read"

False. Debuggers, dumps, and process introspection can expose environment depending on OS and privileges. **Minimize secret scope** and avoid passing them to unneeded children.

### 23.35. "Built a DSL whose parser allows calling arbitrary shell commands"

The DSL reopened a code execution surface. **Restrict operations, types, side effects, and evaluation power**.

### 23.36. "Bug only reproduces on PowerShell 5.1, not 7"

Parser and native command-passing differences across versions. **Pin versions, test on the target**, and never apply POSIX quoting to PowerShell.

### 23.37. "Quotes in user input break the command"

Usually caused by constructing command strings. **Switch to separate arguments** instead of layering more escaping.

### 23.38. "Output from Tool A is definitely trusted so I can `eval` it"

Tool A may have read external data. **Treat output as data**; never promote trust solely because of an intermediate tool.

### 23.39. "The script is static so argument checks are unnecessary"

No direct shell injection does not mean arguments are valid. **Validate paths, enums, counts, sizes, and option semantics**.

### 23.40. "`eval` is needed just to read `CONFIG_*` by name"

Usually replaceable with a parser map, associative array, or allowlist `case`. **Keep data structured** instead of turning it into shell source.

## 24. Self-Check Questions

1. What does `eval` in POSIX `sh` do with its arguments?
2. Why is `eval "$input"` still dangerous with untrusted input?
3. Which boundary does shell quoting protect?
4. What changes when data is sent into a parser a second time?
5. Does `;` automatically become a command separator inside `printf '%s\n' "$value"`?
6. When `sh -c` takes fixed code and passes data via `$1`, who controls the source?
7. In `sh -c 'script' name value`, which parameter is `name`?
8. Does switching from `eval` to `sh -c "$input"` prevent code injection?
9. When should `case` be used instead of constructing a command name?
10. Why must flags be allowlisted too, not just the executable?
11. Which properties of `argv` do `set --` and `"$@"` preserve?
12. What problem do Bash arrays solve compared to a command string?
13. Is Bash indirect expansion identical to parsing shell source with `eval`?
14. What must be validated when using `printf -v` with dynamic variable names?
15. Why can sourcing an untrusted `.env` file be dangerous?
16. Is stripping `;` from input enough to prevent shell injection?
17. What risk does a filename starting with a hyphen create aside from shell injection?
18. What does PowerShell `Invoke-Expression` do with a string?
19. Is PowerShell `[scriptblock]::Create()` a JSON parser?
20. What must be controlled when using `& $exe @args`?
21. Why is `shell=False` + a Python argv list generally better than `shell=True`?
22. How does Python `-c` with static code differ from `-c` concatenated from user input?
23. Does `shlex.quote()` apply to every shell on every OS?
24. Does Node.js `exec()` use a shell?
25. Should Node `spawn(..., {shell:true})` be treated like `shell:false`?
26. Does Java `Runtime.exec(String)` call `/bin/sh` by default?
27. When Java calls `ProcessBuilder("sh","-c",text)`, which parser executes `text`?
28. Does selecting an absolute executable eliminate all risks from input arguments?
29. Why must CI branch/webhook text be treated as untrusted data?
30. Why does an environment containing credentials raise the stakes of code injection?
31. Does disabling `set -x` guarantee child processes cannot leak secrets?
32. Is a subshell a filesystem/network sandbox?
33. When might dynamic code execution be acceptable?
34. Is a data DSL that permits calling arbitrary shell commands still data-only?
35. Does a timeout prove a tool caused no side effects?
36. Why must stdout and stderr be read concurrently when capturing pipes?
37. Why must output caps report truncation status instead of silently dropping data?
38. Which controls directly prevent command injection, and which only reduce impact?
39. In `printf 'safe=[%s]\n' "$payload"`, why doesn't the marker run?
40. What is the first decision question before every proposed use of `eval`?

## 25. Suggested Answers

1. It joins arguments into a shell source string and parses/executes it in the current shell.
2. Because `eval` re-parses text as code even if the argument was quoted in the earlier pass.
3. Quoting protects how the current shell splits/expands arguments; it does not exempt text from future parsing.
4. Text characters like `;`, `|`, `$(...)` can become active syntax.
5. No; `value` is passed as a text argument to `printf` and is not re-parsed.
6. Static source is authored by the developer; users only supply separate arguments.
7. `name` is `$0`, and `value` is `$1`.
8. No; the child shell still parses untrusted text.
9. Whenever selecting among a finite set of defined operations.
10. Because flags can trigger unintended write, delete, deploy, or privilege actions.
11. Preserves count, order, and content of each argument, including spaces and empty strings.
12. Stores each argument as structured data, avoiding parsing a new command string.
13. Not like a full shell source parser; you still must control variable names and targets.
14. Allowed variable names, scope, variable type, and avoiding names with special meaning.
15. `source`/dot executes the file as shell code, able to run commands and mutate shell state.
16. No; shells have many other operators/syntax, and blacklists break valid data.
17. **Option injection**: the tool may treat the filename as a flag.
18. Parses and executes text as PowerShell code.
19. No; it creates a PowerShell script block from a source string.
20. Control the invoked executable/script block, argument list, and flags/permissions.
21. Because an `argv` list separates executable and data without needing a shell to parse a command string.
22. Static source is reviewed; concatenating user input into source can introduce Python code injection.
23. No; it primarily quotes per POSIX shell token rules, not CMD/PowerShell.
24. Yes; `child_process.exec` runs a command string through a shell by default.
25. No; `shell:true` introduces a parser boundary and platform-specific behavior.
26. No; Java uses its own tokenizer and does not automatically invoke a POSIX shell.
27. The shell launched by Java (e.g., `sh`) parses the `-c` text.
28. No; the tool still has option/data languages, operations, and filesystem side effects.
29. Because event/branch text can be influenced externally rather than being trusted source code.
30. Executed code can use the process's existing privileges and secrets, even if input held no secrets.
31. No; children, loggers, or other tools can still write secrets or environment to logs.
32. No; a subshell can still access the filesystem/network under the same privileges.
33. When source comes from a controlled/reviewed origin, with genuine need, least privilege, resource bounds, and auditing.
34. No; that is an execution surface needing its own threat model and proper sandboxing.
35. No; side effects may have occurred before timeout, so retries require idempotency.
36. Pipes have finite capacity; failing to read either stream can block the child on writes.
37. Missing bytes can break downstream parsers or postconditions; treat it as failure or incomplete data.
38. Separating data from code and avoiding re-parsing are direct prevention; least privilege, quotas, and timeouts reduce impact.
39. Because the shell parses once; `$payload` is quoted as a data argument and no second `eval` pass occurs.
40. **Can the requirement be expressed with a fixed command, `argv`, stdin, `case`, or a data parser instead of `eval`?**

## 26. Security Design and Review Checklist

| Question | Action to take |
|---|---|
| **Where does input come from?** | Identify user, network, file, config, CI event, tool output, and trust level. |
| **Is data embedded into source code?** | Replace with `argv`, stdin, or a data parser. |
| **Is `eval` used?** | Verify genuine need; prefer removing it. |
| **Is `sh -c` or `bash -c` used?** | Keep source literal static; pass data via `$1`, `$2`... |
| **Is `Invoke-Expression` used?** | Replace with `&` and arguments or typed cmdlet parameters. |
| **Are script blocks built from input?** | Never pass untrusted text to `ScriptBlock::Create`. |
| **Does Python use `shell=True`?** | If shell syntax is unneeded, use `shell=False` + `argv` list. |
| **Does Node use `exec()` or `shell:true`?** | Use `spawn`/`execFile` with separate args and `shell:false`. |
| **Does Java build a command string?** | Prefer `ProcessBuilder(List<String>)`; do not add `sh -c` unnecessarily. |
| **What can PowerShell `& $exe` invoke?** | Pin/allowlist executable paths and arguments. |
| **Is there a command/operation allowlist?** | Never let callers submit arbitrary full commands. |
| **Are sensitive flags exposed to callers?** | Lock write/delete/apply/deploy flags per functional authorization. |
| **Are types and lengths validated?** | Enums, integers, ranges, paths, argument counts, output caps. |
| **Can filenames start with `-`?** | Use `--` if supported by the tool or a safe pathname. |
| **Are dynamic variable names used?** | Map/`case` or allowlist variable names; avoid `eval`. |
| **Are untrusted config files sourced?** | Use a data parser + schema instead of `source`. |
| **Are there nested parser/template layers?** | Trace every parse pass and data-to-code transition. |
| **Do CI runners inject event text into `run` blocks?** | Move to env/input data and quote when used. |
| **Does `PATH` contain untrusted directories?** | Use absolute executables or validated `PATH`. |
| **Is the user/service identity over-privileged?** | Lower process privileges and isolate credentials. |
| **Are secrets in `argv`/logs/tracing?** | Use tool-supported channels; disable `set -x` around sensitive steps. |
| **Is the entire parent environment inherited?** | Allowlist child environment when possible; avoid leaking excess secrets. |
| **Are processes stopped properly on timeout?** | Manage terminate/kill/reap of owned processes, readers, and descendants. |
| **Are stdout/stderr drained during capture?** | Read concurrently or redirect; prevent pipe deadlock. |
| **Can output grow unbounded?** | Stream/cap/quota and report truncated state clearly. |
| **Is the exit code checked?** | Handle status per contract; do not rely solely on "no exception". |
| **Are postconditions verified?** | Check output schema/files/side effects against intent. |
| **Is retrying safe?** | Verify idempotency; timeout does not prove the task did nothing. |
| **Are risky debug commands in the script?** | Never log raw source, environment, or tokens. |
| **Do labs use dummy data/owned children?** | Never test injection with commands affecting real machines. |
| **Is dynamic code reviewed/versioned?** | If truly needed, enforce source trust, least privilege, audit, and isolation. |

### 26.1. Safe Command Invocation Pseudocode Model

~~~text
function runApprovedTool(operation, untrustedInput):
    validate operation in allowed_operations
    validate type and size of untrustedInput
    executable = trusted_tool_for(operation)
    args = build_arguments_from_structured_data(operation, untrustedInput)
    child_env = least_privileged_environment()
    result = launch(executable, args,
                    shell=false,
                    cwd=approved_directory,
                    env=child_env,
                    timeout=finite_deadline,
                    stdout=bounded_consumer,
                    stderr=bounded_consumer)
    validate exit_status and output_schema and side_effects
    return sanitized_result
~~~

This is **pseudocode**, not executable syntax in Bash or PowerShell. The goal is ensuring the executable/source is controlled, data passes separately, and results are verified.

### 26.2. One-Sentence Decision Table

| If you need to... | Preferred answer |
|---|---|
| Print a string | `printf '%s\n' "$text"`. |
| Call a known command with arguments | Fixed executable + `argv`. |
| Select an operation | `case`/`switch` or allowlist mapping. |
| Store multiple arguments | Bash array or POSIX `set --`. |
| Read configuration | Data parser + validation. |
| Send a large payload | stdin/stream API per protocol. |
| Run an org-owned script | Versioned script file, explicit interpreter, review, least privilege. |
| Let users customize filters | DSL with bounded grammar and operations. |
| Run user-authored code | Dedicated sandbox/threat model; never treat shell escaping as a sandbox. |

**Final rule of the checklist:** A command string may be convenient for a quick demo, yet it is usually the wrong choice once data starts arriving from users or external systems.

## 27. References and Applicability Boundaries

The resources below document language/runtime mechanics or defensive guidance. Read them for the **exact OS, shell, and runtime versions in use**; never assume PowerShell, Bash, and Windows CMD share quoting syntax.

- [POSIX — eval utility](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/eval.html): `eval` joins arguments and executes the result via the shell parser.
- [POSIX — Shell Command Language](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/V3_chap02.html): parameter expansion, word splitting, quoting, commands, functions, and redirections.
- [GNU Bash Manual — Bourne Shell Builtins](https://www.gnu.org/software/bash/manual/html_node/Bourne-Shell-Builtins.html): `eval`, `.`, and shell builtins.
- [GNU Bash Manual — Shell Parameter Expansion](https://www.gnu.org/software/bash/manual/html_node/Shell-Parameter-Expansion.html): indirection `D@@!name}` and parameter expansion rules.
- [GNU Bash Manual — Bash Builtins](https://www.gnu.org/software/bash/manual/html_node/Bash-Builtins.html): `printf -v` and Bash-specific builtins.
- [Microsoft Learn — Invoke-Expression](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/invoke-expression): cmdlet documentation and warnings on string execution.
- [Microsoft Learn — about_Operators](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_operators): call operator `&`, splatting, and related operators.
- [Microsoft Learn — about_Script_Blocks](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_script_blocks): script blocks, parameters, and invocation.
- [Python Standard Library — subprocess](https://docs.python.org/3/library/subprocess.html): `shell=True`, argv, `run`, `Popen`, timeouts, pipes.
- [Python Standard Library — shlex](https://docs.python.org/3/library/shlex.html): `shlex.quote` and limitations regarding POSIX shells.
- [Node.js — Child process](https://nodejs.org/api/child_process.html): `exec`, `execFile`, `spawn`, `shell` option, and stdout/stderr.
- [Java SE — ProcessBuilder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ProcessBuilder.html): creating processes with executable and argv, environment, working directory, and I/O.
- [Java SE — Runtime.exec](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Runtime.html): process creation from a string or string array.
- [OWASP — OS Command Injection Defense Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html): separating commands from data, avoiding shells, parameterization, validation, and least privilege.

### 27.1. What Must Be Verified by Version?

| Surface | Differences that can change conclusions |
|---|---|
| `/bin/sh` | Actual implementation, POSIX edition, startup mode, extensions. |
| Bash | Version, associative arrays, `printf -v`, environment, and enabled options. |
| PowerShell | Windows PowerShell 5.1 vs. PowerShell 7+, native argument handling, execution policy. |
| Python | `subprocess` version, OS-specific shell selection, decoding, and timeout behavior. |
| Node.js | `child_process` API, `shell:true` behavior, handling batch files on Windows. |
| Java | JDK version, launcher location, OS process creation, and stream lifecycle. |
| CI/build tools | Template expansion rules, `run` shell, secret scopes, origin of event data. |

### 27.2. Do Not Confuse Preventive Techniques with Complete Academic Verification

Labs use dummy text solely to illustrate parser boundaries. For real systems, you need a threat-model security review, version testing, permission checks, command resolution checks, input schemas, secret management, and verification of how the target tool interprets arguments. **One correct `argv` code exercise does not prove an entire application is immune to injection.**

## 28. Summary

**The problem with `eval` does not lie in `;`, quotes, or spaces by themselves. The problem lies in turning data content into source code for an executing parser.** Good one-time quoting protects only the current parse pass; when a program creates a new parse pass, data can become commands, redirections, or expansions.

~~~text
Untrusted input
       |
       +----> eval / sh -c dynamic / Invoke-Expression / shell:true
       |                               |
       |                               v
       |                       Parsed as command code
       |                               |
       |                               v
       |                      Code execution risk
       |
       +----> Validate schema, type, size, and operation
                                       |
                                       v
                            Static command/source
                                       |
                                       v
                                argv or stdin
                                       |
                                       v
                           Run with least privilege
                                       |
                                       v
                         Verify exit code and result
~~~

In POSIX shells, prefer `case` and `"$@"`; in Bash, use arrays or maps when structured data is needed. With PowerShell, prefer `& $exe @args` and typed parameters over `Invoke-Expression`. In Python, Node.js, and Java, choose **executable + `argv`** APIs instead of concatenating a command string for a shell to process.

When a task genuinely requires executing dynamic source, treat that source as **privileged code**, not harmless data: accept it only from controlled origins, review/version it, bound privileges and resources, and manage secrets, timeouts, logs, and isolation. No blacklist or single escape call can replace sound trust-boundary design.

**Final takeaway:** **Do not ask "How do I escape external data to `eval` it safely?". Ask "Do I need `eval` at all?" — if not, fix the command, pass data via `argv` or `stdin`, and permit only pre-defined operations.**
