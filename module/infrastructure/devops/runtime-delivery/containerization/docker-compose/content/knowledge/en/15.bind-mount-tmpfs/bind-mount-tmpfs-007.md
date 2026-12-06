# Handling File Permission Differences and Folder-Sharing Performance Across Platforms in Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chapter:** Bind mounts and tmpfs  
> **Lesson:** Handling file permission differences and folder-sharing performance across platforms

## Learning objectives

After this lesson, you will be able to:

1. Explain the differences among **bind mounts**, **named volumes**, **tmpfs mounts**, and a container filesystem's writable layer.
2. Read `UID:GID`, `mode`, and mount permissions on Linux; diagnose why a container cannot read/write files despite declaring `volumes`.
3. Analyze differences across **Docker Engine on Linux**, **Docker Desktop on macOS**, **Docker Desktop on Windows with WSL 2**, and remote Docker Engines.
4. Choose appropriate locations for source code, dependency caches, database data, and temporary files to avoid slow I/O or unintended data loss.
5. Use `user`, `group_add`, `read_only`, `bind.create_host_path: false`, and `tmpfs` intentionally, instead of solving every error with `chmod -R 777` or `privileged: true`.
6. Measure timing of many small-file reads/writes across bind mounts, named volumes, and tmpfs in the **same environment**, and interpret results within their proper limits.
7. Practice replacing containers, check which files survive recreate, and diagnose watcher issues, mount paths, permissions, and laptop-vs-CI discrepancies.

## 1. Why does the same Compose file behave differently across machines?

A team may share the exact same configuration:

~~~yaml
services:
  app:
    image: python:3.12-alpine
    volumes:
      - ./workspace:/workspace
~~~

On Linux, a program inside the container can create files in `/workspace`, yet those files appear on the host **owned by root**, preventing the developer's editor from modifying or deleting them. On macOS with Docker Desktop, files sync across a host ↔ Linux VM sharing layer, so operations across thousands of small files can be much slower than writing to a named volume inside the VM. On Windows with WSL 2, source stored under `/mnt/c/...` can exhibit different performance and metadata semantics than source inside the WSL distro's Linux filesystem.

It is not always `compose.yaml` itself that is wrong. Differences stem from **filesystems, user namespaces, file-sharing layers, container users, paths, and mount mechanisms**.

### Four questions to answer separately

1. **Where does the file live?** On the host filesystem, an Engine named volume, tmpfs, or the container's writable layer?
2. **Who is accessing the file?** Which UID/GID runs inside the container; which permissions does the filesystem/daemon enforce?
3. **What path does I/O traverse?** Native Linux bind mount, Docker Desktop sharing layer, or a WSL 2 path to the Windows filesystem?
4. **How long must the data live?** Must it survive recreate, be editable from the host, or remain temporary for a single container lifecycle?

Answer these four questions accurately before changing permissions or mount modes.

## 2. Comparing storage options

| Type | Compose example | Location/characteristics | Data lifecycle | Used for |
| --- | --- | --- | --- | --- |
| **Bind mount** | `./src:/app/src` | Directory or file on the Docker Engine host; may cross a Desktop sharing layer | Remains on host when container is replaced, as long as source path stays | Source code, configs editable from host |
| **Named volume** | `deps:/app/node_modules` | Resource managed by Docker volume driver | Usually persists across recreate and `docker compose down`, unless explicitly deleted | Dependencies, databases, persistent caches |
| **tmpfs mount** | `tmpfs: ["/scratch"]` | Temporary memory-backed mount on Linux host via tmpfs; may be affected by swap/memory policy | Not for retaining data across the container lifecycle | Temp files, intermediate data not needing persistence |
| **Container writable layer** | No mount declared | Container's writable layer | Not persistent when container is removed/recreated | Transient state not needing saving |
| **Anonymous volume** | `- /data` | Engine-created volume without a user-chosen source name | May remain, yet hard to reattach after `down` | One-off cases; avoid for important state |

**Two critical distinctions:**

- A **bind mount can persist** across container recreation, yet still carries risks when changing host paths or moving to another Engine.
- A **tmpfs mount being fast in a benchmark** does not make it suitable for databases, user uploads, or files needing backups. Performance and retention lifetime are separate criteria.

### Where does `volumes` differ from `tmpfs`?

Compose declares bind/named volumes via `services.<name>.volumes`; tmpfs can be declared via the service-level `tmpfs` field or long-syntax `volumes` with `type: tmpfs`. Pick one clear form and avoid overlapping multiple mount sources onto the same target.

## 3. Permissions on Linux: UID/GID are numbers, not usernames

### 3.1. Why can identical usernames still fail?

On Linux, files have a numeric owner UID, group GID, and permission bits. For example:

~~~text
drwxr-xr-x  3 1001 1001 4096 ... workspace
-rw-r--r--  1 1001 1001   42 ... config.json
~~~

A container process running as `uid=1000`, `gid=1000` does not become the file owner simply because the container also has a user named `developer`. The kernel checks **numeric IDs** alongside permissions and related policies.

To inspect on a Linux host:

~~~bash
id
id -u
id -g
ls -ldn ./workspace
~~~

To inspect inside the container:

~~~bash
docker compose exec app id
docker compose exec app ls -ldn /workspace
~~~

In `ls -ln` output, owner/group columns are numeric; this helps when the image lacks a username entry matching the host's UID/GID.

### 3.2. Permission denied example

Suppose the host directory is `drwxr-xr-x` owned by UID 1001, while the container process runs as UID 1000:

- The owner has write permission; group/others can only read and traverse the directory.
- UID 1000 is not the owner. Without belonging to a group granted write access and without other ACLs, creating a file in that directory is denied.
- Declaring `volumes: ["./workspace:/workspace"]` **does not automatically fix permissions** on the host.

Conversely, if the container runs as root and writes to a Linux bind mount, new files may end up owned by UID 0 on the host, causing frustration for editors and build tools on the developer workstation.

### 3.3. Usually appropriate solution: run with the user's UID/GID

~~~yaml
services:
  app:
    image: alpine:3.21
    user: "${LOCAL_UID:-1000}:${LOCAL_GID:-1000}"
    command: ["sleep", "3600"]
    volumes:
      - ./workspace:/workspace
~~~

On Linux with Bash/Zsh:

~~~bash
export LOCAL_UID="$(id -u)"
export LOCAL_GID="$(id -g)"
docker compose config --quiet
docker compose up -d
~~~

Compose substitutes variables from shell or `.env` before creating the container. When the container UID/GID matches the host owner/group, writing to the bind mount **usually** works smoothly, provided file permissions/ACLs allow it.

**Do not treat matching UID/GID as a universal silver bullet:**

- Named volumes or tmpfs still have their own owner/mode.
- Processes might need access to other root-owned directories inside the image.
- Docker daemon in rootless mode or with `userns-remap` shifts ID mappings.
- Docker Desktop uses a permission/ownership translation layer different from native Linux.
- SELinux/AppArmor or read-only mounts can still deny access.

### 3.4. Use `group_add` when permissions live on a group

If a shared directory grants write permission to a group, consider:

~~~yaml
services:
  app:
    image: alpine:3.21
    user: "1000:1000"
    group_add:
      - "2000"
    volumes:
      - ./workspace:/workspace
~~~

This example assumes group ID `2000` on the source filesystem has the required permissions. `group_add` adds a supplementary group to the container process; it does not change file group ownership or bypass ACL/SELinux denials.

For directories shared among multiple people, manage group ownership, setgid bits, and ACLs via proper host administration rather than running `root` across the whole repository.

## 4. Never use `chmod 777` or `privileged` to mask errors

When hitting `Permission denied`, a hasty reaction is:

~~~bash
chmod -R 777 ./workspace
~~~

This opens read, write, and execute permissions far too broadly to many users on the host, erases necessary boundaries, and can set execute bits on files that should not be executable.

Similarly, configuring:

~~~yaml
services:
  app:
    privileged: true
~~~

is **not** the standard way to handle UID/GID or file sharing. Privileged mode drastically expands container capabilities and increases impact if a process is compromised. It does not fix the root cause of path errors, source permissions, or Desktop sharing mechanics.

### Controlled permission remediation workflow

1. Check `.Mounts` to verify the actual source and destination.
2. Check `id` inside the container and owner/group/mode of the host path.
3. Check `read_only`, permission bits, ACLs, and relevant security policies.
4. Pick the right user/group; adjust permissions only on **the exact directories the app owns**.
5. If a fresh named volume is root-owned, set ownership in a proper init step rather than opening up the whole host.
6. Test reading, creating, modifying, and deleting a probe file as the actual runtime user.

For production data directories, any `chown`/`chmod` must have an explicit scope, plan, and backup. Never recursively alter permissions on a live database directory just to "test."

## 5. Differences across native Linux, macOS, and Windows/WSL 2

### 5.1. Docker Engine on Linux

On native Linux, bind-mounting a local path goes relatively directly through the host kernel/filesystem. Host UID/GID, permission bits, ACLs, and LSM labels play a major role.

In a simple setup:

~~~yaml
volumes:
  - ./workspace:/workspace
~~~

source `./workspace` corresponds to the actual host/Engine directory. I/O timing also depends on the filesystem, disk speed, file count, antivirus/security agents, network filesystems, and workload—not just whether Docker is used.

If the Engine enforces SELinux, permissions that look right under standard UNIX checks **can still** be denied due to labels. If the Engine runs rootless, user namespace mapping can make ownership appear differently than expected.

### 5.2. Docker Desktop on macOS

Linux containers run inside a Linux VM managed by Docker Desktop. Bind-mounting a source from macOS requires a file-sharing layer between macOS and the VM. Mechanisms like **VirtioFS** or other file-sharing implementations depending on version/settings can introduce:

- Higher metadata latency for `stat`, `readdir`, and workloads with many small files.
- Different `chmod`/`chown` semantics or displayed ownership compared to native Linux.
- Differences in file-change propagation and file-watcher events.
- Constraints on which host paths are permitted for sharing.

**Do not assert a fixed slowdown ratio** like "bind mounts are always 10x slower." Measure your actual workload on your specific Docker Desktop version and machine.

On macOS, the default filesystem is usually case-insensitive, whereas the Linux filesystem inside the VM is normally case-sensitive. Two files like `Config.yaml` and `config.yaml` can cause collisions when shared from a case-insensitive filesystem.

### 5.3. Docker Desktop on Windows with WSL 2

Source code commonly resides in one of two places:

- **WSL distro's Linux filesystem**, e.g., `/home/dev/project`.
- **Windows filesystem accessed from WSL**, e.g., `/mnt/c/Users/.../project`.

For Linux container workloads involving many small files, placing source inside the **WSL Linux filesystem** generally reduces sharing overhead compared to working directly over `/mnt/c`. This is a common optimization guideline, not a speed guarantee for every machine and workload.

Run Compose from a WSL terminal in the Linux project directory when applying this approach. Check Docker Desktop integration with your WSL distro and active Docker context; do not assume running commands from PowerShell against a Windows path yields the same performance and mount semantics.

Other issues to watch for:

- Windows filesystems use ACLs and metadata semantics different from Linux permission bits; `chmod` in WSL on `/mnt/c` may not behave like ext4.
- Windows tools, antivirus scanners, or search indexers can raise I/O latency on projects with lots of files.
- Paths with spaces, `\`, case sensitivity, and symlinks must be checked when crossing between Windows shells and WSL.
- CRLF/LF line endings can break shebangs or executable scripts inside Linux containers; manage them via Git attributes and editor settings rather than blaming Compose `volumes`.

### 5.4. Docker context pointing to a remote Engine

Bind mounts attach **the filesystem of the machine where the Docker daemon runs**, not automatically your laptop's local folder just because you invoked `docker compose` on your laptop.

For instance, `./workspace` on your dev machine is not guaranteed to exist with identical contents at that path on a remote Engine. If Compose cannot supply a valid source path on the Engine, you may hit missing-path errors or mount unintended data.

For CI/remote Engines, consider **building images from source** to run, using named volumes for state, or using managed source-sync pipelines. Never treat bind mounts as an arbitrary file-transfer channel between two machines.

### Summary table

| Environment | Notable risks | Investigation/optimization direction |
| --- | --- | --- |
| Native Linux | UID/GID, ACLs, SELinux, root-owned files | `id`, `ls -ln`, user mapping, security labels |
| Docker Desktop macOS | File sharing across VM, many small files, watchers | Measure latency; offload dependencies/caches from bind mounts |
| Docker Desktop + WSL 2 | Source on `/mnt/c`, Windows metadata, watchers | Prefer source inside WSL Linux filesystem when appropriate |
| Windows containers | Different mount/tmpfs semantics and paths vs Linux | Design for Windows runtime; do not run Linux labs verbatim |
| Remote Engine | Source paths on daemon host differ from CLI host | Check Docker context and files existing on Engine side |
| Ephemeral CI runner | Runner UID/GID, job folders, non-persistent volumes | Initialize explicit permissions, rebuild test state, do not assume volumes persist across runners |

## 6. SELinux, rootless Docker, and user namespaces: why `ls -l` is not enough

### 6.1. SELinux on certain Linux hosts

SELinux can block container access to a bind mount even when UID/GID permissions allow it. Docker provides environment-specific bind relabeling options, such as `:z` for shared content and `:Z` for private labeling.

Illustrative example on an SELinux-enabled Linux host with supporting Docker Engine:

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - ./workspace:/workspace:Z
~~~

**Warning:** relabeling options modify SELinux labels on the host directory. Do not apply them to system directories, shared home folders, or sensitive data without understanding the consequences. `:Z` is inappropriate when casually sharing one source across multiple containers expecting shared labels. Behavior also depends on Engine, runtime, driver, and Compose version; platforms without SELinux may ignore these options.

Inspect audit logs/SELinux denials if suspected, rather than opening all file permissions or disabling SELinux.

### 6.2. Rootless and `userns-remap`

In rootless Docker or daemons configured with user namespace remapping, container UID/GIDs map to different IDs on the host. Consequently:

- A container showing `uid=0` does not necessarily hold equivalent root privileges on the host.
- File ownership on the host may correspond to a mapped subuid/subgid.
- Simply adding `user: "1000:1000"` may not resolve bind mount permissions.
- Inspect how the Engine configures user namespaces and source path permissions; do not blindly `chown` an entire repository to a guessed subuid.

This matters even more when reusing the same Compose YAML across workstations, remote dev hosts, and CI.

### 6.3. Read-only bind mounts to reduce accidental write risks

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
        bind:
          create_host_path: false
~~~

This fits well when a service only needs to **read** configuration files from the host.

- `read_only: true` protects **this mount** from container writes via read-only mount semantics.
- `create_host_path: false` prevents auto-creating the source path if missing; helps avoid the "typo creates an empty folder" pitfall.
- `read_only` does not protect other mounts, replace authentication, or prevent host processes from editing files.
- `create_host_path` in long syntax requires a supporting Compose plugin; verify your actual version if rejected.

For production or CI configurations, many teams prefer **COPYing non-sensitive configs into the image** or delivering them via config/secret mechanisms rather than bind-mounting host files at runtime.

## 7. Optimizing I/O: source files, dependencies, and generated directories need not live in the same place

### 7.1. Small-file-heavy workloads are sensitive to bind mounts

A program may read/write:

- Thousands of files in `node_modules` or `vendor`.
- Package manager caches, bytecode, build artifacts, compiled classes.
- Metadata files used by hot reload or file watchers.
- Small database files, lockfiles, temporary sockets.

On Docker Desktop, each operation crossing the host–VM boundary can add overhead compared to operating inside the Linux VM filesystem. Putting **everything** inside one large bind-mounted source directory can slow down the development loop.

### 7.2. Common pattern: bind source, named volume for dependencies

~~~yaml
services:
  web:
    image: node:22-alpine
    working_dir: /app
    command: ["sh", "-c", "npm install && npm run dev"]
    volumes:
      - type: bind
        source: ./web
        target: /app
      - type: volume
        source: web_node_modules
        target: /app/node_modules
    ports:
      - "127.0.0.1:3000:3000"

volumes:
  web_node_modules: {}
~~~

This is an **architectural pattern**, not a ready-to-run stack: `./web` must contain a real `package.json` and `dev` script, and the app must listen on the right interface.

How it works:

- Source code in `./web` is edited in a host editor and visible to the container.
- Dependencies inside `/app/node_modules` live in a Docker-managed named volume, reducing small-file I/O across the host bind mount.
- When Docker mounts the second source onto `/app/node_modules`, its contents **obscure** anything at that path from the `/app` bind mount.
- Because dependencies no longer live in the host source, you need an install/update workflow compatible with the container's image/architecture.

If the image already has dependencies installed at the target and you mount an empty volume there, Docker may copy initial contents via volume population; do not rely solely on this implicit behavior as your dependency management strategy. Use explicit install steps and lockfiles.

### 7.3. When should caches NOT be persistent?

- Test caches that must be clean between runs to avoid false positives.
- Dependencies across different CPU architectures with incompatible native binaries.
- Package managers or build tools upgraded without separating caches.
- Concurrent CI runs writing to the same fixed-name volume.

In these cases, scope volume names by project/job, key caches on platform/lockfile, or rebuild caches intentionally.

### 7.4. Named volumes are not optimal for everything

If you need to inspect/edit user uploads directly from the host, a bind mount can be handier. If business data requires backups and migrations, named volumes are the Docker-native option, yet still require a backup plan. If files live only for seconds during a request, tmpfs can fit if memory limits and security policies allow.

The criterion is **access pattern and data lifecycle**, not blindly choosing volumes because they are "faster."

## 8. `tmpfs`: where it is fast, when data disappears, and its limits

### 8.1. Declaring tmpfs in a service

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
    tmpfs:
      - /scratch
~~~

On supporting Linux container runtimes, `/scratch` is a tmpfs mount for temporary data, using neither a named volume nor a bind source. When the container stops and the mount is unmounted, files there do not persist.

Typical uses: temporary image-processing files, intermediate compiler files, or request-scoped data that should vanish once the container ends.

### 8.2. Long syntax for controlling size and mode

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - type: tmpfs
        target: /scratch
        tmpfs:
          size: 67108864
          mode: 1777
~~~

Here `size` sets a **64 MiB** limit in bytes; `mode` specifies permission mode per tmpfs mount conventions (typically expressed in octal digits). Supported options depend on Docker Engine/Compose plugin and platform; verify with `docker compose config` and `docker container inspect`.

- tmpfs consumes memory resources and is subject to memory pressure and swap behavior.
- Never claim tmpfs "never writes to disk": the OS may page to swap depending on settings.
- tmpfs is not a backup, does not auto-encrypt data, and is not a secret manager.
- Never use tmpfs for a PostgreSQL data directory or files needing to survive recreate.
- On Windows containers and environments lacking Linux-style tmpfs support, configurations need alternative design or may fail to start.

### 8.3. Why can tmpfs sometimes resolve permission errors too?

A non-root app may need to write to `/tmp` or `/run` while the image filesystem has `read_only: true`. Mounting tmpfs with suitable ownership/mode provides temporary write space without making the entire root filesystem writable.

**Illustrative** example:

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sh", "-c", "echo ok > /scratch/ready; sleep 3600"]
    read_only: true
    tmpfs:
      - /scratch
~~~

When a real application runs as a non-root user, verify tmpfs mode/UID/GID. Do not fix it by enabling `privileged`; provide the exact required writable path instead.

## 9. Hands-on lab: one service with bind mount, named volume, and tmpfs

This lab uses a Python image and a small benchmark script. The goal is **comparing all three write locations inside one container**, checking permissions, and observing which data survives recreate.

**Recommended environment:** Docker Engine running Linux containers or Docker Desktop Linux containers with a modern Compose plugin. If using Windows containers, adapt the lab to your platform accordingly.

### 9.1. Directory layout

~~~text
mount-platform-lab/
├── compose.yaml
├── .env.example
├── .env
├── .gitignore
└── workspace/
    └── bench.py
~~~

Create the directories and position your terminal in `mount-platform-lab`. Bash/Zsh:

~~~bash
mkdir -p mount-platform-lab/workspace
cd mount-platform-lab
~~~

PowerShell:

~~~powershell
New-Item -ItemType Directory -Force mount-platform-lab\workspace | Out-Null
Set-Location mount-platform-lab
~~~

Creating `workspace/` beforehand matters because the example sets `create_host_path: false` to avoid auto-creating an empty directory on a mistyped source.

### 9.2. `.env.example` and `.gitignore`

Contents of `.env.example`:

~~~dotenv
# UID/GID are sample values; on Linux replace with output of id -u / id -g.
LAB_UID=1000
LAB_GID=1000
~~~

Bash/Zsh:

~~~bash
cp .env.example .env
~~~

PowerShell:

~~~powershell
Copy-Item .env.example .env
~~~

On native Linux, edit `.env` to match the UID/GID of the user owning `workspace`. Retrieve them with:

~~~bash
id -u
id -g
ls -ldn ./workspace
~~~

Do not extrapolate those values into equivalent permissions on Windows/macOS Docker Desktop: verify with an actual write probe instead.

`.gitignore`:

~~~gitignore
.env
workspace/host-marker.txt
workspace/bench-output/
~~~

### 9.3. `compose.yaml`

~~~yaml
name: mount_platform_lab

services:
  init-cache:
    image: alpine:3.21
    user: "0:0"
    command:
      - sh
      - -c
      - "chown -R ${LAB_UID:-1000}:${LAB_GID:-1000} /cache"
    volumes:
      - dep_cache:/cache

  dev:
    image: python:3.12-alpine
    user: "${LAB_UID:-1000}:${LAB_GID:-1000}"
    working_dir: /workspace
    command: ["sh", "-c", "while :; do sleep 3600; done"]
    volumes:
      - type: bind
        source: ./workspace
        target: /workspace
        bind:
          create_host_path: false
      - type: volume
        source: dep_cache
        target: /cache
      - type: tmpfs
        target: /scratch
        tmpfs:
          size: 67108864
          mode: 1777
    depends_on:
      init-cache:
        condition: service_completed_successfully
    networks:
      - devnet

networks:
  devnet: {}

volumes:
  dep_cache: {}
~~~

**How to read this configuration:**

- `init-cache` runs once as root **only on named volume `dep_cache`** to set UID/GID ownership, then exits. It does not bind-mount the source directory, so it never `chown`s the repository.
- `dev.user` uses the UID/GID from `.env`. The container does not need a matching username entry in `/etc/passwd` for the kernel to apply numeric IDs.
- `/workspace` is a host-backed bind mount; your editor can modify `bench.py` and the container reads the updated version.
- `/cache` is a Docker-managed named volume; the init step lets the non-root process write to it.
- `/scratch` is a 64 MiB tmpfs with mode allowing temp writes, yet **does not preserve data across recreate**.
- `depends_on: service_completed_successfully` ensures `init-cache` succeeds before starting `dev`. Requires a Compose plugin recent enough to support this condition.
- `devnet` gives the service a dedicated network, ready to extend into a multi-container app. This lab needs no published host ports.

**Safety boundary:** the root init example changes ownership **solely on the lab's isolated named volume**. Never turn this pattern into `chown -R` on shared host directories or production databases.

### 9.4. `workspace/bench.py`

This program creates 300 small files, reads/verifies them, and deletes the test directory. It times bind mount, named volume, and tmpfs separately.

~~~python
from pathlib import Path
from time import perf_counter
import shutil
import tempfile

COUNT = 300
TARGETS = [
    ("bind", Path("/workspace")),
    ("volume", Path("/cache")),
    ("tmpfs", Path("/scratch")),
]

def benchmark(label: str, root: Path) -> None:
    directory = Path(tempfile.mkdtemp(prefix="mount-bench-", dir=root))
    try:
        start = perf_counter()
        for index in range(COUNT):
            (directory / f"part-{index:04d}.txt").write_text(
                f"sample-{index}\n",
                encoding="utf-8",
            )
        write_ms = (perf_counter() - start) * 1000

        start = perf_counter()
        total = 0
        for index in range(COUNT):
            total += len(
                (directory / f"part-{index:04d}.txt").read_text(
                    encoding="utf-8"
                )
            )
        read_ms = (perf_counter() - start) * 1000

        print(
            f"{label:>6}: "
            f"write={write_ms:8.1f} ms; "
            f"read={read_ms:8.1f} ms; "
            f"chars={total}"
        )
    finally:
        shutil.rmtree(directory)

for label, root in TARGETS:
    benchmark(label, root)
~~~

This is an **illustrative microbenchmark**, not an official Docker benchmark:

- Results depend on CPU, filesystem caches, disk speed, VM, antivirus, system load, and test order.
- Later iterations may benefit from OS caching.
- Size and operation count are small and do not capture full real-world app behavior.
- Faster timing in a single run **does not prove** that storage tier fits business data.

For serious comparisons, run multiple rounds, vary test order, record host/Engine/Compose/versions, and measure real workloads (package installs, file watchers, test suites).

### 9.5. Validate configuration, start, and inspect permissions

~~~bash
docker context show
docker compose config --quiet
docker compose up -d
docker compose ps
docker compose exec dev id
docker compose exec dev ls -ldn /workspace /cache /scratch
~~~

If `dev` has not started, check:

~~~bash
docker compose logs init-cache
docker compose logs dev
~~~

If the UID/GID in `.env` lacks write permission on `./workspace`, you may see `Permission denied`. Note the result and fix it per sections 3–6; do not jump to `privileged` or `chmod -R 777`.

### 9.6. Prove write access in each location

~~~bash
docker compose exec dev sh -c 'printf "%s\n" "from-container" > /workspace/host-marker.txt'
docker compose exec dev sh -c 'printf "%s\n" "persist" > /cache/cache-marker.txt'
docker compose exec dev sh -c 'printf "%s\n" "temporary" > /scratch/tmp-marker.txt'
~~~

Read them right back:

~~~bash
docker compose exec dev cat /workspace/host-marker.txt
docker compose exec dev cat /cache/cache-marker.txt
docker compose exec dev cat /scratch/tmp-marker.txt
~~~

On the host, you can also read `workspace/host-marker.txt` with your editor/terminal. That file appears on the host because **`/workspace` is a bind mount**.

For `/cache`, check the volume name with:

~~~bash
docker volume ls --filter "label=com.docker.compose.project=mount_platform_lab"
~~~

Data in a named volume does not appear by default as a `./cache` folder under your host project.

### 9.7. Time small-file operations

~~~bash
docker compose exec dev python bench.py
~~~

Example output format:

~~~text
  bind: write=  310.2 ms; read=  145.1 ms; chars=3190
volume: write=   60.5 ms; read=   22.4 ms; chars=3190
 tmpfs: write=   18.9 ms; read=    8.1 ms; chars=3190
~~~

**The timings above are illustrative only, not measurements run in your environment.** Relative ordering can differ, especially on native Linux, fast filesystems, or under system resource contention.

When bind mounts are noticeably slow on Docker Desktop, consider putting dependencies/build artifacts on named volumes while keeping source code on bind mounts. When real workloads are mostly streaming I/O or a few large files, the difference can be much smaller.

### 9.8. Inspect actual container mounts

Get the container ID:

~~~bash
docker compose ps -q dev
~~~

Replace `DEV_ID` with the returned ID:

~~~bash
docker container inspect DEV_ID --format '{{json .Mounts}}'
~~~

Look for:

| Container target | Expected `Type` | Expected Source/Name |
| --- | --- | --- |
| `/workspace` | `bind` | `./workspace` source path on the Engine |
| `/cache` | `volume` | Named volume matching `dep_cache` |
| `/scratch` | `tmpfs` | Temporary mount; no persistent named volume |

Some Docker versions report tmpfs in different sections of inspect output, such as `HostConfig.Tmpfs`. Therefore, if `.Mounts` does not list tmpfs as expected, also check:

~~~bash
docker container inspect DEV_ID --format '{{json .HostConfig.Tmpfs}}'
docker compose exec dev sh -c 'mount | grep /scratch'
~~~

`mount` and `inspect` output formats vary by runtime; do not treat the absence of one display field as proof tmpfs does not exist if read/write probes or the mount table confirm it.

### 9.9. Recreate the container and compare data lifecycles

Record the ID before recreate:

~~~bash
docker compose ps -q dev
~~~

Then:

~~~bash
docker compose up -d --force-recreate dev
docker compose ps -q dev
~~~

The `dev` container ID is expected to change. Check again:

~~~bash
docker compose exec dev cat /workspace/host-marker.txt
docker compose exec dev cat /cache/cache-marker.txt
docker compose exec dev sh -c 'if test -e /scratch/tmp-marker.txt; then echo "tmpfs unexpectedly retained"; else echo "tmpfs marker absent after recreate"; fi'
~~~

Expected conclusions:

- `host-marker.txt` **remains**: the same bind source is mounted again.
- `cache-marker.txt` **remains**: the same named volume is reused.
- `tmp-marker.txt` **is gone**: fresh tmpfs is not persistent storage.

If a file is unexpectedly missing, check project name, Docker context, mount source/target, and whether `init-cache` or any script cleared contents. Do not rush to assume Docker deleted the named volume on its own.

### 9.10. Clean up the lab

~~~bash
docker compose down
~~~

This removes Compose-created containers and networks while **preserving the named volume** `dep_cache` by default. `workspace` and `host-marker.txt` also remain on the host.

If you need to reset the named volume of a **disposable lab**, `docker compose down -v` deletes project volumes, which is destructive. Only run it after confirming the right Docker context/project and verifying no data needs keeping. Deleting volumes does not delete host bind-mount sources.

## 10. File watchers, symlinks, case sensitivity, and line endings

File-sharing performance does not show up only in read/write timings. Several quirks make developers think an app is ignoring updated source code.

### 10.1. Sluggish file watchers or hot reload

Node.js, Python, Java, Vite, or other frameworks may watch file changes via filesystem events. On Docker Desktop or WSL/Windows shares, these events can be delayed, coalesced, or behave differently from native Linux.

**How to investigate:**

1. Verify that the host-edited file **actually changed inside the container** using `cat` or a checksum.
2. Verify the app process is watching the right container path.
3. Check the watcher mechanism and framework version.
4. If genuinely needed, enable **polling** using the option supported by your framework, accepting higher CPU and I/O overhead.
5. On Windows/WSL, try moving source to the WSL Linux filesystem and compare.

Do not enable polling by default across every project before testing. And do not tweak `expose`, `ports`, or `depends_on` to solve watcher issues—they belong to different layers.

### 10.2. Symlinks and paths outside the mount

A symlink inside source code may point **outside the bind-mounted directory**. That target path may not exist inside the container, or may resolve differently when the host is Windows/macOS.

Check from inside the container:

~~~bash
docker compose exec dev ls -la /workspace
~~~

If source contains symlinks to other directories, mount the exact required sources or bundle dependencies into the image/volume; do not expose your entire host home directory just to make a symlink work.

### 10.3. Case sensitivity

Linux normally distinguishes `Config.yaml` from `config.yaml`. On many default macOS/Windows filesystems, the two names are treated as equivalent. A Linux CI build may catch a wrong-case import path that a laptop never noticed.

Fix by standardizing naming conventions, using Git to catch case-only renames, and running tests in a Linux environment matching CI. Do not mistake this for a `chmod` permission bug.

### 10.4. CRLF/LF and executable bits

If a bind-mounted script reports `/bin/sh^M: bad interpreter`, the cause is usually CRLF line endings instead of LF. If running a script directly reports `Permission denied`, check the executable bit or mount policy. Distinguish:

- `Permission denied` when **opening a file for writing**: owner/group/mode/ACL/LSM/read-only.
- `Permission denied` when **executing**: executable bit, interpreter, `noexec` mount, or policy.
- `bad interpreter`: shebang/line endings/interpreter.
- `File not found`: path, case sensitivity, or symlink.

Fixes must target the exact root cause; never turn every error into a request to run containers as root.

## 11. Combining bind mounts, tmpfs, and named volumes in a multi-service stack

A realistic application may consist of an API, worker, and PostgreSQL:

~~~mermaid
flowchart TD
    H["Editor / source on host"] -->|"bind mount"| A["API dev container"]
    H -->|"bind mount"| W["Worker dev container"]
    V[("Named volume: deps/cache")] --- A
    V --- W
    T1[("tmpfs: /scratch API")] --- A
    T2[("tmpfs: /scratch worker")] --- W
    DB[("Named volume: pg_data")] --- PG["PostgreSQL"]
    A -->|"backend network: db:5432"| PG
    W -->|"backend network: db:5432"| PG
~~~

This diagram is architectural. When API and worker run concurrently, **do not assume** both can safely write to the same cache or dependency volume unless the tool supports concurrent access and both share the exact same architecture/versions.

One organization pattern:

| Data type | Appropriate mount | Reason |
| --- | --- | --- |
| Source edited in host editor | Bind mount, typically at project source | Two-way host/container updates |
| One service's build dependencies | Named volume or image layer | Avoids metadata-heavy operations over Desktop binds |
| Temporary files not needing persistence | Properly sized tmpfs | Reduces I/O and avoids persistent state |
| PostgreSQL data | Named volume at image's `PGDATA` | Survives container recreate |
| Read-only configuration | Read-only bind or image/config mechanism | Prevents unintended edits |
| Passwords/tokens | Compose secrets or secret manager | Avoids embedding into images or public files |
| Long-lived logs | Logging driver/collector or dedicated storage | Avoids stuffing all logs into tmpfs by default |
| Test artifacts extracted from CI | Dedicated bind source or artifact upload | Outputs remain after test containers exit |

### 11.1. Never mount real database data on tmpfs

A benchmark writing PostgreSQL data to tmpfs might look fast, yet that is **intentional data loss**: when the container stops or unmounts, data is lost. Real databases need durability, backup/restore, proper `fsync`, and recoverability.

If using ephemeral PostgreSQL strictly for integration tests, explicitly document it as disposable, seeded/reset per run, and containing no critical data. Tmpfs speed alone never proves data correctness.

### 11.2. Tmpfs does not guarantee safety of sensitive data

Even without residing in a named volume, data can still be read by authorized processes in the container, host administrators, or via memory/swap depending on configuration. Combine secrets, permissions, runtime policies, and file lifecycle; do not treat tmpfs as an encryption layer.

### 11.3. Distinguish runtime storage from build context

Bind-mounting sources during `docker compose up` is a **runtime** mechanism. Dockerfile `build.context` is a **build-time** mechanism. When CI lacks bind sources at runtime paths, you can still build an image from source and run it without runtime source bind mounts.

For production, prefer versioned, built/tested images and mount only genuinely needed data or configs rather than attaching the entire repository to running containers.

## 12. Layered mount error analysis

| Symptom | Causes to check | Resolution |
| --- | --- | --- |
| `Permission denied` creating files in `/workspace` | UID/GID, permission bits, ACLs, SELinux, read-only | `id`, `ls -ldn`, inspect `RW`, match user/group |
| Host files become root-owned after container runs | Container process runs as root on Linux bind mount | Choose matching `user`; fix ownership narrowly if needed |
| `/cache` denies writes from user 1000 | New named volume is root-owned | Controlled init container/entrypoint sets ownership |
| `/scratch` denies non-root writes | Incompatible tmpfs mode/ownership | Inspect mount mode; declare appropriate tmpfs mode |
| Source files missing inside container | Wrong bind source, remote Docker context, mount obscures path | `docker compose config` and container `.Mounts` |
| Config file turns into empty directory | Short syntax bind may auto-create missing source path | Create exact file; use long syntax `create_host_path: false` |
| Source code updates yet app does not reload | File-sharing watcher events delayed or wrong watch path | Verify contents inside container, watcher, and polling |
| `npm install`/test suite extremely slow on Desktop | Heavy small-file operations across bind mount | Move dependencies/caches to named volumes; measure before/after |
| Windows/WSL `/mnt/c` slow | I/O across Windows filesystem/file-sharing layer | Test source inside WSL Linux filesystem |
| `chmod` in container behaves unlike native Linux | Host ACLs, Desktop sharing, or mount policy | Inspect host filesystem and Docker Desktop permission mapping |
| Same Compose fails ownership in CI | Runner UID/GID differs from developer or rootless daemon | Pass user/group per environment; controlled volume init |
| File vanishes after recreate | Stored in tmpfs/container writable layer or changed bind source | Inspect `.Mounts`, source/target, and lifecycle |
| Named volume exists yet cache is empty | Different project name, volume source, or init wiped data | `docker volume ls/inspect`, project name, logs |
| Still blocked despite `:Z` | SELinux labeling/policy, ownership, or different Engine | Check audit logs and environment-specific SELinux semantics |
| Unusual RAM spike | Unbounded tmpfs or application cache | Cap tmpfs size, monitor memory, tune workload |
| Database slow or broken when bind-mounted on Desktop | File-sharing latency and semantics unsuitable | Use named volume for database; test backup and restore |
| "Fixed" error with `privileged` | Overly broad system privileges | Remove `privileged`; diagnose specific mount/UID/GID/LSM error |

### Concise diagnostic chain

~~~text
Identify failing file/path and operation type (read/write/execute)
                         │
                         ▼
docker context show + docker compose config
                         │
                         ▼
docker compose ps -q dev → docker container inspect .Mounts
                         │
                         ▼
docker compose exec dev id + ls -ldn TARGET
                         │
                         ▼
Check host owner/ACL/SELinux, Docker Desktop, or WSL path
                         │
                         ▼
Test reading/writing a small file and check runtime watcher
                         │
                         ▼
If performance is the issue: measure I/O then adjust mount strategy
~~~

Never change mounts, `user`, networks, and Dockerfile all at once and declare it "fixed": change one variable at a time to identify the true cause.

## 13. CI and reproducibility: designing across execution environments

### 13.1. What should stay consistent

A pipeline running the same codebase should record:

- Docker context/Engine and OS/container runtime.
- Compose plugin version.
- Image tag/digest and container platform.
- Project/volume names, mount paths, and `bind`/`volume`/`tmpfs` types.
- UID/GID used by container processes.
- How directories/volumes are provisioned and cleanup policy.
- Which environment variables Compose interpolates.
- Which read/write/healthcheck tests run.

**Do not force CI to match every physical laptop path.** What matters is verified functionality and permissions, while filesystem-sharing mechanics may differ.

### 13.2. Avoid runtime bind sources in CI when unnecessary

In CI, you can build an image from checked-out source and run that image; dependencies live in build layers or standardized caches, and test artifacts are uploaded separately. This avoids Windows/macOS bind-mount speed bottlenecks and host permission discrepancies.

When tests genuinely need bind sources:

- Use deterministic project paths on the runner/Engine.
- Ensure paths exist before invoking Compose.
- Do not assume shell UID/GID matches host permissions under rootless or Desktop setups.
- Verify paths, mounts, and permissions with a brief read/write probe before long test suites.
- Isolate Compose project/volume names per job to prevent state collisions.
- Never delete volumes or bind paths owned by other jobs.

### 13.3. Separate caches from critical data

When clearing caches to debug CI, do not simultaneously wipe database named volumes containing data that must be kept. `docker compose down -v` can delete project named volumes; it is not the default cure for permission or watcher bugs.

For stateful production/QA, test backup/restore independently. A named volume surviving recreate does not guarantee data is uncorrupted, undeleted, or portable across Docker Engines.

## 14. Mount and permission decision checklist

| Question | Decision or check |
| --- | --- |
| Need to edit files directly from a host editor? | Consider a bind mount |
| Is the data small-file-heavy dependencies/build cache? | Consider a named volume or image layer |
| Are files needed only for the container's lifetime? | Consider tmpfs with proper size limit and mode |
| Must data survive container recreate? | Do not use tmpfs; use named volume or stable bind source |
| Does the bind source already exist? | `create_host_path: false` and verify path |
| Which UID/GID runs the app? | `docker compose exec ... id` |
| What are source owner/group/mode? | `ls -ldn`, plus ACL/SELinux where applicable |
| Do rootless/user namespaces apply? | Check Engine settings and ID mapping |
| Are there sensitive files? | Narrow mounts, use read-only/secret managers |
| Using macOS/WSL/remote Engine? | Verify file sharing and actual source path |
| Does the file watcher respond properly? | Edit file, read inside container, verify watcher |
| Have slow I/O claims been measured? | Measure real workload before changing storage architecture |
| Are tmpfs limits set properly? | Size, mode, memory pressure, and lifecycle |
| Can CI run jobs in parallel? | Isolate projects/volumes/caches per job |
| Are backups/restores tested for critical data? | Practice restores regularly; never treat volumes as backups |

This checklist helps avoid three extremes: **mounting the whole repo into every container**, **running root/privileged to bypass permissions**, or **putting everything into tmpfs just because a benchmark looked fast**.

## 15. Self-check questions and exercises

**Exercise 1 — Storage and lifecycle.** Compare files in `/workspace` (bind), `/cache` (named volume), and `/scratch` (tmpfs). On container recreate, which ones can preserve data? Which is suitable only for temporary data?

**Exercise 2 — UID/GID.** On Linux, a host directory is owned by UID 1001, group 1001, mode `0755`. The container runs as UID 1000, GID 1000. Why can't it create files? Propose two safer alternatives to `chmod -R 777`.

**Exercise 3 — Root-owned files.** Why can a container running as root create root-owned files inside a bind mount on native Linux? How do you inspect and prevent this in development workflows?

**Exercise 4 — WSL 2.** Running a Linux container with source at `/mnt/c/Users/...`, a test suite opening thousands of small files is slow. Where would you try moving the source, and what would you re-measure?

**Exercise 5 — Desktop file sharing.** Why does `chmod` or `chown` appearing differently on macOS Docker Desktop not necessarily mean `compose.yaml` is wrong? Which layers would you inspect before modifying the Dockerfile?

**Exercise 6 — Named volume for dependencies.** Explain why mounting `/app` from host and separately mounting `/app/node_modules` with a named volume can reduce I/O overhead on Docker Desktop. What should you watch out for with native binaries and lockfile updates?

**Exercise 7 — Tmpfs write permissions.** A non-root worker needs to write temporary files in `/scratch`. Write long-syntax tmpfs with a 64 MiB size and appropriate mode; state the risks of leaving size unlimited.

**Exercise 8 — Lab practice.** Create the files in section 9, run `id`/`ls -ldn`, write all three markers, and run the benchmark. Record how your machine's results differ from the illustrative output; do not treat sample timings as real measurements.

**Exercise 9 — Recreate.** After `up --force-recreate dev`, inspect all three markers. Why do bind and named volumes normally retain data while tmpfs does not? How do you verify the container truly changed ID?

**Exercise 10 — SELinux.** UID/GID and mode match, yet a bind mount still reports permission denied on an SELinux host. State how to verify and why `:Z` or `:z` must be used intentionally rather than blindly applied to shared host folders.

**Exercise 11 — Remote Engine.** `./workspace/bench.py` exists on your laptop, yet Compose targets a remote Docker context. Why isn't the file guaranteed to appear in the container? Propose alternatives to runtime source bind mounts for deployment.

**Exercise 12 — Watcher.** The host file changed and `cat` inside the container shows the new content, yet the app has not reloaded. Where could the issue lie? When is polling an option, and what is its cost?

**Exercise 13 — Security.** Someone suggests mounting `/var/run/docker.sock` into the container and enabling `privileged` to fix source permission errors. Why does that introduce severe risk without addressing the actual cause?

**Exercise 14 — Database storage.** A team wants to switch PostgreSQL's data directory from a named volume to tmpfs because benchmarks are faster. Critique this against durability, recreate, backup/restore, and access permissions.

**Exercise 15 — CI strategy.** Design a workflow covering checkout, build, mount checks, tests, artifact collection, and cleanup without relying on arbitrary developer laptop source paths or UID/GIDs.

**Completion criteria:** You can read `id`, `ls -ldn`, and container `.Mounts`; distinguish permission errors from slow file sharing; design source bind + dependency volume + temp tmpfs layouts; verify markers across recreate; and explain Linux/macOS/Windows-WSL/remote Engine differences without relying on `chmod 777` or `privileged`.

## Conclusion

Bind mounts let containers work directly with source code from the host, yet **UID/GID permissions, ACLs, SELinux, and filesystem-sharing layers** can cause the same Compose file to behave differently across Linux, macOS Docker Desktop, Windows/WSL 2, and CI. Named volumes generally suit dependencies or persistent data; tmpfs fits temporary data within memory limits; the container writable layer is not long-term storage. Instead of unconditionally widening permissions, **inspect mounts, check users and owners, run real read/write probes, and measure workloads**, then choose the right mix: matching user/group, narrow bind sources, named volumes for caches, tmpfs for scratch, read-only configs, and networks/secrets/healthchecks as needed. This approach keeps Docker Compose development and integration-testing environments reproducible, efficient, and straightforward to troubleshoot.
