# ReadOnlyRootFilesystem and Temporary Directory Volumes

> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chapter:** Pod Protection  
> **Focus:** Configuring a read-only container root filesystem via `readOnlyRootFilesystem: true`, provisioning dedicated approved writable paths via temporary volumes like `emptyDir`, understanding permissions, resources, data lifecycle, and verifying enforcement on Docker/Kubernetes.

## 1. Learning Objectives and Opening Scenario

After this lesson, learners can:

1. Explain the differences between **image layers**, the **container writable layer**, a **read-only root filesystem**, and **volume mounts**.
2. State the exact meaning of `securityContext.readOnlyRootFilesystem: true` in Kubernetes and `docker run --read-only` in Docker.
3. Analyze what an application needs to write to `/tmp`, `/var/tmp`, `/run`, caches, PID sockets, upload staging, or logs, and design **purpose-scoped writable volumes** instead of disabling read-only rootfs.
4. Distinguish disk-backed `emptyDir` from memory-backed `emptyDir.medium: Memory`; explain when files survive **container restarts** and when they disappear upon **Pod deletion/replacement**.
5. Set appropriate UID/GID, `fsGroup`, `volumeMounts`, `sizeLimit`, and resource requests/limits without resorting to `chmod -R 777` or `privileged`.
6. Execute **negative tests** (writes to rootfs fail) and **positive tests** (writes to the dedicated temporary volume succeed); distinguish configuration from runtime behavior.
7. Identify limitations of read-only rootfs: sensitive data can still be read, RW volumes remain modifiable, memory/tmpfs does not equal encryption/leak prevention, and applications can still be abused via temporary directories.
8. Complete Docker and Kubernetes labs in isolated environments, troubleshoot real scenarios, and follow rollout checklists and incident response procedures.

**Scenario:** A `pdf-preview` service in Kubernetes begins throwing `Permission denied` after the security team mandates `readOnlyRootFilesystem: true`. A developer reacts by removing this control so the app can write to `/tmp` and `/var/cache/pdf` as before. The app runs, yet the rootfs becomes runtime-modifiable again, increasing exposure if an application vulnerability lets a process write unintended files.

Better design: keep the **rootfs read-only**, identify exact directories the app must write, mount `emptyDir` or `tmpfs` at **exact paths**, enforce capacity limits, assign proper UID/GID, and verify no writable paths remain outside approved scope.

Remember from the start: **a read-only root filesystem is a hardening layer to reduce impact, not a complete sandbox or data protection solution.** This lesson connects across the DevSecOps container security module: image builds, secrets, runtime privileges, Pod policies, CNI, CSI, monitoring, and incident response.

## 2. Three Distinct Filesystem Surfaces

### 2.1. Image, Writable Layer, and Volumes

```mermaid
flowchart TD
    IMG["OCI image: immutable layers by digest"] --> ROOT["Root filesystem visible inside container"]
    RW["Container writable layer (when permitted)"] --> ROOT
    ROOT --> APP["Application process"]
    TMP["Disk/memory emptyDir: mounted at /tmp"] --> APP
    RUN["Dedicated emptyDir: mounted at /run/app"] --> APP
    PV["PVC / hostPath: other data mounts"] --> APP
    SC["securityContext.readOnlyRootFilesystem = true"] --> ROOT
    SC -. "Does not automatically set volumes to RO" .-> TMP
    SC -. "Does not automatically set volumes to RO" .-> PV
```

- **Image layers:** artifacts built, scanned, signed, and distributed via registry; the digest identifies image contents.
- **Container writable layer:** writable layer normally provided by the runtime on top of rootfs; modifications here do not alter the image digest and typically vanish with the container lifecycle.
- **Volume mount:** filesystem or storage attached at a container path with its **own** mount mode and lifecycle. Volumes remain writable even when rootfs is read-only.

Example:

```text
Application root filesystem:   /usr /etc /opt/app ...  -> read-only
Application temporary path:    /tmp                 -> emptyDir RW
App PID / Unix socket:         /run/app             -> emptyDir RW
Input data:                    /data/input          -> PVC/ConfigMap/Secret RO
Durable output data:           /data/output         -> PVC as required
```

Enabling `readOnlyRootFilesystem: true` **does not** render every path inside the container unwritable: separate mounts (e.g., `emptyDir`, RW PVCs, `/dev/shm`, or runtime-managed system mounts depending on platform) retain their own properties. Always inspect the **entire mount table**, not just a single flag.

### 2.2. Read/Write Differs from Access Permissions

A `rw` mount does not automatically grant Linux write permissions. If a Pod runs as UID 10001 while a directory allows only root writes, the app still receives `Permission denied`. Conversely, `ro` blocks writes through that mount **even when the file mode is 0777**. Evaluate the combination of:

| Condition | Role |
|---|---|
| `readOnlyRootFilesystem` | Prohibits writes to the container's rootfs |
| `volumeMounts[].readOnly` | Constrains each individual mount per container |
| UID/GID, supplementary groups | Determines process identity for permission checks |
| POSIX mode/ACL | Allows or denies read/write per file/directory |
| SELinux/AppArmor and host policies | Can deny access even when POSIX mode allows |
| Volume plugin/filesystem | Determines mount capability, ownership, resize, backing store |
| Resource limits and node pressure | Caps usage or triggers eviction/OOM when writing data |

### 2.3. Pre-Existing Directories in the Image Do Not Stay Writable

Many base images pre-create `/tmp` (often mode `1777`), `/var/tmp`, and `/var/cache`. When rootfs switches to RO, mode `1777` **cannot override a read-only mount**. Without a volume mounted at `/tmp`, writes may return `Read-only file system`.

Similarly, if the image **lacks** `/run/app`, running `mkdir /run/app` at startup will fail if its parent sits on the RO rootfs and write access isn't provisioned. Prepare paths in the image/mount layout or mount volumes at locations allowed by the runtime and needed by the app, then test in a real environment.

## 3. Kubernetes readOnlyRootFilesystem: Where Exactly Does It Go?

### 3.1. Placed Under Container securityContext

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: readonly-concept
  namespace: app-lab
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      securityContext:
        readOnlyRootFilesystem: true
```

This is a **minimal illustrative snippet**, not complete Pod hardening. `readOnlyRootFilesystem` sits under **`spec.containers[].securityContext`**, not Pod-level `spec.securityContext`. Every init container, sidecar, and ephemeral container has its own securityContext that must be checked.

Omitting this field usually means **read-only rootfs is not requested** by that setting; do not assume image defaults or another policy enforce it.

### 3.2. More Complete Least-Privilege Pod Example

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: readonly-reference
  namespace: app-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: temporary
          mountPath: /tmp
          readOnly: false
  volumes:
    - name: temporary
      emptyDir:
        sizeLimit: 32Mi
```

**Points to verify:**

- `runAsUser/runAsGroup/runAsNonRoot`: process does not run as UID 0; effective only if app and image support it.
- `fsGroup`: can help grant group permissions for supported volume types, including emptyDir in many setups; **verify actual owner/mode**, especially with other CSI drivers.
- `seccompProfile: RuntimeDefault`, `allowPrivilegeEscalation: false`, and drop ALL capabilities are separate hardening layers.
- `readOnlyRootFilesystem: true`: image-only rootfs, does not block writes to `/tmp` when backed by a volume.
- `emptyDir.sizeLimit`: temporary data budget for the volume within node measurement/enforcement capabilities, not an absolute filesystem-independent quota guarantee.
- `automountServiceAccountToken: false`: suitable if the app does not call the Kubernetes API; does not disable other cloud workload identities automatically.

For production workloads, this template still requires network policies, image digest/signature checks, probes, secret delivery, and resource sizing. With a real BusyBox image, `/tmp` already exists; mounting emptyDir obscures the underlying image directory at that mount path.

### 3.3. Multi-Container Pods: RO Is **Per Container**

```yaml
# PodSpec excerpt illustrating two containers mounting the same volume.
spec:
  containers:
    - name: api
      image: registry.example.invalid/api@sha256:<approved-digest>
      securityContext:
        readOnlyRootFilesystem: true
      volumeMounts:
        - name: scratch
          mountPath: /tmp
          readOnly: false
    - name: helper
      image: registry.example.invalid/helper@sha256:<approved-digest>
      securityContext:
        readOnlyRootFilesystem: false
      volumeMounts:
        - name: scratch
          mountPath: /scratch
          readOnly: false
  volumes:
    - name: scratch
      emptyDir: {}
```

The snippet above **intentionally shows a policy violation** on container `helper`. Even though `api` has a RO rootfs, helper still has a writable rootfs. Furthermore, both can write to the shared `scratch` emptyDir. If helper is compromised, it can alter files read by the main app. Policies must inspect **every container and all volume mounts**, including init and ephemeral containers.

### 3.4. Does PSA Restricted Mandate RO Rootfs?

**Do not claim that Pod Security Standards Restricted mandates `readOnlyRootFilesystem: true` by default.** Restricted enforces controls such as non-root, seccomp, privilege escalation, and capabilities depending on version, yet RO rootfs **is not a standardized universal requirement of Restricted**.

If your organization mandates RO rootfs for all application containers, enforce **an additional policy** via a policy engine/admission controller or CI/GitOps validation, accounting for system workloads needing exceptions and negative tests. PSA `warn`/`audit` modes do not block Pods; only `enforce` rejects non-compliant Pods.

## 4. Investigating Where an Application Writes

### 4.1. Grouping Temporary Paths

| Path / Data Type | Practical Examples | Recommended Design |
|---|---|---|
| `/tmp` | Temporary files for image/PDF processing, unzip, compiler temp | `emptyDir` or `tmpfs` with quota and proper permissions |
| `/var/tmp` | Temporary files surviving longer than a single process | Dedicated volume if genuinely needed; clear retention |
| `/run` or `/run/app` | PID files, Unix domain sockets, runtime locks | Small volume, usually `emptyDir`, never mount host `/run` |
| `/var/cache/myapp` | HTTP caches, ML models/shaders, or thumbnails | Bounded emptyDir if regenerable; PVC if persistence needed |
| `/var/log/myapp` | App-written log files | Prefer stdout/stderr; if files required, dedicated volume and rotation |
| `/data/input` | Data source supplied by another service | Read-only PVC, or ConfigMap/Secret if appropriate |
| `/data/output` | Outputs requiring durability | PVC/object storage; never emptyDir for critical data |
| `$HOME`, `~/.cache` | Python/Java/Node/npm runtime caches, user home directory | Set allowed `HOME`/cache paths; volume if needed |
| `/etc` or `/usr` | App attempts to modify image configs/binaries at runtime | **Fix image/app design**, do not grant broad RW volumes |

### 4.2. Inventory Before Changing Configuration

From code, Dockerfiles, and staging logs, identify:

1. Which startup commands create files? PIDs, locks, caches, temp, logs, downloads.
2. Which environment variables do libraries/runtimes default to? `TMPDIR`, `HOME`, `XDG_CACHE_HOME`, Java temp dir, Python `tempfile.gettempdir()`.
3. Does startup run migrations, `chmod`, `chown`, download binaries, or write configs into `/etc`?
4. Which files must survive **container restarts**, **Pod recreation**, and **node loss**?
5. Maximum size, file counts, retention duration, and which containers need shared read/write access?
6. Are secrets, personal data, or sensitive outputs written into temp/cache/logs?
7. Are any writable directories on `PATH`, plugin search paths, or locations from which the app loads executables/code?

**Inventory deliverable:** a table mapping `path → purpose → producer/consumer → required lifetime → volume type → mode/owner → max size → cleanup/monitoring`. Do not add volumes for every "possibly writable" path when only a few are actually needed.

### 4.3. Symptoms of Enabling RO Prematurely

- `Read-only file system` when creating temporary files.
- `Permission denied` when a new mount has unsuitable ownership even though the volume is RW.
- `No such file or directory` if the runtime cannot create a parent dir or the app assumes the path already exists.
- App fails to create PID/socket files in `/run`.
- JVM, Python, Node.js, or rendering libraries fail to initialize caches/temp dirs.
- A log agent sidecar or init container crashes even though the main app container runs.
- Readiness probes fail because the app never finished booting, not necessarily due to a kubelet/CRI bug.

**Do not immediately revert to `readOnlyRootFilesystem: false` or `chmod 777`.** Identify the path, error type (RO mount vs. POSIX permission), UID/GID, and actual volume mounts.

## 5. emptyDir: Pod-Lifecycle Temporary Storage

### 5.1. Default Disk-Backed emptyDir

```yaml
volumes:
  - name: scratch
    emptyDir:
      sizeLimit: 128Mi
```

When using `emptyDir: {}` or omitting medium, Kubernetes normally backs emptyDir with the node's **local ephemeral storage**. Contents may persist across **container crashes/restarts within the same Pod**, but are cleared when the **Pod is removed from the node**. Recreating a Deployment/Pod does not restore previous contents; container restart differs from Pod recreation.

Security and operational implications:

- Local data may reside on node storage; it is not automatically encrypted simply because it is an emptyDir.
- If sensitive data is stored, apply encryption/minimal retention per your threat model; do not treat `/tmp` as a secret store.
- Disk-backed emptyDir competes for space with image layers, logs, and other Pods on the node.
- Under limit exhaustion or node pressure, the Pod may be **evicted** or writes may fail; exact outcome depends on kubelet measurement/quotas, filesystem, and node config.
- EmptyDir is not a backup; use PVCs/object storage for durable data.

### 5.2. Memory-Backed emptyDir: `medium: Memory`

```yaml
volumes:
  - name: fast-temporary
    emptyDir:
      medium: Memory
      sizeLimit: 32Mi
```

With `medium: Memory`, kubelet mounts a memory-backed tmpfs. It remains **temporary to the Pod**, not persistent disk. Data written to tmpfs consumes **RAM**, can count against the writing container's memory usage/limits, and can contribute to OOM/memory pressure. Do not equate `sizeLimit` with the app's RSS limit or an absolute "OOM-proof" guarantee.

| Criterion | Disk-Backed `emptyDir` | `medium: Memory` |
|---|---|---|
| Primary storage | Node local ephemeral storage | tmpfs/memory |
| Lifecycle | Tied to Pod | Tied to Pod |
| Survives container restart in same Pod | Typically yes | Typically yes |
| Survives Pod deletion/replacement | No | No |
| Primary resource to manage | Ephemeral-storage, disk/inodes, node pressure | Memory limit, OOM/pressure, tmpfs size |
| Best suited for | Bounded temp/cache files without extreme speed needs | Small, high-speed temp files; select sensitive data per threat model |
| Avoid for | Data requiring durability | Unbounded large caches; treating tmpfs as a secret store |
| Monitoring required | Disk usage, inodes, eviction | Memory RSS/working set, tmpfs usage, OOM |

**Never claim memory-backed emptyDir can never swap, cannot be dumped, or is unconditionally safe for secrets.** Swapping, core dumps, node policies, and runtime behavior depend on OS and Kubernetes configuration. When storing secrets, still enforce tight permissions, avoid logging, clean up promptly, and harden nodes.

### 5.3. sizeLimit and ephemeral-storage Quotas Are Separate Layers

Three limits are frequently confused:

1. `emptyDir.sizeLimit` — budget for **one emptyDir volume**, whose enforcement depends on environment support.
2. `resources.requests/limits.ephemeral-storage` — **local ephemeral storage** managed by the scheduler/kubelet per container/Pod on the node when measurement/enforcement is enabled and the node filesystem supports it.
3. `resources.requests/limits.memory` — memory budget, directly relevant to `emptyDir.medium: Memory`.

Example:

```yaml
resources:
  requests:
    cpu: 50m
    memory: 64Mi
    ephemeral-storage: 64Mi
  limits:
    cpu: 250m
    memory: 192Mi
    ephemeral-storage: 256Mi
```

**Explanation:** with disk-backed emptyDir, total local ephemeral storage usage can aggregate container writable layers, container logs, and disk-backed emptyDir volumes (per kubelet measurement). **Memory-backed emptyDir is not counted identically to disk-backed volumes toward ephemeral-storage quotas**; it consumes memory. Do not set `emptyDir.sizeLimit: 128Mi` and assume `limits.ephemeral-storage: 64Mi` guarantees the Pod can always hold 128Mi; limits can intersect and trigger earlier eviction or write failures.

Node filesystem layout, quota support, disk scanning intervals, and open-but-deleted files can cause metrics/enforcement to differ from expectations. Perform **monitoring and negative tests on real node pools**, rather than relying on one YAML field to prevent disk pressure.

### 5.4. Relationship Between Mounts and Data Lifecycle

```text
Pod A is created
  ├── container #1 starts -> writes /tmp/result
  ├── container #1 crashes -> restarts inside the same Pod A
  │      └── /tmp/result may still exist in emptyDir
  ├── container #2 in Pod A mounts same volume -> sees result
  └── Pod A is deleted/evicted/replaced
         └── emptyDir is cleaned up; Pod B does not receive Pod A's result
```

**Applications must assume temporary files may not exist** when a new Pod starts. If a pipeline step needs to pass files across Pods, use object storage, PVC/CSI, or an appropriate durable mechanism—never use emptyDir as a long-lived queue or bucket.

## 6. Permissions for Temporary Volumes

### 6.1. Numeric UID/GID, Not Usernames

In Linux, the kernel checks numeric UID/GID, supplementary groups, ACLs, mode bits, and LSMs. For a non-root Pod:

```yaml
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    fsGroup: 10001
```

- `runAsUser` and `runAsGroup` set process identity within their declared scope.
- `fsGroup` adds a group and can affect ownership/permissions on volumes supported by plugins/runtimes; for emptyDir, it is commonly used to grant group access.
- `fsGroup` **does not guarantee every CSI driver, hostPath, NFS share, or mounted file will be chowned as expected**. Consult driver documentation and test.
- Mounting `readOnly: false` does not grant write access if the directory lacks group write bits or the process lacks matching group membership.
- Setting `HOME=/tmp` helps runtimes locate a writable target, yet does not fix `/tmp`'s mode or ownership.

### 6.2. Permission denied vs. Read-only file system Require Different Remedies

| Symptom | Likely Cause | How to Check |
|---|---|---|
| `Read-only file system` | RO mount or RO rootfs | `/proc/self/mountinfo`, PodSpec volumeMounts/readOnly |
| `Permission denied` | UID/GID, mode/ACL, LSM, parent dir | `id`, `stat`, `ls -ld`, SELinux/AppArmor logs |
| `No space left on device` | Disk/inodes/quota or tmpfs full | Node ephemeral-storage, df, inodes, emptyDir.sizeLimit |
| `Killed (OOM)` | Process or memory-backed emptyDir exceeded budget | Pod terminated.reason, memory metrics |
| `No such file or directory` | Wrong mountPath, missing parent or config | `ls`/PodSpec/image layout, mount paths |
| Files disappear after restart | New Pod created or wrong mount | Pod UID, volume type, rollout/eviction events |
| Shared temp files overwritten | Multi-container sharing RW volume | All volumeMounts, ownership, per-app directories |

**Never resort to `chmod -R 777`, `chown -R /`, or a privileged init container as a knee-jerk reaction.** Choose narrow paths, proper UID/GID/groups, and inspect runtime state. Keep RO rootfs enabled while resolving permissions.

### 6.3. Sticky Bit, `umask`, and Safe Temporary Files

- For shared directories like `/tmp`, mode `1777` (sticky bit) restricts other users from deleting or renaming files they do not own in standard POSIX cases; it does not encrypt file contents.
- Use `mktemp` or secure temporary file libraries, avoiding predictable fixed filenames vulnerable to symlink/race conditions.
- Set `umask 077` when creating temp files with sensitive info; avoid broad `0666`/`0777` modes across files.
- If multiple containers mount the same emptyDir with the same UID/GID, they can read and modify each other's data; **do not treat a shared temp directory as a security boundary between containers**.
- Purge temporary files periodically in the app, enforce TTLs, and avoid retaining data past job completion.

### 6.4. When to Use Multiple Volumes Instead of One Shared `/tmp`?

For example, `pdf-preview` handles three file types:

1. Untrusted user uploads → `/tmp/uploads`.
2. Internal regenerable cache → `/var/cache/pdf`.
3. Process PID/socket → `/run/pdf`.

Separate volumes can be created per path with **different** size limits, UID/GIDs, retention, and mount modes. Lumping them together allows a path traversal or cache poisoning bug to tamper with another component's files. Still, separate volumes do not fully isolate data if the same container/process holds write permissions to all three; enforce application-layer controls too.

## 7. Multi-Layer Hardening and Limitations

### 7.1. What Does RO Rootfs Help With?

- Reduces the ability to modify binaries, configs, and packages baked into the image rootfs.
- Makes certain forms of persistence or download-then-execute on the rootfs harder.
- Exposes unexpected runtime file writes by applications early in staging.
- Forces teams to manage write paths explicitly, reducing Pod-to-Pod drift.

It **does not** mean:

- A process cannot write anywhere (RW temp volumes still exist).
- A script cannot be downloaded into `/tmp` and executed if mount flags and policies allow it; read-only does not mean `noexec`.
- Secrets cannot be read or exfiltrated over the network; protecting confidential data requires separate controls.
- Dangerous processes cannot run, use capabilities, reach runtime sockets, or abuse cloud IAM.
- Every Pod with RO rootfs satisfies Pod Security Restricted, image trust, or CNI policies.

### 7.2. Risks of Writable Temporary Directories

| Threat | Context | Control |
|---|---|---|
| Temp-file symlink/race | App uses predictable filenames in `/tmp` | `mktemp`, safe open flags, dedicated directories |
| Cache poisoning | Sidecar or untrusted input modifies cache | Avoid sharing caches across trust zones; checksums/integrity |
| Execution from temp | Scripts/binaries placed in writable volume | Never execute code from temp, restrict exec paths, runtime policies |
| Disk/inode DoS | Unbounded uploads/decompression | Quotas, size limits, rate limits, file count/TTL |
| Tmpfs OOM | Memory-backed volume grows rapidly | Memory limits, sizeLimit, metrics |
| Data leakage | Temp contains PII/tokens with broad file mode | Tight permissions, data-layer encryption where needed, cleanup |
| Cross-container tampering | Shared RW emptyDir within a Pod | Restrict each mount's permissions, avoid unnecessary sharing |
| HostPath exposure | Replacing emptyDir with node `/tmp` mount | **Never mount host paths** when only temporary storage is needed |

### 7.3. Pod Security, Image Trust, and Networking Remain Essential

A production deployment needs:

- **Image:** built from trusted bases, CVE scanned, SBOM, signed, and deployed by digest.
- **Process:** `runAsNonRoot`, `allowPrivilegeEscalation: false`, capability drops, seccomp RuntimeDefault.
- **Filesystem:** RO rootfs, minimal RW volumes, no hostPath/runtime sockets, tight temp permissions.
- **Network:** NetworkPolicy/egress gateway genuinely enforced by CNI; SSRF protections.
- **Identity:** least-privilege ServiceAccount RBAC/IAM, secure secret delivery.
- **Node:** patched kubelet/CRI/OCI runtime/kernel/CSI/CNI and host file security.
- **Detection:** logs for filesystem write failures, tmpfs/disk usage, OOM/evictions, and file integrity where appropriate.

**Technical conclusion:** RO rootfs is an important enforcement layer, yet insufficient alone; the entire Pod still shares the kernel/node and infrastructure policies.

## 8. Docker: Simulating Read-Only Rootfs and tmpfs

### 8.1. Enabling `--read-only`

```bash
# Run only on a Docker daemon/lab host you own.
docker run --rm --read-only \
  alpine:3.23 \
  sh -c 'cat /etc/os-release >/dev/null; id'
```

This command only reads a file and needs no writes. If an app needs temporary space, another filesystem must be provided at the exact target path.

### 8.2. Provisioning Memory-Backed `/tmp` with `--tmpfs`

```bash
docker run --rm \
  --read-only \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m,mode=1777 \
  alpine:3.23 \
  sh -ec '
    id
    touch /tmp/demo
    printf "TEMP_OK\n" > /tmp/demo
    cat /tmp/demo
    grep " /tmp " /proc/self/mountinfo
  '
```

**Expected:** `/tmp/demo` is created and read despite RO rootfs. `--tmpfs` here is Docker-specific, distinct from Kubernetes `emptyDir`, though serving the same goal of providing a writable temporary mount.

Depending on Docker platform/version and rootless settings, tmpfs/mount options may vary. Never enable `--privileged` to force the lab to PASS. If the app requires another directory, mount that exact path rather than disabling RO rootfs.

### 8.3. Docker Compose: `read_only` and `tmpfs`

```yaml
# Reference example, not a pre-existing app/image.
services:
  worker:
    image: registry.example.invalid/worker@sha256:<approved-digest>
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    tmpfs:
      - /tmp:rw,nosuid,nodev,size=16m,mode=1777
```

The image digest is a placeholder; replace it with an approved artifact. Compose `read_only` protects the root filesystem while other mounts retain independent permissions. If persistent output is required, use a dedicated volume; do not store durable outputs in tmpfs.

## 9. Kubernetes: Designing Pods with Minimal Write Paths

### 9.1. Sample Configuration for a Document-Processing Service

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: pdf-preview
  namespace: app-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: pdf-preview
  template:
    metadata:
      labels:
        app: pdf-preview
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsUser: 10001
        runAsGroup: 10001
        runAsNonRoot: true
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.invalid/pdf-preview@sha256:<approved-digest>
          ports:
            - containerPort: 8080
          env:
            - name: TMPDIR
              value: /tmp
            - name: XDG_CACHE_HOME
              value: /var/cache/pdf
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
              ephemeral-storage: 64Mi
            limits:
              cpu: 500m
              memory: 384Mi
              ephemeral-storage: 256Mi
          volumeMounts:
            - name: temp-files
              mountPath: /tmp
              readOnly: false
            - name: app-cache
              mountPath: /var/cache/pdf
              readOnly: false
            - name: app-run
              mountPath: /run/pdf
              readOnly: false
      volumes:
        - name: temp-files
          emptyDir:
            sizeLimit: 64Mi
        - name: app-cache
          emptyDir:
            sizeLimit: 64Mi
        - name: app-run
          emptyDir:
            medium: Memory
            sizeLimit: 8Mi
```

**Template for review, do not apply verbatim:** registry/digest are placeholders, namespace may not exist, and the actual application may have different filesystem/permission, logging, probe, port, and IAM requirements. The combined disk-backed emptyDir budget (64Mi + 64Mi) and ephemeral-storage limit (256Mi) do not cover arbitrary log/writable-layer spikes; size according to the workload. Memory-backed `/run/pdf` consumes RAM and does not waive memory limit sizing.

### 9.2. Why Not Mount One Large PVC as a "Shared /tmp"?

When data is strictly temporary, backing `/tmp` with a persistent PVC can cause sensitive files or caches to outlive the Pod and increases tenant/replica cross-talk. EmptyDir fits when:

- Files are regenerable and scoped to a single Pod.
- Losing files when a Pod is replaced is acceptable.
- Capacity is estimated and monitored.

PVC/object storage is necessary when data **must persist or transfer across Pods**, though data permissions and backup/restore must be designed separately. Strictly avoid node `hostPath: /tmp` merely to "fix Permission denied."

### 9.3. Treat Init Containers and Sidecars as Real Workloads

With multiple containers:

- Enable RO rootfs for **each** eligible container, including init containers and sidecars.
- If an init container must pre-populate files for the app, control ownership/mode and shared volumes without needlessly running as root/privileged.
- Mount the same emptyDir at appropriate paths and set `volumeMounts[].readOnly: true` for consumers that only read.
- Avoid sharing temp volumes across containers in different trust zones wherever possible.
- If a sidecar keeps a RW rootfs, do not claim "the entire Pod is read-only" just because the main container sets the RO flag.

### 9.4. Watch Out for Runtimes/Tooling Writing Files Automatically

Runtimes and tools write to different default locations:

| Runtime/Tool | Common Paths | Appropriate Adjustment |
|---|---|---|
| Python tempfile | `/tmp` or `TMPDIR` | Mount `/tmp`, set `TMPDIR` if needed |
| Java/JVM | `java.io.tmpdir`, library-dependent | Set `-Djava.io.tmpdir=/tmp` in tested Java options |
| Node.js/npm | `$HOME/.npm` or `$HOME/.cache` | Redirect cache to a dedicated volume; avoid `npm install` at startup |
| Chromium/headless browser | Profile/cache/temp dirs | Dedicated profile/cache flags and temp volume; monitor memory |
| Nginx/web server | PID/client body/cache/log paths | Use non-root image/config with explicit write paths; prefer stdout/stderr |
| Python/pip | `__pycache__` and cache | Pre-compile ahead of time, avoid `pip install` at startup; `PYTHONDONTWRITEBYTECODE=1` if suitable |
| Databases | WAL/data files | **Never** use emptyDir if durability is needed; use proper PVC/storage |

Do not "fix" this by making `/usr/local` writable, leaving the entire rootfs RW, or running containers as root; update the build/startup design to be immutable at runtime.

## 10. Lab A — Docker RO Rootfs: Negative and Positive Tests

**Objective:** directly observe RO rootfs rejecting writes to `/tmp` without a volume, then succeed creating a file inside tmpfs once the proper mount is provided. Do not mount any host directory, runtime socket, or real data.

**Prerequisites:** lab machine with Docker Engine and permission to pull Alpine. All containers use `--rm` and do not touch production apps. Run only on a daemon/machine you own; never on a shared production daemon.

### 10.1. Negative Test: Without a Volume

```bash
docker run --rm \
  --read-only \
  alpine:3.23 \
  sh -ec '
    ls -ld /tmp
    if touch /tmp/should-not-exist 2>/dev/null; then
      echo "FAIL: /tmp unexpectedly writable"
      exit 1
    else
      echo "PASS: /tmp cannot be written without a writable mount"
    fi
  '
```

This step intentionally uses the default Alpine image (without `--user`) to rule out non-root UID issues: even container root cannot write to a RO rootfs mount through standard file operations. **This is not a production deployment template**: production must minimize privileges using non-root/capabilities/LSMs, not just the RO flag.

Expected: `PASS`. If not, check Docker version, image, and command; do not treat a `touch` failure caused by a nonexistent path as sufficient proof—verify `ls -ld /tmp` and mount flags in the next step.

### 10.2. Positive Test: tmpfs Dedicated to `/tmp`

```bash
docker run --rm \
  --read-only \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m,mode=1777 \
  alpine:3.23 \
  sh -ec '
    id
    printf "TEMP_OK\n" > /tmp/check.txt
    cat /tmp/check.txt
    grep " /tmp " /proc/self/mountinfo || true
  '
```

Expected output shows `TEMP_OK`, process UID 10001, and a separate `/tmp` mount entry. If the test fails due to daemon/rootless/OS semantics or different tmpfs flags, document the environment—never enable `--privileged` or open host permissions to "fix" it.

### 10.3. Inspecting Docker Configuration Without Running a Workload

```bash
# Run only if this name does not belong to someone else's container.
docker create \
  --name rofs-lab-inspect \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m,mode=1777 \
  alpine:3.23 sleep 30

docker inspect rofs-lab-inspect \
  --format 'ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}} Tmpfs={{json .HostConfig.Tmpfs}}'

docker rm rofs-lab-inspect
```

Expected: `ReadonlyRootfs=true` and a tmpfs mount entry. `docker create` does not start the process; inspecting config does not replace the runtime test in step 10.2.

### 10.4. Completion Criteria

| Step | PASS Outcome | Meaning |
|---|---|---|
| Without tmpfs | Cannot create file under `/tmp` on RO rootfs | Rootfs blocks writes |
| With tmpfs | Writing and reading temporary file succeeds | Narrowly scoped writable exception |
| Non-root | `id` displays UID/GID 10001 | Separates Linux identity from RO flag |
| Runtime mount | Dedicated mount present at `/tmp` | Verified at runtime rather than guessed from image contents |
| Cleanup | Lab container removed | No leftover test container config |

## 11. Lab B — Kubernetes Negative Test with Read-Only Rootfs

**Objective:** before providing an `emptyDir`, prove that a Pod **cannot write into the image rootfs `/tmp`**, without impacting other Pods or namespaces.

**Prerequisites:** dedicated kind or lab Kubernetes cluster with CNI/runtime supporting Pod securityContext and permissions to create namespaces/Pods. If the cluster enforces policies forbidding tags or requiring digests/signers, use an organization-approved image; **never disable policies**.

### 11.1. Create a Test Namespace

```bash
kubectl create namespace rofs-lab
kubectl label namespace rofs-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest \
  --overwrite
```

Run only in a lab cluster you own. If the namespace already exists, **do not overwrite** someone else's labels; choose a different lab namespace name and update all commands/manifests consistently. In production, evaluate pinning a tested Pod Security Standards version instead of always using `latest`.

### 11.2. Negative Test Pod Without Mounting `/tmp`

Save as `pod-rofs-negative.yaml` in your lab directory:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: rofs-negative
  namespace: rofs-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: test
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "Check /tmp permissions:"
          ls -ld /tmp
          echo "Try write /tmp/negative.txt:"
          if touch /tmp/negative.txt; then
            echo "FAIL: rootfs /tmp unexpectedly writable"
            exit 1
          else
            echo "PASS: write to rootfs /tmp denied"
          fi
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 8Mi
        limits:
          cpu: 100m
          memory: 32Mi
```

Run server-side dry-run first before applying on the lab cluster:

```bash
kubectl apply --dry-run=server -f pod-rofs-negative.yaml
kubectl apply -f pod-rofs-negative.yaml

kubectl -n rofs-lab get pod rofs-negative -o wide
kubectl -n rofs-lab logs pod/rofs-negative -c test
```

**Expected in logs:** error message `Read-only file system` when attempting to write `/tmp/negative.txt`, followed by `PASS`. Because the container intentionally exits 0 after an **expected failure**, the Pod may enter `Succeeded` status rather than `Ready`.

If logs report `Permission denied` or `No such file or directory`, distinguish the cause: permissions or file layout may differ, so do not prematurely conclude RO rootfs is proven. If the image lacks `/tmp`, choose a valid lab image with a standard temp directory, or inspect the mount table directly.

### 11.3. Cleanup

```bash
kubectl -n rofs-lab delete pod rofs-negative --ignore-not-found
```

Do not delete the namespace immediately if continuing to the next practice steps.

## 12. Lab C — Kubernetes emptyDir for `/tmp` and `/run/app`

**Objective:** on the **same Pod**, prove rootfs remains RO while the UID 10001 app can write to two specific temporary volumes; observe disk-backed and memory-backed emptyDir.

### 12.1. Positive Test Manifest

Save as `pod-rofs-positive.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: rofs-positive
  namespace: rofs-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          id
          printf 'TEMP_OK\n' > /tmp/check.txt
          printf '%s\n' "$$" > /run/app/worker.pid
          cat /tmp/check.txt
          cat /run/app/worker.pid
          echo 'READY_FOR_INSPECTION'
          exec sleep 3600
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
          ephemeral-storage: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
          ephemeral-storage: 64Mi
      volumeMounts:
        - name: scratch
          mountPath: /tmp
          readOnly: false
        - name: runtime-files
          mountPath: /run/app
          readOnly: false
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 16Mi
    - name: runtime-files
      emptyDir:
        medium: Memory
        sizeLimit: 8Mi
```

Note: `fsGroup` helps manage group ownership/permissions on emptyDir depending on node setup. If permissions fail, check `id`, `stat`, and mount modes; do not switch the app to root or `chmod 777`. If your cluster enforces image signature policies, pick an approved artifact instead of relaxing policy.

### 12.2. Apply and Observe

```bash
kubectl apply --dry-run=server -f pod-rofs-positive.yaml
kubectl apply -f pod-rofs-positive.yaml

kubectl -n rofs-lab wait \
  --for=condition=Ready pod/rofs-positive --timeout=120s

kubectl -n rofs-lab logs pod/rofs-positive -c app
```

Expected output shows `TEMP_OK` and `READY_FOR_INSPECTION`. If the Pod is not Ready, check Events and logs before blaming `readOnlyRootFilesystem`:

```bash
kubectl -n rofs-lab describe pod rofs-positive
kubectl -n rofs-lab get events --sort-by=.lastTimestamp
```

### 12.3. Inspect UID/GID, Directory Permissions, and Mounts

```bash
kubectl -n rofs-lab exec rofs-positive -c app -- \
  sh -c '
    id
    ls -ld /tmp /run/app
    cat /tmp/check.txt
    cat /run/app/worker.pid
    grep -E " /tmp | /run/app " /proc/self/mountinfo
  '
```

Add an inspection step for rootfs without creating real files:

```bash
kubectl -n rofs-lab get pod rofs-positive -o json | jq '
  .spec.containers[]
  | {name, readOnlyRootFilesystem: .securityContext.readOnlyRootFilesystem,
     volumeMounts}
'
```

**Accurate conclusion:** PodSpec requests RO rootfs, `/tmp` is a disk-backed RW emptyDir, `/run/app` is a memory-backed RW emptyDir; the app can write to both paths. To **measure rootfs enforcement** outside `/tmp`, rely on the step 11 negative test or inspect actual mount flags; do not treat a failed `touch` on the root directory by a non-root UID as standalone proof because file modes alone can also reject it.

### 12.4. Monitor Resource Consumption

```bash
kubectl -n rofs-lab describe pod rofs-positive
kubectl -n rofs-lab exec rofs-positive -- \
  sh -c 'df -h /tmp /run/app; du -sh /tmp /run/app'
```

If the cluster has metrics-server and matching RBAC:

```bash
kubectl -n rofs-lab top pod rofs-positive
```

**Do not assume memory volumes are free:** `/run/app` tmpfs counts toward memory and can trigger memory limits/OOM. For disk-backed `/tmp`, monitor node local ephemeral-storage consumption in real environments; `df -h` inside the Pod does not replace monitoring/kubelet eviction diagnostics.

### 12.5. Clean Up Lab C

```bash
kubectl -n rofs-lab delete pod rofs-positive --ignore-not-found
```

Once the Pod is removed, both emptyDirs are cleaned up according to their lifecycle. Never use them to store files requiring persistence.

### 12.6. PASS Matrix

| Check | Expected Result |
|---|---|
| PSA Restricted dry-run | Manifest admitted under lab policy |
| UID/GID | UID/GID 10001, non-root |
| Rootfs securityContext | `readOnlyRootFilesystem: true` |
| `/tmp` volume | Disk-backed RW emptyDir, `check.txt` written |
| `/run/app` volume | Memory-backed RW emptyDir, dummy PID written |
| Negative test | Without `/tmp` mount, write to rootfs `/tmp` denied |
| Resource limits | `sizeLimit` and requests/limits recorded |
| Cleanup | Lab Pod deleted, no production namespace touched |

## 13. Lab D — emptyDir Shared Between Init Container and App

**Objective:** understand that **the same volume in a Pod can be written by an init container and read by the app**, yet the app's read-only mount does not prevent the init container from having written beforehand. This exercise uses no hostPath or real secrets.

### 13.1. Manifest with One Producer and One Consumer

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: rofs-shared-volume
  namespace: rofs-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  initContainers:
    - name: producer
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          printf 'FROM_INIT\n' > /shared/from-init.txt
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 8Mi
        limits:
          cpu: 50m
          memory: 32Mi
      volumeMounts:
        - name: shared-data
          mountPath: /shared
          readOnly: false
  containers:
    - name: consumer
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          cat /shared/from-init.txt
          if touch /shared/should-not-exist; then
            echo 'FAIL: consumer wrote into its RO mount'
            exit 1
          else
            echo 'PASS: consumer mount is RO'
          fi
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 8Mi
        limits:
          cpu: 50m
          memory: 32Mi
      volumeMounts:
        - name: shared-data
          mountPath: /shared
          readOnly: true
  volumes:
    - name: shared-data
      emptyDir:
        sizeLimit: 4Mi
```

### 13.2. Run in Lab Cluster

Save as `pod-rofs-shared.yaml`, then:

```bash
kubectl apply --dry-run=server -f pod-rofs-shared.yaml
kubectl apply -f pod-rofs-shared.yaml

kubectl -n rofs-lab get pod rofs-shared-volume
kubectl -n rofs-lab logs rofs-shared-volume -c producer
kubectl -n rofs-lab logs rofs-shared-volume -c consumer
```

Expected: consumer prints `FROM_INIT` and `PASS: consumer mount is RO`. A Pod with `restartPolicy: Never` may transition to `Succeeded`. If init encounters permission issues, check UID/GID/volume ownership rather than setting `readOnlyRootFilesystem` to false to pass.

### 13.3. Misconceptions to Eliminate

1. **A read-only consumer mount does not prove the source data is immutable.** The preceding producer/init container had write access; with a concurrent sidecar holding a RW mount, files can still change.
2. **RO rootfs on both containers does not block file creation in a producer RW volume.**
3. **EmptyDir does not persist data to a new Pod.** If the consumer needs files from another Pod, use durable storage/APIs.
4. **Producer data may be untrusted.** Verify checksums/signatures or schema if the app executes it or uses it as configuration.

Cleanup:

```bash
kubectl -n rofs-lab delete pod rofs-shared-volume --ignore-not-found

# Delete namespace only if you created it and no one else uses it.
# kubectl delete namespace rofs-lab
```

## 14. Inspecting Configuration and Runtime on Running Pods

### 14.1. Inspect All Container securityContexts

Read-only command (requires `jq`):

```bash
ns="app-lab"

kubectl -n "$ns" get pods -o json | jq -r '
  .items[] as $p
  | (
      ($p.spec.containers // [])
      + ($p.spec.initContainers // [])
      + ($p.spec.ephemeralContainers // [])
    )[] as $c
  | [
      $p.metadata.name,
      $c.name,
      (if ($c.securityContext // {}) | has("readOnlyRootFilesystem")
       then ($c.securityContext.readOnlyRootFilesystem | tostring)
       else "UNSET" end),
      ([($c.volumeMounts // [])[]?
        | (.name + ":" + .mountPath + ":" +
           (if has("readOnly") then (.readOnly | tostring)
            else "UNSET" end))] | join(","))
    ]
  | @tsv
'
```

Use `has("readOnlyRootFilesystem")` to distinguish **false** from **unset**; using `false // "UNSET"` in jq would lose that distinction because `//` treats `false` as falsy.

Output must be reviewed per Pod and **per container**. Do not assume `UNSET` behaves identically to `false` if admission mutation or runtime policy applies another setting; however, if organizational policy mandates explicit `true`, `UNSET` should be flagged/failed.

### 14.2. Inspect Volume Types and Backing

```bash
kubectl -n "$ns" get pods -o json | jq -r '
  .items[] as $p
  | ($p.spec.volumes // [])[]
  | [
      $p.metadata.name,
      .name,
      (if has("emptyDir") then "emptyDir"
       elif has("persistentVolumeClaim") then "PVC"
       elif has("hostPath") then "hostPath"
       elif has("secret") then "secret"
       elif has("configMap") then "configMap"
       else "other" end),
      (.emptyDir.medium // "node-default"),
      (.emptyDir.sizeLimit // "-")
    ]
  | @tsv
'
```

**Note:** for non-emptyDir volumes, the `medium/sizeLimit` columns are placeholders. For memory-backed emptyDir, `medium: Memory` is key for memory OOM assessment; for disk-backed volumes, monitor ephemeral storage.

### 14.3. Observe the Exact Process Mount Table

Inside a lab container with `sh`:

```bash
kubectl -n "$ns" exec <pod-name> -c <container-name> -- \
  sh -c 'id; cat /proc/self/mountinfo'
```

`<pod-name>` and `<container-name>` are placeholders—replace them with authorized targets. Output can be long, so filter by mount path when analyzing; a debug shell's `mountinfo` can differ slightly from another process's namespace details, so target the right process/mount namespace when auditing an application.

### 14.4. Proving Read-Only via **Controlled Negative Testing**

A reliable negative test must satisfy:

- **Authorized target path**: a lab/ephemeral directory, never a secret or production system file.
- **Control case**: verify a path with the same mode is writable when mounted RW.
- **Distinguish errno**: RO mount errors differ from POSIX permissions, nonexistent paths, or SELinux denials.
- **No unintended data**: `touch` tests must use only dummy files and clean up per lifecycle.
- **Cross-check external impact** if hostPath/PVC is involved: confirm host data was untouched.
- **Record full context**: Pod UID, imageID, securityContext, mount path, exit code/logs, node, and timestamp.

A failed `touch /etc/test` under UID 10001 **does not prove** RO rootfs by itself, as it would also fail on a RW rootfs if `/etc` denies writes to that user. Lab B tests `/tmp`, which is normally user-writable on a RW rootfs, making it a stronger verification.

## 15. Monitoring Temp Volumes, Evictions, and Operational Failures

### 15.1. Key Indicators to Track

| Signal | Suggested Source | Interpretation |
|---|---|---|
| `Read-only file system` | Container logs/startup errors | App attempted rootfs write; missing approved mount |
| `Permission denied` | App logs, UID/mode, LSM audit | Mount is RW but process lacks permission or blocked by policy |
| Rapid tmpfs volume growth | Metrics/`df`/memory usage | OOM risk, tmpfs size limit |
| Growing disk-backed emptyDir | Kubelet/node ephemeral-storage metrics | Eviction risk, impact on co-located Pods |
| `Evicted`/node disk pressure | Pod Events, Node Conditions | Node storage/quotas; investigate logs, cache, and image GC |
| `OOMKilled` | Pod containerStatuses, node memory | Runtime memory consumption, including tmpfs |
| Sidecar writing to shared emptyDir | Volume mounts, process monitoring | Opened trust boundary; app data at risk of tampering |
| Temp file containing secrets | DLP/secrets scan, app logs/forensics | Data leak; tighten retention/ACL |
| Rootfs mount reverted to RW | PodSpec diff, admission audit | Policy drift or improper exception |

Do not treat the absence of alerts as proof that no writable paths exist. An app can write smoothly to a RW volume without raising errors. Periodically review PodSpecs, runtime mount tables, and negative tests.

### 15.2. When a Pod Is Evicted Due to Local Ephemeral-Storage

Preferred procedure:

1. Check `kubectl describe pod` and Node Conditions to confirm eviction reason.
2. Identify disk-backed emptyDir, logs, writable layer, image cache, and filesystem layout.
3. Compare `resources.requests/limits.ephemeral-storage`, `emptyDir.sizeLimit`, and actual workload usage.
4. Prune/cache-evict data at the **application or storage lifecycle layer**, rather than raising limits indefinitely.
5. Tune node capacity, quotas, alerts, and scheduling with Platform/SRE.
6. Load-test in staging and evaluate impact on co-located Pods.
7. Never manually delete kubelet/CRI snapshot directories or production logs for a "quick cleanup" without a runbook.

### 15.3. When tmpfs Triggers OOM

- Inspect `status.containerStatuses[].lastState.terminated.reason` and memory metrics.
- Compare tmpfs size, written data, and the container's memory limit.
- Move large/non-sensitive data to disk-backed emptyDir if reasonable, or increase resources carefully after sizing.
- Tune streaming/libraries to lower peak memory; not every file belongs in RAM.
- Do not assume `emptyDir.sizeLimit` automatically creates a memory reservation or memory limit.

### 15.4. Where Should Logs Go?

Containerized apps should normally write to stdout/stderr for collection by the runtime/kubelet/log agent. Writing logs temporarily to `/tmp` loses incident evidence when the Pod is deleted. If log files are unavoidable:

- Use a dedicated volume path with rotation, quotas, and retention.
- Ship logs to a protected system via least privilege.
- Never mount host `/var/log` or a runtime socket just to give the app a place to log.
- Avoid writing tokens/private keys/PII to logs or temp; redaction cannot undo creating a secret file on disk.

## 16. Policy-as-Code: Enforcing RO Rootfs Without Creating Dangerous Bypasses

### 16.1. Why Is an Additional Policy Needed?

**Pod Security Standards Restricted does not require every container to set `readOnlyRootFilesystem: true`.** To enforce an enterprise baseline, Platform/Security teams need a supplementary policy engine/admission rule or CI check. Never assume "the namespace enforces Restricted" means all rootfs mounts are RO.

Policies must inspect:

- `containers`, `initContainers`, and `ephemeralContainers` per API/policy engine capability.
- Standalone Pods and Pod templates in Deployment, StatefulSet, DaemonSet, Job, CronJob.
- The RO field in **container.securityContext**, not an invented field in Pod-level securityContext.
- Each RW mount: source, destination, volume type, size, and consumer trust level.
- Service account permissions, privileged mode, hostPath, and runtime sockets to prevent "enabling RO while opening dangerous volumes."
- Exceptions with owner, rationale, expiration, compensating controls, and negative tests.

### 16.2. Policy Pseudocode

```yaml
# POLICY PSEUDOCODE — not an executable Kyverno/Gatekeeper manifest.
workloadFilesystemPolicy:
  appliesTo: [Pod, Deployment, StatefulSet, DaemonSet, Job, CronJob]
  allContainers:
    require:
      readOnlyRootFilesystem: true
      allowPrivilegeEscalation: false
      capabilitiesDrop: [ALL]
  writableMounts:
    allowed:
      - {type: emptyDir, path: /tmp, bounded: true}
      - {type: emptyDir, path: /run/app, bounded: true}
      - {type: approvedPVC, path: /data/output, reviewed: true}
    forbidden:
      - unapprovedHostPath
      - containerRuntimeSocket
      - hostRootFilesystem
  exceptions:
    require: [owner, approval, reason, expiry, compensatingControls]
  enforcement:
    - CIValidation
    - AdmissionDeny
    - RuntimeAudit
```

This illustrates logic, **not an applicable Kubernetes resource**. When implementing, use the supported engine's schema and test against the actual cluster version. CI gates validate pre-release, admission deny blocks Pod creation, and runtime verification checks **actual enforcement on nodes**.

### 16.3. Policy Negative Tests

| Manifest/Scenario | Expected When RO Rootfs Policy Enforces |
|---|---|
| App RO, bounded emptyDir at `/tmp` | Allowed if other requirements pass |
| App omits readOnlyRootFilesystem | Rejected if org requires explicit true |
| App sets `readOnlyRootFilesystem: false` | Rejected unless approved exception exists |
| App RO but sidecar RW | Rejected or requires separate exception |
| Init container RW rootfs violating baseline | Rejected or requires specific need review |
| HostPath to node root or runtime socket | Rejected under dedicated hostPath/socket policy |
| RW PVC for reviewed persistent storage | Allowed per scope and IAM/storage controls |
| Memory emptyDir too large relative to memory budget | Rejected or warned per resource policy |
| Expired exception or wrong ServiceAccount | Rejected, alerted, and sent for re-review |

For legacy apps not yet ready for RO, plan a write-path inventory and fix the image/startup. **Do not switch an entire production namespace to `warn` just to work around one failing Pod.**

## 17. Real-World Scenario — PDF Renderer Fails When RO Is Enabled

A `pdf-preview` service runs as UID 10001 with RO rootfs, disk-backed emptyDir at `/tmp` (128Mi), tmpfs at `/run/app` (16Mi), memory limit 256Mi, and ephemeral-storage limit 256Mi. Under increased load, some requests fail.

| Symptom | Causes to Check | Resolution |
|---|---|---|
| `Read-only file system: /var/cache/fontconfig` | Font cache lacks a dedicated mount | Move cache to a path with a provisioned volume |
| `Permission denied: /tmp/report.pdf` | Volume ownership/group/ACL | Check `id`, `stat`, `fsGroup`, and mount flags |
| `No space left on device` | emptyDir.sizeLimit, node disk/inodes, or quota | Check usage, shrink files and concurrency |
| `OOMKilled` | JVM/Chromium memory usage, growing tmpfs | Monitor memory, cap temp usage/concurrency |
| Files persist after container restart | EmptyDir belongs to Pod | Clean up to avoid reading stale request files |
| Files vanish after Pod rollout | New Pod does not keep old emptyDir | Do not use emptyDir for durable data |
| Files modified by sidecar | Shared RW volume across trust boundary | Separate volumes/permissions, check cache integrity |

**Remediation path:** gather logs/Events, classify errors, inventory app write paths, provision targeted volumes, reduce concurrency/file sizes, and re-verify RO rootfs and resource limits. Do not solve it by granting privileged mode or making the entire rootfs RW.

## 18. Incident Tabletop — Suspicious Executable Appears in Temporary Directory

**Hypothetical scenario:** a Pod has RO rootfs, yet both the app and a sidecar mount a RW `emptyDir` at `/tmp`. The sidecar receives external input and creates temp files with predictable names. Runtime monitoring spots an unfamiliar executable in `/tmp`. There is no confirmed proof yet that it executed or that credentials leaked.

### 18.1. Triage Before Acting

1. **RO rootfs does not stop files from appearing inside a RW emptyDir**; identify which process wrote it and which Pod owns the volume.
2. Are there files containing secrets/PII, scripts, configs, or forensic artifacts?
3. Did the application process execute code, load plugins, or read configs from `/tmp`?
4. Is there anomalous API/network/credential activity matching the timestamp?
5. Is there confirmed compromise evidence or only suspicious file creation so far?
6. Deleting the Pod **destroys emptyDir**, potentially erasing evidence. Preserve artifacts safely per runbook before cleanup.

### 18.2. Suggested Runbook

| Phase | Actions |
|---|---|
| Triage | Record Pod UID, image digest, node, init/sidecar specs, timestamp, and file metadata |
| Containment | Isolate input/Pod safely; stop further writes and protect data |
| Evidence | Store hashes, logs, mount flags, file metadata, and process/network events in restricted storage |
| Scope | Correlate unknown file against execs, IAM access, DNS/egress, logs, and secret exposure |
| Remediation | Use safe temp-file APIs, isolate volumes across trust zones, minimize runtime privileges |
| Release | Build/test/scan/sign new image; deploy by digest and verify Pod imageID |
| Validation | Run RO negative test, volume positive test, and anti-tampering tests across containers |
| Follow-up | Update detections, TTLs, memory/disk quotas, and incident runbooks |

Never run `rm -rf /tmp` on the host, never restart the entire cluster to "clear" temp files, and never jump to concluding RCE from a single file of unknown origin.

## 19. Pre-Production Checklist

### 19.1. Permissions and Filesystems

- [ ] `readOnlyRootFilesystem: true` declared at the proper level for every eligible app/sidecar/init container.
- [ ] Pod Security Restricted distinguished from organizational RO rootfs policies.
- [ ] Negative tests verify rejection for containers missing/setting false RO flag and for hostPath/sockets.
- [ ] Non-root UID/GID, `allowPrivilegeEscalation: false`, capability drops, and seccomp/LSM reviewed.
- [ ] No `privileged` mode or root init containers used as shortcuts for permission errors.
- [ ] `readOnlyRootFilesystem` and `volumeMount` flags verified at runtime, not just YAML.
- [ ] Host `/tmp`/`/run` or runtime sockets never mounted for temporary storage.
- [ ] Temp files use safe names and tight modes/`umask`; untrusted temp contents are never executed.

### 19.2. Write Paths and Data

- [ ] `/tmp`, `/var/tmp`, `/run`, caches, logs, and `$HOME` inventoried.
- [ ] Writable volumes mounted strictly at approved paths.
- [ ] When multiple containers share a volume, producer/consumer permissions are evaluated.
- [ ] Temporary vs. persistent data separated; durable outputs use PVC/object storage.
- [ ] Disk-backed emptyDir has sizeLimit, ephemeral-storage sizing, and node disk/inode monitoring.
- [ ] Memory-backed emptyDir has sizeLimit/memory budget; OOM and cgroup impacts understood.
- [ ] Files holding tokens/private keys/PII do not outlive immediate need.
- [ ] App handles recreating temp files after Pod replacement, never assuming emptyDir durability.
- [ ] Temp cleanup, rate limiting, upload size caps, and concurrency controls implemented.
- [ ] Logs/forensics do not depend on ephemeral temp files lost upon Pod deletion.

### 19.3. DevSecOps and Operations

- [ ] Images from trusted sources, scanned/SBOM, signed/provenance verified per release policy.
- [ ] Admission/CI gates enforce RO baseline and time-bound exceptions with owners.
- [ ] Kubelet/CRI/kernel/CSI/node resource metrics tracked by Platform.
- [ ] Monitoring alerts on RO errors, permission errors, OOM, evictions, and policy drift.
- [ ] CNI/NetworkPolicy, ServiceAccount RBAC/IAM, and secrets controlled independently.
- [ ] Staging load tests balance memory/ephemeral-storage on realistic node pools.
- [ ] Runbook exists to isolate and preserve evidence before deleting suspected compromised Pods.
- [ ] Post-rollout verification confirms behavior rather than treating `kubectl apply` as PASS.

## 20. Common Misconceptions

**"readOnlyRootFilesystem blocks all filesystem writes inside a Pod."** No. Separate mounts like emptyDir/PVC maintain independent permissions.

**"Restricted requires readOnlyRootFilesystem."** It is not a default requirement; add an explicit organizational policy if mandated.

**"/tmp in the image already has mode 1777, so RO rootfs still allows writes there."** False. A RO mount rejects writes regardless of mode bits.

**"Non-root cannot write /tmp, so we must run as root."** No. Check ownership, fsGroup, ACLs, and mount flags.

**"fsGroup guarantees auto-chown across all hostPath/CSI volumes."** No. Behavior depends on the volume type, driver, and permission mechanism.

**"emptyDir is wiped when a container restarts."** Not necessarily; emptyDir is bound to the Pod lifecycle, not a single process run.

**"emptyDir keeps data after a Pod is deleted and recreated."** No. Use PVC/object storage for durability.

**"tmpfs doesn't count toward memory and won't cause OOM."** False. Memory-backed emptyDir consumes RAM.

**"sizeLimit guarantees a node never hits disk pressure."** False. Nodes still hold logs, writable layers, inodes, and measurement limits.

**"RO rootfs prevents running malware from /tmp."** Not automatically; restrict code loading/execution and enforce application controls.

**"tmpfs is an unconditionally secure secret store."** No. Check permissions, platform swap/dump policies, retention, and cross-container access.

**"Only the main container needs RO rootfs."** No. Init/sidecar/ephemeral containers and shared volumes must all be reviewed.

**"Hit Read-only file system? Turn off the flag to make it run."** No. Find the exact write path, provide a scoped volume, or fix the app.

## 21. Review Questions and Answers

1. Under which securityContext level does `readOnlyRootFilesystem` reside?  
   **Answer:** Container level (including init/ephemeral containers), not Pod-wide securityContext.
2. Does RO rootfs automatically flip a RW volume mount to RO?  
   **No.**
3. Why is `/tmp` mode `1777` insufficient when rootfs is RO?  
   **Because the RO mount denies writes.**
4. Does emptyDir persist across a container restart in the same Pod?  
   **Typically yes**, as long as the Pod has not been removed.
5. Does emptyDir survive Pod recreation?  
   **No.**
6. Which resource does a Memory-backed emptyDir consume?  
   **Memory**, which can lead to OOM.
7. What does disk-backed emptyDir consume?  
   **Local ephemeral-storage**, disk space, and inodes.
8. Why does `touch /etc/test` failing as UID 10001 not prove RO rootfs?  
   **Because `/etc` permissions may already prohibit writes even on a RW rootfs.**
9. When should you choose a PVC over emptyDir?  
   **When data requires durability/restore or cross-Pod sharing.**
10. Why can a sidecar sharing a RW emptyDir be dangerous?  
    **Because it can modify data read by the main app.**
11. What is a safer way to create temp files than fixed filenames?  
    **Use `mktemp`/standard temp-file APIs with tight permissions.**
12. Does PSA Restricted require RO rootfs?  
    **No.**
13. Why does fsGroup not fix permissions on every volume?  
    **It depends on the driver/volume type and node setup.**
14. How does `Permission denied` differ from `Read-only file system`?  
    **POSIX/ACL/LSM vs. RO mount**; verify mount flags and process identity.
15. Does RO rootfs replace NetworkPolicy, secret management, or IAM?  
    **No.**
16. What should you do when Chromium tries to write a cache?  
    **Redirect the cache to an appropriate temporary volume while keeping RO rootfs.**
17. Why shouldn't you mount the node's `/tmp` via hostPath?  
    **It opens access to node data outside Pod boundaries.**
18. Can a container still write temp files with RO rootfs enabled?  
    **Yes**, via a RW mount provisioned at the target path.
19. During an incident needing files inside emptyDir, why not delete the Pod immediately?  
    **Because deleting the Pod destroys emptyDir and forensic evidence.**
20. What is required to declare a deployment secure?  
    **Artifact, Pod policy, runtime, volume, resource, IAM, network, monitoring, and negative tests all PASS.**

## 22. References

- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — RO rootfs, UID/GID, fsGroup, capabilities.
- [Kubernetes — emptyDir Volumes](https://kubernetes.io/docs/concepts/storage/volumes/#emptydir) — Pod lifecycle, memory medium, sizeLimit.
- [Kubernetes — Local Ephemeral Storage](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/#local-ephemeral-storage) — Requests/limits and measurement.
- [Kubernetes — Resource Management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — Memory, CPU, storage, and OOM.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline and Restricted.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — Enforce, audit, warn.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Container restarts and Pod recreation.
- [Kubernetes — Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/) — stdout/stderr and runtime logs.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — Durable data, PVC, and CSI.
- [Docker — Run Reference](https://docs.docker.com/reference/cli/docker/container/run/) — `--read-only` and `--tmpfs`.
- [Docker — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/) — tmpfs options and limits.
- [Docker Compose — Services](https://docs.docker.com/reference/compose-file/services/#read_only) — `read_only` in Compose.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — Defense in depth.
- [NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final) — Application Container Security Guide.

**Key Takeaway:** Set the container's root filesystem to **read-only** to limit image file modification, then provision **small writable temporary volumes at exact paths with proper permissions and lifecycles**. Choose disk-backed or `medium: Memory` `emptyDir` according to workload needs, verify quotas/memory, and validate both **negative tests on rootfs** and **positive tests on temp mounts**. Never mistake RO rootfs for protection of all volumes, secrets, network traffic, or Pod identity.
