# Shebang and How the System Selects an Execution Program

You write a Bash script containing arrays and loops. Running `bash report.sh` works, yet running `./report.sh` throws an error, and `sh report.sh` reports a *syntax error*. Or a script works on your laptop but fails in a container with `bad interpreter`. These issues usually stem from **how the system selects the interpreter program**, not solely from the script contents themselves.

A very familiar opening line:

```bash
#!/usr/bin/env bash
```

is called a **shebang**. It hints to the execution mechanism on many Unix systems which program should read and run the rest of the file. However, a shebang **is not applied identically across every script invocation method**, does not grant execute permission on its own, does not install Bash, and does not guarantee that `PATH` points to the Bash version you expect.

In the **Script Structure** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson explains how the shell and operating system coordinate to select the execution program, how shebangs are parsed, the differences among `./script`, `bash script`, `sh script`, and `source`, and how to work safely across Linux, macOS, WSL, PowerShell, and CMD. The goal is to help you design scripts that are easy to test, reliable in automation, and straightforward to investigate when the same file behaves differently across environments.

## 1. Learning Objectives

After this lesson, you will be able to:

- Describe where and when the `#!` shebang operates: the path from a file execution call to the **interpreter**.
- Distinguish the four invocation methods: `./script.sh`, `bash script.sh`, `sh script.sh`, and `. script.sh` or `source script.sh`.
- Choose deliberately between `#!/bin/bash`, `#!/usr/bin/env bash`, and `#!/bin/sh` based on compatibility requirements.
- Explain the roles of an **absolute interpreter path**, `PATH`, execution permissions, working directory, and missing interpreter cases.
- Recognize the limits of a shebang: single line, interpreter options, not a regular shell statement, and OS-dependent behavior.
- Diagnose `Permission denied`, `bad interpreter`, `No such file or directory`, `Exec format error`, and errors caused by CRLF or BOM.
- Understand why `.ps1`, `.bat`, `.cmd`, PowerShell, and Windows do not follow the Unix shebang mechanism the way Bash does.
- Write, test, and inspect a shebang script with non-critical data before deploying it to CI, containers, or production.

## 2. What Is a Shebang?

A shebang consists of the **first two characters** of a script file:

```text
#!
```

Following `#!` is typically the **path to the interpreter program** that should run the file. For example:

```bash
#!/bin/sh
```

or:

```bash
#!/usr/bin/env bash
```

On many Unix and Linux systems, when a program asks the operating system to **directly execute** a file with a valid shebang, the program loader can read the first line and hand off execution of the file to the specified interpreter.

```text
User types ./build.sh
            │
            ▼
Shell resolves path ./build.sh
            │
            ▼
Requests OS to execute the file
            │
            ▼
System detects #! at start of file
            │
            ▼
Opens the specified interpreter program
            │
            ▼
Interpreter reads and runs build.sh contents
```

Example file:

```bash
#!/usr/bin/env bash
printf 'Đây là script Bash\n'
```

When the file is run **directly** via a mechanism that supports shebangs, the system may invoke `/usr/bin/env` with a request to find `bash`, and Bash then reads the script contents. Within Bash, the `#!...` line looks like a comment starting with `#`, yet its interpreter-selection meaning occurs **before Bash reads the script**.

### 2.1. What Processes the Shebang?

There are two perspectives:

1. **The caller** (terminal shell, launcher app, CI runner, etc.) decides how the file is invoked.
2. **The operating system's or launcher's file execution mechanism** decides whether to interpret the `#!` prefix to launch the interpreter.

On Linux, the kernel's program execution mechanism supports scripts with a shebang. On other Unix systems, exact behavior and limits may vary. **The shebang is not fully standardized by POSIX as a universal shell syntax**, and Windows does not use the same native mechanism either.

More importantly: **if you directly invoke `bash script.sh`, Bash has already been chosen beforehand**, so the OS does not need to rely on the script's shebang to select Bash.

## 3. Four Ways of Running the Same File Are Not Equivalent

Suppose you have `demo.sh` in the current directory, and the file starts with:

```bash
#!/usr/bin/env bash
```

Distinguish among them:

| Invocation | What Is Selected First to Process Contents? | Does Shebang Decide the Interpreter? | Notes |
| --- | --- | --- | --- |
| `./demo.sh` | Platform file execution mechanism | **Yes**, if supported and file is executed directly | Usually requires execute permission on Unix |
| `bash demo.sh` | The `bash` program found and run by the shell | **No** | Bash reads the file as script input |
| `sh demo.sh` | The `sh` program found and run by the shell | **No** | May not understand Bash-specific features |
| `source demo.sh` | **Current shell** (in Bash) | **No** | Runs in current context; can change variables/cwd |
| `. ./demo.sh` | **Current shell** (POSIX `.` syntax) | **No** | Watch path resolution and variable scope |

This is the core point of the lesson: **the presence of a shebang does not force users to run via it when they have already chosen an interpreter through explicit invocation**.

### 3.1. The `./demo.sh` Case

```bash
./demo.sh
```

The `./` prefix is a relative path to the file in the current working directory. The shell prepares to launch **that exact file**, rather than searching `PATH` directories for a file of the same name.

If there is a valid shebang and the platform mechanism supports it, the specified interpreter executes the script. On Unix, the file usually must be marked with **execute permission** for the current user.

Example:

```bash
chmod +x -- demo.sh
./demo.sh
```

`chmod +x` changes file permissions on systems supporting Unix permissions. Apply it only to **your own script files** or files you are permitted to modify; never blindly run `chmod` on system files.

### 3.2. The `bash demo.sh` Case

```bash
bash demo.sh
```

The shell invokes the `bash` program (if the name `bash` is found by the shell's command lookup rules). **Bash itself opens and reads** the specified `demo.sh` file, so the file normally only needs to be readable; the `+x` permission on the script file itself **is not a requirement** for this invocation.

Changing the shebang at the top of the file to `#!/bin/sh` **does not cause** `bash demo.sh` to switch to `sh`. The interpreter already selected is Bash. To Bash, the first line is a comment.

### 3.3. The `sh demo.sh` Case

```bash
sh demo.sh
```

This invocation selects the `sh` program, **ignoring a shebang requesting Bash**. On some Linux systems, `/bin/sh` points to Dash or another shell distinct from Bash; on other systems, `sh` may be Bash running in POSIX compatibility mode or a separate implementation.

If the script uses Bash arrays or `[[ ... ]]`, calling `sh demo.sh` **is non-portable and may fail**. Do not run `sh script.sh` just because a file ends in `.sh` if the author intended Bash.

### 3.4. The `source demo.sh` or `. ./demo.sh` Case

```bash
source ./demo.sh
# or, when the current shell supports POSIX syntax:
. ./demo.sh
```

`source` in Bash and the POSIX `.` command instruct the shell to **read and execute the contents in the current shell context**, instead of spawning a new independent interpreter based on the shebang.

Consequences to remember:

- The script can **modify variables**, functions, shell options, `PATH`, working directory, or traps of the active session.
- Calling `exit` inside a sourced file can **terminate the active shell itself**.
- The shebang is not used to select a different shell when sourcing; if you source Bash code into a shell that does not support Bash syntax, the contents can still fail.

Therefore, only `source` files **explicitly designed** to run in the current session, such as trusted configuration or function definition files. Never source an arbitrary script as a way to "fix a permission error."

## 4. Direct-Path Shebang: `#!/bin/bash`

A common choice:

```bash
#!/bin/bash
```

This requests the interpreter at the **absolute path** `/bin/bash`. This has advantages if the target machine actually has Bash at that location:

- Does not depend on resolving the name `bash` in the caller's `PATH`.
- Can reduce the risk of running the wrong interpreter due to an inappropriate `PATH`.
- Easy to identify which program will be invoked when the interpreter path is fixed.

However, **that path does not exist on every machine**. Some environments have Bash at `/usr/bin/bash`; some minimal containers do not install Bash; and some Unix systems use another shell as the default shell.

Example:

```bash
#!/bin/bash
printf 'BASH_VERSION=%s\n' "$BASH_VERSION"
```

When the kernel tries to launch a script whose `/bin/bash` interpreter does not exist, the direct command can fail even though **the script file itself still exists**. What needs fixing may be the **interpreter path**, not the script file path.

### 4.1. An Absolute Path Does Not Mean a Fixed Version

Even when `/bin/bash` exists, that binary may be a different Bash version from the development machine or get updated by the OS. If a script needs features introduced in a specific version, check the version requirement **during testing/initialization** and document the runtime requirement.

Bash example:

```bash
#!/bin/bash

if (( BASH_VERSINFO[0] < 4 )); then
  printf 'Script này cần Bash 4 trở lên\n' >&2
  exit 2
fi
```

This is an example requirement of **a hypothetical script**, not a rule that every Bash script needs Bash 4. Much of Bash 3.2 still works well on macOS; base version constraints on **the features actually used**.

## 5. `env`-Based Shebang: `#!/usr/bin/env bash`

Another option:

```bash
#!/usr/bin/env bash
```

In this model:

1. The execution mechanism invokes **`/usr/bin/env`**.
2. `env` searches for a program named `bash` according to the active `PATH` environment.
3. `env` hands off execution to the discovered Bash and passes the script file for Bash to run.

```text
./demo.sh
    |
    v
Read shebang: /usr/bin/env bash
    |
    v
/usr/bin/env
    |
    +--- read PATH: /opt/tools/bin:/usr/local/bin:/usr/bin:...
    |
    +--- search for "bash" in PATH
    |
    v
Bash found -> reads demo.sh
```

**Advantage:** avoids hardcoding a specific `bash` path when Bash may be installed in different locations across environments. This is a common choice in projects that need to run across multiple Unix systems.

**Limitations to control:**

- Requires the `env` program at **specifically `/usr/bin/env`**; this path is widespread but not strictly guaranteed.
- `PATH` must be able to find Bash. If Bash is not installed or `PATH` omits Bash's directory, the shebang will not make the script run.
- **`PATH` ordering determines which Bash is chosen**. If an untrusted directory precedes a trusted directory, there is a risk of running an unintended executable with the same name.
- `env` does not guarantee a Bash version, create a minimal environment, or lock dependencies.

### 5.1. `PATH` in `env` Is a Process Environment Variable, Not a Constant

Observe in Bash:

```bash
printf 'PATH=%s\n' "$PATH"
command -v bash
command -v env
```

`command -v` shows how the current shell resolves command names. It is useful for investigation, yet **does not prove the kernel will use those exact paths in every service or CI**, because the runtime environment can differ.

If a wrapper or service sets a custom `PATH`, `#!/usr/bin/env bash` may select a different Bash than your terminal. When strict behavior is required, prefer a verified interpreter path or a deployment environment with a clearly managed PATH.

### 5.2. `env` Is Not Bash

In:

```bash
#!/usr/bin/env bash
```

`env` is **the program in the shebang's interpreter position**, while `bash` is **the program name `env` is asked to run**. Do not misunderstand this syntax as the kernel searching PATH for Bash itself; `env` performs that lookup step.

In:

```bash
#!/bin/bash
```

the kernel/execution mechanism uses `/bin/bash` directly without needing `env` to locate `bash`.

## 6. `#!/bin/sh` and POSIX Syntax Scope

For scripts intentionally adhering to POSIX `sh` syntax:

```sh
#!/bin/sh

name='world'
printf 'Hello, %s\n' "$name"
```

The file should avoid Bash-only features, for example:

```bash
items=('red' 'blue')         # Bash array, not part of POSIX sh
[[ -f "$file" ]]             # [[...]] conditional, not part of POSIX sh
for ((i=0; i<3; i++)); do   # Bash-style arithmetic for loop
  printf '%s\n' "$i"
done
```

In a POSIX script, you can use:

```sh
#!/bin/sh

for item in red blue; do
  printf 'item=%s\n' "$item"
done
```

The chosen interpreter and syntax must **match**. If you need Bash arrays, `[[ ... ]]`, `PIPESTATUS`, or `shopt`, explicitly declare the Bash requirement; do not keep a `/bin/sh` shebang and expect those constructs to work across all Unix systems.

### 6.1. `/bin/sh` Is Not Necessarily Bash

On many Linux machines, `/bin/sh` may be a symlink to Dash or another POSIX-compatible shell. On other systems, it may be Bash in a particular mode.

There is no rule stating "a file ending in `.sh` is definitely Bash." **The actual interpreter name and invocation method** are what matter.

### 6.2. The Shebang and the Current Shell's Behavior Are Separate Issues

If you run:

```bash
bash ./posix-script.sh
```

Bash reads the file even if the first line is `#!/bin/sh`. Conversely:

```bash
sh ./bash-script.sh
```

does not automatically use Bash simply because the file says `#!/usr/bin/env bash`. The invocation command already selected the shell to read the file.

## 7. Conditions for `./script` to Run Directly on Unix

A valid shebang **is not enough**. At least four layers must be checked:

1. **Correct file path:** does `./demo.sh` exist in the working directory?
2. **Execute permission:** is the current user permitted to execute the file under Unix permissions/ACLs?
3. **Interpreter exists and can run:** is the path in the shebang valid, and does the executable have sufficient permissions and match the platform?
4. **Suitable runtime environment:** are `PATH`, libraries, helper commands, and resource read permissions available?

Inspection example:

```bash
ls -l -- ./demo.sh
test -r ./demo.sh && printf 'Tệp có thể đọc\n'
test -x ./demo.sh && printf 'Tệp có quyền thực thi phù hợp\n'
```

`test -x` checks permissions/access according to environment rules, **not guaranteeing that the interpreter or all internal dependencies will succeed**.

### 7.1. `chmod +x` Only Grants Execute Capability, It Does Not Fix a Shebang

```bash
chmod +x -- ./demo.sh
```

If the file has a shebang pointing to a non-existent path, the command above will not make the interpreter appear. Conversely, if the file lacks `+x` yet is readable, you can run:

```bash
bash ./demo.sh
```

**provided** the contents are truly Bash-compatible. That does not mean you fixed direct execution permission; you merely **chose another method** to open and read the file.

### 7.2. `noexec` and Filesystem Policies

A partition or mount with the **`noexec`** option can refuse direct execution of files from it even if file permissions show `x`. In that case:

```bash
./demo.sh
```

may fail, while:

```bash
bash ./demo.sh
```

can read the script if policy allows. However, **you should not use direct interpreter invocation to bypass the security policy** of an unauthorized environment. When legitimate deployment is needed, follow mount policies and approved execution locations.

## 8. Filenames, Extensions, and `PATH` Do Not Govern Shebangs the Same Way

On Unix, extensions like `.sh`, `.bash`, or **no extension at all** are not mandatory signals for the kernel to pick Bash.

```text
deploy             # Could be a script with a Bash shebang
build.sh           # Could be a POSIX sh script, Bash script, or plain text file
report.py          # Can run directly if it has a valid Python shebang
```

The shebang **lives inside the file contents**, while execute permission and invocation method determine whether the file is launched directly.

### 8.1. `./tool` Differs from `tool`

```bash
./tool
tool
```

`./tool` refers to a file **in the current directory**. Meanwhile, `tool` without a `/` may be resolved by the shell as an alias, function, builtin, or via `PATH` lookup.

```bash
type -a tool
command -v tool
```

In Bash, these two commands show how the shell currently identifies the command name; `command -v` can return an alias, function, or builtin, not always a file path.

Therefore, when running a known script, prefer **an explicitly specified path**. Do not assume a bare command name will select the file in the working directory.

### 8.2. Name Collisions and Untrusted `PATH`

If a script calls other utilities by short names:

```bash
#!/usr/bin/env bash
grep 'ERROR' app.log
```

then both selecting **the initial Bash** and selecting **`grep` inside** can be affected by PATH (at different steps). A shebang does not create a sandbox, verify dependency integrity, or protect against spoofed executables in higher-priority directories.

For privileged scripts or scripts running in CI, control `PATH`, executable sources, and write permissions on tool directories. Do not execute untrusted scripts just because they have a valid-looking shebang.

## 9. Missing Shebang: Why Can Results Differ?

Suppose a script contains:

```sh
printf 'hello\n'
```

but **lacks a first `#!` line**. The result when run directly is not guaranteed to be identical across platforms and callers:

- Low-level Unix/Linux execution mechanisms may return an error like **`ENOEXEC` / `Exec format error`** because the file has no recognized executable format.
- Some **interactive shells or high-level APIs** may have a fallback mechanism: trying to read the file as a shell script or invoking an appropriate shell.
- Other programs invoking execution via direct APIs may **not fall back** and immediately fail.

Therefore, do not rely on `./script` happening to work in one terminal when a shebang is missing. It can fail in CI, a service manager, cron, or when invoked from another programming language.

### 9.1. A Valid Shell File Is Not Necessarily a Valid Executable

Two checks answer different questions:

```bash
bash -n ./demo.sh
```

Checks syntax according to Bash (without executing the script body normally), yet **does not prove** the file has a shebang, `+x`, a valid interpreter path, or required resources.

```bash
./demo.sh
```

Is an actual execution if the environment allows; **it can produce side effects** from the script contents. Run it only after inspecting the contents and when authorized to execute.

## 10. Limits of the Shebang Line and Interpreter Arguments

A shebang is not an ordinary shell command. The system's `#!` handler usually has its own rules for splitting the interpreter and argument part, **not applying full Bash quoting, variable expansion, redirection, or pipeline syntax**.

Example:

```bash
#!/bin/bash -e
```

On systems supporting interpreter options after the path, `-e` may be passed as an argument to Bash. However, **the number of arguments and how arguments after the path are split** vary by OS and implementation.

### 10.1. Multi-Argument Pitfall with `/usr/bin/env`

Do not assume:

```bash
#!/usr/bin/env bash -e
```

is equivalent to typing `env bash -e` in a shell. On common Linux systems, the `bash -e` portion after the interpreter path may be passed as **a single argument string** to `env`. As a result, `env` may try to find a program literally named `bash -e` and report that it does not exist.

If `env` supports **`-S` (split-string)**, you can write:

```bash
#!/usr/bin/env -S bash -e
```

to instruct `env` itself to split the argument string according to `env -S` rules. However, **`env -S` is not available on every system or version**; do not assume it is POSIX-portable.

### 10.2. Maintainable Approach: Simple Shebang, Configure Inside the Script

In a Bash script:

```bash
#!/usr/bin/env bash

set -u
set -o pipefail

printf 'Bắt đầu công việc\n'
```

The shebang selects only **Bash**, while shell options are placed inside the script body as needed. When using `set -e`, you must know its exceptions inside `if`, `while`, pipelines, functions, and command substitutions; do not enable it merely because a template included it.

For Bash-dependent options, verify the Bash version on the target environment. Do not copy `set -o pipefail` verbatim into a `#!/bin/sh` script if `sh` does not support it.

### 10.3. Do Not Arbitrarily Put Variables, Quotes, or Redirections in a Shebang

Lines such as:

```text
#!$HOME/bin/bash
#!/usr/local/bin/bash > /tmp/script.log
#!/path with spaces/bash
```

**do not mean what an equivalent Bash command would mean**. The kernel/launcher does not expand `$HOME`, does not treat `>` as stdout redirection, and is not required to honor shell-style quotes to resolve paths containing spaces.

If complex environment setup is required, use a trusted wrapper or put the logic in the script body; do not try to turn the shebang into a mini shell command.

### 10.4. Length Limits

Shebang processors typically limit **the number of bytes inspected at the beginning of a file or the length of the interpreter line**. Exact limits depend on OS and version, so do not hardcode a universal limit. Keeping the shebang short—a single interpreter with at most a couple of options—is more portable.

## 11. CRLF, BOM, and Invisible Characters That Break Shebangs

A file may look right in an editor yet contain bytes that prevent the execution mechanism from recognizing the interpreter:

### 11.1. The Shebang Must Be at the Actual Start of the File

A blank line before `#!` or a **UTF-8 BOM** (`EF BB BF`) at the start of the file can make the first bytes **no longer `#!`**, preventing the system from recognizing the shebang.

Correct:

```text
byte 1: #   byte 2: !
```

Incorrect for `#!` recognition at start of file:

```text
UTF-8 BOM followed by #!
```

When the system fails to recognize the shebang, fallback behavior may depend on the caller; hence you must inspect **actual bytes**, not just how lines appear in an editor.

### 11.2. Windows CRLF Can Append `\r` to the Interpreter

A Unix shell script with **CRLF** line endings may actually contain the shebang:

```text
#!/usr/bin/env bash\r\n
```

On some systems, the **carriage return `\r`** becomes part of the interpreter name or argument, producing an error like:

```text
/usr/bin/env: 'bash\r': No such file or directory
```

With `#!/bin/bash` and CRLF, the message may mention an interpreter path ending in `^M`.

**Fix:** convert line endings of the **script text** to **LF** using an editor or an approved conversion tool, re-verify the shebang, and test again. Do not blindly apply text conversion to binary files.

### 11.3. Inspecting the First Line and Bytes on Unix

When invisible characters are suspected:

```bash
# Display the first line; control-character escaping depends on sed implementation.
sed -n '1l' ./demo.sh

# View the first few bytes in hex (if od is available).
od -An -tx1 -N 32 ./demo.sh
```

A simple LF Bash shebang starts with bytes `23 21` (ASCII codes for `#` and `!`). If you see `ef bb bf 23 21`, the file has a leading BOM; if the first line ends with `0d 0a`, it has CRLF.

`sed` and `od` are examples of Unix tools; exact output depends on version and locale. On Windows, bytes can be inspected with PowerShell or an editor showing encoding and line endings.

## 12. Distinguishing Shebang, `$SHELL`, and the Current Shell

Three questions are frequently conflated:

1. **Which interactive shell does the user currently have open?**
2. **What default login shell is recorded in the user's configuration?**
3. **Which interpreter program is actually executing this script?**

They do not necessarily share the same answer.

Example inside a Bash script:

```bash
#!/usr/bin/env bash

printf 'BASH_VERSION=%s\n' "$BASH_VERSION"
printf 'SHELL=%s\n' "${SHELL-}"
printf 'argv0=%s\n' "$0"
```

`BASH_VERSION` is a Bash-specific variable when the code is executing under Bash. The **`SHELL` environment variable typically describes the login shell or a value passed by the environment**, not an authoritative identifier of the current process's interpreter. `"$0"` typically represents the name/path with which the script was invoked in normal execution, not an immutable interpreter identifier.

### 12.1. Using `$0` and `BASH_SOURCE` Appropriately

In Bash, when a file is **sourced**, `$0` typically retains the value of the parent shell or script, whereas `${BASH_SOURCE[0]}` can be used to reference the Bash file currently being read.

```bash
printf 'argv0: %s\n' "$0"
printf 'BASH_SOURCE: %s\n' "${BASH_SOURCE[0]}"
```

This is **Bash-specific** syntax. Do not use `${BASH_SOURCE[0]}` in a `#!/bin/sh` script that needs to be portable.

Even `${BASH_SOURCE[0]}` can be a relative path; safely determining the script directory still requires accounting for symlinks, working directory, and how the script was invoked. **A shebang does not automatically provide a normalized project directory path.**

### 12.2. A Shebang Does Not Force Bash into Interactive/Login Mode

A script run directly by the Bash interpreter is usually **non-interactive**; it does not behave like a login terminal just because the shebang points to Bash.

Profile files, `BASH_ENV`, aliases, shell options, and functions are loaded or omitted depending on the **actual execution mode**. Do not rely on personal aliases in `.bashrc` for a CI script to work. Declare required dependencies in the script or runtime environment.

## 13. Windows, CMD, and PowerShell Select Programs Differently

On Windows, running `.exe`, `.bat`, `.cmd`, or `.ps1` files follows mechanisms different from Unix shebangs:

| Environment | Example | How the Execution Program Is Selected |
| --- | --- | --- |
| **Bash on Unix/WSL** | `./demo.sh` | File execution mechanism can use the shebang |
| **PowerShell on Windows** | `.\demo.ps1` | PowerShell handles the script by syntax/extension and execution policy |
| **Explicit PowerShell** | `pwsh -File .\demo.ps1` | `pwsh` is invoked directly to read the file |
| **CMD on Windows** | `demo.cmd` | `cmd.exe` processes batch/cmd under Windows rules |
| **Git Bash on Windows** | `./demo.sh` | Git Bash runtime/launcher layer; do not assume identical behavior to the Linux kernel |

**Do not assume** Windows will read `#!/usr/bin/env bash` at the top of a `.sh` file and automatically run Bash the Linux way. If you are in Windows Terminal, you need to know **whether the tab is running CMD, PowerShell, Git Bash, or WSL Bash**.

### 13.1. PowerShell on Windows

File `demo.ps1`:

```powershell
param(
    [string]$Name = 'world'
)

Write-Output "Hello, $Name"
```

Can be run explicitly:

```powershell
pwsh -File .\demo.ps1 -Name 'world'
```

If a machine only has Windows PowerShell 5.1 without PowerShell 7+ installed, the explicit executable is typically `powershell.exe` instead of `pwsh`. Running `.\demo.ps1` inside a PowerShell session is also subject to **Windows execution policy** and system permissions. Execution policy is not a security sandbox and cannot replace inspecting the script's origin.

Placing a Unix shebang line inside a `.ps1` file does not make Windows replace PowerShell with Bash during a normal `.ps1` invocation.

### 13.2. PowerShell on Unix Can Use a Shebang

On Unix systems with PowerShell installed:

```powershell
#!/usr/bin/env pwsh
Write-Output 'Hello from PowerShell'
```

If the file has execute permission and `pwsh` is found on PATH, the Unix shebang mechanism can launch PowerShell to read the file. On native Windows, however, `#!` must not be treated as a universal interpreter selector.

Do not assume `.ps1` will run on every system merely because it has a shebang: it still requires the interpreter, permissions, compatible PowerShell syntax, and the proper environment.

### 13.3. CMD and `.bat` / `.cmd` Extensions

A `demo.cmd` file may contain:

```bat
@echo off
echo Hello from CMD
```

It runs in CMD using batch mechanics. Do not add a Unix shebang to the top of a `.cmd` file and expect CMD to understand `#!`. In CMD/Windows, command name resolution also depends on path, file extension, `PATHEXT`, and launch context.

### 13.4. WSL Is Not "PowerShell Running Bash"

When you open WSL Bash, scripts on the Linux filesystem are governed by Linux mechanisms and Unix shebangs. When you run `.ps1` with PowerShell on Windows, the script is governed by PowerShell/Windows mechanisms. One machine can host both environments, but they **do not share all executable rules, line endings, paths, and environment variables**.

## 14. Shebangs in CI, Containers, Cron, and Services

Production failures often come not from the `#!` line in isolation, but from **a runtime environment that differs from a laptop**.

### 14.1. Minimal Containers May Lack Bash

A small image may have `/bin/sh` without `bash`. With:

```bash
#!/usr/bin/env bash
```

if PATH cannot locate `bash`, the script fails before running its body. There are three valid solutions:

1. Rewrite the script to be **truly POSIX `sh`-compatible** and use the appropriate interpreter.
2. Install Bash as an **explicitly declared dependency** of the image.
3. Use an image/runtime verified to include Bash and the required version.

Do not merely change the shebang to `/bin/sh` if the script still uses arrays, `[[ ... ]]`, or Bash-specific features.

### 14.2. CI May Use a Shell Different from the Shebang

A CI system may configure:

```text
runner invokes: sh -c '<a command snippet>'
```

or write the step contents to a temporary file and run it with a shell selected by the runner. When a shell is explicitly specified in CI configuration, **do not assume a shebang inside an inline YAML/script block overrides that choice**.

Conversely, when CI invokes an executable file by path (`./script.sh`), the shebang can participate in selecting the interpreter. Read your runner's mechanics and test in **the actual image and OS**.

### 14.3. Cron/Services and Minimal Environments

Cron, a service manager, or a daemon may set:

- A very short `PATH` or one different from an interactive terminal.
- A working directory different from the script's directory.
- Different user, file permissions, and read permissions than a dev session.
- None of the aliases or profiles your interactive shell previously loaded.

If using `#!/usr/bin/env bash`, that environment's own PATH must locate Bash. If using the direct path `/bin/bash`, the interpreter must exist at that location. **A shebang does not configure PATH for other commands inside the script.**

### 14.4. Use Controlled Interpreters When Privileged

For administrative tasks or environments shared with other users, resolving the interpreter and tools from **PATH directories writable by untrusted users** is risky. Execute permission on a script does not make its contents trustworthy. Controlled absolute paths, version management, and file permission policies must all be checked beyond the shebang.

## 15. Safe Practice: Writing and Running a Script in a Temporary Directory

The practice snippet below is for **Bash on Unix** with `mktemp`, `chmod`, and `/usr/bin/env`. It only creates a script in a temporary directory created by the test itself, prints output, and cleans up. It does not touch system or project files.

```bash
(
  demo_dir="$(mktemp -d)" || exit 1
  trap 'rm -r -- "$demo_dir"' EXIT

  script="$demo_dir/demo.sh"

  # Quotes around 'SCRIPT' preserve $#, $0, and $BASH_VERSION
  # in the generated script; the parent shell does not expand them beforehand.
  cat > "$script" <<'SCRIPT'
#!/usr/bin/env bash
printf 'Đang chạy bằng Bash: %s\n' "$BASH_VERSION"
printf 'Số đối số: %d\n' "$#"
printf 'argv0: %s\n' "$0"
for arg in "$@"; do
  printf 'arg=<%s>\n' "$arg"
done
SCRIPT

  printf '%s\n' '--- 1. Bash tường minh ---'
  bash "$script" 'một đối số' ''

  printf '%s\n' '--- 2. Chạy qua shebang ---'
  chmod +x -- "$script"
  "$script" 'một đối số' ''
)
```

Typical output:

```text
--- 1. Bash tường minh ---
Đang chạy bằng Bash: 5.x...
Số đối số: 2
argv0: /tmp/.../demo.sh
arg=<một đối số>
arg=<>
--- 2. Chạy qua shebang ---
Đang chạy bằng Bash: 5.x...
Số đối số: 2
argv0: /tmp/.../demo.sh
arg=<một đối số>
arg=<>
```

The Bash version and temporary path **are machine-dependent**. Both invocations may print similar output in this example, yet **the interpreter-selection path differs**:

- `bash "$script"`: Bash was chosen explicitly; the shebang is only a comment line.
- `"$script"`: the system uses the shebang to select the interpreter; `/usr/bin/env` looks up Bash via `PATH`.

`"$@"` in the script preserves **both arguments**, with the last argument being an empty string. Quoting the here-document delimiter `<<'SCRIPT'` prevents the file-creating shell from expanding variables in the body; this illustrates quoting and I/O streams working together with script structure.

### 15.1. Why Does the Practice Use a Subshell?

`(...)` wrapping the entire demo is a **Bash subshell**:

- The `demo_dir` and `script` variables do not alter the parent shell.
- The `EXIT` trap applies only within that demo context.
- Removing the temporary directory applies only to the `demo_dir` value returned by `mktemp -d` after successful creation.

Do not copy `rm -r` outside a temporary directory context without verifying and checking the exact target path.

## 16. Diagnostic Workflow When a Shebang Fails

When a script fails right at startup, check in this order:

1. **How are you invoking the script?** `./script`, `bash script`, `sh script`, `source`, or via CI? A shebang can only select an interpreter in invocation paths **relying on direct file execution**.
2. **Does the file exist at that path?** Check the working directory and distinguish `./script` from a command name looked up via `PATH`.
3. **Is direct execution permitted?** Check file permissions and filesystem/mount; do not arbitrarily `chmod` files you do not own/manage.
4. **Does the shebang line truly begin at byte 0?** Check for BOM, blank lines, or invisible characters.
5. **Are line endings correct?** CRLF can inject `\r` into the interpreter path or argument.
6. **Does the interpreter path exist?** Are `/bin/bash` or `/usr/bin/env` present in the real runtime?
7. **If using `env`, does PATH find the program?** Check the interpreter name and PATH order in **the exact failing environment**.
8. **Does the script body match the interpreter?** Bash arrays, `[[ ]]`, and `shopt` should not be run under an unsupported `sh`.
9. **Are external dependencies missing?** PATH, utility programs, locale, access permissions, and libraries may be absent.
10. **Capture exit codes and error messages from both launcher and interpreter.** Do not let a debug command overwrite `$?` before checking it.

### 16.1. Checks That Do Not Execute the Script Body

In Unix/Bash:

```bash
# Check permissions and size
ls -l -- ./demo.sh

# Display the first line accurately, watching for CRLF/BOM
sed -n '1l' ./demo.sh

# To inspect the first bytes
od -An -tx1 -N 32 ./demo.sh

# Check syntax according to Bash (without running the body as usual)
bash -n ./demo.sh
```

`bash -n` checks Bash syntax, **not confirming that the script has execution permissions, that the interpreter exists, or that syntax is valid in another shell**. For POSIX `sh` scripts, use appropriate tools/`sh -n` and test on target shells.

### 16.2. Looking Up the Interpreter in the Current Environment

```bash
command -v bash
command -v sh
test -x /usr/bin/env && printf 'env executable có mặt\n'
```

A `command -v bash` result in your terminal does not mean cron or a container shares the same `PATH`. When investigating a real failure, run checks **in the environment where the script fails**, if permitted.

## 17. Common Errors Table

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `./script.sh: Permission denied` | Missing `+x` permission, ACL, or `noexec` filesystem | Check permissions and mount policies; change only if authorized |
| `bad interpreter: No such file or directory` | Wrong interpreter path, interpreter not installed, or `\r` in shebang | Inspect first line/bytes and interpreter path |
| `/usr/bin/env: bash: No such file or directory` | `env` ran but could not find `bash` in active PATH | Check PATH, install proper interpreter |
| `/usr/bin/env: 'bash\r': ...` | CRLF on shebang line | Convert line endings to LF, inspect bytes |
| `Exec format error` | File lacks supported executable format/shebang, or other format error | Check leading bytes, format, and invocation |
| `bash script.sh` works, `./script.sh` fails | Different conditions: `+x`, interpreter path, shebang, `noexec` | Compare permissions, paths, and environment |
| `./script.sh` works, `sh script.sh` fails | `sh` does not support Bash-specific syntax | Use the right interpreter or rewrite in POSIX |
| `source script.sh` alters terminal `PATH`/cwd | Source runs in the current shell | Only source trusted config files designed for this |
| CI reports syntax error while laptop works | CI uses `sh` while script needs Bash, or Bash version differs | Inspect runner config and interpreter version |
| Container reports missing `bash` | Image lacks Bash or PATH is wrong | Declare dependency/image or write POSIX sh |
| Script works with full path but fails with bare name | Alias/function/PATH rules pick a different target | Use an explicit path, inspect `type -a` |
| Script with leading BOM fails direct execution | Leading bytes are no longer `#!` | Save as UTF-8 without BOM and LF |
| Using `#!/usr/bin/env bash -e` fails | `env` receives the rest as one argument per shebang parser | Use a simple shebang; if needed, verify `env -S` support |
| PowerShell will not run `.ps1` | Policy, permissions, invocation method, or PowerShell edition | Check `Get-Help about_Execution_Policies`, script origin, and permissions |
| CMD does not understand `#!/bin/sh` | CMD does not implement Unix shebangs | Use the proper batch file type or invoke an installed interpreter |

## 18. Misconceptions to Avoid

### "Having `#!/usr/bin/env bash` means the current shell switched to Bash"

No. A shebang is for **direct file execution**; it does not convert an open `zsh`, `dash`, or PowerShell session into Bash. A script normally runs in a separate process/environment when executed as a program.

### "Renaming the file extension to `.sh` will make it run"

No. On Unix, file extensions do not replace the interpreter path, execute permission, or shebang mechanism. On Windows, extensions may participate in selecting a tool/association, which is still not the Unix mechanism.

### "Calling `sh myscript.sh` is the most portable way for any script"

No. That invocation **ignores the Bash requirement in the shebang** and can break Bash-specific features. Portability means the script code **conforms to the chosen shell standard**, not forcing every file through `sh`.

### "`env` in the shebang makes the script safe and pins the version"

No. It primarily **locates an interpreter via PATH**. PATH can differ across users, services, CI, and containers, so the environment must be controlled for reproducible results.

### "Running `bash file.sh` means the OS read the shebang"

No. In this invocation, Bash opens the file itself; the `#!` line is read by Bash as a comment. The OS shebang mechanism does not select the interpreter for the script file in that case.

### "A shebang is a shell statement, so variables and quotes can be used freely"

No. The `#!` syntax has its own interpreter-parsing rules; it does not expand `$HOME`, does not use `>` to redirect, and does not guarantee Bash-style quoting.

## 19. Practice Exercises with Solutions

### Exercise 1 — Predict the Interpreter by Invocation

A file `test.sh` begins with `#!/usr/bin/env bash` and contains a Bash array.

**Question:** When running `bash test.sh`, `sh test.sh`, and `./test.sh`, which one relies on the shebang?

**Answer:** `./test.sh` can rely on the shebang on Unix systems when the file has execute permission and the interpreter is available. `bash test.sh` selects Bash explicitly; `sh test.sh` selects `sh` explicitly and may fail if that shell does not support Bash arrays.

### Exercise 2 — Can a File Without `+x` Be Read?

Script `demo.sh` has valid contents and read permission, but lacks execute permission.

**Question:** Why can `bash demo.sh` run while `./demo.sh` reports Permission denied?

**Answer:** `bash demo.sh` invokes Bash first, and Bash **reads the file**; `./demo.sh` asks the OS to **directly execute the script file itself**, which normally requires `+x` permission on Unix.

### Exercise 3 — Are the Two Shebang Forms Equivalent?

```bash
#!/bin/bash
```

and:

```bash
#!/usr/bin/env bash
```

**Answer:** Not entirely. The first requires `/bin/bash` specifically; the second requires `/usr/bin/env` and lets `env` look up `bash` via PATH. Both require the interpreter to exist; the PATH-based form adds dependence on directory ordering and the risk of picking the wrong executable.

### Exercise 4 — Does a Shebang Fix Calling `sh`?

The file contains:

```bash
#!/usr/bin/env bash
items=('a' 'b')
printf '%s\n' "${items[@]}"
```

**Question:** Why can `sh file.sh` fail?

**Answer:** The explicitly invoked interpreter is `sh`, so the shebang does not alter that choice. POSIX `sh` does not support Bash indexed arrays; the script must be run with Bash or rewritten for POSIX.

### Exercise 5 — What Is Suspect About `#!/usr/bin/env bash -e`?

**Answer:** In many Unix shebang mechanisms, the entire `bash -e` string after the interpreter path can be passed as **a single argument** to `env`. Unless `env` is instructed to split the string, it may search for an executable literally named that. Prefer the simple `#!/usr/bin/env bash` shebang and place required options inside the script; use `env -S` only where supported.

### Exercise 6 — What Does CRLF Break?

A file's first line contains bytes corresponding to `#!/bin/bash\r\n`.

**Question:** Why might it report "bad interpreter" even though `/bin/bash` exists?

**Answer:** The `\r` character can be treated as part of the interpreter path, making the system look for `/bin/bash\r` instead of `/bin/bash`. Convert text script line endings to LF and inspect the leading bytes.

### Exercise 7 — Does `source` Affect the Current Session?

A script contains:

```bash
cd /tmp
export DEMO_MODE=test
```

**Question:** How does `source ./script.sh` differ from `bash ./script.sh`?

**Answer:** In Bash, `source` runs in the current context, so `cd` and `DEMO_MODE` can alter the **current shell session**. Calling `bash ./script.sh` runs inside a separate Bash process's environment, so changes to working directory or variables in the script do not directly modify the parent shell.

### Exercise 8 — Why Is `$SHELL` Not a Reliable Check?

A script running under Bash prints `SHELL=/bin/zsh`.

**Answer:** `$SHELL` is typically inherited from the user's login shell setting and does not automatically update to reflect the interpreter currently running a script. When running in Bash, `BASH_VERSION` and supported Bash syntax are better indicators; determining the actual binary path requires checking the process/environment when needed.

### Exercise 9 — Container Without Bash

A container has `/bin/sh` but not `bash`. A script has `#!/usr/bin/env bash` and Bash arrays.

**Question:** Can you simply change the shebang to `/bin/sh`?

**Answer:** No. The script uses Bash-specific syntax, so `/bin/sh` is not guaranteed to run it. You must install Bash / switch to an image with Bash, or **rewrite the entire script** for POSIX `sh` and test it.

### Exercise 10 — Script Without a Shebang and With `+x`

**Question:** Is `./script` guaranteed to run in CI just because it works in your terminal?

**Answer:** No. Your terminal caller may fall back when the format is unrecognized, whereas a direct launcher may return `Exec format error`. Add a proper shebang, choose the interpreter explicitly, and test in the actual CI environment.

### Exercise 11 — Does PowerShell on Windows Use a Bash Shebang?

**Task:** Run a `demo.ps1` file containing PowerShell syntax on Windows.

**Suggested Answer:**

```powershell
pwsh -File .\demo.ps1
```

Applies when PowerShell 7+ (`pwsh`) is installed. For Windows PowerShell 5.1, use `powershell.exe` appropriately. Windows does not automatically use Unix shebangs to choose the interpreter for `.ps1` files.

### Exercise 12 — Why Does `demo.sh` Behave Differently Between a Laptop and Cron?

**Answer:** Cron may have a different `PATH`, working directory, user, permissions, or toolset. With `#!/usr/bin/env bash`, Bash is looked up via cron's own PATH; with `/bin/bash`, the interpreter must exist at that exact path. Test in the failing environment, not only in a personal terminal.

## 20. Summary

- **The `#!` shebang directs the Unix execution mechanism to select an interpreter when executing a file directly**; it is not an ordinary shell command and does not install the interpreter.
- **Invocation method matters more than file extension**: `./script.sh` can use the shebang; `bash script.sh` and `sh script.sh` choose the shell explicitly; `source` or `.` reads the contents in the current shell.
- **`#!/bin/bash` selects a specific path**, while **`#!/usr/bin/env bash` looks up Bash via PATH**. Prefer whichever fits your environment and interpreter management policy, rather than assuming one form is universally best.
- **Shebang, script syntax, and runtime must match**: Bash-specific syntax will not automatically run on POSIX `sh`; `/bin/sh` does not mean Bash.
- **`+x` permissions, access permissions, `noexec`, CRLF, BOM, interpreter path, and `PATH`** can all determine whether a script executes directly.
- **Windows PowerShell/CMD do not execute shebangs the Linux way**; when needed, invoke `pwsh -File`/`powershell.exe` or use a `.cmd` batch file, while checking execution policy and environment.
- **For easily testable automation**, specify the interpreter explicitly, keep shebangs short, avoid cramming variables or complex quotes into the `#!` line, inspect leading bytes, and test in the actual CI/container/service before production deployment.
