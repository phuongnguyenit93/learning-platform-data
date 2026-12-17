# Ownership and Access Permissions for Data Mounted into Containers

> **Chapter:** Secure Storage  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Context:** Container security encompasses images, CVEs/SBOMs, registries, secrets, Linux privileges, Pod/Kubernetes policies, and runtime monitoring. When a container is mounted with a directory or volume containing data, **a process's effective permissions on that data** do not depend solely on the Dockerfile or image digest. They also depend on UID/GID, filesystem permissions, mount mechanisms, storage drivers, RBAC/IAM, and how a volume is shared.

## Learning Objectives

After completing this lesson, learners can:

1. Explain Linux **UID/GID**, owner/group/other, file and directory permissions, ACLs, `umask`, setgid, and why having the same username across two containers is insufficient to guarantee identical permissions.
2. Distinguish **image root filesystem**, Docker bind mounts, named volumes, `tmpfs`, Kubernetes `emptyDir`, PVCs, ConfigMap/Secret projected volumes, and per-mount `readOnly` mechanisms.
3. Design least-privilege permissions for **non-root** containers accessing data mounted from a host or storage; avoid `chmod 777`, `hostPath`, privileged containers, and overly broad permission-fixing initContainers.
4. Correctly configure `runAsUser`, `runAsGroup`, `fsGroup`, `supplementalGroups`, and `volumeMounts.readOnly`; state limitations with CSI/NFS and PVC access modes.
5. Practice in a **Docker sandbox** and **Kubernetes sandbox namespace**: verify writes succeed when ownership matches, fail with mismatched UID/GID, and fail when mounted read-only.
6. Build an access matrix, observe `EACCES`/`EROFS` errors, audit running resources, and handle incidents involving data leaks/modifications via volumes.

**Conventions:** Paths `/srv/app/data`, `/work`, and image `busybox:1.36` are illustrative only. Labs do not use real databases/secrets and **do not touch production**. Assumed UID/GID values like `10001`, `20001` are illustrative numbers, not mandatory Kubernetes allocation rules.

## 1. Why Is Mounting Data a Security Boundary?

A container running an image that has been scanned and signature-verified can still be mounted with a volume storing:

- Customer records, payment data, uploaded documents, or database files.
- Caches, temporary files, UNIX sockets, log directories.
- TLS certificates, service configurations, or Kubernetes Secrets.
- Directories shared across multiple containers/Pods, or directories on the host.

If a process has broader write permissions than necessary, an RCE vulnerability in one container can lead to modifying data, deleting data, planting malicious files where another container will read them, or causing denial of service by filling the volume. If a host mount has overly broad permissions, the impact can escape the container and affect the node.

~~~mermaid
flowchart LR
    A["Vulnerability / leaked credential<br/>in container A"] --> P["Process UID/GID + capabilities"]
    P --> V{"Which mount path<br/>is accessible?"}
    V -->|"RW"| D["PVC / bind mount<br/>shared data"]
    V -->|"RO"| R["Config/Secret<br/>read-only in mount"]
    D --> B["Container B sharing data"]
    D --> H["Host or storage backend"]
    R -.->|"Still readable / leakable"| E["Exfiltration"]
~~~

**Principle:** Do not only ask "can the container mount a volume?", ask **who** in the container may read/write/delete **which paths**, where that volume connects to data, and whether **other workloads** can continue modifying that data.

### 1.1. Four Distinct Control Layers

| Layer | Managed Objects | Examples |
| --- | --- | --- |
| **Linux identity and filesystem** | UID/GID, mode, ACLs, mount flags, SELinux/AppArmor | `10001:20001`, `0640`, `0750`, `ro` mount |
| **Container runtime** | Process user, bind/named volumes, user namespaces, rootfs mount | `docker run --user`, `--mount ...readonly` |
| **Kubernetes/storage** | Pod securityContext, volumeMount, PVC/PV, CSI, StorageClass | `fsGroup`, `readOnly`, `ReadWriteOncePod` |
| **Data governance** | IAM/RBAC, encryption, backup, audit, retention, incident response | Pod creation permissions, StorageClass/CSI, snapshots and restores |

One layer **does not replace** all the others. PVC `ReadWriteOnce` does not mean only one process has write permissions; `readOnlyRootFilesystem: true` does not make writable volumes read-only; a permissive POSIX mode does not mean SELinux also permits access.

## 2. Linux UID/GID and File Permissions: Understand by Numbers, Not Names

### 2.1. Who Is the Owner?

Linux determines owner/group by **numeric IDs**. Usernames like `app`, `www-data`, or `postgres` are human-readable mappings in `/etc/passwd`/`/etc/group`; two images can assign **the same name to different UIDs** or **different names to the same UID**.

Example:

~~~text
HOST:        /srv/app/data/report.json   UID=10001 GID=20001  mode=0640
CONTAINER A: process 'app'               UID=10001 GID=20001
CONTAINER B: process 'worker'            UID=10002 GID=20001
CONTAINER C: process 'app'               UID=30001 GID=30001
~~~

With standard 1:1 UID/GID mapping in a typical Linux environment:

- Container A is the **owner**, so it has read/write permissions on the `0640` file.
- Container B only has **group-read**, **not** group-write with `0640`; it also needs traverse (execute/search) permission on every parent directory.
- Container C does not automatically gain permissions just because its username is `app`.

When **user namespace remapping** or Docker rootless mode is enabled, container UID/GIDs can map to different IDs on the host. Therefore, verify the actual mapping rather than assuming "UID 10001 in container = UID 10001 on host" for every engine.

### 2.2. How to Read Mode Bits

~~~text
-rw-r-----   1 10001 20001  ... report.json    (0640)
drwxr-x---   2 10001 20001  ... /srv/app/data  (0750)
       │└── other: ---
       └── owner/group: rw- / r--
~~~

| Bit | File | Directory |
| --- | --- | --- |
| `r` | Read file contents | List entry names in the directory |
| `w` | Modify file contents when conditions are met | Create/delete/rename entries in the directory if traverse access permits |
| `x` | Execute the file (per system conditions) | Traverse/search directory to access entries |

**Important distinction:** Permission to **delete/rename a file** normally depends on the **containing directory** (write + execute permissions and sticky bit, if present), not just the file's own mode. Thus a process might not be able to edit a file's contents yet still be able to delete it if the directory allows.

A `0700` directory allows only the owner in; `0750` lets the group read and traverse without writing; `0777` opens permissions broadly and is usually inappropriate for sensitive data.

### 2.3. `umask`, setgid, ACLs, and Sticky Bit

- **`umask`:** adjusts default permissions when new files/directories are created. For instance, umask `0027` typically creates files as `0640` (when the app requests `0666`) and directories as `0750` (when the app requests `0777`).
- **Setgid on a directory (`2xxx`):** can make new files/directories inherit the shared directory's group on supporting filesystems; does not automatically grant group-write if mode/ACL/umask does not allow it.
- **POSIX ACLs:** can grant specific permissions to users/groups beyond traditional mode bits; inspect with `getfacl` if the filesystem supports it. Default ACLs on a directory can affect new files.
- **Sticky bit on a directory (e.g., `1777`):** restricts deleting/renaming files owned by other users in a shared writable directory, but does not turn a directory into a suitable place to store secrets.

### 2.4. Effective Identity and Supplementary Groups

During runtime inspection, `id` and `/proc/self/status` show a process's UID/GID and supplementary groups. Group permissions can come from `runAsGroup`/`fsGroup`/`supplementalGroups` or from image group memberships depending on runtime behavior; do not just read the `USER` name in a Dockerfile.

**Do not use `chmod -R 777` as a default fix.** It widens the data-modification surface to every account able to reach the volume and does not fix `ro` mount errors, SELinux denials, or CSI driver errors.

## 3. Docker: How Do Bind Mounts, Named Volumes, and tmpfs Differ?

### 3.1. Bind Mount: Sharing an Exact Host Path

Example:

~~~bash
docker run --rm \
  --user 10001:20001 \
  --mount type=bind,src=/srv/app/data,dst=/data,readonly \
  busybox:1.36 sh -c 'ls -l /data'
~~~

This is an illustrative structure: the host path `/srv/app/data` must exist and have permissions granted. `readonly` makes the mount **read-only from this container**, but does not prevent processes on the host or another container with a writable mount from modifying the source data.

**Prominent risk:** accidentally mounting sensitive host paths, such as `/`, `/var/run/docker.sock`, cloud/SSH credential directories, or another application's data directory. A writable mount to a host path allows a container process to modify host data within its permissions and runtime configuration.

### 3.2. Named Volume: Docker Manages Storage Location

~~~bash
# Illustrative structure; only create volumes in authorized test environments:
docker volume create demo-app-data

docker run --rm \
  --mount type=volume,src=demo-app-data,dst=/data \
  busybox:1.36 sh -c 'ls -ld /data'
~~~

Named volumes let Docker manage lifecycle/storage paths (or a driver provide another backend), but **do not automatically encrypt or enforce stronger permissions** than bind mounts. Data owner/group/mode still matter, and Docker daemon/volume driver governance policies determine who can mount the same volume.

### 3.3. Tmpfs: Temporary Storage in RAM

~~~bash
docker run --rm \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,mode=1777,size=16m \
  --user 10001:10001 \
  busybox:1.36 sh -c 'echo temporary >/tmp/test.txt'
~~~

`tmpfs` is not persistent data storage; data is lost when the container/Pod is removed depending on volume type. Do not put business data, signing keys, or database WALs into temporary RAM without backups. Bound size to prevent DoS.

### 3.4. Read-Only Root Filesystem and Read-Only Volume Are Two Different Flags

| Flag | Scope of Effect | What It Does Not Automatically Do |
| --- | --- | --- |
| Docker `--read-only` | Container root filesystem | Does not lock separate writable mounts |
| Bind/volume `readonly` or `:ro` | That specific mount inside the container | Does not protect source data from writers elsewhere |
| Docker Compose `read_only: true` | Service root filesystem | Does not forbid writes to RW `volumes` |
| Compose `volumes: ["./config:/config:ro"]` | Read-only mount | Does not stop the host owner from editing files after container start |

### 3.5. SELinux, User Namespaces, and Docker Desktop

- **SELinux** enforces security labels (MAC) alongside POSIX modes/ACLs. On Docker supporting SELinux, bind mount options `:z`/`:Z` can relabel host paths for shared/private use; **do not run relabeling on system directories or unapproved shared data** because it can break access for other services.
- **AppArmor** and seccomp are additional control layers; they do not replace file ownership.
- **Rootless/userns-remap** has its own UID/GID mapping; bind mount and ownership handling may differ from rootful Docker Linux.
- **Docker Desktop** runs through a VM/file-sharing layer so UID/GID seen inside a container may not accurately reflect actual file ownership on Windows/macOS. Standard POSIX labs are most reliable on a native Linux host; note differences if using Desktop.

## 4. Kubernetes: Who Decides Volume Access Permissions?

### 4.1. Identity Configuration at Pod and Container Level

| Field | Configuration Level | Effect |
| --- | --- | --- |
| `runAsUser` | Pod or container securityContext | Process UID (container overrides Pod if set) |
| `runAsGroup` | Pod or container securityContext | Primary GID of the process |
| `runAsNonRoot` | Pod or container securityContext | Requires non-root execution per runtime checks |
| `fsGroup` | **Pod** securityContext | Supplementary group and requests volume permission handling for supported volume types/drivers |
| `supplementalGroups` | **Pod** securityContext | Adds GIDs needed to access controlled resources |
| `fsGroupChangePolicy` | **Pod** securityContext | Controls when kubelet changes permissions on applicable volumes; not supported for all types |
| `volumeMounts[].readOnly` | **Per container** | Read-only at that mount inside the container |
| `readOnlyRootFilesystem` | **Per container** securityContext | Read-only rootfs; does not automatically lock all volume mounts |

Example:

~~~yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 20001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: scratch
          mountPath: /work
          readOnly: false
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 64Mi
~~~

The YAML snippet is an excerpt from a PodSpec, not a complete manifest. `fsGroup: 20001` **does not mean** every file on every CSI/NFS/PVC is automatically chowned to this group. Behavior depends on volume type, plugin, and CSI driver support.

### 4.2. Why Is `fsGroup` Not a "Silver Bullet"?

Kubernetes can apply required group ownership/permissions for supported volumes. `fsGroupChangePolicy: OnRootMismatch` can avoid scanning/adjusting permissions if the root directory already meets conditions; `Always` checks/adjusts per policy, though recursive operations on large volumes can lengthen mount times. Not all volumes honor this mechanism.

With CSI, a driver may declare `fsGroupPolicy` or handle mount permissions on behalf of kubelet. Some CSI drivers use delegated mount permissions, so the Pod's `fsGroupChangePolicy` may not control the chown step as assumed. With NFS using `root_squash`, root operations from the node/container may fail to change ownership as desired.

**Right approach:** Read the documentation for the storage driver in use, check effective UID/GID in the Pod, `stat` the mount, test read/write in a sandbox, and record results. If unsuitable, adjust backend/volume provisioning configuration in a controlled way; do not default to a root initContainer running `chown -R` on every start.

### 4.3. Volume `accessModes` Do Not Equal File Permissions

| PVC accessMode | Core Meaning | Misconception to Avoid |
| --- | --- | --- |
| `ReadWriteOnce (RWO)` | Volume mounted read-write by **one node** at a time per backend mechanism | Not "one single Pod": multiple Pods on the same node can use it together |
| `ReadOnlyMany (ROX)` | Volume mounted read-only by multiple nodes if backend supports | Does not replace data validation and IAM/ACL |
| `ReadWriteMany (RWX)` | Volume mounted read-write by multiple nodes if backend supports | Does not prevent Pod A from writing into Pod B's data |
| `ReadWriteOncePod (RWOP)` | Restricts volume read-write mount to **one Pod in the cluster** with supporting driver/version | Does not imply encryption or in-Pod user controls |

AccessMode is used for attach/mount constraints at the Kubernetes/storage level; it is **not** a file-level policy. A shared RWX PVC may still require POSIX ACLs, separate GIDs, application data partitioning, or storage supporting strong quotas/ACLs.

### 4.4. ConfigMap/Secret/Projected Volumes and `hostPath`

- ConfigMap/Secret/projected volumes are typically mounted **read-only** for applications to read data; RBAC on reading Secrets must still be restricted, and Secret contents must not be printed in `kubectl describe`, logs, or debug output.
- `volumeMounts.readOnly: true` locks write operations from the container at the mount; it **does not prevent** controllers/kubelet from updating projected volume content per Kubernetes mechanics, or other writers from modifying backends.
- When mounting ConfigMaps/Secrets using `subPath`, applications may not receive automatic updates the way standard mounts do. Plan reload/rotation accordingly.
- `hostPath` attaches a node file/directory to a Pod, which can break isolation; avoid for normal workloads. If `hostPath` is strictly necessary, specify exact path, `type`, read-only, PodSecurity/admission, and host permissions; never mount `/` or container runtime sockets.

## 5. Proper Access Permissions Must Account for Multiple Containers and Multiple Writers

### 5.1. Read-Only Is a Mount Property, Not a System-Wide Promise

If Pod A mounts PVC `/data` with `readOnly: true`, Pod A cannot write through that mount. However, if Pod B has an RW mount to the same backend, Pod B can still change the bytes Pod A reads. An image remains unchanged while **mounted data can change** while the process is running.

This is especially critical for:

- Shared libraries/configs updated by a sidecar.
- Upload directories where multiple services process files.
- Volumes containing scripts, templates, or plugins executed/parsed by the application.
- Shared logs or sockets that another container can influence.

**Good practice:** Separate data and executables; do not allow lower-trust writers to create files where a higher-privilege application executes them; validate data format/ownership and consider signatures/hashes for critical content.

### 5.2. Directory Ownership Can Matter More Than File Mode

Suppose directory `/data/shared` has mode `0770` and group `20001`. If two containers belong to this group, both can delete/rename files inside based on directory permissions, even files with mode `0440`. The sticky bit can restrict certain delete/rename operations, but does not replace separate directory permissions.

**Design suggestion:** Give each service/tenant its own `0750`/`0700` directory or explicit ACLs; grant group-write only in reviewed exchange directories. Use `umask 0027` and stable numeric groups; test create/read/update/delete by role.

### 5.3. Linux Root Privileges and Exceptions

UID 0 and capabilities like `CAP_DAC_OVERRIDE` can bypass certain DAC checks. User namespace remapping, rootless mode, SELinux/AppArmor, read-only mounts, seccomp, and backend permissions can alter outcomes; **do not rely on mode 0600 to protect data from privileged containers or host admins**.

To reduce post-compromise impact: run non-root, `allowPrivilegeEscalation: false`, drop capabilities, seccomp RuntimeDefault, read-only rootfs, and mount only necessary volumes.

## 6. Designing a Permission Matrix Before Deployment

| Resource | Who Needs to Read? | Who Needs to Write? | Recommended Mechanism | Verification |
| --- | --- | --- | --- | --- |
| Static config | API/worker | Release pipeline outside runtime | ConfigMap or RO image | Writes inside Pod must fail |
| Certificates/Secrets | Authorized process | Approved secret manager/controller | RO projected volume + Secret RBAC | Other Pods cannot mount/read |
| Temporary files | Single process | That same process | Bounded `emptyDir`/tmpfs, `0700` if possible | Matching UID writes; others restricted |
| Regenerable cache | Designated worker | Designated worker | Dedicated volume/quota + cleanup | Does not consume unbounded space |
| Business data | Business app | Controlled app writes | PVC/CSI with backup, encryption, ACLs | Read/write + restore test |
| Export files for downstream | Consumer | Producer | Exchange folder, group/ACL, content validation | Consumer reads; reverse writes blocked |
| Host data | Approved special workload | Usually disallow container writes | Avoid hostPath; RO only if unavoidable | Check host access, Pod Security |

The matrix must cover **read, create, update, rename, delete, list directory**, and API data export rights, not just a binary `read/write`. A user unable to edit an existing file might still create a malicious new file in a writable directory.

## 7. Access Permission Verification Chain: From PodSpec to Actual Filesystem

~~~mermaid
flowchart TB
    A["Pod / Docker config"] --> B["Process UID/GID<br/>and supplementary groups"]
    B --> C["Volume type + mount flags<br/>rw/ro, path, subPath"]
    C --> D["Filesystem owner/mode<br/>POSIX ACL + umask"]
    D --> E["MAC/driver/backend<br/>SELinux, CSI, NFS, IAM"]
    E --> F{"Actual test<br/>read/create/write/delete"}
    F -->|PASS expected| G["Config evidence<br/>+ audit"]
    F -->|FAIL unexpected| H["Investigate EACCES/EROFS<br/>without chmod 777"]
~~~

### 7.1. Observation Commands on Linux Host/Container

~~~bash
# Do not print sensitive data contents; inspect metadata only.
id
ls -ldn /data /data/work 2>/dev/null || true
stat -c 'mode=%a owner=%u group=%g path=%n' /data 2>/dev/null || true
grep ' /data ' /proc/self/mountinfo || true
~~~

Minimal images may lack `stat`, `getfacl`, or a shell; in that case use an **authorized** debug container or inspect on the node per procedure. `getfacl`/`ls -Z` require corresponding tools and filesystem support. Limit displaying sensitive filenames or metadata in public systems.

### 7.2. Distinguishing Common Error Groups

| Error/Observation | Likely Causes | Investigation Direction |
| --- | --- | --- |
| `Permission denied` / `EACCES` | UID/GID, mode, ACL, SELinux, CSI/backend IAM | Compare process identity, ownership, ACL, mount, and audit |
| `Read-only file system` / `EROFS` | `ro` mount or read-only rootfs | Check `mountinfo`, `volumeMounts.readOnly`, Docker `readonly` |
| `No space left on device` / `ENOSPC` | Full PVC/emptyDir/tmpfs, quota/inodes | Check usage, requests/limits, filesystem quotas, and cleanup |
| `Operation not permitted` / `EPERM` | Capabilities, MAC, filesystem operations, backend | Check SELinux/AppArmor audit, mount flags, identity |
| File created but another container cannot read | Group/mode/umask, ACL, userns, different backend | Test access permissions in both containers |
| Pod slow to start due to `fsGroup` | Recursive ownership adjustment on large volume | Check driver type, fsGroupChangePolicy, mount events |
| `chown` fails on NFS | `root_squash` or server/backend permissions | Configure ownership server-side per procedure |

**Key skill:** Read both the configuration **and** test with the process's exact UID/GID. A Pod in `Running` status does not prove it has proper permissions across the entire read/write flow or cannot modify out-of-scope data.

## 8. Lab A — Docker Bind Mount: Right Owner, Wrong Owner, Then Read-Only Mount

**Objective:** Verify three states on the **same test directory**:

1. A process running with the owner's UID/GID can write to an RW bind mount.
2. A process with a different UID/GID lacks read/write access per directory mode.
3. A process with the matching UID/GID still cannot write through an RO bind mount.

**Prerequisites:** Docker Engine using **Linux containers on a native Linux host**, Bash, `busybox:1.36`, and permission to run a Docker sandbox. Docker Desktop, rootless, or `userns-remap` may alter how host permissions are mapped; **record differences rather than disabling host protections**. Do not run the lab on real data paths.

### Step 1. Create a Dedicated Host Directory and Check Owner

~~~bash
set -euo pipefail

# Avoid running as root to properly test unprivileged process DAC.
test "$(id -u)" -ne 0 || {
  echo "Use a non-root host account for this lab" >&2
  exit 1
}

LAB_DIR="$(mktemp -d "$HOME/bind-ownership-lab.XXXXXX")"
mkdir -m 0750 "$LAB_DIR/data"
umask 0027
printf '%s\n' "SAMPLE_DATA_ONLY" > "$LAB_DIR/data/report.txt"
chmod 0640 "$LAB_DIR/data/report.txt"

HOST_UID="$(id -u)"
HOST_GID="$(id -g)"

printf 'LAB_DIR=%s\nHOST_UID=%s HOST_GID=%s\n' \
  "$LAB_DIR" "$HOST_UID" "$HOST_GID"
stat -c 'mode=%a uid=%u gid=%g path=%n' \
  "$LAB_DIR/data" "$LAB_DIR/data/report.txt"
~~~

**Expected result:** Directory `0750` and file `0640` are owned by the host account that just created them. Creating the directory with `mktemp -d` avoids using a common host path that already holds data. Do not copy API keys, credentials, or sensitive files into the exercise directory.

### Step 2. Process with Matching UID/GID Can Read and Write

~~~bash
docker run --rm \
  --user "$HOST_UID:$HOST_GID" \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --mount "type=bind,src=$LAB_DIR/data,dst=/data" \
  busybox:1.36 sh -ec '
    id
    test "$(cat /data/report.txt)" = "SAMPLE_DATA_ONLY"
    printf "%s\n" "NEW_DATA" > /data/new.txt
    test "$(cat /data/new.txt)" = "NEW_DATA"
    echo "PASS: matching UID/GID can read and write RW mount"
  '

# Observe the new file on host without changing its owner:
stat -c 'mode=%a uid=%u gid=%g path=%n' "$LAB_DIR/data/new.txt"
~~~

**Expected result:** `PASS` and `new.txt` appears on the host; the file's UID/GID typically reflects the process identity under the active Linux mapping. On Docker Desktop/userns-remap, permissions may not match 1:1; analyze per engine instead of running `chmod 777` to mask errors.

### Step 3. Process with Different UID/GID Is Blocked by Directory Permissions

~~~bash
# Synthetic UID/GID distinct from owner; no host group membership.
if docker run --rm \
  --user 25001:25001 \
  --cap-drop ALL \
  --mount "type=bind,src=$LAB_DIR/data,dst=/data" \
  busybox:1.36 sh -c 'cat /data/report.txt' \
  >/dev/null 2>&1; then
  echo "FAIL: unrelated UID/GID read private data" >&2
  exit 1
else
  echo "PASS: unrelated UID/GID cannot read directory contents"
fi
~~~

**Expected result on native Linux under lab conditions:** `PASS` because directory mode `0750` and file mode `0640` grant no permissions to "other". If a system maps UID 25001 specially or has permissive ACLs, inspect `stat/getfacl` and user namespace config. **A test failure due to container startup or image pull failure is not a permission PASS**; check the cause and retry on a valid environment.

### Step 4. Even the Owner Cannot Write Through an RO Mount

~~~bash
docker run --rm \
  --user "$HOST_UID:$HOST_GID" \
  --cap-drop ALL \
  --mount "type=bind,src=$LAB_DIR/data,dst=/data,readonly" \
  busybox:1.36 sh -ec '
    test "$(cat /data/report.txt)" = "SAMPLE_DATA_ONLY"
    if touch /data/should-not-exist 2>/dev/null; then
      echo "FAIL: write allowed on read-only mount" >&2
      exit 1
    fi
    grep " /data " /proc/self/mountinfo || true
    echo "PASS: owner can read but cannot write RO mount"
  '
~~~

**Expected result:** `PASS`; the RO mount blocks writes even from the owner. Remember that the same host path can be mounted RW by **another** container. Thus an RO mount protects **one mount**, not creating "immutable object storage".

### Step 5. Clean Up Within Scope

When finished, record `LAB_DIR` and confirm it contains only `data/report.txt` and `data/new.txt` that you created. After verifying, delete **that exact lab directory** per local procedure. Do not use `docker system prune`, `chown -R`, or `chmod -R` on host paths outside the lab.

### Further Explanation

- If `docker run --user 10001` runs against host data owned by UID 1000, the process may receive `Permission denied`; this is not a Dockerfile bug but an ownership mapping issue.
- If switching from RW to RO causes the app to crash, separate read-only data from writable data: move temporary files to a dedicated area rather than opening RW on an entire directory holding secrets/config.
- If an attacker modifies a file via another container with an RW mount, a container using RO can still read **modified contents**. Integrity control must account for all writers.

## 9. Lab B — Kubernetes: `fsGroup`, `emptyDir`, and Read-Only ConfigMap

**Objective:** In a sandbox Pod have:

- Application process running as UID/GID `10001:10001`.
- `fsGroup: 20001` enabling access to an `emptyDir` volume with a supporting backend.
- `/work` writable; `/config` from a ConfigMap mounted read-only.
- Root filesystem remaining read-only and container running non-privileged.

**Requirements:** `kubectl`, a test cluster with compatible PodSecurity/admission, permission to create/read/delete Pods and ConfigMaps in a sandbox namespace you own. Do not run in production; do not include real Secrets or credentials in exercise files.

### Step 1. Check Context and Permissions

~~~bash
NS="secure-storage-sandbox"
kubectl config current-context
kubectl auth can-i create pods -n "$NS"
kubectl auth can-i create configmaps -n "$NS"
kubectl auth can-i get pods -n "$NS"
~~~

**Stop the lab** if the context points to the wrong cluster, the namespace is not provisioned, or resources named `volume-permission-demo`/`demo-readonly-config` belonging to someone else already exist. Do not create/alter production namespaces to test.

### Step 2. Create a Secret-Free Manifest

~~~bash
mkdir -p "$HOME/secure-storage-k8s-lab"
cd "$HOME/secure-storage-k8s-lab"

cat > volume-demo.yaml <<'YAML'
apiVersion: v1
kind: ConfigMap
metadata:
  name: demo-readonly-config
  namespace: secure-storage-sandbox
data:
  mode.txt: "READ_ONLY_CONFIG"
---
apiVersion: v1
kind: Pod
metadata:
  name: volume-permission-demo
  namespace: secure-storage-sandbox
  labels:
    app: volume-permission-demo
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 20001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-ec"]
      args:
        - |
          id
          printf 'DATA_FROM_APP\n' > /work/result.txt
          cat /config/mode.txt
          cat /work/result.txt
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
          drop: ["ALL"]
      volumeMounts:
        - name: scratch
          mountPath: /work
          readOnly: false
        - name: settings
          mountPath: /config
          readOnly: true
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 32Mi
    - name: settings
      configMap:
        name: demo-readonly-config
        defaultMode: 0444
YAML

kubectl apply --dry-run=client -f volume-demo.yaml
~~~

**Configuration notes:**

- `fsGroup` is in **Pod securityContext**, not container securityContext.
- `readOnlyRootFilesystem` and `volumeMounts.readOnly` are at the **container** level.
- `defaultMode: 0444` makes ConfigMap files readable with an appropriate mode, which does not mean everyone on the host can read Secrets: this is a ConfigMap **with no secret data**.
- Only `/work` is mounted RW. Do not mount `/etc`, `/app`, or `hostPath` RW.
- Use `emptyDir` for temporary files, **not** for business data that must persist after Pod deletion.

### Step 3. Apply Only in the Authorized Sandbox

~~~bash
kubectl apply -f volume-demo.yaml
kubectl wait -n "$NS" --for=condition=Ready \
  pod/volume-permission-demo --timeout=120s
kubectl logs -n "$NS" volume-permission-demo
~~~

**Expected result:** `id` shows UID `10001` and supplementary group `20001`; logs show `READ_ONLY_CONFIG` and `DATA_FROM_APP`. If not Ready, use `kubectl describe pod` and `kubectl logs`. The Pod may fail if policies, image pull, file modes, storage plugins, or runtimes are incompatible; do not disable security controls just to force it to run.

### Step 4. Test Permitted vs. Disallowed Write Paths

~~~bash
kubectl exec -n "$NS" volume-permission-demo -c app -- sh -ec '
  id
  test "$(cat /config/mode.txt)" = "READ_ONLY_CONFIG"
  test "$(cat /work/result.txt)" = "DATA_FROM_APP"
  echo "SECOND_WRITE" > /work/second.txt

  if touch /config/forbidden.txt 2>/dev/null; then
    echo "FAIL: config mount unexpectedly writable" >&2
    exit 1
  fi

  if touch /etc/should-not-write 2>/dev/null; then
    echo "FAIL: root filesystem unexpectedly writable" >&2
    exit 1
  fi

  echo "PASS: /work RW, /config RO, rootfs RO"
'
~~~

**Expected result:** PASS. This check uses both positive and negative cases; testing only blocked writes without verifying the app can write to the right place can mistake a broken storage Pod for a protected Pod.

### Step 5. Read Metadata to Cross-Check Runtime Against PodSpec

~~~bash
kubectl get pod -n "$NS" volume-permission-demo -o json |
  jq -r '
    . as $p |
    "podUID=" + ($p.spec.securityContext.runAsUser|tostring),
    "podGID=" + ($p.spec.securityContext.runAsGroup|tostring),
    "fsGroup=" + ($p.spec.securityContext.fsGroup|tostring),
    (
      $p.spec.containers[] |
      "container=" + .name +
      " rootfsRO=" + (.securityContext.readOnlyRootFilesystem|tostring),
      (
        .volumeMounts[]? |
        "mount=" + .mountPath +
        " ro=" + ((.readOnly // false)|tostring)
      )
    )
  '

# Inspect actual ownership/mode inside the volume:
kubectl exec -n "$NS" volume-permission-demo -c app -- \
  sh -c 'id; ls -ldn /work /config; ls -ln /work'
~~~

**What to record:** `runAsUser`, `fsGroup`, per-mount RW/RO, and `ls -ldn`. If group ownership is not as expected, do not immediately conclude `fsGroup` does not work: inspect `emptyDir`, mount permissions, kubelet, and how permissions are actually applied.

### Step 6. Clean Up Exact Lab Resources

~~~bash
# Delete only the two objects you created and verified ownership of.
kubectl delete -f volume-demo.yaml
~~~

When the Pod is deleted, `emptyDir` is deleted with it. Do not run `kubectl delete pods --all` or delete shared namespaces; do not use this sample YAML to test real Secret files.

## 10. Lab C — Docker Named Volume: Separating Write Owner and Read-Only Group

**Objective:** Practice separating **producer** and **consumer** roles on an independent volume. Perform a one-time owner/group setup as root **only inside the lab's named volume**, after which all processes run non-root.

**Prerequisites:** Docker Engine sandbox. Volume `perm-share-lab` must not already exist; **do not run** if it belongs to another workload. Do not mount host paths or include real data.

### Step 1. Create a New Named Volume

~~~bash
if docker volume inspect perm-share-lab >/dev/null 2>&1; then
  echo "STOP: volume perm-share-lab already exists; will not overwrite" >&2
  exit 1
fi

docker volume create perm-share-lab

# Only set up ownership for a NEW directory inside the lab named volume.
# Do not use this command on PVCs, hostPath, or volumes with real data.
docker run --rm --user 0:0 \
  --mount type=volume,src=perm-share-lab,dst=/data \
  busybox:1.36 sh -ec '
    mkdir -p /data/share
    chown 10001:20001 /data/share
    chmod 2750 /data/share
    ls -ldn /data/share
  '
~~~

**Meaning:** `2750` sets setgid on the directory: owner `10001` has write access; group `20001` has only read/traverse, no group-write. **Running `chown` as UID 0 appears only during blank lab volume setup**; never copy `chown -R` onto shared/production PVCs.

### Step 2. Producer Is Permitted to Create Data

~~~bash
docker run --rm \
  --user 10001:20001 \
  --cap-drop ALL \
  --mount type=volume,src=perm-share-lab,dst=/data \
  busybox:1.36 sh -ec '
    umask 0027
    echo "SAMPLE_REPORT" > /data/share/report.txt
    ls -ln /data/share/report.txt
    echo "PASS: producer wrote report"
  '
~~~

**Expected result:** `report.txt` has mode equivalent to `0640` and matching group per setgid/umask, depending on filesystem. Because the producer owns the directory, creating the file is allowed.

### Step 3. Consumer in the Same Group Can Only Read

~~~bash
docker run --rm \
  --user 10002:20001 \
  --cap-drop ALL \
  --mount type=volume,src=perm-share-lab,dst=/data,readonly \
  busybox:1.36 sh -ec '
    test "$(cat /data/share/report.txt)" = "SAMPLE_REPORT"
    if touch /data/share/consumer-file 2>/dev/null; then
      echo "FAIL: consumer wrote shared directory" >&2
      exit 1
    fi
    echo "PASS: same group may read, RO mount prevents writes"
  '
~~~

**Important point:** The consumer test uses a **read-only mount**, so writes are blocked by both directory mode (group lacks `w`) **and** the mount flag. To distinguish the two layers, test once more in the sandbox only with an **RW mount** and `--user 10002:20001`; writes must still fail because `/data/share` is `2750`, provided the filesystem/mapping supports it properly. For reading, group `20001` and `0640` allow reading the file.

### Step 4. Account in Another Group Cannot Read

~~~bash
if docker run --rm \
  --user 10003:30003 \
  --cap-drop ALL \
  --mount type=volume,src=perm-share-lab,dst=/data,readonly \
  busybox:1.36 sh -c 'cat /data/share/report.txt' \
  >/dev/null 2>&1; then
  echo "FAIL: unrelated GID read restricted data" >&2
  exit 1
else
  echo "PASS: unrelated GID denied by directory/file DAC"
fi
~~~

**Expected result:** PASS. If results differ, check owner/mode, ACLs, user namespaces, and root/capabilities; do not change to `0777`.

### Step 5. Clean Up Lab Named Volume

~~~bash
# Delete only the volume created by this lab; do not use volume prune.
docker volume rm perm-share-lab
~~~

Ensure no container is still using the volume, and verify the data is test-only. Do not delete production volumes to demonstrate `Retain/Delete`.

### Summary of the Three Labs

| Test | Verified Protection Level | Do Not Over-Conclude |
| --- | --- | --- |
| Bind mount, matching owner | DAC permits matching identity to write | Says nothing about other containers with special privileges |
| Bind mount, mismatched owner | DAC denies different identity on compatible Linux host | Does not prove data is encrypted or cannot leak via API |
| Bind mount `readonly` | RO mount blocks writes from that container | Does not prove another writer cannot modify the backend |
| Pod `fsGroup` + emptyDir | Matching runtime group/volume lets non-root write | Does not guarantee all CSI/NFS behave like emptyDir |
| ConfigMap RO | Container cannot write to config mount | Does not stop admins from updating the ConfigMap |
| Producer/consumer named volume | Writer owner, reader group, and outsider restricted | Does not replace Docker daemon and volume driver controls |

## 11. PVC, CSI, and Persistent Data: Avoid Treating Mount Mode as Full Ownership

### 11.1. Define Requirements Before Selecting Storage

An application with persistent data must answer:

1. **Who creates and who owns the data?** One workload or multiple Pods/tenants reading/writing together?
2. **Are concurrent writes required?** Single writer, multiple readers, or multiple writers with locking/transactions?
3. **How long does data survive?** Across container restarts, Pod replacement, node failure, cluster disaster, or even after PVC deletion?
4. **How sensitive is the data?** Does it need encryption at rest, encryption in transit, key rotation, data locality, and access audits?
5. **Who has permission to attach the volume?** RBAC to create Pods, permission to use PVCs in the namespace, StorageClass/CSI policy, cloud IAM, share credentials?
6. **What are recovery requirements?** Backups/snapshots, restore tests, filesystem consistency, recovery point, and secure deletion requirements?

Choosing an RWX PVC just because it is "easy to share" can inadvertently open concurrent writes and expose data across Pods. Conversely, using `emptyDir` for data that must survive Pod deletion is an architectural error, not a chmod error.

### 11.2. Read-Only PVC Mount in a Workload

Example **excerpt from a PodSpec**; must not be applied verbatim because `approved-reports-pvc` is a placeholder:

~~~yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
  containers:
    - name: reports-viewer
      image: registry.example.invalid/team/reports@sha256:<APPROVED_DIGEST>
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
      volumeMounts:
        - name: reports
          mountPath: /reports
          readOnly: true
  volumes:
    - name: reports
      persistentVolumeClaim:
        claimName: approved-reports-pvc
        readOnly: true
~~~

The two positions have **independent purposes**:

- `volumeMounts[].readOnly: true` requests a read-only mount for this container.
- `persistentVolumeClaim.readOnly: true` requests using the PVC read-only at the Pod volume source.

In real systems, verify both the **PodSpec** and **actual mount flags**, along with driver behavior. Another Pod with an RW mount and matching permissions can still modify underlying data if the storage permits; writers and data requiring integrity must be governed.

### 11.3. Relationship Between Kubernetes `accessMode` and Data Permissions

Suppose a PVC is created with `ReadWriteOnce` and the backend supports a single writer node. That does **not** automatically prevent two Pods **on the same node** from writing to the same filesystem. If you need to block RW mounts by multiple Pods, consider `ReadWriteOncePod` when supported by CSI and Kubernetes version; even then, multiple containers within the **same Pod** can share data per declared mounts.

On RWX, access from Pods across multiple nodes typically depends on server-side filesystem permissions such as NFS/CephFS/SMB or equivalent services, not just UIDs seen on one node. Linux POSIX ACLs, user mapping, NFS export policies, and backend IAM can determine outcomes.

### 11.4. Lifecycle Policies and Data Deletion

When deleting a PVC, the fate of the volume/backend can depend on **`PersistentVolume reclaimPolicy`** (e.g., `Delete` or `Retain`), PV state, and CSI/cloud provider mechanics. `Retain` keeps the resource for manual handling; this can cause **data to remain** after the application is deleted. `Delete` can delete the backend resource via the driver, though it may not automatically delete backups/snapshots everywhere.

**Proper governance:** record classification metadata, owner, retention, encryption keys, cleanup procedures, and deletion verification records; do not infer from `kubectl delete pvc` that data has been securely erased.

### 11.5. Read-Only Inspection Commands for PVC and PV

~~~bash
NS="secure-storage-sandbox"

# Inspect claims, modes, StorageClass, and status; do not read data.
kubectl get pvc -n "$NS" -o wide

# If cluster-scoped RBAC is available, only observe PV/StorageClass:
kubectl get pv
kubectl get storageclass

# Details of a selected claim; replace placeholder with real name:
kubectl describe pvc -n "$NS" APPROVED_PVC_NAME
~~~

**Do not infer from `STATUS=Bound`** that file access, encryption, and backups are all secure. `Bound` only indicates the claim was satisfied by the storage system; filesystem permissions must be tested separately with an authorized workload owner.

## 12. Secrets, Structured Data, and Attack Paths Through Writable Mounts

### 12.1. Readable Secret Volumes Can Still Be Stolen

A Secret mounted `readOnly: true` prevents the container from writing to that file, but a process with read access can still:

- Read credentials/CA private keys needed by the app and send them out over the network.
- Accidentally print secrets into logs, exceptions, or crash dumps.
- Copy data out to a writable volume, egress channel, or another API.

Therefore Secrets must be managed **separately**: minimal namespace/service account, authN/authZ, rotation, encryption at rest where needed, network egress, and runtime monitoring. Do not use ConfigMaps to hold secrets just to make files easy to read.

### 12.2. Symlinks, Write Paths, and Untrusted Data

If a container can create files in a shared directory, it can leave dangerous filenames, symlinks, overly permissive files, or payloads that another process will parse/extract. Modern systems have mechanisms to reduce symlink/race risks in mounts, but **do not** rely on them to treat an exchange directory as a trusted source.

Preventive practices:

- Do not execute scripts/plugins from a directory writable by untrusted users or lower-trust containers.
- When reading files created by others, check canonical path, file type, owner, size, parser limits, and directory escapes.
- Do not let one container write into a directory holding configurations/binaries used by a higher-privilege container.
- Consider mounting `nosuid,nodev,noexec` on scratch areas when supported by runtime/storage and the app does not need execution; **do not** treat `noexec` as an absolute sandbox.
- Use `subPath` intentionally; avoid assuming Secret/ConfigMap updates always propagate through `subPath` mounts.

### 12.3. Separating Data by Tenant and Workload

A single RWX PVC provisioned to multiple tenants under `/data/all-tenants` easily leads to lateral data access if permissions are set via a shared group. A stronger model separates PVCs or storage namespaces/directories per tenant, dedicated backend permissions, and appropriate service accounts/IAM. You must test whether Pod of tenant A can read/write tenant B's data; **negative testing is an essential security test**.

## 13. Operations: When File Permissions Crash Apps or Corrupt Data

### 13.1. Scenario: Non-Root Application Cannot Write to PVC

**Symptom:** App running as UID `10001`, mounting `/data`, receives `Permission denied`.

**Correct procedure:**

1. Read PodSpec: UID/GID, `fsGroup`, `volumeMounts.readOnly`, PVC type, StorageClass.
2. `kubectl exec ... -- id` and `ls -ldn /data` (metadata only) to see effective identity and owner/mode.
3. Check volume backend, CSI driver, NFS/`root_squash`, SELinux policy, or ACLs.
4. Confirm **which writer** needs permissions; if the app only needs to read, mount RO instead of loosening write permissions.
5. Adjust group/mode/ACL **on the exact path**, preferring approved provisioning/mount options, and retry with the real UID.
6. Check sidecars, backup jobs, snapshots, performance, and other Pods before changing permissions on a shared volume.

**Avoid:** switching the Pod to root, privileged, adding `CAP_DAC_OVERRIDE`, or running `chown -R 777`. `chown` takes owner/group while `chmod` changes mode; both can break data/policies when applied recursively without control.

### 13.2. Scenario: Root `initContainer` Running `chown` on Millions of Files

A team uses a root `initContainer` running `chown -R` across an entire PVC on every Pod startup to solve non-root permissions. This can:

- Prolong startup times, slow rollouts, and cause heavy I/O.
- Change file ownership belonging to other workloads/tenants on a shared volume.
- Fail on NFS with `root_squash` or storage backends that do not support `chown` as expected.
- Make containers rely on broader root privileges than necessary.

**Improvement:** design ownership at volume provisioning time, use `fsGroup` where suitable, evaluate `fsGroupChangePolicy: OnRootMismatch` with supporting drivers, split PVCs per app/tenant, and test readiness/rollouts under realistic load.

### 13.3. Scenario: Pod A Mounts RO Yet Sees Data Changing

RO only forbids **Pod A from writing through that mount**; Pod B or a backend administrator can modify data. Investigate all mount writers, ACLs, and storage audits; if data must be immutable, publish artifacts by digest or use object versioning/immutability/WORM per business needs rather than relying solely on RO mounts.

### 13.4. Scenario: Quota Full or Files Suddenly Disappear

`ENOSPC` can come from `emptyDir`/PVC quotas, inodes, ephemeral-storage, or backend limits. Missing files can result from Pod replacement clearing `emptyDir`, another app deleting entries in a shared directory, or storage lifecycle rules. Inspect metrics/events, file retention, and durability requirements; **do not** remove quotas indefinitely to avoid errors.

## 14. CI/CD, Admission Policy, and Storage Change Control

### 14.1. Pre-Deployment Checks

1. **Image and runtime identity:** image pinned by scanned/signed digest, no private keys; Dockerfile sets non-root USER and Kubernetes sets appropriate `runAsNonRoot`/UID/GID.
2. **Volume inventory:** for every `volumeMount`, record type, `mountPath`, `readOnly`, owner, and write necessity. Block `hostPath` outside an allowlist.
3. **Rootfs:** main and init containers have `readOnlyRootFilesystem` per policy; writable mounts only on required paths.
4. **Privileges:** avoid `runAsUser: 0`, privileged, or adding capabilities to bypass DAC; any exception needs an owner/expiry.
5. **Data classification:** Secrets/configs use RO mounts, persistent data uses PVC/CSI and backups, scratch has quotas.
6. **Shared storage:** RWX PVCs or host binds must have tenant separation, owner/group/mode/ACL, and tests proving unauthorized Pods **cannot read/write**.
7. **PVC/CSI semantics:** understand RWO/RWOP/RWX, NFS/SELinux, fsGroup/CSI behavior, reclaim policy, encryption, and snapshots.
8. **Negative tests:** wrong UID/GID denied, RO mount write fails, right UID writes only to right directory, unauthorized Pod cannot mount sensitive data.

### 14.2. Auditing `volumeMounts` with Read-Only Commands

~~~bash
NS="secure-storage-sandbox"

kubectl get pods -n "$NS" -o json |
  jq -r '
    .items[] as $pod
    | ($pod.spec.containers[]?) as $container
    | ($container.volumeMounts[]?) as $mnt
    | (
        [
          $pod.spec.volumes[]?
          | select(.name == $mnt.name)
          | if .hostPath then "hostPath"
            elif .persistentVolumeClaim then "PVC"
            elif .secret then "Secret"
            elif .configMap then "ConfigMap"
            elif .emptyDir then "emptyDir"
            else "other"
            end
        ] | first // "unknown"
      ) as $kind
    | [
        $pod.metadata.name,
        $container.name,
        $mnt.name,
        $mnt.mountPath,
        (if $mnt.readOnly == true then "RO" else "RW" end),
        $kind
      ] | @tsv
  '
~~~

**How to read:** The report maps each mount to its container and volume type. `hostPath RW`, `PVC RWX RW`, Secret/ConfigMap mounts lacking explicit RO, or mounts overlapping `/app`/`/etc` require policy review. Do not automatically flag a mount as a vulnerability just for being RW: a DB must have somewhere to write, though write permissions must be bounded and evidenced.

**Command limitations:** Lists only `spec.containers`, excluding `initContainers` and `ephemeralContainers`. A complete audit must inspect all container types, namespaces, desired Deployments, Jobs/CronJobs, storage backends, and the control plane, not only running Pods.

### 14.3. Admission Policy Outline

~~~text
FOR each container/initContainer:
  REQUIRE runAsNonRoot and least-privilege securityContext
  REQUIRE root filesystem read-only unless approved exception
  FOR each mount:
    IF mount is Secret/ConfigMap -> REQUIRE readOnly policy
    IF mount is hostPath -> DENY except tightly approved cases
    IF mount is writable -> REQUIRE approved directory and volume type
    CHECK no writable mount over application code/config

FOR each PVC/workload:
  CHECK data classification, writer scope, approved StorageClass
  CHECK access mode and tenant separation
  CHECK ownership/access evidence and review date

IF policy cannot establish required checks:
  DENY production admission under the declared fail-closed policy
~~~

This is **pseudocode**, not copy-pasteable Kyverno/Gatekeeper/ValidatingAdmissionPolicy syntax. Kubernetes admission normally cannot verify every POSIX ACL and backend IAM permission from Pod YAML alone; storage inventories and runtime tests are also required. Use sandbox/audit phases per policy engine capabilities before enabling production enforcement.

## 15. When Unauthorized Volume Access or Modification Is Suspected

**Indicators:** a low-trust container creating strange files in a shared mount, data changing outside releases, processes reading Secrets outside business flows, I/O/PVC anomalies, or unapproved writable `hostPath`.

1. **Triage and preserve evidence:** record Pod/namespace/node, image digest, container UID/GID, mounts, PV/PVC/storage backend, timestamps, and file metadata. Do not run evidence-destroying commands like `rm -rf`/`chown -R`.
2. **Scope permissions:** list all Pods/containers mounting the same PVC/host path; analyze RO/RW, supplementary groups, ACLs, service accounts, RBAC, CSI/IAM, and off-cluster writers.
3. **Contain:** per incident playbook, isolate the workload, block mounts/egress, revoke secrets, or lock actors able to modify storage; protect availability and forensic evidence.
4. **Assess impact:** determine which files were read/modified/deleted, backups/snapshots, network-exfiltrated data, and whether binaries/configs used by other containers were altered.
5. **Recover:** use clean snapshots/backups, verified data/versions, and trusted-digest images; verify business integrity and ownership groups before rollout.
6. **Root remediation:** reduce privileges, separate volumes/tenants, block `hostPath`, fix `fsGroup`/ACLs, IAM, storage encryption, policies, and runtime monitoring.
7. **Close incident:** obtain evidence that out-of-scope writers are blocked, data is properly restored, secrets are rotated where needed, and negative/regression tests pass.

**Important:** Changing ownership or switching a mount to RO after a compromise does not restore altered data and does not revoke credentials already read. Storage protection must combine logs/audits, backups, and response plans.

## 16. Acceptance Checklist

| Check Group | PASS Condition | Evidence |
| --- | --- | --- |
| Workload identity | Correct UID/GID, non-root/non-privileged per policy | `id`, PodSpec, Docker inspect |
| Owner/group | Files/dirs have proper numeric owner/group | `stat -c`, `ls -ln`, backend ACL |
| Permission bits | `0600/0640/0700/0750` or mode with clear justification | `stat`, ACL, umask |
| Mount paths | Code/config not overwritten by RW volume | Mount inventory and review |
| Bind mount | Specific host path, no Docker socket/system secrets | Compose/CLI + host inspection |
| Named volume | Owner, creator, users, and lifecycle governed | Docker volume inventory/driver |
| Rootfs/RO | Rootfs RO; config/secret mounts RO | Runtime mountinfo and negative test |
| Cross-container permissions | Wrong UID/GID and other tenants cannot read/write | Actual negative tests |
| Kubernetes groups | Appropriate `fsGroup`, CSI/NFS support verified | PodSpec, CSI docs, runtime stat |
| PVC access | RWO/RWOP/RWX chosen per real need, not assumed as ACL | PVC/PV/CSI evidence |
| Secret protection | Secret RBAC/IAM, RO mount, values not logged | Security review, secrets rotation |
| Data sharing | Producer/consumer roles separated, no broad RW | Flow/permission matrix |
| Quota & durability | Scratch has sizeLimit; durable data has backups | Resource metrics, restore test |
| Data deletion | PVC reclaim policy, snapshots/retention accounted for | Lifecycle/cleanup records |
| CI/admission | HostPath/privileged/open mounts detected | Policy tests, admission logs |
| Incident monitoring | Abnormal access/mounts detected, owner assigned | Alerts, runbook, audit logs |

**Practical pass criteria:** Lab A shows the matching owner can write, mismatched UID/GID is denied, and RO mount blocks the owner; Lab B shows the non-root app writes `emptyDir` while ConfigMap/rootfs remain read-only; Lab C separates writer producer, read-only consumer, and blocked outsider. Learners must explain **why** each test passed/failed and the practical limitations with real storage drivers.

## 17. Self-Assessment Questions

**Question 1.** Two images both have a user named `app`. Are they guaranteed to have the same permissions on a host bind mount?

**Question 2.** A file has mode `0440` while its containing directory has mode `0770`. Can a user in the same group delete the file?

**Question 3.** Does Docker `--read-only` automatically block all writes to an RW-mounted named volume?

**Question 4.** A Pod with `runAsUser=10001` cannot write to a PVC. Should you immediately switch to root or run `chmod 777`?

**Question 5.** Does `fsGroup=20001` guarantee every NFS/CSI volume automatically chowns to group 20001?

**Question 6.** Does a `ReadWriteOnce` PVC restrict writes to only a single Pod?

**Question 7.** When is `ReadWriteOncePod` worth considering?

**Question 8.** One Pod mounts a PVC read-only; another Pod has an RW mount to the same backend. Can the data read by the first Pod change?

**Question 9.** Does `volumeMounts[].readOnly=true` keep a Secret safe from network exfiltration?

**Question 10.** What are the risks of a root `initContainer` running `chown -R` on a large RWX volume?

**Question 11.** Why is `Permission denied` insufficient to conclude only POSIX mode bits are wrong?

**Question 12.** After deleting a PVC, can you conclude all copies of the data on the cloud and snapshots have been securely erased?

**Question 13.** A compromised container has permission to create files in a script directory used by another privileged container. What is the priority mitigation?

**Question 14.** Why might testing `docker run --user 10001` on Docker Desktop behave differently from a native Linux host?

### Suggested Answers

1. **No.** Numeric UID/GID is the DAC identity and can differ across images and user namespaces.
2. **Possibly.** Delete/rename rights depend on write+execute permissions on the directory and sticky bit/other controls, not just file mode.
3. **No.** RO rootfs and RO mounts are two separate settings.
4. **No.** Check UID/GID/mode/ACL/mount/SELinux/CSI/NFS and then grant narrow permissions in the right place.
5. **No.** `fsGroup` behavior depends on volume type, CSI driver, NFS/`root_squash`, and delegation capabilities.
6. **No.** RWO primarily limits mounts per node; multiple Pods on the same node can use it depending on backend.
7. When you need to restrict RW volume mounting to a single Pod in the cluster and the CSI backend/version supports it.
8. **Yes.** RO only prevents writes via the first Pod's mount; another writer can still modify the backend.
9. **No.** RO does not block a process already authorized to read the Secret from exfiltrating it.
10. Slow start/rollout, heavy I/O writes, changing another tenant's owner, and potential failure on NFS.
11. SELinux/AppArmor, ACLs, driver/IAM, user namespaces, and parent directory permissions can also cause failures.
12. **No.** Must verify `reclaimPolicy`, snapshots, backups, replicas, and the driver/provider's deletion process.
13. Separate storage, remove write access to executable/config paths, inspect data, enforce least privilege, and assess compromise.
14. Docker Desktop uses a VM/file sharing layer and maps permissions differently from native Linux; check the engine and backend.

## 18. References

- [Docker — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): `readonly`, host path access, and bind risks.
- [Docker — Volumes](https://docs.docker.com/engine/storage/volumes/): named volumes, mounting, and lifecycle.
- [Docker — Rootless mode](https://docs.docker.com/engine/security/rootless/): Docker daemon/containers in unprivileged user namespaces.
- [Docker — User namespace remapping](https://docs.docker.com/engine/security/userns-remap/): container-to-host UID/GID mapping.
- [Docker — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): temporary files, mount options, and lifecycle.
- [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `runAsUser`, `runAsGroup`, `fsGroup`, and filesystem permissions.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/): `emptyDir`, `ConfigMap`, `Secret`, PVC, `hostPath`, and mount flags.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PV/PVC, `accessModes`, lifecycle, and reclaim policies.
- [Kubernetes — CSI Volume fsGroup Support](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/#delegating-volume-permission-and-ownership-change-to-csi-driver): conditions for delegating `fsGroup` management to CSI drivers.
- [Kubernetes — StorageClasses](https://kubernetes.io/docs/concepts/storage/storage-classes/): provisioning, reclaim, and storage characteristics.
- [Kubernetes — Good practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): secrets, permission limits, and encryption.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): restricting privileged/`hostPath`/capabilities and Pod hardening.
- [Linux man-pages — chmod(1)](https://man7.org/linux/man-pages/man1/chmod.1.html), [stat(1)](https://man7.org/linux/man-pages/man1/stat.1.html), [credentials(7)](https://man7.org/linux/man-pages/man7/credentials.7.html): mode, file metadata, and process identity.

**Core takeaway:** "Being able to mount a volume" does not equal "safe access". To protect data mounted into containers, define **exact numeric UID/GID and supplementary groups**, permission both **files and directories**, choose the **right volume type and RO/RW level**, understand **CSI/NFS/user namespace backends**, separate producers/consumers, and restrict writers. Then **verify with allow and deny tests in the actual runtime**, while protecting secrets, backups, lifecycles, and response capabilities when data is modified without authorization.
