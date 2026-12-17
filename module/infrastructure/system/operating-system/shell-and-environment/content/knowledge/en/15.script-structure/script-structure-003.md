# Direct Execution vs. Interpreter Invocation

## 1. A Script File Has Two Ways to Run, Not Always Equivalent

Suppose you have a file <code>hello.sh</code> containing:

~~~bash
#!/usr/bin/env bash
printf 'Hello from Bash\n'
~~~

On Linux or macOS, both of the following commands *may* print the same line:

~~~bash
./hello.sh
bash ./hello.sh
~~~

However, they differ in **who selects the interpreter**, **which permissions are checked**, **command lookup behavior**, and sometimes **which shell version** actually runs the file. If the file lacks execute permission, <code>bash ./hello.sh</code> can still run when the file is readable, whereas <code>./hello.sh</code> will normally be denied.

In PowerShell, there is a similar distinction:

~~~powershell
& './hello.ps1'
pwsh -NoProfile -File './hello.ps1'
~~~

The first line asks the **current PowerShell session** to run the script; the second launches **a separate PowerShell process** to run the file. Exit code, scope, profile, version, and execution policy may differ.

This lesson belongs to the **Script Structure** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. Understanding launch mechanics is the foundation for controlling paths, PATH, quoting, environment variables, I/O streams, pipelines, processes, and exit codes—enabling you to write Bash and PowerShell scripts that automate safely and are easy to verify in terminals, CI, and schedulers.

### Learning Outcomes

After this lesson, you will be able to:

- Distinguish **direct execution** via a file path from **explicit interpreter invocation**.
- Explain the role of a **shebang** (<code>#!</code>) and execute permission on Unix.
- Predict the differences among <code>./script.sh</code>, <code>bash script.sh</code>, <code>sh script.sh</code>, and <code>source script.sh</code>.
- Understand <code>PATH</code>, working directory, <code>$0</code>, <code>"$@"</code>, environment variables, and process boundaries.
- Identify <code>Permission denied</code>, <code>command not found</code>, <code>bad interpreter</code>, and CRLF errors.
- Choose between running <code>.ps1</code> in the current PowerShell session, via <code>pwsh -File</code>, or via <code>powershell.exe -File</code>.
- Design script entry points and propagate exit codes accurately to callers and CI.

## 2. Four Concepts to Distinguish from the Start

A **script file** contains code understood by an interpreter. An **interpreter** such as Bash or PowerShell reads that code and executes it. An **executable** may be a native binary or a script recognized by the operating system/host for launch.

| Concept | Role | Example |
| --- | --- | --- |
| Script | Source code contents | <code>build.sh</code>, <code>build.ps1</code> |
| Interpreter | Program that understands the file's language | <code>bash</code>, <code>sh</code>, <code>pwsh</code> |
| Shebang | First line specifying the interpreter on compatible Unix systems | <code>#!/usr/bin/env bash</code> |
| Execution permission | OS permission allowing a file to be run by path | <code>chmod u+x ./build.sh</code> |
| Command lookup | Rules for resolving a command name via PATH and shell command type | <code>command -v bash</code>, <code>Get-Command pwsh</code> |
| Process | Execution unit with environment, stdin/stdout/stderr, PID, and exit code | Child Bash, new <code>pwsh</code> process |

In particular, avoid three false equivalences:

1. **A filename ending in <code>.sh</code> does not force the OS to use Bash.** On Unix, the extension does not decide the interpreter; the shebang or invocation method is the primary factor.
2. **Permission to read a file does not mean permission to execute it.** Those are two independent permissions on Unix.
3. **Running a script does not mean "read and paste the lines into the current shell."** Running in a child process differs from sourcing into the current shell itself.

## 3. Overview of Launch Paths

~~~mermaid
flowchart TD
    A["User requests running a script"] --> B{"How is it invoked?"}
    B -->|"./script.sh"| C["Shell asks OS to execute file"]
    B -->|"bash script.sh"| D["Shell finds and runs bash"]
    B -->|"source script.sh"| E["Current shell reads file as shell code"]
    C --> F["OS checks execute permission and recognizes shebang"]
    F --> G["Interpreter specified by shebang"]
    D --> H["Bash opens file and interprets contents"]
    G --> I["Script runs in appropriate process/environment"]
    H --> I
    E --> J["Script affects current shell"]
~~~

The diagram simplifies the flow in Unix and Bash. **If the file lacks a valid shebang**, some shells may retry executing the file as a shell script after the OS returns an exec format error; that behavior depends on the shell and context and **should not be relied on as a stable contract**.

Quick selection table:

| Invocation | What Decides the Language? | Requires <code>+x</code> on Script File? | Execution Environment |
| --- | --- | --- | --- |
| <code>./job.sh</code> | Shebang, file format, or shell fallback depending on system | Usually **yes** on Unix | Usually a separate process |
| <code>bash ./job.sh</code> | **Bash explicitly specified** | **No**; must be readable | Newly invoked Bash |
| <code>sh ./job.sh</code> | **Specific <code>sh</code> program** | No; must be readable | Newly invoked <code>sh</code> shell |
| <code>source ./job.sh</code> | **Current Bash shell** | No; must be readable | **Same current shell** |
| <code>. ./job.sh</code> | **Current shell** (via dot builtin in appropriate context) | No; must be readable | **Same current shell** |

For PowerShell examples, read sections 12–15, since Windows does not follow Unix shebang execution rules.

## 4. Direct Execution on Unix: ./script.sh

Suppose the file contains:

~~~bash
#!/usr/bin/env bash
printf 'Hello\n'
~~~

In the directory containing the file:

~~~bash
chmod u+x ./hello.sh
./hello.sh
~~~

Step by step at a high level:

1. The shell receives a **path containing a <code>/</code>**: <code>./hello.sh</code>. It does not need to search PATH for <code>hello.sh</code>.
2. The shell asks the OS to launch the file.
3. The OS checks permissions and executable format; when the script has a valid shebang, it uses the specified interpreter.
4. The interpreter opens the script, executes its commands, and returns the exit status to the caller.

The shebang <code>#!/usr/bin/env bash</code> typically uses <code>env</code> to find <code>bash</code> via the launch environment's PATH. That is **not** a guarantee of any specific Bash version; if PATH differs, the discovered interpreter may differ as well.

### 4.1. Why Use ./ Instead of Just the Filename?

~~~bash
./hello.sh
hello.sh
~~~

- <code>./hello.sh</code>: specifies a relative path to the file in the current directory.
- <code>hello.sh</code>: is a **command name without a slash**. Bash performs command lookup across functions, builtins, and PATH; the current directory is **not automatically in PATH** under standard configurations.

If you want to invoke it by name from multiple directories, install the script into an appropriate directory on PATH, or provide an explicit path. Do not add <code>.</code> to PATH just for convenience when running files in the current directory: doing so can cause an unfamiliar file of the same name in an untrusted directory to execute unexpectedly.

### 4.2. The ./ Prefix Does Not Change the Working Directory

A common misconception:

~~~bash
./scripts/build.sh
~~~

This line **does not automatically change the current working directory to <code>scripts/</code>**. Unless the script explicitly changes directories, relative paths inside it are resolved from the **process's working directory at runtime**, not from the directory containing the file.

For example, if the script opens <code>./config.json</code>, it may look for that file in whichever directory you ran it from, not always beside <code>build.sh</code>.

## 5. Invoking Through an Interpreter: bash script.sh

Instead of asking the OS to execute the script file directly:

~~~bash
bash ./hello.sh
~~~

Here the shell locates and runs the **Bash program**. The invoked Bash itself opens and reads <code>./hello.sh</code> as source code, subject to file read permissions. The shebang line in the contents is treated by Bash as a comment (since it starts with <code>#</code>); it **does not re-select the interpreter**.

### 5.1. Execute Permission on the Script File Is Not Required

Example on Unix:

~~~bash
chmod u-x ./hello.sh

bash ./hello.sh
./hello.sh
~~~

If the file remains readable, the first command succeeds via Bash. The second usually fails because the file lacks execute permission. This experiment **modifies file permissions**; run it only on exercise files you control, never on important files.

Note: parent directory access, ACLs, mount options like <code>noexec</code>, OS security policies, and user permissions can still affect the result. <code>bash script.sh</code> is not a way to bypass read permissions or system security policies.

### 5.2. Explicit Interpreter Ignores Shebang Language Selection

Suppose <code>demo.sh</code> contains:

~~~bash
#!/bin/sh
printf 'Hello\n'
~~~

- <code>./demo.sh</code> on Unix with a valid shebang invokes <code>/bin/sh</code>.
- <code>bash ./demo.sh</code> invokes Bash, even though the shebang says <code>/bin/sh</code>.
- <code>sh ./demo.sh</code> invokes the <code>sh</code> program on PATH or at the corresponding location.

The <code>sh</code> program may be <code>dash</code>, Bash in compatibility mode, or another shell depending on the OS. **Do not use Bash-only syntax** and carelessly run it with <code>sh</code>; for example, arrays, <code>[[ ... ]]</code>, <code>source</code>, and <code>set -o pipefail</code> are not part of the guaranteed portable POSIX syntax subset.

### 5.3. Selecting a Specific Bash When Reproducibility Matters

~~~bash
command -v bash
bash --version
~~~

This checks which Bash is currently resolved via PATH. On systems with multiple Bash installations (such as a package-manager Bash and the OS-bundled Bash), scripts may encounter differences in options or syntax.

If an environment requires a specific Bash version, **verify the version at runtime** and pin the interpreter in CI or a known configured path. Do not infer feature support solely from a <code>.sh</code> extension.

## 6. Shebang: Script Entry Point for Direct Execution

The shebang is normally the **first line** of a script:

~~~bash
#!/usr/bin/env bash
~~~

Its structure is <code>#!</code> followed by the interpreter path (optionally with an argument according to OS rules). When the OS supports shebangs, direct execution launches the interpreter specified there.

Common forms:

| Shebang | Practical Meaning | Considerations |
| --- | --- | --- |
| <code>#!/bin/bash</code> | Selects Bash at this absolute path | File must exist there; version depends on the machine |
| <code>#!/usr/bin/env bash</code> | Runs <code>env</code> to find Bash via PATH | Flexible, yet influenced by PATH |
| <code>#!/bin/sh</code> | Selects the <code>sh</code>-compatible shell at that path | Use only the <code>sh</code> syntax contract |
| <code>#!/usr/bin/env pwsh</code> | On Unix, invokes PowerShell 7 via PATH if supported | Requires <code>pwsh</code>, execute permission, and suitable environment |

### 6.1. The Shebang Must Truly Be at the Beginning of the File

If the file has a BOM or other bytes before <code>#!</code>, the OS may fail to recognize it as a valid shebang. Some interpreters handle a BOM when invoked explicitly, but you should not rely on that to guarantee direct execution.

For Unix shell scripts, an easy-to-verify choice is **UTF-8 without BOM** and **LF** newlines, unless your tooling or project specifies otherwise.

### 6.2. Avoid Putting a Long Option String in the Shebang

Unix systems differ in shebang length limits and how trailing arguments after the interpreter are passed. For example:

~~~bash
#!/usr/bin/env bash -e
~~~

should not be assumed portable: many systems pass <code>bash -e</code> as **a single argument** to <code>env</code>, causing the command to fail to find a program with that literal name.

GNU <code>env</code> on some platforms supports <code>-S</code> to split the argument string, though not every environment has it. For portability, keep the shebang simple and put Bash options explicitly **inside the script** after assessing their impact:

~~~bash
#!/usr/bin/env bash
set -o pipefail
~~~

This is only an example of setting <code>pipefail</code>; options such as <code>set -e</code> or <code>set -u</code> require understanding exceptions and the script's contract before use.

### 6.3. Do Not Use a Shebang to Grant Higher Privileges

A <code>#!/bin/bash</code> line does not grant root privileges, activate a virtual environment, or run inside a container. Process privileges still come from the user/group, filesystem permissions, and OS policies.

Never treat a file with a shebang as trustworthy: script contents can perform harmful actions just like any program. Run scripts only from verified sources.

## 7. CRLF Errors: Identical Visible Content, Yet Direct Execution Fails

Windows typically uses **CRLF** byte pairs for line endings, whereas Unix uses **LF**. When a shell script with a shebang is saved with CRLF, the carriage return byte may get attached to the interpreter name or shebang argument on some systems.

For example, direct invocation may return an error like:

~~~text
/usr/bin/env: 'bash\r': No such file or directory
~~~

Meanwhile:

~~~bash
bash ./script.sh
~~~

may exhibit a different failure: Bash no longer uses the shebang to pick the interpreter, yet **CR** can still remain at the end of code lines and corrupt tokens, variable names, or commands. There is no basis to conclude that calling Bash explicitly "fixes" a CRLF file.

### 7.1. Checking Line Endings at the Byte Level

On Unix with <code>od</code>:

~~~bash
od -An -tx1 -N 64 ./script.sh
~~~

At the end of the shebang line, seeing bytes <code>0d 0a</code> indicates CRLF; a lone <code>0a</code> is LF. Convert the file using an editor or project-approved tool, then inspect the bytes again.

There is no need to alter every file in a repository just because one script failed; fix only the affected script and respect the codebase's conventions. Unplanned encoding/line-ending conversions can produce unnecessary large diffs.

## 8. How Does PATH Affect the Two Invocation Methods?

Compare:

~~~bash
./scripts/job.sh
bash ./scripts/job.sh
job.sh
~~~

- The first command uses a specific **file path**; Bash does not need to search PATH for <code>job.sh</code>. However, a <code>/usr/bin/env bash</code> shebang may **look up Bash via PATH** afterward.
- The second command looks up **the <code>bash</code> interpreter name via PATH**, and Bash then reads the provided file path.
- The third command looks up **<code>job.sh</code> as a command name** via command lookup and PATH; the result depends on configuration.

Therefore, saying "running via <code>./</code> does not use PATH" is only accurate regarding **lookup of the script filename**. If the shebang uses <code>env</code>, PATH can still determine the interpreter.

### 8.1. Impact of CI and Scheduler Environments

In an interactive terminal, the shell may have loaded profiles, aliases, functions, and PATH from user config files. In CI, cron, systemd, or a scheduled task, the environment often differs:

- PATH may be shorter, preventing <code>bash</code>, <code>pwsh</code>, or tools from being found.
- The working directory may be different.
- Required environment variables may not be exported.
- File permissions, mounts, execution user, or default shell may differ.

To reduce ambiguity, **explicitly specify the interpreter, version, and paths** when needed; do not rely on interactive aliases. When diagnosing in Bash:

~~~bash
printf 'PWD=%s\n' "$PWD"
printf 'PATH=%s\n' "$PATH"
command -v bash || true
~~~

Never dump all environment variables to logs because they may contain secrets. Log only permitted fields genuinely needed for diagnosis.

### 8.2. Paths Containing Spaces

~~~bash
bash "./scripts/build report.sh" "project A"
"./scripts/build report.sh" "project A"
~~~

Quotes protect **each path and argument** from word splitting and globbing. Quoting does not grant execute permission: direct execution still requires execute permission on the file, while invoking via Bash requires the file to be readable.

## 9. Script Parameters: $0, $#, and "$@"

Both ways of launching a Bash script can receive **positional arguments**:

~~~bash
./job.sh 'a b' '' '*.log'
bash ./job.sh 'a b' '' '*.log'
~~~

Inside the script:

~~~bash
#!/usr/bin/env bash

printf 'script name: <%s>\n' "$0"
printf 'argument count: %s\n' "$#"
printf 'arg: <%s>\n' "$@"
~~~

With the example invocation, the script receives three arguments:

~~~text
arg: <a b>
arg: <>
arg: <*.log>
~~~

The <code>"$@"</code> form preserves each argument individually, including empty strings and literal asterisks. Do not use unquoted <code>$@</code> to forward arbitrary data: word splitting and pathname expansion can alter argv boundaries.

### 9.1. $0 Is Not a Reliable Canonical Absolute Path

<code>$0</code> usually holds the name or path with which the script was invoked, such as <code>./job.sh</code>; it is not guaranteed to be a canonicalized absolute path. When invoked through a symlink, <code>$0</code> may contain the symlink path rather than the target file.

When you need the source file path in Bash, the <code>BASH_SOURCE</code> variable is helpful:

~~~bash
script_source="${BASH_SOURCE[0]}"
printf 'Source path: %s\n' "$script_source"
~~~

Turning that path into an absolute directory still depends on symlinks, cwd, and available tools. Do not assume <code>dirname "$0"</code> is always the directory of the real file.

### 9.2. Forwarding argv Accurately

~~~bash
#!/usr/bin/env bash

if bash ./worker.sh "$@"; then
    printf 'Worker succeeded\n'
else
    rc=$?
    printf 'Worker failed: exit %s\n' "$rc" >&2
    exit "$rc"
fi
~~~

The example runs only when <code>worker.sh</code> exists. Calling <code>bash ./worker.sh "$@"</code> spawns another child Bash and forwards parameter boundaries intact; the exit status is captured immediately in the error branch.

### 9.3. Do Not Concatenate Data into a Command-Line String and Re-Parse It

~~~bash
# Not recommended:
# command_line="bash ./worker.sh $user_args"
# eval "$command_line"
~~~

Concatenating strings and passing them to <code>eval</code> can cause data to be re-interpreted as shell syntax (injection). Use a Bash array for argument lists:

~~~bash
args=('a b' '' '*.log')
bash ./worker.sh "${args[@]}"
~~~

Quoting and arrays are part of designing argv boundaries, whether a child script is run directly or via an interpreter.

## 10. Running in a Child Process vs. Sourcing into the Current Shell

This is a difference in **scope of impact**, not just a syntax character difference.

### 10.1. Bash Invoking a Script by Path or Interpreter

Suppose <code>change.sh</code> contains:

~~~bash
#!/usr/bin/env bash
value='changed'
export CHILD_FLAG='visible'
printf 'Inside script: value=%s\n' "$value"
~~~

When running:

~~~bash
value='original'
bash ./change.sh
printf 'Parent value=%s\n' "$value"
printf 'Parent CHILD_FLAG=<%s>\n' "${CHILD_FLAG-}"
~~~

Normally, the child Bash modifies variables **in its own environment**, without updating the parent shell's variables. Parent output:

~~~text
Parent value=original
Parent CHILD_FLAG=<>
~~~

If <code>CHILD_FLAG</code> was already set in the parent shell earlier, the result must be compared against its prior value; the example assumes the variable did not yet exist.

The same holds in principle when running the file directly with a shebang: a script cannot automatically modify parent shell variables merely by sharing variable names.

### 10.2. Sourcing Runs Code Directly in the Current Shell

In Bash, <code>source</code> and <code>.</code> are two ways to load a file into the current shell:

~~~bash
value='original'
source ./change.sh
printf 'Parent value=%s\n' "$value"
printf 'Parent CHILD_FLAG=%s\n' "$CHILD_FLAG"
~~~

Here <code>value</code> and <code>CHILD_FLAG</code> may have changed in the current shell because the file was **sourced**, rather than run in a separate Bash process.

**Caution:** sourcing a file can change <code>PATH</code>, variables, functions, working directory, options like <code>set -e</code>, and traps in the current shell. An <code>exit</code> statement inside a sourced file can terminate the calling shell. Only source trusted files whose effects you understand.

### 10.3. When Should You Source?

| Goal | Approach |
| --- | --- |
| Run an independent task without altering the current session environment | Direct execution or interpreter invocation |
| Load shared utility functions into the current Bash session | <code>source ./lib.sh</code> when the library is trusted |
| Set environment variables for the current shell | Source a controlled configuration file |
| Run a CI script with an explicit exit code | Usually use a separate script process |
| Pass data from a child script back to the caller | stdout/file or clear IPC protocol, not expecting child variables |

In POSIX <code>sh</code>, the dot <code>.</code> is the standard way to source, while <code>source</code> is not guaranteed by POSIX. If the task requires pure <code>sh</code>, do not depend on a Bash-only builtin.

### 10.4. Using a Subshell Deliberately for Isolation

You can create a subshell for a group of Bash commands:

~~~bash
PWD_BEFORE=$PWD

(
  cd /tmp || exit 1
  printf 'Inside subshell: %s\n' "$PWD"
)

printf 'Outside subshell: %s\n' "$PWD"
~~~

This example targets environments that have <code>/tmp</code>. Parentheses <code>( ... )</code> create a subshell context, so the directory change does not propagate back to the parent shell.

Do not confuse these grouping parentheses with curly braces <code>{ ...; }</code>: a brace command group normally runs in the current shell environment unless placed in another context that forks a process.

## 11. Environment Variables, stdin/stdout/stderr, and Exit Codes Across Process Boundaries

### 11.1. Only Appropriately Exported Variables Are Inherited

~~~bash
private_value='not exported'
export PUBLIC_VALUE='exported'

bash -c '
  printf "PRIVATE=<%s>\n" "${private_value-}"
  printf "PUBLIC=<%s>\n" "$PUBLIC_VALUE"
'
~~~

In this example, the child Bash normally does not see <code>private_value</code> as an environment variable, while it can see <code>PUBLIC_VALUE</code>. In real scripts, variables can also be introduced by startup files, special options, or the script itself; check the actual context.

Never log the entire environment because environment variables can hold sensitive information such as tokens and passwords.

### 11.2. Standard Streams Can Still Be Connected or Redirected

Whether running a script directly or via Bash:

~~~bash
./job.sh > ./result.log 2> ./error.log
bash ./job.sh > ./result.log 2> ./error.log
~~~

The shell sets up **stdout** and **stderr** redirections for the invoked command. The script file does not alter the meaning of <code>></code> and <code>2></code>. Files are overwritten; run only on test paths.

If a script emits data on stdout and diagnostic messages on stderr, keep the two channels separate when feeding data into a pipeline:

~~~bash
bash ./job.sh | grep -F 'READY'
~~~

Only <code>job.sh</code>'s stdout is connected to <code>grep</code> in normal Bash. The same applies in principle when replacing <code>bash ./job.sh</code> with a successful direct call to <code>./job.sh</code>.

### 11.3. Exit Status Must Be Propagated Intentionally

In a Bash script:

~~~bash
#!/usr/bin/env bash

if [[ $# -ne 1 ]]; then
  printf 'Usage: %s NAME\n' "$0" >&2
  exit 2
fi

printf 'Hello, %s\n' "$1"
exit 0
~~~

After invocation:

~~~bash
bash ./greet.sh 'Lan Anh'
rc=$?
printf 'Exit status=%s\n' "$rc"
~~~

Normally <code>$?</code> receives the status of the most recently executed Bash command. **Save it immediately** before running another command, because <code>$?</code> is updated after every command or pipeline.

When a script has no explicit <code>exit N</code>, the exit status is normally that of the last appropriate command executed. This easily causes bugs if a script fails an operation and then prints a success message with <code>printf</code>: the overall status can become 0.

### 11.4. 126 and 127 Are Only Starting Indicators

In common Unix shells:

| Status | Common Meaning |
| --- | --- |
| <code>0</code> | Command succeeded per contract |
| <code>126</code> | Command found, yet **not executable** |
| <code>127</code> | Command not found, or required component for exec could not be located |
| <code>128 + signal</code> | Shell representation of a process terminated by a signal |

Example:

~~~bash
./not-executable.sh
rc=$?
printf 'status=%s\n' "$rc"
~~~

If the file exists yet lacks execute permission, Bash typically returns 126; however, the exact cause still depends on directory permissions, filesystem, shebang interpreter, and environment.

**Do not treat 126/127 as the complete error code set of every script.** A script can intentionally <code>exit 126</code>, or Bash can return a similar code when the shebang interpreter does not exist. Always read stderr diagnostics and inspect permissions and paths.

## 12. PowerShell: How Is .ps1 Run in the Current Session?

PowerShell uses a different script execution mechanism than Bash on Unix. On Windows, a <code>.ps1</code> file is normally recognized by **PowerShell** as a script when invoked inside a PowerShell session, rather than relying on a Unix-style kernel shebang.

Example file <code>hello.ps1</code>:

~~~powershell
param(
    [string]$Name = 'World'
)

Write-Output "Hello, $Name"
~~~

Run from the directory containing the file:

~~~powershell
./hello.ps1 -Name 'Lan Anh'
~~~

On Windows, you commonly see the conventional path syntax:

~~~powershell
.\hello.ps1 -Name 'Lan Anh'
~~~

Both examples use relative paths, and in PowerShell they can validly invoke the script using PowerShell semantics. However, **Windows execution policy** or organizational policy may reject running the file; see section 15.

### 12.1. Call Operator & to Run a Path Stored in a Variable

~~~powershell
$scriptPath = './hello.ps1'
& $scriptPath -Name 'Lan Anh'
~~~

<code>&amp;</code> invokes a command or script supplied as a value. Use this when the path is stored in a variable or contains spaces:

~~~powershell
$scriptPath = './scripts/report generator.ps1'
& $scriptPath -Name 'Project A'
~~~

The path is illustrative; the file must exist. **Do not** embed quotes inside the path variable to "fix spaces," and do not use <code>Invoke-Expression</code> to re-parse a concatenated command string.

A plain string expression:

~~~powershell
'./hello.ps1'
~~~

only evaluates to a **string value**; it does not invoke the script. Similarly, a string variable containing both an executable and arguments will not be split into multiple arguments by the call operator.

### 12.2. Variable Scope When Calling .ps1 Directly

Normally, PowerShell executes a script file in a corresponding **script scope** within the same PowerShell process. Regular variables created inside the script do not automatically become variables in the caller, although effects outside scope can occur via session/environment mechanisms or other APIs.

To pass data back to the caller, have the script **emit objects**:

~~~powershell
# Contents of file ./get-result.ps1
[pscustomobject]@{
    Status = 'OK'
    Count  = 3
}
~~~

Caller:

~~~powershell
$result = & './get-result.ps1'
Write-Output $result.Status
Write-Output $result.Count
~~~

This is a strength of PowerShell: a script can return **objects** via the success stream to a caller in the same host without serializing to a text line and re-parsing.

Receiving objects this way **differs** from invoking <code>pwsh -File</code> in a new process; across a native process boundary, data must be converted into formatted streams.

### 12.3. PowerShell Dot-Sourcing

In PowerShell, the syntax of a dot followed by a space:

~~~powershell
. './helpers.ps1'
~~~

is **dot-sourcing**: the file contents run in the current scope, typically used to load functions or configuration variables into the caller. The space between <code>.</code> and the path is a syntactic element, not Windows's <code>.\</code> path prefix.

Compare:

| Syntax | Meaning |
| --- | --- |
| <code>.\hello.ps1</code> | Invoke script by path in PowerShell |
| <code>&amp; './hello.ps1'</code> | Invoke script via call operator |
| <code>. './hello.ps1'</code> | Dot-source file into current scope |
| <code>pwsh -File './hello.ps1'</code> | Start another PowerShell process to run the script |

Dot-sourcing can alter functions, variables, and state of the caller. **Do not dot-source untrusted files.** If the file contains actions that exit the shell or mutate variables/global state, the consequences will differ from running the file as a standalone script.

## 13. PowerShell Launching a New Interpreter: pwsh -File

In PowerShell 7:

~~~powershell
pwsh -NoProfile -File './hello.ps1' -Name 'Lan Anh'
$exitCode = $LASTEXITCODE
Write-Output "Child exit code: $exitCode"
~~~

The <code>pwsh</code> command is the PowerShell executable launched **as a native process** from the current session. It reads <code>hello.ps1</code> in the new process.

Differences from <code>&amp; './hello.ps1'</code>:

- **Version:** the child process may run a different <code>pwsh</code> version than the parent session; verify empirically.
- **Process boundary:** variables/functions in the child script do not automatically appear in the parent session.
- **Output:** stdout/stderr across process boundaries, not live .NET objects like a same-host cmdlet pipeline.
- **Exit code:** the caller uses <code>$LASTEXITCODE</code> to retrieve the code from the native <code>pwsh</code> process.
- **Profile:** <code>-NoProfile</code> explicitly skips loading profiles, reducing dependency on user environment configuration.
- **Working directory:** the child process normally inherits cwd; it **does not automatically cd to the script's directory**.

If <code>hello.ps1</code> only prints a message, both invocations may look alike. Differences surface when using scopes, versions, typed output, profiles, exit codes, or environment variables.

### 13.1. Which Executable Does Windows PowerShell 5.1 Use?

Windows PowerShell 5.1 is typically launched with:

~~~powershell
powershell.exe -NoProfile -File './hello.ps1' -Name 'Lan Anh'
$exitCode = $LASTEXITCODE
~~~

PowerShell 7 and later use <code>pwsh</code> (on Windows, <code>pwsh.exe</code>). The two names **do not default to the same runtime**; the same <code>.ps1</code> file may depend on modules, cmdlets, or syntax available in only one edition.

To identify the current shell:

~~~powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
Get-Command pwsh -ErrorAction SilentlyContinue
Get-Command powershell.exe -ErrorAction SilentlyContinue
~~~

For cross-platform scripts, explicitly identify the target environment (Windows PowerShell 5.1 or PowerShell 7.x) and test on target machines.

### 13.2. -File and -Command Are Not Equivalent

~~~powershell
pwsh -NoProfile -File './hello.ps1' -Name 'Lan Anh'
~~~

<code>-File</code> takes a script file path and arguments passed to it according to PowerShell's startup interface.

~~~powershell
pwsh -NoProfile -Command 'Write-Output "Hello from child"'
~~~

<code>-Command</code> tells the child shell to **parse a snippet of PowerShell code**. Concatenating external data into a code string passed to <code>-Command</code> introduces an extra parsing layer, complicating quoting and increasing injection risk.

When you already have a script file with clear parameters, prefer <code>-File</code> to minimize dynamic code construction. If complex objects must cross process boundaries, use JSON/CSV or an agreed data protocol rather than assuming PowerShell objects survive native process invocation intact.

### 13.3. Exit Codes from Child PowerShell Must Be Explicit

Inside a script used in CI, you can set:

~~~powershell
param([string]$Mode = 'ok')

if ($Mode -eq 'fail') {
    [Console]::Error.WriteLine('Requested failure')
    exit 7
}

Write-Output 'Completed'
exit 0
~~~

When invoked via <code>pwsh -File</code> or <code>powershell.exe -File</code> in a child process, <code>exit 7</code> and <code>exit 0</code> give the caller a clear status interface. Do not assume a child native tool returning non-zero will automatically become the outer PowerShell script's exit code unless you check and forward that status.

From outside:

~~~powershell
pwsh -NoProfile -File './job.ps1' -Mode fail
$rc = $LASTEXITCODE

if ($rc -ne 0) {
    throw "Child PowerShell failed: exit code $rc"
}
~~~

The example requires <code>job.ps1</code> to have been created with the corresponding content. For a script invoked directly **in the same host**, the <code>exit</code> statement and its effect on the calling session can differ; do not mix the two models when writing reusable wrappers.

## 14. Running PowerShell Scripts Directly on Linux/macOS

With PowerShell 7 installed on a Unix system that supports shebangs, a <code>hello.ps1</code> file can start with:

~~~powershell
#!/usr/bin/env pwsh
param([string]$Name = 'World')

Write-Output "Hello, $Name"
~~~

After adding execute permission:

~~~bash
chmod u+x ./hello.ps1
./hello.ps1 'Lan Anh'
~~~

On a compatible Unix system, the shebang instructs the OS to run <code>env</code> to find <code>pwsh</code> on PATH. The <code>pwsh</code> program reads the PowerShell file and executes its contents.

You can also invoke the interpreter explicitly:

~~~bash
pwsh -NoProfile -File ./hello.ps1 'Lan Anh'
~~~

In this invocation, PowerShell processes the file without **requiring the kernel to read the file's shebang to pick the interpreter**, and execute permission on the script file is not required the way <code>./hello.ps1</code> is (the file must still be readable).

**Platform difference note:** On Windows, <code>.\hello.ps1</code> in PowerShell is a **PowerShell host** command and is usually also subject to execution policy; Unix rules for shebang, <code>chmod</code>, and <code>execve</code> cannot be mechanically applied to Windows.

## 15. PowerShell Execution Policy Is Not Unix `+x` Permission

On Windows, PowerShell can enforce an **execution policy** when running <code>.ps1</code> files. This is an operational safety control governing how scripts are loaded and executed; it is **not a complete security boundary** and does not replace file permissions, trusted origins, or organizational policies.

Inspect the active policy:

~~~powershell
Get-ExecutionPolicy
Get-ExecutionPolicy -List
~~~

Common policies can include <code>Restricted</code>, <code>RemoteSigned</code>, <code>AllSigned</code>, and <code>Unrestricted</code>, depending on edition and platform. A downloaded file may carry origin metadata such as Mark of the Web, affecting how the policy applies.

**Do not default to disabling execution policy as a fix.** In enterprise environments with Group Policy, changing user or process scopes may be disallowed or ineffective. Verify the file's origin, signature, origin zone, and system rules; consult administrators if needed.

On Linux/macOS, PowerShell execution policy is generally not enforced the same way as on Windows; Unix permissions and interpreter/shebang invocation govern whether the file can run. Do not treat <code>Get-ExecutionPolicy</code> as a substitute for checking filesystem permissions on Unix.

### 15.1. Does Invoking the Interpreter Explicitly Always Bypass Policy?

**No.** With <code>pwsh -File</code> or <code>powershell.exe -File</code> on Windows, you are still asking PowerShell to load and run a script file. Do not assume that explicitly specifying the interpreter bypasses organizational policy or controls.

Execution policy errors should be diagnosed against the active policy and the file's origin. Deployment contracts should specify how files are signed or approved, rather than adding arbitrary bypass flags to every command.

## 16. Comparing Bash and PowerShell by Goal

| Goal | Bash on Unix | PowerShell |
| --- | --- | --- |
| Run file by path | <code>./job.sh</code>, requires direct execution capability | <code>.\job.ps1</code> or <code>&amp; './job.ps1'</code> in PowerShell |
| Specify interpreter explicitly | <code>bash ./job.sh</code> | <code>pwsh -File ./job.ps1</code> or <code>powershell.exe -File ...</code> |
| Run in current shell and allow scope effects | <code>source ./job.sh</code> or <code>. ./job.sh</code> | <code>. './job.ps1'</code> |
| Run script in an isolated scope of the current host | Typically spawn a new Bash process | <code>&amp; './job.ps1'</code> creates a script scope in the current host |
| Select interpreter on Unix direct execution | Shebang + execute permission | <code>pwsh</code> shebang + execute permission on Unix |
| Verify active shell | <code>bash --version</code>, <code>command -v bash</code> | <code>$PSVersionTable</code>, <code>Get-Command pwsh</code> |
| Exit code of external process | <code>$?</code> right after command | <code>$LASTEXITCODE</code> right after native process |
| Return data from script to caller | stdout bytes or file; child variables do not return to parent | Same host can return objects; across process boundary use formatted streams |
| Command path resolution | PATH, or <code>./</code> to invoke file at cwd | Command discovery, script path, call operator |
| Execution policy/modes | Unix permissions, interpreter, mount/OS policy | Execution policy on Windows; filesystem/host policy per platform |

**Note:** these rows describe common models and do not assert that every interpreter/script host on every platform behaves identically. When wrappers, file associations, profiles, or schedulers are involved, identify the exact **layer launching the file**.

## 17. Complete Example: One Small Task with Two Invocation Methods

### 17.1. Bash: greet.sh

Create <code>greet.sh</code> with the following contents:

~~~bash
#!/usr/bin/env bash

# Contract: requires exactly one name argument.
if [[ $# -ne 1 ]]; then
    printf 'Usage: %s NAME\n' "$0" >&2
    exit 2
fi

name=$1
printf 'Hello, %s\n' "$name"
exit 0
~~~

Method 1: direct execution (on Unix):

~~~bash
chmod u+x ./greet.sh
./greet.sh 'Lan Anh'
~~~

Method 2: invoke via interpreter:

~~~bash
bash ./greet.sh 'Lan Anh'
~~~

Expected output in both cases:

~~~text
Hello, Lan Anh
~~~

Testing the missing-argument case:

~~~bash
if bash ./greet.sh; then
    printf 'Unexpected success\n'
else
    rc=$?
    printf 'Expected failure: %s\n' "$rc"
fi
~~~

The result is typically exit code **2** and a Usage message on stderr. Printing to stderr **does not automatically produce an error code**: the script explicitly calls <code>exit 2</code> to signal invalid usage.

### 17.2. PowerShell: greet.ps1

Create <code>greet.ps1</code>:

~~~powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$Name
)

Write-Output "Hello, $Name"
~~~

Method 1: run in the current PowerShell host:

~~~powershell
& './greet.ps1' -Name 'Lan Anh'
~~~

Method 2: launch a new PowerShell 7 host:

~~~powershell
pwsh -NoProfile -File './greet.ps1' -Name 'Lan Anh'
$rc = $LASTEXITCODE
Write-Output "Child exit code: $rc"
~~~

The target displayed output is <code>Hello, Lan Anh</code>. The difference lies in scope and process boundary, not necessarily in the output of this simple script.

**Do not assume the two methods behave identically for error propagation.** If a PowerShell script running in a child process needs an explicit business status code, design an appropriate <code>exit</code> or error-checking wrapper and test it on the target version.

## 18. Troubleshooting Common Script Launch Failures

| Symptom | Causes to Check | Diagnostic Steps |
| --- | --- | --- |
| <code>Permission denied</code> on <code>./file.sh</code> | Missing execute bit, ACL, <code>noexec</code> mount, directory permissions | Check file/directory permissions and mount; try running with Bash if file is readable |
| <code>command not found</code> when typing bare <code>file.sh</code> | Cwd is not in PATH | Use <code>./file.sh</code> if in cwd, or install properly on PATH |
| <code>bad interpreter</code> | Interpreter in shebang missing or wrong path | Inspect first line, interpreter path, and PATH if using env |
| <code>env: bash\r</code> | CRLF in Unix shebang | Inspect bytes and convert script to LF |
| <code>syntax error</code> when calling <code>sh file.sh</code> | File uses Bash-only syntax | Use the matching interpreter or rewrite in POSIX sh |
| <code>./file.sh</code> and <code>bash file.sh</code> behave differently | Different interpreter, permissions, fallback, or environment | Compare shebang, Bash version, PATH, stderr, and exit status |
| Relative-path input not found | Cwd differs from script directory | Print cwd, base paths on a controlled root |
| Variable unchanged after script | Script ran in separate process/scope | Use output/IPC, or source when genuinely altering the shell |
| PowerShell reports script blocked | Execution policy / file origin / org policy | <code>Get-ExecutionPolicy -List</code>, verify source and permissions |
| <code>pwsh</code> not recognized | Not installed or not on PATH | <code>Get-Command pwsh</code>, use known path or install right runtime |
| Script works in terminal but fails in CI | Different PATH, profile, cwd, permissions, version, or env vars | Log non-sensitive environment details and compare |
| Script reports success though earlier step failed | Exit code overwritten by log command or masked in pipeline | Save status immediately, consider <code>pipefail</code>, check each stage |

### 18.1. Layered Verification Methodology

1. **Identify the actual command:** direct execution, explicit interpreter, or sourcing?
2. **Identify the file path:** absolute/relative, cwd, and access permissions.
3. **Read the shebang if on Unix:** does the interpreter exist, does the first line use LF, and is there no interfering BOM?
4. **Identify runtime/version:** Bash, sh, PowerShell 5.1, or pwsh 7.x?
5. **Inspect PATH and environment:** only required variables, avoiding leaking secrets.
6. **Inspect argv:** paths with spaces, argument count, empty strings, and quoting.
7. **Separate stdout and stderr:** do not guess exit codes from text on screen.
8. **Capture exit code immediately:** in Bash use <code>$?</code>; for PowerShell native commands use <code>$LASTEXITCODE</code>.
9. **Test a minimal case:** a tiny file printing only interpreter, cwd, and a few safe values.
10. **Fix the exact failing layer:** file permissions, shebang, PATH, script source, or exit-code handling logic.

## 19. Practice Exercises with Guided Answers

### Exercise 1. Predicting Execute Permission on Unix

A file <code>sample.sh</code> is readable yet **lacks an execute bit**, and has the shebang <code>#!/usr/bin/env bash</code>. Two commands:

~~~bash
./sample.sh
bash ./sample.sh
~~~

**Question:** which command is normally denied, and which can run?

**Answer:** direct execution is normally denied because it lacks execute permission; Bash opening the file to read can run if read permission exists and the environment allows it.

### Exercise 2. Identifying the Actual Interpreter

File <code>job.sh</code> has shebang <code>#!/bin/sh</code> but internally uses <code>[[ ... ]]</code> and Bash arrays.

**Question:** what may happen with <code>./job.sh</code>, <code>bash ./job.sh</code>, and <code>sh ./job.sh</code>?

**Answer:** direct execution selects <code>/bin/sh</code> per the shebang; explicit <code>bash</code> uses Bash; explicit <code>sh</code> uses the <code>sh</code> shell. If <code>sh</code> does not support Bash-only syntax, the script fails. Do not infer the interpreter from the file suffix.

### Exercise 3. Demonstrating Variable Scope

Suppose <code>set-value.sh</code> contains only:

~~~bash
value=updated
~~~

Run:

~~~bash
value=original
bash ./set-value.sh
printf '%s\n' "$value"
~~~

**Question:** what is the typical output? What happens if you replace <code>bash ./set-value.sh</code> with <code>source ./set-value.sh</code>?

**Answer:** child Bash does not alter parent shell variables, so it normally prints <code>original</code>; when sourced, the file runs in the current shell, so it normally prints <code>updated</code>.

### Exercise 4. Preserving Empty Arguments and Spaces

In Bash:

~~~bash
bash ./greet.sh 'Lan Anh' '' '*.txt'
~~~

**Question:** how many arguments does the script receive? Inside the script, which syntax forwards all of them without changing boundaries?

**Answer:** three arguments, including an empty string and a string containing a literal asterisk; use <code>"$@"</code>.

### Exercise 5. Recognizing a CRLF Error

A script on Unix returns:

~~~text
/usr/bin/env: 'bash\r': No such file or directory
~~~

**Question:** why does the message contain <code>\r</code>? Does changing <code>./script.sh</code> to <code>bash ./script.sh</code> fix the root cause?

**Answer:** most likely the shebang ends with CRLF, causing <code>env</code> to receive the name <code>bash</code> with a trailing carriage return. You must fix the line-ending bytes; explicit Bash may skip shebang-based interpreter selection, yet other CR characters can still cause errors.

### Exercise 6. PowerShell Current Host vs. Child Process

~~~powershell
& './greet.ps1' -Name 'Lan Anh'
pwsh -NoProfile -File './greet.ps1' -Name 'Lan Anh'
~~~

**Question:** which call creates a new PowerShell host? If the script emits an object on the success stream, do the two calls differ at the data boundary?

**Answer:** <code>pwsh -File</code> creates a new process; <code>&amp;</code> runs the file in the current host in a script scope. Within the same host, PowerShell can pass objects directly; across a new native process, output must go through stream handling/serialization.

### Exercise 7. Paths with Spaces

Suppose a PowerShell script path is <code>./my scripts/report.ps1</code>.

~~~powershell
$script = './my scripts/report.ps1'
& $script -Name 'Project A'
~~~

**Question:** why is using the call operator better than concatenating the path and parameters into a string and passing it to <code>Invoke-Expression</code>?

**Answer:** the path and <code>-Name</code>/<code>Project A</code> remain distinct data parts; concatenating and re-parsing code can break quoting and introduce injection risks.

### Exercise 8. Returning Exit Codes to CI

Write a Bash script accepting exactly one parameter and returning 2 when missing; also write a PowerShell script invoked via <code>pwsh -File</code> that explicitly returns 7 on a business error.

**Criteria:**

- Stderr contains a helpful usage message.
- Exit status matches the contract, independent of whether stderr was written.
- The caller reads the status immediately after the invocation.
- Do not concatenate user input into shell code.
- Test cases where paths or values contain spaces.

### Exercise 9. Choosing an Execution Method by Goal

Select the appropriate approach for each requirement:

| Requirement | Reasonable Choice |
| --- | --- |
| Run a Bash script in CI without requiring an execute bit on the file | <code>bash ./job.sh</code> |
| Use a Unix script's shebang to choose the interpreter | <code>./job.sh</code> after granting execute permission |
| Load Bash functions into the active interactive shell | <code>source ./helpers.sh</code> |
| Run a PowerShell script in the current host and receive object output | <code>&amp; './job.ps1'</code> |
| Run a PowerShell 7 job in a separate process and capture the exit code | <code>pwsh -NoProfile -File './job.ps1'</code> |

## 20. Pre-Release Script Checklist

1. **Which language is the script written for?** Bash, POSIX sh, or PowerShell; do not choose an interpreter by file extension.
2. **Is the invocation method documented?** Direct, explicit interpreter, or sourcing; each has its own contract.
3. **Is the shebang valid and on the first line?** On Unix, verify the path and encoding/line endings.
4. **Are file permissions right?** Direct Unix execution needs execute permission; interpreter invocation needs read permission.
5. **Is PATH controlled?** With an <code>env</code> shebang or slash-free command names, PATH affects program selection.
6. **Is the working directory defined?** A script does not automatically run in the directory containing it.
7. **Are parameters properly quoted and forwarded?** Use <code>"$@"</code>, arrays, or splatting as appropriate.
8. **Are you expecting parent shell variable changes?** Child processes do not automatically update parent variables; sourcing has broad impact and requires trust.
9. **Are exit codes clearly designed?** The caller must observe the right status for success and failure cases.
10. **Are stdout and stderr separated?** Diagnostic logs should not mix into machine-parsed output.
11. **Are versions and platforms considered?** Bash on Unix, Windows PowerShell 5.1, PowerShell 7.x, Unix pwsh shebang.
12. **Are security policies respected?** Do not disable execution policy arbitrarily, avoid running unverified files, and do not use <code>eval</code>/<code>Invoke-Expression</code> with external data.
13. **Tested in the real environment?** CI/schedulers can differ from terminals in PATH, cwd, permissions, and profiles.
14. **Tested edge cases?** Script names with spaces, files lacking `+x`, CRLF, missing interpreter, empty argv, and failures early in a pipeline.

---

**Summary:** **Direct execution** of a Unix script via <code>./script.sh</code> normally requires execute permission and relies on the shebang and OS to select the interpreter. **Explicit interpreter invocation** such as <code>bash ./script.sh</code> requires the interpreter to open and read the file, typically does not require the script's execute bit, and is not re-selected by the file's shebang. **Sourcing** is a third model: code runs inside the current shell and can alter the calling session's state. In PowerShell, distinguish **<code>&amp; './job.ps1'</code>** running in the current host from **<code>pwsh -File './job.ps1'</code>** running in a separate process, and from **dot-sourcing** into the current scope. Establish the right interpreter, permissions, PATH, cwd, argv, and exit codes before putting scripts into automation.
