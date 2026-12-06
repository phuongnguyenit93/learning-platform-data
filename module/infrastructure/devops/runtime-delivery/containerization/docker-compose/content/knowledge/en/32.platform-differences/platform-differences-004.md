# Identifying the Impact of WSL and Filesystems on Bind Mount Performance

## 1. Why Is the Same Compose File Fast on One Machine and Slow on Another?

A team uses Docker Compose to run a Node.js API, frontend, PostgreSQL, and Redis in development. On Linux, `docker compose up --build` and hot reload run relatively fast. On Windows using Docker Desktop with WSL2, that same repository may exhibit these symptoms:

- `npm install`, `npm ci`, `pip install -e .`, or tests that create many small files take longer when source code sits under `C:\Users\...`.
- Accessing individual small files via a bind mount has high latency despite similar CPU, RAM, and Docker images.
- The IDE saves a file on Windows, yet the change watcher inside the Linux container does not receive the event promptly.
- A dev app scans `node_modules`, `.git`, caches, or tens of thousands of files over a bind mount, sharply increasing latency.
- Moving the repository into WSL's `~/projects` speeds up tasks, yet the user still wants to open the project in a Windows editor.
- Differences in permissions, line endings, or case sensitivity cause application errors easily mistaken for performance issues.

The cause may not lie in the Dockerfile, Compose CLI, or CPU power, but in the **I/O path** when the container accesses the filesystem through a bind mount.

The lesson **"Identifying the Impact of WSL and Filesystems on Bind Mount Performance"** belongs to the **Platform Differences** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The module teaches using Compose to declare and operate multi-container applications with services, networks, volumes, environment variables, and healthchecks; building reproducible development/integration testing stacks, handling dependencies, secrets, persistent data, and runtime incidents. In that context, understanding filesystems helps choose the right locations for **source code**, **caches**, **databases**, **bind mounts**, and **named volumes** on each platform.

**After this lesson, you will be able to:**

1. Distinguish WSL1, WSL2, the distro's Linux filesystem, and the Windows filesystem mounted via `/mnt/c`.
2. Explain why workloads that create/read/stat thousands of small files are sensitive to crossing the Windows–Linux boundary.
3. Distinguish Docker Desktop WSL integration, a standalone Docker Engine running inside a WSL distro, and a remote Docker context.
4. Verify the actual bind mount source using `docker compose config`, `docker inspect .Mounts`, and filesystem-identification commands.
5. Run a lab comparing the same Python I/O program across a bind mount from a WSL Linux directory, a bind mount from a Windows NTFS directory, and a named volume.
6. Recognize when file watchers/hot reload miss events and evaluate polling solutions with their CPU cost.
7. Separate filesystem performance issues from permissions, CRLF/LF, symlinks, case sensitivity, antivirus, or insufficient resources.
8. Organize a workflow using a Windows editor while keeping Git, builds, tests, and Compose close to the Linux filesystem.
9. Choose named volumes for databases and persistent data instead of defaulting to binding `PGDATA` to a Windows host directory.
10. Establish a measurement-based diagnostic checklist rather than concluding "WSL is always slow" or changing configs blindly.

> **Scope:** The exercises operate only on two new test directories and one test Docker Compose project. Do not modify `/etc/wsl.conf`, machine-wide Docker Desktop settings, the Windows registry, antivirus, or real application volumes. Benchmark results depend on Windows/WSL/Docker Desktop versions, hardware, disk, antivirus, file counts, and workload — **there is no single speed-up/slowdown factor that applies to everyone**.

## 2. Separating Four Layers: Windows, WSL, Docker Engine, and Container

### 2.1. WSL2 Is Not Just a Bash Terminal

WSL (Windows Subsystem for Linux) enables running a Linux environment on Windows. With **WSL2**, Linux distros run on a Linux kernel inside a lightweight virtualized environment. Typically, a distro stores its Linux filesystem on a Linux-formatted virtual disk, usually **ext4 inside a VHDX**, while Windows drive `C:\` is typically **NTFS**.

When opening an Ubuntu terminal on WSL2, there are two distinct groups of paths:

| Path typed in WSL | Typical location | Key characteristics |
| --- | --- | --- |
| `/home/<linux-user>/project` or `~/project` | Distro's Linux filesystem, usually ext4 | More Linux-native metadata, permissions, and I/O |
| `/mnt/c/Users/<windows-user>/project` | Windows `C:\` drive exposed by WSL via its Windows drive mount mechanism | Cross-OS filesystem access, with different overhead and semantics |
| `/mnt/d/...` | Another Windows drive if mounted | Depends on filesystem/drive, permissions, sync, and access mechanism |
| `/tmp` inside distro | Temporary filesystem in current Linux environment | Does not automatically mean a persistent host volume |
| `/workspace` inside container | Mount target or image filesystem | Cannot infer host source from the target name alone |

**Note:** `/home` is not always ext4, and `/mnt/c` does not have the same backend in every setup. There can be external mounts, imported/custom VHDs, remote storage, or different WSL configurations. Always inspect the actual filesystem before assigning a cause.

### 2.2. Docker Desktop with WSL2 and Docker Engine Inside the Distro Are Two Models

On Windows, **Docker Desktop using the WSL2 backend** is common. Docker Desktop runs the Docker Engine in its own Linux environment and uses **WSL integration** so the Docker CLI inside a distro like Ubuntu can talk to that Engine.

However, another model exists: users install Docker Engine and `dockerd` **directly inside a WSL distro**. These two models can have different contexts, image stores, volumes, and path-sharing mechanisms.

Do not assume that just because `docker` runs in an Ubuntu terminal, the Engine is running "inside this Ubuntu distro." Check:

```bash
docker context show
docker info --format 'server={{.ServerVersion}} os={{.OperatingSystem}} root={{.DockerRootDir}}'
docker compose version
```

These commands **only read** Engine info. They do not verify the exact file-sharing topology on their own, yet help catch if you are using the wrong context/daemon than intended.

In Windows PowerShell, you can check distros and WSL versions:

```powershell
wsl --list --verbose
wsl --status
```

Read the `VERSION` column to see whether a distro runs WSL1 or WSL2. WSL management commands may vary slightly by Windows/WSL release. If the system uses WSL1 or another remote Docker Engine, assumptions about WSL2 ext4/DrvFs must be adjusted.

### 2.3. The Docker Context Is Part of the "Host"

In Compose:

```yaml
services:
  app:
    image: python:3.12-alpine
    volumes:
      - type: bind
        source: ./src
        target: /workspace
```

`./src` is resolved by the Compose CLI per base/project directory rules; however, the Docker Engine must actually be able to access the **bind mount source on the Docker host**. With Docker Desktop WSL integration, Desktop handles sharing paths via its backend. With a **remote Docker daemon**, paths on your machine may not exist on the remote host.

**Do not** use test results on the `desktop-linux` Docker context to draw conclusions about a remote Linux VM or another Engine running inside WSL. Also do not switch Docker contexts or start an extra `dockerd` to "optimize" before understanding the active setup.

## 3. The I/O Path: Why Bind-Mounting from `/mnt/c` Can Be Expensive

### 3.1. Conceptual Diagram

```mermaid
flowchart TD
    A["App inside Linux container"] --> B{"What is the bind source?"}
    B -->|"Linux path in WSL distro"| C["WSL Linux filesystem<br/>typically ext4"]
    B -->|"Windows drive from WSL"| D["WSL/Windows file access layer<br/>e.g. DrvFs via /mnt/c"]
    D --> E["Windows filesystem<br/>e.g. NTFS, filter drivers"]
    B -->|"Named volume"| F["Docker-managed storage<br/>typically on Linux Engine filesystem"]
    C --> G["I/O and metadata operations"]
    E --> G
    F --> G
    G --> H["Latency, throughput, file events<br/>depend on topology and workload"]
```

This diagram **does not** depict every Docker Desktop version literally. The path through virtualization/file sharing can vary by backend, Windows/WSL build, and Docker Desktop version. Its value is reminding us that **a bind mount does not automatically have the same I/O path across all filesystems**.

### 3.2. Why Do Small Files Matter More Than Total Size?

Consider two workloads:

- **A:** reading a single 1 GiB file sequentially in large chunks.
- **B:** creating 20,000 files of 2 KiB each, then running `stat`, open, read, rename, and delete on each file.

Both transfer substantial bytes, yet workload B requires **many syscalls/metadata operations** such as `open`, `stat`, `readdir`, `close`, and `unlink`. When each operation incurs overhead across the Windows–Linux boundary, total latency can grow significantly even though total data is only tens of MiB.

This is why `node_modules`, dependency caches, package managers, incremental compilers, test runners, and Git scans are sensitive examples when a repository sits on the Windows filesystem and is bind-mounted into a Linux container.

### 3.3. Caching Effects and Filesystem Watchers

Measured results are also affected by:

- Page cache/metadata cache and previously executed tasks (warm cache).
- Windows Defender or antivirus/filter drivers scanning new files.
- OneDrive/backup/sync clients watching the directory.
- Indexers, IDEs, and Git background scans.
- Disk capacity/type, IOPS, CPU/thermal throttling, and WSL VM memory.
- Docker Desktop/WSL version and the active file-sharing mechanism.
- Number of containers accessing the same mount, bind mount mode, and file permissions.

A single test run cannot isolate every effect. Therefore, we will use **the same image, same script, same file count, and same Engine**, **changing only the bind source**, and run repeatedly to observe the difference rather than "guessing" the cause.

## 4. Bind Mounts, Named Volumes, and Image Filesystems Do Not Replace One Another

| Storage type | In Compose | Suitable purpose | Consequences to remember |
| --- | --- | --- | --- |
| Bind mount from WSL Linux | `source: /home/user/project`, `type: bind` | Source code edited directly in WSL, hot reload | Depends on Docker/WSL integration and actual permissions/mounts |
| Bind mount from Windows drive | `source: /mnt/c/Users/...` | Dev workflow requiring access to code on NTFS | Metadata/file watchers/perms can differ; measure first |
| Named volume | `type: volume`, `source: app_data` | Databases, persistent state in Docker Engine | Does not automatically appear as an editable source folder on host |
| Image filesystem | `COPY` source into image at build | Immutable code/dependencies for CI/release | Changing source requires build/recreate; no live edit via bind |
| tmpfs | `type: tmpfs` | Ephemeral temp files/scratch | Do not use to retain databases or uploads |

**Guiding rule:** With Docker Desktop WSL2 and Linux tasks involving many small files, usually prefer keeping **repositories and Linux tools on the WSL Linux filesystem**, if the workflow permits. For containerized PostgreSQL/MySQL databases, an Engine-managed named volume is usually safer and better suited than binding `PGDATA` to `/mnt/c`.

This is a **model- and workload-based recommendation**, not a promise that named volumes are always fastest or NTFS binds are always slow. Reality also involves permissions, latency, caching, consistency, backups, and data durability.

### 4.1. What `docker compose config` Shows

Suppose:

```yaml
services:
  app:
    image: python:3.12-alpine
    volumes:
      - type: bind
        source: "${SOURCE_DIR:?SOURCE_DIR is required}"
        target: /workspace
        bind:
          create_host_path: false
```

When running:

```bash
SOURCE_DIR="$HOME/my-project" docker compose config
```

Compose outputs the interpolated/resolved source. However, `config` **does not measure performance**, does not prove Docker Engine can access the source, and does not automatically judge "WSL ext4 is better" for every workload. After creating the container, compare runtime `docker inspect .Mounts` and real tests.

### 4.2. Avoid Confusing `./data` and `data`

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - ./data:/var/lib/postgresql/data
```

That is a **bind mount**; its source is usually resolved to a host directory relative to the base Compose file. Unlike:

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data:
```

This is a Docker-managed **named volume**. When using WSL2, the two storage types can have distinct performance and permission semantics. Do not switch from a bind mount to a named volume and assume data was "deleted": it may still sit in the old source while the DB initialized a fresh storage location.

## 5. Identify the Actual Filesystem Before Optimizing

### 5.1. Read-Only Commands in the WSL Terminal

Example from an Ubuntu distro:

```bash
pwd -P
printf 'home=%s\n' "$HOME"
df -T "$HOME"
df -T /mnt/c
findmnt -T "$HOME"
findmnt -T /mnt/c
```

If a tool like `findmnt` is unavailable, use `mount` and `df -T` already installed or equivalent admin tools; no need to install extra packages just to confirm a hypothesis. Read the **actual filesystem type/mount source**, rather than inferring from the `/` character.

Typically:

- `~/project` is in the WSL2 distro on a Linux filesystem (usually ext4).
- `/mnt/c/project` is on the Windows drive (usually via DrvFs/9P-like interoperability), not on the same filesystem as WSL home.

Actual output depends on WSL config, distro, Windows version, and how mounts are configured.

### 5.2. Windows Sees the Linux Filesystem via UNC

Windows can access files inside the distro via paths such as:

```text
\\wsl$\Ubuntu\home\<linux-user>\project
```

or other UNC paths depending on the WSL/distro version. **Do not** treat a UNC path as the Linux source path for a container bind mount. If commands run in Ubuntu WSL, the source should use the Linux path `/home/...`; if using a Windows editor, open the project using the editor's **Remote WSL** feature when supported.

Frequently accessing Linux files from Windows applications via UNC also incurs cross-boundary overhead, especially when scanning thousands of files. The practical approach is **keeping Git, package managers, builds, and tests running inside WSL** near the source, while the editor serves as the UI.

### 5.3. Diagnosing the Mounted Source on a Container

After creating a test container:

```bash
docker compose -p wsl-io-lab ps -a
cid="$(docker compose -p wsl-io-lab ps -q app)"
docker inspect --format '{{json .Mounts}}' "$cid"
```

This is a sample command for a hypothetical `app` service; in the **actual lab** later, the service name is `bench-bind`. What matters is reading `Type=bind`, `Source`, and `Destination=/workspace`, not just the container name.

If the Compose CLI points to a remote Docker context, the Docker daemon may not have access to a source visible from local WSL. Passing `docker compose config --quiet` is not sufficient to confirm the mount works.

## 6. Practical Rules Before Moving a Repository

**Do not move an entire workspace the moment a single command seems slow.** Choose one isolatable, measurable change.

1. Confirm Windows is using WSL2, Docker Desktop WSL integration, or a standalone Engine as designed.
2. Identify the exact path of the repository/container mount; do not rely solely on a terminal tab labeled "Ubuntu."
3. Check whether tests spend time on **metadata file I/O**, network package downloads, CPU compilation, or DB/registry; different root causes require different solutions.
4. Measure a small benchmark using the same image/Engine across both WSL Linux and Windows mount sources.
5. If moving source, keep Git metadata/dependency environments consistent, and control line endings, symlinks, and case sensitivity.
6. Separate data/database locations from source code; volume migration requires backup and restore, not dragging `PGDATA` across filesystems while the DB is running.
7. After changes, compare both benchmark results **and** real tasks: `npm ci`, test suite, hot reload, DB queries, and file watchers.

**Do not change simultaneously** WSL config, antivirus settings, Docker Desktop memory, source location, and Docker Compose YAML and then guess which change made it faster. Change one variable per round so you know the cause.

## 7. Designing a Controlled Bind Mount I/O Measurement Lab

The lab uses the exact same **Python image, script, Docker Engine, and operation counts** across three scenarios:

| Label | Source | Path to compare |
| --- | --- | --- |
| `WSL-LINUX` | Directory in `~/wsl-bind-io-lab/linux-data` of the WSL distro | Bind mount from the Linux filesystem |
| `WINDOWS-DRIVE` | Directory in the Windows user profile, accessed from WSL via `/mnt/c/...` | Bind mount from Windows filesystem via WSL/Docker integration |
| `DOCKER-VOLUME` | Compose-managed named volume `bench_data` | Docker volume inside the Engine; control for another storage type |

**The goal is not setting a speed record**, but learning how to prove the I/O source and isolate filesystem impact. A named volume has different usage characteristics from a bind mount: it works well for Docker-managed data, yet does not replace live-editing source from an IDE.

### 7.1. Environment Requirements

- Windows with WSL2, a Linux distro such as Ubuntu, and a terminal running **inside the distro**.
- Docker Engine/Compose V2 runnable from the WSL terminal (Docker Desktop WSL integration or a clearly identified Engine).
- Ability to pull `python:3.12-alpine`; the optional watcher exercise also needs `node:22-alpine`.
- Permission to create test directories in WSL home and the Windows user profile; do not run against production directories, directories with private data, or active source repositories.
- Use the same Docker context and Engine throughout for comparison. Do not test against a remote daemon that cannot access the source.
- Some disk headroom needed: the benchmark creates only a few hundred temporary files and roughly 16 MiB of data per run, though images/volumes also take space.
- Choose project name `wsl-io-lab` **only if it does not collide with existing resources**. If taken, pick another name for all commands.

### 7.2. Directory Tree

```text
WSL Linux filesystem:
  ~/wsl-bind-io-lab/
  ├── compose.yaml
  └── linux-data/          # Where the benchmark creates temporary files

Windows filesystem, seen from WSL:
  /mnt/c/Users/<windows-user>/wsl-bind-io-lab/
  └── data/                # Another new test directory
```

Create only `compose.yaml` and the two test data directories. Do not copy real repositories or secret files.

### 7.3. Create the WSL Linux-Side Directory

In the WSL terminal:

```bash
mkdir -p "$HOME/wsl-bind-io-lab/linux-data"
cd "$HOME/wsl-bind-io-lab"

LINUX_SOURCE="$HOME/wsl-bind-io-lab/linux-data"
test -d "$LINUX_SOURCE"
printf 'Linux bind source: %s\n' "$LINUX_SOURCE"
```

Keep `compose.yaml` **inside the WSL Linux filesystem** for all three tests so "where the Compose file lives" does not become another variable besides the bind source.

### 7.4. Create the Windows-Side Test Directory

If WSL interop is enabled, you can locate the Windows user profile from WSL:

```bash
windows_profile="$(cmd.exe /C 'echo %USERPROFILE%' | tr -d '\r')"
windows_home="$(wslpath -u "$windows_profile")"

WINDOWS_SOURCE="$windows_home/wsl-bind-io-lab/data"
mkdir -p "$WINDOWS_SOURCE"

test -d "$WINDOWS_SOURCE"
printf 'Windows bind source seen from WSL: %s\n' "$WINDOWS_SOURCE"
```

On typical Windows setups, output looks like `/mnt/c/Users/Alice/wsl-bind-io-lab/data`, though **do not hard-code the username**. If `cmd.exe` interop or `wslpath` is unavailable, manually identify a test directory **you own** on a Windows drive and assign:

```bash
# Edit the path below for your machine; do not copy the placeholder verbatim.
WINDOWS_SOURCE="/mnt/c/Users/<windows-user>/wsl-bind-io-lab/data"
```

**Important:** Assign the variable as above only after replacing `<windows-user>` with your actual name/path. Do not create directories in another user's profile or under Windows system directories. If the Windows user folder contains spaces, all lab commands wrap path variables in quotes.

### 7.5. Preflight to Verify the Two Sources Do Not Point to the Same Filesystem

```bash
printf 'LINUX_SOURCE=%s\n' "$LINUX_SOURCE"
printf 'WINDOWS_SOURCE=%s\n' "$WINDOWS_SOURCE"

df -T "$LINUX_SOURCE" "$WINDOWS_SOURCE"
findmnt -T "$LINUX_SOURCE"
findmnt -T "$WINDOWS_SOURCE"

docker context show
docker compose version
```

If both sources actually reside on the same filesystem, or the context is remote and cannot mount them, test results will not answer the WSL Linux-vs-Windows question. Stop, adjust setup, and re-measure. **Do not** switch the Docker context to another Engine just to get "faster numbers."

## 8. `compose.yaml` File for the Three Benchmarks

Create `compose.yaml` in `~/wsl-bind-io-lab`:

```yaml
x-bench-common: &bench-common
  image: python:3.12-alpine
  working_dir: /workspace
  environment:
    BENCH_LABEL: "${BENCH_LABEL:-unnamed}"
    BENCH_FILES: "600"
  command:
    - python
    - -u
    - -c
    - |
      import os
      import tempfile
      import time
      from pathlib import Path

      n = int(os.environ.get("BENCH_FILES", "600"))
      if not 1 <= n <= 2000:
          raise ValueError("BENCH_FILES must be between 1 and 2000")

      label = os.environ.get("BENCH_LABEL", "unnamed")
      root = Path("/workspace")
      payload = b"x" * 4096
      large_payload = b"y" * (16 * 1024 * 1024)
      print(f"BENCH_START label={label} files={n}", flush=True)

      def duration(call):
          start = time.perf_counter()
          result = call()
          return time.perf_counter() - start, result

      with tempfile.TemporaryDirectory(
          prefix=".compose-bench-", dir=root
      ) as temporary_dir:
          folder = Path(temporary_dir)
          files = [folder / f"file-{i:05d}.dat" for i in range(n)]

          def write_small():
              for path in files:
                  path.write_bytes(payload)

          def read_small():
              return sum(len(path.read_bytes()) for path in files)

          def stat_small():
              return sum(path.stat().st_size for path in files)

          def delete_small():
              for path in files:
                  path.unlink()

          t_write, _ = duration(write_small)
          t_read, bytes_read = duration(read_small)
          t_stat, stat_total = duration(stat_small)
          t_delete, _ = duration(delete_small)

          large_file = folder / "large.dat"
          t_large_write, _ = duration(
              lambda: large_file.write_bytes(large_payload)
          )
          t_large_read, large_read = duration(
              lambda: len(large_file.read_bytes())
          )
          large_file.unlink()

      print(
          f"BENCH_RESULT label={label} "
          f"small_write_s={t_write:.4f} "
          f"small_read_s={t_read:.4f} "
          f"small_stat_s={t_stat:.4f} "
          f"small_delete_s={t_delete:.4f} "
          f"large_write_s={t_large_write:.4f} "
          f"large_read_s={t_large_read:.4f} "
          f"small_bytes_read={bytes_read} "
          f"stat_bytes={stat_total} "
          f"large_bytes_read={large_read}",
          flush=True,
      )

services:
  bench-bind:
    <<: *bench-common
    volumes:
      - type: bind
        source: "${BENCH_SOURCE:?Set an absolute BENCH_SOURCE path}"
        target: /workspace
        bind:
          create_host_path: false

  bench-volume:
    <<: *bench-common
    volumes:
      - type: volume
        source: bench_data
        target: /workspace

  watcher:
    image: node:22-alpine
    working_dir: /workspace
    volumes:
      - type: bind
        source: "${BENCH_SOURCE:?Set an absolute BENCH_SOURCE path}"
        target: /workspace
        bind:
          create_host_path: false
    command:
      - node
      - -e
      - |
        const fs = require("node:fs");
        const watcher = fs.watch("/workspace", (event, filename) => {
          console.log("WATCH_EVENT", event, String(filename || ""));
        });
        watcher.on("error", (error) => {
          console.error("WATCH_ERROR", error.message);
          process.exitCode = 2;
        });
        console.log("WATCH_READY /workspace");
        setTimeout(() => {
          watcher.close();
          console.log("WATCH_END");
        }, 30000);

volumes:
  bench_data:
```

### 8.1. Explanation of Key Components

| Component | Effect |
| --- | --- |
| `x-bench-common` and `&bench-common` | YAML anchor lets both services share **the exact same image/command**, avoiding two divergent benchmark blocks |
| `<<: *bench-common` | Reuses shared fields in each service; YAML merge within the same file |
| `BENCH_SOURCE:?` | Fails the command if the bind source path variable is unset |
| `create_host_path: false` | Prevents accidentally creating an empty folder if the source path is missing |
| `bench-bind` | Changes only the bind source between WSL Linux and Windows drive |
| `bench-volume` | Runs the exact same script on a Docker-managed named volume |
| `watcher` | Uses Node `fs.watch` to observe file events in an optional bind mount test |
| `TemporaryDirectory(dir=/workspace)` | Creates a **private random directory** inside the mount, auto-deleted on success |
| `BENCH_FILES` from 1 to 2000 | Prevents accidentally creating too many files in the example |
| `4096 bytes/file` | Stresses metadata I/O and small open/read/write calls |
| `16 MiB large file` | Control for relatively large sequential read/write |
| `time.perf_counter()` | Times **each operation phase**, excluding container startup from internal metrics |

**Measurement limitations:** The script **does not call `fsync`**. Results can benefit from page caching and do not reflect physical durability/write latency; nor is it a general-purpose IOPS benchmark. `TemporaryDirectory` deletes files after measuring all phases; if a container is killed mid-run, a temporary folder may remain on the bind source or named volume, so verify the exact prefix before cleaning up inside your sandbox.

Run only on **empty test directories**. The benchmark creates/deletes files inside its own random subdirectory and needs no access to real source repositories. Do not mount all of `C:\`, your root Windows user profile, or directories containing secrets into a container to compare speeds.

### 8.2. Why Anchors Do Not Solve Everything

Anchors prevent drift between services in the same YAML file; they **do not** guarantee both filesystems have identical semantics or permissions. If one mount cannot be written to or the file watcher does not fire, the cause is not differing benchmark code.

Do not assume an anchor in this Compose file can be referenced directly from another override file: YAML aliases are document-scoped, while Compose `-f` merging is a separate mechanism.

### 8.3. Validate the Model Before Running

```bash
cd "$HOME/wsl-bind-io-lab"

BENCH_SOURCE="$LINUX_SOURCE" \
BENCH_LABEL=WSL-LINUX \
docker compose -p wsl-io-lab -f compose.yaml config --quiet

BENCH_SOURCE="$LINUX_SOURCE" \
BENCH_LABEL=WSL-LINUX \
docker compose -p wsl-io-lab -f compose.yaml config
```

In the final model, `services.bench-bind.volumes` must have `Type=bind`, source as a **Linux path inside the distro**, and target `/workspace`; `bench-volume` must have `Type=volume` pointing to `bench_data`.

**Note:** `BENCH_SOURCE` must be provided **even when running only `bench-volume`**, because Compose normally interpolates and validates the entire file including `bench-bind`. In the commands below, we always supply a valid source to avoid unrelated warnings/errors.

## 9. Lab A — Measuring Bind Mount from WSL Linux Filesystem

### 9.1. Confirm the Test Project Does Not Collide with Other Data

```bash
docker ps -a --filter label=com.docker.compose.project=wsl-io-lab
docker volume ls --filter label=com.docker.compose.project=wsl-io-lab
```

If resources of unknown ownership already exist, **do not** run and do not run `down --volumes`. Choose a different project name for all lab commands.

### 9.2. Run Three Passes, Keeping Source and Image Constant

```bash
for pass in 1 2 3; do
  printf 'WSL Linux run %s\n' "$pass"
  BENCH_SOURCE="$LINUX_SOURCE" \
  BENCH_LABEL=WSL-LINUX \
  docker compose -p wsl-io-lab -f compose.yaml \
    run --rm --no-deps bench-bind
done
```

Each pass outputs something like:

```text
BENCH_START label=WSL-LINUX files=600
BENCH_RESULT label=WSL-LINUX small_write_s=... small_read_s=... small_stat_s=... small_delete_s=... large_write_s=... large_read_s=... small_bytes_read=2457600 stat_bytes=2457600 large_bytes_read=16777216
```

`...` stands for **actual measurements on your machine**, not pre-supplied results. `small_bytes_read` is expected to equal \(600 \times 4096 = 2\,457\,600\) bytes, and `large_bytes_read` equals \(16 \times 1024 \times 1024 = 16\,777\,216\) bytes.

`run --rm` creates a one-off container, runs the benchmark, and then removes that container; it **does not** remove any named volume or the bind mount source. Pulling the Docker image the first time can make the **wall-clock command time** longer, but the `*_s` timings measured **inside the container** exclude image pull and container creation time.

### 9.3. If the Linux Bind Test Cannot Create Files

Do not immediately conclude "WSL I/O is broken." Check:

- Is `BENCH_SOURCE` set to the right path, and does the directory exist?
- What does `docker compose config` resolve the path to?
- Does the Docker context/Engine support sharing paths from this WSL distro?
- Do directory permissions/ACLs allow the container process to create files?
- Is another container holding a conflicting file or is the filesystem read-only?

`create_host_path: false` helps detect missing source paths rather than silently creating a directory in the wrong location.

## 10. Lab B — Change Only the Bind Source to the Windows Drive

### 10.1. Verify the Windows Source Is a Valid Test Directory

```bash
test -d "$WINDOWS_SOURCE"
df -T "$WINDOWS_SOURCE"

BENCH_SOURCE="$WINDOWS_SOURCE" \
BENCH_LABEL=WINDOWS-DRIVE \
docker compose -p wsl-io-lab -f compose.yaml config --quiet

BENCH_SOURCE="$WINDOWS_SOURCE" \
BENCH_LABEL=WINDOWS-DRIVE \
docker compose -p wsl-io-lab -f compose.yaml config
```

Specifically compare `services.bench-bind.volumes[].source` against Lab A. Image, command, target, file count, and project name must remain **unchanged**.

### 10.2. Run the Same Test for Three Passes

```bash
for pass in 1 2 3; do
  printf 'Windows drive run %s\n' "$pass"
  BENCH_SOURCE="$WINDOWS_SOURCE" \
  BENCH_LABEL=WINDOWS-DRIVE \
  docker compose -p wsl-io-lab -f compose.yaml \
    run --rm --no-deps bench-bind
done
```

If `small_write_s`, `small_stat_s`, or `small_delete_s` on the Windows drive are significantly higher than on WSL Linux, that is **empirical evidence for metadata-sensitive workloads in your setup**. It **does not** prove every read/write pattern or every Docker Desktop version slows down by the same ratio.

### 10.3. When Differences Appear, Analyze Within Proper Scope

| Phase | If noticeably slower on Windows source, may suggest | Not sufficient to prove |
| --- | --- | --- |
| `small_write_s` | Creating many files across boundary, scanning/metadata overhead | Real app will slow down in the exact same proportion |
| `small_read_s` | Opening/reading many small files suffers latency | Sequential I/O is definitely slow |
| `small_stat_s` | Metadata/stat/readdir-like workload overhead | CPU compilation is the bottleneck |
| `small_delete_s` | Deleting many files, metadata/filter driver updates | Docker is losing data |
| `large_write_s` | Writing one large file has different overhead/throughput | Physical disk performance with `fsync` |
| `large_read_s` | Page cache and application read speed | System-wide cold-cache throughput |

If output is anomalous or a phase reads near 0 due to caching, run additional passes and compare the median; do not turn the result into a general hardware benchmark.

## 11. Lab C — Named Volume as a Control, Not a Source Code Location

### 11.1. Run the Same Script on a Docker-Managed Volume

Because the model still contains `bench-bind` requiring path interpolation, pass a valid `BENCH_SOURCE` while targeting `bench-volume`:

```bash
for pass in 1 2 3; do
  printf 'Named volume run %s\n' "$pass"
  BENCH_SOURCE="$LINUX_SOURCE" \
  BENCH_LABEL=DOCKER-VOLUME \
  docker compose -p wsl-io-lab -f compose.yaml \
    run --rm --no-deps bench-volume
done
```

The named volume `bench_data` is created by the Docker Engine as needed. Benchmark files are created inside a temporary directory and removed when the script finishes; **the named volume still persists** after the `run --rm` container is removed.

### 11.2. Explaining Semantic Differences

A named volume can offer a Linux-native I/O path close to the Docker Engine and suit databases/cache state, yet:

- You cannot treat it as a source folder that a Windows IDE edits directly via Git checkout like a bind mount.
- It has its own lifecycle/backup/ownership; regular `docker compose down` preserves named volumes.
- It can mask image files at the mount target or copy-up data per volume semantics; understand this before using it for dependency directories.
- If using `volumes: ... name: fixed-global-name` or external volumes, changing `-p` may **not** create an isolated volume.
- Docker-managed volumes **do not equal backups**, and a read-only container rootfs does not automatically make volumes read-only.

### 11.3. Experimental Results Table

Record the median of three runs, in seconds. Do not treat numbers from another example as conclusions for your machine.

| Source | Small write (s) | Small read (s) | Stat (s) | Delete (s) | Large write/read (s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| WSL Linux bind | _Self-measure_ | _Self-measure_ | _Self-measure_ | _Self-measure_ | _Self-measure_ |
| Windows drive bind | _Self-measure_ | _Self-measure_ | _Self-measure_ | _Self-measure_ | _Self-measure_ |
| Docker named volume | _Self-measure_ | _Self-measure_ | _Self-measure_ | _Self-measure_ | _Self-measure_ |

**Reasonable interpretation:** If the Windows-drive bind is slower on small-file workloads, consider moving source code to the WSL Linux filesystem or adjusting your workflow. Even if the named volume is faster, it is only suitable when data **does not require direct host-side code editing**. Test real product tasks before deciding.

## 12. Re-Measure with Real Workloads: Benchmarks Are Only Indicators

After the lab, pick **one** task relevant to your application:

- Node/TypeScript: `npm ci` and tests/incremental build on a test checkout.
- Python: `pytest` or creating a virtualenv/multi-file cache with identical dependencies.
- Frontend: initial watcher scan, hot reload after a single file edit, number of events received.
- Go/Rust/Java: incremental compile and file metadata scanning.
- PHP/Ruby: dependency installation, autoloader scanning, and unit tests.

Measurement design:

1. Use the same commit, lockfile, image/platform, and resource limits.
2. Compare the same workload from a WSL Linux source vs Windows drive without swapping images at the same time.
3. Separate **network downloads** (npm/PyPI/Maven registry) from local filesystem time; when testing installs, pre-warm caches/measure offline where possible.
4. Run multiple passes, separating cold/warm cache where possible.
5. Measure end-to-end and monitor CPU/IO to see where time goes.
6. Evaluate workflow quality: do file watchers work, is the IDE convenient, and are permissions/line endings clean?

When moving source, do not hastily copy `node_modules` verbatim from Windows to WSL or vice versa: native binaries, symlinks, and install paths can differ. Usually it is best to check out source at the new location and install dependencies from the lockfile inside the target environment.

## 13. Lab D — File Watchers and Hot Reload Across Both Bind Sources

### 13.1. Why Can an App Read New Files Yet Miss Events?

Many dev tools rely on **file change notifications**:

- Node.js `fs.watch`/libraries using inotify on Linux.
- Webpack/Vite/Next.js watchers or equivalent tooling.
- Python auto-reloaders, IDE language servers, and test runners.
- Services watching a directory to reload configuration.

Inside a Linux container, these libraries typically rely on **inotify** or a platform watcher mechanism. When files are edited directly on the Windows filesystem via a Windows-native editor, change events may **not propagate to Linux/inotify the same way as an operation on ext4**. Event delivery depends on the filesystem path and WSL/Docker Desktop/application versions.

Therefore:

- Being able to **read** a new file over a bind mount does not mean the watcher **received an event**.
- `stat`/`ls` seeing updated contents does not prove hot reload will trigger automatically.
- If a watcher misses events, it may relate to the filesystem backend, how the editor saves via rename/atomic replace, watcher limits, or config exclude patterns.

### 13.2. Run the Watcher on the Linux Source

Open the **first WSL terminal** in `~/wsl-bind-io-lab`:

```bash
cd "$HOME/wsl-bind-io-lab"
LINUX_SOURCE="$HOME/wsl-bind-io-lab/linux-data"

BENCH_SOURCE="$LINUX_SOURCE" \
docker compose -p wsl-io-lab -f compose.yaml \
  run --rm --no-deps watcher
```

Wait for the line:

```text
WATCH_READY /workspace
```

Within the **30 seconds** the watcher runs, open a **second WSL terminal** and create/edit a test file:

```bash
probe="$HOME/wsl-bind-io-lab/linux-data/watch-probe.txt"
if [ -e "$probe" ]; then
  echo "Probe file already exists; choose another test filename" >&2
else
  printf '%s\n' 'changed-from-wsl' > "$probe"
fi
```

The watcher will typically print events like `WATCH_EVENT rename watch-probe.txt` or `WATCH_EVENT change ...`. **Exact event names and counts are not guaranteed to be identical**; the goal is seeing a signal after the operation.

After gathering evidence, delete only `watch-probe.txt` **if you created that test file yourself**. Never run `rm -rf` on an entire source directory.

### 13.3. Run the Watcher with the Windows Source

In the first WSL terminal, use `WINDOWS_SOURCE` set up in Section 7:

```bash
BENCH_SOURCE="$WINDOWS_SOURCE" \
docker compose -p wsl-io-lab -f compose.yaml \
  run --rm --no-deps watcher
```

Once `WATCH_READY` appears, in **Windows PowerShell** under the same account, edit a file inside the exact test directory you created:

```powershell
$probe = Join-Path $env:USERPROFILE "wsl-bind-io-lab\data\watch-probe.txt"
if (Test-Path -LiteralPath $probe) {
    Write-Output "Probe exists; choose another test filename"
} else {
    Set-Content -LiteralPath $probe -Value "changed-from-windows"
}
```

This example generates an event **from a Windows-native process**, distinguishing it from a direct `printf` inside WSL. If your Windows user profile is redirected or you chose a different source, use the real Windows path matching `WINDOWS_SOURCE`.

Watch output until `WATCH_END`. If there is **no** `WATCH_EVENT` yet you still see the new file when running `ls` or `cat` from the container, that is evidence pointing to the event-delivery mechanism.

### 13.4. Build an Observation Table

| Test | Container reads new file? | `fs.watch` reports event? | Notes |
| --- | --- | --- | --- |
| WSL Linux source, edited from WSL/Remote WSL editor | _Self-check_ | _Self-check_ | Record event type/latency |
| Windows source, edited from Windows PowerShell/editor | _Self-check_ | _Self-check_ | Record events/missing events |

Read the file from a container, for example:

```bash
BENCH_SOURCE="$WINDOWS_SOURCE" \
docker compose -p wsl-io-lab -f compose.yaml \
  run --rm --no-deps --entrypoint cat bench-bind \
  /workspace/watch-probe.txt
```

This command **only reads the test file**, using the same bind mount as the watcher.

**Do not assume:** "No WATCH_EVENT means Docker isn't mounting the file"; if `cat` sees the file, the mount is readable, and the issue lies in file event delivery, watcher configuration, or save behavior.

### 13.5. When Watchers Fail: Solutions and Trade-Offs

Preferred order:

1. Place source code on the WSL Linux filesystem and run dev tooling from the distro.
2. Open the repository via an editor with Remote WSL integration instead of Windows tools going through `/mnt/c`.
3. Check excluded watchers, resource limits, how the editor writes files (atomic save/rename), and Docker Engine context.
4. If forced to keep source on a Windows drive, enable **polling** per your framework/library when supported.

Example **only for tools supporting these variables**, not general Docker properties:

```yaml
services:
  frontend:
    image: node:22-alpine
    environment:
      CHOKIDAR_USEPOLLING: "true"
      WATCHPACK_POLLING: "true"
```

Which variable actually works depends on the **framework, watcher library, and version**: Chokidar, Watchpack, or other tools each have their own settings. Do not blindly add both and assume it "fixes all hot reload."

Polling periodically runs `stat` across many files, **increasing CPU, I/O, and power usage**, especially on Windows bind mounts already sensitive to metadata operations. Restrict watched directories, exclude `node_modules`/`.git`/build outputs, and measure `docker stats` after enabling.

## 14. Recommended Workflow: Keep Code Near Linux Tooling, Keep the Editor Convenient

### 14.1. When Possible, Keep Source in the WSL Linux Filesystem

A commonly effective workflow for apps developed inside Linux containers:

```text
Windows desktop
  └── IDE supporting Remote WSL
          │
          ▼
WSL2 distro (Ubuntu)
  ├── ~/projects/my-app         (Git checkout)
  ├── git / node / python tools (run inside Linux)
  └── docker compose CLI        (WSL integration)
          │
          ▼
Docker Engine / Linux containers
  ├── bind ~/projects/my-app -> /app
  ├── named volume -> /app/node_modules (when intentional)
  └── named volume -> /var/lib/postgresql/data
```

This avoids forcing **every package manager scan** across the Windows drive boundary. The editor UI still runs on Windows while appropriate servers/terminals/extensions run inside WSL, close to the Linux filesystem.

**Not every project must follow this pattern.** If the workflow relies mainly on Windows-native tools requiring NTFS and only minimal container I/O, the cost of switching workflows may outweigh the benefits. Measure real tasks first.

### 14.2. Where Is the Repository Checked Out?

Comparison:

| Habit | Potential experience | When to consider |
| --- | --- | --- |
| `git clone` into `C:\Users\...\repo`, WSL accesses via `/mnt/c` | Windows-native tools are convenient; Linux container small-file I/O may pay overhead | Projects requiring Windows toolchains |
| `git clone` into `~/projects/repo` inside WSL | Git/package managers/Linux containers access metadata more directly | Projects developed primarily with Linux tooling |
| Repo in WSL yet Windows tools scan via `\\wsl$` | Some Windows operations cross the boundary again | Use a Remote WSL editor when supported |
| Repo synced via OneDrive/Dropbox and bind-mounted | Sync/locks/scans can raise latency or cause file conflicts | Avoid keeping builds/caches/test outputs inside sync folders unnecessarily |

In particular, **do not simultaneously modify one checkout with two toolchains** that manage `node_modules`/virtualenvs/caches differently if they touch the same files. Pick one primary toolchain and matching container/WSL commands.

### 14.3. How to Open a Linux Folder from Windows

With editors supporting WSL integration, you can usually open a Linux project directly from the WSL terminal, e.g.:

```bash
cd "$HOME/projects/my-app"
code .
```

`code .` works only when the editor/WSL integration is installed and on `PATH`. For other editors, use their corresponding Remote WSL open method. You are **not required** to copy source to NTFS just to give the editor a Windows window.

### 14.4. Separating Source Code, Dependencies, and Databases

Illustrative structure (lacking credentials/healthchecks required for production):

```yaml
services:
  frontend:
    build: .
    working_dir: /app
    volumes:
      - type: bind
        source: "${APP_SOURCE_DIR:?Set WSL source path}"
        target: /app
        bind:
          create_host_path: false
      - type: volume
        source: node_deps
        target: /app/node_modules

  db:
    image: postgres:16-alpine
    volumes:
      - type: volume
        source: db_data
        target: /var/lib/postgresql/data

volumes:
  node_deps:
  db_data:
```

In which:

- **Bind source** lets the editor modify code while the container reads changes.
- **Named volume `node_deps`** keeps numerous dependency files near the Docker Engine, reducing I/O across the Windows/WSL boundary if the app relies on such a setup.
- **Named volume `db_data`** provides persistent storage for PostgreSQL inside the container.

**Warning about `node_deps`:** A named volume at `/app/node_modules` **masks** the corresponding directory from the `/app` bind mount. When creating an empty volume, Docker has copy-up rules depending on image/target contents, yet when dependencies change via lockfile, the stale volume may **not automatically pick up new dependencies**. You need a verified dependency install/refresh workflow, and never run `down --volumes` casually because that command can delete **`db_data` as well**.

Production usually builds dependencies into the image without bind-mounting source code; this `node_deps` pattern is primarily a dev workflow and should be re-tested per project.

## 15. Databases on WSL: Performance and Correctness Both Matter

### 15.1. Why Not Default to Binding PostgreSQL PGDATA to `/mnt/c`?

PostgreSQL relies on:

- File permissions and ownership matching the database user.
- Filesystem semantics, write-ahead logging (WAL), and fsync/durability.
- Numerous data/index/WAL files with varied sizes and I/O patterns.
- Metadata syncing and file locking as expected by Linux/DB.

Binding PGDATA from a Windows drive via WSL/Docker Desktop can encounter **differences in permissions, performance, or filesystem support**, depending on setup and versions. For a development stack running in Linux containers, a **named volume is usually preferred** for the database.

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data:
```

This is only the storage snippet, **not a complete PostgreSQL service**: the image also needs init/credentials/secrets and an appropriate healthcheck.

### 15.2. Named Volumes Are Persistent, Not Backups

Named volumes persist across normal recreates/`down` and belong to the Docker Engine. However:

- `docker compose down --volumes` can delete project volumes.
- Switching Docker contexts/Engines can show a completely different set of volumes.
- Changing `-p` usually changes the default volume name prefix; the new DB may be empty while the old DB still exists.
- Volumes can become corrupted, get deleted accidentally, or sit on a failing host.

For real databases, implement proper PostgreSQL backups (logical/physical/WAL per RPO/RTO), off-host copies, restore drills, and recovery plans if the WSL VHDX/host is lost.

### 15.3. Do Not "Migrate" PGDATA by Raw Copying While the DB Is Running

If you need to move a database from a Windows bind mount to a named volume:

1. Identify the current project/context/volume, major image version, and database version.
2. Back up the data using PostgreSQL-supported tools rather than copying a live running directory.
3. Create a **new target volume** with proper permissions/ownership.
4. Restore into the target DB and run SQL consistency/integration tests.
5. Cut over only with a downtime and rollback plan.
6. Do not delete the old source until data recovery is verified and retention policies are met.

Do not force `chmod -R 777` onto PGDATA to fix permissions when mounting from Windows; that does not ensure data integrity and introduces risk.

## 16. Distinguishing Slow I/O from Permissions, Symlinks, and Case Sensitivity

### 16.1. Permissions on ext4 vs Windows Drives

On Linux filesystems, mode bits, UID/GID, and symlinks normally follow Linux semantics. On Windows drives mounted by WSL, `ls -l`, `chmod`, and `chown` outcomes can be influenced by:

- Windows ACLs and Windows account permissions.
- WSL DrvFs metadata/mount options.
- UID/GID mapping and container process user.
- Docker Desktop's mechanism for sharing paths to the Linux Engine.

A non-executable file inside the container can raise `Permission denied` even if reading files is fast. That is a **permission error**, not proof that the WSL filesystem is slow.

Check:

```bash
id
ls -ld "$LINUX_SOURCE" "$WINDOWS_SOURCE"
stat "$LINUX_SOURCE"
stat "$WINDOWS_SOURCE"
```

Inside the container, inspect `id`, `ls -l`, and bind target permissions. Do not change owner/ACL permissions across your entire Windows user profile or set the container to `privileged` just to make one script run.

### 16.2. `chmod +x` and Scripts Failing to Run

A shell script bind-mounted from Windows may:

- Lack the executable bit mapped as Linux expects.
- Contain CRLF causing the shebang to be read as `/bin/sh^M`.
- Point to an interpreter missing from the image.

To classify, inspect with `file`, `od`, `head`, or Git line-ending settings. For scripts meant to run in containers, use LF, a valid shebang, and proper permissions. Do not apply `chmod -R 777` as a catch-all tip.

### 16.3. Case Sensitivity

Linux filesystems typically distinguish `Config.json` and `config.json`; many directories on Windows/NTFS are case-insensitive by default, though Windows supports per-directory case sensitivity in certain scenarios.

Example:

```python
from pathlib import Path
print(Path("config.json").exists())
```

If the repository only contains `Config.json`, code checking `config.json` may pass in one environment yet fail in another. This is a **portability/path casing bug**, not a speed issue.

Avoid placing two files differing only by letter case when a project spans Windows and Linux. Standardize import/path names in Git and test early inside a Linux container.

### 16.4. Symlinks and Dependency Managers

`node_modules` or virtualenvs can contain symlinks, executable scripts, and native modules. When copying from Windows to WSL or back:

- Symlinks can turn into regular files, lose their targets, or be blocked by Windows policy.
- Native binary modules can be incompatible with the OS/architecture.
- File permissions/paths installed in the old environment may no longer be valid.

The usual fix is a clean checkout and **reinstalling dependencies inside the target environment** instead of copying an existing dependency tree.

### 16.5. CRLF/LF Is Not "Just Performance"

A repository checked out with CRLF by a Windows editor can cause scripts in a Linux container to fail with `/bin/sh^M: not found`. A `.gitattributes` template can help enforce consistency:

```gitattributes
* text=auto
*.sh text eol=lf
Dockerfile text eol=lf
*.yml text eol=lf
*.yaml text eol=lf
```

This is an **illustrative template**; review your repository's Git policy and binary files before applying. It does not harmlessly rewrite line endings of dirty files on its own. Do not run a bulk line-ending rewrite across production source just to fix one lab script.

## 17. Build Context, Git, and Cache: Slowdowns Before the Container Even Runs

### 17.1. Source on a Windows Drive Can Affect the Build Step

A command like:

```bash
docker compose build frontend
```

does more than run Dockerfile instructions. Docker/BuildKit must process the **build context**: reading files to send to the build and transferring them to the builder per the active mechanism. If the context sits on a Windows filesystem and holds tens of thousands of small files, scanning files, checking metadata, and preparing the context can create overhead before the compiler even starts.

Therefore:

- Slowness at **"transferring context"** differs from slowness at `RUN npm ci`/`RUN pip install`.
- Slowness when **bind-mounting source into a running container** differs from slowness when **building an image from a context**.
- A warm build cache can hide part of the cost, confusing conclusions if comparing two runs in different cache states.

### 17.2. Use `.dockerignore` to Reduce Unnecessary File Transfers

Example:

```dockerignore
.git
node_modules
dist
build
coverage
.pytest_cache
__pycache__
*.log
.env
secrets
```

**Note:** This is a starter template; inspect which files the Dockerfile needs to `COPY`. A specific project may require `dist` or prebuilt assets. Never copy `.dockerignore` blindly and drop files needed by the build.

`.dockerignore` shrinks context size and file operations, yet **does not** make a runtime bind mount from `/mnt/c` Linux-native. Both optimizations address different phases.

### 17.3. Distinguish `COPY` into the Image vs Runtime Bind Mounts

Example:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
CMD ["npm", "start"]
```

If the runtime service **does not bind-mount `/app`**, running the app uses files already baked into the image/container filesystem. That avoids source bind-mount overhead, yet does not reflect live host code edits inside the container.

If dev Compose binds `./:/app`, the mount **masks** the image's files at `/app` per mount semantics. Understand where dependencies live and use a separate volume intentionally when needed, rather than assuming `RUN npm ci` in the Dockerfile guarantees `node_modules` appears properly inside a runtime bind mount.

### 17.4. Which Filesystem Should Hold Source and Builds?

| Activity | Optimization factors to examine |
| --- | --- |
| Dev hot reload | WSL Linux source filesystem, event watcher, bind mount |
| Initial image build | Build context path, `.dockerignore`, cache, registry/network |
| Package install | Small file count, cache, native binaries, `node_modules` location |
| CI on Linux runner | Image reproducibility, context artifacts, cache, no Windows drive dependency |
| Production runtime | Immutable image, persistent volumes, no dev source bind mounts |

If build logs show slow network fetches, moving the repo to ext4 **may not eliminate** most of the duration. Use measurements to locate the bottleneck.

## 18. Differences Between Windows, WSL2, Linux, and macOS Must Be Read in Scope

### 18.1. Practical Matrix

| Platform running Docker CLI/Engine | Typical bind source | What to verify |
| --- | --- | --- |
| Native Linux Engine | Linux filesystem (ext4/XFS/btrfs...) | Permissions/UID, storage driver, filesystem, mount options |
| Windows + Docker Desktop WSL2 + CLI in distro | WSL Linux `/home` or Windows `/mnt/c` | WSL integration, cross-filesystem I/O, watcher events |
| Windows PowerShell + Docker Desktop | Windows path `C:\Users\...\repo` | Path conversion/file sharing, Docker Desktop backend |
| Docker CLI in WSL + remote Linux Engine | Local CLI `/home` or `/mnt/c`, Engine on another host | Host bind source must exist **on the remote daemon host** |
| macOS + Docker Desktop | Host filesystem shared into Linux VM | File-sharing backend/performance; **not** WSL DrvFs |
| CI Linux container runner | Runner checkout/workspace, DinD or remote daemon | Context, mount visibility, ephemeral runner data, and permissions |

Do not take `/mnt/c` benchmark results and slap that label onto **every** macOS Docker Desktop setup or every native Linux bind mount. The underlying file-sharing mechanisms differ.

### 18.2. Do Not Mix Windows Paths and Linux Paths in the Same CLI Invocation

When running Compose from a WSL terminal:

```bash
BENCH_SOURCE="/mnt/c/Users/Alice/wsl-bind-io-lab/data" \
docker compose -p wsl-io-lab -f compose.yaml config
```

When running Compose from Windows PowerShell, paths typically look like:

```powershell
$env:BENCH_SOURCE = "C:\Users\Alice\wsl-bind-io-lab\data"
docker compose -p wsl-io-lab -f compose.yaml config
```

Both examples **only illustrate environment syntax**; replace with real usernames/paths. Docker Desktop may handle path conversion differently depending on whether the CLI runs in Windows or WSL. Do not pass a `C:\...` path to a WSL Bash command assuming Compose always translates it identically to `/mnt/c/...`.

### 18.3. Choose a Consistent Working Directory

A common source of confusion:

```bash
# Run from WSL Linux repo
cd "$HOME/projects/my-app"
docker compose -f compose.yaml config
```

versus a script running `docker compose -f /mnt/c/.../compose.yaml` from a different working directory. With Compose, the base/project directory, CLI `--env-file`, and `-f` order can all alter the final model.

**Mandatory preflight:** Run `docker compose config` with the exact file set, project, env, profile, and context before measuring or launching an app. An accidental path mismatch can leave you measuring **two different directories** rather than two runs of the same workload.

### 18.4. Avoid Unverified "System Optimizations"

Do not apply wholesale:

- Editing `/etc/wsl.conf` or mount metadata/case options on a shared work machine.
- Disabling Windows Defender/antivirus system-wide.
- Running `wsl --shutdown` while work-critical processes/containers are running.
- Switching Docker Desktop backends/contexts or installing a parallel `dockerd`.
- Placing entire repositories in Windows system directories with privileged mounts.
- Moving the Docker Root Dir or VHDX via manual file operations.

These changes can affect permissions, security, data, and other projects. Test changes **with rollback, measurement, and approval** when genuinely needed. Prefer moving a **test repository** or changing how the editor opens it first.

## 19. Reducing Latency While Preserving Compose Reproducibility

### 19.1. Separate Environments Explicitly

Keep each environment's purpose clear:

| Environment | Structural recommendation |
| --- | --- |
| Dev WSL2 | Bind WSL Linux source into container for hot reload; choose suitable volume for dependencies/caches |
| Dev Windows-native | If source must stay on NTFS, measure and consider scoped watcher polling |
| CI integration tests | Build image from fixed commit, use named volumes for test DB; avoid developer path dependencies |
| Single-host production | Use immutable images, named volumes/storage for data, secrets, health, logging |

A shared base Compose file should avoid hard-coding laptop-only host paths:

```yaml
services:
  api:
    image: example/api:1.0
    # Base does not bind ./src into /app or open dev ports arbitrarily.
```

A dev overlay can add its dedicated bind:

```yaml
services:
  api:
    volumes:
      - type: bind
        source: "${APP_SOURCE_DIR:?APP_SOURCE_DIR is required}"
        target: /app
        bind:
          create_host_path: false
```

This is a **configuration pattern**, not a standalone runnable production stack (the image is illustrative). Parameterizing the path makes WSL or Windows dev sources explicit, yet **does not by itself fix** the underlying filesystem's speed or permissions.

### 19.2. Avoid Haphazardly Syncing Dependency Caches

Do not place `node_modules` inside both a Windows sync client and a Linux container expecting all tools to share it cleanly. For package managers:

- Choose clearly where install runs (WSL host, container, or CI image).
- Choose clearly where dependencies live (image layer, named volume, bind mount).
- Avoid two install processes from different OSes/toolchains writing into the same directory.
- When the lockfile changes, verify dependencies are reinstalled/refreshed in the right environment.
- When needing to reset a **dependency-only** volume, verify the exact volume name; do not run `down --volumes` if the same project has a database volume to preserve.

### 19.3. Do Not Use Performance to Justify Weakening Security

A slow Windows path bind mount is never a reason to:

- Mount root `C:\` or `/mnt/c` into a container with broad write access.
- Grant `privileged: true` or uncontrolled Docker socket access.
- Run app services as root to bypass permission errors.
- Disable antivirus/EDR machine-wide outside procedure.
- Put database passwords in `environment`/Git files to avoid file-based secret mounts.

Proper optimization means **placing data appropriately for the workload**, combined with least privilege and runtime verification.

## 20. Diagnostic Process When Compose Bind Mounts Are "Slow"

### Step 1. Identify a Measurable Symptom

Avoid concluding simply "Docker is slow." Write instead:

```text
Task: npm ci inside dev container
Repository: Windows NTFS under /mnt/c/Users/.../repo
File count: multiple packages + node_modules
Sample runs: 3 passes, same image and lockfile
Effect: bulk of time spent creating small files
Comparison: test checkout at ~/projects/repo in WSL2
```

Do not fabricate numbers. Use actual task logs/timings.

### Step 2. Record Topology and Context

```bash
docker context show
docker compose version
docker info --format 'os={{.OperatingSystem}} root={{.DockerRootDir}}'
pwd -P
df -T .
```

If the Engine is remote or the source sits on an unexpected mount, fix the measurement setup before optimizing.

### Step 3. Inspect the Final Compose Model

```bash
BENCH_SOURCE="$LINUX_SOURCE" \
docker compose -p wsl-io-lab -f compose.yaml config --quiet

BENCH_SOURCE="$LINUX_SOURCE" \
docker compose -p wsl-io-lab -f compose.yaml config
```

In real apps, check `services.*.volumes`, `build.context`, `env_file`, `ports`, and override files. Do not inspect `compose.yaml` alone in place of the base+dev model if the real command passes multiple `-f` flags.

### Step 4. Verify the Filesystem and Benchmark

```bash
df -T "$LINUX_SOURCE" "$WINDOWS_SOURCE"
findmnt -T "$LINUX_SOURCE"
findmnt -T "$WINDOWS_SOURCE"
```

Run all three test suites with the same script and record the median. If the gap is strictly in `small_stat_s`/`small_write_s`, focus on metadata-heavy workloads. If large writes are also slow, investigate disks, filter drivers, caching, VM resources, and concurrent workloads.

### Step 5. Separate Watchers, Permissions, and Line Endings from Throughput

- New files readable via `cat` yet hot reload doesn't trigger → test `fs.watch`.
- `Permission denied` → inspect UID/GID/ACLs/mount type.
- `/bin/sh^M` → inspect CRLF/LF.
- Wrong-case file imports → inspect case sensitivity.
- Code unchanged despite valid `docker compose config` → container may not have been recreated, may use a different mount, or may read baked-in image code instead of the bind.

### Step 6. Test Only One Change at a Time

For instance, move a **test checkout** from `/mnt/c` to WSL home while keeping image/CLI/context/command unchanged. Re-run the benchmark and real task. If faster yet a Windows editor isn't suitable directly, try Remote WSL rather than immediately reverting to NTFS.

### Step 7. Verify Consequences and Keep Data Safe

Do not alter a DB volume's source or delete real caches/containers just to make benchmark numbers look prettier. When relocating dev source, verify Git status, symlinks, scripts, migrations, file watchers, and integration tests. Document results so the team can reproduce them.

## 21. Troubleshooting Table by Error and Symptom

| Symptom | First suspect | Evidence/remediation |
| --- | --- | --- |
| `npm ci` very slow on `/mnt/c` | Many small files and metadata overhead | Compare same lockfile on WSL Linux source, inspect install phases |
| `docker compose build` slow at context | Too many files in build context | `.dockerignore`, context path, cache state |
| One large file reads fast, many small files slow | Metadata/open/stat overhead | Compare `small_*` vs `large_*` timings in the lab |
| Hot reload ignores saves from Windows editor | File events not reaching Linux watcher, atomic rename | Test `fs.watch`, verify file readability, and try Remote WSL |
| Polling drives CPU up | Watcher continuously stats many files | Limit watched dirs/excludes, measure `docker stats` |
| Linux source is also slow | Bottleneck is not strictly NTFS | CPU, disk, VM memory, image, network, antivirus, tools |
| Benchmark reports source path missing | `BENCH_SOURCE` unset or source missing | `config`, `test -d`, `create_host_path:false` |
| Container sees a different directory | Wrong working dir, context, override file | Effective `config` model, inspect mount source |
| Docker CLI in WSL sees different Engine than Windows | Separate Docker context/Engine | `docker context show`, `docker info`, standardize on one Engine |
| Source in WSL, remote daemon cannot mount | File does not exist on remote host | Provision artifact or use proper remote storage |
| `chmod +x` has unexpected effect | DrvFs/Windows ACL, mount metadata | Check filesystem, ACL, UID; do not over-relax permissions |
| Script reports `/bin/sh^M` | CRLF line endings | `.gitattributes` LF, fix file with proper tool |
| Linux import misses `config.json` | Actual file named `Config.json` | Fix casing, test on Linux |
| Symlinks broken | Copied from Windows or different toolchain | Clone/install dependencies inside target WSL |
| `node_modules` disappears after bind mount | `/app` bind mount masks image contents | Separate volume / controlled installation lifecycle |
| `node_modules` volume has stale code | Lockfile changed, volume not refreshed | Reinstall in right environment; do not delete project DB volume |
| PostgreSQL permission error on NTFS bind | PGDATA and filesystem semantics | Use named volume + backup/restore; do not chown entire host |
| Database "empty" after changing `-p` | Different project-prefixed named volume | Inspect volumes/labels; do not assume old source was lost |
| NTFS source hit by antivirus/OneDrive scans | Filter drivers/sync competing for I/O | Measure in non-synced folder per IT policy |
| Disk full after multiple benchmark runs | Remaining images/volumes/temp files | `docker system df`, inventory lab resources; do not prune entire Engine |
| Watcher test logs no event yet `cat` reads file | Event delivery differs from file visibility | Diagnose watcher separately; do not randomly swap source paths |
| First benchmark run on same source is slow | Image pull/cold cache/background tasks | Read internal `*_s`, run multiple passes, check warm/cold |

**How to use this table:** Start from the symptom and collect one piece of verifying evidence. Never apply broad security/system changes as a "quick try" before knowing which filesystem is actually mounted.

## 22. Self-Assessment Questions and Applied Exercises

### Question 1. Why can `/home` and `/mnt/c` in the same Ubuntu terminal have different speeds?

A developer thinks that because both paths appear in WSL Bash, they must have identical filesystem characteristics. Is that right?

**Answer:** No. WSL2 Linux home usually resides on the distro's Linux filesystem, whereas `/mnt/c` accesses the Windows drive through an interoperability layer. I/O paths, metadata operations, permissions, and file events differ. Verify the filesystem and measure the same workload.

### Question 2. Source code sits on `C:\`, yet where is the Docker daemon?

`docker context show` shows it calls the Docker Desktop Engine. Can you conclude bind-mount operations from WSL directly read ext4?

**Answer:** No. The Docker context identifies the Engine; it does not turn a Windows NTFS source into ext4. Inspect the actual source path, backend share, and verify via benchmark/inspect.

### Question 3. Same benchmark, changing only `BENCH_SOURCE` — how does this help?

**Answer:** It holds the image, script, file count, command, and Docker Engine constant so differences are easier to attribute to the source filesystem/path. However, caches, antivirus, background load, and hardware remain confounding variables; repeat runs and report measurement conditions.

### Question 4. Slow `stat` yet fast large-file reads

A Windows bind source is noticeably slower creating/`stat`-ing 600 small files, while reading a 16 MiB file shows close numbers. What should you conclude?

**Answer:** Metadata-heavy workloads may be paying overhead on the Windows path; it is not enough to prove sequential throughput or every app is slow. Test real tasks like dependency installs or hot reload.

### Question 5. If named volumes are fast, should source code be stored in one?

**Answer:** Not necessarily. Named volumes suit Docker-managed data/caches, yet lack the convenient Git/IDE live-editing semantics of bind mounts. Choose storage by purpose, not a single benchmark point.

### Question 6. New file readable yet hot reload does not run

`cat /workspace/watch-probe.txt` shows new content, yet Node `fs.watch` prints no events. Can you assert the bind mount is broken?

**Answer:** No. File visibility and file event propagation are two distinct mechanisms. Check the watcher, where the save originated, and try a WSL Linux source or appropriate polling.

### Question 7. Why not enable polling on every directory?

**Answer:** Polling continuously checks metadata across huge numbers of files, raising CPU/I/O, especially on Windows bind mounts. Use it only when supported by your library/framework, restrict watch scope, and measure impact.

### Question 8. Why can `--env-file` or source paths differ when called from PowerShell?

**Answer:** Windows PowerShell and WSL Bash use different path syntax and working directories; the Compose CLI resolves inputs per the context in which it runs. Do not assume `C:\Users\...` and `/mnt/c/Users/...` are directly interchangeable across all commands.

### Question 9. Why not default to binding PostgreSQL data to `/mnt/c`?

**Answer:** PostgreSQL requires proper permissions, durability/fsync, WAL, and filesystem semantics; a Windows drive via WSL/Docker can introduce performance/permission and compatibility differences. An Engine-managed named volume is usually better suited for containerized DBs, while still needing backups and restores.

### Question 10. Switching from bind `./data` to a named volume leaves the database empty

A user thinks Docker deleted old data. What should be done?

**Answer:** Check `docker compose config` and `docker inspect .Mounts`. The app may be using **a different storage**, while the old data remains in the host directory. Do not delete volumes/directories or copy live PGDATA.

### Question 11. `chmod +x` does not fix the script

A script bound from NTFS fails with `/bin/sh^M`. What could the cause be?

**Answer:** CRLF in the shebang makes Linux look for the wrong interpreter; that is neither a speed bug nor solely an executable-bit issue. Check line endings and convert to LF per Git policy.

### Question 12. How do `Config.json` and `config.json` differ?

**Answer:** Linux filesystems typically distinguish the two names, whereas Windows directories often do not by default. Moving a project across filesystems can expose import/path bugs; use consistent casing and test in Linux.

### Question 13. How should WSL source be opened from Windows?

**Answer:** You can use an editor supporting Remote WSL (e.g., launching from the WSL terminal), so I/O-heavy Git, package managers, language servers, and the Docker CLI run near the Linux filesystem. There is no need to copy the repo back to NTFS just for a Windows editor UI.

### Question 14. Why does `.dockerignore` not fix all slow bind mounts?

**Answer:** `.dockerignore` affects the build context during image builds. Runtime bind mounts are used after container startup and follow a separate I/O path. Both bottlenecks must be diagnosed and measured separately.

### Question 15. What can running `npm ci` from two environments on the same `node_modules` cause?

**Answer:** Native binaries/symlinks/permissions/caches can be incompatible or collide between Windows and Linux. Choose one primary toolchain, install dependencies from the lockfile inside the target environment, and manage the volume lifecycle.

### Question 16. Can you run `wsl --shutdown` as a default optimization?

**Answer:** No. It shuts down the running WSL environment, affecting IDEs, shells, processes, and Docker workloads. Perform it only for specific diagnostics, with impact communicated/controlled and a restart plan.

### Question 17. Volume benchmark is fast yet Windows source is slow: should you move Docker Root Dir?

**Answer:** It should not be the first solution. Changing Docker Root Dir/VHDX is an infrastructure change carrying data risk. First try moving a **test checkout** to the WSL filesystem, excluding unnecessary build outputs, or optimizing the workflow.

### Question 18. Two environments show different timings from the same commit

Why can't you compare durations if one side just pulled images, one had warm cache, and one ran a Windows Defender scan?

**Answer:** External variables beyond the filesystem can dominate end-to-end time. Measure internal phases, record conditions, keep image/context fixed, repeat multiple passes, and separate warm/cold cache.

### Question 19. Container receives a nonexistent path

Compose short syntax auto-creates the source as a directory, and the app reports a file error. How should this be fixed?

**Answer:** Use long syntax `type: bind` and `create_host_path: false` when the source must exist; verify matching file/directory types instead of creating empty dummy files to hide wrong paths.

### Question 20. Can a fast single command let you conclude production is also fast?

**Answer:** No. Dev hot reload on a bind source, CI image builds, and production runtime from baked images follow different I/O paths. Choose measurements matching the workload you intend to optimize.

## 23. Checklist Before Choosing a Bind Mount Location on Windows + WSL2

### 23.1. Identify the Environment

- [ ] Know whether the distro uses WSL1 or WSL2 and whether Docker Engine belongs to Docker Desktop, the distro, or a remote host.
- [ ] Checked `docker context show`, Compose CLI version, and actual Docker host.
- [ ] Know whether the repo sits on Windows NTFS `/mnt/c` or WSL Linux filesystem `/home`.
- [ ] Used `df -T`/`findmnt` to identify actual mount type rather than relying on path appearance alone.
- [ ] Distinguished host source, container target, and named volumes in `docker compose config`.
- [ ] Did not change Docker context/daemon/WSL global settings unintentionally.

### 23.2. Benchmarks and Comparison Rules

- [ ] Ran the exact same image, Compose service command, and file count per source.
- [ ] Used empty test directories; did not mount sensitive sources or the entire Windows user profile.
- [ ] Used `create_host_path: false` to block accidental host directory creation.
- [ ] Tested both small-file/metadata operations and large-file read/write.
- [ ] Understand measurements without `fsync` reflect app-level timing, not durability benchmarks.
- [ ] Repeated at least several passes, recorded the median, and separated warm/cold cache.
- [ ] Measured real tasks such as package install, Git scan, tests, or hot reload.
- [ ] Did not generalize a single "faster/slower" multiplier to every Windows/WSL machine.
- [ ] Checked for antivirus/sync/background scans when results fluctuate.

### 23.3. Watchers, Permissions, and Portability

- [ ] Distinguished "new file is readable" from "watcher received an event."
- [ ] Tested editing files from a **Windows process** and from a **WSL Linux process** when needed.
- [ ] Know polling carries CPU/I/O cost and only use it with frameworks that actually support it.
- [ ] Excluded `node_modules`, `.git`, and build outputs from watcher scope where appropriate.
- [ ] Checked UID/GID, executable bit, and Windows ACL/DrvFs before modifying permissions.
- [ ] Checked CRLF/LF, shebang, case sensitivity, and symlink behavior.
- [ ] Did not apply `chmod -R 777` or disable antivirus machine-wide to "fix speed."
- [ ] Chose a suitable editor open method, preferring Remote WSL when using Linux toolchains.

### 23.4. Docker Compose, Databases, and CI

- [ ] Verified the final model from exact `-f`, `-p`, `--env-file`, and working directory.
- [ ] Did not confuse `./data` bind mount with `data` named volume.
- [ ] Did not use a Windows drive bind source for PostgreSQL data solely for Explorer convenience.
- [ ] DB named volumes have independent backup/restore and lifecycles; never treat volumes as backups.
- [ ] If using a `node_modules` volume, have a procedure to refresh dependencies when the lockfile changes.
- [ ] Dev bind mounts do not leak into CI/production overlays unintentionally.
- [ ] Production images do not depend on a checkout inside a Windows laptop.
- [ ] Avoided mounting Docker socket/sensitive host paths or running privileged for speed.
- [ ] Did not run `down --volumes`/`volume prune` to reset benchmarks without knowing the data.

## 24. Controlled Lab Cleanup and Preserving Other Data

### 24.1. Verify the Exact Project Before Cleaning Up

In the WSL terminal, from the lab directory:

```bash
cd "$HOME/wsl-bind-io-lab"
LINUX_SOURCE="$HOME/wsl-bind-io-lab/linux-data"

docker ps -a --filter label=com.docker.compose.project=wsl-io-lab
docker volume ls --filter label=com.docker.compose.project=wsl-io-lab

BENCH_SOURCE="$LINUX_SOURCE" \
docker compose -p wsl-io-lab -f compose.yaml config --quiet
```

If project `wsl-io-lab` no longer belongs to your lab, **do not clean up using that name**. Act only on resources created by this exercise whose ownership you verified.

### 24.2. Stop/Remove Only Lab Containers and Network

`run --rm` normally already removed the one-off containers. If containers/networks from the test project remain and are verified:

```bash
BENCH_SOURCE="$LINUX_SOURCE" \
docker compose -p wsl-io-lab -f compose.yaml down
```

Normal `down` does not remove named volume `bench_data`; do not pass `--volumes` mindlessly. If you want to delete the test volume, verify the **exact name and project label** and use an authorized scoped volume-removal procedure. Never run `docker volume prune` on a Docker Engine holding unowned data just to clean up a lab.

### 24.3. Check Files Created by the Lab

The benchmark uses `TemporaryDirectory` to clean up files in the source directories automatically. However, if a container was killed mid-run, directories starting with `.compose-bench-` may remain. Inspect the **exact test directories**:

```bash
ls -la "$HOME/wsl-bind-io-lab/linux-data"

# Check the Windows directory only after verifying WINDOWS_SOURCE is correct.
printf 'Windows source: %s\n' "$WINDOWS_SOURCE"
ls -la "$WINDOWS_SOURCE"
```

You may remove **the `watch-probe.txt` file or `.compose-bench-*` test directories created by the lab**, verifying path/owner before deletion. **Never** run a wildcard recursive delete on a source that could point to a repository or other data.

Both `linux-data` and `data` in the Windows user profile can be kept for later comparisons; there is no requirement to delete them. `compose.yaml` resides in WSL home and is not deleted by `docker compose down`.

### 24.4. What the Lab Has and Has Not Proven

| Evidence | Valid conclusion |
| --- | --- |
| `df -T`/`findmnt` differ for the two sources | The two sources have different filesystem/mount topologies |
| `config` bind source changes as expected | Compose interpolated the expected host path |
| Ran same Python script with same file count | Valid basis to compare application-level file I/O |
| Small-file phases are higher on one source | There is a difference for small-file workloads in the measured setup |
| `fs.watch` receives/misses events | Evidence about file event delivery for the active edit method |
| Named volume timing differs from bind | Docker-managed volumes have a different storage path/semantics |
| `cat` reads new file yet watcher is silent | File visibility does not equal file change notification |
| `down` preserves named volume | Container/network cleanup does not automatically delete Docker persistent volumes |

The lab **has not** proven every Docker Desktop/WSL setup shares the same performance ratio, did not measure durable I/O with `fsync`, does not replace DB transaction benchmarks, and does not prove a remote production host has the same filesystem paths.

## 25. Conclusion: Locate the True I/O Path Before Optimizing

For Compose apps with many small files or hot reload on Windows/WSL2, **the source filesystem is part of the effective configuration**:

- Repositories in WSL2 `~/projects` typically offer a more Linux-native I/O path for Git, package managers, Linux containers, and watchers.
- Repositories on a Windows drive via `/mnt/c` can incur metadata/file-sharing overhead and different watcher behavior, especially when Windows and Linux tools touch many files together.
- Named volumes are usually well-suited for databases or persistent Docker-managed runtime data; **do not** directly swap them in for a live-edited bind-mounted source tree.
- Image builds, CI, and production do not follow the same I/O path as dev bind mounts; measure the right phase.
- Permissions, CRLF/LF, case sensitivity, symlinks, antivirus, and Docker context can mimic "slow filesystem" symptoms yet require different fixes.

**Remember:** Do not conclude "WSL is slow" from a single `docker compose up`. Inspect **Windows vs WSL Linux filesystems**, Docker context, `docker compose config`, and runtime mounts; run **the same workload** across both bind sources, measuring small-file/metadata operations, large files, and change-event delivery. Then favor a workflow keeping source close to Linux tooling, use named volumes properly for data like databases, and verify empirically with builds/tests/hot reload. **Never alter permissions, delete volumes, switch daemons, or disable system protections for speed without evidence.**
