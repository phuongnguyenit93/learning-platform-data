# Node Registration, Condition States, and Allocatable Resources

## 1. From Server to Kubernetes Node

In Kubernetes, a **Node** is a physical or virtual machine that provides resources to run Pods. The control plane stores the Node object and uses information about its **status**, **labels**, **taints**, and **allocatable resources** to decide where workloads can run. On the Node, **kubelet** coordinates with the container runtime and related components to enforce the desired state assigned by the control plane.

A newly created server does not automatically become a Node capable of accepting Pods. It must have a network path, a trusted identity, an active kubelet, and a ready runtime and Pod network. Even after the Node object appears in the API Server, the Node may still be `NotReady` or not permitted for scheduling.

This is the foundation of the **Node Operations** chapter: understanding how a Node joins a cluster, how to determine whether a Node is healthy and schedulable, and how to distinguish **capacity**, **allocatable**, and **resource requests** from **usage**. These concepts support deploying, updating, monitoring, troubleshooting Pod/Deployment issues, and operating clusters safely according to the *desired state* principle.

**After this lesson, you will be able to:**

- Explain the Node registration sequence, TLS bootstrap, Node object, kubelet heartbeat, and Node Lease.
- Correctly read the `Ready`, `MemoryPressure`, `DiskPressure`, `PIDPressure`, and `NetworkUnavailable` conditions.
- Distinguish `Ready`, `SchedulingDisabled`, `spec.unschedulable`, taints, and tolerations.
- Calculate an `allocatable` example and explain why the scheduler reports `Insufficient cpu` even when actual CPU usage is low.
- Use read-only `kubectl` commands to inspect Nodes, Pods, Events, and reasons why scheduling fails.
- Choose appropriate remediation steps when a Node fails to register, is `NotReady`, is under resource pressure, or is cordoned.

## 2. Where Does a Node Fit in Kubernetes Architecture?

```mermaid
flowchart TD
    OP["Operator / automation<br/>kubeadm, cloud, provisioning"] --> HOST["Server / VM"]
    HOST --> KL["kubelet"]
    HOST --> CR["Container runtime<br/>containerd / CRI-compatible"]
    KL -->|"API: register Node,<br/>update Node status and Lease"| API["Kubernetes API Server"]
    API --> ETCD["etcd / store API state"]
    API --> NC["Node controller<br/>monitor heartbeat, lifecycle"]
    API --> SCH["kube-scheduler<br/>filter and score Nodes"]
    SCH -->|"Bind Pod → Node"| API
    API -->|"Assigned Pod"| KL
    KL -->|"CRI"| CR
    CR --> POD["Pod containers"]
```

Roles to distinguish:

| Component | Node-related responsibility |
| --- | --- |
| **kubelet** | Registers/updates the Node, reports health status, and synchronizes Pods assigned to the Node |
| **Container runtime** | Creates and runs containers via CRI as requested by kubelet |
| **API Server** | Provides the interface to store and query Node, Pod, Lease, and Event objects |
| **Node controller** | Monitors reachability, handles unresponsive Nodes, and manages lifecycle actions |
| **kube-scheduler** | Selects a suitable Node for unassigned Pods based on conditions and constraints |
| **Cloud controller / node provisioning** | Environment-dependent; manages machine lifecycle, addresses, cloud provider info, and Node initialization |

The kubelet → API Server connection is a critical control path. Kubelet does not need to contact the scheduler directly to request each Pod; the scheduler records Pod binding decisions through the Kubernetes API.

A Node can be created manually as a Node object, but the standard model is **kubelet self-registration** when properly configured and authenticated. Machine provisioning and cluster joining mechanisms differ across kubeadm, managed Kubernetes, autoscalers, and on-premises platforms; do not assume `kubeadm join` applies everywhere.

## 3. Node Registration Sequence and Prerequisites

### 3.1. From a New Host to a `Ready` Node

```mermaid
flowchart TD
    A["New host provisioned"] --> B["OS, CRI,<br/>kubelet, network, time"]
    B --> C["Kubelet configured with<br/>API Server endpoint and identity"]
    C --> D["Authentication / TLS bootstrap<br/>if used"]
    D --> E["Kubelet creates or updates<br/>Node object"]
    E --> F["Node status + Lease heartbeat"]
    F --> G{"Runtime and Pod network<br/>ready?"}
    G -->|No| H["Node registered but NotReady"]
    G -->|Yes| I["Ready=True"]
    I --> J{"Unschedulable/taint/<br/>resource constraints?"}
    J -->|Yes| K["May not accept new Pods"]
    J -->|No| L["Eligible as scheduling candidate"]
```

**Common prerequisites:**

1. The host has CPU/RAM, devices, and an OS compatible with cluster requirements; the container runtime supports the **Container Runtime Interface (CRI)** and matches the cgroup configuration.
2. Kubelet has the API Server address and the correct trust bundle/CA; the network path from the Node to the API Server is open.
3. Kubelet has an identity granted appropriate permissions. With kubeadm, there is typically a bootstrap certificate and kubeconfig step; other platforms may use their own provisioning mechanisms.
4. The Node has a consistent identifier name, appropriate hostname/DNS, synchronized time, and when needed, appropriate labels/taints.
5. The Pod network (CNI), runtime, and kubelet dependencies are sufficiently ready for the Node to transition to `Ready`.

**Successful registration does not mean `Ready=True`.** The API Server may already have stored the Node while CNI is not yet initialized, the runtime is unresponsive, or kubelet is reporting errors.

### 3.2. Kubelet Authentication and TLS Bootstrap

In a kubeadm cluster, a new kubelet typically uses a limited bootstrap credential to request a client certificate via a **CertificateSigningRequest (CSR)**. According to cluster policy, a valid CSR is approved and signed; kubelet then uses that certificate to communicate with the API Server. Kubelet can continue rotating its client certificate if configured and authorized.

Illustrative form of the cluster join command provided by the control plane:

```bash
# Syntax illustration; run only on an authorized host
# with the endpoint, token, and CA hash provided by cluster administration.
sudo kubeadm join <control-plane-host>:6443 \
  --token <bootstrap-token> \
  --discovery-token-ca-cert-hash sha256:<ca-public-key-hash>
```

Placeholders in the command are not literal values to use directly. A bootstrap token is a credential with limited scope/lifetime and must be managed as a secret. The CA hash lets discovery verify the correct trust anchor; never skip CA verification or approve an unverified CSR just to "bring a Node up quickly."

**Security note:** Kubernetes uses the **Node authorizer** and the **NodeRestriction admission plugin** to restrict a kubelet identity's permissions to allowed objects and fields. Exact permissions also depend on cluster configuration. The Node name tied to the kubelet identity must be consistent; reusing another Node's name can cause access-permission and object-lifecycle confusion.

### 3.3. Milestones to Distinguish

| Milestone | Typical evidence | Cannot be inferred |
| --- | --- | --- |
| Host provisioned | Machine/VM exists in provider | Kubelet has authenticated with Kubernetes |
| Kubelet connected | Kubelet logs, CSR, API access | Node has a working Pod network |
| Node object created | `kubectl get nodes` lists Node name | Node is currently Ready |
| Node has Lease heartbeat | Lease is being renewed | All applications/volumes are healthy |
| `Ready=True` | Node condition reports ready | Every new Pod can definitely be scheduled |
| Pod assigned to Node | Pod `spec.nodeName` | Container has started and is serving requests |

Do not use a single signal to substitute for the entire chain. In particular, a VM showing "running" in a cloud dashboard does not prove the Node has registered with the API Server.

## 4. Inspecting the Node Object After Registration

### 4.1. Basic Observation Commands

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get node worker-1 -o yaml
kubectl describe node worker-1
```

In the output, look for:

- **`metadata.name`, `metadata.uid`, `creationTimestamp`:** Node object identity and lifecycle.
- **`metadata.labels`:** architecture, OS, zone, node pool, and system/operator-assigned labels.
- **`spec.taints`, `spec.unschedulable`, `spec.providerID`:** scheduling constraints, cordon state, and cloud provider identifier if present.
- **`status.addresses`, `status.nodeInfo`:** Node addresses, kubelet version, OS/image, container runtime version.
- **`status.conditions`:** health/pressure reported by kubelet and controllers.
- **`status.capacity`, `status.allocatable`:** total advertised resources and the portion allocatable to Pods.

`kubectl get nodes -o wide` gives an overview. `kubectl describe node` also shows Conditions, Taints, Allocated resources, the list of running Pods, and Events when present.

Illustrative example output:

```text
NAME       STATUS   ROLES    AGE   VERSION    INTERNAL-IP
worker-1   Ready    <none>   4d    v1.xx.y    10.10.4.21
worker-2   NotReady <none>   2h    v1.xx.y    10.10.4.22
worker-3   Ready    <none>   18d   v1.xx.y    10.10.4.23
```

`v1.xx.y` is only an illustrative version placeholder. Depending on the `kubectl` version, the `STATUS` column may also show `SchedulingDisabled` when a Node is cordoned.

### 4.2. Reading Node Lease and Heartbeat

Kubelet typically updates a **Lease** in the `kube-node-lease` namespace to send a lighter-weight heartbeat than updating the full Node status:

```bash
kubectl -n kube-node-lease get leases
kubectl -n kube-node-lease get lease worker-1 -o yaml
```

A Lease usually has the same name as the Node and fields such as `spec.holderIdentity` and `spec.renewTime`. Actual heartbeat/timeout intervals depend on kubelet and node controller configuration; do not assume fixed intervals from a different system.

| Signal | Meaning |
| --- | --- |
| Recent `Lease.spec.renewTime` | Kubelet or the corresponding actor was still able to renew the heartbeat at that time |
| Stale Lease | Possible network loss to API Server, kubelet stopped/hung, or overloaded API |
| Node `Ready=False` | Kubelet/controller reported the Node does not meet Ready criteria |
| Node `Ready=Unknown` | Control plane cannot determine current status, usually due to missed heartbeats |

Lease and Condition must be cross-checked; a renewing Lease alone does not guarantee kubelet is successfully syncing Pods. If clocks across machines are skewed, reading timestamps can also be misleading.

### 4.3. Node Objects and Underlying Machines Can Have Different Lifecycles

A replaced machine that reuses the name `worker-1` can create a new Node object/UID or cause registration to collide with old state. When analyzing historical incidents, record the **Node name, Node UID, provider ID, creation timestamp, and Pod UID**, rather than reading only the current name.

In provider-managed clusters, Nodes may be automatically replaced by upgrades, autoscaling, or node pool policies. Operators should inspect platform logs and provisioning/upgrade history, and avoid manually creating Node objects or changing kubelet identities outside supported workflows.

## 5. Understanding Node Conditions

Conditions are status entries reflected in a Node's `status.conditions`. Each condition typically has `type`, `status` (`True`, `False`, or `Unknown`), `reason`, `message`, `lastHeartbeatTime`, and `lastTransitionTime`.

### 5.1. Condition Interpretation Table

| Condition | `True` typically means | Normal expected state |
| --- | --- | --- |
| **`Ready`** | Node can accept and run Pods as evaluated by kubelet | `True` |
| **`MemoryPressure`** | Node is experiencing memory pressure based on kubelet signals | `False` |
| **`DiskPressure`** | Node is experiencing space/inode pressure on kubelet-monitored filesystems | `False` |
| **`PIDPressure`** | Node is under pressure on the number of process IDs | `False` |
| **`NetworkUnavailable`** | Node networking is not configured or reported unavailable | `False` if the condition is provided by the system |

Not every cluster reports `NetworkUnavailable`, nor do all conditions appear the same way; components/cloud providers/CNI determine whether those conditions are reported.

**Common pitfall:** `Ready=True` is healthy, whereas `MemoryPressure=True` or `DiskPressure=True` is a warning. You cannot check Node health using a rule that "all conditions must be True."

### 5.2. Reading Conditions and Timestamps

```bash
kubectl get node worker-1 -o jsonpath='{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.reason}{"\t"}{.lastTransitionTime}{"\n"}{end}'

kubectl describe node worker-1
```

`lastTransitionTime` shows when the condition last changed state; it is not when kubelet last sent a heartbeat. `lastHeartbeatTime` describes when the condition was reported, but in many environments frequent heartbeats go through Leases; therefore do not conclude a Node is disconnected solely because `lastHeartbeatTime` looks old while the Lease is still being renewed.

### 5.3. Difference Between `Ready=False` and `Ready=Unknown`

For example:

- **`Ready=False`:** kubelet can still reach the API Server and reports that the container runtime or network plugin is not ready.
- **`Ready=Unknown`:** the node controller is not receiving enough status updates to determine the state, which may be because kubelet stopped, the Node lost network, the API connection failed, or the host is no longer running.

The troubleshooting paths differ. With `False`, prioritize the reason/message in the Node condition, kubelet logs, and CRI/CNI. With `Unknown`, check the communication path, Lease, host state, and control plane before diving deep into containers.

```text
Illustrative example:
Ready=False   reason=KubeletNotReady
               message=container runtime network not ready ...

Ready=Unknown reason=NodeStatusUnknown
               message=Kubelet stopped posting node status ...
```

Exact messages vary by version and scenario; do not rely solely on string matching to classify failures.

### 5.4. Node-Level Resource Pressure

When kubelet detects resource pressure, it can report the corresponding condition and trigger eviction mechanisms to reclaim resources:

- **`MemoryPressure`:** low available memory; kubelet can reclaim resources or evict Pods according to policy.
- **`DiskPressure`:** the filesystem holding images, container writable layers, logs, or ephemeral data is low on blocks/inodes; this does not automatically mean a PVC is full.
- **`PIDPressure`:** active PIDs are approaching the limit, which can cause process/container creation to fail.

A condition describes Node-level pressure and does not always identify which Pod caused it. You must correlate usage, resource requests/limits, Events, and actual workloads.

## 6. `Ready`, `SchedulingDisabled`, Taints, and Tolerations

When running:

```bash
kubectl get nodes
```

You may see a Node as `Ready,SchedulingDisabled`. This is **not** a new `Ready` condition. `SchedulingDisabled` indicates the Node has `spec.unschedulable: true`, usually set by `kubectl cordon` or a maintenance workflow.

| Scenario | Node `Ready` | Eligible for scheduler to pick for a new Pod? |
| --- | --- | --- |
| Healthy, not cordoned, sufficient resources/constraints | `True` | Possible |
| Cordoned | May still be `True` | Regular Pods are not newly scheduled onto the Node |
| `NotReady` | `False`/`Unknown` | Regular Pods are not scheduled onto it |
| Has `NoSchedule` taint that Pod does not tolerate | May be `True` | No |
| `Ready=True` but insufficient allocatable CPU/RAM | `True` | No for Pods requesting more than remaining resources |

### 6.1. Taints and Tolerations

A Node can carry taints:

```text
node.kubernetes.io/not-ready:NoSchedule
node.kubernetes.io/unreachable:NoSchedule
node.kubernetes.io/memory-pressure:NoSchedule
node.kubernetes.io/disk-pressure:NoSchedule
node.kubernetes.io/pid-pressure:NoSchedule
```

These are **examples of condition-based taints**. The control plane can add or remove taints based on state, and `NoExecute` can be used to handle running Pods when a Node becomes `NotReady` or unreachable. Inspect the actual existing taints directly:

```bash
kubectl get node worker-1 -o jsonpath='{.spec.taints}{"\n"}'
kubectl describe node worker-1
```

A taint defines the Node's effect on Pods; a **toleration** allows a Pod to tolerate a matching taint, but **does not guarantee scheduling** if resources are insufficient, affinity does not match, PVCs are incompatible, or other Pod conditions fail.

For `not-ready` and `unreachable` with the `NoExecute` effect, Kubernetes typically adds a default toleration of **300 seconds** to Pods that do not declare a corresponding toleration. This default behavior can be modified via admission/Pod configuration; Pods with infinite tolerations or special control mechanisms may be handled differently.

### 6.2. Cordon and Drain for Maintenance

Read and mutating operations must be distinguished:

```bash
# Read-only:
kubectl get node worker-1 -o jsonpath='{.spec.unschedulable}{"\n"}'
kubectl describe node worker-1

# The commands below MODIFY the cluster; use only during maintenance workflows:
kubectl cordon worker-1
kubectl drain worker-1 --ignore-daemonsets
kubectl uncordon worker-1
```

- **`cordon`:** marks the Node unschedulable for regular Pods; does not delete running Pods.
- **`drain`:** attempts to evict eligible Pods for maintenance; depends on PodDisruptionBudgets, owning controllers, volumes, DaemonSets, and admission policies. Drain can be blocked or impact availability.
- **`uncordon`:** allows the scheduler to consider the Node again; still requires `Ready=True`, sufficient resources, and no blocking taints/constraints.

**Operational warning:** `drain` can affect services, ephemeral data, and standalone Pods. Do not blindly add `--force`, `--disable-eviction`, or `--delete-emptydir-data` without evaluating PDBs, availability, and data loss. For autoscaler/provider-managed Nodes, follow the platform's runbook.

## 7. Capacity, Allocatable, Request, Limit, and Usage

### 7.1. Definitions

| Term | Observation level | Meaning |
| --- | --- | --- |
| **Capacity** | Node `status.capacity` | Total Node resources advertised by kubelet |
| **Allocatable** | Node `status.allocatable` | Portion of resources available for Pods after Node reservations and policies |
| **Request** | Pod/container spec | Resource amount used for scheduling and relative guarantees |
| **Limit** | Container spec | Configured enforcement ceiling for the relevant resource |
| **Usage** | Actual metrics | CPU, memory, ephemeral storage, etc., actively consumed at a point in time |
| **Scheduler free capacity** | Derived from allocatable minus accounted Pod requests | Remaining requestable capacity for placement; not equal to idle CPU in `kubectl top` |

`status.allocatable` is usually smaller than `status.capacity` because part of CPU, memory, or ephemeral storage is reserved for the OS, kubelet/runtime, and eviction thresholds. For the `pods` resource, allocatable reflects the maximum Pod count advertised by kubelet; it does not mean all Pods have equal resource sizes.

For CPU, **`1 CPU` = one Kubernetes core/vCPU**, and `1000m` equals 1 CPU. Memory and ephemeral-storage are typically expressed in bytes/`Ki`, `Mi`, `Gi`. Other resource quantities may include `hugepages-2Mi`, GPUs, or extended resources advertised by device plugins.

### 7.2. Allocatable Calculation Example

Suppose a Node advertises:

| Resource | Capacity | Illustrative reservation | Allocatable |
| --- | ---: | ---: | ---: |
| CPU | 8 CPU = 8000m | 300m kube + 200m system | **7500m** |
| Memory | 32 GiB | 1 GiB kube + 1 GiB system + 1 GiB reserved for eviction | **29 GiB** |
| Pods | 110 | Pod limit advertised by kubelet | **110** |

Here the numbers are purely illustrative; how kubelet calculates reservations, eviction thresholds, and Pod limits depends on the actual configuration. Do not treat these figures as defaults for every Kubernetes distribution.

Conceptually:

```text
Node Allocatable ≈ Node Capacity
                 - kubeReserved
                 - systemReserved
                 - resource headroom reserved for eviction thresholds
```

Not every resource has the same deductions; read the `status.allocatable` value advertised by kubelet instead of deriving it from the VM size.

### 7.3. Example: Scheduler Rejecting a Pod Despite Idle CPU

A Node has **7500m allocatable CPU**. Pods already assigned to the Node have total CPU requests of **7200m**. A new Pod declares `requests.cpu: 500m`.

```text
Total requests if scheduled = 7200m + 500m = 7700m
Allocatable CPU             = 7500m
Shortfall                   = 200m
=> This Node cannot satisfy the new Pod's CPU request.
```

Even when `kubectl top node` shows actual Node usage of only **1800m**, a standard scheduler will not treat that as 5700m of "slots" by ignoring already-allocated requests. Scheduling is based on **accounted requests** and allocatable, along with other Node/Pod constraints.

For memory, if a Node has 29 GiB allocatable and total memory requests already account for 28 GiB, a new Pod requesting 2 GiB will not be placed on that Node, even if current memory usage is much lower.

In real calculations, pay attention to **Pod overhead**, how init container and app container requests are combined, and special cases such as Pod-level resources if supported by the version/feature. For regular init containers, the scheduler does not simply sum all init-container requests with every app-container request in the same way; use actual scheduling behavior and the spec for accurate evaluation.

### 7.4. Limit Is Not the Primary Criterion for Pod Placement

Pod example:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: cpu-demo
  namespace: lab
spec:
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: "250m"
          memory: "128Mi"
        limits:
          cpu: "1"
          memory: "512Mi"
```

The scheduler typically uses the **250m CPU and 128Mi memory requests** for placement decisions, rather than summing the full `1 CPU/512Mi` limit as a mandatory reservation. A CPU limit can cause throttling if the process tries to exceed its quota; a memory limit can lead to OOM kill if the enforced ceiling is exceeded.

For a container that specifies a limit without a request, Kubernetes may default the request to the limit according to resource and admission rules; a LimitRange can also inject defaults. Therefore always inspect the **Pod spec accepted by the API Server**, not only the initial Git manifest.

Requests/limits help place and bound workloads, but do not by themselves guarantee throughput/latency. A scheduled Pod can still fail due to networking, volumes, images, permissions, or application dependencies.

### 7.5. CPU/Memory Are Not the Only Scheduling Conditions

A Node with plenty of CPU/RAM may still fail to satisfy a Pod because of:

- Incompatible `nodeSelector`, node/pod affinity, topology spread constraints, or zone.
- A taint not tolerated by the Pod.
- An unbound PVC, volume node affinity, or attach/multi-attach constraints.
- Pod count limits (`pods allocatable`), Pod IP limits from CNI, or extended resources (GPUs, hugepages).
- Namespace ResourceQuota, admission policies, or other orchestration constraints preventing Pod creation/acceptance.
- The Node being unschedulable or having unsuitable conditions.

**ResourceQuota** is typically checked during admission when creating/updating a Pod; errors may appear before the scheduler even evaluates Nodes. Do not attribute every `Pending` Pod to a Node allocatable shortage.

## 8. Reading Capacity and Allocatable with kubectl

### 8.1. Retrieving Figures from the Node API

```bash
kubectl get node worker-1 -o jsonpath='{.status.capacity.cpu}{"\n"}{.status.allocatable.cpu}{"\n"}'

kubectl get node worker-1 -o jsonpath='{.status.capacity.memory}{"\n"}{.status.allocatable.memory}{"\n"}'

kubectl get node worker-1 -o jsonpath='{.status.capacity.pods}{"\n"}{.status.allocatable.pods}{"\n"}'

kubectl get nodes -o custom-columns=NAME:.metadata.name,CPU_CAP:.status.capacity.cpu,CPU_ALLOC:.status.allocatable.cpu,MEM_CAP:.status.capacity.memory,MEM_ALLOC:.status.allocatable.memory,PODS:.status.allocatable.pods
```

CPU may appear as `8` or `7500m`, and memory may appear in `Ki` or whatever unit the API returns. Do not misread `Ki` as `Mi` or divide inconsistently.

### 8.2. Reading Allocated Resource Requests on a Node

```bash
kubectl describe node worker-1
```

The `Allocated resources` section typically shows the total requests and limits of Pods accounted for on the Node, for example:

```text
Allocated resources:
  (Total limits may be over 100 percent, i.e., overcommitted.)
  Resource           Requests       Limits
  --------           --------       ------
  cpu                7200m (96%)    11000m (146%)
  memory             27Gi (93%)     36Gi (124%)
```

The percentages here typically correlate to **allocatable**, not usage. Total limits exceeding 100% do not by themselves prove the Node is overloaded; that is the declared overcommit ratio. When a new Pod is `Pending` due to resources, compare this section against the pending Pod's requests and candidate Nodes.

**DaemonSet Pods** also consume CPU/RAM and count toward allocated requests on the Node. When sizing capacity for application workloads, you must account for `kube-system` agents, CNI, log collectors, and monitoring DaemonSets.

### 8.3. Comparing with Actual Usage

```bash
kubectl top nodes
kubectl top node worker-1
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-1
```

`kubectl top` requires the Resource Metrics API (typically provided by Metrics Server) and displays **near-real-time CPU/memory usage**, not a replacement for `status.allocatable`. When the Metrics API is unavailable, `kubectl top` errors out, which does not by itself prove the Node lacks resources.

Two different questions:

- **"Why isn't the Pod scheduling?"** → Node allocatable, total requests, Conditions, Taints, Pod Events, and scheduling constraints.
- **"Is the Node under high load?"** → Usage over time, pressure conditions, memory/disk/PID metrics, and workloads.

A Node with high allocated requests but low usage may legitimately have capacity reserved for workloads that need to burst. Right-sizing requests requires observing load over time and application SLO requirements, not a single `top` snapshot.

## 9. Kubelet Reservations and Their Impact on Allocatable

Kubelet can be configured to reserve resources for system processes and Kubernetes node agents:

```yaml
# Illustrative KubeletConfiguration snippet,
# not an API manifest for kubectl apply.
kubeReserved:
  cpu: "300m"
  memory: "1Gi"
  ephemeral-storage: "1Gi"
systemReserved:
  cpu: "200m"
  memory: "1Gi"
  ephemeral-storage: "1Gi"
evictionHard:
  memory.available: "1Gi"
  nodefs.available: "10%"
  imagefs.available: "15%"
maxPods: 110
```

In this example:

- **`kubeReserved`** reserves resources for kubelet, the container runtime, and certain node-level Kubernetes components per policy.
- **`systemReserved`** reserves resources for the OS and non-Kubernetes daemons.
- **`evictionHard`** defines pressure thresholds that cause kubelet to perform reclamation/eviction via supported mechanisms.
- **`maxPods`** affects the maximum Pods advertised and related operational limits.

This is a **conceptual configuration, not to be applied verbatim**. When changing eviction thresholds, read the full running configuration because, depending on the version/setup, supplying a new set of thresholds may unintentionally override defaults. The exact semantics of Node Allocatable and enforcement (such as `enforceNodeAllocatable`) also depend on kubelet and cgroup configuration.

Kubernetes does not automatically turn reserved CPU/RAM into physically isolated resources. Reservations affect how much the scheduler can allocate; actually guaranteeing system limits also depends on cgroups, how services run, and enforcement. If kubelet or system daemons consume more than reserved, the Node can still experience pressure.

Changing kubelet configuration is an infrastructure operation requiring a node pool upgrade/rollout workflow; do not edit production Nodes en masse directly without assessing capacity and impact on running Pods.

## 10. Diagnostic Workflow for Unregistered or `NotReady` Nodes

### 10.1. Case A: Host Exists but `kubectl get nodes` Does Not List the Node

**Primary hypothesis:** kubelet has not yet connected or authenticated successfully.

Inspection sequence:

1. Confirm the right cluster/context, host provisioning time, and expected Node name.
2. Check on the host whether kubelet/CRI are running, plus API Server endpoint config, DNS, routes/firewalls, and time synchronization.
3. In the cluster, check pending CSRs (if using TLS bootstrap) and related Events.
4. On an authorized host, inspect kubelet logs and client certificate/connection errors.
5. Verify against the platform's join procedure (kubeadm, managed node group, or custom provisioning); do not manually register a Node object to mask authentication failures.

Read-only cluster commands:

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get csr
kubectl get events -A --sort-by=.metadata.creationTimestamp
```

Example log check on a systemd-based Linux host (requires appropriate host privileges):

```bash
sudo systemctl status kubelet
sudo journalctl -u kubelet --since "2026-11-29 08:00:00 UTC" --no-pager
```

With managed Kubernetes, direct journal access may be restricted; use the provider's node diagnostics mechanisms. Never approve CSRs from unknown sources, disable CA verification, or leak bootstrap tokens in logs/tickets.

### 10.2. Case B: Node Object Exists but `Ready=False`

Gather evidence:

```bash
kubectl describe node worker-2
kubectl get node worker-2 -o yaml
kubectl -n kube-node-lease get lease worker-2 -o yaml
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-2
```

If the Node condition reports `container runtime network not ready`, inspect CRI status, CNI configuration, CNI DaemonSet, and corresponding logs. If the condition reports another kubelet error, follow the reason/message and cross-check kubelet journal, runtime, and node filesystem.

Do not assume "just restart kubelet" or "delete the Node object" is the right fix. If CNI is not set up, the runtime uses the wrong cgroup driver, or kubelet lacks API permissions, the Node can become `NotReady` again immediately after restarting.

### 10.3. Case C: `Ready=Unknown`, Stale Lease

The typical investigation focuses on reachability:

1. Is the Node still running in the provider/host? Were there reboot, drain, autoscaler replacement, or power-loss events?
2. Does the Node still have a network path to the control plane? Are TLS/certificates still valid?
3. Is kubelet running or OOM/hung? Is there node-level pressure?
4. Are the API Server and control plane overloaded, causing multiple Nodes to lose heartbeats simultaneously?
5. Are workloads on the Node impacted, and are Pods on other Nodes serving traffic?

The node controller may add the `unreachable` taint and handle Pods per Node lifecycle/toleration policy. Do not conclude from `Unknown` alone that containers on the machine have definitely stopped; the control plane may simply have **lost observability of the Node**.

## 11. Diagnosing Pressure and `Pending` Pods Due to Scheduling

### 11.1. `MemoryPressure`, `DiskPressure`, `PIDPressure`

```bash
kubectl describe node worker-2
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-2
kubectl get events -A --sort-by=.metadata.creationTimestamp
kubectl top node worker-2
```

Follow-up steps by symptom:

| Node condition | Signals to correlate | Investigation path |
| --- | --- | --- |
| `MemoryPressure=True` | Memory usage, kubelet eviction, `OOMKilled`, requests/limits | Memory leaks, oversubscription, system daemons |
| `DiskPressure=True` | Node filesystem blocks/inodes, logs, images, writable layers, `emptyDir` | Ephemeral storage full, image/log retention, node disk |
| `PIDPressure=True` | Process count, fork/thread growth, kubelet/CRI process failures | Worker spawning excessive processes/threads, cgroup PID quota |
| `NetworkUnavailable=True` | CNI readiness, routes/interfaces, cloud networking | Pod network not ready or not fully initialized |

Use `kubectl top` if the metrics API is available; if missing or Pods are not running, cross-check node/kubelet and provider metrics. Do not use `DiskPressure` to conclude a PVC is full: this condition relates to filesystems monitored by kubelet on the Node, whereas a PVC can use an independent backend.

### 11.2. Node `Ready=True` but Pod `Pending` with `Insufficient cpu`

Suppose Pod `invoice-worker` cannot be scheduled:

```bash
kubectl -n billing get pod invoice-worker -o wide
kubectl -n billing describe pod invoice-worker
kubectl describe node worker-1
kubectl get nodes -o custom-columns=NAME:.metadata.name,CPU_ALLOC:.status.allocatable.cpu,MEM_ALLOC:.status.allocatable.memory,PODS:.status.allocatable.pods
```

Example Event message:

```text
Warning FailedScheduling
0/3 nodes are available: 2 Insufficient cpu,
1 node(s) had untolerated taint ...
```

This scenario involves two distinct causes across different Node groups: Nodes lacking CPU request capacity and a Node with a taint the Pod does not tolerate. You cannot simply fix one taint and assume the Pod will schedule; all candidate Nodes must be analyzed.

**How to read the output:**

1. In `describe pod`, locate the exact `FailedScheduling` reason/message, Pod requests, node selectors/affinity, and tolerations.
2. In `describe node`, inspect allocatable, Allocated resources, Taints, Conditions, and the list of running Pods.
3. Compare the Pod's requirements against the remaining request capacity on each eligible Node.
4. If capacity must be increased, evaluate node pool autoscaling, Node sizing, workload distribution, and configured requests based on historical data.
5. Also check volume topology, quotas, and Pod count when CPU is not the sole blocker.

**Avoid arbitrarily raising limits or removing requests.** Limits affect runtime enforcement, while requests help the scheduler prevent excessive overcommit for workloads with real demand. Right-sizing requires historical usage data, HPA/VPA policies, and performance requirements.

### 11.3. Scenario D: Node `Ready=True` but `SchedulingDisabled`

Inspect:

```bash
kubectl get node worker-3 -o jsonpath='{.spec.unschedulable}{"\n"}'
kubectl get node worker-3 -o jsonpath='{.spec.taints}{"\n"}'
kubectl describe node worker-3
```

If the Node was cordoned for maintenance, restore scheduling only after an operator confirms maintenance is complete, the Node is Ready, and resources are sufficient. `uncordon` is a **cluster-mutating operation**; do not run it simply because a table shows `SchedulingDisabled` without checking the maintenance plan or node autoscaler activity.

## 12. Comprehensive Scenario: Adding a Node but Deployment Still Lacks Replicas

**Illustrative context:** Deployment `checkout` in namespace `shop-prod` declares 6 replicas. The cluster previously had two workers nearly full on CPU requests. The system provisioned `worker-3`, yet the Deployment still has only 4 available replicas.

**Observed signals:**

| Signal | Illustrative finding | Meaning |
| --- | --- | --- |
| Provider console | VM `worker-3` is running | Host exists; insufficient to prove Node is Ready |
| `kubectl get nodes` | `worker-3 NotReady` | API has the Node, but the Node is not ready |
| Node condition | `Ready=False`, message CNI not initialized | Pod networking must be fixed first |
| Node allocatable | `7500m CPU / 29Gi memory` | Expected resources once Node becomes ready |
| Event `FailedScheduling` | `Insufficient cpu` on two old Nodes; `NotReady` on new Node | No eligible Node satisfies Pod requests |
| Deployment status | `availableReplicas=4`, `spec.replicas=6` | Desired state has not converged |

**Proper layered remediation:**

1. Capture `worker-3` Node conditions and Lease, CNI Pods, and kubelet/runtime logs.
2. Identify the networking root cause and complete CNI setup per the cluster runbook.
3. Observe `Ready=True`, taints/unschedulable, and `allocatable` on the new Node.
4. Verify whether `Pending` Pods get assigned to the Node by the scheduler; also check image pulls, readiness, volumes, and resource requests.
5. Confirm the Deployment scales up to full available replicas and application error rate and latency recover.

**Do not skip verification after the Node becomes Ready.** A Node eligible for scheduling does not prove Pods have started, become Service endpoints, or meet business workload requirements.

## 13. Common Mistakes

| Mistake | Consequence | Correct interpretation |
| --- | --- | --- |
| Treating VM Running as Node Ready | Overlooks kubelet/TLS/CNI issues | Check Node object, Lease, Ready condition |
| Assuming a Node in the API can already accept Pods | Overlooks `NotReady`/taints/cordon | Read Conditions, `spec.unschedulable`, and Taints |
| Treating every `True` condition as healthy | Misreads pressure conditions | `Ready=True` is good; pressure conditions should normally be `False` |
| Confusing `Ready=Unknown` with "machine definitely powered off" | Risk of wrong action on network/API loss | Cross-check host, kubelet, Lease, control plane |
| Subtracting `kubectl top` from `capacity` to find scheduling slots | Cannot explain `Insufficient cpu` | Compare against `allocatable` and total Pod requests |
| Treating `limits` as what the scheduler must reserve | Misjudges overcommit | Scheduler primarily evaluates requests and Pod constraints |
| Assuming a toleration forces a Pod onto a tainted Node | Ignores insufficient resources/affinity/volumes | Toleration only allows bypassing a taint barrier |
| Deleting Pods/Nodes to fix every `NotReady` | Can cause outages or ephemeral data loss | Check kubelet/CRI/CNI/node pressure and runbooks |
| Treating `DiskPressure` as a full PVC | Expands PVCs in the wrong place | Investigate nodefs/imagefs, logs, writable layers, `emptyDir` |
| Ignoring DaemonSets when sizing capacity | App Pods get stuck `Pending` after scaling | DaemonSets also have requests assigned on the Node |
| Ignoring Pod UID / Node UID during node replacement incidents | Mixes Events/logs from an earlier lifecycle | Record UIDs, providerID, and timestamps |

## 14. Safe Observation Lab Exercise

**Requirements:** A lab/staging cluster or read-only access to an authorized cluster; several Nodes in a stable state. No Node creation or deletion is needed to complete the exercise.

### Step 1 — Identify the Node List

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get node <node-name> -o yaml
```

Record Node name/UID, kubelet version, runtime, addresses, labels, and `providerID` if present.

### Step 2 — Record Status and Lease

```bash
kubectl get node <node-name> -o jsonpath='{range .status.conditions[*]}{.type}{"="}{.status}{" "}{.reason}{"\n"}{end}'
kubectl -n kube-node-lease get lease <node-name> -o yaml
kubectl get node <node-name> -o jsonpath='{.spec.unschedulable}{"\n"}{.spec.taints}{"\n"}'
```

Explain why the `Ready` condition, resource pressure, cordon state, and taints represent different perspectives.

### Step 3 — Distinguish Capacity, Allocatable, and Usage

```bash
kubectl describe node <node-name>
kubectl get node <node-name> -o jsonpath='{.status.capacity}{"\n"}{.status.allocatable}{"\n"}'
kubectl top node <node-name>
```

If `kubectl top` errors due to a missing Metrics API, note the missing component and still complete the capacity/allocatable comparison. From `Allocated resources`, estimate remaining requestable capacity and explain why it differs from actual CPU/RAM usage.

### Step 4 — Find Scheduling Evidence in a Pod

```bash
kubectl get pods -A --field-selector=status.phase=Pending -o wide
kubectl -n <namespace> describe pod <pending-pod>
```

If no `Pending` Pod exists, use a hypothetical scenario: Node allocatable CPU 7500m, total requests 7200m, new Pod requests 500m. Conclude the Pod cannot be placed on that Node **due to CPU**, without needing to create an intentionally failing Pod.

### Step 5 — Write an Operational Summary

A completed lab report should state:

1. Which Node, which UID, timestamp, and `Ready/Pressure/Lease` status.
2. Whether there is any notable `SchedulingDisabled`, taint, or constraint.
3. Capacity and allocatable for CPU, memory, and pods; allocated requests.
4. Whether a hypothetical Pod with specific requests can schedule onto that Node, and why.
5. If an incident occurred, the next **read-only** investigation step and evidence to collect.

**Completion criteria:** you can explain why a registered Node differs from a ready Node, classify Conditions/taints/cordon, and calculate allocatable capacity using allocatable/requests without confusing it with usage.

## 15. Node Operations Checklist

| Question | Verification source |
| --- | --- |
| Has the host been registered by kubelet? | `kubectl get nodes`, CSR, kubelet/provisioning logs |
| Is the Node still sending heartbeats? | `kube-node-lease`, Node status, network path to API |
| Is the Node ready to run Pods? | `Ready`, runtime/CNI, Conditions |
| Is the Node under resource pressure? | `MemoryPressure`, `DiskPressure`, `PIDPressure` |
| Is the Node cordoned or tainted? | `spec.unschedulable`, `spec.taints` |
| Does the scheduler still have resources to place Pods? | `status.allocatable`, `Allocated resources`, Pod requests |
| Is current usage consistent with expectations? | `kubectl top`, historical metrics, node monitoring |
| Is a Pod `Pending` due to the Node or another constraint? | Pod `describe`, Events, affinity, taints, volumes |
| Is the Node being replaced/upgraded by the provider? | Node UID/providerID, autoscaler, provisioning/upgrade history |
| After Node remediation, has the workload recovered? | Pod Ready, Deployment available, Service endpoints, application SLI |

## 16. Key Takeaways

**Node registration** creates the identity and object for kubelet to participate in orchestration; **Node conditions** and **Lease** reflect readiness, pressure, and reachability; **allocatable** tells kube-scheduler which resources it can consider when placing Pods. During diagnosis, distinguish each layer: a Node object that is `NotReady`, a `Ready` Node that is cordoned/tainted, or a Node healthy on conditions that lacks request capacity for new Pods.

When operating Kubernetes, rely on evidence from **Node status, Lease, kubelet/CRI/CNI, Pod Events, specs/requests, and usage metrics** to identify root causes. Decisions such as adding nodes, tuning reservations, cordoning/draining, or adjusting requests must evaluate impact on Deployment desired state and application availability, avoiding ungrounded changes that only treat symptoms.
