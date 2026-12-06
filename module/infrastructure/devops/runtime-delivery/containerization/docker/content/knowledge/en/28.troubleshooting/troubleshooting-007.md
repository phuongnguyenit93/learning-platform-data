# Permission Denied Errors When Running Containers or Writing Data

## Objectives and Context

In the **Troubleshooting and Diagnostics** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, learners apply Docker Engine, image, container, network, volume, Dockerfile, BuildKit, and Docker Compose knowledge to resolve operational failures. A very common symptom is **`permission denied`**. Yet this message **does not pinpoint a single cause**:

- Docker CLI cannot connect to the Docker daemon because the Unix socket rejects it.
- Docker Engine creates the container, yet the runtime cannot execute `ENTRYPOINT`, a script, or a binary.
- The process starts, yet `open`, `mkdir`, `rename`, `chmod`, `chown`, port binding, or resource access is denied by the OS.
- A directory built with the right ownership inside the image is **masked by a bind mount or volume**.
- The root filesystem is mounted **read-only**, tmpfs hit quota, a secret mount forbids writes, or SELinux/AppArmor/seccomp/user namespaces alter effective privileges.
- The Docker client runs on a different machine than the Docker daemon; the operator is inspecting permissions on the **wrong host path**.

**One error string can occur at many layers**, so the first instinct must be identifying **who performs the action, what action, on which resource, and which mechanism denies it**. Switching `user: root`, adding `--privileged`, running `chmod -R 777`, or disabling SELinux just to silence the error can create a far worse vulnerability than the original bug.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **`EACCES` (permission denied), `EPERM` (operation not permitted), `EROFS` (read-only file system), `ENOENT` (no such file), `ENOEXEC` (exec format error)** and their symptoms in Docker.
2. Use `docker context show`, `docker version`, `docker compose ps/logs/config`, `docker inspect`, and read-only in-container checks to locate the **fault layer**.
3. Identify **UID/GID, group membership, file mode, execute bit, ACLs, mount type, read-only flags, and user namespace mapping**.
4. Resolve Docker CLI **socket** permission denials properly without opening daemon privileges recklessly.
5. Diagnose `exec ... permission denied` caused by missing execute bits, parent directories, shebangs/interpreters, CRLF, entrypoint scripts, and `noexec` mounts.
6. Separate write errors on **container writable layers**, **named volumes**, **bind mounts**, **tmpfs**, and **secret/config mounts**.
7. Understand the scope and limits of `COPY --chown`, `COPY --chmod`, Dockerfile `USER`, Compose `user:`, `group_add`, `read_only: true`, and BuildKit cache mounts.
8. Recognize the effects of **SELinux/AppArmor/seccomp**, rootless Docker, `userns-remap`, NFS root-squash, Docker Desktop, and Windows ACLs.
9. Practice reproducing and fixing **synthetic non-sensitive failures** using least privilege without running privileged containers.
10. Build testing, rollback, data-protection, and incident workflows so permission bugs do not recur after recreate/deploy.

> **Core takeaway:** `permission denied` is the **outcome of a permission check at a specific layer**, not the name of one root cause. Trace the exact **request path and filesystem object** before applying the narrowest permission fix.

## 1. Start by Classifying the Failure

### 1.1. Four Questions to Isolate Quickly

1. **Who emitted the error?** Docker CLI, Docker daemon, OCI runtime, shell/entrypoint, application, database, BuildKit, or kernel?
2. **When did it happen?** `docker build`, `docker compose up`, `docker run`, `docker exec`, writing a file in the app, binding a port, or running a cron/job?
3. **Which resource/operation was denied?** Unix socket, executable path, bind source, volume destination, network port, process capability, device?
4. **Under which identity?** Client host user, daemon (rootful/rootless), container process UID/GID, supplementary groups, storage owner, and security policy?

Never conclude "Docker lacks write permission to the folder" from `Permission denied` alone: the fault may sit at the **host socket before container creation**, or in the **entrypoint script** before the app ever touches data.

### 1.2. Recognition by Representative Messages

| Message/symptom | Layer to check first | Do NOT infer |
| --- | --- | --- |
| `permission denied while trying to connect to the Docker daemon socket` | Docker client ↔ daemon Unix socket | Not a container DB volume error |
| `failed to create task ... exec: "...": permission denied` | OCI runtime, executable/file mode, interpreter, `noexec` mount | Does not mean Docker daemon crashed |
| `sh: ./start.sh: Permission denied` | Execute bit, path access, parent dir perms, mount flags | Not only missing `RUN chmod +x` |
| `open /app/data/report.csv: permission denied` | Process UID/GID, file/parent directory, ACL, security policy | Does not prove host source sits at `/app/data` |
| `mkdir /data/cache: read-only file system` | `read_only`, `RW` mount, volume/secret/config semantics | Do not `chown` to fix `EROFS` |
| `chown: Operation not permitted` | Ownership, capabilities, userns/rootless, NFS/root-squash, read-only mount | Does not mean `chmod 777` is valid |
| `exec format error` | Architecture, binary format, shebang/interpreter | Distinct cause from `EACCES` |
| `no such file or directory` on existing script | Shebang CRLF/interpreter path, missing dynamic loader, wrong path | Script itself isn't always absent |
| `bind: permission denied` or `operation not permitted` | Privileged port, capability, network namespace/policy | Unrelated to volume file permissions |
| `no pg_hba.conf entry`/`password authentication failed` | Database/network/authentication policy | Not Docker filesystem permissions |

Messages in this table are **representative patterns**, not output captured from a specific run. Images/OSes/kernels/drivers vary; use **actual logs and context** as evidence.

### 1.3. Distinguish OS Error Codes

| Error | Approximate meaning | Illustrative example |
| --- | --- | --- |
| `EACCES` | Subject lacks requested access or cannot traverse directory | Non-root user opens `0600` file owned by another UID |
| `EPERM` | Operation disallowed though path may exist; tied to privilege/policy | Non-root process runs disallowed `chown` |
| `EROFS` | Read-only filesystem/mount | Writing to rootfs in a `--read-only` container |
| `ENOENT` | Path/entry missing during lookup | Script shebang points to nonexistent interpreter |
| `ENOEXEC` | Executable format cannot be executed | Wrong-architecture binary or invalid executable header |
| `ENOSPC` | Out of disk space, inodes, or quota on target storage | `No space left on device`, not an ACL issue |

Exact errno values vary by **filesystem, kernel, syscall, and runtime**. The goal is **avoiding one-size-fits-all permission tweaks**.

### 1.4. First Decision Flowchart

~~~mermaid
flowchart TD
    A["Encounter permission denied / cannot execute"] --> B{"Can Docker CLI reach daemon?"}
    B -- "No" --> C["Context/Unix socket/SSH/TLS<br/>and client identity"]
    B -- "Yes" --> D{"Did container create and<br/>process launch?"}
    D -- "No" --> E["ENTRYPOINT, executable bit,<br/>shebang, file path, noexec"]
    D -- "Yes" --> F{"File/mount error?"}
    F -- "Yes" --> G["id, path mode/ACL, Mounts/RW,<br/>SELinux/AppArmor/userns"]
    F -- "No" --> H["Port/capability/device,<br/>network or application ACL"]
    C --> I["Gather evidence, apply minimal fix,<br/>re-test and rollback if needed"]
    E --> I
    G --> I
    H --> I
~~~

## 2. Evidence Collection Workflow Before Fixing

In an observable Docker environment, prefer **read-only** commands starting from client and daemon:

```bash
docker context show
docker version
docker compose version
docker compose ps -a
docker compose logs --tail 80
```

Once the failing container is identified:

```bash
# Replace CONTAINER_NAME_OR_ID with the authorized container name/ID.
docker container inspect CONTAINER_NAME_OR_ID \
  --format 'State={{.State.Status}} ExitCode={{.State.ExitCode}} User={{.Config.User}}'

docker container inspect CONTAINER_NAME_OR_ID \
  --format 'ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}'

docker container inspect CONTAINER_NAME_OR_ID \
  --format '{{json .Mounts}}'

docker container inspect CONTAINER_NAME_OR_ID \
  --format '{{json .HostConfig.SecurityOpt}}'
```

These commands **do not mutate runtime state**, though outputs can reveal internal paths and metadata. Full `docker inspect` can also expose env vars/secret references; extract only needed fields and redact when sharing tickets.

If the process is running and the image includes a shell:

```bash
# Read identity and metadata only; do not chmod/chown while diagnosing.
docker exec CONTAINER_NAME_OR_ID id
docker exec CONTAINER_NAME_OR_ID sh -c 'pwd; id; ls -ld / /app /data 2>&1'
```

**Note:** `/app` or `/data` might not exist in the image; `No such file` during inspection **is not permission denied**. Distroless images lack `/bin/sh`, `id`, `ls`, or `stat`; use host-side `inspect` or approved debug workflows rather than installing packages into production containers.

### 2.1. Do Not Accidentally Change Identity While Debugging

`docker exec` defaults to the container's configured user, yet `-u` can switch users. Testing with `-u 0` while the real app runs as UID 10001 can make `touch` succeed and hide the bug. Always record the **actual process identity** and test under the exact same UID/GID and path.

Dockerfile `USER`, Compose `user:`, and `docker exec --user` take effect at **different stages/scopes**. Running as root in a debug shell never proves a non-root production service has access.

### 2.2. Verify Effective State Instead of Guessing

A disciplined diagnostic loop:

```text
Observe original failure (timestamp, syscall/path, process identity)
    ↓
Verify image, Compose model, and runtime mount mappings
    ↓
Reproduce on a test daemon with dummy data
    ↓
Formulate cause and apply one minimal permission fix
    ↓
Recreate process/container per change plan
    ↓
Verify read/write or startup + negative security tests
    ↓
Document evidence, rollback, and update CI checks
```

Never delete Docker volumes, reset databases, or modify critical host ACLs **before** proving where the fault lies.

## 3. Docker CLI Reports Permission Denied Connecting to Daemon

A common error **before any container starts**:

```text
permission denied while trying to connect to the Docker daemon socket
at unix:///var/run/docker.sock
```

This concerns **Docker client → Docker Engine API endpoint**, not container write access to `/data`.

### 3.1. Locate the Active Docker Daemon

```bash
docker context show
docker context ls
docker version

# On a Linux host with rootful Docker socket at the default path:
if [ -S /var/run/docker.sock ]; then
  ls -l /var/run/docker.sock
  stat -Lc 'type=%F owner=%U group=%G mode=%a' /var/run/docker.sock
fi

id
id -nG
```

With rootful Docker Engine on Linux, the Unix socket is typically owned by root and a group authorized to control the daemon. **Controlling a rootful Docker Engine is a high-privilege capability equivalent to host administration.** Thus socket `permission denied` may be an **intended security boundary working properly**.

Never assume every daemon listens at `/var/run/docker.sock`: rootless Docker typically uses `$XDG_RUNTIME_DIR/docker.sock`, Docker Desktop uses VM/forwarding, and remote contexts use SSH/TLS. `DOCKER_HOST`, `DOCKER_CONTEXT`, and CLI flags can switch endpoints; verify in the exact environment.

### 3.2. Proper Ways to Handle Socket Access

- If you are not authorized to control the Docker daemon, ask an operator for a **managed workflow** (CI job/deployer/remote access) rather than altering socket permissions.
- If a developer is approved as Docker operator on a **personal workstation**, Docker Docs notes the `docker` group model, subject to understanding root-equivalent privilege and policy. Never apply that pattern to web apps or CI runners executing untrusted code.
- If the goal is solely building images, consider rootless builders/BuildKit or isolated runners rather than rootful production daemon access.
- For remote daemons, fix SSH identity, TLS client certs, or contexts through admin workflows; never open an unauthenticated Docker TCP API.
- For rootless Docker, check the specific user's daemon and `$XDG_RUNTIME_DIR` instead of requesting access to the rootful socket.

### 3.3. Unacceptable "Fixes"

```text
chmod 666 /var/run/docker.sock   # NEVER use to fix permission errors
docker run --privileged ...       # NEVER use just because client was denied
mount socket into every container # NO
expose unauthenticated Docker TCP # NO
```

These lines are **anti-patterns to recognize**, not exercises to run. Specifically, adding `:ro` when bind-mounting a Unix socket into a container **does not make the Docker Engine API read-only**. Mount flags govern filesystem operations; a process able to open the socket can still issue state-mutating API calls unless an authorization layer blocks them.

### 3.4. Distinguish Socket ACLs from Daemon Health

| Symptom | Investigation path |
| --- | --- |
| Socket exists yet user cannot connect | Check Unix owner/group/ACL and authorization policy |
| `Cannot connect to Docker daemon` without permission error | Check whether daemon runs, context matches, endpoint exists |
| TLS `unknown authority` or hostname mismatch | Check CA/cert trust and endpoint name; **never disable verify** |
| SSH `Permission denied (publickey)` | Check SSH user/key/server policy; unrelated to container file modes |
| Rootless Docker lacks `/var/run/docker.sock` | Check `$XDG_RUNTIME_DIR/docker.sock` and rootless context |
| Docker API proxy returns `403 Forbidden` | Authorization policy blocks the operation; not Unix `chmod` |

**Gate:** Only after confirming client identity, daemon/context, and valid API authorization should you investigate permissions **inside** the container.

## 4. Container Fails to Start: `exec ... permission denied`

Error during `docker run`/`docker compose up`:

```text
OCI runtime create failed: ... exec: "/app/start.sh": permission denied
```

The container object may be **created**, yet PID 1 never starts; `docker exec` cannot debug a stopped process. Inspect the image artifact, file modes, interpreter, and mounts.

### 4.1. Execute Bit and Parent Directory Traversal

On Linux, executing a script or binary requires execute access per **file mode/ACL** and **search/execute (`x`)** permission on every parent directory:

```text
/app/start.sh         -rw-r--r--   (0644)  → missing execute bit
/app                 drwx------   (0700)  → non-owner cannot traverse
/app/start.sh         -rwxr-xr-x   (0755)  → has execute bit; still needs interpreter & policy
```

`chmod +x` on the script **solves only one layer**: if parent `/app` blocks traversal for the app UID, or the mount sets `noexec`, execution still fails. If running non-root against an image built root-only, fix ownership/modes on the **exact files/directories** inside the Dockerfile or build artifact.

### 4.2. `ENTRYPOINT` and `CMD`: Exec Form Does Not Invoke a Shell

```dockerfile
# Exec form: container runtime executes /app/start.sh directly.
ENTRYPOINT ["/app/start.sh"]
```

With mode `0644`, OCI runtime returns permission denied. If executable yet lacking a valid interpreter or line endings, errors may read `no such file or directory` or `exec format error`. Do not confuse these with volume permissions.

Valid Linux script example:

```sh
#!/bin/sh
set -eu
exec /app/server
```

`/bin/sh` must **exist in the image**, and `/app/server` must be a compatible binary or valid executable script. Distroless images lack `/bin/sh`, so they cannot run this shell shebang unless paired with a matching runtime/base image.

### 4.3. CRLF, Shebangs, and Missing Interpreters

Scripts saved on Windows can contain CRLF (`\r\n`). A shebang `#!/bin/sh\r` makes the kernel search for an interpreter containing `\r` in its name, causing **file not found** even though the script is right there. Other common causes:

- `#!/bin/bash` inside an Alpine image that only provides `/bin/sh`.
- Binary compiled for the wrong architecture/ABI relative to `--platform`.
- Missing required ELF dynamic loader.
- Relative `ENTRYPOINT ["./start.sh"]` when `WORKDIR` differs from expectations.
- `noexec` mount blocking execution despite executable bits.

**Evidence-based fixes:** inspect line-ending bytes in source, image platform, Dockerfile `WORKDIR`, interpreter path, effective mounts, and file modes. Never switch scripts to root or privileged containers.

### 4.4. Bind Mounts Can Mask Scripts Marked Executable in the Image

Dockerfile:

```dockerfile
COPY --chmod=0755 start.sh /app/start.sh
ENTRYPOINT ["/app/start.sh"]
```

Runtime Compose:

```yaml
services:
  api:
    image: example/api:1.0
    volumes:
      - ./src:/app
```

If host `./src/start.sh` has mode `0644` or is absent, bind-mounting `/app` **obscures `/app/start.sh` from the image**. Even with `COPY --chmod=0755`, runtime executes the **host bind source**, not the image file. Some host filesystems/Windows Docker Desktop setups do not map Unix execute bits like native Linux; verify actual runtime behavior.

**Fix:** in production, avoid bind-mounting source trees over built entrypoints/binaries, or ensure host sources carry right modes and contents; check `docker inspect .Mounts`. Never keep tweaking image permissions when a host mount causes the failure.

### 4.5. Debugging a Container That Cannot `exec`

Query the Docker API:

```bash
docker compose ps -a
docker compose logs --tail 80

docker container inspect CONTAINER_NAME_OR_ID \
  --format 'Image={{.Config.Image}} User={{.Config.User}}'

docker container inspect CONTAINER_NAME_OR_ID \
  --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}'

docker container inspect CONTAINER_NAME_OR_ID \
  --format '{{json .Mounts}}'
```

On a **lab daemon**, you can override the entrypoint with the image's shell if the image actually ships one and policy allows:

```bash
# Command template only; substitute your valid IMAGE_NAME.
docker run --rm --entrypoint /bin/sh IMAGE_NAME \
  -c 'id; ls -ld /app; ls -l /app/start.sh'
```

This test **does not replicate the original container's bind mounts** unless explicitly passed, and overriding entrypoint skips setup steps. Never cite this check as proof production is fixed. If the image lacks a shell, inspect contents via the build environment or approved debug tools.

### 4.6. `docker exec` Can Hit Permission Errors Even on a Running Container

```bash
docker exec CONTAINER_NAME_OR_ID /app/admin-tool
```

If `/app/admin-tool` lacks execute bits, is blocked by policy, or misses its interpreter, `docker exec` also fails permission denied. That **differs** from `docker exec` opening a shell cleanly while the app inside fails to write `/data`. Separate **inability to launch an executable** from **in-process syscall denials**.

## 5. Container Runs Yet Fails to Write: UID/GID, Modes, and ACLs

On Linux, the kernel evaluates file access using **process credentials**, file/directory metadata, and active security policies at syscall time. Image usernames like `appuser` are merely convenient labels; deep analysis needs the actual **numeric UID/GID**.

### 5.1. What Composes Process Identity?

```bash
# Inside a container with coreutils or BusyBox:
id
id -u
id -g
id -G
```

Key elements:

- **UID:** process user ID, e.g., `10001`.
- **Primary GID:** primary group ID, e.g., `10001`.
- **Supplementary groups:** extra groups granting access via group bits/ACLs.
- **Capabilities:** kernel privileges separate from UID/GID; UID 0 inside a container does not hold every host capability.
- **User namespaces:** can remap container UIDs/GIDs to different IDs on the host.
- **LSM policies:** SELinux/AppArmor can deny operations even when mode bits permit them.

Never check only the user column in `docker ps`. When the app is running, `docker exec id` helps if using the same user, though true certainty comes from inspecting the actual running process's PID/UID/supplementary groups.

### 5.2. File Permissions Differ from Directory Permissions

Example:

```text
drwxr-xr-x root root /app
-rw-r--r-- root root /app/config.yaml
drwx------ root root /root
drwxrwx--- 2000 3000 /data
```

On Linux:

- **File `r`:** read file contents unless blocked by other policy.
- **File `w`:** modify file contents (also subject to flags and filesystem).
- **File `x`:** execute file under system rules.
- **Directory `x`:** *traverse/search* permission to pass through and access entries by name.
- **Directory `r`:** list directory entries (often paired with `x`).
- **Directory `w` + `x`:** create/delete/rename entries; deletion is also governed by sticky bit, mounts, and policy.

A `0666` file is **unreachable** if a parent directory blocks **traversal**. Conversely, a `0444` file can be deleted by a user holding `w+x` on its containing directory (under typical conditions) because **unlinking an entry differs from writing file contents**.

### 5.3. Example: User 10001 Writing to a Root-Owned Directory

```text
Container process: UID=10001, GID=10001
Directory /app/data: owner=0, group=0, mode=0755
Application: open("/app/data/report.csv", O_CREAT|O_WRONLY)
```

UID 10001 lacks write access on the root-owned `0755` directory, so creating a file fails with `EACCES`. The right fix is **managing ownership/mode on the target data directory** or proper volume provisioning—not running the entire API as root.

When a directory has group `3000`, mode `2770`, and the process belongs to group `3000`, DAC permits writes. `setgid` (`2` prefix) causes **new entries to inherit the directory's GID**, helpful for shared-writer workflows when paired with matching umask/default ACLs.

### 5.4. Use `stat`, `namei`, and ACL Tools to Locate the Block

Inside a Linux container or host with matching tools:

```bash
id
ls -ld /app /app/data
stat -c 'owner=%u group=%g mode=%a type=%F' /app/data
test -w /app/data && echo writable || echo not-writable
```

These are read-only observations, **writing no data**. `test -w` checks permissions for the current process, yet does not guarantee an app syscall succeeds: read-only mounts, quotas, LSMs, ACLs, sticky bits, and file locks also apply.

On a Linux host with `namei`:

```bash
namei -l /srv/app/data/reports
```

This reveals owner/mode of every path component, catching parent directories missing traverse/search rights. Minimal containers rarely include `namei`; never install packages into production containers just to debug.

When ACLs are used, inspect `getfacl` on the source host (if authorized) instead of reading only the three classic mode groups in `ls -l`. A `+` suffix in `ls` indicates extended ACL/metadata on many systems; verify with OS-native tools.

### 5.5. Dockerfile `USER` vs. Compose `user:`

Dockerfile:

```dockerfile
FROM alpine:3.22
RUN addgroup -g 10001 app \
    && adduser -D -u 10001 -G app app
USER 10001:10001
WORKDIR /app
```

Compose:

```yaml
services:
  api:
    image: example/api:1.0
    user: "10001:10001"
```

`USER` sets the image's default user for subsequent build steps and runtime; Compose `user:` **overrides runtime user**. Neither **automatically changes** ownership of existing files inside the image or on host volumes. If an image entrypoint expects to start as root to initialize directories and then drop privileges, blindly overriding `user:` breaks that setup.

**Rule:** Understand the image's security contract. Align runtime UID/GID and writable directory provisioning consistently rather than changing `user:` solely to silence a scanner alert.

### 5.6. `group_add` Helps When Scoped, Not as a Blanket `chmod`

```yaml
services:
  api:
    image: example/api:1.0
    user: "10001:10001"
    group_add:
      - "3000"
```

`group_add` adds a supplementary group to the container process where supported. If a host bind directory belongs to GID 3000 with group write/search rights, the app can write without root. However:

- The GID **must match** across any user namespace mapping.
- Host filesystems/ACLs/SELinux can still deny access.
- Granting a group that unlocks the Docker socket or another project's secrets **expands privilege unacceptably**.
- Newly created files follow **umask, setgid/default ACL, and ownership rules**; do not assume every new file is readable/writable by other processes.

### 5.7. Never Fix with `chmod -R 777`

`0777` grants read/write/execute to every local user on standard Linux filesystems; applied recursively, it can expose keys, secrets, and database files and let unrelated processes corrupt data. `chmod -R 777` also adds execute bits to ordinary files and erases least-privilege baselines.

Prefer:

1. Pinpoint the **exact directory needing writes**.
2. Identify authorized UID/GID/ACLs.
3. Scope **owner or group access narrowly** to that directory.
4. Update permissions only on **explicitly owned paths**, verified in lab/staging.
5. Keep configs, secrets, and static paths read-only.

## 6. Named Volumes and Bind Mounts: Container Sees One Path, Kernel Checks the Real Source

When an app writes `/data/events.json`, first check **which mount** backs `/data`, not just `ls -ld /data`:

```bash
docker container inspect CONTAINER_NAME_OR_ID \
  --format '{{json .Mounts}}'
```

Key fields:

| Field | Meaning |
| --- | --- |
| `Type=volume` | Named/anonymous Docker volume managed by a driver |
| `Type=bind` | Host file/directory on Docker daemon host or Desktop file-sharing backend |
| `Type=tmpfs` | Temporary in-memory filesystem for the container |
| `Source` | Path on daemon/volume driver; not necessarily the CLI laptop path |
| `Destination` | Target path inside the container filesystem |
| `RW` | Whether mount itself allows writes; does not override DAC/LSM |
| `Name`/`Driver` | Volume identity/driver where applicable |

If `.Mounts` lists `Destination=/data`, writes do not go to the container writable layer. If no mount covers `/data` or a parent, writes hit the image/writable layer (barring overlapping mounts).

### 6.1. Bind Mount Sources Carry Host Ownership and Modes

Compose:

```yaml
services:
  api:
    image: example/api:1.0
    user: "10001:10001"
    volumes:
      - type: bind
        source: ./data
        target: /app/data
```

`./data` resolves per Compose project/file context, and the Docker daemon mounts that **daemon-host source path**. If owned by root with mode `0755`, UID 10001 cannot create files there. Verify the **resolved source path on the daemon host**—never run `chown` on your laptop when the daemon runs on a remote server.

### 6.2. `:ro` Bind Mounts and `read-only file system`

```yaml
services:
  api:
    image: example/api:1.0
    volumes:
      - ./config:/etc/myapp:ro
```

An app trying to write `/etc/myapp/config.yaml` is blocked by read-only mount semantics even if owned by that user. **No `chown`/`chmod` inside the container can bypass `:ro`.**

If the app needs cache/state, place it in a **separate writable directory** like `/var/lib/myapp` on its own volume, keeping `/etc/myapp` read-only. Never strip `:ro` from the whole config tree just because the app creates one temp file.

### 6.3. Mounts Can Mask Image File Modes

Dockerfile:

```dockerfile
RUN mkdir -p /app/data && chown 10001:10001 /app/data
USER 10001:10001
```

Runtime:

```yaml
services:
  api:
    image: example/api:1.0
    volumes:
      - ./data:/app/data
```

Ownership fixed on `/app/data` in the image layer **no longer governs** once host `./data` bind-mounts over it. Rebuilding the image while host `./data` stays `root:root 0755` leaves the error unchanged.

Similarly, an already-populated named volume retains **the volume's own ownership/modes**. Rebuilding an image with `RUN chown /data` does not re-chown existing volume contents when mounted at runtime.

### 6.4. `--mount` vs. `-v` When the Source Path Is Missing

For bind mounts:

```bash
# --mount normally errors if the host source path does not exist.
docker run --mount \
  type=bind,source=/srv/demo/data,target=/data \
  example/app:1.0

# -v may auto-create a missing host directory depending on setup.
docker run -v /srv/demo/data:/data example/app:1.0
```

**Illustrative only; never run against production paths.** Auto-created directories often receive root ownership/modes, triggering permission denied for non-root apps. What looks like a volume bug often starts as a **mistyped source path where Docker auto-created an empty root-owned folder**.

When controlling sources strictly, prefer long syntax and preflight path/owner verification; never recursively `chown` an unverified directory.

## 7. Named Volumes: Ownership at Creation vs. Re-Attachment

A named volume has **its own lifecycle** separate from containers and images. When an empty new volume mounts over a non-empty image directory, Docker normally copies image contents into the volume unless disabled (`volume-nocopy`). Once populated, the volume supplies **its own existing data and ownership**, without syncing later image mode changes.

### 7.1. Why Dockerfile `chown` Does Not Fix an Old Volume

```dockerfile
# Build-time only updates files/directories inside the image.
RUN mkdir -p /var/lib/myapp && chown 10001:10001 /var/lib/myapp
USER 10001:10001
```

At runtime:

```yaml
services:
  api:
    image: example/api:2.0
    volumes:
      - appdata:/var/lib/myapp

volumes:
  appdata: {}
```

runtime ownership of `/var/lib/myapp` depends on `appdata`'s contents, provisioning semantics, and host/user namespaces. An existing volume from a prior release may hold files owned by an older UID. Updating the image tag and recreating the container **does not re-chown the volume**.

### 7.2. Choosing a Permission Provisioning Strategy

| Strategy | When appropriate? | Caveats |
| --- | --- | --- |
| Image sets app dirs via `COPY --chown` & consistent `USER` | Writable paths in image; new empty volume populated cleanly | Does not fix existing volumes or host bind mounts |
| Provision volume via a **trusted init job** | Standardizing ownership on a **dedicated volume** before app launch | Never run `chown -R` on shared/prod data without inventory & backup |
| Shared group with directory `setgid`/default ACL | Multiple processes writing together | GID mapping, ACL, and umask must be tested |
| Storage driver/platform provisions ownership | Rootless/multi-node/managed storage | Depends on driver support and policy |
| Align runtime UID to image contract | Official images whose entrypoint drops privileges after setup | Do not force custom `user:` if it breaks bootstrap |

An appropriately privileged init helper **on a lab volume you own** can adjust directory ownership. Still, **it is a filesystem write operation** requiring source verification, never a universal "fix all volumes" recipe.

### 7.3. Database Images Often Have Specialized Entrypoints

Docker Official PostgreSQL/MySQL/Redis images enforce specific requirements on data directories, ownership, startup users, and permissions. Many entrypoints start with sufficient privilege to prepare data dirs before dropping to the database user. If Compose forces `user: "10001:10001"` incompatibly, initialization fails.

**Never "fix" database data by chowning Docker's entire data-root.** Check image docs, `PGDATA` or equivalent, named volume mount path, actual owner, and bootstrap behavior first. Database dirs also demand **durability/backup consistency**, not just passing `chmod`.

### 7.4. Compose Project Names Can Point You to the Wrong Volume

Compose defaults project-managed volume names to `<project>_<volume-key>`. Changing `-p` or top-level `name:` attaches a new volume—with different ownership—causing sudden permission shifts.

```bash
docker compose ls --all
docker volume ls
docker volume inspect VOLUME_NAME
docker container inspect CONTAINER_NAME_OR_ID \
  --format '{{json .Mounts}}'
```

Never delete/prune an older volume to "reset permissions" before confirming it holds no real data. Never mount **one database data directory** into two independent database processes simultaneously.

## 8. Read-Only Root Filesystems, `tmpfs`, Secrets, and Configs

Hardened containers often run with a read-only root filesystem, opening writable paths selectively. That improves security when apps are prepared for it, yet breaks startup if code writes to `/app`, `/etc`, `/var/run`, or `/tmp`.

### 8.1. `read_only: true` Differs from File Mode `0444`

```yaml
services:
  api:
    image: example/api:1.0
    read_only: true
```

`read_only: true` enforces a read-only container root filesystem view per Docker runtime semantics. Creating a file outside dedicated writable mounts fails with **`Read-only file system` / `EROFS`**, even for UID 0. Adding `chown` cannot fix it.

If the app needs scratch space:

```yaml
services:
  api:
    image: example/api:1.0
    read_only: true
    tmpfs:
      - /tmp
    volumes:
      - appdata:/var/lib/myapp

volumes:
  appdata: {}
```

Now `/tmp` and `/var/lib/myapp` have **dedicated mounts**, writable subject to permissions, quotas, and policy. `read_only: true` **does not make mounted volumes read-only**, nor does it require running as root.

### 8.2. Secret and Config Mounts Are Intentionally Read-Only

```yaml
services:
  api:
    image: example/api:1.0
    secrets:
      - api_token

secrets:
  api_token:
    file: ./secrets/api-token.txt
```

In local Linux Compose, secret files typically mount at `/run/secrets/api_token` as **single-file read-only mounts**. Apps should **read** secrets, not write updates back into them. Running `chmod` or redirecting output into `/run/secrets/api_token` is denied by mount semantics.

`secrets:` does not imply the host source file is encrypted at rest. For rotation, update at the issuer/secret manager with versioning and controlled refresh/recreate—never widen read access to all users.

### 8.3. Long-Syntax `uid`, `gid`, `mode` Limitations in Local Compose

```yaml
services:
  api:
    image: example/api:1.0
    secrets:
      - source: api_token
        target: api_token
        uid: "10001"
        gid: "10001"
        mode: 0o400
```

Per Docker Docs, with `file:` secrets under local Docker Compose, `uid`, `gid`, and `mode` attributes **are not guaranteed to apply as configured** because Compose bind-mounts the source file. Never assume `uid: "10001"` in YAML proves the non-root process can read the file at runtime.

Verify actual modes/owners against the source, user mappings, and mount metadata; choose a secret delivery mechanism suited to your security model. Never `chmod 777` a private key or switch the app to root.

### 8.4. `tmpfs` Permissions and Quotas Can Also Fail

A `tmpfs` mount is a temporary Linux in-memory filesystem with its own mode/permissions/size. If an app fills a small `/tmp` tmpfs, it gets **`No space left on device`** or UID permission denial rather than a writable-layer error.

```yaml
services:
  api:
    image: example/api:1.0
    read_only: true
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=64m
```

This illustrates Linux hardening; supported options vary across Docker/Compose/OS versions. If an app writes a script to a `noexec` `/tmp` and tries to **execute** it, writing succeeds while exec fails.

### 8.5. Separate Build Cache, App Cache, and Logs

Apps may write caches to `/root/.cache`, `/tmp`, `/var/cache/myapp`, or state to `/var/lib/myapp`. Switching to `USER 10001` + read-only rootfs breaks defaults pointing under `/root`.

Instead of opening the entire rootfs, configure:

- `HOME`/`XDG_CACHE_HOME` and **writable directories** owned by the app user.
- `tmpfs` for ephemeral scratch/cache.
- Named volumes for persistent state.
- `stdout`/`stderr` for logging driver management instead of writing logs into a read-only image directory.
- Quotas/rotation, avoiding indefinite secret caching.

Run apps with an explicit **file layout contract**: read-only configs, ephemeral scratch/cache, persistent state. Distinct write permissions per path are **by design**, not a Docker bug.

## 9. SELinux, AppArmor, seccomp, Rootless, and User Namespaces

Unix owner/mode is **one layer** of access control. Linux enforces additional controls; a process with matching UID/GID and mode bits can still be blocked by policy.

### 9.1. SELinux Labels on Bind Mounts

On SELinux-enforcing hosts, processes and files carry **security contexts**. A host file with mode `0770` and matching owner/group can still be denied if its label does not match the container process.

On a **Linux host running SELinux**, standard read-only checks are:

```bash
# Read status and labels only, on an authorized host.
getenforce
ls -Zd /srv/myapp /srv/myapp/data
```

These commands may not exist on other OSes. Inspect audit logs/AVC denials per host tooling and security policy; never assume every denial is SELinux just because `getenforce` returns `Enforcing`.

Docker supports **bind mount relabeling options** on compatible SELinux setups:

```yaml
# Conditional Linux SELinux example; DO NOT copy blindly to production.
services:
  api:
    image: example/api:1.0
    volumes:
      - /srv/myapp/data:/data:z
```

`z` marks content shared across containers in compatible setups, while `Z` applies a **private/unshared label**. Relabeling alters **host file security labels**; Docker Docs warns against carelessly relabeling system directories like `/home` or `/usr`.

Support for `:z/:Z` depends on Docker Engine, Compose/Swarm service mode, OS, mount syntax, and policy (some Swarm service paths ignore them). **Apply only after verifying context, ownership, isolation, and compatibility**, never as a blanket fix for every bind mount.

### 9.2. AppArmor Differs from File Owner/Mode

AppArmor profiles restrict path access, capabilities, and process operations on supported hosts. Docker applies a default security profile to Linux containers; an app can hit denials even when `ls -l` modes appear open.

Investigation steps:

1. Confirm the exact failing container and path.
2. Check `docker inspect .HostConfig.SecurityOpt` and the active profile.
3. Inspect kernel/audit logs using authorized OS tools.
4. Adjust policy with **minimal scope** and test both functionality and security.

**Never disable AppArmor by default** or run containers `--privileged` just to make a write succeed.

### 9.3. Seccomp, Capabilities, and `Operation not permitted`

Seccomp filters syscalls; Docker applies a default seccomp profile on most Linux setups. Blocked syscalls surface as `EPERM` or similar errors, **not necessarily** regular file-open denials. Linux capabilities govern privileged operations like low port binding, arbitrary `chown`, or privileged syscalls.

`cap_add: [ALL]` or `seccomp=unconfined` is never the first check. Identify which syscall/operation is needed, which policy denies it, and whether the app can be configured **not to require** that privilege.

### 9.4. Rootless Docker and `userns-remap`

In **rootless mode**, Docker daemon and containers operate inside user namespaces under an unprivileged host account. In **`userns-remap`**, the daemon may remain rootful while container UIDs/GIDs map to offset IDs on the host.

Common trap:

```text
Container sees UID 0       ≠ host always sees UID 0
Container sees UID 10001   ≠ host bind source is automatically owned by mapped UID
```

A host source owned by UID 10001 does not automatically grant access to container UID 10001 under userns remapping. Check UID/GID maps, `subuid`/`subgid`, filesystem support, and source ownership. Intuitively running `chown 10001:10001` on the host can be **wrong** when container UIDs are remapped.

With user namespaces, inspect the **actual rootless/userns mapping** before touching host directories. Use documented ownership migration or supported idmapped mounts—never `chown` the entire Docker data-root.

### 9.5. `root` Inside a Container Does Not Guarantee Host or NFS Rights

Even a UID 0 process can be denied when:

- Bind mount or rootfs is read-only.
- Host source resides on NFS with **root-squash**, mapping client root to an anonymous identity.
- Kernel/LSM policy forbids the operation.
- `userns-remap`/rootless mapping lacks ownership on the host target.
- Storage driver/plugin or remote service enforces its own ACL/IAM.
- Host filesystem lacks support for the requested syscall/ownership mode.

If `chown` inside a container reports `Operation not permitted`, inspect the **storage backend and effective identity**. Never try to "win" by giving production apps `--privileged` or host user namespaces.

## 10. Docker Desktop, Remote Engine, Windows, and Shared Storage

Not every environment follows native Linux permission semantics. A Compose file that works on Linux can fail on Docker Desktop (Windows/macOS) or a remote daemon.

### 10.1. Docker Desktop Uses a File-Sharing Layer

On macOS and Windows running Linux containers, Docker Desktop runs a Linux VM/backend and shares authorized host paths. File modes/ownership visible inside Linux containers reflect the **file-sharing implementation, filesystem type, and host OS ACLs**.

For example, a developer edits source trees on macOS/Windows and mounts them at `/app`. The Linux process expects execute bits or specific owners, yet file sharing may **not preserve Unix ownership faithfully**.

Check:

- Docker Desktop backend, Settings → File sharing, disk image, and active Docker context.
- Which host or WSL filesystem holds the source.
- Owner/mode **seen from inside the container** vs. host ACLs.
- Whether files should be copied into the image rather than bind-mounted in production.

Never advise `chmod -R 777` on host sources for "Windows/macOS Docker compatibility." Especially with secrets or SSH keys nearby, loosening permissions leaks data without solving OS ACL rules.

### 10.2. Remote Docker Daemon: Paths Live on the Daemon Host

```text
Developer laptop: ~/project/data
Docker CLI/context: ssh://server
Docker daemon host: /srv/app/data
Container target: /data
```

When Compose/CLI binds a **host source path**, that path is resolved on the daemon host and must exist with proper permissions there. `ls -ld ./data` on your laptop proves nothing about `/srv/app/data` on the remote server.

`docker compose config` resolves paths locally per client/project, yet the daemon executes the mount; a normalized path **does not mean a valid source on the remote host**. Never feed laptop-only absolute paths to a remote daemon and debug permissions by trial and error.

### 10.3. Windows Containers Use Windows ACLs

Windows containers, Windows filesystems, named pipes, and Windows process identities follow a distinct ACL model; Windows Docker Engine paths/configs/isolation differ from Linux containers. **Never copy-paste** `chmod 755`, `id -u`, or `chown 10001:10001` to fix Windows Server containers.

Inspect Windows effective identities, access control entries, volume mount types, and Windows/isolation versions. Windows **named pipes** controlling the Docker API are privileged endpoints distinct from Unix sockets; never open pipe permissions system-wide.

### 10.4. NFS, SMB, Cloud Volumes, and Root-Squash

Remote/network filesystems enforce server ACLs, UID/GID mappings, export options, root-squash, credentials, and mount flags. A `0777` directory mode inside the container **does not guarantee** the storage server allows writes. `chown` may be unsupported or rejected by server policy.

For network storage:

1. Identify the backend/volume driver and server-side permissions.
2. Check process identity and ID mapping on both container host and storage server.
3. Read server/storage logs and mount options.
4. Request ACL/export adjustments through the storage owner with testing and rollback.
5. For databases, verify **fsync/locking/durability** compatibility before placing data directories on network filesystems.

Never share one volume between two independent database primaries to "avoid copying data"; that invites corruption rather than solving permissions.

## 11. `permission denied` Inside Dockerfile / BuildKit

When errors occur during `docker build` instead of `docker run`, focus on **build user, build context, build mounts, BuildKit cache, and output permissions**. Never assume Compose runtime `user:` governs build steps.

### 11.1. Order of Dockerfile `USER`, `RUN`, and `COPY` Matters

Fault-prone example:

```dockerfile
FROM alpine:3.22
RUN addgroup -g 10001 app && adduser -D -u 10001 -G app app
USER 10001:10001
RUN mkdir -p /opt/myapp/cache
```

If parent `/opt/myapp` does not permit UID 10001 to create subdirectories, `RUN mkdir` fails with `Permission denied` **at build time**. That has nothing to do with runtime volumes, as no container exists yet.

Cleaner pattern:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.22

RUN addgroup -g 10001 app \
    && adduser -D -u 10001 -G app app \
    && mkdir -p /opt/myapp/cache \
    && chown -R 10001:10001 /opt/myapp

USER 10001:10001
WORKDIR /opt/myapp
CMD ["sh", "-c", "id; test -w /opt/myapp/cache"]
```

This uses Alpine's shell solely to test permissions; it is not a full production app Dockerfile. `chown -R` here affects only **a directory created and owned by the image build**, unlike running `chown -R /var/lib/docker` on a host or shared data volume.

### 11.2. `COPY --chown` and `COPY --chmod`

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.22
RUN addgroup -g 10001 app && adduser -D -u 10001 -G app app

WORKDIR /opt/myapp
COPY --chown=10001:10001 --chmod=0755 entrypoint.sh ./entrypoint.sh
COPY --chown=10001:10001 app/ ./app/

USER 10001:10001
ENTRYPOINT ["/opt/myapp/entrypoint.sh"]
```

`COPY --chown` controls ownership in the **image layer**, and `--chmod=0755` sets modes on copied files where supported by the Dockerfile frontend. Neither **transfers automatically** to host bind mounts or pre-existing runtime volumes.

`entrypoint.sh` can still fail if its shebang points to a missing interpreter, has CRLF endings, or runs from a `noexec`/policy-blocked mount. **Never treat Dockerfile `chmod` as proof that every runtime environment has matching permissions.**

### 11.3. BuildKit Cache Mounts Have Their Own UID/GID/Mode

BuildKit supports cache mounts for build steps:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.22
RUN addgroup -g 10001 app && adduser -D -u 10001 -G app app
USER 10001:10001
RUN --mount=type=cache,target=/home/app/.cache,uid=10001,gid=10001,mode=0755 \
    sh -c 'mkdir -p /home/app/.cache/build && echo ok > /home/app/.cache/build/status'
```

This is a **BuildKit syntax example**, not a benchmark or executed check. UID/GID/mode configure newly initialized cache directories, whereas pre-existing caches or different builders/stages require checking actual permissions. If `/home/app` does not exist or lacks traversal permissions, prepare the parent directory in the image rather than opening permissions across the whole filesystem.

### 11.4. BuildKit Secret Mounts Are Not Writable App State

A build secret:

```dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=secret,id=package_token,required=true \
    sh -c 'test -r /run/secrets/package_token && echo "secret provided"'
```

delivers a temporary secret to the build step; it is not meant for writing back to. Attempting `chmod`/`chown`/writes onto the secret mount can be denied. **Read and use the secret within scope**; never copy it into `ARG`/`ENV`/image layers.

### 11.5. Build Context and Host Permissions

If `COPY` fails to access a source file, check:

- Is the file inside the build context, or excluded by `.dockerignore`?
- Can the build client/builder read the source on the host OS?
- Which daemon/container/remote instance is running BuildKit/the builder?
- Are symlinks or out-of-context paths blocked?
- Is the source a file vs. directory, and do parent folders allow search (`x`)?

**Never `chown` an entire source repository** or place secrets into the build context to dodge errors. Keep contexts minimal, reproducible, cleanly readable, and deliver build secrets separately.

## 12. Compose, Multi-Service Apps, and Non-Filesystem Permission Errors

A Compose project can combine API, database, queue, reverse proxy, and workers—each with its own **runtime user**, image, mounts, networks, and policies. When API logs say `permission denied`, determine whether it is a **filesystem syscall in the API**, a **database ACL denial**, or the **Docker daemon lacking rights to publish a host port**.

### 12.1. Full Compose Model Differs from Base YAML

Compose merges multiple `-f` files, env interpolation, and profiles, so reading one `compose.yaml` does not prove runtime users or mounts:

```bash
# Run only on an authorized Compose project.
docker compose -p permission07_lab -f compose.yaml config
docker compose -p permission07_lab -f compose.yaml ps -a
docker compose -p permission07_lab -f compose.yaml logs --tail 80
```

In real projects, substitute your verified project name and `-f` files. `docker compose config` can reveal source paths and env values; **never publish raw output** if credentials or internal details are present.

### 12.2. Compose Example with Isolated Writable Paths

```yaml
services:
  api:
    image: example/api:1.0
    user: "10001:10001"
    read_only: true
    cap_drop: [ALL]
    security_opt:
      - no-new-privileges:true
    volumes:
      - appdata:/var/lib/myapp
      - ./config:/etc/myapp:ro
    tmpfs:
      - /tmp
    environment:
      APP_STATE_DIR: /var/lib/myapp
      APP_CONFIG_FILE: /etc/myapp/config.yaml

volumes:
  appdata: {}
```

`example/api:1.0` is a placeholder. This states **intent**: read config, persist state in a volume, write temp files to tmpfs. For it to work, `appdata` must actually be writable by UID 10001 and the image must honor those paths. A properly hardened container **does not automatically re-chown** a pre-existing named volume.

### 12.3. Database `permission denied` Is Not Necessarily a Docker Filesystem Issue

PostgreSQL example:

```text
ERROR: permission denied for table orders
ERROR: permission denied for schema public
```

This is a **database privilege/role grant error**, not Linux file modes on the volume (unless PostgreSQL server logs also report data-file I/O denials). Fix via **DB roles/migrations/grants** with the DB owner, never `chmod 777 /var/lib/postgresql/data`.

Likewise, HTTP `403 Forbidden` from object storage/S3/registries is **application/IAM authorization**, not kernel `EACCES`. Follow **whichever component emitted the denial**.

### 12.4. Host Port 80 vs. Container Port 8080

A non-root process trying to bind a TCP port below the **network namespace's** privileged threshold may need `CAP_NET_BIND_SERVICE` or kernel sysctl tuning (OS/network dependent). Often a cleaner design is listening on an unprivileged container port like `8080` and mapping via Docker:

```yaml
services:
  web:
    image: example/web:1.0
    ports:
      - "127.0.0.1:8088:8080"
```

This maps host port **8088** to container port **8080**. Docker daemon publishing a host port is distinct from the container process binding its internal port. On **rootless Docker**, publishing low host ports carries specific rootless networking/host capability/sysctl requirements—adding capabilities inside the container alone will not unlock low host ports.

Also distinguish `bind: address already in use` from `permission denied`; if another service holds the host port, choose an available port or fix scheduling rather than editing file modes.

### 12.5. Container Denied Docker Socket Is a Control-Plane Boundary

A process attempting to call the Docker API from inside a container may be denied because **it lacks the socket/credentials**. That is usually an intentional **host protection boundary**, not an app bug. If a container merely needs logs, metadata, or discovery, use an exporter, application API, or governed control-plane agent.

**Never mount the raw rootful Docker socket, add `group_add` for the Docker group, or enable `privileged`** just to make an application call work.

## 13. Lab A — Reproduce `EACCES` and `EROFS` Without Host Mounts

This lab uses **temporary containers with no real data** to separate **user permission** denials from **read-only filesystem** denials.

### 13.1. Prerequisites and Scope

- Docker Engine running Linux containers, able to pull `busybox:1.36`.
- Run only on an **authorized test Docker daemon**; verify via `docker context show`.
- No bind mounts, Docker socket mounts, `--privileged`, or host ownership edits.
- Commands use Bash/`sh` without Python/Node dependencies.

Preflight:

```bash
docker context show
docker version
docker image ls busybox
```

Never run on a production daemon or unauthorized shared host just because containers are temporary.

### 13.2. `EACCES`: Non-Root Process Attempting to Write `/root`

```bash
docker run --rm --user 10001:10001 busybox:1.36 sh -c '
  id
  if (printf "demo\n" > /root/denied.txt) 2>/dev/null; then
    echo "UNEXPECTED: non-root write succeeded; inspect permissions"
  else
    echo "EXPECTED: no write permission in /root"
  fi
'
```

The default BusyBox image protects `/root` from non-root users; the write is expected to fail. The script hides `stderr` (`2>/dev/null`) to keep exercise output tidy, though you can inspect the raw error in your own test container.

Explanation: UID 10001 lacks write access to `/root`; this is an **ownership/mode/traversal** permission check, unrelated to the Docker daemon socket.

### 13.3. `EROFS`: Read-Only Root Filesystem

```bash
docker run --rm --read-only busybox:1.36 sh -c '
  id
  if (printf "demo\n" > /etc/blocked.txt) 2>/dev/null; then
    echo "UNEXPECTED: rootfs write succeeded"
  else
    echo "EXPECTED: rootfs is read-only"
  fi
'
```

Here the container may run as UID 0, yet the **rootfs is mounted read-only**; even root UID cannot write there. That differs fundamentally from `chown`/`chmod`.

### 13.4. Proper Fix Using Writable `tmpfs` for Temp Files

```bash
docker run --rm --user 10001:10001 --read-only \
  --tmpfs /tmp:rw,mode=1777 \
  busybox:1.36 sh -c '
    id
    printf "demo\n" > /tmp/allowed.txt
    test -s /tmp/allowed.txt && echo "PASS: writable scratch on tmpfs"
  '
```

`mode=1777` here configures a **sticky-bit scratch `/tmp` mount**, **never a recommendation to put `0777` on database volumes or secret directories**. Mount flag syntax/support must match your Linux/Docker Engine setup.

Because `--rm` is set, the container removes itself upon exit and `tmpfs` contents vanish. Never use `tmpfs` for uploads, databases, or durable business state.

### 13.5. Lab A Conclusions

| Experiment | Fault category | Proper fix |
| --- | --- | --- |
| UID 10001 writing `/root/denied.txt` | Path DAC/ownership/parent traversal | Pick an app-owned writable directory |
| UID 0 writing `/etc/blocked.txt` under `--read-only` | Read-only rootfs/mount | Open **only the valid writable target**, keep hardening |
| UID 10001 writing `/tmp/allowed.txt` on configured `tmpfs` | Works when `tmpfs` perms permit | Use solely for ephemeral state |

Passing in this lab does not eliminate the need to verify production **volume mounts, userns/SELinux, and storage backends**.

## 14. Lab B — Named Volume Needs Ownership Matching Runtime User

Objective: observe a **new named volume** whose default permissions reject the app UID, then provision **one dedicated demo subdirectory** and verify persistence. Never `chown` data-root or touch other services' volumes.

### 14.1. Preflight and Name Check

Use only a lab Docker daemon. Fixed names `permission07_data` and `permission07_probe` must not already exist:

```bash
docker context show
docker ps -a --filter 'name=^/permission07_probe$'
docker volume ls --filter 'name=^permission07_data$'
```

If either already exists, stop and choose another prefix. Never delete existing resources to reclaim names.

### 14.2. Create Volume and Attempt Write as UID 10001

```bash
docker volume create permission07_data
docker volume inspect permission07_data

docker run --rm --user 10001:10001 \
  --mount type=volume,source=permission07_data,target=/data \
  busybox:1.36 sh -c '
    id
    ls -ld /data
    if (printf "demo\n" > /data/unauthorized.txt) 2>/dev/null; then
      echo "WRITE SUCCEEDED: check volume ownership and backend"
    else
      echo "EXPECTED ON COMMON NEW LOCAL VOLUME: no write permission at /data root"
    fi
  '
```

On typical Linux local Docker volumes, the root directory ownership/mode blocks UID 10001 from creating files directly. Still, **do not assume failure is universal**: rootless, volume plugins, or copied image contents can yield different ownership. Record what actually occurs.

### 14.3. Provision a Dedicated Subdirectory with Least-Privilege Owner

Only on **this newly created, verified lab volume**:

```bash
# Filesystem write step SCOPED TO THE LAB VOLUME ONLY.
# Helper runs as UID 0 in a temporary non-privileged container.
docker run --rm --user 0:0 \
  --mount type=volume,source=permission07_data,target=/data \
  busybox:1.36 sh -c '
    mkdir -p /data/app-owned
    chown 10001:10001 /data/app-owned
    chmod 0750 /data/app-owned
    ls -ld /data/app-owned
  '
```

This is an **intentional provisioning step** for **one directory in the lab volume**, not advice to run production apps as UID 0. Under rootless/userns/network storage, `chown` may still be denied; inspect mapping/backend policy rather than adding `--privileged` or setting `0777`.

### 14.4. Non-Root Process Writes to the Provisioned Directory

```bash
docker run --rm --user 10001:10001 \
  --mount type=volume,source=permission07_data,target=/data \
  busybox:1.36 sh -c '
    id
    printf "persisted-demo\n" > /data/app-owned/report.txt
    test -s /data/app-owned/report.txt
    echo "PASS: non-root writer uses dedicated writable directory"
  '
```

Launch a **fresh container** to verify persistence on the volume:

```bash
docker run --rm --user 10001:10001 \
  --mount type=volume,source=permission07_data,target=/data \
  busybox:1.36 sh -c '
    test -r /data/app-owned/report.txt
    cat /data/app-owned/report.txt
  '
```

Because the file holds only a harmless demo string, printing it here is fine. With real databases/tokens, never print sensitive data to the terminal just to "prove read access."

### 14.5. What Was Proved vs. Not Proved

This proves a **non-root user can write to a properly provisioned named volume** and data survives container removal. It does **not** prove:

- The named volume is backed up or encrypted at rest.
- `chown` works across every volume plugin or remote NFS export.
- UID 0 is required in production containers.
- Changing ownership on a live database volume is safe from corruption.
- Data follows the volume name across different Docker daemons/hosts.

### 14.6. Safe Cleanup

To remove the **lab volume** after verifying ownership and confirming nothing needs keeping, see the commented command below:

```bash
# ONLY after confirming this exact volume belongs to the lab:
# docker volume rm permission07_data
```

Never run `docker volume prune` or `docker system prune --volumes` on a shared daemon. An unattached volume **does not automatically mean junk data**.

## 15. Lab C — Fix the Execute Bit at Build Time Without Root

This lab demonstrates `exec ... permission denied` caused by a script missing its execute bit, fixed via Dockerfile `COPY --chmod`. Uses BusyBox and dummy scripts with zero sensitive host mounts.

### 15.1. Prepare Dockerfile and Script in a Fresh Directory

In a **new** directory `permission07-entrypoint/` you own, create `start.sh`:

```sh
#!/bin/sh
set -eu
echo "started as:"
id
```

Ensure **LF** line endings (not CRLF). On Linux, intentionally strip the execute bit:

```bash
chmod 0644 start.sh
ls -l start.sh
```

Create the initial Dockerfile:

```dockerfile
FROM busybox:1.36
COPY start.sh /start.sh
USER 10001:10001
ENTRYPOINT ["/start.sh"]
```

`COPY` omits `--chmod` here to observe the mode packaged from the build context. Builders/hosts vary in how they preserve file modes, so **inspect actual file modes inside the image** if behavior surprises you.

### 15.2. Build and Observe the Controlled Failure

```bash
docker context show
docker build -t permission07-entrypoint:broken .

# Only on a lab daemon; failure here is INTENTIONAL.
docker run --rm permission07-entrypoint:broken
```

On Linux when the packaged script has mode `0644`, the container exits reporting `permission denied` executing `/start.sh`. Neither disabling security profiles nor switching to root is needed. If you see `exec format error` or `no such file`, inspect shebang/interpreter/CRLF instead of assuming only execute bits matter.

### 15.3. Fix with `COPY --chmod=0755`

Edit **only the `COPY` line**:

```dockerfile
# syntax=docker/dockerfile:1
FROM busybox:1.36
COPY --chmod=0755 start.sh /start.sh
USER 10001:10001
ENTRYPOINT ["/start.sh"]
```

Build a fresh tag to avoid confusing versions:

```bash
docker build -t permission07-entrypoint:fixed .
docker run --rm permission07-entrypoint:fixed
```

Expect `started as:` with UID/GID `10001`—**zero root required**. `COPY --chmod` requires a supporting Dockerfile frontend/BuildKit version; if unavailable, use a verified build step rather than leaving scripts unexecutable.

### 15.4. Lesson on Mounts Masking Executables

Even with `:fixed` built cleanly, adding a runtime bind mount over `/` or a parent directory holding `/start.sh` exposes the **host source mode**, overriding the image's file. When a failure occurs only in Compose runtime, inspect `.Mounts` before editing the Dockerfile.

Never mount host `/` or the Docker socket into a container just to demonstrate that; inspect metadata and regular filesystem tests suffice.

### 15.5. Targeted Cleanup

Two lab image tags remain on the lab daemon. Only after confirming they belong solely to this lab and are no longer needed as evidence:

```bash
# Removal commands kept commented for safety:
# docker image rm permission07-entrypoint:broken
# docker image rm permission07-entrypoint:fixed
```

Never run `docker system prune -a` just to clean two test images, and never clear shared build caches without knowing their owners.

## 16. Real-World Cases: Same Symptom, Different Fixes

### 16.1. Case A — `Permission denied` Immediately on `docker ps`

**Context:** A developer runs `docker ps` in a Linux terminal and sees:

```text
permission denied while trying to connect to the Docker daemon socket
```

**Accurate assessment:** No evidence yet that any container app or volume is broken. The client lacks access to the Unix socket or is targeting the wrong endpoint.

**Investigation:** `docker context show`, `docker version`, `stat /var/run/docker.sock`, `id -nG`, rootful vs. rootless daemon mode. If remote, check SSH/TLS identity. **Never** run `chmod 666` or add every user to the `docker` group.

**Proper action:** Use an authorized Docker client identity/runner or isolated build/deploy environment. Recognize that daemon access is a host-level privilege boundary.

### 16.2. Case B — `COPY --chown` Set Yet App Still Cannot Write `/app/uploads`

**Context:** Dockerfile sets:

```dockerfile
COPY --chown=10001:10001 . /app
USER 10001:10001
```

Compose sets:

```yaml
services:
  api:
    image: example/api:1.0
    volumes:
      - ./uploads:/app/uploads
```

**Possible cause:** Host bind mount `./uploads` **masks `/app/uploads` in the image**. The host folder is root-owned `0755` or blocked by ACL/SELinux for UID 10001. `COPY --chown` **never modifies** host directories.

**Evidence to collect:** Effective `docker compose config`, container `.Mounts`, API process `id`, host `stat` on source, and container-side permissions. If using a remote daemon, check the **remote host**, not the laptop.

**Fix:** Grant narrow ownership/group/ACL on the **exact host source**, or switch to a properly provisioned named volume keeping least privilege. Never switch the service to root just because `touch` failed.

### 16.3. Case C — PostgreSQL Initializes on Laptop, Fails `permission denied` on Server

**Context:** Official PostgreSQL image worked with a named volume locally, then deployed on a server with a **host bind mount**:

```yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - /srv/postgres/data:/var/lib/postgresql/data
```

**Possible causes:** `/srv/postgres/data` has different owner/mode, SELinux context, filesystem semantics, or UID mapping. The DB entrypoint may expect to initialize dirs per image contract. On NFS, root-squash can break `chown`.

**Investigation:** DB logs, `.Mounts`, image major version and `PGDATA` path, host source metadata/ACL/SELinux, rootless/userns mode. **Never** wipe the data dir or run `chown -R` on an active production cluster.

**Fix:** Provision storage/permissions per image docs and backend requirements during a maintenance window with backups and tested restores. Database storage requires durability/consistency, not merely writable files.

### 16.4. Case D — Image Script Is `0755`, Yet Compose Fails to Exec

**Context:** Image builds cleanly and plain `docker run` works, yet `docker compose up` fails on `/app/start.sh`.

**Possible causes:** Compose overrides with bind mount `./src:/app`, substituting a `0644` or CRLF host file; `noexec` rootfs/mount; `user:` changing identity; `working_dir`/interpreter mismatch.

**Investigation:** Compare `docker image inspect`, effective Compose model, container `.Mounts`/`.Config.User`/`.Config.Entrypoint`, host file mode, and shebang bytes. If `/bin/bash` is missing, fix the shebang or base image.

**Avoid:** `chmod -R 777 /app`, `privileged: true`, or stripping Linux security profiles.

### 16.5. Case E — App Fails Writing `/tmp` After Enabling `read_only: true`

**Context:** API previously created temp uploads in `/tmp`; after hardening:

```yaml
services:
  api:
    image: example/api:1.0
    read_only: true
```

the app hits `read-only file system` creating temp files.

**Cause:** Rootfs is intentionally read-only, not a wrong `/tmp` owner. **Proper fix:** mount a sized/mode-scoped `tmpfs` on `/tmp` or direct temp files to a dedicated quota-capped writable mount. Never disable `read_only` globally when only one temp path needs writes.

### 16.6. Case F — `chown: Operation not permitted` on an NFS Volume

**Context:** A startup script runs as UID 0 and attempts `chown` on a remote NFS directory, failing.

**Possible causes:** NFS server root-squash, UID mapping, export ACLs, or driver restrictions. Container UID 0 **does not equal root on the NFS server**.

**Proper action:** Coordinate with the storage admin to pre-create the directory with target UID/GID/ACLs, align image/user mapping, and test compatibility. Never set `0777` or `--privileged` trying to force an NFS server to accept `chown`.

### 16.7. Case G — SELinux Enforcing Denies Writes Despite Matching Mode

**Context:** Bind directory is `0770` with matching app GID; on a SELinux-enforcing server the container is denied, while a non-SELinux laptop worked.

**Investigation:** `getenforce`, AVC audit events, `ls -Zd` on the **actual host**, mount label options, security contexts. Still verify actual owner/mode; never blame SELinux blindly.

**Fix:** Apply targeted labeling/policy on the **specific source**, understand `:z` shared vs. `:Z` private semantics and Compose/Swarm limits; never relabel `/home` or `/usr` or disable SELinux host-wide.

### 16.8. Case H — BuildKit Cache Mount Ownership Mismatch After Changing `USER`

**Context:** Pipeline switched the Dockerfile to `USER 10001`; a build step caching `/home/app/.cache` now fails `Permission denied`.

**Possible causes:** Parent directory lacks traverse rights, cache mount retains ownership from an earlier build, cache options `uid/gid/mode` mismatch, or builder/backend behaves differently.

**Investigation:** Dockerfile `RUN`/`USER` order, BuildKit syntax, cache mount target, parent dirs, cache ID/builder instance. Do not edit runtime Compose `user:`—the error occurs at **build stage**.

**Fix:** Prepare parent paths for the target user, set `uid/gid/mode` on the cache mount per BuildKit semantics, check builder version, and test an isolated build. Never wipe shared CI caches impacting other teams.

### 16.9. Case I — `permission denied` Binding a TCP Port

**Context:** Process running as UID 10001 attempts to listen on port 80 **inside the container**, failing at the network stack.

**Possible causes:** Low privileged port within the namespace without required capability or kernel sysctl. **Preferred fix** is listening on an unprivileged port like 8080 internally and mapping/proxying at the host/ingress layer. With rootless daemons failing to publish host port 80, that involves **host/rootless networking permissions**.

**Do not confuse with:** `address already in use`, firewall drops, or SQL `permission denied for table`.

### 16.10. Case J — Non-Root Process Cannot Read Compose Secret File

**Context:** Service mounts `secrets: file:` from a host file owned `0600` by another UID while runtime runs as UID 10001. App fails opening `/run/secrets/api_token`.

**Possible causes:** Local Compose bind-mounts the source file read-only; Compose long-syntax `uid/gid/mode` **are not guaranteed effective for file-based secrets**. The runtime user lacks read permission.

**Fix:** Provision secret files with appropriate ownership/group ACLs or use a secret manager/agent supporting non-root delivery—never set `0444` on private keys if your threat model forbids it. Never print plaintext secrets to logs.

### 16.11. Case K — Host Writes Work Yet a Peer Container Cannot Read

**Context:** Service A creates `0600` files in a shared volume; Service B runs under a different UID/GID and cannot read them.

**Cause:** Owner/mode/umask or missing default ACLs block Service B. Mounting the same volume **does not give two containers identical filesystem identities**.

**Fix:** Evaluate whether shared disk access is really needed; if so, use scoped group ACLs/modes on that directory or exchange data over an API/queue instead of running both as root. For databases, never let two DB processes write to one data directory simultaneously.

### 16.12. Case L — Operator "Fixed Permissions," Yet Error Returns After Recreate

**Context:** Operator ran `docker exec` and `chown` on a directory **in the writable layer**, restoring writes temporarily. After the next redeploy/recreate, old modes returned.

**Cause:** Manual edits lived only in the **old container's writable layer**, not in the image or a persistent volume. **Fix:** encode ownership/writable paths into the Dockerfile, init/migration step, or provisioning pipeline; never rely on live `docker exec` patches in production.

**Note:** If the directory was a named volume, metadata edits *can* persist across recreates—always verify `.Mounts` before assuming every `docker exec chown` vanishes.

## 17. Quick Reference: Symptom to Appropriate Check

Each row prioritizes **non-destructive verification** before modifying configuration. Blanket commands like `chmod -R 777` have no place here.

| Observed error | Layer to check | First evidence | Principled action |
| --- | --- | --- | --- |
| Docker CLI blocked at `/var/run/docker.sock` | Client/daemon API endpoint | Context, `stat` socket, `id` | Use authorized identity per policy; never world-open socket |
| Remote Docker context denied | SSH/TLS/remote endpoint | Context, cert/SSH error | Fix approved remote identity/endpoint |
| `ENTRYPOINT /app/start.sh: permission denied` | Execute bit/parent traversal/`noexec` | Dockerfile, image mode, `.Mounts`, shebang | Fix artifact/mount cleanly; don't switch to root |
| `exec format error` | Binary format/platform/interpreter | Image arch, `file`/build metadata | Build for target platform/interpreter |
| Script exists yet shell says not found | CRLF shebang, interpreter, dynamic loader | Header bytes, image contents | Fix LF/shebang/interpreter |
| Non-root cannot write `/root` | Directory DAC | `id`, `stat`, parent perms | Use an app-owned path |
| App cannot write `/app/data` on bind mount | Host source owner/ACL/mapping | `.Mounts`, daemon path, host `stat` | Fix exact source/group ACL or use volume |
| `chown` in Dockerfile yet still denied | Mount masking image path | Effective `.Mounts` and source | Provision mount source; stop tweaking image |
| Fresh named volume not writable | Volume ownership | `volume inspect`, runtime `id`, dir mode | Provision dedicated subdirectory via init |
| Old volume misses new perms after rebuild | Existing volume metadata | Volume owner/history, `.Mounts` | Planned permission migration with backup |
| `read-only file system` writing `/etc` | Readonly rootfs | `.HostConfig.ReadonlyRootfs` | Use writable app dir or `tmpfs` |
| `read-only file system` at `/etc/myapp` | Readonly bind/config | `.Mounts.RW=false` | Keep config `:ro`, separate state |
| `Permission denied` reading `/run/secrets/token` | Secret delivery + UID/GID | Secret mount source, runtime user | Provision minimal read access via supported path |
| `tmpfs` unwritable or full | `tmpfs` mode/size/quota | Runtime mounts, in-container `df` | Tune size/mode/scratch policy |
| Rootless bind mount unwritable | Userns mapping | Rootless setup, UID map, host owner | Provision source for mapped identity |
| `chown` on NFS returns `Operation not permitted` | NFS root-squash/ACL | Export config, server audit | Fix server-side mapping/ACL via storage owner |
| SELinux enforcing denies despite mode | LSM/labels | AVC audit, `ls -Z`, source path | Fix labels/policy narrowly |
| AppArmor profile blocks file/path | LSM | Profile/audit logs | Adjust profile with testing |
| Seccomp/privileged syscall denied | Syscall/privilege | Audit logs, runtime profile | Eliminate syscall need or minimal policy |
| BuildKit `RUN mkdir` blocked | Build `USER` + parent mode | Dockerfile order, build logs | Create/chown dir before `USER` |
| BuildKit cache unwritable | Cache mount perms | Mount `uid/gid/mode`, parent dirs | Provision parent and cache options |
| App cannot bind low TCP port | Capability/network namespace | Port, UID, kernel/runtime policy | App uses unprivileged port; publish separately |
| `password authentication failed` from DB | DB auth | Role/secret version/DB logs | Fix issuer/role; never `chmod` volume |
| `permission denied for table` from SQL | DB grants | Role/schema/table grants | Fix DB authorization |
| Fails only after Compose override | User/mount override | `docker compose config`, `.Mounts` | Fix effective config, not only base YAML |
| Fails only on Docker Desktop | File sharing/OS ACL | Backend/context/source ownership | Use compatible mounts/file sharing |
| Fails after changing Compose project | Volume name/source changed | `compose ls`, `volume ls`, `.Mounts` | Reattach right volume and owner; don't prune |

### 17.1. Minimum Ticket Evidence

A reproducible report should capture:

```text
Environment: Engine version + OS/backend + rootless/rootful
Docker context: endpoint type, redacted daemon host
Operation: build / up / run / exec / app write / port bind
Error: verbatim error + timestamp, zero credentials
Service/container: owner-confirmed name/ID; image tag/digest
Effective user: UID/GID + supplementary groups
Target path/operation: open create/read/execute/chown/listen...
Mount: Type, Source (redacted), Destination, RW
File metadata: owner UID/GID, mode, ACL/label if relevant
Security controls: readonly rootfs, SELinux/AppArmor/seccomp/userns
Change history: recent image/Compose/volume/host permission edits?
Hypothesis: testable cause
Test result: before/after in authorized environment
Rollback/owner: explicit
```

Never attach **full `docker inspect`**, `.env`/secret files, private keys, unredacted full app logs, or database dumps.

### 17.2. Common Read-Only Inspection Commands

```bash
# Docker API/context:
docker context show
docker version
docker compose ps -a
docker compose logs --tail 80

# Container metadata:
docker container inspect CONTAINER_NAME_OR_ID \
  --format 'User={{.Config.User}} Readonly={{.HostConfig.ReadonlyRootfs}}'
docker container inspect CONTAINER_NAME_OR_ID \
  --format '{{json .Mounts}}'

# Named volume identity:
docker volume inspect VOLUME_NAME

# For containers with a shell and authorized inspection:
docker exec CONTAINER_NAME_OR_ID id
docker exec CONTAINER_NAME_OR_ID sh -c 'ls -ld /data; test -w /data'
```

`test -w` can exit non-zero **without printing anything**; interpret it alongside actual modes, mount policies, and application syscalls. Also distinguish lacking `/bin/sh` (distroless) from app startup failure.

## 18. Controlled Remediation Runbook in Production

### 18.1. Before Changing Anything: Verify Scope and Impact

1. Confirm the **right Docker daemon/context** and workload owner.
2. Capture **verbatim original error**, exit code, timestamp, and failing operation.
3. Separate pre-container, exec-time, and in-application failures.
4. Inspect **image digest/version**, merged Compose config, `.Mounts`, and runtime user.
5. Classify the target: **writable layer / volume / bind / tmpfs / secret / config**.
6. Gather file metadata, ACLs, and LSM denials from the **actual daemon host**.
7. Verify whether **business data** or secrets live in the source before changing permissions.
8. Confirm backups/restores or rollback plans, especially for database volumes and production filesystems.

### 18.2. Pick the Remediation Matching Verified Root Cause

| Verified cause | Preferred change | Avoid |
| --- | --- | --- |
| Missing execute bit in image | Fix mode via `COPY --chmod`/build pipeline | Switching runtime to root or privileged |
| Shebang/interpreter/CRLF | Fix source/line endings/base image | Loosening unrelated file permissions |
| Parent dir blocks app UID writes | App-owned dedicated dir or scoped group ACL | `chmod -R 777` on application root |
| Wrong host bind source owner | Provision path/ACL on daemon host | Blindly chowning unverified sources |
| Existing volume UID mismatch | Planned data migration/init job with backup | Resetting/deleting production volumes |
| Readonly rootfs needs scratch | `tmpfs`/writable submount, adjust app path | Disabling all hardening unconditionally |
| SELinux/AppArmor denial | Targeted policy/labeling on exact source/action | Arbitrarily setting `--security-opt label=disable` |
| Rootless/userns ID mapping | Provision for mapped identity or supported backend | Chowning data-root or granting host root |
| BuildKit cache mount | Create parent cleanly, set cache `uid/gid/mode` | Wiping all builder data |
| Secret file read denied | Proper secret delivery/provisioning for user | Printing secrets or making world-readable |
| Docker socket denied | Trusted client/runner/host authorization | World-writable socket chmod |
| DB grants denied | Role grants/migrations via DB owner | Tweaking Linux file permissions |

### 18.3. Post-Change Verification

In staging or a test daemon:

- **Positive test:** exact process identity opens/writes/executes the **exact path** cleanly.
- **Negative test:** an **unauthorized** user/service remains denied; permissions did not leak across files/containers.
- **Persistence test:** recreating the container still works when writable paths use named volumes or provisioned sources, not manual layer hacks.
- **Hardening test:** read-only configs, secrets, rootfs, and SELinux/AppArmor/seccomp remain active.
- **Application test:** healthchecks, API calls, DB transactions, and logs succeed—not just `docker compose ps` showing `Up`.
- **Rollback test:** verified path back to prior image/config/permissions if regressions appear.

For a non-root app, "writable as UID 0" **is not a positive test**. Test with the **exact UID/GID, namespace, and mount source** used by the real process.

### 18.4. Recovering After Accidental Over-Broad Permission Edits

If someone accidentally ran `chmod -R`/`chown -R` on a volume or host source:

1. Stop making further edits; determine the **exact scope** touched.
2. Do not guess commands to "reverse" it without knowing original permissions.
3. Restore ACLs/owners/modes from infrastructure config, filesystem metadata backups, audit trails, or verified snapshots.
4. Preserve relevant evidence if secret exposure or boundary breach is suspected.
5. Test the application and **other** services sharing that source afterward.

Running `chmod -R 755` to "undo 777" can leave **secret files** world-readable/executable or break needed group writes; it is not a safe default rollback.

### 18.5. Never Compromise Availability or Stateful Data Integrity

Changing permissions on a running database volume can trigger I/O errors, failed transactions, or corruption if incompatible. In production:

- Respect **maintenance windows**, owners, and incident severity.
- Complete database-aware backups and verify restore tests first.
- Never `chown` an active DB data directory while writes continue unless following an explicit DB/storage runbook.
- Verify image major version, `PGDATA` path, and startup user contract.
- Keep auth/DB grant errors separate from filesystem permissions.

**Silencing `permission denied` at the cost of lost data or exposed secrets is not a successful fix.**

## 19. Security Checklist: Fixing Permissions Without Over-Privilege

When resolving `permission denied`, it is easy to confuse **making the app run** with **preserving trust boundaries**. Opening permissions on host sources, the Docker socket, or secret files can expose data across containers and users.

### 19.1. Least-Privilege Filesystem Layout

| Directory/file | Purpose | Policy to consider |
| --- | --- | --- |
| `/app` or `/usr/local/bin` | Code and executables | Generally non-writable at runtime; execute bits only where needed |
| `/etc/myapp` | Configuration | Read-only mount/file updated via deploy pipeline |
| `/run/secrets/...` | Credentials | Read-only, readable only by the target workload/user |
| `/tmp` | Scratch files | Writable `tmpfs` with size quota/mode if required |
| `/var/lib/myapp` | Persistent app state | Named volume/storage with explicit owner/grants |
| `/var/log/myapp` | App-managed log files if mandatory | Open only target path with rotation/retention |
| `stdout`/`stderr` | Container logging | No write access needed to Docker internal log paths |
| `/var/run/docker.sock` | Docker daemon control plane | **Never mount into ordinary application containers** |
| Host `/srv/...` bind source | Host-managed data | Owner-governed ACL/ownership, never broadly open |
| Docker daemon `data-root` | Engine metadata/volumes/image state | Managed solely by trusted operators/daemon |

Design app containers with:

- **One stable least-privilege runtime UID/GID** per image contract.
- App-writable directories separated from executables and config directories.
- State directories backed by dedicated **volume/storage lifecycles** and backups.
- Secrets and configs isolated from writable state, with zero plaintext credentials logged.
- When two services share data, prefer an API/queue or narrowly scoped ACL/group over sharing UID 0.
- Health probes and startup scripts requiring no host-wide permission edits.

### 19.2. Test "No Privilege Expansion" After Remediation

Suppose Service A couldn't read `/data/shared/report.txt`, so you added group 3000. Verify:

1. Service A now reads the exact needed file/directory.
2. Unauthorized Service B **still cannot** read sensitive data.
3. Private keys/token configs keep their strict mode/ACL per policy.
4. Other directories on the same host source were **not** unintentionally `chown`/`chmod`ded.
5. Peer containers sharing the volume experience no unexpected UID/behavior shifts.
6. Recreating or pulling a new image does not break permission provisioning.
7. Rootless/userns/SELinux were not disabled just to pass tests.

A single positive check like `touch /data/test` does not prove security holds; **negative tests** catch over-permissive mistakes.

### 19.3. Secret Permission Errors May Signal a Security Incident

If an operator troubleshoots secret access by printing plaintext files, pasting full `docker inspect` into tickets, or exposing host paths, secrets can leak via:

- Terminal history/session recordings and CI logs.
- Docker image layers/build caches via improper `ARG`/`ENV`.
- Container metadata/environment variables.
- Backups/snapshots of host sources or volumes.
- Logging platforms, issue trackers, or screenshots.

If real secrets may have been exposed, **assess scope, rotate/revoke at the issuer, audit access, and close the leak path**; merely `chmod`ding the file does not revoke an already-leaked secret.

### 19.4. Distinguish File Permissions from Docker Daemon Privileges

If a workload holds the rootful Docker socket, restricting UID/GID inside the container **is insufficient** whenever that user can connect to the socket and issue unrestricted API calls—the daemon controls host-wide resources.

Thus "running Docker CLI inside a container after adding `group_add`" can amount to **granting infrastructure control**, not fixing a plain filesystem error. Never pass Docker API credentials, SSH private keys, or a rootful socket to internet-facing containers or untrusted PR CI runners.

### 19.5. When Is Temporary Root Setup Acceptable?

Some images/databases need **one-time provisioning** to initialize directory ownership via a trusted init container/job before the non-root workload launches. That differs operationally from **running the app permanently as root**.

Acceptable only when:

- The target volume/path **has verified, explicit ownership**.
- Stateful data has verified backups/rollback.
- Operations are minimal, idempotent, and never blindly `chown` entire volumes/hosts.
- Setup requires no `--privileged`, host PID, Docker socket, or disabled security policies.
- The runtime app subsequently runs under least-privilege UID/GID and passes verification.

On cloud platforms, managed CSI drivers/volumes often provide native permission provisioning; prefer supported mechanisms over ad-hoc root helpers.

## 20. Applied Exercises and Self-Evaluation

### Exercise A — Classify the Fault Layer

Classify each message into **daemon socket**, **runtime executable**, **filesystem DAC**, **read-only mount**, **LSM/security policy**, **database auth/ACL**, or **other**:

1. `permission denied while trying to connect to Docker daemon socket`.
2. `exec: "/app/start.sh": permission denied`.
3. `mkdir: cannot create directory '/data/x': Read-only file system`.
4. `ERROR: permission denied for table invoices`.
5. `psql: FATAL: password authentication failed`.
6. `chown: /mnt/nfs/data: Operation not permitted`.
7. `exec format error`.
8. `permission denied` opening a file on a SELinux-enforcing host despite permissive mode bits.

**Hints:** (1) daemon, (2) runtime executable, (3) read-only mount, (4–5) DB authorization, (6) remote storage/userns privilege, (7) binary/interpreter, (8) LSM after ruling out DAC.

### Exercise B — Fixed Image Permissions Yet Left Host Source Unchanged

Image has:

```dockerfile
RUN mkdir -p /app/cache && chown 10001:10001 /app/cache
USER 10001:10001
```

Compose has:

```yaml
services:
  api:
    image: example/api:1.0
    volumes:
      - ./cache:/app/cache
```

On the Linux host, `./cache` is owned by UID 0, mode `0755`. The API still cannot write. Why? List **step-by-step observations** before fixing and two remediation options less privileged than running as root. Which machine owns `./cache` under a remote Docker context?

### Exercise C — Execute Bit and CRLF

A `start.sh` file has mode `0644` and header `#!/bin/sh`. Dockerfile uses:

```dockerfile
COPY start.sh /app/start.sh
ENTRYPOINT ["/app/start.sh"]
```

1. What error can happen?
2. Which part does `COPY --chmod=0755` solve?
3. If the file has CRLF or the image lacks `/bin/sh`, what else must you inspect?
4. If Compose bind-mounts `/app` from the host, does Dockerfile `--chmod` still govern the runtime file?
5. Why shouldn't you use a privileged container to resolve this?

### Exercise D — Choose Proper Non-Root UID/GID

Container process UID 10001/GID 10001 must write to `/shared` owned by UID 2000/GID 3000, mode `2770`. What supplementary group design fits? How do you verify `id -G`, user namespaces, ACLs, and umask? If another service also shares group 3000, which directories must remain restricted?

### Exercise E — Named Volume Persisting Across Recreates

A service previously ran as UID 1000, and volume `appdata` contains files owned by UID 1000. The new release switches to UID 10001 and fails to write.

Draft an ownership migration plan with backup/maintenance window; distinguish **image-layer ownership** from **existing volume contents**. Why shouldn't you delete the volume or run `chown -R` across the daemon data-root?

### Exercise F — Read-Only Rootfs Still Needing Temp Files

An API needs to write `/tmp/upload.tmp` while rootfs is `read_only: true`. Design a size/mode-scoped `tmpfs` mount and explain `EROFS` vs. `EACCES`. If the file must survive restarts, why is `tmpfs` the wrong choice?

### Exercise G — `permission denied` with Compose Secret

Service config:

```yaml
services:
  worker:
    image: example/worker:1.0
    user: "10001:10001"
    secrets: [api_key]
secrets:
  api_key:
    file: ./secrets/api_key.txt
```

Host file has mode `0600`, owned by a different user. Worker cannot read `/run/secrets/api_key`. Explain the `uid/gid/mode` limitation with local Compose `file:` sources, how to inspect without printing plaintext, and a secret-provisioning strategy supporting non-root users with proper IAM/ACLs.

### Exercise H — SELinux vs. NFS Are Different

Two hosts both have a `0770` bind directory; one uses SELinux on ext4, the other uses NFS with root-squash. The app cannot write on either.

What **different** checks are needed? Why aren't `:Z`/`:z` fixes for NFS root-squash, and why might `chown` as container root still be rejected by the NFS server?

### Exercise I — Docker Socket Permissions

A developer wants Docker CLI inside a CI job running untrusted PRs. The job gets denied at `/var/run/docker.sock`, and an operator suggests `chmod 666`.

Analyze the trust boundary and risk to the rootful daemon. Propose an isolated runner, rootless builder, or trusted deploy pipeline instead. Why can even a `:ro` socket mount still grant excessive Docker API control?

### Exercise J — Docker Desktop and Remote Docker

A developer sees `./uploads` on their laptop owned by their user, yet the container on a remote Linux host gets permission denied writing `/app/uploads`.

Distinguish client working directory, effective Compose bind source, and daemon host path. Where should you inspect Docker context, `docker compose config`, `.Mounts`, and metadata? Why is `ls -l ./uploads` on the laptop insufficient?

### Exercise K — BuildKit Cache and `USER`

Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.22
RUN addgroup -g 10001 app && adduser -D -u 10001 -G app app
USER 10001:10001
RUN --mount=type=cache,target=/home/app/.cache \
    sh -c 'echo cached > /home/app/.cache/file'
```

The build fails because the cache directory is unwritable. Describe how to check parent paths and cache ownership, apply `uid`, `gid`, and `mode` options, and explain why editing `services.api.user` in Compose does not affect Dockerfile `RUN`. If the cache already existed from an earlier build, what should you check before resetting it?

### Exercise L — Which Permission Layer Is a Privileged Port?

A container server running as UID 10001 tries to listen on port 80 and gets `bind: permission denied`. A developer suggests `chmod 777 /var/run`. Refute this and propose listening on port 8080 inside the container and publishing/proxying at the host when appropriate; distinguish low-port binding permissions, rootless host port publishing, and `address already in use`.

### Exercise M — SQL Permissions vs. Linux File Permissions

An app connects to PostgreSQL yet `SELECT * FROM invoices` fails:

```text
ERROR: permission denied for table invoices
```

Investigate **database role/schema/table grants**, not `chmod` on the PostgreSQL volume. What minimal privileges should a least-privilege fix grant and how do you verify them? Why shouldn't you grant the runtime app superuser just to make `SELECT` pass?

### Exercise N — Surviving Recreate

An operator runs `docker exec` into a running container, fixes `/app/data` modes, and the app works. After `docker compose down`/`up`, the failure returns.

Check whether `/app/data` is in the writable layer, a named volume, or a bind source. For each case, how does a permission edit behave across lifecycles? Propose **encoding remediation into the Dockerfile, provisioning, or infrastructure config** instead of live manual instance edits.

### Exercise O — Negative Access Testing

A team adjusts permissions so the `reader` API can write `/shared`, yet accidentally leaves `/shared/keys/private.pem` readable by every container.

Design positive and negative tests: authorized UID/GID/service can write the target directory, peer service is denied reading the private key, configs stay read-only, and runtime lacks the Docker socket. What logs/backups prove the ACL scope was corrected cleanly?

### Exercise P — Write a 10-Step Runbook

A production API on Docker Compose suddenly reports `permission denied` writing `/var/lib/myapp/state.db` after running fine previously.

Detail all 10 steps:

1. Project context/daemon/owner.
2. Verbatim original error, logs, and timestamps.
3. Runtime user and supplementary groups.
4. Effective Compose model, image digest, and recent changes.
5. `.Mounts`: `Type`, `Source`, `Destination`, `RW`.
6. Host/volume ACL/SELinux/userns/driver metadata.
7. Storage quotas, read-only state, and `EROFS`/`ENOSPC` checks if relevant.
8. Backup, scope, and change approval before editing.
9. **Smallest possible change** on the right owner/path.
10. Positive + negative tests, recreate test, rollback, and documentation.

Explain why `chmod -R 777`, `--privileged`, rootful Docker socket access, or deleting volumes are improper diagnostic steps.

### Exercise Q — True/False Classification

| Statement | Assessment |
| --- | --- |
| "`permission denied` is always caused by running non-root." | **False** |
| "Docker client socket denial occurs before the app's runtime filesystem." | **True** |
| "A `0644` script can fail when used as an exec-form `ENTRYPOINT`." | **True** |
| "`COPY --chown` fixes ownership of host bind mounts at runtime." | **False** |
| "`--read-only` can block even UID 0 from writing to the rootfs." | **True** |
| "Existing named volumes automatically sync new image permissions on every deploy." | **False** |
| "Directory write permission differs from file write permission." | **True** |
| "`group_add` adds supplementary groups yet does not bypass SELinux/ACL/userns mapping." | **True** |
| "`chmod 777` is best practice when an API cannot write a DB volume." | **False** |
| "AppArmor/SELinux can deny access even when mode bits look open." | **True** |
| "Root inside a container is always root on an NFS server." | **False** |
| "A Docker Compose secret backed by a host file is automatically encrypted at rest." | **False** |
| "`read_only: true` automatically makes all volumes read-only." | **False** |
| "Mounting the Docker socket `:ro` limits the API to HTTP GET." | **False** |
| "`exec format error` should be fixed with `chmod`." | **False** |
| "DB `permission denied for table` is a SQL privilege error." | **True** |
| "Both positive and negative tests must run after fixing permissions." | **True** |

### Self-Assessment Rubric

| Competency | Evidence of mastery |
| --- | --- |
| Error classification | Separates socket, runtime exec, filesystem, policy, DB ACL |
| Error codes | Distinguishes `EACCES`/`EPERM`/`EROFS`/`ENOENT`/`ENOEXEC`/`ENOSPC` |
| Docker context | Knows which daemon Docker commands target |
| Identity | Understands UID/GID, supplementary groups, ACLs, parent search |
| Build/runtime | Distinguishes Dockerfile `USER`/`COPY --chown` from Compose `user` |
| Mount semantics | Reads `.Mounts.Type/Source/Destination/RW` |
| Storage lifecycle | Knows writable layers, volumes, and bind sources have distinct owners/lifecycles |
| Read-only policies | Keeps hardening while opening narrow writable paths |
| LSM/userns | Never treats SELinux/rootless/NFS with blanket `chmod` |
| Scripts | Analyzes execute bit, shebang, CRLF, `noexec`, image platform |
| CI/BuildKit | Fixes build-time errors at the build stage |
| Security | Never grants excessive privileged/socket/root access to clear errors |
| Hands-on | Completes all three dummy-data labs without touching production |
| Operations | Uses runbooks, rollbacks, positive/negative tests, and data backups |

## 21. Checklist Before Marking a Permission Issue Resolved

Use this checklist in code reviews, change requests, and incident tickets. Mark an item PASS only with **evidence from the exact daemon, process, mount, and backend**.

| Check category | Question | Evidence |
| --- | --- | --- |
| Context | Did CLI target the right Docker daemon/host? | `docker context show`, Engine info |
| Layer | Did error come from client, daemon, runtime, app, or external backend? | Logs, exact error, operation |
| Errno | `EACCES`, `EPERM`, `EROFS`, `ENOENT`, `ENOEXEC`, or `ENOSPC`? | Error string/syscall/timestamp |
| Image | Changed Dockerfile/`ENTRYPOINT`/architecture? | Image digest, build logs |
| Entrypoint | Execute bit, shebang, interpreter, CRLF/`noexec` valid? | Source/image inspection |
| Effective user | Which UID/GID/supplementary groups does the real process use? | `id`, process metadata |
| Parent paths | Do all traversed directories grant search permission? | `stat`, `namei`, ACL |
| Mount type | Is target a volume, bind, `tmpfs`, secret/config, or writable layer? | `docker inspect .Mounts` |
| Mount RW | Is rootfs or target mounted read-only? | Inspect readonly rootfs and `RW` |
| Owner | Who owns the source and who is authorized to change it? | Host/volume owner metadata |
| SELinux | Any AVC denial/context mismatch? | SELinux policy + audit |
| AppArmor/seccomp | Did security profiles block the action? | Runtime config + audit |
| Rootless/userns | How do container UIDs map to the host? | Daemon mode, ID mappings |
| Remote backend | Do Docker Desktop/NFS/SMB/cloud storage ACLs differ? | Storage/OS/driver evidence |
| BuildKit | Is it a build cache/source/secret error vs. runtime? | Builder logs, Dockerfile order |
| DB/app ACL | Did the error come from SQL/HTTP/registry auth? | Dependency logs/status |
| Scope | Were only the required path/volume/service touched? | Change diff and owner |
| Durability | Real data unharmed, with backup/rollback ready? | Backup/restore report |
| Positive test | Authorized process succeeds? | Tested under exact UID/GID |
| Negative test | Unauthorized workloads remain denied? | Access-denial checks |
| Recreate test | Do permissions hold after recreate/restart? | Deploy rehearsal |
| Secrets | Zero plaintext leaked in images/logs/tickets? | Redaction/scanning |
| Incident audit | Cause and remediation logged to prevent recurrence? | Ticket, policy, CI regression test |

### 21.1. Compact Practical Checklist

```text
[ ] Which layer emitted the error?
[ ] Is the Docker client targeting the right daemon?
[ ] Which UID/GID executes the process?
[ ] Is the path under a mount? Type/Source/Destination/RW?
[ ] Are parent execute/search bits, owner/group/ACL right?
[ ] Are rootfs/mounts read-only, tmpfs/noexec/quota constrained?
[ ] Are SELinux/AppArmor/seccomp/rootless/userns/NFS involved?
[ ] Do build-time image permissions differ from runtime bind/volume?
[ ] Are the minimal change and rollback approved?
[ ] Do positive/negative tests pass on dummy data or staging?
[ ] Are data, secrets, volumes, and host still safe?
[ ] Is the fix encoded in image/Compose/provisioning, not just docker exec?
```

### 21.2. Four Criteria of a Complete Remediation

A sound fix satisfies all four simultaneously:

1. **Functionality:** required operations succeed cleanly.
2. **Least privilege:** no extra permissions opened for unrelated users/services.
3. **Persistence:** remediation survives recreate/redeploy per image/volume/bind lifecycle.
4. **Recoverability:** backed by backups, auditability, and rollback without risking data or secrets.

Satisfying only (1) by enabling `--privileged`, root, or `0777` leaves the underlying cause and security boundary broken.

## 22. Conclusion

In Docker, **`permission denied` is never a single failure**. Docker CLI can be blocked at the **daemon API socket**; OCI runtime can fail executing the entrypoint; a non-root process can fail writing a directory; a bind mount can **mask file permissions inside the image**; an old volume can carry legacy ownership after deployment; `read_only: true` can reject rootfs writes; and SELinux/AppArmor/seccomp, rootless/userns, NFS ACLs, or Docker Desktop file sharing add further boundaries.

A reliable diagnostic workflow is:

```text
Identify error origin and errno
    ↓
Check Docker daemon/context and container state
    ↓
Check UID/GID + file/parent ACLs + mounts + security policy
    ↓
Reproduce with dummy data in an authorized environment
    ↓
Fix exact artifact, path, or policy with least privilege
    ↓
Verify positive + negative + recreate + backup/rollback
```

**Never use `--privileged`, `chmod 777`, rootful Docker socket mounts, or deleting volumes as default permission fixes.** A successful remediation lets the application perform its job **without exposing credentials or peer services' data**, without corrupting databases, and continues working across container recreations.

At the Dockerfile layer, configure `USER`, `COPY --chown`/`--chmod`, parent directories, and entrypoints accurately. At runtime, inspect **`docker inspect .Mounts`** and real ownership of named volumes/bind sources instead of guessing from in-container paths. At the OS layer, verify SELinux/AppArmor/userns/NFS/Windows semantics. At the app layer, avoid confusing SQL/HTTP authorization with Linux filesystem permissions. Finally, codify fixes in **images, Compose/provisioning, and CI regression tests** rather than relying on fragile manual `docker exec chmod` tweaks.

## References

The links below help verify behavior for your exact Docker Engine, Compose, Dockerfile frontend, OS, and storage driver versions. Always review version-specific docs before applying permission changes.

- [Docker Docs — Docker Engine security](https://docs.docker.com/engine/security/): Docker daemon privileges, rootful control plane, and protecting the Docker API.
- [Docker Docs — Protect the Docker daemon socket](https://docs.docker.com/engine/security/protect-access/): Unix socket, SSH, TLS, remote daemon access, and client authorization.
- [Docker Docs — Linux post-installation steps](https://docs.docker.com/engine/install/linux-postinstall/): the `docker` group and privilege implications of rootful daemon access.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `USER`, `WORKDIR`, `ENTRYPOINT`, `COPY --chown`, `COPY --chmod`, and build-time filesystems.
- [Docker Docs — Docker run reference](https://docs.docker.com/reference/cli/docker/container/run/): `--user`, mounts, `--read-only`, capabilities, and runtime options.
- [Docker Docs — Docker exec reference](https://docs.docker.com/reference/cli/docker/container/exec/): executing commands inside containers and selecting users.
- [Docker Docs — Docker inspect reference](https://docs.docker.com/reference/cli/docker/inspect/): `Mounts`, `Config.User`, `HostConfig`, `State`, and runtime metadata.
- [Docker Docs — Docker container diff](https://docs.docker.com/reference/cli/docker/container/diff/): filesystem changes in a container relative to its image.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host source, container target, `readonly`, SELinux `z`/`Z`, mount obscuring, and remote daemons.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): named/anonymous volumes, permissions, mount behavior, and lifecycle.
- [Docker Docs — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): scratch filesystems, size/mode, and lifetime.
- [Docker Docs — Compose services reference](https://docs.docker.com/reference/compose-file/services/): `user`, `group_add`, `read_only`, `security_opt`, `cap_drop`, `volumes`, `tmpfs`, `secrets`.
- [Docker Docs — Compose volumes reference](https://docs.docker.com/reference/compose-file/volumes/): top-level volume resources, drivers, project scopes, and `external`.
- [Docker Docs — Compose secrets reference](https://docs.docker.com/reference/compose-file/secrets/): top-level secret sources `file`, `environment`, `external`.
- [Docker Docs — Manage secrets securely in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/): secret file mounts, `/_FILE` convention, and protecting sensitive data.
- [Docker Docs — Compose config](https://docs.docker.com/reference/cli/docker/compose/config/): merged config, interpolation, and relative path resolution.
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): daemon/user namespaces and permission/resource/network limits.
- [Docker Docs — User namespace remapping](https://docs.docker.com/engine/security/userns-remap/): UID/GID host mapping and impact on bind source ownership.
- [Docker Docs — AppArmor security profiles](https://docs.docker.com/engine/security/apparmor/): profiles/denials and observing Linux policy.
- [Docker Docs — Seccomp security profiles](https://docs.docker.com/engine/security/seccomp/): syscall filtering and why not to disable profiles blindly.
- [Docker Docs — BuildKit cache mounts](https://docs.docker.com/build/cache/optimize/): `RUN --mount=type=cache`, cache lifecycle, and build optimization.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): `RUN --mount=type=secret` and separating build-time vs. runtime secrets.
- [Docker Docs — Docker Desktop Settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/): filesystem/file sharing, backend, and platform limits.
- [Docker Docs — Docker Engine storage overview](https://docs.docker.com/engine/storage/): image layers, container writable layers, mount types, and persistence.
- [OWASP — Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html): least privilege, non-root containers, Docker socket, and hardening.
- [Linux man-pages — chmod(2)](https://man7.org/linux/man-pages/man2/chmod.2.html): file mode/permission semantics.
- [Linux man-pages — credentials(7)](https://man7.org/linux/man-pages/man7/credentials.7.html): Linux UID/GID, supplementary groups, and process credentials.
- [Linux man-pages — path_resolution(7)](https://man7.org/linux/man-pages/man7/path_resolution.7.html): directory search/traversal permissions during path lookup.
- [Linux man-pages — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): fine-grained privileges via Linux capabilities.
