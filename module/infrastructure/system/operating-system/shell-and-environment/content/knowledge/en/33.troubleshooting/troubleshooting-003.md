# Comparing Working Directory and Process Identity

> **Chapter:** Troubleshooting  
> **Module:** OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT — master the command-line environment across shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes; practice scripting, process control, PATH configuration, and distinguishing Bash from PowerShell for safe, testable automation.

## 1. Learning Objectives

After completing this lesson, you can:

1. Determine the **current working directory (CWD)** of a process and distinguish it from the script directory, executable directory, `HOME`, or the default directory in an IDE.
2. Explain why a command using relative paths can run in a terminal yet fail when invoked from cron, CI, a service, a container, or another application.
3. Distinguish `pwd`, `$PWD`, `pwd -L`, and `pwd -P` when paths contain symbolic links.
4. Distinguish **PID, PPID, process group, session ID**, executable path, and process name; avoid equating PID with user identity.
5. Verify **UID/EUID/GID/supplementary groups** on Unix; understand the limitations of `whoami`, `id`, and permission checks.
6. Know that Windows/PowerShell uses **process tokens**, user identity, working directories, and provider locations, with rules different from Unix.
7. Compare parent/child process environments and explain the inheritance of CWD, environment, file descriptors, permissions, and how launchers decide the executable.
8. Use observation tools such as `pwd`, `ps`, `id`, `/proc/PID/cwd` (Linux), and PowerShell/.NET/Python within authorized scope and permissions.
9. Design a **minimal, secret-free diagnostic record** that reproduces path, permission, and wrong-version execution errors.
10. Practice labs that **only create temporary processes/directories owned by yourself**, without interfering with other people's processes or sensitive files.

**Context:** A program can run the exact executable and receive the exact arguments yet still read the wrong file because its CWD differs, or read the right file yet fail because the **process's effective permissions** differ from the account in the terminal. Do not conclude the root cause from a single "No such file" or "Permission denied" error line without checking **CWD + executable + identity + permission + environment**.

## 2. Five Concepts That Must Be Separated During Investigation

~~~text
                   Command entered or job triggered
                                  |
                                  v
                       Launcher / parent process
                                  |
             +--------------------+---------------------+
             |                    |                     |
             v                    v                     v
       Assigned CWD       Process credentials    Environment + argv
             |                    |                     |
             +--------------------+---------------------+
                                  |
                                  v
                       Running child process
                                  |
                +-----------------+-----------------+
                |                 |                 |
                v                 v                 v
          Relative paths      File permissions    Command lookup
          resolved from CWD    per effective ID    PATH/executable
~~~

| What Needs Verification | Question | Should Not Be Confused With |
|---|---|---|
| **CWD** | Where is the process resolving relative paths from? | Script file location, `HOME`, executable location. |
| **Script path** | Where did the loader/shell read the script contents from? | CWD; `$0` is not guaranteed to be the canonical path. |
| **Executable identity** | Exactly which program/release is running? | Just a basename like `python` or `node`. |
| **Process identity** | What are the process's PID/PPID and lineage? | Username, group, file owner. |
| **Security identity** | Under which user/group/token/permissions does the process run? | Logged-in account shown in another terminal. |

An error can only be explained when knowing the **specific target**: which process, on which machine/container, at which time, and which file/path is being accessed.

### 2.1. A Relative Path Depends on CWD

Suppose a program opens `./config/app.yml`:

~~~text
CWD = /srv/project
    ./config/app.yml -> /srv/project/config/app.yml

CWD = /tmp/job-run
    ./config/app.yml -> /tmp/job-run/config/app.yml
~~~

This is a path illustration, **not two verified existing files**. The exact same path string can point to different objects, or not exist at all, when CWD changes.

### 2.2. One User Does Not Mean One PID

One account can have hundreds of processes, and one process can spawn children. A PID is only a **process identifier within a PID namespace at a point in time**, not an immutable ID across machines or namespaces. Once a process exits, its PID can be reused.

### 2.3. A PID Does Not Prove Permission to Open a File

The ability to open a file also depends on effective credentials, group memberships, ACLs, execute/search permissions on parent directories, mount options, sandbox/mandatory access controls, and the time of check. **Do not infer permissions solely from a PID or username.**

## 3. How Is CWD Inherited and Changed?

### 3.1. Per-Process CWD Concept

On Unix-like systems, each process has a **current working directory** tracked by the operating system. When a process executes `open("relative/path", ...)` or a shell handles `./script.sh`, relative paths are usually resolved from that process's CWD; some APIs can use an explicit directory descriptor/base path.

A process created from a parent usually starts with a CWD **inherited from the parent**, unless the launcher/parent intentionally sets a different directory. CWD is **process state**, not merely the `PWD` variable.

### 3.2. `cd` Changes Only the CWD of the Running Shell

~~~sh
pwd
cd /tmp || exit 1
pwd
~~~

The `cd` command changes the CWD of the **shell executing it**. If done in an interactive terminal, all subsequent commands in that same shell are affected. If run inside a child script/subshell, the parent shell's CWD normally does not change.

### 3.3. `cd` in a Subshell to Avoid Affecting the Caller

~~~sh
printf 'parent-before=[%s]\n' "$(pwd)"
(
    cd /tmp || exit 1
    printf 'child=[%s]\n' "$(pwd)"
)
printf 'parent-after=[%s]\n' "$(pwd)"
~~~

**Expected:** `parent-before` and `parent-after` show the same path; `child` shows `/tmp`. The lab only changes CWD inside the subshell and modifies no data under `/tmp`. If `/tmp` does not exist on the system, substitute a temporary directory you own.

### 3.4. The `PWD` Environment Variable and OS CWD Are Not the Same Thing

In many Unix shells, `PWD` is maintained as a variable describing the current directory, usually along the **logical** path (which may preserve symlinks). Yet a process still has a CWD even if `PWD` is removed from the environment, and code can set an inaccurate `PWD` variable:

~~~sh
(
    PWD='/not/the/actual/cwd'
    printf 'variable=%s\n' "$PWD"
    printf 'os-derived physical pwd='
    pwd -P
)
~~~

**Do not use `$PWD` as the sole evidence** of actual CWD if you suspect the variable was modified or the process was started via another launcher. Use the `getcwd` API or shell `pwd -P` to cross-check when in doubt.

### 3.5. `HOME` Does Not Automatically Equal CWD

`HOME` is the home directory path per environment or user account mechanism; a new shell might start in `HOME`, yet not every process does. Cron, service managers, IDEs, containers, and `subprocess.run(cwd=...)` may start in different directories. **Do not fix CWD bugs by arbitrarily assigning `HOME`.**

## 4. Logical Paths, Physical Paths, and Symbolic Links

### 4.1. Why Can One Directory Have Two Names?

Suppose `/home/team/current` is a symlink to `/srv/app/releases/v42`. Someone might run:

~~~sh
cd /home/team/current
pwd -L
pwd -P
~~~

Illustrative output:

~~~text
/home/team/current
/srv/app/releases/v42
~~~

`pwd -L` describes the **logical working directory**, whereas `pwd -P` attempts to describe the **physical directory** after resolving symlinks. Output depends on filesystem state and host paths. Do not infer from the example that these directories exist on your machine.

### 4.2. `PWD` and `pwd` Can Differ

`$PWD` is usually maintained by the shell along the logical path. POSIX `pwd` has `-L` and `-P` options, yet default behavior and how the shell/utility interprets `PWD` depend on the implementation. When testing, record **both**:

~~~sh
printf 'PWD-variable=[%s]\n' "${PWD-unset}"
printf 'logical='
pwd -L
printf 'physical='
pwd -P
~~~

Output containing newlines in paths can make line-based text logs hard to parse; use structured logging/escaping appropriate when outputting machine-readable data.

### 4.3. `.` and `..` Do Not Always Give the Same Physical Path

When a logical path traverses a symlink, `cd ..` in a shell may follow logical rules differing from how the OS resolves `..` on physical paths. POSIX `cd -L` and `cd -P` provide corresponding handling. Do not build security logic by concatenating `/../` and treating that as safe canonicalization.

### 4.4. Directory Renamed or Deleted While in Use

A process can continue holding a directory handle/CWD pointing to a directory that was renamed or unlinked (depending on OS/filesystem). `pwd` or `getcwd()` may error; Linux `/proc/PID/cwd` may display a `(deleted)` suffix. This **differs** from the case where the process actually runs in `/`. Do not rush to run cleanup before collecting evidence.

### 4.5. Resolving Symlinks Alone Is Not Security

Symlinks/paths can change between checking and opening a file. For sensitive operations, running `pwd -P` and then concatenating paths does not eliminate race conditions. Use file APIs based on directory descriptors or sandboxes/permissions suited to the threat model.

## 5. Script Directory Is Not Working Directory

### 5.1. Three Paths with Different Roles

~~~text
Script file:         /opt/app/bin/report.sh
Current directory:  /srv/workspace
Executable for sh:  /bin/sh

Command executed:   sh /opt/app/bin/report.sh
Relative read:      ./input.csv
Resolved read:      /srv/workspace/input.csv
~~~

The shell reads the script at `/opt/app/bin`, yet the command inside resolves `./input.csv` relative to **CWD**, not the directory containing the script.

### 5.2. `$0` Is Not Automatically an Absolute/Canonical Path

~~~sh
#!/bin/sh
printf 'argv0=[%s]\n' "$0"
printf 'cwd=[%s]\n' "$(pwd)"
~~~

If invoked as `sh ./report.sh`, `$0` may be `./report.sh`; through a symlink/wrapper it may differ. `$0` **does not guarantee** the physical script directory across all invocation styles.

### 5.3. Choose an Explicit Path Policy

| Design | Usage | When to Use |
|---|---|---|
| **CWD-based** | `./input.csv` from caller-supplied CWD | CLIs operating on the current project directory. |
| **Explicit path** | `--config /abs/config.yml` | CI/services needing deterministic config. |
| **Script-relative asset** | Locate resources bundled with source | Bundles with assets next to scripts, requiring symlink/loader handling. |

Do not force every script to `cd` to its script directory: doing so can break a CLI contract that intentionally reads input relative to CWD.

### 5.4. When You Need the Script's Path

Bash has `BASH_SOURCE`, which is useful when a file is being executed or sourced, yet it is **Bash-specific** and requires considering symlinks. POSIX sh lacks a universal expression to find the physical script path across every invocation type. For portability, prefer **passing explicit resource paths** to the tool.

### 5.5. Relative Output Also Depends on CWD

`>run.log` and `mkdir output` write under directories depending on where the launcher started. Before automation performs write operations, check the **resolved destination** and permissions; do not "debug by trial" by writing directly to a production filesystem.

## 6. PID, PPID, Process Group, and Session

### 6.1. These Fields Do Not Have the Same Meaning

| Term | Meaning | Question Answered |
|---|---|---|
| **PID** | Process identifier within a PID namespace | Which process is being observed? |
| **PPID** | Parent process identifier at observation time | Who is the current parent? |
| **PGID** | Process group identifier on Unix | Which job/process group does the process belong to? |
| **SID** | Session identifier on Unix | Which session does the process belong to? |
| **UID/EUID** | Real/effective user IDs | Under which identity are Unix permissions evaluated? |
| **GID/EGID** | Real/effective group IDs | Relevant group permissions? |

A process having **PID 1234** does not mean its user ID is **1234**. `ps` normally displays a subset of these fields, depending on options and implementation.

### 6.2. `$$` and `$PPID` Have Shell-Specific Limitations

In POSIX sh, `$$` represents the shell PID per special parameter semantics; in some subshell contexts, `$$` still reflects the original shell's value rather than the new child process's kernel PID. `PPID` is a common variable in Bash, yet it is **not a POSIX shell special parameter**.

~~~sh
printf 'shell-dollar-dollar=%s\n' "$$"
~~~

To determine a specific child's PID, use launcher APIs like `subprocess.Popen.pid`, `Process.pid()`, `child.pid`, or verified OS tools; do not infer it from `$$` inside a complex pipeline/subshell.

### 6.3. PIDs Can Be Reused

After a process terminates, the OS can reassign that PID to another process. Logs need **host/namespace, timestamp, and start time** if you want to correlate a past process. On Linux, start time in `/proc/PID/stat` can be used, though the format requires careful parsing. **Do not kill or modify processes based solely on an old PID.**

### 6.4. The Parent May Have Changed

When a parent exits before its child, the OS can reparent the orphan to `init` or a subreaper, depending on platform/namespace. Thus the PPID in a current snapshot is not necessarily the original creator; to investigate, capture the process tree right when the error occurs.

### 6.5. Process Name Is Not Executable Identity

The name displayed in `ps` can be truncated, be a generic basename like `python`, or be altered by a wrapper. The command line can also be modified/hidden per OS. Cross-check **executable path, PID, launch time, and owner** as permissions allow.

## 7. User and Group Identity on Unix

### 7.1. Real/Effective/Saved Identity

A Unix process can have a real UID, effective UID, saved set-user-ID, and corresponding groups. In typical permission checks, **effective credentials** play a key role, yet Linux also has filesystem UID/GID and capabilities, ACLs, namespaces, and mandatory access control. Do not model all permissions using a single `USER` column.

### 7.2. What Do `id` and `whoami` Tell You?

~~~sh
id
id -u
id -g
id -G
whoami
~~~

Normally `id -u` returns the effective UID; `id -g` returns the effective GID; `id -G` lists group IDs. `whoami` gives the effective user's name per the user database; if the name/identity mapping service fails, one command may print numbers while another errors. None of these commands change process permissions.

### 7.3. Do Not Confuse Username with Home Directory

`$USER`, `$LOGNAME`, or `$HOME` may be set by a launcher and are not authoritative proof of **effective UID**. Processes under `sudo`, service identities, containers, or processes that switched UID can have environment variables differing from actual identity. When needed, compare `id` against variables only to **spot discrepancies**, not treating the variable as real permissions.

### 7.4. File Access Checks the Entire Path

To open `/srv/data/input.txt`, in addition to file permissions, the process needs **search/traverse** permission on parent directories. A file with mode `r--` can still be inaccessible because a parent directory lacks execute/search permission. POSIX ACLs, mount policies, and namespaces also apply.

### 7.5. File Owner Is Not Process Owner

`ls -l` or `stat` shows the owner of the **file**, not the security identity of the process opening it. `ps` or `id` gives process/identity data, not the file's ACL policy. Both sides are needed to explain `EACCES`.

### 7.6. Caution with Setuid and Elevated Privileges

Set-user-ID executables can run with an effective UID different from the real UID. Certain OSes/filesystems, mount flags, or interpreter scripts have specific rules. **Do not blindly use setuid, `sudo`, `su`, or `chmod` to fix diagnostic errors**; first determine exact identity and minimum required permissions.

## 8. Unix: A Non-Destructive Diagnostic Command Set

### 8.1. Measuring Information Inside the Current Shell

~~~sh
printf 'cwd-logical='; pwd -L
printf 'cwd-physical='; pwd -P
printf 'shell-pid=%s\n' "$$"
printf 'user-identity='; id
printf 'home-configured=%s\n' "${HOME-unset}"
printf 'pwd-env=%s\n' "${PWD-unset}"
~~~

These commands modify no files. They are useful for a small snapshot. However, `HOME`/`PWD` can reveal internal paths; avoid posting logs to public places unnecessarily.

### 8.2. Observing a Target PID with `ps`

On many Unix systems:
~~~sh
ps -p "$$" -o pid,ppid,user,comm
~~~

The field set and `ps -o` syntax are not uniform across all Unixes, so **check the host's help/man page**. On Linux, the `comm` field can differ from the executable filename or full command. When `ps` is absent in minimal images, use application APIs or built-in tools rather than installing packages on production machines just to run a lab.

### 8.3. Comparing `cwd` Between Parent and Child

~~~sh
printf 'parent-cwd='; pwd -P
(
    printf 'subshell-cwd='; pwd -P
    printf 'subshell-id='; id -u
)
printf 'parent-after-cwd='; pwd -P
~~~

CWD results usually match when the child does not `cd`. `$$` printed inside a subshell **is not guaranteed** to be the subshell's own OS PID; the lab does not use it to assert PID.

### 8.4. Reading the Exit Code Immediately After the Command Under Investigation

~~~sh
if command -v pwd >/dev/null 2>&1; then
    printf 'pwd command available\n'
else
    printf 'pwd missing\n' >&2
fi
~~~

If you need to preserve the exact status, avoid printing `printf` or running another command before reading `$?` because this special parameter will be updated. When `set -e` is active, place checks that can fail inside `if` or a clearly designed error-handling flow.

### 8.5. Do Not Dump Entire Environments and Process Command Lines

`env`, `set`, `ps -ef`, or `/proc/PID/environ` can contain tokens, passwords, or sensitive command arguments. Collect only **necessary fields**, with filtering/redaction and proper log access controls. Do not publish raw snapshots of other processes.

## 9. Linux `/proc`: Observing the Right Process, Right Namespace

### 9.1. `/proc` Is Not a POSIX Interface

On Linux with mounted procfs, `/proc/PID` provides process information. These paths **do not exist on all Unix/macOS/Windows systems**, and in restricted containers/hosts may not be mounted or may be governed by `hidepid`, permissions, and ptrace access policies.

| Linux Path | Common Meaning | Notes |
|---|---|---|
| `/proc/self/cwd` | Symlink to the CWD of the **reading** process | `self` changes depending on the process calling `readlink`. |
| `/proc/PID/cwd` | Symlink to the CWD of the specified PID | May be denied across users/namespaces. |
| `/proc/PID/exe` | Symlink to the PID's executable | May show `(deleted)` or be unreadable. |
| `/proc/PID/status` | Name, PID, PPID, partial UID/GID, namespaces/capabilities | Linux-specific text format, not a general process credential API. |
| `/proc/PID/cmdline` | argv as NUL-separated bytes | May be empty/modified by process, may contain secrets; do not print blindly. |
| `/proc/PID/environ` | Environment bytes of the process | Sensitive, restricted permissions, may not reflect all runtime changes. |
| `/proc/PID/stat` | Many statistical fields, including process start time | Field parsing is tricky because `comm` in parentheses can contain special characters. |

### 9.2. Illustrative Command to View the Shell's Own CWD

~~~sh
# Linux with /proc and readlink:
printf 'target-pid=%s\n' "$$"
readlink "/proc/$$/cwd"
~~~

This is only an observation. If the shell runs in a subshell/function or another `readlink` process, note that `$$` may not be the OS PID of the intended process. In simple labs, `$$` usually refers to the current shell.

### 9.3. Subtlety of `readlink /proc/self/cwd`

If you run:
~~~sh
readlink /proc/self/cwd
~~~
then `/proc/self` is resolved by Linux according to the **PID of the `readlink` process itself**, not the parent shell PID; CWD usually matches the shell if `readlink` inherits `cwd`. If parent/child changed `cwd`, you must specify the target PID to observe. This is especially important when debugging applications that spawn children with separate working directories.

### 9.4. Permission to Read `/proc` Does Not Mean Permission to Modify a Process

Someone might see certain process metadata yet lack permission to read the environment, executable symlink, or CWD of another process. Query failures can stem from permissions, `hidepid`, namespaces, or the process having exited. Do not use `sudo` to bypass permissions without an authorized requirement/policy.

### 9.5. Process Disappears Between Two Observation Commands

~~~text
T0: ps finds PID 4201
T1: process 4201 exits
T2: readlink /proc/4201/cwd reports no such file
~~~

This is a normal race, not proof of an empty CWD. For short-lived processes, instrument directly inside the program or use process handles/events instead of manual polling.

### 9.6. Linux Namespaces Give the Same PID Different Meanings

Inside a container, a reported PID can differ from the PID on the host, depending on PID namespace configuration. Only compare PIDs when knowing **which namespace** you are in. Similarly, mount namespaces can make `/srv/app` inside a container point to a different filesystem tree than on the host; the same path string does not prove the same file.

## 10. macOS, BSD, and Systems Without `/proc`

### 10.1. Linux procfs Is Not Available by Default

On macOS, many observations rely on `ps`, `lsof` (if installed/permitted), `launchctl`, Activity Monitor, or system APIs. BSD variants have their own tools and flags. A Linux recipe using `readlink /proc/PID/cwd` **is not a portable POSIX recipe**.

### 10.2. Read Host Documentation Before Using a `ps` Flag

`ps -o pid,ppid,uid,euid,comm` is fairly common, yet field names/output width and commands to get process CWD **vary by implementation**. Pick verified options; do not confuse the command-name column with the absolute executable.

### 10.3. `lsof -a -p PID -d cwd` Can Be Useful

On systems with `lsof`:
~~~sh
# Use only for PIDs of processes you own and are authorized to observe:
# lsof -a -p <PID> -d cwd
~~~

Output can show CWD or file descriptor info, yet `lsof` is not part of a minimal POSIX shell toolchain. The command may be missing, blocked by permissions, or display an unexpected path due to symlinks/mounts. Treat it as a **supporting tool**, not the sole check.

### 10.4. A Snapshot from `ps` Does Not Show CWD History

A process can call `chdir` multiple times in its lifetime. Point-in-time inspection commands tell only the **current** CWD; if an error happened earlier, you need logs at the exact file-opening code or authorized tracing, rather than inferring history from a post-error snapshot.

### 10.5. BSD/GNU Utility Flags Also Affect Diagnostics

`stat`/`readlink`/`ps` have flag differences across GNU/BSD. A portable diagnostic script must restrict itself to tested flags or have platform-specific branches. Do not edit server PATH just to use another utility version.

## 11. Shells, Functions, `source`, Subshells, and Pipelines

### 11.1. Same Shell Code, CWD and Identity Can Differ

| Execution Form | Where Does Code's CWD Start? | Whose CWD Can Be Changed? |
|---|---|---|
| `. ./config.sh` / `source` in Bash | Calling shell's CWD | **Current** shell; sourced file may run `cd`. |
| `./script.sh` via shebang | Parent CWD passed to child | Script process; does not change parent CWD. |
| `sh script.sh` | Parent shell's CWD | Child shell; shebang does not decide parser. |
| `( cd dir; cmd )` | Starts from calling shell's CWD | Subshell/child itself, not calling shell. |
| `cmd1 | cmd2` | Depends on how shell creates pipelines | Pipeline processes; do not rely on variable/cwd changes propagating back to parent. |
| `cmd &` | Inherits CWD when child spawns | Background child, not parent shell. |

### 11.2. Why Can `source` Alter a Diagnostic Session?

~~~sh
# A sourced file containing 'cd /somewhere' changes the current shell's CWD.
# DO NOT source a file from an untrusted source.
~~~

Sourced files can also modify `PATH`, options, traps, and variables. Before diagnosing, do not "try to fix" by sourcing a user's entire profile: you will alter the very conditions you are investigating.

### 11.3. Bash Functions and Local Scope Do Not Change CWD Rules

In Bash, `local` helps isolate variables to function scope, yet `cd` inside a function still changes the running shell's CWD. POSIX does not guarantee the `local` keyword. If a function needs to work temporarily in another folder, use a subshell body or `pushd/popd` **if the chosen shell supports them**, with error handling.

### 11.4. Pipeline Subshells Prevent State From Propagating Back

~~~sh
count=0
printf '%s\n' a b | while IFS= read -r line; do
    count=$((count + 1))
done
printf 'count-after=%s\n' "$count"
~~~

Under POSIX, pipeline execution uses a subshell environment; some shells have extensions running the last segment in the current shell. Do not rely on `count` changing in the parent. Similarly, `cd` inside a piped loop generally cannot be used portably to change the parent's CWD.

### 11.5. `$$` in a Sourced Shell Differs from an Actual Child Shell

When sourcing a file, `$$` still describes the sourcing shell; when running a script via `sh file`, the child shell has its own PID. However, `$$` in subshell contexts has shell-specific rules, so inspect parent/child APIs when precision is required.

## 12. PATH, Executable Path, and User Context

### 12.1. Command Names Are Resolved in the Calling Process's Environment

~~~sh
command -v sh
command -v python3
command -v node
~~~

The results reflect PATH and shell lookup at **observation time**, not necessarily the executable used earlier by a CI/service/Java wrapper. Aliases, shell functions, and command caching also cause results to differ between interactive and non-interactive shells.

### 12.2. Running the Wrong Tool Can Look Like a CWD/Permission Bug

A `python` in `/home/dev/venv/bin` can use different packages/configs than `/usr/bin/python3`. A `node` or `java` wrapper can change CWD or environment before invoking the program. Verify:

1. Actual executable path.
2. Version/capabilities.
3. Working directory at the time input is processed.
4. Child UID/EUID or process token.
5. Necessary environment keys (log only approved names, never raw secrets).

### 12.3. Shell Startup Files Create Different States

An interactive login shell may read `.profile`/`.bashrc` depending on shell/mode; cron/services/CI usually do not. In Bash, `BASH_ENV` can affect non-interactive Bash. Do not say "same user so same PATH/CWD": the launcher can change both.

### 12.4. A Shebang Does Not Guarantee the Script Runs the Right Shell

If invoked via `sh script.sh`, the specified caller shell can ignore the shebang. If executed directly as `./script.sh` on Unix, the OS normally uses the interpreter from the shebang (given execute bit and proper line endings). Investigate parser mismatches alongside CWD/identity rather than relying solely on the `.sh` extension.

### 12.5. "Permission Denied" Has Multiple Sources

Missing execute permission on the executable, missing search permission on a parent directory, a `noexec` mount, ACL/SELinux/AppArmor, missing permissions on the input file, or an inaccessible interpreter in the shebang can all produce similar errors. Pinpoint the **specific point of failure** instead of running `chmod 777`.

## 13. Launchers: Terminal, Cron, Service, CI, Container

### 13.1. Each Launcher Can Choose a Different CWD/Identity

| Launcher | Where CWD Can Come From | Where Identity Can Come From |
|---|---|---|
| Terminal shell | Current directory when invoked | Terminal's user/session/privilege. |
| Cron | Scheduler defaults or command running `cd` itself | Account owning the crontab, or system config. |
| systemd service | `WorkingDirectory=` or service manager default | `User=`, `Group=`, and security policy. |
| CI job | Checkout/workspace and step working-directory config | Runner account/container identity. |
| Docker/container | Image `WORKDIR` + runtime override | Image `USER` + runtime override, user namespace/rootless. |
| Kubernetes workload | Container `workingDir` / image defaults | `securityContext.runAsUser`, `runAsGroup`, groups, and policy. |
| Windows service | Service process startup/host | Service account/token, not equivalent to console user. |
| IDE/debugger | Project/run configuration | IDE account and elevated/non-elevated config. |

Each row shows **common possibilities**, not immutable defaults. You must check actual configuration or log safely right **inside the target process**.

### 13.2. Cron Does Not Necessarily Source `.bashrc`

A script that runs in an interactive terminal may fail under cron because aliases, PATH, `HOME`, or CWD differ. You should declare absolute executables, `cd` to a valid workspace if the workflow requires it, provide a minimal PATH, and log exit/errors appropriately.

### 13.3. systemd `WorkingDirectory` and `User` Solve Two Different Problems

A service with `WorkingDirectory=/srv/app` can still fail to read files underneath if `User=appuser` lacks permissions. Conversely, having the right permissions with the wrong `WorkingDirectory=` makes relative paths point elsewhere. Inspect both, along with `ExecStart=`, `Environment=`, and security hardening (such as read-only mounts).

### 13.4. CI Checkout Paths Are Not Fixed Across Runners

CI workspace paths can vary with runner OS, container mounts, project names, concurrency, and retries. Use **provider-documented** workspace APIs/variables instead of hardcoding a dev machine path. Do not print all CI environment variables because they may contain secrets.

### 13.5. Launching on Another Machine Is a Different Context

SSH remote commands, container exec, cloud jobs, and task queues have CWD/identity at the **receiving end**, not the local terminal. `pwd` printed before an SSH command speaks only for the local side; instrument the remote side where authorized and avoid interpolating external data into shell code via `ssh host "..."`.

## 14. Containers, Namespaces, and Rootless Execution

### 14.1. Same Path String Does Not Guarantee Same Filesystem Object

~~~text
Host:       /srv/app/config.yml   -> file A
Container:  /srv/app/config.yml   -> file B or mounted to file A
~~~

Containers have their own mount namespace/root filesystem; mapping depends on bind mounts, volumes, and image layers. Do not infer from `pwd` inside a container that you are standing in the same host directory.

### 14.2. Dockerfile `WORKDIR` Is Configuration for Image/Runtime

`WORKDIR /app` in a Dockerfile sets the working directory for subsequent instructions and the corresponding runtime default unless overridden. `docker run -w` or orchestrator settings can change it. Do not modify Dockerfiles or volumes just to run diagnostic labs.

### 14.3. Container Root Is Not Always Host Root

A container can display `uid=0(root)` while running in a user namespace, rootless mode, or with restricted capabilities/mount permissions. The numeric identity inside is not enough to infer host permissions; you need the user namespace mapping and security policy.

### 14.4. PID 1 Inside a Container Differs from Host PID

When PID namespaces are isolated, a process can be PID 1 inside the container while having a different PID on the host. PPID does not necessarily reflect the host process tree either. Logs should record host/container/namespace identifiers **when permitted** to correlate processes.

### 14.5. Debug Shells via `exec` Are Not the Main Process

`docker exec` or `kubectl exec` launches **a new process**. It does not necessarily share the current CWD of an application that called `chdir` earlier. `pwd` in a debug shell measures the debug shell; to observe the application, instrument inside the application or use authorized OS process-observation APIs.

### 14.6. `chroot` and Restricted Filesystem Views

`chroot` alters the filesystem root view per privilege/policy; it is not by itself a complete security sandbox. Inside CWD/paths may differ from how the host presents them. To compare two files, consider mounts, namespaces, and accessible metadata.

## 15. Windows and PowerShell: Location Differs from Process Identity

### 15.1. PowerShell Provider Location vs OS CWD

In PowerShell, `Get-Location` / `$PWD` returns the `PathInfo` of the current provider's location. If you are in `HKCU:` (Registry), that is not a valid filesystem CWD for native executables. .NET `[Environment]::CurrentDirectory` represents the **process's filesystem working directory**.

~~~powershell
Write-Output ('PowerShell location: ' + (Get-Location).Path)
Write-Output ('Process filesystem CWD: ' + [Environment]::CurrentDirectory)
Write-Output ('PowerShell PID: ' + $PID)
~~~

If the location is a filesystem folder, the two paths may match; do not assume they always match, especially when using multiple providers/hosts.

### 15.2. `$PWD` in PowerShell Is Not `$PWD` in Bash

- POSIX shell/Bash: `PWD` is a variable describing a directory path, usually logical.
- PowerShell: `$PWD` is an automatic variable containing a `PathInfo`.
- PowerShell environment key: `$env:PWD` is an environment entry if present, not the equivalent automatic variable.

Do not copy `printf '%s\n' "$PWD"` from POSIX to PowerShell expecting the same grammar/data types.

### 15.3. `$PID` and `Get-Process`

`$PID` is an automatic variable containing the PowerShell process's PID. `Get-Process -Id $PID` returns a process object, yet does not prove access tokens or permission to open a file. An elevated and unelevated PowerShell session can differ in permissions even under the same username.

### 15.4. Current User Identity via .NET on Windows

~~~powershell
if ($PSVersionTable.PSEdition -eq 'Desktop' -or $IsWindows) {
    $identity = [System.Security.Principal.WindowsIdentity]::GetCurrent()
    Write-Output ('Windows identity: ' + $identity.Name)
    Write-Output ('SID: ' + $identity.User.Value)
}
~~~

Windows PowerShell 5.1 typically has `PSEdition=Desktop`; PowerShell 7 on Windows has `$IsWindows` true. On Unix, do not call `WindowsIdentity`. A Windows username alone is insufficient to conclude a token is elevated; you must inspect groups/privileges and required policies.

### 15.5. `Get-Process` `Path` Is Not the Process's CWD

~~~powershell
Get-Process -Id $PID | Select-Object Id, ProcessName, Path
~~~

`Path`, when obtainable, describes the executable location, **not the process CWD**. PowerShell/.NET lacks a simple cross-platform property that always reads **another process's** CWD; permissions/hosts also restrict querying `Path`.

### 15.6. `Start-Process -WorkingDirectory`

~~~powershell
# ILLUSTRATIVE, run only if tool and test directory are verified.
# Start-Process -FilePath $trustedExecutable -ArgumentList $args -WorkingDirectory $approvedDirectory -Wait
~~~

`-WorkingDirectory` chooses the child's initial CWD. Depending on PowerShell version/OS and `-UseNewEnvironment`/`UseShellExecute`, behavior differs; check `Get-Help Start-Process -Full`. Do not conclude where the child is from the parent's location after it changed.

### 15.7. Windows Access Denied Has Multiple Causes

Windows ACLs, UAC elevation, integrity levels, file locks/sharing modes, access tokens, per-session drive mappings, and virtualization can all have an effect. `Access is denied` is not always the wrong username. A UNC path may be accessible in a console yet fail when a service account lacks network credentials.

### 15.8. .NET `ProcessStartInfo` Defines an Explicit Child Context

Children can be created with `System.Diagnostics.ProcessStartInfo` using `FileName`, `WorkingDirectory`, environment mapping, `UseShellExecute`, and `ArgumentList` (when supported by the runtime). Avoid interpolating user data into `powershell -Command` or `cmd /c` if you only need an executable and separate arguments.

## 16. Python: Measuring `child.cwd`, PID, and Identity via APIs

### 16.1. `os.getcwd()` and `Path.cwd()`

~~~python
import os
from pathlib import Path

print("cwd:", os.getcwd())
print("pathlib-cwd:", Path.cwd())
print("pid:", os.getpid())
print("ppid:", os.getppid())
~~~

`os.getcwd()` queries the CWD of the current Python process. `Path.cwd()` is the `pathlib` interface; both describe CWD, not the directory containing the Python script. `os.getppid()` is OS-dependent and PPID can change due to reparenting; do not use it as an immutable ID.

### 16.2. `__file__` and `sys.executable` Are Two Different Paths

~~~python
import os
import sys
from pathlib import Path

print("cwd:", os.getcwd())
print("python-executable:", sys.executable)
if "__file__" in globals():
    print("source-file:", Path(__file__).resolve())
~~~

`sys.executable` usually indicates the running interpreter, whereas `__file__` (when present) is the source module/file path. With `python -c`, notebooks, or embedded interpreters, `__file__` may not exist. `Path(__file__).resolve()` also follows symlink/filesystem rules; it does not guarantee the same path the launcher used.

### 16.3. `subprocess.run(cwd=...)` Selects the Child's CWD

~~~python
import os
import subprocess
import sys
import tempfile

source = "import os,sys; print('cwd=' + os.getcwd()); print('pid=' + str(os.getpid()))"

with tempfile.TemporaryDirectory(prefix="cwd-study-") as scratch:
    result = subprocess.run(
        [sys.executable, "-c", source],
        cwd=scratch,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=5,
        check=False,
    )
    print("parent-cwd:", os.getcwd())
    print("child-output:", result.stdout.strip())
    print("child-exit:", result.returncode)
~~~

The child prints `cwd=...cwd-study-...`, while the parent retains its old CWD. `TemporaryDirectory` only creates/deletes a temporary directory owned by the lab; it does not touch anyone else's files. Across OSes, absolute path formatting differs.

### 16.4. Unix Credentials and Windows Tokens Do Not Share the Same API

On Unix:
~~~python
import os
if hasattr(os, "getuid"):
    print("uid:", os.getuid())
    print("euid:", os.geteuid())
    print("gid:", os.getgid())
    print("egid:", os.getegid())
~~~

On Windows, `os.getuid()` is normally absent; use Windows security/token APIs or PowerShell/.NET. Do not attach a fake `user` property to a PID and treat it as a security identity.

### 16.5. `Popen.pid` and Lifecycle

`Popen.pid` is the child's PID from the parent's OS view. Do not keep an old PID and check hours later to decide whether to kill a process. Manage the `Popen` handle, deadlines, `communicate()`, and reap the child per the API; short-lived children may exit before a `ps` command observes them.

### 16.6. `cwd` in the API Can Differ from an Inner Shell's `cwd`

If Python spawns `subprocess.run(["/bin/sh","-c","cd /tmp; ..."], cwd=base)`, the child starts in `base` and then the shell **changes itself** to `/tmp`. Inspecting only the launcher's `cwd=base` input is insufficient to prove CWD at file-open time; instrument inside the target process right before the operation.

## 17. Node.js: `process.cwd()`, `process.execPath`, and `spawn`

### 17.1. Three Different Questions

~~~javascript
console.log("cwd:", process.cwd());
console.log("pid:", process.pid);
console.log("ppid:", process.ppid);
console.log("node-executable:", process.execPath);
console.log("script-argv1:", process.argv[1]);
~~~

`process.cwd()` gives the Node process's CWD, `process.execPath` gives the Node executable path, and `process.argv[1]` usually indicates the executed script (or another value depending on mode/invocation). Do not conflate those three strings.

### 17.2. `__dirname` and `import.meta.url` Differ from CWD

In CommonJS, `__dirname` is the module directory, not process CWD. In ECMAScript modules, `import.meta.url` provides a module URL convertible to a path via `fileURLToPath` when it is a file URL; do not use manual path decoding. Modules imported from elsewhere have their own module locations, while a process has only one CWD at a time.

### 17.3. Spawning a Child with a Fixed `cwd`

~~~javascript
const os = require("node:os");
const fs = require("node:fs");
const path = require("node:path");
const { spawnSync } = require("node:child_process");

const temp = fs.mkdtempSync(path.join(os.tmpdir(), "cwd-demo-"));
try {
  const child = spawnSync(
    process.execPath,
    ["-e", "console.log(process.cwd()); console.log(process.pid)"],
    { cwd: temp, encoding: "utf8", timeout: 5000, shell: false }
  );
  console.log("parent-cwd:", process.cwd());
  console.log("child-cwd-and-pid:", child.stdout.trim());
  console.log("exit:", child.status);
} finally {
  fs.rmdirSync(temp);
}
~~~

The lab creates only an **empty directory** and removes it. `spawnSync` can block the Node event loop while running, so do not use synchronous methods in production request handlers; switch to async `spawn` with listeners, output caps, and deadlines.

### 17.4. `process.chdir()` Changes CWD for the Whole Node Process

`process.chdir(dir)` changes the process CWD, not just the `cwd` of a single async function. In a server handling multiple requests, changing global CWD can cause other requests to read wrong relative paths. Prefer resolving paths against an explicit base or supplying `cwd` to a child process.

### 17.5. Environment and OS Identity

On Unix, `process.getuid()`/`geteuid()` can be used when supported by the API; on Windows they do not exist by default. `process.env.USER` or `USERNAME` is environment data, insufficient to verify access tokens/permissions. Separate OS/user identity logs from env config.

## 18. Java: `user.dir`, `ProcessHandle`, and `ProcessBuilder.directory`

### 18.1. `user.dir` Is Not the JAR/Executable Path

~~~java
import java.nio.file.Path;

public class WhereAmI {
    public static void main(String[] args) {
        System.out.println("user.dir=" + System.getProperty("user.dir"));
        System.out.println("relative-base=" + Path.of("").toAbsolutePath());
        System.out.println("pid=" + ProcessHandle.current().pid());
    }
}
~~~

`user.dir` is a JVM system property for the user working directory per runtime; it is not the directory containing the `.jar` or `java` executable. If native code or process state changes CWD outside Java APIs, `user.dir` might not reflect instant OS state like an authoritative process query. Avoid calling `System.setProperty("user.dir", ...)` to "move" the process; use explicit paths or child working directories.

### 18.2. `ProcessHandle.current().parent()`

In Java 9+:
~~~java
ProcessHandle self = ProcessHandle.current();
System.out.println("pid=" + self.pid());
self.parent().ifPresent(parent ->
    System.out.println("ppid=" + parent.pid()));
~~~

`parent()` returns an `Optional` because the parent may no longer exist or the OS may not supply the information. `ProcessHandle` is not blanket permission to control other processes.

### 18.3. `ProcessBuilder.directory()` Sets the Child's Working Directory

~~~java
import java.io.File;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

public class ChildWorkingDir {
    public static void main(String[] args) throws Exception {
        Path temp = Files.createTempDirectory("java-cwd-demo-");
        try {
            String javaExe = Path.of(
                System.getProperty("java.home"), "bin",
                System.getProperty("os.name", "").startsWith("Windows")
                    ? "java.exe" : "java"
            ).toString();

            ProcessBuilder builder = new ProcessBuilder(javaExe, "-version");
            builder.directory(temp.toFile());
            builder.inheritIO();
            Process child = builder.start();

            if (!child.waitFor(10, TimeUnit.SECONDS)) {
                child.destroyForcibly();
                child.waitFor();
                throw new IllegalStateException("child timeout");
            }
            System.out.println("parent-user.dir=" + System.getProperty("user.dir"));
            System.out.println("child-start-cwd-set=" + temp);
            System.out.println("child-exit=" + child.exitValue());
        } finally {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

The lab uses Java 11+ and creates **an empty temporary directory**; `java -version` does not print CWD itself, so `child-start-cwd-set` is the value **set by the launcher**, not an actual measurement from inside the child. If you need to prove CWD took effect, run a child program that **prints `os.getcwd()`/`process.cwd()`** or logs from inside the child. `Files.deleteIfExists(temp)` only succeeds while the lab directory remains empty.

### 18.4. Java `user.name` Is Not the Effective Process Token

`System.getProperty("user.name")` is usually the username per JVM/OS properties, not a full representation of effective permissions, supplementary groups, Linux capabilities, or Windows access tokens. For authorization/permission errors, use proper target OS/security APIs and run under the designed identity.

### 18.5. Do Not Forget stdout/stderr and Lifecycle

If Java `ProcessBuilder` creates pipes for stdout/stderr, the parent process needs to read/redirect both while the child runs; calling `waitFor()` before draining can deadlock. The example uses `inheritIO()` because no capture is needed. This constraint is **independent** of having chosen the right CWD and identity.

## 19. Comparing Evidence: Ordered Diagnostic Workflow

### 19.1. Collecting at the Right Moment

Before the failing operation (e.g., opening a file), instrument **the exact executing process** to record:

1. Timestamp and host/workload ID if authorized.
2. PID and PPID (or parent handle, when available).
3. Logical/physical CWD or OS-derived CWD.
4. Resolved absolute path of the target file (redact sensitive paths when logging).
5. Executable/interpreter path and version.
6. Effective user/group/token identity per OS.
7. Result of file exists/permissions check under the **same identity**.
8. Exit code/error code from the actual operation.

For sensitive data, log fields/booleans/abstract path roots instead of printing raw secrets/arguments.

### 19.2. Decision Tree to Classify Errors

~~~text
                 Automation reports file-open / command error
                                   |
                                   v
                       Which process actually failed?
                                   |
             +---------------------+----------------------+
             |                                            |
       Child failed to start                        Child already ran
             |                                            |
             v                                            v
   Executable path, shebang,                         Measure CWD in child
   PATH, permission, loader                          + resolve relative path
             |                                            |
             v                                    +-------+--------+
       If spawn succeeds                          |                |
              ...                            File missing     File present
                                                  |                |
                                                  v                v
                                         CWD, mount, path    Effective UID/token,
                                         case, symlink       ACL, dir search,
                                                             file lock, policy
                                                                   |
                                                                   v
                                                      App-specific validation
                                                      + I/O/exit details
~~~

### 19.3. One Change per Turn

If a script fails in CI yet passes in a terminal, do not simultaneously `cd`, switch users, edit PATH, install tools, and grant 777 permissions. Use A/B testing:

- Baseline recording CWD, PID, executable, identity.
- Fix CWD while holding identity/executable constant.
- Fix executable while holding CWD/identity constant.
- Fix authorized identity while holding CWD/executable constant.
- Inspect outputs/postconditions and pinpoint the difference causing the error.

When a change resolves the error, verify **it is the root cause** rather than a workaround causing the process to access a different unintended resource.

### 19.4. Separating Observed Facts from Hypotheses

| Statement | Category | Meaning |
|---|---|---|
| "Process reports cwd is /srv/work" | Observation | Verifiable at log time. |
| "Script resides in /opt/bin" | Observation | Does not imply CWD. |
| "Wrong cwd caused config missing" | Hypothesis | Must check resolved target and existence. |
| "PID 1 proves it is host init" | False when namespaced | Requires namespace context. |
| "USER=root means permission everywhere" | Unreliable | Environment variables and OS permissions differ. |

### 19.5. Watch Out for TOCTOU Bugs

A file passing `-e` at check time is not guaranteed to still exist when the real command opens it. When filesystems have concurrent writers/symlinks, use file descriptors and APIs with appropriate access policies; taking an `ls -l` snapshot alone and concluding forever is insufficient.

## 20. Diagnostic Matrix: Symptoms and Required Evidence

| Symptom | First Hypothesis | Minimum Evidence | What Not to Do |
|---|---|---|---|
| `No such file or directory` opening relative path | Different CWD, missing file, case mismatch | Child CWD, resolved target, filesystem view | Assign random `HOME`. |
| `Permission denied` reading file | Effective UID/GID, ACL, or directory traverse | Effective creds, file & parent dir permissions, policy | `chmod 777`. |
| `Permission denied` running script | Execute bit, interpreter, mount policy | Exact executable, shebang bytes, file mode, mount | Run `sudo` immediately. |
| `command not found` | PATH/tool not installed | Exact PATH allowlist, command resolution, executable | Source entire shell profile. |
| `Wrong config loaded` | CWD, HOME, env config precedence | Actual source file, `cwd`, app config priority | Copy real config/secrets into lab. |
| Python import fails in cron | Different interpreter/venv | `sys.executable`, runtime, module paths | Add all dev `PYTHONPATH`s. |
| Node reads wrong `./data.json` | `process.cwd()` differs from module dir | `process.cwd()`, `__dirname`/module URL | Change global `cwd` between requests. |
| Java service reads wrong file | `user.dir` and app working directory | Launcher `cwd`, `ProcessBuilder.directory`, explicit paths | Edit `user.dir` assuming OS will `chdir`. |
| Windows service UNC error | Token/session/network auth | Service identity, mapped drives, UNC permissions | Rely on interactive user's drive mapping. |
| `docker exec` shows different cwd than app | Debug shell is a new process | App-internal cwd log, container process context | Trust debug shell's `pwd` as app cwd. |
| Duplicate PID in two logs | Different PID namespaces/hosts/times | Namespace, host, start timestamp | Kill using PID from old log. |
| `ps` cannot find PID | Fast-exiting process, race, permissions | Process handle/timeline, namespace | Conclude the process never existed. |
| `/proc/PID/cwd` unreadable | Access policy/`hidepid`/namespace | Read error, uid, namespace/mount | Arbitrarily elevate privileges. |
| Tool writes output to wrong folder | Relative output path | `cwd` at file open, destination resolution | Move files around by guessing. |
| File exists yet access fails | ACL/mount/lock/capabilities | Error code, security identity, access mode | Conclude the file does not exist. |

### 20.1. Standardize Error Classification Before Fixing

Four generally independent groups:

1. **Launch failure:** Cannot create process or locate interpreter.
2. **Path resolution failure:** Process runs, yet relative/absolute path does not point to the expected object.
3. **Authorization/permissions failure:** Object exists, yet credentials/policy deny access.
4. **Application-level failure:** Process opens the right file, yet parser/schema/encoding/config fails.

The same UI message can be generated by a wrapper for multiple groups; get the **original OS/runtime error code** and stack context.

### 20.2. Observing Inside the Target Process Is More Reliable Than a Parent Snapshot

If the launcher supplied `cwd=/srv/app` yet child startup code calls `chdir('/tmp')`, recording only the parent configuration will miss the bug. Instrument right before `open`/`readFile`/`FileInputStream` or the corresponding operation; do not log unnecessary data/credentials.

### 20.3. A Minimal Record for Reporting

~~~text
timestamp: 2026-12-04T00:00:00Z (illustrative)
scope: test-runner / approved namespace
process: id=observed-pid, parent-id=observed-ppid
executable: verified absolute path and version
cwd: normalized path / approved path root (redacted if sensitive)
file requested: relative name; resolved target (redacted)
security: effective uid/gid or Windows identity category
operation: open-read
result: EACCES / ENOENT / exit-code (actual observed value)
cleanup: owned temporary resources only
~~~

**Do not invent measured values** to fill gaps: if process CWD or identity cannot be read, record `unavailable` with the reason/permission instead of guessing.

## 21. Lab 1 — How Does CWD Differ from the Script Directory?

**Goal:** Create exactly one test directory and one dummy marker file; read it from a child with a chosen CWD, then verify the parent did not change CWD. Use only lab files created by the script itself.

### 21.1. POSIX sh Script with Common `mktemp`

Save under a new name in a directory you own, such as `cwd-lab.sh`, then run via `sh cwd-lab.sh`:

~~~sh
#!/bin/sh
(
    set -eu
    scratch=$(mktemp -d) || exit 1

    cleanup() {
        # Delete only the newly created marker and directory.
        rm -f "$scratch/marker.txt"
        rmdir "$scratch"
    }
    trap cleanup 0

    printf 'hello-from-fixture\n' > "$scratch/marker.txt"

    printf 'parent-cwd='; pwd -P
    printf 'script-arg0=[%s]\n' "$0"

    (
        cd "$scratch" || exit 1
        printf 'child-cwd='; pwd -P
        printf 'child-reads='
        cat './marker.txt'
    )

    printf 'parent-cwd-after='; pwd -P
)
~~~

`mktemp -d` is widely supported across GNU/BSD/BusyBox, yet not part of every POSIX base installation; if missing, use the platform's safe temporary-directory API. `scratch` is freshly created; `cleanup` deletes only `marker.txt` inside the lab-owned directory and then `rmdir`s that exact directory. Do not use `rm -rf "$HOME"` or broad deletion globs.

### 21.2. Expected Output

~~~text
parent-cwd=<directory you ran from>
script-arg0=[cwd-lab.sh or path used]
child-cwd=<random temporary directory>
child-reads=hello-from-fixture
parent-cwd-after=<directory you ran from>
~~~

Each machine has different paths and `$0` invocations. Verify that **the two `parent-cwd` lines match**, while `child-cwd` differs and the child reads the marker correctly.

### 21.3. Analysis

- Script contents are read by the shell from the script's path, yet initial CWD comes from the caller.
- `cd` in the subshell changes the subshell's CWD, not the caller's.
- `./marker.txt` inside the subshell points to the temporary directory thanks to the new CWD.
- The marker file is not automatically looked up relative to the script path or `HOME`.
- `trap cleanup 0` is registered inside the subshell owning the data, avoiding leftover files upon normal exit.
- If the process receives SIGKILL/OS crashes, the trap does not run; manual cleanup should be performed only after verifying the exact lab directory.

### 21.4. Extension Questions

1. If you remove `cd "$scratch"`, where does the child read `./marker.txt`? **At the CWD inherited from the parent**, not `scratch`.
2. If you change `cat ./marker.txt` to `cat "$scratch/marker.txt"`, does it still depend on CWD? **Not for this marker path**, because an absolute path is supplied.
3. If two runs execute concurrently, do marker names collide? **Normally no**, because each `mktemp -d` creates a separate directory.
4. Why not use a fixed directory `/tmp/cwd-lab`? Risk of collisions, permission mismatches, or deleting someone else's data.

## 22. Lab 2 — Comparing PID, Effective User, and CWD of Parent/Child Shells

**Goal:** Observe that a child shell has its own PID, inherits the initial CWD, and normally runs under the same UID/EUID, yet can change its CWD independently. Modifies no files and needs no admin privileges.

### 22.1. Running in a Unix Shell with `/bin/sh`

~~~sh
printf 'parent-pid=%s\n' "$$"
printf 'parent-cwd='; pwd -P
printf 'parent-effective-uid='; id -u

/bin/sh -c '
    printf "child-shell-pid=%s\n" "$$"
    printf "child-before-cwd="; pwd -P
    printf "child-effective-uid="; id -u
    cd / || exit 1
    printf "child-after-cwd="; pwd -P
'

printf 'parent-after-cwd='; pwd -P
~~~

On typical Unix systems, the root directory `/` exists. On native Windows CMD/PowerShell this command does not apply without a Unix shell environment.

### 22.2. Results to Verify

- `parent-pid` and `child-shell-pid` are two different numbers if a child shell was properly spawned.
- `child-before-cwd` usually matches `parent-cwd` due to inheritance.
- `child-after-cwd` is `/` because the child ran `cd /`.
- `parent-after-cwd` still equals `parent-cwd`.
- `parent-effective-uid` and `child-effective-uid` are usually equal when no privilege-changing launcher is used.
- If PID namespaces, account maps, or shell implementations differ, document the context rather than forcing results to match a fixed numeric value.

### 22.3. Recognizing Commands That Spawn Child Shells

Compare `/bin/sh -c` with `. ./file` (sourcing) conceptually: the first runs a child interpreter, while the second executes code inside the caller. Do not source an untrusted file to measure; use only a lab file you wrote yourself if you want to experiment further.

## 23. Lab 3 — Python Separating Executable, Source Path, CWD, and PID

**Goal:** Create a Python child in a temporary directory that prints its own CWD and PID and reads a marker. Compare with the Python parent without using `shell=True` or modifying the parent's `os.chdir()`.

### 23.1. Python 3 Script

~~~python
import os
import pathlib
import subprocess
import sys
import tempfile

child_code = """
import os
import pathlib
import sys
print("child-pid=" + str(os.getpid()))
print("child-ppid=" + str(os.getppid()))
print("child-cwd=" + os.getcwd())
print("child-interpreter=" + sys.executable)
print("marker=" + pathlib.Path("./marker.txt").read_text(
    encoding="utf-8"
).strip())
"""

with tempfile.TemporaryDirectory(prefix="diagnose-cwd-") as work:
    marker = pathlib.Path(work) / "marker.txt"
    marker.write_text("fixture-only", encoding="utf-8")

    parent_cwd = os.getcwd()
    parent_pid = os.getpid()

    result = subprocess.run(
        [sys.executable, "-c", child_code],
        cwd=work,
        env=os.environ.copy(),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=5,
        check=False,
    )
    print("parent-pid:", parent_pid)
    print("parent-cwd:", parent_cwd)
    print(result.stdout, end="")
    print("child-exit:", result.returncode)

    assert result.returncode == 0, result.stderr
    assert "marker=fixture-only" in result.stdout
    assert os.getcwd() == parent_cwd
~~~

`tempfile.TemporaryDirectory` manages the new directory and cleanup; the script writes only the lab's own marker. `sys.executable` avoids searching for another interpreter via PATH. `env=os.environ.copy()` intentionally preserves the parent's environment to **isolate only the CWD change**, rather than testing a minimal environment. Do not print the raw environment.

### 23.2. Results and Common Pitfalls

Expect `child-cwd` to match the temporary directory path and `child-interpreter` to be the Python executable; the child PID differs from the parent. `child-ppid` is usually the parent PID, though it can differ in special reparenting/launcher scenarios. If `marker.txt` were opened relative to the source directory or Python binary, the lab would fail—which is precisely the distinction needed.

### 23.3. Try Changing One Factor

Only in a copy of the lab:

1. Remove `cwd=work` from `subprocess.run`. The child will inherit the parent's CWD and normally fail to find `./marker.txt`—unless the parent happens to be in the fixture directory by coincidence.
2. Restore `cwd=work` yet change the input to the absolute path `str(marker)`. The child can read the marker independently of CWD.
3. Keep `cwd=work` and print `__file__` inside the `-c` child. Because the code comes from `-c`, `__file__` is normally absent, proving the script-file path is not a prerequisite of the process.

When modifying the lab, do not use real data paths or privileged child processes.

## 24. Lab 4 — PowerShell Launching a Child with Its Own `WorkingDirectory`

**Goal:** Observe `Get-Location`, the parent PowerShell's filesystem CWD, parent PID, and a child PowerShell given a specific `WorkingDirectory`. Windows/PowerShell 5.1 or 7 lab, also applicable on PowerShell 7 Unix if process path is queryable.

### 24.1. Read Parent State First

~~~powershell
Write-Output ('provider-location=' + (Get-Location).Path)
Write-Output ('filesystem-cwd=' + [Environment]::CurrentDirectory)
Write-Output ('parent-pid=' + $PID)
~~~

### 24.2. Use .NET `ProcessStartInfo` Without Altering Parent Environment/CWD

~~~powershell
$exe = (Get-Process -Id $PID).Path
if (-not $exe -or -not (Test-Path -LiteralPath $exe)) {
    throw 'Cannot locate current PowerShell executable'
}

$dir = Join-Path ([IO.Path]::GetTempPath()) (
    'cwd-child-' + [guid]::NewGuid().ToString('N')
)
[IO.Directory]::CreateDirectory($dir) | Out-Null

try {
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $exe
    $psi.Arguments = '-NoProfile -Command "[Console]::WriteLine([Environment]::CurrentDirectory)"'
    $psi.WorkingDirectory = $dir
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $false

    $child = [System.Diagnostics.Process]::Start($psi)
    try {
        $out = $child.StandardOutput.ReadToEnd().Trim()
        $child.WaitForExit()
        Write-Output ('child-cwd=' + $out)
        Write-Output ('child-exit=' + $child.ExitCode)
    }
    finally {
        $child.Dispose()
    }
}
finally {
    [IO.Directory]::Delete($dir)
}
~~~

The lab creates/deletes only a new temporary directory; `-NoProfile` skips loading PowerShell profiles. The child process prints only one short line, so synchronous stdout reading suffices in the lab; real programs with large outputs or both stdout/stderr redirected need concurrent readers, timeouts, and proper lifecycle handling.

### 24.3. What to Understand If Results Differ from Expectations

- `$exe` may be unreadable due to host/permissions; the lab reports clearly instead of guessing.
- The started process could alter CWD in startup scripts/runtime; the value **measured inside the child** is the evidence at command execution time.
- `UseShellExecute=false` requests direct process creation; it does not add a `cmd`/PowerShell parsing layer just to run the command.
- `-NoProfile` is not a sandbox and does not change effective tokens/OS permissions.
- On Windows, the child's identity usually inherits the process token per API and policy; if special credentials/elevation are used, note that separate context.
- Cleanup may fail if the directory is still held open by a process; investigate before running recursive delete commands.

## 25. Case Study — Works in Terminal, CI Reports Missing File

### 25.1. Symptom

A hypothetical script `scripts/report.sh` reads `./config/report.yml`. On a dev machine the job PASSES; in CI the job reports `ENOENT`. Someone proposes running `chmod -R 777` on the workspace.

**There is no evidence of a permission error yet.** `ENOENT` usually says the path does not resolve to an existing object, whereas `EACCES` reflects permissions at another layer; wrappers may mask the original error code.

### 25.2. Illustrative Evidence Comparison Table

| Field | Terminal | CI Runner |
|---|---|---|
| Executable | `/usr/bin/sh` | `/bin/sh` |
| CWD at file open | `/work/project` | `/work/project/build` |
| Script path | `/work/project/scripts/report.sh` | Same script path |
| Config file | `/work/project/config/report.yml` | Same config file |
| Relative read | `./config/report.yml` | `./config/report.yml` |
| Process user | Developer | CI runner |
| Outcome | PASS | `ENOENT` |

Paths and outcomes are **hypothetical scenario data**, not measurements from a specific system.

### 25.3. Evidence-Backed Root Cause

~~~text
Terminal:
  /work/project + ./config/report.yml
  -> /work/project/config/report.yml        (file exists)

CI:
  /work/project/build + ./config/report.yml
  -> /work/project/build/config/report.yml  (file does not exist)
~~~

In this case, the decisive difference is the **CWD of the process opening the file**, not the directory containing the script or the runner's permissions. `chmod` will not make the path point to the right file.

### 25.4. Two Contract-Fix Options

**A — CWD is a documented input:** Configure the CI step to run at the exact project root via the runner API; suitable for CLIs whose contract is "all relative paths are based on the workspace."

**B — Config path is passed explicitly:** Caller passes `--config /approved/project/config/report.yml` or a path obtained from a CI-supported workspace variable; suitable for services and scripts that can be invoked from multiple CWDs.

### 25.5. Post-Fix Verification

1. Are interpreter/executable/version right?
2. Does CI's effective UID/GID/token have permission to read the file and traverse parent directories?
3. Is the config file in the same filesystem view/mount?
4. Are exit code, output schema, and output destination right?
5. Is it accidentally reading a different file of the same name in another directory?

If `EACCES` appears after fixing CWD, that is a **new error category** requiring least-privilege permission handling, not a reason to loosen permissions upfront.

### 25.6. Read-Only Smoke Test

~~~sh
#!/bin/sh
set -u
printf 'cwd='; pwd -P
printf 'pid=%s\n' "$$"
printf 'euid='; id -u
if [ -r './config/report.yml' ]; then
    printf 'config-readable=yes\n'
else
    printf 'config-readable=no-or-missing\n'
fi
~~~

`[ -r ... ]` is a point-in-time check and does not guarantee subsequent file opening will succeed under races/ACLs or different contexts. The script does not print config contents. Store path/identity logs in CI only where permitted.

### 25.7. Incident Lesson

Record ruled-out hypotheses, apply the minimal config change, and add a regression test. Do not simultaneously change CWD, PATH, user, and permissions: the job might turn green without knowing the cause, making recurrence likely.

## 26. Common Quick-Troubleshooting Scenarios

### 26.1. "Terminal `pwd` is right, yet the app reports the wrong directory"

You measured the terminal's CWD, not the application's. Instrument `os.getcwd()`/`process.cwd()` or the appropriate API **directly inside the target process** right before opening the file.

### 26.2. "Script sits next to config, yet `./config` is not found"

The script's directory differs from CWD. Choose an explicit config path or define a clear CWD-based contract.

### 26.3. "`PWD=/srv/app` yet `pwd -P` is `/mnt/releases/42`"

The logical path contains a symlink. Record both logical and physical paths; they are not necessarily two different directories.

### 26.4. "`PWD` environment is right, yet OS-derived cwd differs"

The environment key may be stale/overridden. Trust the OS CWD API and check when the process changed `cwd`.

### 26.5. "After sourcing a file, `pwd` changed"

Sourcing runs directly in the current shell; its contents can `cd`. Do not source untrusted files; separate data from shell code.

### 26.6. "`cd` inside a script did not change the terminal directory"

The script ran in a child shell and does not alter the parent's CWD. This is usually **expected behavior**, not a bug.

### 26.7. "`$$` in a subshell equals the parent PID"

The `$$` special parameter has specific semantics in subshells. Use process handles/OS APIs if you need the actual child PID.

### 26.8. "PPID differs from the process that originally launched it"

The parent exited/reparented or you are observing the wrong PID namespace. Capture the process tree at the right time.

### 26.9. "Identical PIDs across two containers"

PID namespaces can differ. Cross-check host, container namespace, and start timestamp.

### 26.10. "`ps -p PID` cannot find a recently logged process"

The process may have exited very quickly, or namespace/permissions differ. Do not conclude the process never ran.

### 26.11. "`/proc/PID/cwd` reports permission denied"

Causes can be UID, ptrace policy, proc mount `hidepid`, or namespace. Record that access was restricted; do not elevate privileges yourself.

### 26.12. "`readlink /proc/self/cwd` does not give the app's cwd"

`self` is the process reading the symlink. Query the application's PID or instrument the app itself rather than inferring from a debug shell.

### 26.13. "`/proc/PID/exe` shows `(deleted)`"

The executable file may have been replaced/deleted after launch while the process remained running. Check deployment/version rather than concluding the process disappeared.

### 26.14. "Same username, yet permissions differ"

Effective IDs, supplementary groups, ACLs, capabilities, and mount/sandbox policies may differ. Compare security contexts inside the target process.

### 26.15. "`id -u` differs from the `USER` variable"

`$USER` is only an environment variable. Use identity APIs; do not trust the environment as proof of permissions.

### 26.16. "File has mode `r--`, yet cannot be read"

Missing search permission on a parent directory, ACLs, mount policy, or file locks. Check the entire path and the actual error code.

### 26.17. "`sudo` made the command work, so fix it with `sudo`"

Elevating privileges masks the root cause and creates risk. Find the minimum required permissions; do not alter privilege policies just to make a lab green.

### 26.18. "`Get-Location` differs from `Environment.CurrentDirectory`"

PowerShell provider location is not necessarily the process's filesystem CWD. Determine whether a native program or cmdlet is consuming the value.

### 26.19. "`Get-Process Path` treated as process CWD"

`Path` is the executable path when available, not the working directory. Instrument inside the process or use the appropriate OS-specific API.

### 26.20. "Service account cannot read a mapped drive"

Mapped drives/credentials may belong to a different logon session. Use UNC paths and configure network access for the service identity per policy.

### 26.21. "PowerShell `$PID` matches a user ID"

Numeric overlap is coincidental; PIDs and security identities have different types and namespaces.

### 26.22. "`docker exec pwd` differs from the application"

`exec` creates a new debug process; the application may have changed `cwd`. Measure directly in the app instead of trusting the debug shell.

### 26.23. "Container root, yet bind mount still denied"

Rootless mode, user namespace mapping, host ACLs, capabilities, or mount flags restrict permissions; UID 0 inside a container is not always host root.

### 26.24. "Java `user.dir` is right, yet a native library opens the wrong file"

The runtime may use a cached property, OS `cwd`, or an explicit base path. Instrument the exact API at file-open time; pass absolute paths if needed.

### 26.25. "Node `import` and `fs.readFile('./x')` look in two different places"

Module `__dirname` or `import.meta.url` differs from `process.cwd()`. Choose module-relative or CWD-relative explicitly.

### 26.26. "Python `__file__` does not exist with `python -c`"

`__file__` does not exist in all execution modes; use `os.getcwd()` for CWD and `sys.executable` for the interpreter.

### 26.27. "PATH in debug shell differs from the binary the application uses"

Services/CI have their own PATHs and different aliases/functions. Verify the actual executable from the application and launcher config.

### 26.28. "`ENOENT` even though the executable script file exists"

The interpreter in the shebang, dynamic loader, or shared library may be missing. Check the launch error chain, not just the script path.

### 26.29. "File appears and disappears on retries"

May be a race, async setup, mount readiness, or changing working directory. Record timeline/error codes instead of arbitrarily increasing `sleep`.

### 26.30. "Fixed cwd, yet output still writes to the wrong place"

The app has output config, environment overrides, or changes `cwd` itself. Measure the resolved output destination **right at file creation**.

### 26.31. "Logging usernames and paths leaks metadata"

Usernames, internal paths, or process command lines can be sensitive. Log only required fields, redact, and restrict viewing permissions.

### 26.32. "Using `chmod 777` to fix permission denied"

Grants overly broad permissions and can violate policy. Grant minimum permissions to the right object/account after identifying the root cause.

### 26.33. "Grabbing a PID from yesterday's log and killing it"

The PID may have been reused. Do not control processes from old IDs; use handles/current process identity and authorization.

### 26.34. "Changing global cwd in a server to handle one request"

In a multi-request/multithreaded server, changing process-wide CWD can cause other requests to read wrong files. Use absolute paths or per-child `cwd`.

### 26.35. "macOS has no Linux `/proc`"

Linux procfs is not part of POSIX. Use appropriate macOS/BSD tools/APIs and document platform support.

### 26.36. "Fixing CWD, PATH, and user together makes the job green"

You cannot tell which was the root cause; test one factor at a time, compare evidence, and add a regression test.

### 26.37. "Same file path string, yet container reads different content"

Two different mount namespaces or volume mappings can make the same string point to different files. Inspect container mount/volume context rather than inferring from text paths.

### 26.38. "Process has the right UID, yet still denied by AppArmor/SELinux"

Mandatory access controls or security policies can block operations even when Unix permission bits allow them. Use authorized audit/error records and adjust policy per procedure rather than disabling all protections.

### 26.39. "No `chmod` error means the file is definitely readable"

Mode bits are not everything: ACLs, directory traversal, mount options, and races still apply. Test the actual operation under the exact process identity using test data, without loosening production permissions.

### 26.40. "User asks for a snapshot of every process/env to debug"

Can leak command-line tokens or other people's credentials. Capture only processes belonging to the authorized workflow, redacted metadata, and only for the necessary time; do not dump the entire system.

## 27. Self-Check Questions

1. What is a process's CWD, and is it the `PWD` variable?
2. Why does the same `./config.yml` point to different files when CWD differs?
3. Does CWD automatically equal the directory containing the script?
4. Is `$0` in a shell guaranteed to be the absolute/canonical script path?
5. How do `pwd -L` and `pwd -P` differ?
6. Why can `PWD` differ from the actual OS CWD?
7. Does `cd` in a subshell change the parent terminal's CWD?
8. When sourcing a file with `. file`, who is affected by a `cd` command in the file?
9. Can a PID and an effective UID have the same number while having different meanings?
10. Does PPID prove process creation history after the parent has exited?
11. Why is `$$` not guaranteed to always be a subshell's own OS PID?
12. Can PIDs in two different containers overlap?
13. Why are start time/namespace needed when correlating old PIDs?
14. What information do `id -u` and `whoami` provide?
15. Is `$USER` an authoritative effective UID?
16. Why can a file with read permission still report permission denied to a process?
17. Does `ls -l` show the complete access token/credentials of a process?
18. Is a root user inside a container always root on the host?
19. Which OS does `/proc/PID/cwd` belong to, and does it exist on all Unixes?
20. Whose CWD does `readlink /proc/self/cwd` observe?
21. Is `/proc/PID/exe` the working directory path?
22. Why can `/proc/PID/cwd` disappear or be unreadable?
23. Why is `ps` output not always sufficient to identify the actual executable?
24. On macOS, should you force using Linux `/proc`?
25. How does PowerShell's `Get-Location` differ from `[Environment]::CurrentDirectory`?
26. Does PowerShell's `$PWD` have the same type as POSIX shell `$PWD`?
27. What information does PowerShell's `$PID` give you?
28. Is `Get-Process.Path` the CWD?
29. Why might a Windows service be unable to use an interactive user's mapped drive?
30. Does `subprocess.run(cwd=...)` in Python change the parent's CWD?
31. Do `os.getcwd()` and `sys.executable` in Python describe the same thing?
32. Why can `__file__` be absent in `python -c`?
33. Are Node.js `process.cwd()` and `__dirname` the same?
34. Why is `process.chdir()` unsuitable if a web server handles concurrent requests?
35. Is Java `System.getProperty("user.dir")` the directory containing the JAR?
36. Whose CWD does `ProcessBuilder.directory()` specify?
37. Does the same path string on host and container guarantee the same file?
38. Why can debugging with `docker exec pwd` lead to wrong conclusions about the app's CWD?
39. For `ENOENT` errors, what should be measured first before altering permissions?
40. For `EACCES` errors, which permission layers must be distinguished?
41. When a relative output path writes to the wrong place, at what moment should CWD be captured?
42. Is `chmod 777` a recommended diagnostic step?
43. When CI differs from a terminal, why compare both executable identity and user identity?
44. What can a `ps -ef` or `env` command leak?
45. Why does calling `pwd` after a job finishes not prove CWD at the time of failure?
46. How can a file being renamed/unlinked while in use by a process affect `getcwd` results?
47. If a test modifies CWD, PATH, and account in the same turn, what evidence is missing?
48. Into which classes should errors be separated?
49. Does a PASS test on a child with the right CWD prove the child read the right file?
50. What minimal fields should go into a secret-free diagnostic record?

## 28. Suggested Answers

1. CWD is OS-managed process working directory state; `PWD` is only a shell/environment variable that may not match.
2. Relative paths are resolved from CWD, so the same string produces different absolute paths.
3. No; CWD is supplied by the launcher/parent or changed by the process, while script path is the location of the source file.
4. No; `$0` usually reflects how the script was invoked and can be relative/symlinked/different when sourced.
5. `-L` prefers the logical path while `-P` resolves the physical directory through symlinks.
6. The variable can be stale, overridden, or hold the logical alias of a symlink.
7. No; `cd` changes the CWD of the subshell/child process.
8. The current shell sourcing the file; it can change the caller's CWD.
9. No; PID identifies a process, while effective UID represents user credentials.
10. No; orphan reparenting or namespaces make current PPID differ from the original creator.
11. Because POSIX shells have special-parameter semantics in subshells, not necessarily reflecting the child's OS PID.
12. Yes; PIDs are scoped by namespace/host/time.
13. To avoid confusing different processes due to PID reuse/namespaces and ensure the right timeframe.
14. `id -u` gives the effective UID; `whoami` usually maps the effective user to a name.
15. No; an environment variable is not an authoritative API proving OS credentials.
16. Missing directory search permission, ACL/mount policy/capabilities, or another access mode.
17. No; that is file metadata, not fully reflecting process identity/token or all policies.
18. No; user namespace/rootless policies can restrict root inside.
19. Linux procfs; not POSIX-portable and not available by default on macOS.
20. The CWD of the `readlink` process itself reading `self`, usually inheriting the parent's CWD.
21. No; `exe` usually points to the executable file, whereas `cwd` is the working directory.
22. The process may have exited, permissions/proc policy may block it, or it is in another namespace.
23. It can be truncated/renamed and does not show full executable path and launcher chain.
24. No; use appropriate authorized macOS/BSD APIs/tools.
25. `Get-Location` follows the PowerShell provider; `Environment.CurrentDirectory` follows the OS filesystem CWD.
26. No; PowerShell `$PWD` is a `PathInfo`, while POSIX shell `PWD` is typically a string variable.
27. The PID of the PowerShell process itself, not a UID/token.
28. No; when available, `Path` is the executable path.
29. Mapped drives/credentials may belong to a different logon session; the service identity lacks that mapping/access.
30. No; `cwd=` sets the initial CWD for the child.
31. No; `getcwd()` is the working directory, while `sys.executable` is the Python interpreter executable.
32. `-c` executes a source string rather than opening a script file via the loader in the usual way.
33. No; `__dirname` is the module directory in CommonJS, while `process.cwd()` is the process-wide CWD.
34. It changes the process-global `cwd`, potentially affecting concurrent requests.
35. No; `user.dir` is the JVM working-directory property per startup/runtime.
36. The child process created by `ProcessBuilder`, not the parent JVM.
37. No; mount namespaces/volumes/image filesystem mappings can differ.
38. The debug shell is a new process and does not necessarily have the CWD after the application called `chdir`.
39. Measure the failing process's CWD, resolved path, filesystem view/mount, and whether the file exists at that moment.
40. Effective credentials, supplementary groups, ACLs, directory traversal, mount/sandbox/mandatory policies, access mode.
41. Right before the output creation/open operation of the **executing process**, not just at launcher startup.
42. No; it opens permissions too broadly, can mask the root cause, and violates policy.
43. PATH/interpreter/venv can differ; user/service account permissions also differ independently of CWD.
44. Raw environment/argv can contain tokens, secrets, and sensitive paths/usernames.
45. The process may have `cd`'d, exited, or been replaced by a new process; a post-error snapshot does not reflect the past.
46. `getcwd`/`pwd` can error or OS diagnostics show a deleted path; check filesystem state and handles.
47. You do not know which change fixed the error, lacking independent cause-and-effect per factor.
48. Launch, path resolution, authorization/permission, and application business/parse/I/O errors.
49. No; the app may use a different absolute path/config or change CWD afterward; verify the actual opened file and output.
50. Timestamp/context, process/parent identity, effective user/token, CWD, executable/version, intended path, actual error code, validation result — with sensitive data redacted.

**Self-grading:** If your answers rely solely on `$PWD`, `$USER`, `$SHELL`, or a `ps` command from another terminal, review the concept of **target process and observation timing**. A good answer specifies the **entity being measured**, the metadata source, and the measurement's limitations.

## 29. Checklist Before Concluding the Root Cause

| Diagnostic Question | Check to Perform |
|---|---|
| **Am I measuring the right process?** | Identify PID/handle, host/container/namespace, and start time. |
| **Observing at the right time?** | Log right before the failing file/command op; avoid snapshots after CWD changed. |
| **Who created the process?** | Inspect parent/launcher, CI runner, service, or container config. |
| **CWD at the relevant moment?** | Use OS CWD API or `pwd -P` in the right process; record logical if needed. |
| **Is `PWD` reliable?** | Cross-check `$PWD` against OS-derived CWD; check symlinks/stale variables. |
| **Is the path relative or absolute?** | Resolve under an explicit base path without altering semantics. |
| **Is script path confused with CWD?** | Distinguish `$0`, `__file__`, `__dirname`, module URL, and CWD. |
| **Did the process `chdir` after startup?** | Instrument at file open, not just launcher configuration. |
| **Are there symlinks/mounts?** | Record logical/physical paths, container mounts, and filesystem view. |
| **Does the file actually exist at that path?** | Check in the same namespace, user, and time; understand race conditions. |
| **Measured effective credentials?** | Unix `id`/`geteuid`; Windows token/identity on the right host. |
| **Does parent directory allow traversal?** | Check search/execute permissions, ACLs, mounts, and policies. |
| **Does the error have a specific OS code?** | Distinguish `ENOENT`, `EACCES`, loader/launch error, and app error. |
| **Is process name sufficient?** | Verify actual executable, version, and interpreter path. |
| **Is the target process's PATH right?** | Do not infer from interactive terminal; check runner/service environment. |
| **Is UID confused with PID?** | Label field names clearly; do not just print numbers. |
| **Is PPID still the original parent?** | Check reparenting/namespace/timeline. |
| **Could the PID have been reused?** | Attach start time/handle; do not act on PIDs from old logs. |
| **Is `/proc` supported?** | Linux-only; mounts/policies may block it; have OS-appropriate fallbacks. |
| **Is PowerShell location the filesystem CWD?** | Compare `Get-Location` with `Environment.CurrentDirectory`. |
| **Does service identity have drive mappings/network access?** | Verify UNC/credentials/session policy; do not rely on user console. |
| **Does container root map to host root?** | Check user namespaces, capabilities, mount ACLs. |
| **Did the child get CWD from parent or elsewhere?** | Check `cwd=`, `WorkingDirectory`, `ProcessBuilder.directory()`. |
| **Is a server changing process-wide CWD?** | Prefer absolute paths or per-child `cwd`. |
| **Do external tools need separate permissions or PATH?** | Verify every child in the process chain. |
| **Are files/commands read-only?** | Use read-only tests or fixtures; do not test writes/deletes on production. |
| **Is sensitive data being logged?** | Redact paths and names, avoid raw argv/environment. |
| **Changed multiple variables at once?** | If so, revert and A/B test one factor safely at a time. |
| **Is there a reproducible regression test?** | Run with matching CWD, identity, executable, and documented fixture. |
| **Documented unknowns?** | Record `unavailable`, restricted permissions, and open hypotheses. |

### 29.1. Read-Only Unix Check Sample Without Secret Dumps

~~~sh
#!/bin/sh
printf 'cwd-physical='; pwd -P
printf 'pid=%s\n' "$$"
printf 'uid='; id -u
printf 'gid='; id -g
printf 'shell-executable-lookup='; command -v sh
~~~

This **samples the shell in which it runs**, not an observation of all application children. On systems without `id` or `ps`, choose the target's API. If used in CI, restrict log view access because path/user metadata can be sensitive.

### 29.2. Information Template for Operations Owners

~~~text
Incident: <approved identifier>
Time and timezone: <observed>
Execution context: <host/container/namespace, redacted>
Launch mechanism: <interactive/cron/service/CI/application>
Actual executable: <verified path and version, sanitized>
Actual process identity: <pid/starttime, effective user/group/token>
Working directory: <logical and physical if available>
Requested file: <relative path and sanitized resolved target>
OS error: <actual code/message>
Safe comparison: <baseline and one changed variable>
Hypothesis: <not yet proven / supported by tests>
Remediation: <smallest change with owner>
Regression check: <inputs, expected exit/output>
~~~

**Do not send raw environments, full command lines containing tokens, or snapshots of others' filesystems**. If a field cannot be measured due to permissions/policy, document that limitation.

### 29.3. Remediation Principles

1. **Fix CWD** only when the contract expects relative paths based on the right workspace.
2. **Fix the path** when the application should receive explicit config/output paths.
3. **Fix user/ACL** only after verifying the right object and minimum required permissions.
4. **Fix executable/PATH** when proven the wrong tool/interpreter is running.
5. **Fix container mounts/namespaces** when visible files differ from the host.
6. **Fix application code** when it alters global CWD or uses the wrong base path.
7. **Do not use** `chmod 777`, indiscriminate `sudo`, sourcing untrusted profiles, or printing secrets to "debug fast."

## 30. References and Platform Limitations

The official documentation below helps verify APIs on the right OS/runtime; they do not prove the real environment shares the same flags/versions:

- [POSIX — pwd utility](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/pwd.html): `pwd -L`/`pwd -P` and logical/physical paths.
- [POSIX — cd utility](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/cd.html): change directory and shell working directory behavior.
- [POSIX — getcwd()](https://pubs.opengroup.org/onlinepubs/9699919799/functions/getcwd.html): API to get the current working directory pathname.
- [POSIX — id utility](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/id.html): UID/GID and groups.
- [Linux man-pages — proc_pid_cwd(5)](https://man7.org/linux/man-pages/man5/proc_pid_cwd.5.html): Linux procfs cwd symlink and access permissions.
- [Linux man-pages — proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html): Linux process metadata on UID/GID, PID/PPID.
- [Linux man-pages — namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html): namespaces, PID, and mount contexts.
- [Python Standard Library — os](https://docs.python.org/3/library/os.html): `getcwd`, `getpid`, `getppid`, UID/GID on Unix.
- [Python Standard Library — subprocess](https://docs.python.org/3/library/subprocess.html): `run(cwd=...)`, `Popen.pid`, `env`, and lifecycle.
- [Node.js — process](https://nodejs.org/api/process.html): `process.cwd()`, `process.chdir()`, `pid`, `ppid`, `execPath`.
- [Node.js — child_process](https://nodejs.org/api/child_process.html): `spawn`/`spawnSync` with `cwd` and `env`.
- [Java SE — ProcessBuilder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ProcessBuilder.html): `directory`, `environment`, and child processes.
- [Java SE — ProcessHandle](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ProcessHandle.html): PID, parent, and lifecycle.
- [Microsoft Learn — Get-Location](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/get-location): PowerShell provider location.
- [Microsoft Learn — Start-Process](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/start-process): `-WorkingDirectory` and platform/version constraints.
- [Microsoft Learn — Environment.CurrentDirectory](https://learn.microsoft.com/en-us/dotnet/api/system.environment.currentdirectory): .NET process filesystem current directory.
- [Microsoft Learn — WindowsIdentity.GetCurrent](https://learn.microsoft.com/en-us/dotnet/api/system.security.principal.windowsidentity.getcurrent): Windows identity API.
- [Dockerfile reference — WORKDIR](https://docs.docker.com/reference/dockerfile/#workdir): image working directory.
- [Kubernetes documentation — securityContext](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): runtime user/group and security settings.

**Note:** Linux procfs, macOS/BSD tools, PowerShell 5.1/7, and Node/Python/Java versions have differing APIs/options. If a lab uses `mktemp -d`, `ps -o`, or `Get-Process.Path`, verify the target's capabilities; do not assert every Unix or Windows system supports the exact same measurement.

## 31. Summary

**Comparing working directory and process identity** is a core step in distinguishing **path, launcher, executable, and access permission** errors. The same script can yield two different results without changing file contents, simply because the process was created from a **different CWD** or ran under a **different security identity**.

~~~text
           Error when invoking command / reading file
                         |
                         v
               Verify target process
               PID + host/namespace/time
                         |
                         v
           Capture CWD right at file open
                         |
             +-----------+-----------+
             |                       |
         Wrong path              Right path
             |                       |
             v                       v
     Check cwd, script path,  Compare credentials,
     symlink/mount/runner,    ACLs, traverse, mount,
     relative vs absolute     access mode, and policy
             |                       |
             +-----------+-----------+
                         |
                         v
          Compare executable + PATH + version
                         |
                         v
           Test one controlled change
                         |
                         v
        Validate exit/output/postconditions
                         |
                         v
          Write regression test and conclude
~~~

Remember the key distinctions:

- **CWD** is process state; `PWD` can be stale or logical, `HOME` is a separate configuration source, and the script/executable directory can be somewhere completely different.
- **PID/PPID** describe a process and parent relationship at a point in time/namespace; they are not user identities and not permanent global identifiers.
- **UID/EUID/GID or Windows tokens** govern execution permissions; the username in an environment variable or file owner is only part of the picture.
- **Parent and child processes** normally share initial state like CWD at launch, yet each process can change its own CWD, receive its own environment, or be granted different permissions by a launcher.
- **PowerShell `Get-Location`**, .NET `CurrentDirectory`, Linux `/proc/PID/cwd`, Python `os.getcwd()`, Node `process.cwd()`, and Java `user.dir` are not completely interchangeable APIs; understand the target and limits of each measurement.
- **Containers/services/CI** are different contexts from terminals: they can differ in mount namespaces, working directories, PATHs, accounts, and security policies.
- **An `ENOENT` error is not automatically a permission error**, and `EACCES` does not automatically prove you just need `chmod`. Measure the right path and effective credentials first.

**Final takeaway:** **Do not diagnose a child process from `pwd` or `whoami` in another terminal. Measure CWD, executable, PID, and security identity inside the right process, at the right time, under the right namespace; then change one condition at a time to pinpoint the root cause.**
