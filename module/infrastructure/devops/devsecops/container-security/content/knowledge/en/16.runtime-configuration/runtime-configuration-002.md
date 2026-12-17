# Read-Only Root Filesystem and Necessary Writable Directories

> **Chapter:** Runtime Configuration  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Context:** Container security must span from image design, vulnerability scanning, SBOM, registry protection, and image verification to Linux permissions, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response. An already-verified image can still be modified **at runtime** if a process can write to the container's filesystem layer. Configuring a read-only root filesystem narrows the mutable surface while requiring explicit provisioning of only the places the application **genuinely needs to write**.

## Learning Objectives

After this lesson, learners can:

1. Explain container image layers and the container writable layer, the meaning of a **read-only root filesystem**, and the limitations of this mechanism.
2. Use Docker `--read-only` and Kubernetes `securityContext.readOnlyRootFilesystem: true`; distinguish the root filesystem from `tmpfs`, `emptyDir`, PVCs, and other volume mounts.
3. Inventory application write paths (temp files, caches, PIDs/sockets, logs, uploads, persistent data), choose storage with appropriate lifecycle/quotas, and avoid broad writable mounts.
4. Combine a read-only root filesystem with non-root UID, `allowPrivilegeEscalation: false`, dropped capabilities, seccomp, memory/storage limits, and volume access controls.
5. Complete Docker and Kubernetes labs: observe `Read-only file system` errors, provision a minimal writable directory, inspect mounts/UID/quotas, and verify an actual Pod.
6. Build checklists, application migration workflows, and CI/admission checks to detect non-compliant configurations.

**Lesson scope:** A read-only root filesystem is a **defense-in-depth** layer for Linux containers; it **does not** make an image completely secure, does not block an attacker from reading secrets, accessing the network, executing code in RAM, or modifying volumes still mounted writable. Do not confuse it with immutable tags in a registry or image digest pinning.

## 1. Why Make the Root Filesystem Read-Only?

Normally, a container runs on an image with read-only base layers plus **a writable layer on top**. Processes inside the container can create, modify, or delete files in the union filesystem (within Linux permissions and mount settings). An RCE vulnerability could be exploited to drop scripts, alter configs, install tools, plant executables, or tamper with runtime contents at writable paths.

When the root filesystem is locked down, the container's base filesystem is mounted **read-only**. Attempts to write to paths without a dedicated writable volume fail; the application must explicitly use writable areas provisioned strictly for its needs.

~~~mermaid
flowchart TD
    IMG["Built image<br/>read-only layers"] --> ROOT["Runtime root filesystem<br/>read-only"]
    ROOT --> APP["Application process<br/>non-root"]
    APP --> E1["/etc /usr /app<br/>immutable"]
    APP --> TMP["/tmp<br/>tmpfs / emptyDir"]
    APP --> RUN["/run/app<br/>PID or UNIX socket"]
    APP --> STATE["/data<br/>PVC only when persistence is needed"]
    APP --> LOG["stdout/stderr<br/>runtime logging"]
    TMP -. "Writable mount" .-> W["Grant write access only<br/>to paths truly needed"]
    RUN -. "Writable mount" .-> W
    STATE -. "Controlled writability" .-> W
~~~

**Practical effects:**

- Makes it harder or impossible to **modify files on the rootfs** after image release; keeps the running environment consistent with the inspected image.
- Reduces opportunities to drop malicious files, overwrite binaries/configs, or cover tracks by altering contents on the rootfs.
- Forces development teams to discover and classify write paths: caches, temp files, state, and secrets are no longer mixed into the container's writable layer.
- Improves misconfiguration detection: an unexpected write to `/usr` or `/etc` fails visibly rather than silently mutating artifacts.

**What it does not guarantee:** Attackers can still interact with writable volumes, open file descriptors, process memory, APIs, the network, and granted credentials. Containers with high privileges (`privileged`, capabilities, host mounts) expose other attack vectors beyond the rootfs; therefore parallel privilege constraints remain essential.

## 2. Distinguishing Filesystem Layers and Storage Objects

### 2.1. Image Layers, Writable Layer, and Runtime Rootfs

In the OCI image model, an image contains a config and content layers; when a container starts, the runtime combines the image layers to present the filesystem visible at `/`. Unless read-only is enabled, many runtimes add a container-specific writable layer. Modifying a file on the rootfs via copy-on-write **does not change the image digest stored in the registry**.

Thus there are distinct concepts:

| Term | Meaning | Example |
| --- | --- | --- |
| **Image digest** | Hash of the manifest/index identifying the pulled artifact | `repo/app@sha256:...` |
| **Writable container layer** | Writes occurring in a normal container runtime layer | File written to `/var/tmp` while rootfs is still writable |
| **Read-only root filesystem** | Prohibits modifying the container's base filesystem within the runtime mount scope | Docker `--read-only` / Kubernetes `readOnlyRootFilesystem` |
| **Writable volume mount** | Separate storage attached to a mount path, writable even when rootfs is read-only | `/tmp` tmpfs, `/work` emptyDir, `/data` PVC |
| **Readonly volume mount** | Volume attached to a container where processes can only read | ConfigMap/Secret/projected volume, or `volumeMounts[].readOnly: true` |

**Order of effect:** `readOnlyRootFilesystem: true` locks the rootfs; it **does not automatically make every mount read-only**. If you mount a writable volume at `/app`, contents at that path can still be modified; moreover, a mount shadows files originally present in the image at that same path.

### 2.2. Special Filesystems

Paths such as `/proc`, `/sys`, `/dev`, and certain runtime-managed mounts have special semantics; do not treat them as simple copies of the image rootfs. A read-only rootfs does not mean every kernel-related operation is denied. Restricting device access, mount propagation, privileged mode, Linux capabilities, seccomp, and namespaces remains crucial.

### 2.3. Where Do Docker and Kubernetes Configure It?

- **Docker CLI:** `docker run --read-only` applies to the created container; explicit `--tmpfs` / `--mount` mounts can be added.
- **Docker Compose:** `services.<name>.read_only: true`, declaring `tmpfs` and `volumes` intentionally.
- **Kubernetes:** `spec.containers[].securityContext.readOnlyRootFilesystem: true` applies **per container**, not as a shared flag inherited from Pod `securityContext`. Main containers, init containers, and sidecars must each be checked individually.
- **Windows containers:** Support depends on runtime/OS, and Linux examples cannot be applied directly. The labs below assume a Linux container runtime.

## 3. Inventorying Write Paths — A Required Step Before Locking Rootfs

Do not enable `readOnlyRootFilesystem` and then attach an `emptyDir` to all of `/var` or `/app` as a quick fix. That creates a broad writable area, shadows image files, and defeats the purpose of control.

### 3.1. Classification Table of Common Write Paths

| Need | Common paths | Recommended storage | Lifecycle / risks |
| --- | --- | --- | --- |
| App temp files | `/tmp`, `/var/tmp`, `TMPDIR` | `tmpfs` or `emptyDir` with quota and proper permissions | Ephemeral data; must limit size and accept loss on Pod replacement |
| PID files, UNIX sockets | `/run`, `/var/run/app` | `tmpfs`/`emptyDir` scoped strictly to the needed directory | Do not store business state; socket permissions must be tight |
| Regenerable cache | `/var/cache/app`, `XDG_CACHE_HOME` | `tmpfs` or disk `emptyDir`, separated from binaries/configs | Limit capacity to prevent DoS from cache bloat |
| Language bytecode/cache | `__pycache__`, package caches, temp compilation | Prefer pre-building or disabling writes; if required, redirect cache to a dedicated dir | Avoid writing into source/code rootfs |
| Application logs | `/var/log/app` | Prefer **stdout/stderr** collected via runtime/agent | Writable log files can be lost, fill disk, or be tampered with |
| Temp uploads / file processing | `/work/uploads` | Dedicated directory with quota; validate data, delete after processing | Untrusted input, risk of disk exhaustion or abuse |
| Long-lived data | `/data`, `/var/lib/app` | PVC/CSI or managed storage service | Separate backup, permissions, encryption, consistency, and lifecycle |
| Secrets/CA configs | `/etc/secrets`, `/etc/ssl` | Secret/projected volume **read-only**; manage rotation | Never allow the app to modify secrets arbitrarily |
| Application code/config | `/app`, `/usr/local/bin`, `/etc/app` | Keep inside image or read-only config | Do not use writable volumes to modify binaries/code at runtime |

**Separate reads from writes:** An application reading TLS certificates in `/etc/ssl/certs` does not mean it needs write access there. Many libraries actually write session caches only to `/tmp` or `$HOME/.cache`.

### 3.2. How to Inventory Write Paths

1. Read application/framework documentation and identify files created during **startup**, request handling, logging/tracing, certificate rotation, cron jobs, and exception handling.
2. Test in a sandbox environment with a read-only rootfs, capturing errors with codes `EROFS` (read-only filesystem), `EACCES` (permissions), `ENOSPC` (out of space), and `ENOMEM`/OOM.
3. Distinguish **temporary** writes from **persistent** writes; define maximum size, retention, who can read, and whether the data is sensitive.
4. If temporary files are needed, configure `TMPDIR` or the runtime's equivalent variable, provision the narrowest possible mount, and test functionality.
5. Check whether dependencies/sidecars/init containers share the same mounts; the main app might not write, while an agent/sidecar requires cache/sockets.
6. After making changes, run integration tests and test high-load/disk-full scenarios; do not conclude success just because the Pod reaches `Running`.

### 3.3. Examples for Common Runtimes

| Runtime/software | Easily overlooked write paths | Approach |
| --- | --- | --- |
| **Python** | `__pycache__`, `tempfile`, `$HOME/.cache` | Pre-build dependencies, `PYTHONDONTWRITEBYTECODE=1`, `TMPDIR=/tmp`; redirect caches to dedicated mount |
| **Java/JVM** | `java.io.tmpdir`, heap dumps/crash logs, agent temp | `-Djava.io.tmpdir=/tmp`; proactively design dump storage and quotas; avoid sending large dumps to small tmpfs |
| **Node.js** | package-manager cache, transpilation cache, temp downloads | Package pre-built artifacts; point `XDG_CACHE_HOME` or package-manager cache to a dedicated writable area |
| **Nginx** | PID file, proxy/temp/cache paths, file logs | Configure PID/cache/temp in `/run`/`/var/cache/nginx` with appropriate mounts; log to stdout/stderr; non-root port |
| **Minimal Go binary** | OS temp, upload temp, application cache | Use `os.TempDir()` with `TMPDIR`, bounded scratch; no shell needed in image |
| **Database** | WAL/data files, transaction logs, lock files | Use PVC/storage suitable for fsync/backup; **do not** place primary data in tmpfs or emptyDir lost on Pod deletion |

## 4. Docker: Enabling Read-Only Rootfs with Minimal Write Access

### 4.1. Basic Configuration

~~~bash
# Example on Linux Docker Engine / Docker Desktop Linux containers:
docker run --rm --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,mode=1777,size=16m \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  busybox:1.36 sh -c '
    echo "writable /tmp" >/tmp/result.txt
    cat /tmp/result.txt
  '
~~~

**Meaning of the options:**

- `--read-only`: mounts the rootfs read-only; grants no writable volumes beyond declared mounts or runtime-managed mounts.
- `--tmpfs /tmp:...`: adds an in-memory temporary writable area at `/tmp`. `size=16m` caps mount capacity; `mode=1777` sets standard temp directory permissions (sticky bit).
- `nosuid,nodev,noexec`: reduces the ability to use certain dangerous files from the temporary area **if the application does not need to execute from it**. If the app must execute temporary files, `noexec` will break it; redesign or make a verified exception rather than silently dropping hardening.
- `--user 10001:10001`: runs the process as non-root. Enabling `--read-only` alone does not change the UID.
- `--cap-drop ALL` and `no-new-privileges`: reduce privilege escalation avenues outside file scope.

**Limitations:** Depending on runtime/kernel, exact mount details and flags may vary; check `docker inspect` alongside actual behavior rather than trusting exit code 0 alone.

### 4.2. Writable Volumes Remain Writable

~~~bash
# Lab example only: adds /work on tmpfs, NOT writing to rootfs.
docker run --rm --read-only \
  --tmpfs /work:rw,nosuid,nodev,noexec,mode=0700,uid=10001,gid=10001,size=8m \
  --user 10001:10001 \
  busybox:1.36 sh -c '
    echo "ephemeral" >/work/state.txt
    cat /work/state.txt
  '
~~~

If you mount a writable volume or bind mount to `/app` or `/etc`, the process can modify contents at that path even though the rootfs is read-only. **Mount location and permissions matter just as much as the read-only flag.** With host bind mounts, you must also consider host file ownership, Linux SELinux/AppArmor, Docker Desktop file sharing, and the risk of overwriting real host files.

### 4.3. Illustrative Docker Compose

~~~yaml
services:
  app:
    image: registry.example.invalid/team/api@sha256:<INDEX_DIGEST>
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    tmpfs:
      - /tmp:rw,nosuid,nodev,noexec,mode=1777,size=16777216
    environment:
      TMPDIR: /tmp
      HOME: /tmp
~~~

The image reference contains a placeholder and **cannot be deployed verbatim**. In production, replace it with an actual verified root/manifest digest, define appropriate networks/ports/secrets/volumes and resource limits, and avoid passing credentials as environment variables visible via `docker inspect` when safer secrets mechanisms exist.

## 5. Kubernetes: Configuring Per-Container and Per-Write-Area Settings

### 5.1. Placing `readOnlyRootFilesystem` at the Right Level

In Kubernetes, the field resides at:

~~~yaml
spec:
  containers:
    - name: app
      securityContext:
        readOnlyRootFilesystem: true
~~~

**Do not** place `readOnlyRootFilesystem` under `spec.securityContext` expecting every container to inherit it; this is a field on **Container.securityContext**. If a Pod has multiple containers, init containers, or ephemeral debug containers, inspect configurations/exceptions for each individually.

### 5.2. Volume Types to Choose From

| Mechanism | How long does it persist? | Use for | Warnings |
| --- | --- | --- | --- |
| `emptyDir: {medium: Memory}` | Lives with the Pod; lost when Pod is deleted | Small temp files, PIDs/sockets, high-speed caches | Uses RAM; counts toward memory usage; OOM/pressure if too large |
| `emptyDir: {}` | Lives with the Pod; lost when Pod is deleted | Medium-sized regenerable cache or scratch | Uses node ephemeral storage; requires quotas and eviction monitoring |
| PVC / CSI | Depends on StorageClass/PV and reclaim policy | Durable data, controlled shared state | Separate IAM/ACL/encryption/backup, concurrency, and permissions |
| ConfigMap / Secret / projected | Managed by Kubernetes; normally mounted read-only | Configuration, authorized certificates/secrets | Do not use as cache write directory; secrets still need RBAC and rotation |
| `hostPath` / writable host mount | Directly attaches host resources | Special cases requiring high privilege and approval | Risk of host escape/corruption; avoid in regular apps |

**Key points:** `emptyDir` persists across **container restarts within the same Pod**, but is deleted when the **Pod is deleted or replaced**; it must never be used for recoverable business data. `emptyDir.medium: Memory` uses `tmpfs`, and its data can count toward memory usage rather than relying solely on `ephemeral-storage` limits. When using disk-backed `emptyDir`, `ephemeral-storage` and eviction policies apply, depending on how the node measures storage.

### 5.3. Minimal Compliant Pod Example

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: rofs-demo
  labels:
    app: rofs-demo
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36
      command: ["/bin/sh", "-ec"]
      args:
        - |
          echo "tmp-ok" > /tmp/output.txt
          echo "work-ok" > /work/state.txt
          cat /tmp/output.txt /work/state.txt
          sleep 3600
      resources:
        requests:
          cpu: 10m
          memory: 32Mi
          ephemeral-storage: 16Mi
        limits:
          memory: 128Mi
          ephemeral-storage: 96Mi
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop:
            - ALL
      volumeMounts:
        - name: temp
          mountPath: /tmp
        - name: scratch
          mountPath: /work
  volumes:
    - name: temp
      emptyDir:
        medium: Memory
        sizeLimit: 16Mi
    - name: scratch
      emptyDir:
        sizeLimit: 64Mi
~~~

Here, **only** `/tmp` and `/work` are given writable volumes. The rootfs remains read-only. `fsGroup` typically helps kubelet apply appropriate group ownership/permissions for supported volumes including `emptyDir`; **do not** assume all CSI volumes behave identically. If you encounter `Permission denied`, check `UID/GID`, volume owner/mode, `fsGroup`, SELinux, and the driver instead of changing the container to root.

The quota/resource values are for lab use only; choose real values based on telemetry and application footprint. `busybox:1.36` is an illustrative tag; in real releases, use scanned/signed image digests and pinned platforms.

## 6. Designing Images and Apps to Run on a Read-Only Rootfs

### 6.1. Dockerfile: Prepare at Build Time, Do Not Mutate at Runtime

~~~dockerfile
# syntax=docker/dockerfile:1
# Production CI builds should use approved digests.
FROM alpine:3.21

# Create non-root user at build time and code path inside the image.
RUN addgroup -S appgroup && \
    adduser -S -G appgroup -u 10001 appuser && \
    mkdir -p /opt/app && \
    chown appuser:appgroup /opt/app

WORKDIR /opt/app
COPY --chown=appuser:appgroup app/ /opt/app/

# Runtime writable data is routed to mounts provisioned in Pod/Compose.
ENV TMPDIR=/tmp
USER 10001:10001

# Set your real entrypoint when building your application.
CMD ["/bin/sh", "-c", "echo 'demo image'; sleep 3600"]
~~~

**Explanation:** The image must contain **complete** binaries and configurations at build time. `RUN` in a Dockerfile still modifies the filesystem **during the build stage**, whereas read-only applies **at runtime**. Creating directories and setting ownership at build time is useful, but it does not make those directories writable when the rootfs is locked; if the app needs to write, mount a volume at that exact path.

Do not use `chmod -R 777 /app` or run containers `privileged` to work around read-only errors. Broad file permissions do not bypass a read-only rootfs mount, and they increase risk on volumes that remain writable.

### 6.2. Common Application Changes Required

- **Write logs to stdout/stderr:** so the container runtime and log pipeline collect them; avoid rotating files inside `/var/log`.
- **Pre-build assets:** compile/transpile, generate bytecode, and cache dependencies in CI; do not require `npm install`, `pip install`, or `apt`/`apk` upgrades on Pod startup.
- **Redirect temporary paths intentionally:** set `TMPDIR=/tmp`, `XDG_CACHE_HOME=/tmp/app-cache`, or framework equivalents. Verify directory creation permissions.
- **Separate persistent data:** move completed uploads, SQLite files, database WALs, or critical checkpoints to PVCs/object storage/database services—never just `emptyDir`.
- **Start without root:** use unprivileged ports where appropriate, drop capabilities, and fix volume permissions to the right GID instead of granting root everywhere.
- **Test error paths:** crash dumps, certificate reloads, log rotation, traffic spikes, container restarts, and disk/memory pressure. A workload may start cleanly yet fail hours later.

### 6.3. Python and Cache Path Example

A Python service can run with `PYTHONDONTWRITEBYTECODE=1` to avoid writing `.pyc` files alongside source files. Temporary files from `tempfile` normally honor `TMPDIR`:

~~~yaml
env:
  - name: PYTHONDONTWRITEBYTECODE
    value: "1"
  - name: PYTHONUNBUFFERED
    value: "1"
  - name: TMPDIR
    value: /tmp
  - name: XDG_CACHE_HOME
    value: /tmp/app-cache
~~~

This is a **container configuration snippet**, not a complete Pod YAML. If the application uses libraries with custom cache locations, check their documentation and test. Not every Python package respects `XDG_CACHE_HOME`.

## 7. Security Boundaries: What a Read-Only Rootfs Does **Not** Block

| Threat / scenario | Prevented by read-only rootfs? | Additional controls |
| --- | --- | --- |
| Writing binaries/scripts to `/usr/bin` or editing `/etc/app.conf` on rootfs | **Yes**, if not shadowed by a writable mount and properly enforced by runtime | Audit mounts and disallow broad writes |
| Writing files to a provisioned `/tmp` tmpfs | **No** | Restrict quotas, permissions, `noexec`/`nosuid`/`nodev` if suitable |
| Writing to a `/data` PVC | **No** | File permissions, RBAC/CSI, backup, encryption, app permission separation |
| Reading a mounted Secret and sending it over the network | **No** | Secret scope, RBAC, network egress, rotation, and runtime observability |
| Executing a payload already in memory | **Not directly** | Seccomp, non-root, capabilities, AppArmor/SELinux, runtime monitoring |
| Interacting with the host via `privileged`/`hostPath`/Docker socket | **Not guaranteed** | Ban privileged, host mounts, sockets, and restrict Linux capabilities |
| Filling up `emptyDir`/`tmpfs` | **No** | `sizeLimit`, memory/ephemeral-storage limits, quotas, alerts |
| Modifying an image tag in a registry | **Unrelated** | Tag immutability, digest pinning, signatures, and IAM |
| Changing config via external API/service | **No** | AuthN/AuthZ, network policy, secrets, change control |

**Accurate understanding:** A read-only rootfs narrows **one layer of the file-write surface** rather than acting as a comprehensive sandbox. Examine Linux permissions and writable volumes; host mounts or `CAP_SYS_ADMIN`/privileged mode are especially dangerous.

## 8. Lab A — Docker: Proving Read-Only and Provisioning Minimal `/tmp`

**Goal:** Observe that the rootfs cannot be written even when running as UID 0; then run as non-root with **one** quota-bounded `tmpfs` area and confirm other paths remain non-writable.

**Prerequisites:** Docker Engine in Linux containers mode, Bash/WSL/Linux/macOS shell, permission to pull `busybox:1.36`. Operate only on your own lab Docker environment, never on production machines. Do not use real secrets or host volumes.

### Step 1. Observe Default State and Read-Only Effect

~~~bash
# Without --read-only, root can create a temp file in the
# container's writable layer (on this test image).
docker run --rm --user 0 busybox:1.36 \
  sh -ec 'touch /tmp/probe-default && echo DEFAULT_WRITABLE'

# With --read-only enabled, the rootfs is locked even for UID 0.
docker run --rm --user 0 --read-only busybox:1.36 sh -ec '
  if touch /tmp/probe-blocked 2>/dev/null; then
    echo "FAIL: rootfs unexpectedly writable" >&2
    exit 1
  else
    echo "PASS: rootfs denied write without writable mount"
  fi
'
~~~

**Expected:** `DEFAULT_WRITABLE` followed by `PASS: rootfs denied write without writable mount`. Using UID 0 in this step is **solely to prove the cause is the read-only flag**, not a safe application configuration. If the image/runtime automatically adds a writable mount at `/tmp`, inspect the mounts and adjust the lab environment; do not extrapolate from unexpected output.

### Step 2. Run Non-Root with Writable `/tmp`

~~~bash
docker run -d --rm \
  --name rofs-lab \
  --read-only \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,mode=1777,size=16m \
  --memory 128m \
  busybox:1.36 sh -c 'sleep 600'

docker exec rofs-lab sh -ec '
  id
  echo "safe-temporary-data" > /tmp/ok.txt
  test -s /tmp/ok.txt

  if touch /etc/rootfs-test 2>/dev/null; then
    echo "FAIL: unexpected write to /etc" >&2
    exit 1
  else
    echo "PASS: /etc is not writable"
  fi

  echo "PASS: /tmp is writable via bounded tmpfs"
'
~~~

**Expected result:** Two `PASS` lines, `id` displays UID 10001, and `/tmp/ok.txt` exists. The inability to write `/etc` as non-root could also be due to UNIX permissions; to confirm read-only status independently, combine this with the UID 0 result from Step 1 and `docker inspect` in the next step.

### Step 3. Verify Actual Configuration Evidence

~~~bash
docker inspect rofs-lab \
  --format 'ReadOnlyRootFS={{.HostConfig.ReadonlyRootfs}} User={{.Config.User}}'

docker inspect rofs-lab \
  --format '{{json .HostConfig.Tmpfs}}'

docker exec rofs-lab sh -c '
  awk '\''$5 == "/" {print "rootfs_mount_options=" $6}'\'' \
    /proc/self/mountinfo
'
~~~

**Expected:** `ReadOnlyRootFS=true`, `User=10001:10001`; `Tmpfs` shows `/tmp`, and the rootfs mount options contain `ro` on supported environments. If `docker inspect` looks right yet write tests behave differently, review mount paths/engine and permissions; **do not** rely on theoretical configuration alone.

### Step 4. Clean Up the Lab Container

~~~bash
# rofs-lab was created with --rm, so it removes itself after stopping.
docker stop rofs-lab
~~~

Do not run `docker system prune` or delete other volumes/images: the lab does not require cleaning assets outside the container created here.

### Why Not Mount All of `/`, `/app`, or `/etc` Writable?

Because doing so defeats the goal of restricting write points, can shadow application/CA/config files, and creates a path for malicious code to modify critical resources. Always pick the **smallest exact path** and mount it with appropriate permissions; `/tmp` is a common example, not mandatory for every workload.

## 9. Lab B — Kubernetes: Read-Only Rootfs Pod with Two Quota-Bounded Writable Directories

**Goal:** Create a Pod in an **authorized sandbox namespace**, verify rootfs is `ro`, `/tmp`/`/work` are writable, and verify volumes are not confused with the root filesystem.

**Prerequisites:** A kubeconfig pointing to a test cluster, permission to create/read/delete Pods in the lab namespace, `kubectl`, Bash, and ability to pull `busybox:1.36`. **Do not apply test resources or modify production namespaces.**

### Step 1. Prepare the Pod File Only Inside a Lab Directory

~~~bash
mkdir -p "$HOME/rofs-k8s-lab"
cd "$HOME/rofs-k8s-lab"

# Strictly inside the lab directory. Replace NS with an assigned namespace.
NS="security-sandbox"

cat > rofs-pod.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: rofs-demo
  labels:
    app: rofs-demo
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36
      command: ["/bin/sh", "-ec"]
      args:
        - |
          printf 'TMP_OK\n' > /tmp/output.txt
          printf 'WORK_OK\n' > /work/state.txt
          cat /tmp/output.txt /work/state.txt
          sleep 3600
      securityContext:
        runAsNonRoot: true
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 32Mi
          ephemeral-storage: 16Mi
        limits:
          memory: 128Mi
          ephemeral-storage: 96Mi
      volumeMounts:
        - name: temp
          mountPath: /tmp
        - name: scratch
          mountPath: /work
  volumes:
    - name: temp
      emptyDir:
        medium: Memory
        sizeLimit: 16Mi
    - name: scratch
      emptyDir:
        sizeLimit: 64Mi
YAML
~~~

The YAML uses a public tag purely for learning; real pipelines require pinned digests, signatures, and scans. If the namespace already has a Pod named `rofs-demo` that is not yours, **do not apply/overwrite/delete it**; rename it in the manifest before running.

### Step 2. Validate and Deploy in Sandbox

~~~bash
# Check context and permissions without modifying resources:
kubectl config current-context
kubectl auth can-i create pods -n "$NS"
kubectl apply --dry-run=client -n "$NS" -f rofs-pod.yaml

# Run ONLY if the context/namespace is an approved sandbox:
kubectl apply -n "$NS" -f rofs-pod.yaml
kubectl wait -n "$NS" --for=condition=Ready \
  pod/rofs-demo --timeout=90s

kubectl logs -n "$NS" rofs-demo
~~~

**Expected:** Logs show `TMP_OK` and `WORK_OK`. If the Pod is not Ready, `kubectl describe pod` helps identify image pull errors, PodSecurity/admission rules, UID/volume permissions, or insufficient resources. **Do not** disable admission policies just to force the lab to run.

### Step 3. Verify Mounts and Write Behavior

~~~bash
kubectl exec -n "$NS" rofs-demo -c demo -- sh -ec '
  id
  test "$(cat /tmp/output.txt)" = "TMP_OK"
  test "$(cat /work/state.txt)" = "WORK_OK"

  if touch /etc/should-not-work 2>/dev/null; then
    echo "FAIL: unexpected write under /etc" >&2
    exit 1
  else
    echo "PASS: root filesystem path denies write"
  fi

  # In Linux mountinfo, field 6 holds mount options.
  awk '\''$5 == "/" {
    print "rootfs_mount_options=" $6
    if ($6 ~ /(^|,)ro(,|$)/) ok = 1
  } END {exit (ok ? 0 : 1)}'\'' /proc/self/mountinfo

  echo "PASS: writable /tmp and /work; rootfs mount is ro"
'
~~~

**Expected:** `PASS`; `/tmp` and `/work` are writable because they are volumes. Checking `mountinfo` confirms the rootfs is `ro`, complementing the `touch` test (`touch` under non-root can fail due to permissions alone). If runtime/`mountinfo` formatting differs, record the actual observation and inspect via authorized node/container runtime access rather than altering test expectations.

### Step 4. Verify Evidence in PodSpec

~~~bash
kubectl get pod -n "$NS" rofs-demo -o json |
  jq -r '
    . as $pod |
    "pod=" + $pod.metadata.name,
    (
      $pod.spec.containers[] |
      "container=" + .name
      + " readOnlyRootFilesystem="
      + ((.securityContext.readOnlyRootFilesystem // false) | tostring)
    ),
    (
      $pod.spec.volumes[] |
      "volume=" + .name
      + " medium=" + (.emptyDir.medium // "disk")
      + " sizeLimit=" + (.emptyDir.sizeLimit // "unspecified")
    )
  '
~~~

**Expected:** `readOnlyRootFilesystem=true`, volume `temp` has `medium=Memory` and `sizeLimit=16Mi`, volume `scratch` has `64Mi`. PodSpec output is only evidence of **requested configuration**; combine it with logs/`exec` to verify runtime behavior.

### Step 5. Clean Up Only Created Resources

~~~bash
# Delete rofs-demo only after confirming it is your lab Pod.
kubectl delete pod -n "$NS" rofs-demo
~~~

Deleting the Pod destroys both memory-backed and disk-backed `emptyDir` volumes. This illustrates why business files needing long-term persistence **must not** be placed on these two volume types.

## 10. Lab C — Simulating App Errors and Fixing the Exact Write Path

**Goal:** Never resolve `Read-only file system` errors by disabling protection, running as root, or making `/` writable. Instead, pinpoint the exact path and move it to an appropriate mount.

### Scenario 1. App Writes a PID File to `/run/app.pid`

A legacy application starts with:

~~~bash
printf '%s\n' "$$" > /run/app.pid
~~~

With a read-only rootfs and no `/run` mount, this fails. If the app can omit the PID file because the container runtime manages PIDs, **removing the write altogether** is the best choice. If the app strictly requires creating a PID/socket file, grant **a dedicated writable area** rather than mounting all of `/etc` or `/app`:

~~~bash
# Docker lab: mount /run as a separate tmpfs.
docker run --rm --read-only \
  --user 10001:10001 \
  --cap-drop ALL \
  --tmpfs /run:rw,nosuid,nodev,noexec,mode=0700,uid=10001,gid=10001,size=4m \
  busybox:1.36 sh -ec '
    echo "$$" > /run/app.pid
    test -s /run/app.pid
    echo "PASS: pid file confined to /run tmpfs"
  '
~~~

**Consideration:** In Kubernetes, if you want to mount only `/run/app`, configure the app to move its PID/socket there and mount `emptyDir` at that path. If the app path cannot be changed, assess the risk of mounting `/run` and avoid broader permissions than necessary.

### Scenario 2. Python Attempts to Create Bytecode in Source

If the error is solely caused by `__pycache__`, set `PYTHONDONTWRITEBYTECODE=1` or precompile during image build; do not mount the entire `/app` source directory writable. If the app also needs caching, set `XDG_CACHE_HOME=/tmp/app-cache` and bound `/tmp`.

### Scenario 3. Unusually Large File Uploads

Do not use an unbounded `emptyDir.medium: Memory` for user uploads. A large request can spike memory usage and cause OOM. Pick a temporary location with explicit quotas, enforce upload size limits at the HTTP gateway/app, clean up per lifecycle, and ensure uploaded files cannot be executed; for persistent data, move to an approved object store/PVC.

### Scenario 4. Database Using `/var/lib/db`

Databases need durable data/WAL files. Never move `/var/lib/db` to `emptyDir` just to make a Pod run. Use a PVC suited for durability, filesystem permissions, backups, encryption, and failure semantics. The rootfs holding binaries/configs can remain read-only, while the data mount must be writable with tightly scoped permissions.

### Lab C Summary

| Observed error | Cause to verify | Preferred fix | Avoid |
| --- | --- | --- | --- |
| `Read-only file system` at `/tmp` | Rootfs is `ro` with no mount | Provision bounded `tmpfs`/`emptyDir` | Turning off `readOnlyRootFilesystem` completely |
| `Permission denied` at `/work` | UID/GID/mode/SELinux/CSI | Fix ownership and group/mode properly | `chmod 777` or root |
| `No space left on device` | Volume full, `ephemeral-storage` limit | Increase quota deliberately, cleanup/streaming | Unbounded host path mounts |
| `OOMKilled` during uploads | Memory `emptyDir` or app RAM growth | Cap uploads, choose disk scratch, monitor | Treating `tmpfs` as infinite disk |
| Files lost on Pod replacement | State placed in `emptyDir` | Backed-up PVC/object storage | Assuming `emptyDir` is durable |
| Rootfs `ro` yet `/app` modified | Writable volume mount shadows `/app` | Remove/move mount, grant only cache path | Assuming `ro` rootfs protects every volume |

## 11. File and Volume Permissions: Why "Enable Read-Only and It Crashes" Happens

### 11.1. Non-Root UID Differs from Read-Only Rootfs

`readOnlyRootFilesystem: true` is a **mount control**, whereas `runAsUser`, `runAsGroup`, and file modes are **access controls**. These two layers are independent:

- Non-root on a writable rootfs can still modify files it owns.
- Root (UID 0) on a read-only rootfs normally still cannot write to that mount.
- Non-root on a writable volume may fail to write if owner/GID/mode do not match.
- If a container is granted `privileged` or dangerous capabilities, permission and mount models can be bypassed in other ways; avoid assuming absolute guarantees.

### 11.2. `fsGroup` and Its Limits

Kubernetes Pod `securityContext.fsGroup` requests that certain volumes be mounted with a matching GID so non-root containers can write. However, volume type, CSI driver, POSIX permissions, SELinux, NFS, and `fsGroupChangePolicy` can all affect the outcome. Not every driver/mount updates group ownership automatically.

When debugging a permission error:

1. Check effective UID/GID using `id`.
2. Inspect `ls -ld` and `stat` (if the image includes the tools) at the mount path.
3. Check `mount`/`/proc/self/mountinfo`; distinguish a `ro` mount from file mode bits.
4. Inspect the PodSpec for `runAsUser`, `runAsGroup`, `fsGroup`, and `volumeMount.readOnly`.
5. For PVCs, check StorageClass/CSI, SELinux, and security policies; avoid a root `initContainer` running `chown -R` everywhere unless genuinely needed and risk-assessed.

## 12. Observability, Maintenance, and Resource Limits

### 12.1. Memory-Backed and Disk-Backed `emptyDir` Do Not Share the Same Quota

**Memory-backed `emptyDir`** uses RAM; data stored there can count toward the writing container's memory usage, potentially causing `OOMKilled` or memory pressure before `sizeLimit` takes effect depending on runtime conditions. Set appropriate `sizeLimit` and memory limits, and observe actual behavior.

**Disk-backed `emptyDir`** uses node ephemeral storage; it contributes to `ephemeral-storage` usage and node pressure, leading to eviction when thresholds are exceeded. Measurement/enforcement mechanisms depend on kubelet/filesystem specifics, so test behavior on a real cluster. `sizeLimit` is not a reason to omit `ephemeral-storage` requests/limits.

### 12.2. Signals to Monitor

| Signal | Possible meaning | How to respond |
| --- | --- | --- |
| Increase in `EROFS` after release | App/agent trying to write outside provisioned areas | Find path in logs, audit, and fix config/mount |
| `EACCES` on volume | Wrong UID/GID/mode/driver/security policy | Check file permissions and `fsGroup`; do not disable read-only |
| Pod `CrashLoopBackOff` after hardening | Startup failure, PID/cache/log path, or readiness | Check `kubectl describe`/`logs --previous`, compare to prior build |
| `OOMKilled` | App memory or `tmpfs` exceeded demand/limit | Check memory metrics, reduce cache/uploads, tune quotas |
| Pod evicted for ephemeral storage | Heavy log/temp/cache/disk `emptyDir` usage | Reduce retention, cap files, adjust storage plan |
| PVC capacity full | Persistent data growing rapidly | Capacity/retention/backup, handle per data policy |
| Runtime alert on unusual writes | Could be app bug or suspicious behavior | Correlate logs, process/network activity, and incident triage |

### 12.3. Read-Only Commands for Kubernetes Diagnosis

~~~bash
NS="security-sandbox"
POD="rofs-demo"

kubectl describe pod -n "$NS" "$POD"
kubectl logs -n "$NS" "$POD" --all-containers=true

# Use when container previously crashed and runtime retained prior logs:
kubectl logs -n "$NS" "$POD" -c demo --previous

# Resource overview if Metrics Server is installed:
kubectl top pod -n "$NS" "$POD"

# Print only app configuration; do not print Secret values or tokens.
kubectl get pod -n "$NS" "$POD" \
  -o jsonpath='{.spec.containers[*].securityContext.readOnlyRootFilesystem}{"\n"}'
~~~

**Note:** `--previous` may fail if no prior container instance existed; `kubectl top` requires Metrics Server and read permissions. Diagnosing does not mean relaxing limits or disabling admission; gather evidence first.

## 13. Integrating into CI/CD and Admission Policies

A read-only rootfs should be the **secure default** in Deployment/Helm/Kustomize templates and measured against both *desired state* and live workloads.

### 13.1. CI Verification Gates

For manifests rendered from Pods/Deployments to JSON/YAML, check:

1. All **app containers** and **init containers** must set `readOnlyRootFilesystem: true`; exceptions must have an owner, reason, expiry date, and approval.
2. Writable volumes may only be mounted at approved paths; prohibit writable mounts shadowing sensitive code/config paths such as `/app` or `/etc` unless an exception exists.
3. `emptyDir` requires `sizeLimit`; memory `emptyDir` and disk scratch must have memory/`ephemeral-storage` budgets per policy.
4. Non-root, `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]`, seccomp `RuntimeDefault`, and disallow privileged/dangerous `hostPath`.
5. Deployments use scanned and signed image digests; do not bypass signing/SBOM/VEX and admission controls when altering runtime configuration.
6. Test functionality with real mounts and production UID; a YAML linter cannot prove the app starts or writes files successfully.

### 13.2. Finding Containers Missing Read-Only Rootfs

**Read-only command** for an authorized namespace:

~~~bash
NS="security-sandbox"

kubectl get pods -n "$NS" -o json |
  jq -r '
    .items[] as $pod
    | (
        ($pod.spec.containers // [])
        + ($pod.spec.initContainers // [])
      )[]
    | select(.securityContext.readOnlyRootFilesystem != true)
    | [
        $pod.metadata.name,
        .name,
        "readOnlyRootFilesystem missing/false"
      ] | @tsv
  '
~~~

**How to read:** Each row is a container in a running PodSpec without `readOnlyRootFilesystem: true`. This command does not inspect ephemeral containers or other policy layers; expand auditing per policy. Do not conclude a workload is secure just because this command returns no rows: RBAC may block some namespaces, workloads may not have Pods yet, or writable volumes may still be overly broad.

### 13.3. Sketching an Admission Policy

In Kubernetes, an admission controller (such as Kyverno, Gatekeeper, or ValidatingAdmissionPolicy on supported clusters) can enforce this. Minimal logic per Pod:

~~~text
FOR each container in spec.containers and spec.initContainers:
  REQUIRE container.securityContext.readOnlyRootFilesystem == true
  REQUIRE allowPrivilegeEscalation == false
  REQUIRE privileged != true
  REQUIRE runAsNonRoot is enforced (Pod-level or container-level)
  REQUIRE capabilities drop ALL (per chosen Pod Security policy)

FOR each writable volumeMount:
  CHECK path against approved minimal writable directories
  CHECK volume type, retention, sizeLimit and access

IF any required field missing / policy service unavailable:
  DENY under the configured fail-closed release policy
~~~

The snippet above is **policy pseudocode**, not immediately applicable CEL/Kyverno YAML. Real enforcement must handle optional fields, sidecar/ephemeral containers, system namespaces needing exceptions, and admission controller versions. You can start in audit mode on a sandbox, review false positives, and roll out enforcement in a controlled way; do not apply cluster-wide policies without testing their impact on the control plane/agents.

### 13.4. What Happens When an Exception Is Needed?

For example, a legacy database cannot run with a read-only rootfs in its current version even though data is on a PVC: record a **time-bound** exception for that exact workload/version; document the unresolved write path, exposure level, permissions, and migration plan. **Never** create a wildcard exemption covering every image in a namespace. Re-evaluate whenever the base image, entrypoint, or agent changes.

## 14. Process for Migrating an App from Writable to Read-Only Rootfs

A safe rollout typically follows these phases:

~~~mermaid
flowchart LR
    I["Inventory workload<br/>and write paths"] --> R["Classify temp/cache<br/>logs/state/secrets"]
    R --> C["Update app/config<br/>to reduce write needs"]
    C --> M["Provision minimal mounts<br/>quotas, UID/GID"]
    M --> T["Test Docker/K8s<br/>startup + error paths"]
    T --> G{"Scan, QA,<br/>security gate"}
    G -->|FAIL| R
    G -->|PASS| A["Sandbox/staging canary"]
    A --> P["Promote image by digest<br/>deploy and monitor"]
~~~

**Phase 1 — Observe:** Create an inventory of each container (app, init, sidecar), recording image digest, UID, current configuration, written data, and mount permissions. Review logs and historical filesystem errors.

**Phase 2 — Reduce writes:** Switch logs to stdout, pre-build assets, drop PID files if unnecessary, redirect caches to mounts, and fix libraries writing to `$HOME` by default.

**Phase 3 — Provision write locations:** Use small `tmpfs` for `/tmp`, `/run/app` for sockets, `/work` for disk scratch, or `/data` PVCs as needed. Set permissions and quotas; do not abuse `hostPath`.

**Phase 4 — Test and canary:** Enable read-only in staging; test startup, traffic, uploads, exceptions, config reloads, restarts, drains, and scaling. Record `EROFS`/`EACCES`/`ENOSPC`, OOMs, and SLO impact.

**Phase 5 — Controlled deployment:** Approve signed images by digest, deploy to a small subset, monitor failures/latency, and expand only when evidence passes; maintain rollback capability to a trusted digest.

**Phase 6 — Long-term monitoring:** Detect new Pods missing `readOnlyRootFilesystem`, unexpected volume growth, resource pressure, or runtime behavioral alerts; re-evaluate after app framework/sidecar changes.

## 15. Pre- and Post-Deployment Checklist

| Check | PASS condition | Evidence to archive |
| --- | --- | --- |
| Scope | Protected app + init/sidecar containers are inventoried | Workload manifest/inventory |
| Rootfs | `readOnlyRootFilesystem=true` and runtime mount is genuinely `ro` | PodSpec, `inspect`/`mountinfo` |
| UID and privileges | Non-root, not `privileged`, dropped capabilities, appropriate seccomp | Security context and policy test |
| Writable paths | Only temp/cache/runtime/data genuinely requiring writes | Write-path inventory and `volumeMount` review |
| Temp directory | Has quota, proper permissions, cleanup, no long-lived secrets | `tmpfs`/`emptyDir` config, limit tests |
| Persistent data | Durable data uses appropriate PVC/object store | Storage/backup design, restore test |
| Logs | Stdout/stderr, no silent writes to rootfs | Log pipeline and app config |
| Memory/disk | Limits/requests and `sizeLimit` match measured write volume | Metrics, stress tests, eviction review |
| Secrets/config | Read-only mounts, least-privilege RBAC, no broad writable mounts | Secret/config mounts and access policy |
| Image trust | Image pinned by digest, CVE/SBOM scanned, signature verified | Release report, index/platform identity |
| Negative tests | Writes outside allowed areas fail; writes inside valid mounts succeed | Lab logs, integration tests |
| Runtime | Pod healthy, no crash/OOM/eviction, clean startup | Rollout, logs, events, SLO |
| Admission | Policy blocks workloads lacking read-only rootfs; exceptions are bounded | Policy tests, audit decisions |
| Incident | Procedures exist to investigate unexpected file changes/mount misuse | Runbook, telemetry, owner |

**Minimum lab deliverable:** Prove the rootfs cannot be written without a writable mount; provision a bounded writable `/tmp` area, configure Kubernetes at the proper container level, distinguish `EROFS`/`EACCES` errors, and explain why a read-only rootfs still requires protecting volumes, secrets, and Linux privileges.

## 16. Self-Assessment Questions

**Question 1.** OCI images have read-only layers. Why can a normal container still write to `/tmp`?

**Question 2.** Is setting `spec.securityContext.readOnlyRootFilesystem: true` at the Pod level valid?

**Question 3.** Why can an application with `readOnlyRootFilesystem: true` still write to `/data`?

**Question 4.** When `touch /work/file` reports `Permission denied`, is the cause definitely a read-only rootfs?

**Question 5.** Is `emptyDir.medium: Memory` suitable for storing database WALs or unbounded file uploads?

**Question 6.** Does a `ro` rootfs make mounted secrets completely safe and block network exfiltration?

**Question 7.** How should you handle nginx or another application that strictly requires creating a PID file in `/run`?

**Question 8.** Does `emptyDir` retain data after a container **within the same Pod** restarts? What happens after the Pod is deleted?

**Question 9.** Does `fsGroup: 10001` guarantee every CSI volume is automatically writable with that GID?

**Question 10.** If startup logs report `Read-only file system`, should you disable read-only first or locate the exact write path?

**Question 11.** What else must be verified besides `readOnlyRootFilesystem: true` to ensure a production Pod is secure?

**Question 12.** If the image digest changes after scanning/signing because the entrypoint was modified for a `ro` rootfs, can the old verification results be reused?

### Suggested Answers

1. The runtime typically adds a writable container layer on top of image layers; `--read-only`/`readOnlyRootFilesystem` locks the rootfs.
2. **No.** This is a per-**container.securityContext** field, not a Pod-level field.
3. `/data` may be a PVC or writable `volumeMount`; the rootfs flag does not automatically lock mounted volumes.
4. **No.** It could be UID/GID/mode, SELinux, or the driver; `EROFS` points to a read-only mount, so inspect `mountinfo`/PodSpec.
5. **No.** `tmpfs` uses RAM and data is lost when the Pod is deleted; choose durable storage or quota-bounded scratch as required.
6. **No.** Read-only does not prevent reading secrets, calling APIs, or transmitting data over the network.
7. If possible, omit the PID file. Otherwise, redirect the path to `/run/app` and mount a small `tmpfs`/`emptyDir` with proper permissions; do not open all of `/etc` or `/app`.
8. **Yes**, it survives container restarts while the Pod exists; **no**, it is lost when the Pod is deleted/replaced.
9. **No.** It depends on volume/CSI/mode/SELinux; verify runtime behavior and apply least-privilege permissions.
10. Find the path and classify the write need, fix the app or provision a small mount of the right type, and retest; do not disable protection as a first reflex.
11. Non-root, seccomp, dropped capabilities, mount restrictions, secrets/RBAC, quotas, image digests, signatures, logging, NetworkPolicy, and admission.
12. **No.** A new digest is a new artifact; run scans, SBOM generation, and signature verification matching that exact digest and platform.

## 17. References

- [Docker — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--read-only`, `--tmpfs`, user, capabilities, security options.
- [Docker — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): `tmpfs`, mount permissions, and storage lifecycle.
- [Docker Compose — read_only](https://docs.docker.com/reference/compose-file/services/): `read_only`, `tmpfs`, and `volumes` in services.
- [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): container `readOnlyRootFilesystem`, `runAsUser`, `fsGroup`, capabilities, and seccomp.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/): `emptyDir`, ConfigMap, Secret, and PVC.
- [Kubernetes — Local ephemeral storage](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/#local-ephemeral-storage): requests/limits, measurement, and eviction for ephemeral storage.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted and container security requirements.
- [Kubernetes — Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/): stdout/stderr logging and container log collection.
- [OCI Image Specification](https://github.com/opencontainers/image-spec): image layers, config, and manifests.
- [Kubernetes — NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/): restricting network access, complementing a `ro` rootfs.

**Core takeaway:** Making the root filesystem read-only **does not mean banning the application from writing anywhere**. Eliminate unnecessary writes first, then grant **the exact directory, exact storage type, exact UID/GID permissions, and exact resource limits** for mandatory write paths. Verify both configuration and actual behavior; combine non-root, privilege limits, verified image digests, secrets, networking, and monitoring to turn `readOnlyRootFilesystem` into a meaningful runtime control rather than just a checkbox.
