# Bind Mount Performance and File Change Notification Mechanisms Across Desktop VMs

In the **CPU Architecture and Operating System Compatibility** chapter, this lesson explains why bind-mounting a Windows or macOS filesystem into a Linux container on Docker Desktop can be slower than bind mounts on native Linux, and why file-watching tools sometimes miss change events. Docker Desktop runs Linux containers inside a Linux VM; the path between the host filesystem and the VM filesystem goes through a file-sharing layer, so reads/writes, metadata lookups, and change notifications incur different costs.

The **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications through images, layers, runtime, namespaces, and cgroups, while distinguishing containers from virtual machines. Learners practice building, distributing, and running images, managing networking, storage, resources, security, and deployment lifecycles. Understanding bind mount paths helps place source code, caches, and data effectively; understanding file notifications helps configure reliable hot reload and watchers across platforms.

## 1. How Do Bind Mounts Work Through Docker Desktop?

On native Linux, Docker Engine runs on the same kernel as the host. A bind mount typically maps a host path directly into the container's mount namespace. On Docker Desktop, Linux containers run inside a Linux VM. Paths on Windows/macOS filesystems must be shared into the VM through a file-sharing/virtualization layer managed by Docker Desktop.

```mermaid
flowchart LR
    HOST[Windows / macOS filesystem]
    SHARE[Desktop file-sharing layer]
    VM[Linux VM filesystem view]
    CONTAINER[Container mount namespace]
    APP[Application / file watcher]
    HOST <--> SHARE
    SHARE <--> VM
    VM <--> CONTAINER
    CONTAINER <--> APP
```

When a container reads or writes a file in a bind mount:

1. The application invokes syscalls such as `open`, `stat`, `read`, `write`, `rename`, or `fsync`.
2. The Linux kernel processes the mount path inside the VM/container.
3. If the data resides on a host-shared filesystem, the request traverses the file-sharing layer.
4. Docker Desktop forwards the operation to the host filesystem and returns the result to the VM.

Backend specifics depend on the operating system, Docker Desktop version, and virtualization configuration. macOS historically used mechanisms like osxfs and gRPC-FUSE and currently offers backends such as VirtioFS depending on version/configuration. Windows with WSL2 can use the Linux filesystem inside the WSL VM or share Windows paths through the integration layer. Do not assume every machine uses the same protocol or exhibits identical performance.

## 2. Why Can Bind Mounts Be Slow?

The cost does not lie solely in transferring file bytes. Many application development workloads perform massive numbers of small filesystem operations.

### 2.1. Data I/O vs. Metadata I/O

- **Data I/O:** reading or writing file contents, such as reading a large log file or writing an archive.
- **Metadata I/O:** looking up filenames, directories, permissions, owners, timestamps, sizes, symlinks, and existence checks.

A build tool might scan tens of thousands of small files, check timestamps, read package metadata, and resolve dependencies. Even if total data volume is small, the number of syscalls and round trips through the file-sharing layer can be huge.

Metadata-sensitive workloads typically include:

- Package managers installing dependencies with many small files.
- Compilers/build tools scanning source trees and checking timestamps.
- IDE language servers and indexers.
- Test runners discovering test files and reading fixtures.
- File watchers monitoring deep directory trees.
- Git status/diff on repositories with many files.

Reading one large file sequentially may achieve acceptable throughput while running `stat` across thousands of files remains slow. Thus, measuring large-file copy speed alone is insufficient to evaluate bind mounts for development projects.

### 2.2. VM Round-Trip Overhead

Host filesystem operations must cross the VM boundary and file-sharing layer. Each small operation adds communication latency. Workloads with many sequential syscalls, frequent open/close cycles, or repeated metadata queries suffer more noticeably.

### 2.3. Synchronization and Caching

File-sharing layers may use caches to reduce host accesses. Caching speeds up repeated reads yet must preserve consistency when both host and container modify files. Operations such as atomic renames, permission changes, or continuous file writes can behave differently depending on the backend.

Do not assume caching always makes every operation faster. Write-heavy workloads requiring immediate synchronization or frequent file replacements experience different overhead than read-heavy repetitive workloads.

### 2.4. Antivirus, Indexers, and Host Sync Tools

Windows Defender/antivirus, macOS Spotlight, search indexers, backup clients, and cloud sync clients may scan or watch the exact same directory tree. When Docker Desktop simultaneously accesses many files in that tree, total filesystem contention increases. Exclude directories from antivirus/indexers only per organizational security policy; never disable system-wide protection solely to improve benchmarks.

## 3. Distinguishing Storage Locations in Docker Desktop

Not every mount follows the same path or serves the same purpose.

| Data Type | Common Suitable Storage | Reason |
|---|---|---|
| Source code edited from host IDE | Bind mount from project folder | Both host and container see live source edits |
| Large dependency trees like `node_modules` | Named volume inside Linux VM | Avoids tens of thousands of dependency files crossing host file sharing |
| Build caches / package caches | Named volume or BuildKit cache mount | Keeps caches close to Linux build/runtime and reuses across runs |
| Database data | Named volume or suitable storage | Avoids database I/O over shared host folders and persists across recreates |
| Output files needed by host | Narrow bind mount for output folder | Allows host to read artifacts generated inside the container |
| Temporary data | Container filesystem or tmpfs as needed | No long-term synchronization with host required |

Named volumes are managed by Docker and normally reside inside Docker Engine/VM storage. When containers access a named volume, filesystem operations remain inside the Linux VM, avoiding round trips to the host filesystem. In trade-off, the host does not see the volume as an ordinary project folder without appropriate tools or export mechanisms.

## 4. Windows and WSL2: Where Should Source Code Live?

With Docker Desktop using the WSL2 backend, keep source code frequently accessed by Linux containers inside the WSL distribution's Linux filesystem, such as:

```text
/home/dev/projects/orders-api
```

Then run the Docker CLI from the WSL shell and bind-mount that Linux path. This generally avoids routing every file operation through the sharing layer from a Windows drive into the Linux VM.

Conversely, a project located at:

```text
/mnt/c/Users/dev/projects/orders-api
```

is stored on the Windows filesystem and accessed from Linux via DrvFS/WSL integration. For small-file, metadata-heavy workloads, this path is typically slower than WSL's internal Linux filesystem.

### 4.1. Example Running Compose from WSL

```bash
cd ~/projects/orders-api
docker compose up -d
```

The Compose file can bind-mount the current directory:

```yaml
services:
  api:
    build: .
    working_dir: /workspace
    volumes:
      - .:/workspace
```

When `.` resides under `/home/...` inside WSL, the source tree lives on a Linux filesystem. Use an editor supporting WSL integration/remote development to open folders directly inside the distribution rather than copying source back and forth between filesystems.

### 4.2. When Windows Applications Must Edit Source

You can open WSL-stored source using an editor supporting WSL remote mode. The UI runs on Windows while file operations and extensions/tooling execute inside WSL. This keeps source on the Linux filesystem and reduces `/mnt/c` access.

If workflow constraints force source onto a Windows drive, measure the actual workload, narrow bind mounts, and place dependencies/build caches in named volumes. Do not relocate critical data based purely on generic benchmarks.

### 4.3. Distinguishing Windows Paths and WSL Paths

- `C:\Users\dev\projects\app` is a Windows path.
- `/mnt/c/Users/dev/projects/app` is a Linux path accessing the C drive via WSL.
- `/home/dev/projects/app` is a path on WSL's Linux filesystem.

When running the Docker CLI from PowerShell, Docker Desktop accepts Windows paths. When running from a WSL shell, the Docker CLI typically expects Linux paths. Avoid mixing both path styles within the same Compose overrides unnecessarily.

## 5. macOS: Shared Filesystems and VirtioFS

On macOS, Docker Desktop runs a Linux VM and shares host directories into the VM. VirtioFS is one of the modern file-sharing backends offered by Docker Desktop on supported versions/configurations; older mechanisms like gRPC-FUSE or osxfs may appear in legacy setups.

Performance depends on:

- Active file-sharing backend.
- Docker Desktop/macOS version and host filesystem type.
- Number of files, directory tree depth, and metadata access patterns.
- Caches, antivirus/endpoint security, and sync tools.
- Number of watchers and file event frequency.

No single performance number applies universally across all projects. For source code, bind mounts remain convenient because host editors reflect changes immediately. For dependency trees, build caches, and database data, named volumes are generally better.

### 5.1. Checking the File-Sharing Backend

Open Docker Desktop Settings and inspect Resources/File sharing or Virtual Machine/Filesystem depending on version. Menu names and backends vary across releases. Record the active backend before benchmarking so results remain comparable.

When switching backends, stop workloads per Docker Desktop guidance and re-verify mounts, permissions, symlinks, and file notifications. Do not switch backends while containers are actively writing critical data.

## 6. File Change Notification Mechanisms

Development applications often use file watchers to trigger rebuilds, page reloads, or tests on source edits. On Linux, many libraries rely on `inotify` to receive events such as:

- `IN_CREATE`: file/directory created.
- `IN_MODIFY`: file contents modified.
- `IN_CLOSE_WRITE`: file closed after writing.
- `IN_MOVED_FROM` and `IN_MOVED_TO`: file/directory moved/renamed.
- `IN_DELETE`: file/directory deleted.
- `IN_ATTRIB`: metadata/permissions changed.

When source lives on the host filesystem and is bind-mounted into a Linux VM, edits made by a host editor must be forwarded by the file-sharing layer as events observable by the Linux kernel inside the VM/container. Event mapping depends on the backend and platform; not every host operation translates identically to native Linux filesystem operations.

```mermaid
sequenceDiagram
    participant Editor as Host editor
    participant FS as Host filesystem
    participant Share as Desktop file-sharing
    participant VM as Linux VM / inotify
    participant App as Watcher inside container
    Editor->>FS: Write or rename source file
    FS->>Share: Host filesystem event
    Share->>VM: Translate/forward change notification
    VM->>App: inotify event (if forwarded)
    App->>App: Rebuild / reload / test
```

If events are not forwarded, arrive delayed, or the watcher monitors the wrong directory, the application may fail to reload even though file contents inside the container changed.

## 7. Why Can File Watchers Miss Events?

### 7.1. Events Not Forwarded as Expected

The file-sharing backend may sync file contents properly without forwarding every notification type expected by the in-container watcher. As a result:

- Reading the file shows updated contents, yet the watcher receives no event.
- Events arrive later than editor saves.
- Atomic saves (writing a temp file then renaming) emit a different event sequence than direct overwrites.
- Certain rename/delete or metadata changes are not handled as expected by the application.

### 7.2. Watchers Monitoring Only Certain Directories

Watchers may be configured to ignore `node_modules`, `dist`, generated folders, or paths outside the workspace. If edits occur inside an ignored folder, receiving no reload event is expected behavior.

### 7.3. inotify Limits

Linux limits the number of watches and instances. In large projects, watchers may hit `ENOSPC` errors even when disk space remains. This can indicate exhausted inotify quota rather than a full disk.

Check inside the Linux environment where the watcher runs:

```bash
cat /proc/sys/fs/inotify/max_user_watches
cat /proc/sys/fs/inotify/max_user_instances
```

If adjustments are needed, tune according to your distribution and Docker Desktop/WSL2 guidance; do not raise limits indefinitely. First, reduce watched files, exclude generated directories, and close unused dev processes.

### 7.4. Watchers Lacking Support for Shared Filesystem Semantics

Some watchers/libraries pick native backends based on OS or filesystem. Inside Linux containers they select inotify, even though source resides on a filesystem shared from Windows/macOS. When event bridging falls short, the watcher may require polling mode.

## 8. Polling: An Alternative to Native File Notifications

Polling means the watcher periodically checks timestamps, metadata, or file contents instead of waiting for filesystem events.

Conceptual illustration:

```text
Every 500 ms:
  scan watched paths
  compare metadata or file state
  if differences exist, emit change event to application
```

Polling typically detects host edits even when native notifications are not forwarded, at the cost of repeated scanning.

### 8.1. Pros and Cons

| Criterion | Native Event Watcher | Polling Watcher |
|---|---|---|
| Change detection | Driven by filesystem events | Periodic scanning |
| Latency | Usually low when events forward properly | Depends on poll interval |
| CPU/metadata I/O | Usually lower when idle | Increases with file count and scan frequency |
| Shared filesystem compatibility | Can be limited by event forwarding | Usually works if metadata is readable |
| Risk of missed events | Occurs if backend fails to forward | Can miss rapid edits if comparison logic misses changes |

Polling is not always faster or strictly more accurate. Too short an interval spikes CPU and metadata I/O; too long an interval slows hot reload. Choose an interval matching project size and responsiveness needs.

### 8.2. Enabling Polling by Framework

Environment variable names depend on the watcher/framework. Example for Chokidar-based apps:

```yaml
services:
  frontend:
    image: example/frontend-dev:latest
    environment:
      CHOKIDAR_USEPOLLING: "true"
      CHOKIDAR_INTERVAL: "500"
    volumes:
      - .:/workspace
    working_dir: /workspace
    command: npm run dev
```

Other examples may use `WATCHPACK_POLLING=true` for Watchpack-based toolchains. These variables are not universal Docker settings; check documentation for your framework/bundler version.

### 8.3. Reducing Polling Overhead

- Watch only required source directories.
- Exclude `node_modules`, `.git`, `dist`, `build`, coverage, and caches if the watcher does not need them.
- Pick an interval large enough to curb metadata scans while keeping reload responsive.
- Avoid running multiple dev servers scanning the same large directory tree simultaneously.
- Place dependency trees in named volumes instead of host bind mounts.
- Use native events when the backend is reliable; enable polling only with evidence that event forwarding is failing.

Note: `.dockerignore` controls the build context sent to Docker builds; it does not automatically filter file watchers or runtime bind-mount contents. To make watchers ignore directories, configure ignore rules in the watcher/tool itself.

## 9. Optimized Compose Configuration for Source and Dependencies

A common pattern for Node.js dev containers is bind-mounting source while placing `node_modules` in a named volume:

```yaml
services:
  frontend:
    image: node:22-bookworm
    working_dir: /workspace
    command: npm run dev -- --host 0.0.0.0
    ports:
      - "127.0.0.1:5173:5173"
    volumes:
      - type: bind
        source: .
        target: /workspace
      - type: volume
        source: node-modules
        target: /workspace/node_modules

volumes:
  node-modules:
```

The source bind mount lets the host editor update files seen by the container. The nested named volume at `/workspace/node_modules` shadows the dependency path inside the bind mount and keeps dependencies inside Docker Engine/VM storage.

When `package-lock.json` changes, reinstall dependencies inside the volume:

```bash
docker compose run --rm frontend npm ci
```

If switching Node major versions or architectures, consider recreating the dependency volume because native modules may have been built for a different runtime/platform. Do not share dependency volumes across unrelated projects or incompatible runtime versions.

## 10. Named Volumes for Databases and Build Caches

### 10.1. Database Data

Do not place database data directories on bind mounts from Windows/macOS drives merely to view files on the host. Databases execute heavy fsync, locking, metadata, and random I/O operations; shared filesystems may exhibit different performance and consistency semantics than native Linux filesystems.

Example:

```yaml
services:
  db:
    image: postgres:16
    volumes:
      - db-data:/var/lib/postgresql/data

volumes:
  db-data:
```

Named volumes are generally better suited for databases in Docker Desktop. Use database backup/restore tools to migrate data; never copy live database directories directly across filesystem backends.

### 10.2. Build Caches

BuildKit cache mounts can retain package caches inside the build environment:

```dockerfile
RUN --mount=type=cache,target=/root/.npm \
    npm ci
```

Cache mounts are managed by the builder and reuse data across compatible builds. They differ from runtime source bind mounts. Understand the scope and retention policy of your builder's caches.

## 11. Consistency Options and Version Limitations

In older Docker Desktop workflows, suffixes like `:consistent`, `:cached`, and `:delegated` were used to express consistency expectations between host and container, especially on macOS.

Historical syntax example:

```yaml
volumes:
  - ./src:/workspace:cached
```

Do not treat these suffixes as universal speedups. Their meaning and support depend on Docker Desktop version, file-sharing backend, and platform. Modern backends may ignore them or behave differently from older expectations.

Before using them:

- Check Docker Desktop documentation for your exact version.
- Determine whether the application tolerates eventual consistency.
- Check how quickly host and container concurrent edits become visible.
- Benchmark with real workloads and verify no data loss occurs.

Do not apply `:delegated` to databases or data requiring strict consistency merely because an old article suggested it.

## 12. File Synchronization Instead of Continuous Bind Mounts

In some workflows, source can be synced into the container instead of sharing the entire directory tree via bind mounts. Docker Compose Watch (in supporting Compose versions) can watch host files and sync or rebuild/restart services by rule.

Conceptual example:

```yaml
services:
  web:
    build: .
    develop:
      watch:
        - action: sync
          path: ./src
          target: /app/src
          ignore:
            - node_modules/
        - action: rebuild
          path: package.json
```

Compose Watch schema and behavior depend on the Docker Compose version. Check `docker compose watch --help` and corresponding docs. Syncing reduces the need to bind-mount the full repository, though you must define which files sync, which trigger rebuilds, and how deletes/renames behave.

Alternatives include dedicated file-sync tools or remote development inside a Linux VM/WSL. Each choice trades off latency, consistency, setup complexity, and editor experience.

## 13. Diagnosing Bind Mount Performance

Do not switch backends or turn on polling before identifying the bottleneck. A measurement workflow may include:

1. Record OS, Docker Desktop version, file-sharing backend, and WSL2/VM mode.
2. Note whether the source path sits on the host filesystem or an internal Linux filesystem.
3. Identify the slow workload: build, package install, test discovery, Git status, watcher, or database I/O.
4. Measure the exact same workload on the current bind mount vs. a named volume/native Linux filesystem where possible.
5. Compare cold runs and warm runs to separate caching effects.
6. Observe CPU, memory, disk activity, and file access counts.
7. Try narrowing mounts or moving dependencies/caches to named volumes.
8. Re-measure and document changes under identical test conditions.

### 13.1. Basic Observation Commands

```bash
docker stats
docker inspect <container-name> --format '{{json .Mounts}}'
docker compose config
```

Check file count and metadata speed inside the container:

```bash
time find /workspace -type f | wc -l
time find /workspace -type f -exec stat -c '%n %s' {} \; >/dev/null
```

These commands can generate significant load on large trees; run them only in lab environments or permitted windows. On macOS, `stat` uses different options from GNU `stat`; the example commands apply inside Linux containers.

### 13.2. Controlled Benchmarking

Compare two locations using the same representative operation:

- Build a project with the exact same dependency lockfile.
- Run test discovery on the exact same test suite.
- Count and stat the exact same set of files.
- Install dependencies from the exact same lockfile, distinguishing cold vs. warm caches.

Record duration, CPU, disk activity, file counts, and cache state. Never compare a cold run on a bind mount against a warm run on a named volume to claim a percentage speedup.

## 14. Diagnosing File Notifications and Hot Reload

### 14.1. Check Whether Files Actually Update Inside the Container

Inside the container:

```bash
stat /workspace/src/App.tsx
cat /workspace/src/App.tsx
```

Edit the file in your host editor and read it again. If contents do not change, the issue lies in mount/path/sync or caching, not the watcher.

### 14.2. Test inotify Directly

If the image includes `inotify-tools`, run:

```bash
inotifywait -m -r \
  -e create,modify,close_write,move,delete,attrib \
  /workspace/src
```

Then edit a file on the host and watch whether events appear. If file contents update without events, test creating a new file, direct overwrite, and atomic rename to distinguish operation types. If events appear yet the app fails to reload, check watcher ignore rules and dev server logic.

Not every image ships `inotifywait`; install it in a dev image or attach a temporary diagnostic container with appropriate read-only mount permissions.

### 14.3. Check inotify Limits

```bash
cat /proc/sys/fs/inotify/max_user_watches
cat /proc/sys/fs/inotify/max_user_instances
```

Look for `ENOSPC`, `too many open files`, or watcher creation failures in logs. `ENOSPC` can mean exhausted watch quota even when disk is free. Reduce watched files or raise limits per OS guidance if truly needed.

### 14.4. Enable Polling as a Diagnostic Test

If native events do not arrive despite readable file changes, enable polling temporarily. If hot reload starts working, the issue likely involves event forwarding or the watcher backend. Polling can serve as a temporary or stable workaround for that environment, provided CPU usage is measured and a suitable interval is chosen.

## 15. Watcher Configuration by Tool

No single polling variable applies to every framework. Common examples:

| Tool/Library | Common Configuration | Notes |
|---|---|---|
| Chokidar | `CHOKIDAR_USEPOLLING=true` and `CHOKIDAR_INTERVAL` | Depends on version and how app initializes Chokidar |
| Watchpack | `WATCHPACK_POLLING=true` or watcher polling config | Used in some Webpack toolchains |
| Vite | `server.watch.usePolling` in config | Check API for your Vite version |
| nodemon | `--legacy-watch` or matching polling option | Can raise CPU; check nodemon docs |
| Jest/watch mode | Depends on runner watcher and options | Test runners may have their own watch mechanism |

Example Vite config:

```javascript
import { defineConfig } from 'vite';

export default defineConfig({
  server: {
    watch: {
      usePolling: true,
      interval: 500,
    },
  },
});
```

This applies to toolchains supporting these options. Verify actual schema/config versions before applying. Do not enable polling across an entire repository if only one directory needs watching.

## 16. Distinguishing .dockerignore, Bind Mounts, and Watcher Ignore

These three mechanisms serve distinct purposes:

- `.dockerignore` excludes files from the build context during `docker build`/Compose builds.
- Bind mounts determine which host folders/files appear inside the container at runtime.
- Watcher ignore rules determine which paths the dev server skips watching.

Example `.dockerignore`:

```text
node_modules
.git
dist
coverage
.cache
```

This reduces data sent in the build context, yet if Compose mounts `.:/workspace`, the container still sees those directories via the bind mount. To stop watchers from scanning them, configure watcher ignore rules; to avoid mounting them, adjust mount layout or sync rules.

## 17. Common Issues and Resolutions

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `npm install` or package installs are very slow | Dependency tree with many small files on host bind mount | Place `node_modules`/package caches in named volumes |
| Builds/tests slow with source on `C:` in WSL2 | Source sits on Windows filesystem crossing sharing layer | Move project to `/home/...` inside WSL filesystem if workflow permits |
| Container reads new file yet hot reload never triggers | Host events not forwarded or watcher drops events | Check inotify; test polling and measure CPU |
| Polling drives high CPU | Interval too short or watcher scans too many files | Increase interval, ignore generated/dependency folders, reduce watchers |
| Watcher reports `ENOSPC` with free disk space | Exhausted inotify watch/instance quota | Check max_user_watches/instances and watcher count |
| Named volume misses host file edits | Named volume is isolated from host source path | Bind-mount source or use a suitable sync tool |
| File permissions differ between host and container | UID/GID mapping or filesystem semantics differ | Check `id`, `stat`, mount options, and container user |
| Saving via rename does not trigger reload | Watcher/backend handles renames unexpectedly | Watch `move` events, watch parent directory, or use polling |
| Switching file-sharing backend does not help | Bottleneck is in build tool, CPU, dependency network, or antivirus | Profile stages and workload |
| Database slow on Desktop bind mount | Random I/O, fsync, and metadata overhead over shared filesystem | Use a named volume or dedicated database service |
| `.dockerignore` does not reduce watcher scanning | `.dockerignore` affects only build context | Configure watcher ignore or narrow runtime mounts |

## 18. Lab Exercise: Comparing Bind Mounts and Named Volumes

Perform this in a lab project without production data.

### 18.1. Prepare a Source Tree

Create a source folder with a representative file count for your project, such as a few thousand small files. Record file count and total size. Avoid creating millions of files on a workstation without evaluating disk capacity and cleanup time.

### 18.2. Run Workload on a Bind Mount

```yaml
services:
  bench-bind:
    image: alpine:3.21
    working_dir: /workspace
    volumes:
      - ./sample-project:/workspace
    command: sh -c 'time find . -type f | wc -l'
```

Run:

```bash
docker compose run --rm bench-bind
```

Record the timing and repeat to distinguish cold vs. warm caches.

### 18.3. Run Workload on a Named Volume

Create a named volume and populate it with the exact same files via a controlled copy step. Then run the exact same `find` command inside the volume. Ensure file counts and contents match before comparing.

### 18.4. Test File Notifications

In a container with `inotifywait`, monitor `/workspace`. Create, modify, and rename files from the host. Record which event types arrive and relative latency. Enable polling in a dev server watcher and compare reliability, CPU usage, and reload time.

### 18.5. Test Source Location on Windows/WSL2

If using Windows with WSL2, compare the same workload under `/mnt/c/...` vs. `~/...` inside WSL's Linux filesystem. Keep image, CPU/memory allocations, file counts, and cache state constant. Do not draw universal conclusions for all projects from a single run.

## 19. Development Environment Optimization Checklist

- Identify the Docker Desktop backend and actual source path.
- On WSL2, prefer keeping source in the Linux filesystem if containers perform heavy metadata I/O.
- Bind-mount only source code being edited; avoid mounting entire home directories or drives unnecessarily.
- Place dependency trees, build caches, and database data in named volumes or suitable storage.
- Measure representative workloads including package install, build, test, Git, and file watchers.
- Verify file contents update before investigating watchers.
- Test native events with tools like `inotifywait` when possible.
- Distinguish event-forwarding issues from inotify quotas and watcher ignore rules.
- Enable framework-level polling when needed; tune intervals and ignore rules to control CPU.
- Do not confuse `.dockerignore` with bind mounts or watcher ignore rules.
- Use consistency suffixes only per exact version/backend documentation.
- Check permissions/UID/GID and Docker Desktop shared-folder restrictions.
- Re-measure after every change while keeping benchmark conditions consistent.

## 20. Conclusion

Bind mounts from a host filesystem through the Docker Desktop VM traverse a file-sharing layer, making small-file and metadata-heavy workloads slower than on native Linux filesystems. On Windows/WSL2, storing source inside the distribution's Linux filesystem generally reduces overhead compared to `/mnt/c` for metadata-heavy projects. On macOS, performance depends on the file-sharing backend and workload; source code works well on bind mounts, while dependencies, build caches, and database data generally fit named volumes better.

File watchers inside Linux containers rely on host filesystem events forwarding through the sharing layer into the VM. When events are delayed or dropped, verify file contents, inotify, watcher ignore rules, and quotas first; polling is an alternative that improves reliability at the cost of CPU and metadata I/O. Choosing storage locations and watch mechanisms based on actual workloads, running controlled measurements, and verifying consistency keep Docker Desktop environments both productive and stable.
