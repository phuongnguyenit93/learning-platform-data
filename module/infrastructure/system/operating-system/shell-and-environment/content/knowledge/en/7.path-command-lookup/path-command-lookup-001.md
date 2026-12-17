# PATH Is the List of Places to Look for Programs

## 1. What problem does PATH solve?

When typing `git status`, `python --version`, or `node app.js` in the terminal, users usually do not enter the full path to the executable file. The shell must find which program corresponds to the name `git`, `python`, or `node`. The **`PATH`** environment variable is one of the main sources of information the shell uses to locate programs.

`PATH` contains a **list of directories**, not a list of executable files. The shell typically searches the directories in the order listed in the variable to find a program with the requested name. If a program name exists in multiple places, the order and command resolution rules can change which version gets executed.

This is the foundation of the **PATH and Command Lookup** chapter in the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module: mastering paths, quoting, environment variables, input/output streams, exit codes, and the differences between Bash and PowerShell to make automation easy to verify. A script can be syntactically valid yet still fail because it finds the wrong program or cannot find any program at all.

Real-world scenarios:

- Git is installed, but running `git` reports “command not found” or “not recognized”.
- A machine has multiple Python versions; terminal A runs a different version from terminal B.
- A compiler is installed, but a CI job or service cannot find it.
- An untrusted tool is placed earlier than the real tool in the search list.
- A directory was added to PATH, but an already-open shell still does not use the new configuration.

> Remember: **PATH helps locate program files when invoked by name**. It does not by itself determine the current working directory, where a program reads data from, execution permissions, or whether a program was installed successfully.

## 2. Structure of PATH and illustrative examples

### 2.1. PATH on Unix/Linux/macOS

A hypothetical PATH string:

```text
/usr/local/bin:/usr/bin:/bin:/home/learner/.local/bin
```

On typical Unix systems, a **colon `:`** separates directories. When the shell needs to look up an external program name, it may check `/usr/local/bin`, `/usr/bin`, `/bin`, and then `/home/learner/.local/bin` in order.

This order matters. If both `/usr/local/bin/tool` and `/usr/bin/tool` exist and are eligible to run, the position appearing earlier is generally preferred during external program lookup.

Read the PATH of the current Bash session:

```bash
printf 'PATH=%s\n' "$PATH"
```

To display it more readably:

```bash
printf '%s\n' "$PATH" | tr ':' '\n'
```

The `tr` command turns the separator into newlines for inspection; this example applies to Unix-style PATH and assumes the `tr` tool is available. If PATH contains an empty component, this display method may produce a blank line: do not automatically ignore it because in many Unix environments, an empty component has a special meaning.

### 2.2. PATH on Windows

An illustrative Windows PATH string:

```text
C:\Windows\System32;C:\Windows;C:\Tools\bin;C:\Program Files\Acme\bin
```

On Windows, entries are typically separated by a **semicolon `;`**. Paths containing spaces such as `C:\Program Files\Acme\bin` are valid. When configuring PATH, do not add quotes `"..."` inside the content of an individual entry just because the directory name has spaces.

Inspect PATH in PowerShell:

```powershell
$env:PATH
$env:PATH -split [regex]::Escape([string][IO.Path]::PathSeparator)
```

`[IO.Path]::PathSeparator` returns the platform-specific separator, usually `;` on Windows and `:` on Unix. PowerShell runs across multiple platforms, so use the appropriate platform value instead of hardcoding the separator in shared scripts.

### 2.3. Visualizing the lookup process

```mermaid
flowchart TD
    A["User enters: tool --version"] --> B["Shell resolves the name tool"]
    B --> C{"Matched alias / function / builtin / cmdlet?"}
    C -->|"Yes"| D["Execute command according to identified type"]
    C -->|"No"| E["Look up external program"]
    E --> F["Scan PATH directories per shell/OS rules"]
    F --> G{"Found valid program?"}
    G -->|"Yes"| H["Launch the program"]
    G -->|"No"| I["Report command not found"]
```

The diagram is a high-level model: **PATH is not the only resolution layer**. Aliases, functions, builtins/cmdlets, execution policies, lookup caches, and Windows-specific rules can also affect the result.

## 3. PATH is a list of *directories*, not a path to a file

Suppose there is an executable file:

```text
/opt/acme/bin/acme-cli
```

If you want to run it with the command `acme-cli`, the entry to add to PATH is the directory **`/opt/acme/bin`**, not the file path `/opt/acme/bin/acme-cli`.

**Wrong intent:**

```bash
# Do not apply this incorrect example to a real environment:
# PATH="/opt/acme/bin/acme-cli:$PATH"
```

**Correct intent:**

```bash
# Apply only when /opt/acme/bin actually contains the needed tool:
PATH="/opt/acme/bin:$PATH"
```

If you do not want to modify PATH, you can invoke the program using an **explicit path**:

```bash
# Syntax example, run only if this file actually exists:
# /opt/acme/bin/acme-cli --version
```

In PowerShell on Windows, if the executable resides at `C:\Tools\Acme\acme-cli.exe`, you can also invoke it directly:

```powershell
# Syntax example, run only when the file exists:
# & 'C:\Tools\Acme\acme-cli.exe' --version
```

PowerShell's call operator `&` is very useful when a program path contains spaces or is stored in a variable. Quoting here ensures the path is **a single argument specifying the program**, which differs from how a directory list is stored inside the `PATH` variable.

## 4. PATH order and version selection rules

Suppose a machine has two installations of a tool:

```text
/usr/local/bin/tool      # Version A
/opt/company/bin/tool    # Version B
```

With PATH:

```text
/opt/company/bin:/usr/local/bin:/usr/bin:/bin
```

When the command `tool` is looked up as an external program, the version in `/opt/company/bin` usually wins because that directory appears first. If the order is reversed, the result can change.

Do not assume “the newest version will be selected” or “the most recently installed version will be used”. PATH defines the **search order**, without checking version numbers. A newly installed program can be shadowed by an older version in an earlier directory.

### 4.1. Checking the exact program in Bash

```bash
command -v git
type -a git
type -P git
```

- `command -v git` shows how Bash identifies the name `git`; the result may be an alias, function, builtin, or external program path.
- `type -a git` lists the ways Bash can resolve the name, useful when you suspect multiple versions exist.
- `type -P git` asks Bash to search for an executable file along the search path, useful when distinguishing a file path from an alias/function; this specific behavior is a Bash feature.

Example with a tool that shares a name with a builtin:

```bash
type -a printf
type -a cd
```

`printf` is typically a Bash builtin even though an external program with the same name may also exist. `cd` is a shell builtin for changing directories. Therefore, **searching for a file in PATH alone is not enough to conclude which command will actually run**.

### 4.2. Checking in PowerShell

```powershell
Get-Command git
Get-Command git -All
Get-Command Get-Location -All
```

`Get-Command` returns information about the command type and the path or command source where applicable. PowerShell has a command resolution system covering aliases, functions, cmdlets, and external programs; the prioritized command might not be the file you expect.

To view key properties:

```powershell
Get-Command git -All |
    Select-Object CommandType, Name, Source, Definition
```

On Windows, the `where.exe` utility is available:

```powershell
where.exe git
```

`where.exe` searches for files according to Windows utility rules, useful for finding executables and duplicate copies. It **does not replace `Get-Command`** for checking all PowerShell aliases, functions, and cmdlets. In PowerShell, `where` is also commonly an alias for `Where-Object`, so write `where.exe` explicitly when you want to invoke the Windows utility.

## 5. Paths with separators: when is PATH not used?

In Bash, if a command name contains a slash `/`, the shell generally treats it as a **specified path** and does not search for that name sequentially in PATH.

```bash
./build.sh          # File in the current directory
../tools/runner     # File in the parent directory's tools folder
/usr/bin/git        # Absolute path
```

These examples are illustrative syntax and only run when the file actually exists and meets execution requirements. The path `./build.sh` depends on the current working directory (CWD), regardless of whether the directory containing the script appears in PATH.

In PowerShell, you should also use an explicit path when running a file at the current location:

```powershell
.\build.ps1
& '.\my tool.exe' --help
```

In PowerShell, `.ps1` files may be subject to execution policies or local security conditions; **having the right path and seeing the file exist** does not guarantee it can run successfully.

Another difference to remember: PowerShell does not by default prioritize executing a program from the current directory just because you type its short name. For a tool located right in CWD, syntax such as `.\tool.exe` or `./tool` expresses the intent clearly. For native programs and Windows APIs, lookup rules can differ, so always verify the actual tool with `Get-Command` or by invoking a specific path.

## 6. PATH, working directory, and data paths

Three concepts that are easily confused:

| Concept | Question it answers | Example |
| --- | --- | --- |
| **PATH** | Which directories does the shell search for a command's executable file? | `/usr/bin:/bin` |
| **Working directory (CWD)** | Where are the program's relative paths resolved from? | `./config.yml` |
| **Specific file path** | Which exact file or directory is being invoked/opened? | `/opt/tools/run`, `C:\Work\data.csv` |

Suppose you run:

```bash
python ./scripts/report.py
```

The shell locates the **`python` program** according to command resolution and PATH; then `./scripts/report.py` is normally passed as a relative path argument for Python to handle in the program's context. Adding the `scripts` directory to PATH **does not automatically fix the `./scripts/report.py` path**.

A program can be located accurately yet read the wrong `./config.yml` if the CWD is wrong. When encountering a “file not found” error, determine whether it is **program not found** or **the program cannot find a data file** before editing PATH.

## 7. Adding a directory to PATH in Bash

### 7.1. Changing only the current shell session

Suppose a tool has been installed at `$HOME/.local/bin`. Reference operation:

```bash
export PATH="$HOME/.local/bin:$PATH"
```

This command puts the new directory at the **front** of the list so it takes priority during external program lookup. Because `PATH` is exported, child processes normally receive the updated value.

Place it at the **end** to preserve the priority order of existing directories:

```bash
export PATH="$PATH:$HOME/.local/bin"
```

Deciding whether to prepend or append must be intentional. Prepending is often needed when you want to use a project's version of a tool; appending is more appropriate if you only want a fallback path. **Never add an untrusted directory to the front of PATH**.

### 7.2. Changing only for a single command

To avoid modifying the entire shell session, you can supply the new PATH for just one program invocation:

```bash
PATH="$HOME/.local/bin:$PATH" bash -c 'command -v git || true'
```

The child Bash receives the PATH passed for this invocation; PATH in the parent shell keeps its old value. The example only checks whether `git` can be found; it does not require any tool inside `$HOME/.local/bin` to actually exist.

Or isolate the PATH modification inside a **subshell**:

```bash
(
    export PATH="$HOME/.local/bin:$PATH"
    printf 'PATH in subshell: %s\n' "$PATH"
)
printf 'PATH in parent shell: %s\n' "$PATH"
```

Bash's `( ... )` grouping runs in a subshell context, so PATH changes inside do not update the PATH variable in the outer shell.

### 7.3. Changes in scripts and persistent changes

A Bash script that modifies PATH itself normally affects only the **script process** and processes it launches. If you run:

```bash
bash setup-env.sh
```

then an `export PATH=...` inside the script usually **does not change the parent terminal's PATH**. If you intentionally want a script to update variables in an interactive shell, Bash provides `source setup-env.sh`, though you should only source trusted scripts and understand their side effects because the contents execute in the current shell.

For persistent configuration, an interactive shell may read startup files such as `~/.bashrc` or `~/.profile` depending on session type and system setup. **There is no single startup file that applies to every Bash on every OS**; verify the login/interactive shell type and environment conventions before editing.

In CI or services, explicitly declare PATH in the job/service configuration rather than relying on personal terminal configuration files.

## 8. Changing PATH in PowerShell

### 8.1. Within the current PowerShell process only

On Windows, for example when a tool is in `C:\Tools\bin`:

```powershell
$env:PATH = 'C:\Tools\bin' + [IO.Path]::PathSeparator + $env:PATH
```

On Linux/macOS using PowerShell, replace the prefix with a platform-appropriate directory; concatenation using `[IO.Path]::PathSeparator` ensures the proper separator is used.

This command updates only the environment of the **current PowerShell process** and child processes launched afterward. It does not permanently change the PATH value stored in the operating system configuration.

If you need to restore the value after a block of operations:

```powershell
$LpdOriginalPath = $env:PATH
try {
    $env:PATH = 'C:\Tools\bin' + [IO.Path]::PathSeparator + $LpdOriginalPath
    Get-Command git -ErrorAction SilentlyContinue
} finally {
    $env:PATH = $LpdOriginalPath
}
```

The example only illustrates state restoration and does not require the sample directory to exist. The `$LpdOriginalPath` variable holds the value before the operation; `finally` guarantees the restoration code runs when exiting the block under the `try/finally` mechanism.

### 8.2. Current session PATH vs. stored PATH on Windows

On Windows, environment configuration typically exists at different scopes, such as **User** and **Machine**. A process receives its environment when launched; therefore, changing a stored system value does not automatically sync to every already-running process.

PowerShell can read values by scope using .NET APIs:

```powershell
[Environment]::GetEnvironmentVariable('Path', 'Process')
[Environment]::GetEnvironmentVariable('Path', 'User')
[Environment]::GetEnvironmentVariable('Path', 'Machine')
```

These are read operations. Writing User/Machine PATH has effects beyond the current session and may require appropriate privileges. When making persistent changes, preserve existing PATH entries and avoid duplicates or corrupting the configuration. New processes/terminals need to be launched through a mechanism that picks up the new environment; do not assume every existing window updates immediately.

### 8.3. PATHEXT on Windows

Windows also has the `PATHEXT` variable, which typically lists program extensions considered when a user invokes a name without an extension, such as `.COM`, `.EXE`, `.BAT`, and `.CMD`. Actual rules depend on the shell and Windows mechanism in use.

Inspect in PowerShell on Windows:

```powershell
$env:PATHEXT
Get-Command python -All
```

Thus, when typing `tool` on Windows, the lookup mechanism does not necessarily search only for a file literally named `tool`, but may also check names with matching extensions. Do not try to edit `PATHEXT` to fix an installation error before identifying what is actually wrong.

## 9. Other factors that can make command lookup differ from expectations

### 9.1. Aliases, functions, builtins, and cmdlets

In Bash, aliases, shell functions, and builtins can be matched before searching for an external program file via PATH. In PowerShell, aliases, functions, cmdlets, and applications also follow their own precedence rules.

```bash
type -a ls
type -a echo
```

```powershell
Get-Command ls -All
Get-Command echo -All
```

This explains why two users with the same PATH can type `ls` and get different results or formatting. Rely on the **actual shell's** lookup tools, not just printing PATH.

### 9.2. The shell's command lookup cache

Bash has a mechanism for remembering previously found program paths, commonly called a **hash table**. In some situations where an executable's location changes, the cache can cause unexpected results.

```bash
hash                 # Display cache info if any
hash -r              # Clear remembered path entries
type -a git
```

Reassigning PATH in Bash normally invalidates the lookup cache, but when diagnosing cases where a file was moved or an old command persists, `hash -r` is a useful tool. Not every shell uses the same `hash` syntax.

### 9.3. Permissions, executables, and protection policies

Having a file inside a PATH directory is **not enough for a command to run**. On Unix, the file may lack execute permission, have an incompatible file format, lack the interpreter specified in its shebang, or be inaccessible due to parent directory permissions.

Check on Unix:

```bash
command -v git
ls -l "$(command -v git)"   # Use only when command -v returns a valid file path
```

On Windows, you may also encounter security policies, ACL permissions, or launch restrictions. Never “fix” a program lookup error by opening permissions on an entire directory or disabling protection mechanisms; inspect the path and the real root cause.

### 9.4. Same name but different versions

When multiple runtimes coexist, PATH only reflects **priority order**, while a version manager, shim, or launcher may decide the next step. For instance, `python` may point to a shim that selects a runtime based on project configuration.

To check, combine:

```bash
type -a python
python --version
```

or in PowerShell:

```powershell
Get-Command python -All
python --version
```

The version-printing command must be run in the **exact context** of the job/script being diagnosed, because PATH in a personal terminal and in CI/services can differ.

## 10. Security risks when configuring PATH

### 10.1. Untrusted directory appearing first

If a directory where others can write arbitrarily is placed before trusted tool directories, they can create an executable with the same name as a command your script routinely uses. When the script invokes the short name, the unintended program may be chosen.

Hypothetical PATH example on Unix:

```text
/tmp/shared-tools:/usr/bin:/bin
```

If `/tmp/shared-tools` allows untrusted users to place files in it, putting it at the front of PATH poses a risk. **Do not copy this example into a real PATH**. Use directories managed by operators or the system, with appropriate write permissions and verified tool sources.

### 10.2. Empty components and the current directory

In many Unix shells, a PATH containing an empty component, such as:

```text
/usr/bin::/bin
```

can cause the current directory to be treated as a program search location. Similarly, placing `.` in PATH specifies searching for programs in CWD. This creates a risk of running a similarly named program placed inside an untrusted working directory.

Avoid:

```bash
# Examples to avoid:
# PATH=".:$PATH"
# PATH="$PATH:"
```

Do not assume this behavior is identical across all PowerShell versions or all Windows launch APIs; each environment has its own rules. When you need to run a file in CWD, **specify an explicit path** after verifying the file, rather than adding CWD to the global search list.

### 10.3. The PATH environment variable is not a secret store

PATH can reveal information about tool installation locations, directory names, or machine layout. Never embed tokens or passwords in PATH directory names and print the full PATH to public logs. When operational support is needed, report the **relevant directory** and the resolved command rather than dumping the entire environment.

## 11. Diagnosing “command not found” errors

| Symptom | Causes to check | Approach |
| --- | --- | --- |
| `command not found` in Bash | Wrong name, not installed, PATH missing directory, or file not executable | `type -a name`, `command -v name`, inspect installation directory. |
| `not recognized` in PowerShell | Name/path mismatch, current session PATH missing entry | `Get-Command name -All`, inspect `$env:PATH`. |
| Works in terminal but fails in CI | Different PATH, shell, CWD, and launch environment | Print non-sensitive info inside the job; compare program paths. |
| Wrong version runs | Another version precedes it in PATH, alias/shim/launcher | `type -a` or `Get-Command -All`; check actual program version. |
| Installed, but old terminal does not see it | Running process has not picked up updated PATH config | Check current PATH, start a new session per config mechanism, or set entry temporarily. |
| File found but will not run | Missing permissions, wrong format, missing dependencies, security policy | Check executable file, permissions, and specific OS error. |
| Program runs but cannot find `./config.yml` | Data path depends on CWD | Check CWD and file path; do not mechanically edit PATH. |

Recommended investigation workflow:

1. **Identify the exact shell and version:** Bash, Windows PowerShell 5.1, or PowerShell 7+.
2. **Find how the shell resolves the command:** use `type -a`/`command -v` on Bash or `Get-Command -All` on PowerShell.
3. **Confirm the actual executable file:** installation location, required extensions on Windows, access permissions, and version.
4. **Observe the PATH used by the failing process:** do not use another terminal's PATH to infer CI/service configuration.
5. **Adjust the smallest scope and re-verify:** test with an absolute path or temporary PATH; only after confirming the root cause should you decide to save a persistent configuration.

When reporting an error, record the *command run*, *shell and version*, *how the command name resolved*, *resulting path*, *exit code*, and *error message*. These details help distinguish installation issues, command lookup issues, and program execution issues.

## 12. Hands-on exercises

### Exercise A — Analyzing order

Suppose there are two matching executables:

```text
/opt/course/bin/demo   -> course version
/usr/local/bin/demo    -> local version
```

PATH is:

```text
/usr/local/bin:/opt/course/bin:/usr/bin
```

**Question:** When Bash needs to locate an external program named `demo` with no shadowing alias/function/builtin, which version is preferred?

**Answer:** The version at `/usr/local/bin/demo` because its containing directory comes first. Swapping the two directories can change the result.

### Exercise B — Identifying the PATH entry to add

A tool has the full path:

```text
/home/learner/tools/report-cli
```

**Question:** Which path should be added to PATH to invoke `report-cli` by name, assuming the file has appropriate execute permissions?

**Answer:** Add **`/home/learner/tools`**. Do not add the full path including `report-cli` to the directory list.

### Exercise C — Does the parent shell's PATH change?

Run in Bash:

```bash
lpd_before_path=$PATH
(
    PATH="$HOME/.local/bin:$PATH"
    export PATH
    printf 'In child: %s\n' "$PATH"
)
if [[ $PATH == "$lpd_before_path" ]]; then
    printf 'Parent shell unchanged\n'
fi
```

**Prediction:** Prints the message `Parent shell unchanged`. Assigning PATH inside a subshell does not propagate back to the parent Bash environment.

### Exercise D — Why does PowerShell not run a file in CWD?

Suppose `tool.exe` is in the current directory, and that directory is not in PATH. Calling `tool` fails to find the program.

**How to state intent clearly in PowerShell on Windows:**

```powershell
# Run only if the file exists and is trusted:
# .\tool.exe
```

There is no need to add the current directory to PATH just to invoke a specific file. For files in other directories, use the full path and the call operator `&` when needed.

### Exercise E — Which command reveals the command type?

In Bash:

```bash
type -a cd
type -a printf
```

In PowerShell:

```powershell
Get-Command cd -All
Get-Command Get-Location -All
```

**Observation:** `cd` can be a builtin in Bash yet an alias to `Set-Location` in PowerShell. The two shells do not use PATH the same way for every command name.

### Exercise F — Identifying risky configurations

A Unix PATH has the form:

```text
.:/tmp/untrusted:/usr/bin:/bin
```

**Question:** What are the risks?

**Answer:** `.` makes CWD a program search location; `/tmp/untrusted` may allow others to place an executable with the same name. Remove untrusted entries from the search string and only add directories you control.

## 13. Principles for using PATH in automation

When writing scripts for a laptop, interactive terminal, CI, or services, clearly identify **where the tool to run is installed** and **which PATH the process actually receives**. PATH can vary across users, shell sessions, elevated environments, and automation jobs.

A reliable script should:

- Use the shell's own command lookup tools when verifying a tool; if a specific version must be used, consider invoking an explicitly defined executable path.
- Add **directories** to PATH at the smallest scope, keep the order intentional, and avoid untrusted directories.
- Understand that PATH is for locating **programs**, while CWD resolves many **relative data paths**.
- Keep paths containing spaces as a single value when invoking commands and never embed quotes inside individual entries of the PATH variable.
- Verify the result after making changes using the exact command, shell version, and deployment environment that will be used.

PATH is an ordered search list; it connects short command names to executable programs. Understanding how the shell prioritizes aliases, functions, builtins/cmdlets, and how it searches for external programs helps you avoid version mismatches, fix configuration errors accurately, and reduce the risk of accidentally running untrusted code.
