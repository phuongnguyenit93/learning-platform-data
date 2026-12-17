# User Home Directory and the Meaning of the Tilde Symbol

When working in the terminal, we often encounter paths like `~/Documents`, `~/.ssh`, or commands like `cd ~`. The tilde **`~`** in these examples usually relates to the **user's home directory**. However, `~` is not a path symbol that every program automatically understands: converting it into a real path is typically performed by the **shell or a path-handling component** according to specific rules.

This lesson belongs to the **Paths** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. Its goal is to master the home directory, identify paths on Linux/macOS/Windows, understand tilde expansion in Bash and differences from PowerShell and `cmd.exe`, and apply them properly when writing scripts, configuring environment variables, setting `PATH`, and running commands in CI, SSH, and containers.

## 1. What Is a Home Directory?

A **home directory** is the directory associated by the system or administrator with a user account to store personal data, settings, and many configuration files. Users typically have permission to create, read, and modify files in their own home, though exact permissions are governed by the operating system and security policies.

Common locations:

| Environment | Illustrative path | Notes |
| --- | --- | --- |
| Linux | `/home/linh` | Many Linux distributions use `/home/<username>` for regular users. |
| macOS | `/Users/linh` | Typically the location of an account's home directory. |
| Linux with admin account | `/root` | The `root` account's home usually differs from `/home/<username>`. |
| Windows | `C:\Users\Linh` | The *user profile* directory normally resides here. |
| Container/CI | e.g., `/root`, `/home/runner`, or a custom-configured path | Depends on the image, user, and how the task is launched. |

The paths in the table are **common patterns**, not mandatory rules. Home may reside on a different drive, a network path, under centralized management, or be placed elsewhere by an administrator. Therefore, in scripts, **obtain the home path from the environment or appropriate system mechanism** rather than manually concatenating `/home/` with a username.

### Distinguishing Home from Easily Confused Directories

| Concept | Meaning | Example |
| --- | --- | --- |
| **Home directory** | Personal location associated with the process's account. | `/home/linh`. |
| **Current working directory (CWD)** | Directory the process currently uses as the starting point to resolve relative paths. | `/home/linh/projects/api`. |
| **Filesystem root** | Root of the filesystem or root of a filesystem/provider. | `/` on Unix-like systems, `C:\` for drive C: on Windows. |
| **Project root** | Root directory defined by project convention, usually containing source code and project config. | `/home/linh/projects/api`. |
| **Script directory** | Directory containing the script file, which may differ from CWD and home. | `/opt/tools/scripts`. |

There is no rule that opening a terminal **always** puts you in home: terminals, IDEs, SSH, services, or CI may choose a different starting directory. Check CWD using `pwd` in Bash or `Get-Location` in PowerShell.

For example, suppose:

```text
/
└── home
    └── linh                 ← home
        ├── Documents
        ├── .ssh
        └── projects
            └── api          ← CWD if you have cd'd here
```

Here, `~` may point to `/home/linh`, whereas `.` points to `/home/linh/projects/api` and `..` points to `/home/linh/projects`. These three symbols are not synonymous.

## 2. What Does `~` Mean in Bash?

In Bash, **tilde expansion** is the step of expanding an **unquoted tilde prefix** at a valid position, typically at the beginning of a word in a command. The result can be the current user's home path, a specified account's home, or a special path corresponding to supported tilde syntax.

Example on Bash, Linux, or macOS:

```bash
printf 'Tilde: %s\n' ~
printf 'HOME : %s\n' "$HOME"
pwd
cd ~
pwd
```

In a typical Bash session, both `~` and `$HOME` usually produce the current home path; `cd ~` changes the working directory there. However, **`~` is syntax expanded by Bash**, while `HOME` is an **environment/shell variable**. They have different handling rules regarding quoting, variable assignment, and special configurations.

### Common Tilde Forms in Bash

| Syntax | Meaning in Bash | Example |
| --- | --- | --- |
| `~` | Current home via the shell's tilde expansion mechanism. | `printf '%s\n' ~` |
| `~/notes` | File/directory `notes` under home. | `cd ~/notes` |
| `~username` | Home of account named `username` if system lookup succeeds. | `printf '%s\n' ~root` |
| `~+` | Value of current working directory via `PWD`. | `printf '%s\n' ~+` |
| `~-` | Previous directory via `OLDPWD`, if set. | `printf '%s\n' ~-` |

The `~+` and `~-` forms are features of Bash and some other shells; do not assume they work in PowerShell or `cmd.exe`.

**Be careful with `~username`:** the `username` part is an actual account name (e.g., `root`), **not a shell variable**. Bash looks up the home directory via the system user database. If the name does not exist or cannot be resolved, the expression may not expand as expected; verify with a check command before changing directories. This also means `~alice` differs from `~/alice`: the first is user `alice`'s home, while the second is a directory named `alice` inside the current home.

### Tilde Does Not Expand Everywhere Automatically

In Bash, `~` is only expanded when it appears in an eligible position and is neither quoted nor escaped:

```bash
printf 'A: %s\n' ~
printf 'B: %s\n' '~/Documents'
printf 'C: %s\n' "~/Documents"
printf 'D: %s\n' "$HOME/Documents"
printf 'E: %s\n' ./~
```

Meaning of each line:

1. **A:** `~` stands alone, unquoted: Bash expands it to the home path.
2. **B:** `'~/Documents'` is in single quotes: prints **the string containing the literal tilde character**.
3. **C:** `"~/Documents"` has double quotes around `~`: also a literal tilde string.
4. **D:** `"$HOME/Documents"`: the `HOME` variable expands inside double quotes; a path with spaces stays **one argument**.
5. **E:** `./~`: the tilde is no longer a valid word-leading prefix, so it is usually a file/directory named `~` relative to the CWD.

**Key takeaway:** `cd "~/Documents"` usually fails unless there actually is a directory named `~` in the CWD. Use `cd ~/Documents` or **`cd "$HOME/Documents"`**.

If a directory name contains spaces, both of the following work in Bash when the path exists:

```bash
cd ~/"My Projects"
cd "$HOME/My Projects"
```

In the first approach, the `~` part remains unquoted and can be expanded by Bash; `"My Projects"` keeps the space within **the same argument**. In the second approach, double quotes protect the entire path after variable expansion. Only run these `cd` commands if the illustrative directory actually exists on your machine.

### Variable Assignment: `~` and `$HOME` Are Not the Same

Bash also supports tilde expansion in eligible positions within certain variable assignments:

```bash
data_dir=~/data
printf 'Unquoted assignment: %s\n' "$data_dir"

data_dir="~/data"
printf 'Quoted assignment: %s\n' "$data_dir"

data_dir="$HOME/data"
printf 'Using HOME: %s\n' "$data_dir"
```

With `data_dir=~/data`, Bash recognizes the tilde prefix in the assignment and expands it. With `data_dir="~/data"`, the tilde is quoted and usually remains the literal `~` character. Use `"$HOME/data"` for a path that needs to be stored in a clear, controllable variable.

Some assignment syntaxes have special tilde rules, including in `PATH`, but **you should not rely on Bash syntax inside configuration files read directly by other applications**.

## 3. `HOME`, `PWD`, and Current Location

In Bash:

- `HOME` usually contains the home path used by the shell and is passed to child programs if exported.
- `PWD` is the current working directory path recorded by Bash.
- `OLDPWD` is the previous working directory, updated when changing directories via standard mechanisms.
- `cd` with no arguments usually switches to the directory from `HOME`; `cd -` returns to the previous directory.

Safe check:

```bash
printf 'HOME   = %s\n' "$HOME"
printf 'PWD    = %s\n' "$PWD"
printf 'OLDPWD = %s\n' "$OLDPWD"
pwd
```

The value of `PWD` can contain a **logical** path passing through symbolic links, while the physical path may differ. In Bash, `pwd -P` requests the physical path; for instance, `/home/linh/current` might be a symlink to another directory.

Do not equate the home registered to an **operating system account** with the value of the `HOME` variable: a process's caller can override `HOME`. If the variable has been changed, `~` in Bash normally relies on `HOME`, whereas `~username` uses the looked-up account info. A script needing "the home the shell is using" and an admin tool needing "the account's registered home" may require two different lookup mechanisms.

## 4. How Bash Handles Tilde Combined with Other Paths

### Absolute and Relative Paths

Suppose home is `/home/linh` and CWD is `/home/linh/projects`:

| Expression in Bash | Expected result |
| --- | --- |
| `~` | `/home/linh` |
| `~/projects` | `/home/linh/projects` |
| `./notes.txt` | `/home/linh/projects/notes.txt` |
| `../notes.txt` | `/home/linh/notes.txt` |
| `/etc/hosts` | `/etc/hosts` (absolute path) |
| `~/../linh` | `/home/linh/../linh` before the system normalizes the path |

The `~` symbol determines the starting point as home, while `.`, `..`, and `/` decide subsequent steps. The shell does not necessarily normalize the entire path right at the tilde expansion step; following symlinks or normalizing can depend on the command.

### Quoting, Wildcards, and Hidden Files

```bash
printf 'Home = %s\n' ~
printf 'Quoted home = %s\n' "$HOME"
printf 'A config file: %s\n' "$HOME/.bashrc"
```

In Bash, `*` and `?` can trigger **pathname expansion** (*globbing*) in eligible positions. For example, `~/Documents/*.txt` is typically tilde-expanded by Bash first, then matched against files matching `*.txt`. If no files match, behavior depends on `nullglob`/`failglob` settings and the shell in use.

A leading dot in a filename, such as `.bashrc` or `.ssh`, usually hides that name from certain default listings on Unix-like systems. **A leading dot for hidden files and a tilde for home are two separate mechanisms**: `~/.ssh` is the `.ssh` directory inside home, not special security syntax.

When working with paths containing special characters or variable values, quote properly to avoid unwanted **word splitting** and globbing:

```bash
printf '%s\n' "$HOME/Documents"
test -d "$HOME/Documents" && printf 'Documents directory exists\n'
```

`test -d` only checks the directory; it does not create or modify data. In an unquoted `~/Documents`, the tilde expands to the path; if subsequent components are complex or contain spaces, `"$HOME/..."` is usually more readable and reliable.

## 5. PowerShell: `~`, `$HOME`, and User Profile

PowerShell also understands `~` when processing **home paths** in supported contexts. For example:

```powershell
Get-Location
Resolve-Path ~
Set-Location ~
Get-Location
```

`Resolve-Path ~` shows the home location that the PowerShell provider can resolve; `Set-Location ~` changes the working location to home. In normal environments, home corresponds to **`$HOME`**, the automatic variable holding the user's home path.

A difference from Bash is **not assuming PowerShell performs tilde expansion as a text expansion step for every argument**. The rules for resolving `~` belong to PowerShell's path and provider processing; native programs receiving string arguments may not understand that symbol on their own.

To construct a path in a PowerShell script, `$HOME` and `Join-Path` are usually preferred:

```powershell
$HOME
Join-Path -Path $HOME -ChildPath 'Documents'
Join-Path -Path $HOME -ChildPath '.config'
```

`Join-Path` joins path components appropriately for the provider, avoiding manual path string concatenation when writing cross-platform code. Note: the joined result **does not guarantee the directory already exists**.

### On Windows, `$HOME` and `$env:USERPROFILE`

In PowerShell on Windows:

```powershell
"HOME automatic variable: $HOME"
"USERPROFILE environment: $env:USERPROFILE"
[Environment]::GetFolderPath('UserProfile')
Get-Location
```

These values usually relate to the same user profile, but you should not assume they are always identical across all sessions, service environments, or account configurations. `$HOME` is PowerShell's automatic variable; `$env:USERPROFILE` is a Windows environment variable; `[Environment]::GetFolderPath('UserProfile')` queries the user profile location via the .NET/OS API.

In PowerShell running on Linux/macOS, `$HOME` is a Unix-like home path. `$env:USERPROFILE` is specific to Windows environments and is generally unsuitable for obtaining home on Unix-like systems.

### Quoting in PowerShell

```powershell
Write-Output '~'
Write-Output "~"
Write-Output "$HOME/Documents"
Join-Path $HOME 'My Projects'
```

The first two lines output **the literal tilde character string**; they do not ask PowerShell to navigate home or join paths. Line three interpolates `$HOME` inside a double-quoted string. Line four joins the path using a cmdlet.

Even when a cmdlet treats `~` as the home symbol, you should not write a string parameter like `"~/file.txt"` and assume every API or external program will convert it into the home path. When in doubt, resolve it to an explicit path before passing the argument:

```powershell
$configDir = Join-Path (Join-Path $HOME '.config') 'app'
$configPath = Join-Path $configDir 'settings.json'
Write-Output $configPath
```

This example only **prints the path**, without creating a file. Joining each component with `Join-Path` ensures the code follows the path rules of the running PowerShell environment.

## 6. Windows Command Prompt: `~` Is Not Home

In **`cmd.exe`**, typing `~` does not generally mean the home directory as in Bash. To reference the user profile, the Windows environment typically provides `%USERPROFILE%`:

```bat
echo %USERPROFILE%
cd /d "%USERPROFILE%"
cd
echo ~
```

The `cd /d` command can switch both the **drive** and directory, which is useful when home is on a different drive from the current one. `echo ~` prints the `~` character, not the home directory.

In batch files, tilde syntax like `%~dp0` has a **completely different role**:

```bat
@echo off
echo Script directory: %~dp0
echo User profile: %USERPROFILE%
```

In a batch file, `%~dp0` uses batch parameter modifiers to get the **drive and path of parameter `%0`**, which is usually the path of the running batch file. It is **not** the "home directory". The result can differ from CWD because the script may be invoked from another directory.

Similarly, `for` loops in `cmd.exe` have modifiers like `%%~fI` to get the full path of a batch loop variable. Do not apply the "tilde = home" interpretation to these syntaxes.

## 7. Quick Comparison: Bash, PowerShell, and `cmd.exe`

| Need | Bash | PowerShell | `cmd.exe` |
| --- | --- | --- | --- |
| Reference home | `printf '%s\n' ~` or `printf '%s\n' "$HOME"` | `$HOME` or `Resolve-Path ~` | `echo %USERPROFILE%` |
| Change to home | `cd` or `cd ~` | `Set-Location ~` | `cd /d "%USERPROFILE%"` |
| Build path in home | `"$HOME/Documents"` | `Join-Path $HOME 'Documents'` | `"%USERPROFILE%\Documents"` |
| Another user's home | `~username` when resolvable | Do not assume Bash's `~username` rule | No `~username` rule |
| Quote `~` | `"~"` and `'~'` prevent tilde expansion | Strings with `~` do not auto-expand to home in every context | `~` is just an ordinary character |
| Current working directory | `pwd`, `$PWD` | `Get-Location` | `cd` |
| Script directory | Must be derived from how script was called, not `$PWD` | Can use `$PSScriptRoot` in script files | `%~dp0` in batch files |

**Do not copy path expressions verbatim from one shell to another.** Although all shells have a concept of home, their environment variable syntax, quoting, and path expansion rules differ.

## 8. When `~` Is Not Expanded: Scripts, Configs, and External Apps

A common mistake is writing:

```text
~/data
```

into a JSON, YAML, `.env` configuration file, or program argument, and assuming all software will understand it as the home path.

**Tilde expansion is not a rule of the filesystem or of JSON/YAML.** If an application supports `~`, that is a specific feature of the application or path-handling library it uses. Otherwise, the program may treat `~` as a literal character in the path name.

Example with Bash:

```bash
printf '%s\n' ~/data
printf '%s\n' "~/data"
printf '%s\n' "$HOME/data"
```

The first line expands tilde before running `printf`. The second passes the literal string `~/data`. The third passes the path after expanding `$HOME`. With the same visible text in documentation, the actual result depends on **which component performs the parsing**.

### Why Can a Tilde in a Config File Cause Errors?

Suppose a program reads a file containing `storage_path: "~/cache"`. Because a YAML parser does not inherently know what "the runner's home" is, the program must **actively** perform tilde expansion. If it does not, it may try to access a directory named `~` relative to the working directory.

When designing applications or automation, you should:

1. Check the documentation of **the program receiving the path** to see if it supports tilde or environment variables.
2. Determine home using the appropriate mechanism in your language/shell.
3. Build the actual path before passing it to the program if that tool does not support tilde.
4. Inspect the final path with a read-only command before performing write or delete operations.

### Tilde with `sudo`, SSH, and Other Shells

In Bash, the unquoted part in `sudo program ~/file` has usually already been expanded by **the caller's Bash** before `sudo` runs the program. Therefore `~/file` here usually still refers to a file in **the caller's home**, even if the program runs with another user's privileges.

If a new shell is launched under a different account, a `~` expression processed **inside that shell** may point to a different home. The value of `HOME`, how `sudo` configures the environment, and the executing account all affect the result. Do not infer the target of `~` solely from the privileges the program has.

Over SSH, distinguish whether a command is processed on the **local** machine or the **remote** machine. Proper quoting determines which shell sees `~` and expands it; file-transfer tools such as SCP/SFTP also have their own path rules depending on version and mode. When accuracy matters, verify the path directly on the target machine rather than assuming every component handles `~` identically.

## 9. Home in CI, Containers, WSL, and System Services

The home directory is a **per-user and per-process-environment** attribute. It can differ dramatically between a personal terminal and an automation system.

| Context | What can happen | How to verify |
| --- | --- | --- |
| User terminal | Shell uses `HOME` of the logged-in user. | Bash: `printf '%s\n' "$HOME"`. |
| Service running under dedicated account | Service account home may differ from personal home; may have special config. | Check running user, environment variables, and path permissions. |
| Container | User may be `root` or another UID; `HOME` may be set by image/entrypoint. | Check `id`, `printf '%s\n' "$HOME"`, and working directory. |
| CI runner | Home usually belongs to runner account; each job or executor may pick a different place. | Print non-sensitive home and CWD info in the job. |
| WSL | `~` in WSL Bash is normally **Linux home**, not `C:\Users\...`. | Compare `echo "$HOME"` in WSL and `$HOME` in Windows PowerShell. |
| PowerShell on Linux | `$HOME` holds the Unix-like path of the account running PowerShell. | `$HOME` and `Get-Location`. |

In WSL, Windows drives may be mounted under paths like `/mnt/c` in common setups. Do not assume Windows and Linux paths are the same string: separators, filesystems, permissions, and valid characters can differ.

If CI reports "file not found in `~/cache`" while the script works on your personal machine, check **who is expanding the tilde**, **which account is running**, and **what the actual home is in the runner**. Similarly, a setting like `PATH=~/bin:...` in one shell might not be expanded when that string is read directly by another configuration system.

## 10. Safety When Using Home in Scripts

Home often contains personal data and configuration. Paths like `~/.ssh` can hold sensitive keys or config; `~/.config` can hold application tokens. Knowing their location does not mean you should list or log all their contents.

When a script performs risky operations on paths in home, perform these checks:

- **Do not assume the home variable is always valid:** in misconfigured environments, `HOME` may be empty or point to a non-existent location.
- **Quote paths containing variables:** use `"$HOME/subdir"` in Bash and appropriate path-joining syntax in PowerShell.
- **Do not trust that a `~` string has been expanded:** only shells or libraries with explicit support process it.
- **Never run data deletion without verifying the path:** inspect and print the target path safely before performing irreversible operations.
- **Do not add home or arbitrarily writable directories to `PATH` carelessly:** an identically named executable could be picked up unexpectedly.

Example **read-only** home check in Bash:

```bash
if [ -z "$HOME" ] || [ ! -d "$HOME" ]; then
  printf 'HOME is invalid or directory does not exist\n' >&2
else
  printf 'Active HOME: %s\n' "$HOME"
fi
```

In PowerShell:

```powershell
if ([string]::IsNullOrWhiteSpace($HOME) -or
    -not (Test-Path -LiteralPath $HOME -PathType Container)) {
    Write-Error 'Could not determine a valid home directory.'
} else {
    "Active HOME: $HOME"
}
```

These examples only inspect state; they do not create, modify, or delete user data.

## 11. Verification Exercises

### Exercise 1 — Identifying `~` and `$HOME` in Bash

Run each command in Bash:

```bash
printf 'A=[%s]\n' ~
printf 'B=[%s]\n' "$HOME"
printf 'C=[%s]\n' "~/Documents"
printf 'D=[%s]\n' "$HOME/Documents"
printf 'E=[%s]\n' ./~
```

Answer: Which lines contain an actual absolute path? Which lines preserve the `~` character? Why does quoting in C differ from quoting in D? If home contains spaces, which line is safe to use as a path argument?

### Exercise 2 — Comparing Home, CWD, and Previous Directory

In Bash, run:

```bash
printf 'HOME=%s\n' "$HOME"
printf 'PWD=%s\n' "$PWD"
printf 'OLDPWD=%s\n' "$OLDPWD"
printf 'Current tilde: %s\n' ~
printf 'Tilde plus: %s\n' ~+
```

If `OLDPWD` has a value, try `printf '%s\n' ~-`. Compare when you are in home vs. when you are in a project directory. Explain why `~` and `~+` can differ.

### Exercise 3 — Comparing Shells on Windows

In **PowerShell**:

```powershell
"HOME = $HOME"
"USERPROFILE = $env:USERPROFILE"
"PWD = $(Get-Location)"
Resolve-Path ~
Join-Path $HOME 'Documents'
```

In **Command Prompt**:

```bat
echo USERPROFILE=%USERPROFILE%
echo Current directory=%CD%
echo Tilde=~
```

Compare: which shell understands `~` as the home symbol in path contexts? Which shell just prints the tilde? Why can `HOME` and CWD differ?

### Exercise 4 — Handling a Configuration Scenario

A colleague passes the path `"~/reports/output.csv"` to an application reading a JSON config. The application reports file not found, even though in a Bash terminal `ls ~/reports/output.csv` accesses it. Determine:

1. Which component performs tilde expansion in the Bash command?
2. Why might the string in JSON not be expanded?
3. How do you determine the correct absolute path for the account running the application?
4. If the application runs in CI/container, which additional variables and user details must you check?

**Expected outcome:** you can determine the actual home, distinguish `~` from `HOME`/`$HOME`/`%USERPROFILE%`, know when quoting prevents tilde expansion in Bash, and avoid confusing Bash syntax with PowerShell or `cmd.exe`. When writing scripts, always verify **who processes the path, which account the process runs under, and where the final path points** before operating on data.
