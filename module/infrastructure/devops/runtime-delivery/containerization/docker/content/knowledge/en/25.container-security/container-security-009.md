# Restricting External Mount Paths and Read/Write Permissions

A container runs as a non-root user with a read-only root filesystem, yet mounts the Docker host's `/srv` directory with write permissions. A command-execution bug in the application lets an attacker alter another service's data or overwrite configuration files on the host. In another case, a container only needs to read one config file, yet Compose mounts the entire project folder—including `.env`, private keys, source code, and backup files—into the container. Both configurations **grant far more access than actually needed**.

Container security therefore does not stop at `USER`, `no-new-privileges`, or `--read-only`. You must constrain **exactly which host or storage paths are attached to the container, where they mount, who can read/write them, whether data is shared with other containers, and what the data lifecycle is**.

This lesson belongs to the **Container Security** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Building on Docker Engine, images, containers, networking, volumes, Dockerfile/BuildKit, and Compose, we focus on controlling mounts to shrink the attack surface, prevent unintended data modification, protect the supply chain, and diagnose operational errors with evidence.

**Learning outcomes:** learners can classify bind mounts, volumes, tmpfs, and secret/config mounts; build an access matrix; use `--mount` or Compose long syntax with `read_only`; verify `Source`, `Destination`, and `RW` with `docker inspect`; distinguish root filesystem permissions from mount permissions; and test read/write isolation without damaging host data.

## 1. Foundational Mindset: Mounts Expand What a Container Can Access

An image provides the base filesystem, while a container adds a writable layer managed by its storage driver. A **mount** maps another filesystem, directory, or file into the container's namespace at a **target path**.

```mermaid
flowchart LR
    HOST["Docker host / Engine"] --> H1["/srv/app/config"]
    HOST --> H2["/srv/app/data"]
    VOL["Docker-managed volume"] --> V["app-state"]
    H1 -->|"bind, read-only"| C1["Container /etc/app"]
    H2 -. "do not mount if unneeded" .-> C2["Container"]
    V -->|"volume, writable"| C3["Container /data"]
    TMP["Tmpfs"] -->|"writable, ephemeral"| C4["Container /tmp"]
```

Not every path inside a container is a mount. Distinguish:

- `/app` comes from the image or writable layer if no mount shadows it.
- `/etc/app` may be a **bind mount** from a host file or directory.
- `/data` may be a **named volume** managed by Docker.
- `/tmp` may be a **tmpfs** tied to the mount/container lifecycle.
- `/run/secrets/...` may be data injected by the platform's secrets mechanism.

**Core risk:** when mounting external data into a container, processes access that data according to **mount permissions, UID/GID, ACLs, security modules, and related policies**. Namespaces do not automatically render mounted data read-only or harmless.

## 2. Principle of Least Privilege for Mounts

For each service, define four boundaries simultaneously:

1. **Path scope:** attach only the exact file or subdirectory actually needed, never an entire parent directory tree.
2. **Access direction:** read-only for configs/read-only data; enable read-write only where write requirements are verified.
3. **Access subjects:** which service/UID/GID may read or write; does a second container share the data?
4. **Lifecycle and origin:** does data belong to the host, a named volume, tmpfs, or a secret manager; who backs it up, updates it, and deletes it?

An HTTP app reading config and saving uploads might have a contract like:

| Data | Source | Container Target | Mode | Permitted Principal |
| --- | --- | --- | --- | --- |
| Application code | Image | `/app` | Read-only at runtime | Application user |
| Non-sensitive config | Bind/config mount | `/etc/myapp/config.yaml` | **Read-only** | Application user |
| Uploads | Named volume/object storage | `/data/uploads` | **Read-write** | Authorized writer service |
| Reports for a reader service | Named volume | `/data/reports` | **Read-only** | Reader service |
| Temporary files | Tmpfs | `/tmp` | Read-write, size-bounded | Application user |
| Secret | Secret mount | `/run/secrets/db_password` | Read-only, minimal perms | Authorized service |
| Docker socket | Docker host | `/var/run/docker.sock` | **Do not mount** | Never grant to ordinary apps |
| Host `/`, `/etc`, `/home`, `/var/lib/docker` | Docker host | None | **Do not mount** | Never grant |

**Never use `:rw` simply because it is the default.** Every writable mount needs a business justification and a blast-radius plan if the app is compromised.

## 3. Three Common Storage Types: Bind, Volume, and Tmpfs

| Property | Bind Mount | Named Volume | Tmpfs |
| --- | --- | --- | --- |
| Source | Specific path on the Docker host | Volume managed by Docker/driver | Memory/kernel mount |
| Typical use | Dev source code, host configs, controlled file exchange | State surviving recreate, service data | Temp files, short-lived sockets/caches |
| Shared across containers? | Yes, if mounting same host path | Yes, if mounting same volume | Normally not shared like named volumes |
| Read-only? | Yes | Yes | Depends on mount/design |
| Writes affect host? | Directly on host source path | In storage backend/host backing the volume | Creates memory pressure; not persistent |
| Persists after container removal? | Host path remains per host lifecycle | Volume typically remains until deleted | No |
| Host-path coupling? | **Very high** | Less coupled to explicit host paths | Coupled to kernel/runtime |
| Primary risks | Mounting sensitive dirs, UID/ACL mismatch, overwriting host files | Shared write rights, wrong volume/backup, accidental delete | Exceeding quota/memory, leaking temp data if mishandled |

**A named volume is not automatically more secure in every aspect:** if two containers mount the same volume read-write, both can edit data within filesystem permission limits. Its advantages are decoupling from arbitrary host paths and separating storage lifecycle from the container's writable layer.

## 4. Bind Mounts: Source Paths Belong to the Docker Daemon

Example on a **Linux Docker host**:

```bash
docker run --rm \
  --mount type=bind,source=/srv/myapp/config,target=/etc/myapp,readonly \
  alpine:3.21 \
  sh -c 'ls -la /etc/myapp'
```

`/srv/myapp/config` is a **source on the host where Docker Engine actually runs**, not an arbitrary path on the machine running the Docker CLI.

### When Docker CLI and Daemon Are on Different Machines

```bash
docker context show
```

If the context points to a remote Engine, source paths are checked/mounted from the **remote Docker host's filesystem**. Docker does not automatically upload a laptop folder to a remote host just because `--mount type=bind` was passed to the CLI.

On Docker Desktop, Linux containers run behind a Linux VM/WSL/file-sharing layer; host paths are shared via Desktop mechanisms, and UID/GID/performance semantics differ from native Linux.

**Security implication:** audit permissions on the **right host/VM**, not solely on a local folder on your dev machine.

### Keep Source Paths Narrow

Never do:

```bash
# ANTI-PATTERN — do not run on a real host.
docker run -v /:/host:rw IMAGE
```

This hands the container sweeping visibility into the host filesystem—configs, sibling services' data, and secrets; paired with broad rights, impact can be catastrophic.

Better, if only reading configs:

```bash
docker run --rm \
  --mount type=bind,source=/srv/myapp/public-config,target=/etc/myapp,readonly \
  IMAGE
```

Always confirm the source is strictly the intended directory and holds no unintended sensitive files.

## 5. `-v` vs. `--mount`: Critical Difference When Source Is Missing

Docker supports two common bind-mount syntaxes:

```bash
docker run \
  -v /srv/myapp/public-config:/etc/myapp:ro \
  IMAGE
```

```bash
docker run \
  --mount type=bind,source=/srv/myapp/public-config,target=/etc/myapp,readonly \
  IMAGE
```

Both create a read-only bind mount when the source exists, yet **their behavior is not identical**.

### The Typo Trap on Host Paths

With `-v`/`--volume`, Docker commonly **auto-creates the source directory** if the host path does not exist for eligible bind mounts. A minor typo in the path silently yields an unexpected empty directory.

Conversely, `--mount type=bind` normally **fails with an error if the bind source path does not exist**. That makes it far better for deployment scripts needing **fail-fast** checks when host setup is missing.

Example:

```text
Intended: /srv/myapp/config
Typo:     /srv/myapp/confg

Using auto-creating syntax:
  Risk creating an empty /srv/myapp/confg directory
  Container starts with missing or broken config

Using --mount type=bind:
  Fails immediately because source does not exist
  Typo is caught right away
```

**Never test `-v /srv/...` on production hosts just to check auto-creation.** Inspect paths read-only before launching containers and prefer syntaxes that never silently create directories.

### When the Source Is a File

If you intend to mount a single config file whose host source does not yet exist, auto-creating a directory can trigger *not a directory* mount errors or expose the wrong node type inside the container. Do not mistake that for an app bug; the root cause is a **source/target type mismatch**.

## 6. What Do `readonly` / `:ro` Actually Mean?

Two common forms:

```bash
docker run --rm \
  --mount type=bind,source=/srv/myapp/config,target=/etc/myapp,readonly \
  IMAGE
```

and:

```bash
docker run --rm \
  --mount type=volume,source=shared-data,target=/data,readonly \
  IMAGE
```

Both tell the container it **cannot write through that mount**.

### A Read-Only Mount Does Not Prevent Others from Modifying the Source

Suppose:

```text
Container A: /data → volume shared-data, read-only
Container B: /data → volume shared-data, read-write
Host/admin:   can edit or manage the source per permissions
```

Container A cannot modify files through its mount; **Container B can still update** volume contents. When A re-reads the file, it can observe the new data.

Therefore:

- Read-only **is not a snapshot**.
- Read-only **does not control the entire source lifecycle**.
- Read-only **does not prove data integrity or origin**.
- Read-only does not stop the app from reading and sending sensitive data over the network.
- Anyone with Docker Engine/host privileges can launch another container with different mount flags.

### Scope of the Read-Only Flag

`read_only: true` on a mount entry applies to **that mounted path**. It does not automatically make other container paths read-only. Conversely, `--read-only` or Compose service-level `read_only: true` applies to the **container root filesystem**, while separate writable mounts remain writable.

Never conflate the two fields:

```yaml
services:
  app:
    read_only: true      # Container root filesystem
    volumes:
      - type: volume
        source: app-data
        target: /data
        read_only: false  # /data mount remains writable
volumes:
  app-data:
```

**Always verify both `ReadonlyRootfs` and `Mounts[].RW` live.**

## 7. Read/Write Access Depends on More Than `:ro` or `:rw`

On Linux, effective access passes through multiple layers:

```mermaid
flowchart TD
    P["Process wants to open /data/file"] --> M{"Mount permits access mode?"}
    M -->|No, read-only mount| DENY["Denied"]
    M -->|Yes| U{"UID/GID, DAC, and ACL permit?"}
    U -->|No| DENY
    U -->|Yes| L{"LSM/namespaces and other policy permit?"}
    L -->|No| DENY
    L -->|Yes| A["Access can succeed"]
```

Layers to inspect:

1. **Mount mode:** read-only vs. read-write.
2. **Owner/group/mode bits:** `r`, `w`, `x` on the file and every parent directory.
3. **POSIX ACLs:** if supported by the filesystem.
4. **User namespaces/rootless Docker:** internal UID/GID may map to different host IDs.
5. **SELinux/AppArmor:** mandatory policy can block access even when mode bits allow.
6. **Filesystem/driver:** remote volumes, NFS, root squash, read-only backends, out of quota, or I/O errors.
7. **Application logic:** wrong path, chmods, file locks, or switching to a different user than expected.

Example:

```text
Bind source on Linux host: UID 1000, GID 1000, mode 0750
Container process:         UID 10001, GID 10001
Mount:                     read-write
```

Despite the `rw` mount, UID 10001 **cannot write**, because it is neither owner nor in the permitted group.

**`rw` only says the mount flag itself does not forbid writes; it never grants filesystem permissions on its own.**

## 8. UID/GID, `USER`, Compose `user`, and Host Permissions

In Dockerfile:

```dockerfile
USER 10001:10001
```

In Compose:

```yaml
services:
  api:
    image: example/api:1.0
    user: "10001:10001"
```

Both set the process's execution identity, **and neither automatically `chown`s the source of a bind mount or named volume**. Distinguish named user `app` from numeric UIDs; the kernel evaluates access by numeric IDs and policies.

### Check UID/GID Inside the Container

```bash
docker exec CONTAINER_NAME id
docker exec CONTAINER_NAME ls -ldn /data
```

### Check on the Linux Host

```bash
stat -c '%u:%g %a %n' /srv/myapp/data
```

`CONTAINER_NAME` and `/srv/myapp/data` are examples—substitute real targets. Also check `x` traversal permissions on **all parent directories**, not only the target file.

### Why Not Fix Errors with `chmod -R 777`?

Granting write access to every user across an entire tree exceeds necessity and risks data exposure. Instead:

- Assign proper ownership to a managed directory.
- Use controlled group and group-write bits if multiple writers collaborate.
- Use narrow per-principal ACLs when needed.
- Separate readers and writers via different mount modes.
- Run a **bounded, approved** init/provisioning step for legacy volumes.
- Never widen host path permissions beyond verified scope.

**Never `chown`/`chmod` a large production directory tree** without accounting for backups, downtime, and impact on sibling services.

## 9. Named Volumes and Existing Data: Ownership and Copy-Up Traps

Mounting a named volume onto `/data` **shadows the contents and metadata of `/data` inside the image**. Files created at `/data` in the Dockerfile do not appear once a volume with different data is attached.

For a **fresh, empty volume**, Docker can copy initial contents from the image directory into the volume via volume initialization—unless `volume-nocopy` or equivalent is set. Never rely on this mechanism to fix permissions on an **existing volume**.

```dockerfile
RUN mkdir -p /data && chown 10001:10001 /data
USER 10001:10001
```

Build-time `chown` modifies the image filesystem. If an existing volume created earlier is root-owned, `USER 10001` will still hit `Permission denied`.

### Treat Volume Permissions as Operational Data

Before launching:

```bash
docker volume inspect VOLUME_NAME
docker container inspect CONTAINER_NAME --format '{{json .Mounts}}'
```

If permission migration is genuinely needed:

- Record exact volume names and take backups.
- Identify target UID/GID per image and orchestration config.
- Measure data size and expected duration.
- Use storage-appropriate provisioning tooling.
- Never blindly re-permission an entire volume just because one process errored.
- After migration, test **reads + writes**, restarts, and safe recreates.

### `volume.nocopy`

Compose supports `volume.nocopy` on compatible versions and setups:

```yaml
services:
  app:
    image: example/app:1.0
    volumes:
      - type: volume
        source: app-data
        target: /data
        volume:
          nocopy: true

volumes:
  app-data:
```

This suppresses copying the image target directory's contents into a fresh volume. It **does not create needed data, `chown` the volume, or make data more durable**. Use it when you explicitly manage storage bootstrapping/lifecycle.

## 10. Read-Only Bind Mounts for Configs and Reference Data

If an API only needs to read a config file:

```yaml
services:
  api:
    image: example/api:1.0
    volumes:
      - type: bind
        source: ./public-config/app.yaml
        target: /etc/myapp/app.yaml
        read_only: true
        bind:
          create_host_path: false
```

**This is a structural snippet and will not run unless the image and host file exist.** When Compose supports `bind.create_host_path: false`, missing source paths **fail explicitly instead of silently creating host paths** as short syntax can.

### Mount a Whole Directory or a Single File?

Mounting a whole directory:

```yaml
source: ./public-config
target: /etc/myapp
```

lets the container see every file placed in that host directory, including files added accidentally later.

Mounting a single file:

```yaml
source: ./public-config/app.yaml
target: /etc/myapp/app.yaml
```

narrows visible files, ideal when the app needs just one config artifact.

However, watch how your app reloads config. Single-file mounts behave differently if a host config manager **updates the file via rename/atomic replace**; the container may continue seeing the old inode depending on bind/FS mechanics. If dynamic reload is required, design config distribution explicitly and test it directly.

### Never Mount `.env` or Private Key Directories Unnecessarily

A read-only file **is still readable** if the process has permissions. Thus read-only does not substitute for **excluding out-of-scope secrets from mounts entirely**.

What not to do:

```yaml
# ANTI-PATTERN — overly broad scope.
services:
  api:
    image: example/api:1.0
    volumes:
      - ./home-directory:/host-home:ro
```

Even with `ro`, the API can read numerous files beyond its design—secrets, login caches, or user data.

## 11. The Docker Socket and Privileged Host Paths

A common dangerous config:

```yaml
# ANTI-PATTERN — DO NOT run for ordinary applications.
services:
  api:
    image: example/api:1.0
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
```

The Docker socket lets clients talk to the Docker Engine API. On many hosts, controlling this API allows **managing containers, attaching host paths, spawning high-privilege processes, or altering host resources**.

### Is Mounting the Docker Socket `:ro` Safe Enough?

Never draw that conclusion. A Unix socket is a **communication endpoint**, not an ordinary data file where a read-only mount filters HTTP methods sent through it. Ability to call the API depends on socket permissions/namespaces/daemon and proxies/policies. **`:ro` does not turn the Docker Engine API into a read-only API.**

Only omitting the socket mount eliminates direct access over that path. If orchestration from within a service is genuinely required:

- Prefer moving the task out to CI/orchestrator/controlled host-side controller.
- Consider an API proxy with strict allowlists and strong authentication/authorization if unavoidable.
- Isolate into a dedicated service with auditing and a clear threat model.
- Never grant Docker daemon rights to apps processing untrusted input.

### Other Sensitive Host Paths

| Host Source | Why Dangerous If Mounted Uncontrolled? |
| --- | --- |
| `/` | Grants container sweeping view of the host filesystem |
| `/etc` | Can expose configs, accounts, CA/trust stores, and host details |
| `/home` | Can expose SSH keys, cloud configs, user data |
| `/root` | Typically holds admin configs and secrets |
| `/var/lib/docker` | Docker Engine internals: layers, volumes, metadata |
| `/proc`, `/sys`, `/dev` | Interacts with kernel/processes/devices; complex permissions/semantics |
| `/var/run/docker.sock` | Control over Docker API if reachable |
| Other container runtime sockets/creds | Can expose high-level host orchestration/manipulation |
| Backup or secret-store directories | Can expose high-value data even on `ro` mounts |

No list covers every dangerous path. The safest rule is **mount nothing by default; allow only vetted sources after review**.

## 12. `--read-only` and Writable Mounts: Do Not Confuse Scopes

In Docker CLI:

```bash
docker run --read-only IMAGE
```

applies to the container's **root filesystem**, not automatically turning every mount read-only.

An app can still write to `/data` under:

```bash
docker run \
  --read-only \
  --mount type=volume,source=app-data,target=/data \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=8m,mode=1777 \
  IMAGE
```

Where:

```text
/app       read-only rootfs
/etc       read-only rootfs
/data      writable named volume
/tmp       writable tmpfs
```

This is sound design when an app needs persistent state and temp files, **yet does not stop a compromised process from altering `/data`**. Control volume permissions and application-level authorization separately.

Conversely, a service with a writable rootfs and a read-only config mount:

```bash
docker run \
  --mount type=bind,source=/srv/app/config,target=/etc/app,readonly \
  IMAGE
```

blocks writes only through that config mount. **Rootfs paths like `/app` and `/tmp`** follow their own settings.

## 13. Tmpfs: Bounded Ephemeral Write Access

Under a read-only rootfs, `/tmp` often needs a writable mount so Python/Java/Node.js and libraries can create temporary files.

```bash
docker run \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=8m,mode=1777 \
  IMAGE
```

Explanation:

| Option | Role |
| --- | --- |
| `rw` | Permits writes to tmpfs |
| `size=8m` | Caps tmpfs capacity via kernel-supported limits |
| `mode=1777` | Temp directory with sticky bit; users can create files while preventing cross-user deletion per perms |
| `nosuid` | Ignores setuid/setgid bits on the mount |
| `nodev` | Disallows device nodes as devices per mount policy |
| `noexec` | Restricts direct binary execution from the mount |

`noexec` can break valid workflows that extract and execute binaries from `/tmp`; test your app before enabling. Tmpfs also consumes memory under kernel/cgroup accounting, so **oversized quotas do not prevent OOMs**.

### Tmpfs Is Not for Backing Up State

Files in tmpfs are non-persistent and vanish when the container stops/removes or mounts change. Never use it for databases, long-lived uploads, or state needing survival across restarts.

### Temp Files for Atomic Replace

If an app writes `/data/state.json`, create the temp file on the **same `/data` filesystem**, not in `/tmp` followed by `rename`. Renaming across a tmpfs and a separate volume can fail with `EXDEV` or lack expected atomicity.

## 14. Compose Long Syntax: Expressing Mount Scope Precisely

Short syntax is concise:

```yaml
services:
  viewer:
    image: alpine:3.21
    volumes:
      - ./public-config:/etc/app:ro
```

For security reviews, **long syntax** makes mount type, source, target, write access, and options explicit:

```yaml
services:
  viewer:
    image: alpine:3.21
    volumes:
      - type: bind
        source: ./public-config
        target: /etc/app
        read_only: true
        bind:
          create_host_path: false
```

Fields:

- `type: bind`: mount a path from the Docker host.
- `source: ./public-config`: source path resolved by Compose per file/project rules.
- `target: /etc/app`: container path.
- `read_only: true`: container cannot write **through this mount**.
- `bind.create_host_path: false`: on supporting Compose versions, avoids auto-creating missing host paths.

### One Named Volume with Two Roles

```yaml
services:
  writer:
    image: alpine:3.21
    volumes:
      - type: volume
        source: app-data
        target: /data

  reader:
    image: alpine:3.21
    volumes:
      - type: volume
        source: app-data
        target: /data
        read_only: true

volumes:
  app-data:
```

This enforces **per-mount permissions**. It does not alter internal volume file modes, yet `reader` cannot write through its `ro` mount while `writer` receives an `rw` mount (still requiring matching UID/GID/ACLs).

### Distinguishing Service `read_only` from Volume `read_only`

```yaml
services:
  reader:
    image: alpine:3.21
    read_only: true
    volumes:
      - type: volume
        source: app-data
        target: /data
        read_only: true
```

Service-level `read_only: true` locks the **rootfs**, while `read_only: true` inside `volumes` locks the **`/data` mount**. Specify both when policy requires “reader container writes neither to the image nor to the data volume.”

## 15. Development vs. Production: Avoiding Mount Creep via Overrides

A development config often bind-mounts source code for hot reload:

```yaml
services:
  api:
    volumes:
      - ./src:/app/src
```

In production, most cases **do not need** developer source mounted: the image is already built, tested, and pinned by digest.

### Compose Merge Trap

Suppose the base file has:

```yaml
services:
  api:
    volumes:
      - ./src:/app/src
```

And the production file only adds:

```yaml
services:
  api:
    image: example/api:1.2.3
```

Never assume `volumes` from base disappeared. Compose merges structurally and mount entries merge by list rules; a dev bind mount **can leak straight into the final production model**.

**Safer design:** keep dev bind mounts out of base; put them in `compose.dev.yaml`, and ensure production files/overrides contain zero unapproved host paths.

Check before `up`:

```bash
docker compose -f compose.yaml -f compose.prod.yaml config
```

**Never rely on `volumes: []` as a universal guarantee to wipe inherited mounts.** To reset/override lists, check your Compose version's `!reset`/`!override` support, or simply maintain an explicit standalone production config.

### Interpolation Can Skew Source Scope

Example:

```yaml
volumes:
  - "${APP_CONFIG_DIR:?APP_CONFIG_DIR is required}:/etc/app:ro"
```

`${VAR:?message}` makes Compose error if a required variable is missing or empty during interpolation. However, **it does not validate that the resolved source path sits within an approved directory**. Pipelines must still verify canonical paths, permissions, and scope.

Never feed untrusted input into a sensitive mount path without validation.

## 16. Verifying Real Paths, Symlinks, and Nested Mount Scope

### Canonical Paths Matter More Than Display Strings

On a Linux host, a path may be a symbolic link or lie beneath a symlink:

```text
/srv/myapp/config -> /etc/important-config
```

If an operator reads `/srv/myapp/config` without resolving the link target, they may inadvertently expose sensitive files outside intended scope.

Verify:

- Does the source path exist and match expected type (file/directory)?
- Are any path components symlinks?
- Does the canonical/resolved path sit inside an approved directory?
- Are owner/group/mode/ACLs accurate?
- Are other mounts nested inside the source directory on the host?
- Could an untrusted actor swap the symlink/source between validation and mount time?

Read-only checks on an authorized Linux host:

```bash
ls -ld /srv/myapp/public-config
readlink -f /srv/myapp/public-config
stat -c '%u:%g %a %n' /srv/myapp/public-config
```

These are **diagnostic patterns** for authorized paths; tools differ on macOS/Windows or remote Engines. Never conclude a path is safe simply because a command returns clean output.

### Nested Mounts and Mount Propagation

A directory bind mount on Linux can contain nested submounts. Whether `:ro` applies recursively to **submounts** depends on kernel, Docker version, and recursive bind settings. Docker also offers propagation/recursive options for specialized cases.

Under strict security policy:

- Avoid bind sources containing nested mount points if unnecessary.
- Inspect the live mount table and `ro/rw` flags **inside the container**.
- Evaluate recursive read-only options where Engine/kernel support and use cases require them.
- Never switch propagation to `shared`/`rshared` just to “fix a mount,” as it propagates mount events between host and container.

**Goal:** do not glance at `:ro` in config and assume every nested filesystem behaves identically across all kernels.

## 17. SELinux/AppArmor: When an `rw` Mount Still Blocks Writes

On SELinux-enabled Linux hosts, files with matching owner/mode can still be denied if their **security label** blocks the container domain.

Docker supports `:z` or `:Z` bind-mount suffixes to adjust SELinux labeling on compatible platforms:

```text
:Z  → requests private relabeling for one container where supported
:z  → requests shared relabeling across multiple containers
```

Exercise extreme caution:

- Relabeling **modifies security metadata on host files** and can break sibling services.
- Never apply `:z`/`:Z` to system directories like `/home`, `/etc`, or shared data without assessing impact.
- Support varies by Engine version, mount/Compose syntax, and platform.
- AppArmor, seccomp, or other LSMs can also trigger denials under separate policies.

**Never use `--privileged` or disable SELinux/AppArmor** as a default cure for `Permission denied`. Check audit logs, labels, UID/GID, and mount flags first.

## 18. Secrets and Configs: Minimal Reads, Not “Mount Everything into `/etc`”

An app needs runtime configs and credentials, yet **must never mount an entire host secrets folder** into the container.

Compose provides a `secrets` model:

```yaml
services:
  app:
    image: example/app:1.0
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

This is structural only: the example image and secret file do not exist, and real secrets belong out of repositories. In local Docker Compose, file-backed secrets are typically implemented via host-file mounts by the backend; **do not assume protection equivalent to cloud KMS or Swarm secret stores**.

An app can read:

```text
/run/secrets/db_password
```

per configuration/implementation. Verify that the file path and runtime UID/GID hold read permissions without resorting to world-readable modes.

### Secret/Config Mounts and `readonly`

Even when a secret is read-only inside the container, remember:

- Sibling services must not automatically read the same secret.
- Any process permitted to read the secret can leak it to logs or the network if compromised.
- Secret files must be provisioned/rotated by audited, policy-governed systems.
- Never leak secrets into Dockerfile `ARG`, `ENV`, image layers, or `docker compose config` logs.
- If a bind mount is unavoidable for sensitive config, target a **single exact file**, read-only, with tight host ACLs.

**Read-only prevents modification, not exfiltration.**

## 19. Lab: Read-Only `reader` vs. Writable `writer` Sharing a Named Volume

This exercise uses **Alpine Linux**, needing no custom Dockerfile or app code. It demonstrates:

1. A service with a **read-only root filesystem** can still write to an explicitly granted mount.
2. A `reader` service with a **read-only named volume** cannot write, even with the same UID/GID as `writer`.
3. A host bind mount attaches **read-only** without silently creating missing host sources.
4. Files modified by `writer` become readable by `reader`, yet `reader` cannot alter them via its mount.
5. Tmpfs permits temporary files despite a read-only rootfs, while persistent data stays in the volume.

### Safety Prerequisites

- Docker Engine or Docker Desktop running Linux containers.
- Docker Compose CLI plugin and ability to pull `alpine:3.21`.
- Create a **brand-new project folder colliding with no existing data**.
- Use project name `mount-scope-lab` if unused; rename otherwise.
- Never mount host folders holding real secrets or production data.
- Never run `docker compose down -v` without verifying which volumes will be deleted.
- File-creation commands use Bash/sh; adapt appropriately for PowerShell.

The `chown` step in this lab **affects only the newly created lab volume**, never external host data.

## 20. Step 1: Create Project Structure and Sample Config

Create directory:

```text
mount-scope-lab/
├── compose.yaml
└── public-config/
    └── app.conf
```

On Bash/sh inside `mount-scope-lab`:

```bash
mkdir -p public-config
printf 'mode=training\n' > public-config/app.conf
```

On Linux hosts, new files/folders normally inherit permissions from your umask. If your umask is very strict, a non-root service might fail to read the bind source; adjust permissions **strictly on the lab file/folder**, never widening your home directory.

Verify source file:

```bash
cat public-config/app.conf
```

Expected:

```text
mode=training
```

**Never use `.env`, SSH keys, or real credentials as test fixtures**, because this lab validates read-only boundaries, not secret access.

## 21. Step 2: Declare Compose Services `writer` and `reader`

Contents of `compose.yaml`:

```yaml
name: mount-scope-lab

services:
  writer:
    image: alpine:3.21
    user: "10001:10001"
    read_only: true
    network_mode: none
    command: ["sleep", "3600"]
    volumes:
      - type: volume
        source: app-data
        target: /data

  reader:
    image: alpine:3.21
    user: "10001:10001"
    read_only: true
    network_mode: none
    command: ["sleep", "3600"]
    tmpfs:
      - /tmp:rw,nosuid,nodev,noexec,size=8m,mode=1777
    volumes:
      - type: volume
        source: app-data
        target: /data
        read_only: true
      - type: bind
        source: ./public-config
        target: /etc/app
        read_only: true
        bind:
          create_host_path: false

volumes:
  app-data:
```

### Permission Breakdown

| Property | `writer` | `reader` |
| --- | --- | --- |
| Image | `alpine:3.21` | `alpine:3.21` |
| User | `10001:10001` | `10001:10001` |
| Root filesystem | Read-only | Read-only |
| `/data` | Same named volume, **read-write mount** | Same named volume, **read-only mount** |
| `/etc/app` | No host bind mount | Host `./public-config`, **read-only bind** |
| `/tmp` | No separate tmpfs declared | Writable tmpfs, 8 MiB |
| Network | `none`, lab needs no network | `none`, lab needs no network |
| Main command | `sleep 3600` | `sleep 3600` |

`writer` omits `ports` and sets `network_mode: none` because this lab **needs no network**. Network isolation does not replace volume data permissions; `reader` and `writer` still share the declared named volume.

Service-level `read_only: true` makes the rootfs read-only, while `writer`'s `/data` mount **remains writable** because that volume entry omits `read_only: true`.

**Compatibility:** `bind.create_host_path: false` requires a supporting Compose version. Check `docker compose version` and `docker compose config`; on older Compose versions, validate the source path externally before running. Never silently delete the constraint just to force the lab to pass.

## 22. Step 3: Check Compose Model and Right Docker Context

From the folder holding `compose.yaml`:

```bash
docker context show
docker compose version
docker compose config
docker compose config --services
```

Visually verify:

- Project name: `mount-scope-lab`.
- `writer` mounts `/data` writable.
- `reader` mounts `/data` read-only.
- `reader` binds `./public-config` with `read_only: true`.
- `bind.create_host_path: false` is accepted by Compose.
- Zero published ports.
- Both services specify user `10001:10001` and `read_only: true`.

**`docker compose config` does not prove mounts succeed or kernel permissions hold.** Next tests inspect live Engine state and behavior.

If `public-config` sits on your CLI machine while the Docker daemon is remote, the daemon host may lack that source path. Never work around it by mounting a different folder containing sensitive data.

## 23. Step 4: Create the Volume and Provision Exact Ownership

Because both services run as UID 10001, the volume needs matching ownership. On fresh named volumes, default ownership/copy-up depends on Engine/storage; for reproducibility, we **explicitly provision permissions on the project volume**.

Run a one-off init step scoped solely to the lab volume:

```bash
docker compose run --rm -T \
  --user 0:0 \
  writer \
  sh -c 'chown 10001:10001 /data && chmod 0750 /data'
```

`run` creates a one-off container from `writer` using root **solely for provisioning**, then `--rm` removes it upon completion.

Safety guardrails:

- No `--privileged`.
- No host `/` or Docker socket mounts.
- Modifies only the **lab volume mount root `/data`**.
- No recursive `chown`, never touches production files.
- Does not keep the main `writer` service running as root.
- If userns/rootless/backend disallows `chown`, provision via storage policy rather than widening rights.

### Write Data as the Non-Root User

After initialization:

```bash
docker compose run --rm -T writer \
  sh -c 'id; printf "created by writer\n" > /data/state.txt; cat /data/state.txt'
```

Expected output:

```text
uid=10001 gid=10001
created by writer
```

This was a **one-off `writer` container**, not the long-running service, yet it wrote to the **exact named volume** both services attach below.

`docker compose ps` may show zero running containers right now because one-off containers exited and were removed. The named volume persists.

### Why Separate Init from Runtime?

Some teams resolve permission errors by permanently running the main app as root so it can write to volumes. That needlessly inflates privileges. Separating controlled init/provisioning keeps runtime at minimal UID/GID.

This pattern fits **only when volume and ownership needs are explicitly scoped**—never blindly `chown` production volumes on every container start.

## 24. Step 5: Launch Both Services and Verify Boundaries

Run:

```bash
docker compose up -d
docker compose ps
```

With `sleep 3600` running, Compose lets us run `exec` checks inside each service.

### Reader Reads the File Created by Writer

```bash
docker compose exec -T reader \
  sh -c 'id; cat /data/state.txt; cat /etc/app/app.conf'
```

Expected output:

```text
uid=10001 gid=10001
created by writer
mode=training
```

This proves `reader` can **read** from both sources:

- `/data/state.txt`: shared named volume.
- `/etc/app/app.conf`: host bind source.

It does not imply `reader` can write to either source.

### Attempt Writing to Reader's Read-Only Volume

This is an **intentional negative test**:

```bash
docker compose exec -T reader sh -c '
  if printf "should-not-exist\n" > /data/reader-write.txt 2>/dev/null; then
    echo "FAIL: reader unexpectedly wrote to /data"
    exit 1
  else
    echo "PASS: reader cannot write /data"
  fi
'
```

On supported runtimes, this prints:

```text
PASS: reader cannot write /data
```

This test isolates the cause cleanly because **UID 10001 was granted write rights on the volume during init**, yet `reader` mounts it **read-only**. Failure is therefore not merely missing owner/group bits.

### Writer Can Still Write

```bash
docker compose exec -T writer sh -c '
  printf "new version\n" > /data/state.txt
  cat /data/state.txt
'
```

Output:

```text
new version
```

Reader reads again:

```bash
docker compose exec -T reader cat /data/state.txt
```

Output:

```text
new version
```

**Conclusion:** `reader` is read-only through its mount, yet another writer can still update the underlying source. Read-only **does not** create a snapshot or immutable content.

## 25. Step 6: Verify Read-Only Bind Mount and Tmpfs

### Read Host Config

```bash
docker compose exec -T reader cat /etc/app/app.conf
```

Expected:

```text
mode=training
```

### Attempt File Creation Inside the Bind Mount

```bash
docker compose exec -T reader sh -c '
  if touch /etc/app/forbidden.txt 2>/dev/null; then
    echo "FAIL: config bind mount unexpectedly writable"
    exit 1
  else
    echo "PASS: config bind mount cannot be written"
  fi
'
```

Expected:

```text
PASS: config bind mount cannot be written
```

**Verification note:** a non-root user could also be blocked by host directory permissions even on an `rw` mount. Pair this behavioral check with `docker inspect` proving `RW=false`, rather than relying on `touch`'s exit code alone.

### Tmpfs Is Writable Despite Read-Only Rootfs

```bash
docker compose exec -T reader sh -c '
  touch /tmp/temporary-marker
  test -f /tmp/temporary-marker
  echo "PASS: /tmp tmpfs writable"
'
```

Expected:

```text
PASS: /tmp tmpfs writable
```

This file is ephemeral and not expected to survive container recreation.

### Writer Lacks a Dedicated Writable `/tmp`

Service `writer` has `read_only: true` and **no** tmpfs mounted at `/tmp`. On Alpine, `/tmp` normally has permissions allowing users to write if the filesystem allows, yet the read-only rootfs blocks it.

```bash
docker compose exec -T writer sh -c '
  if touch /tmp/should-not-write 2>/dev/null; then
    echo "FAIL: root filesystem unexpectedly writable"
    exit 1
  else
    echo "PASS: rootfs prevents writing /tmp"
  fi
'
```

This distinguishes **read-only rootfs** from a **separately attached writable tmpfs**. If output differs, inspect live mounts—other images or runtimes might mount `/tmp` automatically.

## 26. Step 7: Inspect Exact `Source`, `Destination`, and `RW` via Docker Engine

Retrieve container IDs via Compose:

```bash
docker compose ps -q reader
docker compose ps -q writer
```

Substitute `READER_CONTAINER_ID` with actual output:

```bash
docker container inspect READER_CONTAINER_ID --format \
  'user={{.Config.User}} readonlyRoot={{.HostConfig.ReadonlyRootfs}} mounts={{json .Mounts}}'
```

Similarly for `writer`:

```bash
docker container inspect WRITER_CONTAINER_ID --format \
  'user={{.Config.User}} readonlyRoot={{.HostConfig.ReadonlyRootfs}} mounts={{json .Mounts}}'
```

Inspect each element of `.Mounts`:

| Field | What to Verify |
| --- | --- |
| `Type` | `bind` or `volume` |
| `Source` | Host path/volume data path within intended scope |
| `Destination` | Exact mount target inside container |
| `RW` | `false` for `reader` and config; `true` for `writer`'s `/data` |
| `Name` | Named volume identifier if applicable |
| `Propagation` | Proper bind propagation, not unintentionally expanded |

For tmpfs, some Engines report it under `HostConfig.Tmpfs` or alternate mount metadata instead of `.Mounts`. Always check:

```bash
docker container inspect READER_CONTAINER_ID --format \
  '{{json .HostConfig.Tmpfs}}'
```

### Quick Human-Readable Mount Listing

On Engines supporting Go templates:

```bash
docker container inspect READER_CONTAINER_ID --format \
  '{{range .Mounts}}{{println .Type .Source "->" .Destination "RW=" .RW}}{{end}}'
```

Never read only Compose YAML: an old container not recreated after editing the file can **diverge** from the current model. `docker compose config` shows desired declaration; `docker inspect` shows live running container config.

### Verify Volume Identity

```bash
docker volume ls
docker compose config
```

Compose-created volumes typically carry the project prefix, such as `mount-scope-lab_app-data`. **Never assume the exact name solely from the file** if project names can be overridden via `-p`, `COMPOSE_PROJECT_NAME`, or env; inspect the running container directly.

## 27. Step 8: Test Persistence and Clean Up Only Scoped Resources

`/data/state.txt` resides in the named volume and therefore survives container replacement.

Stop/remove containers and network for **this exact lab project**:

```bash
docker compose down
```

Bring it back up:

```bash
docker compose up -d
docker compose exec -T reader cat /data/state.txt
```

Provided the volume stayed intact, expected output is:

```text
new version
```

**Never treat named volumes as backups.** A host disk failure, `docker volume rm`, `docker compose down -v`, or a writer overwriting data can still corrupt or lose state.

### Clean Up When Finished

```bash
docker compose down
```

In normal usage this **does not remove named volumes**. If you want to delete data **strictly belonging to this lab**, confirm exact project and volume names, ensure no other workload uses them, and run an authorized cleanup step.

**Never include `down -v` in production runbooks or default cleanup commands.** That flag deletes project named volumes and causes irreversible data loss absent backups.

## 28. Additional Exercise: `--mount type=bind` Fails Fast When Host Path Is Missing

This exercise compares config behavior only; **never run on real data**.

Create a test folder, e.g.:

```text
mount-scope-check/
└── config/
    └── public.txt
```

On Linux or an equivalent Bash shell:

```bash
mkdir -p config
printf 'training only\n' > config/public.txt
```

Mount read-only:

```bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/config,target=/etc/app,readonly" \
  alpine:3.21 \
  cat /etc/app/public.txt
```

Expected output:

```text
training only
```

Now test a **non-existent source path** inside the lab directory:

```bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/does-not-exist,target=/etc/app,readonly" \
  alpine:3.21 \
  true
```

Expected: Docker fails reporting the source path does not exist and **does not auto-create** `does-not-exist`, per normal `--mount type=bind` behavior.

You do not need to run `-v` with a bad source to observe auto-creation: avoiding silent creation on unmanaged hosts is the very point. In Compose, use long syntax with `bind.create_host_path: false` on supported versions to express that same fail-fast intent.

## 29. Mount Security Across Multi-Service Deployments

Sound architectures apply **role-based storage permissions**:

```mermaid
flowchart LR
    W["Writer service"] -->|"read-write"| DATA["Shared data"]
    R["Reader service"] -->|"read-only"| DATA
    CFG["Config publisher"] -->|"publishes file"| CONF["Config artifact"]
    W -->|"read-only"| CONF
    R -->|"read-only"| CONF
    W -. "Not mounted" .-> SECRETS["Other service's secrets"]
    R -. "Not mounted" .-> SECRETS
```

However, **multiple readers reading concurrently** does not mean apps safely handle live writer updates. Consider caching, transaction boundaries, atomic replaces, and schema compatibility.

### Frequently Overlooked Questions

- If a writer corrupts data, is a read-only reader protected from **reading corrupt data**? No.
- If a reader is compromised, can it **exfiltrate readable data** over the network? Potentially yes.
- If multiple writers share a JSON file, does an `rw` mount guarantee transactions/locking? No.
- If someone edits the host source directory, can a read-only reader see new contents? Potentially yes.
- If a volume backend resides on another host, is data encrypted and backed up? Must be verified separately.
- If the Compose project name changes, can a named volume point to a different volume? Yes.

**Mount permissions are one piece of authorization**, not a substitute for app-layer authorization, data integrity, or secret isolation.

## 30. Permission Governance in CI/CD and Policy-as-Code

Never glance at a single `:ro` line and consider mount governance complete. Pipelines must inspect the **merged Compose model** and **live runtime config after container creation**.

### Pre-Deploy Static Checks

- No bind sources from `/`, `/etc`, `/home`, `/root`, `/var/lib/docker`, or the Docker socket outside approved exceptions.
- No dev bind mounts like `./src:/app` in production manifests.
- Every bind mount source validated against an allowlist/path policy.
- Read-only (`read_only`) set for configs/CAs/static artifacts.
- `rw` data mounts granted strictly to writer services.
- When source paths must exist upfront, use `--mount` or `bind.create_host_path: false`.
- Separate build-time secrets, runtime secrets, and general configs.
- No plaintext credentials in Compose files, `environment`, or unguarded logs.
- Read-only rootfs and non-root users applied wherever feasible.
- No unreviewed capabilities/privileged mode.
- Services receive no extra networks or host paths beyond need.
- Never share `rw` volumes across processes lacking a concurrency strategy.
- Never rely on profiles/overrides as the sole security boundary.

### Runtime Checks

```bash
docker compose -f compose.yaml -f compose.prod.yaml config
```

Once services are up:

```bash
docker compose -f compose.yaml -f compose.prod.yaml ps
docker container inspect CONTAINER_ID --format '{{json .Mounts}}'
```

Never print secrets into public CI logs. When using JSON output from Compose config/inspect for policy gates, restrict artifact access and assert exact paths, volumes, and `RW` flags.

### Behavioral Tests

1. **Positive test:** writer writes cleanly to its intended volume.
2. **Negative test:** reader cannot write to that same volume over its `ro` mount.
3. **Negative test:** host config mount cannot be written.
4. **Rootfs test:** service cannot write outside its write-path contract.
5. **Persistence test:** intended data survives recreate.
6. **Absence test:** no Docker socket or out-of-allowlist host paths exist.
7. **Multi-platform test:** UID/GID and mount behavior on Linux AMD64/ARM64 or Desktop/rootless per support matrix.
8. **Failure test:** app handles volume full, permission denied, missing config, or storage I/O faults cleanly.

**Never run destructive negative tests against production data.** Use dummy files in test folders/volumes, and avoid `rm -rf` as a permission check.

## 31. Diagnosing Mount and Read/Write Permission Errors

| Symptom | Common Cause | Verification & Resolution |
| --- | --- | --- |
| Container fails to start on bind source | Source missing/wrong type/wrong host | Check Docker context, source file/dir on daemon, long syntax |
| Used `-v` and saw a strange empty folder | Docker auto-created missing bind source | Review path; switch to fail-fast `--mount` |
| App needs one file yet sees entire directory | Bind source is an overly broad directory | Narrow down to the approved file/path |
| Config mount is `ro` yet app sees edits | Modified from host/another container or overlapping mount | Inspect exact mount and other writers |
| `Permission denied` on `rw` bind | UID/GID/ACL/SELinux or parent directory perms | `id`, `stat`, `ls -ldn`, LSM logs |
| `Read-only file system` in reader's `/data` | Volume mount configured read-only | Intended behavior if reader shouldn't write |
| Non-root app cannot write legacy volume | Root-owned volume or UID mapping mismatch | Inspect volume; run controlled init migration |
| Dockerfile `chown /data` yet runtime still fails | Volume shadows image contents; separate volume owner | Provision ownership on the actual volume |
| `--read-only` breaks `/tmp` writes | Missing tmpfs or temporary mount | Add scoped tmpfs; do not open whole rootfs |
| `--read-only` yet `/data` writes succeed | Separate writable volume mount | Normal; verify `Mounts[].RW` |
| `:ro` yet nested mount is writable | Recursive/mount propagation differs | Inspect live mount table and kernel support |
| Bind path exists on laptop yet remote daemon misses it | CLI and Engine on separate hosts | Provision on daemon host or pick managed storage |
| Compose source path shifts across environments | Relative paths, base files, `-p`, env interpolation | `docker compose config` with exact file set |
| Production service still mounts source code | Merged override inherited dev mount | Extract dev mounts out of base; inspect merged config |
| Container reads secret file despite `ro` | RO stops writes, not reads | Remove unneeded secret mount; scope least privilege |
| Docker socket `:ro` yet container controls Engine | Mount flag does not restrict Docker API HTTP methods | Remove socket; use policy proxy/AuthZ if required |
| Works only after `chmod 777` | Masked owner/GID mismatch | Fix true owner/ACLs; never leave world-writable |
| `:Z` breaks sibling host service | SELinux relabeling modified host files | Inspect labels; restore policy via authorized admin |
| `tmpfs` runs out of space | Size limit/usage/memory cap | Quotas, cleanup, streaming, memory telemetry |
| Data “lost” after `down`/recreate | Wrote to writable layer or wrong volume name | Inspect mounts, project name, volume lifecycle |
| `down -v` wiped data | Named volumes removed | Backups/restore; guard destructive cleanup |
| Host disk full despite low container RAM | Volume/bind storage is independent of memory quota | Disk metrics, quotas, retention |
| Compose config looks valid yet live mounts differ | Old container not recreated or runtime limitation | `docker inspect`, controlled rollout/recreate |
| Port/service healthy yet file corrupted | Healthcheck doesn't validate data integrity | Validation, checksums, DB/WAL/backups, metrics |
| Root container still denied writes on path | RO mount or LSM/filesystem denial | Check mount flags; never jump to `--privileged` |

### Step-by-Step Investigation Workflow

1. Record **Docker context, project, service, container ID, and image ID**.
2. Read the error: exact path, `Permission denied` vs. `Read-only file system`, when it happens.
3. Inspect merged model: `docker compose ... config`.
4. Read live runtime mounts via `docker inspect`: `Type`, `Source`, `Destination`, `RW`.
5. Classify the source: bind, volume, tmpfs, config/secret, or rootfs.
6. Inspect host source and **canonical path**; check symlinks and nested mount points.
7. Cross-check UID/GID, ACLs, modes, rootless mapping, and SELinux/AppArmor.
8. Check whether shared writers/host processes are modifying the source.
9. Apply the minimal change: fix exact source path, `ro/rw` mode, or owner per policy.
10. Re-test positive/negative cases safely, collecting logs and evidence.

**Never use `--privileged`, mount host root, disable LSMs, or run `docker system prune` to fix routine mount errors.** Those actions inflate risk or wipe data before root cause is identified.

## 32. Responding When an Overly Broad Mount Is Found in Production

Suppose an audit discovers an API container bind-mounting a host directory holding both configs and extra secrets. Coordinate response via incident/change management.

### Step 1: Record Current State and Scope

- Identify image/container IDs, service owner, and Compose/deployment revision.
- Record `Source`, `Destination`, `RW`, and container creation time.
- Determine what data is readable/writable under UID/GID, ACLs, and LSMs.
- Check for signs of unauthorized access, file tampering, or anomalous egress.
- Secure logs and telemetry carefully; never paste secrets into public tickets.

### Step 2: Assess Impact

- Even if mounted `ro`, evaluate **data-disclosure risk**, not just tampering.
- If mounted `rw`, also evaluate **integrity risk** to host files/volumes.
- If mounting the Docker socket, expand investigation across **full Docker Engine/host authority**.
- If credentials could have been read, schedule rotation per incident policy.
- If the app serves external traffic, assess exploitability accordingly.

### Step 3: Narrow Privileges and Verify

- Narrow the mount source or replace a broad directory bind with a single config file.
- Set `read_only` on read-only sources.
- Remove unnecessary Docker socket/host directories.
- Move data writes to named volumes or managed storage with proper permissions.
- Recreate the container **in a controlled manner** to apply new mount settings.
- Re-read `.Mounts` and run behavioral tests.

**Never treat editing the Compose file alone as fixing the live runtime.** Mount changes generally require recreating the container through your deployment workflow.

## 33. Pre-Deployment Mount Review Checklist

| Question | Required Evidence |
| --- | --- |
| Full inventory of all mounts compiled? | Table of Source → Destination → Type → RW |
| Any overly broad host sources? | No unjustified `/`, `/etc`, `/home`, or Docker socket mounts |
| Can a single file be mounted instead of a directory? | Narrow scope matching read requirement |
| Should data path be persistent or ephemeral? | Justified choice of named volume/bind/tmpfs |
| Does source reside on the right Docker host? | Docker context, host/VM filesystem, exact path |
| Does source exist with matching type? | Verified file/dir, fail-fast when missing |
| Any symlinks or nested mounts? | Canonical path, mount table, policy review |
| Are config/static mounts all read-only? | `.Mounts[].RW=false` |
| Do writable mounts have explicit writers? | UID/GID, role, ACLs, target folders |
| Do multiple services share data mounts? | Reader `ro`, writer `rw`, concurrency strategy |
| Can the rootfs be read-only? | `ReadonlyRootfs=true`, separate tmpfs/data mounts |
| Does the app run non-root? | Dockerfile `USER`, Compose `user`, inspect `id` |
| Any `chmod 777` or overly broad `chown`? | None; least privilege enforced |
| Separate secret mechanism used? | Secret manager/mount + rotation/access control |
| Is the Docker socket/API exposed? | Unmounted; no unreviewed exceptions |
| SELinux/AppArmor verified? | Proper labels/policies, never arbitrarily disabled |
| Rootless/userns accounted for in UID mapping? | Host/container IDs and mount behavior tested |
| Could dev mounts leak into prod? | Merged Compose model and policy assertions |
| Does data have backups/quotas? | Retention, disk metrics, restore drills |
| Are tmpfs mounts bounded? | Size, OOM budget, cleanup |
| Image/platform tested? | Digest, native runtime, dependency checks |
| Mount config applied to live container? | `docker inspect` after recreate |
| `ro/rw` behavior tested? | Positive + negative tests on dummy data |
| Rollback plan ready? | Image digest, config version, volume strategy |
| Incident runbook ready? | Audit trail, containment, privilege reduction, rotation |

**Acceptance criteria:** every mount has a **clear business reason, explicit source and target, and minimal required permissions**, exposes no unrelated host paths/secrets, and live runtime evidence proves read-only/writable behavior matches design.

## 34. Self-Check Questions

1. Why can a non-root container still corrupt host data if given an overly broad bind mount?
2. How do mount source and target differ?
3. Which data types suit bind mounts, named volumes, and tmpfs?
4. Why does a read-only mount not equate to an immutable snapshot of the source?
5. Why should a service needing one config file receive a single-file bind mount rather than the whole directory?
6. How do `-v` and `--mount type=bind` differ when the source path does not exist?
7. Why can auto-creating an empty host directory from a typo cause security/operational bugs?
8. How does Compose long syntax simplify security reviews compared to short syntax?
9. What is `bind.create_host_path: false` for, and why check Compose version?
10. How does service-level `read_only: true` differ from `read_only: true` on a volume entry?
11. Why does `rw` on a mount not guarantee UID 10001 can write?
12. How do owner/group/mode and ACLs govern mount access?
13. When a Dockerfile `chown`s `/data`, why might an existing named volume still reject writes by the new user?
14. Is named-volume copy-up a reliable data/ownership migration method for existing volumes?
15. What does `volume.nocopy: true` change?
16. With a volume mounted `ro` in `reader` and `rw` in `writer`, can `reader` observe new content written by `writer`?
17. Does `:ro` on a Docker socket block Docker Engine API write methods?
18. Which host directories must especially be avoided in mounts, and why?
19. Does a read-only rootfs block writes to tmpfs or named volumes?
20. What are the trade-offs of tmpfs size and `noexec`?
21. Why shouldn't a state file needing atomic replace stage temp files on a separate tmpfs filesystem?
22. Are bind-mount source paths resolved on the Docker CLI machine or the daemon machine?
23. How do Docker Desktop and remote Docker contexts alter host path resolution?
24. Why do canonical paths and symlinks matter when choosing a bind source?
25. How can nested mounts and mount propagation affect `:ro` assumptions?
26. Why can SELinux deny writes even when mode bits and `rw` allow?
27. Why shouldn't `:Z`/`:z` be applied casually to sensitive host directories?
28. Why can a read-only secret mount still leak data?
29. In the lab, why could `writer` write to `/data` despite a read-only rootfs?
30. In the lab, why couldn't `reader` create `/data/reader-write.txt` even though its UID matched `writer`?
31. Why does `reader` seeing `writer`'s new file not contradict its read-only mount?
32. Why couldn't `writer` write `/tmp` while `reader` could, despite both setting `read_only: true`?
33. What do `Type`, `Source`, `Destination`, and `RW` in `docker inspect` prove?
34. If Compose config changed mount modes yet an old container wasn't recreated, how do you check live runtime state?
35. Why must `docker compose down -v` be tightly controlled?
36. If production accidentally inherits a dev bind mount, how do you check the Compose merge?
37. When discovering a host secrets directory mounted `ro` into an API, what risks still exist?
38. If a container can read a token and reach the Internet, do `:ro`/non-root stop data exfiltration?
39. Why does an `ro` mount not replace application-layer authentication or data integrity?
40. Which negative/positive tests verify `reader` cannot write while `writer` still writes cleanly?
41. What happens if two containers write the same JSON file concurrently without locking/transactions?
42. Before running a root init job to fix volume ownership, what must you verify?
43. Why must policy-as-code inspect the merged Compose model rather than linting individual YAML files?
44. When an API fails startup with `Permission denied`, why shouldn't you jump to `--privileged`?
45. When should a dedicated `writer` service be separated from `reader` services?
46. If a bind source contains a writable nested mount, what additional checks are needed before claiming all data is read-only?

**Key Takeaway:** Mount protection starts by **narrowing the attached source**, not merely appending `:ro` to an oversized path. Use **read-only bind mounts** for read-only configs/data, **narrowly writable named volumes** for persistent state, **quota-bounded tmpfs** for temp files, and **avoid mounting the Docker socket or sensitive host filesystems** unless strictly required. `:ro` **only blocks writes through that mount**—it does not stop reads, create snapshots, or block other writers. Combine non-root `USER`, read-only rootfs, ACLs/LSMs, Docker context checks, and merged Compose audits, and **verify via `docker inspect` plus positive/negative read/write lab tests**, never trusting YAML alone.
