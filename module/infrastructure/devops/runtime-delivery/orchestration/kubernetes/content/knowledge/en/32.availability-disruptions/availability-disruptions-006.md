# Impact of Node Failures, Zone Outages, and Failure Detection Time

## Objectives

In the **Availability and Disruptions** chapter, a Kubernetes application can have multiple replicas and still suffer an outage when a Node fails, network connectivity to a Node breaks, or an entire availability zone (AZ) goes offline. What matters operationally is not just "Kubernetes will recreate another Pod," but **when Kubernetes learns about the incident, what happens during the wait window, whether enough capacity remains for replacement Pods, and when users actually receive service again**.

After this lesson, you will be able to:

- Distinguish between single-Node failure, Node network partition, full zone loss, and control-plane outages.
- Describe the heartbeat path from kubelet through Node Lease, Node conditions, taints, and workload controller reconciliation.
- Explain why Node failure detection time, traffic-draining time, eviction time, and application recovery time **are different**.
- Assess fault tolerance based on replicas, topology spread, PodDisruptionBudgets, resource headroom, storage topology, and health checks.
- Perform read-only inspections to assess risk, build incident timelines, and propose safe disruption-reduction measures.

This content belongs to the Kubernetes module operating on **desired state**: controllers attempt to restore declared replica counts and configuration, yet convergence depends on Node health, the scheduler, storage, networking, and the application itself.

## 1. Failure Models: Losing a Node Is Not Like Losing a Zone

| Scenario | Affected Scope | Typical Behavior | Primary Risk |
| --- | --- | --- | --- |
| **Complete failure of one Node** | Pods running on that Node | Kubelet stops sending heartbeats, Node turns NotReady/Unknown, Pods lose readiness | Loss of replicas on that Node; replacement Pods need another Node |
| **Node still running but disconnected from control plane** | Kubelet and API server cannot communicate; workloads on the Node may still run | Lease is not renewed while local app processes keep executing | Actual state diverges from controller-observed state; risk of two concurrent instances for stateful workloads |
| **Loss of an availability zone** | Multiple Nodes, Pods, volumes, and sometimes network services within that zone | Large simultaneous replica loss; Nodes in the zone may go NotReady together | Insufficient capacity in surviving zones, zonal volumes, routing, and cross-zone dependencies |
| **Control plane / API server failure** | API access, scheduler, and controllers may be disrupted | Running Pods may keep serving, but rollouts and new Pod placement are affected | Cannot reconcile replacement Pods or observe updated state |
| **Shared dependency failure** | Pods across multiple Nodes/zones impacted simultaneously | Pods stay Running while the app becomes unready or returns errors | Multiple replicas provide no availability if a shared dependency fails |

A zone is a failure domain defined by the infrastructure provider. Within a cluster, the Node label commonly describing a zone is `topology.kubernetes.io/zone`; not every cluster applies this label or spans multiple zones. Two zones do not always mean two fully independent geographic regions; understand your provider's architecture.

**Replica limits:** three Pods placed on the same Node or in the same zone provide no protection against that Node or zone failing. Replicas only deliver fault tolerance when instances are spread across independent failure domains with enough capacity to carry remaining load.

## 2. Detection and Response Sequence When a Node Fails

```mermaid
flowchart TD
    F["Node fails or loses connectivity"] --> H["Kubelet stops sending reliable<br/>Lease / Node heartbeats"]
    H --> NC["Node controller detects<br/>unresponsive Node"]
    NC --> CO["Node Ready may become Unknown<br/>and related taints are applied"]
    CO --> EP["Pod/EndpointSlice status updates<br/>unready backends are typically dropped from routing"]
    CO --> EV["NoExecute taint / toleration period<br/>governs handling of affected Pods"]
    EV --> RC["Workload controller<br/>recreates Pods once old objects are handled"]
    RC --> SC["Scheduler finds Node meeting<br/>capacity / topology / volume constraints"]
    SC --> ST["Image pull, volume mount,<br/>init, and startup"]
    ST --> RD["Readiness passes, endpoints update"]
    RD --> OK["Clients served again<br/>once traffic paths converge"]
```

This is a **conceptual sequence**, not a guarantee that all steps run strictly sequentially or only once. Some actions run concurrently, and exact timing depends on Kubernetes configuration, taints/tolerations, controllers, cloud integration, health checks, and reconnection behavior.

### 2.1. Heartbeats Include Node Status and Node Leases

Kubelet can send Node status updates and renew a `Lease` object named after the Node in the `kube-node-lease` namespace. Leases are typically renewed frequently so the control plane can track Node liveness.

```bash
kubectl get nodes -o wide
kubectl describe node <node-name>

# Read renewTime if permitted to view Leases
kubectl get lease <node-name> -n kube-node-lease \
  -o jsonpath='{.spec.renewTime}{"\n"}'

kubectl get node <node-name> \
  -o jsonpath='{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.reason}{"\t"}{.lastTransitionTime}{"\n"}{end}'
```

When a Node fails to report reliable status beyond the monitoring grace period, the Node controller may mark `Ready=Unknown`. If kubelet still sends heartbeats but detects that the runtime or networking is unready, `Ready=False` may be reported instead.

**Do not infer lost heartbeats solely from `lastHeartbeatTime` in Node status**: Leases may be renewed on a different cadence. Cross-check `renewTime`, Node conditions, Events, current time, and system clocks.

### 2.2. Taints, Tolerations, and Pod Eviction Timing

When a Node is `NotReady` or `Unreachable`, the control plane can apply taints:

- `node.kubernetes.io/not-ready`
- `node.kubernetes.io/unreachable`

Taints can carry `NoSchedule` and `NoExecute` effects depending on state and cluster mechanisms. `NoSchedule` blocks placing new Pods; `NoExecute` also acts on running Pods lacking matching tolerations.

In standard Kubernetes configurations, admission may add default `NoExecute` tolerations for `not-ready` and `unreachable` with a duration around **300 seconds** when a Pod does not specify them. This is a common default, **not a universal guarantee** across every cluster, and does not mean the Node is marked failed after 300 seconds. Pods with custom tolerations or specific controllers behave differently; DaemonSets typically carry special tolerations for Node conditions.

```bash
# View taints on a Node
kubectl get node <node-name> \
  -o jsonpath='{range .spec.taints[*]}{.key}{":"}{.effect}{"\t"}{.value}{"\n"}{end}'

# View actual tolerations on a Pod
kubectl get pod <pod-name> -n <namespace> \
  -o jsonpath='{range .spec.tolerations[*]}{.key}{"\t"}{.operator}{"\t"}{.effect}{"\t"}{.tolerationSeconds}{"\n"}{end}'
```

**Separate two milestones:** a Node is **detected as failed** when the heartbeat grace period expires; a Pod is **acted on for `NoExecute` taint** after the corresponding toleration duration. Combining both windows into a single figure like "Kubernetes self-heals in X seconds" is inaccurate.

Across distributions, taint-based eviction can be driven by specific controllers or control-plane flags; when Pods are deleted, marked Terminating, and replaced by controllers also depends on API state and other constraints.

### 2.3. What Happens to Pods and Services?

When a Node fails:

1. Pods on the Node may stop reporting `Ready`; status updates lag due to Node controller and kubelet intervals.
2. Associated EndpointSlices can update `ready=false`. Services normally stop selecting unready backends, though actual convergence in dataplanes, proxies, and load balancers varies.
3. Old Pods may still appear `Running` or `Terminating` in the API for some time while the Node is unresponsive. `Running` in an API object does not prove the process is alive.
4. Once old Pods are appropriately cleared, controllers can create replacement Pods. The scheduler places them only if other Nodes have capacity and satisfy topology, security, and volume constraints.
5. Replacement Pods must finish image pulls, mounts, init/startup, and readiness before serving traffic.

**Warning for stateful workloads:** if a Node is network-partitioned while old processes keep running, force-deleting Pods can cause the controller to start a duplicate instance before the old one stops. For single-writer volumes, follow verified shutdown/fencing and safe detach/attach procedures. Never use `--force --grace-period=0` as a default recovery step.

## 3. "Detection Time" Differs from "Recovery Time"

A system has multiple independent clocks:

| Symbol | Milestone | Observation Source |
| --- | --- | --- |
| `t0` | Actual Node/zone incident begins | Infrastructure monitoring, heartbeat/metrics, incident timeline |
| `t_detect` | Control plane recognizes the Node is no longer available | Node `Ready` transition, Node Events |
| `t_traffic` | Traffic stops reaching the failed endpoint or shifts away | EndpointSlice, Service/LB health checks, client metrics |
| `t_reconcile` | Old Pod is handled and controller/scheduler can replace it | Pod deletion/toleration, ReplicaSet/StatefulSet, Events |
| `t_ready` | Replacement Pod turns Ready and new endpoint is active | Pod conditions, EndpointSlice, rollout status |
| `t_user` | Users actually receive responses meeting SLO again | Synthetic checks, error rates, latency, external LB |

From these milestones:

- **Detection latency** = `t_detect - t0`.
- **Traffic failover latency** can be estimated via `t_traffic - t0`; this milestone does not necessarily wait for eviction to complete.
- **Replacement readiness latency** = `t_ready - t0`.
- **User-visible recovery time** = `t_user - t0`; this is the metric closest to actual user impact.

Do not equate these figures, because surviving replicas may keep serving **before replacement Pods become Ready**. Conversely, if every new Pod turns Ready while networking or the database remains broken, users have not recovered.

### 3.1. Factors Creating Latency

```mermaid
flowchart LR
    A["Node/zone failure"] --> B["Heartbeat grace period<br/>and Node controller"]
    B --> C["Taints/tolerations<br/>and Pod handling"]
    C --> D["Scheduler + capacity<br/>and volumes"]
    D --> E["Image pull + init/startup<br/>+ readiness"]
    E --> F["EndpointSlice + dataplane<br/>+ client/LB health checks"]
    F --> G["User-observed recovery"]
```

A **rough time budget** sums steps along the critical dependency path: detection + Pod eviction wait + scheduling + startup/readiness + routing updates. This is only a coarse estimate: some steps run in parallel, some block, some retry, and external network paths evolve independently of Pod creation.

Parameters to verify against your **actual cluster version and configuration** include Lease/kubelet update intervals, Node monitor grace periods, Pod tolerations, probe periods/thresholds, `minReadySeconds`, `progressDeadlineSeconds`, load balancer health checks, and volume attach times. Never assume every cluster uses one immutable set of defaults.

### 3.2. Illustrative Timeline Example

Suppose a Node loses contact at **10:00:00 UTC**. These are **synthetic numbers for calculation**, not fixed Kubernetes defaults:

| Time | Observation |
| --- | --- |
| 10:00:00 | Node becomes unreachable |
| 10:00:45 | Node controller transitions `Ready=Unknown` |
| 10:01:05 | Failed endpoint stops receiving most new traffic |
| 10:05:45 | Taint toleration expires and old Pod is handled |
| 10:06:10 | New Pod is scheduled onto a healthy Node |
| 10:07:00 | Image, volume, and startup finish; new Pod `Ready=True` |
| 10:07:20 | Client access path is fully restored |

In this example, detection latency ≈ **45 seconds**, whereas user-visible recovery ≈ **7 minutes 20 seconds** if users depend on replacement Pods. If surviving replicas had enough capacity and routing dropped the failed Pod at 10:01:05, most users could be served much sooner. If no eligible Node/zone exists for scheduling, recovery can stall indefinitely until capacity or dependencies are restored.

### 3.3. RTO, RPO, SLO, and Verification Targets

- **RTO** (Recovery Time Objective): maximum acceptable service downtime.
- **RPO** (Recovery Point Objective): maximum acceptable data loss measured in time; especially critical for databases and stateful systems.
- **SLO**: quantitative target for availability, latency, or error rate over an evaluation window.

Speeding up Pod creation does not improve RPO; adding Pods does not protect data if storage/replication remains concentrated in the failed zone. To measure RTO reliably, observe **from the client side** and define minimum acceptable service quality rather than concluding recovery at `Node Ready=True`.

## 4. When an Entire Availability Zone Disappears

Losing a zone is a correlated failure-domain outage, more complex than losing a single Node.

```mermaid
flowchart TB
    F["Zone A disrupted"] --> N["Nodes A1, A2 ... unavailable"]
    N --> P["Pods/endpoints in A affected"]
    N --> V["Zonal volumes in A<br/>may not attach in B/C"]
    P --> S["Replicas in zones B/C<br/>continue serving if capacity suffices"]
    P --> R["Controller creates new Pods<br/>when conditions allow"]
    R --> Q{"Do B/C have capacity,<br/>scheduling rules,<br/>and compatible storage?"}
    Q -- "Yes" --> K["New Pods Ready,<br/>Service routing converges"]
    Q -- "No" --> W["Pending / ContainerCreating<br/>must fix constraints or add infrastructure"]
```

### 4.1. Replica Distribution Must Reflect Real Zones

Inspect Node zone labels:

```bash
kubectl get nodes -L topology.kubernetes.io/zone

# Check where workload Pods are placed
kubectl get pods -n shop -l app=checkout -o wide
```

Cross-reference the NODE column with each Node's zone. A three-replica Deployment with all Pods in zone A can still lose total capacity if zone A fails.

Pod anti-affinity or **topology spread constraints** help distribute replicas. Illustrative Deployment example:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: web
      containers:
        - name: web
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            failureThreshold: 3
```

With **three eligible zones** and adequate capacity, three replicas can spread evenly. However:

- `maxSkew: 1` bounds Pod count skew across eligible domains evaluated by the scheduler; it **does not guarantee each zone always holds exactly one Pod** under all conditions.
- `DoNotSchedule` can keep Pods `Pending` when constraints cannot be satisfied, especially during Node/zone shortages.
- When a zone disappears, the scheduler may place new Pods in remaining zones if policies allow; the app can restore replica count, though cross-zone spread decreases.
- `minDomains` (if specified and supported) alters skew calculations when eligible domains drop; weigh "preserving spread" against "restoring replica count."
- Autoscalers, Node affinity, taints, and Pod resource requests can all alter actual placement from expectations.

Always check **usable zone count**, not just manifest labels. With two zones, an app meant to survive losing either zone needs enough replicas and capacity in the surviving zone to maintain minimum service; spreading alone creates no extra capacity.

### 4.2. Spare Capacity in Surviving Zones

Suppose traffic requires at least **6 capacity units** and a cluster spans two zones, each currently serving **3 units**. If one zone fails, the survivor holds only 3 units. Even if the controller creates new Pods, the scheduler needs Nodes, IPs, CPU/RAM, volumes, and quotas to run them. Even with an autoscaler, provisioning VMs, joining the cluster, and pulling images still takes time.

A pre-incident assessment must answer:

1. If the largest zone fails, how many **Ready replicas and actual capacity** remain?
2. Can surviving resources absorb **sudden traffic shifts** before scaling out?
3. Can the node autoscaler provision machines in other zones, and how long does it take?
4. Do requests/limits, topology constraints, taints, IPAM, ResourceQuotas, or PodDisruptionBudgets block replacements?
5. Do shared dependencies (database, DNS, registry, gateway, storage, identity) exist only in the lost zone?

**Fault tolerance must be measured by load-handling capacity**, not just displayed replica counts.

### 4.3. Storage and Stateful Components

Many PersistentVolumes carry topology constraints; cloud block volumes in particular are commonly bound to one zone. Replacement Pods scheduled to another zone may fail to mount volumes from the failed zone.

```bash
kubectl get pvc -n shop
kubectl describe pvc <pvc-name> -n shop

kubectl get pv <pv-name> -o yaml
kubectl get storageclasses
```

Inspect `PV.spec.nodeAffinity`, StorageClass `volumeBindingMode`, and Events such as `FailedMount`, `FailedAttachVolume`, or scheduling errors. `WaitForFirstConsumer` helps align topology **when provisioning a new volume**, but it does not turn an existing zonal volume into multi-zone storage.

For StatefulSets, Pod identities and ordinal-bound PVCs make replacement different from stateless Deployments. Evaluate application- or database-level replication/quorum, volume snapshots/restores, and fencing before switching writers.

### 4.4. Control Plane, Networking, and Load Balancing

Multi-zone worker design does not guarantee that the control plane, DNS, Ingress/Gateway, load balancers, service mesh, or egress paths are also multi-zone. Some managed offerings provide HA control planes, yet SLAs, settings, and limits still require verification. If the API server or scheduler becomes unavailable, surviving Pods can keep running while Pod replacement stalls.

Inspect external dependencies—especially load balancer health-check paths and database placement; losing one zone can disrupt traffic through more paths than just the Pods inside that zone.

## 5. Where Does PodDisruptionBudget (PDB) Help?

A PDB limits how many Pods can be **voluntarily** disrupted via the Eviction API during operations like `kubectl drain`, depending on workload state and enforcement rules. A PDB protects availability during planned maintenance, but it **cannot stop physical Node/zone failures** and does not add capacity.

Example for a three-replica application:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: web-pdb
  namespace: shop
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: web
```

```bash
kubectl get pdb -n shop
kubectl describe pdb web-pdb -n shop
```

If all three Pods are healthy and match the selector, the PDB can permit one voluntary eviction at a time depending on Disruption Controller state. However, if a sudden zone outage wipes out two Pods, the PDB cannot prevent that loss; `disruptionsAllowed=0` may also block planned maintenance while the service is degraded.

**PDBs do not cover every Pod deletion mode**, nor can they prevent Pod loss from OOM, machine crashes, or network partitions. Never treat PDB as the sole solution for High Availability. Combine topology spread, capacity headroom, health checks, rollout strategies, dependency controls, and real observability.

## 6. Readiness, EndpointSlice, and Time to Drop Failed Backends

A replica helps only when the application is ready to serve. For selector-based Services, EndpointSlices track the addresses and conditions of selected Pods.

```bash
kubectl get svc -n shop
kubectl get endpointslices -n shop \
  -l kubernetes.io/service-name=web -o yaml

kubectl get pods -n shop -l app=web -o wide
kubectl describe pod <pod-name> -n shop
```

Inspect `endpoints[].conditions.ready`, `serving`, and `terminating` (where present). When a Node fails, backends may be marked unready after a monitoring interval; that is part of shedding traffic from the failed Node.

Distinguish between:

| Milestone | Decision Maker | Key Reminder |
| --- | --- | --- |
| Pod readiness changes | Kubelet/Node controller and status mechanisms | May lag behind the real fault |
| EndpointSlice updates | EndpointSlice controller | Data source that dataplanes can route from |
| Service/dataplane updates | kube-proxy, eBPF dataplane, or network subsystem | Has convergence latency depending on cluster |
| External LB stops sending | Health checks, target groups, integration controllers | May lag or operate independently of Pod Ready status |
| Client stops seeing errors | Retries, connection reuse, DNS, timeouts, session behavior | The true measure of user impact |

Existing connections, sticky clients, or clients lacking proper retries may still fail even after failed backends leave the endpoint set for new connections. Conversely, client sessions served by surviving Nodes may experience no disruption while controllers create replacements.

Never treat `Pod Ready=True` as a guarantee that requests succeed: inspect the application, capacity, Services, gateways, databases, and full traffic path.

## 7. Availability Levers and Trade-Offs

| Measure | Benefit | Trade-Off / Caveat |
| --- | --- | --- |
| Multiple replicas across Nodes/zones | Reduces outage impact when a failure domain breaks | Higher resource cost; actual placement must be verified |
| Topology spread / anti-affinity | Prevents packing replicas into one failure domain | Overly strict constraints can leave Pods Pending |
| Spare CPU/RAM/IP/node capacity | Lets scheduler place replacement Pods quickly | Cost; headroom must reflect real load and surviving zones |
| Pre-pulled images / fast startup / tuned readiness | Shortens replacement Pod startup time | Overly sensitive probes cause flapping |
| Cluster autoscaler or node provisioning | Adds capacity in surviving zones | Provisioning is not instant; subject to quotas/instance availability |
| PDB and rollout strategies | Limits voluntary disruptions | Does not protect against involuntary Node/zone loss |
| Multi-zone storage/DB replication | Reduces data loss and single-zone lock-in | Requires consistency, quorum, fencing, and higher cost |
| External LB health checks + bounded retries | Reduces client errors when endpoints die | Unbounded retries can overload surviving replicas |
| Lease/Node/Pod monitoring + synthetic tests | Captures both infrastructure state and user experience | Overly sensitive alerts cause noise on brief blips |

### Should detection and eviction timers be lowered aggressively?

Shortening grace periods or tolerations can sometimes speed up creating replacement Pods. However, a brief network hiccup can mark a healthy Node as failed and trigger unnecessary Pod migrations. For stateful workloads, replacing Pods too fast before confirming the old Node stopped increases dual-writer risks.

Before tuning global flags or application `tolerationSeconds`, evaluate specific failure modes, quorum/storage impact, startup overhead, and network stability. The "fastest" setting is not always the safest.

## 8. Real-World Disruption Investigation Workflow

### Step 1 — Determine Infrastructure vs. Application Incident

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl get pods -A -o wide
```

If the API server is unresponsive, switch to approved infrastructure/control-plane monitoring tools; `kubectl` failing does not prove all Pods stopped serving.

### Step 2 — Identify the Failure Domain and Timeline

```bash
kubectl get nodes -L topology.kubernetes.io/zone
kubectl describe node <node-name>

kubectl get lease <node-name> -n kube-node-lease \
  -o jsonpath='{.spec.renewTime}{"\n"}'
```

Record affected Nodes and their zones, `Ready`/`lastTransitionTime`, `Lease.renewTime`, and infrastructure alert timestamps. If multiple Nodes in the same zone fail simultaneously, prioritize investigating a zonal outage or shared dependency.

### Step 3 — Identify Affected Workloads and Replicas

```bash
kubectl get pods -A \
  --field-selector spec.nodeName=<node-name> -o wide

kubectl get deployment -n shop
kubectl describe deployment web -n shop

kubectl get pods -n shop -l app=web -o wide
```

Compare `spec.replicas`, `readyReplicas`, `availableReplicas`, and ReplicaSets. Do not assume every Pod on a failed Node is replaced instantly: Pod state, taints/tolerations, and controller reconciliation govern replacement timing.

### Step 4 — Check Scheduling and Storage for New Pods

```bash
kubectl get events -n shop \
  --sort-by=.metadata.creationTimestamp

kubectl describe pod <replacement-pod> -n shop

kubectl get pvc -n shop
```

Events such as `FailedScheduling`, `FailedAttachVolume`, `FailedMount`, `FailedCreatePodSandBox`, or `ImagePullBackOff` pinpoint bottlenecks after controllers seek replacements. Verify that surviving Nodes/zones can attach volumes and supply networking, CPU, and RAM.

### Step 5 — Observe Traffic Paths and User Recovery

```bash
kubectl get service web -n shop -o yaml

kubectl get endpointslices -n shop \
  -l kubernetes.io/service-name=web -o yaml

kubectl rollout status deployment/web -n shop --timeout=90s
```

Compare when EndpointSlice drops failed backends, when replacement Pods turn Ready, and when synthetic checks or client error metrics recover. If new Pods are Ready while users remain impacted, inspect gateways, external LBs, DNS, NetworkPolicies, and dependencies.

### Step 6 — Choose Safe Recovery Actions

- **Single Node temporarily unreachable:** verify VM/kubelet/network health and whether the old Node is still running before intervening on Pods.
- **Insufficient capacity in surviving zones:** prioritize expanding Node groups, fixing quotas/IPs/taints, or adjusting topology per approved plans.
- **Volume cannot attach:** inspect PV/StorageClass constraints, attachment state, and DR data procedures. Never delete PVCs/PVs to "clear errors" without verifying data safety.
- **Application cannot handle concentrated load:** shed load, tune autoscaling/requests, or apply controlled traffic shaping/retries; do not just bump replica counts on paper.
- **Single-writer stateful workloads:** confirm fencing, volume ownership, and consistency before activating another writer.

When making production changes, document hypotheses, expected impact, and verification steps; prefer updating declarative source manifests/cluster config that reconciles cleanly.

## 9. Non-Disruptive Practice: Assessing Zone-Loss Resilience

This lab uses **read-only** commands on a cluster you are authorized to inspect. Do not shut down Nodes, cordon/drain, delete Pods, or inject network partitions.

### 9.1. Gather Baseline Data

Assuming namespace `shop`, Deployment `web`, and Service `web`:

```bash
# Zone count and Node distribution
kubectl get nodes -L topology.kubernetes.io/zone

# Replica placement across Nodes
kubectl get deployment web -n shop
kubectl get pods -n shop -l app=web -o wide

# Spread / affinity / tolerations / probes config
kubectl get deployment web -n shop -o yaml

# PDBs and serving endpoints
kubectl get pdb -n shop
kubectl get endpointslices -n shop \
  -l kubernetes.io/service-name=web -o yaml

# Capacity / requests on relevant Nodes
kubectl describe node <node-name>
```

If you lack RBAC permissions to read Nodes, Leases, or EndpointSlices, document those RBAC limits. If the cluster has a single zone or empty zone labels, state protection scope strictly from what the data proves—do not assume multi-zone HA.

### 9.2. Build a Hypothetical Impact Matrix

Fill in actual observed values below, then pick the **zone hosting the most Pods** as the simulated outage scenario:

| Zone | Nodes | Ready `web` Replicas | Remaining Headroom Capacity | Critical PV / Dependencies |
| --- | ---: | ---: | --- | --- |
| zone-a | 2 | 2 | Measure | e.g., DB primary |
| zone-b | 2 | 2 | Measure | e.g., DB replica |
| zone-c | 2 | 2 | Measure | e.g., stateless |
| **If zone-a fails** | 4 surviving Nodes | 4 initial replicas | Enough for full load? | Does DB retain quorum? |

Numbers in this table are **hypothetical**, not real cluster observations. In this example, six replicas split evenly across three zones leave four replicas after one zone fails. If each replica carries equal load, four replicas must serve what six previously handled—an average per-replica load increase of roughly **50%** if total traffic stays constant. This is a linear estimate purely to prompt capacity checks; real performance depends on many factors.

### 9.3. Draft Timeline and Pass Criteria

You do not need to break a Node to complete this exercise; build an assessment from real parameters or historical incident data:

1. Record heartbeat monitoring, toleration, startup/readiness, and LB health-check settings if accessible.
2. Estimate minimum expected time to detect a failed Node/zone and wait time before eviction triggers Pod replacement.
3. Evaluate whether surviving Pods meet SLO/RTO while waiting for scale-out if a zone disappears.
4. Check whether constraints would leave replacement Pods `Pending` or prevent volumes from attaching in surviving zones.
5. Define user-facing **PASS** criteria: request success rate, latency, data/quorum safety, minimum post-failure capacity, and recovery time under target RTO.

If your organization has an approved chaos engineering environment, this read-only audit can extend into controlled Node/zone fault testing with stop criteria and rollback plans. This lesson requires no disruptive actions.

## 10. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Once a Node turns NotReady, new Pods appear immediately" | Node detection, taint/toleration windows, Pod cleanup, and controller reconciliation still apply |
| "`Ready=Unknown` proves the machine powered off" | Could be a network partition or kubelet/API connectivity loss while Node processes keep running |
| "300-second toleration is how long Kubernetes takes to detect a dead Node" | Toleration governs how long Pods tolerate the taint, distinct from Node heartbeat detection |
| "Three replicas means surviving one zone outage" | Must inspect actual replica placement, surviving capacity, and dependencies |
| "PDB protects against Node/zone failures" | PDB throttles voluntary evictions via the Eviction API, not infrastructure failures |
| "Adding `topologySpreadConstraints` always keeps Pods running" | Hard constraints can block scheduling if zones or capacity fall short |
| "Pods in another zone can always mount old PVCs" | PersistentVolumes may be pinned to a zone; proper storage/replication architecture is required |
| "Once EndpointSlice updates, clients immediately see zero errors" | Dataplanes, LBs, persistent connections, timeouts, and dependencies still affect clients |
| "Node `Ready=True` means the service has recovered" | Must verify replicas, endpoints, traffic, latency/error rates, and data integrity |
| "Lowering every timeout to minimum maximizes HA" | Overly aggressive timers cause unnecessary evictions/migrations and endanger stateful workloads |

## 11. Quick Reference

| Operational Question | Tool / Object |
| --- | --- |
| Which Node failed, and in which zone? | `kubectl get nodes -L topology.kubernetes.io/zone` |
| Is the Node still sending heartbeats? | `kubectl get lease <node> -n kube-node-lease` and Node conditions |
| Which Pods were on the failed Node? | `kubectl get pods -A --field-selector spec.nodeName=<node>` |
| Why aren't Pods replaced yet or why are they Pending? | Taints/tolerations, workload controller, `kubectl describe pod`, Events |
| Can surviving zones carry the load? | Ready replicas per zone, requests/allocatable, application metrics |
| Can volumes run in another zone? | PVC/PV, `nodeAffinity`, StorageClass, CSI/DB replication |
| Have failed backends left traffic routes? | EndpointSlice, LB health checks, client metrics |
| How is recovery time measured? | Incident start, Node detection, Pod Ready, synthetic checks, and SLO/RTO |

Operational principle: **read the full timeline from infrastructure failure to user impact**, check actual distribution and surviving zone capacity, and tune scheduling, capacity, and data policies to match acceptable risk. High availability is a property of the **entire serving path**, not merely the Deployment's replica count.

### Kubernetes References

- [Nodes — Node status, heartbeats, and Node management](https://kubernetes.io/docs/concepts/architecture/nodes/)
- [Taints and Tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/)
- [Pod Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)
- [Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/)
- [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)
- [Storage Classes — Volume Binding Mode](https://kubernetes.io/docs/concepts/storage/storage-classes/#volume-binding-mode)
- [Safely Drain a Node](https://kubernetes.io/docs/tasks/administer-cluster/safely-drain-node/)
