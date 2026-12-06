# Distinguishing a Multi-AZ Cluster from a Multi-Cluster Deployment

An application running six Pods across three Availability Zones (AZs) can keep serving when one zone fails. However, if the **entire cluster control plane** or the whole **region** runs into trouble, spreading Pods across zones may not let the system continue deploying, orchestrating, and recovering. Conversely, running an application across two clusters does not automatically achieve regional failover: both clusters could still share one database, one DNS setup, the same misconfiguration, or even the same infrastructure zone.

In the **Availability and Disruptions** chapter of the Kubernetes module, we clearly distinguish two models:

- **One cluster spanning multiple availability zones (multi-AZ cluster):** a single Kubernetes management domain with Nodes and workloads spread across AZs; its control plane and storage must be designed accordingly.
- **One application deployed across multiple clusters (multi-cluster deployment):** two or more independent Kubernetes management domains—potentially in the same region, different AZs, or different regions—requiring dedicated mechanisms for deployment, routing, and cross-cluster data management.

The goal is not picking whichever model sounds "more advanced," but identifying **which failures must be tolerated, acceptable disruption levels, RTO/RPO targets, dependencies, and operational cost**. Examples connect to Pods, Deployments, Services, scheduling, storage, RBAC, autoscaling, and how Kubernetes maintains desired state.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **AZs, regions, Node pools, clusters, control planes, and workloads** by failure scope.
2. Explain the fault tolerance of a multi-zone cluster, including limits of the control plane, etcd, storage, and Node capacity.
3. Describe **active-passive** and **active-active** multi-cluster patterns alongside traffic steering, data, and failover requirements.
4. Select appropriate `topologySpreadConstraints`, anti-affinity, PodDisruptionBudgets, and storage settings for multi-AZ workloads.
5. Read symptoms accurately when a zone, cluster, region, or shared service fails without equating replica count to serving capability.
6. Draft a verifiable cross-zone/cluster failover drill runbook stating RTO, RPO, constraints, and rollback paths.

## 2. First: AZ, Region, and Cluster Are Three Distinct Concepts

| Concept | Scope | Key Understanding |
|---|---|---|
| **Node** | Virtual or physical machine running kubelet, Pods, and container runtime | Node failure can wipe out Pods running on that Node |
| **Availability Zone (AZ)** | Relatively independent infrastructure fault domain within a region, typically with separate power/network/facilities | AZs reduce local infrastructure risks yet still share region-level dependencies |
| **Region** | Geographic area of cloud infrastructure | A region-level incident can impact multiple AZs simultaneously |
| **Kubernetes cluster** | Management domain with its own API Server, orchestration, policies, objects, and lifecycle | A cluster can span multiple AZs without becoming multiple clusters |
| **Control plane** | API Server, scheduler, controller manager, and underlying state store | Governs ability to accept changes and reconcile desired state |
| **Workload** | Deployment, StatefulSet, DaemonSet, Job, Service, and application objects | Multiple replicas do not guarantee proper failure-domain spread or data access |

A standard Kubernetes cluster has **one unified API domain and set of managed resources**. Nodes may carry different `topology.kubernetes.io/zone` labels, yet all Pods remain governed by the same controllers, scheduler, and cluster resource namespaces.

Zone labels are signals for the scheduler to evaluate constraints. **Simply attaching zone labels or creating Nodes across AZs does not prove a cluster tolerates AZ loss.** Verify that the control plane is highly available, Node pools have spare capacity, applications are genuinely distributed, load balancers reach surviving AZs, and data remains accessible in surviving zones.

In **managed Kubernetes**, control plane and etcd architecture depend on the provider and cluster tier; you cannot infer control-plane HA merely from worker Node zones. In **self-managed Kubernetes**, operations teams must design control-plane/etcd member counts, placement, quorum, certificates, and networking themselves. For example, a three-voting-member etcd cluster spread across three zones typically survives losing one member/zone if the remaining two still communicate; putting three worker zones over a single-node etcd offers no equivalent guarantee.

## 3. Two Architectures Viewed from the Control Plane and Failure Boundaries

### 3.1. One Cluster Spanning Three AZs

```mermaid
flowchart TB
    Client["Users / traffic"] --> LB["Regional Load Balancer / Ingress"]
    subgraph Region["Region R1"]
      CP["ONE Kubernetes cluster<br/>One API / control-plane domain"]
      subgraph Z1["AZ-a"]
        A["Node pool a<br/>Pods web-1 / web-2"]
      end
      subgraph Z2["AZ-b"]
        B["Node pool b<br/>Pods web-3 / web-4"]
      end
      subgraph Z3["AZ-c"]
        C["Node pool c<br/>Pods web-5 / web-6"]
      end
      CP --- A
      CP --- B
      CP --- C
      LB --> A
      LB --> B
      LB --> C
    end
```

Pods can reside across three zones, yet **Deployments, HPA, Services, RBAC, and Kubernetes objects still belong to the same cluster**. Cluster-internal Services/Ingress connect to ready endpoints; internet routing depends on configured ingress/load balancers. If AZ-a goes down, replicas in AZ-b and AZ-c can keep receiving traffic provided networking, application health, data, and capacity hold up.

### 3.2. Application Deployed Across Two Clusters

```mermaid
flowchart TB
    User["Users / clients"] --> Router["Global traffic manager<br/>DNS / LB / gateway + health checks"]
    Router -->|"Route A"| InA["Ingress / LB of cluster A"]
    Router -->|"Route B"| InB["Ingress / LB of cluster B"]
    subgraph R1["Region R1"]
      subgraph CA["Cluster A: dedicated API + controllers + scheduler"]
        InA --> PodsA["Dedicated Deployment web, Service,<br/>Pods, and Nodes"]
      end
      DataA["Database / data service A"]
      PodsA --> DataA
    end
    subgraph R2["Region R2"]
      subgraph CB["Cluster B: dedicated API + controllers + scheduler"]
        InB --> PodsB["Dedicated Deployment web, Service,<br/>Pods, and Nodes"]
      end
      DataB["Database / data service B"]
      PodsB --> DataB
    end
    DataA <-->|"Designed replication"| DataB
```

Each cluster has its own API endpoint, controllers, RBAC policies, Services, HPA, and upgrade lifecycle. **A Kubernetes Service normally provides cluster-scoped routing only**; it does not automatically merge two identically named Services in two clusters into one global endpoint. You need external traffic management, discovery, health checks, and data policies—or a dedicated multi-cluster solution.

The diagram uses two **regions** to illustrate resilience against full-region outages. Multi-cluster can also be deployed **within the same region** to isolate configuration mistakes, upgrades, or control planes, though you must not claim regional-outage survival in that setup.

## 4. Design Comparison Table

| Criterion | **Single Multi-AZ Cluster** | **Multi-Cluster** |
|---|---|---|
| Kubernetes API domain | One management domain and controller/scheduler set | Separate API and controllers per cluster |
| Primary failure domains | Spreads Nodes/workloads across zones | Adds cluster-level isolation; can isolate entire regions |
| Single Node/AZ fault tolerance | Achievable with proper placement, capacity, and storage | Depends on how each cluster handles AZs and traffic |
| Cluster control-plane failure tolerance | Existing Pods may keep serving, yet orchestration/rollouts stall | Surviving cluster can independently handle workloads/traffic |
| Full-region fault tolerance | Usually unachievable if the cluster lives solely in that region | Achievable when clusters span regions with ready traffic and data |
| Traffic distribution | In-cluster Services/Ingress/LBs | Requires cross-cluster routing, failover, and health checks |
| Data storage | Still requires zone-aware volumes, replication, and topology | Requires cross-cluster/region replication, consistency, backups, and failover |
| Deployment/config | Single set of resources and orchestration policies | Must sync multiple resource sets cleanly; drift risk |
| Scaling and upgrades | Simpler orchestration; single cluster upgrade cycle | Rolling cluster upgrades possible, but cross-cluster compatibility needed |
| Incident observability | View by zone, Node, Pod, Service | View by cluster + region + zone + user experience |
| Cost / complexity | Typically lower than multi-cluster, though cross-AZ fees apply | Extra control planes, spare capacity, traffic layer, data sync, on-call |
| Security boundary | Single RBAC/admission/control-plane domain | Per-cluster policies and identities; shared security dependencies may still exist |

Not every trade-off is binary. For instance, a regional managed cluster can provide multi-zone control-plane HA, while a multi-cluster deployment might share a single data store or identity provider—creating a common point of failure. Classify architectures by **verified actual boundaries**, not product marketing names.

## 5. Analysis Across Disruption Scenarios

| Incident | Single-Region Multi-AZ Cluster | Two Clusters in Two Regions |
|---|---|---|
| **One Pod crashes** | Deployment recreates Pod; readiness drops broken Pod from endpoints | Same mechanism independently inside each cluster |
| **One Node fails** | Replicas on other Nodes continue; scheduler/autoscaler recover if Nodes exist | Each cluster recovers independently; global traffic shifts if capacity exists |
| **One AZ goes down** | Replicas in surviving zones keep serving if capacity, routing, storage, and control plane hold | Clusters in other AZs/regions serve if traffic manager and data are ready |
| **One cluster's API/control plane goes down** | Running Pods/Services may survive for a while, but rollouts, scaling, and reconciliation stall | Other cluster keeps an independent API; shift traffic or manage there absent shared dependencies |
| **One region goes down** | Single-region cluster generally cannot survive | Cluster in another region is a failover candidate **if** data/dependencies/traffic are independent |
| **Bad config deployed everywhere at once** | Can impact the entire cluster | Both clusters can break if pushed simultaneously; requires progressive delivery |
| **Shared database fails** | Multi-AZ compute alone does not fix it | Two clusters also fail if sharing one non-HA/DR database |
| **Shared DNS/identity/registry misconfigured** | Can break access or block recovery | Can disrupt multiple clusters simultaneously despite independent control planes |

**Control-plane unavailability does not immediately halt all business requests.** Existing Pods, kube-proxy, CNI, and load-balancer paths can keep forwarding traffic for some time. However, creating new Pods, updating EndpointSlices, controller reconciliation, and HPA will stall. Traffic survival depends on Node, network, and component states; never treat it as an HA substitute.

## 6. Designing a Multi-AZ Cluster for Stateless Workloads

### 6.1. Node Layout and Headroom Capacity

Before editing manifests, verify:

- Nodes genuinely span **multiple AZs** with accurate topology labels.
- Node pools/groups in each zone can scale and retain quota/headroom; do not assume the autoscaler can always add Nodes during an outage.
- Surviving zones have enough CPU, memory, networking, and quotas for **minimum customer-serving replicas**.
- Ingress/load balancers have backends/endpoints in surviving zones.
- Registries, image pulls, secrets/configs, DNS, and critical dependencies remain reachable after one zone fails.

Read-only inspection commands:

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get nodes -L topology.kubernetes.io/zone
kubectl get nodes --show-labels
kubectl get pods -A -o wide
```

`kubectl get pods -A` can put heavy load on large clusters; during control-plane overload, scope queries by namespace and labels. Viewing Nodes or cluster-wide resources also requires appropriate RBAC permissions.

### 6.2. Spreading Replicas with Topology Spread Constraints

**Illustrative** Deployment running six web replicas across zone-labeled Nodes. It assumes at least three eligible AZs, sufficient capacity per zone, and accessible `nginx:1.27`.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: demo
spec:
  replicas: 6
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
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
        - name: nginx
          image: nginx:1.27
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: "100m"
              memory: "64Mi"
            limits:
              cpu: "500m"
              memory: "256Mi"
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 3
            periodSeconds: 5
```

`topologyKey: topology.kubernetes.io/zone` instructs the scheduler to evaluate spread across zones. `maxSkew: 1` caps the Pod count difference across eligible topology domains under `DoNotSchedule`. `labelSelector` must match the Pod labels to count; a mismatched selector yields unexpected placement. `replicas: 6` **does not promise** exactly two Pods per zone: eligible Nodes/zones, resource requests, taints, affinity, scheduling state, and rollout timing all play a role.

Comparison:

- `whenUnsatisfiable: DoNotSchedule` enforces skew compliance; it can leave Pods **Pending** when no valid Node is found, even during AZ-outage recovery.
- `whenUnsatisfiable: ScheduleAnyway` treats spread as a **preference**, allowing placement on available Nodes even if skew rises; this improves recovery flexibility during zone loss at the cost of less even balance.
- `minDomains`, when configured on supported versions, alters skew calculation if eligible domains shrink; setting a high mandatory floor without considering failover can block recovery.

When service continuity outweighs strict symmetry, consider soft constraints or tailored policies so you do not accidentally lock out recovery capacity. **Do not** drop hard constraints without understanding fault-isolation, data-residency, and security requirements.

### 6.3. PodDisruptionBudget (PDB) Does Not Stop Full-Zone Outages

Example PDB for the Deployment above:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: web-pdb
  namespace: demo
spec:
  minAvailable: 4
  selector:
    matchLabels:
      app: web
```

The PDB requires maintaining at least four available Pods **during voluntary disruptions via the Eviction API**, such as planned Node drains. A PDB **cannot prevent** AZ power/network outages, OOMs, Node hardware faults, or other involuntary disruptions; furthermore, Deployment rollouts follow the controller's own `maxUnavailable`/strategy rules rather than using PDB as a universal change gate.

If six Pods are split evenly, losing one of three zones drops roughly two Pods, leaving four. That **does not prove sufficient serving capacity**: traffic may surge onto the remaining four Pods, the DB may saturate, and creating two replacement Pods still needs eligible Nodes. Calculate replica counts from traffic load, per-Pod limits, and system SLOs rather than relying on a `2/3` rule of thumb.

Verify results:

```bash
kubectl -n demo get deployment web
kubectl -n demo get pods -l app=web -o wide
kubectl -n demo get pdb web-pdb
kubectl -n demo describe deployment web
kubectl -n demo get events --sort-by=.lastTimestamp
```

## 7. Scheduling, Networking, and Storage in Multi-AZ

### 7.1. The Scheduler Does Not Understand Cross-Zone App Requirements

The scheduler evaluates Node labels, taints/tolerations, resource requests, affinity/anti-affinity, and topology spread to pick Nodes. What the scheduler **cannot infer** includes whether data stays consistent in surviving zones, whether user sessions survive, or whether surviving replicas have enough throughput for shifted load.

Common choices:

| Scenario | Typical Mechanism | Risk |
|---|---|---|
| Spread stateless replicas across zones | Topology spread by `topology.kubernetes.io/zone` | Too few Nodes per zone; hard rules leave Pods Pending |
| Keep Pods off the same Node | Pod anti-affinity by `kubernetes.io/hostname` | Too few eligible Nodes or tight capacity |
| Pin workloads to the data's zone | Required node affinity and volume topology | If that zone fails, Pods cannot run elsewhere unless data migrates |
| Prefer locality to cut latency/egress cost | Preferred affinity or traffic policy | Load skew if one zone/endpoint degrades |

**Service load balancing does not replace Pod placement.** Services normally route across ready endpoints cluster-wide, without guaranteeing clients stay within the same AZ. Where topology-aware routing/traffic distribution is used and supported, test what happens when one zone runs out of ready endpoints; during incidents, failover availability matters more than preserving strict locality.

### 7.2. PVCs Can Lock Pods to a Single Zone

For many cloud block storage backends, volumes are **zonal** resources. A PersistentVolume can carry fixed `nodeAffinity` and cannot attach directly to a Node in another zone. When the volume's AZ fails, the scheduler may log `volume node affinity conflict` or Pods will stall on attach/mount.

Inspect:

```bash
kubectl -n demo get pvc
kubectl -n demo describe pvc <claim-name>
kubectl get pv
kubectl get storageclass
kubectl get storageclass <storage-class-name> -o yaml
```

A StorageClass with `volumeBindingMode: WaitForFirstConsumer` picks/provisions volumes matching the Node chosen at initial creation, but **it does not turn existing data into multi-zone storage**. Nor does a `ReadWriteOnce` volume on one Node/zone allow concurrent writes from Pods in other zones.

For StatefulSets/databases, design **data-layer replication** or use storage/database engines that genuinely support multi-AZ HA. Account for leader election, replica lag, quorum, fencing, backups, and recovery procedures. **Never delete PVCs/PVs or change reclaim policies to "move zones" without assessing data-loss risks.**

### 7.3. Other Components Must Also Survive Zone Loss

- **Ingress/load balancers:** maintain healthy backends across surviving zones; health checks must test real application serving ability.
- **DNS/CoreDNS and CNI:** keep adequate replicas and spread; never concentrate critical infrastructure Pods on a single Node or zone.
- **HPA / Node autoscaling:** HPA scales desired Pods, while a Node autoscaler (if installed) adds Node capacity. Autoscalers cannot add Nodes if a zone hits quotas, IP limits, VM stockouts, or affinity/taint mismatches.
- **Networking and quotas:** multi-AZ spread introduces cross-zone latency, bandwidth usage, and transfer charges; HA designs must fit budget constraints.
- **Registries, secrets, and certificates:** Pods recreated in another zone must still pull images, read configs/secrets, and reach dependencies.

## 8. Multi-Cluster: Choosing Active-Passive vs. Active-Active

Running multiple clusters does not prescribe how applications use them. Two common strategies:

| Model | How It Serves | Strengths | Challenges |
|---|---|---|---|
| **Active-passive / primary-standby** | Primary cluster handles traffic; standby stays ready for cutover | Simpler write handling, controlled failover | Requires warm capacity, health checks, failover drills, and verifying standby readiness |
| **Active-active** | Multiple clusters serve traffic concurrently; traffic manager routes by locality, weight, or health | Multi-region serving, lower user latency, smoother degradation if one cluster sheds load | Complex consistency, sessions, transactions, multi-region writes, partitions, and split-brain prevention |

### 8.1. What Does Active-Passive Actually Require?

A standby cluster holding identical Deployment YAML without ready images, secrets, quotas, networking, or replicated data **is not a verified DR plan**.

Clarify:

1. **Hot or warm standby?** How many Pods/Nodes run continuously, and how long does scaling to full capacity take?
2. **How does traffic shift?** DNS failover, global load balancer, or API gateway; subject to health checks, DNS caching, TTLs, and existing connections.
3. **Is data ready?** Replication lag, read/write capability, service endpoints, secrets, and certificates.
4. **Operational authority:** who can trigger failover, and are RBAC/IAM permissions in the secondary cluster sufficient and regularly tested?
5. **Return path:** when primary recovers, how do you prevent dual writes, resync data, and fail back safely?

A **cold standby** strategy saves cost yet incurs high RTO to provision clusters/Nodes, registries, networking, and workloads; never promise a "few-minute" RTO without timed drills.

### 8.2. Active-Active Is More Than Duplicating Deployments

When both clusters accept write requests:

- Both backends can receive the same transaction across retries/failovers; enforce **idempotency keys**, uniqueness constraints, and deduplication.
- Transactions, sessions, carts, tokens, and caches may require shared storage or replication; users routed between regions lose state if sessions stay in local RAM.
- If two regions accept writes during a network partition, define **consistency vs. availability** trade-offs: permitting concurrent writes risks conflicting state.
- To prevent **split-brain**, enforce clear leader/fencing or ownership rules before an old primary rejoins.
- Databases, queues, and stateful components must support the intended topology; Kubernetes does not provide consensus for business data itself.

Active-active works when both **application and data layers** are built for it. Never copy manifests for a StatefulSet or single-primary database across two clusters and let both write blindly.

## 9. Traffic Steering and Service Health Checks

In multi-cluster setups, deploying identically named `Service` and `Ingress` objects in two clusters yields **two separate endpoint pools**. A traffic-steering layer is required:

```text
Client
   |
Global DNS / GSLB / global load balancer / gateway
   |                                     |
   | checks application health           | failover/weight policy
   v                                     v
Ingress/LB cluster A                 Ingress/LB cluster B
   |                                     |
Service -> ready Pods                Service -> ready Pods
```

Distinguish three health levels:

1. **Control-plane health:** is the API Server responding to management requests?
2. **Cluster/workload health:** are Pods Ready, Services backed by endpoints, and Ingress accepting traffic?
3. **End-to-end service health:** do real requests traverse auth, backend, and database to complete user workflows?

Never trigger failover purely from `kubectl get pods` or a static HTTP 200 if core APIs lost database connectivity. End-to-end health checks should be representative while **avoiding mutating writes** or heavy probe load.

### DNS Failover Is Not Instantaneous

DNS TTL is only one factor in cutover time; resolver caching, connection pooling, long-lived client sockets, proxies, and load balancers all extend transitions. Global load balancers may shift routes faster in certain architectures, yet still depend on check intervals, thresholds, backend readiness, TLS/certificates, and networking.

When estimating RTO, sum failure detection, activation decision time, traffic shifting, Pod/Node warm-up, data recovery, and application verification. **Pointing a DNS record at cluster B does not prove DR is complete.**

## 10. Data Determines RPO and Often Drives RTO

Distinguish two objectives:

- **RTO (Recovery Time Objective):** maximum acceptable time to restore service after disruption.
- **RPO (Recovery Point Objective):** maximum acceptable data loss measured in time—for instance, losing unreplicated transactions from a recent window.

These are **design and verification targets**, not built-in properties of `Deployment`, `Service`, or `topologySpreadConstraints`.

Example requirements for an ordering system:

| Condition | Sample Target | What Must Be Verified |
|---|---|---|
| One zone lost | Service continues at minimum capacity | Surviving replicas/DB, latency and request errors within SLO |
| One region lost | Recover via backup region within business RTO | Routes, standby capacity, DNS/LB, certs, secrets, DB failover |
| Transaction loss after failover | RPO per business contract | Replication lag, write-acknowledgement rules, snapshot/log recovery |
| Primary recovers | No duplicate transactions or dual primaries | Fencing, idempotency, failback order, and data reconciliation |

**Asynchronous replication** inherently carries lag and can drop unshipped writes when primary fails; actual RPO tracks lag at failure time. **Synchronous replication** lowers confirmed-write loss at the expense of latency, cost, and potential availability drops during network partitions. Never claim `RPO = 0` without verifying the full write path and database/queue semantics.

Backups and replication serve different roles: replication **propagates accidental deletions and corrupted data too**. Keep tested snapshots/backups with proper retention and clean-restore procedures.

## 11. Multi-Cluster Increases Operational Complexity

### 11.1. Sync Configs Without Propagating Bad Changes Simultaneously

Use GitOps/IaC or unified pipelines to declare versions, manifests, admission policies, CRDs, storage classes, and quotas per cluster. However, **rolling out the same broken change to every cluster simultaneously** defeats multi-cluster blast-radius isolation.

A safer release pipeline:

1. Validate manifests, schemas, and permissions in staging.
2. Update cluster A or a small traffic slice; monitor error rates, latency, and Pod/Ingress health.
3. Enforce an observation window with clear stop criteria before touching cluster B.
4. Once checks pass, shift more traffic or roll out to remaining clusters.
5. Preserve independent rollback; design backward-compatible database schemas across transitions.

Separate **shared config** (deployment templates, mandatory policies) from **per-cluster config** (cluster names, regions, replicas, storage classes, endpoints, credentials). Sync selectively to avoid accidental drift while keeping deliberate isolation to shrink blast radius.

### 11.2. Security and Identity

Each cluster maintains its own RBAC, admission controls, namespaces, service accounts, and audit pipeline. User or workload identities from a cloud provider may still be centrally managed, creating a **shared dependency**. Ensure:

- API access is scoped by cluster, namespace, and role, with audited break-glass accounts.
- Raw `cluster-admin` tokens or kubeconfigs are not copied indiscriminately across pipelines.
- Secrets and certificates are available per region/cluster, with resilience tested if the primary secret manager fails.
- NetworkPolicies, egress, private endpoints, and CNIs do not create unintended cross-domain bridges.
- Audit logs and change history record who shifted traffic, altered policies, or scaled workloads.

### 11.3. Networking and Shared Dependencies

Before claiming two clusters are independent, inventory dependencies:

| Dependency | Question to Answer |
|---|---|
| Database / message broker | Do both clusters depend on a single region or endpoint? |
| Registry and artifacts | Can the backup region pull exact images/tags/digests if the primary region fails? |
| DNS / global traffic manager | Is the traffic manager itself HA with tested failover? |
| Secrets / identity / KMS | Can the backup region/cluster decrypt and authenticate when primary services are down? |
| Observability / incident response | If cluster A fails, are logs/metrics for both A and B still accessible independently? |
| CI/CD / GitOps | Can hotfixes deploy to cluster B if cluster A or the primary pipeline goes down? |
| External APIs / payments / notifications | Do both clusters share endpoints, credentials, rate limits, or external state? |

Multi-cluster pays off only once **critical single points of failure are managed**, not merely from running multiple API endpoints.

## 12. Observability: Label Metrics with Cluster, Region, and Zone

In a multi-AZ cluster, slice monitoring by zone and Node: `Ready` Nodes, Ready/Available Pods, scheduler `Pending` Pods, CPU/memory requests vs. allocatable, HPA targets, network errors, PVCs, and storage. Across multiple clusters, monitor **aggregate cross-cluster service health** alongside per-cluster views to spot asymmetry.

`kube-state-metrics` exposes Kubernetes object state; Metrics Server serves near-real-time usage; Prometheus/TSDB stores history for alerting. Note that `cluster` and `region` labels **are not always added automatically by every exporter**: collectors, scrapers, or remote-write pipelines must attach consistent labels so metrics from identically named namespaces/Pods across clusters never collide.

### Dashboards to Maintain

| Question | Metrics or Signals |
|---|---|
| Are users still being served? | Success rate, HTTP 5xx, p95/p99 latency, throughput per cluster and overall |
| Which cluster is actually receiving traffic? | Request rate, backend health, global LB/DNS routing |
| Are replicas spread across zones? | Ready/Available Pods by cluster, region, zone; Node topology |
| Has a zone gone down? | Node Ready, EndpointSlice, Pod phase, remaining active endpoints |
| Can the workload still scale? | Allocatable/requests, Unschedulable Pods, autoscaler errors, quotas |
| How far along is data failover? | Replication lag, leader/quorum, write availability, DB errors |
| Can the control plane reconcile? | API latency/errors, scheduler/controller health, admission webhooks |
| Is disaster recovery meeting targets? | Detection, redirect, warm-up, recovery times, actual RPO |

Illustrative PromQL examples, **valid only when your pipeline attaches a `cluster` label and collects `kube-state-metrics`**:

```promql
# Available replicas per Deployment in each cluster.
sum by (cluster, namespace, deployment) (
  kube_deployment_status_replicas_available{namespace="demo"}
)
```

```promql
# Desired vs. available gap for Deployment web per cluster.
sum by (cluster, namespace, deployment) (
  kube_deployment_spec_replicas{namespace="demo", deployment="web"}
)
-
sum by (cluster, namespace, deployment) (
  kube_deployment_status_replicas_available{namespace="demo", deployment="web"}
)
```

If two clusters share `namespace="demo", deployment="web"` without a `cluster` label in the pipeline, aggregation can mask a failing cluster. If metrics disappear because a Prometheus target went down, do not read missing data as zero replicas; alert explicitly on **missing monitoring data**.

From an end user's standpoint, a healthy cluster receiving zero traffic from a global LB still represents an outage. Track external SLOs and run representative synthetic checks.

## 13. When to Choose Which Model?

There is no universal rule that "HA always equals multi-cluster." Choose based on **the blast radius you need to contain** and operational capacity.

| Need | Reasonable Starting Point | Additional Conditions |
|---|---|---|
| Survive losing one Node or AZ in one region | **Multi-AZ cluster** with placement, PDBs, capacity, and data HA | Control-plane HA, LBs, multi-AZ storage/DB |
| Isolate control-plane upgrades, admission policies, or cluster misconfig | **Multi-cluster**, optionally same region if only cluster isolation is needed | Staged deployments and traffic steering |
| Recover when an entire region goes down | **Cross-region multi-cluster** or equivalent DR architecture | Data replication, routing, dependencies, measured RTO/RPO |
| Serve global users with low latency | **Multi-region**, typically multi-cluster | Data locality, conflict resolution, network costs |
| Small stateless app with moderate SLOs | Usually start with **one multi-AZ cluster** | Avoid unnecessary multi-cluster cost and overhead |
| Business-critical workloads needing multiple fault boundaries | Consider **multi-AZ inside each cluster + multi-cluster** | Drill zone failures, cluster failures, and region failures |

In practice, both patterns **complement each other**: cluster A in region 1 spans multiple AZs, and cluster B in region 2 also spans multiple AZs. Multi-AZ helps each cluster survive Node/zone outages; multi-cluster creates boundaries for regional failover or isolating administrative changes. Both add **cost and operational complexity**, so tie them directly to business needs.

## 14. Practice: Safe Pre-Failover Survey

The following commands are **read-only** and safe for surveying authorized namespaces. Substitute real context and namespace names; `cluster-a` and `cluster-b` are illustrative, not defaults.

### Exercise A — Is One Cluster Truly Multi-AZ?

```bash
kubectl config current-context

# How many zones have Nodes? Do not guess from Node names.
kubectl get nodes -L topology.kubernetes.io/zone

# Which Nodes hold the application's Pods?
kubectl -n demo get pods -l app=web -o wide

# How many replicas are desired vs. ready?
kubectl -n demo get deployment web -o wide
kubectl -n demo describe deployment web

# Inspect PDBs and storage state.
kubectl -n demo get pdb
kubectl -n demo get pvc
kubectl get storageclass
```

Record your findings in a survey table: zone names, Ready Nodes, Ready replicas, remaining allocatable resources, PDBs, PV/PVC topology, and load-balancer ingress paths. Then hypothesize "AZ-a disappears": how many Pods can serve **immediately**, how many require rescheduling, and under what conditions?

### Exercise B — Are Two Clusters Truly Independent?

```bash
# List locally configured contexts.
kubectl config get-contexts -o name

# Inspect each cluster if permissions and contexts exist.
kubectl --context cluster-a get nodes -L topology.kubernetes.io/zone
kubectl --context cluster-b get nodes -L topology.kubernetes.io/zone

kubectl --context cluster-a -n demo get deployment web
kubectl --context cluster-b -n demo get deployment web

kubectl --context cluster-a -n demo get pods -l app=web -o wide
kubectl --context cluster-b -n demo get pods -l app=web -o wide

kubectl --context cluster-a -n demo get services,endpointslices
kubectl --context cluster-b -n demo get services,endpointslices
```

Confirm both contexts point to **separate API Servers/clusters**, not merely two namespaces or users on one cluster. Verify API endpoints against trusted cluster IDs/configs; two endpoints could still front one load balancer and one cluster. Next, ask: what DNS/LB serves each cluster, where does data live, do they share IAM/KMS/registries, who is authorized to trigger failover, and how long until live traffic flows?

### Exercise C — Draft a Failover Test Plan

You do not need to power down an AZ to validate initial design. In staging, controlled exercises such as draining **a test Node** or pausing traffic to a prepared backend are possible. However, draining one Node **does not equal** losing an AZ, and disabling one endpoint **does not prove** regional failover works.

A meaningful drill record must capture:

| Milestone | What to Measure / Record |
|---|---|
| `T0` – simulated fault begins | Fault type and simulated zone/cluster/region |
| Failure detection | How long until health checks/alerts fire |
| Failover decision | Manual or automatic; anti-flapping safeguards |
| Traffic shift | How routes changed and time until users saw new route |
| Capacity recovery | Whether backup Pods/Nodes/DB handled full load |
| Data verification | Measured RPO; any lost or duplicated transactions |
| Service recovery | Timestamp when end-to-end success rate and latency stabilized |
| Failback | Safe return conditions and split-brain prevention |

If destructive fault tests are unavailable in staging, run read-only tabletop drills against historical metrics and incidents, and update runbooks. Never trigger faults in a production cluster merely to validate a manifest.

## 15. Incident Response Runbooks: Losing an AZ vs. Losing a Cluster

### 15.1. Suspected Loss of an Availability Zone

1. **Determine user impact:** inspect error rates, latency, and backend health; do not rely solely on `kubectl get nodes`.
2. **Inspect Nodes/zones:** check `NotReady` Nodes, Pending Pods, scheduling Events, and Available replicas per zone; cross-check cloud status if available.
3. **Assess surviving capacity:** check shifted traffic on healthy zones, requests/limits, queues, and DB capacity; check HPA and Node autoscalers.
4. **Check data:** verify whether volumes are zone-locked, DB replicas/quorum remain intact, and storage failover is ready.
5. **Decide remediation:** if capacity suffices, stabilize and monitor; if short, scale pools in eligible zones or shift workloads/traffic per approved plans.
6. **Verify recovery:** confirm Ready endpoints, SLOs, and live transactions. Avoid scaling down or deleting PVCs just to clear Pending state.

### 15.2. Entire Cluster or Region Unavailable

1. **Separate API outage from data-plane outage:** cluster A's API may fail while Pods keep serving; base failover decisions on serving capability and risk rather than a single probe.
2. **Verify cluster B is healthy and independent:** check API, Ingress, Ready endpoints, capacity, dependencies, secrets, and external reachability.
3. **Assess data state:** check replication lag, expected RPO, primary ownership, fencing, and safe write readiness.
4. **Execute traffic failover** per runbook/approvals; monitor health checks, propagation lag, actual received traffic, and error rates.
5. **Ensure capacity and monitoring:** scale replicas/Nodes within authorized limits as needed; monitor database/queue load and client retries.
6. **Do not auto-failback** the moment cluster A returns: inspect data state, config drift, app versions, and dual-primary write risks.
7. **Record actual RTO/RPO**, shared-dependency surprises, and drill action items.

Never delete the primary cluster, PVs, or DB without a verified data-recovery plan. Failover can cause **lost or duplicate transactions** if routing and data ownership lack strict safeguards.

## 16. Analysis Scenarios

### Scenario A — Six Pods, Three Zones, Yet the App Still Breaks

A Deployment splits six Pods evenly across three AZs. When AZ-a fails, four remaining Pods stay Running, yet checkout requests return HTTP 500.

**Why can this happen?** The database primary sat in AZ-a without cross-zone replication/failover, or a key backend service depended on a component in the lost zone. Kubernetes spread the **web Pods** successfully without spreading **data and dependencies**. Measure end-to-end transactions and inspect DB/queues, networking, and replication. **Adding more web Pods will not fix an unavailable database.**

### Scenario B — Two Clusters in the Same Region

Clusters A and B both run in region R1, each with its own API Server and controllers. Cluster A hits a broken admission webhook and cannot create/update Deployments. Cluster B continues deploying normally.

**Assessment:** The design isolated certain **cluster-level** risks; traffic can shift if backends/data allow. However, if R1 suffers a regional failure, **both A and B can fail together**. True region-DR requires active workloads in an independent region with dependencies no longer tied to R1.

### Scenario C — Two Regions Sharing One Database

Web Pods in regions R1 and R2 are both healthy. The global load balancer shifts all traffic to R2 when R1 fails. However, both clusters share a single database located in R1.

**Assessment:** R2 cannot process writes without its data layer, so **business RTO fails**, even though Ingress returns 200 on `/health`. Proper database HA/DR, replication, leader policies, and business-meaningful health checks are required.

### Scenario D — Active-Active During a Network Partition

Two clusters in two regions both accept writes. The replication link breaks while both Ingress endpoints keep serving.

**Risk:** The same order can process twice, or writes in both locations diverge in conflict. Partition write rules must be defined upfront: leader/fencing, consistent routing, idempotency, conflict resolution, and post-partition reconciliation. **Consistency cannot be solved by Services or HPA alone.**

### Scenario E — Zone Lost, Replacement Pods Fail to Reschedule

Zone-a goes down; displaced Pods are replaced with Pending Pods. The scheduler reports `volume node affinity conflict` or `didn't match Pod's topology spread constraints`.

**Assessment:** Bottlenecks may be zonal volumes or strict spread constraints when domain count shrinks; inspect `describe pod`, PV nodeAffinity, StorageClass, Node labels, `topologySpreadConstraints`, and surviving zone capacity. Never trim requests or delete volumes when Events clearly point elsewhere.

## 17. Misconceptions to Avoid

| Claim | Correction |
|---|---|
| "Three AZs means three clusters." | No. One cluster can span three AZs while sharing one API/controller domain. |
| "Two clusters always survive a region outage." | Only when placed in independent failure domains with full traffic/data/dependency failover. |
| "Six replicas across three zones equals complete HA." | Capacity, Service/LB routing, readiness, storage, databases, and dependencies also matter. |
| "PDB stops Pods from dying during an AZ outage." | PDB mainly governs voluntary evictions; it does not prevent infrastructure loss. |
| "Topology spread guarantees equal Pods per zone." | The scheduler still checks capacity, constraints, and eligibility; `DoNotSchedule` can stall Pods Pending. |
| "PVCs with WaitForFirstConsumer move data across AZs automatically." | Binding mode guides initial volume placement; it does not replicate existing data. |
| "Adding cluster B automatically gives a global Kubernetes Service." | Multi-cluster discovery/traffic steering must be added; default Services are cluster-scoped. |
| "DNS failover is done as soon as the record changes." | Resolver caches, persistent sockets, health checks, data, and warm capacity determine real RTO. |
| "Active-active just means deploying identical manifests to two clusters." | Consistency, transactions, split-brain prevention, and data locality must be engineered. |
| "RPO equals zero because replication is enabled." | Verify write-acknowledgement, replication, failover, and recovery semantics. |
| "If the control plane fails, all running Pods stop immediately." | Existing data-plane paths can keep running; reconciliation and scaling stall. |
| "If both clusters report Healthy, the service is definitely Healthy." | Shared DBs, DNS, KMS, identity, or simultaneous bad deploys can still break the service. |

## 18. Self-Check

**1.** A cluster has Nodes in three AZs, yet its self-managed API Server/etcd sits on a single Node in AZ-a. Can this design claim full-cluster AZ fault tolerance?  
**Answer:** No. Worker Pods may spread, but the control plane and state store remain a single point of failure. Verify control-plane HA and quorum, not just worker zones.

**2.** A six-replica Deployment is evenly split across three zones; losing one zone leaves four Ready Pods. Can you conclude the service meets its SLO?  
**Answer:** Not yet. Verify load capacity, LB/Service routing, databases, queues, and end-to-end error rates and latency.

**3.** Two independent clusters run in the same region. What are the main benefits and limitations?  
**Answer:** Isolates cluster-level risks like upgrades, admission hooks, and misconfigurations; both can still fail together in a region-wide outage.

**4.** When a Pod using a zone-A PVC is replaced in zone B, Events show `volume node affinity conflict`. Does adding CPU to zone-B Nodes help?  
**Answer:** It will not resolve volume topology constraints. Data/storage must support cross-zone availability or controlled recovery/migration.

**5.** Why does PDB `minAvailable: 4` not guarantee at least four Pods survive a zone outage?  
**Answer:** PDB does not prevent involuntary disruptions like zone loss. Surviving Pod counts depend on actual placement and outage scope.

**6.** Active-passive has a 10-minute RTO target, yet the standby cluster has no Nodes ready and data recovery takes 25 minutes. Does the design meet its target?  
**Answer:** No, based on current data. Increase standby readiness, speed up data/traffic recovery, and run timed drills to measure real RTO.

**7.** When both clusters share a single secret-management service in the primary region, does multi-cluster eliminate region-outage risk?  
**Answer:** No. Secrets/identity form a shared dependency; ensure backup regions can operate when the primary is unavailable.

**8.** A team wants active-active for a write-heavy payment system. What two questions must be answered before building it?  
**Hint:** How are write authority and consistency governed during a cross-region partition? How do you prevent duplicate payment retries, handle conflicts, and fail back safely?

## 19. Operational Takeaways

- **Multi-AZ** primarily addresses Node/zone failure domains inside **one cluster**; verify control-plane HA, placement, storage, ingress, and spare capacity.
- **Multi-cluster** creates separate API/orchestration domains; it achieves **multi-region DR** only when clusters span separate regions with aligned traffic, data, dependencies, and runbooks.
- **No HA comes from a single manifest.** `replicas`, `topologySpreadConstraints`, PDBs, HPA, and autoscalers all depend on underlying infrastructure readiness.
- **Data failures often dictate outcomes:** RTO/RPO, quorum, volume topology, replication, transactions, and split-brain must be engineered for business semantics.
- **Only drills prove resilience:** monitor user SLOs, measure traffic cutover, capacity recovery, data loss, and failback execution.

### References

- [Kubernetes — Running in Multiple Zones](https://kubernetes.io/docs/setup/best-practices/multiple-zones/)
- [Kubernetes — Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/)
- [Kubernetes — Configure Pod Disruption Budget](https://kubernetes.io/docs/tasks/run-application/configure-pdb/)
- [Kubernetes — Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/)
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
- [Kubernetes — StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)
