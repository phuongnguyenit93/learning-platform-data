# Shared Kernel and the Boundaries of Isolation Mechanisms

> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Chapter:** Process Isolation  
> **Topic:** Shared kernel and the boundaries of isolation mechanisms
>
> **Central Question:** If two containers cannot see each other's processes, files, or network interfaces, why can a flaw in the kernel, runtime, or host configuration still affect both?

## 1. Learning Objectives

Standard Linux containers **share the kernel of the host operating system running the container engine**. The kernel creates the appearance of isolation through namespaces, cgroups, and access-control mechanisms. Yet that single kernel still handles system calls, process scheduling, memory, filesystems, the network stack, and devices for multiple containers on the same node.

This lesson shifts learners from **"each container is like a separate machine"** to a more accurate mental model: **containers are Linux processes placed inside conditional isolation boundaries**.

After completing this lesson, learners will be able to:

1. Distinguish the boundaries of a **container**, **node/host**, **kernel**, **virtual machine**, and **cluster**.
2. Explain why **an image does not carry its own Linux kernel** and why kernel vulnerabilities must be patched at the node level.
3. Analyze the roles and limits of **PID, mount, user, network, IPC, UTS, cgroup, and time namespaces** alongside **cgroups**.
4. Distinguish **resource hiding**, **access control**, **resource limits**, and **kernel separation**.
5. Identify risk paths from a compromised application to **host mounts, container runtime sockets, kernel privileges, kernel/runtime flaws, or the Kubernetes API**.
6. Build a mitigation strategy combining **non-root, user namespaces, capabilities, seccomp, Linux Security Modules (LSMs), mount permissions, rootless runtimes, host patching, and Kubernetes policies**.
7. Perform safe observation labs to verify specific isolation boundaries, reading evidence before drawing conclusions.
8. Articulate residual risk and scenarios warranting **VM isolation, sandbox runtimes, or dedicated nodes**.

This content aligns with the module-wide goal of DEVSECOPS_CONTAINER_SECURITY: end-to-end security across **build → image/registry/SBOM → deployment → runtime → monitoring → incident response**. This lesson focuses on **runtime and kernel boundaries**, while connecting controls across all remaining stages.

## 2. Fundamental Differences Among Processes, Containers, and Virtual Machines

### 2.1. What Is a Linux Container Actually?

A typical Linux container consists of:

- One or more **processes** scheduled by the kernel.
- Isolated resource views via **Linux namespaces**.
- Resource allocation rules via **cgroups**.
- A root filesystem built from **image layers**, a writable layer, and mounts.
- Privilege controls: **UID/GID, capabilities, seccomp, AppArmor/SELinux, `no-new-privileges`**.
- Network configuration, workload identities, secrets, and metadata supplied by the engine/orchestrator.

The container engine and OCI runtime (such as `containerd` and `runc` in many deployments) assemble these elements to launch the process. **The process still executes on the node's Linux kernel** in the traditional container model.

An image contains the application, libraries, configs, and userspace filesystem. A Dockerfile using `FROM ubuntu:...`, `FROM alpine:...`, or `FROM scratch` **does not create a new Linux kernel**. You can run different userspaces and still observe the same kernel version from `uname -r` if those containers run on the same Linux kernel.

### 2.2. Virtual Machines Isolate Differently

In a traditional virtual machine, a hypervisor virtualizes hardware for a guest OS. Each VM normally has its **own guest kernel**; a bug in the guest kernel does not automatically grant access to the host/hypervisor kernel. The boundary still depends on the hypervisor, virtual devices, and shared configurations.

```mermaid
flowchart LR
    subgraph C["Traditional containers on one Linux node"]
        direction TB
        A1["App A + libraries"]
        A2["App B + libraries"]
        ISO["Namespaces / cgroups / privileges"]
        K["Shared Linux kernel"]
        A1 --> ISO
        A2 --> ISO
        ISO --> K
    end
    subgraph V["Virtual machines on one host"]
        direction TB
        B1["VM 1 app"]
        B2["VM 2 app"]
        GK1["Guest kernel 1"]
        GK2["Guest kernel 2"]
        HV["Hypervisor"]
        B1 --> GK1 --> HV
        B2 --> GK2 --> HV
    end
```

| Characteristic | Traditional Linux container | Traditional virtual machine |
|---|---|---|
| Kernel handling application system calls | Linux kernel of the node/host running the container | Each VM's guest kernel |
| Primary mechanisms | Namespaces, cgroups, kernel privileges, runtime | Hypervisor, virtual hardware, guest kernel |
| Startup | Typically faster, lower overhead | Typically carries guest OS overhead |
| Blast radius if the app's kernel has a flaw | Can affect workloads on the same host kernel | Primarily inside the guest; requires a hypervisor bug/escape path to affect the host |
| Isolation level | Depends on configuration and shared kernel | Separate guest kernel boundary; still requires patching and controls |
| Remaining danger conditions | Host mounts, `privileged`, sockets, kernel/runtime bugs | Hypervisor bugs, guest agents, shared folders, device passthrough |

Do not conclude **"VMs are always secure"** or **"containers are insecure."** Actual protection depends on the threat model, configuration, patch versions, monitoring, and assets to protect.

### 2.3. Notes on Docker Desktop, WSL2, and Kubernetes

In Docker Desktop on Windows/macOS, Linux containers normally run inside a **Linux environment/VM managed by Docker Desktop**. Thus, the "host kernel" shared by containers is first and foremost the **Linux kernel inside that environment**, not the Windows/macOS kernel the user interacts with directly.

On Kubernetes Linux worker nodes, Pods using traditional runtimes on the **same node** share that node's Linux kernel. Pods scheduled onto **different nodes** do not inherently share the same kernel. Certain sandbox/VM-based runtimes introduce separate kernel/virtualization layers; when using them, verify the actual architecture.

**Self-check question:** What does it mean when two containers with different base images report the same `uname -r`? It supports the hypothesis that both use the engine host's kernel; it **does not mean** their images, filesystems, processes, or networks are identical.

## 3. Where Is the Kernel a Shared Boundary?

### 3.1. System Calls Cross the Userspace → Kernel Boundary

Programs do not directly manage processes or touch physical hardware. To open files, spawn processes, send packets, or change permissions, a program invokes kernel interfaces like `openat()`, `clone()`, `execve()`, `socket()`, `mount()`, or `ioctl()` families.

Illustrative flow:

```mermaid
sequenceDiagram
    participant App as Process in container
    participant Policy as Seccomp / privileges / LSM
    participant Kernel as Host Linux kernel
    participant Resource as Filesystem / network / process
    App->>Kernel: Invoke system call
    Kernel->>Policy: Evaluate applicable rules
    Policy-->>Kernel: Allow or deny
    alt Allowed
        Kernel->>Resource: Execute operation per namespace
        Resource-->>Kernel: Result
        Kernel-->>App: Return data / success code
    else Denied
        Kernel-->>App: Return error, e.g., EPERM/EACCES
    end
```

Simplified diagram: **the exact execution order of checks is not necessarily strictly sequential as drawn**, as multiple kernel hooks and code paths exist. The core concept is that system calls enter the **shared kernel**, while namespaces and policies govern what interactions succeed.

### 3.2. Why Does a Shared Kernel Create Distinct Risks?

- **Shared fault domain:** an exploitable bug in the shared kernel can potentially impact multiple workloads on the same node when exploitation conditions are met.
- **Shared resource pool:** CPU, RAM, kernel memory, and network/storage devices belong to one host; cgroups help bound usage yet cannot guarantee preventing every form of resource exhaustion.
- **Shared node configuration:** many kernel tunables, modules, LSM policies, and runtime versions are managed node-wide.
- **Concentrated privileges:** container/node management daemons and agents often run highly privileged; exposed sockets or overly broad settings can open paths to the host.
- **Concentrated blast radius:** if a node is genuinely compromised, secrets, processes, volumes, and other Pods on that node may require investigation despite having separate Pod namespaces.

A shared kernel **does not mean containers can read each other's data**. Most normal activity is separated by namespaces, permissions, and protection layers. Risk arises when one or more safeguards are bypassed, privileges are widened, or an implementation bug exists.

### 3.3. Container Boundary vs. Host Boundary

In architecture documents, specify *which boundary* you mean:

1. **Process boundary:** which processes can see other processes?
2. **Filesystem boundary:** which paths can a process mount, read, or write?
3. **Network boundary:** which interfaces, routes, ports, and connections are reachable?
4. **Privilege boundary:** which actions do UID/GID, capabilities, LSMs, and seccomp restrict?
5. **Resource boundary:** how much CPU/RAM/PIDs can a workload consume?
6. **Node boundary:** what can a kernel/daemon flaw affect on the same host?
7. **Control-plane boundary:** which Kubernetes resources can tokens, RBAC, and admission permit acting on?

A design might be strong on PID isolation yet weak on a **runtime socket**, or strong on filesystem restrictions yet weak on **API credentials/egress**. Never use the single word "isolated" to gloss over these distinctions.

## 4. Namespaces: Hiding or Scoping Resources

### 4.1. Namespaces Do Not Create a Separate Kernel

A namespace is a Linux mechanism giving process groups **different views of a resource category**. When a process in one namespace cannot see the name or ID of a resource in another namespace, that does not mean the kernel stopped managing that resource.

| Namespace | Primary resource/view | Example of what is visible | Security limitation |
|---|---|---|---|
| **PID** | PIDs and process tree | Container gets its own PID 1 | Does not isolate the kernel or automatically strip ptrace/host access |
| **Mount** | Mount tree and filesystem mounts | Container `/` differs from host `/` | Host bind mounts still expose host data if provisioned |
| **Network** | Interfaces, routes, network stack, ports | Own `lo` and interfaces | Host networking, shared interfaces, CNI/firewalls, and egress still matter |
| **User** | UID/GID mapping and capability scope | Internal UID 0 can map to unprivileged host user | Does not prevent all kernel/app bugs; must verify UID mapping |
| **IPC** | Many System V / POSIX IPC objects | Private queues or shared memory | Shared IPC configs open further interaction |
| **UTS** | System hostname / domain name | Container hostname differs from host | Only isolates identifier namespace, not processes or files |
| **Cgroup** | View of cgroup hierarchy | Process sees an appropriate cgroup branch | Does not create resource limits; controllers/configs govern limits |
| **Time** | Offsets for certain kernel clocks | Can have `CLOCK_MONOTONIC`/`CLOCK_BOOTTIME` offsets | Does not create a new physical clock or isolate wall clock |

Not every runtime, kernel, or environment configures all eight namespaces above. In particular, **time namespaces** and certain uses of user/cgroup namespaces depend on platform versions and configurations.

### 4.2. Example: Two Containers Using Private PID Namespaces

On a standard Linux engine:

```text
Host PID namespace H
  ├── PID 4210: container-A init
  │     └── inside A: PID 1
  └── PID 5078: container-B init
        └── inside B: PID 1
```

The host can see processes in child namespaces using PIDs in H; container A by default does not see container B's processes within A's private PID namespace. Both processes can simultaneously hold PID `1` in **two separate namespaces**.

Crucially, **PID namespaces isolate process identification**, while reading `/proc` or sending signals remains subject to UID, capability, and LSM checks. If a Pod sets `hostPID: true`, visibility widens, yet **it does not automatically grant host root**.

### 4.3. Mount Namespaces and the Root Directory

A container's root filesystem typically comes from image layers plus a writable layer or volumes. `/etc` inside the container and `/etc` on the host can be completely different thanks to the mount namespace.

However:

- Docker `--mount type=bind,...` and Kubernetes `hostPath` can attach host paths into the container.
- Mounting **read-write** allows modifying host data if the process holds corresponding permissions.
- `readOnlyRootFilesystem` makes only the container root filesystem non-writable; **it does not automatically make all mounted volumes read-only**.
- `/proc` and `/sys` are virtual filesystems exposing kernel interfaces; what they show and allow depends on mounts, namespaces, user/permissions, and policies.

**Accurate conclusion:** mount namespaces obscure parts of the filesystem tree; they do not block host paths that an operator explicitly provisions to the workload.

### 4.4. Network Namespace Does Not Mean "No Network"

A container with its own network namespace normally has separate interfaces, routes, and ports. Docker bridges, CNI, NAT, routes, firewalls, and services can still connect that network namespace to the host or external systems.

- `EXPOSE` in a Dockerfile is metadata; it **does not publish ports**.
- `docker run -p 127.0.0.1:8080:80` publishes the port on host loopback, commonly used for local testing.
- `docker run -p 8080:80` typically binds more broadly and requires examining firewalls, IPv4/IPv6, and engine/network mode.
- Docker `--network host` or Kubernetes `hostNetwork: true` opens the network namespace boundary, though it does not grant host filesystem rights.
- Not publishing ports **does not guarantee blocking egress** or internal container/Pod network traffic.

Therefore, securing container networking requires ingress/egress policies, service authentication, TLS, and live connectivity testing; PID/mount namespaces do not substitute for those controls.

### 4.5. Namespaces Can Be Intentionally Shared

Several valid use cases permit sharing certain namespaces:

| Scenario | Common setting | Meaning |
|---|---|---|
| Sidecar needing to observe app processes | Kubernetes `shareProcessNamespace: true` | Containers in the Pod share a PID namespace |
| Node monitoring agent | `hostPID` or appropriate host process read rights | Expands host visibility |
| Network agent | `hostNetwork` and scoped capabilities | Uses host network namespace |
| Build/CI tools | Certain special mounts/capabilities | Requires reviewing host impact |
| Certain system daemons | Shared IPC or devices | Opens interactions beyond a private process |

The existence of exceptions does not mean every application should use them. Each namespace share needs **business justification, least privilege, policy, monitoring, and verification points**.

## 5. Cgroups: Distributing and Limiting Resources on a Shared Kernel

### 5.1. Cgroups Solve a Different Problem Than Namespaces

**Control groups (cgroups)** govern resource consumption for groups of processes. For instance, cgroup v2 controllers can manage:

- `cpu`: CPU time and sharing weights.
- `memory`: memory limits and pressure thresholds.
- `pids`: number of tasks/processes created within the group.
- `io`: storage device I/O where supported by the kernel.
- Additional controllers per host configuration and delegation.

Docker example:

```bash
docker run --rm \
  --memory 128m \
  --cpus 0.5 \
  --pids-limit 64 \
  busybox:1.36 sh -c 'id; echo "resource limits configured"'
```

This requests limits from Docker Engine. Enforcement depends on the kernel, cgroup version, runtime, and enabled controllers; verify actual state when studying.

### 5.2. Limitations of Cgroups

- Cgroups **do not establish an access-permission security boundary** like user namespaces or LSMs.
- Memory limits do not guarantee total immunity from host-level DoS; shared kernel resources, I/O, or contention can still occur.
- `--pids-limit` stops certain process-creation floods, yet does not prove an app is trustworthy.
- Kubernetes requests/limits must be paired with quotas, scheduling, monitoring, and operational policies.
- A workload triggering heavy kernel operations can affect the host via contention patterns a single resource cap does not cover.

**Distinction:** "the container is configured for at most 128 MiB memory" is a resource-bounding goal; it **does not prove** the container cannot read secrets or escalate privileges.

## 6. Linux Privileges: Restricting What a Process Is Allowed to Do

### 6.1. UID/GID and File Permissions

Running an app as UID 10001 instead of UID 0 reduces default file and process privileges. Yet "non-root" does not mean it:

- cannot read secrets provisioned to user 10001;
- cannot call APIs using high-privilege tokens;
- cannot open outbound connections;
- cannot exploit a writable host mount;
- cannot be affected by a kernel or runtime vulnerability.

Actual permissions depend on **effective UID/GID**, file permissions, ACLs, capabilities, user namespaces, and policies.

### 6.2. Capabilities: Root Privileges Split into Discrete Groups

Linux capabilities divide traditional root privileges into smaller units.

| Example capability | Related ability | Risk to evaluate |
|---|---|---|
| `CAP_NET_ADMIN` | Administer various network settings within scoped namespace | Can alter permitted networks/interfaces/routes |
| `CAP_SYS_PTRACE` | Expands process inspection/tracing where conditions allow | Exposes contents or interferes with processes |
| `CAP_SYS_ADMIN` | Very broad privilege group in Linux | Large kernel surface; generally avoided for business apps |
| `CAP_SYS_MODULE` | Loading/unloading kernel modules under applicable conditions | Sensitive host-level power if available |
| `CAP_DAC_OVERRIDE` | Can bypass certain filesystem DAC checks | Weakens permission-bit enforcement |

**Note:** a capability name alone does not determine full impact. The kernel also checks user namespaces, where the capability holds, syscall conditions, seccomp, and LSMs.

Sound principles for applications:

- Start with **`capabilities.drop: ["ALL"]`**; add back only proven necessities.
- Never use `--privileged` to resolve permission errors.
- Test functionality with dropped capabilities; specialized apps or agents have differing needs.
- Verify **effective capabilities** in `/proc/self/status`, not solely manifests.

### 6.3. `no_new_privs` and Seccomp

**`no_new_privs`** is a process flag blocking certain ways of gaining additional privileges across `execve`, such as setuid binaries or file capabilities. In Docker, use `--security-opt no-new-privileges:true`; in Kubernetes, set `allowPrivilegeEscalation: false` for Linux processes where applicable.

It **does not revoke** privileges the process already holds and does not block all consequences of application bugs.

**Seccomp** filters system calls before execution per policy, usually configured via profiles. In Kubernetes, declare:

```yaml
securityContext:
  seccompProfile:
    type: RuntimeDefault
```

`RuntimeDefault` applies the container runtime's default seccomp profile; exact syscalls vary by runtime and version. Seccomp narrows the syscall surface; it **does not replace** kernel patching or fixing application logic flaws.

### 6.4. AppArmor, SELinux, and LSM Mechanisms

Linux Security Modules enforce mandatory access control policies:

- **AppArmor:** applies profiles restricting how processes access files and perform certain actions.
- **SELinux:** governs interactions via labels and policies, particularly valuable for workload separation.
- **Supplementary mechanisms**, such as Yama, alter process-tracing conditions.

Real protection depends on distribution/kernel, loaded profiles, labels, and runtime enforcement. A policy written in documentation but unenforced on the host **must not be counted as an active defense**.

## 7. User Namespaces and Rootless: Reducing the Weight of UID 0

### 7.1. Container Root Can Differ from Host Root

A process can hold UID 0 **inside a user namespace** while the kernel maps that UID to an unprivileged UID on the host. This lowers the impact of certain operations against host resources.

Logical example:

```text
Container user namespace        Host UID
UID 0 (root inside)      --->   UID 100000 (unprivileged)
UID 1                    --->   UID 100001
...
```

This is a **hypothetical mapping example**; not every container uses those numbers. Inspect a process's mapping with:

```bash
cat /proc/self/uid_map
cat /proc/self/gid_map
id
```

Without an active user namespace, UID 0 inside a traditional container corresponds numerically to UID 0 on the host, even when constrained by namespaces, capabilities, mounts, and policies. Therefore, **verify actual mappings** before assessing privileges.

### 7.2. Distinguishing Three Layers Often Called "Not Running as Root"

| Approach | Primary change | What remains unsolved |
|---|---|---|
| `USER app` / `--user 10001` | Process UID/GID inside the container | Does not ensure a rootless Docker daemon or remapped user namespace |
| User namespace / `userns-remap` | Maps container user identities to different host identities | Does not fix app, image, or API credential flaws |
| Rootless container engine | Daemon and container environment run as an unprivileged user in rootless mode | Still shares the Linux kernel and faces runtime, kernel, and user/network constraints |

Mechanisms can be combined depending on platform. Never market a single flag as **complete isolation** from the host.

### 7.3. What User Namespaces Cannot Solve Alone

- The Linux kernel remains shared; certain bugs may involve syscalls reachable from within a user namespace.
- Mounted data or credentials handed to the app can still be abused within granted permissions.
- Network egress or Kubernetes API/cloud IAM permissions can let an attacker pivot off the Pod without needing host UID 0.
- Some workloads require devices/kernel features incompatible with rootless mode; assess compatibility and compensating layers.

## 8. Paths That Can Cross or Weaken Container Boundaries

An attack requires an **initial foothold** and a **specific privilege-expansion path**. The scenarios below support defensive design, not exploitation instructions.

### 8.1. Scenario A — App RCE Combined with a Sensitive Mount

**Assumption:** a containerized web service has a remote code execution (RCE) flaw. The process can read or write a host path bind-mounted into the container.

Chain of conditions:

1. The vulnerable endpoint is reachable from the attacker's position.
2. The bug permits executing actions with the app process's privileges.
3. The host mount exists and the process has permissions on the mounted path.
4. Host data can be read or altered according to effective permissions.

**Impact:** the container-to-host filesystem boundary is weakened by mount configuration. This represents **host impact via granted access**, not proof of a kernel exploit.

**Defenses:** remove unneeded mounts; use properly scoped and permissioned volumes; `readOnly` where possible; non-root, user namespaces, admission blocking `hostPath`, path access auditing, and patching the RCE.

### 8.2. Scenario B — Runtime Control Socket Exposed to Workload

**Assumption:** a business container has the Docker daemon or container runtime API Unix socket mounted with permissions allowing the process to call it.

Key insight: a socket is not merely "a readable file." It can be a **control plane for a privileged service**. If the API permits creating containers, mounts, or altering host resources, impact far exceeds the initial workload shell.

Check:

- Which socket/API is mounted and what operations does it expose?
- Under which UID/GID does the process run, and can it connect to the socket?
- Under which privileges does the daemon/runtime behind the socket run?
- Are authorization proxies, audits, and API restrictions present?
- Can a narrower dedicated API replace it, or can the socket be removed entirely?

**Defenses:** never mount runtime sockets into business apps. If a system agent genuinely needs the runtime API, enforce narrow permissions, isolation, auditing, and an approved exception workflow.

### 8.3. Scenario C — `privileged` Configuration and Host Namespaces

`--privileged` or Kubernetes `securityContext.privileged: true` relaxes many privilege and device controls. Likewise, sharing `hostPID`, `hostIPC`, or `hostNetwork` weakens specific boundaries.

| Setting | Affected boundary | What you must not automatically infer |
|---|---|---|
| `hostPID: true` | PID view and host processes | Automatic permission to signal/read memory of all processes |
| `hostNetwork: true` | Host network namespace | Permission to modify the entire host filesystem |
| `hostIPC: true` | Host IPC namespace | Permission to read every secret in the cluster |
| `hostPath` | Access to mounted host path | Ability to exploit the kernel |
| `privileged: true` | Many device/capability and policy checks relaxed | Every attack path succeeds regardless of host/runtime |
| `CAP_SYS_ADMIN` | Sensitive kernel powers within granted scope | Automatic Kubernetes API admin rights |

**Never use privileged flags just to "make it run first."** Identify the exact syscall, mount, device, or capability required and design least privilege around it.

### 8.4. Scenario D — Kernel or OCI Runtime Vulnerability

A kernel or runtime flaw can let a container process cross certain isolation boundaries **if** version, configuration, privileges, syscall reachability, and exploitation conditions align.

Analysis must examine:

1. **Node kernel** and actual patch level, not just userspace versions inside the image.
2. **Runtime/OCI runtime** and how it manages namespaces/mounts/processes.
3. **Attacker privileges:** UID, user namespace, capabilities, seccomp/LSM, mounts.
4. **CVE preconditions:** is the feature/syscall enabled? Did the distro backport a fix? Is the vulnerable path reachable?
5. **Evidence:** vendor advisories, kernel logs, runtime events, crashes/audits, integrity checks, and observed behavior.

An image scanner flagging an app-library CVE **does not prove** an exploitable kernel bug. Nor does an old-looking `uname -r` string **prove** a missing patch, as distributions frequently backport fixes.

### 8.5. Scenario E — Node Resource Exhaustion

An exploited or buggy workload can spawn processes, hold memory, or drive abnormal I/O. Cgroups bound part of the impact, yet **protection varies** by controller and resource type.

**Key actions:** set sensible resource requests/limits, `pids-limit` or pids cgroups where supported, namespace quotas, pressure monitoring, and placement strategies. These protect availability, not substitute for fixing app bugs.

### 8.6. Scenario F — Pivoting via Kubernetes API Without Escaping the Host

If a Pod holds an over-privileged ServiceAccount token or cloud credential, an attacker can use that identity to call APIs, read resources, or launch other workloads **without exploiting the kernel**.

Preconditions to verify: is the token mounted and readable? Which verbs/resources does RBAC allow? Does NetworkPolicy/egress permit reaching the API? Does admission block privileged workloads created via the API?

**Defenses:** least-privilege ServiceAccounts/RBAC/IAM, `automountServiceAccountToken: false` when unneeded, egress limits, enforced admission, API auditing, and credential rotation on suspected exposure.

## 9. Threat Modeling on a Single Kernel Node

### 9.1. Hypothetical Example: Three Pods on One Node

A Linux node runs:

- `web`: public app handling user requests.
- `worker`: processes internal data, permitted to read a queue.
- `agent`: host monitor holding specific approved kernel privileges by design.

```mermaid
flowchart TD
    INTERNET["Internet / untrusted input"] --> WEB["Pod web: non-root process"]
    WORKER["Pod worker: reads queue"] --> K["Node Linux kernel"]
    WEB --> K
    AGENT["Pod agent: approved host privileges"] --> K
    K --> HOST["Node filesystem / devices / network"]
    WEB -. "May pivot if RBAC or credentials are over-privileged" .-> API["Kubernetes API"]
    K -. "Some kernel/runtime bugs could affect beyond workload" .-> WORKER
    K -. "Some kernel/runtime bugs could affect beyond workload" .-> AGENT
```

**Distinguishing consequences:**

- `web` suffers RCE: does not prove access to `worker` or `agent`.
- `web` holds queue secrets: can access the queue per identity; this is a credential/network issue.
- `web` has a privileged runtime socket mounted: may have a host access path via the daemon.
- Node kernel is genuinely compromised: must investigate all workloads and credentials on the node, not just `web`.
- `agent` holds high host privileges: requires tight controls because a flaw in `agent` carries a large **blast radius**.

### 9.2. Boundary Tracking Table

| Attack path | Necessary condition | Affected asset | Evidence | Control |
|---|---|---|---|---|
| Public input → RCE | Reachable endpoint and vulnerable code path | App process and data | App logs, code/dependencies, image digest | Patch code, SCA, AuthN/AuthZ, reduce exposure |
| RCE → host filesystem | Host mount exists and process has rights | Host files/credentials | Pod volumes, mounts, UID/GID | Avoid `hostPath`, read-only, user mapping |
| RCE → runtime control | Socket/API accessible with permissions | Node / other container workloads | Runtime socket mounts, daemon config/audit | Remove socket, least API privileges |
| RCE → kernel bug | Kernel/runtime vulnerable and exploitable in context | Host/node and potentially other Pods | Host patch level, advisories, kernel/runtime telemetry | Patch nodes, restrict syscalls/capabilities, extra isolation |
| RCE → Kubernetes API | Token + RBAC + network path | Cluster resources in permission scope | ServiceAccount, RoleBinding, API audit | RBAC, token policies, admission, egress |
| Process storm → node pressure | Workload spawns many tasks / consumes resources | Availability and neighboring workloads | Metrics, cgroup events, logs | PIDs/memory/CPU limits, quotas, alerts |

This table is an **analytical template**, not an assertion that all conditions exist on any specific cluster.

### 9.3. Confidence Levels in Conclusions

When writing threat models, use three tiers:

- **Observation:** "The Pod manifest contains `hostPID: true`."
- **Conditional inference:** "The workload may observe additional host processes if kernel/procfs/permissions allow."
- **Verified conclusion:** "Observed process X in the host namespace; UID and policy Y allow/deny action Z."

Avoid writing "the container escaped" simply from seeing host PIDs, running UID 0 in a namespace, or scanning a CVE.

## 10. Kernel CVEs, Image CVEs, and Patching Scope

### 10.1. Which Layer Holds the Vulnerability?

| Layer | Example components | Appropriate tools/evidence | Typical remediation |
|---|---|---|---|
| Application | Source code, frameworks, API logic | Code review, SAST/DAST, app tests, logs | Fix code, test, and re-release |
| Image userspace | OS packages, runtime libraries | Image scanner, SBOM, package inventory | Rebuild image, upgrade packages/base image |
| Build/registry | Runners, build secrets, image tags | CI audit, provenance, registry audit | Access control, signing/verification, artifact protection |
| Container runtime | Docker/containerd/CRI-O/runc | Runtime version/config, vendor advisories | Patch runtime, update nodes/daemons |
| **Host kernel** | Linux kernel, drivers, kernel modules | Host inventory, kernel packages/advisories, configs | Patch/reboot or replace node, mitigating configs |
| Kubernetes control plane | API server, RBAC, admission | Cluster version, RBAC review, audit | Patch cluster, fix policies and permissions |
| Cloud host/hypervisor | Hypervisor, device passthrough | Provider advisories, host security reviews | Update platform, adjust isolation |

**Key lesson:** scanning images without scanning/patching the **host kernel and container runtime** leaves part of the risk surface unaddressed. Conversely, patching the host kernel does not fix vulnerable libraries inside images.

### 10.2. Why You Cannot Grade CVEs Mechanically Using `uname -r`

A Linux distribution can **backport** security fixes into a kernel package retaining an older upstream major version. Therefore:

1. Record `uname -r`, the distro/kernel package, and the actual kernel build.
2. Check **OS vendor advisories** and patch status.
3. Verify the CVE's feature, configuration, privilege, and namespace preconditions.
4. Identify which nodes run that version/config.
5. Verify rollouts/reboots actually booted into the patched kernel.

"The image is updated" does not prove "the node runs a patched kernel." Updating Linux packages in a Dockerfile does not change the host kernel running containers.

### 10.3. Why Kernel Patching Is Necessary but Not Sufficient

Beyond patching hosts, you need:

- Reduced kernel exposure per workload (capabilities, seccomp, LSMs).
- No unnecessary privileged mounts or sockets.
- Workload admission checks prior to running.
- Anomaly monitoring and node response readiness.
- Sandbox/VM isolation for untrusted or high-assurance multi-tenant workloads.

You cannot promise that **dropping capabilities + seccomp** blocks every kernel flaw; they shrink reachable kernel paths or exploitation prerequisites, yet effectiveness depends on the specific vulnerability.

## 11. Least-Privilege Docker Configuration

### 11.1. Safe Example for a Simple Process

This example uses BusyBox solely to observe defense layers. Run on a **lab Linux host or Docker Desktop** with an active engine:

```bash
docker run --rm \
  --name kernel-boundary-demo \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m \
  --pids-limit 64 \
  --memory 128m \
  --cpus 0.5 \
  busybox:1.36 \
  sh -c 'id; uname -r; grep -E "^(CapEff|NoNewPrivs|Seccomp):" /proc/self/status; touch /tmp/probe'
```

**Meaning of each setting:**

| Setting | What does it protect? | What does it not protect? |
|---|---|---|
| `--network none` | Attaches no external network interfaces beyond loopback in the lab | Does not stop kernel bugs or protect data inside filesystems/mounts |
| `--user 10001:10001` | Reduces default process privileges by UID/GID | Does not remove secrets readable by that UID |
| `--cap-drop ALL` | Drops granted capabilities from the container's capability set | Does not replace UID/file permissions or user namespaces |
| `no-new-privileges` | Blocks certain paths to gain new privileges via execution | Does not strip existing privileges or patch the kernel |
| `--read-only` | Prevents writing to the root filesystem | Separately mounted writable `/tmp` remains writable |
| `--tmpfs` | Provides bounded scratch space for the app | Not persistent storage; data follows container lifecycle |
| `--pids-limit`, `--memory`, `--cpus` | Reduces risk of exhausting certain resources | Does not guarantee immunity against all DoS or kernel bugs |

If an error occurs due to host policy or missing controller support, **record the error and inspect the platform** rather than passing `--privileged` to bypass limits.

### 11.2. Configuration Flags Requiring Review

| Configuration | Review priority | Remediation direction |
|---|---|---|
| `--privileged` | Very high | Verify real need; remove or strictly isolate |
| `--pid=host`, `--network host`, `--ipc=host` | High | Inspect justification for sharing namespaces and remaining privileges |
| Bind-mounting `/var/run/docker.sock` | Very high | Never mount into business applications |
| Broad bind mounts like `/`, `/etc`, `/var` | Very high | Narrow path scope; read-only if appropriate |
| `--cap-add SYS_ADMIN` or broad capabilities | High | Verify need, grant least privilege |
| Running as root by default | Depends on asset, requires attention | Use non-root `USER`; user namespace if appropriate |
| Missing resource limits | Requires assessment | Configure limits, monitor saturation |
| Mutable image tags | Requires supply-chain controls | Pin digests per policy, verify artifacts, rebuild on patches |
| Images from unknown sources | High | Trusted registries, scanning, SBOM, provenance |

Warnings are review triggers; **they do not mean every flagged configuration represents a successful compromise**.

## 12. Kubernetes: Runtime Boundaries at Pod and Node Levels

### 12.1. From Pod to Worker Node Kernel

A Kubernetes Pod holds one or more containers. With traditional Linux runtimes on a node:

- Containers in the same Pod typically **share a network namespace**.
- PID namespaces among containers in a Pod **are not necessarily shared** unless `shareProcessNamespace` is enabled.
- The worker node still runs **one shared kernel** across multiple Pods.
- Kubelet/container runtime manage process startup, boundaries, and configured policies.
- Containers within a Pod can have differing privileges; review **each container and init container** if present.

```mermaid
flowchart TD
    CP["Kubernetes control plane: API / admission / RBAC"] --> NODE["Linux worker node"]
    subgraph N["Single node: shared Linux kernel"]
        P1["Pod A: app + sidecar"]
        P2["Pod B: worker"]
        P3["Pod C: agent with approved privileges"]
        R["Kubelet / container runtime"]
        K["Linux kernel + namespaces / cgroups / LSM"]
        P1 --> K
        P2 --> K
        P3 --> K
        R --> K
    end
    NODE --> N
```

### 12.2. Privilege-Restricted Pod Template

The example below is illustrative for reading Pod specs in a **lab** cluster. The image is not digest-pinned and does not represent a complete production release:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: kernel-boundary-lab
  namespace: lab
  labels:
    app: kernel-boundary-lab
spec:
  hostPID: false
  hostIPC: false
  hostNetwork: false
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36
      command: ["sh", "-c", "id; uname -r; sleep 3600"]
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

**Meaning:**

- `hostPID`, `hostIPC`, and `hostNetwork` set to `false` avoid requesting those host namespaces.
- `automountServiceAccountToken: false` prevents auto-mounting a Kubernetes API token into Pods that do not call the API.
- `runAsNonRoot` and `runAsUser` establish the application identity.
- `RuntimeDefault` applies the runtime's default seccomp profile.
- `allowPrivilegeEscalation: false` and `drop: ["ALL"]` reduce privilege-escalation paths.
- `readOnlyRootFilesystem: true` blocks writes to the root filesystem; apps requiring writes need properly designed volumes/tmpfs.
- `requests`/`limits` assist resource management; they do not replace NetworkPolicy or RBAC.

This manifest **does not guarantee** zero image CVEs, a patched node kernel, active NetworkPolicies, protected Secrets, or bug-free runtimes. Check admission policies, node versions, CNI, and live state.

### 12.3. Pod Security Standards and Admission

Kubernetes **Pod Security Standards (PSS)** define reference profiles such as `Privileged`, `Baseline`, and `Restricted`. **Pod Security Admission** is one mechanism enforcing those levels per namespace; additional admission controllers or policy engines may also operate.

In this lesson, pay close attention to settings affecting the kernel boundary:

- `privileged` and granted capabilities.
- `hostPID`, `hostIPC`, `hostNetwork`.
- `hostPath` or sensitive volumes.
- `seccompProfile`, `allowPrivilegeEscalation`, `runAsNonRoot`.
- Specialized settings such as devices, sysctls, and user namespaces where supported.

**Key distinction:** "the cluster has policy YAML" does not equal "policy is **enforced**." Verify namespace labels, policy versions, admission, exemptions, and whether test Pods are accepted or denied within lab scope.

### 12.4. NetworkPolicy, ServiceAccounts, and Node Isolation

Even when a Pod does not share host PIDs, an attacker can still:

- Call internal services allowed by current network policies.
- Read mounted files/Secrets.
- Use ServiceAccount tokens or cloud workload identities with permissions.
- Exfiltrate data if egress is allowed.

Therefore:

1. **NetworkPolicy** must be enforced by the CNI, testing both ingress and egress.
2. **ServiceAccounts/RBAC** must grant minimal API rights using properly scoped tokens.
3. **Admission policies** block overly privileged Pod configurations.
4. **Node isolation** considers separate node pools for sensitive or differently trusted workloads.
5. **Kernel/runtime patch management** is a node lifecycle responsibility, not solely an application task.

## 13. When Should You Choose Sandbox Runtimes or VM Isolation?

### 13.1. Scenarios Requiring Stronger Isolation

Traditional containers suit many trusted internal services of known provenance. However, when running:

- Untrusted user-uploaded or dynamically generated code.
- Programs from multiple tenants with **differing trust levels** on shared infrastructure.
- Custom build/CI jobs running third-party scripts.
- Tasks requiring special system operations whose blast radius must be tightly contained.
- Workloads processing sensitive assets requiring kernel separation from the node.

...evaluate adding isolation layers beyond namespaces and cgroups.

### 13.2. Options to Consider

| Mechanism | How isolation is strengthened | Key trade-offs |
|---|---|---|
| **Dedicated node pools** | Reduces untrusted workloads sharing a node/kernel | Increases cost and node management overhead |
| **Traditional VMs** | Separate guest kernel and hypervisor boundary | Overhead and guest OS lifecycle management |
| **MicroVMs / VM-based container runtimes** | Containers run inside a guest VM/kernel instead of calling the node kernel directly | Overhead, device/network/storage compatibility, observability |
| **Syscall-mediating sandbox runtimes** | Adds a userspace sandbox intercepting/handling parts of syscall interfaces | Compatibility, performance, sandbox implementation limits |
| **Rootless + user namespaces** | Reduces daemon/process privileges toward the host | Does not create a separate kernel and has feature differences |
| **Kubernetes `RuntimeClass`** | Selects a configured runtime handler in the cluster | Depends on runtime implementation and node support |

Examples in documentation include **Kata Containers** (VM-based containers) and **gVisor** (userspace syscall-interception sandbox). Consult security and compatibility documentation for your exact versions; never treat a technology name as proof of "unescapable."

### 13.3. Threat-Model-Driven Decision

Ask:

1. Can an attacker execute **arbitrary code** or only send data to the app?
2. What is the impact if the node kernel or daemon is compromised?
3. Do co-located workloads share the same trust level and owner?
4. Can non-root, capabilities, seccomp, LSMs, patching, and policies sufficiently mitigate the risk?
5. What are the performance/latency, operational, and cost constraints for stronger isolation?
6. Which verification checks prove the sandbox/runtime setting is actually applied?

The goal is selecting an **isolation boundary matched to workload trust and asset value**, rather than forcing one setup onto every scenario.

## 14. Lab 1 — Verifying the Shared Kernel

### 14.1. Preparation

Requires a Linux machine with Docker Engine, or Docker Desktop/WSL2 supporting Linux containers. Perform only in a lab machine/VM/cluster. Do not use `--privileged`, host sockets, or real secrets.

Verify the CLI:

```bash
docker version
docker info
```

If daemon connection fails, inspect engine status and Docker context per current permissions; **do not make the socket world-writable** to "fix the error."

### 14.2. Observing from Two Containers

```bash
docker run --rm --name kernel-lab-a \
  busybox:1.36 sh -c 'echo "A kernel:"; uname -r; echo "A pidns:"; readlink /proc/self/ns/pid'

docker run --rm --name kernel-lab-b \
  busybox:1.36 sh -c 'echo "B kernel:"; uname -r; echo "B pidns:"; readlink /proc/self/ns/pid'
```

**Expected:** two containers launched on the same engine host typically report the same `uname -r`. Each container still has its own default PID namespace, so the `pid:[...]` handles usually differ. Handle values are not fixed.

**Test limitation:** if tooling runs them across different engines/nodes by design, matching outputs do not prove they share one kernel. Docker Desktop reports the kernel of its Linux VM, not Windows/macOS.

### 14.3. Comparing with the Engine's Linux Host

If you have a terminal on the exact **Linux host of the Docker daemon**:

```bash
uname -r
```

The value usually matches output from traditional containers on that host. If your local shell is Windows PowerShell or a different WSL2 distro, direct comparison may not apply.

**Discussion questions:**

1. Why does switching between Ubuntu/Alpine/BusyBox images not upgrade the kernel version?
2. If the host kernel has a vulnerability needing a patch, is rebuilding the image sufficient?
3. Does identical `uname -r` output prove files, processes, or networks are shared? Why or why not?

## 15. Lab 2 — Observing Defense Layers Without Granting Privileges

This lab uses Docker to inspect **actual process privileges and runtime configuration**. Do not run exploits or attempt to read host data.

### 15.1. Create a Constrained Container

```bash
docker run -d --rm \
  --name kernel-hardening-lab \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --network none \
  --pids-limit 64 \
  --memory 128m \
  busybox:1.36 sleep 300
```

### 15.2. Observe from Inside

```bash
docker exec kernel-hardening-lab \
  sh -c 'id; uname -r; grep -E "^(CapEff|NoNewPrivs|Seccomp):" /proc/self/status'

docker exec kernel-hardening-lab \
  sh -c 'readlink /proc/self/ns/pid; readlink /proc/self/ns/net; cat /proc/self/uid_map'
```

Data to record:

| Item | Reading prompt |
|---|---|
| `id` | Under which UID/GID does the process actually run? |
| `CapEff` | Are effective capabilities dropped? |
| `NoNewPrivs` | Is the flag blocking privilege escalation via `execve` enabled? |
| `Seccomp` | Is the process in seccomp filter mode, if supported by runtime? |
| `pid:[...]`, `net:[...]` | Observed namespace identifiers |
| `uid_map` | Is user namespace remapping or an identity map in use? |
| `uname -r` | Kernel of the Linux environment handling system calls |

Do not inspect a single field in isolation and conclude "container escape is impossible"; evaluate all boundaries and conditions.

### 15.3. Observe from Docker Engine

```bash
docker inspect kernel-hardening-lab --format \
  'User={{.Config.User}} Privileged={{.HostConfig.Privileged}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}'

docker inspect kernel-hardening-lab --format \
  'PidMode={{.HostConfig.PidMode}} NetworkMode={{.HostConfig.NetworkMode}}'

docker inspect kernel-hardening-lab --format '{{json .Mounts}}'
```

**Explanation:** `docker inspect` shows the container configuration recorded by the engine. `/proc/self/status` shows certain process states at read time. Combining both helps spot discrepancies between intended config and live state.

### 15.4. Cleanup

```bash
docker stop kernel-hardening-lab
```

If the container already exited after 300 seconds, cleanup may report it is gone; no need to recreate it just to remove it.

## 16. Lab 3 — Verifying Read-Only Filesystem and `tmpfs`

### 16.1. Comparing Root Filesystem and Scratch Space

The command below **writes only a temporary file inside the container**:

```bash
docker run --rm \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m \
  --network none \
  busybox:1.36 \
  sh -c 'touch /tmp/works; echo "tmpfs write: OK"; if touch /root/will-fail 2>/dev/null; then echo "unexpected root write"; else echo "root write: denied"; fi'
```

**Expected:** `/tmp` is scratch space and writable, whereas writes to the root filesystem or disallowed paths fail. In this example, `/root` is also subject to DAC permissions because the process runs as UID 10001; to separate the two causes, cross-check `--read-only` configuration and actual mounts.

**Do not infer:** a container with a read-only root filesystem does not automatically have all provisioned mounts read-only. In real apps, Secret volumes, PVCs, `hostPath`, and `tmpfs` must be evaluated separately.

### 16.2. Extension Questions

- If an app needs to write logs, caches, or temporary uploads, how should writable areas be segmented?
- When deleting a secret in a Dockerfile via a later layer command, is the secret guaranteed gone from prior image layers?
- Why shouldn't `chmod 777` or `--privileged` be used to resolve every file write failure?

Hint: design explicit writable paths, keep secrets out of image layers, and assign file permissions via UID/GID and mount policies.

## 17. Lab 4 — Evaluating Pod Security and Node Kernel in a Lab Cluster

### 17.1. Prerequisites and Scope

Requires a lab Kubernetes cluster with a `lab` namespace and appropriate permissions. Use the `kernel-boundary-lab` manifest from Section 12.2, saved to a YAML file in a **learner-managed lab environment**. Do not modify production resources.

```bash
kubectl apply -f kernel-boundary-lab.yaml
kubectl get pod kernel-boundary-lab -n lab -o wide
kubectl describe pod kernel-boundary-lab -n lab
```

If the Pod is denied by policy, record the message and reason. **Do not disable admission or grant `privileged`** solely to complete the exercise.

### 17.2. Inspecting the Pod

```bash
kubectl get pod kernel-boundary-lab -n lab -o yaml

kubectl exec -n lab kernel-boundary-lab -c demo -- \
  sh -c 'id; uname -r; grep -E "^(CapEff|NoNewPrivs|Seccomp):" /proc/self/status'
```

On clusters permitting node reads, compare the node kernel:

```bash
kubectl get pod kernel-boundary-lab -n lab \
  -o jsonpath='{.spec.nodeName}'

kubectl get nodes -o wide
```

The kernel version column may need to be read from `.status.nodeInfo.kernelVersion` on the specific node and depends on RBAC permissions; do not assume every user can list node details.

### 17.3. Expected Findings and Residual Risks

Write three groups of notes:

1. **Intended config:** no `hostPID`/`hostIPC`/`hostNetwork`, no auto-mounted ServiceAccount token, user 10001, dropped capabilities, seccomp `RuntimeDefault`.
2. **Observed config/state:** admitted YAML, namespaces, UID/GID, `CapEff`, `NoNewPrivs`, `Seccomp`, node kernel.
3. **Residual risks:** app bugs, image CVEs, kernel/runtime CVEs, network egress, registry provenance, secrets, RBAC, policy enforcement effectiveness.

Cleanup:

```bash
kubectl delete pod kernel-boundary-lab -n lab
```

**Goal:** verify several defense layers without broad host privileges. We do not need to trigger a "container escape" in a lab to understand the boundaries.

## 18. Configuration Auditing and Incident Investigation

### 18.1. Key Sources of Evidence

| Layer | Typical evidence / commands | Question answered |
|---|---|---|
| Process | `id`, `ps`, `/proc/self/status` | Under what privileges does the process run? |
| Namespace | `/proc/self/ns/*`, `docker inspect`, Pod YAML | Which namespaces are shared or separate? |
| User mapping | `/proc/self/uid_map`, engine/rootless config | How does container UID 0 map? |
| Mounts | `docker inspect .Mounts`, `volumeMounts`/`hostPath` | Which host resources or Secrets are exposed? |
| Capability/seccomp | `CapEff`, `NoNewPrivs`, `Seccomp`, `securityContext` | Which kernel privileges are granted and filtered? |
| Resources | Docker HostConfig, K8s requests/limits, cgroup metrics | Does the workload have resource limits? |
| Host | Kernel packages/advisories, runtime version, node config | Are the kernel and runtime properly patched? |
| Network | NetworkPolicy + CNI, flow/DNS logs | Which endpoints can the workload reach? |
| Control plane | ServiceAccount/RBAC, K8s audit | Which resources can the workload/API identity act upon? |
| Supply chain | Image digest, SBOM, scanners, registry audit | Where did the artifact come from and what does it contain? |

### 18.2. Signals Potentially Related to Boundary Crossing

- A new container appears with `privileged`, `hostPath`, or a runtime socket outside the design.
- Updates to Pods/DaemonSets enabling `hostPID`, `hostNetwork`, or sensitive capabilities.
- An app process spawns unexpected shells/helpers outside baseline after an unusual request.
- Repeated seccomp/LSM-blocked syscalls or rare kernel resource access attempts.
- A ServiceAccount unexpectedly calls APIs outside normal behavior.
- Host kernel/runtime crashes, integrity alerts, or unusual container management actions.
- Abnormal node CPU, memory, PID, or I/O pressure.

**Signals do not equal a confirmed incident.** Correlate logs and timelines across layers, deployment versions, process UIDs, Pod UIDs, nodes, and image digests.

### 18.3. Response Workflow by Suspicion Level

```mermaid
flowchart TD
    A["Alert from app, runtime, node, or cluster"] --> B["Identify Pod UID / container ID / node / image digest"]
    B --> C["Cross-check privileges, namespaces, mounts, kernel/runtime versions"]
    C --> D{"Genuine signs of boundary crossing?"}
    D -->|"Insufficient"| E["Gather more logs and test hypotheses"]
    D -->|"Yes or strongly suspected"| F["Isolate workload/node per runbook and preserve evidence"]
    F --> G["Assess Secrets, API credentials, other Pods on same node"]
    G --> H["Revoke privileges, patch root cause, replace node if needed"]
    H --> I["Verify config, versions, audits, and monitoring"]
```

If **kernel/node compromise is suspected**, restarting the Pod is not enough to declare the host clean. Node-local evidence may be tampered with; investigate using trusted sources, consider cordon/drain, rebuild/replace the node from trusted images, and rotate affected credentials per operational procedures.

If there is only an application flaw **with no evidence of host impact**, avoid prematurely escalating the conclusion to "cluster compromised"; keep scope grounded in privileges and verified evidence.

### 18.4. Lessons on Blast Radius

When evaluating a container incident, walk sequentially through:

1. **Entry point:** input, image, CI, registry, credentials?
2. **Foothold:** which process privileges and namespaces did the attacker obtain?
3. **Boundary-crossing conditions:** host mount, socket, capability, kernel/runtime, API token?
4. **Affected assets:** files, node, other workloads, registry, Kubernetes, cloud?
5. **Evidence:** what was directly observed; what remains a hypothesis?
6. **Mitigation and recovery:** what must be fixed to close the path and verify clean recovery?

This bridges **threat modeling**, **runtime hardening**, **monitoring**, and **incident response**.

## 19. Common Misconceptions

| Misconception | Accurate interpretation |
|---|---|
| "A container has its own kernel because it uses an Ubuntu image." | Images carry userspace; traditional Linux containers use the engine host's kernel. |
| "Docker Desktop containers use the Windows kernel." | Linux containers normally use the Linux kernel inside Docker Desktop's VM/WSL. |
| "Namespaces make it impossible for one container to affect another." | Namespaces hide/partition views; kernel, mounts, privileges, APIs, and resources remain shared. |
| "Not seeing host processes means the host cannot be affected." | Runtime sockets, host mounts, credentials, or kernel bugs are separate paths. |
| "Having UID 0 in a container means having full host privileges." | Must examine user namespace mappings, capabilities, policies, mounts, and runtime. |
| "Running non-root eliminates escape risk." | Reduces one privilege layer, yet does not eliminate kernel/runtime CVEs or app bugs. |
| "Cgroups authenticate containers against each other." | Cgroups manage resources; authentication/authorization are handled by other layers. |
| "Read-only rootfs makes every directory non-writable." | Dedicated mounts, tmpfs, and volumes can remain writable. |
| "Seccomp `RuntimeDefault` blocks all kernel exploits." | The profile reduces syscall surface per runtime; it does not replace kernel patches. |
| "Without `privileged`, host compromise is impossible." | Sockets, mounts, APIs, or kernel/runtime flaws can still exist. |
| "Scanning the image scans the running kernel." | Image scanners inspect userspace artifacts; kernels require host inventories/advisories. |
| "An old kernel version is definitely unpatched for a CVE." | Distros can backport fixes; check vendor advisories and package patch levels. |
| "Every Pod in Kubernetes has its own kernel." | Traditional Linux Pods on the same node share the node kernel. |
| "Declaring a Pod Security policy means it is enforced." | Verify admission mode, namespace labels, exemptions, and runtime outcomes. |
| "Switching to VMs/sandboxes eliminates all risk." | Hypervisors, guests, shared devices, secrets, supply chain, and access controls still matter. |

## 20. Self-Assessment Checklist

Check an item only when you **can explain it and provide valid evidence/observations**:

- [ ] I can explain why traditional Linux containers on the same node share a kernel.
- [ ] I distinguish container images/userspace from the node kernel.
- [ ] I know when Docker Desktop/WSL2 uses a Linux kernel inside a VM.
- [ ] I can distinguish the scope of **namespaces**, **cgroups**, **permissions/capabilities**, and **LSMs/seccomp**.
- [ ] I know PID/mount/network namespaces obscure views without automatically granting/stripping all privileges.
- [ ] I understand how root in a user namespace differs from host UID 0 depending on mappings.
- [ ] I know the role and limitations of a rootless engine.
- [ ] I can analyze at least three paths to host impact: mounts, runtime sockets, and kernel/runtime bugs.
- [ ] I do not confuse pivoting via ServiceAccount/RBAC with a kernel escape.
- [ ] I distinguish image vulnerability scanning from host kernel/runtime patch management.
- [ ] I can read `securityContext`, `hostPID`, `hostPath`, and `resources` in Pod YAML.
- [ ] I can verify kernel version, namespace handles, and effective privileges using lab commands.
- [ ] I can state when a VM/sandbox runtime or dedicated node pool is warranted.
- [ ] I know how to record evidence, contain, and scope a node when host compromise is suspected.

### 20.1. Review Questions with Short Answers

1. **Two containers use different images yet show the same `uname -r`—why?** They may run on the same engine host's Linux kernel. Images do not provide their own kernel.
2. **What do namespaces protect?** They separate resource views/scopes for processes; they do not replace permissions or create an independent kernel.
3. **How do cgroups differ from namespaces?** Cgroups regulate resource usage; namespaces structure resource views and identities.
4. **Why is an app RCE insufficient to conclude "container escape"?** The foothold only grants the process's own privileges; crossing the boundary requires a path and evidence of out-of-scope impact.
5. **Why is mounting a runtime socket sensitive?** The socket can allow invoking the daemon API with the daemon's privileges, impacting the node.
6. **Does rootless separate the kernel?** Not in the traditional Linux container model; it reduces daemon/process privileges toward the host.
7. **Why doesn't `readOnlyRootFilesystem` block all writes?** Writable volumes, `tmpfs`, and bind mounts can still exist.
8. **Do CVEs in an image identify node kernel vulnerabilities?** Not by default; separate host kernel inventory and advisories are required.
9. **Why check for backported fixes?** A kernel package keeping an older upstream version number may include vendor-backported patches.
10. **When should sandboxes/VMs be considered?** When running untrusted code, multi-tenant workloads, or requiring strong isolation from the shared node kernel.
11. **If a node is compromised, why isn't deleting the Pod enough?** Other workloads, credentials, and host state may be affected; investigate and recover the node.
12. **Can a Pod running `hostNetwork` definitely read host files?** No; network namespaces and filesystem permissions/mounts are separate boundaries.

## 21. References

Use these sources for deeper study and verify against **the Linux kernel, Docker, container runtime, and Kubernetes versions in your deployment environment**:

- [Linux namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html): namespace types, observation, and general semantics.
- [Linux user_namespaces(7)](https://man7.org/linux/man-pages/man7/user_namespaces.7.html): UID/GID mapping and capabilities in user namespaces.
- [Linux capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): kernel privileges divided into capabilities.
- [Linux seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html): system call filtering mechanism.
- [Linux kernel — Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): resource controllers and hierarchy.
- [Docker Engine security](https://docs.docker.com/engine/security/): isolation model, daemon, and protection layers.
- [Docker Rootless mode](https://docs.docker.com/engine/security/rootless/): reducing daemon and container privileges.
- [Docker container run reference](https://docs.docker.com/reference/cli/docker/container/run/): flags for users, mounts, resources, and security.
- [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): container/Pod privileges and policies.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Privileged, Baseline, and Restricted levels.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforcing, auditing, and warning at the namespace level.
- [Kubernetes — RuntimeClass](https://kubernetes.io/docs/concepts/containers/runtime-class/): choosing runtime handlers when cluster-supported.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): container security risks across the lifecycle.
- [Open Container Initiative — Runtime Specification](https://github.com/opencontainers/runtime-spec): runtime configuration for creating and running containers.

**Transition point:** container boundaries rely on a **shared kernel** plus complementary defense layers. Understanding this boundary tells learners when to fix Dockerfiles, drop Linux privileges, protect secrets/mounts, patch kernels/runtimes, enforce Kubernetes policies, separate nodes, or adopt stronger sandboxes. When analyzing a risk, always trace: **initial privilege → crossable boundary → actual preconditions → affected asset → evidence and verification**.
