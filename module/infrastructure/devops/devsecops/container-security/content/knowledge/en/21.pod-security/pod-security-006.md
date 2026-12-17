# FsGroup, Volume Permissions, and Impact on Shared Data

> **Chapter:** Pod Protection  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Topic:** Designing, verifying, and troubleshooting Linux filesystem permissions on Kubernetes Pod volumes, focusing on `securityContext.fsGroup`, `runAsUser`, `runAsGroup`, `supplementalGroups`, `fsGroupChangePolicy`, CSI, and data shared across multiple Pods/applications.  
> **Scope:** Kubernetes Pods/PVCs/CSI/emptyDir, Linux DAC/ACLs, NFS/SMB, volume ownership, Docker bind mounts for comparison, runtime security, CI/CD policies, backup/restore, and incident response.

A Pod can run with a non-root UID and still receive `Permission denied` when writing to a PersistentVolumeClaim (PVC). Adding `fsGroup` sometimes resolves it, yet carries substantial consequences: kubelet or the CSI driver can alter data group ownership/permissions, Pod startup can slow down on millions of files, and multiple workloads sharing a group can read or modify each other's data. Crucially, **`fsGroup` is not a "grant all volume permissions" switch**: outcomes depend on volume type, CSI driver, filesystem, access mode, mount options, and existing Unix permissions.

The goal of this lesson is making decisions grounded in **existing data, who requires access, desired isolation levels, permission-conversion costs, and actual runtime mechanics**, rather than quick fixes like `chmod -R 777`, arbitrary `chown -R`, or privileged containers.

**Overarching safety principle:** All manifests, UIDs/GIDs, mount paths, and sample outputs are educational fixtures. Never apply recursive permission/ownership changes to production PVCs, NFS shares, or hosts without an owner, backup, staging tests, and a recovery plan.

## Learning Objectives

After this lesson, learners can:

1. Explain Linux UID, primary GID, supplementary groups, `rwx` bits, ownership, umask, setgid directories, ACLs, and how processes access volumes.
2. Distinguish `runAsUser`, `runAsGroup`, `supplementalGroups`, `fsGroup`, `fsGroupChangePolicy`, and `supplementalGroupsPolicy` where supported by the cluster.
3. Describe what can happen when kubelet/CSI applies `fsGroup` to supported volumes; distinguish process supplementary groups from changing file groups/permissions on disk.
4. Explain the difference between `fsGroupChangePolicy: Always` and `OnRootMismatch`, when traversal/chown causes delays, and the limitations of root-directory checks.
5. Distinguish filesystem permissions from `ReadWriteOnce`, `ReadWriteOncePod`, `ReadWriteMany`, StorageClass, `readOnly` volume mounts, and per-tenant data isolation.
6. Recognize scenarios where `fsGroup` is not applied or is handled differently by CSI drivers/remote filesystems: CSI `fsGroupPolicy`, `VOLUME_MOUNT_GROUP` delegation, NFS root-squash, SMB/CIFS, hostPath, and projected/ephemeral volumes.
7. Design multi-Pod data sharing models using governed GIDs, `setgid`, umask/default ACLs, and separate volumes/subdirectories along trust boundaries.
8. Inspect filesystem and Pod/PVC/CSI metadata **non-destructively**, without reading user data files or printing secrets.
9. Author Pod/Deployment/StatefulSet manifests, admission/CI policies, and phased permission migration plans with rollback.
10. Analyze mount failures, permission errors, slow startups, RWX data corruption, backup/restore ownership shifts, and incident response workflows.
11. Practice safe Docker/Kubernetes labs using dummy data, scratch directories, and group membership verification exercises.
12. Prepare pre-release approval checklists and post-deployment evidence with clearly stated boundaries.

## 1. Threat Model: Volume Permissions Are a Security Boundary

### 1.1. Who Can Read or Modify Data?

A path can be viewed across multiple layers:

```mermaid
flowchart TD
  P["Process in Pod: UID + primary GID + supplementary groups"]
  V["volumeMount: mount path + readOnly flag"]
  F["Filesystem: owner UID/GID + mode + ACL"]
  S["Storage backend: POSIX/NFS/SMB/CSI semantics"]
  K["Kubelet/CSI: mount + optional fsGroup handling"]
  H["Node/host privileges and storage admin"]
  P --> V --> F --> S
  K --> V
  K --> F
  H --> S
```

A process's ability to read files is normally governed by Linux discretionary access control (DAC), ACLs, and other security policies at the **filesystem where the data is mounted**. Kubernetes `securityContext` requests process identity and certain volume group behaviors; **it does not replace backend authorization mechanisms**.

### 1.2. Four Adversary/Failure Conditions

| Adversary or Error | Example | Risk If Misconfigured |
|---|---|---|
| Compromised container (RCE) | Web app exploited | Reads/modifies shared group data or out-of-scope PVCs |
| Co-located workload in same namespace/volume | Batch job and frontend sharing RWX share | Deletes/modifies each other's files; lateral movement |
| User/CI authorized to deploy Pods | Deploys Pod with another GID or volumeMount | Accesses unauthorized data if admission/Pod creation lacks bounds |
| Operational error | Restore with wrong owner, recursive chown | Outage, permission denials, data corruption |

Controls must work together: Kubernetes RBAC/admission governing **who can create Pods/mount PVCs**, Linux UID/GID/ACLs restricting file access, network/auth controlling service access, encryption-at-rest protecting raw storage, and backups enabling recovery from unwanted writes.

### 1.3. Critical Assets

- Database data directories and WAL/binlogs.
- File uploads, internal documents, per-tenant processed outputs.
- Shared caches, models, build artifacts, and configs.
- TLS private keys, database credentials, Kubernetes Secret volumes.
- Snapshots, backups, disaster recovery copies.
- Node host paths and Docker/container runtime sockets.

A single PVC can contain both non-sensitive and restricted data. Granting a shared `fsGroup` across multiple Pods does not mean those Pods share the same trust level merely because they belong to the same functional team.

### 1.4. Three Questions to Answer Before Changing Groups

1. **Who genuinely needs access?** One process, multiple containers in one Pod, multiple Pods under one owner, or multiple tenants?
2. **What permissions are needed?** Read-only, creating new files, editing existing files, deleting/renaming, locking, chowning?
3. **Where does the data live and how is it protected?** Local ext4/xfs, NFS, SMB, cloud block PVC, CSI RWX, object-store mount, shared backups?

**Conclusion:** `fsGroup` is a group-permission operational tool, **not a strong tenant-isolation mechanism**. When tenants have distinct trust boundaries, separate PVCs, directories/ACLs, or application/storage access layers and enforce admission restrictions.

## 2. Linux Foundations: UID/GID, Modes, setgid, and ACLs

### 2.1. Processes Hold Multiple Numeric Identities

Linux filesystem access depends on:

- Process real/effective UID (and other credentials depending on syscall).
- Primary/effective GID.
- List of supplementary groups.
- Owner UID, owner GID, mode bits, and filesystem ACLs on each inode.
- Mount options, LSMs (SELinux/AppArmor), and filesystem/backend behavior.

Username `app` or group `shared` inside an image is only a mapping from name to numeric UID/GID via `/etc/passwd`/`/etc/group`. Volumes typically store **numeric IDs** and do not understand group names across different images.

### 2.2. Reading `ls -l`/`stat`

Illustrative example:

```text
drwxrws---  3 10001 24000 4096 Jan 10 09:00 shared/
-rw-rw----  1 10001 24000  128 Jan 10 09:05 shared/report.csv
```

Interpretation:

- Directory `shared` is owned by UID `10001`, GID `24000`.
- Owner has `rwx`, group has `rwx`, others have none.
- The `s` in the directory's group execute position denotes the **setgid directory bit**.
- File `report.csv` grants owner/group read+write; others have no permissions.
- If a process belongs to group `24000` without being the owner, it can normally read/write the file, subject to ACL/LSM/mount flags.

On directories, `x` means **traverse/search**, `r` means listing entry names, and `w` combined with `x` generally permits creating/deleting/renaming entries. Deleting a file generally depends on permissions of the **parent directory**, not simply write permission on the file itself.

### 2.3. Basic DAC Table

| Mode | Meaning | Notes |
|---|---|---|
| `0700` | Owner-only directory access | Fits private data for one UID |
| `0750` | Owner full, group read/traverse | For read-only group access to directory |
| `0770` | Owner/group full, others none | Shared write only when group is a valid trust boundary |
| `2770` | Same as `0770` plus setgid directory | New files/subdirs typically inherit the directory's group |
| `0640` | File owner RW, group R | Read-only config/data for the group |
| `0660` | File owner/group RW | Group-collaborative data; requires coordination |
| `0777` | All UIDs RWX | Almost always overly broad for sensitive data |
| `1777` | Public-writable dir with sticky bit | Typically for temporary dirs, **not** for sharing business data |

The sticky bit on a directory restricts deleting/renaming someone else's files per owner/capability rules, yet **does not alter** file read/write permissions and does not make `/tmp` safe for sensitive secrets without additional controls.

### 2.4. Setgid Directories and New File Groups

Suppose a directory has:

```text
/srv/shared-data
owner UID=10001; group GID=24000; mode=2770
```

When a process is authorized to create files inside it, on standard POSIX filesystems, newly created files/subdirectories normally inherit GID `24000` from the directory even if the process's primary GID differs. However, **group write permissions on the new file** still depend on mode/`umask`, default ACLs, and the application.

If the app creates files with mode `0644` under umask `0022`, the group gets read-only access; having `fsGroup` **does not automatically make app-created files `0660`** in all cases.

### 2.5. Umask and File Creation Permissions

`umask` masks out mode bits during file/directory creation. For an application requesting default file mode `0666`:

| Umask | Typical File Mode | Typical Directory Mode (base 0777) |
|---|---|---|
| `0022` | `0644` | `0755` |
| `0002` | `0664` | `0775` |
| `0007` | `0660` | `0770` |
| `0077` | `0600` | `0700` |

These are basic POSIX examples excluding default ACLs, library mode overrides, NFS/SMB behavior, or mount-specific flags. **Kubernetes provides no universal Pod `umask` field** to force every process; control lives in the reviewed entrypoint/app runtime or launch environment.

### 2.6. Default ACLs and Named Groups

POSIX ACLs can grant rights to specific users/groups, and a directory's **default ACL** shapes permissions of newly created child objects. This helps when multiple applications have different primary GIDs yet need shared read/write access.

Understand that:

- The ACL **mask** can cap the effective permissions of named users/groups.
- Mount/filesystem must support ACLs, and NFS/SMB backends carry different semantics.
- `chmod` can alter the ACL mask, changing effective permissions away from ACL entries.
- Setting a default ACL on a directory may not modify pre-existing data.
- Never grant "everyone full control" ACLs just because `fsGroup` didn't solve the issue.

### 2.7. Parent Path Permissions

Even if a file has mode `0660` and group `24000`, if a parent directory has mode `0700` owned by another UID, the process cannot traverse it and gets `Permission denied`. When debugging, check **every path component**, not only the target file. Tools like `namei -l` and `stat` help inspect metadata in an authorized sandbox.

### 2.8. Linux Root/Capabilities and Security Boundaries

Root in a container may hold DAC-bypassing capabilities, making running as root to bypass permission errors an anti-pattern. Conversely, setting `runAsNonRoot` does not automatically alter PVC ownership. `CAP_CHOWN`, `CAP_DAC_OVERRIDE`, and privileged mode broaden permissions; do not escalate capabilities to "fix a volume."

The objective is a **stable, intentional** UID/GID, narrow mounts, proper group permissions, and clear separation between workloads and data owners.

## 3. Pod `securityContext` Fields and Relationship to fsGroup

### 3.1. Example Pod Defining Full Identity

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: app-with-shared-volume
  namespace: storage-lab
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    supplementalGroups:
      - 24001
    fsGroup: 24000
    fsGroupChangePolicy: OnRootMismatch
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/team/app@sha256:REPLACE_WITH_REAL_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: data
          mountPath: /var/lib/app/data
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: shared-lab-pvc
```

This is a **reference manifest**, not deployable as-is: the digest is a placeholder, the PVC is assumed pre-existing, and driver/filesystem/ownership/application compatibility is unverified. Numeric IDs are lab values—do not blindly reuse them in production.

### 3.2. Role of Each Field

| Field | Primary Effect | Does Not Mean |
|---|---|---|
| `runAsUser: 10001` | Requests the process/container run as UID 10001 | Does not auto-chown/chmod all files on the volume |
| `runAsGroup: 10001` | Process primary GID | Does not auto-assign group ownership across every PVC |
| `supplementalGroups: [24001]` | Adds supplementary groups to the process | Does not auto-change groups on disk |
| `fsGroup: 24000` | Adds a group to processes and can adjust ownership/permissions on **certain** volumes | Does not apply to every volume/driver; not an exclusive group or strong ACL |
| `fsGroupChangePolicy: OnRootMismatch` | Controls when kubelet performs ownership/permission traversal for supported volumes | Does not affect all CSI drivers or all volumes |
| `supplementalGroupsPolicy` | Controls merging supplementary groups from images in supported versions | Does not replace backend filesystem ACLs |
| `readOnlyRootFilesystem: true` | Restricts writes to the container root filesystem | Does not turn a RW PVC read-only |
| `volumeMounts[].readOnly: true` | Requests a read-only mount for that container | Does not stop writes from other containers or storage admins |

### 3.3. Two Key Aspects of `fsGroup`

**Aspect 1 — Process group membership:** When a Pod declares `fsGroup`, Kubernetes includes this group in the processes' volume access identity per runtime support. It acts as an extra supplementary group alongside `runAsGroup`/`supplementalGroups`.

**Aspect 2 — Volume ownership/permission management:** For supported volume types and drivers, kubelet may modify group ownership and mode/permissions of files/directories in the volume so that group gains appropriate access. Actual behavior depends on the plugin, volume mount state, CSI driver capabilities, and `fsGroupChangePolicy`.

**Do not conflate these two aspects:** A process holding GID `24000` does not guarantee all files on an NFS share belong to that group. And a file chgrped to `24000` does not automatically grant access if group `r`/`w`/`x` bits are missing or ACLs deny it.

### 3.4. When Containers Have Separate `securityContext`

`runAsUser`/`runAsGroup` can be set at the container level to override Pod defaults; `fsGroup`, however, is configured at **Pod-level `spec.securityContext`**, not `containers[].securityContext.fsGroup`. File modes and Pod volume-group handling are not split per container: multiple containers can receive the Pod's group membership.

If two containers require different permissions on the same data, design appropriate `volumeMounts`/file ACLs/sidecar boundaries or split into separate Pods; **never treat a single Pod as a multi-tenant isolation boundary** when sharing groups and mounts.

### 3.5. Why Can fsGroup Help a Non-Root App?

Suppose a PVC starts with a data directory owned by `root:root` and mode `0755`; UID 10001 can read/traverse but cannot create files at the root. When the volume type supports it and kubelet adjusts group ownership/permissions for `fsGroup: 24000`, the directory can receive group `24000` and group write/traverse per Kubernetes behavior, letting processes in that group write. However:

- If a CSI driver manages mounts/permissions independently, kubelet may **skip** chgrp/chmod.
- If NFS root-squash blocks chown, permissions may remain unchanged.
- If the Pod mounts read-only, writes still fail regardless of valid group ownership.
- If ACLs/mount options/SELinux forbid access, fsGroup alone is insufficient.
- If another tenant shares the volume, changing the group can cause an access leak.

### 3.6. `fsGroup` Does Not Grant ServiceAccount Permissions

`fsGroup` is a Linux filesystem-group setting. Kubernetes ServiceAccounts, RBAC RoleBindings, and cloud workload identities belong to **separate** identity/authorization systems; never put Unix group 24000 into a RoleBinding or assume `fsGroup` governs Kubernetes API permissions.

### 3.7. Group Controls Do Not Replace File Encryption

Groups/modes/ACLs govern **who reads data once storage is mounted**. Encryption-at-rest protects raw media/snapshots via keys. A Pod with group read access on a mounted encrypted PVC still reads plaintext. Use encryption, access controls, and recovery tailored to your data classification.

## 4. How Does Kubelet Adjust Volume Permissions?

### 4.1. Conceptual Flow at Pod Startup

```mermaid
flowchart TD
  A["Pod spec has fsGroup = G"]
  B["Kubelet attaches volume via plugin/CSI"]
  C{"Who handles fsGroup?"}
  D["Kubelet updates ownership/permissions if volume supports it"]
  E["CSI driver handles mount group if delegation supported"]
  F["No changes applied, or backend decides access"]
  G["Container processes run with UID/GID/groups"]
  H["OS/filesystem/backend checks permissions on app access"]
  A --> B --> C
  C -->|"Kubelet"| D --> G
  C -->|"CSI delegated"| E --> G
  C -->|"Unsupported/not applicable"| F --> G
  G --> H
```

This diagram deliberately avoids claiming all CSI drivers run `chown`. The storage-specific driver, mount options, filesystem, and Kubernetes version dictate whether permissions are granted via mount-time group assignment or ownership mutation.

### 4.2. Distinguishing Observable Changes

On a standard POSIX filesystem:

- **Chgrp/chown:** Changes group or owner ID in inode metadata.
- **Chmod:** Changes `rwx`/setgid bits so the group receives suitable permissions.
- **ACLs:** May add entries for named groups/users and masks.
- **Mount options:** May map UID/GID/mode at the mount layer without necessarily mutating on-disk ownership per file.
- **Process groups:** `id -G` reports process groups, not whether on-disk file groups changed.

If kubelet/driver changes group metadata on a shared volume, **Pod B observes the side effect** when mounting the same data. It is not a temporary setting isolated to Pod A.

### 4.3. Different Volume Types Are Handled Differently

| Volume Type | Expectation to Verify | Do Not Assume |
|---|---|---|
| Block filesystem PVC on ext4/xfs via CSI | May support fsGroup via group/mode mutation or delegated mount group | Every driver always runs recursive chown |
| RWX PVC via NFS/SMB | Server/backend dictates permissions, ACLs, and ID mapping | Setting fsGroup automatically gives every UID RW |
| `emptyDir` | Kubelet/volume management has specific semantics; suitable for lab scratch | `fsGroupChangePolicy` handles every emptyDir identically to persistent volumes |
| `secret`/`configMap`/projected | Read-only data and mount permissions per Kubernetes/provider | Usable as a shared writable workspace |
| `hostPath` | Host path holds its own permissions/labels; host compromise risk | Kubelet rewrites host ownership to satisfy fsGroup |
| CSI ephemeral volumes | Depends on driver/volume lifecycle | Being ephemeral automatically isolates tenants |
| Raw block `volumeDevices` | No mounted filesystem to chown files | fsGroup solves permissions for arbitrary block access |

**Key point:** Read the documentation for your **CSI driver + Kubernetes/CSI version + StorageClass**; observe real behavior on a lab volume rather than inferring from YAML.

### 4.4. Filesystem VolumeMode vs. Raw Block

With `volumeMode: Filesystem`, kubelet/CSI mounts a filesystem where file modes/ACLs govern access. With `volumeMode: Block`, the container receives a raw block device rather than a mounted filesystem path; device-node permissions, device cgroups, drivers, and process identity behave differently from directory-tree ownership traversal. Do not apply `fsGroupChangePolicy` directory-chown mental models directly to raw block volumes.

### 4.5. SecurityContext Is a Request, Not Proof of Execution

Successfully creating a Pod with `fsGroup: 24000` does not prove:

- Kubelet changed the group on every needed file.
- The CSI driver applied the right mount group.
- The NFS server honors GID 24000.
- New files inherit the GID and group write bits.
- Other Pods are unaffected.
- Mounts are not blocked by read-only flags, ACLs, or SELinux.

Real verification combines Pod specs, driver metadata, process groups, `stat`/`getfacl` on **lab files**, scoped read/write checks, and event inspection.

### 4.6. Do Not Confuse Init Container `chown` with fsGroup

A common workaround:

```yaml
# ANTI-PATTERN FOR LARGE/SHARED DATA; DO NOT DEPLOY.
initContainers:
  - name: fix-permissions
    image: registry.example.invalid/team/tools:unreviewed
    securityContext:
      runAsUser: 0
    command: ["sh", "-c", "chown -R 10001:24000 /data"]
    volumeMounts:
      - name: data
        mountPath: /data
```

Risks:

1. Runs the init container as root, granting unnecessary privileges.
2. Traversing/chowning **every file** slows startup and alters ownership of other workloads' data.
3. Can break ACL/permission expectations or cause data races on RWX shares.
4. On NFS with root-squash, chown can fail.
5. Every rollout/job restart re-processes data it does not own.

To fix legacy data with wrong ownership, design a **dedicated migration** tested on a sandbox/copy with backups, a maintenance/lock window, bounded scope, verification, and rollback—never embed `chown -R` in every Pod startup.

## 5. `fsGroupChangePolicy`: Performance and Limitations

### 5.1. Two Values

```yaml
spec:
  securityContext:
    fsGroup: 24000
    fsGroupChangePolicy: OnRootMismatch
```

| Value | Intent When Kubelet Manages Volume Permissions | Notes |
|---|---|---|
| `Always` | Kubelet checks/applies matching ownership on every mount for supported volumes | Can take significant time on large file trees |
| `OnRootMismatch` | Modifies only when the volume root's owner/permissions fail kubelet's check | Faster when root already matches; does not scan every nested file for mismatches |

**No guarantees:** `Always` does not mean every CSI/volume runs chown; `OnRootMismatch` does not guarantee all nested files have correct permissions. The default behavior when `fsGroupChangePolicy` is omitted depends on the Kubernetes volume permission path semantics; it generally aligns with the default check/change behavior, yet must be verified per version/driver.

### 5.2. Why Do Large Volumes Cause Delays?

Suppose a PVC holds:

```text
/data/
  indexes/           1,200,000 files
  partitions/          680,000 files
  uploads/             850,000 files
  logs/                 90,000 files
```

Traversal updating ownership/modes triggers heavy metadata I/O, NFS network RPCs, or storage backend load. Duration scales with inode count, latency, filesystem, and driver—not raw GB capacity.

Observable consequences:

- Pods stuck in `ContainerCreating` for extended periods.
- Events noting mount/permission failures.
- Spiking node CPU/IOPS; co-located services sharing the PVC suffer.
- Delayed rollouts, failing readiness, missed scaling targets.
- Repeated worker failovers causing metadata load spikes.

Do not rashly inflate readiness/liveness timeouts or enable privileged mode to mask prolonged init; measure the root source of the delay first.

### 5.3. `OnRootMismatch` Can Skip Mis-Permissioned Nested Files

Suppose the root directory already has the right group and mode, yet a restore left:

```text
/data/                 group 24000, mode 2770
/data/old-report.csv   group 31000, mode 0600
```

With `OnRootMismatch` when kubelet manages permissions, kubelet sees the volume root matches and **skips traversal**, leaving nested files unreadable by the new group. Do not misdiagnose this as `fsGroup` being ignored completely; inspect on-disk file metadata in a sandbox.

### 5.4. Strategies to Reduce Cost

1. **Provision proper ownership upfront** instead of fixing via recursive chown.
2. Avoid changing a PVC's `fsGroup` across rollouts.
3. On supporting backends, leverage CSI delegated mount groups and proper driver semantics.
4. Use `OnRootMismatch` where appropriate for the driver, paired with legacy data validation/scans.
5. Separate data by tenant/volume instead of one massive share.
6. Verify restores/migrations preserve expected owner/GID/ACLs.
7. Run permission migrations **once** under controlled conditions on a copy first.
8. Alert on mount latency, CSI errors, and Pods stuck in `ContainerCreating`.

### 5.5. Where Does `fsGroupChangePolicy` Have No Effect?

Kubernetes documents that this policy **does not apply to certain ephemeral volume types**, such as `secret`, `configMap`, and `emptyDir`, per volume ownership documentation. When a CSI driver handles fsGroup at mount time, kubelet does not directly mutate permissions and `fsGroupChangePolicy` **does not govern** how the CSI driver mounts. Never cite `OnRootMismatch` as proof that NFS/SMB/backend latency is optimized.

### 5.6. Evaluating Tradeoffs of `Always`

`Always` helps when you need kubelet to enforce metadata on every mount and accept the overhead. Yet with multi-writer shared data:

- Pod A can alter group/mode and affect Pod B.
- Storage metadata workload can spike.
- Init and live apps can overlap when Pods mount via scheduling.
- Uncoordinated group changes lead to inconsistent ownership.

Include this choice in change reviews alongside volume ID, estimated inode count, startup SLO, and testing plan.

## 6. CSI `fsGroupPolicy` and `VOLUME_MOUNT_GROUP` Delegation

### 6.1. Two Distinct Concepts

**`fsGroupPolicy` on `CSIDriver`** tells Kubernetes when **kubelet** should apply ownership/permission changes to volumes managed by that CSI driver, in cases where kubelet still handles it.

**CSI `VOLUME_MOUNT_GROUP` capability** lets the CSI driver itself configure mounts for fsGroup. When delegation is supported/used, kubelet skips its recursive chown/chmod path; `fsGroupChangePolicy` does not govern mount-group operations executed by the CSI driver.

Do not treat these two mechanisms as synonymous or assume every CSI driver version supports delegation.

### 6.2. `CSIDriver.spec.fsGroupPolicy` Values

| Value | Conceptual Meaning | Must Verify |
|---|---|---|
| `ReadWriteOnceWithFSType` | Default/conditional policy; kubelet applies permissions to volumes meeting access mode/fstype conditions per Kubernetes | Volume mode, fsType, access mode, and driver support |
| `File` | Kubelet may apply filesystem ownership/permissions regardless of the access mode/fstype condition above | Whether the driver/backend supports chown and RWX side effects |
| `None` | Kubelet performs no ownership/permission management for volumes of that driver | Backend/mount options/ACLs must be configured separately |

These semantics belong to the **cluster-scoped `CSIDriver` resource**, not arbitrary fields on a PVC/Pod. With driver delegation, actual results depend on negotiated capabilities; `fsGroupPolicy` does not substitute for reading driver docs.

### 6.3. Illustrative CSIDriver Manifest for Reading Only — DO NOT APPLY

```yaml
# CLUSTER-SCOPED ILLUSTRATION; DO NOT MODIFY REAL CSIDriver OBJECTS.
apiVersion: storage.k8s.io/v1
kind: CSIDriver
metadata:
  name: example.csi.invalid
spec:
  attachRequired: true
  podInfoOnMount: false
  fsGroupPolicy: ReadWriteOnceWithFSType
```

Analyze hypothetical impacts only. Never edit a cluster-scoped `CSIDriver` serving production volumes just to test `File`/`None`, as it can disrupt numerous Pods and change cluster-wide permission behavior.

### 6.4. Inspecting Drivers from the API Server (Metadata Only)

When authorized to read cluster metadata, e.g., in a sandbox:

```bash
# Command may return Forbidden if permissions are scoped down.
kubectl get csidriver

# Read only the relevant field for a known driver.
kubectl get csidriver EXAMPLE_DRIVER_NAME \
  -o jsonpath='{.metadata.name}{"\t"}{.spec.fsGroupPolicy}{"\n"}'
```

If the field is absent or you lack permission, do not assume `None`. Cross-check Kubernetes version, default semantics, and official guidance from the platform owner. For delegated mount groups, confirm negotiated CSI capabilities from operator/driver docs/telemetry; `CSIDriver.spec.fsGroupPolicy` alone is **insufficient**.

### 6.5. File Permission Behavior Varies Across Backends

- **Cloud block CSI + ext4/xfs:** May involve kubelet ownership mutation or CSI mount-time group depending on driver.
- **NFS CSI:** Server POSIX ID mapping/root-squash and export options can block chown.
- **SMB/CIFS CSI:** Mount options like uid/gid/file_mode/dir_mode and Windows ACL/SMB semantics can govern visible permissions.
- **Distributed filesystems:** ACLs, group ID namespaces, and metadata throughput vary by driver.
- **Object-store FUSE:** POSIX semantics may be emulated only, differing from ext4 on rename, locking, and ownership.

**Testing on a different storage type does not guarantee results** on the production backend. Pin driver/image versions, mount topology, fsType, and options in reports.

### 6.6. When the Driver Handles Groups Instead of Kubelet

If the driver supports `VOLUME_MOUNT_GROUP`, the group passes in the mount request and the driver applies it at mount time per backend capabilities. Therefore:

- Do not expect kubelet chowning all files as the sole indicator of success.
- Do not assume `fsGroupChangePolicy: OnRootMismatch` saves work if the driver handles it differently.
- Do not assume server metadata rewrites every file's stored GID.
- Test actual UID/GID access on lab files and impact on other Pods.
- Review redacted CSI logs/audits; never read real data files/Secrets to prove permissions.

### 6.7. CSI Permission Changes Affect Data Sharing

If multiple Pods share the same backend volume, a CSI driver applying mount groups/ownership or kubelet changing GIDs can cause other workloads to gain or lose access. Plan migrations with a consumer Pod inventory, synchronization, staged rollout, and a way to restore original ownership/ACLs.

## 7. Volume Permissions and Access Modes: RWO, RWOP, RWX Are Not RBAC

### 7.1. Distinguishing Access Modes from Filesystem Permissions

Kubernetes PersistentVolume access modes primarily govern how a volume can be mounted across nodes/Pods by storage plugins/drivers; they **do not** replace Linux POSIX modes, ACLs, process identities, or application data integrity.

| Access Mode | Requested Capability | Does Not Guarantee |
|---|---|---|
| `ReadWriteOnce` (RWO) | Read/write mount scoped to one node per backend semantics | Only one Pod reads/writes; multiple Pods on the same node can mount it simultaneously |
| `ReadWriteOncePod` (RWOP) | Read/write by a single Pod when supported by CSI and Kubernetes version | File ACL/tenant isolation inside the Pod or protection against exfiltration |
| `ReadWriteMany` (RWX) | Read/write mounts across multiple nodes per backend support | Writer synchronization, locking, atomic renames, app safety, or UID/GID alignment |
| `ReadOnlyMany` (ROX) | Read-only mounts across multiple nodes per backend support | Prevention of backend writes via other identities or admins |

A PVC with `accessModes: [ReadWriteOnce]` is not "RBAC restricting access to one Pod" and does not restrict process file access once mounted. `ReadWriteOncePod` holds only where backend/CSI features and policy/versions support it, and never replaces Unix permissions.

### 7.2. Read-Only Mounts and Filesystem ACLs

Example:

```yaml
volumeMounts:
  - name: shared-data
    mountPath: /app/data
    readOnly: true
```

Kubernetes requests a read-only mount for this container; if the filesystem backend supports and runtime enforces it, the container cannot write through that mount even if the process belongs to a group with `rwx`. Yet another Pod/consumer holding a RW mount can still modify files. Check:

- Actual `Pod.spec.volumes`/`volumeMounts`.
- Backend grants/ACLs or network share permissions.
- Impact of other writers on the same files.
- Mount propagation/driver options and security constraints.

**One read-only mount does not make data immutable** if other writers or backend admins exist.

### 7.3. A Single RWX Share Can Break Tenant Isolation

Suppose Pods A and B share an RWX volume:

```text
/shared/
  tenant-a/
  tenant-b/
  cache/
```

If both share `fsGroup: 24000` and the entire directory tree grants group write, A and B can modify or delete each other's data through that shared group depending on path ACLs/modes. A shared Group ID forms a **shared trust domain**, not tenant isolation.

Recommended controls by classification:

- Separate PVCs, snapshots, and backup keys per tenant or workload.
- Separate directories with distinct owners/ACLs where the backend supports it, and guard parent traversal.
- Application-level authorization checking tenant identity rather than trusting client-supplied filenames.
- Admission/RBAC restricting who can create Pods mounting another tenant's PVC/SA.
- Constrain `runAsGroup`/supplementalGroups and `fsGroup` via per-tenant allowlists.
- Audit shared storage operations and maintain immutable backups.

### 7.4. Sharing a GID Only Within a Genuine Single Trust Domain

Suppose one application has two Pods:

- `worker-a` writes files to `/shared/reports`.
- `worker-b` reads/edits reports under the same business role.
- Both are managed by the same team/tenant.

A clean design can use GID `24000`, directory mode `2770`, file mode `0660`, proper umask, and application-level concurrency controls. **This is inappropriate if worker-b belongs to a different tenant**, even within the same namespace.

### 7.5. `subPath` Does Not Replace Backend Security

`volumeMounts[].subPath` lets a container mount a specific subdirectory/file of a volume. While convenient for organization, it creates no filesystem ACL or ownership isolation. If the same group can traverse/read the parent or another mount exists, trust boundaries can be crossed per actual file permissions. ConfigMap/Secret `subPath` mounts also have distinct update lifecycles; never use `subPath` as "security by path."

### 7.6. Shared Writers Require Locking/Atomicity

Linux group write permission answers only "allowed to write," **not** "two concurrent writers behave safely." With RWX:

- Database engines are rarely designed for two instances writing to one data directory arbitrarily.
- NFS/SMB have distinct locking semantics; verify driver and DB/vendor support.
- File rename, append, fsync, crash consistency, and cache coherency differ from local ext4.
- Coordinate with file-level locks, application transactions, or a single-writer design.

Never scale a database StatefulSet onto a shared RWX PVC simply because all Pods share `fsGroup`. Data corruption can happen without any permission error.

### 7.7. ReadWriteOncePod Cannot Rescue Improper Permissions

`RWOP` limits how many Pods mount RW, yet:

- Multiple containers **inside the same Pod** can still mount the volume if the spec permits.
- Process UID/GID still governs read/write permissions inside.
- Storage/backend admins can act outside the Pod.
- Backup/restore and temporary files carry separate threat models.

Choose RWOP for **single-Pod access** requirements, not as a replacement for user/group isolation, backups, or encryption.

## 8. Shared Data: Stable GIDs, setgid, umask, and ACLs

### 8.1. Designing Governed Group IDs

For a shared directory:

```text
Namespace: reports-prod
Dataset: /reports
Owner: team-reports
Approved writers: reports-api, reports-worker
Approved readers: reports-auditor
Writer group GID: 24000
Reader group GID: 24001 (via ACL / read-only path)
Denied tenants: all other groups
Retention/backups: 30 days + immutable snapshots per policy
```

Numbers are illustrative. Across NFS/SMB or multiple hosts, numeric group mappings must align across nodes, containers, and servers; never rely on changing group names inside images alone.

### 8.2. Two Permission Levels: Filesystem and Mount

| Consumer | Identity | Mount | Filesystem Requirement |
|---|---|---|---|
| Writer API | UID 10001, GID 24000 | RW | Traverse + create/write in shared directory |
| Writer batch | UID 10002, GID 24000 | RW | Traverse + write, concurrency policy |
| Auditor | UID 10003, reader GID 24001 | RO | Read/traverse via ACL or dedicated group |
| External tenant | Not in allowed GIDs | Not mounted | No read/write access, including via alternate paths |

Never pick reader GID 24001 and set `fsGroup: 24001` on a Pod if CSI/kubelet will chgrp the entire share to the reader group and strip access from writers. With multi-group ACLs, **group membership should not trigger volume-wide ownership mutation**; choose mount/ACL patterns fitting the backend.

### 8.3. Setgid + umask Governs New File Groups

On a **lab scratch directory**, the storage owner can create `shared` with group `24000`, mode `2770`, while the app writes files with umask `0007`. This typically ensures new files carry the right group and no permissions for others.

Keep in mind:

- A setgid directory causes new files to inherit the group on standard POSIX filesystems.
- Umask/application flags decide group write bits upon creation.
- Apps can invoke `chmod` post-creation; default ACLs can alter outcomes.
- Existing files do not change when setgid/umask changes.
- NFS root-squash and SMB follow different semantics and configurations.

### 8.4. ACLs for Multiple Groups

If an API needs RW while an audit worker needs R only, POSIX ACLs can grant:

```text
owner=10001
owning-group=24000  -> rwx for directories / rw for files
named-group=24001   -> r-x for directories / r-- for files
other              -> ---
default ACL        -> propagate intended permissions to new children
```

On filesystems supporting POSIX ACLs, the storage owner designs default ACLs and masks. Learners are discouraged from running `setfacl -R` on production shares due to metadata churn, ACL mask shifts, and cross-tenant leakage risks.

### 8.5. Relationship Between `fsGroup` and setgid

Some kubelet permission updates on supported volumes set group ownership/modes on directories (including group access bits). Yet **do not assume** fsGroup guarantees newly created files always receive mode `0660` or inherited ACLs as hoped; file creation behavior depends on the app/umask/filesystem. For durable shared writes, test **both existing and newly created files** across authorized Pods.

### 8.6. Avoid Changing Groups on Shares with Multiple Owners

If `/shared` contains:

```text
/shared/alpha/  group 24100
/shared/beta/   group 24200
/shared/gamma/  group 24300
```

Adding a Pod with `fsGroup: 24000` can be harmful because ownership traversal or mount semantics can overwrite those distinct sub-groups. **Never use a single fsGroup to replace per-tenant ACLs.** Separate volumes/mounts or use dedicated backend identity models when preserving multiple groups.

### 8.7. NFS `root_squash` and Remote Filesystems

NFS exports commonly enable `root_squash`, mapping client root to an unprivileged identity. Consequently:

- A root init container running `chown -R` on an NFS share can fail with `Operation not permitted`.
- Pod fsGroup membership may still be checked by the NFS server via numeric UID/GID/ACLs depending on protocol/server.
- Never solve this by disabling `root_squash` in production without a security review; doing so elevates risk.
- NFSv4 ACLs/idmapping work differently from POSIX chmod/chgrp; consult server documentation.
- Storage admins can pre-provision owner/GID/ACLs on the server side.

### 8.8. SMB/CIFS/Windows ACLs

SMB shares rely on server-side ACLs, SID/identity mapping, and CIFS mount options. Linux `stat` may show UID/GID/modes mapped by mount options that do not reflect true Windows/SMB server ACLs.

Where a driver exposes options like `uid`/`gid`/`file_mode`/`dir_mode`, verify:

- Options match driver/version and are authorized for tuning.
- Whether they affect all consumers of the share.
- Server access is authorized by SMB credentials/ACLs, not just Pod process GIDs.
- Mount credentials are scoped appropriately and never hardcoded plaintext in Pod YAML/logs.

Never use `fsGroup` success on ext4 as evidence that SMB/NFS behaves similarly.

### 8.9. Group Permissions Do Not Replace Write Auditing

If two Pods share a GID, filesystem metadata normally records only owner UID/GID—not a full log of "which Pod deleted or renamed the file." Rely on application auditing, storage events/FS auditing (if supported), centralized logs, and correlation to workload identity. Never assume `chmod` solves accountability.

## 9. `supplementalGroupsPolicy` and Hidden Groups from Images

### 9.1. The Image `/etc/group` Issue

In many cluster/runtime versions, process supplementary groups can be **merged** with groups listed for that user in the container image's `/etc/group`, in addition to groups declared on the Pod. Thus, a process can hold extra GIDs that reviewers **do not see solely from `supplementalGroups`/`fsGroup`** in YAML.

Example image:

```text
/etc/passwd:
  app:x:10001:10001:...

/etc/group:
  app:x:10001:
  shared-reports:x:24000:app
  legacy-admin:x:35000:app
```

If the cluster uses default group-merging behavior per version, the app gains GID `35000`, creating unintended access to volumes/files if that group exists on the host/backend.

### 9.2. `Merge` and `Strict`

Kubernetes offers Pod-level `supplementalGroupsPolicy` in supported versions:

- `Merge`: may merge group memberships from image `/etc/group` into declared Pod groups.
- `Strict`: restricts supplementary groups strictly to those explicitly declared in Pod securityContext, preventing images from silently injecting groups.

**Version note:** Availability, feature gate status, kubelet/CRI support, and behavior on unsupported nodes vary by Kubernetes release. Read official docs for your **cluster version and node support** before using it—never assume enforcement merely because the YAML was accepted.

### 9.3. Review Example (Version-Dependent)

```yaml
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 24000
    supplementalGroups:
      - 24001
    supplementalGroupsPolicy: Strict
```

Set this field only when the cluster supports the schema/feature. Verify Pod admission, node capabilities, and **effective process groups** in a sandbox; on unsupported nodes, some versions exhibit different fail/deny scheduling behavior. Never treat `Strict` as a substitute for filesystem ACL/mount enforcement.

### 9.4. Runtime Identity Evidence

In a running sandbox Pod, ways to inspect effective identity include:

- `id` or `id -G` inside the container if the image includes utilities and you have exec permission.
- `/proc/<pid>/status`: `Uid`, `Gid`, and `Groups` fields, strictly within the sandbox and without collecting out-of-scope info.
- Kubernetes Pod status may expose runtime-reported user/group info in supported versions; verify schema/version.

**Never add a shell or privileged debug container to production just to run `id`.** For distroless images, build a dedicated test workload or inspect runtime metadata provided by the platform owner.

### 9.5. Why Inventory Numeric GIDs Across All Nodes?

GID `24000` in namespace A may mean something completely different in another image. When Pods share NFS/PVC/hostPath or `runAsGroup`/`supplementalGroups` go ungoverned, numeric group collisions can open unintended access.

Maintain a GID registry mapped to data class/trust domain, owner, and namespace; restrict arbitrary `fsGroup` values in multi-tenant clusters via admission rules and storage isolation.

### 9.6. Policies Must Check Beyond `fsGroup`

A linter requiring `fsGroup: 24000` while ignoring:

- Additional supplementary groups.
- Image group memberships.
- Container-level `runAsGroup` overrides.
- Writable mounts of other containers.
- Data owners/ACLs and shared PVC consumers.

...creates a false sense of least privilege. Cover spec, runtime identity, and filesystem metadata reasonably together.

## 10. Pod/PVC Pattern: Single Non-Root Writer on a Dedicated Volume

### 10.1. Context

A worker generates internal reports and persists them on a PVC:

- Process UID 10001, primary GID 10001.
- Storage group GID 24000.
- Only one Pod is allowed to write the volume, yet UID/GID alignment must still hold.
- Root filesystem read-only; scratch temp holds no durable data.
- PVC and StorageClass pre-provisioned by the platform owner.

This is an architectural review example—do not deploy directly without verifying the image, driver, existing ownership, and application.

### 10.2. PVC with RWOP Where CSI/Backend Supports It

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: report-data
  namespace: storage-lab
spec:
  storageClassName: lab-single-writer
  accessModes:
    - ReadWriteOncePod
  resources:
    requests:
      storage: 1Gi
```

`ReadWriteOncePod` requires matching storage driver/cluster support. Without feature/support, pick another access mode while recognizing its limits; never assume RWO guarantees a single Pod. `lab-single-writer` is a synthetic StorageClass name and is not auto-created.

### 10.3. Pod Referencing the PVC

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-writer
  namespace: storage-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: Pod
metadata:
  name: report-writer
  namespace: storage-lab
  labels:
    app: report-writer
spec:
  serviceAccountName: report-writer
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 24000
    fsGroupChangePolicy: OnRootMismatch
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: writer
      image: registry.example.invalid/team/writer@sha256:REPLACE_WITH_REAL_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          cpu: 250m
          memory: 128Mi
      volumeMounts:
        - name: data
          mountPath: /var/lib/report
        - name: scratch
          mountPath: /tmp
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: report-data
    - name: scratch
      emptyDir:
        medium: Memory
        sizeLimit: 32Mi
```

**Pre-deployment review:**

1. Replace the digest with a **real scanned/signed/approved digest**.
2. Does container code actually run as UID 10001 and write under `/var/lib/report`?
3. Does the Pod need `fsGroup` if the volume was already provisioned with proper ownership? If yes, can the driver apply it?
4. Is RWOP supported with appropriate attach semantics? Is there a backup/restore plan?
5. Could `OnRootMismatch` skip mis-permissioned nested files after a restore?
6. Are `emptyDir.medium: Memory` and memory limits sized for the temp workload?
7. Default SA token is disabled since the app doesn't call the Kubernetes API, yet are imagePull/other identities managed separately?
8. Do ownership/group/ACLs on the PVC match the worker's trust domain?

### 10.4. Why Not Put `fsGroup` on the Container?

The snippet below has **invalid schema/intent**:

```yaml
# DO NOT USE; illustrates misplaced field.
containers:
  - name: writer
    securityContext:
      fsGroup: 24000
```

Pod-level `spec.securityContext.fsGroup` is the valid location in Kubernetes. CI schema validation must catch unknown fields/invalid placement rather than letting a "close enough" manifest slip past policy.

### 10.5. When an App Needs Read-Only Access

If a worker only reads reports from a PVC, consider:

- `volumeMounts[].readOnly: true`.
- PVC/backend permissions granting only group read/traverse.
- Avoiding group write for apps that don't need it.
- Avoiding unreviewed sidecars with RW mounts in the same Pod.
- Avoiding `fsGroup` ownership mutation as a "quick read fix" if changing a shared volume's group would disrupt writers.

## 11. Shared RWX PVC Pattern: Writer Group and Reader Group

### 11.1. System Context

A pipeline within the same trust domain has:

- Producers A and B both authorized to create files.
- Consumer C reading reports only.
- Storage backend providing RWX with verified POSIX-compatible semantics.
- Directory pre-provisioned with `group=24000`, mode `2770`; writer app uses proper umask or default ACLs.
- Consumer C uses a read-only mount and gets read access via ACLs or a separate group **without mutating the share's root directory ownership**.

### 11.2. Do Not Use a New fsGroup to Define Read-Only Consumers

Avoid:

```yaml
# RISK ILLUSTRATION — do not deploy.
spec:
  securityContext:
    fsGroup: 24001  # Reader wants read access, yet may overwrite share ownership.
```

If kubelet/driver applies group ownership/permissions, it can flip data ownership from writer `24000` to reader `24001`, breaking producers or opening unintended permissions. On a multi-group ACL share, never force every Pod to set an fsGroup that overwrites the volume's root group.

### 11.3. Reference Producer Pod Template

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-producer
  namespace: storage-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: report-producer
  template:
    metadata:
      labels:
        app: report-producer
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsUser: 10001
        runAsGroup: 10001
        runAsNonRoot: true
        fsGroup: 24000
        fsGroupChangePolicy: OnRootMismatch
      containers:
        - name: producer
          image: registry.example.invalid/team/producer@sha256:REPLACE_WITH_REAL_DIGEST
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: reports
              mountPath: /reports
      volumes:
        - name: reports
          persistentVolumeClaim:
            claimName: reports-shared-rwx
```

**Prerequisites:** PVC `reports-shared-rwx` and an RWX backend exist, group 24000 is governed, and concurrency/file creation semantics are verified. The example lacks real commands/servers and uses a placeholder image; it is not a complete deployment.

### 11.4. Reference Read-Only Consumer

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: reports-auditor
  namespace: storage-lab
spec:
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10003
        runAsGroup: 10003
        supplementalGroups:
          - 24001
      containers:
        - name: auditor
          image: registry.example.invalid/team/auditor@sha256:REPLACE_WITH_REAL_DIGEST
          volumeMounts:
            - name: reports
              mountPath: /reports
              readOnly: true
      volumes:
        - name: reports
          persistentVolumeClaim:
            claimName: reports-shared-rwx
            readOnly: true
```

In this example, **omit `fsGroup: 24001`** on the consumer to preserve the writer's server-side group 24000 and grant reader access via ACL/separate group membership. If the backend lacks the assumed ACL support, change the design (separate datasets, sync a read-only replica, or expose a gateway/HTTP API). `supplementalGroups` only helps if ACLs/modes/backends allow group 24001 to read.

### 11.5. Tradeoffs When Multiple Replicas Write Together

Two replicas of `report-producer` can write to an RWX share if the app is engineered for concurrent writers. Ensure:

- Each worker uses unique paths or locking/transactions.
- Consistent file creation modes and ownership without alternating groups.
- All writers respect NFS/SMB atomic rename and cache coherency behavior.
- Never share a single SQLite/DB data file unless the vendor supports multi-writer file access.
- Retry/backoff and collision testing are in place.
- Backups, recovery, and retention exist; never treat RWX as a default "HA database."

### 11.6. Do Not Substitute Kubernetes Namespaces for Filesystem ACLs

PVC/PV names, namespaces, ServiceAccounts, and Pod Security Admission govern resource access and Pod behavior—they **do not** enforce permissions on a shared filesystem after mounting. Where cross-namespace mounts/shares exist per backend architecture, evaluate isolation at the storage and workload layers. Never rely on separate namespace names to assume files are unreadable.

## 12. Docker Comparison: Bind Mounts and Supplementary Groups

### 12.1. Docker Has No `fsGroup` Equivalent to Kubernetes

Docker lets you set a container process's UID/GID and add supplementary groups; bind mounts still reflect host/backend ownership and modes. Compose example for analysis:

```yaml
services:
  app:
    image: registry.example.invalid/team/app@sha256:REPLACE_WITH_REAL_DIGEST
    user: "10001:10001"
    group_add:
      - "24000"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    volumes:
      - type: bind
        source: /srv/lab/shared-data
        target: /data
        read_only: true
        bind:
          create_host_path: false
```

With this configuration:

- The process runs as UID/GID 10001 with supplementary group 24000 where supported by the engine/runtime.
- Bind mount `read_only: true` aims to forbid writes via that mount.
- Docker **does not change group ownership** on `/srv/lab/shared-data` just because `group_add` is set.
- User namespaces/rootless Engines can map numeric IDs differently from host IDs.
- No automatic volume encryption exists; review backend encryption/permissions separately.
- `bind.create_host_path: false` avoids auto-creating the source path in supporting implementations; it **does not** verify mount source or ownership.

This is a static example with hypothetical image/digest and host path; do not deploy.

### 12.2. Case of `Permission denied` Despite `group_add`

Suppose:

```text
Host directory /srv/lab/shared-data:
  mode = 0700
  owner UID=15000
  group GID=24000

Container process:
  uid=10001, primary gid=10001, supplementary gids=[24000]
```

The process holds the group, yet the directory's group bits are `---`, preventing traversal/reads (absent special privileges/ACLs). Fixing it properly requires the storage owner to grant suitable group modes/ACLs on an **authorized lab path**—never run the container as root/privileged or `chmod 777`.

### 12.3. Rootless and User Namespace Mapping

Under rootless Docker or user namespace remapping, container UID 10001 can map to a different host UID. If a bind mount uses host numeric GID 24000, the group inside the container may **not map** as expected.

Check mappings with the platform owner, container runtime, and filesystem metadata; never grant broad capabilities or disable user namespaces as a workaround. Similar considerations apply in Kubernetes when using Pod user namespaces on supporting clusters/backends.

### 12.4. Why Can Docker and Kubernetes Labs Produce Different Outcomes?

Docker `group_add` usually changes only process group membership, whereas Kubernetes `fsGroup` can trigger volume ownership/permission adjustments. CSI driver delegation, NFS servers, Pod user namespaces, and security profiles alter outcomes. Therefore:

- Do not copy a Docker `user`/`group_add` example and conclude `fsGroup` is unnecessary.
- Do not cite a local bind mount success as evidence for an NFS RWX PVC.
- Measure permissions where data is actually mounted **in the target environment**.
- Document backend/driver/version/mount options alongside test data.

### 12.5. When Should Processes Be Separated?

If one Pod contains a privileged sidecar with RW access to an entire volume alongside a main app needing only read access, read-only permissions on the main app **do not stop** the sidecar from altering data. Better architecture separates workloads/SAs/PVCs and communicates via APIs or read-only copies. A Pod is a co-trusted group of containers in many respects, not a strong tenant isolation boundary.

## 13. Verifying Actual Permissions Without Modifying Data

### 13.1. Do Not Treat Pod Running as Proof

A `Running` Pod only means containers are alive; they may not have opened critical data files yet. A `Bound` PVC confirms only claim-to-PV binding; it does not prove filesystem owner/mode correctness or that `fsGroup` was applied.

Verification requires combining:

- Pod-level `securityContext` and container overrides.
- Pod container statuses, events, and Kubelet/CSI telemetry (if available).
- ServiceAccount/RBAC governing volume usage and Pod control.
- PVC/PV/StorageClass/CSIDriver metadata.
- Effective numeric UID/GID/groups on a **sandbox workload**.
- File/directory metadata via `stat`, `namei`, `getfacl` on authorized test paths.
- Read/write checks using **synthetic data in a scratch area**, where approved.
- Cross-Pod access matrix (read/write/deny) and backend locking/consistency.

### 13.2. Reading Pod securityContext with JSONPath

When granted `get` permission in namespace `storage-lab`:

```bash
# Metadata of an existing Pod; do not read Secrets or file data.
kubectl get pod POD_NAME -n storage-lab \
  -o jsonpath='{.spec.securityContext.runAsUser}{"\t"}{.spec.securityContext.runAsGroup}{"\t"}{.spec.securityContext.fsGroup}{"\t"}{.spec.securityContext.fsGroupChangePolicy}{"\n"}'

# Inspect each container's volumeMounts and readOnly flags.
kubectl get pod POD_NAME -n storage-lab \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\t"}{range .volumeMounts[*]}{.name}{":"}{.mountPath}{":"}{.readOnly}{" "}{end}{"\n"}{end}'
```

JSONPath prints empty output for unset fields; **empty does not mean 0, false, or that permissions were applied**. If containers define their own `securityContext.runAsUser/runAsGroup`, inspect those overrides too.

### 13.3. Reading PVC/PV/StorageClass

In a sandbox with read-only permissions:

```bash
kubectl get pvc PVC_NAME -n storage-lab -o wide
kubectl get storageclass STORAGE_CLASS_NAME -o yaml
kubectl get csidriver CSI_DRIVER_NAME \
  -o jsonpath='{.metadata.name}{"\t"}{.spec.fsGroupPolicy}{"\n"}'
```

StorageClass output can reveal backend names, internal endpoints, or Secret references; keep it access-controlled and never paste full output into public tickets or chats. If you lack permission to read cluster-scoped resources, request sanitized evidence from the platform owner.

### 13.4. Observing Effective Process UID/GID in a Lab Container

Only inside a **lab Pod** whose image includes `id` and where exec is authorized:

```bash
# Modifies no files, reads no tokens.
kubectl exec -n storage-lab POD_NAME -c CONTAINER_NAME -- id
kubectl exec -n storage-lab POD_NAME -c CONTAINER_NAME -- id -G
```

Notes:

- `id` reflects the effective process identity of the executed command; compare against the real application process if the entrypoint drops or switches credentials.
- Distroless images lack `id`; never install shells/debug tools into production images just for testing.
- Both `fsGroup` and `supplementalGroups` can appear in the group list.
- Where `supplementalGroupsPolicy` is supported, compare effective groups against spec and image groups.

### 13.5. Reading Inode Mode and Group on **Lab Files**

Only on a fixture directory authorized by the platform owner:

```bash
# PATH_LAB sits inside a scratch PVC/volume holding no real data.
stat -c '%n uid=%u gid=%g mode=%a type=%F' /mnt/lab-scratch
namei -l /mnt/lab-scratch/sample.txt
getfacl -p /mnt/lab-scratch/sample.txt
```

`getfacl`/`namei` may be absent from the image; use an approved test toolbox or ask the storage owner for metadata. These commands read metadata only, yet filenames/paths can still be sensitive. **Never run `cat`, `grep`, or `strings` on user data to prove permissions.**

### 13.6. Separating Write Capability from Group Permissions

If a process cannot create a file in `/mnt/lab-scratch`:

1. Verify whether the mount is actually RW or read-only.
2. Check UID/GID/groups.
3. Check path components, file/dir modes, and ACLs.
4. Check `SELinux/AppArmor` or security policies.
5. Check backend NFS/SMB/CSI mount options.
6. Check quotas, disk/inode exhaustion, readonly remounts, or PVC capacity.
7. Check app/file locking/umask and concurrency if create works yet write fails.

Never jump to `chmod -R 777`: many root causes have nothing to do with missing group write bits.

### 13.7. Auditable Evidence Table

| Layer | Evidence Field | Example Value |
|---|---|---|
| Deployment | Commit, namespace, Pod revision | `abc123 / storage-lab / rev-2` |
| Pod identity | UID/GID/groups (non-secret) | `10001/10001/[24000]` |
| Pod storage | PVC name, mount target, RO/RW | `reports-rwx:/reports:RW` |
| CSI | Driver, fsGroupPolicy/delegation support | From provider docs and metadata |
| Backend | Filesystem, NFS export/SMB share, mount options | Sanitized info |
| Files | Scratch owner/group/mode/ACL | `uid=10001 gid=24000 mode=2770` |
| Test | Writer A/B and Reader C allow/deny | `A write PASS; C write DENIED` |
| Impact | Startup latency, inode count, CSI events | Baseline/change metrics |
| Governance | Data owner, policy exception, restore status | Ticket/expiry/reviewer |

Never upload raw database files, key material, or Kubernetes Secret values as evidence.

## 14. Lab A — Reading Metadata and Analyzing Modes Without Kubernetes

### 14.1. Objective

Lab A is a **static exercise** requiring no cluster, Docker, or Linux host. No real ownership changes take place. Learners practice Unix DAC logic and recognize where `fsGroup` alone **is insufficient** to decide access.

### 14.2. Fixture

Assume Pod:

```yaml
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    supplementalGroups: [24001]
    fsGroup: 24000
    fsGroupChangePolicy: OnRootMismatch
```

Known effective process group membership (excluding image merging): `10001, 24001, 24000`. Lab files/directories:

| Path | UID | GID | Mode | Question |
|---|---:|---:|---|---|
| `/reports` | 15000 | 24000 | `2770` | Can traverse/create? |
| `/reports/new.csv` | 15000 | 24000 | `0660` | Has group read/write? |
| `/reports/old.csv` | 15000 | 31000 | `0600` | Readable? |
| `/private` | 15000 | 24000 | `0700` | Can traverse? |
| `/public-readonly.csv` | 15000 | 31000 | `0644` | Readable? |

### 14.3. Suggested Answers (Excluding ACLs/LSMs)

- `/reports`: Yes, if mounted RW, because the process belongs to group 24000 and group bits are `rwx`.
- `new.csv`: Yes, group read/write via group 24000.
- `old.csv`: No under DAC, since it is not the owner, group 31000 is not in process groups, and others are `---`.
- `/private`: Cannot traverse because group bits are `---`, even though the directory group is 24000.
- `public-readonly.csv`: Readable via others `r--`, but not writable. Full-path operations still require checking parent directories.

If a volume uses `OnRootMismatch` and the root already matches, `old.csv` can remain mis-permissioned; this is a real scenario that must be tested.

### 14.4. Extension Questions

1. If `new.csv` has mode `0640`, does the process have group write?
2. If `/reports` has mode `2770` yet a new file has mode `0644`, can worker B edit it?
3. If `/private` sits above `/reports` in the full path, does access change?
4. If the reader Pod sets `volumeMounts[].readOnly: true`, is group write enough for it to modify the file?
5. If a file has a POSIX ACL named-group entry for reader, is pure mode-bit DAC logic still sufficient?
6. If the process is owner UID 15000 whose owner bits lack write while group bits grant write, which class does Linux evaluate?

**Subtlety in Question 6:** Under standard DAC permission checking, matching owner UID selects the owner permission class; Linux does not "fall through" to group permissions just because owner bits are stricter. A naive linter summing all bits will reach the wrong conclusion.

## 15. Lab B — Docker Read-Only Bind Mount and Group Mapping

### 15.1. Safety Conditions

Run the Docker lab **only when** you have a Linux sandbox, an approved test image, and a **dedicated lab directory** provided by the host owner. Never mount `/`, `/etc`, `/home`, the Docker socket, or production datasets. Never use `--privileged`, `--cap-add=SYS_ADMIN`, `chown -R`, `chmod -R`, or destructive cleanup.

Hypothetical setup:

```text
Host lab path: /srv/lab/shared-data
Host owner pre-created fixture files with known UID/GID/mode
Allowed test image: <approved local image containing id/stat utilities>
No secrets and no business data in this directory
```

### 15.2. Inspecting the Difference Between `group_add` and Ownership

The Compose sample in section 12.1 sets:

```yaml
user: "10001:10001"
group_add:
  - "24000"
volumes:
  - type: bind
    source: /srv/lab/shared-data
    target: /data
    read_only: true
```

Learners analyze:

- The process gets supplementary GID 24000 per Engine semantics.
- Host directory/file owner/GID **does not automatically change** to 24000 because of `group_add`.
- A RO bind mount blocks writes through that mount (where properly supported by Engine/backend).
- Host root/daemon and other processes with RW mounts can still modify data.

### 15.3. Metadata Observation Commands on a Linux Sandbox

```bash
# Run strictly on the lab host and owner-provided path; read-only.
stat -c '%n %u:%g %a' /srv/lab/shared-data
findmnt -T /srv/lab/shared-data -o TARGET,SOURCE,FSTYPE,OPTIONS

# If platform owner already started the lab container, inspect user/group
# without touching business data files.
docker inspect --format '{{.Config.User}}' LAB_CONTAINER_ID
docker inspect --format '{{json .HostConfig.GroupAdd}}' LAB_CONTAINER_ID
```

Container metadata can reveal internal settings; never dump full `docker inspect` output in production since env/config may contain credentials. Never run `docker run` against a rootful daemon outside a sandbox just to see output.

### 15.4. Decision Table Exercise

| UID:groups | Directory gid:mode | Mount | Write Expected? |
|---|---|---|---|
| `10001:[24000]` | `24000:2770` | RW | Yes, if path/ACLs/backend allow |
| `10001:[24000]` | `24000:2770` | RO | **No** through this mount |
| `10001:[24000]` | `24000:0700` | RW | No, group bits are absent |
| `10001:[24000]` | `31000:0770` | RW | No per DAC unless owner/other/ACL grants |
| `10001:[24000]` | `24000:2770` | RW on NFS root-squash | Must check server ACLs/ID mapping; do not guess |

### 15.5. Lab Conclusion

Never claim Docker `group_add` and Kubernetes `fsGroup` are always equivalent. One primarily modifies process group membership; the other can also interact with volume ownership/mount groups depending on plugin/driver.

## 16. Lab C — Kubernetes Scratch Volume: Two Containers Sharing a Group

### 16.1. Prerequisites

Lab C is **optional**. Run only inside a sandbox namespace `storage-lab` granted by the cluster owner, with permission to create one lab Pod and delete only the Pod you created. Never create/touch production PVCs, mount someone else's NFS/databases, or alter CSIDriver/StorageClass or namespace policies.

Use a **platform-owner-approved test image** containing `sh`, `id`, `stat`, `sleep`. The manifest uses placeholder hostnames/digests; **deploy only after substituting an approved valid digest**.

### 16.2. Pod with Two Containers Using Different UIDs

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: group-scratch-test
  namespace: storage-lab
  labels:
    owner: fs-group-training
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    fsGroup: 24000
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: writer
      image: registry.example.invalid/team/lab-utils@sha256:REPLACE_WITH_APPROVED_DIGEST
      command: ["sh", "-c", "sleep 1800"]
      securityContext:
        runAsUser: 10001
        runAsGroup: 10001
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        readOnlyRootFilesystem: true
      volumeMounts:
        - name: scratch
          mountPath: /scratch
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
    - name: observer
      image: registry.example.invalid/team/lab-utils@sha256:REPLACE_WITH_APPROVED_DIGEST
      command: ["sh", "-c", "sleep 1800"]
      securityContext:
        runAsUser: 10002
        runAsGroup: 10002
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        readOnlyRootFilesystem: true
      volumeMounts:
        - name: scratch
          mountPath: /scratch
          readOnly: true
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 16Mi
```

**Intentional design point:** Writer UID 10001 and observer UID 10002 differ, yet share Pod-level `fsGroup: 24000`. Observer mounts `/scratch` read-only; writer mounts RW. This is an **ephemeral** volume scoped strictly to the lab Pod. `fsGroupChangePolicy` may not apply to `emptyDir`; **do not use this lab to conclude PVC/CSI ownership traversal works identically**.

### 16.3. Static Check Without Creating the Pod

On a machine with `kubectl` and a secret-free fixture file:

```bash
# Schema/client validation; creates no resources.
kubectl apply --dry-run=client -f group-scratch-test.yaml
```

Client dry-run does not prove admission mutation, image pull, container startup, runtime groups, or mount permissions. If you lack a real image digest, review the manifest manually or with a validator rather than substituting an unverified image just to run a demo.

### 16.4. Runtime Checks in the Authorized Sandbox

Only after owner approval and substituting an approved image:

```bash
kubectl apply -f group-scratch-test.yaml

# Inspect metadata/status first; do not read business data.
kubectl get pod group-scratch-test -n storage-lab -o wide

# Both containers may have distinct UIDs yet share supplemental fsGroup.
kubectl exec -n storage-lab group-scratch-test -c writer -- id
kubectl exec -n storage-lab group-scratch-test -c observer -- id

# Read only metadata of the lab-owned scratch volume.
kubectl exec -n storage-lab group-scratch-test -c writer -- \
  stat -c '%u:%g %a %n' /scratch
```

`kubectl exec` requires `pods/exec` permissions and utilities inside the image; never use it on production Pods for a lab.

### 16.5. Create **One Dummy File** in Scratch (Optional)

Strictly on the lab Pod you own:

```bash
# Write only one dummy file in the isolated emptyDir; never use a real PVC.
kubectl exec -n storage-lab group-scratch-test -c writer -- \
  sh -c 'umask 0007; printf "lab-only\n" > /scratch/test.txt'

# Read metadata only, no need to read user data.
kubectl exec -n storage-lab group-scratch-test -c observer -- \
  stat -c '%u:%g %a %n' /scratch/test.txt
```

If the app lacks file creation permission or the mount behaves unexpectedly, **record FAIL** and investigate; never run `chmod 777` or `chown -R`. Resulting GID/mode depend on filesystem and app behavior. Because observer mounts read-only, it cannot write to that path through the mount even if DAC group bits include write.

### 16.6. Separating Two Distinct Observations

| Check | Meaning |
|---|---|
| `id` displays fsGroup 24000 | Process holds supported group membership |
| `stat /scratch` shows owner/GID/mode | Observed volume directory metadata |
| Writer creates test.txt | File creation works via RW mount in lab scenario |
| Observer runs `stat test.txt` | Can traverse/read metadata from RO mount (per policy) |
| Observer attempts write (no need to run) | RO mount must block writes in principle |
| Does new file carry group 24000? | Check setgid, app/umask, filesystem |

Never bundle everything into "fsGroup passed" if only one check passed.

### 16.7. Clean Up Only the Lab Pod

Only after verifying owner/name/namespace:

```bash
# Delete ONLY the scratch Pod created by this lab, never delete PVCs.
kubectl delete pod group-scratch-test -n storage-lab
```

`emptyDir` tracks the Pod lifecycle, so dummy data disappears when the Pod is deleted. Never use namespace deletion or broad label selectors; never touch production resources.

## 17. Lab D — Simulating Linux DAC Checks with Python Standard Library

### 17.1. Objective

Lab D requires **no** Docker/Kubernetes, reads no real files, runs no `chown`/`chmod`, and opens no network connections. The small model checks only POSIX DAC owner-group-other rules against a **fixture**. It does not simulate ACLs, NFS/SMB, SELinux, capabilities, user namespaces, or kubelet/CSI ownership traversal.

### 17.2. Sample Script

Learners may save this locally on their lab machine as `fs_group_dac_lab.py`. Lesson authors **do not execute Python** or create files outside assigned Markdown/YAML deliverables.

```python
#!/usr/bin/env python3
"""Offline DAC fixture: no filesystem access, no cluster, no I/O mutation."""

PROCESS_UID = 10001
PROCESS_GIDS = {10001, 24000}

FILES = {
    "shared_dir": dict(uid=15000, gid=24000, mode=0o2770),
    "shared_file": dict(uid=15000, gid=24000, mode=0o660),
    "old_file": dict(uid=15000, gid=31000, mode=0o600),
    "private_dir": dict(uid=15000, gid=24000, mode=0o700),
    "public_file": dict(uid=15000, gid=31000, mode=0o644),
    # Matching owner UID takes priority over matching GID.
    "owner_precedence": dict(uid=10001, gid=24000, mode=0o460),
}

READ = 0b100
WRITE = 0b010
EXECUTE = 0b001

def class_bits(node, uid, gids):
    mode = node["mode"] & 0o777
    if uid == node["uid"]:
        return (mode >> 6) & 0b111
    if node["gid"] in gids:
        return (mode >> 3) & 0b111
    return mode & 0b111

def permitted(node, operation, uid=PROCESS_UID, gids=PROCESS_GIDS):
    # Simplified POSIX DAC only. No ACL/LSM/root/mount/backend checks.
    return bool(class_bits(node, uid, gids) & operation)

assert permitted(FILES["shared_dir"], EXECUTE)
assert permitted(FILES["shared_dir"], WRITE)
assert permitted(FILES["shared_file"], READ)
assert permitted(FILES["shared_file"], WRITE)
assert not permitted(FILES["old_file"], READ)
assert not permitted(FILES["private_dir"], EXECUTE)
assert permitted(FILES["public_file"], READ)
assert not permitted(FILES["public_file"], WRITE)

# Owner UID matches; owner bits 4, group bits 6:
# write must be denied despite group write bit.
assert permitted(FILES["owner_precedence"], READ)
assert not permitted(FILES["owner_precedence"], WRITE)

# Even when DAC says write OK, an RO mount prohibits the write:
mount_readonly = True
assert permitted(FILES["shared_file"], WRITE)
assert not (permitted(FILES["shared_file"], WRITE) and
            not mount_readonly)

# OnRootMismatch does not inspect every nested file when root matches.
root_is_compliant = True
old_nested_file_is_readable = permitted(FILES["old_file"], READ)
assert root_is_compliant and not old_nested_file_is_readable

for name, item in FILES.items():
    print(name, "read=", permitted(item, READ),
          "write=", permitted(item, WRITE),
          "execute=", permitted(item, EXECUTE))

print("LAB PASS")
```

### 17.3. Expected Output

- `shared_dir`: execute and write both True via group class.
- `shared_file`: read/write both True.
- `old_file`: unreadable under DAC.
- `private_dir`: non-traversable.
- `public_file`: read True, write False.
- `owner_precedence`: owner UID gets read yet **no write** even though group GID matches and group bits grant write.
- A `readOnly` mount can block writes even when DAC group write allows it.
- Last line `LAB PASS`.

This script **does not test** POSIX ACL masks, file creation, sticky bit deletion, directory path chains, SELinux/AppArmor, NFS group ID mapping, or CSI driver correctness. It is a reasoning training tool.

### 17.4. Negative Tests

1. Change `shared_dir.mode` to `0o700`: group write/execute disappear.
2. Change `shared_file.mode` to `0o640`: group write becomes False.
3. Add GID `31000` to process groups: `old_file` mode `0600` remains unreadable because group bits are `---`.
4. Change `old_file.mode` to `0o640` with GID `31000`: readable if path traversal passes.
5. Change `owner_precedence.uid` to `15000`: with matching group, group write is allowed.
6. Set `mount_readonly=False`: DAC write on `shared_file` takes effect, yet real systems still require checking ACLs/LSMs/backend.

Never delete assertions just to force `LAB PASS`; explain each change's effect.

## 18. Lab E — Tabletop Permission Migration When Multiple Pods Share a PVC

### 18.1. Scenario

An RWX share holds 900,000 files:

```text
Backend: NFS-based RWX storage (already reviewed)
Current root: uid=11000, gid=22000, mode=2770
Pod A: uid=11000, groups=[22000]
Pod B: uid=12000, groups=[22000]
Proposed GID: 24000
Pod C (auditor): uid=13000, groups=[23000], read-only
Backup: nightly snapshots; restore has not been tested recently
```

A developer proposes adding `fsGroup: 24000` to all three Pods and enabling `fsGroupChangePolicy: Always`.

### 18.2. Analysis Requirements

1. Does the CSI driver handle fsGroup via kubelet chown, delegated mount group, or ignore it?
2. Do NFS root_squash/ACLs/idmapping allow ownership mutation?
3. How will traversing 900,000 files impact startup latency and IOPS?
4. Pods A/B currently use GID 22000; if the group flips to 24000 too early, will old Pods lose access?
5. Pod C only needs read access—should it share fsGroup 24000 like writers?
6. Do subdirectories contain files with distinct owners/GIDs?
7. What are the current ACL/umask/setgid directory settings?
8. Can backend snapshots restore permissions and ACLs accurately?
9. If the NFS server manages groups via separate ACLs, does `fsGroupChangePolicy` have any effect?
10. When must migration be halted and rolled back?

### 18.3. Reference Migration Strategy

**Phase 0 — Inventory/backup:** Data owner, owners/GIDs/ACLs, consumers, size/inodes, CSI driver, snapshot/restore baseline, denied/allowed access matrix.

**Phase 1 — Design:** Choose a new owner group or split datasets; separate writer/reader permissions; verify app umask/ACLs and locking semantics.

**Phase 2 — Pilot:** Clone a small subset into a sandbox namespace/storage, run both new and current Pod versions, measure mount latency, and test read/write/deny.

**Phase 3 — Controlled cutover:** Schedule a maintenance/rolling plan; restrict concurrent writers during permission shifts; migrate permissions across explicit paths rather than running chown across the whole share in an init container.

**Phase 4 — Verify:** Test old/new files, Pods A/B/C, backup integrity, new-file group propagation, mount performance, and audit logs.

**Phase 5 — Retire/rollback:** Remove old backward-compatible ACLs/groups only once all clients have migrated and rollback is unnecessary; keep evidence on unmigrated data.

### 18.4. BLOCK Criteria

- Missing data owner or untested backup/restore.
- Unknown driver support or NFS ACL/root-squash behavior.
- Uncoordinated multi-writer permission mutations active simultaneously.
- Uninventoried subdirectories with separate owners/tenants.
- Proposed `chown -R` lacking scope, checkpoint, or rollback.
- Reader Pod C granted group write solely to avoid errors.
- Unverified readability of old files after rollback.

**Lab E is a tabletop only**; never run permission migrations on real storage.

## 19. CI/CD and Policy-as-Code for `fsGroup` and Shared Volumes

### 19.1. Why Policies Should Not Mandate a Single Fixed GID

A rule saying "every Pod must have `fsGroup: 24000`" can cause:

- Tenant A's private volume sharing a group with tenant B.
- Read-only Pods on ACL backends mutating volume ownership.
- Million-file RWX shares getting scanned/chowned into an outage.
- A CSI driver with `fsGroupPolicy: None` failing to perform what the linter expects.
- Apps needing no volumes still receiving purposeless supplementary groups.
- Storage permission rules getting conflated with unrelated Pod security controls.

Good policies focus on **data, trust boundaries, and least-privilege access**, never equating "fsGroup is present" with "Pod is secure."

### 19.2. Appropriate Control Pipeline

```mermaid
flowchart TD
  A["Source: Pod template + PVC + SA + StorageClass ref"]
  B["Classification: dataset/tenant/shared consumers"]
  C["Render Helm/Kustomize and validate schema"]
  D["Policy: UID/GIDs/mounts/access modes/exception"]
  E["Driver/backend evidence: CSI + ACL + group policy"]
  F["Sandbox tests: group membership, old/new files, RO/RW"]
  G["Review performance + data migration / restore"]
  H{"Release approved?"}
  I["Controlled production rollout"]
  J["Audit permission drift, failures, access"]
  A --> B --> C --> D --> E --> F --> G --> H
  H -->|"Yes"| I --> J
  H -->|"No"| A
```

### 19.3. Sample Rules

| Rule ID | Scope | Check | Why |
|---|---|---|---|
| FS-001 | Stateful workload | No root unless approved exception | Reduce privileges |
| FS-002 | Shared PVC | Data owner and consumer list declared | Establish trust boundary |
| FS-003 | Pod identity | `runAsUser`/`runAsGroup`/`fsGroup` in dataset allowlist | Prevent group collisions |
| FS-004 | Pod mounts | Read-only consumers set `volumeMounts.readOnly: true` | Restrict writer paths |
| FS-005 | RWX workloads | Multi-writer coordination and ACL strategy | Prevent corruption/cross-access |
| FS-006 | CSI | `fsGroupPolicy`/delegation support verified | Avoid assuming silent chowns happen |
| FS-007 | Large PVC | No recursive chown in init containers | Protect startup latency |
| FS-008 | Sensitive datasets | No broad shared mounts across tenants | Prevent exfiltration |
| FS-009 | RunAsGroups | No implicit image groups causing privilege creep | Least-privilege groups |
| FS-010 | Backup/restore | Permission/ACL migration and restore evidenced | Recoverability |
| FS-011 | Raw block | Do not apply filesystem chown assumptions to `volumeDevices` | Accurate semantics |
| FS-012 | Host integrations | No host root, Docker socket, or privileged mounts | Protect node |

These rule IDs are governance examples, not native Kubernetes features. Organizations can implement them via ValidatingAdmissionPolicy, Kyverno, Gatekeeper/OPA, or custom CI scanners per cluster version, though **data external to the Pod spec** is still needed to verify backend ownership and multi-consumer inventories.

### 19.4. Data-Aware Manifests and Policies

```yaml
# PSEUDOPOLICY — illustrative record only, DO NOT apply directly.
policy_id: FS-OWNERSHIP-001
data_class: confidential
workload_class: reports-writer
allowed_namespace: reports-prod
allowed_fs_groups:
  - 24000
allowed_pvcs:
  - reports-shared-rwx
required:
  run_as_non_root: true
  volume_mount_scope: "/reports"
  mount_read_only: false
  backend_acl_verified: true
  shared_consumer_inventory: true
forbidden:
  - privileged_container
  - host_root_bind_mount
  - recursive_chown_at_startup
exceptions:
  owner_and_expiry_required: true
```

A YAML record expresses **intent** only. CI needs real mapping from PVC→PV→CSI→backend alongside backend ownership/ACL evidence supplied by the platform owner; `allowed_fs_groups` strings alone prove nothing.

### 19.5. Helm Chart Values Must Render Proper Pod Fields

```yaml
# values.yaml of a hypothetical chart (not a Kubernetes schema).
podSecurityContext:
  runAsUser: 10001
  runAsGroup: 10001
  fsGroup: 24000
  fsGroupChangePolicy: OnRootMismatch
volumePermissions:
  recursiveChownInitContainer: false
```

Keys in Helm `values` work only if chart templates consume them and render `spec.template.spec.securityContext` properly. Many charts ship toggles like `volumePermissions.enabled` that inject a root/chown init container; **inspect rendered templates** and eliminate workarounds wherever possible.

### 19.6. Kustomize Overlays Can Alter GIDs Unintentionally

A base chart uses fsGroup 24000, while a production overlay sets 31000:

- Did the data owner approve group 31000?
- Is existing volume data owned by group 24000?
- Do other Pods/tenants still rely on group 24000?
- Will this trigger a long ownership traversal or break ACLs?
- Does the CSI driver apply the group or ignore it?
- If rolled back to 24000, will data written post-migration remain readable?

CI must scan **environment-specific rendered manifests**, not only base YAML.

### 19.7. Admission Limitations

Admission policies examine Pod specs and certain API objects per permissions/versions, yet usually **cannot inspect per-inode permissions** on PVCs, server ACLs, or mount-time CSI negotiations. Therefore:

- Admission blocks privileged fields and out-of-allowlist GIDs.
- CI checks PVCs, StorageClasses, metadata, and exceptions.
- Storage owners supply backend ACL/mapping attestations.
- Sandbox tests verify file permissions and runtime behavior.
- Monitoring catches operational drift.

Never advertise `fsGroup != null` alone as full compliance.

### 19.8. Scoping Exceptions by Trust Boundary

An exception record should capture:

| Field | Example |
|---|---|
| Workload | `reports-migration-job` |
| Namespace/owner | `reports-prod / team-reports` |
| PVC/backend | `reports-shared-rwx / NFS driver X` |
| UID/GIDs | `10001 / [24000, 24001]` |
| Rationale | Migrate ownership on an approved dataset copy |
| Path scope | `/reports/legacy-export` |
| Expiration | Single approved maintenance window |
| Rollback | Verified snapshot restore / permission mapping |
| Security review | IAM/host access/CSI root-squash/ACLs |
| Evidence | Specific before/after tests + owner/approver |

Never issue "namespace-wide, permanent" exceptions to hide uninventoried owners or GIDs.

### 19.9. Never Fix Production Permissions via CI Jobs

CI runners must not hold root access to production NFS/PVCs to "automatically run chmod/chown and fix." Proper workflow:

1. Detect misconfiguration via IaC/policy.
2. Create a remediation plan and confirm the data owner.
3. Snapshot/backup and test restore in a sandbox.
4. Apply the standalone migration via an approved operational change.
5. Verify application health and volume metadata post-cutover.
6. Record evidence, rollback readiness, and monitoring.

## 20. Troubleshooting: `Permission denied`, Mount Delays, and RWX Anomalies

### 20.1. Symptom Table

| Symptom | Possible Cause | Safe Action |
|---|---|---|
| UID 10001 cannot write PVC | Directory owned by root, lacks group write | Check `id`/`stat`/ACLs, driver support, and owner policy |
| Pod has fsGroup yet file GID unchanged | CSI delegation, `fsGroupPolicy None`, NFS backend, or OnRootMismatch | Determine kubelet/CSI ownership path; don't assume a bug |
| Volume root matches, old files keep wrong GID | `OnRootMismatch` skipped traversal because root matched | Inspect nested file fixture; plan migration with backup |
| Pod stuck in `ContainerCreating` | Kubelet chown across many inodes, CSI mount latency | Inspect events/metrics/inode counts; never escalate privileges |
| NFS reports `Operation not permitted` on chown | NFS root_squash/export ACL | Pre-provision server group/ACLs; don't rush to disable squash |
| SMB `stat` shows unexpected GID | CIFS mount uid/gid mapping or server ACL | Review driver options/SMB identity model |
| Right GID yet cannot traverse | Parent directory lacks `x` | Inspect full path chain and ACLs |
| New file has right group yet unwritable | App umask/mode `0644` or ACL mask | Check creation mode, default ACL, app behavior |
| File owner UID matches yet group write fails | Owner permission class lacks write | Check DAC precedence, file mode/ACLs |
| App writes yet reader cannot read | Group/ACL lacks read, parent path blocked | Check reader identity, RO mount, named ACLs |
| Reader RO mount sees files changing | Another writer holds a RW mount | RO blocks only reader writes; does not make data immutable |
| Pod holds group absent from YAML | Image `/etc/group` merge | Check `supplementalGroupsPolicy` and runtime groups |
| Same fsGroup on 2 Pods overwrites files | Concurrency and missing locks/atomicity | Fix app multi-writer design, not just permissions |
| RWO PVC still written by 2 Pods | Co-located on same node and permitted by driver | Switch to RWOP where supported + app synchronization |
| RWOP PVC fails to schedule | CSI/backend/version/attach constraints | Check support, events, topology; don't force RWX unnecessarily |
| CSI driver upgrade alters permission semantics | Changed fsGroupPolicy/delegation/mount options | Regression-test on lab PVC, compare docs/releases |
| Restore breaks app permissions | Backup lost UID/GID/ACLs; files restored as root | Test restores for permissions; run scoped migration |
| Mount unexpectedly read-only | Backend readonly/volumeMount flag/filesystem remount | Inspect Pod spec, CSI events, storage health/quotas |
| Chgrp exposes data to another tenant | Shared GID or broad ACL/other bits | Contain, inventory ownership, revoke access |
| Init chown stalls startup for hours | Recursive metadata I/O on shared volume | Remove startup chown; pre-provision/migrate separately |
| SELinux AVC/AppArmor denial | LSM policy/label blocks despite DAC allow | Inspect audit logs, labels/policies; never disable system-wide |
| Docker bind mount RO yet app needs write | Mount explicitly readOnly | Decide data flow; grant scoped RW lab path if approved |
| Windows/SMB ACL mismatches UID/GID | Server SID/identity mapping | Have storage owner inspect backend ACLs; don't chmod blindly |

### 20.2. Decision Tree Analysis

```mermaid
flowchart TD
  A["Pod cannot read/write volume"]
  B{"Is mount valid and healthy?"}
  C["Check PVC/PV/CSI/events/RO mount/topology"]
  D{"Are process UID/GID/groups right?"}
  E["Check runAsUser/runAsGroup/fsGroup/image groups"]
  F{"Do parent/file modes and ACLs allow?"}
  G["Check stat/namei/getfacl/umask on fixture"]
  H{"Does backend have special semantics?"}
  I["NFS root_squash, SMB ACL, CSI mount group, LSM"]
  J["Evaluate data owner, multi-Pod impact, and migration"]
  K["Fix in sandbox, test allow/deny, roll out"]
  A --> B
  B -->|"No"| C --> J
  B -->|"Yes"| D
  D -->|"No"| E --> J
  D -->|"Yes"| F
  F -->|"No"| G --> J
  F -->|"Yes"| H
  H -->|"Yes"| I --> J
  H -->|"No"| J
  J --> K
```

### 20.3. Specific Steps for "Permission denied"

Recommended sequence:

1. **Error path:** Exact pathname and operation (`open`, `create`, `rename`, `mkdir`, or `unlink`)?
2. **Mount:** Which container? `volumeMount.readOnly`, mount target, and PVC ID?
3. **Process:** `id`/effective UID/GID/groups, init vs. main process, image group merging?
4. **Directory chain:** Traverse/search permissions across every parent directory?
5. **Target inode:** UID/GID/mode/ACL/mask, immutable flags, or readonly filesystem if applicable?
6. **Storage:** NFS/SMB mount options, CSI fsGroupPolicy/delegation, server ACLs, quotas?
7. **Security layers:** SELinux/AppArmor, capabilities, user namespaces?
8. **Concurrency:** File locks/stale handles/races/rename semantics?
9. **Owner-approved fix:** Minimal permission/ACL update, isolated new subdirectory, or app code fix.
10. **Regression:** Test old/new files and impact on other consumer Pods.

If data is missing, report `NEEDS_REVIEW` rather than trying `chmod -R 777`.

### 20.4. Diagnosing Slow Pod Startup

When stuck in `ContainerCreating` for minutes:

- Check Pod events in sandbox, controller/CSI logs supplied by Platform.
- Check volume mount attempts, attach errors, topology/zones, KMS key availability (if encrypted).
- Check PVC/file count (metadata estimates) and old vs. new groups.
- Check `fsGroupChangePolicy` and CSI `fsGroupPolicy`/delegation.
- Benchmark mount latency on a small lab volume rather than recursively querying production data outside a window.
- Separate network storage latency from ownership traversal.
- Consider pre-provisioned permissions, properly scoped OnRootMismatch, and controlled background migrations.

Do not set `startupProbe` to near-infinity to hide mount latency if workload SLOs suffer.

### 20.5. When Shared Data Has Wrong Permissions

If Pod A wrote files with group 24000 and Pod B switched `fsGroup` to 25000:

1. Halt further bulk ownership changes on the share.
2. Record timeline/volume ID, Pod revisions, CSI operations, and process groups.
3. Back up metadata needed for recovery and verify snapshots/backups.
4. Compare before/after ACL/GID mappings and scope of affected files.
5. Consider rolling back or adding scoped ACLs; never open `0777`.
6. Test remediation on a copy/sandbox; cut over only under change approval.
7. Monitor access failures and suspicious reads post-fix.

### 20.6. Safe Logs and Metrics

Metrics to monitor:

- PVC attach/mount latency and failures per driver.
- Kubelet/CSI volume permission change durations (where exposed).
- Pod startup `Pending/ContainerCreating` durations.
- Application file access error rates (without logging file contents).
- NFS/SMB server auth/permission denials and latency.
- Resource pressure: metadata IOPS, inode consumption, file-count growth.
- Data restore success rates, permission regression incidents.
- Unauthorized PVC mounts, Pod securityContext/GID policy drift.

Never demand dumping full `kubectl describe`, container environments, or Secret volumes onto public incident tickets; use sanitized evidence.

## 21. Incident Response for Volume Permission Incidents

### 21.1. Separating Operational Failures from Security Risks

| Category | Indicators | Priority |
|---|---|---|
| Permission outage | Pod fails to start or cannot create files | Restore service and prevent writes to wrong paths |
| Excess privilege | Pod holds a GID letting it read/modify data it doesn't own | Isolate access, investigate data exposure |
| Tampering/corruption | Unexpected writer overwrote files on RWX share | Preserve evidence and data, stop source |
| Storage permission migration failure | Multiple Pods lost access after GID change | Halt migration, evaluate rollback/snapshot |
| Data exfiltration | RCE container read another tenant's share | Incident response, access graph, notifications per policy |
| Availability/resource issue | Chown traversal overloaded backend | Reduce metadata load per runbook, fix startup strategy |

Never label every `EACCES` a security incident, yet never dismiss a Pod **reading more than intended** merely because the app remains healthy.

### 21.2. 10-Step Runbook

1. **Detect:** Alert, app errors, audit log, or user reports missing/wrong data.
2. **Classify:** Availability, confidentiality, integrity, or combined.
3. **Scope:** Namespace, Pod UID/revision, PVC/PV/backend ID, driver, root/mount paths, affected UIDs/GIDs.
4. **Contain:** Restrict unauthorized Pods/identities/mounts per change/incident commander without destructive edits.
5. **Preserve:** Events, ACL/mode/group metadata, audits, PV/backup/snapshot references, inode/file hashes if authorized by owner.
6. **Assess impact:** Do other Pods/tenants share the GID or mount? Do access logs prove reads/writes?
7. **Root cause:** Pod securityContext change, CSI version/delegation, NFS ACL/root_squash, restore, umask, or image group merging.
8. **Remediate:** Scoped ACL/owner fixes on a copy/approved migration; fix manifest/policy/code.
9. **Validate:** Allow/deny matrix, old/new files, backup restore, startup latency, and zero regression on other consumers.
10. **Prevent recurrence:** Key controls, CI/admission gates, storage/GID inventory, alerts, and postmortem.

### 21.3. If a Pod Read Another Tenant's Data

Investigate:

- Do both tenants share the same PVC or backend share?
- Was the attacker process's GID granted via `fsGroup`, `supplementalGroups`, or image `/etc/group`?
- Did server ACLs/permissions permit reads even if the Pod mounted RO?
- Did admission allow a tenant to create a Pod mounting another tenant's PVC?
- Was data returned over HTTP/logs/backups or merely readable?
- Did the container compromise involve hostPath, Docker sockets, or privileged access?

Actions may include revoking access, isolating workloads, rotating related credentials, auditing reads/writes, restoring files, and notifying per policy. **Changing a GID does not un-copy exfiltrated data.**

### 21.4. If a Rollout Mass-Changed Permissions

Never immediately fire off `chown -R` to "put everything back to the old GID." Doing so can:

- Collide with an ongoing migration.
- Cause group churn and corrupt permissions on newly written files.
- Keep hammering backend metadata load.
- Erase forensic traces or alter timestamps.
- Break reads for Pods already switched to the new group.

First determine **who changed what**, the path scope, valid snapshots, and the consumer matrix. Then choose Pod template/driver rollback or a controlled restore/migration.

### 21.5. When Data Integrity Is Suspected Compromised

Multi-writer RWX shares can suffer silent corruption from concurrent writes despite exact modes/ACLs. Evaluate file locks, app transactions, storage coherency, and backup integrity—not just chmod.

For critical data (DB state, financial records, user uploads), require:

- Isolating writers or pausing at the application layer per incident policy.
- Snapshot/evidence preservation before edits.
- Comparing checksums/transaction logs via app/vendor tools.
- Isolated test restore and database integrity verification.
- Re-enabling writers only after root cause, coordination, and permissions are fixed.

### 21.6. What Evidence Is Needed Post-Remediation?

```yaml
# REPORT TEMPLATE CONTAINING NO REAL DATA; DO NOT APPLY.
incident_id: FS-GROUP-LAB-001
affected_dataset: reports-shared-rwx
storage_backend: csi-rwx-nfs-example
affected_workloads:
  - report-producer
  - reports-auditor
old_group: 22000
new_group: 24000
scope: "metadata-and-permission-drift"
root_cause_status: "investigating"
containment: "stopped-unapproved-permission-migration"
evidence:
  - "sanitized-pod-revision"
  - "sanitized-csi-events"
  - "backup-snapshot-reference"
validation:
  - "writer-access-matrix"
  - "reader-deny-write-test"
  - "restore-integrity-check"
owner: "platform-and-data-team"
```

Reports exclude `raw customer files`, Kubernetes Secrets, and credentials; evidence should contain only necessary metadata and appropriately redacted internal paths.

## 22. Fourteen Real-World Scenarios

### Scenario A — Non-Root Pod Cannot Write PVC

App runs as `UID 10001`, PVC root directory is `root:root 0755`. Workload needs to create files yet lacks group write.

**Cause:** Process is not root owner; others have read/traverse only. `fsGroup` can help if the driver and volume support ownership/permission handling.

**Solution:** Check securityContext/CSI policy, test on a lab PVC, provision proper ownership/GID or scoped ACLs. Never add privileged/root or `chmod 777`.

### Scenario B — CSI `fsGroupPolicy: None`

Team sets `fsGroup: 24000` expecting all files to switch to GID 24000; metadata retains old GIDs.

**Possible Cause:** Driver/CSIDriver policy skips kubelet ownership changes; backend has its own mount options/ACLs.

**Solution:** Check CSI driver support/delegation and storage admin permissions. Configure backend/provisioning rather than defaulting to bulk init chowns.

### Scenario C — `OnRootMismatch` Skips Mis-Permissioned Child File

Root `/data` has group 24000 mode 2770, while `/data/legacy/report.csv` has group 31000 mode 0600. Pod uses `fsGroup: 24000` and `OnRootMismatch`.

**Cause:** Root looked compliant, so ownership traversal skipped nested files.

**Solution:** Run scoped metadata scans on a copy, migrate old files with backups and verification; never force every Pod to run chown-R.

### Scenario D — Startup Takes Tens of Minutes

StatefulSet lingers in `ContainerCreating` post-deploy; PVC holds millions of inodes and storage metadata IOPS spike.

**Probable Cause:** Kubelet/CSI permission traversal or mount latency. Never conclude before checking metrics/events.

**Solution:** Inspect `fsGroupChangePolicy`, CSI delegation, and inode count; eliminate recursive operations via pre-provisioned permissions or one-time migration.

### Scenario E — NFS `root_squash` Blocks Init Chown

A root init container runs `chown -R` on an NFS RWX volume and gets `Operation not permitted`.

**Cause:** NFS server squashes client root; group ownership is enforced server-side.

**Solution:** Have the storage owner configure server-side ACL/GID/mount policies; never disable `root_squash` or widen exports as a quick fix.

### Scenario F — New Files Become Group Read-Only

Directory mode `2770`, two writers share group 24000. Writer A creates files with mode `0644`, blocking Writer B from editing them.

**Cause:** Setgid inherits the group, not mode `0660`; app umask or missing default ACL leaves off group write.

**Solution:** Verify app file-creation semantics and scoped umask/ACLs. Test newly created files across writers, not just pre-existing file permissions.

### Scenario G — Reader Group Becomes Share Owner

An auditor needing read-only gets `fsGroup: 24001` on an RWX share owned by producers' GID 24000.

**Risk:** Ownership adjustment can lock out writers or over-privilege the reader.

**Solution:** Use a read-only mount plus server ACL/named group 24001, or replicate a read-only copy; never use fsGroup to flip the whole share's owning group.

### Scenario H — Multiple Pods Share an RWO PVC

Team assumes RWO restricts access to one Pod, yet two Pods on the same node write concurrently and corrupt files.

**Cause:** RWO generally limits mounts per node, not to a single Pod. File coordination is separate.

**Solution:** Use RWOP if CSI supports it and single-Pod access is needed; pair with app locks/vendor-supported DB HA, backups/restores, and admission checks.

### Scenario I — RWX Filesystem Shared Across Tenants

Tenants A and B run Pods in separate namespaces yet share a storage backend and GID 24000; B's image also defines group 24000.

**Risk:** Data exposure/tampering if mounts and ACLs allow; different namespaces do not create filesystem isolation.

**Solution:** Separate tenant volumes/ACLs/backend shares, restrict PVC access and group allowlists, and audit runtime group memberships.

### Scenario J — Undeclared Group Appears in Process

Manifest declares only `fsGroup: 24000`, yet `id -G` in the lab also prints GID 35000.

**Possible Cause:** Group membership from image `/etc/group` merged per cluster/runtime policy.

**Solution:** Check `supplementalGroupsPolicy` availability, image groups, node support, and effective runtime identity; never treat YAML as the entire group set.

### Scenario K — Restored Data Reverts to `root:root`

Backup restore finishes yet PVC files have different UID/GIDs, leaving the non-root app unable to read/write.

**Cause:** Backup tool/filesystem/restore target failed to preserve original ownership/ACLs/mappings.

**Solution:** Verify backup metadata fidelity, restore to an isolated target, run scoped permission migration with snapshots/rollback. Never run uncontrolled recursive chown in production.

### Scenario L — `volumeMounts.readOnly` Mistaken for Immutable Data

Auditor Pod mounts the share RO, yet producer Pods still edit/delete files mid-read.

**Cause:** RO blocks writes **through the auditor's mount only**; it does not block other writers.

**Solution:** If immutability is required, use snapshots, versioning, retention locks, app signing/checksums, and proper access controls—not just a RO mount.

### Scenario M — CSI Upgrade Changes Ownership Semantics

After a driver upgrade, volume groups apply at mount time instead of kubelet recursive mutation; some apps observe different GID metadata.

**Cause:** CSI capabilities/versions can alter how fsGroup is applied; mount options/backend mappings affect what is displayed.

**Solution:** Compare docs/versions, run staging regressions, test actual process access and old/new file permissions, and prepare rollback. Never tweak cluster-wide CSIDriver objects without approval.

### Scenario N — Privileged Init Container Triggers Data Leak

To fix `Permission denied`, a team adds a root init container mounting all of `/shared` and running `chmod -R 777`. Other workloads begin reading restricted data.

**Cause:** Workaround bypassed data classification, least privilege, and ACL design, turning data world-readable/writable.

**Solution:** Halt rollout, assess data access exposure, preserve logs/permission evidence, restore ACLs via copy/maintenance, separate groups/volumes, and add CI rules blocking recursive permission fixes.

## 23. Fifteen Self-Assessment Exercises

### Exercise 1 — Distinguish Identity Fields

Given:

```yaml
securityContext:
  runAsUser: 10001
  runAsGroup: 10002
  supplementalGroups: [24001]
  fsGroup: 24000
```

Describe primary GID, supplementary groups, and `fsGroup`'s role for processes vs. volumes; explain why you cannot assume every file's owning group is 24000. When can image `/etc/group` inject additional groups?

### Exercise 2 — DAC Permissions and Parent Paths

Process UID 10001, groups `{10002, 24000}`. Paths:

```text
/data/         0700  owner UID=15000, GID=24000
/data/file     0660  owner UID=15000, GID=24000
```

Can the process read/write the file under standard DAC? Why? If `/data` changes to `2770`, how does the answer change when mounted RW with no ACL/LSM denials?

### Exercise 3 — Setgid and umask

Directory `/reports` has mode `2770`, GID 24000. Writer A creates `0644`, while Writer B in the same group needs to write.

1. Does the file inherit the GID?
2. Does Writer B have group write?
3. Which umask helps yield `0660` when the app requests base mode 0666?
4. If the app explicitly creates `0600`, can umask fix it?
5. How do default ACLs help, and what is the mask risk?

### Exercise 4 — OnRootMismatch

Volume root has the right GID/mode, while a legacy file has mode `0600` owned by an old group. Under `fsGroupChangePolicy: OnRootMismatch`, explain how traversal can be skipped, how to inspect non-destructively, and how to plan migration. Do not default to `chown -R`.

### Exercise 5 — Always and Millions of Inodes

A PVC holds 2.5 million files and every Pod rollout suffers startup delays. Draft a plan inspecting CSI delegation, `fsGroupPolicy`, inode counts, `OnRootMismatch`, and pre-provisioned permissions. Define metrics and rollout stop conditions.

### Exercise 6 — CSI Policy

Explain the differences between:

- `CSIDriver.spec.fsGroupPolicy: None`.
- `ReadWriteOnceWithFSType`.
- `File`.
- CSI `VOLUME_MOUNT_GROUP` delegation.

State why `fsGroupChangePolicy` might not control the driver and why you must not edit live `CSIDriver` objects just to test.

### Exercise 7 — RWO and RWOP

Two Pods on the same node mount an RWO PVC. The team claims "single writer guaranteed." Analyze RWO's limitations, when RWOP fits, and why app-level concurrency/DB support matters even when group permissions are right.

### Exercise 8 — RWX Shared Volumes and Tenants

Tenants A and B share one GID on an RWX share. Do the following:

1. Map the trust boundary and access matrix.
2. Propose splitting PVCs or using ACLs/per-tenant directories with clear owners.
3. Identify admission/RBAC needed to stop Pods from mounting out-of-scope volumes.
4. Assess implicit image groups and `fsGroup` collisions.
5. Describe how to audit unauthorized reads without dumping file contents.

### Exercise 9 — NFS `root_squash`

A root init container tries `chown` on NFS and hits `Operation not permitted`. Write diagnostic steps across kubelet, CSI, and NFS server, explain why disabling `root_squash` is unwise, and outline server-side group/ACL pre-provisioning by the storage owner.

### Exercise 10 — SMB/CIFS and UID/GID Mapping

A process reports `id -G` includes 24000, yet files on an SMB mount show owner GID 5000 and writes fail. List what information you need from the driver, CIFS mount options, and server-side Windows ACLs. Why is `fsGroup: 24000` insufficient to draw conclusions?

### Exercise 11 — Comparing Docker `group_add`

Write a Compose example with:

- `user: "10001:10001"`.
- `group_add: ["24000"]`.
- Read-only bind mount of a lab host path.
- Read-only rootfs and dropped capabilities.

Explain what changes inside the process and what **does not** automatically change on the host filesystem. Connect this to user namespaces/rootless ID mapping.

### Exercise 12 — Reader-Only Pod

An auditor needs only to read shared reports. Design:

- Read-only volume mount.
- Reader identity with matching group/ACLs.
- Avoiding a new `fsGroup` if that risks altering the shared volume's owning group.
- Tests proving the reader reads old/new files yet cannot write.
- Rollback path if a restore shifts permissions.

### Exercise 13 — Python Lab

Using `fs_group_dac_lab.py`:

1. Verify owner precedence.
2. Change `shared_file.mode` to `0640` and explain why write is blocked.
3. Add GID 31000 and explain why the `0600` file still blocks group access.
4. Explain why a RO mount blocks DAC-allowed writes.
5. List at least five real-world controls the script **does not** model.

### Exercise 14 — Permission Migration Procedure

An RWX volume has 900,000 files and three consumers. The owner proposes changing GID 22000→24000. Write a 5-phase plan: inventory/backup, pilot, cutover, verification, retire/rollback. Require an owner/GID/ACL table for old/new files and RTO/restore tests.

### Exercise 15 — Production Approval Report

You are reviewing an app consisting of:

- A two-replica Deployment both writing reports.
- A read-only auditor Job.
- An NFS CSI driver with NFS `root_squash`.
- An RWX PVC storing two tenants' data.
- A legacy init container running `chown -R` on every startup.

Draft a security review covering:

1. Threat model and classification.
2. UID/GID/ACL/mount matrix for all three workloads.
3. CSI/kubelet fsGroup management and group delegation conditions.
4. Impact of shared groups on tenant isolation.
5. Performance/availability impact of recursive chown.
6. Architectural recommendations splitting PVCs/ACLs and single/multi-writer coordination.
7. Sandbox verification / read-only evidence steps.
8. Backup/restore/migration/rollback plan.
9. CI/admission rules and exception owner/expiry.
10. Justified release verdict: `BLOCK`, `NEEDS_REVIEW`, or `PASS`.

**Grading criteria:** Never recommend `chmod 777`/privileged/disabling NFS `root_squash` as a general fix; never treat `fsGroup` as tenant isolation.

## 24. Review and Operations Checklist

Use this checklist for **each dataset/volume and every consumer Pod**. Mark `N/A` only with rationale; `UNKNOWN` is insufficient for PASS. Never execute a production permission migration simply because a checkbox is ticked.

### 24.1. Assets, Owners, and Trust Boundaries

- [ ] Volume/PVC ID, data owner, classification, and retention identified.
- [ ] All Pods/controllers/containers capable of mounting the volume inventoried.
- [ ] Writers, readers, admins, and tenants needing isolation clearly separated.
- [ ] Pod creation/RBAC/admission reviewed to block unauthorized Pods from mounting the PVC.
- [ ] Shared RWX used only when consumers share a compatible trust boundary.
- [ ] Single shared GID never merges tenants requiring isolation.
- [ ] Old data, new data, snapshots, backups, and migrations accounted for.
- [ ] Auditing/traceability in place for sensitive read/write operations where needed.

### 24.2. Linux UID/GID and Process Identity

- [ ] `runAsUser` is a valid, least-privilege UID compatible with the image.
- [ ] Primary `runAsGroup` GID is justified and assigned an owner.
- [ ] `supplementalGroups` contains only required groups.
- [ ] `fsGroup` placed at Pod-level `spec.securityContext` when needed.
- [ ] No "org-wide standard fsGroup" applied blindly across different data trust domains.
- [ ] Effective process groups verified in a sandbox, not just read from YAML.
- [ ] Implicit image `/etc/group` entries and `supplementalGroupsPolicy` support evaluated.
- [ ] Numeric UID/GIDs consistently managed across nodes/containers/backends.
- [ ] Never use privileged/root/DAC override/arbitrary chown-R to bypass permission issues.

### 24.3. Filesystem, ACLs, and File Creation

- [ ] Directory owner/GID/mode and all parent traverse permissions verified.
- [ ] File owner/GID/mode checked across both existing and newly created files.
- [ ] Setgid directories scoped properly; understood they do not force group write on new files.
- [ ] Application umask/file creation modes tested.
- [ ] ACLs/default ACLs and masks reviewed where supported by the backend.
- [ ] Read-only groups never granted write bits as an error workaround.
- [ ] Writer groups hold needed create/rename/delete permissions per workflow.
- [ ] Full file path/traversal from volume root to target verified.
- [ ] No unjustified world-writable/world-readable data.
- [ ] Read-only mounts used for non-writing consumers without confusing them with immutable backends.

### 24.4. Kubernetes Volumes and CSI

- [ ] PVC/PV/StorageClass/CSI driver/version and filesystem type recorded.
- [ ] `Filesystem` vs. raw `Block` volume mode distinguished.
- [ ] RWO/RWOP/RWX/ROX access mode semantics understood accurately.
- [ ] CSI `fsGroupPolicy` verified: `ReadWriteOnceWithFSType`, `File`, or `None`.
- [ ] CSI `VOLUME_MOUNT_GROUP` delegation assessed where supported by the driver.
- [ ] `fsGroupChangePolicy` expected to apply only on eligible volumes/paths.
- [ ] Verified `OnRootMismatch` does not leave mis-permissioned nested files after restores.
- [ ] Never assume Secret/ConfigMap/emptyDir/hostPath match CSI PVCs.
- [ ] NFS `root_squash`, export ACLs, ID mapping, and SMB mount options checked.
- [ ] Host/node user namespaces, SELinux/AppArmor, and storage permissions aligned.
- [ ] Never modify cluster-wide CSIDriver/StorageClass settings just to debug one app error.

### 24.5. Shared Writers and Performance

- [ ] Data owner approves shared writers; app implements locking/transactions.
- [ ] RWX backend provides atomicity/coherency needed by the workload.
- [ ] Never scale databases on shared data directories without vendor support.
- [ ] Group ownership does not flip back and forth between Pods A and B during rollouts.
- [ ] Inode count/metadata IOPS/startup latency baselined for large PVCs.
- [ ] Recursive chown/chmod avoided in standard init containers.
- [ ] Pilot/backup/rollback plan prepared before altering `fsGroup` or ACLs on large volumes.
- [ ] Old/new files, writer/reader allow/deny, and data integrity verified.
- [ ] Alerts active for mount delays, access failures, and inode/storage pressure.

### 24.6. Docker/Host Comparison

- [ ] Bind mount sources verified as explicit paths, not ambiguous locations.
- [ ] Docker `user`/`group_add` and host UID/GID mappings understood.
- [ ] Docker rootless/userns remapping factored into bind mount permissions.
- [ ] Bind mounts set `read_only` when consumers do not need write access.
- [ ] Host root, runtime sockets, and storage admin paths not mounted unnecessarily.
- [ ] Never assume Docker `group_add` alters host filesystem ownership.
- [ ] Host/filesystem encryption, backups, and access controls reviewed separately.

### 24.7. CI/CD, Admission, and Verification

- [ ] Helm/Kustomize rendered production manifests scanned.
- [ ] Pod-level and container-level securityContext paths match schema.
- [ ] GID allowlists bound to data owner/tenant, never arbitrary global allows.
- [ ] Volume mounts/paths/RO flags cross-checked against PVC ownership.
- [ ] Rules block recursive permission fixes lacking approved exceptions.
- [ ] Data-backed evidence from storage/CSI owners supplements static YAML checks.
- [ ] Sandbox tests cover group membership and file metadata.
- [ ] Diagnostics never print user data, Secrets, or credentials.
- [ ] Exceptions record owner/approver/expiration and review conditions.
- [ ] Post-deploy drift detection tracks Pod GIDs/mounts/CSI behavior.

### 24.8. Backup/Restore and Incident Response

- [ ] Backup/restore preserves file owner/GID/mode/ACLs as required.
- [ ] Isolated snapshot/restore tests verified permissions.
- [ ] Runbooks ready for mistaken bulk chown, post-restore read failures, and data leaks.
- [ ] Confidentiality/tampering incidents distinguished from ordinary outages.
- [ ] Never run `chmod -R 777`/`chown -R` in production as an emergency fix.
- [ ] Data integrity/lock/transaction checks enforced for RWX multi-writers.
- [ ] Forensic evidence and access logs protected without copying raw data externally.
- [ ] Rollback plans also check permissions of files created post-migration.

### 24.9. Release Decision Matrix

| Verdict | Condition | Action |
|---|---|---|
| **BLOCK** | Shared GID exposes tenant data, privileged/chmod777, or unbacked-up migration | Do not deploy; fix architecture/permissions |
| **NEEDS_REVIEW** | Unknown CSI fsGroup semantics, NFS ACLs, effective groups, or old files | Assign owner and require evidence |
| **CONDITIONAL_APPROVAL** | Narrow, risk-accepted, time-bound exception with compensating controls | Monitor, track expiry, and remediate |
| **PASS_CONFIG** | Manifest and static policy pass | Verify CSI/backend/runtime |
| **PASS_RUNTIME** | Allow/deny, old/new files, mount behavior, and startup pass in sandbox | Verify migration/backup/availability |
| **PASS_OPERATIONAL** | Consumers, backups, restores, performance, and audits pass | Release under change control |

A `Running` Pod or `Bound` PVC **does not** equal `PASS_RUNTIME`. A matching `id -G` alone does not prove old/new file permissions or tenant isolation pass.

## 25. Frequently Asked Questions

**1. What is `fsGroup`?**

It is a group ID declared in Pod `securityContext` that contributes to process group membership and can affect ownership/permissions on certain mounted volumes depending on volume/CSI/kubelet semantics.

**2. Is `fsGroup` the same as `runAsGroup`?**

No. `runAsGroup` sets the process's primary GID; `fsGroup` relates to volume access and can trigger volume ownership/mount-group handling. Both may be needed, and they do not replace each other.

**3. When setting `fsGroup: 24000`, do all files on the PVC become group 24000?**

Not guaranteed. It depends on driver/volume support, delegation, `fsGroupPolicy`, `fsGroupChangePolicy`, backend permissions, and existing files.

**4. Does every Pod need `fsGroup`?**

No. Pods with no writable volumes or storage already provisioned with suitable access models may not need it. Unnecessary groups create risk if numeric GIDs collide across trust domains.

**5. Why does a non-root Pod still get Permission denied on a PVC?**

Process UID/GID may not match directory/file owner/group, or group write/traverse bits, ACLs, LSMs, mounts, or backend rules deny access. Running non-root does not automatically fix volume ownership.

**6. Can `fsGroup` replace `chmod 777`?**

Do not frame it that way. `fsGroup` supports least-privilege group permissions on compatible volumes, whereas `chmod 777` opens access broadly. Pick justified owner/GID/mode/ACLs and test.

**7. Does `fsGroupChangePolicy: Always` guarantee every file gets fixed permissions?**

Not on all volumes/CSI backends. It governs kubelet's ownership handling path where supported; delegation, `fsGroupPolicy: None`, or remote servers behave differently.

**8. What does `OnRootMismatch` mean?**

Kubelet recurses only if the volume root fails its ownership/permission check on supported paths. It speeds up startups yet can skip mis-permissioned nested files if the root already matches.

**9. Does `OnRootMismatch` optimize NFS/CSI delegation?**

Not automatically. When a CSI driver handles groups at mount time or an NFS/SMB backend decides permissions, this flag may not control that step.

**10. Where does `CSIDriver.spec.fsGroupPolicy` live?**

On the cluster-scoped `CSIDriver` resource, not on individual PVCs or Pods. Common values are `ReadWriteOnceWithFSType`, `File`, and `None`.

**11. What is `VOLUME_MOUNT_GROUP`?**

A CSI node service capability letting the CSI driver apply mount groups for `fsGroup` itself. When delegation applies, kubelet skips recursive ownership changes; verify driver support/version.

**12. Why does recursive chown make Pods start slowly?**

Large directory trees involve vast numbers of inodes/metadata operations that filesystems or NFS servers must stat/update, causing I/O and latency spikes. Use pre-provisioned ownership, one-time migrations, or suitable policies.

**13. Should we add a root init container to run `chown -R` on every startup?**

Not by default. It can impact multiple Pods/shared datasets, introduce privilege risks, cause downtime, fail on NFS `root_squash`, and trigger permission churn. Isolate migrations into separate backed-up changes with rollback.

**14. Why isn't a setgid directory enough for two writers to edit each other's files?**

Setgid propagates the directory's GID to new files, yet file modes depend on app/umask/ACLs. Mode `0644` is not group-writable even with the right GID.

**15. Does umask `0007` always create `0660` files?**

If an app requests base mode `0666` with no ACL or chmod override, typically `0660` results. If the app requests `0600` or filesystem semantics differ, umask never adds bits.

**16. Can default ACLs replace `fsGroup`?**

In some systems, yes. ACLs grant distinct permissions across multiple groups, yet require backend support, mask/inheritance management, and migration planning. Never treat ACLs as a universal switch.

**17. Why do UID/GID inside images only matter as numbers?**

Filesystems store numeric owners/groups; a name like `app` can map to different GIDs across images. NFS/SMB/idmapping and user namespaces can also shift mappings.

**18. How does NFS `root_squash` affect things?**

The NFS server maps client root to an unprivileged identity, causing `chown` from a root container to fail. Use server-side ACL/GID policies; never disable `root_squash` just to bypass errors.

**19. Does `fsGroup` apply to SMB shares?**

Outcomes depend on the CSI/SMB driver, mount options, UID/GID/SID mapping, and server ACLs. Never extrapolate ext4/NFS behavior to SMB.

**20. Does `ReadWriteOnce` restrict a volume to a single Pod?**

Not strictly. RWO is primarily a node/backend access mode; multiple Pods on the same node can mount it. Use `ReadWriteOncePod` when single-Pod mounting is required and driver-supported.

**21. Does `ReadWriteMany` guarantee data safety with multiple writers?**

No. It permits RW mounts from multiple nodes per backend support; apps still need locking/transactions/atomicity and verified storage coherency.

**22. Does `ReadWriteOncePod` replace permissions/ACLs?**

No. RWOP limits Pods mounting RW where supported, whereas containers/processes inside the Pod and storage admins still follow their configured permissions.

**23. Does `volumeMounts.readOnly: true` make data immutable?**

No. It blocks writes through that mount, while other writers or backend admins can still modify data. Use snapshots, versioning, and retention locks for immutability.

**24. Can multiple tenants share one `fsGroup`?**

Only if they genuinely share the same trust domain and group permissions are reviewed. If isolation is needed, separate volumes/ACLs/identities instead of merging GIDs.

**25. Does `subPath` automatically isolate data?**

No. It mounts a subpath without creating ACLs or blocking alternate mounts; protect resource access and filesystem permissions separately.

**26. Why does `id -G` include a GID not listed in Pod YAML?**

In setups using group merging, extra groups can come from the image's `/etc/group`. `supplementalGroupsPolicy: Strict` can control this on supported versions/nodes; verify at runtime.

**27. Can `fsGroup` be placed in container `securityContext`?**

No, per the Kubernetes Pod schema: `fsGroup` is a Pod-level `spec.securityContext.fsGroup` field. Container-level `runAsUser`/`runAsGroup` can override process identity fields.

**28. Does `fsGroup` affect Kubernetes RBAC?**

No. ServiceAccount/RBAC governs Kubernetes API authorization; `fsGroup` governs Linux/runtime group identity and volume permissions.

**29. Does `fsGroup` encrypt PVC data?**

No. Encryption at rest belongs to the storage/filesystem/KMS/app layers; `fsGroup` governs access once mounted.

**30. Why might file reads still fail despite having the right group?**

Missing `r/x` bits on the file or parent directories, ACL masks, read-only/deny mount policies, LSMs, or backend permissions. Check the full path and actual process identity.

**31. Can `chmod -R 777` be used as a quick fix for permission errors?**

No. It opens uncontrolled read/write/execute access, risks exposing other tenants' data, and breaks integrity. Apply minimal owner/GID/ACL fixes through an owned, tested workflow.

**32. How should Permission denied after a restore be handled?**

Verify whether backup/restore preserved UID/GID/mode/ACLs, CSI mappings, parent paths, and app identity; test recovery on a copy and run a scoped permission migration with rollback.

**33. New files get a different group despite `fsGroup` being set—why?**

Check setgid directories, app primary GID, umask, filesystem inheritance, CIFS/NFS mount mappings, and CSI handling. `fsGroup` does not force new file groups/modes uniformly across every backend.

**34. How can `fsGroup` be verified without reading sensitive data?**

Use field-targeted `kubectl get ... -o jsonpath`, `id` inside a sandbox Pod, and `stat`/`getfacl` on dummy files. Never `cat` databases/Secrets or dump full manifests holding credentials.

**35. Do Running Pod and Bound PVC prove `fsGroup` is working?**

No. You need process group evidence, backend support verification, file access tests (old/new, writer/reader, RO/RW), and CSI logs/performance checks.

**36. What is the best approach to choosing a group for a shared volume?**

Define the data owner, trust boundaries, consumer matrix, stable numeric GIDs/ACLs, storage backend semantics, umask/setgid, and lifecycle/backups upfront; then select `fsGroup` or an ACL/provisioning solution and verify in a sandbox.

## 26. References and Further Reading

The resources below assist cross-checking by **Kubernetes version**, Linux kernel, CSI driver, filesystem/NFS/SMB backend, and runtime. Consult release notes for your specific cluster/storage before relying on any field. This guide does not claim uniform support across all platforms.

### 26.1. Kubernetes Pod SecurityContext and Volume Permissions

- [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `runAsUser`, `runAsGroup`, `fsGroup`, `fsGroupChangePolicy`, `supplementalGroupsPolicy`, volume permissions, and CSI delegation.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Pod privilege controls; does not replace fsGroup/backend ACLs.
- [Kubernetes — Managing Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): Kubernetes API identity distinct from process UID/GID.
- [Kubernetes — Kubernetes API Overview](https://kubernetes.io/docs/reference/using-api/): API resources/fields and schema validation.
- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): admission and policies.
- [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/): CEL validation per Kubernetes version.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): who can create Pods/PVCs, not filesystem ACLs.

### 26.2. Kubernetes PVs, PVCs, CSI, and Shared Storage

- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): RWO/RWOP/RWX/ROX access modes, PV/PVC lifecycle, and volumeMode.
- [Kubernetes — Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/): provisioners, parameters, and reclaim policies.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/): emptyDir, hostPath, Secret, ConfigMap, projected, and CSI-related volumes.
- [Kubernetes — CSI](https://kubernetes-csi.github.io/docs/): CSI driver capabilities, node publishing, and mount semantics.
- [Kubernetes — CSIDriver API](https://kubernetes.io/docs/reference/kubernetes-api/config-and-storage-resources/csi-driver-v1/): `spec.fsGroupPolicy` and driver metadata.
- [Kubernetes — Volume Snapshots](https://kubernetes.io/docs/concepts/storage/volume-snapshots/): backup/clone considerations.
- [Kubernetes — StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/): stateful storage and update strategies.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): Pod templates/rollouts.

### 26.3. Linux, ACLs, NFS, and Docker

- [Linux man-pages — chmod(2)](https://man7.org/linux/man-pages/man2/chmod.2.html): mode bits and chmod.
- [Linux man-pages — stat(2)](https://man7.org/linux/man-pages/man2/stat.2.html): inode metadata, UID/GID/mode.
- [Linux man-pages — umask(2)](https://man7.org/linux/man-pages/man2/umask.2.html): impact on file creation.
- [Linux man-pages — credentials(7)](https://man7.org/linux/man-pages/man7/credentials.7.html): process UID/GID and supplementary groups.
- [Linux man-pages — acl(5)](https://man7.org/linux/man-pages/man5/acl.5.html): ACLs, effective masks, and inheritance.
- [Linux man-pages — exports(5)](https://man7.org/linux/man-pages/man5/exports.5.html): NFS exports, `root_squash`, and server permissions.
- [Docker Engine — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host paths and read-only mounts.
- [Docker Engine — Volumes](https://docs.docker.com/engine/storage/volumes/): named volumes/volume drivers.
- [Docker Compose — Services](https://docs.docker.com/reference/compose-file/services/): `user`, `group_add`, `volumes`, `read_only`, and `security_opt`.
- [Docker Engine — Rootless mode](https://docs.docker.com/engine/security/rootless/): engine privileges and user namespaces.

### 26.4. Security and Policy-as-Code

- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): container/host/storage/runtime threat model.
- [CIS Kubernetes Benchmark](https://www.cisecurity.org/benchmark/kubernetes): security configuration reviews.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html): runtime isolation, volume/security reviews.
- [OWASP Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html): container privilege and host access.
- [Open Policy Agent](https://www.openpolicyagent.org/docs/latest/): policy-as-code and evaluation.
- [Kyverno](https://kyverno.io/docs/): Kubernetes policy enforcement.
- [OPA Gatekeeper](https://open-policy-agent.github.io/gatekeeper/website/docs/): admission policies, constraints, and exceptions.

### 26.5. Key Distinctions to Remember

| Common Misconception | Accurate Understanding |
|---|---|
| `fsGroup` = primary GID | `runAsGroup` is primary GID; fsGroup adds a group used for volumes |
| `fsGroup` always chowns every PVC | Depends on volume, CSI policy/delegation, mount backend, and change policy |
| `OnRootMismatch` fixes all bad files | A compliant root can skip unfixed nested files |
| `fsGroupPolicy None` = no volume access | Only means kubelet skips ownership management; backend/ACLs still govern access |
| `RWO` = single Pod | RWO is generally node-scoped; RWOP targets single Pod where supported |
| `RWX` = safe for multiple writers | Still needs application locking/transactions/consistency |
| Setgid dir = all files 0660 | File modes still depend on app/umask/default ACLs |
| Non-root = safe volume reads | UID/GID/ACLs/mount paths can still grant overly broad access |
| Read-only mount = immutable data | Other writers can still modify data |
| One shared GID = tenant isolation | A shared GID is a shared trust domain, not isolation |
| `supplementalGroups` is the entire group list | Image group merging can inject extra GIDs depending on version/policy |
| Running/Bound = security PASS | Requires file/mount/backend tests and data owner review |

## Summary

**`fsGroup` is an essential tool for helping non-root Pods access volumes via group permissions, yet it can also trigger data leaks, access outages, or slow startups.** Process UID/GID/supplementary groups are only part of the picture: actual read/write rights depend on filesystem owner/mode/ACLs, parent directories, setgid/umask, read-only mounts, LSMs, user namespaces, and CSI/storage backends.

**For shared PVCs**, explicitly define readers/writers, stable numeric GIDs, whether the application supports concurrent writes, and how tenants are isolated. `ReadWriteMany` does not replace locking, `ReadWriteOnce` does not guarantee a single Pod, `fsGroupChangePolicy: OnRootMismatch` can skip mis-permissioned nested files, and CSI delegation or NFS/SMB can make ownership behave differently from local filesystems.

The right DevSecOps workflow is **inventory volumes/consumers and data owners → design minimal UID/GID/ACLs → verify CSI semantics → test old/new files in a sandbox → assess performance and backup/restore → enforce CI/admission policies → roll out with rollback → audit and detect drift**. Never resolve `Permission denied` by opening `0777`, enabling privileged mode, or running `chown -R` on an unapproved production share. Security conclusions must rest on **effective permissions, data-sharing bounds, and recoverability**, not a single YAML field.
