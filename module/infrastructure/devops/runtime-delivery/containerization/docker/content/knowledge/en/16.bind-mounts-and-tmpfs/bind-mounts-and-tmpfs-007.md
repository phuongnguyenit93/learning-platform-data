# Path, Permission, and Performance Differences on Docker Desktop

## Learning Objectives

After completing this lesson, you will be able to:

- Explain how **bind mounts** and **tmpfs mounts** differ in data source, lifecycle, access permissions, and I/O cost, and pick the right mechanism when developing applications on Docker Desktop.
- Trace how files move across the macOS/Windows host, Docker Desktop's file-sharing layer, the Linux VM / WSL 2, and Linux containers without assuming every path shown inside a container is an actual path on the host.
- Write `--mount type=bind`, `-v`, and `--mount type=tmpfs` properly across Linux/macOS shells, PowerShell, and WSL environments while avoiding accidental source directory creation from path typos.
- Analyze differences involving **UID/GID**, ACLs, executable bits, case sensitivity, line endings, read-only mounts, and non-root users.
- Explain why operating on thousands of small files over a Docker Desktop bind mount can be slower than on a native Linux filesystem, and consider named volumes for dependencies/caches and tmpfs for temporary data.
- Practice reading/writing a host bind mount, inspecting mount metadata, and proving tmpfs does not retain data after a container is removed.
- Establish a diagnostic workflow when Docker Desktop reports directory-sharing errors, permission denied, missing updated files, or slow builds/tests.

## 1. Docker Desktop Introduces an Additional Filesystem Boundary

On native Linux Docker Engine, a bind mount normally connects a **path on the Linux host running the daemon** to a path inside the container. On Docker Desktop for macOS or Windows running **Linux containers**, Docker Engine runs inside a **Linux VM or Desktop-managed Linux environment**. Docker Desktop provides a file-sharing or mapping mechanism so containers can access macOS/Windows files.

~~~mermaid
flowchart LR
    A["Project folder on macOS/Windows<br/>source code, config, assets"] --> B["Docker Desktop file sharing<br/>platform/version-specific mechanism"]
    B --> C["Linux VM / WSL 2 backend<br/>Docker Engine"]
    C -->|"bind mount"| D["Linux Container<br/>/workspace"]
    E["Docker-managed named volume<br/>inside Engine environment"] --> D
    F["tmpfs<br/>kernel-managed memory"] --> D
~~~

This explains why the exact same Dockerfile or Compose file can exhibit **differences in paths, permissions, and speed** across:

- Native Linux.
- macOS Docker Desktop.
- Windows Docker Desktop from PowerShell.
- Windows Docker Desktop with WSL 2 integration, running the Docker CLI from a Linux distribution.
- Docker CLI pointing to a **remote** Docker Engine via context.

**Key principle:** Bind mounts are executed on the **Docker daemon/Engine** side, not wherever an arbitrary program invokes the Docker CLI. Docker Desktop bridges supported local host paths via file sharing; with a standard remote Engine, there is no automatic mechanism turning a laptop path into a path on the remote host.

## 2. Comparing Bind Mounts, Named Volumes, and `tmpfs`

| Feature | Bind mount | Named volume | tmpfs mount |
| --- | --- | --- | --- |
| Data source | Specific directory/file on Engine host, or host path shared by Docker Desktop. | Storage managed by a Docker volume driver. | Linux kernel memory backing a temporary mount. |
| Common syntax | `--mount type=bind,source=...,target=...` | `--mount type=volume,source=NAME,target=...` | `--mount type=tmpfs,target=...` |
| Host sees files directly | Yes, if source is an accessible host path; Desktop adds a file-sharing layer. | Do not edit manually through internal daemon mountpoints; manage via Docker/containers. | Not a persistent file directory on the host. |
| On container removal | Host files remain. | Named volume normally remains. | Container's tmpfs data is gone. |
| On new container creation | Reattaches the exact source path. | Reattaches the exact volume name. | Creates a fresh tmpfs, inheriting no prior data. |
| I/O performance on Docker Desktop | Can incur overhead across the sharing layer, especially for metadata/small files. | Usually more favorable for data frequently accessed by Linux containers. | Usually suits small/temporary data; depends on RAM, limits, and workload. |
| Use cases | Live-editing source, sharing host config/asset files. | Databases, dependencies, persistent caches/working data. | Scratch files, transient/sensitive data within a single container. |
| Primary risks | Container can read/modify host files; depends on permissions and paths. | Data can be deleted accidentally; needs backups if important. | Data lost on stop/remove, memory pressure, no absolute guarantee against swap. |

No single mechanism is "best for everything." Choose based on **data lifecycle**, host sharing needs, sensitivity, and I/O characteristics.

Practical examples:

- Source code continuously edited by a host IDE: **bind mount**.
- `node_modules` containing vast numbers of files needed only in the Linux container environment: consider a **named volume**.
- A data file that must survive application recreation: **named volume** or dedicated storage.
- A directory holding temporary files used only within a single run: **tmpfs**.

## 3. Path Rules: Source on Host, Target in Container

Explicit syntax for a bind mount:

~~~text
docker run --mount type=bind,source=<HOST_PATH>,target=<CONTAINER_PATH> IMAGE
~~~

Where:

- **`source`**: path **seen by the daemon**; on local Docker Desktop, it must be a host path supported by Desktop's file-sharing mechanism.
- **`target`**: **absolute path inside the container**, typically Linux-style such as `/workspace`.
- **`type=bind`**: does not create a Docker-managed volume; links data from the source path.

Example on Linux or a macOS terminal:

~~~bash
mkdir -p desktop-mount-lab
printf 'hello-from-host\n' > desktop-mount-lab/message.txt

docker run --rm \
  --mount "type=bind,source=$(pwd)/desktop-mount-lab,target=/workspace" \
  alpine:3.21 cat /workspace/message.txt
~~~

Expected output:

~~~text
hello-from-host
~~~

`$(pwd)` is replaced by the Bash/Zsh shell with the current **absolute path**. `/workspace` exists only **inside the container**; do not look directly for a `/workspace` directory on macOS to inspect this file.

### Relative Paths Often Cause Confusion

Avoid writing:

~~~bash
# Not portable with --mount type=bind
docker run --rm --mount type=bind,source=./desktop-mount-lab,target=/workspace alpine:3.21 ls /workspace
~~~

With `docker run --mount type=bind`, the source needs to be a valid path handled according to supported daemon/CLI syntax; for consistency across shells and platforms, pass an **absolute path**. The `.` build context in `docker build ... .` is distinct from a runtime container bind mount source.

## 4. macOS Docker Desktop: File Sharing Goes Through a Linux VM

On macOS Docker Desktop, the main filesystem is macOS (APFS or another filesystem), while Linux container processes run inside a Linux VM. When you bind-mount `/Users/me/project` to `/workspace`, Docker Desktop must map file access between the two environments.

File-sharing mechanisms vary by Docker Desktop version, machine architecture, and configuration. **VirtioFS** is a key option on macOS; historical versions/setups used other mechanisms. Do not write scripts that depend on internal VM mountpoint names or a specific implementation detail.

### Differences to Check

1. **Sharing scope**: not every macOS path is granted access to Docker Desktop by default. Directories outside allowed areas may trigger permission prompts or mount errors.
2. **Owner/permissions**: the Linux container sees UID/GID and permissions through a mapping layer; this is not necessarily a literal mirror of macOS UID/GID/ACL semantics.
3. **Case sensitivity**: many macOS volumes use case-insensitive filesystems; a Linux container may observe filename behavior different from native Linux.
4. **Small-file access time**: every `stat`, `open`, `readdir`, or burst of create/delete operations can incur extra cost across the sharing layer.
5. **File watchers**: propagating file-change events to programs inside containers depends on the backend and tooling; do not assume identical behavior to Linux ext4.

### Example Source on macOS

~~~bash
# Run inside a project directory permitted for sharing by Docker Desktop
docker run --rm \
  --mount "type=bind,source=$(pwd),target=/workspace,readonly" \
  alpine:3.21 ls -la /workspace
~~~

If Docker Desktop rejects the source, check the path and file-sharing/permissions settings in Docker Desktop for **the exact version you are running**. Never switch to `--privileged` containers to bypass a host path-sharing error.

### When to Use a Volume Instead of a Bind on macOS

For directories the app does not need edited directly from macOS—such as dependency caches or database data—a named volume generally avoids part of the host-sharing overhead. However, a named volume is less convenient than a bind mount if you want an IDE, Finder, or host tools to read/edit individual files immediately.

## 5. Windows Docker Desktop: PowerShell, WSL 2, and Two Ways to Store Source

Windows adds two common workflows:

- **Windows shell** (PowerShell/Windows Terminal) with projects on `C:\Users\...` or a Windows drive.
- **WSL 2 Linux shell** (Ubuntu and supported distros) with projects inside `/home/<user>/project` or under `/mnt/c/Users/...`.

When running Docker Desktop with the WSL 2 backend, Docker Engine runs inside a Desktop-managed Linux environment. Docker Desktop integrates with enabled WSL distros; you normally do not need to install a second standalone Docker daemon inside the distro just to use Desktop.

### 5.1. From PowerShell Using a Windows Host Path

~~~powershell
# Create directory/file in PowerShell's current directory
$src = Join-Path (Get-Location).Path 'desktop-mount-lab'
New-Item -ItemType Directory -Path $src -Force | Out-Null
Set-Content -LiteralPath (Join-Path $src 'message.txt') -Value 'hello-from-windows-host' -Encoding Ascii

# Docker Desktop maps the Windows source into the Linux container.
docker run --rm --mount "type=bind,source=$src,target=/workspace,readonly" alpine:3.21 cat /workspace/message.txt
~~~

Here `$src` is typically an absolute Windows path. Double quotes around the whole `--mount` argument help PowerShell pass a single argument when paths contain spaces.

Do not use `$(pwd)` in PowerShell assuming it behaves identically to Bash across all versions. Constructing paths with `Join-Path` and checking `$src` before running is clearer. Special paths (commas, Unicode characters, unsupported shares) should be tested against your CLI/Compose version.

### 5.2. From a WSL 2 Linux Shell

~~~bash
# Run inside a WSL distro integrated with Docker Desktop
mkdir -p ~/desktop-mount-lab
printf 'hello-from-wsl\n' > ~/desktop-mount-lab/message.txt
cd ~/desktop-mount-lab

docker run --rm \
  --mount "type=bind,source=$(pwd),target=/workspace,readonly" \
  alpine:3.21 cat /workspace/message.txt
~~~

The expected output is `hello-from-wsl`. The project directory lives on the distro's Linux filesystem (`/home/...`), not the same path as `C:\Users\...` on the Windows host.

### 5.3. How `/home/...` Differs from `/mnt/c/...`

In WSL 2:

| Project location | Characteristics | Recommendation |
| --- | --- | --- |
| `/home/user/project` | Linux filesystem of the WSL distro, typically on an ext4 virtual disk. | Usually suitable when toolchains/`node_modules` execute inside Linux containers/WSL and touch many small files. |
| `/mnt/c/Users/.../project` | Windows drive accessed through WSL integration layer. | Convenient for Windows host apps, yet heavy small-Linux-file operations can be slower; watchers/permissions differ. |
| `C:\Users\...\project` from PowerShell | Windows path mapped by Docker Desktop when bound into Linux containers. | Fits Windows workflows; verify performance and file sharing. |

Do not claim "every WSL project is always faster": results depend on Docker Desktop version, backend, file types, antivirus, resource configuration, filesystem, and operation mix. For Node, Python, PHP, or monorepos with vast numbers of small files, placing source code inside WSL's Linux filesystem is usually a worthwhile performance test.

### 5.4. Case Sensitivity and Line Endings

Many Linux applications distinguish `Config.json` from `config.json`; default Windows filesystems are typically case-insensitive compared to Linux ext4. If a team develops across both Linux and Windows, standardize filenames, Git settings, and CI testing on Linux.

In addition, scripts saved with **CRLF** can produce errors such as `/bin/sh^M: bad interpreter` or `not found` when run inside a Linux container. This is a **file content / line-ending** issue, not evidence of a broken bind mount. Normalize scripts to LF and verify executable bits and shebangs.

## 6. Caution When Using a Remote Docker Context

Suppose the Docker CLI on a laptop is using a remote context:

~~~bash
docker context show
docker context ls
docker info --format 'Engine={{.Name}} OSType={{.OSType}}'
~~~

If the context points to a Docker Engine on another server, `--mount type=bind,source=/home/me/project,target=/workspace` is resolved by the daemon against **the server's** filesystem, rather than automatically sharing an identically named laptop directory. The path strings might look identical, yet they are two distinct systems.

Docker Desktop supports file sharing **from the local host into the local VM** through Desktop's mechanisms; it **does not turn an arbitrary remote Docker Engine into an automatic mount point for your laptop's filesystem**.

Before troubleshooting "container cannot see files," confirm:

1. Is the Docker CLI pointing to the right Engine?
2. Is the Engine on local Desktop or a remote host?
3. Does the source path actually exist **where the daemon needs to reach it**?
4. Is the path within Desktop's allowed sharing scope?

## 7. `--mount` and `-v` Differ When the Source Path Does Not Exist

Two common syntaxes:

~~~bash
# Explicit syntax
docker run --rm \
  --mount "type=bind,source=$(pwd)/desktop-mount-lab,target=/workspace" \
  alpine:3.21 ls /workspace

# Short syntax
docker run --rm \
  -v "$(pwd)/desktop-mount-lab:/workspace" \
  alpine:3.21 ls /workspace
~~~

**Key difference:** When the source is a **bind mount**:

- With `--mount type=bind`, Docker usually **fails with an error** if the source path does not exist.
- With `-v /path/on/host:/path/in/container`, Docker can **auto-create the source path as a directory** if it does not exist yet.

For example, mistyping `src` as `scr` can cause `-v` to create an empty directory, making the container app see missing source files even though the mount "succeeded."

~~~text
project/
├── src/           # actual source
└── scr/           # can be created accidentally by a mistyped -v
~~~

For important data or configuration, prefer `--mount` and check source existence before running. In Docker Compose, `bind.create_host_path: false` helps avoid silently creating new source paths in supporting configurations.

**Do not confuse `-v NAME:/data` with a bind mount:** If `NAME` is not a host path and is a valid Docker volume name, Docker uses a **named volume**. Paths containing `:` on Windows make short syntax even easier to misparse; using explicit `--mount` avoids guesswork.

## 8. Compose Paths Resolve by Project/Config, Not by Container `WORKDIR`

Example project:

~~~text
desktop-project/
├── compose.yaml
├── src/
│   └── app.js
└── logs/
~~~

A Compose file:

~~~yaml
services:
  dev:
    image: alpine:3.21
    command: ["sh", "-c", "sleep 3600"]
    working_dir: /workspace
    volumes:
      - type: bind
        source: ./src
        target: /workspace/src
        read_only: true
        bind:
          create_host_path: false
~~~

Here `./src` is a **host-side relative path per Compose project/config rules**, not `/workspace/src` inside the container. When using multiple `-f` flags, `--project-directory`, or Compose files in other directories, verify how Compose determines the base path; normally relative paths resolve against the root Compose file's directory or configured project directory.

To verify the resolved configuration:

~~~bash
docker compose config
docker compose up -d
docker compose exec dev ls -la /workspace/src
docker compose down
~~~

These commands apply only if you already created `src/` and the Compose file as above. `docker compose config` shows configuration after interpolation and normalization, yet **does not prove file sharing, permissions, or data contents work**; you still must test with an actual container.

## 9. File Permissions on macOS/Windows Do Not Always Match Linux UID/GID

Linux containers use UID/GID, mode bits, and kernel security mechanisms. macOS hosts use POSIX permissions alongside their own ACLs/policies; Windows uses NTFS/ACLs and a different identity model. Docker Desktop sits between the two environments when bind-mounting host files into Linux containers.

Example viewing identity and permissions from inside a container:

~~~bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/desktop-mount-lab,target=/workspace" \
  alpine:3.21 sh -c 'id; ls -ld /workspace; ls -l /workspace'
~~~

The output of `id` and `ls -l` shows how the **Linux container perceives** owner/group/mode. It does not necessarily match how Windows Explorer or macOS Finder displays permissions on that same file.

### 9.1. Why `chmod` or `chown` Can Be Surprising

On a bind mount from Windows NTFS or macOS via Desktop, changing UID/GID and permissions from inside the container can be restricted, emulated, or dependent on backend/file sharing. Do not assume:

- `chown -R 1000:1000 /workspace` inside a container always changes host ownership the way native Linux does.
- A Windows account shares the same numeric UID as a Linux container.
- `chmod 777` is a safe fix for any error.
- Root inside a container is allowed to write any file beyond host permissions and sharing constraints.

Before changing permissions, check **host ACLs**, Desktop sharing permissions, mount mode, container user, and filesystem characteristics.

### 9.2. Use Read-Only Mounts When Only Reading Is Needed

~~~bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/desktop-mount-lab,target=/workspace,readonly" \
  alpine:3.21 sh -c 'cat /workspace/message.txt; id'
~~~

`readonly` prevents the container from writing through that mount. This reduces blast radius, especially for config files or read-only assets; however, it **does not encrypt data** and does not replace restricting privileges on other mounts or the Docker daemon.

### 9.3. What Permissions Does a Non-Root Container Need?

Example:

~~~bash
docker run --rm \
  --user 10001:10001 \
  --mount "type=bind,source=$(pwd)/desktop-mount-lab,target=/workspace,readonly" \
  alpine:3.21 sh -c 'id; cat /workspace/message.txt'
~~~

The command can succeed if the file-sharing backend and host permissions allow reading. If it reports `Permission denied`, check `id`, `ls -ld` on each path segment, host ACLs, Docker Desktop file sharing, and security configuration. Never switch reflexively to `--privileged` or root.

## 10. Bind Mounts Can Obscure Files in the Image

Suppose the image already contains `/app/config.json` or an `/app/node_modules` directory. When bind-mounting a host source directory onto **`/app` itself**, pre-existing image content under that path can be **obscured** by the mounted content.

~~~mermaid
flowchart LR
    A["Image contains /app/node_modules"] --> C["Container filesystem"]
    B["Host project bound onto /app"] --> C
    C --> D["Under /app is host mount content<br/>old image files are obscured at mountpoint"]
~~~

Example:

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY src/ ./src/
CMD ["node", "src/server.js"]
~~~

If you run:

~~~bash
# Illustrative: host source may not contain node_modules yet.
docker run --rm -v "$(pwd):/app" node-app:dev
~~~

`node_modules` installed in the image may no longer be visible under `/app` because the host bind mount obscures the image filesystem at the mountpoint. This is a common cause of "build succeeded, yet dev container reports missing dependencies."

**Remediation:** Mount source into an appropriate directory, place dependencies/caches in a separate named volume, or keep production image runs independent of bind sources. For production, prefer artifacts packaged in the image, using volumes/bind mounts only for data that genuinely must be separated.

## 11. Docker Desktop Performance: Metadata I/O Is Often the Bottleneck

The path of a file operation from a Linux container to a host file on macOS/Windows may pass through file sharing and virtualization layers, introducing overhead not present at the same level on native Linux.

Workloads where the difference stands out:

- `npm install`/`npm ci`, JavaScript package managers creating many small files and nested directories.
- Python virtualenv/`pip install`, PHP Composer, Ruby gems, and large dependency trees.
- File-change watchers, app reloaders, and test frameworks scanning the entire source tree.
- IDEs/indexers and programs performing heavy `stat`/`readdir` calls.
- Databases issuing fsync/transactions to a host bind directory, incurring both overhead and filesystem semantics concerns.

By contrast, sequentially reading a single large file or running an app using only files packaged in the image can have a very different profile.

### Identifying the Influencing Factors

| Factor | Potential impact | What to try |
| --- | --- | --- |
| Source on macOS host | Must traverse sharing layer into Linux VM. | Check current file-sharing settings; use named volumes for dependencies/caches. |
| Source under `/mnt/c` on WSL 2 | Linux file operations over the Windows filesystem can be costly. | Try moving the project to the Linux `/home/...` filesystem in the WSL distro. |
| Source on WSL Linux filesystem | Generally better aligned with Linux metadata operations. | Keep toolchain/containers running in the same WSL environment and measure real workload. |
| Hundreds of thousands of `node_modules` files on bind | Heavy metadata I/O. | Mount a named volume at `/workspace/node_modules`. |
| Database continuously writing to host bind | I/O and sync can be slow or have different semantics. | Use a named volume or supported storage; test backups/consistency. |
| File watcher misses events | Sharing/backend and source location differ from native Linux. | Move source, update toolchain, test bounded polling settings. |
| Host antivirus/indexer | Can increase file I/O latency. | Review configuration per security policy; do not disable protections carelessly. |

**There is no absolute ranking** such as "tmpfs is always faster than volumes" or "VirtioFS always has the same speed." Measure on your real machine, Desktop version, backend, operation mix, and resource limits.

## 12. Putting Dependencies in a Named Volume to Reduce File-Sharing Overhead

Example Compose configuration for Node.js development:

~~~yaml
services:
  dev:
    image: node:22-alpine
    working_dir: /workspace
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      # Host project so IDE edits source and container reads changes.
      - type: bind
        source: .
        target: /workspace
      # Docker-managed node_modules, avoiding thousands of files on the host bind.
      - type: volume
        source: dependencies
        target: /workspace/node_modules
    tmpfs:
      - /tmp/work

volumes:
  dependencies:
~~~

Save as `compose.yaml` at the root of a valid Node project and run on a **lab** Engine:

~~~bash
docker compose config
docker compose up -d
docker compose exec dev sh -c 'node --version; ls -ld /workspace /workspace/node_modules'
docker compose down
~~~

These commands check basic mounts and runtime without installing dependencies automatically. For a project with `package-lock.json`, you can enter the container to run `npm ci` once write permissions are verified:

~~~bash
docker compose run --rm dev npm ci
~~~

When executed, npm writes into the named volume mounted at `/workspace/node_modules`. **Compose `down` does not delete named volumes by default**; if you want to clean them up, do so deliberately after verifying data.

### Trade-offs

**Pros:** Reduces the number of dependency files synced directly through the host filesystem, avoids `node_modules` conflicts between Windows/macOS and Linux containers, and can improve heavy metadata operations.

**Cons:** IDEs and tools running on the host cannot directly see the volume's contents like a regular project directory; some toolchain commands must run inside the container. If UID/GID, lockfile, or platform changes, the dependency volume may need reinstalling per workflow.

Therefore, this is a **development workflow choice**, not a mandatory setup for every repository.

## 13. What Is `tmpfs` and Where Does It Live on Docker Desktop?

**tmpfs** is a temporary filesystem managed by the Linux kernel, primarily using memory. With Docker Desktop running Linux containers, tmpfs lives **inside the Engine's Linux VM/kernel environment**, not in a shared macOS or Windows host directory.

~~~mermaid
flowchart TB
    A["Docker Desktop Linux VM/WSL backend"] --> B["Linux kernel"]
    B --> C["Container A<br/>tmpfs /run/scratch"]
    B --> D["Container B<br/>tmpfs /run/scratch"]
    C -. "Do not share data merely by matching target path" .- D
    C --> E["Container A removed<br/>tmpfs mount vanishes"]
~~~

Characteristics:

- Tmpfs data is not packaged into image layers.
- Tmpfs is not a named volume; it cannot be reattached by name to read a previous container's data.
- Data normally disappears when the container stops/is removed or the mount ends; do not use it for important data requiring persistence.
- RAM usage can impact the Linux VM's memory, cgroup limits, OOM behavior, and other workloads.
- **Do not say "tmpfs is guaranteed never to touch disk"**: depending on kernel policy, swap, and infrastructure, memory pages can be swapped out. For high-sensitivity secrets, evaluate swap policies, memory dumps, permissions, and credential lifecycles.

On **Windows containers**, Docker tmpfs mounts are not supported the way they are for Linux containers. This lesson applies strictly to Docker Desktop's **Linux container backend**.

## 14. Creating `tmpfs` with Size and Permission Limits

Common syntax:

~~~bash
docker run --rm \
  --mount type=tmpfs,target=/run/scratch,tmpfs-size=16777216 \
  alpine:3.21 sh -c 'echo temporary > /run/scratch/info.txt; cat /run/scratch/info.txt'
~~~

`16777216` bytes is 16 MiB. This limit caps how large the filesystem can grow; it does not pre-allocate that entire amount of RAM at container startup.

Alternative form:

~~~bash
docker run --rm \
  --tmpfs /run/scratch:rw,size=16m,mode=1770 \
  alpine:3.21 sh -c 'ls -ld /run/scratch'
~~~

The `--tmpfs` and `--mount type=tmpfs` flags accept slightly different option syntax depending on Docker CLI/Engine version; consult docs for your version when specifying `mode`, `uid`, or `gid`. Do not mechanically transfer `readonly` semantics from bind mounts to every tmpfs option.

### When to Use `tmpfs`

Suitable cases:

- Intermediate data for request processing, unneeded after the container finishes.
- Temporary files when running with a read-only root filesystem.
- A working area intended to reduce persistent storage writes, once swap risks have been evaluated.

**Unsuitable** cases:

- Database data directories requiring recovery after crash/redeploy.
- User uploads that must still be downloadable tomorrow.
- Build caches meant to be reused across multiple container runs.
- Sole storage for long-lived private keys lacking recovery or controls.

### Combining a Read-Only Rootfs with `tmpfs`

~~~bash
# Illustrates policy for apps capable of running with a read-only rootfs.
docker run --rm --read-only \
  --mount type=tmpfs,target=/tmp,tmpfs-size=16777216 \
  alpine:3.21 sh -c 'printf "ok\n" > /tmp/probe; cat /tmp/probe'
~~~

`--read-only` makes the container's root filesystem read-only, while the separate tmpfs mount at `/tmp` remains writable per permissions. This is one piece of hardening; it does not replace restricting capabilities, network, users, and resources.

## 15. Lab A: Verifying Bind Mounts on Linux/macOS or a WSL Shell

This lab requires no Dockerfile build. It uses only `alpine:3.21` and a host directory you create.

**Preflight:** Docker Engine Linux containers are running, Docker context points to an **authorized local Desktop/Engine**, the project directory is dedicated to the lab, and you are not running commands against a directory containing production data.

### Step 1 — Create the Host Source

~~~bash
mkdir -p desktop-mount-lab
printf 'created-on-host\n' > desktop-mount-lab/message.txt
~~~

### Step 2 — Container Reads the Source

~~~bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/desktop-mount-lab,target=/workspace,readonly" \
  alpine:3.21 cat /workspace/message.txt
~~~

Expected output:

~~~text
created-on-host
~~~

### Step 3 — Have the Container Append a Line and Check from the Host

~~~bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/desktop-mount-lab,target=/workspace" \
  alpine:3.21 sh -c 'printf "written-from-container\n" >> /workspace/message.txt'

cat desktop-mount-lab/message.txt
~~~

Output:

~~~text
created-on-host
written-from-container
~~~

This is **real host data**, not inside the container's writable layer. The container was removed by `--rm`, yet the host file contents remain.

### Step 4 — Inspect Mount Metadata

~~~bash
docker run -d --name desktop007-inspect \
  --mount "type=bind,source=$(pwd)/desktop-mount-lab,target=/workspace,readonly" \
  alpine:3.21 sleep 3600

docker inspect --format '{{json .Mounts}}' desktop007-inspect
docker exec desktop007-inspect cat /workspace/message.txt
docker stop desktop007-inspect
docker rm desktop007-inspect
~~~

In `.Mounts`, find `Type=bind`, `Destination=/workspace`, and `RW=false`. `Source` is the path represented by the daemon/Desktop for the mount; it may differ from the host shell's path string because of the mapping layer.

### Step 5 — Clean Up Lab-Created Data

You can keep `desktop-mount-lab` for further practice. If you want to remove it, delete **only the exact directory you created** after checking host contents. Do not run recursive delete commands from inside a container when the source binds to a broad host directory.

## 16. Lab B: Equivalent on Windows PowerShell

Use **Windows Docker Desktop in Linux containers mode** and a local PowerShell directory permitted for sharing by Desktop.

~~~powershell
# Prepare Windows host source
$src = Join-Path (Get-Location).Path 'desktop-mount-lab'
New-Item -ItemType Directory -Path $src -Force | Out-Null
Set-Content -LiteralPath (Join-Path $src 'message.txt') -Value 'created-on-windows-host' -Encoding Ascii

# Read-only bind: container reads host file only
docker run --rm --mount "type=bind,source=$src,target=/workspace,readonly" alpine:3.21 cat /workspace/message.txt

# Writable bind: container appends a line, host sees the change
docker run --rm --mount "type=bind,source=$src,target=/workspace" alpine:3.21 sh -c 'echo written-from-linux-container >> /workspace/message.txt'
Get-Content -LiteralPath (Join-Path $src 'message.txt')
~~~

If `$src` contains commas or special characters affecting the `--mount` parser, or resides on a drive not shared by Desktop, try a simple test directory in a supported area and check `docker info`/Desktop settings. Do not assume UNC paths, network shares, or external drives are mapped automatically the same way user directories are.

**Do not mix Bash `$(pwd)` commands with PowerShell `Join-Path` syntax.** They serve different shells, whereas **the target inside the Linux container remains `/workspace`** in both examples.

## 17. Lab C: Proving `tmpfs` Does Not Retain Data After Container Removal

This lab runs a background container so you can `exec` in to inspect the file, then removes the container and creates a new tmpfs at the same target.

### Step 1 — Verify the Container Name Is Not Already In Use

~~~bash
docker ps -a --filter name=desktop007-tmpfs
~~~

If the name is already taken by another workload, pick a unique name; **do not delete someone else's container**.

### Step 2 — Create a Container with a 16 MiB `tmpfs`

~~~bash
docker run -d --name desktop007-tmpfs \
  --mount type=tmpfs,target=/run/scratch,tmpfs-size=16777216 \
  alpine:3.21 \
  sh -c 'printf "one-container-only\n" > /run/scratch/state.txt; sleep 3600'
~~~

Inspect:

~~~bash
docker exec desktop007-tmpfs cat /run/scratch/state.txt
docker inspect --format '{{json .Mounts}}' desktop007-tmpfs
~~~

In `.Mounts`, `Type` is `tmpfs` and `Destination` is `/run/scratch`. There is no persistent volume name to reattach.

### Step 3 — Remove the Container and Create Another `tmpfs`

~~~bash
docker stop desktop007-tmpfs
docker rm desktop007-tmpfs

docker run --rm \
  --mount type=tmpfs,target=/run/scratch,tmpfs-size=16777216 \
  alpine:3.21 \
  sh -c 'if [ -e /run/scratch/state.txt ]; then echo unexpected-existing-file; else echo fresh-empty-tmpfs; fi'
~~~

Expected output:

~~~text
fresh-empty-tmpfs
~~~

Data from the previous container is not inherited. **This is the expected behavior of tmpfs**, not a Docker Desktop bug or permission error.

### Step 4 — Contrast with Bind Mounts

In Labs A/B, data written from the container remained in the host file after the container vanished. In Lab C, the data lived only inside the old container's tmpfs, and the new tmpfs does not contain that file.

This difference is why you should not use tmpfs in place of volumes when building databases or apps requiring persistence.

## 18. Evidence-Based Performance Measurement

To decide whether a directory belongs on a bind mount or a named volume, measure **the same workload**, the same container image, and the right Docker Engine. Do not rely solely on an "X times faster" claim from another system.

### Suggested Experiment Matrix

| Condition | Test | What to record |
| --- | --- | --- |
| Linux source on WSL `/home` | Scan/create many small files inside container with bind source. | Duration, CPU, RAM, file count, and watcher responsiveness. |
| Source on Windows `/mnt/c` | Run identical workload. | Delta vs. Linux filesystem, host I/O impact. |
| Named volume | Run equivalent file operations on Docker-managed volume. | Metadata cost inside Linux VM, data lifecycle. |
| tmpfs | Run small temporary operations within RAM limits. | Speed and memory/cgroup usage increase. |
| Image layer / container writable layer | Read or write inside container without host bind. | Baseline reference; note overlay mechanics and kernel cache. |

### Small Example to Observe File Operation Cost

With the lab's `desktop-mount-lab` directory still present:

~~~bash
# Creates exactly 200 small files in the lab directory; do not use on a real project.
time docker run --rm \
  --mount "type=bind,source=$(pwd)/desktop-mount-lab,target=/work" \
  alpine:3.21 \
  sh -c 'i=0; while [ "$i" -lt 200 ]; do : > "/work/perf-$i.txt"; i=$((i+1)); done'
~~~

Comparison experiment with a named volume:

~~~bash
docker volume create desktop007-perf
time docker run --rm \
  --mount type=volume,source=desktop007-perf,target=/work \
  alpine:3.21 \
  sh -c 'i=0; while [ "$i" -lt 200 ]; do : > "/work/perf-$i.txt"; i=$((i+1)); done'
~~~

Once you confirm the volume holds only lab data and no containers use it, you can remove it:

~~~bash
docker volume rm desktop007-perf
~~~

**Methodology note:** `time docker run` includes container startup and can be affected by kernel caching; a 200-file test is too small to represent all workloads. Repeat multiple runs, test suitable file counts, profile operations separately, and avoid running heavy benchmarks on a Docker Engine hosting critical workloads.

In PowerShell, replace `time` with `Measure-Command` around a suitable script block; do not copy Bash syntax verbatim into PowerShell. Never draw optimization conclusions from a single run.

### Resource Monitoring

~~~bash
docker stats
docker system df
~~~

`docker stats` helps observe container resources, yet memory/CPU/I/O metrics do not directly isolate file-sharing layer latency. On Docker Desktop, also inspect VM RAM/CPU limits, host load, and workload metrics. Do not treat `docker system df` as a direct measurement of bind mount latency.

## 19. File Watchers and Consistency When Editing in an IDE

In development, you edit files on the host in an IDE and expect the Linux app inside the container to reload automatically. Whether updated file contents appear and whether **file-change events** are delivered are two separate questions:

1. **Does the new file content appear inside the container?** You can verify with `cat` or checksums on both host and container.
2. **Did the watcher receive the event?** Depends on filesystem, file-sharing backend, and watching tool.

Example when a watcher fails to react:

~~~bash
# Suppose your dev container is running and has /workspace/src
docker exec CONTAINER_NAME sh -c 'ls -l /workspace/src; date'
~~~

First check the actual path and file contents. If the updated content is visible yet the app did not reload, check watcher/polling configuration and the file-sharing environment. Some tools support **polling** to check for changes periodically, though polling can increase CPU, battery, and I/O usage; enable it only after diagnosing the cause and picking reasonable intervals.

Docker Compose includes development workflows such as **Compose Watch** in supported versions, which can sync or rebuild on file changes. This is an alternative to direct bind sources, not a default solution for every stack. Check your Compose version and sync/ignore rules before adopting it.

## 20. Bind Mount and `tmpfs` Security on Docker Desktop

Bind mounts can grant a container access to **real files on the host**. A container running an untrusted image with `$HOME` or an entire host drive mounted writable can read or modify data unrelated to the application.

Principles:

- **Minimal mount scope**: pass only the needed directory/file; never mount your home directory or the Docker socket unnecessarily.
- **Prefer read-only** for source code/configs that only need reading; do not let containers alter host files accidentally.
- **Do not assume "it's inside a VM" makes host data safe**; file sharing is an intentional bridge and creates an access surface.
- **Use non-root** where possible, while still verifying ACLs and mapped permissions; non-root alone is not a complete security boundary.
- **Tmpfs is not a secret manager**: data can appear in process memory, logs, dumps, or swap; use Docker/BuildKit secrets or proper credential delivery mechanisms when needed.
- **Avoid `--privileged`, `chmod 777`, and opening ACLs on whole directories** just to work around a mount error.
- **Verify Docker context** before running: acting on a wrong remote mount path or production resource is a distinct operational risk.

### Reference Write-Restricted Configuration

~~~bash
# For lab use: read-only root filesystem, read-only host code,
# only temporary tmpfs for the program to create small files.
docker run --rm --read-only --user 10001:10001 \
  --mount "type=bind,source=$(pwd)/desktop-mount-lab,target=/workspace,readonly" \
  --mount type=tmpfs,target=/tmp,tmpfs-size=16777216 \
  alpine:3.21 sh -c 'cat /workspace/message.txt; printf "ok\n" > /tmp/healthcheck'
~~~

Depending on tmpfs permissions and Desktop file sharing, user 10001 may need permission to read host files and write tmpfs. On error, inspect actual permissions rather than reflexively adding root or widening host permissions. This is an access-boundary example, not a complete production configuration.

## 21. Practical Troubleshooting Table

| Symptom | Possible cause | Investigation / remediation |
| --- | --- | --- |
| `invalid mount config for type "bind": bind source path does not exist` | Wrong source path, wrong shell, or absent where the daemon looks. | Print absolute path; check Desktop sharing / remote context; create exact directory if in a lab. |
| `-v` gives no error, yet container sees an empty directory | Docker auto-created a source directory from a typo. | Check `docker inspect .Mounts`, host path, and use `--mount` to fail early. |
| `Mounts.Source` differs from Windows/macOS string entered | Docker Desktop translates paths into the Linux VM. | Cross-check actual data and host source; do not rely on internal mountpoint paths. |
| Docker Desktop reports `Mounts denied` or unshared folder | Source lies outside Desktop's permitted paths or is blocked by OS. | Check file-sharing and host privacy permissions; share only the required folder. |
| `Permission denied` despite successful mount | Different Linux UID/GID, restrictive host ACLs, readonly mount, or security policy. | `id`, `ls -l`, inspect `RW`, check Windows/macOS ACLs. |
| `chown` has no expected effect on Windows bind | NTFS/ACLs do not map identically to Linux ownership. | Adjust permissions at host layer or use a named volume for Linux-managed data. |
| Script running in Linux reports `bad interpreter` or `^M` | File saved with CRLF or wrong shebang. | Normalize to LF; check executable bit and interpreter. |
| Two files differing only in case collide | Host filesystem is case-insensitive. | Standardize filenames or put the project on a Linux filesystem with proper semantics. |
| `npm ci`/`composer install` slow on bind | Many small-file operations across the file-sharing layer. | Try a named volume for dependencies or source on WSL Linux fs; re-measure. |
| Source changed, yet hot reload did not fire | Watcher events not delivered or watcher misconfigured. | Check contents in container; test bounded polling or Compose Watch. |
| `docker exec` misses file just edited on laptop | Wrong path mounted, remote context, or obscured by another mount. | Inspect `.Mounts`, verify source/target and Desktop sharing. |
| Bind mount hides `node_modules` installed in image | Binding host over whole app dir obscures image files. | Separate mounts, use a named volume for `node_modules`, or drop bind in production. |
| Tmpfs has files while running, lost after recreate | Tmpfs is temporary for the mount/container lifecycle. | Use a named volume if persistence is required. |
| Tmpfs reports `No space left on device` | Hit `tmpfs-size` ceiling or resource limits. | Check files and size, memory/cgroup; choose sensible cap and avoid unbounded temp files. |
| Tmpfs causes OOM or container kill | Increased memory usage under VM/cgroup limits. | Monitor `docker stats`, cap tmpfs and workload; address memory pressure. |
| `tmpfs` fails with Windows containers | Linux tmpfs is not supported the same way as on Linux backend. | Switch to Linux containers for the lab or use a Windows-compatible mechanism. |
| Running from PowerShell, `/home/user` path not found | Confused Windows host path with WSL/Linux path. | Identify shell environment and store project in the matching location. |
| `docker compose down -v` deleted dependency volume | Compose was instructed to remove project named/anonymous volumes. | Check data/backups; omit `-v` from default cleanup if volumes are still needed. |

### Short Diagnostic Workflow

1. **Right daemon and backend?** `docker context show`, `docker info`, Docker Desktop Linux containers mode.
2. **Where does the source live?** macOS, Windows PowerShell path, WSL `/home` vs. `/mnt/c`, or remote host.
3. **What is the mount type?** `docker inspect .Mounts`: bind, volume, or tmpfs; check destination and `RW`.
4. **Are file contents right?** Read the file on both host and container; compare names, casing, and line endings.
5. **Which permission blocks access?** Linux UID/GID, Windows/macOS ACLs, readonly mode, Desktop sharing.
6. **If slow, what is the workload?** Metadata/small files, watcher events, fsync, cache, or CPU/network.
7. **Does data need persistence?** If yes, do not leave it solely in tmpfs or the writable layer.

## 22. Case Study: Slow Node Development and Missing Dependencies After Source Bind

A Node.js team develops on Windows Docker Desktop. The repo sits at `C:\Users\dev\project`. The Dockerfile builds an image that ran `npm ci`, yet Compose binds the entire host repo onto `/app`:

~~~yaml
services:
  api:
    image: api:dev
    working_dir: /app
    volumes:
      - .:/app
~~~

**Symptoms:**

- The container reports missing modules even though the Dockerfile installed dependencies.
- Running `npm install` inside the container takes a long time and creates thousands of files in the Windows repo.
- Editing files in the IDE occasionally fails to trigger watcher reloads.

**Layer-by-layer analysis:**

1. Binding `.:/app` can **obscure** `/app/node_modules` from the image.
2. The package manager writes thousands of files onto the Windows host bind, amplifying metadata I/O across Desktop/WSL.
3. File watchers encounter semantics and event forwarding different from native Linux.
4. Running the container as root to "fix" it fails to address the root cause and increases write-permission risks.

**An alternative development setup:**

~~~yaml
services:
  api:
    image: node:22-alpine
    working_dir: /app
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - type: bind
        source: .
        target: /app
      - type: volume
        source: api_deps
        target: /app/node_modules

volumes:
  api_deps:
~~~

After `docker compose up -d`, dependencies can be installed into the named volume with `docker compose exec api npm ci` when `package.json`/lockfile and permissions allow. If using WSL 2, try placing the source under `/home/...` and re-measuring the same workload.

**Trade-off:** Named volumes isolate dependencies cleanly inside the Linux VM, yet tooling running directly on the Windows host cannot directly access `node_modules`; in that case run linting/tests/IDE integration inside the container or WSL. A good workflow is chosen by **collaboration needs, file watchers, and measurement**, not a single benchmark alone.

## 23. Self-Check Questions

**Q1.** On macOS Docker Desktop, does a bind mount from `/Users/me/project` to `/workspace` bypass the Linux VM completely?

*Hint:* No. Linux containers/daemon run via the VM environment and Desktop's file-sharing mechanism.

**Q2.** For a non-existent source directory, how do `-v` and `--mount type=bind` usually differ?

*Hint:* `-v` can auto-create the source directory, whereas `--mount type=bind` usually fails with an error. Hence `--mount` catches typos.

**Q3.** On Windows WSL 2, why can a project under `/home/user/project` be better suited than `/mnt/c/...` for Linux toolchains with many small files?

*Hint:* WSL's Linux filesystem typically avoids part of the overhead of metadata operations across the Windows drive; still measure per workload.

**Q4.** A Linux container reports file owner UID 1000. Can you deduce that the host Windows ACL belongs to user 1000?

*Hint:* No. Docker Desktop uses a filesystem mapping layer; Windows ACLs are not simply Linux UID/GIDs.

**Q5.** A host source code bind mount gives the container read-write permissions. Can deleting a file with a command inside the container delete the host file?

*Hint:* Yes. A bind mount links to actual host data, not an image copy.

**Q6.** Why can `node_modules` disappear after binding the entire project onto `/app`?

*Hint:* The bind mount obscures files pre-existing in the image at that same mountpoint.

**Q7.** Is `tmpfs` the right choice to keep uploads across container recreates?

*Hint:* No. Tmpfs data does not persist across the container lifecycle; use a named volume or appropriate storage.

**Q8.** Does using `tmpfs` to hold secrets guarantee absolutely that the data will never hit disk?

*Hint:* No. Swap, memory dumps, and kernel policies must still be evaluated; tmpfs does not replace a secret manager.

**Q9.** `docker inspect .Mounts` shows `Type=bind` and `RW=false`. What does that prove?

*Hint:* The container has a bind mount configured read-only at that destination; it does not prove all other mounts are read-only.

**Q10.** Why is timing `docker run` once with `time` insufficient to conclude how much slower bind mounts are than named volumes?

*Hint:* Elapsed time includes startup, cache effects, background I/O, and host variables; you must repeat runs and measure equivalent workloads.

## 24. Checklist for Projects Running on Docker Desktop

- [ ] Identify host OS, Docker Desktop backend, Docker context, and Linux/Windows container mode.
- [ ] Explicitly record host source path and container target path; do not confuse WSL `/home` with Windows `C:\...`.
- [ ] Prefer absolute paths with `--mount type=bind`; avoid auto-creating sources on typos.
- [ ] Verify the directory is properly shared by Docker Desktop and host ACLs grant needed access.
- [ ] Mark bind mounts read-only when only reading is required; avoid mounting all of home/disks unnecessarily.
- [ ] Do not rely on `chown`/`chmod` on host binds behaving identically to native Linux ext4.
- [ ] Check case sensitivity, executable bits, Git line endings, and file watchers on the actual OS.
- [ ] Avoid accidentally obscuring image dependencies/files by binding the project root over them.
- [ ] Try named volumes for high-small-file directories or data needing persistence; keep backups for important data.
- [ ] Use tmpfs for temp files, set memory limits, and remember data vanishes on recreate.
- [ ] Measure latency, metadata I/O, CPU, and resource usage instead of optimizing by guesswork.
- [ ] Ensure Compose does not delete needed named volumes via `down --volumes`.
- [ ] Re-verify `docker inspect .Mounts` and the real app after configuration changes.

## 25. Summary

On Docker Desktop, **bind mounts bridge the macOS/Windows (or WSL 2) filesystem and Linux containers**, so you must pay attention to path locations, file permissions, semantics, and file-sharing costs. **Named volumes** are usually better for data that Linux containers manage long-term or access with high small-file density; **tmpfs** suits temporary data within a container, not persistence.

When encountering errors or poor performance, follow the sequence: **right context/Engine → right source/target paths → right mount type → permissions/ACLs → file content/casing/line endings → cache/I/O/watchers → re-evaluate bind/volume/tmpfs**. Practicing and measuring on your exact Docker Desktop version and backend matters more than absolute optimization rules. This knowledge provides the foundation for authoring Dockerfiles, BuildKit setups, Compose configs, and operating stateful containers safely across operating systems.

## Official References

- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): source/target, read-only, host paths, and `--mount`/`-v` differences.
- [Docker Docs — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): tmpfs, size limits, permissions, and ephemeral data risks.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): Docker-managed volumes and data lifecycle.
- [Docker Docs — Docker Desktop for Mac settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/): platform-specific resource and file-sharing options.
- [Docker Docs — Docker Desktop WSL 2 backend](https://docs.docker.com/desktop/features/wsl/): WSL 2 integration, source placement, and performance practices.
- [Docker Docs — Compose services](https://docs.docker.com/reference/compose-file/services/): volumes, tmpfs, and service configuration.
- [Docker Docs — Compose file volumes](https://docs.docker.com/reference/compose-file/volumes/): named volumes, lifecycle, and external volumes.
- [Docker Docs — Compose Watch](https://docs.docker.com/compose/how-tos/file-watch/): sync/rebuild workflows for development.
- [Docker Docs — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): verifying `.Mounts` and runtime configuration.
