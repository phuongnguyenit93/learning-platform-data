# Read-Only Mounts and Limiting the Scope of Shared Directories

> **Context:** This lesson belongs to the **Secure Storage** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. The module builds container security thinking across the entire build, distribution, and workload runtime lifecycle—from image design, vulnerability scanning, SBOMs, and registry protection to Linux privilege limits, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response. This lesson focuses on **mounting only the exact data required into a container, enforcing read-only access when writes are unnecessary, and verifying that those boundaries actually hold**.

**Guiding principle:** Every path mounted from a host, volume, or storage backend into a container creates a data access path and can expand workload privileges. You must decide simultaneously **which source is shared, where it is mounted, what read/write permissions apply, who can read it, how long it persists, and what audit mechanism covers it**. The `read-only`/`:ro` flag is useful, yet **does not mean secret data is protected from theft, does not block every API over a socket, and does not turn a storage store immutable across all systems**.

> **Safety during practice:** Run examples only on a Docker/Kubernetes sandbox you own or are authorized to use. Never mount `/`, `/etc`, `/root`, `/home`, `/var/lib`, `/var/run/docker.sock`, real secret directories, or production PersistentVolumes into lab containers. All files, images, and paths in this lesson are illustrative; verify existence and access permissions before applying. Never delete/`chmod`/`chown`/change SELinux labels on shared host data just to experiment.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain how a **read-only root filesystem** differs from a **read-only bind mount/volumeMount** and **read-only permissions on the data source**.
2. Distinguish Docker **bind mounts**, **named volumes**, **tmpfs**, and Kubernetes **ConfigMap/Secret, PVC/CSI, `emptyDir`, `hostPath`** by data source, lifecycle, and attack surface.
3. Write Docker commands `--mount type=bind,...,readonly` and `-v host:container:ro`, recognize when to use each syntax, and identify risks when source paths do not exist.
4. Design mounts following **least privilege + least exposure**: single files instead of entire directories when suitable, exact paths only, RO mounts, and never attaching sensitive host paths.
5. Identify risks of **symlinks, nested mounts, recursive binds, mount propagation, daemon/sockets, root/user namespaces, SELinux/AppArmor, UID/GID/ACLs**.
6. Explain why a read-only mount does not automatically prevent **reading and exfiltration**, **external file modifications**, **runtime socket operations**, or **filesystem escapes when the runtime is compromised**.
7. Properly scope Kubernetes `securityContext.readOnlyRootFilesystem` and `volumeMounts[].readOnly`; distinguish them from PVC/PV access modes and backend storage permissions.
8. Choose among `ConfigMap`, `Secret`, `projected`, CSI, PVC, and `emptyDir` by purpose, avoiding `hostPath` unless genuinely necessary.
9. Verify with **read succeeds, write denied** tests, inspect mounts, identity, app logs, policies, and confirm host data remains intact.
10. Design deployment, exception, audit, and incident response workflows when a container is mounted too broadly or granted out-of-scope write privileges.

## 2. Opening Scenario: "Just Need a Config File" Yet Sharing an Entire Host Directory

A report-analysis application needs to read a single file `/srv/exports/reports.csv`. The operator runs:

~~~bash
# Illustrative ANTI-PATTERN — never run on a host with real data.
docker run --mount type=bind,source=/srv,target=/host-data \
  registry.example.invalid/team/report-reader:demo
~~~

With a default writable bind mount, the container process receives the entire `/srv` directory tree at `/host-data` and can modify/delete files allowed by its credentials/namespace. If `/srv` also holds backups, source code, private keys, or another team's data, the application can **read** them even though its logic only needs one CSV.

A narrower design:

~~~bash
# TEMPLATE: source path must exist; data file contains no real secrets.
docker run --rm \
  --mount type=bind,source=/srv/exports/reports.csv,target=/app/input/reports.csv,readonly \
  --read-only \
  registry.example.invalid/team/report-reader@sha256:REPLACE_WITH_DIGEST
~~~

This is an illustrative command: the image digest is a placeholder and the application may need tmpfs for temporary directories. **Improvements:** Shares only a single file, in read-only mode, with a read-only root filesystem. **Remaining risks:** The container can still read/exfiltrate the CSV contents; source data can be changed by a host actor; bind mounts do not enforce authentication on the file; host permissions/SELinux/namespaces may cause reads to fail or expose more than intended.

### 2.1. Five Questions Before Every Mount

1. **What data is needed?** A single file, a subdirectory, or an entire volume? Is there unnecessary data inside the source?
2. **What permissions are needed?** Read, append write, app data writes, binary execution, or API/socket access?
3. **Who controls the source?** Host administrator, CI runner, another tenant, storage backend, CSI driver?
4. **Where could boundaries be crossed?** Symlinks, nested mounts, `hostPath`, daemon sockets, propagation, shared PVCs?
5. **How will it be proven?** Verify actual mount flags, read succeeds/write fails, host contents unchanged, ownership/labels, and access logs.

## 3. Threat Model for Mount Paths

### 3.1. A Mount Connects Trust Domains

~~~mermaid
flowchart LR
  H["Host directory or storage backend"] --> M["Bind / volume / CSI mount"]
  M --> C["Container mount namespace"]
  C --> P["Application process with UID/GID/capabilities"]
  P --> R["Allowed reads"]
  P --> W["Attempted writes"]
  P --> X["Data exfiltration via network/logs"]
  A["Host/other writer"] --> H
  D["Docker/Kubelet/admin permissions"] --> M
~~~

**A properly secured mount must evaluate the source, how the source enters the container, who runs inside the container, and other actors capable of modifying the source.** Checking mount flags at a single point in time is insufficient.

### 3.2. Assets to Protect

| Asset | Harm from Overly Broad or RW Mount |
|---|---|
| Application config files | Altering endpoints, audit flags, feature controls, credentials |
| Secrets/API tokens/private keys | Theft, impersonation, lateral movement; RO still permits reading |
| Logs and incident evidence | Altering/deleting logs to conceal attacks |
| Backups and snapshots | Deleting/modifying, destroying recovery capability or ransomware |
| Source/build outputs and artifact caches | Supply-chain tampering, dependency injection |
| TLS trust store/certificates | Replacing CAs, spoofing servers, or breaking validation |
| Host runtime sockets | Controlling daemon/API even when socket is mounted "RO" |
| Kubernetes service account/projected tokens | Accessing Kubernetes/cloud APIs if workload is compromised |
| Shared databases/volumes | Corrupting data, lateral impact across workloads/tenants |
| Host `/proc`, `/sys`, `/dev` | Kernel/host visibility risks and privilege escalation per config |

### 3.3. Distinguishing Security Objectives

| Property | What Does Read-Only Help? | What Must Be Added? |
|---|---|---|
| **Integrity** | Reduces risk of process modifying files through the mount | Source ownership, RBAC/DAC, integrity hashes/signatures, backups |
| **Confidentiality** | **Does not prevent reading** | Minimal source scope, secret IAM, encryption/access policies, network egress |
| **Availability** | Reduces direct deletion/modification through the mount | Snapshots, backups, redundancy, retention/restore testing |
| **Authenticity** | Does not prove contents come from a trusted source | Signatures/provenance, checksums, and update approvals |
| **Isolation** | Restricts one write path | User namespaces, capabilities, SELinux/AppArmor, mount scope |
| **Auditability** | Reduces types of mutations that can occur | Actual mount inspection, file access/audit, policy change logs |

**Conclusion:** `readOnly=true` is one control in defense in depth, not the entire threat model.

## 4. Foundations: Filesystem Layers, Mount Namespaces, and Paths

### 4.1. Image Filesystem and Writable Container Layer

An OCI image has a filesystem built from layers; when running a container, the runtime normally provides a separate writable layer for the root filesystem (depending on storage driver/runtime). Changes in this layer can disappear when the container is removed. It **differs** from data on bind mounts or volumes.

~~~text
OCI image layers (read-only)
           |
     writable container layer       <- can be blocked by read-only rootfs
           |
   container mount namespace
       /app          /tmp           /input         /data
       rootfs        tmpfs          RO bind        RW persistent volume
~~~

Attaching a volume or bind mount at `/input` obscures existing filesystem contents at the mount target inside the container (if any). **Do not be surprised when files built into the image "disappear" after mounting over that directory**; they usually remain in the image layer, just hidden beneath the active mount path.

### 4.2. Mount Namespaces and Visibility

Linux mount namespaces isolate how a process sees the mount tree. Regular containers have their own namespace, yet bind mounts bring host data into that tree. A read-only rootfs does not make additional mounts read-only; each mount has its own options.

### 4.3. Three "Read-Only" Layers to Distinguish

| Configuration | Target | What Write Paths May Still Remain? |
|---|---|---|
| Docker `--read-only` | Container root filesystem | Binds/volumes/tmpfs can still be RW |
| Docker `--mount ...,readonly` or `-v ...:ro` | One specific mount | Other mounts and host actors can still write |
| Kubernetes `readOnlyRootFilesystem: true` | Container rootfs | Volume mounts/ephemeral storage can be RW |
| Kubernetes `volumeMounts[].readOnly: true` | Volume mount into **one container** | Other containers can mount RW if source/policy permits |
| PV/PVC access mode `ReadOnlyMany` | Claim/mount capability per storage backend | Does not replace per-container mount policy; enforcement depends on CSI/driver |
| Host filesystem permissions/immutable flags | Source and users/processes | Host admin/other writers/special privileges depending on mechanism |

Do not use these concepts interchangeably during reviews.

### 4.4. Both Source and Target Directories Matter

- Mount source `/srv/app-config` might gain new secret files later; even with a read-only mount, the container will see them if permissions permit.
- Mount target `/app/config` can obscure config files baked into the image, causing the app to read the wrong source.
- Mounting too broadly into `/etc` can alter application system semantics or lose required files.
- If target is an incompatible file vs. directory relative to source, the runtime may fail or behave unexpectedly depending on CLI/options.

## 5. Three Docker Storage Types: Bind Mount, Volume, and tmpfs

| Type | Data Source | Lifecycle | When Suitable | Key Risks |
|---|---|---|---|---|
| **Bind mount** | Specific path on daemon host | Follows host/path; not deleted with container | Reading controlled host config/data, dev/test, certain agents | Host files exposed/mis-written, symlinks/nested paths, host namespace |
| **Named volume** | Managed by Docker volume driver (or external driver) | Independent of container; usually persists after container removal | Application data needing persistence | Shared RW across workloads, driver privileges, backup/retention |
| **tmpfs** | RAM/virtual memory managed by kernel | Ephemeral; lost on unmount/container stop | Scratch space, bounded temporary files | Data can still hit swap depending on OS, memory pressure, secret hygiene |
| **Container writable layer** | Container overlay/storage driver | Ephemeral per container | Small temporary writes when persistence is not required | Hard to back up, drift, data lost on removal |

### 5.1. Do Not Try to "Read-Only Everything" with One Flag

An application needs:

- `/app/config` and `/app/templates`: read-only from trusted source/image.
- `/tmp`: ephemeral writable scratch, possibly tmpfs with quota.
- `/var/log`: prefer stdout/stderr rather than writing host files.
- `/var/lib/app`: persistent RW volume if real state exists.

The solution is **explicitly partitioning by purpose**, rather than enabling `--read-only`, seeing the app fail, and switching the entire filesystem back to RW.

### 5.2. Named Volumes Are Not Automatically Safer in All Cases

Docker volumes avoid attaching arbitrary host directories directly and offer clearer lifecycles, yet anyone with Docker daemon/volume driver privileges can still access them or mount them into other containers; multiple containers can mount RW concurrently. Policies are needed for ownership, data encryption, backups, snapshots, mount options, and service boundaries.

### 5.3. tmpfs Does Not Mean "Secrets Cannot Be Taken"

A secret file residing in tmpfs can still be read by authorized processes in the container, copied into logs/dumps, or sent over the network. Depending on the system, RAM data can be affected by swap/hibernation/core dumps. Use tmpfs for its intended purpose and add process isolation, secrets management, access controls, and lifecycle/rotation.

## 6. Read-Only Docker Bind Mounts: Syntax and Effectiveness

### 6.1. Prefer Explicit `--mount` Syntax for Source and Target

~~~bash
# Only for Linux Docker Engine lab; source directory must exist.
# /srv/lab/input is a disposable dataset pre-created by the lab owner.
docker run --rm \
  --mount type=bind,source=/srv/lab/input,target=/app/input,readonly \
  busybox:1.36.1 ls -la /app/input
~~~

Characteristics:

- `type=bind`: source is a host path known to the Docker daemon.
- `source=...`: absolute host path, kept narrow and pre-verified.
- `target=...`: path visible inside the container.
- `readonly`: requests a read-only mount for this path.

**Condition:** On Docker Desktop with a Linux VM, source paths are shared from the host OS into the VM; on a remote daemon, the path is on the **daemon-side filesystem**, not necessarily the client machine. Do not assume client `pwd` is visible to a remote daemon.

### 6.2. Short `-v`/`--volume` Syntax

~~~bash
docker run --rm \
  -v /srv/lab/input:/app/input:ro \
  busybox:1.36.1 ls -la /app/input
~~~

**Error-prone difference:** For bind mounts, `-v /missing/source:/target` can **auto-create the source directory** on the daemon host if missing; `--mount type=bind,source=/missing/source,target=/target` normally fails under Docker behavior when the source path does not exist. To prevent path typos from silently creating directories and misleading you into thinking the mount succeeded, prefer `--mount` and verify sources explicitly.

### 6.3. `:ro` Does Not Change Permission Bits on the Original File

A `0644` file can still display `rw-r--r--` inside the container despite a read-only mount. The final write decision depends on **mount flags + file permissions + credentials/LSM**. `chmod` on the source only alters DAC, whereas RO bind is a mount constraint. Never conclude a mount is RW solely because `ls -l` shows `w`.

### 6.4. Inspecting Mounts at Runtime

~~~bash
# With a running or existing lab container named lab-ro-reader.
docker inspect lab-ro-reader \
  --format '{{json .Mounts}}'
~~~

`docker inspect` displays metadata like `Type`, `Source`, `Destination`, `Mode`, `RW`, and `Propagation` (fields depend on version/mount type). `"RW":false` is runtime config evidence, yet actual write tests remain necessary to catch mount/driver behaviors and nested mounts.

### 6.5. When the Source Path Is a Single File

Mounting a single narrow file reduces exposure compared to mounting the entire parent directory. However, ensure:

- The file exists and has the right type (regular file), not a suspicious symlink.
- Host permissions/ownership allow only necessary actors to change contents.
- If the file may be replaced via rename/atomic replace on the host, understand bind mount inode/path semantics in practice.
- The application knows how to reload config or undergo controlled restarts when the source changes.

Do not rely on a single-file RO bind to trust content integrity if host writers are untrusted.

## 7. Read-Only Rootfs Does Not Replace Per-Mount Read-Only

### 7.1. Docker `--read-only`

~~~bash
# In a host sandbox, no other RW mounts except tmpfs /tmp.
docker run --rm \
  --read-only \
  --tmpfs /tmp:rw,nosuid,noexec,size=16m \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  busybox:1.36.1 sh -c 'echo "scratch" > /tmp/check && cat /tmp/check'
~~~

The container root filesystem is requested read-only; `/tmp` is a separate writable mount with a capacity limit and hardening options. **Do not assume every app runs with `noexec` or only `/tmp` writable**: some apps need `/run`, `/var/cache`, PID files, runtime cert stores, or other temporary directories. Map write requirements first and create only matching mounts.

### 7.2. Adding an RW Volume Still Permits Writes Through That Volume

~~~text
Container rootfs:        read-only
/app/config (bind):      read-only
/tmp (tmpfs):            read-write
/var/lib/orders (volume):read-write
~~~

This is a reasonable configuration if `/var/lib/orders` needs persistence and the volume is dedicated to that app. It **does not contradict** a read-only rootfs. Never promise that enabling `--read-only` makes `/var/lib/orders` read-only.

### 7.3. Logging to stdout/stderr

Instead of bind-mounting `/var/log` RW from the host just so an app can write log files, prefer having the app emit logs to stdout/stderr using a managed log driver/collector. Avoid logging secrets; log collectors need their own ACLs, retention, integrity, and investigation access controls.

### 7.4. When Read-Only Breaks the Application

1. Inspect logs to find the exact path needing writes; **do not immediately switch the entire container to RW**.
2. Classify that file as scratch, cache, runtime state, or persistent data.
3. For scratch, use bounded `tmpfs`/`emptyDir`.
4. For persistent state, use a named volume/PVC with minimal RW permissions.
5. If the app tries to modify configs/binaries inside the image, fix the build/config injection workflow instead of granting broad writes.
6. Test under real production UID/GID/capabilities, not just root.

## 8. Minimal Scope: Files, Subdirectories, Mount Targets, and Sensitive Data

### 8.1. Narrowing Source Breadth

| Real Need | Overly Broad Mount | Preferred Mount |
|---|---|---|
| Read a single CSV | `/srv:/host:ro` | `/srv/reports/approved.csv:/data/input.csv:ro` |
| Read app templates | `/opt:/opt:ro` | `/opt/app/templates:/app/templates:ro` |
| Read specific CA bundle | `/etc:/host-etc:ro` | Trusted CA/config distributed via image/ConfigMap/Secret |
| Write one dataset | `/var/lib:/host-var:rw` | Dedicated volume or app-specific PVC |
| Ingest selected logs | `/var/log:/var/log/host:ro` | Specific folder/log stream needed, via approved collector |
| Read cert for mTLS | `/etc/ssl:/host-ssl:ro` | Short-lived projected Secret/CSI credentials scoped to workload |
| Manage Docker | `/var/run/docker.sock` mount (even RO) | Fine-grained authz API/proxy or isolated agent; best to avoid socket mount |

### 8.2. An RO Mount Can Still Leak Data

If a container is mounted read-only with `/etc/kubernetes`, `/home/ops/.ssh`, or a backup directory, an attacker can read/copy secrets if DAC/LSM permits. **RO protects integrity through the mount, not confidentiality**.

When an app only needs a public CA cert, never mount all of `/etc/ssl/private` or the full host cert store. When a private key is needed, use managed secret injection, appropriate file mode/UID, rotation, avoid logging contents, and consider workload identity instead of long-lived keys.

### 8.3. Path Scope Is Not Automatically Tied to User Identity

A container process running as UID 0 or holding relevant capabilities can read files inaccessible to non-root processes; with user namespaces, UID mappings differ, yet host file ownership/mount flags still need checking. Do not assume placing a mount at `/app/readonly` stops every process in the container from reading it.

### 8.4. Host Path Ownership and Symlinks

Do not leave a source directory writable by untrusted accounts if its contents require integrity. A host actor can swap files or symlinks, causing TOCTOU/content substitution. With file binds, source resolution usually happens at mount creation; inode/path and replacement semantics must be tested per runtime rather than assuming filename changes trigger "automatic updates".

**Role separation:** Owners create/approve sources; builders do not alter production host configs; runtime readers only read; operators audit content changes.

## 9. Read-Only Mounts Are Not Immutable Data

### 9.1. Other Actors Can Still Alter the Source

~~~text
Container A: bind /srv/config -> /app/config (read-only)
Host owner:  write /srv/config/app.yml
Container B: bind /srv/config -> /config (read-write)
~~~

Container A is denied modifying the source **through A's mount**, yet the host owner or Container B can still edit the same source through an RW path if permitted. Container A's next read may see the updated content depending on inode, page cache, file replacement, and backend mechanisms.

**Conclusion:** An `RO mount` restricts only one write path; true content immutability requires version pinning, signing/hashing, immutable artifacts/snapshots, or storage backend controls restricting other writers.

### 9.2. Snapshots/Immutable Volumes Are Separate Controls

A read-only snapshot or WORM/retention policy can be stronger than a container-side mount flag, though recoverability/mutability/retention depend on the storage driver/provider. When high data integrity is required:

- Produce content-addressed artifacts or checksums/signatures.
- Record source version and owner, not just path.
- Verify checksums before use against an independent trust root.
- Block unapproved updates from host/storage accounts.
- Monitor file changes or mount source reassignments.

### 9.3. `chmod 444` Does Not Replace an RO Mount

A file with DAC mode `0444` denies normal users write access, yet ownership/capabilities/root and filesystem semantics can provide other write paths; an RO mount applies at the VFS mount boundary independently of mode bits. Conversely, an RO mount does not stop a host owner from modifying the source via an RW mount.

### 9.4. Confidentiality and Exfiltration Risk

An attacker can read a read-only file and transmit its contents over outbound HTTPS/DNS/logs. Combine minimal mount scope, ACL/UID, secret injection, egress restrictions, network policies, and runtime detection; do not treat `:ro` as an anti-leak solution.

## 10. Recursive Binds, Nested Mounts, and Exceptions to "RO"

### 10.1. A Directory Containing Multiple Mount Points

Linux allows a directory subtree to contain **submounts** (other filesystems/volumes mounted at subdirectories). Example:

~~~text
Host:
/srv/project/                 (primary filesystem)
  input.csv
  external-disk/              (separately mounted filesystem)
    backup.tar

Container:
/app/input                   <- recursive bind /srv/project, readonly
  input.csv
  external-disk/              <- submount brought along if enabled
    backup.tar
~~~

Seeing `/srv/project` as the source is insufficient to know everything included. If a submount sits beneath it, the container may expose data from another disk/volume unintentionally.

### 10.2. Docker `bind-recursive` and Kernel Support

Docker Engine provides the `bind-recursive` option for `--mount type=bind` on supported versions:

| Value | Intended Meaning to Understand |
|---|---|
| `enabled` | Includes nested mounts per runtime behavior; recursive read-only depends on kernel |
| `disabled` | Does not bring nested mounts into the bind view |
| `writable` | Allows nested mounts to remain writable per supported semantics |
| `readonly` | Requires nested mounts to also be read-only; requires Linux kernel support, typically 5.12+ |

Example **solely for reading configuration, never touching unfamiliar filesystems**:

~~~bash
# On a supported Docker version and capable kernel,
# used on a source tree owned and inventoried by the lab.
docker run --rm \
  --mount type=bind,source=/srv/lab/input,target=/input,readonly,bind-recursive=readonly \
  busybox:1.36.1 ls -la /input
~~~

**Version warning:** In many Docker/kernel combinations, requesting recursive read-only fails if the kernel lacks support; with default settings on older kernels, a submount may **remain writable even though the top-level bind is RO**. Never downgrade to `bind-recursive=writable` or accept implicit RW just to "make it run"; inspect the actual mount tree or avoid sharing subtrees with nested mounts.

### 10.3. Recursive Bind Differs from Propagation

- **Recursive bind:** Whether mounts **already inside** the source tree are exposed through the bind and in what mode.
- **Mount propagation:** How **subsequent** mount/unmount events on the host/container propagate across mount namespaces.

These two mechanisms are related but distinct; a narrow source path **with no nested mounts** is much easier to verify for both.

### 10.4. Inspect the Mount Tree Before Granting Access

On a Linux sandbox host:

~~~bash
# Read-only; if findmnt is installed and read permissions allow.
findmnt -R /srv/lab/input

# Check mount tree and filesystem type from the host.
findmnt -T /srv/lab/input
~~~

If `findmnt -R` reveals additional mounts in the subtree, evaluate each source/permission. If `findmnt` is unavailable, use an equivalent trusted source such as `/proc/self/mountinfo` in context; never mount sensitive data just to test.

## 11. Mount Propagation: Why to Keep Isolated Defaults

### 11.1. Common Modes

| Mode | Intuition for Mount Events | Risks When Broadly Granted |
|---|---|---|
| `rprivate` | Mount changes do not propagate to peers in a propagation group | Generally suitable for normal applications |
| `rslave` | Receives mount events from the master side per propagation structure | Container may see new mounts appearing on the host |
| `rshared` | Mount events propagate bidirectionally within the peer group | Container with mount privileges can affect mount trees out of scope |

Docker bind mounts normally default to `rprivate` in supported environments. Do not blindly switch to `rshared` because software says "needs volume access" without understanding why.

### 11.2. Conceptual Example

~~~text
Host                 Container
/srv/data             /data (bind)
  └─ disk-a              └─ disk-a

Later the host mounts /srv/data/disk-b.

rprivate: container does not receive the new mount event by default.
rslave:   can receive host->container propagation.
rshared:  can share mount events bidirectionally within the peer group.
~~~

Actual results still depend on the **propagation state of the source mount on the host**, runtime/OS, and process privileges. Do not treat this diagram as a guarantee across all platforms; verify with `docker inspect`, `findmnt`, and platform policies.

### 11.3. Kubernetes `mountPropagation`

Kubernetes `volumeMounts[].mountPropagation` offers values such as `None`, `HostToContainer`, and `Bidirectional`, subject to runtime/OS constraints:

- `None`: avoids propagating mount events out of scope.
- `HostToContainer`: lets the container see host-created mounts per appropriate design.
- `Bidirectional`: can propagate mounts from container to host and is documented by Kubernetes as requiring high privileges; high risk, appropriate only for approved system-level storage agents.

**Never enable `Bidirectional` for ordinary web/database applications.** Any storage agent or CSI/node plugin needing it must have a threat model, capability/privilege review, host isolation, and dedicated audit.

### 11.4. RO Does Not Replace Mount Propagation Restrictions

RO restricts writes through a specific mount; propagation governs shared mount-structure updates. If an attacker gains mount/daemon API rights or host privileges, marking a mount RO does not prevent them from exploiting administrative paths. Maintain least privilege, default `mountPropagation`, and avoid host subtrees with nested mounts.

## 12. Symlinks, Path Resolution, and TOCTOU

### 12.1. Approved Path Differs from Actual Object

~~~text
/srv/app/config -> /srv/shared/config
/srv/shared/config/secret.env
~~~

If an administrator approves `/srv/app/config` by *name* without resolving a trusted source, a symlink can lead into another directory. Likewise, a source directory modifiable by an untrusted user can swap a symlink before/after the runtime resolves the mount path.

### 12.2. Risks with File-Level Binds

A single-file bind narrows scope, yet:

- The bind target may see only the **inode/object resolved at mount time**; replacing the source via rename may not update the file inside as expected.
- With directory binds, replacing a file inside the directory via rename can expose the new version to readers.
- When sources contain symlinks, hard links, or other mounts, tracking filenames alone can miss underlying objects.

**Do not rely on "file A is still there" to claim data has not changed.** For sensitive or integrity-critical data, inspect resolved paths, ownership, checksums/signatures, or trusted snapshots/versions.

### 12.3. Defensive Measures

1. Specify sources under managed directories; never let tenants/PR workflows create symlinks in production sources.
2. Verify source existence, exact **file type**, and owner before mounting.
3. If input paths could contain symlinks, reject or resolve using race-resistant APIs; avoid hand-rolled check-then-use logic prone to TOCTOU.
4. Restrict host writer privileges, Docker socket/daemon access, and mount namespace privileges.
5. Enforce integrity verification on critical configs rather than relying solely on read-only mount flags.
6. In Kubernetes, keep kubelet/runtime and CSI drivers patched, avoiding versions with known `subPath` vulnerabilities.

### 12.4. Do Not Abuse Symlinks to Replace Managed Mounts

A mount target `/app/config` pointing elsewhere in the image or dynamically symlinked at startup makes tracking the real source read by the app difficult. Choose clear targets, attach mounts directly to the appropriate paths, and inspect from inside the container using read-only commands.

## 13. Docker Socket: A `:ro` Mount Is Still Extremely Dangerous

### 13.1. This Is Not an Ordinary Data File

`/var/run/docker.sock` is the UNIX domain socket connecting to the Docker daemon API in many Linux deployments. A container permitted to **connect to the socket** can issue Docker management requests depending on daemon authorization; the `:ro` bind flag primarily restricts mount-namespace/file-entry modification and **does not block write/control operations over the socket protocol**.

~~~text
Container with read-only bind of /var/run/docker.sock
    |
    +--> connect to Unix socket
    +--> Docker Engine API
    +--> may create containers, mount host paths, inspect images,
         access volumes or alter host configuration under daemon authority
~~~

**Do not run attack commands to prove this risk.** This is a design property of a control-plane API; good practice is **never mounting the Docker socket into untrusted workloads**, even in RO mode.

### 13.2. Anti-Pattern to Detect

~~~yaml
# RISK ILLUSTRATION ONLY; DO NOT DEPLOY.
services:
  untrusted-build-job:
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
~~~

If builds need a Docker API, use builder isolation, scoped service accounts, rootless/build services, or an API proxy that **actually filters endpoints/operations and authenticates** per risk review. Do not treat a reverse proxy or "RO mount only" as sufficient restriction on the Docker API.

### 13.3. Other Sensitive Sockets

Beyond the Docker socket:

- Container runtime sockets (containerd/CRI-O) can grant runtime/node control.
- Kubelet/host agent sockets carry sensitive privileges depending on deployment.
- D-Bus/system service sockets can expose privileges of the corresponding host process.
- Secrets agent/API sockets can reveal secrets based on identity.

Every socket must be evaluated **by its API authority**, not by the bind mount's `ro`/`rw` flag. Most sockets do not belong inside application containers.

## 14. Linux UID/GID, Capabilities, and User Namespaces

### 14.1. Read-Only Mount Is One Layer; DAC Is Another

With a source file owned by UID 1000, group 2000, mode `0640`, a UID 10001/GID 10001 process cannot read it even on an RO mount. Conversely, if file mode is `0644`, any user able to traverse parent directories can read it if mounts/LSM permit.

| Condition | Consequence |
|---|---|
| `ro` mount, file permissions allow read | Readable; writes blocked by mount |
| `ro` mount, DAC/ACL denies read | Unreadable |
| `rw` mount, DAC denies write | Writes blocked by DAC |
| `rw` mount, process holds overly broad privileges/capabilities | Can write more than intended |
| `ro` mount, another host process holds `rw` | Underlying data can still change |

### 14.2. Running Non-Root

~~~bash
# Run in Docker sandbox against a dataset with matching read permissions.
docker run --rm \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --mount type=bind,source=/srv/lab/input,target=/input,readonly \
  busybox:1.36.1 sh -c 'id; ls -la /input'
~~~

Running non-root limits damage if the process is compromised, yet **does not turn a read-only mount into a secret barrier** if the source contains readable files. Test real UID/GID alongside DAC/ACL/LSM before concluding the app can read.

### 14.3. User Namespaces / Rootless

With user namespace remapping or rootless runtimes, UID 0 inside the container can map to an unprivileged UID on the host. This lowers certain risks to host paths, though mapping/ACLs/SELinux can make mounts unreadable or require adjusting ownership. Never run `chmod 777` or `chown -R` on sensitive host directories just to fix permission denied errors.

### 14.4. Linux Capabilities Cannot Substitute for Mount Flags

`CAP_DAC_OVERRIDE`, `CAP_SYS_ADMIN`, and mount-namespace privileges carry wide impact depending on host/user-namespace/context; ordinary application containers do not need them. `--cap-drop ALL`/Pod security policies pair well with read-only mounts, though not all programs run with all capabilities dropped. Grant minimal capabilities only with justification and tests.

## 15. SELinux, AppArmor, and Mount Labels

### 15.1. RO Is Only a VFS Layer

SELinux and AppArmor can restrict container file/path access by policies and labels/profiles. A bind mount marked `ro` can still be denied reads by SELinux/AppArmor; or an `rw` bind can be blocked by LSM. This is **defense in depth** alongside DAC, namespaces, and capabilities.

### 15.2. Docker SELinux Bind Options `:z` and `:Z`

On Docker systems with SELinux support, `:z` and `:Z` relabel bind mount content for container(s) per Docker semantics:

- `:z`: applies a shared label suitable when data is shared among multiple containers.
- `:Z`: private/unshared label for a single container context.

**Serious risk:** These options can **alter SELinux labels on host source data**. Never apply `:z`/`:Z` to `/home`, `/etc`, `/usr`, system directories, or shared production paths just to bypass access denied errors. Use disposable lab directories or managed volume/CSI labeling procedures per runtime documentation.

### 15.3. Permission Denied Is Not Always an `ro` Issue

When an app fails to read a file:

1. Verify source path exists and has the right type.
2. Check UID/GID, DAC, ACLs, and parent directory execute/traverse rights.
3. Check SELinux/AppArmor denials/labels.
4. Check effective mount options and user namespace mapping.
5. Check CSI/NFS server-side permissions for remote volumes.

Do not immediately switch mounts to RW or run `--privileged`, as the failure may have nothing to do with write permissions.

## 16. Kubernetes: Read-Only Rootfs and `volumeMounts.readOnly`

### 16.1. Reference Pod Manifest

~~~yaml
# Pseudocode for sandbox deployment; placeholder image digest is invalid.
apiVersion: v1
kind: Pod
metadata:
  name: report-reader-demo
  namespace: demo
spec:
  automountServiceAccountToken: false
  containers:
    - name: reader
      image: registry.example.invalid/team/report-reader@sha256:REPLACE_WITH_DIGEST
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: input-config
          mountPath: /app/config
          readOnly: true
        - name: scratch
          mountPath: /tmp
  volumes:
    - name: input-config
      configMap:
        name: report-reader-config
    - name: scratch
      emptyDir:
        sizeLimit: 32Mi
~~~

**Note:** This is only a template. The Pod will not run if the ConfigMap is missing, the placeholder digest is unreplaced, or the image requires other permissions or Pod admission policies. `emptyDir` normally uses node ephemeral storage (default), not RAM; choosing `medium: Memory` uses tmpfs with matching constraints. RO rootfs **does not prevent** writing to `/tmp` backed by `emptyDir`.

### 16.2. Meaning of the Fields

| Field | Scope |
|---|---|
| `containers[].securityContext.readOnlyRootFilesystem` | Only that container's root filesystem |
| `containers[].volumeMounts[].readOnly` | Only one volume mount of that container |
| `containers[].securityContext.runAsUser` | Process identity governing file DAC |
| `spec.securityContext.fsGroup` | Supplementary group/volume ownership management per driver and policy |
| `spec.automountServiceAccountToken: false` | Avoids auto-mounting Kubernetes API token when workload does not need it |
| `volumes[].emptyDir` | Writable ephemeral workspace for Pod, separated from immutable rootfs |

### 16.3. Per-Container Mount Policy

Inside the same Pod, two containers can mount the same volume with different options if the volume/source/driver permits. Container A setting `readOnly: true` **does not automatically** prevent Container B from mounting the same backing volume RW. Audit all `spec.containers`, `initContainers`, `ephemeralContainers`, and workload controllers.

### 16.4. Read-Only Rootfs and Workload Behavior

Java/Python/Node apps or other binaries often write caches/temp files in `/tmp`, `/run`, home directories, or library cache dirs. Instead of re-enabling a writable rootfs:

- Identify exact write paths from logs/traces.
- Place bounded writable `emptyDir`/tmpfs at **exact targets** with quotas.
- Disable caches if unnecessary, or redirect caches into ephemeral storage.
- Emit logs to stdout/stderr; keep secrets out of logs.
- Test startup, readiness, shutdown, sidecars/inits, and volume ownership under the real UID.

### 16.5. Secrets and ConfigMaps Are Not Ordinary Mutable Config Files

ConfigMap/Secret volumes are normally presented as projected files with Kubernetes read-only mechanics; changes to ConfigMaps/Secrets from the Kubernetes control plane can be updated by kubelet after a delay, except with certain mount forms (especially `subPath`). Containers should not be granted write rights to projected data to "update config"; updates should come from the owner modifying the source and performing controlled rollouts/reloads.

## 17. Kubernetes `hostPath`: The Bridge from Pod to Node

### 17.1. Why Is `hostPath` High Risk?

`hostPath` lets a Pod mount a file/directory from the **node where the Pod runs**. It may be needed for node-level agents, CSI drivers, log collectors, or system utilities, yet creates a direct bridge to the host filesystem.

~~~yaml
# ANTI-PATTERN: DO NOT deploy this manifest.
volumes:
  - name: host-root
    hostPath:
      path: /
      type: Directory
~~~

Even if the container mounts the host root with `readOnly: true`, it can still **read** vast amounts of sensitive node data if filesystem permissions/LSM allow. If RW and highly privileged, the risk escalates further.

### 17.2. `hostPath.type` Is Not Authorization

Kubernetes supports `hostPath` types such as `Directory`, `DirectoryOrCreate`, `File`, `FileOrCreate`, `Socket`, `CharDevice`, or `BlockDevice` (version-dependent). Type helps kubelet validate/create the object kind, **not guarantee the path is safe**.

| Configuration | Risk or Limitation |
|---|---|
| `path: /` | Exposes entire node root filesystem |
| `path: /var/log` | Logs contain tenant/service info, potentially sensitive |
| `path: /etc` | Host configuration, certificates/secret files |
| `path: /var/run/docker.sock` | Access to interact with Docker daemon API |
| `type: DirectoryOrCreate` | Kubelet can create missing sources; causes side effects/ownership issues |
| `readOnly: true` | Disallows writes through mount, **does not reduce readable file scope** |

### 17.3. Pod Security Standards

**Kubernetes Pod Security Standards Baseline and Restricted disallow `hostPath` volumes**. If a node agent has an approved need, it must run in a namespace/trust boundary with a security exemption controlled by admission/RBAC, audited, and explicitly restricted to specific source paths.

Never create cluster-wide `hostPath: /*` exceptions. Seek CSI, projected resource, sidecar, per-node controller, log-shipping API, or service-interface alternatives before bringing a host path into a Pod.

### 17.4. Do Not Use `hostPath` for Portable Data

If the scheduler places the Pod onto another node, `hostPath` may point to different data or fail to exist. Persistence/backups/availability become node-dependent. For application data needing portability across nodes, use PVC/CSI per storage policy instead of defaulting to `hostPath`.

### 17.5. If `hostPath` Is Strictly Unavoidable

1. Specify the exact required directory/file, never host root or overly broad parents.
2. Set an appropriate `type` and avoid auto-creation unless necessary.
3. Mount `readOnly: true` for readers.
4. Run non-root, drop capabilities, enforce SELinux/AppArmor, never `privileged`.
5. Check nested mounts, symlink/path resolution, and secret exposure.
6. Enforce Pod/namespace ownership, node constraints, and deployment/change approvals.
7. Run read-only tests and monitor node-level audits safely.
8. Alert when host source paths change, container images change, or mount scope expands.

## 18. Kubernetes ConfigMap, Secret, and Projected Volumes

### 18.1. Replacing Host Config Binds with Kubernetes Objects Where Appropriate

Suppose an app needs a non-secret `settings.yaml`. ConfigMap is the standard way to distribute config per namespace/release policy:

~~~yaml
# Hypothetical ConfigMap in namespace demo.
apiVersion: v1
kind: ConfigMap
metadata:
  name: report-settings
  namespace: demo
data:
  settings.yaml: |
    mode: safe
    logLevel: info
~~~

And volume mount in the Pod:

~~~yaml
volumes:
  - name: settings
    configMap:
      name: report-settings
      items:
        - key: settings.yaml
          path: settings.yaml
containers:
  - name: app
    volumeMounts:
      - name: settings
        mountPath: /app/config
        readOnly: true
~~~

These YAML snippets **are fragments of two different resources**, not a complete manifest. With Kubernetes ConfigMap/Secret/projected volumes, files are provided read-only; do not use them as places for the app to write state.

### 18.2. A Secret Is Not Just a Base64 ConfigMap

Kubernetes Secrets hold more sensitive data than ConfigMaps, yet **base64 in YAML is encoding, not encryption**. Require minimal RBAC on the Secret API, etcd encryption at rest where supported, admission restrictions, secret provenance/rotation, and protection of Pod/exec/log read access.

**RO mounts do not stop leaks**: any process authorized to read a secret file can send contents out via egress or logs. For workloads not needing a Kubernetes API token, consider `automountServiceAccountToken: false` and expose only required Secret keys.

### 18.3. Mount Only Exact Required Keys

If a Secret contains multiple keys, select via `items` to restrict presented files:

~~~yaml
# Pod volume fragment; Secret must exist and be validly provisioned.
volumes:
  - name: db-auth
    secret:
      secretName: orders-db-credentials
      items:
        - key: client-cert.pem
          path: client-cert.pem
        - key: client-key.pem
          path: client-key.pem
containers:
  - name: app
    volumeMounts:
      - name: db-auth
        mountPath: /run/secrets/orders-db
        readOnly: true
~~~

However, if the workload has permission to get the entire Secret via the Kubernetes API or mount other Secrets, `items` alone does not form a reliable permission boundary. Restrict API permissions, Secret scope, service identities, and Secret contents across the namespace.

### 18.4. `subPath` and ConfigMap/Secret Updates

`subPath` mounts a subpath of a volume to a specific target, yet **ConfigMap/Secret files mounted via `subPath` do not receive automatic updates like standard projected volumes**, per Kubernetes documentation. Applications need reload/versioned rollouts rather than expecting `subPath` contents to refresh automatically.

This is also a sensitive surface due to historical symlink/path traversal vulnerabilities in `subPath` that were patched across versions. Keep kubelet/runtime/CSI versions supported, avoid user-controlled `subPath` unless needed, and follow PSS/admission.

### 18.5. Secrets Store CSI Driver and External Secret Backends

A CSI driver can mount data from an external secret manager into a Pod, with optional auto-rotation or syncing depending on provider/version. Evaluate:

- What scope does the workload identity used to fetch secrets have?
- What UID/mode do read-only files receive, and can contents update on rotation?
- Are secrets synced into Kubernetes Secrets/etcd, increasing blast radius?
- During provider outages, how do Pod startup/restarts behave?
- Does the app handle reload/rotation safely?

Never mount secret-manager admin credentials into a Pod to fetch many secrets itself. A mount's `readOnly` flag cannot compensate for overly broad backend IAM.

## 19. PersistentVolume and PVC: Access Modes Differ from Mount Options

### 19.1. Common Access Modes

| Access Mode | Meaning for Usability |
|---|---|
| `ReadWriteOnce (RWO)` | Mounted read-write by **one node** at a time per driver support; multiple Pods on the same node possible |
| `ReadOnlyMany (ROX)` | Mounted read-only by multiple nodes per storage driver capability |
| `ReadWriteMany (RWX)` | Mounted read-write by multiple nodes per driver capability |
| `ReadWriteOncePod (RWOP)` | Only a single Pod can use a PVC read-write at a time if CSI/support allows |

These are **access/attach modes**, not a list of immutability guarantees or an independent authorization mechanism. Kubernetes docs note that access modes are not a write-prevention policy once a volume is mounted; inspect `volumeMounts.readOnly`, backend exports/mount options, and CSI behavior.

### 19.2. A PVC Can Be Mounted RO for a Consumer

~~~yaml
# Fragment of Pod spec; PVC report-data must exist.
spec:
  containers:
    - name: report-viewer
      image: registry.example.invalid/team/report-viewer@sha256:REPLACE_WITH_DIGEST
      volumeMounts:
        - name: report-data
          mountPath: /reports
          readOnly: true
  volumes:
    - name: report-data
      persistentVolumeClaim:
        claimName: report-data
        readOnly: true
~~~

`readOnly: true` on the `persistentVolumeClaim` volume source or `volumeMounts` behaves per API/runtime/plugin; policies must verify effective mount/driver behavior rather than inferring from `ReadOnlyMany` alone. This is a fragment lacking full metadata/namespace.

### 19.3. Sharing an RWX PVC Across Services

A shared RWX PVC lets multiple workloads read/write the same data (if backend and credentials permit). If one service only needs to read, **mount it read-only** and consider separate access/identities on the storage backend. Another authorized actor can still write, and readers will observe changing data.

### 19.4. Do Not Trust Source Paths in a PV Like an Immutable Artifact Repo

A PV may point to an NFS export, CSI volume, snapshot, or disk; immutability/rollback depends on the backend. Kubernetes metadata objects do not guarantee underlying file contents never change. For critical inputs, checksums/signatures/versioned snapshots add essential assurance.

### 19.5. PV/PVC Policies for Multi-Tenant Environments

- Namespace/RBAC restricts who creates PVCs and who modifies workloads to attach PVCs.
- CSI storage classes and volume topologies aligned with tenants/trust zones.
- Access modes and mount options matched to workloads.
- Encryption at rest/in transit and backend authentication, not just Kubernetes flags.
- Tested snapshots/backups/restores with retention and owners.
- Avoid unapproved cross-tenant mounts/copies.

## 20. NFS, SMB, and Remote Volumes: Client RO Is Not Server RO

### 20.1. Key Distinction

~~~text
Container -- RO mount --> Node client mount --> Network --> NFS/SMB server
                                                  |
                                          Export/share policy
                                                  |
                                            Backing storage
~~~

If a Pod mounts NFS read-only, another actor with RW access on the export or storage backend can still alter data. Conversely, a server-side read-only export can block more write paths, depending on identity/policy.

### 20.2. Threat Model

| Surface | Risk | Control |
|---|---|---|
| NFS export path | Client reaches more data than required | Per-service subdirectories/exports, allowlisted clients |
| NFS identity/UID mapping | Mismatched client/root identity mapping | Root squashing/authorization and proper UID/GID |
| SMB credentials | Single shared account holds excessive share rights | Per-workload service credentials, secret rotation |
| Transport | Traffic/certificates can be sniffed/spoofed | Network encryption/Kerberos/SMB encryption/TLS per backend |
| Shared RW source | External actor modifies contents | Server-side ACLs, snapshots, integrity checks |
| Stale cache | File changes do not appear immediately | Cache coherency/reload semantics and tests |
| Availability | Storage server outage breaks app | Timeouts/retries, offline mode/restore plans |

**Do not infer from "mounted `:ro`" that the NFS server definitely exports RO or forbids all other writers.**

### 20.3. Data in Transit and Backups

Read-only does not encrypt read streams. For sensitive data on network storage, use transport encryption and authenticated endpoints supported by the backend. Snapshots/backups require separate integrity/retention; RO mounts do not replace recovery against ransomware or misconfigurations.

### 20.4. Mount Options Like `nodev,nosuid,noexec`

Additional mount flags can reduce certain risks:

- `nodev`: do not interpret device special files as devices on that filesystem.
- `nosuid`: restricts setuid/setgid or file capabilities depending on kernel/platform.
- `noexec`: prevents direct execution of binaries from the mount per VFS semantics.

**Do not treat `noexec` as blocking all script execution**: an interpreter sitting on an executable filesystem can still read/run file contents if permissions allow. Configuring these options depends on the volume driver, Kubernetes StorageClass/PV `mountOptions`, container runtime, and OS. Do not enable arbitrarily on filesystems needing binary execution without testing.

## 21. Admission and Policy-as-Code for Mount Scope

### 21.1. Configurations That Should Be Flagged

| Indicator | Why Inspect? |
|---|---|
| Docker `--privileged` + host RW bind | Can manipulate host with very broad privileges |
| Docker socket bind, even `:ro` | Docker API can still accept mutating operations |
| `hostPath` `/`, `/etc`, `/var/lib/kubelet`, or sensitive paths | Exposes host configs, tokens/volumes |
| Kubernetes `hostPath` outside approved agents | Crosses node/container boundary |
| `volumeMount` missing `readOnly: true` for read-only consumer | Allows writes through mount if source permits |
| Unjustified `mountPropagation: Bidirectional` | Can propagate mounts onto host |
| `readOnlyRootFilesystem: false` on stateless releases | Widens mutable filesystem surface |
| Sharing one RWX PVC across multiple trust zones | Lateral modification/cross-tenant access |
| Overly broad Secret mounts, unnecessary API token auto-mount | Increases exposed data/credentials upon app compromise |
| Mount source from untrusted workspace/PR | Symlink/path substitution, tampered configs/build inputs |

### 21.2. Policy Intent (Pseudocode)

~~~yaml
# NOT Pod/OPA/Kyverno API; must be mapped to a concrete engine.
mountSecurityPolicy:
  defaultRootFilesystem: readOnly
  allowPersistentWriteOnlyAt:
    - /var/lib/app-data
  allowScratchWriteOnlyAt:
    - /tmp
    - /run
  disallowHostPaths:
    - /
    - /etc
    - /root
    - /var/run/docker.sock
    - /var/lib/kubelet
  denyUnapprovedHostPath: true
  denyBidirectionalMountPropagation: true
  requireReadOnlyForConfigMounts: true
  requireSecretScopeAndOwner: true
  requireNonRootAndCapabilityReview: true
  requireNegativeWriteTests: true
~~~

`allowPersistentWriteOnlyAt` in the example marks where the app **may need a writable persistent mount**, not an executable API config. **A YAML policy intent does not enforce itself**; it requires a policy engine, runtime admission, RBAC, and tests matching the environment.

### 21.3. Kubernetes Pod Security Admission

Pod Security Admission enforces Baseline/Restricted via namespace labels, yet do not assume the `Restricted` profile checks every flag such as `readOnlyRootFilesystem` across all versions. Check the exact Pod Security Standards specification. Add custom policies if the organization requires:

- Rootfs must be RO for stateless workloads.
- Only specific volumes/targets permitted RW.
- No mounting out-of-scope Kubernetes Secrets.
- No `subPath` from untrusted inputs.
- No attaching Docker/containerd sockets.

### 21.4. Separate Pod Editing Rights from Secret/PVC Read Rights

Even if a user lacks direct `get secrets`, if they can create Pods mounting a valid Secret in the namespace or exec/read Pod contents, they may have an access path depending on RBAC/admission. Restrict who can create workloads in namespaces holding sensitive secrets, enforce policies on allowed Secret/PVC refs, and review service accounts.

### 21.5. Do Not Substitute Image Provenance for Filesystem Policy

A signed and scanned image does not prove `hostPath` or runtime mounts are safe. Protecting build-time artifacts and granting runtime volumes are **two separate layers**. Release/admission policies must check both image trust and mount configuration.

## 22. Auditing Mounts: Inspect Both Config and Actual State

### 22.1. `docker inspect`

~~~bash
# Existing lab container named lab-ro-reader; read-only.
docker inspect lab-ro-reader --format '{{json .Mounts}}'
docker inspect lab-ro-reader --format '{{json .HostConfig.Binds}}'
docker inspect lab-ro-reader --format '{{json .HostConfig.ReadonlyRootfs}}'
docker inspect lab-ro-reader --format '{{json .HostConfig.Privileged}}'
~~~

**Note:** `Mounts` in `inspect` shows what Docker configured at inspection time, yet does not prove every process/capability/LSM and nested mount is enforced. For complex filesystems, also inspect runtime `mountinfo` inside an authorized container.

### 22.2. Reading `mountinfo` Inside the Container

~~~bash
# Read-only if lab container has /proc and exec access.
docker exec lab-ro-reader cat /proc/self/mountinfo

# If the mount tool exists:
docker exec lab-ro-reader mount
~~~

`mountinfo` lists mount IDs, mount points, filesystem types/options, and optional propagation fields. Path formatting/escaping can be tricky; filter by exact mount target and do not mistake rootfs `ro` for target RO when nested mounts exist.

### 22.3. Kubernetes Resource Audit

~~~bash
# Read-only; demo namespace with granted permissions.
kubectl -n demo get pods -o yaml
kubectl -n demo get deployments -o yaml
kubectl -n demo get pvc
kubectl -n demo describe pod report-reader-demo
~~~

Inspect all `volumes`, `volumeMounts` across `containers`, `initContainers`, and `ephemeralContainers`, along with `hostPath`, `subPath`, `mountPropagation`, `readOnlyRootFilesystem`, `fsGroup`, and admission audits. For controllers, observe actual Pods rather than only old Git manifest templates.

### 22.4. CSI and Backend Audit

For remote CSI, verify:

- CSI driver/node plugin versions and support flags.
- PV/PVC access modes, `mountOptions`, StorageClass, and reclaim policy.
- Backend ACL/IAM, encryption, and actual read-only export/volume capability.
- Mount error/event logs, UID/GID/SELinux labels.
- Snapshot/backup/quota health.

Do not infer from `PVC Bound` that permissions/isolation are already correct.

## 23. Proper Verification: Read Succeeds, Write Denied

### 23.1. Two Types of Evidence Must Go Together

1. **Positive test:** Process with production UID/GID can read the required file.
2. **Negative test:** That process cannot write/rename/delete/create on the RO mount.

If you only test denied writes while reads also fail due to DAC or missing files, you have not proven the configuration works as intended. If you only test read success without write denial, you have not proven the mount is effectively RO.

### 23.2. Distinguishing `EROFS` and `EACCES`

When attempting a write:

- `Read-only file system` usually corresponds to `EROFS`, indicating the mount/filesystem disallows writes.
- `Permission denied` usually corresponds to `EACCES`/`EPERM` from DAC/LSM/other checks.

Messages can vary by shell/tool/runtime. Do not rely on a single stderr line; combine `inspect`/mountinfo, process identity, and actual host outcomes. Both block writes, but via different mechanisms.

### 23.3. Test Only on Disposable Files

Never test `rm -rf`, `chown -R`, or writing into production directories to verify RO enforcement. Create a test file in a sandbox source you own; verify hashes/contents before and after. Sample data must be non-sensitive.

### 23.4. Extended Test Scenarios

| Case | Check Needed |
|---|---|
| Read-only rootfs + tmpfs | Rootfs write blocked, tmpfs scratch writable |
| Projected ConfigMap/Secret | App reads approved keys; cannot modify projection from Pod |
| Bind directory with nested mounts | Submounts RO/excluded per policy |
| Host source changed externally | How reader updates, reload/version integrity? |
| Multi-container Pod | Containers not needing writes have no RW mount |
| Privileged/system agent | Scoped exception and justified mount propagation |
| RO PVC consumer | Actual readonly mount and backend permissions right |
| Path through symlink | Resolved source path stays within allowlist |
| Docker socket `:ro` | **Outright blocked by policy** when unneeded; never run destructive API tests |

## 24. Scenario 1 — Reading One CSV Yet Exposing Host Backups

An app only needs `/srv/reports/customer-summary.csv`, yet an old CI template mounts `/srv:/data:ro`. When the container is compromised, the attacker reads `/srv/backups` containing customer metadata despite being unable to write to the source.

**Attack path:**

~~~text
Vulnerable app
   -> read /data/backups
   -> exfiltration over outbound HTTPS
   -> loss of confidentiality despite bind :ro
~~~

**Risk mitigation:**

1. Specify the exact source file; never mount parent `/srv`.
2. Separate backups into a different storage identity/trust zone; readable files must not reside under the app's mounted tree.
3. Set non-root processes and DAC/ACLs, protecting host sources.
4. Restrict egress; use logs/alerts for anomalies and data access monitoring where appropriate.
5. Rebuild/deploy the new config and verify actual mounts; if exfiltration occurred, run incident response for exposed data and credentials.

**Lesson:** `ro` reduces data tampering; it does not prevent exfiltrating data the process is permitted to read.

## 25. Scenario 2 — One RW Volume Shared Between Web App and Backup Tool

Two containers use the same named volume `orders-data`:

~~~text
web-app  -> orders-data (RW)
backup   -> orders-data (RW)
~~~

The backup tool only needs to read for snapshots yet was granted RW. If the backup tool or its image is compromised, an attacker can modify source data, corrupt backups, or delete state.

**Better design:**

~~~text
web-app     -> orders-data (RW, app owner, controlled)
backup-tool -> orders-data (RO, non-root backup process)
backup-out  -> separate backup destination (RW, write-only policy where supported)
~~~

**Limitation:** Reading an actively updated database directory does not guarantee a consistent snapshot. Backups must use database-consistent snapshots or supported backup APIs, version pinning, integrity verification, and restore tests. An RO mount only stops the backup tool from writing to the source, not guaranteeing a valid backup.

## 26. Scenario 3 — Kubernetes `hostPath` for Collecting Logs

A log collector Pod is granted:

~~~yaml
# Risky fragment: illustrative only, do not deploy.
volumes:
  - name: node-root
    hostPath:
      path: /
      type: Directory
containers:
  - name: collector
    volumeMounts:
      - name: node-root
        mountPath: /host
        readOnly: true
~~~

The collector can read many host files beyond logs, including configs and sensitive paths if DAC/LSM allow. Even though RO, source scope is far too broad.

**Remediation:** Prefer log collection APIs/CRI log streams or mount only the approved log directory read-only, restrict node-agent deployment, and avoid granting unnecessary Kubernetes/container runtime sockets. Under Pod Security Standards, `hostPath` requires an exception with an owner/approval and security controls; a user-facing app should never receive an exception for debugging.

## 27. Runbook When Overly Broad Mounts or Unauthorized Writes Are Suspected

### 27.1. Warning Signs

- `docker inspect` shows an RW bind on a host directory meant to be read-only.
- New Pod deployment introduces `hostPath: /` or `/var/run/docker.sock`.
- Audits detect config/certificate/backup changes coinciding with a container compromise.
- A container reads files outside its application scope.
- An app unexpectedly holds `CAP_SYS_ADMIN`/`privileged` alongside `Bidirectional` mount propagation.
- An NFS/CSI volume is attached RW to a read-only consumer workload.
- A new image/script mounts source paths from a CI workspace controlled by untrusted pull requests.
- A backup service attaches production data RW without write justification.

### 27.2. Response Procedure

1. **Verify facts:** Container/Pod ID, image digest, runtime, node, mount type/source/target, RW flag, propagation, UID/GID, and effective capabilities.
2. **Identify owner/source:** Data owner, storage/host owner, workload/service account, approval origin, and when the mount was added.
3. **Assess data scope:** Which files are readable; are credentials/backups/other tenants present; do nested mounts or symlinks expand scope?
4. **Assess write paths:** Container RW mounts, host writers, other Pods/containers, CSI exports, Docker sockets, or privileged daemon APIs.
5. **Preserve evidence:** Manifests, `docker inspect`, audit logs, file hashes, timestamps, volume/snapshot states, and alerts. Never run `rm -rf` or `chown -R` as a "quick fix".
6. **Contain by severity:** Stop/replace workload, block egress, revoke leaked credentials, reduce storage IAM, quarantine image, or isolate network per incident commander.
7. **Restore integrity:** Restore configs/data from verified sources, use validated checksums/snapshots, verify signed artifacts and backup integrity.
8. **Fix configuration:** Remove unnecessary `hostPath`/daemon sockets, narrow source paths, apply RO mounts, non-root/LSM, separate RW data volumes.
9. **Regression test:** Read allowed, write denied, out-of-scope unreadable, workload functional, backend access valid, logs/audits complete.
10. **System-wide sweep:** Find similar templates/CI/manifests, update policy-as-code, revoke temporary exceptions, postmortem with owner/deadline.

### 27.3. Evidence Record

~~~text
incident_id:         <internal-ID>
observed_at:         <UTC-RFC3339>
environment:         <host/cluster/namespace>
workload:            <container-ID or Pod UID>
image_digest:        sha256:<actual-digest>
mount_type:          bind | volume | tmpfs | PVC | CSI | hostPath
source:              <sanitized-source>
target:              <container-path>
effective_rw:        true | false | unknown
recursive_mounts:    <count/paths if relevant>
propagation:         rprivate | rslave | rshared | ...
process_identity:    <UID/GID; privileges>
data_classification: <public/internal/confidential/restricted>
owner:               <team>
confirmed_exposure:  <read/write/exfiltration/unknown>
containment:         <action/approver>
verification:        <allowed/denied tests and evidence>
next_review:         <time/owner>
~~~

**Never write sensitive file contents or secret values into the evidence record.** If forensic file copies are needed, use a store with ACLs/retention and chain-of-custody procedures.

## 28. Guided Practice Labs

> **General safety:** The labs below run only on a **Linux Docker Engine/Kubernetes sandbox** or tabletop. Never run on shared hosts without authorization and allocated lab resources/names. Illustrative container images/tags must be instructor-approved or pinned by digest from a trusted registry. Write tests only touch disposable files created by the lab itself; never modify/delete out-of-scope host files. Examples may differ on Docker Desktop, rootless, remote daemons, SELinux, and CSI drivers.

### Lab A — Create Sample Data and Bind Read-Only

**Objective:** Prove a reader can read a file yet cannot create new files through an RO bind mount.

On a **dedicated Linux Docker lab host**:

~~~bash
# Run in the sandbox host shell. Never use real data directories.
LAB_ROOT="$(mktemp -d /tmp/readonly-mount-lab.XXXXXX)"
mkdir -p "$LAB_ROOT/input"
printf 'id,value\n1,approved\n' > "$LAB_ROOT/input/sample.csv"
chmod 755 "$LAB_ROOT" "$LAB_ROOT/input"
chmod 644 "$LAB_ROOT/input/sample.csv"

docker run --rm \
  --mount type=bind,source="$LAB_ROOT/input",target=/input,readonly \
  busybox:1.36.1 sh -c '
    echo "READ TEST:"
    cat /input/sample.csv
    echo "WRITE TEST (must fail):"
    if touch /input/should-not-exist; then
      echo "FAIL: unexpected write"; exit 1
    else
      echo "PASS: write denied"
    fi
  '
~~~

**PASS criteria:**

- Sample data prints accurately.
- `touch` inside `/input` is denied.
- On host `$LAB_ROOT/input`, `should-not-exist` does not appear.
- No host source paths outside the temporary directory are shared.

**Note:** Apply `chmod` **only to lab-created directories/files** to ensure the reader can access them. If the sandbox has userns/rootless/SELinux differences, inspect permissions rather than chmodding other paths. Delete the temporary directory only after confirming you created it and no process is using it; never run cleanup with an empty/unchecked path.

### Lab B — Verify Data Is Truly RO

On a Docker lab with a running container `lab-ro-reader` created by the learner:

~~~bash
docker inspect lab-ro-reader --format '{{json .Mounts}}'
docker inspect lab-ro-reader --format '{{json .HostConfig.ReadonlyRootfs}}'
docker exec lab-ro-reader cat /proc/self/mountinfo
~~~

**Tasks:**

1. Read `Source`/`Destination`/`Type`/`RW`/`Propagation`.
2. Locate the exact mount target in `mountinfo`.
3. If rootfs is RW while the bind is RO, is that a contradiction?
4. Build a table comparing "observed mount" vs. "expected policy".

**Guided answer:** Rootfs and bind RO are separate flags; `RW:false` on one mount does not prevent writes to other paths. A `mountinfo` record can be obscured by nested mounts; verify the real source and full tree.

### Lab C — `--read-only` Rootfs with tmpfs

~~~bash
# Linux Docker lab, no host data attached.
docker run --rm \
  --read-only \
  --tmpfs /tmp:rw,nosuid,noexec,size=16m \
  busybox:1.36.1 sh -c '
    if touch /root/should-fail; then echo "FAIL: rootfs writable"; exit 1; fi
    echo "scratch OK" > /tmp/ok
    cat /tmp/ok
  '
~~~

**Questions:**

1. Why is writing to `/root` denied while `/tmp` remains writable?
2. Does `/tmp/ok` persist across container restarts?
3. If the app needs `/var/lib/app` persistent RW, what should be added without turning the whole rootfs RW?
4. What do `nosuid,noexec` mean and what is the limitation of `noexec`?

**Answer:** `--read-only` applies to rootfs while `/tmp` is a separate writable tmpfs; tmpfs data does not persist past the container lifecycle upon stop. For persistent state, use a dedicated named volume/PVC with explicit permissions rather than opening the entire filesystem.

### Lab D — Comparing `-v` and `--mount` When Source Does Not Exist

**Analyze on paper before executing, because it has a directory-creation side effect.**

~~~bash
# DO NOT RUN ON A REAL HOST.
docker run --rm -v /tmp/missing-demo:/input:ro busybox:1.36.1 ls /input
docker run --rm --mount type=bind,source=/tmp/missing-demo,target=/input,readonly \
  busybox:1.36.1 ls /input
~~~

**Task:** Predict behavior when `/tmp/missing-demo` does not exist yet, identify the difference, and explain how path typos mislead operators into thinking data is present. For real tests, use independent fresh names per command on a sandbox host you manage.

**Answer:** `-v` syntax can auto-create missing host directories; `--mount type=bind` in Docker normally errors if the source is missing. For safe labs, verify existence, file type, owner, and use `--mount`.

### Lab E — Narrowing Scope from Parent Directory to a Single File

Given a **hypothetical** host tree:

~~~text
/srv/project/
  exports/approved.csv
  backups/customer-raw.tar
  secret/private-key.pem
~~~

Two options:

~~~text
A: source=/srv/project, target=/data, readonly
B: source=/srv/project/exports/approved.csv,
   target=/app/input/approved.csv, readonly
~~~

**Requirements:**

1. For A/B, which files can appear inside the container?
2. Why is A still dangerous even with `readonly`?
3. If the process needs only the CSV, choose B and list additional controls needed.
4. If a host writer alters the CSV after mount, does RO detect tampering?

**Answer:** A exposes the entire tree including backups/secrets (if permissions allow); B restricts to only the required file. B still needs file integrity/ownership, non-root, network egress control, and source resolved-path checks; RO does not confirm the source is immutable.

### Lab F — Identifying the Docker Socket RO Anti-Pattern

A Compose manifest contains:

~~~yaml
services:
  helper:
    image: registry.example.invalid/team/helper:demo
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
~~~

**Tasks:**

1. Explain why the author thought `:ro` was safe.
2. Describe control capabilities arising when a client connects to the socket.
3. Propose at least two alternatives eliminating the socket mount.
4. Write a policy rule forbidding application workloads from attaching Docker/containerd sockets.
5. State why you **must not** run Docker API calls to spawn a privileged container to prove the risk.

**Answer:** The socket is an API endpoint; RO bind does not block connecting/sending requests. Separate builder services with narrow permissions, use trusted build pipelines/remote build APIs with fine-grained authz, or remove the Docker daemon dependency. Prove via source path/policy review rather than exploiting the API.

### Lab G — Recursive Read-Only and Nested Mounts

~~~text
Host /srv/lab/input/
  data.csv
  external/   <-- a separately mounted filesystem underneath
      archive.tar
~~~

**Questions:**

1. What can a default recursive bind expose?
2. Why might top-level `:ro` on older kernels be insufficient for submounts?
3. When should `bind-recursive=disabled` or `bind-recursive=readonly` be considered?
4. How are kernel compatibility and the effective mount tree verified?

**Hint:** Inspect `findmnt -R`/mountinfo and Docker docs; do not attach real external disks. `bind-recursive=readonly` depends on modern kernels; a source path containing no nested mounts is less surprising when recursive visibility is unnecessary.

### Lab H — Mount Propagation and Privileged Agents

Three services:

~~~text
web-api:       only reads config files; needs no new mounts.
log-agent:     needs to see certain newly created host mounts.
node-storage:  responsible for managing host volumes.
~~~

**Task:** Select appropriate `None`/`HostToContainer`/`Bidirectional` in Kubernetes per use case. State the risks if `web-api` receives `Bidirectional`, and what permissions/policies are required for the node storage agent.

**Guided answer:** Web API defaults to `None`; log agent may require `HostToContainer` after review; node storage agent, if genuinely requiring bidirectional, must be isolated, have approved privileged/host access, audited, and run on dedicated nodes. Mount propagation does not resolve per-mount read/write permissions.

### Lab I — Kubernetes `readOnlyRootFilesystem` and `volumeMount`

Read the Pod manifest in Section 16 and answer:

1. Is the container rootfs read-only?
2. Is `input-config` mounted read-only on the container or on the ConfigMap source?
3. Why can the app still write to `/tmp`?
4. If adding a sidecar mounting `scratch` read-only, does the sidecar affect the API's ability to write to `scratch`?
5. Which credential type does `automountServiceAccountToken: false` reduce?
6. If the app needs to write state via PVC, which target should be writable?

**Answer:** Rootfs is RO for the `reader` container; ConfigMap projected files and mount are read-only, and `/tmp` is a separate writable `emptyDir`. Per-container mount options can differ; service account API tokens are omitted when unneeded, yet data volume permissions still require control.

### Lab J — ConfigMap `subPath` and Rotation

A Pod mounts `settings.yaml` from a ConfigMap using `subPath`. The admin updates the ConfigMap in the API, yet the app continues reading the old value.

**Tasks:**

1. Explain the difference between a normal projected volume and `subPath`.
2. Propose a safe rollout/reload strategy for versioned config.
3. Design an integrity check between source and mounted file.
4. Why should you not edit the file directly inside the Pod to fix it?
5. Check kubelet/runtime patch levels and security advisories regarding `subPath`.

**Answer:** ConfigMaps/Secrets using `subPath` are not updated automatically like normal projected volumes. Use rollouts/restarts or another supported design, verify app config reloads; Pods mount RO and updates flow through the control plane/CI.

### Lab K — PVC RWO, ROX, RWX, and Per-Container `readOnly`

Given:

~~~text
PVC orders-data: ReadWriteOnce
app container:   /var/lib/orders read-write
report viewer:   /reports read-only
backup job:      read-only on same PVC, if scheduling/driver supports
~~~

**Questions:**

1. Does RWO mean only one Pod can use the PVC?
2. If report viewer mounts RO, can the app still modify data?
3. Does ROX access mode prove immutable data?
4. When is RWOP more suitable than RWO?
5. How do you ensure a consistent backup?

**Answer:** RWO normally limits read-write attachment to one **node**, allowing multiple Pods on the same node; RWOP restricts to one Pod where CSI supports it. RO consumers do not block app/host/backend writers; ROX is an access capability, not proof of immutability. Use appropriate snapshots/database backup methods and restore tests.

### Lab L — SELinux and Non-Root Permission Denied

A Pod/Container runs as UID 10001; volume source is owned by UID 0 mode `0600`; mounted RO. The app cannot read the file.

**Tasks:**

1. Distinguish a read-only mount from DAC permissions.
2. Why does changing to `readOnly: false` not solve the read error?
3. If SELinux is enabled, what else must be checked?
4. Design secure provisioning of file mode/owner/secret injection.
5. Why must you never run `chmod -R 777` or `chcon -R` on sensitive host directories?

**Answer:** The app is denied reads by DAC/ACL/LSM, not necessarily `ro`. Grant matching UID/GID/supplemental groups or projected secret modes via proper storage mechanisms; never loosen source permissions indiscriminately or disable SELinux.

### Lab M — NFS Share and Two Writers

A report-viewer Pod attaches an NFS export read-only, while another ETL job mounts RW and writes the same file. The report viewer sees values change shortly afterward.

**Task:** Explain why this does not violate the viewer's RO mount. Propose versioned immutable datasets/snapshots, checksums, export ACLs, backups, and cache/reload strategies.

**Answer:** RO applies only to the viewer's write path, not locking the source against other actors. When consistency is required, use snapshots/versioned data or protocol locking/transactional app logic rather than relying on RO flags.

### Lab N — Auditing a Pod with an Overly Broad `hostPath`

A team submits the manifest:

~~~yaml
volumes:
  - name: node
    hostPath:
      path: /
      type: Directory
containers:
  - name: metrics
    securityContext:
      privileged: true
    volumeMounts:
      - name: node
        mountPath: /host
        readOnly: true
~~~

**Tasks:**

1. Rate the risk level and describe host data that could be exposed.
2. Why does `readOnly: true` not reduce the risk of reading secrets?
3. Point out Pod Security Baseline/Restricted violations regarding `hostPath` and `privileged`.
4. Propose an alternative agent design or a narrower mount source.
5. Write a policy test denying `hostPath: /` and privileged workloads.

**Answer:** High risk, must be blocked in app namespaces; if a node-agent genuinely needs access, run in a trusted system namespace with a strict policy exception, dedicated node permissions, read-only narrowed paths, and audits. Never turn exceptions into cluster-wide allowances.

### Lab O — Tabletop Data Integrity Incident

Scenario:

~~~text
08:00 Report service application is mounted with /srv/company:ro.
08:20 Pod/service is compromised; outbound HTTPS surges.
08:30 Host backup file checksum differs from baseline.
08:45 Another batch job has RW permissions on /srv/company.
09:00 Team suspects the RO mount was bypassed.
~~~

**Team tasks:**

1. Distinguish data exfiltration via read access from data modification by another writer.
2. Collect evidence: `mountinfo`, Docker/Kubernetes manifests, host audits, hashes, storage backend access.
3. Propose a timeline and two competing hypotheses.
4. Contain read/exfiltration paths and write capability without destroying forensics.
5. Design a new source scope mounting only the needed file, RO, non-root, storage writer controls, and egress policies.
6. Test read succeeds / write denies / unauthorized files invisible.
7. Document owner, rollback, snapshot restore, secrets rotation, and postmortem.

**Outputs:** Trust boundary diagram, affected data table, evidence manifest, decision log, remediated configuration, and test evidence.

## 29. Misconceptions to Eliminate

| Misconception | Accurate Understanding |
|---|---|
| "Mounting `:ro` means the container cannot read sensitive data." | RO only blocks writes through that mount, not reads/exfiltration. |
| "Mounting all of `/etc` RO is safe because it cannot edit the host." | Can still read certificates/secrets/config files per permissions. |
| "Attaching one file safely equals mounting the whole parent dir RO." | Parent may contain other data and nested mounts. |
| "`--read-only` makes every volume mount automatically read-only." | Rootfs and each mount have separate flags; volumes/tmpfs can remain RW. |
| "`volumeMounts[].readOnly` makes the PVC/host source immutable." | Other actors can write to the source via RW paths and readers see changes. |
| "`ReadOnlyMany` is an encryption or integrity mechanism." | ROX is an access mode/storage capability, not encryption or provenance. |
| "RWO means only one single Pod can use the volume." | RWO relates to one node; multiple Pods on that node possible; RWOP differs. |
| "`readOnlyRootFilesystem: true` makes apps unable to write to `/tmp`." | An RW-mounted `emptyDir` or tmpfs remains writable. |
| "Turning off writes everywhere is the fastest way to secure containers." | Workloads have real scratch/state needs; partition narrow RW areas and test. |
| "`--mount` and `-v` always behave identically when source is missing." | `-v` can create missing host dirs; bind `--mount` normally errors if source missing. |
| "`EXPOSE`/Dockerfile determines mounts." | Mounts are runtime configuration, not defined by image build metadata. |
| "File mode `0644` proves a bind mount is writable." | Mode bits and mount `ro/rw` are distinct inspection layers. |
| "`chmod 444` replaces bind `:ro`." | DAC/ownership/capabilities and mount-level readonly differ. |
| "UID 0 inside a container is always host root." | Userns/rootless mappings can differ; check actual configuration. |
| "Running non-root protects all RO-mounted data." | Non-root still reads data permitted by DAC/ACL/LSM. |
| "An RO mount snapshots data at a point in time." | Host/other writers can still alter the source; does not pin versions. |
| "An RO file bind always auto-updates when the host atomically replaces it." | Bind mount/inode/symlink semantics depend on replacement method and runtime. |
| "There are no nested mounts because the source is just one directory." | Directories can contain submounts; inspect the mount tree. |
| "`:ro` on every kernel guarantees nested mounts are also RO." | Recursive RO depends on kernel/runtime; older kernels can leave submounts writable. |
| "`bind-recursive=readonly` runs identically on all Docker versions." | Requires Docker/kernel support (Linux >= 5.12 for recursive RO per docs). |
| "`rshared` only improves visibility with no risk." | Propagation can spread mount events to hosts/peers in other trust boundaries. |
| "Mount propagation is the same as recursive bind." | Propagation handles future mount events; recursive bind covers existing nested mounts in source. |
| "Mounting `docker.sock:ro` cannot control the daemon." | UNIX socket API can still accept requests with broad authority. |
| "Switching socket mode to `ro` replaces Docker API authorization." | Must isolate or control API authority; avoid mounting sockets into apps. |
| "Unprivileged container means mounting host root `:ro` is safe." | Host file confidentiality remains at risk; mount scope is far too broad. |
| "`hostPath.type: Directory` guarantees the directory is non-sensitive." | Type only checks object kind, applying no allowlist/permissions. |
| "Kubernetes Baseline allows any read-only `hostPath`." | `hostPath` is forbidden in Pod Security Baseline/Restricted. |
| "Kubernetes `readOnlyRootFilesystem` and Docker `--read-only` are the same YAML field." | Same goal, different APIs: container `securityContext` field vs. CLI flag. |
| "A Kubernetes Pod only has one container so checking one mount suffices." | Must inspect init/sidecar/ephemeral containers, controllers, and volumes. |
| "ConfigMaps are places an app can write and push updates back to Kubernetes." | Projected ConfigMaps are read-only views; updates go through the control plane. |
| "Base64 Secrets equal strong encryption." | Base64 is encoding; requires RBAC, encryption/secret manager, and rotation. |
| "RO Secret mounts cannot be stolen." | Processes with read access can copy contents or leak via logs/egress. |
| "`subPath` files auto-update with new Secret/ConfigMap values." | `subPath` projections do not refresh like standard projected volumes. |
| "All CSI drivers enforce RO/RWX identically." | Mount/access/mode/propagation behavior depends on driver/backend/OS. |
| "PVC `Bound` proves the filesystem is secured." | `Bound` is only binding status; has not verified UID, mount flags, or backend IAM. |
| "Read-only NFS mount proves the NFS export has only one writer." | Server and other clients can still hold RW rights. |
| "RO volume backups guarantee consistent snapshots." | Databases require backup/snapshot-consistent mechanisms. |
| "`noexec` stops all script execution." | Interpreters on other filesystems can read and run file contents if readable. |
| "SELinux `:Z` should always be enabled on `Permission denied`." | Relabeling host sources can break apps/systems; verify paths first. |
| "`chmod -R 777` is a fast, safe storage permission fix." | Exposes data to many identities and breaks DAC; never use on sensitive host paths. |
| "Looking at `docker inspect` alone tells you a mount is strictly read-only." | Must inspect nested mounts, actual write denials, other writers, and kernel behavior. |
| "Running `rm -rf` is how to test read-only." | Dangerous and unnecessary; use disposable files and small operations. |
| "Read-only mounts prevent all supply-chain tampering." | Host/CI writers can alter sources; integrity/provenance and source permissions needed. |
| "Removing an RW mount from one Pod stops all other Pods from writing to the PVC." | Other containers/Pods have their own mount paths/identities. |
| "Pods not needing API tokens must still auto-mount ServiceAccount tokens." | Set `automountServiceAccountToken: false` when API access is unneeded. |
| "Container mounts only a single file so symlink/path-type checks aren't needed." | Source objects can be resolved/replaced out of scope if sources are unprotected. |
| "If the app can read, mount permissions must be right." | Negative write tests, scope reviews, owner, and identity verification are still required. |

## 30. Implementation and Acceptance Checklist

### 30.1. Source Path and Data Scope

- [ ] Clearly identify each mount's purpose: config, secret, input, scratch, logs, application state, or backup.
- [ ] Mount only the **smallest file or directory** needed; never mount a parent just for convenience.
- [ ] Never mount host root or directories containing unrelated sensitive configs/keys/logs.
- [ ] When using Docker binds, confirm source exists, has proper type/owner, and the daemon sees the right path.
- [ ] Inspect symlinks, hard links, host writer rights, and path substitution risks.
- [ ] Inventory nested mounts beneath the source and verify recursive behavior/RO.
- [ ] Registry/image sources are signed/scanned/provenance-checked; host mount configs also undergo security review.
- [ ] Never mount Docker/container-runtime/host-agent sockets into untrusted apps.
- [ ] Assign data classification to mounted sources and grant minimal read rights to the app.
- [ ] If the source can change at runtime, implement version/integrity verification/reload strategies.

### 30.2. Read-Only and Writable Boundaries

- [ ] Stateless application root filesystems configured read-only where compatible.
- [ ] Config/template/input files mounted RO and pointing only to needed sources.
- [ ] Writable paths classified into scratch, cache, logs, and persistent state rather than lumped into a host parent.
- [ ] Scratch uses tmpfs/`emptyDir` with quota/memory review where suitable.
- [ ] Persistent state uses dedicated volumes/PVCs with clear owner, backups, and access/retention.
- [ ] Per-container `volumeMounts` reviewed; never assume RO on one container applies to the whole Pod.
- [ ] Docker `--mount`/`:ro`/`--read-only` scopes understood accurately, never conflated.
- [ ] PV/PVC access modes used for their proper roles, not replacing actual mount read-only checks.
- [ ] Remote storage exports/ACLs and encryption at rest/in transit verified where needed.
- [ ] No unintended alternative write paths via other containers, host writers, or CSI.
- [ ] Bind mount recursion/propagation kept restricted; never enable `rshared`/`Bidirectional` unless mandatory.

### 30.3. Process Identity and Host Protections

- [ ] Container processes run non-root where supported, holding only required capabilities.
- [ ] User namespaces/rootless considered to reduce host-level privileges; mappings still verified.
- [ ] File DAC/ACL/UID/GID and parent directory traverse permissions aligned.
- [ ] SELinux/AppArmor profiles kept active, never disabled to fix mount errors.
- [ ] Never arbitrarily relabel host systems with `:z`/`:Z` or `chcon -R`.
- [ ] Never grant `CAP_SYS_ADMIN`/`--privileged` just to fix app file permissions.
- [ ] Docker socket/daemon credentials, host system paths, and cloud/K8s metadata protected.
- [ ] Network egress and logging controlled to reduce exfiltration of readable data.
- [ ] Linux mount flags like `nosuid,nodev,noexec` evaluated for exact use cases and real limitations.

### 30.4. Kubernetes Policies and Storage

- [ ] Pod `readOnlyRootFilesystem` reviewed per container, not only at Pod level.
- [ ] ConfigMap/Secret projections mounted read-only, scoped to required keys only.
- [ ] Workloads not needing Kubernetes API tokens disable auto-mounting where appropriate.
- [ ] Users/roles able to create Pods and reference Secrets/PVCs in namespaces are governed.
- [ ] `hostPath` blocked by PSS/admission for app namespaces; exceptions only for owned node agents.
- [ ] `subPath` used only when needed, accounting for update semantics and kernel/kubelet security patches.
- [ ] `mountPropagation` uses only required values; `Bidirectional` receives special security review.
- [ ] Volume mounts in sidecars/init/ephemeral containers all inspected.
- [ ] CSI driver/PV/PVC access, mount options, and backend permissions verified.
- [ ] Storage quotas, snapshots/backups/restores have owners and have been tested.
- [ ] Network policies/secret store IAM used to protect confidentiality beyond mount flags.

### 30.5. Testing and Operations

- [ ] Allowed-read tests run with real UID/GID/app identity.
- [ ] Denied-write tests run on **disposable files**, never altering production data.
- [ ] Docker/Kubernetes mount metadata and `mountinfo` inspected in authorized environments.
- [ ] Tested out-of-scope writes, nested mounts, symlink/source types, and policy versions.
- [ ] Distinguish `EROFS` from `EACCES`/`EPERM`; do not rush to open RW when DAC/LSM is the cause.
- [ ] Test application startup, reload, logs, and shutdown with a read-only rootfs.
- [ ] Test data consistency when sources are modified by other writers or backend snapshots update.
- [ ] Share sensitive data only with workloads/identities that genuinely require it.
- [ ] Monitoring alerts on RW host binds, sensitive `hostPath`, Docker socket mounts, and privilege escalation.
- [ ] Evidence of source-owner approvals and tickets retained for temporary exceptions.
- [ ] Periodic audits conducted on mount configurations and storage IAM drift.
- [ ] Incident response runbooks exist for overly broad mounts, accidental modifications, or secret exfiltration.
- [ ] Ensure cleanup/test scripts cannot accidentally delete data outside the sandbox.

## 31. Summary

**Read-only mounts and limiting shared directory scope** are two complementary decisions, not one:

1. **Limiting source scope** answers "what data can the container see?". Attach only the exact file/directory and avoid unnecessary host paths, secrets, and sockets.
2. **Mount RO permissions** answer "can the container write through this mount path?". It reduces tampering yet can still allow reading and exfiltration.
3. **Read-only rootfs** reduces the container filesystem area changeable at runtime. It does not forbid volumes/tmpfs mounted writable for legitimate needs.
4. **Sources still have owners and other writers.** RO does not equal immutable data; host/storage permissions, snapshots, signatures/checksums, audits, and backend controls are needed.
5. **Nested mounts, propagation, and path resolution** can expand the data surface unexpectedly. Inspect mount trees, avoid untrusted symlinks, and avoid `privileged`/`Bidirectional` unless necessary.
6. **In Kubernetes**, `readOnlyRootFilesystem`, `volumeMounts.readOnly`, PV/PVC access modes, and `hostPath` have distinct semantics; never substitute one flag for the remaining layers.
7. **Secrets and sockets are dangerous exceptions:** an RO Secret can still be stolen; an RO Docker socket can still grant API authority. Isolate identities and control paths.
8. **Verify with evidence:** Alongside manifests/inspect, test that the app reads the right files, writes are denied, out-of-scope files are invisible, check source integrity, and observe runtime state.

In **DEVSECOPS_CONTAINER_SECURITY**, the practical lesson is: **do not merely ask "Does this mount have `:ro`?"—ask "Why is the workload allowed to see that source, is any unneeded data present, do other write paths still exist, and have we proven the configuration is enforced at runtime?"**

## Official References

1. [Docker — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): `--mount`/`-v` syntax, read-only, bind recursion, propagation, SELinux.
2. [Docker — Volumes](https://docs.docker.com/engine/storage/volumes/): named volumes, lifecycles, and read-only mounts.
3. [Docker — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): ephemeral memory-backed storage and limitations.
4. [Docker — Docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--read-only`, `--tmpfs`, `--mount`, Linux capabilities, and runtime flags.
5. [Docker — Rootless mode](https://docs.docker.com/engine/security/rootless/): user namespace/daemon privileges and storage impact.
6. [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/): `emptyDir`, `hostPath`, ConfigMap/Secret volumes, `subPath`, and propagation.
7. [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PV/PVC, access modes, lifecycle, reclaim.
8. [Kubernetes — Ephemeral Volumes](https://kubernetes.io/docs/concepts/storage/ephemeral-volumes/): `emptyDir`/CSI ephemeral and lifecycles.
9. [Kubernetes — Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `runAsUser`, `readOnlyRootFilesystem`, `fsGroup`, SELinux.
10. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted requirements for `hostPath`, privileged, and workloads.
11. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforcing Pod Security Standards per namespace.
12. [Kubernetes — ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/): projected configuration files, volume semantics.
13. [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): Secret API/volumes, RBAC, and content protection.
14. [Kubernetes — Projected Volumes](https://kubernetes.io/docs/concepts/storage/projected-volumes/): combining multiple volume sources into a Pod.
15. [Secrets Store CSI Driver](https://secrets-store-csi-driver.sigs.k8s.io/): external secret stores, provider-dependent mounts/rotation.
16. [CNI — Container Network Interface](https://github.com/containernetworking/cni): network plugin context to consider alongside volumes/namespace security.
17. [Linux — mount_namespaces(7)](https://man7.org/linux/man-pages/man7/mount_namespaces.7.html): mount namespaces and propagation.
18. [Linux — mount(8)](https://man7.org/linux/man-pages/man8/mount.8.html): bind, recursive mount, readonly, options.
19. [Linux — path_resolution(7)](https://man7.org/linux/man-pages/man7/path_resolution.7.html): path traversal, symlinks, and resolution semantics.
20. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): practices for reducing container privileges and protecting hosts/images/runtimes.

> **Scope of applicability:** `bind-recursive` flags, SELinux relabeling, mount propagation, Docker Desktop/rootless, Kubernetes `hostPath`/`subPath`, PVC/CSI permissions, and storage backends may vary across kernel/runtime/driver versions and organizational configurations. Example paths, image tags/digests, ConfigMap/Secret names, and policies are all learning data. Before operating in production, verify tool/runtime docs, inventory source data, protect host/namespace rights, test in a sandbox, and prepare a rollback plan. **Never create broad bind mounts, run privileged containers, relabel/change permissions on sensitive host paths, or detach/delete production volumes just to complete a lab.**
