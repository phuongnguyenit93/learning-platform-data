# PID Namespaces and Process Visibility

> **Module:** DEVSECOPS_CONTAINER_SECURITY — Container Security in DevSecOps.  
> **Chapter:** Process Isolation  
> **Topic:** PID namespaces and process visibility.
>
> **Guiding Question:** Can two processes carry the same PID `1` without being the same process? Why can the host see processes inside a container while the container by default cannot see processes on the host? When is that boundary widened, and how does it affect security?

## 1. Learning Objectives and Role in Container Security

Containers do not have their own kernel: processes inside a container are managed by the host's Linux kernel. One of the mechanisms that makes a container feel like an independent system is the **PID namespace** (process identifier namespace). It creates an isolated view of **PIDs** and the process tree.

After completing this lesson, learners will be able to:

1. Explain **PID**, **PPID**, the process tree, the role of PID `1`, and the relationship between container processes and the host kernel.
2. Describe how a PID namespace creates PID number mappings and restricts the scope of process visibility.
3. Distinguish visibility from **host → container**, **container → host**, **container → container**, and across nested namespaces.
4. Explain the role of `/proc`, `NSpid`, the `/proc/<pid>/ns/pid` symlink, and cases where the `ps` utility produces misleading output.
5. Compare PID modes in Docker and Kubernetes: **default**, namespace sharing, `--pid=host`, `hostPID`, and `shareProcessNamespace`.
6. Identify risks when expanding process visibility, accessing `/proc`, or permitting cross-process operations.
7. Complete safe hands-on labs to verify visibility boundaries, signal handling, and hardening decisions.

A PID namespace is **one layer of defense-in-depth**. It complements UID/GID, user namespaces, Linux capabilities, seccomp, AppArmor/SELinux, filesystem permissions, secrets, and Pod policies. A PID namespace does not scan images for vulnerabilities, verify SBOMs, protect registries, or independently prevent all forms of container escape; however, it is foundational for understanding how runtime configuration can alter the impact when an application is exploited.

## 2. Minimal Linux Fundamentals: Processes, PID, PPID, and the Process Tree

### 2.1. PID Identifies a Process Within a Namespace

A **process** is an entity managed by the kernel while a program is running. A process has key attributes:

- **PID (Process ID):** the identifier number within the PID namespace where the PID is observed.
- **PPID (Parent Process ID):** the PID of the parent process as viewed from within the corresponding namespace.
- **UID/GID and credentials:** determine many permissions for accessing files, processes, and system services.
- **File descriptors:** the files, pipes, and sockets that the process currently has open.
- **Environment and arguments:** information passed when the process is initialized, which can sometimes contain sensitive data.
- **Namespaces, cgroups, and security attributes:** determine resource views, consumption limits, and execution controls.

For example, on a Linux system, `ps -eo pid,ppid,user,comm` might return:

```text
    PID    PPID USER     COMMAND
      1       0 root     systemd
   2100       1 app      nginx
   2145    2100 app      worker
```

This is only **illustrative output**. PID numbers can change across runs, and the PID inside another namespace may differ from the PID displayed on the host.

### 2.2. Basic Observation Commands

On Linux, you can inspect:

```bash
id
ps -eo pid,ppid,user,stat,comm | head -n 15
cat /proc/self/status | grep -E '^(Name|Pid|PPid|Uid|Gid|NSpid):'
readlink /proc/self/ns/pid
```

Explanation:

- `ps` reads process state from the kernel, typically through the `/proc` filesystem.
- `/proc/self` always points to information about the process **currently performing the read operation**.
- `/proc/self/status` contains fields for process name, PID, PPID, UID/GID, and sometimes `NSpid`.
- `/proc/self/ns/pid` is a special link representing the PID namespace to which the process belongs. Two processes with the same namespace identifier here typically share the same PID namespace.

Note: tool names, process visibility, and certain `/proc` fields depend on the distribution, kernel, permissions, mount options, and actual environment.

### 2.3. A PID Is Not a Global Security Identity

A PID number can be **reused** after an old process terminates. Therefore, a PID alone should not be used as a stable identifier key for long-term monitoring, investigation, or correlation.

In container systems, an event should also be correlated with:

- **Timestamp** and the host/node where the event occurred.
- **Container ID**, Pod UID, and Kubernetes namespace.
- **Image digest**, workload identity, and the process UID/GID.
- **Start time**, cgroup, or runtime metadata, if provided by monitoring tools.

This is fundamental to avoid confusing a new process with an old process that had the same PID.

## 3. What Does a PID Namespace Actually Isolate?

### 3.1. One Process Can Have Multiple PIDs Depending on the Vantage Point

When a new PID namespace is created, the first process **spawned inside the new namespace** receives PID `1` in that namespace. At the same time, this process still has a PID in **ancestor PID namespaces** (typically the host).

Hypothetical example:

```text
HOST: PID namespace H
│
├── host process: PID 1850
├── container A init: PID 24010 (seen by host)
│   └── Container A sees that exact same process as PID 1
│
└── container B init: PID 24120 (seen by host)
    └── Container B sees that exact same process as PID 1
```

In this example, containers A and B both see a process with PID `1`. These are **two different processes** belonging to **two different PID namespaces**. A PID number is only meaningful when you know which namespace it belongs to.

The same processes can be represented from different vantage points:

| Actual process | PID from host | PID from container A | PID from container B |
|---|---:|---:|---:|
| Container A init | 24010 | 1 | Not visible via default PID namespace |
| Worker in A | 24040 | 2 | Not visible via default PID namespace |
| Container B init | 24120 | Not visible via default PID namespace | 1 |
| Host service | 1850 | Not visible via default PID namespace | Not visible via default PID namespace |

These numbers are **illustrative**, not fixed values or a guarantee that a container worker always receives PID `2`.

### 3.2. Parent–Child Relationship Between PID Namespaces

PID namespaces are **hierarchical**. When namespace P creates child namespace C:

- A process belonging to C has a PID in **C** and has PIDs in **ancestor namespaces** such as P.
- A process in P can see processes in C using P's PID view (if tooling, `/proc`, and permissions allow).
- A process in C **cannot use the scope of its default PID namespace to see processes belonging solely to P**.
- Two independent child namespaces of the same parent namespace normally cannot see each other's processes by internal PID numbers.
- A process does not arbitrarily change the PID namespace in which it was born; operations such as `clone()`, `unshare()`, or `setns()` apply to the namespace of **subsequently created child processes** according to kernel semantics.

```mermaid
flowchart TD
    H["Host PID namespace H"] --> A["Container A PID namespace"]
    H --> B["Container B PID namespace"]
    A --> A1["Nested PID namespace inside A"]
    H -. "Can observe lower processes by H's PIDs" .-> A1
    A -. "Can observe processes in child namespace" .-> A1
    A -. "Cannot see processes in sibling namespace solely by sharing host" .- B
```

**Key takeaway:** the visibility relationship is **asymmetric** between an ancestor namespace and a child namespace. Therefore, you cannot deduce that if a container cannot see the host, the host also cannot see the container.

### 3.3. A Namespace Restricts Process Identification, Not Automatically All Actions

PID namespaces affect operations such as listing processes, `kill(2)`, `wait(2)`, and certain system calls that take a PID. However, **seeing a PID does not mean being permitted to act on it**.

For example, to send a signal to another process, the kernel still evaluates UID/credentials, capabilities, and related policies. To use `ptrace` or read process data via certain `/proc` entries, additional permission checks, Yama mechanisms, LSMs, and system configurations also apply.

Therefore, we must distinguish:

1. **Visibility:** can the process see the identifier/information of the other process?
2. **Reachability:** is there an API/kernel interface allowing a call targeting that process?
3. **Authorization:** after the call is made, does the kernel permit reading, signaling, tracing, or modifying state?
4. **Impact:** if permitted, is the effect confined to the container, the node, or the broader system?

A container sharing the host's PID namespace can expand **visibility** into the host, but from that configuration alone you cannot conclude that the container is allowed to stop every process on the host.

## 4. Role of `/proc` in Process Visibility

### 4.1. `/proc` Is a Window for Observing Processes

`/proc` is a virtual filesystem provided by the kernel. Commonly used paths:

| Path | Function | Security significance |
|---|---|---|
| `/proc/self` | Information about the current process | Observes actual identity and state |
| `/proc/1` | Information about the process with PID 1 in the appropriate view | Identifies the init process of the current PID namespace |
| `/proc/<pid>/status` | Process name, PID/PPID, UID/GID, namespaces, capabilities... | Cross-checks permissions and mappings |
| `/proc/<pid>/cmdline` | Launch arguments of the process | Risks exposing sensitive arguments if read permissions allow |
| `/proc/<pid>/environ` | Process environment variables | May contain secrets; reading is subject to access checks |
| `/proc/<pid>/ns/pid` | PID namespace handle/symlink | Compares whether processes share the same PID namespace |
| `/proc/<pid>/fd` | Links to open file descriptors | May reveal open files/sockets and sensitive data depending on permissions |
| `/proc/<pid>/mountinfo` | Mount information from the process's perspective | Helps investigate sensitive mounts and distinguish mount namespaces |

**Not** every `/proc/<pid>` file is readable by default. Read permissions may depend on UID, process state, ptrace rules, LSMs, mount options (such as `hidepid`), and namespace mode.

### 4.2. Why Does `ps` Depend on How `/proc` Is Mounted?

Many tools like `ps` list processes by scanning `/proc/<pid>` entries. The contents of `/proc` depend on the **PID namespace associated with that procfs mount**. Therefore:

- A normal container has procfs mounted matching the container's PID namespace, so `ps` displays processes within the container's scope.
- If someone mounts the **host's procfs** into a container or uses a procfs mount from the wrong context, tools may display misleading information or increase visibility into host data, depending on permissions.
- When using `unshare` manually to study namespaces, creating only a PID namespace without **creating a child process and an appropriate procfs mount** can cause `ps` not to reflect the expected view.
- Therefore, **`ps` output must be interpreted together with the PID namespace and procfs mount configuration**.

This is also why the lab examples below use Docker/Kubernetes with standard namespace and `/proc` setups, avoiding manual system mount manipulation in an introductory session.

### 4.3. The `NSpid` Field: Seeing PID Mappings

On supported Linux kernels, `/proc/<pid>/status` may contain an `NSpid` field:

```text
Name:   sleep
Pid:    24010
PPid:   23880
NSpid:  24010   1
```

This is an **illustrative example when read from the host's procfs**. `24010` is the PID from the outer perspective; `1` is the PID in the child namespace. According to kernel documentation, `NSpid` entries are ordered from the namespace associated with the procfs mount down to the deeper nested namespaces to which the process belongs.

If you read `/proc/self/status` from procfs inside a container, this field may only show the internal PID. **Missing the host PID is not a kernel bug**: the output depends on the vantage point of the procfs mount.

### 4.4. Comparing Namespace Identifiers

Example inside a container:

```bash
readlink /proc/self/ns/pid
readlink /proc/1/ns/pid
```

This might return the same value in the form:

```text
pid:[4026532800]
pid:[4026532800]
```

Two identical values indicate that both processes are in the same PID namespace. The number in brackets **is not the process's PID** and is not guaranteed to remain constant across runs.

When comparing host and container, compare namespace handles under matching observation conditions; do not rely solely on PID numbers to conclude namespace sharing.

## 5. PID 1 Inside a Namespace: Operational Differences

### 5.1. Init of a PID Namespace

The first process in a new PID namespace acts as **PID 1 of that namespace**. The kernel treats this process specially, similar to the system's init process:

- PID 1 is responsible for adopting orphaned processes within the appropriate scope and **reaping** terminated child processes via `wait()`.
- Signal handling behavior for PID 1 differs from normal processes; signals whose default action terminates a process may not stop the namespace init as expected if it does not install an appropriate handler.
- When the init of a PID namespace terminates, the kernel terminates the remaining processes in that namespace. Thus, the init's lifecycle is tightly coupled to the container's lifecycle.

Not every container runs `systemd`. PID 1 may be the application itself, a shell wrapper, or a lightweight init such as `tini`.

### 5.2. Signals and Container Shutdown Flow

Normally, the engine sends a stop signal (typically `SIGTERM` by default) to the main process; if the container does not stop within the grace period, the engine may send `SIGKILL`. Graceful shutdown depends on how PID 1 handles signals and forwards them to child processes.

Example of a misconfigured application wrapper:

```dockerfile
# Illustrates the principle, not a complete Dockerfile.
CMD sh -c "my-app"
```

With a shell-wrapper configuration like this, the shell may become the main process and fail to forward signals as intended. Prefer exec form when appropriate:

```dockerfile
ENTRYPOINT ["my-app"]
```

If a startup script is required, use `exec` when handing off to the main process:

```bash
#!/bin/sh
set -eu
# Perform safe initialization steps if needed.
exec /app/my-app
```

When an application spawns multiple child processes, you can use a **lightweight init** and proper shutdown handling. In Docker, the `--init` option inserts a lightweight init to manage signals and reaping.

### 5.3. Zombie Processes and the Role of `wait()`

When a child process exits, the kernel must retain a small amount of information until the parent calls `wait()`/`waitpid()`. If the parent fails to reap it, the process can appear in a **zombie** state; it is no longer running, yet it still occupies an entry in the process table.

An application with many workers that fails to reap properly can accumulate zombies. If PID 1 in the container lacks proper child-reaping mechanisms, the issue becomes harder to manage.

**Security connection:** accumulation of processes/zombies or excessive process creation can exhaust PIDs and impact availability. `--pids-limit` (Docker), cgroup limits, and application policies help cap consumption, but **do not fix reaping bugs in code**.

### 5.4. When Should You Care About PID 1?

| Symptom | Hypothesis to check | Evidence |
|---|---|---|
| `docker stop` takes a long time | PID 1 does not handle or forward signals | Process tree, stop timeout, logs |
| Many processes in `Z` state | Parent/init is not reaping children | `ps`, child count, application code |
| Application does not shut down gracefully | Shell wrapper masks signals, broken handler | Dockerfile entrypoint/CMD, logs |
| Pod shutdown interrupts in-flight transactions | Missing proper shutdown/grace period | Pod lifecycle, terminationGracePeriodSeconds, app logs |
| Main process crash stops the whole container | PID 1/container lifecycle | Runtime state, exit code, Pod events |

Do not fix these issues by granting `--privileged` or `hostPID`: these are process lifecycle issues, not a lack of host privileges.

## 6. Docker: One PID Namespace per Container by Default

### 6.1. Default Mode and Observation Scope

With Docker Engine on Linux, a normally created container gets its **own PID namespace** (unless configured to share otherwise). When running `ps` inside:

- The main process in the container typically has PID `1` if no other init is injected.
- `docker exec` spawns an additional process **inside the container's namespace**, so the new process also appears in `ps`.
- Container A does not automatically see container B's processes just because both containers are on the same host.
- The Linux host manages both containers and can observe their processes with host tools, subject to permissions.

```mermaid
flowchart TD
    HOST["Host PID namespace<br/>Observes host processes and container processes"]
    HOST --> CA["Container A: namespace A<br/>PID 1: init A<br/>PID 2+: application A"]
    HOST --> CB["Container B: namespace B<br/>PID 1: init B<br/>PID 2+: application B"]
    CA -.-|"Does not see B's processes by default"| CB
```

**Scope to remember:** this isolates process identification, **not** full permissions across network, filesystem, kernel, and the Kubernetes API.

### 6.2. What Modes Does Docker `--pid` Have?

| Run option | PID namespace | Who sees whom? | Security implication |
|---|---|---|---|
| Default, without `--pid` | Dedicated PID namespace for the container | Primarily processes in that container and child namespaces | Baseline configuration for standard applications |
| `--pid=container:<name-or-ID>` | Shares the target container's PID namespace | Both containers can see processes in the shared namespace | Useful for debugging; expands observation surface and cross-process interaction potential |
| `--pid=host` | Uses the host's PID namespace on Linux | Can see host PIDs depending on `/proc` and permissions | Significantly widens visibility; usually inappropriate for business workloads |

Some runtimes/orchestrator modes may use different configuration names; verify the **exact version** and actual namespaces rather than inferring from flag names.

In particular, `--pid=container:...` **does not automatically** share the mount namespace, network namespace, or user namespace. Those namespaces and mounts must be evaluated separately.

### 6.3. What Does `docker inspect` Reflect?

```bash
docker ps
docker inspect <container-name-or-id> \
  --format 'PidMode={{.HostConfig.PidMode}} HostPid={{.State.Pid}}'
```

In the syntax above, replace `<container-name-or-id>` with the actual name or ID.

- `HostConfig.PidMode` shows the PID mode requested at launch.
- `State.Pid` is the PID of the main process from the engine's perspective on the Docker daemon's Linux host.
- Inside the container, `/proc/1` or `ps` reflects the container namespace's perspective.

**Docker Desktop/WSL2:** the PID in `State.Pid` typically belongs to the Linux host/VM where the Docker daemon runs, **not necessarily** a PID in Windows Task Manager or another WSL environment. Reading from the wrong host will cause PID comparisons to fail even though the container is running properly.

## 7. Kubernetes: PID Namespace at Container Level or Pod Level?

### 7.1. Common Default Behavior

In Kubernetes, containers in the same Pod **typically share a network namespace**, but **by default do not necessarily share a PID namespace**. Therefore, an application container and a sidecar in the same Pod can communicate over `localhost` without directly listing each other's processes.

This is a common point of confusion: **same Pod does not mean same PID namespace**.

### 7.2. `shareProcessNamespace: true`

When `shareProcessNamespace: true` is set in the Pod spec, containers in the Pod share a PID namespace. This can support observability or troubleshooting: an observer container can see the application's processes via `ps`/`/proc`, subject to access permissions.

Lab Pod example (not intended as production-ready):

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: pid-share-lab
  namespace: lab
  labels:
    app: pid-share-lab
spec:
  shareProcessNamespace: true
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
    - name: observer
      image: busybox:1.36
      command: ["sleep", "1800"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
```

With the shared configuration, processes from `api` and `observer` can appear in the same PID table. Unlike a Pod running two separate PID namespaces, a container's main process **is not necessarily PID 1**: PID 1 usually belongs to the Pod sandbox process depending on how the runtime implements it.

**Do not infer** that every process in the other container can have its memory read or receive signals: UID, capabilities, ptrace policy, and LSMs are still checked by the kernel.

### 7.3. `hostPID: true`

`hostPID: true` requests that the Pod use the host's PID namespace. Processes in the Pod can then observe more host processes depending on `/proc` configuration and permissions.

Example **solely for risk identification**, do not deploy in the lab:

```yaml
# Configuration snippet for review only, not a deployment recommendation.
spec:
  hostPID: true
  containers:
    - name: workload
      image: example.invalid/demo:review-only
```

**Security issue:** the application easily gains additional information about host processes and may interact with host processes if granted sufficient privileges. Secrets in arguments/environment or process metadata can become a concern, depending on permissions. A Pod using `hostPID` may also violate Restricted/Baseline-style admission policies if those policies disallow it.

At the same time, `hostPID: true` **does not automatically** mean the process runs as root or holds `CAP_SYS_PTRACE`. You must evaluate both the Pod `securityContext` and host policies.

### 7.4. Comparison Table of Three Kubernetes Configurations

| Configuration | Visibility | Legitimate use case | Risks / limitations |
|---|---|---|---|
| Default (`shareProcessNamespace` off, `hostPID` off) | Container processes are PID-isolated per standard runtime | Applications, APIs, workers, web services | Requires out-of-container tooling for Pod-wide investigation |
| `shareProcessNamespace: true` | Containers in the same Pod share process view | Monitoring sidecars, on-demand debugging | Increases cross-container metadata/process exposure; PID 1 handling changes |
| `hostPID: true` | Pod uses the host PID namespace | Certain justified administrative/node-monitoring agents | Expands host process visibility; requires strict policies and controls |

**Note:** `shareProcessNamespace` and `hostPID` target two different sharing models and should not be mixed together. Consult your Kubernetes version documentation and actual admission controls to determine supported combinations.

### 7.5. Related Pod Protection Controls

Not every Pod that needs process observability must use `hostPID`. Consider:

- Sidecars/agents observing via node telemetry, eBPF, or separately scoped authorized APIs.
- Ephemeral debug containers in permitted environments: properly scoped permissions and auditing, cleaned up after investigation.
- If `shareProcessNamespace` is used, separate UIDs appropriately, restrict capabilities, filesystem read/write access, and secrets.
- Enforce **Pod Security Standards**, admission policies, RBAC, and auditing on permissions to create/modify Pods with `hostPID`.
- Secure the runtime and image: trusted images, patched versions, and minimizing shells/debug tools in the runtime environment when unnecessary.

Node-based or eBPF observation techniques also carry **their own privileges**. They require equivalent threat modeling, not a "free pass" to bypass permissions.

## 8. How PID Namespaces Relate to Other Namespaces and Privileges

Linux isolation is a combination of multiple namespaces and supplementary controls. A container with its own PID namespace can still be affected by other configurations.

| Mechanism | Primary scope | Relation to process visibility |
|---|---|---|
| **PID namespace** | PIDs and process listing/identification | Container does not see host PIDs by default |
| **Mount namespace** | Mount tree / filesystem | How `/proc` is mounted affects which processes tools can see |
| **User namespace** | UID/GID mapping and privilege scope | Determines identity/privilege capabilities during process interaction |
| **Network namespace** | Interfaces, routes, network stack, sockets | Two containers sharing a PID namespace can still have different network namespaces |
| **IPC namespace** | Certain inter-process communication resources | Sharing IPC can increase interaction opportunities even across different PID namespaces |
| **Cgroups** | CPU, memory, PIDs, and resource accounting | Caps process counts, but does not determine who sees which PIDs |
| **Capabilities** | Special kernel privileges | `CAP_SYS_PTRACE` increases process-manipulation risk when appropriately granted |
| **Seccomp** | System call filtering | Restricts certain process-interaction mechanisms depending on profile |
| **AppArmor/SELinux/Yama** | Policy-based access/ptrace restrictions | Can block actions even when a process sees a PID |

### 8.1. PID Namespace vs. PIDs Cgroup: Easily Confused but Distinct

- **PID namespace:** answers *which processes are visible and what are their PIDs?*
- **PIDs cgroup controller:** answers *how many additional tasks/processes can this cgroup create?*

For example, Docker `--pids-limit 64` limits task creation for the workload, but **does not create** a separate PID namespace. Conversely, a container with its own PID namespace is not automatically capped at 64 processes.

### 8.2. PID Namespace and User Namespace

If a container runs with its own user namespace, UID 0 inside the container can map to an unprivileged UID on the host. That changes how permission checks apply to host-owned processes and files.

However:

- **Having a separate PID namespace does not mean having a separate user namespace.**
- **Running with `--user 10001` does not mean the Docker engine is in rootless mode.**
- **Sharing a PID namespace does not mean sharing all credentials or permissions.**

When observing unexpected behavior, inspect PID namespace, user namespace, effective UID/GID, capabilities, LSMs, and runtime configuration together.

## 9. Threat Modeling: Why Does Process Visibility Matter?

A normal web service does not need to know about host processes. If an attacker gains code execution inside that service, process visibility can provide **information that aids attack expansion**.

### 9.1. Scenario A — Compromised Application in a Private PID Namespace

**Context:** `checkout-api` has a vulnerability leading to code execution inside the container, running as UID 10001 with its own PID namespace.

**What the attacker can do depending on granted permissions:**

- Observe the container's own processes and child processes inside the namespace.
- Read files or process information permitted by the UID/permissions.
- Send network requests allowed by the workload's egress policy.
- Access mounted secrets/tokens provisioned to the application.

**What cannot be concluded:**

- Seeing all host processes.
- Having permission to control other processes on the host.
- Being able to "escape the container" merely by having a shell inside it.

**Controls:** patch application/image vulnerabilities; non-root; drop capabilities; seccomp; LSM; minimal mounts; scope secrets; network segmentation and runtime monitoring. A PID namespace helps reduce visibility scope, **not** protect the application against RCE.

### 9.2. Scenario B — Shared PID Namespace Between Sidecar and Application

**Context:** A Pod has `shareProcessNamespace: true` so a sidecar can monitor application health.

**Hypothetical risk path:**

1. The sidecar contains a vulnerable library or is misprovisioned with credentials.
2. An attacker gains control of the sidecar process.
3. The sidecar observes the application process in the same namespace.
4. Depending on UID/GID, ptrace rules, and filesystem access, the attacker might gather metadata or impact the application process.

**Accurate analysis:** step 3 does not automatically prove step 4. During assessment, check actual UIDs, `CAP_SYS_PTRACE`, `/proc`, LSM/Yama, and environment read permissions.

**Defenses:** trusted sidecars subject to the same image checks as the main app; restrict secrets and network egress; separate identities; enable PID sharing only when genuinely required for monitoring; control debug/exec permissions and monitor behavior.

### 9.3. Scenario C — Workload Using the Host's PID Namespace

**Context:** A workload is granted `hostPID: true` or `--pid=host`. If the workload is compromised, the attacker may obtain additional node process information.

**Potential, conditional impacts:**

- Enumerate a subset of host processes/arguments.
- Identify services, agents, or processes with sensitive characteristics.
- If process/ptrace permissions and policies allow, perform deeper interaction with host processes.
- Combine with mounts, capabilities, or other configurations to escalate impact.

**Do not conclude:** "`hostPID` grants host root" or "seeing a process means reading all its environment variables." Both claims go beyond the evidence.

**Defenses:** prohibit `hostPID` for business applications via policy; grant exceptions only to justified, approved agents; keep non-privileged users and minimal capabilities; avoid mounting host filesystems/sockets unnecessarily; monitor deployment spec changes.

### 9.4. Scenario D — Debug Container Accidentally Exposing Information

**Context:** An engineer attaches a diagnostic container to a production Pod to investigate an issue.

**Risk:** debug tools may include shells/process utilities and visibility into other processes, combined with elevated privileges or mounted credentials. Without restricting who can debug, legitimate operational actions can widen the attack surface.

**Controls:** role-based RBAC permissions; admission and auditing; trusted debug images; time-bound access; audit log collection; avoid defaulting to `hostPID`/privileged; clean up after troubleshooting.

### 9.5. Exposure Matrix

| Compromised configuration | Process data potentially observable | Boundaries still to overcome | Reference concern level |
|---|---|---|---|
| Private PID namespace + non-root + drop ALL | Container processes | UID, secret scope, mounts, network, kernel | Lower on the process visibility axis |
| Shared PID namespace within Pod | Same-Pod processes | UID/ptrace, LSM, volumes, service identity | Increased cross-container visibility |
| Host PID namespace + non-root | Many host processes depending on procfs/permissions | UID/ptrace, kernel permissions, and LSM | Higher on the host information disclosure axis |
| Host PID namespace + sensitive process privileges | Host processes and deeper interaction potential | Host policy, user namespace, runtime | Significant risk, requires separate assessment |
| Private PID namespace + privileged runtime socket | Host PIDs not shown in `ps` by default | Runtime API may permit actions beyond container scope | Can still be very high due to **another surface** |

The concern levels in this table are **qualitative**, not CVSS scores. Actual conditions and affected assets determine remediation priority.

## 10. Lab 1 — What Processes Do Two Independent Containers See?

### 10.1. Environment and Safety

Requirements: Docker Engine running on Linux, or Docker Desktop/WSL2 with a working Docker CLI. Run only on a lab machine; the containers below use the public BusyBox image, mount no hostPath/socket, do not grant `--privileged`, and only run `sleep`.

To avoid manual PID 1 handling causing slow stops, the example uses `--init` to provide a lightweight init for each container. The `--rm` flag removes the container after it stops.

### 10.2. Run Two Containers with Default PID Namespaces

```bash
docker run -d --rm --init \
  --name pid-lab-a \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  busybox:1.36 sleep 300

docker run -d --rm --init \
  --name pid-lab-b \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  busybox:1.36 sleep 300

docker exec pid-lab-a ps
docker exec pid-lab-b ps
```

**Expected observations:**

- Each container has its own init process, `sleep` process, and the `ps` process spawned by `docker exec`.
- Internal PIDs can start from `1` in both containers.
- `ps` running in A does not list processes belonging to B under standard observation with separate namespaces.

You can run:

```bash
docker inspect pid-lab-a \
  --format 'Name={{.Name}} PidMode={{.HostConfig.PidMode}} HostPid={{.State.Pid}}'
docker inspect pid-lab-b \
  --format 'Name={{.Name}} PidMode={{.HostConfig.PidMode}} HostPid={{.State.Pid}}'
```

An empty `PidMode` in default mode on some Docker versions is not an error. `HostPid` must be understood as the PID from the perspective of the **Docker daemon's Linux host**.

**Question:** If both containers have PID `1`, why is there no conflict? Use the phrase "PID namespace" in your answer.

## 11. Lab 2 — Intentionally Sharing a PID Namespace in Docker

### 11.1. Using a Short-Lived Observer Container

While `pid-lab-a` is still running, launch a container that only runs `ps` and exits:

```bash
docker run --rm \
  --pid=container:pid-lab-a \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  busybox:1.36 ps
```

**Expected observations:** the new `ps` process and the processes in `pid-lab-a` appear in the same PID space. The observer container's main process **does not become PID 1** because that namespace already has an init.

Compare this with:

```bash
docker run --rm \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  busybox:1.36 ps
```

In the second command, the `ps` container has its own namespace and the output will differ. Even while sharing the PID namespace in the first command, the observer container still keeps its own **mount namespace** and network namespace; it does not gain default access to the target container's filesystem or network.

### 11.2. Reading the Namespace Identifier

```bash
docker exec pid-lab-a readlink /proc/self/ns/pid

docker run --rm \
  --pid=container:pid-lab-a \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  busybox:1.36 readlink /proc/self/ns/pid
```

If both commands return the same identifier of the form `pid:[...]`, that is evidence both processes executed **in the same PID namespace** at the time of inspection.

**Analysis question:** If you can observe container A's processes, do you already have the ability to read its memory, send `SIGKILL`, or access its secrets? List the permission conditions you must check before concluding.

### 11.3. Cleanup

```bash
docker stop pid-lab-a pid-lab-b
```

Because `--rm` was used, Docker removes the containers once stopped. If they exited on their own after 300 seconds, `docker stop` may report that the names were not found; that is not a PID namespace failure.

## 12. Lab 3 — Comparing Container PIDs with Linux Host PIDs

This lab is only meaningful when you have a shell on the **same Linux host where the Docker daemon runs**. On Docker Desktop, a standard Windows or WSL2 shell may not be that host, so do not force a direct comparison with Windows Task Manager.

### 12.1. Getting the PID from the Docker Daemon's Perspective

```bash
docker run -d --rm --init --name pid-map-lab \
  --user 10001:10001 --cap-drop ALL \
  --security-opt no-new-privileges:true --read-only \
  busybox:1.36 sleep 300

docker exec pid-map-lab ps
docker inspect pid-map-lab --format '{{.State.Pid}}'
```

`.State.Pid` represents the container's main process by the engine's host PID. If you have permission to read `/proc` on that exact Linux host, you can continue:

```bash
host_pid=$(docker inspect pid-map-lab --format '{{.State.Pid}}')
grep -E '^(Name|Pid|PPid|NSpid):' "/proc/$host_pid/status"
readlink "/proc/$host_pid/ns/pid"
```

**Expected observations:** the init or main process has different PIDs on the host and inside the container. If supported by the kernel/procfs, `NSpid` can show multiple PIDs corresponding to the namespace layers.

**Note on results:** if the host kernel, container runtime, user mapping, `/proc` read permissions, or procfs mount setup differs, some fields may be missing or unreadable. Do not try to "fix" this by making host procfs world-readable or granting `--privileged`.

### 12.2. Finishing the Lab

```bash
docker stop pid-map-lab
```

**Question:** What explains a single process having both a host PID (e.g., `24120`) and a container PID (e.g., `1`)? Why might these two numbers change on a subsequent run?

## 13. Lab 4 — Observing PIDs in a Pod with Shared Process Namespace

### 13.1. Prerequisites

Requires a **lab** Kubernetes cluster and an existing `lab` namespace. If the namespace does not exist yet, learners may create it on an authorized cluster. Do not deploy these experimental manifests to production.

Save the `pid-share-lab` manifest from Section 7.2 into a YAML file in your lab workspace, then apply it:

```bash
kubectl apply -f pid-share-lab.yaml
kubectl get pod pid-share-lab -n lab -o wide
kubectl exec -n lab pid-share-lab -c observer -- ps
kubectl exec -n lab pid-share-lab -c api -- ps
```

In the same Pod with `shareProcessNamespace: true`, `ps` output from both containers will show processes in the same namespace, including the other container's processes, if tooling/runtime and permissions allow.

Inspect the admitted configuration:

```bash
kubectl get pod pid-share-lab -n lab \
  -o jsonpath='{.spec.shareProcessNamespace}'
kubectl get pod pid-share-lab -n lab -o yaml
```

### 13.2. Configuration-Level Comparison

Changing `shareProcessNamespace` from `true` to `false` requires **recreating the lab Pod**, because it is a Pod spec attribute set at creation time; do not assume a running Pod can be modified in place.

On a new Pod with separate namespaces per container:

- Container `api` does not see `observer`'s processes by default.
- Container `observer` does not see `api`'s processes by default.
- Both containers are still in the same Pod and **may share a network namespace**, so changing the PID namespace does not automatically isolate network traffic.

**Do not overlook:** Pod Security policies, non-root images, permissions, and CNI behavior may vary by cluster. If the manifest is not admitted, record the error message and adjust according to authorized lab policy; do not disable admission just to force the lab to run.

### 13.3. Cleanup

```bash
kubectl delete pod pid-share-lab -n lab
```

**Question:** Why might the `sleep` process of container `api` no longer be PID `1` when `shareProcessNamespace: true` is configured? Which process initializes that namespace?

## 14. Advanced Case: Manual Namespace Creation and `setns` Semantics

Advanced Linux learners may encounter `clone()`, `unshare()`, and `setns()` when studying container runtimes.

### 14.1. What Actually Happens When Creating a PID Namespace?

Allocating a namespace in the kernel differs from changing a directory or environment variable:

- With `clone()` using the `CLONE_NEWPID` flag, the child process can become the first process of the new PID namespace.
- With `unshare(CLONE_NEWPID)`, **the calling process does not change its own current PID namespace**; subsequent children it creates enter the new PID namespace.
- With `setns()` targeting a PID namespace, the effect applies to the **PID namespace for subsequently spawned children**; it does not change the PID of the currently running process itself.
- Appropriate privileges in the relevant user namespaces are required; on many systems, unprivileged user/PID namespace creation may be restricted by policy.

### 14.2. Why You Shouldn't Rely Only on `ps` After `unshare`

Creating a new PID namespace while still using a procfs mounted for the old namespace can yield confusing results. For observation tools to reflect the new namespace accurately, you need a child process and an appropriately mounted procfs.

Tools like `unshare --pid --fork --mount-proc` help illustrate the mechanism in authorized labs, though syntax, privileges, and user namespace policies vary by distribution. This introductory lesson **does not require** directly manipulating host privileges to create/mount namespaces; Docker and Kubernetes provide a safer observation environment using standard lab permissions.

### 14.3. Do Not Confuse Namespace Types

When a tool prints:

```text
pid:[4026532800]
mnt:[4026532750]
net:[4026532910]
user:[4026531837]
```

These are four **different types** of namespaces. Sharing a PID namespace while having different mount/network/user namespaces is completely normal. To determine how far two processes can observe and interact with each other, you must inspect the relevant namespaces together with permissions.

## 15. Hardening: Deciding Whether to Share a PID Namespace

A straightforward approach is to keep PID namespaces separate for standard applications and only expand them when there is a verified technical requirement.

### 15.1. Decision Matrix

| Need | Preferred choice | What to verify |
|---|---|---|
| Standalone web API | Default separate PID namespace | Image, non-root, seccomp, resource limits |
| Job worker | Default separate PID namespace | PID 1 reaping, signals, and shutdown |
| Sidecar needing to inspect app processes | Consider `shareProcessNamespace: true`, only in that Pod | `/proc` read permissions, UID, secrets, policy |
| Temporary debugging | Time-bound debug in lab or per runbook | RBAC, audit, image, user/capabilities, cleanup |
| Node-wide process monitoring | Dedicated, reviewed, isolated agent | Is `hostPID` truly needed? Runtime/LSM/admission? |
| Business app requesting `hostPID` | Treat as a design needing revision by default | Is there a narrower telemetry/API alternative? |

### 15.2. Complementary Controls

1. **Do not use `hostPID` or `--pid=host` by default.** Grant only with a clear, controlled justification.
2. **Run applications as non-root** where supported by the image, avoiding unnecessary privileges.
3. **Drop capabilities**, especially scrutinizing `CAP_SYS_PTRACE`; add individual capabilities only when truly needed.
4. **Set `allowPrivilegeEscalation: false` / `no-new-privileges`** when supported by the application.
5. **Apply seccomp/LSM**, and keep the kernel/runtime patched across their security lifecycle.
6. **Restrict mounts**; do not expose host procfs, Docker/runtime sockets, or sensitive host paths into business workloads.
7. **Do not place secrets on the command line**, because process arguments and metadata can be observed by appropriately privileged actors; use a secret manager and proper secret-delivery mechanisms.
8. **Limit process counts**, check for zombies, and configure proper startup/shutdown to reduce availability risks.
9. **Use admission policies/PSS** to audit `hostPID` configurations and exceptions.
10. **Monitor runtime behavior** and reconcile `ps` and `/proc` findings against the actual privilege design.

### 15.3. Boundary Between Runtime Policy and Supply Chain

A container with its own PID namespace can still run an image with CVEs, leak secrets via environment variables, or pull a tampered image from a registry. Therefore, protection in DEVSECOPS_CONTAINER_SECURITY must continue end-to-end:

**Clean build → scanning/SBOM → registry protection and artifact verification → least-privilege runtime policy → process/network monitoring → incident response on anomalies.**

PID namespaces directly govern **runtime isolation**, but must be verified alongside all remaining layers.

## 16. Observing, Detecting, and Investigating PID-Related Incidents

### 16.1. Signals Worth Monitoring

| Indicator | Hypothesis | Further verification needed |
|---|---|---|
| New Pod unexpectedly has `hostPID: true` | Unplanned runtime privilege change | Who created it, admission, commit/pipeline, owner |
| New container uses `--pid=host` | Potential expansion of process visibility | Docker daemon audit, API caller, debug justification |
| Unexpected process appears in Pod `ps` | Shared PID namespace or genuinely rogue process | `shareProcessNamespace`, procfs, process tree, and UID |
| Abnormal increase in processes/zombies | Bug, fork storm, or suspicious behavior | Cgroup pids, parent process, application logs |
| App process spawns unexpected shell/interpreter | Possible post-exploitation activity | Container ID, image digest, exec/audit, user |
| Process reads `/proc/<pid>/environ` of another process | Potential credential/process metadata access | UID/ptrace policy, syscall/file access audit |
| Permission denied when inspecting another process | LSM/Yama/UID may be enforcing protection | Kernel audit, policy, actual operational need |
| Process ID changes after restart | Pod/container recreated or PID reused | Pod UID, container ID, start time, node |

These are **signals to investigate**, not automatic proof of compromise. For instance, legitimate monitoring processes may also read `/proc`; baseline data and change records are essential.

### 16.2. Suggested Investigation Workflow

```mermaid
flowchart TD
    A["Abnormal process alert"] --> B["Identify node, Pod UID, container ID, timestamp"]
    B --> C["Inspect actual PID namespace and /proc mount"]
    C --> D["Read process tree, UID, capabilities, LSM, image digest"]
    D --> E{"Evidence of unauthorized access or action?"}
    E -->|"Unclear"| F["Collect additional app/runtime/audit logs and compare baseline"]
    E -->|"Yes / strongly suspected"| G["Isolate workload per runbook, preserve evidence"]
    G --> H["Assess host, credentials, and potentially affected workloads"]
    H --> I["Remediate, cleanly redeploy, verify policies and detections"]
```

**When host impact is suspected:** do not conclude safety simply because `ps` inside the container does not show host processes; an attacker may use other paths such as a runtime socket, host mount, credentials, or kernel bugs. Inspect the host/node following authorized incident response procedures.

### 16.3. Recording Accurate Evidence

A useful record should include:

```text
Time:             2026-xx-xxTxx:xx:xxZ
Node:             lab-node-01
Namespace / Pod:  lab / pid-share-lab
Pod UID:          <actual UID>
Container ID:     <actual ID>
Image digest:     <actual digest>
PID observed:     <PID from observed vantage point>
PID namespace:    pid:[<actual inode>]
Process UID/GID:  <values>
Runtime flags:    <pid mode, seccomp, capabilities, mounts>
Evidence source:  <kubectl, docker inspect, /proc, audit...>
Finding:          <observation>
Hypothesis:       <hypothesis, distinguished from observation>
```

The `<...>` placeholders are fields to fill in, not pre-filled values. Store evidence in an access-controlled location; avoid copying environments or command lines containing secrets into learning materials or public logging systems.

## 17. Common Misconceptions

| Misconception | Accurate interpretation |
|---|---|
| "Two containers both have PID 1, so it's the same process." | PIDs are **per-namespace** identifiers; two independent containers can have different PID 1 processes. |
| "The host cannot see container processes because the container isolates PIDs." | Ancestor namespaces like the host can still identify processes in child namespaces. |
| "A container seeing a host process means it has permission to kill it." | Visibility and permission are two independent questions. |
| "Same Pod means containers always see each other's processes." | They usually share network, whereas PIDs remain separate unless `shareProcessNamespace` is enabled. |
| "`--pid=container:X` also shares X's filesystem and network." | Sharing a PID namespace does not automatically share mount or network namespaces. |
| "`hostPID: true` automatically grants root privileges." | That setting expands PID visibility; UID/capabilities/LSM still govern permissions. |
| "`ps` always reflects the true namespace." | `ps` usually relies on `/proc`; a mis-mounted procfs context can mislead. |
| "Every process in a container is PID 1." | Only the namespace init is PID 1; child processes and `docker exec` receive other PIDs. |
| "Setting `--pids-limit` creates a PID namespace." | The PIDs cgroup caps resources; a PID namespace creates a PID view. |
| "Not seeing host processes means the host cannot be affected." | Mounts, runtime sockets, kernel vulnerabilities, and credentials are separate attack paths. |
| "An exited process leaves no trace." | Zombies can persist until reaped; logs/telemetry may also retain records. |
| "Stopping PID 1 only affects one process." | Inside a PID namespace, init termination ends the lifecycle of all other processes in that namespace. |

## 18. Self-Assessment Checklist

Check an item only if you **can explain it with an example and verify it with command output**.

- [ ] I can distinguish PID, PPID, and PID namespaces.
- [ ] I can explain why containers A and B can both see PID `1` without conflict.
- [ ] I can describe the downward visibility direction from ancestor namespaces to child namespaces.
- [ ] I know how `/proc` relates to `ps` output.
- [ ] I can explain `NSpid` and why its output varies depending on where it is read.
- [ ] I can compare default PID mode, `--pid=container:...`, and `--pid=host` in Docker.
- [ ] I know Kubernetes shares network within a Pod while PIDs may remain separate.
- [ ] I can distinguish `shareProcessNamespace` from `hostPID`.
- [ ] I can name at least two consequences of PID 1 regarding signals, reaping, and lifecycle.
- [ ] I can explain why seeing a process does not imply permission to signal, ptrace, or read secrets.
- [ ] I have practiced verifying a PID boundary without granting broad host privileges.
- [ ] I know when to restrict `hostPID`, capabilities, secrets, mounts, and audit process behavior.

### Review Questions with Short Answers

1. **How many PIDs can a process have?** It can have its own PID inside its namespace and corresponding PIDs in ancestor namespaces; the value depends on the vantage point.
2. **Why does the host see container processes while a container does not see host processes?** PID namespaces are hierarchical: ancestor namespaces look down into child namespaces; child namespaces cannot look upward at ancestor-only processes from their own PID space.
3. **Is `ps` always definitive proof of a PID namespace?** No. It depends on how procfs is mounted and permissions; cross-check `/proc/.../ns/pid`, runtime metadata, and host context.
4. **In Docker, what does `--pid=container:A` do?** It places the new container into A's PID namespace; it does not automatically share other namespaces.
5. **In Kubernetes, why might a sidecar not see the application's processes despite being in the same Pod?** Because by default each container can have its own PID namespace; `shareProcessNamespace: true` is required to share at the Pod level.
6. **How does PID 1 differ from a normal process?** It has special semantics for signals, child reaping, and process lifecycle within the PID namespace.
7. **Why must `hostPID` be controlled?** It widens visibility into host processes and can combine with other privileges to increase impact if a workload is exploited.
8. **Does `--pids-limit 64` prevent reading other processes?** No; it limits process/task resources via cgroups and does not control namespace visibility.
9. **Can a process in the same PID namespace read `/proc/<pid>/environ` of any other process?** Not by default; the kernel checks UID/credentials, ptrace conditions, LSMs, and mount options.
10. **Which lab demonstrates that two containers share a PID namespace?** Comparing `/proc/self/ns/pid` symlink identifiers and `ps` output when using `--pid=container:...` across two different processes.

## 19. References and Next Steps

The following authoritative resources describe kernel behavior and container configuration. When implementing, verify against your exact kernel/runtime/Kubernetes versions:

- Linux manual: [pid_namespaces(7)](https://man7.org/linux/man-pages/man7/pid_namespaces.7.html) — PID namespace hierarchy, PID 1, and PID mapping.
- Linux manual: [namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html) — namespace types and `/proc` interfaces.
- Linux manual: [proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html) — process details and `NSpid`.
- Linux manual: [signal(7)](https://man7.org/linux/man-pages/man7/signal.7.html) — signals and process handling.
- Docker: [docker container run reference](https://docs.docker.com/reference/cli/docker/container/run/) — PID namespace options and runtime configuration.
- Docker: [Docker Engine security](https://docs.docker.com/engine/security/) — isolation mechanisms and host protection.
- Kubernetes: [Share Process Namespace between Containers in a Pod](https://kubernetes.io/docs/tasks/configure-pod-container/share-process-namespace/) — configuration and effects of process sharing.
- Kubernetes: [Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — user/capability/seccomp settings in Pods.
- Kubernetes: [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — requirements for controlling host namespaces.
- Kubernetes: [Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/) — controlled observation and debugging techniques.

**Connection to upcoming topics:** PID namespaces answer **"which process sees which process?"** To determine **"what can a process do to another process or to the host?"**, we must combine user namespaces, UID/GID, capabilities, seccomp/LSM, mounts, and runtime policies. This forms the foundation for learning Linux privilege restrictions, Pod protection, runtime anomaly detection, and evidence-based container incident response in DEVSECOPS_CONTAINER_SECURITY.
