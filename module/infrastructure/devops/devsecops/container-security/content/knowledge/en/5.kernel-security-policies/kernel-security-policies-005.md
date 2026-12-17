# SELinux, security labels, and volume access

> **Module:** DEVSECOPS_CONTAINER_SECURITY — container security across build, distribution, and workload operation.  
> **Chapter:** Kernel security policies  
> **Topic:** SELinux, security labels, and volume access  
> **Focus:** how SELinux decides whether a container process may read/write a volume, why valid Unix permissions can still be denied, how to design labels, and safe debugging on Docker/Kubernetes.

## 1. Learning objectives

In Linux, a container can run as the right UID, own the target directory, and still encounter `Permission denied` when reading or writing a volume. The cause may come from **SELinux**: the kernel checks not only file ownership but also the **security labels of both the process and the resource**, evaluated against the active policy.

After this lesson, learners will be able to:

1. Distinguish Discretionary Access Control **DAC** (UID/GID, `rwx` permissions, ACLs) from SELinux Mandatory Access Control **MAC**.
2. Read and explain `user:role:type:level` labels; identify **process domain**, **file type**, and **MLS/MCS level**.
3. Explain how **Type Enforcement (TE)** and **MCS categories** affect a container's ability to access volumes.
4. Distinguish the three states **Enforcing**, **Permissive**, and **Disabled**, and how to inspect the actual state.
5. Explain the difference between Docker/Podman bind mount **`:z` and `:Z`**, along with the consequences of relabeling host data.
6. Distinguish **bind mounts**, **named volumes**, **emptyDir/PVC/CSI volumes**, and **`hostPath`**, along with applicable SELinux conditions.
7. Read Kubernetes `securityContext.seLinuxOptions`, and distinguish SELinux labels from `runAsUser`, `fsGroup`, `readOnlyRootFilesystem`, and `volumeMounts.readOnly`.
8. Read an **AVC denial** record, identifying subject, object, permission, class, enforcement status, and plausible causes.
9. Practice observing and testing mounts **on dedicated lab paths**, verifying permissions, labels, and results without disabling SELinux globally to bypass errors.
10. Design workflows for hardening, monitoring, volume incident handling, and exception governance in DevSecOps.

**Key takeaway:** *container isolation is more than PID namespaces and a non-root user*. When a Linux host runs SELinux in enforcing mode with an appropriate policy, SELinux serves as a kernel layer restricting which resources a compromised process can still access. Nevertheless, SELinux does not replace image/kernel patching, secret protection, RBAC, NetworkPolicy, or container runtime permissions.

## 2. Practical problem: right UID, yet unable to write to volume

Suppose the `upload-api` service runs in a container with UID 10001, mounts host directory `/srv/uploads` at `/uploads`, and needs to create new files for image processing. The administrator has verified the directory grants write permissions for that UID/GID, yet the app still receives:

```text
open /uploads/item.tmp: permission denied
```

At least **four groups of causes** must be separated:

| Control layer | Question to verify | Example |
|---|---|---|
| **DAC** | Do UID/GID, ACLs, and directory permissions allow write/search? | Directory owned by a different UID, mode `0755` |
| **Mount** | Is the volume mounted read-only, filesystem read-only, or backend failing? | `readOnly: true`, bind `:ro`, NFS export |
| **SELinux MAC** | Does policy allow the process label and file label to interact? | `container_t` denied writing to a file typed `user_home_t` |
| **Runtime environment** | Do user namespace mappings, mount namespaces, CSI drivers, or other policies interfere? | UID mapping, volume permissions, storage driver |

The final error displayed to the app can look identical. Changing mode to `777` will not fix an **SELinux denial**; conversely, fixing an SELinux label will not let a user lacking DAC permissions write.

### 2.1. Two-gate control model

```mermaid
flowchart TD
    A["Container process wants to read/write volume file"] --> B["Check path, mount, DAC/ACL, and kernel conditions"]
    B --> C{"Do these conditions allow it?"}
    C -->|"No"| X["Denied, investigate DAC/mount"]
    C -->|"Yes"| D["SELinux: subject label + object label + permission + policy"]
    D --> E{"Does MAC policy allow it?"}
    E -->|"No in Enforcing"| Y["Denied, may emit AVC audit"]
    E -->|"Yes"| Z["Operation can proceed"]
```

This diagram is conceptual; inside the kernel there are multiple checks and exact ordering depends on the execution path. A successful access must satisfy **all** relevant conditions. Therefore, never inspect just one layer and conclude a boundary is safe.

## 3. What is SELinux?

### 3.1. Security-Enhanced Linux and MAC

**SELinux (Security-Enhanced Linux)** is a Linux Security Module (LSM) implementing **Mandatory Access Control**. SELinux policy is used by the kernel to decide whether an action by a subject on an object is permitted.

- **Subject** is typically a process, carrying a **security context**.
- **Object** can be a file, directory, socket, filesystem object, or other kernel-labeled/controlled resource.
- **Policy** describes allowed relationships across domains/types/permissions/levels.
- **Kernel** enforces the control even when a process runs as UID 0, provided that process sits in a confined domain.

SELinux governs non-volume actions too; this lesson focuses on **container data access**, where label mismatches frequently cause common failures.

### 3.2. Distinguishing SELinux from AppArmor, seccomp, and namespaces

| Mechanism | Question answered | Does it replace SELinux? |
|---|---|---|
| **SELinux** | Which domain/label may act on which resource type, with which permission? | The mechanism under study |
| **AppArmor** | Profile/path-based policy restricting permitted process behaviors | Another MAC option; different policy representation |
| **Seccomp** | Which system calls may the process execute? | Does not fully govern process-label ↔ file-label relationships |
| **UID/GID + DAC/ACL** | What are identity and permissions by owner/group/others? | Must be satisfied alongside MAC |
| **Namespaces** | Which mount/process/network/user namespaces does the process see? | Does not automatically govern every mounted file |
| **Cgroups** | How much CPU/RAM/PIDs may the workload consume? | Does not decide file access |
| **User namespace/rootless** | How container UID/GID map to host and daemon privileges | Does not create SELinux allow rules |
| **NNP** | Can `execve()` grant new privileges? | Does not decide whether a process can write a file type |

**Example:** a `container_t` process running as UID 0 with matching capabilities can still be blocked by SELinux from writing to a file carrying an out-of-policy label. Conversely, if a process lacks DAC write permission, an SELinux allow rule **does not grant** DAC permission in its place.

### 3.3. Why SELinux matters for DevSecOps

- Limits the scope of files/volumes an RCE-compromised application can reach.
- Separates workload data even when sharing a host kernel and using bind-mounted directories.
- Helps detect out-of-policy **file access paths** via audit/AVC events.
- Forces pipelines/deployments to explicitly specify volume, data, and runtime policy requirements.
- Strengthens **defense in depth** alongside non-root, capabilities, seccomp, signed images, SBOMs, registries, and runtime monitoring.

**Do not view SELinux as "absolute protection against container escape."** Kernel bugs, broad granted privileges, daemon sockets, Kubernetes tokens, loose policies, or disabled SELinux still introduce risk.

## 4. Structure of an SELinux security label

### 4.1. `user:role:type:level`

A security context typically has the form:

```text
SELinux user : role : type/domain : MLS/MCS level
  system_u   : system_r : container_t : s0:c123,c456
```

For files/volumes, an illustrative example:

```text
system_u:object_r:container_file_t:s0:c123,c456
```

Type and category names in examples are **illustrative of common container policies**. Actual names vary across distros, `container-selinux` versions, runtimes, and custom policies.

| Component | Meaning | How to read during investigation |
|---|---|---|
| SELinux **user** | Identity within SELinux, not necessarily matching Linux UID | `system_u`, `unconfined_u` per policy |
| **Role** | Role in the SELinux model, involved in domain transition constraints | `system_r` common on system processes; `object_r` on files |
| **Type / domain** | Central component of Type Enforcement | `container_t` for process, `container_file_t` for object as examples |
| **Level** | Sensitivity level and category set (MLS/MCS) | `s0` or `s0:c123,c456` |

For container workloads, prioritize examining **type/domain** and **level/categories**. However, do not ignore user/role if investigating policies with role- or MLS-based constraints.

### 4.2. Process domain and file type

In SELinux Type Enforcement:

- **Domain** is the type used for subjects/processes.
- **File type** is the type attached to files/directories/sockets/objects.
- Policy dictates whether a domain can exercise permissions like `read`, `write`, `create`, `search`, `getattr`, `append`, or `execute` against the corresponding object class.

Model example:

```text
Process: system_u:system_r:container_t:s0:c123,c456
File A:  system_u:object_r:container_file_t:s0:c123,c456
File B:  unconfined_u:object_r:user_home_t:s0
```

The host container policy may permit the process to read File A while denying operations on File B. Do not treat those two type labels as guaranteeing an outcome without knowing the **active policy and DAC state**.

### 4.3. MCS categories help separate workloads

**MCS (Multi-Category Security)** is commonly used by container runtimes to add boundaries between containers sharing the same domain/type.

Example:

| Workload | Illustrative process label | Private volume label |
|---|---|---|
| A | `container_t:s0:c101,c202` | `container_file_t:s0:c101,c202` |
| B | `container_t:s0:c303,c404` | `container_file_t:s0:c303,c404` |
| Shared volume | Policy/runtime dependent | Correspondingly permitted shared label |

Both processes share type `container_t`, yet belong to **different category sets**. MCS policy can prevent workload A from accessing resources meant only for B even when the file type is designated for containers.

**Key takeaway:** a category is not a path; it is part of a security label used by kernel/policy for isolation. Numbers like `c101,c202` are examples, not values to manually assign to every Pod.

### 4.4. How MLS differs from MCS

- **MLS (Multi-Level Security):** hierarchical sensitivity levels and categories, with rules governing information flow per MLS policy.
- **MCS:** typically uses categories to partition data/object compartments at the same sensitivity, especially in common container models.

Many hosts run SELinux **targeted policy**, and container runtimes use sensitivity `s0` paired with MCS categories. Do not assume every SELinux installation runs the same policy or allocates categories using the same algorithm.

## 5. Which mode is SELinux running in?

### 5.1. Enforcing, Permissive, Disabled

| State | Behavior | Meaning during investigation |
|---|---|---|
| **Enforcing** | SELinux policy is enforced; policy-denied accesses are blocked | Appropriate environment to verify enforcement |
| **Permissive** | Policy violations are generally logged rather than blocked by SELinux; other control layers remain active | Useful in controlled investigation, not a default production posture |
| **Disabled** | SELinux does not enforce policies; labeling/auditing capabilities may be unavailable depending on environment | Cannot claim isolation from active SELinux |

Some systems configure **permissive mode for specific domains** while the overall system stays enforcing. Thus `getenforce` returning `Enforcing` is insufficient to conclude **every domain** is enforced identically; inspect the actual policy when in doubt.

### 5.2. Observation commands on a Linux host

```bash
getenforce
sestatus
```

Example output:

```text
Enforcing
```

`sestatus` can display current status, configured mode, and policy type. If commands are absent or report disabled, verify the distro/host. On Docker Desktop/WSL2, **the shell host is not necessarily the Linux host running the Docker daemon**; never treat missing SELinux on Windows as evidence about Linux workload protection.

### 5.3. Why not use `setenforce 0` to fix volume errors?

Switching the entire host to Permissive stops denials from blocking, masks mislabeling, weakens protection for all other workloads, and creates major drift from production. It also fails to fix the root cause in policy, labels, or mounts.

Proper troubleshooting order:

1. Check DAC, ACLs, mount mode, and path.
2. Check SELinux state, process context, and file context.
3. Read AVC records to see **which permission** was denied on **which object**.
4. Check volume relabeling configuration and valid policies.
5. Fix the exact label/architecture/policy within narrow scope, then verify.

Never recommend disabling SELinux, running `--privileged`, `--security-opt label=disable`, or `chmod 777` as generic workarounds.

## 6. How does SELinux decide access to a volume?

### 6.1. Two labels that must align

When a container process accesses a mounted file, the kernel evaluates multiple conditions, including:

- **Subject context**: process domain and MCS category.
- **Target context**: label of the file or directory in the volume.
- **Object class**: `file`, `dir`, `lnk_file`, `sock_file`, or other classes.
- **Requested permission**: e.g., `open`, `read`, `write`, `create`, `search`.
- **SELinux policy** and enforcement state.
- **DAC/ACL/mount/namespace** and other kernel checks.

For instance, accessing data inside a directory may require both `search` permission on parent directories and `read` permission on the file. Thus an AVC reporting denied `search` on a `dir` does not mean the target file itself has the wrong type; check the **entire path tree**.

### 6.2. Conceptual outcome matrix

| Process label | Volume/file label | DAC/mount | SELinux | Conceptual outcome |
|---|---|---|---|---|
| `container_t:s0:c10,c20` | `container_file_t:s0:c10,c20` | Sufficient | Policy allows | Can read/write per operation |
| `container_t:s0:c10,c20` | `container_file_t:s0:c30,c40` | Sufficient | MCS denies | Denied by MAC |
| `container_t:s0:c10,c20` | `user_home_t:s0` | Sufficient | Type policy denies | Denied by MAC |
| `container_t:s0:c10,c20` | `container_file_t:s0:c10,c20` | Lacks DAC write | Policy allows write | Still cannot write |
| `container_t:s0:c10,c20` | Appropriate label | `ro` mount | Policy allows | Still cannot write |
| Unconfined domain | Any label | Dependent | May be looser | Cannot claim secured |

These outcomes are **hypothetical policy examples**. On a real host, verify the policy and conditions for the exact operation.

### 6.3. Why `chmod 777` does not fix an SELinux denial

`chmod` modifies Unix permission bits; it does not alter SELinux security contexts. If SELinux denies `container_t` writing to `user_home_t`, making the file world-writable only opens DAC without **resolving MAC**.

Similarly, `chown` changes UID/GID rather than type/categories. When seeing `Permission denied`, determine **which layer denied it** before making changes.

## 7. Observing SELinux contexts of processes and files

### 7.1. Host: inspecting processes and paths

On a Linux host with SELinux utilities installed:

```bash
getenforce
sestatus
ps -eZ | head
ls -Zd /tmp
ls -Zd /var
```

In `ps -eZ` output, the context typically appears in the first column. For paths, `ls -Zd` displays the label of the **directory itself**, rather than listing all contents.

Additional inspection commands:

```bash
# Example: substitute an existing lab directory path.
ls -Z /path/to/lab-directory
stat -c '%U:%G %a %n' /path/to/lab-directory
```

In practice, do not choose system directories for relabeling; **observe only** unless administrative authority and change scope are confirmed.

### 7.2. Inside a container: inspecting process labels

When SELinux/LSM interfaces are available, you can check:

```bash
id
cat /proc/self/attr/current
grep -E '^(Uid|Gid|CapEff|NoNewPrivs|Seccomp):' /proc/self/status
```

Example returned context may look like:

```text
system_u:system_r:container_t:s0:c101,c202
```

Depending on kernel/runtime, `/proc/self/attr/current` may render the LSM context differently or be unreadable. **Do not hardcode** type/category names as expected across every distribution.

### 7.3. Checking both ends of the access path

To understand a denial, record at minimum:

| Evidence | Example command/source | Purpose |
|---|---|---|
| SELinux mode | `getenforce`, `sestatus` | Whether policy is enforcing |
| Process context | `ps -eZ`, `/proc/<pid>/attr/current` | Subject domain/category |
| File/directory context | `ls -Zd`, `ls -Z` | Target type/category |
| DAC/ACL | `id`, `stat`, `getfacl` when available | Ownership and ACLs |
| Mount mode | Docker inspect, `findmnt`, Pod volumes | Read-only, bind, PVC, `hostPath` |
| Denial audit | `ausearch`/`journalctl` | Denied permission and object |
| Runtime/policy | Docker/Pod inspect, SELinux policy version | Configuration source and constraints |
| Retest result | Valid read/write check in lab | Verify change effectiveness |

## 8. Docker/Podman bind mounts and relabeling mechanics

### 8.1. Why bind mounts fail easily

A bind mount exposes an **existing host path** into a container. Host files already carry SELinux labels matching their original purpose, such as home directory file labels. Container policy may forbid container domains from accessing that data type.

A valid Docker mount flag **does not guarantee** compatible SELinux labels; the engine may need relabeling or the deployer may need another volume mechanism.

### 8.2. `:z` — shared label across multiple containers

Docker/Podman syntax example:

```bash
docker run --rm \
  -v /path/owned-by-lab:/data:ro,z \
  busybox:1.36 cat /data/hello.txt
```

`:z` instructs the runtime to **relabel source contents** as shared so eligible containers under policy can use that volume.

**When to consider `:z`:**

- The directory is genuinely intended for multiple trusted containers to share.
- Filesystem/ownership permissions and mount mode are appropriate.
- You accept that SELinux labels change on the **host**, not just inside the container.
- The path is not a system directory or unapproved sensitive data.
- You accept the broader sharing surface compared to private labels.

`:z` does not create application-level authorization; if multiple containers can read a shared volume, additional data protection and app authorization remain necessary.

### 8.3. `:Z` — private label per workload/container

```bash
docker run --rm \
  -v /path/owned-by-lab:/data:ro,Z \
  busybox:1.36 cat /data/hello.txt
```

`:Z` instructs the runtime to relabel as **private**, typically applying a container file type and categories matching the target container's context.

Notable consequences:

- Another container with different categories may be denied access to the same content, even when **DAC permits it**.
- If the same path is later relabeled for another container using `:Z`, the earlier container can **lose SELinux access** to the volume.
- Sharing one volume across multiple containers/Pods must be designed operationally; blindly adding `:Z` everywhere is wrong.

### 8.4. Comparison table: `:z`, `:Z`, read-only mounts

| Option / mechanism | What changes | When to use | Warning |
|---|---|---|---|
| No relabel | Keeps source's existing label | Data already has compatible label/policy, or volume is driver-managed | May suffer SELinux denials when host label mismatches |
| **`:z`** | Relabels source as shared | Multiple trusted containers share the data | Broadens label-based sharing; DAC and policy still required |
| **`:Z`** | Relabels source with container/workload private label | Data dedicated to one runtime group designed to share context | Reusing/relabeling can break another container's access |
| **`:ro` / `readOnly`** | Prevents writes via mount | Read-only data needs | Does not fix SELinux labels and does not prevent reading sensitive data |
| **`:rw`** | Mount permits writes | Workload genuinely needs to modify data | Does not grant DAC or MAC write rights by itself |
| **Dedicated volume driver** | Driver/runtime manages data path | Persistent data | SELinux support depends on driver, filesystem, host, and mount options |

Read-only can be combined with relabeling, e.g., `:ro,Z` or `:ro,z` where supported. **Special note:** even though the mount *inside the container* is read-only, the runtime's **source relabeling before mounting** can still modify SELinux extended attributes on the host.

### 8.5. Distinguishing Docker named volumes

Docker **named volumes** are normally managed by the engine under daemon storage. Their ownership/labeling mechanics differ from bind-mounting arbitrary host directories. Do not assume every named volume is immediately ready for every UID/container.

Inspect:

```bash
docker volume ls
docker volume inspect <volume-name>
```

Replace the placeholder with a real lab volume name. Beyond SELinux, permissions on new/reused data and how the app writes must still align.

### 8.6. Environments that do not support relabeling

Certain filesystems, network filesystems, Docker Desktop setups, rootless engines, or driver configs may:

- Not support storing the `security.selinux` extended attribute.
- Use fixed labels determined by mount context or driver.
- Reject relabeling due to insufficient privileges or read-only filesystems.
- Map paths between host and VM such that host `ls -Z` does not reflect where the daemon actually runs.

**Do not rush to fix this with `--privileged` or disabling SELinux.** Inspect the filesystem/volume driver, where the engine executes, security label support, and compatible data-management alternatives.

## 9. Risks of relabeling the wrong host directory

### 9.1. Relabeling makes persistent changes on the data source

`:z` and `:Z` on bind mounts can change **SELinux labels of host files and directories**, including subdirectories depending on runtime behavior. Those labels can persist after the container stops.

Relabeling system paths like `/etc`, `/var`, entire `/home` trees, or paths used by host applications can break host services' access due to altered types. This is a severe operational consequence, **even if the goal was simply letting a container read a file**.

### 9.2. Safety principles when choosing source paths

- Use **dedicated, empty, or synthetic-data lab directories** for relabeling experiments.
- Never pass root, system directories, entire home trees, or production data as a `:Z` source.
- Verify the exact path before running the container; guard against empty shell variables causing accidental mounts.
- Separate **shared** and **private** data into distinct paths/volumes.
- Document source directory ownership, data classification, and authorized containers.
- When restoring labels, consult file-context policy before running `restorecon`; do not blindly wipe labels on runtime-managed data.

### 9.3. How `chcon`, `semanage fcontext`, and `restorecon` differ

| Tool | Role | Caveats |
|---|---|---|
| `chcon` | Changes SELinux context of existing files/directories | Manual edits can be overwritten by `restorecon` if they diverge from file-context policy |
| `semanage fcontext` | Registers persistent file-context rules for paths in host policy | Requires admin privileges; review regex scope carefully |
| `restorecon` | Reapplies default contexts per active file-context rules | May strip runtime-assigned MCS categories on actively used volumes |
| `:z` / `:Z` relabel | Runtime adjusts labels for requested bind mount | Affects host labels and other containers sharing the path |

Example **illustrating persistent administration**, never run on unauthorized hosts:

```bash
# Example for a dedicated data directory; DO NOT apply to general system trees.
sudo semanage fcontext -a -t container_file_t '/srv/my-container-data(/.*)?'
sudo restorecon -RFv /srv/my-container-data
```

**Limitation:** this rule handles default **type** for the path per policy; it does not solve per-workload **private MCS categories**. If a runtime uses `:Z` private labels, carelessly running `restorecon` can strip required categories. Type names must be confirmed against the distro/policy.

### 9.4. Never treat `audit2allow` as an automatic fix button

`audit2allow` helps read AVC logs and propose rules, yet can generate **overly permissive** rules if applied blindly across denials without understanding intent.

Before considering a custom policy:

1. Confirm the access is business-authorized, not suspicious behavior.
2. Check path, DAC, type, MCS, and volume lifecycle.
3. Prefer **proper labels / proper mounts / proper workflows** if misconfigured.
4. Expand policy only with minimal scope after security review and testing.
5. Monitor audit logs to verify the rule does not expose out-of-scope data.

## 10. Kubernetes: Pod and volume SELinux contexts

### 10.1. Location of `seLinuxOptions`

Kubernetes supports `seLinuxOptions` inside **Pod** or **container** `securityContext` per applicable Linux environment APIs.

Relevant fields example:

```yaml
spec:
  securityContext:
    seLinuxOptions:
      type: container_t
  containers:
    - name: app
      image: example.invalid/app:illustration-only
```

This is a **structural reading snippet**, not a complete Pod, and should not be deployed without confirming node policy/runtime supports the specified type.

Fields you may encounter:

- `user`
- `role`
- `type`
- `level`

**Manually assigning** levels/categories, e.g., `s0:c123,c456`, can cause collisions, policy conflicts, or volume breakage. For ordinary workloads, let the orchestrator/runtime allocate labels using safe defaults unless explicit policy requirements exist.

### 10.2. Process labels, volume labels, and MCS in Pods

Kubelet, container runtime, and volume subsystems coordinate to assign appropriate SELinux contexts to processes and mounted data. When multiple containers in one Pod share a volume, the aim is maintaining needed intra-Pod access while limiting impact on other workloads per policy.

Distinguish:

1. **Process securityContext:** domain/categories of the process.
2. **Filesystem label:** existing label or label applied at volume mount.
3. **Mount access mode:** read-only, read-write, volume type, and lifecycle.
4. **DAC/`fsGroup`:** ownership/group permissions, distinct from SELinux policy.
5. **Runtime/CSI support:** drivers and Kubernetes versions determine how labels apply per volume type.

Do not assume `seLinuxOptions` on a Pod produces identical labeling behavior across every PVC and CSI driver.

### 10.3. `fsGroup` does not replace SELinux

Kubernetes provides `fsGroup` to manage part of group permissions on supported volumes. It helps processes in that group access files when DAC allows.

Example:

```yaml
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
```

This **does not mean** SELinux level and type already match. Conversely, a valid SELinux label cannot fix a volume lacking DAC group/UID write permissions.

`fsGroup` behavior depends on volume type/CSI driver; in some cases kubelet changes ownership/permissions, in others the CSI driver handles it. Never generalize from a single test across all drivers.

### 10.4. SELinux labeling with CSI/PersistentVolumes

For PVC/CSI volumes, different SELinux labeling methods can apply: **relabeling files**, **using context-supporting mount options**, or mechanisms determined by storage drivers and Kubernetes features.

Factors to inspect:

- Is the node running SELinux **enforcing** with an appropriate policy?
- Does the volume support storing **SELinux xattrs** or mount contexts?
- Does the CSI driver support the relevant labeling features?
- What is the volume's access mode, and do multiple Pods concurrently use the same data?
- Are there **category/level** conflicts among co-mounting Pods?
- Has relabeling behavior on Pod creation/deletion/node migration been tested in a lab?

**Key risk:** a volume shared across multiple Pods needs intentional shared-label design. Manually assigning private categories per Pod or unplanned relabeling can trigger denials, slow mount times, or break access for other Pods.

### 10.5. `hostPath` increases risk

`hostPath` binds a host path into a Pod, therefore:

- It can expose host/node data if permissions allow.
- Host labels may be incompatible with container processes.
- Relabeling host paths can disrupt other host tasks.
- It is not a default mechanism for transferring data between Pods.

Prefer proper volume types and least privilege. In production environments, admission policies generally need to **restrict or forbid `hostPath`** for business workloads.

### 10.6. SELinux and Pod Security Standards

**Pod Security Standards (PSS)** specify rules covering allowed SELinux type values while constraining privileged mode, host namespaces, and other container rights per profile. PSS **does not replace** host SELinux policy contents and does not guarantee volume labels are valid.

Verify three independent layers:

- Does **manifest/policy admission** accept the `securityContext` fields?
- Does **runtime/host** enforce the designed SELinux domain and categories?
- Does the **actual volume** have labels, DAC, and access mode allowing the business operation?

An admitted manifest can still hit `Permission denied` once the Pod runs.

## 11. Example least-privilege Pod with temporary writable volume

The example below is a **lab** Pod to distinguish protection layers. It uses `emptyDir`, avoids binding host paths into the container, and lets the runtime apply default SELinux labeling:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: selinux-volume-lab
  namespace: lab
  labels:
    app: selinux-volume-lab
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
    - name: app
      image: busybox:1.36
      command:
        - sh
        - -c
        - |
          id
          cat /proc/self/attr/current 2>/dev/null || true
          touch /work/probe
          sleep 300
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: work
          mountPath: /work
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
  volumes:
    - name: work
      emptyDir: {}
```

**Meaning:**

- `runAsUser` and `runAsGroup` set process identity.
- `fsGroup` assists group permissions on supported volumes; it is not an SELinux context.
- `seccompProfile`, `allowPrivilegeEscalation`, and capability drops restrict kernel rights along separate axes.
- `readOnlyRootFilesystem` blocks writes to rootfs; **`/work` remains a writable volume**.
- `automountServiceAccountToken: false` removes automatic token mounting when the app needs no Kubernetes API access.
- No `hostPath`, Docker socket, or privileged mode.
- SELinux context is assigned by node/runtime per policy; categories are not hardcoded in the example.

**What to verify:** creating `/work/probe` may still be denied by DAC, SELinux, volume/driver, or cluster policy. Inspect events/logs and check root causes before altering config. `cat /proc/self/attr/current` may return no SELinux context on unsupported environments.

## 12. Interaction among volume permission layers

### 12.1. Example: "valid MAC, invalid DAC"

Suppose a file in a volume has a valid SELinux type/category, yet is owned by root with mode `0600`. The container runs as UID 10001, not the owner and not in the matching group.

When the process tries to read the file:

- SELinux may permit the process domain to read the object type.
- DAC still denies UID 10001 read permission.
- The operation fails.

The right fix is reviewing **ownership/ACL or file provisioning design**, avoiding disabling SELinux.

### 12.2. Example: "valid DAC, invalid MAC"

The file is owned by UID 10001, mode `0640`, and the process has DAC read access, yet the file carries type `user_home_t` which policy forbids the container domain from reading.

- Unix permissions match.
- SELinux may deny it.
- `chmod 777` does not fix the MAC cause.

Remediation: move data to a managed volume or relabel **strictly the app/lab directory** per policy, then check AVC and retest.

### 12.3. Example: "valid DAC/MAC, read-only mount"

File and process labels align and permissions suffice for writing, yet the volume is mounted `ro`.

- SELinux policy may permit writing.
- Kernel mount still refuses writes.
- Result is a read-only filesystem or permission error depending on the call.

Do not adjust labels to "fix" a mount mode error. If the app genuinely needs writes, provision a properly scoped and permissioned writable volume.

### 12.4. Example: "right type, mismatched MCS"

Process A and process B share domain `container_t` yet hold different categories. The volume is relabeled `:Z` for B while A still needs that data.

- Both types may be container types.
- The volume's category now matches B and no longer matches A.
- A suffers denials even though DAC and mounts are unchanged.

Remediation is **redesigning volume sharing requirements**, not adding capabilities or privileged mode.

## 13. Debugging AVC: read evidence before changing policy

### 13.1. What is AVC?

**Access Vector Cache (AVC)** caches SELinux access decisions. When an operation is denied by policy, the system may record an **AVC denial** in audit logs if auditing and policy permit logging.

An **illustrative** log line:

```text
type=AVC msg=audit(1700000000.123:501): avc: denied { write } for pid=2845 comm="upload-api" name="uploads" scontext=system_u:system_r:container_t:s0:c101,c202 tcontext=unconfined_u:object_r:user_home_t:s0 tclass=dir permissive=0
```

Do not treat the example's synthetic timestamp/PID as real indicators.

### 13.2. How to read an AVC denial

| Field | Meaning |
|---|---|
| `denied { write }` | Operation/permission denied by policy |
| `pid=2845` | PID recorded in the event; correlate with node and timestamp |
| `comm="upload-api"` | Command/process name, insufficient identity on its own |
| `name="uploads"` | Related object/directory; full path may require another event |
| `scontext=...container_t...` | Context of the subject/process |
| `tcontext=...user_home_t...` | Context of the target object |
| `tclass=dir` | Object class is directory |
| `permissive=0` | Denial was enforced per log context; verify actual mode |

`scontext`, `tcontext`, `tclass`, and the denied permission are the **four core facts** when analyzing rules. Never claim this is an SELinux "wrong file label" bug without knowing the business intent and target policy.

### 13.3. Querying audit logs on an authorized Linux host

Commands depending on host audit packages/permissions:

```bash
getenforce
sestatus

# May require audit log read permissions.
sudo ausearch -m AVC,USER_AVC -ts recent

# When the system uses journal to record related events.
sudo journalctl -k --since "30 minutes ago"
```

If no logs appear:

- Is SELinux actually active?
- Was the access blocked earlier by **DAC or mount**?
- Is the audit daemon/journald recording and retaining events for that timeframe?
- Are `dontaudit` rules or profiles suppressing logs for certain behaviors?
- Did the event occur on a **different node**?
- Do you have permission to read audit logs?

**Absence of AVC logs does not prove SELinux allowed everything.** Correlate with syscall/app logs and platform status.

### 13.4. Permission denied diagnostic workflow

```mermaid
flowchart TD
    A["App reports Permission denied on volume"] --> B["Record Pod/container ID, node, path, operation, timestamp"]
    B --> C["Check UID/GID, DAC/ACL, and ro/rw mount"]
    C --> D{"DAC/mount appropriate?"}
    D -->|"No"| E["Fix ownership/ACL/volume mode within scope"]
    D -->|"Yes or unclear"| F["Check getenforce, process label, file label"]
    F --> G["Read AVC audit and type/MCS/tclass details"]
    G --> H{"Which boundary has the issue?"}
    H -->|"Label/type/category"| I["Pick relabel/volume aligned with policy"]
    H -->|"Out-of-design access"| J["Keep denial; fix app/permissions/architecture"]
    H -->|"Unclear"| K["Collect more logs, verify node/driver/runtime"]
    I --> L["Re-verify, ensure other workloads unaffected"]
    E --> L
    J --> L
    K --> L
```

This is a triage guide on authorized admin systems. **Preserve evidence and assess change scope** before editing production SELinux policies.

## 14. Lab 1 — Identifying SELinux and host labels

### 14.1. Prerequisites

This lab requires a **Linux host with SELinux and CLI tools**, ideally a test VM in Enforcing mode with container policy. On Windows, Docker Desktop, or Linux distros without SELinux, learners may simply read the illustrative output; **no need to enable/reconfigure a new kernel just to follow along**.

Do not change system labels in this lab.

### 14.2. Observation

```bash
getenforce
sestatus
id
ps -eZ | head -n 10
ls -Zd /tmp
ls -Zd "$HOME"
```

Record:

1. Enforcing/Permissive/Disabled mode or tool unavailability.
2. Policy type if `sestatus` reports it.
3. Process contexts in `ps -eZ`.
4. Contexts of `/tmp` and home directory.
5. Which part is the **SELinux type**, and which is the **MCS/MLS level**.

**Never assume** home directories always carry `user_home_t` or container processes always carry `container_t` on every host.

### 14.3. Analysis

If a `container_t` container process needs to read data inside a home directory, why is successfully mounting the path not enough to conclude the process will read it? Answer using **DAC, mount, SELinux type, and MCS** layers.

## 15. Lab 2 — Private bind mount with `:Z` on a lab directory

### 15.1. Safe preparation

Run only on a Linux lab machine you own and where relabeling is permitted. **Commands use Bash**; PowerShell lacks `$(id -u)` syntax. Docker Engine must be configured to support SELinux labeling; if `docker info` shows no support, do not treat this lab as verifying SELinux.

Create a **new dedicated directory** containing only synthetic data:

```bash
lab_root="$HOME/selinux-volume-lab"
mkdir -p "$lab_root/private"
printf 'hello from private lab\n' > "$lab_root/private/hello.txt"
chmod 700 "$lab_root/private"
chmod 600 "$lab_root/private/hello.txt"

getenforce
ls -Zd "$lab_root/private" "$lab_root/private/hello.txt"
```

Verify `lab_root` accurately before running the mount. If the directory already contained data, do not relabel until confirming it is dedicated lab data.

### 15.2. Private mount and file read

```bash
docker run --rm \
  --name selinux-private-reader \
  --user "$(id -u):$(id -g)" \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  -v "$lab_root/private:/data:ro,Z" \
  busybox:1.36 \
  sh -c 'id; cat /data/hello.txt; cat /proc/self/attr/current 2>/dev/null || true'

ls -Zd "$lab_root/private" "$lab_root/private/hello.txt"
```

**Expected on a compatible host:** the runtime relabels the source so the container can read the data; `ls -Z` on the host may show changed labels after mounting. The container process still needs DAC permission, and user namespace/rootless mappings can shift the effective UID from assumptions. If the command fails, record the error and inspect **DAC, xattrs, runtime support, and AVC**—never grant privileged mode.

**Crucial point:** `:ro,Z` can still change SELinux labels on the **host source**. The `ro` flag protects the mount inside the container against writes, **not against daemon relabeling during mount preparation**.

### 15.3. What to record

| Observation | Before run | After run |
|---|---|---|
| `getenforce` | Actual value | Actual value |
| `ls -Zd private` | Initial type/level | Post-relabel type/level |
| `ls -Z hello.txt` | Initial type/level | Post-relabel type/level |
| `id` inside container | N/A | Actual UID/GID |
| Reading `hello.txt` | N/A | Success or error with logs |
| Related AVC | If any | Record denied operation/label |

### 15.4. Restoring lab data

Stop the container (`--rm` already exited it) and **restore only the confirmed lab directory**. On a host with suitable file-context rules, an administrator can run:

```bash
# Run only after confirming the path is lab data.
ls -Zd "$lab_root/private"
sudo restorecon -RFv "$lab_root/private"
ls -Zd "$lab_root/private"
```

`restorecon` uses host file-context rules, **not an automatic undo restoring exact original strings** if custom rules or runtime-managed categories were used. Hence record initial labels, read the policy, and never run on production sources.

Afterward, remove the **synthetic files** using normal file utilities within the lab directory. Never run recursive deletes with unverified path variables.

## 16. Lab 3 — Shared bind mount with `:z` and access between two containers

### 16.1. Creating a dedicated shared source

On the same SELinux-enabled lab host:

```bash
lab_root="$HOME/selinux-volume-lab"
mkdir -p "$lab_root/shared"
printf 'shared lab data\n' > "$lab_root/shared/readme.txt"
chmod 755 "$lab_root/shared"
chmod 644 "$lab_root/shared/readme.txt"

ls -Zd "$lab_root/shared" "$lab_root/shared/readme.txt"
```

### 16.2. Two containers reading the same volume

```bash
docker run --rm \
  --name shared-reader-a \
  --user "$(id -u):$(id -g)" \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  -v "$lab_root/shared:/data:ro,z" \
  busybox:1.36 cat /data/readme.txt

docker run --rm \
  --name shared-reader-b \
  --user "$(id -u):$(id -g)" \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  -v "$lab_root/shared:/data:ro,z" \
  busybox:1.36 cat /data/readme.txt

ls -Zd "$lab_root/shared" "$lab_root/shared/readme.txt"
```

**Analysis:** if both containers read the file, that aligns with a shared-label volume. However, it **does not prove** only those two containers can read the data. For sensitive data, shared design must combine DAC/UID, policy, tenant isolation, and app identity.

### 16.3. Comparing with `:Z`

Answer for yourself:

1. Why can running `:Z` on the **same source** for another container revoke the first container's access?
2. Why is `:z` unsuitable for data needing isolation across untrusted tenants?
3. If apps A and B only need to **exchange a message**, should they share a host path or use an authenticated service/queue?

**Do not try inducing a denial by relabeling an actively used container's source.** Differences can be analyzed via labels/architecture and runtime docs without causing unnecessary errors.

## 17. Lab 4 — Reading and classifying an AVC denial

Use the **simulated** record below to practice analysis; do not try triggering attacks or touching production data.

```text
type=AVC msg=audit(1700000000.456:609): avc: denied { create } for pid=3317 comm="writer" name="new.dat" scontext=system_u:system_r:container_t:s0:c111,c222 tcontext=system_u:object_r:container_file_t:s0:c333,c444 tclass=file permissive=0
```

### 17.1. Questions

1. What is the subject domain?
2. What is the object type?
3. Which permission was denied?
4. Do process and target MCS categories differ?
5. Can you immediately conclude the cause is **solely an MCS mismatch**?
6. What additional data must be checked before changing labels or policy?

### 17.2. Explained answers

- `scontext`: subject is `container_t:s0:c111,c222`.
- `tcontext`: target is `container_file_t:s0:c333,c444`.
- `denied { create }`: file creation was denied by policy on object class `file`.
- The two category sets differ, forming a **strong hypothesis** of MCS isolation.
- **Cannot conclude a single cause yet**, because policies may hold other rules, differing parent file contexts, DAC, mounts, and runtime behavior.
- Inspect the actual Pod/container, path, parent labels, mode/UID/GID, mount source, related AVCs, enforcing status, and data-sharing model.

### 17.3. Handling recommendations by need

If the two workloads **must not share data**, the denial is a positive signal: keep that boundary and fix the app so it stops accessing out-of-scope paths.

If legitimate sharing is needed, adopt a volume/shared-label/access pattern designed and controlled from the start. **Never add a rule allowing every `container_t` to read/write every `container_file_t`**, as that undermines MCS isolation.

## 18. Lab 5 — Inspecting Pods and volumes on an SELinux lab cluster

### 18.1. Requirements

A **lab** Kubernetes cluster with at least one Linux worker node running SELinux and supported container policy. Namespace `lab` already exists and the learner can create/delete Pods there. If the cluster lacks SELinux, the lab only verifies **Pod structure and DAC**, and must not be presented as verifying MAC enforcement.

Save the `selinux-volume-lab` Pod example from section 11 as `selinux-volume-lab.yaml` in a **dedicated lab environment**, then run:

```bash
kubectl apply -f selinux-volume-lab.yaml
kubectl get pod selinux-volume-lab -n lab -o wide
kubectl describe pod selinux-volume-lab -n lab
kubectl logs selinux-volume-lab -n lab -c app
```

### 18.2. Viewing status and results

```bash
kubectl get pod selinux-volume-lab -n lab -o yaml

kubectl exec -n lab selinux-volume-lab -c app -- \
  sh -c 'id; cat /proc/self/attr/current 2>/dev/null || true'

kubectl exec -n lab selinux-volume-lab -c app -- \
  sh -c 'ls -l /work; test -f /work/probe && echo "probe exists"'
```

Record Pod UID, node, image, process identity, volume config, and access results. To inspect host labels of `emptyDir`/PVCs, use authorized node tools—**never mount host paths into a privileged Pod just to read labels**.

### 18.3. Cross-checking layers

| Component | In manifest | Live data to cross-check |
|---|---|---|
| Process UID/GID | `runAsUser: 10001`, `runAsGroup: 10001` | `id`, file ownership |
| Group access | `fsGroup: 10001` | Volume permissions/driver behavior |
| SELinux label | Runtime auto-allocated in example | `/proc/self/attr/current`, host labels if permitted |
| Volume mount | `emptyDir` at `/work` | `kubectl describe`, mount, writing `probe` |
| Root filesystem | `readOnlyRootFilesystem: true` | Try writing to volume; do not assume all dirs writable |
| Seccomp/capabilities | `RuntimeDefault`, drop ALL | Process status and admission |
| API token | `automountServiceAccountToken: false` | Pod spec, actual app requirements |

### 18.4. When errors occur

- `ImagePullBackOff`: check image/registry source, do not blame SELinux.
- `CreateContainerConfigError` or mount denial: check Pod events, runtime/kubelet logs, and policy.
- `touch /work/probe` fails: check DAC/`fsGroup`, mounts, SELinux labels, and AVC on the **right node**.
- `/proc/self/attr/current` returns no context: verify LSM/runtime and node host.
- SELinux label matches yet writes fail: check read-only mount, storage backend, and DAC.

When finished:

```bash
kubectl delete pod selinux-volume-lab -n lab
```

Never modify cluster-wide SELinux settings just to get one lab Pod running.

## 19. SELinux policies across the build → deploy → runtime lifecycle

### 19.1. Mapping corresponding control layers

```mermaid
flowchart LR
    SRC["Source code, libraries"] --> BUILD["Build image"]
    BUILD --> SBOM["SBOM / scan / sign artifact"]
    SBOM --> REG["Registry"]
    REG --> DEP["Deployment / admission"]
    DEP --> RUN["Process domain + MCS + volume labels"]
    RUN --> AUDIT["SELinux AVC + runtime telemetry"]
    AUDIT --> IR["Triage / remediate / respond"]
    DEP -. "Volume, seLinuxOptions, fsGroup, mount mode" .-> RUN
```

- **Build:** choose suitable base images and runtime dependencies; never bake secrets into layers.
- **Artifact:** scan dependencies/CVEs, generate SBOM, verify provenance/digest, and protect the registry.
- **Deployment:** specify volumes, access modes, UID/GID, `fsGroup`, and appropriate `securityContext`.
- **Runtime:** kernel enforces SELinux, DAC, and policies; runtime/CSI applies labels per platform capability.
- **Monitoring:** audit AVC, process/file/mount activity, and deployment changes.
- **Incident response:** determine whether a denial is misconfigured valid behavior or a sign of a process reaching out-of-design data.

SELinux is a **runtime/node control**, not something that "scans" images or proves an SBOM is safe.

### 19.2. Responsibilities across roles

| Role | Primary responsibilities |
|---|---|
| Developer | Declare read/write paths, app permissions, avoid root dependencies and unneeded host mounts |
| Platform/DevOps | Provision volumes/CSI, configure node SELinux, policies, admission, verify relabeling and lifecycle |
| Security/DevSecOps | Threat model, least privilege, review AVC/custom policies, test isolation |
| SRE/Operations | Monitor mount errors, audits, relabel performance, rollbacks, and runbooks |
| Incident responder | Preserve evidence, scope data/host exposure, distinguish valid denials from intrusions |

## 20. Hardening volumes and security labels by threat model

### 20.1. Classify data before labeling

Identify:

- **Private data:** accessed by only one workload/tenant; use dedicated labels/mechanisms.
- **Shared data:** genuinely shared by multiple trusted workloads; allow minimally.
- **Secret data:** passwords, keys, tokens; use secret managers/Secret volumes with lifecycle, RBAC, and encryption.
- **Sensitive host data:** runtime sockets, kubelet config, SSH keys, kernel/host paths; do not mount into apps.
- **Read-only data:** mount read-only to curb tampering even when labels allow reading.

**Do not assign shared labels merely for relabeling convenience.** A shared path crossing trust boundaries can create an unauthorized data-read path across workloads.

### 20.2. Choosing volume types

| Need | Typically suitable choice | Risks to verify |
|---|---|---|
| Pod cache/temporary files | `emptyDir` or `tmpfs` if fitting | DAC, `fsGroup`, quota, lifetime, SELinux context |
| Persistent service data | PVC with suitable CSI driver | Access mode, driver labeling, MCS, backup, encryption |
| Non-sensitive read-only config | ConfigMap volume or image artifact | Avoid mixing secrets, mount mode, labels |
| Runtime secrets | Secret volume/secret manager | Read permissions, rotation, log leaks, process access, context |
| Host files genuinely needed | Scoped bind mount/`hostPath` exception | Host exposure, relabel side effects, admission, audit |
| Data exchange between services | API/queue or purposefully shared storage | AuthN/AuthZ, network, consistency, trust boundary |

SELinux does not replace **inter-application authentication**, since two processes under the same policy/volume may still require business-level authorization.

### 20.3. Checklist before using `:z`/`:Z`

1. Is the absolute path strictly a **directory dedicated to the app/lab**?
2. Does the data genuinely need **sharing across multiple containers/Pods**?
3. What are the current host label, type, and MCS?
4. Is SELinux Enforcing, Permissive, or Disabled?
5. Do the runtime and volume driver support relabeling?
6. Is the runtime running inside Docker Desktop/WSL/a VM distinct from the observed host?
7. Who else uses that path on the host? Will relabeling break other services?
8. Are UID/GID/mount mode and storage ACLs already aligned?
9. Are policies/admission/backups/runbooks ready if relabeling fails or requires rollback?
10. Does post-change verification include **valid read/write**, **unauthorized access denial**, and AVC audits?

## 21. Common incident scenarios

### 21.1. Case A — Private relabel revokes access for an existing container

Two independent containers specify `:Z` pointing to the same source directory. The second container triggers the runtime to relabel the source to its label/category; the first container begins suffering denials.

**Analysis:** this is a data-sharing design and **MCS label** conflict. Fix by splitting sources or choosing an intentional shared volume mechanism. Never apply a custom policy allowing all categories just to work around a local collision.

### 21.2. Case B — Non-root app cannot write to emptyDir/PVC

The application receives proper SELinux labels, yet the PVC belongs to a different UID/GID and blocks writes via DAC.

**Analysis:** check `runAsUser`, `runAsGroup`, `fsGroup`, driver, mode, and access ACLs; SELinux relabeling does not fix UID ownership.

### 21.3. Case C — AVC denied after image update

A new image changes user, entrypoint, or write path; the process now accesses files outside the designed volume scope.

**Analysis:** do not assume "the SELinux policy broke." Inspect image diffs, code paths, users, mounts, and permissions; the app may have introduced a dependency needing redesign.

### 21.4. Case D — Root/privileged container increases host data risk

A workload uses broad `hostPath` and high privileges. SELinux may still offer partial protection if confinement remains, yet `privileged` or label-disabling options can weaken or strip key restrictions.

**Defense:** remove `privileged`/`hostPath` if unneeded; keep confined container domains, non-root, dropped capabilities, seccomp, admission policies, and auditing. Never rely on SELinux alone as the sole line of defense.

### 21.5. Case E — Relabeling on a filesystem lacking xattrs support

The runtime tries relabeling a bind mount path on a filesystem without `security.selinux` or xattr write support, failing mount/container startup.

**Analysis:** this is a filesystem/driver/platform capability issue. Consider compatible volume/CSI drivers, supported mount labeling, or moving data to a compatible filesystem; do not turn SELinux off globally.

### 21.6. Case F — Denial as a sign of unauthorized access

An application with no business need to read another tenant's data triggers an AVC showing the process tried reading a volume labeled with that tenant's MCS.

**Analysis:** this may be a bug, config drift, or post-exploitation activity. Never relax policy just to "make it run." Preserve logs and correlate process trees, app requests, mounts, credentials, and node/runtime telemetry before deciding.

## 22. Runtime monitoring and SELinux incident response

### 22.1. Signals worth tracking

| Signal | Data source | Investigative question |
|---|---|---|
| Rising AVC denials post-deploy | Node audit/journal, deployment events | Did image/user/volume labels change, or is a process anomalous? |
| Denied `read`/`search` on Secrets/odd paths | Audit + mounts + process logs | Is the workload probing data outside its design? |
| Denied `write` on `hostPath` | Audit + Pod spec | Is policy protecting the host or is mount config wrong? |
| Container launched with labeling disabled | Runtime config, admission/security review | Is there an approved exception and compensating controls? |
| Unexpected volume label changes | Host file metadata, deployment diffs | Was `:z`/`:Z` relabeling run against a shared source? |
| Sibling Pod on same PVC suddenly fails | Kubelet/CSI events, SELinux logs | MCS/context collision after rollout? |
| Process spawns odd child then reads volume | Runtime process telemetry, audit | Signs of initial compromise? |
| Audit silent while app still errors | App logs, DAC/mount, policy audit | Is the failure truly SELinux-related? |

### 22.2. Response workflow

```mermaid
flowchart TD
    A["Permission/AVC/volume access alert"] --> B["Identify Pod UID, container ID, node, timestamp, path"]
    B --> C["Gather audit, process labels, file labels, DAC/mount metadata"]
    C --> D{"Is access business-legitimate?"}
    D -->|"Yes"| E["Fix ownership/label/driver or volume sharing properly"]
    D -->|"No / suspicious"| F["Preserve evidence, isolate workload per runbook"]
    F --> G["Assess secrets, mounts, host, other workloads, RCE source"]
    G --> H["Remediate root cause and revoke related credentials"]
    E --> I["Re-verify required access and intended isolation"]
    H --> I
    I --> J["Update policies, CI/CD tests, and alerts"]
```

If **host node compromise** is suspected, fixing a label is not enough to declare it clean; assess node runtimes/daemons, kernel, node secrets, and co-located Pods.

### 22.3. Event logging template

```text
Time UTC:            <timestamp>
Node:                <node name>
Pod UID/Container ID: <identifiers>
Image digest:        <sha256 digest>
Operation/path:      <read/write/create + path>
SELinux mode:        <Enforcing/Permissive/Disabled>
Subject context:     <scontext>
Target context:      <tcontext>
Object class:        <tclass>
DAC/ACL:             <uid/gid/mode/acl>
Mount:               <type + ro/rw + driver>
Audit reference:     <AVC event ID>
Business intent:     <allowed or unexpected>
Hypothesis:          <cause not yet proven>
Remediation/proof:   <change and verification>
```

Never place raw secrets or sensitive data into reports. Store evidence under appropriate retention, access controls, and expiry policies.

## 23. Misconceptions to avoid

| False/incomplete statement | Accurate interpretation |
|---|---|
| "`chmod 777` fixes every `Permission denied`." | DAC differs from SELinux MAC, mount modes, and storage policies. |
| "Running as root inside a container bypasses SELinux." | UID 0 can still be blocked by SELinux domain/MLS/MCS policy if confinement is active. |
| "SELinux applies only to host files, not containers." | Container processes share the Linux kernel and can be governed by SELinux policy. |
| "`:Z` means read-only." | `:Z` governs private labeling; read-only comes from `:ro`/`readOnly`. |
| "`:z` is always safer because sharing is easier." | Shared labels widen scope and must fit trust boundaries. |
| "`:Z` changes labels only inside the container." | Relabeling bind sources can alter security xattrs **on the host**. |
| "Stopping a container restores SELinux labels." | Host source labels can persist after the container stops. |
| "`restorecon` always restores Docker's chosen category." | `restorecon` applies default file-context rules and can strip runtime MCS categories. |
| "Having `fsGroup` guarantees SELinux volume access." | `fsGroup` governs DAC/group permissions, not type/MCS policies. |
| "Setting `seLinuxOptions` makes every CSI driver relabel identically." | Depends on node, runtime, CSI, and supported labeling mechanics. |
| "No AVC means SELinux is uninvolved." | Check auditing, DAC, log availability, `dontaudit`, exact node, and mode. |
| "Enforcing mode means every domain is tightly confined." | Policies, permissive/unconfined domains, and exceptions still matter. |
| "SELinux stops all container escapes." | Kernel/runtime flaws, privileged/sockets/APIs, and weak policies can still pose risks. |
| "Kubernetes Pod Security Admission fixes SELinux labels." | Admission checks certain config fields; node/volume labeling is a separate layer. |
| "Image scanning checks node SELinux." | Image scans/SBOMs do not verify MAC enforcement or mounted volume labels. |

## 24. Self-assessment checklist

Check items off only when you can **explain and point to supporting evidence**:

- [ ] I can distinguish DAC/ACL, read-only mounts, and SELinux MAC.
- [ ] I understand both subject processes and target objects carry security contexts.
- [ ] I can read `user:role:type:level` and identify domains, types, and MCS categories.
- [ ] I can explain why two containers sharing a type yet holding different categories cannot read each other's volumes.
- [ ] I know how to run `getenforce`, `sestatus`, `ls -Z`, and `ps -eZ` where host-supported.
- [ ] I know when to inspect `/proc/self/attr/current` and the limits of that check.
- [ ] I distinguish `:z` and `:Z` on bind mounts without confusing them with `:ro`/`:rw`.
- [ ] I understand `:z`/`:Z` relabeling can change labels on **host source paths**.
- [ ] I never use system directories or production data to test relabeling.
- [ ] I distinguish named volumes, bind mounts, `emptyDir`, PVC/CSI, and `hostPath`.
- [ ] I know `fsGroup` does not resolve SELinux denials by itself.
- [ ] I can read `securityContext.seLinuxOptions` and understand why manual category assignment is risky.
- [ ] I know how to locate AVCs and read `scontext`, `tcontext`, `tclass`, and denied permissions.
- [ ] I can separate misconfiguration denials from out-of-design access denials.
- [ ] I do not disable SELinux, grant privileged mode, or run `chmod 777` as default fixes.
- [ ] I completed at least two labs and recorded **command → output → observation → test limitations**.
- [ ] I can connect SELinux with image integrity, secrets, Pod policies, runtime monitoring, and incident response.

### Review questions with brief answers

1. **How does SELinux differ from Unix permissions?** Unix/DAC relies on identity and permission bits; SELinux/MAC relies on policy, labels, and operations, able to block even when DAC allows.
2. **What are the parts of an SELinux label?** `user:role:type:level`; for containers, type and MCS categories are typically most critical.
3. **What problem does MCS solve?** Helps isolate data between processes/workloads sharing a domain yet assigned different categories.
4. **How do Enforcing and Permissive differ?** Enforcing blocks policy denials; Permissive typically logs without SELinux blocking.
5. **`:z` vs. `:Z`?** `:z` sets shared labels; `:Z` sets private container/workload labels.
6. **Can `:Z,ro` modify host labels?** Yes; source relabeling occurs during mount preparation and is separate from writeability inside the container.
7. **Why can a volume with the right SELinux label still refuse writes?** DAC/ACL, UID mapping, or mount mode/storage driver may deny it.
8. **Why avoid relabeling all of `/home`?** Alters host file labels beyond container scope, risking security/operational failures for other users/services.
9. **Is `fsGroup` an SELinux category?** No; `fsGroup` governs volume group permissions, while SELinux categories are part of security labels.
10. **What does an AVC reporting denied `search` on a directory mean?** Policy denied directory search/traverse; inspect full context/class/path.
11. **If no AVC is found, is it definitely DAC?** No; verify auditing, mode, `dontaudit`, right node, and other error sources.
12. **When is a denial a good sign?** When a process attempts to access resources outside its trust boundary that policy rightly blocks.
13. **Do image scans detect wrong SELinux labels on a live PVC?** No; runtime/volume inspection on the node is needed.
14. **Does SELinux replace NetworkPolicy/RBAC?** No. They protect distinct permission, API, and network boundaries.
15. **How should two Pods share data cleanly when MCS conflicts?** Purpose-built shared volume/access patterns and shared labels per runtime/CSI and policy; avoid overly broad rules.

## 25. References and further study

Use the following sources to check details against **actual SELinux policy, Linux kernel, Docker/Podman, and Kubernetes versions**; type/context names vary across distributions:

- [SELinux Project](https://selinuxproject.org/) — SELinux foundations and documentation.
- [Red Hat — Using SELinux](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/using_selinux/index) — contexts, policies, troubleshooting, and label management on Red Hat systems.
- [Linux manual — selinux(8)](https://man7.org/linux/man-pages/man8/selinux.8.html) — SELinux concepts and states.
- [Linux manual — getenforce(8)](https://man7.org/linux/man-pages/man8/getenforce.8.html), [restorecon(8)](https://man7.org/linux/man-pages/man8/restorecon.8.html) — checking modes and restoring file contexts.
- [Docker — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/) — mounting host paths and engine SELinux `z`/`Z` options.
- [Docker — Engine security](https://docs.docker.com/engine/security/) — context across runtime defense layers.
- [Podman — `podman run`](https://docs.podman.io/en/latest/markdown/podman-run.1.html) — volume relabeling and SELinux in Podman environments.
- [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — `seLinuxOptions`, `fsGroup`, and related settings.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — volume lifecycles and semantics.
- [Kubernetes — CSI](https://kubernetes.io/docs/concepts/storage/volumes/#csi) — storage drivers and capabilities.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — security context constraints and workload classes.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final) — lifecycle container defense.

**Transition takeaway:** SELinux adds a **label + policy** boundary to Linux permissions, especially critical for volumes. Concluding what a workload can read or write requires tracing **process context → volume/file context → MCS → DAC/ACL → mount mode → driver/runtime → active policy**. This verification mindset carries directly into host hardening, secret protection, Pod/Kubernetes design, runtime monitoring, and incident response in DEVSECOPS_CONTAINER_SECURITY.
