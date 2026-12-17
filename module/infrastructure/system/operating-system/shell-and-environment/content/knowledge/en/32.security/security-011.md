# Script Execution Permissions and Limits of Restricted Shells

A script `deploy.sh` has valid contents, yet `./deploy.sh` returns `Permission denied`. When invoked as `bash deploy.sh`, it runs. On Windows, a file `setup.ps1` is rejected by PowerShell under execution policy, while another executable still launches. An organization configures a **restricted shell** to limit which commands an account can type, only to discover it is not a sandbox for running untrusted code.

These three phenomena sound like "not allowed to run scripts," yet actually belong to different layers: **file modes/ACLs, interpreters, mount policies, execution policies, application-control frameworks, and shell restrictions**. Distinguishing them is essential to writing automation that both works reliably and stays within privilege boundaries.

The lesson **"Script Execution Permissions and Limits of Restricted Shells"** belongs to the **Security** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. The module covers shells, paths, quoting, environment variables, I/O streams, pipelines, exit codes, processes, PATH, Bash, and PowerShell. This lesson applies that foundation to choosing script permissions, understanding restricted shell scope, and designing real security boundaries.

> **Core principle:** That a shell **forbids running a certain command construct** does not by itself prove the user/process is isolated. Distinguish "can the kernel directly launch the script?" from "can an interpreter read the file?", "what resources can the process access?", and "does organizational policy permit executing that code?"

## 1. Learning Objectives

After this lesson, you can:

- Distinguish read, write, and execute permissions on files from search/traverse permissions on directories on Unix-like systems.
- Explain the differences among `./script.sh`, `bash script.sh`, `sh script.sh`, and `source script.sh`.
- Understand shebangs, interpreter selection, `ENOEXEC`, `EACCES`, `noexec` mounts, and exit statuses.
- Identify the effects of owner, group, mode bits, ACLs, `umask`, mounts/filesystems, and `sudo`.
- Explain why `chmod +x` does not grant root privileges, fix a broken interpreter, or resolve every `Permission denied` error.
- Understand executable lookup via `PATH` and the risk of placing writable directories in `PATH`.
- Distinguish Bash restricted mode/`rbash` from sandboxes, containers, user isolation, and mandatory access control.
- Know typical constraints of restricted Bash, intended use cases, trust prerequisites, and misdesign risks.
- Understand that a restricted shell can restrict shell built-ins without automatically confining child programs.
- Distinguish PowerShell `ExecutionPolicy` from OS permissions, application control, and Constrained Language Mode.
- Understand Process/CurrentUser/LocalMachine scopes, Group Policy, script signatures, and Mark-of-the-Web.
- Recognize differences among Windows ACLs, CMD batch files, PowerShell scripts, Win32 executables, and Unix execute bits.
- Understand intersections with SSH forced commands, chroot, containers, AppArmor/SELinux, seccomp, and WDAC/AppLocker.
- Design privilege separation, least privilege, trusted `PATH`, script provenance, and integrity checks.
- Diagnose script-execution failures without arbitrarily loosening security policies.
- Practice read-only or isolated lab examples with verifiable answers.

## 2. Map of "Allowed to Run" Layers

~~~mermaid
flowchart TD
    A["User requests running a script"] --> B{"Did shell find the command/path?"}
    B -->|No| C["PATH/cwd/command lookup error"]
    B -->|Yes| D{"Do OS file access / mount / policy permit?"}
    D -->|No| E["Permission denied / policy block"]
    D -->|Yes| F{"Interpreter/format valid?"}
    F -->|No| G["Bad interpreter / exec format error"]
    F -->|Yes| H["Process launched"]
    H --> I{"Is process allowed to access target resources?"}
    I -->|No| J["Access denied during execution"]
    I -->|Yes| K["Executes per application logic"]
~~~

| Layer | Controls | Example |
| --- | --- | --- |
| **Shell parsing/lookup** | Command name, aliases, functions, PATH, quoting/expansion | `command not found` |
| **Filesystem discretionary permissions** | Owner/group/mode/ACL and directory access | `EACCES`, `Permission denied` |
| **Mount policy** | `noexec`, `nosuid`, read-only mounts per OS | File cannot be directly exec'd |
| **Interpreter/loader** | Shebang, executable format, dynamic loader | `bad interpreter`, `exec format error` |
| **Account/process identity** | UID/GID, groups, token, capabilities, privileges | Script launches yet cannot read secrets |
| **Application control** | WDAC, AppLocker, MAC/sandbox policies | Policy blocks executable/script |
| **Shell restriction** | Command/shell feature limits | Restricted Bash denies `cd` |
| **Operational policy** | CI approvals, script signing, auditing, allowlists | Only approved artifacts may run |

A failure at any of the layers above **cannot be diagnosed accurately** from a generic "not permitted" message alone; examine the exact message, OS, interpreter, path, identity, and policy.

## 3. Unix-Like Permissions: User, Group, Other

On many Unix-like filesystems, traditional file permissions consist of three sets of bits: **owner (u)**, **group (g)**, and **others (o)**.

~~~text
-rwxr-x---  owner group filename
 |||||||||
 rwx rwx rwx
  u   g   o
~~~

The letters mean:

- `r`: read file contents.
- `w`: write/modify file contents, subject to permissions and filesystem constraints.
- `x` on a **regular file**: the file is marked with execute permission, though execution still depends on executable format, mounts, and security policies.
- `-`: the corresponding permission is not granted in that mode-bit group.

### Do Not Conclude From One `ls -l` Line

Account for effective UID/GID, supplementary groups, directory access, ACLs, mount options, symlink targets, Linux capabilities/MAC policies, and root privileges. `ls -l` is initial evidence, not a complete permission oracle.

### Read-Only Inspection

~~~bash
id
ls -l -- ./script.sh
~~~

`id` displays user/group context in the current shell; `ls` reflects target-path metadata per implementation. `--` is supported by many GNU utilities, though not uniformly accepted across every command on every Unix OS.

## 4. On Directories, `x` Usually Means Traverse/Search

In the POSIX-like directory permission model:

- `r`: allows listing entry names depending on context.
- `w`: allows modifying directory entries when combined with required permissions.
- `x`: allows **traversing/searching** the directory—passing through it to reach known names.

Even if a file has `rwx`, if a parent directory denies traverse access to the user, the process may **fail to open/exec the file**.

### Why `chmod +x script.sh` Does Not Fix Every Failure

Conceptual illustration:

~~~text
/srv/private/scripts/deploy.sh
         ^
   directory access required at every level
~~~

The kernel/process must traverse `/`, `srv`, `private`, and `scripts` with appropriate rights, not merely inspect the mode of `deploy.sh`.

### File Deletion/Rename Permissions

On POSIX systems, deleting or renaming a directory entry normally depends on **parent directory permissions** (plus sticky bit, policies, and filesystem semantics), not only the file's own `w` bit. Keep this in mind when designing script folders shared across users.

## 5. Adding `+x` Does Not Make Every File Executable

Setting the execute bit on a data file does not automatically turn it into a valid program.

~~~bash
ls -l ./report.txt
file ./report.txt
~~~

`file` (if installed) infers format from contents; it grants no permissions and does not guarantee valid execution.

For a script to launch directly through the kernel mechanism, typically all of these hold:

1. The path resolves cleanly.
2. Identity, ACLs, mounts, and policy permit exec.
3. The file carries execute permission per OS/filesystem rules.
4. Contents have a **valid shebang** or an executable format supported by the kernel/loader.
5. The referenced interpreter or loader exists and is executable.
6. Dependencies and runtime resource permissions are satisfied.

If the script launches yet a command inside it fails for lack of config-read rights, that is a **runtime resource-access error**, not a script execute-bit issue.

## 6. Direct Execution vs Calling an Interpreter to Read the File

Suppose `hello.sh` contains:

~~~bash
#!/usr/bin/env bash
printf 'Hello from Bash\n'
~~~

There are two ways to invoke it:

~~~bash
./hello.sh
bash ./hello.sh
~~~

### `./hello.sh`: Asking the OS to Launch the File Directly

The shell asks the OS to execute `./hello.sh`. For a script with a shebang, kernel/shell execution machinery invokes the named interpreter. The file's execute bit, mount policy, and interpreter path all participate.

### `bash ./hello.sh`: Launching Bash and Reading the Script as Input

First the shell launches the **Bash interpreter**; Bash then opens `./hello.sh` as script input data. File **read** permission, parent-directory traverse permission, and permission to execute Bash itself are what apply.

Consequently, a script lacking the execute bit can still be **read by an interpreter** if the file is readable and the interpreter can run. This proves `x` alone does not block every way of reading and running text-file logic.

### What Not to Infer

Never treat manual interpreter invocation as a legitimate workaround for organizational policy. If policy forbids executing a script, fix **policy/ownership/deployment** through proper channels instead of routing around controls. Some enforcement mechanisms block both interpreters and scripts regardless of execute bits.

## 7. `source`/`.` Executes Code Inside the Current Shell

Bash:

~~~bash
source ./trusted-setup.sh
# or:
. ./trusted-setup.sh
~~~

Unlike `bash trusted-setup.sh`, which spawns a new shell process, `source` runs the script inside the **current shell**. It can change:

- Current working directory (e.g., `cd`).
- Shell variables and export attributes.
- Shell options and traps.
- Functions and aliases.
- `PATH` and other shell state.
- The `return` status of the sourced file.

### Risks

Files named `.env`, `setup.sh`, or `profile` are still **code** when sourced. The shell can evaluate command substitutions, redirections, destructive commands, or network calls inside the file. Never source untrusted input merely because it resembles `KEY=value` lines.

### Design Rule

To load **configuration data**, use a parser/schema built for that data format. To load **shell code**, source only trusted files with controlled write permissions and prior review.

## 8. Shebangs: How Is the Interpreter Selected?

A script's first line may be:

~~~bash
#!/usr/bin/env bash
~~~

or:

~~~sh
#!/bin/sh
~~~

The shebang directs the OS to the interpreter used when executing the file directly, per platform support. It is not merely a comment when launched via the exec path.

### `/usr/bin/env bash` vs `/bin/bash`

- `#!/bin/bash` relies on a fixed interpreter path on the target host.
- `#!/usr/bin/env bash` invokes `env` at that path, which searches for `bash` via the passed `PATH`.
- `PATH`-based lookup aids portability across systems where Bash lives in different directories, yet **raises the trust requirement on `PATH`** because the chosen interpreter can vary.
- `/bin/sh` is usually a POSIX-like shell and is **not guaranteed to be Bash**.

### Do Not Mix Interpreter Syntax

A script using Bash arrays, `[[ ... ]]`, or process substitution must not be assumed runnable under `sh`. If a script requires Bash, target Bash explicitly and test against the target version and environment.

### Shebangs Do Not Grant Access Rights

A `#!/bin/bash` line does not grant execute permission on the file, override ACLs or `noexec` mounts, or grant root privileges.

## 9. `bad interpreter`, CRLF, and Executable Format

A script copied from Windows may contain CRLF line endings. If the shebang carries an unhandled carriage return, the interpreter path can be misread.

~~~text
#!/bin/bash\r\n
~~~

A Linux shell may report an error similar to:

~~~text
bad interpreter: No such file or directory
~~~

depending on the launcher and context.

### Diagnose Before Changing Permissions

- Does the file have a shebang? Does that interpreter path exist?
- Are there BOMs, CRLFs, or unexpected leading bytes?
- Is the chosen interpreter executable under OS/mount/ACL policy?
- Does the script target POSIX `sh` or require Bash?
- Is the file data or a binary built for another OS/CPU architecture?
- Did failure happen at exec time or after the interpreter started?

### Never Use `chmod 777`

Making files world-writable/executable fixes neither encoding nor bad interpreter paths, while opening new attack paths. Fix the file format and build/source-control line endings per policy.

## 10. Execute Rights Differ From Script Read Rights

Scenarios:

| File state | Direct invocation `./tool.sh` | Interpreter invocation `bash tool.sh` |
| --- | --- | --- |
| Readable, no execute bit | Usually refused for direct exec | Bash can read and execute under process privileges |
| Executable, not readable by user | Depends on OS/interpreter; script interpreters normally need read access | Fails to read with access denied |
| Executable + readable | Runs if shebang, mount, and policy allow | Runs if Bash can read it |
| Resides on `noexec` mount | Direct execution typically denied | Interpreter launched from another mount may still read as data, depending on policy |
| Blocked by policy/MAC | Typically blocked per rules | Reading may also be blocked |

This table is a **fault-identification model**, never instructions to bypass controls. Unix file modes do not govern the entirety of "code execution"; interpreters have their own behavior and the OS enforces additional policies.

### Note on Execute-Only Scripts Without Read Permission

Text scripts generally require the interpreter to **open and read** their contents, so adding only `x` is insufficient in many cases. Native binaries, by contrast, can follow different loader semantics. Apply least-privilege permissions suited to your distribution method rather than treating a bitmask as a universal recipe.

## 11. `noexec` Mounts Are Not a Code-Execution Sandbox

On Linux/Unix-like hosts, the `noexec` mount option typically blocks **direct execution** of files from the mounted filesystem. However, it does not automatically stop programs from:

- Opening/reading files as data.
- Interpreting script text through an already-running interpreter permitted to read the file.
- Loading/executing logic through other OS/policy mechanisms.
- Invoking executables stored on another filesystem.

### Why `noexec` Remains Useful

It narrows one class of direct-execution risks in directories not intended to hold executables. Combine it with filesystem permissions, MAC controls, process isolation, trusted interpreters, and application policies whenever the goal is **isolating untrusted code**.

### Read-Only Check on Linux Hosts

When tools and metadata-read permissions are available:

~~~bash
findmnt -T ./script.sh -o TARGET,OPTIONS
~~~

`findmnt` exists on many Linux distributions and is not portable to every Unix host. Inspecting mount options is diagnostic only; never remount filesystems with `exec` to fix an error without system-administrator approval.

## 12. Directory Permissions, `umask`, and Creating New Scripts

`umask` influences permissions assigned when **creating** new files/directories in POSIX-like environments.

~~~bash
umask
umask -S
~~~

Both forms **display** the shell's active mask (numeric or symbolic depending on utility). `umask` is not a utility for changing permissions on existing files.

### A Common Misconception

On Unix, when programs create regular files requesting the typical `0666` mode before applying `umask`, new files generally lack execute bits automatically. Authors must **explicitly** grant execute permission when a file is meant to be an executable script.

### Creation Defaults Also Depend On

- Parent directory default ACLs.
- File-creation mode requested by the application.
- Mount options and filesystem semantics.
- Directory ownership / SGID bits.
- Container, CI, or remote host policies.

Never rely solely on `umask` to prove secret files are readable only by the current user; pick secure file-creation APIs and inspect policy where appropriate.

## 13. Owner, Group, ACLs, and Effective Permissions

On Linux, `ls -l` shows only the base UNIX mode bits. Some filesystems and setups use **POSIX ACLs**, allowing specific permissions for named users/groups beyond `u/g/o` bits.

### Read-Only Checks

~~~bash
id
ls -ld -- .
ls -l -- ./script.sh
getfacl -- ./script.sh
~~~

`getfacl` is not available on every system or may vary in syntax; never treat "command not found" as proof a file has no ACLs.

### Why File Owner Does Not Decide Everything

- A process's effective UID/GID and supplementary groups can differ from the login name you see.
- An ACL mask can restrict effective permissions even when an individual ACL entry appears permissive.
- Parent directories enforce separate traverse checks.
- MAC systems like SELinux/AppArmor can deny access despite permissive mode bits.
- Files on NFS/SMB follow server-side permissions and identity mapping.

Never conclude "runs as the right user" solely from `whoami` in another terminal. Inspect the **actual script-executing process's** identity and active policies.

## 14. Symbolic and Numeric Modes: How to Read Them, Not Open Everything Up

Traditional mode examples:

| Mode | File permissions (`u/g/o`) | Typical meaning |
| --- | --- | --- |
| `0644` | owner read/write; group/others read | Data or non-directly-executed script file |
| `0755` | owner rwx; group/others rx | Standard executable when all users may read/run |
| `0700` | owner rwx only | Private script or directory for the owner |
| `0600` | owner read/write only | Config holding private data; not directly executable |
| `0777` | everyone rwx in mode bits | Usually **far too broad** and dangerous |

### How Does `chmod +x` Actually Behave?

`chmod +x filename` modifies modes, so run it **only when you own the file/are authorized and genuinely intend to grant execute rights**. On POSIX, symbolic `+x` without `u/g/o` can be filtered by `umask`, unlike `u+x` which explicitly targets owner bits.

In deployment documentation, state explicitly who may execute and who may write; never use `chmod 777` as a catch-all fix.

### Write Access Is More Dangerous Than Often Assumed

An executable inside a directory where untrusted users can rename/replace entries is unsafe even if the file itself currently shows `0755`. Parent-directory write rights and symlink/rename mechanics can allow **swapping the file** before a privileged principal runs it.

## 15. Why You Should Never Add `sudo` Merely for `Permission denied`

`sudo` switches execution identity/privileges according to granted policy; it is not a generic "permission repair" tool.

### Three Distinct Failures to Separate

1. **Script fails direct exec** due to missing `x` bit, `noexec` mount, or broken shebang.
2. **Script starts yet fails accessing resources** due to file/ACL/resource permissions.
3. **User is unauthorized for the admin task** per sudoers, OS privileges, or application policy.

Slapping `sudo` onto a command hides the true root cause, changes output file ownership, alters `HOME`/`PATH`/environment, and magnifies blast radius if the script has bugs or untrusted inputs.

### Least-Privilege Principles

- Elevate only **the specific operation requiring privilege**, not an entire pipeline unnecessarily.
- Permit only policy-approved commands and source-controlled scripts.
- Never rely on interactive passwords in CI as a hidden dependency.
- Avoid granting blanket sudo rights to a shell or arbitrary script just to mask a mode-bit error.

### Never Trust User-Controlled `PATH` Under Elevated Privileges

Elevated privileges plus a user-controlled `PATH` is a high-risk combination. For privileged commands, enforce policy-controlled executable paths and environments instead of letting the shell search blindly.

## 16. `PATH` and Script Paths: Lookup Errors Differ From Execute-Permission Errors

Common symptoms:

~~~text
mytool: command not found
./mytool: Permission denied
./mytool: No such file or directory
~~~

- `command not found` usually points to lookup, `PATH`, aliases/functions, and shell context.
- `Permission denied` can point to execute/traverse rights, mounts, ACLs, or policies.
- `No such file or directory` can mean a missing path, **or that the script's interpreter/dynamic loader is missing** even though the script file itself exists.

### Read-Only Diagnostic Template

~~~bash
printf 'shell=%s\n' "${SHELL-unknown}"
pwd
command -v mytool || true
ls -l -- ./mytool
~~~

Do not log full `PATH` or environment dumps if they expose sensitive internal paths or secrets unnecessarily. Gather evidence inside the **actual CI shell/process**, not a different developer laptop terminal.

## 17. Shebangs With `env` Make `PATH` Part of the Trust Boundary

When a script begins with:

~~~bash
#!/usr/bin/env bash
~~~

`env` locates `bash` via `PATH` per system behavior. If `PATH` contains a directory writable by untrusted users, the resolved executable may not be the intended interpreter.

### Convenience vs Security Trade-Off

- `env`-based shebangs improve portability across systems where Bash sits in different locations.
- Explicit absolute interpreter paths clarify provenance, provided the interpreter file itself exists and is secured on targets.
- Privileged scripts must never rely on arbitrary user-writable `PATH` entries to pick interpreters or helper tools.
- `PATH` in CI/containers often differs from login shells, so **verify tool provenance** explicitly when needed.

### Proper `PATH` Governance

- Initialize environments from trusted sources.
- Never place current directory or world-writable directories ahead of trusted system paths.
- Use explicit paths for sensitive executables.
- Verify signatures, hashes, and dependency provenance per deployment policy.
- Never inject unvalidated user input into executable names or `PATH`.

## 18. Git, Checkouts, and the Execute Bit

Git on Unix-like systems tracks an executable mode flag for regular files, typically shown as `100644` and `100755` in the index/tree.

### Why Does It Run Locally Yet Fail in CI as Non-Executable?

- Locally the developer ran `bash script.sh` instead of direct execution.
- The execute bit was never committed to the Git index.
- Checkout happened on a filesystem/OS that does not preserve POSIX mode bits as expected.
- CI mounted the workspace `noexec`, or uses different permissions/ownership.
- Checkout introduced CRLF line endings breaking the shebang interpreter path.
- Windows NTFS/CMD does not use Unix execute-bit semantics.

### Read-Only Checks in Your Repository

~~~bash
git ls-files --stage -- scripts/deploy.sh
git status --short
~~~

These commands apply only inside a valid Git repository and require no index modifications. Never "fix" this with `chmod -R 777 .`; check Git-tracked modes, target filesystem behavior, and true runtime permissions.

## 19. What Is a Restricted Shell?

A **restricted shell** is a shell mode designed to constrain certain actions a user can perform **through the shell interface**. For example, Bash provides restricted mode (`rbash` or corresponding launch options), and Unix systems offer other restricted shells/wrappers.

Typical aims include narrowing a service account's command interface, preventing `cwd`/`PATH` changes, presenting a fixed operational menu, or adding **defense in depth** alongside OS access controls.

### What Must Never Be Promised

A restricted shell by itself does not:

- Change UID/GID or lower the process's OS privileges.
- Create filesystem namespaces or restrict syscalls of arbitrary child processes.
- Block file access the kernel permits to that user account.
- Disable execution capabilities built into allowed external tools.
- Restrict alternate entry points such as SSH subsystems, schedulers, or APIs.
- Isolate untrusted code as a full security sandbox.

**A restricted shell is a shell-interface constraint, not a kernel security boundary.**

## 20. Restricted Bash: Typical Constraints

Bash restricted mode is documented in the Bash manual. When invoked in an enabling configuration, it can forbid operations such as:

| Shell action | Typical effect |
| --- | --- |
| `cd` changing working directory | Restricted |
| Modifying/unsetting `PATH` and certain key shell env variables | Restricted |
| Invoking commands containing `/` | Restricted |
| Output redirections `>`/`>>` and variants | Restricted |
| Setting/changing `SHELL`, `ENV`, `BASH_ENV` under specified cases | Restricted |
| Certain shell features disallowed in restricted mode | Fails with restriction error |

This is an overview model; **the exact restriction list depends on Bash version and invocation mode**. Never assume a command is blocked without checking the exact version's documentation.

### Conceptual Illustration

~~~text
restricted-shell> cd /tmp
restricted-shell: cd: restricted
~~~

This is illustrative output only, not an invitation to probe a real restricted account.

### Startup Files Are Also Inside the Trust Boundary

In certain startup sequences, initialization actions run before restricted mode enforces full restrictions. Consequently, **startup scripts/configs and write permissions** must be tightly locked down so untrusted users cannot alter files sourced by the launcher.

## 21. Restricted Mode Does Not Confine Child Programs

Distinguish clearly among:

- **Bash built-ins** denied inside the current shell.
- **External executables** permitted for launch by the shell.
- **Internal capabilities of those executables**, such as opening arbitrary files, spawning helper processes, loading plugins, or running hooks.
- **OS identity/permissions** still inherited by those executables.

For instance, a "file viewer" tool may possess features far beyond passive viewing. A bare command-name allowlist does not make that tool's real access rights "read-only."

### Stronger Design

- Enforce least privilege on OS identity and filesystem permissions.
- Keep binaries and startup files owned/controlled by trusted deployment.
- Keep `PATH` strictly to trusted directories, never user-writable.
- Expose a **minimal task-specific interface** rather than handing general-purpose interpreters to untrusted actors.
- Use OS confinement where needed: namespaces, MAC, seccomp, sandbox/container policies, application control.
- Add auditing, timeouts, quotas, and boundary verification tests.

## 22. A Restricted Login Shell Does Not Protect Every Entry Point

An account assigned a restricted login shell may still expose other entry points depending on host configuration:

- SSH remote commands and SSH subsystems.
- Scheduled jobs, daemons, and service managers.
- File-transfer endpoints.
- APIs or tools sharing the same credentials.
- Automation flows launching commands without invoking the login shell.

### Design Question

"Which entry point spawns processes and enforces policy?" matters far more than "is the login shell named `rbash`?" If an entry point bypasses the shell, shell-level restrictions never apply along that path.

### SSH Has Dedicated Controls

OpenSSH deployments can combine forced commands, SFTP-only modes, key restrictions, chroot (where appropriate), account controls, and OS permissions. No single mechanism replaces full threat modeling; inspect **transport, filesystem, process identity, and invoked tools together**.

## 23. `PATH` Inside a Restricted Shell Is Security-Sensitive

A restricted shell may block users from editing `PATH` after startup, yet if the **initial `PATH`** includes a user-writable directory, resolved commands may no longer be trusted binaries.

### Design Checks

- Was `PATH` initialized from a trusted source or inherited from the user?
- Who owns those directories and who can replace files inside them?
- Does `PATH` include current directory or relative entries?
- Can untrusted users edit startup files?
- Do allowed external commands invoke helper binaries or plugins via `PATH`?
- Does the account have entry points outside the restricted shell?

An executable marked `0755` inside an improperly writable directory is unsafe if others can replace its directory entry. **Provenance of the entire dependency chain** matters more than the leaf file's mode alone.

## 24. Blocked Redirections Do Not Equal Inability to Write Files

Bash restricted mode can block **certain shell redirection operators**, which is purely a shell-parser constraint distinct from OS file access.

~~~text
Restricted shell:
  certain redirect syntax operators may be rejected

External program:
  can still open files via its own I/O APIs
  if OS identity, ACLs, and confinement permit
~~~

If the requirement is **preventing users from writing files**, enforce OS permissions and sandboxing rather than merely forbidding `>` at the shell prompt.

### Automation Impact

When building a constrained command gateway, expose explicit I/O contracts: stdin/stdout/stderr, typed command arguments, allowed resource IDs, logging, rate limits, and error contracts. Never ban random shell syntax and call the interface secure.

## 25. Windows: "Allowed to Run a Script" Spans Multiple Mechanisms

Windows does not use a single Unix execute bit across `.ps1`, `.cmd`, `.bat`, and `.exe`. When running a script, distinguish:

| Layer | Examples | What it governs |
| --- | --- | --- |
| **NTFS/SMB ACL** | Read & Execute / Write permissions | Whether process/user can open, read, write, execute a resource per Windows security |
| **Command interpreter** | CMD, PowerShell, Windows Script Host | Syntax and execution behavior per file type |
| **PowerShell ExecutionPolicy** | Restricted, RemoteSigned, AllSigned | Conditions PowerShell applies to loading scripts/config files on Windows |
| **App Control** | WDAC / App Control for Business, AppLocker | Rules governing apps/scripts by trust/publisher/path/hash and OS integration |
| **Mark-of-the-Web** | `Zone.Identifier` metadata | Download-origin marker influencing certain policies/SmartScreen/workflows |
| **Process token/elevation** | Standard user, Administrator, UAC | Privileges and resources available to the process |
| **Shell language mode** | FullLanguage, ConstrainedLanguage | Language/runtime capabilities permitted inside PowerShell |

**Never conflate** `running scripts is disabled on this system` with NTFS `Access denied`. Those messages come from **two completely different defense layers**.

## 26. What Is PowerShell `ExecutionPolicy`?

`ExecutionPolicy` configures how PowerShell decides whether to load scripts and certain configuration files based on platform, origin/signature, and policy scope.

Common policy values:

| Policy | General meaning |
| --- | --- |
| `Restricted` | Blocks loading script files; interactive commands may still run per context |
| `AllSigned` | Requires covered scripts to carry a trusted publisher signature per policy rules |
| `RemoteSigned` | Scripts tagged as originating from Internet/untrusted remote zones generally need a trusted signature; local scripts follow different rules |
| `Unrestricted` | Fewer blocks, though remote-origin scripts can trigger warnings/prompts |
| `Bypass` | Suppresses corresponding policy-engine blocks/warnings |
| `Undefined` | No policy defined in that specific scope |

### Not a Security Boundary

Microsoft documents PowerShell `ExecutionPolicy` as a safety belt helping users avoid accidentally running untrusted scripts, **not a security boundary against actors intentionally running code**. Never cite `Restricted` or `AllSigned` as proof a Windows host prevents arbitrary code execution.

### Caution Against "Just Change Policy to Run It"

Do not flip a host to `Unrestricted` or `Bypass` merely to make a script run. Identify origin, signing requirements, administrator/GPO rules, and organizationally approved deployment channels. If Group Policy enforces a setting, treat it as deliberate governance rather than a "PowerShell bug" to circumvent.

## 27. PowerShell `ExecutionPolicy` Scopes and Precedence

Typical scopes on Windows PowerShell / PowerShell:

1. `MachinePolicy` — machine-level policy via Group Policy.
2. `UserPolicy` — user-level policy via Group Policy.
3. `Process` — policy for the current process session.
4. `CurrentUser` — policy for the current user.
5. `LocalMachine` — local machine policy.

Scopes follow **engine precedence**; Group Policy scopes normally override user/process settings.

### Read Configuration Without Editing

~~~powershell
Get-ExecutionPolicy
Get-ExecutionPolicy -List
$PSVersionTable.PSVersion
~~~

- `Get-ExecutionPolicy` without `-List` reports the effective policy.
- `-List` displays every scope and its value.
- `$PSVersionTable` identifies the PowerShell version for checking documentation.

### Never Infer From a Single Scope

If `CurrentUser` shows `RemoteSigned` while `MachinePolicy` sets `AllSigned`, effective policy reflects the higher-precedence scope. Reading just one line leads to bad remediation.

### On Linux/macOS

PowerShell 7+ on non-Windows platforms implements/handles `ExecutionPolicy` differently than Windows and generally does not enforce script blocks the same way. Distinguish the PowerShell **language** across OSes from Windows Group Policy. Never copy Windows policy assumptions blindly to Linux `pwsh`.

## 28. `RemoteSigned`, Downloads, and Mark-of-the-Web

On Windows, files downloaded from the Internet often carry **Mark-of-the-Web (MotW)** metadata associated with Windows Zone information. On NTFS, this is commonly stored in a `Zone.Identifier` alternate data stream.

### Why Can Two Files With Identical Contents Behave Differently?

- One file was created directly on the local machine.
- The other was downloaded from the Internet and carries a zone marker.
- An archive extraction tool either preserved or dropped MotW per its behavior.
- A file sits on a share/network drive with distinct zone mapping.
- PowerShell `RemoteSigned` reacts differently depending on detected origin.

### Read-Only Metadata Check When Permitted

~~~powershell
Get-Item -LiteralPath '.\setup.ps1' -Stream * -ErrorAction SilentlyContinue
~~~

`-Stream` applies to the Windows FileSystem provider on volumes supporting ADS; it does not behave identically across all providers/filesystems/OSes. Absence of a stream does not prove a file is trustworthy.

### Fix via Provenance, Not by Stripping Origin Markers

To deploy a script blocked by origin policy: verify source, publisher, integrity, signature, and organizational policy, then ship through an approved distribution channel. **Do not reflexively strip MotW or weaken `ExecutionPolicy`**, which erases valuable safety signals.

## 29. Script Signatures, Publisher Trust, and Limits

Under policies like `AllSigned`, an Authenticode signature can be required for PowerShell to load a script. However:

- Being signed **does not guarantee benign contents**.
- A signature holds value only if chain, publisher trust, revocation, and integrity checks pass per policy.
- Editing a file after signing invalidates signature verification.
- A validly signed script still executes with **the process's OS privileges**, not automatically Admin rights.
- Signing does not prevent a script from reading resources already accessible to the user.

### Read-Only Signature Check

~~~powershell
Get-AuthenticodeSignature -LiteralPath '.\setup.ps1'
~~~

Parameters and details vary by version and file type; inspect `Status`, signer, organizational policy, and trust stores. Never trust a publisher display name alone when chain/integrity verification failed.

### Sound Release Pipeline

Reviewed source → build artifact/hash → sign via managed keys → distribute via trusted channel → enforce endpoint policy → log/audit. If a signing key is compromised, execute incident response and key rotation/revocation per policy.

## 30. `ExecutionPolicy` Is Not AppLocker/WDAC

Windows provides application-control frameworks capable of enforcing rules on binaries and supported script types through deep OS/engine integration.

### Example Scope

- **AppLocker** enforces rules by publisher/path/hash with audit or enforce modes depending on Windows edition, policy, and file type.
- **Windows Defender Application Control / App Control for Business (WDAC)** enforces code-integrity policies governing trusted software.
- **PowerShell `ConstrainedLanguageMode`** can be engaged automatically for untrusted scripts under enforced system-wide application control policies, depending on version and configuration.

### Never Turn Labels Into Guarantees

A deployed policy running in **Audit** mode is not enforcement. Restricting one file type does not mean every interpreter, plugin, script, process, and child action is equally confined. Evaluate **coverage, identities, trust rules, event logs, and policy rollout**.

**Real security boundaries come from tested, enforced OS/app-control policies**, not interactive shell preferences alone.

## 31. PowerShell Constrained Language Mode: Constrains Language Features, Not Access Tokens

PowerShell defines multiple language modes: `FullLanguage` exposes full capabilities, whereas `ConstrainedLanguage` restricts certain language operations to curb arbitrary execution via language APIs.

### Read-Only Observation

~~~powershell
$ExecutionContext.SessionState.LanguageMode
~~~

Output may read `FullLanguage`, `ConstrainedLanguage`, or another mode. This reports **the current session's** configured mode; it does not prove the entire host enforces application control.

### Concepts to Keep Distinct

- Language mode: PowerShell language capabilities exposed by the engine.
- ExecutionPolicy: script-loading conditions by scope, signature, and origin.
- Windows access token/ACL: OS resources the process can access.
- App control / system policy: which code/apps may run, and when constrained mode is enforced.
- Constrained endpoint / JEA: curated cmdlet/role interface exposed over a remote management endpoint.

### Never Treat Self-Set Session Mode as a Sandbox

A session manually switching itself to `ConstrainedLanguage` is not a security boundary against an untrusted actor if alternate entry points run code under the same rights. Resource protection requires system-enforced policy, least privilege, and endpoint controls.

## 32. JEA: Constrained Admin Endpoints Differ From Restricted Shells

**Just Enough Administration (JEA)** in PowerShell is an endpoint-management architecture allowing administrators to expose specific roles and cmdlets inside controlled remote sessions.

### Concept

Instead of handing users a full privileged shell:

~~~text
User -> constrained administration endpoint
         -> allowlisted commands / approved parameters
         -> execution under controlled identity
         -> logging and audit policy
~~~

### Why It Differs From Changing `ExecutionPolicy`

`ExecutionPolicy` does not construct role-based command APIs; JEA governs **exactly which commands, parameters, and tasks users may invoke** through a configured endpoint.

### Deployment Requirements

- Endpoint configurations must be admin-managed and tested.
- Expose only strictly required commands and parameters.
- Avoid exposing general-purpose interpreter tools unnecessarily.
- Know what runs under virtual/run-as identities and resulting OS rights.
- Enforce logging, auditing, credential isolation, and incident response.
- Never assume JEA suffices if other host entry points remain uncontrolled.

## 33. Windows ACLs, UAC, and "Run as Administrator"

On Windows, NTFS ACLs and access tokens govern process resource access. UAC and elevation can grant administrative tokens/privileges to an elevated process.

### When a Script Runs Yet Reports Access Denied

A `.ps1` script may be allowed by PowerShell yet fail inside when trying to write to `C:\Program Files` or edit service settings. That is a **resource permission** error, not necessarily `ExecutionPolicy`.

Conversely, a file readable and runnable at the OS ACL layer can still be blocked by PowerShell policy or WDAC.

### Principles

- Never turn on "Run as administrator" for every script just for convenience.
- Identify the exact resource needing elevated rights and delegate only that operation.
- Never feed untrusted scripts or untrusted arguments into an elevated interpreter.
- Inspect file ACLs and inherited permissions before modifying anything.
- Never grant `Everyone:FullControl` on an executable or config folder merely to clear an error.

### Script Privileges Are Not Inherited From Folder Names

A `setup.ps1` file gains no Admin rights merely by sitting in a folder named `Admin`. Process privileges come from the launcher's token and policy.

## 34. CMD and Batch Files Do Not Use PowerShell `ExecutionPolicy`

Windows CMD executes `.cmd`/`.bat` under `cmd.exe` semantics; PowerShell `.ps1` runs through the PowerShell engine. PowerShell `ExecutionPolicy` does not automatically apply identical restrictions to every CMD batch file.

### Illustration

~~~bat
@echo off
echo Hello from CMD
~~~

This is a **batch script**. Whether it runs depends on Windows ACLs, application-control policies, and executor identity.

### Command Lookup

CMD consults `PATHEXT` and searches `.COM`, `.EXE`, `.BAT`, `.CMD` per its own rules. PowerShell follows its own command precedence across aliases, functions, cmdlets, and native commands. Thus typing `setup` can resolve to different command types.

### Avoid Syntax Confusion

- Bash: `./script.sh` or `bash script.sh`.
- PowerShell: `.\script.ps1` in the current directory when permitted by policy.
- CMD: `script.cmd` or its explicit path.

Syntax differences are never a reason to weaken OS permissions or bypass policy.

## 35. WSL and Windows Scripts Use Two Separate Protection Layers

WSL runs Linux distributions and Linux processes under POSIX file modes and process semantics. When a WSL Linux process accesses Windows-mounted filesystems, permissions, casing, and mount semantics reflect DrvFs/NTFS/WSL configuration.

### Common Misunderstandings

- `chmod +x` inside WSL/Linux paths does not change Windows PowerShell `ExecutionPolicy`.
- Windows `.ps1` policy does not govern all Bash `.sh` scripts executed inside the Linux runtime.
- NTFS ACLs and Linux mode mappings under `/mnt/c` differ from native `ext4` inside the WSL distro.
- Launching a Windows executable from WSL still passes through Windows process-creation and security policies.
- Linux `sudo` inside WSL does not elevate to Windows Administrator.

### Accurate Diagnosis

Identify whether the **actual running process** is a Linux ELF/script interpreter, Windows PowerShell, a native Windows executable, or a launcher. Apply the right runtime's permission/policy rules rather than throwing unrelated permission commands at the problem.

## 36. Containers: Root Inside a Container Is Not Automatically Host Root

Containers run processes with partial isolation built from namespaces, cgroups, filesystem mounts, and runtime policies.

### Code-Execution Controls

- Container user identity, plus rootless/user namespaces where configured.
- Bounded Linux capabilities instead of full root powers.
- Read-only root filesystems and tightly scoped writable mounts.
- Seccomp syscall filters.
- AppArmor/SELinux labels/profiles.
- `no-new-privileges` and appropriate security options.
- Network/resource isolation, PID limits/timeouts, and image provenance.

### Do Not Confuse Containers With Restricted Shells

Container isolation operates at runtime/kernel boundaries, yet **real safety depends on configuration**. Privileged containers, sensitive host mounts, broad network/secret access, or runtime flaws can collapse the threat model.

### Dockerfile `USER` Does Not Guarantee Runtime Identity

An image may specify a default user, yet orchestrators/runtimes can override it via policy. Always verify effective user and security context **on the running process**, not only by reading the Dockerfile.

## 37. Chroot, Namespaces, MAC, and Sandboxes Have Different Boundaries

| Mechanism | Primary aim | What not to assume |
| --- | --- | --- |
| `chroot` | Alters process's filesystem root view per OS support | Does not isolate kernel, network, UIDs, or privileged processes |
| Mount/user/PID namespaces | Isolates specific namespace resources | Does not restrict all syscalls or data flows automatically |
| Linux seccomp | Filters allowed syscalls by policy | Does not enforce path-level data ACLs/MAC |
| SELinux/AppArmor | Mandatory access control on processes/resources | Does not fix shell quoting or script logic bugs |
| Cgroups/quotas | Caps CPU/memory/PID resources | Does not govern individual file access allow/deny |
| Windows App Control / WDAC | Enforces trusted-code execution rules | Not a complete filesystem sandbox |
| Restricted Bash | Constrains selected shell UI features | Not user or process isolation |

### Layered Design

When running **untrusted plugins or scripts**, build a dedicated boundary: low-privilege OS identity, strictly necessary mounts, process/network limits, resource quotas, monitoring/auditing, and revocation. Never deploy `rbash` or `noexec` as a standalone solution.

## 38. SSH Forced Commands and Restricted Accounts

When partners need only a single remote operation, granting a full interactive shell is usually inappropriate.

~~~text
SSH authentication -> forced command / specialized service
                   -> validated operation + arguments
                   -> least-privilege OS identity
                   -> confined resources + audit
~~~

OpenSSH supports `ForceCommand`, key restrictions, SFTP-only workflows, chroot (where appropriate), and account controls. Actual safety depends on how the command handles inputs, environment, shell quoting, filesystem permissions, and overall host policy.

### Questions to Verify

- Are interactive shells and arbitrary remote commands disabled?
- By what schema are client-supplied arguments validated?
- Can the external command spawn helper processes or plugins?
- Is the process identity genuinely resource-constrained?
- Who manages SSH keys, authorized commands, and audit logs?
- If the command fails or disconnects, are cleanup and auditing reliable?

"Uses SSH keys" or "has a forced command" is insufficient proof that an account cannot act outside business scope.

## 39. Separate Who Can Publish Scripts From Who Can Run Scripts

Any critical deployment script demands two separate questions:

1. **Who can modify/publish** the code?
2. **Who can invoke** it, under what identity and resources?

~~~mermaid
flowchart LR
    A["Developer source"] --> B["Review + CI"]
    B --> C["Signed or pinned artifact"]
    C --> D["Deployment service account"]
    D --> E["Approved runtime"]
    E --> F["Minimal permitted resources"]
~~~

A service account may be authorized to run an approved artifact while remaining **unable to modify that artifact**. If scripts sit in a user-writable directory, earlier reviews and signatures can be bypassed through file replacement.

### Control the Full Chain

- Source reviews and branch protections.
- Build runners and dependencies.
- Artifact integrity, signatures, and provenance.
- Ownership/ACLs on scripts and parent directories.
- `PATH` and interpreter/tool resolution.
- Secret management and runtime identity.
- Auditing, rollbacks, and incident response.

## 40. CI Runners: Execution Permissions Must Match the Execution Context

| Symptom | Likely cause | Evidence |
| --- | --- | --- |
| `./scripts/test.sh: Permission denied` | Mode/ACL/parent directory/mount | `ls -l`, Git index, mount info |
| `script not found` | Wrong cwd/path or missing interpreter | `pwd`, shebang, file type |
| `bash script.sh` works yet `./script.sh` fails | Exec-vs-read boundary | Mode bits and policy |
| Script runs yet fails writing report | Output path/identity/ACL | Runner user and output folder |
| PowerShell `running scripts is disabled` | ExecutionPolicy | `Get-ExecutionPolicy -List` |
| System blocks executable/script | WDAC/AppLocker/system rules | Admin policy/event logs |
| Tool works locally, missing in CI | `PATH`/image/version difference | Exact resolved command |
| Runs wrong binary | `PATH` provenance | Which executable actually resolved |
| Command hangs waiting for password in CI | Interactive auth expected | Non-interactive auth policy |

CI typically lacks interactive profiles, a TTY, or developer-laptop admin rights. **Fix the build/deploy contract** rather than opening permissions wide, printing secrets, or forcing interactive prompts.

## 41. Exit Status 126 and 127 Are Only Hints

Many POSIX-like shells return:

- `127` when a **command is not found**.
- `126` when a command is found yet **cannot be invoked** per shell definitions.

However, programs can also **explicitly exit** with those numbers; messages/edge cases differ across OSes, and pipelines can mask a failing command's status.

### Accurate Diagnostic Workflow

1. Capture stderr messages alongside numeric status.
2. Record command name/path and cwd.
3. Check OS/shell, interpreter, and file format.
4. Check file modes, parent directories, ACLs, and mounts.
5. Verify process identity and system policies.
6. Separate exec-time failures from runtime resource-access errors.
7. Propagate true exit status back to the CI runner.

### Bash Capture Compatible With `set -e`

~~~bash
if ./scripts/check.sh; then
    printf 'check succeeded\n'
else
    code=$?
    printf 'check failed: status=%s\n' "$code" >&2
    exit "$code"
fi
~~~

Use this only when the script is valid, trusted, and authorized to run. Never conclude from status 126 that the root cause must be a missing `x` bit.

## 42. Diagnostic Logging Without Leaking Secrets

Never debug CI by blindly dumping `env | sort` or turning on `set -x` when jobs carry tokens/credentials.

### Minimal Checks in Bash

~~~bash
printf 'cwd: '
pwd

if [[ -e ./scripts/check.sh ]]; then
    printf 'script exists\n'
else
    printf 'script missing\n'
fi

if [[ -x ./scripts/check.sh ]]; then
    printf 'shell x-test: yes\n'
else
    printf 'shell x-test: no\n'
fi
~~~

`[[ -x ]]` reflects execute test status at check time; it **does not guarantee successful execution** due to shebangs, loaders, policies, mounts, and races.

### Minimal Checks in PowerShell

~~~powershell
Get-ExecutionPolicy -List
$ExecutionContext.SessionState.LanguageMode
Get-Item -LiteralPath '.\setup.ps1' -ErrorAction SilentlyContinue
~~~

Never print full `$env:*`, raw secrets, or secret file contents. Keep diagnostic logs scoped, permission-restricted, and subject to retention limits.

## 43. Bulk Permission Changes Can Break Your Security Posture

"Adding the execute bit to everything in the repository" can mark data and configuration files as executable or create unintended Git index diffs.

### Proper Remediation

- Modify **only the exact file** identified as an executable script.
- If scripts ship in a package or image, fix file modes in the **build/deploy recipe**.
- For multi-file updates, build an explicit manifest/allowlist and review it first.
- Never run `chmod 777` across a tree merely so an app can write logs.
- Never loosen source-tree permissions when the real issue sits in an output directory.
- For shared directories, design owner/group/ACLs and default ACLs per policy.

### Differences on Windows

Git Bash/WSL `chmod` on NTFS can act as compatibility mapping rather than replacing Windows ACL management. Use organization-approved Windows ACL tools and processes instead of blindly copying POSIX `chmod` habits.

## 44. Bash Lab: Reading a File vs Direct Execution

This lab operates solely inside **a freshly created temporary directory** without touching anyone else's files. Run only on authorized Unix-like hosts; if the temp filesystem uses `noexec` or stricter policies, results may differ.

~~~bash
#!/usr/bin/env bash
set -eu

lab_dir=$(mktemp -d) || exit 1
cleanup() {
    rm -f -- "$lab_dir/hello.sh"
    rmdir -- "$lab_dir"
}
trap cleanup EXIT

printf '#!/usr/bin/env bash\nprintf "lab OK\\n"\n' > "$lab_dir/hello.sh"
chmod u=rw,go= "$lab_dir/hello.sh"

printf 'Step 1: interpreter reads script\n'
bash "$lab_dir/hello.sh"

chmod u+x "$lab_dir/hello.sh"
printf 'Step 2: direct execution of trusted lab script\n'
"$lab_dir/hello.sh"
~~~

### Observations

- The learner-created lab file initially grants owner read/write with no execute bit.
- Bash can read the file as a script when read access holds.
- Direct launch additionally depends on execute mode, interpreter, mounts, and policy.
- Cleanup removes strictly **the lab file and directory**, using neither `sudo` nor recursive `chmod`.

**Limits:** `mktemp`/`chmod` behavior depends on OS, mounts, and ACLs. Never use production scripts or shared directories as test fixtures.

## 45. Read-Only Repository Inspection

When authorized to inspect a working repository:

~~~bash
printf 'cwd: '
pwd
id
ls -l -- ./scripts/check.sh
git ls-files --stage -- scripts/check.sh
~~~

### Questions to Answer

- Are exact path and letter casing correct?
- Is the script tracked in the Git index?
- What executable mode does the Git index record?
- Did the checkout filesystem preserve modes as expected?
- Does the user have directory traverse plus script read/exec rights?
- Does the shebang point to the right interpreter?
- Does the filesystem enforce `noexec`, ACLs, or MAC restrictions?
- Do CI shell, runner, and cwd differ from local?

`git` commands operate only inside a repo; missing commands or files are also evidence. **Do not change modes before identifying the cause.**

## 46. Read-Only PowerShell Lab

On Windows PowerShell or an authorized PowerShell session:

~~~powershell
Write-Output 'PowerShell version:'
$PSVersionTable.PSVersion

Write-Output 'Effective ExecutionPolicy:'
Get-ExecutionPolicy

Write-Output 'Policy scopes:'
Get-ExecutionPolicy -List

Write-Output 'Language mode:'
$ExecutionContext.SessionState.LanguageMode
~~~

This snippet neither calls `Set-ExecutionPolicy`, clears MotW, nor modifies Group Policy or trust stores.

### Interpretation

- If `MachinePolicy`/`UserPolicy` appear, check corresponding administrative policy.
- Having one scope `Undefined` does not mean effective policy is `Undefined`.
- Language mode describes the current session only, not host-wide WDAC enforcement.
- On Linux/macOS, PowerShell `ExecutionPolicy` differs from Windows.
- If the real failure is ACL/resource access, changing `ExecutionPolicy` fixes nothing.

## 47. Scenario A: Script Lacks Execute Bit Yet Bash Can Read It

**Symptom:** `./test.sh` reports `Permission denied`, while `bash test.sh` runs if the file is readable.

**Mechanism:** Direct exec and interpreter file-reading are **two separate paths**. File mode `x` does not prevent every way of interpreting script text.

**Remediation:** If the project intends direct launch, fix the mode in Git/build recipes and grant appropriate owner/group execute rights per policy. If the organization intentionally forbids executing the script, never treat manual interpreter invocation as an acceptable bypass.

## 48. Scenario B: Execute Bit Is Set Yet `Permission denied` Persists

**Hypotheses:** Missing parent-directory traverse rights, ACLs, `noexec` mount, MAC, identity mismatch, blocked interpreter, or filesystem-specific behavior.

**Diagnosis:** Check exact path, OS shell/loader, parent permissions, mounts, interpreter, effective user, and security audit logs where authorized.

**Do not:** Run `sudo` or `chmod 777` "just to see if it clears the error." That creates side effects, alters ownership, and breaks trust boundaries.

## 49. Scenario C: PowerShell Policy Blocks `setup.ps1`

**Symptom:** `.\setup.ps1` triggers an execution-policy restriction message, even though the file exists and is readable.

**Inspection:** Check `Get-ExecutionPolicy -List`, platform/version, origin zone/MotW, and Authenticode signature per policy.

**Controlled fix:** Verify publisher/source, deploy/sign the script per policy, or ask admins for an approved execution path. Do not relax the machine to `Unrestricted`/`Bypass` or strip provenance markers out of habit.

## 50. Scenario D: User Confined by `rbash` Still Retains Excessive Power

**Context:** An operator account uses a restricted shell, yet is allowed to invoke a general-purpose tool capable of opening arbitrary files, loading extensions, or spawning child processes.

**Problem:** Shell restrictions bind only that shell interpreter; external tools retain the account's OS privileges, so a command-name allowlist cannot guarantee resource confinement.

**Redesign:** Provide purpose-built tools with explicit operation allowlists, low-privilege OS identity, read-only mounts where feasible, trusted binary directories, network/resource controls, and logging. Test all entry points, not only interactive sessions.

## 51. Scenario E: Windows `.cmd` Runs While PowerShell `.ps1` Is Blocked

**Explanation:** `.cmd` runs through CMD; `.ps1` is governed by the PowerShell engine, and `ExecutionPolicy` is not a universal application-control barrier for every script format.

**Do not conclude:** "The machine has no security controls" or "ExecutionPolicy is broken." Inspect Windows ACLs, AppLocker/WDAC, signer/trust rules, and process tokens per executable/script format.

## 52. Scenario F: CI Runner "Lacks Permissions" Though Local Admin Worked

**Symptom:** The script writes to a system directory; elevated developer machines succeed while standard-user CI containers fail.

**Root cause:** Different runner identity and resource scope. Setting the script's execute bit does not grant write access to the target resource.

**Fix:** Write to a job-owned output directory or split out an approved minimal privileged deployment step. Keep low-privilege build/test separate from controlled deployment rather than running entire CI jobs as Admin/root.

## 53. Practice Exercises With Solutions

These exercises use only simulated data, read-only commands, or the learner's temporary lab. Never alter system directory permissions, relax PowerShell policies, use sudo/admin to test bypasses, or execute untrusted files or remote commands. Where behavior depends on the OS, specify Bash/Linux, PowerShell/Windows, or CI runner clearly.

### Exercise 1 — `r/w/x` Permissions

**Question:** For a POSIX regular file, what do `r`, `w`, and `x` generally mean?

**Answer:** `r` reads, `w` writes/modifies, `x` permits direct execution when OS/interpreter/policy conditions are also satisfied. Never equate `x` with root privilege.

### Exercise 2 — Directory `x` Bit

**Question:** A parent directory denies traverse to a user, while the script inside has mode `0755`. Will direct execution necessarily succeed?

**Answer:** No. The process must traverse all parent directories and satisfy file, mount, and policy checks.

### Exercise 3 — Mode `0644`

**Question:** Which rights does `0644` typically represent?

**Answer:** Owner read/write, group/others read. No execute bit appears in any of the three mode groups.

### Exercise 4 — Mode `0700`

**Question:** Which traditional rights does `0700` grant on a regular file/directory?

**Answer:** Owner `rwx`, with no mode-bit access for group or others. ACLs, root privileges, and filesystem policies can still affect real access.

### Exercise 5 — Missing Execute Bit

**Scenario:** `./hello.sh` returns Permission denied while `bash hello.sh` can read the script.

**Answer:** Direct execution and interpreter reading follow different paths. Inspect modes, ACLs, mounts, and shebangs; never use an interpreter to bypass organizational script-execution bans.

### Exercise 6 — `source` vs `bash`

**Question:** Can `source ./setup.sh` change `PATH` or `cwd` in the current shell?

**Answer:** Yes. `source` runs inside the current shell instead of spawning a new shell process like `bash setup.sh`. Source only trusted files.

### Exercise 7 — Shebangs

**Question:** How does `#!/usr/bin/env bash` select an interpreter?

**Answer:** Kernel/launch handling runs `/usr/bin/env`, which resolves `bash` using the provided `PATH`. Interpreter provenance must be controlled.

### Exercise 8 — POSIX `sh` vs Bash

**Scenario:** A script uses Bash arrays under shebang `#!/bin/sh`. Is it portable?

**Answer:** Not guaranteed. `/bin/sh` is not always Bash; stick to POSIX syntax or target Bash intentionally.

### Exercise 9 — CRLF

**Scenario:** A Linux script with a shebang reports `bad interpreter` after checkout from Windows.

**Answer:** Check raw bytes/CRLF, interpreter path, BOM, and file encoding before changing permissions.

### Exercise 10 — `umask`

**Question:** Does `umask` automatically modify permissions of existing files?

**Answer:** No. It affects permissions at **creation** time alongside requested creation modes and relevant ACLs/policies.

### Exercise 11 — ACLs

**Question:** `ls -l` shows mode bits; is that enough to establish a user's effective rights on Linux?

**Answer:** No. Account for identity/groups, ACL masks, parent traversal, filesystem/mounts, and MAC policies. `getfacl` helps where supported.

### Exercise 12 — `sudo`

**Scenario:** A script fails to open `./config.json` in cwd. Should you add `sudo` right away?

**Answer:** No. Verify the exact path, file permissions, and cause; `sudo` changes identity/privileges and risks side effects rather than serving as a generic fix.

### Exercise 13 — `noexec`

**Question:** Is a `noexec` mount a sandbox blocking every form of code interpretation?

**Answer:** No. It primarily blocks direct execution from that mount; interpreters reading files and OS resource access still need separate controls.

### Exercise 14 — Git Executable Mode

**Prompt:** Pick a read-only command to view the Git index mode of `scripts/deploy.sh`.

**Answer:**

~~~bash
git ls-files --stage -- scripts/deploy.sh
~~~

Git index metadata does not replace OS permissions or mount policies.

### Exercise 15 — Status 126/127

**Question:** When do POSIX-like shells typically emit 126 and 127?

**Answer:** 126 when a command is found yet cannot be invoked; 127 when a command is not found. Both are hints, as applications may also exit with those numbers.

### Exercise 16 — Runtime File Access

**Scenario:** A script starts successfully yet fails to write to its log directory.

**Answer:** This points to runtime resource permissions, not a missing execute bit on the script.

### Exercise 17 — Command Provenance

**Question:** Why is placing a user-writable directory first in `PATH` dangerous for privileged scripts?

**Answer:** Resolved commands, interpreters, or helpers can be swapped by an untrusted user. Enforce trusted paths, ownership, and dependency provenance.

### Exercise 18 — File Replacement Rights

**Question:** Does mode `0755` on a binary inside a user-writable parent directory guarantee it cannot be replaced?

**Answer:** No. The directory entry can be renamed/replaced depending on permissions and policy. Protect parent directories.

### Exercise 19 — User Identity

**Question:** Does `whoami` on a developer laptop prove CI processes run as that same user?

**Answer:** No. Always observe the actual process identity inside the runner/container.

### Exercise 20 — Least Privilege

**Prompt:** A build job only needs to read source and write workspace output. Should the whole job run as root?

**Answer:** No. Use a standard user with workspace permissions; split privileged deployment into a separate approved step when needed.

### Exercise 21 — Restricted Bash

**Question:** Does `rbash` change UID/GID or apply a syscall sandbox to all child processes?

**Answer:** No. It limits certain shell features; actual privileges still depend on OS identity and confinement mechanisms.

### Exercise 22 — `cd` in Restricted Bash

**Question:** `cd` may be denied in restricted Bash. Does that mean external programs cannot open files in other directories?

**Answer:** No. Denying shell `cd` differs from denying OS file access via absolute paths or APIs.

### Exercise 23 — Redirections

**Question:** Does blocking `> file` in the shell stop external tools from writing files?

**Answer:** No. External tools use OS file I/O APIs constrained by OS permissions/MAC/sandboxes, not shell parser rules alone.

### Exercise 24 — Restricted SSH Account

**Scenario:** An account sets login shell `rbash`, yet SSH enables another subsystem. Can the entire account be considered locked down across all entry points?

**Answer:** No. Audit every transport/entry point, forced commands, key policies, OS identity, and filesystem confinement.

### Exercise 25 — `ExecutionPolicy`

**Question:** Is PowerShell `ExecutionPolicy=Restricted` a kernel code-execution sandbox?

**Answer:** No. It helps prevent accidental script execution per policy; it is not a security boundary against intentional execution.

### Exercise 26 — Policy Scopes

**Prompt:** Read-only PowerShell command to list all `ExecutionPolicy` scopes.

**Answer:**

~~~powershell
Get-ExecutionPolicy -List
~~~

Effective policy follows scope precedence and Group Policy.

### Exercise 27 — `MachinePolicy`

**Scenario:** `MachinePolicy` is pushed by Group Policy, while a local scope shows another value. How should you respond?

**Answer:** Inspect effective policy/precedence and consult administrators if deployment legitimately needs changes. Never relax another scope and assume compliance.

### Exercise 28 — `RemoteSigned`

**Question:** Two scripts have identical contents, yet one carries Mark-of-the-Web. Why can PowerShell handle them differently?

**Answer:** Origin/zone metadata affects policies like `RemoteSigned`. Verify provenance, signing, and platform rules.

### Exercise 29 — Script Signatures

**Question:** Does a valid Authenticode signature prove a file is safe and runs with Admin privileges?

**Answer:** No. Signatures attest integrity/publisher trust; they neither verify logic safety nor elevate OS privileges.

### Exercise 30 — Signature Inspection Command

**Prompt:** Choose the PowerShell command to inspect signature status on an authorized file.

**Answer:**

~~~powershell
Get-AuthenticodeSignature -LiteralPath '.\setup.ps1'
~~~

Evaluate certificate chain, trust, and policy rather than publisher display names alone.

### Exercise 31 — AppLocker/WDAC

**Question:** Is `ExecutionPolicy` equivalent to AppLocker/WDAC?

**Answer:** No. Application control enforces distinct trust/integrity rules; verify rule coverage, Audit vs Enforce mode, and engine integration.

### Exercise 32 — Constrained Language Mode

**Prompt:** Inspect the active PowerShell session's language mode.

**Answer:**

~~~powershell
$ExecutionContext.SessionState.LanguageMode
~~~

Never treat this output as proof of host-wide enforced application control.

### Exercise 33 — JEA

**Question:** How does JEA solve a different problem than `ExecutionPolicy`?

**Answer:** JEA builds role- and command-constrained remote admin endpoints; `ExecutionPolicy` mainly governs conditions for running script files in PowerShell.

### Exercise 34 — CMD Batch

**Scenario:** `.ps1` scripts are blocked by `ExecutionPolicy`, yet `.cmd` still runs. Is that a contradiction?

**Answer:** No. CMD and PowerShell are separate interpreters; app control and ACLs can also apply separate rules per file type.

### Exercise 35 — Windows UAC

**Question:** Does placing a file in a folder named "Admin" automatically run it with an elevated token?

**Answer:** No. Process tokens/elevation depend on launcher and OS policies; folder names grant no privileges.

### Exercise 36 — WSL

**Question:** Does `chmod +x` on a Linux script in WSL change Windows PowerShell `ExecutionPolicy`?

**Answer:** No. Linux file modes and Windows PowerShell policies belong to separate runtime/security layers.

### Exercise 37 — Containers

**Question:** Does running as root inside a container automatically grant root privileges over the entire host?

**Answer:** Not necessarily. Effective power depends on namespaces, mounts, capabilities, privileged flags, and host/runtime security.

### Exercise 38 — `chroot`

**Question:** Does `chroot` automatically block networking, syscalls, and root capabilities?

**Answer:** No. It changes the filesystem root view per OS semantics; untrusted workloads require additional confinement controls.

### Exercise 39 — SSH Forced Commands

**Scenario:** SSH permits one forced command, yet that external tool exposes far broader features than the task needs. Is OS resource access safely confined?

**Answer:** No. Design an allowlisted interface, constrain commands/arguments, account rights, `PATH`, filesystem access, and all entry points.

### Exercise 40 — Classify Failure Before Fixing

**Prompt:** List six pieces of evidence to collect when a script is blocked.

**Answer:** Exact command/path + cwd; OS and shell/version; interpreter/shebang/file format; identity/groups/ACLs/parent permissions; mounts/`noexec`/MAC/app-control policy; Git mode/line endings; stderr/exit status and audit logs. Fix only the exact layer under least privilege.

## 54. Pre-Execution and Pre-Authorization Checklist for Scripts

- [ ] I know the exact shell/parser, OS, and filesystem handling the file.
- [ ] I distinguish command lookup from opening a file as a resource.
- [ ] I distinguish `./script.sh` from `bash script.sh` and `source script.sh`.
- [ ] I source shell code strictly from controlled, trusted sources.
- [ ] I know a shebang selects an interpreter without granting execute permissions.
- [ ] I verified interpreter path/version and line endings.
- [ ] I distinguish `r/w/x` permissions on regular files.
- [ ] I know `x` on directories relates to traverse/search access.
- [ ] I inspect parent directory ACLs/modes, not just the script file's mode.
- [ ] I verify owner, effective UID/GID, and supplementary groups.
- [ ] I never treat `ls -l` alone as a complete effective-permissions calculator.
- [ ] I know ACL masks, mount policies, and MAC can still deny access.
- [ ] I know `umask` affects file creation without altering existing files.
- [ ] I never run `chmod 777` or broad recursive `chmod` as guesswork fixes.
- [ ] I never add `sudo` without understanding which privilege is genuinely needed.
- [ ] I elevate only the operation requiring privilege, not an entire pipeline.
- [ ] I never mistake the execute bit for root privilege or script integrity.
- [ ] I know `noexec` primarily restricts direct exec rather than sandboxing all code.
- [ ] I lock down write access on both scripts and parent directories.
- [ ] I verify executables resolved via `PATH` come from trusted sources.
- [ ] I never put user-writable directories ahead of trusted system `PATH` entries.
- [ ] I check Git executable modes, checkout settings, shebangs, and mounts on CI failures.
- [ ] I distinguish restricted shells from OS sandboxes/process isolation.
- [ ] I never equate blocking `cd` or redirections with blocking all filesystem I/O.
- [ ] I audit allowed external commands for helper/plugin/escape features.
- [ ] I know restricted Bash constraints vary by version and startup configuration.
- [ ] I prevent untrusted users from editing startup files or binary dirs of restricted accounts.
- [ ] I audit all SSH, subsystem, API, and scheduler entry points.
- [ ] I use dedicated forced-command/service interfaces to constrain remote tasks.
- [ ] I recognize accounts retain OS permissions even when using a restricted shell.
- [ ] I enforce app confinement, MAC, and low-privilege identities for untrusted code.
- [ ] I know `chroot`, namespaces, seccomp, and cgroups confine different dimensions.
- [ ] I never treat default Docker containers as sufficient sandboxes for every threat model.
- [ ] I avoid `--privileged` containers or sensitive host mounts by habit.
- [ ] I recognize Windows `.ps1`, `.cmd`, `.bat`, and `.exe` follow distinct launch engines/policies.
- [ ] I distinguish Windows ACLs/UAC/tokens from PowerShell `ExecutionPolicy`.
- [ ] I inspect `Get-ExecutionPolicy -List` to see all scopes.
- [ ] I know Group Policy can override local/user settings.
- [ ] I never weaken `ExecutionPolicy` to bypass organizational policy.
- [ ] I know `RemoteSigned` can depend on source zone / Mark-of-the-Web.
- [ ] I verify signer/chain/trust per policy for signed scripts.
- [ ] I never treat a valid signature as proof of harmless code logic.
- [ ] I distinguish AppLocker/WDAC enforcement from Audit-only mode.
- [ ] I never treat session `LanguageMode` alone as proof of host-wide confinement.
- [ ] I know JEA requires admin-managed, tested endpoints/roles/commands.
- [ ] I never blindly force Linux `chmod` semantics onto Windows ACLs.
- [ ] I recognize WSL Linux file modes and Windows `ExecutionPolicy` govern separate runtimes.
- [ ] I verify effective CI runner identity rather than guessing from a laptop.
- [ ] I never print entire environments or turn on shell tracing around secrets.
- [ ] I capture exact command stderr and exit status without overwriting `$?`.
- [ ] I treat exit codes 126/127 as hints rather than sole root causes.
- [ ] I separate direct-exec errors from post-launch resource-access failures.
- [ ] I separate who can edit/publish scripts from who can execute approved artifacts.
- [ ] I verify artifact provenance and the full dependency chain into runtime.
- [ ] I know signing and trusted sources do not guarantee bug-free business logic.
- [ ] I use least-privilege service accounts and scoped credentials.
- [ ] I keep low-privilege build/test separate from high-privilege deployment steps.
- [ ] I check relevant logs, audit events, mounts/ACLs, and app-control policies.
- [ ] I never alter permissions, run code, or execute remote commands outside authorized scope.
- [ ] I can attribute failures to the exact layer: lookup, file access, exec format, interpreter, policy, or resource permissions.

## 55. Takeaways

**Script execution permissions span multiple layers and must be diagnosed at the right layer.** On Unix-like systems, `r/w/x` mean different things for regular files vs directories; `./script.sh` asks the OS to launch the file, `bash script.sh` makes Bash read it as data, and `source script.sh` runs code directly inside the current shell. Shebangs, execute bits, directory traversal, ACLs, `noexec` mounts, interpreter availability, MAC, and runtime permissions all shape outcomes. Simply running `chmod +x` or prepending `sudo` will not cure every failure, and opening permissions broadly creates serious exposure.

**Restricted Bash constrains the shell interface—it is not a sandbox.** It can block `cd`, changing `PATH`, or certain redirections, yet cannot lower OS privileges on its own, govern arbitrary external executables, or close alternate SSH/API entry points. For untrusted users or scripts, enforce boundaries at the kernel or application-control layer: low-privilege identities, filesystem/resource confinement, trusted `PATH`/binaries, network/process limits, quotas, and auditing. `chroot`, namespaces, seccomp, MAC, and containers address distinct dimensions; deploying one alone does not yield total isolation.

**Windows layers cannot be collapsed into one toggle.** NTFS ACLs/UAC/tokens govern OS resource rights; CMD processes `.cmd/.bat`; PowerShell `ExecutionPolicy` applies script-loading checks by scope and origin/signature; AppLocker/WDAC enforce application-control rules; `ConstrainedLanguageMode` and JEA constrain language capabilities/endpoints in their scopes. `ExecutionPolicy` is **not a security boundary against intentional code execution**. When a script is blocked, inspect effective policy, origin/MotW, signing/trust, and enterprise rules instead of stripping provenance markers or loosening host policies.

**A safe script requires protecting both its source and its execution environment.** Restrict who can edit/publish code, keep artifacts reviewed/signed/verified, prevent unintended user-writable scripts or parent directories, verify interpreter and `PATH` provenance, separate low-privilege build/test from high-privilege deployment, avoid broadcasting broad credentials to child processes, and keep secrets out of verbose logs. Git execute modes, line endings, and CI runner identities belong in build contracts rather than recursive `chmod` hacks.

**When failures happen, gather complete evidence before changing anything:** exact command, path, and cwd; OS/shell/version; shebang, file format, and encoding; user/group/ACLs and parent directories; mounts/`noexec`/MAC; PowerShell/Group Policy/app-control settings; stderr and exit status of the exact failing command. Then fix **strictly the verified root cause under least privilege**—keeping shell automation inspectable, portable, operable, and bounded by clear security lines.
