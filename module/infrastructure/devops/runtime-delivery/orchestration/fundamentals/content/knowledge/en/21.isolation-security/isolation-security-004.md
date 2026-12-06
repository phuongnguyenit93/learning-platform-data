# Assessing Risks of Using Host Network or Node Namespaces

Kubernetes normally establishes isolated network and process boundaries for Pods. A standard Pod gets its own IP address, uses a dedicated network namespace, and cannot see all processes on the node. However, certain infrastructure workloads require direct access to node resources. Kubernetes allows Pods to use host namespaces such as `hostNetwork`, `hostPID`, and `hostIPC`.

These options are useful for components like CNIs, node monitoring, log collectors, or node-level agents. They also reduce isolation between the workload and the node. If a container is compromised, an attacker can observe or affect shared resources more broadly, depending on UID, Linux capabilities, seccomp, AppArmor/SELinux, and filesystem access rights.

A risk assessment must answer three questions: which namespace the Pod shares with the node, what privileges the container's processes hold within that namespace, and which workloads or services running on the node could be affected.

## 1. Distinguishing Kubernetes Namespaces from Linux Namespaces

Two concepts share the same name yet solve different problems:

| Concept | Scope | Purpose |
| --- | --- | --- |
| Kubernetes Namespace | Group of API resources in a cluster | Separating names, quotas, RBAC, and applying policies to workloads |
| Linux network namespace | Process network stack | Isolating interfaces, IPs, routes, sockets, and ports |
| Linux PID namespace | Process tree | Isolating PIDs and process visibility |
| Linux IPC namespace | Inter-process communication mechanisms | Isolating System V IPC and certain shared memory resources |
| Linux mount namespace | Filesystem mount tree | Isolating how processes view the filesystem |

A Kubernetes Namespace like `commerce` is not a virtual machine and does not create a separate kernel boundary. Pods in different Kubernetes Namespaces still share the node's kernel if scheduled on the same node. API Namespaces aid organization and authorization; Linux namespaces create isolated views at the process level.

A standard Pod has its own network namespace. Containers within the same Pod share the Pod's network namespace and can communicate via `localhost`. A Pod can share the process namespace among its containers by setting `shareProcessNamespace: true`; this option does not let the Pod see the node's PID namespace.

The three main host namespace options in a Pod spec are:

- `hostNetwork: true`: uses the node's network namespace.
- `hostPID: true`: uses the node's PID namespace.
- `hostIPC: true`: uses the node's IPC namespace.

They are independent and can be enabled individually or in combination. Never enable all three just because an agent needs narrow node-level access.

## 2. `hostNetwork`: Sharing the Node's Network Namespace

When a Pod sets `hostNetwork: true`, containers in the Pod use the network namespace of the node running the Pod. The Pod lacks an isolated network namespace and standard Pod IP; network traffic uses the node's interfaces, IP addresses, and routing.

Example configuration:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: node-metrics-agent
  namespace: observability
spec:
  hostNetwork: true
  dnsPolicy: ClusterFirstWithHostNet
  containers:
    - name: agent
      image: example.com/ops/node-agent:1.0
      ports:
        - name: metrics
          containerPort: 9100
          protocol: TCP
```

This example illustrates a Pod using the node's network and configured DNS to continue resolving via cluster DNS. It does not restrict the process to listening on a single interface; the application must bind to the appropriate address and firewalls must control access paths.

### Risks of `hostNetwork`

**Expanded network surface:** the container can see the node's interfaces and routes. If the application binds `0.0.0.0`, the port can be exposed across multiple node interfaces rather than only within the Pod network.

**Port conflicts:** `hostNetwork` Pods on the same node share the node's port space. Two agents both binding `:9100` will collide; the second Pod may fail to start or log `address already in use`.

**Access to node services:** processes can connect to services listening on the node's loopback or other interfaces, depending on network and firewall rules. This can increase reachability to kubelet, node-local agents, metadata endpoints, or internal administrative services. Sensitive services must authenticate and restrict source access independently.

**Difficulty applying network policies:** NetworkPolicy behavior for `hostNetwork` Pods is not specified uniformly across all implementations. Some CNIs treat traffic as originating from the node IP or apply separate policies; never assume Pod NetworkPolicies protect `hostNetwork` Pods like standard Pods.

**Node impact:** network misconfiguration, broad port binding, or heavy traffic can affect other services on the same node. If the process also holds `NET_ADMIN`, `NET_RAW`, or higher privileges, the impact can be substantially greater.

### DNS When Using `hostNetwork`

For a `hostNetwork` Pod that needs to resolve Service names via cluster DNS, set:

```yaml
spec:
  hostNetwork: true
  dnsPolicy: ClusterFirstWithHostNet
```

`ClusterFirstWithHostNet` allows the Pod to use cluster-first DNS resolution while running in the node's network namespace. Without proper configuration, the Pod may fall back to the node's DNS resolver and fail to resolve internal Service names as expected.

## 3. Distinguishing `hostPort`, `hostNetwork`, and NodePort Services

All three mechanisms involve node ports yet have different semantics:

| Mechanism | Pod Network Namespace | How Ports Are Exposed | Primary Risk |
| --- | --- | --- | --- |
| `hostNetwork: true` | Shares the node's network namespace | Container binds sockets directly in the node's port space | Broad interface/route scope, port conflicts, and access to node services |
| `hostPort` | Pod keeps its own network namespace | CNI/runtime maps a node port to the Pod port | Host port conflicts, CNI dependency, and firewall rules |
| Service `NodePort` | Pod uses standard Pod networking | Service dataplane opens a port on nodes to forward to endpoints | Port exposed across nodes per Service and firewall configuration |

`hostPort` is not equivalent to `hostNetwork`. It typically maps a single node port to the Pod while keeping the Pod's own IP and network namespace. However, `hostPort` still requires managing port collisions, bind addresses, and external access paths.

If the goal is merely providing an endpoint to in-cluster clients, prefer `ClusterIP`. If external access is needed, consider `LoadBalancer`, Ingress/Gateway, or `NodePort` depending on the network model. Use `hostNetwork` only when an application truly needs direct attachment to the node's network namespace, such as certain CNIs, node-local DNS caches, or network agents.

## 4. `hostPID`: Sharing the Node's PID Namespace

With `hostPID: true`, processes in the Pod see the node's PID namespace. This may be required for node observability tools, process exporters, or diagnostic agents that need to list system processes.

Example configuration:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: node-process-observer
  namespace: observability
spec:
  hostPID: true
  containers:
    - name: observer
      image: example.com/ops/process-observer:1.0
      securityContext:
        runAsNonRoot: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

Sharing the PID namespace does not automatically grant control over all processes. The ability to read `/proc`, send signals, attach debuggers, or inspect process details also depends on UID/GID, Linux capabilities such as `SYS_PTRACE`, filesystem permissions, proc mounts, seccomp, and LSMs. Nevertheless, `hostPID` expands process visibility and makes privilege misconfigurations more dangerous.

### Risks of `hostPID`

- **Process metadata exposure:** process names, command lines, PIDs, parent-child relationships, and runtime details can help an attacker map workloads on the node.
- **Access to sensitive data:** some information in `/proc` may reveal parameters or process state; exact read permissions depend on kernel and process settings.
- **Process interference:** combined with suitable privileges, processes in the Pod can send signals or attach to other processes, halting or interfering with workloads on the node.
- **Debugging risk:** diagnostic tools might inadvertently collect command lines, environment details, or sensitive operational data.
- **Availability impact:** an accidental kill or heavy process inspection can disrupt node services.

Enable `hostPID` only when a tool genuinely needs node-level PID visibility. To monitor processes within a single Pod, metrics/logs/traces or Pod-scoped `shareProcessNamespace` is narrower.

## 5. `hostIPC`: Sharing the Node's IPC Namespace

`hostIPC: true` allows a Pod to join the node's IPC namespace. The IPC namespace governs mechanisms such as System V shared memory, semaphores, and message queues. Some high-performance applications or specialized diagnostic tools may need host-level IPC sharing, though this is a narrow use case.

### Risks of `hostIPC`

- **Broader IPC resource visibility:** processes can see IPC objects in the shared namespace, depending on permissions and access controls.
- **Leakage or modification of shared data:** if IPC permissions allow, a workload can read or alter shared memory segments used by another application.
- **Semaphore/queue interference:** improper operations can prevent other applications from acquiring locks or messages.
- **Denial of service:** creating excessive IPC objects or exhausting resources can impact other workloads on the node.
- **Harder attribution:** multiple workloads sharing a namespace makes tracing the owner and impact of IPC objects more difficult.

If only containers within the same Pod need to share data, use volumes or Pod-scoped IPC mechanisms where appropriate. Do not enable `hostIPC` to solve a data-sharing need that can be handled by volumes, sockets, or dedicated queues.

## 6. `shareProcessNamespace` Is Not `hostPID`

A Pod can set `shareProcessNamespace: true` so containers in the same Pod see each other's processes within a shared Pod PID namespace. This is useful when a sidecar needs to observe or signal the application process.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: app-with-sidecar
spec:
  shareProcessNamespace: true
  containers:
    - name: app
      image: example.com/apps/app:1.0
    - name: helper
      image: example.com/ops/helper:1.0
```

`shareProcessNamespace` only expands process visibility within the Pod; it does not join the Pod to the node's PID namespace. Still, containers in the Pod must be treated as sharing a trust boundary at the level of process visibility. Do not place untrusted containers in the same Pod as containers holding sensitive data unless necessary.

## 7. Escalated Risk When Combining Host Namespaces and Linux Privileges

Host namespaces widen the scope of visible resources; Linux capabilities, privileged mode, and host filesystem mounts determine how deeply a process can affect them.

| Configuration | Additional Impact |
| --- | --- |
| `hostNetwork` | Uses node network; `NET_ADMIN` can allow altering network interfaces, routes, or firewalls depending on environment |
| `hostPID` | Sees node PIDs; `SYS_PTRACE` and corresponding privileges can allow attaching/debugging other processes |
| `hostIPC` | Uses node IPC namespace; IPC permissions can allow interacting with shared memory, semaphores, or queues of other workloads |
| `privileged: true` | Grants nearly all Linux capabilities and relaxes many device/kernel restrictions; very high risk |
| `hostPath` to `/proc`, `/sys`, `/dev`, or node filesystem | Gives the container access to host data or administrative interfaces via mounts |
| Mounting `/var/run/containerd/containerd.sock` or Docker socket | Can allow controlling the container runtime on the node, typically equivalent to very high node privileges |

There is no simple rule that `hostNetwork` is always equivalent to a privileged container. A `hostNetwork` Pod can still run non-root and drop all capabilities. Conversely, a container without host namespaces can still be dangerous if granted `privileged`, sensitive `hostPath` mounts, or runtime socket access.

Assessments must examine the entire Pod spec: host namespace flags, `securityContext`, volume mounts, ServiceAccounts, capabilities, seccomp, AppArmor/SELinux, and node placement.

## 8. Impact on NetworkPolicy and Network Boundaries

Standard Kubernetes NetworkPolicy describes how to select ingress and egress Pod traffic using selectors, namespaces, and IP blocks. However, how implementations handle Pods using host networking is not uniformly standardized. CNIs may handle `hostNetwork` traffic via separate host endpoint policies, node IPs, or other behaviors.

Therefore:

- Do not assume NetworkPolicy applies to `hostNetwork` Pods identically to standard Pods.
- Check documentation and actual behavior of the active CNI.
- Use host firewalls, cloud security groups, network ACLs, or host-level policies to protect node ports and interfaces.
- Avoid binding `0.0.0.0` when listening only on loopback or a dedicated management interface suffices.
- Block untrusted workloads from reaching node management services and metadata endpoints.
- Authenticate all node-level endpoints; do not rely on an endpoint "only being on the internal network."

For standard Pods, NetworkPolicy can establish network boundaries between namespaces or workloads if supported by the CNI. For `hostNetwork`, host-aware controls are required and must be tested from the workload's actual network position.

## 9. Pod Security Standards and Admission Control

Kubernetes Pod Security Standards (PSS) define policy levels for Pods:

- **Privileged:** imposes none of Baseline/Restricted's protective limits; reserved for infrastructure workloads with controlled exceptions.
- **Baseline:** blocks several isolation-weakening configurations, including host namespaces such as `hostNetwork`, `hostPID`, and `hostIPC`, as well as `hostPath` volumes.
- **Restricted:** enforces stricter requirements than Baseline, including non-root execution, capability restrictions, and container security settings.

Pod Security Admission (PSA) can enforce, audit, and warn per Kubernetes Namespace. Example applying Baseline to an application namespace:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: commerce
  labels:
    pod-security.kubernetes.io/enforce: baseline
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
```

In this example, Pods failing Baseline are rejected at creation; Restricted violations are audited and warned so teams can progress toward stricter enforcement. Policy versions can be pinned using `pod-security.kubernetes.io/*-version` labels to avoid unexpected behavior changes during cluster upgrades.

### Exceptions for Infrastructure Workloads

Some DaemonSets such as CNIs, node monitoring, or node-local DNS caches may require `hostNetwork` or `hostPath`. Do not switch an entire application namespace to `privileged` just to run one agent. Instead:

1. Place infrastructure workloads in a dedicated namespace.
2. Grant exceptions strictly to the required Pods/service accounts/namespaces.
3. Use admission policies to restrict the exact permitted host namespace flags, `hostPath`, `hostPort`, and capabilities.
4. Record the owner, justification, node pool, and review date for exceptions.
5. Track Pod spec changes via audit logs.

RBAC controls who can create or edit Pods, yet RBAC does not filter specific fields like `hostNetwork`, `hostPID`, or `hostIPC` inside a Pod spec. Use Pod Security Admission, `ValidatingAdmissionPolicy`, or a policy engine like Kyverno/Gatekeeper to inspect object contents.

## 10. Minimizing Privileges in Pods Requiring Host Namespaces

If a workload genuinely needs a host namespace, narrow its remaining privileges:

```yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-observer
  namespace: observability
spec:
  selector:
    matchLabels:
      app: node-observer
  template:
    metadata:
      labels:
        app: node-observer
    spec:
      hostPID: true
      containers:
        - name: observer
          image: example.com/ops/node-observer:1.0
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
            seccompProfile:
              type: RuntimeDefault
```

This example only illustrates privilege reduction in a `hostPID` Pod; an actual observer image may require specific procfs read permissions. If an extra capability is needed, add only the proven minimum capability rather than enabling `privileged: true`.

Recommended measures:

- Run non-root if the application allows.
- Set `allowPrivilegeEscalation: false`.
- Drop all Linux capabilities and add back only the minimum required capability.
- Use seccomp `RuntimeDefault` and appropriate AppArmor/SELinux profiles.
- Use a read-only root filesystem; mount writable volumes only for strictly necessary directories.
- Never mount broad `hostPath` directories or runtime sockets.
- Disable automatic ServiceAccount token mounting if the agent does not call the Kubernetes API; otherwise grant narrow RBAC.
- Set CPU/memory requests and limits, and bound file descriptors and concurrency to avoid impacting the node.
- Use minimal images, sign/verify images, and apply kernel/runtime patches per node maintenance procedures.

These measures reduce risk but do not turn host namespaces into standard Pod isolation. A container sharing host namespaces must still be treated as more privileged than an application workload.

## 11. Node Isolation and Scheduling for Infrastructure Workloads

If a workload requires host namespaces, it should run on a dedicated node pool or managed group of nodes. Combine:

- Node labels to select appropriate nodes.
- Taints to prevent regular workloads from scheduling onto dedicated nodes.
- Tolerations granted only to approved DaemonSets/agents.
- Node affinity to constrain workloads to designated node pools.
- Dedicated network ACLs and firewalls for the node pool.

Example dedicated agent node pool placement:

```yaml
spec:
  template:
    spec:
      nodeSelector:
        node-restriction.kubernetes.io/pool: infrastructure
      tolerations:
        - key: dedicated
          operator: Equal
          value: infrastructure
          effect: NoSchedule
```

Protected labels in this example must be governed alongside the `NodeRestriction` admission plugin and Node update permissions. If untrusted users can apply node labels themselves or add tolerations, they can bypass placement intentions. Taints/tolerations and `nodeSelector` are scheduling mechanisms; by themselves they are not absolute security boundaries.

Do not run untrusted tenant workloads on nodes dedicated to host-namespace agents. If strong multi-tenancy is required, consider dedicated node pools, separate clusters, or sandboxed runtimes suited to the threat model.

## 12. Lower-Risk Alternatives

Before enabling host namespaces, identify the specific requirement and check whether a narrower interface solves it:

| Requirement | Preferred Option to Consider | When Is a Host Namespace Truly Needed? |
| --- | --- | --- |
| Receiving traffic from in-cluster clients | ClusterIP Service | When an agent must bind directly to node interfaces/ports |
| Exposing HTTP from the cluster | Ingress/Gateway or LoadBalancer | When specialized node-level dataplane handling is needed |
| Exposing a node port to a Pod | `hostPort` or `NodePort` per network model | When a direct socket in the node's network namespace is needed |
| Collecting container logs | Runtime log pipeline or node agent with narrow mounts | When an agent must read host log files under a controlled design |
| Observing application processes | Metrics, tracing, scoped eBPF agent, or Pod-level `shareProcessNamespace` | When listing processes across the entire node is required |
| Sharing data between containers in one Pod | Volumes, Unix sockets, or Pod-scoped shared memory | When the app genuinely requires the node's IPC namespace |

A node agent might need read access to certain host paths, yet that does not mean mounting all of `/` or the runtime socket. Use read-only mounts, specific paths, and admission policies restricting `hostPath`.

## 13. Auditing and Detecting Workloads Using Host Namespaces

When auditing a cluster, inspect the full Pod spec rather than just workload names. Pods can be created from Deployment, DaemonSet, StatefulSet, Job, or CronJob templates.

Fields to search for:

- `spec.hostNetwork: true`
- `spec.hostPID: true`
- `spec.hostIPC: true`
- `spec.containers[*].ports[*].hostPort` or corresponding init/ephemeral container fields
- `spec.volumes[*].hostPath`
- `securityContext.privileged: true`
- `securityContext.capabilities.add`
- `serviceAccountName` and token automounting
- Node selectors, affinity, tolerations, and nodes running the Pods

Example listing host namespace flags:

```bash
kubectl get pods -A -o custom-columns='NAMESPACE:.metadata.namespace,NAME:.metadata.name,NODE:.spec.nodeName,HOSTNETWORK:.spec.hostNetwork,HOSTPID:.spec.hostPID,HOSTIPC:.spec.hostIPC'
```

Inspect a specific Pod in detail:

```bash
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl describe pod <pod-name> -n <namespace>
```

Inspect namespace policies:

```bash
kubectl get namespaces --show-labels
kubectl get namespace observability -o yaml
```

Pod Security Admission is typically configured via an admission plugin and namespace labels rather than a standard `PodSecurityAdmissionConfiguration` API object queryable by `kubectl`. Check `pod-security.kubernetes.io/*` labels, API server flags, and active policy engines.

Audit logs should record who created Pods with host namespaces, in which namespace, with which image, and on which node. Also review source templates in GitOps/Helm so a reconciliation loop does not reintroduce risky settings after a live cluster fix.

## 14. Risk Scenarios and Mitigations

| Scenario | Risk | Mitigation |
| --- | --- | --- |
| `hostNetwork` agent binds `0.0.0.0:9100` | Metrics port may be exposed on unintended node interfaces | Bind specific interfaces, apply host firewall/ACLs, authenticate and restrict source access |
| Two DaemonSets use `hostNetwork` port 9100 | Socket conflict on the node | Maintain a port registry, test rollouts, and use distinct ports if needed |
| `hostNetwork` Pod accesses node-local service | May reach administrative or metadata endpoints not meant for workloads | Authenticate endpoints, apply host firewalls, and block unnecessary paths |
| `hostPID` Pod holds `SYS_PTRACE` | May attach/debug node processes if other permissions allow | Drop capability, restrict proc visibility, and use controlled dedicated node agents |
| `hostIPC` Pod creates many shared memory objects | Exhausts IPC resources or disrupts other apps | Set resource limits, isolate nodes/namespaces, and monitor IPC usage |
| `hostPath` Pod mounts runtime socket | Can control the container runtime and node workloads | Never mount sockets; if mandatory, treat workload as node-admin and isolate separately |
| Untrusted workload allowed to create Pods in a privileged namespace | Can request host namespaces/`hostPath` if admission does not block | Least-privilege RBAC combined with PSA and field-level admission policies |
| NetworkPolicy fails to block `hostNetwork` Pod traffic as expected | Node-level traffic falls outside expected enforcement path | Use host firewalls/CNI host policies and test from the node network namespace |

### When a Pod Is Suspected of Compromise

1. Identify the Pod, node, host namespace flags, capabilities, volume mounts, and ServiceAccount.
2. Follow incident response procedures to isolate the workload and network paths at the node/CNI/firewall layer; avoid relying solely on Pod NetworkPolicy if `hostNetwork` is enabled.
3. Inspect processes, sockets, routes, audit logs, and runtime events on the node using trusted administrative tools.
4. Identify credentials, tokens, or secrets accessible to the workload; revoke/rotate per procedure.
5. Inspect other Pods and workloads on the same node, especially runtime sockets, `hostPath`, and privileged containers.
6. Rebuild or replace the node if there are signs of node compromise; do not merely delete the Pod and keep using an unverified node.
7. Update admission policies and source manifests so risky configurations do not reappear.

## 15. Common Misconceptions

- **Kubernetes Namespace is a kernel boundary:** false. It is an API organizational scope; Pods on the same node still share a kernel.
- **`hostNetwork` equals `privileged: true`:** false. They are distinct settings, though `hostNetwork` broadens the network scope a Pod uses.
- **`hostPort` is the same as `hostNetwork`:** false. `hostPort` maps one node port to the Pod; `hostNetwork` shares the node's entire network namespace.
- **`hostPID` automatically allows killing any process:** false. Action permissions still depend on UID, capabilities, LSMs, seccomp, and filesystem permissions; however, visibility is widened.
- **`shareProcessNamespace` lets a Pod see all node processes:** false. It only shares the PID namespace within the Pod.
- **NetworkPolicy always protects `hostNetwork` Pods:** false. `hostNetwork` behavior is not standardized identically across CNIs; host-level controls are needed.
- **RBAC alone is enough to block `hostNetwork`:** false. RBAC does not inspect individual Pod spec fields; PSA or admission policies are required.
- **Taints guarantee dedicated nodes won't run stray workloads:** false. Workloads with matching tolerations can still schedule; Pod edit and node label permissions must be protected.
- **Mounting `hostPath` is just file sharing:** false. Mounting `/proc`, `/sys`, `/dev`, the node filesystem, or runtime sockets can drastically expand privileges.
- **An agent needing host namespaces must run privileged:** false. Grant only the minimum required capabilities and mounts; avoid `privileged: true` without proven justification.

## Self-Check

**Scenario 1:** A Pod uses `hostNetwork: true` and listens for metrics on `0.0.0.0:9100`. Which interfaces can receive connections, and what controls are needed so only the monitoring system can access it?

**Scenario 2:** An agent needs to inspect processes of other containers in the same Pod. Should `hostPID: true` be used? Compare it with `shareProcessNamespace: true`.

**Scenario 3:** A `hostNetwork` Pod cannot resolve Service names in the cluster. Which DNS policy field should be checked and why?

**Scenario 4:** NetworkPolicy blocks ingress to standard Pods, yet traffic still reaches a `hostNetwork` Pod. Why can this happen, and which protective layer should be used?

**Scenario 5:** A team wants to allow deployers to create Pods in the `observability` namespace, where DaemonSets use `hostPID` and `hostPath`. Why is namespace RBAC alone insufficient to protect nodes?

**Scenario 6:** A `hostPID` Pod runs non-root and drops ALL capabilities. Has the risk been completely eliminated? What else must be evaluated?

Suggested Answers:

1. The Pod uses the node's network namespace, so the socket can listen on interfaces covered by the bind address. Bind to the specific management interface needed, apply host firewalls/ACLs, authenticate, and restrict monitoring sources.
2. `hostPID` is unnecessary if only process visibility between containers in the Pod is needed. `shareProcessNamespace: true` limits scope to the Pod and avoids exposing node processes.
3. Check `dnsPolicy: ClusterFirstWithHostNet` so the `hostNetwork` Pod still uses cluster DNS. Also check the resolver, CoreDNS, and network path to the DNS service.
4. NetworkPolicy behavior for `hostNetwork` is CNI-dependent and not uniformly standardized. Use host firewalls, cloud security groups, or CNI host policies; verify via actual traffic testing.
5. RBAC permits Pod creation but does not restrict `hostPID`, `hostPath`, `privileged`, or capabilities inside the Pod spec. PSA and admission policies blocking risky fields are needed, alongside dedicated infrastructure namespaces and restricted deployer privileges.
6. Risk is reduced but not zero. Check `hostPath`, proc mounts, effective capabilities, seccomp, AppArmor/SELinux, node placement, procfs read permissions, ServiceAccount, and the image. `hostPID` still expands process visibility.

Host namespaces should only be used when a workload has a clear node-level requirement. Identify which namespace is shared, evaluate the container's actual privileges, restrict node placement and network exposure, and enforce exceptions via auditable admission policies. For standard application workloads, keeping Pods in isolated network/PID/IPC namespaces maintains clearer and more manageable isolation boundaries.
