# Running as an Unprivileged User and Managing UID and GID

## 1. The Problem: A Container Works, but Should Not Run as Root

A Deployment runs an HTTP container that writes cache files to `/work`. Because the image was packaged hastily, the process starts as UID 0 (`root`) by default. The operations team wants to reduce blast radius if the application is compromised by switching to an unprivileged UID, allowing writes only to a dedicated volume, and granting no extra Linux capabilities. After enabling `runAsNonRoot: true`, the Pod fails to start; in another scenario, the Pod starts, yet the application returns `Permission denied` when writing a file.

This is not a single error. Three questions must be separated:

1. **What identity does the process run under?** The actual UID, primary GID, and supplemental groups used by the container runtime.
2. **Does that identity have permission to access files/volumes?** The kernel checks owner, group, mode bits, ACLs, read-only mounts, and storage driver policies.
3. **Does the application still hold excessive privileges?** Linux capabilities, privilege escalation, writable root filesystems, host mounts, Pod Security Admission, and Kubernetes API access must still be managed independently.

For instance, `runAsUser: 10001` makes the process run as UID 10001, yet **does not automatically `chown` the entire image**, does not make a `root:root 0755` directory writable, and does not implicitly change the GID. Conversely, `fsGroup: 2000` helps grant access to **supported volume types**, yet **does not change the process UID** and does not guarantee write access across every filesystem type.

This lesson belongs to the **Workload Security** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. The overall module covers Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; practicing deployment, updates, monitoring, and workload troubleshooting according to **desired state** and **safe operation** principles.

### Learning Objectives

After completing this lesson, you will be able to:

- Distinguish UID, primary GID, supplemental groups, owner/group/other permissions, and Linux capabilities.
- Correctly apply `runAsNonRoot`, `runAsUser`, and `runAsGroup` in Pod/container `securityContext`.
- Explain interactions with the `USER` instruction in a Dockerfile/image, especially images declaring a **string username** or UID 0.
- Know when `fsGroup`, `supplementalGroups`, and `fsGroupChangePolicy` are needed, and how to check whether a driver applies group permissions to a volume.
- Distinguish write permissions across the root filesystem, `emptyDir`, PVCs, Secret/ConfigMap/projected volumes, and `readOnly` mounts.
- Combine non-root execution with `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]`, `seccompProfile`, and Pod Security Admission.
- Run a hands-on lab where two containers with different UID/GIDs share a volume in a **Restricted** lab namespace, verifying via `id`, `ls`, file read/write, and safe cleanup.
- Isolate `CreateContainerConfigError`, `Permission denied`, `Read-only file system`, and volume mount errors without "fixing" them via `privileged` or `chmod 777` in production.

## 2. Understanding the Linux Model: UID, GID, and Filesystem Permissions

### 2.1. UID Is Not Username

Linux uses **numeric UIDs** to identify users during resource permission checks. Display names such as `appuser`, `nobody`, or `www-data` are merely mappings from identity files or services like `/etc/passwd`, not the primary source used by the kernel for access decisions.

Example:

```text
/etc/passwd (illustrative):
appuser:x:10001:10001:Application:/app:/sbin/nologin
          │     │
          UID   default primary GID
```

A container can run under UID 10001 **even if there is no `appuser` entry in `/etc/passwd`**. `id -u` will still report the UID; some tools that look up usernames (`whoami`, name-lookup libraries) may report an error. That **does not mean the container is running as root**.

Similarly, two different images might assign different names to UID 10001. On filesystems, traditional permissions rely on **numeric UID/GID**; therefore, align numeric identity values consistently when sharing volumes.

### 2.2. Primary GID and Supplemental Groups

Each process typically has:

- **UID:** user identity, e.g., 10001.
- **Primary GID:** primary group of the process, e.g., 10001.
- **Supplemental groups:** additional groups, e.g., 2000 for a shared volume and 3000 for another legitimate requirement.

Inside a container:

```text
$ id
uid=10001 gid=10001 groups=10001,2000
```

Here `2000` is a **supplemental group**, not the UID or primary GID. When a file has group owner 2000 and group-write permission, the process can typically write to the file unless blocked by other controls.

### 2.3. Reading File Owner, Group, and Mode

Example `ls -l` output:

```text
-rw-rw-r-- 1 10001 2000 28 Nov 29 10:00 /shared/message.txt
│││││││││  │  │
│││││││││  │  └─ Group owner GID 2000
│││││││││  └──── Owner UID 10001
└───────── Permission bits
```

Permissions are typically split into three triplets:

| Checked Entity | Example | Meaning |
| --- | --- | --- |
| **Owner** | `rw-` | Owning UID has read/write permission |
| **Group** | `rw-` | Process belonging to owning GID has read/write permission |
| **Other** | `r--` | Process matching neither owner nor group has read permission |

For instance, `0664` is owner `rw-`, group `rw-`, other `r--`; `0755` is owner `rwx`, group/other `r-x`. To create a file inside a directory, a process needs appropriate permissions on the **parent directory**, typically **write + execute**; write permission on a file alone is not enough to create or unlink entries in a restricted directory.

The kernel also evaluates ACLs, mount options, SELinux/AppArmor, and other security controls when enabled. **Having the right UID/GID does not guarantee an operation succeeds**, and file mode bits are not the sole line of defense.

### 2.4. What Makes Root Different?

UID 0 is `root` in the traditional Linux identity space. Root typically holds privileges that bypass standard permission checks inside the container depending on capabilities and user namespace mappings. This **does not automatically make container root equivalent to Kubernetes `cluster-admin`**, yet it significantly increases risk when:

- The container mounts `hostPath` or sensitive devices.
- The process holds powerful Linux capabilities.
- The container is configured as `privileged` or allows privilege escalation.
- A container runtime or kernel vulnerability exposes a container escape vector.

Running under a non-root UID **reduces the privilege surface**, though it does not eliminate all risks or replace OS patching, API token protection, and RBAC.

## 3. Pod and Container `securityContext`: Using the Right Level

### 3.1. Two Configurable Scopes

Kubernetes allows declaring certain security attributes at the **Pod level** and others at the **container level**:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: identity-example
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 2000
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "id && sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

This is a **structural example**, not a complete production template: production workloads require requests/limits, a namespace, probes, and application-specific filesystem checks. Pod-level identity fields serve as defaults for containers unless overridden by corresponding container settings.

### 3.2. Precedence Rules

When a field exists at both the Pod and container levels:

```yaml
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
  containers:
    - name: migration
      image: busybox:1.36
      securityContext:
        runAsUser: 10002
        runAsGroup: 10002
```

The `migration` container runs with UID 10002/GID 10002; **container-level values override Pod-level values**. This applies to fields present at both levels such as `runAsUser`, `runAsGroup`, and `runAsNonRoot`.

However, **not every field exists at both levels**. `fsGroup`, `supplementalGroups`, and supplemental group policies belong in `Pod.spec.securityContext`; `allowPrivilegeEscalation`, `readOnlyRootFilesystem`, and `capabilities` belong in **container `securityContext`**. Never put `fsGroup` inside `containers[].securityContext` expecting the API to accept it.

### 3.3. Key Fields Summary Table

| Field | Typical Location | Purpose |
| --- | --- | --- |
| `runAsNonRoot` | Pod or container | Require the container to run with a non-zero UID |
| `runAsUser` | Pod or container | Assign numeric UID for the process |
| `runAsGroup` | Pod or container | Assign numeric primary GID |
| `fsGroup` | Pod | Add supplemental group and assist with group ownership/permissions on supported volumes |
| `supplementalGroups` | Pod | Add supplemental group IDs to container processes |
| `supplementalGroupsPolicy` | Pod, **if supported by version/node** | Control whether groups from the image's `/etc/group` are merged |
| `fsGroupChangePolicy` | Pod | Choose how kubelet adjusts group ownership/permissions on supported volumes |
| `allowPrivilegeEscalation` | Container | Restrict a process from gaining more privileges via setuid/setgid mechanisms |
| `readOnlyRootFilesystem` | Container | Mount the container's root filesystem read-only |
| `capabilities` | Container | Drop/add Linux capabilities, preferring dropping all unnecessary ones |
| `seccompProfile` | Pod or container | Filter system calls using a profile |

These fields represent **distinct layers**. `runAsNonRoot: true` does not enable `readOnlyRootFilesystem` or drop Linux capabilities. Likewise, `fsGroup` does not replace `runAsUser`.

## 4. `runAsNonRoot`, `runAsUser`, and Dockerfile `USER`

### 4.1. `runAsNonRoot: true` Is a Validation Check, Not a UID Selector

Example:

```yaml
securityContext:
  runAsNonRoot: true
```

It tells the runtime/kubelet **not to start the container if the determined effective UID is root**. However, it **does not specify which UID to run as**. The UID must come either from `runAsUser` or from the `USER` metadata in the image.

If the image includes:

```dockerfile
FROM alpine:3.20
USER 10001:10001
```

a Pod setting `runAsNonRoot: true` can typically verify the non-root UID. Still, real-world images have entrypoints, file ownership, user/group databases, and permission needs; a valid UID setting is **necessary, not sufficient for application success**.

### 4.2. Image Uses `USER root` or Defaults to UID 0

If a Pod enables `runAsNonRoot: true` while the image defaults to UID 0 and neither Pod nor container overrides it with a non-zero UID, kubelet may refuse to create the container and report:

```text
CreateContainerConfigError
container has runAsNonRoot and image will run as root
```

Do not fix this error by **disabling `runAsNonRoot`** if your goal is security baseline compliance. Inspect the image, fix the Dockerfile or specify an appropriate non-zero UID, and ensure the app has permissions to read/execute binaries and write to required paths.

### 4.3. Image Uses a String Username `USER appuser`

Example:

```dockerfile
FROM alpine:3.20
RUN addgroup -g 10001 -S app && adduser -u 10001 -S -G app appuser
USER appuser
```

Some kubelet/runtime setups **cannot verify a numeric UID solely from a string username** when the Pod sets only `runAsNonRoot: true`; you may see a message like:

```text
container has runAsNonRoot and image has non-numeric user
cannot verify user is non-root
```

The sustainable fix is to use a **numeric `USER`** in the image or specify a non-zero numeric `runAsUser` alongside `runAsNonRoot: true` on the Pod/container, then confirm the application works. **Never assume a string `USER` is always resolved as non-root by kubelet** across every version and CRI.

### 4.4. Keep `runAsUser` and `runAsGroup` Consistent

Recommended example:

```yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
```

`runAsUser` guarantees a numeric UID; `runAsGroup` assigns the primary GID. If `runAsGroup` is omitted, the primary GID may come from the image/runtime and in some setups remain **GID 0**, even when the UID is non-zero. Checking only `id -u` is therefore insufficient; check **`id -u`, `id -g`, and `id -G`**.

**GID 0 is not automatically equivalent to root UID 0.** Nonetheless, files or directories owned by group 0 with group-write permissions can become writable, so GID must also be controlled.

### 4.5. Images Should Be Built for Non-Root

A well-built image does not need root privileges to serve requests:

```dockerfile
FROM alpine:3.20
RUN addgroup -g 10001 -S app \
 && adduser -u 10001 -S -G app -h /home/app app \
 && mkdir -p /app \
 && chown -R 10001:10001 /app
WORKDIR /app
USER 10001:10001
CMD ["/bin/sh", "-c", "id && sleep 3600"]
```

This is an **instructional Dockerfile** showing how to prepare the user and directory permissions during image build; it is not yet an HTTP application or a scanned/digest-pinned image. Build under appropriate build-time privileges, then switch to the non-root `USER` for runtime. Writable paths such as cache, tmp, or logs should be handled explicitly via writable volumes or proper filesystem permissions.

**Never run `chown -R /` at runtime or grant `privileged` to fix an image.** Ownership of application files should be established during image build; volume data follows a different lifecycle and needs proper volume permission mechanisms.

## 5. Groups for Volumes: `fsGroup` and Write Access Between Containers

### 5.1. What Problem Does `fsGroup` Solve?

Suppose two containers in the same Pod run under different UIDs:

```text
Container writer:
  UID=10001, primary GID=10001

Container reader:
  UID=10002, primary GID=10002

Pod:
  fsGroup=2000
```

Kubernetes can add group 2000 to the process groups and, for supported volume types, adjust the volume's group ownership and permissions. When the directory has group 2000 and group read/write/execute bits, both containers can interact with the data via group permissions.

```mermaid
flowchart LR
    subgraph Pod["Pod: fsGroup=2000"]
      A["writer UID 10001
      GID 10001 + group 2000"]
      B["reader UID 10002
      GID 10002 + group 2000"]
      V["Volume /shared
      group owner 2000
      group rwx"]
    end
    A -->|"write"| V
    B -->|"read/write if file mode permits"| V
```

Notes:

- `fsGroup: 2000` **does not change the process UID**.
- `fsGroup` **does not mean files on the image rootfs are changed to group 2000**.
- Volume group/permission changes depend on **volume type, driver, filesystem, and policy**.
- Which group newly created files receive also depends on **the directory's setgid bit, primary group, umask, ACLs**, and filesystem implementation.
- `fsGroup` does not make a `readOnly: true` mount writable.

### 5.2. `fsGroup` vs. `runAsGroup`

Example:

```yaml
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 2000
```

`runAsGroup: 10001` assigns the **primary GID**. `fsGroup: 2000` typically grants **supplemental group** 2000 to processes and coordinates group ownership on supported volumes.

Setting only `runAsGroup: 2000` gives the application primary GID 2000, yet **does not instruct kubelet to manage volume ownership via `fsGroup`**. Setting only `fsGroup: 2000` without `runAsGroup` can leave the process's primary GID unexpected.

### 5.3. `supplementalGroups` and Groups from the Image

Example:

```yaml
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 2000
    supplementalGroups:
      - 3000
```

The process may appear with groups `10001,2000,3000`. Under the default **Merge** behavior in environments supporting this model, the runtime may also include group memberships associated with the user in the image's `/etc/group`. This can introduce **unexpected group permissions** not visible in the Pod manifest.

Image example:

```text
/etc/group (illustrative)
shared:x:50000:appuser
```

If the user inside the image is a member of group `50000`, that group can appear in the process even though the Pod only specifies `fsGroup: 2000`. This poses a particular risk in multi-tenant environments or where volumes/filesystems isolate data by group ID.

Some Kubernetes versions provide `supplementalGroupsPolicy`:

```yaml
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 2000
    supplementalGroups:
      - 3000
    supplementalGroupsPolicy: Strict
```

`Strict` restricts attached groups strictly to those explicitly declared rather than automatically merging groups from `/etc/group` (`Merge`). **Do not apply this snippet verbatim on a cluster without verifying field support, feature gates, and node runtime compatibility.** When a node does not support the policy, Pods may fail scheduling or startup, or behave per that version's semantics; always check actual version documentation and node support.

### 5.4. Volume Permissions and `umask`

When two containers share a volume, ensure files created by container A carry appropriate group permissions for B. For example, in shell:

```bash
umask 0002
printf 'hello\n' > /shared/message.txt
```

For files created with normal default modes, `umask 0002` enables group-write (`0664`); if the shared directory has the setgid bit and the right group owner, newly created files typically inherit the directory's group. Conversely, `umask 0077` creates `0600` files, blocking container B from reading or writing **even with the same supplemental group**.

This explains "we set `fsGroup`, yet the reader still gets Permission denied": inspect the permissions of the **specific files and directories** after creation, not just the `fsGroup` field in the Pod spec.

## 6. `fsGroupChangePolicy` and CSI/PVC Differences

### 6.1. Why Can Kubelet Start Pods Slowly with Large Volumes?

For filesystem volumes holding vast numbers of files, recursively changing group ownership and permissions at mount time can add substantial startup delay. Kubernetes provides a Pod-level field:

```yaml
spec:
  securityContext:
    fsGroup: 2000
    fsGroupChangePolicy: OnRootMismatch
```

Two common values:

| Value | Behavior |
| --- | --- |
| `Always` | Kubelet performs ownership/permission updates on the volume whenever mounting, if supported |
| `OnRootMismatch` | Performs recursive updates only if inspecting the volume root directory shows mismatched group/permissions |

**`OnRootMismatch` is an optimization, not a guarantee that every child file has the right permissions.** If the root directory looks right while some nested files have incorrect groups or modes, the needed recursive chown/chmod may be skipped, leaving the app with `Permission denied`.

### 6.2. Not Every Volume Type Is Affected

`fsGroupChangePolicy` **has no effect on certain ephemeral volume types** such as `secret`, `configMap`, and `emptyDir` under documented kubelet behavior. Other volume types and CSI drivers may also behave differently.

Specifically, when a CSI driver supports delegating `fsGroup` via CSI volume mount group capabilities, kubelet may **hand filesystem group handling off to the CSI driver**. In such cases, kubelet's `fsGroupChangePolicy` does not govern driver-side permission updates in the same way.

Do not assume `fsGroupChangePolicy: OnRootMismatch` is a universal fix for NFS, object-backed filesystems, or storage backends that do not support `chown`.

### 6.3. `CSIDriver.spec.fsGroupPolicy`

A CSI driver can advertise its `fsGroup` handling policy on the `CSIDriver` object:

```yaml
spec:
  fsGroupPolicy: ReadWriteOnceWithFSType
```

Values used by Kubernetes CSI integration include:

- **`ReadWriteOnceWithFSType`:** applies conditions based on access mode, filesystem type, and how Kubernetes mounts the driver.
- **`File`:** requests handling volume file ownership/permissions appropriately without the same default constraints.
- **`None`:** Kubernetes does not alter filesystem permissions based on `fsGroup` through this mechanism.

This is a **`CSIDriver` spec excerpt for inspection**, not a manifest to apply. Exact `fsGroup` semantics vary by driver, version, and whether the CSI driver manages mount groups natively. Never modify a shared `CSIDriver` just to work around a UID/GID error on a single Pod.

**Read-only** inspection commands:

```bash
kubectl --context LAB_CONTEXT get csidrivers
kubectl --context LAB_CONTEXT get csidriver LAB_DRIVER -o yaml
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe pod LAB_POD
```

`LAB_CONTEXT`, `LAB_DRIVER`, `LAB_NAMESPACE`, and `LAB_POD` are placeholders. If you lack permissions to read `CSIDriver` or Pod objects, ask the platform team to inspect them under least-privilege RBAC rather than requesting `cluster-admin`.

### 6.4. Backends Where Changing Owner Is Not Straightforward

- **NFS root-squash:** `chown` operations from nodes/containers may be rejected by the server; group ownership must be prepared on the storage server/backend.
- **Read-only PV/mount:** `fsGroup` cannot make a read-only mount writable.
- **CSI driver manages permissions independently:** `fsGroup` may be ignored or apply only in specific configurations.
- **Legacy datasets with many files:** `OnRootMismatch` or a matching root directory can mask nested files with incorrect owners/groups.
- **Application permissions:** an app using `umask 0077` or creating `0700` directories remains inaccessible to group 2000.
- **SELinux/AppArmor:** can still deny access even when UID/GID and mode bits match.

For PVs/PVCs holding important data, never run `chmod -R 777` or `chown -R` directly in production without backups and a review of data ownership and storage semantics. Changing ownership across massive datasets can disrupt operations.

## 7. Volumes, Root Filesystem, and Paths Applications Need to Write

### 7.1. `readOnlyRootFilesystem` Does Not Make Every Mount Read-Only

A container can specify:

```yaml
securityContext:
  readOnlyRootFilesystem: true
```

This mounts the image's root filesystem read-only; the process cannot arbitrarily create `/app/tmp` or modify `/etc/config` inside the image layer. However, if the Pod mounts a writable volume at `/work`, the application **can still write to `/work`** if filesystem permissions allow.

```yaml
# Pod.spec excerpt
volumeMounts:
  - name: work
    mountPath: /work
volumes:
  - name: work
    emptyDir:
      sizeLimit: 16Mi
```

This is a Pod spec excerpt. `readOnlyRootFilesystem` and `emptyDir` **complement each other**: the image remains immutable at runtime while the app gets a bounded scratch area. `emptyDir.sizeLimit` sets a Kubernetes local ephemeral storage limit whose enforcement/monitoring depends on the node and kubelet.

### 7.2. `emptyDir` vs. PVC

| Volume Type | Purpose | UID/GID Permissions |
| --- | --- | --- |
| `emptyDir` | Ephemeral scratch tied to Pod lifecycle | Supports `fsGroup`/corresponding permissions; verify mode and newly created files |
| Filesystem PVC | Data with lifecycle independent of the Pod | Depends on filesystem, CSI driver, `fsGroupPolicy`, mount options, and existing data |
| `configMap` | Provide configuration | Typically **read-only** content; not a writable runtime store |
| `secret` | Provide sensitive data | Typically mounted read-only; requires credential and permission governance |
| `projected` | Combined ServiceAccount token/ConfigMap/Secret/Downward API | Usually read-only; managed content should not be modified arbitrarily |

**Being able to read a Secret file does not mean the Pod should be allowed to call the Kubernetes API to read all Secrets.** Process file access on a mounted file is distinct from RBAC permissions on `secrets` resources in kube-apiserver.

### 7.3. Why Running `chmod` on Secret/ConfigMap Volumes Is Not a Solution

Secret and ConfigMap files are managed by kubelet and typically mounted read-only. When hitting `Permission denied`:

- Check `defaultMode`, `items[].mode`, `runAsUser`/`runAsGroup`, and file read permissions.
- Verify the exact mount path and volume source.
- Do not attempt to `chmod`/`chown` read-only files from inside the container as a durable configuration.
- Never set `defaultMode: 0777` to expose credentials to every process.
- If the application must modify or generate a file from configuration, keep the source configuration volume read-only and write derived files to a dedicated writable scratch volume with proper permissions.

Across YAML 1.2 and different serialization tools, numeric file mode representations can be confusing; when inspecting `kubectl get pod -o yaml`, confirm actual modes via `ls -l` rather than guessing from octal vs. decimal output.

### 7.4. Do Not Use `subPath` to Hide Permission Errors

`subPath` mounts a subpath within a volume, yet does not fix ownership and sometimes carries distinct update semantics (especially for ConfigMaps and Secrets). Mounting over a path that already has files in the image hides the original files, so permissions must be verified on the **actual active mount**.

Never replace an unwritable volume with `hostPath` just because it "seems easier to chmod." `hostPath` exposes the node filesystem and violates Pod Security Restricted.

## 8. Hardening Layers Beyond UID/GID

### 8.1. Why Non-Root Alone Is Not Enough

Setting only:

```yaml
securityContext:
  runAsUser: 10001
```

does not mean a Pod is locked down. A process can still:

- Write to paths it owns on the root filesystem.
- Use Linux capabilities left enabled by default or explicitly added.
- Exploit setuid/setgid executables where allowed.
- Access a mounted ServiceAccount token.
- Connect over the network to any service without NetworkPolicy restrictions.

Design for defense in depth rather than treating "UID != 0" as a complete security standard.

### 8.2. Secure Container Baseline

```yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities:
    drop: ["ALL"]
  seccompProfile:
    type: RuntimeDefault
```

This is a **reference container `securityContext`**; `seccompProfile` can also be placed at the Pod level. When applying to real workloads, verify API version, runtime, kernel, and app compatibility. Applications needing specific syscalls, low ports, or filesystem writes may need controlled exceptions rather than stripping away all protections.

### 8.3. `allowPrivilegeEscalation: false`

This field instructs the runtime to prevent processes from gaining additional privileges via mechanisms like setuid/setgid binaries; on Linux this typically maps to `no_new_privs`. It **does not strip existing privileges**, nor does it replace `runAsNonRoot` or drop granted capabilities.

If a container runs `privileged` or holds `CAP_SYS_ADMIN`, privilege escalation semantics have runtime-specific limitations and exceptions. In Restricted workloads, **never use those privileges**.

### 8.4. `capabilities.drop: ["ALL"]`

Linux capabilities split traditional root privileges into units such as `NET_BIND_SERVICE`, `CHOWN`, and `DAC_OVERRIDE`. Dropping all capabilities and adding back only strictly required ones shrinks the blast radius:

```yaml
securityContext:
  capabilities:
    drop:
      - ALL
```

Under Pod Security Restricted, adding capabilities is tightly constrained (typically limited to exceptions like `NET_BIND_SERVICE`). When an HTTP server needs to listen, prefer an **unprivileged port like 8080** with a Service mapping port 80/443 to the backend port instead of elevating container privileges.

### 8.5. Seccomp, AppArmor, and SELinux

`seccompProfile: RuntimeDefault` applies the container runtime's default profile to restrict system calls; AppArmor and SELinux add further protection when supported by the node and platform.

These are **policy layers independent** of UID/GID: an operation with matching owner/group can still be denied by SELinux. Never remove seccomp or change node-wide SELinux labels to bypass an uninvestigated `Permission denied`.

### 8.6. Disable ServiceAccount Token Mounting When API Access Is Unneeded

```yaml
spec:
  automountServiceAccountToken: false
```

This reduces the chance a compromised application can abuse a token to call the Kubernetes API. If the Pod genuinely needs API access, assign a dedicated ServiceAccount with least-privilege RBAC, projected tokens with proper lifecycle/audience, and token protection. **Non-root does not make a bearer token harmless if the process can read it.**

## 9. Pod Security Admission and Its Boundary with RBAC

### 9.1. Restricted Namespaces Block Many Dangerous Settings

Pod Security Admission (PSA) uses Namespace labels such as:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: workload-identity-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
```

When PSA is enforcing, the **Restricted** standard requires or restricts attributes such as:

- Running non-root under `runAsNonRoot` policy without UID 0.
- Forbidding `privileged` containers, host namespaces, `hostPath`, and various host exposures.
- Restricting Linux capabilities, requiring `allowPrivilegeEscalation: false`, and requiring a valid seccomp profile.
- Limiting allowed volume types.

**Not every cluster enables PSA or enforces the exact same policy version.** Namespace labels take effect only when the admission plugin is active; additionally, ValidatingAdmissionPolicy or custom webhooks may be present.

### 9.2. Admission Errors vs. Kubelet Errors

A Pod specifying `runAsNonRoot: true` and `runAsUser: 0` can be blocked by **admission validation/PSA** for violating policy. A Pod omitting `runAsUser` whose image declares a non-numeric `USER appuser` may pass the API server, only for **kubelet to reject container creation** because it cannot verify a non-root user.

These happen **at different stages**:

```text
API request CREATE Pod
   ├── AuthN/AuthZ/Admission: Is the Pod allowed to be persisted?
   └── If persisted successfully:
         Scheduler → kubelet → container runtime
                              └── Check image USER and runAsNonRoot
                                   → possible CreateContainerConfigError
```

Never widen ServiceAccount RBAC to fix a kubelet UID error. Conversely, if RBAC returns `403` during Pod creation, even a perfect `securityContext` will not bypass authorization.

### 9.3. Monitor Permissions to Modify Namespace Labels

Anyone permitted to edit Namespace labels can alter PSA enforcement and some NetworkPolicy `namespaceSelector` matches. In shared clusters, administrators must restrict RBAC/admission around Namespace labels and enforce change workflows.

Never lower `pod-security.kubernetes.io/enforce` from `restricted` to `privileged` to "fix" an app demanding root. Instead, fix image/volume ownership and request the minimum required permissions.

## 10. Lab: Two Containers with Different UID/GIDs Sharing `emptyDir` via `fsGroup`

### 10.1. Lab Design and Scope

This lab uses **a dedicated namespace** `workload-identity-lab` and a Pod `shared-group-demo` with two containers:

| Container | UID | Primary GID | Supplemental Group via Pod `fsGroup` | Role |
| --- | ---: | ---: | ---: | --- |
| `writer` | 10001 | 10001 | 2000 | Create `/shared/message.txt` |
| `reader` | 10002 | 10002 | 2000 | Read and append a line to the file |

`/shared` is an `emptyDir` volume **shared within the Pod**. When the volume supports `fsGroup` as in a standard lab environment, kubelet applies appropriate group permissions; the `writer` shell sets `umask 0002` so newly created files grant group write access. **The image root filesystem is not shared**, no persistent PV/PVC is used, and no ServiceAccount token is mounted.

Prerequisites:

1. An **approved kind/minikube or test cluster**, never production.
2. Permissions to create Namespaces/Pods within lab scope, with `busybox:1.36` permitted by registry/admission policies.
3. No Pod Security policy stricter than Restricted blocking valid non-root configurations.
4. The namespace `workload-identity-lab` is not owned by someone else; if already in use, pick a new name consistently.
5. Do not modify CNI, CSI, kubelet, user namespaces, node seccomp, or cluster admission controllers.

The lab uses `emptyDir.sizeLimit: 16Mi`, small CPU/memory requests/limits per container, `restartPolicy: Never`, and `activeDeadlineSeconds: 600` to avoid running indefinitely. **Pod termination via deadline does not automatically delete the namespace**; cleanup is still required.

### 10.2. Cluster Preflight

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get nodes -o wide
kubectl --context LAB_CONTEXT get namespace workload-identity-lab
kubectl --context LAB_CONTEXT auth can-i create namespaces
```

Replace `LAB_CONTEXT` with your verified context. `NotFound` from `get namespace` is normal before creation. If the namespace already exists and belongs to another team, **do not overwrite or delete it**. If you lack permissions, request an appropriately scoped lab environment rather than asking for `cluster-admin`.

### 10.3. Full Manifest

Save as `nonroot-uid-gid-lab.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: workload-identity-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: v1
kind: Pod
metadata:
  name: shared-group-demo
  namespace: workload-identity-lab
  labels:
    app: uid-gid-training
spec:
  restartPolicy: Never
  activeDeadlineSeconds: 600
  automountServiceAccountToken: false
  terminationGracePeriodSeconds: 5
  securityContext:
    runAsNonRoot: true
    fsGroup: 2000
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: writer
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          umask 0002
          echo "writer identity:"
          id
          echo "shared directory:"
          ls -ld /shared
          printf 'writer-uid-10001\n' > /shared/message.txt
          echo "file created:"
          ls -l /shared/message.txt
          sleep 36000
      volumeMounts:
        - name: shared
          mountPath: /shared
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
    - name: reader
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          echo "reader identity:"
          id
          i=0
          until [ -f /shared/message.txt ]; do
            i=$((i + 1))
            if [ "$i" -ge 30 ]; then
              echo "writer file not found" >&2
              exit 1
            fi
            sleep 2
          done
          echo "file permissions:"
          ls -l /shared/message.txt
          cat /shared/message.txt
          printf 'reader-uid-10002\n' >> /shared/message.txt
          echo "reader appended successfully"
          sleep 36000
      volumeMounts:
        - name: shared
          mountPath: /shared
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        runAsNonRoot: true
        runAsUser: 10002
        runAsGroup: 10002
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
  volumes:
    - name: shared
      emptyDir:
        sizeLimit: 16Mi
```

Key observations:

- **Each container sets its own UID/GID** at the container level, independent of any numeric `USER` in the image.
- **`fsGroup: 2000` is at the Pod level**, adding the volume group without forcing both containers to share the same UID.
- `emptyDir` persists only for the Pod's lifetime and generally supports group permission handling; file group inheritance also depends on the filesystem/directory mode.
- `umask 0002` ensures files created by `writer` have group-write permission. Real apps using a different umask must be checked rather than assumed.
- The image root filesystem is read-only, while `/shared` is writable. Valid writes therefore succeed in `/shared` without root.
- Containers are constrained with `allowPrivilegeEscalation: false`, `capabilities.drop: ALL`, seccomp, and non-root, with no `hostPath`, `privileged`, or bearer token.
- `activeDeadlineSeconds: 600` caps Pod lifetime, so **inspection steps must run while the Pod is Running**. If the deadline expires, delete and recreate the Pod **only inside the lab namespace** to retry.

### 10.4. Apply and Verify the Pod

```bash
kubectl --context LAB_CONTEXT apply -f nonroot-uid-gid-lab.yaml
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  get pod shared-group-demo -o wide
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  wait --for=condition=Ready pod/shared-group-demo --timeout=120s
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  logs pod/shared-group-demo -c writer --tail=40
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  logs pod/shared-group-demo -c reader --tail=40
```

Expected output:

```text
writer identity:
uid=10001 gid=10001 groups=10001,2000
...
reader identity:
uid=10002 gid=10002 groups=10002,2000
...
reader appended successfully
```

Actual `id` output may vary in how group names and order are displayed, and an image may contribute additional groups from `/etc/group` under `Merge` behavior. What matters is that **primary UID/GID are right, supplemental group 2000 is present, and file operations succeed**.

If the Pod is Running but `reader` has not appended yet, re-check logs shortly; Pod `Ready` without a custom readiness probe only means the containers are running, not that file exchange has completed.

### 10.5. Verify from Inside Each Container

```bash
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  exec pod/shared-group-demo -c writer -- id
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  exec pod/shared-group-demo -c reader -- id
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  exec pod/shared-group-demo -c writer -- ls -ld /shared
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  exec pod/shared-group-demo -c writer -- ls -l /shared/message.txt
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  exec pod/shared-group-demo -c reader -- cat /shared/message.txt
```

Content after `reader` completes should be:

```text
writer-uid-10001
reader-uid-10002
```

When verifying, distinguish:

1. File is **owned by UID 10001** (`writer`).
2. File has group owner **2000** if volume group inheritance worked as expected.
3. File has **group-write** (e.g., `-rw-rw-r--`).
4. The `reader` process holds **supplemental group 2000**.

`reader` neither needs UID 10001 nor needs to run as root to append to the file; proper group permissions suffice.

### 10.6. Negative Test: Read-Only Root Filesystem

In the lab namespace and `writer` container:

```bash
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  exec pod/shared-group-demo -c writer -- \
  sh -c 'touch /should-not-be-created'
```

Expect a non-zero exit code with an error like `Read-only file system` or `Permission denied`. Do not append `|| true` to mask the exit code; the failure here **is evidence that writes outside allowed volumes are blocked**.

Next, test writing inside the writable volume:

```bash
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  exec pod/shared-group-demo -c writer -- \
  sh -c 'echo writable-volume-ok > /shared/work-test.txt'
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  exec pod/shared-group-demo -c reader -- \
  cat /shared/work-test.txt
```

Note that the `writer` command creating `work-test.txt` inherits **the umask of the new shell spawned by `kubectl exec`**, not necessarily the `umask 0002` set by the main process. `reader` only needs read permission for this test; to test group-write on newly created files via `exec`, set `umask 0002` explicitly inside the exec command.

### 10.7. What to Check If `reader` Gets Permission Denied

Gather evidence instead of elevating privileges:

```bash
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  describe pod shared-group-demo
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  exec pod/shared-group-demo -c reader -- id
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  exec pod/shared-group-demo -c reader -- ls -ld /shared
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  exec pod/shared-group-demo -c reader -- ls -l /shared/message.txt
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  get events --sort-by=.metadata.creationTimestamp
```

Cross-check:

- Is group 2000 present in `reader`'s `id` output?
- Does `/shared` have group 2000 and traverse/execute permissions?
- Does the file have group owner 2000 and group read/write?
- Did `writer` set `umask 0002` before creating the file?
- Is Security Admission or a custom SELinux/driver policy blocking access?

**Never switch to `runAsUser: 0`, `privileged: true`, or `chmod -R 777 /shared` just to make a test PASS.** If the runtime/volume does not support the expected permissions, document the environment condition and resolve it at the platform level.

### 10.8. Cleanup

If deleting the Pod first:

```bash
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  delete pod shared-group-demo --wait=true
kubectl --context LAB_CONTEXT -n workload-identity-lab get pods
```

Only if the Namespace was **created by you exclusively and holds no other user's resources**, delete the namespace:

```bash
kubectl --context LAB_CONTEXT get namespace workload-identity-lab
kubectl --context LAB_CONTEXT -n workload-identity-lab get pods
kubectl --context LAB_CONTEXT delete namespace workload-identity-lab --wait=false
kubectl --context LAB_CONTEXT \
  wait --for=delete namespace/workload-identity-lab --timeout=180s
```

`emptyDir` is cleaned up with the Pod, and no PVC/PV exists in this lab. On a shared namespace, **never delete the Namespace**; delete only the specific lab Pod after verifying ownership. This lab never requires modifying RBAC, CNI, CSI, or cluster-wide Pod Security configurations.

## 11. Runbook: Non-Root Application Fails to Start or Cannot Write

### 11.1. Symptom Triage Table

| Symptom | Cause Category | Evidence / Action |
| --- | --- | --- |
| `CreateContainerConfigError` because image `USER` is root | `runAsNonRoot: true` rejects UID 0 | Read Pod Events; fix image `USER` or set valid non-zero `runAsUser` |
| `non-numeric user` with `runAsNonRoot` | Kubelet cannot verify UID from image username | Specify numeric UID or rebuild image with numeric `USER` |
| `id -u` non-zero yet `id -g` is 0 | Primary GID inherited from image/runtime | Set appropriate `runAsGroup` and verify file permissions |
| `Permission denied` opening `/app/cache` | File/dir owner or mode blocks new UID | Fix Dockerfile ownership or mount narrow writable volume |
| `Read-only file system` on `/tmp` | Read-only root filesystem | Consider mounting bounded `emptyDir` at the writable path |
| `Permission denied` on PVC | `fsGroup`/`fsGroupPolicy`/ACLs/NFS root-squash or stale file owners | Inspect PV/CSI driver/permissions; never `chmod 777` production |
| Writer creates file, reader cannot append | Umask, group inheritance, missing group-write | Check `id`, `ls -l`, directory setgid, and file mode |
| Pod runs on one node yet fails on another | Differing CSI/runtime/SELinux/node features | Pod Events, CSINode/driver/node policies, compare nodes |
| Pod rejected by PSA | `securityContext` violates Restricted | Read admission error, fix YAML without weakening Namespace policy |
| Container runs yet HTTP bind port 80 fails | Privileged port restriction/capabilities or bind settings | Use app port 8080 + Service mapping; check capability if genuinely needed |
| `whoami` reports unknown user | Numeric UID lacks `/etc/passwd` entry | Verify UID with `id -u`; add user database entry in image if app needs name |
| App needs to write logs to `/var/log` yet rootfs is read-only | Log path is locked | Log to stdout/stderr or a dedicated volume, not a globally RW rootfs |
| `fsGroupChangePolicy` appears ignored | Volume type or CSI delegation bypasses policy | Check `CSIDriver` `fsGroupPolicy`, volume type, and docs |
| Pod still reads Secret despite non-root | Mounted file allows read and RBAC/volume policies are separate | Minimize Secret mounts/exposure; non-root alone does not block credentials |
| Non-root Pod still calls Kubernetes API unexpectedly | Projected token and RBAC permissions still exist | Check `automountServiceAccountToken`, SA/RBAC, audit logs |

### 11.2. Read-Only Evidence Collection Commands

Replace placeholders and stay within authorized scope:

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pod LAB_POD -o yaml
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe pod LAB_POD
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get events \
  --sort-by=.metadata.creationTimestamp
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE logs pod/LAB_POD \
  -c LAB_CONTAINER --tail=100
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE exec pod/LAB_POD \
  -c LAB_CONTAINER -- id
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE exec pod/LAB_POD \
  -c LAB_CONTAINER -- ls -ld /work
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE exec pod/LAB_POD \
  -c LAB_CONTAINER -- ls -l /work
```

`kubectl exec` works only when the container is running and the image includes those commands. If the container fails to start, rely on **Events, last termination state, and image metadata/build definitions**; `exec` cannot debug a container that never started.

Distroless images may lack `sh`, `id`, or `ls`. Do not install shells into production images just for debugging; use platform-approved observability or ephemeral debugging workflows without accessing sensitive data.

### 11.3. Troubleshooting Sequence

1. **Verify actual Pod and container configuration:** Pod-level `securityContext`, container-level `securityContext`, image `USER`, and any admission defaults/mutations.
2. **Read the initial error:** did it come from admission, kubelet/CRI, or the app? Never treat every `Permission denied` as an RBAC issue.
3. **Check process identity:** `id -u`, `id -g`, `id -G` if the container is running.
4. **Inspect the exact path:** root filesystem, `emptyDir`, PVC, Secret/ConfigMap, `subPath`, `readOnly` mounts, file owner/mode/ACLs.
5. **Check volume implementation:** does `fsGroup` apply to this volume type? Does CSI/NFS support group/permission updates?
6. **Fix at the desired-state source:** Dockerfile/image build, Deployment/StatefulSet Pod template, PVC filesystem policy, or platform storage—not manual hacks on the container runtime.
7. **Test in staging:** verify positive read/write and negative write tests outside permitted directories without exposing credentials.
8. **Monitor rollout:** Pod Ready, volume mount latency, permission errors, application errors, and security admission events.

## 12. Common Anti-Patterns and Proper Alternatives

### 12.1. "Just set `runAsNonRoot: true`"

Insufficient. You must know the image's actual UID, primary GID, and required writable paths. **Pair explicit `runAsUser`/`runAsGroup` where appropriate**, build non-root images, and verify under the real runtime.

### 12.2. "Non-root guarantees no access to other data"

False. A process may belong to a group with read access, read mounted Secrets, or call the API with a ServiceAccount token. **UID/GID, group membership, mounts, RBAC, and network controls** must all be reviewed.

### 12.3. "Setting `fsGroup` makes the entire image writable"

False. `fsGroup` governs group membership and permissions for **supported volumes**, not recursive chowning of the image rootfs.

### 12.4. "Two containers in the same Pod share the same UID by default"

False. Containers can set distinct `runAsUser`/`runAsGroup` values. Sharing a Pod neither forces matching UIDs nor grants mutual file write access; appropriate volumes and permissions are required.

### 12.5. "Different GIDs cannot share files"

Not necessarily. If both processes belong to a shared **supplemental group** and files/directories allow group read/write, they can share via group permissions. That is a core use case of `fsGroup`.

### 12.6. "Just use `chmod 777` for convenience"

Unsafe. It grants broad permissions to every user with access to the mount/namespace and may violate security policies. Prefer proper owner/group, umask, setgid/ACLs, and narrowly scoped volumes; migrate legacy datasets under a backed-up plan.

### 12.7. "A root `initContainer` running `chown -R` is always standard practice"

Not safely by default. It can be blocked by PSA Restricted, add severe startup delays on large PVs, and unintentionally alter data ownership. **Prefer proper image builds, `fsGroup`/CSI policies, and platform-prepared storage ownership.** If ownership migration is genuinely needed, run it as a scoped, backed-up, approved maintenance task.

### 12.8. "`readOnlyRootFilesystem` means the Pod has nowhere to write"

False. Separate writable volumes can still provide `/work`, `/tmp`, or cache paths by design. Do not disable read-only rootfs simply because an app needs temporary files.

### 12.9. "Group-write permissions let you write to read-only Secrets"

False. Read-only mounts remain unwritable; kubelet-managed Secret/ConfigMap/projected files are not for arbitrary runtime writes.

### 12.10. "`supplementalGroupsPolicy: Strict` works on every cluster"

False. You must verify Kubernetes API version, feature state, and node/runtime support. Never push an unsupported field to production and blame the app when the Pod fails.

### 12.11. "When hitting a filesystem error, switch to `privileged` or `hostPath`"

This fixes the wrong layer and dramatically increases risk. First distinguish runtime identity, ownership, volume support, mount modes, and SELinux/ACLs.

### 12.12. "Non-root replaces NetworkPolicy, RBAC, and TLS"

False. Non-root only limits Linux process identity. It does not filter Pod-to-Pod TCP flows, authorize API users, encrypt Secrets, or provide audit trails.

## 13. Advanced Design Scenarios

### A. Java Service Needs to Write Heap Dumps to `/tmp`

With `readOnlyRootFilesystem: true`, the image's default `/tmp` may be read-only. Use a **bounded scratch volume with `sizeLimit` and proper permissions**, rather than disabling protection on the entire root filesystem:

```yaml
volumeMounts:
  - name: tmp
    mountPath: /tmp
volumes:
  - name: tmp
    emptyDir:
      sizeLimit: 128Mi
```

**Caution:** heap dumps can contain sensitive data and often exceed 128Mi. Plan capacity, encryption, retention, and secure export paths carefully; this snippet only illustrates the mount mechanism. `emptyDir.medium: Memory` consumes RAM and can contribute to OOMKills rather than providing free unlimited space.

### B. Two Containers in the Same Pod Need to Write a Shared Workspace with Different UIDs

Use `fsGroup` and group-write modes on a supported volume; the writer sets an appropriate umask, and the shared directory has the target group owner and setgid when needed. **Never force both containers to run as UID 0** solely to share a volume.

### C. NFS PVC Already Contains Root-Owned Files

Do not expect `fsGroup` to recursively chown all existing data; NFS servers often enforce root-squash and custom ACLs. Inspect backend ownership/permissions, CSI `fsGroupPolicy`, and migration plans. A storage administrator may need to adjust server-side permissions or provision a proper shared GID through an approved process.

### D. Non-Root Image Attempts to Bind Port 80

On Linux, binding ports below 1024 has traditionally been privileged; some environments/container runtimes configure `net.ipv4.ip_unprivileged_port_start` differently. **Never assume port 80 always fails or always succeeds.** For HTTP apps, listening on port 8080 and exposing port 80 via a Service is simpler and cleaner:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: apps
spec:
  selector:
    app: web
  ports:
    - port: 80
      targetPort: 8080
      protocol: TCP
```

This illustrative Service manifest neither creates Pods nor requires Linux capabilities for clients to reach Service port 80.

### E. Image User Lacks an `/etc/passwd` Entry

`id -u` can return 10001 normally, yet frameworks looking up home directories or usernames may fail. Build the image with an appropriate user database entry and home directory rather than reverting to root at runtime just so `whoami` prints a name.

### F. StatefulSet Where Each Pod Uses Its Own PVC

The app's fixed `runAsUser` must align with each PVC's owner/group. When migrating a StatefulSet to non-root, account for existing data, replica ordinals, CSI `fsGroup` support, mount latency, and backups. **Never bulk-delete PVCs or force-remount in production** to fix permissions.

### G. Image Revision Updates Change `USER`

During a Deployment rollout, old Pods may run as UID 10001 while new Pods run as UID 10002; if both write to a shared RWX volume, ownership/file mode mismatches can cause sporadic traffic-dependent errors. Document the **image UID/GID contract** alongside storage/shared groups and test before rolling out.

### H. Using `supplementalGroupsPolicy: Strict` Across Heterogeneous Nodes

Before enabling, verify that every node expected to schedule the Pod supports the feature; check node feature advertisements and Pod status where exposed by the API/runtime. Pods scheduled onto unsupported nodes may fail depending on version. Roll out via canary/node pools rather than enabling globally just because the API server accepts the YAML.

## 14. Self-Check Questions and Summary

1. **Does `runAsNonRoot: true` automatically set UID=10001?** No. It requires not running as UID 0; the UID comes from `runAsUser` or the image/runtime.
2. **Does `runAsUser: 10001` automatically change `/app`'s owner to 10001?** No; file ownership must be prepared separately.
3. **What is the difference between UID and username?** UID is the numeric identity the kernel checks for permissions; username is a name mapping that may be absent in an image.
4. **What does `runAsGroup` set?** The process's numeric **primary GID**.
5. **Does `fsGroup` change the process UID?** No; it manages supplemental group membership and group permissions on supported volumes.
6. **What is `supplementalGroups` used for?** Explicitly adding supplemental group IDs to processes.
7. **Why might `id -g` still be 0 when `runAsUser` is non-root?** The primary GID may come from the image/runtime if `runAsGroup` is not set.
8. **What error can `runAsNonRoot` trigger with a string `USER appuser` image?** Kubelet cannot verify a numeric non-root UID and rejects container creation.
9. **How can two containers with different UIDs share a file?** By sharing a supplemental group and having appropriate group permissions on the file and directory.
10. **Does `fsGroup: 2000` guarantee every volume is writable?** No; volume support, filesystem/driver, permissions, `readOnly`, and security policies still apply.
11. **What does `umask 0002` do?** Typically creates files with group-write permission under standard modes, useful for shared volumes.
12. **What can `umask 0077` cause?** Newly created files may deny group read/write even when processes share `fsGroup`.
13. **Does `fsGroupChangePolicy: OnRootMismatch` guarantee all child files are chowned?** No; it can skip recursive updates when the root directory already matches.
14. **Is `fsGroupChangePolicy` a universal mechanism for `emptyDir`/Secret/ConfigMap?** No; it does not apply to those ephemeral volumes under kubelet's documented behavior.
15. **What does `CSIDriver.fsGroupPolicy: None` indicate?** Kubelet will not modify ownership/permissions based on `fsGroup` via that CSI policy mechanism.
16. **With NFS root-squash, what should you do instead of `chown -R` from a Pod?** Inspect server permissions/ACLs and configure them per platform storage policy.
17. **Does `readOnlyRootFilesystem: true` forbid writing to a writable `emptyDir`?** No; separate volumes remain writable when permissions allow.
18. **Why shouldn't an app `chmod`/`chown` a projected Secret volume?** They are managed by kubelet and typically read-only, not runtime application storage.
19. **Does `allowPrivilegeEscalation: false` replace `runAsNonRoot`?** No; they address different security layers.
20. **Why is `capabilities.drop: ["ALL"]` useful?** It removes Linux capabilities that could be abused if the process is compromised.
21. **How does PSA Restricted relate to non-root?** It restricts dangerous Pod configurations and enforces non-root, capability, and seccomp requirements.
22. **Can RBAC directly fix a file `Permission denied` error inside a volume?** No; that is normally a Linux/filesystem or driver/mount permission issue, not Kubernetes API authorization.
23. **Does non-root prevent reading a mounted ServiceAccount token?** Not automatically; the token file remains readable according to mount permissions.
24. **In the lab, why can `reader` (UID 10002) append to a file owned by `writer` (UID 10001)?** Because of supplemental group 2000, matching group owner/mode, and proper umask.
25. **What does the negative test `touch /should-not-be-created` demonstrate?** That read-only rootfs/permissions block writes outside `/shared`, while `/shared` remains writable.
26. **Is `supplementalGroupsPolicy: Strict` supported on every node?** Never assume so; verify feature and node version support.
27. **Should `privileged: true` be used to resolve missing directory write permissions?** No; it expands privileges and hides the real cause.
28. **If `whoami` fails while `id -u` is 10001, is the container running as root?** No; a missing username mapping does not alter the numeric UID.
29. **How can changing `runAsUser` in a rollout affect shared volumes?** Existing file ownership/groups and modes may become incompatible.
30. **What should a complete non-root verification check?** Actual UID/GID/groups, file/volume permissions, mount modes, `securityContext`, Pod admission, app health, and positive/negative checks.

### Pre-Merge Checklist for Non-Root Configurations

| Check Item | Confirmation Needed |
| --- | --- |
| **Image identity** | Numeric Dockerfile `USER` or valid numeric `runAsUser`; image does not require runtime root |
| **Primary group** | `runAsGroup` explicitly specified, avoiding accidental GID 0 |
| **Additional groups** | `fsGroup`/`supplementalGroups` grant only needed groups; Merge/Strict verified if supported |
| **Image files** | Binaries, configs, and app directories have read/execute access for the new UID/GID |
| **Writable paths** | Only required volumes/paths are writable; root filesystem is read-only where compatible |
| **Shared files** | Group owner, setgid/ACLs, umask, group-write bits, and ownership verified |
| **PVC/storage** | CSI `fsGroupPolicy`, NFS/ACLs, existing data ownership, and mount latency evaluated |
| **Secrets/config** | Read-only mounts, minimal `defaultMode`, token unmounted unless required |
| **Kernel privileges** | `allowPrivilegeEscalation: false`, dropped capabilities, `RuntimeDefault` seccomp |
| **Pod admission** | Restricted policy matches scope with no `privileged` or `hostPath` |
| **Operations** | Runbook, positive/negative tests, and rollback plan documented |
| **Network/API** | NetworkPolicy, RBAC, ServiceAccount tokens, and app auth managed independently |

### Key Takeaways

- **UID and primary GID are the numeric identity of a process**, while supplemental groups add group-based access; string usernames in an image do not replace numeric IDs.
- **`runAsNonRoot` enforces not running as UID 0**, while `runAsUser` selects the UID and `runAsGroup` selects the primary GID.
- **`fsGroup` manages group access on supported volumes**, without chowning the image rootfs or making every mount writable.
- **Umask, file group ownership, directory execute/setgid bits, and CSI/NFS/ACLs** commonly explain `Permission denied` errors across containers with different UIDs.
- **`readOnlyRootFilesystem` still permits separate writable volumes**; provision dedicated write paths instead of opening the entire image rootfs.
- **Non-root is one defense-in-depth layer** alongside capabilities, privilege escalation controls, seccomp, PSA, RBAC, NetworkPolicy, and Secret hygiene.
- **Never reflexively fix mount errors with root, `privileged`, or `chmod 777`**; diagnose identity → filesystem → driver/admission first.
- **Keep the lab scoped to a dedicated namespace, two containers with distinct UIDs, and a small `emptyDir`**; do not alter cluster-wide resources, nodes, or storage.

When deploying secure Kubernetes workloads, the question is not just **"is the container running as root?"**, but **"which UID/GID/groups does the process hold, which exact paths can it read or write, and what privilege escalation or API access paths remain?"** Answering all three lets you migrate applications to non-root reliably, govern volume data, and minimize blast radius during incidents.
