# Roles of command, type, Get-Command, and Equivalent Lookup Tools

When a user types `git`, `python`, `cd`, or `ls`, the shell must determine whether that name represents an **external program**, **internal command**, **function**, **alias**, or another command type. Having the same name does not guarantee two machines or two shells execute the same thing. In automation tasks, understanding command name resolution helps prevent running the wrong version, diagnose `PATH` accurately, and detect dependencies before executing scripts.

Within the **Command Execution** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson focuses on three tools: **Bash's `command` and `type`**, along with **PowerShell's `Get-Command`**. We also compare them with `which`, `where.exe`, `Get-Alias`, and other lookup utilities.

## 1. Why Look Up a Command Before Executing?

Look at two Bash lines:

```bash
git --version
printf 'Hello\n'
```

`git` is typically an executable located via `PATH`, whereas `printf` is a Bash builtin and on many operating systems also has a separate executable version. If a user defines a function or alias with the same name, how the shell handles it can change.

Key questions are:

- **Is the command recognized by the current shell?** This differs from whether a software package is installed on the machine.
- **What type of command is it?** Alias, function, builtin, keyword, cmdlet, or executable?
- **Which target is chosen first?** Multiple executables with the same name may exist in different `PATH` directories.
- **Will the found name actually run successfully?** Name resolution is only the first step; permissions, interpreters, libraries, and parameters can still cause failures.

Conceptual diagram:

```text
                 User / script
                         |
                         v
                 Enter command name
                         |
                         v
               Shell parses syntax
                         |
             +-----------+-----------+
             |                       |
             v                       v
     Alias / keyword           Regular command name
     per shell rules                  |
                                     v
                             Function / builtin
                                     |
                           if external lookup needed
                                     |
                                     v
                              Search via PATH
                                     |
                                     v
                               Run program
```

The diagram only illustrates **categories of resolution**, not an absolute order for every shell. Bash recognizes keywords and expands aliases during parsing; PowerShell has cmdlets and different rules. Commands containing `/` on Unix or an explicit path on Windows typically do not need bare-name `PATH` lookup.

## 2. `command` in Bash: Checking Command Names and Bypassing Functions

`command` is a shell utility/builtin. Three main forms:

| Syntax | Effect | Use Case |
| --- | --- | --- |
| `command -v name` | Prints a concise form of how the shell recognizes `name` and returns a success exit code if found | Checking command availability in scripts |
| `command -V name` | Describes in greater detail what the name resolves to | Manual troubleshooting |
| `command name args` | Executes the command while bypassing colliding shell functions during target lookup | Preventing a function from shadowing a builtin or program |

Examples:

```bash
command -v git
command -v printf
command -v cd
command -V git
command -V cd
```

Output depends on the system. `command -v git` might print `/usr/bin/git`, while `command -v cd` might print just `cd` because `cd` is a builtin. `command -V` usually gives a clearer human-readable description, though **it does not have a stable text format for script parsing**.

### 2.1. Using the Exit Code of `command -v`

```bash
if command -v git >/dev/null 2>&1; then
  printf 'git is recognized\n'
else
  printf 'ERROR: git not found\n' >&2
  exit 127
fi
```

`>/dev/null` hides standard output and `2>&1` sends error output to the same destination. The `if` statement uses the **exit code**: normally `0` means the command name resolved; a non-zero value reports it was not found. This is an appropriate pattern for dependency checks.

**Limitation:** `command -v` can match an **alias, function, or builtin**. Therefore, it **does not guarantee** the looked-up name is an actual executable file, nor does it prove the command will run without errors.

### 2.2. Does `command name` Force Running an Executable?

No. `command` bypasses **colliding shell functions** during command execution lookup, but it can still invoke a **builtin**. Test this in a subshell so you do not modify your working environment:

```bash
(
  printf() {
    builtin printf 'FUNCTION: %s\n' "$*"
  }

  printf 'test'
  command printf 'BUILTIN: %s\n' 'test'
  type -a printf
)
```

On the first call, `printf` invokes the newly declared function; `command printf` skips the function and uses Bash's builtin. `type -a` shows all name resolutions active in the subshell.

Aliases are a special case: Bash expands aliases when reading and parsing the command line, before regular command invocation. Do not treat `command` as a guaranteed shield against all aliases or unusual shell configurations; understand the actual execution environment.

### 2.3. `command -p`

Some shells support `command -p name` to search for standard utilities using a system-supplied default `PATH` per POSIX rules. It is **not synonymous** with "pick only external files and ignore all builtins." To find an executable path in **Bash**, see `type -P` in the next section.

## 3. Bash's `type`: Knowing What Kind of Command a Name Is

`type` is a Bash builtin that generally gives a clearer answer to "What is Bash calling?"

```bash
type git
type cd
type printf
type if
```

Output can indicate that `git` is an external file, `cd` or `printf` is a builtin, and `if` is a keyword. Useful options:

| Command | Role |
| --- | --- |
| `type name` | Describes how Bash resolves the priority target for the name |
| `type -a name` | Lists all candidates and definition tiers sharing the name visible to Bash |
| `type -t name` | Prints the type: `alias`, `keyword`, `function`, `builtin`, or `file` |
| `type -p name` | Prints the path if the chosen lookup result is an external file under Bash rules |
| `type -P name` | Forces executable lookup along `PATH` even if the name is shadowed by another layer |

Examples:

```bash
type -a ls
type -a printf
type -t cd
type -P git
```

`type -a ls` may return both an alias and an `ls` executable. `type -P printf` can return the path to the `printf` executable if the machine has that file, even though `printf` is usually called as a builtin.

Key difference:

```bash
# Any valid definition of printf?
command -v printf

# Is there a printf executable found via PATH?
type -P printf
```

The first command usually returns the builtin name, whereas the second may return a path like `/usr/bin/printf` or fail if no external file exists.

**Compatibility scope:** The options `-a`, `-t`, `-p`, and `-P` described here are specific to **Bash**. Do not apply them verbatim to `sh`, Fish, Zsh, or PowerShell, because syntax or meanings may differ.

## 4. Aliases, Functions, Builtins, and Executables Can Share the Same Name

In Bash, you can define:

```bash
alias ll='ls -alF'

show_project() {
  git status --short
}
```

`ll` is an alias and `show_project` is a function. Inspect:

```bash
type -a ll
type -a show_project
command -V show_project
```

If a name is both a function and a builtin or executable, **the function can shadow the ordinary command name**. In Bash, aliases are expanded during parsing (if alias expansion mode is enabled), and then the shell chooses how to execute the command name.

Try an isolated example:

```bash
(
  pwd() {
    builtin printf 'Function pwd called\n'
  }

  pwd
  command pwd
  builtin pwd
  type -a pwd
)
```

The first `pwd` runs the function; `command pwd` and `builtin pwd` use the builtin to print the current directory. Parentheses create a subshell so the new function does not persist after the test.

**Note:** `builtin` is a Bash builtin for calling internal commands. It does not work for arbitrary executable names, and you should not assume every POSIX shell provides a `builtin` utility.

## 5. `PATH`: The Directory List for Finding Executables

When Bash needs to locate an external executable for a name containing no `/`, it uses the directories in `PATH`. On Unix, directories are normally separated by colons (`:`).

```bash
printf '%s\n' "$PATH"
type -a python
type -P python
```

Example:

```text
PATH=/opt/tools/bin:/usr/local/bin:/usr/bin

/opt/tools/bin/python
/usr/bin/python
```

If two executables with the same name exist and are runnable, `PATH` lookup can pick the one in the earlier directory. This is a common reason why Python, Node, or Git versions differ between a local terminal and CI.

Paths containing `/` are handled differently:

```bash
./scripts/check.sh
/usr/bin/env
```

Because the name already includes a path, Bash does not search `PATH` for the name. This does not skip permission checks, script interpreter lookup, or dependency failures. If a script is in the current directory, use `./script.sh` rather than casually adding `.` to `PATH`, because doing so could cause the shell to accidentally run untrusted files.

### 5.1. Cache and Environment Notes

Bash can **remember resolved command paths** through its hash mechanism. When troubleshooting changes to where an executable is installed, inspect:

```bash
hash
hash -r
type -a tool
```

`hash -r` clears Bash's current command path cache; use it only when genuinely diagnosing caching. Other shells have different mechanisms. Changes to `PATH`, profiles, SSH sessions, containers, or user accounts can also alter command lookup results, so always check **directly in the failing environment**.

## 6. PowerShell's `Get-Command` Returns Information as Objects

PowerShell has command types such as **Alias, Function, Cmdlet, Application, ExternalScript**. `Get-Command` is the cmdlet for looking them up and returns objects carrying structured metadata rather than just path strings.

```powershell
Get-Command git
Get-Command Get-ChildItem
Get-Command cd
```

On a machine with Git installed, `git` is normally an `Application`. `Get-ChildItem` is a `Cmdlet`; `cd` is usually an `Alias` pointing to `Set-Location`.

Useful properties to inspect:

```powershell
Get-Command git |
    Select-Object Name, CommandType, Source, Definition
```

| Property | Meaning |
| --- | --- |
| `Name` | Command name |
| `CommandType` | Command type: `Alias`, `Function`, `Cmdlet`, `Application`, etc. |
| `Source` | Source, module, or path depending on type |
| `Definition` | Definition content/target depending on type |
| `Path` | Actual path on appropriate object types, such as `ApplicationInfo`; not uniformly present on all command types |

To find **all candidates** with the same name instead of only the prioritized one:

```powershell
Get-Command git -All |
    Format-Table CommandType, Name, Source, Definition -AutoSize
```

Results depend on the PowerShell session, search paths, and available modules. Actual diagnostics should rely on the running session itself.

### 6.1. Filtering by Command Type

```powershell
# Look up external executables only
Get-Command -Name git -CommandType Application

# Find process-management cmdlets
Get-Command -Name '*Process*' -CommandType Cmdlet

# Look up cmdlet syntax
Get-Command -Name Get-Process -Syntax
```

To invoke the exact executable found, use the **call operator** `&`:

```powershell
$gitExe = Get-Command -Name git -CommandType Application -ErrorAction SilentlyContinue

if ($null -eq $gitExe) {
    throw 'Git executable was not found'
}

& $gitExe.Path --version
```

`&` executes the program at the path taken from the executable object. This avoids relying solely on a short name that could collide with an alias, function, or other program. When a name or path comes from untrusted input, validation is still necessary.

### 6.2. Command Precedence Order in PowerShell

For a command name without an explicit path, the common precedence order in PowerShell is:

1. **Alias**
2. **Function**
3. **Cmdlet**
4. **External commands** such as executables or scripts

For example, `ls` in PowerShell is commonly an alias for `Get-ChildItem`; `ls` in Bash/Linux is usually an executable or a user-configured alias. Verify with:

```powershell
Get-Command ls -All
Get-Alias ls -ErrorAction SilentlyContinue
```

Automatic module loading, explicit paths, and other command types can affect specifics; `Get-Command -All` shows the candidates PowerShell detects.

PowerShell normally **does not run a file in the current directory by bare name**. Specify:

```powershell
.\tool.exe
.\build.ps1
```

`.ps1` scripts may also be subject to execution policy constraints and environment configuration. That is an **execution** concern, distinct from resolving the command name.

## 7. `type` and `where` in PowerShell Are Not Like Bash

In Bash, `type` is a builtin that describes commands:

```bash
type ls
command -v ls
```

In PowerShell, `type` is commonly an **alias for `Get-Content`** to read file contents; `where` is commonly an **alias for `Where-Object`** to filter pipeline objects. Thus:

```powershell
Get-Command type
Get-Command where
Get-Command ls -All
```

On Windows, if you want to use the **`where.exe`** executable finder while inside PowerShell, include the full filename:

```powershell
where.exe git
where.exe python
```

`where.exe` searches for files according to Windows rules, `PATH`, extensions/`PATHEXT`, and its search scope. It **knows nothing about PowerShell aliases, functions, or cmdlets**. Therefore `Get-Command dir` may recognize the `dir` alias while `where.exe dir` finds no `dir` executable.

In Command Prompt (`cmd.exe`), `where` normally calls the Windows utility, since PowerShell's `Where-Object` alias does not exist there:

```bat
where git
where python
echo %PATH%
```

Do not type `where.exe` on Linux/macOS assuming it exists there; it is a Windows tool.

## 8. `which`, `whereis`, `whence`, and Other Helper Tools

Many Unix guides use `which` to answer "where is the command?" However, **`which` does not behave completely uniformly across platforms** and typically focuses on searching `PATH` for executables. It may not accurately reflect aliases, functions, and builtins in your active Bash session.

| Tool | Environment | Strengths and Limitations |
| --- | --- | --- |
| `command -v` | POSIX shell/Bash | How the shell recognizes the name; can return an alias, function, or builtin |
| `command -V` | POSIX shell/Bash | Human-readable command description, useful for diagnostics |
| `type -a` | Bash | Lists candidates and identifies command-name tier |
| `type -P` | Bash | Finds external executable via `PATH` |
| `which` | Many Unix systems | Usually searches executable paths; alias/function handling is inconsistent |
| `whereis` | Some Unix/Linux systems | Searches binary/source/manual per its own rules, not necessarily matching what will execute |
| `whence` | Zsh and a few other shells | Resolves names per that shell's syntax, not necessarily identical to Bash |
| `Get-Command` | PowerShell | Returns alias/function/cmdlet/application/script info as objects |
| `Get-Alias` | PowerShell | Inspects aliases and their targets |
| `where.exe` | Windows | Searches files using Windows rules, unaware of cmdlets/aliases |
| `Get-Help` | PowerShell | Looks up cmdlet parameters, syntax, and examples |
| `help` / `man` | Bash/Unix | Documentation for builtins or programs; does not replace verifying the execution target |

When the goal is **"How does Bash currently interpret this name?"**, use:

```bash
type -a git
command -V git
```

When the goal is **"Can a POSIX script resolve this name?"**, use:

```sh
if command -v git >/dev/null 2>&1; then
  printf '%s\n' 'available'
fi
```

When the goal is **"Which command types sharing this name does PowerShell see?"**, use:

```powershell
Get-Command -Name git -All
```

## 9. Quick Comparison Table: Bash – PowerShell – Command Prompt

| Question | Bash | PowerShell | Command Prompt |
| --- | --- | --- | --- |
| Is the command recognized? | `command -v git` | `Get-Command git` | `where git` for executables |
| What type is the name? | `type git` | `Get-Command git \| Format-List *` | `where git` primarily gives paths |
| View colliding candidates? | `type -a git` | `Get-Command git -All` | `where git` |
| Search external executables only? | `type -P git` | `Get-Command git -CommandType Application` | `where git` |
| Inspect `PATH`? | `printf '%s\n' "$PATH"` | `$env:Path` | `echo %PATH%` |
| View aliases? | `alias` or `type -a name` | `Get-Alias` | No equivalent shell alias mechanism |
| View help? | `help command` or `man` | `Get-Help Get-Command -Examples` | `help` for applicable commands |

These are **per-shell options**, not a claim that every cell in a row works identically.

## 10. Troubleshooting Command Resolution Issues

### 10.1. Works in Terminal, Fails in CI with `command not found`

The cause is usually different `PATH`, user account, startup config, or runner environment. Inspect directly inside **the failing environment itself**:

```bash
printf 'PATH=%s\n' "$PATH"
command -v git || true
type -a git || true
```

PowerShell equivalent:

```powershell
$env:Path
Get-Command git -All -ErrorAction SilentlyContinue
```

Do not edit your personal shell profile and assume it automatically applies to cron, SSH, containers, or CI. Pass explicit input configuration and tool versions in the actual execution environment.

### 10.2. Typing `python` Runs the Wrong Version

```bash
type -a python
command -v python
python --version
```

In PowerShell on Windows:

```powershell
Get-Command python -All
where.exe python
python --version
```

There may be multiple Python installations, aliases, or version managers. Output from `where.exe` and `Get-Command` can differ due to different lookup mechanisms. Determine explicitly which executable gets selected first and verify the version of that specific executable.

### 10.3. `ls` Behaves Differently in Bash vs. PowerShell

In Bash, `ls` is usually an executable or a configured alias. In PowerShell, `ls` may be an alias for `Get-ChildItem`, returning objects that can be piped.

```powershell
Get-Command ls -All
Get-Alias ls -ErrorAction SilentlyContinue
```

Syntax and output differences stem from **the shell and command type**, not necessarily the terminal emulator.

### 10.4. Executable Found, Yet Execution Still Fails

Distinguish **name lookup failures** from **execution failures**:

1. Check the path: `./tool` in Bash or `.\tool.exe` in PowerShell if in the current directory.
2. Check colliding candidates: `type -a` or `Get-Command -All`.
3. Check `PATH` and, on Windows, executable extension/`PATHEXT` rules.
4. Check permissions, program architecture, script interpreter, dependent libraries, and arguments.
5. Read `stderr` and the exit code before deciding the root cause.

If the shell has already located the right executable, continuing to tweak `PATH` can complicate matters without fixing the real failure.

## 11. Checking Dependencies Before Running a Script

### Bash: Checking Recognized Command Names

```bash
#!/usr/bin/env bash

for name in git tar; do
  if ! command -v "$name" >/dev/null 2>&1; then
    printf 'ERROR: missing command: %s\n' "$name" >&2
    exit 127
  fi
done

printf 'Dependencies are available\n'
```

This pattern is easy to test and returns a non-zero exit code if a tool is missing. It accepts any name recognized by Bash, including a builtin or function with that name. If your workflow strictly requires **an external executable**, verify the path or use a Bash-specific tool such as `type -P`.

### PowerShell: Checking External Programs

```powershell
$requiredApps = @('git', 'tar')

foreach ($name in $requiredApps) {
    $app = Get-Command -Name $name -CommandType Application -ErrorAction SilentlyContinue

    if ($null -eq $app) {
        [Console]::Error.WriteLine("ERROR: missing executable: $name")
        exit 127
    }
}

Write-Output 'Dependencies are available'
```

If you need to pin a specific installation, capture the path from the `ApplicationInfo` object and invoke it explicitly, while also verifying its version. A file appearing in `PATH` may still fail to run or be the wrong version.

**Automation safety:** Do not prepend untrusted directories to `PATH`; do not concatenate input data and pass it to `eval` (Bash) or `Invoke-Expression` (PowerShell) for arbitrary execution; validate names/paths and parameters before invoking programs. Avoid letting scripts silently pick up an unintended colliding candidate.

## 12. Hands-On Direct Observation

### Exercise A — Builtin vs. Executable

In Bash:

```bash
command -v printf
type printf
type -a printf
type -P printf
```

**Expected:** `printf` is typically recognized as a builtin. If the system also has an external `printf` executable, `type -a` may list both and `type -P` returns the executable path. Not every environment includes the external binary.

### Exercise B — Function Shadowing a Builtin

```bash
(
  echo() {
    builtin printf 'CUSTOM: %s\n' "$*"
  }
  echo 'hello'
  command echo 'hello'
  type -a echo
)
```

**Expected:** The first command calls the function, `command echo` bypasses the function and uses the builtin; `type -a` helps explain the two choices. Parentheses confine changes to the subshell.

### Exercise C — Same Command Name, Different Shells

In Bash:

```bash
type -a ls
```

In PowerShell:

```powershell
Get-Command ls -All
Get-Command type -All
```

**Expected:** `ls` and `type` resolve differently across the two shells. Do not use PowerShell's `type` to look up command names as you would in Bash.

### Exercise D — Cmdlet/Alias vs. Actual Files on Windows

```powershell
Get-Command dir -All
where.exe dir
Get-Command cmd.exe -All
where.exe cmd
```

**Expected:** `dir` is recognized by PowerShell as an alias, whereas `where.exe` usually finds no executable of that name (unless the machine happens to have one). `cmd.exe` is an executable, so both tools can locate paths according to their respective rules.

### Exercise E — Short Dependency Report for CI

```bash
for name in git python; do
  if target=$(command -v "$name" 2>/dev/null); then
    printf '%s -> %s\n' "$name" "$target"
  else
    printf 'MISSING: %s\n' "$name" >&2
  fi
done
```

**Expected:** For resolvable names, the output shows the short value returned by `command -v`; this may be a builtin name or alias/function definition, not necessarily a file path.

## 13. Knowledge Self-Check

1. **Does a successful `command -v git` prove it is an external executable?** No. The name could be an alias, function, or builtin.
2. **Does `command name` always force running an executable from `PATH`?** No. It can still pick a builtin and primarily bypasses functions during lookup.
3. **In Bash, how should you view all colliding candidates for a name?** `type -a name`.
4. **In Bash, how do you find the external executable path even if a function shadows the name?** `type -P name` (a Bash-specific feature).
5. **In PowerShell, how do you view a command's type and source?** `Get-Command name` and its `CommandType`, `Source`, and `Definition` properties.
6. **Why can `type file.txt` in PowerShell read file contents?** Because `type` is commonly an alias for `Get-Content`.
7. **While in PowerShell on Windows, why use `where.exe` instead of `where`?** To invoke the Windows file-finder utility rather than the `Where-Object` alias.
8. **If a path exists in `PATH` yet the program fails to run, what should you check?** Permissions, dependencies, interpreter, parameters, and exit code; name lookup only verifies the resolution step.

**Core takeaway:** `command -v` answers **"Does Bash recognize this name?"**; `type` answers **"What command kind does Bash consider it, and what candidates exist?"**; `Get-Command` answers **"Which command objects does PowerShell see and of what type?"**. Combining them with checks on `PATH`, execution permissions, and exit codes helps you pick the right command, diagnose errors quickly, and build safe, testable Bash/PowerShell scripts.
