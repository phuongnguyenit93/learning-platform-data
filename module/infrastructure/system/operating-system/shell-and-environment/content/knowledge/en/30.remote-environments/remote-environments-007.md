# Converting paths across platform boundaries

## 1. The problem: one file, many ways to name it, yet not every path works

You have a project on Windows:

```text
C:\Users\Mai\Projects\reporting\data\input.csv
```

A Windows program can open the file using that path. When invoking a program inside WSL, the corresponding location **in common WSL setups** might be:

```text
/mnt/c/Users/Mai/Projects/reporting/data/input.csv
```

If that same program runs **inside a container**, the path must be wherever the file is actually mounted, such as:

```text
/workspace/data/input.csv
```

If run over SSH on a **different** Linux machine, there is no basis to conclude that file exists at any path on the remote host: you must transfer the data over the connection, mount shared storage, or configure an actual path on the remote host.

The decisive point: **converting path notation does not mean moving data or granting access permissions**. Replacing `\` with `/` also does not turn a Windows file into a file on a Linux server.

The lesson **"Converting paths across platform boundaries"** belongs to the **Remote Environments** chapter of module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. The module focuses on shells, quoting, environment variables, `PATH`, I/O, pipelines, exit codes, Bash, PowerShell, and verifiable automation. This lesson bridges those platforms across **boundaries where a different process interprets a file path**.

## 2. Learning objectives

After this lesson, you will be able to:

1. Distinguish *filesystem paths*, *shell tokens*, *URLs/URIs*, *mount paths*, and *remote paths*.
2. Understand absolute, relative, drive-qualified, drive-relative, and UNC paths on Windows.
3. Recognize when a Unix path requires genuine mapping rather than just swapping separators.
4. Use `wslpath`, `cygpath`, and environment-supported path conversion mechanisms conditionally.
5. Distinguish host paths from container paths and local paths from SSH remote paths.
6. Quote paths in the **right shell/parser**, preserving argument boundaries when calling native executables.
7. Check ownership, mounts, symlinks, casing, Unicode, and access permissions on the **target process** side.
8. Select appropriate file transfer, bind mount, or path API mechanisms in cross-platform scripts.

Probing commands in this lesson are observational examples; never alter mounts, system permissions, remote files, or WSL/Docker configurations.

## 3. A path only has meaning within an interpretation context

A string like `C:\data\report.csv` or `/data/report.csv` alone does not identify a file. You must know:

- **Operating system and filesystem namespace:** Windows, Linux, macOS, WSL distro, container mount namespace, remote server.
- **Working directory** of the process if the path is relative.
- **Path grammar:** drive letter, UNC, POSIX slash, shell provider path, or URI.
- **Volume/mount mapping:** which host folder is mounted where inside the container/WSL.
- **Identity and permissions:** can the user/group/ACL read that file?
- **File existence at access time:** paths can change or be out of sync.
- **Which program parses it:** shell, native tool, runtime library, or a config file.

Never conclude two strings refer to the same file just because **their trailing parts look alike**.

## 4. Three boundaries: parser, process, and filesystem

```mermaid
flowchart LR
    A["Input path as a string"] --> B["Caller's shell/parser"]
    B --> C["argv or stdin to target process"]
    C --> D["Target OS/runtime path API"]
    D --> E["Filesystem namespace and mounts"]
    E --> F["Actual file + permissions"]
```

For instance, `PowerShell → wsl.exe → Bash in WSL → Linux program` spans multiple layers. A quote may be consumed in PowerShell and never reach Bash; a backslash can be a Windows separator yet an escape character in a Unix shell; `/mnt/c` is a WSL path and does not exist automatically on another Linux server.

**Path conversion** pertains primarily to the **process/namespace** layer; **quoting** pertains to the **parser** layer; **permissions/mounts** pertain to the **filesystem** layer. All three problem classes must be solved separately.

## 5. Path categories to distinguish

| Category | Example | Who understands it? |
|---|---|---|
| POSIX absolute path | `/home/mai/report.csv` | Processes in a matching Unix namespace |
| POSIX relative path | `reports/2026.csv` | Process resolves against working directory |
| Windows drive-absolute | `C:\Work\report.csv` | Win32/Windows APIs in supporting context |
| Windows drive-relative | `C:report.csv` | Relative to *drive C's current directory*, not automatically `C:\report.csv` |
| Windows rooted-on-current-drive | `\Work\report.csv` | Root of current drive; does not specify drive |
| UNC network path | `\\server\share\report.csv` | Windows SMB/network path with proper authentication |
| Extended-length Windows path | `\\?\C:\long\path` | Certain Win32 APIs with special semantics |
| WSL mount view | `/mnt/c/Work/report.csv` | WSL distro with matching mount layout |
| MSYS2/Git Bash view | `/c/Work/report.csv` | MSYS environment per install/mount setup |
| Container bind-mount path | `/app/input/report.csv` | Processes inside the container |
| Remote SSH path | `/srv/data/report.csv` | Remote host's filesystem |
| File URI | `file:///C:/Work/report.csv` | URI parser/supporting app, **not a raw OS path** |

A **syntactically valid path** can still belong to the wrong namespace or carry the wrong meaning. In particular, an identical POSIX path on two different Linux machines **does not automatically** point to the same file.

## 6. Unix paths: `/` and root belong to one namespace

In POSIX-like environments, `/` is usually the separator and paths starting with `/` are absolute **within the current namespace**:

```bash
pwd -P
printf 'Candidate: %s\n' '/home/mai/project/data.csv'
```

`/home/mai/...` inside a container might **not share a filesystem** with `/home/mai/...` on the host. WSL likewise has its own Linux filesystem; mounting Windows drives at `/mnt/c` is a configurable mapping mechanism, not a universal rule across all Linux systems.

Relative paths like `../data.csv` depend on cwd; `~` is shell tilde expansion performed in suitable syntactic positions, not a universal marker understood by every API.

## 7. Windows paths: `C:\x` is not synonymous with `C:x`

Important example:

```text
C:\reports\a.csv      Drive-absolute, at root of C:
C:reports\a.csv       Drive-relative, per C:'s stored current directory
\reports\a.csv        Rooted path on current drive
reports\a.csv         Relative to current directory
\\server\share\a.csv  UNC path to a share
```

`C:reports\a.csv` is **not** shorthand for `C:\reports\a.csv`. Scripts can behave differently when drive C's current directory varies.

For reliable automation, use **fully qualified paths** when targeting fixed resources. In .NET, `Path.IsPathRooted` and `Path.IsPathFullyQualified` are **not always synonymous**; `IsPathFullyQualified` also depends on .NET version. Verify your target runtime before relying on a specific API.

## 8. UNC paths have rules that `/` substitution cannot replace

`\\server\share\folder\file.txt` points to a Windows-supported server/share resource. It requires network reachability, protocol, authentication, ACLs, and may depend on session state.

**Never replace `\\server\share` with `/server/share`** and claim you converted it to a Linux path. On Linux, the server/share may need an explicit SMB mount per policy, such as `/mnt/team`; the actual path would then be `/mnt/team/folder/file.txt`.

Inside containers or WSL, accessing UNC shares also depends on networking/mounts/integration. Never carry Windows user credentials across environments by hardcoding secrets in scripts.

## 9. Windows separators `\` and `/` are not unconditionally interchangeable

Many Win32 APIs accept `/` as a separator in certain normal paths, yet not every program, shell, switch parser, extended path, or CLI tool follows the same rule.

For example, a Windows tool can treat `/help` as an **option**, not a path. A Unix tool can treat `\` as an **escape** before the next character if left unquoted in Bash.

Therefore, **never normalize every path globally with `replace("\\", "/")`** without knowing the target format. Use a path adapter/OS API tailored to each path type and executable.

## 10. Case sensitivity varies across filesystems

Many Windows filesystems default to **case-insensitive** lookups while preserving case, whereas common Linux filesystems are **case-sensitive**. macOS can use either case-insensitive or case-sensitive filesystems depending on configuration.

Example:

```text
reports/Q1.csv
reports/q1.csv
```

Two names can refer to one file on one filesystem yet two distinct files on another. When moving code/builds to WSL, containers, or Linux CI, a differently cased import path can fail even though it worked on a laptop.

Do not try to fix separators when the root cause is a **case collision**, Git case-only rename, or application case conversion.

## 11. Unicode normalization and localized filenames

A name like `Tổng kết.txt` can be stored using different Unicode representations. Different filesystems preserve different normalization forms or enforce distinct comparison rules.

This matters when:

- Syncing files between macOS and Linux/Windows.
- Comparing filenames byte-for-byte instead of by Unicode policy.
- Parsing CLI output under differing encodings.
- Shell-quoting names with diacritics, spaces, or newlines.

**Never assume Unicode normalization behaves identically across all filesystems**, and never rename users' files by blindly normalizing an entire directory. For data pipelines, define the required encoding/normalization rule and test on the target filesystem.

## 12. Symlinks, junctions, and canonicalization mean paths are not plain strings

The same resource can be reached via multiple paths due to symlinks (Unix), junctions/reparse points (Windows), or bind mounts. `pwd -P`, `realpath`, `Resolve-Path`, and filesystem APIs help inspect existing paths, yet **they do not prove a path stays safe at every moment**.

- Symlink resolution depends on filesystem and permissions.
- A nonexistent path cannot be canonicalized the same way as an existing file.
- A path target can change between check and use (**TOCTOU**).
- A canonical path on the host might not exist inside a container/remote host.
- Resolving a path does not turn a folder into a storage mount in another environment.

When isolating a safe directory, also verify ownership, symlink policies, directory handles, and access controls; never treat `startsWith("/safe")` as sufficient security validation.

## 13. Path conversion requires identifying the source–target pair

A meaningful conversion must state:

```text
source_platform: Windows host
source_namespace: C: filesystem
source_path: C:\Work\example\data.csv
target_platform: Linux container
target_namespace: container filesystem
mount_mapping: C:\Work\example -> /workspace
target_path: /workspace/data.csv
```

Without a `mount_mapping` or equivalent sharing mechanism, **no string transformation guarantees the target can read the file**.

For unmounted files needed on a server, pick an authorized copy/upload mechanism (SFTP/SCP/rsync/API). For processes on the same host in different namespaces, use a path adapter and explicit mount mapping. For object storage like S3, use URIs/object keys per contract rather than pretending they are POSIX filesystem paths.

## 14. A `replace` call is not a universal path converter

Wrong idea:

```text
windows_path.replace("\\", "/")
=> "C:/Work/example/data.csv"
```

The result may be valid syntax for **some** Windows programs, yet it is **not** a valid path in WSL, containers, or Linux servers. Conversely:

```text
/mnt/c/Work/example/data.csv
=> C:\Work\example\data.csv
```

holds only if WSL actually mounted drive C at `/mnt/c`, filesystem correspondence exists, and the Windows process has access.

A proper conversion function must know **distro/mounts, target OS, shared volumes, permissions, and path type**. If unknown, fail with "mapping undefined" rather than guessing.

## 15. WSL has its own Linux filesystem plus access to Windows drives

**Windows Subsystem for Linux (WSL)** provides a Linux environment on Windows, yet not every Windows path has a Linux counterpart, and vice versa.

Two common groups:

- Files on **Windows drives** accessed by WSL via DrvFs mounts where supported, commonly `/mnt/c` for drive C by default.
- Files in a **WSL distro's Linux filesystem**, e.g. `/home/mai`, which **do not automatically have** a `C:\home\mai` path.

A WSL distro can change its automount/mount root settings. Thus `/mnt/c` is a common example, **not a constant across every installation**.

## 16. Windows path to WSL path via `wslpath`

Many WSL distributions include `wslpath` to convert between Windows and WSL representations:

```bash
# Example run INSIDE WSL; transforms string only, writes no files:
wslpath -u 'C:\Users\Mai\Projects\reporting\data.csv'
```

In standard WSL configs, output resembles:

```text
/mnt/c/Users/Mai/Projects/reporting/data.csv
```

`-u` outputs Unix form. **Do not assume** the file exists or is readable afterward: verify separately with `test -f` and permissions in the actual WSL process if accessing it.

Wrap Windows paths in single quotes in Bash to keep `\` literal. Paths with special characters/Unicode should be tested under the environment's locale/encoding.

## 17. WSL path to Windows path via `wslpath -w`

Example inside WSL:

```bash
# Convert a WSL path to Windows form, if supported:
wslpath -w '/mnt/c/Users/Mai/Projects/reporting/data.csv'
```

For files under the default DrvFs C drive mount, output may be:

```text
C:\Users\Mai\Projects\reporting\data.csv
```

For paths inside the distro's Linux filesystem, `wslpath -w` can output a WSL Windows UNC view or depend on implementation. **Never map every Linux path onto drive C.**

`wslpath -m` typically outputs Windows-style with forward slashes (mixed style); it is not a conversion to a remote machine. Check help for your deployed WSL version for exact options/formats.

## 18. Accessing WSL Linux files from Windows via WSL UNC paths

Windows Explorer and certain Windows programs can access a WSL distro's filesystem via supported UNC forms such as:

```text
\\wsl.localhost\Ubuntu\home\mai\project\README.md
```

Here `Ubuntu` is an **illustrative distro name**; use the real name provided by the WSL instance. Some setups/versions also use `\\wsl$\...`.

Do not treat this UNC form as an ordinary SMB network share or fabricate it from unverified Linux paths. It depends on Windows/WSL integration, the right distro, access permissions, and a running/available lifecycle.

**Never directly modify Linux files inside the backing store via internal Windows disk paths** under WSL system directories; use WSL-supported interfaces or operate inside the distro to avoid corrupting metadata.

## 19. `wslpath` and `wsl.exe` have different roles

- `wslpath` converts path representation between Windows and the WSL environment under current mappings.
- `wsl.exe` is the Windows-side command to invoke WSL, pick distributions, or run Linux commands.
- `pwd` in WSL Bash reports the Linux process's working directory.
- `Get-Location` in Windows PowerShell reports **Windows PowerShell's** location, not automatically the cwd of a spawned Linux process.

When invoking `wsl.exe` from PowerShell/CMD, there are **two parser layers and two path styles**. Convert a path only after knowing which machine owns it and which interpreter consumes it.

`wslpath` is not a general path converter for arbitrary Linux servers; use it only with WSL and valid mappings.

## 20. `WSLENV` supports rules for passing variables across Windows–WSL

WSL provides `WSLENV` to declare environment variables shared between Windows and WSL and optionally how they are transformed. Certain flags request **path translation** or handling path lists.

However, distinguish:

- This applies to **environment variables** crossing WSL interop, not automatically rewriting every path in argv or config files.
- Windows uses `;` as the common path-list delimiter, whereas Unix uses `:`.
- Flags and transfer direction follow `WSLENV` syntax and WSL version behavior.
- Forwarding secrets or the full `PATH` across unreviewed boundaries creates risks.

**Never assemble a `WSLENV` value by guesswork for critical services.** Consult documentation for your WSL version and test from both Windows and the target WSL process.

## 21. WSL interop: calling Windows programs from Bash keeps the target tool's grammar

In WSL with interop enabled, the Linux shell can launch Windows executables such as `notepad.exe` or `cmd.exe`. However:

1. Bash still parses the command line using Bash syntax first.
2. Windows executables retain their own argument and path rules.
3. WSL paths `/mnt/c/...` are not automatically understood by every Windows executable.
4. Paths must be converted to Windows form when required by the tool.
5. PATH/encoding/environment adjustments can occur in other interop layers.

Logic illustration—**do not launch applications automatically in lessons**:

```bash
# Illustrative structure when WSL interop and executable are available:
# windows_file="$(wslpath -w '/mnt/c/Users/Mai/README.txt')"
# notepad.exe "$windows_file"
```

Quote `"$windows_file"` to keep it as one argument. Never use `eval` just to "preserve backslashes"; it can turn untrusted paths into code.

## 22. Git Bash, MSYS2, and Cygwin have their own path models

On Windows, Bash-like environments use different emulation/translation layers:

| Environment | Common path form | Remember |
|---|---|---|
| **Git Bash** (Git for Windows) | `/c/Users/Mai/project` | Typically built on Git for Windows' MSYS environment |
| **MSYS2 shell** | `/c/Users/Mai/project` | Mount layout and automatic argument conversion can affect native apps |
| **Cygwin** | `/cygdrive/c/Users/Mai/project` (typical) | Runtime emulation and configurable mount prefix |
| **WSL Bash** | `/mnt/c/Users/Mai/project` (typical) | Linux distro and WSL DrvFs mapping |
| **Windows PowerShell** | `C:\Users\Mai\project` | Windows path semantics and providers |

**Never treat `/c/...`, `/cygdrive/c/...`, and `/mnt/c/...` as aliases guaranteed to work in every shell.** They belong to distinct runtimes with separate mount configurations.

## 23. `cygpath` in supporting environments

In Cygwin, MSYS2, or Git Bash, `cygpath` converts between the runtime's Unix-style paths and Windows-style paths:

```bash
# Illustrative only when cygpath is actually present in the shell:
# cygpath -w '/c/Users/Mai/Projects/reporting'
# cygpath -u 'C:\Users\Mai\Projects\reporting'
```

`-w` and `-u` are common flags, yet **mount path details** depend on the runtime; `cygpath` never makes a path exist on a Linux container or SSH server.

When writing cross-platform scripts, **detect the runtime and select the right adapter** instead of blindly calling `cygpath` in WSL or `wslpath` in Cygwin.

## 24. Git Bash/MSYS2 can auto-convert path arguments when calling Windows executables

Some MSYS-based environments automatically translate Unix-style path arguments into Windows paths when invoking native Windows programs. This helps with `/c/Users/...` yet can also cause bugs:

- A **path-like argument that is actually plain data** gets rewritten unexpectedly.
- An option containing a slash or colon gets misread as a path.
- The exact same command behaves differently depending on whether the target is an MSYS binary or a native Windows binary.
- `PATH`/path lists can undergo specialized translation.
- Quoting preserves argument boundaries, **without disabling the conversion layer**.

Some Git Bash/MSYS2 versions provide environment toggles to restrict argument conversion (such as `MSYS_NO_PATHCONV` in Git for Windows setups or `MSYS2_ARG_CONV_EXCL` in MSYS2 environments). **Do not assume identical semantics or support everywhere**; check the runtime/version documentation and test observed argv before tuning.

## 25. "Unix paths" in Git Bash are not a Unix filesystem on a server

Example from Git Bash:

```text
/c/Users/Mai/reports/q1.csv
```

In Git Bash on Windows, that can map to:

```text
C:\Users\Mai\reports\q1.csv
```

Yet sending `/c/Users/...` over SSH to a Linux server will not open that Windows file. On remote Linux, it is merely an absolute POSIX path on the **server's filesystem** (usually nonexistent).

Decide clearly: do you want to **read the local file and stream it over SSH**, **copy the file to the remote host**, or **have the remote host access a shared filesystem**? Each option has different protocols and permissions.

## 26. `PATH` lists cannot simply swap delimiters while ignoring entries

On Unix, process `PATH` typically looks like:

```text
/usr/local/bin:/usr/bin:/bin
```

On Windows:

```text
C:\Tools;C:\Windows\System32
```

An algorithm splitting a Windows `PATH` on `:` breaks right after the drive letter; replacing all `:` with `;` also fails to turn `/usr/bin` into a Windows executable directory.

Never forward local `PATH` blindly to remote hosts or containers: the target environment needs **its own `PATH`** matching its image/toolchain unless an explicit mapping contract applies.

## 27. Docker: host paths and container paths are two independent names

A bind mount configured as:

```text
Host Windows: C:\Work\example\data
Container:    /workspace/data
```

means the process inside the Linux container reads:

```text
/workspace/data/input.csv
```

not `C:\Work\example\data\input.csv` just because Docker happens to run on Windows. Whoever creates the container/mount config determines source and destination.

Conversely, a Windows host process **cannot automatically** use `/workspace/data` as its own path unless a specific mount/adapter exists.

## 28. Docker Desktop does not turn Windows paths into Linux paths for every engine

Docker Desktop on Windows can share Windows files with a Linux container engine through an integration/virtualization layer. However:

- The Docker engine may reside on a **different host** (remote Docker context).
- Running the CLI on Windows does not mean the daemon mounts the client's Windows filesystem.
- A local bind source only makes sense in the filesystem namespace accessible to the **daemon** per engine/integration.
- Paths and permissions inside the container still follow container OS/user and mount semantics.
- Windows tools, WSL Docker CLI, and Docker Desktop can normalize source paths differently.

Never assume a mount command working on Docker Desktop is portable syntax to a standalone Linux Docker Engine server.

## 29. Docker `--mount` and `-v` parse syntax differently

When defining bind mounts, Docker CLI offers forms such as:

```text
--mount type=bind,source=<host-path>,target=/workspace/data
-v <host-path>:/workspace/data
```

On Windows, a drive letter `C:` can collide if you split `-v` naively on `:`, especially with mode suffixes. Exact syntax depends on Docker CLI, host OS, engine context, and shell.

**Never write a custom parser using `split(':')` for volume specifications.** Use named fields (`--mount`) or documented Docker API/config formats, then verify the actual mapping via valid inspect/logs.

Quoting keeps the CLI argument intact, yet does not make the daemon understand a source path unless that source is actually shared/mounted.

## 30. Docker Compose: relative bind sources resolve per Compose context

In Compose, a relative source path like `./data` usually resolves relative to the **project directory/Compose file location**, influenced by file selection and `--project-directory`. Not every `docker compose` invocation treats the caller's current cwd as the sole implicit root.

```yaml
# Illustrative Compose snippet, not a complete deployment file:
services:
  worker:
    image: example/worker:pinned
    working_dir: /workspace
    volumes:
      - type: bind
        source: ./data
        target: /workspace/data
```

If `./data` is missing or mapped differently across environments, the container may receive an empty directory, fail to mount, or read different files depending on short/long syntax and engine behavior.

In CI, confirm which Compose file, project directory, Docker context, and create-host-path policy apply. **Never auto-create directories/volumes on a production host just to silence a "file missing" error.**

## 31. Bind mounts, named volumes, and image files are three storage types

| Type | Data source | Impact when container is replaced |
|---|---|---|
| **Bind mount** | Directory/file in host/daemon namespace | Source data stays on host; verify permissions and mount mapping |
| **Named volume** | Storage managed by Docker/volume driver | Separate lifecycle; never infer host path from volume name |
| **Image layer** | Content built/copied into image | Not a persistent writable directory for process output |
| **Container writable layer** | Content written inside the instance | Can be lost when container is deleted/replaced |
| **Tmpfs mount** | Memory/ephemeral storage per config | Not for persistent artifacts |

A volume name `report-data` is not a filesystem path. An app inside a container might open `/var/lib/app/state.db` whether that path is a bind mount, named volume, or writable layer; **only inspect/deployment config** reveals the real backing.

Never guess-translate `C:\...` into `/var/lib/docker/volumes/...`, as volume paths, storage drivers, and remote daemons have no portable mapping like that.

## 32. Kubernetes: container paths and PVCs are not automatically visible on your laptop

A Kubernetes Pod may mount a PersistentVolumeClaim at `/var/lib/app`:

```yaml
# Illustrative container/pod volume snippet, not a deploy manifest:
containers:
  - name: worker
    image: example/worker:pinned
    volumeMounts:
      - name: data
        mountPath: /var/lib/app
volumes:
  - name: data
    persistentVolumeClaim:
      claimName: example-data
```

**`mountPath` is where the container process sees it**, not a path on the laptop running `kubectl`, nor does it expose the PVC's backend storage path.

`kubectl cp` can copy files when the container satisfies required tool/permission preconditions; `kubectl exec` runs a command in another process namespace. Neither makes local laptop paths exist inside the Pod. When handling secrets or production data, follow policy and verify owner, target namespace, pod, and container before transferring files.

## 33. Remote SSH: local and remote have distinct filesystems

A command like:

```text
ssh user@example-host "cat /srv/reporting/input.csv"
```

(illustrative only, do not execute) runs `cat` **on the remote host** and opens `/srv/reporting/input.csv` on the **remote filesystem**. It never reads `/srv/reporting/input.csv` from the local machine just because the strings match.

To send a local file from your laptop for a remote program to process, valid patterns include:

1. Authorized file copy to the remote host, then using the **remote destination path**.
2. Streaming the local file over the remote process's stdin if the tool supports it.
3. Using a shared filesystem/storage mounted on the remote host.
4. Calling a remote API/object storage instead of passing raw filesystem paths.

There is no general fix by running `realpath` locally and sending the string over SSH.

## 34. Quoting over SSH has at least two parsing layers

When calling `ssh` from Bash or PowerShell:

```text
local shell → ssh client arguments → remote command interpretation
           → remote executable argv → remote filesystem
```

Common mistake: quotes used by the **local** shell to group strings are stripped before the remote shell receives them. The remote side can then parse whitespace, wildcards, `$HOME`, or quotes under its own shell rules.

Never take a user-provided remote path and concatenate:

```bash
# UNSAFE PATTERN — DO NOT RUN:
# ssh "$host" "cat $remote_path"
```

If `remote_path` contains spaces, metacharacters, or third-party text, remote parsing can corrupt argument boundaries or cause command injection.

**Design solution:** prefer SFTP/subsystems or remote APIs with dedicated path parameters; if running a remote shell is unavoidable, use a structured data/argument protocol and escape for the **exact remote shell** rather than hand-concatenating "quoted-looking" strings.

## 35. Local `$HOME` and remote `$HOME` are two different variables

Consider Bash syntax:

```bash
# Syntax illustration, DO NOT connect:
# ssh example-host 'printf "remote HOME=%s\n" "$HOME"'
```

Single quotes in **local Bash** preserve `$HOME` verbatim in the command string so the remote shell (if used) expands the **remote process's** `$HOME`. Conversely, using local double quotes lets the local shell expand `$HOME` before SSH sends the string.

**Never use this as a transport protocol for untrusted paths.** This solely illustrates two expansion stages for a fixed, controlled shell command.

On remote Windows running OpenSSH Server, the default shell may be PowerShell or CMD as configured. Never assume Bash `$HOME` syntax without verifying the remote command interpreter.

## 36. Running a remote command does not move cwd to the file's directory

If a local script runs with:

```text
local cwd:  C:\Work\reporting
remote cwd: /home/deploy
remote executable: /usr/bin/python3
remote script: /opt/reporting/run.py
```

then remote `python3 run.py` looks for `/home/deploy/run.py`, not `/opt/reporting/run.py`.

If the remote tool needs a specific cwd, configure it **on the remote side** via a launcher or reviewed command—for instance combining `cd /opt/reporting` with a trusted executable path. Never imagine changing local cwd changes remote cwd.

Similarly, `PATH`, `HOME`, locale, and `XDG_CONFIG_HOME` of the remote process come from the remote launcher/session/policy rather than being copied automatically from the local terminal.

## 37. `scp` has its own local/remote grammar, not universal path conversion

Conceptual syntax:

```text
scp LOCAL_FILE user@host:REMOTE_PATH
scp user@host:REMOTE_FILE LOCAL_DESTINATION
```

A colon `:` helps `scp` tell remote specs apart from local paths; this easily causes confusion when paths contain colons or Windows drive letters.

Behavior varying by OpenSSH version and mode:

- Newer `scp` versions default to the SFTP protocol; older ones use legacy SCP semantics.
- Remote path expansion/quoting differs across protocol modes.
- Paths with spaces, `*`, leading dashes, colons, or Unicode must be tested against the actual client/protocol.
- Specifying a remote destination path does not auto-create missing parent directories.
- Copying still depends on authentication and write permissions at the destination.

**Never build `scp` commands by concatenating user input into a raw command string**; prefer SFTP APIs/libraries with explicit path parameters and validated local/remote endpoints.

## 38. SFTP handles paths per the remote filesystem and subsystem

SFTP provides operations like list, stat, open, read, write, and rename on the **remote filesystem** via a server subsystem. A client passing `/home/mai/file.csv` addresses a file managed by the **SFTP server**, not `/home/mai` on the laptop.

An advantage for **remote filenames** is that SFTP APIs avoid shell quoting across nested SSH command lines. Even so:

- Remote path syntax/normalization depends on the server implementation.
- A server may chroot the user: the SFTP account's `/` is not the host OS root outside the chroot.
- Read/write permissions and symlink policies still apply.
- Finishing an upload does not guarantee atomic publication/visibility for every consumer app.

For secure automation, use **SFTP APIs/libraries with explicit path arguments** and error/status checks instead of concatenating paths into interactive shell commands.

## 39. `rsync` distinguishes trailing slashes and remote endpoints

Traditional Unix syntax:

```text
rsync -a source_dir/ user@host:/srv/backups/source/
rsync -a source_dir  user@host:/srv/backups/
```

**A trailing `/` on the source directory carries special meaning in `rsync`**: it typically distinguishes copying the directory's contents from copying the directory itself into the destination. This is a **tool-specific rule**, not pure POSIX path syntax.

`rsync` also distinguishes remote-shell destinations, daemon/module syntax, absolute/relative paths, and options. Do not execute these examples in the lesson: real remote backups require authorization and can overwrite many files.

Never convert `C:\Backup` by swapping separators and dropping it into an `rsync` remote spec; choose the right transport, remote OS, and path grammar.

## 40. Copying between local and remote needs a verification flow

Copying data across a boundary spans multiple states:

```mermaid
flowchart TD
    A["Verified local file"] --> B["Select transport and remote destination"]
    B --> C["Copy/stream over authorized channel"]
    C --> D["Remote checks file existence/permissions"]
    D --> E["Validate size/checksum/schema"]
    E --> F{"Passed?"}
    F -->|"No"| G["Report error and clean staging safely"]
    F -->|"Yes"| H["Publish/rename per storage semantics"]
```

Changing a path string **skips the entire copy step above**. Only when remote and local processes share an already-configured mounted filesystem can a transfer be avoided.

For important data, implement retention, checksums, collision handling, and idempotency on retries; avoid assuming "the remote file is ready" merely because local `stat` succeeded.

## 41. Windows network shares and drive letters in remote sessions

A Windows account may have mapped drive `Z:` pointing to an SMB share inside an interactive desktop session. Yet in a Windows Service or Task Scheduler job running under a different account/logon session:

- Drive `Z:` might not exist.
- Network authentication/tickets may differ.
- Even a UNC path `\\server\share\...` requires appropriate account permissions.
- An elevated process may not see drive mappings created under another token/session.

Never work around this by hardcoding SMB passwords in `net use` scripts. Use UNC or network APIs with official authentication models, and grant destination path permissions to the **actual job identity**.

## 42. PowerShell locations can be provider paths, not filesystem paths

PowerShell supports multiple providers, for example:

```powershell
Get-Location
Get-PSDrive | Select-Object Name, Provider
```

A location may belong to the Registry or another provider rather than a filesystem directory a native executable can `chdir` into.

When passing a real path to an executable:

1. Verify the path belongs to the **FileSystem provider**.
2. Use `Resolve-Path -LiteralPath` and `ProviderPath` when the path exists.
3. For nonexistent paths, use an appropriate path API to resolve the intended path.
4. Never convert a Registry provider path into a POSIX pathname by swapping separators.
5. Check the platform of the **native executable**, not just PowerShell's platform.

`Join-Path` helps combine provider paths, yet never maps a local directory into a container or remote server.

## 43. PowerShell `$PSScriptRoot` differs from remote cwd

In a PowerShell script file:

```powershell
Write-Output "Script directory: $PSScriptRoot"
Write-Output "Caller location: $(Get-Location)"
Write-Output "Home: $HOME"
```

These values belong to the **executing PowerShell process**. If PowerShell uses `ssh` to run another script, the local script's `$PSScriptRoot` does not become the script directory or cwd on the remote host.

`$PSScriptRoot` can also be empty at an interactive prompt; provide project paths explicitly when automation requires a stable workspace.

## 44. Python `pathlib` distinguishes Windows and POSIX syntax at string level

`PureWindowsPath` and `PurePosixPath` parse path **syntax** without touching real files:

```python
from pathlib import PureWindowsPath, PurePosixPath

win = PureWindowsPath(r"C:\Work Area\Project\data.csv")
posix = PurePosixPath("/workspace/data.csv")

print("Windows drive:", win.drive)
print("Windows filename:", win.name)
print("POSIX filename:", posix.name)
print("Windows parent:", win.parent)
```

`PureWindowsPath` lets you **parse, join, or normalize Windows path forms** even on Linux; it **does not mount drive C**. Regular `Path` uses the host OS's filesystem flavor, making it unsuitable for accessing raw Windows paths as local POSIX files.

**Never take `str(PureWindowsPath(...))` and assume it is valid inside a Linux container.** Converting across host/container/remote namespaces requires an explicitly defined mapping.

## 45. Python `os.path` and `pathlib.Path` do not understand every OS path natively

Example Python code running on Linux:

```python
from pathlib import Path
from pathlib import PureWindowsPath

raw_windows = r"C:\Users\Mai\report.csv"
local = Path(raw_windows)
windows_syntax = PureWindowsPath(raw_windows)

print("Local Path representation:", local)
print("Windows drive:", windows_syntax.drive)
```

On Linux, `Path(raw_windows)` **does not** read drive C on Windows; a string containing `\` is treated as a literal filename character per POSIX semantics. That is the difference between **parsing a path string** and **accessing a resource**.

When a Python app runs on both Windows and Linux, pass host paths to OS-appropriate APIs or provide explicit namespace adapters; never "normalize" and call `exists()` in the wrong namespace.

## 46. Node.js `path.win32` and `path.posix` are syntax parsers

In Node.js, `node:path` provides two syntax processors:

```javascript
const path = require("node:path");

const windowsInput = "C:\\Work Area\\project\\data.csv";
const linuxInput = "/workspace/data.csv";

console.log(path.win32.basename(windowsInput)); // data.csv
console.log(path.posix.basename(linuxInput));    // data.csv
console.log(path.win32.dirname(windowsInput));
```

`path.win32`/`path.posix` handle each flavor's syntax regardless of host OS, yet **never create bind mounts, fix drive mappings, or copy files**.

For the current process's actual filesystem, Node APIs like `fs.stat` operate in the current OS/runtime namespace. Identical filenames do not synchronize two filesystems.

## 47. Go `path` and `path/filepath` serve two different purposes

In Go:

- Package `path` handles slash-separated paths, suitable for URL paths and OS-independent formats.
- Package `path/filepath` handles filesystem paths **for the target OS compiled/running**, with OS-specific separators and volume rules.
- `filepath.FromSlash` and `filepath.ToSlash` convert separators for the current OS; they **never map host volumes or remote filesystems**.

```go
package main

import (
    "fmt"
    "path"
    "path/filepath"
)

func main() {
    fmt.Println(path.Join("api", "v1", "reports"))
    fmt.Println(filepath.Join("workspace", "data.csv"))
    fmt.Println(filepath.FromSlash("workspace/data.csv"))
}
```

Separator output from `filepath` differs between Windows and Unix. Never use `filepath.Join` to construct URLs or remote POSIX paths when running on Windows: it can insert `\` per host semantics.

To manipulate **remote Linux** paths in a Go app running on Windows, use path grammar matching the remote protocol or remote API libraries rather than host `filepath`.

## 48. Java/.NET `Path` also belong to the current process's OS

Filesystem APIs such as `java.nio.file.Path`, `Paths.get`, `System.IO.Path.Combine`, or `Path.GetFullPath` operate on the filesystem provider and platform of the **current process**.

Example Windows .NET program:

```csharp
using System;
using System.IO;

string localPath = Path.Combine(@"C:\Work Area", "reports", "data.csv");
Console.WriteLine(localPath);
```

This merely combines a path in Windows context. Passing that string into a Linux container **does not make it a Linux filesystem path**. Likewise, Java `Path.of("C:\\Work\\...")` running on Linux does not magically locate drive C.

In cross-platform runtimes, separate three steps: **parse using source grammar**, **map namespaces** if configured, then **access via target APIs**.

## 49. `file://` URIs and filesystem paths are not interchangeable

Example:

```text
Windows path: C:\Work Area\report.csv
URI form:     file:///C:/Work%20Area/report.csv

POSIX path:   /home/mai/report.csv
URI form:     file:///home/mai/report.csv
```

`file://` is a **URI scheme**; spaces are percent-encoded as `%20` per URI syntax. An application might accept URIs yet reject raw filesystem paths, or vice versa.

A URI also carries authority and query/fragment semantics depending on scheme; Windows UNC paths map to URIs differently from local drive files. **Never invent conversions with `"file://" + path.replace(...)`** expecting valid results everywhere.

In Python, `Path.as_uri()` only works for absolute paths and uses the current OS. Use a scheme-aware URI library to encode/decode, avoiding double-encoding `%` or confusing `+` with space.

## 50. HTTP/S3/object storage paths are not local files

Compare:

```text
https://example.org/data/report.csv
s3://example-bucket/reports/report.csv
C:\Reports\report.csv
/mnt/data/report.csv
```

The first two URIs are not filesystem paths you can pass directly to `open()`/`Get-Content` across standard runtimes. They require HTTP clients, object-storage SDKs, mounted filesystems, or program-supported adapters.

An object key can contain `/` as a logical hierarchy separator without having POSIX permissions, symlinks, or traditional filesystem directories.

**Never use `os.path.join` or Windows `Path.Combine` to assemble URLs** when you must preserve slashes and URI escaping rules. Keep URL path normalization separate from filesystem path normalization.

## 51. Quoting preserves arguments; conversion changes content; they are not equivalent

Bash example:

```bash
local_path='/home/mai/My Reports/2026.csv'
printf 'One argument: <%s>\n' "$local_path"
```

Quoting `"$local_path"` keeps spaces inside **one argument**. It **does not convert `/home/mai/...` into a remote path** and does not guarantee the file exists.

PowerShell example:

```powershell
$windowsPath = 'C:\Work Area\My Reports\2026.csv'
Write-Output "Path string: $windowsPath"
```

Single quotes keep backslashes literal in PowerShell strings. Yet when passed through `cmd.exe /c`, a legacy CLI, or `ssh`, extra parser layers apply; inspect the **target-side argv/wire bytes** whenever paths contain quotes, spaces, wildcards, or newlines.

Never take text "escaped for Bash" and feed it unchanged as escaped input for CMD/PowerShell.

## 52. `--` and `-LiteralPath` address two different risks

Filenames starting with `-` can be parsed as options by many Unix CLIs. `--` typically marks the end of program options **when the program supports it**:

```bash
# Illustrative only when the file exists:
# cat -- '-leading-dash.txt'
```

In PowerShell, cmdlets accepting `-LiteralPath` treat the path without expanding wildcards:

```powershell
# Illustrative only:
# Get-Content -LiteralPath 'C:\Data\[final]\report.txt'
```

**Never equate either of these with cross-platform path conversion.** `--` guards command-line option parsing; `-LiteralPath` controls cmdlet wildcard interpretation; filesystem mapping must still be valid.

## 53. Path lists and delimiters belong to formats, not single paths

Beyond `PATH`, applications may accept lists such as:

```text
Windows PATH list: C:\Tools;D:\Scripts;C:\Windows\System32
Unix PATH list:    /usr/local/bin:/usr/bin:/bin
CSV list:          "C:\Tools","D:\Scripts"
JSON list:         ["C:\\Tools","D:\\Scripts"]
```

**Never split a path list using another platform's delimiter.** Windows drive letters contain colons; JSON backslashes require escaping; YAML/CSV have their own quoting semantics. Lists of paths containing valid delimiters need structured formats rather than string joining and naive splitting.

`WSLENV` or adapters can translate path lists when configured, yet each item must actually be mappable. **Never forward the entire client `PATH`** to remote Linux as a string, since remote executable locations are independent.

## 54. Environment, cwd, and user in remote processes are separate inputs

When remote commands run via SSH, containers, or CI, distinguish:

| Component | Local example | Target example |
|---|---|---|
| Identity | Windows developer | Linux service account |
| Cwd | `C:\Work\project` | `/opt/service` |
| Home | `C:\Users\Mai` | `/home/service` |
| PATH | `C:\Tools;...` | `/usr/local/bin:/usr/bin` |
| Config | `C:\Work\job.json` | `/etc/service/job.json` |
| Input | `C:\Work\data.csv` | `/workspace/data.csv` after transfer/mount |
| Output | `C:\Work\report.csv` | `/var/lib/service/report.csv` |
| Shell | PowerShell or CMD | Bash, `sh`, or no shell |

Never use client-side `HOME`, `PWD`, `USER`, or `SHELL` to infer the target environment. Those variables can also be altered by launchers or spoofed as text; real privileges are governed by OS process identity/ACLs.

## 55. Conversions must be verified at the process actually opening the file

A layered debugging sequence:

1. Identify the **target process**: WSL Linux, native Windows, container, remote SSH, pod, or local.
2. Identify the **target path grammar** expected by the executable/API.
3. Record the source path and mount or transfer mapping.
4. On the target side, check actual cwd and path—strictly within authorized scope.
5. Verify the file/directory exists along with owner/permissions/mount mode.
6. If the tool reads relative paths from config, check whether it resolves relative to cwd or to the config file.
7. Check symlinks/case/Unicode and entry type (file, directory, socket, URI).
8. Run a small read-only check before any write/delete.
9. For production data, enforce checksums/backups/rollback.

**Never treat local `Test-Path` succeeding as proof** that remote `open()` will succeed. Only the remote process knows its effective namespace and permissions.

## 56. Security boundary: `../`, absolute paths, and remote command injection

An application accepting client-supplied paths can be attacked if it:

- Appends `../` to a destination directory to escape the allowed area.
- Accepts an absolute path instead of a relative resource name.
- Follows symlinks/reparse points outside the permitted directory.
- Concatenates a remote path into `ssh "cmd $path"` shell command text.
- Lets an untrusted path be parsed as a program option (leading `-`).
- Converts paths without checking mounts/ownership and writes to privileged locations.

Defenses depend on environment: validate inputs, allowlist valid names, define a real root directory, perform OS-appropriate safe path resolution, use directory-handle-based open APIs where race-resistance matters, and separate arguments via process APIs.

**Never treat `candidate.startsWith(root)` as a sandbox**, because `/safe2` starts with `/safe`, aside from symlinks/TOCTOU. Never use `eval` or `Invoke-Expression` to "resolve" user-supplied paths.

## 57. Security boundary: converting a path does not transfer access rights

A Windows file carries NTFS ACLs, while a WSL/container process has Linux UID/GID and mount metadata. SMB shares have network credentials/sessions; remote SSH has server accounts and chroots; object storage has IAM/API policies.

Therefore:

- Converting `C:\...` to `/mnt/c/...` is insufficient if Windows file ACLs deny access.
- Bind-mounting `C:\Work` into a container does not guarantee the container UID has write access.
- Copying a file over SFTP can produce different owner/mode/ACL than the source.
- Mapping a UNC path to a Linux mount does not carry per-user Windows Kerberos/SMB sessions automatically.
- Running `sudo`/root to "fix all path errors" can create mis-owned files and violate least privilege.

**Debug sequentially: path namespace → mount/transfer → identity/permissions → application format**, instead of conflating them.

## 58. Distinguishing logging paths from actual access paths

An observability record might show:

```text
source_path=C:\Work\project\data.csv
container_path=/workspace/data.csv
remote_host=worker-01
remote_path=/srv/queue/data.csv
```

These are **three referents** that may hold copies of one dataset (after mount/copy), not necessarily three names for the same inode/file. Logs should state **each path's platform/namespace** rather than logging ambiguous `path=...` fields.

Avoid logging secrets or unnecessary private paths. When data is copied, recording a checksum/content ID establishes lineage more reliably than matching filenames.

## 59. Output and input paths can map differently in each direction

Example local Windows CI build running a converter inside a Linux container:

```text
Input host:       C:\work\job\in.csv
Input container:  /workspace/in.csv
Output container: /workspace/out.csv
Output host:      C:\work\job\out.csv
```

This works **only when a bind mount maps the same host directory properly and is writable**. If the container writes `/tmp/out.csv` outside any mount, the host will never automatically see `C:\work\job\out.csv`.

A job must declare its **output path mapping** explicitly, not merely know the input path is mounted. For important artifacts, verify output on both container and host per contract after the process finishes.

## 60. Path resolution can change when containers or remotes are recreated

A path valid today can vanish when:

- A container is replaced and its writable layer is discarded.
- A WSL distro changes automount settings or is exported/imported.
- An ephemeral CI runner is recycled after the job.
- Load balancing routes to a different remote host.
- An NFS/SMB mount unmounts or loses permissions.
- A new Kubernetes Pod gets a different PVC mount, losing prior `emptyDir` staging files.
- Usernames/distro names change while code hardcodes old paths.

Path mappings are **lifecycle-bound deployment config**, not eternal string transforms. Automation docs should tie paths to platform/host/runtime and run preflight checks on every invocation.

## 61. Practice A — distinguishing drive-absolute and drive-relative in Python

This uses pure syntax via `pathlib`, opening no files and running across Windows, Linux, and macOS:

```python
from pathlib import PureWindowsPath

samples = [
    r"C:\Work\report.csv",
    r"C:Work\report.csv",
    r"\Work\report.csv",
    r"\\server\share\report.csv",
]

for raw in samples:
    p = PureWindowsPath(raw)
    print(repr(raw), "drive=", repr(p.drive),
          "root=", repr(p.root), "absolute=", p.is_absolute())
```

**Observation:** `C:\Work\report.csv` is fully absolute under Windows grammar. `C:Work\report.csv` has a drive yet lacks a root; `\Work\report.csv` has a root yet lacks a drive; UNC `\\server\share\...` has a share-style drive/anchor.

Question: why does swapping `\` for `/` in `C:Work\report.csv` fail to turn it into `C:\Work\report.csv`? Because the missing root is a **structural property of the path**, not the separator character.

## 62. Practice B — Bash quoting a path with spaces without opening the file

```bash
candidate='/mnt/c/Users/Mai/My Reports/2026.csv'
printf 'Path as one string: <%s>\n' "$candidate"
printf 'Text bytes (not file content): %s\n' "${#candidate}"
```

This prints only the string and never touches `/mnt/c`. `"$candidate"` keeps the path as a single argument; no path translation or file open happens.

Question: if you call a Windows executable from WSL, is Bash-quoting the path enough? **No** — you also need a path format accepted by the Windows executable, valid interop/mapping, and actual access permissions.

## 63. Practice C — WSL `wslpath` when the utility is available

Run only inside **WSL Bash** where `wslpath` exists; otherwise, take the fallback message branch rather than faking it:

```bash
if command -v wslpath >/dev/null 2>&1; then
  printf 'WSL-form candidate:\n'
  wslpath -u 'C:\Users\Mai\My Reports\report.csv'
else
  printf 'wslpath unavailable: not a WSL path conversion test\n'
fi
```

This converts only **a fictional path string** without creating, opening, or modifying files. `/mnt/c/...` output is standard, not guaranteed on distros with custom mount roots.

Before using a real path, also verify mount layout and WSL process access permissions; do not rely solely on `wslpath` returning a string.

## 64. Practice D — `cygpath` in MSYS2/Cygwin/Git Bash when present

```bash
if command -v cygpath >/dev/null 2>&1; then
  printf 'Windows representation of current directory:\n'
  cygpath -w .
else
  printf 'cygpath unavailable in this shell\n'
fi
```

Read-only single-path query; writes no files. Output reflects the shell runtime and machine's current directory, so it need not match `C:\Work\...`.

Task: compare with `pwd -P`. Why do differing syntaxes refer to the same directory **inside this runtime**, whereas sending `/c/...` to another SSH server has no mapping?

## 65. Practice E — PowerShell distinguishing path strings, filesystems, and providers

```powershell
Write-Output "Location: $(Get-Location)"
Write-Output "Home: $HOME"

$current = Get-Location
Write-Output "Provider: $($current.Provider.Name)"
Write-Output "Path: $($current.Path)"
```

Observational exercise; does not change location. **Provider** identifies which namespace `Get-Location` inhabits; a Registry provider path cannot be passed raw as cwd for a native Linux process.

For real Windows file paths, PowerShell can use `Test-Path -LiteralPath ...` to check existence in the **current Windows process**. That still does not prove a container/SSH remote host has the file.

## 66. Practice F — Python: parsing a Windows path does not mean it can be opened

```python
import os
from pathlib import Path, PureWindowsPath

raw = r"C:\Users\Mai\report.csv"
syntactic = PureWindowsPath(raw)
host_path = Path(raw)

print("OS:", os.name)
print("Parsed Windows drive:", syntactic.drive)
print("Windows filename:", syntactic.name)
print("Host Path object:", host_path)
```

Do not call `open()`/`unlink()`. On a POSIX host, `Path(raw)` does not turn `C:\Users\Mai\report.csv` into a Windows filesystem path; `PureWindowsPath` solely parses grammar.

Lesson: define a **configured mapping** before attempting filesystem operations in the target namespace.

## 67. Practice G — mapping host/container mounts on paper

Given a fictional setup:

```text
host_windows = C:\Work\example
container_target = /workspace

inside_host:
  C:\Work\example\input\data.csv
  C:\Work\example\output\report.csv
```

If host root `C:\Work\example` is bind-mounted at `/workspace` inside the container, fill in:

1. Input inside container: `/workspace/input/data.csv`.
2. Output inside container: `/workspace/output/report.csv`.
3. Host finds output at `C:\Work\example\output\report.csv` **only if the container actually wrote into the mapped directory with proper permissions**.
4. If the tool writes output to `/tmp/report.csv` inside the container, does a host file appear at `C:\Work\example\output`? **No**.

No Docker needed. This reinforces mapping both input **and** output, not half the workflow.

## 68. Practice H — local expansion vs. remote expansion in a template command

Consider two Bash strings, **without running SSH in the lab**:

```bash
# A: local shell expands $HOME before building arguments.
# ssh example-host "printf '%s\n' '$HOME'"

# B: local Bash keeps $HOME for the remote shell (if compatible Bash/sh).
# ssh example-host 'printf "%s\n" "$HOME"'
```

A uses **local double quotes**, while B uses **local single quotes**. Question: which machine's home do they print? A normally prints **local HOME** embedded as a string; B can print **remote HOME** when the remote shell parses the command.

This illustrates expansion layers, not a safe template for user-supplied paths. When the remote shell is not Unix `sh`/Bash, redesign the syntax rather than reusing it verbatim.

## 69. Practice I — paths vs. file URIs

In Python on any current OS:

```python
from pathlib import Path

current = Path.cwd()
print("Filesystem path:", current)
print("File URI:", current.as_uri())
```

`as_uri()` requires an absolute path (`cwd()` is absolute here) and encodes **per the current OS**. If cwd contains spaces, the URI encodes them as `%20`.

**Never** take a URI generated on Windows and treat it as a Linux absolute path. Applications expecting file URIs need URI parsing; applications expecting filesystem paths need paths matching the target OS/namespace.

## 70. Practice J — recognizing undefined mappings

Evaluate four cases:

| Source | Target | Can target path be derived by string conversion alone? |
|---|---|---|
| `C:\Work\a.csv` | WSL with drive C verified mounted at `/mnt/c` | Can convert via `wslpath`, yet still check file/permissions |
| `C:\Work\a.csv` | Linux server with no shared mount | **No**; requires transfer/mount/API |
| `/workspace/a.csv` in container | Windows host without knowing mount config | **No**; must inspect mapping |
| `/home/mai/a.csv` on Linux A | Linux B with the same username | **No**; verify shared storage/transfer |

Add another example yourself: two different containers both have `/srv/data/x`, yet mounted to different volumes. Why can identical path strings hold completely different content? Because **namespace/mounts**, not path characters, determine the underlying resource.

## 71. Scenario 1 — Git Bash passes the wrong path to a Windows tool

A Git Bash script passes `/c/Work/reports` or a path-like data string to a Windows executable, yet the executable receives an unexpected value.

Possible causes:

1. Local Bash performed expansion/word splitting due to missing quotes.
2. MSYS/Git Bash auto-converted the path-like argument to Windows form.
3. The native Windows tool treats `/` as an option prefix or has custom path parsing.
4. The actual binary invoked was an MSYS binary instead of a native Windows one, with different semantics.
5. The process received the right path yet had the wrong cwd or permissions.

Diagnosis: check shell, executable path/version, **actual argv received by the process**, runtime path conversion, and target filesystem. If tuning conversion rules, adjust selectively for the exact version/app rather than disabling shell path conversion globally.

## 72. Scenario 2 — `wslpath` succeeds yet the file is missing on a Linux server

Windows file `C:\Users\Mai\report.csv` is converted by WSL into `/mnt/c/Users/Mai/report.csv`. Passing that path to `ssh linux-server` fails remotely with `No such file`.

**Cause:** `wslpath` maps Windows ↔ WSL only on the **local machine**; it does not place files on remote servers. `/mnt/c` on the remote server is a completely different directory if it exists at all.

Proper solutions depending on need:

- SFTP/SCP transfer over an authorized connection, then use the remote destination path.
- Stream the local file into remote stdin when supported by the tool.
- Use shared mounts/storage provisioned on both sides.
- Have the remote host read object storage via proper APIs and identity.

Never create an empty `/mnt/c` as root remotely to "fix the bug"—that transfers zero bytes across the network.

## 73. Scenario 3 — Docker daemon is on a different host than Docker CLI

On a Windows laptop, Docker CLI runs with source path `C:\Work\project`. Yet the Docker context points to a **remote Linux daemon**. Bind mounting fails or the container misses input files.

The culprit is not a missing slash. Bind mount sources must resolve **on the daemon's host/engine** or via a supported integration layer. Client-local files are not uploaded automatically to remote daemons.

Workflow: check Docker context → actual engine host → mount source reachable there → container target → permissions/UID → artifact transfer back to laptop if needed. Without shared storage, use explicit file transfer or artifact mechanisms.

## 74. Scenario 4 — Linux CI fails due to casing/Unicode differences

A repo on Windows contains `Assets/Logo.PNG`, yet code references `assets/logo.png`. On a case-sensitive Linux filesystem, lookup fails.

Items to verify:

- Case-sensitive vs. case-insensitive policy of the target filesystem.
- Whether the file was committed or exists only in the local workspace.
- Whether Git recorded a case-only rename properly.
- Filename Unicode normalization and encoding.
- Whether paths were generated with Windows separators on Linux.
- Symlink targets, cwd, and import paths in build config.

Fix references to match exact names/casing, test on the target OS, and use collision-detection tools. Never loosen `chmod` or tweak system filesystem flags arbitrarily.

## 75. Scenario 5 — PowerShell Task Scheduler cannot see drive `Z:`

Interactive PowerShell sees `Z:\reports\input.csv`, yet Task Scheduler running under a service account cannot find the mapped drive.

**Common cause:** the `Z:` mapping belongs to a different logon session; the task's account or elevated token lacks that mapping. Even UNC `\\server\share` requires proper authentication/ACLs.

Design: use UNC/network APIs when supported by the app, grant the service identity appropriate access, use approved secret stores/auth, or stage files locally. Never embed plaintext SMB passwords in command lines or job logs to force a drive mapping.

## 76. Cross-platform path conversion troubleshooting matrix

| Symptom | Likely cause | Check |
|---|---|---|
| Linux cannot open `C:\data\a.csv` | Windows path passed to POSIX namespace | Convert via proper mapping |
| `C:data.csv` opens different file than `C:\data\a.csv` | Drive-relative vs. drive-absolute | Use fully qualified path |
| `\data\a.csv` hits wrong drive | Rooted without drive letter | Specify drive explicitly |
| WSL lacks `/mnt/c` | Custom automount root or not in WSL | Verify distro and mounts |
| `wslpath` runs yet `test -f` fails | String mapping valid, file/permissions missing | Inspect from WSL process |
| Windows cannot read `/home/mai/file` | Path inside distro Linux filesystem | Use supported WSL UNC view |
| `\\wsl.localhost\Ubuntu` fails to open | Distro name/WSL lifecycle/integration | Verify context |
| `cygpath` not found | Missing runtime/tool | Pick matching adapter |
| `/c` works in Git Bash, fails in WSL | Different mount layouts | Distinguish MSYS vs. WSL |
| Native Windows app gets altered argument | MSYS path conversion | Inspect argv and runtime config |
| Path `/x` parsed as an option | Windows CLI option syntax | Use proper API/grammar |
| Windows PATH splits on `C:` | Treating colon like Unix separator | Use OS-matching list parser |
| Replacing `\` with `/` fails to open file | Character swap without namespace mapping | Configure real mount/transfer |
| Docker container misses host file | Missing/wrong bind mount | Inspect daemon source/target |
| Remote Docker misses C drive | Daemon runs on a different host | Transfer or use remote storage |
| Compose `./data` hits wrong folder | Unexpected project directory | Check Compose project/file config |
| Docker named volume has no Windows path | Driver-managed volume | Inspect volume configuration |
| Container sees file, cannot write | UID/GID/ACL/read-only mount | Check process identity |
| Kubernetes Pod misses laptop file | Not mounted/transferred into Pod | PVC/ConfigMap/Secret/API |
| SSH cannot open local `/mnt/c` | Remote does not share local WSL drives | SCP/SFTP/stream |
| Remote `$HOME` prints local home | Local shell expanded first | Check two-layer quoting |
| SSH path with spaces breaks | Remote command shell parsing | SFTP/API or safe protocol |
| Remote path enables command injection | User input joined into shell string | Stop shell concat, validate |
| SCP mistakes `C:...` for remote spec | Colon has special grammar meaning | Use proper client/path mode |
| SFTP root differs from remote OS root | Chroot/virtual root | Query SFTP namespace |
| rsync copies an extra directory level | Trailing slash source semantics | Preview tree before transfer |
| PowerShell location is Registry | Non-filesystem provider | Use FileSystem ProviderPath |
| Local `$PSScriptRoot` used remotely | Script directory differs across hosts | Define remote cwd explicitly |
| Python `Path(r"C:\...")` fails on Linux | Path uses host OS rules | PureWindowsPath + mapping |
| Node `path.win32` works yet `fs` fails | Parser does not change filesystem | Check host namespace |
| Go `filepath.Join` builds broken URL | Host path grammar is not URI | Use URI/path parser appropriately |
| `file://` fails on spaces | Bad percent-encoding | Use URI APIs |
| `s3://` fails inside `open()` | Object URI is not a local path | Use object-storage SDK |
| File missing due to casing | Different case sensitivity | Fix exact filename/reference |
| Vietnamese filename garbled after copy | Encoding/Unicode normalization | Check raw bytes/normalization |
| Path canonicalized yet file changed later | Symlink/reparse/TOCTOU | Handle-based secure open if needed |
| `/safe2` passes `/safe` check | String prefix is not a sandbox | Validate path components |
| Local `Test-Path` passes, remote fails | Different namespace/identity | Verify from target process |
| Container writes file, host misses it | Output outside bind mount | Map both input and output |
| Windows Task cannot see `Z:` | Session-scoped mapped drive | Use UNC with proper permissions |
| CI uses same path yet sees different content | Different workspace/volume/image | Log context and checksum |
| Stale output published | Missing post-transfer verification | Validate checksum/schema/freshness |

**Diagnostic sequence:** identify target process → classify path grammar → verify mount/transfer mapping → check cwd and permissions at target → inspect quoting/argv → verify file and output. Never change PATH, mounts, ACLs, and filenames simultaneously before pinpointing the failing layer.

## 77. Choosing the right mechanism per boundary

| Source and target | Appropriate solution | What not to do |
|---|---|---|
| Windows file → WSL process on same machine | `wslpath`, verified DrvFs mount | Guess every Windows drive is `/mnt` |
| WSL Linux file → Windows app | WSL UNC view/interop adapter | Touch WSL internal backing store |
| Git Bash/MSYS → native Windows app | `cygpath` or verified runtime conversion | Treat `/c` as universal grammar |
| Windows host → Linux Docker container | Bind mount per Docker daemon/context | Pass `C:\...` straight to Linux process |
| Laptop → remote Docker daemon | Transfer or daemon-side storage | Treat client local paths as remote sources |
| Local → remote Linux SSH | Authorized SFTP/SCP/rsync/API | Only swap `\` for `/` |
| Remote Linux → laptop | Download/stream per contract | Pass raw remote path to local `open()` |
| Kubernetes Pod → persistent storage | PVC/volume/object storage | Keep sole copy in Pod `/tmp` |
| App → HTTP endpoint | URL parser and HTTP client | Use filesystem `Path.Combine` |
| App → S3/object store | Provider SDK and IAM policy | Call `open()` directly on `s3://` |
| User-supplied filename | Validate path and filesystem APIs | `eval`/raw remote shell concat |

**Common thread:** path adapters do not replace file transfers; URIs are not inherently file paths; quoting never grants permissions. Establish the proper cross-namespace mechanism before execution.

## 78. Checklist when converting paths across platform boundaries

1. **Identify source platform, host, and process** owning the original path.
2. **Identify target platform, host, and process** that will actually open the file.
3. **Distinguish paths from URIs, object keys, and shell tokens.**
4. **Distinguish POSIX absolute/relative paths** from Windows drive-qualified/UNC paths.
5. **Never treat `C:folder` as `C:\folder`.**
6. **Never treat `\folder` on Windows as drive-absolute.**
7. **Never convert solely by swapping separators** across distinct namespaces.
8. **Verify mount mappings or transfer contracts** before constructing target paths.
9. **Never assume every Windows drive is at `/mnt/<letter>`** in WSL.
10. **Use `wslpath` properly inside WSL** when tool/mapping is supported.
11. **Verify the WSL distro name** when using Windows UNC views.
12. **Never access WSL backing stores directly via internal Windows disk paths.**
13. **Distinguish Git Bash/MSYS2, Cygwin, and WSL.**
14. **Use `cygpath` in the matching runtime** when needed.
15. **Check MSYS argument conversion** before altering policy.
16. **Keep args separate** when invoking executables; never build shell source from user input.
17. **Quote properly for the local shell** and account for the second remote parser under SSH.
18. **Never embed raw remote paths in command strings** without safe handling.
19. **Do not send local `$HOME` in place of remote home** due to careless quoting.
20. **Verify remote cwd and PATH** separately rather than inferring from client terminals.
21. **Never treat SFTP/SCP as string-path converters**; they are transfers.
22. **Check SCP client/protocol version** when using wildcards/remote paths.
23. **Use SFTP APIs for remote filenames** to avoid shell quoting where suitable.
24. **Check trailing slashes on `rsync` sources.**
25. **Check Docker context and daemon host**, not only the client shell.
26. **Use explicit named bind-mount source/target** and validate both sides.
27. **Never split `-v` on colons** with Windows drive paths.
28. **Distinguish named volumes, bind mounts, tmpfs, and image layers.**
29. **For Compose, verify project directory and config files.**
30. **For Kubernetes, verify `volumeMounts`/PVCs and target container paths.**
31. **Never treat Pod/container `/tmp` as durable storage.**
32. **Never treat local `Test-Path` as proof a remote path is accessible.**
33. **Verify files inside the real target process** under granted permissions.
34. **Check owner/ACLs, UID/GID, and read-only mount state.**
35. **Verify exact filename casing** on the target filesystem.
36. **Test Unicode, spaces, leading dashes, wildcards, and newlines** in filenames.
37. **Distinguish `-LiteralPath` from namespace conversion.**
38. **Use `--` to end tool options** when supported by the tool.
39. **Never use `eval` or `Invoke-Expression` on untrusted path inputs.**
40. **Never rely on `startsWith(root)` as a sandbox** without a full path-safety model.
41. **Guard against `..` traversal, symlinks/reparse points, and TOCTOU** using proper OS APIs.
42. **Use `PureWindowsPath`/`PurePosixPath` to parse grammar**, never treating them as mounts.
43. **Never use host `filepath` or `Path.Combine` to build URLs.**
44. **Use URI APIs to encode/decode `file://` and URLs.**
45. **Use object-storage SDKs/APIs for `s3://` and similar schemes.**
46. **Never copy local `PATH` blindly to remote hosts/containers.**
47. **Separate input conversion from output mapping**, verifying both directions.
48. **Verify checksums/freshness after copy/publish** to avoid stale artifacts.
49. **Log namespace, mapping, and tool/OS versions** with sensitive info redacted.
50. **Test on target runtime/host with rollback** before updating production paths.

## 79. Self-check questions

1. Why cannot `C:\Work\a.csv` be used directly in every Linux process?
2. Does replacing `\` with `/` convert a path from Windows to Linux?
3. Why does `C:data.csv` differ from `C:\data.csv`?
4. What does `\data.csv` on Windows omit compared to a fully qualified path?
5. How does UNC path `\\server\share` differ from POSIX path `/server/share`?
6. Why can `/srv/data` on two Linux hosts point to two different resources?
7. How do parser, process, and filesystem boundaries differ in responsibility?
8. Do the `PATH` environment variable and a single filesystem path share the same list format?
9. How can case sensitivity break a Linux CI job that passed on Windows?
10. How can Unicode normalization affect filenames?
11. Why is `realpath` insufficient to build a symlink-race-proof sandbox?
12. Which boundary does `wslpath` serve?
13. Does `wslpath -u` guarantee the file exists?
14. In WSL, is drive C always mounted at `/mnt/c` in every configuration?
15. How can a Windows app access the Linux filesystem inside WSL via a supported interface?
16. Does `\\wsl.localhost\Ubuntu` mean Ubuntu is always the distro name on every machine?
17. How does `WSLENV` relate to environment/path conversion?
18. Does invoking a Windows executable from WSL force it to understand POSIX paths?
19. Does `/c` in Git Bash mean the same thing as WSL `/mnt/c` on every machine?
20. Is Cygwin `/cygdrive/c` a universal Linux server path?
21. Does `cygpath` transfer files over SSH?
22. Why can MSYS argument conversion break an argument that is merely data?
23. Does a Docker bind-mount source path apply to the client or the appropriate host/daemon?
24. Does Docker Desktop on Windows behave identically with bind mounts to a remote Linux daemon?
25. Why is a Docker volume name not a filesystem path?
26. How does `source: ./data` in Compose depend on the project directory?
27. Is `mountPath` in Kubernetes a path on the laptop running `kubectl`?
28. Why can a file in Pod `/tmp` vanish after a restart?
29. Does a local Windows path converted by WSL to `/mnt/c` automatically exist over SSH remotely?
30. Why can single/double quotes in SSH commands decide between local vs. remote `$HOME`?
31. Why should a user-supplied raw remote path never be concatenated into `ssh "cmd $path"`?
32. Do `scp` and `sftp` perform path mapping or file transfer?
33. With which Windows path element can `:` in `scp` collide?
34. Why can an SFTP root path differ from the remote OS root path?
35. How does a trailing `/` on an `rsync` source affect what gets copied?
36. Is a Windows mapped drive `Z:` guaranteed to exist inside a Windows Service?
37. Can a PowerShell Registry provider path serve as cwd for a native Linux executable?
38. Can Python's `PureWindowsPath` read drive C by itself when running on Linux?
39. Node's `path.win32` can parse Windows paths on Linux, yet where does `fs.stat` still operate?
40. Does Go's `filepath.ToSlash` map local files to remote hosts?
41. When should you use a `file://` URI instead of a raw filesystem path?
42. Why do spaces in URIs commonly appear as `%20`?
43. Is `s3://bucket/key` a standard POSIX filename?
44. Do CLI `--` and PowerShell `-LiteralPath` serve the same role as a path adapter?
45. Why does `/safe2/file` pass a prefix check for `/safe` despite being outside `/safe`?
46. When copying a file via SFTP, do owner/permissions necessarily match the source?
47. When a container writes output outside a bind mount, does the host automatically get the file?
48. Why does local `Test-Path` returning true not prove a remote executable can open it?
49. Why should source namespace and target namespace both be logged?
50. Describe the verifiable steps for a Linux container to process a file on a Windows host and return an artifact to Windows.

**Answer hints:** (1) different grammar/namespace; (2) no; (3) drive-relative vs. drive-absolute; (4) drive letter; (5) UNC network semantics, auth, and shares; (6) independent namespaces/mounts; (7) shell parsing, process argv, and filesystem lookup; (8) no, PATH is a path list; (9) filename case mismatch; (10) names can differ in byte representation; (11) TOCTOU and symlinks; (12) Windows–WSL mapping; (13) no; (14) no; (15) WSL UNC view; (16) no; (17) env var interop/path conversion per rules; (18) no; (19) no; (20) no; (21) no; (22) rewrites path-like data; (23) daemon/engine side per integration; (24) not necessarily; (25) driver-managed resource; (26) per Compose file/project directory context; (27) no; (28) ephemeral storage; (29) no; (30) local expansion before remote parse; (31) injection/quoting; (32) transfer; (33) drive-letter colon; (34) chroot/virtual root; (35) copy contents vs. directory; (36) no; (37) no; (38) no; (39) current OS namespace; (40) no; (41) when interface expects a URI; (42) percent-encoding; (43) no; (44) no; (45) string prefix is not directory containment; (46) no; (47) no; (48) namespace and identity differ; (49) enables reproducing exact mapping; (50) pick host source → bind mount to container target → validate input/UID → run tool → write to mounted output → verify checksum/artifact on host.

## 80. Conclusion

**Converting paths across platform boundaries is never just replacing `\` with `/`.** A path has meaning only once you know the **OS grammar, shell/parser, working directory, filesystem namespace, and mount mapping** of the process consuming it.

On Windows, distinguish drive-absolute, drive-relative, and UNC paths. Between Windows and WSL, use adapters like `wslpath` against verified layouts; between Git Bash/MSYS/Cygwin and native Windows tools, understand runtime conversion layers. In Docker/Kubernetes, define explicit source/target mounts; over SSH/SFTP, distinguish **remote filenames** from **data transfer**. Libraries like `pathlib`, `path.win32`, `filepath`, and `System.IO.Path` primarily process *syntax and paths in the current process*, without granting access to another filesystem.

When automating in module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`, pick the right adapter or transport, preserve argument boundaries, validate inputs on the target side, check permissions, and verify final outputs. Such workflows are testable, safeguard data, and stay reproducible across Bash, PowerShell, WSL, containers, CI, and remote servers.
