# Risks of Privileged Mode, Host Namespaces, and hostPath

## Objectives and Context

Within the **Pod Protection** chapter of module `DEVSECOPS_CONTAINER_SECURITY`, this lesson analyzes three configuration groups that allow a container to reach beyond normal Pod boundaries: **privileged containers**, **host namespaces**, and **hostPath volumes**. They can serve legitimate needs for infrastructure components such as CNI, CSI, node monitoring, or maintenance tools, yet when granted to application workloads, they dramatically expand access to the node, kernel, devices, processes, or other workloads' data.

A Pod running in Kubernetes is normally isolated by multiple coordinated layers: Linux namespaces, cgroups, Linux capabilities, seccomp, AppArmor/SELinux, filesystem/mount permissions, the container runtime, CNI, RBAC, and admission policies. **`privileged: true`, `hostPID`, `hostIPC`, `hostNetwork`, or `hostPath` can weaken or bypass parts of those layers.** A seemingly small field in YAML can reshape a process's privileges on the worker node.

For example, a web app only needs to read a ConfigMap and call a database. If the Pod mounts `/var/run/containerd/containerd.sock`, the process may reach runtime administration APIs depending on socket permissions and node config. If the Pod runs with `hostNetwork: true`, its traffic traverses the node's network namespace and may not be governed by NetworkPolicies in the same way as standard Pod networking. If a `privileged: true` container also enables `hostPID: true` and mounts the host filesystem, the blast radius can extend far beyond the application namespace.

**Objectives after this lesson:**

1. Explain how `privileged` changes container privileges and why `allowPrivilegeEscalation: false` cannot neutralize a privileged container.
2. Distinguish container Linux PID/IPC/network namespaces from `hostPID`, `hostIPC`, and `hostNetwork` fields in PodSpec.
3. Recognize `hostPath` patterns, `type` values, read-only/read-write modes, and risks when mounting sockets, credentials, node filesystems, or devices.
4. Apply Pod Security Standards/Pod Security Admission, securityContext, RBAC, and admission policies to block dangerous configurations.
5. Select lower-privilege volume/runtime/network alternatives for application workloads.
6. Practice safe verification using static reviews, server-side dry-run, and metadata-only inventories without creating real privileged Pods.
7. Evaluate exceptions for node agents by scope, owner, image identity, capabilities, node placement, and expiration.

> **Principle:** Application Pods need no node administration privileges by default. Reject `privileged`, host namespaces, and `hostPath` in application namespaces; approve infrastructure exceptions only with a clear use case, owner, scope, and compensating controls.

## 1. Container Boundaries and Linux Isolation

### 1.1. A Container Is Not an Independent Virtual Machine

A container consists of one or more processes running on the **host node's kernel**. Runtimes use Linux namespaces, cgroups, capabilities, LSMs, seccomp, and mount settings to constrain what processes see and can do. Under standard configuration, container processes see dedicated PID, network, and mount namespaces alongside their own filesystem, while CPU/memory/process counts are bounded by cgroups. Yet the kernel itself remains a shared component.

```mermaid
flowchart TD
    P[Application process in Pod] --> NS[PID / mount / network / IPC namespaces]
    P --> CG[cgroups: CPU / memory / PIDs]
    P --> CAP[Linux capabilities and UID/GID]
    P --> SC[seccomp syscall filter]
    P --> LSM[AppArmor / SELinux]
    NS --> K[Shared host Linux kernel]
    CG --> K
    CAP --> K
    SC --> K
    LSM --> K
    K --> NODE[Node devices, filesystems, kubelet and CRI]
```

These layers **are not interchangeable substitutes**. Cgroups limit resources; they do not decide whether a process can read a private key. Seccomp limits syscalls; it does not replace RBAC or API authorization. Network namespaces isolate interfaces/routes; they do not automatically block connections to other Pods. Non-root UID reduces DAC permissions, yet a process holding `CAP_SYS_ADMIN` or a host socket can still wield extensive authority.

### 1.2. Kubernetes Namespaces vs. Linux Namespaces

A Kubernetes Namespace (`metadata.namespace`) is an **API organizational and RBAC authorization scope** for namespaced objects. Linux namespaces are kernel mechanisms isolating process views: PID, mount, network, IPC, UTS, user, cgroup, and others depending on the kernel. A Pod in `namespace: payments` does not imply it uses host Linux namespaces; conversely, `hostPID: true` requests the node's PID namespace even though the Pod remains inside Kubernetes Namespace `payments`.

| Concept | Scope | Example |
| --- | --- | --- |
| Kubernetes Namespace | API object scope / RBAC / policy organization | `payments`, `analytics` |
| Linux PID namespace | Process IDs and process visibility | `hostPID: true` uses the node's PID namespace |
| Linux network namespace | Interfaces, routes, sockets, ports | `hostNetwork: true` uses the node's network namespace |
| Linux IPC namespace | IPC objects such as shared memory/semaphores | `hostIPC: true` shares the node's IPC namespace |
| Linux mount namespace | Mount table and filesystem view | `hostPath` brings a node path into the container mount namespace |
| Linux user namespace | UID/GID mapping between container and host | Container root can map to an unprivileged host UID when supported |

Never say "isolated namespace" without clarifying whether you mean the Kubernetes API or the Linux kernel. Two Pods in separate Kubernetes namespaces can run on the same node/kernel; Pods in the same Kubernetes namespace can still have separate process/mount/network namespaces.

### 1.3. Related Control Layers

| Layer | Function | Limitations to Remember |
| --- | --- | --- |
| UID/GID and DAC | Sets file and process owner/group/mode | Does not protect against capabilities or host sockets |
| Linux capabilities | Splits subsets of privileges tied to root | Some capabilities like `CAP_SYS_ADMIN` are extremely broad |
| seccomp | Restricts syscalls a process may invoke | Profiles/defaults vary by runtime/kernel; not app authorization |
| AppArmor/SELinux | Mandatory access control on processes/files/operations | Profiles/labels must be actively enforced on the node |
| cgroups | CPU, memory, PIDs, and resource limits | Not filesystem/network access control |
| Namespaces | Isolates views of processes, mounts, network, IPC, etc. | Host namespace options weaken isolation; kernel remains shared |
| CNI/NetworkPolicy | Controls Pod traffic per plugin/policy | `hostNetwork` and node traffic follow separate semantics; test CNI |
| Admission/RBAC | Prevents actors from creating/editing privileged Pod configs | Does not verify kernel enforcement on running Pods |

## 2. `privileged: true`: Elevated Privileges in Containers

### 2.1. What Is a Privileged Container?

`securityContext.privileged: true` instructs the runtime to launch the container in privileged mode per Kubernetes/CRI/runtime semantics. On Linux, privileged containers typically receive **a very wide set of capabilities**, access to host devices exposed by the runtime, and relaxation of default container safeguards such as syscall/LSM restrictions. Exact details vary by runtime, kernel, user namespaces, and platform; never treat privileged mode as a single capability offsettable by another flag.

From a security standpoint, a privileged container can:

- Perform kernel/device operations denied to ordinary application containers.
- Modify networking, mounts, or host settings where permissions/runtime allow.
- Interact with device nodes and kernel interfaces exposed by the runtime.
- Weaken or bypass standard seccomp/LSM protections or hardening; verify actual behavior per runtime and kernel.
- Reach the node filesystem, kubelet, container runtime, or other workloads when paired with host namespaces, hostPath, sockets, or weak host configs.

**Never assert that privileged mode automatically equals an immediate host root shell or guaranteed container escape.** Outcomes depend on remaining defensive layers and exact configuration. Even so, in an application tenant model, privileged mode is a severe baseline violation that admission must reject.

### 2.2. Dangerous Configuration Example — For Review Only, Do Not Apply

```yaml
# NEGATIVE FIXTURE: DO NOT APPLY / DO NOT CREATE REAL POD.
apiVersion: v1
kind: Pod
metadata:
  name: privileged-risk-example
  namespace: security-lab
spec:
  containers:
    - name: app
      image: registry.example.invalid/demo/app@sha256:REPLACE_WITH_APPROVED_DIGEST
      command: ["sh", "-c", "sleep 30"]
      securityContext:
        privileged: true
```

The image reference is a placeholder and unpullable. The point under review is `privileged: true`; do not run this fixture. A Deployment/DaemonSet can hide the same field inside its Pod template; check both **controller templates** and **post-admission Pods**.

### 2.3. Why `allowPrivilegeEscalation: false` Cannot Rescue a Privileged Container

`allowPrivilegeEscalation: false` maps to Linux `no_new_privs` where supported, blocking certain paths for a process to **gain extra privileges on exec** (such as via setuid/setgid binaries or file capabilities). Kubernetes explicitly defines privileged containers as always having privilege escalation effectively enabled; a privileged container cannot be rendered safe by setting `allowPrivilegeEscalation: false` alongside it. Moreover, `no_new_privs` neither strips capabilities the process already holds nor revokes access to mounted sockets/credentials.

Therefore, policies must **deny `privileged: true`**; never write a rule allowing privileged mode if `allowPrivilegeEscalation=false`.

### 2.4. Privileged Differs from `capabilities.add`

A non-privileged container can still add individual Linux capabilities, such as `NET_BIND_SERVICE`, `NET_ADMIN`, `SYS_PTRACE`, or `SYS_ADMIN`. Granting one capability is narrower than full privileged mode, yet can still have major impact. `CAP_SYS_ADMIN` is notably broad and frequently approaches system-administration power; `CAP_SYS_PTRACE` expands process inspection/control within namespaces/LSM bounds; `CAP_NET_ADMIN` alters networking within the process's namespace scope.

Application baselines normally **drop `ALL`**, then re-add only the smallest capability backed by review and testing. If an app needs `NET_BIND_SERVICE`, first evaluate binding an unprivileged port behind a Service/proxy; never grant `SYS_ADMIN` just to patch around a mount or network error.

### 2.5. Privileged Can Hide Outside the Main Container

Pods may contain init containers, sidecars, service-mesh proxies, and ephemeral debug containers. Check `securityContext.privileged` across **every container**, not just `app`. A privileged init container can perform host-level actions before the app starts; a privileged sidecar can be compromised via its own API; ephemeral containers injected via `pods/ephemeralcontainers` also require RBAC/audit/policy controls. Admission rules must cover `spec.containers`, `spec.initContainers`, and `spec.ephemeralContainers` per API version.

### 2.6. Combinations That Sharply Escalate Privileged Risk

| Combined Configuration | Risk |
| --- | --- |
| `privileged: true` + `hostPID: true` | Process sees host PIDs while holding broad capabilities |
| `privileged: true` + `hostPath` to `/` | Can reach node filesystem per mount/runtime permissions |
| `privileged: true` + host runtime socket | Can invoke runtime APIs per socket permissions |
| `privileged: true` + `hostNetwork: true` | Gains broader authority over host/network interfaces |
| `privileged: true` + `hostIPC: true` | Shares the node's IPC namespace |
| `CAP_SYS_ADMIN` + broad mount propagation | Heightens risk of impacting mount namespaces/host mounts |

These are **risk signals requiring investigation**, not exploit recipes. Never test combining these fields on a shared cluster.

## 3. Host Namespaces: PID, IPC, and Network

### 3.1. `hostPID: true` — Sharing the Node's PID Namespace

By default, containers in a Pod run inside a PID namespace isolated from the host; processes see only container-scoped PIDs. Setting `spec.hostPID: true` places the Pod in the host node's PID namespace, allowing container processes to view host processes subject to permissions/kernel/LSM and runtime rules. It can expose command/process metadata and expand interaction surfaces against other processes where privileges align.

**Primary risks:** leaking process topology and sensitive command arguments, widening ptrace/signal/procfs surfaces, complicating forensics, and combining with capabilities/host mounts to interfere with host processes. `hostPID` alone does not guarantee reading every `/proc/<pid>/environ` or ptracing arbitrary PIDs; DAC, ptrace checks, LSMs, proc mount options, and namespace mappings still apply.

### 3.2. `hostIPC: true` — Sharing the Node's IPC Namespace

An IPC namespace isolates System V IPC objects and POSIX message queues; shared memory/semaphores work among processes sharing an IPC namespace. `hostIPC: true` lets the Pod share the host's IPC namespace. This can expose or allow tampering with host process IPC objects per effective permissions, trigger name/resource collisions, and weaken isolation. Never grant it to an app merely to share memory **between containers in the same Pod**: containers in a Pod already share a Pod-scoped IPC namespace by default/runtime semantics without needing `hostIPC`.

### 3.3. `hostNetwork: true` — Using the Node's Network Namespace

The Pod uses the host network namespace instead of an isolated Pod network namespace. It shares node interfaces, routes, and IP stack; `status.podIP` becomes the node IP, ports can collide with host processes or other Pods on the node, and traffic paths bypass standard Pod network paths. While often required by node-level networking agents, it is unsuitable for regular applications.

Risks include:

- Workloads can see or bind host interfaces/addresses per process permissions.
- Service exposure, port collisions, and firewall assumptions become more complex.
- CNI NetworkPolicy enforcement for `hostNetwork` Pods **is implementation-dependent**; never assume standard Pod NetworkPolicies protect host-networked traffic.
- DNS policy may require `ClusterFirstWithHostNet` to reach cluster DNS in host-networked Pods; misconfiguration can route DNS to the host resolver.
- Network telemetry and attribution blur because traffic originates from the node IP rather than a distinct Pod IP.

Never use `hostNetwork` as a "quick fix" for DNS errors, port exposure, or bypassing CNI policies. Diagnose the real service/network dependency and fix CNI/gateway/network policies instead.

### 3.4. Distinguishing `hostPID`, `hostIPC`, `hostNetwork`, and `shareProcessNamespace`

| Field | Which Namespace Is Shared? | Scope |
| --- | --- | --- |
| `hostPID: true` | Node's PID namespace | Can observe host processes per effective permissions |
| `hostIPC: true` | Node's IPC namespace | Shares IPC objects with processes in the host IPC namespace |
| `hostNetwork: true` | Node's network namespace | Uses the node's network stack and addresses |
| `shareProcessNamespace: true` | Shared PID namespace among containers in the same Pod | Lets co-located containers view each other's processes; not `hostPID` |

A Pod with `shareProcessNamespace: true` still keeps a separate PID namespace from the node; never confuse it with `hostPID: true`. Similarly, `hostPort` maps a node port to the Pod per runtime/network implementation, yet **does not equal `hostNetwork: true`**; `hostPort` still introduces exposure/port-conflict risks and is constrained by Pod Security Standards.

### 3.5. Host Namespaces and NetworkPolicy

Standard NetworkPolicy focuses on Pod traffic per CNI implementation. With `hostNetwork`, some plugins treat Pod traffic as node traffic, skipping standard Pod selectors or enforcing differently. Therefore, **never assert `hostNetwork` always bypasses every policy**, yet equally never rely on Pod-level NetworkPolicy to isolate a `hostNetwork` Pod without verifying CNI/version/host policies. The best baseline for application workloads is **forbidding `hostNetwork`**; excepted node agents need dedicated network/host firewall policies and flow tests.

### 3.6. `hostPID` and Process Visibility Are Not Normal Monitoring Needs

Logs and metrics can generally come from stdout/stderr, kubelet/cAdvisor/CRI metrics, eBPF agents, or authorized APIs rather than giving app Pods `hostPID`. When a node security agent legitimately requires `hostPID` to observe process events, isolate it in a **dedicated infrastructure namespace** with signed images, tight RBAC/SA, platform-controlled nodeSelector/tolerations, seccomp/LSM, and audited exceptions. Never grant `hostPID` to an app just to make `ps` convenient.

### 3.7. Host IPC Does Not Replace Inter-Service IPC Design

Applications communicating with other services should use TCP/Unix sockets within a Pod or Services, queues, or event buses with authn/authz. Sharing the host IPC namespace to speed up inter-Pod communication tightly couples workloads to nodes and exposes IPC objects. If containers within one Pod need shared memory, evaluate Pod-scoped IPC or memory-backed `emptyDir` with strict permissions and lifecycles before considering `hostIPC`.

## 4. `hostPath`: Mounting the Node Filesystem Directly

### 4.1. How Does `hostPath` Work?

`hostPath` is a volume type mounting a path from the **worker node's filesystem** into a container's filesystem view. Unlike ConfigMap/Secret/PVC/emptyDir managed by Kubernetes with defined lifecycles, `hostPath` binds the Pod to a specific node's local disk. For example, `/var/log` on Node A differs from `/var/log` on Node B; rescheduling a Pod onto another node changes the underlying data or fails startup if the path/type differs.

```mermaid
flowchart LR
    NODE[Worker node filesystem] -->|hostPath source| MOUNT[Volume mount into Pod]
    MOUNT --> C[Container process]
    C -->|read / write depends on mode and permissions| NODE
    POLICY[Admission / PSA / RBAC] -. should deny app hostPath .-> MOUNT
```

### 4.2. Example Mounting a Host Log Directory — For Analysis Only, Do Not Apply

```yaml
# NEGATIVE FIXTURE: DO NOT APPLY to cluster.
apiVersion: v1
kind: Pod
metadata:
  name: hostpath-log-risk
  namespace: security-lab
spec:
  containers:
    - name: log-reader
      image: registry.example.invalid/approved/log-reader@sha256:REPLACE_WITH_DIGEST
      volumeMounts:
        - name: node-logs
          mountPath: /node-logs
          readOnly: true
  volumes:
    - name: node-logs
      hostPath:
        path: /var/log
        type: Directory
```

Even with `readOnly: true`, the workload can still **read data** in the mounted path if DAC/ACL/LSM permissions permit. Node logs can leak hostnames, process metadata, application logs, request IDs, or accidentally logged secrets. Read-only stops writes via that mount—it does not make underlying host data non-sensitive.

### 4.3. Common `hostPath.type` Values

| `type` | Basic Meaning | Risks / Items to Verify |
| --- | --- | --- |
| `""` (empty) | No specific path-type check under default semantics | Weak validation; path might be missing or wrong file type |
| `Directory` | Path must exist and be a directory | Does not verify directory contents are safe |
| `DirectoryOrCreate` | Creates directory if missing via kubelet | Mutates host filesystem; check permissions/ownership/side effects |
| `File` | Path must exist and be a file | File may contain sensitive host data |
| `FileOrCreate` | Creates file if missing via kubelet | Mutates host filesystem; default modes are not secret protection |
| `Socket` | Path must exist and be a UNIX socket | Could be Docker/containerd/CRI control API or host service |
| `CharDevice` | Path must be a character device | Can expose kernel/hardware device interfaces |
| `BlockDevice` | Path must be a block device | Can expose raw storage/device data outside the Pod |

`type` validates the path type at mount setup; it **never validates ownership, ACLs, SELinux labels, socket API permissions, file contents, or node trust**. `DirectoryOrCreate`/`FileOrCreate` also mutate the host. Never rely on `type` to make an arbitrary path safe.

Per Kubernetes `hostPath` semantics, `DirectoryOrCreate` creates directories with default mode `0755` and `FileOrCreate` creates files with default mode `0644`, with ownership tied to kubelet/node behavior. These modes are not secret protections and interact differently with node UID/GID/SELinux. Always consult docs for your exact version and host OS.

### 4.4. `readOnly: true` Helps Yet Does Not Make `hostPath` Safe

`volumeMounts[].readOnly: true` blocks writes through the container's mount. It can still:

- Let the process read private files/credentials if permissions allow.
- Expose UNIX sockets over which clients can send mutating API requests; a read-only filesystem mount **is not a read-only API**.
- Leak host layout, node paths, process/log metadata, or device contents.
- Couple container behavior to node placement and host trust.

Bind-mounting a socket like Docker/containerd/CRI is not secured by setting `readOnly: true`. A UNIX socket is an IPC endpoint; permitted API operations are governed by server/socket permissions and protocol, not by whether the filesystem mount blocks regular file writes.

### 4.5. Read-Write `hostPath` Can Alter Host Data

When `readOnly` is omitted or false and the process holds sufficient DAC/ACL/LSM permissions, the container can write, create, delete, or overwrite files on the host path. That can corrupt logs, configs, agent files, node runtime state, or other workloads depending on path. Never mount `/`, `/etc`, `/root`, `/home`, `/var/lib/kubelet`, `/etc/kubernetes`, `/run/containerd`, `/var/run`, or device paths into tenant apps. **These paths are risk examples to protect against, not paths to probe.**

### 4.6. `hostPath` to a Runtime Socket Has an Especially Large Blast Radius

Sockets such as `/var/run/docker.sock`, `/run/containerd/containerd.sock`, or CRI endpoints (paths vary by runtime/distro) can let clients invoke container/runtime management APIs if socket permissions permit. In common rootful setups, access can effectively grant high-level control over workloads and the node. Not all sockets grant root equivalently, yet **application Pods should never receive runtime administration sockets**.

Never let application containers run `docker`, `ctr`, `crictl`, or mount host runtime sockets to deploy or inspect containers. CI/CD should use a **scoped remote deployment API**, GitOps controller, or isolated build service; node agents use formal interfaces with narrow scope and auditing.

### 4.7. `mountPropagation` Can Spread Mount Changes Across Mount Namespaces

Kubernetes supports mount propagation modes `None`, `HostToContainer`, and `Bidirectional` depending on volume/runtime/platform. `HostToContainer` propagates host mount events into the container; `Bidirectional` propagates container mounts back to the host and requires `privileged`/`CAP_SYS_ADMIN` under Kubernetes/runtime constraints. This is sensitive because mount changes can cross boundaries expected to isolate application containers.

Application workloads should never need `Bidirectional`; policies should reject it. Node-level CSI/CNI agents may have valid use cases, requiring review of **exact mount source/target, runtime semantics, capabilities, propagation, node pool, and blast radius**. Never test mount propagation on production nodes.

### 4.8. `hostPath` Is Not Governed by PVC ResourceQuotas

`hostPath` points to node local storage, so Kubernetes does not quota it like a provisioned PVC. An app can fill the node disk if write permissions allow. `ResourceQuota.requests.storage` does not limit `hostPath` writes. Nor should `ephemeral-storage` requests/limits be relied upon as a hard cap on every `hostPath`; enforcement depends on kubelet/filesystem layout and whether the path counts inside container writable layers.

### 4.9. `hostPath` Breaks Portability and Predictability

A path present on Node A may be absent on Node B; permissions, SELinux labels, and contents differ; DaemonSets/affinity may inadvertently pin workloads to nodes. `DirectoryOrCreate` may create a path on one node and not another. A Pod rescheduled after a node drain can fail or read stale data. That is why `hostPath` increases **operational coupling** and undermines supply-chain/runtime reproducibility.

### 4.10. Do Not Confuse `hostPath` with Safer Volume Alternatives

| Need | Consider Instead | Why It Is Narrower |
| --- | --- | --- |
| Non-secret config | ConfigMap | API-managed data; avoids mounting arbitrary node paths |
| Credentials | Secret/projected volume or external secret provider | Lifecycle/identity can be managed and audited separately |
| Temporary data | `emptyDir` (with `sizeLimit` where helpful) | Pod-scoped lifecycle; avoids exposing arbitrary host paths |
| Persistent data | PVC via approved StorageClass/CSI | Provisioning/ownership/access modes managed by storage platform |
| Pod metadata | Downward API | Exposes only selected fields instead of the host filesystem |
| Shared files within one Pod | `emptyDir` or Pod-scoped volume | Shared strictly inside the Pod, not node disk |
| Node metrics/logs | Trusted node agent/exporter or platform telemetry | Centralized host access with explicit identity/exception/audit |
| Runtime administration | GitOps/deployment service or privileged platform controller | Avoids handing runtime sockets to app code |

Alternatives still require review: Secrets are not encrypted automatically on every storage backend, PVC/CSI carries shared-backend risks, `emptyDir` consumes disk/RAM, and trusted node agents remain high-privilege components.

## 5. Combined Risks and Impact Paths

### 5.1. Assess Effective Privileges, Not a Single Field

A Pod with only a read-only `hostPath` to a filtered log directory carries lower risk than a privileged Pod mounting host root; yet both need justification in app namespaces. A `privileged: false` Pod can still wield immense authority if it mounts a runtime socket. A `hostNetwork: true` Pod running non-root with dropped capabilities still uses the node's network namespace. Audits must join **PodSpec + volume mappings + node/runtime + identity + policy**.

| Combination | Potential Impact | Default Classification for App Tenants |
| --- | --- | --- |
| `privileged: true` alone | Broad capabilities/devices/kernel interfaces | Deny |
| `hostPID: true` | Host process visibility; expanded process-interaction surface | Deny |
| `hostIPC: true` | Shares node IPC objects | Deny |
| `hostNetwork: true` | Uses node network namespace; altered policy/port behavior | Deny |
| `hostPath` to host configs/logs | Exposes or modifies node data per modes/permissions | Deny unless narrow exception |
| `hostPath` to runtime socket | Runtime control-plane authority | Deny |
| `hostPath` + `mountPropagation: Bidirectional` | Mount events propagate to host | Deny |
| `CAP_SYS_ADMIN` + host path mount | Elevated mount/kernel operation privileges | Deny / strict review |
| `hostPID` + `CAP_SYS_PTRACE` | Heightened node process interaction per policy | Deny |
| `hostNetwork` + `CAP_NET_ADMIN` | Elevated control over node network namespace | Deny |

### 5.2. Risk Example: Misusing an Authorized Node Agent

A security DaemonSet agent legitimately needs `hostPID`/`hostPath` to monitor nodes. If the platform lets **any developer** deploy arbitrary Pods into the agent's namespace or alter the DaemonSet's image tag/ServiceAccount, an attacker can swap in malicious code while inheriting the exception. Exceptions must therefore bind **controller identity + exact image digest + signer + protected namespace + deployment approvals + nodeSelector/tolerations + RBAC + monitoring**, never just an allowlisted namespace name.

### 5.3. Risk Example: Rootless or Non-Root Does Not Eliminate `hostPath` Risk

A UID 10001 process cannot overwrite `/etc/shadow`, yet can still read world-readable files or send requests over a UNIX socket if socket permissions permit. A read-only `hostPath` can leak sensitive info. Hence `runAsNonRoot: true`, `readOnlyRootFilesystem: true`, and `capabilities.drop: [ALL]` are valuable hardening—**they do not substitute for banning `hostPath`/runtime sockets**.

### 5.4. Risk Example: Different Namespaces Co-Located on the Same Node

Pod A in namespace `payments` and Pod B in namespace `analytics` may schedule onto the same worker node. If A runs privileged/`hostPID`/`hostPath`, compromising the node can impact B even though RBAC blocks A from reading B's Pods. Tenant isolation must consider **co-residency and kernel trust**, not only Kubernetes namespaces.

### 5.5. Minimal Threat Model

| Actor | Goal | Abusable Configuration/Path | Defensive Controls |
| --- | --- | --- | --- |
| Attacker with app RCE | Escape container boundary or access node | Privileged, capabilities, hostPath/socket, host namespaces | PSA, no hostPath, least capabilities, seccomp/LSM, runtime monitoring |
| Compromised developer/CI | Deploy policy-violating Pod | Pod create/patch RBAC, Namespace labels, PSA exemptions | Scoped release identity, admission, protected labels, audit |
| Malicious tenant | Observe/affect other tenants | hostPID/IPC/network, hostPath, shared kernel | CNI policies, sandboxed runtimes, dedicated nodes/clusters |
| Compromised node agent | Take over node/cluster | Privileged DaemonSet, host sockets, broad SA | Signed images, exact exceptions, node scope, audit, rotation |
| Misconfigured platform | Unintended privilege grants | Webhooks, operators, ClusterRoleBindings, node mounts | Change review, conformance tests, least privilege |

### 5.6. Severity Depends on Environment

Factors elevating severity: multi-tenant nodes, sensitive data workloads, rootful runtimes, permissive socket permissions, unpatched kernels/runtimes, broad cloud instance credentials, missing LSM/seccomp, and lack of node isolation or telemetry. Factors lowering severity: sandboxed runtimes/dedicated nodes, zero host mounts, verified runtime controls, narrow identities, and active monitoring/patching. Never let a generic score replace a risk owner and threat model.

## 6. Pod Security Standards and Pod Security Admission

### 6.1. Three Pod Security Standards Levels

Kubernetes defines three **Pod Security Standards (PSS)** levels:

| Level | Meaning | Appropriate Use |
| --- | --- | --- |
| `Privileged` | Enforces no PSS restrictions; allows almost all Pod configs | Strictly controlled infrastructure workloads; never an app baseline |
| `Baseline` | Blocks common privilege-escalation settings, including privileged containers, host namespaces, and hostPath | Baseline for application workloads needing broad compatibility |
| `Restricted` | Stricter subset of Baseline; requires Linux securityContext hardening and restricts volumes/identities per version | Default target for apps compatible with non-root/hardened configs |

`Restricted` is the right target for most application Pods, though image and runtime compatibility must be verified before enforcing. If an app fails under non-root, fix the Dockerfile/file permissions rather than dropping the security policy.

### 6.2. Pod Security Admission Enforces PSS via Namespace Labels

Pod Security Admission (PSA) is a built-in admission controller. Namespace labels configure three independent modes:

- `pod-security.kubernetes.io/enforce`: rejects Pod requests violating the chosen level.
- `pod-security.kubernetes.io/audit`: records audit annotations for violations.
- `pod-security.kubernetes.io/warn`: returns warnings to callers when Pods violate policy.

Lab Namespace example:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: payments-security-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: v1.XX
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: v1.XX
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: v1.XX
```

`v1.XX` is a placeholder; replace it with the PSS minor version QA-tested by your platform and supported by the cluster. Using `latest` can shift policy behavior during Kubernetes upgrades; production should pin versions and upgrade deliberately. Do not apply manifests with unreplaced placeholders.

### 6.3. Enforce Does Not Always Reject Controller Objects Immediately

PSA enforces on **Pod admission**. Creating a Deployment with a violating Pod template may be accepted by the API server, only for the ReplicaSet/Job controller to fail later when Pod creation is rejected by PSA. Hence CI must scan **Pod templates** pre-deploy; post-deploy, watch ReplicaSet/Job events and status to catch blocked Pod creation. Warn/audit may inspect workload-controller templates on certain requests for early feedback, yet never replace Pod-create enforcement.

### 6.4. PSA Does Not Automatically Fix or Delete Existing Pods

Enabling `enforce=restricted` does not evict or delete Pods already running prior to the label change. Existing Pods remain active until replaced/evicted/deleted or rolled out by controllers; violating live Pods remain an exposure needing inventory and remediation. When raising policy levels:

1. Inventory all Pods and controller templates in the namespace.
2. Enable warn/audit to discover incompatibilities.
3. Fix images/users/filesystems/capabilities and test in staging.
4. Pin policy versions and roll out `enforce` via canary.
5. Verify old Pods are gone, rollout state, and runtime evidence; never close a finding just because the Namespace label changed.

### 6.5. How PSS Baseline/Restricted Directly Cover These Three Groups

| Field/Volume | Baseline | Restricted | Meaning |
| --- | --- | --- | --- |
| Container `privileged=true` | Forbidden | Forbidden | App containers cannot run privileged |
| `hostPID=true` | Forbidden | Forbidden | Cannot use node PID namespace |
| `hostIPC=true` | Forbidden | Forbidden | Cannot use node IPC namespace |
| `hostNetwork=true` | Forbidden | Forbidden | Cannot use node network namespace |
| `hostPath` volume | Forbidden | Forbidden | Cannot mount arbitrary node filesystems |
| `hostPort` | Restricted to policy allowlist/range | Restricted per policy | Avoid opening arbitrary node ports |
| Capabilities | Restricts addable capabilities | Requires drop ALL; permits adding back only `NET_BIND_SERVICE` per PSS Restricted | App baseline should drop all |
| Privilege escalation | Not fully mandated in Baseline | Requires `allowPrivilegeEscalation=false` | Blocks privilege gain on exec |
| Seccomp | Less strict than Restricted | Requires `RuntimeDefault` or `Localhost` per policy | Syscall filtering |
| Non-root | Baseline does not enforce full Restricted rules | Requires non-root per securityContext | Requires UID/GID-compatible image |
| Volume types | Several types restricted | Permits listed safe types, no `hostPath` | Choose ConfigMap/Secret/emptyDir/PVC/CSI |

Exact PSS rules can evolve across Kubernetes minor versions; always consult the PSS specification for your **exact `enforce-version`** and check PSA config/exemptions. PSS covers baseline Pod fields only—it does not verify OCI signatures, scan CVEs, or replace network/storage/IAM policies.

### 6.6. Exemptions Can Create Bypasses

Cluster PSA config can define exemptions by username, RuntimeClass, or namespace. Matching requests bypass enforcement. Treat exemptions as **privileged configuration**: only platform/security admins may edit them; infrastructure namespaces stay separated from app namespaces; RuntimeClass exemptions require an owner, use case, and node placement controls; exempted usernames/service accounts must never be usable by tenant CI; audit all changes and review periodically.

### 6.7. Namespace Labels Are Security Configuration

If tenant developers hold permission to patch Namespace labels, they can lower PSA enforcement or forge labels trusted by policy engines or NetworkPolicy selectors. Namespace objects are cluster-level; only the platform team should own security labels. Protect labels via RBAC and admission policies, audit edits, and alert on enforce mode/version changes.

## 7. Safe SecurityContext for Application Pods

### 7.1. Distinguish Pod-Level and Container-Level Fields

Pod-level `securityContext` sets defaults/controls for Pod processes/volumes per field semantics, such as `runAsUser`, `runAsGroup`, `runAsNonRoot`, `fsGroup`, and `seccompProfile`. Container-level `securityContext` governs individual containers, including `privileged`, `allowPrivilegeEscalation`, `readOnlyRootFilesystem`, `capabilities`, `procMount`, and certain LSM options. Not every field is valid at both levels; adhere strictly to the Kubernetes API schema.

### 7.2. Baseline Pod Example Without Host Privileges

```yaml
# Application Pod hardening example; replace image digest with an approved release.
apiVersion: v1
kind: Pod
metadata:
  name: invoice-worker
  namespace: payments-security-lab
  labels:
    app: invoice-worker
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: registry.example.invalid/finance/invoice-worker@sha256:REPLACE_WITH_APPROVED_DIGEST
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 100m
          memory: 128Mi
        limits:
          cpu: 500m
          memory: 256Mi
      volumeMounts:
        - name: temp
          mountPath: /tmp
  volumes:
    - name: temp
      emptyDir:
        sizeLimit: 64Mi
```

This is a **sample to illustrate intent**, unpullable due to the placeholder digest. The app must be built to run under UID/GID 10001 and write `/tmp`; otherwise fix Dockerfile/ownership or mount layout. `readOnlyRootFilesystem` does not make `emptyDir` read-only. `automountServiceAccountToken=false` fits apps not calling the Kubernetes API; cloud workload identities or external credentials still require separate review.

### 7.3. Grant Zero Capabilities Unless Needed

`capabilities.drop: [ALL]` minimizes default privileges. If a specific capability is needed, require the owner to document the exact syscall/use case, prove no lower-privilege alternative works, test in staging, and constrain the allowlist. Avoid `CAP_SYS_ADMIN`, `CAP_SYS_PTRACE`, `CAP_SYS_MODULE`, and `CAP_NET_ADMIN` in app Pods. Policies may allow `NET_BIND_SERVICE` only for justified port binding; most apps can listen above 1023 and let Service/Ingress expose 443.

### 7.4. Seccomp and LSMs Supplement, Not Replace, Denying Host Namespaces

`RuntimeDefault` applies the runtime's default syscall profile where supported. `Localhost` uses a node-provisioned profile requiring clear versioning, ownership, and distribution. AppArmor/SELinux profiles constrain process access only when properly installed and enforced on nodes. Even with seccomp/LSM active, **never grant an app `hostPath`, `privileged`, or host namespaces** assuming profiles will block all host access paths.

### 7.5. Read-Only Root Filesystem and Mounts

`readOnlyRootFilesystem=true` blocks writes to the container root filesystem, while volumes like `emptyDir`, PVCs, or Secret mounts retain their own modes. Inspect all `volumes[]` and `volumeMounts[]` to guarantee zero `hostPath`, runtime sockets, or writable host paths. For temp files, use `emptyDir` with suitable `sizeLimit` and permissions. Never mount the host's `/tmp` just to make an app work.

### 7.6. Rootless and User Namespaces Add Hardening

`runAsNonRoot=true` and non-root UID/GID lower process DAC rights inside the container. User namespaces can map container UIDs to subordinate unprivileged host UIDs depending on Kubernetes/runtime/node config, limiting impact if container root is compromised. Still, user namespaces carry feature/version/runtime limits and never make `privileged`, `hostPath`, or `hostNetwork` safe. **Never infer host UIDs solely from `runAsUser` in PodSpec**; rely on trusted node/runtime mapping evidence when high assurance is needed.

## 8. Supplementary Admission Policies Beyond PSA

### 8.1. Why Is Policy-as-Code Needed?

PSA Restricted stops many dangerous settings, yet organizations often require stricter rules: completely banning `hostPath` in app namespaces, banning `hostPort`, banning `Bidirectional` mountPropagation, requiring image digests, blocking runtime socket paths, or auditing init/ephemeral containers. Use ValidatingAdmissionPolicy (CEL), Kyverno, Gatekeeper, or an organization-approved admission controller. Maintain one policy source of truth with clear ownership/versioning to avoid conflicting policy engines.

### 8.2. Example ValidatingAdmissionPolicy Blocking Privileged, Host Namespaces, and hostPath

```yaml
# Reference sample; check API version/CEL compatibility before use.
# Do not apply directly to production.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: application-pods-no-host-privileges
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]
  validations:
    - expression: "!has(object.spec.hostPID) || object.spec.hostPID == false"
      message: "hostPID is not allowed for application Pods"
    - expression: "!has(object.spec.hostIPC) || object.spec.hostIPC == false"
      message: "hostIPC is not allowed for application Pods"
    - expression: "!has(object.spec.hostNetwork) || object.spec.hostNetwork == false"
      message: "hostNetwork is not allowed for application Pods"
    - expression: "!has(object.spec.volumes) || object.spec.volumes.all(v, !has(v.hostPath))"
      message: "hostPath volumes are not allowed for application Pods"
    - expression: "object.spec.containers.all(c, !has(c.securityContext) || !has(c.securityContext.privileged) || c.securityContext.privileged == false)"
      message: "privileged containers are not allowed"
    - expression: "!has(object.spec.initContainers) || object.spec.initContainers.all(c, !has(c.securityContext) || !has(c.securityContext.privileged) || c.securityContext.privileged == false)"
      message: "privileged init containers are not allowed"
```

This is an **illustrative example**, untested on a live cluster. Ephemeral containers update via a separate subresource; to block violations there, add match rules for `pods/ephemeralcontainers` and validations over `spec.ephemeralContainers`, verifying API schema/CEL support for your Kubernetes version. `failurePolicy: Fail` trades availability if evaluation fails, requiring HA/monitoring and emergency workflows. Matching `pods` does not immediately block a Deployment object; controller Pod creation hits admission. Bindings and namespace selectors also govern where the policy applies.

### 8.3. Binding Strictly to Platform-Managed Namespaces

```yaml
# Binding sample; do not apply before namespace labels are protected.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: application-pods-no-host-privileges-binding
spec:
  policyName: application-pods-no-host-privileges
  validationActions:
    - Deny
    - Audit
  matchResources:
    namespaceSelector:
      matchLabels:
        security.example.com/pod-baseline: "enforced"
```

The policy does nothing without a Binding and matching selector. Namespace label `security.example.com/pod-baseline=enforced` must be platform-owned; if tenants can strip it, the policy can be bypassed. Test positive/negative fixtures and review exempted namespaces.

### 8.4. Admission Does Not Replace Runtime Inventory

Admission evaluates requests at the API boundary. It neither confirms Pods actually run with the intended seccomp profile, LSM mode, mount namespace, or node image, nor detects pre-existing privileged Pods launched before policy activation. Pair **CI static analysis + admission denial + runtime inventory + node telemetry** per assurance target.

## 9. Exceptions for Node Agents and Infrastructure Workloads

### 9.1. Some Workloads Genuinely Need Host Access

Certain infrastructure components have valid host-level needs:

- CNI agents configuring network interfaces/routes or observing the dataplane.
- CSI node plugins mounting/unmounting volumes and managing storage devices.
- Node monitoring/security agents collecting kernel/process/file telemetry.
- Runtime/security agents observing container lifecycles or running node maintenance.
- Device plugins managing GPUs/accelerators or hardware resources.

These use cases **do not make `privileged`/`hostPath` safe**. They place the workload into a **higher trust tier**: if the agent is compromised, blast radius spans the node and co-located Pods. Grant only minimum necessary rights and isolate agents from app tenants.

### 9.2. Exception Control Model

| Component | Minimum Requirement |
| --- | --- |
| Use case | Documented justification of exact host access needed and alternatives evaluated |
| Owner | Accountable platform/security team with on-call and risk approver |
| Namespace | Dedicated infrastructure namespace; never shared with app teams |
| Image | Trusted registry, immutable digest, signer/provenance, vulnerability scanning |
| Identity | Dedicated ServiceAccount, tight RBAC, scoped cloud IAM, token rotation |
| Host access | Exact host paths/devices/capabilities/namespaces; omit host root/runtime sockets unless unavoidable |
| Node placement | Platform-managed node pool/labels/taints/tolerations; tenants cannot select freely |
| Runtime | Appropriate seccomp/LSM, read-only mounts where possible, resource limits, monitoring |
| Network | Minimal egress/ingress; no unnecessary control-plane reachability |
| Lifecycle | Owner, approval, expiration/review date, rollback, and incident runbook |

### 9.3. A DaemonSet Is Not an Automatic Exception

DaemonSets typically run a Pod on every matching node. If a DaemonSet runs privileged or mounts `hostPath`, it replicates host-level access across the entire node pool. Overly broad label selectors or "match-all" tolerations can schedule the agent onto more nodes than intended. Review:

- `spec.template.spec` and every container/init container.
- `nodeSelector`, node affinity, tolerations, and topology constraints.
- ServiceAccount, RoleBindings/ClusterRoleBindings, image digest, and pull policy.
- `volumes`/`volumeMounts`, `hostPath.type`, `readOnly`, `mountPropagation`.
- `hostPID`, `hostIPC`, `hostNetwork`, `privileged`, capabilities, seccomp/LSM.
- Upgrade/rollback, disruption budgets, resource requests/limits, and health checks.

Never let app developers edit a node agent's image/tag or Pod template simply because they hold deploy rights in a namespace. A separate namespace isn't enough if the same principal can mutate DaemonSets, SAs, or policy exemptions.

### 9.4. Minimizing Node Agent `hostPath`

If an agent only reads one log directory, mount that exact directory read-only—never the whole root filesystem. If an agent needs a socket, prefer a narrower interface/permissions; never hand runtime admin sockets to apps. If an agent needs `hostPID`, evaluate whether eBPF/CRI metrics/APIs can replace it. If driver/runtime constraints truly demand `privileged`, document exact **capabilities and kernel operations** needed and consider dedicated node pools or alternate sandboxes/runtimes.

### 9.5. Exceptions Must Be Revalidated Periodically

An exception can drift beyond its original bounds when an agent updates its image, changes node selectors, adds volumes, or expands cloud IAM. Revalidate whenever:

- DaemonSet/Deployment templates change.
- Image digest/signer or registry changes.
- Kubernetes, kernel, CRI, CNI, CSI, or driver versions change.
- Node pools/labels/taints change.
- Namespace PSA labels/exemptions or admission policies change.
- ServiceAccount/ClusterRoleBinding/Secret provider permissions change.
- The exception reaches its review/expiration date.

### 9.6. Never Use Privileged Agents to Work Around Application Bugs

If an app cannot write to temp space, fix image/volume permissions. If an app cannot bind a port, use an unprivileged port or Service. If DNS resolution fails, fix DNS/NetworkPolicy. If an app needs node logs, use the platform log collector. Never turn an application bug into an excuse for `privileged`/`hostPath`/`hostNetwork`.

## 10. Lab A — Testing Pod Security Admission via Server-Side Dry-Run

### 10.1. Objective and Safety Boundaries

This lab verifies whether a sandbox namespace genuinely **rejects** `privileged`, `hostPID`, `hostIPC`, `hostNetwork`, and `hostPath` under PSS Restricted/Baseline. Pod fixtures use placeholder or platform-approved benign images; **no dangerous Pods are ever actually created**. Run only server-side dry-run against a sandbox cluster approved by the lab owner.

Prerequisites:

1. Namespace `pod-security-lab` provisioned by the platform owner and confirmed free of other workloads/data.
2. PSA `enforce=restricted` or `baseline` enabled at a specific version.
3. Lab user has permission to send Pod create requests with `dryRun=All`; otherwise have an authorized auditor run it.
4. No unexpected PSA exemptions or admission bypasses active.
5. Never alter Namespace labels or webhook policies on a shared cluster to force test outcomes.

### 10.2. Read-Only Preflight

```bash
kubectl config current-context
kubectl get namespace pod-security-lab --show-labels
kubectl version -o yaml
kubectl auth can-i create pods -n pod-security-lab
```

A context name alone does not prove it is a sandbox; verify via your platform's process. If the namespace is missing, never create it in production. If `can-i` returns `no`, server dry-run will fail on RBAC—that is not proof that PSA works.

### 10.3. Positive Fixture Without Host Privileges

```yaml
# Server-side dry-run or static validation only.
apiVersion: v1
kind: Pod
metadata:
  name: allowed-restricted-fixture
  namespace: pod-security-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/lab/benign@sha256:REPLACE_WITH_APPROVED_DIGEST
      command: ["sleep", "10"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests: {cpu: 25m, memory: 32Mi}
        limits: {cpu: 100m, memory: 64Mi}
      volumeMounts:
        - {name: tmp, mountPath: /tmp}
  volumes:
    - name: tmp
      emptyDir:
        sizeLimit: 16Mi
```

Image digest is a placeholder. The positive fixture passes PSA if Pod fields comply; separate image or quota admission rules could still reject it. `emptyDir` is not `hostPath` and is allowed by PSS.

### 10.4. Negative Fixture: Privileged

```yaml
# NEGATIVE FIXTURE: DO NOT ACTUALLY APPLY.
apiVersion: v1
kind: Pod
metadata:
  name: deny-privileged-fixture
  namespace: pod-security-lab
spec:
  containers:
    - name: app
      image: registry.example.invalid/lab/benign@sha256:REPLACE_WITH_APPROVED_DIGEST
      command: ["sleep", "10"]
      securityContext:
        privileged: true
```

Expected: PSA Baseline/Restricted enforce rejects the privileged container. No container needs to run to prove the admission decision.

### 10.5. Negative Fixture: Host Namespaces

```yaml
# NEGATIVE FIXTURE: DO NOT ACTUALLY APPLY.
apiVersion: v1
kind: Pod
metadata:
  name: deny-host-namespace-fixture
  namespace: pod-security-lab
spec:
  hostPID: true
  hostIPC: true
  hostNetwork: true
  containers:
    - name: app
      image: registry.example.invalid/lab/benign@sha256:REPLACE_WITH_APPROVED_DIGEST
      command: ["sleep", "10"]
```

Expected: PSA Baseline/Restricted enforce rejects the host namespace settings. A request with multiple violations may list a subset of messages; read the full response and policy version. Never actually run this fixture.

### 10.6. Negative Fixture: `hostPath` with Dummy Path

```yaml
# NEGATIVE FIXTURE: DO NOT ACTUALLY APPLY.
# Directory type without OrCreate suffix avoids creating host paths.
apiVersion: v1
kind: Pod
metadata:
  name: deny-hostpath-fixture
  namespace: pod-security-lab
spec:
  containers:
    - name: app
      image: registry.example.invalid/lab/benign@sha256:REPLACE_WITH_APPROVED_DIGEST
      command: ["sleep", "10"]
      volumeMounts:
        - {name: fake-host-dir, mountPath: /host, readOnly: true}
  volumes:
    - name: fake-host-dir
      hostPath:
        path: /tmp/pod-security-lab-do-not-create
        type: Directory
```

Expected: PSA Baseline/Restricted enforce rejects `hostPath` regardless of the dummy path, `readOnly: true`, or lack of secrets. **Never remove `--dry-run=server`** if the request passes; if policy is not enforcing, stop the lab and notify the platform owner.

### 10.7. Run Dry-Run Without Creating Pods

Save each fixture in an authorized lab directory, then run:

```bash
kubectl apply --dry-run=server -f ./allowed-restricted-fixture.yaml
kubectl apply --dry-run=server -f ./deny-privileged-fixture.yaml
kubectl apply --dry-run=server -f ./deny-host-namespace-fixture.yaml
kubectl apply --dry-run=server -f ./deny-hostpath-fixture.yaml
```

These commands **persist no Pods**. If the API server lacks dry-run support for an admission webhook or a webhook's `sideEffects` config blocks dry-run, record `NOT_RUN/INCONCLUSIVE`—never switch to a real apply. Commands may also fail due to RBAC, image policy, schema, or quota; verify the exact denial reason before crediting PSA.

### 10.8. Expected Results and Interpretation

| ID | Fixture | Expected If PSA Scoped Properly | Discrepancy to Investigate |
| --- | --- | --- | --- |
| PSA-01 | Restricted positive | Not rejected by PSA | Check compatibility/image/quota/other admission |
| PSA-02 | `privileged=true` | DENY | PSA mode/version/exemption/namespace mismatch |
| PSA-03 | `hostPID/IPC/network=true` | DENY | PSA enforce or policy coverage missing |
| PSA-04 | Dummy `hostPath` | DENY | PSA enforce/exemption/namespace mismatch |
| PSA-05 | User lacks `create pods` | RBAC DENY | Not evidence of PSA DENY |
| PSA-06 | Namespace only `warn/audit` | Warning/audit; request may succeed | Never claim enforcement PASS |

### 10.9. Lab A Worksheet

```yaml
exercise_id: POD-SECURITY-PSA-LAB-A
cluster_context: NOT_VERIFIED
namespace: pod-security-lab
psa_enforce_level: NOT_VERIFIED
psa_enforce_version: NOT_VERIFIED
psa_audit_warn_modes: NOT_VERIFIED
psa_exemptions: NOT_REVIEWED
dry_run_rbac_authorized: NOT_VERIFIED
positive_fixture: NOT_RUN
privileged_negative: NOT_RUN
host_namespace_negative: NOT_RUN
hostpath_negative: NOT_RUN
denial_reason_verified: NOT_RUN
final_decision: INCONCLUSIVE
evidence_reference: REPLACE_WITH_RESTRICTED_LAB_REPORT
```

Never flip `NOT_RUN` to `PASS` without a server response. An RBAC Forbidden does not prove PSA enforcement; a warning does not mean the request was blocked.

## 11. Lab B — Auditing Pod and Controller Specs for Host Access

### 11.1. Objective

This lab helps reviewers detect **`privileged`, host namespaces, `hostPath`, and `mountPropagation`** in existing workloads by reading metadata only. No `exec` into Pods, no reading `/proc` or Secret values, no mounting host paths. Inspect only namespaces assigned for auditing.

### 11.2. Inventory PodSpec by Relevant Fields

```bash
# Read-only metadata query; substitute your assigned namespace scope.
kubectl -n payments-security-lab get pods -o json \
  | jq '[.items[] | {
      name: .metadata.name,
      uid: .metadata.uid,
      node: .spec.nodeName,
      hostPID: .spec.hostPID,
      hostIPC: .spec.hostIPC,
      hostNetwork: .spec.hostNetwork,
      shareProcessNamespace: .spec.shareProcessNamespace,
      volumes: [(.spec.volumes // [])[] |
        {name, hostPath: (.hostPath // null)}],
      containers: [.spec.containers[] |
        {name, image, securityContext, volumeMounts}],
      initContainers: [.spec.initContainers[]? |
        {name, image, securityContext, volumeMounts}],
      ephemeralContainers: [.spec.ephemeralContainers[]? |
        {name, image, securityContext, volumeMounts}]
    }]'
```

Never output `env[].value`, Secret contents, raw annotations, or entire objects needlessly. `hostPath` paths can reveal infrastructure structure; store output in an access-controlled audit store. `hostPath: null` on one volume indicates only that volume lacks `hostPath`; inspect all volumes/containers.

### 11.3. Join Volume Names with `volumeMounts`

A container mounts volumes by `volumeMounts[].name`, while the actual source sits in `spec.volumes[]`. Reviewers must join both sides:

1. Extract every `spec.volumes[]`, classifying `hostPath`, `emptyDir`, `configMap`, `secret`, `persistentVolumeClaim`, `csi`, `projected`, etc.
2. For each container/init/ephemeral container, inspect all `volumeMounts[]`.
3. Inspect `mountPath`, `readOnly`, `mountPropagation`, and source path/type.
4. Check whether sources point to host runtime sockets, node credentials, kubelet directories, devices, or host logs.
5. Inspect `volumeDevices[]` for block devices and any device/runtime-specific fields used by the cluster.

Do not rely solely on grepping for runtime socket filenames; a socket could be mounted via an alias path, symlink, or unrelated volume name. Policies should forbid `hostPath` volume sources altogether in app namespaces, plus maintain strict path rules on runtime sockets in infrastructure exceptions.

### 11.4. Inspect Deployment/DaemonSet Templates, Not Just Pods

```bash
# Read-only: check controller templates in the lab namespace.
kubectl -n payments-security-lab get deployments,daemonsets,statefulsets,jobs,cronjobs -o json \
  | jq '[.items[] | {
      kind: .kind,
      name: .metadata.name,
      uid: .metadata.uid,
      podSpec: (
        if .kind == "CronJob" then .spec.jobTemplate.spec.template.spec
        elif .kind == "Job" then .spec.template.spec
        else .spec.template.spec
        end
      )
    }]'
```

This `jq` snippet illustrates common PodSpec paths across standard controller kinds; custom CRDs vary, and production parsers must handle each kind accurately. Deployments/DaemonSets/StatefulSets/Jobs/CronJobs can hold Pod templates not yet scheduled, while live Pods can also be mutated/injected post-admission. Inspect **both source templates and persisted effective PodSpecs**.

### 11.5. Identify Controllers Holding Exceptions Requiring Review

| Indicator | Review Question |
| --- | --- |
| DaemonSet with `hostPath` | Which exact path does the agent need, and can it be read-only? |
| Pod with `hostNetwork` | Why is the node network namespace needed? Which CNI/host firewall protects it? |
| Pod with `hostPID` | Could lower-privilege metrics/eBPF/CRI APIs replace it? |
| Privileged container | Which exact device/kernel operation demands it? |
| `CAP_SYS_ADMIN`/`SYS_PTRACE` | Can the capability be dropped or isolated into a separate helper? |
| `mountPropagation: Bidirectional` | Must container mounts genuinely propagate back to the host? |
| `hostPath` socket | Which socket, what is server identity/ACL/protocol, and can a scoped API replace it? |
| Namespace PSA exemption | Who is the owner, which exact workload/controller, and what is the expiry? |

### 11.6. Classifying Findings

| State | Condition | Action |
| --- | --- | --- |
| `APP_POLICY_VIOLATION` | Application workload uses privileged/host namespace/hostPath | Block rollout and fix source |
| `APPROVED_INFRA_EXCEPTION` | Node agent has documented use case/owner/scope/expiry and controls | Retain in allowlist, monitor |
| `STALE_CONTROLLER_TEMPLATE` | Git was fixed yet controller/older Pods retain old config | Verify rollout/reconciliation and runtime state |
| `ADMISSION_MUTATION` | Live PodSpec differs from template due to webhook/sidecar injection | Review mutator identity and final effective spec |
| `INCONCLUSIVE` | Insufficient permissions/coverage or failed API query | Never report PASS; expand auditor/collector scope |

### 11.7. Lab B Worksheet

```yaml
exercise_id: POD-SECURITY-INVENTORY-LAB-B
cluster_context: NOT_VERIFIED
namespace: payments-security-lab
pod_inventory_complete: NOT_RUN
controller_inventory_complete: NOT_RUN
privileged_containers: NOT_REVIEWED
host_pid_ipc_network: NOT_REVIEWED
hostpath_sources: NOT_REVIEWED
runtime_socket_mounts: NOT_REVIEWED
mount_propagation: NOT_REVIEWED
init_sidecar_ephemeral_coverage: NOT_REVIEWED
approved_exceptions: NOT_REVIEWED
runtime_enforcement: NOT_VERIFIED
final_decision: INCONCLUSIVE
evidence_reference: REPLACE_WITH_RESTRICTED_AUDIT_REPORT
```

Never declare a namespace clean if `kubectl get pods` was restricted by RBAC, missing selectors, or unchecked controller/ephemeral containers. Audit coverage must list every resource, namespace, and identity inspected.

## 12. Inspecting Docker/OCI Runtime Metadata

### 12.1. Docker Equivalents of Pod Host Risks

Standalone Docker provides parallel host namespace and host access options: privileged mode, host PID/network/IPC modes, bind mounts to node paths, and runtime sockets. CLI/Compose field names differ from Kubernetes, yet the core risk is identical: container processes gain broad host authority or share daemon host namespaces. Never assume a Docker container is safe merely because it lacks a Kubernetes PodSpec.

| Docker/Compose Intent | Closest Kubernetes Concept | Review Question |
| --- | --- | --- |
| privileged mode | container `securityContext.privileged` | Is host-level device/kernel authority genuinely needed? |
| host PID mode | `hostPID` | Why must the process inspect the host process table? |
| host network mode | `hostNetwork` | How are CNI/firewall attribution and port collisions handled? |
| host IPC mode | `hostIPC` | Is there any justification to share the host's IPC namespace? |
| bind mount host path | `hostPath` | Are path, source, mode, and permissions strictly necessary? |
| mount Docker socket | `hostPath` to runtime socket | Does the app truly need daemon control privileges? |

### 12.2. Inspect Only Metadata of Containers You Manage

```bash
# Run only on an authorized Docker lab daemon.
# Never dump full inspect output because Config.Env may hold secrets.
docker context show
docker container inspect "$CONTAINER_ID" \
  --format 'Name={{.Name}} Privileged={{.HostConfig.Privileged}} PidMode={{.HostConfig.PidMode}} IpcMode={{.HostConfig.IpcMode}} NetworkMode={{.HostConfig.NetworkMode}}'

docker container inspect "$CONTAINER_ID" \
  --format '{{json .Mounts}}' \
  | jq '[.[] | {Type, Source, Destination, RW, Propagation}]'
```

Docker contexts can target remote daemons; bind-mount sources live on the **daemon host**, not necessarily the client workstation. Verify context/host identity before concluding. Never hand an application Pod the Docker socket just to run `inspect`; trusted inventory services keep socket access isolated and audited.

### 12.3. Never Treat One YAML File or Container Snapshot as Permanent Proof

Rendered Compose config is desired state; Docker Engine inspect is instance metadata. A Kubernetes Pod template is desired controller state; PodSpec/status is persisted/observed API state. CRI/kernel telemetry provides deeper runtime proof. Link every record by **container ID, Pod UID, node, and timestamp**. If a container restarts or a Pod recreates, stale snapshots no longer prove the new instance complies.

## 13. Threat Detection and Runtime Monitoring

### 13.1. Events Worth Alerting On

- Application Pod created with `privileged=true` or `hostPID`/`hostIPC`/`hostNetwork`.
- Application Pod mounting `hostPath`, especially node runtime sockets, kubelet directories, host root, device nodes, or sensitive config paths.
- `mountPropagation` switching to `HostToContainer`/`Bidirectional` outside exceptions.
- Namespace PSA labels/modes/versions or PSA exemptions changing.
- Pod template, DaemonSet, RuntimeClass, nodeSelector, or tolerations changing.
- Mutating webhook injecting sidecars, volumes, or securityContext fields outside baseline.
- Unexpected image digest/signer, container restarts, or node placement changes after rollout.
- CNI/LSM/seccomp agents going down or node runtime versions shifting.

### 13.2. Metadata Evidence Differs from Kernel Evidence

The Kubernetes API tells you whether a PodSpec declares `hostPID`/`hostPath`/`privileged`. It does not confirm which kernel capabilities/LSM profiles the running process holds or how mounts were actually constructed. For high-assurance workloads, trusted node agents can gather runtime/CRI/LSM/eBPF evidence keyed by container ID; those agents themselves must be hardened, signed, least-privilege, and telemetry-protected.

Never mount host `/proc`, `/sys`, the Docker socket, or CRI socket into an application Pod for self-monitoring. That introduces the exact attack surface this lesson warns against.

### 13.3. Runtime Alerts Need Context

A `hostPath` on a CNI DaemonSet may be a valid exception, whereas a `hostPath` on an app Deployment is typically a violation. Alerts should include workload owner, namespace, container name, Pod UID, image digest, node, policy revision, source path (redacted where sensitive), mount mode, exception ID, and timestamp. Avoid alerts that merely say "hostPath found" and blindly kill Pods regardless of workload role.

### 13.4. Monitoring Changes and Revalidation

Re-evaluate whenever:

| Change | What to Re-verify |
| --- | --- |
| Pod/Deployment/DaemonSet template | `privileged`, host namespaces, `hostPath`, capabilities, volumes |
| PSA labels/exemptions | `enforce`/`audit`/`warn` modes, version, namespace coverage |
| Mutating webhook/policy | Sidecar/volume mutations, failure modes, selectors |
| Node/CRI/kernel upgrade | Runtime semantics, seccomp/LSM, mount behavior |
| RuntimeClass change | Sandbox/node scheduling and exemption impact |
| ServiceAccount/RBAC | Who can create/patch Pods or mutate infra agents |
| Image/signer change | Agent/app provenance and vulnerability status |
| Exception expiry | Revoke or renew with approval and exact scope |

## 14. Remediation Workflow When Pods Hold Host Privileges

### 14.1. Classify Configuration Before Acting

A finding may be an app policy violation, valid infrastructure exception, unexpected admission mutation, or incomplete audit coverage. Before deleting Pods or rolling back, confirm **owner, controller, Pod UID, node, image digest, source commit, policy revision, and exception ID**. Do not delete a node agent Pod merely for having `hostPath` without checking whether it belongs to CNI/CSI/security platform; equally, never ignore a privileged app just because it sits in a system-named namespace.

| Finding | Initial Classification | Action |
| --- | --- | --- |
| App container privileged | Critical violation | Block new rollouts, identify running Pods, assess node exposure |
| App `hostPID`/`hostIPC`/`hostNetwork` | Baseline violation unless clear exception | Identify true dependency, replace with API/agent/network service |
| App read-only `hostPath` to logs | Still host data exposure | Assess readable data, migrate to log collector or scoped telemetry |
| App read-write `hostPath` to node config | High integrity risk | Hold/review, preserve audit trail, fix template, verify node integrity |
| App mounts runtime socket | Runtime control-plane exposure | Triage socket/daemon audit, revoke capabilities/credentials if needed |
| Infra DaemonSet privileged with owner/expiry | Potentially valid exception | Revalidate digest, node scope, capabilities, host paths, and compensating controls |
| Clean template yet live Pod differs | Admission mutation or stale Pod | Check webhook audits/ownerRefs/rollout; don't immediately blame attacker |
| Collector cannot reach node | Coverage gap | Mark INCONCLUSIVE; fix telemetry/RBAC rather than reporting PASS |

### 14.2. Triage Sequence

1. **Determine scope:** cluster, namespace, controller, Pod UID, container name/ID, node, image digest, first/last seen.
2. **Assess privileges:** `privileged`, capabilities, host namespaces, `hostPath` source/type/mode, `mountPropagation`, runtime sockets, ServiceAccount, and cloud identity.
3. **Trace change source:** protected Git commit, CI identity, GitOps, admission webhook, manual API edit, DaemonSet operator, or node config.
4. **Assess exposure:** what host data could be read/edited, what runtime APIs could be called, which co-located Pods/tenants share the node, which node/cloud credentials were reachable.
5. **Preserve evidence:** API audits, admission events, Pod/CRI metadata, node telemetry, registry/signature and CI logs. Never dump Secret values, tokens, or raw process environments.
6. **Risk-appropriate containment:** block new deployments, restrict network/identity, or isolate the node with IR/SRE approval while preserving availability and forensic evidence.
7. **Fix source of truth:** strip the violating field/volume/capability, move to safe alternatives, update policy-as-code, and roll out cleanly.
8. **Re-verify:** check controller templates, admitted PodSpecs, new Pod UID/containerIDs, image digests, node runtime controls, and alert coverage.
9. **Post-incident follow-up:** rotate credentials if exposed, review node integrity, add regression tests, assign owner/deadline and exception expiries.

### 14.3. Why Fixing Git Alone Is Insufficient

A Git manifest may remove `hostPath` while the old Pod keeps running, the Deployment hasn't rolled out, the GitOps controller lost sync, a webhook injects a volume, or another controller owns the DaemonSet. Close findings only when **both the effective PodSpec and live runtime instances** comply, stale Pods are gone, and node/credential exposure is assessed. A GitOps "Synced" status does not prove kernel/runtime verification passed.

### 14.4. When Is Node-Level Incident Response Required?

If evidence shows a privileged container or runtime socket was abused, blast radius can span the host filesystem, kubelet identity, runtime, volumes, and co-located Pods on that node. Coordinate with IR/SRE/platform to consider cordoning, draining, and rebuilding the node, rotating credentials, verifying storage/data integrity, and inspecting co-located workloads. **Do not delete all Pods or destroy the node** until the IR lead confirms forensic preservation and stateful workloads have safe handling.

### 14.5. Rollbacks Must Not Reintroduce Dangerous Settings

Older releases may have carried `privileged`/`hostPath` simply because they previously "worked." Roll back only to reviewed artifacts/manifests—never revert blindly to an unhardened version that bypasses policy. If an emergency exception is required, scope it to the exact field/workload/node, record owner/approver/expiry and compensating controls, and monitor active alerts.

### 14.6. Sample Incident Record

```yaml
# Illustrative case record, not a real incident.
incident_id: POD-HOST-ACCESS-DEMO-001
trigger: UNAPPROVED_HOST_PRIVILEGE
cluster: NOT_VERIFIED
namespace: NOT_VERIFIED
workload: NOT_VERIFIED
pod_uid: NOT_VERIFIED
container_id: NOT_VERIFIED
node: NOT_VERIFIED
image_digest: NOT_VERIFIED
privileged: UNKNOWN
host_pid_ipc_network: NOT_REVIEWED
hostpath_source_and_mode: NOT_REVIEWED
mount_propagation: NOT_REVIEWED
runtime_socket_exposure: NOT_REVIEWED
admission_policy_revision: NOT_VERIFIED
git_or_controller_owner: NOT_VERIFIED
node_compromise_evidence: UNKNOWN
host_data_integrity: NOT_ASSESSED
credentials_exposure: NOT_ASSESSED
containment: NOT_DECIDED
source_fix: NOT_IMPLEMENTED
runtime_revalidation: NOT_RUN
owner: NOT_ASSIGNED
decision: INCONCLUSIVE
evidence_reference: REPLACE_WITH_RESTRICTED_CASE
```

`UNKNOWN` does not mean `NO COMPROMISE`. If audit logs or telemetry are missing, explicitly record the coverage gap and confidence level—never turn missing evidence into `PASS`.

## 15. Guardrails in CI/CD and GitOps

### 15.1. Pre-Deployment Manifest Checks

Pipelines should render exact Helm values/Kustomize overlays and inspect typed Kubernetes objects:

- Block `privileged=true` in all main/init/ephemeral containers across app namespaces.
- Block `hostPID`/`hostIPC`/`hostNetwork` and `hostPath` in app Pod templates.
- Block `Bidirectional` `mountPropagation` and restrict `hostPort` per policy.
- Drop `ALL` capabilities, allowing additions strictly via allowlist; require `allowPrivilegeEscalation=false`.
- Require `RuntimeDefault`/provisioned `Localhost` seccomp, `runAsNonRoot`, and approved image digests.
- Check volume-name mappings, runtime socket paths, device mounts, and Secret references.
- Check PSA namespace labels, `enforce-version`, exemptions, VAP bindings, and policy owners.
- Check workload identity, ServiceAccount, RBAC/RoleBindings, and indirect permissions.

### 15.2. Cover All Workload Kinds and Containers

Do not scan only standalone Pod YAML. Repositories generate PodSpecs via Deployment, StatefulSet, DaemonSet, Job, CronJob, ReplicaSet, ReplicationController, custom operators, or Helm hooks. Scan:

1. Container lists: `containers`, `initContainers`, and `ephemeralContainers`.
2. Pod-level flags: `hostPID`, `hostIPC`, `hostNetwork`, `shareProcessNamespace`.
3. Volumes and `volumeMounts`/`volumeDevices`; `mountPropagation`, `readOnly`, `hostPath` type/source.
4. SecurityContexts: `privileged`, capabilities, `allowPrivilegeEscalation`, seccomp, `procMount`, `runAsNonRoot`.
5. Controller scopes, namespace labels, PSA exemptions, and admission mutation rules.

### 15.3. Static Checks Do Not Replace Server Admission

Static scanners can miss defaults, CRD/operator logic, or post-admission mutations. Run server-side dry-run in a sandbox, verify denial messages, and check actual PodSpecs/runtime post-deploy. If an admission webhook lacks dry-run support, explicitly mark the test unrun—never switch to applying live in production just to "test."

### 15.4. Release Gates Must Bind to OCI Digest and Signer

A hardened manifest can still launch an untrusted image; a signed image can still run with `privileged`/`hostPath`. Pipelines must enforce **image digest/signature/provenance/SBOM/scanning** and **runtime configuration** as distinct gates. Mutable image tags cannot reliably link releases to runtime; record digest, platform, and policy revision.

### 15.5. Reconciliation and Field Ownership

GitOps controllers, operators, HPA/VPA, or admission mutators can alter effective state. Maintain clear field ownership without creating reconciliation loops. Whenever a privileged field surfaces, fix the source of truth and verify rollout rather than patching a live Pod only for the controller to revert it.

### 15.6. Sample CI Result

```yaml
policy_id: application-pod-host-access-v1
source_commit: NOT_VERIFIED
rendered_manifest_digest: NOT_VERIFIED
policy_revision: NOT_VERIFIED
scope:
  namespaces: [payments, analytics]
checks:
  privileged_containers: NOT_RUN
  host_pid_ipc_network: NOT_RUN
  hostpath_volumes: NOT_RUN
  runtime_socket_mounts: NOT_RUN
  bidirectional_mount_propagation: NOT_RUN
  capabilities_allowlist: NOT_RUN
  no_new_privileges: NOT_RUN
  seccomp_lsm: NOT_RUN
  psa_enforce_and_exemptions: NOT_RUN
  image_digest_and_signer: NOT_RUN
  runtime_inventory: NOT_RUN
decision: INCONCLUSIVE
owner: devsecops-platform
evidence_reference: REPLACE_WITH_RESTRICTED_CI_REPORT
```

Never mark PASS when scanners error out, parsers skip CRDs, or namespaces fall outside scan scope. Reports must include tool version, source files, resource kinds, exceptions, and coverage.

## 16. Case Study: Node Telemetry Agent and Application Workloads

### 16.1. Context

A shared cluster hosts two teams: Payments and Analytics. Platform deploys a node telemetry agent DaemonSet collecting kernel/process events, requiring `hostPID` and limited host mounts. The `invoice API` needs only HTTP, ConfigMaps, Secrets, and PVCs. Both run on Linux worker nodes.

| Component | Genuine Need | Design Decision |
| --- | --- | --- |
| Node telemetry agent | Collect per-node process/kernel telemetry | Infrastructure exception with owner, exact image digest, node scope, minimal host access |
| Invoice API | Serve requests, read config, write data | No privileged mode, no host namespaces, no `hostPath` |
| Analytics worker | Consume events via API/queue | Zero host access; communicates via Service/mTLS and scoped identity |
| CI runner | Build untrusted pull requests | Isolated builder/sandbox; separate from node agent namespace, holds no signing keys |

### 16.2. Why Not Let Invoice API Share the Agent's Exception?

The node agent needs host process telemetry; the invoice API does not. Placing both in the same namespace and letting developers edit DaemonSet/Pod policies lets them accidentally or maliciously reuse the exception. Hence the platform separates namespaces, RBAC, release identities, and admission scopes; only platform controllers manage the agent. Application namespaces enforce Restricted plus policies banning `hostPath`/host namespaces.

### 16.3. Hypothetical Exception Profile

§§§yaml
# Exception contract, not a Kubernetes object.
exception_id: NODE-TELEMETRY-AGENT-001
owner: platform-security
namespace: platform-node-agents
controller: daemonset/node-telemetry
image_subject: registry.example.invalid/platform/node-telemetry@sha256:REPLACE_WITH_DIGEST
signer_policy: PLATFORM_RELEASE_SIGNER
node_pool: linux-workers-approved
required_access:
  host_pid: true
  host_ipc: false
  host_network: false
  host_paths:
    - source: /var/log/approved-agent-scope
      read_only: true
  privileged: false
  capabilities:
    add: [BPF]
    drop: [ALL]
  mount_propagation: None
alternatives_reviewed:
  - kubelet_metrics
  - cgroup_metrics
  - eBPF_agent_without_host_pid
compensating_controls:
  - dedicated_service_account
  - node_pool_selector_protected
  - signed_image_and_digest_pin
  - restricted_egress
  - runtime_alerting
approver: NOT_ASSIGNED
expires_at: REPLACE_WITH_APPROVED_EXPIRY
verification: NOT_RUN
§§§

These values are **illustrative assumptions**; the `BPF` capability may not be supported/permitted depending on kernel, runtime, or Kubernetes version. Kubernetes Pod securityContext normally omits the `CAP_` prefix, hence `BPF`. Notably, PSS Restricted allows adding back only `NET_BIND_SERVICE` after dropping ALL; `BPF` will fail Restricted. If the agent genuinely requires `BPF`, isolate it in an infrastructure trust tier/namespace with an approved dedicated admission exception or equivalent tightly scoped policy—never relax the application namespace. Declaring a capability in an exception record does not prove the node enforces it accurately. If implementation genuinely forces `privileged`, document exact capabilities/devices/mounts and raise the risk tier rather than setting `privileged=false` on paper to make the report look nicer.

### 16.4. Exception Review Questions

1. Can telemetry come from kubelet/cAdvisor/CRI metrics instead of `hostPID`?
2. Can only one specific directory be mounted read-only rather than host root or the entire log tree?
3. Does the image carry an immutable digest and verified signer identity?
4. Does the DaemonSet schedule strictly onto the intended node pool and nowhere else?
5. Can tenant developers alter the agent's image, command, ServiceAccount, or tolerations?
6. Where can the agent open egress connections? Which API/cloud credentials can it access?
7. Is host access tracked via runtime monitoring and audit logs?
8. Does the exception define an expiry, rollback, emergency owner, and revalidation trigger?

### 16.5. Decision for Application Workloads

Invoice API and Analytics worker have zero valid reasons for `privileged`, `hostPID`, `hostIPC`, `hostNetwork`, or `hostPath`. Configs, secrets, temporary files, and persistence are served by ConfigMaps, Secrets/projected volumes, `emptyDir`, and PVCs/CSI. Network access relies on Services, NetworkPolicy, and application authorization. For debugging, rely on logs/metrics/tracing or audited break-glass processes rather than attaching host namespaces to Pods.

### 16.6. Case Study Conclusion

**An infrastructure exception must never bleed into application workloads.** Enforce separation via namespaces/RBAC/admission, release identities, and node scopes; validate exceptions against both PodSpecs and runtime evidence. If a node agent is compromised, treat it as a high-trust platform incident because blast radius exceeds a single Pod.

## 17. Common Misconceptions

| Inaccurate Statement | Actual Reality | Accurate Evaluation |
| --- | --- | --- |
| "A container is an independent VM." | Ordinary containers share the host kernel | Evaluate kernel, runtime, namespaces, cgroups, LSM, and node placement |
| "A Kubernetes Namespace is a Linux namespace." | One is an API scope; the other is kernel isolation | Distinguish `metadata.namespace` from `hostPID`/`hostNetwork` and runtime namespaces |
| "`privileged` only adds one capability." | It can expose broad capabilities/devices and weaken runtime limits | Deny `privileged` for application workloads |
| "`allowPrivilegeEscalation=false` makes privileged containers safe." | Privileged containers always retain privilege escalation per K8s semantics | Forbid privileged; drop capabilities and run non-root |
| "`runAsNonRoot` protects against mounting a runtime socket." | Socket permissions/API authority are independent of process UID | Never grant Docker/containerd/CRI sockets to apps |
| "`hostPID` is only for running `ps`." | Exposes process metadata and expands process-interaction surfaces | Use logs/metrics/CRI/eBPF platform agents |
| "`hostIPC` is needed to share memory between two containers." | Containers inside one Pod already share Pod-scoped IPC | Never use `hostIPC` for intra-Pod IPC |
| "`hostNetwork` is just port mapping." | The Pod uses the node's network namespace | Use Services/Ingress/Gateway/CNI policies |
| "NetworkPolicy applies identically to `hostNetwork` Pods." | Behavior depends on CNI/host policies | Ban `hostNetwork` for apps; test node-level controls for agents |
| "Read-only `hostPath` carries zero risk." | Data remains readable if permissions permit; socket APIs still work | Ban `hostPath` in app namespaces; use safe volume alternatives |
| "Mounting a socket read-only permits only reads." | Read-only mount does not filter UNIX socket API methods | Never mount runtime control sockets |
| "`hostPath` `DirectoryOrCreate` only validates paths." | Kubelet can create directories on the host | Avoid `OrCreate` in app workloads |
| "`hostPath` `type=Socket` guarantees socket safety." | Validates path type only, not server identity/authorization | Review socket owner/ACL/protocol; prefer not mounting |
| "`hostPath` is quota-limited by ResourceQuota like PVCs." | Points to node filesystem; PVC storage quotas do not govern it | Use PVC/CSI or scoped platform agents |
| "A Pod without `hostPath` has zero host access." | `privileged`, host namespaces, device APIs, and cloud/remote credentials still grant authority | Audit full PodSpec, runtime, identity, and node |
| "PSS Restricted is all of container security." | PSS checks Pod config fields per scope/version | Combine image signing, secrets, network, storage, RBAC, runtime monitoring |
| "PSA `warn`/`audit` blocks too." | Only `enforce` rejects requests at the chosen level | Inspect labels/modes/versions/exemptions |
| "Enabling a new PSA kills existing violating Pods." | Existing Pods survive label updates | Inventory and run controlled rollouts/remediations |
| "PSA rejects violating Deployments immediately at creation." | Pod admission may reject Pods later when the controller creates them | CI-scan templates and watch ReplicaSet/Job events |
| "A separate namespace protects node agents from developers." | RBAC may still let developers edit DaemonSet/SA/image | Protect controllers, identities, node selectors, and exceptions |
| "DaemonSets are always permitted to run privileged." | DaemonSet is just a controller, not a trust exemption | Audit each Pod template and owner/approval |
| "`hostPort` equals `hostNetwork`." | They are different settings, though `hostPort` still opens node ports | Constrain `hostPort` per PSS/policy and review firewalls |
| "`shareProcessNamespace=true` equals `hostPID`." | Shares PID namespace among containers inside the Pod | Distinguish Pod-level process sharing from the host PID namespace |
| "No `hostPath` in Deployment means every Pod is clean." | Init/sidecar/ephemeral Pods and mutating webhooks can differ | Inspect all containers, effective PodSpecs, and runtime inventory |
| "Static scanner passing YAML is enough." | Admission mutations/defaults and live Pods can differ | Combine static + admission + runtime evidence |
| "Any `hostPath` finding proves compromise." | Could be a valid infra exception or unexploited misconfiguration | Separate exposure, unauthorized use, and confirmed compromise |
| "No alerts means the node is unaffected." | Collectors may be down or missing coverage | Track collector health/coverage; mark INCONCLUSIVE when blind |
| "Deleting the Pod fixes a host compromise." | Node/credentials/data may already be tainted | Run node-level IR, rotate credentials, rebuild if needed |
| "Signed images can run privileged." | Image trust does not replace runtime policy | Verify image provenance and Pod security independently |
| "If a node agent needs high privileges, exempt the whole namespace." | Broad exemptions create bypasses for tenant apps | Separate namespaces/trust tiers, exact controllers, and image scopes |

## 18. Checklist to Protect Pods from Privileged Mode, Host Namespaces, and hostPath

### 18.1. Design and Policy

- [ ] Application workloads are non-privileged by default.
- [ ] `hostPID`, `hostIPC`, and `hostNetwork` denied in application namespaces.
- [ ] `hostPath` denied for app Pods; all infrastructure exceptions have owner/scope/expiry.
- [ ] Runtime sockets, kubelet paths, host root, sensitive node directories, and devices never mounted in app Pods.
- [ ] `Bidirectional` `mountPropagation` forbidden for application workloads.
- [ ] PSS Restricted or appropriate baseline enforced; versions pinned and exemptions reviewed.
- [ ] Namespace labels used for PSA/admission protected by RBAC/admission.
- [ ] VAP/Kyverno/Gatekeeper policies tested across `containers`, `initContainers`, and `ephemeralContainers`/subresources.
- [ ] Admission policy failure modes and HA verified, avoiding accidental fail-open.

### 18.2. Pod Hardening and Runtime

- [ ] Processes run non-root with explicit UID/GID where images support it.
- [ ] Privilege escalation disabled; never relied upon to excuse a privileged container.
- [ ] Capabilities drop ALL; narrow additions require use case and approval.
- [ ] Seccomp `RuntimeDefault`/`Localhost` and AppArmor/SELinux enforced properly on nodes where supported.
- [ ] Root filesystem read-only; writable paths backed by bounded `emptyDir`/PVC/volumes.
- [ ] Images pinned by OCI digest and checked for signer/provenance/SBOM/vulnerabilities.
- [ ] Main/init/sidecar/ephemeral containers all have reviewed `securityContext`.
- [ ] Runtime inventory correlates Pod UID/containerID/imageID/node/timestamp; stale evidence invalidated.

### 18.3. Volumes and Host Access

- [ ] Every volume name joined against all `volumeMounts`/`volumeDevices`.
- [ ] `hostPath` source/type/path/permissions/mode/mountPropagation inspected; sensitive paths redacted in reports.
- [ ] `readOnly` understood as write restriction via mount, not read prevention or socket API filtering.
- [ ] Host root, kubelet config/state, runtime dirs, home/root, host credentials, and devices never mounted in apps.
- [ ] Temporary data uses `emptyDir` with suitable `sizeLimit`; persistent data uses reviewed PVC/CSI.
- [ ] `ResourceQuota`/ephemeral storage never assumed to cap arbitrary `hostPath` writes.
- [ ] Node agents mount only exact needed host paths, read-only where possible, with compensating controls.

### 18.4. RBAC, Exceptions, and Operations

- [ ] Only platform owners may modify PSA labels/exemptions, VAP bindings, admission webhooks, and node agent controllers.
- [ ] Developers/CI cannot alter node agent images/SAs/PodSpecs outside approved workflows.
- [ ] Node agent DaemonSets define clear nodeSelector/tolerations, image digests, ServiceAccounts, RBAC, egress, and owners.
- [ ] Exceptions specify exact fields/capabilities/paths/devices, approver, expiry, monitoring, and rollback.
- [ ] CI/GitOps scans rendered manifests and tests server-side dry-run in sandboxes.
- [ ] Alerts fire on unexpected privileged/host namespace/hostPath usage, policy label shifts, or collector/node runtime changes.
- [ ] Incident response separates misconfiguration, exposure, unauthorized use, and confirmed host compromise.
- [ ] Post-remediation verifies source template, admitted PodSpec, running Pod/container identity, and node evidence.

## 19. Technical References

The following official sources serve as reference for behavior across Kubernetes minor versions, container runtimes, Linux kernels, and platforms:

1. [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): privileged, capabilities, seccomp, no-new-privileges, UID/GID, and LSM.
2. [Kubernetes — Volumes: hostPath](https://kubernetes.io/docs/concepts/storage/volumes/#hostpath): hostPath types, permissions, portability, and security warnings.
3. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted controls for host namespaces, hostPath, privileged, and capabilities.
4. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforce/audit/warn, Namespace labels, policy versions, and exemptions.
5. [Kubernetes — ValidatingAdmissionPolicy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/): CEL validations, bindings, and validation actions.
6. [Kubernetes — Linux Kernel Security Constraints](https://kubernetes.io/docs/concepts/security/linux-kernel-security-constraints/): kernel mechanisms and container security constraints.
7. [Kubernetes — RuntimeClass](https://kubernetes.io/docs/concepts/containers/runtime-class/): selecting runtimes/sandboxes and node scheduling.
8. [Kubernetes — Configure a Pod to Use a Volume for Storage](https://kubernetes.io/docs/tasks/configure-pod-container/configure-volume-storage/): volume mounts and Pod storage semantics.
9. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): network isolation and CNI implementation dependencies.
10. [Docker — Runtime privilege and Linux capabilities](https://docs.docker.com/engine/containers/run/): Docker container privileges/capabilities and runtime options.
11. [Docker — Protect the Docker daemon socket](https://docs.docker.com/engine/security/protect-access/): daemon API access, TLS/SSH, and admin privileges.
12. [Linux man-pages — namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html): PID, mount, network, IPC, and user namespaces.
13. [Linux man-pages — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): Linux capability privileges breakdown.
14. [Linux man-pages — seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html): syscall filtering and seccomp modes.

Always verify version-specific documentation and test in a sandbox. API schemas, PSS versions, CRI behavior, LSM availability, and CNI enforcement vary across clusters; never copy an exception manifest into production unreviewed.

## Conclusion

**`privileged`, host namespaces, and `hostPath` directly expand a container's reach toward the node and kernel.** `privileged` opens broad capabilities and device interfaces; `hostPID`/`hostIPC`/`hostNetwork` share node namespaces; `hostPath` exposes host filesystems or sockets inside the container. While valid infrastructure use cases exist, standard application workloads need none of them. Read-only mounts, non-root UIDs, or a strong seccomp profile never make a host socket or host filesystem safe.

In module **DEVSECOPS_CONTAINER_SECURITY**, the baseline must be **denying `privileged`, denying `hostPID`/`hostIPC`/`hostNetwork`, denying `hostPath` in app namespaces, dropping capabilities, running non-root, enabling no-new-privileges, applying appropriate seccomp/LSM, and enforcing read-only rootfs**. Enforce via PSS/PSA and policy-as-code; guard namespace labels/exemptions; replace `hostPath` with ConfigMaps, Secrets/projected volumes, `emptyDir`, and PVCs/CSI; and confine node access to agents controlled by exact image identities, ServiceAccounts, node scopes, audits, and expirations.

Verification must trace **source template → admission outcome → persisted PodSpec → runtime/container identity → node evidence**. Server-side dry-run proves admission rejects a fixture, yet does not prove kernel runtime enforcement; API inventory detects `hostPath`, yet cannot guarantee clean nodes if coverage is incomplete. Upon finding a violation, remediate both source and runtime, assess exposure/node integrity, rotate credentials if warranted, and close findings only after fresh evidence passes. **Never launch privileged Pods or mount host runtime sockets for testing on shared clusters.**
