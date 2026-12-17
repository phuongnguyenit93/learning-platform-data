# Volume and Data Permissions When Using Rootless

## 1. The Problem: Rootless Is Safer, Yet Data Still Needs Proper Permissions

A container running **rootless** does not necessarily hold root privileges on the host. That is an important advantage for limiting the blast radius of application bugs or runtime vulnerabilities. However, data security does not depend solely on whether the daemon runs under UID 0. An application still needs to read configuration, write databases, share caches, store artifacts, and use persistent volumes. Every data operation traverses multiple layers: **process UID/GID → user namespace → mount → filesystem/ACL/LSM → device or storage backend**.

A typical scenario:

- Developer `alice` has UID 1000 on the host and runs rootless Docker/Podman.
- The container uses a user namespace in which UID 0 may map to host UID 1000; UID 10001 may map to subordinate UID 241072.
- Host directory `/home/alice/project-data` belongs to UID 1000 with mode `0700`.
- The application runs as container UID 10001 and bind-mounts that directory.
- The application reports `Permission denied` even though `alice` can read/write the directory normally on the host.

This can be the **intended behavior of the protection mechanism**, not a rootless bug. Fixing it with `chmod -R 777`, mounting the entire home directory, or switching the daemon to rootful can strip away the very boundary meant to be preserved.

In the **Running Rootless** chapter of **DEVSECOPS_CONTAINER_SECURITY**, this lesson dives into **volume and data permissions in rootless mode**, connecting to end-to-end container security across image builds, registry distribution, Linux privilege constraints, Pod/Kubernetes configuration, secrets protection, runtime monitoring, and incident response.

### Learning Objectives

After completing this lesson, you will be able to:

1. Explain why "rootless", "non-root", "file owner", and "volume access permissions" are distinct properties.
2. Read UID/GID mappings and deduce permissions on the host's backing filesystem.
3. Distinguish bind mounts, named volumes, tmpfs, writable container layers, Kubernetes volumes/PVCs, and remote storage.
4. Diagnose owner, mode, ACL, supplementary group, SELinux/AppArmor, and read-only mount errors.
5. Choose least-privilege permission solutions without using `chmod 777` or host privileges.
6. Recognize when idmapped mounts, Podman `keep-id`, `:U`, `:z/:Z`, Kubernetes `fsGroup`, or CSI drivers are genuinely helpful.
7. Design data backup/restore and migration workflows that preserve ownership when subordinate ranges or hosts change.
8. Practice safely on narrowly scoped dummy data, record evidence, and propose controls and incident response workflows.

## 2. The Permission Model: Process Sees One UID, Host May See Another

### 2.1. User Namespaces and Subordinate IDs

Rootless container engines typically use Linux **user namespaces** to map identities. Linux stores these maps in:

- `/proc/<pid>/uid_map`: translates UIDs between the process's user namespace and the parent namespace.
- `/proc/<pid>/gid_map`: translates GIDs via the corresponding mechanism.
- `/etc/subuid` and `/etc/subgid`: allocation sources for subordinate ID ranges on many distributions.

Example for a host user with UID/GID 1000, granted subordinate IDs starting at 231072:

~~~text
# Illustrative lines, not the config of every runtime
/etc/subuid: alice:231072:65536
/etc/subgid: alice:231072:65536

# Simulated contents of /proc/self/uid_map and gid_map:
         0       1000          1
         1     231072      65536
~~~

The three columns of the mapping are **starting ID inside**, **starting ID in parent namespace**, and **count of consecutive IDs**. With this example:

| ID in Container | Corresponding ID in Parent/Host Namespace in Example | Meaning |
|---:|---:|---|
| 0 | 1000 | Container root holds identity of host user `alice` |
| 1 | 231072 | Start of subordinate range |
| 1000 | 232071 | 231072 + (1000 − 1) |
| 10001 | 241072 | 231072 + (10001 − 1) |
| 65536 | 296607 | End of the 65,536-ID subordinate segment |
| 65537 | Unmapped | Cannot derive a host ID using this table |

To compute an ID within a mapped segment:

\[
\mathrm{outsideID}=\mathrm{outsideStart}
+(\mathrm{insideID}-\mathrm{insideStart})
\]

If user namespaces are **nested**, the "outside" column points to the direct parent namespace; finding the ID in the host's initial user namespace requires chaining multiple mappings. Do not treat every `uid_map` table as a direct link to host UIDs.

### 2.2. Rootless Engine vs. Non-Root Application

| Deployment Type | Engine/Daemon | Application UID/GID | Volume Conclusion |
|---|---|---|---|
| Rootless Docker/Podman, app UID 0 in userns | Unprivileged host user | Usually maps to host user's UID depending on config | Can read files the host user is allowed to read if volume is mounted |
| Rootless engine, app UID 10001 in userns | Unprivileged host user | Can map to a separate subordinate ID | Host UID 1000 file permissions do not automatically apply to host UID 241072 |
| Rootful engine, app `USER 10001`, no remap | Engine holds host privileges | UID may remain 10001 in host namespace | Non-root does not imply UID mapping |
| Rootful Docker with `userns-remap` | Daemon still runs privileged | Process UIDs remapped | Distinct from rootless daemon, though volumes face similar mapping issues |
| Kubernetes Pod `runAsNonRoot: true` | Depends on kubelet/runtime | Non-root inside Pod | Does not prove Pod user namespaces or rootless daemon are enabled |

**Key lesson:** user namespaces reduce certain host privileges, yet if a host file's owner matches the exact host UID to which a container process maps, that process holds owner permissions on that file. Rootless **does not** automatically protect files belonging to the user operating the engine.

### 2.3. Read Evidence Before Editing Permissions

~~~bash
# Inside the container under inspection:
id
cat /proc/self/uid_map
cat /proc/self/gid_map
grep -E '^(Cap(Prm|Eff|Bnd)|NoNewPrivs):' /proc/self/status
~~~

These commands inspect the **exact process running the shell**, not every process if the image runs multiple daemons or helpers under different UID/GIDs. For critical services, capture info for the target process or specific PID along with container ID/image digest.

## 3. Data Protection Boundaries: A Path Is Reachable Only When Mounted

A rootless container does not automatically see the entire host filesystem. The runtime defines a **mount namespace**, the image's root filesystem, and the list of mounts provided to the container. When a host path is bind-mounted, it becomes an asset accessible to the container process subject to the remaining permission layers.

~~~mermaid
flowchart TB
    U["Host user: UID 1000"] --> RT["Rootless runtime"]
    MAP["UID/GID mapping + user namespace"] --> PROC["Container process UID 0 / 10001"]
    RT --> PROC
    DATA["Host /home/alice/project-data"] --> M["Bind mount / volume mount"]
    PROC --> M
    M --> DAC["Owner/group/mode + ACL"]
    DAC --> LSM["SELinux/AppArmor + mount flags"]
    LSM --> FS["Backing filesystem / storage"]
    R["Read-only mount"] -.-> M
    B["Backup + encryption + audit"] -.-> FS
~~~

An access attempt can be denied by **any layer**. Fixing one layer does not bypass the rest.

Components to distinguish:

- **Mount namespace:** which mount points are exposed to the container?
- **User namespace:** in which scope do processes/mounts interpret IDs and capabilities?
- **DAC/ACL:** what operations does the host filesystem permit for the numeric UID/GID?
- **Mount options:** does the filesystem/mount carry read-only, `noexec`, `nosuid`, or idmapped policies?
- **LSM:** does AppArmor/SELinux block the path/type/operation?
- **Storage backend:** does the driver, NFS, SMB, CSI, or object storage enforce separate auth/ACLs?
- **Cgroups and quotas:** is writing permitted yet blocked by full disk or exhausted inodes?

Thus a write failure can stem from `Read-only file system`, `Permission denied`, `No space left on device`, or backend limits; never collapse all of them into "container lacks root".

## 4. Linux DAC Permissions: Modes, Groups, ACLs, and Parent Directories

### 4.1. File Permissions Differ from Directory Permissions

In classic Linux DAC, `rwx` means different things on files versus directories:

| Object Type | `r` | `w` | `x` |
|---|---|---|---|
| File | Read contents | Modify contents if other conditions allow | Execute per applicable policy |
| Directory | List entry names | Create/delete/rename entries when combined with suitable rights | Traverse/search to reach entries |

A `0644` file inside a `0700` directory can still be **unreadable** to a process lacking permission to traverse the parent directory. Checking only `ls -l file.txt` is insufficient; inspect every path component.

Example:

~~~bash
stat -c '%u:%g %a %n' /path/to/data
namei -l /path/to/data/config.json
getfacl /path/to/data/config.json
~~~

`namei`/`getfacl` may not be installed; never add packages to production images just to run these checks. The platform team can collect output from an approved debug environment. Avoid printing secret contents when inspecting metadata.

### 4.2. Supplementary Groups and ACLs

A process has a primary GID and optionally **supplementary groups**. If a volume belongs to a group granting read/write, an app can access it via group membership without changing the overall owner.

POSIX ACLs allow granting permissions to a specific UID/GID. For example, on a user-owned lab directory:

~~~bash
setfacl -m u:241072:rx /path/to/lab-data
setfacl -m u:241072:r-- /path/to/lab-data/note.txt
getfacl /path/to/lab-data/note.txt
~~~

UID `241072` comes from the **hypothetical mapping** earlier and **does not** match every rootless runtime. Effective ACLs also depend on the ACL mask, filesystem, mounts, and other policies. Always compute the real host ID from the actual mapping before granting permissions.

Never apply ACLs to files owned by another user, alter production data permissions on your own, or grant ACLs to a subordinate ID range without an inventory ensuring that range will not be reassigned to another principal.

### 4.3. Special Modes

- **`setgid` on directories:** helps new entries inherit the directory's GID, useful for group collaboration, yet still requires matching GID mapping and actual permissions.
- **Sticky bit:** commonly seen on shared directories like `/tmp`; governs deleting/renaming entries, not whether users can read each other's files.
- **`umask`:** affects default permissions of newly created files/directories; does not change owners or add permissions past ACLs/mounts.
- **`setuid`/`setgid` executables:** change effective identity on execution per kernel rules; not a tool for fixing volume errors. Under rootless and `no-new-privileges`, semantics face tight restrictions.

Do not assume a process holding `CAP_CHOWN` inside a user namespace can change ownership to any host UID. Capabilities are evaluated within the proper user namespace, and the target ID must be validly mapped.

## 5. Data Types and Storage Behavior in Rootless Mode

| Storage Type | Characteristics | Lifecycle and Permissions | Security Notes |
|---|---|---|---|
| **Image layers** | Image contents nearly immutable at runtime, usually via overlay/snapshotter | Rootless storage handles mapping/xattrs/driver | Never embed secrets or writable data in images |
| **Writable container layer** | Container-created modifications on rootfs | Usually lost when container is deleted; not reliable persistent storage | Never store critical databases here |
| **Bind mount** | Host path exposed into container | Host owner/mode/ACL/LSM remain decisive | Easily exposes host files if mounted too broadly |
| **Named volume** | Runtime-managed storage independent of container | Data can outlive container deletion; ownership depends on engine/mapping | Needs backup/retention; not automatically encrypted |
| **tmpfs** | Temporary in-memory/mount-managed files | Non-persistent; governed by memory/quota policies | Good for scratch/secrets under proper conditions |
| **Kubernetes `emptyDir`** | Volume tied to Pod lifecycle | Survives container restarts, lost when Pod is deleted | Needs `sizeLimit`/resource governance; not a PVC |
| **Kubernetes PVC/CSI** | Cluster/driver-provisioned storage | Depends on `StorageClass`, access mode, driver, and policy | `fsGroup`/userns/SELinux/idmap are not always equivalent |
| **NFS/SMB/remote storage** | Permissions also enforced by server/credentials | Numeric UID/GID mapping or backend identity may mismatch | May enforce `root_squash`, ACLs, and semantics differing from local filesystems |

Do not apply one permission recipe across all volume types. Rootless Docker named volumes, NFS exports, and Kubernetes Secret projections behave completely differently.

## 6. Rootless Bind Mounts: Understanding `Permission denied` Accurately

### 6.1. UID/GID Mapping Example

Suppose:

~~~text
Host: user alice = 1000:1000
Container UID 0     -> host UID 1000
Container UID 10001 -> host UID 241072
Host directory: owner 1000:1000, mode 0700
Host file:      owner 1000:1000, mode 0600
Mount: readonly
~~~

When bind-mounting the directory to `/data`:

- Container process UID 0 maps to host UID 1000: per DAC it holds owner rights to read the `0600` file, provided mount/LSM layers do not block it.
- Container process UID 10001 maps to host UID 241072: lacks traverse rights on UID 1000's `0700` directory and cannot read the `0600` file.
- If mounted **read-only**, even a process with owner rights on the host cannot write through that mount.
- If SELinux/AppArmor denies reads, correct UID/GID mapping alone is insufficient.

From the host's view, no "container root became host root" event occurs. Processes access files strictly under their mapped identity and granted permissions.

### 6.2. Read-Only Bind Mounts Curb Writes, Not Reads

Docker example:

~~~bash
docker run --rm --network none \
  --mount "type=bind,src=$LAB_DIR,dst=/data,readonly" \
  --cap-drop ALL --security-opt no-new-privileges \
  alpine:3.20 sh -c 'id; ls -ln /data; cat /data/note.txt'
~~~

Use this only when `LAB_DIR` was created in an **isolated lab**; never mount arbitrary paths from untrusted inputs. Depending on image/runtime, the file may be readable or denied per the mapping described.

A read-only mount blocks writes to the backing directory through that mount per system semantics, yet the process **can still read and exfiltrate data** if networking is allowed. Protecting secrets requires minimizing mounts, restricting read rights, and controlling egress — not merely adding `readonly`.

### 6.3. Avoid Mounting Entire Home Directories

A command bind-mounting all of `$HOME` into an untrusted container can accidentally expose:

- SSH keys or credential helpers.
- Kubernetes kubeconfigs, cloud credentials, and API tokens.
- Source code, database connection configs, caches holding secrets.
- Runtime sockets or sensitive config files.

The rule is to mount **strictly the business directory or file**, read-only whenever possible; keep secrets separate rather than treating rootless as a substitute for data minimization.

## 7. Least Privilege: Choosing the Right Solution

When a non-root app cannot write to a bind mount, prefer options in order:

1. **Confirm writes are needed:** send logs to stdout/stderr, caches to `tmpfs`, or use a dedicated scratch volume.
2. **Assign an app-specific directory:** workload data should not live inside an operator's home/credential directory.
3. **Use proper UID/GID and group memberships:** compute real host IDs and grant suitable ownership/group/ACLs on authorized paths.
4. **Use runtime-managed volumes:** when direct host access is unnecessary or data is independent of a workspace.
5. **Use mount ID mapping if supported:** present compatible ownership without bulk `chown`.
6. **Check LSMs and storage backends:** apply valid SELinux labels/AppArmor policies or CSI ownership.
7. **Re-evaluate architecture:** if two untrusted workloads must write to the same data area, separate via APIs/object storage rather than sharing raw filesystems.

Approaches to avoid:

- `chmod -R 777` on important directories.
- `chown -R` on shared data without verifying ranges/mounts.
- Running a rootful daemon or `--privileged` container to work around file permission errors.
- Disabling SELinux/AppArmor on the node.
- Letting application containers control the rootless Docker/Podman socket.
- Enabling writable `hostPath`s holding unneeded config files or runtime state.

### 7.1. Permission Analysis Decision Table

| Objective | Preferred Solution | When Is Extra Review Needed? |
|---|---|---|
| Read static config file | Bind-mount exact file, `readonly`, appropriate owner/group | If file holds credentials or multiple tenants |
| Write logs | stdout/stderr and centralized logging | If legacy app writes only to files, use scratch volume + quota |
| Store long-lived database | Named volume/PVC with backup, quota, and encryption policy | Across host migrations or network filesystems |
| Short-lived cache | `tmpfs`/`emptyDir` or named volume per requirements | If data is sensitive or memory-heavy |
| Share data across multiple host users | API, object storage, or centrally managed ACLs/groups | If subordinate ranges differ or untrusted tenants exist |
| Provide secrets to app | Secret manager/volume with narrow permissions and clear lifecycle | If mounted files risk exposure via logs/backups |

## 8. Named Volumes: Convenient, Yet Not a Cure-All for Permissions

Named volumes are engine-managed and usually have lifecycles independent of individual containers. Under a rootless runtime, volume data sits within the storage area of the engine's user or configured plugin, which does not automatically mean every file carries the exact UID/GID the app expects.

### 8.1. Checking with Docker

~~~bash
docker volume create rootless-data-demo
docker volume inspect rootless-data-demo
docker run --rm --network none --cap-drop ALL \
  --mount type=volume,source=rootless-data-demo,target=/data \
  alpine:3.20 sh -c 'id; ls -ldn /data; touch /data/probe.txt; ls -ln /data'
~~~

This creates dummy data in a **new lab volume**. Write success depends on the volume driver, initial ownership, user namespace, and policies. If it fails, **do not immediately resort to `sudo`/chmod 777**; log the error and analyze the mapping/owner.

A container running as UID 0 inside a rootless user namespace often behaves differently from one explicitly running as non-root UID 10001. If the volume root directory belongs to container UID 0 with modes denying group/other writes, process UID 10001 may fail to create files.

### 8.2. Preparing Volumes for Non-Root Processes

Suitable administrative options include:

- Creating the app directory inside the image with proper owner/mode; remember that mounting a volume can **obscure** the image directory's ownership.
- A controlled init step preparing a dedicated directory with restricted permissions scoped solely to the authorized volume.
- Using appropriate ACLs/groups and mappings on the backing filesystem.
- Using supported drivers/idmapped mounts instead of recursive owner changes.

Avoid introducing a `privileged` init container or host root across the deployment pipeline just to adjust one directory.

### 8.3. Lifecycle and Remaining Data

Deleting a container **does not automatically delete named volumes**. Separate:

1. Container lifecycle.
2. Volume lifecycle.
3. Retention/backup lifecycle.
4. Data scheduled for policy-driven destruction.

Deleting a volume destroys its data. `docker volume rm` should run only on a verified lab volume name after confirming no needed data remains. Never run `docker volume prune` in environments holding important data as a "quick cleanup" during ownership debugging.

## 9. Rootless Podman: `keep-id`, `:U`, and SELinux `:Z/:z`

Podman provides options to help address ownership issues with bind mounts. Do not treat these options as aliases for the same mechanism.

### 9.1. `userns=keep-id`

On supported versions and configurations, `--userns=keep-id` adjusts the mapping to preserve the host user's identity in a manner fitting Podman's model. This is useful in developer workflows where containers write workspace files that the host user continues to manage.

~~~bash
# Observe on a configured rootless Podman system:
podman unshare cat /proc/self/uid_map
podman unshare cat /proc/self/gid_map

# Test on a read-only lab volume for observation, without changing host owners:
podman run --rm --network none --userns=keep-id \
  --mount "type=bind,src=$LAB_DIR,dst=/data,readonly" \
  docker.io/library/alpine:3.20 \
  sh -c 'id; cat /proc/self/uid_map; ls -ln /data'
~~~

`keep-id` scope and semantics depend on Podman version and runtime configuration; never claim every container maps the entire range 1:1. **Always read the actual mapping** and test permissions. Docker does not necessarily support the same syntax.

### 9.2. The `:U` Option Can Modify Real Data

On supporting Podman versions, the `:U` volume suffix can automatically **recursively `chown`** the source volume to match the container's UID/GID. This is not merely a virtual owner view: it alters real ownership of many inodes and can take significant time on large directories.

Consider `:U` only after you have:

- Clearly inventoried the source path and all files within it.
- Backed up data and confirmed authority to `chown` within that scope.
- Verified no other workload relies on different ownership there.
- Measured I/O cost and effects on backups, ACLs, SELinux, and rollback.

**Never try `:U` on `$HOME`, shared workspaces, production NFS, or directories not exclusively owned by your lab.**

### 9.3. The `:z` and `:Z` Options Related to SELinux

On SELinux-enabled systems, Podman commonly supports:

- `:z`: relabels source content so it can be **shared** across containers per the appropriate SELinux model.
- `:Z`: relabels for **private use** by the container as managed by the runtime.

These options govern **SELinux labeling**; they do not automatically fix UID/GID, ACL, or read-only flags. Relabeling modifies security metadata on the backing host path, can break other applications, and may be unsupported on some filesystems.

Never apply `:z/:Z` to system directories or sensitive data without review. In labs, test only on self-created temporary directories after verifying SELinux status.

### 9.4. Multi-Mechanism Interactions

A single file can:

1. Carry host owner UID 241072.
2. Map to container UID 10001.
3. Have a POSIX ACL granting read-only access to another group.
4. Be denied write access by SELinux due to a mismatched label.
5. Reside on a `readonly` mount.

Fixing UID/GID mapping solves only step (2); it does not remove restrictions from (3)–(5). Investigations must inspect every layer.

## 10. Idmapped Mounts: Changing the Ownership View

An **idmapped mount** applies a UID/GID mapping **scoped to a mount**, decoupled from altering physical ownership of all data on the backing filesystem. Where supported by kernel, filesystem, and container runtime, this lets non-root containers access volumes with different owners without running costly `chown -R`.

Conceptual example:

~~~text
Backing filesystem:
  file owner UID 1000, GID 1000

Container process:
  UID 10001, GID 10001

Mount idmapping (assuming supported and properly configured):
  file is viewed and evaluated per the mount's ID mapping

Does not alter physical ownership of every inode via recursive chown.
~~~

Key conditions:

- Kernel, filesystem, and container runtime must support the specific idmapped mount type.
- Not every bind mount, overlay, NFS, CSI, or remote filesystem shares identical support.
- Mount creation privileges, owning user namespace, and LSM policies are still checked.
- An idmapped mount **does not give a process host privileges**.
- `stat` output can differ across host, original mount, and idmapped mount; specify the observation perspective in reports.

When a runtime advertises `idmap` support, read docs for the **exact version** and test results; never guess option syntax across Docker, Podman, and Kubernetes.

## 11. Rootless with Remote Storage: NFS, SMB, CSI, and Distributed Data

### 11.1. NFS and Numeric ID Permissions

NFS can rely on numeric UID/GIDs or protocol/version-specific identities, and servers can enforce ACLs, `root_squash`, and independent policies. A rootless container has no right to demand the server authorize an unpermitted host UID merely because the in-container process is UID 0.

Typical issues:

- Host A allocates a different subordinate range from Host B; the same container UID 10001 maps to two different host UIDs.
- A file created by a container on Host A is mounted on Host B, yet the app receives `Permission denied`.
- NFS export `root_squash` or server ACLs reject owner/`chown` operations.
- Metadata caching or distributed consistency makes checks behave differently from local filesystems.

Never solve NFS issues by making exports world-writable. Identify the identity seen by the server, design consistent mappings/ACLs, and test against the same storage type in staging.

### 11.2. SMB/CIFS and Mount Credentials

With SMB, permissions may be governed by the server-authenticated account, mount options, and backend ACLs; UID/GIDs presented to the Linux client may not reflect the server's full permission model. `stat` inside a container is insufficient to conclude the SMB account can write.

Verify: who performed the mount, which credentials are used, whether the share allows writes, what server-side ACLs apply, and whether credentials risk exposure in mount configs or logs.

### 11.3. Kubernetes CSI/PVC

A PVC can be backed by custom CSI drivers carrying their own mount/ownership logic. For Pod user namespaces or rootless-style workloads, verify which mapping modes, volume types, and `fsGroup`/SELinux behaviors the driver supports.

Not all CSI drivers support idmapped mounts, nor can every storage volume move between nodes having different subordinate ranges while keeping permissions intact. Persistent data design is an infrastructure decision, not just a `securityContext` manifest field.

## 12. Kubernetes: `runAsUser`, `fsGroup`, and User Namespaces

### 12.1. Three Identity Layers in Kubernetes

1. **Image metadata:** `USER` in Dockerfile/OCI image, overridable.
2. **Pod/container `securityContext`:** `runAsUser`, `runAsGroup`, `fsGroup`, `supplementalGroups`, and `runAsNonRoot`.
3. **Kubelet/runtime/host:** user namespace mapping, mount idmapping, CSI driver, and host filesystem.

A Pod running `runAsUser: 10001` **does not mean** that UID maps to a subordinate UID on the host. Without Pod user namespaces, UID 10001 may be numeric UID 10001 directly on the host. Do not call every non-root Pod a "rootless Pod".

### 12.2. What `fsGroup` Helps With — and What It Does Not

Example security context snippet:

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
  fsGroup: 2000
  fsGroupChangePolicy: OnRootMismatch
~~~

Depending on volume type and driver, kubelet or the CSI driver can grant/adjust group ownership/permissions at mount time. `fsGroupChangePolicy: OnRootMismatch` can avoid repeated recursive checks/changes on kubelet-managed volumes, yet **does not behave uniformly across all volume types or CSI drivers**, and is not a rootless-mapping mechanism.

Points to remember:

- `fsGroup` sets a filesystem group; it does not replace `runAsUser` or user namespaces.
- Does not guarantee automatic `chown` on all remote volumes.
- Recursive `chown` on large volumes can slow startup if triggered.
- Inspect `CSIDriver.spec.fsGroupPolicy`/driver capabilities and cluster version.
- SELinux labeling, access modes, ACLs, and server permissions remain independent layers.
- Setting `fsGroup` on a secret volume does not keep secrets hidden from other containers in the same Pod.

### 12.3. Pod User Namespaces and `hostUsers`

On Kubernetes versions/platforms supporting Pod user namespaces, `spec.hostUsers: false` requests that the Pod not use the host user namespace. Support depends on kernel, CRI/runtime, kubelet config, storage, and admission policies.

~~~yaml
# Snippet ONLY for clusters verified to support it:
spec:
  hostUsers: false
~~~

**Never add this field to production manifests** without knowing whether the cluster accepts it, storage supports it, and the runtime handles UID/GID mappings cleanly. Pod user namespaces also do not prove kubelet/container runtime daemons run rootless.

### 12.4. Non-Root Pod Sample with Writable Scratch Volume

The example below **requires no `hostPath` and does not claim Pod user namespaces**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: volume-permission-demo
  namespace: rootless-volume-lab
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 2000
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: alpine:3.20
      command: ["/bin/sh", "-c"]
      args:
        - 'id; stat -c "%u:%g %a %n" /data; echo lab-only > /data/check.txt; cat /data/check.txt; sleep 45'
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "20m"
          memory: "16Mi"
          ephemeral-storage: "8Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
          ephemeral-storage: "64Mi"
      volumeMounts:
        - name: scratch
          mountPath: /data
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 32Mi
~~~

On supporting Linux clusters with standard config, `emptyDir` can be prepared so the process uses suitable group permissions. If the lab reports `Permission denied`, check actual groups/mounts/LSM; do not assume all clusters act identically.

`alpine:3.20` is illustrative; in official environments, use approved artifacts pinned by digest rather than relying on mutable tags to satisfy supply-chain policies.

### 12.5. Sharing Between Containers in the Same Pod

Multiple containers in one Pod can mount the same volume while **not necessarily sharing identical UID/GIDs**. One sidecar succeeding at writes does not prove the main container can read them. Shared designs need:

- Clear file/group ownership and tested modes/ACLs.
- Never using a single volume to pass secrets across components at different trust levels.
- Considering read-only mounts for consumers and writable mounts solely for producers where workflows allow.
- Defenses against predictable filenames, safe symlink/rename handling per APIs.
- Quotas, crash-consistency handling, and deletion controls.

## 13. SELinux, AppArmor, and Mount Flags in Rootless Mode

`Permission denied` does not always stem from UID/GID mapping:

| Mechanism | Example Behavior | Where to Verify |
|---|---|---|
| POSIX DAC | UID/GID lacks owner/group match and mode is insufficient | `id`, `stat`, `namei` |
| POSIX ACL | ACL or ACL mask restricts access | `getfacl` |
| SELinux | Label/type or MCS denies process access to path | AVC audit logs, `ls -Z`, security context |
| AppArmor | Profile denies access to path or operation | AppArmor audit/denials, profile attachment |
| Read-only mount | Writes blocked despite owner permissions | `findmnt`, `/proc/self/mountinfo` |
| `noexec` | Cannot execute binaries directly from mount | Mount options, exec errors |
| Quota/inodes | Cannot create more files because quota/disk/inodes full | `df -h`, `df -i`, storage metrics |
| NFS/SMB/CSI | Backend applies independent ACLs/credentials/idmapping | Driver/server audits and mount details |

If SELinux labels need updating, follow runtime/platform team mechanisms strictly on valid directories. Never disable SELinux node-wide to fix one mount. With Podman `:z/:Z`, avoid relabeling host home/system directories and check whether the volume is shared.

### 13.1. Read-Only Does Not Equal Immutable Data

A read-only bind mount restricts operations only through that mount. If the same data is accessible via another writable mount, external processes can still alter it. Applications need integrity verification on configs/artifacts if stronger immutability is required.

### 13.2. Watch for Symlinks and Path Traversal

Never accept bind-mount paths from user input without validation. Symlinks or path swaps during mount creation can pull unintended data into the container. Organizations should enforce host-path allowlists, workload-creator permissions, admission policies, and runtime controls.

## 14. Secrets, Credentials, and Sensitive Data

A proper rootless strategy must also constrain **access to intentionally provisioned data**:

- Never embed secrets in image layers or Dockerfiles; scan images and track SBOM/provenance per policy.
- Use secret managers or approved secret-delivery mechanisms with least privilege and rotation.
- When mounting file-based secrets, verify UID/GID, mode, SELinux, read-only mounts, and whether co-located containers in the Pod can read them.
- Disable auto-mounting service-account tokens when the workload does not call the Kubernetes API: `automountServiceAccountToken: false`.
- Where tokens exist, constrain RBAC, audience, and lifetime; assess log/backup exposure risks.
- Never bind-mount `~/.ssh`, kubeconfigs, cloud credentials, or runtime sockets into untrusted images/apps.
- Avoid world-readable files for "easier sharing"; prefer scoped groups/ACLs or authenticated APIs.
- Encrypt data at rest/in transit per storage type and requirements, managing keys independently.

**Rootless does not alter the sensitivity of secrets the app is already permitted to read.** Under app RCE, an attacker can read any secret file accessible to the process despite lacking host root.

## 15. Storing Stateful Data: Consistency, Backups, and Migration

### 15.1. Container Data Is More Than a Directory

For databases, message brokers, or stateful services, also verify:

- Application-consistent backups/restores, not merely copying live files.
- Filesystem/backend-supported snapshots; verify transaction/crash consistency.
- Encryption keys and secret dependencies backed up/restored with proper lifecycles.
- Preserving owner/mode/ACL/xattrs where required by format/backend.
- Compatibility of app schema versions and image digests with stored data.
- Quotas/disk pressure, mount options, `fsync` semantics, and storage durability.

A backup holding exact file bytes yet restored with wrong UID/GID owners can render the service **unable to start**. Conversely, restoring with overly wide permissions can leak data.

### 15.2. Subordinate Ranges Changing Across Host Migrations

Suppose:

~~~text
Host A: container UID 10001 -> host UID 241072
Host B: container UID 10001 -> host UID 365536

Backup volume from Host A contains files owned by UID 241072.
~~~

Restoring raw numeric metadata onto Host B without corresponding idmapping/translation can prevent container UID 10001 on Host B from owning the old files. **Do not assume UID 365536 on a real host** without reading Host B's actual mapping; this is only an example.

Migration workflow:

1. Inventory `subuid`/`subgid` ranges and real mappings of the source process.
2. List owner/group/ACL/xattrs of data to migrate, separating out-of-volume files.
3. Choose strategy: keep mappings uniform across hosts, use idmapped mounts, or perform controlled ownership translation.
4. Back up data and test restore in staging with the target engine/storage.
5. Verify read/write access for valid users and **verify denial** for unauthorized users.
6. Update inventory, data policies, and rollback plans.
7. Cut over to production only after verifying application consistency and security boundaries.

Avoid running `chown -R` across shared volumes without knowing every consumer; it can trigger downtime, touch massive numbers of inodes, break ACL policies, or lock out other workloads.

### 15.3. Decommissioning a Rootless Account

When removing a host user or rootless runtime:

- Stop or migrate containers/daemons per procedure.
- Inventory remaining named volumes, bind mounts, image storage, and data directories.
- Identify files carrying the old user's subordinate IDs.
- Decide to retain, transfer, delete, or archive data per policy.
- Revoke sockets, runtime credentials, and host user access.
- Never reassign the subordinate range to another principal before handling old files; otherwise the new owner could inherit access to uncleaned data.

## 16. Multi-Tenancy and Data Sharing Between Applications

Suppose a host has two rootless users `alice` and `bob`:

~~~text
alice host UID 1000; subuid 231072:65536
bob   host UID 1001; subuid 296608:65536
~~~

If each runs a separate engine, their container UID 10001 maps to different host IDs per allocated ranges. This helps keep two apps from sharing file ownership, **yet does not provide complete isolation by itself**:

- World-readable files remain readable if mounts and LSMs allow.
- Shared directories with overly broad groups/ACLs can collapse the boundary.
- A service able to access another user's runtime socket can act with that user's rights.
- Networking, kernel, device access, resource quotas, and credentials still need controls.

### 16.1. When Should APIs Replace Shared Writable Filesystems?

When components at different trust levels need to write to shared data, prefer:

- APIs with clear authentication, authorization, and auditing.
- Object storage with scoped bucket/prefix policies.
- Message queues or databases with separated privilege accounts.

Sharing raw writable directories can introduce symlink, race-condition, file-overwrite, and quota-exhaustion risks.

### 16.2. Quotas and DoS

Each volume should carry an appropriate space/inode/I/O budget. A rootless app needs no host root privileges to **fill any disk/quota it is allowed to write**. When multiple apps share one filesystem, one tenant creating countless files can disrupt another.

Designs should include volume quotas where supported by the backend, disk space/inode monitoring, `ephemeral-storage` limits, log rotation, backups, and controlled cleanup policies.

## 17. Practice A — Observing Bind Mount Permissions on Rootless Docker

This exercise is **strictly** for a Linux lab or dev environment where you are authorized to run **Rootless** Docker. If your Docker context points to a rootful daemon, **do not run** this experiment against personal host files and never use `sudo` to force it.

### 17.1. Checking Prerequisites

~~~bash
id
grep "^$(id -un):" /etc/subuid
grep "^$(id -un):" /etc/subgid
docker context ls
docker info --format '{{json .SecurityOptions}}'
~~~

Confirm the daemon in use is genuinely rootless, not merely a CLI callable without `sudo`. Users in the `docker` group can drive a **rootful daemon**, which is not rootless.

### 17.2. Creating a Dedicated Dummy Directory

~~~bash
LAB_DIR="$(mktemp -d)"
chmod 700 "$LAB_DIR"
printf 'rootless-volume-lab-only\n' > "$LAB_DIR/note.txt"
chmod 600 "$LAB_DIR/note.txt"
stat -c '%u:%g %a %n' "$LAB_DIR" "$LAB_DIR/note.txt"
~~~

Never set `LAB_DIR` to `$HOME`, never use directories holding secrets, and never alter ownership or labels of other data.

### 17.3. Running a Container with a Read-Only Mount

~~~bash
docker run --rm --network none --cap-drop ALL \
  --security-opt no-new-privileges --read-only \
  --mount "type=bind,src=$LAB_DIR,dst=/work,readonly" \
  alpine:3.20 \
  sh -c 'id; cat /proc/self/uid_map; cat /proc/self/gid_map; ls -ln /work; cat /work/note.txt'
~~~

Record the mapping, process UID/GID, and whether `cat` succeeds or fails. When container UID 0 maps to the file-owning host user's UID, reads commonly succeed unless blocked by LSM/mount/backend.

### 17.4. Testing with a Non-Root UID

~~~bash
docker run --rm --network none --cap-drop ALL \
  --security-opt no-new-privileges --read-only \
  --user 10001:10001 \
  --mount "type=bind,src=$LAB_DIR,dst=/work,readonly" \
  alpine:3.20 \
  sh -c 'id; cat /proc/self/uid_map; ls -ln /work; cat /work/note.txt'
~~~

With the `0700` directory and `0600` file above, a non-root container user mapped to a subordinate UID distinct from the host owner will usually **fail to read**. That is a useful outcome: mapping and DAC are enforcing policy. If it succeeds, record likely causes such as a different mapping mode, extra ACLs, or mount idmapping; never alter results to match the guide.

### 17.5. Safe Cleanup

After verifying the variable still points to the lab directory just created:

~~~bash
printf 'Lab directory: %s\n' "$LAB_DIR"
ls -la "$LAB_DIR"
# Only then remove the two exact lab objects:
rm -f -- "$LAB_DIR/note.txt"
rmdir -- "$LAB_DIR"
~~~

If `LAB_DIR` is unset, altered, or points elsewhere, **do not run the delete commands**. The lab requires no edits to UID/GID ranges, kernel configs, SELinux, or host permissions outside this temp directory.

## 18. Practice B — Minimal ACL for a Mapped UID

This lab uses a dedicated freshly created directory like the previous section and runs **only when** your Linux environment supports POSIX ACLs and you have verified the rootless runtime's mapping. Never run against real data.

### 18.1. Determining the Exact Host UID

Hypothetical `uid_map` output example:

~~~text
0 1000 1
1 231072 65536
~~~

This yields container UID 10001 → host UID **241072**. This number is an **example**; if your lab has a different mapping, recompute from actual output. If unverified, **do not run the ACL grant step**.

### 18.2. Creating Another Directory for Permission Testing

~~~bash
ACL_LAB="$(mktemp -d)"
chmod 700 "$ACL_LAB"
printf 'non-sensitive lab document\n' > "$ACL_LAB/note.txt"
chmod 600 "$ACL_LAB/note.txt"
~~~

Assuming real host UID is 241072 and you own the directory:

~~~bash
# ONLY after verifying UID 241072 is computed accurately for your current lab:
setfacl -m u:241072:--x "$ACL_LAB"
setfacl -m u:241072:r-- "$ACL_LAB/note.txt"
getfacl "$ACL_LAB"
getfacl "$ACL_LAB/note.txt"
~~~

`--x` on the directory permits traverse/search without listing all entries; `r--` on the file grants read access to that specific file. ACL mask and LSM may still restrict effective access.

### 18.3. Testing Actual Permissions

~~~bash
docker run --rm --network none --cap-drop ALL \
  --user 10001:10001 \
  --mount "type=bind,src=$ACL_LAB,dst=/data,readonly" \
  alpine:3.20 \
  sh -c 'id; cat /proc/self/uid_map; cat /data/note.txt'
~~~

If ACLs and mapping apply as assumed, the command reads that single lab file. If not, inspect owner/mapping, parent directory traversal rights, SELinux/AppArmor, and the ACL mask.

Do not generalize this lab into a rule to "always grant ACLs to subordinate UID 241072". Whenever ranges are reallocated or containers change mappings, ACLs must be revisited. In production, prefer centralized ownership provisioning or supported idmapped mounts over ad-hoc per-user ACLs.

### 18.4. Cleanup and Verification

~~~bash
printf 'ACL lab directory: %s\n' "$ACL_LAB"
ls -la "$ACL_LAB"
# Delete ONLY after verifying this is the temp directory holding solely lab data:
rm -f -- "$ACL_LAB/note.txt"
rmdir -- "$ACL_LAB"
~~~

Deleting the lab file and directory also removes ACLs tied to those inodes. Never run `setfacl -b -R` on a real host to "reset", as it can strip valid ACLs from other apps.

## 19. Practice C — Verifying Named Volume Lifecycle

Perform on a verified rootless engine with a **dedicated** volume name not colliding with any volume holding real data.

### 19.1. Creating and Writing Dummy Data

~~~bash
docker volume create rootless-volume-lab-006
docker volume inspect rootless-volume-lab-006

docker run --rm --network none --cap-drop ALL \
  --mount type=volume,source=rootless-volume-lab-006,target=/data \
  alpine:3.20 \
  sh -c 'id; ls -ldn /data; printf "volume-persistent-lab\n" > /data/check.txt; cat /data/check.txt'
~~~

If writes are denied, that is useful lab evidence; **never switch the runtime to privileged**. Inspect owner/volume driver/mapping before continuing.

### 19.2. Reading Back from Another Container

~~~bash
docker run --rm --network none --cap-drop ALL \
  --mount type=volume,source=rootless-volume-lab-006,target=/data,readonly \
  alpine:3.20 \
  sh -c 'id; ls -ln /data; cat /data/check.txt'
~~~

If the data persists, that proves the named volume **was not deleted alongside the container** in this environment. It does not prove the volume has backups or disk-failure resilience.

### 19.3. Cleaning Up the Exact Lab Volume

~~~bash
docker volume inspect rootless-volume-lab-006
# Only once confirmed this is the lab volume and data is no longer needed:
docker volume rm rootless-volume-lab-006
~~~

Removing a volume destroys its contents. Never substitute `docker volume prune`; it can impact volumes outside the lab scope.

## 20. Practice D — Kubernetes `emptyDir` and Group Permissions

This lab uses an **authorized managed** Kubernetes cluster, creates no `hostPath`, and does not require Pod user namespace support. It illustrates volume ownership for a **non-root Pod**, a related problem that is **not identical to a rootless engine**.

### 20.1. Preparing a Dedicated Namespace

Save the manifest from section 12.4 to `volume-permission-demo.yaml` on a **lab machine**, only after confirming a dedicated namespace was created for this purpose:

~~~bash
kubectl create namespace rootless-volume-lab
kubectl apply -f volume-permission-demo.yaml
kubectl -n rootless-volume-lab get pod volume-permission-demo -o wide
kubectl -n rootless-volume-lab logs volume-permission-demo
kubectl -n rootless-volume-lab describe pod volume-permission-demo
~~~

The Pod runs a short task with `restartPolicy: Never`; inspect logs while the object exists. Verify `id`, `/data` owner/group/mode, and creation of `check.txt`. If it fails, inspect Pod Events, volume mounts, `fsGroup`, storage, and LSM.

Do not add `hostUsers: false` blindly: that is a separate test requiring cluster support for user namespaces and compatible storage.

### 20.2. Cleaning Up the Kubernetes Lab

~~~bash
kubectl -n rootless-volume-lab delete pod volume-permission-demo
# Delete the namespace ONLY if you created it yourself and confirmed no other workloads run inside:
kubectl delete namespace rootless-volume-lab
~~~

Never delete a shared namespace. `emptyDir` is destroyed with the Pod's lifecycle; never use this pattern for data that must survive Pod deletion.

## 21. Data Write Failure Decision Tree

~~~mermaid
flowchart TD
    A["App cannot read/write volume"] --> B{"Specific error message?"}
    B -->|"Read-only filesystem"| RO["Check mount ro/rw and readOnly rootfs"]
    B -->|"No space left on device"| Q["Disk/quota/inode/ephemeral storage"]
    B -->|"Permission denied / EPERM"| C["id + uid_map/gid_map"]
    C --> D["stat/namei/ACL of backing path"]
    D --> E{"Are DAC/ACLs sufficient?"}
    E -->|"Not yet"| F["Scoped owner/group/ACL or idmapped mount"]
    E -->|"Yes"| G["Check SELinux/AppArmor, mount flags, backend"]
    RO --> H["Fix mount policy per valid requirement"]
    Q --> I["Controlled quota/cleanup/storage capacity"]
    F --> T["Negative/positive tests + document"]
    G --> T
    H --> T
    I --> T
~~~

### 21.1. Evidence Collection Sequence

1. Identify the workload's **container ID, image digest, host user, namespace, and volume mounts**.
2. Capture `id` and `uid_map`/`gid_map` of the **exact failing process**.
3. Compare owner/group/mode of the file and **all parent directories** from the host view, not solely `ls -l` inside the container.
4. Check ACL mask, supplementary groups, mount flags, and SELinux/AppArmor audits if present.
5. Check quotas, storage backend, CSI/NFS/SMB permissions, and inodes.
6. Fix the **exact failing layer** with the smallest change; avoid elevating the whole container to rootful/privileged.
7. Test valid operations, verify unauthorized users remain denied, and save results.

### 21.2. Common Error Table

| Symptom | Common Causes | Checks | Remediation |
|---|---|---|---|
| Rootless container UID 10001 cannot read bind mount | Subordinate UID differs from host owner, directory `0700` | `uid_map`, host `stat`, directory traversal | ACL/group, volume redesign, or idmapped mount |
| Container UID 0 can read host user's files | UID 0 maps to host user's UID | `uid_map`, owner `0600`, mount | Avoid mounting unneeded credentials/home; dedicate rootless account |
| New files show large numeric owner like 241072 | Container UID maps to subordinate ID | Host `stat -c %u` and `uid_map` | Record mapping; avoid arbitrary `chown` |
| `ls` shows `nobody`/65534 | Unmapped owner or overflow ID | Host owner, namespace mapping | Design proper mapping/ID translation |
| Rootless named volume writable by UID 0, unwritable by UID 10001 | Volume root ownership mismatches process | Container `id`, `ls -ldn /data` | Initialize valid volume ownership/ACL |
| Still denied even with `:Z` | SELinux matches yet DAC is insufficient | AVC audit, mapping, mode/ACL | Fix scoped DAC; stop blindly relabeling |
| `:U` unexpectedly changed host file owners | Runtime recursively `chown`ed source | `stat`, volume path, audit | Restore from mapping/backup per plan |
| NFS on another host loses permissions | Mismatched subordinate IDs or server ACLs | NFS export, backend UID/GID | Multi-host mapping/ACL strategy, staging test |
| Kubernetes `fsGroup` did not fix PVC permissions | CSI/backend enforces custom permissions or policy skips it | Pod events, `CSIDriver`, storage logs | Use driver-supported mechanism, avoid default privileged init |
| Pod userns fails to start with volume | Missing runtime/kernel/volume support | Kubelet/CRI events, node info | Use supported storage/features or revise architecture |
| Write returns `Read-only file system` | Mount/rootfs set to `ro` | `mountinfo`, `volumeMounts` | Provide dedicated writable scratch path if needed |
| Write returns `No space left on device` | Capacity, inodes, or quota exhausted | `df -h`, `df -i`, metrics | Manage usage/quotas/retention |
| `Permission denied` despite matching owner | ACL mask, parent directory, SELinux/AppArmor, or backend | `namei`, `getfacl`, audit logs | Fix the blocking layer per requirement |

## 22. Threat Model: Data Permissions Are a Different Boundary from Kernel Privileges

### 22.1. Assets and Adversaries

Sensitive assets:

- Database files, uploaded files, output artifacts, and backups.
- SSH keys, kubeconfigs, API tokens, registry credentials.
- Rootless engine socket and runtime storage.
- Host user home, team-shared directories, subordinate UID/GID inventory.
- Kubernetes PVCs, CSI credentials, Secret mounts, image provenance.

Adversaries may possess one of the following capabilities: code execution inside a container, contributing untrusted images, controlling another tenant, mistakenly reaching the rootless socket, or exploiting loose volume permissions.

### 22.2. Scenarios and Defenses

| Scenario | Conditions | Consequence | Controls |
|---|---|---|---|
| Bind-mount home directory | Untrusted app has path to host user credentials | Readable keys/tokens leaked | Mount minimal path only, dedicated host account, egress/RBAC |
| Overly broad shared ACL | Multiple tenants share group or subordinate IDs overlap | Cross-tenant data access | Non-overlapping ID allocation, ACL reviews, separate volumes |
| Out-of-scope recursive `chown` | Init script or `:U` hits shared source | Broken ownership, downtime, data exposure | Path guardrails, backups, reviews, no blind production auto-chown |
| Writable mount holding host configs | App can write sensitive host user paths | Tool/config tampering or persistence within user rights | Host mount allowlists, read-only, LSM, FIM |
| Accidental named volume deletion | Container vs. volume lifecycle confused | Permanent data loss | Backups, retention, approval before volume deletion |
| Migrating to host with different range | Numeric IDs unmapped on target | Read/write failure or wrong access granted | Migration playbook, staging restore tests, ID inventory |
| Exposed rootless socket | Workload can send commands to engine | Spawn containers/mount data under host user rights | Never mount socket, tighten socket permissions, monitor |
| Misunderstood NFS `root_squash`/ACLs | Assuming container root holds special storage rights | App fails or operators loosen permissions unsafely | Verify server identity/policy, never world-write |
| Excessive container writes | No quotas/rotation | Disk exhaustion impacting node/tenants | Cgroups/ephemeral storage/quotas and alerting |

### 22.3. Rootless Does Not Prevent Exfiltration of Already-Permitted Data

If an application process can read a secret file on a volume, an RCE flaw in the app can leverage that access. Defense layers still require:

- Minimizing data and secrets placed inside containers.
- Restricting API/RBAC and credential lifetimes.
- Read-only and isolated volumes with proper mount policies.
- Egress controls, behavioral monitoring, and auditing.
- Scanning/SBOM, image signing/provenance, and registry policies.
- Encrypted backups and restricted read access to copies.

## 23. Operations, Monitoring, and Incident Response

### 23.1. Recommended Telemetry

| Source | Signal Fields | Question |
|---|---|---|
| Runtime metadata | Container ID, image digest, rootless status | Is the right engine and approved artifact running? |
| Process/user namespace | UID/GID, `uid_map`, `gid_map`, userns inode | What is the actual host identity? |
| Volume inventory | Source/destination, ro/rw, driver, mount options | Which data is mounted into the container? |
| Filesystem | Owner/group/mode/ACL/xattrs, disk/inode/quota | Is there unplanned drift or widened permissions? |
| LSM audit | SELinux AVC / AppArmor denials | Is a protection policy blocking behavior? |
| Kubernetes | PodSpec, PVC/CSI metadata, `fsGroup`, admission logs | Does declared policy match runtime? |
| Supply chain | Registry digest, CI build, scan/SBOM/provenance | Does the running image match an approved release? |
| Security incidents | File access anomalies, credential use, socket access | Are there signs of data exfiltration or abuse? |

Never ship raw secret file contents into telemetry just to debug ownership. Metadata, redacted file paths, numeric UID/GIDs, and audit events are usually sufficient for initial triage.

### 23.2. When Abnormally Widened Volume Permissions Are Detected

1. **Verify:** who changed owner/mode/ACL/mount, when, and was there a change ticket?
2. **Preserve evidence:** record current mapping state, ACLs, `mountinfo`, runtime config, container/image IDs, and logs.
3. **Assess scope:** which directories/volumes were exposed, which tokens resided there, and which containers could read/write?
4. **Contain:** if compromise is suspected, restrict egress and runtime actions per procedure without prematurely wiping needed forensic data.
5. **Revoke credentials:** rotate secrets potentially accessed, and inspect corresponding API/access logs.
6. **Remediate:** restore mappings/ACLs/mounts/volume policies from approved configs rather than making broad host changes.
7. **Recover:** verify backups, rebuild/redeploy trusted images, and check integrity and app behavior.
8. **Monitor:** alert on recurring permission drift; update admission/IaC tests and runbooks.

If host user or rootless daemon compromise is suspected, fixing file ownership alone is insufficient; examine the rootless socket, host credentials, processes, and data accessible to that user.

## 24. Review Scenarios and Questions

**Scenario 1.** A rootless container at UID 0 can read a host file owned by UID 1000 with mode `0600`. Did rootless fail?

**Hint:** Not necessarily. If UID 0 maps to host UID 1000 and the file is mounted, the host user's owner rights allow reading. The control to improve is mount scoping and provisioned data.

**Scenario 2.** Non-root app UID 10001 is denied writing to a bind mount owned by host user 1000 with mode `0700`. What is a proper fix?

**Hint:** Compute the real host UID from `uid_map`, inspect group/ACL and storage. Grant scoped permissions on the exact directory or use supported volumes/idmapped mounts; avoid `chmod 777`.

**Scenario 3.** A Pod uses `runAsUser: 10001` and `fsGroup: 2000`. Does that guarantee the process maps to a subordinate UID on the host?

**Hint:** No. That is the Pod's security context; user namespaces are a separate runtime/cluster mechanism. Inspect the actual mapping.

**Scenario 4.** Two different rootless users want to share an NFS volume. Why can two different subordinate UID ranges complicate permissions?

**Hint:** The same container UID may map to different numeric host IDs; the NFS server also checks identities/ACLs independently. Design sharing per backend rules rather than guessing mappings.

**Scenario 5.** A team tries Podman `:U` on a shared directory and another service loses permissions. What is the likely cause?

**Hint:** `:U` can recursively `chown` the backing directory, altering real host owners. Protect data and restore ownership from inventory/backups.

**Scenario 6.** With `:Z`, Podman still reports `Permission denied` due to wrong file owner. Should SELinux be disabled?

**Hint:** No. SELinux labels and DAC/UID mapping are two separate layers. Inspect owner/mapping, ACLs, mount options, and audits.

**Scenario 7.** The container is deleted while its named volume remains. Is that data automatically backed up and encrypted?

**Hint:** No. Persistence differs from backup, encryption, retention, and access control. Separate policies are needed for the volume lifecycle.

**Scenario 8.** Data is restored from Host A to Host B with a different subordinate range. File hashes match, yet the app fails to open database files. What should you check?

**Hint:** UID/GID ownership, ACL/xattrs, mount ID mapping, storage backend, and schema/consistency; do not run bulk `chown` without a plan.

**Scenario 9.** An app fails trying to write logs inside a read-only rootfs. Does it need `CAP_SYS_ADMIN`?

**Hint:** No. Route logs to stdout/stderr or an appropriate writable scratch volume. `CAP_SYS_ADMIN` is never an appropriate solution for this need.

**Scenario 10.** An attacker compromises a rootless Docker socket without host root. Why is that still dangerous?

**Hint:** They can manipulate the runtime and mounts with the privileges of the host user running the daemon, reaching data/credentials and consuming resources within that scope.

## 25. Pipeline and Operations Checklist

### Image Design and Process Privileges

- [ ] Select a non-root UID/GID for the process; create app paths and set reasonable owner/group.
- [ ] Keep secrets and persistent data out of image layers.
- [ ] Scan images, check SBOM/provenance, and pin digests per policy.
- [ ] Drop unneeded capabilities, enable `no-new-privileges`, seccomp/LSM, and read-only rootfs where suitable.
- [ ] Never use `privileged` or a rootful daemon just to resolve volume ownership errors.

### Mounts and Data Governance

- [ ] Inventory all bind mounts, named volumes, tmpfs, PVCs, NFS/SMB/CSI, and `hostPath`s.
- [ ] Read UID/GID mappings and determine the real process's host identity.
- [ ] Verify owner/group/mode, ACLs, supplementary groups, and parent directory traversal rights.
- [ ] Distinguish DAC/ACL failures from SELinux/AppArmor, ro/rw mounts, and quotas.
- [ ] Mount strictly needed data; prefer read-only for consumers where feasible.
- [ ] Avoid unnecessarily mounting credentials/SSH keys/kubeconfigs/rootless sockets.
- [ ] Never run `chmod 777`, `chown -R`, or `:U` on shared production data without a plan.
- [ ] If using idmapped mounts/`keep-id`, verify runtime/kernel/filesystem version support.
- [ ] If using `fsGroup`/PVCs, verify CSI driver, volume type, and namespace support.
- [ ] Enforce encryption, quotas, backup/restore, and retention policies.

### Multi-Host, Operations, and Response

- [ ] Subordinate ranges have owners/inventories and no policy-violating overlaps.
- [ ] Plans exist for UID/GID range changes or rootless account decommissioning.
- [ ] Test restores on separate hosts, verifying ownership/ACL/xattrs and app behavior.
- [ ] Protect the runtime socket and container engine API access.
- [ ] Log and monitor permission drift, host mounts, volume deletion, UID/GID maps, and anomalous file access.
- [ ] Runbooks include collecting mapping/owner evidence, assessing secret exposure, and clean recovery.

## 26. References for Version Cross-Checking

1. [Linux man-pages — user_namespaces(7)](https://man7.org/linux/man-pages/man7/user_namespaces.7.html): UID/GID mapping, user namespace permissions, and capability scopes.
2. [Linux man-pages — mount_namespaces(7)](https://man7.org/linux/man-pages/man7/mount_namespaces.7.html): container mount visibility.
3. [Linux man-pages — acl(5)](https://man7.org/linux/man-pages/man5/acl.5.html): ACL permissions and interaction with permission bits.
4. [Linux man-pages — subuid(5)](https://man7.org/linux/man-pages/man5/subuid.5.html), [subgid(5)](https://man7.org/linux/man-pages/man5/subgid.5.html): subordinate ID allocation.
5. [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): conditions, setup, and limits of rootless engines.
6. [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): mounting source paths, readonly, and risks.
7. [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): lifecycle and management of named volumes.
8. [Podman Docs — podman-run](https://docs.podman.io/en/latest/markdown/podman-run.1.html): rootless, user namespaces, and volume mount options.
9. [Linux kernel documentation — Idmapped mounts](https://docs.kernel.org/filesystems/idmappings.html): ID mapping semantics in filesystems and mounts.
10. [Kubernetes Docs — User Namespaces](https://kubernetes.io/docs/concepts/workloads/pods/user-namespaces/): conditions and support for Pod user namespaces.
11. [Kubernetes Docs — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `runAsUser`, `runAsGroup`, `fsGroup`, and volume limitations.
12. [Kubernetes Docs — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/): lifecycle characteristics of `emptyDir`, secrets, and volume types.
13. [Kubernetes Docs — CSI](https://kubernetes.io/docs/concepts/storage/volumes/#csi): considerations for drivers and persistent data.

## 27. Conclusion

**Rootless reduces kernel/host privileges, yet does not automatically secure data or guarantee volume access for applications.** The kernel still enforces numeric UID/GIDs after mapping, ACLs, capabilities, mount flags, LSMs, and storage backend permissions.

Three core rules:

1. **Read the actual mapping before changing permissions.** Container UID 0 can map to the host user UID, while container UID 10001 can map to a different subordinate UID. The same host file may permit reads for one process and deny the other.
2. **Grant exact data scope without widening privileges.** Prefer isolated volumes, minimal paths, read-only mounts, proper owner/group/ACLs, or supported idmapped mounts. Never treat `chmod 777`, `privileged`, or disabling SELinux as standard fixes.
3. **Govern the full data lifecycle.** Named volumes, PVCs, backups, restores, subordinate ranges, and runtime socket permissions all require inventory, monitoring, retention policies, and recovery runbooks.

By combining **vetted images → rootless/user namespaces → least-privilege volume permissions → Kubernetes/LSM/cgroups → auditing and response**, DevSecOps teams can shrink the attack surface while preserving accurate read/write access, stability, and recoverability of application data.
