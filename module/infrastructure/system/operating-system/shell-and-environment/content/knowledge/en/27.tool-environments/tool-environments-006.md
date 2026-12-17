# Temporary, User, and Configuration Directories

## 1. The Problem: Program Runs, Yet Cannot Find Configuration

A CLI tool works in a personal terminal, yet in CI or under a service account it reports `configuration not found`, `permission denied`, or writes files into an unexpected directory. Operators often try editing `PATH` or changing into the project directory; however, the real cause may be that the program is using a different **configuration directory**, **home directory**, **temporary directory**, or **cache directory** than the developer's interactive session.

For example, the three paths below serve distinct roles:

```text
/tmp/app-AB12CD/report.tmp           # Intermediate output, safe to delete when done
/home/mai/.config/myapp/config.toml  # Per-user configuration
/home/mai/.local/share/myapp/db      # Persistent application data to retain
```

These paths illustrate Unix layout only, not mandatory rules for every OS. On Windows, typical locations involve `%TEMP%`, `%APPDATA%`, and `%LOCALAPPDATA%`; PowerShell and .NET provide corresponding APIs to query those paths.

The lesson **"Temporary, User, and Configuration Directories,"** in the **Tool Environments** chapter of module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, helps you understand shells, paths, quoting, environment, I/O streams, pipelines, and exit codes when automating with Bash, CMD, and PowerShell.

**Learning objectives:**

1. Properly classify temporary files, caches, configuration, persistent data, and runtime state.
2. Query `HOME`, `TMPDIR`, and XDG directories on Unix; `TEMP`, `APPDATA`, `LOCALAPPDATA`, and Known Folders on Windows.
3. Understand that **environment variables do not guarantee directory existence or permissions**, and home is not always the working directory.
4. Create temporary files/directories **safely against name collisions, symlinks, and data leaks**.
5. Choose suitable locations for configs, logs, caches, tokens, and intermediate outputs of scripts and development tools.
6. Verify the actual environment across different shells, child processes, `sudo`, services, containers, SSH, or CI.
7. Build scripts with explicit cleanup, path handling, and recovery plans.

## 2. A Program Needs Multiple Directory Types, Not Just One "App Folder"

| Type | Key characteristic | Example data |
|---|---|---|
| **Temporary** | Needed only during processing; can be purged | Intermediate files, incomplete downloads |
| **Cache** | Regenerable from trusted sources; deletable at a performance cost | Package caches, HTTP responses, compile caches |
| **Configuration** | Behavioral settings chosen by users or admins | `config.toml`, JSON settings, CLI preferences |
| **Persistent data** | Content that must survive after the app exits | Personal databases, history, app documents |
| **State** | Operational state to keep across runs, though not user config | Command history, persistent session metadata |
| **Runtime** | Sockets, locks, PIDs, session-scoped metadata | Unix sockets, runtime PID files |
| **User directory** | Account-owned data/profile region | `HOME`, user profile, Documents |
| **Working directory** | Where the process operates and resolves relative paths | Currently open source directory |

**Do not put everything in one place.** For instance, authentication tokens do not belong in an arbitrary cache; an important database must not be treated as temporary; active lock files generally should not sit inside a cloud-synced folder by default.

## 3. Storage Location Decision Diagram

```mermaid
flowchart TD
    A["Need to write a file"] --> B{"Must it survive after process exit?"}
    B -->|"No"| C["Temporary or runtime directory"]
    B -->|"Yes"| D{"Can it be regenerated if lost?"}
    D -->|"Yes"| E["Cache directory"]
    D -->|"No"| F{"Is it user-managed configuration?"}
    F -->|"Yes"| G["Config directory"]
    F -->|"No"| H{"Operational state or persistent data?"}
    H -->|"State"| I["State directory"]
    H -->|"Data"| J["Persistent data directory"]
    C --> K["Verify owner, permissions, lifecycle, cleanup"]
    E --> K
    G --> K
    I --> K
    J --> K
```

This diagram is a placement model, not a substitute for platform documentation. OSes, runtimes, and applications may define different paths; organizations may require storing data on managed volumes instead of user home directories.

## 4. Environment Variables Are Inputs, Not Filesystem Guarantees

`HOME=/home/mai`, `TMPDIR=/tmp`, or `APPDATA=C:\Users\Mai\AppData\Roaming` are **string values** an application can consult. They do not automatically prove that:

- The directory actually exists.
- The process has search/read/write permissions.
- The path is not a symbolic link or reparse point pointing elsewhere.
- The filesystem has sufficient free space, inodes, or quota.
- The path's lifecycle suits the intended data.
- The variable was set by a trusted source rather than an uncontrolled user or launcher.

Pointing a variable at another folder **does not migrate old files**, fix permissions, or change process identity.

## 5. Differences Among Home, Working Directory, and Script Location

In Bash:

```bash
printf 'HOME env: <%s>\n' "${HOME-}"
printf 'PWD shell: <%s>\n' "${PWD-}"
pwd -P
```

`HOME` is typically the user's home directory, whereas `pwd -P` outputs the physical path of the working directory where supported. A script invoked from a project directory can still have a different home. The script file itself may reside in a third directory.

When you need resources **adjacent to the script**, do not infer them from `HOME` or `PWD`. In Bash, resolving the script path also depends on symlinks, sourcing, and launchers; establish an explicit deployment convention rather than guessing `../config`.

In PowerShell, `Get-Location` (current PowerShell provider location) and `$PSScriptRoot` (directory of the executing script, when available) are likewise distinct from `$HOME`.

## 6. Unix: `/tmp`, `/var/tmp`, and Temporary Storage Are Not Identical

On many Unix/Linux systems:

| Location | Typical meaning | What to verify |
|---|---|---|
| `/tmp` | Temporary files, may be purged by the system | Retention policy, sticky bit permissions, container mounts |
| `/var/tmp` | Temporary files potentially retained longer across reboots depending on OS | Not infinite persistent storage |
| `/run` | System-level runtime state per distro policy | Typically cleared on reboot |
| `/run/user/UID` | Per-user session runtime directory on supporting systems | Owner/mode/lifetime; do not fabricate blindly |
| `$HOME/tmp` | User-chosen directory | Does not automatically carry temporary lifecycle or quotas |
| Container writable layer | Storage that can disappear when the container is replaced | Unsuitable for critical data without mounted volumes |

**Do not hard-code `/tmp` across all OSes.** Cleanup policy is a deployment property. In containers, serverless functions, or CI runners, temporary storage also has job-specific quotas and lifecycles.

## 7. `TMPDIR` on Unix: Selecting Where Temporary Files Are Created

In many Unix/POSIX-like programs, `TMPDIR` indicates the preferred directory for temporary files. Example:

```bash
printf 'TMPDIR=<%s>\n' "${TMPDIR-}"
printf 'Fallback candidate: <%s>\n' "${TMPDIR:-/tmp}"
```

When empty or unset, some tools default to `/tmp`, while others use a compile-time or runtime default path. **There is no guarantee every executable or language honors `TMPDIR` identically.**

`mktemp` and application libraries have their own rules for templates, fallbacks, and permissions; verify your target implementation. For scripts using `TMPDIR`, verify the value is an appropriate directory before creating files.

## 8. Why Is a Fixed Temp Filename Like `/tmp/output.txt` Dangerous?

Bad pattern:

```bash
# Do not run this when /tmp may be shared:
# echo data > /tmp/output.txt
```

A fixed name may already exist and belong to someone else, or be a symbolic link to an unintended file. Two parallel jobs can also overwrite each other's data.

This class of flaw is commonly called **TOCTOU** (*time-of-check to time-of-use*): checking that a file does not exist and creating it later leaves a window where another process can intervene.

**Solution:** use an **atomic, collision-free** API to create temporary files or directories with appropriate permissions; never construct names from PID + timestamp and assume safety.

## 9. `mktemp` Creates Temporary Files or Directories with Unpredictable Names

On many Unix systems, `mktemp` creates a unique file from a template:

```bash
# Do not run directly here; example to place in a script with proper cleanup:
# tmp_file="$(mktemp)" || exit 1
# printf '%s\n' "temporary data" > "$tmp_file"
# rm -- "$tmp_file"
```

When multiple intermediate files are needed, it is usually cleaner to create **a private directory** via `mktemp -d` and work inside it. Templates and flags differ across GNU/BSD/macOS; for portable scripts, consult the target OS manual.

`mktemp` prevents creation races; however, file contents, parent directory permissions, quotas, cleanup, and passing paths to other processes still require careful control.

## 10. Bash Example: Working Inside a Private Temp Directory and Cleaning Up Safely

A Bash example for systems providing `mktemp`, `rmdir`, and `rm`. It **avoids `rm -rf`**, deleting only the file created by the script inside its private directory:

```bash
#!/usr/bin/env bash

(
  set -e
  umask 077

  base_dir="${TMPDIR:-/tmp}"
  [ -d "$base_dir" ] || { printf 'TMPDIR does not exist\n' >&2; exit 1; }

  scratch="$(mktemp -d "$base_dir/lesson.XXXXXXXX")" || exit 1
  cleanup() {
    rm -f -- "$scratch/result.txt"
    rmdir -- "$scratch"
  }
  trap cleanup EXIT

  printf 'done\n' > "$scratch/result.txt"
  cat -- "$scratch/result.txt"
)
```

Key details:

- `umask 077` inside the subshell restricts permissions on newly created files under standard behavior.
- `mktemp -d` avoids fixed directory names.
- `scratch` is the path returned by the tool; quote it on every reference.
- Cleanup removes **only the exact file and directory** created, rather than scanning/deleting inside `TMPDIR`.
- If another program created extra files inside that directory, `rmdir` refuses to delete it—safer than blind recursive deletion.

In real applications, also handle cleanup failures and artifact-retention policies when jobs fail. For data that must never be lost, **do not store the sole copy in temporary space**.

## 11. `trap` Cleanup Covers Only Catchable Exit Paths

Bash `trap cleanup EXIT` typically runs when a subshell/script exits normally or via handled error paths, yet **is not guaranteed** to run after `SIGKILL`, power loss, or a kernel crash.

Therefore, systems need an **orphaned temp cleanup policy**, rather than relying solely on traps. Conversely, automated cleanup policies must check age and file ownership so they do not delete resources actively used by running processes.

Do not assume `trap` makes file writes transactional. When durability is required, write to a temporary file on the same filesystem and perform proper validation, atomic rename, and flushing per the application's durability contract.

## 12. Temporary Directory Permissions and the Sticky Bit

Many Unix systems configure shared temp directories like `/tmp` with the sticky bit, shown as `t` in the mode. The sticky bit restricts users from deleting or renaming other users' files in that shared directory according to OS rules.

```bash
# Read-only metadata inspection; makes no system changes:
ls -ld /tmp
```

However, the **sticky bit does not replace file-level permissions**. Sensitive content still requires tight file modes, proper ownership, and safe atomic creation APIs. `umask`, default ACLs, filesystem policies, and file-creation modes all play a role.

Never propose changing `chmod` or the sticky bit on `/tmp` on a real machine just to complete a lab exercise.

## 13. Temporary Files Can Hold Secrets or Personal Data

Intermediate outputs may contain access tokens, API responses, private keys, SQL exports, or customer data. Such files require:

- A directory owned by a trusted account.
- Restricted permissions, avoiding casual logging of sensitive paths.
- Proper cleanup and an approved retention policy.
- Never copying from temp into broadly readable cache/backup directories.
- Never using a shared temp directory controlled by another user to store sensitive data.

Normal file deletion **is not guaranteed secure erasure on every SSD, snapshot, or backup**. When confidentiality requirements dictate, use encrypted storage, strict access controls, and formal data-destruction policies.

## 14. How Does Cache Differ from Temporary Storage?

Caches typically persist **across multiple runs** to improve performance and can be regenerated from an authoritative source. Temporary files live only for a single operation and are usually cleaned up right away.

Examples:

- npm/pip package download cache: holds re-downloadable archives.
- Build cache: speeds up compilation; may require toolchain-aware invalidation.
- HTTP cache: stores responses under HTTP cache policy.
- Temporary unzip directory: holds extracted files only for a single invocation.

A cache can still hold sensitive data even though it is "deletable"; thus **cache does not mean public data**. Clearing a cache requires checking tools and permissions, and avoiding wiping a shared cache actively used by another process.

## 15. XDG Base Directory: Separating Config, Data, Cache, State, and Runtime

On Linux/Unix applications supporting the XDG Base Directory Specification, directories follow these conventions:

| Variable | Purpose | Common default if unset |
|---|---|---|
| `XDG_CONFIG_HOME` | Per-user configuration | `$HOME/.config` |
| `XDG_DATA_HOME` | Per-user application data | `$HOME/.local/share` |
| `XDG_CACHE_HOME` | Per-user cache | `$HOME/.cache` |
| `XDG_STATE_HOME` | Per-user state | `$HOME/.local/state` |
| `XDG_RUNTIME_DIR` | Per-user/session runtime state | **No generic fallback into home** |
| `XDG_CONFIG_DIRS` | System-wide shared config | Typically `/etc/xdg` |
| `XDG_DATA_DIRS` | Shared data directories | Per system configuration/spec |

This is a **convention for XDG-compliant applications**, not the OS automatically relocating files. An application may still read `~/.toolrc`, project-local config, or a flag-specified path.

Per the XDG spec, paths in these directory variables must be **absolute paths**; compliant applications must ignore invalid relative values. Do not assume `XDG_CONFIG_HOME=./config` is universally accepted.

## 16. `XDG_CONFIG_HOME` for Per-User Configuration

An XDG-aware application may use:

```text
$XDG_CONFIG_HOME/example-cli/settings.toml
$HOME/.config/example-cli/settings.toml   # when XDG_CONFIG_HOME is unset
```

Config files are typically managed by the user or admin and hold settings like endpoints, UI preferences, project names, and logging modes. **Do not assume** they hold secrets; if secrets are stored, apply strict permissions, encryption/secret managers, and dedicated policies.

Config files should not be purged like caches. Even if an app can regenerate defaults, user-edited settings may represent irreplaceable work.

## 17. `XDG_DATA_HOME` for Data That Must Be Preserved

```text
$HOME/.local/share/example-cli/history.db
$HOME/.local/share/example-cli/templates/
```

Data may include small databases, collections, or user-authored templates. However, **a directory named "data" does not create backups automatically**. Establish backup, restore, sync, and quota controls matching data criticality.

Server/daemon processes may need managed storage such as `/var/lib` or dedicated volumes; do not force a service to use a personal user's home directory solely to satisfy XDG.

## 18. `XDG_STATE_HOME` for State Persisting Across Runs

State differs from config in that it is usually **not directly edited by users to change behavior**:

```text
$HOME/.local/state/example-cli/session-state.json
$HOME/.local/state/example-cli/command-history
```

Some tools store logs in the state directory, while others use the system journal or dedicated paths. Never assume all logs live under `~/.local/state`.

State persists across restarts and may need locking or atomic updates; do not pick `XDG_RUNTIME_DIR` if state must survive reboots.

## 19. `XDG_CACHE_HOME` and Regenerability

```bash
printf 'XDG_CACHE_HOME=<%s>\n' "${XDG_CACHE_HOME-}"
printf 'Candidate default=<%s>\n' "${XDG_CACHE_HOME:-$HOME/.cache}"
```

`Candidate default` merely illustrates the convention: an app might not support XDG or may have custom overrides. If the variable is set to a relative path, spec-compliant apps ignore it rather than resolving it from the working directory.

When hitting a corrupted cache error, locate the exact **tool-specific cache directory**, check permissions and active processes, and use the tool's supported clear/repair command. **Do not reflexively delete all of `$HOME/.cache`.**

## 20. `XDG_RUNTIME_DIR` Differs from `TMPDIR`

Under the specification, the runtime directory has security and lifecycle properties tied to the user session:

- Absolute path owned by that exact user, typically mode `0700`.
- Lifecycle bound to the user/session manager, not intended for persistent data.
- Suitable for Unix-domain sockets, certain locks, or runtime metadata.
- Not guaranteed to exist in every CI, headless, or container session.

Setting `XDG_RUNTIME_DIR=/tmp` or constructing `/tmp/$USER` **does not fully satisfy** the ownership, mode, and lifecycle guarantees of that directory. Never fabricate fake user/DBus sessions just to work around an application error.

Nor is `TMPDIR` guaranteed to be mode `0700`; if you need a private workspace inside shared temp space, create a private directory with atomic OS primitives.

## 21. `XDG_CONFIG_DIRS` and `XDG_DATA_DIRS` Are Path Lists

On Unix, these variables are typically colon-separated (`:`) absolute paths searched by applications for shared config/data:

```bash
printf 'XDG_CONFIG_DIRS=<%s>\n' "${XDG_CONFIG_DIRS-}"
printf 'XDG_DATA_DIRS=<%s>\n' "${XDG_DATA_DIRS-}"
```

Do not conflate them with Windows `PATH` (typically `;`-separated), or assume every app merges directories in the same precedence order. **How an application resolves collisions and overrides is part of its own contract.**

## 22. Documents and Downloads Follow a Different Convention

Some Linux desktops manage user-facing folders (Desktop, Downloads, Documents) via **xdg-user-dirs**, separate from `XDG_CONFIG_HOME`/`XDG_DATA_HOME`:

```bash
# Reference only if the utility is installed:
# xdg-user-dir DOCUMENTS
# xdg-user-dir DOWNLOAD
```

Folder names may be localized, relocated by the user, or completely absent on servers. **Never hard-code `$HOME/Documents`** for application state or caches, and never use Downloads as a machine-wide temp area.

## 23. `~` and `HOME` Have Different Semantics

In Bash, tilde expansion occurs via shell syntax in eligible positions:

```bash
printf 'Tilde expansion: %s\n' ~
printf 'HOME variable: %s\n' "$HOME"
printf 'Quoted tilde literal: %s\n' "~"
```

Unquoted `~` expands to home, while `"~"` remains literal text. If a user supplies the string `~/report.txt` and you store it in a variable, Bash does not run a second round of tilde expansion when passing that variable to a command.

**Never use `eval` to force tilde expansion** on paths from untrusted input; design explicit path rules or use a validated user-home API.

## 24. Ownership and Permissions of Config/Data Directories

A common failure: a user's config file was accidentally created by `root`, preventing the regular user process from updating it.

```bash
# Read-only metadata check if directories exist:
ls -ld "$HOME" "$HOME/.config" 2>/dev/null || :
```

Never fix this by running `chmod -R 777` or `chown -R` across the entire home directory. Home may contain mounts, tokens, or files intentionally owned by another identity.

System-level config should be managed by admins; user config/cache should belong to the intended user. **Grant write access only to components that genuinely need it**, never to all users.

## 25. Project-Local Config Can Override Home Config

Some CLIs search for files inside the project directory:

```text
workspace/
  .toolrc
  example.config.json
  .config/example-tool.toml
```

Filenames and precedence differ widely across npm, Python tools, Git, editors, and build/test tools. A command run in a CI workspace can pick up different settings even when `HOME` is unchanged.

Check the **working directory**, tool-supported config/verbose flags, and which file was actually read. Never assume a `.config` folder inside a project is XDG user config; `.config` inside a project can still be project-scoped.

## 26. Config Precedence Is Each Tool's Contract

A common model, **not a system-wide law**:

```mermaid
flowchart TD
    A["Explicit CLI flag"] --> R["Selected config value"]
    B["Tool-specific environment"] --> R
    C["Project-local config"] --> R
    D["User config directory"] --> R
    E["System config and defaults"] --> R
```

Not every tool uses this order or merges fields identically. Some keys are locked by system policy; some config files support includes/imports; a flag might point to **a different config file** rather than overriding individual keys.

Look for introspection commands such as `config list` or `--show-config` **when supported by that version**, and record the tool version in reports. Never assume every program supports `--config`.

## 27. Config Files and Secrets Require Separate Management

Config files generally hold non-sensitive settings, yet sometimes contain URLs with tokens, passwords, or credential references. **A directory starting with a dot is not a security boundary.**

Design guidance:

- Store endpoints, project IDs, and options in config; fetch secrets from an approved secret manager or keyring.
- If a secret must sit on disk, restrict owner, ACLs/mode, backups, and rotation.
- Never commit config containing secrets to Git.
- Never print full environment/config into CI logs.
- Never symlink config to an uncontrolled sensitive file.
- When switching users/services, check which account can actually read the config.

Never copy a developer's personal config into a service account's home directory just to make a tool run if that file contains personal tokens.

## 28. Tool Caches, Package Caches, and Compiler Caches

Different tools use their own cache paths:

- Python package tooling: download/distribution caches vary by `pip` install and version; some versions provide a cache-dir query command.
- Node/npm: cache paths are often overridden via dedicated config/environment, not solely `XDG_CACHE_HOME`.
- Rust/Cargo: `CARGO_HOME` handles registry caches and tool config, distinct from project `target` build output.
- Go: `GOCACHE` and `GOMODCACHE` serve distinct purposes; defaults depend on OS and `go env`.
- Build systems: tool caches, workspace outputs, shared caches, and remote caches are separate tiers.

**Do not memorize one path and assume it fits every version.** Use the tool's official query command when available, then inspect directory ownership, disk quotas, and policy. A cache directory belongs to **one tool**, not necessarily the XDG spec.

## 29. Build Output Is Neither Cache Nor Temporary

`dist/`, `build/`, or `target/` may hold **project artifacts**, while downloaded dependencies/caches may live in home. Cleanup scripts must distinguish:

| File category | When is deletion intentional? | Notes |
|---|---|---|
| Temporary intermediate | When the invocation finishes | Holds no unique data |
| Rebuildable cache | Per cache eviction policy | Expensive to regenerate |
| Build output | After artifacts are verified/published or on clean rebuild | May hold un-uploaded outputs |
| User config | Only when config change/removal is requested | May hold user effort |
| Persistent app data | Per backup/migration/retention policy | Accidental deletion loses data |
| Runtime socket/lock | When owner process and lifecycle are known | Never delete another process's socket |

Running a tool's `clean` command differs from deleting any folder named `cache`. In shared workspaces, knowing exact ownership and scope is even more critical.

## 30. Home Is Not Always Present or Writable

On servers, CI, or containers:

- A process may run with a numeric UID that has no passwd entry.
- `HOME` may be unset or point to `/root` even for a non-root process.
- Home may be mounted read-only.
- Disk quota may be exhausted or home may sit on a network filesystem.
- User-specific session services may not exist.

Consequence: a tool may fail to write cache/config even though every executable is on `PATH`. **Never solve this by running everything as root**; provision appropriate storage locations and permissions for the actual runtime identity.

## 31. Windows: `%TEMP%` and `%TMP%`

On Windows, environment variables commonly hold user/process temporary paths:

```cmd
echo TEMP=%TEMP%
echo TMP=%TMP%
```

These two values **are not required to match**, and launchers or user policies can set them differently. Applications may use Windows APIs or .NET APIs to pick a temp directory rather than reading `%TEMP%` directly.

**Never assume `C:\Windows\Temp` or `C:\Users\Name\AppData\Local\Temp` is universal.** Service accounts, CI runners, system processes, and Windows versions may use different directories.

Do not alter User/Machine `TEMP` just to make one script run; configure process-specific temp if the tool supports it, and check ownership, ACLs, and free space on the destination path.

## 32. Windows: `%USERPROFILE%` Is the Profile Path from Environment

```cmd
echo USERPROFILE=%USERPROFILE%
echo HOMEDRIVE=%HOMEDRIVE%
echo HOMEPATH=%HOMEPATH%
echo USERNAME=%USERNAME%
```

`USERPROFILE` typically points to the user profile folder, yet **does not prove the process runs under that account's security token**. Services can have distinct environments and profile-loading rules.

Nor is `%HOMEDRIVE%%HOMEPATH%` guaranteed to match `%USERPROFILE%` in every configuration, particularly with network profiles or legacy policies. When a known folder is needed, use OS APIs rather than concatenating account names.

## 33. Windows: `%APPDATA%` and `%LOCALAPPDATA%`

Two common Windows directories:

| Variable | Common purpose | Point to remember |
|---|---|---|
| `APPDATA` | Roaming profile application data | Not guaranteed to roam/sync in every environment |
| `LOCALAPPDATA` | Local per-profile/per-machine application data | Where many apps place caches and local data |
| `USERPROFILE` | Profile root directory | Not the private config folder for all apps |
| `TEMP`/`TMP` | Temporary directory | Subject to cleanup; never store unique data here |
| `PROGRAMDATA` | Machine-wide shared application data | Needs appropriate ACLs and installer/service policy |

Directory names like `Roaming` and `Local` are important conventions yet **do not override application decisions**: some apps put user config in Local, some in Roaming, some in the Registry, and some follow custom policies.

## 34. `ProgramData` Is Not a Single User's Profile

On Windows, `%PROGRAMDATA%` is typically a machine-wide shared location for application data/config. However:

- Application subdirectories still need proper ownership and ACLs.
- Standard users do not have write access to every app directory under ProgramData by default.
- Never store personal secrets in a shared location without access controls.
- Changing machine-wide data can affect every account using the application.

An installer or service creates proper app-specific directories and ACLs; ordinary user scripts should not overwrite system locations to "fix config errors."

## 35. Windows Known Folders Are More Reliable Than Hard-Coding `C:\Users\...`

Windows provides Known Folders APIs for Documents, Roaming AppData, Local AppData, and Profile. In .NET/PowerShell, `Environment.GetFolderPath` exposes several of these:

```powershell
[Environment]::GetFolderPath('UserProfile')
[Environment]::GetFolderPath('ApplicationData')
[Environment]::GetFolderPath('LocalApplicationData')
[Environment]::GetFolderPath('MyDocuments')
```

These commands are **read-only**. In some headless environments, paths may be empty, redirected, or lack permissions; never skip validating the returned path.

Saving files into Documents should be an intentional choice: user-facing documents differ from hidden application caches and configs.

## 36. PowerShell: `$HOME`, `$env:USERPROFILE`, and `Get-Location`

In PowerShell on Windows:

```powershell
Write-Output "PowerShell HOME: $HOME"
Write-Output "Env USERPROFILE: $env:USERPROFILE"
Write-Output "Current location: $(Get-Location)"
```

`$HOME` is a PowerShell **automatic variable** for user home per host/OS; `$env:USERPROFILE` is a Windows environment variable. They are related yet **not interchangeable APIs across all runtimes**.

In PowerShell on Linux/macOS, `$HOME` reflects Unix home while `$env:USERPROFILE` may not exist. In cross-platform code, choose the API matching your semantics instead of forcing Windows path strings everywhere.

## 37. PowerShell and `$PSScriptRoot`: Script Directory Is Not CWD

When a PowerShell script is executed from another directory:

```powershell
# Inside a .ps1 file, $PSScriptRoot is the directory containing the script itself.
Write-Output "Script directory: $PSScriptRoot"
Write-Output "Current location: $(Get-Location)"
Write-Output "Home: $HOME"
```

`$PSScriptRoot` is populated inside script/module files; at an interactive prompt outside a script, it may be empty. Do not assume `$PSScriptRoot` is a valid place for user config: the script location may be read-only or shared.

An application installed under `Program Files` should never write personal config alongside its executable.

## 38. PowerShell: `[IO.Path]::GetTempPath()`

```powershell
$tempDirectory = [IO.Path]::GetTempPath()
Write-Output "Runtime temp directory: $tempDirectory"
```

This API returns the **temporary directory selected by the .NET runtime based on OS, version, and applicable configuration**. It does not guarantee the directory is writable or has free space; applications must still handle file-creation errors.

Do not attempt to deduce complete precedence rules solely from `TEMP`/`TMP` names across every OS and .NET version. On Windows, runtimes/APIs have specific temp-path resolution rules; on Unix, `TMPDIR` commonly plays a role though not guaranteed for every program.

## 39. PowerShell: Creating Temp Files via API with Scoped Cleanup

PowerShell provides `New-TemporaryFile` in supporting versions; it creates a temporary file and returns an object describing it. Illustrative example:

```powershell
# Create temp file; stop immediately on failure before using path:
$file = New-TemporaryFile -ErrorAction Stop
try {
    Set-Content -LiteralPath $file.FullName -Value 'lesson data'
    Get-Content -LiteralPath $file.FullName
}
finally {
    Remove-Item -LiteralPath $file.FullName -ErrorAction SilentlyContinue
}
```

**Security note:** temp location selection and file permissions depend on implementation, OS, and ACLs. Do not treat `New-TemporaryFile` as proof that the file meets security policies for secrets; verify permissions and data-protection needs.

`finally` cleans up on normal completion or handled PowerShell exceptions, yet does not execute after every abrupt termination or power loss. Never delete an entire temp directory when you own only one file.

## 40. `[IO.Path]::GetTempFileName()` vs. `GetRandomFileName()`

.NET has easily confused APIs:

- `GetTempFileName()` creates a temporary file (per implementation) and returns its path.
- `GetRandomFileName()` returns only a **random filename string**, without creating a file.
- `GetTempPath()` returns a directory path, without creating a file.
- `[Guid]::NewGuid()` generates an identifier, **not** an atomic file-creation API or ACL control.

Generating a GUID name and checking `Test-Path` before writing **does not prevent TOCTOU**. For sensitive data or shared temp directories, prefer create-new file APIs, private directories, and explicit ACL controls.

## 41. CMD: Do Not Equate Temporary Paths with the Current Directory

```cmd
echo Current directory: %CD%
echo User profile: %USERPROFILE%
echo Temporary: %TEMP%
echo Roaming app data: %APPDATA%
echo Local app data: %LOCALAPPDATA%
```

`%CD%` in CMD reflects the session's working directory; `%TEMP%`, `%APPDATA%`, etc., are environment/config paths. They are **not the same** even though all sit on drive `C:`.

A batch script launched by Task Scheduler starts with a different working directory from an interactive CMD window. When using relative paths, set the working directory explicitly or anchor on script path `%~dp0` as appropriate.

## 42. PowerShell `Join-Path` and Path APIs Beat Ad-Hoc String Concatenation

When appending a subdirectory to a known folder, let path APIs handle separators:

```powershell
$configRoot = [Environment]::GetFolderPath('ApplicationData')
if (-not [string]::IsNullOrWhiteSpace($configRoot)) {
    $appConfig = Join-Path -Path $configRoot -ChildPath 'ExampleCli'
    Write-Output "Candidate config folder: $appConfig"
}
```

This example only computes the path without creating directories. `Join-Path` works cleanly across PowerShell providers; in .NET, `[IO.Path]::Combine(...)` handles filesystem paths.

**Avoid raw string concatenation** like `$root + '\\file'` assuming it handles double separators, Unix paths, relative paths, UNC shares, or root paths. For real file operations, prefer `-LiteralPath` to prevent `[` and `]` in filenames from acting as wildcards.

## 43. PowerShell: Creating a Config Directory Only When Permitted

An application may need an app-specific subdirectory. Illustrative pattern for an **application-owned directory**, not executed in this lab:

```powershell
# $base = [Environment]::GetFolderPath('ApplicationData')
# if ([string]::IsNullOrWhiteSpace($base)) { throw 'No AppData folder.' }
# $appDirectory = Join-Path $base 'ExampleCli'
# New-Item -ItemType Directory -Path $appDirectory -Force
```

`-Force` **does not bypass filesystem permissions**, nor does it defend against symlink/reparse-point tricks. For sensitive data, verify ownership/ACLs and protect against races using appropriate APIs.

Never create an app-named directory in a shared location directly from arbitrary user input; use a validated, fixed application identifier.

## 44. Quoting: Paths with Spaces and Special Characters

In Bash:

```bash
config_file="$HOME/.config/My Tool/settings.conf"
printf 'Path: <%s>\n' "$config_file"

# Illustrative only once the file is verified:
# cat -- "$config_file"
```

In PowerShell:

```powershell
$configFile = Join-Path $HOME 'My Tool/settings.conf'
Write-Output $configFile

# Illustrative only once path is verified:
# Get-Content -LiteralPath $configFile
```

In CMD/batch:

```bat
@echo off
setlocal
set "CONFIG_FILE=%APPDATA%\My Tool\settings.conf"
echo "%CONFIG_FILE%"
endlocal
```

**Quoting preserves shell argument boundaries**, yet does not verify file ownership/safety or stop nested parsers. When values from untrusted input contain quotes, CMD parsing is notoriously fragile; never build command text by string concatenation.

## 45. Filenames Are Data; Avoid Treating Them as Commands

Filenames can contain spaces, quotes, wildcards, newlines, leading dashes, or Unicode characters. When invoking CLIs:

- Bash: quote path variables; pass `--` where supported to end options.
- PowerShell: pass `-LiteralPath` to supporting cmdlets.
- CMD: quote validated paths; avoid passing arbitrary data through `CALL` or `cmd /c` unnecessarily.
- Native executables: test exact argv behavior per shell/OS/version.

**Never read a filename from a temp directory and feed it raw into `eval`, `Invoke-Expression`, or shell command strings.** That data boundary can lead to command injection.

## 46. Path Traversal When Joining Paths Under an App Directory

An application plans to write to:

```text
<safe-app-dir>/<user-supplied-name>
```

If `user-supplied-name` contains `..`, an absolute path, symlinks, or Windows reparse points, naive string concatenation can escape the intended directory.

To protect a storage root:

1. Accept only relative names matching a strict business format.
2. Reject absolute paths and dangerous `..` segments.
3. Canonicalize/resolve paths using appropriate OS APIs, remembering check-then-use still faces races.
4. Control ownership, symlinks/reparse points, permissions, and file creation modes.
5. Use directory-handle / sandbox filesystem APIs when strong TOCTOU resistance is required.

**Never treat a string starting with `$HOME/app` as proof it cannot escape the app directory.**

## 47. Disk Space, Quotas, Inodes, and Directory Availability

A temp directory may exist and appear writable yet still reject writes due to:

- Insufficient free space or full filesystem.
- Exhausted inodes on certain Unix filesystems.
- User/group quotas.
- Read-only remount or unmounted mount.
- Container/job resource limits.
- Slow or temporarily unavailable network filesystems.

```bash
# Read-only; may not exist in all minimal Unix images:
df -h /tmp
df -i /tmp
```

`df -i` is not portable across all systems; verify your target OS. **Never create huge files to "test disk capacity" on shared servers.** Applications must handle write errors directly rather than checking directory existence once at startup.

## 48. `sudo` and `HOME`/`PATH` Reset Behavior

On Unix systems with `sudo`, the target process's environment can be filtered by `sudoers` policy, including `env_reset` or `secure_path`.

```bash
# Reference only if authorized by your organization; do not run in lab:
# sudo -u service_user /usr/bin/id
# sudo -iu service_user
```

Differences between `sudo -u service_user tool` and `sudo -iu service_user` involve home, working directory, `PATH`, and shell startup; **do not assume identical behavior across all distros/configs**.

Never work around missing tool config by running `sudo -E` to preserve **the entire** caller environment. Doing so can carry secrets, loader variables, or untrusted executable paths into a privileged context.

## 49. Running an App Under Another User Can Create "Wrong-Owner" Files

A common scenario:

1. A regular user runs a tool that writes to `$HOME/.cache/example`.
2. The user runs the same tool again with `sudo` where `HOME`/path resolves unexpectedly.
3. The tool creates root-owned files inside a location the regular user needs later.
4. Subsequent runs as the regular user fail with `Permission denied`.

Exact behavior depends on `sudo` policy; never assume every `sudo` preserves `HOME`.

**Remediation:** identify the actual owner, executable, and env of each run; fix ownership on **only the files belonging to the app** via an authorized process, and run consistently under one identity thereafter. Never recursively `chown` an entire home directory.

## 50. SSH Remotes: Local Home and Remote Home Are Two Separate Environments

`ssh user@host command` executes the program on the remote machine under the remote account, with the remote session's home, temp, `PATH`, and config files. It does not "share" your laptop's `HOME` merely because the username matches.

```bash
# Structural example; do not connect automatically:
# ssh authorized-host 'printf "HOME=%s\n" "$HOME"; pwd'
```

Which environment variables forward over SSH depends on `SendEnv`, `AcceptEnv`, and policy. Never assume client `XDG_CONFIG_HOME` or `TMPDIR` carries over to the remote side.

When troubleshooting remote config failures, **gather evidence from the remote process** within authorized limits; never sync all local configs or secrets to the remote host.

## 51. Cron and systemd Do Not Automatically Load Personal Shell Startup Files

A cron job or systemd service receives its environment and CWD from its launcher. It may lack XDG variables or have a different `HOME` from a user terminal.

```ini
# Illustrative systemd unit, do not deploy:
[Service]
User=example_service
WorkingDirectory=/srv/example
Environment="TMPDIR=/var/tmp"
ExecStart=/usr/local/bin/example-worker
```

`TMPDIR=/var/tmp` in this example is **purely illustrative**, not a guarantee that location meets a real service's security or retention needs. `Environment=` does not verify that the directory exists or is writable.

In systemd, directives such as `StateDirectory=`, `CacheDirectory=`, `LogsDirectory=`, and `RuntimeDirectory=` can provision and manage service directories per OS/version support. This is generally cleaner than manually scripting `chown` in privileged startup scripts.

## 52. Containers: Writable Layer, `tmpfs`, and Volumes Have Different Lifecycles

In containers, storage locations can include:

| Location | Typical property | Risk |
|---|---|---|
| Image filesystem | Typically read-only base layers | Not for runtime writes |
| Writable container layer | Tied to container instance | Lost when container is replaced |
| `tmpfs`/ephemeral volume | Temporary storage per configured lifecycle | Size-limited; not persistent |
| Bind mount | Uses a directory from the host | UID/GID/permissions may mismatch |
| Managed/persistent volume | Persistent storage per infrastructure contract | Needs backup, quota, and access policy |

`ENV HOME=/home/app` does not guarantee `/home/app` exists inside the image or is writable. A non-root container UID may lack a passwd entry or user session.

Never wipe a shared mounted volume just to "clear temp." Verify **which volumes are ephemeral and which are persistent** in your deployment.

## 53. Kubernetes and Serverless: Environments Can Be Recreated Anytime

Kubernetes Pods, CI runners, and serverless functions may use ephemeral container filesystems or volumes per deployment contract. Files written in one instance are not guaranteed to exist in another.

- Data surviving restarts requires appropriate persistent storage or external services.
- Temporary scratch files belong in provisioned scratch areas and must be cleaned up upon completion.
- Configuration may be mounted read-only via infrastructure mechanisms.
- Secrets may arrive via secret stores or policy-controlled volumes.
- Home may be empty, read-only, or owned by a different UID than expected.

In Kubernetes, `emptyDir` shares the Pod's lifecycle and may be backed by disk or memory depending on config; **it is not a persistent volume**.

## 54. CI Pipelines: `HOME`/`TEMP`/Caches Can Be Managed by the Runner

In CI:

- Workspace checkout holds source and project artifacts.
- Runner user home serves tool configs and caches.
- Temporary directory follows job lifecycle.
- Shared/action caches may persist across jobs by key and policy.
- Artifact upload is an **explicit** step; files in temp do not become published artifacts automatically.
- Secrets may be injected into environment variables, and must never be printed in logs.

**Do not guess paths** like `/home/runner` or `C:\hostedtoolcache` without verifying the actual runner and provider documentation. For build outputs that must be kept, use CI-supported artifact mechanisms rather than expecting temp directories to outlive the job.

## 55. Concurrent Jobs: Temp Filenames and Caches Must Avoid Collisions

Two processes running the same tool can:

- Write to the same fixed path `/tmp/result.json`.
- Contend on a cache lock.
- Create config files simultaneously.
- Delete each other's directories if cleanup uses overly broad patterns.
- Perform non-atomic state updates.

Solutions by category:

1. Temporary: **atomically created private directory/file** per invocation.
2. Cache: tool-supported locking/atomic updates, or partition by job/version if needed.
3. State/data: transactional writes or locking per contract.
4. Cleanup: remove **only files owned by that job**, respecting ownership and retention.
5. Logs: distinguish by job ID and UTC timestamp to prevent overwrites.

**PIDs or timestamps alone do not guarantee uniqueness and do not prevent symlink attacks.** Use safe OS/runtime file-creation primitives.

## 56. Practice A — Observing Home, CWD, and Temp in Bash

Run in Bash on Unix/Linux/macOS with standard utilities:

```bash
printf 'HOME=<%s>\n' "${HOME-}"
printf 'PWD variable=<%s>\n' "${PWD-}"
printf 'Physical cwd='
pwd -P

printf 'TMPDIR=<%s>\n' "${TMPDIR-}"
printf 'XDG_CONFIG_HOME=<%s>\n' "${XDG_CONFIG_HOME-}"
printf 'XDG_CACHE_HOME=<%s>\n' "${XDG_CACHE_HOME-}"
```

**Observation:** must `HOME`, `PWD`, and `TMPDIR` always be identical? If `TMPDIR` is unset, can you assert every executable always uses `/tmp`? **No**; each tool and runtime may have its own default.

This snippet prints only the needed variables; avoid printing all of `env` when credentials may exist. Do not `cd` or mutate session variables.

## 57. Practice B — Separating XDG Config, Cache, Data, and State

```bash
printf 'Config candidate: %s\n' "${XDG_CONFIG_HOME:-$HOME/.config}"
printf 'Cache candidate:  %s\n' "${XDG_CACHE_HOME:-$HOME/.cache}"
printf 'Data candidate:   %s\n' "${XDG_DATA_HOME:-$HOME/.local/share}"
printf 'State candidate:  %s\n' "${XDG_STATE_HOME:-$HOME/.local/state}"
```

**Expected:** prints four candidate paths. **Do not treat printed paths as proof the directories exist or that relative XDG values are valid.** The Bash snippet uses simple parameter fallback, whereas an XDG-compliant app must ignore invalid relative paths.

Exercise: for an app managing tokens, a database, a download cache, and a temporary socket, where should each live? For tokens, prefer protected credential storage rather than merely picking a folder named "config."

## 58. Practice C — Observing Child-Only Environment Changes

```bash
printf 'Parent TMPDIR=<%s>\n' "${TMPDIR-}"

TMPDIR=/tmp sh -c '
  printf "Child TMPDIR=<%s>\n" "${TMPDIR-}"
'

printf 'Parent TMPDIR after=<%s>\n' "${TMPDIR-}"
```

**Expected:** the child prints `/tmp`, while the parent retains its prior value. This isolates **process environment scope** from User/Machine/System changes.

If the OS lacks `/tmp`, this remains purely a string-variable demo; no files are written so the directory need not exist.

## 59. Practice D — Creating a Unique Temp Directory with Self-Cleanup

Bash exercise on Unix with `mktemp -d`, `rmdir`, and `rm`:

```bash
(
  set -e
  umask 077

  base="${TMPDIR:-/tmp}"
  [ -d "$base" ] || { printf 'Temp base not found\n' >&2; exit 1; }

  job_dir="$(mktemp -d "$base/lesson-lab.XXXXXXXX")" || exit 1
  finish() {
    rm -f -- "$job_dir/note.txt"
    rmdir -- "$job_dir"
  }
  trap finish EXIT

  printf 'temporary demonstration\n' > "$job_dir/note.txt"
  printf 'File content: '
  cat -- "$job_dir/note.txt"
)
```

**Expected:** prints one line of data and leaves no lab directory behind on normal exit. Deletes **only `note.txt` and the directory created by the lab**, leaving `TMPDIR` intact. Do not run if the base directory is in an untrusted location under your environment policy.

Thought check: what happens if another file appears inside `job_dir`? `rmdir` refuses to remove a non-empty directory, preventing recursive deletion of files the script does not own.

## 60. Practice E — Windows CMD Distinguishing `TEMP`, `APPDATA`, and CWD

In **CMD on Windows**:

```cmd
echo Current dir: %CD%
echo Profile: %USERPROFILE%
echo TEMP: %TEMP%
echo TMP: %TMP%
echo APPDATA: %APPDATA%
echo LOCALAPPDATA: %LOCALAPPDATA%
echo PROGRAMDATA: %PROGRAMDATA%
```

**Questions:** which variable is the current directory, which typically hold per-user app config/data, and which holds machine-wide shared data? Why isn't `APPDATA` every program's default temp storage?

Read-only inspection; never edit the registry. Before sharing output for technical support, redact sensitive paths.

## 61. Practice F — PowerShell Reading OS-Provided Directories

```powershell
Write-Output "Current location: $(Get-Location)"
Write-Output "PowerShell home: $HOME"
Write-Output "Runtime temp: $([IO.Path]::GetTempPath())"

Write-Output "User profile: $([Environment]::GetFolderPath('UserProfile'))"
Write-Output "AppData: $([Environment]::GetFolderPath('ApplicationData'))"
Write-Output "LocalAppData: $([Environment]::GetFolderPath('LocalApplicationData'))"
```

**Expected:** paths vary by OS and account. `GetFolderPath` can return empty in certain hosts, so production scripts must validate results rather than concatenating unconditionally.

In PowerShell on Unix, Windows-oriented Known Folders may map differently or be unsupported depending on runtime. This exercise reveals that exact capability instead of forcing Windows-identical output.

## 62. Practice G — PowerShell Creating and Deleting an Owned Temp File

```powershell
$file = New-TemporaryFile -ErrorAction Stop
try {
    Set-Content -LiteralPath $file.FullName -Value 'one temporary value'
    Get-Content -LiteralPath $file.FullName
}
finally {
    if ($null -ne $file) {
        Remove-Item -LiteralPath $file.FullName -ErrorAction SilentlyContinue
    }
}
```

**Expected:** displays one value and deletes the created file. Writes and removes **only its own single temporary file**, leaving user config and data untouched.

Note that `Set-Content` default encoding differs between Windows PowerShell 5.1 and PowerShell 7+; for real data, specify explicit encoding and test. `finally` does not run after `SIGKILL` or power loss, so retention/cleanup policies remain necessary.

## 63. Practice H — Comparing `Join-Path` vs. String Concatenation

```powershell
$base = [Environment]::GetFolderPath('UserProfile')

if ([string]::IsNullOrWhiteSpace($base)) {
    Write-Output 'UserProfile folder unavailable in this host.'
}
else {
    $candidate = Join-Path -Path $base -ChildPath 'ExampleTool'
    Write-Output "Candidate directory: $candidate"
}
```

This only computes the path without creating a directory. Try replacing `'ExampleTool'` **in memory** with another fixed child name, avoiding `..` segments or unvalidated inputs.

Explain why `Join-Path` and `[IO.Path]::Combine` are more intentional than concatenating with a hard-coded backslash.

## 64. Practice I — Checking Directory Existence Does Not Mean Writable

```bash
# Creates no files; inspects directory only if present:
if [ -d "$HOME/.config" ]; then
  printf 'Config directory exists\n'
else
  printf 'No .config directory at this path\n'
fi

ls -ld "$HOME/.config" 2>/dev/null || :
```

`-d` only reports that the path currently resolves to a directory; it does not guarantee writes succeed or the path stays unchanged. `ls -ld` shows metadata; still account for ownership, ACLs, filesystem mounts, and quotas.

When working with untrusted apps or directories controlled by other users, check-then-use can still race; use appropriate atomic open/create APIs.

## 65. Scenario 1 — CLI Runs in Terminal, Yet CI Reports Missing Config File

**Context:** the CLI finds config in `$HOME/.config/example-cli` on a laptop. In CI, the job runs under a different account and checks out the project at `/workspace/project`.

Reasonable diagnostic steps:

1. Check the **user/UID and home** of the CI process, rather than assuming laptop values.
2. Record working directory and executable version.
3. Check whether the tool supports `XDG_CONFIG_HOME` and receives it in CI.
4. Check **project-local** config or custom config paths.
5. Verify the file exists in the job; a file on your laptop **does not sync to CI automatically**.
6. Check whether config includes secrets that belong in a secret manager instead of being committed.
7. Use tool-supported flags/deployment config instead of faking a global `HOME`.

**Mistake to avoid:** copying your entire personal `~/.config` into CI, which can leak secrets or create brittle dependencies.

## 66. Scenario 2 — Cache or Config Created Under `root` Ownership

**Context:** after running a tool once with `sudo`, the normal user can no longer update cache in their home directory.

Questions:

- Which UID did the privileged run actually use?
- Where did `HOME` point under `sudo` policy?
- Which files belong to the app and became root-owned versus genuine system config?
- Does another service actively use those files?
- Does the app support rootless runs or an explicit cache directory override?

**Controlled remediation:** fix ownership on **only the application's files** with authorization and a backup plan, and ensure future runs use a consistent identity. Never grant world-writable access on `~/.config` or run `chmod -R 777`.

## 67. Scenario 3 — An Important Export Was Saved in Temp

**Context:** a job writes a unique data file into `$TMPDIR`, prints the path for a downstream stage, and then the job/container exits. The next stage reports the file does not exist.

Analysis: temporary storage has a limited lifetime, and containers/CI workspaces can be wiped. If the output is a business artifact:

- Write the complete file and validate it before publishing.
- Move it to a persistent artifact store or volume while the job is still alive.
- Attach metadata, checksums, and retention policies.
- Fail on upload/copy failure rather than merely printing the path.
- Use temp **only** as an intermediate staging area within a single invocation or transaction.

**Never fix this** by disabling cleanup across a shared machine or writing into another account's home directory.

## 68. Scenario 4 — Windows Task Scheduler Writes File to Hard-to-Find Location

A PowerShell script run from a terminal writes to `.\output.json`, yet Task Scheduler writes to an unexpected directory.

Cause: `.` resolves against the process/provider working directory, **not automatically the `.ps1` script directory** or user profile.

Remediation:

- When output belongs to script deployment, inspect `$PSScriptRoot`, yet avoid writing beside the script if read-only.
- When output is user data, use an appropriate Known Folder or user-configured path.
- When output belongs to a service, use a service-specific storage directory with proper ACLs.
- Use an explicit absolute destination path and configure the task's working directory intentionally.
- Verify the task's account and profile, not just the desktop user.

**Never enable highest/admin privileges on the task just because you have not yet found where the file is being written.**

## 69. Directory and Tool Environment Diagnostic Matrix

| Symptom | Possible cause | Verification / fix |
|---|---|---|
| `HOME` differs from `pwd` | Home and working directory are separate states | Observe both, clarify purpose |
| `TMPDIR` empty yet tool finds temp | Runtime has its own default | Query the exact tool/API for temp path |
| Tool writes `/tmp` despite `TMPDIR` | Tool ignores var or launcher stripped it | Check process launcher and tool docs |
| Temp file overwritten in parallel runs | Fixed filename, non-atomic creation | Use `mktemp`/create-new API/private dir |
| Temp file points to wrong file | Symlink/race in shared directory | Check ownership, use safe primitives |
| Cannot delete temp file | Permissions/open handle/in use by another process | Identify owner and lifecycle |
| `trap` did not clean up after crash | `SIGKILL`/power loss bypasses trap | Maintain retention/periodic cleanup policy |
| Temp disk full | Quota, inode, or storage limit | Check filesystem and job size |
| `XDG_CONFIG_HOME` has no effect | Tool ignores XDG or path is relative | Check support and use absolute path |
| `XDG_RUNTIME_DIR` unset in container | No user-session manager | Choose appropriate runtime dir design |
| Deleting `~/.cache` triggers re-downloads | Caches are regenerable | Evaluate performance/caching policy |
| Deleting `~/.config` loses settings | Confused config with cache | Restore backup, classify data properly |
| Wrong config after changing CWD | Project-local config override | Verify working directory and precedence |
| User cannot edit config | Root-owned file or wrong ACLs | Check owner and fix within authorized scope |
| App seeks data in home yet home is read-only | Service/container policy | Provision dedicated writable volume/storage |
| `$HOME/Documents` does not exist | User folders localized/redirected | Use OS APIs or `xdg-user-dirs` if present |
| Windows `%APPDATA%` differs from `%LOCALAPPDATA%` | Roaming vs. Local conventions | Choose location per tool contract |
| `%TEMP%` differs from `%TMP%` | Launcher/policy set them differently | Use the API the runtime actually uses |
| `GetTempPath()` differs from `TEMP` | Runtime/API precedence differs | Query the exact runtime instead of guessing |
| `%USERPROFILE%` points to wrong account | Environment differs from token/process identity | Verify account and launcher |
| `$HOME` differs from `$env:USERPROFILE` | Different OS/PowerShell contexts | Use the API matching intent |
| `$PSScriptRoot` empty at prompt | Not running inside a script file | Use explicit paths at prompt |
| `-Path` treats `[` as wildcard | PowerShell wildcard semantics | Use `-LiteralPath` where appropriate |
| Windows path with spaces breaks command | Missing quotes/argument boundaries | Quote and check argv |
| Filename starting with `-` treated as flag | CLI option parsing | Use `--` when supported by tool |
| Tool in CI has different config | Different `HOME`/CWD/version/secrets | Log needed metadata, never dump env |
| Container restart loses files | Writable layer/ephemeral storage | Use persistent volumes/artifact stores |
| Kubernetes `emptyDir` gone | Pod lifecycle | Never store durable data in `emptyDir` |
| `sudo` creates root-owned cache | Different identity and `HOME`/policy | Verify before changing ownership |
| "Permission denied" though directory exists | ACL, symlink, quota, or mount | Inspect real resolved path + policy |
| Batch/PowerShell same filename, different path | Shell CWD/quoting semantics | Use absolute paths and explicit invocation |
| Secret inside cache/log | Wrong storage class and retention | Secret manager, ACLs, and rotation |
| Cleanup deleted project files | Bad path join or overly broad `rm -rf` | Remove only invocation-created directory |
| Log timestamps differ between CI and local | Different locale/TZ, not directory | Log UTC timestamps, separate locale from paths |
| Tool config-query command incompatible | Different tool version/OS | Check tool version and manual |

**Diagnostic workflow:** identify **process and identity** → query **HOME/TEMP/XDG/Known Folder** in the exact runtime → record **working directory** → determine **tool config precedence** → inspect **filesystem, ACLs, mounts, quotas** → verify **lifecycle and cleanup** → only then update configuration.

## 70. Checklist for Scripts Using Temporary and Config Directories

1. **Classify file purpose**: temporary, cache, config, state, runtime, or persistent data.
2. **Never use temp for unique data** that must outlive the job.
3. **Never equate `HOME` with working directory** or script directory.
4. **Never hard-code a specific user's path** like `/home/alice` or `C:\Users\Alice`.
5. **Query directories via APIs or tool-supported conventions**, never guesswork.
6. **When using XDG, enforce absolute paths per spec**, rejecting relative values.
7. **Distinguish `XDG_CONFIG_HOME`, `DATA_HOME`, `CACHE_HOME`, and `STATE_HOME`.**
8. **Never use `XDG_RUNTIME_DIR` for persistent state.**
9. **Never fake a runtime directory with an unchecked `/tmp` path.**
10. **Use `mktemp`/atomic create primitives** to avoid fixed temp names.
11. **Create a private workspace** when managing multiple temporary files.
12. **Restrict permissions** and check ACLs/ownership for sensitive data.
13. **Quote all paths** that may contain spaces, globs, or metacharacters.
14. **Use `-LiteralPath` in PowerShell** when treating filenames literally.
15. **Never use `eval`/`Invoke-Expression` to expand user paths.**
16. **Prevent arbitrary path traversal** from escaping the intended storage root.
17. **Separate path logic from shell command execution** in CMD/Unix.
18. **Verify directories exist and are usable**, not merely that an env var is set.
19. **Handle disk-full/quota/inode errors**, rather than assuming writes always succeed.
20. **Place cleanup in `finally`/`trap`**, without assuming it runs after `SIGKILL`.
21. **Clean up only files/directories owned by the invocation**, never unbounded recursive deletes.
22. **Never wipe a shared cache** while other processes remain active.
23. **Treat caches as regenerable**, while still evaluating privacy risks.
24. **Never place secrets casually in caches or temp.**
25. **Never log the entire environment or config** while debugging.
26. **Verify tool-specific config precedence**, rather than inferring mechanically from XDG.
27. **Record tool version** and runtime/OS differences when reproducing bugs.
28. **Inspect tool-specific cache directories**, never wiping all of `$HOME/.cache`.
29. **Use Known Folders on Windows**, never concatenating `C:\Users\...`.
30. **Distinguish `APPDATA` and `LOCALAPPDATA`**, matching the app contract.
31. **Use `GetTempPath()` or matching temp APIs** in .NET applications.
32. **Distinguish PowerShell `$HOME`, `$env:USERPROFILE`, and `$PSScriptRoot`.**
33. **Never assume `TEMP` and `TMP` are always equal.**
34. **Never let service processes write next to binaries** in Program Files.
35. **Never use `sudo -E` to force preserving the entire environment** just to locate config.
36. **Check identity, user home, and file ownership** if an app ever ran as root.
37. **In CI/containers, separate ephemeral storage from persistent artifacts.**
38. **In systemd, prefer service-managed state/cache/runtime dirs** where supported.
39. **Distinguish build outputs, caches, and published artifacts.**
40. **Avoid predictable temp filenames in shared directories.**
41. **Test parallel execution** to catch collisions and locking bugs.
42. **Test filenames with spaces, Unicode, brackets, and leading dashes.**
43. **Design backups and retention** for durable data and state.
44. **Never treat an environment-supplied path as trusted** unless the launcher validated it.
45. **Keep override paths narrowly scoped**, avoiding machine-wide edits for a single job.

## 71. Self-Check Questions

1. How does a temporary file differ from a cache in lifecycle?
2. Should a config file be purged under a cache-cleanup policy?
3. When does a file belong in persistent data rather than state or runtime?
4. Must `HOME` and the working directory always match?
5. Why does `TMPDIR=/some/path` not prove the directory is writable?
6. Why is a fixed name `/tmp/result.json` dangerous in parallel runs?
7. What is TOCTOU in temporary file creation?
8. What problem does `mktemp -d` solve?
9. How does `umask 077` help in a script creating temporary files?
10. Does `trap cleanup EXIT` run after `SIGKILL` or power loss?
11. Does the sticky bit on a shared temp directory replace file ACLs?
12. Why does ordinary file deletion not guarantee secure erasure across all storage?
13. What kind of data is `XDG_CONFIG_HOME` typically used to store?
14. Can `XDG_DATA_HOME` and `XDG_CACHE_HOME` be swapped arbitrarily?
15. How does `XDG_STATE_HOME` differ from `XDG_RUNTIME_DIR` in lifecycle?
16. If `XDG_CONFIG_HOME` is a relative path, what should an XDG-compliant app do?
17. Does every Linux CLI support the XDG Base Directory Specification?
18. Which separator does `XDG_CONFIG_DIRS` commonly use on Unix?
19. Is `xdg-user-dir DOWNLOAD` the same as `XDG_DATA_HOME`?
20. Why does `"~"` in Bash generally not expand to home?
21. Should `eval` be used to expand a user-supplied path string?
22. When a service user lacks a home directory, should you fabricate `/home/user` without policy?
23. Why must config precedence be checked in each tool's documentation?
24. How do package caches differ from build artifacts?
25. Which two conventions do `APPDATA` and `LOCALAPPDATA` represent on Windows?
26. Is `PROGRAMDATA` automatically writable by every user?
27. Why avoid hard-coding `C:\Users\Name\AppData\Roaming`?
28. How can `Environment.GetFolderPath('ApplicationData')` and `%APPDATA%` be used?
29. Must `$HOME` and `$env:USERPROFILE` in PowerShell always match?
30. Does `$PSScriptRoot` always exist when typing at an interactive prompt?
31. Is `Get-Location` always the directory containing the script file?
32. Does `[IO.Path]::GetTempPath()` create a temporary file?
33. Does `[IO.Path]::GetRandomFileName()` safely open a file?
34. Does `New-TemporaryFile` make any file with secret content automatically secure?
35. Why must `-LiteralPath` be used in PowerShell when a filename contains `[`?
36. If an input value contains `..`, what risk does path concatenation face?
37. Why doesn't `mkdir` with a PID/timestamp-constructed name eliminate races?
38. Why can `sudo` cause a CLI to create root-owned cache files?
39. Why don't files created in temp during CI automatically become build artifacts?
40. Why is a container's writable layer unsuitable for critical databases?
41. Does Kubernetes `emptyDir` have the same lifecycle as a persistent volume?
42. Are stdout/stderr log streams the same as durable state/log storage?
43. Why do paths with spaces need quoting and leading dashes potentially need `--`?
44. When the disk is full yet the directory exists, what checks are required?
45. When must a path obtained from the environment be treated as untrusted input?
46. Why shouldn't you delete all of `~/.cache` or `%TEMP%` just to fix one tool?
47. Can an app config inside a dot-prefixed directory be considered secured?
48. What must be distinguished when a tool works on a laptop yet fails in CI?
49. If a runtime lacks `XDG_RUNTIME_DIR`, is setting it to `/tmp` always right?
50. Outline the process for choosing and verifying storage directories for an automated job.

**Answer key:** (1) temp is scoped to an invocation; cache is reusable and regenerable; (2) no; (3) must be retained, cannot be regenerated, or serves business data; (4) no; (5) env is just a string; (6) collisions/symlinks; (7) window between check and use; (8) creates unique directory via safe primitive; (9) restricts file permissions; (10) no; (11) no; (12) snapshots/SSDs/backups may retain data; (13) user config; (14) no; (15) state survives restarts, runtime is session-scoped; (16) ignore invalid value; (17) no; (18) colon `:`; (19) no; (20) quoted literal; (21) no; (22) no; (23) precedence is app-defined; (24) cache is regenerable, artifacts are verified/publishable outputs; (25) roaming and local application data; (26) no; (27) profile can be relocated or differ across systems; (28) query known folder via .NET or validated env; (29) no; (30) no; (31) no; (32) no; (33) no; (34) no; (35) `-Path` uses wildcard semantics; (36) path traversal; (37) not guaranteed atomic/unique; (38) different identity and `HOME`/policy; (39) requires explicit upload/persist per provider; (40) data can be lost when container is replaced; (41) no; (42) no; (43) preserve argv and avoid option confusion; (44) quota/inode/mount/space; (45) when source is unverified or crosses a trust boundary; (46) can delete another process's data; (47) no; (48) identity/env/cwd/tool version/config/permissions/lifecycle; (49) no; (50) classify data → pick OS-appropriate API/path → verify permissions/owner/quota → perform atomic writes → clean up/retain/back up per lifecycle.

## 72. Quick Reference by Operating System

| What do you need? | Unix/Bash on supporting systems | Windows CMD | PowerShell/.NET |
|---|---|---|---|
| User home | `$HOME` and account APIs | `%USERPROFILE%` | `$HOME` or `GetFolderPath('UserProfile')` |
| Current directory | `pwd` / `pwd -P` | `%CD%` | `Get-Location` |
| Temporary directory | `$TMPDIR` or tool-specific default | `%TEMP%`/`%TMP%` | `[IO.Path]::GetTempPath()` |
| Private temporary file | `mktemp` | Use safe file-creation tool/API | `New-TemporaryFile` or File API |
| Private temporary workspace | `mktemp -d` with tight permissions | Appropriate Windows API/ACL | .NET create-directory + policy/validation |
| User config | `XDG_CONFIG_HOME` or app-specific | `%APPDATA%`/app config | `GetFolderPath('ApplicationData')` when suitable |
| User cache | `XDG_CACHE_HOME` if supported | Typically LocalAppData/app-specific | KnownFolder/LocalAppData or tool API |
| User data | `XDG_DATA_HOME` if supported | `APPDATA`/`LOCALAPPDATA` per app | KnownFolder/API and app contract |
| Runtime state | `XDG_RUNTIME_DIR` if provisioned | App-specific temp/runtime location | OS/runtime-specific mechanism |
| Script directory | Per language/launcher/shebang | `%~dp0` in batch | `$PSScriptRoot` in scripts |
| Config precedence | Tool-specific | Tool-specific | Tool-specific |
| Check permissions | `id`/`ls -ld`/ACL APIs | ACL/token APIs | `Get-Acl` and OS identity APIs if needed |

**This is an orientation table, not a guarantee every tool uses one fixed path.** An app may only support explicitly passed config. For services, state/cache paths should be managed by the service manager/deployment rather than guessed from personal home directories.

## 73. Summary

**Temporary, home, config, data, cache, state, and runtime directories are distinct concepts** with different lifecycles, permissions, and data-protection responsibilities. Environment variables such as `HOME`, `TMPDIR`, `XDG_CONFIG_HOME`, `APPDATA`, or `TEMP` are useful inputs, yet they do not prove a directory exists, is writable, is safe, or has backups.

On Unix, recognize XDG conventions, use `mktemp` and private workspaces for temp files, quote paths, restrict permissions, and clean up strictly within scope. On Windows, use Known Folders and temp-file APIs, and separate `APPDATA` from `LOCALAPPDATA`. Across Bash, CMD, and PowerShell, keep user home distinct from current directory and script location. In services, containers, and CI, verify identity, working directory, tool configuration, and storage lifecycle directly inside the **actual executing process**.

When automating tasks in module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, the most durable rule is: **pick storage locations by data purpose, create files safely, make config precedence explicit, and never let cleanup touch resources outside what the job owns**. That keeps important data intact, prevents secret leaks, and ensures scripts run verifiably across shells, OSes, and deployment environments.
