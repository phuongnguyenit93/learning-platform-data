# Path, Case-Sensitivity, and File Permission Differences Across Hosts

In the **CPU Architecture and Operating System Compatibility** chapter, the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications through images, layers, runtime, namespaces, and cgroups; while practicing building, distributing, and running images, managing networking, storage, resources, security, and deployment lifecycles. When developing and building containers across Windows, macOS, and Linux, the same source tree may work on one machine yet fail on another because operating systems handle paths, letter casing, Unicode characters, symlinks, line endings, and file permissions differently.

Containers do not erase all host differences. A Linux image has a filesystem and permissions following the Linux model, yet bind mounts still pull data from the host filesystem through Docker Desktop's file-sharing layer, WSL, or the runtime. The build context is also collected from the filesystem where the Docker CLI runs, then processed by the builder according to the build platform's rules. Therefore, a project must be designed and tested under the assumption that the deployment environment can be case-sensitive, enforce UID/GID ownership, require execute bits, and use POSIX paths.

This lesson outlines differences that commonly cause errors, how to identify root causes, and how to standardize source trees, Dockerfiles, Compose files, and CI so applications run reliably across hosts.

## 1. Three Path Spaces to Distinguish

When working with containers, there are at least three path spaces:

| Space | Example | Who Interprets the Path? |
| --- | --- | --- |
| Path on host | C:\work\app, /home/dev/app | Windows, macOS, or Linux |
| Path in build context | src/main.py, config/app.yaml | Docker client and builder |
| Path inside container | /app, /etc/app/config.yaml | Filesystem and processes inside the container |

A host path does not necessarily share the same syntax as a path inside the container. For instance, a Windows host may store source code at C:\work\orders, whereas a Linux container sees source copied into /src or mounted at /workspace. Do not put host paths such as C:\work\orders into Linux commands or Dockerfiles intended for Linux.

~~~mermaid
flowchart TD
    H[Host filesystem<br/>Windows / macOS / Linux] --> C[Docker client creates build context]
    C --> B[Builder processes COPY / ADD]
    B --> I[Image filesystem]
    H --> M[Bind mount via Docker Engine/Desktop]
    M --> R[Target path inside container]
    I --> R
    R --> P[Application reads and writes files]
~~~

Two operations are frequently confused:

- COPY in a Dockerfile takes files from the build context and puts them into the image during build time.
- Bind mounts map a host path into the container at runtime; the data still resides on the host.

COPY does not require the source path to exist on the container host at the same absolute path. Conversely, a bind mount requires Docker Engine/Desktop to be able to access the source path on the host.

## 2. Path Syntax Across Windows, macOS, and Linux

### Linux and macOS

POSIX paths use forward slashes:

~~~text
/home/dev/project
/var/lib/app/data
./config/app.yaml
../shared/library
~~~

Absolute paths begin with /. Relative paths are resolved from the process's current working directory. Two dots denote the parent directory; a single dot denotes the current directory.

### Windows

Windows typically uses drive letters and backslashes:

~~~text
C:\work\project
D:\data\orders
.\config\app.yaml
..\shared\library
~~~

Some Windows APIs and tools also accept forward slashes. Even so, do not rely on every shell, application, or YAML parser handling all forms identically. In shared config files, use syntax supported by the target tool and quote values containing colons.

UNC paths accessing network shares have the form:

~~~text
\\server\share\folder
~~~

A UNC path is not a POSIX path and cannot be passed directly into a Linux container. If data from a network share is required, mount or share it through the host/runtime in a supported manner and then map it into the container's target path.

### Drive Letters and Colons

Strings like C:\data\app contain a colon after the drive letter. In YAML, Compose, or shells, quote Windows paths whenever syntax could misinterpret the colon as a separator.

Illustrative example:

~~~yaml
services:
  app:
    volumes:
      - type: bind
        source: "C:/work/orders/config"
        target: /etc/orders
        read_only: true
~~~

Docker Desktop supports bind mounts from shared host paths. Accessibility also depends on file-sharing settings, Windows/macOS permissions, and the Docker Engine environment. On Linux hosts, source paths are typically POSIX paths such as /home/dev/orders/config.

### Do Not Use Host Paths in Dockerfiles

Dockerfiles should normally use POSIX destination paths when the final image is Linux:

~~~dockerfile
WORKDIR /app
COPY ./src/ /app/src/
COPY ./config/app.yaml /etc/app/app.yaml
~~~

Do not write COPY sources using absolute developer-machine paths such as C:\work\orders\src. The build context is the root for COPY/ADD source paths, and Dockerfiles cannot arbitrarily access the host filesystem outside the build context.

## 3. Absolute and Relative Paths in Docker Compose

Compose can use bind mounts to expose host directories inside a container. Distinguish source and target:

~~~yaml
services:
  api:
    image: example/api:1.0
    volumes:
      - type: bind
        source: ./config
        target: /etc/example
        read_only: true
~~~

- source is the host path or source resolved by Compose.
- target is the path inside the container.
- read_only protects source data from writes originating from the container via this mount.

Relative paths in Compose are resolved according to the Compose project rules and active Compose files. When merging multiple Compose files, relative paths typically resolve relative to the first base Compose file; inspect the rendered config output rather than assuming each override file changes the base directory.

Inspect the resolved configuration:

~~~bash
docker compose config
docker compose config --images
~~~

The config command can display interpolated paths and environment variables. If the configuration contains sensitive values, do not dump full output into public CI logs.

### Creating Source Directories Before Mounting

Short-syntax bind mounts can create missing source directories in some cases, causing the app to receive an empty directory instead of the expected file. Long syntax with create_host_path set to false avoids accidentally creating a source directory:

~~~yaml
services:
  api:
    volumes:
      - type: bind
        source: ./config/app.yaml
        target: /etc/app/app.yaml
        read_only: true
        bind:
          create_host_path: false
~~~

Feature availability and syntax depend on the Compose version. Validate using docker compose config and test on the exact Docker Engine/Desktop used for deployment.

## 4. Case Sensitivity in Filenames

Case-sensitivity differences are a frequent reason an app runs on a laptop yet fails in a Linux container or CI.

Linux filesystems are typically case-sensitive:

~~~text
Config.yaml
config.yaml
CONFIG.yaml
~~~

All three names can be three distinct files. Meanwhile, many default Windows filesystems and default macOS volumes are case-insensitive. On those systems, creating two files differing only by letter case may be unsupported or lead to unpredictable behavior.

Example source code:

~~~text
src/
└── services/
    └── UserService.java
~~~

If code imports or runs COPY with:

~~~text
src/services/userservice.java
~~~

A build on a case-insensitive filesystem may still locate the file, whereas a Linux builder will report file not found. Ensure every reference matches the exact actual filename.

### Common Errors

- Importing modules with mismatched letter case.
- Copying files via paths with mismatched case.
- Directory names in scripts differing from actual names.
- Two files differing only by case failing to check out on some hosts.
- Case-only renames not recognized properly by Git or the filesystem.
- Artifacts created on a case-insensitive host failing when run on case-sensitive Linux.

### Recommended Conventions

- Choose a consistent naming style for files and directories.
- Use lowercase for configuration files, scripts, and assets when the ecosystem permits.
- Always match exact case in imports, COPY instructions, includes, and runtime references.
- Never create two files differing only by case if the repository must support default Windows/macOS hosts.
- Run tests on a Linux filesystem in CI to catch errors early.

### Case-Only Renames in Git

On case-insensitive filesystems, renaming UserService.java to userservice.java may not be detected as expected. Use an intermediate name:

~~~bash
git mv UserService.java UserService.tmp
git mv UserService.tmp userservice.java
git status --short
~~~

Then inspect the Git changes before committing. Do not modify core.ignorecase just to force Git to track an unsupported filesystem state.

## 5. Unicode Normalization and Accented Filenames

Two Unicode strings that look identical can have different code point representations. For example, an accented character can be represented as a single precomposed code point or as a base character plus a combining mark.

Different filesystems or tools may normalize filenames according to their own rules. Consequently, filenames look identical on screen yet differ in byte comparison or lookup.

To reduce portability problems:

- Prefer simple ASCII filenames for source code, scripts, Dockerfiles, and deployment configs.
- Avoid filenames differing solely in Unicode normalization form.
- If a project requires Unicode filenames, standardize creation rules and test on target filesystems.
- Do not change repository encoding or normalization settings without checking impacts on imports and tooling.

How a name renders in a terminal is insufficient to prove two paths share the same byte representation. When in doubt, use tools to inspect code points/bytes or rename to a standard ASCII form.

## 6. Permissions on Linux: Owner, Group, and Mode Bits

Linux filesystems typically store owner UID, group GID, and permission bits. Three basic permission groups exist:

- User: file owner.
- Group: owning group.
- Other: all remaining users.

Each group has read (r), write (w), and execute (x) permissions. For directories, execute allows traversing/searching the directory; read allows listing entry names; write allows creating/deleting/renaming entries if other conditions allow.

Example:

~~~bash
-rw-r----- 1 10001 10001 1200 app.conf
-rwxr-xr-x 1 10001 10001 2400 start.sh
drwxr-x--- 2 10001 10001 4096 data
~~~

Common modes:

| Mode | Meaning |
| --- | --- |
| 644 | Owner read/write; group and other read-only |
| 640 | Owner read/write; group read-only; other no access |
| 600 | Owner read/write only |
| 755 | Owner read/write/execute; group and other read/execute |
| 750 | Owner full access; group read/execute; other no access |
| 700 | Owner read/write/execute only |

Inspecting:

~~~bash
id
stat -c '%u:%g %a %n' /app/config.yaml
ls -ln /app
~~~

Numeric UID/GID values are useful when debugging containers because usernames inside the image may differ from usernames on the host. Two processes sharing the same username yet having different UIDs can still lack access to the same file.

## 7. Permissions on Windows and macOS

### Windows

NTFS uses Access Control Lists (ACLs) to describe user/group permissions instead of Unix mode bits alone. Permissions can include read, write, modify, delete, traverse, and inheritance from parent directories.

A file may be writable under Windows ACLs, yet when shared into a Linux container, the file-sharing layer must translate those permissions into the model seen by the container. Mapping depends on Docker Desktop, WSL, filesystem, and configuration.

### macOS

macOS supports POSIX mode bits and ACLs on common filesystems. Docker Desktop typically runs the Linux Engine inside a VM and shares host folders via a file-sharing mechanism. Permissions visible inside the container may be mapped and do not necessarily match metadata returned by a native Linux filesystem verbatim.

### Linux Hosts

Linux hosts normally preserve UID/GID and mode bits directly on the filesystem. Bind mounts into containers can expose identical numeric UID/GIDs; the user inside the container needs matching permissions. SELinux or AppArmor policies and mount labeling can also block access even when mode bits appear permissive.

Do not infer container permissions solely from File Explorer or Finder. Check directly from inside the container and from the host using appropriate tools.

## 8. Container UID/GID and Bind Mount Permissions

Usernames inside a container are merely mappings from a name to a UID/GID. The kernel enforces permissions using numeric IDs.

Example Dockerfile:

~~~dockerfile
FROM alpine:3.20

RUN addgroup -S -g 10001 app \
    && adduser -S -u 10001 -G app app

WORKDIR /app
COPY --chown=10001:10001 . /app
USER 10001:10001

CMD ["./server"]
~~~

The application runs as UID/GID 10001. If a host directory is bind-mounted to /app/data, the host directory's permissions determine whether the process can write on native Linux.

For instance, if the host directory is owned by UID/GID 1000:1000 with mode 755, process UID 10001 is neither owner nor matching group, leaving it with only other permissions (read/execute); the process cannot write. Provision appropriate ownership/group/ACL or use storage provisioned for the workload.

Check inside the container:

~~~bash
docker exec app id
docker exec app ls -ldn /app/data
docker exec app sh -c 'touch /app/data/write-test'
~~~

The touch command performs an actual write test; run it only on test directories. If the image lacks a shell or touch, use an appropriate helper container attached to the same volume.

### User Namespace Remapping and Rootless Docker

When Docker uses user namespace remapping or rootless mode, container UID/GIDs may map to a different ID range on the host. Container UID 10001 does not necessarily correspond to host UID 10001.

This strengthens isolation but can cause permission errors on bind mounts. Inspect the mapping and prepare host ownership according to runtime configuration. Do not use chmod 777 as a default workaround; it masks mapping issues and grants overly broad access.

## 9. Execute Bit and Entrypoint Scripts

On Linux, scripts or binaries require execute permission when invoked directly. A script with valid content but mode 644 can fail with permission denied.

Set permissions in the repository or Dockerfile:

~~~bash
chmod +x scripts/entrypoint.sh
git update-index --chmod=+x scripts/entrypoint.sh
~~~

Or inside the Dockerfile:

~~~dockerfile
COPY --chmod=755 scripts/entrypoint.sh /usr/local/bin/entrypoint
ENTRYPOINT ["/usr/local/bin/entrypoint"]
~~~

COPY --chmod is supported in modern Dockerfile frontends/BuildKit. For compatibility with older builders, RUN chmod after COPY works, though layers and build cache should be considered.

Git mainly tracks executable/non-executable file modes for regular files, not full host owner, group, and ACLs. Inspect the index:

~~~bash
git ls-files --stage scripts/entrypoint.sh
git config --get core.filemode
~~~

Mode 100755 denotes an executable file; 100644 denotes a regular non-executable file. On filesystems that do not support Linux execute bits, Git may set core.filemode to false and skip automatic mode-change detection. When needed, update the index using git update-index --chmod=+x.

Do not confuse execute bits with shebangs. Scripts need both execute permission and a valid interpreter when invoked directly:

~~~sh
#!/bin/sh
set -eu
exec /app/server "$@"
~~~

## 10. ACLs, umask, and File Creation Permissions

Mode bits are not the entire permission model on every filesystem. ACLs can grant granular permissions to specific users/groups. During debugging, a file showing mode 640 may still have extended ACLs or an ACL mask altering effective permissions.

On Linux:

~~~bash
getfacl /data
setfacl -m u:10001:rwx /data
~~~

Grant ACLs only for actual users/groups and per host policy. Do not run setfacl if the filesystem or mount does not support it.

Umask controls which permission bits are masked out when a process creates files or directories. For instance, umask 027 typically limits new files to mode 640 max and new directories to mode 750 max, depending on modes requested by the application.

~~~bash
umask 027
touch app.log
mkdir app-data
stat -c '%a %n' app.log app-data
~~~

Applications may explicitly set permissions after creating files; observe actual created files. Inside containers, entrypoints may run under a different user than the developer used during testing.

On Windows, ACL inheritance from parent directories can produce unexpected permissions. Inspect ACLs using Windows tools like icacls rather than inferring from Unix modes:

~~~powershell
icacls C:\work\orders
~~~

## 11. Symlinks and Filesystem Differences

Symlinks store reference paths pointing to other files or directories. Linux and macOS support symlinks broadly; Windows supports symlinks, though creation may depend on privileges, Developer Mode, and system policies.

Common issues:

- Git checks out a symlink as a plain text file on hosts lacking expected symlink support.
- Relative symlinks valid on the host point outside the build context.
- Symlinks point to absolute paths existing only on one machine.
- Bind mounts shadow paths targeted by symlinks inside the container.
- Symlinks target files omitted from the final image.
- Target path case sensitivity differs between host and container.

Inspect symlinks on Linux:

~~~bash
ls -l
readlink -f path/to/link
stat path/to/link
~~~

In Dockerfiles, do not assume symlinks in the build context preserve valid targets after copying if directory structure changes. Verify link targets and ensure targets exist in the image or matching mounts.

For untrusted data, avoid following symlinks outside authorized directories when copying or processing files. Recursive host operations must account for path traversal and symlink attacks.

## 12. Line Endings and File Encoding

Windows typically uses CRLF; Linux and macOS typically use LF. Many tools accept both, yet shell scripts, shebangs, and certain parsers fail on CRLF files.

For example, a script starting with a shebang whose lines end with CRLF can cause the interpreter path to include a trailing carriage return. That yields errors like bad interpreter or no such file or directory.

Check:

~~~bash
file scripts/entrypoint.sh
od -An -t x1 -N 32 scripts/entrypoint.sh
~~~

Standardize line endings with Git:

~~~gitattributes
* text=auto
*.sh text eol=lf
Dockerfile text eol=lf
*.yaml text eol=lf
*.yml text eol=lf
~~~

.gitattributes rules should match file types. Never force binary files to text. For scripts meant to run in Linux containers, enforcing LF is a safe choice.

Encoding can also cause failures. Some scripts or configs carry a UTF-8 BOM or legacy encodings unexpected by parsers. Prefer consistent UTF-8 without BOM and test with actual parsers.

## 13. Path Length and Reserved Names

Some hosts and filesystems restrict total path length or individual path component lengths. Windows has historical limits in certain APIs; long path support depends on OS configuration and whether applications use supporting APIs. Linux also imposes component-name and total-path limits defined by the filesystem/kernel.

Windows also reserves device names such as CON, PRN, AUX, NUL, COM1, or LPT1 across many Win32 contexts. Filenames ending with trailing dots or spaces may also be normalized or handled differently than on POSIX.

Deep dependency directories can generate long paths, especially when building on Windows. Mitigations:

- Keep the source root path short.
- Avoid unnecessary directory nesting.
- Place caches/package stores in short paths.
- Avoid filenames colliding with reserved device names.
- Test checkouts and builds on actual Windows hosts if Windows support is required.
- Do not assume a path valid on Linux is valid under Win32.

## 14. Docker Build Context and COPY/ADD

The build context is the set of files the Docker client sends to the builder. COPY and ADD source paths are resolved relative to the build context, not arbitrary absolute host paths.

Example:

~~~text
project/
├── Dockerfile
├── .dockerignore
├── src/
│   └── main.py
└── config/
    └── app.yaml
~~~

Dockerfile:

~~~dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY src/ /app/src/
COPY config/app.yaml /etc/app/app.yaml
CMD ["python", "/app/src/main.py"]
~~~

Build from project root:

~~~bash
docker build -t example/app:dev .
~~~

If running docker build with a different subdirectory as context, source paths may not exist. You cannot COPY a file outside the context using ../.

### Case Sensitivity in the Build Context

A case-insensitive host can hide casing typos in COPY. Linux builders resolve paths with case-sensitive semantics. For instance, if the actual file is config/App.yaml, Dockerfile COPY config/app.yaml will fail on Linux.

Verify exact filenames and Dockerfiles in Linux CI. Do not rely solely on builds succeeding on Windows/macOS developer workstations.

### .dockerignore

.dockerignore excludes files from the build context. Patterns and paths follow Docker rules and should not be treated as an exact mirror of .gitignore. Test patterns on an actual builder.

Example:

~~~dockerignore
.git
node_modules
.env
secrets/
*.log
dist/
~~~

Do not send secrets or unneeded local files into the build context. Excluding a file also means COPY cannot access it. If the Dockerfile needs a sample config file, manage it explicitly instead of accidentally ignoring it.

## 15. Bind Mounts and Docker Desktop

On native Linux, Docker Engine normally accesses the host filesystem directly. On macOS and Windows with Docker Desktop, the Linux Engine runs inside a VM; a file-sharing layer maps host folders into the VM/container.

This can affect:

- Performance on operations involving many small files.
- File change notifications/watchers.
- UID/GID and permissions displayed inside the container.
- Symlinks and metadata.
- Case sensitivity of the source filesystem.
- File locking and atomic rename behavior.

An app using a file watcher on source code may behave differently over a Docker Desktop bind mount than on native Linux. Mount consistency/caching options can alter performance and visibility; use options supported by your Docker Desktop version and test with real workloads.

When encountering performance or permission issues, compare:
1. Building images with COPY instead of bind-mounting source.
2. Running source from a native Linux filesystem in WSL2 or a Linux host.
3. Using named volumes for runtime data instead of bind-mounting directories with many files.
4. Inspecting file ownership/modes inside the container.
5. Reviewing Docker Desktop file-sharing settings.

Do not assume Docker containers on macOS run directly on the macOS kernel; Linux containers normally run inside a Linux VM.

## 16. WSL2 and the Windows Filesystem

WSL2 provides a Linux environment with its own Linux filesystem plus access to the Windows filesystem via mounts like /mnt/c. Where you store source code affects performance and permissions.

For Linux container projects, keeping source inside WSL's Linux filesystem—such as /home/dev/project—usually yields more natural Linux behavior and better performance for small-file workloads. Accessing source via /mnt/c incurs file-sharing and metadata-mapping overhead.

On DrvFs, Linux permissions can be synthesized from Windows ACLs. Depending on metadata configuration, chmod/chown may not persist or behave as on ext4. Enabling metadata support allows WSL to store extra Linux metadata, yet its configuration and limits must be understood.

Check:

~~~bash
pwd
mount | grep -E 'drvfs|/mnt/'
stat -c '%u:%g %a %n' .
~~~

If scripts in /mnt/c fail with execute permission errors, check mount options, metadata support, shebangs, and line endings. Do not assume chmod +x always resolves it when the filesystem does not persist Linux execute bits as expected.

## 17. Git and Source Tree Portability

Git does not store all host filesystem metadata. For regular files, Git mainly tracks contents and executable status; symlinks are represented separately. Owner, group, ACLs, timestamps, and many other attributes are not preserved like a full filesystem snapshot.

Relevant settings:

- core.filemode: whether Git tracks executable bit changes.
- core.ignorecase: adjusts Git path handling on case-insensitive filesystems.
- .gitattributes: defines text/binary handling, line endings, and merge rules.
- File mode in index: 100644, 100755, or 120000 for symlinks.

Inspect:

~~~bash
git config --get core.filemode
git config --get core.ignorecase
git ls-files --stage
~~~

Do not set core.ignorecase to false on a case-insensitive filesystem to force creating two files differing only by case. Misconfiguration causes inconsistencies between the working tree and Git index.

### Standardizing Repositories

A repository used for multi-host container builds should have:

- .gitattributes specifying line endings for scripts and text files.
- Consistent filename casing.
- Executable bits committed in Git for scripts that run directly.
- No two paths differing only by case.
- Symlinks used only where all hosts/toolchains support them.
- No dependency on developer-machine owners/ACLs.
- Linux CI builds to verify semantics matching production.

## 18. Example Portable Dockerfile Across Hosts

~~~dockerfile
FROM alpine:3.20

WORKDIR /app

RUN addgroup -S -g 10001 app \
    && adduser -S -u 10001 -G app app

COPY --chown=10001:10001 src/ /app/src/
COPY --chown=10001:10001 config/app.yaml /etc/app/app.yaml
COPY --chmod=755 scripts/entrypoint.sh /usr/local/bin/entrypoint

USER 10001:10001
ENTRYPOINT ["/usr/local/bin/entrypoint"]
~~~

Principles shown:

- Use POSIX paths in Linux images.
- Keep COPY sources relative to the build context.
- Explicitly set ownership when copying files.
- Set the execute bit on scripts.
- Run processes as a non-root user.
- Do not reference absolute host paths.
- Copy defaults into the image; mount environment-specific config files separately at runtime if needed.

Ensure source folders and filenames match exact case. If using COPY --chmod, confirm the Dockerfile frontend and builder support that syntax.

## 19. Debugging Workflow When Only One Host Fails

When an application builds or runs on one host yet fails on another, collect data in a consistent sequence:

### Step 1: Identify Filesystem and Host

~~~bash
uname -a
pwd
df -T .
~~~

On Windows, use PowerShell:

~~~powershell
Get-Location
Get-Volume
Get-Item . | Format-List FullName,Attributes
~~~

Record OS, filesystem, project path, and where Docker Engine is running.

### Step 2: Check Paths and Casing

~~~bash
find . -maxdepth 3 -type f | sort
git ls-files
~~~

Compare actual filenames with imports, COPY instructions, scripts, and config references. On case-insensitive hosts, verify using a Linux environment.

### Step 3: Check Permissions and Ownership

~~~bash
id
stat -c '%u:%g %a %n' scripts/entrypoint.sh data
getfacl data
~~~

On Windows, inspect ACLs:

~~~powershell
icacls .\data
~~~

Inside the container, run id, stat, and read/write checks under the exact application user.

### Step 4: Check Line Endings and Executability

~~~bash
file scripts/entrypoint.sh
git ls-files --stage scripts/entrypoint.sh
~~~

Confirm shebang, LF endings, executable bit, and that the interpreter exists in the image.

### Step 5: Check Mounts and Path Resolution

~~~bash
docker compose config
docker inspect app --format '{{json .Mounts}}'
docker exec app pwd
docker exec app ls -la /app
~~~

Confirm bind mount sources and targets are accurate, empty mounts do not shadow image contents, and the user has access permissions.

### Step 6: Reproduce in Linux CI

Run the build/test on a Linux runner with the exact commit and config. If the issue only happens with bind mounts, test an image built via COPY to isolate build-context problems from runtime file-sharing problems.

## 20. Container Project Portability Checklist

| Item | Question to Confirm |
| --- | --- |
| Host paths | Does configuration avoid developer drive letters or absolute host paths? |
| Container paths | Do Linux images use POSIX paths consistently? |
| Compose | Are bind mount sources and targets clearly distinguished? |
| Relative paths | Do Compose files resolve from the expected base directory? |
| Case sensitivity | Do imports, COPY instructions, and config references match exact case? |
| Duplicate case | Does the repository avoid pairs of files differing only by case? |
| Unicode | Do filenames avoid reliance on normalization or special encodings? |
| UID/GID | Do container users have numeric IDs compatible with volumes? |
| Permissions | Do files and directories have appropriate minimum modes? |
| ACLs | Do host ACLs block or grant unexpected permissions? |
| Execute bit | Do entrypoint scripts have executable mode in Git/images? |
| Symlinks | Do targets exist and remain within allowed boundaries? |
| Line endings | Do Linux scripts use LF and proper UTF-8? |
| Path length | Do names/paths stay within host or toolchain limits? |
| Build context | Do COPY/ADD instructions only reference files inside the context? |
| .dockerignore | Do patterns avoid excluding needed build files or letting secrets in? |
| Docker Desktop/WSL | Have file sharing and permission mapping been tested? |
| CI | Do builds/tests run on Linux filesystems close to production? |

## Common Misconceptions

**"Containers make every host filesystem behave like Linux."** Image filesystems have Linux semantics, yet bind mounts and build contexts remain affected by host filesystems and file-sharing layers.

**"Windows is case-insensitive so mismatched COPY casing always works."** Builders can run on Linux with case-sensitive path resolution. Casing errors may surface only in CI or production.

**"Same username means same permissions."** The kernel enforces numeric UID/GIDs. Identical usernames in container and host can map to different numeric IDs.

**"chmod 777 fixes every permission error."** ACLs, user namespaces, mount options, SELinux, filesystem mapping, and read-only mounts can still block operations; meanwhile, mode 777 grants overly broad access.

**"Bind mounts and COPY are the same."** COPY bakes files into the image at build time; bind mounts serve files from the host at runtime and can shadow existing image contents at the target path.

**"Git saves all file permissions."** Git tracks executable bits and symlink modes, not owners, groups, ACLs, or full host metadata.

**"chmod +x alone makes scripts runnable."** A valid shebang, existing interpreter, proper line endings, and execute-capable filesystem are also required.

**"Paths that look identical are always the same filename."** Unicode normalization, case sensitivity, and reserved names can cause lookups to differ across filesystems.

## Conclusion

Container portability depends on both the image and how source code and data enter the runtime. Host paths, build contexts, container paths, case sensitivity, Unicode normalization, UID/GIDs, mode bits, ACLs, symlinks, and line endings can differ across Windows, macOS, and Linux. These differences are often masked on developer machines yet surface during Linux CI builds or bind mounts on other hosts.

Use POSIX paths inside Linux images, keep source paths relative to the build context, enforce consistent filename casing, standardize line endings, commit executable bits in Git, and run containers under least-privilege UID/GIDs. With bind mounts, inspect host sources, container targets, and actual permission mappings. Testing on Linux CI and supported hosts catches portability bugs early, eliminates dependence on individual workstation setups, and makes build/deployment pipelines more reliable.
