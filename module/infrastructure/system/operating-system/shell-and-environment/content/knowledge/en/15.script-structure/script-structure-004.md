# Script Execution and Read Permissions

A syntactically valid script file is not guaranteed to run simply via `./script.sh`. On Linux and macOS, you may encounter `Permission denied` even though `bash script.sh` succeeds; on Windows, a `.ps1` file may be readable yet blocked by PowerShell execution policy; in CI, a script that ran on a personal machine may fail after checking out from Git. These situations usually involve **read permission, execute permission, directory traversal permission, the interpreter**, and environment security policies.

This lesson belongs to the **Script Structure** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. Its goal is to explain accurately the difference between **reading script code** and **asking the OS to execute a script**, how permissions are managed on Unix, how Bash/POSIX shells differ from PowerShell, and how to apply this to CLI scripts, `PATH`, automation, and CI/CD **safely and verifiably**.

> **Key takeaway:** `chmod +x` is not a magic spell that fixes every script execution error. To run a script, you must know **who is accessing the file, which invocation method they are using, which interpreter reads the contents, whether parent directories allow traversal, and what other restrictions the system enforces**.

## 1. "Reading" and "Executing" a Script Are Two Different Operations

In Unix/POSIX systems, a regular file can grant three basic permission categories:

- **`r` (read):** allows reading the file contents under file authorization rules.
- **`w` (write):** allows modifying or truncating the file contents when other conditions are met.
- **`x` (execute):** allows requesting file execution through the OS mechanism, though it does not guarantee the file has a valid executable format.

A text script contains **statements for an interpreter**, such as Bash or Python. When you run:

```bash
bash ./hello.sh
```

the OS executes the **`bash` program**, while Bash **reads `hello.sh` as code input**. The caller usually needs read permission on the script file, yet **does not need the `x` bit on the script itself**.

When you run:

```bash
./hello.sh
```

the shell asks the OS to **execute the script path itself**. The script needs appropriate execute permission; if using a shebang such as `#!/usr/bin/env bash`, the selected interpreter must also exist/be executable and be able to read the script contents under the process's effective permissions.

| Invocation | Primary Mechanism | Needs `x` on Script? | Needs Read Access to Script Code? |
| --- | --- | --- | --- |
| `./hello.sh` | Ask OS to execute script | **Yes** in typical Unix cases | **Yes** for shell scripts read by an interpreter |
| `bash ./hello.sh` | Execute Bash; Bash opens code file | **No** | **Yes** |
| `sh ./hello.sh` | Execute `sh`; shell opens code file | **No** | **Yes**, and syntax must be `sh`-compatible |
| `source ./hello.sh` in Bash | Current Bash reads and executes contents | **No** | **Yes** |
| `bash < ./hello.sh` | Shell redirects file into Bash's stdin | **No** | **Yes**; argument passing, `$0`, and script location differ |
| `cat ./hello.sh` | Reads contents only to print | **No** | **Yes** |

The table describes the common model. Actual permissions also depend on **owner/group, ACLs, mounts, containers, LSMs, effective process privileges, and directory traversal permissions**. A single `x` check does not prove all conditions are satisfied.

### 1.1. Executing a Script Differs from Executing a Binary File

The OS can load a **valid executable binary** based on the `x` bit without a userspace program opening that file the same way a shell opens a text script. For a script using a shebang, after the OS execution step, **the interpreter typically must open and read the script contents**.

Therefore, a script with the `x` bit set but without read permission for the running account **may still fail to execute**. Do not interpret the ability of a binary file to run under a given permission setup as proof that a text script will too.

## 2. Reading `ls -l` Output: Three `rwx` Triads

Hypothetical example:

```bash
ls -l ./hello.sh
```

The output might look like:

```text
-rwxr-x--- 1 alice devteam 156 Dec  4 09:00 hello.sh
```

The `-rwxr-x---` permission string means:

```text
-  rwx   r-x   ---
│   │    │     └── other (users outside matching owner and group)
│   │    └──────── group (owning group or effective ACL mask)
│   └───────────── owner (file owner)
└───────────────── entry type: '-' is a regular file
```

In this example, the owner has `rwx`, the group has `r-x`, and other users have none of those three basic permissions. `alice` is the file owner and `devteam` is the owning group. Systems supporting ACLs may display a trailing `+` or another indicator; in that case, effective permissions may require inspecting detailed ACL entries.

### 2.1. Octal Bitmask Values

Common conversion table:

| Value | Permissions | Meaning |
| ---: | --- | --- |
| 0 | `---` | None of these permissions |
| 1 | `--x` | Execute |
| 2 | `-w-` | Write |
| 3 | `-wx` | Write + execute |
| 4 | `r--` | Read |
| 5 | `r-x` | Read + execute |
| 6 | `rw-` | Read + write |
| 7 | `rwx` | Read + write + execute |

Three digits represent **owner–group–other**:

- `644` = `rw-r--r--`: typically suitable for text files intended to be read-only for others.
- `755` = `rwxr-xr-x`: owner reads/writes/runs; group and others read/run.
- `750` = `rwxr-x---`: full for owner, read/run for group, none for others.
- `700` = `rwx------`: only owner has basic read/write/execute permissions.
- `600` = `rw-------`: owner reads/writes, **lacks** execute bit.
- `777` = `rwxrwxrwx`: everyone can modify and execute; **should not be used to fix permission errors**.

Note: numeric permissions like these are **Unix mode bits**, not a full description of the Windows ACL model.

## 3. Practice with a Demo File: When Is `chmod u+x` Needed?

Practice only in a writable test directory; do not touch production scripts. Example contents:

```bash
#!/usr/bin/env bash
printf 'Hello from Bash\n'
```

Suppose you saved that as `hello.sh`. Inspect:

```bash
ls -l -- ./hello.sh
```

If the file has `-rw-r--r--` permissions, then in many environments:

```bash
bash ./hello.sh
```

can print `Hello from Bash` because Bash only needs to read the contents. However:

```bash
./hello.sh
```

is normally denied with `Permission denied` because the script lacks the execute bit.

If you are the owner or have permission to change the mode, enable the execute bit **for the owner only**:

```bash
chmod u+x -- ./hello.sh
./hello.sh
```

`chmod u+x` leaves the other bits untouched and adds execute permission for the owner. That is generally a more minimal change than `chmod 755` or `chmod 777`.

### 3.1. Enabling and Disabling by Group

```bash
chmod u+x -- ./hello.sh      # Allow owner to execute
chmod g+x -- ./hello.sh      # Allow group to execute
chmod o+x -- ./hello.sh      # Allow others to execute
chmod a-x -- ./hello.sh      # Remove execute bit from all three categories
```

Here `u` = owner/user, `g` = group, `o` = other, `a` = all. `--` protects filenames starting with `-` in `chmod` versions that support the end-of-options convention.

**Do not run these commands sequentially on real files without purpose**: they alter permissions. When designing permissions, ask first: **who actually needs to run this script**? For a script run only by a service account, you rarely need to grant execute permission to all others.

### 3.2. Read Permission Does Not Imply Execute Permission

```text
File mode    bash script.sh            ./script.sh

0644         Usually runs if readable  Usually denied (no x bit)
0755         Usually runs              Usually runs if shebang/interpreter valid
0700         Owner can run             Owner can run
0600         Owner can run             Usually denied (no x bit)
0111         Lacks r for many users    Has x, yet shell script may fail to read
```

This is a **reference model**, not an absolute guarantee: root/special privileges, ACLs, `noexec` mounts, LSMs, and interpreter file opening can change actual results.

## 4. The Shebang Chooses the Interpreter During Direct Execution

A shebang is the first line starting with `#!`:

```bash
#!/usr/bin/env bash

printf 'Running with Bash\n'
```

When you invoke `./hello.sh` on a system supporting shebangs, the OS uses the information at the top of the script to select the interpreter program. If you use:

```bash
#!/bin/sh
```

then the script is handed to `/bin/sh`, which may be Dash, Bash in compatibility mode, or another shell depending on the system. Therefore, **code using Bash arrays, `[[ ... ]]`, `shopt`, or `PIPESTATUS` must not be assumed to work in every `/bin/sh`**.

### 4.1. `/usr/bin/env bash` and `PATH`

`#!/usr/bin/env bash` usually helps locate Bash via `PATH` instead of hardcoding `/bin/bash`. However:

1. `/usr/bin/env` must exist and be executable at that path.
2. The process's `PATH` must resolve an appropriate Bash.
3. If `PATH` is tampered with or differs between a terminal and CI, the selected interpreter may not be what you expect.
4. Some minimal environments/containers lack Bash or `env` at that path.

Thus, `env bash` increases flexibility on systems with `/usr/bin/env`, **not guaranteeing portability across all operating systems**.

### 4.2. `bash script.sh` Overrides Shebang Interpreter Selection

When calling explicitly:

```bash
bash ./hello.sh
```

you have **selected Bash in the invocation**. The shebang contents do not choose the interpreter in this case; Bash treats the `#!...` line as an ordinary comment. If you run:

```bash
sh ./hello.sh
```

then `sh` processes the code even if the first line says `#!/usr/bin/env bash`. Bash-only syntax can fail.

**Rule of thumb:** use `./script.sh` when you intend to honor the shebang and have verified execute permission; use `bash script.sh` when deliberately choosing Bash to read the file. Do not treat the two invocation styles as completely equivalent.

## 5. Directory Traversal Permission: Having `r` on the Script Is Not Enough

To open `/home/alice/tools/hello.sh`, a process must have **traverse/search (`x`)** permission on **every directory along the path** under active authorization rules.

```text
/                   needs traverse permission
└── home/           needs traverse permission
    └── alice/      needs traverse permission
        └── tools/  needs traverse permission
            └── hello.sh  needs read or execute depending on invocation
```

On **directories**, permission symbols do not mean the same thing as on regular files:

| Bit | On a File | On a Directory |
| --- | --- | --- |
| `r` | Read file contents | List entry names when combined with appropriate conditions |
| `w` | Modify file contents | Create, delete, rename entries when traversal and other conditions hold |
| `x` | Allow executing a valid file | **Traverse/look up entries by name** inside the directory |

You may know the exact filename yet **be unable to traverse a parent directory**, causing both `bash path/to/script.sh` and `./script.sh` to fail. Conversely, a directory with `x` but without `r` can allow accessing a known name while disallowing listing all entry names.

### 5.1. Inspecting Level by Level

```bash
ls -ld -- /home/alice /home/alice/tools
ls -l -- /home/alice/tools/hello.sh
```

`ls -ld` shows attributes **of the directory itself**, without listing its contents. On Linux systems with the `namei` utility:

```bash
namei -l -- /home/alice/tools/hello.sh
```

`namei -l` often displays permissions for every path component. Do not assume it is available on macOS, Windows, or minimal container images.

**Warning:** If you lack access to a directory, running `ls` or `namei` on a file beneath it can fail too. That is diagnostic information, not proof that the target file does not exist.

## 6. `source`/`.`: Reading a Script in the Current Shell Without an Execute Bit

In Bash:

```bash
source ./settings.sh
# or:
. ./settings.sh
```

Both tell the **currently running shell** to read and evaluate the file contents. Typically only file read permission and directory traversal permission are needed, without requiring the `x` bit on the script file.

However, `source` is not the same as `bash ./settings.sh`:

| Behavior | `bash ./script.sh` | `source ./script.sh` |
| --- | --- | --- |
| New shell process | Yes | No, runs in current shell |
| Modifies caller's variables | Not directly | Yes |
| Changes caller's working directory | Does not persist after child exits | Can persist |
| `exit` inside code | Terminates child shell | Can terminate **the calling shell itself** |
| Declared functions/aliases | Do not propagate to caller | Can modify caller's environment |
| Requires `x` bit on file | No | No |
| Requires file to be readable | Yes | Yes |

Safe example to understand variable scope, with `settings.sh`:

```bash
project_mode='development'
```

If you run `source ./settings.sh`, `project_mode` is assigned in the current shell. If you run `bash ./settings.sh`, that variable is assigned in the child shell and **does not automatically appear** in the parent shell.

**Security risk:** Only `source` trusted files because every statement in the file executes in the current shell with that process's privileges. Never `source` a file arbitrarily editable by others just to "read configuration." For untrusted configuration data, use a data format and a dedicated parser.

### 6.1. Invoking a File Without a Shebang

A text script without `#!` but with the execute bit set may hit `Exec format error` when directly executed via OS APIs. Some shells have a **fallback mechanism** to interpret the file as a shell script in certain contexts, but this must not be treated as guaranteed behavior across tools and environments.

For scripts intended to run directly, **write a valid shebang** and choose the interpreter explicitly. For files intended only for `source`, do not assume they should be executed as standalone programs.

## 7. Distinguishing Permission Errors, Interpreter Errors, and Command Errors

A `Permission denied` message does not by itself state which bit is wrong; and a file with mode `755` can still fail to run because of the interpreter or environment.

| Symptom | Likely Causes | Appropriate Checks |
| --- | --- | --- |
| `./script.sh: Permission denied` | Missing `x` bit, missing directory traversal, `noexec` mount, ACL/policy | Check `ls -l`, `ls -ld`, mounts/ACLs as permitted |
| `bash script.sh: Permission denied` | Bash cannot read file or cannot traverse path | Check file `r`, directory `x`, and ACLs |
| `No such file or directory` even though file exists | Wrong interpreter path in shebang, CRLF in shebang, missing interpreter | Inspect shebang, line endings, and interpreter path |
| `/usr/bin/env: 'bash': No such file...` | `PATH` cannot find Bash or interpreter name has stray characters | Check `command -v bash`, `PATH`, and CRLF |
| `Exec format error` | No kernel-recognized format or missing shebang for this invocation | Inspect file type and first line |
| `syntax error` after `sh script.sh` | Script uses Bash-only syntax run under another shell | Run with intended interpreter or rewrite for POSIX |
| `command not found` when typing `script.sh` | Script directory not in `PATH` or wrong name | Use `./script.sh`; do not recklessly add `.` to `PATH` |
| Works locally yet fails in CI | Different Git metadata, checkout, interpreter, user/mount | Check mode, shebang, and CI environment |
| `Operation not permitted` | May involve filesystem/security/ownership policy | Identify policy and granted rights; do not blindly escalate |

Exact messages vary across Bash, Dash, Zsh, macOS, and calling apps. Combine **the invoked command, stderr, exit code**, and file state to pinpoint the cause.

### 7.1. Common Exit Codes 126 and 127

In many POSIX/Bash shells:

- **`126`:** command was found but could not be executed as requested.
- **`127`:** command was not found.

`126`/`127` are helpful diagnostic conventions, not proof of a single root cause. For instance, a missing shebang interpreter may produce different diagnostics than a missing script file, depending on shell and environment. A program can also **explicitly return** those values.

Example checking the exit code right after a command:

```bash
./hello.sh
code=$?
printf 'Command exit status: %s\n' "$code"
```

Do not run another `printf` before reading `$?`: otherwise you read the status of the later command, no longer that of `./hello.sh`.

## 8. `umask` and Default Permissions When Creating Files

A newly created script file from an editor, `touch`, or redirection normally **does not have the execute bit by default**. On many Unix systems, a program creates a regular file with a requested mode of `0666`, and `umask` masks out blocked bits.

Example:

```bash
umask
```

If `umask` is `022`, then for a program creating a file with mode `0666`:

```text
Requested mode: 0666  (rw-rw-rw-)
Umask:          0022
Effective mode: 0644  (rw-r--r--)
```

A directory is normally created with a requested mode of `0777` before applying `umask`, resulting in `0755` in this example. This is a **typical model**, not a guarantee that every application, mount, or filesystem creates files identically.

### 8.1. Why Is `chmod u+x` Usually a Separate Step?

Creating a new file from an editor or `cat > file.sh` does not mean the user authorized executing its contents. Enabling `u+x` is an **explicit decision** by the script's owner.

```bash
chmod u+x -- ./hello.sh
```

Do not solve this by setting `umask 000` or `chmod 777`. Those can open unnecessary **write** permission to people who should not edit the script, creating the risk of modifying code run by other users or service accounts.

### 8.2. The Owner Changes the Mode, Not Everyone Who Reads the File

In the Unix model, permission to change mode with `chmod` typically belongs to the **owner** or a suitably privileged process. Someone with only read/execute access cannot automatically `chmod` it. If `chmod` reports `Operation not permitted`, verify ownership and filesystem policy rather than reflexively invoking `sudo`.

For files managed by an organization or system configuration, use formal authorization workflows. Never recursively alter ownership or run `chmod` across an entire project just to execute one script file.

## 9. Line Endings and Encoding: Permissions Are Right, Yet the Shebang Still Fails

A script authored on Windows and run on Linux may contain **CRLF** (`\r\n`) instead of **LF** (`\n`). If the `\r` character sits at the end of the shebang, the system or `env` may receive an interpreter name with a trailing unexpected character:

```text
#!/usr/bin/env bash\r\n
                  ^
            unexpected CR character
```

Consequently, `./hello.sh` may report something like:

```text
/usr/bin/env: 'bash\r': No such file or directory
```

Meanwhile, `bash ./hello.sh` may avoid **that specific shebang interpreter-selection error** because Bash was already selected by the caller; however, **CRLF inside the script body can still cause syntax or parameter errors**.

### 9.1. Checking Whether a File Has CRLF

Many Unix environments include the `file` utility:

```bash
file ./hello.sh
```

Or inspect the first line with a tool that shows control characters:

```bash
sed -n '1p' ./hello.sh | od -An -tx1
```

If the end of the first line has bytes `0d 0a`, that is CRLF; `0a` alone is LF. `file` and `od` may be missing in minimal images; these are inspection options, not mandatory script dependencies.

Once you confirm the file **should use LF**, convert it with an editor or appropriate tool and re-verify. Do not arbitrarily replace newlines in binary data or files that protocol-wise require CRLF.

### 9.2. BOM Before the Shebang

Some editors add a **UTF-8 BOM** at the start of a file (bytes `EF BB BF`). For traditional Unix shebangs, the two `#!` characters must appear **at the very start of the file**; a preceding BOM can stop shebang recognition from working as expected.

A reliable baseline for Unix shell scripts is **UTF-8 without BOM** and **LF**, when the target environment expects UTF-8. Nevertheless, encoding and newline requirements must still follow your build tools or target system.

## 10. `noexec` Mounts: The `x` Bit Is Not the Final Deciding Permission

A filesystem can be mounted with the **`noexec`** option, blocking program execution from that mount under the applicable mechanism. In that case, a file with mode `755` can still be blocked when invoked via:

```bash
./hello.sh
```

On some systems, because the interpreter is a program executed from elsewhere, running:

```bash
bash ./hello.sh
```

may still work because Bash **reads** the script contents from the `noexec` mount. This is the difference between **requesting execution of a file on the mount** and **reading data from a file via an interpreter**.

**Security warning:** This does not mean `noexec` is sufficient to stop every form of code interpretation from an untrusted source. Conversely, do not use `bash script.sh` to deliberately circumvent organizational policy. Mechanisms such as SELinux, AppArmor, sandbox/container policies, and other filesystem controls can impose additional restrictions.

### 10.1. Inspecting Mounts by OS

On Linux, you can view mount information:

```bash
findmnt -T ./hello.sh -o TARGET,OPTIONS
```

`findmnt` typically comes from util-linux on Linux; it is not present by default on macOS or every container. If unavailable, consult the target system's mount inspection method.

If you see `noexec`, ask the system or container administrator about the policy's intent. **Do not remount as `exec`** just to run an exercise.

## 11. POSIX ACLs, Ownership, and Additional Security Mechanisms

The `rwx` bits shown by `ls -l` describe **the basic permission layer**, yet many Unix filesystems also support **Access Control Lists (ACLs)** to grant permissions to specific users or groups.

A file may display a `+` sign in the mode field:

```text
-rwxr-x---+ 1 alice devteam ... deploy.sh
```

On Linux, `getfacl` is available:

```bash
getfacl -- ./deploy.sh
```

The output reveals ACL entries and the **effective rights mask** if present. Do not assume `getfacl` is installed on every platform or filesystem.

### 11.1. Inspecting Process Identity

```bash
id
id -un
```

`id` displays the process's user and groups as seen by the system. When a script runs in CI, a container, or a service manager, **the executing user may differ from your interactive login user**.

Do not deduce command permissions solely from the owner name in `ls -l`; check group memberships, ACLs, directory traversal rights, and restrictive policies too.

### 11.2. `test -r` and `test -x` Are Useful but Not Absolute

In Bash/POSIX shell:

```bash
if [ -r ./hello.sh ]; then
  printf 'Caller appears able to read script\n'
fi

if [ -x ./hello.sh ]; then
  printf 'Caller appears able to execute file\n'
fi
```

These checks are **point-in-time access evaluations**, not guarantees that the subsequent open or execution will succeed. The file can change (race condition), the interpreter may be missing, the mount may forbid execution, or a security policy may deny it.

When reliable diagnosis is needed, **attempt the intended operation and handle its error code**, rather than trusting pre-checks unconditionally.

### 11.3. Why Should You Not Fix Issues with `sudo chmod -R 777`?

Recursive `777` can make numerous files and directories **writable by other users**, including scripts later executed by a higher-privileged account. That creates an avenue for replacing executable code or altering data.

A better solution is to identify which files need to run and **which group of users** needs to read/run them, then grant minimal permissions on only those files and required directories. Changing owner/group or mount policies must follow proper administrative procedures.

## 12. Git and the Executable Bit: Works Locally, Fails in CI

Git on systems supporting Unix-like permissions normally records **non-executable regular file** or **executable regular file** state in the Git tree:

```text
100644  path/to/script.sh    # No executable bit in Git
100755  path/to/script.sh    # Has executable bit in Git
```

Git **does not store all granular `rwx` permission bits** of the filesystem. The two common modes `100644` and `100755` mainly capture whether a regular file is marked executable. Thus, you can change group or other permissions locally without Git recording all of those distinctions.

### 12.1. Why Might Local `chmod +x` Not Be Seen by CI?

Possibilities:

- The file has `x` in the working tree, yet the change was never committed.
- Checkout occurred on a system that does not preserve the executable bit as expected.
- Git config `core.filemode` or the filesystem does not detect mode changes the way Linux does.
- The CI runner uses a different filesystem/mount or user lacking additional rights.
- The shebang or interpreter is invalid despite a correct execute bit.

When using Git, inspect tracked file metadata with:

```bash
git ls-files -s -- path/to/script.sh
```

This example **only reads metadata** in a repository tracking the file. If Git shows `100644` while the pipeline calls `./script.sh`, committing the executable bit change may be necessary.

### 12.2. Recording the Executable Bit in Git When Permitted

On Unix, if you own the file:

```bash
chmod u+x -- path/to/script.sh
git add -- path/to/script.sh
```

Git usually detects the mode change. In environments that do not detect mode bit changes automatically, you can deliberately update the **Git index**:

```bash
git update-index --chmod=+x -- path/to/script.sh
```

`git update-index` **modifies the index state**, rather than merely inspecting. Use it only in repositories you manage, on already tracked files, after reviewing intent and commit workflow. Do not run it on others' data or change modes in bulk indiscriminately.

### 12.3. `bash script.sh` in CI: Treating Symptoms or Making the Right Choice?

You can configure CI to run:

```bash
bash ./scripts/check.sh
```

instead of:

```bash
./scripts/check.sh
```

This **does not require the execute bit on the script file**, yet **ignores the interpreter selected by the shebang**. For scripts intended to run under Bash, this can be a clean choice. However, if the shebang is Python, Node, or another shell, forcing Bash will break syntax. When a project intentionally supports `./scripts/check.sh`, manage the executable bit in the repository for consistent behavior.

## 13. Windows and PowerShell: Do Not Apply Unix `chmod +x`

On standard Windows, file permissions rely on **NTFS Access Control Lists (ACLs)** and system security mechanisms, not three `rwx` triads applied verbatim to `.ps1` files.

A `deploy.ps1` file can be **readable** yet fail to run because:

- PowerShell **Execution Policy** denies loading/running the script by policy.
- NTFS ACLs or system security policies restrict access.
- The file is marked as downloaded from the Internet and requires a signature.
- The current PowerShell edition does not support the script's syntax or version.

Some environments like Git Bash, MSYS2, or WSL provide `chmod`, but its meaning for Windows files depends on compatibility layers and filesystems.

### 13.1. How to Invoke `.ps1`

From PowerShell, if the file is in the current directory:

```powershell
.\deploy.ps1
```

Or specify the interpreter explicitly when PowerShell 7 is available:

```powershell
pwsh -NoProfile -File .\deploy.ps1
```

Windows PowerShell 5.1 uses the `powershell.exe` executable. `-File` tells the interpreter to process the script; it **does not bypass ACLs, Execution Policy, or other system policies**.

If typing only `deploy.ps1` causes PowerShell to report command not found, one reason is that **the current directory is not in the command search path**. Use `.\deploy.ps1` to state the file location explicitly; that is a **command lookup** issue, not necessarily missing permissions.

### 13.2. Inspecting File ACLs

```powershell
Get-Acl -LiteralPath '.\deploy.ps1' |
    Format-List Owner, AccessToString

icacls '.\deploy.ps1'
```

These commands show the owner and ACEs on Windows. Effective access also depends on groups, deny entries, inheritance, parent directories, and process context. **Do not infer total effective permissions from a single ACE in isolation.**

Checking whether the file is visible:

```powershell
Test-Path -LiteralPath '.\deploy.ps1' -PathType Leaf
```

`Test-Path` **does not prove the script will run**. Nor does it prevent the file or permissions from changing between check time and execution time.

## 14. PowerShell Execution Policy Differs from File Read Permission

Execution Policy sets **rules for loading/running scripts** in certain PowerShell environments, particularly on Windows. It is **not an ACL** and **not an absolute security boundary** blocking all forms of code execution.

```powershell
Get-ExecutionPolicy
Get-ExecutionPolicy -List
```

`-List` displays Group Policy, Process, CurrentUser, and LocalMachine scopes. Higher-precedence scopes can override settings in lower-precedence scopes.

### 14.1. Readable Yet Prohibited from Running

```powershell
Get-Content -LiteralPath '.\deploy.ps1'

# Different operation: requesting script execution.
.\deploy.ps1
```

The read command can succeed while the run command is blocked by policy. **Do not use `chmod 777` or turn off all policies reflexively upon seeing this error.**

| Windows Policy | General Meaning |
| --- | --- |
| `Restricted` | Restricts running scripts per PowerShell rules |
| `RemoteSigned` | Scripts identified as coming from a remote source require an appropriate signature |
| `AllSigned` | Requires signatures across applicable scope |
| `Unrestricted` | Less restrictive, yet does not suppress all warnings or controls |
| `Bypass` | Relaxes Execution Policy checks; **does not** grant NTFS rights or bypass all security layers |

PowerShell on macOS/Linux **does not enforce Execution Policy the same way as on Windows**. Do not copy Windows policy-changing procedures to other environments.

### 14.2. Download Origin and Signatures

You can inspect a script's Authenticode signature on supported systems:

```powershell
Get-AuthenticodeSignature -LiteralPath '.\deploy.ps1' |
    Format-List Status, SignerCertificate
```

A valid signature verifies properties about the signer and integrity along the trust chain; it **does not guarantee the script logic is harmless**. Before considering policy changes or unblocking download marks, verify the origin, purpose, and approved organizational workflow. Do not treat `Set-ExecutionPolicy Bypass` as a default fix.

## 15. CMD, `.cmd`/`.bat`, and Differences from `.ps1`

On Windows, `.cmd` or `.bat` files are typically processed by **Command Prompt** (`cmd.exe`), without using a Unix execute bit the way Linux systems decide execution.

Example from PowerShell:

```powershell
.\build.cmd
```

From CMD:

```bat
build.cmd
```

Command resolution also involves `PATH` and `PATHEXT`. Still, **finding a command name** and **having permission to access/run the file** are two distinct things; ACLs or security controls can block execution.

### 15.1. Do Not Confuse File Interpreters

```powershell
# Invoke PowerShell script using PowerShell:
pwsh -NoProfile -File .\deploy.ps1
```

`pwsh` must exist. On systems with only Windows PowerShell, invoke `powershell.exe` in a supported manner:

```powershell
powershell.exe -NoProfile -File .\deploy.ps1
```

Do not call `cmd /c deploy.ps1` and assume CMD understands PowerShell syntax. Likewise, `bash deploy.ps1` does not convert a PowerShell script into Bash.

## 16. WSL, Git Bash, and Files on the Windows Filesystem

When WSL accesses Windows files via paths like `/mnt/c`, permission representation may depend on **DrvFs, metadata mount options, Windows ACLs, and WSL configuration**.

Inspection-only example, when running inside WSL:

```bash
ls -l /mnt/c/Projects/hello.sh
```

Do not assume the three `rwx` triads shown on a Windows mount always map 1-to-1 to NTFS permissions for every Windows account. Likewise, do not assume `chmod u+x` on `/mnt/c` will reliably produce a Git/Linux-recognized executable bit the way a native Linux filesystem does.

### 16.1. Reducing Differences Between Local Machines and CI

1. Write Unix scripts with **LF** and an agreed encoding.
2. Record the **executable bit in the commit** if the workflow uses `./script.sh`.
3. Explicitly choose `#!/usr/bin/env bash` or `bash script.sh` per the contract.
4. Check file modes and directory permissions **on the real runner or container**.
5. Do not expect emulated permissions on a Windows machine to behave identically inside every Linux container.

Across WSL, Git Bash, and CI, `PATH`, interpreter sources, filesystem policies, and paths can all differ. A script working on a personal computer **is not sufficient proof** it will run on the runner.

## 17. Safety: Who Can Write the Script? Who Can Run It?

A well-protected script does not merely have the right execute bit; it also **cannot be easily modified by untrusted users**. If a privileged service account runs a script writable by many users, the danger lies not in run permission, but in the ability to **alter the executed code**.

Risky mode example:

```text
-rwxrwxrwx  shared-deploy.sh
```

`777` lets others write/modify the script. That is usually **far too broad** for operational scripts. Mode `750` or `700` may be more appropriate depending on sharing and deployment groups. However, no single numeric mode fits every scenario; you must also weigh ACLs, ownership, and the containing directory.

### 17.1. Write Permission on Directories Matters Too

Even when the script file itself **cannot be edited directly**, someone with **write and traverse access on the containing directory** may be able to rename, delete, or replace the entry depending on sticky bits, ACLs, and filesystem policy. Protecting critical scripts therefore requires reviewing **the parent directory too**, not just the file.

Note: permission to delete or rename a file on Unix is strongly governed by **the containing directory's permissions**, not merely the file's own `w` bit. This is why a script in a shared directory can be risky even when `ls -l script.sh` looks restrictive.

### 17.2. Do Not Rely on Setuid Shell Scripts

On many Unix/Linux systems, setuid/setgid bits on **shell scripts** are not treated as a trusted privilege-escalation mechanism due to security risks. Never write instructions telling people to "`chmod u+s script.sh` so the script runs as root," and never use it as an automation authorization pattern.

If a task requires elevated privileges, use an organization-approved delegation or orchestration mechanism (service manager, service account, approved commands, controlled tooling), and keep scripts and dependencies in tightly controlled locations.

### 17.3. Inspect Contents Before Granting Execute Permission

Before granting execute permission to an externally downloaded script or a file of unknown origin:

- Verify **origin, owner, commit history, or signatures** where applicable.
- Read critical operations, especially `rm`, file overwrites, `PATH` edits, `curl|sh`, and privileged commands.
- Check which interpreter is selected and which paths/`PATH` entries resolve dependencies.
- Never treat `chmod u+x` as a security approval or content sign-off.
- Test in a sandbox environment with non-sensitive data before moving to production CI.

**Execute permission is a technical requirement, not a guarantee that the script is trustworthy.**

## 18. Diagnostic Workflow When a Script Fails to Run

When encountering an error, do not immediately apply `777` or run with `sudo`. Identify **the invocation method** and **which control layer is rejecting it**.

### 18.1. On Bash/Linux/macOS

Try **read-only inspection steps** before altering permissions:

```bash
pwd
id
ls -ld .
ls -l ./hello.sh

# Inspect the shebang line if readable:
sed -n '1p' ./hello.sh

# Inspect which Bash is found on PATH:
command -v bash
```

Then classify:

1. Does the file exist at that exact path? `./hello.sh` differs from bare `hello.sh` resolved via `PATH`.
2. Are you invoking **`./hello.sh`**, **`bash hello.sh`**, or **`source hello.sh`**?
3. If invoking directly, is the `x` bit effective for the current user/group?
4. If an interpreter needs to read the file, is `r` effective?
5. Does every parent directory allow traversal (`x`)?
6. Is the shebang at byte 0, using LF, and pointing to an existing interpreter?
7. Is the file on a `noexec` mount, subject to ACLs, or in an environment with additional policies?
8. What are the exact stderr output and exit code?

When checking with `bash -n`:

```bash
bash -n ./hello.sh
```

`bash -n` reads and **checks Bash syntax** without running normal script logic. Succeeding helps separate syntax errors from some permission/path errors, **yet does not prove the script will succeed at runtime**, because execution also depends on inputs, child-program permissions, filesystems, and runtime state.

### 18.2. On PowerShell/Windows

An inspection sequence:

```powershell
Get-Location
$PSVersionTable.PSVersion
Test-Path -LiteralPath '.\deploy.ps1' -PathType Leaf
Get-ExecutionPolicy -List
Get-Acl -LiteralPath '.\deploy.ps1' |
    Format-List Owner, AccessToString
```

Then determine:

1. Is the file being called via `.\deploy.ps1` or another path?
2. Is the running account an interactive user, service account, or CI runner?
3. Is the failure **path not found**, **access denied**, **Execution Policy**, **signature**, or **PowerShell syntax**?
4. Is the runtime Windows PowerShell 5.1 or PowerShell 7+?
5. Does the script require write permissions to alter the system, or read-only access? Has minimal scope been granted?

Do not turn off protective policies just because a script failed to run; identify the actual blocking mechanism and resolve it within granted permissions.

## 19. Sample Bash Script Checking Preconditions Before Running

Suppose a CI job is designed to execute `./scripts/check.sh` as a program. Preflight logic can live in **an orchestrator script**:

```bash
#!/usr/bin/env bash
set -o pipefail

script_path='./scripts/check.sh'

if [[ ! -f "$script_path" ]]; then
  printf 'ERROR: script file is missing: %s\n' "$script_path" >&2
  exit 2
fi

if [[ ! -r "$script_path" ]]; then
  printf 'ERROR: script is not readable: %s\n' "$script_path" >&2
  exit 3
fi

if [[ ! -x "$script_path" ]]; then
  printf 'ERROR: script is not executable: %s\n' "$script_path" >&2
  exit 4
fi

if "$script_path"; then
  printf 'Script finished successfully\n'
else
  code=$?
  printf 'ERROR: script failed with exit status %d\n' "$code" >&2
  exit "$code"
fi
```

This is a **design template**: `./scripts/check.sh` must exist and should only be executed once verified and authorized. Do not copy this template blindly to run an unverified script.

**Meaning:**

- `-f` excludes directories; if symlinks must be handled, specify the desired behavior.
- `-r` and `-x` produce early error messages, yet **do not guarantee** the kernel/interpreter will allow execution.
- `"$script_path"` preserves a single path argument even if the name has spaces.
- `if ...; then ... else code=$?` preserves the original exit code in the error branch.
- `set -o pipefail` affects only **pipelines** within the script; it does not replace permission checks here.

### 19.1. When the Workflow Intentionally Uses `bash script.sh`

When the script is meant to run under Bash, you can replace the `-x` check with only `-r` and then call:

```bash
bash "$script_path"
```

However, this **changes the interpreter contract**: the command does not use the shebang to select an interpreter. If the file contains Python, PowerShell, or Bash-incompatible syntax, it will not behave properly. Do not treat this as a way to bypass a mandatory execution policy of the environment.

### 19.2. Pre-Checks Are Necessary, Yet Handling Real Failures Is Final

Between `[[ -r "$script_path" ]]` and execution, someone else or another system could replace the file, modify ACLs, or make the filesystem unavailable. This is known as **time-of-check to time-of-use (TOCTOU)**.

For sensitive tasks, enforce additional controls on file ownership, trusted deployment locations, artifact integrity, version pinning, or runtime isolation as needed; do not rely on `-r`/`-x` alone for safety.


## 20. Hands-On Exercises: Distinguishing Read and Execute Permissions

The exercises below are meant for **a fresh test directory**; never operate on production scripts. In Bash on a Unix system with `mktemp`, set up a demo as follows:

```bash
demo_dir=$(mktemp -d)
printf 'Demo directory: %s\n' "$demo_dir"

cat > "$demo_dir/hello.sh" <<'SCRIPT'
#!/usr/bin/env bash
printf 'Hello from a demo script\n'
SCRIPT

ls -l "$demo_dir/hello.sh"
```

`mktemp -d` creates a uniquely named temporary directory; its path is stored in `demo_dir`. Practice only in a personal/sandbox environment you are permitted to modify. Never change permissions of `/tmp` itself or other people's files.

### Exercise A — Why Does `bash file.sh` Run Before Granting `x`?

```bash
chmod 600 "$demo_dir/hello.sh"
bash "$demo_dir/hello.sh"
```

**Answer:** `600` grants the owner read/write without execute. You are **executing Bash**, and Bash reads the code in the file, so it usually prints the message if you are the owner and parent directories are traversable.

### Exercise B — Can That Same File Run Directly?

```bash
"$demo_dir/hello.sh"
printf 'exit code: %s\n' "$?"
```

**Answer:** For the owner with mode `600`, direct execution usually hits `Permission denied` due to the missing `x` bit; the shell's exit code typically falls in the non-executable error category (often `126`). Do not assume a hardcoded code across every shell and OS.

### Exercise C — Grant Execute Permission Only to the Owner

```bash
chmod u+x "$demo_dir/hello.sh"
ls -l "$demo_dir/hello.sh"
"$demo_dir/hello.sh"
```

**Answer:** Starting from `600`, `chmod u+x` typically yields `700`, and the script runs directly if the shebang and interpreter are valid. This command grants no extra rights to group or others.

### Exercise D — Do File and Directory Permissions Mean the Same Thing?

Suppose you have read permission on the script file, yet lack **traverse** permission on a parent directory.

**Answer:** The file still cannot be opened or run because `x` is required on **every directory in the path**. `r` on a directory primarily permits listing names, while `x` permits looking up/traversing known entries. Do not alter permissions on other people's directories to test this.

### Exercise E — Does `chmod u+x` Grant Read Permission?

Suppose a file has mode `100` for the owner (execute-only). You run:

```bash
chmod u+x ./example.sh
```

**Answer:** No. `u+x` only adds `x`, not `r`. For a shell script, the interpreter also needs to read its contents, so an execute-only file without read access may still fail to run under a normal account. This is an analytical example only; **no need to create a mode `100` file**.

### Exercise F — How Does `source` Differ from Child Bash?

File `settings.sh` contains:

```bash
project_name='demo'
```

Run:

```bash
bash ./settings.sh
printf '%s\n' "$project_name"
```

and compare with:

```bash
source ./settings.sh
printf '%s\n' "$project_name"
```

**Answer:** `bash ./settings.sh` runs in a child shell, so it does not automatically modify variables in the parent shell. `source` reads and executes directly in the current shell, which can modify the caller's variables. Both usually require read permission without needing the file's execute bit. In this example, avoid variable names colliding with existing variables in a real terminal, or test in a sandbox shell.


### Exercise G — Shebang and Selected Interpreter

File `tool.sh` contains:

```bash
#!/usr/bin/env bash
items=(apple banana)
printf 'first=%s\n' "${items[0]}"
```

Two invocations:

```bash
./tool.sh
sh ./tool.sh
```

**Answer:** `./tool.sh` uses the interpreter selected by the shebang if the file has the execute bit and system conditions permit. `sh ./tool.sh` **explicitly selects `sh`**, ignoring interpreter selection in the shebang; if `sh` lacks Bash array support, the script may throw a syntax error. Do not assume every `/bin/sh` is Bash.

### Exercise H — When a Script Reports a Missing Interpreter

A file has mode `755` and the first line:

```text
#!/invalid/location/bash
```

**Question:** Will `chmod 777` fix it?

**Answer:** No. The problem is an invalid interpreter path in the shebang; widening the script's permissions does not create the interpreter. Fix the shebang for the target environment, verify the path, and run with an appropriate interpreter.

### Exercise I — CRLF and `/usr/bin/env bash`

A script transferred from Windows has a shebang ending in bytes `0d 0a`. It reports:

```text
/usr/bin/env: 'bash\r': No such file or directory
```

**Answer:** `env` can receive the name `bash` with a trailing CR and fail to find a matching executable. Convert the text file to LF newlines per project standards. Do not confuse this error with a missing execute bit; also check BOM and encoding.

### Exercise J — Permissions in Git Differ from the Working Tree

`git ls-files -s -- scripts/check.sh` reports mode `100644`, even though locally you ran `chmod u+x` without committing the change.

**Answer:** CI may check out `100644` and refuse `./scripts/check.sh`. If the workflow requires direct invocation, **commit the executable bit in Git** through the approved process. If the workflow intentionally runs `bash scripts/check.sh`, explicitly invoke the interpreter rather than relying on the shebang.

### Exercise K — PowerShell Can Read Yet Cannot Run

```powershell
Get-Content -LiteralPath '.\deploy.ps1'
.\deploy.ps1
```

The first command succeeds, while the second reports the script is blocked by policy.

**Answer:** This indicates checking **Execution Policy, signature, and script origin**, not that NTFS denied read access. Use `Get-ExecutionPolicy -List` to inspect active policies; resolve according to approved policy rather than defaulting to `Bypass`.

### Exercise L — Is `noexec` a `chmod` Error?

A `755` script resides on a `noexec` mount. `./tool.sh` is denied.

**Answer:** The file's execute bit is not the sole factor. A `noexec` mount can block direct file execution requests. `bash tool.sh` in some environments may still read and run the code because Bash itself executes elsewhere, **yet this must not be used to bypass policy**. Verify the mount's purpose and approved runtime.

### Exercise M — Why Can Mode `777` Be Dangerous?

A deployment script is run periodically by a privileged service account, but its permissions are `rwxrwxrwx`.

**Answer:** Untrusted users may have permission to **edit its contents**, causing the service account to execute altered code. Broad execute permissions do not fix interpreter errors; design minimal ACLs, ownership, parent directory rights, and modes according to policy.

### Exercise N — If a File Exists and Has `x`, Will It Definitely Run?

```bash
if [ -x ./hello.sh ]; then
  printf 'Executable test passed\n'
fi
```

**Answer:** No. `-x` is only a point-in-time part of permission evaluation. The file might lack a shebang, miss its interpreter, be unreadable, sit on a `noexec` mount, or be blocked by additional policy. Attempt the real operation and inspect stderr and the exit code.

### Exercise O — Using `sudo` to "Fix Permission Denied"?

A script lacks the execute bit; a colleague suggests running `sudo ./hello.sh`.

**Answer:** Do not do this. `sudo` changes the privilege context and increases risk, while the root cause may simply be a missing `u+x` bit or the wrong interpreter invocation. If the script contains unverified code, running it elevated is even more dangerous. Find the cause and obtain proper permissions through approved workflows, never escalating privileges reflexively.


## 21. Self-Check Questions

1. **What does `r` permission on a script file allow?** Allows a process to read the file's contents under applicable access conditions.
2. **What does `x` permission on a script file allow?** Allows requesting the OS to execute the file via the appropriate mechanism; does not guarantee a valid script or interpreter.
3. **Why can `bash ./script.sh` run with mode `644`?** The caller executes Bash and Bash only needs to read the code file; the script file needs no execute bit for this invocation.
4. **Why does `./script.sh` usually fail with mode `644`?** The file lacks the `x` bit for the executing user.
5. **Is a shell script with mode `111` guaranteed to run?** No; the interpreter still needs to read the contents, plus other conditions apply.
6. **What does mode `750` mean?** Owner has `rwx`, group has `r-x`, others have no basic permissions.
7. **How does `chmod u+x` differ from `chmod 777`?** `u+x` only adds execute for the owner, whereas `777` opens read/write/execute for all three categories.
8. **What does the `x` bit on a directory mean?** Allows traversing/looking up entries by name, not executing the directory like a program.
9. **Why can a readable file still fail to open?** Missing traverse permission on a parent directory, ACL/policy restrictions, or file changes.
10. **When is the shebang used?** When the system sees a script requested for direct execution through a shebang-supporting mechanism.
11. **Does `bash script.sh` use the shebang to select Bash?** No; the caller already selected Bash via the command itself.
12. **Does `sh script.sh` guarantee Bash syntax works?** No; `sh` may be a different shell.
13. **Which shell runs `source ./script.sh`?** The current shell; it can modify the caller's variables, functions, and directory.
14. **Does `source` require the `x` bit on the script?** Normally no, since it reads contents, though the file must be readable.
15. **What does exit code `126` usually suggest?** Command was found, yet could not be executed as requested.
16. **What does exit code `127` usually suggest?** Command was not found per command lookup rules.
17. **With `umask 022`, what mode typically results for a file requested as `0666`?** `0644`.
18. **Why is `chmod 777` usually a poor fix?** It grants write access to unintended users, increasing the risk of code tampering.
19. **What error can CRLF cause in a Unix shebang?** The interpreter may be read with a trailing CR character and fail to be found.
20. **What issue can a UTF-8 BOM before `#!` cause?** It prevents the shebang from starting at the beginning of the file where the kernel expects it.
21. **How does a `noexec` mount affect execution?** It can forbid executing files from that mount even if mode includes `x`.
22. **Is `ls -l` enough to describe all Unix permissions?** No; ACLs, mounts, LSMs, process identity, and directory permissions also matter.
23. **What does Git mode `100755` indicate?** A tracked regular file with the executable bit in Git metadata.
24. **What does Git mode `100644` indicate?** A tracked regular file without the executable bit in Git metadata.
25. **On Windows, are NTFS ACLs and PowerShell Execution Policy the same?** No; ACLs control file access, whereas Execution Policy governs loading/running PowerShell scripts.
26. **Does `Get-Content script.ps1` succeeding prove `.\script.ps1` will run?** No.
27. **Does `pwsh -File script.ps1` bypass all security mechanisms?** No; it only specifies the interpreter and how to open the script.
28. **Should you automatically use `sudo` when hitting `Permission denied`?** No; identify the root cause and only elevate through authorized workflows.
29. **Why is a script in a shared writable directory still risky?** Others may replace the entry or its contents depending on directory permissions/ACLs, even if file permissions appear restrictive.
30. **What is the most reliable diagnostic approach?** Identify the invocation mode, process identity, file/directory permissions, interpreter, filesystem policy, and the actual operation's stderr/exit code.

## 22. Pre-Sharing and Pre-Deployment Script Checklist

- [ ] Identified which interpreter the script uses and verified syntax compatibility?
- [ ] If run directly via `./script.sh`, confirmed valid shebang and appropriate executable bit?
- [ ] If invoked via `bash script.sh`, understood that this selects Bash **instead of the shebang**?
- [ ] If using `source`, verified trusted contents and understood effects on the current shell?
- [ ] Distinguished **file read permission**, **file execute permission**, and **parent directory traverse permission**?
- [ ] Checked owner, group, and ACLs when `rwx` mode bits do not fully explain the error?
- [ ] Applied **minimal** permissions (`u+x` or appropriate mode) instead of `777`?
- [ ] Checked shebang, `PATH`, and interpreter presence in the real runtime environment?
- [ ] Saved text files with appropriate line endings/encoding, especially when moving from Windows to Linux?
- [ ] Checked filesystem/`noexec` mounts and security policies when the execute bit is set yet execution fails?
- [ ] If tracked by Git, confirmed `100644` vs `100755` mode per the workflow?
- [ ] Verified executable bits in the **CI artifact/checkout**, not only the local working tree?
- [ ] On Windows, distinguished NTFS ACLs from PowerShell Execution Policy?
- [ ] If downloaded from the network, verified origin, signature, and security requirements before running?
- [ ] Avoided unnecessary privilege escalation with `sudo`, recursive chown/chmod, or disabling policies?
- [ ] Checked **write** permissions on both the script and its parent directory to prevent unintended code modification?
- [ ] Read stderr and exit codes instead of guessing from the phrase `Permission denied` alone?
- [ ] Tested with the user, shell, container, mount, and CI runner **matching production**?
- [ ] Verified the script does not log secrets or alter/delete data beyond authorized scope?
- [ ] Understood that `test -r`/`test -x` are point-in-time checks, not substitutes for real error handling?

**Summary:** For Unix scripts, **reading** and **executing** are two distinct permissions. `bash script.sh` requires the interpreter to read the code, whereas `./script.sh` usually requires the execute bit, a valid shebang/interpreter, and access along the entire path. Directory permissions, ACLs, `noexec` mounts, Git executable bits, and line endings can decide the outcome even when the mode looks right. On Windows, evaluate **NTFS ACLs and PowerShell Execution Policy** rather than copying Unix `chmod`. Grant minimal permissions, choose consistent invocations, inspect stderr/exit codes, and run only scripts from verified sources for safe, easily verifiable automation.
