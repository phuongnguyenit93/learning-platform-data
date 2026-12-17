# Directory Order and How Duplicate-Named Programs Are Selected

## 1. Why is PATH not just a plain list of paths?

Suppose your computer has two programs with the same name:

~~~text
/opt/app-v1/bin/report  → version 1
/opt/app-v2/bin/report  → version 2
~~~

When you type <code>report</code>, the shell must decide **which program actually gets executed**. If both directories are in <code>PATH</code>, the search order usually determines which candidate is chosen. However, the shell also has aliases, functions, built-in commands, and its own lookup mechanisms; therefore, not every command name is resolved via PATH.

The **PATH and Command Lookup** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module helps you master program selection in Bash and PowerShell. This is the foundation for troubleshooting “works on my machine, fails in CI”, configuring tool versions, controlling PATH, quoting, execute permissions, and exit codes in verifiable automation workflows.

After this lesson, you can:

- Read PATH, explain directory ordering, and predict which external file is selected when names collide.
- Distinguish PATH from alias, function, builtin, and cmdlet precedence rules.
- Find candidates recognized by the shell via <code>type -a</code>, <code>command -v</code>, and <code>Get-Command -All</code>.
- Handle direct paths, file extensions, PATH on Unix/Windows, and PATHEXT on Windows.
- Create two duplicate-named programs to verify reversing PATH order.
- Identify caches, environment differences between terminals and CI, and risks of placing untrusted directories at the front of PATH.

## 2. What is PATH and in what order is it searched?

<code>PATH</code> is an environment variable containing a **list of directories to search for programs**. When a command invokes an external program name without a path, the shell or command invocation mechanism checks the appropriate directories in the defined order.

Example on Linux/macOS:

~~~text
PATH=/home/learner/bin:/usr/local/bin:/usr/bin:/bin
~~~

The priority order when searching for an external program in this example is typically:

1. <code>/home/learner/bin</code>
2. <code>/usr/local/bin</code>
3. <code>/usr/bin</code>
4. <code>/bin</code>

If <code>report</code> is a valid executable file in both directory 1 and directory 3, the candidate in directory 1 is typically selected. The search stops at the first matching candidate according to the shell's rules. A selected program that subsequently fails at execution does not necessarily cause the shell to automatically run another version later in the list.

On Windows, PATH typically looks like:

~~~text
PATH=C:\Tools\New;C:\Tools\Old;C:\Windows\System32
~~~

| Characteristic | Unix (typical Bash) | Windows (PowerShell) |
| --- | --- | --- |
| Variable name | <code>PATH</code> | <code>PATH</code>, accessed via <code>$env:PATH</code> |
| Directory separator | Colon <code>:</code> | Semicolon <code>;</code> |
| Directory example | <code>/usr/local/bin</code> | <code>C:\Program Files\MyTool\bin</code> |
| Common filename matching rule | Case-sensitive | Usually case-insensitive on standard Windows filesystems |
| External file selection | Per Unix/Bash execution and PATH rules | Additional differences from extensions and Windows mechanisms |
| Command to view all definitions | <code>type -a command_name</code> | <code>Get-Command command_name -All</code> |

In Bash:

~~~bash
printf '%s\n' "$PATH"
printf '%s\n' "$PATH" | tr ':' '\n'
~~~

The second command displays each directory on its own line; <code>tr</code> is an external utility commonly available on Unix.

In PowerShell:

~~~powershell
$env:PATH
$env:PATH -split [IO.Path]::PathSeparator
~~~

The expression <code>[IO.Path]::PathSeparator</code> helps PowerShell pick the appropriate separator for the running platform.

**Key takeaway:** PATH holds *directories to search for programs*, not a list of installed commands. Having a directory in PATH does not guarantee the desired file exists, has permission to run, or is compatible with the operating system.

## 3. Mechanism for selecting duplicate-named programs

Suppose three directories each contain an external file named <code>backup</code>:

~~~text
/home/learner/tools/backup  → prints "CUSTOM"
/usr/local/bin/backup      → prints "LOCAL"
/usr/bin/backup            → prints "SYSTEM"
~~~

If PATH is:

~~~text
/home/learner/tools:/usr/local/bin:/usr/bin
~~~

the preferred candidate is <code>/home/learner/tools/backup</code>. If you change PATH to:

~~~text
/usr/bin:/usr/local/bin:/home/learner/tools
~~~

the candidate <code>/usr/bin/backup</code> is preferred.

However, this conclusion only holds **when the shell is looking up an external program by a bare name**. If <code>backup</code> is already a prioritized function, alias, or built-in command, PATH order alone is not enough to know what will run.

~~~mermaid
flowchart TD
    A["User invokes backup"] --> B{"Specific path given?"}
    B -->|Yes| C["Execute file at that path"]
    B -->|No| D{"Shell has prioritized alias/function/builtin/cmdlet?"}
    D -->|Yes| E["Execute definition chosen by shell"]
    D -->|No| F["Search external candidates via PATH"]
    F --> G{"Matching candidate found?"}
    G -->|Yes| H["Select file and attempt execution"]
    G -->|No| I["Report command not found"]
~~~

The diagram describes the process conceptually. Bash parses aliases and keywords during the syntax reading step; PowerShell uses its own precedence order; Windows also has rules regarding file extensions.

## 4. Precedence order in Bash

Bash does not always scan PATH immediately upon receiving a command name. Layers affecting selection include:

1. **Keywords and aliases during parsing.** Keywords such as <code>if</code> and <code>for</code> are part of the language. Aliases are expanded in contexts where Bash permits them.
2. **Shell functions.** A function declared with the same name generally takes higher precedence than builtins and external files.
3. **Shell builtins.** For example, <code>cd</code>, <code>printf</code>, <code>type</code>.
4. **External programs.** Bash uses cached lookup information if applicable, or scans PATH for an executable file.

This is a practical model; do not treat aliases or keywords like two virtual directories in PATH: they belong to command parsing.

### 4.1. Using type and command to see what Bash will invoke

~~~bash
type printf
type -a printf
command -v printf
type -P printf
~~~

| Bash tool | Meaning |
| --- | --- |
| <code>type command_name</code> | Shows whether Bash recognizes this name as an alias, function, builtin, or file |
| <code>type -a command_name</code> | Displays all recognized definitions or paths with the same name |
| <code>command -v command_name</code> | Checks how the shell resolves the command under Bash semantics |
| <code>type -P command_name</code> | Searches for the path of an external program via PATH, instead of returning a function/builtin |

For example, <code>printf</code> often exists both as a Bash builtin and as a file like <code>/usr/bin/printf</code>. Typing <code>printf</code> still normally invokes the builtin even if <code>/usr/bin</code> is at the front of PATH.

The <code>command</code> builtin in Bash can bypass shell functions when executing the name following it:

~~~bash
command printf '%s\n' 'Hello'
~~~

However, <code>command</code> can still invoke a **builtin**; do not infer that the statement above necessarily runs an external file. If you need a specific file, locate it and invoke it with an explicit path.

### 4.2. Checking functions and aliases

Example of defining and removing a test function:

~~~bash
demo_name() {
  printf 'I am a shell function\n'
}

demo_name
type demo_name
unset -f demo_name
~~~

Example of an alias in interactive Bash:

~~~bash
alias greet='printf "Hello from alias\n"'
type greet
greet
unalias greet
~~~

Aliases normally work in interactive sessions. Non-interactive Bash does not expand aliases by default as interactive sessions do unless configuration/context permits it. Therefore, automated scripts should call real commands or functions declared inside the script itself, avoiding dependence on personal aliases.

### 4.3. Specifying a path to skip PATH name lookup

~~~bash
/usr/bin/env
./my-tool
../bin/my-tool
~~~

A path containing <code>/</code> specifies the file directly and does not require Bash to look up that filename in PATH. However, the file must still exist and have appropriate permissions/execution mechanisms.

If you simply type:

~~~bash
my-tool
~~~

Bash does not automatically search the current directory unless PATH contains that directory. In many Unix configurations, the current directory is omitted from PATH to reduce the risk of accidentally executing the wrong file.

## 5. Bash lab: creating two duplicate-named programs

This example is for Unix systems with Bash and the utilities <code>mktemp</code>, <code>mkdir</code>, and <code>chmod</code>. The entire experiment runs inside a subshell so the active session's PATH does not change.

~~~bash
(
  set -e
  demo_root=$(mktemp -d)
  trap 'rm -rf -- "$demo_root"' EXIT

  mkdir -p -- "$demo_root/first" "$demo_root/second"

  printf '#!/bin/sh\nprintf "FIRST\\n"\n' > "$demo_root/first/demo-lookup"
  printf '#!/bin/sh\nprintf "SECOND\\n"\n' > "$demo_root/second/demo-lookup"
  chmod +x -- "$demo_root/first/demo-lookup" "$demo_root/second/demo-lookup"

  PATH="$demo_root/first:$demo_root/second:$PATH"
  export PATH

  printf 'Order first, second:\n'
  type -a demo-lookup
  demo-lookup

  PATH="$demo_root/second:$demo_root/first:$PATH"
  hash -r

  printf 'Order second, first:\n'
  type -a demo-lookup
  demo-lookup
)
~~~

Key output to observe:

~~~text
Order first, second:
.../first/demo-lookup
.../second/demo-lookup
FIRST

Order second, first:
.../second/demo-lookup
.../first/demo-lookup
SECOND
~~~

<code>type -a</code> may format paths differently, but the selected file should match PATH order when no same-named function/alias exists.

Explanation:

- Two files with the same name are created in two separate directories and given execute permissions.
- The directory appearing earlier in PATH holds the first candidate.
- After changing PATH, <code>hash -r</code> tells Bash to forget remembered paths so it looks them up again.
- Parentheses create a subshell environment: changing PATH inside does not affect the parent shell.
- <code>trap</code> cleans up the temporary directory created by the experiment when the subshell exits.

## 6. PowerShell: aliases, functions, cmdlets, and external programs

PowerShell applies its own command name precedence order. When a command name does not specify a path, the practical order is typically:

1. **Alias**.
2. **Function**.
3. **Cmdlet**.
4. **External application or script** found by PowerShell.

For example, <code>dir</code> in PowerShell is usually an alias for <code>Get-ChildItem</code>; do not assume <code>dir</code> is found from a <code>dir.exe</code> file in PATH.

### 6.1. Inspecting candidates with Get-Command

~~~powershell
Get-Command Get-ChildItem -All
Get-Command dir -All
Get-Command git -All | Select-Object CommandType, Name, Source, Definition
~~~

If Git is not installed, the last command may report not found; substitute an application name that is present. <code>CommandType</code> helps distinguish <code>Alias</code>, <code>Function</code>, <code>Cmdlet</code>, <code>Application</code>, and other command types.

To search only for external applications:

~~~powershell
Get-Command git -CommandType Application -All
~~~

A same-named alias or cmdlet can shadow an external application in PATH. The <code>Get-Command -All</code> command is a useful first step to see why a bare name does not invoke the file you expect.

### 6.2. where and where.exe are two different things

On Windows, try:

~~~powershell
Get-Command where -All
where.exe git
~~~

In PowerShell, <code>where</code> is usually an alias for <code>Where-Object</code>, whereas <code>where.exe</code> is a Windows utility for finding files. The <code>where.exe</code> utility has its own search mechanism, which may inspect the current directory and PATH; it **does not fully simulate** PowerShell's alias/function/cmdlet precedence.

Similarly, the external <code>which</code> utility on Unix does not necessarily know all shell functions, aliases, and builtins; in Bash, prefer <code>type -a</code> when you want to know how the shell interprets a command name.

### 6.3. File extensions on Windows and PATHEXT

Windows has the <code>PATHEXT</code> environment variable, which typically contains program extensions that some command invocation mechanisms consider, for example:

~~~text
.COM;.EXE;.BAT;.CMD
~~~

Inspect:

~~~powershell
$env:PATHEXT
$env:PATHEXT -split ';'
~~~

If the same directory contains both <code>build.exe</code> and <code>build.cmd</code>, invoking just the bare name <code>build</code> can be affected by shell lookup rules and extensions. Do not apply a single CMD PATHEXT rule verbatim to every PowerShell version or to PowerShell on Unix.

To avoid ambiguity, specify the filename explicitly:

~~~powershell
& 'C:\Tools\build.exe'
& 'C:\Tools\build.cmd'
~~~

The paths above are only examples; the files must exist to run.

### 6.4. Files in the current directory are not automatically selected by bare name

In PowerShell, if you want to run a file located in the current directory, write a relative path:

~~~powershell
& ./mytool.ps1
~~~

On Windows you can also write:

~~~powershell
& .\mytool.ps1
~~~

Do not rely on typing just <code>mytool.ps1</code> and expecting PowerShell to automatically look in the current directory. CMD's lookup rules differ from PowerShell's; a statement that works in CMD is not guaranteed to pick the same program when run in PowerShell.

## 7. Windows PowerShell lab: two duplicate-named .cmd files

The following experiment is for **PowerShell on Windows** and requires <code>pwsh</code>. Create two <code>demo-lookup.cmd</code> files, then run them in two child PowerShell processes to observe the effect of PATH order.

~~~powershell
$demoRoot = Join-Path ([IO.Path]::GetTempPath()) ('path-demo-' + [guid]::NewGuid().ToString('N'))
$first = Join-Path $demoRoot 'first'
$second = Join-Path $demoRoot 'second'
$oldPath = $env:PATH

try {
    New-Item -ItemType Directory -Path $first, $second -Force | Out-Null
    Set-Content -LiteralPath (Join-Path $first 'demo-lookup.cmd') -Value '@echo FIRST' -Encoding Ascii
    Set-Content -LiteralPath (Join-Path $second 'demo-lookup.cmd') -Value '@echo SECOND' -Encoding Ascii

    $env:PATH = "$first;$second;$oldPath"
    Write-Output 'PATH prioritizing first:'
    pwsh -NoProfile -NonInteractive -Command 'Get-Command demo-lookup.cmd -All | Select-Object Name, Source; & demo-lookup.cmd'

    $env:PATH = "$second;$first;$oldPath"
    Write-Output 'PATH prioritizing second:'
    pwsh -NoProfile -NonInteractive -Command 'Get-Command demo-lookup.cmd -All | Select-Object Name, Source; & demo-lookup.cmd'
}
finally {
    $env:PATH = $oldPath
    if (Test-Path -LiteralPath $demoRoot) {
        Remove-Item -LiteralPath $demoRoot -Recurse -Force
    }
}
~~~

In a typical Windows/PowerShell configuration, the first call selects the file printing <code>FIRST</code>, and the second call selects the file printing <code>SECOND</code>. Both files share the same extension so the experiment focuses on directory order without mixing in extension precedence.

Points to verify:

- Each invocation of <code>pwsh</code> creates a child process that inherits the parent's current PATH.
- Changing <code>$env:PATH</code> affects only the running process and child processes that inherit that environment.
- <code>try/finally</code> restores the old PATH and deletes the exact temporary directory created by the experiment.
- The task may be blocked by environment policies restricting execution of <code>.cmd</code> files; if so, adjust only within a permitted test machine rather than altering system-wide security policies.

## 8. Why does a command still run the old version after changing PATH?

### 8.1. The command is not actually looked up via PATH

If <code>report</code> is a prioritized function, alias, or builtin, changing PATH does not make that definition disappear.

Bash:

~~~bash
type -a printf
type -P printf
~~~

PowerShell:

~~~powershell
Get-Command dir -All
~~~

These commands help you distinguish **the command name recognized by the shell** from **a file of the same name on disk**.

### 8.2. Bash may remember executable paths

Bash has a hash table that remembers the paths of external commands already looked up. You can inspect and clear the cache:

~~~bash
hash
hash -t git
hash -r
~~~

<code>hash -t git</code> only succeeds if Bash has already cached a path for that name. <code>hash -r</code> clears the table so Bash searches again.

However, Bash normally refreshes its hash table automatically when the PATH variable is reassigned. Therefore, do not assume every case of running an old version is caused by hashing. First check aliases/functions, the actual PATH, paths inside scripts, and the active shell session.

### 8.3. Terminals and CI do not share the same environment

A terminal may load a personal profile or have PATH augmented by a version manager. A CI job, scheduler, or system service may launch in a different environment.

Bash:

~~~bash
printf 'Parent PATH=%s\n' "$PATH"
bash -c 'printf "Child PATH=%s\n" "$PATH"'
~~~

PowerShell:

~~~powershell
Write-Output "Parent PATH=$env:PATH"
pwsh -NoProfile -NonInteractive -Command 'Write-Output "Child PATH=$env:PATH"'
~~~

In these examples, the child process normally inherits PATH from the parent. However, a job launched directly by a separate runner receives the runner's environment and does not automatically inherit PATH from your personal terminal.

On Windows, changing PATH through the configuration UI usually does not update environment variables in **already-open processes**. Always inspect PATH directly inside the failing process and restart terminals/applications when needed to pick up a new environment.

### 8.4. The script invokes the program by a fixed path

~~~bash
/opt/app-v1/bin/report
~~~

Or:

~~~powershell
& 'C:\Tools\Old\report.exe'
~~~

These commands specify a particular file; changing PATH will not switch them to a different version.

### 8.5. Mismatched name, extension, or permissions

On Unix, <code>Tool</code> is usually not <code>tool</code>. The file must have appropriate execute permissions or execution mechanism. On Windows, <code>tool.exe</code>, <code>tool.cmd</code>, and <code>tool.ps1</code> are different file types and selection cannot be inferred solely from the base name.

## 9. Verifiably selecting programs in scripts

### 9.1. Checking existence and real path

In Bash, verify a command name:

~~~bash
if ! command -v git >/dev/null 2>&1; then
  printf 'git not found\n' >&2
  exit 127
fi

type -a git
git --version
~~~

<code>command -v</code> can match a shell function or builtin; if you need an **external program**, look it up with <code>type -P</code>:

~~~bash
if git_exe=$(type -P git); then
  printf 'Git executable: %s\n' "$git_exe"
  "$git_exe" --version
else
  printf 'Git file not found in PATH\n' >&2
  exit 127
fi
~~~

Double quotes around <code>"$git_exe"</code> are necessary if the path contains spaces. Invoking through the stored path avoids performing the bare-name lookup again.

In PowerShell:

~~~powershell
$gitCommand = Get-Command git -CommandType Application -ErrorAction SilentlyContinue |
    Select-Object -First 1

if ($null -eq $gitCommand) {
    throw 'Git application not found on PATH'
}

Write-Output "Git path: $($gitCommand.Source)"
& $gitCommand.Source --version
~~~

These examples assume Git is installed on the machine; for other projects, substitute the appropriate tool name. If tool version matters, verify the <code>--version</code> output against project criteria.

### 9.2. Scoped PATH modifications for a task

Bash:

~~~bash
PATH="/opt/my-tools/bin:$PATH" bash ./build.sh
~~~

PATH is modified only for that invocation and child processes it spawns. Avoid updating system-wide PATH just to test one tool.

PowerShell on Windows:

~~~powershell
$oldPath = $env:PATH
try {
    $env:PATH = "C:\MyTools\bin;$oldPath"
    & ./build.ps1
}
finally {
    $env:PATH = $oldPath
}
~~~

With PowerShell on Unix, use the operating system's appropriate separator instead of hardcoding <code>;</code>.

### 9.3. When should you use an absolute path?

Consider it when a machine has multiple SDKs or multiple Python/Java/Git versions, when CI requires a fixed environment, or when a command is shadowed by a function/alias.

~~~bash
"/opt/app-v2/bin/report" --version
~~~

~~~powershell
& 'C:\Tools\V2\report.exe' --version
~~~

Absolute paths clarify which file is run, though they can make scripts less portable across machines. For multi-environment projects, pass the tool path via configuration or an environment variable, then verify the file and version before use.

## 10. Security risks caused by PATH order

Suppose PATH contains:

~~~text
/shared/writable:/usr/bin:/bin
~~~

If <code>/shared/writable</code> allows untrusted users to create files, a file with the same name as a system tool could be chosen ahead of the official version. The risk increases when a script runs with higher privileges than the user who can write to that directory.

Safe practices:

- Only include managed and trusted directories in PATH.
- Never put download directories, temporary directories, or broadly writable shared directories at the front of PATH in important jobs.
- Avoid adding <code>.</code> to PATH just to run files in the current directory; write <code>./tool</code> explicitly when intended.
- On Unix, an empty PATH element (such as an extra leading/middle/trailing <code>:</code>) can be interpreted as the current directory; inspect and remove it if unintended.
- For critical commands, use verified executable paths and record the program version used.

A virtual environment or version manager may **intentionally** prepend its directory to PATH. That is a valid design when configured explicitly, yet you still must verify which command gets selected at runtime.

## 11. Diagnostic workflow when a command runs the wrong version

1. **Identify the actual shell in use:** Bash, PowerShell, or CMD? Is the job running from a terminal, script, or CI?
2. **Check the invocation syntax:** bare name, name with extension, or explicit path?
3. **Print PATH right where the error occurs:** do not rely solely on your personal terminal's PATH.
4. **List candidates:** in Bash use <code>type -a command_name</code>; in PowerShell use <code>Get-Command command_name -All</code>.
5. **Inspect the selected command type:** alias/function/builtin/cmdlet or external application.
6. **Check cache, extensions, and permissions:** Bash hash, Windows PATHEXT, Unix execute permissions.
7. **Try invoking the exact file via an explicit path:** verify output, version, stderr, and exit code.
8. **Fix at the right scope:** job environment, process PATH, profile, or configuration parameters; re-test under real conditions.

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Same command name runs different version | PATH directories ordered differently | Inspect PATH, <code>type -a</code>, or <code>Get-Command -All</code> |
| Changed PATH but Bash still invokes builtin | Builtin/function/alias takes precedence | <code>type command_name</code> |
| Works in terminal, fails in CI | Runner has different PATH | Print PATH and version inside CI |
| Bash uses old path | Hash table or old configuration | <code>hash</code>, <code>hash -r</code>, and inspect PATH |
| Windows picks different extension | Lookup mechanism and PATHEXT | <code>Get-Command -All</code>, <code>$env:PATHEXT</code> |
| File in current directory fails by bare name | Current directory is not searched | Invoke <code>./file</code> or <code>.\file.exe</code> |

## 12. Practice and self-check

### Exercise 1: Classifying a command name in Bash

~~~bash
type -a printf
type -P printf
type -a cd
command -v cd
~~~

**Question:** Why does <code>cd</code> normally work without an executable file in <code>/usr/bin</code>? Why can <code>printf</code> exist on disk yet Bash still not choose the external file?

**Hint:** Both have builtin versions. The <code>cd</code> command needs to change the working directory of the running shell itself.

### Exercise 2: Reversing PATH order

Run the experiment in Section 5, then create a third directory <code>third</code> containing a <code>demo-lookup</code> file that prints <code>THIRD</code>. Try two orders:

~~~text
third:first:second
second:third:first
~~~

**Requirement:** Record the output of <code>type -a demo-lookup</code> and the output of running <code>demo-lookup</code>. Compare the first listed file with the program that actually executes.

### Exercise 3: Observing PowerShell

~~~powershell
Get-Command dir -All
Get-Command where -All
Get-Command pwsh -All
~~~

**Question:** Which are aliases, cmdlets, and applications? When <code>pwsh</code> is not in PATH, what do you get?

### Exercise 4: Write a script to check a program

Write a script that accepts a tool name as an argument, prints the actual external program path and version, and returns a non-zero exit code if the tool is missing.

**Criteria:** arguments are properly quoted; no reliance on personal aliases; error messages sent to stderr; exit code verifiable in Bash or PowerShell.

### Exercise 5: Scenario analysis

A machine has two files:

~~~text
/opt/python-old/bin/python
/opt/python-new/bin/python
~~~

A job sets PATH to:

~~~text
/opt/python-old/bin:/opt/python-new/bin:/usr/bin
~~~

**Question:** Which version does the job select if no alias/function/builtin shadows the name and both files are executable? Propose two ways to fix this without changing the machine-wide PATH.

**Hint:** The <code>python-old</code> directory comes first. You can change the PATH order for just that job or invoke the interpreter via a verified path.

### Quick self-check questions

1. **Does PATH determine every command invocation?** No; shells also have aliases, functions, builtins, cmdlets, and explicitly specified paths.
2. **What is the usual PATH separator on Unix and Windows?** Unix uses <code>:</code>, Windows uses <code>;</code>.
3. **Command to view all candidates in Bash?** <code>type -a command_name</code>.
4. **Command to view all definitions in PowerShell?** <code>Get-Command command_name -All</code>.
5. **Why does <code>where.exe</code> not fully replace <code>Get-Command</code>?** Because it searches for files using Windows mechanisms and does not reflect all aliases/functions/cmdlets.
6. **What is <code>hash -r</code> used for in Bash?** Clears remembered command paths to force re-lookup when needed.
7. **Which file is chosen if two directories contain duplicate-named external programs?** The valid candidate in the directory found first according to the shell's lookup mechanism.
8. **Does changing a child process's PATH modify the parent's PATH?** No; each process has its own environment.

---

**Remember:** PATH is a list of directories searched in order, but to know **exactly which command will run**, you must consider shell precedence, explicit paths, extensions, execute permissions, and launch environments. In scripts and CI, verify the actual program, version, and exit code, then configure PATH or program paths within a controllable scope.
