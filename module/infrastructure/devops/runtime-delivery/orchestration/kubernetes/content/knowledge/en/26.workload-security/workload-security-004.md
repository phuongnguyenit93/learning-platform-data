# Seccomp, AppArmor, or SELinux by Supported Platform

A Java application deployed in Kubernetes has `runAsNonRoot: true`, drops unnecessary Linux capabilities, and only accepts traffic from authorized Services. Those controls are valuable, yet **they are not enough to restrict every action a container process can attempt**. If compromised, a process can still try invoking sensitive syscalls, reading or writing unnecessary paths, or accessing resources carrying mismatched security labels.

On **Linux nodes**, three additional protection mechanisms are commonly discussed:

- **Seccomp (secure computing):** filters **system calls** a process can issue to the Linux kernel, based on seccomp-BPF and profiles.
- **AppArmor:** a Linux Security Module (LSM) that applies **profiles to programs/processes**, restricting filesystem access, certain network operations, capabilities, and other behavior per policy.
- **SELinux (Security-Enhanced Linux):** an LSM enforcing **Mandatory Access Control (MAC)** based on **security contexts/labels** of processes and objects such as files; policies govern what a subject type can do to an object type.

These three mechanisms **are not three versions of the same on/off switch**. They protect at different points, can complement one another where kernel and runtime support exist, and depend on Pod policy, node capabilities, images, CSI storage, and Kubernetes version.

> **Never choose Seccomp, AppArmor, or SELinux simply because a YAML snippet "looks secure."** First verify the **Linux distribution/kernel, CRI/container runtime, kubelet, node security policy, Kubernetes API schema, and profile/policy availability on every eligible node**. Then verify the application still functions, because overly strict controls can block legitimate syscalls, files, sockets, or mounts.

This lesson belongs to the **Workload Security** chapter of the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module, spanning Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling. The goal is practicing Kubernetes workload deployment, updates, monitoring, and troubleshooting according to desired state and safe operating principles while understanding platform-dependent security limits.

After completing this lesson, you will be able to:

1. Explain how Seccomp, AppArmor, and SELinux differ in **control target**, enforcement point, and generated error types.
2. Distinguish **`RuntimeDefault`**, **`Localhost`**, and **`Unconfined`** for Seccomp/AppArmor in `securityContext`.
3. Understand when `seLinuxOptions` applies, the difference between SELinux **enforcing**, **permissive**, and **disabled**, and the role of volume labels.
4. Read **Pod-level** and **container-level** `securityContext` accurately and apply container override rules.
5. Verify prerequisites before deploying: Linux OS, API schema, node labels/capabilities, admission policies, profile distribution, and runtime behavior.
6. Design safe rollouts across heterogeneous node clusters without causing `Pending` Pods or `CreateContainerError` from missing profiles.
7. Distinguish seccomp/AppArmor/SELinux denials from RBAC, Pod Security Admission, NetworkPolicy, filesystem permissions, or application errors.
8. Run a non-privileged lab with `seccompProfile: RuntimeDefault`, read-only root filesystem, and non-destructive inspections.
9. Build a production checklist, self-assessment exercises, and a rollback plan that never disables cluster-wide security barriers.

## 1. The Big Picture: Container Security Is Multi-Layered

~~~mermaid
flowchart TB
    A["User / service client"] --> B["Ingress, Gateway, Service, NetworkPolicy"]
    B --> C["Application container"]
    P["Pod Security Admission / policy"] --> C
    RB["Kubernetes RBAC"] --> K["kube-apiserver"]
    C -.->|"if calling Kubernetes API"| K
    C --> D["Linux process UID/GID, capabilities, namespaces, cgroups"]
    D --> S["Seccomp: filters syscalls"]
    D --> L["LSM: AppArmor / SELinux"]
    S --> N["Linux kernel resources"]
    L --> N
    N --> FS["Files, sockets, processes, devices..."]
~~~

An HTTP request reaching an app passes through multiple controls that do not replace each other:

| Control Layer | Primary Question | Example |
| --- | --- | --- |
| **App authentication/authorization** | Which user can access business data? | Valid JWT `aud` and tenant, role `orders.read` |
| **Kubernetes RBAC** | Which principal can call the Kubernetes API? | ServiceAccount allowed to `get configmaps` |
| **NetworkPolicy/CNI** | Which Pod can connect to which Pod/IP/port? | Only gateway namespace allowed TCP 8080 into app |
| **Pod Security Admission / policy** | Does the Pod spec satisfy security constraints? | Forbid privileged, forbid `Unconfined` seccomp |
| **Linux UID/GID, capabilities** | What user/group does the process run as; what kernel privileges remain? | `runAsNonRoot`, `capabilities.drop: ["ALL"]` |
| **Seccomp** | Is this syscall allowed into the kernel? | Block rare syscalls unneeded by containers |
| **AppArmor** | Is this process profile allowed that operation? | Profile forbids reading sensitive paths |
| **SELinux** | Can this subject security context act on that object label? | Block process domain from accessing wrong file type |
| **Storage encryption/Secret management** | How are data bytes and credentials stored, protected, and revoked? | Secret RBAC/encryption, PV/PVC, and backups |

**Seccomp does not authenticate HTTP users; AppArmor does not grant RBAC; SELinux does not replace PodDisruptionBudget; NetworkPolicy does not replace file permissions.** A secure workload requires compatible layers working together, not a single control.

### 1.1. Note on Linux and Windows Nodes

Seccomp, AppArmor, and SELinux as covered here are **Linux mechanisms**. Kubernetes supports Windows workloads with distinct security models and API constraints; you cannot apply a Linux seccomp/AppArmor/SELinux profile to a Windows container and expect it to work. In mixed-OS clusters, ensure Pods schedule onto Linux nodes or use platform-appropriate Windows controls per runbook.

Example when a workload requires Linux:

~~~yaml
spec:
  nodeSelector:
    kubernetes.io/os: linux
~~~

**A Linux node selector is only a necessary OS condition; it does not prove the kernel enables AppArmor/SELinux or has local profiles loaded.** Never assume capability labels blindly; the platform team should maintain a reliable node inventory and verified labels.

### 1.2. Three Kernel-Adjacent Mechanisms, Three Different Questions

~~~text
App invokes a syscall to open /etc/sensitive.conf:

  Seccomp:
    Is the openat/openat2 syscall permitted by the profile?
    (Does not inherently understand full filesystem path semantics.)

  AppArmor:
    Is the process profile permitted to read /etc/sensitive.conf?
    (Path-based policy and corresponding profile permissions.)

  SELinux:
    Is the process domain/type allowed to read a file with that object type?
    (MAC decision based on security contexts and policy rules.)

  Unix DAC:
    Do the file's UID/GID/mode/ACLs permit reading?

  Actual success requires every active layer to allow it.
~~~

Seccomp-BPF can inspect syscall numbers and **numeric argument values**, but it is not a general path-aware policy system. Conversely, AppArmor and SELinux evaluate actions via LSM hooks, yet **do not replace seccomp syscall filtering**.

## 2. How Does Seccomp Work?

Linux processes invoke system calls to request kernel services such as opening files, creating sockets, changing process attributes, or using kernel capabilities. A Seccomp filter can **allow, deny, or trigger other actions** depending on syscall, architecture, and rules.

~~~mermaid
flowchart LR
    APP["App process / JVM"] --> SC["Syscall request"]
    SC --> FILTER["Seccomp-BPF filter"]
    FILTER -->|"Allow"| KERNEL["Kernel syscall implementation"]
    FILTER -->|"Deny: errno / trap / kill<br/>per action"| ERR["Error / signal / process termination"]
    KERNEL --> LSM["Relevant DAC / LSM checks"]
    LSM --> RESULT["Result / denial"]
~~~

For example, a process rarely needs exotic syscalls used for sensitive kernel operations. An appropriate filter shrinks the attack surface if an attacker gains code execution inside the container.

### 2.1. What Seccomp Can and Cannot Do

| Can Help With | Should Not Expect |
| --- | --- |
| Filter dangerous or unneeded syscalls | Understand full file paths or business semantics |
| Reduce kernel exploitability through blocked syscalls | Prevent all kernel vulnerabilities or all privilege escalations |
| Provide syscall guardrails via runtime default/localhost profiles | Replace Linux capabilities, UID/GID, LSMs, or NetworkPolicy |
| Surface denials via errno/signals and kernel audit if enabled | Automatically provide full intent logs for all syscalls |
| Apply at process/container level per runtime | Guarantee JVM and native libraries never need blocked syscalls |

Some profiles return `EPERM`/`Operation not permitted` via errno on blocked syscalls; others send `SIGSYS` or take other actions. **Not every `EPERM` comes from seccomp**: Linux permissions, capability checks, and SELinux/AppArmor can also deny operations.

### 2.2. Seccomp Profile Types Supported by Kubernetes

Under `securityContext.seccompProfile`:

| `type` | Meaning | Notes |
| --- | --- | --- |
| **`RuntimeDefault`** | Uses the default profile defined by the **container runtime** | Rules can differ across runtimes/versions; do not assume every node uses identical rules |
| **`Localhost`** | Uses a custom Seccomp profile stored **on the node** | `localhostProfile` must point to a relative path inside kubelet's seccomp root; must be distributed to all eligible nodes |
| **`Unconfined`** | Disables Seccomp confinement for the container via this setting | Reduces protection; typically violates Pod Security Restricted |

`seccompProfile.type` expresses **configuration intent**. Confirming actual runtime enforcement requires inspecting the Pod spec, container status, and runtime evidence; never assume from YAML alone that the filter is active.

### 2.3. Pod-Level and Container-Level Seccomp

At the Pod level:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: seccomp-runtime-default-demo
spec:
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
~~~

At the container level, it can be set independently:

~~~yaml
# Container excerpt, not a standalone manifest
containers:
  - name: helper
    image: busybox:1.36
    securityContext:
      seccompProfile:
        type: RuntimeDefault
~~~

**Container-level `seccompProfile` overrides Pod-level** for that container when specified. When a Pod has init containers, sidecars, or ephemeral debug containers, verify the effective `securityContext` of **each container** per API/version, not just the main container.

### 2.4. Localhost Seccomp Depends on the Node

~~~yaml
# Illustrative Pod spec snippet; this profile is NOT created by the manifest
spec:
  securityContext:
    seccompProfile:
      type: Localhost
      localhostProfile: profiles/web-seccomp.json
~~~

`localhostProfile` is a **relative path** beneath kubelet's seccomp profiles directory on the **node**, commonly under `/var/lib/kubelet/seccomp` when kubelet uses its default root directory; exact paths depend on node configuration. Never mount a ConfigMap file into a container expecting kubelet to read it as a `Localhost` profile.

The platform team must:

1. Build profiles using valid **OCI/seccomp JSON syntax** and supported syscall actions.
2. Validate against the target kernel, container runtime, and application.
3. Place the profile on **every eligible node**.
4. Manage file hashes, versions, rollouts, and rollbacks alongside node images.
5. Monitor container creation errors and application failures.
6. Prevent Pods from drifting onto nodes lacking the file via formal node pools, labels, and scheduling rules.

**Do not ask learners to write directly to `/var/lib/kubelet`** on production nodes. Profile distribution is the responsibility of platform and node-image automation.

### 2.5. Minimal Seccomp Profile Example for Structure Reading Only

~~~json
{
  "defaultAction": "SCMP_ACT_ERRNO",
  "architectures": ["SCMP_ARCH_X86_64"],
  "syscalls": [
    {
      "names": ["read", "write", "exit", "exit_group"],
      "action": "SCMP_ACT_ALLOW"
    }
  ]
}
~~~

This is an **intentionally incomplete structural example**, **unusable for BusyBox, JVM, or real applications**. It omits dozens of syscalls required by program loaders, memory mapping, threads, networking, timers, file operations, and runtimes; containers using it will fail to start. Never copy a "four-syscall allowlist" into a cluster or lab.

For Java, required syscalls change across JVM builds, libc, JIT, GC, DNS, TLS/native libraries, thread pools, and kernels. **Use `RuntimeDefault` as a verifiable baseline**, moving to thoroughly tested `Localhost` profiles only when driven by a specific threat model.

### 2.6. Kubelet SeccompDefault

Some kubelet configurations support **`seccompDefault`**: when a Pod or container omits a Seccomp profile, kubelet defaults to the runtime default rather than leaving it unconfined. This is a **kubelet/node setting**, not something an individual namespace can enable.

Distinguish clearly:

- Manifests **explicitly setting `RuntimeDefault`**: easy to review and audit desired state.
- Kubelet **`seccompDefault`**: affects Pods/containers omitting a profile on that node, depending on version and runtime.
- Pod Security Restricted: admission policy validates declared `securityContext` fields per standard and **does not necessarily treat kubelet defaults as a substitute for explicit configuration**.

In clusters with heterogeneous nodes, differing kubelet/runtime settings can give the exact same profile-less Pod manifest different filtering across nodes. Never rely on implicit defaults to claim uniform security across all nodes.

## 3. AppArmor: Process Profile-Based Protection

AppArmor is a Linux Security Module that uses profiles to restrict process behavior. It is commonly described as **path-based** for file access and can also govern other actions depending on syntax, kernel, and policy. Profiles attach to executables/labels via AppArmor and are applied to containers by the runtime.

~~~mermaid
flowchart LR
    P["Process in container"] --> AA["AppArmor profile applied to process"]
    AA -->|"Rule allows"| K["Kernel LSM operation"]
    AA -->|"Rule denies"| DEN["Denied + audit/LSM log per config"]
    K --> FILE["File read/write, execute, network..."]
~~~

AppArmor is not merely a "file path ACL"; policies support execution transitions, capabilities, networking, and version-dependent features. **Never write a strict profile for an application without understanding its actual runtime behavior.**

### 3.1. Prerequisites for Using AppArmor

1. Nodes run a **Linux kernel with the AppArmor LSM enabled** and node policy permitting it.
2. Container runtime and kubelet support AppArmor in the deployed version combination.
3. `RuntimeDefault`/`Localhost` profiles are available as defined by runtime/platform.
4. For local profiles, the **profile is already loaded into the node's kernel** before Pod scheduling.
5. Kubernetes API version supports the structured `appArmorProfile` field in `securityContext`, or the platform uses controlled legacy annotations.
6. Admission/Pod Security policies permit the chosen profile.

**AppArmor may be absent on certain Linux distributions or node images.** Running Linux nodes alone does not guarantee AppArmor is available.

### 3.2. `appArmorProfile` Types

On Kubernetes versions supporting the **structured AppArmor profile field**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: apparmor-runtime-demo
spec:
  securityContext:
    appArmorProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
~~~

Profile types:

| `type` | Meaning | Checks Needed |
| --- | --- | --- |
| **`RuntimeDefault`** | Uses the default AppArmor profile provided by the runtime | Node AppArmor LSM and runtime must actually support the profile |
| **`Localhost`** | Uses an AppArmor profile **already loaded on the node** | `localhostProfile` is a **profile name**, not a path inside the container |
| **`Unconfined`** | Applies no AppArmor confinement via this field | Unsuitable for hardening and may be rejected by admission |

**Illustrative** local profile example:

~~~yaml
# Pod spec snippet; profile name must exist and be loaded on the node
spec:
  securityContext:
    appArmorProfile:
      type: Localhost
      localhostProfile: web-confined-v1
~~~

**Key difference from Seccomp Localhost:** AppArmor `localhostProfile` specifies a **loaded AppArmor profile name**, whereas Seccomp `localhostProfile` references a **relative path to a JSON file** under kubelet's seccomp root. Never copy the exact same value format between the two fields.

### 3.3. Pod-Level and Container-Level AppArmor

~~~yaml
# Pod spec excerpt
securityContext:
  appArmorProfile:
    type: RuntimeDefault
containers:
  - name: app
    image: busybox:1.36
    securityContext:
      appArmorProfile:
        type: RuntimeDefault
~~~

Like Seccomp, container-level fields override Pod-level fields according to the Kubernetes schema. **Verify API schema support on your cluster** because structured AppArmor fields were introduced incrementally; do not use the field if your API server/Pod schema does not support it.

### 3.4. Legacy AppArmor Annotations

Older deployments may use annotations like:

~~~yaml
# ONLY for recognizing legacy manifests; not recommended for new workloads
metadata:
  annotations:
    container.apparmor.security.beta.kubernetes.io/app: runtime/default
~~~

This annotation mechanism has a separate history and **has been superseded by the structured `appArmorProfile` field in supported Kubernetes versions**. Do not mix annotations and structured fields arbitrarily; if both appear, understand version/platform precedence and compatibility. For new manifests, prefer structured `securityContext` when supported by the Kubernetes API and platform team.

### 3.5. AppArmor Modes: enforce, complain, and unconfined

AppArmor profiles on a host operate in modes such as:

- **enforce:** denies disallowed actions per the active profile rules.
- **complain:** logs warnings for policy-detected actions without blocking them as enforce does; useful for **analyzing/tuning policies** in authorized test environments.
- **unconfined:** the process is not constrained by an AppArmor profile in that manner.

**Never switch a production container's profile from enforce to complain just to silence errors.** Complain mode belongs on test nodes when the platform team is profiling behavior after risk review. Moreover, the **node-side profile mode** is distinct from Kubernetes `appArmorProfile.type`; never assume `type: RuntimeDefault` specifies how the kernel enforces rules without checking the node/runtime.

### 3.6. AppArmor Profiles Must Be Distributed and Loaded on Nodes

When a Pod requests:

~~~yaml
securityContext:
  appArmorProfile:
    type: Localhost
    localhostProfile: approved-web-profile
~~~

declaring the name in the Pod spec **does not load the profile into the kernel**. The platform team must package and deploy AppArmor policies via node images or controlled automation, load them properly, and ensure every eligible node runs the **right version**. If the scheduler places the Pod onto a node missing the profile, container startup may fail depending on runtime behavior.

Host-level commands the **node platform team** might run via approved operational channels:

~~~bash
# ONLY on an admin-authorized Linux node shell, NOT inside a lab Pod
sudo aa-status
sudo apparmor_status
~~~

These tools might not be installed, or only one command may exist on a given distribution. **Do not ask learners to SSH into production nodes** to complete this lesson, and never run `apparmor_parser` or alter node profiles outside change review.

### 3.7. Path-Based Profiles and Container Filesystems

An app may need to read `/app/config/config.yaml`, write to `/tmp`, execute binaries from `/usr/bin`, and open network sockets. AppArmor policies express permitted paths and modes accordingly. However, container mounts alter the filesystem view, and host paths differ from in-container paths; policies must be validated **in the actual runtime mount namespace context**.

If a Pod mounts an `emptyDir` at `/work`, permissive Unix permissions are not enough if the AppArmor profile blocks writes. Conversely, AppArmor allowing writes will not bypass a read-only mount or restrictive file mode/UID/GID. Investigate denials layer by layer.

## 4. SELinux: Mandatory Access Control Based on Security Labels

SELinux is a Linux Security Module using process and object **security contexts** to adjudicate access. A context typically includes user, role, type, and level components; in container environments, **type/domain** and **MCS labels** help isolate processes and volumes according to distro/runtime policy.

~~~text
Illustrative context example (actual values depend on node policy):

  system_u:system_r:container_t:s0:c123,c456
  └ user ─┘└─ role ─┘└ type ┘└── level/MCS ──┘

Process type: container_t
File type:    container_file_t (illustrative)

Policy asks:
  Is this process domain allowed to read/write/execute an object
  with this security context?
~~~

**Never hardcode assumptions that every container uses `container_t` or every volume uses `container_file_t`.** Exact contexts and rules vary by Linux distro, SELinux container policy, runtime, mount options, node security baseline, and platform implementation. Examples only illustrate the structure.

### 4.1. SELinux Differs from Unix Ownership

Suppose:

~~~text
File /data/report.db:
  owner UID=10001, group=10001
  mode=0660
  SELinux label=type_A

Process:
  UID=10001, group=10001
  SELinux domain=type_B
~~~

Unix DAC may **permit** the UID/GID to read and write the file, while SELinux policy **denies** it because `type_B` cannot access `type_A`. The reverse is also true: SELinux permission does not bypass Unix permissions, read-only mounts, or filesystem ACLs.

**`fsGroup`, `runAsUser`, and `seLinuxOptions` operate on separate layers.** If a Pod cannot write to a PVC, repeatedly changing UID or `fsGroup` will not resolve an SELinux AVC denial.

### 4.2. Enforcing, Permissive, and Disabled

| Node SELinux State | General Meaning | Consequence |
| --- | --- | --- |
| **Enforcing** | SELinux policy is enforced; disallowed actions fail | Strongest control; label/policy mismatches can block Pod startup or file access |
| **Permissive** | SELinux logs AVC denials without blocking operations under policy | Useful for investigation/policy rollout; **not equivalent to enforcing** |
| **Disabled** | SELinux confinement is inactive | Do not expect `seLinuxOptions` to protect runtime like an enforcing node |

These states belong to the **node's SELinux configuration**, not Kubernetes `seLinuxOptions` values. Do not confuse `seLinuxOptions.type: ...` with `Enforcing`/`Permissive`.

Disabling SELinux or switching an entire node to Permissive just to "get a Pod running again" weakens isolation for all other workloads on that node. **Never advise doing this on production clusters**; work with storage/platform teams to fix labels or policies properly.

### 4.3. Configuring SELinux in Kubernetes

Kubernetes provides `securityContext.seLinuxOptions`, structurally shown as:

~~~yaml
# Illustrative Pod spec excerpt; use only when platform approves type/level
spec:
  securityContext:
    seLinuxOptions:
      type: approved_container_type
      level: "s0:c123,c456"
~~~

**`approved_container_type` is a placeholder, not a real SELinux type.** Never apply this snippet blindly on an enforcing node: the runtime may report an invalid or unsupported security context or reject the container/volume. The platform team must confirm exact types, roles, users, levels, `container-selinux` policy, and access rules for your version.

Fields in `seLinuxOptions` can include:

| Field | Function | Warning |
| --- | --- | --- |
| `user` | SELinux user in context | Not the Unix UID of `runAsUser` |
| `role` | SELinux role | Not a Kubernetes RoleBinding or app role |
| `type` | Intended process type/domain | Must be permitted by policy; does not invent privileges |
| `level` | Sensitivity/MCS/MLS level | Never fabricate categories to rebind shared volumes |

Do not assume changing `type` alone lets an app read any PVC. For most workloads, **letting the runtime/container SELinux policy assign defaults is safer** than arbitrary overrides.

### 4.4. SELinux Labels and PVC/CSI Volumes

SELinux directly affects volume mounts:

~~~mermaid
flowchart LR
    P["Pod process<br/>SELinux context A"] --> K["Kernel SELinux policy"]
    K --> V["Mount/PVC files<br/>SELinux context B"]
    V --> R["Allow / AVC denial"]
    C["CSI driver / kubelet / container runtime"] -.->|"mount options, labeling / relabeling<br/>where supported"| V
~~~

Some CSI drivers and backends support SELinux mount labeling and relabeling/mount options depending on Kubernetes version and feature support. Details such as **recursive relabel vs. mount-level labels**, access modes, SELinux context ownership, and mount sharing vary by cluster and driver.

Key points:

- **A `Bound` PVC does not mean SELinux allows the app to read/write it**; process/file labels and policy still govern access.
- **`fsGroup` does not replace SELinux relabeling**; they enforce permissions at separate layers.
- Sharing a volume across multiple Pods with different SELinux categories can trigger conflicts or denials depending on CSI/runtime mount labeling.
- Existing backend data retained across migrations or restores from another cluster may carry incompatible labels.
- Running `chcon -R` or `restorecon -R` blindly on PVCs or host paths can break access or expose data across Pods, especially on large volumes.
- Storage/relabel policies belong to platform/storage teams; run relabeling only with planning, backups, and full awareness of multi-attach and topology.

### 4.5. Why Unix chmod Does Not Fix an AVC Denial

If host logs show:

~~~text
type=AVC ... denied { write } ...
scontext=...:container_t:...
tcontext=...:some_type:...
tclass=file
~~~

then the issue may be **SELinux MAC**. Running `chmod 777` on the file will not force SELinux to allow writes, while needlessly loosening Unix permissions. The right fix is inspecting process/file contexts, policy, mount labels, and whether the workload is accessing the intended approved volume.

**Never treat `setenforce 0` or disabling SELinux on a node as a routine "debugging trick."** In production, engage the node/SELinux operations team through change approval.

## 5. Comparing Seccomp, AppArmor, and SELinux

| Criterion | **Seccomp** | **AppArmor** | **SELinux** |
| --- | --- | --- | --- |
| Nature | Linux syscall filter using seccomp-BPF | Linux Security Module, profile-based | Linux Security Module, label-based MAC |
| Decision scope | Syscall numbers and select syscall arguments | Process actions per profile, often path-oriented | Subject/object security contexts and rules |
| File path/label semantics | Not a general file path policy | Uses paths and permissions per profile | Uses security labels/types/levels |
| Kubernetes field | `seccompProfile` | `appArmorProfile` on supported versions; legacy annotations in older clusters | `seLinuxOptions` |
| Kubernetes types | `RuntimeDefault`, `Localhost`, `Unconfined` | `RuntimeDefault`, `Localhost`, `Unconfined` | `user`, `role`, `type`, `level`; no `RuntimeDefault` type |
| Policy source | Runtime profile or seccomp file on node | Runtime default or profile loaded on node | SELinux policy/contexts on node |
| Node checks | Kernel/runtime seccomp support, seccomp root/profile | AppArmor LSM + loaded profiles | SELinux enabled/enforcing + policies/labels |
| Denial symptoms | `EPERM`, `SIGSYS`, or action-specific | AppArmor denial/audit logs | AVC denials, audit records |
| Restricted PSA compatible? | `RuntimeDefault`/`Localhost`, never `Unconfined` | Suitable `RuntimeDefault`/`Localhost`; schema/version dependent | Only types/options allowed by Pod Security policy |
| Best suited for | Shrinking syscall attack surface | Constraining process access via profiles | Enforcing domain/type and volume label isolation |
| Does not replace | LSMs, file permissions, RBAC, app AuthZ | Seccomp syscall filters, RBAC | Unix DAC, Seccomp, app AuthZ |
| Rollout risks | App/native library needs a blocked syscall | Missing local profile or overly strict path rules | Label mismatch, AVCs, volume relabel conflicts |

**Do not try to force all three onto every node at all costs.** One distro uses enforcing SELinux without AppArmor; another relies on AppArmor; Seccomp may operate independently. Match configurations and validation to what the platform actually supports.

### 5.1. Can Multiple LSMs Be Used Together?

**Stacking multiple Linux Security Modules** depends on kernel configuration, distribution, and supported LSM stacking capabilities; **never assume AppArmor and SELinux simultaneously enforce together** on every node. Seccomp is a syscall filter separate from LSMs and typically runs alongside whichever LSM is active.

On managed security platforms, the platform team should publish a **supported security profiles matrix** per node pool instead of letting app teams guess from OS names.

### 5.2. Never Judge Strength by Mechanism Name Alone

An `Unconfined` AppArmor profile offers none of the protection of a tightly enforced profile; a `Permissive` SELinux node does not block violations like `Enforcing`; a flawed `Localhost` Seccomp profile can break apps; and `RuntimeDefault` varies across CRIs. **Real protection comes from actual policy rules, enforcement state, and verification**, not merely the name of a mechanism.

## 6. Kubernetes Syntax: Pod Level, Container Level, and API Versions

In modern Kubernetes versions, both Seccomp and AppArmor structured fields can appear at **Pod-level or container-level `securityContext`**:

~~~yaml
# STRUCTURAL REFERENCE for reading; not a standalone production manifest
apiVersion: v1
kind: Pod
metadata:
  name: workload-hardening-illustration
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
    appArmorProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

**Apply this pattern only when your cluster supports structured `appArmorProfile` and nodes support it.** Never use `appArmorProfile` on Windows nodes or clusters lacking that API field; `kubectl apply` may reject it or behave according to field validation settings.

### 6.1. Container-Level Overrides Must Be Reviewed Per Container

~~~yaml
# YAML EXCERPT, NOT standalone
spec:
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      securityContext:
        seccompProfile:
          type: RuntimeDefault
    - name: debug-helper
      securityContext:
        seccompProfile:
          type: Unconfined
~~~

The `debug-helper` container **overrides the Pod-level profile** and no longer shares `app`'s seccomp confinement. Never conclude "the Pod is secure because `spec.securityContext` sets `RuntimeDefault`" if a container overrides it more permissively. Properly enforced Pod Security Restricted will reject the `Unconfined` override.

Similarly with AppArmor, container-level profiles override Pod-level defaults. With `seLinuxOptions`, when setting container-specific contexts, verify compatibility, precedence, and platform policy rather than assigning arbitrary labels.

### 6.2. Pod Security Admission (PSA) and Pod Security Standards (PSS)

Pod Security Admission applies policy levels—**Privileged**, **Baseline**, **Restricted**—via namespace labels in `enforce`, `warn`, and `audit` modes. Platform teams configure and govern these labels; **namespace owners should not remove Restricted labels to bypass labs**.

Example for reading current labels:

~~~bash
kubectl get namespace TEN_NAMESPACE --show-labels
kubectl get namespace TEN_NAMESPACE -o yaml
~~~

`Restricted` generally requires:

- No `privileged`, no arbitrary privilege escalation.
- Non-root execution under applicable rules.
- Dropping capabilities (adding only PSS-permitted capabilities when truly required).
- Permitted volume types only.
- Valid Seccomp profile, forbidding `Unconfined` under Restricted.
- No explicit AppArmor `Unconfined`, and SELinux options restricted to PSS-permitted values **per specific PSS version**.

**PSS validates the Pod spec; it does not prove profiles are actually loaded and enforced on every node.** A Pod admitted by PSA can still fail at runtime if a node lacks an AppArmor profile or has incompatible CSI SELinux labels.

### 6.3. Schema Preflight Commands

~~~bash
kubectl config current-context
kubectl version --client
kubectl explain pod.spec.securityContext.seccompProfile --api-version=v1
kubectl explain pod.spec.containers.securityContext.seccompProfile --api-version=v1
kubectl explain pod.spec.securityContext.appArmorProfile --api-version=v1
kubectl explain pod.spec.securityContext.seLinuxOptions --api-version=v1
~~~

`kubectl api-resources --api-group=v1` is not a reliable standalone way to inspect core Pod schema because the core API group uses an empty string in discovery; **rely on `kubectl explain` and actual API schemas**. If an explain path fails, check your cluster server version and platform documentation; **never copy newer-version fields onto older clusters without checking**.

### 6.4. Linux Kernel Features and Pod API Schema Are Two Separate Layers

The API server may accept `appArmorProfile: RuntimeDefault` or `seccompProfile: RuntimeDefault` because the schema supports them, yet the **scheduled node** is where the container runtime enforces the policy. Valid API acceptance **does not guarantee backend runtime support**; check node images, CRI, LSMs, and profile distribution.

## 7. Hardening Controls That Should Accompany Profiles

Evaluate `securityContext` holistically:

~~~yaml
# Illustrative CONTAINER spec excerpt; mount writable paths if the app needs them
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
~~~

| Field / Mechanism | Purpose | Interaction with Profiles |
| --- | --- | --- |
| `runAsNonRoot` / `runAsUser` | Restricts Unix identity in container | Does not replace MAC/seccomp |
| `allowPrivilegeEscalation: false` | Sets Linux `no-new-privileges` when supported | Complements seccomp/LSMs; does not block all actions |
| `capabilities.drop: ["ALL"]` | Drops unnecessary Linux capabilities | Syscalls allowed by seccomp still fail kernel capability checks if dropped |
| `readOnlyRootFilesystem: true` | Prevents writes to read-only root filesystem | AppArmor/SELinux write rules cannot bypass a read-only mount |
| `automountServiceAccountToken: false` | Prevents mounting API token if unneeded | Shrinks blast radius if process is compromised |
| `resources.requests/limits` | Controls scheduling, CPU/memory, node pressure | Does not replace security profiles |
| `NetworkPolicy` | Constrains L3/L4 traffic where CNI supports it | Does not replace LSMs or AppArmor socket rules |
| `Pod Security Admission` | Blocks non-compliant Pod specs | Does not test runtime behavior |

**`allowPrivilegeEscalation: false` does not provide expected behavior in special cases** such as `privileged` containers or configurations granting broad capabilities like `CAP_SYS_ADMIN`. Never use that as an excuse to grant `privileged` or `CAP_SYS_ADMIN`.

### 7.1. High Risk: Privileged Mode and Host Namespaces

If a Pod uses:

~~~yaml
# Illustrative ANTI-PATTERN, DO NOT apply
securityContext:
  privileged: true
~~~

the runtime may disable or substantially weaken confinement mechanisms on privileged containers while expanding device, mount, and capability exposure. Never treat a Seccomp/AppArmor/SELinux profile on the same Pod as "compensating" for `privileged: true`.

With `hostPID`, `hostNetwork`, `hostIPC`, or sensitive `hostPath`, isolation boundaries and node impact differ drastically from normal Pods. Require Pod Security policies and security review before granting them.

### 7.2. ServiceAccount Controls Do Not Replace Seccomp

A Pod with no ServiceAccount token mounted can still suffer native code vulnerabilities and attempt dangerous syscalls. Conversely, a Pod with `RuntimeDefault` seccomp bound to a `cluster-admin` ServiceAccount risks API server compromise if its token leaks. **Harden both Linux runtime boundaries and Kubernetes API permissions.**

### 7.3. Application File Permissions Still Matter

If a Java app needs temporary files, mount a narrow `emptyDir` with `sizeLimit`, non-root UID, and `fsGroup` as appropriate. `readOnlyRootFilesystem` + Seccomp will not create a writable `/tmp`; an app failing with `Read-only file system` is missing a volume mount, not being blocked by Seccomp.

With enforcing SELinux, files must also carry compatible labels. With `Localhost` AppArmor, the profile must permit the mounted path the app writes to. Never resolve either by running `chmod 777` or disabling profiles across a node.

## 8. Platform Preflight Before Choosing Policies

There is no single cluster-wide answer to "does this cluster use AppArmor or SELinux?" when a cluster spans **multiple node pools**, OS images, or container runtimes. Inspect the **nodes eligible to run your workload** and verify platform guarantees.

### 8.1. Mandatory Checklist of Questions

1. What Kubernetes server version and Pod API schema are supported?
2. Are target node pools running Linux or Windows?
3. Does the Linux kernel support and enable Seccomp filters?
4. Which container runtime (`containerd`, `CRI-O`, or other) and version is deployed?
5. What do `RuntimeDefault` Seccomp/AppArmor profiles cover on that runtime, and can they change on node upgrades?
6. Is the AppArmor LSM enabled, and which local profiles are loaded?
7. Is SELinux `Enforcing`, `Permissive`, or `Disabled`, and how is container SELinux policy installed?
8. Do CSI/PV/backing filesystems support expected SELinux labels and mount options?
9. Does the namespace enforce PSS `Baseline`/`Restricted` via PSA or another policy engine?
10. Can the Pod move across nodes during scaling, drains, rollouts, node autoscaling, or failures?
11. Who manages distribution, rotation, and rollback of node-level profiles, and is there a verified inventory?
12. Does the app use specific native/JVM libraries, filesystem paths, syscalls, sidecars, or init containers?

### 8.2. Read-Only Kubernetes API Commands

~~~bash
kubectl config current-context
kubectl version
kubectl get nodes -o wide
kubectl get nodes -L kubernetes.io/os -L kubernetes.io/arch
kubectl get namespace TEN_NAMESPACE --show-labels
kubectl get namespace TEN_NAMESPACE -o yaml
~~~

Commands to inspect node metadata when RBAC permits:

~~~bash
kubectl get node TEN_NODE \
  -o jsonpath='{.status.nodeInfo.operatingSystem}{"\n"}'
kubectl get node TEN_NODE \
  -o jsonpath='{.status.nodeInfo.containerRuntimeVersion}{"\n"}'
kubectl get node TEN_NODE \
  -o jsonpath='{.status.nodeInfo.kernelVersion}{"\n"}'
kubectl get node TEN_NODE \
  -o jsonpath='{.status.nodeInfo.osImage}{"\n"}'
~~~

**These report metadata, not direct confirmation that AppArmor or SELinux is enforcing.** If `kubectl get node` is denied by RBAC, record `BLOCKED: insufficient read permissions` and ask the platform team for the information; never request `cluster-admin` for learning purposes.

### 8.3. Checking API Server Field Support

~~~bash
kubectl explain pod.spec.securityContext.seccompProfile --api-version=v1
kubectl explain pod.spec.containers.securityContext.seccompProfile --api-version=v1
kubectl explain pod.spec.securityContext.appArmorProfile --api-version=v1
kubectl explain pod.spec.containers.securityContext.appArmorProfile --api-version=v1
kubectl explain pod.spec.securityContext.seLinuxOptions --api-version=v1
~~~

If `appArmorProfile` is missing from your cluster schema, do not copy structured manifests there and ignore the errors. Check version documentation and legacy annotation policies if supported by the platform.

### 8.4. Host-Level Validation Belongs to the Platform Team

To verify actual LSM enforcement, platform teams can inspect **authorized nodes**:

~~~bash
# ONLY example commands for platform teams on authorized Linux nodes
cat /sys/kernel/security/lsm
sudo aa-status
getenforce
sestatus
~~~

Not every distribution provides all of these commands. `/sys/kernel/security/lsm` may be unreadable if `securityfs` is unmounted or restricted, and output still requires kernel config context. `getenforce`/`sestatus` exist only when SELinux utilities are installed. **Never run commands on production nodes without authorization**; learners can rely on capability reports published by the platform team.

### 8.5. Preflight Requires Two Types of Evidence

| Evidence | Confirms | Does Not Confirm |
| --- | --- | --- |
| API schema accepts `seccompProfile` | Kubernetes recognizes the Seccomp field | The runtime actually applied the profile |
| Node `operatingSystem: linux` | Workload matches Linux OS | AppArmor/SELinux is enabled |
| Pod `Running` | Container runtime started the container | Every intended syscall/path is blocked |
| `/proc/self/status` shows `Seccomp: 2` | Observed process is in seccomp filter mode | Exact filter rules, profile source, or all processes |
| `/proc/self/attr/current` shows profile/context | One LSM-related label/profile on the process per node | Complete policy or cluster-wide enforcement |
| AppArmor host `aa-status` | Profiles loaded/active on that node | Profiles exist across all node pools |
| SELinux `getenforce` | Enforcing/permissive/disabled state on that node | Exact labels on every PVC/Pod |
| Runtime logs/Events | Container/profile/mount errors | Root cause if host audit logs are unavailable |

**Never reduce preflight to a single `kubectl get pods`.** Always know where policies are enforced.

## 9. Baseline Lab: Running a Non-Root Pod with Seccomp RuntimeDefault

This lab intentionally **creates no custom Seccomp/AppArmor policies, needs no `privileged`/`hostPath`, modifies no node configuration, and invokes no forbidden syscalls**. You will launch a simple Pod with `seccompProfile: RuntimeDefault` and standard hardening flags, then inspect process metadata inside the container. We will also distinguish **manifest**, **runtime behavior**, and **application outcome**.

### 9.1. Safety Conditions

- Run only on a test cluster or dedicated namespace approved by the platform team.
- Requires Linux nodes supporting Seccomp `RuntimeDefault` via CRI/kubelet.
- Requires permissions to create/read/delete Pods (and ConfigMaps if needed), read logs, and `exec` inside the **lab namespace**.
- `busybox:1.36` or an approved internal mirror image is permitted.
- Namespace contains no real data and no PVCs or Secrets to preserve.
- If admission policy is stricter than the manifest, comply with the policy; never strip PSA labels to force the lab to run.
- Never run `strace`, `perf`, `unshare`, `mount`, `bpf`, or syscall fuzzers to "test blocks" on shared nodes.

Preflight:

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get namespace workload-security-lab
~~~

If `workload-security-lab` already exists and is not yours, **do not use or delete it**. Choose your own namespace name and update both YAML and commands consistently.

Create the namespace only when approved:

~~~bash
kubectl create namespace workload-security-lab
kubectl auth can-i create pods -n workload-security-lab
kubectl auth can-i get pods -n workload-security-lab
kubectl auth can-i get pods/log -n workload-security-lab
kubectl auth can-i create pods/exec -n workload-security-lab
kubectl auth can-i delete pods -n workload-security-lab
kubectl get namespace workload-security-lab --show-labels
~~~

**If permissions are missing**, record `BLOCKED: lab RBAC insufficient`. Never grant yourself a `ClusterRoleBinding`, modify Pod Security labels on shared namespaces, or launch privileged debug Pods.

### 9.2. Safe Observation Pod Manifest

Save `seccomp-runtime-demo.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: seccomp-runtime-demo
  namespace: workload-security-lab
  labels:
    app: workload-security-demo
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  terminationGracePeriodSeconds: 10
  nodeSelector:
    kubernetes.io/os: linux
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: observer
      image: busybox:1.36
      command: ["/bin/sh", "-ec"]
      args:
        - |
          echo "POD_STARTED"
          id
          echo "RUNTIME_PROFILE_INSPECTION"
          grep '^Seccomp:' /proc/self/status || true
          grep '^Seccomp_filters:' /proc/self/status || true
          echo "VOLUME_WRITE_TEST"
          printf 'demo-only\n' > /work/result.txt
          cat /work/result.txt
          echo "DONE_OBSERVING"
          sleep 3600
      volumeMounts:
        - name: work
          mountPath: /work
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
          ephemeral-storage: 16Mi
        limits:
          memory: 64Mi
          ephemeral-storage: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
  volumes:
    - name: work
      emptyDir:
        sizeLimit: 16Mi
~~~

Explanation:

1. `nodeSelector: kubernetes.io/os: linux` prevents scheduling on Windows nodes; **it does not verify Seccomp runtime support itself**.
2. `seccompProfile: RuntimeDefault` requests the runtime's default profile.
3. `runAsUser: 10001` and `runAsNonRoot: true` enforce non-root execution.
4. `allowPrivilegeEscalation: false` and dropping all capabilities reduce privileges without replacing Seccomp.
5. `readOnlyRootFilesystem: true` blocks writes to the image layer; `/work` mounts a small writable `emptyDir` to confirm app writes succeed in permitted space.
6. `automountServiceAccountToken: false` omits unneeded kube-apiserver tokens.
7. `/proc/self/status` is **read-only** for observing mode/filter count, revealing no tokens or sensitive content.
8. No PVCs, no `hostPath`, and no network ingress required.
9. `restartPolicy: Never` preserves failures if any occur instead of looping restarts, though it does not limit Pod recreation by higher controllers (none are used here).

If `busybox:1.36` lacks expected utilities or fails an image policy in your environment, swap in an approved lab image. Never remove `allowPrivilegeEscalation` or add `privileged` just to satisfy a policy.

### 9.3. Apply and Inspect the Pod

~~~bash
kubectl apply -f seccomp-runtime-demo.yaml
kubectl -n workload-security-lab get pod seccomp-runtime-demo -o wide
kubectl -n workload-security-lab describe pod seccomp-runtime-demo
kubectl -n workload-security-lab wait \
  --for=condition=Ready pod/seccomp-runtime-demo --timeout=120s
~~~

Inspect logs and spec:

~~~bash
kubectl -n workload-security-lab logs seccomp-runtime-demo -c observer
kubectl -n workload-security-lab get pod seccomp-runtime-demo \
  -o jsonpath='{.spec.securityContext.seccompProfile.type}{"\n"}'
kubectl -n workload-security-lab get pod seccomp-runtime-demo \
  -o jsonpath='{.spec.containers[0].securityContext.allowPrivilegeEscalation}{"\n"}'
~~~

Expected output:

~~~text
POD_STARTED
uid=10001(...) gid=10001(...)
RUNTIME_PROFILE_INSPECTION
Seccomp:    2
Seccomp_filters: 1 or another number if exposed by the kernel
VOLUME_WRITE_TEST
demo-only
DONE_OBSERVING
~~~

**Do not treat a specific filter count as a rigid PASS criterion.** Kernels and runtimes may stack multiple filters, and the `grep` process itself may differ slightly from the main process; values depend on kernel/version. `Seccomp: 2` indicates **filter mode**, yet **does not specify exact filter rules, policy origin, or guarantee uniformity across child processes**.

If `Seccomp: 0` or the field is absent when `RuntimeDefault` was expected, investigate runtime/kernel/Pod status rather than marking PASS. If the Pod fails to start, read Events and ask the platform team to confirm seccomp support.

### 9.4. Inspect Inside via Exec Without Risky Operations

~~~bash
kubectl -n workload-security-lab exec seccomp-runtime-demo -c observer -- \
  sh -c 'id; grep "^Seccomp" /proc/self/status; cat /work/result.txt'
kubectl -n workload-security-lab exec seccomp-runtime-demo -c observer -- \
  sh -c 'grep "^NoNewPrivs:" /proc/self/status || true'
~~~

Seeing `NoNewPrivs: 1` confirms a valuable process hardening attribute. **Not every kernel exposes identical fields**, and it does not substitute for runtime profile verification or real attack-surface testing. Remember `kubectl exec` spawns a new process, so `/proc/self/status` reflects **the exec'd process**.

Kubernetes `pods/exec` RBAC is sensitive; run it only on your lab Pod. If you lack permission, skip this step and rely on Pod logs rather than requesting broad RBAC.

### 9.5. Distinguish Filesystem Errors from Profile Errors

The manifest sets `readOnlyRootFilesystem: true` and mounts an `emptyDir` at `/work`. Therefore:

~~~text
/work/result.txt:
  File created inside writable volume → expected to succeed.

/tmp/somefile:
  No matching writable mount → expected Read-only file system error
  if the root filesystem forbids writes.
~~~

If a Java app needs `java.io.tmpdir`, mount an `emptyDir` at `/tmp` with appropriate permissions and limits; that is a filesystem mount issue. **Never disable Seccomp because you saw `Read-only file system`.**

### 9.6. Results Matrix

| Observation | Expectation | Interpretation |
| --- | --- | --- |
| Pod accepted by API | Yes if admission permits | Valid schema; does not prove runtime |
| Pod Running/Ready | Yes if runtime supports profile and image works | Container started |
| `spec.securityContext.seccompProfile.type` | `RuntimeDefault` | Desired configuration set properly |
| Process shows `Seccomp: 2` | Typical for Linux seccomp filter | Filter mode active; does not prove exact rules |
| `/work/result.txt` | Contains dummy text `demo-only` | Writable volume works |
| `readOnlyRootFilesystem` | `true` | Root filesystem non-writable per runtime |
| `allowPrivilegeEscalation` | `false` | Desired container hardening |
| ServiceAccount token | Not auto-mounted per Pod spec | Reduced credential exposure |
| Host filesystem / node profiles | **Untouched** | Lab needs no node privileges |

**Lab PASS:** Pod runs with `RuntimeDefault`/non-root settings, `emptyDir` write check succeeds, process metadata matches, and no node configuration was modified. If the cluster lacks Seccomp support, record `BLOCKED: node/runtime Seccomp unavailable` instead of disabling the profile to force a PASS.

## 10. Optional AppArmor Branch: Only When Confirmed Supported by Platform

This branch is **optional** and **must not run on nodes unverified for AppArmor**. The goal is testing a structured `appArmorProfile: RuntimeDefault` manifest and observing the container—**never creating custom profiles or modifying nodes**.

### 10.1. AppArmor-Specific Preflight

- API server supports `appArmorProfile` in Pod `securityContext`.
- Linux nodes in the test pool have the AppArmor LSM enabled.
- Container runtime supports `RuntimeDefault` AppArmor.
- Namespace/admission policies allow this configuration.
- Platform guarantees the Pod schedules onto compatible nodes or a uniform node pool.
- A node administrator is available to inspect host logs if container startup fails.

If any prerequisite is unconfirmed: **SKIP: AppArmor capability not confirmed**. Never assume AppArmor is active merely because the YAML field exists.

### 10.2. AppArmor Test Manifest

Save `apparmor-runtime-demo.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: apparmor-runtime-demo
  namespace: workload-security-lab
  labels:
    app: apparmor-runtime-demo
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  nodeSelector:
    kubernetes.io/os: linux
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
    appArmorProfile:
      type: RuntimeDefault
  containers:
    - name: observer
      image: busybox:1.36
      command:
        - /bin/sh
        - -ec
      args:
        - |
          echo "APPARMOR_PROFILE_INSPECTION"
          if [ -r /proc/self/attr/current ]; then
            cat /proc/self/attr/current
          else
            echo "NO_READABLE_LSM_CONTEXT"
          fi
          sleep 3600
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

Default AppArmor profiles vary across runtimes; `/proc/self/attr/current` reports the current LSM process attribute **per kernel/configuration**, not a stable API detailing every AppArmor rule. Output varies across AppArmor/LSM setups. The platform team confirms host profile state using host admin tools.

~~~bash
kubectl apply -f apparmor-runtime-demo.yaml
kubectl -n workload-security-lab get pod apparmor-runtime-demo -o wide
kubectl -n workload-security-lab describe pod apparmor-runtime-demo
kubectl -n workload-security-lab logs apparmor-runtime-demo -c observer
~~~

If the API server rejects `appArmorProfile` or the container fails to start due to AppArmor support, record **BLOCKED/SKIPPED** and hand off to the platform team. **Never switch to `Unconfined` and claim you tested AppArmor.** A Pod running `Unconfined` demonstrates zero AppArmor confinement.

### 10.3. Observe Profiles Only, Do Not Probe Host Files

Never try reading host files, mounting `/etc/shadow` or node filesystems, or granting `CAP_SYS_ADMIN` to test AppArmor. Testing explicit policy denials requires **dummy profiles and target files on a platform-managed test node** with dedicated auditing and rollback—never in production.

## 11. Optional SELinux Branch: Inspect Labels Without Altering Policies

This branch applies when the cluster runs **SELinux Enforcing** Linux nodes and the platform team has documented container policy/label management. To avoid unverified CSI/volume context dependencies, this lab **does not ask you to set custom `seLinuxOptions`**. Instead, inspect labels and process context from available read-only sources if permitted.

### 11.1. What You Must Know First

1. Is the node SELinux state `Enforcing`, `Permissive`, or `Disabled`?
2. What default context/type does the runtime assign to container processes?
3. Do storage volumes use SELinux mount labeling/relabeling, and what does the driver support?
4. Do the distro/kernel and K8s/CSI versions have known bugs or limitations in organizational policy?
5. Are there rules for multi-Pod shared PVCs and SELinux categories?
6. Is there a platform-managed channel to inspect AVC logs?

If any of these are missing, **SKIP: SELinux state/policy unknown**. Never run `setenforce`, `semanage`, `chcon`, or `restorecon` on hosts or PVCs.

### 11.2. Read-Only Inspection Without Arbitrary Labeling

If the lab Pod `seccomp-runtime-demo` is running on an SELinux node, you may check:

~~~bash
kubectl -n workload-security-lab get pod seccomp-runtime-demo -o wide
kubectl -n workload-security-lab exec seccomp-runtime-demo -c observer -- \
  sh -c 'if [ -r /proc/self/attr/current ]; then cat /proc/self/attr/current; else echo unavailable; fi'
~~~

**This value may come from a different active LSM depending on the node**; do not assume `SELinux` from the file output alone if multiple LSMs exist. Verify SELinux state/context using platform-provided node details.

Platform admins can inspect host logs per policy:

~~~bash
# ONLY example for Linux SELinux node admins, NOT run inside a lab Pod
getenforce
sestatus
sudo ausearch -m AVC -ts recent
~~~

AVC logs can reveal paths, labels, process names, or sensitive details from other workloads. Never paste raw audit logs into public channels; filter strictly by timestamp, Pod/node, and incident ID.

### 11.3. Never Create Real PVCs Just to Trigger Label Errors

SELinux volume labeling sits at the intersection of **process context**, **filesystem labels**, and **CSI/runtime mount behavior**. Never create data volumes or privileged Pods with fake labels just to trigger AVCs in a shared cluster. When testing is required, storage/platform teams prepare an isolated lab PVC with reviewed policy, dummy data, snapshots/backups, and revert procedures.

**A valid outcome for the SELinux branch is an assessment of node capabilities and labels**, not necessarily reproducing a denial. The goal is understanding why valid Unix file modes can still be denied by SELinux, not corrupting data volumes to force errors.

## 12. Multi-Node Workloads: Compatibility Is Not a Minor Detail

A multi-replica Deployment spreads Pods across multiple nodes. During node pool autoscaling, drains, upgrades, or failures, new Pods may land on **different nodes**. For custom security profiles, nodes may not be uniform.

### 12.1. Example of Heterogeneous Profile Support

~~~text
Cluster with two node pools:

Pool A:
  Linux + containerd
  Seccomp RuntimeDefault: verified
  AppArmor: enabled; profile "web-confined-v1" loaded
  SELinux: inactive per platform baseline

Pool B:
  Linux + different runtime
  Seccomp RuntimeDefault: verified
  AppArmor: missing expected local profile
  SELinux: Enforcing under separate policy

Pod:
  appArmorProfile: Localhost
  localhostProfile: web-confined-v1

Scheduler places Pod onto Pool B
  → container startup can fail due to missing profile.
~~~

**The scheduler does not automatically know which local profiles are loaded on each node** solely from `appArmorProfile.localhostProfile` or `seccompProfile.localhostProfile`. Do not expect Kubernetes to avoid incompatible nodes unless scheduling constraints and platform integration explicitly enforce it.

### 12.2. Distribute Profiles as Versioned Node Capabilities

The platform team should manage:

- Node image/AMI, host OS, and kernel version.
- CRI/runtime version and default Seccomp profile version.
- AppArmor local profile names, hashes, and loaded state.
- Seccomp `Localhost` JSON file paths, hashes, and kubelet/runtime read permissions.
- SELinux policy modules, enforcing state, context ranges, and CSI support.
- Platform-managed node labels, taints/tolerations, or dedicated pools reflecting **verified** capabilities (never user-editable).
- DaemonSets or node configuration automation for profile distribution if permitted, with narrow privileges and an update plan.
- Upgrade and rollback testing whenever kernel, CRI, Kubernetes, or CSI versions change.

**This lesson does not recommend privileged DaemonSets copying profiles to `hostPath`**; that requires a dedicated platform threat model and deployment pipeline.

### 12.3. Node Labels Are Useful Only When Trustworthy

If the platform labels a node pool:

~~~yaml
# Label value is purely illustrative; must be managed by the platform
spec:
  nodeSelector:
    kubernetes.io/os: linux
    security.example.invalid/apparmor-web-v1: "ready"
~~~

this constraint helps keep the scheduler away from unsupported nodes. However, this label name **is only an example** and does not exist built-in in Kubernetes. Before relying on it, ensure:

1. Labels are applied by **trusted automation** after verifying the profile.
2. Nodes cannot spoof readiness labels to bypass organizational policy.
3. Every node in that pool carries the exact same profile.
4. When a profile breaks or updates, labels are updated per runbook.
5. Pods have a fallback plan if that node pool loses capacity.

**A node selector governs placement, not syscall or LSM enforcement directly.**

### 12.4. Inspect Init Containers, Sidecars, and Ephemeral Containers

A Pod contains:

~~~text
init container            → prepares config, runs migrations
app container             → serves HTTP/JVM
sidecar                   → collects logs / proxies traffic
ephemeral debug container → inspects when authorized
~~~

Each container may use a different image, capabilities, and syscalls/filesystem paths. If a Pod-level Seccomp or AppArmor profile applies broadly, **an init container or sidecar can fail even when the main app works**. Conversely, container-level overrides can weaken confinement on a sensitive container.

In particular, ephemeral debug containers are not a shortcut around Pod Security or LSMs. Debuggers require permissions such as `pods/ephemeralcontainers` and remain subject to admission policies; never escalate privileges to bypass profile denials.

### 12.5. Custom Profiles Can Prevent Workloads from Becoming Ready

A Java app may run fine under `RuntimeDefault`, yet fail under `Localhost`:

- The JVM needs `mmap`, `mprotect`, `futex`, timer/clone/thread primitives, or syscalls missed in the allowlist.
- DNS clients or TLS libraries need file/socket operations disallowed by AppArmor.
- An init container executes binaries in a path forbidden by the profile.
- Volume SELinux contexts mismatch the process type.
- A CI/CD image update introduces a new native library or code path.

"Successful hardening" must verify **application readiness, business smoke tests, latency/throughput, logs, and security policy enforcement**, not just `kubectl apply` returning exit code 0.

## 13. Promoting Custom Profiles to Production via Staged Rollouts

When moving from `RuntimeDefault` to a `Localhost` Seccomp/AppArmor profile or adjusting SELinux policies, follow a **controlled change workflow** rather than copying manifests straight into production namespaces.

### 13.1. Phase 0 — Platform Inventory

Record:

~~~text
Kubernetes version:
CRI/runtime:
Linux kernel + distribution:
Seccomp supported: yes/no/unknown
AppArmor enabled + profiles: yes/no/unknown
SELinux: enforcing/permissive/disabled/unknown
PSA/PSS:
Capable node pools:
Workload owner:
Application language/native dependencies:
Storage + CSI driver:
Rollback owner:
~~~

Never guess "yes." On managed clusters without node shell access, verify with the cloud provider or platform team.

### 13.2. Phase 1 — `RuntimeDefault` Baseline

1. Select a **stateless canary workload with dummy/disposable data**, readiness probes, and rollback ready.
2. Enable `seccompProfile: RuntimeDefault` on Linux.
3. Pair with `runAsNonRoot`, `drop ALL` caps, `allowPrivilegeEscalation: false`, and RO rootfs if app-compatible.
4. Monitor memory, CPU, exceptions, process exit codes, availability, and security/audit logs.
5. Test deploys, rollouts, evictions, and Pod recreations across eligible nodes.

This provides a stronger starting baseline than `Unconfined`, though it must still be verified by tests.

### 13.3. Phase 2 — Observe Actual Behavior and Threat Model

Gather:

- Syscall behavior of Java/native libraries across realistic scenarios.
- Filesystem paths and mount points needing read/write/execute.
- Actually required capabilities.
- AppArmor policy audit output (using complain mode on authorized test nodes if applicable).
- SELinux AVC logs and label/volume behavior.
- Dependency versions, startup/shutdown paths, and infrequent batch jobs.

**Never collect logs by disabling Seccomp/SELinux on production nodes.** If privileged tracing or profiling tools are required, run them in an isolated environment following security review.

### 13.4. Phase 3 — Create Narrowly Scoped, Versioned Profiles

Track each profile change as a managed artifact:

~~~text
app: payments-api
platform: linux / approved node pool
profile: payments-seccomp-v3.json
profile hash: SHA256 inventoried by pipeline
Kubernetes and CRI compatibility: tested
App image digest: sha256:... (illustrative)
owner: platform security + app team
change ticket: ...
rollback profile: previous approved
~~~

Avoid unversioned names like `profile.json` without ownership. For AppArmor, tie loaded profile names to versions; for SELinux, version policy modules and context mappings similarly.

### 13.5. Phase 4 — Distribute First, Schedule Second

~~~mermaid
flowchart TD
    A["Approve node-level profile artifact"] --> B["Deploy to test node pool"]
    B --> C["Verify profile loaded / policy enforcing"]
    C --> D["Apply trusted capability label<br/>if platform uses labels"]
    D --> E["Run canary Pod with new profile"]
    E --> F{"Readiness, smoke tests, audit OK?"}
    F -->|No| R["Roll back Pod manifest/profile<br/>per runbook"]
    F -->|Yes| G["Gradual rollout across node pools<br/>and applications"]
    G --> H["Monitoring + review"]
~~~

For custom profiles, **never reverse the order** (applying `Localhost` Pods before copying files to nodes), or Pods may schedule onto unready nodes.

### 13.6. Phase 5 — Controlled Canary and Rollback

Monitor:

- Ready replicas, request success/error rates, and latency.
- `CreateContainerConfigError`, `CreateContainerError`, and `CrashLoopBackOff`.
- Kubernetes Pod Events and runtime errors.
- Seccomp syscall denials, AppArmor denials, and SELinux AVCs in available logs.
- `OOMKilled`, CPU throttling, and disk pressure (not necessarily LSM-related).
- Node placement and profile version.

If the canary fails:

1. Halt the rollout; **do not force-delete profiles across all nodes**.
2. Verify whether the denied operation, profile, or node actually caused the failure.
3. If a previous approved profile exists, roll back the **canary workload or node profile** per procedure.
4. Confirm data safety, image version, and Pod readiness.
5. Record the legitimately blocked behavior to update the policy after review.

**Rollback does not mean flipping all Pods to `Unconfined`.** If no safe baseline exists, halt the release and resolve it in staging.

## 14. When an App Is Denied: Classify the Failure Before Fixing

Failures occur at multiple stages:

~~~mermaid
flowchart TD
    START["Pod or app failure"] --> STAGE{"Which stage failed?"}
    STAGE -->|API admission| A["PSA/PSS, validation,<br/>unknown fields, RBAC"]
    STAGE -->|Container create/start| B["CRI, node capability,<br/>missing Localhost profile, SELinux context"]
    STAGE -->|Process running| C["Denied syscall, file labels,<br/>AppArmor rules, Unix DAC"]
    STAGE -->|HTTP service| D["NetworkPolicy, readiness,<br/>app auth, TLS, service"]
    C --> ERR{"What symptom?"}
    ERR -->|EPERM / SIGSYS| S["Seccomp? capabilities? LSM?<br/>check audit/node logs"]
    ERR -->|AVC denial| SE["SELinux policy / label / volume"]
    ERR -->|AppArmor denied| AA["AppArmor loaded profile / rule"]
    ERR -->|Read-only filesystem| RO["Mount flags / writable volume"]
    ERR -->|Permission denied| PERM["UID/GID/DAC + LSM + path context"]
~~~

### 14.1. Read-Only Kubernetes Status Commands

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get pod TEN_POD -o wide
kubectl -n TEN_NAMESPACE describe pod TEN_POD
kubectl -n TEN_NAMESPACE get pod TEN_POD -o yaml
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
kubectl -n TEN_NAMESPACE logs TEN_POD -c TEN_CONTAINER
kubectl -n TEN_NAMESPACE logs TEN_POD -c TEN_CONTAINER --previous
~~~

`logs --previous` is not always populated; it helps only when a prior container instance retained logs. If the container **never started**, application logs will be empty—check Events and platform-side runtime logs.

### 14.2. Distinguishing API Rejection from Runtime Denial

| Stage | Symptom | Likely Layer |
| --- | --- | --- |
| `kubectl apply` rejected | `Forbidden`, violated PodSecurity Restricted, unknown/invalid field | Admission/RBAC/API schema |
| Pod created, container `Waiting` | `CreateContainerConfigError` / `CreateContainerError`, profile unavailable | Node/CRI/AppArmor/Seccomp/SELinux config |
| Pod `Running`, then process exits | Exit code, app error, `CrashLoopBackOff` on restarts | Syscall/file denial or app bug |
| App runs, file access fails | `Permission denied` or AVC | DAC, AppArmor, SELinux, mount |
| App runs, cannot reach service | Connection refused/timeout/HTTP 401 | NetworkPolicy, Service, TLS, app AuthN; do not assume LSM |

Never fix an API admission error by editing SELinux labels, and never fix a syscall denial with a Kubernetes RoleBinding.

### 14.3. Seccomp Symptoms

Common patterns:

~~~text
Application:
  Operation not permitted
  syscall returns EPERM
  Bad system call / SIGSYS

Pod:
  Process exited, may restart

Node:
  Audit/seccomp records if logging pipeline is configured
~~~

**`EPERM` is highly ambiguous**—it can come from capabilities, UID, LSMs, namespaces, or the runtime. To confirm Seccomp:

1. Identify which profile the Pod/container uses.
2. Identify the exact failing syscall or operation if visible.
3. Cross-check node audit/kernel logs where authorized.
4. Verify whether the issue began after a profile, CRI, or kernel image change.
5. Re-test the canary workload with the **previous approved profile** per rollback runbook—never run exploits or disable filters cluster-wide.

Never jump from a JVM `IOException: Permission denied` to "Seccomp blocked `openat`" without corroborating evidence.

### 14.4. AppArmor Symptoms

AppArmor denials appear in host audit or kernel logs depending on distro. Illustrative log:

~~~text
apparmor="DENIED" operation="open" profile="web-confined-v1"
name="/work/cache.db" requested_mask="w" denied_mask="w"
~~~

This is a **structural example**, not real lab output. When observed:

- Confirm which profile is actually attached to the process.
- Check the file path inside the mount namespace against path rules.
- Confirm the right profile version is loaded on the node.
- Check whether an image update changed where the app writes.
- Check Unix DAC/volume mount permissions and `readOnlyRootFilesystem`.

**Never switch production nodes to complain or unconfined mode**; the app owner and platform policy owner should agree on the narrowest rule adjustment.

### 14.5. SELinux Symptoms

SELinux writes AVC records on policy denials. Illustrative log:

~~~text
type=AVC ... denied { write } ...
scontext=system_u:system_r:container_t:s0:c123,c456
tcontext=system_u:object_r:some_file_t:s0
tclass=file
~~~

The platform team must determine:

- Process context and file/mount target context.
- Whether the node SELinux state is `Enforcing`.
- Active policy modules and `container-selinux` version.
- CSI/runtime volume mount and relabel behavior.
- Whether Pod `seLinuxOptions` was mis-overridden.
- Whether this is legitimate access needing policy alignment or disallowed behavior.

**Never reflexively "fix" it with `chmod 777`, `chcon -R` across a whole PV, or `setenforce 0`.** Understand labels, storage sharing, and blast radius first.

### 14.6. Errors to Distinguish from All Three Mechanisms

| Symptom | What It Could Be Outside Seccomp/AppArmor/SELinux |
| --- | --- |
| `OOMKilled` | Container memory limit, JVM heap/native/tmpfs, node pressure |
| `Insufficient memory/cpu` | Scheduler requests, node capacity, HPA/VPA, Quota |
| `ImagePullBackOff` | Registry credentials, network, or image policy |
| `CreateContainerConfigError` | Secret/ConfigMap mount, env var, invalid `securityContext` |
| `Read-only file system` | Read-only rootfs/mount, missing `emptyDir` |
| `Forbidden: cannot get pods` | Kubernetes RBAC for ServiceAccount or operator |
| HTTP 401/403 | Application or Gateway authentication/authorization |
| Service timeout | NetworkPolicy, CNI, DNS, Service endpoints, readiness |
| PVC mount error | CSI StorageClass, PV/PVC, topology, `fsGroup`, SELinux labeling |
| `Permission denied` | Unix UID/GID/mode/ACLs, container filesystem, LSM, or capabilities |

A solid investigation report **pinpoints the exact error type and denying layer**, rather than treating every "permission denied" as an excuse to disable security profiles.

## 15. Multi-Layer Verification Matrix

| Step | Command / Evidence | Valid Conclusion |
| --- | --- | --- |
| Right context? | `kubectl config current-context` | Which cluster you are talking to |
| Valid schema/admission? | `kubectl apply --dry-run=server -f manifest.yaml` when permitted | API server accepts the manifest; does not verify runtime |
| Runs on Linux? | `spec.nodeSelector`, `status.nodeName`, Node OS metadata | Workload placed on a Linux node |
| Desired Seccomp? | `spec.securityContext.seccompProfile` | Which profile was requested |
| Runtime Seccomp? | `/proc/self/status` and node runtime audit if available | Observed process has filter mode; further proof needed for exact rules |
| Desired AppArmor? | `appArmorProfile` field or version-appropriate legacy annotation | Which profile was requested |
| AppArmor loaded/enforced? | Node inventory/`aa-status` and denial logs | Specific node/profile enforcement status |
| SELinux state? | Node `getenforce`/`sestatus` | Enforcing/Permissive/Disabled on that node |
| SELinux access? | AVC logs, process/file labels, CSI mount behavior | Whether policy is involved and why it denied |
| Unix file DAC? | `id`, file owner/mode, read-only mounts | UID/GID/permission layer |
| Kubernetes API access? | `kubectl auth can-i` | Kubernetes RBAC/AuthZ, not LSM |
| HTTP app access? | App tokens/sessions, Gateway, logs | Business authentication/authorization |
| App healthy? | Readiness, smoke tests, latency/errors | Workload functions properly after hardening |

**`--dry-run=server` does not mean "the profile file exists on the node."** It only tests the API server and admission, without asking CRI to instantiate the container.

## 16. Practical Example: Hardening a Java Deployment Without Breaking the App

Suppose a team runs a Spring Boot API on Java 21, listening on port 8080, needing temporary files and serving HTTP health checks. The workload **does not call `kube-apiserver` directly**.

### 16.1. Pod Template with Seccomp Baseline

~~~yaml
# EXCERPT of Deployment.spec.template ONLY, not a standalone manifest
metadata:
  labels:
    app: orders-api
spec:
  automountServiceAccountToken: false
  terminationGracePeriodSeconds: 30
  nodeSelector:
    kubernetes.io/os: linux
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: example.invalid/company/orders-api:v1
      env:
        - name: JAVA_TOOL_OPTIONS
          value: "-Djava.io.tmpdir=/work/tmp"
      ports:
        - name: http
          containerPort: 8080
      readinessProbe:
        httpGet:
          path: /health
          port: http
        periodSeconds: 5
        timeoutSeconds: 2
      resources:
        requests:
          cpu: 100m
          memory: 256Mi
          ephemeral-storage: 128Mi
        limits:
          memory: 512Mi
          ephemeral-storage: 512Mi
      volumeMounts:
        - name: work
          mountPath: /work
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
  volumes:
    - name: work
      emptyDir:
        sizeLimit: 256Mi
~~~

**Do not apply this snippet verbatim:**

- `example.invalid` is a placeholder; use a properly built, tagged, digest-pinned, security-scanned image.
- `/work/tmp` must be created with appropriate owner/permissions (by entrypoint, shared-mount init container, or the app itself).
- Containers needing app login or DB credentials must use a Secret manager or protected Secrets—never bake tokens into images.
- Not every app supports RO rootfs out of the box; Java or native libraries may require other writable paths.
- CPU/memory/ephemeral-storage requests/limits are examples; size against actual workload profiling and HPA/VPA/node capacity.
- `RuntimeDefault` must be tested on the target node pools' actual CRI and kernel.
- The snippet omits arbitrary AppArmor/SELinux fields; the platform team adds those per node capability and organizational policy.

### 16.2. Workload-Driven Syscall Analysis

Different code paths exercise different OS behaviors:

| Java App Phase | Possible OS Behavior | What to Test Under Seccomp Changes |
| --- | --- | --- |
| JVM startup/JIT | Memory map/protection, thread scheduling, shared libraries | Does app start; do JIT and GC work? |
| DNS/TLS connections | Sockets, DNS config reads, entropy, TLS libraries | Do resolve, reconnect, and handshake succeed? |
| HTTP serving | Accept, read/write, timers, epoll | Request latency, connection draining |
| File uploads/reports | Temp files, rename, fsync, file permissions | Workspace writability and cleanup |
| Batch jobs | Fork/exec subprocesses, filesystem scanning | Are rare execution paths blocked? |
| Shutdown | `SIGTERM` handler, flush logs, close sockets, detach | Clean state and no timeout |
| Native JNI/JNA libraries | Implementation-specific syscalls/libc behavior | Regression test on the real image digest |

**Never build a syscall allowlist solely from an idle JVM.** Exercise representative load, scaling, startup/shutdown, rollouts, and rare operational paths.

### 16.3. AppArmor Path Policies for Java: Mount Shadowing Risks

Suppose an app image contains `/app/config/default.yaml`, while the Pod mounts a ConfigMap over `/app/config`. An AppArmor profile must allow reading the active paths **inside the container's mount namespace**; meanwhile, read-only mounts, ConfigMap projections, and Unix modes still enforce their checks.

If `mountPath` changes from `/work` to `/var/app/cache`, an old `Localhost` profile can block writes even without an app bug. Therefore, **tie profile versions to image and Pod template versions**.

### 16.4. SELinux with Databases/PVCs: More Than File Permissions

A Java Pod writing to a PVC can be denied by context mismatch. Key questions:

- Which StorageClass and CSI driver provisioned the PVC?
- Which SELinux file labeling or mount options are supported?
- What is the Pod's actual process context/`seLinuxOptions`?
- Is another Pod mounting the PVC with a different category or context?
- Was the volume previously migrated or restored from another cluster?
- Is an old writer Pod still running?
- Do kubelet, CRI, or CSI report relabel or mount errors?

**Never relabel an entire database volume blindly.** Incorrect context or ownership on a live PV can lock out other authorized apps. Coordinate storage, platform security, and app owners, keeping backup/restore plans ready for critical data.

### 16.5. Before-and-After Hardening Evaluation

| Before Hardening | After Hardening | Conclusion |
| --- | --- | --- |
| Request latency p95/p99 | New measurement | Within SLO |
| JVM restarts / `OOMKilled` | New measurement | No new failures introduced |
| Container readiness | Ready / startup time | Stable |
| CPU/memory usage | New measurement | No unexpected throttling/pressure |
| File write/temp workflows | Smoke tests | Writable paths work |
| Pod runtime profile | Manifest + node evidence | Seccomp/LSM enforcing as expected |
| Host audit/seccomp/LSM denials | Scoped logs | No legitimate actions blocked |
| HPA/VPA/Deployment rollout | Events/availability | No unintended impact |

A Deployment merely running is not enough: **the app must meet both business SLAs and security policy with evidence**.

## 17. Anti-Patterns to Avoid

### 17.1. "Just set Unconfined to make errors go away"

~~~yaml
# NOT recommended for production when hardening is required
securityContext:
  seccompProfile:
    type: Unconfined
  appArmorProfile:
    type: Unconfined
~~~

This strips confinement and normally violates Pod Security Restricted. It belongs only in tightly scoped, isolated, approved debugging scenarios with rollback—**never as a default fix**.

### 17.2. "Put Localhost in the Pod and the node loads the file automatically"

False. Seccomp `Localhost` requires a **JSON file distributed under kubelet's seccomp root**; AppArmor `Localhost` requires a **profile already loaded into the kernel by exact name**. A Kubernetes Pod spec does not copy, mount, or load either. Node pool compatibility must be actively managed.

### 17.3. "SELinux labels can be changed arbitrarily"

False. `type`, `level`, and MCS categories depend on policy, storage, and isolation. Applying Pod A's context onto Pod B's PVC can break isolation or revoke B's access. `chcon`/`restorecon` are not universal cure-alls.

### 17.4. "Run privileged to inspect profiles"

Privileged debug Pods and `hostPath` open node access and weaken isolation. If a learner simply wants to observe `Seccomp: 2`, use a non-root lab Pod reading `/proc/self/status`. Host-level details belong to the platform team rather than escalating privileges.

### 17.5. "Disable SELinux to stop Permission denied"

False: `Permission denied` can stem from Unix modes, read-only mounts, AppArmor, Seccomp, SELinux, or app logic. `setenforce 0` weakens the entire node and hides the root cause. Gather scoped AVC, process, and file context evidence before touching policy.

### 17.6. "Pod Security Restricted proves runtime is completely secure"

PSA checks **Pod specs** against standards and versions. It does not verify profiles are loaded on every node, test app SLOs, stop all kernel exploits, or resolve Kubernetes RBAC, image CVEs, or Secret hygiene.

### 17.7. "AppArmor and SELinux are the same, just copy fields"

Kubernetes AppArmor uses `appArmorProfile.type`/`localhostProfile` where supported; SELinux uses `seLinuxOptions.user`/`role`/`type`/`level`. One is profile-oriented, the other label/context-oriented. There is no `seLinuxOptions.type: RuntimeDefault` equivalent.

### 17.8. "RuntimeDefault guarantees identical filtering on every node"

`RuntimeDefault` is defined by the runtime/platform; upgrading CRI/runtime or node images can alter rules. Platform teams must pin and test across node pools and review workloads with native dependencies.

### 17.9. "Any denial means the security policy is succeeding"

If a denial blocks legitimate startup, migrations, readiness, or transactions, that is an availability or data integrity incident. Policies must shrink attack surface while keeping intended operations working. Never trigger production denials just to "prove the profile works."

### 17.10. "Dropping Linux capabilities replaces Seccomp"

Capability checks and syscall filtering protect distinct layers. A syscall allowed by seccomp can still require a capability; conversely, a non-root UID process can still invoke syscalls filtered by seccomp. Layer them together appropriately.

### 17.11. "NetworkPolicy replaces LSMs"

NetworkPolicy primarily governs network connectivity across endpoints/ports via the CNI. It cannot stop an app from reading `/etc/config`, calling sensitive syscalls, or accessing mislabeled PVCs. Likewise, AppArmor/SELinux do not replace business HTTP JWT authorization.

### 17.12. "Read-only root filesystem means no volumes are needed"

Apps still need temp, cache, or working directories. Provision bounded `emptyDir` or suitable volumes at exact paths with `sizeLimit`, UID/`fsGroup`, and compatible AppArmor/SELinux policies. Never make the entire root writable for one directory.

### 17.13. "If the Pod is Running, the policy must be right"

A `Running` Pod only proves the runtime launched the process. A profile could be in complain, permissive, or unconfined mode, the image path might differ, or the blocked code path may not have executed yet. Verify **enforcement state, live contexts, audits, and regression tests**.

### 17.14. "One profile that works for the app container covers init/sidecars too"

Init containers run migrations; sidecars read different logs and mounts. Pod-level policies apply across multiple containers, so a tight profile can prevent readiness even if the main app passes. Check container-specific overrides and privileges too.

### 17.15. "Copying an example Seccomp profile is enough for production"

Minimal instructional profiles omit dozens of required syscalls; older profiles break on newer kernels and libc versions. Never copy profiles from articles or blogs directly into production without testing against your workload's actual runtime stack.

## 18. Self-Assessment Exercises

1. What does Seccomp restrict on a Linux process, and why does it not replace file permissions?
2. What is AppArmor, and why is it often described as profile/path-based?
3. What is SELinux; distinguish a process domain from a file label/type.
4. A file's UID and mode allow writes, yet the app hits an AVC denial. Explain why.
5. What error symptoms can a Seccomp-blocked syscall produce?
6. Does `EPERM` always prove Seccomp caused it?
7. In `seccompProfile`, how do `RuntimeDefault`, `Localhost`, and `Unconfined` differ?
8. What is the value in `seccompProfile.localhostProfile`, and where does the profile file live?
9. Is `appArmorProfile.localhostProfile` the same as Seccomp's `Localhost` file path?
10. Why can an AppArmor `Localhost` Pod fail when the scheduler places it on a new node?
11. What happens if the Kubernetes Pod API supports structured `appArmorProfile` yet the node lacks the AppArmor LSM?
12. How do AppArmor `enforce` and `complain` modes differ?
13. Where do SELinux `enforcing`, `permissive`, and `disabled` belong?
14. Is `seLinuxOptions.type` a Kubernetes RBAC Role or a Unix UID?
15. What role do SELinux MCS labels play in isolating containers and volumes?
16. Does `fsGroup` alter SELinux labels or policy?
17. Why does `chmod 777` fail to resolve an SELinux AVC denial?
18. In a mixed Linux/Windows cluster, why is an OS `nodeSelector` critical?
19. Is a Linux `nodeSelector` enough to prove AppArmor is loaded and SELinux is enforcing?
20. Pod-level Seccomp is `RuntimeDefault`, while one container overrides `Unconfined`. Does that container still have `RuntimeDefault` confinement?
21. Does Pod Security Restricted guarantee every node holds the right `Localhost` profiles?
22. How does kubelet `seccompDefault` differ from explicit `RuntimeDefault` in the Pod spec?
23. Why check CRI/runtime versions when using `RuntimeDefault`?
24. A Pod has `readOnlyRootFilesystem: true` yet needs temporary files. What is the right fix?
25. An app sets `allowPrivilegeEscalation: false` and drops all capabilities; is Seccomp still helpful?
26. Before deploying a Pod using a custom `Localhost` Seccomp profile, what must happen **first**?
27. A Pod with `Localhost` AppArmor runs on node A yet fails on node B. Propose an operational fix.
28. Why avoid an unreviewed privileged DaemonSet to distribute custom profiles?
29. A new JVM needs a syscall blocked by an older `Localhost` Seccomp profile. How should you respond?
30. An SELinux AVC appears after migrating a PVC. What factors should you check?
31. An app fails with `Read-only file system` on `/tmp`. Why shouldn't you disable Seccomp to fix it?
32. The API server rejects a Pod under PSA Restricted. Is the fault in the node AppArmor profile or admission?
33. An app returns HTTP 403 while running under `RuntimeDefault` Seccomp. Can you conclude the syscall filter caused the HTTP 403?
34. Why must init containers and sidecars be checked when applying a Pod-level profile?
35. What does `Seccomp: 2` in `/proc/self/status` prove, and what does it not prove?
36. Is a Seccomp allowlist containing only `read`/`write`/`exit` safe for a JVM?
37. An AppArmor profile denies writing caches to `/work`, even though the volume is writable and UID permits it. Which layer must be fixed?
38. Should you switch SELinux from `Enforcing` to `Permissive` on a production node to debug?
39. Which teams must coordinate when SELinux labels conflict on a CSI PVC?
40. List at least eight criteria confirming a hardening rollout succeeded.

### Suggested Answers

- **Q1:** Seccomp filters Linux syscalls; it does not replace Unix DAC, LSMs, or app AuthZ.
- **Q2:** AppArmor LSM applies profiles typically using path-based file rules alongside other controls.
- **Q3:** SELinux MAC evaluates process/object contexts, types, and levels against policy rules.
- **Q4:** DAC allows access, yet SELinux MAC denies because the context/type pair is disallowed by policy.
- **Q5:** `EPERM`, `SIGSYS`, process exit, or action-specific failures depending on the filter.
- **Q6:** No; capabilities, UID, DAC, LSMs, or namespaces can also produce `EPERM`.
- **Q7:** `RuntimeDefault` uses CRI's default; `Localhost` uses a node-managed profile; `Unconfined` disables Seccomp filtering.
- **Q8:** A relative path to a Seccomp JSON file beneath kubelet's seccomp profiles root on the node.
- **Q9:** Different; AppArmor uses a loaded profile name, not a JSON path under kubelet.
- **Q10:** The new node lacks the loaded profile or AppArmor support; container creation can fail.
- **Q11:** API acceptance does not ensure runtime enforcement; container startup or confinement may fail per implementation.
- **Q12:** `enforce` blocks disallowed actions; `complain` logs policy findings for profile tuning in controlled contexts.
- **Q13:** Node/kernel SELinux enforcement state, not Kubernetes `seLinuxOptions`.
- **Q14:** No; SELinux type/role/user are distinct from Kubernetes RBAC and Unix UIDs.
- **Q15:** They isolate containers and volumes by category where supported by policy and runtime.
- **Q16:** No; `fsGroup` manages Unix group access on supported volumes, whereas SELinux checks MAC labels/policies independently.
- **Q17:** `chmod` alters DAC permissions, not SELinux type enforcement.
- **Q18:** These mechanisms are Linux-specific and cannot be applied directly to Windows containers.
- **Q19:** No; node capability inventory and enforcement evidence are required.
- **Q20:** No; container-level overrides replace Pod-level defaults for that container if allowed by API/PSA.
- **Q21:** No; PSS/PSA validates specs, whereas loaded profiles reside on node runtimes.
- **Q22:** Kubelet supplies defaults when omitted; explicit `RuntimeDefault` records desired configuration in the Pod spec.
- **Q23:** Default filters come from the runtime/version, so upgrades can alter allowed syscalls.
- **Q24:** Mount a bounded writable `emptyDir` at the required path with `sizeLimit`, right permissions, and compatible profiles.
- **Q25:** Yes; it shrinks the syscall attack surface independently of UID and capabilities.
- **Q26:** Build/test the JSON profile, distribute it under kubelet's seccomp root across eligible node pools, track versions/hashes/rollback, and verify.
- **Q27:** Distribute/load profiles uniformly, maintain trusted node capability labels/scheduling, and use canary/rollback.
- **Q28:** `privileged`/`hostPath` expands node blast radius and requires formal security review and node automation.
- **Q29:** Halt rollout, verify the denied syscall and genuine need, update the profile minimally after review, test, and keep rollback ready.
- **Q30:** Process/file contexts, types/levels, CSI mount/relabel support, PVC access modes, policy/`container-selinux` versions, and competing writers.
- **Q31:** The path lacks a writable mount or rootfs is read-only; mount an appropriate temp volume rather than blaming Seccomp.
- **Q32:** API admission/PSA; it never reached runtime.
- **Q33:** No; HTTP 403 is usually app/gateway authorization—inspect logs to identify the returning layer.
- **Q34:** They have distinct syscalls, mounts, startup tasks, and container-level `securityContext` overrides.
- **Q35:** That the observed process is in Seccomp filter mode; it does not prove exact rules, profile source, or all processes/nodes.
- **Q36:** No; JVMs, libc, networking, threads, and GC require many additional syscalls.
- **Q37:** The app's AppArmor profile/path rules after review—not `chmod` or disabling SELinux.
- **Q38:** No; it weakens the entire node and masks the root cause—coordinate with the platform team to inspect AVCs.
- **Q39:** Storage/CSI owner, node/platform security, and app/data owner, with backups and rollback.
- **Q40:** Cluster/node capabilities, valid API schema, profiles loaded/enforced, Pod Ready, app smoke tests, SLOs met, zero legitimate denials, stable rollout/rollback, RBAC/least privilege, and audit evidence.

## 19. Production Checklist for Seccomp, AppArmor, and SELinux

| Check | Evidence / Requirement |
| --- | --- |
| Correct cluster | `kubectl config current-context`, change approval |
| Correct namespace | Owner, PSA labels, and RBAC verified |
| Correct workload | Deployment/StatefulSet/Job, replicas, app owner |
| Compatible Linux OS | `kubernetes.io/os: linux`, node pool inventory |
| Kube API field support | `kubectl explain` for every `securityContext` field |
| CRI/runtime support | `containerd`/`CRI-O`/other and verified version |
| Linux kernel support | Seccomp/LSM capabilities per node platform |
| Seccomp `RuntimeDefault` | Rule source and runtime behavior tested |
| Kubelet `seccompDefault` | Known enabled/disabled state; never assumed from Pod spec |
| Seccomp `Localhost` path | JSON file at exact relative path under seccomp root on **every eligible node** |
| AppArmor LSM | Enabled on node and supported by runtime integration |
| AppArmor `Localhost` | Exact profile name loaded, version/hash verified |
| AppArmor mode | Clear `enforce`/`complain` state on test/production nodes |
| SELinux state | `Enforcing`/`Permissive`/`Disabled` per node pool |
| SELinux policy | Process/file contexts and policy modules reviewed |
| CSI/PVC SELinux | Mount labeling/relabeling behavior and shared volume constraints |
| PSA/PSS | Restricted/Baseline field constraints per Kubernetes version |
| Pod-level defaults | Explicit Seccomp/AppArmor/`securityContext` intent |
| Container overrides | Init, app, sidecar, and ephemeral debug contexts all inspected |
| No privileged bypass | No `privileged`, host namespaces, or unnecessary sensitive `hostPath` |
| Non-root identity | `runAsNonRoot`, UID/GID, and file permissions verified |
| No privilege escalation | `allowPrivilegeEscalation: false` where applicable |
| Capabilities | `drop ALL`, add only approved capabilities when strictly necessary |
| Root filesystem | Read-only where app-compatible |
| Writable volumes | Mounted only where needed with `sizeLimit`/ephemeral-storage/permissions |
| ServiceAccount | Token not auto-mounted unless app calls K8s API |
| Kubernetes RBAC | Least-privilege verbs/resources/namespaces for SA/operators |
| NetworkPolicy | Appropriate CNI enforcement, distinct from LSMs |
| Resource budgets | Requests/limits, node capacity, HPA/VPA impact |
| Profile packaging | Version, hash, owner, node rollout, and rollback |
| Node placement | Platform-managed labels/taints/selectors avoiding nodes missing profiles |
| Change detection | Container image/kernel/CRI upgrades trigger review |
| Safe testing | API dry-run + canary on target node pool |
| Runtime evidence | Pod spec, live process/filter indicators, host audit |
| Business tests | Startup/health, DNS/TLS, file I/O, batch, shutdown, data correctness |
| Reliability SLO | Availability, latency, error rate, Pod restarts/evictions |
| Security monitoring | Denied syscalls, AppArmor audits, SELinux AVCs in proper scope |
| Recovery | Pause rollout, previous approved profile/image, data safety |
| Ownership | Clear responsibilities across app, security/platform, node, and storage teams |
| Evidence retention | Log metadata/correlation without copying Secrets/PII |

### 19.1. What Cannot Be Inferred Just from a "Configured Profile"

A Pod spec with `seccompProfile: RuntimeDefault` **does not prove**:

- The node's runtime default profile meets internal syscall standards.
- Seccomp blocks all exploits or zero-days.
- AppArmor or SELinux is also enforcing.
- The app lacks broad Kubernetes API permissions via its ServiceAccount.
- The app has no HTTP authentication or authorization bugs.
- PVCs or caches are safe from bad Unix permissions or missing backups.

A Pod spec with `appArmorProfile: RuntimeDefault` **does not prove**:

- The node runtime has full AppArmor kernel support.
- The profile is loaded on every node in the pool.
- Every path used by the app is covered by proper rules.
- A Java process will meet its performance/SLO targets.

A Pod spec with `seLinuxOptions` **does not prove**:

- Node SELinux is `Enforcing`.
- The label is allowed by policy or matches CSI-mounted volumes.
- PV data is protected from accidental deletion or missing backups.

**Verifiable, tested enforcement is the evidence**, not merely the presence of YAML fields.

### 19.2. Ownership When Failures Occur

| Failure or Change | Primary Owner | Collaborating Team |
| --- | --- | --- |
| Java/native syscall blocked by Seccomp | App + platform security | Node/CRI owner |
| Missing Seccomp `Localhost` profile on node | Node platform | Scheduler/workload owner |
| AppArmor denies file app needs to read | App + profile policy owner | Node platform |
| AppArmor kernel/module disabled | Node platform | Security owner |
| SELinux AVC on CSI PVC | Storage/CSI + SELinux owner | App/data owner |
| API server rejects Pod via PSA | Namespace/workload + platform policy | Security owner |
| Pod Pending due to node constraints | Scheduler/node pool owner | App owner |
| HTTP 403 on business API | Application security | Gateway/IdP owner |
| Kubernetes `Forbidden` on API | RBAC/platform owner | Workload owner |
| Seccomp/default profile changed after CRI upgrade | Runtime/node owner | App/security owner |
| Data lost after Pod replacement | App/storage owner | Kubernetes operations |

**Clear ownership prevents "fixing" an LSM denial by granting RBAC or "fixing" RBAC by turning off AppArmor.**

## 20. Lab Cleanup Without Touching Nodes

If you ran only the read-only preflight/metadata commands, no new resources need cleanup. If you ran the baseline lab or AppArmor branch, delete only **the Pods you created**:

~~~bash
kubectl config current-context
kubectl -n workload-security-lab get pods -o wide
kubectl -n workload-security-lab get pvc
kubectl -n workload-security-lab get secrets,configmaps
kubectl -n workload-security-lab get events --sort-by=.lastTimestamp
~~~

If the namespace is shared, do not delete the namespace:

~~~bash
kubectl -n workload-security-lab delete pod \
  seccomp-runtime-demo apparmor-runtime-demo \
  --ignore-not-found
~~~

If `workload-security-lab` was **created solely by you for this lab** and you confirmed no other users' resources remain, you may delete it when authorized:

~~~bash
kubectl delete namespace workload-security-lab
~~~

**Never delete a shared namespace.** `kubectl get all` omits namespaced resources such as Secrets, PVCs, and CustomResources. Deleting a namespace can destroy other workloads' data and credentials; always verify ownership first.

Never run the following as "cleanup":

~~~text
DO NOT delete /var/lib/kubelet/seccomp on nodes.
DO NOT unload node AppArmor profiles.
DO NOT disable SELinux or set permissive in production.
DO NOT run chcon/restorecon on hostPath/PVCs outside runbooks.
DO NOT delete MutatingWebhookConfiguration, PSA labels, or ClusterRoleBindings.
DO NOT purge kernel audit logs to "clean up results."
DO NOT launch privileged Pods to hunt for leftover artifacts.
~~~

This lab creates only Pods and an optional test namespace when authorized; **it never performs kernel or node-level policy administration**.

### 20.1. Evidence Report Template

~~~text
CONTEXT:                     <approved test cluster>
NAMESPACE:                   workload-security-lab
KUBERNETES_VERSION:          <actual server version>
LINUX_NODE:                  <node name, if authorized to read>
CRI_VERSION:                 <actual runtime, if published>
NODE_SECCOMP_CAPABILITY:     supported / unsupported / unknown
POD_SECCOMP_DESIRED:         RuntimeDefault
POD_STARTED:                 yes / no / blocked
PROC_SECCOMP_MODE:           <observed value, never fabricated>
PROC_SECCOMP_FILTER_COUNT:   <observed value or unavailable>
ROOT_FILESYSTEM_READONLY:    true
WORK_VOLUME_WRITE:           pass / failed
APPARMOR_STRUCTURED_API:     supported / unsupported / unknown
APPARMOR_NODE_SUPPORT:       confirmed / unknown / unsupported
APPARMOR_OPTIONAL_LAB:       pass / skipped / blocked
SELINUX_NODE_STATE:          enforcing / permissive / disabled / unknown
SELINUX_OPTIONAL_OBSERVE:    completed / skipped / blocked
NODE_POLICY_MODIFIED:        no (per lab scope)
APP_OR_STORAGE_DATA_USED:    dummy only, no production data
CLEANUP:                     completed / owner follow-up
RESULT:                      PASS / BLOCKED / FAILED + evidence
~~~

Never populate reports with fabricated numbers or fake node names. If a cluster does not support AppArmor or SELinux, that is a **valid platform result**, not a lesson failure: document the support boundary, keep other approved baselines intact, and never ask to toggle LSMs against node policy.

### 20.2. Interpreting Lab Results Safely

**Seccomp Lab PASS** requires the Pod running with `RuntimeDefault`, proper non-root/least-privilege settings, filter evidence in `/proc`, successful dummy file writes to the writable `emptyDir`, and properly scoped cleanup.

**SKIPPED AppArmor** is valid if the cluster lacks LSM/profile API/runtime support or platform confirmation. Never change it to `Unconfined` and report "PASS."

**SKIPPED SELinux** is valid if nodes do not use SELinux or you lack permissions to inspect node labels/AVCs; never provoke denials artificially.

Do not conflate **lab execution and readback PASS** with **full professional security QA of an entire security profile**. This guide provides learning instructions without claiming to have executed live Kubernetes or host commands on your environment.

## 21. Key Takeaways

**Seccomp, AppArmor, and SELinux are three Linux mechanisms serving complementary goals.** Seccomp filters **syscalls** via a runtime profile or a `Localhost` JSON file; AppArmor enforces **process profiles** that often govern file paths and behavior when the LSM is enabled; SELinux enforces **Mandatory Access Control via process/file security labels and policies**, which is particularly significant for volumes and CSI. Sharing the keyword `Localhost` does not give it identical semantics: Seccomp expects a **relative path to a profile file under kubelet's root**, whereas AppArmor expects a **loaded profile name on the node**. SELinux uses `seLinuxOptions` and has **no `RuntimeDefault`/`Localhost`/`Unconfined` type equivalent**.

**Valid Pod YAML alone does not prove a policy is enforced.** Verify the kernel, node OS, kubelet/CRI, API schema, PSA/PSS, loaded profiles, enforcement state, node placement, and real application behavior. `RuntimeDefault` is a strong baseline where supported; `Localhost` requires versioned distribution and controlled rollouts; setting `Unconfined` or disabling SELinux/AppArmor to clear errors weakens security and is never a generic fix. Non-root identity, dropped capabilities, `allowPrivilegeEscalation: false`, read-only root filesystems, least-privilege ServiceAccounts, and NetworkPolicies remain necessary across other layers.

**Workload security must go hand in hand with availability and data integrity.** When a Pod fails, distinguish API admission, container runtime, syscall denials, AppArmor denials, SELinux AVCs, Unix permissions, filesystem mounts, Kubernetes RBAC, and HTTP business authorization before editing anything. Test on matching node pools, monitor health/SLOs, retain controlled audit evidence, and maintain profile/image/manifest rollbacks. **Choose mechanisms actually supported by your platform, verify enforcement with evidence, and relax only specific justified rules—that is how to deploy Seccomp, AppArmor, and SELinux safely on Kubernetes.**
