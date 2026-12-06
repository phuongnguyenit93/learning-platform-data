# Assessing Impact When the API, State Store, or Control Plane Nodes Fail

## 1. Looking Accurately at the Boundary Between Control Plane and Data Plane

A container orchestration cluster can continue running applications while part of the control plane is experiencing an outage. This happens because the control plane is responsible for accepting requests, persisting cluster state, and coordinating changes, while worker nodes and the container runtime execute workloads and forward traffic. The two sides are closely linked, yet they do not perform the same work.

In Kubernetes, the main control plane components include:

- **kube-apiserver:** the gateway to the Kubernetes API. It authenticates and authorizes requests, enforces admission policies, reads or writes API objects, and provides watch mechanisms so components can track changes.
- **etcd:** the distributed key-value store that persists cluster state, such as objects, configuration, and metadata. The API server uses etcd as its storage backend.
- **kube-scheduler:** watches unassigned Pods, evaluates resources and constraints, and selects a suitable node.
- **kube-controller-manager:** runs controllers that continuously reconcile current state toward desired state, such as the Deployment, ReplicaSet, Node, and EndpointSlice controllers.
- **cloud-controller-manager (if used):** integrates the cluster with infrastructure provider services, such as managing nodes, routes, or external load balancers.

On worker nodes, the kubelet tracks Pods assigned to its node, works with the container runtime to create and maintain containers, and reports status back to the API server. CNI provides network connectivity for Pods; CSI supports attaching and detaching volumes. Applications, containers, and inter-Pod data paths generally continue operating based on configurations already deployed on the node.

High-level flow:

```mermaid
flowchart TB
    U[Operators and API clients] --> LB[API endpoint / load balancer]
    LB --> API1[kube-apiserver 1]
    LB --> API2[kube-apiserver 2]
    API1 <--> ETCD[(etcd cluster)]
    API2 <--> ETCD
    API1 <--> S[kube-scheduler]
    API1 <--> C[kube-controller-manager]
    API1 <--> K1[kubelet on worker]
    API1 <--> K2[kubelet on worker]
    K1 --> R1[Container runtime and Pods]
    K2 --> R2[Container runtime and Pods]
    R1 <--> NET[Workload network / Service data path]
    R2 <--> NET
```

The diagram shows the API server as the communication hub for control components, etcd holding persistent state, and kubelets and runtimes executing workloads on nodes. The diagram is simplified: components also exchange watches, leases, events, and other APIs, and application traffic does not necessarily pass through the API server.

Therefore, when a control component fails, two separate questions must be answered: **can the cluster still coordinate new changes**, and **do running workloads continue serving traffic**? Answering one does not automatically determine the other.

## 2. Failure Types and Scope of Impact

| Failing Component | Direct Impact on Control Plane | Typical Impact on Running Workloads |
|---|---|---|
| kube-apiserver or API endpoint | Clients and components cannot reliably send/receive API calls; read, write, and watch operations are disrupted | Existing containers typically continue running; config changes, Pod creation, and status updates are delayed |
| etcd loses quorum or is unreachable | API server cannot reliably read/write persistent state; many API operations fail or time out | Running Pods and containers typically keep working; orchestration and self-healing dependent on control plane degrade |
| kube-scheduler | Newly created Pods are not assigned nodes; Pending Pod queue grows | Already-assigned Pods continue running; workloads not needing new Pods are lightly affected |
| kube-controller-manager | Reconciliation loops managed by controllers stop or slow down | Existing workloads may keep running, but replicas, rollouts, endpoints, node health, and self-healing may not update |
| Single control-plane node | Components hosted on that node are lost; impact depends on HA architecture and etcd placement | If healthy control-plane capacity remains and workers are independent, workloads typically keep running |
| Entire control plane | Cluster can no longer be managed via the API or reconciled | Data plane may continue running for some time, but the cluster loses orchestration and ability to react to changes |

The impacts in this table represent typical behavior rather than uniform guarantees across every cluster. Kubernetes version, topology, network setup, CNI, CSI, Service proxies, admission webhooks, and applications that depend on the API can alter the scope of impact.

## 3. When kube-apiserver or the API Endpoint Fails

kube-apiserver handles most administrative operations and acts as the communication hub between clients and control plane components. If the API endpoint is unreachable, operators may encounter timeouts, connection errors, or HTTP errors when running `kubectl`. Controllers and kubelets also cannot watch or post updates through the API normally.

**What usually keeps working:** running containers do not need to call the API server for every incoming request. Kubelets that already received Pod assignments can continue managing containers on their nodes. Network paths already programmed on nodes generally continue forwarding traffic. Services with existing endpoints and installed dataplane rules can keep serving.

**What is affected:** operators cannot reliably create or update objects; the scheduler cannot write Pod bindings; controllers cannot write reconciliation results; kubelets cannot update status and leases to the API. If a Pod fails during an API outage, replacement Pods may not be created promptly. If a node disconnects, the control plane cannot readily detect the new condition.

Failures can originate in several places: the API server process stopped, the load balancer has no healthy backends, misconfigured DNS, firewalls or routing blocking connections, expired certificates, API server CPU/memory exhaustion, hung admission webhooks, or the API server unable to reach etcd. Identify the failing point before restarting components en masse.

Useful signals:

- API endpoint refuses connections or returns 5xx/timeouts.
- Error rates increase, API latency spikes, or requests are rate-limited due to overload.
- `/readyz` reports one or more unready dependencies.
- Client components report watch errors, reconnects, or certificate validation failures.

One API server in an HA cluster can fail while other API servers keep serving. In that case, check the load balancer, health checks, and backend statuses. If only one backend is failing, remove it from the pool and restore it per operational procedures. If all backends fail, inspect shared dependencies such as etcd, networking, certificates, and host resources.

## 4. When etcd Loses Connectivity or Quorum

etcd stores the persistent state the Kubernetes API server needs to manage the cluster. etcd uses the Raft consensus mechanism: a change requires confirmation from a majority of members before committing. In a cluster of `N` members, the required votes are:

```text
quorum = floor(N / 2) + 1
```

Examples:

| etcd Members | Members Required for Quorum | Members That Can Be Lost While Retaining Quorum |
|---:|---:|---:|
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |

Thus, a three-member cluster can tolerate one member failing; if two members become unreachable, the cluster loses quorum. Adding members does not increase fault tolerance linearly: a five-member cluster tolerates losing at most two members, while a four-member cluster still needs three votes and tolerates losing only one member. Deployments typically choose odd member counts for better fault tolerance efficiency.

When etcd loses quorum, the API server cannot commit durable state changes. API operations needing state access may fail or time out; API server readiness is typically affected as dependency checks fail. Certain reads might still succeed under specific conditions, but do not assume the API is fully healthy or that returned data reflects the latest state.

**What usually keeps working:** Pods and containers already running on workers do not require etcd per request. Applications can continue handling traffic if networking, storage, and downstream dependencies remain healthy.

**What is affected:** any change requiring API persistence is blocked; controllers cannot maintain desired state; new updates about nodes, Pods, endpoints, or configuration cannot be reliably saved. Pod recovery after failures, rollouts, or autoscaling may stall.

Beyond losing members, etcd can degrade due to:

- High disk latency, full disks, or filesystem errors slowing write operations.
- Network partitions or high latency between members causing missed heartbeats and leader elections.
- Backend database exceeding quota or growing large, increasing processing time.
- CPU, memory, or I/O contention with other workloads.
- Expired peer/client certificates or mismatched TLS configuration.

Do not arbitrarily delete data files, remove members, or reinitialize etcd to resolve a quorum loss. Those actions can cause data loss or prevent remaining members from recovering a unified history. When quorum is lost, determine the exact state of members and follow a tested recovery procedure, typically based on a consistent snapshot.

## 5. When the Scheduler or Controller Manager Fails

The scheduler and controller manager are two distinct parts of the orchestration loop.

**The scheduler decides which node a Pod runs on.** When the scheduler stops, unassigned Pods remain Pending and cannot begin execution. Already-assigned Pods remain managed by the kubelet on their nodes and keep running. A Pending Pod may result from a failed scheduler, or from insufficient CPU/memory, node selectors, affinity, taint/toleration rules, volume constraints, or quotas. Never conclude the scheduler is broken solely from Pending Pod counts.

**The controller manager maintains desired relationships.** When the controller manager stops, the controllers it runs cannot continue reconciling. For example:

- Deployment and ReplicaSet controllers may stop creating or deleting replicas as requested.
- The Node controller cannot promptly process disconnected node states.
- The EndpointSlice controller may not update endpoints as Pods change.
- The Job controller stops creating or tracking Job Pods.
- The HPA controller cannot adjust replica counts based on metrics as expected.

Running Pods do not stop simply because the controller manager stops. However, if a Pod is deleted or a node fails, the system may not create replacements. Changes to Service discovery, Jobs, rollouts, or autoscaling may stall. Existing traffic may continue following prior endpoint configurations; stale endpoints may linger longer than expected if controllers stop updating them.

In HA setups, the scheduler and controller manager typically run multiple replicas using leader election so only one replica is active at a time. When the leader fails, another replica can acquire the lease after timeout and resume work. During handoff, reconciliation may pause or slow briefly. Check logs, leases, and API health before concluding all controllers are down.

## 6. When a Control-Plane Node Fails

A control-plane node is a server running one or more control components. Some clusters co-locate etcd with the API server on the same node (stacked etcd); others run a separate etcd cluster (external etcd). Thus, losing one machine may simultaneously take down an API server, scheduler, controller manager, and an etcd member, or only a subset of those components.

In an HA architecture, losing a single control-plane node does not necessarily take down the cluster. Remaining API servers can keep accepting requests; remaining scheduler and controller manager replicas can take over leadership; and etcd can continue if it retains quorum. However, redundancy is reduced and subsequent failures can cause broader disruption.

For example, with three control-plane nodes using stacked etcd:

- One node fails: the two remaining etcd members still form quorum; API servers on the two remaining nodes can keep serving.
- A second node fails before the first recovers: only one of three etcd members remains, lacking quorum; API operations depending on etcd are severely impacted.
- The failed node comes back online with stale etcd data or unstable networking: verify the member safely rejoined and the cluster stabilized before considering redundancy restored.

If a cluster has only a single control-plane node, losing that node typically eliminates all cluster management capability until the node recovers. Worker nodes and workloads may keep running, but no control plane is available to handle changes.

## 7. Assessing Impact by Timeframe and Operation Type

During an incident, categorizing operations helps avoid overestimating or overlooking risks.

| Operation | During API/etcd Disruption | During Scheduler Disruption | During Controller Manager Disruption |
|---|---|---|---|
| Requests to running containers | Usually continue if data paths and dependencies are healthy | Continue | Continue |
| Creating new Pods | Cannot complete if state cannot be persisted; Pods are not orchestrated | Pods remain Pending because no node is bound | Replica controller may not create Pods; created unscheduled Pods also remain unhandled |
| Failed Pod needing replacement | Observation and replacement creation may stall | Controller may create a Pod, but the new Pod stays unscheduled | Controller cannot create replacement Pods |
| Updating Deployment/rollout | API writes or reconciliation may fail | New Pods may remain Pending | Rollouts and replica adjustments may stop or slow |
| Updating endpoints | API/controllers cannot reliably update | Not a primary impact | EndpointSlice controller may stop updating |
| Autoscaling | Desired changes cannot be reliably saved or applied | Additional replicas may remain Pending | HPA controller may stop adjusting replicas |
| Observing node health | Kubelet cannot send reports/leases via API | Minimal direct relation | Node controller cannot process received reports |

This table helps ask specific operational questions: are existing requests still served; can new workloads be created; does failure replacement still work; and is displayed status still fresh? These are distinct degradation levels requiring different priorities.

## 8. Diagnostic Workflow When the Control Plane Has Issues

Start by scoping the impact. If only `kubectl` fails to connect, you cannot conclude the application has stopped running. Run checks from an independent network vantage point and test real requests to the application to separate management failures from serving failures.

### Step 1: Check the API Endpoint

```bash
# Check nodes via the Kubernetes API
kubectl get nodes -o wide

# Check API server readiness
kubectl get --raw='/readyz?verbose'

# Check API server liveness
kubectl get --raw='/livez?verbose'

# Check control plane Pods if the cluster deploys them in kube-system
kubectl get pods -n kube-system -o wide
```

If commands cannot reach the API, inspect DNS, load balancers, ports, routes, firewalls, certificates, and API server logs on control-plane nodes. In clusters using static Pods, you may need to inspect containers via the node runtime because the Kubernetes API may be unavailable.

### Step 2: Check etcd

On an etcd administration host, run `etcdctl` with the cluster's proper endpoints and TLS credentials:

```bash
# Check health of cluster endpoints
etcdctl endpoint health --cluster

# View member status and leader
etcdctl endpoint status --cluster -w table

# List members
etcdctl member list -w table
```

At the same time, inspect filesystem space, I/O latency, etcd logs, peer connectivity, certificates, and quota alerts. Never expose credentials or private key material in logs or shared channels.

### Step 3: Check Scheduler and Controller Manager

If the API is working, check control plane Pods/logs in `kube-system`, leader election leases, and events. If the API is down, inspect container or service logs directly on control-plane nodes. For the scheduler, review Pending Pods and scheduling reasons; for the controller manager, review reconciliation latency, watch errors, and work queues.

### Step 4: Check the Data Plane Separately

On worker nodes, check the kubelet, container runtime, container states, networking, and volumes. Test application endpoints directly along with dependencies such as DNS, databases, and message brokers. `Running` or `Ready` statuses are helpful indicators, yet should still be cross-checked against actual requests and business metrics.

Useful monitoring signals include:

- API server: request rate, error rate, latency, connection counts, and readiness status.
- etcd: leader changes, peer round-trip time, commit/apply latency, disk fsync latency, database size, and quota.
- Scheduler: unscheduled Pod counts, scheduling wait latency, retry counts, and reasons preventing scheduling.
- Controller manager: work queue depth, retry counts, reconciliation duration, and API call errors.
- Node: heartbeats/leases, kubelet status, disk space, CPU, memory, and runtime health.

## 9. Recovery and Reducing Recurrence Probability

Recovery order should move from foundational dependencies to orchestration components, then workload verification:

1. **Stabilize infrastructure and networking.** Verify DNS, routing, firewalls, system time, certificates, filesystems, and CPU/memory resources. Fix whatever prevents components from communicating.
2. **Restore etcd and quorum.** Determine which members hold valid data, which lost connectivity, and whether quorum exists. If quorum remains, restore the failed member via a controlled membership procedure. If quorum is lost, follow a tested snapshot restore procedure aligned with the running etcd version's documentation. Never arbitrarily delete member data or initialize members with inconsistent histories.
3. **Restore the API server.** Verify the API server connects to etcd, readiness passes, and the load balancer routes requests only to healthy backends.
4. **Restore scheduler and controller manager.** Verify leader election stabilizes, API watches succeed, and controllers resume reconciling. Watch Pending Pods, missing replicas, and stale endpoints.
5. **Verify workloads.** Verify Pods, Services, volumes, DNS, and business requests. Monitor rollouts, Ready/Available replica counts, and error rates before closing the incident.
6. **Review data and gaps.** Identify which API changes failed during the outage, which operations must be replayed, and whether any state drifted from authoritative configuration sources.

To reduce the impact of future failures, production clusters typically need multiple API servers behind a load-balanced endpoint; etcd with an appropriate member count distributed across failure domains; leader election for scheduler/controller manager; dedicated resources and I/O for control-plane nodes; and periodic etcd snapshot backups. Backups only have value when restore capability, restore duration, and acceptable data loss (RTO/RPO) have been tested.

Monitor early warning signs: expiring certificates, nearly full disks, etcd write latency, API errors, abnormal leader elections, and Pending Pod counts. Conducting controlled failure drills—such as losing a control-plane node or an etcd member—helps verify the HA topology actually survives failures as designed. After drills, restore full redundancy before running further tests.

## 10. Practical Scenario: Losing etcd Quorum in a Three-Node Control Plane

A cluster has three control-plane nodes, each running an API server and an etcd member. One etcd member loses connectivity due to a disk failure. The remaining two members still hold quorum, so the API continues operating, though redundancy is reduced. Later, a network incident disconnects the second member. Now only one of three members can participate in consensus, lacking quorum.

The impact can be assessed sequentially:

1. **Before losing quorum:** the API server can persist state; new workloads can still be created and scheduled. Alerts about the disconnected etcd member must be addressed promptly because part of the cluster's fault tolerance is already consumed.
2. **After losing quorum:** operations requiring state commits via etcd fail or time out; API readiness may fail. `kubectl apply`, rollouts, and controller reconciliation cannot function normally.
3. **While the control plane is degraded:** running Pods may keep handling requests. However, if another Pod or node fails, self-healing and endpoint updates are no longer guaranteed.
4. **During recovery:** fix the underlying network/disk issue and restore quorum according to exact member state. If quorum cannot be restored from existing members, execute a tested snapshot restore procedure. Afterward, verify the API, controllers, nodes, Pods, and live requests.

The takeaway from this scenario is that a cluster can continue serving traffic while having lost management capability. Traffic continuing to succeed does not prove the control plane is healthy; conversely, `kubectl` errors do not prove all containers have stopped. Both sides must be verified independently.

## 11. Self-Check

1. When `kube-apiserver` goes down for a few minutes, why can a running Pod continue handling requests?
2. How many members does a three-member etcd cluster need at minimum to maintain quorum? What happens if two members lose connectivity?
3. Does a stopped scheduler directly impact already-assigned Pods or unassigned Pods?
4. If the controller manager stops working, why might a deleted Pod not be replaced even though the Deployment still asks for full replicas?
5. Why should you test live requests alongside Pod status when assessing a control plane incident?

**Answer hints:** Already-running Pods are maintained by the kubelet and runtime on nodes; incoming requests do not require the API server per call. Three-member etcd requires two votes, so losing two members loses quorum. The scheduler primarily affects unassigned Pods; assigned Pods remain managed by the kubelet. The controller manager executes reconciliation loops, so when stopped, the replica controller cannot create replacement Pods. Pod status does not capture every network, storage, or business dependency error; live requests and application signals must also be verified.
