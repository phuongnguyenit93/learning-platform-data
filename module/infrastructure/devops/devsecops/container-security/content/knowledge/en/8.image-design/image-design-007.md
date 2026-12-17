# File Ownership, Working Directories, and Default Users

## Learning Objectives and Context

Within the **Image Design** chapter of module `DEVSECOPS_CONTAINER_SECURITY`, this lesson explains how to design **file/directory ownership, `WORKDIR`, and default user `USER` directly from the Dockerfile**, then verify those permissions when running the image in Docker or Kubernetes. This is a critical link in container security: an image may be vulnerability-scanned, have an SBOM, and come from a trusted registry, yet if the application defaults to UID 0 or can overwrite its own binaries/configs, an application vulnerability can still produce greater impact than necessary.

The module spans **image design/build → vulnerability scanning/SBOM → registry/release → Linux privilege restriction → secrets → Pod/Kubernetes policies → runtime monitoring and incident response**. Image design focuses on conditions proactively controlled at build time while distinguishing **image metadata and filesystem** from **runtime realities when volumes, user namespaces, admission policies, and node permissions take effect**.

After this lesson, learners can:

1. Explain `USER`, `WORKDIR`, `COPY --chown`/`--chmod`, file owners, and Unix permission bits across the build–run chain.
2. Distinguish UID/GID **inside the image**, process UID/GID **inside the container**, UID/GID **on the host**, and cases involving user namespaces/rootless mode.
3. Design **non-root-by-default** images where executables/configs are normally **read-only** and writable directories receive **dedicated, minimal** permissions.
4. Diagnose common errors: `WORKDIR` created without app ownership, bind mounts masking image files, missing group permissions, missing `x` on parent directories, `chown` at startup, executables missing execute bits.
5. Write multi-stage Dockerfiles and Kubernetes manifests properly using `runAsNonRoot`, `runAsUser`, `runAsGroup`, `readOnlyRootFilesystem`, `fsGroup`, volumes, and seccomp.
6. Design positive/negative tests, CI gates, threat scenarios, diagnostic playbooks, and acceptance criteria for file permissions and default users.

> **Core Principle:** The application user only needs **permission to read/execute approved code and write to exact required data zones**. Never leave images running as root by default just to avoid permission errors; equally, never `chown -R` all source code to the app user if the app does not need to modify code.

## 1. Three Layers to Evaluate Separately: Image, Process, and Runtime Filesystem

Reading a Dockerfile alone cannot tell you what an app can do. Distinguish:

| Layer | Who or What Determines It? | Example | What Must Not Be Assumed |
| --- | --- | --- | --- |
| **Image configuration** | Dockerfile and final image manifest/config | `USER 10001:10001`, `WORKDIR /opt/app` | Cannot assume runtime won't override user, or volumes are writable |
| **Image filesystem** | Base image, `RUN`, `COPY`, `ADD`, layers, file metadata | `/opt/app/server` owned by `root:root`, mode `0555` | Cannot assume runtime mounts preserve image files/owners at the same path |
| **Container process** | Image default + `docker run --user` or Pod `securityContext`/runtime | Process actually runs as UID/GID 10001 | Cannot assume host UID equals container UID when user namespaces exist |
| **Runtime filesystem** | Overlay writable layer, `--read-only`, tmpfs, bind mounts, volumes, CSI | `/tmp` is `emptyDir`, `/data` is a PVC | Cannot assume volume permissions match the masked image layer |
| **Host/kernel controls** | User namespace mapping, DAC/ACL, capabilities, LSM, seccomp | Host file owner, SELinux type, UID map | Cannot assume non-root eliminates all kernel bugs or secret exposure |

```mermaid
flowchart TD
    SRC[Source, dependencies, Dockerfile] --> BUILD[Build image layers]
    BUILD --> META[Image Config: User / WorkingDir / Entrypoint]
    BUILD --> FS[Filesystem: owner / mode / symlinks]
    META --> RUN[Container runtime / PodSpec]
    FS --> RUN
    RUN --> UID[Process UID, GID, groups, capabilities]
    RUN --> MOUNT[Overlay / read-only rootfs / volumes]
    UID --> K[Host kernel: DAC / LSM / seccomp / UID mapping]
    MOUNT --> K
    K --> ACCESS[Resources actually readable / writable / executable]
```

**Example:** An image declares `USER 10001`, yet the Pod mounts a volume at `/opt/app/cache` with a different owner and mode `0700`. The app may **fail to write** despite a valid Dockerfile. Conversely, if an API can write to all of `/opt/app` or mounts the Docker socket, non-root does not protect image code or privileged assets.

### 1.1. `USER` and File Access Rights Are Two Distinct Mechanisms

`USER` defines the default process identity inside the image. The OS evaluates file access via **UID/GID, supplementary groups, permission bits, ACLs, mount flags, and LSMs**. Running as UID 10001 does not automatically make `/var/cache/app` owned by UID 10001 or grant access to that path.

A Dockerfile can also declare `WORKDIR /app` while app files belong to `root:root`; that is **not necessarily a bug** if the app only reads/executes. A safer pattern keeps **code and configs un-writable by the app user**, creating only dedicated writable directories as genuinely required.

## 2. Threat Model: Why File Permissions and Default Users Change Impact

### 2.1. Assets and Attack Paths

| Asset | Threat Actor / Assumed Foothold | Condition Increasing Risk | Condition Reducing Impact |
| --- | --- | --- | --- |
| **Binaries, scripts, libraries** | Actor exploiting RCE in API | Process can write executables, startup scripts, or libraries used on restart | Code/configs root-owned, app process read/exec-only, read-only rootfs where feasible |
| **Business data** | RCE or malicious dependency | App mounts read-write volumes broader than business needs | Separate volumes, roles/ACLs, scoped data, read-only where appropriate |
| **Secrets** | RCE reads files/configs/env | Tokens baked into image or co-located with public data | Secret manager, narrow identity, never bake into layers, scoped paths/permissions |
| **Host files** | Process has host path mount | Bind mount contains sensitive files and mapping/permissions allow access | Avoid arbitrary hostPath mounts, host permissions/LSM, user namespaces, read-only mounts |
| **Docker/CRI socket** | Actor hijacks app privileges | Socket mounted and process has permissions to access it | Never mount socket to apps; separate admin channel with authorization |
| **Availability** | App bug or actor writes unbounded files | Rootfs/volumes writable without quotas or resource limits | Separate writables, quotas, `emptyDir.sizeLimit` where appropriate, cgroups, monitoring |

Example threat statement:

> **T-IMAGE-OWN-01:** An actor exploits a flaw in an upload endpoint of `invoice-api`, executing code as the application process identity. If that user can write to the binary or startup configuration in the image, the actor may modify artifacts inside the running container, corrupt processing, or affect subsequent process restarts where modifications persist in the corresponding writable layer/volume. If code is owned by root and the root filesystem is read-only, this code-overwrite path is blocked, though the actor can still operate on volumes/secrets permitted to the application.

Do not assume editing a code file equals host takeover. Conversely, do not claim `readOnlyRootFilesystem: true` prevents all tampering if `/data`, `/tmp`, or other volumes remain writable. **Evaluate based on actual effective permissions of the process and specific mounts.**

### 2.2. Common Design Mistakes

These three patterns warrant scrutiny:

```dockerfile
# Illustrates PATTERNS TO REVIEW only, not recommended Dockerfiles.
FROM example/base:tag
WORKDIR /app
COPY . .
# No USER declared: if base image defaults to root, app runs as root.
CMD ["./app"]
```

```dockerfile
# Illustrates design flaw: opening all permissions to avoid permission errors.
RUN chmod -R 777 /app /data
```

```dockerfile
# Illustrates anti-pattern: entire code directory writable by app.
RUN chown -R app:app /app
USER app
```

The last case is **not always technically wrong**: some systems generate artifacts in `/app`. Yet if `/app` holds the program, the runtime user can alter program files if granted write rights; instead **separate read-only code from writable state**. Likewise, using root in a build stage to install packages or create accounts does not mean the final image must run as root. Inspect the **final stage and final image config**.

## 3. Understanding `USER`: UID, GID, and Default Users

### 3.1. `USER` Sets Identity for Subsequent Instructions and Runtime

In a Dockerfile, `USER` specifies the default user (and optionally group) for subsequent instructions like `RUN`, and for the container entrypoint when launched without runtime overrides. Example:

```dockerfile
FROM example/runtime:tag

# Build-stage commands needing root run before dropping privileges.
RUN mkdir -p /opt/app /var/lib/myapp \
    && chown 10001:10001 /var/lib/myapp \
    && chmod 0750 /var/lib/myapp

WORKDIR /opt/app
COPY --chown=0:0 ./bin/myapp ./myapp
RUN chmod 0555 ./myapp

USER 10001:10001
ENTRYPOINT ["/opt/app/myapp"]
```

**Note:** syntax illustration only; `example/runtime:tag` and `./bin/myapp` are placeholders to replace with vetted images/artifacts. Actual runnability also depends on binary architecture, dynamic libraries, filesystem, and Pod/runtime configs.

Instruction order matters: after `USER 10001`, a normal `RUN apt-get install ...` will fail without package-manager privileges; after `USER 10001`, a `COPY` **does not automatically** assign ownership to the active user. Check which user `RUN` executes under and which owner `COPY` creates independently.

### 3.2. Numeric vs. Named UID/GID

| Form | Meaning | Benefits / Conditions |
| --- | --- | --- |
| `USER 10001` | Selects UID 10001; default group depends on image/runtime | Needs no username resolution; still verify actual GID/groups |
| `USER 10001:10001` | Explicitly sets UID and primary GID | Typically improves predictability when testing permissions |
| `USER app` | Username must resolve appropriately inside the image | Readable, yet depends on `/etc/passwd`/identity backend |
| `USER app:app` | User/group names must exist inside the image | Helpful for debugging, yet pin numeric IDs when matching volumes |

**Prefer numeric UID/GID for production images** for consistency across clusters and policy engines, especially with distroless images or admission checks requiring numeric UIDs. No single UID is magically "safe" across all organizations. UID 10001, 65532, or another value is a convention; avoid collisions with volume/user-namespace designs, and never use UID 0 without approved justification.

You cannot infer exact primary GID, supplementary groups, or file rights solely from `USER 10001`; inspect the running process. Some runtimes/Kubernetes versions apply group merging and extra policies per configuration. Thus **`USER 10001:10001` clarifies the primary group yet does not prove the process lacks supplementary groups**.

### 3.3. Image Users Are Not Host Users

`/etc/passwd` inside an image maps **name → UID/home/shell**, and `/etc/group` maps group names; they **do not create host users**. A container process can run as UID 10001 even without a matching `/etc/passwd` entry, though libraries calling `getpwuid`, home lookups, or certain programs may fail or show blank names.

With rootless Docker or user namespaces, UID 10001 **inside** may map to a different numeric host UID. In Kubernetes, `runAsUser` sets the container process UID per runtime mechanics; do not assume the UID on underlying host-mounted filesystems equals 10001. When analyzing volume rights, inspect **actual ID mapping**, CSI/storage, DAC/ACL, LSM, and permission layers.

### 3.4. Image Default `USER` Is Not an Immutable Policy

Docker CLI can override the image's user via `docker run --user ...`; Kubernetes can set `securityContext.runAsUser`. Anyone holding full control of a rootful Docker daemon can launch containers with different privilege configurations even when the image defaults to non-root. Therefore:

- **Image:** declare a non-zero `USER` and set clean permissions at build time.
- **Admission/deployment:** require non-root and forbid out-of-policy `privileged`/`hostPath`/host namespaces; restrict who can edit PodSpecs.
- **Runtime:** verify actual UID/GID, capabilities, mounts, and namespaces; never treat a Dockerfile line as sufficient.

**A non-root image does not mean a rootless daemon.** On rootful Docker, `dockerd` may still run as host root. Rootless engines and Pod user namespaces are separate mechanisms adding a UID-mapping boundary distinct from `USER`.

## 4. Linux File Ownership, Permission Bits, and Directory Traversal

### 4.1. Basic DAC Access Control Structure

A standard Unix/Linux file has an **owner UID, owner GID, and permission bits** for owner (`u`), group (`g`), and others (`o`). The letters `r`, `w`, `x` mean slightly different things for **files** vs. **directories**:

| Object | `r` | `w` | `x` |
| --- | --- | --- | --- |
| **Regular file** | Read contents when other checks permit | Modify contents per remaining checks | Execute file if format and environment permit |
| **Directory** | List entry names inside the directory | Create/delete/rename entries (typically requires **both `w` and `x`** on the directory) | Traverse/access entries by name, subject to entry's own permissions |

Example:

```text
drwxr-xr-x  root root   /opt
drwxr-xr-x  root root   /opt/app
-r-xr-xr-x  root root   /opt/app/server
drwxr-x---  app  app    /var/lib/myapp
-rw-r-----  root app    /etc/myapp/config.yml
```

Modes in octal: `0755` for directories writable by owner and readable/traversable by others; `0555` for read/execute-only binaries; `0750` for state directories accessible only by owner/group per those bits; `0640` for configs writable by owner and readable by group. Modes **do not replace ACLs/SELinux/AppArmor** and do not protect against rootful daemon APIs.

**Common trap:** a file may be `0644`, yet if a parent directory lacks `x` for the process, the process still **cannot open the file**. Conversely, a user with write access on a **parent directory** can rename or delete entries under applicable rules even without `w` on the file itself; thus code integrity depends on **both files and parent directories/ancestors**.

### 4.2. File Permissions Alone Do Not Control Overwrites

Suppose `/opt/app/server` is `0555` owned by `root:root`, yet `/opt/app` is owned by `app` with mode `0775`. The app may be able to **rename/delete and replace the entry** inside the directory depending on sticky bits/ACLs/LSMs. This undermines "read-only code" even though the binary lacks a `w` bit.

Hence a common baseline is:

```text
/opt/app                 root:root    0755    # not writable by app
/opt/app/server          root:root    0555    # app reads/executes, cannot edit
/etc/myapp               root:root    0755    # not writable by app
/etc/myapp/config.yml    root:root    0644    # contains no secrets
/var/lib/myapp           10001:10001  0750    # app writes only when genuinely needed
```

If configs hold secrets, do not apply `0644` publicly by habit: use **secret mounts** and minimal group/permissions per runtime model, never baking secrets into layers. If the app logs strictly to stdout/stderr and stores no local filesystem state, **you may need no writable `/var/lib/myapp` at all**.

### 4.3. `setuid`, `setgid`, Sticky Bit, and File Capabilities

Beyond `rwx`, Unix permissions include special modes. Never inherit them blindly from base images or tarballs:

| Mechanism | Typical Meaning | Review Question |
| --- | --- | --- |
| **`setuid` on executable** | Can alter effective UID upon execution per kernel rules and constraints | Does the app truly need setuid binaries? Can they be stripped from runtime? |
| **`setgid` on executable/directory** | Affects effective GID on executables; lets new files inherit group on directories depending on FS | Does it match an approved shared-group data zone? |
| **Sticky bit on directory** | E.g., `/tmp` with `1777`, restricts deleting/renaming unowned entries per kernel rules | Do shared temp directories have proper sticky bit, quotas, and mount flags? |
| **Linux file capabilities** | Grants specific kernel capabilities to an executable per kernel policy | Grants unnecessary kernel rights or behaves differently under `no_new_privs`/userns/LSM? |

Do not blindly strip all special bits from system base images without understanding OS/app needs; equally, do not retain every privileged binary "because upstream included it." Pick minimal runtime images, review executables with special bits, and enforce `allowPrivilegeEscalation: false` and capability drops.

### 4.4. `umask` and Permissions on Runtime-Created Files

`umask` masks out permission bits **removed** when an application creates files/directories via syscalls. For example, with `umask 0027`, a file created requesting `0666` typically receives `0640`, and a directory requesting `0777` receives `0750` (subject to ACL/FS rules). However, **not every app relies on defaults**: languages/runtimes can pass explicit modes, call `chmod`, or apply ACLs.

Never treat `umask` as cross-container authorization or comprehensive secret protection. When multiple processes/users share a volume, align **primary GID, supplementary groups, directory setgid/ACLs, and `umask`** by policy, then test read/write/cross-user behavior. Kubernetes `fsGroup` does not automatically control a process's internal `umask`.

### 4.5. Troubleshooting Path Permissions with the Right Questions

When hitting `Permission denied`, ask in order:

1. What are the process's **actual UID, primary GID, and supplementary groups**?
2. Who owns the file, and what ACLs/xattrs/LSM labels exist?
3. Do all parent directories have `x`; does the containing directory have `w`/`x`?
4. Does the file/path come from an image layer, writable layer, bind mount, tmpfs, projected Secret, or PVC?
5. Does the mount carry read-only, `noexec`, SELinux context, user namespace ID mapping, or storage restrictions?
6. Is the app attempting to **create a file**, **edit contents**, **rename**, **delete an entry**, **execute a file**, or **read a secret**? Required rights differ.

This tests **actual effective access risk**, not just the `USER` line in a Dockerfile.

## 5. `WORKDIR`: Sets Execution Location, Does Not Grant Ownership

### 5.1. What Does `WORKDIR` Affect?

`WORKDIR /opt/app` sets the working directory for subsequent `RUN`, `CMD`, `ENTRYPOINT`, and relative `COPY`/`ADD` instructions, and creates the directory if missing. However, **creating a directory and setting the current working directory does not transfer ownership to `USER`**, nor grant the process write rights there.

```dockerfile
FROM example/runtime:tag

# Directory may be created in the image by the builder.
WORKDIR /opt/app
COPY ./build/server ./server
USER 10001:10001
ENTRYPOINT ["./server"]
```

If `/opt/app` and `server` are owned by `root:root` with read/execute modes, the app runs yet **cannot write** new files in `/opt/app`. That is usually desirable when the app only executes a binary. If the app insists on writing relative paths like `./logs` or `./uploads`, it fails. Preferred fix: **reconfigure the app to use dedicated state paths** with properly owned volumes/directories rather than making the whole code directory writable.

### 5.2. Avoid Unintentional Relative `WORKDIR`s

Dockerfiles allow multiple `WORKDIR` lines; relative paths resolve against the active `WORKDIR`, which may be inherited from a base image. Example:

```dockerfile
FROM example/base:tag
WORKDIR /opt/app
WORKDIR cache
# Current working directory is now /opt/app/cache, not /cache.
```

Best practice is using **absolute paths** in the runtime stage, such as `/opt/app` or `/srv/app`, and verifying `Config.WorkingDir` on the final image. If a base image changes its default `WORKDIR`, a Dockerfile omitting an explicit path can shift relative paths after a base upgrade. In multi-stage Dockerfiles, check **every stage**, since `FROM` starts a fresh stage with that base's metadata.

### 5.3. `WORKDIR` Is Not Runtime Data Storage

Separate three roles:

| Path | Purpose | Recommended Permission Setup |
| --- | --- | --- |
| `/opt/app` | Built code/binaries/templates | Root-owned, read/execute as needed, un-writable by app |
| `/etc/myapp` | Non-secret static configs or config pointers | Read-only for app; secrets mounted separately per policy |
| `/var/lib/myapp` or `/data` | Persistent state if app requires it | Dedicated volume, owner/ACL matching runtime UID/GID, quotas and backups |
| `/tmp` or `/run/myapp` | Temp files, socket/PID files, runtime scratch | Scoped tmpfs/`emptyDir`/volume, size-limited, mount flags where compatible |
| stdout/stderr | Application logs | Prefer log streaming; avoid writable log directories in image |

Not every app needs all paths. Under a read-only rootfs, the runtime can supply `/tmp`, `/run`, or another path as tmpfs/volume—verify if the app needs them. Some libraries write caches into **`$HOME`** or relative working directories even if main app code doesn't; test startup and uncommon code paths.

### 5.4. `HOME` Is Not `WORKDIR`

`HOME` is an environment variable or user-database attribute; `WORKDIR` is the process's current working directory. Some libraries/CLIs look for caches, credentials, or configs under `$HOME`, while relative paths follow `WORKDIR`. An image with `USER 10001` yet `HOME=/root` or a missing home directory causes subtle errors.

Never fix this by opening `/root` permissions to the app. Create a **secret-free dedicated home** for the app user with narrow permissions, or explicitly configure cache/runtime paths. Choose paths and modes matching real app needs; never copy root's or a developer's home directory into images.

## 6. File Ownership Across Layers: `COPY`, `ADD`, `RUN`, and Multi-Stage

### 6.1. `COPY` Does Not Default to the `USER` Owner

In standard Linux builds, files/directories created by `COPY` from the build context default to UID/GID **0:0** unless `--chown` is specified, even after switching to a non-root `USER`. This is a key distinction between **builder-created layer metadata** and **running process UID**.

```dockerfile
FROM example/runtime:tag
WORKDIR /opt/app
USER 10001:10001
COPY ./app ./app
# Do not assume /opt/app/app belongs to 10001:10001 just because USER was set.
```

To set ownership on copy, use `COPY --chown=<uid>:<gid>`:

```dockerfile
FROM example/runtime:tag
WORKDIR /opt/app

# Code only needs reading/executing by app: can keep root ownership.
COPY --chown=0:0 --chmod=0555 ./build/server ./server

# If a specific file/directory must be app-owned, grant explicitly.
COPY --chown=10001:10001 --chmod=0640 ./sample-data.json /var/lib/myapp/sample-data.json

USER 10001:10001
ENTRYPOINT ["/opt/app/server"]
```

**Example caveats:** source paths, images, and app layout are fictitious; destination directories must exist with appropriate permissions, and `sample-data.json` must hold no secrets. `--chmod` support depends on Dockerfile syntax/frontend and builder; verify against your BuildKit/Dockerfile frontend. Never copy examples into production Dockerfiles untested.

### 6.2. When to Use `--chown` and When Not To

| Asset | Typical Appropriate Ownership / Policy | Rationale |
| --- | --- | --- |
| Immutable binaries and scripts | Root-owned, `0555`/`0755` or `0644` by type | Reduces ability of app to modify code in-container |
| Static non-secret configs | Root-owned, read-only to authorized process | Prevents RCE from altering configs and changing app behavior |
| Mandatory writable data/state | App UID/GID or appropriate group per volume/FS | Grants exact required ops without opening whole filesystem |
| Runtime cache | App-owned with narrow mode, usually via tmpfs/volume | Keeps code directory un-writable |
| Shared group data | Owner/group, setgid/ACL/umask per policy | Enables authorized multi-process access without `777` |
| Secrets | Never baked into images; mounted by secret system | Reduces leak exposure via layers, registries, caches, build logs |

**"Always `COPY --chown` everything to the app user" is not optimal hardening.** Some frameworks need writable paths, yet always ask why code itself would be writable. For read-only codebases, **root-owned read-only code and app-owned state** establish a stronger boundary.

### 6.3. `RUN chown` Affects Layers and Image Size

Running `RUN chown -R 10001:10001 /opt/app` near the end of a build alters metadata across many files and can inflate layers depending on filesystem/builder. With multi-stage builds, setting ownership directly via `COPY --chown` avoids bulk layer rewrites. `RUN` steps needing root stay isolated in build stages so the final runtime stage carries only required artifacts.

Never `chown -R` **production volumes at app startup** as a blanket permission fix: it slows startup, risks races on shared volumes, introduces bad rights, or corrupts other workloads' data. Instead **provision volumes cleanly via storage/CSI/ACLs**, use `fsGroup` where volume drivers support it, and test with dummy data.

### 6.4. `ADD` and Archive Extraction Require Extra Review

`ADD` adds behaviors beyond `COPY`, such as extracting certain local archives per Dockerfile semantics and URL/source forms. When unpacking archives/tars or copying artifacts across stages, inspect **file metadata (owner, mode, symlinks, hardlinks)**. Never assume archive entries have safe modes or that `ADD` normalizes rights to match `USER`.

Prefer `COPY` for ordinary files/artifacts; whenever extracting archives, validate paths, owners, file modes, links, special bits, and contents against expected bounds. **Never unpack untrusted tarballs and accept raw file capabilities, setuid bits, or unexpected symlinks into final runtime images.**

### 6.5. Permissions from Base Images and Stages Can Be Inherited

`FROM` inherits the base image's existing `USER`, `WORKDIR`, `ENV`, filesystem layout, and entrypoint. A `:nonroot` base may already set a non-zero UID; a standard base may default to root. **On every base image upgrade**, re-verify final image config, file ownership, and behavior—do not trust tag names or READMEs alone.

With multi-stage builds:

- Build stages may run as root to install packages/build dependencies inside an isolated builder.
- Final stages must hold only needed runtime artifacts, safe owners/modes, and an explicit `USER` or verified non-root default.
- `COPY --from=<stage>` copies files yet **does not automatically assign the final stage process's UID**; use `--chown` or verify ownership.
- `USER` in a build stage **does not carry over** to a final stage starting from a different `FROM` base.
- Build-time secrets must use proper secret mounts/managers; **never use `ARG`, `ENV`, or `COPY` to embed private keys** into layers and delete them later.

### 6.6. Name-Based `--chown` Depends on an In-Image User Database

`COPY --chown=app:app` requires the builder to resolve user/group names inside the image environment where supported; on `scratch` or distroless bases lacking `/etc/passwd`, it can fail. Using **numeric `--chown=10001:10001`** avoids username lookups in the image. Likewise, `USER app` can complicate minimal runtime images lacking user records.

Do not pick numeric IDs arbitrarily: standardize conventions across teams, align file ownership, verify against Kubernetes/host volumes, and account for platforms using **random UIDs** or user namespace mapping.

## 7. Design Pattern 1: Multi-Stage Go with Non-Root Runtime and Immutable Code

### 7.1. Functional Requirements

Suppose `catalog-api` compiles to a static Go binary, listens on port 8080, needs no code or rootfs writes, and logs to stdout/stderr. Runtime provides `/tmp` if any task needs temp files. The image should achieve:

- Final stage **free of compilers, package managers, and unnecessary shells**.
- Binary owned by a non-app user and un-writable by the app.
- Explicit, predictable absolute `WORKDIR`.
- Non-zero UID/GID `USER`; app binds no privileged ports.
- Image holds zero signing keys, registry tokens, or build secrets.

### 7.2. Illustrative Dockerfile

```dockerfile
# syntax=docker/dockerfile:1

# Versions/image names are illustrative: in CI, pin approved digests.
FROM golang:1.24-alpine AS build
WORKDIR /src

# Separate go.mod/go.sum to leverage build cache appropriately.
COPY go.mod go.sum ./
RUN go mod download

COPY . .
RUN CGO_ENABLED=0 GOOS=linux go build \
    -trimpath -ldflags="-s -w" -o /out/catalog-api ./cmd/catalog-api

# Minimal runtime with built-in non-root user; verify actual metadata.
FROM gcr.io/distroless/static-debian12:nonroot AS runtime
WORKDIR /opt/app

# Keep code root-owned and read/execute-only.
COPY --from=build --chown=0:0 --chmod=0555 \
    /out/catalog-api /opt/app/catalog-api

USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/opt/app/catalog-api"]
```

This is a **template requiring adaptation**, not an artifact built in this lesson. It assumes `go.mod`, `go.sum`, and `./cmd/catalog-api` exist, dependencies support `CGO_ENABLED=0`, the binary targets the right Linux architecture, and no builder dynamic libraries are needed. Pin both builder and runtime base images by **digest** in real builds, verify architecture/CGO, and test TLS/certificate trust in your environment.

**Why own the binary as `0:0` while running as `65532:65532`?** A non-root process only needs **read/execute** rights on the binary. When ownership/rootfs block non-root writes to the binary, an RCE cannot trivially overwrite code in the image layer (though other attack vectors remain). Conversely, `COPY --chown=65532:65532` on code files grants **ownership** the app does not need; that becomes write power whenever permission bits/ACLs or directory settings allow. Restricting both owner and mode is cleaner.

**Do not confuse `EXPOSE 8080` with opening a network port:** `EXPOSE` is image metadata/documentation; actual ingress and port publishing depend on runtime/Pod/Service/proxy configs. Even on 8080, enforce auth/TLS/network policies separately.

### 7.3. Checking Permissions After Build

A distroless image has no shell or `ls`, so `docker run image sh -c 'ls -l /opt/app'` **will fail**. Inspect from a **trusted build stage/harness** using a filesystem metadata check job, `docker image inspect` for config, and API functional tests. If using a separate debug image, avoid adding shells or unneeded debug privileges into the final image just to ease testing.

Image config inspection example:

```bash
# Replace image with the digest/tag ref just built by CI in the lab.
docker image inspect catalog-api:lab \
  --format 'User={{.Config.User}} Workdir={{.Config.WorkingDir}}'

# Test app normally with read-only rootfs and bounded tmpfs.
# Run on an authorized lab daemon using loopback port.
docker run --rm --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=32m \
  --cap-drop ALL --security-opt no-new-privileges:true \
  -p 127.0.0.1:8080:8080 catalog-api:lab
```

Inspect output shows **image defaults**, not guaranteeing runtime overrides won't alter them. Runtime tests must exercise health checks, requests, signals/shutdown, and temp writes. `--read-only` makes the root filesystem read-only, yet **tmpfs remains writable**, so manage its size limits and permissions separately. A rootless daemon is a separate control, not proven by `--cap-drop ALL` or `USER`.

### 7.4. What If the App Needs Persistent Writes?

Do not make `/opt/app` writable. Reconfigure the app to use `/var/lib/catalog` or `/data`, then **mount a dedicated volume** at runtime. Verify owner/GID and backup/restore per volume driver. If state must sit at a specific path, configure an env var pointing to the volume, prepare the volume via orchestration, or isolate an app-specific path with narrow ownership.

## 8. Design Pattern 2: Python Runtime with Dedicated Home and State Directories

Not every app becomes a static binary. Python, Node.js, or JVM apps may write library caches, temp files, home configs, dynamic links, or JVM heap dumps on uncommon paths. **Design intentional writable paths** rather than falling back to root so libraries can write everywhere.

### 8.1. Illustrative Dockerfile

Suppose a repo has a locked/managed `requirements.txt` and package `src/myapp` with `__main__.py` runnable via `python -m myapp`:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim AS runtime

# User/group creation commands run in build stage with required build rights.
RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid 10001 \
         --home-dir /home/app --create-home \
         --shell /usr/sbin/nologin app \
    && install -d -o 10001 -g 10001 -m 0750 /var/lib/myapp \
    && install -d -o 10001 -g 10001 -m 0750 /home/app/.cache

ENV HOME=/home/app \
    PYTHONPATH=/opt/app \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /opt/app

# Dependencies must be pinned, scanned, and supply-chain checked per CI policy.
COPY --chown=0:0 --chmod=0644 requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Source is read-only code; never transfer whole code directory to app ownership.
COPY --chown=0:0 src/ /opt/app/
RUN find /opt/app -type d -exec chmod 0755 {} + \
    && find /opt/app -type f -exec chmod 0644 {} +

USER 10001:10001
EXPOSE 8080
CMD ["python", "-m", "myapp"]
```

**Template limitations:** `python:3.13-slim` is an example tag; production builds must pick a supported release and pin digests. Enforce lockfiles/hashes and dependency governance, verify private package credentials never enter layers, review licenses/SBOMs, and test all imports/extensions needing system libraries. The template sets `.py` source to `0644`, suitable when invoked **as a Python module**, yet **unsuitable** for scripts invoked directly via executable bits; if direct execution is needed, keep `0555`/`0755` on those specific files.

Some Python libraries write caches/temps outside `/home/app/.cache` or `/var/lib/myapp`; profile real workflows. `PYTHONDONTWRITEBYTECODE=1` suppresses normal `__pycache__` writes by the interpreter, yet **does not stop every library from writing files**. Read-only runtime rootfs requires mounting tmpfs/volumes for genuine write paths and verifying.

### 8.2. What Matters When Creating Users Inside Images?

| Decision | Rationale | Caveat |
| --- | --- | --- |
| Create group/user with **fixed** UID/GID | Simplifies verifying permissions and group ownership | Can collide with runtime random UID/userns mapping on some platforms |
| Existing `/home/app` with narrow mode | Gives libraries a reviewed cache location | Never copy `.ssh`, `.docker`, or credentials into home |
| Code in `/opt/app`, root-owned | App needs no code-modification rights | Ensure parent directory is un-writable by app |
| State in `/var/lib/myapp`, app-owned | Enables scoped writes | If runtime mounts a volume over that path, **the volume's owner wins** |
| `USER 10001:10001` near end for runtime | Prevents final image defaulting to root | Admission must still block runtime overrides / Pod `runAsUser: 0` |

### 8.3. When Should You Avoid Hardcoding User Accounts in Images?

Some distroless images or **random-UID** platforms do not require traditional `/etc/passwd` entries. Numeric `USER` still runs, though libraries needing username/home lookups must be checked. Platforms assigning randomized runtime UIDs for tenant isolation may break if an image restricts `/data` exclusively to UID 10001.

Compatible designs rely on **appropriate group permissions, runtime volume ownership, avoiding hard-coded UID assumptions**, and testing under target-assigned UIDs. Never respond by running `chmod 777` on all directories: clarify the security policy and exactly which data must be writable.

## 9. How Image File Permissions Change When Volumes Are Mounted

### 9.1. Bind Mounts or Volumes Can Mask Image Contents

When runtime mounts a volume at `/var/lib/myapp`, **the filesystem visible at that path is determined by the mount**, not simply the owner/mode of the directory baked into the image. With bind mounts, host file owners/ACLs/LSMs and ID mappings dominate. With Docker-managed volumes, first-time data initialization behavior varies by driver and config; test rather than assuming image `chown` always wins.

```mermaid
flowchart LR
    IMG[Image: /data owner 10001, mode 0750] --> CONT[Container filesystem]
    VOL[Runtime volume: own owner/mode/ACL] -->|mounts over /data| CONT
    CONT --> PROC[Process runs with actual UID/GID]
    PROC --> CHECK[DAC + ACL + LSM + namespace mapping]
    CHECK --> RESULT[Read/write success or EPERM/EACCES/EROFS]
```

**Example:** Dockerfile creates `/data` owned by 10001 mode `0750`; Kubernetes mounts a PVC at `/data` whose files belong to UID 0 mode `0700`. A `runAsUser: 10001` process may fail reads/writes. Never try fixing this by editing and rebuilding the Dockerfile while the volume **masks that path**. Inspect the driver, `fsGroup` support, node ACLs, storage ownership, and migration plan.

### 9.2. Managed Volumes and Bind Mounts Are Not Equivalent

| Filesystem / Mount Type | Primary Permission Authority | What to Test |
| --- | --- | --- |
| Unmasked image layer | Image file owner/mode and runtime rootfs policy | App UID reads/executes code, cannot edit code |
| Docker named volume | Volume metadata and Docker volume driver behavior | First init, volume reuse, user mapping, backup/restore |
| Host bind mount | Host UID/GID/ACL/LSM, mount flags, user namespaces | Permissions, data protection, blocking app edits to host configs |
| Kubernetes `emptyDir` | Kubelet-provisioned volume, Pod securityContext, driver behavior | Owner/group/mode, temp cleanup, `sizeLimit`, cgroup/disk pressure |
| Kubernetes PVC/CSI volume | Filesystem/CSI plugin, ownership policy, access modes, ID mapping | `fsGroup` support, multi-node/ReadWriteMany, migration/restore |
| ConfigMap/Secret/projected volume | Kubelet projection and mode policy, typically read-only | Readable by intended UID/group, secrets stay scoped |
| Tmpfs | Mount mode, size/quota, owner, mount options | App writes cleanly, avoids exhausting memory, `noexec` if compatible |

### 9.3. Is `VOLUME` in a Dockerfile Suitable?

The `VOLUME` instruction declares an expected runtime mount point, yet **does not replace orchestration provisioning volumes with proper permissions, quotas, backups, and retention**. In Docker, anonymous volumes may be auto-created depending on run flags, causing surprises when data roots or mount contents diverge from the image. Across multi-platform pipelines, it is often cleaner to **document writable paths** and let deployment configure volumes rather than hardcoding `VOLUME` needlessly.

Never rely on `VOLUME /data` to assume data is persistent/backed up, or that volume ownership will always match the Dockerfile's `chown` UID. Test container recreation, restarts, upgrades, migrations, and restores.

### 9.4. `/tmp`, `/run`, Caches, and Logs Under a Read-Only Root Filesystem

When running `--read-only` or `readOnlyRootFilesystem: true`, apps may still require writable runtime directories. Libraries create temp files, Unix sockets, PID files, JIT caches, TLS session state, or heap dumps. Classify every path by **purpose and lifespan**:

- **Ephemeral:** `/tmp` or `/run` mounted as size-limited tmpfs/`emptyDir`, appropriately secured, discarded when Pod/container stops.
- **Persistent:** business data on PVCs/managed volumes with backups, encryption, ownership, and quotas.
- **Observability:** stream logs to stdout/stderr where possible instead of opening writable `/var/log` just for log collectors.
- **Sensitive:** avoid writing unencrypted secrets to caches/temps if avoidable; use secret managers and short lifetimes.

**Read-only rootfs is not a read-only workload**: writable mounted volumes remain writable. Run negative tests ("cannot write `/opt/app/server`") and positive tests ("can write `/tmp`") independently.

### 9.5. When Multiple Processes Must Access One Volume

In a multi-container Pod with app, sidecar, or init containers, each container can run its own UID/GID. Sharing volumes requires tightly scoped **group access/ACLs**: use Pod-level `fsGroup` where storage supports it, matching primary/supplemental groups, and appropriate `umask`. Still, `fsGroup` does not behave identically across all filesystems/CSI drivers and does not guarantee cross-tenant isolation.

Never force all processes onto UID 0 or `chmod 777` for convenience. If two containers do not both need write access, use separate volumes or mount one side read-only.

## 10. Applying to Kubernetes: `securityContext` Cannot Fix a Misdesigned Image

### 10.1. Privileges at Image, Pod, and Container Levels

Kubernetes allows `securityContext` at **Pod** and **container** levels. Fields like `runAsUser`, `runAsGroup`, `runAsNonRoot`, `fsGroup`, seccomp, and `readOnlyRootFilesystem` serve distinct roles. Proper runtime settings restrict process power, yet **do not fix ownership baked into binaries/configs** or mounted volumes.

| Field | Role | What It Does Not Guarantee |
| --- | --- | --- |
| Image `USER 10001:10001` | Default UID/GID when launching image | Cannot prevent Pod/container overrides or rootful daemon clients choosing another user |
| `securityContext.runAsNonRoot: true` | Requires container processes not to run as root per runtime/admission checks | Does not fix image permissions; named users without numeric UIDs may still need explicit UIDs |
| `runAsUser` / `runAsGroup` | Sets process UID and primary GID at runtime | Does not automatically `chown` image/volume files |
| `fsGroup` | Configures group access and volume ownership mechanics per Kubernetes/runtime | Not a universal `chmod/chown` across all volume/CSI/host backends |
| `fsGroupChangePolicy` | Controls ownership-change behavior on supported volume mounts | Does not apply to every volume backend or alter image layers |
| `readOnlyRootFilesystem: true` | Makes container root filesystem read-only | Does not block writes into writable tmpfs/`emptyDir`/PVC mounts |
| `allowPrivilegeEscalation: false` | Blocks certain privilege-escalation paths | Does not tighten file owners/mounts/credentials; check interactions with privileged/capabilities |
| `capabilities.drop: [ALL]` | Strips default Linux capabilities from container per runtime | Does not prevent non-root UIDs from reading/writing accessible host files |
| `seccompProfile: RuntimeDefault` | Applies runtime's default syscall filter | Does not replace DAC/ACL, code integrity, RBAC, or secrets policies |

**Note on Pod Security Standards:** `Restricted` mandates non-root, seccomp, no privilege escalation, and dropped capabilities per Kubernetes version, yet **does not by default require `readOnlyRootFilesystem: true` or verify safe `WORKDIR`/image file permissions**. Add image policies/CI checks and runtime tests.

### 10.2. Example Deployment Manifest Following Least-Privilege Baseline

Suppose `catalog-api` from the Go example needs only port 8080 and temporary files in `/tmp`; it needs no Kubernetes API token, host mounts, or devices. Reference Deployment:

```yaml
# ILLUSTRATIVE manifest; pin a real digest and tune probes to the app.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: security-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      automountServiceAccountToken: false
      hostPID: false
      hostIPC: false
      hostNetwork: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 65532
        runAsGroup: 65532
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.com/catalog/api@sha256:REPLACE_WITH_VALID_DIGEST
          workingDir: /opt/app
          ports:
            - containerPort: 8080
              name: http
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
          volumeMounts:
            - name: scratch
              mountPath: /tmp
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: 32Mi
```

**Limitations explained:** `REPLACE_WITH_VALID_DIGEST` is not a valid digest; `security-lab` must exist with appropriate namespace policies; Services, probes, logging, traffic policies, and pull credentials are needed per architecture. `emptyDir.sizeLimit` **does not act identically as a hard quota across every backing medium/cluster**; monitor node ephemeral storage and verify enforcement. This volume holds no durable state.

If an app needs a PVC at `/var/lib/myapp`, **inspect real PVC file owners/permissions** and add `fsGroup` only where volume/CSI supports it and semantics fit. Never set `fsGroup: 65532` assuming every PVC becomes writable; never default to root init containers running `chown -R` on production volumes.

### 10.3. Data Volume and `fsGroup` Example

Suppose another Pod has app UID/GID 10001 and must write to `/data`:

```yaml
# REFERENCE excerpt of Pod spec; not a complete manifest.
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    fsGroupChangePolicy: OnRootMismatch
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: writer
      image: registry.example.com/writer/app@sha256:REPLACE_WITH_VALID_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: data
          mountPath: /data
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: approved-data-pvc
```

`fsGroup` does not alter the process UID; it supports group-based access and volume ownership behaviors. For CSI drivers using delegated `fsGroup` or specialized volume types, behavior differs and `fsGroupChangePolicy` may not apply as expected. **Verify directly on the PVC using test data and watch mount latency on large volumes.**

### 10.4. Platform-Assigned Random UIDs

Some platforms enforce non-fixed UIDs or assign per-namespace UID ranges. Images must avoid assuming `USER 10001` guarantees `/data` will be owned by 10001 at runtime. Two requirements must balance:

- **The app must tolerate UIDs outside build config** when platform policies mandate it, with proper home/cache/volume permissions and zero reliance on writing code directories.
- **Never widen permissions globally** just so any UID can write everywhere: isolate writable paths, use group/ACL/managed volume provisioners, and test on target platforms.

Never attempt solving this by setting `USER root` in the image hoping admission overrides it; that breaks on other clusters or widens privileges unexpectedly. Publish an explicit **runtime UID/group compatibility contract** for the image and test across target platforms.

### 10.5. `runAsNonRoot` and Named `USER` Images

When an image declares `USER app` without an explicit numeric UID, some runtime/Kubernetes non-root verifiers cannot determine whether `app` is non-zero; the Pod may be rejected by policy. Setting `runAsUser` explicitly defines the runtime UID when compatible with the image and filesystem. **Never bypass by setting `runAsNonRoot: false`**; fix image metadata or UID policies intentionally.

### 10.6. Multi-Container Pods and Init Containers

A Pod may contain **init containers, sidecars, and main containers**, each with its own image user/workingDir. If an init container runs as root to `chown` volumes, review the UID/capabilities/host volume risks of that **init container**—never overlook it just because the main app runs non-root. Audit log-agent sidecars, proxies, and batch workers as well, even when `runAsNonRoot` is set at Pod level.

Restrict init container privileges strictly; prefer volume provisioning/CSI over bulk ownership rewrites. `fsGroup`/group access helps, yet **test real behavior** when init and main containers share read/write access. If a sidecar only reads logs, prefer stdout/stderr or narrow read-only mounts rather than sharing whole writable filesystems.

## 11. Build Context, Layer Hygiene, and Untrusted File Metadata Risks

### 11.1. `COPY . .` Can Leak Unwanted Files into Images

`COPY . .` is convenient yet can pull **runtime-unneeded artifacts** into images: `.git`, `.env`, dependency caches, SSH keys, local configs, test fixtures with real data, or debug scripts. Even under a non-root runtime user, readable copied files remain exposed to an RCE actor. Once a secret enters a build layer, deleting it later does not guarantee purging traces from layer history/caches/stored artifacts.

Controls:

1. Use repository-managed `.dockerignore` and **explicit path-allowlisted `COPY`** in relevant stages.
2. Separate build-time secrets via proper secret mounts (e.g., BuildKit secrets) instead of `ARG`, `ENV`, or `COPY`ing key files.
3. Copy only built outputs from trusted build stages to the final stage; omit compilers, package caches, and unneeded debug tools.
4. Inspect final image file metadata by path: owner, mode, execute bits, special bits, symlinks, hardlinks, and xattrs as appropriate.
5. Bind image digests to scan/SBOM/provenance results, reviewing on dependency/base/context changes.

`.dockerignore` should exclude `.git`, local secrets, caches, and test outputs based on the pipeline's source tree. Since this lesson writes Markdown only, **do not create a real `.dockerignore` file**. Reference contents:

```dockerignore
.git
.env
.env.*
**/.ssh
**/.docker
**/__pycache__
**/.pytest_cache
node_modules
*.pem
*.key
```

This template is **not one-size-fits-all**: some `.pem` files may be legitimate public CA certificates, while secrets may use other extensions. Moreover, `.dockerignore` does not replace secret scanning, CI credential scoping, or explicit `COPY` review.

### 11.2. Symlinks and Archive Metadata Are Not Harmless Data

An image symlink can redirect app reads/writes to unexpected paths **inside the container filesystem or mounts**. If a writable directory holds an attacker-controlled symlink, fixed-path writes by the app can hit another file accessible to the process, depending on open flags and filesystem semantics. This involves **application path handling and DAC**, not just `USER`.

For archives extracted at build or runtime, check path traversal, unexpected symlinks/hardlinks, and permission bits. Use maintained extraction tools, inspect extracted trees, and avoid granting unnecessary execute/setuid bits. Never assume `COPY --chown` on a directory neutralizes dangerous paths or capabilities inside it.

### 11.3. Binaries/Scripts with `setuid` or File Capabilities

Minimal images trim the number of binaries carrying special bits. An unneeded setuid/setgid executable or file capability can create escalation vectors in permissive configs; impact depends on `no_new_privs`, user namespaces, runtime capabilities, LSMs, and mount options. Remove unused ones from final images rather than relying solely on non-root `USER`.

Never let startup scripts call `sudo`, `su`, or root-only utilities unnecessarily: it breaks under dropped privileges or pressures operators to relax privileges just to start. Sound architecture handles **all build/host-privileged steps before runtime starts**, or delegates to a separately authorized service.

### 11.4. Signed Images Can Still Violate Least Privilege

Signatures/provenance confirm artifacts and origins under trust policy; they **do not confirm `USER`, `WORKDIR`, file modes, or writable mounts are safe**. Run both provenance checks and runtime permission checks. If a release switches `WORKDIR` to `/` or `USER` to UID 0, trigger a CI/release policy gate failure even if built and signed by a trusted system.

## 12. Image Verification: Metadata, Process Identity, and Effective Filesystem Rights

### 12.1. Three Evidence Groups That Do Not Replace Each Other

| Evidence Group | What to Measure | What Can Be Concluded | What Cannot Be Assumed |
| --- | --- | --- | --- |
| **Static / image config** | `Config.User`, `Config.WorkingDir`, entrypoint, digest, layer file owners/modes | Image declares default user/workdir and build-time filesystem layout | Runtime keeps default or volume owners match image |
| **Runtime process** | UID, primary GID, supplementary groups, capabilities, process cwd | Actual identity the process runs under at check time | Whole filesystem lacks out-of-scope writable paths |
| **Filesystem positive/negative** | Code reads/executes, `/tmp`/`/data` writes succeed, code/config/host writes denied | Specific boundaries **actually tested** for that workload/mount | Every rare path is safe or zero kernel bugs exist |

A pipeline passes only when **tests covering all stated requirements ran**, recording image digest, runtime/kernel/node pool, expected, and observed. Metadata `USER 10001` or `WORKDIR /opt/app` **is not proof files/volumes have right permissions**.

### 12.2. Inspecting Image Metadata Without Running Containers

Commands for an authorized Docker daemon/build pipeline:

```bash
# Replace python-app:lab with an image ref built from an approved source.
docker image inspect python-app:lab \
  --format 'User={{.Config.User}} Workdir={{.Config.WorkingDir}}'

# Inspect entrypoint and command to see what process starts.
docker image inspect python-app:lab \
  --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}'

# Inspect image ID/digests reported by daemon/registry.
docker image inspect python-app:lab \
  --format 'ImageID={{.Id}} RepoDigests={{json .RepoDigests}}'
```

If `Config.User` is **empty**, the image may default to root under OCI/runtime behavior or rely on unreviewed base defaults; **never treat empty as safe non-root**. If `Config.User` is a name like `app`, verify the user DB and effective UID rather than trusting the name. Inspect the **final image** after all stages and `FROM`s, not just the top of the Dockerfile.

### 12.3. Checking UID/GID Without `id` in a Python Image

In the sample Python image containing an interpreter, run a **read-only** check of process info and permissions:

```bash
# Run only in authorized lab environments.
docker run --rm --entrypoint python python-app:lab -c \
  'import os,stat; print("uid=",os.getuid(),"gid=",os.getgid(),"groups=",os.getgroups()); print("cwd=",os.getcwd()); print("code_mode=",oct(stat.S_IMODE(os.stat("/opt/app").st_mode)))'
```

This requires neither root nor a shell and **does not override `--user`**, revealing the image's real default user under the active runtime. When orchestration adds `securityContext`, verify the **actual Pod/container**, since local Docker runs do not mirror Kubernetes setups completely. For distroless Go lacking Python, never add an interpreter just for this check in production; use CI layer inspection or approved test harnesses.

### 12.4. Positive Test: Approved Scratch Space Works

```bash
# Only on approved LAB Python image, with read-only rootfs.
# /tmp mounted separately with bounded size to verify valid writes.
docker run --rm --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=32m \
  --entrypoint python python-app:lab -c \
  'from pathlib import Path; p=Path("/tmp/permission-smoke-test"); p.write_text("ok"); assert p.read_text()=="ok"; print("PASS: writable scratch")'
```

**Expected outcome:** Passes when `/tmp` is writable by the process UID/GID, rootfs is read-only, and no other control blocks it. Such a test **does not prove** the app can write to a real PVC or that quotas enforce identically on every node; test those separately. Add tests for `/var/lib/myapp` when mounted in the target environment.

### 12.5. Negative Test: App Cannot Modify Code in `/opt/app`

```bash
# INTENTIONAL UNAUTHORIZED-WRITE TEST — run only on authorized LAB images.
# Expect non-zero exit code since immutable code dir must block writes.
docker run --rm --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=32m \
  --entrypoint python python-app:lab -c \
  'from pathlib import Path; Path("/opt/app/unauthorized-change").write_text("must-fail")'
```

**Interpreting evidence level:** Under `--read-only`, this fails with `Read-only file system` (`EROFS`) even if directory permissions are wide open. Thus the test above **proves only that `readonly-rootfs` blocked writes**, not that image DAC modes/owners are right. To test **image DAC** independently, run the equivalent test in a **lab container without read-only rootfs**, using a dummy file and default UID, expecting `EACCES`/`Permission denied` if `/opt/app` is un-writable. Never pass both controls from one test.

**Never run negative tests against production volumes or host bind mounts holding real data.** To prove code immutability, also verify **creating/deleting/renaming entries in the containing directory** fails, not just `chmod` on the file.

### 12.6. Checking File Modes/Owners Needs a Trusted Observer

`docker image inspect` prints image config yet **does not list per-file owners/modes**. Options:

- Use a test image containing inspection tools (`stat`, Python `os.stat`) while keeping the identical filesystem artifact under test.
- Use an approved **CI image filesystem analyzer**/OCI layer inspector, accounting for merged filesystem semantics.
- Use a platform test harness or narrow ephemeral debug workflow; never mount a rootful Docker socket into apps just to read file metadata.

Example metadata check on the Python sample image:

```bash
docker run --rm --entrypoint python python-app:lab -c \
  'import os,stat; paths=("/opt/app","/var/lib/myapp","/home/app"); [(lambda s,p: print(p,"uid",s.st_uid,"gid",s.st_gid,"mode",oct(stat.S_IMODE(s.st_mode))))(os.stat(p),p) for p in paths]'
```

This read-only command observes the **live container filesystem**. If runtime mounts mask a path, output reflects the mount rather than necessarily image layer metadata. Combine static artifact inspection with runtime tests for high-stakes ownership decisions.

### 12.7. Inspecting in Kubernetes

```bash
# Read-only commands; substitute authorized resource names.
kubectl -n security-lab get deployment catalog-api -o yaml
kubectl -n security-lab get pod <pod-name> -o yaml
kubectl -n security-lab describe pod <pod-name>
kubectl -n security-lab get events --sort-by=.lastTimestamp
```

Verify `image`, `securityContext.runAsUser`, `runAsGroup`, `runAsNonRoot`, `readOnlyRootFilesystem`, `volumeMounts`, Pod-level `fsGroup`, and process/volume states. Deployment templates reflect **intended** state; inspect actual Pods post-admission/mutation/rollout. Where AppArmor/SELinux/CSI modify access, correlate runtime logs and permission tests with node/volume drivers.

**Never assume `kubectl exec -- sh` always works**: distroless lacks shells, policies can block exec, and app binaries offer few utilities. Reliable systems use formal test hooks and observability rather than forcing shells/debug tools into production images.

## 13. Diagnosing `Permission denied` and Startup Failures After Privilege Reduction

### 13.1. Triage by Operation Type, Not by Tool Name

Before changing anything, collect **exact path, operation, UID/GID, filesystem type/mount, errno or log, image digest, Pod/container spec, and recent changes**. Then isolate the failing boundary:

```mermaid
flowchart TD
    E[App file/startup error] --> OP{Which operation is running?}
    OP -->|Read/execute code| A[Check file + parent dirs + binary interpreter]
    OP -->|Create/write/rename/delete| B[Check dir w+x, owner, ACL, volume]
    OP -->|Open socket/temp/cache| C[Check HOME, WORKDIR, /tmp, /run]
    A --> R{Do mounts/namespaces/LSM/caps interfere?}
    B --> R
    C --> R
    R --> V[Compare image permissions with runtime volumes]
    V --> T[Small lab test, minimal fix]
    T --> P[Positive + negative tests and canary]
```

### 13.2. Symptom Matrix and Safe Remediations

| Symptom | **Possible** Cause | How to Distinguish | Fix at the Right Layer |
| --- | --- | --- | --- |
| `EACCES`/`Permission denied` reading config | File/parent dir lacks `r`/`x`, ACL, or LSM denial | `stat` file and all parent dirs, UID/GID/groups, audits | Grant read/traverse to intended identity; never `chmod 777` |
| Cannot execute binary | Missing `x` on file/parent, `noexec` mount, wrong interpreter/linker, or LSM | File mode, mount flags, binary format/deps, runtime logs | Fix mode/path/artifact; never switch app to root |
| `EROFS` writing cache | Read-only root filesystem | Check `readOnlyRootFilesystem`/mounts and write path | Move cache to approved tmpfs/volume |
| `EACCES` writing `/data` | Volume mount masks image dir; owner/`fsGroup` incompatible | Inspect PVC/CSI/host ACLs, actual UID map | Provision volume/ACL/group cleanly, back up, and test |
| Can write file yet cannot delete/rename | Directory permissions/sticky bit/ACL/LSM differ from file bits | Test each operation, directory owner, sticky bit | Grant exact `w+x`/ownership on directory; avoid whole tree |
| Runs locally yet fails on Kubernetes | Pod overrides UID, CSI volume, SELinux, PSA, or read-only rootfs differs | Compare effective PodSpec vs. Docker config; node/CSI events | Fix policy/volume compatibility per environment |
| Works as UID 0 yet fails non-root | Code assumes root-owned paths, low port, inaccessible config/home | Trace file paths, check real UID/GID | Separate writable paths, switch ports/ingress, grant narrow permissions |
| Adding `USER app` breaks image build | Subsequent `RUN` installs packages/writes root dirs | Check Dockerfile stage directives, build logs | Move build dependencies before `USER`, or use multi-stage |
| `COPY --chown=app:app` fails in final image | Minimal image cannot resolve user/group names | `/etc/passwd`/`/etc/group`, builder error | Use standardized numeric IDs or supply matching user DB |
| `No such file or directory` when binary exists | Missing dynamic loader/shared library, wrong arch/shebang, or path | File/ELF metadata, build stage, runtime image | Build matching runtime dependencies; don't blame `USER` prematurely |
| App cannot write in `$HOME` | Wrong/missing/un-writable HOME, library writes cache there | `HOME`, user DB, path/ACL, logs | Dedicated home/cache or explicit path configuration |
| Odd numeric owner on host files | Rootless/user namespace ID mapping | `uid_map`/`gid_map`, host file owner, storage driver | Interpret mapping; never `chown -R` live data blindly |
| Some Pod containers cannot write shared volume | Different UID/GID, supplemental groups/`umask`, or CSI fsGroup behavior | `id`, group/ACL, volume logs, per-container tests | Proper group/ACL or separate volumes; review fsGroup support |
| File modes look right yet app cannot read | SELinux/AppArmor, mount flags, encryption/FS policy, or app authz | LSM/audit, mount info, contexts, access test | Fix specific policy; never disable LSM host-wide |

**`Operation not permitted` (`EPERM`) can stem from capabilities/seccomp/LSM or kernel-blocked privileged ops; `Permission denied` (`EACCES`) usually indicates DAC/ACL, yet neither identifies root cause alone.** Never assume switching to `USER root` solves read-only mounts or unsupported storage backends.

### 13.3. Why Not Use a Root Init Container to `chown` Every PVC?

Some setups run a root init container executing `chown -R` before launching the non-root app. While occasionally used in specific scenarios, it carries risks:

- Init containers wield higher privileges than the app, abusable if images/scripts/host mounts lack tight control.
- `chown -R` across large volumes spikes startup latency and I/O, and can touch shared data.
- NFS root-squash, CSI, immutable/projected volumes, user namespaces, or ACLs/LSMs can break it or cause unintended side effects.
- Changing UID mappings during migrations can lock out legacy data.

Prefer **provisioning right ownership at storage level**, group/ACL policies, and CSI/`fsGroup` where supported and tested. If an exceptional high-privilege init container is genuinely required, document owner/approval, volume scope, image trust, expiry, testing, and replacement plan; never make a root init container with `hostPath` the system default.

## 14. Turning Image Design into Security Requirements and CI Gates

### 14.1. Measurable Requirements for Production Images

| ID | Requirement | Static Check | Runtime / Negative Test |
| --- | --- | --- | --- |
| `IMG-USER-01` | Final image has a clear, environment-compatible **non-zero** default user | `Config.User` and final Dockerfile stage; UID/GID policy | Process UID/GID match; UID 0 deployment rejected by admission |
| `IMG-WD-01` | Final image has an **explicit, absolute** `WORKDIR` independent of implicit base | `Config.WorkingDir` and path inventory | App starts in expected cwd and never writes code dir |
| `IMG-FS-01` | Code/binaries/static configs are un-writable by the app | File owners/modes, parent dirs, ACL/xattr/symlink review | Negative test cannot create/edit/rename/replace code or configs |
| `IMG-DATA-01` | Only approved writable paths allow app writes | Runtime path inventory and volume specs | Positive test writes/reads cache/data/temp cleanly; backup/restore verified |
| `IMG-LAYER-01` | Final image contains zero secrets, debug tools, or unneeded setuid files | Build context allowlist, secret scan, filesystem inventory | App cannot see out-of-scope credentials; image layers verified |
| `IMG-PRIV-01` | Runtime enforces non-root and limits capabilities/privilege escalation | Pod/container `securityContext` and admission policies | Out-of-policy Pods denied; compliant containers run |
| `IMG-STORAGE-01` | Volume owners/groups/mount flags valid on production drivers | PVC/CSI/host volume inventory, ownership plan | File permission/restore tests pass on real volumes or staging equivalents |
| `IMG-SUPPLY-01` | Artifacts have trusted origins and digest-bound SBOM/scans/provenance | Release evidence and registry policy | Images outside allowlist or mismatched digests blocked |
| `IMG-MON-01` | User/permission/runtime mount changes have telemetry and owners | CI reports, audit pipeline, inventory | Drift alerts tested and root causes investigated accurately |

**Acceptance condition:** every ID requires **environment, image digest, policy revision, expected/observed, owner, and evidence**. Never mark `IMG-FS-01` PASS just because `docker image inspect` prints `USER 10001`; verify actual file owners/modes and write/rename denials.

### 14.2. Intentional CI Metadata Gate

For an application mandating `10001:10001` and `/opt/app` in the final image, CI can check **exact values** rather than just grepping `USER` in the Dockerfile:

```bash
# Illustrative shell test on an authorized CI runner post-build.
IMAGE=python-app:lab

actual_user="$(docker image inspect "$IMAGE" --format '{{.Config.User}}')"
actual_workdir="$(docker image inspect "$IMAGE" --format '{{.Config.WorkingDir}}')"

if [ "$actual_user" != '10001:10001' ]; then
  echo 'FAIL: unexpected final image user' >&2
  exit 1
fi

if [ "$actual_workdir" != '/opt/app' ]; then
  echo 'FAIL: unexpected final image workdir' >&2
  exit 1
fi

echo 'PASS: declared final image user and workdir'
```

**Gate limits:** suitable only for services with fixed UID/GID contracts; cannot hardcode against random-UID platforms or valid images using another UID. It **does not inspect per-file owners/modes**, volume semantics, secret exposure, or runtime override rights; pair with FS/policy analyzers and functional/negative tests.

### 14.3. Gate Layers in the Pipeline

```mermaid
flowchart TD
    SRC[Source + Dockerfile + build context] --> REVIEW[Review USER/WORKDIR/COPY/permissions]
    REVIEW --> BUILD[Build multi-stage image]
    BUILD --> STATIC[Inspect final Config + file metadata]
    STATIC --> SUPPLY[Scan/SBOM/provenance + secret leak checks]
    SUPPLY --> FUNC[Functional tests under default UID]
    FUNC --> NEG[Negative tests: code/config deny, secret scope]
    NEG --> STAGE[Staging with volumes + admission/runtime policy]
    STAGE --> CANARY[Canary + monitoring + rollback]
    CANARY --> RELEASE[Pin digest and approve release]
```

Exact ordering around signing/pushing depends on your pipeline; what matters is deploying **the exact digest that passed all gates**. If a team patches `USER` via Pod overrides after failing static image gates, treat that as **artifact-to-deployment drift** needing review rather than bypassing image design.

### 14.4. Positive/Negative Test Matrix

| Scenario | Positive Test | Negative Test | Evidence to Retain |
| --- | --- | --- | --- |
| **Default user** | App runs under expected non-zero UID/GID | Pod requesting UID 0 rejected by target namespace policy | Image config, actual PodSpec, runtime UID |
| **Immutable code** | App reads/runs binary and imports modules normally | App user cannot create/edit/rename files in `/opt/app` | File owners/modes, test stderr/errno, rootfs mount state |
| **Configuration** | Reads allowed non-secret configs | Cannot modify static configs; cannot read out-of-scope secrets | Config/secret volume permissions, access tests |
| **Temp/cache** | Writes `/tmp` and approved caches | Cannot write `/`, `/etc`, or code dir violating policy | Mount table, positive/negative results |
| **Volume state** | Reads/writes data volume and survives recreate | Cannot alter host files outside volume; cross-app writes denied | CSI/volume owner, UID map, backup/restore tests |
| **Shared group** | Main app and sidecar read authorized data slices | Out-of-group processes cannot read/write volume | Effective GIDs/groups, ACL/umask, test harness |
| **Multi-stage** | Final image boots with full runtime dependencies | Final image lacks builder secrets/compilers outside policy | Filesystem inventory, image digest, SBOM |
| **Runtime policy** | PSS/admission-compliant Pod is admitted | `privileged` or unsafe Pod override rejected with right reason | Policy revision, server admission output, audit |

Every negative test requires a **control check**: the target file/path genuinely exists, the user succeeds in its permitted directory, and denial comes from **the exact expected control layer**. A container failing to start due to a missing image or wrong architecture **is not** evidence that Docker/Kubernetes enforced a permission boundary.

### 14.5. Negative Admission Test Against a Restricted Namespace

In a lab namespace enforcing Pod Security Admission `enforce: restricted`, learners can submit a Pod declaring **UID 0** to confirm policy denies root requests when other fields are compliant:

```yaml
# root-user-negative-test.yaml — use only in an authorized LAB namespace.
apiVersion: v1
kind: Pod
metadata:
  name: root-user-negative-test
  namespace: security-lab
spec:
  securityContext:
    runAsUser: 0                 # INTENTIONAL VIOLATION
    runAsNonRoot: false          # INTENTIONAL VIOLATION
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: test
      image: registry.example.com/security-lab/test@sha256:REPLACE_WITH_VALID_DIGEST
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

```bash
kubectl apply --dry-run=server -f root-user-negative-test.yaml
```

**Expected outcome:** If PSS Restricted is enforced for the cluster version without exemptions, the Pod is rejected **for violating non-root requirements**. Because this manifest intentionally sets two root-related fields (`runAsUser: 0` and `runAsNonRoot: false`), the rejection message may cite both; this is not an isolated single-field test. If denied due to RBAC, missing namespace, or image policy, the result **does not prove** Restricted blocked UID 0. If dry-run succeeds, check admission/namespace labels/exemptions before concluding.

Server-side dry-run **neither runs the image nor mounts volumes**, so it never replaces node-level image ownership/permission tests. A Deployment might save at the API server while controller-spawned Pods get rejected at admission; monitor Pod events and rollouts.

### 14.6. Sample Evidence Record

```yaml
# Test verification governance template — NOT a Kubernetes resource.
verification_id: IMG-PERMS-EXAMPLE-01
service: catalog-api
environment: staging-lab
image_digest: sha256:REPLACE_WITH_RELEASE_DIGEST
image_user: "65532:65532"
image_workdir: /opt/app
runtime_user: NOT_OBSERVED
runtime_groups: NOT_OBSERVED
rootfs_readonly: EXPECTED_TRUE
expected_writable_paths:
  - /tmp
expected_immutable_paths:
  - /opt/app
  - /opt/app/catalog-api
tests:
  - id: IMG-USER-01
    expected: PASS
    observed: NOT_RUN
  - id: IMG-FS-01
    expected: DENIED_FOR_APP_WRITE
    observed: NOT_RUN
  - id: IMG-DATA-01
    expected: SCRATCH_WRITE_SUCCESS
    observed: NOT_RUN
  - id: IMG-PRIV-01
    expected: ADMISSION_DENIES_UID0
    observed: NOT_RUN
decision: INCONCLUSIVE
owner: platform-security
evidence_reference: REPLACE_WITH_SECURE_REPORT
```

Never change `NOT_RUN` to `PASS` without executing tests. Records must include timestamp, node/runtime/CRI, admission/volume policies, image digests, and source revision for repeatability. Never store secrets, private keys, or customer data in test logs.

## 15. Capstone Practice: Fixing the `invoice-api` Image Design

### 15.1. Hypothetical Scenario

A team deploys Python-based `invoice-api`. It handles requests to generate PDF invoices, reads non-secret configs, queries a database, and writes export files to a PVC. Images build in CI, scan for vulnerabilities, generate SBOMs, and push to a private registry. The Kubernetes namespace enforces non-root/least-privilege policies.

The legacy Dockerfile looks like:

```dockerfile
# ANTI-PATTERN ILLUSTRATION — do not release.
FROM python:3.13-slim
WORKDIR /app
COPY . .
RUN mkdir -p /data && chmod -R 777 /app /data
EXPOSE 8080
CMD ["python", "app.py"]
```

Initial staging observations **not yet fully verified**:

| Code | Observation or Reported Information | What Must Be Checked |
| --- | --- | --- |
| `F1` | Image declares no `USER` | Which UID does the final base default to? Does Pod override? What is real runtime UID? |
| `F2` | `/app` has wide writable modes | Are binaries/scripts and parent dirs actually writable by app/actors? |
| `F3` | CI runs `COPY . .` | Did `.env`, keys, test fixtures, caches, or `.git` enter image layers? |
| `F4` | `/data` created mode 777 in image | Does the PVC mount mask it? What is real CSI volume owner/group? |
| `F5` | Setting `runAsUser: 10001` causes upload `Permission denied` | Is failure at `/data`, `/tmp`, `/app`, config, or volume ACL/LSM? |
| `F6` | Someone proposes `privileged: true` or switching back to root | Is there any functional need for kernel/host privileges? |
| `F7` | PDF library writes temp files | Does it write to `$HOME`, `WORKDIR`, `/tmp`, or a custom path? |
| `F8` | Cleanup worker deletes old PDFs | Do UID/group/ACL on old files and sticky bits allow it? |
| `F9` | A sidecar reads exports to sync storage | Should they share a UID, share a group, use a read-only mount, or talk via API? |

**Requirements:** harden security while keeping exports working, never editing production files or enabling `privileged` just to turn tests green. Distinguish confirmed/assumed/unknown facts; evaluate in an authorized lab/staging environment.

### 15.2. Learner Tasks

1. Write a **threat model**: API RCE actor, process T0 privileges, ability to edit `/app`, read secrets, write PVCs, and interact with kernel/host via mounts. List unknowns.
2. Identify at least **five flaws or gaps** in the legacy Dockerfile; never propose `chmod 777` or `chown -R /` as fixes.
3. Design a final image with absolute `WORKDIR`, non-zero `USER`, read-only source, and isolated writable paths; explain keeping code `root:root` vs. app-owned.
4. Propose `.dockerignore`/`COPY` allowlists and multi-stage where appropriate, keeping `.env`/registry tokens and unneeded build tools out of final images.
5. Define a **runtime UID/GID contract** showing how Kubernetes `runAsNonRoot`, `runAsUser`, `runAsGroup`, `fsGroup`, read-only rootfs, seccomp, and volumes work together. If CSI lacks `fsGroup` support, specify controlled volume preparation.
6. List every app operation: reading config, importing Python code, creating temp PDFs, writing exports, renaming files, cleanup, sidecar reads, graceful shutdown, and backup/restore.
7. Propose **positive tests** for API, `/tmp` writes, PVC read/write, and scoped sidecar reads; **negative tests** for code edits, out-of-scope secret reads, and host path writes.
8. Design CI gates checking final `Config.User`/`WorkingDir`, file metadata, dependency scans/SBOMs, secrets-in-layers, image digests, and admission policies.
9. Plan canarying and rollback covering PDF data, new file permissions, monitoring, and verifying migrations don't break legacy files.
10. Write a short playbook for when a production image unexpectedly flips its default UID to 0 or makes code directories writable.

### 15.3. Reference Error–Cause–Decision Matrix

| Issue | Why Wrong / Insufficient | Remediation and Test |
| --- | --- | --- |
| Missing `USER` | Process may inherit base image's root default | Set non-zero UID/GID; verify final image config and runtime process |
| `WORKDIR /app` | Sets cwd only; does not establish safe ownership/permissions | Separate `/opt/app` code, `/tmp` scratch, `/data` persistent; verify paths |
| `chmod -R 777 /app` | Leaves code/entry directories unnecessarily writable | Root-own code/configs, read/exec modes; negative create/rename/write tests |
| `chmod -R 777 /data` | Opens access to every UID within the filesystem boundary | Provision volume groups/ACLs per workload; test cross-user and sidecars |
| `COPY . .` | Can leak secrets/tests/caches/excess artifacts into layers | `COPY` allowlist, `.dockerignore`, secret scanning/layer inspection |
| App writes temp to code dir | Fails under non-root or read-only rootfs due to flawed app design | Redirect temp to tmpfs `/tmp`, configure libraries, bound size |
| PVC un-writable as UID 10001 | Image folder ownership masked by volume | Inspect CSI/`fsGroup`/ACL/UID map, fix provisioning; test with dummy data |
| `privileged: true` proposed | Grants unrelated kernel/device access for a permission bug | Reject unless functionally mandated; fix exact paths/permissions |
| Sidecar reads exports | Both processes do not automatically need delete/write rights | Shared group/read-only mount or service API per data contract |
| Legacy files carry old numeric UID | Migration can break cleanup/backups | Mapping plan, integrity tests, restore drills, safe rollback |

### 15.4. Target Image Filesystem Design After Remediation

```text
PATH                       OWNER          MODE      RUNTIME PURPOSE
/opt/app                   root:root      0755      code directory, read/traverse
/opt/app/myapp             root:root      0755      Python package directory
/opt/app/myapp/*.py        root:root      0644      read-only Python source
/home/app                  10001:10001    0750      home/cache if required
/tmp                       runtime mount  depends   ephemeral scratch (size-limited)
/data                      CSI/volume     depends   persistent export with tested ACL
```

Image-side owners/modes are **design targets**; runtime volume tests establish real values. Never apply this table blindly to modify host files. If a cleanup sidecar must read/delete files, design group/ACL rights and test those exact operations—never use `777` to dodge ownership design.

### 15.5. Acceptance Criteria Matrix

| ID | Expected Outcome | Failure Indicator | Mandatory Evidence |
| --- | --- | --- | --- |
| `A-USER` | Final image has non-root default and Pod never overrides to root | `Config.User` empty/UID0, root Pod, or non-root policy failure | Image inspect, PodSpec, runtime UID/GID |
| `A-CODE` | App imports/runs code cleanly; cannot edit code | Actor test creates/deletes/renames code files as app UID | File/dir metadata, negative write tests |
| `A-TEMP` | PDF rendering uses bounded scratch space | `EROFS`/`EACCES` creating temps or unbounded scratch | App logs, tmpfs/emptyDir spec, positive tests |
| `A-DATA` | PDFs written/read/deleted cleanly across recreates | Incompatible CSI owner/ACL or data loss | PVC permissions, checksums, restore tests |
| `A-SIDECAR` | Sidecar reads/syncs authorized files only per policy | Can edit/delete out of scope or cannot read valid files | Groups/ACLs, mount modes, cross-container tests |
| `A-SUPPLY` | Zero build secrets; approved artifact sources | `.env`, private keys, or unreviewed artifacts in layers | Image scans, SBOM/provenance, secret review |
| `A-RUNTIME` | Read-only rootfs, dropped caps, and admission pass functionally | Pod denied as non-compliant or needs `privileged` | Manifests, events, allow/deny tests |

### 15.6. Gherkin Specification Exercise

```gherkin
Feature: Safe ownership, working directory and runtime user for invoice-api

Scenario: The application works using its intended non-root identity
  Given a reviewed invoice-api image and approved storage volume
  And the image defines an explicit workdir and non-zero default UID/GID
  When the API starts, creates a PDF and stores it in its permitted volume
  Then the API and cleanup functions succeed
  And the effective process UID/GID and mounts match the approved policy

Scenario: The application cannot alter its own code
  Given the container process has only application-level permissions
  When a lab test tries to create or replace a file in the code directory
  Then the operation is denied by the intended filesystem control
  And a separate scratch-directory write test succeeds

Scenario: A volume ownership mismatch is not bypassed by privilege escalation
  Given a lab volume with ownership incompatible with the app user
  When the application attempts its approved write operation
  Then the error is diagnosed using UID/GID, ACL, mount and CSI evidence
  And the remediation changes the volume permission contract
  And the remediation does not enable a privileged container
```

This is a **test specification**, not execution output. Negative permission tests are trustworthy only when confirming **which control denied it**, in which environment, against real files/volumes; never mark PASS if a command failed to run due to a wrong image or missing entrypoint.

### 15.7. Evaluation Rubric

| Criterion | Meets Expectations When |
| --- | --- |
| Accurate model | Distinguishes Dockerfile `USER`, actual UID/GID, host mapping, and rootless engines |
| Ownership/DAC | Understands file/dir `rwx`, parent `x`, groups/ACLs, read-only mounts, and symlink risk |
| WORKDIR | Knows cwd does not create writable state or transfer ownership |
| Multi-stage build | Final image is lean, code un-writable, zero secrets stored in layers |
| Runtime volumes | Knows volumes mask image metadata and verifies CSI/`fsGroup`/owners |
| Testing | Includes positive and negative tests, evidence, expected/observed, exact denial cause |
| Defense in depth | Combines image trust, admission, non-root, seccomp, secrets, and runtime monitoring |
| Operations | Includes canary/rollback, data migration/restore, owners, and permission troubleshooting playbook |

## 16. Monitoring, Drift Detection, and Responding to Permission Changes

### 16.1. Signals to Monitor

| Source | Risk Signal | Response |
| --- | --- | --- |
| Git/CI/Dockerfile diff | `USER` reverted to root, `WORKDIR` removed, `chmod 777` added, `chown -R` on code, unrestricted `COPY . .` | Block gate or trigger security review and extra tests |
| Registry/OCI metadata | Final image config user/workdir deviates from release contract | Verify digest/signer/provenance; halt non-compliant deploys |
| Admission/Kubernetes audit | Pod overrides `runAsUser: 0`, enables `privileged`, adds `hostPath`/socket, alters mounts | Identify actor, approval, scope; roll back if out of policy |
| Runtime process/LSM | Unexpected UID/GID, unexpected filesystem writes, SELinux/AppArmor denials | Classify permission bug vs. suspicious activity; collect evidence |
| Application errors | `EACCES`, `EPERM`, `EROFS`, restarts, readiness failures | Triage by path/operation/volume; never flip to root lightly |
| Storage/CSI telemetry | Ownership drift, mount failures, inode/disk pressure, data loss on recreate | Analyze volume driver, backup/restore, quotas, impacted data |
| Supply chain | Secret leaked in image/layer, runtime dependency swapped | Revoke credentials, fix build context, reissue trusted image |

### 16.2. Procedure When Permission Configuration Drifts Out of Policy

**Scenario:** Post-release inventory reveals `invoice-api` running as UID 0 or `/opt/app` writable by the app user. This is **security configuration drift** requiring verification, not yet proof an attacker compromised the container.

1. **Confirm scope:** image digest, Dockerfile revision, PodSpec/Deployment template, container runtime UID/GID, node, mount table, and change timestamp.
2. **Classify cause:** image build pipeline, manual Pod override, init container, CSI volume mount, a chown script, or anomalous tampering?
3. **Halt further rollout** if out of compliance; check other workloads sharing the image/digest, Deployment/Helm template, or CI artifact.
4. **Preserve evidence:** Git/CI/registry/admission audits, image manifests, file metadata, runtime logs, and test results. Never paste secrets or customer data into public tickets.
5. **Reduce risk:** roll back to an approved image/manifest and restrict deploy permissions; if compromise is suspected, trigger IR across Pods/nodes/credentials and artifacts.
6. **Fix root cause:** fix Dockerfile/file modes, volume ACL/CSI provisioning, or policy gates; never rely on unapproved `chmod 777` or `privileged` workarounds.
7. **Re-verify:** positive functional tests, negative code-write tests, `Config.User`/workdir, process UID, and volume persistence/restore.
8. **Lessons learned:** update threat models, review rights, CI gates, runtime monitoring, and long-term privilege-reduction plans.

If signs indicate an actor modified code or read secrets, investigate **image/volume integrity, credential validity, registry push history, and related nodes/workloads**; restarting a Pod alone never proves containment. Conversely, when `EACCES` stems from a mis-owned new PVC without compromise indicators, manage it as a **configuration/availability incident** under change control.

### 16.3. File Permissions and Image Patching Are Complementary Risks

Un-writable code curbs post-RCE tampering, yet **does not patch RCE bugs**. A low-CVE image running as UID 0 with host filesystem mounts remains risky at runtime. A non-root, read-only-rootfs image holding a secret in an old layer still creates supply-chain/data exposure. Therefore link:

```text
Image digest + SBOM + scan/provenance
       +
USER/WORKDIR + file owner/mode + immutable code
       +
Pod admission + no privilege escalation + least capabilities + seccomp/LSM
       +
Secrets/RBAC/NetworkPolicy + scoped volumes + resource limits
       +
Runtime/audit telemetry + tested incident-response workflow
```

Useful metrics include **percentage of final images with verified non-zero default UIDs**, **percentage of compatible workloads using read-only rootfs**, **permission/CSI volume test PASS rate**, **active root/privileged/host-mount exceptions**, and **time to remediate config drift**. Always report denominators/scope and never conflate non-root apps with rootless daemons.

## 17. Common Misconceptions About Ownership, `WORKDIR`, and `USER`

| Misconception | Why Wrong or Incomplete | Proper Practice |
| --- | --- | --- |
| "Setting `USER 10001` makes app files belong to 10001." | `USER` sets process identity; it does not `chown` image files | Check final file metadata, use `COPY --chown` selectively, test writes |
| "`WORKDIR /app` creates an app-owned directory." | Sets cwd and creates missing paths, yet grants neither ownership nor write rights | Check owner/mode of `/app` and parent directories |
| "Non-root app must `chown -R app:app /app`." | App needs no permission to overwrite binaries/source if read/exec suffices | Root-own code; isolate writable dirs with app UID/GID |
| "`chmod 777` is a fast, safe way to stop errors." | Grants excess read/write/exec rights, breaking integrity/secret isolation | Use minimal per-path owners/groups/ACLs |
| "Binary mode `0555` cannot be replaced." | A writable parent directory can allow renaming/deleting entries | Check directory rights, mount policies, and read-only rootfs |
| "`COPY` uses the owner of the preceding `USER`." | Default owner on context `COPY` does not follow process `USER` | Check `COPY --chown` and final image filesystem |
| "`COPY --chown=app:app` always works in distroless." | Minimal images may lack user/group DBs for name lookups | Use numeric IDs or supply matching identity records |
| "Running root in build stage violates non-root runtime." | Build-time and runtime have distinct trust boundaries | Isolate builders, drop privileges in final stage, test final image |
| "File mode `0644` means every user can read it." | Depends on parent dir `x`, ACLs, SELinux, mount flags, and UID mapping | Inspect full path and effective policy |
| "Write failure means file mode is wrong." | Could be **directory** lacking `w+x`, `EROFS`, volume owner/LSM, or secret projection | Identify exact operation and filesystem source before editing |
| "`readOnlyRootFilesystem` makes every filesystem read-only." | Tmpfs/`emptyDir`/PVC mounts remain writable | Inventory mounts; test code denials and data writes separately |
| "`chown /data` in Dockerfile guarantees PVC writes." | Volume mounts completely mask image directories | Review CSI/PVC owner, `fsGroup`, UID map, and run real write tests |
| "`fsGroup` fixes owners on all host files." | Depends on backend/CSI/runtime; not a universal `chown -R` | Check driver support, test on volumes and backups |
| "`runAsNonRoot` proves binaries/configs are un-writable." | Restricts process identity only; file modes can still be wide | Pair image FS inspection with negative tests |
| "`USER app` always passes Kubernetes Restricted." | Runtimes may require numeric UID or explicit Pod `runAsUser` | Test admission/runtime users and define clear UID contracts |
| "Non-zero `USER` means rootless Docker daemon." | Daemon and app process are separate privilege layers | Inspect rootful/rootless daemon identity/socket separately |
| "Container UID 10001 equals host UID 10001." | User namespaces/rootless mode can remap UIDs | Reconcile `uid_map`, `gid_map`, host ACLs, and CSI behavior |
| "`VOLUME /data` guarantees backups and right permissions." | Volume lifecycle/owners/retention depend on runtime/orchestrator | Provision volumes cleanly with access controls and backup/restore tests |
| "`COPY . .` is safe because `.env` was deleted later." | File can remain in layers/caches/artifacts and passed through build | Use `COPY` allowlists, `.dockerignore`, secret mounts, and layer scans |
| "Distroless lacks `sh` so ownership cannot be tested." | Use image filesystem inspection or trusted QA harnesses | Never inject shells into production just to test |
| "Enabling `privileged` fixes every permission bug." | Grants unrelated kernel/host access; read-only mounts still block | Diagnose exact DAC/ACL/CSI/LSM failure; keep least privilege |
| "Passing an image scan is enough for safety." | Scanners don't catch writable code, UID overrides, or host mounts | Combine image trust, file permissions, and runtime tests |
| "A failing test proves security policy blocked it." | Failure may stem from missing files, wrong arch, or app crash | Require expected denial reasons and positive controls in negative tests |

## 18. Checklist for Designing and Deploying Least-Privilege Images

### 18.1. Dockerfiles, Default Users, and Working Directories

- [ ] Identified final image stage, base image/digest, default `USER`, `WORKDIR`, and entrypoint/command from real build artifacts.
- [ ] Final image has an appropriate non-zero UID/GID or approved runtime UID model; never defaults to root just because dependencies write.
- [ ] `WORKDIR` is explicit and absolute; never relies on unverified base-image inherited cwd.
- [ ] `HOME`, cache paths, and temp paths match UID/runtime; never open `/root` to apps as a fix.
- [ ] Build-stage root separated from non-root runtime stage; final image carries zero excess build tools/secrets.
- [ ] Numeric UID/GID and user/group names verified per image/cluster; random-UID compatibility tested if platform requires.
- [ ] Zero `chmod -R 777`, rootfs/host-wide `chown`, or unapproved privilege escalation used to bypass permissions.

### 18.2. Owners, Modes, Directories, and Artifact Integrity

- [ ] Binaries/sources/static configs restrict writes on both files and parent directories against the app user.
- [ ] `rwx` verified **separately for files and directories**; directory `w+x`, sticky bits/ACLs, and special bits reviewed.
- [ ] `COPY --chown`/`--chmod` applied to exact targets; never assumed `COPY` inherits `USER` ownership.
- [ ] Executables have execute bits and matching runtime dependencies/interpreters; non-executable config data omits execute bits.
- [ ] Symlinks/hardlinks, archive extractions, and setuid/setgid/file capabilities do not expand unintended scope.
- [ ] `COPY` paths allowlisted and `.dockerignore`/secret scans cover `.env`, SSH keys, caches, and sensitive files.
- [ ] Image digest/SBOM/scan/provenance match final artifact; file owners/modes re-checked after base/toolchain updates.

### 18.3. Runtime Mounts, Volumes, and Kubernetes Policies

- [ ] Every writable path inventoried; code and immutable configs kept read-only, logs streamed to stdout/stderr where possible.
- [ ] Tmpfs/`emptyDir`/PVCs mounted strictly for needed write paths with matching limits/quotas/backups/retention.
- [ ] Runtime read-only rootfs tested **across** startup, business flows, error paths, and graceful shutdown.
- [ ] Masked image paths under volume mounts identified; owners/ACLs/CSI/`fsGroup`/user-namespace mappings tested in real environments.
- [ ] Shared volumes design UID/GID/supplementary groups/`umask`/ACLs per process role.
- [ ] Pods/containers/init containers enforce `runAsNonRoot` and `runAsUser`/`runAsGroup` per policy; init and sidecar privileges audited.
- [ ] No `privileged`, host mounts, runtime sockets, or host namespaces used to bypass image/volume permissions.
- [ ] Capability drops, `allowPrivilegeEscalation: false`, seccomp/LSM, and service accounts/RBAC match risk model.
- [ ] Pod Security Standards/admission verified **alongside** non-PSS requirements like read-only rootfs, default image user, and file ownership.
- [ ] Volume backup/restore tested; UID mapping or runtime user changes carry migration/rollback plans.

### 18.4. CI, Testing, and Operations

- [ ] CI verifies final image `Config.User`/`Config.WorkingDir` and artifact file metadata, not just Dockerfile text grep.
- [ ] Positive tests prove app startup, code read/execute, cache/temp/data writes, and shutdown under the default UID.
- [ ] Negative tests prove code/config writes/renames/replacements fail and out-of-scope secrets/host data are inaccessible.
- [ ] Every test records expected, observed, denial reason, image digest, runtime/node/volume policy, and owner; zero fake PASS entries.
- [ ] Volume/`fsGroup`/CSI tests run on production-equivalent backends rather than extrapolating from local Docker.
- [ ] Pipeline gates block root overrides, insecure file modes, secrets-in-layers, and provenance drift.
- [ ] Canaries and guardrails track permission errors, restarts, latency, write failures, disk quotas, and resource pressure.
- [ ] Alerts watch UID/GID changes, rootfs/mount policies, writable code paths, release digests, Pod securityContext, and high-privilege init containers.
- [ ] Incident playbooks distinguish DAC/LSM/volume bugs from RCE/tampering indicators, preserving evidence, rolling back, and rotating credentials as needed.
- [ ] Any exception for UID 0 or extra writable paths records justification, owner, approval, expiry, tests, and privilege-reduction plan.

## Conclusion

**Secure image design requires pinpointing who runs the process, which files are read/executed, and which directories genuinely need writes.** `USER` sets the default user; `WORKDIR` sets the current working directory; `COPY --chown` and file-creation steps shape image metadata. None of these instructions replaces verifying **Linux DAC/ACLs, parent directory permissions, runtime UID/GID, volumes, user namespaces, or read-only root filesystems**.

In `DEVSECOPS_CONTAINER_SECURITY`, the effective model is **build with scoped privileges, run non-root, keep code/configs immutable, isolate writable state, keep secrets out of layers, test allowed and denied operations, then enforce via deployment/admission/runtime monitoring**. An image with a non-root default that lets the app rewrite its own code, a mis-owned PVC, or a Pod overridden to `privileged` still needs fixing. Reliable evidence spans **the final image, live process, mounted filesystems, and application functionality**—keeping least privilege both secure and operable.
