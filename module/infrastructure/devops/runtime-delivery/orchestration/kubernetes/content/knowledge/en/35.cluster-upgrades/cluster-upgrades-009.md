# Verifying Networking, Storage, Autoscaling, and Applications After an Upgrade

A Kubernetes cluster can report a **successful** upgrade in the provider console, show all Nodes `Ready`, and keep system Deployments `Available`, while applications still fail: new Pods cannot obtain IPs, DNS resolution flakes, PVCs hang in `ContainerCreating`, HPAs fail to fetch metrics, or API requests error out from dropped connections during Pod replacement. **Completing an infrastructure upgrade is not equivalent to completing service verification.**

This lesson in the **Cluster Upgrades** chapter focuses on a layered verification workflow after modifying the control plane, Nodes, kubelet, CNI, CSI, add-ons, or Kubernetes version. Learners will design baselines, verify **networking, storage, autoscaling, and applications**, separate newly introduced faults from pre-existing issues, define acceptance gates, and respond safely when a criterion fails. The ultimate goal is confirming that desired state for Pods, Deployments, Services, and controllers translates into **real working state**, within SLO limits and with safe troubleshooting practices.

> **Operational boundaries:** examples use namespace `app`, Deployment `orders-api`, Service `orders-api`, PVC `data-orders-0`, and illustrative Node names. Observation commands are primarily read-only; commands creating Pods, applying manifests, or generating load are presented as **lab/approved** actions, not steps to run carelessly on production. Never alter/delete PVs, PVCs, Nodes, DaemonSets, or webhooks solely to make a test pass.

## 1. "Upgrade Complete" Must Be Defined by Restored Capability

### 1.1. Four Layers to Verify

```mermaid
flowchart TD
    U["Change: control plane, Nodes, kubelet, add-ons"] --> A["Layer 1: API, controllers, Nodes, core add-ons"]
    A --> B["Layer 2: Networking: CNI, DNS, Service, policy, north-south traffic"]
    A --> C["Layer 3: Storage: PVC/PV, CSI provision/attach/mount, data"]
    A --> D["Layer 4: Autoscaling: Metrics API, HPA, node provisioning"]
    B --> E["Application: startup, readiness, latency, data, transactions"]
    C --> E
    D --> E
    E --> G{"SLOs, smoke tests, and soak window pass?"}
    G -->|Yes| H["Accept upgrade and lock evidence"]
    G -->|No| I["Isolate, halt further rollout, recover safely"]
```

When an earlier layer breaks, checks at later layers can fail **in a cascade**. For example, DNS failure prevents an app from reaching its database; that is not necessarily an app bug. Conversely, seeing CoreDNS Pods `Running` is insufficient to prove DNS resolves cleanly from workloads.

| Layer | Key Questions | Criteria to Prove |
| --- | --- | --- |
| **Platform** | Are API server, Nodes/kubelet, and add-ons compatible and healthy? | Nodes stably Ready, API responsive, no widespread reconciliation/scheduling failures |
| **Networking** | Do new Pods get networking? Do DNS, Services, NetworkPolicies, and ingress work? | DNS resolves accurately; clients hitting Services receive responses; cross-Node/zone and external paths work |
| **Storage** | Can PVCs provision, attach, and mount; is data consistent? | Required PVCs Bound, zero FailedAttach/FailedMount on Pods, safe app read/write verification passes |
| **Autoscaling** | Do HPA and node scaling receive signals and provision capacity? | Metrics present; HPA computes valid recommendations; node provisioner responds per design |
| **Application** | Do requests, streams, jobs, and stateful services meet SLOs? | Ready/available replicas, error/latency rates, business and data checks within bounds |
| **Recoverability** | Is there a fallback path if delayed faults surface? | Plan to halt further waves, rollback/roll-forward, and clear per-layer ownership |

### 1.2. Upgrades Change Multiple Components Sequentially, Not All at Once

In practice, upgrades typically proceed in waves:

1. Control plane/API server upgrades (sometimes executed by a managed Kubernetes provider).
2. Add-ons update per compatibility matrices and platform procedures: CNI, DNS, CSI, kube-proxy or alternatives, Metrics Server, admission controllers, etc.
3. Node pools rotate gradually; kubelet, container runtime, CNI/CSI node plugins, and OS kernels may temporarily differ.
4. Workloads drain and recreate on new Nodes; traffic and volumes shift locations.
5. Cluster autoscalers/node provisioners may alter Node selection behavior for Pod requirements.

Therefore, verification must occur **after each meaningful stage**, not only at the end of all batches. While old and new Nodes coexist, test both groups; a defect isolated to new Nodes stays hidden if all traffic still hits old Pods.

## 2. Establishing Baselines and Go/No-Go Criteria

### 2.1. Pre-Upgrade Baselines Are Comparison Data, Not Just a "Green" Screenshot

Before changing anything (or pulling pre-change records if an upgrade already ran), store:

- Versions of Kubernetes control plane, kubelet, runtime, OS images, Node pools, add-ons, and drivers.
- Total Nodes, zone distribution, Ready Nodes, pressure/taint states, and old vs. new Nodes.
- Pod Ready ratios, Deployment available/desired, StatefulSet ready, Pending/CrashLoopBackOff counts.
- Prominent existing Events; record unresolved pre-existing issues so they aren't misattributed to the upgrade.
- DNS success/latency, Service call error rates, ingress errors, connection resets.
- Pending PVCs, attach/mount errors, backend storage latency, snapshot/restore health.
- HPA desired/current replicas, Metrics API/adapter health, CPU/memory, and custom metrics.
- Error rates, p95/p99 latency, throughput, queue lag, database replication/quorum, and critical service SLOs.

Never "eyeball" Pod health if traffic volume changed. Record **timestamps, environments, traffic patterns, Nodes/zones, versions**, and measurement definitions. One successful GET to one Pod does not prove real traffic across all clients is error-free.

### 2.2. Start with Read-Only Commands

```bash
kubectl config current-context
kubectl version
kubectl get nodes -o wide
kubectl get nodes --show-labels
kubectl get pods -A -o wide
kubectl get deployments,statefulsets,daemonsets -A
kubectl get events -A --sort-by=.metadata.creationTimestamp
```

Where permitted, check system service status:

```bash
kubectl -n kube-system get deployments,daemonsets,statefulsets
kubectl -n kube-system get pods -o wide
kubectl get apiservices
kubectl get csidrivers
kubectl get storageclasses
```

Do not assume every add-on resides in `kube-system`; many clusters use dedicated namespaces or managed add-on mechanisms. Cluster-scoped commands like `get nodes`, `get apiservices`, and `get csidrivers` may be denied by RBAC; document access limits rather than concluding resources are absent.

### 2.3. Defining Risk-Tiered Gates

| Verification Gate | Action on Failure | Rationale |
| --- | --- | --- |
| **G0: Control plane/Nodes** | Halt next Node/add-on batch | Platform must be stable before shifting more Pods onto new Nodes |
| **G1: Networking** | Halt traffic shifts, investigate CNI/DNS/Services | Network faults can sever dependencies across many workloads |
| **G2: Storage** | Halt moving StatefulSets/PVC Pods, protect writers/data | Deleting Pods or forcing detaches risks data corruption |
| **G3: Autoscaling** | Hold safe spare capacity, fix metrics and node provisioning | Broken autoscaling risks overload during rollouts |
| **G4: Application/SLO** | Halt change completion, rollback/roll-forward per runbook | Platform may look healthy while business behavior breaks |
| **G5: Post-change soak** | Open incident if delayed faults breach thresholds; do not declare success early | Memory leaks, connection pools, HPA, and CSI bugs can surface over time |

**Go/no-go** criteria must reflect existing service SLOs/error budgets/capacity, rather than an arbitrary blanket threshold like "under 1% errors is fine" for every app. Assign gate sign-off owners, timestamps, and archived evidence.

## 3. Platform Verification: API, Nodes, Versions, and Add-ons

### 3.1. Is the Control Plane Truly Ready?

```bash
kubectl version
kubectl cluster-info
kubectl get --raw='/readyz'
kubectl get apiservices
kubectl get events -A --sort-by=.metadata.creationTimestamp
```

`/readyz` reports aggregate API server health when authorized; a single `ok` does not prove scheduler/controller manager, etcd HA, and all add-ons are healthy. On managed clusters, inspect control-plane status and upgrade conditions via provider APIs where supported. On self-managed clusters, platform engineers check kube-apiserver, scheduler, controller manager, etcd quorum, members, and corresponding logs.

Separate **client connectivity issues from kubectl** from **actual API faults**: check kubeconfig context, DNS/routes, expired credentials, RBAC, and exact error messages. A `Forbidden` response does not mean the API server is down.

### 3.2. New Nodes Must Run Real Workloads, Not Just Report Ready

```bash
kubectl get nodes -o wide
kubectl describe node <new-node>
kubectl get node <new-node> -o yaml
kubectl get pods -A --field-selector spec.nodeName=<new-node> -o wide
```

Substitute `<new-node>` with a real Node. Check `status.nodeInfo.kubeletVersion`, `containerRuntimeVersion`, `osImage`, `kernelVersion`, `spec.providerID`, taints/labels, and `status.conditions`. While running mixed kubelet versions, enforce Kubernetes' **current version-skew policy** and provider compatibility matrices; never assume a kubelet version is valid merely because the Node reports `Ready=True`.

| Node Signal | Possible Underlying Issue |
| --- | --- |
| `Ready=False` or `Ready=Unknown` | Kubelet/runtime/network/heartbeat unhealthy; underlying VM may still be up |
| `NetworkUnavailable=True` (when used by driver) | CNI or Node routing may not be operational yet |
| `MemoryPressure=True`, `DiskPressure=True` | Pods may be evicted or blocked from scheduling |
| `SchedulingDisabled` | Node is cordoned; no normal new Pods scheduled |
| Node Ready yet Pod `FailedCreatePodSandBox` | Typically points to CNI/IPAM/runtime and Node investigation |
| Node Ready yet Pod `FailedMount` | Investigate CSI/kubelet/storage on that Node |
| New Node holds fewer Pods than expected | Taints, affinities, topology, capacity, or workloads haven't targeted the Node yet |

Kubelet and node-level add-ons must match the new image/kernel. A CNI working on old Nodes might clash with eBPF/kernel or network setups on new Nodes; a CSI Node plugin might fail to start due to taints/tolerations or host permissions.

### 3.3. Checking API Registrations and Extension Controllers

After upgrading add-ons/operators, `kubectl get crd` working does not prove conversion webhooks or CRD migrations are healthy:

```bash
kubectl get customresourcedefinitions
kubectl get apiservices
kubectl get validatingwebhookconfigurations,mutatingwebhookconfigurations
kubectl -n kube-system get pods -o wide
```

If CRDs affect apps, read **a real non-sensitive custom resource** and check whether the controller reconciled `observedGeneration` and conditions post-upgrade. An `Available=False` APIService can break the Metrics API; admission webhooks with TLS/`caBundle` errors can block `kubectl apply` even while existing workloads keep running.

Never edit `failurePolicy` or delete webhooks just to pass tests without security evaluation and approval; doing so can admit policy-violating resources.

## 4. Post-Upgrade Network Verification: From Pod IPs to External Paths

Test networking across **multiple independent paths**: new and old Pods, same-Node and cross-Node, same-zone and cross-zone, Pod → Service, Pod → DNS, external client → Ingress/Gateway, and permitted egress. Testing only direct Pod IP connectivity skips verifying kube-proxy/eBPF Service routing and load balancing.

### 4.1. Recording CNI and Pod Network State

```bash
kubectl -n kube-system get daemonsets
kubectl -n kube-system get pods -o wide
kubectl get nodes -o wide
kubectl -n app get pods -o wide
kubectl -n app get events --sort-by=.metadata.creationTimestamp
```

Adjust namespace if CNI runs elsewhere. Check CNI DaemonSet desired/current/ready counts, Node Pod CIDR/IP allocation, new Pod IP assignment, and Events for `FailedCreatePodSandBox`, IPAM errors, CNI gRPC timeouts, missing routes/MTU mismatches, or NetworkPolicy denials. CNIs vary across overlay, native routing, eBPF, or cloud mechanisms; do not blame one MTU/routing cause across all plugins.

If faults occur **only on new Nodes**, compare Node OS/kernel, agent image/daemonset placement, taints/tolerations, IP capacity, and network config. If faults affect **all Nodes**, inspect Service dataplane, CoreDNS, NetworkPolicy, or cloud networking changes post-upgrade.

### 4.2. Checking Internal and External DNS

```bash
kubectl -n kube-system get services
kubectl -n kube-system get endpointslices
kubectl -n app get service orders-api -o yaml
kubectl -n app get endpointslices -l kubernetes.io/service-name=orders-api -o yaml
```

From an **existing authorized debug Pod** equipped with DNS tools, run checks such as:

```bash
# "netcheck" is just an illustrative lab Pod containing nslookup.
kubectl -n app exec netcheck -- nslookup kubernetes.default.svc.cluster.local
kubectl -n app exec netcheck -- nslookup orders-api.app.svc.cluster.local
kubectl -n app exec netcheck -- nslookup example.com
```

These commands assume cluster domain `cluster.local`, which is **not true on every cluster**. Use the real domain from DNS config and Pod `/etc/resolv.conf`. `netcheck` is illustrative and does not exist by default; never spin up unauthorized debug Pods in production.

Classify results:

- **Internal Service names fail to resolve:** inspect Pod `/etc/resolv.conf`, DNS Service/EndpointSlice, CoreDNS config/logs, Pod→DNS networking, NetworkPolicy.
- **Internal resolves, external fails:** check upstream resolvers, egress, DNS forwarding, firewalls/NetworkPolicy.
- **Resolves to right IP yet connection times out:** not pure DNS failure; check Service routing, Ready endpoints, policies, app ports, or Pod firewalls.
- **Only new Pods fail:** inspect Pod DNS policy, node-local DNS, new Node CNI, or runtime.
- **Results vary by Node/zone:** inspect DaemonSets, node-local caches, topology/routing, and inter-zone paths.

Never declare DNS stable from one `nslookup`; run repeated queries over a representative window, measuring success rate/latency per Node.

### 4.3. Services and EndpointSlices: Routing Properly to Ready Pods?

```bash
kubectl -n app get service orders-api -o yaml
kubectl -n app get endpointslices \
  -l kubernetes.io/service-name=orders-api -o yaml
kubectl -n app get pods -l app=orders-api -o wide
```

Compare Service `spec.selector` with Pod labels, `ports[].port`/`targetPort`, Pod readiness, and EndpointSlice `addresses` and `conditions.ready`. During Pod rollouts, EndpointSlices may show `terminating=true`/`serving`; that is transient state, not automatically an error.

From an authorized debug Pod, query an HTTP endpoint **designed for smoke testing**, e.g.:

```bash
kubectl -n app exec netcheck -- \
  curl -fsS --max-time 5 http://orders-api.app.svc.cluster.local/health/ready
```

If the real app uses HTTPS, gRPC, another port, authentication, or NetworkPolicy restrictions, adapt the probe to match its **contract and security posture**. Never expose endpoints publicly or disable auth just to run `curl`. Test from a Pod sharing policies/service account/node topology with real callers; a privileged debug Pod may succeed while the real app is blocked.

One passing HTTP request proves only one routing path at one instant; verify error-rate and latency metrics across representative workloads for stability.

### 4.4. NetworkPolicy and Traffic Segmentation

After upgrading CNI or dataplanes, test **both permitted traffic and denied traffic**. "Everything connects" can be a security failure if policies stopped being enforced.

```bash
kubectl -n app get networkpolicies
kubectl -n app describe networkpolicy <policy-name>
kubectl -n app get pods --show-labels
```

Tests must align with expected policies: frontend Pods reach API, API reaches DB on the right port, isolated namespaces cannot reach sensitive workloads. Run deny tests only in authorized sandboxes/test paths without probing unauthorized systems. The CNI must genuinely implement and enforce NetworkPolicies; the Kubernetes API accepting a policy object does not prove dataplane enforcement.

NetworkPolicy or eBPF dataplane changes can also affect DNS, readiness probes, metric scraping, and admission webhooks. When isolating failures, log source/destination namespaces, pod labels, IP/port/protocol, Node, timestamp, and matching rules.

### 4.5. Ingress/Gateway, TLS, and External Paths

Also check north-south paths:

```bash
kubectl -n app get ingresses
kubectl -n app get httproutes.gateway.networking.k8s.io
kubectl -n app get service orders-api
kubectl -n app get endpointslices -l kubernetes.io/service-name=orders-api
```

`get httproutes.gateway.networking.k8s.io` succeeds only if Gateway API CRDs are installed. Clusters may use Ingress, Gateway, service mesh, or LoadBalancer Services; do not assume all exist.

Tests must verify external DNS, TLS certificates/SNI, HTTP status, Host/Path routing, sessions, rate limits, and keep-alive connections. From an authorized client (external or test environment), send requests to real URLs and record latency/errors. `Ingress controller Pod Ready` does not prove LoadBalancer, DNS, or certificate configurations are valid.

## 5. Storage Verification: PVCs, CSI, and Data Integrity

### 5.1. Three Distinct Stages

A PVC can hang waiting to bind, bind successfully while failing to attach to a Pod, or attach yet fail kubelet mount. After control plane/Node/CSI upgrades, separate these stages:

```mermaid
flowchart TD
    A["Pod references PVC"] --> B{"PVC Bound?"}
    B -->|No| C["Check StorageClass, bindingMode, provisioner, quota, topology"]
    B -->|Yes| D{"Pod Scheduled?"}
    D -->|No| E["Check PV nodeAffinity, zone, resources/taints/selectors"]
    D -->|Yes| F{"Driver requires controller attach?"}
    F -->|Yes| G["VolumeAttachment, CSI controller, cloud/backend"]
    F -->|No| H["Kubelet and CSI node publish/mount"]
    G --> H
    H --> I{"Mount and app I/O succeed?"}
    I -->|No| J["Filesystem, mount options, credentials, ACL, fsGroup, backend"]
    I -->|Yes| K["Verify data integrity and application"]
```

A `Bound` PVC **does not guarantee** the volume is attached/mounted or writable by the app. Some CSI drivers skip VolumeAttachments (`attachRequired=false`); missing VolumeAttachment objects are not errors for those drivers.

### 5.2. Storage Observation Commands

```bash
kubectl -n app get pvc -o wide
kubectl -n app describe pvc data-orders-0
kubectl -n app get pvc data-orders-0 -o yaml
kubectl get persistentvolumes
kubectl get storageclasses
kubectl get csidrivers
kubectl get csinodes
kubectl get volumeattachments.storage.k8s.io
kubectl -n app get events --sort-by=.metadata.creationTimestamp
```

From a Bound PVC, read `spec.volumeName` and inspect that **exact PV**:

```bash
kubectl -n app get pvc data-orders-0 -o jsonpath='{.spec.volumeName}{"\n"}'
kubectl describe pv <pv-name>
kubectl get pv <pv-name> -o yaml
```

If cluster-scoped commands fail with `Forbidden`, note the RBAC limit and hand over PVC UID, Pod UID, StorageClass, Node, and Events to the storage team. Do not default to broad admin rights merely to read more.

### 5.3. Checking Provisioning and Binding Modes

Two common `StorageClass.volumeBindingMode` settings:

| Mode | Meaning and How to Verify |
| --- | --- |
| `Immediate` | Provisions/binds PVC immediately on creation; prolonged Pending indicates provisioner/selector/capacity/quota/backend issues |
| `WaitForFirstConsumer` | Delays binding/provisioning until a consuming Pod schedules so topology is considered; a Pending PVC **can be normal without a consumer** |

If a test creates a PVC without a Pod under `WaitForFirstConsumer`, do not conclude the upgrade broke CSI just because the PVC hasn't Bound. Hardcoding `spec.nodeName` on a Pod can bypass delayed-binding scheduler logic; use proper scheduling constraints in tests.

Post-upgrade, inspect default StorageClass, provisioner names, parameters, and CSI sidecar/controller compatibility. Backends often require IAM/cloud permissions; `ProvisioningFailed` with `PermissionDenied` must be fixed at the driver/backend level, not by restarting the app.

### 5.4. Attach and Mount on New Nodes

If a Pod on a new Node hits `FailedAttachVolume` or `Multi-Attach`:

- Identify PVC/PV/volume ID, new Node, old Node, and whether the old Pod is `Terminating` or `Unknown`.
- Inspect VolumeAttachment if used by the driver—especially `spec.nodeName`, `status.attached`, `status.attachError`.
- Check per-Node attach limits, backend attachment state, zone, and CSI controller logs matching Event timestamps.
- For StatefulSets, **never** force-detach, delete VolumeAttachments, or force-delete the old Pod before confirming the old writer has stopped/been fenced.

If `FailedMount`:

- Verify the CSI node DaemonSet runs on the **exact Node**, the driver registered via CSINode, and kubelet can reach the node plugin.
- Read specific Events (filesystem type, mount options, Secrets, network filesystem, permissions, device paths).
- Distinguish `volumeMode: Filesystem` from `Block`; never treat `volumeMounts` and `volumeDevices` interchangeably.
- If the Pod is Running yet the app gets `Permission denied`, check `runAsUser`, `fsGroup`, ACLs, `readOnly`, and backend policies; that is a **post-mount** issue.

Never run `mkfs`, delete PVCs, alter `reclaimPolicy`, or `chmod 777` during verification. Such actions hide bugs or destroy data.

### 5.5. Read/Write and Data Integrity Checks

For live stateful workloads, verify through **application APIs and data metrics**: a tagged canary record, keyed query, replication lag, checksum, or runbook consistency check. Never write directly into the data directory of a running database volume.

In a sandbox, create a dedicated PVC and Pod, write a sentinel file, restart the **test Pod** per approved procedure, and verify data remains intact upon remount. Tests must use an appropriate StorageClass and never target production PVCs. Across multiple zones, choose matching Node/PV topology and validate driver-supported detach/reattach flows.

**A Bound PVC and Ready Pod still do not prove integrity.** Databases/queues must confirm quorum, replication, WAL/recovery state, latency, and consistency after old Nodes drain.

### 5.6. Are Backups and Snapshots Still Working?

If the cluster uses VolumeSnapshot CRDs/controllers and a snapshot-capable driver, confirm `VolumeSnapshotClass`, the snapshot controller, and creating/restoring a test snapshot **without impacting real data**. A `ReadyToUse` snapshot object does not replace periodic restore testing and app-level consistency verification.

After upgrading CSI, also watch backup jobs, volume resizes, and cleanup; these operations can fail even when normal read/write succeeds. Never alter retention/reclaim policies or delete failed backups just to turn dashboards green.

## 6. Autoscaling Verification: From Metrics to New Pods and Nodes

### 6.1. Distinguishing HPA, VPA, and Node Autoscaling

| Mechanism | Controlled Target | Signals and Effects to Verify |
| --- | --- | --- |
| **Horizontal Pod Autoscaler (HPA)** | Desired replicas of workloads supporting scale subresources | CPU/memory or custom/external metrics, scale-up/down policies, HPA conditions |
| **Vertical Pod Autoscaler (VPA)**, if installed | Recommends/applies container requests per configured mode | Recommender/Updater/Admission, restart and scheduling effects |
| **Cluster Autoscaler / Karpenter / equivalent node provisioner** | Node capacity, machine groups, or NodePools | Unschedulable Pods, provisioning, quotas, taints/zones/instance types, and cost |
| **Cron/queue-driven scalers like KEDA**, if installed | Replicas driven by external triggers | Adapter/custom metrics/trigger credentials, polling, scale-to-zero limits |

HPA does not create Nodes. Node autoscalers do not fix app HPA logic. Post-upgrade, scaled-up Pods can sit Pending due to lack of capacity even when HPA calculates perfectly.

### 6.2. Checking the Metrics API

```bash
kubectl top nodes
kubectl top pods -A
kubectl get apiservice v1beta1.metrics.k8s.io -o yaml
kubectl -n kube-system get deployments
```

`kubectl top` relies on Metrics Server or an equivalent Metrics API implementation. `v1beta1.metrics.k8s.io` is a common APIService name, though you should verify on your actual cluster. If `top` fails, classify:

- APIService not `Available`: possibly Service/EndpointSlice, TLS, discovery, or API aggregation failure.
- Metrics Server fails to scrape new Node kubelets: check Node addresses, certificate trust, firewalls, auth, or version compatibility.
- Individual Pods lack metrics due to fresh startup/insufficient samples: does not mean the cluster-wide metrics pipeline is broken.
- Custom/external metrics adapters fail while `kubectl top` works: HPAs using non-CPU/memory metrics can break independently.

Never work around issues by disabling cluster-wide TLS verification or granting overly broad privileges to Metrics Server without security review.

### 6.3. Is HPA Calculating and Controlling Properly?

```bash
kubectl -n app get hpa
kubectl -n app describe hpa orders-api
kubectl -n app get hpa orders-api -o yaml
kubectl -n app get deployment orders-api -o wide
kubectl -n app get pods -l app=orders-api -o wide
```

Inspect `spec.minReplicas`/`maxReplicas`, `spec.metrics`, `status.currentMetrics`, `status.desiredReplicas`, `status.currentReplicas`, and conditions such as `AbleToScale`, `ScalingActive`, `ScalingLimited`. Calling "HPA broken" requires checking exact messages; e.g., `ScalingLimited=True` may simply reflect hitting min/max bounds rather than a dead metrics pipeline.

For CPU utilization, HPA compares CPU usage against **requests.cpu**. If a rollout changed resource requests or omitted requests, scaling behavior shifts even when raw CPU consumption is unchanged. HPA also applies missing-metric, startup, and stabilization rules; replicas may not shift immediately on a single sample.

**Never use one `kubectl get hpa` snapshot to prove HPA works.** Observe across multiple metric cycles, desired/current counts, Deployment actuals, and min/max bounds.

### 6.4. Controlled Scaling Test in the Lab

A valid HPA test applies **bounded** load to an authorized sandbox endpoint long enough for metric collection and reconciliation, measuring:

1. Metric actually rises (CPU/memory/configured custom metric).
2. HPA reads the metric and computes desired replicas per policy.
3. Deployment creates new replicas.
4. Scheduler places Pods; if Nodes are full, the node autoscaler adds capacity per policy.
5. New Pods become Ready and serve traffic; error rates and p95/p99 stay within limits.
6. After load drops, scale-down respects stabilization windows without dropping requests or data.

Never stress production to "test HPA"; load tests can breach SLOs or trigger retry storms. When load generation is prohibited, use historical metrics/scaling logs and test in a topology-equivalent staging cluster.

### 6.5. When HPA Increases Replicas Yet Nodes Do Not Scale

```bash
kubectl -n app get pods -o wide
kubectl -n app get events --sort-by=.metadata.creationTimestamp
kubectl get nodes -o wide
kubectl -n app describe pod <pending-pod>
```

`FailedScheduling` Events reveal why Pods sit Pending: `Insufficient cpu`, memory, taints, affinities, PV node affinity, or topology. A node provisioner may fail to spin up machines due to cloud quotas, image incompatibility, NodePool restrictions, exhausted subnet IPs, instance type limits, or Pod specs matching no Node template.

Inspect logs/status of the actual controller deployed (Cluster Autoscaler, Karpenter, managed auto-provisioning, etc.). Do not assume a Deployment named `cluster-autoscaler` exists everywhere. If new Nodes provision yet sit `NotReady`/broken CNI, HPA and node provisioning may both be working while capacity still fails to join.

## 7. Application Verification: Startup, Rollouts, Traffic, and Business Data

### 7.1. Rollout Status Does Not Replace Transaction Verification

```bash
kubectl -n app get deployment orders-api -o wide
kubectl -n app rollout status deployment/orders-api --timeout=120s
kubectl -n app get pods -l app=orders-api -o wide
kubectl -n app describe deployment orders-api
kubectl -n app get events --sort-by=.metadata.creationTimestamp
```

Verify Deployment `spec.replicas`, `status.readyReplicas`, `availableReplicas`, `updatedReplicas`, and conditions. Check whether Pods shifted onto new Nodes, experienced restarts or `CrashLoopBackOff`, failed readiness probes, pulled images slowly, or hit resource limits.

**Pod Running differs from Pod Ready.** A process may start yet fail to connect to its DB or serve requests. `ReadinessProbe` controls whether a Pod receives Service traffic; failing `LivenessProbe` triggers container restarts; `StartupProbe` accommodates slow initialization. Kubelet/CNI upgrades can alter startup/network timing; measure rather than disabling probes to hide errors.

### 7.2. Testing Simultaneously Inside and Outside the Cluster

Application checks should cover:

| Path | Test | Signals to Observe |
| --- | --- | --- |
| Inside Pod → dependencies | App calling DB, cache, queue, DNS, internal services | Connection errors, timeouts, auth/TLS, latency |
| Client Pod → Service | `GET /health/ready` or authorized smoke API | Proper responses, endpoint selection, DNS, policy |
| External → Ingress/Gateway | Real HTTPS path, Host/path/TLS | HTTP 2xx/expected status, certificate, 5xx, timeouts |
| Business writes | Tagged test transaction in sandbox | Single side effect, no duplicates, accurate readback |
| Stateful apps | Quorum, leader, replication, PVC, recovery | No split-brain, lag/consistency within standard |
| Jobs/workers/queues | Publish test message and inspect processing | Proper acks, no loss/duplication, backlog drains |
| Long-lived sessions | HTTP keep-alive, gRPC streams, WebSocket reconnects | Clean resume/offsets, no dropped events |
| Batch/cron | Safe reversible/cleanable test job | Expected execution count and outcome |

In production, never create real payments/orders for testing. Use purpose-built synthetic transactions, sandbox accounts, or read-only checks that surface faults without side effects. Agree on permissions and test-data cleanup upfront.

### 7.3. Graceful Shutdown and Pod Replacement

Node pool upgrades commonly cordon/drain and recreate Pods. During termination:

- API server sets `deletionTimestamp`; EndpointSlices may mark the old Pod `terminating=true` and `ready=false`.
- Kubelet runs `preStop` (if present), sends the stop signal (typically SIGTERM), waits `terminationGracePeriodSeconds`, and may force-kill afterward.
- The app must stop accepting new requests, drain in-flight requests/connections, and flush/commit within the deadline.
- Clients must handle connection resets/timeouts and perform **bounded, idempotent retries**; Service DNS does not preserve existing TCP sockets.

On sudden Node death, **SIGTERM may never arrive**; relying purely on graceful shutdown cannot protect all transactions. For databases/stateful Pods, confirm the old writer truly stopped or is fenced before promoting a new writer.

In post-upgrade verification, correlate rollout/drain timestamps with error rates, disconnects, request latency, retries, and duplicate handling. Do not automatically excuse transient 503s during Pod replacement: judge them against approved SLOs and impact budgets.

### 7.4. Testing on New Nodes Across Multiple Failure Domains

When upgrading Node groups sequentially, workloads may linger on older Nodes. Verify your **actual test sample**:

- Are Pods on old or new Nodes—what Node version/kubelet/OS?
- Which zone are Pods in, crossing inter-zone networks or zonal volumes?
- Do clients hit Services, Gateways, meshes, or direct Pod IPs?
- Does live traffic actually reach new Pods in expected proportions?
- Do labels/taints/`topologySpreadConstraints` prevent Pods from landing on new Nodes?
- Do container images support the new Node CPU architecture, e.g., amd64/arm64 if changed?

Never count a Deployment being `Available` as proof it runs safely on new Nodes if the scheduler has not placed any replicas there.

### 7.5. Security and RBAC Impact

Post-upgrade, verify ServiceAccount token mounting, admission policies, RBAC, Pod Security Admission, network policies, and workload TLS trust. An application returning 403 due to API permissions or admission differs from `connection refused` due to networking. Never grant `cluster-admin` or turn off policies just to turn smoke tests green.

## 8. Observability and Post-Upgrade Soak Windows

### 8.1. Correlating Kubernetes Events with Metrics and Traces

```bash
kubectl -n app get events --sort-by=.metadata.creationTimestamp
kubectl -n app describe pod <pod-name>
kubectl -n app logs <pod-name> -c <container-name> --timestamps --tail=200
kubectl -n app logs <pod-name> -c <container-name> --previous --timestamps --tail=200
```

`--previous` helps only if a prior container instance exists; missing previous logs do not prove no error ever occurred. Events expire via TTL/aggregation and lose history over time; pair them with centralized logging and metrics. On new Nodes, monitor kubelet, runtime, CNI, CSI node plugins, and add-on controllers on the same timeline.

Where metrics support PromQL, **illustrative indicators** include:

```promql
# 5xx error ratio for a service, depending on actual metric/label names
sum(rate(http_requests_total{service="orders-api",status=~"5.."}[5m]))
/
clamp_min(sum(rate(http_requests_total{service="orders-api"}[5m])), 1)

# Container restart increase over 15 minutes
sum(increase(kube_pod_container_status_restarts_total{namespace="app"}[15m]))

# Ready Pods: metric from kube-state-metrics if installed
sum(kube_pod_status_ready{namespace="app",condition="true"})
```

**Metric names and labels are not universal across clusters.** These examples assume matching exporters; verify against your environment. Using `clamp_min(...,1)` only prevents division by zero in the example; if RPS is below 1, it distorts the true ratio. For low-traffic services, use raw counts or SRE-defined rate rules to avoid small-sample artifacts.

### 8.2. Choosing Observation Windows by Failure Mode

Some bugs surface immediately (Pod sandboxes, DNS, mounts), some after multiple cycles (HPA scale-down, cert reloads, post-drain volume detaches), and some only when cron jobs run or throughput climbs.

| Failure Mode | Short Observation | Extended Observation |
| --- | --- | --- |
| CNI/Service/DNS | New Pods get IPs, DNS resolves, requests succeed | Per-Node/zone error rates, connection reuse, policy enforcement |
| CSI/PVC | Provisioning, attach, mount, basic I/O | Detach/reattach, snapshots, backups, resizes, repeated mounts |
| HPA/Node autoscaler | Metrics/APIService present, HPA conditions | Scale-out/in under real load, node provisioning, stabilization |
| Deployment/API | Ready replicas, routes, health endpoints | p95/p99, memory, retries, request draining, error budgets |
| Stateful/queues | Quorum, reconnects, basic I/O | Replication lag, backlogs, checkpoints, duplicates, data consistency |

Never declare "finished" from a single point-in-time green dashboard. Observe across enough reconciliation loops, autoscaling cycles, backup runs, or traffic windows matching identified risks. If a scheduled job cannot be observed immediately, mark **verification incomplete** with an explicit owner to follow up per change process.

## 9. Verification Workflow Usable as a Runbook

```mermaid
flowchart TD
    A["Complete an upgrade phase"] --> B["Confirm scope and baseline"]
    B --> C{"API, Nodes, add-ons healthy?"}
    C -->|No| X["Halt next batch; diagnose platform"]
    C -->|Yes| D{"DNS/CNI/Service/Policy/Ingress pass?"}
    D -->|No| Y["Isolate network by Node/zone"]
    D -->|Yes| E{"PVC/CSI, attach/mount, and data pass?"}
    E -->|No| Z["Halt stateful moves; protect writer"]
    E -->|Yes| F{"Metrics/HPA/Node scaling pass?"}
    F -->|No| G["Hold capacity, fix metrics/provisioner"]
    F -->|Yes| H{"App smoke tests and SLOs pass?"}
    H -->|No| I["Diagnose app, rollback/roll-forward"]
    H -->|Yes| J["Monitor post-change soak window"]
    J --> K{"New errors or SLO breaches?"}
    K -->|Yes| I
    K -->|No| L["Close change with evidence"]
```

### 9.1. Phase 0: Confirm Upgrade Scope

Before testing, document: did the control plane change version? Which Node pools rotated? Which CNI/CSI/CoreDNS/Metrics Server/chart versions changed? Were any APIs/CRDs removed or deprecated? Never treat heterogeneous NodePools or availability zones as one uniform group.

### 9.2. Phase 1: API, Node, and Add-on Readiness

Run Section 3 commands, checking Node counts and versions against the plan. If old Nodes still host most Pods, note that new Nodes lack sufficient verification; never approve the next Node replacement wave while CNI/CSI on the new node pool isn't ready.

### 9.3. Phase 2: Network and Storage Verification

Pick approved canary services, test DNS/Services/Ingress and policies; use test volumes or stateful app APIs to verify read/write. Classify Events (`FailedCreatePodSandBox`, `FailedScheduling`, `ProvisioningFailed`, `FailedAttachVolume`, `FailedMount`) to route cleanly to owning teams.

### 9.4. Phase 3: Metrics, HPA, and Node Provisioning

Check `kubectl top`/APIService/HPA conditions; in lab practice, apply bounded load and track HPA recommendations and new Pod scheduling. If Nodes lack capacity or the autoscaler fails, assess risk before continuing rollouts that reduce replicas.

### 9.5. Phase 4: Application and SLOs

Run approved synthetic transactions, hit Services from representative Nodes/namespaces, check ingress TLS, queue/DB health, and retries. Compare against baseline under matching traffic profiles rather than relying solely on `kubectl rollout status`.

### 9.6. Phase 5: Close After Observation Window

Check alerts, repeat Pod replacement/load checks or scheduled backup cycles. Attach version evidence, timestamps, test outcomes, anomaly analyses, and approver sign-off. Any deferred checks (e.g., weekend snapshot restore) must stay tracked as pending with clear owners—never marked fully complete.

## 10. Typical Post-Upgrade Scenarios

### Scenario A: New Pods on Upgraded Nodes Fail DNS Resolution

**Facts:** Deployment still has Ready Pods on old Nodes; new Pods time out reaching DNS. CoreDNS Deployment keeps full replicas.

**Hypotheses:** CNI/NodeLocal DNSCache or policies/node networking on new Nodes block Pods from DNS, or new Pod DNS configs changed. CoreDNS Deployment Ready alone does not prove end-to-end DNS works.

**Evidence to collect:** Pod IP/Node, `/etc/resolv.conf`, DNS Service/EndpointSlice, Pod→DNS path, CNI logs on new Nodes, NetworkPolicies, per-Node DNS success timeseries. Run `nslookup` from Pods on both old and new Nodes where permitted.

**Action:** halt replacing more Nodes; fix CNI/DNS issues on new Nodes or managed configs; re-verify internal and external DNS plus Service requests; avoid blindly editing CoreDNS if failures are isolated to new Nodes.

### Scenario B: Service Works Internally Yet Ingress Returns 502

**Facts:** Pods reach `orders-api` via ClusterIP; external clients receive 502 after an Ingress controller upgrade.

**Hypotheses:** Ingress/backend endpoints out of sync, wrong Service targetPort, upstream TLS/mTLS mismatch, ingress-nginx/Gateway config change, or failing LB health checks. Not a basic Pod-networking fault.

**Evidence:** external client requests, Ingress/Gateway rules, Service/EndpointSlice, ingress controller logs, LB backend health, TLS handshakes, and status per Host/path.

**Action:** isolate Ingress/LB config changes, restore a compatible release through canonical sources, verify end-to-end with real hostnames/certificates. Avoid verifying only via `kubectl port-forward`, as it bypasses multiple network layers.

### Scenario C: PVC Bound Yet StatefulSet Pod Hits FailedMount on New Node

**Facts:** New Pod schedules onto Node B, PVC is Bound to the right PV; Events show `FailedMount`, CSI node plugin on Node B lacks registration or mount options clash with the OS.

**Hypotheses:** CSI node/kubelet/driver compatibility issue, not provisioning. VolumeAttachment (if used) may already report `attached=true`.

**Evidence:** Pod Events, CSINode, node-plugin DaemonSet, kubelet logs, driver/OS versions, PV/StorageClass/mountOptions, backend volume state.

**Action:** halt moving stateful workloads, resolve CSI/node incompatibility, protect writers and data; never format volumes or delete PVCs. Verify app read/write once mounted again.

### Scenario D: HPA Fails to Scale Despite High CPU

**Facts:** Pod CPU rises yet HPA desired replicas stay flat; `kubectl top` returns data on old Nodes while missing new Nodes, or APIService is unavailable.

**Hypotheses:** Metrics Server cannot scrape new Node kubelets, API aggregation/TLS failed, or HPA lacks CPU requests/custom metrics.

**Evidence:** HPA conditions/currentMetrics, Metrics APIService, Metrics Server logs, CPU requests, Node addresses, container metrics, and metric adapters if used. Check min/max and stabilization before blaming metrics.

**Action:** repair the metrics pipeline, keep safe capacity while remediating, and run bounded HPA tests in staging; never flood production to see if replicas grow.

### Scenario E: Cluster Is Green Yet App Errors Rise During Pod Replacement

**Facts:** Nodes Ready, DNS and PVCs healthy; Deployment holds desired/available replicas yet p99 spikes and 503s appear during drain windows.

**Hypotheses:** new Pods take traffic with cold caches/connection pools; old Pods terminate before draining in-flight requests, readiness/startup probes are mistuned, or client retries amplify load.

**Evidence:** timeline of EndpointSlice `terminating/serving`, SIGTERM/preStop logs, `terminationGracePeriodSeconds`, readiness, in-flight requests, 5xx, retries, traffic split by version/Node.

**Action:** tune graceful shutdown, startup/readiness probes, bounded jittered idempotent retries, and rollout capacity; apply via change control. Never delete probes or accept 503s blindly.

### Scenario F: Node Autoscaler Provisions Machines Yet Pods Stay Pending

**Facts:** HPA increases desired replicas, Node pool adds VMs, yet new Nodes sit `NotReady` or `Ready` without CNI IPs and Pods stay `Pending`.

**Hypotheses:** compute provisioned fine yet node join/CNI/scheduling failed; could also be taints, affinities, or PV topology.

**Evidence:** node pool instance inventory, Node conditions, bootstrap logs, CNI DaemonSet, Pod `FailedScheduling`/`FailedCreatePodSandBox`, requests/limits, taints/labels, PV nodeAffinity.

**Action:** fix bootstrap/node networking/scheduling, assess headroom, pause batches reducing availability further. Never bump HPA `minReplicas` to mask Nodes unable to run Pods.

### Scenario G: Storage Works Yet Snapshot Jobs Fail

**Facts:** Pods read/write normally, PVCs Bound and CSI mounts work; VolumeSnapshot/backup controllers fail post-upgrade.

**Hypotheses:** incompatible snapshot controller/sidecar/CRD versions, missing backend permissions, or wrong VolumeSnapshotClass.

**Evidence:** VolumeSnapshot status/conditions, CSI external-snapshotter/controller logs, backend API errors, StorageClass/VolumeSnapshotClass, backup job errors.

**Action:** do not mark storage validation complete on mounts alone; fix the snapshot pipeline, run a sandbox restore test, and confirm RPO/RTO remain intact.

## 11. Controlled Sandbox Practice Exercise

### 11.1. Preparation

Use an authorized lab cluster or namespace `upgrade-lab`, ideally with at least two representative Nodes for cross-node checks; include a test StorageClass and an active HPA. A debug Pod needs an image with `nslookup`, `curl`, and appropriate access; never assume clusters have internet access to pull arbitrary images.

The lab does not strictly require upgrading a real control plane. You can use a platform-updated node pool or a canary Deployment running on newer Nodes to rehearse **post-upgrade validation**.

### 11.2. Read-Only Baseline

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl -n upgrade-lab get pods,deployments,services,pvc,hpa -o wide
kubectl -n upgrade-lab get events --sort-by=.metadata.creationTimestamp
kubectl top nodes
kubectl -n upgrade-lab get endpointslices
```

If namespaces or workloads do not exist, never auto-create them in production; prepare the sandbox through approved workflows.

### 11.3. Verifying Networking

From an existing debug Pod `netcheck` and canary Service `web-canary`:

```bash
kubectl -n upgrade-lab exec netcheck -- \
  nslookup web-canary.upgrade-lab.svc.cluster.local

kubectl -n upgrade-lab exec netcheck -- \
  curl -fsS --max-time 5 \
  http://web-canary.upgrade-lab.svc.cluster.local/health
```

Adjust cluster domain/port/endpoint to match actual config. If two debug Pods exist on different Nodes, repeat checks from both; log Node, Pod IP, result, and latency. Next run a well-defined policy test verifying both permitted and denied paths (do not scan arbitrary endpoints).

### 11.4. Verifying Storage

For a **lab-dedicated** PVC, inspect binding mode and lifecycle:

```bash
kubectl -n upgrade-lab get pvc -o wide
kubectl -n upgrade-lab describe pvc <lab-pvc>
kubectl -n upgrade-lab describe pod <lab-pod-using-pvc>
kubectl get storageclass -o wide
kubectl get csidrivers
kubectl get volumeattachments.storage.k8s.io
```

If testing writes/reads, do so inside the mount path of a **dedicated lab Pod** using non-sensitive canary content. Test detach/reattach only after confirming driver support, access mode, and clean exit of the prior writer; never touch a live database's PVC.

### 11.5. Verifying Autoscaling

Observe HPA and metrics:

```bash
kubectl top pods -n upgrade-lab
kubectl -n upgrade-lab get hpa -o wide
kubectl -n upgrade-lab describe hpa <lab-hpa>
kubectl -n upgrade-lab get pods -o wide
```

Where bounded load testing is authorized, measure metric growth and track desired/current replicas, Pod Pending/Ready, and Node provisioning across at least a few HPA cycles. Evaluate against preset criteria rather than fixed universal numbers.

### 11.6. Verifying Pod Replacement and End-to-End Flow

With proper authorization on the lab Deployment:

```bash
# Mutating operation, ONLY in an authorized sandbox:
kubectl -n upgrade-lab rollout restart deployment/web-canary

# Observe:
kubectl -n upgrade-lab rollout status deployment/web-canary --timeout=180s
kubectl -n upgrade-lab get pods -o wide
kubectl -n upgrade-lab get endpointslices \
  -l kubernetes.io/service-name=web-canary -o yaml
```

During rollout, a test client can continuously hit the canary endpoint and record errors/timing; if the API has side effects, use idempotency keys and sandbox data. Watch old Pods `Terminating`, new Pod startup/readiness, connection resets, and post-rollout state.

### 11.7. Lab Results Report

| Item | Baseline | After Upgrade/Node Change | Conclusion |
| --- | --- | --- | --- |
| Node Ready and image/runtime | Observed values | Observed values | Pass / Fail / Insufficient data |
| DNS and Service routing | Success rate, latency | Success rate, latency | Pass / Fail / Insufficient data |
| NetworkPolicy | Expected allow/deny | Actual allow/deny | Pass / Fail / Insufficient data |
| PVC/CSI | Bind, attach, mount, I/O | Bind, attach, mount, I/O | Pass / Fail / Insufficient data |
| HPA/metrics | Conditions, replicas, metrics | Conditions, replicas, metrics | Pass / Fail / Insufficient data |
| Rollout/SLOs | Ready/available, errors, p99 | Ready/available, errors, p99 | Pass / Fail / Insufficient data |
| Stateful/backup if applicable | Recovery/quorum/snapshots | Recovery/quorum/snapshots | Pass / Fail / Insufficient data |

Never mark `Pass` without measurements. Any unexecuted test must record an owner and a follow-up verification plan.

## 12. Responding to Failed Verification and Managing Rollback

### 12.1. Isolate Before Acting

If a gate fails, first identify the failing layer and **halt subsequent changes that could widen blast radius**. Record:

```text
Cluster/context:       <cluster>
Upgrade phase:         control-plane / addon / node-pool / workload
Old version/image:     <version>
New version/image:     <version>
Affected scope:        namespace, Node pool, zones, workloads
First failed signal:   Event/metric/error + timestamp
Network result:        DNS / Service / Ingress / policy
Storage result:        PVC/PV/CSI / data safety
Autoscaling result:    APIService / HPA / node provisioner
Application result:    availability / 5xx / latency / state
Baseline comparison:   pre-upgrade value + observation interval
Hypothesis:            <supported vs unknown>
Immediate action:      stop rollout / isolate affected pool / escalate
Recovery validation:   smoke tests + SLO + data consistency
```

Including UIDs on Nodes/Pods/PVCs distinguishes pre-existing resources from newly replaced ones. Never record tokens, private keys, Secret contents, or personal data in reports.

### 12.2. Not Every Component Rolls Back the Same Way

| Recently Upgraded Scope | Common Recovery Path | Limits |
| --- | --- | --- |
| Stateless app Deployment | Roll back image/template/Helm/GitOps revision | Check DB schema/contract/API compatibility |
| CNI/CSI add-on | Per vendor matrix, compatible node image/driver/controller | Risk dropping networking/storage; downgrades not always supported |
| Node pool image/kubelet | Halt rollout, shift back to verified Nodes, replace pool with old image | Needs capacity, PDBs, drains, PV topology; do not downgrade kubelet outside skew |
| Kubernetes control plane | Per provider workflow or DR runbook | Many managed services forbid downgrades; self-managed rollbacks carry etcd/API risks |
| CRDs/operators | Storage version migration or appropriate CR/backup recovery | Helm rollback does not automatically reverse migrated data |
| Storage backend/data | Snapshots/backups and app-level recovery | Never wipe/format/force-detach before confirming writer state |
| Metrics/Autoscaling | Restore Metrics API/adapter/controller and hold capacity | HPA scaling lags; cannot solve instant spikes via HPA config alone |

On managed clusters, the provider controls the control plane and restricts downgrades; never run `kubeadm` or generic etcd restore commands without ownership and authority. On self-managed clusters, etcd restore affects all API state; **never** trigger it merely because a DNS smoke test failed.

Rolling back an add-on also requires updating the canonical config source: if a Helm release is GitOps-managed, live changes will be reconciled back to the broken version. Fix desired state at the source and check schema/data compatibility.

### 12.3. Separating Pre-Existing Faults from Upgrade-Induced Faults

Compare against baselines and test across Nodes/zones. If a PVC was Pending prior to the change with no consumer Pod under `WaitForFirstConsumer`, that is normal behavior. If DNS fails right when CNI updates on new Nodes while old Nodes still work, you have strong evidence to inspect the new CNI/kernel. Yet **temporal correlation alone** does not confirm root cause: collect Events, logs, diffs, and safe reproduction tests.

### 12.4. Evidence-Backed Go/No-Go Sign-Off

Accept an upgrade only once:

- Networking, storage, and autoscaling **passed valid verification tests**.
- Critical workloads meet owner-defined SLOs, readiness, and data integrity.
- New Nodes actually run workloads, rather than just registering Ready.
- No unclassified faults exceed severity thresholds.
- Delayed-fault monitoring and post-window handoff owners are in place.
- Versions and config changes are documented with zero drift from GitOps/IaC/provider state.

**Never force a "green" state by disabling probes, NetworkPolicies, PDBs, or deleting PVCs.** Those workarounds can pass tests while hiding damage or losing data.

## 13. Self-Check Questions

1. Why are Node `Ready=True` and passing `kubectl rollout status` insufficient to conclude a Kubernetes upgrade succeeded at the application layer?
2. A new Pod cannot resolve Service names; how would you distinguish CoreDNS, new-Node CNI, `resolv.conf`, and NetworkPolicy issues?
3. A PVC is `Bound`, yet the Pod sticks in `ContainerCreating` after a Node change. Why must you distinguish `FailedAttachVolume` from `FailedMount`?
4. With a `WaitForFirstConsumer` StorageClass, is a Pending PVC without a consuming Pod necessarily an upgrade failure?
5. `kubectl top` fails yet the app still serves. How would you check Metrics API/HPA and protect capacity?
6. HPA increases desired replicas to 10, yet 4 new Pods stay Pending. Which data sources distinguish scheduler, node provisioner, and CNI faults?
7. Why shouldn't you rely solely on `GET /health` returning 200 to conclude a database StatefulSet recovered its data intact?
8. During a Node drain, Service DNS stays stable yet clients receive `connection reset`. What network behavior explains this, and what mechanism must the application/client implement to stay resilient?
9. Why might rolling back an operator via Helm after a CRD storage version migration fail to restore original behavior?
10. A `kubectl get hpa` check passes, yet autoscaling never triggered during the verification window. What status should the report record and what follow-up is needed?
11. If only Pods on Nodes with an upgraded kernel hit CSI mount errors, which action should halt immediately and where do you gather evidence?
12. Why is verifying **denied** NetworkPolicy flows just as critical as verifying allowed flows?

**Target outcome:** after a Kubernetes upgrade, learners can compare against baselines, verify each layer **API/Node → networking → storage → metrics/autoscaling → application/SLO**, run controlled smoke tests, diagnose Pod/Node/add-on/driver failures, and know when to halt, escalate, or recover safely. Kubernetes continuously reconciles desired state, yet only **real functional and data verification across multiple failure domains** proves the cluster is ready to serve after an upgrade.
