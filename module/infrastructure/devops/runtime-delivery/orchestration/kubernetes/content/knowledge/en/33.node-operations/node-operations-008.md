# Adding, Replacing, or Removing Nodes and Managing Underlying Machine Lifecycles

In Kubernetes, a **Node** is an API resource representing a machine capable of running Pods, whereas the real machine may be a VM, cloud instance, bare-metal server, or an entity provisioned by an infrastructure manager. **Adding or deleting a Node object does not equate to creating or destroying a machine**. Kubelet on the machine registers the Node and reports status to the control plane; the infrastructure provisioning layer (cloud node pool, autoscaler, Machine controller, Terraform, or bare-metal management) owns the compute lifecycle. Confusing these two layers can lead operators to delete the wrong resource, disconnect Pods, or leave a stateful workload with two writers simultaneously writing to the same volume.

This lesson belongs to the **Node Operations** chapter of the orchestration module. After this lesson, you will be able to plan node additions, replace failed/aging nodes, and safely decommission nodes; distinguish `Ready`, `NotReady`, and `SchedulingDisabled` states; understand `cordon`, `drain`, `uncordon`, PodDisruptionBudgets (PDBs), DaemonSets, PVCs, and autoscaler boundaries; and verify that the **underlying machine, Node object, and workloads** all reached desired state.

> **Environment conventions:** examples use a test cluster, node `worker-2`, namespace `app`, and Deployment `web`. Most initial commands are read-only; mutating commands like `cordon`, `drain`, `uncordon`, deleting a Node, or infrastructure operations are clearly marked. Always substitute exact resource names and confirm permissions and runbooks before acting in production.

## 1. Two Lifecycles to Coordinate: Kubernetes Node and Physical/Virtual Machine

### 1.1. Path from a New Machine to a Running Pod

```mermaid
flowchart TD
    I["IaC / Node pool / Autoscaler / Machine Admin"] --> M["Create VM / Instance / Bare-metal server"]
    M --> B["Prepare OS, runtime, kubelet, network, identity"]
    B --> J["Kubelet starts and registers Node with API server"]
    J --> N["Node object: labels, taints, capacity, conditions"]
    N --> R{"Node Ready and eligible for scheduling?"}
    R -->|No| X["Check kubelet, CNI, runtime, taints, capacity"]
    R -->|Yes| S["Scheduler can select Node for matching Pods"]
    S --> P["Kubelet creates Pods via runtime, CNI, and CSI"]
    P --> W["App Ready and receiving traffic"]
    N -.-> O["Node controller / cloud-controller-manager"]
    O -.-> N
```

Infrastructure supplies **compute**; kubelet supplies **cluster membership**; the scheduler decides which Pods land on the Node; CNI and CSI give Pods networking and storage. In self-managed clusters, operations teams handle bootstrap and join; in managed clusters, node pools or provider controllers automate many of those steps.

A Node can exist in the API yet fail to run Pods because kubelet is unhealthy, container runtime fails, CNI is unready, startup taints remain, or Pod resource/topology constraints mismatch. Conversely, a running cloud VM is **not guaranteed** to have registered as a Node.

### 1.2. Distinguishing the Entities

| Entity | Who typically manages it? | What does deleting/modifying affect? |
| --- | --- | --- |
| **`Node` object** in Kubernetes API | Registered by kubelet; permitted status fields updated by control plane/controllers | Deleting the object only removes the API record; **does not guarantee** the VM/instance shuts down |
| **Kubelet** on the machine | Node agent/runtime, machine config management, or node image | Stopping kubelet halts heartbeats and Pod orchestration; app processes may keep running |
| **VM, cloud instance, bare-metal machine** | Cloud provider, node group, autoscaler, Machine API, or infra admin | Stopping/terminating the machine destroys compute and can lose local data |
| **Node group / pool / MachineSet** | Machine provisioner, IaC, and autoscaler depending on cluster | Adjusts count, image/version, zones, machine type; can create/destroy multiple nodes |
| **Pods on the Node** | Scheduler, kubelet, and workload controllers (Deployment, StatefulSet, Job...) | When a node leaves the cluster, Pods usually must terminate/recreate per controller and state |
| **PV/PVC, storage backend** | CSI, storage controller, and backend | Data has its own lifecycle; removing a node does not guarantee detach, fencing, or data migration |

Cluster API deployments may use `Machine` / `MachineDeployment` CRDs to manage machines. Managed clusters may call equivalent resources *node pools*, *managed node groups*, *autoscaling groups*, or custom structures. **Do not assume every cluster has Cluster API or a specific autoscaler installed.**

### 1.3. Worker Nodes vs. Control-Plane Nodes

This lesson focuses primarily on **worker nodes**. Replacing a control-plane node can involve etcd quorum, certificates, API server endpoints, and HA mechanisms; platform-specific procedures must be followed. Never apply a worker deletion runbook to arbitrarily remove a control-plane node, especially in self-managed clusters.

In managed clusters, control-plane nodes are usually operated by the provider while users manage worker pools through supported interfaces. In self-managed clusters, platform teams own both, yet backup/quorum criteria and replacement sequencing are completely different.

## 2. Reading Node Health and Workload Capacity

### 2.1. Nodes Do Not Have a "Phase" Like Pods

`kubectl get nodes` usually displays `Ready`, `NotReady`, or `Ready,SchedulingDisabled`. This is a **summary of conditions and scheduling flags**, not a single phase capturing every issue.

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl describe node worker-2
kubectl get node worker-2 -o yaml
```

Key fields:

| Field | Meaning |
| --- | --- |
| `metadata.name` | Node identity in Kubernetes; must match the physical/virtual machine before any action |
| `metadata.uid` | UID of the Node object; helps detect an object deleted and re-registered with the same name |
| `spec.providerID` | Instance identifier populated by cloud provider/cloud-controller-manager if present |
| `status.addresses` | Node addresses known to Kubernetes, such as InternalIP/Hostname |
| `status.nodeInfo` | Kubelet version, container runtime, OS image, kernel, and CPU architecture |
| `status.conditions` | Assessments such as `Ready`, `MemoryPressure`, `DiskPressure`, `PIDPressure` |
| `status.capacity` | Total resources reported by the Node |
| `status.allocatable` | Resources available for Pods after reservations/related overhead |
| `spec.unschedulable` | `true` when cordoned; scheduler does not place new regular Pods there |
| `metadata.labels`, `spec.taints` | Labels and constraints governing which Pods may run |
| `status.volumesAttached` / `volumesInUse` | Indicators of volumes used by the Node when reported by plugins |

Kubelet reports heartbeats/status; many clusters also use `Lease` objects in `kube-node-lease` for lighter heartbeat updates. When permitted:

```bash
kubectl -n kube-node-lease get lease worker-2 -o yaml
kubectl get node worker-2 -o jsonpath='{.status.conditions[?(@.type=="Ready")].status}{"\n"}'
kubectl get node worker-2 -o jsonpath='{.spec.unschedulable}{"\n"}'
kubectl get node worker-2 -o jsonpath='{.spec.providerID}{"\n"}'
```

`Ready=Unknown` usually indicates the control plane is no longer receiving reliable updates from the Node, **not proof that the machine powered off**. A Node cut off from the API server can still run processes and write to storage. `Ready=False` can reflect runtime, network, or specific condition failures; inspect `reason`, `message`, Events, and kubelet logs if authorized.

Pressure conditions must also be read with the right polarity: `DiskPressure=False` means **no** disk pressure detected; `MemoryPressure=True` indicates memory pressure. Automatic taints like `node.kubernetes.io/not-ready` and `unreachable` affect scheduling and eviction; each taint has distinct roles, semantics, and timing.

### 2.2. A `Ready` Node May Still Not Be Able to Run New Pods

A `Ready=True` Node may be skipped by the scheduler because of:

- `spec.unschedulable=true` from `cordon`;
- `NoSchedule`/`NoExecute` taints not tolerated by the Pod;
- Pod `requests.cpu` or `requests.memory` exceeding remaining `allocatable` capacity;
- Node Pod/IP count reaching limits or CNI/IPAM address exhaustion;
- Unsatisfied `nodeSelector`, node affinity, topology spread, or pod anti-affinity;
- PV `nodeAffinity` restricting placement to another Node/zone;
- PodSecurity/admission, quotas, or other constraints blocking Pod creation/placement.

```bash
kubectl describe node worker-2
kubectl get nodes --show-labels
kubectl get pods -A --field-selector spec.nodeName=worker-2 -o wide
kubectl -n app get pods -o wide
kubectl -n app get events --sort-by=.metadata.creationTimestamp
```

`Allocatable` is **not remaining free capacity at read time**; the scheduler tracks committed resource requests, whereas `kubectl top node` (when Metrics Server runs) only reports recent usage. A Node with low CPU usage yet high committed CPU requests still cannot accept more Pods.

### 2.3. Verifying Permissions Before Making Changes

```bash
kubectl auth can-i get nodes
kubectl auth can-i patch nodes
kubectl auth can-i delete nodes
kubectl auth can-i list pods --all-namespaces
kubectl auth can-i create pods/eviction -n app
kubectl auth can-i get poddisruptionbudgets -n app
```

Kubernetes API permission checks **do not prove permission to operate machines** in AWS/GCP/Azure, hypervisors, or bare-metal tooling. Cordon/drain permissions and instance deletion permissions typically belong to separate roles. If provisioned via GitOps/IaC, the node pool's source configuration must also be updated; otherwise the machine may be automatically recreated.

## 3. Planning Before Adding or Replacing a Node

### 3.1. Set Goals and Acceptance Criteria

Common drivers include adding capacity, replacing faulty machines, upgrading OS/kernel/runtime/kubelet, rotating images/certificates, shifting availability zones, reducing cost, or retiring unsupported instance types. Each goal needs clear criteria:

- **Capacity:** sufficient added `allocatable`, Pod/IP limits, CPU/memory, ephemeral storage, and volume attachment limits.
- **Topology:** right region/zone, pool, CPU architecture, architecture-specific images, topology labels, and PV locality.
- **Availability:** maintain Ready Pods, connections, and critical requests during transitions without losing quorum.
- **Versions:** kubelet/container runtime/CNI/CSI and OS image must stay within the compatibility matrix for the control plane and add-ons.
- **Security:** valid bootstrap identity, least-privilege IAM/workload identity, patches, and disk encryption per policy.
- **Observability:** node metrics, logs, runtime stats, and Events appear immediately upon registration.
- **Rollback:** if new Nodes fail to reach Ready or Pods fail, ability to halt rollout, preserve old Nodes, and fix the pool/image.

Never add Nodes to solve `Pending` Pods without reading Events first: if Pods fail with `FailedScheduling` due to bad affinity or unbound PVCs, adding another identically configured machine will not change the outcome.

### 3.2. Check Scheduling Requirements and Real Capacity

```bash
kubectl get nodes -o wide
kubectl describe node worker-2
kubectl -n app describe pod <pending-pod>
kubectl -n app get deployments,statefulsets
kubectl get storageclasses
kubectl get pv
```

Placeholders like `<pending-pod>` must be replaced with actual Pod names. `kubectl get pv` is cluster-scoped and may be denied by RBAC. If the issue is `0/5 nodes available: insufficient cpu`, compare committed CPU requests against the new Node's resources. If `node(s) had volume node affinity conflict`, inspect PV zone/locality. If caused by dedicated GPU taints, new Nodes need matching hardware, labels, and taints—not merely higher node counts.

**Headroom and failure domains:** three replicas on a single Node do not survive losing that Node. When replacing a Node, reserve headroom for relocated Pods and verify Node/zone spread. `topologySpreadConstraints`, affinity, and PDBs express those goals, yet scheduling resilience must be verified under node-loss scenarios.

### 3.3. Standardize Machine Images and Configuration

A new machine eligible to join typically requires:

1. Supported OS/kernel, time synchronization, DNS, and required routing.
2. Container runtime such as containerd and kubelet with matching cgroup/CRI configuration.
3. Matching cluster CNI; proper IPAM, Pod CIDR, MTU, and policies.
4. CSI node plugin and backend access permissions if workloads use volumes.
5. Kubelet configuration, certificate/bootstrap identity, and secure connectivity to the API server.
6. Labels, taints, `providerID`/instance identity, and topology matching design.
7. Node metrics, logging, endpoint hardening, and firewalls per standard.

Avoid cloning a machine to "look like an old Node" by copying individual certificates, private keys, or machine identities; kubelet identity and bootstrap trust must follow supported provisioning flows. Never store bootstrap tokens or kubeconfigs containing credentials in public docs or tickets.

## 4. Adding a Node: Act at the Infrastructure Layer First, Verify in Kubernetes Second

### 4.1. In Managed Clusters with Node Pools

Typical workflow:

1. Inspect desired node pool config: machine type, zone, image, labels, taints, autoscaling bounds, and target count.
2. Modify config via **the organization's IaC or node pool API**; if an autoscaler manages pool size, avoid conflicting manual edits.
3. Monitor provisioning, bootstrapping, and API server registration.
4. Verify Node `Ready`, accurate `providerID`/IP, and healthy CNI/CSI DaemonSets.
5. Confirm matching Pods schedule cleanly and networking and storage actually work.
6. Update change/incident records and consider rollback if new Nodes fail.

Component names differ across EKS, GKE, AKS, and other systems—e.g., managed node group, node pool, autoscaling group, or provisioning-controller NodePool. **There is no generic `kubectl create node` command to spin up VMs.** Cluster API deployments may expose a `Machine` custom resource; inspect/modify it only if that CRD is actually installed and within your delegated authority.

### 4.2. In Self-Managed Clusters

In `kubeadm` clusters, adding a worker typically involves provisioning a machine, installing matching runtime/kubelet versions, preparing networking, and running the `kubeadm join` command **provided by cluster administration** with valid endpoint and token/discovery certificate hash. Exact commands depend on cluster, version, and bootstrap method; never put live tokens/certificates in documentation.

Illustrative general shape—**cannot be run verbatim**:

```text
# Run on the new worker machine per the cluster's bootstrap docs:
kubeadm join <api-endpoint> --token <short-lived-bootstrap-token> \
  --discovery-token-ca-cert-hash sha256:<trusted-ca-hash>
```

After joining, do not stop at confirming the Node name appears in the API. Verify kubelet, container runtime, CNI, CSI, DNS, firewalls, and real workloads behave properly. Resetting or removing `kubeadm` configuration is a distinct process from deleting the Node API object and must follow its own runbook when **decommissioning** machines.

### 4.3. Verifying a New Node

```bash
kubectl get nodes -o wide
kubectl describe node <new-node>
kubectl get node <new-node> -o yaml
kubectl get pods -A --field-selector spec.nodeName=<new-node> -o wide
kubectl get events -A --sort-by=.metadata.creationTimestamp
```

Verify:

| Check | Pass criteria |
| --- | --- |
| Identity | Node name, UID, InternalIP, and `providerID` match the exact instance/machine |
| Kubelet and runtime | Stable `Ready=True`, compatible versions and runtime |
| Labels/taints | Correct node pool, zone, architecture, role; startup taints cleared per process |
| Network | CNI Pods healthy on Node; Pods have valid network/DNS/Service connectivity |
| Storage | CSI node plugin registered if needed; Pods can mount compatible PVCs |
| Capacity | `allocatable` and Pod/IP/volume limits match calculations |
| Scheduling | Test/authorized workload Pods can run and reach Ready |
| Observability | Logs, metrics, Node conditions, and alerts are reporting |

A `Ready` new Node whose sandboxes fail with `FailedCreatePodSandBox` can indicate CNI/IPAM problems. Pods stuck `ContainerCreating` with `FailedMount` can indicate CSI problems. Resolve these before moving critical workloads off old Nodes.

## 5. Replacing Nodes: "Provision Replacement → Shift Traffic → Reclaim Old Machine"

Node replacement happens when rotating images/versions, swapping faulty VMs, or retiring non-compliant instances. In production clusters, the **safe sequence** ensures replacement capacity exists, stops new scheduling on the old Node, performs controlled eviction, verifies workload stability, and only then removes compute.

```mermaid
flowchart TD
    A["Assess old Node: owner, pods, volumes, PDBs"] --> B["Provision replacement Node/capacity"]
    B --> C{"New Node Ready and fits workloads?"}
    C -->|No| D["Pause replacement; fix bootstrap/CNI/CSI/capacity"]
    C -->|Yes| E["Cordon old Node"]
    E --> F["Controlled drain via Eviction API where applicable"]
    F --> G{"Pods moved and service healthy?"}
    G -->|Not yet| H["Handle PDBs, shutdown, local data, storage, quorum"]
    H --> F
    G -->|Yes| I["Verify old processes, PVC detach, traffic, state"]
    I --> J{"Safe to destroy machine?"}
    J -->|No| K["Halt and escalate to infra/storage"]
    J -->|Yes| L["Remove old machine from node pool / terminate per runbook"]
    L --> M["Clean up Node API if needed; confirm no orphan resources"]
```

The diagram captures decision points, not an automated script. The "Halt" branch is critical for StatefulSets, unreachable Nodes, or unfenced volumes.

### 5.1. Listing Pods Actually Running on the Node

```bash
kubectl get pods -A --field-selector spec.nodeName=worker-2 -o wide
kubectl describe node worker-2
kubectl get pdb -A
kubectl get pv
kubectl get volumeattachments.storage.k8s.io
```

Do not rely only on `kubectl get pods -n app`; a Node may run Pods across multiple namespaces, system DaemonSets, StatefulSets, Jobs, logging agents, storage plugins, and controller-less Pods.

Impact classification:

| Pod type on Node | What to check before draining? |
| --- | --- |
| **Deployment/ReplicaSet** | Ready replicas, replacement capacity, rolling update state, and readiness |
| **StatefulSet** | Ordinals, PDBs, quorum/leader, PVC/CSI, old writer safety, and detach times |
| **Job/CronJob** | In-flight tasks, checkpoints, retries/acks, and idempotency |
| **DaemonSet** | Accept agent stops on machine termination; `drain --ignore-daemonsets` skips DaemonSet Pods |
| **Static Pod / mirror Pod** | Not handled by standard drain like controller Pods; follow owner component runbook |
| **Pod without controller** | Not auto-recreated after deletion; requires its own replacement plan |
| **Pod using `emptyDir` / local volume** | Node-local data may be lost; confirm disposable or migrated |
| **Pod with PVC/PV** | Access mode, topology, VolumeAttachment, and clean app shutdown |

Nodes with GPUs, local disks, network attachments, or special topologies may prevent Pods from relocating to another "Ready" Node whose scheduling properties differ.

### 5.2. Cordon: Preventing New Regular Pods from Landing on the Node

**Cluster-mutating command; run only when authorized:**

```bash
kubectl cordon worker-2
```

Cordon sets `spec.unschedulable=true`. This stops the scheduler from placing new regular Pods onto the Node; it **does not stop running Pods** and does not block every Pod creation mechanism (such as DaemonSets or direct binding).

Verify:

```bash
kubectl get node worker-2
kubectl get node worker-2 -o jsonpath='{.spec.unschedulable}{"\n"}'
kubectl get pods -A --field-selector spec.nodeName=worker-2 -o wide
```

If node replacement is canceled and the old Node is confirmed healthy, re-enable scheduling:

```bash
# Mutating command: uncordon only when Node is fit for workloads.
kubectl uncordon worker-2
```

Never uncordon a Node with broken kubelet, network, or storage, or one quarantined for security reasons.

### 5.3. Drain: Controlled Relocation or Stopping of Pods

**Cluster-mutating command; run only within approved maintenance/runbook windows:**

```bash
kubectl drain worker-2 --ignore-daemonsets --timeout=15m
```

`kubectl drain` normally cordons the Node first and then uses the **Eviction API** for eligible Pods so PDBs can regulate voluntary disruptions. It waits for scoped Pods to leave the Node until timeout or completion; drain reporting success does not substitute for checking application or storage health.

Options to understand accurately:

| Option | Meaning | Operational note |
| --- | --- | --- |
| `--ignore-daemonsets` | Skips DaemonSet-managed Pods during drain | **Does not delete** DaemonSet Pods; agents stop when machine shuts down |
| `--delete-emptydir-data` | Allows draining Pods holding `emptyDir` data | Accepts **losing `emptyDir` data**; use only after confirming safety |
| `--force` | Allows drain to continue past Pods without managing controllers | **Not equivalent** to `kubectl delete pod --force --grace-period=0`; does not guarantee recreation |
| `--disable-eviction` | Uses delete instead of Eviction API | Can **bypass PDB protections**; do not use for routine PDB bypasses |
| `--grace-period` | Overrides graceful termination period for drained Pods (if supported/used) | Do not arbitrarily shorten for apps handling active transactions |
| `--timeout` | Limits how long the client waits for drain | Timeout does not prove Pods stopped or the node is safe |
| `--pod-selector` | Filters target Pods | May leave Pods behind; do not use as proof the Node is empty |

Pods with `emptyDir`, unmanaged Pods, or PDBs may stop drain with warnings. Treat that as a signal to **evaluate the cause**, not an invitation to pile on every force flag at once.

Example only when the app team confirms `emptyDir` holds regenerable cache:

```bash
# Only for a drain reviewed and approved to lose emptyDir data.
kubectl drain worker-2 --ignore-daemonsets --delete-emptydir-data --timeout=15m
```

Avoid reflexively adding `--force` and `--disable-eviction` to "get past" errors. They can destroy workloads or breach availability objectives.

### 5.4. PodDisruptionBudget (PDB) and Headroom

PDBs bound certain **voluntary** disruptions when components use the Eviction API. For example, a 3-replica app with PDB `minAvailable: 2` has `disruptionsAllowed` equal to 0 if only 2 Pods are currently healthy; draining a Pod covered by that PDB may be rejected/delayed.

```bash
kubectl get pdb -A
kubectl -n app describe pdb web-pdb
kubectl -n app get deployment web -o wide
kubectl -n app get pods -o wide
```

Check `currentHealthy`, `desiredHealthy`, `disruptionsAllowed`, and the PDB selector; confirm the PDB actually selects the Pods being moved. **A PDB does not protect against Node crashes, container crashes, or direct Pod deletes bypassing eviction.** Nor does it create extra capacity or alter `RollingUpdate` policies.

When drain stalls on a PDB:

1. Inspect Ready Pods and why any replica is unhealthy.
2. Check capacity on new Nodes/zones, quota, and scheduling state.
3. Inspect readiness/probes, Service endpoints, and dependencies.
4. Check whether the PDB reflects true availability goals or is overly tight relative to current replicas.
5. Fix the root cause/config via app owners and change management; retry evacuation once `disruptionsAllowed` permits.

Never delete PDBs or disable the Eviction API solely to finish maintenance on schedule. For quorum-based databases, **a PDB does not replace consensus/leader election**.

### 5.5. Kubelet Shutdown, Finalizers, and Pods Stuck in Terminating

When a Pod deletion is requested, the API server sets `metadata.deletionTimestamp`, and kubelet sends termination signals and cleans up containers/volumes. `Terminating` in `kubectl get pods` is a display status, not a standalone `status.phase`. Slow termination can result from request draining, `preStop` hooks, finalizers, container runtime failures, or an unresponsive Node.

```bash
kubectl -n app get pod <pod-name> -o yaml
kubectl -n app describe pod <pod-name>
kubectl -n app get events --sort-by=.metadata.creationTimestamp
```

Before force-deleting a Pod stuck on an unreachable Node, verify whether the **old process is still alive** and accessing data. `kubectl delete pod --force --grace-period=0` can delete the API object **without waiting for confirmation** that the process on the Node stopped. For StatefulSets/PVCs, spawning a new Pod with the same identity while the old writer remains alive risks data corruption.

On severe Node failures, infrastructure teams may need to fence the old machine per runbook (blocking storage/network access or confirming instance power-off) before letting a replacement Pod write data. Never treat `Node NotReady` as proof of fencing.

### 5.6. Confirming Workloads Truly Moved

```bash
kubectl get pods -A --field-selector spec.nodeName=worker-2 -o wide
kubectl -n app get deployment web -o wide
kubectl -n app rollout status deployment/web --timeout=120s
kubectl -n app get endpointslices -l kubernetes.io/service-name=web -o yaml
kubectl get volumeattachments.storage.k8s.io
```

`rollout status` applies only if Deployment `web` exists and is in scope. DaemonSet Pods may remain on the Node after drain. For StatefulSets, inspect `readyReplicas`, Pod ordinals, PVC attachments, and app state independently; do not evaluate via Deployment rollout.

Success criteria go beyond "no Deployment Pods left on the Node": check Ready replicas, traffic, 5xx errors, latency, queue backlogs, unfinished jobs, database quorum, volume detach/reattach, and absence of crash loops on new Pods.

## 6. Removing a Node: Decommissioning Sequence and API Cleanup

### 6.1. Removing the Machine from Its Provisioning Source

After draining and mitigating data risks, update the **desired-state infrastructure configuration**:

- Managed node pools: shrink/replace pool membership, swap machine images, or change instance types via supported API/console/IaC; monitor provider node replacement workflows.
- Cluster API: update/delete `Machine` resources or controller replicas if that system genuinely owns the nodes.
- Autoscalers: configure scale-down/consolidation and Pod protection policies properly, avoiding two tools fighting over the same node group.
- Bare-metal / self-managed: remove Node from active pool, verify workloads/volumes, stop kubelet and reset bootstrap state where appropriate, then decommission or reprovision per security policy.

**`kubectl delete node worker-2` only deletes the Node object from the Kubernetes API.** It does not automatically delete the VM, wipe disks, detach volumes, or revoke issued identities. If kubelet on the old machine keeps running with registration permissions, the same Node name can reappear. Conversely, terminating the VM before draining causes disruptions and leaves Pods awaiting eviction/reconciliation.

Only after the old machine is genuinely decommissioned and no controller expects the Node object, clean up any leftover Node object per procedure:

```bash
# Mutating command; run only after verifying the old machine is safely stopped/reclaimed:
kubectl delete node worker-2
```

Some platforms automatically delete Node objects when a node pool shrinks or an instance terminates; manual deletion is not always required. Avoid split ownership of lifecycles: never manually terminate an instance if IaC/node groups will immediately spin up an unintended replacement.

### 6.2. Caution with Reused Node Names and Identities

When a new machine reuses an old hostname/Node name, cross-check `metadata.uid` of the Node API object, `spec.providerID`, InternalIP, and instance ID. Avoid confusing Pods/volumes from the old Node lifecycle with the newly registered Node. With cloud-controller-manager, `providerID` may be populated post-registration; if identity fields remain empty, understand your cluster model before concluding.

Kubelet certificates or bootstrap identities must be revoked/rotated per security policy. Never delete the Node object and assume old machine credentials were automatically revoked.

### 6.3. Consequences of Automatic Scale-Down

Cluster Autoscaler, Karpenter, or equivalent tools can terminate Nodes during low demand or consolidation. Decisions depend on requests, unmovable Pods, PDBs, DaemonSets, Node labels/taints, PV topology, and group limits. Some tools support disruption-prevention annotations/policies; syntax and behavior vary by solution, version, and config.

Avoid leaving Nodes permanently `unschedulable` or configuring overly strict PDBs that block autoscaler scale-down indefinitely. Conversely, never let autoscalers terminate Nodes hosting active data writers whose applications lack safety guarantees. Review platform node-disruption policies and enforce a single consistent management source.

## 7. Node Upgrades, OS Updates, and Image Rotation

A common node update strategy is **rolling replacement with new machines built from a standardized image/version**, rather than patching machines in place into unreproducible states. Still, self-managed clusters sometimes use in-place kubelet/runtime or kernel upgrade runbooks. Choose based on platform support and rollback capability.

### 7.1. Pre-Upgrade Checks

- Verify kubelet compatibility against the API server per the cluster's supported version skew policy; never jump kubelet versions ahead of control plane limits.
- Check container runtime/CRI, cgroup driver, OS/kernel, CNI, kube-proxy, CSI, and node-level add-ons.
- Check Pods requiring specific architectures, kernel features, `hostPath`, GPU drivers, local disks, or device plugins.
- Confirm the new image has tested bootstrap scripts, credential provisioning, and logging/metrics.
- Check PDBs, spare capacity, maintenance windows, and ability to roll back node pools/images.
- Start with a small replacement ratio (canary) and expand gradually after sufficient observation.

### 7.2. A Canary Cycle

1. Provision one new Node on the target image and let it join the cluster.
2. Verify Node Ready, CNI/CSI, metrics, and test workloads communicating via Services/volumes.
3. Pick an old Node with lower-risk Pods; cordon and drain per `kubectl drain` checks.
4. Monitor new Pods Ready, traffic, error rates, storage, and latency.
5. Once validated, remove the old Node from the pool and proceed to the next small batch.
6. On failure, halt rollout, keep spare capacity, and roll back via the previous node image/pool per runbook.

Never rely solely on `kubectl get nodes` displaying the new version to declare an upgrade finished; runtime, network, storage, and real workload behavior determine true compatibility.

## 8. Common Issues When Adding/Replacing/Removing Nodes

### 8.1. Machine Provisioned but Node Never Appears

**Symptom:** cloud console shows instance `running`; `kubectl get nodes` does not list the new Node.

**Investigation path:** check kubelet/bootstrap service, container runtime, DNS/routes to API endpoint, kubelet auth, CA config, firewalls, cloud identity, and Node registration permissions. For managed node pools, inspect provider/node-group bootstrap logs and provisioning errors. Never manually create a Node object to mask a failed kubelet registration.

**Evidence:** instance ID, launch template/image version, kubelet logs, instance creation time, API endpoint, and token-redacted TLS/auth errors.

### 8.2. Node Appears but Remains NotReady

**Symptom:** new Node appears in API yet stays `Ready=False` or `Unknown`, with unhealthy system/CNI Pods.

**Investigation path:** `kubectl describe node`, Node conditions, Lease heartbeats, kubelet Events, CNI plugin, runtime, cgroup config, disk/network. Check whether CNI and CSI node plugin DaemonSets have required tolerations, resources, and permissions. Never move production workloads onto this Node simply because its API object exists.

### 8.3. Node Ready yet Pods Stay Pending

**Symptom:** Node is Ready, yet scheduler reports `0/N nodes available` or `FailedScheduling`.

**Investigation path:** resource requests vs. allocatable/allocated, taints/tolerations, `nodeSelector`, affinity, topology spread, Pod/IP limits, PV node affinity, architecture, quotas. If pending with `Insufficient cpu`, "free CPU" in `top` may be irrelevant because the scheduler uses requests.

### 8.4. Drain Stalled by PDB or Unmovable Pods

**Symptom:** `kubectl drain` repeats eviction-rejected messages or warns on DaemonSets, `emptyDir`, or unmanaged Pods.

**Investigation path:** `kubectl get/describe pdb -A`, readiness and replica counts, Pod owners, `emptyDir` contents, active Jobs, local PVs, quorum. Restore availability or build proper Pod handling plans rather than defaulting to `--disable-eviction --force`.

### 8.5. Replacement Pod Hits Multi-Attach or FailedMount

**Symptom:** a StatefulSet Pod is scheduled onto another Node, its PVC remains Bound, and Events report `Multi-Attach error` or `FailedMount`.

**Investigation path:** did the old Pod truly terminate, is the old Node still running, does a `VolumeAttachment` still reference the old Node, can CSI/storage backend detach? `ReadWriteOnce` enforces per-Node attachment in many drivers, not transactional locking. Never delete `VolumeAttachment`, PVC/PV objects, or force-detach without verifying the old writer and fencing procedures.

### 8.6. Node Deleted from API Yet VM Keeps Running

**Symptom:** `kubectl get node` returns NotFound while the cloud instance still exists; the same Node name may later re-register.

**Investigation path:** check who owns the instance, whether kubelet is still running, node pool desired count, IaC/GitOps drift, and kubelet credential validity. Verify machine lifecycle in the infrastructure owner and remediate there; never treat API object disappearance as successful compute termination.

### 8.7. Traffic Errors Spike After Node Replacement

**Symptom:** Ready Deployment replicas dip during drain, HTTP 5xx/connection resets climb, and in-flight requests drop.

**Investigation path:** readiness, startup/liveness probes, graceful `SIGTERM` and `preStop`, `terminationGracePeriodSeconds`, EndpointSlice terminating endpoints, PDBs, remaining Pod capacity, client retry/idempotency. A Pod cleanly drained by Kubernetes alone does not guarantee application-layer request completion.

## 9. Standard Sequence for Removing a Node in a Lab

This exercise uses a **non-critical test worker node with no vital data**, and spare Nodes/capacity. Mutating commands here **must be run only when authorized**.

### Step 1: Record Baseline

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get pods -A --field-selector spec.nodeName=worker-2 -o wide
kubectl describe node worker-2
kubectl get pdb -A
kubectl -n app get deployment web -o wide
kubectl -n app get endpointslices -l kubernetes.io/service-name=web -o yaml
```

Before modifying anything, record Node UID/providerID, Pod inventory, PVCs/local storage, replica counts, and error/latency metrics. If stateful Pods, static Pods, local PVs, or unverified processes/volumes exist, **stop the exercise** and pick another Node.

### Step 2: Prepare Replacement Node

Use the lab's node pool/IaC tooling to add capacity or verify an idle healthy Node. Then inspect:

```bash
kubectl get nodes -o wide
kubectl describe node <replacement-node>
kubectl get pods -A --field-selector spec.nodeName=<replacement-node> -o wide
```

Verify Ready condition, labels, taints, network/CSI, and scheduling. Do not proceed to drain if replacement Pods cannot schedule due to CPU, topology, or storage limits.

### Step 3: Controlled Cordon and Drain

```bash
# The following two commands modify the cluster; run only in lab or per approved change.
kubectl cordon worker-2
kubectl drain worker-2 --ignore-daemonsets --timeout=15m
```

If drain reports PDB/`emptyDir`/unmanaged Pod issues, **read the message and address the proper cause**. Never blindly add bypass flags. If unsafe to proceed, keep the Node cordoned while investigating; if aborting and the Node remains healthy, you may safely `kubectl uncordon worker-2`.

### Step 4: Verify Workloads

```bash
kubectl get pods -A --field-selector spec.nodeName=worker-2 -o wide
kubectl -n app get pods -o wide
kubectl -n app rollout status deployment/web --timeout=120s
kubectl -n app get endpointslices -l kubernetes.io/service-name=web -o yaml
kubectl -n app get events --sort-by=.metadata.creationTimestamp
```

Criteria: workload Pods moved or terminated as expected; Ready replicas meet target; traffic and business behavior stay healthy; no volumes remain attached to the old Node before teardown. DaemonSet Pods may remain visible since drain skips them.

### Step 5: Reclaim Compute Through Its Management Source

Per the lab runbook, remove `worker-2` from the node pool or shut down/terminate the VM via **the infrastructure controller that owns it**. Then check whether the Node API object disappeared automatically; if a stale object remains and the machine is verified reclaimed safely, clean up the Node per procedure. Avoid deleting the API object before confirming machine and writer states.

### Step 6: Final Verification and Documentation

```bash
kubectl get nodes -o wide
kubectl get pods -A -o wide
kubectl get events -A --sort-by=.metadata.creationTimestamp
kubectl -n app get deployment web -o wide
```

Check node group desired/actual count, instance inventory, volume attachments, workload metrics, and rollback readiness. If `worker-2` reappears on its own, investigate which system recreated/re-registered it instead of repeatedly deleting it blindly.

## 10. Safe Decisions When a Node Fails Abruptly

**Replacing a healthy drainable Node** differs from handling a **Node suddenly turning `NotReady`/`Unknown`**. When a Node loses contact, never assume kubelet received Pod stop instructions. The machine may still reach databases or storage even while disconnected from the API server.

```mermaid
flowchart TD
    A["Node NotReady / Unknown"] --> B["Collect Node condition, Lease, instance, Pod/PVC"]
    B --> C{"Old machine definitely stopped?"}
    C -->|Unknown| D["Investigate infra, processes, network, storage"]
    D --> E{"Stateful workloads / writers?"}
    E -->|Yes| F["Fencing, quorum/leases, confirm data safety"]
    E -->|No| G["Assess Pod/retry impact and replacement readiness"]
    C -->|Stopped| G
    F --> G
    G --> H{"Safety criteria met?"}
    H -->|No| I["Block writer replacement, escalate"]
    H -->|Yes| J["Allow node group/controller recovery per runbook"]
    J --> K["Verify new Pods, storage, traffic, and old Node object"]
```

Never force-delete StatefulSet Pods or delete `VolumeAttachment` objects solely because a Node shows `Unknown`. Environments supporting *out-of-service* Node handling and CSI non-graceful shutdown may offer specialized taints/controls, yet only trained admins with matching runbooks should invoke them after confirming the machine cannot access data. Never use that mechanism as a shortcut to skip fencing.

For stateless workloads, still consider client connection resets, retries, queues, and non-idempotent side effects. Controllers creating replacement replicas restore Pod count over time, **not a guarantee that every in-flight request on the old Node completed**.

## 11. Checklists and Pitfalls to Avoid

### 11.1. Pre- and Post-Node-Change Checklist

| Stage | Required evidence |
| --- | --- |
| **Preflight** | Correct cluster, Node UID/providerID, owning node pool, replacement objective, and rollback plan |
| **Capacity** | Spare Node Ready, matching zone/architecture, sufficient resources/IPs/volume attachments |
| **Workloads** | Cluster-wide Pod list on Node, DaemonSets, unmanaged/static Pods, Jobs, StatefulSets, local data |
| **Availability** | PDBs, Ready Pods, quorum, topology spread, Service endpoints, and SLIs |
| **Storage** | PVC/PV access modes, local PVs, CSI/VolumeAttachments, old writers, fencing plan |
| **Cordon/drain** | Node unschedulable; evictions complete; no unintended PDB/`emptyDir` bypasses |
| **Compute cleanup** | Instance/node pool/IaC updated properly, old machine stopped, no orphan Node API object |
| **Security** | Old machine bootstrap identity/certificates and permissions handled per policy |
| **Postcheck** | New Node and workloads Ready, traffic/latency/DB/queues steady, no attach/mount errors |
| **Handover** | Recorded change ID, machine/Node UID, timestamps, commands, evidence, and approver |

### 11.2. Dangerous Misconceptions

| Claim | Fact to remember |
| --- | --- |
| "`kubectl delete node` deletes the VM." | Only deletes the API object; infrastructure owns the VM |
| "`kubectl cordon` stops all Pods." | Only blocks new regular scheduler placements; running Pods continue |
| "`kubectl drain --ignore-daemonsets` deletes DaemonSets too." | Skips DaemonSet Pods; agents keep running until the Node stops |
| "`kubectl drain --force` is the same as force-deleting Pods." | `--force` in drain handles controller-less Pods; not the same as Pod force deletion |
| "Successful drain proves zero dropped app requests." | Must inspect graceful shutdown, traffic, retries, state, and client behavior |
| "PDBs protect against every Node crash." | PDBs mainly bound voluntary evictions; cannot prevent sudden machine failures |
| "Node Ready means any Pod can run there." | Still subject to taints, resource requests, topology, CNI, CSI, and volumes |
| "Node NotReady means the machine is powered off." | May simply be disconnected from the API server while writers remain active |
| "Bound PVC means it can attach on any Node." | Access modes, PV `nodeAffinity`, zones, and backends constrain movement |
| "Deleting VolumeAttachment fixes Multi-Attach." | Can desync backend state, mis-detach, or cause dual writers |
| "Adding one new node ensures HA." | Must verify zones, failure domains, real capacity, replica placement, and PDBs |
| "With node pool autoscaler enabled, just edit desired count manually." | Can cause drift or be reverted automatically; coordinate via single source of control |

## 12. Self-Check Questions

1. Distinguish **Node object**, **kubelet**, and **VM/instance**. Why does deleting one not guarantee the other two are reclaimed?
2. A Node shows `Ready,SchedulingDisabled`. Can it still run existing Pods? What prevents new Pods from scheduling there?
3. A new Node is `Ready=True`, yet Pods stay `Pending` with `volume node affinity conflict`. Which PV, Node, and Pod fields must you cross-check?
4. Why is `kubectl drain` designed around the Eviction API and PDBs? When can a PDB prevent drain from finishing?
5. How do `--ignore-daemonsets`, `--delete-emptydir-data`, and `--force` in `kubectl drain` differ?
6. Before removing a Node hosting a StatefulSet with a `ReadWriteOnce` PVC, what must you verify regarding the old Pod, old Node, volume, and fencing?
7. If a Node is deleted from the Kubernetes API while kubelet and the VM keep running, what can happen? Where would you inspect the resource?
8. When scaling Nodes from 3 to 4, why might Pods still fail to schedule even though the new Node has free CPU/memory?
9. When upgrading a node pool OS image, why verify runtime, CNI, CSI, kernel features, and workloads rather than kubelet version alone?
10. Which signals prove a Node replacement succeeded across **all three layers**: infrastructure, Kubernetes, and business service?

**Target outcome:** learners operate Nodes by coordinating **machine provisioning**, **Kubernetes Node/kubelet state**, and **workload lifecycles**. Adding or replacing Nodes prepares capacity and checks Ready/CNI/CSI before shifting Pods; removing Nodes respects PDBs, graceful termination, local/PVC data, and old writer state; and final checks confirm the machine was reclaimed and applications still meet availability targets. In a desired-state orchestration system, **deleting a Node record, relocating Pods, and terminating the underlying machine are three distinct actions—each requiring its own completion evidence**.
