# Cluster Upgrades, Node Drains, and Non-Disruptive Maintenance on Alibaba Cloud ACK

## 1. Real-World Problem and Objectives

The Orders application runs on **Alibaba Cloud Container Service for Kubernetes (ACK)**. The Platform team needs to upgrade Kubernetes to a supported version, patch vulnerabilities on ECS worker nodes, and swap the operating system image on a node pool. Meanwhile, the system continues processing orders, payments, logs, and background tasks. Rebooting all nodes at once during maintenance would sever Pods, drop requests, wipe ephemeral local data, or starve cluster capacity.

A safe maintenance plan separates two questions:

1. **What is being upgraded?** The control plane, kubelet/container runtime on worker nodes, OS/system disk, add-ons, or the application itself.
2. **What disruption can the application tolerate?** Minimum healthy replicas, in-flight request drain times, data consistency, error budgets, recovery capability, and spare resource capacity.

Within the **Kubernetes Deployment and Operations** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, this lesson focuses on ACK managed clusters, ECS node pools, PodDisruptionBudgets (PDBs), `cordon`/`drain`/`uncordon`, maintenance windows, post-upgrade verification, and troubleshooting—connecting with VPC, ECS, ALB, RAM, RDS, OSS/NAS, monitoring, and cost optimization.

### 1.1. Learning Outcomes

After this lesson, learners will be able to:

- Distinguish upgrades of the control plane, **in-place** node pools, system disk replacements, migrating to a new node pool, and application updates.
- Audit compatibility, API deprecations, add-ons, runtimes, OS support, quotas, data, and network paths prior to upgrading.
- Use `kubectl cordon`, `kubectl drain`, and `kubectl uncordon` accurately, understanding their effects and risks.
- Design multi-replica/multi-AZ Deployments with readiness, graceful shutdown, and PDBs for controlled maintenance.
- Upgrade ACK in proper order (**control plane → node pools**) and monitor batch by batch without mixing parallel business changes.
- Recognize when zero downtime **cannot** be guaranteed and why **downgrades are unsupported** for the control plane, kubelet, and container runtime.
- Write preflight, canary, go/no-go, pause, recovery, and post-check runbooks with concrete pass criteria.
- Handle StatefulSets, zonal cloud disks, NAS, `emptyDir`, `hostPath`, long-lived connections, and running jobs.

**Key concept:** *Zero disruption* is a **service-level outcome verified by SLOs and load testing**, not a checkbox unlocked by enabling managed upgrades. A cluster whose infrastructure upgrade finishes green can still drop user traffic if an app runs one Pod, lacks spare node capacity, or mishandles shutdown.

## 2. Maintenance Map: Every Change Has Its Own Blast Radius

```text
Users
  |
 DNS / ALB / Ingress
  |
 Service -> Pods on ACK worker nodes (ECS)
                |
                +-- container runtime + kubelet + node OS
                +-- CNI / CSI / logging / monitoring add-ons
                +-- PV/PVC -> ESSD / NAS
                +-- RDS / OSS / queues / downstream services

ACK managed control plane:
  API Server / Scheduler / Controller Manager / etcd
```

| Operation | Components Changed | Potential Impact | Preventive Safeguards |
|---|---|---|---|
| **Control plane** upgrade | ACK-managed API server and Kubernetes core components | Brief API disconnects; controllers/webhooks/CI need retries | API compatibility audit, deploy freeze, precheck |
| **In-place** node pool upgrade | Kubelet/container runtime on existing ECS instances | Node components update; typically avoids disk swap/Pod drain | Verify node health, runtime, compatibility, workloads |
| Node pool upgrade via **system disk replacement** | System disk/OS + node re-initialization | ACK drains Pods, wipes old system disk data, recreates node from pool spec | PDBs, spare capacity, snapshots, keep data off system disk |
| **Change Operating System** on node pool | OS image and system disk | Requires batched drain/system disk swap | Read OS release notes, back up data, check node labels/taints |
| Create **new node pool and migrate** | New worker capacity, Pod migration | Two pools coexist briefly, incurring dual compute costs | Scheduling, labels, quotas, batched drains, placement rollback |
| **Add-on** upgrade | CNI, CSI, CoreDNS, Ingress controller, monitoring | Networking, DNS, storage, or ingress disruption | Compatibility matrix, dependency order, isolated windows |
| **Application rolling update** | Container images and Deployment/StatefulSet config | Pods roll to new versions; requests/state need clean handoff | Readiness, `maxSurge`/`maxUnavailable`, compatible migrations |

**Crucial distinction:** `kubectl drain` only evicts/moves Pods off a node and marks it unschedulable. It **does not upgrade Kubernetes**, **does not replace disks**, and **does not provision new nodes**. Real upgrades run through the ACK Console/API or supported operational workflows.

## 3. Version Policy and Irreversible Upgrades

Per ACK documentation updated late October 2026:

- Control planes must upgrade sequentially across **supported minor versions** along paths allowed by the Console; never jump arbitrarily across multiple minor versions in one step.
- **Downgrading/rolling back** the control plane, kubelet, or container runtime after upgrade is **unsupported**. You can roll back **applications or workload manifests**, which does not revert the Kubernetes version.
- ACK managed clusters on Kubernetes **1.30+** follow the policy effective **July 7, 2026**: the control plane may sit up to **two minor versions** ahead of the lowest kubelet. For example, a 1.32 control plane can temporarily coexist with 1.30 kubelets within ACK limits.
- Under that policy, node pools can upgrade kubelet **directly to the control plane version** where supported without stepping through every intermediate minor version—though never violating version skew/compatibility tables.
- End-of-life Kubernetes versions miss patches and may face mandatory ACK upgrades; track maintenance notices and version support guides.

| Scenario | Recommended Handling |
|---|---|
| Control plane at 1.30, target 1.31 | Run precheck, upgrade 1.30 → 1.31 if supported by ACK |
| Control plane at 1.30, target 1.32 | Step sequentially through intermediate minor via Console, verifying each step |
| Cluster 1.32, lowest node kubelet 1.30 | Within ACK managed 1.30+ skew policy, yet upgrade node pools promptly |
| Cluster upgraded to 1.32, want to return to 1.31 | **No rollback/downgrade button exists**; fix apps or build and migrate to a new cluster if truly needed |
| Node pool upgrade fails partway | Pause, inspect task logs; never assume all nodes upgraded |

### 3.1. Upgrades Requiring Runtime or OS Changes

- Kubernetes **1.24+** drops built-in Docker runtime support; older clusters may need a **Docker → containerd migration**.
- Starting with ACK Kubernetes **1.30**, legacy OSes like **CentOS and Alibaba Cloud Linux 2** are unsupported per ACK guides. Changing OS requires **replacing the system disk**.
- Windows node pools, GPU drivers, ContainerOS, and custom kernel/containerd setups carry specific constraints. Never apply one generic Linux ECS runbook blindly to all node types.

**Rule:** Pick target versions using **support policies + release notes + compatibility**, not simply because an "Upgrade" button appeared in the Console.

## 4. Target Architecture: Orders API Serving Multi-AZ During Node Maintenance

Suppose Orders runs in ACK Managed Pro behind ALB Ingress:

```mermaid
flowchart TB
    U["HTTPS Clients"] --> ALB["ALB / Ingress / health checks"]
    subgraph CLUSTER["ACK managed Pro — Region R"]
      CP["ACK managed control plane"]
      subgraph ZA["AZ A"]
        A1["ECS node A1 — Orders Pod 1"]
        A2["ECS node A2 — Orders Pod 2"]
      end
      subgraph ZB["AZ B"]
        B1["ECS node B1 — Orders Pod 3"]
        B2["ECS node B2 — Orders Pod 4"]
      end
      ALB --> A1
      ALB --> A2
      ALB --> B1
      ALB --> B2
    end
    A1 --> DB["RDS HA / OSS / NAS"]
    B1 --> DB
```

Maintenance target: drain only one node at a time in the lab, keep at least three `Ready` replicas, wait for replacement Pods to turn healthy before touching the next node, and lose zero in-flight requests or data.

**This diagram is a goal, not an automatic default.** The scheduler might place two Pods on one node or one AZ without constraints and capacity. ALB does not know an app transaction finished simply from TCP state; readiness, connection draining, and app logic are all required.

### 4.1. Spare Capacity Requirements

If each Pod uses `requests.cpu=500m`, `requests.memory=512Mi`, migrating a Pod requires surviving nodes to hold enough **allocatable** CPU/memory, IPs/ENIs, disk-attach slots, matching taints/selectors, and eligible zones.

```text
Load requiring service during maintenance:
  = actual request_rate × average resources / request

Healthy capacity while draining one node:
  = sum of capacity across remaining Ready Pods
  + capacity of replacement Pod after startup

If healthy capacity < load demand -> scale replicas/nodes before draining
```

Never look at 30% average CPU and conclude you can drain 50% of nodes: account for peak traffic, memory, network, RDS connection pools, Pod startup time, node selectors, and fault domains.

## 5. Application Components Enabling Low-Disruption Maintenance

### 5.1. Replicas, Readiness, and Graceful Shutdown

Applications need multiple Pods, a readiness probe reflecting ability to **accept new requests**, and clean termination for active requests. Sample Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders-lab
spec:
  replicas: 4
  minReadySeconds: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 90
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: orders-api
      containers:
        - name: api
          image: registry.example.invalid/orders/api:v1
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "500m"
              memory: "512Mi"
            limits:
              cpu: "1000m"
              memory: "1Gi"
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /health
              port: http
            periodSeconds: 10
          startupProbe:
            httpGet:
              path: /health
              port: http
            periodSeconds: 5
            failureThreshold: 24
```

This is an **illustrative manifest**: real namespaces, pullable images, and `/ready`/`/health` endpoints must exist before applying. `.invalid` is not a working registry. `topologySpreadConstraints` can leave Pods Pending if the other AZ lacks node resources; ensure multi-AZ node pools/vSwitches exist first.

**Readiness** returns false when unable to serve; **liveness** catches stuck processes needing restart; **startupProbe** shields slow boots from premature liveness kills. Never turn a brief DB timeout into a liveness failure that restarts every Pod at once.

### 5.2. Graceful Termination and ALB

When Kubernetes evicts a Pod, kubelet executes the termination lifecycle: runs `preStop` if present, sends `SIGTERM` to the container process, and force-kills once `terminationGracePeriodSeconds` expires. The app must stop accepting new requests, complete or checkpoint active work, close connections, flush logs, and exit within budget.

```text
Eviction approved
  -> Pod Terminating / EndpointSlice reduces traffic eligibility
  -> ALB/Ingress and kube-proxy update backends (not strictly instant)
  -> App executes graceful shutdown and drains connections
  -> Container exits, volumes unmount if needed
  -> Replacement Pod Ready, new backend receives traffic
```

Never cite `sleep 30` as proof of zero downtime. If using `preStop`, trigger appropriate app drain logic and allow time for backend route propagation without extending indefinitely. For WebSockets, gRPC, streaming, or long requests, check ALB/Ingress idle timeouts and connection draining; Pods cannot hold connections alive past the grace period.

## 6. PodDisruptionBudget: When Evictions Are Permitted

A **PDB** caps how many matching Pods can be simultaneously disrupted by **voluntary disruptions** such as maintenance drains. A PDB **does not replicate Pods**, create nodes, stop power/AZ outages, or replace Deployment rolling-update strategies.

Suppose Orders runs four replicas and needs at least three Ready:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-api-pdb
  namespace: orders-lab
spec:
  minAvailable: 3
  unhealthyPodEvictionPolicy: AlwaysAllow
  selector:
    matchLabels:
      app: orders-api
```

| State | Meaning |
|---|---|
| 4 replicas, 4 `Ready`, `minAvailable=3` | Typically permits at most **one** healthy Pod evicted at that time |
| 4 replicas, only 3 `Ready` | Zero budget for evicting another healthy Pod; drain waits |
| 1 replica, `minAvailable=1` | Cannot voluntarily evict while keeping 1 Pod; drain blocks |
| 3-replica quorum, `minAvailable=2` | Keeps at least two replicas; still relies on app quorum/replication logic |
| Pod not `Ready` with `AlwaysAllow` | Unhealthy Pods can still be evicted so broken Pods don't stall drains |

`unhealthyPodEvictionPolicy: AlwaysAllow` applies only to **unhealthy Pods** on supported Kubernetes versions; it never bypasses the PDB for healthy Pods. Verify API server/version support before using this field.

### 6.1. Inspecting Budgets in Operations

```bash
kubectl get pdb -A
kubectl describe pdb orders-api-pdb -n orders-lab
kubectl get deploy orders-api -n orders-lab
kubectl get pods -n orders-lab -l app=orders-api -o wide
```

Inspect `Allowed disruptions`, `Current healthy`, `Desired healthy`, and `Expected pods`. **A zero budget means stop draining**, not "pass `--force` immediately."

### 6.2. PDB Cannot Cover Every Disruption Path

Kubernetes Deployment rolling upgrades govern availability via `maxSurge`/`maxUnavailable` and **do not obey PDBs as evictions**. Configure both. Nor does a PDB block OOM kills, sudden node failures, or AZ outages; it restricts only cooperative voluntary evictions.

## 7. Preflight Before Upgrading an ACK Cluster

### 7.1. Inventory Checklist

| Area | Details to Confirm | Go/No-Go Question |
|---|---|---|
| Cluster | Cluster ID/Region/edition, current & target K8s versions, window | Authorized and on a supported upgrade path? |
| Nodes | Node pools, count/AZ, kubelet/runtime/OS, GPU/special add-ons | Enough capacity to lose one node or pool batch? |
| Pod placement | Replicas, requests, topology spread, taints/affinity, priorities | Do evicted Pods have valid target nodes? |
| PDBs | `minAvailable`/`maxUnavailable`, allowed disruptions | Any PDB at 0 or deadlocking drains? |
| Networking | Terway/Flannel, ENIs, vSwitch IPs, Ingress/ALB, CoreDNS, NetworkPolicy | Are CNI and routing compatible with target version? |
| Storage | CSI version, ESSD AZs, NAS mounts, local `hostPath`/`emptyDir` | Any unrecoverable data on system disks? |
| APIs/add-ons | Deprecated/removed APIs, CRDs, admission webhooks, controllers | Any manifests/plugins calling removed APIs? |
| Security | RAM/RBAC, certificates, KMS, registry images, vulnerability policy | Risk of lost permissions or failed image pulls post-restart? |
| Backups | Manifests, governed secrets, PV snapshots, DB backups, restore tests | Valid checkpoints and assigned owners? |
| Observability | ALB 5xx/p95, Pod Ready, kube errors, DB connections, alerts | Baselines recorded and stop thresholds defined? |

### 7.2. Initial Inspection Commands

Read-only commands against the right cluster kubeconfig/context:

```bash
kubectl config current-context
kubectl version
kubectl get nodes -o wide
kubectl get nodes -L topology.kubernetes.io/zone
kubectl get deploy,statefulset,daemonset -A
kubectl get pods -A -o wide
kubectl get pdb -A
kubectl get pvc -A
kubectl get pv
kubectl get apiservices
kubectl get crd
kubectl get events -A --sort-by=.lastTimestamp
```

Never dump Kubernetes Secrets, kubeconfig tokens, RAM account details, or AccessKeys into unprotected incident docs. Store manifests/policy backups in access-controlled config repositories with proper retention—never upload production data to public buckets.

### 7.3. Checking API Deprecations and Add-Ons

ACK **precheck** catches many deprecated APIs and incompatible add-ons, yet **does not audit every custom app**. Also review:

- CI/CD manifests, Helm charts, GitOps repos, webhooks, custom controllers, and CRDs.
- APIs removed in the target Kubernetes version; update manifests before upgrading the control plane.
- CoreDNS, kube-proxy, CNI, CSI, ALB Ingress controller, cert-manager, monitoring/logging, service mesh.
- Legacy Docker runtime when upgrading toward 1.24+, and CentOS / Alibaba Cloud Linux 2 when upgrading toward 1.30+.
- Binary/Kubernetes client library compatibility with newer APIs, TLS, and RBAC.

**Add-on upgrades must follow each ACK version's compatibility matrix and dependency order.** For instance, storage uses `storage-operator`, `csi-plugin`, and `csi-provisioner`; never upgrade them in random order or assume a control plane upgrade upgrades all add-ons automatically.

### 7.4. Data and Capacity Reserves

Confirm no unique state resides in `hostPath` on system disks; schedule PV snapshots and database backups. Back up system disks before disk replacement if local state must be retained. Pre-provision node capacity and vSwitch IPs for Pod rescheduling; for stateful volumes, verify AZ topology and attach/detach speeds.

## 8. Maintenance Windows, Ownership, and Stop Thresholds

Every upgrade requires an approved runbook:

| Illustrative Timing | Activity | Owner | Evidence |
|---|---|---|---|
| T-7 days | Review version/release notes, Staging precheck, test API deprecations | Platform + App | Risk register, compatibility checklist |
| T-2 days | Load test, drain rehearsal, backup/restore, SLO verification | SRE + Data | Rehearsal and recovery logs |
| T-1 day | Lock node pools, quotas, PDBs, change freeze, dashboards | Incident lead | Go/no-go checklist |
| T0 | Upgrade control plane one minor version via Console | Platform | ACK task history, API/Pod health |
| T+ | Canary node pool or first canary node | SRE | Batch 1 PASS, Pods Ready |
| T++ | Upgrade remaining batches, observing between batches | SRE + App | Metrics within thresholds at each stage |
| Closeout | Post-check APIs, workloads, CSI/CNI, security, and costs | Platform + QA | Sign-off record |

Timings are illustrative, not ACK completion SLAs. Size maintenance windows from node count, snapshot times, drain timeouts, request lengths, scaling speed, and business approvals.

**Consistency rule:** Never combine cluster upgrades, app deploys, DB schema changes, ingress overhauls, and secret rotations in one window without extraordinary approval. Changing one layer at a time isolates root causes when issues occur.

### 8.1. Go/No-Go

Proceed only when: cluster is healthy, capacity suffices, PDBs allow disruption, fresh backups passed restore tests, prechecks have zero blockers, release notes are reviewed, owners signed off, and live dashboards are staffed.

If precheck warns about deprecated APIs, `hostPath`, disk/cgroup/runtime, or add-ons: never blindly click **Ignore Warnings** to push through. Document the impact, formally accept or remediate beforehand.

## 9. Upgrading the ACK Control Plane via Console

Per current ACK managed guidance:

1. Open **ACK Console → Clusters** and select the right Region and cluster.
2. Go to **Operations → Upgrade Cluster**.
3. Inspect the allowed **Destination Version**, checking support policies and release notes.
4. Open the **Control Plane Upgrade** tab, run **Precheck**, and resolve `Abnormal` findings and deprecated APIs before upgrading.
5. Freeze GitOps rollouts, node scaling, and cluster changes during the window per guidance.
6. Run **Upgrade** in the Console and monitor task status/history.
7. Once complete, verify API Server/core components, test `kubectl`, launch a test Pod, and run app smoke tests.
8. If advancing another minor version, repeat from precheck once the cluster stabilizes.

**ACK-managed control planes** typically upgrade via rolling procedures so running Pods stay up even as the API server restarts. However, apps, operators, CI/CD, and webhooks continuously hitting the Kubernetes API may see brief timeouts or watch drops and must use retries/backoff.

### 9.1. Why Upgrade Control Plane Before Node Pools?

Upgrading kubelet ahead of the control plane violates version skew policies. Upgrading **control plane → node pools** keeps versions valid. Under the July 7, 2026 policy for managed 1.30+ clusters, up to two minor versions of skew is permitted during transition—still, do not leave clusters permanently skewed.

### 9.2. Control Plane Post-Checks

```bash
kubectl version
kubectl get nodes
kubectl get --raw /readyz
kubectl get pods -n kube-system
kubectl get apiservices
kubectl get events -A --sort-by=.lastTimestamp
```

`/readyz` may require explicit RBAC permissions; `Forbidden` alone does not mean the control plane is broken. Beyond API checks, verify **new Pods schedule/start normally**, DNS resolves, CSI mounts volumes, ingress serves traffic, and app SLOs hold.

## 10. Upgrading Node Pools: In-Place vs. System Disk Replacement

ACK node pools support different methods depending on version and instance family:

| Aspect | In-Place Upgrade | Upgrade by Replacing System Disk |
|---|---|---|
| Purpose | Updates kubelet/runtime or components on existing nodes | Reinitializes nodes from target OS/system disk image |
| ECS instance identity | Keeps node/instance | Per ACK mechanics, generally preserves node name, instance ID, and IP |
| System disk | Kept intact | **Replaced—wipes old system disk data** |
| Separately attached data disks | Untouched | Per ACK guides, data disks are not wiped by system disk replacement |
| Pod handling | Pods generally keep running during supported in-place upgrades | **Drains/evicts** Pods to healthy nodes before replacing disk |
| Manual OS tweaks on node | ACK-managed parts may be overwritten | Node rebuilds from **node pool config**; manual edits are lost |
| Disruption duration | Typically shorter, yet still test runtime/app impact | Depends on drain, snapshots, Pod startup, and batch pacing |
| Primary risks | Version mismatches, custom runtime/kubelet flags | `hostPath`/data loss, PDB blocks, insufficient spare capacity |

**Do not describe system disk replacement as "launching brand-new ECS instances"**: ACK docs note it generally preserves instance IDs and IPs while swapping system disks. **Creating a new node pool** (Section 20) is the strategy that launches fresh ECS VMs.

### 10.1. Node Pool Pre-Upgrade Rules

- Move orphaned/unmanaged nodes into an appropriate node pool if you want ACK to upgrade them uniformly.
- Check customized software repos/OS images: upgrades may call package managers requiring network access.
- Never hand-edit Kubernetes/runtime directories like `/var/lib/kubelet`, `/etc/kubernetes`, or `/var/lib/containerd` outside supported ACK workflows.
- Check ContainerOS, cgroup v2, GPU/NVIDIA drivers, and node lifecycle specifics per version.
- Audit `emptyDir`, `hostPath`, local logs, and temporary build artifacts before draining or replacing disks.

## 11. Configuring Upgrade Batches and Canary Nodes

In **ACK → Operations → Upgrade Cluster → Node Pool Upgrade**:

1. Select the node pool and run **Precheck** covering node health, disks, network, runtime, OS, and quotas.
2. Under **Update Nodes**, pick a small canary set first, or the whole pool once validated.
3. Choose **In-place** or **Replace System Disk** per compatibility; consider snapshotting beforehand.
4. Set a small **Maximum Number of Nodes per Batch**, especially for critical workloads.
5. Configure auto-pause/interval policies and pause between batches to observe metrics.
6. Monitor every batch; never proceed while Pods are unready or SLOs degrade.
7. Once upgraded, verify kubelet/runtime versions and fresh Pod creation.

Manual upgrade docs describe batch sizes ramping **1 → 2 → 4 → ...** up to the configured cap; with max concurrency 4, batches can run `1, 2, 4, 4, ...`. **This is ACK's version-specific policy**, not advice to upgrade 4 nodes at once everywhere. For tight error budgets, size concurrency to fit PDBs, AZs, and spare capacity.

### 11.1. Sizing Batch Concurrency Example

Suppose a cluster has 6 ECS nodes (3 per AZ), Orders runs 4 replicas with PDB `minAvailable: 3`, plus Ingress, CoreDNS, and workers. Safe batch size **cannot be derived simply from "6 nodes"**: if two Orders Pods happen to share one node, draining that single node requires two disruptions, exceeding budget 1 and blocking on the PDB.

Workflow: inspect placement → increase replicas/spread if needed → pick a low-risk canary node → drain/upgrade → check SLOs → proceed to the next batch.

### 11.2. 30-Minute Drain Timeout

Per ACK documentation, **disk replacement upgrades** typically apply a default **30-minute drain timeout**; if Pods fail to migrate within that window, ACK halts or fails the task to protect stability. This **does not guarantee** every Pod gets 30 minutes to finish requests; PDBs, `terminationGracePeriodSeconds`, and storage operations can block or fail drains depending on specifics.

## 12. Cordon, Drain, and Uncordon: Manual Node Maintenance

### 12.1. Comparing the Three Commands

| Command | Effect | What It Does Not Do |
|---|---|---|
| `kubectl cordon NODE` | Marks node `Unschedulable`, blocking new normal Pods | Does not delete or evict running Pods |
| `kubectl drain NODE` | Cordons and requests eviction for eligible Pods, waiting for graceful termination | Does not evict DaemonSet/mirror Pods normally; does not upgrade the node |
| `kubectl uncordon NODE` | Marks node `Schedulable` again | Does not move old Pods back automatically or roll back workloads |

### 12.2. Safe Runbook on a Lab Node

**Prerequisites:** Verified kubecontext, authorized lab node, sufficient spare capacity elsewhere, PDB permits disruption, no critical `hostPath`/`emptyDir` data, assigned owner, and stop plan.

```bash
# Replace NODE_NAME with the exact node name from kubectl get nodes.
kubectl config current-context
kubectl get nodes -o wide
kubectl get pods -A --field-selector spec.nodeName=NODE_NAME -o wide
kubectl get pdb -A

# Block new Pods from landing here; existing Pods continue serving.
kubectl cordon NODE_NAME
kubectl get nodes

# Gracefully evict Pods via Eviction API respecting PDBs.
# --ignore-daemonsets does NOT delete DaemonSet Pods.
kubectl drain NODE_NAME --ignore-daemonsets --timeout=30m

# After maintenance finishes and node returns Ready:
kubectl get nodes
kubectl uncordon NODE_NAME
```

**Never put `--force`, `--disable-eviction`, or `--delete-emptydir-data` in default commands.** `--force` deletes certain unmanaged Pods; `--disable-eviction` bypasses Eviction API/PDBs and can cause outages; `--delete-emptydir-data` destroys local `emptyDir` contents. Use them only after explicit evaluation in authorized situations.

If drain stops over unmanaged Pods or `emptyDir`, **halt and locate the workload owner** to migrate/back up data rather than forcing past safety checks.

### 12.3. Special Cases

- **DaemonSet Pods:** e.g., CNI, CSI, log agents. `--ignore-daemonsets` lets drain proceed without deleting them; they stay until node maintenance restarts/rebuilds the host.
- **Static/mirror Pods:** Not deleted by standard `kubectl drain`.
- **Standalone Pods:** Pods lacking a ReplicaSet/Deployment/StatefulSet/Job controller cause drain to refuse; deleting them loses the workload permanently without a controller to recreate them.
- **Pods using `emptyDir`:** Data is wiped upon eviction/recreation; classify whether it is rebuildable cache or critical business data first.
- **Pods with finalizers or huge `terminationGracePeriodSeconds`:** Can stretch drains past maintenance windows.
- **PDB `Allowed disruptions = 0`:** Eviction pauses/retries—this is intentional protection, not a broken API.

## 13. Maintaining Nodes via ACK Console Instead of Editing ECS Directly

ACK manages the link between nodes, node pools, and ECS instances. For ACK-managed nodes, prefer:

1. **ACK Console → Clusters → Nodes → Nodes or Node Pools**.
2. Select a node to inspect **Node status**, Pods, Resource Allocation, and events.
3. Use built-in **Drain / Set Node Schedulability** operations within supported workflows.
4. Wait until Pods migrate and apps stabilize before starting host maintenance.
5. To **Remove Node**, use the ACK Console option with Drain Node / Release ECS Instance after verifying data and billing.

**Never delete or release an ACK worker VM directly in the ECS Console or ECS API** while it belongs to a node pool: that drops a live node abruptly, disrupts Pods/PVs, and may cause ACK to spawn unplanned replacements. **Remove Node + Release ECS Instance** destroys compute (and optionally data disks); never run it for a simple drain drill.

If you `cordon` a node and forget to `uncordon` it afterward, prolonged `SchedulingDisabled` state can leave new Pods Pending or distort autoscaling.

## 14. Stateful Workloads, Jobs, and Long Connections During Drains

### 14.1. Zonal Cloud Disks vs. VPC NAS

**Cloud disk / ESSD:** `ReadWriteOnce` PVs/PVCs normally bind to nodes in the disk's AZ. When a Pod is evicted and the scheduler only finds spare nodes in another AZ, it sticks Pending with **`volume node affinity conflict`**. `WaitForFirstConsumer` helps place **initial volume creation**, not move existing disks across AZs.

**NAS NFS:** Multiple Pods can mount `ReadWriteMany` over VPC mount targets. While NAS can span AZs per filesystem type, verify routes, DNS, permission groups, and POSIX UID/GID. Stalled NFS mounts can hang processes in I/O wait; do not equate Pod `Running` with working I/O.

### 14.2. StatefulSets and Quorum

For self-managed databases or message brokers:

- Check eviction ordering, quorum, and replication lag. Three replicas with a quorum of two can tolerate at most one unavailable member at a time.
- Never scale in a node pool holding the sole copy of data on local disk.
- Take application-consistent backups rather than relying purely on crash-consistent disk snapshots under active writes.
- Step down leaders cleanly before draining where supported, check lag, and never drain multiple AZs or multiple quorum members together.

### 14.3. Batch Jobs and CronJobs

A Job processing a massive file loses progress if evicted mid-run. The Job controller spawns a new Pod, yet cannot restore in-memory process checkpoints. Design:

- Persist checkpoints and state to OSS, RDS, or NAS.
- Use idempotency keys so retries never duplicate side effects.
- Configure `activeDeadlineSeconds`, retry/backoff, and failure alerts.
- For `CronJob`, verify control-plane restarts don't trigger duplicate runs.
- Schedule maintenance after critical batch jobs finish or pause them cleanly.

### 14.4. Caches and `emptyDir` Data

`emptyDir` and `hostPath` on system disks must never store the sole copy of invoices, queues, or databases. System disk replacement wipes them. For rebuildable caches, measure warm-up impact; for non-rebuildable data, migrate it off before maintenance.

## 15. Ingress, ALB, and User Experience During Maintenance

An evicted Pod should stop getting **new requests** once readiness turns false, yet EndpointSlices, kube-proxy, and ALB/Ingress controllers propagate updates with some delay. Users may also face:

- Keep-alive, WebSocket, or gRPC streams severed before app shutdown finishes.
- Duplicate client retries creating double orders if the backend committed a transaction before losing the response.
- DB connection pool spikes as replacement Pods boot simultaneously.
- 502/503/504 errors from unready backends or lagging health checks.
- Routes with `externalTrafficPolicy: Local` impacted when backends shift nodes, per ACK warnings.

**Verify end-to-end:**

1. Bounded client retries and idempotency tokens for state-changing requests.
2. Backend stops accepting new work and drains in-flight requests within `terminationGracePeriodSeconds`.
3. ALB/Ingress health checks align with app readiness and draining behavior.
4. Node/Pod capacity prevents DB connection storms, CPU starvation, or OOMs on restart.
5. Track 5xx, p95/p99 latency, dropped requests, consumer lag, and RDS errors per batch.

**Never edit public DNS** simply for rotating ECS nodes behind an ALB/Ingress. Public traffic continues hitting ALB while backend targets rotate underneath. If using direct NodePort/SLB setups, inspect mappings and health checks separately.

## 16. Monitoring During Maintenance and Stop Thresholds

| Signal Group | Where to Monitor | Action on Degradation |
|---|---|---|
| Control plane | ACK Upgrade Cluster status, API health, audits/events | Freeze parallel O&M, read task logs, contact support if stuck |
| Nodes | `kubectl get nodes`, pool events, kubelet/runtime versions | Do not start next batch while any node is `NotReady` |
| Pods | Ready/Available, restarts, Pending/`CrashLoopBackOff` | Check events, requests, probes, capacity |
| PDBs | `Allowed disruptions`, healthy/current/desired | Never force drain; fix blocker with review |
| Ingress/ALB | Healthy target counts, HTTP 5xx, p95/p99, connection resets | Pause node pool upgrade, keep healthy old backends |
| DNS/Network | CoreDNS, CNI, ENI IPs, network policies, packet drops | Inspect add-ons and VPC quotas |
| Storage | `FailedMount`, attach/detach, disk latency, NAS I/O | Halt batch and verify PV/PVC/data |
| Data | RDS replication lag, write errors, queue depth, consistency | Halt immediately on any data-loss risk |
| Cost | Parallel node pools, snapshots, EIP/NAT/logs | Track budget and cost allocation |

### 16.1. Sample Go/No-Go Thresholds

Operations might set (purely **illustrative**, calibrate to real SLOs):

- At least three Orders Pods `Ready` at every moment of maintenance.
- No 5xx spike above approved alert threshold; p95 latency stays within error budget.
- Zero new PVC `Pending`/mount errors; DB connection pool limits unbreached.
- Zero critical PDBs unexpectedly blocking drains and no `NotReady` nodes outside the canary.
- Post-batch soak window long enough to catch delayed startup, memory leaks, or queue lag.

If **any** critical threshold breaches, pause new batches, stabilize current state, and diagnose. **Pausing is not a version rollback**: already-upgraded nodes stay on the new version.

## 17. Auto Upgrade, Managed Node Pools, and Maintenance Windows

ACK supports **automatic cluster upgrades** scheduled in maintenance windows with automated prechecks and policies. Managed/Auto Mode pools also automate parts of node maintenance. However:

- Automation **does not guarantee zero downtime** if PDBs, probes, and replica spread are broken.
- Admins must still track **Kubernetes version support**, release notes, mandatory upgrade notices, and add-on compatibility.
- Size maintenance windows generously for prechecks, control plane, and node pools—especially with snapshots or slow-draining Pods.
- Maintain Staging and canary nodes to catch issues prechecks miss.
- In managed node pools, **auto repair** can drain/reboot faulty nodes; PDBs and HA remain vital.
- Per automation docs, **`cancel plan`** halts future scheduled steps without downgrading already-upgraded components.

Never rely solely on maintenance windows to avoid surprises like ECS host hardware events or AZ outages; apps must maintain HA continuously.

## 18. Troubleshooting Upgrades or Drains

| Symptom | Possible Cause | Inspection and Action |
|---|---|---|
| ACK precheck `Abnormal` | Deprecated APIs, old add-ons, unsupported OS/disk/network | Read details, remediate, re-run precheck; never blindly click `Ignore Warnings` |
| Control plane upgraded, app controller fails | Webhook/operator calls removed API or cert error | Check logs/controllers; update manifests/CRDs before continuing |
| `kubectl` timeouts during upgrade | API server undergoing rolling restart or network blip | Retry with backoff; separate brief blips from sustained outages |
| PDB `DisruptionsAllowed=0` | Too few Ready replicas or overly tight budget | Scale or restore Ready Pods first; do not disable eviction |
| Drain reports unmanaged Pod | Standalone Pod lacks a controller | Find owner, migrate to Deployment/Job per plan |
| Drain reports `emptyDir` | Local temp data would be lost | Classify, checkpoint/copy data; use flag only with approval |
| `FailedScheduling` post-drain | Nodes lack CPU/memory/IPs, taints/affinity, topology spread | Scale node pool or fix scheduling/quotas before next batch |
| `volume node affinity conflict` | Zonal cloud disk cannot attach in another AZ | Provision node in disk's AZ or design replication/DR |
| `FailedMount` NAS/CSI | CSI plugin, mount target, permissions, network | Check CSI add-on, DNS, SGs, NFS exports, UID/GID |
| ALB 502/503 after eviction | Broken readiness, slow target health, too few replicas | Pause, check probes/draining, add capacity |
| Streaming/gRPC resets | Short grace period or app ignores connection draining | Fix graceful shutdown and client retries/idempotency |
| System disk swap wiped node config | Hand-edits on system disk/`hostPath` overwritten | Restore from backup; move config into node pool/IaC |
| Batch stopped after 30 minutes | Pods failed to migrate due to PDB/finalizers/grace/capacity | Read Events; clear blocker and re-canary |
| Prolonged kubelet/runtime version skew | Node pool upgrade skipped or partial node failure | Inventory every node, check skew policy, complete rollout |
| CoreDNS/CNI/Ingress fails post-upgrade | Incompatible add-on or resource starvation | Check release notes; upgrade add-ons per guide |
| Spend spikes sharply | Old/new pools running together, leftover snapshots | Audit bills/tags/retention and clean up post-acceptance |

### 18.1. Never Force Past Blocks Without Knowing Why

When a drain blocks, **`--disable-eviction` bypasses PDBs**, and `--force` deletes unmanaged Pods in certain scenarios—turning safe maintenance into outages or data loss. Standard remediation is **restoring replicas, adding capacity, fixing unhealthy Pods, shrinking batches, and retrying**.

If an emergency requires overriding safeguards during a major incident, log the approver, accepted data loss, and recovery path—never treat override flags as routine shortcuts.

## 19. Rollback and Recovery: What Can Be Reverted vs. What Cannot

**Separate three recovery layers:**

| Layer | Rollback Mechanism | Limitations |
|---|---|---|
| **Application** | `kubectl rollout undo`, Helm/GitOps revert, route back to old backends | Valid only if DB schemas and configs remain compatible |
| **Node capacity** | Pause batches, uncordon untouched nodes, create a new node pool with supported config | Cannot guarantee downgrading kubelet/runtime on already-upgraded nodes |
| **Kubernetes control plane** | **Version downgrade/rollback is unsupported** | Fix compatibility forward or build/migrate to a new cluster per plan |
| **Data** | ECS disk snapshots, CSI snapshots, NAS backups, RDS backups/PITR | Requires restore testing, obeys RPO/RTO, may lose newest transactions |

### 19.1. Runbook If a Canary Node Pool Fails

1. **Pause** the node pool upgrade in ACK Console (if supported) to halt further drains.
2. Keep healthy older nodes and `Ready` Pods running; do not `uncordon` a node mid-disk-replacement.
3. Inspect Events, add-on logs, version skew, data disks/PVCs, and ALB SLOs.
4. If the issue is purely a new app version, roll back Deployment/Helm/GitOps per DB compatibility.
5. If the new node OS/runtime is incompatible, **provision a new node pool** with an OS/runtime **supported by the current control plane** and migrate workloads onto it rather than trying to downgrade upgraded nodes.
6. Engage Alibaba Cloud Support if a cluster upgrade hangs or versions appear inconsistent; never manually tamper with managed control plane components.
7. Once root cause is understood, verify in Staging, clear blockers, and reschedule node pool completion.

### 19.2. Why Snapshots Cannot Roll Back the Kubernetes API Server

Node/volume snapshots recover disks or databases. **ACK managed control planes** do not support version rollbacks via worker snapshots. Restoring an etcd/manifest backup is not a supported way to "downgrade ACK" post-upgrade. If an app strictly requires an older Kubernetes version, either fix the incompatibility or migrate to an authorized cluster running that version.

## 20. Creating a New Node Pool Instead of In-Place Upgrades

For major OS changes, host customizations, or strict canary control, **rolling migration onto a new node pool** is an alternative highlighted by ACK:

```text
Old node pool (OS A, runtime A)
     |
     | Scale up new pool first
     v
New node pool (OS B, runtime B)
     |
     | Test canary Pods, labels/taints/affinity
     v
Cordon/drain old nodes one by one
     |
     | App Pods Ready / PDB / SLO pass
     v
Remove old pool only after acceptance
```

**Pros:** Safe testing on fresh nodes, easy pause by stopping drains on old nodes, clear OS/runtime comparison. **Cons:** Dual compute billing while both pools exist; zonal disks/stateful Pods need careful migration; does not downgrade control plane versions.

Operational steps:

1. Create a new ACK node pool with target instance types, OS, container runtime, labels/taints, multi-AZ vSwitches, and official kubelet/containerd settings.
2. Scale up new nodes and confirm `Ready`, CSI/CNI/agents, and ImagePulls.
3. Target canary Pods via scheduling rules in lab/staging; confirm LBs send traffic only to healthy backends.
4. Cordon/drain old nodes sequentially, watching PDBs, Pod placement, PV attachments, and SLOs.
5. Wait out the business rollback window; delete old nodes/pools only after backups, zero remaining dependencies, and team approval.

Never delete the old node pool the second Pods show `Running`: validate real traffic, long jobs, queue lag, DB pools, and external integrations first.

## 21. Hands-On Lab: Draining a Node While Orders API Keeps Serving

### 21.1. Goals and Scope

Practice in an **authorized ACK lab** with at least three ECS worker nodes (across two AZs if possible), a **4-replica** Orders API Deployment, PDB `minAvailable=3`, appropriate Service/Ingress, and monitoring dashboards. Actually upgrading cluster versions is not required if lacking permissions/budget; rehearse **cordon/drain/uncordon** and draft the upgrade plan.

**Never run drain, system disk replacement, or node release on Production just to finish an exercise.** Record real metrics if executed, or mark clearly if simulated.

### 21.2. Tasks

1. Inspect cluster version, critical add-ons, and node pools/AZs via ACK Console and `kubectl`.
2. Inventory every Pod on the canary node, noting unmanaged Pods, `emptyDir`/`hostPath`, PVCs, and PDBs.
3. Deploy the sample Deployment (with a real image) and PDB `minAvailable=3`; confirm 4 `Ready` Pods.
4. Wire Service/Ingress/ALB in the lab; run a safe HTTP load test and record baseline 5xx, latency, and success rate.
5. Run `kubectl cordon NODE_NAME`; verify the node shows `SchedulingDisabled` while old Pods keep running.
6. Check `Allowed disruptions`; run `kubectl drain NODE_NAME --ignore-daemonsets --timeout=30m` **only if safety checks pass**.
7. Watch Pod replacement, time-to-Ready, topology placement, PDB status, and request success; verify sibling nodes had capacity.
8. If PDB blocks the drain, **do not use force flags**; add replicas/capacity or fix unhealthy Pods and retry.
9. Reboot/maintain the node **only if authorized by lab rules**, verify `Ready`, then run `kubectl uncordon NODE_NAME`.
10. Review ACK Console **Control Plane Precheck** and **Node Pool Precheck** (if permitted); draft a canary/batch upgrade plan **without clicking Upgrade**.
11. Document what data is lost during system disk replacement, which snapshots are needed, and why control-plane downgrades aren't possible.
12. Submit a report with command logs, before/after PDB status, disruption duration, costs, and recovery runbook.

### 21.3. Acceptance Table

| Test | Verification | Pass Criterion |
|---|---|---|
| T01 | Read versions/inputs | Correct cluster/Region/context, node pools, and target version |
| T02 | Deployment health | 4 Ready Pods before maintenance with meaningful health checks |
| T03 | PDB | `minAvailable=3`, `Allowed disruptions` reflects Pod health |
| T04 | Cordon | Node `SchedulingDisabled`; existing Pods undisturbed |
| T05 | Drain | Eviction via API honoring PDB without `--force`/`--disable-eviction` |
| T06 | Placement | Replacement Pods land on valid nodes/AZs without prolonged Pending |
| T07 | Availability | End-to-end request metrics stay within lab SLOs |
| T08 | Data safety | Zero persistent data loss; `emptyDir`/`hostPath` risks documented |
| T09 | Uncordon | Node returns `Ready` and `Schedulable` post-maintenance |
| T10 | Upgrade precheck | Deprecated API/add-on/OS warnings properly addressed |
| T11 | Recovery | Pause/retry plan exists without assuming cluster downgrade |
| T12 | Cost | Spare nodes, snapshots, and dual-pool costs accounted for |

### 21.4. Report Template

```text
Cluster / Region / Kubernetes version:
Canary node / AZ:
Ready Pods before drain:
PDB Allowed disruptions before / during / after:
Replacement Pod time-to-Ready:
HTTP success rate, p95 latency, 5xx:
Pending / FailedMount / Ingress errors:
Go/no-go criteria and decision:
Data impact, snapshots/backups:
Uncordon operation and final state:
```

If Pods cannot reschedule due to insufficient capacity, the exercise did not achieve non-disruptive maintenance—this is a **valuable learning finding**, never something to omit from the report.

## 22. Production Maintenance Checklist

- [ ] Target Kubernetes version, version skew, and support/upgrade notices verified.
- [ ] Release notes read; deprecated/removed APIs eliminated and add-on compatibility resolved.
- [ ] Staging rehearsal, backup/restore drill, maintenance window, and accountable owners confirmed.
- [ ] No unscheduled concurrent app/DB/network changes during the window.
- [ ] Replica counts, zone spread, node capacity, PDBs, and health checks verified.
- [ ] Critical PDBs show healthy `Allowed disruptions`; `--disable-eviction` never used as a shortcut.
- [ ] Apps implement readiness, liveness/startup probes, graceful shutdown, and retries/idempotency.
- [ ] ALB/Ingress health, connection draining, long requests, and latency tested.
- [ ] Stateful workloads have replication, backups, and AZ/PV attach plans; no unique data in `hostPath`/`emptyDir`.
- [ ] System disk replacement has pre-snapshots where needed and accounts for system disk wipe.
- [ ] CNI/CSI/CoreDNS, RAM, registry, monitoring, and network quotas verified compatible.
- [ ] Control plane upgraded first, node pools in batched/canary order afterward with soak checks.
- [ ] Pause thresholds and recovery plans prepared without relying on Kubernetes downgrades.
- [ ] `cordon`/`drain`/`uncordon` scoped to exact cluster/node; ECS instances never released outside ACK Console.
- [ ] Post-upgrade verification covers Pod Ready, PDBs, kubelet/runtime versions, request metrics, data, and sign-off.
- [ ] Cleanup plan removes temporary snapshots/node pools post-rollback window to control costs.

## 23. Official Documentation Sources

Verify current docs, as upgrade policies and features evolve across Kubernetes versions, cluster editions, and Regions:

- [Alibaba Cloud ACK — Upgrade clusters](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/upgrade-clusters/) — overview, upgrade impact, control plane/node pools, no downgrade support (updated October 30, 2026).
- [Alibaba Cloud ACK — Manually upgrade a cluster](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/update-the-kubernetes-version-of-an-ack-cluster) — prechecks, Console workflow, batch policies (September 2026).
- [ACK — 2026 changes to cluster upgrade policy](https://www.alibabacloud.com/help/en/ack/product-overview/product-announcement-announcement-changes-on-optimization-of-ack-cluster-upgrade-strategy) — 2-minor-version skew for managed 1.30+ and direct node upgrades (effective July 7, 2026).
- [ACK — Change operating system](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/replace-the-operating-system) — disk replacement, drain/PDB, `hostPath` data loss (October 2026).
- [ACK — Upgrade a node pool](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/node-pool-updates) — node pool upgrades, in-place vs. replace system disk.
- [ACK — Remove a node](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/remove-a-node-11) — drain node, release ECS instance, data disk risks.
- [ACK — Enable auto repair for managed node pools](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/auto-repair) — node repair, events, eviction, limits.
- [ACK — Support policy for Kubernetes versions](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/support-for-kubernetes-versions/) — supported versions and creation/upgrade bounds.
- [Kubernetes — Safely drain a node](https://kubernetes.io/docs/tasks/administer-cluster/safely-drain-node/) — `cordon`, `drain`, and DaemonSets.
- [Kubernetes — Disruptions and PDB](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/) — Eviction API, graceful termination, voluntary/involuntary disruptions.
- [Kubernetes — `kubectl drain` reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_drain/) — flags and limitations.

**Deployment note:** Node names, namespaces, images, replica counts, durations, and thresholds here are examples. State-changing commands (`cordon`, `drain`, `uncordon`, cluster/node upgrades) belong solely in authorized clusters under change management. **Infrastructure upgrade completion alone does not prove uninterrupted service; verify business metrics and SLOs before, during, and after maintenance.**
