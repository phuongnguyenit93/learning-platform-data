# Assessing Impact When the Control Plane Becomes Unreachable

Kubernetes separates cluster control (control plane) from running workloads on nodes (data plane). The control plane stores desired state, receives administrative actions, schedules Pods, and runs reconciling controllers. The data plane comprises kubelet, container runtimes, networking, and volumes on nodes to run containers and forward traffic.

When the control plane becomes unreachable, a cluster typically loses management and self-healing capabilities before running containers are stopped. Existing Pods can keep serving thanks to state and configurations already loaded onto nodes; however, creating new Pods, replacing failed Pods, updating endpoints, scaling workloads, or detecting failed nodes can be delayed. Impact severity depends on which component lost connectivity, outage duration, and how CNI, CSI, DNS, load balancers, and applications are deployed.

Therefore, distinguish among an unreachable API server, etcd quorum loss, a stopped scheduler, a stopped controller manager, and a broken network path from nodes to the control plane. Each scenario exhibits different symptoms and requires different remediation.

## 1. What Do the Control Plane and Data Plane Do?

The control plane governs cluster state. The data plane executes state distributed to nodes.

| Component | Primary Role | If Component Fails |
| --- | --- | --- |
| kube-apiserver | Central API gateway; authentication, authorization, admission, and serving API resources | Clients and cluster components cannot perform new API operations or watch state |
| etcd | Key-value store holding cluster state managed by the API server | API server cannot read/write persistent state on quorum loss; administrative operations are severely disrupted |
| kube-scheduler | Selects nodes for unassigned Pods | New or replacement Pods stay in Pending because they are not scheduled |
| kube-controller-manager | Runs controllers such as Deployment/ReplicaSet, Node, Job, CronJob, EndpointSlice, HPA, and others | Desired state stops converging; failed or under-replicated workloads may not recover |
| cloud-controller-manager | Integrates cluster with cloud services like node lifecycle, routes, or load balancers per provider | Certain cloud-backed operations fail to update or complete |
| kubelet | Agent on each node; manages assigned Pods, containers, probes, and reports status | Pods on that node may stop being managed or reported accurately; node may be marked unreachable |
| Container runtime | Creates and runs containers on nodes | New containers cannot start on the node; existing containers may continue depending on the runtime error |
| CNI and network dataplane | Provisions Pod networking and forwards traffic per implementation | Pod networking or traffic may break; blast radius depends on CNI and already-programmed state |
| kube-proxy or equivalent service dataplane | Programs Service forwarding rules on nodes | Service flows may continue using the last configuration, yet endpoint changes fail to propagate |
| CSI node plugin/controller | Mounts volumes and performs storage operations | Already-mounted volumes may continue working; new attach/detach or mounts may be affected |

Not every cluster runs `kube-proxy`. Some CNIs or eBPF dataplanes handle Service routing instead. Similarly, a managed Kubernetes service's control plane may be provider-operated and not appear directly as Pods on nodes.

### High-Level Control Flow

~~~mermaid
flowchart TB
    U[Operator / GitOps / API client] --> A[kube-apiserver]
    A <--> E[(etcd)]
    A --> S[kube-scheduler]
    A --> C[kube-controller-manager]
    S --> A
    C --> A
    A <--> K[kubelet on node]
    K --> R[Container runtime]
    R --> P[Pods and applications]
    P --> N[Node networking / Service dataplane]
    N --> T[Client traffic]
~~~

The API server is the central communication hub. Scheduler and controllers read state from the API and write results back to the API. Kubelet receives Pod assignments and configs from the API, then manages containers on the node. When the API becomes unreachable, nodes can usually continue executing assigned Pods, yet control loops needing API communication cannot update state.

## 2. Distinguishing Types of Control Plane Outages

Do not label every cluster management failure as "Kubernetes is dead." Identify the failing layer before deciding on recovery actions.

| Scenario | Typical Signs | Primary Impact |
| --- | --- | --- |
| API endpoint unreachable | `kubectl` timeouts, TLS/DNS/LB errors, or connection refused | Operators, kubelet, scheduler, and controllers cannot talk to the API through that endpoint |
| `kube-apiserver` stopped | API readiness fails or no healthy API server backends exist | API requests and watches are disrupted |
| etcd lost quorum | API server returns errors reading/writing state; logs show etcd quorum/timeout errors | Operations requiring persistent state writes cannot proceed |
| `kube-scheduler` stopped | API still reads/writes; new Pods lack `nodeName` | Unassigned Pods remain Pending |
| `kube-controller-manager` stopped | API still works; replicas, endpoints, Jobs, or node state stop reconciling | Cluster fails to converge toward desired state |
| Node lost path to API | Node lease/status stops updating; node may be marked Unknown/NotReady | Control plane cannot verify node health; node may still run workloads |
| Cloud controller or cloud API failure | LoadBalancer/route/node metadata stops updating | New cloud resources or cloud-backed updates are delayed |

The API server can become unreachable because the process itself failed, the load balancer ran out of healthy backends, DNS broke, certificates expired, firewalls blocked traffic, routing failed, or a network partition occurred. Distinguish a service outage from an access-path outage affecting a specific location.

## 3. What Continues Working When the API Server Is Unreachable?

When the API server temporarily disconnects while nodes and container runtimes remain healthy, running container processes generally keep operating. Kubelet manages containers locally based on previously received Pod state and continues running local monitoring loops.

Operations that can continue:

- Running containers continue processing requests or background tasks.
- Kubelet continues evaluating startup, liveness, and readiness probes locally on the node.
- Kubelet can restart containers inside existing Pods per restart policies when a process exits or liveness fails.
- Mounted volumes can continue serving I/O if the storage backend and node plugin remain healthy.
- The Service dataplane on nodes can keep forwarding traffic according to previously programmed endpoints/rules.
- Existing network connections can continue if paths and target endpoints remain healthy.
- Static Pods managed directly by kubelet can keep running, including control plane components on self-managed clusters.

This explains why an application can continue serving users while `kubectl get pods` times out. Losing the API does not mean all containers immediately stop.

### Key Limitations

Operations requiring the API or controllers will stall or operate on stale state:

- Cannot create, edit, delete, or read new objects via the API while the endpoint is down.
- Scheduler cannot assign nodes to new Pods.
- Deployment/ReplicaSet controllers cannot create replacement Pods when replicas drop.
- Node controller cannot update node status or handle normal Pod evictions.
- EndpointSlice controller cannot update lists of new endpoints.
- HPA cannot update replica counts via the scale subresource.
- Job/CronJob controllers cannot create subsequent Pods or Jobs.
- Secret/ConfigMap updates on the API are not pushed to running Pods during disconnection.
- Volume attach/detach operations needing controllers/APIs may be delayed.

Kubelet still runs probes locally, yet updated readiness results cannot be written back to the API. Thus, endpoints cached in the Service dataplane may no longer reflect a Pod's latest state.

## 4. Impact on Individual Workloads

| Workload / Function | During Control Plane Unreachability | What to Monitor |
| --- | --- | --- |
| Deployment with full replicas | Existing Pods generally keep running | App errors, node health, readiness, and traffic |
| Pod/container crashes | Kubelet may restart containers within the existing Pod; controller-driven Pod replacement may not happen | Restart counts, exit codes, Pod UIDs, and missing replicas |
| Pod deleted or node fails | No scheduler/controller to create and place replacement Pods | Ready replicas and Pending Pods after API returns |
| Rolling update | Rollout may stall midway; old and new Pods coexist in the last state | Revisions, available replicas, rollout progress |
| HPA | Replica count usually stays at the last value | Current metrics, desired replicas, and last update timestamp |
| Job | Running Job Pods may continue; Job controller cannot spawn new retries or update completion via API | Active/Succeeded/Failed counts and incomplete work |
| CronJob | New schedules may be missed because the controller cannot create Jobs | Missed schedules and risk of burst backlog upon recovery |
| StatefulSet | Existing Pods may continue; replacement, scaling, or ordered updates stall | App quorum, PVCs, node affinity, and replica state |
| DaemonSet | Existing agent Pods keep running; Pods on new nodes or lost Pods are not recreated | Node coverage and agent health |
| Service/EndpointSlice | Existing rules may continue; endpoint changes do not update | Stale endpoints, NotReady Pods still receiving traffic |
| ConfigMap/Secret | Already-loaded values remain usable; new updates are not distributed | Credential rotation, projected volumes, and token expiry |
| Autoscalers | HPA or Cluster Autoscaler cannot reconcile | Pending Pods, desired replicas, and node pool capacity |

A workload can survive a short outage if it already has enough healthy replicas spread across multiple nodes/zones and external dependencies remain healthy. If a Pod dies during the outage, serving replicas drop until the control plane recovers and controllers create replacements.

## 5. Service Routing, EndpointSlices, and DNS During Control Plane Disruption

Service dataplanes generally rely on previously synced configurations. When the API server disconnects, `kube-proxy` or an equivalent dataplane can continue using the last loaded rules and endpoints.

This cuts two ways:

- If current Pods stay healthy, traffic keeps flowing to them without needing the API server per request.
- If a Pod dies or turns NotReady, the dataplane may not receive updated EndpointSlices and may keep sending traffic to the dead endpoint.

The EndpointSlice controller needs the API to update endpoint objects. When the controller or API is down, endpoint lists go stale. Applications need appropriate timeouts and safe retries, and load balancers need health checks at the right layer to mitigate dead endpoints.

### DNS May Still Answer With Stale Data

CoreDNS with the Kubernetes plugin typically watches the API and keeps in-memory records/cache to answer queries. During an API outage, responses depend on watch state, cache, TTL, and plugin configuration. Existing Service names may still resolve; new Services or endpoints will not appear; headless Services may return stale addresses.

Do not treat successful DNS resolution as proof that backends are healthy. Clients must handle connect timeouts, connection resets, and refresh discovery per appropriate TTLs. Once the API recovers, verify CoreDNS resumes watching and DNS reflects current state.

## 6. Node Loses Connectivity to the API Server

Nodes contact the API server to renew Leases, report Node status, and receive Pod changes. If connectivity breaks, a node can keep running current containers while the control plane stops receiving fresh heartbeats.

The control plane may mark the node Unknown or NotReady after a configured grace period. The node controller may add taints like `node.kubernetes.io/unreachable` or `node.kubernetes.io/not-ready`; Pod eviction depends on tolerations, controller policies, and wait durations.

Timeout/toleration values vary by cluster version, configuration, and workload. Never rely on an assumed default timing to predict exactly when Pods will be rescheduled.

### Network Partitions Create Ambiguous State

Suppose node A loses its path to the API while still reaching the database and client traffic. The control plane may consider A unreachable even though processes on A are still alive. If controllers create replacement Pods on node B, two copies of the application run simultaneously.

For stateless apps, multiple replicas can usually tolerate this if requests are handled independently. For databases or stateful workloads, two nodes both thinking they are leader or writing to the same volume can cause split-brain or data corruption. Application/backend quorum, fencing, and storage attach semantics are required; never assume Kubernetes node status provides complete fencing.

### When the Node Reconnects

Kubelet reconciles state with the API. Pods are re-evaluated against current desired state; any Pods deleted from the API will be terminated once the node receives updates. Before returning the node to service, inspect containers, volume mounts, CNI, kubelet, runtime, and application status.

## 7. How Does Losing the Scheduler Differ From Losing the Controller Manager?

Both components are critical yet handle different parts of the control loop.

### Scheduler Stopped

The API server can still accept objects. Deployments can create Pod objects, yet Pods lack `nodeName` and go unassigned. Pods typically sit in Pending with scheduling-related events—or no new events at all if the scheduler is down.

Impact:

- New Pods from Deployments/Jobs/StatefulSets are not scheduled.
- Running Pods are not evicted or moved simply because the scheduler stopped.
- Kubelet on nodes still manages already-assigned Pods.
- Scaling up only increases Pending Pod counts rather than adding real serving capacity.

### Controller Manager Stopped

The API server and scheduler may still run, yet controllers stop reconciling. For example:

- Deployment/ReplicaSet controllers do not add or remove replicas to match desired state.
- Node controller stops updating node status and handling node failures normally.
- EndpointSlice controller stops updating endpoints.
- Job/CronJob controllers stop creating retries or scheduled Jobs.
- HPA controller stops updating scale targets.
- Volume, service account, or cloud integration controllers may stall depending on components.

Objects can be created and stored in the API without any controller taking the next step. This is the classic signature of a cluster with a working API that has lost automated orchestration.

## 8. etcd Quorum Loss and What Quorum Means

etcd stores persistent Kubernetes state. In Raft-based etcd clusters, members require quorum to commit changes. Quorum is a majority of members:

| etcd Members | Required Quorum | Tolerable Member Loss While Keeping Quorum |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |

For example, a three-member cluster keeps operating if one member fails, provided the other two communicate and stay healthy. If only one member remains, the cluster loses quorum and cannot commit new changes.

Quorum loss usually prevents the API server from performing operations that read/write durable state. Existing containers may keep running on nodes, while administration, scheduling, and reconciliation stall.

### Do Not Restart Multiple etcd Members Simultaneously

In a three-member cluster, stopping two members simultaneously for maintenance breaks quorum. Perform etcd changes sequentially, verifying health and membership after each step. Never delete data directories or create new members ad hoc without a recovery plan.

### Snapshot Backups and Recovery

etcd backups must be restore-tested, not merely verified as created files. Backup/restore procedures must match etcd/Kubernetes versions and whether the control plane is self-managed or managed.

When securing backups, store alongside them:

- Consistent etcd snapshots and creation timestamps.
- Encryption configuration and keys needed to decrypt Secrets encrypted at rest.
- Certificates, trust chains, and details needed to rebuild the control plane securely.
- Control plane, network, storage, and admission configuration manifests.
- Documentation of Kubernetes version, etcd version, and cluster topology.

Never restore a snapshot into a cluster that still holds healthy quorum merely because the API is slow. Restore is a disaster recovery operation that overwrites current state and loses changes after the snapshot timestamp. Execute it only per tested runbooks with authorization from cluster owners.

## 9. Impact on ConfigMaps, Secrets, ServiceAccounts, and Volumes

### ConfigMaps and Secrets

Running Pods can continue using environment variables received at container startup. ConfigMap/Secret volume files retain contents previously synced by kubelet; new updates are not distributed while kubelet cannot contact the API.

If Secrets are rotating during an API outage, some Pods may keep using old credentials. Once old credentials are revoked on external systems, applications can lose connectivity despite containers remaining Running. Coordinate rotation timing with control plane recovery capability and design credential overlap where appropriate.

Projected ServiceAccount tokens have lifecycles and refresh mechanisms. If kubelet cannot fetch a fresh token from the API before the old token expires, workloads can lose access to the Kubernetes API or services relying on that token. Never assume mounted tokens stay valid indefinitely.

### Volumes and Storage

Mounted volumes can keep serving I/O if nodes, filesystems, and storage backends remain healthy. However, new actions like attach/detach, mounting volumes for replacement Pods, or handling failed nodes require the API and CSI controller.

For single-node-attached volumes, a control plane outage makes confirming whether the old node stopped writing much harder. Never force-attach the same volume onto another node without proof that the old node is fenced or the storage backend enforces single-writer guarantees. This is especially critical for databases and non-clustered filesystems.

## 10. How Are Autoscaling, Jobs, and Schedules Affected?

The HPA controller needs metrics and the API to adjust replica counts. If the controller manager or API disconnects, HPA typically leaves the scale target at its last value. Metrics may continue being collected, yet no new scaling decisions take effect.

Cluster Autoscaler needs to read Pending Pods, node groups, and cluster state via the API. When the API is down, it cannot detect demand or scale nodes normally. Cloud infrastructure may stay operational while cluster integration stalls.

Running Jobs can continue processing. If a Job Pod fails and needs the Job controller to spawn a retry, retries will be delayed. CronJobs can miss schedules because the controller cannot create new Jobs during the outage. Upon recovery, do not assume every missed schedule will backfill; behavior depends on `startingDeadlineSeconds`, missed schedule counts, and controller state.

If many delayed schedules or workloads trigger together once the API returns, the cluster may see a burst of Pods, image pulls, volume attachments, and dependency requests. Limit concurrency and inspect backlogs before letting all batches run at once.

## 11. Impact Severity by Outage Duration

No single time threshold fits every cluster. Assess impact by phase:

| Duration / Phase | Typical Impact | Operational Questions |
| --- | --- | --- |
| First few seconds | Transient API request/watch errors; existing workloads usually unaffected | Does the endpoint fail over to another API server? |
| Prolonged outage | No API mutations; controllers and scheduler stop updating; metrics and endpoints may go stale | Do current replicas handle the load? Have any Pods crashed or nodes failed? |
| Node or Pod failures occur | Replacement Pods cannot be created and endpoints cannot update | Does the service still have enough replicas, and is there split-brain risk? |
| Outage spans batch/rotation schedules | CronJobs missed, tokens/credentials may expire, backlogs grow | Which jobs need catch-up or which rotations need attention? |
| Control plane recovers | Controllers reconcile changes and backlogs; many concurrent operations may fire | Should rollouts, batches, autoscaling, or node provisioning be throttled? |

Evaluate availability by Ready replica counts, successful traffic, latency, error rates, and ability to survive node/zone loss. Being unable to run `kubectl` is a control plane symptom, not a direct measure of application availability.

## 12. Designing to Survive Control Plane Outages

### Maintain Enough Replicas Across Failure Domains

Critical applications need multiple replicas, accurate readiness checks, and suitable topology spread/anti-affinity. Spread replicas across multiple nodes and zones so one node failure does not wipe out all capacity.

PDBs limit voluntary evictions while the control plane operates, yet they do not prevent node/zone failures or create capacity. Plan spare resources so replacement Pods can schedule once the control plane recovers.

### Control Plane HA

For self-managed clusters, run multiple API servers behind a load balancer, place control plane nodes across independent failure domains, and use HA etcd with proper quorum. Scheduler and controller manager typically run multiple instances with leader election to take over when a leader fails.

For managed Kubernetes, review control plane SLA/architecture, private/public endpoints, provider outage notifications, backup capabilities, and support workflows. Never assume a managed control plane eliminates all API endpoint or network dependency failures.

### Protect the API Access Path

- Use a stable endpoint via a load balancer or provider-managed endpoint.
- Monitor DNS, TLS certificate expiration, firewalls, routes, and private connectivity.
- Ensure node subnets can reach the API endpoint over designed redundant paths.
- Monitor API server latency, error rates, request saturation, and etcd latency.
- Bound client retries to prevent request storms when the API recovers.

### Back Up and Rehearse Recovery

- Take etcd snapshots aligned with defined RPOs.
- Store encryption keys and required configs independently in secure vaults.
- Test restores in isolated environments matching production versions.
- Document who is authorized to recover the control plane and trigger criteria.
- Measure real RTO from detection until the API and controllers stabilize.
- Test losing one API server, losing one etcd member, and severing connectivity from a node.

### Reduce Runtime Dependence on the Control Plane

Applications should avoid calling the Kubernetes API on every business request when unnecessary. Cache configs safely, use standard Service DNS/endpoint discovery, handle credential rotation, and use bounded retries. Never store critical business state solely in Kubernetes objects if the app must continue processing during a control plane outage.

## 13. Runbook When the Control Plane Is Unreachable

### Step 1: Determine Scope

- Is only one user or one network unable to reach the API, or have all nodes and operators lost connectivity?
- Does the API endpoint DNS resolve?
- Does the TLS handshake succeed?
- Does the load balancer have healthy API server backends?
- Are user-facing applications still serving traffic?
- Which nodes still report heartbeats and which show signs of a network partition?

Do not delete Pods or reboot all nodes simply because `kubectl` times out. First isolate whether the fault sits in the API endpoint, network path, API server, etcd, or a single controller.

### Step 2: Check API Readiness and Access Paths

When the endpoint is reachable:

~~~~bash
# Check API server readiness and dependency health checks
kubectl get --raw='/readyz?verbose'

# Inspect nodes and control plane workloads
kubectl get nodes -o wide
kubectl get pods -n kube-system -o wide

# Inspect Node Leases
kubectl get leases -n kube-node-lease
~~~~

If API commands fail, check DNS, routes, firewalls, load balancers, and TLS from multiple network vantage points. For managed clusters, check control plane health and provider incidents via independent management channels.

### Step 3: If Self-Managed, Inspect Control Plane Nodes

On control plane nodes, with proper administrative access:

~~~~bash
sudo systemctl status kubelet
sudo journalctl -u kubelet --since '30 minutes ago'
sudo crictl ps -a
~~~~

If the control plane runs as static Pods, kubelet and the container runtime on the node manage containers for the API server, scheduler, controller manager, and etcd. Inspect respective container logs and manifest files before changing anything.

For etcd, use a client configured with the cluster's exact endpoints and TLS material:

~~~~bash
etcdctl endpoint health --cluster
etcdctl endpoint status --cluster -w table
~~~~

etcd commands require matching certificates, CA, and endpoints; never copy commands with placeholder paths into production. If quorum is lost, stop membership edits and follow the tested disaster recovery runbook.

### Step 4: Recover in Order

1. Restore network paths, DNS, load balancers, or the API endpoint if those are the root cause.
2. If etcd retains quorum, recover the failed member per etcd procedures; do not restore snapshots over healthy state.
3. Restore the API server and verify `/readyz` succeeds.
4. Restore scheduler and controller manager; verify leader election and logs.
5. Restore cloud controller, CSI/CNI control components, and affected integrations.
6. Verify node leases, Node conditions, and Pod statuses resume updating.
7. Monitor controller reconciliation; do not trigger mass rollouts or batches immediately.

With managed Kubernetes, control plane recovery belongs to the provider. Cluster operators focus on checking endpoints, node/client connectivity, workload status, and incident advisories; never try to access or modify provider-managed etcd.

### Step 5: Verify State After Recovery

~~~~bash
# Find unscheduled and unready Pods
kubectl get pods -A --field-selector=status.phase=Pending
kubectl get pods -A -o wide

# Check rollouts, HPAs, and finite workloads
kubectl get deployments,statefulsets,daemonsets -A
kubectl get hpa,jobs,cronjobs -A

# Check Service endpoints and recent events
kubectl get endpointslices -A
kubectl get events -A --sort-by=.metadata.creationTimestamp
~~~~

Confirm endpoints no longer point to dead Pods, replacement Pods are Ready, Jobs/CronJobs do not spawn an overwhelming backlog, and volumes are not improperly double-attached. Check application metrics and dependencies before declaring full service recovery.

## 14. What Not to Do During a Control Plane Outage

- Do not bulk-delete Pods to "force Kubernetes to recreate them"; controllers may be down so replacements will not appear.
- Do not drain multiple nodes without confirming the API, PDBs, scheduler, and capacity are operational.
- Do not restart multiple nodes holding unique replicas or quorum members simultaneously.
- Do not restore etcd snapshots before confirming the cluster actually lost quorum and a disaster recovery decision has been made.
- Do not delete etcd data directories or alter membership arbitrarily.
- Do not force-detach/attach volumes when the old node might still be writing.
- Do not raise HPA `maxReplicas` when the scheduler or cluster autoscaler is down; that may only pile up Pending Pods.
- Do not backfill all CronJobs/Jobs at once when the API returns; inspect backlogs and cap concurrency.
- Do not treat Pod Running as proof that endpoints, databases, or applications are serving properly.
- Do not treat `kubectl get` failing as proof that workloads have stopped.

## 15. Symptom-Based Diagnosis

| Symptom | Possible Cause | Checks |
| --- | --- | --- |
| `kubectl` times out yet API backend is healthy from another network | DNS, VPN, firewall, routing, or private endpoint path | Test from multiple networks; inspect DNS/TLS/LB |
| API server not Ready | etcd latency/quorum, admission webhooks, API server saturation, or misconfiguration | `/readyz?verbose`, API server logs, etcd health, and webhook logs |
| API readable yet new Pods stay Pending | Scheduler stopped or no matching nodes found | Scheduler Pod/logs, Pod events, resource requests, and taints |
| Deployment short on replicas with no new Pods created | Controller manager/ReplicaSet controller stopped | Controller manager leader/logs and ReplicaSet events |
| Pod readiness changes yet Service still routes to old endpoints | EndpointSlice controller or dataplane out of sync | EndpointSlice conditions, kube-proxy/CNI logs, and Pod health |
| Node shows Unknown while apps on it still serve requests | Node lost API connectivity while data plane kept running | Node Lease, kubelet logs, network partition, and application |
| CronJobs miss schedules | CronJob controller/API outage or starting deadline | CronJob status/events, `startingDeadlineSeconds`, and missed schedules |
| Secret rotation does not reach Pods | Kubelet cannot reach API or app did not reload | Secret version, projected volume, kubelet logs, and credential validity |
| etcd endpoints lack quorum | Multiple members failed or network partition | Member health, peer connectivity, disk latency, and snapshot status |
| API recovers and cluster spawns many Pods/Jobs at once | Controller reconciling backlog or missed batch workloads | Pending/Active Pods, Job history, HPA, rate limits, and dependency capacity |

## 16. Scenario Example: API Server Disconnected for 20 Minutes

Suppose a cluster has three replicas of a stateless API, three nodes across three zones, and an external database. The API server endpoint disconnects for 20 minutes; nodes and the database remain healthy.

**During the outage:**

- The three existing API Pods continue handling requests while processes and networking remain healthy.
- Kubelet still restarts containers if a Pod process exits per its restart policy.
- If a Pod is deleted or a node fails, controllers cannot create replacement Pods via the API.
- EndpointSlices cannot update when readiness or Pod membership changes.
- HPA cannot update replica counts; CronJobs do not create scheduled Jobs.
- Operators cannot use `kubectl` to update Deployments or inspect cluster state through the API.

**When the API recovers:**

- Kubelet and controllers report state again; node leases update.
- Deployment/ReplicaSet controllers detect missing replicas and create replacement Pods.
- Scheduler places new Pods; CNI/CSI handle networking and volume setup.
- EndpointSlices and dataplanes refresh endpoints.
- CronJob controller handles missed schedules according to deadlines and missed schedule limits.

If no node or Pod failed during those 20 minutes, end users may notice no disruption beyond loss of management operations. If a node failed at the same time, the service could drop from three to two replicas or lower until the control plane recovers. Therefore, outage resilience depends on workload redundancy and failure domains, not solely on API server instance counts.

## 17. Common Misconceptions

- **Losing the API server means containers stop immediately:** false. Existing containers usually keep running via kubelet/runtime on nodes.
- **Losing the control plane still leaves all cluster features self-healing:** false. Controllers need the API to reconcile, create replacement Pods, and update endpoints.
- **Pod Running means the Pod still receives traffic:** not necessarily. Updated readiness may not reach EndpointSlices/dataplanes.
- **Stopping the scheduler stops running Pods:** false. The scheduler only places unassigned Pods; kubelet manages running Pods.
- **Stopping the controller manager also stops the API server:** false. The API server can still accept and store objects without controllers processing subsequent transitions.
- **One etcd member is enough in a three-member cluster:** false. Majority quorum is required; three members need two healthy members to commit.
- **Node Unknown means the node is powered off:** false. The node may still run workloads while disconnected from the control plane.
- **Network partitions are always safe for StatefulSets:** false. Stateful applications can hit split-brain or volume attach conflicts without quorum/fencing.
- **Service DNS always reflects latest endpoints during an API outage:** false. CoreDNS watches/caches and EndpointSlices can go stale.
- **HPA keeps scaling just because metrics-server still runs:** false. The controller needs to read metrics and write scale targets through the API.
- **Managed Kubernetes cannot experience control plane outages:** false. Providers manage the control plane, yet endpoints, network paths, and underlying dependencies can still fail.
- **Restoring etcd is the fastest fix when the API is slow:** false. Restoring can overwrite cluster state and lose data after the snapshot; use only when disaster recovery is confirmed necessary.

## Self-Check

**Scenario 1:** The API server is unreachable for 10 minutes, yet three API Pods keep serving. Why is this possible? Which operations will fail?

**Scenario 2:** The scheduler stops while the API server stays up. A Deployment scales from 3 to 5 replicas. What state appears and why?

**Scenario 3:** The controller manager stops while a Pod becomes NotReady. Why might a Service keep routing traffic to the stale endpoint?

**Scenario 4:** A node loses API connectivity while still writing to a database volume. The control plane creates a replacement Pod on another node. What risk must be prevented before both nodes operate simultaneously?

**Scenario 5:** A three-member etcd cluster loses two members. Why does restarting the API server repeatedly fail to restore state writes?

**Scenario 6:** A CronJob misses several schedules during an outage. When the API returns, should all missed runs execute concurrently? Which fields should be checked?

**Scenario 7:** The API endpoint is unreachable from an operator's laptop while nodes continue renewing Leases. What does this suggest about incident scope?

Answer Key:

1. Kubelet and the runtime on nodes still manage assigned containers; Service dataplanes can use previously loaded rules. However, API operations, scheduling, controller reconciliation, endpoint updates, and new scaling are disrupted.
2. The Deployment controller can create two new Pod objects, yet the scheduler assigns no nodes; they stay Pending without adding serving capacity.
3. The EndpointSlice controller cannot update objects when readiness changes; the dataplane continues using the last received endpoints.
4. Ensure the old node is fenced and the volume cannot suffer improper concurrent writes. Quorum, leader election, storage attachment, and fencing must be verified.
5. Three-member etcd requires two members for quorum. A single member cannot commit new state; restarting the API server cannot substitute for etcd quorum.
6. Do not backfill in bulk by default. Check `startingDeadlineSeconds`, missed schedules, `concurrencyPolicy`, backlog, idempotency, dependency capacity, and parallelism limits.
7. The fault likely lies on the network path from the laptop to the API endpoint—such as VPN, DNS, or firewall—while node-to-API connectivity remains intact. Test from multiple network vantage points.

Assess control plane outages by pinpointing the failing component and connection path, then separating administrative impact from the data plane's ongoing serving capability. Spare replicas, spread across failure domains, etcd quorum, restore-tested backups, and clear runbooks determine how safely a cluster sustains service and recovers.
