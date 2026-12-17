# Sensitive Files, Symbolic Links, and Untrusted Paths

## 1. An Innocent-Looking Path Can Reach Unexpected Data

A containerized service lets users upload files into `/app/uploads` and download files by name. The developer believes concatenating `/app/uploads/` with the user-supplied filename is enough. An attacker submits a name containing `../` or manages to place a **symbolic link** inside a directory read by the application. If the application opens files by unchecked paths, it can read internal documents, configurations, or sensitive data out of scope.

In another system, CI builds a validly signed image yet accidentally `COPY`s a private key into a layer, then deletes the file in the next Dockerfile command. The earlier layer can still contain those sensitive bytes. In Kubernetes, an administrator sees `..data` symlinks inside a Secret volume and deletes them thinking it is an attack, inadvertently breaking valid Secret rotation.

These three scenarios illustrate a central principle of **DEVSECOPS_CONTAINER_SECURITY**: storage security is not merely "putting files in a container" or "chmod 600". You must control **who chooses the path**, **how the kernel resolves symlinks/mounts**, **where data is packaged and stored**, **the process's effective runtime permissions**, and **evidence when incidents happen**.

> **Core rule:** A path is a mutable *name* in a namespace; it does not by itself prove the object a program opens is the authorized file. For sensitive data, distinguish path origin, resolved object, access rights, and the timing between check and use.

### 1.1. Learning Outcomes

After this lesson, learners can:

1. Distinguish regular files, directories, symbolic links, hard links, mount points, and file descriptors.
2. Identify path traversal, symlink following, TOCTOU races, archive extraction flaws, bind mounts, and log/config secret leaks.
3. Explain the limits of `realpath`, prefix string checks, `O_NOFOLLOW`, directory file descriptors, `openat`, and Linux `openat2`.
4. Design APIs handling user-supplied filenames without arbitrarily concatenating them into OS paths.
5. Protect secrets in Dockerfile/image layers, runtime mounts, tmpfs, and Kubernetes Secrets/PersistentVolumes.
6. Explain why Kubernetes projected Secret volumes typically use internal symlinks and why `subPath` mounts do not receive automatic Secret updates.
7. Apply non-root, UID/GID permissions, read-only rootfs, capabilities, RBAC, NetworkPolicy, and restrictions on dangerous mounts.
8. Practice path validation using safe fixtures without accessing or distributing real secrets.
9. Build a release checklist and runbook when out-of-scope file reads/writes are suspected.

## 2. Threat Model: Who Controls Filenames, File Objects, and Filesystems?

### 2.1. Untrusted Data Sources

Paths can originate from:

- HTTP parameters such as `filename`, `objectKey`, `template`, `documentId`.
- Filenames inside externally submitted ZIP/TAR archives or manifests.
- Plugins, packages, build artifacts, CI checkouts, shared workspaces.
- Filenames on a PVC or bind mount created by another workload.
- User configs, environment variables, or manipulated database metadata.
- YAML/JSON fields referencing host paths, secret paths, or uploaded files.

Never equate **configuration values** with trusted data: an environment variable or database record can still be influenced by an untrusted upstream.

### 2.2. Assets to Protect

| Asset | Examples | Risk on Wrong Path/Permission |
|---|---|---|
| Credentials | API keys, service tokens, SSH keys, signing keys | Exposure, reuse, unauthorized image pushes |
| Configurations | Registry auth, DB connection configs, TLS CAs/client keys | Secret loss or config tampering |
| Business data | Customer records, documents, uploads | Unauthorized read/write |
| Runtime sockets | Docker/containerd sockets, Unix sockets | Can grant excessive runtime control |
| Host paths | `/etc`, `/proc`, `/sys`, node logs | Host access and container escape risks without controls |
| CI/cache | Artifacts, build contexts, workspace mounts | Secret leaks, cache poisoning, supply-chain compromise |
| Image layers | Individual OCI layers, build history, caches | Secrets persist even after deleted in a later layer |
| Backups/snapshots | PV snapshots, object store versions, archives | Retention outliving current file lifecycle |

### 2.3. Three Impacts to Distinguish

- **Unauthorized read:** reading files outside granted directories or reading unauthorized secrets.
- **Unauthorized write/replace:** overwriting configs, altering data, corrupting files, creating symlinks to write to other objects.
- **Confused deputy:** a high-privilege process performs file operations on behalf of an unprivileged caller by trusting a caller-supplied pathname.

Design must control **reading**, **writing**, and **replacement**; a measure that only blocks reads does not automatically block writes.

### 2.4. Trust Boundaries

~~~mermaid
flowchart TD
  USER["HTTP/API input: untrusted file name"] --> APP["App process: UID/GID"]
  APP --> VFS["Linux VFS path resolution"]
  VFS --> RO["Image read-only layers"]
  VFS --> RW["Writable container layer"]
  VFS --> MNT["Bind mount / volume / PVC / tmpfs"]
  MNT --> HOST["Node or remote storage boundary"]
  SA["Kubernetes Secret/CSI projection"] --> MNT
  CI["CI build context/artifacts"] --> RO
~~~

Kernel privileges and namespaces constrain a process, yet granting `privileged`, sensitive `hostPath`, root UID with broad capabilities, or the Docker socket can vastly expand impact.

## 3. Linux Foundations: Paths, Inodes, and File Descriptors

### 3.1. Paths Are Names; Inodes Represent Objects

Example:

~~~text
/srv/data/reports/2027-summary.txt
       |       |             |
    directory directory    filename
~~~

The kernel looks up each path component within the current filesystem and mount namespace. A pathname can point to different inodes over time due to renames, unlinks, bind mounts, or symlink changes. An already-open **file descriptor (FD)** normally refers to the selected object and does not silently switch to another inode just because the filename is swapped.

This creates a vital distinction between:

~~~text
Check name → filesystem may change → open name again
Open trustworthy FD → validate/use that same FD
~~~

### 3.2. What Is a Symlink?

A symbolic link is a directory entry whose content specifies a path to another object. It can use a **relative** or **absolute** target.

~~~text
/safe/uploads/latest.txt -> report-27.txt
/safe/uploads/config    -> /etc/sensitive.conf
/safe/uploads/escape    -> ../../restricted/target
~~~

These are synthetic examples. A symlink does not require its target to exist at creation time; broken links (*dangling links*) can also exist.

### 3.3. Hard Links Differ from Symlinks

A hard link is a second name pointing to the **same inode** on a supporting filesystem; it does not store a target path string like a symlink. `O_NOFOLLOW` does not eliminate hard links because the target entry is still a regular file. Hard links normally cannot cross filesystems; Linux enforces protection rules on hard link creation based on ownership and permissions.

**Consequence:** a file can sit right inside an allowed directory while sharing the exact same inode as data outside it via a hard link. If the write area is attacker-controlled, do not assume blocking symlinks solves all alias/ownership issues.

### 3.4. Mount Points Are Another Boundary

Bind mounts, volumes, and Kubernetes PVCs can route a container path to storage on the node or an external system. A path looking like `/app/data` does not tell you whether the data resides in the overlay writable layer, tmpfs, a PVC, or a host directory.

Do not call `realpath` inside a container and assume you have seen the physical host storage layout. Path namespaces and mounts can differ across host, container, and Kubernetes node.

## 4. Path Traversal: Risks from `..`, Separators, and Normalization

### 4.1. Common Mistake

~~~python
# ANTI-PATTERN — for analysis only; never use in real applications.
def unsafe_get_path(root: str, requested_name: str) -> str:
    return root + "/" + requested_name

# requested_name = "../../private/config.json"
~~~

If an endpoint reads/serves files using that string, `..` can move the path outside the intended directory. When processing URLs, API path decoding, Unicode normalization, and platform-specific separators can create variants. Never rely solely on banning a raw string like `../`.

### 4.2. Prefix String Checks Are an Anti-Pattern

~~~python
# ANTI-PATTERN — string-only check, vulnerable to prefix confusion.
def weak_guard(base, requested):
    candidate = base + "/" + requested
    return candidate.startswith(base)
~~~

If `base=/srv/data`, then `/srv/data-evil/file` also starts with the same string, yet does not belong to that directory. Calling `normpath` can fix simple `..` cases but **does not lock the object** if symlinks or renames change.

### 4.3. `realpath` Checks Have Limitations

`realpath`/`Path.resolve` are useful for **static analysis and validation**, yet the pattern:

~~~text
realpath(candidate) is inside root?
  → before open: attacker swaps symlink/rename
  → open(candidate) picks a different file
~~~

suffers from **time-of-check to time-of-use (TOCTOU)**. Therefore do not treat `realpath + startswith` as complete protection when directories can be written by adversaries.

### 4.4. Prefer Identifiers Over Arbitrary Paths

Instead of letting users submit:

~~~text
GET /download?path=../../sensitive
~~~

APIs should use:

~~~text
GET /documents/8d4f...      (opaque document ID)
~~~

The server maps the ID to an authorized record and a **server-generated storage key**, enforces tenant/user authorization, and accesses storage via an API/confined directory rejecting arbitrary paths. **Renaming a parameter to an ID does not replace authorization checks.**

### 4.5. Required Validation Layers

1. Normalize at the right boundary (URL decode at ingress, Unicode policy, route parsing).
2. Define allowed filenames, enforce length limits, reject `/` and `\\` if the API expects only a basename.
3. Reject `.`, `..`, absolute paths, or embedded NULs.
4. Never use user input to select storage roots or paths to secrets.
5. Use filesystem APIs with trusted boundaries; never reopen by path after checking.
6. Tie authorization to **object ID and principal**, not merely directory containment.
7. Set limits on file size, file type/content, and quotas per threat model.

## 5. Symbolic Links: Identification, Valid Uses, and Risks

### 5.1. Symlinks Can Appear Legitimately

Linux, package managers, container images, and Kubernetes projected volumes all use symlinks. **You cannot conclude every symlink is malicious**:

- A symlink created inside a read-only image by a verified publisher.
- A current-release symlink in a directory owned by root/ops.
- Kubernetes Secret/ConfigMap projections using `..data` for atomic updates.
- A symlink inside a workspace managed by trusted tooling.

Whether to **follow** a symlink depends on origin, modification rights, and access scope.

### 5.2. Symlink Attacks in Attacker-Writable Directories

Suppose a privileged process writes output files using a user-chosen basename inside a directory where the user can modify entries. If the target name is replaced with a symlink to a critical config, opening with `O_TRUNC` can overwrite the wrong object.

You do not need to launch a real attack to see: **the flaw is resolving a mutable name, not a symlink having a "suspicious" name**.

### 5.3. `lstat` Differs from `stat`

| API | What It Usually Inspects | Key Caveat |
|---|---|---|
| `stat(path)` | Follows symlink to target | Can return target metadata |
| `lstat(path)` | The symlink entry itself | Does not lock result against races |
| `readlink(path)` | Symlink's target string | Does not verify target is trusted |
| `open(path)` | Opens object after path resolution | May follow symlinks unless restricted |
| `fstat(fd)` | Inode/object of already-open FD | Bound to the exact FD rather than check-path-then-reopen |

### 5.4. Blocking Symlinks on the Final Component Is Not Enough

On Linux, `O_NOFOLLOW` in `open` prevents the **final component** from being followed if it is a symlink, under standard conditions. It **does not prevent** a symlink in an intermediate directory:

~~~text
/safe/root/link-dir/report.txt
           ^
       intermediate symlink
~~~

To control traversal, verify/lock **every directory component** using directory FDs, or use APIs like Linux `openat2` with appropriate resolution flags.

### 5.5. Hard Links, Mount Points, and Special Files

Blocking symlinks alone does not address:

- Hard link aliases to sensitive inodes.
- Mount points/bind mounts leading to other storage.
- FIFOs, Unix sockets, device nodes, or procfs files with non-regular-file semantics.
- `/proc/self/fd/...` are Linux *magic links* with special behavior.

If an API expects a regular file, **verify inode type with `fstat` on the open FD**; open with restrictive flags inside a server-controlled root.

## 6. TOCTOU: Why "Check Before Use" Can Fail

### 6.1. Unsafe Sequence

~~~text
T0: App checks /data/request/report.json with lstat/realpath
T1: Actor with write access swaps entry/symlink via rename
T2: App reopens /data/request/report.json with open
T3: FD no longer points to the inode the app checked
~~~

No fixed timing is required for a race model to be dangerous. An adversarial process can alter names inside a directory it controls in the gap between check and use.

### 6.2. Shifting from Path-Based to FD-Based

A better approach:

~~~text
Open trusted directory FD
  → resolve relative name against directory FD with restrictive flags
  → fstat that exact FD
  → read/write through the verified FD
~~~

Never reopen by pathname after inspecting an FD. Use `openat`/`openat2` on Linux or equivalent OS/runtime APIs.

### 6.3. What File Descriptors Do and Do Not Help With

An FD prevents target switching via renaming of the **filename after opening**, yet it **does not stop** an actor with write access from writing **directly to the same inode** via another FD/hard link, nor does it prevent application-level data races. For immutable data, you need trusted ownership, access controls, versions/ETags/digests, or snapshot strategies.

### 6.4. Do Not Treat Race Testing as Absolute Proof of Safety

A small test may fail to trigger a TOCTOU window simply because scheduler/CPU timing happened not to interleave. Security design relies on boundaries at the **system call level**, not on the odds of "no race observed in 1,000 loops".

## 7. Linux APIs: Safely Confining Path Traversal

### 7.1. Categorizing Safeguards

| Safeguard | Effect | Limitation |
|---|---|---|
| Basename allowlist | Rejects `/`, `..`, invalid chars | Does not stop modified directory entries |
| `realpath` / resolve | Observes canonical path at check time | TOCTOU if reopening the path |
| `open(..., O_NOFOLLOW)` | Blocks symlink at **final component** | Does not block intermediate symlinks |
| `O_DIRECTORY` | Requires FD to refer to a directory | Does not lock parent trust boundary alone |
| `openat(dirfd, name, flags)` | Resolves relative to directory FD | Must confine traversal per component |
| `openat2` resolution flags | Kernel-enforced path resolution constraints | Linux/kernel/library support and semantics must be chosen right |
| `fstat(fd)` | Inspects the object of the open FD | Does not replace permissions/ACLs or block writes to same inode elsewhere |
| POSIX UID/GID/ACLs, mount flags | Reduces read/write rights and impact | Does not fix broken application authorization logic |

APIs are not a "magic function" making every path safe. They require a **trusted root directory**, proper ownership, and a threat model of which processes can alter the directory tree.

### 7.2. Opening a Basename Relative to a Directory FD

Python example on Linux/POSIX supporting `dir_fd`:

~~~python
import os
import stat


def open_regular_file_by_basename(directory_fd: int, name: str) -> int:
    # Allow only a single basename with no path separators.
    if not name or name in {".", ".."}:
        raise ValueError("invalid basename")
    if "/" in name or "\\" in name or "\x00" in name:
        raise ValueError("path separators or NUL forbidden")

    # Fail closed on platforms lacking O_NOFOLLOW support.
    if not hasattr(os, "O_NOFOLLOW"):
        raise RuntimeError("O_NOFOLLOW not supported")

    flags = os.O_RDONLY | os.O_NOFOLLOW
    if hasattr(os, "O_CLOEXEC"):
        flags |= os.O_CLOEXEC
    fd = os.open(name, flags, dir_fd=directory_fd)
    try:
        mode = os.fstat(fd).st_mode
        if not stat.S_ISREG(mode):
            raise ValueError("not a regular file")
        return fd
    except BaseException:
        os.close(fd)
        raise
~~~

In this example, `directory_fd` **must be opened and owned from a trusted directory**. The caller closes the returned FD after reading. The illustrative code **does not replace** document-ID/principal authorization, does not eliminate hard links, and does not verify filesystem type. If the directory is writable by adversaries, business-specific ownership/locking strategies are needed.

### 7.3. Multiple Directory Components

If policy requires deep relative paths, walk component by component:

1. Reject absolute paths, empty components, `.`, `..`, NUL, and unexpected OS separators.
2. Open the trusted root directory with `O_DIRECTORY` and `O_NOFOLLOW` where appropriate.
3. Traverse each subdirectory via `openat(parent_fd, component, O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC)`.
4. Open the final component with flags matching file type and read/write mode.
5. Check the inode via `fstat` and operate on the **already-open FD**, never reopening by path.

**Caution:** the trusted root can be supplied via a supervisor FD rather than resolving an absolute path string with uncontrolled ancestors. If an adversary renames/moves a directory mid-walk, open FDs still point to the old object; for requirements where "every traversal remains beneath root at resolution time" with strict mount boundaries, review `openat2` and directory permission governance.

### 7.4. Linux `openat2`

Linux `openat2` (kernel 5.6+) allows constraining resolution via `open_how.resolve`, for example:

- `RESOLVE_BENEATH`: prevents path resolution from escaping beneath the root directory FD.
- `RESOLVE_IN_ROOT`: treats the directory FD as root for lookup, with distinct semantics.
- `RESOLVE_NO_SYMLINKS`: forbids symlink resolution anywhere in the path.
- `RESOLVE_NO_MAGICLINKS`: forbids magic-link resolution (such as certain `/proc/.../fd`).
- `RESOLVE_NO_XDEV`: refuses crossing mount points during lookup (including bind mounts); may break valid mount layouts.

Do not combine `RESOLVE_BENEATH` and `RESOLVE_IN_ROOT` without checking docs/kernel version; they have different semantics and restricted combinations. Use an audited wrapper/library with `openat2` tests if the language runtime lacks a stable exposed API.

### 7.5. Error Handling Must Fail Closed

The kernel may return `ELOOP` when link resolution is blocked, `EXDEV` when policy forbids escapes/mount crossings, `EAGAIN` in certain resolution races, and `ENOENT` when entries are missing. Apps should **reject or retry within bounded design**, never falling back to unprotected `open(path)`. Never expose raw internal paths or inode metadata in public responses.

## 8. POSIX Permissions: Owner/Group/Mode, ACLs, and UID Mapping

### 8.1. `chmod 600` Is Not a Complete Answer

On Linux, `0600` allows owner read/write and blocks group/other at standard mode bits. Yet real security depends on:

- Process UID/GID **inside the namespace** and mapping to host/storage.
- File UID/GID ownership on the mount.
- ACLs, LSM rules, capabilities, and privileges of privileged processes.
- Execute/search rights on every ancestor directory.
- Bind mounts, NFS/CSI filesystem semantics, mount flags, and storage providers.

For example, container root can differ from host root depending on user namespaces, capabilities, and runtime configuration. Never treat file mode alone as a boundary independent of the entire deployment.

### 8.2. Directory Permissions

To open `/safe/secret.txt`, a process needs search/execute rights across all parent directories. A `0700` directory with a dedicated owner is a common choice for app-private storage. Shared directories with the sticky bit can restrict unlinking/renaming entries owned by others, yet **do not solve all symlink TOCTOU or application authorization issues**.

### 8.3. `umask` and Creation Mode

When creating sensitive files, prefer creation mode `0600` or stricter inside an app-owned directory, with `umask 077` where appropriate. Creating a permissive file first and running `chmod` afterward leaves an exposure window. Set mode **at creation time** via filesystem APIs and verify effective permissions.

### 8.4. Non-Root + File Ownership

An app running as UID `10001` cannot automatically read every root-owned mode `0400` Secret file. Before tightening modes, verify how secrets are distributed and what permissions the app holds; groups/`fsGroup` may apply per environment/kubelet/CSI. Never react by switching an entire secret volume to `0777` or running the Pod privileged.

### 8.5. `fsGroup` and CSI Are Not Uniform

Kubernetes `fsGroup` lets kubelet/storage drivers adjust group permissions for supported volume types, yet effectiveness and overhead depend on CSI driver, `fsGroupPolicy`, mount settings, and Kubernetes version. Projected Secret volumes or CSI-managed secrets also have specific behaviors. **Verify file mode/UID/GID on a lab Pod and check driver support** rather than assuming `fsGroup` makes every file readable.

## 9. Safely Creating, Writing, and Replacing Sensitive Files

### 9.1. Avoid Fixed Names in Shared Directories

Do not create files using patterns like:

~~~text
/tmp/secret-current
/tmp/output.json
/tmp/import-result
~~~

if multiple processes can create entries with the same name and the application lacks safe flags. An attacker could plant a symlink or swap the entry before the app writes.

### 9.2. Private Temporary Files with Random Names

Python's `tempfile.TemporaryDirectory` or `NamedTemporaryFile` generate random names and create files securely per platform capabilities, which is far better than inventing `/tmp/file-$PID`. Still:

- Check who governs the temp root and how it is mounted.
- Never write secret filenames/contents to logs.
- Do not assume deleting a file via `unlink` removes bytes from SSDs/snapshots/swap.
- Never pass temp file FDs/names to unauthorized processes.

### 9.3. Exclusive Creation

At the POSIX/Linux layer, combining `O_CREAT|O_EXCL` avoids overwriting an existing entry, including a same-named symlink under standard semantics; add `O_NOFOLLOW` where needed and use `dir_fd` from a trusted directory.

Do not create files with `O_TRUNC` from a user-controlled path unless write access, confinement, and race behavior are strictly defined.

### 9.4. Atomic Rename Does Not Equal Durability

Writing a new file on the same filesystem and calling `rename`/`os.replace` swaps the name atomically per that filesystem's semantics. That does not guarantee bytes are durable across power loss. For durable data, you may need `fsync` on both the file and the directory per system/filesystem requirements.

Atomic rename also **does not fix** a design allowing attackers to pick the target directory or file to replace. Use trusted directory FDs, ownership controls, and object IDs.

### 9.5. Sensitive Data Can Persist Outside the File

Deleted files can remain in snapshots, block-storage replicas, backups, page cache, swap, or filesystem journals depending on environment. `shred` does not guarantee secure deletion across all SSDs, CoW filesystems, or cloud block volumes.

For credentials, **revoke/rotate** is usually more important than running a wipe command; for data retention, enforce storage provider encryption/lifecycle policies.

## 10. Docker Image Layers: Deleted Secrets Can Still Exist

### 10.1. Layers and Build Context

**Intentionally flawed** sample Dockerfile:

~~~dockerfile
# ANTI-PATTERN — do not use real credentials.
FROM alpine:3.22
COPY training-marker-not-secret.txt /tmp/marker.txt
RUN rm /tmp/marker.txt
~~~

The file disappears from the **merged final filesystem**, yet its bytes remain in the image blob of the layer created by `COPY`. If it were a real credential, `RUN rm` in a subsequent layer **does not undo** the packaged data.

### 10.2. `ARG`/`ENV` and Build History

Avoid:

~~~dockerfile
# ANTI-PATTERN — do not use real values.
ARG TOKEN=LAB_ONLY_NOT_A_SECRET
ENV APP_TOKEN=$TOKEN
RUN echo "$TOKEN"
~~~

Data can surface in image config, command history, build outputs, or provenance depending on build tooling. Never equate "build arg is not a runtime env" with "build arg is safe for secrets".

### 10.3. BuildKit Secret Mounts

With Docker BuildKit and supporting Dockerfile syntax, use secret mounts:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.22
RUN --mount=type=secret,id=private_feed_token \
    test -s /run/secrets/private_feed_token \
 && echo "Private feed credential available to build step" >/dev/null
~~~

This example explains the mechanism **without requiring credential creation**; the build step fails if the secret is not provided. Secret mounts do not stop a build script from copying secret contents into an output/layer or sending them over the network. Review build commands, disable unsafe logging, and scan final images/layers.

### 10.4. `.dockerignore` and Context Hygiene

Avoid sending into build contexts: `.env`, SSH keys, kubeconfigs, registry credentials, database backups, local cloud tokens, SSH agent sockets, Docker configs. `.dockerignore` reduces accidental inclusion, yet does not replace secret scanning or repo/CI access controls.

~~~text
.git
.env
**/.env
*.pem
*.key
*.p12
.kube/
.docker/
id_rsa
backups/
~~~

Patterns are templates; adapt to real projects rather than blindly excluding files needed for the build.

### 10.5. SBOMs, Signatures, and Secret Scanning Play Different Roles

OCI image signatures prove artifact/digest and signer identity per policy; they do not search blobs for secrets. SBOMs identify software components rather than listing raw tokens. Use **layer-aware secret scanning**, review Dockerfiles/contexts, and maintain incident response when secrets are pushed.

## 11. Runtime Storage: Writable Layer, Volumes, Bind Mounts, and tmpfs

### 11.1. Container Writable Layer

Containers usually have read-only image layers plus a dedicated writable layer (per storage driver/OCI runtime). Data written to the writable layer is not a reliable durable storage strategy across container replacement; data may still linger in node storage/forensic snapshots per policy.

Never put credentials or business data needing durability into the writable layer expecting `docker restart` to preserve them forever.

### 11.2. Docker Named Volume

Named volumes allow data to outlive individual containers and are managed by the runtime. However, they do not automatically encrypt or fully isolate data from host/admins. For sensitive files:

- Control mount permissions and UID/GID.
- Use read-only mounts if the app only needs reads.
- Encrypt storage/snapshots/backups per policy.
- Assign owners/retention and audit volume lifecycles.
- Avoid sharing the same volume across workloads that do not need to share.

### 11.3. Bind Mount

Bind mounts bring a host path into the container. If writable, container processes can modify host data within mounted scope and effective permissions. Example in a **dedicated Docker lab**:

~~~bash
# PSEUDO-COMMAND: use only with a lab directory you own.
docker run --rm \
  --mount type=bind,source=/path/to/lab-readonly,target=/mnt/input,readonly \
  --network none \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  local/approved-tool:lab
~~~

Never bind-mount `/`, `/etc`, `/var/run/docker.sock`, or host credential directories just to test access. For privileged containers, wrong bind mounts can defeat isolation.

### 11.4. Tmpfs

Tmpfs stores data in a memory-backed filesystem, often suitable for short-lived sensitive temporary files, yet **does not mean absolute secrecy**: root/privileged processes, memory dumps, swap/settings, and VM snapshots can affect the security model.

Never place large data in tmpfs without checking memory budgets: temp files in tmpfs contribute to OOM. Data needing persistence must use appropriate volumes/storage.

### 11.5. Read-Only Root Filesystem

Kubernetes `readOnlyRootFilesystem: true` or Docker `--read-only` reduces runtime modifications to the image rootfs. However:

- Volumes/tmpfs can still be writable.
- Apps may need writable `/tmp`, caches, PID files, or Unix socket paths.
- Does not stop processes from reading secrets they are permitted to access.
- Does not fix volume directories containing attacker-controlled symlinks.

Design **minimal, bounded writable paths managed by valid processes/owners**.

## 12. Kubernetes Secret Projection: Valid Symlinks and Atomic Updates

### 12.1. How Are Secrets Injected into a Pod?

Kubernetes can supply Secrets via environment variables or **volume projection**. When mounting a Secret as a volume on Linux, kubelet typically uses an atomic update mechanism relying on versioned directories and **`..data`** symlinks.

Illustrative layout (**not representative of every driver/version**):

~~~text
/run/app-secrets/
├── client.crt -> ..data/client.crt
├── client.key -> ..data/client.key
├── ..data -> ..2027_04_01_10_20_30.xxxxxx/
└── ..2027_04_01_10_20_30.xxxxxx/
    ├── client.crt
    └── client.key
~~~

Kubelet creates a new versioned directory and atomically updates the `..data` target so **subsequent file opens** see the updated data. This is a **symlink managed by a trusted platform component**, not an attack.

### 12.2. Do Not Delete Symlinks Just Because of `..data`

If a container app or security script deletes `..data` or projected Secret links, the application can lose access to credentials and break rotation mechanics. Secret volumes are designed as read-only; never edit files inside them directly.

### 12.3. When Does the Application See a New Secret?

With standard projected Secret volumes, once kubelet syncs an update, **reopening the path** can read the new bytes. If the app holds an **old FD**, caches contents in RAM, or only reads the file at startup, it may keep using old contents.

Volume updates also **do not update secrets loaded via environment variables**. For env vars, Pods normally require replacement/restart via controlled rollouts to receive new values.

### 12.4. `subPath` Has an Important Exception

A container mounting a Secret/ConfigMap file via Kubernetes `subPath` normally **does not receive automatic Secret/ConfigMap updates** the way whole projected volume mounts do. Therefore never assume "updating the Secret means every container sees it immediately". Understand the mount method and design reloads/rollouts.

### 12.5. `O_NOFOLLOW` on Projected Secrets Can Cause Failures

An app opening `/run/app-secrets/client.key` with `O_NOFOLLOW` will fail because the final entry is a valid symlink created by kubelet. That **is not necessarily a vulnerability**. Proper design:

- For **untrusted** user-upload areas: reject/block symlinks per threat model.
- For **kubelet-managed** Secret projections: trust the mount/kubelet source per approved boundary, read via appropriate APIs, and handle reloads.
- Never let users edit projected directories or pass arbitrary paths pointing to Secrets.
- Never turn off anti-symlink policies on upload areas just to fix reading projected Secrets.

The two data zones must be designed and handled **separately**.

## 13. Configuring Kubernetes Secret Volumes and File Permissions

### 13.1. Illustrative PodSpec

~~~yaml
# TEMPLATE; do not apply without a valid Secret/image and approval.
apiVersion: v1
kind: Pod
metadata:
  name: sensitive-file-consumer
  namespace: training
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: consumer
      image: registry.example.invalid/training/consumer@sha256:VERIFIED_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: credentials
          mountPath: /run/credentials
          readOnly: true
  volumes:
    - name: credentials
      secret:
        secretName: approved-consumer-secret
        defaultMode: 0440
        items:
          - key: client.crt
            path: client.crt
          - key: client.key
            path: client.key
~~~

**Limitations:** `VERIFIED_DIGEST` is a placeholder, and `approved-consumer-secret` does not exist in this example. `defaultMode: 0440` is octal in YAML supported by Kubernetes parsers; in JSON representations, integers must be specified in **decimal equivalent** (octal 0440 = decimal 288). Never supply `defaultMode` as an arbitrary string assuming all toolchains parse it identically.

### 13.2. Read-Only Projections Still Need Proper Permissions

Projected Secret volumes primarily serve **read-only** application reads. However:

- Files may not automatically have the app's expected UID/GID.
- `fsGroup` and effective permissions depend on support/runtime/driver.
- `0440` may still prevent UID 10001 from reading if group mapping is misaligned.
- Read-only mounts do not prevent authorized processes from **reading/leaking secrets** via logs, network, or memory.
- Apps not needing Kubernetes API access should set `automountServiceAccountToken: false` to shrink credential exposure where suitable.

Before production, verify effective ownership and mode **using metadata only** in an approved test environment; never print private key contents.

### 13.3. Never Put Raw Secrets in Git

Example:

~~~yaml
# DUMMY DATA ONLY; contains no usable token.
apiVersion: v1
kind: Secret
metadata:
  name: dummy-training-secret
  namespace: training
type: Opaque
stringData:
  marker: "LAB_ONLY_NOT_A_CREDENTIAL"
~~~

Secret YAML objects or Kubernetes Base64 `data` **are not encryption**. Never commit Secrets holding real values, even Base64-encoded. Use a secret manager, encryption at rest, RBAC, and organization-approved delivery mechanisms.

### 13.4. Rotation: The Application Contract Must Be Clear

Application teams must know:

1. Is the secret delivered via env vars or volumes?
2. If via volume, is `subPath` used?
3. How do kubelet/CSI refresh it, and with what sync delay?
4. Does the app **reopen the file** or keep startup FDs/caches?
5. Must TLS contexts, connection pools, client certs, or DB connections reload?
6. Is there graceful rotation overlap between old/new credentials?
7. Are there audits/alerts when secrets expire while apps still hold old versions?

Rotation "updated the Kubernetes Secret object" does not prove **the process loaded the new key**.

## 14. Kubernetes Secrets, etcd, RBAC, and Encryption at Rest

### 14.1. Secrets Do Not Automatically Have Every Protection

A Kubernetes Secret is an API object storing sensitive data; `data` fields are normally represented in Base64. Data may be stored in the control-plane datastore `etcd`. **Kubernetes encryption at rest must be explicitly enabled and governed**; never assume from the `Secret` resource kind alone that data is securely encrypted in every cluster.

### 14.2. Secret Read Permissions at the API

Principals with `get`, `list`, or `watch` on Secrets in a namespace can access contents per granted rights. A principal allowed to create Pods in a namespace can also, under certain conditions, create Pods referencing Secrets and have the workload read them—so the security model must cover **both Pod/workload permissions**, not just `get secret` roles.

Design:

- Namespace/service-account RBAC with least privilege.
- Never grant `cluster-admin` or wildcard Secret reads for "quick debugging".
- Block workloads with unnecessary `hostPath`/privileged access.
- Protect etcd snapshots, backups, encryption keys, and admin accounts.
- Audit Secret access/changes and Pod specs referencing them.

### 14.3. Immutable Secrets

Kubernetes supports `immutable: true` for Secrets; once immutable, data cannot be modified in place like mutable Secrets. For rotation, create a new resource and update references/rollouts per procedure. Do not set `immutable: true` if workflows expect updating the same Secret resource and having Pods pick up changes.

### 14.4. CSI/External Secret Providers

Secrets Store CSI Driver and external secret controllers have capabilities/rotation behaviors varying by version, provider, and configuration. A CSI volume may project or sync content differently from native Secret projections.

Never assume **every** secret provider creates `..data` symlinks, has identical sync delays, or follows the same `fsGroup` policy. Read the exact driver documentation and test in practice.

### 14.5. The Node Is Part of the Trust Boundary

Kubelet/node runtimes need access to provision volumes for Pods. A compromised node or privileged workload with host rights can threaten secrets of other Pods on that node. Therefore storage controls must combine:

- Node isolation, kernel patches, and runtime hardening.
- Seccomp/LSM, capabilities, non-root, `allowPrivilegeEscalation: false`.
- No mounting runtime sockets or sensitive host filesystems.
- Workload identity and network policy/egress limits.
- Cluster audits, Pod scheduling/taints for sensitive workloads.

## 15. PersistentVolumes/PVCs: Durability, Sharing, and Isolation

### 15.1. Access Modes Are Not File-Level Authorization

Kubernetes PVC access modes like `ReadWriteOnce`, `ReadOnlyMany`, and `ReadWriteMany` define mount attachment capabilities supported by CSI/backends; they **do not create isolation by tenant, user, or inode**.

A `ReadWriteMany` PVC shared across Pods in multiple trust domains can become an untrusted storage channel where symlinks, hard links, or filenames are tampered with if processes can write to the same directory.

### 15.2. Key Decisions

| Decision | Questions |
|---|---|
| Volume ownership | Which team/principal may mount and read/write? |
| StorageClass/CSI | How do driver, topology, encryption, and snapshots behave? |
| Access modes | Is multi-node sharing actually required? |
| UID/GID/ACLs | Where are file modes and effective permissions verified? |
| At-rest encryption | Who holds keys, and what are rotation/backup policies? |
| Snapshots/clones | Could they copy secrets to another zone/tenant? |
| Data lifecycle | When the app deletes a file, how long do snapshots/retention keep it? |
| Disaster recovery | Do restores preserve proper access controls and ownership? |

### 15.3. Read-Only Volume Mounts

If a workload only needs to read certificates/configs, choose read-only mounts to reduce accidental writes. This does not make files secret from the authorized reading process itself, nor does it stop another process with backend rights from altering content the app reads.

### 15.4. Encryption Does Not Replace Authorization

Encryption at rest protects against certain physical media losses, snapshot leaks, or unauthorized backend access, yet an app that decrypts and has read access can still expose data. Combine encryption in transit (TLS for remote storage), RBAC/ACLs, secret rotation, runtime confinement, and auditing.

### 15.5. A PVC Can Contain Symlinks/Hard Links Created by Another App

If Process A can write to a directory and a higher-privilege Process B reads pathnames in that same directory, **do not blindly trust contents** just because the PVC is "company-managed". Enforce minimal write permissions and FD/identity-confined file access APIs; ideally separate volumes by owner/trust domain.

## 16. `hostPath`, `subPath`, and Container Boundary Crossings

### 16.1. `hostPath` Carries Major Risk

Kubernetes `hostPath` brings a path from the **node filesystem** into a Pod. Even if the Pod image is signed and scanned, a container with a sensitive `hostPath` can read/write node data per modes and privileges.

~~~yaml
# ANTI-PATTERN, DO NOT deploy.
volumes:
  - name: host-root
    hostPath:
      path: /
      type: Directory
~~~

Do not create Pods with `hostPath` `/`, `/var/run/docker.sock`, `/proc`, or `/etc` just to "test how symlinks work". Reviewing policies and PodSpecs suffices to prove such configs should be blocked for most ordinary workloads.

### 16.2. `subPath` Mounts Part of a Volume Yet Requires Control

`subPath` instructs kubelet to mount a specific subdirectory/file of a volume into a container. When names come from untrusted parties, symlink resolution and mount source handling require extreme caution.

Kubernetes has introduced improvements/patches for `subPath`-related symlink/path traversal across versions. **Do not assume every modern Kubernetes cluster is vulnerable to a historical exploit**, nor assume the feature is automatically safe regardless of version/driver/runtime.

Recommended:

- Patch kubelet/CRI/kernel and track advisories.
- Never allow untrusted users/workloads to create symlinks inside volumes that kubelet will mount with `subPath` for sensitive workloads.
- Never allow arbitrary `hostPath`/`subPath` selection from unchecked requests.
- Block unapproved `hostPath`/privileged via Pod Security Admission/OPA/Kyverno or equivalent.
- Keep workloads across different trust boundaries from casually sharing writable volumes.

### 16.3. Mount Propagation

Mount propagation settings can mirror mounts created inside a container between host/container or other mounts. Most apps do not need this capability. Never grant `Bidirectional` mount propagation in untrusted Pods; the required privileged/mount permissions expand blast radius.

### 16.4. The Docker Socket Is a "File" Whose Impact Is Control-Plane Wide

A Unix domain socket like `/var/run/docker.sock` is not a text secret file; yet if an app can access the Docker daemon API, it can spawn containers, mounts, and host operations with broad authority. **Do not treat `chmod`/read-only mounts on sockets as adequate barriers** when the API still controls the runtime.

### 16.5. Container PID 1, Rootless, and User Namespaces

Running non-root/rootless/userns reduces certain risks, yet does not eliminate symlink/path traversal. A non-root process can read/write data granted to **that exact UID**; if another tenant's data shares that UID or a non-isolated shared volume, authorization can still break.

## 17. Archive Extraction: ZIP Slip, TAR Links, and Special Files

### 17.1. Never Trust Filenames Inside Archives

Archive entries can contain:

~~~text
reports/summary.csv
../outside.txt
/absolute/path.txt
folder/../../escape.txt
link-to-outside
~~~

An implementation concatenating `destination + member.name` and writing can introduce path traversal (*ZIP Slip*). A TAR archive can also hold symlinks, hard links, and special file entries. You do not need to craft a real malicious archive to recognize this.

### 17.2. Never Assume `extractall` Is Safe Across All Versions

Python's `tarfile` provides extraction filters in newer versions; Python 3.14 uses the `data` extraction filter by default, whereas older versions behave differently. When using `tarfile.extractall` or other libraries, **verify the exact version/filters**, especially on user-submitted archives.

Even with path traversal filters, bound file counts, uncompressed sizes, depth, file types, symlinks/hard links, recursion, and disk usage to prevent ZIP bombs/DoS.

### 17.3. Safer Importer Policy

1. Create a **private extraction directory** per request/job, running non-root.
2. Accept only regular files and directories unless business workflows require links.
3. Reject absolute paths, `..`, NUL, and unexpected separators.
4. Bound entry count, compressed/uncompressed sizes, depth, and total bytes written.
5. Traverse and create files via trusted directory FDs; never follow untrusted symlinks.
6. Never extract device nodes/FIFOs/sockets or preserve setuid owner/mode bits from archives.
7. Scan contents/viruses/MIME where appropriate; never trust file extensions.
8. After extraction, move contents to server-generated storage object IDs; never serve temporary paths directly to the web.

### 17.4. ZIP and TAR Have Different Metadata

ZIP libraries may handle path separators differently from TAR; Unix file-type metadata in ZIP typically lives in external attributes. **Do not check filenames only** while overlooking archive entry types and special file modes. Avoid rolling your own unzip/unpack security with a couple of regexes.

## 18. Path Injection in Configs, Tools, and Shells

### 18.1. Path-Based Injection Has Multiple Layers

An unvalidated filename can create risks:

- Filesystem path traversal.
- Shell command injection when interpolated into `sh -c`.
- Option injection when a filename starts with `-` and the app invokes a CLI without `--`.
- Log injection when filenames contain newlines/control characters.
- Unsafe URL encoding/decoding when filenames serve as object keys.
- Multi-tenant authorization bypass when paths point into another tenant's namespace.

Blocking `../` does not block these other layers.

### 18.2. Never Construct Shell Commands from User Input

~~~python
# ANTI-PATTERN — do not execute!
def bad_convert(user_filename):
    import os
    os.system("convert " + user_filename + " output.pdf")
~~~

Prefer file-processing libraries or `subprocess.run([...], shell=False)` with argument arrays, file paths inside private directories, and `--` when CLIs support option termination. **Argument arrays do not fix path traversal or filesystem permissions**, which require separate defenses.

### 18.3. Shell Globs and Special Characters

Names with spaces, newlines, glob chars, Unicode combining characters, or leading dashes require policy handling. In lab scripts use proper quoting and `--`, and never output directory listings holding secrets onto public screens.

### 18.4. SSRF Is Not Filesystem Traversal

If an application fetches a remote URL or object-store key from a request, SSRF/URL path normalization issues differ from **filesystem symlinks**. Enforce endpoint allowlists, DNS/IP controls, authorization, and TLS. Never use `O_NOFOLLOW` to fix SSRF; that is a local filesystem resolution control.

## 19. Protecting Sensitive Files Throughout Their Lifecycle

### 19.1. Control Chain

~~~mermaid
flowchart TD
  CREATE["Create / provision secret"] --> STORE["Encrypt & authorize storage"]
  STORE --> DELIVER["Deliver scoped file/token to runtime"]
  DELIVER --> READ["Process opens trusted path/FD"]
  READ --> USE["Use without logging/copying bytes"]
  USE --> ROTATE["Rotate / revoke / reload"]
  ROTATE --> RETIRE["Retire old credentials/artifacts"]
  RETIRE --> AUDIT["Audit retention/backups/snapshots"]
~~~

### 19.2. Secret Minimization

Never give an admin registry key to all Pods that only need `pull`. Never give a cloud root token to a job that only reads one object. Never share the same private key across all services when PKI/identity models permit distinct identities.

### 19.3. Secret Exposure Channels

Beyond files:

- Environment variables.
- Process arguments and debug commands.
- Application/stdout logs.
- Core dumps and crash reports.
- CI artifacts/caches/provenance.
- Image layers and historical build outputs.
- PV snapshots/backups/object-store versions.
- Support tickets/chat attachments.
- Metric labels, traces, and telemetry fields.

"No secrets in final `/run/secrets`" does not prove secrets never leaked through other channels.

### 19.4. Rotation Has Dependencies

When rotating client certificates/keys:

- Secret manager issues new material.
- Kubelet/CSI updates projections or workloads undergo restarts/rollouts.
- App reopens files/refreshes TLS contexts (not merely checking file mtime).
- Old connections and credentials retire per overlap policy.
- Monitoring verifies the app actively uses new credentials.
- Administrators revoke old keys per SLA.

Successful rotation requires evidence from **application behavior**, not just API updates.

### 19.5. When Compromise Is Suspected

Priorities: contain, preserve logs/digests, determine principal/secret scope, revoke/rotate potentially exposed credentials, inspect registry/CI/activity, and build clean artifacts. Never wipe all evidence assuming "the file was deleted so we're done".

## 20. Designing Storage APIs by Trust Domain Instead of Pathname

### 20.1. Recommended Structure

~~~mermaid
flowchart TD
  REQ["User request: document ID"] --> AUTH["Authentication + tenant authorization"]
  AUTH --> META["Trusted metadata: server-generated storage key"]
  META --> DIR["Private storage directory / object-store API"]
  DIR --> FD["Open confined file descriptor"]
  FD --> VERIFY["fstat + limits + content policy"]
  VERIFY --> APP["Return limited response / record audit"]
  SECRET["Secret manager / kubelet projection"] --> SAPP["Separate secret-reading code path"]
  SAPP --> APP
~~~

Never let the same handler process a user's `documentId` alongside paths to client certificates/registry credentials. **User-supplied data** and **platform-supplied secrets** have distinct owners, policies, and symlink behaviors.

### 20.2. Storage Keys Must Be Server-Generated

The server can generate an opaque random identifier and map an authorized document ID to that storage key. Original display names can be kept in escaped/sanitized metadata for downloads without letting those names dictate disk paths.

~~~text
Principal → authorized document ID → storage key → trusted directory FD
~~~

Using UUIDs as paths **does not provide authorization**, since attackers can guess or obtain UUIDs from logs, URLs, or other users. Always verify object/tenant permissions before opening.

### 20.3. Separate Storage Roots

Reference layout for a containerized application:

~~~text
/app/                 # code/image, read-only
/run/credentials/     # kubelet/CSI-managed secret projection, read-only
/var/lib/app/private/ # application-owned data volume, not shared with untrusted
/var/lib/app/uploads/ # intake/quarantine, owned by importer service
/tmp/                 # bounded tmpfs / ephemeral workspace
~~~

This is a logical layout; apps are not forced to use these exact paths. `/run/credentials` must never be reachable by a download endpoint accepting pathnames. `/var/lib/app/uploads` should have a dedicated user/role/quota, and the importer should not run with rights to read all credentials unless required.

### 20.4. Validate Content, Not Just Paths

A file with a valid path can still be dangerous data: executables/scripts, malicious documents, archive bombs, masquerading file types, or parser-exploiting payloads. Verify:

- Authorization and ownership.
- True file type, size, content encoding.
- Antivirus/malware scanning where needed.
- Parsing untrusted inputs in sandboxes with CPU/memory/PID limits.
- Never execute uploaded contents as application code.
- Never run renderers/previewers with privileges to read host/container secrets.

### 20.5. Audit Without Leaking Data

Logs should include request ID, principal ID, object ID, decision (allow/deny), normalized error class, timestamp, and byte count (if allowed). Avoid logging unescaped full user filenames, raw paths to credentials, tokens, or file contents.

## 21. Runtime Policies: Filesystem and Mounts in Pods

### 21.1. Safer Pod Template

~~~yaml
# TEMPLATE: apply only after substituting exact image digest, Secret, and permissions.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: upload-reader
  namespace: training
spec:
  replicas: 2
  selector:
    matchLabels:
      app: upload-reader
  template:
    metadata:
      labels:
        app: upload-reader
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.invalid/team/reader@sha256:VERIFIED_DIGEST
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          volumeMounts:
            - name: work
              mountPath: /tmp
            - name: credentials
              mountPath: /run/credentials
              readOnly: true
      volumes:
        - name: work
          emptyDir:
            medium: Memory
            sizeLimit: 16Mi
        - name: credentials
          secret:
            secretName: approved-client-cert
            defaultMode: 0440
~~~

This is a **non-runnable template with dummy digest/Secret**. It demonstrates read-only root filesystem, non-root, restricted privileges, secret projection, and budgeted temp space. If the app needs a PVC, add it separately with reviewed StorageClass/access mode/ownership/RBAC; never mount `hostPath`.

### 21.2. What This Policy Does Not Do

- Does not encrypt all PVCs or object-store snapshots.
- Does not stop the app from exfiltrating files it is permitted to read.
- Does not stop attackers from sending malicious filenames to the API.
- Does not scan files/layers inside the OCI image.
- Does not automatically reload rotated Secrets inside the app.
- Does not guarantee identical volume behavior across all Kubernetes nodes/CSIs.

Controls are required across code, storage backends, clusters, networks, and pipelines.

### 21.3. Which Write Permissions Should Exist?

Never use `chmod -R 777 /app` to fix errors. When an app must write:

1. List mandatory write paths.
2. Choose PVC/`emptyDir`/tmpfs with explicit owner, size, and retention.
3. Create private directories and minimal file modes.
4. Test non-root UID/GID on target nodes/drivers.
5. Verify you did not accidentally grant write permissions to directories holding secrets or executables.

## 22. Lab A — Inspecting Symlinks, Hard Links, and Inodes with Dummy Data

### 22.1. Prerequisites and Scope

The lab uses Python 3 on Linux/POSIX in an authorized environment. It **only creates harmless markers inside the learner's own temporary directory**, never reads real sensitive files, and never touches `/etc` or others' directories.

Goals are to demonstrate:

- `stat` and `lstat` can observe different objects.
- A symlink is a reference name.
- Hard links share the same inode, so `O_NOFOLLOW` does not filter them out.
- An open file descriptor after checking refers to the specific object in use.

### 22.2. Create Fixtures and Test

~~~python
import os
import stat
import tempfile
from pathlib import Path

with tempfile.TemporaryDirectory(prefix="secure-storage-005-") as folder:
    root = Path(folder)
    private = root / "private"
    private.mkdir(mode=0o700)

    target = private / "document.txt"
    target.write_text("LAB_ONLY_NOT_A_SECRET\n", encoding="utf-8")
    target.chmod(0o600)

    sym = private / "alias-symbolic.txt"
    sym.symlink_to("document.txt")

    hard = private / "alias-hard.txt"
    os.link(target, hard)

    print("symlink?", sym.is_symlink())
    print("lstat is link?", stat.S_ISLNK(sym.lstat().st_mode))
    print("stat target regular?", stat.S_ISREG(sym.stat().st_mode))

    original_stat = target.stat()
    hard_stat = hard.stat()
    print("same inode?", (
        original_stat.st_dev == hard_stat.st_dev
        and original_stat.st_ino == hard_stat.st_ino
    ))

    assert sym.is_symlink()
    assert original_stat.st_dev == hard_stat.st_dev
    assert original_stat.st_ino == hard_stat.st_ino

# TemporaryDirectory was cleaned up by the context manager.
~~~

If the host filesystem disallows creating symlinks/hard links due to permissions or platform differences, the lab may report unsupported; **never use `sudo` or disable security policies to force a pass**.

### 22.3. Expected Answers

| Object | `lstat` | `stat` | Same Inode as Target? |
|---|---|---|---|
| `document.txt` | Regular file | Regular file | Yes |
| `alias-symbolic.txt` | Symlink | Target regular file | `stat` sees target; `lstat` sees distinct link |
| `alias-hard.txt` | Regular file | Regular file | Yes, if hard link was validly created |

Do not compare `st_ino` alone across different filesystems; the `(st_dev, st_ino)` pair is meaningful within the corresponding filesystem.

### 22.4. Why Does This Relate to Secrets?

A program checking `lstat` and letting an entry pass as a regular file can still miss hard-link aliases or renames occurring right after the check. Enforce **trusted directory ownership and access policies**, use FDs, restrict filename sources, and avoid sharing writable storage across trust domains.

## 23. Lab B — Opening Files via Trusted Directory FD, Blocking Symlinks

### 23.1. Objective

Practice `O_NOFOLLOW` + `dir_fd` + `fstat` with **basenames**. Do not attempt `../` to open sensitive host files; only prove validation rejects strings before OS calls.

### 23.2. Complete Python Program

~~~python
import errno
import os
import stat
import tempfile
from pathlib import Path

if not all(hasattr(os, key) for key in ("O_NOFOLLOW", "O_DIRECTORY")):
    raise SystemExit("Lab needs Linux/POSIX O_NOFOLLOW and O_DIRECTORY")

def validate_basename(name: str) -> None:
    if not isinstance(name, str) or not name or name in {".", ".."}:
        raise ValueError("invalid basename")
    if any(x in name for x in ("/", "\\", "\x00")):
        raise ValueError("basename only")

def read_regular(root_fd: int, basename: str) -> bytes:
    validate_basename(basename)
    flags = os.O_RDONLY | os.O_NOFOLLOW
    flags |= getattr(os, "O_CLOEXEC", 0)
    fd = os.open(basename, flags, dir_fd=root_fd)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("not a regular file")
        # A production reader also enforces data size and authorization.
        return os.read(fd, 1024)
    finally:
        os.close(fd)

with tempfile.TemporaryDirectory(prefix="fd-lab-") as folder:
    root = Path(folder) / "owned"
    root.mkdir(mode=0o700)
    (root / "allowed.txt").write_bytes(b"LAB_MARKER_ONLY")
    (root / "link.txt").symlink_to("allowed.txt")
    root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        assert read_regular(root_fd, "allowed.txt") == b"LAB_MARKER_ONLY"
        try:
            read_regular(root_fd, "link.txt")
            raise AssertionError("symlink must be denied")
        except OSError as exc:
            assert exc.errno == errno.ELOOP, exc
        for candidate in ("../outside", "/absolute", "part/child", ".", "..", ""):
            try:
                read_regular(root_fd, candidate)
                raise AssertionError("bad name accepted")
            except ValueError:
                pass
    finally:
        os.close(root_fd)

print("LAB PASS: regular file opened by FD, symlink/nested paths rejected")
~~~

### 23.3. Limitations to Document in Results

- `root_fd` represents a directory **created exclusively by the lab process**, not a user-controlled upload share.
- The code accepts only **one basename**; it does not resolve nested relative paths.
- `os.read(fd, 1024)` reads at most 1024 bytes in the demo; production needs size limits, streaming, and application authorization.
- It rejects symlinks at the **final entry**, yet must not be marketed as solving every path resolution/mount/hard-link issue.
- `O_NOFOLLOW` does not stop another process from modifying **inode bytes** if that process holds write permissions.

### 23.4. Verification

Expected outcome: regular marker file is read, symlink is blocked with the matching error, and all paths containing `..`/separators or absolute paths are rejected by validation. If the OS lacks required flags, the script exits **without running** rather than falling back to unsafe `open(path)`.

## 24. Lab C — TOCTOU via Controlled Renaming Without Attack Races

### 24.1. Objective

Illustrate why checking `resolve` and **reopening the pathname** can hit a different object. The lab swaps symlinks **sequentially** without threads, without touching real files, and without racing on shared filesystems.

### 24.2. Program

~~~python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory(prefix="toc-lab-") as folder:
    root = Path(folder)
    (root / "A.txt").write_text("A-LAB\n", encoding="utf-8")
    (root / "B.txt").write_text("B-LAB\n", encoding="utf-8")

    alias = root / "current.txt"
    alias.symlink_to("A.txt")

    # CHECK: sees A at this point.
    checked_target = alias.resolve(strict=True)
    assert checked_target == (root / "A.txt").resolve()

    # An actor with write access to root swaps alias between CHECK and USE.
    replacement = root / "replacement.txt"
    replacement.symlink_to("B.txt")
    replacement.replace(alias)

    # USE: reopens the same pathname yet now points to B.
    observed = alias.read_text(encoding="utf-8")
    assert observed == "B-LAB\n"
    print("checked=", checked_target.name)
    print("opened_value=", observed.strip())

print("LAB PASS: path check and path use need not target same inode")
~~~

### 24.3. Takeaway

Output shows `checked=A.txt` yet `opened_value=B-LAB`. No real sensitive files were read. **The flaw lies in the gap between check and use**, without needing scheduling tricks to win an exploit race.

### 24.4. Right Approach

For user-generated file areas, prefer:

- Opaque object IDs and authorization.
- Opening directory FDs from a trusted owner.
- Disallowing symlinks in untrusted areas; checking inode type on the **actual FD used**.
- If nested traversal is required, applying directory-FD walks or `openat2` resolution policies.
- Never sharing writable directories across principals of different trust levels.

Do not fix this by adding a second `realpath` call; that can still race before `open`.

## 25. Lab D — Classifying Archive Entries Without Extracting

### 25.1. Objective

Validate **filenames and dummy entry types** from a list without extracting TAR/ZIP files, creating real links, or reading out-of-scope filesystems. Results illustrate preflight validation only, not a full safe extractor.

### 25.2. Fixture

~~~python
import re

members = [
    {"name": "reports/2027.csv", "type": "regular", "size": 100},
    {"name": "../outside.txt", "type": "regular", "size": 10},
    {"name": "/etc/not-real-secret", "type": "regular", "size": 15},
    {"name": "reports/../../outside", "type": "regular", "size": 5},
    {"name": "docs\\other.txt", "type": "regular", "size": 5},
    {"name": "reports/link", "type": "symlink", "size": 0},
    {"name": "reports/hard", "type": "hardlink", "size": 0},
    {"name": "reports/device", "type": "device", "size": 0},
    {"name": "reports/huge.bin", "type": "regular", "size": 999999999},
]

component = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}\Z")
MAX_ENTRY_BYTES = 1024 * 1024
MAX_DEPTH = 3

def check_entry(member):
    name = member["name"]
    if not isinstance(name, str) or not name or "\x00" in name:
        return "REJECT_NAME"
    if name.startswith("/") or "\\" in name:
        return "REJECT_PATH"
    parts = name.split("/")
    if len(parts) > MAX_DEPTH or not all(component.fullmatch(p) for p in parts):
        return "REJECT_PATH"
    if any(p in {".", ".."} for p in parts):
        return "REJECT_PATH"
    if member["type"] != "regular":
        return "REJECT_NONREGULAR_ENTRY"
    if not 0 <= member["size"] <= MAX_ENTRY_BYTES:
        return "REJECT_SIZE"
    return "PASS_NAME_AND_TYPE_ONLY"

for member in members:
    print(member["name"], check_entry(member))

assert check_entry(members[0]) == "PASS_NAME_AND_TYPE_ONLY"
assert all(check_entry(member) != "PASS_NAME_AND_TYPE_ONLY"
           for member in members[1:])
~~~

### 25.3. Intentional Limitations of the Lab

- A regex does not guarantee no-TOCTOU when actually creating files.
- An archive can declare fake sizes or high compression ratios; count **actually extracted** bytes.
- Must bound total bytes, entry count, decompression ratio, depth, and CPU/memory.
- Systems also need authorization, storage quotas, file content scanning, and collision/case-collision protection.
- ZIP/TAR types and link metadata must be read using corresponding parsers.
- Never enforce ASCII-only policies across every enterprise if business requires Unicode; design consistent Unicode normalization and filename rules instead.

### 25.4. Questions

1. Why is `../outside.txt` rejected even though it is just a string?
2. Why are symlink/hardlink entries rejected when an importer only accepts regular files?
3. If the path is valid yet the object contains malware, is path policy enough?
4. Why can an archive with 100,000 tiny files still cause DoS even if each file is under 1 MiB?
5. Why does testing on a fixture list not prove `extractall` is safe across every Python version?

## 26. Lab E — Inspecting Kubernetes Secret Metadata Without Viewing Contents

### 26.1. Objective

Distinguish **Secret volume paths/permissions** from raw Secret data, identifying `subPath` and rotation implications. The lab uses **read-only** permissions on a dedicated namespace or analyzes a dummy PodSpec. Never run `kubectl get secret -o yaml` to print `data` or `stringData` to terminals/reports.

### 26.2. Inspect PodSpec Under Granted Permissions

~~~bash
# Pod and namespace are placeholders; run only on authorized labs.
kubectl -n training get pod POD_NAME \
  -o jsonpath='{range .spec.volumes[*]}{.name}{"\t"}{.secret.secretName}{"\n"}{end}'

kubectl -n training get pod POD_NAME \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\n"}{range .volumeMounts[*]}{.name}{"\t"}{.mountPath}{"\t"}{.subPath}{"\t"}{.readOnly}{"\n"}{end}{end}'

kubectl -n training get pod POD_NAME \
  -o jsonpath='{.spec.securityContext.runAsUser}{"\t"}{.spec.securityContext.fsGroup}{"\n"}'
~~~

This is **metadata only**; no Secret bytes are printed. `get pod` permission can still reveal Secret names, paths, and operational details, so collect only in authorized environments.

### 26.3. Check File Types Without Exposing Secret Content

If a lab Pod includes appropriate tools and **exec access is approved**, you can inspect metadata:

~~~bash
# Optional, lab Pod only; skip if distroless lacks stat/ls.
kubectl -n training exec POD_NAME -c CONTAINER_NAME -- \
  ls -la /run/credentials
~~~

`ls -la` may show symlinks `client.key -> ..data/client.key` and `..data -> ..timestamp`. Never run `cat`, `xxd`, `base64`, or `kubectl exec -- env` to expose credentials. Never swap a production Pod's image just to have `ls`/`sh`.

### 26.4. Analysis Table

| Observation | Reasonable Interpretation | Do Not Assume |
|---|---|---|
| Symlink `..data` | Could be a valid native Secret/ConfigMap projection | All symlinks are trustworthy |
| `volumeMount.readOnly=true` | App cannot write per standard mount mode | App cannot read/exfiltrate the secret |
| `subPath` has a value | Subpath mount present; consider auto-refresh limitation | Secret rotates automatically inside process |
| Mode `0440` | File mode requires compatible group/UID | Runtime/CSI automatically fixes owner |
| No explicit `automountServiceAccountToken` | Inspect ServiceAccount/Pod policy defaults | Pod holds no API credentials |
| Pod is Ready | Probes/service state passing at that moment | Secret updated or unexposed |

### 26.5. Rotation Scenario

Suppose `client.key` was replaced in the Secret API object. The app keeps using an old TLS connection pool. Check:

1. Did kubelet/CSI actually sync the new Secret object to the volume?
2. Does the Pod mount the whole volume or use `subPath`?
3. Did the process reopen the file and load the key into its TLS context?
4. Do the new cert/key form a matching pair, remain valid, and get accepted by peers?
5. Is a controlled rollout/restart needed instead of merely changing the `Secret`?

**Lab passes** when you explain these constraints without reading a single byte of a real Secret.

## 27. Lab F — Read-Only Rootfs and tmpfs: Where Is Writing Still Allowed?

### 27.1. Objective

Run a short container in a Docker lab with a **read-only root filesystem**, non-root UID, and bounded tmpfs. Create only a dummy marker; never mount host filesystems, pass credentials, or publish ports.

Prerequisites: Docker on an authorized machine, Linux containers, and an organization-approved Alpine base image. Illustrative image tags must be replaced with approved immutable digests in real releases.

### 27.2. Practice Command

~~~bash
docker run --rm \
  --network none \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,mode=1777,size=4m \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --pids-limit 32 \
  --memory 64m \
  alpine:3.22 \
  sh -c 'umask 077; printf "LAB_ONLY_NOT_A_SECRET\n" > /tmp/lab-marker; ls -l /tmp/lab-marker'
~~~

**Expected result:** marker file is created inside `/tmp` via writable tmpfs with restricted mode; root filesystem remains read-only. If the active runtime/daemon lacks flag support or the image is absent, record **NOT_EXECUTED** with the reason; never elevate privileges or mount the Docker socket to "fix" it.

### 27.3. Analysis

- `--read-only` does not forbid writing to `--tmpfs /tmp`.
- `--user 10001` restricts privileges compared to image root default within scope.
- `--network none` reduces external container connectivity; loopback may still exist.
- `--cap-drop ALL` and `no-new-privileges` reduce privileges, yet do not replace seccomp/LSM and security updates.
- Tmpfs does not persist after container deletion, yet its contents can still be read while running.
- `size=4m` limits tmpfs storage per Docker/Linux, though cgroup memory accounting must still be watched.

### 27.4. Modification Exercise

An app needs to write to `/var/log/app` under a read-only rootfs. Which options are safer?

1. Emit logs to stdout/stderr into a logging pipeline with redaction.
2. Mount a bounded writable volume at the exact required path.
3. Run the container privileged and `chmod -R 777 /`.

**Answer:** usually prefer 1; 2 if required and clearly controlled; **never pick 3** to resolve permission errors.

## 28. Lab G — Policy Fixture Distinguishing Who Manages Symlinks

### 28.1. Objective

A rule saying "BLOCK all symlinks" can break Secret rotation. Yet a rule saying "ALLOW all symlinks" enables path traversal in upload areas. Simulate a **policy based on trust domain and verified metadata**, not filenames alone.

### 28.2. Python Fixture

~~~python
# LAB ONLY: all fields are synthetic from test setup.
# Production must never trust values self-reported by the requester.
files = [
    {
        "id": "upload-symlink",
        "origin": "untrusted_upload",
        "symlink": True,
        "readonly_mount": False,
        "platform_verified": False,
    },
    {
        "id": "upload-regular",
        "origin": "untrusted_upload",
        "symlink": False,
        "readonly_mount": False,
        "platform_verified": False,
    },
    {
        "id": "kubelet-projected-key",
        "origin": "kubernetes_secret_projection",
        "symlink": True,
        "readonly_mount": True,
        "platform_verified": True,
    },
    {
        "id": "fake-projection",
        "origin": "kubernetes_secret_projection",
        "symlink": True,
        "readonly_mount": False,
        "platform_verified": False,
    },
    {
        "id": "sensitive-hostpath",
        "origin": "unapproved_hostpath",
        "symlink": False,
        "readonly_mount": False,
        "platform_verified": False,
    },
]

def decide(record):
    if record["origin"] == "unapproved_hostpath":
        return "BLOCK_UNAPPROVED_HOSTPATH"
    if record["origin"] == "untrusted_upload":
        return "REJECT_LINK" if record["symlink"] else "REVIEW_FILE_AND_OWNER"
    if record["origin"] == "kubernetes_secret_projection":
        if record["platform_verified"] and record["readonly_mount"]:
            return "ALLOW_PROJECTION_PATH_WITH_SECRET_POLICY"
        return "BLOCK_UNVERIFIED_PROJECTION"
    return "BLOCK_UNKNOWN_SOURCE"

decisions = {f["id"]: decide(f) for f in files}
print(decisions)
assert decisions["upload-symlink"] == "REJECT_LINK"
assert decisions["upload-regular"] == "REVIEW_FILE_AND_OWNER"
assert decisions["kubelet-projected-key"] == (
    "ALLOW_PROJECTION_PATH_WITH_SECRET_POLICY"
)
assert decisions["fake-projection"] == "BLOCK_UNVERIFIED_PROJECTION"
assert decisions["sensitive-hostpath"] == "BLOCK_UNAPPROVED_HOSTPATH"
~~~

### 28.3. Mandatory Limitations

`platform_verified=True` is purely a simulated flag. In production, verification must rely on **trusted Kubernetes API/runtime evidence**, controlled admission/mount sources, and principals incapable of forging trust labels.

`REVIEW_FILE_AND_OWNER` also does not mean an uploaded regular file is safe to read everywhere. Object authorization, file type/size/scanning, FD confinement, and per-tenant isolation are still required.

### 28.4. Exercises

- If an attacker has rights to edit a PodSpec to mount `hostPath`, which layer must block it?
- If a kubelet Secret projection contains `..data`, why is deleting symlinks not a fix?
- If an upload directory allows hard links, is `symlink=False` enough?
- If a CSI driver uses a different rotation mechanism than native Secrets, what metadata must be verified?
- On an error retrieving policy metadata, why must `platform_verified=True` never be the default?

## 29. Lab H — Incident Response Tabletop with Two Secret Exposure Paths

### 29.1. Synthetic Scenario

~~~text
09:00 CI builds image release-A and signs digest A.
09:10 Release-A is pushed to the internal registry over HTTPS.
09:20 Scan detects a credential-like marker string in a historical layer.
09:30 Upload app logs a filename containing ".." and symlink metadata.
09:40 A Pod sharing a PVC with another worker is found to have broad path permissions.
10:00 Team reports "image is signed and Pod is healthy" and proposes closing the alert.
~~~

This is a synthetic exercise. **Never create/put real credentials into images** and never try accessing other people's private files.

### 29.2. Role Assignment

| Role | Responsibility |
|---|---|
| App owner | Review user-controlled paths, input validation, FD-based access, and business authorization |
| Security/IR | Triage layer finding, secret type, exposure scope, risk, evidence |
| Registry/CI owner | Investigate build context, signed digest, push/pull logs, caches, and artifact retention |
| Kubernetes Platform | Inspect Pod security, volume mounts, CSI, Secret projection, and node trust |
| Storage owner | Verify PVC backend permissions, snapshots, encryption, and sharing |
| Risk approver | Decide on quarantine, rotation, and time-bound exceptions if needed |

### 29.3. Response Decisions

1. **Never** use an image signature or Pod health to dismiss a potential secret leak.
2. Verify real vs. dummy marker through a procedure that does not expose credentials.
3. If real secret: revoke/rotate and check access logs across the exposure window.
4. If path handling is flawed: isolate the upload flow or restrict API privileges per risk assessment; fix code to stop following untrusted symlinks.
5. If a shared PVC lacks isolation: inspect ownership/ACLs, separate trust domains, and assess which files could have been accessed.
6. Fix Dockerfile/CI build context; rebuild image B, run layer-aware scan, sign/approve exact digest B.
7. Roll out to staging/canary; verify Pod `imageID`s, volume mounts, and app permissions.
8. Preserve evidence per retention/incident policy; never quietly purge history of artifact A.

### 29.4. Tabletop Questions

1. Does a valid signature on A confirm A contains no credentials?
2. Why does `RUN rm secret-file` not ensure the secret vanished from historical layers?
3. Why might `chmod 600` be insufficient if a process can read under the same UID?
4. When is `O_NOFOLLOW` appropriate, and when does it validly error on Secret volumes?
5. What proves **the Pod is actually running image B**, rather than merely that B was pushed to the registry?
6. Who is authorized to revoke/rotate signing keys, registry tokens, or app credentials?

### 29.5. Deliverable

A table containing event, trust boundary, subject digest/file object ID, principal, risk, control/evidence, owner, and remediation status. Explicitly state unknowns; never declare "no leak" without sufficient evidence.

## 30. Analysis Runbook When Unsafe Paths Are Suspected

### 30.1. Do Not Conclude from Input Strings Alone

A request containing `../` could be probing, a client bug, or an attack; check against:

- Does the specific endpoint actually pass the input as a filesystem path?
- Does the API perform path normalization/decoding at a reverse proxy/framework?
- Which UID/GID/capabilities and mounts does the process hold?
- Is the root path image, writable layer, PVC, `hostPath`, or a secret volume?
- Is the final entry a regular file, symlink, hard link, or special file?
- Does the app use path-based `open` after checking, or a locked FD?
- Do logs prove actual read/write/response occurred, or was the request blocked?

Never expose sensitive paths or file contents in debug responses during self-investigation.

### 30.2. Initial Read-Only Checklist

~~~text
Observed timestamp / timezone:
Request ID / principal / tenant:
Requested object ID or redacted filename:
Request endpoint and authorization outcome:
Application image digest and Pod UID:
Effective process UID/GID/groups/capabilities:
Volume mounts, sources and readOnly flags:
Trusted storage root ownership/mode:
Symlink/hardlink/special file findings (metadata only):
Application file API and validation used:
Did bytes cross trust boundary? Evidence:
Suspected exposed secret scope:
Immediate mitigation and approved owner:
~~~

### 30.3. Determining the Origin of a Symbolic Link

~~~mermaid
flowchart TD
  A["Symlink detected on a sensitive path"] --> B{"Who manages the directory source?"}
  B -->|"Kubelet Secret projection"| C["Check mount source/readOnly/subPath/rotation"]
  B -->|"User-upload / shared PVC"| D["Do not follow symlink; review ownership/FD confinement"]
  B -->|"Image publisher"| E["Review artifact digest, build context/layers"]
  B -->|"Unknown or hostPath"| F["Quarantine / platform investigation"]
  C --> G{"Valid approved Secret projection?"}
  G -->|"Yes"| H["Check app reload and effective permissions"]
  G -->|"No"| F
  D --> I["Fix file handling / directory sharing"]
  E --> J["Scan/rebuild image if issues found"]
~~~

### 30.4. When Seeing `Permission denied`

Do not blindly enable `privileged` or `chmod -R 777`. Verify:

1. Process effective UID/GID and inode ownership.
2. Mode/ACL/LSM and search permissions on ancestor directories.
3. Is the mount `readOnly` or rootfs read-only?
4. Are kubelet/CSI `fsGroup` and mount policies taking effect?
5. Is the file a kubelet-managed `..data` symlink?
6. Is a shared PVC causing UID mapping mismatch from another workload?
7. Is the app opening the exact filename or holding an old FD after rotation?

A permission error may mean **a policy is working properly**, not something to strip away so the app runs.

### 30.5. When Secret Exposure Is Detected

If signs indicate a real credential leaked via an image layer, volume mount, file download, or logs:

- Classify the credential and its privileges.
- Scope affected artifacts, endpoints, and principals.
- Revoke/rotate the credential based on risk severity.
- Preserve logs, image digests, registry events, and snapshots needed for investigation.
- Check whether the credential was abused, including registry pushes, cloud IAM, and DB access.
- Fix build/permission/path code; build a new release and re-scan.
- Never just "delete the file" or "re-sign the image" and close the incident.

### 30.6. When Data Resides in Backups/Snapshots

Deleting a file from a live PVC may not delete snapshots/versions. Coordinate with the storage owner per retention/compliance policies, cryptographic erasure/backup expiry if supported, assess data and recovery needs, and preserve forensic evidence during incidents under proper access controls.

## 31. Verifying Configuration with Read-Only Access and System Evidence

### 31.1. Docker Container Metadata

~~~bash
# Lab containers or authorized workloads only.
docker inspect CONTAINER_NAME \
  --format 'User={{.Config.User}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}'

docker inspect CONTAINER_NAME \
  --format '{{json .Mounts}}'
~~~

`.Mounts` can reveal host paths and mount targets. Use output only in authorized management/incident systems; never publish internal host paths.

### 31.2. Kubernetes Pod Volumes/Mounts

~~~bash
# Read-only permissions in granted namespace.
kubectl -n training get pod POD_NAME \
  -o jsonpath='{range .spec.volumes[*]}{.name}{"\t"}{.persistentVolumeClaim.claimName}{"\t"}{.secret.secretName}{"\t"}{.hostPath.path}{"\n"}{end}'

kubectl -n training get pod POD_NAME \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\n"}{range .volumeMounts[*]}{.name}{" "}{.mountPath}{" ro="}{.readOnly}{" subPath="}{.subPath}{"\n"}{end}{end}'
~~~

Never print Secret data. In production namespaces, follow approval, retention, and redaction procedures. PodSpecs can be mutated or defaulted by admission; inspect the **effective object**, not just the source Git manifest.

### 31.3. Checking Permissions from the Process Side

A mode `0600` file is still readable by a process running with the owner's UID. During investigation, determine:

- Process UID/GID/capability sets and user namespace mapping.
- File owner/group/mode/ACLs.
- LSM labels (SELinux/AppArmor) where applicable.
- Mount flags and CSI behavior.
- Trusted directory ownership and who can rename/link.

Never run `cat` on production secrets to "prove read access"; rely on metadata, app integration tests with dummy data, and access-control evidence.

### 31.4. Do Not Infer from `ls -l` Alone

`ls -l` shows basic permissions/entry types, which cannot establish:

- Additional ACLs.
- External storage permissions.
- Already-open file descriptors.
- Process capabilities or userns mappings.
- Races/path changes after the listing.
- Symlink targets updated afterward.

Capture evidence at synchronized timestamps in the exact namespace/container.

## 32. Integrating Secure Storage Controls into CI and Admission

### 32.1. Protection Pipeline

~~~mermaid
flowchart TD
  SRC["Source + Dockerfile changes"] --> REVIEW["Review file APIs and trust boundaries"]
  REVIEW --> TEST["Unit tests: traversal/symlink/ownership/TOCTOU"]
  TEST --> BUILD["Controlled build with secret mounts"]
  BUILD --> SCAN["Layer-aware secret scan + SBOM/CVE/image config"]
  SCAN --> SIGN["Sign and attest approved image digest"]
  SIGN --> ADMIT["Kubernetes Pod Security + volume policy"]
  ADMIT --> RUN["Read-only runtime, bounded writable volumes"]
  RUN --> MON["Audit paths, mounts, rotation and incident signals"]
~~~

### 32.2. Tests to Automate

| Test | Data | Pass Condition |
|---|---|---|
| Path traversal | `../`, absolute, cross-OS separators | Rejected prior to filesystem access |
| Final symlink | Entry in upload folder pointing to dummy file outside folder | Does not follow link outside policy |
| Intermediate symlink | Directory component is a symlink | Cannot escape trusted root |
| File type | FIFO/device/socket/link fixtures | Rejected when only regular files allowed |
| Hardlink/ownership | Two names sharing an inode in fixture | Clear risk policy/owner checks enforced |
| TOCTOU | Swap name between check and open in fixture | App does not rely on path reopen |
| Archive entries | ZIP/TAR names with `..`, absolute/links | Blocked or handled per safe policy |
| Secret scanning | Dummy LAB marker string in fake layer | Raises finding; never uses real secrets |
| Permission test | Non-root read/write with bounded mounts | Accesses only granted paths |
| K8s Secret rotation | Native projection vs. `subPath` | Matching reload/rollout behavior verified |
| Mount policy | Unneeded `hostPath`/privileged/`mountPropagation` | Blocked by admission gate |
| Restore/backup | Synthetic fixture/snapshot data | Preserves isolation and proper retention |

Do not check source code APIs while ignoring node/CSI/runtime versions or actual deployment behavior.

### 32.3. Illustrative Policy Model

~~~yaml
# MODEL ONLY — not real PodSpec, Kyverno, or OPA schema.
secure_storage_policy:
  file_access:
    reject_untrusted_absolute_paths: true
    reject_untrusted_dotdot_components: true
    require_server_generated_object_ids: true
    require_object_authorization: true
    require_fd_based_confinement: true
    reject_untrusted_symlinks_and_special_files: true
    separate_secret_mount_from_upload_root: true
  image:
    prohibit_real_secrets_in_layers_config_and_history: true
    require_layer_aware_secret_scan: true
    require_approved_build_secret_mounts: true
  runtime:
    require_nonroot_when_supported: true
    require_readonly_rootfs_where_supported: true
    deny_unapproved_hostpath: true
    deny_unapproved_privileged_and_mount_propagation: true
    require_scoped_writable_volumes: true
  kubernetes_secrets:
    require_least_privilege_rbac: true
    require_trusted_volume_source: true
    support_projected_symlink_rotation: true
    test_subpath_refresh_behavior: true
    prohibit_logging_secret_values: true
  governance:
    encryption_and_backup_policy_required: true
    require_rotation_and_revoke_runbook: true
    require_owner_and_expiring_exceptions: true
~~~

These keys are **policy concepts**, not self-enforcing. Translate them into checks with pass/fail tests in CI, Pod Security Admission, admission policies, IAM/RBAC, and storage backend settings.

### 32.4. Never Substitute Image Signing for Scanning/Path Validation

A validly signed image can still contain `COPY .env`, handle user paths via string concatenation, or run with a sensitive `hostPath`. Signatures attest publisher/digest **per trust policy**, not that code/paths/volumes are safe.

## 33. Metrics, Monitoring, and Detection Signals

### 33.1. Signals Worth Monitoring

| Signal | Interpretation | What to Avoid |
|---|---|---|
| Untrusted path rejected count | Requests blocked by validation | Logging entire malicious payloads causing leaks/DoS |
| Unexpected symlink/file-type count | Strange entries in trusted storage root | Deleting valid kubelet `..data` symlinks |
| Open failures (`ELOOP`/`EXDEV`/`EACCES`) | Policy blocks or misconfigurations | Falling back to unguarded `open` |
| File ownership/mode drift | Abnormal permission/owner changes | Blindly `chmod`ding wider to silence errors |
| `hostPath`/privileged Pods | Detecting sensitive mounts and privileges | Treating all volumes as equal "host risk" |
| Secret rotation lag | Delay from Secret API change to app reload | Confusing object update with process reload |
| Historical layer secret findings | Credential-like bytes in image blobs | Closing findings solely because the file was deleted |
| PVC snapshot/backup exposure | Sensitive copies outside live filesystem | Assuming file deletion purges every copy |
| Registry anomalous pulls | Digest with secret pulled by many principals | Failing to verify exposure window |
| Unexpected file writes | App writing outside allowlisted key/dir | Systems logging raw secret contents |

### 33.2. Telemetry Needs Clear Identity

Events should tag:

~~~text
Service/workload:
Pod UID / container imageID:
Principal / tenant ID (restricted view):
Object ID (no raw secret values):
Storage root / mount type (redacted if sensitive):
Operation: open/create/rename/deny
Reason: PATH_TRAVERSAL / SYMLINK / PERMISSION / QUOTA ...
Timestamp/timezone:
Policy version:
Owner / incident correlation ID:
~~~

Never store internal secret paths or credential values in high-cardinality metric labels; avoid creating another **secret leak channel through observability**.

### 33.3. Zero Alerts Does Not Mean Secure

Seeing zero `ELOOP` errors does not prove an app is not following symlinks: the app may be calling `open` without `O_NOFOLLOW`, so **no block exists to generate an alert**. Combine code reviews, configuration assurance, and active tests with dummy data.

### 33.4. When to Alert Urgently

- Real credentials appear in an image layer or public artifact.
- An API returns another tenant's data via file paths.
- Unapproved `hostPath` or Docker socket mounts appear in production workloads.
- File owner/mode changes in directories storing signing keys/registry credentials.
- Burst of unauthorized file reads from a principal or workload.
- Secret rotation fails while old keys are already revoked.

Escalation must follow severity, evidence, and incident policies; never destroy Pods or wipe forensic data without approval.

## 34. Review Scenarios: Identifying Exact Boundaries and Remediations

### Scenario 1 — API Concatenates Filenames Directly

Endpoint takes `?name=../../config` and calls `open("/app/uploads/" + name)`.

**Approach:** use authorized object IDs, basename policy/FD confinement, reject traversal, and never use user input to select secret paths. Never rely solely on `replace("../", "")`.

### Scenario 2 — `realpath` Passes Yet the File Changes Afterward

A program checks canonical paths and then reopens the filename. An actor with directory write access swaps a symlink in between.

**Approach:** avoid reopening paths; use a trusted root FD, `openat`/`openat2` constraints, and `fstat` on the exact FD used. Design ownership so unnecessary principals cannot modify the directory.

### Scenario 3 — `O_NOFOLLOW` on Final Component While Intermediate Directory Is a Link

`/uploads/shared/report.txt` has `shared` as a symlink.

**Approach:** `O_NOFOLLOW` on `report.txt` is insufficient. Traverse each component via directory FDs with `O_DIRECTORY|O_NOFOLLOW` or use `openat2` resolution constraints.

### Scenario 4 — Hard-Link Alias on the Same Filesystem

A directory contains `alias.txt` sharing `(st_dev, st_ino)` with another file owned by the same principal.

**Approach:** recognize hard-link aliases; evaluate ownership/trust boundaries and authorization. Never claim "we enabled `O_NOFOLLOW` so it is guaranteed safe".

### Scenario 5 — Kubernetes Secret `..data`

A security scanner flags symlinks inside `/run/secrets` projected by kubelet.

**Approach:** verify volume source/kubelet ownership and `readOnly`; symlinks may be legitimate. Never delete `..data`; inspect rotation/reloads and separate untrusted upload folders.

### Scenario 6 — App Fails to Load New TLS Key

The Kubernetes Secret object was updated, yet the app holds startup FDs/bytes.

**Approach:** distinguish projection vs. env vs. `subPath`, inspect sync/reload or rollouts; never assume an API update means the process swapped keys.

### Scenario 7 — Secret Mounted via `subPath`

A team uses `subPath` to mount a certificate file to `/etc/app/cert.pem` expecting live refresh.

**Approach:** account for `subPath` update limitations and switch to whole-volume mounts with app reloads, or Pod rollouts on rotation. Do not rely on mtime/FD without testing.

### Scenario 8 — Private Key Unreadable Under UID 10001

Secret file has mode `0400`, owner root; non-root app gets `EACCES`.

**Approach:** review kubelet/CSI volume ownership, group mapping, `fsGroup` support, and proper file modes. Never enable Pod privileged or `chmod 777`.

### Scenario 9 — Secret Deleted in a Later Dockerfile Layer

Build `COPY`s a credential file and runs `RUN rm` in the next instruction of the final stage.

**Approach:** layer-aware secret scan, revoke/rotate if real secret, fix Dockerfile/context, rebuild a fresh image, inspect registry caches/history. Image signing does not undo leaked bytes.

### Scenario 10 — Secret in Builder Stage

A multi-stage build copies only the binary from builder to runtime stage, yet build caches/CI artifacts retain credentials.

**Approach:** inspect **final images** and **build caches/artifacts** separately; use secret mounts and least-privileged build credentials; purge/rotate per incident policy if leaked. Never assume builder artifacts do not exist just because the runtime image is clean.

### Scenario 11 — `ReadWriteMany` PVC Shared Across Tenants

Two tenants share the same UID in Pods and a writable directory on the PVC.

**Approach:** access mode is not tenant authorization. Separate volumes/directory owners with UID/GID/ACLs and application authorization; prefer per-tenant isolation for sensitive data.

### Scenario 12 — Container Has Read-Only Rootfs Yet Can Write `/tmp`

A Pod mounts a bounded `emptyDir` at `/tmp`, and the app successfully creates temp files.

**Approach:** this can be proper design: read-only rootfs with minimal writable volumes. Inspect size/ownership/memory accounting; do not label it a security bypass solely because one writable path exists.

### Scenario 13 — Developer Wants to Mount Docker Socket to Read Files

A job needs to copy artifacts, so someone proposes bind-mounting `/var/run/docker.sock`.

**Approach:** avoid granting Docker daemon authority to the job; use an artifact store, volume/CSI, or scoped API. The Docker socket grants far broader control than an ordinary text file.

### Scenario 14 — ZIP Contains `../outside.txt`

An importer builds output paths by joining destination and member name.

**Approach:** never extract blindly; reject traversal, special files/links per policy, and bound total extracted size/count; use trusted directory FDs and version-verified safe libraries/filters.

### Scenario 15 — Archive Has Valid Entry Names Yet Is a Zip Bomb

An archive has only valid paths, yet total decompressed size is huge.

**Approach:** path validation does not prevent resource exhaustion; limit entry count, actual bytes, ratio, CPU/memory/PIDs/time, and storage quotas.

### Scenario 16 — `Permission denied` When Using Non-Root

A process cannot write logs under `/var/log` when rootfs is read-only.

**Approach:** route logs to stdout/stderr or create a bounded app-writable mount at the exact path; never elevate to privileged or chmod the whole rootfs.

### Scenario 17 — File Mode Is Strict Yet Data Still Leaks

A `0600` file belongs to UID 10001; an app running as UID 10001 sends its contents to an external API.

**Approach:** mode `0600` does not stop the legitimate owner from leaking data. Enforce least-privileged identities, egress policies, application security, and runtime monitoring.

### Scenario 18 — File Path Taken from Database

An application trusts a `storage_path` column in the database even though users can edit records via an API.

**Approach:** data remains attacker-influenced; use server-generated object keys and authorization rather than taking direct paths from user-controlled fields.

### Scenario 19 — `/proc/self/fd` Passed as a Path

A pathname leveraging procfs magic-link behavior is opened by an application running with high privileges.

**Approach:** constrain path resolution and disallow untrusted procfs magic links via appropriate APIs/policies; final-component `O_NOFOLLOW` must not be the sole guarantee for every lookup.

### Scenario 20 — Node Compromise

A Pod mounts a Secret volume read-only with proper modes, yet node admin/root is compromised.

**Approach:** protect nodes, kubelet/CSI, runtime isolation, audits, and credential rotation; never claim read-only mounts/`chmod 0400` protect against every principal on the node.

### Scenario 21 — YAML Edited Yet Pod Unchanged

GitOps sets `readOnlyRootFilesystem: true`, yet an old workload still runs the prior spec.

**Approach:** inspect the effective PodSpec and rollout state, and verify actual mount flags/process identity; never treat a Git commit as completed remediation.

### Scenario 22 — Already-Patched `subPath` CVE

A scanner or old blog claims the Kubernetes version in use is definitely vulnerable.

**Approach:** cross-check kubelet/CRI/Kubernetes versions against vendor security advisories and inspect actual volume sources/policies; never reproduce exploits on production clusters or assert vulnerabilities without evidence.

### Scenario 23 — File Deleted Yet Snapshot Remains

A credential is deleted from a PVC, yet last night's backup/snapshot retains the bytes.

**Approach:** rotate/revoke the credential and check retention/backup access/encryption and deletion policies; avoid claiming deleting one file equals cryptographic erasure.

### Scenario 24 — File Download Returns Wrong Tenant's File

An API stores files by tenant folder yet trusts a tenant ID sent in the request without verifying ownership.

**Approach:** authorization is a **business rule**, never solved by path normalization alone. Bind principal → tenant → document ID and use server-managed storage keys.

### Self-Check Questions

1. Does `O_NOFOLLOW` block all intermediate symlinks? **No.**
2. Can `realpath` followed by reopening suffer TOCTOU? **Yes.**
3. Is a hard link a symbolic link? **No.**
4. Does `fstat(fd)` read metadata on the already-open object or by filename? **On the FD.**
5. Does `chmod 600` prevent the owner process from reading the file? **No.**
6. Are all `..data` symlinks in Secret projections malicious? **No.**
7. Do Secrets mounted via `subPath` always auto-update? **No.**
8. Is Kubernetes Secret Base64 encryption? **No.**
9. Does a file deleted from the final rootfs disappear from OCI layers? **No.**
10. Does a read-only rootfs forbid writes to all tmpfs/volumes? **No.**
11. Does PVC access mode replace per-tenant authorization? **No.**
12. Is a signed image guaranteed to contain no secrets? **No.**
13. Can an archive with valid paths still cause DoS? **Yes.**
14. Does `--user 10001` fix an API path traversal bug? **No.**
15. When a real credential leaks, is deleting the file sufficient remediation? **No; revoke/rotate and exposure assessment are required.**

## 35. Typical Anti-Patterns and Fixes

| Anti-Pattern | Risk | Right Approach |
|---|---|---|
| `root + "/" + userPath` | Traversal, unauthorized file access | Opaque ID + authorization + FD confinement |
| `if startswith(root)` | Prefix collision, encoding/traversal | Component-aware confinement and kernel-backed resolution |
| `realpath` then reopen | TOCTOU | Open FD then `fstat`/use that exact FD |
| `lstat` then `open` | Entry can change in between | `O_NOFOLLOW`/`openat2` and trusted directories |
| Blocking only literal `../` | Encoding/normalization bypass | Boundary canonicalization + basename policy |
| Final `O_NOFOLLOW` yet trusting full path | Intermediate symlink | Walk directory FDs/`openat2` |
| Letting users choose secret paths | Confused deputy/leak | Separate routes for user objects vs. platform secrets |
| World-writable directory for privileged files | Symlink/rename/hard-link risks | App-private root, UID/GID/ACLs, and ownership |
| `chmod -R 777` to fix permissions | Broad data read/write exposure | Fix owner/mount/path per least privilege |
| `privileged=true` to handle mounts | Vast privilege escalation | Fix storage/CSI/UID policy |
| Mounting Docker socket into app | Daemon/host control | Artifact API or scoped volumes |
| `COPY .env` then `RUN rm` | Secrets in OCI layers | Secret mounts, context hygiene, rebuild/rotate |
| Secret via env var expecting auto-update | App keeps old value | Controlled rollout/restart |
| Secret via `subPath` expecting auto-refresh | Misses updates unlike whole projection | Mount whole volume or roll out |
| Blocking all symlinks in kubelet Secrets | Breaks projection | Classify trust domains |
| `tar.extractall` on user uploads unfiltered | Traversal/links/special files | Safe filters, limits, confined extraction |
| Scanning only merged filesystem | Misses hidden layers | Layer-aware secret scanning |
| Deleting file and assuming risk is gone | Backups/snapshots/caches | Revoke/rotate, lifecycle, and retention |
| Trusting unredacted `kubectl describe` outputs | Exposes metadata/paths | Scoped RBAC, sanitized evidence |

## 36. DevSecOps Secure Storage Implementation Checklist

### A. APIs and Untrusted Paths

- [ ] Identify the origin of every user-controlled path, filename, archive entry, and storage key.
- [ ] Verify authorization by principal, tenant, and object ID prior to file access.
- [ ] Never let users choose root directories or paths to credentials.
- [ ] If the API needs only a basename, reject separators, NUL, absolute paths, `.`, and `..`.
- [ ] Enforce Unicode/case-folding policies and filename length controls.
- [ ] Never rely solely on `startswith`, `realpath` + reopen, or stripping `../`.
- [ ] Never interpolate user paths into shells; separate argument arrays and path validation.
- [ ] Validate file type, size, content, malware, and quotas.

### B. Symbolic Links and Filesystem APIs

- [ ] Distinguish trusted Secret projections from untrusted uploads and writable shared PVCs.
- [ ] Check symlinks at both the final component and intermediate directories.
- [ ] Use directory FDs, `O_NOFOLLOW` in proper scope, and `openat`/`openat2` when needed.
- [ ] Call `fstat` on the exact FD used; never reopen pathnames after checking.
- [ ] Account for hard links, mount points, procfs magic links, and special files.
- [ ] Ensure root directories have explicit owners, permissions, and trust boundaries.
- [ ] If the OS lacks required guards, fail closed rather than falling back unsafely.
- [ ] Maintain tests with dummy data for traversal, symlinks, TOCTOU, and permission drift.

### C. File Ownership, Creation, and Retention

- [ ] Private directories have proper UID/GID/ACLs/modes, never world-writable.
- [ ] Sensitive files are created with strict modes at creation time rather than `chmod`ded later.
- [ ] Temporary files use safe random-naming APIs, never fixed names under `/tmp`.
- [ ] Exclusive creation/atomic replacement/durability designed properly.
- [ ] Never use `privileged` or `chmod -R 777` to resolve permission errors.
- [ ] Cleanup, snapshots, and backup retention handled separately from `unlink`.
- [ ] Revoke/rotate credentials upon confirmed or suspected exposure.

### D. Docker Images and Runtime

- [ ] Build context excludes `.env`, private keys, kubeconfigs, and backup secrets.
- [ ] BuildKit secret mounts used instead of baking credentials into `ARG`/`ENV`.
- [ ] Build scripts never print/copy secrets into images, logs, provenance, or caches.
- [ ] Secret scanning covers historical OCI layers where supported.
- [ ] Images scanned for SBOM/CVE/secrets and promoted by immutable digest.
- [ ] Read-only rootfs, non-root UID/GID, seccomp/LSM, and minimal capabilities enforced.
- [ ] Writable volumes/tmpfs have explicit owners, size limits, and retention.
- [ ] Never mount host root, Docker socket, or unapproved sensitive `hostPath`.

### E. Kubernetes Secrets and Persistent Storage

- [ ] Secret RBAC, encryption at rest, and Pod/ServiceAccount permissions controlled.
- [ ] Base64 in `Secret.data` never treated as encryption.
- [ ] Verify `defaultMode`, `fsGroup`/CSI ownership in the real environment.
- [ ] Never delete valid `..data` symlinks of native projected Secrets.
- [ ] Proper reload/rollout plans exist for env vars, projected volumes, and `subPath`.
- [ ] PVC access modes never treated as tenant authorization.
- [ ] StorageClass/CSI, snapshots, encryption/keys, and backups reviewed.
- [ ] Never share writable PVCs across trust domains without explicit policy.
- [ ] Effective PodSpec, `volumeMounts`, and actual runtime permissions verified.

### F. Governance and Incident Response

- [ ] Monitoring tracks path rejections, unexpected mounts, secret drift/rotation lag.
- [ ] Logs/metrics/traces contain no raw secrets or sensitive host paths.
- [ ] Incident runbooks exist for traversal, symlink misuse, and secret-in-layer.
- [ ] Exceptions have owners, risk approvals, expiry dates, and post-remediation tests.
- [ ] Never claim a system is secure solely because the image is signed or the Pod is Healthy.

## 37. Evaluation Criteria and Sample Report

### 37.1. Rubric

| Criterion | Meets Expectations When | Below Expectations When |
|---|---|---|
| Threat model | Identifies actors, objects, trust boundaries, and read/write rights | Merely says "file is unsafe" |
| Traversal | Rejects absolute/`..` and enforces object authorization | Only strips `../` strings |
| Symlinks | Distinguishes final, intermediate, and valid projection symlinks | Bans all symlinks identically |
| Hardlink/mount | Recognizes inode aliases, special files, and mount boundaries | Treats `O_NOFOLLOW` as solving everything |
| TOCTOU | Uses FD-based check/use and trusted roots | `realpath` then reopens path |
| Linux APIs | Understands limits of `openat`/`openat2`/`fstat` and kernel versions | Claims a single flag stops all bugs |
| File permissions | Covers UID/GID/mode/ACLs, `fsGroup`, and mount validation | Uses only `chmod 777`/`privileged` |
| Images | Layer-aware secret scan and context hygiene | Assumes `RUN rm` removes from image |
| Kubernetes Secrets | Understands `..data`, env, `subPath`, and rotation | Assumes all updates auto-load in process |
| PVCs | Covers ownership, isolation, snapshots, encryption/retention | Treats access mode as authorization |
| Archives | Blocks traversal/links/special types, enforces quotas | Calls `extractall` regardless of version |
| Labs A–C | Symlinks/hard links/FD/TOCTOU using fixtures | Tries reading secret host files |
| Labs D–G | Mock archives, K8s metadata, tmpfs, source-based policy | Dumps Secret values or mounts host root |
| Lab H | Includes triage, revoke/rotate, rebuild, and evidence | Closes incident because image signature is valid |
| Conclusion | Clearly states PASS/FAIL/NOT_EXECUTED and test limits | Claims production verified from simulations alone |

### 37.2. Sample Report

~~~text
Assignment: secure-storage-005
Environment: Linux/Python/Docker/Kubernetes versions if available
Real credentials used: NO

Assets and boundaries:
  upload root:
  secret projection root:
  PVC/shared storage:
  object authorization:

Path validation:
  rejected traversal cases:
  symlink source and policy:
  hardlink/mount risks:
  trusted root and FD strategy:
  remaining TOCTOU assumptions:

File and runtime policy:
  UID/GID/modes/ACLs:
  readonly rootfs and writable mounts:
  secret rotation mode (env, volume, subPath, CSI):
  image layer scan and build-context controls:
  storage snapshot/retention:

Lab evidence:
  A inode/link metadata: PASS / FAIL / NOT_EXECUTED
  B FD + O_NOFOLLOW: PASS / FAIL / NOT_EXECUTED
  C TOCTOU fixture: PASS / FAIL / NOT_EXECUTED
  D archive member policy: PASS / FAIL / NOT_EXECUTED
  E Kubernetes metadata: PASS / FAIL / NOT_EXECUTED
  F Docker bounded tmpfs: PASS / FAIL / NOT_EXECUTED
  G trust-domain policy: PASS / FAIL / NOT_EXECUTED
  H incident tabletop: PASS / FAIL / NOT_EXECUTED

Findings, owner, remediation evidence, residual risk:
~~~

### 37.3. Practice Scope and Cleanup

No production cluster or real secrets are needed to complete this lesson. Python labs use `TemporaryDirectory` and dummy markers; Docker labs run only short containers with `--rm` and no host data mounts. If the environment disallows symlinks, hard links, or Docker, record `NOT_EXECUTED` and explain the missing prerequisite.

Never run `rm -rf /tmp/*`, `docker system prune`, `kubectl delete pod --all`, or delete shared PVCs to "clean up the lab". Delete only resources you own, following change/ownership policies.

## 38. References

Verify APIs/behavior against the actual kernel, Python, Docker, Kubernetes, and CSI driver versions in use:

1. [Linux openat2(2)](https://man7.org/linux/man-pages/man2/openat2.2.html) — `RESOLVE_BENEATH`, `RESOLVE_IN_ROOT`, `RESOLVE_NO_SYMLINKS`.
2. [Linux open(2)](https://man7.org/linux/man-pages/man2/open.2.html) — `O_NOFOLLOW`, `O_EXCL`, directory descriptors.
3. [Linux path_resolution(7)](https://man7.org/linux/man-pages/man7/path_resolution.7.html) — symlink/mount resolution.
4. [Linux symlink(7)](https://man7.org/linux/man-pages/man7/symlink.7.html) — symbolic/magic links.
5. [Python os](https://docs.python.org/3/library/os.html) and [tempfile](https://docs.python.org/3/library/tempfile.html) — FD/temporary files.
6. [Python tarfile](https://docs.python.org/3/library/tarfile.html) and [zipfile](https://docs.python.org/3/library/zipfile.html) — archive extraction.
7. [Docker bind mounts](https://docs.docker.com/engine/storage/bind-mounts/) — host-path exposure.
8. [Docker volumes](https://docs.docker.com/engine/storage/volumes/) and [tmpfs](https://docs.docker.com/engine/storage/tmpfs/) — runtime storage.
9. [Docker Build secrets](https://docs.docker.com/build/building/secrets/) — secret mounts instead of `ARG/ENV`.
10. [OCI Image Specification](https://github.com/opencontainers/image-spec) — layers and whiteouts.
11. [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — projection, env, rotation, `subPath`.
12. [Kubernetes Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — `hostPath`, Secret, projected, `emptyDir`.
13. [Kubernetes Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — PVC/CSI.
14. [Kubernetes Secrets Good Practices](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) — RBAC and storage.
15. [Kubernetes Encryption at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/) — datastore encryption.
16. [Kubernetes Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — `fsGroup` and `runAsUser`.
17. [Kubernetes Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — `hostPath`/privileged.
18. [OWASP Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal) — threat model.
19. [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) — validation and limits.
20. [Secrets Store CSI Driver](https://secrets-store-csi-driver.sigs.k8s.io/) — driver-specific external secrets/rotation.

## 39. Summary: Trust the Exact File Object, Not Just the Path

Inside a container, a pathname is not by itself a trust boundary. Symlinks, hard links, mount points, procfs magic links, or renamed directories can cause an application to open a different object than intended. Checking a path and then reopening it also introduces **TOCTOU** risk.

Seven principles:

1. **Separate trust domains:** user uploads, shared PVCs, image layers, and Kubernetes Secret projections have distinct symlink/ownership policies. Do not treat all symlinks as bad by default.
2. **Authorization before file access:** principal/tenant/object ID decides access; never use user-provided absolute paths.
3. **Syscall-level confinement:** trusted directory FDs, properly scoped `O_NOFOLLOW`, `openat`/`openat2`, `fstat` on the real FD; never `realpath` + reopen alone.
4. **Least privilege:** non-root UID/GID, file modes/ACLs, read-only rootfs, bounded volumes, no unnecessary `hostPath`/privileged/Docker sockets.
5. **Full-lifecycle protection:** build contexts, OCI layer history, logs, runtime Secrets, and PVC backups/snapshots can all contain sensitive data. Deleting one file does not erase all copies; upon credential exposure, revoke/rotate.
6. **Understand Kubernetes rotation:** `..data` is a valid symlink in native Secret projections; env, `subPath`, and old FDs behave differently, so verify the app actually reloads.
7. **Verify with evidence:** test with dummy markers, audit permissions/mounts, check secret scans and runtime policies, record explicit PASS/FAIL/NOT_EXECUTED; image signatures or healthchecks do not replace storage security.

In **DEVSECOPS_CONTAINER_SECURITY**, the decisive question is: **"Who controls the pathname, which inode does the kernel open, what can the process read/write, across which layers or copies does sensitive data still exist, and what evidence confirms privileges are never exceeded?"**
