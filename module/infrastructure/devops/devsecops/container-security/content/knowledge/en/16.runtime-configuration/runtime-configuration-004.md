# Applying Seccomp Profiles and Mandatory Access Control Policies

> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Chapter:** Runtime Configuration  
> **Topic:** Applying Seccomp Profiles and Mandatory Access Control Policies  
>
> **Core scenario:** A service runs under a non-root UID, has dropped Linux capabilities, and uses a minimal image. Yet a vulnerability in a document-processing library still lets an attacker control part of the process. How does **seccomp** restrict system calls that can be abused, and how do **AppArmor/SELinux** constrain which files, processes, and resources can be accessed? How do we prove these policies are **actually enforced by the kernel** in Docker/Kubernetes, rather than merely appearing as clean YAML?

## 1. Learning Objectives and Scope

In the Linux container model, processes share the **node's kernel**; images and namespaces do not create an independent kernel. When an application suffers an RCE or logic bug, syscall filtering and **Mandatory Access Control (MAC)** are two critical layers for limiting post-exploitation actions. They supplement—rather than replace—image security, non-root UIDs, capability dropping, secrets, network policies, and patching.

After this lesson, learners can:

1. Explain the differences between **DAC** (UID/GID, file mode bits), **capabilities**, **seccomp**, **AppArmor**, **SELinux**, namespaces, cgroups, and read-only filesystems.
2. State the prerequisites for Linux seccomp to operate: kernel/runtime support, filter attachment to processes and descendants, and matching actual syscalls/architectures.
3. Read JSON seccomp structures (OCI/runtime-compatible) containing `defaultAction`, `architectures`, `syscalls`, `action`, and argument filters where present.
4. Distinguish `SCMP_ACT_ALLOW`, `SCMP_ACT_ERRNO`, `SCMP_ACT_KILL_PROCESS`, `SCMP_ACT_LOG`, `SCMP_ACT_TRACE`, and `SCMP_ACT_NOTIFY`, along with the risks of each.
5. Apply `RuntimeDefault` or `Localhost` to Pods/containers; understand `Unconfined` and differences when kubelet `seccompDefault` is enabled or disabled.
6. Read AppArmor profiles, compare `enforce` vs. `complain`, and use `RuntimeDefault`/`Localhost` in Kubernetes on AppArmor-enabled nodes.
7. Understand SELinux security contexts `user:role:type:level`, type enforcement, MCS isolation, and why volume labeling cannot be ignored.
8. Explain why **seccomp is not a path-based firewall** and SELinux/AppArmor do not replace syscall filtering.
9. Build a matrix of privilege + seccomp + MAC + volumes + runtime type across Docker, containerd/CRI-O, Podman, and Kubernetes.
10. Verify evidence from `/proc/<pid>/status`, `/proc/<pid>/attr/current`, AppArmor status, `ls -Z`/`ps -Z`, audit logs, and Pod specs under appropriate privileges.
11. Design profiles using **least privilege**, test compatibility across architectures/runtime versions, and avoid blindly copying allowlists from other workloads.
12. Classify `EPERM`/`EACCES`/`SIGSYS`, AppArmor `DENIED`, SELinux AVC denials, container startup failures, missing policies, and scheduler/node mismatches.
13. Design CI/CD admission gates, profile distribution, profile versioning, canaries, rollbacks, and runtime drift monitoring.
14. Complete 8 safe labs—with non-root tabletop options and optional steps strictly inside authorized lab VMs/clusters.

This lesson belongs to **DEVSECOPS_CONTAINER_SECURITY**, bridging container security from builds/SBOMs/registries/image signing to Linux privilege reduction, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response. It does not require running exploit code, modifying the user's host kernel, or altering production security.

**Safety convention:** Most commands below are read-only. Commands that **create containers, load AppArmor profiles, or relabel SELinux** have side effects and are explicitly marked **LAB-ONLY**; execute them only on dedicated authorized lab VMs/nodes and namespaces with snapshots/backups and a rollback plan. Never run `defaultAction: SCMP_ACT_ALLOW` test profiles or `Unconfined` policies in production.

## 2. Defense-in-Depth Model: Why Both Seccomp and MAC Are Needed

### 2.1. Privilege Boundaries in a Linux Container

A container is not automatically an absolute sandbox: the kernel still handles syscalls originating from inside processes. The attack surface includes kernel APIs, filesystem mounts, IPC, device nodes, process interactions, the kernel keyring, namespaces, and resource controls.

```mermaid
flowchart TD
    INPUT["Untrusted input / compromised app"] --> PROCESS["Container process"]
    PROCESS --> USER["UID/GID + DAC checks"]
    PROCESS --> CAP["Capabilities + no-new-privileges"]
    PROCESS --> SECCOMP["seccomp-BPF: filter syscalls & arguments"]
    PROCESS --> MAC["AppArmor / SELinux: MAC policy"]
    PROCESS --> NS["Namespaces / cgroups / mount isolation"]
    USER --> KERNEL["Shared Linux kernel"]
    CAP --> KERNEL
    SECCOMP --> KERNEL
    MAC --> KERNEL
    NS --> KERNEL
    KERNEL --> RESOURCE["Host resources, devices, files, processes"]
```

This diagram illustrates **control layers**, not a claim that the kernel evaluates them in a simple linear sequence or that every request passes through every layer in order.

### 2.2. Responsibility Matrix

| Mechanism | Primary control | Strengths | Does not replace |
|---|---|---|---|
| **Namespaces** | Visibility of PIDs, mounts, network, users, IPC, etc. | Isolates names/resources | Does not block valid syscalls to the kernel |
| **Cgroups** | CPU, memory, process/resource accounting | Mitigates resource DoS | Does not decide which file paths may be read |
| **DAC/UID/GID** | Owner/group/mode and ACLs | Basic file permissions | Privileged accounts or vulnerabilities can bypass under certain conditions |
| **Linux capabilities** | Subdivides root privileges | Drops `CAP_SYS_ADMIN`, `CAP_NET_RAW`, etc. | Does not constrain all syscalls or paths |
| **`no_new_privs`** | Prevents privilege gain on exec | Blocks certain setuid/file capability escalations | Does not control rights the app already holds |
| **seccomp** | Syscall numbers/arguments | Shrinks kernel API surface | Cannot reliably inspect file paths/contents generally |
| **AppArmor** | Profiles largely by path, file ops, capabilities/network, and rules | Easy to express policies per application path | Not a general-purpose syscall filter |
| **SELinux** | Label/type-based MAC (TE, roles, MCS) | Protects via subject/object security contexts | Does not replace seccomp or patching |
| **Read-only rootfs** | Blocks writes to the rootfs mount | Limits modification of image files | Writable volumes can still receive writes |
| **NetworkPolicy** | Pod network connections via policy/CNI | Reduces network exposure | Does not block reading host files via mounts |

### 2.3. RCE Example and Three Layers of Restriction

Suppose a parser suffers RCE, yet the process runs in a container with:

- Non-zero UID, `allowPrivilegeEscalation: false`.
- Capabilities `drop: ["ALL"]`.
- `seccompProfile: RuntimeDefault`.
- A custom AppArmor profile permitting writes only to `/var/cache/app/**` and blocking unnecessary reads under `/run/secrets/**`, or corresponding SELinux types/volume labels.

An attacker can invoke **permitted syscalls** and access files within the process's scope; however, sensitive syscalls are denied, and certain file accesses are denied by MAC. **Never conclude RCE is neutralized**: if the app still holds an API token in memory or mounted volumes, the attacker can perform valid actions within those privileges. These layers provide **risk reduction**, not proof of invulnerability.

### 2.4. A Policy Is Not Enforced Merely Because a File Exists

A `seccomp.json` file in Git **protects zero containers** if the runtime does not load it. An AppArmor profile in `/etc/apparmor.d` is not guaranteed to be loaded into the kernel and attached to the right process. A valid SELinux label in YAML does not guarantee the host has SELinux enforcing or that the storage driver supports labels.

Always verify **configuration → runtime effective state → negative test → audit evidence**.

## 3. What Is Seccomp and What Are Its Limits?

### 3.1. BPF Syscall Filtering

**Secure Computing (seccomp)** is a Linux kernel feature for restricting the system calls a process may invoke. In filter mode (seccomp-BPF), a filter decides based on:

- Syscall number.
- CPU architecture and ABI.
- Certain **numeric syscall argument values**.
- Action/errno according to declared rules.
- Conditions supported by the kernel/libseccomp.

The filter executes at syscall entry. It helps reduce opportunities to interact with unnecessary kernel APIs.

### 3.2. Seccomp Does Not Understand File Paths as a Filesystem Policy

For `openat(dirfd, pathname_ptr, flags, mode)`, BPF only sees numbers and pointer addresses; it is **not an engine that can safely dereference and read filenames in user memory**. Thus, you cannot build a seccomp policy saying "only allow reading `/etc/ca-certificates/**`" the way AppArmor or SELinux does.

To control path/label/file access:

- Use AppArmor rules or SELinux policy.
- Use mount namespaces, read-only rootfs, and properly scoped mounts.
- Use DAC/UID/GID and volume permissions.
- Use application authorization when inspecting semantic operations.

### 3.3. Filters Attach to Processes, Not Just Image Files

A seccomp profile is applied when the container runtime creates the process. It is inherited according to Linux seccomp semantics across child processes depending on the operation. Editing JSON on disk after a container is already running **does not update filters attached to live processes**. Rollouts/restarts with the new profile are typically required.

### 3.4. Seccomp Is Not "Block All Kernel Exploits"

An allowed syscall can still contain bugs; seccomp does not eliminate every kernel attack path. Choosing allowlists/denylists must rely on actual behavior/ABI and be updated as kernels, runtimes, and applications evolve.

## 4. Seccomp Actions and How to Interpret Them

### 4.1. Core Actions

| Action | Effect | Operational value |
|---|---|---|
| `SCMP_ACT_ALLOW` | Passes syscall through the filter to other kernel checks | Required for syscalls used by the app |
| `SCMP_ACT_ERRNO` | Syscall is not executed; returns configured errno (e.g., EPERM) | Suitable for controlled denials |
| `SCMP_ACT_KILL_PROCESS` | Terminates the process/thread group per kernel semantics | Strict; easily causes outages if misconfigured |
| `SCMP_ACT_KILL_THREAD` / `SCMP_ACT_KILL` | Terminates the invoking thread (legacy/variant) | Can leave processes in hard-to-debug states |
| `SCMP_ACT_TRAP` | Sends `SIGSYS`, giving signal handlers a chance to handle it | Advanced debug/testing; not recommended by default |
| `SCMP_ACT_LOG` | Logs when rule matches, while syscall still runs | Suitable for observation, **not a denial** |
| `SCMP_ACT_TRACE` | Lets a tracer interact per kernel semantics | Depends on ptrace/kernel; not a safe default audit mode |
| `SCMP_ACT_NOTIFY` | Forwards decision to a userspace supervisor | Complex trust/TOCTOU boundaries; requires dedicated design |

Action support varies by kernel, libseccomp, runc/containerd/CRI-O, and configuration. Do not pick `SCMP_ACT_NOTIFY` just because it sounds "stronger" without understanding supervisor privileges and failure behavior.

### 4.2. `EPERM` and `EACCES` Alone Do Not Identify the Culprit

`Operation not permitted` can come from seccomp `ERRNO`, a missing capability, DAC/MAC denial, or another policy. `Permission denied` can also originate from multiple layers. Correlate audit logs, effective profiles, and test context.

### 4.3. Test with `LOG` Before `ERRNO`

A least-privilege learning strategy:

1. Capture actual syscalls from sufficiently broad lab/test workloads.
2. Note high-risk syscalls that can be disabled.
3. Use logging/observability in a safe environment when supported.
4. Build a profile that does not break legitimate workloads.
5. Negative-test unnecessary syscalls.
6. Switch to `ERRNO` or `KILL` only once risk and behavior are understood.
7. Canary, monitor, roll back safely, and version profiles.

**Note:** `SCMP_ACT_LOG` does not automatically cover every syscall audit across all kernels; verify audit/seccomp logging configuration, rate limits, and collector coverage.

### 4.4. Overlapping Rule Behavior

Linux seccomp has action precedence and multi-filter semantics; rules are not always evaluated as simple "first match wins" in JSON order. Kernel/libseccomp apply dedicated precedence logic per syscall. Avoid profiles with conflicting actions where behavior is guessed. Verify via tests on the target kernel/runtime.

## 5. Docker Default Seccomp Profile

### 5.1. Default Is a Baseline, Not "Every Syscall Allowed"

Docker Engine normally applies a default seccomp profile when supported by the environment. Per Docker documentation, the default profile follows a **deny-by-default** pattern using `SCMP_ACT_ERRNO`, allowing common syscalls along with architecture/argument rules while restricting sensitive calls. Exact contents vary by version.

Examples of commonly restricted or conditional syscalls:

- `bpf` (interacting with eBPF kernel APIs).
- `keyctl`/`add_key` (kernel keyring).
- `unshare` and namespace creation variants.
- `mount`, `umount2`.
- `init_module`/`finit_module` (kernel modules).
- `ptrace` under certain profile conditions.
- `socket` with restricted address families depending on version.

**Do not write a hardcoded list claiming "Docker always blocks exactly X syscalls"** because the default profile evolves with kernel/CVE/engine releases; inspect the actual active policy.

### 5.2. Docker Options

```bash
# CLI syntax example, on an authorized Docker LAB.
docker run --rm --security-opt seccomp=/path/to/profile.json \
  busybox:1.36 echo "hello"

# Unconfined control reference - DO NOT run in production.
# docker run --rm --security-opt seccomp=unconfined ...
```

The Docker CLI can read a JSON profile from the **client host** and send it to the daemon. With remote daemons, check **the profile path on the client CLI** rather than assuming the daemon shares the same path (verify per Docker version docs).

### 5.3. Docker Default Does Not Equal Kubernetes RuntimeDefault on Every Node

In Kubernetes, `RuntimeDefault` comes from **the node's container runtime**, which may be containerd or CRI-O; these can differ from Docker Engine's default and vary by version/distribution. Therefore:

- Testing an image on Docker Desktop does not prove Pods run with the same syscall allowlist.
- Runtimes maintain their own defaults.
- Cluster nodes may differ in kernel, libseccomp, and OS architecture.
- Which seccomp profile applies also depends on kubelet defaulting and Pod `securityContext`.

### 5.4. When Should You Avoid Writing Custom Allowlists?

For most application containers, start with supported **RuntimeDefault** and verify compatibility; custom allowlists require solid evidence of syscall usage, versioning, and exceptions. Writing overly narrow custom allowlists can cause subtle failures in glibc, DNS, threading, JVMs, Go runtimes, or native plugins.

## 6. Seccomp JSON Structure and Reading Rules

### 6.1. Conceptual Schema

A Docker/OCI-formatted seccomp profile may look like:

```json
{
  "defaultAction": "SCMP_ACT_ERRNO",
  "architectures": ["SCMP_ARCH_X86_64"],
  "syscalls": [
    {
      "names": ["read", "write", "exit", "exit_group", "rt_sigreturn"],
      "action": "SCMP_ACT_ALLOW"
    }
  ]
}
```

**This is a minimal profile for reading comprehension only, not for running a web server.** It blocks many syscalls needed for process startup, memory allocation, filesystem access, threads, and DNS. Never use it as a production policy or test it on real services.

### 6.2. Common Fields

| Field | Meaning | Risk |
|---|---|---|
| `defaultAction` | Action if no allow/deny rule matches | Choosing `ALLOW` by default significantly widens attack surface |
| `architectures` | ABIs/architecture set | Untested 32-bit compat or arm64 can cause failures |
| `syscalls[].names` | Names of syscalls governed by rule | Kernel/libseccomp have differences/version aliases |
| `syscalls[].action` | Allow/deny/log/kill, etc. | `KILL` easily causes process outages |
| `syscalls[].args` | Conditions on argument values | Misinterpreting bitmasks/ABI causes bypasses or false denials |
| `errnoRet` | Errno value for `ERRNO` in supported schemas | App may handle unexpected errnos poorly |
| `includes`/`excludes` | Capability/architecture conditions in some schemas | Not all parsers/OCI versions support identically |

Do not copy a JSON profile from one runtime/tool to another without validating schema, libseccomp/kernel support, and field semantics.

### 6.3. Seccomp Is a Filter, Not a Filesystem ACL

Suppose a learner proposes:

```text
Allow openat syscall if path starts with /app/data;
block openat if path starts with /run/secrets.
```

This cannot be reliably expressed using seccomp-BPF argument checks because `pathname` is a pointer into user memory. Use AppArmor path policies or SELinux label/type enforcement; kernel DAC/mount permissions and secrets management remain necessary.

### 6.4. Creating a "Deny `uname`" Test Profile Only in Lab

An **illustrative contrasting** profile:

```json
{
  "defaultAction": "SCMP_ACT_ALLOW",
  "architectures": ["SCMP_ARCH_X86_64"],
  "syscalls": [
    {
      "names": ["uname"],
      "action": "SCMP_ACT_ERRNO",
      "errnoRet": 1
    }
  ]
}
```

When applied to an x86_64 process invoking `uname`, `uname -a` typically returns `Operation not permitted`. However, **default ALLOW is less secure than Docker RuntimeDefault**: use only inside an isolated lab VM/Docker environment to learn the mechanism. Never use it in production or treat it as a hardening profile. This test will not work directly on ARM64 because `architectures` is restricted to x86_64; create an appropriate variant and validate.

## 7. Designing Seccomp Profiles Around Real Behavior

### 7.1. Required Inputs

- App language/runtime: glibc/musl, Go/Rust/JVM/Python/Node.
- Distro/base image, CPU architecture, binary ABI.
- Syscall usage across startup, requests, shutdown, and error paths.
- Thread/process behavior and filesystem/network access.
- Feature flags, plugins/JIT, and monitoring/profiling agents.
- Kernel/runtime/libseccomp versions and container privileges/capabilities.
- Existing default profile and known CVE mitigation constraints.

### 7.2. Recommended Path

**Baseline:** use `RuntimeDefault`, drop capabilities, non-root, no-new-privileges, and read-only rootfs where feasible.

**Additional hardening:** identify unnecessary syscall groups such as module loading, mounts, and kernel keyring; check whether the default already denies them; add custom rules only with demonstrated benefit and thorough testing.

**Narrow exceptions:** if an app needs a commonly blocked syscall, evaluate the security rationale and alternatives instead of switching the entire workload to `Unconfined`.

### 7.3. Do Not Build Profiles from a Single Healthcheck

A `/healthz` trace typically misses:

- TLS handshakes and DNS error retries.
- File descriptor limits and log rotation.
- Application startup migrations.
- Background jobs/schedulers.
- Signals/shutdown hooks.
- Native/JIT/FFI calls.
- Error-handling paths and OOM/load spikes.
- Tenant/config/platform-specific plugins.

Profiles generated from overly narrow traces can crash production under real load. Use a test matrix and canary deployments in production-like environments.

### 7.4. Stricter Rules Are Harder to Roll Back

Blocking `uname` may break a utility while the app keeps running. Setting `KILL_PROCESS` on a syscall invoked during shutdown can abruptly terminate the process and corrupt state. Every change must have policy versioning, negative tests, and a rollback plan.

## 8. Kubernetes seccompProfile: RuntimeDefault, Localhost, Unconfined

### 8.1. Kubernetes API Fields

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: api-demo
  namespace: security-lab
spec:
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.invalid/lab/api@sha256:<APPROVED_DIGEST>
      command: ["/app/server"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

This manifest is a **simulated scenario** lacking real image digests and app requirements; do not deploy verbatim. `RuntimeDefault` selects the container runtime's default profile on the node.

### 8.2. Three seccompProfile Types

| Type | Interpretation | Requirements |
|---|---|---|
| `RuntimeDefault` | Container runtime's default profile | Runtime and kernel support; test per node pool |
| `Localhost` | Profile file already present on the node | `localhostProfile` relative to kubelet seccomp profile root, distributed to **every schedulable node** |
| `Unconfined` | No seccomp restrictions applied | Should be denied in production workloads by policy |

`localhostProfile` is provided only with `type: Localhost`; never use an arbitrary absolute host path. Actual resolution depends on kubelet root and seccomp configuration, typically under `<kubelet-root>/seccomp`.

### 8.3. Pod vs. Container Precedence

Kubernetes allows `securityContext.seccompProfile` at **Pod** and **container** levels; container-level overrides Pod-level when explicitly declared. Init, sidecar, and ephemeral containers can have their own `securityContext`; inspect all of them.

```yaml
spec:
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.invalid/lab/api@sha256:<DIGEST>
      securityContext:
        seccompProfile:
          type: Localhost
          localhostProfile: profiles/api-v3.json
    - name: metrics
      image: registry.example.invalid/lab/metrics@sha256:<DIGEST2>
      # Inherits Pod-level RuntimeDefault
```

`metrics` has no override so it uses Pod-level; `api` selects the local profile, assuming the file exists on the node.

### 8.4. Kubelet `seccompDefault` and Actual Defaults

Kubernetes provides the `SeccompDefault` mechanism (stable since v1.27) and kubelet option `--seccomp-default` / `seccompDefault` depending on configuration, applying runtime default when a Pod omits seccomp. **If defaulting is disabled and no profile field is set, fallback can be `Unconfined` per Kubernetes documentation.**

Never look at a PodSpec omitting `seccompProfile` and assume `RuntimeDefault` is active. Inspect kubelet configuration/node runtime and live process state.

### 8.5. `privileged` Disables Seccomp Binding as Expected

Kubernetes documentation notes **containers with `privileged: true` always run seccomp `Unconfined`**, regardless of settings elsewhere. `allowPrivilegeEscalation: false` is also incompatible with `privileged` or `CAP_SYS_ADMIN`. Do not use custom seccomp profiles to "compensate" for privileged containers where controls are actually bypassed.

## 9. Combining Seccomp with SecurityContext and Pod Security

### 9.1. A Usable Application Baseline

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: hardened-api-review
  namespace: security-lab
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.invalid/lab/api@sha256:<REVIEWED_DIGEST>
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: cache
          mountPath: /var/cache/api
  volumes:
    - name: cache
      emptyDir:
        sizeLimit: 64Mi
```

This manifest is **for review only** and cannot be deployed as-is with placeholder digests. The app must support UID 10001, have cache storage, and not need dropped capabilities. Since `emptyDir` is writable, inspect file permissions, limits, mount semantics, and MAC policies.

### 9.2. Why Fields Do Not Duplicate Functions

- `runAsNonRoot`/`runAsUser` reduce DAC privileges; root inside a user namespace has different semantics from host root, yet controls still apply.
- `allowPrivilegeEscalation: false` maps to `no_new_privs` subject to runtime/`securityContext` caveats.
- `capabilities.drop: ["ALL"]` removes special privileges a process could exercise.
- `readOnlyRootFilesystem` restricts rootfs writes, **not writable volume mounts**.
- `seccompProfile: RuntimeDefault` limits certain syscalls without path awareness.
- Node AppArmor/SELinux policies restrict file/device/process operations beyond DAC.

No single field guarantees protection against RCE or container escape.

### 9.3. Pod Security Standards

Kubernetes **Restricted** Pod Security Standard requires Linux workloads to declare a valid `RuntimeDefault` or `Localhost` seccomp profile and rejects `Unconfined`/unset profiles per version rules. It also enforces requirements for privilege escalation, capabilities, and other `securityContext` fields. **Do not copy a minimal YAML and claim Restricted compliance**: validate against the actual Kubernetes version and admission configuration.

### 9.4. Pod-Level Profiles Do Not Cover All Code Sources by Default

A Pod may include init containers, native plugins on volumes, or injected sidecars. Seccomp attaches to **container processes**; AppArmor/SELinux apply per policy/runtime context. Yet loading executables onto volumes or running init container processes still requires component inventory and privilege-model investigation. Never equate "Pod has RuntimeDefault" with "no unknown binaries or mount attack paths exist."

## 10. AppArmor: Profile-Based Mandatory Access Control

### 10.1. AppArmor Model

**AppArmor** is a Linux Security Module (LSM) binding processes to **security profiles**. Profiles can govern path-based file access, execution/profile transitions, capabilities, certain network operations, `ptrace`, signals, and rule classes supported by the kernel/profile ABI.

It **does not merely replace file permissions**: a process whose UID is allowed by DAC to open a file can still be denied by AppArmor. Conversely, an AppArmor allow rule never grants permissions beyond DAC.

### 10.2. Enforce, Complain, and Unconfined

| Mode | Behavior | Usage |
|---|---|---|
| `enforce` | Blocks operations not permitted by the profile and logs where configured | Runtime protection |
| `complain` | Logs violations without blocking like enforce | Compatibility analysis in lab/staging; **not production hardening** |
| `unconfined` | Not constrained by a specific AppArmor profile | Not a production baseline |
| `kill` (if version-supported) | Can terminate process on matching rule | Do not apply arbitrarily |
| `audit` rule modifier | Adds audit logging for operations | Not a denial by itself |

**Do not confuse `complain` with seccomp `SCMP_ACT_LOG`**; they are distinct mechanisms with different log paths and semantics.

### 10.3. Docker Default AppArmor

On Docker Engine with AppArmor enabled and supported, Docker can automatically load the `docker-default` profile for containers. Docker documentation describes this default profile as moderately protective and template-generated. It is **not a profile for the Docker daemon itself**.

```bash
# Read-only status check on a LAB host, if Docker is present.
docker info --format '{{json .SecurityOptions}}'

# Inside an authorized LAB container:
cat /proc/1/attr/current
```

Example output on an AppArmor node:

```text
docker-default (enforce)
```

This output **is not guaranteed across every distro/kernel/runtime**, and `/proc/1/attr/current` reflects PID 1 in the PID namespace being read, not the entire cluster.

### 10.4. AppArmor Is Not Guaranteed on Every Linux Host

The kernel must support LSMs with AppArmor enabled. Nodes favoring SELinux (such as several Enterprise Linux distributions) may lack AppArmor profiles found on Ubuntu/SUSE. A Kubernetes policy requiring `appArmorProfile: Localhost` will **fail** if the profile is unloaded or node support is missing; preflight check per node pool.

### 10.5. When Is AppArmor Appropriate?

Useful for restricting processes to:

- Read only specific directories.
- Avoid writing to system paths or secrets.
- Disallow certain operations/mounts.
- Restrict `ptrace`/signals and certain capabilities.
- Control binary execution and profile transitions.

However, AppArmor path policies must account for aliases, symlinks, mounts, overlay paths, exec transitions, and path changes; **never rely solely on display names** inside the container.

## 11. Illustrative AppArmor Profile and Deployment

### 11.1. Deny-Write Profile for Learning the Mechanism

A profile similar to Kubernetes's official example:

```text
#include <tunables/global>

profile k8s-lab-deny-write flags=(attach_disconnected) {
  #include <abstractions/base>

  file,

  # Deny write operations to any file.
  deny /** w,
}
```

This is a **lab-only** example. When AppArmor enforces it, ordinary file write operations are denied even if DAC permits them. This profile does not guarantee all log/device/network syscalls are properly constrained; production requires thoroughly reviewed policies.

### 11.2. Node Installation Is a High-Privilege Host Operation

To apply `Localhost`, the profile must be **loaded into the kernel on the node actually running the Pod**. Kubernetes documentation states Kubernetes **has no built-in mechanism to distribute AppArmor profiles to nodes**; you need node configuration management, Security Profiles Operator, or an infrastructure-provided solution.

Example for a **lab VM with snapshots and authorized admin**:

```bash
# LAB-ONLY: instructor-prepared profile file must exist at the lab path.
sudo apparmor_parser -r -W /etc/apparmor.d/k8s-lab-deny-write

# READ-ONLY: inspect loaded profiles (permissions/visibility depend on host).
sudo aa-status
```

**Never run `apparmor_parser` in production** or alter `docker-default` without change control. Never delete/disable AppArmor host profiles just because an app fails to start.

### 11.3. Kubernetes appArmorProfile API

In modern Kubernetes (API field since v1.30, stable in v1.31 per documentation), you can use:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: apparmor-lab
  namespace: security-lab
spec:
  securityContext:
    appArmorProfile:
      type: Localhost
      localhostProfile: k8s-lab-deny-write
  containers:
    - name: app
      image: registry.example.invalid/lab/busybox@sha256:<DIGEST>
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
```

`localhostProfile` is **the loaded profile name on the node**, not an arbitrary file path inside the image. If the node lacks the profile, the workload may fail to start. Verify the exact API/version before applying.

### 11.4. Inheritance and Override

Pod-level `appArmorProfile` sets the default for containers (including init/sidecar/ephemeral depending on type), while container-level has **higher precedence**:

```yaml
spec:
  securityContext:
    appArmorProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.invalid/lab/api@sha256:<DIGEST>
      securityContext:
        appArmorProfile:
          type: Localhost
          localhostProfile: api-restrictive-v2
```

Do not specify `Localhost` unless the profile is distributed across all eligible nodes or node-selector/affinity pins scheduling to nodes having the profile. The Kubernetes scheduler **is not automatically aware of which AppArmor profiles exist on each node**.

### 11.5. Verifying Enforcement

For a lab Pod running on an AppArmor-enabled node:

```bash
# Only when authorized to exec into the LAB Pod and image has cat.
kubectl exec -n security-lab apparmor-lab -- cat /proc/1/attr/current
```

Expected output might be:

```text
k8s-lab-deny-write (enforce)
```

To verify denials, perform a **benign negative test** attempting a harmless file write inside the lab Pod (never touching Secrets/host mounts) and inspect AppArmor audit records. Never attempt to "bypass" policy using a privileged container.

### 11.6. Legacy Annotations vs. New Field

Kubernetes prior to v1.30 commonly used `container.apparmor.security.beta.kubernetes.io/<container-name>` annotations. On newer versions, prefer `securityContext.appArmorProfile` per current API. When managing older clusters, consult version-specific docs; never mix annotations and fields without verifying precedence.

## 12. SELinux: Type Enforcement and Label-Based Mandatory Access Control

### 12.1. SELinux Differs from AppArmor

**Security-Enhanced Linux (SELinux)** is an LSM using **security labels/contexts** and policy rules to determine which subject (process domain) can access which object (file, socket, port, device, etc.) by class/operation. In the container ecosystem, **type enforcement** and **Multi-Category Security (MCS)** are central.

Key difference from AppArmor: SELinux policies rely primarily on **labels/types**, not a path list as final identity. Two files with identical basenames and different labels can be handled differently; the same path after relabeling can change MAC access.

### 12.2. Four-Part Context

An SELinux context typically has the form:

```text
system_u:system_r:container_t:s0:c123,c456
   user   role        type      MLS/MCS level
```

- **User/role:** SELinux identities/roles per policy.
- **Type:** central element of type enforcement, such as process domain `container_t` and file type `container_file_t` on systems with `container-selinux`.
- **Level:** sensitivity/category, e.g., `s0:c123,c456`, used for MCS isolation between containers/Pods.
- **Actual labels:** depend on distro/policy/runtime; never assume every host uses `container_t`.

### 12.3. Operating Conditions

Having `seLinuxOptions` in Pod YAML does not mean SELinux enforces anything if the node/kernel **does not have SELinux loaded/enabled**. On an SELinux node:

```bash
# READ-ONLY, on an authorized lab host/system.
getenforce
sestatus
ps -eZ
ls -Zd /srv/lab-volume
```

`getenforce` can return `Enforcing`, `Permissive`, or `Disabled`. `Permissive` typically logs denials without enforcing like `Enforcing`; do not treat it as equivalent to production enforcing protection.

### 12.4. SELinux Labels and DAC

A file with mode `0777` is not automatically readable/writable by a container process if SELinux type/MCS denies it. Conversely, an SELinux allow does not fix `0600` permissions for an unprivileged UID. Both DAC and MAC must permit the operation.

### 12.5. Type Enforcement

A policy might allow process domain `container_t` to read/write objects of type `container_file_t` within scoped boundaries while denying access to host `etc_t`/`shadow_t` per policy. This is **illustrative**; actual allow rules depend on distro/SELinux policy versions and must not be stated as universal claims.

## 13. SELinux MCS: Isolating Containers and Volumes

### 13.1. MCS Categories Are Not Decorative Tags

In MCS-enforcing runtimes, two containers can receive distinct levels:

```text
Container A process: container_t:s0:c11,c22
Container B process: container_t:s0:c33,c44

Volume A file: container_file_t:s0:c11,c22
Volume B file: container_file_t:s0:c33,c44
```

Even with identical `container_t` and `container_file_t`, differing MCS categories prevent A from accessing B under policy. This is an added isolation layer, not a replacement for Kubernetes permissions and volume mount boundaries.

### 13.2. Manual MCS Carries Risks

If an operator assigns the **same MCS level** to two Pods that previously needed isolation, it can break boundaries between similarly labeled objects. Kubernetes documentation warns that Pods sharing the same MCS label can access volumes with that label under applicable conditions; never copy `s0:c123,c456` as a default across workloads.

Prefer runtime/orchestrator label generation. Set explicit levels only when genuinely required, storage/volume sharing is understood, and the setup has been reviewed.

### 13.3. SELinux Domain and MCS Enforce Different Constraints

Type enforcement governs "which domain type may perform which operation on which object type." MCS checks category relationships alongside it. A broad type exception can widen access across many workloads; relabeling a volume with the wrong MCS can expose data to unintended workloads.

### 13.4. Inspect File Labels and Process Labels in Matching Context

```bash
# READ-ONLY in an SELinux lab environment.
ls -Zd /srv/lab-volume
ps -eZ
```

`ls -Z` displays file contexts in the filesystem view; `ps -Z` displays process contexts. Correlate **the actual process** and **the actual volume path**; do not conclude labels are enforced solely from the Kubernetes spec.

## 14. SELinux and Volume Labeling: Where Runtime Errors Often Surface

### 14.1. Why Is a `0777` Directory Still Denied?

An app runs as UID 10001 and mounts host dir `/srv/lab-volume` at `/data`. File modes allow writes, yet the directory carries a host type that the container domain is not permitted to write. Output can be `Permission denied` alongside audit log `avc: denied`.

**Never fix via `chmod 777`** or switching the entire node to SELinux Permissive. Inspect exact labels/types/MCS, DAC, mount modes, volume drivers, and SELinux policy.

### 14.2. Docker/Podman Bind Mount `:z` and `:Z`

On SELinux-enabled hosts, Docker volume syntax offers options:

- `:z`: shared label suitable for multiple containers in approved sharing scenarios.
- `:Z`: private/unshared labeling for a specific container (MCS isolation).
- `:ro`: read-only mount; this is a **mount mode**, not a MAC label.

Conceptual example:

```bash
# LAB-ONLY: MAY ALTER SELinux labels on host paths—never run on real hosts!
# Mount only a learner-created directory under /srv/container-lab/data.
docker run --rm -v /srv/container-lab/data:/data:Z \
  registry.example.invalid/lab/app@sha256:<DIGEST>
```

**Critical warning:** `:z`/`:Z` can **relabel host files**; applying them to `/home`, `/etc`, `/usr`, or critical shared volumes can break host services or expose access. Never run on host paths in production labs that have not been vetted by an administrator. Exact behavior varies by mount mode (e.g., Docker services have caveats regarding `:Z`/`:z`/`:ro` on bind mounts).

### 14.3. When to Use Named Volumes?

Named volumes reduce direct host directory manipulation and let the runtime/storage handle some labeling; however, **they do not guarantee every driver or PVC has proper labels**. With CSI/NFS/shared storage, verify SELinux mount option/relabeling support in the driver and Kubernetes version.

### 14.4. Never Arbitrarily Relabel Production with `chcon -R`

A command like `chcon -R -t container_file_t /` or similar can break the system. In SELinux labs, any modifications (if permitted) must target **an isolated lab directory outside host system paths**, approved by a reviewer, with rollback ready. Never run system-wide `setenforce 0` to work around app errors.

### 14.5. AVC Denials Are Evidence, Not a Nuisance

SELinux AVC records normally log `scontext`, `tcontext`, `tclass`, and the denied operation. Use them to confirm policy blocks the intended action. However, audit logs can be rate-limited or missing; absence of AVCs does not prove SELinux had no denials or that all access was permitted.

## 15. SELinux on Kubernetes: `seLinuxOptions` and Storage

### 15.1. SELinux SecurityContext

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: selinux-review
  namespace: security-lab
spec:
  securityContext:
    seLinuxOptions:
      level: "s0:c123,c456"
  containers:
    - name: app
      image: registry.example.invalid/lab/app@sha256:<DIGEST>
      securityContext:
        allowPrivilegeEscalation: false
```

**For reading/review only.** Manual level examples can cause **MCS collisions**; do not deploy verbatim. Many workloads should let the runtime/orchestrator allocate MCS or manage labels per infrastructure policy. Avoid setting custom `type`/`user`/`role` (such as unconfined types) without a threat model and SELinux policy approval.

### 15.2. Enforcement Happens on the Node

`seLinuxOptions` is meaningful only when the host has SELinux loaded/enforcing and the container runtime/storage cooperate properly. Windows nodes or Linux nodes without SELinux receive no protection from this field. Never use a single PodSpec to assume all node pools enforce SELinux.

### 15.3. Volume Relabeling and Mount Contexts

Kubernetes supports SELinux relabeling/mount options for supported volumes; newer versions optimize **SELinux mount options** rather than recursive relabeling in certain cases. Behavior depends on Kubernetes version, feature gates, CSI driver, volume type, and node capabilities.

Practical consequences:

- Pod startup can slow down if many files require relabeling.
- Two Pods with different SELinux contexts sharing a PVC can conflict.
- Storage drivers may not support mount options as expected.
- A misassigned MCS level can break isolation between Pods.
- Lack of label-modification support on NFS/external storage can cause denials.
- Always check actual labels/mount options and volume driver documentation.

### 15.4. Why AppArmor Rules Cannot Be Copied Directly to SELinux

AppArmor can write path-based rules like `deny /etc/shadow r,`. SELinux normally requires policies built around process domains, object types, file classes, and permissions; relabeling and custom types require node management. The two systems differ in **policy language** and **semantics**, and cannot be converted 1:1 by renaming files.

## 16. Seccomp vs. AppArmor and SELinux: Choosing the Right Layer

### 16.1. Action Comparison Table

| Need to block/restrict | Seccomp | AppArmor | SELinux |
|---|---|---|---|
| `bpf()` syscall | Can deny directly | May have relevant rule classes per policy; not a syscall filter | Can enforce access controls; does not replace seccomp |
| `unshare()` syscall | Can deny/filter arguments | Can add profile controls | Can add controls |
| Reading host-mounted `/etc/shadow` | Cannot inspect paths reliably | Path/permission rules | Label/type MAC rules |
| Writing `/srv/data` but not `/run/secrets` | Not a path ACL | File path permissions | Object labels/types and categories |
| Process `ptrace` on another process | Filters `ptrace` syscall without full context | AppArmor `ptrace` rules | SELinux process/domain permissions |
| Mounting filesystems | Can deny `mount` syscall | AppArmor mount rules | SELinux mount permissions |
| Executing binary at a path | Cannot inspect paths safely | Exec rules/profile transitions | Exec types/domain transitions |
| Creating sockets to specific IPs | Seccomp is not an IP-based network policy | Network rules depend on ABI; not a full firewall | Network/port labeling policies depend on setup |
| Blocking traffic to domain A | No | Not a complete DNS/egress solution | Not a complete DNS/egress solution |
| Limiting CPU/memory | No | No | No |
| Applying to Windows node containers | No (Linux-specific) | No | No |

### 16.2. Choose Policies by Risk, Not Tool Preference

- **Kernel syscall attack surface:** seccomp.
- **Path-oriented file access controls:** AppArmor when nodes support it.
- **Labeled object/domain/MCS isolation:** SELinux when nodes support it.
- **Resource quotas:** cgroups + Kubernetes requests/limits.
- **Network egress/ingress:** Kubernetes NetworkPolicy/CNI/eBPF networking controls.
- **Host file visibility:** mount namespaces, avoid `hostPath`, `ro` mounts, DAC/MAC.
- **Privileged operations:** drop capabilities and no-new-privileges.
- **Supply-chain trust:** signed digests, SBOM/CVE, provenance.

### 16.3. Can Multiple LSMs Run on One Kernel?

Linux supports LSM stacking within kernel/configuration limits; however, combining AppArmor and SELinux, hooks, and enforcement **depends on kernel/distro**. Never configure Pods requiring both as if every host supports them simultaneously. A baseline of **seccomp + an LSM actually supported by the host** is far more reliable than checking boxes for both without enforcement.

### 16.4. Combined Policies Still Have Blind Spots

An attack may use permitted syscalls, read files the app is allowed to access, exfiltrate over permitted connections, or abuse third-party plugins. Image signing, seccomp, and MAC do not replace code patches, least-privilege secrets, authentication, runtime plugin allowlists, and incident response.

## 17. Verifying Actual Node and Container Runtime Conditions

### 17.1. Three Required Layers

For runtime protections to take effect, verify:

- **Kernel:** supports seccomp-BPF and the relevant LSM.
- **Container runtime:** Docker Engine/containerd/CRI-O/runc/crun/Podman supports the policy and is not configured to skip it.
- **Orchestrator:** kubelet/PodSpec, admission, profile distribution, and compatible volume drivers.

A syntactically valid PodSpec **does not install seccomp/AppArmor/SELinux** onto a Linux host.

### 17.2. Environment Matrix

| Node type | Seccomp | MAC | What to verify |
|---|---|---|---|
| Ubuntu-like with containerd | Usually supported | Usually AppArmor | LSM enabled, preloaded profiles, and node runtime |
| Fedora/RHEL-like with CRI-O | Usually supported | Usually SELinux | `getenforce`, SELinux policy, volume labels |
| Docker Desktop | Depends on Linux VM | Depends on VM | Do not infer from Windows/macOS host |
| Rootless Podman | Depends on kernel/runtime | Depends on distro | User namespaces, labels, capabilities, and mounts |
| Windows nodes | No Linux seccomp | No Linux AppArmor/SELinux | Windows-specific isolation policies |

These are **common characteristics**, not guarantees across every distro/version. Check actual node pools, runtime versions, architectures, and feature gates.

### 17.3. Docker Desktop Does Not Represent Production Kubernetes

- `docker info` on a developer laptop does not show what seccomp profile Kubernetes nodes use.
- A cluster may run containerd without dockerd.
- A `Localhost` seccomp profile must reside under the node's kubelet seccomp root, not the laptop filesystem.
- An AppArmor profile file on disk and a loaded profile name are two different things.
- SELinux policies and file labels are managed by nodes/storage drivers, not copied verbatim from laptops.

### 17.4. Node Policies Are Security-Critical Artifacts

An actor authorized to modify seccomp JSON, load AppArmor profiles, or alter SELinux policy modules on a host can change privileges for many workloads. Manage them like release artifacts: reviewed, versioned, hashed, deployed by least-privileged agents, audited, and rollback-capable.

### 17.5. Preventing Scheduler/Node Mismatches

- Classify node pools by OS/arch/kernel/runtime/LSM.
- Distribute profiles before scheduling workloads that require them.
- Use labels/taints and affinity or selectors when profiles are not present on all nodes.
- Test across every target node class.
- Monitor drift when new nodes join or node images upgrade.
- Never auto-fallback from `Localhost` to `Unconfined` just to start workloads.

## 18. Privileged, Capabilities, and No-New-Privileges

### 18.1. `privileged: true` Alters Isolation Boundaries

Kubernetes documentation confirms **privileged containers run seccomp `Unconfined`**. AppArmor/SELinux confinement can also be relaxed/bypassed by the runtime when privileged. A `seccompProfile: RuntimeDefault` field in Pod YAML holds no value as proof of kernel filtering when the container is privileged.

Never use `privileged` to solve an `Operation not permitted` error in a standard app. If host device access is needed, evaluate device plugins/`runtimeClass` and least-privilege grants.

### 18.2. `CAP_SYS_ADMIN` Is Too Broad

`CAP_SYS_ADMIN` spans numerous mount/namespace/kernel operations. `allowPrivilegeEscalation: false` is incompatible with privileged containers or `CAP_SYS_ADMIN` in Kubernetes security contexts per official docs. Never add this capability merely to fix volume access; first diagnose DAC/MAC/volume mount issues.

### 18.3. `no_new_privs` Does Not Drop Existing Rights

`allowPrivilegeEscalation: false` requests Linux `no_new_privs` per runtime semantics. It blocks certain privilege escalation avenues via `execve`/setuid, without stripping capabilities or file permissions the process **already holds**. Combine with non-root, drop ALL, and seccomp/LSM.

### 18.4. Rootless Does Not Exempt from Seccomp

User namespaces/rootless runtimes reduce host UID impact, yet the host kernel still handles syscalls. Seccomp/LSM add protective layers subject to runtime/kernel support caveats. A rootless container holding access to private keys or privileged sockets still carries severe security consequences.

### 18.5. Final Outcome Depends on Multiple Layers

A file write permitted by DAC can still be denied by AppArmor/SELinux. A syscall permitted by seccomp can still be rejected by the kernel for lacking a capability. **`EPERM` does not reveal which layer blocked it**; verify evidence at each layer.

## 19. Threat-Model-Driven Policy Design

### 19.1. From Threat to Control

| Target / risk | What to determine | Appropriate control |
|---|---|---|
| Kernel attack surface from RCE | Which syscalls are truly needed? | Seccomp |
| Reading host secrets via volume | Which paths/labels are mounted? | Avoid mounts + AppArmor/SELinux + DAC |
| Replacing binaries/configs | Which files must the app write? | Read-only rootfs + MAC + least privilege |
| Namespace/mount manipulation | Which capabilities/syscalls are needed? | Drop caps + seccomp + LSM |
| Accessing another tenant's data | Cross-Pod shared volumes/labels | SELinux MCS + volume isolation |
| Ptrace/signaling processes | PID namespaces, tracing needs | LSM + seccomp + namespaces |
| Exfiltration over HTTPS | Which egress paths exist? | NetworkPolicy/proxy/IAM, not seccomp alone |
| Malicious supply-chain image | Which image digest/issuer? | Registry admission, signatures/SBOM/provenance |

### 19.2. Policy Development Workflow

1. Record baseline image digest, app, runtime, kernel, LSM, and actual configuration.
2. Start with `RuntimeDefault`, non-root, drop caps, and no-new-privileges.
3. Capture legitimate process/syscall/file accesses on realistic test workloads.
4. Identify features/plugins/error paths not yet exercised.
5. Select custom seccomp/AppArmor/SELinux rules targeting specific blocks.
6. Review impact on file permissions, volumes, and native library behavior.
7. Test positive paths, negative denied operations, and performance.
8. Canary on a node pool running matching runtime/kernel versions.
9. Monitor denials, CrashLoops, latency, and unexpected behavior.
10. Roll out with versioning/owner/approval, and roll back to **a reviewed profile**, never `Unconfined`.

```mermaid
flowchart LR
    MODEL["Threat model + workload behavior"] --> BASE["RuntimeDefault + LSM baseline"]
    BASE --> CANDIDATE["Versioned custom profile"]
    CANDIDATE --> POS["Positive functional tests"]
    CANDIDATE --> NEG["Negative deny tests"]
    POS --> READY["Node profile readiness + hashes"]
    NEG --> READY
    READY --> CANARY["Canary deployment"]
    CANARY --> OUT{"Compatible and enforcing?"}
    OUT -->|Yes| RELEASE["Approved rollout + drift monitoring"]
    OUT -->|No| BACK["Fix or rollback to reviewed profile"]
    BACK --> CANDIDATE
```

### 19.3. Do Not Use Healthchecks as a Syscall Allowlist

`/healthz` typically skips TLS negotiation, DNS retries, log rotation, migrations, signal handling, worker threads, scheduled jobs, FFI/JIT, and plugin paths. A profile derived from a single trace can cause outages post-deploy. The test matrix must cover startup, steady state, peak load, shutdown, and failure modes.

### 19.4. Protect the Policy Update Path

A `Localhost` file manually edited on a node alters confinement for new containers without changing the image digest. Track profile hashes and loader state. A policy "sitting in Git" that is never distributed properly represents **configuration drift**.

## 20. Distributing Custom Profiles and Versioning

### 20.1. Seccomp Localhost Path

Kubernetes `Localhost` resolves files relative to the kubelet seccomp root, typically shaped like:

```text
<kubelet-root>/seccomp/profiles/api-restrict-v3.json
```

In a Pod:

```yaml
securityContext:
  seccompProfile:
    type: Localhost
    localhostProfile: profiles/api-restrict-v3.json
```

Kubelet `--root-dir` may differ across nodes. Never place an absolute path in `localhostProfile`; never assume a profile on a CI runner exists on cluster nodes.

### 20.2. AppArmor Localhost Is the **Loaded Profile Name**

```yaml
securityContext:
  appArmorProfile:
    type: Localhost
    localhostProfile: api-apparmor-v3
```

The name `api-apparmor-v3` must exist as a loaded profile in the node's kernel, not merely as a file in Git or a ConfigMap.

### 20.3. SELinux Policy Distribution

SELinux uses host policy modules and labels rather than a per-Pod JSON file. Custom policies require host admin workflows, type/MCS verification, and storage behavior checks. Do not run `semodule`, `setenforce`, or relabel host directories in theoretical labs.

### 20.4. Security Profiles Operator and Node Management

Profiles can be distributed via node image baking, configuration management, or Security Profiles Operator as supported by the cluster/version. Operators/DaemonSets touching node security configuration must be reviewed because they often need host privileges. The scheduler is not automatically aware of loaded profiles; node labels/affinity and readiness checks may be required.

### 20.5. Illustrative Release Record

```yaml
runtime_policy_release:
  service: checkout-api
  image_digest: "sha256:<IMAGE_DIGEST>"
  node_class: "linux-amd64-containerd"
  seccomp_profile: "profiles/checkout-v3.json"
  seccomp_profile_sha256: "<ACTUAL_HASH>"
  apparmor_profile: "checkout-v3"
  apparmor_profile_sha256: "<ACTUAL_HASH>"
  selinux_policy_package: "<HOST_POLICY_VERSION>"
  security_reviewer: "<REVIEWER>"
  canary_group: "staging"
  rollback_profile: "v2"
```

This is an **internal schema**; Kubernetes does not automatically validate profile SHA-256 hashes from these fields.

### 20.6. Fail-Safe Behavior

If a node lacks a required profile and a Pod requests `Localhost`, **block/schedule onto another node** rather than falling back to `Unconfined`. Emergency overrides require a break-glass owner, TTL, audit, and compensating controls.

## 21. Verifying Seccomp Enforcement on a Process

### 21.1. `/proc/self/status`

On Linux:

- `Seccomp: 0` — seccomp disabled.
- `Seccomp: 1` — strict mode.
- `Seccomp: 2` — filter mode.
- `Seccomp_filters` can indicate filter count where supported by the kernel.

Reading only the status of the command process:

```bash
grep -E '^(Name|Pid|NoNewPrivs|Seccomp|Seccomp_filters):' /proc/self/status
```

**Note:** `/proc/self` here refers to the `grep` process itself. To inspect app PID 1, read `/proc/1/status` within the appropriate PID namespace with proper permissions. Distroless images may lack a shell/`grep`; use node/approved lab instrumentation instead of embedding privileged debugging tools into production images.

### 21.2. `Seccomp:2` Does Not Identify **Which** Filter

Filter mode could reflect an overly permissive custom `defaultAction: ALLOW` profile or a stricter profile. Combine PodSpec/kubelet/runtime config, profile file hashes, negative tests, and audit logs. Never conclude the active profile is `RuntimeDefault` solely from seeing `2`.

### 21.3. `strace` Reveals Behavior Within Limits

On the learner's own lab VM:

```bash
strace -f -c /bin/true
```

This observes a benign process without modifying app files, yet requires `ptrace` permissions; tracing can be blocked by seccomp/LSM. It records syscalls **observed in one session**, not proof that unobserved syscalls are never invoked. Never attach `strace -p` to production processes or add `SYS_PTRACE` to gather unauthorized data.

### 21.4. Seccomp Auditing Is Not Always Complete

`SCMP_ACT_ERRNO` can return errors without emitting convenient logs. `SCMP_ACT_LOG` lets syscalls run (not a denial). `SCMP_ACT_KILL_PROCESS` terminates processes and logs differently from `ERRNO`. Collectors have rate limits and syscall filter coverage bounds; document observation limitations.

## 22. Reading AppArmor and SELinux Audit Evidence

### 22.1. AppArmor: Effective Profile and Mode

On an AppArmor-enabled node with authorized lab host access:

```bash
# READ-ONLY on lab host; does not alter LSM config.
sudo aa-status
sudo journalctl -k --since "10 minutes ago" --no-pager
```

Inside a lab container, you can read:

```bash
cat /proc/1/attr/current
```

Example:

```text
api-apparmor-v3 (enforce)
```

This is **simulated output**. `cat /proc/1/attr/current` must be interpreted in light of the active kernel/LSM; do not conclude AppArmor is disabled from a non-`enforce` string if the host runs SELinux.

### 22.2. AppArmor DENIED Log

Illustrative log:

```text
apparmor="DENIED" operation="open" profile="api-apparmor-v3"
name="/run/secrets/example" requested_mask="r" denied_mask="r"
```

Identify which process, profile, path, permission, UID, and timestamp occurred. For secrets, never read `/run/secrets/example` contents just to "verify"; inspect path metadata and audit denials under authorized privileges.

### 22.3. SELinux AVC Log

```text
avc: denied { write } for pid=123 comm="app"
scontext=system_u:system_r:container_t:s0:c11,c22
tcontext=system_u:object_r:etc_t:s0
tclass=file permissive=0
```

**Synthetic** data solely for reading fields:

- `scontext`: requesting process label.
- `tcontext`: target object label.
- `tclass`: object class, e.g., file/dir/socket.
- `{ write }`: denied operation.
- `permissive`: logging/enforcement context per record.

Exact SELinux policy rules cannot be inferred from one line alone; inspect distro policy, allow/neverallow rules, and actual object labels.

### 22.4. Read-Only Audit Commands on Authorized Lab Machines

```bash
# READ-ONLY, only when host audit tools exist and user is authorized.
sudo ausearch -m AVC,USER_AVC --start recent

# READ-ONLY kernel journal.
sudo journalctl -k --since "10 minutes ago" --no-pager
```

If access is not granted, report **OBSERVABILITY_GAP**; never use privileged Pods, `hostPID`, or host mounts to bypass access controls. Never run `audit2allow` and blindly apply every suggested allow rule—it can open overly broad permissions.

### 22.5. Audits Do Not Prove Absence of Attack

Logs can be rate-limited, lack process metadata, suffer clock drift, or be tampered with if a node is compromised. Collect via approved host collectors tagged with Pod UID/container ID/node/timestamp/file labels, protected by ACLs and proper retention.

## 23. Troubleshooting `EPERM`, `EACCES`, or CrashLoops

### 23.1. A Decision Tree

```mermaid
flowchart TD
    FAIL["EPERM / EACCES / SIGSYS / Pod startup failure"] --> DETAILS["Record operation, time, PID, image/node/profile"]
    DETAILS --> DAC{"UID/GID, file modes, RO mount, or missing capability?"}
    DAC -->|"Yes"| FIXDAC["Fix permissions/mounts cleanly under least privilege"]
    DAC -->|"No/unclear"| SEC{"Syscall blocked by seccomp?"}
    SEC -->|"Yes"| FIXSEC["Review syscall, errno, arch, libseccomp, profile"]
    SEC -->|"Unclear"| MAC{"AppArmor DENIED or SELinux AVC?"}
    MAC -->|"Yes"| FIXMAC["Review process profile/label and object label/path"]
    MAC -->|"No"| OTHER["Review storage, runtime, admission, other LSMs"]
    FIXDAC --> TEST["Regression + negative tests + canary"]
    FIXSEC --> TEST
    FIXMAC --> TEST
    OTHER --> TEST
```

The kernel checks multiple layers, so the flowchart order is a diagnostic guide only; an operation can be blocked by more than one policy.

### 23.2. Crashes When an App Invokes a New Syscall

A newer runtime/libc may attempt syscalls like `clone3`, `io_uring_setup`, or other interfaces; seccomp action/errno determines whether it falls back or crashes depending on implementation. Check:

- Did app/runtime/libc versions change?
- Is there evidence of the exact syscall and return code?
- Are architecture/kernel/libseccomp and runtime compatible?
- Did the default profile change across Docker/containerd releases?
- Does it happen on one node pool or all?
- Is a capability or another policy denying it?

Never add `SCMP_ACT_ALLOW` for entire namespace syscall groups just to "fix" it. Evaluate the specific syscall, risk, and update plan.

### 23.3. AppArmor `Localhost` Profile Not Found

Ask:

- Is the profile loaded into the kernel on the **scheduled node**?
- Does YAML use the exact loaded profile name?
- Is the AppArmor LSM enabled?
- Did a newly joined node miss provisioning?
- Is there a Kubernetes field version mismatch (legacy annotation)?
- What exact error do kubelet/runtime events report?

If a profile is missing, **never switch to `Unconfined`**; fix distribution or node placement. Record logs and profile hashes.

### 23.4. SELinux Denials on PVCs

Ask:

- Are DAC UID/GID/`fsGroup` correct?
- Is the mount `readOnly` or the file immutable?
- What is the process SELinux domain/MCS level?
- What is the target file type and level?
- Does the volume driver support relabeling/mount contexts?
- Are two Pods with different MCS sharing the PVC?
- Did an operator accidentally relabel a host path via `:Z`/`chcon`?

Never fix via `chmod 777` or `setenforce 0`. Identify the root cause and fix file type/volume policy under change control.

### 23.5. Runtime Pod `securityContext` May Not Reflect Effective State

`kubectl get pod -o yaml` only shows requested/stored configuration. Combine kubelet/runtime effective mode, `/proc`, AppArmor mode, SELinux process/file contexts, denial logs, and authorized negative tests.

## 24. CI/CD Policy-as-Code and Admission

### 24.1. Releases Must Bind Images and Runtime Policies

A workload release spans multiple artifacts:

```text
Source C -> signed image digest D
          + SBOM/VEX/CVE policy
          + Kubernetes manifests
          + seccomp profile version/hash
          + AppArmor profile name/hash, if supported by nodes
          + SELinux node policy + volume labels, if supported by nodes
          + runtimeClass/node pool compatibility matrix
          + positive & negative test evidence
```

If you only sign image D yet alter a `Localhost` profile on a node, **the security posture changes without D changing**. Thus, version and monitor drift for runtime profiles independently.

### 24.2. Security Gate Pseudocode

```text
require image_digest_is_immutable_and_approved
require image_sbom_and_scan_subjects_match_digest
require pod.privileged == false
require all_linux_containers_seccomp in {RuntimeDefault, Localhost}
require no container seccomp == Unconfined
require allowPrivilegeEscalation == false
require capabilities dropped unless reviewed exception

for each target_node_class:
  require seccomp_kernel_support
  if seccomp Localhost: require verified profile present
  if AppArmor required: require kernel AppArmor and profile loaded
  if SELinux required: require SELinux Enforcing and storage compatible

require profile versions/hashes have review and distribution plan
require positive and negative runtime tests
require expiry and owner for any exception
release canary, then full rollout if acceptance criteria met
```

This is **illustrative policy logic**, not Kubernetes API YAML or a CLI script. Omitting explicit `RuntimeDefault` can fail Restricted PSA even when kubelet defaults it; verify cluster admission and API semantics for your version.

### 24.3. Pod Security Admission

Kubernetes Restricted policy restricts `privileged`, seccomp `Unconfined`, disallowed capabilities, and other fields. Namespace labels enable `enforce`/`audit`/`warn` per Pod Security Admission version. However, Pod Security **does not distribute custom seccomp/AppArmor files**, does not inspect actual SELinux volume labels, and does not prove effective runtime state.

### 24.4. Check All Container Types

A Pod can contain app containers, init containers, sidecars, and ephemeral/debug containers. Never inspect only `spec.containers[0]`. Container-level `securityContext` can override Pod profiles; policy engines must catch `Unconfined` overrides.

### 24.5. Negative Test Matrix

| Input | Expected production outcome |
|---|---|
| Pod `seccompProfile: Unconfined` | DENY |
| Pod `RuntimeDefault` but container overrides to `Unconfined` | DENY |
| `privileged: true` | DENY |
| AppArmor `Localhost` profile not loaded on node | BLOCK scheduling/start or preflight |
| Signed app yet seccomp file hash unreviewed | HOLD/DENY |
| SELinux disabled on a node class requiring enforcing | BLOCK placement |
| Sensitive `hostPath` mounted writable | DENY per volume policy |
| `allowPrivilegeEscalation: true` | DENY per Restricted policy |
| Non-root, `RuntimeDefault`, approved LSM, tests pass | Candidate PASS if other controls pass |

## 25. Canary, Compatibility, and Performance

### 25.1. Operational Cost

Seccomp/LSM layers have overhead varying by kernel/rules/call patterns; in many cases, **the larger cost is compatibility and debugging**, not latency. Overly strict custom rules can cause intermittent failures during peak load, log rotation, or shutdown. Relabeling large volumes under SELinux can slow startup; policy rollouts require observation.

### 25.2. A Canary That Answers Key Questions

1. Use a node pool representative of kernel/runtime/architecture.
2. Establish baseline metrics before profile changes.
3. Exercise full startup, health, business requests, background jobs, shutdown, and failure cases.
4. Apply V2 in staging, then on a canary Pod subset.
5. Monitor 4xx/5xx, latency, restarts/OOM, audit denials, and SELinux relabel times.
6. Inspect every denial event: malicious action or missed legitimate behavior?
7. Roll out or roll back to **reviewed V1**, never default `Unconfined`.
8. Record image digests/profile hashes/test window/owner.

### 25.3. Recommended Metrics

| Metric | Meaning | Caveat |
|---|---|---|
| % Pods `Seccomp:2` | Filter mode coverage | Does not reveal exact profile |
| % AppArmor processes in enforce | MAC coverage on AppArmor hosts | Does not apply to SELinux-only hosts |
| % SELinux nodes enforcing | Node baseline | Does not confirm container domain is confined |
| AVC/AppArmor denied events | Policy effectiveness/compatibility | May be missing due to audit settings |
| Pod start failures after policy rollout | Compatibility signal | Could be caused by registry/volume failures |
| `Localhost` profile hash drift | Node config integrity | Requires trusted node instrumentation |
| `Unconfined`/privileged exceptions | Security debt | Requires owner + expiry |
| Rollback time | Operational resilience | Never weaken security uncontrollably |

### 25.4. Log Data Also Requires Protection

Audit logs can contain file paths, PIDs, service names, labels, or sensitive app details. Collect only needed fields, enforce access control, retention, and redaction per policy. Never copy raw secrets or customer data into reports to explain a denial.

## 26. Workload-Specific Control Selection Scenarios

### 26.1. Minimal Web API

A Go HTTP API running from `scratch` still invokes kernel syscalls. Baseline `RuntimeDefault` + non-root + no-new-privileges; restrict host mounts and use suitable LSMs to limit file access. Test DNS/TLS, shutdown signals, and runtime plugins before customizing.

**A minimal image does not mean zero syscall attack surface.**

### 26.2. File-Writing Batch Processor

A job needs to write `/data/out` with no reason to touch `/etc`/`/run/secrets`. Seccomp is not path-aware; use mounts/DAC/AppArmor or SELinux labels. An AppArmor profile `deny /** w,` will break the job; write allow/deny rules tailored to needs and verify negative tests with benign paths.

### 26.3. JVM and `clone3` Syscall

A JVM or libc probing newer syscalls can fall back on `ENOSYS` or fail on other errnos depending on implementation. Never "fix" this with `seccomp=unconfined` in production; test JVM behavior on actual node runtimes, profile/syscall arguments, and supported upgrades.

### 26.4. GPU or FUSE Workloads

Native driver/device operations and container mount setups may require greater privileges than a web API. Rather than running fully `privileged`, use device plugins, `runtimeClass`, volume policies, per-device/LSM rules, and explicit reviewed syscall/capability exceptions. Test node architecture, driver versions, and SELinux device labels.

### 26.5. Dynamic Plugins

An app loads `.so` files from a PVC: seccomp limits syscalls, AppArmor/SELinux govern paths/objects, yet **neither verifies plugin publisher or cryptographic signature**. Enforce artifact digest allowlists, signed plugins, SBOM/VEX, and volume write restrictions.

### 26.6. Docker Socket and `hostPath`

Avoid mounting Docker/containerd sockets or host secrets directories into app containers. Even a signed image with seccomp/AppArmor poses a severe host-compromise risk if granted a high-privilege runtime control socket.

## 27. Incident Response for Detected Policy Bypasses or Anomalous Denials

### 27.1. Scenario

A web service Pod generates `bpf()` denials and SELinux AVCs while attempting to read a host-mounted file. It could be a legitimate profiler needing access, an app regression, or an exploitation attempt. Never assume malware from a single denial record; triage using context, source image, workload path, and threat intelligence.

### 27.2. Runbook

```mermaid
flowchart TD
    ALERT["Anomalous seccomp/MAC denial"] --> MAP["Map Pod UID/PID/node/digest/time"]
    MAP --> SAVE["Preserve audit, profile versions/hashes, securityContext"]
    SAVE --> AUTH{"Legitimate operation per business context?"}
    AUTH -->|"No / suspected compromise"| CONTAIN["Contain workload/egress/credentials per IR"]
    AUTH -->|"Yes and profile wrong"| CORRECT["Review minimal policy fix in lab"]
    CONTAIN --> SCOPE["Inspect kernel/host exposure and other workloads"]
    SCOPE --> PATCH["Patch/rebuild/revoke tokens if needed"]
    CORRECT --> TEST["Positive + negative tests"]
    PATCH --> TEST
    TEST --> CANARY["Canary reviewed image/profile"]
    CANARY --> MON["Monitor and document postmortem"]
```

### 27.3. Investigative Evidence

- UTC timeline, node pool/kernel/runtime/LSM mode.
- Pod UID, namespace, image index/child digests, and process IDs.
- Exact seccomp JSON hash, AppArmor loaded profile hash/name, SELinux policy version/labels.
- Audit syscall/errno/architecture, AppArmor `operation/denied_mask`, and SELinux `scontext/tcontext/tclass`.
- DAC UID/GID/capabilities, no-new-privileges, mount modes.
- PVC/CSI/bind mount metadata (never read secret contents).
- CI/CD/profile approvals, image signatures/SBOM/CVE/VEX.
- Runtime egress/filesystem changes and scope of affected workloads.
- Containment/rebuild/rollout/rotation decisions and owners.

### 27.4. Do Not "Quick-Fix" by Disabling Protections

Never run `setenforce 0`, `aa-complain`, `seccomp=unconfined`, `privileged: true`, `chmod -R 777`, or relabel host system directories solely to triage an application failure. If break-glass is mandatory, require approval, TTL, narrowed scope, logging, and a rollback plan.

### 27.5. Decision Outcomes

| Observation | What to verify | Decision |
|---|---|---|
| `bpf()` denied | Is there a legitimate profiler? | Do not allow `bpf` broadly by default |
| AppArmor denied reading secrets | Does the app truly need those secrets? | Policy may be blocking correctly |
| SELinux AVC on volume | Object/process labels and storage driver | Fix labeling within proper scope |
| `Seccomp: 0` on expected confined Pod | Privileged/kubelet defaulting/runtime drift | Treat as configuration finding |
| `Localhost` profile missing on node | Distribution/scheduler gap | Fix node readiness |
| Signed image, runtime `Unconfined` | Two independent controls | Enforce runtime policy |

## 28. Lab 1 — Inspecting Seccomp/MAC Effective State Without Changing Config

### 28.1. Goal

Distinguish **intended configuration** from **kernel effective state**. This lab uses a Linux VM/container lab where the learner can inspect their own process info without requiring root or accessing other Pods.

### 28.2. Preparation

- An authorized Linux lab or lab Pod/container permitting `exec`.
- Do not use the production host PID namespace.
- `cat`/`grep`/`id` available in the image; if distroless, complete as a tabletop exercise using sample output.
- Collect metadata only; **never read Secrets contents or sensitive host files**.

### 28.3. Reading State Practice

```bash
# Read only the status of the grep command process.
grep -E '^(Name|Pid|NoNewPrivs|Seccomp|Seccomp_filters):' /proc/self/status

# Read LSM context attached to current process, if supported by kernel.
cat /proc/self/attr/current

# Read UID/GID and groups only.
id
```

Hypothetical output for a container process:

```text
Name:  grep
Pid:   42
NoNewPrivs:  1
Seccomp:     2
Seccomp_filters: 1

docker-default (enforce)
uid=10001(app) gid=10001(app) groups=10001(app)
```

This output is **not real measured output**. An SELinux node might display a label like `system_u:system_r:container_t:s0:c...` instead of an AppArmor profile, or `/proc/.../attr/current` may be unreadable depending on kernel/config.

### 28.4. Tasks

1. Explain why `Seccomp: 2` means filter mode, **not which rule list is loaded**.
2. Explain `NoNewPrivs: 1` and why it does not replace capabilities.
3. Verify which process is being measured (`self` vs. PID 1).
4. Record kernel/runtime/node/architecture if authorized metadata sources exist.
5. For AppArmor output, identify the profile name and `enforce`/`complain`.
6. For SELinux output, parse user/role/type/level.
7. List at least three ways a PodSpec can look right yet fail kernel enforcement as intended.

### 28.5. Guided Answers

- `Seccomp: 0` warns if policy mandates filtering, but confirm you checked the right process.
- An AppArmor profile name showing `enforce` is stronger evidence than a Pod manifest alone, though negative deny tests remain necessary.
- SELinux context shows type/level; confirm host `Enforcing` and target file labels.
- Absence of `Seccomp_filters` does not automatically mean no seccomp (kernel/version differences).
- `NoNewPrivs: 0` needs review if policy mandates `allowPrivilegeEscalation: false`.
- A newly spawned process could run under a different profile if runtime/PodSpec differs; do not extrapolate from one process.

**Pass criterion:** accurately state effective state and at least three measurement limitations.

## 29. Lab 2 — Seccomp JSON Denying `uname` Syscall on an Isolated Docker VM

### 29.1. Goal and Warning

This is an **optional lab with side effects**: creating a test JSON file and a short-lived container on a lab Docker VM. **Never use this profile in production**, because `defaultAction: SCMP_ACT_ALLOW` is less protective than Docker's default. Without a Docker lab, analyze visually and review expected outcomes only.

### 29.2. Lab Profile

Create `deny-uname-lab.json` in an isolated lab workspace:

```json
{
  "defaultAction": "SCMP_ACT_ALLOW",
  "architectures": ["SCMP_ARCH_X86_64"],
  "syscalls": [
    {
      "names": ["uname"],
      "action": "SCMP_ACT_ERRNO",
      "errnoRet": 1
    }
  ]
}
```

This file applies to **x86_64 Linux** examples and is not a portable ARM64 profile. Syscalls used during container startup vary by libc/image, so verify behavior on the target VM.

### 29.3. Positive/Negative Test

On an **authorized Docker lab**, after creating the JSON file above:

```bash
# Use only images from trusted digests in lab; busybox:1.36 is a sample tag.
docker run --rm --security-opt seccomp=builtin \
  busybox:1.36 uname -a

# LAB-ONLY: custom default-ALLOW profile; strictly non-production.
docker run --rm \
  --security-opt seccomp=deny-uname-lab.json \
  busybox:1.36 uname -a
```

If Docker CLI resolves profile paths relative to the working directory, the file must sit in the exact CWD. The first command should succeed if builtin default allows `uname`; the second **typically** reports `Operation not permitted`, though actual outcomes must be recorded rather than assumed if the host lacks support.

### 29.4. Questions

1. Why was `uname` denied in the second test? → `SCMP_ACT_ERRNO` rule.
2. Why is this profile **not** production-safe? → Default `SCMP_ACT_ALLOW`; nearly all other syscalls are permitted.
3. Does it block `cat /etc/shadow`? → No, it does not inspect filenames; other permissions decide.
4. What happens on ARM64? → Architecture/rule support differs; use a compatible profile and verify rather than inferring from x86 tests.
5. Should every denied syscall be set to `KILL_PROCESS`? → No; consider availability and compatibility.

### 29.5. Report

```text
Host architecture + kernel:
Docker version:
Profile SHA-256:
Control command exit code:
Seccomp test command exit code:
Observed error:
Expected/actual:
Security caveat about default ALLOW:
Would this be approved in prod? No.
```

**Pass criterion:** distinguish demonstration denylists from baseline allowlists, and never convert this demo into a hardening proposal.

## 30. Lab 3 — Kubernetes Seccomp `RuntimeDefault`, `Localhost`, and Precedence

### 30.1. Goal

Verify how Pod-level and container-level fields interact. Prioritize **YAML review and client-side dry-run**. Do not create Pods or push images unless authorized.

### 30.2. Pod Manifest to Read

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: seccomp-precedence-lab
  namespace: security-lab
spec:
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: service
      image: registry.example.invalid/lab/app@sha256:<ACTUAL_DIGEST>
      securityContext:
        seccompProfile:
          type: Localhost
          localhostProfile: profiles/service-v1.json
    - name: metrics
      image: registry.example.invalid/lab/metrics@sha256:<ACTUAL_DIGEST2>
      securityContext:
        allowPrivilegeEscalation: false
  initContainers:
    - name: prepare
      image: registry.example.invalid/lab/preparer@sha256:<ACTUAL_DIGEST3>
      securityContext:
        seccompProfile:
          type: RuntimeDefault
```

Placeholder digests make this spec **non-runnable as-is**. If learners save this YAML in a lab workspace, validate local syntax with:

```bash
kubectl apply --dry-run=client -f seccomp-precedence-lab.yaml
```

`--dry-run=client` does not create Pods; schema validation depends on `kubectl`/version and may still need cluster API discovery. Never run actual `kubectl apply` in production.

### 30.3. Answer Table

| Container | Effective seccomp request | Why? |
|---|---|---|
| `service` | `Localhost: profiles/service-v1.json` | Container override |
| `metrics` | `RuntimeDefault` | Inherits Pod-level |
| `prepare` | `RuntimeDefault` | Explicit init-container field |
| Not-yet-added ephemeral container | Per configuration when added | Not present in initial Pod create spec |

### 30.4. Paper Negative Tests

- Change `service` to `Unconfined` → likely violates Restricted.
- Remove `service-v1.json` from one node → startup/scheduling failure if Pod lands there.
- Set `localhostProfile` alongside `type: RuntimeDefault` → invalid schema condition.
- Set `privileged: true` while aiming to enforce seccomp → conflict; seccomp is unconfined.
- Omit Pod-level field without enabling kubelet `seccompDefault` → cannot assume `RuntimeDefault` applies.

### 30.5. Evidence When Authorized to Run a Live Lab

- `kubectl describe pod` and Events, runtime version/node.
- `/proc/1/status` of each container when images have read tools.
- Seccomp profile hash/name on the node and benign negative syscall test.
- Clearly distinguish **effective** vs. **requested** state.

**Pass criterion:** distinguish inheritance, overrides, and node-level prerequisites without using `Unconfined` as an escape hatch.

## 31. Lab 4 — AppArmor `Localhost` and Deny-Write on a Lab Node

### 31.1. Safety Conditions

This exercise includes a step **requiring host admin access to load a profile**; run it only in an **instructor-authorized lab VM/cluster** with snapshots/rollback. Without AppArmor or host admin rights, complete as a tabletop using synthetic logs; never request privileged access in production.

### 31.2. Learning Profile

```text
#include <tunables/global>

profile k8s-lab-deny-write flags=(attach_disconnected) {
  #include <abstractions/base>

  file,
  deny /** w,
}
```

Explanation: `file,` allows a set of file operations under the profile, while explicit `deny /** w,` blocks writes regardless of file mode bits. This is a **demo profile**, not a complete production web server policy.

### 31.3. Loading the Profile (Lab VM Only)

```bash
# LAB-ONLY: instructor/host admin ensures the profile file is reviewed.
sudo apparmor_parser -r -W /etc/apparmor.d/k8s-lab-deny-write

# READ-ONLY: verify loaded profile and mode.
sudo aa-status
```

Loading modifies the host's kernel profile table; **do not execute** without host admin authorization.

### 31.4. Sample Pod YAML

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: apparmor-lab
  namespace: security-lab
spec:
  securityContext:
    appArmorProfile:
      type: Localhost
      localhostProfile: k8s-lab-deny-write
  containers:
    - name: check
      image: registry.example.invalid/lab/busybox@sha256:<ACTUAL_DIGEST>
      command: ["sh", "-c", "sleep 3600"]
```

This template requires a real digest, lab namespace, compatible Pod Security policy, and the profile loaded on the node beforehand.

### 31.5. Expected Steps If Authorized to `exec` in Lab Pod

```bash
# LAB-ONLY: read-only mode check.
kubectl exec -n security-lab apparmor-lab -- cat /proc/1/attr/current

# LAB-ONLY: harmless file creation to confirm denial; never access secrets.
kubectl exec -n security-lab apparmor-lab -- touch /tmp/apparmor-check
```

`touch` is expected to fail with `Permission denied` when the profile is in enforce mode; actual outcomes must be recorded explicitly. If the Pod fails to start, verify the profile is loaded on the exact node; never run `apparmor=unconfined` to bypass the test.

### 31.6. Questions

1. Does `complain` block writes like `enforce`? → No, it does not share enforcement semantics.
2. Can the profile name differ from the filename? → Yes; YAML requires the name loaded into the kernel.
3. Does UID 0 bypass AppArmor? → Not automatically; the profile can still deny it.
4. Does Kubernetes automatically load profiles? → Not by default per docs; requires node provisioning/operator.
5. Can the same policy be used on SELinux-only nodes? → No; translate MAC goals into the corresponding policy system.

**Pass criterion:** trace the full path from profile file → kernel-loaded profile → Pod reference → runtime effective mode → denied operation.

## 32. Lab 5 — SELinux Process Labels, Volume Labels, and AVC Triage

### 32.1. Goal and Boundaries

This exercise is **primarily read-only** on an SELinux-enabled Linux lab node. Never run `setenforce`, `chcon`, `restorecon`, or Docker `:Z` on real hosts just for learning. Instructors may supply synthetic labels if no SELinux node is available.

### 32.2. Safe Observation Commands

```bash
# READ-ONLY with appropriate permissions.
getenforce
sestatus
id -Z
ls -Zd /srv/container-lab/data
ps -eZ
```

`id -Z` shows the context of the current process when SELinux is active; it is not necessarily the Pod app's context. `ps -eZ` may require privileges to view certain processes. `ls -Zd` inspects file/directory labels without reading contents.

### 32.3. Hypothetical Scenario

```text
Process: system_u:system_r:container_t:s0:c12,c34
Data directory: unconfined_u:object_r:default_t:s0
Mode bits: 0777
Observed: app write /data/report.csv -> Permission denied
AVC: denied { write } scontext=container_t tcontext=default_t
```

Questions:

1. Why is `0777` insufficient? → DAC allows it, yet SELinux type/MCS policy can deny it.
2. Should you run `chmod 777` again? → Does not resolve MAC policy.
3. Should you set SELinux Permissive across the whole node? → No.
4. What must be inspected? → Process domain/MCS, target label/type, mount mode, driver, policy.
5. `:z` vs. `:Z`? → Shared vs. private SELinux relabel semantics where supported by Docker.
6. Should `:Z` be used on `/home`/`/etc`? → **No**, severe host disruption risk.

### 32.4. Remediation Design (Tabletop)

- If the volume mount is unnecessary, remove it.
- If needed, apply proper volume/SELinux labels via an approved orchestrator/storage driver.
- Check MCS compatibility when multiple Pods share a volume.
- Keep read-only if the app only reads.
- Review UID/GID/`fsGroup` separately.
- Test on an SELinux Enforcing node in staging and record AVC/positive results.

### 32.5. Report

```text
Host SELinux mode:
App process context:
Volume path / context:
DAC permissions and mount mode:
AVC operation/source/target class:
Root cause candidate:
Safe remediation plan:
Risks of relabel:
Positive/negative verification:
```

**Pass criterion:** distinguish DAC, MAC, and label changes without arbitrarily altering system permissions.

## 33. Lab 6 — Combined `SecurityContext` and Admission Testing

### 33.1. Problem Statement

A team needs to deploy `reporting-api` into namespace `security-lab` with:

- Linux image verified for digest/signature/SBOM.
- Non-root UID 10001; no `privileged`.
- `allowPrivilegeEscalation: false`.
- Drop all capabilities.
- Seccomp `RuntimeDefault`.
- AppArmor `RuntimeDefault` on nodes **actually running AppArmor**.
- Corresponding SELinux policies/volume labels on **SELinux** nodes—never assuming AppArmor and SELinux coexist everywhere.
- Read-only rootfs with a separate writable cache volume.
- Init containers/sidecars must not override to `Unconfined`.

### 33.2. YAML for Review (AppArmor Node Branch)

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: reporting-lab
  namespace: security-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: reporting-lab
  template:
    metadata:
      labels:
        app: reporting-lab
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
          image: registry.example.invalid/lab/reporting@sha256:<REAL_DIGEST>
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: cache
              mountPath: /var/cache/reporting
      volumes:
        - name: cache
          emptyDir:
            sizeLimit: 128Mi
```

**Do not apply verbatim.** The image digest is a placeholder; the app may also need writable paths, probes, resources, a service account, and other controls. `appArmorProfile` requires compatible Kubernetes/node support; on SELinux-only nodes use corresponding SELinux policies rather than transferring the AppArmor field and assuming enforcement.

### 33.3. Positive Test Analysis

| Test | Expected |
|---|---|
| Correct Pod `securityContext`, supported AppArmor node | Eligible for policy validation |
| Process UID 10001 | Passes non-root requirement |
| Effective seccomp filter | `Seccomp:2` if tools/process and runtime support it |
| Effective AppArmor mode | Expected runtime profile `enforce` |
| App writes cache volume | Succeeds if DAC/LSM/mount permit |
| App attempts rootfs write | Denied by read-only mount |
| No access to unneeded mounted secrets | Not mounted; restricted by policy |

### 33.4. Negative Tests

- `seccompProfile.type: Unconfined` → DENY.
- Container overrides Pod-level profile to `Unconfined` → DENY.
- `privileged: true` → DENY.
- `allowPrivilegeEscalation: true` → DENY under Restricted policy.
- Unloaded AppArmor `Localhost` name → block/preflight failure.
- Host lacks AppArmor while policy requires AppArmor → do not schedule there.
- Signed app yet privileged init container → DENY.
- SELinux volume context conflict → triage/deny rollout, never disable SELinux.
- Writable rootfs when policy requires read-only → DENY.
- HostPath Docker socket mount → DENY.

### 33.5. Submission Report

For each test record: `PodSpec field / expected result / actual result (if lab cluster available) / runtime evidence / root cause / safe remediation`. Never mark PASS based solely on YAML parsing.

**Pass criterion:** distinguish schema checks, Pod Security checks, and **kernel effective enforcement** on the right node.

## 34. Lab 7 — Multi-Node Profile Readiness and Configuration Drift

### 34.1. Simulated Cluster

```text
Node A: Ubuntu-like, containerd, AppArmor loaded, seccomp Localhost v3
Node B: Ubuntu-like, containerd, AppArmor loaded, seccomp Localhost v2
Node C: Fedora-like, CRI-O, SELinux Enforcing, seccomp Localhost v3
Node D: Ubuntu-like, containerd, AppArmor disabled, seccomp Localhost file missing

Pod release R:
  image digest I
  seccomp Localhost profiles/reporting-v3.json
  AppArmor Localhost reporting-v3 (on AppArmor nodes)
  needs /data volume writable
```

Nodes and versions are hypothetical. Kubernetes does not automatically map `reporting-v3` to an equivalent SELinux policy on Node C.

### 34.2. Tasks

- Build a **node capability matrix** with LSM mode, seccomp profile hash, runtime version, and storage driver.
- Select eligible nodes for Pod R with justification.
- Explain how Node B v2 could share **the same filename yet differ in contents**.
- Explain why Node D cannot be deemed safe just because the Pod declares `Localhost`.
- For Node C, design an **SELinux-specific admission/deployment policy** instead of copying the AppArmor profile.
- Propose node labels/taints/affinity and preflight profile readiness checks.
- Design the v3 profile rollout across the entire node pool before promoting the app to R.

### 34.3. Guided Answer Matrix

| Node | Seccomp v3 file/hash | Matching LSM | Eligible to schedule Pod R per policy? |
|---|---|---|---|
| A | Present and verified | AppArmor loaded v3 | Candidate PASS |
| B | Only v2 | AppArmor loaded v3 | HOLD until seccomp v3 is deployed |
| C | Present v3 | SELinux enforcing; needs variant policy | Cannot reuse AppArmor spec verbatim |
| D | Missing file | AppArmor disabled | FAIL/HOLD |

### 34.4. Negative Drift Cases

1. Node A upgrades kernel/libseccomp and the profile fails to load.
2. Node B copies v3 file without verifying hash/signature.
3. Node C PVC volume labels conflict with MCS.
4. Node D silently falls back to `Unconfined`.
5. Deployment controller reschedules Pod onto another node pool due to resource pressure.
6. Sidecar injected with an incompatible profile.
7. Policy V3 is replaced on disk while the release record still lists V2.
8. Cluster event logs are missing, obscuring why Pod startup failed.

### 34.5. Deliverable

```text
Node inventory reference:
Kernel/runtime/LSM capabilities:
Profile names + hashes:
Prepared nodes:
Unprepared nodes:
Placement constraints:
Rollout order:
Canary/negative tests:
Rollback plan:
Owner and review time:
```

**Pass criterion:** never treat a filename or node label alone as proof a profile is loaded, and verify versions/hashes across all target nodes.

## 35. Lab 8 — Tabletop Incident: Detecting Disabled Seccomp/MAC

### 35.1. Scenario

A `payments-api` Pod release D1 was built/signed/scanned and originally deployed with:

```text
runAsNonRoot = true
allowPrivilegeEscalation = false
seccompProfile = RuntimeDefault
AppArmor Localhost = payments-v3
readOnlyRootFilesystem = true
```

Following an unreviewed emergency troubleshooting session:

- A deployment patch added `privileged: true` to a diagnostics sidecar.
- AppArmor policy `payments-v3` on one node was switched to `complain`.
- The app Pod received a writable shared volume containing an unapproved native plugin.
- Runtime telemetry detected a new process attempting `bpf()` and reading `/run/host-config`.
- Multiple Pods running the same image digest D1 now exhibit different effective policies.

### 35.2. Investigation Questions

1. Does D1's valid signature mean runtime posture is still compliant? **No.**
2. Can a privileged sidecar bypass seccomp? **Yes, privileged containers run Unconfined per Kubernetes docs.**
3. Does AppArmor `complain` enforce like `enforce`? **No.**
4. Does a writable volume automatically become safe because the app rootfs is read-only? **No.**
5. Why inspect both PodSpec and effective process contexts? **Node/config/runtime drift can create mismatches.**
6. Is a `bpf()` attempt always malware? **No; it could be a legitimate profiler or malicious.**
7. Should you run `setenforce 0` to see if errors disappear? **No, never in production.**
8. Should signer/SBOM/runtime plugins be investigated? **Yes**, though scoped distinctly from MAC violations.
9. Does deleting the plugin file guarantee the code stopped running? **No**, a process may still have it mapped.
10. Is a node changing a profile without changing the image digest incident-worthy? **Potentially yes**, depending on impact/trust policy.

### 35.3. Tabletop Runbook

1. Record UTC incident timeline, nodes, Pod UID, image/child digests, and runtime/LSM states.
2. Preserve seccomp filters/profile hashes and AppArmor/SELinux audit records.
3. Identify the patching actor, admission/break-glass approvals, and added privileges.
4. Compare effective states across all D1 Pods on different node pools.
5. Contain suspicious workloads, egress, and credentials per IR policy if compromise indicators exist.
6. Revert the unauthorized privileged sidecar and restore `enforce` profiles under change control.
7. Quarantine/replace unsigned plugin artifacts, verify sources/hashes, and perform a clean rollout.
8. Build updated profiles/images if needed; run positive/negative and node compatibility tests.
9. Roll out known-good `securityContext`/profile versions; verify `Seccomp:2`, LSM enforcing, and denied-operation tests.
10. Monitor for further attempts and rotate secrets if required by the investigation scope.
11. Document root causes: policy drift, missing approval, privilege bypass, host profile changes.
12. Update admission/node readiness checks to prevent recurrence.

### 35.4. Evidence Deliverable

```text
Case ID / UTC timeline:
Image index + child digests:
Pod UID + namespaces + node pools:
Expected profiles:
Actual seccomp mode:
Actual AppArmor/SELinux context:
Profile hash drift:
Runtime denials / syscall + object:
Unauthorized config changes:
Runtime plugin artifact identity:
Containment/actions:
Known-good rollback profile/image:
Post-remediation positive/negative tests:
Remaining gaps + owner + deadline:
```

### 35.5. Grading Rubric

| Criterion | Meets expectations when |
|---|---|
| Scope | Distinguishes app, sidecar, node, and plugin |
| Evidence | Includes Pod UID/timestamps/image digest/profile hashes/logs |
| Root cause | Pinpoints privileged/complain/volume drift rather than blaming "app bug" |
| Containment | Never recommends disabling production protections |
| Recovery | Restores enforcing profiles and verifies actual process state |
| Governance | Includes change approval, owner, rollback, and anti-drift tests |

**Pass criterion:** prove profiles are enforced at runtime, not just in Git; handle bypasses using security incident runbooks without deleting logs or weakening protections to mask errors.

## 36. Production Checklist for Applying Seccomp and MAC

### 36.1. Context and Runtime

- [ ] Service/workload owner, risk tier, and environment identified.
- [ ] Exact image index/child manifest digest confirmed.
- [ ] SBOM/CVE/VEX/security review archived for the image.
- [ ] Node OS/kernel/libseccomp/container runtime versions confirmed.
- [ ] Host architecture and `runtimeClass` recorded, if applicable.
- [ ] Nodes classified by AppArmor, SELinux, or other LSM usage.
- [ ] Verified kernel actually supports seccomp filter mode.
- [ ] Verified which node pools have AppArmor profiles loaded.
- [ ] Verified whether SELinux hosts are `Enforcing`, `Permissive`, or `Disabled`.
- [ ] Reviewed containers, init containers, sidecars, and ephemeral containers.
- [ ] No `privileged` workloads outside approved exceptions.
- [ ] No `CAP_SYS_ADMIN` or broad capabilities outside exceptions.
- [ ] Trust boundaries (host mounts, secrets, devices, networks) documented.

### 36.2. Seccomp

- [ ] Linux containers request `seccompProfile: RuntimeDefault` or approved `Localhost`.
- [ ] No overlooked `Unconfined` overrides at container level.
- [ ] Kubelet `seccompDefault` verified if relying on defaulting.
- [ ] Did not assume Docker default seccomp matches containerd/CRI-O.
- [ ] Custom JSON profiles validated against runtime/kernel/libseccomp support.
- [ ] Architecture/ABI of syscall rules match deployed platforms.
- [ ] Custom `defaultAction` does not inadvertently allow all syscalls.
- [ ] `ERRNO`/`LOG`/`KILL` effects understood and tested.
- [ ] `Localhost` references point to valid files under kubelet seccomp root.
- [ ] Profile files have versions/hashes, owners, and tamper protection.
- [ ] Target nodes receive profiles before scheduling Pods.
- [ ] Tested startup, normal workload, error/shutdown, and native paths.
- [ ] Benign negative syscall tests executed.
- [ ] Effective `Seccomp` state verified on the right process.
- [ ] Did not treat `Seccomp:2` alone as proof of the right policy.
- [ ] Runtime syscall denials collected where feasible, with audit blind spots documented.

### 36.3. AppArmor

- [ ] Node kernel actually enables AppArmor.
- [ ] Profiles loaded and in `enforce` mode where policy requires.
- [ ] Pod/container `appArmorProfile` declares the proper API version.
- [ ] `RuntimeDefault` and `Localhost` names/paths are not mixed up.
- [ ] `localhostProfile` matches the loaded profile name on the node.
- [ ] AppArmor profiles are actually present on all eligible nodes.
- [ ] Scheduler/placement prevents Pods from landing on nodes missing profiles.
- [ ] File/path/exec transition permissions have rationale and tests.
- [ ] `complain` mode is not left as production enforcement instead of `enforce`.
- [ ] AppArmor `DENIED` logs analyzed down to the exact operation.
- [ ] Positive tests still pass; negative tests are denied as expected.
- [ ] Did not replace `docker-default` globally with unreviewed custom profiles.

### 36.4. SELinux and Volumes

- [ ] Host SELinux is `Enforcing` where workloads rely on this MAC layer.
- [ ] Process domain/type and file/volume object labels confirmed.
- [ ] `user:role:type:level` and MCS categories understood.
- [ ] MCS levels not arbitrarily reused across tenants/Pods.
- [ ] Custom `seLinuxOptions.type` not used to bypass confinement.
- [ ] Volume driver/CSI SELinux relabeling/mount support reviewed.
- [ ] Shared volumes and MCS conflicts addressed.
- [ ] Host system directories never mounted with Docker `:Z`/`:z` arbitrarily.
- [ ] Never used `chmod 777` to bypass SELinux AVC denials.
- [ ] Never disabled SELinux via `setenforce 0` to run an app.
- [ ] Inspected `ls -Z`/`ps -Z`/AVC evidence on the right node.
- [ ] Separated SELinux labeling issues from DAC/`fsGroup` and read-only mounts.
- [ ] Labeling/host policy changes have owners, approvals, and rollbacks.

### 36.5. CI/CD and Runtime Monitoring

- [ ] Image digests, runtime profile versions, and node support matrices linked.
- [ ] Pod Security/admission blocks `privileged` and `Unconfined` per policy.
- [ ] Security profile distribution integrated into rollout/cluster provisioning.
- [ ] `Localhost` profile hashes/loaded modes monitored for drift.
- [ ] Positive/negative tests run across all target architectures.
- [ ] Baseline runtime metrics captured before canaries.
- [ ] Exceptions have owners/TTLs, with no global bypasses.
- [ ] Signed images with unconfined seccomp/MAC rejected.
- [ ] Secrets access and network egress controlled independently.
- [ ] Native/runtime plugins governed separately for source/hash/permissions.
- [ ] `EPERM`/`EACCES`/`SIGSYS` triage runbooks prepared for denials.
- [ ] Rollback plans target reviewed profile versions.
- [ ] Inventory binds Pod UID/image digest/profile hash/node/UTC timestamp.
- [ ] Raw secret values never collected/logged in diagnostics.
- [ ] Incident response process established for policy bypass or tampering.

## 37. Common Misconceptions to Correct

| Misconception | Fact to remember |
|---|---|
| "Non-root containers don't need seccomp." | Non-root processes still invoke many syscalls on the shared kernel. |
| "Containers have namespaces, so kernels are isolated." | Linux containers share the host kernel. |
| "Seccomp can filter file paths starting with `/secrets`." | Seccomp-BPF is not a path ACL; use LSM/mounts/DAC. |
| "`SCMP_ACT_LOG` equals deny." | It logs while allowing the syscall to proceed. |
| "`SCMP_ACT_ERRNO` always emits an audit log." | Not guaranteed; returning errno alone may occur. |
| "`SCMP_ACT_KILL_PROCESS` is always better than `ERRNO`." | Availability/diagnostic risks; requires testing. |
| "Custom profiles with `defaultAction: ALLOW` are hardening." | Often overly permissive, weaker than `RuntimeDefault`. |
| "One JSON profile works on every architecture." | Syscall numbers/ABIs/kernels differ. |
| "Docker default seccomp always equals containerd." | Runtime defaults vary by version. |
| "`Seccomp: 2` proves profile V3 is active." | Only proves filter mode, not profile contents. |
| "Reading `/proc/self/status` inspects app PID 1." | `self` refers to the reading process, not necessarily the app. |
| "Omitting `seccompProfile` means Kubernetes uses `RuntimeDefault`." | Depends on kubelet `seccompDefault`/runtime policy. |
| "`Localhost` seccomp points to a file on my laptop." | Path resolves relative to node kubelet root, not the client. |
| "Kubernetes distributes all AppArmor profiles automatically." | Requires node provisioning/operator; loaded state isn't automatic. |
| "AppArmor `Localhost` takes a JSON path." | It takes the name of a loaded AppArmor profile. |
| "AppArmor is just extended `chmod`." | AppArmor is a kernel MAC profile governing files/exec/caps/network per rules. |
| "`complain` means deny and log." | Typically logs without enforcing like `enforce`. |
| "`docker-default` is a policy for the Docker daemon." | It applies to container processes, not the daemon itself. |
| "SELinux policies only care about pathnames." | SELinux relies on security labels/types/MCS. |
| "A `0777` file is definitely writable by the container." | SELinux/AppArmor/mount modes can deny access. |
| "SELinux allow means DAC automatically allows." | Both DAC and MAC must permit access. |
| "SELinux `Permissive` equals `Enforcing`." | Permissive typically logs without enforcing denials. |
| "Pod YAML with `seLinuxOptions` means every node enforces." | The node must actually enable SELinux. |
| "Every container uses `container_t` on every distro." | Context/type depends on host SELinux policy/runtime. |
| "Same type means MCS can be ignored." | MCS categories enforce additional isolation. |
| "Assigning `s0:c1,c2` to every Pod is safe." | Can break MCS isolation under shared conditions. |
| "Docker `:Z` only affects the container path." | It can relabel the real **host path**, posing major risks. |
| "Using `:Z` on `/home` is harmless." | Can break host services/file access. |
| "Fix AVCs by running `setenforce 0`." | Find label/policy/permission root cause instead. |
| "`audit2allow` output is always a safe least-privilege rule." | Can over-privilege; always review. |
| "No AVCs means no SELinux denials." | Logs may be missing, rate-limited, or collector-impaired. |
| "AppArmor and SELinux can always enforce simultaneously." | LSM stacking depends on kernel/distro. |
| "`privileged: true` plus seccomp `RuntimeDefault` still filters." | Kubernetes privileged containers run seccomp `Unconfined`. |
| "`allowPrivilegeEscalation: false` drops existing rights." | `no_new_privs` blocks certain escalation paths, not existing capabilities. |
| "`CAP_SYS_ADMIN` is a minor capability." | Extremely broad authority; avoid for standard apps. |
| "Read-only rootfs blocks all writes." | Writable mounts/volumes remain writable. |
| "Seccomp restricts network destinations." | It is not an IP/domain network policy. |
| "Rootless containers don't share the kernel." | They still share the host kernel with user namespace semantics. |
| "With seccomp, kernel patching is unnecessary." | BPF filters do not block all kernel CVEs. |
| "A signed Docker image proves Pod MAC is enforcing." | Image signatures and runtime policies are independent. |
| "A single healthcheck trace suffices for an allowlist." | Misses startup/error/feature/native paths. |
| "Placing a profile in a ConfigMap means the kernel loaded it." | No; requires a loader/provisioner and effective verification. |
| "One size fits all: Go API and JVM profiles are identical." | Syscall/runtime dependencies differ. |
| "Kubernetes scheduler knows which nodes have custom AppArmor profiles." | Not guaranteed; design placement/readiness explicitly. |
| "`EPERM` is definitely caused by seccomp." | DAC/capabilities/AppArmor/SELinux can also return it. |
| "`EACCES` is definitely caused by file modes." | MAC/mount/filesystem policies can also cause it. |
| "When an app fails, drop all profiles to `Unconfined`." | Triage in lab and roll back to a reviewed policy. |
| "No need to log policy profile versions." | Drift can occur without changing the image digest. |
| "A runtime denial is proof of malware." | Could be legitimate compatibility issue or attack; triage carefully. |
| "One positive test proves a deny rule works." | Both negative tests and effective state checks are required. |
| "Signing a custom profile guarantees it is applied." | Signatures protect artifact integrity, not kernel-loaded state. |

## 38. Review Questions and Guided Answers

1. **What is seccomp?** A Linux kernel mechanism restricting system calls a process can invoke.
2. **What is MAC?** Mandatory Access Control enforcing access policies independent of file owners' discretionary settings.
3. **Key difference between AppArmor and SELinux?** AppArmor profiles typically use paths/rules; SELinux uses security labels/types.
4. **What is DAC?** UID/GID/mode bits/ACL permissions.
5. **Do Linux containers have their own kernel?** No, they share the host kernel.
6. **What information does seccomp filter?** Syscall numbers, architecture, and certain numeric arguments.
7. **Can seccomp safely read pathname pointer contents?** Not via standard filter mechanics.
8. **How to block reading `/run/secrets/x`?** Avoid mounting + DAC + AppArmor/SELinux + secret policy.
9. **What does `SCMP_ACT_ALLOW` do?** Passes the syscall past the filter to remaining kernel checks.
10. **What does `SCMP_ACT_ERRNO` do?** Skips executing the syscall and returns a configured errno.
11. **Does `SCMP_ACT_LOG` block?** Not by itself.
12. **What is the risk of `SCMP_ACT_KILL_PROCESS`?** Hard-to-debug terminations/outages if rules are wrong.
13. **Is `SCMP_ACT_NOTIFY` automatically safe?** No; requires supervisor trust modeling and kernel/runtime compatibility.
14. **Is `defaultAction: SCMP_ACT_ALLOW` production-suitable?** Generally not as a hardening baseline.
15. **Does Docker's default seccomp profile use deny-by-default?** Per docs, default `ERRNO` with explicit allow rules.
16. **Is Docker's default immutable across versions?** No.
17. **Where does Kubernetes `RuntimeDefault` get its policy?** From the node's container runtime.
18. **What does `Unconfined` mean?** No seccomp restrictions applied under that type.
19. **Which machine hosts the `Localhost` seccomp profile path?** The node's kubelet root.
20. **Why do missing node profiles cause Pods to fail?** The runtime cannot locate/apply the requested profile.
21. **Does container-level seccomp take precedence over Pod-level?** Yes.
22. **Can init containers have their own profiles?** Yes.
23. **What is kubelet `seccompDefault` used for?** Defaulting workloads without explicit seccomp to `RuntimeDefault`.
24. **If kubelet defaulting is off, how might a Pod omitting a profile run?** `Unconfined` fallback per docs.
25. **Can `privileged` disable seccomp?** Kubernetes privileged containers run `Unconfined`.
26. **What does `allowPrivilegeEscalation: false` map to?** `no_new_privs` per semantics.
27. **Does `no_new_privs` drop existing capabilities?** No.
28. **Why drop `CAP_SYS_ADMIN`?** Reduces very broad kernel/mount/namespace privileges.
29. **What does `Seccomp:2` indicate?** Process is in filter mode, without identifying the exact profile.
30. **Is `/proc/self/status` always app PID 1?** Not necessarily; it reflects the process reading status.
31. **Does `strace` prove all possible syscalls?** No, only observed execution paths.
32. **AppArmor `enforce` vs. `complain`?** `enforce` blocks; `complain` primarily logs.
33. **Does Docker `docker-default` apply to the daemon?** No, it is a container profile.
34. **What does AppArmor `Localhost` require?** Node kernel support and the profile loaded under the exact name.
35. **What is the modern Kubernetes AppArmor field?** `securityContext.appArmorProfile`.
36. **Should legacy AppArmor annotations still be used by default?** Not on modern Kubernetes; use the API field when supported.
37. **How many parts does an SELinux context have?** User, role, type, level.
38. **What does `container_t` typically describe?** A container process domain in certain `container-selinux` policies.
39. **What does `container_file_t` typically describe?** A file object type for container data in supporting policies.
40. **What are MCS categories used for?** Adding label isolation between workloads.
41. **Should you copy the same MCS level across multiple Pods?** No if it breaks isolation; requires review.
42. **What can `getenforce` return?** `Enforcing`, `Permissive`, `Disabled`.
43. **What does `ls -Z` show?** File/directory SELinux labels.
44. **What does `ps -Z` show?** Process SELinux contexts.
45. **Which fields do SELinux AVCs usually log?** `scontext`, `tcontext`, `tclass`, operation.
46. **What do AppArmor denial logs usually contain?** `profile`, operation, name/path, requested/denied mask.
47. **How do Docker bind mount `:z` and `:Z` differ?** Shared vs. private relabel semantics.
48. **Should `:Z` be used on `/etc`/`/home`?** No, dangerous host relabeling.
49. **Does `readOnlyRootFilesystem` block writes to `emptyDir`?** No, volumes can remain writable.
50. **Is `EPERM` definitive proof of seccomp?** No, multiple layers can deny operations.
51. **Is `EACCES` definitive proof of SELinux?** No.
52. **Does Pod field `RuntimeDefault` prove an effective filter?** Not yet; verify process/runtime.
53. **Is an AppArmor profile file in a ConfigMap enough to enforce?** No, the node must load the kernel profile.
54. **Why can policy change even when the image digest doesn't?** Node profiles/LSM/configs can change independently.
55. **Should you run `audit2allow` and apply immediately?** No, investigate root cause and least privilege.
56. **If a profiler needs `bpf`, should the entire app run `Unconfined`?** Not by default; evaluate a narrow exception.
57. **Does a signed image replace seccomp/MAC?** No.
58. **When a privileged sidecar is injected, what should you do?** Triage/deny per policy and evaluate blast radius.
59. **Why test on both ARM64 and AMD64?** Syscall/ABI/native library and runtime differences.
60. **Core lesson takeaway?** **Seccomp limits kernel APIs and MAC limits resource access; verify both requested policies and kernel-enforced state.**

## 39. References and Conclusion

The references below must be checked against **the exact Kubernetes/kernel/container runtime versions deployed in production**. Never copy profile-loading or relabeling commands from this lesson into production; lab examples vary by host configuration.

### 39.1. Kubernetes

- [Kubernetes — Restrict a Container's Syscalls with seccomp](https://kubernetes.io/docs/tutorials/security/seccomp/) — `RuntimeDefault`, `Localhost`, kubelet defaulting, and labs.
- [Kubernetes — Seccomp and Kubernetes](https://kubernetes.io/docs/reference/node/seccomp/) — API semantics, precedence, and restrictions.
- [Kubernetes — Restrict a Container's Access to Resources with AppArmor](https://kubernetes.io/docs/tutorials/security/apparmor/) — loaded profiles, `appArmorProfile`, deny-write demo, and auditing.
- [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — seccomp, AppArmor, SELinux, capabilities, no-new-privileges, volume labeling.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Restricted/Baseline controls and versioning.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — enforce/audit/warn and namespace policies.
- [Kubernetes — Security Profiles Operator](https://github.com/kubernetes-sigs/security-profiles-operator) — managing/distributing security profiles per node capabilities.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — mount semantics and volume lifecycle.
- [Kubernetes — SELinux volume mount integration](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/#efficient-selinux-volume-relabeling) — mount/relabel support per version and CSI driver.

### 39.2. Docker and Linux Kernel

- [Docker — Seccomp security profiles](https://docs.docker.com/engine/security/seccomp/) — default profile, syscall blocking, and custom JSON.
- [Docker — AppArmor security profiles](https://docs.docker.com/engine/security/apparmor/) — `docker-default`, profile management, and logs.
- [Docker — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/) — `:z`/`:Z`, `:ro`, and host relabeling warnings.
- [Docker — Run security options](https://docs.docker.com/reference/cli/docker/container/run/) — `--security-opt`, `seccomp`, `apparmor`, and no-new-privileges.
- [Linux kernel — Seccomp BPF](https://www.kernel.org/doc/html/latest/userspace-api/seccomp_filter.html) — filter mechanics, action priority, and kernel behavior.
- [Linux manual — seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html) — seccomp filter/strict mode, syscalls/actions.
- [Linux manual — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html) — Linux capability model.
- [Linux manual — no_new_privs](https://docs.kernel.org/userspace-api/no_new_privs.html) — privilege escalation limits.
- [AppArmor Documentation](https://apparmor.net/) — profile language and administration.
- [AppArmor Kernel Documentation](https://docs.kernel.org/admin-guide/LSM/apparmor.html) — Linux LSM and policy.
- [SELinux Project](https://selinuxproject.org/) — type enforcement, policy components, and architecture.
- [Red Hat — Using SELinux](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/using_selinux/index) — process/file labels, AVC investigation, policy management.
- [containers/common](https://github.com/containers/common) — container configuration/seccomp defaults in the Podman ecosystem.
- [Open Container Initiative Runtime Specification](https://github.com/opencontainers/runtime-spec) — OCI process seccomp/LSM-related config boundaries.

### 39.3. NIST and Container Security Context

- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final) — threat model and defense in depth.
- [CISA — Container Security Resources](https://www.cisa.gov/resources-tools) — supplementary security practice references.
- [CNCF — Kubernetes Security](https://www.cncf.io/projects/kubernetes/) — ecosystem/container orchestration context (not a policy specification).

### 39.4. Final Mind Map

```mermaid
flowchart TD
    APP["Container process / compromised app"] --> HOST["Shared Linux kernel"]
    APP --> DAC["UID/GID + DAC"]
    APP --> CAPS["Drop caps + no-new-privileges"]
    APP --> SC["Seccomp: syscall number/args"]
    APP --> MAC["MAC: AppArmor profile or SELinux labels"]
    APP --> MOUNT["Namespaces, cgroups, mounts"]
    SC --> SYS["Reduce syscall attack surface"]
    MAC --> OBJ["Constrain files, process interactions, labels"]
    DAC --> OBJ
    CAPS --> SYS
    MOUNT --> OBJ
    SYS --> TEST["Positive + negative tests"]
    OBJ --> TEST
    TEST --> NODE["Node-specific kernel/runtime validation"]
    NODE --> GATE["CI/admission + profile distribution"]
    GATE --> MON["Runtime telemetry, drift detection, incident response"]
```

### 39.5. Five Key Principles

**One — Seccomp and MAC solve two different layers.** Seccomp filters syscalls/arguments at the kernel boundary; AppArmor/SELinux enforce MAC over resource access using profiles/paths or security labels/types. Never build pure path-based access control using seccomp.

**Two — `RuntimeDefault` is not a universal fixed rule file.** It depends on runtime version, kernel, architecture, and kubelet configuration. `Localhost` takes effect only if the corresponding profile exists and is properly applied by the loader/node runtime.

**Three — Policies must be verified on processes and nodes.** YAML `seccompProfile: RuntimeDefault` or `appArmorProfile: Localhost` expresses requested configuration; gather evidence of `Seccomp` mode, AppArmor enforced profiles/SELinux Enforcing contexts, filesystem labels, and negative tests to trust kernel enforcement.

**Four — Never disable MAC/seccomp to fix an app error without triage.** `EPERM`/`EACCES`/AVC/`DENIED` may be the policy blocking a dangerous action or a compatibility issue. Cross-check UID/GID, mounts, capabilities, filters, LSM logs, and workload behavior. If an exception is needed, enforce narrow scope, owner, TTL, and rollback.

**Five — Runtime layers do not replace supply-chain controls.** Signed images, SBOM/CVE/VEX, non-root, least-privilege secrets, Pod Security, registry RBAC, network egress policies, runtime monitoring, and incident response remain essential. Likewise, seccomp/SELinux/AppArmor do not mean a workload has zero vulnerable code.

**Conclusion:** **Securing Linux containers does not end at adding a `securityContext` field or uploading a policy file.** With seccomp, prove the syscall filter applies to **the exact process**. With AppArmor or SELinux, prove profiles/labels genuinely **enforce resource access on the exact node**. A sustainable strategy in DEVSECOPS_CONTAINER_SECURITY connects **threat model → least-privilege runtime configuration → validated profiles/labels → node distribution → positive/negative tests → admission → effective runtime verification → canary/monitoring → rollback/incident response**. That is how to substantially shrink post-exploitation impact without sacrificing stability or creating a false sense of security.
