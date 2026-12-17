# SeccompProfile and Integration with AppArmor or SELinux

## 1. Opening Scenario: Having a `securityContext` Yet the Pod Still Faces Risks

A document-processing API runs in Kubernetes. The DevSecOps team deployed an image free of known critical vulnerabilities, ran the process as a non-root UID, disabled privilege escalation, and made the root filesystem read-only. However, after the application is exploited through a file-handling flaw, the process still attempts operations outside its business scope, such as accessing sensitive paths or invoking system calls capable of altering execution environment settings.

Operations asks: **"If the container is already non-root, why add Seccomp, AppArmor, or SELinux?"** The answer lies in distinct control layers:

- **Seccomp** restricts the *system calls* a process is allowed to request from the Linux kernel.
- **AppArmor** is a Linux Security Module (LSM) that enforces Mandatory Access Control (MAC) policies on process activity by profile, typically based on file paths and operation types.
- **SELinux** is an LSM enforcing MAC policies based on **security labels, domain/type, role/user, and MCS/MLS** for subjects and objects.
- **UID/GID, capabilities, namespaces, cgroups, and read-only mounts** address other facets and cannot replace these two control classes.

Setting `seccompProfile: RuntimeDefault` in a PodSpec is a valuable step, yet it neither guarantees identical profiles across every node nor prevents unauthorized file access on its own. Likewise, a container carrying an appropriate SELinux label does not automatically block all dangerous syscalls. Layers must be **combined, tested, and observed** in the actual target runtime.

This lesson belongs to the **Pod Protection** chapter of module **DEVSECOPS_CONTAINER_SECURITY**: securing containers end-to-end across build, distribution, and workload execution—from image design and SBOM/CVEs to Linux privileges, secrets, Kubernetes policies, and runtime monitoring. The focus is designing and verifying **SeccompProfile combined with AppArmor or SELinux**, with safe exercises requiring no exploit execution on production hosts or clusters.

> **Principle:** A PodSpec declares desired configuration. Proof of effective protection requires **node/kernel/CRI support**, admission policy, runtime process state, and behavioral test results. "YAML contains a securityContext field" does not equal "all syscalls/file accesses are blocked."

### 1.1. Learning Objectives

After this lesson, learners can:

1. Distinguish Seccomp syscall filtering from AppArmor/SELinux mandatory access controls.
2. Read and write `securityContext.seccompProfile` with `RuntimeDefault`, `Localhost`, and `Unconfined` accurately.
3. Explain limitations of `SeccompDefault`, runtime default profiles, and custom OCI JSON profiles.
4. Design `appArmorProfile` on Pods/containers, understanding node-loaded `Localhost` profiles and the difference between AppArmor enforce and complain modes.
5. Explain SELinux domains/types, MCS levels, file labels, volume relabeling, and `seLinuxOptions` in Kubernetes.
6. Integrate these policies with non-root, capabilities, `allowPrivilegeEscalation`, read-only rootfs, mounts, networking, and Pod Security Admission.
7. Inspect effective PodSpec and runtime state without disabling protections or running privileged Pods.
8. Classify `EPERM`/`EACCES`/`SIGSYS`/AVC/AppArmor denials using evidence rather than guesswork.
9. Complete fixture-based labs, read-only metadata checks, and canary/incident tabletop exercises.
10. Build deployment checklists and conditional safe rollback runbooks.

## 2. Threat Model: Which Layer Protects Which Boundary?

### 2.1. Actors and Assets

| Actor or Situation | Threat | What Needs Protection |
|---|---|---|
| App compromised via RCE | Invokes unneeded syscalls, reads/writes unauthorized files | Kernel attack surface, container/node data |
| Buggy library/parser | Executes abnormal actions when processing input | Integrity and availability |
| Over-privileged container | Exploits capabilities/mounts/host namespaces | Node and co-located Pods |
| Shared writable volume | Cross-domain file read/write | PVC/data/secrets |
| Node misconfiguration | Profile missing or not enforced by runtime | Consistency of security baseline |
| Ops weakens policy to fix error | Disables `seccomp`, `AppArmor`, or SELinux enforcement | Compromise blast radius |
| CI config differs from runtime | Tests pass yet Pod runs on different OS/CRI | Deployability and compliance |

An allowed syscall can still operate on an unauthorized file; a file operation blocked by AppArmor/SELinux does not mean other risky kernel syscalls are restricted.

### 2.2. Summary Matrix

| Control | Question It Answers | Does Not Solve by Itself |
|---|---|---|
| **Seccomp** | Which syscalls (and filterable arguments) may the process invoke? | File path semantics, HTTP authorization, image CVEs |
| **AppArmor** | Does the profile permit the process this path/capability/network operation? | All risky kernel syscalls, all path races |
| **SELinux** | Do domain/type/MCS labels allow the subject to act on the object? | All dangerous syscalls, business authorization |
| Linux capabilities | Which subset of kernel privileges does the process hold? | Scope over all files and all syscalls |
| UID/GID/DAC/ACL | Does the user/group have read/write/search access on the file? | MAC policies and kernel syscall surface |
| Namespaces | Which PID/mount/network/user namespace does the process see? | Exposure when mounts/capabilities are overly broad |
| Cgroups | How are CPU/memory/PIDs bounded? | Data read permissions |
| NetworkPolicy | Where can the Pod communicate per CNI? | Syscall rights and file labels |
| Image signature/SBOM | What is the artifact's origin/software composition? | How the runtime is currently being abused |

### 2.3. Defense-in-Depth

~~~mermaid
flowchart TD
  INPUT["Untrusted input"] --> APP["App and libraries inside Pod"]
  APP --> UID["UID/GID + DAC/ACL + no_new_privs"]
  UID --> SC["Seccomp: syscall filter"]
  SC --> MAC["LSM: AppArmor or SELinux policy"]
  MAC --> NS["Namespaces, capabilities, mount flags"]
  NS --> KERNEL["Linux kernel, storage, network"]
  PSA["Admission + Pod Security policy"] --> APP
  NODE["Node/kernel/CRI profile readiness"] --> SC
  NODE --> MAC
  OBS["Events, audit logs, runtime metrics"] --> SC
  OBS --> MAC
~~~

This diagram is a conceptual model and does not depict the exact hook order used by the kernel in every path: kernel checks can execute at different points/hooks.

### 2.4. Do Not Treat MAC as an Absolute Sandbox

Seccomp/AppArmor/SELinux shrink the attack surface and limit post-exploitation impact; they do not eliminate all kernel bugs, prevent exfiltration from files the app is authorized to read, or replace application authorization. A Pod granted `privileged`, host PID/network, sensitive hostPath, or a container runtime socket can undermine multiple isolation layers.

## 3. Seccomp: Linux System Call Filtering

### 3.1. What Is a System Call?

Userspace applications use system calls to ask the kernel to open files, spawn processes/threads, map memory, open sockets, manage namespaces, etc. Seccomp (Secure Computing Mode) enforces policy at the level of syscalls and certain filter-inspectable arguments, typically via **seccomp-BPF**.

~~~text
App invokes syscall
       ↓
Seccomp filter checks syscall number/arguments
       ↓
ALLOW / ERRNO / KILL / TRAP / TRACE / LOG / USER_NOTIF...
       ↓
If allowed to proceed: kernel continues checking permissions, LSMs...
~~~

Seccomp does not interpret pathname strings passed via userspace pointers the way a full file policy does. A filter knowing `openat` was called cannot inherently tell whether the target is `/run/secrets/token` or `/tmp/notes.txt`.

### 3.2. Common Filter Outcomes

| Linux Seccomp Action | Overview | Important Note |
|---|---|---|
| `SCMP_ACT_ALLOW` | Lets the syscall proceed | MAC/DAC/capabilities can still deny afterward |
| `SCMP_ACT_ERRNO` | Returns an errno (often `EPERM` if configured) | App usually sees `Operation not permitted` |
| `SCMP_ACT_KILL_PROCESS` / `KILL_THREAD` | Terminates the process/thread per policy | May report `SIGSYS` or signal-related status depending on action |
| `SCMP_ACT_TRAP` | Raises `SIGSYS` for trap handling | Misuse can crash the app |
| `SCMP_ACT_LOG` | Logs per supported config | LOG does not mean block |
| `SCMP_ACT_TRACE` / `USER_NOTIF` | Advanced tracing/notification behavior | Requires understanding monitor privilege design; not full protection by default |

Never write production documentation promising that **every** denied syscall exits with code 159 or `SIGSYS`. With `ERRNO`, a syscall can return `-1, errno=EPERM` while the app stays alive; with kill/trap, the outcome differs.

### 3.3. Syscall Filtering Does Not Check Business Operations

If a process is allowed `read`/`write` to serve an API, it can also read/write data on any file descriptor it is permitted to open. Combine with file access policies (AppArmor/SELinux), file ownership, and API/authorization controls.

## 4. Kubernetes `seccompProfile`: Three Options

### 4.1. Syntax

~~~yaml
securityContext:
  seccompProfile:
    type: RuntimeDefault
~~~

`seccompProfile` can be placed at `spec.securityContext` (Pod-level) or `spec.containers[*].securityContext` / `initContainers[*]`; a container-level field overrides the Pod-level value for that container. Ephemeral containers have their own securityContext per API.

### 4.2. Meaning of Each `type`

| Type | Behavior | Recommended Policy |
|---|---|---|
| `RuntimeDefault` | Uses the container runtime's default seccomp profile on the node | Preferred baseline for regular Linux workloads |
| `Localhost` | Uses a JSON profile present on the **node**, accessed by kubelet/CRI at a configured path | Use when runtime default does not fit and after audit/canary deployment |
| `Unconfined` | Applies no seccomp filter to the container | Avoid in baseline; exceptions only with risk approval |

For `Localhost`, also provide `localhostProfile` as a **relative** path beneath kubelet's seccomp root (commonly `<kubelet-root-dir>/seccomp`). Never put an arbitrary host path or HTTP URL in this field. Do not set `localhostProfile` for `RuntimeDefault`/`Unconfined`.

### 4.3. Pod and Container Precedence

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: example-seccomp-precedence
  namespace: training
spec:
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.invalid/training/api@sha256:VERIFIED_DIGEST
      securityContext:
        seccompProfile:
          type: RuntimeDefault
~~~

The image reference is a placeholder; this sample cannot run without a real digest. Container `api` explicitly states its type even though it could inherit from the Pod. With multiple containers, verify **all regular/init/ephemeral containers**, not just the main app.

### 4.4. Omitting Default Does Not Guarantee RuntimeDefault on All Nodes

If a Pod omits a seccomp profile, kubelet may use `Unconfined` unless **SeccompDefault** is enabled; when kubelet `seccompDefault` is enabled, kubelet applies `RuntimeDefault` to workloads not specifying another type. This defaulting feature reached stable in Kubernetes v1.27, yet must still be **enabled/configured on each node**; never infer from cluster version alone that every worker enables it. `RuntimeDefault` also differs across containerd/CRI-O and runtime versions.

### 4.5. `privileged` and Seccomp

Kubernetes documentation notes that `privileged: true` containers cannot be constrained by seccomp like regular workloads; privileged containers run `Unconfined` per runtime semantics. Never pick `privileged` as a workaround when seccomp breaks an app.

## 5. `SeccompDefault` and Node Consistency

### 5.1. Purpose

`SeccompDefault` allows kubelet to apply the runtime's default seccomp profile when PodSpec omits a profile, instead of leaving filtering off. However:

- Node A enabled, Node B disabled → the exact same YAML executes differently.
- CRI/runtime upgrades can alter the default syscall allowlist.
- A legitimate app may fail if a new profile blocks a needed syscall.
- PSA/admission still needs to govern allowed profiles; do not confuse kubelet defaults with an explicit spec field.

### 5.2. Node Checks Before Rollout

Platform teams should inventory:

~~~text
Node pool / OS / kernel:
Kubernetes / kubelet version:
CRI runtime and version:
Seccomp kernel support:
Kubelet SeccompDefault setting:
AppArmor/SELinux availability:
Localhost profile presence/version:
Pod Security Admission labels:
Monitoring/audit access:
~~~

Never edit kubelet configuration or restart daemons on production nodes just to run a course lab.

### 5.3. Canary Rollout

Recommended workflow:

1. Understand the syscall requirements of the application (and init/sidecars).
2. Run integration tests with explicit `RuntimeDefault` in an environment matching production nodes.
3. Canary a small set of Pods/nodes, comparing error rates, restarts, and seccomp denials.
4. If a custom profile is required, audit real syscalls, enforce minimal permissions, and provision across **all target nodes**.
5. Evaluate rollout/rollback without defaulting to `Unconfined` as a reflex.

## 6. Custom `Localhost` Seccomp: Design, Distribution, and Limitations

### 6.1. OCI Seccomp JSON

A custom profile follows the OCI Linux seccomp JSON schema with `defaultAction`, `architectures`, and `syscalls`/actions. **Schema illustration only, non-runnable**:

~~~json
{
  "defaultAction": "SCMP_ACT_ERRNO",
  "architectures": ["SCMP_ARCH_X86_64"],
  "syscalls": [
    {"names": ["read", "write", "exit", "exit_group"], "action": "SCMP_ACT_ALLOW"}
  ]
}
~~~

This example is **far too restrictive to run any real application**, omitting numerous syscalls for dynamic loading, memory, threads, sockets, and runtimes. It shows JSON structure only—never install it as a cluster default profile.

### 6.2. Why Not Start from a Toy Profile

A normal executable may need `mmap`, `mprotect`, `futex`, `rt_sigaction`, `openat`, `newfstatat`, `clock_gettime`, `epoll_wait`, etc. Blocking the wrong call can crash the app before logs flush. Syscall names, architectures, and arguments must be verified against the real kernel/architecture/runtime rather than copied from a blog snippet.

### 6.3. Referencing Node Profiles

~~~yaml
securityContext:
  seccompProfile:
    type: Localhost
    localhostProfile: profiles/approved-api-v3.json
~~~

Under the default root dir layout, the node file typically sits at `/var/lib/kubelet/seccomp/profiles/approved-api-v3.json`; **the exact path depends on kubelet `--root-dir` and node configuration**. Do not use this path to mount the host filesystem into a Pod; profiles must be distributed by node platform provisioning via controlled change management.

### 6.4. Controls Required

- Profiles are reviewed, versioned, integrity-checked, and distributed uniformly.
- Verify architectures (amd64/arm64) and syscall differences.
- Test across app, init containers, sidecars, Jobs/cron, and startup probes.
- Verify lifecycle compatibility after runtime/OS upgrades.
- Avoid a broad default `SCMP_ACT_ALLOW` if policy requires strict allowlisting/denylisting.
- Use `ERRNO`/LOG modes during controlled testing to gather signals without mass crashes from a faulty policy.
- Prepare a rollback prioritizing a **previously approved profile**, never casually switching to Unconfined.

## 7. Observing and Building Syscall Policies Safely

### 7.1. Syscall Discovery in an Isolated Environment

In an approved lab cluster or dev container, platform teams can use runtime telemetry, tracing, and `strace` or managed eBPF/audit tools to understand syscall usage. **Never** run privileged tracing tools on someone else's node or attach to production PIDs for a lab exercise.

Capture only minimal metadata: syscall name, process/workload identity, errno, and timestamp. Arguments may contain sensitive paths, socket endpoints, or personal data. Enforce redaction and audit log access controls.

### 7.2. Observation Does Not Equal a Complete Allowlist

A brief trace that never saw `clone3`, `io_uring_setup`, or a rare syscall does not prove the app will never need it. Different code paths, peak load, GC, TLS, DNS, signal handlers, runtime upgrades, or another CPU architecture can all trigger new syscalls.

Combine:

1. Runtime default baseline.
2. Threat modeling around genuinely risky syscalls.
3. Functional, load, and failure-path test suites.
4. Scoped tracing/telemetry on representative data.
5. Staged deny policy/canary with rollback.

### 7.3. Pay Attention to Architecture-Specific Syscall Sets

Syscall numbers differ between `x86_64`, `aarch64`, and other ABIs. OCI seccomp includes `architectures`; do not assume a profile tested on an amd64 laptop behaves identically on ARM nodes. Check both image manifest platforms and scheduler/node placement.

### 7.4. Never Invoke Dangerous Syscalls on Production Hosts

Syscalls affecting namespaces, mounts, kernel interfaces, or process tracing must never be deliberately invoked in production just to verify they are blocked. Use test fixtures, synthetic audit logs, or an authorized sandbox lab; never use `--privileged` or `CAP_SYS_ADMIN` to run a "control comparison."

## 8. AppArmor: Policy by Program and Path

### 8.1. What Is AppArmor?

AppArmor is a Linux Security Module providing Mandatory Access Control via **profiles** attached to program/process contexts. Policies can restrict file/path access, capabilities, IPC, networking, and other actions per kernel/AppArmor features and profile syntax. AppArmor does not replace a seccomp syscall allowlist.

~~~text
App process:
  seccomp  → which syscalls may be called?
  AppArmor → which operations/paths/capabilities in the profile are allowed?
  DAC/ACL  → does the current user/group hold file permissions?
~~~

### 8.2. AppArmor Modes

| Mode | Meaning | Notes |
|---|---|---|
| Enforce | Blocks disallowed operations per profile and can log denials | Use for tested/approved policies |
| Complain | Logs policy violations instead of blocking certain violations | Useful during policy learning; not equivalent to enforce |
| Unconfined | Applies no restricting AppArmor profile via this setting | Do not use by default for Pods needing confinement |

Profile name/mode is typically visible via `/proc/<pid>/attr/current` or AppArmor tooling on the node when authorized. A profile may be loaded in `complain` mode during CI testing; **you cannot claim "enforced" just because the PodSpec says Localhost** if the node loaded that profile in complain mode.

### 8.3. Paths Have Context

A profile permitting reads under `/etc/app/**` can still block `/run/credentials/**` even if the process UID holds DAC permission. Conversely, a profile permitting a path **does not** make a file readable if DAC/ACL/SELinux blocks it.

Path-based rules require reviewing symlinks, mount namespaces, bind mounts, and file operations. Do not use AppArmor as a substitute for tenant/object-ID authorization.

### 8.4. Platform Dependencies

AppArmor must be supported and enabled in the node kernel/LSM. Container runtimes must also support attaching profiles properly. A cluster running Windows workers or Linux nodes without AppArmor enabled cannot apply AppArmor policies the same way; design node pools and admission behavior around real capabilities.

## 9. Kubernetes `appArmorProfile`: RuntimeDefault and Localhost

### 9.1. Current Field

Kubernetes supports configuring:

~~~yaml
securityContext:
  appArmorProfile:
    type: RuntimeDefault
~~~

In modern Kubernetes releases, `appArmorProfile` can be set in Pod-level `spec.securityContext` and container-level `securityContext`. Container-level values override Pod-level settings. This API replaces reliance on **legacy beta annotations** from older versions (prior to Kubernetes v1.30). On older clusters, consult version-specific documentation and do not mix both mechanisms blindly.

### 9.2. Profile Types

| Type | Description | Requirements |
|---|---|---|
| `RuntimeDefault` | Runtime/node's default AppArmor profile | Kernel AppArmor and runtime support; explicit setting may stop the Pod from running if the node lacks support |
| `Localhost` | AppArmor profile **preloaded** on the host/node | `localhostProfile` is the profile name, not an OCI JSON path |
| `Unconfined` | Applies no AppArmor confinement | Avoid under Baseline/Restricted security policies |

**Key difference from seccomp:** `seccompProfile.Localhost.localhostProfile` is a **relative path to a JSON profile** inside kubelet's seccomp root; `appArmorProfile.Localhost.localhostProfile` is the **name of an AppArmor profile already loaded on the node**. Never interchange these two values.

### 9.3. Example of Explicit AppArmor RuntimeDefault

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: apparmor-baseline
  namespace: training
spec:
  securityContext:
    seccompProfile:
      type: RuntimeDefault
    appArmorProfile:
      type: RuntimeDefault
  containers:
    - name: web
      image: registry.example.invalid/training/web@sha256:VERIFIED_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
~~~

**Do not apply verbatim** since the digest is fake and environment unverified. On nodes lacking AppArmor support, specifying AppArmor `RuntimeDefault` may prevent Pod admission or startup; do not quietly swap to `Unconfined` just to "make it run."

### 9.4. Localhost Example

~~~yaml
spec:
  securityContext:
    appArmorProfile:
      type: Localhost
      localhostProfile: approved-api-v2
~~~

`approved-api-v2` is a synthetic name; to run in reality, the platform must load that profile into the kernel on **every node eligible to schedule the Pod**. Never expect kubelet to pull a profile from a registry merely because its name appears in PodSpec.

### 9.5. Checking the Applied Profile

In a lab Pod with `cat` and appropriate exec permissions:

~~~bash
# READ-ONLY; only on owned/authorized lab Pods.
kubectl -n training exec POD_NAME -c CONTAINER_NAME -- \
  cat /proc/1/attr/current
~~~

Output may show the profile name and mode, e.g., `cri-containerd.apparmor.d (enforce)`. **Actual names vary** by runtime. If `/proc/1/attr/current` is unavailable, record `NOT_EXECUTED` and verify via platform-provided node-level observability; never spin up a privileged debug container.

## 10. Custom AppArmor Profiles: Distribution and Lifecycle

### 10.1. Policy Sketch for Comprehension

~~~text
# APPARMOR POLICY SKETCH — not a complete production profile.
profile approved-api-v2 flags=(attach_disconnected) {
    #include <abstractions/base>
    /app/** r,
    /run/credentials/** r,
    /tmp/** rw,
}
~~~

This is a **structural sketch**; exact syntax, includes, and paths depend on AppArmor version, loaded profiles, and actual workload. It is insufficient for a real app (missing networking, libraries, procfs, etc.) and could block valid operations or error out. Do not instruct copying it into `/etc/apparmor.d` or reloading host profiles.

### 10.2. Per-Service Policies

A batch worker needing only to read `/app/input` and write `/work/output` has different needs from an HTTP server binding sockets and reading TLS certificates. "One Localhost profile for the entire cluster" easily ends up too permissive or too restrictive. Tailor policies by threat model, workload ownership, and test evidence.

### 10.3. Provisioning

Platform teams typically manage profiles via node images, configuration management, or an **approved** operator with scoped privileges. Steps:

1. Review profile source (diff/code-owner).
2. Validate syntax and compatibility on test nodes.
3. Load profile with a versioned name.
4. Verify enforce mode and profile hash/version.
5. Label/schedule Pods onto node pools carrying the profile.
6. Canary before broad rollout.
7. Retire old versions once no workloads use them.

**Never** let an application load profiles via root inside a Pod; an untrusted workload must not control host LSM policies.

### 10.4. Missing Profile on Node

A Pod requesting `type: Localhost` when the node lacks the named profile may be rejected or stuck during container creation. Triage via Pod events/kubelet/CRI instead of disabling AppArmor across the node. Node readiness/profile inventory is a prerequisite before scheduling.

### 10.5. Legacy AppArmor Annotations

On older Kubernetes versions, annotations like `container.apparmor.security.beta.kubernetes.io/<container-name>` were used. On versions supporting the `appArmorProfile` field, prefer the current API and verify precedence/deprecation. Avoid maintaining two conflicting configuration sources.

## 11. SELinux: Label-Based Mandatory Access Control

### 11.1. Instead of Paths, SELinux Looks at Security Contexts

SELinux (Security-Enhanced Linux) applies **labels/contexts** to processes and objects, typically with components:

~~~text
SELinux context:
  user : role : type : level
  system_u : system_r : container_t : s0:c123,c456
~~~

On container-enabled Linux distributions, a process often runs with a domain/type such as `container_t` and container/volume files may carry labels like `container_file_t`, though **never assume these exact names are identical across all distributions**. MCS levels can assign categories to isolate individual containers/Pods.

### 11.2. Concurrent Checks

Suppose a process runs as UID 10001 and a file has mode 0644:

- DAC may allow that UID to read the file.
- SELinux may **deny** if the process domain is not allowed to access the object type/MCS.
- Seccomp may block the syscall before file access occurs.
- A read-only mount may block writes even if SELinux allows them.

Thus, a `Permission denied` error neither proves SELinux caused it nor proves the app needs `chmod 777`.

### 11.3. Enforcing, Permissive, and Disabled

| State | Meaning | Handling |
|---|---|---|
| Enforcing | SELinux enforces policy; denials take effect per rules | Production target where supported by the OS |
| Permissive | Most violations are logged rather than blocked | Helpful for diagnostics/testing under change approval |
| Disabled | SELinux enforcement inactive | Never the solution for permission errors |

Never propose `setenforce 0`, editing `/etc/selinux/config`, or disabling SELinux in production to run a lab. For policy testing, platforms provision dedicated nodes under change control.

### 11.4. How SELinux Differs from AppArmor

AppArmor generally expresses rules by pathname/profile, whereas SELinux type enforcement binds a process domain to an object's label. Consequently, identical pathnames can map to objects with different labels, and moving a file can preserve unexpected labels. Inspect contexts with proper tooling instead of guessing from `ls -l`.

## 12. Kubernetes `seLinuxOptions` and Pod Labels

### 12.1. Configuration Field

~~~yaml
spec:
  securityContext:
    seLinuxOptions:
      level: "s0:c123,c456"
~~~

This is a **syntax example**, not a recommendation to hardcode MCS level `s0:c123,c456` for every Pod. If multiple Pods share an MCS level where the system relies on MCS to isolate data, isolation weakens. In managed SELinux container environments, the runtime normally allocates safe levels/MCS; override only after platform assessment and uniqueness controls.

### 12.2. Fields Inside `seLinuxOptions`

| Field | Meaning | Usage |
|---|---|---|
| `user` | SELinux user | Usually left to runtime/OS default; custom values restricted by PSS Baseline |
| `role` | SELinux role | Usually left to default; avoid setting `system_r` unnecessarily |
| `type` | Domain/type for container process | Choose only types allowed by distro and Pod Security Standards |
| `level` | SELinux MLS/MCS level | Relevant when volumes/Pods need matching context; must be managed |

Pod-level `seLinuxOptions` can apply to containers and volumes as supported by Kubernetes/runtime; container-level securityContext also provides the field. When values differ across containers sharing a volume, test for **label/MCS conflicts** and actual behavior rather than just comparing YAML strings.

### 12.3. Pod Security Standards Restrict Custom SELinux Types

Pod Security Standards (PSS) specify allowed SELinux types under Baseline/Restricted per version—for example `container_t`, `container_init_t`, `container_kvm_t`, and `container_engine_t` in supported releases. Custom `user`/`role` values are generally disallowed under those policies. **Exact permitted lists depend on the PSS version selected by the cluster**, so verify against `pod-security.kubernetes.io/*-version` and documentation.

### 12.4. Do Not Copy Host Contexts Verbatim into Pods

Seeing a process type in host `ps -eZ` or a directory label in `ls -Z` does not mean you should copy `user:role:type:level` into every Pod. Doing so can cause:

- Admission rejection due to disallowed type/user/role.
- Volume mount failures from level mismatches.
- Grouping unrelated Pods under the same MCS category.
- Loss of portability when scheduling across different node pools/OSes.

Prefer platform/runtime defaults, declare only fields justified by the use case, and verify effective enforcement.

## 13. SELinux and Volumes: Permissions Beyond UID/GID

### 13.1. File Mode Permits, Yet SELinux Denies

Suppose a PVC volume holds `/data/report.json` owned by UID 10001, mode `0640`, matching container group. Linux DAC allows reads, yet the file's SELinux type/MCS label mismatches the process domain, resulting in `EACCES` and an AVC denial. Changing to `chmod 777` will not fix a MAC mismatch.

### 13.2. Relabel Behavior

Kubernetes and container runtimes can relabel volumes according to `seLinuxOptions`/storage driver support. Some volumes use recursive relabeling, while newer Kubernetes versions can utilize mount options like `-o context=<label>` when the CSI/volume plugin and feature configuration support it.

**Never assert that all CSI drivers support mount-based relabeling.** Check:

- Kubernetes/kubelet version and feature flags.
- CSI driver and `CSIDriver.spec.seLinuxMount` capability where applicable.
- Volume access modes and mount topology.
- Pod/container `seLinuxOptions` / MCS level.
- Attach/mount/relabel duration on volumes with many files.
- Scheduling onto nodes with compatible SELinux/CRI policies.

Changes to SELinux volume labeling can affect startup latency and volume sharing. Test in staging and watch for concurrent mount/label conflict errors.

### 13.3. Shared PVCs and MCS

Two Pods sharing a PVC must carry security contexts compatible with the storage backend and SELinux policy. If each Pod receives a distinct MCS category and the backend/driver does not support appropriate sharing, file access can fail despite valid POSIX modes.

Do not force the same `level` onto every Pod just to make mounts succeed: that can break isolation. Review data ownership, AccessMode, SELinux mount labeling, and platform-approved sharing patterns.

### 13.4. Docker Bind Mount `:z` and `:Z` Are Specific Cases

Some runtimes/container CLIs on SELinux hosts support mount suffixes (`:z` / `:Z`) to relabel host data for shared or private container access. However, they **alter file labels on the host**; never run them carelessly against `/home`, `/etc`, or production directories. Docker/Podman and storage backend semantics vary; never copy those flags directly into Kubernetes YAML where API/CSI does not support them.

### 13.5. Nodes Without SELinux Enabled

`seLinuxOptions` in a PodSpec does not enable SELinux inside the kernel. On nodes lacking SELinux support/enforcement, the setting may yield no MAC protection at all. That is why **runtime verification and node pool classification** matter more than YAML inspection alone.

## 14. Combining Seccomp and AppArmor/SELinux: Intersection of Permissions

### 14.1. Example: Reading a Secret via the Filesystem

A process permitted by its seccomp profile to call `openat` must still pass:

- File read permissions under UID/GID/DAC/ACL.
- AppArmor path rules **or** SELinux domain/type/MCS rules.
- Mount flags (read-only, noexec, nosuid, etc.) and namespace constraints.
- Other controls supported by the distro/kernel/cgroup/LSM.

If AppArmor allows reading `/run/credentials/key.pem`, yet the UID lacks read permission, the open still fails. If the SELinux type is incompatible, access can likewise fail even when DAC permits it.

### 14.2. Example: Syscall Blocked by Seccomp

An API container has no reason to call the `mount` syscall at runtime. If seccomp blocks `mount`, an AppArmor/SELinux allow rule **will not bypass** seccomp. Conversely, if seccomp lets `mount` pass, the kernel can still deny it due to missing capabilities or LSM policy.

### 14.3. Permission Decisions Are Not a Logical Union

Layers generally act so that **multiple checks must all permit**, rather than "one layer allowing is enough." Even so, do not oversimplify every corner case into naive boolean logic: syscall semantics, LSM stacking, and kernel callbacks are complex. Test real operations in a controlled environment.

### 14.4. Can AppArmor and SELinux Coexist?

Linux Security Module stacking depends on kernel build options, LSM ordering, and features/versions. Most Linux distributions use either AppArmor **or** SELinux as the primary MAC policy; never assume both can be fully enabled together on every node. In practice:

- **Seccomp + AppArmor** on AppArmor-enabled nodes.
- **Seccomp + SELinux** on SELinux-enabled nodes.
- Layered with DAC, capabilities, namespaces, read-only filesystems, admission, network policies, and monitoring.

Nodes do not need both LSMs simultaneously to achieve defense-in-depth.

## 15. Choosing the Stack by Node Pool and OS

### 15.1. Deployment Matrix

| Node/Runtime | Seccomp | AppArmor | SELinux | Decision |
|---|---|---|---|---|
| Linux with AppArmor enforce | RuntimeDefault/custom | RuntimeDefault/Localhost | Typically unused | Verify both profiles |
| Linux with SELinux enforcing | RuntimeDefault/custom | Typically unused | Domain/type/MCS | Verify labels and AVC denials |
| Linux missing required MAC LSM | May have seccomp | Not guaranteed | Not guaranteed | Do not schedule MAC-requiring workloads here |
| Windows containers | Linux seccomp inapplicable | No | No | Use Windows-specific security model |
| Mixed amd64/arm64 nodes | Syscall ABIs differ | Node-dependent profiles | Distro-dependent policies | Pin platforms and run compatibility tests |
| Nodes with custom Localhost profiles | JSON files must exist | Profiles must be loaded | Type/label policy must align | Enforce provisioning and scheduling constraints |

Never treat a PodSpec with `appArmorProfile: RuntimeDefault` as proof that an SELinux-only node enforces AppArmor.

### 15.2. Scheduling and Labels

When a workload depends on a custom AppArmor/Localhost profile, the platform can run dedicated node pools provisioned with that profile and apply node affinity/scheduling constraints. Node labels must remain under trusted administrative control so untrusted workloads cannot self-label "profile-ready=true" via Node object updates.

Illustrative fragment:

~~~yaml
spec:
  nodeSelector:
    security.example.invalid/apparmor-approved-v2: "true"
~~~

The label `security.example.invalid/apparmor-approved-v2` is a **placeholder** and does not verify the profile is actually loaded. Prior to release, controllers/platforms must cross-check image/node configuration, profile version audits, and node readiness. Never alter production node labels without authorization.

### 15.3. During Node Replacement or Upgrades

Custom profiles must be re-provisioned whenever nodes are replaced or upgraded. Autoscaling nodes without bootstrap/provisioning guaranteeing profile availability causes Pods to get stuck or, if a policy falls back improperly, loses protection. Test with fresh nodes and scale-out in staging first.

## 16. Pod Hardening Example with Seccomp + AppArmor

### 16.1. Illustrative Deployment

~~~yaml
# TEMPLATE: fake image digest, Namespace/Service not created; DO NOT apply directly.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api-aa-baseline
  namespace: training
spec:
  replicas: 2
  selector:
    matchLabels:
      app: api-aa-baseline
  template:
    metadata:
      labels:
        app: api-aa-baseline
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
        appArmorProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.invalid/training/api@sha256:VERIFIED_DIGEST
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          volumeMounts:
            - name: tmp
              mountPath: /tmp
      volumes:
        - name: tmp
          emptyDir:
            medium: Memory
            sizeLimit: 16Mi
~~~

### 16.2. Why Is Each Field Present?

- `seccompProfile: RuntimeDefault` restricts syscalls per CRI.
- `appArmorProfile: RuntimeDefault` applies the runtime AppArmor profile where supported and enforced by the node.
- `runAsNonRoot` and UID/GID 10001 lower process permissions under DAC.
- `capabilities.drop: ["ALL"]` strips unneeded Linux capabilities.
- `allowPrivilegeEscalation: false` enforces `no_new_privs` per runtime semantics.
- `readOnlyRootFilesystem: true` blocks rootfs writes while `/tmp` `emptyDir` remains writable.
- `automountServiceAccountToken: false` avoids mounting API credentials when unneeded.

None of these fields replace **application authentication/authorization, TLS, data encryption, image verification, secret management, or NetworkPolicy**.

### 16.3. Cases Requiring Adjustment

An API needing a low port may require a port change or `NET_BIND_SERVICE` per policy, never `CAP_SYS_ADMIN`. An app writing temp files needs explicit volumes rather than making rootfs writable. A workload needing Kubernetes API access needs a dedicated ServiceAccount token and RBAC rather than unconditionally removing tokens.

## 17. Pod Hardening Example with Seccomp + SELinux

### 17.1. Conceptually Safe Template

~~~yaml
# TEMPLATE: SELinux runtime assigns appropriate labels automatically; do not hardcode MCS.
apiVersion: v1
kind: Pod
metadata:
  name: api-selinux-baseline
  namespace: training
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.invalid/training/api@sha256:VERIFIED_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: work
          mountPath: /work
  volumes:
    - name: work
      emptyDir:
        sizeLimit: 64Mi
~~~

The template intentionally **omits `seLinuxOptions`** because in most SELinux-enabled setups, the container runtime/platform assigns safe process/file labels and MCS categories based on node configuration. Platform teams must verify SELinux is enforcing and Pod/volume labels are genuinely applied. Do not think "no `seLinuxOptions` means SELinux is off."

### 17.2. When a Custom Level Is Needed

When a platform-managed storage/CSI policy requires a shared label, consider:

~~~yaml
# FIELD ILLUSTRATION ONLY; THIS MCS LEVEL IS NOT A VALUE TO COPY.
securityContext:
  seLinuxOptions:
    level: "s0:c123,c456"
~~~

MCS levels must be centrally managed to avoid collisions; never assign the same level to Pods in different trust domains. PV/volume SELinux labels must be tested in a real environment against CSI/OS version documentation.

### 17.3. Compatibility Conditions

SELinux volume relabeling, CSI drivers, volume sharing, and node kernel policies must align. With a CSI driver lacking a specific mount labeling mode, kubelet/runtime may fall back to another behavior or fail. Never run `chcon -R` manually on a shared PVC just to force all Pods to read it.

## 18. Pod Security Admission and Pod Security Standards

### 18.1. Policy Levels

Kubernetes Pod Security Standards define three levels: **Privileged**, **Baseline**, and **Restricted**. Pod Security Admission (PSA) enforces them per namespace label using `enforce`, `audit`, and `warn` modes. PSS defines **API constraints**; PSA does not verify whether real nodes enforce AppArmor/SELinux.

| Level | Purpose | Suitable For |
|---|---|---|
| Privileged | Minimal constraints; meant for system workloads needing special privileges | Approved and isolated workloads only |
| Baseline | Blocks clearly dangerous configurations while supporting common apps | Minimum bar for many namespaces |
| Restricted | Stronger hardening for least-privilege workloads | Preferred for regular applications where compatible |

### 18.2. Items Related to Seccomp/AppArmor/SELinux

Under PSS for Linux workloads in modern Kubernetes versions:

- **Baseline:** forbids disabling AppArmor via `Unconfined` in controlled fields; restricts custom SELinux type/user/role; restricts unsafe profile settings.
- **Restricted:** requires explicit Seccomp `RuntimeDefault` or `Localhost` (at Pod-level or across all containers) and forbids `Unconfined`.
- **Restricted:** generally requires non-root, `allowPrivilegeEscalation: false`, drop ALL capabilities, and restricted host namespaces/volumes per version.
- Permitted SELinux types and sysctl lists evolve with PSS versions.

**Important:** PSA validates PodSpec fields against the standard; a custom seccomp JSON or AppArmor profile name can still be **overly permissive** while passing API schema checks. Always review profile contents and node readiness.

### 18.3. Example Namespace Labels

~~~yaml
# Namespace governance TEMPLATE; never alter a production namespace for a lab.
apiVersion: v1
kind: Namespace
metadata:
  name: training-restricted
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
~~~

In production, consider **pinning the PSS version** rather than `latest` to avoid unpredictable policy shifts during upgrades. `latest` here illustrates format only; namespace governance and upgrade strategy belong to the platform team.

### 18.4. `warn/audit` Is Not `enforce`

`warn` surfaces warnings to users creating/updating workloads; `audit` logs audit entries, whereas only PSA `enforce` rejects non-compliant requests. Do not claim "the policy blocked it" when a namespace only has `warn`/`audit`. Additional admission controls are required for deeper rules, such as restricting custom profile names to an allowlist.

### 18.5. Windows/Linux Differences

Certain Linux-related PSS controls evaluate based on `spec.os.name` in supported Kubernetes releases. Do not mechanically apply Linux seccomp/AppArmor/SELinux rules to Windows nodes. Mixed-OS workloads need distinct policies and tests.

## 19. Policy Governance for `Localhost` and Exceptions

### 19.1. Why Validating `type` Alone Is Insufficient

A Pod declaring:

~~~yaml
securityContext:
  seccompProfile:
    type: Localhost
    localhostProfile: profiles/allow-everything.json
~~~

passes the `Localhost` enum check even if the JSON file permits virtually every syscall. Similarly, an AppArmor profile named `strong-profile` does not guarantee tight rules or enforce mode.

**Strong governance** combines field schema validation, profile identifier allowlists, integrity/version attestation of profile bytes, and node pool provisioning.

### 19.2. Recommended Controls

1. Profile names have an owner, version, and reviewed source repository.
2. Only platform roles hold permission to alter node-provisioned files/load AppArmor policies.
3. Admission permits only approved profile IDs per workload class.
4. Profile hashes/versions are verified across target nodes.
5. Canary tests validate functionality and check for unexpected denials.
6. Never grant `privileged` or `Unconfined` merely to support an application feature.
7. Exceptions record justification, scope, compensating controls, approver, and expiration date.

### 19.3. Roles and Responsibilities

| Role | Responsibility |
|---|---|
| Application owner | Understands syscalls, file paths, and behaviors needed by the app |
| Platform/SRE | Provisions profiles on nodes, verifies CRI/LSM, manages rollouts |
| Security engineer | Threat modeling, approves policies/exceptions, verifies attack surface |
| Release owner | Ensures canary/rollback readiness and version pinning |
| Incident responder | Triages deny events, preserves evidence, executes containment |
| Compliance/audit | Verifies admission, node state, exceptions, and retention |

### 19.4. Use Audit/Complain Only Within Approved Scope

AppArmor complain mode or seccomp logging helps during profile design; it **does not replace enforce**. In production, require explicit approval and protect sensitive details inside audit logs. For SELinux, switching an entire node to permissive just to troubleshoot one container is usually high risk.

## 20. Essential Complements: Permissions, Mounts, and Networking

### 20.1. Non-Root Still Carries Risk

`runAsNonRoot: true` reduces DAC/privilege risk, yet an app at UID 10001 can still read any file granted to that UID. If a bearer token is mounted read-only to the app, RCE can read/exfiltrate that token. Neither Seccomp nor AppArmor/SELinux prevents the app from sending HTTPS requests to an allowed endpoint; egress policies and app security are still required.

### 20.2. Capabilities and `allowPrivilegeEscalation`

`allowPrivilegeEscalation: false` maps to Linux `no_new_privs` per runtime semantics, blocking certain privilege gains across exec. Drop `ALL` capabilities except approved needs. If a container runs `privileged` or receives overly broad privileges, the confinement value of seccomp/LSM can degrade or disappear.

Never grant `CAP_SYS_ADMIN` so an app can use a syscall blocked by seccomp. They are separate layers, and CAP_SYS_ADMIN expands blast radius substantially.

### 20.3. Read-Only Rootfs and Writable Paths

`readOnlyRootFilesystem: true` blocks rootfs writes inside the container, yet writable PVC/`emptyDir` mounts still exist. With AppArmor, a policy blocking writes to an area adds protection if file modes/mounts shift; with SELinux, labels constrain object access. Do not let RO rootfs lull you into leaving writable volumes, hostPaths, or shared PVCs unprotected.

### 20.4. NetworkPolicy Does Not Replace File Policy

NetworkPolicy, when enforced by the CNI, restricts egress to credential backends or the Internet; it does not stop a process from calling `openat`, spawning threads, or reading files it has permission to read. Seccomp/AppArmor/SELinux do not replace network isolation. Design them together.

### 20.5. Resources and Denial-of-Service

A non-root, seccomp-profiled container can still generate millions of requests or fill a volume if quotas/rate limits are missing. Use `resources.requests/limits`, bounded tmpfs/`emptyDir`, PIDs limits where node-supported, and application rate limiting; avoid relying on liveness restarts to handle CPU throttling or disk pressure.

## 21. When a Syscall Returns `EPERM`: Not Necessarily Seccomp

### 21.1. Sources of `Operation not permitted`

- Seccomp `SCMP_ACT_ERRNO` returning `EPERM`.
- Missing Linux capability for the syscall/operation.
- AppArmor/SELinux MAC denial.
- DAC/ACL or mount flags blocking the operation.
- Namespace/user namespace/kernel security restrictions.
- Application authentication/authorization errors mapped to a similar errno.

**A single `EPERM` line does not identify which layer denied it.** Gather timestamp, syscall, container process, LSM audit, profile state, and node/runtime config.

### 21.2. Distinguishing Signals

| Evidence | Suggests | Insufficient Alone to Conclude |
|---|---|---|
| `Seccomp: 2` in `/proc/1/status` | Seccomp filter mode active | Exact filter rules or which syscall was blocked |
| `Seccomp_filters: N` | N filters reported by kernel | Whether the profile is sufficiently strict |
| `SIGSYS`/`Bad system call` | Possibly seccomp kill/trap | Check exit/signal and kernel logs |
| AppArmor `DENIED` audit event | AppArmor policy blocked operation | Which policy, inode/path, full context |
| SELinux `avc: denied` event | SELinux MAC denial | Whether DAC/other failure also occurred |
| `EACCES` without LSM event | Possibly DAC/ACL, or MAC logging disabled | Need further evidence |
| `Read-only file system` | Mount/rootfs flag blocked write | Not inherently an AppArmor denial |
| `ContainerCreating` + profile error | Localhost profile/node provisioning issue | Check kubelet events/CRI details |

### 21.3. Chronological Diagnostics

Before concluding, collect:

~~~text
Cluster/namespace/Pod UID/container ID:
Node OS/kernel/kubelet/CRI version:
Image digest and architecture:
Effective Pod/Container securityContext:
Syscall/error/event timestamp:
Process PID/UID/GID/capabilities:
Seccomp runtime status/filter count:
AppArmor profile name/mode OR SELinux process/volume labels:
Node audit/LSM event (redacted):
Recent change in image/node/profile/admission:
~~~

Never paste raw command arguments containing tokens, secret file contents, or user data into tickets.

## 22. Reading Seccomp State Safely

### 22.1. Procfs Fields

If the container has a shell/`grep` and `kubectl exec` is authorized in a **lab namespace**, inspect:

~~~bash
kubectl -n training exec POD_NAME -c CONTAINER_NAME -- \
  grep -E '^Seccomp:|^Seccomp_filters:' /proc/1/status
~~~

`Seccomp: 0` normally indicates seccomp disabled, `1` strict mode, `2` filter mode. `Seccomp_filters` may be absent depending on kernel and `/proc` permissions. This shows PID 1 metadata, not a full dump of the OCI seccomp policy. Never claim "`Seccomp: 2` blocks every attack."

### 22.2. Reading PodSpec Without exec

~~~bash
# READ-ONLY; only authorized resources/namespaces.
kubectl -n training get pod POD_NAME \
  -o jsonpath='{.spec.securityContext.seccompProfile.type}{"\n"}'

kubectl -n training get pod POD_NAME \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\t"}{.securityContext.seccompProfile.type}{"\n"}{end}'
~~~

Blank container fields may inherit Pod-level settings; if Pod-level is also blank, runtime behavior depends on `SeccompDefault`/CRI. Never infer `RuntimeDefault` merely from an omitted field.

### 22.3. Runtime Spec

Platform teams can inspect `crictl inspect`/OCI runtimeSpec `linux.seccomp` via CRI, though running node tools generally requires system privileges. **Do not use privileged containers, Docker socket hostPaths, or SSH into production nodes for lab exercises.** Request redacted evidence from the platform team if needed.

## 23. Diagnosing AppArmor Denials and Profile Modes

### 23.1. Checking Process Attachment

~~~bash
# Lab Pod with exec permission; do not print credentials.
kubectl -n training exec POD_NAME -c CONTAINER_NAME -- \
  cat /proc/1/attr/current
~~~

Output such as `approved-api-v2 (enforce)` is meaningful only if that name was genuinely loaded by the platform and attached to the process. A profile named "restrictive" with permissive rules still fails to protect as intended.

### 23.2. Node Audit Logs

AppArmor denial records appear in kernel/audit logs with fields like `apparmor="DENIED"`, `profile=...`, `operation=...`, `name=...`. Exact format varies by distro/audit setup.

Do not require learners to run `dmesg`/`journalctl -k` as root on production nodes. Use synthetic data in labs, or request redacted events from platform operators per access controls.

### 23.3. When a Profile Is Not Loaded

If a Pod requests `Localhost` yet the node lacks the profile, events may show the profile missing or runtime failing to attach it. Diagnose:

1. Is the profile name in PodSpec exact?
2. Did the node load the right profile in the right mode?
3. Did the scheduler place the Pod into a compatible node pool?
4. Do CRI/runtime/kernel support the corresponding API?
5. Did admission/Pod Security Standards reject the profile type?

Fix via provisioning/rollback/scheduling—**never switch an entire node to AppArmor unconfined**.

## 24. Diagnosing SELinux AVCs and Volume Labels

### 24.1. What Is in an AVC?

An SELinux denial record may include `avc: denied`, operation/class, process `scontext`, file `tcontext`, `tclass`, `permissive`, and identifiers. This signals domain/type/MCS or volume label mismatches to analyze.

**Synthetic log** example:

~~~text
type=AVC msg=audit(FAKE): avc: denied { read } for
comm="api" name="report.dat"
scontext=system_u:system_r:container_t:s0:c5,c9
tcontext=system_u:object_r:unlabeled_t:s0
tclass=file permissive=0
~~~

This is not a real kernel log or production evidence. Avoid including sensitive filenames, IPs, or tokens in submissions using real logs.

### 24.2. Checking Labels with Read Permissions

On an **SELinux lab node** with tools available, an authorized admin can run `getenforce`, `ps -eZ`, `ls -Z`, and `ausearch -m AVC,USER_AVC`; these commands may require audit log read privileges. Never alter node labels/policies during a read-only lab.

### 24.3. When DAC Allows Yet SELinux Denies

A process whose UID/GID has read mode can still hit `EACCES` due to label mismatch. Evaluate process domain, volume label/MCS, CSI mount semantics, and policy; never run `chmod 777`, `chcon -R`, or `setenforce 0` as a quick fix on shared storage.

### 24.4. SELinux Relabeling and Large Volumes

Recursive relabeling of many files can slow mounts/startups; newer mount-option labeling can reduce cost when Kubernetes feature flags, drivers, and access modes support it. If a Pod gets stuck during volume attach, inspect kubelet/CSI events and labeling mode rather than blaming app code.

### 24.5. Resolving Conflicts Between Pods Sharing a Volume

Two Pods with different SELinux levels may lack uniform access to a volume labeled for a single Pod. Use a platform-approved data-sharing architecture; never assign identical MCS levels across all tenants.

## 25. Distinguishing RuntimeDefault, Localhost, and Effective State

| Kubernetes Config | Dependencies | Required Evidence |
|---|---|---|
| Seccomp `RuntimeDefault` | Kernel seccomp + CRI default profile | PodSpec, runtime process mode, CRI profile |
| Seccomp `Localhost` | JSON at exact path on kubelet node | Node file/version + runtimeSpec |
| Seccomp `Unconfined` | No syscall restriction via seccomp | Policy exception, blast radius |
| AppArmor `RuntimeDefault` | AppArmor-enabled node + runtime profile | `/proc/1/attr/current`, node readiness |
| AppArmor `Localhost` | Profile name loaded on node | Profile name/mode/hash and Pod attachment |
| AppArmor `Unconfined` | No AppArmor confinement | Admission exception and threat analysis |
| SELinux runtime default | SELinux-enabled/enforcing node + runtime labels | `getenforce`, process label, volume labels |
| SELinux custom `seLinuxOptions` | Distro policy + MCS/CSI support | PodSpec, AVC/label tests |

A `PodSpec YAML` proves only **requested configuration**, not end-to-end enforcement. Combine admission results, node capabilities, container runtime state, app behavior, and audit logs.

## 26. General Rules for Labs: Never Use Production Hosts or Clusters

### 26.1. Scope

Labs A–F use the Python standard library and **synthetic data**, runnable on a laptop or secret-free sandbox. Lab G performs read-only metadata checks on an **authorized** Kubernetes namespace. Lab H is a tabletop exercise making no cluster changes.

No lab step requires:

- Running a `privileged`, hostPID, hostNetwork, or sensitive hostPath Pod.
- Mounting Docker/containerd sockets, node `/proc`, or `/sys` to probe the host.
- Loading/replacing AppArmor/SELinux node policies or toggling enforcement.
- Running `setenforce 0`, `aa-complain`/`aa-disable`, editing kubelet config, or restarting daemons.
- Invoking dangerous syscalls to see if the kernel blocks them.
- Triggering kernel panics, fork bombs, memory/disk exhaustion, or scanning other namespaces' security events.
- Reading Secret contents, private keys, or copying raw production logs.

### 26.2. Lab Outcomes

Each lab reports `PASS`, `FAIL`, or `NOT_EXECUTED` with evidence. A simulation PASS validates only the fixture logic—it **does not prove** kubelet/kernel/LSM enforcement on a production cluster.

### 26.3. Recognizing Impact When Running Real Tests

If a formal test environment exists for syscall denials/AppArmor/SELinux, Platform must isolate nodes/namespaces, set explicit permissions and test windows, keep profile backups/rollbacks, watch restarts/error rates, and obtain approval. Never turn a simulation lab into kernel fuzzing.

## 27. Lab A — Reading SecurityContext and Determining Profile Precedence

### 27.1. Objective

Identify which containers inherit `seccompProfile`/`appArmorProfile` from the Pod, which override them, and which profile types require verification. Uses only Python dictionaries representing a synthetic PodSpec, with no Kubernetes connection.

### 27.2. Fixture

~~~python
# PYTHON STANDARD LIBRARY ONLY — not actual Kubernetes admission.
pod = {
    "spec": {
        "securityContext": {
            "seccompProfile": {"type": "RuntimeDefault"},
            "appArmorProfile": {"type": "RuntimeDefault"},
        },
        "initContainers": [
            {"name": "init-config", "securityContext": {}},
        ],
        "containers": [
            {"name": "api", "securityContext": {}},
            {
                "name": "worker",
                "securityContext": {
                    "seccompProfile": {
                        "type": "Localhost",
                        "localhostProfile": "approved/worker-v2.json",
                    },
                    "appArmorProfile": {
                        "type": "Localhost",
                        "localhostProfile": "approved-worker-v2",
                    },
                },
            },
        ],
    }
}


def effective_profile(pod_spec, container, field):
    container_value = (container.get("securityContext") or {}).get(field)
    if container_value is not None:
        return container_value
    return (pod_spec.get("securityContext") or {}).get(field)


results = {}
for entry in pod["spec"]["initContainers"] + pod["spec"]["containers"]:
    results[entry["name"]] = {
        "seccomp": effective_profile(pod["spec"], entry, "seccompProfile"),
        "apparmor": effective_profile(pod["spec"], entry, "appArmorProfile"),
    }

assert results["api"]["seccomp"]["type"] == "RuntimeDefault"
assert results["init-config"]["apparmor"]["type"] == "RuntimeDefault"
assert results["worker"]["seccomp"]["type"] == "Localhost"
assert results["worker"]["seccomp"]["localhostProfile"].endswith(".json")
assert results["worker"]["apparmor"]["localhostProfile"] == "approved-worker-v2"
print("LAB_A_PASS_POD_CONTAINER_PRECEDENCE")
~~~

### 27.3. Explanation

`api` and `init-config` inherit Pod-level `RuntimeDefault`. `worker` overrides both profiles. However:

- JSON `approved/worker-v2.json` must exist under kubelet's seccomp profile root on the node.
- AppArmor profile `approved-worker-v2` must be **preloaded with the exact name**.
- `RuntimeDefault` depends on the real runtime/node; exact syscall rules cannot be deduced from a dictionary.
- The fixture does not cover ephemeral containers or other Kubernetes validations.

### 27.4. Extension Exercise

Add a sidecar with AppArmor `Unconfined` to the fixture and write a rule flagging it. Where Pod Security Standards Restricted forbids that override, block it via real admission; a Python fixture cannot guarantee kernel enforcement.

## 28. Lab B — Simulating Seccomp Syscall Allow/Deny

### 28.1. Objective

Understand profile selection by **syscall requirements** without executing any dangerous syscall. Synthetic scenario: an HTTP API needs `read`/`write`/`futex`/`epoll_wait` but does not need syscalls modifying namespaces/mounts.

### 28.2. Simulation Script

~~~python
# SIMULATION ONLY — no seccomp filter is actually installed.
needed = {"read", "write", "futex", "epoll_wait", "openat"}
disallowed_by_sample = {"mount", "unshare", "bpf", "perf_event_open"}
observed = [
    "read",
    "write",
    "futex",
    "epoll_wait",
    "openat",
    "mount",
]


def simulated_decision(syscall_name):
    if syscall_name in disallowed_by_sample:
        return "DENY_IN_FIXTURE"
    if syscall_name in needed:
        return "ALLOW_IN_FIXTURE"
    return "REQUIRES_REVIEW"


results = [(name, simulated_decision(name)) for name in observed]
print(results)
assert simulated_decision("mount") == "DENY_IN_FIXTURE"
assert simulated_decision("futex") == "ALLOW_IN_FIXTURE"
assert simulated_decision("clone3") == "REQUIRES_REVIEW"
print("LAB_B_PASS_STATIC_POLICY_REASONING")
~~~

### 28.3. Do Not Extrapolate the Script into a Linux Profile

This is not a seccomp-BPF/OCI JSON profile. The `needed` set is incomplete for any real app; the same syscall can have multiple argument variants, and newer runtimes/libraries/kernels may invoke different calls. `mount` can be denied by capabilities/LSM even if seccomp allows it; never verify by calling real syscalls on production nodes.

### 28.4. Questions

1. Why shouldn't you build a production allowlist solely from syscalls seen in startup logs?
2. If the app uses ARM64 architecture, what must be verified about syscall numbers/profiles?
3. If Seccomp returns `EPERM`, will AppArmor necessarily emit a DENIED audit event?
4. If the policy action is `KILL_PROCESS`, why might liveness/startup behavior be impacted?

## 29. Lab C — Classifying Seccomp, AppArmor, SELinux, and DAC via Synthetic Events

### 29.1. Objective

Use **synthetic logs** to diagnose the correct control layer and identify missing evidence. Do not collect real node logs.

### 29.2. Event Fixtures

~~~python
events = [
    {"id": "a", "message": "audit seccomp syscall=999 action=SCMP_ACT_ERRNO errno=1"},
    {"id": "b", "message": 'apparmor="DENIED" profile="approved-api" operation="open"'},
    {"id": "c", "message": "avc: denied { read } scontext=container_t tcontext=unlabeled_t"},
    {"id": "d", "message": "write failed: Read-only file system"},
    {"id": "e", "message": "open failed: Permission denied"},
    {"id": "f", "message": "container create failed: AppArmor localhost profile not loaded"},
]


def classify(message):
    lower = message.lower()
    if "seccomp" in lower:
        return "SECCOMP_EVIDENCE"
    if "apparmor" in lower and "denied" in lower:
        return "APPARMOR_DENIAL"
    if "avc: denied" in lower:
        return "SELINUX_AVC_DENIAL"
    if "apparmor" in lower and "not loaded" in lower:
        return "NODE_PROFILE_PROVISIONING"
    if "read-only file system" in lower:
        return "FILESYSTEM_MOUNT_RO"
    if "permission denied" in lower:
        return "AMBIGUOUS_PERMISSION_ERROR"
    return "UNKNOWN"


outcome = {event["id"]: classify(event["message"]) for event in events}
assert outcome == {
    "a": "SECCOMP_EVIDENCE",
    "b": "APPARMOR_DENIAL",
    "c": "SELINUX_AVC_DENIAL",
    "d": "FILESYSTEM_MOUNT_RO",
    "e": "AMBIGUOUS_PERMISSION_ERROR",
    "f": "NODE_PROFILE_PROVISIONING",
}
print(outcome)
print("LAB_C_PASS_LOG_CLASSIFICATION_FIXTURE")
~~~

### 29.3. In Real Incident Handling

Real audit records do not necessarily contain these exact strings; `seccomp` events may be missing or collected from a different pipeline. Correlate timestamps, process/container IDs, **redacted** syscall arguments, PodSpecs, and node policies. If only `Permission denied` is observed, mark `AMBIGUOUS` rather than blaming SELinux automatically.

### 29.4. Question

If an AppArmor event reports a denied `write` while the Pod has `readOnlyRootFilesystem: true`, can **multiple causes be simultaneously true**? Yes. That does not make the AppArmor event meaningless, yet you must determine which mechanism actually blocked the operation and fix the right layer based on evidence.

## 30. Lab D — AppArmor Path Policy and Limitations of String Checking

### 30.1. Objective

Simulate a path-based policy for an API needing only to read `/app/config/` and write `/work/`. The lab illustrates the difference between a **path contract** and a real AppArmor profile, without installing AppArmor or reading files outside a dedicated directory.

### 30.2. Illustrative Script

~~~python
import posixpath

# NOT an AppArmor parser; business path check only.
READ_ROOT = "/app/config"
WRITE_ROOT = "/work"


def below_directory(candidate, root):
    if not candidate.startswith("/"):
        return False
    normalized = posixpath.normpath(candidate)
    return normalized == root or normalized.startswith(root + "/")


def simulated_policy(operation, path):
    if operation == "read" and below_directory(path, READ_ROOT):
        return "ALLOW_LOGICAL_READ"
    if operation == "write" and below_directory(path, WRITE_ROOT):
        return "ALLOW_LOGICAL_WRITE"
    return "DENY_LOGICAL_POLICY"


cases = [
    ("read", "/app/config/app.yaml"),
    ("write", "/work/report.txt"),
    ("write", "/app/config/app.yaml"),
    ("read", "/run/credentials/token"),
    ("write", "/work/../etc/shadow"),
    ("read", "/app/configuration/not-config.yaml"),
]
observed = [simulated_policy(op, path) for op, path in cases]
assert observed == [
    "ALLOW_LOGICAL_READ",
    "ALLOW_LOGICAL_WRITE",
    "DENY_LOGICAL_POLICY",
    "DENY_LOGICAL_POLICY",
    "DENY_LOGICAL_POLICY",
    "DENY_LOGICAL_POLICY",
]
print("LAB_D_PASS_FIXTURE_ONLY", observed)
~~~

### 30.3. Simulation Gaps That Must Be Acknowledged

`posixpath.normpath` and string prefix checks **do not handle symlinks, bind mounts, race/TOCTOU, or inode labels**. This script is not an AppArmor policy and must not be used as filesystem protection in production. A real AppArmor profile enforces at the LSM hook, yet applications still need object authorization, trusted directory handling, and a threat model covering symlinks/paths.

### 30.4. Why `chmod` Alone Is Not Enough

If AppArmor blocks writes to `/app/config`, changing the file to `chmod 777` will not make the AppArmor policy allow it. Conversely, if AppArmor permits a path while DAC denies it, the operation still fails. That is why DAC and MAC must be distinguished.

## 31. Lab E — SELinux Domain/Type/MCS Using a Bounded Fixture

### 31.1. Objective

Observe the difference between POSIX file mode `0644` and SELinux label permissions. The lab simulates `container_t`, `container_file_t`, and MCS categories without creating or modifying SELinux labels on a real host.

### 31.2. Script

~~~python
# Highly simplified academic model; does not simulate the SELinux policy engine.
subjects = [
    {"name": "pod-A", "domain": "container_t", "mcs": "s0:c11,c12"},
    {"name": "pod-B", "domain": "container_t", "mcs": "s0:c21,c22"},
]
objects = [
    {"name": "volume-A", "type": "container_file_t", "mcs": "s0:c11,c12"},
    {"name": "volume-B", "type": "container_file_t", "mcs": "s0:c21,c22"},
    {"name": "unlabeled", "type": "unlabeled_t", "mcs": "s0"},
]


def simplified_selinux_read(subject, obj):
    if subject["domain"] != "container_t":
        return "DENY_UNKNOWN_DOMAIN"
    if obj["type"] != "container_file_t":
        return "DENY_OBJECT_TYPE"
    if subject["mcs"] != obj["mcs"]:
        return "DENY_MCS_MISMATCH"
    return "ALLOW_IN_SIMPLIFIED_FIXTURE"


results = {
    (sub["name"], obj["name"]): simplified_selinux_read(sub, obj)
    for sub in subjects for obj in objects
}
assert results[("pod-A", "volume-A")] == "ALLOW_IN_SIMPLIFIED_FIXTURE"
assert results[("pod-A", "volume-B")] == "DENY_MCS_MISMATCH"
assert results[("pod-A", "unlabeled")] == "DENY_OBJECT_TYPE"
print(results)
print("LAB_E_PASS_LABEL_MODEL_FIXTURE")
~~~

### 31.3. Limitations

Real SELinux evaluates allow rules by type/class/permission, roles/users, MLS/MCS dominance, and distro policy; string-equality comparison on `mcs` **is not** the real SELinux algorithm. The script illustrates why **Pods with identical file modes yet different levels can experience different permissions**.

### 31.4. Questions

1. If a file has POSIX mode `0666` yet SELinux denies access, can `chmod` fix the MAC policy?
2. If every tenant shares the same MCS, how does data-isolation risk increase?
3. Why should `s0:c123,c456` not be hardcoded across all Pods?
4. Which CSI drivers support SELinux mount options, and what are the feature gate/version conditions?

## 32. Lab F — Checking Baseline Config in Python Without Calling Kubernetes

### 32.1. Objective

Detect `Unconfined`, `privileged`, missing `allowPrivilegeEscalation=false`, and missing capability drops across Pod fixtures. This is a **simulated linter**, not a substitute for Kubernetes Pod Security Admission or admission webhooks.

### 32.2. Code

~~~python
fixtures = [
    {
        "name": "baseline-app",
        "podSeccomp": "RuntimeDefault",
        "podAppArmor": "RuntimeDefault",
        "containers": [
            {
                "name": "api",
                "privileged": False,
                "noPrivilegeEscalation": True,
                "dropAll": True,
                "seccomp": None,
                "apparmor": None,
            }
        ],
    },
    {
        "name": "dangerous-debug",
        "podSeccomp": "RuntimeDefault",
        "podAppArmor": "RuntimeDefault",
        "containers": [
            {
                "name": "debug",
                "privileged": True,
                "noPrivilegeEscalation": False,
                "dropAll": False,
                "seccomp": "Unconfined",
                "apparmor": "Unconfined",
            }
        ],
    },
    {
        "name": "partial-init",
        "podSeccomp": None,
        "podAppArmor": None,
        "containers": [
            {
                "name": "init",
                "privileged": False,
                "noPrivilegeEscalation": True,
                "dropAll": True,
                "seccomp": None,
                "apparmor": "RuntimeDefault",
            }
        ],
    },
]


def evaluate(pod):
    findings = []
    for container in pod["containers"]:
        sc = container["seccomp"] or pod["podSeccomp"]
        aa = container["apparmor"] or pod["podAppArmor"]
        if container["privileged"]:
            findings.append("PRIVILEGED:" + container["name"])
        if not container["noPrivilegeEscalation"]:
            findings.append("ESCALATION:" + container["name"])
        if not container["dropAll"]:
            findings.append("CAPABILITIES:" + container["name"])
        if sc not in {"RuntimeDefault", "Localhost"}:
            findings.append("SECCOMP:" + container["name"])
        if aa not in {"RuntimeDefault", "Localhost"}:
            findings.append("APPARMOR_UNVERIFIED:" + container["name"])
    return findings


report = {item["name"]: evaluate(item) for item in fixtures}
assert report["baseline-app"] == []
assert len(report["dangerous-debug"]) == 5
assert "SECCOMP:init" in report["partial-init"]
print(report)
~~~

### 32.3. What the Lab Does Not Claim

Omitting AppArmor `RuntimeDefault` from the spec does not prove the app lacks an AppArmor profile on a supporting node: the runtime/node may apply a default. The linter enforces **explicit AppArmor** to require evidence, which does not mirror all PSS rules. On SELinux-only nodes, requiring AppArmor is inappropriate; real policies must account for node pool classes and org standards. For seccomp, PSS Restricted has explicit requirements.

### 32.4. Upgrading to a Real Policy

When translating to OPA/Kyverno/ValidatingAdmissionPolicy or CI:

- Parse the effective Kubernetes schema, covering regular/init/ephemeral containers.
- Distinguish nil values, Pod-level inheritance, and container overrides.
- Check PSS versions, OS, and supported LSMs.
- Allowlist `Localhost` profile names/paths alongside platform-approved versions.
- Support time-bound exceptions with reviews and clear denial feedback.
- Never trust client-supplied labels like "profileVerified=true" as evidence.

## 33. Lab G — Read-Only Inspection of a Real Pod Without Modifying Profiles

### 33.1. Prerequisites

Use only an **authorized lab namespace** and real resources owned by your team or shared by Platform with `get/list` and optionally `pods/exec`. Without a cluster or permissions, analyze the illustrative PodSpecs in sections 16/17 and record `NOT_EXECUTED`.

### 33.2. Inspect Effective `securityContext` via API

~~~bash
# Read-only API calls, replace placeholders.
kubectl -n training get pod POD_NAME \
  -o jsonpath='{.spec.securityContext.seccompProfile.type}{"\n"}'

kubectl -n training get pod POD_NAME \
  -o jsonpath='{.spec.securityContext.appArmorProfile.type}{"\n"}'

kubectl -n training get pod POD_NAME \
  -o jsonpath='{.spec.securityContext.seLinuxOptions.level}{"\n"}'

kubectl -n training get pod POD_NAME \
  -o jsonpath='{range .spec.containers[*]}{.name}{" sc="}{.securityContext.seccompProfile.type}{" aa="}{.securityContext.appArmorProfile.type}{"\n"}{end}'

kubectl -n training get pod POD_NAME \
  -o jsonpath='{range .spec.initContainers[*]}{.name}{" sc="}{.securityContext.seccompProfile.type}{" aa="}{.securityContext.appArmorProfile.type}{"\n"}{end}'
~~~

Empty fields require checking Pod-level inheritance and kubelet defaults/OS support; never fill in `RuntimeDefault` by assumption. For `appArmorProfile.Localhost`/`seccompProfile.Localhost`, also query `localhostProfile` via JSONPath where present.

### 33.3. Inspect Process State Where Authorized

~~~bash
# OPTIONAL; read-only inside a designated Linux lab container.
kubectl -n training exec POD_NAME -c CONTAINER_NAME -- \
  grep -E '^Seccomp:|^Seccomp_filters:' /proc/1/status

kubectl -n training exec POD_NAME -c CONTAINER_NAME -- \
  cat /proc/1/attr/current
~~~

`kubectl exec` requires permission to create remote exec sessions (beyond `get pods`) and a container containing `grep`/`cat`. If a distroless image lacks utilities, never swap images or attach a privileged sidecar just to run the lab.

### 33.4. Read Events and Conditions

~~~bash
kubectl -n training get pods -o wide
kubectl -n training get events --sort-by=.lastTimestamp
~~~

Events can contain node names, paths, or error details and must be redacted before sharing; avoid printing full Pod YAML/Secrets to public logs. `get events` may be denied by RBAC—do not request elevated privileges just to complete the step.

### 33.5. Observation Sheet

| Question | Evidence |
|---|---|
| PodSpec seccomp type? | Pod/container `seccompProfile` |
| Runtime has seccomp filter? | `/proc/1/status` if authorized |
| AppArmor profile enforcing? | `/proc/1/attr/current` on appropriate node |
| SELinux active? | Node/kernel/LSM + process/volume labels from Platform |
| Localhost profiles present? | Platform inventory/version on node pool |
| Init/sidecars share baseline? | PodSpec of every container |
| Any denial events? | Runtime audit/events by timestamp |
| What does PodSecurity Admission enforce? | Namespace PSA labels and admission results |

### 33.6. Lab Conclusion

**PASS** when collected real data is interpreted accurately, read-permission limitations are noted, and no secrets are exposed. Never report "SELinux enforcement verified" solely from `seLinuxOptions` in YAML without node evidence.

## 34. Lab H — Tabletop: Localhost Profile Rollout Breaks on New Nodes

### 34.1. Synthetic Scenario

~~~text
09:00 Platform approves custom seccomp profile api-v2.json.
09:05 AppArmor profile approved-api-v2 is loaded on 3 existing node pool nodes.
09:10 CI passes because YAML declares Localhost seccompProfile and Localhost AppArmor.
09:20 Cluster autoscaler provisions 2 new nodes; bootstrap misses the AppArmor profile.
09:25 A Pod schedules onto a new node and gets stuck in ContainerCreating.
09:30 Another Pod on an old node runs, yet API returns EPERM
      because the new seccomp allowlist omitted a syscall on an error path.
09:40 Ops proposes switching all Pods to Unconfined and deploying immediately.
~~~

This is **synthetic** data and does not require triggering cluster autoscaling, seccomp denials, or loading real AppArmor profiles.

### 34.2. Role Assignment

| Role | Decision Required |
|---|---|
| Application owner | Is the error-path syscall genuinely needed and safe? |
| Platform | Do new nodes carry both Localhost profiles at the right version? |
| Security | How does profile v2 change the threat model/permissions? |
| SRE | Can we roll back to known-good v1 or reschedule safely? |
| Release owner | Canaries/retries/Pod availability budgets? |
| Incident lead | Current impact scope and containment measures? |

### 34.3. Expected Response

1. Halt expansion of the v2 rollout while error rates rise.
2. Preserve evidence: Pod UIDs, node IDs, events, container errors, profile names/hashes, denied syscalls/timestamps.
3. Inspect node bootstrap and profile provisioning for the autoscaled node pool.
4. Where needed, roll back to the **approved v1 profile**/prior image release and apply appropriate scheduling constraints rather than `Unconfined`.
5. Update profile v2 with the legitimately needed syscall, obtain code-owner review, and retest across all architectures/node pools.
6. Add policies/gates blocking scheduling when profiles are missing.
7. Run a canary under load and error paths, measuring restarts, `EPERM`/`EACCES`, and application SLOs.
8. Continue rollout only after criteria pass; record owners and preventive actions.

### 34.4. Questions

1. Why is CI checking only that YAML says `Localhost` insufficient?
2. Where does seccomp profile v2 JSON reside, versus AppArmor profile v2?
3. When does a Pod stick in `ContainerCreating` due to a missing node profile, compared to runtime `EPERM`?
4. Why is enabling `Unconfined` cluster-wide a high-risk security change?
5. If a node pool runs SELinux instead of AppArmor, how must the technology-selection policy adapt?

### 34.5. Deliverable

A table with timeline + root cause hypotheses + evidence + mitigation/rollback + change owner + canary validation. Never attribute all issues to seccomp without audit evidence.

## 35. CI/CD Strategy and Runtime Verification

### 35.1. Recommended Gates

~~~mermaid
flowchart TD
  SRC["Source code + Dockerfile"] --> IMG["Build approved image / SBOM / CVE scan"]
  IMG --> PLAN["Select seccomp + AppArmor/SELinux policy"]
  PLAN --> STATIC["Manifest schema + PSS + profile allowlist checks"]
  STATIC --> PROF["Review/verify custom profile bytes on nodes"]
  PROF --> TEST["Integration tests on representative kernel/CRI/LSM nodes"]
  TEST --> CAN["Canary rollout with denial/latency/restart metrics"]
  CAN --> VERIFY["Runtime process state + LSM audit evidence"]
  VERIFY --> PROM["Promote exact image and profile versions"]
  CAN -->|"Fail"| ROLLBACK["Rollback approved profile/release, investigate"]
~~~

### 35.2. Separate Artifact Identities

A release must track **three items**:

1. Image digest/platform (exact bytes deployed).
2. Seccomp profile version/hash/runtime default identity.
3. AppArmor profile name/mode/version **or** SELinux policy + process/volume labels.

Pinning only the image digest while node seccomp/AppArmor profiles shift can alter the behavior of the same image. Upgrading a profile while keeping the image version constant still requires an audit record.

### 35.3. Static Checks Do Not Prove Enforcement

A CI linter can mandate `seccompProfile.type=RuntimeDefault`, `appArmorProfile.type=RuntimeDefault`, and an SELinux policy-approved node pool. Yet:

- A node may not support AppArmor.
- The container runtime's default profile may change after an update.
- `Localhost` files may not have been distributed.
- An AppArmor Localhost profile may be loaded in complain mode.
- An SELinux node may be running in permissive mode.
- CSI volume labels may differ from assumptions.

Therefore, runtime verification must check these on the actual target node pools rather than relying solely on manifests.

### 35.4. Policy-as-Code Skeleton

~~~yaml
# MODEL ONLY, NOT a native K8s admission schema.
pod_security_runtime_policy:
  linux:
    seccomp:
      require_explicit_runtime_default_or_approved_localhost: true
      forbid_unconfined: true
    lsm:
      apparmor_nodes:
        require_runtime_default_or_approved_localhost: true
        verify_enforce_mode: true
      selinux_nodes:
        require_enforcing_on_node: true
        require_approved_types_and_mcs_policy: true
        verify_volume_labeling: true
    privileges:
      forbid_unapproved_privileged: true
      require_nonroot_where_supported: true
      require_no_privilege_escalation: true
      require_drop_all_capabilities: true
    storage:
      prohibit_unapproved_hostpath_and_runtime_socket: true
      use_readonly_rootfs_where_supported: true
      limit_writable_volumes: true
    release:
      check_node_profile_inventory: true
      require_canary_verification: true
      require_incident_rollback_owner: true
~~~

These fields state **organizational requirements** only. Enforcement requires translating them into ValidatingAdmissionPolicy, Kyverno/OPA/Gatekeeper, cluster/node configs, and real CI checks, plus tests for exceptions and node-specific characteristics.

### 35.5. Node Updates and Rollback

A kernel/CRI/AppArmor/SELinux upgrade can change default behavior. Releases need compatibility checks, canary node pools, log/audit monitoring, and safe rollbacks. Never use `--privileged` as a "rollback" flag since it bypasses multiple protection layers.

## 36. Operational Observability: Logs, Metrics, and Alerts

### 36.1. Useful Metrics

| Metric/Signal | Purpose | Limitation |
|---|---|---|
| Seccomp denied syscall count | Detect blocked app behavior/attacks | Depends on kernel/audit pipeline; not all denials log |
| AppArmor DENIED events | Trace profile/path permissions | May contain sensitive paths |
| SELinux AVC denials | Correlate process context and object labels | Distinguish permissive vs. enforcing |
| Pod starts blocked by missing profile | Node provisioning drift | Requires events/CRI logs; not itself a syscall violation |
| Pod restarts/CrashLoopBackOff | Availability impact from bad profiles | Does not by itself prove seccomp caused it |
| Application `EPERM/EACCES` errors | Operation failures | Multiple layers can yield the same errno |
| Node profile hash/version drift | Differences across worker nodes | Requires reliable inventory and updates |
| SELinux relabel duration | Slow volume attach/mount | Depends on CSI/feature gates |
| Seccomp mode/filter count | Verify processes have filters | Does not reveal full profile allowlist |
| Policy violations/admission denials | Block non-compliant configs | Does not confirm node enforcement |

### 36.2. Do Not Turn Security Logs into a Secret Leak Channel

AppArmor/SELinux audit records can expose file paths, command names, process IDs, and network endpoints; seccomp tracing can leak arguments. Apply redaction, log pipeline RBAC, retention limits, encryption, and correlation IDs. Never post raw node audit logs to public chats or tickets.

### 36.3. Actionable Alerts

- Abnormal spike in Seccomp deny events after rollout.
- AppArmor/SELinux denials coinciding with rising error rates or 5xx responses.
- A new node pool missing `Localhost` profiles, preventing Pods from starting.
- Any Pod running `Unconfined` or `privileged` outside the allowlist.
- SELinux switching from enforcing to permissive without change approval.
- Node kernel/runtime profile/version diverging from baseline post-upgrade.
- PVC mount label mismatches causing multiple Pods to stay NotReady.
- Container runtime reporting inability to load a security profile.

Alert thresholds must reflect workload baselines and time windows; a single denial can mean the policy is doing its job rather than a critical incident. Prioritize correlation with attack indicators and user-facing SLOs.

### 36.4. Two Dashboards to Keep Separate

**Security posture dashboard:** profile coverage, modes, privileged/unconfined exceptions, node policy drift, denied operations, default/Localhost profile versions.

**Service health dashboard:** Ready replicas, restart rates, request success/latency, volume mount durations, CPU/memory, queue depth. Combine both views to spot policy-induced regressions without jumping to "turn off security to recover."

## 37. Runbook When Seccomp/AppArmor/SELinux Causes Errors or Anomalies

### 37.1. Rapid Triage

~~~mermaid
flowchart TD
  ALERT["Pod crash / EPERM / EACCES / denial alert"] --> START{"Can container start?"}
  START -->|"No"| PROV["Admission / Localhost profile / node capability / mount labeling"]
  START -->|"Yes"| ERR{"Any LSM/kernel audit evidence?"}
  ERR -->|"Seccomp"| SC["Correlate syscall + profile action + runtime version"]
  ERR -->|"AppArmor"| AA["Profile name/mode + operation/path"]
  ERR -->|"SELinux"| SE["scontext/tcontext/tclass + MCS + CSI mount"]
  ERR -->|"Unclear"| OTHER["UID/GID/DAC/capability/mount/readOnly/node"]
  PROV --> FIX["Contain, preserve evidence, approved remediation"]
  SC --> FIX
  AA --> FIX
  SE --> FIX
  OTHER --> FIX
  FIX --> CANARY["Re-test in staging/canary"]
  CANARY --> VERIFY["Check security enforcement + application SLO"]
~~~

### 37.2. First Priorities

1. Confirm cluster/namespace, Pod/container UID, node/architecture, image digest, and failure start time.
2. Identify the latest change: code, image, seccomp profile, AppArmor profile, SELinux policy/CSI, kernel/CRI.
3. Read **redacted events and logs** without sharing raw tokens.
4. Establish what `securityContext` requested versus what the node actually enforced.
5. Locate audit denials tied to the exact process/time; if evidence is absent, keep the hypothesis unconfirmed.
6. Never alter production security baselines without risk approval/change control.

### 37.3. When the Container Fails to Start

Possible causes:

- `Localhost` seccomp JSON missing from kubelet's profile root.
- AppArmor profile name unloaded/not enforcing/incompatible.
- Node lacks AppArmor while Pod explicitly requests a profile.
- PSA/admission blocks `Unconfined`, `privileged`, or custom SELinux types.
- Runtime/CRI does not support the specific security context field.
- SELinux volume label/mount conflict fails volume setup.
- Image/entrypoint/resource failure independent of LSMs.

Actions: check events, compatibility, profile provisioning, and rollout history. Use a known-good profile release and managed node pool; never test root/capabilities directly in production.

### 37.4. When the Container Runs Yet an Operation Fails

1. Identify the exact operation: file read/write, process spawn, socket, namespace, signal, etc.
2. Check errno/signal and scrubbed application stack traces.
3. Check seccomp filter action/CRI runtime profile.
4. Check matching AppArmor denials or SELinux AVCs.
5. Check DAC/ACLs, UID/GID, capabilities, read-only mounts, and namespace constraints.
6. Test the fix in a comparable staging environment with synthetic data.
7. Expand privileges by the smallest increment necessary after security review.

### 37.5. When Workload Compromise Is Suspected

An unusual deny event could indicate:

- Legitimate app needing a new syscall after an upgrade.
- An out-of-spec probe/tool running inside the container.
- A malicious payload/RCE attempting a risky syscall.
- An untested library or init script.

Triage with AppSec/IR using preserved audit logs, image IDs, process identities, and network activity. Where genuine suspicion exists, isolate egress/traffic and rotate credentials per runbook; **never treat a seccomp-blocked syscall as proof the workload was not compromised**.

### 37.6. Rollback Must Not Mean Dropping Protections

Reasonable priority order:

1. Fix the app so it does not require the unsafe operation.
2. Fix configuration/volume labels/file ownership under least privilege.
3. Roll back to an approved known-good image/profile.
4. Craft a minimal profile change, test, and canary.
5. Request a temporary exception only when truly necessary, with owner, scope, and expiration.

Never flip an entire namespace to `Unconfined` or an entire node to `SELinux permissive` as a reflex to "restore availability."

### 37.7. Closing an Incident with Verification

An incident can close when evidence confirms:

- Legitimate operations meet SLOs after the fix.
- Unauthorized operations remain blocked at the intended layer.
- Pods no longer crash/restart from profile mismatches.
- Seccomp/AppArmor/SELinux runtime state matches policy.
- New/autoscaled nodes carry the right profile/version.
- CI/admission tests and rollback runbooks are updated.
- No secrets/credentials leaked in logs or incident artifacts.

## 38. Diagnostic Comparison Table by Symptom

| Symptom | Reasonable Hypotheses | What Not to Do |
|---|---|---|
| `RuntimeDefault` Pod crashes immediately | Needed syscall blocked by default policy, or unrelated app bug | Blame seccomp purely from restart count |
| `Localhost` container won't start | Profile file/name missing, arch mismatch, CRI error | Switch to Unconfined without investigating |
| `Seccomp: 2` yet app reads secrets | Filter does not filter file paths; app allowed syscall and data | Declare seccomp completely failed |
| AppArmor `DENIED` reading path | Profile forbids access or path mapping mismatch | Chmod 777 |
| SELinux `avc: denied` on PVC | Label/MCS mismatch or policy denies operation | Run `setenforce 0` on node |
| `EACCES` with no audit record | DAC, MAC logging disabled, readOnly mounts, ACL | Assert a single certain cause |
| `EPERM` creating namespace | Seccomp, capabilities, LSM, kernel/userns restrictions | Enable `CAP_SYS_ADMIN` unconditionally |
| `SIGSYS` after changing profile | Seccomp kill/trap or another cause | Ignore exit cause and app logs |
| Pod runs on node A, fails on node B | Different CRI/LSM/kernel/profile provisioning | Pin Pod permanently to one node without assessing risk |
| Slow PVC mount after SELinux policy | Large volume relabeling or CSI capability | Disable SELinux node-wide |
| Volume mode 0777 yet denied | SELinux/AppArmor MAC still blocks | Set even broader modes than 0777 |
| Pod with `Unconfined` blocked by PSA Restricted | Admission policy working as designed | Disable PSA on the namespace |
| AppArmor `complain` still permits operation | Complain mode only observes, does not fully enforce | Report the control is preventing abuse |
| Runtime default profile changed after upgrade | Containerd/CRI-O/runtime version drift | Assume unchanged image tag is sufficient |
| Sidecar runs without explicit seccomp | Pod-level inheritance/defaulting or gap | Inspect only the app container |
| SELinux-only node fails explicit AppArmor Pod | Node lacks AppArmor support required by Pod | Fake AppArmor flags or set Unconfined |
| Pod Running while audit logs continuous denials | Policy may be blocking misuse or an app bug | Rely solely on the Pod's green status |
| Network request returns 403 | App/API authz or network proxy, not LSM by default | Edit seccomp for an HTTP status code |

## 39. Practice Scenarios and Analytical Answers

### Scenario 1 — API Needs `openat`

The app reads config files and invokes `openat`. The team wants to block `openat` completely to stop secret reads.

**Analysis:** blocking the syscall breaks the app, whereas the real issue is file/authorization policy. Use AppArmor/SELinux/DAC, avoid mounting unneeded secrets, and control allowed paths and app logic.

### Scenario 2 — Same Image Behaves Differently on CRI-O and containerd

Pods specify `RuntimeDefault`, yet the app crashes on only one node pool.

**Analysis:** runtime default profiles can differ; check versions, OCI runtimeSpec, denied syscalls, app architecture, and rollout state. Never declare one runtime "wrong" solely from matching YAML.

### Scenario 3 — AppArmor `Localhost` Profile Not Loaded

A Pod requests `localhostProfile: approved-api-v2`, and a new node lacks the profile.

**Analysis:** node provisioning/scheduling issue; distribute the profile with the right name/version and canary. Never set `Unconfined` just to force the Pod to start.

### Scenario 4 — Mixing Up `Localhost` Between Seccomp and AppArmor

An engineer sets `seccompProfile.localhostProfile: approved-api-v2` (AppArmor name) and `appArmorProfile.localhostProfile: profiles/api.json`.

**Analysis:** the two fields have distinct semantics. Seccomp expects a relative path to kubelet's JSON profile; AppArmor expects a loaded profile name on the node. Fix the manifest and verify node inventory.

### Scenario 5 — SELinux Blocks PVC Despite Mode 0666

The process and file have mismatched `scontext`/`tcontext` or MCS levels.

**Analysis:** MAC denials cannot be fixed with chmod 777. Check labels, CSI relabel behavior, and policy; never disable SELinux.

### Scenario 6 — PodSpec Lacks Seccomp Yet Process Reports `Seccomp: 2`

Node kubelet has `SeccompDefault` enabled or the runtime applies another filter.

**Analysis:** runtime defaulting may be active. Inspect kubelet/CRI config and actual filters—neither assume omitting the field means zero seccomp nor assume every node behaves identically.

### Scenario 7 — `Seccomp: 2` Yet Workload Suffers API Logic Exploit

An attacker calls a legitimate API using the app's permissions to fetch another tenant's data.

**Analysis:** seccomp does not replace multi-tenant authorization. Fix app authZ, storage isolation, auditing, and secret/egress protections.

### Scenario 8 — AppArmor in Complain Mode

AppArmor logs numerous violations while the app keeps writing files successfully.

**Analysis:** complain mode is for observing and learning policies, not equivalent to enforce. Deploy enforce mode only after review and canary testing.

### Scenario 9 — Seccomp Denies Without an AppArmor Audit Entry

A syscall is rejected by `SCMP_ACT_ERRNO` returning `EPERM` before file access runs.

**Analysis:** having no AppArmor denial is expected here. Inspect seccomp runtime/audit logs; do not conclude AppArmor is broken.

### Scenario 10 — Init Container Lacks securityContext

The app container is hardened, yet the init container uses a privileged image to write config.

**Analysis:** inspect all containers—regular, init, and ephemeral. Restricted PSS/admission and profile inheritance must apply properly; never treat an app-only scan as sufficient.

### Scenario 11 — SELinux Level Copied Across All Workloads

An operator copies `s0:c123,c456` into every Pod to avoid file permission errors.

**Analysis:** risks weakening MCS isolation. Use platform-managed labels and storage-sharing policies; never hardcode one level cluster-wide.

### Scenario 12 — Pod Labels Claim AppArmor Yet Node Lacks Support

A Pod carries a custom annotation `security=apparmor-enforced` while the Linux node has no AppArmor LSM.

**Analysis:** application labels are not evidence. Verify node AppArmor availability/runtime and `/proc/1/attr/current` where authorized.

### Scenario 13 — Custom Profile Blocks `futex`

A multithreaded application crashes repeatedly after a custom seccomp allowlist blocks synchronization syscalls.

**Analysis:** custom profile omits a needed syscall. Roll back to a known-good profile, review language runtime behavior, and test under load; do not open all unnecessary syscalls.

### Scenario 14 — HostPath to Runtime Socket

A Pod mounts the Docker socket alongside `seccompProfile: RuntimeDefault` and `appArmorProfile: RuntimeDefault`.

**Analysis:** a runtime socket can expose daemon control beyond intended limits. Never treat both profiles as compensating for a dangerous mount; block hostPath/sockets via PSS/admission.

### Scenario 15 — AppArmor Allows Path Yet File Mode Blocks

The profile allows reading `/run/credentials/client.pem`, yet UID 10001 cannot read the root-owned `0400` file.

**Analysis:** DAC still blocks access. Fix secret delivery/group/ownership per policy; never disable AppArmor or run chmod 777.

### Scenario 16 — SELinux File Labels Stale After Restore

A backup/PVC restore leaves file labels mismatched with the container domain.

**Analysis:** inspect storage restore semantics, CSI mount labeling, file labels, and platform-approved remediation. Never run `chcon -R` casually on a production shared volume.

### Scenario 17 — No NetworkPolicy, App Vulnerable to SSRF

The workload has seccomp and SELinux confinement, yet SSRF lets it reach an allowed internal API.

**Analysis:** defense-in-depth requires egress restrictions and app URL allowlists. SELinux/seccomp do not replace NetworkPolicy or SSRF controls.

### Scenario 18 — PSS Restricted Rejects Pod with `Unconfined`

CI reports a policy violation for `seccompProfile.type: Unconfined`.

**Analysis:** admission is functioning per policy. Fix the workload or request a reviewed, time-bound exception; do not downgrade the entire namespace from Restricted to Privileged.

### Scenario 19 — SIGSYS Mistaken for OOM

A container exits after calling a syscall blocked by custom seccomp `TRAP`/`KILL_PROCESS`, with logs saying only "Bad system call."

**Analysis:** check signal/exit reason and seccomp action/audit rather than assuming OOM from exit code alone. Memory OOM produces distinct kernel/cgroup evidence.

### Scenario 20 — `Read-only file system` Writing Cache

An application cannot write to `/var/cache/app` after enabling read-only rootfs, and the team proposes disabling AppArmor.

**Analysis:** mount/rootfs is the likely culprit; redirect cache to a bounded `emptyDir`/tmpfs with proper permissions. Disabling AppArmor will not fix a read-only mount.

### Scenario 21 — One Node in SELinux Permissive Mode

In a 10-node pool, one node accidentally flips to permissive while Pods continue running and YAML stays unchanged.

**Analysis:** node security drift. Quarantine the node per procedure, audit change history and provisioning, and restore enforcing mode under platform change control. PodSpec does not prove node mode.

### Scenario 22 — Surge of Denial Events After Code Deploy

A new app release triggers an untested feature path and AppArmor denies file writes.

**Analysis:** verify whether the operation is necessary and safe, fix app/write paths first, and expand the profile minimally only upon approval. Test feature paths and canary before rollout.

### Scenario 23 — AppArmor `Localhost` File Matches Name Yet Differs in Rules

Two nodes both have `approved-api-v2` loaded, yet policy hashes differ.

**Analysis:** a name is not proof of integrity. Provisioning must verify source/version/hash and enforce mode per node; redeploy the approved artifact to eliminate silent config drift.

### Scenario 24 — Request to Disable SELinux for Quick Testing

Production reports AVC denials on a PVC under a tight deadline.

**Analysis:** never perform actions disabling node protections. Spin up a lab clone with synthetic data, audit scontext/tcontext, check MCS/CSI behavior, and select an approved remediation/rollback.

### Short Self-Check Questions

1. Does `SeccompProfile` perform full pathname-based filtering? **No.**
2. Does `RuntimeDefault` use the identical allowlist on every runtime? **No.**
3. Where does Seccomp `Localhost` point for its JSON profile? **Relative to kubelet's seccomp profile root on the node.**
4. Does AppArmor `Localhost` take a JSON path or a profile name? **Loaded profile name.**
5. Are AppArmor `complain` and `enforce` equivalent? **No.**
6. Does SELinux primarily rely on file path strings or labels/types? **Labels/types/MCS per policy.**
7. Can POSIX mode 0777 bypass an SELinux MAC denial? **No.**
8. Does a Pod with `seLinuxOptions` enable SELinux if the node has it disabled? **No.**
9. Does PSS Restricted permit `seccompProfile: Unconfined`? **No.**
10. Does `Seccomp: 2` prove a specific syscall will be blocked? **No.**
11. Does `EPERM` occur exclusively because of seccomp? **No.**
12. Does kubelet pull an unloaded AppArmor profile from a container registry automatically? **No.**
13. Must init/sidecar/ephemeral containers also be checked? **Yes.**
14. Does rootless/non-root replace seccomp/LSM? **No.**
15. Does Pod Ready guarantee the process is running in AppArmor enforce mode? **No.**
16. Can SELinux be paired with seccomp to reduce risk? **Yes, when supported by node/kernel/CRI.**
17. Does read-only rootfs automatically make `emptyDir` read-only? **No.**
18. Does logging one denied syscall prove workload compromise? **Not necessarily.**
19. Is Unconfined a preferred rollback target? **No.**
20. Does passing a fixture test prove production enforcement passes? **No.**

## 40. Implementation Checklist for Seccomp + AppArmor/SELinux

### A. Threat Model and Scope

- [ ] Every workload has an owner, purpose, and threat model covering kernel/file/network risks.
- [ ] User input sources, RCE/parser paths, and genuinely required system operations are identified.
- [ ] Controls at build, registry, admission, runtime, and application layers are distinguished.
- [ ] Known which node pools support AppArmor, SELinux, seccomp, and which kernel/CRI versions run.
- [ ] Linux Seccomp/AppArmor/SELinux are not treated as directly applicable to Windows Pods.
- [ ] Risk/exception bounds and hostPath/runtime socket attack surfaces are constrained.

### B. Seccomp Profile

- [ ] Explicit `seccompProfile.type: RuntimeDefault` or approved `Localhost` set on Linux workloads per policy.
- [ ] No `Unconfined` outside approved exceptions.
- [ ] `SeccompDefault` node setting understood; never assume a cluster version enables it automatically.
- [ ] Default profile tested across active CRI/OS/kernel architectures.
- [ ] If `Localhost`: profile JSON exists at the proper kubelet root path across all target nodes.
- [ ] Custom profiles have code review, owner/version/hash, and syscall test coverage.
- [ ] Understood that `O_NOFOLLOW`/filesystem permissions lie outside seccomp's full capabilities.
- [ ] `SCMP_ACT_ERRNO`, `KILL`, `TRAP`, and `LOG` distinguished with proper error handling.
- [ ] No debug/privileged exceptions shipped to production without compensating controls.
- [ ] Regular/init/ephemeral containers and Pod-level inheritance checked.

### C. AppArmor (If Nodes Use AppArmor)

- [ ] Node/kernel has AppArmor enabled with runtime support.
- [ ] `appArmorProfile.type` configured for the appropriate Kubernetes version.
- [ ] `RuntimeDefault`/approved `Localhost` used, avoiding `Unconfined`.
- [ ] If `Localhost`: profile **name** loaded on every eligible node.
- [ ] AppArmor profile in **enforce mode**, never confusing complain with enforcement.
- [ ] Inventory/rules/hash maintained and provisioned when autoscaler adds nodes.
- [ ] Profile restricts paths/capabilities/network per threat model.
- [ ] Apps cannot load/replace node AppArmor policies themselves.
- [ ] Audit denial monitoring and redaction in place.
- [ ] Legacy annotations avoided when the new field is supported and precedence is reviewed.

### D. SELinux (If Nodes Use SELinux)

- [ ] SELinux enabled and enforcing on required worker nodes.
- [ ] Process contexts/domain types and file/volume labels verified.
- [ ] Same MCS level never hardcoded across multiple Pods in different trust domains.
- [ ] `seLinuxOptions` overridden only with a valid use case and platform approval.
- [ ] SELinux types/user/role comply with PSS version and distro policy.
- [ ] Shared PVC ownership/MCS compatibility designed per CSI semantics.
- [ ] Recursive relabel vs. mount-option labeling verified per feature gates/driver support.
- [ ] Never run `setenforce 0` or arbitrary `chcon -R` on nodes/shared volumes.
- [ ] AVC denials have an audit pipeline, retention, and response owner.
- [ ] Restores/backups/upgrades preserve labels and pass mount tests.

### E. Pod Security and Privileges

- [ ] PSA Baseline/Restricted applied appropriately per namespace/workload, using enforce intentionally.
- [ ] Difference between PSA warn/audit and enforce understood.
- [ ] Containers run non-root where supported.
- [ ] `allowPrivilegeEscalation=false` and drop ALL capabilities where compatible.
- [ ] `readOnlyRootFilesystem=true` on supported workloads; minimal writable mounts.
- [ ] No hostPID/hostNetwork/privileged/hostPath outside policy.
- [ ] ServiceAccount tokens and RBAC scoped; no credential exposure in logs/proc args.
- [ ] NetworkPolicy/egress and app-level authorization enforced.
- [ ] Resources/quotas and readiness/liveness tuned to avoid restart storms on policy errors.

### F. CI, Admission, and Rollout

- [ ] CI checks image digest, SBOM/CVE/secret scans, and PodSpec schema.
- [ ] Admission validates type, approved profile paths/names, OS/version, and exceptions.
- [ ] Tests cover **valid** syscall/path/volume use cases and safe negative cases.
- [ ] All target nodes hold profile artifacts with matching versions/hashes.
- [ ] Node autoscaling/upgrades verified for profile readiness.
- [ ] Canary across multiple kernel/CRI/architecture/LSM node classes.
- [ ] SLOs, denial/restart metrics, and rollback to known-good profiles ready.
- [ ] Runtime readback verifies process seccomp mode and AppArmor/SELinux contexts.
- [ ] Git YAML PASS is not treated as full runtime enforcement PASS.

### G. Incidents and Evidence

- [ ] Runbook classifies `EPERM`/`EACCES`/`SIGSYS`/AppArmor DENIED/SELinux AVC.
- [ ] Events/logs/audits capture timestamps, process/Pod/node IDs, and are redacted.
- [ ] Procedure handles missing node profiles without dropping enforcement.
- [ ] Unusual denials evaluated for possible RCE/abuse.
- [ ] Exceptions carry owner/approver and expiration deadlines.
- [ ] Post-incident checks confirm both functionality and policy remain active.

## 41. Knowledge and Practical Assessment Rubric

### 41.1. Criteria Table

| Criterion | Passing Evidence | Failing If |
|---|---|---|
| Threat model | Clearly states syscalls, file labels, privileges, and data access risks | Only lists security control names |
| Seccomp concepts | Distinguishes syscall filter from file/path authorization | Treats seccomp as a filesystem firewall |
| `RuntimeDefault` | Understands CRI/node dependency and SeccompDefault | Claims default is identical cluster-wide |
| Seccomp `Localhost` | Correct relative JSON path, versioned node provisioning | Confuses with AppArmor profile name |
| Seccomp actions | Distinguishes ERRNO/TRAP/KILL/LOG and impact | Calls every denial SIGSYS |
| AppArmor | Understands profile name, enforce/complain, and path policy | Assumes profile exists merely from YAML |
| SELinux | Explains process type, file type, MCS, and AVC | Suggests chmod 777 or disabling SELinux |
| Volume labeling | Distinguishes CSI support and relabel/label behavior | Shares one MCS across all tenants |
| Pod Security Standards | Understands Baseline/Restricted and enforce vs. warn/audit | Believes PSS distributes Localhost profiles |
| Container scopes | Checks app/init/sidecar/ephemeral inheritance | Checks only one container |
| Debugging | Relies on audits/timestamps/PodSpec/runtime evidence | Blames seccomp for every EPERM |
| Runtime validation | Uses `/proc/1/status`, `attr/current`, platform evidence | Relies solely on Git YAML |
| Lab A/B | Correct precedence and static syscall reasoning | Invokes dangerous syscalls on host |
| Lab C/D | Accurately classifies denials and path fixture limits | Treats mock as real AppArmor control |
| Lab E/F | SELinux labels and policy linter with stated limits | Calls Python fixture kernel enforcement |
| Lab G | Read-only Kubernetes metadata within authorized namespace | Reads Secrets/tokens or escalates rights |
| Lab H | Canary/rollback profile, clear node readiness/owner | Switches whole cluster to Unconfined |
| Incident remediation | Root cause, approved fix, validation, and risk documented | Closes merely because Pod is Ready/quiet logs |
| Evidence quality | Clear PASS/FAIL/NOT_EXECUTED and stated limits | Fabricates production results |

### 41.2. Sample Submission Report

~~~text
Lesson: pod-security-005
Module: DEVSECOPS_CONTAINER_SECURITY
Topic: SeccompProfile and Integration with AppArmor or SELinux
Scope: synthetic fixtures / authorized Kubernetes test namespace
No privileged production changes: YES / NO

Workload and environment:
  cluster / namespace / Pod UID / container names:
  Linux distribution / kernel / node pool:
  kubelet / CRI version and architecture:
  image digest and service owner:

Seccomp assessment:
  Pod-level type and per-container overrides:
  SeccompDefault node state if known:
  RuntimeDefault/Localhost profile version/path:
  Observed Seccomp mode/filter count:
  Denied syscalls / reason / redacted evidence:

MAC assessment:
  LSM deployed: AppArmor / SELinux / OTHER / UNKNOWN
  AppArmor profile name and enforce/complain state:
  SELinux process/file labels and MCS if applicable:
  Volume/CSI relabeling assumptions and evidence:
  Node profile availability and drift:

Pod baseline:
  PSA enforce/warn/audit policy and version:
  runAsNonRoot, capabilities, no_new_privs:
  privileged/hostPath/runtime socket exposure:
  readonly rootfs and bounded writable paths:
  ServiceAccount/RBAC/network controls:

Labs:
  A profile precedence fixture: PASS / FAIL / NOT_EXECUTED
  B syscall decision fixture: PASS / FAIL / NOT_EXECUTED
  C denial classification: PASS / FAIL / NOT_EXECUTED
  D AppArmor path fixture: PASS / FAIL / NOT_EXECUTED
  E SELinux label fixture: PASS / FAIL / NOT_EXECUTED
  F Pod policy fixture: PASS / FAIL / NOT_EXECUTED
  G optional read-only Kubernetes inspection: PASS / FAIL / NOT_EXECUTED
  H rollback incident tabletop: PASS / FAIL / NOT_EXECUTED

Risk and action:
  observed finding:
  root-cause hypothesis and evidence:
  remediation + compensating controls:
  owner and approved exception expiry if any:
  canary/SLO and post-change verification:
  remaining unknowns:
~~~

### 41.3. Grading Principles

A learner can earn top marks using complete simulated labs **while clearly stating which parts remain unverified on real Kubernetes**. Conversely, someone running `kubectl` in production without redaction/evidence and unable to explain `EPERM` does not score well merely for touching a live cluster.

### 41.4. Cleaning Up the Learning Environment

Python labs A–F run only in-memory fixtures and create no Kubernetes objects. Lab G modifies no files, profiles, or PodSpecs. Lab H is a paper tabletop.

If your organization provisioned a separate external lab environment, delete only resources you created with confirmed ownership/approval. Never run `kubectl delete pods --all`, `docker system prune`, `rm -rf /var/lib/kubelet/seccomp`, or change SELinux modes during cleanup.

## 42. Authoritative References

Kubernetes policies and APIs evolve across versions; information in this lesson must be cross-checked against documentation for the **Kubernetes, kernel, container runtime, and distribution** actually in use. The resources below cover Seccomp, AppArmor, and SELinux:

1. [Kubernetes — Restrict a Container's Syscalls with seccomp](https://kubernetes.io/docs/tutorials/security/seccomp/) — `RuntimeDefault`, `Localhost`, actions, and `SeccompDefault`.
2. [Kubernetes — Seccomp and Kubernetes](https://kubernetes.io/docs/reference/node/seccomp/) — Pod/container profile precedence and node behavior.
3. [Kubernetes — Restrict a Container's Access to Resources with AppArmor](https://kubernetes.io/docs/tutorials/security/apparmor/) — `appArmorProfile`, profile names, and modes.
4. [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — `seLinuxOptions`, UID/GID, capabilities, AppArmor/Seccomp.
5. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted controls per version.
6. [Kubernetes — Enforce Pod Security Standards at Namespace Level](https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/) — PSA labels.
7. [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — admission/validating/mutating distinctions.
8. [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — mounts, `emptyDir`, and Kubernetes volume behavior.
9. [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — CSI/PVC and volume lifecycle.
10. [Kubernetes — Linux kernel security constraints](https://kubernetes.io/docs/concepts/security/linux-kernel-security-constraints/) — LSM, namespaces, capabilities, and seccomp overview.
11. [Linux kernel seccomp BPF](https://www.kernel.org/doc/html/latest/userspace-api/seccomp_filter.html) — syscall filtering internals and actions.
12. [Linux seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html) — system call API, filter operations.
13. [Linux prctl(2)](https://man7.org/linux/man-pages/man2/prctl.2.html) — `PR_SET_SECCOMP` and related `no_new_privs`.
14. [AppArmor documentation](https://apparmor.net/) — AppArmor policy language, enforce/complain, and tooling.
15. [Ubuntu AppArmor documentation](https://documentation.ubuntu.com/server/how-to/security/apparmor/) — profiles, auditing, and configuration.
16. [SELinux Project Wiki](https://selinuxproject.org/page/Main_Page) — SELinux concepts/type enforcement/MLS.
17. [Red Hat SELinux documentation](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/using_selinux/) — type contexts, AVC logs, container policy, and relabeling.
18. [OCI Runtime Specification — Linux seccomp](https://github.com/opencontainers/runtime-spec/blob/main/config-linux.md) — JSON seccomp object and runtime configuration.
19. [OCI Image Specification](https://github.com/opencontainers/image-spec) — artifact/platform/image references for releases.
20. [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — recommended hardening controls.
21. [OWASP Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html) — capabilities, filesystem, Docker socket, and profiles.
22. [CNCF Kubernetes Security Best Practices Whitepaper](https://github.com/cncf/tag-security/tree/main/security-whitepaper) — threat modeling and defense-in-depth references.

### 42.1. Note on Recent SELinux Volume Features

SELinux volume labeling and mount optimization change across Kubernetes releases, feature gates, and CSI drivers; never copy an example from a newer release into an older cluster assuming the feature is GA or enabled by default. See especially [Kubernetes — SELinux Volume Label Changes](https://kubernetes.io/blog/2026/04/22/breaking-changes-in-selinux-volume-labeling/) and the `Efficient SELinux volume relabeling` section in Security Context docs for your cluster version.

## 43. Summary: Block at the Right Layer, Prove at the Right Runtime

In DevSecOps container security, **Seccomp**, **AppArmor**, and **SELinux** are not three names for one feature. They constrain different behaviors: system calls, programs/paths, and security labels. Combining these layers properly reduces the chance a compromised container abuses the Linux kernel or accesses files and volumes beyond its purpose, while avoiding application breakage from overly strict custom policies.

Eight points to remember:

1. **Seccomp restricts syscalls:** prefer `RuntimeDefault` where compatible, use `Localhost` under strict governance, and recognize `Unconfined` increases risk. Syscall allowlists do not replace file/path authorization.
2. **AppArmor restricts process actions by profile:** `RuntimeDefault` requires runtime/node support; `Localhost` takes a loaded profile name; enforce differs from complain, and a profile name does not prove tight rules.
3. **SELinux governs via labels/types/MCS:** process/file contexts, volume labels, and CSI support must align; never hardcode one MCS level for all tenants or disable SELinux to fix `EACCES`.
4. **Combine with Linux privileges:** non-root UID/GID, capability drops, `no_new_privs`, read-only rootfs, mount restrictions, ServiceAccount RBAC, and network policies remain indispensable layers.
5. **Do not confuse configuration with enforcement:** Kubernetes `securityContext` and PSS/PSA express intent and admission checks; you still need kernel/CRI/LSM support, node profile provisioning, process state, and audit evidence.
6. **Diagnose by root cause:** `EPERM`/`EACCES` has multiple sources; inspect syscalls/filters, AppArmor denials, SELinux AVCs, DAC/ACLs, mount flags, and Pod events before fixing.
7. **Roll out responsibly:** versioned profiles, node bootstrap readiness, multi-architecture tests, canary/SLO checks, rollback to approved profiles, and time-bound exceptions; never use `Unconfined`/`privileged` as a default fix.
8. **Keep practice safe and evidence-backed:** labs use fixtures or read-only Kubernetes per authorization; never execute dangerous syscalls, alter host LSMs, expose tokens, or claim production PASS from simulation alone.

In module **DEVSECOPS_CONTAINER_SECURITY**, the ultimate goal of this lesson is not just producing "clean-looking" YAML, but being able to answer: **"Which syscalls does the application need, which policy is AppArmor or SELinux enforcing on the exact node and process, which data remains accessible, and what evidence proves both security and service availability hold after the change?"**
