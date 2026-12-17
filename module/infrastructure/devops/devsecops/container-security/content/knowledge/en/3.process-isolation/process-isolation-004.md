# User Namespaces and UID/GID Mapping

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — Container security across the lifecycle from image design, build, vulnerability scanning, and SBOM, to registry protection, restricting Linux privileges, secrets management, Kubernetes policies, runtime monitoring, and incident response.  
> **Chapter:** Process Isolation.  
> **Focus:** The Linux user namespace mechanism, UID/GID mapping across identity spaces, the limits of "root inside a container," and how to apply them when deploying least-privilege containers.

## 1. The Problem: Both Have UID 0, But Do They Have the Same Root Privileges?

Suppose you run an application inside a container and execute:

```bash
id
```

The output shows `uid=0(root) gid=0(root)`. That means the process is considered root **within its own identity context**, yet it is **insufficient** to conclude that it holds UID 0 or full privileges on the host operating system.

In a configuration with a **user namespace**, UID 0 inside can be mapped to an unprivileged UID in the parent namespace, such as UID 100000. A process can look like root to programs inside the container, while the kernel checks access to host resources against the corresponding outside UID and other applicable rules.

Conversely, a container running as UID 1000 **without** a user namespace normally also has UID 1000 in the host's identity space. These are two distinct controls:

- **Running non-root:** choosing a non-root UID/GID as the container process identity.
- **Using a user namespace:** creating a boundary between inside and outside identities via UID/GID mapping, potentially allowing UID 0 inside to correspond to a non-root UID in the parent namespace.

To protect DevSecOps workloads, you must understand both mechanisms; you cannot look only at the output of `id` and conclude whether a container is safely isolated.

### Learning Objectives

After this lesson, you will be able to:

1. Explain what a user namespace is and how it differs from PID, mount, and network namespaces.
2. Read and compute mappings in `/proc/<pid>/uid_map` and `gid_map`.
3. Distinguish real, effective, and namespace-visible UID/GID identities from filesystem permissions.
4. Explain why UID 0 inside a user namespace does not automatically become root in the host's initial user namespace.
5. Identify the roles of `/etc/subuid`, `/etc/subgid`, `newuidmap`, `newgidmap`, and `setgroups`.
6. Compare running non-root, user namespace remapping, rootless container engines, and Pod user namespace configurations.
7. Predict file/volume permission errors caused by UID/GID mapping and choose safe resolutions.
8. Observe user namespaces in a test environment without expanding host access privileges.

## 2. UID, GID, and Process Privileges in Linux

Before discussing user namespaces, you need to understand the numbers the kernel uses for access control.

- **UID (User ID):** user identifier; UID 0 is typically the root identity within a user namespace.
- **GID (Group ID):** group identifier; many permission checks rely on owner, group, and supplementary groups.
- **Real UID/GID:** typically represents the underlying user/group identity of the process.
- **Effective UID/GID:** participates in most permission checks and contextual privilege decisions.
- **Saved set-user-ID/set-group-ID:** supports legitimate identity-switching mechanisms.
- **Filesystem UID/GID (fsuid/fsgid):** values Linux uses for many filesystem permission checks; usually match effective UID/GID, though this should not be assumed for every program.
- **Supplementary groups:** list of additional groups that can grant read/write access to certain files or directories.

The `id` command reports the identity and groups visible to the process in its current context. To view additional credential state of a process on Linux, observe:

```bash
id
grep -E '^(Uid|Gid|Groups|Cap)' /proc/self/status
```

The four numeric columns on the `Uid:` and `Gid:` lines in `/proc/self/status` represent real, effective, saved set, and filesystem IDs respectively. The displayed values reflect the active identity namespace.

### 2.1. Permission Checks Do Not Rely on UID Alone

Linux typically combines:

| Component | Meaning when evaluating permissions |
|---|---|
| UID/GID and supplementary groups | Ownership of files and directories, process identity |
| Permission bits/ACLs | Allow read, write, execute for owner, group, and others |
| Linux capabilities | Divide parts of traditional root power into discrete privileges |
| User namespace | Defines the scope where credentials/capabilities apply and how IDs map |
| Mounts and filesystems | Govern paths, mount options, and actual data access rights |
| SELinux/AppArmor | Enforce additional mandatory access controls when enabled and configured |
| Seccomp | Restricts system calls a process can invoke |
| Kernel/runtime/host policy | Affects permitted operations and isolation strength |

Therefore, **UID 0 is not an "all-access pass" in every scenario**. Specifically, capabilities belonging to a child user namespace may not hold against resources managed by the host's initial user namespace.

## 3. What Is a User Namespace?

A **Linux user namespace** is a kernel mechanism allowing a group of processes to have their own view of **UIDs, GIDs, and scoped privileges/capabilities**. The kernel maintains the mapping relationship between IDs in the child namespace and the parent namespace.

In a simplified view:

```mermaid
flowchart TB
    subgraph CHILD["Container user namespace"]
        U0["UID 0: root (inside)"]
        U1["UID 1000: app (inside)"]
    end
    subgraph PARENT["Node parent user namespace"]
        H0["UID 0: host root"]
        H100["UID 100000: unprivileged account"]
        H101["UID 101000: unprivileged account"]
    end
    U0 -->|"uid_map"| H100
    U1 -->|"uid_map"| H101
    H0 -. "Not mapped from UID 0 in this example" .-> CHILD
```

In this diagram, the process sees UID 0 inside, yet the corresponding UID in the parent namespace is 100000, **not host UID 0**.

User namespaces are typically created via mechanisms such as `clone`, `clone3`, or `unshare` with options related to `CLONE_NEWUSER`. Container engines/runtimes perform the required setup according to their design. Learners do not need to write a new runtime to leverage this mechanism.

### 3.1. How Do User Namespaces Differ from Other Namespaces?

| Mechanism | What does it separate? | Creates a separate kernel? |
|---|---|---|
| User namespace | View of UID/GID, effective scope of capabilities | No |
| PID namespace | View of PIDs and process tree | No |
| Mount namespace | View of mount tree and mount paths | No |
| Network namespace | Interfaces, routes, and various network states | No |
| IPC namespace | Certain IPC mechanisms such as System V IPC / POSIX message queues | No |
| UTS namespace | Hostname and certain UTS attributes | No |
| cgroups (not an identity namespace) | Monitoring/limiting process resource consumption | No |

**Different namespaces do not automatically block all interactions.** For example, a dedicated user namespace does not replace NetworkPolicy, mount restrictions, data authorization, or kernel patching. User namespaces and PID namespaces solve two independent sets of problems.

### 3.2. Namespaces Can Be Nested

A user namespace can be a **child of another user namespace**. With nested mappings, the "outside ID" column in `uid_map` represents the ID in the **direct parent user namespace**, not necessarily the UID in the host's initial namespace.

Example:

- Namespace A is a child of the initial namespace.
- Namespace B is a child of A.
- UID 0 in B maps to UID 2000 in A.
- UID 2000 in A maps to UID 102000 in the initial namespace.

Then UID 0 in B corresponds to UID 102000 in the initial namespace; you must **compose both mappings** to derive the final ID.

Do not blindly assume "the second column is the host UID" before determining the namespace's position in the parent–child tree.

## 4. Reading `uid_map` and `gid_map`

Linux provides two important virtual files per process:

- `/proc/<pid>/uid_map`: the UID mapping table of the **user namespace containing the process**.
- `/proc/<pid>/gid_map`: the corresponding GID mapping table.

Each line contains three integers:

```text
ID_inside  ID_in_parent_namespace  Range_length
```

Simple example:

```text
0 100000 65536
```

How to read it: a contiguous range of **65536 UIDs**, starting from UID 0 in the current namespace, corresponds to a range starting from UID 100000 in the parent namespace.

### 4.1. Formula for Mapping a Range

For a line `inside_start outside_start length`, if:

\[
inside\_start \leq uid < inside\_start + length
\]

then:

\[
uid_{\text{parent}}=outside\_start+(uid_{\text{inside}}-inside\_start)
\]

The same applies to GIDs. This is a **one-to-one mapping over the declared range**, not arbitrary addition outside the range.

### 4.2. Complete Calculation Example

Suppose:

```text
/proc/self/uid_map:
         0     100000      65536

/proc/self/gid_map:
         0     200000      65536
```

And the parent namespace is the host's initial user namespace. We compute:

| UID/GID in container | Corresponding UID on host | Corresponding GID on host |
|---:|---:|---:|
| 0 | 100000 | 200000 |
| 1 | 100001 | 200001 |
| 1000 | 101000 | 201000 |
| 65535 | 165535 | 265535 |
| 65536 | Unmapped | Unmapped |

The end of the range is **65535**, because it starts at 0 and has 65536 elements. UID 65536 is outside this range.

If you inspect an owner whose UID/GID has no mapping into the observed namespace, the kernel may display an **overflow** value (commonly 65534 depending on system configuration) instead of the original ID. Do not conclude that the file actually belongs to UID 65534 on the host merely because it displays that way inside the namespace.

### 4.3. Mappings Do Not Have to Start at 0

A user namespace can have multiple valid ranges. Hypothetical example:

```text
0       100000   1
1000    200000   100
```

- UID 0 in the namespace → UID 100000 in parent.
- UID 1000 → UID 200000.
- UID 1050 → UID 200050.
- UID 1 or UID 500 falls outside both ranges.

In practice, the kernel enforces rules on line count, ranges, non-overlap, and permission to write mappings. A runtime must generate valid mappings accepted by the running kernel and cannot arbitrarily map the same ID across multiple ranges.

### 4.4. UID and GID Are Two Independent Maps

Do not infer GID from UID. The two maps can differ in ranges and offsets.

For example, a process can have `uid=1000 gid=1000` inside while mapping to UID 101000 and GID 201000 in the parent namespace. **Filesystem permission checks** also involve owner, group, ACLs, supplementary groups, and other conditions.

## 5. Who Is Permitted to Configure UID/GID Mappings?

A common question is: "If any process could declare UID 0 → host UID 0, wouldn't this mechanism be pointless?"

The answer is that **the kernel does not allow unprivileged processes to arbitrarily assign any UID/GID**. Creating/modifying mappings is subject to privilege checks and namespace relationship rules; without the required privileges, mapping is generally restricted to the identity the process is already permitted to use.

### 5.1. Mapping Files Are Kernel Interfaces, Not Arbitrary Config Files

Runtimes or management tools may write to:

```text
/proc/<pid>/uid_map
/proc/<pid>/gid_map
/proc/<pid>/setgroups
```

The kernel validates preconditions before accepting writes. User namespaces also enforce rules such as **not allowing an already-established mapping to be overwritten repeatedly** for the same namespace arbitrarily.

Do not manually edit `uid_map`/`gid_map` on production processes. The goal of the later labs is to **read** mappings created by the kernel/runtime to understand the permission model.

### 5.2. Role of `/etc/subuid` and `/etc/subgid`

Linux provides a **subordinate UID/GID** mechanism: administrators can allocate secondary ID ranges to a user account, typically declared in:

```text
/etc/subuid
/etc/subgid
```

**Illustrative data example** (do not modify your system):

```text
# Typical format: user:start:count
devuser:100000:65536
```

In this example, the account `devuser` is allocated a range of 65536 subordinate IDs starting at 100000. A similar entry may exist in `/etc/subgid` for groups. Ranges are managed so they do not accidentally overlap across principals per system policy.

**Key point:** having an entry in `/etc/subuid` does not make `devuser` the owner of every file with UID 100000 on the host. It is configuration supporting tools that establish controlled mappings; actual access rights are still governed by the kernel, filesystem, namespaces, and other mechanisms.

### 5.3. Why Do `newuidmap` and `newgidmap` Exist?

Tools like `newuidmap` and `newgidmap` assist in setting up multi-ID mappings for a new process/user namespace according to validly configured subordinate ranges. They must comply with access permissions, kernel rules, and ID allocation policies.

An unprivileged process can normally establish **a single mapping** from its own current UID to one UID in a child namespace under specific conditions; to use a range of subordinate IDs, the environment generally requires a helper or supported mapping mechanism.

**Do not install or enable setuid helpers solely to bypass machine security policies.** In organizational environments, administrators should manage subordinate IDs, helper tools, and user namespace creation policies.

## 6. Why Does GID Mapping Involve `setgroups`?

GID protection must account for **supplementary groups**. On Linux, the ability to alter the group list can affect filesystem access control: in certain situations, a program could drop or alter group memberships to influence how the kernel evaluates owner/group/other permissions.

Therefore, for certain cases of writing `gid_map` from a context without full privileges in the parent user namespace, the kernel requires disabling `setgroups()` inside the namespace before accepting the mapping.

Example interface you may observe:

```text
/proc/<pid>/setgroups:
deny
```

Basic meaning:

- `allow`: the kernel permits `setgroups` operations subject to appropriate privileges.
- `deny`: modifying supplementary groups via `setgroups` is forbidden inside the namespace under those conditions.
- In common unprivileged mapping flows, tools may need to write `deny` **before** setting `gid_map`.

**Do not assume every container has `setgroups: deny`**; the state depends on how the namespace was created and configured. When debugging GID mapping errors, inspect kernel rules and the active runtime/helper rather than assuming UID and GID permissions behave identically.

### 6.1. Why Can GID Cause Errors Even When UID Matches?

A directory might have:

```text
drwxrwx--- owner:sharedgroup /data/reports
```

If the process is not the owner, write access may depend on the **group**. If the GID of `sharedgroup` is unmapped, supplementary groups were not granted, or the visible GID differs from expectations, the application can receive `Permission denied` even when the internal UID looks right.

When troubleshooting, inspect **all** of `uid_map`, `gid_map`, `id -G`, owner/group, ACLs, and mount options.

## 7. Three Common Identity Models When Running Containers

The three scenarios below are all sometimes loosely called "running non-root." They differ in their boundaries.

### 7.1. Model A — Running a Non-Root UID Without a Separate User Namespace

For example, an application runs as UID 1000 inside the container; mappings do not meaningfully separate it from the host.

- Benefit: the process does not hold UID 0, reducing many default privileges.
- Limitation: when UID 1000 in the container shares the same identifier on the host, volumes/mounts must be protected carefully; there is no extra UID-remapping layer.
- Filesystem and user permissions remain subject to host controls, capabilities, and mount options.

Running non-root is an important hardening step, **but does not imply user namespaces are enabled**.

### 7.2. Model B — Container with User Namespace Remapping

A runtime creates a child namespace and maps internal UIDs/GIDs to unprivileged IDs outside.

- Internal UID 0 → e.g., host UID 100000.
- Internal UID 1000 → e.g., host UID 101000.
- The mapped IDs are not host root.
- Root inside the container can manage certain tasks within its permitted namespace scope, but does not automatically hold root privileges in the initial namespace.

This model **reduces privilege scope when bugs occur in the app/container**, though it does not prevent all kernel, runtime, mount, or credential-theft vulnerabilities.

### 7.3. Model C — Rootless Container Engine

**Rootless mode** in certain container engines lets both the daemon/runtime and containers operate primarily under an unprivileged user identity, typically combining user namespaces and supporting mechanisms.

Unlike merely **remapping container UIDs** while the daemon still runs as root, rootless aims to reduce privileges of the **management components** as well.

Comparison table:

| Attribute | Non-root app | Userns remap | Rootless engine |
|---|---|---|---|
| App runs as non-0 UID inside? | Yes | Maybe or maybe not | Maybe or maybe not |
| Can map internal UID 0 to non-root UID outside? | Not inherently | Yes | Usually yes |
| Is the container management daemon necessarily host root? | Not determined by this setting | Depends on engine; traditional Docker `userns-remap` still has a root daemon | Rootless engine aims to avoid a root daemon |
| Reduces host access of internal root? | Yes, by avoiding UID 0 | Yes, via mapping and policy | Yes, via mapping and a less-privileged daemon |
| Replaces seccomp, MAC, network policy, kernel patches? | No | No | No |

**Do not guess a product's configuration solely from an option name.** Container engines, versions, network/storage drivers, and host platforms have distinct support requirements.

## 8. Visual Example: Root Inside vs. UID Outside

Suppose a runtime creates these mappings:

```text
uid_map: 0 100000 65536
gid_map: 0 200000 65536
```

An application runs:

```bash
id -u
id -g
```

and receives:

```text
0
0
```

In the current namespace, the app is UID 0 / GID 0. Yet in the **parent namespace**, the kernel maps its identity to UID 100000 / GID 200000.

### 8.1. From Identity to File Access Permissions

Suppose the host has:

| Host file | Owner UID | Owner GID | Permission | Expected result for mapped process |
|---|---:|---:|---|---|
| `/srv/app/data.txt` | 100000 | 200000 | `0600` | Can read/write if other controls allow and path is mounted properly |
| `/srv/app/config.txt` | 0 | 0 | `0600` | Normally cannot read merely due to internal container UID 0 |
| `/srv/app/public.txt` | 0 | 0 | `0644` | Can read under "other" permissions if path is accessible and not blocked elsewhere |
| `/srv/app/team.txt` | 300000 | 200000 | `0640` | Can read via group if corresponding GID/group is validly granted |

This table illustrates basic permission bits. On real systems, you must inspect ACLs, MAC, traversal permissions on parent directories, mount options, fsuid/fsgid, supplementary groups, and mount ownership-mapping mechanisms.

### 8.2. What About Internal UID 0 Having `CAP_DAC_OVERRIDE`?

A process holding `CAP_DAC_OVERRIDE` **inside a child user namespace** does not automatically bypass access checks on a filesystem owned by the **initial user namespace** or host resources outside its privilege scope.

To decide whether a file can be accessed, the kernel evaluates the owning namespace of the resource, credential mappings, applicable capabilities, and other policies together.

Do not naively infer "root in a child namespace can read every host-mounted file." This is precisely the critical limit imposed by user namespaces.

## 9. Issues with Bind Mounts, Volumes, and Ownership

A common reason applications fail to start after enabling user namespaces is **`Permission denied`** when writing data.

### 9.1. Why Could the App Write Before Remap, and Not After?

Before remapping:

- The container could write to a shared directory thanks to matching UID/GID or other permission setups.
- Operators checked `id -u` inside the container and saw UID 0 or 1000.

After remapping:

- UID/GID displayed inside the container may **remain unchanged**.
- Yet the kernel maps them to **different UID/GIDs in the parent namespace**.
- The bind-mounted host directory still keeps its old owner and permissions.
- Result: the process with its new outside identity is denied write permission.

Example:

```text
Container: UID 1000, GID 1000
uid_map: 0 100000 65536
gid_map: 0 200000 65536

Corresponding identity in parent namespace:
UID 101000, GID 201000
```

If the host directory is owned by UID 1000 / GID 1000 with mode `0700`, the container process may be unable to write because its outside UID is 101000.

### 9.2. Do Not Fix It with `chmod 777`

Granting `0777` on a directory as a "quick fix" can allow unintended principals to read/modify data, defeating isolation.

Safer workflow:

1. Identify the process's **actual user namespace** and read `uid_map`/`gid_map`.
2. Compute the corresponding IDs in the namespace holding the mount/filesystem.
3. Inspect owner, permissions, ACLs, and mount options on the failing path.
4. Determine whether the workload needs **read-only** or **read-write** access; avoid writes if unnecessary.
5. Choose a runtime/Kubernetes-supported mount/ownership mechanism, or adjust **scoped** ownership for a workload-dedicated volume.
6. Verify with test data before applying to production data.

Do not run `chown -R` indiscriminately on shared directories, the entire image, or the host. Changing ownership can break other applications' permissions and create unintended consequences.

### 9.3. How Do Idmapped Mounts Help?

Certain Linux versions, filesystems, and runtimes support **idmapped mounts**, allowing ownership to be viewed through an ID mapping on a specific mount without rewriting ownership across all on-disk data.

Mental model:

- User namespaces govern how processes are identified per namespace.
- Idmapped mounts can govern how **inode/ownership UID/GIDs at a mount** are interpreted.
- Actual support depends on the kernel, filesystem, runtime, and platform policy.

Idmapped mounts **do not grant arbitrary access outside designed permissions**; they are a tool for constructing more accurate permission mappings. Do not assume every volume type, CSI, or storage driver supports them.

### 9.4. When Image Layers Are Owned by Root

An image contains many files owned by UID 0. With user namespace remapping, the kernel/runtime must manage interpreting that ownership so UID 0 inside the container corresponds to the allocated outside ID. This can impose requirements on storage drivers and root filesystem preparation.

Permission failures do not occur only on volumes: runtime storage, caches, and shared directories must also be compatible with the mapping. Switching to rootless or `userns-remap` modes can prevent old engine data directories from being seen as before; always follow the specific engine's migration procedure.

## 10. Capabilities in a User Namespace: Where Does Root Have Privileges?

Linux splits parts of traditional root powers into **capabilities**. A process can be granted capabilities within the scope of the user namespace in which it operates. However, capabilities apply only to resources with an appropriate namespace ownership relationship and according to kernel rules.

For example:

- Holding a capability to manage certain operations inside a child namespace **does not mean** being able to manage the host's network stack.
- Holding `CAP_CHOWN` inside a child user namespace **does not mean** being able to change ownership of arbitrary host files.
- Holding `CAP_SYS_ADMIN` in a child namespace may allow certain namespace-scoped operations, yet does not make it `CAP_SYS_ADMIN` in the initial namespace.

This allows some container applications that expect root-like operations inside their own environment to function while restricting host impact.

### 10.1. Why Still Drop Capabilities?

Creating a user namespace can grant a set of capabilities inside the new namespace per kernel rules. Those capabilities **remain meaningful within the scope where they apply**, and kernel exposure can increase if special operations are permitted.

Therefore, for standard applications, consider:

```yaml
securityContext:
  allowPrivilegeEscalation: false
  capabilities:
    drop:
      - ALL
```

Combine with a non-root UID, seccomp, and MAC where appropriate. User namespaces are an **additional layer**, not a reason to enable `privileged` or skip syscall restrictions.

### 10.2. Kernel Attack Surface

Creating user namespaces lets unprivileged processes reach certain kernel operations previously accessible only in privileged contexts. That can alter the attack surface on kernels with vulnerabilities.

Accordingly, deciding whether to allow unprivileged user namespace creation should consider:

- Kernel version and patch history.
- Distribution and deployment environment policies.
- Seccomp/LSMs and runtime restrictions.
- Workload profile (trusted internal vs. untrusted inputs/code).
- Observability and response capabilities for anomalous behavior.

**You cannot state that user namespaces always increase or always decrease security across every configuration.** They generally reduce the host privilege of an internal UID 0, while still requiring maintenance and constraints aligned with the actual kernel.

## 11. Comparison Table: `runAsUser`, `USER`, Rootless, and User Namespace

Several directives and configurations have similar names yet operate at different layers.

| Option/mechanism | Where does it live? | What does it solve? | What it does not solve alone |
|---|---|---|---|
| `USER 1000` | Dockerfile/image | Sets default UID for processes started from the image | Does not create a user namespace |
| `docker run --user 1000:1000` | Docker launch config | Overrides process UID/GID | Does not create separate mapping if engine is not configured |
| `runAsUser: 1000` | Kubernetes `securityContext` | Chooses UID running the container process | Does not create a user namespace |
| `runAsGroup: 1000` | Kubernetes `securityContext` | Chooses primary GID for the process | Does not replace supplementary group settings |
| `runAsNonRoot: true` | Kubernetes `securityContext` | Requires process not to run as root UID in container context | Does not map UID/GID to the host |
| `fsGroup` | Kubernetes Pod security context | Affects group access on certain volumes per Kubernetes/storage behavior | Does not create a user namespace or replace system-wide ACLs |
| `hostUsers: false` (when supported) | Kubernetes Pod spec | Requests Pod run in a user namespace separate from host | Does not patch the kernel or replace RBAC/NetworkPolicy |
| Userns remap | Container engine/runtime | Maps container UID/GID to external range | Does not make a root daemon rootless by default |
| Rootless engine | Engine operating model | Reduces need for daemon/engine to run as host root | Does not guarantee secure images, apps, or credentials |
| `seccompProfile: RuntimeDefault` | Runtime/Kubernetes | Applies default syscall filter | Does not change UID/GID or create namespaces |

Most common confusion: **`runAsNonRoot: true` and `hostUsers: false` are not synonymous**. One controls identity *inside* the container; the other controls whether a separate user namespace is used *relative to the host* where supported by the platform.

## 12. User Namespaces in Docker and Container Engines

In Docker and other engines, you may encounter:

- **Privileged daemon with user namespace remapping:** container process UID/GIDs are mapped to subordinate IDs; the daemon itself may still be a root process.
- **Rootless engine:** the daemon and operational components are designed not to require normal host root privileges, using user namespaces and supporting mechanisms.
- **Per-container user namespace configuration:** availability and interaction with other options depend on engine, version, and runtime.

### 12.1. Safe Observation Approach

In a test environment with the Docker CLI and authorized access, you can observe:

```bash
# Print engine security options (without dumping full config).
docker info --format '{{json .SecurityOptions}}'

# Inside an authorized test container:
docker exec <container-name> sh -c 'id; cat /proc/self/uid_map; cat /proc/self/gid_map'
```

**Do not use `id` output alone** to determine mappings. You must read `uid_map`/`gid_map` and understand the parent namespace.

Note: many minimal images lack a shell; to test `docker exec ... sh`, choose a **demo container** with a shell, rather than installing tools into production images just to debug. Access to the Docker daemon is typically highly sensitive; use only accounts and environments authorized by your organization.

### 12.2. Risk from the Docker Socket

Even when a container's internal process has remapped UIDs, granting access to a privileged daemon's **Docker socket** can negate isolation benefits: an actor controlling the daemon can instruct it to perform privileged actions under the daemon's own privileges.

Therefore, never mount `/var/run/docker.sock` into ordinary workloads just for "build or debug convenience." If a system truly needs to orchestrate containers, design separate identities and isolated environments, and evaluate daemon/socket privileges and host scope.

### 12.3. What Happens to Existing Data When Changing Engine Modes?

Differences can arise in data storage locations, filesystem ownership, and network/storage drivers. Do not assume enabling `userns-remap` or rootless mode leaves volumes unaffected.

Before migrating production workloads, inventory:

- Bind mounts and named volumes.
- Paths the application needs to write to.
- Storage drivers and ownership management.
- Expected process UID/GIDs.
- Backup, testing, and rollback plans.
- Compatibility with networking, devices, low ports, and system services.

## 13. User Namespaces in Kubernetes: `hostUsers` and `securityContext`

On versions/platforms **supporting Pod user namespaces**, `spec.hostUsers: false` requests that the Pod run with a **user namespace different from** the host's user namespace.

This is distinct from Kubernetes namespaces like `payments` or `dev`. A Kubernetes namespace organizes API objects and permissions; a **user namespace** is a Linux kernel mechanism.

### 13.1. Illustrative Pod Example

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: uidmap-demo
  namespace: demo-security
spec:
  # Use only on Linux clusters with kubelet/runtime and Pod user namespace
  # support properly enabled and configured.
  hostUsers: false
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 1000
    runAsGroup: 1000
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      # Replace with a real verified image digest.
      image: registry.example.com/demo/app@sha256:<verified-digest>
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "500m"
          memory: "256Mi"
```

**Analysis:**

- `hostUsers: false` requests a separate user namespace boundary for the Pod as supported by the cluster.
- `runAsUser: 1000` and `runAsGroup: 1000` specify the identity **inside** the container/namespace.
- Corresponding host UID/GIDs depend on the mapping created by the runtime; **do not add 1000 to a guessed offset** without reading the actual mapping.
- `runAsNonRoot: true` ensures the application does not start as internal root UID per Kubernetes checks; it can be used alongside user namespaces.
- Seccomp, capability drops, disabling token auto-mount, read-only rootfs, and resource limits provide independent defense layers.

This is a **learning example** and cannot be deployed as-is because the image digest is a placeholder, the namespace may not exist, and the application must be compatible. Certain clusters, runtimes, OSes, or volume types may **not support** Pod user namespaces or may impose specific constraints. Check documentation for your **exact Kubernetes and container runtime versions**, feature gate status where applicable, volume/storage modes, and infrastructure policies before enabling.

### 13.2. Does Enabling `hostUsers: false` Mean Every Volume Works?

No. Some volume types, storage drivers, shared mounts, or file permission features require compatible mapping support. Depending on Kubernetes/runtime/version, specific combinations may be rejected or unsupported.

Before deploying to production:

1. Verify the Pod passes admission.
2. Verify the container starts cleanly and check actual `uid_map`/`gid_map`.
3. Test the application reading/writing the target volumes with test data.
4. Reconcile ownership with storage backends, file permissions, and CSI/kubelet handling.
5. Confirm networking, logging, metrics, backups, and debugging behave as expected.

Do not attempt to fix volume errors by enabling `privileged` or mounting the entire host filesystem.

### 13.3. Can You Enable a User Namespace and Run UID 0 Inside the Container?

In the user namespace model, internal UID 0 can map to a non-root UID outside. Certain applications requiring privileges **within their own namespace** can run that way if the runtime and policies allow.

However, for standard web apps, workers, and batch jobs, prefer a non-root UID **inside** if supported by the app. This removes additional unnecessary operations and provides clearer defense-in-depth.

`hostUsers: false` does not guarantee that running internal UID 0 is permitted by **Pod Security Admission** or organizational policy; policies may require non-root even when remapping is active.

## 14. Choosing an Isolation Model for Three Different Workloads

### 14.1. Internet-Facing Web API

**Requirements:** processes HTTP and calls a DB; needs no system file modifications or node administration.

Sensible controls:

- Run non-root, adding no unnecessary capabilities.
- Enable user namespaces if supported by the platform and verified for compatibility.
- Read-only rootfs; mount only required volumes.
- Disable Kubernetes API token auto-mount if not calling the API.
- Seccomp/MAC, NetworkPolicy, least-privilege DB credentials, image digest/provenance, and runtime monitoring.
- Patch node kernel and container runtime.

User namespaces **reduce the impact of UID privileges**, yet do not replace DB permissions or API logic protection.

### 14.2. Build Job Running a Complex Toolchain

**Requirements:** builds artifacts from source, possibly needing broad write access in a temporary workspace.

- Prefer isolated CI runners, scoped workload identities, and short-lived secrets.
- Consider rootless builders/engines or `userns-remap`, depending on tooling and infrastructure.
- Do not mount a privileged host Docker socket into a Pod when safer build methods exist.
- Check build caches, workspaces, UID/GID mappings, artifact ownership, and registry credentials.
- Sign and generate provenance/SBOM for released artifacts.

The risk is not purely kernel privilege: **registry push tokens and release permissions** can compromise many workloads if a build job is hijacked.

### 14.3. Node Operations Daemon Requiring Host Access

**Requirements:** reads kernel telemetry or parts of the host filesystem.

- Explicitly define required privileges, devices, host namespaces, and mounts.
- Consider node separation, time-bound and owned admission exceptions, and tight monitoring.
- Do not treat `hostUsers: false` as a substitute for host privileges: some functions may fail due to namespace isolation.
- Verify exactly which capabilities the program needs and appropriate telemetry mechanisms.
- Minimize the number of workloads holding privileged exceptions.

For agents that must observe the host, applying the same profile as a web API may be infeasible; **designing controlled exceptions** is better than disabling policies across an entire namespace.

## 15. Lab 1 — Observing a User Namespace with `unshare`

> **Environment:** a test Linux machine with `unshare` from `util-linux`, a shell, and permission to create unprivileged user namespaces under current policy. This lab only observes identities/mappings and does not write or alter system file permissions.

### 15.1. Step 1: Record the Outside Identity

```bash
id -u
id -g
cat /proc/self/uid_map
cat /proc/self/gid_map
```

Suppose the current account has UID 1000 and GID 1000. Maps in the **initial user namespace** or actual parent environment can be very wide; do not assume every host shows the exact same mapping line.

### 15.2. Step 2: Create a Child User Namespace and Map Root

```bash
unshare --user --map-root-user sh -c '
  echo "Inside identity:"
  id
  echo "UID map:"
  cat /proc/self/uid_map
  echo "GID map:"
  cat /proc/self/gid_map
  echo "setgroups:"
  cat /proc/self/setgroups
'
```

If tooling and host policies permit the operation, you may see output **similar to**:

```text
Inside identity:
uid=0(root) gid=0(root) groups=0(root)
UID map:
         0       1000          1
GID map:
         0       1000          1
setgroups:
deny
```

Interpretation:

1. `id` inside the new namespace reports UID 0.
2. `uid_map` states that UID 0 **inside** corresponds to UID 1000 in the parent namespace.
3. The range length is 1, meaning this is a **single-UID** mapping; UIDs 1, 2, 3, ... are not mapped.
4. `gid_map` follows the same logic for GIDs.
5. `setgroups: deny` can appear when the tool uses the unprivileged GID-mapping path per kernel rules.

Actual results may vary by `util-linux` version, kernel policy, account, groups, and parent environment. No more complex mappings need to be created for this lab.

### 15.3. What If You Get `Operation not permitted`?

Some environments restrict or disallow regular users from creating user namespaces, or enforce seccomp/LSM/runtime policies.

You can check some **read-only** state if available on the system:

```bash
# This file depends on distro/kernel; it may not exist.
cat /proc/sys/kernel/unprivileged_userns_clone

# Where supported by the system:
cat /proc/sys/user/max_user_namespaces
```

A missing file or permission denied does not definitively prove a single cause. Check documentation, security configurations, and permissions of your authorized infrastructure. **Do not alter sysctls, enable feature gates, or request root privileges solely to complete an exercise.**

### 15.4. Post-Lab Questions

**Question:** Inside shows UID 0, yet `uid_map` shows `0 1000 1`. Is the new process root on the host?  
**Answer:** No. UID 0 of the child namespace corresponds to UID 1000 of the parent namespace. Host privileges also depend on capabilities and which namespace owns each resource.

**Question:** Can you use UID 5 inside the child namespace with this mapping?  
**Answer:** UID 5 is not mapped by `0 1000 1`. Attempting to set/switch to an unmapped UID hits kernel restrictions; do not assume UID 5 maps to host UID 1005.

**Question:** Can you conclude the host is secure solely from this mapping?  
**Answer:** No. You must still check kernel/runtime, mounts, sockets, capabilities, seccomp, MAC, network, and credentials.

## 16. Lab 2 — Checking the Mapping of a Running Container

In an authorized test container environment you manage, pick a container with a shell and `id`:

```bash
docker exec <demo-container> sh -c '
  id
  echo "uid_map:"
  cat /proc/self/uid_map
  echo "gid_map:"
  cat /proc/self/gid_map
'
```

Then answer:

- Do you see a flat identity map like `0 0 ...` in the initial namespace, or a remapped range?
- Which UID in the parent namespace does internal UID 0 (if present) correspond to?
- Is the container non-root due to `USER`/`--user`, or is there also a user namespace?
- If the container uses a bind mount, does host ownership align with the mapping?

**Do not use `docker exec` to change UIDs, read secrets, or collect data from production workloads outside authorized duties.** For shell-less images, use organization-approved debugging tools rather than modifying running images.

### 16.1. Reading `uid_map` of a Process from the Host

On a test Linux host and with granted read permissions, you can view:

```bash
cat /proc/<pid>/uid_map
cat /proc/<pid>/gid_map
```

`<pid>` is the target process's PID in the **PID namespace from which you are observing**. From the host, this PID may differ from the PID the app sees inside the container. `/proc/<pid>/uid_map` reflects that process's user namespace; do not confuse it with Kubernetes namespace data.

**Note on permissions:** viewing another process's details depends on `/proc` mounts, system policies, and the observer's UID. If denied, do not attempt to bypass restrictions.

## 17. Debugging File Permission Errors Caused by UID/GID Mapping: Decision Workflow

An application reports:

```text
open /var/lib/app/cache/index.db: permission denied
```

An operator sees `id -u` inside is 1000, and the Dockerfile has `USER 1000`, yet the error persists.

**Insufficient evidence to conclude the cause.** Follow this workflow:

```mermaid
flowchart TB
    A["Application gets Permission denied"]
    B["Identify path: image rootfs or mounted volume?"]
    C["Read actual UID/GID and uid_map/gid_map"]
    D["Check owner/ACL/mode/mount options on corresponding filesystem"]
    E{"Do mapping and permissions align?"}
    F["Check read-only mount/rootfs, LSM, file locks, and other policies"]
    G["Adjust within scope: UID/GID, volume, ACL, or idmapped mount if supported"]
    H["Test with test data; check for regressions"]
    A --> B
    B --> C
    C --> D
    D --> E
    E -->|"Yes"| F
    E -->|"No"| G
    F --> G
    G --> H
```

### 17.1. Diagnostic Example

Collected data:

```text
Inside container:
uid=1000 gid=1000

uid_map:
0 100000 65536

gid_map:
0 200000 65536

Host directory:
owner_uid=1000 owner_gid=1000 mode=0700
```

Calculation:

- Internal UID 1000 → UID 101000 in parent namespace.
- Internal GID 1000 → GID 201000 in parent namespace.
- Host directory is owned by UID 1000, mode `0700`.
- UID 101000 does not match UID 1000; under basic permission bits, the process lacks owner write access in that directory.

**Remediation:** provision a dedicated data area with owner/ACLs matching the mapping and supported storage mechanisms. Do not open permissions on an entire directory or blindly change ownership across all files.

### 17.2. What If the Mapping Aligns Yet Writes Still Fail?

Other possible causes:

- The container rootfs is set to read-only.
- The volume is mounted `readOnly: true`.
- SELinux/AppArmor denies access.
- Missing execute/traverse permission on a parent directory.
- Filesystem, NFS/root squash, ACLs, or CSI driver policies.
- Exhausted quota/resources or storage backend errors.

Permission failures must be analyzed across the **entire access path**, not solely ID mappings.

## 18. User Namespaces and Container Security Across the Lifecycle

User namespaces are enforced at **runtime**, yet compatibility decisions must begin during application and image design.

| Stage | UID/GID-related decisions |
|---|---|
| Design | Does the app truly need UID 0 or special write privileges? |
| Dockerfile/image | Choose an appropriate `USER`, create needed writable directories, avoid overly broad default permissions |
| CI/build | Build and test under low-privilege identities; keep tokens/secrets out of images |
| Image scan/SBOM | Identify dependencies; **does not** replace verifying UID mappings or runtime policy |
| Registry/distribution | Pin digests, verify provenance and push rights; ensure the intended image is deployed |
| Kubernetes deploy | Choose `runAsNonRoot`, `runAsUser`, `runAsGroup`, `hostUsers` where supported; test volumes |
| Node/runtime | Maintain kernel/runtime, subordinate ID allocations, storage drivers, and policies |
| Monitoring | Correlate container UID/GID with namespace, Pod, node, and host identity when analyzing events |
| Incident response | Determine where the process truly holds privileges; inspect credentials, volumes, and container escape signs |

### 18.1. Does an SBOM Show Whether User Namespaces Are Enabled?

Normally no. An SBOM inventories software components of an artifact produced by tooling; user namespace mode and mappings are **runtime state/configuration**. To verify whether a container uses a user namespace, inspect the **manifest, runtime configuration, and actual `uid_map`/`gid_map`**.

### 18.2. Does a Validly Signed Image Guarantee Host Privileges Cannot Be Abused?

No. Signatures/provenance verify artifact origin and integrity; kernel/host privileges and mount mechanisms must still be controlled by the runtime/node. A legitimate application can still contain vulnerabilities or be configured with excessive privileges.

## 19. Risks and Limits That Must Not Be Ignored

### 19.1. Containers Still Share the Kernel

A user namespace **is not a VM**. Processes still invoke the node's shared Linux kernel (or the node VM's kernel if the host is a VM). Kernel or container runtime vulnerabilities can provide ways past isolation depending on conditions.

Defenses include kernel patching, syscall filtering, MAC, dropping capabilities, restricting mounts, and choosing sandbox/node isolation according to workload trust.

### 19.2. Does Not Automatically Prevent Secret Theft

If an application process has permission to read an API token or DB password provisioned to it, a user namespace does not stop a compromised process from reading that data. Scoping permissions at **target systems**, audience/scopes, secret lifecycles, networking, and monitoring remain necessary.

### 19.3. Does Not Automatically Block Unwanted Network Connections

UID/GID mapping does not create a NetworkPolicy. If a container can connect to a DB, the Kubernetes API, or a cloud metadata/identity endpoint, access still depends on those controls.

### 19.4. Does Not Make Overly Broad Mounts/Sockets Safe

A mount exposing sensitive data to the correctly mapped UID can still leak data. A privileged daemon control socket can unlock privileges far exceeding normal process privileges.

### 19.5. Does Not Replace Cloud IAM and Kubernetes RBAC

Kubernetes service accounts, RoleBindings, and cloud workload identities belong to **separate identity and authorization systems** and cannot be inferred from Linux process UID/GIDs.

A UID 1000 process can hold a powerful cloud token; conversely, a UID 0 process inside a user namespace may have zero Kubernetes API permissions if it lacks valid credentials.

## 20. Threat Modeling Scenario: "Root in the Container Is Compromised"

**Assumption:** an API suffers an RCE exploit. The process runs as UID 0 inside the container. From runtime inventory, we know:

```text
uid_map: 0 100000 65536
gid_map: 0 200000 65536
```

There is no privileged container, no `hostPath`, and no mounted runtime socket; capabilities are appropriately dropped; rootfs is read-only. However, the application holds DB credentials to call a data service.

### 20.1. What Can Be Concluded

- Internal UID 0 maps to UID 100000 in the direct parent namespace.
- Seeing UID 0 inside does not mean the attacker holds UID 0 on the host.
- Certain paths to impact the host are constrained by mappings, mounts, and runtime configuration.
- Application RCE remains dangerous, especially for the **credentials and DB** the application is allowed to use.

### 20.2. What Cannot Be Concluded Yet

- Insufficient evidence to claim there is no container escape or that the host kernel is always safe.
- Unknown whether the runtime/host has an exploitable vulnerability.
- Unknown whether the DB credentials were used abnormally.
- Unknown how off-host network and API permissions are constrained.

### 20.3. Response Direction

1. Identify the RCE entry point, image digest, Pod/container ID, node, and timestamp.
2. Collect runtime process/network/file events, credential inventory, and relevant logs.
3. Audit data access by the DB identity and rotate credentials if exposure is possible.
4. Confirm `uid_map`/`gid_map` along with host namespaces, mounts, capabilities, and kernel/runtime versions.
5. If signs of isolation bypass exist, expand investigation to the node and co-located workloads.
6. Patch the application, build/deploy a verified image, re-verify policies, and continue monitoring.

This exercise underscores: **user namespaces shift privilege boundaries**, yet do not eliminate application data or identity risks.

## 21. Common Misconceptions

| Misconception | Accurate explanation |
|---|---|
| "`id` says root, so it is host root." | UID 0 is the identity in the observed user namespace; check the mapping to the parent namespace. |
| "Setting `USER 1000` means user namespaces are enabled." | That only selects the process UID; mapping is a separate mechanism. |
| "With user namespaces enabled, running non-root is unnecessary." | Both measures complement each other; regular apps should still minimize internal privileges. |
| "Column 2 of `uid_map` is always the physical host UID." | Column 2 is the UID in the direct parent namespace; namespaces can be nested. |
| "UID map and GID map are always identical." | Both maps are declared independently and can have different offsets/ranges. |
| "`setgroups: deny` is a security bug to disable." | In certain unprivileged mapping cases, it is kernel-mandated to protect group checks. |
| "Enabling remap means old volumes stay writable automatically." | Ownership, ACLs, idmapped mounts, and storage compatibility must be checked. |
| "Running rootless means the app cannot read secrets." | The process can still read credentials provisioned to it and call authorized services. |
| "User namespaces eliminate the need to patch the kernel." | User namespaces still use the host kernel and require patching and policies. |
| "`hostUsers: false` and separate Kubernetes namespaces are the same." | One is a kernel identity mechanism; the other is an API resource-management scope. |
| "`hostUsers: false` works everywhere on every cluster." | Depends on Kubernetes version, Linux nodes, runtime, storage, and platform configuration. |
| "If a volume isn't writable, just `chmod 777`." | Overly broad permissions expose data; diagnose mappings and fix within scope. |

## 22. Mapping Calculation Exercises with Solutions

### Exercise 1. Single Contiguous Range

Suppose:

```text
uid_map: 0 500000 65536
gid_map: 0 600000 65536
```

Find the corresponding host UID/GID if the parent namespace is the initial host namespace:

| Inside | UID in parent | GID in parent |
|---:|---:|---:|
| 0 | 500000 | 600000 |
| 999 | 500999 | 600999 |
| 1000 | 501000 | 601000 |
| 65535 | 565535 | 665535 |
| 65536 | Unmapped | Unmapped |

**Solution:** apply `outside = outside_start + (inside - inside_start)` within range `0..65535`.

### Exercise 2. Disjoint Mapping Ranges

Suppose:

```text
uid_map:
0    100000  1
100  200000  100
```

Which IDs in the parent correspond to UID 150 and UID 50 in the child namespace?

**Answer:** UID 150 falls in the second range, corresponding to UID 200050. UID 50 falls outside both ranges and is **unmapped**.

### Exercise 3. Nested Namespaces

Suppose B is a child of A:

- `B uid_map: 0 2000 1`.
- `A uid_map: 0 100000 10000`.
- A is a child of the initial namespace.

What host UID corresponds to UID 0 in B?

**Answer:** UID 0 of B → UID 2000 of A → UID 102000 of the initial namespace. Not 2000 on the host.

### Exercise 4. File Permissions

A process in a container has UID 1000, mapping `0 100000 65536`. A host directory has owner UID 1000, mode `0700`, and the host is the parent namespace.

**Question:** based solely on permission bits, does the process have write access?

**Answer:** The process's outside UID is 101000, which does not match owner UID 1000; normally it does not have write permission under `0700` bits. Other mechanisms must also be checked for real systems.

### Exercise 5. Kubernetes Design

A Pod runs UID 1000, with `runAsNonRoot: true` and `seccompProfile: RuntimeDefault`. The manifest **does not have** `hostUsers: false`.

**Question:** can you confirm the Pod has user namespaces enabled?

**Answer:** No. The listed fields do not prove the Pod uses a separate user namespace. You must check platform support, the Pod spec, and the actual mapping.

### Exercise 6. Data Exposure Incident

A container has UID 0 remapped to host UID 100000, yet leaks a DB password with write access to many tables. Does the user namespace solve that risk?

**Answer:** Not directly. You must restrict DB roles, secret lifecycle, networking, and patch the entry point; UID remapping helps bound part of host privileges, not replace DB authorization.

## 23. Workload User Namespace Review Checklist

When considering applying user namespaces, complete each item with evidence:

- [ ] Identified Linux host/VM node, kernel version, runtime, and Kubernetes/engine version.
- [ ] Confirmed whether user namespaces are actually enabled, with evidence from runtime and `uid_map`/`gid_map`.
- [ ] Identified the parent namespace and whether mappings must be composed across multiple levels.
- [ ] Computed corresponding effective UID/GIDs for key processes.
- [ ] Checked `runAsNonRoot`, `runAsUser`/`runAsGroup`, or image `USER`.
- [ ] Evaluated capabilities, seccomp, MAC, and privilege escalation controls.
- [ ] No unnecessary privileged containers, host sockets, or `hostPath` mounts.
- [ ] Bind mounts, volumes, caches, and shared directories are mapping-compatible without overly broad permission workarounds.
- [ ] Reviewed supplementary groups, `fsGroup`, and `setgroups` behavior where relevant.
- [ ] Verified subordinate UID/GID allocation is governed and conflict-free per policy.
- [ ] Verified which prerequisites and drivers rootless engine/`userns-remap` requires on the specific infrastructure.
- [ ] Kubernetes `hostUsers`, when used, is supported by version/runtime/storage and tested with the application.
- [ ] Confirmed user namespaces are not confused with network isolation, RBAC, or workload identity.
- [ ] Node/kernel/runtime have patching and security monitoring workflows.
- [ ] Playbook exists to analyze mappings, host resources, and data if container escape is suspected.
- [ ] Tested volume read/write, health checks, and rollback in a controlled environment.

## 24. Key Terms

- **User namespace:** a Linux namespace providing separate UID/GIDs and scoped privileges.
- **UID/GID mapping:** rules mapping identifier numbers between child and parent user namespaces.
- **`uid_map` / `gid_map`:** `/proc` interfaces describing active ID range mappings for a process's namespace.
- **Initial user namespace:** the root user namespace of the Linux host.
- **Subordinate UID/GID:** allocated secondary ID ranges enabling controlled multi-ID mapping tools.
- **`newuidmap` / `newgidmap`:** helpers supporting valid range mappings within granted permissions.
- **`setgroups`:** system call altering supplementary groups; can be restricted for safety when configuring GID mappings.
- **Linux capabilities:** distinct privileges separated out of traditional root powers.
- **Rootless engine:** mode running container management systems with fewer host privileges instead of a traditional root daemon.
- **User namespace remapping:** mapping a workload's UID/GIDs to other IDs in a parent namespace.
- **Bind mount:** exposing a filesystem path via a mount; access depends on ID mappings and policy.
- **Idmapped mount:** a mount presenting ownership through an ID mapping when supported by kernel/filesystem/runtime.
- **`runAsUser` / `runAsNonRoot`:** Pod/container process identity settings; distinct from creating a user namespace.
- **`hostUsers`:** Pod spec field on supported Kubernetes versions selecting host vs. dedicated user namespace.
- **Least privilege:** granting only the identities, privileges, and access strictly needed.
- **Container escape:** crossing intended container isolation boundaries, potentially affecting out-of-scope resources.

## 25. Conclusion: Understanding UID/GID Properly to Scope Privileges in the Right Place

User namespaces solve a very specific problem: **not forcing UID/GID identities inside a container to match identities in the parent namespace**. By mapping container UID 0 to an unprivileged UID on the host, Linux can support applications expecting a root view in a private environment without granting root privileges in the initial namespace.

However, complete container security requires more than an ID mapping:

1. **Process identity:** run non-root when possible; use accurate mappings and limit supplementary groups.
2. **Kernel and filesystem privileges:** drop capabilities, enforce seccomp/MAC, scope mounts, and patch kernel/runtime.
3. **External system identities:** secrets, Kubernetes service accounts, DB roles, and cloud IAM each require least privilege independently.
4. **Release lifecycle:** clean images, SBOMs, vulnerability scanning, registry/provenance, and verified manifests.
5. **Operations:** verify actual volume permissions, monitor runtime behavior, and stay prepared to investigate suspected boundary crossings.

**How to remember it:** `id` tells you **who the process appears to be in its current namespace**; `uid_map`/`gid_map` tells you **who that ID corresponds to in the parent namespace**; effective permissions are ultimately decided by the filesystem, capabilities, mounts, policies, and kernel. Mastering all three layers lets DevSecOps engineers configure containers securely without breaking application functionality.
