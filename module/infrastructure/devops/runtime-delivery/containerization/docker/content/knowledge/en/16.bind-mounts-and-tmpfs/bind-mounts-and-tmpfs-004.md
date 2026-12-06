# Mounting Files or Directories in Read-Only Mode

## 1. Why Use a Read-Only Mount?

An application container often needs to **read** configuration files, CA certificates, templates, or host-managed assets, without **needing permission to modify** those files. If a host directory is mounted into a container in the default writable mode, a software bug, startup script, or compromised process could modify or delete data directly on the host. Attaching a **read-only mount** narrows permitted operations: the container can read authorized content, but cannot write through that mount point under normal conditions.

For example, an API service needs to read `/srv/myapp/config/app.yml` provided by the operations team. Instead of baking the file into the image or mounting it writable, you can use:

```bash
docker run --rm \
  --mount type=bind,source=/srv/myapp/config/app.yml,target=/etc/myapp.yml,readonly \
  alpine:3.21 cat /etc/myapp.yml
```

This is a **syntax** example; `/srv/myapp/config/app.yml` must be an actual file **on the machine running the Docker daemon**, and the user must be allowed to read it. Do not run verbatim in production without confirming paths and file contents.

This lesson belongs to the **Bind Mounts and tmpfs** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. The knowledge connects to Docker Engine, Dockerfiles/BuildKit, Compose, data management, access control, and supply-chain security: an application image does not dictate what gets mounted when creating a container, and a mount's read-only mode is **part of the runtime design**.

After this lesson, you will be able to:

1. Explain bind mounts, `source`, `target`, and `readonly`/`ro`.
2. Mount a **single file** or an **entire directory** from the host into a container in read-only mode using `--mount` or `-v`.
3. Declare read-only mounts in Docker Compose and distinguish them from service-level `read_only`.
4. Verify that a container can read but cannot write through the mount, while recognizing effects on host files.
5. Distinguish read-only bind mounts from read-only named volumes, tmpfs, and read-only root filesystems.
6. Troubleshoot file/directory type mismatches, read permissions, host paths, SELinux, Docker Desktop, and config updates.
7. Understand the security limits of `:ro`, especially regarding the Docker socket, nested mounts, and sensitive data.

> **Scope:** The practical commands target **Linux containers** and POSIX terminals (Bash/zsh). Docker Desktop on Windows/macOS uses a path-sharing layer from the host into a Linux VM; PowerShell path syntax and file permissions may differ. Do not apply POSIX/SELinux rules verbatim to Windows containers.

## 2. Nature of a Read-Only Bind Mount

A **bind mount** exposes a path from the **Docker daemon host** at a path inside the container. Typically:

- `source` (or `src`): the path **on the host/daemon** containing the file or directory.
- `target` (or `dst`/`destination`): the location **inside the container** where the app accesses it.
- `readonly` or `ro`: requests the mount in a mode that **disallows writing through the mount**.

```mermaid
flowchart LR
    Host["Host filesystem\n/srv/app/config/"] --> Bind["Bind mount\nread-only"]
    Bind --> Container["Container\n/etc/app-config/"]
    App["Application"] -->|Read| Container
    App -.->|Write: denied| Container
    Admin["Host administrator"] -->|Can still edit source| Host
```

Crucially, **read-only on the container side does not lock the file on the host**. A host administrator or another container with write permission to the same source can still change the data. A process inside the container that re-opens/reads the file after the host edits it may see the new data depending on update/file-binding mechanics and application caching behavior.

### 2.1. Bind Mounts Are Writable by Default

If `ro`/`readonly` is omitted, a bind mount is normally created in **read-write** mode. Therefore, this is not merely a visibility setting; it directly affects whether host files can be modified through the mount.

| Case | Container reads via mount | Container writes via mount | Host writes to source |
| --- | --- | --- | --- |
| Default `rw` bind mount | Yes, if read permission allows | Yes, if mount and file permissions allow | Follows host permissions |
| `ro`/`readonly` bind mount | Yes, if read permission allows | **Denied** through that mount | Follows host permissions |
| No mount | Does not see host data at that path | Affects only container filesystem if permitted | Unrelated |
| `--read-only` rootfs with a separate `rw` mount | Yes, per mount | Can write to permitted `rw` mounts | Follows host permissions |

Neither `ro` nor in-container privileges **grant read permission** if host UID/GID, ACLs, or MAC policies deny it. Nor should a root process inside the container be assumed able to bypass all mount security rules, especially with rootless Docker, user namespaces, or SELinux.

### 2.2. Do File Mounts and Directory Mounts Differ?

There are two source types:

- **File → file**: mounts an individual configuration file onto a container file path. Appropriate when you only want to expose one artifact to the application.
- **Directory → directory**: mounts a directory containing multiple files onto a container directory path. Suitable for config sets, templates, or static assets.

Mounting a file does not automatically grant access to its entire parent directory; mounting a directory makes child items in the source visible at the target per filesystem permissions and semantics. Do not mount a large host directory just because you need one small file.

### 2.3. Existing Data at the Target Will Be Obscured

If the image already contains `/etc/myapp/default.yml` and you bind-mount a host directory onto `/etc/myapp`, the original directory contents in the image are **hidden from the container at the mount point** while the container uses the mount. Docker does not automatically merge the two sets of files.

Do not fix missing-file errors by arbitrarily overwriting or deleting host contents. Check whether the application expects files baked into the image or files supplied via the mount. A bind mount on the wrong target can hide an entire path the app relies on.

## 3. Docker CLI Syntax: `--mount` and `-v`

### 3.1. `--mount`: Explicit Type/Source/Target/Readonly

With an existing host directory:

```bash
docker run --rm \
  --mount type=bind,source=/srv/myapp/config,target=/etc/myapp,readonly \
  alpine:3.21 ls -la /etc/myapp
```

Components:

- `type=bind` specifies a bind mount from a host path.
- `source=/srv/myapp/config` is the **absolute** host path from the Docker daemon's perspective.
- `target=/etc/myapp` is the absolute path inside the container.
- `readonly` is a valueless flag equivalent in intent to `ro`; in supported versions you can write `readonly=true`.
- `--rm` only cleans up the **container** after the command finishes; it **does not delete** the host source.

`--mount` has the advantage of making the mount type explicit and usually **failing with an error if the bind source does not exist yet**, preventing accidental host directory creation from typos.

### 3.2. `-v`/`--volume`: Shorthand with `:ro`

The same intent can be written:

```bash
docker run --rm \
  -v /srv/myapp/config:/etc/myapp:ro \
  alpine:3.21 ls -la /etc/myapp
```

General syntax:

```text
-v <host-path>:<container-path>[:options]
```

For a bind mount, put `:ro` in options to prevent writing from the container. Omitting `:ro` normally defaults to `rw`. On Windows/PowerShell, host paths contain drive letters like `C:` and different quoting rules; check suitable Docker Desktop syntax rather than forcing Windows paths into Linux examples.

**Warning:** With `-v`, when the host source **does not exist yet**, Docker can often create a **directory** at that source path. If you meant to mount a *file* but mistyped its name, the result may be a new directory followed by a container mount-type mismatch failure. `--mount type=bind` catches typos more reliably in safety-critical workflows.

### 3.3. Comparing the Two Syntaxes

| Feature | `--mount` | `-v` / `--volume` |
| --- | --- | --- |
| Declaration style | Explicit key/value pairs | Colon-separated shorthand |
| Read-only | `readonly` or `ro` per supported syntax | `:ro` |
| Clarity of type/source/target | Explicit | Concise, yet easy to confuse with volume names |
| Missing bind source | Usually fails immediately | May create the source as a **directory** |
| Complex path handling | Quote and check parser; commas act as delimiters | Quote and watch colons/OS behavior |
| Use in security-focused examples | **Preferred** when preventing accidental host path creation | Suitable when the source is already verified |

Paths with spaces should be quoted for your shell. In both forms, the **source belongs to the daemon host**; if the Docker CLI targets a remote Docker Engine, you cannot arbitrarily attach files that exist only on the operator's laptop.

## 4. Lab 1: Mounting a Single Read-Only File and Testing Writes

The following steps run on a **Docker daemon using Linux containers** and a POSIX terminal. Choose an isolated lab directory you have permission to modify; do not use real system files or production data.

### 4.1. Prepare the Source File

```bash
mkdir -p ro-bind-lab
printf 'mode=training\n' > ro-bind-lab/app.conf

# Inspect the exact file to mount.
ls -l ro-bind-lab/app.conf
cat ro-bind-lab/app.conf
```

In this lab, the host file is `$(pwd)/ro-bind-lab/app.conf`. The name `ro-bind-lab` is for this experiment only; if that directory already exists, use a new uniquely named directory to avoid overwriting files.

### 4.2. Mount the File into the Container with `--mount readonly`

```bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/ro-bind-lab/app.conf,target=/etc/lab.conf,readonly" \
  alpine:3.21 \
  cat /etc/lab.conf
```

Expected output:

```text
mode=training
```

The command only reads a file and then the container exits; the host file is not deleted. If the Docker context points to a remote daemon that does not share this path, the command may report that the source does not exist. Docker Desktop only works if the host directory is properly shared/mapped to the daemon VM.

### 4.3. Verify the Container Cannot Write Through the Mount

```bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/ro-bind-lab/app.conf,target=/etc/lab.conf,readonly" \
  alpine:3.21 \
  sh -c 'cat /etc/lab.conf; if printf "changed\n" >> /etc/lab.conf; then echo "UNEXPECTED: write succeeded"; exit 1; else echo "EXPECTED: read-only mount denied write"; fi'
```

Alpine's `/bin/sh` will attempt to append to the read-only mounted file. The expected result is an error like `Read-only file system` and printing `EXPECTED: read-only mount denied write`. Test on the **lab file** rather than an important file.

Check the host again:

```bash
cat ro-bind-lab/app.conf
```

The content is still `mode=training`. The stderr error message during the write test is the **expected result**, not a failure of the lab.

### 4.4. Using `-v :ro` for the Same Case

```bash
docker run --rm \
  -v "$(pwd)/ro-bind-lab/app.conf:/etc/lab.conf:ro" \
  alpine:3.21 \
  cat /etc/lab.conf
```

This command has the same intent: one source file and one target path, read-only. Do not drop `:ro` when switching between the two syntaxes. The `ro` flag applies at the **mount**, which differs from changing host file permission bits with `chmod`.

## 5. Lab 2: Mounting an Entire Directory Read-Only

### 5.1. Prepare Two Files in the Source Directory

```bash
mkdir -p ro-bind-lab/config
printf 'log.level=info\n' > ro-bind-lab/config/app.properties
printf 'Hello from templates\n' > ro-bind-lab/config/template.txt
```

### 5.2. Read Multiple Files While Blocking New File Creation Through the Mount

```bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/ro-bind-lab/config,target=/opt/config,readonly" \
  alpine:3.21 \
  sh -c 'ls -la /opt/config; cat /opt/config/app.properties; if touch /opt/config/new.txt; then echo "UNEXPECTED: write succeeded"; exit 1; else echo "EXPECTED: directory is read-only"; fi'
```

With a read-only bind mount, files can be read when permissions allow, while creating a child file in `/opt/config` must be denied. A program that only needs to read templates or config has no reason to receive write access to the whole source directory.

### 5.3. Host Updates Files After Container Creation

A `ro` mount **does not freeze a snapshot of the data**. The host can still edit `ro-bind-lab/config/app.properties`. If a process inside the container re-opens/reads the file through the same mount, it will generally see the new content written by the host.

However, distinguish carefully:

- An application may read configuration **only once at startup** and keep values in RAM, so host edits do not reload automatically.
- With a **single-file bind mount**, tools updating via *write temp file then atomic rename* can replace the host inode/path while the mount keeps pointing to the old file object. The container may then keep seeing old contents; behavior also depends on mount type, runtime, and filesystem.
- Bind-mounting a **directory** and having the app re-open files by path inside the directory sometimes works better with rename-based updates, though the app still needs an explicitly designed watcher/reload mechanism.

When controlled config updates are needed, use explicit config/release versions and **recreate or restart containers** per rollout policy when required, rather than assuming editing a host file makes all processes adopt new values instantaneously.

### 5.4. Scope of Write Restrictions

Even when the `/opt/config` bind mount is `ro`, the application can still write to **other** paths in the container's writable filesystem or separate `rw` mounts if allowed. Do not treat `ro` on one directory as making the entire container immutable.

## 6. Mounting Read-Only Files and Directories in Docker Compose

Docker Compose uses a service's `volumes` field to declare bind mounts. You can write short or long syntax, though when you want clear source/target intent and want to avoid accidentally creating host directories, **long syntax is usually easier to review**.

### 6.1. Compose Short Syntax with `:ro`

Suppose `compose.yaml` sits in the directory containing `ro-bind-lab/config` prepared in section 5:

```yaml
services:
  config-reader:
    image: alpine:3.21
    volumes:
      - ./ro-bind-lab/config:/etc/demo-config:ro
    command: ["cat", "/etc/demo-config/app.properties"]
```

In Compose, `./ro-bind-lab/config` is a relative host path, normally resolved from the **project/Compose file directory** under current Compose rules. It is **not** an internal container path. The container path is `/etc/demo-config`.

Run from the directory containing `compose.yaml`:

```bash
docker compose config
docker compose run --rm config-reader
```

The expected output is `log.level=info`. This lab uses `docker compose run --rm` as a **read-and-exit job**, requiring no background service or published ports.

### 6.2. Compose Long Syntax: `type: bind` and `read_only: true`

You can replace the service's `volumes` above with:

```yaml
services:
  config-reader:
    image: alpine:3.21
    volumes:
      - type: bind
        source: ./ro-bind-lab/config
        target: /etc/demo-config
        read_only: true
        bind:
          create_host_path: false
    command: ["cat", "/etc/demo-config/app.properties"]
```

Meaning:

- `type: bind`: the source is a host path.
- `source`: source directory relative to the project.
- `target`: mount point inside the container.
- `read_only: true` **inside a `volumes` entry**: this mount disallows writes.
- `bind.create_host_path: false`: on supporting Compose versions, instructs Compose **not to auto-create the source path** if missing, catching typos early.

Check your Compose version and `docker compose config` output before relying on newer Compose options. If the tool reports `create_host_path` is unsupported, adopt safe source management appropriate to your version; do not skip source checks and assume paths are always right.

### 6.3. Service-Level `read_only: true` Is a Different Option

There are two places using the same `read_only` key with different scopes:

```yaml
services:
  config-reader:
    image: alpine:3.21

    # Container root filesystem: read-only.
    read_only: true

    volumes:
      # Only this specific bind mount: read-only.
      - type: bind
        source: ./ro-bind-lab/config
        target: /etc/demo-config
        read_only: true

    # Temporary directory mounted in RAM for short-lived data.
    tmpfs:
      - /tmp

    command: ["cat", "/etc/demo-config/app.properties"]
```

**Distinction:**

- `services.config-reader.read_only: true`: sets the **container's root filesystem** to read-only (equivalent in intent to `docker run --read-only`).
- `services.config-reader.volumes[].read_only: true`: restricts **one specific mount**.
- `tmpfs: /tmp`: provides a separate temporary area, usually writable, even when the root filesystem is read-only.

A service with a `read_only` rootfs can still **write to named volumes, bind mounts, or tmpfs attached `rw`** if permissions allow. Conversely, a service with a normal rootfs can still use a `ro` bind mount to protect a host directory.

### 6.4. Checking Compose Before Deploying

```bash
docker compose config

# Inside the lab project defining the config-reader service.
docker compose run --rm config-reader
```

Do not use `docker compose down -v` to clean up a `ro` test, because `-v` can remove named volumes of another project if the directory/project is not what you expect. With `docker compose run --rm` above, the test container is removed automatically; **the host source is not deleted**.

## 7. Effective Read Permissions: UID/GID, ACLs, SELinux, and Host Filesystem

A read-only mount only dictates **no writes through the mount**. It does not grant read access if the user running the process is not allowed to read the source.

### 7.1. Permission Bits Still Apply

For example, the host has:

```text
-rw------- 1 root root  app.conf
```

If the container runs the app as UID 10001 without suitable permissions, adding `:ro` does not enable UID 10001 to read the file. Likewise, with a directory mount, the process needs execute/search (traversal) permission on the directories it traverses and read permission on the target files.

Inspect the source on Linux/macOS:

```bash
ls -ld ro-bind-lab/config
ls -l ro-bind-lab/config
```

You can test with a non-root process (on lab files with valid read permissions):

```bash
docker run --rm \
  --user 10001:10001 \
  --mount "type=bind,source=$(pwd)/ro-bind-lab/config,target=/opt/config,readonly" \
  alpine:3.21 \
  cat /opt/config/app.properties
```

The result depends on permission bits, ACLs, file owner/group on the daemon host, user namespace mapping, Docker Desktop file sharing, and security policies. **Do not fix failures by running `chmod 777` or switching the app to root.** Identify the app's actual UID/GID and grant minimal read access via group/ACL or an appropriate config delivery mechanism.

### 7.2. Rootless Docker and User Namespaces

In rootless Docker or environments with user namespace remapping, the UID/GID inside the container can map to a different UID/GID on the host. Therefore, a file readable by the host user is not guaranteed to be readable by the app running under a different `USER` in the container, and vice versa.

Inspect mappings, permissions, and where the **daemon** actually stores files. Changing a Dockerfile to `USER root` just to bypass permission errors does not solve the root cause and widens the application's privileges.

### 7.3. SELinux/AppArmor and Access Labels

On some SELinux-enabled Linux hosts, bind-mounting a path with readable Unix permission bits can still be denied by SELinux. Docker offers SELinux relabeling options for volume/bind mounts in `-v` syntax (such as `:z` and `:Z`) in supported environments.

**Warning:** Relabeling options can **modify SELinux labels of host files/directories** and impact other software; especially never apply them arbitrarily to `/etc`, `/home`, or system directories. They are **not** substitutes for `:ro` and not "security bypass" switches. Use policies and procedures approved by system administrators.

Do not confuse a `Permission denied` error from SELinux with `Read-only file system` from a read-only mount. The two errors have different causes and remedies. AppArmor or other MAC mechanisms can also restrict access depending on daemon/host configuration.

### 7.4. Docker Desktop and Remote Daemons

With Docker Desktop, bind mounts from Windows/macOS into the Linux VM depend on file sharing, path mapping, host permissions, and Desktop settings. You cannot assume `/Users/...` or `C:\...` on a laptop is a valid path on a remote Docker Engine.

When using a Docker context pointing to a remote server, **the source must exist on that server**, unless the platform has an explicitly configured path-sharing mechanism. Changing quotes or running a privileged shell on the laptop does not turn local files into remote files.

## 8. Read-Only Bind Mounts, Named Volumes, tmpfs, and Read-Only Rootfs

These mechanisms all relate to storage, yet differ in purpose and lifecycle.

| Mechanism | Where does data come from? | Can it be read-only? | Typical lifecycle |
| --- | --- | --- | --- |
| `:ro` bind mount | Specific file or directory on the Docker host | **Yes** | Tied to host path; data remains managed by host |
| `:rw` bind mount | File/directory on the Docker host | Not readonly by default | Changes from container can directly alter host |
| `:ro` named volume | Docker-managed volume | **Yes** | Data can persist after container removal |
| Tmpfs mount | Temporary memory managed by kernel/runtime | Usually used as temporary writable space | Data disappears when container stops/recreates accordingly |
| `--read-only` | Container root filesystem / writable layer | **Yes**, on the rootfs | Does not stop separate `rw` mounts |
| `COPY` config into image | Image filesystem layer | Image layers are not directly writable | Data tied to image build; edits require rebuilding |

### 8.1. Read-Only Named Volumes Fit Pre-Populated Data

A **named volume** does not specify a host directory the way a bind mount does. Docker manages the storage location and lifecycle. You can grant read-only access to a pre-populated volume:

```bash
# Assumes a volume named shared-assets already exists and contains data.
docker run --rm \
  --mount type=volume,source=shared-assets,target=/data,readonly \
  alpine:3.21 ls -la /data
```

This is a **syntax example**. If the volume does not exist yet, Docker may create an empty volume; a read-only mount is not where an app can write initial content. You need a separate data-seeding process and suitable volume administration permissions. Do not run `docker volume rm` on production volumes to test.

### 8.2. Tmpfs Is Not a Read-Only Bind Mount

**Tmpfs** is a temporary filesystem, typically backed by RAM, usable for short-lived data like temp files or runtime state. It is not a host directory bind-mounted into the container. When the container stops, the corresponding tmpfs data normally disappears.

An example combining a read-only rootfs with tmpfs for temporary data:

```bash
docker run --rm \
  --read-only \
  --tmpfs /tmp:rw,nosuid,size=16m \
  alpine:3.21 \
  sh -c 'printf "temp-data\n" > /tmp/value.txt; cat /tmp/value.txt'
```

This command shows the root filesystem is read-only, while `/tmp` remains writable thanks to a separate tmpfs mount. Tmpfs size limits should be chosen per workload needs and resource controls; tmpfs memory is not free and can cause memory pressure or OOMs.

### 8.3. `--read-only` Does Not Replace `:ro` on Bind Mounts

Example of a container with a read-only rootfs yet binding a directory in default `rw` mode:

```bash
# Illustrates the configuration difference only; do not run against important host paths.
docker run --rm \
  --read-only \
  --mount type=bind,source=/srv/myapp/data,target=/data \
  alpine:3.21 ls -la /data
```

Even though the rootfs is mounted read-only, the bind mount at `/data` remains writable. If you want to **protect a host directory**, you must mark **the mount itself** read-only:

```bash
docker run --rm \
  --read-only \
  --mount type=bind,source=/srv/myapp/config,target=/etc/myapp,readonly \
  --tmpfs /tmp:rw,nosuid,size=16m \
  alpine:3.21 ls -la /etc/myapp
```

The two commands above are **illustrative syntax**; they require the corresponding host paths to exist. A hardened configuration typically combines a read-only rootfs, constrained data mounts, a non-root user, and bounded temporary filesystems, rather than relying on a single flag.

## 9. Security Limits: `:ro` Is Not an Absolute Boundary

### 9.1. No Write Access on a Mount Does Not Mean Zero Impact

A read-only bind mount usually blocks writing directly to host data **through that mount point**. It **does not prevent** an application from:

- Sending the read contents over the network or writing them to logs.
- Writing similar data at another path with `rw` permissions.
- Modifying the source via **another API**, another service, or another writable mount.
- Being over-privileged (e.g., `--privileged` / mount capabilities), undermining constraints applied by the default environment.

Thus, a `:ro` mount is a **privilege-reduction measure**, not a guarantee that the container cannot harm the host under any conditions.

### 9.2. Do Not Mount the Docker Socket and Think `:ro` Makes the API Read-Only

A dangerous pattern:

```bash
# DO NOT RUN: illustrates a misconception about the permission model.
docker run \
  -v /var/run/docker.sock:/var/run/docker.sock:ro \
  some-image
```

Even though the socket file is bind-mounted `:ro`, a process can still **connect to the socket** if permissions allow and send Docker API commands that mutate daemon state (creating containers, mounting the host, etc.). Mounting a socket read-only **does not turn the Docker Engine API into a read-only API**.

Never expose the Docker socket to untrusted containers. If observing Docker is genuinely required, look at permission-scoped API proxies, controlled telemetry exports, or appropriate plugins rather than mistaking `:ro` for full safety.

### 9.3. Nested Mounts and Recursive Read-Only

If a host source directory contains **submounts** (another filesystem/mount nested inside), recursive read-only semantics can depend on the **Docker Engine and Linux kernel versions**. On kernels supporting the appropriate recursive read-only mechanism, submounts can be marked read-only accordingly; on older systems, do not assume every submount is read-only merely because the outer bind is `ro`.

Some Docker versions support the advanced `bind-recursive` option on `--mount`, such as requesting `readonly` mode for submounts when the kernel supports it. Before relying on it for multi-filesystem mount trees, read the help/docs for your **exact Docker + kernel version** and test in a safe lab. Do not treat a simple directory bind mount test as full verification for a submount tree.

### 9.4. Symlinks, Path Traversal, and Scoped Access

A host-managed source directory may contain symlinks, hardlinks, or paths created by other tasks. Although a `ro` mount blocks normal writes, the application can still **read** whatever contents paths and security controls permit. Never mount overly broad parent directories like `/`, `/etc`, or all of `/home` just to read one config file.

When a directory editable by untrusted actors is bind-mounted, they can alter the data or symlinks seen by the container, creating a risk of **unintended configuration changes**. Data requiring high integrity needs source governance, signatures/checksums, and out-of-band change control outside Docker.

### 9.5. Sensitive Files Can Still Be Exfiltrated When Read-Only

Private keys, tokens, credentials, SSH configs, or other secrets can still be **read and leaked** despite a `:ro` mount. Only provide the exact file needed with minimal read permissions, avoid logging contents, restrict network/egress, and use proper secret management (such as a secret store or Compose secrets when supported).

Read-only does not encrypt contents, set expirations, rotate secrets, or eliminate the risk of reading if a container is compromised.

## 10. Suitable Design Choices When Deploying

### 10.1. Separate Static Config from Writable Data

An API typically needs distinct paths:

| Path | Need | Recommended provisioning |
| --- | --- | --- |
| `/etc/myapp/config.yml` | Read app config | `ro` file bind mount or appropriate config mechanism |
| `/etc/ssl/certs/` | Read CA certificates | Packaged in image or `ro` mount from trusted source |
| `/usr/share/myapp/templates/` | Read templates/static data | Baked into image or `ro` bind mount |
| `/var/lib/myapp/` | Write persistent business data | Managed volume/storage with appropriate write permissions |
| `/tmp` | Write ephemeral, expendable data | Bounded tmpfs or dedicated scratch space |
| `/var/log/myapp/` | Write logs if file logging is mandatory | Suitable volume/logging; stdout/stderr is usually preferable |

Do not make the entire filesystem `rw` just because one library needs to write temp files; pinpoint the exact path needing writes and provide a dedicated, bounded mount.

### 10.2. Read-Only Mounts Are a Contract Between App and Ops

The application must treat the config directory as **read-only input**. Avoid startup scripts that edit `config.yml` in place, run migrations inside the config directory, or write cache files alongside read-only configs.

If the app needs to render a configuration file from a template, you can:

1. Read the template from a `ro` bind mount.
2. Write the rendered output to `tmpfs` or a separate writable path.
3. Start the app pointing at that output.
4. Check secret exposure, permissions, lifecycle, and cleanup of the output.

This protects the source template while still supplying the final configuration file to the program.

### 10.3. Build-Time Bind Mounts Differ from Runtime Bind Mounts

BuildKit supports `RUN --mount=type=bind,...` inside a **Dockerfile build stage**. This mount exists only while that single `RUN` step executes, unlike container mounts created by `docker run --mount` or Compose `volumes`.

Build-time syntax example:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN --mount=type=bind,source=.,target=/src,readonly \
    test -d /src
```

This line illustrates using an input mount at build time; it does not give the later runtime container a `/src` directory from the host. If you want a runtime bind mount, declare it when **creating the container** via CLI/Compose. If the build needs credentials, use BuildKit secret mounts rather than embedding tokens in build args or filesystem layers.

## 11. Verifying the Actual Mount with `docker inspect`

Having the right command on paper is not enough; once a container is created, verify **which mounts actually exist and whether `RW=false`**.

### 11.1. Create a Lab Container to Inspect

In a POSIX terminal, after preparing `ro-bind-lab/config` from section 5:

```bash
docker run -d --rm \
  --name ro-bind-inspect-lab \
  --mount "type=bind,source=$(pwd)/ro-bind-lab/config,target=/etc/demo-config,readonly" \
  alpine:3.21 sleep 120
```

The container runs a short `sleep` process so it stays alive while inspecting. It **does not write** to the source. If `ro-bind-inspect-lab` already exists, do not collide; use another name in your lab environment.

### 11.2. Check the Mount Mode Recorded by Docker Engine

```bash
docker inspect --format \
  '{{range .Mounts}}{{println .Type .Source .Destination .RW}}{{end}}' \
  ro-bind-inspect-lab
```

The line for the expected bind mount contains `bind`, the source path, `/etc/demo-config`, and `false` in the `RW` field. This output reflects the **state configured by Docker Engine**, not proof that the application read the expected contents.

You can inspect more completely:

```bash
docker inspect --format '{{json .Mounts}}' ro-bind-inspect-lab
```

In the JSON data, check `Type` = `bind`, `Destination` = `/etc/demo-config`, and `RW` = `false`. If `RW=true`, the mount is writable; re-check whether `readonly` or `:ro` was actually passed when the container was created.

### 11.3. Clean Up the Inspection Container

```bash
docker stop ro-bind-inspect-lab
```

With `--rm`, the container is removed automatically when stopped. `docker stop` asks the process inside the container to stop; it does not alter or delete the host `ro-bind-lab/config` directory. If the container already exited because `sleep 120` finished, stop may report the container is not found, which does not mean the source was deleted.

### 11.4. Why Editing Compose Does Not Change an Existing Container's Mounts

Mounts are configured at **container creation time**. If you change Compose `read_only: false` to `true` and only run `docker compose restart`, do not assume the existing container's mounts will be reconfigured. You must **recreate the container** via an appropriate `docker compose up` workflow and verify with `docker inspect` afterward.

Similarly, editing a Dockerfile and building a new image does not change the mounts of old containers. A Dockerfile describes the image; bind mounts belong to runtime configuration provided by CLI/Compose/orchestrator.

## 12. Troubleshooting Read-Only Bind Mounts

| Symptom | Possible cause | Check / remediation |
| --- | --- | --- |
| `invalid mount config for type "bind": bind source path does not exist` | Host source mistyped or not yet created | Check path on **daemon host**; create the right file/dir before running |
| `not a directory` or `is a directory` | Mounting a file onto a directory target, or `-v` created a directory where a file was intended | Check source and target types; use `--mount` to fail early |
| File exists on laptop, but daemon says not found | Docker context points to a remote host, or Docker Desktop has not shared the path | `docker context ls`, daemon path, Desktop file sharing |
| `Permission denied` when reading a file via `:ro` | UID/GID/ACLs or SELinux/MAC deny read access | Check file ownership, modes, groups, security labels/logs |
| `Read-only file system` on app startup | App tries to create/edit files inside a `ro` mount or `--read-only` rootfs | Identify required write paths; redirect outputs to a separate volume/tmpfs |
| Writes from container succeed despite expecting `ro` | Flag missing, applied to wrong mount, or actual path is outside the mount | `docker inspect .Mounts`, target, `RW`, actual command |
| App cannot see default files baked into image | Bind mount obscures target contents in the image | Review target; supply complete config set or mount a single file instead of a directory |
| Compose creates an unexpected host directory | Source typo with short syntax created the path | Use long syntax and check `create_host_path` if supported |
| Host file edited, but app still uses old config | App reads only at startup or file mount kept old inode after atomic rename | Check reload mechanism, bind mount type, perform controlled rollout/recreate |
| File readable as container root, unreadable as non-root | Mode/UID/GID/user namespace differences | Grant minimal read permission to runtime UID/group; do not use `chmod 777` |
| SELinux denies access despite valid Unix mode | Incompatible security label | Check audit logs and policies; relabel only when approved |
| `RW=false` shown, yet secrets leaked | `ro` blocks writing, not reading and exfiltrating | Review permissions, mount only needed files, egress/logs, and secret management |
| Tmpfs loses data after container restart | Tmpfs only holds temporary data | Move data needing durability to a volume or persistent storage |
| `--read-only` rootfs still allows writing to `/data` | `/data` is a separate `rw` mount | Inspect `.Mounts` and per-mount read-only semantics |

### 12.1. Ordered Investigation Procedure

1. **Check where Docker CLI connects:** `docker context ls` and `docker version`. Do not assume the source always sits on the machine running your terminal.
2. **Verify source and object type:** does the path exist? Is it a file or a directory? What read permissions does the app have?
3. **Inspect actual runtime arguments:** `--mount ... readonly`, `-v ...:ro`, or Compose `volumes[].read_only`; do not confuse with `services.*.read_only`.
4. **Inspect the container:** `.Mounts`, `Destination`, `RW`; check `.HostConfig.ReadonlyRootfs` if also using a read-only rootfs.
5. **Test reading and writing on lab data:** distinguish `Permission denied` on read from `Read-only file system` on write.
6. **Check host policies:** UID/GID, ACLs, user namespaces, SELinux, and Docker Desktop file sharing.
7. **Evaluate the application:** does it try to write caches/configs directly inside the read-only directory? Does it need a config reload or restart?

Example verifying read-only rootfs:

```bash
docker inspect --format '{{.HostConfig.ReadonlyRootfs}}' \
  ro-bind-inspect-lab
```

Run only while the inspected container still exists; if it was stopped with `--rm`, the object is no longer there to inspect. This field checks the **root filesystem** and does not replace checking `RW` on each individual mount.

## 13. Integrated Lab: Read-Only Configuration with a Temporary Writable Area

Goal: run a container that reads configuration/assets from a `ro` bind mount, writes **only** to a dedicated tmpfs, while keeping the container's root filesystem read-only.

### 13.1. Preparation

Reuse `ro-bind-lab/config/app.properties` and `ro-bind-lab/config/template.txt` from section 5. Do not run the example against sensitive data.

### 13.2. Launch the Write-Restricted Container

```bash
docker run --rm \
  --read-only \
  --user 10001:10001 \
  --mount "type=bind,source=$(pwd)/ro-bind-lab/config,target=/etc/demo-config,readonly" \
  --tmpfs /tmp:rw,nosuid,size=16m \
  alpine:3.21 \
  sh -c 'cat /etc/demo-config/app.properties; cat /etc/demo-config/template.txt; printf "generated at runtime\n" > /tmp/output.txt; cat /tmp/output.txt'
```

Here:

- Root filesystem is in `--read-only` mode.
- Source `ro-bind-lab/config` is mounted at `/etc/demo-config` with `readonly`.
- `--user 10001:10001` runs the app as a non-root UID/GID.
- `/tmp` is a separate tmpfs, usable for temporary files when permissions/mode are set appropriately.
- The Docker image and container paths are examples containing no secrets or external services.

**Note on tmpfs and permissions:** The mode/owner of a tmpfs mount depends on initialization and runtime options; some environments may create `/tmp` without write permission for UID 10001 even though root can write. If you receive `Permission denied` on `/tmp`, **check the mount's mode** and configure appropriate tmpfs permissions (e.g., mode 1777 when supported by the tool) rather than disabling read-only rootfs or running the app as root for convenience. In real systems, choose tmpfs options per resource limits and host policy.

### 13.3. Verify the Bind Mount Remains Read-Only

```bash
docker run --rm \
  --read-only \
  --mount "type=bind,source=$(pwd)/ro-bind-lab/config,target=/etc/demo-config,readonly" \
  --tmpfs /tmp:rw,nosuid,size=16m \
  alpine:3.21 \
  sh -c 'if touch /etc/demo-config/created.txt; then echo "FAIL: unexpected write"; exit 1; else echo "PASS: config mount denied write"; fi; touch /tmp/created.txt; echo "PASS: tmpfs allows temporary files"'
```

In this check, `--user` is omitted to isolate the **read-only mount mechanism** from UID 10001 permissions on tmpfs. Production deployments should still run the application as a least-privilege user after configuring suitable tmpfs modes.

### 13.4. Do Not Store Important Data in tmpfs

If the application writes session state, processing outputs, or uploads requiring durability into tmpfs, that data can be lost when the container stops. Use tmpfs only for information **that can be regenerated or is designed to be transient**. Data requiring recovery must be committed to a database, object storage, or volume with proper durability and backups.

### 13.5. Clean Up Lab Sources Without Deleting Other Data

Once no containers use the sources and you have confirmed the self-created lab directory, remove **only those sample files** and empty directories:

```bash
rm ro-bind-lab/app.conf
rm ro-bind-lab/config/app.properties ro-bind-lab/config/template.txt
rmdir ro-bind-lab/config
rmdir ro-bind-lab
```

`rmdir` only removes **empty** directories; if any other files remain, it errors instead of deleting everything. Do not run `rm -rf` or broad Docker prune commands for a single lab. If `ro-bind-lab` was not created by you specifically for this lab, do not run this cleanup.

## 14. Applied Scenarios and Self-Check Questions

### 14.1. Scenario A — Application Reads Config Yet Modifies the File In Place

A Java application has `application.yml` bind-mounted into the container with `:ro`. At startup, the entrypoint script tries to rewrite `application.yml` to substitute host/port and fails with `Read-only file system`.

**Requirement:** Redesign so the app reads a `ro` template, while runtime values are supplied via environment/secret store or rendered to a separate writable location. Identify which component should own config updates, when a container must be recreated, and which files must never be written back to the host.

### 14.2. Scenario B — Supplying One File Yet Mounting an Entire Host Directory

A service only needs `/etc/myapp/ca.pem`, but Compose bind-mounts the entire `/srv/secrets` directory into `/run/secrets` in `ro` mode. The host directory also holds private keys and a credential file unrelated to this application.

**Requirement:** Explain why `ro` is not secure enough; propose narrowing the source to the exact file needed, applying minimal read permissions, and avoiding logging secrets. Consider dedicated secret mechanisms if the workload requires rotation or tighter governance.

### 14.3. Scenario C — Docker Socket Mounted `:ro`

A monitoring tool has:

```text
/var/run/docker.sock:/var/run/docker.sock:ro
```

**Requirement:** Why can a read-only bind mount of the socket still grant the ability to issue state-changing Docker Engine API calls if the process is permitted to connect? Propose supplying telemetry or a permission-restricted API proxy instead of mounting the socket directly.

### 14.4. Scenario D — Single-File Mount Does Not Reflect Updates

A configuration file is mounted **as a single file** in `ro` mode. The configuration management tool on the host updates it by writing a temporary file and performing an **atomic rename**. The application inside the container still reads the old contents.

**Requirement:** Analyze the difference between a file bind mount and a directory bind mount, inode/path resolution, and apps loading config only at startup. Propose a verified rollout/recreate or reload mechanism without dropping `:ro` just to "fix" it.

### 14.5. Review Questions

1. Where do `source` and `target` in a bind mount reside respectively?
2. How do `--mount type=bind,...,readonly` and `-v HOST:TARGET:ro` differ in syntax and missing-source handling?
3. Why can a default bind mount let a container modify files on the host?
4. Who does `:ro` prevent from writing, and whom does it **not** prevent?
5. Can a `ro` file mount be read even if the user lacks read permissions on the file?
6. When should you mount **a single file** instead of **an entire directory**?
7. Why is existing image content at the target obscured when bind-mounting a directory onto it?
8. How does Compose `volumes[].read_only` differ from `services.*.read_only`?
9. Does a `--read-only` root filesystem automatically make all bind mounts `ro`?
10. How does a `:ro` named volume differ from a `:ro` bind mount in data management and lifecycle?
11. Is tmpfs suitable for storing data that needs backups? Why or why not?
12. Why can UID/GID, ACLs, or SELinux still prevent a read-only mount from being read?
13. Why does `:ro` on the Docker socket not make the Docker Engine API read-only?
14. Why might a configuration updated via atomic rename not appear immediately in a file bind mount?
15. Should `chmod 777` or `--privileged` be used to bypass permission errors?
16. Which field in `docker inspect` shows a mount has `RW=false`?
17. What must be checked when the Docker CLI on a laptop uses a remote daemon?
18. How do you verify an application can write to `/tmp` yet cannot write to a mounted config directory?

### 14.6. Pre-Deployment Checklist

- [ ] Source contains only the files/directories the application genuinely needs to read.
- [ ] Source exists on the right Docker daemon host, and its file/dir type matches the target.
- [ ] `readonly`/`:ro` or Compose `volumes[].read_only: true` is declared explicitly.
- [ ] Container runs with a least-privilege UID/GID; read permissions are minimally granted.
- [ ] SELinux/AppArmor, user namespaces, or Docker Desktop file sharing have been verified.
- [ ] Docker socket or broad secret stores are not mounted under the assumption `:ro` is completely safe.
- [ ] Writable paths are separated onto controlled volumes or tmpfs.
- [ ] If using a read-only rootfs, the app has been tested across startup/shutdown with appropriate temporary directories.
- [ ] Policies for configuration updates, file replacement, and reload/recreate are clearly defined.
- [ ] `docker inspect .Mounts` shows the right target and `RW=false`.
- [ ] Tests verify successful reads and denied writes on lab data.
- [ ] Rollback and backup plans exist if critical host data/bindings change.

**Takeaway:** Mount files or directories **read-only** with `--mount type=bind,...,readonly`, `-v HOST:CONTAINER:ro`, or `volumes[].read_only: true` in Compose to reduce a container's ability to write to host sources. `:ro` **does not make the host path immutable**, **does not grant read permissions**, **does not replace secret management**, and **does not mean the entire rootfs is read-only**. Secure design also requires choosing the right source, granting minimal permissions, separating writable paths, inspecting actual mounts, and testing application behavior.
