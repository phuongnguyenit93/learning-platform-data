# Configuring securityContext at the Pod and Container Levels

## Lesson Objectives

An image can run successfully on a developer's machine but fail when deployed to Kubernetes because the container attempts to run with an invalid UID, cannot write to a data directory, requires a Linux capability that has been dropped, or attempts to change permissions after startup. Conversely, a Pod can be in the `Running` state while still running as root, with a writable filesystem and excessive privileges. In Kubernetes, **`securityContext` is a key mechanism for specifying the operating system identity and privilege boundaries of processes inside a Pod/container**.

This lesson is part of the **Workload Security** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module: covering Pod/Deployment orchestration through deployment, updates, monitoring, and troubleshooting workloads according to desired state. It focuses on how to **configure security settings at the right Pod or container level**, understand inheritance and override rules, combine them with Pod Security Admission (PSA), and verify behavior through a safe lab. Do not assume that a `securityContext` alone can replace all cluster security layers.

After completing this lesson, you will be able to:

1. Explain the difference between `Pod.spec.securityContext` and `Pod.spec.containers[].securityContext`, as well as fields that are **valid at only one level**.
2. Configure UID/GID using `runAsUser`, `runAsGroup`, and `runAsNonRoot`; understand their relationship with the image's `USER` instruction.
3. Use `fsGroup`, `supplementalGroups`, and `fsGroupChangePolicy` conditionally to enable non-root applications to access persistent volumes.
4. Restrict privileges via `privileged: false`, `allowPrivilegeEscalation: false`, and `capabilities.drop: ["ALL"]`; only add back capabilities that are proven necessary.
5. Configure `readOnlyRootFilesystem: true` and provide separate writable volumes, without confusing the image's root filesystem with a PVC/`emptyDir`.
6. Distinguish `seccompProfile`, `appArmorProfile`, `seLinuxOptions`, and `sysctls` by Linux platform, Node, and runtime support.
7. Identify Pod Security Standards **Privileged, Baseline, Restricted** and PSA modes `enforce`, `warn`, and `audit`; understand that Restricted is not a single `securityContext` field.
8. Effectively interpret admission errors, `CreateContainerConfigError`, `RunAsNonRoot`, `permission denied`, `Read-only file system`, and `Operation not permitted` without indiscriminately opening up permissions.
9. Test a **non-root Pod with dropped capabilities, RuntimeDefault seccomp, and a read-only root filesystem** on a dedicated kind cluster; verify UID/GID, dedicated writable directories, and a negative dry-run case rejected by PSA.
10. Build a review checklist and migration plan to transition legacy workloads to a **least privilege** model, with verification evidence and rollback.

**Safety Principles:** Do not use this lesson to apply `privileged: true`, mount `/var/run/containerd.sock`, use `hostPath: /`, or modify dangerous sysctls on shared clusters. The lab manifests create simple workloads in a dedicated namespace without Secrets or production data. If a Kubernetes version, OS, or container runtime does not support a field, verify the actual API and driver before deploying.

## 1. What Is securityContext and Where Does It Live?

### 1.1. A Pod Has Two Security Configuration Scopes

A Kubernetes manifest has two locations:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: security-example
spec:
  securityContext:                 # POD LEVEL
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
  containers:
    - name: app
      image: busybox:1.36
      securityContext:             # CONTAINER LEVEL
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

- `spec.securityContext` defines **Pod-level** security attributes: some apply to all containers unless overridden, while others relate to volumes and group permissions at the Pod level.
- `spec.containers[].securityContext` defines **per-container** attributes. For fields present at both levels, the container-level value **takes precedence** over the Pod-level value.
- Not every field exists at both levels. For example, `fsGroup` belongs to the Pod, whereas `readOnlyRootFilesystem` and `capabilities` are container configurations.
- Configuration takes effect at runtime **when creating the container/Pod**; editing a Deployment template typically creates a new Pod revision rather than dynamically changing the UID/GID of an already running process.

A Pod with two containers can share a network namespace and volumes, yet **does not have to share the same UID, capabilities, or root filesystem policy**. Therefore, Pod-level settings should reflect a common baseline, and containers should override only when there is a reviewed justification.

### 1.2. Relationship Diagram

```mermaid
flowchart TB
    A["Pod template"] --> P["spec.securityContext"]
    A --> C["spec.containers[]"]
    P --> SH["Default identity,<br/>fsGroup, groups, seccomp..."]
    C --> C1["Container app<br/>dedicated securityContext"]
    C --> C2["Container sidecar<br/>dedicated securityContext"]
    SH --> C1
    SH --> C2
    C1 --> R1["Linux process UID/GID,<br/>caps, rootfs, LSM"]
    C2 --> R2["Linux process UID/GID,<br/>caps, rootfs, LSM"]
```

**Logical diagram:** Actual enforcement depends on the Node operating system (Linux/Windows), CRI runtime, kubelet, image, Linux security modules, and admission policies. Not all fields take effect across every platform.

### 1.3. Classification Table of Key Fields

| Attribute | Pod Level | Container Level | Purpose |
|---|---|---|---|
| `runAsUser` | Yes | Yes | Process UID |
| `runAsGroup` | Yes | Yes | Process primary GID |
| `runAsNonRoot` | Yes | Yes | Require not running as UID 0 |
| `fsGroup` | Yes | No | Supplemental group for supported volumes |
| `supplementalGroups` | Yes | No | Supplemental groups for processes |
| `supplementalGroupsPolicy` | Yes, when supported by API/node | No | How groups from the image are handled |
| `fsGroupChangePolicy` | Yes | No | Controls when filesystem ownership is changed |
| `seccompProfile` | Yes | Yes | Syscall filtering when supported by runtime |
| `appArmorProfile` | Yes in supported versions | Yes in supported versions | Restrict behavior via AppArmor |
| `seLinuxOptions` | Yes | Yes | SELinux context/label |
| `sysctls` | Yes | No | Allowed namespace-scoped kernel parameters |
| `windowsOptions` | Yes | Yes | Windows security options |
| `privileged` | No | Yes | Privileged container mode |
| `allowPrivilegeEscalation` | No | Yes | Prevent privilege escalation via exec when effective |
| `capabilities.add/drop` | No | Yes | Modify the Linux capabilities set |
| `readOnlyRootFilesystem` | No | Yes | Prohibit writing to the container's root filesystem |
| `procMount` | No | Yes | `/proc` mount mode per runtime/policy |

**Note:** Resource types may appear in API references as `PodSecurityContext` and `SecurityContext`. This table reflects commonly supported Linux fields in modern Kubernetes versions; **check API versions and feature support** before copying newer fields such as `supplementalGroupsPolicy`.

### 1.4. What Is NOT Part of securityContext

These choices are equally critical for security, but **live in other fields or APIs**:

- `serviceAccountName` and `automountServiceAccountToken`: identity for calling the Kubernetes API and token mounting behavior.
- `hostNetwork`, `hostPID`, `hostIPC`: selection of host namespaces.
- `volumes` and `volumeMounts`, especially `hostPath`, `readOnly`, and `mountPropagation`.
- `image`, digest/signature verification, and `imagePullSecrets`.
- `resources.requests/limits`, `NetworkPolicy`, RBAC, Secret, and node affinity.
- Pod Security Admission, ValidatingAdmissionPolicy, and policy engines.

Setting `runAsNonRoot: true` **does not automatically block a Pod from accessing the Kubernetes API**, does not block Internet egress, and does not verify whether an image has vulnerabilities. `securityContext` is **one layer** of defense in depth.

## 2. Inheritance and Override Rules Between Pod and Container

### 2.1. Container Overrides Corresponding Fields

Example of a Pod with two containers:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: two-processes
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 20001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: busybox:1.36
      command: ["/bin/sh", "-c", "id; sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
    - name: metrics
      image: busybox:1.36
      command: ["/bin/sh", "-c", "id; sleep 3600"]
      securityContext:
        runAsUser: 10002
        runAsGroup: 10002
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

Explanation:

- `api` uses UID/GID 10001 defined at the Pod level.
- `metrics` overrides UID/GID to 10002; it still inherits `runAsNonRoot: true` and the `RuntimeDefault` seccomp profile when not overridden.
- Both can receive `fsGroup: 20001` as a supplemental group via the applicable Pod/volume mechanism.
- `allowPrivilegeEscalation` and `capabilities` are declared **inside each container**; one container's settings **do not automatically apply** to the other.
- The BusyBox image is purely illustrative; production workloads must verify that both applications run properly under their respective UIDs and writable paths.

### 2.2. Precedence Does Not Mean "Container Clears the Entire Pod securityContext"

When a container sets `runAsUser`, it overrides **only that field**; it does not remove Pod-level `fsGroup` or `seccompProfile`. Similarly, writing `securityContext: {}` on a container **does not disable the Pod-level securityContext**.

However, Pod-level `runAsNonRoot: true` is not an immutable barrier if a container is permitted to override the related fields. **PSA/admission** can block overrides that violate Restricted; do not treat Pod-level declarations as sufficient if deployers are allowed arbitrary container overrides.

### 2.3. Kubelet, Runtime, and Admission All Participate

A Pod change can fail at different stages:

```text
kubectl apply
    |
    v
API schema + admission (PSA / policy engines)
    |
    v
Scheduler selects a Node
    |
    v
kubelet prepares volumes and creates container spec
    |
    v
CRI runtime / kernel applies UID, groups, caps, seccomp, LSM, mounts
    |
    v
Application starts and performs I/O
```

**A successful `kubectl apply` does not prove the container has the required permissions or will run properly.** Conversely, a Pod rejected by admission never reaches kubelet container creation.

### 2.4. Questions to Ask Before Deciding Which Level to Configure

- Should every container in the Pod run non-root? Usually **yes**; set a Pod-level baseline and verify each container.
- Do the app and sidecar need different UID/GIDs? Set specific container-level overrides while keeping the non-root baseline.
- Does a PVC need a shared group for writes? Use **Pod-level** `fsGroup`, combined with supported volume ownership/drivers.
- Does each container have different writable filesystem paths? Set `readOnlyRootFilesystem` **per container** and mount ephemeral/PVC storage where needed.
- Does a sidecar need an additional capability? Evaluate that container individually; **do not grant extra privileges across all containers**.
- Is there a shared Seccomp/AppArmor baseline? Use Pod-level where supported by your Kubernetes version, and override at the container level only after review.

**Governance preference:** use Pod-level for shared attributes and container-level for privileges that can be minimized per container. When multiple containers, sidecars, or injected agents are present, review the **entire** final PodSpec after admission and injection.

## 3. Process Identity: runAsUser, runAsGroup, runAsNonRoot

### 3.1. UID 0 and Non-Root Accounts

On Linux, UID 0 is root in the corresponding identity namespace; running an application process as root can increase impact if the image or process is compromised. **Non-root** reduces file and process manipulation privileges, though it does not eliminate all risk if a container has powerful capabilities, sensitive host volumes, or broad Kubernetes API permissions.

Example:

```yaml
securityContext:
  runAsUser: 10001
  runAsGroup: 10001
  runAsNonRoot: true
```

Values:

- `runAsUser: 10001` instructs the container process to run as UID 10001 instead of the image's default UID.
- `runAsGroup: 10001` sets the primary GID to 10001.
- `runAsNonRoot: true` requires that the process not run as UID 0, checked by kubelet/runtime based on determinable UID information.

**Both the check and an explicit identity are needed:** `runAsNonRoot: true` does not automatically pick a non-root UID for the app; if the image implicitly uses UID 0, container creation may be rejected. Likewise, picking an arbitrary UID alone does not prove the filesystem or application supports that UID.

### 3.2. Relationship with Dockerfile USER

An image can define:

```dockerfile
FROM busybox:1.36
USER 10001:10001
CMD ["sleep", "3600"]
```

This Dockerfile illustrates building an image that **selects UID/GID in the image layer**. If the Pod does not specify `runAsUser`, the runtime typically uses the identity declared by the image. When the Pod or container specifies a UID, the runtime configuration can override the image `USER`.

**Do not assume an image is non-root without verification.** Images may declare a username string rather than a numeric UID, preventing kubelet from verifying non-root status in some cases when only `runAsNonRoot` is set; when this error occurs, use a numeric UID documented as supported by the image rather than blindly removing `runAsNonRoot`.

### 3.3. Pitfall: Setting runAsUser Without runAsGroup

A Pod that sets `runAsUser: 10001` without `runAsGroup` can still end up with **primary GID 0** depending on the image and runtime. That can unintentionally allow write access to files or directories owned by group `root`.

When you want clear boundaries, set **both a non-zero UID and non-zero GID**, verify with `id` inside the container, and inspect volume ownership. Do not treat `runAsNonRoot` as meaning "all groups are non-root."

### 3.4. Verifying Inside a Running Pod

For a running Pod where `exec` is permitted:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  exec <POD_NAME> -c <CONTAINER_NAME> -- id

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  exec <POD_NAME> -c <CONTAINER_NAME> -- sh -c 'id -u; id -g; id -G'
```

The output **observes the identity of the executed `id` process**, which typically shares the container's configured user; it does not prove that no process in the container later changed its UID. Evaluating the entire process tree requires appropriate observability tooling and authorization.

Do not `exec` into production containers holding Secrets solely to "check if it's root" when equivalent telemetry or admission reports exist and exec access is restricted by policy.

### 3.5. Common Errors with runAsNonRoot

Error messages may look like:

```text
container has runAsNonRoot and image will run as root
```

or:

```text
container has runAsNonRoot and image has non-numeric user
```

Meaning: kubelet cannot verify a process identity that satisfies the requirement, or the image specifies root.

**Remediation:**

1. Determine the image `USER` and entrypoint from a trusted source.
2. Select a non-root UID/GID supported by the application.
3. Ensure writable directories and binaries have appropriate permissions.
4. Test in lab/staging with explicit `runAsUser`/`runAsGroup`.
5. Keep `runAsNonRoot: true`; do not solve this with `privileged: true`.

### 3.6. Non-Root Does Not Mean Capabilities Can Be Ignored

Linux capabilities divide privileges that were historically concentrated in root. A non-root process can still hold capabilities granted by the runtime or added in the manifest. Therefore:

- A non-zero UID reduces some privileges but **does not automatically drop capabilities**.
- A non-root container can still access sensitive data if mounted and permitted by file permissions.
- Seccomp, AppArmor, SELinux, PSA, and NetworkPolicy must be evaluated together.

**Principle:** process identity is one layer, not the complete security model.

## 4. Linux Groups and Volume Access: fsGroup, supplementalGroups

### 4.1. Why Do Non-Root Containers Often Hit Permission Denied on PVCs?

Suppose a container runs with:

```text
UID=10001, primary GID=10001
PVC /data owner=root, group=root, mode=0750
```

An application creating `/data/state.json` may receive:

```text
mkdir /data/cache: permission denied
```

This is not because Kubernetes "failed to mount the PVC"; the volume may be mounted successfully while **the process UID/GID lacks filesystem write permissions**. Before changing configuration, inspect the actual mount permissions, image UID/GID, and storage driver.

### 4.2. What Is fsGroup?

Configured at the Pod level:

```yaml
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    fsGroup: 20001
```

When supported, `fsGroup: 20001` adds group 20001 to the process's groups and allows kubelet/CSI to configure group permissions on **certain supported volume types** so the container can write data under that group.

Conceptually:

```text
Before:
/data  root:root   mode 0750
process groups: 10001

After volume preparation with fsGroup, if supported by driver:
/data  root:20001  mode granting group access
process groups: 10001,20001
```

This is a conceptual diagram and **does not guarantee identical chown/chmod behavior across every CSI/storage backend**. With root-squashed NFS, read-only filesystems, and various drivers or volume modes, ownership handling can differ or be unsupported.

### 4.3. fsGroup vs. runAsGroup

| Field | Role |
|---|---|
| `runAsUser` | User ID under which the process runs |
| `runAsGroup` | Primary group ID of the process |
| `fsGroup` | Group associated with access to supported volumes, typically as a supplemental group |
| `supplementalGroups` | Additional supplemental GIDs |

Do not treat `fsGroup` as a way to "run the app with that GID" instead of `runAsGroup`. For instance, a process having primary GID 10001 and supplemental group 20001 is valid, and its primary GID remains 10001.

### 4.4. supplementalGroups and Groups Defined in the Image

```yaml
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 20001
    supplementalGroups:
      - 30001
      - 30002
```

Kubernetes may also **merge supplemental groups defined in the image's `/etc/group`** by default in certain versions, giving the process groups not explicitly shown in the PodSpec. This can cause unexpected file read/write permission differences when an image changes.

If your cluster supports `supplementalGroupsPolicy`, you can restrict how merging behaves:

```yaml
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 20001
    supplementalGroupsPolicy: Strict
```

**Version-aware:** `supplementalGroupsPolicy` depends on Kubernetes version, feature availability, and Node support. On unsupported deployments, the field may be rejected by the API, ignored, or cause Pods to fail scheduling/startup depending on the version. **Do not copy this snippet into production before verifying.** Default behavior such as `Merge` and `Strict` support must be checked against the actual API server.

### 4.5. fsGroupChangePolicy and Startup Overhead

When a volume contains hundreds of thousands of files, recursively changing group ownership/permissions at mount time can take a very long time. Pod-level field:

```yaml
spec:
  securityContext:
    fsGroup: 20001
    fsGroupChangePolicy: OnRootMismatch
```

The intent is to **only apply permission changes when ownership/mode on the volume root directory does not match expectations**, reducing overhead in supported cases. `Always` can cause kubelet to inspect/update permissions more broadly.

**Limitation:** How `fsGroupChangePolicy` behaves depends on volume type and CSI driver. When a CSI driver delegates volume mount group management via the corresponding CSI capabilities, kubelet **does not necessarily** perform recursive chown, and the field may not behave as expected.

### 4.6. CSI Drivers and Volumes That Cannot Be Chowned Like Local Disk

An NFS share, cloud file service, or CSI volume with custom ACLs may:

- Prevent container UIDs from changing owners due to root-squash.
- Allow access only via server-side identity/ACL.
- Provide driver-specific mount options or uid/gid parameters.
- Ignore or reject certain ownership operations during setup.
- Operate under restricted access modes or volume modes.

Therefore, **not every PVC write error can be solved with `fsGroup`**. Inspect `mountPath`, `volumeMounts.readOnly`, process UID/GID, filesystem permissions, and CSI documentation.

### 4.7. Raw Block Is Not the Same as Filesystem Permissions

A PVC with `volumeMode: Block` exposed via `volumeDevices.devicePath` is a **block device node**, not a filesystem directory. Setting `fsGroup` is not a portable way to grant read/write access to raw block devices: device permissions, runtime device policy, and CSI implementation govern access.

**Do not enable `privileged: true`, mount `hostPath: /dev`, or format devices to "fix" EACCES.** When production workloads genuinely require raw Block devices, coordinate with storage/security teams and use supported drivers and runtimes.

### 4.8. Safe Troubleshooting Order for Directory Permissions

1. Verify the Pod mounts **the intended PVC and path**.
2. Inspect `runAsUser`, `runAsGroup`, `fsGroup`, `supplementalGroups`, and process `id`.
3. Inspect path/mode using **read-only** `stat` or `ls -ld` if permitted.
4. Check whether the volume is mounted read-only.
5. Check CSI/fsGroup semantics, ACLs, SELinux policies, and mount events.
6. In staging, test provider-supported UID/GID and volume provisioning policies.
7. Only modify production data permissions after review and backups; never default to `chmod -R 777`.

**Conclusion:** Runtime permissions must align with **data permissions**. Running non-root when data is unwritable is not a reason to revert to root; it is a signal to fix ownership/volume design in a controlled manner.

## 5. Linux Capabilities: Reducing Privileges Instead of Full Root

### 5.1. What Is a Capability?

On Linux, privileges traditionally bundled under UID 0 are divided into **capabilities**, such as:

- `NET_BIND_SERVICE`: bind privileged network ports under kernel/runtime conditions.
- `NET_ADMIN`: manage certain network configurations.
- `SYS_ADMIN`: a very broad set of powerful system operations; especially sensitive.
- `CHOWN`, `FOWNER`, `DAC_OVERRIDE`, `SETUID`, `SETGID`: permissions related to users, files, and identities.

Containers often receive a default set of capabilities depending on the CRI/runtime. Do not rely on "the image runs as non-root" to assume the process **has no capabilities**.

### 5.2. Drop ALL Is a Baseline Worth Considering

At the container level:

```yaml
securityContext:
  capabilities:
    drop:
      - ALL
```

This requests removing default Linux capabilities that might otherwise be granted to the container, reducing privilege escalation paths if the application is compromised.

You still need `runAsNonRoot` and other controls; `drop: ["ALL"]` does not make a `hostPath` mount safe, does not revoke the Pod's RBAC/token permissions, and does not validate application data.

### 5.3. Add Back Only When Truly Necessary

If an application **truly** needs to bind a port below 1024 on a platform with these semantics, a common capability is:

```yaml
securityContext:
  capabilities:
    drop:
      - ALL
    add:
      - NET_BIND_SERVICE
```

Before adding it:

1. Verify whether the application can listen on port **8080** or another unprivileged port.
2. Use Service `port: 80` → `targetPort: 8080` so clients still call port 80.
3. Check whether the kernel, runtime, and network namespace actually restrict privileged ports as expected.
4. Add `NET_BIND_SERVICE` only if a real need remains and it has been reviewed.

**Never add `SYS_ADMIN`, `NET_ADMIN`, or `DAC_OVERRIDE` to fix generic Permission denied errors.** These capabilities expand the attack surface significantly.

### 5.4. Example: Running an App on Port 8080

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: app
spec:
  selector:
    app: web
  ports:
    - port: 80
      targetPort: 8080
```

This Service pairs with a Pod listening on 8080. **A Service does not enable a process to bind port 80**, and declaring `containerPort: 8080` is only metadata; the application itself must actually listen on 8080.

### 5.5. Privilege Level Is More Than Just the Capability Set

A process can have UID 0 with dropped capabilities, or be non-root with a specific capability granted. Actual risk also depends on:

- User namespaces and UID mappings.
- Mounts/`hostPath` and filesystem permissions.
- Seccomp and LSM constraints.
- Kubernetes API credentials.
- Network reachability and container runtime/socket access.
- Kernel vulnerabilities and Node hardening.

**Do not treat a single field as a Pod's "safety score."** Review `securityContext` as an interconnected set of restrictions.

## 6. privileged and allowPrivilegeEscalation

### 6.1. privileged: false Is Not the Only Safety Setting

At the container level:

```yaml
securityContext:
  privileged: false
```

This avoids launching a "privileged container" in the runtime. Privileged containers typically receive very broad privileges, weakening kernel and device isolation boundaries and rendering many hardening layers ineffective.

**Do not set `privileged: true` for normal web or database applications.** Certain Node, CNI, or CSI agents genuinely require strong permissions, but they belong in platform-specific namespaces with dedicated policies and threat models; never copy their privileges into application workloads.

### 6.2. allowPrivilegeEscalation: false and no_new_privs

```yaml
securityContext:
  allowPrivilegeEscalation: false
```

On Linux with supporting runtimes, this setting ties into the **`no_new_privs`** mechanism, restricting processes from gaining additional privileges when executing binaries (for example via setuid files or file capabilities). It **does not** strip permissions the process already holds; combine it with `capabilities.drop: ["ALL"]`, a non-root UID, and other restrictions.

**Important exception:** For privileged containers or containers holding `CAP_SYS_ADMIN` under conditions documented by Kubernetes, `allowPrivilegeEscalation` effectively remains true. Do not expect setting it to `false` to neutralize the risks of `privileged` or `SYS_ADMIN`.

### 6.3. Comparing Three Commonly Paired Settings

```yaml
securityContext:
  privileged: false
  allowPrivilegeEscalation: false
  capabilities:
    drop: ["ALL"]
```

| Field | Primary Protection | Does Not Protect Against |
|---|---|---|
| `privileged: false` | Prevents running in privileged mode | Root UID, mounts, Secrets, RBAC roles |
| `allowPrivilegeEscalation: false` | Blocks privilege gain via exec using `no_new_privs` | Existing privileges, network egress |
| `capabilities.drop: ["ALL"]` | Drops Linux capabilities set | Unfiltered syscalls, AppArmor, Kubernetes API |

This is a strong baseline for many applications, yet **it is not an absolute guarantee against Node compromise**; Node/kernel/CRI patching, Secret protection, and network controls remain necessary.

### 6.4. Warning About setuid and Helper Tools

Legacy applications may rely on setuid binaries or helper tools requiring capabilities for file or network operations. After enabling `allowPrivilegeEscalation: false` or `drop ALL`, they may fail with:

```text
Operation not permitted
Permission denied
```

Identify the **specific syscall or operation**, and determine whether the task can be handled by a separate service, a bootstrap workflow, or a least-privilege API. **Do not turn off all three fields** just to clear the logs.

### 6.5. procMount and Process Information Access

The container-level `procMount` field controls how `/proc` is mounted depending on options and runtime support. Non-default or unrestricted modes have special requirements and may be blocked by PSA. For normal application workloads, **keep the default**; web apps do not need host `/proc` exposure or altered `procMount`.

If a specialized agent needs to inspect host processes, it is a privileged platform workload requiring dedicated architecture and admission controls, not an ad-hoc exception in a Restricted namespace.

## 7. readOnlyRootFilesystem: Restricting Where a Container Can Write

### 7.1. Image Root Filesystem vs. Data Volumes

Set at the **container level**:

```yaml
securityContext:
  readOnlyRootFilesystem: true
```

This instructs the runtime to mount the **container's root filesystem** read-only, preventing modifications to binaries or configs inside the container image layer if the application is compromised.

Distinguish clearly:

- `readOnlyRootFilesystem: true` **does not automatically make PVCs, Secrets, or `emptyDir` volumes read-only**.
- Separate volumes can still be writable according to their mount mode and filesystem permissions.
- It does not restrict network connections, RBAC/token permissions, or malicious code already present in the image.
- `volumeMounts[].readOnly: true` controls **one specific mount**, not the entire root filesystem.

### 7.2. Providing Writable Paths Based on App Needs

Many applications need to write to `/tmp`, caches, PID/socket files, working directories, or data directories. Instead of making the entire rootfs writable, mount volumes for the exact paths needed:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: readonly-root-example
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          printf 'temporary\n' > /tmp/test.txt
          cat /tmp/test.txt
          exec sleep 3600
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: tmp
          mountPath: /tmp
  volumes:
    - name: tmp
      emptyDir: {}
```

Here `/tmp` is a separate volume and can be written to subject to applicable permissions, while other root paths remain read-only. **Inventory each application:** Java, Python, or Node images may require writable directories outside `/tmp` or have startup logic creating files in unexpected paths.

### 7.3. Read-Only Volume Mounts Remain a Distinct Layer

```yaml
volumeMounts:
  - name: app-config
    mountPath: /etc/app-config
    readOnly: true
```

You can combine:

- Read-only root filesystem.
- ConfigMap and Secret/projected token volumes mounted read-only.
- Data PVCs mounted read-write when needed by the app and permitted.
- `emptyDir` strictly for cache/tmp data that can be lost when the Pod is replaced.

**Do not treat `emptyDir` as a persistent volume.** It is deleted with the Pod; `emptyDir.medium: Memory` counts against memory accounting, so size resource limits and capacity appropriately for the backend.

### 7.4. Safe Verification in a Lab Pod

```bash
kubectl --context <APPROVED_CONTEXT> -n <LAB_NAMESPACE> \
  exec <POD_NAME> -- sh -c 'touch /etc/should-fail 2>&1 || echo EXPECTED_READ_ONLY'

kubectl --context <APPROVED_CONTEXT> -n <LAB_NAMESPACE> \
  exec <POD_NAME> -- sh -c 'touch /tmp/should-succeed && echo TMP_WRITABLE'
```

**Run only in a lab Pod you own.** If `/etc` has a separate mount or the image lacks `touch`, the output may differ; distinguish UID/permission errors from read-only mounts using the PodSpec and mount layout. Never test writes against production `hostPath` or PVCs.

### 7.5. Read-Only Rootfs Does Not Replace Image Supply-Chain Security

Image digest pinning, signature/trust verification, vulnerability scanning, SBOMs, and runtime monitoring remain essential. An attacker can still exploit a process or write to a mounted volume even when the root filesystem is read-only; this mechanism **reduces the writable surface**, not all risks.

## 8. seccompProfile: Controlling System Calls

### 8.1. Role of Seccomp

Seccomp allows the Linux runtime/kernel to restrict the **syscalls** a process can invoke. It complements UID, Linux capabilities, and AppArmor/SELinux rather than replacing them.

Pod-level example:

```yaml
spec:
  securityContext:
    seccompProfile:
      type: RuntimeDefault
```

With `RuntimeDefault`, the runtime applies the default profile provided by that platform. **The exact contents of that profile are not identical across containerd, CRI-O, Docker, and all versions.**

### 8.2. Three Common Seccomp Profile Types

| `type` | Meaning | Notes |
|---|---|---|
| `RuntimeDefault` | Default profile of the CRI runtime | Reasonable baseline for Linux applications |
| `Localhost` | Custom profile stored on the Node | Must be installed and managed on every Node that may run the Pod |
| `Unconfined` | No seccomp profile filter applied | Does not meet the Restricted baseline; requires a reviewed exception |

Localhost example:

```yaml
spec:
  securityContext:
    seccompProfile:
      type: Localhost
      localhostProfile: profiles/my-app.json
```

**This is an illustrative snippet, not a ready-to-apply manifest.** `localhostProfile` points to a path relative to the seccomp profiles directory used by kubelet on the Node, not a path inside the container. If the profile is missing on the Node where the Pod is scheduled, the container may fail to start.

### 8.3. Inheritance and Overrides

Set the `seccompProfile.type: RuntimeDefault` baseline under Pod `spec.securityContext`. If a specific container requires an approved custom profile, it can override it using `containers[].securityContext.seccompProfile`.

**Do not use container-level `Unconfined` to arbitrarily disable the baseline**; Pod Security Admission and policy engines may reject it. Likewise, leaving `seccompProfile` unset does not prove `RuntimeDefault` is applied: kubelet/runtime seccomp defaulting varies by Node and version.

### 8.4. Seccomp Errors and Permission Errors Can Look Identical

A command or app may report:

```text
Operation not permitted
Permission denied
```

The cause could be a syscall blocked by seccomp, a dropped capability, Unix permissions, SELinux/AppArmor, device cgroup restrictions, or a read-only rootfs. Therefore, never infer "EPERM = seccomp" from the message alone.

Safe investigation:

1. Separate **admission/startup** errors from **runtime syscall** errors.
2. Inspect the Pod/container PodSpec and Events.
3. Review audit/kernel/runtime logs via the platform team if authorized.
4. Reproduce in staging using `RuntimeDefault` and approved observability tools.
5. If a custom profile is needed, deploy versioned policies uniformly across Node pools and canary first.

**Do not immediately switch to `Unconfined` just to make the error disappear.** That may unnecessarily weaken security.

## 9. AppArmor and SELinux: Node-Level Security Modules

### 9.1. AppArmor Restricts Actions Using Profiles

AppArmor is a Linux security module supporting Mandatory Access Control (MAC), using profiles to restrict process operations on files, networks, and system resources. In Kubernetes versions supporting the structured field:

```yaml
spec:
  securityContext:
    appArmorProfile:
      type: RuntimeDefault
```

Or at the container level:

```yaml
containers:
  - name: app
    securityContext:
      appArmorProfile:
        type: RuntimeDefault
```

**Prerequisites:** The API server, kernel/Node, AppArmor, and CRI runtime must all support this setting. Older clusters may use annotations to select AppArmor profiles; do not mix legacy and structured syntax without checking your Kubernetes version.

### 9.2. Localhost AppArmor Profiles Do Not Live Inside the Image

```yaml
securityContext:
  appArmorProfile:
    type: Localhost
    localhostProfile: my-approved-profile
```

This snippet illustrates the configuration structure: the platform team must install, load, and synchronize the profile across **every Node eligible to run the Pod**. If the scheduler places the Pod on a Node missing the profile, the container may fail to start.

**Never disable AppArmor across an entire Node** to start an app blocked by policy; doing so weakens protection for all other workloads.

### 9.3. SELinux Uses Labels and Contexts

SELinux enforces Mandatory Access Control based on security contexts and system policies. A Pod or container can specify:

```yaml
spec:
  securityContext:
    seLinuxOptions:
      type: container_t
```

This configuration **depends on the Linux distribution, SELinux policy, and version**, and is not universally valid across every Node. Never invent `user`, `role`, `type`, or `level` values without platform team guidance.

For SELinux-managed volumes, relabeling/mount options and CSI capabilities can affect startup times and volume sharing across Pods. **Do not treat an SELinux AVC denial as an ordinary `chmod` issue.**

### 9.4. Comparing Control Mechanisms

| Mechanism | Control Layer | Typical Symptoms |
|---|---|---|
| UID/GID + filesystem mode/ACL | Basic file/process permissions (DAC) | Permission denied when writing `/data` |
| Capabilities | Individual Linux root privileges | Operation not permitted |
| seccomp | Syscall filtering | Syscall denied/terminated by profile |
| AppArmor | MAC via AppArmor profile | Denied file/system operation |
| SELinux | MAC via labels/context | SELinux AVC deny |
| readOnlyRootFilesystem | Container filesystem mount policy | Read-only file system |
| PSA | Pod admission policy | API rejects non-compliant Pod creation |

An operation can be blocked by multiple layers simultaneously. Good troubleshooting identifies the **exact denying layer** via Events, runtime, and audit logs, rather than relaxing every control at once to mask the root cause.

### 9.5. Workload SecurityContext Does Not Install Kernel Policies

A Pod manifest requests using seccomp/AppArmor/SELinux profiles that **already exist or are provided by the runtime**. It does not configure the kernel, load AppArmor policies, or define SELinux rules on the Node. When custom profiles are required, the platform team must manage Node images/configuration, rollouts, and denial observability.

## 10. Sysctls and Linux/Windows Differences

### 10.1. Sysctls Can Be Declared at the Pod Level

```yaml
spec:
  securityContext:
    sysctls:
      - name: net.ipv4.ip_local_port_range
        value: "10240 65535"
```

**Do not apply this example as a required lab.** Kubernetes distinguishes **safe** sysctls permitted under defined conditions from unsafe or insufficiently namespaced parameters. Support depends on the Kubernetes/kernel version and kubelet configuration; defaults and the safe sysctl list may vary.

Do not use privileged containers or modify kubelet's `allowedUnsafeSysctls` in production just to make an app run. If a business need requires sysctl tuning, evaluate kernel impact, workload isolation, benchmarking, platform review, and rollback procedures.

### 10.2. Common Misconceptions

- Configuring a Pod sysctl does not modify Node-wide or other namespaces' settings.
- Root UID inside a container does not automatically grant permission to set disallowed sysctls.
- Increasing `net.core.*` or `net.ipv4.*` will not improve throughput if the bottleneck is the backend, network policies, or resource requests.
- A sysctl allowed on cluster A may be rejected by policy, Node, or version on cluster B.

### 10.3. Windows Containers Use a Different Security Model

Windows supports `windowsOptions` at the Pod/container level where available, for example:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: windows-example
spec:
  os:
    name: windows
  containers:
    - name: app
      image: example.invalid/windows-app:1.0
      securityContext:
        windowsOptions:
          runAsUserName: "ContainerUser"
```

**Do not apply this snippet:** the image is a placeholder, and the Pod requires compatible Windows Nodes and images. Linux fields such as capabilities, SELinux, seccomp, `fsGroup`, or `allowPrivilegeEscalation` **do not carry the same meaning on Windows**. Pod Security Standards include rules conditional on `spec.os.name` in supported versions.

A security manifest designed for Linux must not be copied verbatim to Windows and assumed verified.

### 10.4. User Namespaces / Rootless Are a Separate Dimension

In certain environments, user namespaces map UIDs between the container and the host to reduce the privileges of container-side root on the host. Support depends on Kubernetes, kernel, CRI, and volume drivers, especially for PVCs/CSI.

**Do not equate user namespaces with `runAsNonRoot`**, and do not assume every backend supports UID mapping. Each mechanism must be reviewed against your threat model and compatibility matrix.

## 11. Pod Security Standards and Admission: Where Is securityContext Checked?

### 11.1. Three Pod Security Standards Levels

Kubernetes defines standard Pod security policy tiers:

| Level | Purpose | General Consequence |
|---|---|---|
| **Privileged** | Allows broad privileges/settings needed by platform workloads | Minimal restrictions; high risk if used broadly |
| **Baseline** | Prevents obvious privilege escalation paths | Basic protection for most Pods |
| **Restricted** | Encourages hardening and least privilege | Requires non-root, privilege restrictions, and additional OS/version-dependent rules |

**Do not equate "Restricted" with a single YAML snippet containing every possible security control.** The standard checks a defined set of fields and values; additional hardening such as `readOnlyRootFilesystem: true` may be recommended, yet **is not a mandatory Restricted requirement across all versions**.

### 11.2. Pod Security Admission (PSA)

PSA is a built-in admission controller that applies standards at the namespace scope via labels:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: restricted-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

Three modes:

- `enforce`: rejects non-compliant Pod creation/updates at admission according to enforcement logic.
- `warn`: returns warnings on API requests creating or modifying Pods/workloads that would violate policy.
- `audit`: attaches audit violation annotations for configured audit logging pipelines.

**Warning and audit do not block Pods.** With only `warn`, non-compliant Pods can still be created; never claim a cluster is enforcing policy merely because it emits Restricted warnings.

### 11.3. Limitations of Namespace Labels

User-created namespaces containing different workloads may apply different policies by design. However:

- Permissions to modify namespace labels must be restricted via RBAC and admission controls.
- Policies may include admin-configured exempted users, runtime classes, or namespaces.
- PSA applies at **Pod admission**, while controllers like Deployments may trigger warnings on templates depending on admission handling; ultimately, new Pods are rejected if the spec violates `enforce`.
- PSA does not replace runtime enforcement: a field accepted at admission can still fail if kubelet or the runtime lacks support.
- PSA does not restrict network traffic, ServiceAccount RBAC, image provenance, or data exfiltration.

**Do not change a shared namespace's `enforce` label to `privileged`** just to deploy a failing Pod; doing so weakens the security boundary for the entire namespace.

### 11.4. Why Pin Policy Versions?

`pod-security.kubernetes.io/enforce-version: latest` uses the newest policy version supported by the API server, which works well for fresh labs but can cause **behavior changes during cluster upgrades**.

In production, platform teams often pin a specific version such as `v1.31` or another reviewed release, then upgrade in a controlled manner. **Do not hardcode a single version for every cluster**; choose based on your Kubernetes version and release plan.

### 11.5. Fields Commonly Evaluated by Restricted

For Linux Pods in supported versions, Restricted rules commonly check:

- `runAsNonRoot: true` at the appropriate scope, without `runAsUser: 0`.
- `allowPrivilegeEscalation: false` for every Linux container.
- `capabilities.drop: ["ALL"]`; restricting added capabilities (e.g., only `NET_BIND_SERVICE` per standard/version).
- `seccompProfile.type` set to `RuntimeDefault` or `Localhost` as required; never `Unconfined`.
- No `privileged: true`.
- No host namespaces, `hostPath`, or disallowed `procMount` settings.
- Restrictions on AppArmor/SELinux options, sysctls, volume types, and other fields per policy version.

The authoritative specification is the **PSS rules for your cluster version**, not just examples in a guide. Rules can differ between Linux and Windows and evolve across releases.

### 11.6. PSA Does Not Automatically Fix Pods

PSA does not automatically:

- Change root UID to UID 10001.
- Add `capabilities.drop ALL`.
- Create an `emptyDir` for an app needing `/tmp`.
- Adjust `fsGroup` or PVC ownership.
- Select a seccomp/AppArmor profile for an unsupported image.

It **evaluates and accepts, rejects, or warns**. Manifest authors or an approved mutating admission policy must supply the actual values. Never rely on "a Restricted namespace will automatically harden every Pod."

### 11.7. Platform-Managed Exceptions

Infrastructure workloads such as CNI/CSI plugins or Node logging agents may require host namespaces, privileged mode, or special mounts. Safe management includes:

- Separating them into dedicated namespaces/ServiceAccounts with limited permissions and clear ownership.
- Reviewing the threat model, exception rationale, image provenance, and expiration.
- Using exemptions or admission controls configured by platform owners.
- Avoiding placing regular applications in a privileged namespace just to "avoid errors."

**PSA Restricted is a strong target for application workloads**, but adoption should proceed via **canary/staging** rather than enabling `enforce` on production namespaces with hundreds of uninventoried workloads.

## 12. Least-Privilege Linux Workload Template

### 12.1. Pod Template Suitable for Many Applications

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: hardened-app
  namespace: app
  labels:
    app: hardened-app
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    fsGroup: 20001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "id; exec sleep 3600"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      volumeMounts:
        - name: tmp
          mountPath: /tmp
  volumes:
    - name: tmp
      emptyDir: {}
```

**This is an instructional template.** The `app` namespace must exist, and image, runtime, and volume policies must align; do not treat this manifest as a substitute for production review. Select UID/GID according to the application image rather than assuming every product supports `10001`.

### 12.2. Which Fields Actually Belong to PSA Restricted?

Key distinctions when reviewing:

- Non-root, no privilege escalation, `RuntimeDefault` seccomp, dropping capabilities, and forbidding `privileged` directly serve PSS Restricted.
- `readOnlyRootFilesystem: true` is a **valuable additional hardening control**, but never claim it is universally required by PSA Restricted.
- `fsGroup` aids data permissions when supported by drivers, **not a mandatory value required to pass Restricted**.
- `automountServiceAccountToken: false` reduces token exposure when the app does not call the Kubernetes API; it **lives outside `securityContext` and is not a Restricted requirement**.
- `resources.requests/limits` aid resource management; not all of them are mandated by PSS Restricted.

Distinguish **"passes admission policy"** from **"sufficiently locked down for the app's threat model."** A Pod can pass Restricted while its ServiceAccount still holds overly broad RBAC or unrestricted network egress.

### 12.3. SecurityContext in a Deployment Template

In a Deployment, Pod-level `securityContext` sits at:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
  namespace: app
spec:
  replicas: 2
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: busybox:1.36
          command: ["/bin/sh", "-c", "exec sleep 3600"]
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
            readOnlyRootFilesystem: true
          volumeMounts:
            - name: tmp
              mountPath: /tmp
      volumes:
        - name: tmp
          emptyDir: {}
```

**Watch YAML nesting carefully**: Pod `securityContext` sits at `spec.template.spec.securityContext`, whereas container `securityContext` sits at `spec.template.spec.containers[].securityContext`. Misplacing a field by one indentation level can trigger schema validation errors or silently fail to take effect.

### 12.4. Multi-Container Pods Require Extra Review

An injected service mesh sidecar or logging agent can:

- Override UID/GID or seccomp in its own container.
- Require writable volumes or special capabilities.
- Modify network/iptables setup via an init container.
- Create differences between the initial Pod template and the mutated PodSpec post-admission.

Always inspect the **actual final Pod created**, including `initContainers` and `ephemeralContainers` where applicable. Never review only one container in a Deployment and conclude the entire Pod meets least privilege.

## 13. kind Lab: Running a Non-Root Pod and Testing Restricted Admission

This lab includes **three independent checks**:

1. **Positive test:** create a BusyBox Pod with non-root UID/GID, drop ALL, no privilege escalation, `RuntimeDefault` seccomp, read-only rootfs, and `/tmp` as a writable `emptyDir`.
2. **Negative test:** submit a manifest **violating Restricted** with `--dry-run=server`, observing PSA rejection **without actually creating an insecure Pod**.
3. **Readback/observability:** use `kubectl exec` and `kubectl get/describe` to compare the desired PodSpec against the actual process identity and permissions.

**Important prerequisite:** Run this only on **your own kind cluster**; never on production. This lesson does not execute these commands for you and does not claim verified output on a live Node. If the cluster does not support or enable Pod Security Admission, the negative test may not be rejected; record the environment's actual behavior accurately.

### 13.1. Lab Model and Boundaries

```text
kind cluster:          workload-security-lab
kubectl context:       kind-workload-security-lab
namespace:             workload-security-lab

namespace PSA labels:
  enforce: restricted
  warn: restricted
  audit: restricted

Pod positive:          hardened-probe
Pod negative:          insecure-probe  (server dry-run only)
Image:                 busybox:1.36
Filesystem writable:   emptyDir mounted at /tmp
Node hostPath/PVC:     NOT used
```

To avoid side effects, the image only runs `id`, creates a test file in `/tmp`, and sleeps. No Secrets, ServiceAccount tokens, network egress, or special Node permissions are required.

### 13.2. Tooling and Cluster Preflight

Requirements:

- Compatible `kubectl` and `kind`.
- A container engine supported by `kind` with sufficient resources for a local cluster.
- Ability to pull `busybox:1.36`.
- Permission to create and delete a **lab cluster you manage yourself** with no data to preserve.

```bash
kubectl version --client
kind version
kind get clusters
```

**If `workload-security-lab` already exists, do not delete or overwrite it unless you are certain you own it.** Choose another name and update the context in all commands.

Save local file `kind-security-lab.yaml`:

```yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
```

If the name is available and on your own machine:

```bash
kind create cluster \
  --name workload-security-lab \
  --config kind-security-lab.yaml

kubectl config get-contexts

kubectl --context kind-workload-security-lab \
  cluster-info

kubectl --context kind-workload-security-lab \
  get nodes -o wide
```

**Never rely on an implicit context** during practice. Every cluster-mutating or verification command is pinned via `--context kind-workload-security-lab`.

### 13.3. Create a Dedicated Namespace

Check first:

```bash
kubectl --context kind-workload-security-lab \
  get namespace workload-security-lab
```

Create only if the Namespace does not exist and you own the cluster:

```bash
kubectl --context kind-workload-security-lab \
  create namespace workload-security-lab
```

**If the namespace already holds someone else's resources**, choose a different name and update your manifests rather than deleting that namespace.

### 13.4. Enable PSA Restricted Only for the Lab Namespace

```bash
kubectl --context kind-workload-security-lab \
  label namespace workload-security-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl --context kind-workload-security-lab \
  get namespace workload-security-lab --show-labels
```

On the new lab namespace, these labels declare the policy. **Never apply these labels to a shared namespace**, as `enforce` can block new Pods for other applications.

Inspect further:

```bash
kubectl --context kind-workload-security-lab \
  describe namespace workload-security-lab
```

If the API server does not enable the PSA plugin, you cannot claim the label is enforced merely because `kubectl label` succeeded. Negative tests and admission configuration must verify enforcement.

### 13.5. Positive Manifest: hardened-probe

Save `hardened-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: hardened-probe
  namespace: workload-security-lab
  labels:
    app.kubernetes.io/name: hardened-probe
spec:
  restartPolicy: Always
  automountServiceAccountToken: false
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    fsGroup: 20001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: inspector
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "Process identity:"
          id
          echo "Writable tmp test:"
          printf 'lab-ok\n' > /tmp/marker.txt
          cat /tmp/marker.txt
          echo "Container ready for read-only inspection"
          exec sleep 3600
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      volumeMounts:
        - name: tmp
          mountPath: /tmp
  volumes:
    - name: tmp
      emptyDir: {}
```

Field-by-field breakdown:

| Field | Value | Intent |
|---|---|---|
| `runAsUser` | 10001 | Avoid UID 0 |
| `runAsGroup` | 10001 | Non-zero primary GID |
| `runAsNonRoot` | true | Reject root process configuration |
| `fsGroup` | 20001 | Supplemental volume group where supported |
| `seccompProfile.type` | RuntimeDefault | Use runtime seccomp profile |
| `privileged` | false | Do not run privileged container |
| `allowPrivilegeEscalation` | false | Restrict privilege escalation via exec |
| `capabilities.drop` | ALL | Drop default Linux capabilities |
| `readOnlyRootFilesystem` | true | Prevent writes to the root filesystem |
| `emptyDir → /tmp` | writable if permissions allow | Provide isolated temporary space for the app |
| `automountServiceAccountToken` | false | Do not mount Kubernetes API token when unneeded |
| `resources` | small requests/limits | Keep lab resource usage low |

**No `privileged: true` or `hostPath` is used**; no Node host operations are needed. If the Pod is rejected by admission, RuntimeDefault, or volume permissions, inspect Events to identify the failing layer rather than removing security controls.

### 13.6. Preflight Manifests Against the API Server

```bash
kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  apply --dry-run=server -f hardened-pod.yaml -o name

kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  diff -f hardened-pod.yaml
```

`kubectl diff` may return exit code 1 when differences exist; not every exit code 1 indicates a YAML error. `--dry-run=server` exercises API schema and admission **without creating a real Pod**, so it does not verify runtime, UID, `fsGroup`, or volumes.

Once the API accepts the manifest and the cluster/context is confirmed:

```bash
kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  apply -f hardened-pod.yaml

kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  wait --for=condition=Ready pod/hardened-probe --timeout=180s

kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  get pods -o wide
```

If the Pod stays in `Pending`, `ContainerCreating`, or `CreateContainerConfigError`, **stop validation**; inspect `describe pod` and Events before changing the spec.

### 13.7. Observe UID/GID, Groups, and Application Behavior

```bash
kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  logs pod/hardened-probe -c inspector

kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  exec hardened-probe -c inspector -- id

kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  exec hardened-probe -c inspector -- sh -c 'id -u; id -g; id -G'

kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  exec hardened-probe -c inspector -- cat /tmp/marker.txt
```

Expected results:

- UID is 10001, primary GID is 10001.
- The process may include group 20001 depending on volume/group handling.
- `/tmp/marker.txt` contains `lab-ok`.
- Neither UID 0 nor `privileged` is needed to write into the dedicated temporary volume.

**Supplemental groups can differ across images and runtimes**; do not treat extra groups as evidence of a data leak—inspect actual group merge behavior. For this exercise, verify the values requested by the manifest and understand any differences.

### 13.8. Inspect NoNewPrivs, CapEff, and Seccomp via /proc

On Linux with an image containing `grep`:

```bash
kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  exec hardened-probe -c inspector -- \
  sh -c 'grep -E "^(Uid|Gid|Groups|NoNewPrivs|CapEff|Seccomp):" /proc/1/status'
```

Fields to observe:

- `Uid`/`Gid`: process identity.
- `Groups`: kernel group membership.
- `NoNewPrivs`: 1 when `no_new_privs` is active.
- `CapEff`: effective capability bitmask; with `drop ALL`, expect no effective capabilities.
- `Seccomp`: seccomp mode status; filter mode is typically represented as 2.

**Evidence limitations:** `Seccomp=2` does not reveal the exact filter rules or profile name; `CapEff` is a bitmask that must be decoded for deep review, and a single grep does not prove all capabilities are dropped if the runtime behaves unexpectedly. If the runtime/OS does not expose these fields, inspect Node/CRI details rather than assuming the template failed.

### 13.9. Observe the Read-Only Root Filesystem

Only inside the lab Pod:

```bash
kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  exec hardened-probe -c inspector -- \
  sh -c 'touch /etc/lab-should-fail 2>&1 || echo EXPECTED_WRITE_FAILURE'

kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  exec hardened-probe -c inspector -- \
  sh -c 'touch /tmp/lab-should-succeed && echo TMP_WRITE_OK'
```

Expected behavior: creating a file in `/etc` fails, while creating a file in `/tmp` succeeds. However, **failure in `/etc` can also result from UID permissions**, so exit code alone does not prove a read-only rootfs; cross-check the PodSpec and CRI mount metadata.

Do not repeat this test on a production data container, where directories may be mounted very differently.

### 13.10. Inspect securityContext from the API Object

```bash
kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  get pod hardened-probe \
  -o jsonpath='{.spec.securityContext}{"\n"}'

kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  get pod hardened-probe \
  -o jsonpath='{.spec.containers[0].securityContext}{"\n"}'

kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  describe pod hardened-probe
```

Inspect both **Pod and container levels**, then compare against `/proc/1/status`, groups, and writable mounts. This distinguishes **desired state in the API** from **runtime state inside the container**.

### 13.11. Negative Test: PSA Rejects a Pod Running as Root UID

We **do not need to run an actual privileged container** to verify PSA Restricted. Submitting a manifest violating non-root/no-escalation using **server dry-run** is sufficient.

Save local file `insecure-pod-dryrun.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: insecure-probe
  namespace: workload-security-lab
spec:
  restartPolicy: Never
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "id; sleep 3600"]
      securityContext:
        runAsUser: 0
        runAsNonRoot: false
        allowPrivilegeEscalation: true
```

This manifest **intentionally omits** Restricted requirements, lacks `RuntimeDefault` seccomp or `drop ALL`, and allows running as root. **Do not run a regular `kubectl apply` on this manifest.**

Run only:

```bash
kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  apply --dry-run=server \
  -f insecure-pod-dryrun.yaml -o name
```

Expected result when PSA Restricted is enforcing: the API rejects the request, listing violations such as must run as non-root, privilege escalation, capabilities, and seccomp. **A non-zero exit code is the expected outcome of the negative test**, not a defect in the positive manifest.

If the API server accepts the dry-run despite the namespace label, check whether PSA is enabled in the cluster, verify the label and namespace, check admin exemptions, and verify the cluster version. Never claim policy enforcement without real admission evidence.

### 13.12. Verify the Negative Test Did Not Create a Pod

```bash
kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  get pod insecure-probe
```

Receiving `NotFound` aligns with **dry-run not creating a Pod**. However, `NotFound` alone does not prove PSA denied it; it also occurs when a dry-run is accepted by admission without being persisted. Combine this with the **output from the dry-run command** to draw a conclusion.

### 13.13. Inheritance/Override Exercise Without Creating a New Pod

Review the following YAML snippet:

```yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 20001
  containers:
    - name: main
      securityContext:
        allowPrivilegeEscalation: false
    - name: sidecar
      securityContext:
        runAsUser: 10002
        runAsGroup: 10002
        allowPrivilegeEscalation: false
```

Work through it yourself:

- `main` gets UID/GID 10001.
- `sidecar` gets UID/GID 10002.
- Both use `runAsNonRoot: true` unless overridden.
- `fsGroup: 20001` belongs to the Pod.
- Each container must explicitly declare container-scoped fields like `capabilities` and `readOnlyRootFilesystem`; the excerpt above intentionally omits them and is not a complete Restricted Pod.

**You do not need a root container to demonstrate precedence.** Two different non-root UIDs are enough to illustrate the rule.

### 13.14. Expected Results Summary

| Step | Action | Required Evidence | Do Not Infer |
|---|---|---|---|
| Namespace | Restricted PSA labels | Labels appear on namespace | PSA is definitely enforcing without testing |
| Positive dry-run | `hardened-pod.yaml` | API admission accepts | Container will definitely start cleanly |
| Positive Pod | Apply + wait Ready | Pod Ready in lab cluster | Every other image is non-root-compatible |
| Identity | `id` | UID 10001, GID 10001 | All processes have immutable UIDs |
| Groups | `id -G`/`/proc/1/status` | Kernel groups observed | `fsGroup` always chowns every CSI volume |
| Privileges | CapEff, NoNewPrivs | Process kernel indicators | Zero kernel vulnerabilities remain |
| Seccomp | `Seccomp` field | Filter active if applied by runtime | Exact filter rules are identical across Nodes |
| Rootfs | `/etc` write fail, `/tmp` success | Rootfs policy + writable volume | Arbitrary filesystems are read-only |
| Negative dry-run | Non-PSS-compliant manifest | API denies when PSA enforces | Manifest was actually executed |
| Cleanup | Delete lab Pod/namespace/cluster | No leftover lab resources | Other clusters are unaffected |

### 13.15. Cleanup Scoped to Ownership

Only on the kind cluster **you created for yourself**:

```bash
kubectl --context kind-workload-security-lab \
  cluster-info

kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  get pods

kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  delete -f hardened-pod.yaml
```

Do not attempt to delete `insecure-pod-dryrun.yaml` from the cluster because it **was never created**. If any resource with a matching name belongs to someone else, stop cleanup and verify ownership.

Once certain the namespace belongs to you and holds no external resources:

```bash
kubectl --context kind-workload-security-lab \
  delete namespace workload-security-lab
```

If the kind cluster is entirely disposable and created by you:

```bash
kind delete cluster --name workload-security-lab
```

**The final command deletes the entire kind cluster**, not just the Pod. Do not run it if the cluster contains other people's labs, data, or ongoing work. Never run these cleanup commands on production.

### 13.16. What This Lab Does Not Prove

This lab **does not** test:

- All operating systems, architectures, or CRI runtimes.
- AppArmor Localhost/SELinux policies and Node kernel auditing.
- CSI/NFS/PVC ownership behavior when applying `fsGroup`.
- User namespaces and `supplementalGroupsPolicy: Strict`.
- ServiceAccount RBAC, Secret access, egress firewalls, or image vulnerabilities.
- Whether database apps can run as non-root.
- Throughput/latency impact from seccomp or read-only filesystems.
- Whether production Restricted namespaces have admission exemptions or custom policies.

Record the result as **a compliant lab Pod ran and a non-compliant manifest was denied at the API under the verified test conditions**, without extrapolating that "the cluster is fully secured."

## 14. Integrating securityContext with ServiceAccount, RBAC, and NetworkPolicy

### 14.1. A Non-Root Process Does Not Change Kubernetes API Identity

A Pod running as UID 10001 can still have a mounted ServiceAccount token and overly broad RBAC permissions to read Secrets or modify Deployments. **A Linux UID is not a Kubernetes API identity.**

If the application does not need to call the Kubernetes API:

```yaml
spec:
  automountServiceAccountToken: false
```

If it does need API access, use a **dedicated ServiceAccount with least-privilege RBAC**, appropriate token audience/expiration, and auditing. Never switch to a high-privilege `default` ServiceAccount just to get an app working.

### 14.2. A Container with Dropped Capabilities Can Still Make Network Requests

`capabilities.drop ALL` does not block HTTP egress. To isolate backend or internal services, use:

- Ingress/egress `NetworkPolicy` with a CNI that actually enforces it.
- API Gateway or service mesh authorization and TLS/mTLS where appropriate.
- Cloud firewalls, security groups, or equivalent network layers.
- Application authentication, authorization, and rate limiting.

**Do not describe `securityContext` as a firewall.** A non-root container can still initiate normal outbound TCP connections if networking allows it.

### 14.3. A Pod with a Mounted Secret Can Still Read That Secret

If a Pod receives a Secret volume or environment variable, a non-root app can still read its contents if mount/file permissions permit. Setting a read-only root filesystem does not prevent **reading mounted Secrets**.

Therefore:

- Mount Secrets only in the specific containers that need them, avoiding broad exposure to sidecars.
- Never log Secrets or include them in debug dumps.
- Restrict ServiceAccount RBAC and Secret readers.
- Rotate/expire credentials and use external secret management when appropriate.
- Inspect crash dumps, writable tmp directories, and backups for leaked data.

### 14.4. privileged and hostPath Belong to a Different Layer

A Pod with `privileged: false` that is allowed to mount a sensitive `hostPath` can still read or write to the Node within its granted permissions. Conversely, a Pod without `hostPath` running `privileged` can access extensive runtime and kernel resources.

Defense in depth requires **both**: avoiding `privileged` and dangerous capabilities **and** blocking unnecessary `hostPath` and host namespaces via PSA or ValidatingAdmissionPolicy.

### 14.5. Configuration Precedence and Auditing

A workload's `securityContext` can originate from:

1. Helm/Kustomize/GitOps manifests.
2. Deployment/StatefulSet/Job Pod templates.
3. Mutating admission webhooks or sidecar injection.
4. Runtime/kubelet defaults when fields are omitted.

When checking for drift:

- Inspect the source of truth.
- Read the actual Pod object after admission.
- Verify runtime processes and mounts where permitted.
- Identify the owner of defaults and exceptions.

If you manually patch a Pod or Deployment while a GitOps controller reconciles it, your change may be reverted. **Build hardening into the build/deploy pipeline** rather than making ad-hoc edits in production.

## 15. Troubleshooting: From Admission Errors to Runtime Failures

### 15.1. Identify the Failing Layer Before Editing YAML

A hardened Pod failure can occur at several points:

```mermaid
flowchart TD
    A["Workload fails to start<br/>or cannot access data"] --> B{"Did API server accept<br/>Pod creation?"}
    B -->|"No"| C["PSA/validating admission,<br/>schema/API version, RBAC"]
    B -->|"Yes"| D{"Was Pod scheduled<br/>and container created?"}
    D -->|"No"| E["Scheduler, image pull, volumes,<br/>RunAsNonRoot, seccomp/AppArmor availability"]
    D -->|"Yes"| F{"Container runs, but<br/>app reports errors?"}
    F -->|"Yes"| G["UID/GID/volume permissions,<br/>read-only rootfs, caps, LSM, syscalls"]
    F -->|"No"| H["Verify actual security context,<br/>SLOs, and least-privilege policy"]
```

**This order matters:** a Pod rejected by PSA cannot be "fixed" with `chmod` inside a container that does not exist; a PVC permission error cannot be solved by guessing changes to `spec.containers[].securityContext.seccompProfile` without evidence.

### 15.2. Basic Read-Only Diagnostic Commands

```bash
kubectl config get-contexts

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pods -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe pod <POD_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get events --sort-by=.metadata.creationTimestamp

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pod <POD_NAME> -o yaml
```

Save the API error or admission message when `apply` fails, because the Pod **may not have been created yet**, causing `describe pod` to return `NotFound`. Never create a root/privileged Pod in production to "reproduce" an issue.

### 15.3. Distinguishing PodSpec from Effective Runtime State

Once Running:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pod <POD_NAME> \
  -o jsonpath='{.spec.securityContext}{"\n"}'

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pod <POD_NAME> \
  -o jsonpath='{.spec.containers[*].name}{"\n"}'

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pod <POD_NAME> \
  -o jsonpath='{.spec.containers[*].securityContext}{"\n"}'

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  exec <POD_NAME> -c <CONTAINER_NAME> -- id
```

`kubectl exec` may be disallowed by RBAC, or the image may lack a shell/tools. Do not grant broad exec permissions in production namespaces solely to run `id`; rely on startup logs or metrics through approved workflows.

### 15.4. API Rejection Due to Pod Security Restricted

The message may list:

```text
violates PodSecurity "restricted:latest":
  allowPrivilegeEscalation != false
  unrestricted capabilities
  runAsNonRoot != true
  seccompProfile
```

This is an **illustrative example**; exact wording varies with policy version and spec. How to handle it:

1. Verify namespace labels and policy version.
2. Read the exact violated fields in the API response.
3. Inspect **all `containers`, `initContainers`, and `ephemeralContainers`**, plus Pod defaults.
4. Fix the manifest in source control, not just on a live Pod.
5. Re-validate using `--dry-run=server`, then roll out to canary.

**Never switch an entire namespace to `privileged`** to get one failing app running; doing so lowers the guardrail for every workload in that namespace.

### 15.5. Admission Rejection Due to Unsupported Schema/Field

Examples:

```text
unknown field "supplementalGroupsPolicy"
unknown field "appArmorProfile"
```

or a field blocked by policy. The API server may not support that feature yet, or strict validation detected a misplaced or invalid field. Check:

- Kubernetes API server and Node versions.
- Feature gate/support matrix for newer fields.
- Pod-level vs. container-level field placement.
- YAML syntax and indentation.
- Cluster admission policies beyond PSA.

**Do not move fields between levels by guessing.** If a field is absent in your cluster's API, use a compatible manifest or plan a platform upgrade via change management.

### 15.6. Pod Fails to Create Container Because Image Runs as Root

Common symptoms:

```text
CreateContainerConfigError
container has runAsNonRoot and image will run as root
```

Check `kubectl describe pod`, image `USER`, and actual UID. Options:

1. Select a documented non-root-capable image/app version.
2. Set an appropriate `runAsUser`/`runAsGroup`, ensuring entrypoints and data directories are accessible.
3. Build a dedicated image with a non-root `USER` if needed.
4. Run integration and readiness tests.

Do not flip `runAsNonRoot: false` or `runAsUser: 0` to push production forward when Restricted is enforced.

### 15.7. Image Has a Named USER That Kubelet Cannot Verify

Some images declare:

```dockerfile
USER appuser
```

Kubelet may be unable to resolve a numeric UID from image metadata during the `runAsNonRoot` check in some setups. This error does not prove `appuser` is root; it may simply lack numeric verification metadata.

Valid fix: identify the account's numeric UID/GID in the trusted image and set `runAsUser: <APP_UID>` / `runAsGroup: <APP_GID>` to non-zero values **supported by the app**; avoid picking arbitrary UIDs that break filesystem access.

### 15.8. Non-Root Process Blocked from Writing to PVC

Observed error:

```text
EACCES: permission denied, open '/data/file.db'
```

Determine:

- Is `/data` mounted from the intended PVC?
- Is the PVC or mount read-only?
- Do the app's UID/GID/groups match the directory's owner/mode/ACLs?
- Does the CSI driver support `fsGroup`, mount options, and ownership adjustment?
- Are SELinux or AppArmor denying access?
- Is another Pod/Job holding the file or did the volume fail to mount properly?

**Never run `chmod -R 777 /data` or `chown -R` on a production volume without backups and review.** Recursive changes can be very slow and undermine access control.

### 15.9. Read-Only Root Filesystem Prevents App Startup

Example:

```text
mkdir /var/cache/app: read-only file system
```

This indicates **the app attempted to write to a disallowed location** after enabling `readOnlyRootFilesystem: true`. Fix:

1. Identify all required writable paths via logs, approved staging `strace`, or vendor documentation.
2. Move caches/temp files to an `emptyDir` or PVC as appropriate.
3. Point app configuration solely to permitted paths.
4. Confirm owner/UID/GID on the new paths.
5. Test restarts/rollouts and never store critical data in ephemeral volumes.

Do not disable read-only rootfs for the entire workload simply because a `/tmp` mount is missing.

### 15.10. "Operation not permitted" After Dropping ALL

A legacy tool attempts `chown`, `setuid`, or network reconfiguration and fails. Steps:

- Identify the exact syscall/operation and missing capability.
- Evaluate whether ownership can be set during image build or provisioning instead of at runtime.
- Evaluate using port 8080 instead of `NET_BIND_SERVICE`.
- Add only the minimal capability if approved by vendor guidance and security review.
- Never add `SYS_ADMIN` or `NET_ADMIN` out of habit.

**Some operations are also blocked by seccomp or LSM**, so adding a capability may not even resolve the failure. Never relax all policies simultaneously.

### 15.11. Seccomp/AppArmor/SELinux Denials at App Startup

Symptoms:

- Container fails to start because a `Localhost` profile is missing on the Node.
- Runtime denies a syscall.
- App reads a file blocked by MAC policy even though Unix permissions allow it.

Remediation: inspect Node/runtime support and profile logs, verify which node pool the Pod is scheduled to, check the enforced policy, and test a canary in staging. **Never disable LSMs or `RuntimeDefault` cluster-wide** to fix one image.

### 15.12. fsGroup Causes Slow Pod Startup

When a PVC holds millions of files, kubelet/driver ownership updates on Pod start can take a long time. Check:

- Volume type and CSI `fsGroup` support.
- Whether recursive ownership changes are occurring.
- Whether `fsGroupChangePolicy: OnRootMismatch` can be used with that driver.
- Whether ownership can be set at volume provisioning time.
- Whether chown is genuinely needed on every restart.

Avoid running `chown -R` repeatedly in an `initContainer` on every restart without planning for time and capacity; this can worsen downtime.

### 15.13. Pod Running While Still Carrying Group Root

Process output:

```text
uid=10001 gid=0 groups=0,20001
```

This occurs when `runAsUser` is set without `runAsGroup`, or groups are merged by the image/runtime. Actions:

1. Set an appropriate non-root primary GID.
2. Review `supplementalGroups`, `fsGroup`, and image-defined groups.
3. If needed, evaluate `supplementalGroupsPolicy: Strict` only on supported versions/Nodes.
4. Audit any data permissions granted by GID 0.

Never claim a container is "fully non-root" solely because `id -u` returns 10001 without checking groups and remaining privileges.

### 15.14. Multiple Containers Cause Inconsistent Policy Compliance

A Deployment has a hardened main app container, while a sidecar retains:

```yaml
securityContext:
  privileged: true
```

This remains a risk for the **entire Pod**. In a Restricted namespace, Pod creation may be rejected by admission. If the sidecar is injected after template validation, check admission behavior and the final PodSpec. Never remove PSA just to keep an incompatible legacy sidecar; require the vendor/platform to update the sidecar or approve a scoped, reviewed exception.

### 15.15. Quick Triage Table

| Symptom | Typically Involved Layer | First Step |
|---|---|---|
| `kubectl apply` Forbidden due to Restricted | PSA/admission | Read violated fields and namespace labels |
| Unknown field in manifest | API version/schema | Check field placement and version |
| `CreateContainerConfigError` for `runAsNonRoot` | Image user/kubelet | Inspect image `USER` and numeric UID |
| `id -u` is 0 despite Pod wanting non-root | Override/mismatch | Inspect final PodSpec and runtime |
| `id -g` is 0 | `runAsGroup`/image defaults | Specify an appropriate GID |
| `permission denied` at `/data` | UID/GID/fsGroup/ACL/CSI | Check mount, owner, and driver |
| `read-only file system` at `/var/cache` | Read-only rootfs | Mount a small writable path |
| `Operation not permitted` | Capabilities/seccomp/LSM | Identify the exact operation/syscall |
| AppArmor `Localhost` profile not found | Node/LSM | Check profile distribution |
| SELinux AVC denied | SELinux labels | Check audit/Node logs if authorized |
| Low CPU request and app not Ready | Not necessarily securityContext | Check resources, liveness, logs |
| Sidecar blocked from Restricted namespace | Sidecar securityContext | Review the entire final Pod |
| Very slow Pod start after changing `fsGroup` | Ownership recursion/CSI | Check `fsGroupChangePolicy`/driver |
| `Seccomp=2` yet app still exploited | Filter is not total protection | Patch vulnerabilities/image/other controls |
| Namespace has `warn` Restricted yet root Pods run | Warn only, not enforcing | Check `enforce` mode and exemptions |
| Non-root still reads Secrets | Secret mount/RBAC | Minimize Secret/token distribution |

## 16. Runbook for Migrating Legacy Workloads to Least Privilege

### 16.1. Step 0: Inventory Runtime and Business Requirements

Before editing `securityContext`, verify:

1. Which UID/GID the image/entrypoint currently runs as, and file ownership inside the image.
2. Exact paths the app needs to write: PVCs, caches, logs, temp files.
3. Whether the app needs to bind ports below 1024 or perform privileged operations.
4. Whether `initContainers`, sidecars, service mesh injection, or special CSI volume startup steps exist.
5. Node OS, kernel, CRI, and seccomp/AppArmor/SELinux support matrix.
6. Namespace PSA `enforce`/`warn`/`audit` modes and policy version.
7. Pod `serviceAccountName`, RBAC, Secret access, and NetworkPolicies.
8. Readiness, startup time, SLOs, and rollback strategy.
9. Whether PDBs, StatefulSets, Jobs, or volume retention make rollouts sensitive.
10. Owners of the application, image, platform security, and storage.

**Do not enable every hardening flag simultaneously on an untested production database.** A single permission or volume error can prevent multiple replicas from becoming Ready and block autoscaling or maintenance.

### 16.2. Step 1: Define the Layered Baseline

Typical target for a Linux application workload:

```yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      securityContext:
        allowPrivilegeEscalation: false
        privileged: false
        capabilities:
          drop: ["ALL"]
        readOnlyRootFilesystem: true
```

This is a **template excerpt**, not a complete manifest. The app may require a different UID, `fsGroup`, volume mounts, and reviewed exceptions. Every setting must have a rationale; never pick UID 10001 blindly just because a guide used it.

### 16.3. Step 2: Prepare a Compatible Image

Rather than compensating with root at runtime, prefer:

- Building images with a stable non-root user and group.
- Setting directory ownership inside the image at build time.
- Eliminating reliance on setuid processes or privileged helpers at startup.
- Writing only to configured volumes/paths rather than arbitrary rootfs directories.
- Listening on an unprivileged port like 8080 and using a Kubernetes Service to expose port 80.
- Shipping minimal dependencies and up-to-date vulnerability patches.
- Using digest pinning and signature policies when supported by your organization.

**Never arbitrarily change the runtime image of stateful data workloads**; test data directory ownership, migrations, and recovery before rolling out.

### 16.4. Step 3: Evaluate Volume and File Ownership

For PVCs:

```text
Application UID/GID?
Filesystem owner/mode/ACL?
Does CSI support fsGroup/chown?
Is the volume mounted readOnly?
Does the filesystem have specific SELinux/AppArmor policies?
How long will recursive ownership changes take?
```

Only after understanding these parameters should you choose `fsGroup`, `fsGroupChangePolicy`, or volume provisioning workflows. For raw Block volumes, never rely on `fsGroup` as an automatic fix.

### 16.5. Step 4: Validate Admission Before Rollout

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  apply --dry-run=server -f approved-workload.yaml -o name

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  diff -f approved-workload.yaml
```

API dry-run checks schema and admission, yet **does not run containers** and does not verify UID permissions, PVCs, or sidecar runtime behavior. `kubectl diff` may exit with code 1 when changes exist.

If the namespace only uses `warn`/`audit`, use those warnings to **measure non-compliance** before enabling `enforce`. Never mistake `warn` for enforcement.

### 16.6. Step 5: Canary Rollout and Integration Testing

A safe canary checks:

- The Pod is accepted by the API and scheduled onto an eligible Node.
- Processes run under the expected UID/GID/groups.
- `CapEff`, `NoNewPrivs`, Seccomp, and LSM profiles are applied where observable.
- The app starts and passes readiness/health checks.
- The app reads Secrets/configs with proper permissions without leaking data.
- The root filesystem is read-only while designated writable mounts succeed.
- PVC/CSI mounts, permissions, and `fsGroup` startup latency are within limits.
- HTTP/gRPC, database reads/writes, and jobs function cleanly under non-root.
- Error rates, latency, and security admission metrics do not degrade.

If a test fails, investigate the **specific layer**; do not weaken flags across the entire namespace.

### 16.7. Step 6: Controller-Based Rollout

For Deployments:

- Update `spec.template.spec.securityContext` and each container template.
- Check rollingUpdate `maxSurge`/`maxUnavailable`, PDBs, resource requests, and rollback revisions.
- Monitor `kubectl rollout status` and all Pod statuses.
- If new Pods enter `CrashLoopBackOff`, pause/roll back per your change plan.

For StatefulSets:

- Check quorum, storage attach, ownership, identity, and update strategy.
- Avoid changing UID on PVCs containing live data without prior testing.
- Have backups and a recovery plan before changing who writes to data volumes.

For Jobs/CronJobs:

- Test exit codes, retry/idempotency, output read/write permissions, and Pod template `securityContext`.
- Do not edit a completed/running Job expecting past executions to change UID.

### 16.8. Step 7: Post-Deployment Observation

Monitor:

- Desired vs. Ready/Available replicas and Pod restart reasons.
- Admission `denied`/`warn`/`audit` signals per namespace/policy.
- `CreateContainerConfigError`, `CrashLoopBackOff`, and `Permission denied` logs.
- Seccomp/AppArmor/SELinux denials (if exposed by platform telemetry).
- PVC mount latency, file permission errors, and application I/O.
- Request volume, p95/p99 latency, and background job failures.
- Sidecar injection compatibility and ServiceAccount token usage.

**Do not assume standardized metric names exist identically across all runtimes or policy engines.** Identify the actual observability sources in your cluster.

### 16.9. Step 8: Controlled Rollback

If the canary fails:

1. Halt the rollout and preserve Pods, Events, and logs needed for diagnosis.
2. Identify the offending field or image version.
3. Roll back the Pod template/image to the last verified version **following change procedures**.
4. Never use rollback as an excuse to disable PSA Restricted across the entire namespace.
5. If a UID change altered PVC ownership, restore data permissions per vendor guidance or backups rather than merely undoing the Deployment.
6. Verify app readiness/SLOs, Secret access, file integrity, and security posture after rollback.

**Rolling back a Deployment manifest does not revert ownership on millions of already-chowned files**; this is why canaries and measuring `fsGroup`/volume cost upfront are critical.

### 16.10. Go/No-Go Checklist

| Check | Go When | No-Go When |
|---|---|---|
| Image support | Non-root UID/GID confirmed by vendor/tests | App requires root with no migration path |
| Filesystem | Writable paths inventoried and volumes provisioned | App writes randomly to `/etc` or `/var` unfixed |
| PVC/CSI | Ownership/`fsGroup`/ACLs tested | Planning `chmod 777` on a production volume |
| Capabilities | `drop ALL` works, exceptions minimal | Planning `SYS_ADMIN` just to bypass `EPERM` |
| Runtime | Seccomp/AppArmor/SELinux supported | `Localhost` profile missing on Nodes |
| PSA | Dry-run and canary pass policy | Need to disable `enforce` namespace-wide to deploy |
| ServiceAccount | Minimal token/RBAC | Non-root UID yet token holds `cluster-admin` |
| Controller | Rolling strategy, PDB, and restore ready | DB quorum/backup unverified |
| Observability | Logs, Events, SLO alerts active | No visibility into why Pods CrashLoop |
| Rollback | Owner and data permissions plan ready | Relying solely on `kubectl rollout undo` for chowned PVCs |

### 16.11. SecurityContext as Code

To preserve desired state:

- Track Pod templates in Git/Helm/Kustomize.
- Add schema and policy checks for required fields.
- Lint manifests before merge, especially `initContainers` and sidecars.
- Document policy exceptions with clear owners, rationale, scope, and expiration dates.
- Monitor drift between desired and live Pod specs, including mutations/injections.
- Periodically raise your security posture alongside image, runtime, and Pod Security Standards updates.

**Successful workload security is a provable state**, not adding a few lines of YAML once and never testing again.

## 17. Real-World Scenarios: Misconfigurations and Operational Consequences

### 17.1. Scenario A — securityContext Placed at the Wrong Level

A developer wants all containers to drop capabilities and writes:

```yaml
spec:
  securityContext:
    capabilities:
      drop: ["ALL"]
```

**Wrong level.** `capabilities` belongs in container `SecurityContext`, not `PodSecurityContext`. Strict API server validation may reject it; do not assume Kubernetes "figures it out automatically."

Correct approach:

```yaml
spec:
  containers:
    - name: api
      securityContext:
        capabilities:
          drop: ["ALL"]
```

Apply this to **each relevant container**, including sidecars and init containers per policy.

### 17.2. Scenario B — Non-Zero runAsUser Yet Root Group

Application config:

```yaml
spec:
  securityContext:
    runAsUser: 10001
    runAsNonRoot: true
```

Checking via `exec` shows:

```text
uid=10001 gid=0(root)
```

Because the image/runtime defaulted to GID 0, the UID is non-root while the primary group remains root. GID 0 may grant read/write access to group-owned files unintentionally. **Fix by setting an appropriate non-zero `runAsGroup`**, checking group membership and volume permissions rather than stopping at `id -u`.

### 17.3. Scenario C — Image USER Is appuser

An image sets `USER appuser`; the Pod specifies `runAsNonRoot: true`, yet kubelet reports it cannot verify the UID from the image. Do not jump to the conclusion that `appuser` is root or disable the non-root policy.

**Solution:** look up the numeric UID/GID of the account in the trusted image and set `runAsUser`/`runAsGroup` accordingly; verify image file ownership. Images built with a named `USER` do not always provide enough metadata for kubelet verification.

### 17.4. Scenario D — Pod Defaults Overridden by a Sidecar

Pod-level:

```yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
```

Sidecar:

```yaml
securityContext:
  runAsUser: 10002
```

**Conclusion:** the sidecar runs as UID 10002; Pod-level settings do not "lock every container to 10001." This can be valid if both UIDs are non-zero and the sidecar has appropriate data permissions.

However, if a sidecar overrides `runAsUser: 0` or enables `privileged` in a Restricted namespace, PSA/admission may reject the Pod. Always review the **final PodSpec**, not just source templates.

### 17.5. Scenario E — Non-Root App Cannot Write to PVC

An app migrates from root to UID 10001, while the PVC filesystem remains `root:root 0700`. The app reports:

```text
EACCES: permission denied, open /data/state.db
```

**Do not revert immediately to UID 0.** Inspect volume owner/mode/ACLs, CSI `fsGroup` support, `runAsGroup`/`fsGroup`, and SELinux. If ownership migration is needed, run it on a copy or during a maintenance window with a runbook and backups.

### 17.6. Scenario F — fsGroup Configured Yet NFS Writes Still Fail

The Pod sets `fsGroup: 20001`, while the NFS share uses root-squash and server ACLs; the writable path still returns `EACCES`.

**Explanation:** `fsGroup` cannot override every backend's behavior. You may need server-side ACL/UID mapping changes, appropriate CSI/mount policies, or pre-provisioned volume ownership. **Never use a privileged `initContainer` to recursively chown NFS** just for shorter YAML.

### 17.7. Scenario G — fsGroup Causes Long Startup Times

A PVC contains millions of files; after enabling `fsGroup`, each Pod start takes several minutes due to ownership updates. During rollouts, readiness drops, PDBs block drains, and HPA lacks sufficient replicas.

**This is an operational impact of a security change.** Evaluate `fsGroupChangePolicy: OnRootMismatch` if supported by the driver, CSI-delegated `fsGroup`, and provisioning-time ownership strategies. Avoid infinite recursive chowns on every restart.

### 17.8. Scenario H — readOnlyRootFilesystem Causes Java App CrashLoop

The app creates `/var/tmp/app-cache` at startup. After making the rootfs read-only, logs show:

```text
Read-only file system
```

**Remediation:** configure the app cache under `/tmp` or mount a dedicated `emptyDir` at the exact cache path. Never disable read-only rootfs for the entire workload just to create one directory.

**Note:** if the app writes business data, use a PVC/persistent storage solution as required rather than storing it in an `emptyDir` that disappears with the Pod.

### 17.9. Scenario I — App Needs to Bind Port 80

A non-root image attempts to listen on port 80 and fails in an environment requiring the corresponding capability. A developer plans to add `SYS_ADMIN`.

**Wrong cause and overly broad.** Prefer having the app listen on 8080 with Service `port: 80` → `targetPort: 8080`. Only if binding port 80 is genuinely required, evaluate `NET_BIND_SERVICE` against kernel/runtime behavior and admission policy—never grant `SYS_ADMIN`.

### 17.10. Scenario J — Drop ALL Breaks a chown Tool

An app's init process tries to `chown` files on a PVC on every start; after `drop: ["ALL"]`, it fails. For a quick recovery, an operator wants to add `CHOWN`/`DAC_OVERRIDE`.

**Prioritize proper data permissions design:** image build ownership, CSI `fsGroup`, and directory provisioning. Adding capabilities may still fail against NFS server ACLs or SELinux while increasing risk.

### 17.11. Scenario K — no-new-privileges Does Not Replace Dropping Caps

A Pod sets `allowPrivilegeEscalation: false` while retaining the default Linux capabilities set. A reviewer claims "all privileges have been removed."

**Incorrect:** `no_new_privs` restricts gaining new privileges during exec; it does not revoke already-granted capabilities. Explicitly set `capabilities.drop: ["ALL"]` and evaluate non-root, privileged, and host namespaces.

### 17.12. Scenario L — privileged Weakens Other Controls

A container sets `privileged: true` alongside `allowPrivilegeEscalation: false` and `seccompProfile: RuntimeDefault`. The author assumes the latter two keep the container "almost Restricted."

**Incorrect:** `privileged` grants very broad privileges, and `allowPrivilegeEscalation` may not behave as `false` in this configuration. A Restricted namespace will reject it immediately. Use a dedicated platform agent design and exception process rather than granting `privileged` to normal apps.

### 17.13. Scenario M — RuntimeDefault Seccomp Denies a Rare Syscall

A legacy CLI invokes a syscall disallowed by the runtime's default profile. The app returns `EPERM`, and a developer proposes `seccompProfile: Unconfined`.

**Safe approach:** document the syscall, runtime/Node version, and workload use case; check for image/vendor fixes; and test a narrow `Localhost` profile if truly required. Staging environments with different profiles from production can yield different results; never turn off seccomp before gathering evidence.

### 17.14. Scenario N — Localhost Profile Missing on New Nodes

An app runs only on Node A because Node A had the custom `Localhost` seccomp/AppArmor profile installed. When the autoscaler schedules a Pod onto Node B, the container fails to start.

**Lesson:** custom profiles are a **Node dependency**. Manage and verify profile distribution across every eligible Node pool before scaling or rolling out. Do not pin the Pod permanently to Node A via node affinity if the platform relies on autoscaling.

### 17.15. Scenario O — SELinux Blocks Writes Despite chmod 777

A directory is mode `0777`, yet the app still gets `EACCES`. Audit logs record an SELinux AVC denial due to a context mismatch.

**Cause:** MAC policy is independent of Unix mode bits. Running `chmod 777` neither fixes the denying layer nor preserves security. Work with platform/storage teams to verify SELinux labels, mount options, and Node policies.

### 17.16. Scenario P — PSA warn Without enforce

A namespace has only:

```yaml
metadata:
  labels:
    pod-security.kubernetes.io/warn: restricted
```

An operator sees warnings on `apply`, yet root Pods still run. **This matches `warn` mode behavior.** To block non-compliant Pods, you need `enforce` mode and an audit/exception plan. Never report a namespace as protected simply because "restricted" appears in a warning label.

### 17.17. Scenario Q — Restricted Pod with an Overly Powerful ServiceAccount

A Pod passes Restricted with UID 10001, `drop ALL`, and read-only rootfs, yet auto-mounts a ServiceAccount token permitted to modify Deployments and Secrets across the namespace.

**High risk remains:** if the process is compromised, an attacker can abuse the token via RBAC. Use a dedicated least-privilege ServiceAccount, minimize token exposure, audit access, and enforce NetworkPolicy. `securityContext` does not replace Kubernetes authorization.

### 17.18. Scenario R — Injected Sidecar Prevents Deployment from Creating Pods

An app's Helm template passes Restricted checks and looks valid. A mutating webhook injects a sidecar requiring `NET_ADMIN` or `runAsUser: 0`. The resulting Pod is rejected by admission.

**Remediation:** inspect the final PodSpec, admission ordering, and Events; update the sidecar/mesh injection configuration or apply a reviewed namespace policy exception. Never remove Restricted for the whole application without investigating.

### 17.19. Scenario S — Image Digest Changes USER While Directory Ownership Does Not

A new image changes `USER` from 10001 to 10002, while the PVC data directory only permits UID 10001. The new Pod runs non-root, yet the app cannot read data.

**Lesson:** an image upgrade can be an **identity migration**. If Pod-level `runAsUser` stays 10001, app startup/config may conflict with image expectations; if overridden to 10002, volume ownership must be migrated safely. Review image, Pod `securityContext`, and data permissions together.

### 17.20. Scenario T — initContainer Has Stronger Privileges Than App

The main app runs as a non-root UID, while an `initContainer` enables `privileged` to prepare data. A reviewer inspects only `containers[0]` and declares the Pod secure.

**Wrong scope:** an `initContainer` can access volumes and Secrets before the app starts and is evaluated by PSS/PSA. Review every `initContainer`, app container, sidecar, and Pod-level field; containers are not exempt simply because they run once.

### 17.21. Scenario U — Switching to a Restricted Namespace Stalls Deployment

A team enables PSA `enforce: restricted` on an uninventoried production namespace. The new Deployment cannot create Pods due to root images and missing `drop ALL`. Old Pods keep running, while rolling updates stall and capacity drops.

**This is a rollout policy mistake.** Evaluate compatibility with `warn`/`audit`, test admission per workload, remediate images/manifests, and enable `enforce` during a planned maintenance window. Never assume PSA fixes Pods or affects only root Pods.

### 17.22. Scenario V — Read-Only Rootfs Yet App Still Writes to /data

A Pod sets `readOnlyRootFilesystem: true`; the app successfully writes to `/data`, a writable PVC. An engineer assumes hardening failed.

**Explanation:** the rootfs and volume mounts are distinct filesystems. Writing to an **explicitly permitted writable volume** is intended behavior. To verify read-only rootfs, inspect the mount layout and PodSpec—never test by deleting data on a real PVC.

### 17.23. Scenario W — Non-Root Still Reaches the Internet

A Pod has `runAsNonRoot: true` and `drop ALL`, yet external API calls succeed. There is **no contradiction**; normal outbound networking is not blocked by `securityContext`.

If your architecture requires denying egress, implement `NetworkPolicy` with CNI enforcement and external firewalls or equivalents. TLS, authentication, and authorization remain separately required.

### 17.24. Scenario X — Linux Manifest Copied to Windows

A team applies a `securityContext` containing `fsGroup`, Linux capabilities, and seccomp to a Windows Pod. The API/runtime either rejects them or they have no effect.

**Design for the target OS:** use Windows `securityOptions`, appropriate Pod `os` fields, and compatible images/Nodes, and test thoroughly. Never treat a "hardened Linux" YAML as universally portable across operating systems.

### 17.25. Scenario Y — Software Requires a Raw Block Device

A specialized storage engine consumes `volumeDevices.devicePath` from a `Block` PVC; the non-root app sees the block device yet gets `EACCES`.

Do not assume `fsGroup` chowns raw devices; device cgroup, runtime, CSI, and Node permissions differ. Coordinate with platform/storage teams to grant supported least-privilege access. **Never use `hostPath: /dev` or `privileged` Pods** to bypass this, especially with live data volumes.

### 17.26. Scenario Z — Reducing Privileges Slows Database Failover

After a `SecurityContext` upgrade, a database StatefulSet must chown a large volume whenever a Pod moves Nodes. Pods take 15 minutes to become Ready, exhausting PDB budgets and blocking autoscaling or maintenance.

This spans **operations, security, and storage**; benchmark on a data copy, verify CSI `fsGroup` behavior, establish standard group permissions at provisioning time, and plan quorum/rollback. Never delete a PDB just to drain Nodes faster.

## 18. Exercises and Self-Check Questions

### 18.1. Exercise 1 — Place Fields at the Correct YAML Level

Given these fields:

```text
runAsUser
runAsGroup
runAsNonRoot
fsGroup
supplementalGroups
supplementalGroupsPolicy
fsGroupChangePolicy
capabilities
privileged
allowPrivilegeEscalation
readOnlyRootFilesystem
seccompProfile
appArmorProfile
seLinuxOptions
sysctls
```

Classify which fields:

1. Can only be set at the Pod level.
2. Can only be set at the container level.
3. Can be set at both levels (where supported by the API version).

Then sketch `Pod.spec.securityContext` and `containers[].securityContext`. Why does `capabilities.drop` have no meaning under `spec.securityContext`?

### 18.2. Exercise 2 — Calculate Effective UID/GID

Examine this excerpt:

```yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 20001
  containers:
    - name: api
      securityContext:
        allowPrivilegeEscalation: false
    - name: sidecar
      securityContext:
        runAsUser: 10002
        runAsGroup: 10002
        allowPrivilegeEscalation: false
```

Fill in the table:

| Container | UID | Primary GID | runAsNonRoot | fsGroup/supplemental GID |
|---|---:|---:|---|---|
| api | ? | ? | ? | ? |
| sidecar | ? | ? | ? | ? |

Why does setting `runAsUser` on `sidecar` not automatically clear a Pod-level `seccompProfile`?

### 18.3. Exercise 3 — Non-Root Yet Primary Group Is Still Root

A process reports:

```text
uid=10001 gid=0(root) groups=0,20001
```

Only `runAsUser: 10001` and `runAsNonRoot: true` were set. Explain:

- What is non-root, and what remains unrestricted?
- Should `runAsGroup` be set?
- If group 0 has read access to a sensitive file, what is the risk?
- At what stage should image-defined supplemental groups be checked?

### 18.4. Exercise 4 — Named Image USER

Dockerfile:

```dockerfile
FROM busybox:1.36
RUN adduser -D -u 10001 appuser
USER appuser
```

On a cluster, a Pod with `runAsNonRoot: true` is rejected by kubelet because it cannot determine a numeric UID from image metadata.

Propose a valid way to identify the UID and fix the Pod/image **without disabling the non-root policy**. Why can defining an image `USER` by name differ from setting Pod `runAsUser: 10001` during kubelet checks?

### 18.5. Exercise 5 — Spot Misplaced Fields

Manifest:

```yaml
spec:
  securityContext:
    capabilities:
      drop: ["ALL"]
    readOnlyRootFilesystem: true
    fsGroup: 20001
```

Rewrite this at the proper levels, moving `capabilities` and `readOnlyRootFilesystem` into each relevant container. Explain why `fsGroup` stays at the Pod level.

### 18.6. Exercise 6 — Drop ALL and NET_BIND_SERVICE

A non-root Pod needs to serve HTTP on port 80. Compare two approaches:

1. App listens on 8080, Service `port: 80`/`targetPort: 8080`, `capabilities.drop: ["ALL"]`.
2. App listens on 80, `capabilities.drop: ["ALL"]` and `add: ["NET_BIND_SERVICE"]` when required by the Node/runtime.

Which approach should be preferred and why? When is another capability like `SYS_ADMIN` overly broad?

### 18.7. Exercise 7 — Reading no-new-privileges

A container has:

```yaml
allowPrivilegeEscalation: false
capabilities:
  drop: ["ALL"]
```

Explain:

- What does `NoNewPrivs` in `/proc/1/status` indicate?
- What can `CapEff` reflect?
- Why are these two fields not interchangeable?
- Why should `privileged: true` never be enabled alongside them?

### 18.8. Exercise 8 — Root Filesystem and Writable Cache

An app wants to write:

```text
/tmp/cache.tmp
/var/cache/app/index
/data/results.json
```

The root filesystem is set to read-only. Design:

- Which `emptyDir` serves temporary caches?
- Which PVC stores results that must survive Pod replacement?
- Which paths need read-write mounts?
- Should `/` be mounted writable just to make the app run?
- How do you verify permissions for the app's UID/GID?

### 18.9. Exercise 9 — Comparing Read-Only Settings

Compare:

```yaml
securityContext:
  readOnlyRootFilesystem: true
```

with:

```yaml
volumeMounts:
  - name: data
    mountPath: /data
    readOnly: true
```

Explain their scope of effect. Can a Pod have a read-only rootfs while `/data` PVC is writable? Conversely, can it have a writable rootfs while a Secret volume is read-only?

### 18.10. Exercise 10 — fsGroup on CSI

Pod:

```yaml
securityContext:
  runAsUser: 10001
  runAsGroup: 10001
  fsGroup: 20001
  fsGroupChangePolicy: OnRootMismatch
```

An NFS-backed PVC still returns `EACCES`. List possible causes involving server ACLs, root-squash, CSI capabilities, read-only mounts, SELinux, and UID/GID. Why must `chmod -R 777` not be used?

### 18.11. Exercise 11 — fsGroupChangePolicy and Performance

A PVC contains one million files. After changing `fsGroup`, Pod startup takes 20 minutes.

Propose a test plan on a **copy of the data** checking:

- Is recursive chown actually occurring?
- Is CSI-delegated ownership available?
- Is `OnRootMismatch` appropriate?
- What happens if the root directory matches while subdirectories/files have wrong owners?
- Can permissions be prepared at provisioning/image/build time?

### 18.12. Exercise 12 — supplementalGroupsPolicy

An image defines group memberships in `/etc/group`. The Pod declares `supplementalGroups: [30001]`. At runtime, the process carries an extra group absent from the PodSpec.

Explain how default group merging can cause this. If you want to eliminate unexpected groups, how can `Strict` help and what **version/Node support** must be verified?

### 18.13. Exercise 13 — Choosing a Seccomp Profile

Distinguish between:

```yaml
seccompProfile:
  type: RuntimeDefault
```

```yaml
seccompProfile:
  type: Localhost
  localhostProfile: profiles/api.json
```

```yaml
seccompProfile:
  type: Unconfined
```

In a Restricted namespace, which type can be blocked? When using `Localhost`, what must be ensured before an autoscaler provisions a new Node?

### 18.14. Exercise 14 — EPERM Has Multiple Causes

After enabling `securityContext`, an app fails with:

```text
Operation not permitted
```

Build a troubleshooting decision tree covering:

- UID/GID/file DAC/ACLs.
- Linux capabilities.
- `no_new_privs`.
- seccomp.
- AppArmor/SELinux.
- Device cgroups/volume types.
- Read-only mounts.

Why should you **not** immediately set `privileged: true` or `seccompProfile: Unconfined`?

### 18.15. Exercise 15 — Pod Security Admission Labels

Namespace:

```yaml
metadata:
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

Explain the differences between `enforce`, `warn`, and `audit`. When only `warn` is set, can a root Pod still be created? Why do labels alone not prove PSA is properly configured and enforcing?

### 18.16. Exercise 16 — Restricted vs. Additional Hardening

Classify these fields:

```text
runAsNonRoot: true
allowPrivilegeEscalation: false
capabilities.drop: ALL
seccompProfile.type: RuntimeDefault
readOnlyRootFilesystem: true
automountServiceAccountToken: false
resources.requests.cpu: 10m
```

Which fields are typically part of Linux PSS Restricted requirements? Which are additional hardening or operational choices that **must not be claimed as universally required by Restricted**?

### 18.17. Exercise 17 — Positive and Negative Admission Tests

In lab §13:

1. Why run `--dry-run=server` before `apply`?
2. Which result proves the positive Pod actually ran?
3. Why must the negative dry-run return non-zero when PSA enforces Restricted?
4. Why is `kubectl get pod insecure-probe` returning `NotFound` **insufficient** to prove PSA denied it?
5. Why don't you need to actually run a privileged Pod to test Restricted?

### 18.18. Exercise 18 — securityContext Readback

Write `kubectl` commands to inspect:

- `Pod.spec.securityContext`.
- `Pod.spec.containers[0].securityContext`.
- Namespace PSA labels.
- Pod Events.
- Process `id` and `/proc/1/status` where `exec` is permitted.

Explain the difference between **desired spec** and **effective runtime state**.

### 18.19. Exercise 19 — ServiceAccount/RBAC

A Pod is completely non-root with no privilege escalation, yet has a ServiceAccount authorized to read all Secrets.

What can still happen if the app is compromised? How would you change:

- `serviceAccountName` and RBAC?
- `automountServiceAccountToken`?
- Secret mounts?
- NetworkPolicy egress?
- Auditing/token rotation?

Why does `securityContext` not replace these measures?

### 18.20. Exercise 20 — Sidecars and initContainers

The main app Deployment template complies with Restricted. A webhook injects an `initContainer`:

```yaml
initContainers:
  - name: legacy-init
    image: busybox:1.36
    securityContext:
      privileged: true
```

Can the Pod be rejected by PSA? Why is reviewing only the app container insufficient? Propose a review workflow for vendor images/sidecars and a safe exception process if a genuine platform need exists.

### 18.21. Exercise 21 — Windows Workloads

You receive a hardened Linux manifest with `fsGroup`, `RuntimeDefault` seccomp, `capabilities.drop: ALL`, and an SELinux label. The actual application runs on Windows Nodes.

Describe:

- Why those fields cannot be copied verbatim.
- What role `windowsOptions.runAsUserName` plays.
- What `spec.os.name`, image OS, and Node compatibility checks are needed.
- How Pod Security Standards/Admission rules vary by OS.

### 18.22. Exercise 22 — Changing UID During a StatefulSet Rollout

A database StatefulSet currently uses UID 999, and PVC files are owned by UID 999. The team changes the image and Pod UID to 10001 in a rolling update.

List the risks:

- Permission denied on the data directory.
- Prolonged recursive ownership changes.
- Database failover/leader/quorum disruption.
- Impacted PDB availability.
- Rolling back the Pod image does not revert data permissions.

Propose a canary, backup, and runbook plan before making the change.

### 18.23. Exercise 23 — Coordinating Dockerfile and Kubernetes

A Java image is built with:

```dockerfile
USER 10001:10001
```

Yet the app writes logs to `/var/log/myapp`, which is `root:root 0755` in the image. You want to enable a read-only rootfs.

Design the fix:

- Redirect logs to stdout/stderr or mount a writable path if required.
- Configure proper UID/GID/mount ownership.
- Do not add `NET_ADMIN`/`SYS_ADMIN`.
- Canary test to ensure the app no longer writes to the rootfs.

### 18.24. Exercise 24 — AppArmor Localhost and Node Autoscaling

Node A has a custom AppArmor profile; newly autoscaled Node B lacks the profile. A Pod is scheduled to B and gets stuck in `ContainerCreating`.

Explain why this is not solely a scheduler bug, how Node profile distribution should be verified, and why pinning the Pod to A forever is a poor solution when autoscaling is required.

### 18.25. Exercise 25 — Distinguishing SELinux from Unix Permissions

A file has mode `0777`, yet a process still receives `Permission denied`, and audit logs show an SELinux AVC denial. Explain:

- How MAC differs from DAC.
- Why `chmod 777` does not fix the underlying error.
- Who should inspect SELinux contexts and mount labeling.
- Whether SELinux should be disabled on a production Node.

### 18.26. Exercise 26 — Non-Disruptive Change Workflow

An application with 10 replicas needs to migrate from root to non-root and `drop ALL`. Design:

1. Image compatibility verification.
2. Volume permissions checks.
3. Admission dry-run.
4. 1-replica canary.
5. Positive/negative tests.
6. Gradual rollout honoring `maxUnavailable`/PDB.
7. Monitoring and rollback.
8. Desired state auditing.

Specify stop criteria if error rates rise or PVC mounts fail.

### 18.27. Exercise 27 — Distinguishing PSA from NetworkPolicy

A Pod passes Restricted yet successfully connects to a database in another namespace. Is PSA broken? Explain the control layers of PSS/PSA, CNI NetworkPolicy, database credentials, and application authorization. Why are all of them needed in a multi-tenant system?

### 18.28. Exercise 28 — Least-Privilege Model for a Job

A Job generates CSV reports and writes them to a PVC without needing the Kubernetes API. Write a Pod template excerpt including:

- Non-root UID/GID.
- `runAsNonRoot: true`.
- `fsGroup` if supported by the filesystem/driver.
- `drop ALL` and `allowPrivilegeEscalation: false`.
- `seccompProfile: RuntimeDefault`.
- `automountServiceAccountToken: false`.
- Writable mount for output, and read-only rootfs if app-compatible.

Explain why output PVC permissions and retry/idempotency must also be reviewed even though the lesson focuses on `securityContext`.

### 18.29. Exercise 29 — securityContext Across Multiple Containers

A Pod has:

```text
app:      UID 10001, drop ALL
sidecar:  UID 0, NET_ADMIN
init:     privileged=true
```

Evaluate whether the Pod as a whole can be called hardened; which Pod-level fields can be shared and which must be fixed per container; and what Restricted PSA will block.

### 18.30. Exercise 30 — Investigating an Outage After Enabling Restricted

A production namespace starts enforcing Restricted while older Pods remain running. After rolling out a new image, many Pods fail to be created due to missing seccomp/`drop ALL`, and some created Pods CrashLoop due to read-only rootfs.

Write an incident response plan:

- Halt the rollout and prevent further disruption.
- Separate admission denials from runtime CrashLoops as distinct failure classes.
- Preserve Events and PSA warning evidence.
- Fix Pod templates and images/volumes per error type.
- Restore availability via an approved revision without arbitrarily deleting security policies.
- Inspect PDBs, HPA, and Service endpoints.
- Re-validate via canary before expanding rollout.

## 19. Common Misconceptions

**Myth:** "Putting `securityContext` on the Pod applies every security setting to all containers."  
**Fact:** Some fields are only valid at the container level, and containers can override matching fields. Review app, init, and sidecar containers.

**Myth:** "`runAsNonRoot: true` automatically picks a non-root user for the image."  
**Fact:** It is a requirement not to run as root; the image or `runAsUser` must supply a valid UID and the app must be compatible.

**Myth:** "A non-zero UID guarantees the GID is also non-zero."  
**Fact:** You must check `runAsGroup` and supplemental groups.

**Myth:** "`fsGroup: 20001` makes every PVC chownable."  
**Fact:** Volume/CSI ownership semantics and server ACLs dictate behavior.

**Myth:** "`capabilities.drop ALL` renders RBAC/API tokens powerless."  
**Fact:** Linux capabilities and Kubernetes API authorization are separate layers.

**Myth:** "`allowPrivilegeEscalation: false` revokes all existing privileges."  
**Fact:** It ties into `no_new_privs` and does not replace non-root or dropping capabilities.

**Myth:** "`privileged: true` is still safe if `allowPrivilegeEscalation: false`."  
**Fact:** `privileged` grants broad privileges and alters how other restrictions behave.

**Myth:** "A read-only rootfs means containers cannot write to PVCs or `emptyDir`."  
**Fact:** Writable mounted volumes are managed separately.

**Myth:** "A Restricted namespace automatically generates `securityContext` for every Pod."  
**Fact:** PSA validates at admission; it does not mutate manifests for apps.

**Myth:** "PSA `warn=restricted` means non-compliant Pods will be blocked."  
**Fact:** Only `enforce` rejects Pods under policy; `audit` and `warn` serve observation and notification.

**Myth:** "AppArmor, SELinux, and seccomp are all the same kind of file permission."  
**Fact:** They operate at different layers and carry distinct runtime/Node dependencies.

**Myth:** "One rootless/non-root Pod is enough to secure the cluster."  
**Fact:** You still need image trust, RBAC, Secret lifecycle controls, NetworkPolicy, admission controls, Node security, and logging.

**Myth:** "A passing server-side dry-run means the app will hit zero permission errors."  
**Fact:** It only checks API/admission; runtime filesystem, CSI, and process behavior must be tested in lab/staging.

**Myth:** "Rolling back a Deployment automatically restores PVC data ownership."  
**Fact:** Volume ownership changes can persist after an image/template rollback, requiring a data migration/ownership plan.

## 20. Pre-Production securityContext Review Checklist

A `securityContext` is ready when **security intent is explicit, admission accepts the Pod, the runtime enforces the controls, the app operates properly, and no excessive privileges exist**.

### 20.1. Field-by-Field Checklist

| Item | Must Confirm | Evidence |
|---|---|---|
| Field placement | Pod vs. container matches schema? | Server dry-run, PodSpec |
| Non-root | Does not run as UID 0 | `runAsNonRoot`, `runAsUser`, `id -u` |
| Primary GID | Does not accidentally use GID 0 | `runAsGroup`, `id -g` |
| Supplemental groups | Only necessary groups included | `id -G`, image memberships, policy |
| `fsGroup` | Volume/CSI supports it, UID accesses data cleanly | Staging mount/permission test |
| `fsGroupChangePolicy` | Does not cause excessive startup chown delays | Driver docs, mount timing |
| `privileged` | Not privileged for regular apps | Container `securityContext` |
| Capabilities | `drop ALL`, add only necessary privileges | Container spec, `CapEff`, functional test |
| Privilege escalation | `NoNewPrivs` applied | `allowPrivilegeEscalation=false`, proc status |
| Root filesystem | Read-only when app supports it | `readOnlyRootFilesystem`, mount/test |
| Writable paths | Mount only required temporary/persistent volumes | App write inventory, `volumeMounts` |
| Seccomp | `RuntimeDefault` or approved `Localhost` | Spec, runtime evidence |
| AppArmor | Profile supported and loaded on Nodes | Node/image policy, runtime Events |
| SELinux | Valid labels/contexts | Platform audit/logs, mount verification |
| Sysctls | Only safe/approved values | Admission, Node/kernel review |
| ServiceAccount | Token mounted only if needed, least-privilege RBAC | PodSpec, ServiceAccount, RBAC review |
| Secret mounts | Scoped to right container/path, no leaks | Volumes/mounts/rotation policy |
| PSA | Namespace `enforce`/`warn`/`audit`/version accurate | Namespace labels, negative dry-run |
| Sidecars/init | Every container scope reviewed | Final PodSpec |
| Windows/Linux | Fields match OS/node version | `spec.os.name`, support matrix |
| Rollout | Canary, readiness/SLOs, and rollback ready | Change plan, metrics |
| Data integrity | PVC ownership/migration verified | Backup/restore/checksum, storage owner |

### 20.2. Release Reviewer Go/No-Go Checklist

**Go** when:

1. The app/image supports numeric non-root UID/GID without requiring full root.
2. Capabilities are dropped/minimized, with documented rationale and owners for exceptions.
3. Seccomp/LSM profiles exist on all Nodes eligible to run the workload.
4. The app writes only to designated writable paths, never arbitrarily to the image rootfs.
5. PVC/CSI permissions and `fsGroup` behavior are verified against the real backend.
6. Both PSA admission and Pod runtime behavior pass canary testing.
7. Sidecars and `initContainers` do not expand privileges unintentionally.
8. ServiceAccount, RBAC, Secret access, and NetworkPolicy are reviewed independently.
9. Deployment/StatefulSet/Job rollouts include health checks, logs, and a rollback plan.
10. Data, backups, and ownership can be restored if user/group changes cause issues.

**No-Go** when:

- Image startup identity is unknown or the app cannot run non-root yet.
- The team plans to enable `privileged: true` or `SYS_ADMIN` to bypass an uninvestigated permission error.
- A `Localhost` seccomp/AppArmor profile exists on only one Node while the workload autoscales across Nodes.
- PSA Restricted is newly enforced across production without inventorying sidecars or legacy Pods.
- A StatefulSet volume holding live data requires recursive ownership changes without backups or a maintenance plan.
- There is no observability or recovery path if the app CrashLoops after hardening.

A No-Go condition does not mean abandoning security goals; it means resolving **compatibility or data safety** before deploying.

### 20.3. Four Final Questions Before Merging

1. **Who is running?** Are UID/GID/groups defined and proven non-root?
2. **What is it allowed to do?** Are capabilities, `no_new_privs`, rootfs/volumes, seccomp, AppArmor, and SELinux properly constrained?
3. **Who enforces it?** Are PSA/admission, ServiceAccount/RBAC, namespace ownership, and Node runtime policies actually active?
4. **Can it still serve traffic?** Are app readiness/SLOs, PVC data, and rollout/rollback verified in a production-like environment?

If any of these four questions cannot be answered, the Pod should not yet be declared "fully hardened."

## 21. Quick-Reference Manifest Table

| Goal | Starting Field | Placement Level |
|---|---|---|
| Run as UID 10001 | `runAsUser: 10001` | Pod or container |
| Run with primary GID 10001 | `runAsGroup: 10001` | Pod or container |
| Forbid root processes | `runAsNonRoot: true` | Pod or container |
| Add group for filesystem volumes | `fsGroup: 20001` | Pod |
| Add explicit groups | `supplementalGroups` | Pod |
| Restrict merging image groups | `supplementalGroupsPolicy: Strict` if supported | Pod |
| Reduce chown overhead on volume mounts | `fsGroupChangePolicy: OnRootMismatch` if supported | Pod |
| Avoid privileged mode | `privileged: false` | Container |
| Prevent privilege escalation via exec | `allowPrivilegeEscalation: false` | Container |
| Drop Linux capabilities | `capabilities.drop: ["ALL"]` | Container |
| Add one specific capability | `capabilities.add`, e.g., `NET_BIND_SERVICE` | Container |
| Make image rootfs read-only | `readOnlyRootFilesystem: true` | Container |
| Allow writes only to `/tmp` | `emptyDir` + `volumeMounts.mountPath: /tmp` | Pod volumes + container mounts |
| Filter syscalls | `seccompProfile.type: RuntimeDefault` | Pod or container |
| Default AppArmor | `appArmorProfile.type: RuntimeDefault` if supported | Pod or container |
| SELinux labels | `seLinuxOptions` when required by policy | Pod or container |
| Namespace-scoped kernel tuning | `sysctls` conditionally | Pod |
| Prevent auto-mounting API token | `automountServiceAccountToken: false` | Pod (not `securityContext`) |
| Enforce PSS Restricted | Namespace PSA labels | Namespace (not `securityContext`) |
| Restrict Pod egress | NetworkPolicy with CNI support | NetworkPolicy (not `securityContext`) |
| Reduce Kubernetes API permissions | ServiceAccount + RBAC | Separate API objects |

### 21.1. Short Reference YAML

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: quick-reference
  namespace: workload-security-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    fsGroup: 20001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "exec sleep 3600"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: tmp
          mountPath: /tmp
  volumes:
    - name: tmp
      emptyDir: {}
```

**Read at two levels:** `spec.securityContext` sets the baseline for processes and Pod volumes, while `spec.containers[].securityContext` restricts the privileges and rootfs of **that specific container**. This template has no Service for network access and holds no real data. Never assume any arbitrary image works with this UID without testing.

## 22. Summary

**Pod-level and container-level `securityContext` settings complement each other without replacing one another.** Pod-level fields define baselines like `runAsUser`, `runAsGroup`, `runAsNonRoot`, `fsGroup`, supplemental groups, and seccomp; container-level fields can override shared settings while controlling container-specific privileges like `privileged`, `allowPrivilegeEscalation`, `capabilities`, and `readOnlyRootFilesystem`. Reviews must therefore examine **both the Pod and every container**, including init and sidecar containers.

**Running non-root does not automatically make a workload secure or able to write data.** UID, GID, and groups must align with the image and filesystem; `fsGroup` depends on volume type and CSI support; raw block devices have different permission semantics; and read-only rootfs requires mounting writable volumes at the right paths. Seccomp, AppArmor, and SELinux add kernel-level enforcement dependent on profiles, runtimes, and Nodes. When an app hits `EPERM` or `EACCES`, diagnose the exact failing layer instead of relaxing the entire `securityContext`.

**Pod Security Admission Restricted** rejects non-compliant Pods when `enforce` is enabled, but it does not automatically inject UIDs, profiles, or mounts to fix apps. Nor does it replace ServiceAccount RBAC, Secret lifecycle management, NetworkPolicy, or image supply-chain security. Support and policy details vary across Kubernetes, CRI, and OS versions; use dry-runs, canaries, and runtime verification before production rollout.

Safe hands-on practice follows **inspect PodSpec → verify UID/GID/`CapEff`/`NoNewPrivs`/seccomp → test approved writable volumes → negative PSA server-side dry-run → monitor readiness/Events → clean up lab resources properly**. In production, deploy via GitOps and change review, take backups before touching PVCs, roll out via canary, and maintain clear rollback plans.

**Conclusion:** Configuring `securityContext` properly translates the principle of **least privilege** into verifiable runtime attributes while keeping applications aligned with desired state, data permissions, availability, and safe operations on Kubernetes.
