# System calls and the role of seccomp

## 1. Problem statement: containerized applications still use the host kernel

A process inside a Linux container may be isolated by namespaces, constrained in resources by cgroups, run as a non-root account, and use a vulnerability-scanned image. However, when the application needs to open a file, create a process, communicate over the network, or manage memory, it still invokes a **system call (syscall)** to request the Linux kernel to perform the work. The kernel is a component shared across containers on the same host.

If an attacker exploits a vulnerability in the application and gains code execution inside the container, they may attempt to invoke syscalls that normal business logic does not require. **seccomp** (secure computing) allows placing a filter at the syscall boundary to deny or specially handle unapproved calls. Seccomp is a key component of **kernel security policies** in the **DEVSECOPS_CONTAINER_SECURITY** module, connecting image and software supply-chain security with runtime workload protection.

For example, an API that only handles HTTP and writes logs typically does not need to perform filesystem mounts or manage kernel configuration. An appropriate seccomp policy can reduce the ability of a compromised process to use those kernel interfaces, even when the application contains bugs. Seccomp does **not** by itself fix application bugs, verify images, restrict networking, or replace Linux permission controls.

### Learning objectives

After this lesson, you will be able to:

1. Describe the path from a user-space library call to a syscall and the kernel.
2. Explain the seccomp mechanism, operating modes, BPF filters, and syscall handling actions.
3. Distinguish seccomp from Linux capabilities, namespaces, cgroups, AppArmor/SELinux, Pod Security, and network policies.
4. Read and evaluate seccomp configurations for Docker and Kubernetes.
5. Observe a process's seccomp status in a lab without disabling protection.
6. Investigate errors caused by denied syscalls, build workload-specific policies, and position seccomp within a defense-in-depth model.

## 2. What is a system call?

Applications running in **user space** normally cannot directly control privileged operating system resources. When needing functionality managed by the kernel, the application goes through the **system call interface**. The kernel verifies the request and applies the appropriate permission, resource, and security checks.

~~~mermaid
flowchart TD
    A["Application / library in user space"] --> B["Library function or syscall wrapper"]
    B --> C["CPU architecture: transition to kernel via syscall entry"]
    C --> S["seccomp filter (if applied)"]
    S -->|"Allow to proceed"| D["Other kernel checks:<br/>capabilities, DAC, LSM, namespaces, cgroups..."]
    S -->|"Deny / signal / notify"| E["Do not execute syscall along normal path"]
    D --> F["Kernel function / driver / resource"]
    F --> G["Return value or error to user space"]
~~~

This diagram is conceptual. The exact order of checks inside the kernel depends on the syscall, execution path, and security mechanisms. The key takeaway is that seccomp evaluates **calls into the kernel**, rather than directly analyzing the business intent of an HTTP request or application logic.

### 2.1. Examples of syscall groups

| Application need | Example syscalls on Linux | Risks to consider when designing policy |
|---|---|---|
| Reading/writing files and descriptors | `openat`, `read`, `write`, `close` | Must not indiscriminately block core syscalls the application needs |
| Memory allocation, page protection | `mmap`, `mprotect`, `brk` | Some code execution mechanisms or JITs require specific operations |
| Creating and managing processes | `clone`, `clone3`, `execve`, `wait4` | Does the application need to spawn child processes/threads? |
| Network communication | `socket`, `connect`, `accept4`, `sendmsg`, `recvmsg` | Blocking by mistake can prevent the API from handling requests |
| Observing/controlling processes | `ptrace`, `process_vm_readv` | Rarely needed by normal web services; poses risks of inspecting other processes |
| Mount and namespace operations | `mount`, `umount2`, `unshare`, `setns` | Increases the administration surface of the execution environment |
| Deep kernel interfaces | `bpf`, `perf_event_open`, `keyctl` | Workload-dependent; usually requires evaluation before allowing |

The names in this table are **examples**, not an exhaustive syscall list or a deployable profile. A program using the standard library may invoke many syscalls to support startup, allocation, signal handling, and threads that the developer never wrote directly.

### 2.2. Distinguishing APIs, library functions, and syscalls

Not every function you call in source code maps one-to-one to a syscall of the same name:

- `printf()` is a C library function; it may ultimately generate a `write` syscall to output data, depending on buffering and the environment.
- `open()` in many libraries may be implemented via `openat`.
- High-level language functions may generate numerous syscalls to load libraries, run the runtime, and work with networking, threads, or memory.
- Syscall names and numbers depend on **machine architecture**, ABI, and kernel version. `x86_64`, `arm64`, and compatible ABIs may have differences.

Therefore, a seccomp profile must be tested against the **actual image, architecture, runtime, and workload**, including startup, error-handling, and shutdown paths; do not infer the list merely from a few function calls in source code.

### 2.3. Syscalls differ from application access permissions

Suppose a process is allowed to call `openat` to read configuration. Seccomp alone **cannot fully distinguish** `/etc/app/config.yml` from another secret file by pathname alone: the path argument is a pointer to data in memory, and a typical seccomp filter does not dereference pointers to read path strings. Actual access permissions must be controlled through mounts, UID/GID, DAC, AppArmor/SELinux, secret provisioning policies, and related mechanisms.

Conversely, even if file permissions allow access, seccomp can deny the syscall itself that the process attempts to use. Protection layers complement one another.

## 3. What is seccomp and where does it operate?

**seccomp** is a Linux kernel feature for restricting the syscalls a process is allowed to execute. A filter can inspect the **syscall number**, **architecture**, and certain **argument values**, then return a handling action. Runtime tools such as Docker, containerd/runc, or CRI-O can install the filter when launching the container process.

### 3.1. Seccomp modes

Linux provides the following main modes:

| Mode | Value in `/proc/<pid>/status` | Meaning |
|---|---|---|
| Disabled | `Seccomp: 0` | The process is not in seccomp mode |
| Strict | `Seccomp: 1` | Allows a very narrow set of syscalls, typically `read`, `write`, `_exit`, and `sigreturn`; other syscalls may cause process termination |
| Filter | `Seccomp: 2` | Uses filters to decide actions based on syscall/arguments |

**Strict** mode is unsuitable for most general container applications because runtimes/libraries require many syscalls. Docker and Kubernetes typically rely on **filter mode** via the OCI runtime and configured policies.

In filter mode, a process can have **multiple filters** stacked on top of each other. Linux selects the outcome according to action precedence rules; installing an additional filter is not a way to "relax" an existing stricter filter. Some filter installation operations require the process to have `no_new_privs` or appropriate privileges within its user namespace. Exact conditions depend on the API, kernel, and privilege scope.

### 3.2. What data does a seccomp filter inspect?

The basic input to a filter consists of the fields of the kernel `seccomp_data` struct:

~~~c
struct seccomp_data {
    int nr;                      /* Syscall number */
    __u32 arch;                  /* Architecture/ABI */
    __u64 instruction_pointer;   /* Calling instruction address */
    __u64 args[6];               /* Syscall arguments */
};
~~~

This is an educational representation of the kernel interface. A filter can compare the syscall number or argument values such as flags. However, **it cannot arbitrarily read contents behind user-space pointers**. Checking the instruction pointer as a general security control is also unreliable if the process can control execution flow.

### 3.3. Is seccomp BPF the same as eBPF?

Traditional seccomp filters are written in **classic BPF (cBPF)** verified by the kernel, or generated via the **libseccomp** library. They should not be confused with **eBPF** programs commonly used for network, syscall, or runtime observability. A system can use eBPF to **detect** anomalous behavior and seccomp to **restrict** syscalls; both mechanisms can coexist, with different purposes and interfaces.

Typically, operators do not write BPF bytecode by hand. They use JSON profiles in the format supported by the OCI runtime or Kubernetes `seccompProfile` configuration.

## 4. What happens when a syscall matches a filter?

Not every profile answers "allow" or "block" in the same way. Linux has multiple actions; libseccomp and OCI runtimes represent them with corresponding names.

| Action | Typical effect | Use cases / notes |
|---|---|---|
| `SCMP_ACT_ALLOW` | Syscall proceeds along the normal kernel handling path | Does not mean the kernel will definitely accept it; other permission checks still apply |
| `SCMP_ACT_ERRNO` | Returns a configured error code, typically `EPERM` | Easy to use for predictable denials, but can break the application if the syscall is truly needed |
| `SCMP_ACT_KILL_PROCESS` | Terminates the entire process when a forbidden syscall occurs | Suitable for very strict policies; may affect availability |
| `SCMP_ACT_KILL_THREAD` | Terminates the offending thread | Dangerous behavior for multithreaded applications; handling depends on context |
| `SCMP_ACT_TRAP` | Sends `SIGSYS` to handle the violation | Useful for specialized observability/investigation tooling |
| `SCMP_ACT_LOG` | Logs under supported conditions and allows the syscall to continue | Not a blocking mechanism; logging capability depends on kernel/audit configuration |
| `SCMP_ACT_TRACE` | Allows a ptrace supervisor to intervene when configured | Should not be used by default to build a sandbox; interaction with tracer and kernel requires careful evaluation |
| `SCMP_ACT_NOTIFY` | Sends a request to a supervising process via user notification (when supported) | Advanced mechanism; requires a listener and ensuring proper permissions and race risk handling |

Action **precedence** is not simply the line order in a JSON file. When multiple filters apply, the kernel uses kernel-defined action precedence. When implementing or analyzing in detail, consult the `seccomp(2)` documentation and kernel version rather than inferring from rule ordering.

A syscall returning `EPERM` does not by itself prove it was blocked by seccomp: Linux capabilities, DAC, LSM, namespace permissions, or other mechanisms can produce the same error. Similarly, `SIGSYS` may relate to a seccomp trap, but must be corroborated with logs and configuration.

### 4.1. Why not just "kill" every unfamiliar syscall?

An application may try a newer syscall and fall back to an older mechanism if the kernel reports `ENOSYS` (not implemented). If the profile returns `EPERM` or kills the process, the fallback path may fail to trigger. For example, some runtime/library versions attempt `clone3` or newer syscalls before falling back to an older path.

Action design is therefore a trade-off between **restriction strength**, **compatibility**, **diagnosability**, and **failure impact**. Do not choose `KILL_PROCESS` for every case just because it sounds stricter.

### 4.2. User notification is not a magic delegation mechanism

Seccomp user notification allows a supervising process to receive certain syscall requests and decide how to handle them via a kernel protocol. This is an advanced feature used in certain sandbox or runtime designs. Careful consideration is needed:

- Who creates and holds the listener?
- How does the supervisor validate the request and target objects?
- Is there a **time-of-check/time-of-use** race when pointer arguments in memory are modified?
- What happens if the supervisor is slow, fails, or is compromised?

Do not assume user notification replaces file, network, and privilege controls; it requires a purpose-built trusted architecture.

## 5. What can seccomp protect against, and what can it not?

~~~mermaid
flowchart LR
    A["Compromised container process"] --> B["Attempts out-of-scope operation"]
    B --> C["Seccomp filter"]
    C -->|"Blocks syscall per policy"| D["Reduces paths to that kernel interface"]
    C -->|"Allows syscall"| E["Other permission/mechanism checks"]
    E --> F["Namespaces + capabilities + DAC + LSM"]
    E --> G["Cgroups + mount + network policy"]
    A --> H["Accesses data/app/API already permitted"]
    H --> I["Requires separate secrets, RBAC, auth, and monitoring"]
~~~

### 5.1. Primary security role

An appropriate seccomp policy reduces the **kernel attack surface** by blocking syscalls the workload does not need. For instance, if a service has no reason to perform certain namespace-creation, kernel-administration, tracing, or mount operations, blocking those interfaces can cut off certain paths to vulnerabilities or privilege abuse.

This matters because Linux containers typically share the host kernel. A kernel vulnerability can have impact beyond the container boundary if an attacker reaches an exploitable interface. Blocking unnecessary syscalls **reduces exposure**, though it does not prove the kernel is vulnerability-free and does not eliminate every path to the same functionality.

### 5.2. Limitations of seccomp

Seccomp **does not by itself**:

- Inspect source code, dependency vulnerabilities, image digests, SBOMs, or image signatures.
- Enforce user authorization inside the application or prevent SQL injection, SSRF, or deserialization bugs.
- Inspect filenames, DNS hostnames, URLs, or request payloads based on data pointed to by syscall pointers.
- Prevent outbound Internet connections if network syscalls remain allowed; firewalls/NetworkPolicy/egress controls are required.
- Limit CPU, RAM, process count, or disk space; that is the role of cgroups, quotas, and related mechanisms.
- By itself restrict Linux capabilities, service account tokens, Kubernetes RBAC, or `hostPath` mounts.
- Replace patching the kernel, container runtime, and node operating system.

### 5.3. Comparing protection layers

| Layer | Question answered | Example controls |
|---|---|---|
| **Seccomp** | Which syscalls can the process invoke? | Block `mount`, `ptrace`, or unneeded kernel operations per profile |
| **Linux capabilities** | Does the process have authority for privileged operations? | Drop `CAP_SYS_ADMIN`, `CAP_NET_ADMIN` |
| **Namespaces** | Which resource scope can the process see? | Separate PID/network/mount/user namespaces |
| **Cgroups** | How much CPU/RAM/PIDs/I/O does the process consume? | Requests/limits, `pids.max` |
| **AppArmor/SELinux** | Which objects/resources can the process access per policy? | Restrict filesystem, behavior, and LSM-controlled permissions |
| **Read-only root filesystem** | Can the process write to the root filesystem? | `readOnlyRootFilesystem: true` |
| **Kubernetes RBAC** | Which APIs can the workload identity call? | Service account with read-only access to required resources |
| **NetworkPolicy and edge** | Which destinations can the Pod reach, and how is traffic limited? | Default-deny egress, ingress policy, rate limiting |
| **Image admission** | Are deployed artifacts/configurations trustworthy? | Registry allowlist, signatures/provenance, Pod Security |

No single layer replaces all the others. When properly combined, bypassing one boundary does not automatically grant bypass over the remaining boundaries.

## 6. Seccomp's path from image to process

An OCI image contains files and metadata to run an application. **A seccomp policy is normally a runtime configuration**, not a set of syscalls baked into the image by a Dockerfile. Two containers running the same image can run with different seccomp profiles.

Typical flow:

1. Developers build the image, run tests, and scan vulnerabilities; CI records the digest, SBOM, and provenance/signature per policy.
2. Deployers select a Pod security context or reference an appropriate profile.
3. Kubernetes API/admission verifies the manifest and configured policies.
4. Kubelet instructs the container runtime to prepare the container via **CRI**.
5. The underlying OCI runtime (e.g., `runc`) applies the corresponding Linux settings, including the seccomp filter, when initializing the process per the chosen policy.
6. The kernel checks the process's syscalls after the filter takes effect.
7. When errors/alerts occur, operators correlate the image digest, container ID, profile, and syscall to investigate.

### 6.1. Relationship between OCI, Docker, and Kubernetes

- The **OCI runtime specification** describes Linux configuration that can include seccomp.
- **libseccomp** helps tools translate syscall/action declarations into kernel-compatible filters.
- **Docker Engine** provides a default seccomp profile and supports custom profiles via security options.
- **Kubernetes** allows declaring `seccompProfile` at the Pod/container level; kubelet and the runtime enforce it on the node.
- **Admission policies** can forbid workloads from using `Unconfined` and enforce Pod Security standards; this must be configured and enforced by the organization.

**A "secure" image does not guarantee the workload runs with seccomp.** Verification requires checking the PodSpec, runtime configuration, and actual process seccomp status.

## 7. Docker seccomp: defaults and exceptions

### 7.1. What is the default profile?

Docker Engine on Linux typically provides a relatively permissive **default seccomp profile** so normal applications function while restricting certain rare or risky syscalls. The exact scope of the profile depends on Engine/runtime/kernel versions and platform; do not memorize a "forever blocked" list as an immutable truth.

Common command:

~~~bash
# Docker Engine on Linux containers; run in a lab machine.
docker info --format '{{json .SecurityOptions}}'
~~~

The output shows daemon security capabilities/settings, not proof that every process already has a seccomp filter. Verification inside a running container is still required.

Docker can accept a custom profile:

~~~bash
docker run --security-opt seccomp=/duong-dan/profile.json IMAGE COMMAND
~~~

`/duong-dan/profile.json` is a path on the machine where the Docker CLI/daemon can load the profile according to the deployment setup. This example only illustrates syntax; a valid, reviewed, and environment-tested profile is required before use.

Docker also has `seccomp=unconfined`, which disables an important control layer. Do not use this mode as a "quick fix" for production workloads without root-cause analysis, scope limits, and exception approval.

### 7.2. Risks of replacing the default profile

A custom profile may **replace** the default profile rather than automatically merging a rule into the default. For example, if you set `defaultAction` to `SCMP_ACT_ALLOW` and block only one syscall, other syscalls that might have been blocked by the default profile become allowed under the new profile.

Consequently, an "allow-all except a few syscalls" policy should not be considered hardening equivalent to the default Docker profile. When customizing, start from an organizationally version-controlled base profile, review all diffs, and test thoroughly.

### 7.3. Example of a deny-by-default profile to read its structure

This is an **example for analyzing JSON format**, intentionally allowing very few syscalls; **do not use it directly to run a shell, Python, or normal applications**:

~~~json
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
~~~

Meaning: for the example architecture, return an error by default for any syscall not in the allowlist; the listed syscalls are allowed past seccomp. This illustrative profile **lacks many syscalls needed to load ELF binaries, allocate memory, open libraries, run a shell, and manage threads**, so it will easily fail immediately at program startup. It also does not fully address compatible ABIs and architectures.

Key structural elements to learn above:

- `defaultAction`: action applied to syscalls not matching a rule.
- `architectures`: architectures/ABIs defined by the profile.
- `syscalls[].names`: referenced syscalls.
- `syscalls[].action`: handling when a rule matches.
- `args` (when present): comparison conditions on certain argument values; not a deep reader of pointer contents.

In production, use profiles supported by the runtime and approved by the organization, with an update process when the kernel, glibc, application, or architecture changes.

## 8. Hands-on A: verifying seccomp without lowering protections

### 8.1. Preparation

The lab machine needs Docker Engine running **Linux containers**; `alpine:3.21` is used as an illustrative example, while production environments require evaluating image sources and pinning digests. This lab only reads process status and runs `sleep`, without invoking sensitive syscalls or attempting sandbox escapes.

### 8.2. Creating a container with additional protection layers

~~~bash
docker run -d --rm --name seccomp-lab \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges \
  --read-only \
  --network none \
  --pids-limit 64 \
  --memory 128m \
  --cpus 0.25 \
  alpine:3.21 sleep 300
~~~

To check the seccomp status of a process inside the container:

~~~bash
docker exec seccomp-lab sh -c \
  'grep -E "^(Seccomp|Seccomp_filters|NoNewPrivs):" /proc/self/status'
~~~

When the runtime applies a seccomp filter, the output may look like:

~~~text
Seccomp:        2
Seccomp_filters: 1
NoNewPrivs:     1
~~~

This is **illustrative output**. `Seccomp: 2` confirms filter mode for the inspected process itself. `Seccomp_filters` indicates the number of attached filters when the kernel exposes this field; it may differ depending on the runtime or be absent on older kernels. `NoNewPrivs: 1` indicates the process has the attribute preventing gaining additional privileges across exec. The filter count **does not by itself indicate policy quality**.

### 8.3. Comparing requested configuration and actual state

~~~bash
docker inspect seccomp-lab --format '{{json .HostConfig.SecurityOpt}}'
docker inspect seccomp-lab --format '{{json .HostConfig.CapDrop}}'
docker inspect seccomp-lab --format '{{json .HostConfig.Privileged}}'
docker exec seccomp-lab sh -c 'id; grep -E "^Cap(Eff|Bnd):" /proc/self/status'
~~~

`docker inspect` shows the configuration Docker received when creating the container. If `HostConfig.SecurityOpt` does not list a specific seccomp profile, that **does not automatically mean seccomp is disabled**, because the daemon may apply the default profile. Use the process's `/proc/self/status` to verify that a filter is active.

### 8.4. Lab cleanup

~~~bash
docker stop seccomp-lab
~~~

Because the container has `--rm`, Docker deletes it after stopping. If 300 seconds have elapsed and the container exited on its own, the stop command may report not found; no extra host files need to be created or modified to complete the exercise.

### 8.5. Observation exercises

1. Why do `CapEff: 0` and `Seccomp: 2` reflect **two different protection mechanisms**?
2. Can you conclude a profile is secure solely from `Seccomp_filters: 1`?
3. Does `--network none` make seccomp unnecessary?
4. If `docker inspect` shows no explicit seccomp profile field yet `Seccomp: 2` is present, how do you explain it?
5. If a runtime does not support seccomp, where do operations teams need to verify versions/kernel and rollout policies?

## 9. Kubernetes: choosing RuntimeDefault, Localhost, and Unconfined

Kubernetes declares seccomp using `securityContext.seccompProfile`. Key types:

| Type | Meaning | Recommendation |
|---|---|---|
| `RuntimeDefault` | Uses the container runtime's default profile on the node | Suitable starting baseline for most workloads |
| `Localhost` | Uses a local profile provisioned on the node at a relative path supported by kubelet/runtime | Used for workloads needing specialized profiles, with distribution/version management and testing |
| `Unconfined` | Applies no seccomp restriction via that configuration | Avoid for normal workloads; requires strict exception evaluation |

Kubernetes allows declaring profiles at the **Pod** or **container** level. When both are declared, the container-level seccomp configuration overrides the Pod-level setting for that container. For consistent deployment, admission policies should govern profile selection and exceptions.

### 9.1. Example Pod with RuntimeDefault

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: seccomp-demo
  namespace: seccomp-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: alpine:3.21
      command: ["/bin/sh", "-c"]
      args:
        - 'id; grep -E "^(Seccomp|Seccomp_filters|NoNewPrivs):" /proc/self/status; sleep 300'
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "25m"
          memory: "16Mi"
        limits:
          cpu: "200m"
          memory: "64Mi"
~~~

This manifest is a lab example; the Alpine image is used to read `/proc` and run a shell. In a production pipeline, replace it with a scanned and digest-approved image with appropriate source/SBOM/provenance. The Kubernetes namespace `seccomp-lab` must exist before creating the Pod.

Save the manifest above as `seccomp-demo.yaml` on your lab machine:

~~~bash
kubectl create namespace seccomp-lab
kubectl apply -f seccomp-demo.yaml
kubectl -n seccomp-lab wait --for=condition=Ready pod/seccomp-demo --timeout=90s
kubectl -n seccomp-lab logs seccomp-demo
kubectl -n seccomp-lab exec seccomp-demo -- sh -c \
  'grep -E "^(Seccomp|Seccomp_filters|NoNewPrivs):" /proc/self/status'
kubectl -n seccomp-lab describe pod seccomp-demo
~~~

Note: the `Seccomp` field is read inside the executed shell command. The expected value to observe is `2` when a filter applies; actual execution path and filter count depend on the kernel/runtime. The Pod may be rejected by the lab cluster's image policy or Pod Security; read Events/admission errors.

After finishing, only clean up the namespace if you just created it for this lab and are sure it holds no one else's data:

~~~bash
kubectl delete -f seccomp-demo.yaml
kubectl delete namespace seccomp-lab
~~~

### 9.2. Localhost profiles and operational requirements

Example configuration snippet when the organization has deployed the profile to all eligible nodes:

~~~yaml
securityContext:
  seccompProfile:
    type: Localhost
    localhostProfile: profiles/web-api.json
~~~

`localhostProfile` references a profile on the **node**, as a path relative to the seccomp profile root directory used by kubelet. It is **not** a path on the laptop running `kubectl` and is not automatically extracted from a container image. Therefore, you must:

- Manage profile contents in the platform team's source control, with review and versioning.
- Distribute the profile file to **every node** that may receive the Pod, with the correct path and permissions.
- Verify the runtime supports the declared syscalls/actions and supports the node architecture.
- Block rollouts if the profile is missing or incompatible.
- Track differences across node pools, kernel versions, and container runtimes.

For containers needing different profiles within the same Pod, declare them under `containers[].securityContext.seccompProfile`; do not equate a single container's scope with the entire Pod.

### 9.3. What if seccompProfile is omitted?

Do not assume default seccomp behavior will be identical across every Kubernetes cluster. Behavior when this field is omitted depends on kubelet configuration, runtime, and platform version. Depending on the cluster, kubelet's seccomp default, the runtime default, or no filter as desired may be used.

To require clear and auditable protection, **explicitly declare `RuntimeDefault`** per Pod/workload and configure mandatory admission policies. Then verify with runtime data rather than trusting the manifest alone.

### 9.4. Pod Security Standards

Kubernetes **Pod Security Standards** at the Restricted level require an appropriate seccomp profile (such as `RuntimeDefault` or `Localhost` on Linux under the respective policy versions), alongside controls for non-root, privilege escalation, and capabilities. Requirements depend on policy version and Pod OS.

Pod Security Admission only enforces `enforce`, `audit`, and `warn` levels when configured on the namespace via the appropriate mechanism. Simply running Kubernetes **does not automatically prove** every Pod complies with Restricted.

## 10. Designing seccomp profiles for real-world workloads

A good goal is not "block as many syscalls as possible regardless of consequences," but **block unnecessary interfaces with acceptable impact** and operational evidence.

### 10.1. Build process

1. **Define workload and assumptions:** image digest, application version, language/runtime, node architecture, container runtime, kernel, and Linux/Pod policies.
2. **Start from a trusted baseline:** an appropriate runtime default seccomp profile; check root/capabilities, mounts, egress, and dependencies.
3. **Observe legitimate behavior:** startup, common requests, error paths, shutdown signals, config reloads, threads/processes, side jobs, and health probes.
4. **Identify unnecessary interfaces:** e.g., mount operations, BPF/perf, tracing, or namespace creation for a web service that does not administer the kernel.
5. **Test the profile in staging:** run integration test suites and realistic load using the production image/architecture; analyze denied syscalls.
6. **Choose appropriate actions:** account for fallback behavior and observability; avoid unnecessarily killing processes on syscalls that libraries probe as optional features.
7. **Controlled rollout:** canary, error metrics, restart rate, latency, logs, and rollback capability.
8. **Maintenance:** update the profile when base image, libc version, language runtime, kernel, architecture, or deployment mechanism changes.

### 10.2. Considerations for allowlists vs. denylists

| Approach | Advantages | Limitations |
|---|---|---|
| **Allowlist** (deny by default) | Allowed syscall surface can be very small and explicit | Easily breaks applications on missing syscalls; hard to maintain for complex runtimes |
| **Denylist** (allow by default, block specific syscalls) | Low compatibility impact if designed properly | Easy to miss dangerous syscalls or leave alternative paths open |
| **Controlled runtime default profile** | Widely deployed, easy to start and update with the platform | Not tailored per application; contents vary by runtime/version |
| **Workload-specific profile** | Can further reduce surface area when thoroughly measured | Requires testing, version operations, and per-release monitoring |

An overly minimal allowlist increases the risk of **denial of service from misconfiguration** when the application fails to start or fails on a rare code path. Conversely, an overly broad denylist following "allow all except a few" can be weaker than the default profile. Choose based on the system, threat model, and verification capability.

### 10.3. Mitigating risk architecturally

Before opening up a blocked syscall, ask:

- Does the application actually need to perform that operation?
- Can the privileged part be moved to a dedicated least-privilege helper/agent?
- Can a platform service be used instead of direct kernel manipulation?
- Can a specific capability, narrow seccomp exception, or another permission-based control be granted while keeping the remaining layers?
- If policies must differ between workload groups, should they be separated into distinct Pods/node pools?

Do not add `privileged: true` or `seccompProfile: Unconfined` just to avoid investigating syscall errors.

## 11. Threat modeling: which paths does seccomp cut?

Consider an order-handling web application running from a CI-built image, released through a registry, and deployed in Kubernetes. An attacker exploits an application bug and gains the ability to execute actions inside the application process.

### 11.1. Assumed attack paths

| Scenario | Preconditions | Boundary attempted | How does seccomp help? | What else is needed? |
|---|---|---|---|---|
| Abusing kernel admin interfaces | Can invoke syscalls not needed for business logic | User space → kernel interface | Blocks certain administrative syscalls per profile | Drop capabilities, patch kernel/runtime, LSM |
| Attempting to inspect other processes | Process can invoke tracing syscalls | PID/process boundary | Can block `ptrace` or unneeded inspection interfaces | PID namespace, UID permissions, LSM |
| Modifying mounts/namespaces | Code can invoke related syscalls | Mount/user namespace, admin privileges | Blocks identified syscall paths | Capabilities, mount restrictions, no-new-privs |
| Reading provisioned app secrets | Has permission to read mounted files/ENV or volumes | Data granted to the workload | Usually **not** solved by generic seccomp | Secret scoping, encryption, RBAC, identity separation |
| Outbound connections to invalid targets | Application is allowed to create network sockets | Pod → Internet | Cannot distinguish URLs/hosts via standard syscall filtering | NetworkPolicy/egress gateway, DNS/firewall |
| Consuming CPU/RAM or generating high request volume | Has code/load consuming resources | Cgroup/node/edge | Does not replace resource limits | Cgroups, bounded HPA, timeouts/rate limits |

### 11.2. An attack can pivot paths

If one syscall is blocked, code may perform the task through another API or syscall **that is legitimate and already permitted**. For example, seccomp blocks syscalls unneeded for business logic, but does not independently control every operation performable via an already-open file descriptor, library, or remote service. Therefore, threat modeling must evaluate **goals and paths to goals**, not merely list syscall names.

### 11.3. Protect the supply chain simultaneously

A strong profile may not save a workload if a malicious image is granted access to business secrets or an overly broad service account. Likewise, a signed image with an SBOM can still invoke risky syscalls if the Pod runs `Unconfined`. Container security requires controlling the entire chain:

**source/build → scan/SBOM/provenance → registry → admission → Pod security context → runtime/kernel → monitoring and response**.

## 12. Investigating when an application reports "Operation not permitted"

A denied syscall error may surface at the application level as:

- Failure to start a process, thread, or worker.
- Failure to access a system feature despite running under the expected UID.
- Libraries reporting `EPERM`, `EACCES`, `ENOSYS`, or the program terminating with `SIGSYS` depending on action/policy.
- Repeated container restarts, Pod `CrashLoopBackOff`, or failing readiness.
- A feature failing only on rare requests after the system previously ran stably.

### 12.1. Isolation steps

1. **Verify the error:** gather the application message, exit code, current and previous logs, timestamp, image digest, and release revision.
2. **Check seccomp:** read `Seccomp`/`Seccomp_filters`, the Pod `seccompProfile`, and the active runtime policy.
3. **Identify syscall and errno:** if tools and policies allow, use tracing in lab/staging or telemetry from a runtime agent; do not elevate privileges in production.
4. **Cross-check other layers:** capabilities, `no_new_privs`, UID, file permissions, seccomp, AppArmor/SELinux, network, cgroups, mounts, and RBAC.
5. **Find recent changes:** base image, libc, runtime, kernel, profile, node architecture, or deployment method.
6. **Evaluate remediation:** adjust application/design, runtime version, or a **narrow, verified exception**; retest in staging.

### 12.2. Reference observation commands

~~~bash
# Inside a Linux environment or container when permitted:
grep -E '^(Seccomp|Seccomp_filters|NoNewPrivs):' /proc/self/status

# Kubernetes: replace placeholders with real names.
kubectl -n <namespace> describe pod <pod-name>
kubectl -n <namespace> logs <pod-name> -c <container-name>
kubectl -n <namespace> logs <pod-name> -c <container-name> --previous
kubectl -n <namespace> get pod <pod-name> -o yaml
~~~

For `SIGSYS` or seccomp denies, Linux audit logs may record `SECCOMP` events when configured; logging availability and detail depend on kernel, action, audit policy, and log access permissions. The **absence of an audit event** does not prove no syscall was denied by seccomp.

`strace` can be useful in development/staging when permitted, but tracing itself may be restricted by capabilities, seccomp, Yama, or LSM. Do not add `CAP_SYS_PTRACE` or enable privileged mode in production just to run `strace`.

### 12.3. Quick diagnosis table

| Symptom | Hypothesis | Next check |
|---|---|---|
| `Seccomp: 0` on a process requiring protection | Filter not applied or runtime policy differs from expected | Runtime/kubelet configuration, PodSpec, node kernel support |
| `Seccomp: 2`, application runs normally | Filter present at runtime | Profile quality must be evaluated separately; do not conclude from value 2 alone |
| `EPERM` after updating image | Syscall denied or missing permission from another mechanism | Syscall/errno, seccomp rule, CapEff, LSM, user namespace |
| `SIGSYS` when invoking new feature | Profile uses TRAP/KILL or equivalent mechanism | Logs, audit, profile action, image/runtime update |
| Runs on node A but fails on node B | Kernel/arch/runtime/profile differs | Node info, OCI runtime, architecture, Localhost profile distribution |
| Pod using `Localhost` fails to create | Profile file missing/invalid/incompatible on node | Kubelet events/logs, profile path on node, policy |
| Error occurs only during shutdown | Syscalls related to signals/process cleanup restricted | Shutdown path, previous logs, syscall trace in staging |
| `EPERM` with no audit record | May be non-logged seccomp or another permission error | Cross-check all permission layers, audit configuration |

## 13. Runtime monitoring and incident response

Seccomp is a **preventive / attack-surface-reduction control**. Detecting a compromised container requires combining logs, metrics, audit, and behavioral observability signals.

### 13.1. Valuable signals

| Source | Signal | Investigative value |
|---|---|---|
| Application logs | `EPERM`/`SIGSYS` errors, failing execution paths | Distinguish legitimate changes from unexpected behavior |
| Kubernetes Events | Admission deny, failed create, restarts, OOM | Identify the failure stage |
| Audit/kernel logs | Syscall/seccomp-related events when available | Correlate process, timestamp, and filter action |
| Runtime telemetry | Process exec, anomalous syscalls, mounts/egress | See behavior rather than configuration state alone |
| Cgroups/metrics | CPU, memory, PIDs, file descriptors, error rates | Assess impact and overload |
| CI/registry metadata | Commit, build ID, digest, SBOM, signature | Trace back to artifact and recent changes |

A "syscall denied" event is not automatically an attack: it could be an application probing kernel capabilities, a profile misconfiguration, or a new library. Conversely, the absence of deny events does not prove a process is safe; an attacker can use permitted syscalls.

### 13.2. Short runbook when syscall abuse is suspected

1. **Triage:** record timestamp, namespace, Pod UID, container ID, node, image digest, profile version, and service metrics.
2. **Verify:** compare syscall/command/process tree against the approved baseline; inspect deployment and configuration changes.
3. **Contain:** if signs of compromise exist, restrict egress, pause rollouts, and isolate the Pod/node per severity and organizational process; assess user impact.
4. **Preserve evidence:** save logs, events, audit records, runtime telemetry, container configuration, image reference, and timeline before deletion if circumstances permit.
5. **Remediate root cause:** patch vulnerabilities, correct profile/privileges, revoke credentials, and fix the image and release policy as needed.
6. **Recover:** rebuild from trusted sources, scan/generate SBOM/sign per policy, redeploy by approved digest, verify operations, and continue monitoring.
7. **Improve:** add tests for legitimate syscalls and update runbooks, admission policies, and the threat model post-incident.

Do not assume "adding a deny rule" is enough to declare a container clean if the application was compromised. Seccomp restricts certain future behaviors; it does not remove exfiltrated data or eradicate already-executed malware.

## 14. Practical scenarios for self-check

### Scenario 1 — Exploited API using only legitimate syscalls

The API only needs `read`, `write`, `openat`, and network communication; an attacker exploits a bug to read a secret mounted for that very API. Can seccomp prevent this?

**Hint:** You cannot rely on seccomp alone to distinguish a secret file from a legitimate file via a pathname pointer. You must restrict secret mounts, workload identity, read permissions, and application behavior, combined with observability.

### Scenario 2 — Blocking clone3 prevents a new runtime from starting

After updating the base image, the application reports errors creating threads/processes. A new syscall returns `EPERM`. What should you do before switching to `Unconfined`?

**Hint:** Identify the syscall/errno and current policy, check runtime fallback behavior, test the profile in staging, and evaluate whether the application truly needs that syscall. If an exception is needed, review security impact and apply it with narrow scope.

### Scenario 3 — Same image, different outcomes on two nodes

A Pod using a `Localhost` profile works on node A but fails creation on node B. Why?

**Hint:** The profile file may not be distributed to the right path, its contents may differ, or the kernel/runtime/architecture may be incompatible. Check kubelet logs/Events and the profile distribution mechanism.

### Scenario 4 — "Seccomp: 2 is enough"

A container shows `Seccomp: 2`, yet its policy allows every syscall. Has the container met hardening goals?

**Hint:** No. Value 2 only indicates filter mode, not profile contents. You must review actions/rules and other permission layers.

### Scenario 5 — EPERM from elsewhere

A container is denied a mount operation. Both seccomp and capability checks can block this path. How do you determine the root cause?

**Hint:** Read the seccomp policy and capability sets, mount/user namespaces, LSM, and kernel/audit logs; inspect in staging with appropriate observability data. Avoid disabling all controls in production just to find the cause.

### Scenario 6 — High CPU and seccomp protection

A container is abused for unauthorized CPU consumption while invoking only ordinary syscalls. Is seccomp the primary control to prevent CPU exhaustion?

**Hint:** No. CPU limits/cgroups, quotas, runtime monitoring, and addressing the source of compromise are the core controls. Seccomp does not replace resource limits.

### Scenario 7 — Image signatures and seccomp

The image is signed and an SBOM is generated, but the Pod runs `Unconfined`. Does the signature replace seccomp?

**Hint:** No. Signatures/provenance support artifact verification; seccomp restricts syscalls at runtime. Both supply chain and runtime policy must be protected.

## 15. Checklist for applying seccomp in DevSecOps

Before deploying or reviewing a workload, verify:

- [ ] Image is built from controlled sources, with scan results, SBOM, and tracked image digest.
- [ ] Registry enforces least-privilege push/pull permissions and required artifact verification policies.
- [ ] Workload declares `seccompProfile: RuntimeDefault` or a reviewed `Localhost` profile.
- [ ] Pod Security Admission/admission policies actively enforce profile selection and govern exceptions.
- [ ] `Unconfined` is not enabled in production just to bypass an undiagnosed error.
- [ ] Node runtimes/kernels across all nodes support the profile and target architecture/ABI.
- [ ] Testing covers startup, normal requests, error paths, shutdown, and background jobs.
- [ ] Non-root UID, dropped capabilities, no-new-privileges, seccomp, and AppArmor/SELinux are evaluated together.
- [ ] Cgroups, mounts, secrets, RBAC, and network policies are configured independently as needed.
- [ ] For `Localhost`, profiles are consistently distributed to nodes, versioned, and covered by a rollback procedure.
- [ ] `Seccomp` is verified on the running process; policy contents are also reviewed separately.
- [ ] Telemetry, audit, and investigation workflows exist for denied syscalls, correlating image digest/container ID.
- [ ] Syscall exceptions have a justification, scope, approver, review date, and re-verification tests.
- [ ] For incidents, runbooks cover isolation, evidence collection, root-cause remediation, and clean redeployment.

## 16. References

Authoritative technical sources for checking features and versions:

1. Linux man-pages — [seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html): modes, filters, actions, and application conditions.
2. Linux kernel documentation — [Seccomp BPF](https://www.kernel.org/doc/html/latest/userspace-api/seccomp_filter.html): filter model and seccomp limitations.
3. Linux man-pages — [seccomp_unotify(2)](https://man7.org/linux/man-pages/man2/seccomp_unotify.2.html): user notification mechanism and usage caveats.
4. Docker Docs — [Seccomp security profiles for Docker](https://docs.docker.com/engine/security/seccomp/): default profile and Docker configuration.
5. Kubernetes Docs — [Restrict a Container's Syscalls with seccomp](https://kubernetes.io/docs/tutorials/security/seccomp/): examples of `seccompProfile` in Pods.
6. Kubernetes Docs — [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): seccomp requirements and hardening layers.
7. OCI Runtime Specification — [Linux seccomp](https://github.com/opencontainers/runtime-spec/blob/main/config-linux.md#seccomp): OCI runtime configuration fields.

## 17. Key takeaways

**Syscalls are the boundary where containerized applications ask the Linux kernel to perform work. Seccomp is the mechanism that restricts syscalls at that boundary.** Seccomp filters can block or handle unnecessary syscalls, thereby reducing the kernel attack surface. However, `Seccomp: 2` only proves filter mode is active; protection quality depends on **profile contents, compatibility, and coordination with other security layers**.

For container workloads, start with an **explicitly applied runtime default profile**, combined with non-root execution, minimal capabilities, no-new-privileges, seccomp, LSM, cgroups limits, secret protection, and RBAC. Only use specialized profiles after measuring and testing per image/architecture; continue recording evidence across CI, registry, Kubernetes, and runtime to detect and respond if an application is exploited.
