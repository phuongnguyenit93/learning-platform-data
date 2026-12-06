# Relationship of etcd Quorum to Reads, Writes, and Fault Tolerance

Kubernetes operates on the **desired state** principle: operators declare how many replicas a Deployment needs, where a Service routes, and how Pods are scheduled; the API Server persists the necessary changes and controllers continuously reconcile actual state. Behind this process, **etcd** is the distributed key-value store that persists Kubernetes state. If etcd lacks **quorum** (a majority of voting members), the cluster may still have running Pods yet lose the ability to write administrative state, elect a stable leader, or recover workloads normally.

This lesson belongs to the **Control Plane Operations** chapter of the Kubernetes module, connecting Pods, Deployments, Services, scheduling, RBAC, autoscaling, and troubleshooting to the etcd consensus problem. We examine why a three-member cluster tolerates one member failure, why adding a fourth member usually does not increase fault tolerance, and why the statement "when etcd loses quorum, all reads stop" must be qualified by **read type and desired consistency**.

## 1. Learning objectives

After this lesson, you will be able to:

1. Calculate quorum for a set of **voting members**, maximum tolerable failures, and the impact of member placement across AZs.
2. Explain the role of the Raft leader, log replication, and the conditions required for a write to commit.
3. Distinguish **writes**, **linearizable reads**, and **serializable reads** when the cluster is healthy, temporarily leaderless, or network-partitioned.
4. Relate etcd health to the behavior of the Kubernetes API Server, scheduler, controllers, HPA, and running Pods.
5. Inspect leader status, membership, latency, disk, network, and Raft metrics appropriately for self-managed or managed Kubernetes clusters.
6. Build safe operational procedures when a member is lost, quorum is lost, or etcd needs replacement/recovery.

## 2. Where does etcd sit in the control plane?

In typical Kubernetes deployments, the API Server is the component that accesses state data in etcd. The scheduler, controller manager, `kubectl`, GitOps, and operators interact with the **Kubernetes API** rather than writing keys directly in etcd. Changes are authenticated, authorized, processed by admission, and then persisted; controllers use list/watch to observe changes and run reconciliation loops.

```mermaid
flowchart LR
    User["kubectl / CI/CD / GitOps"] --> API["kube-apiserver<br/>authn, RBAC, admission"]
    Controller["scheduler / controller manager / operator"] <-->|"list, watch, update"| API
    API <-->|"KV requests"| Leader["etcd leader"]
    Leader <-->|"Raft log replication"| F1["etcd follower 1"]
    Leader <-->|"Raft log replication"| F2["etcd follower 2"]
    API -.-> Pods["Kubelet and workloads<br/>via the API"]
```

This diagram simplifies a three-voting-member etcd cluster. Real etcd clients may connect to multiple endpoints; followers can forward or communicate internally to serve eligible requests. **One etcd leader is not the same as a single API Server**. Kubernetes can run multiple API Servers while still sharing one etcd cluster, so adding more API Servers does not fix an etcd quorum failure.

Key distinctions:

- **etcd stores Kubernetes administrative state**, consisting of Kubernetes object data, not automatically business data inside Pod volumes.
- **kube-apiserver** handles the Kubernetes API, authentication/authorization, and coordination data access.
- **scheduler/controller manager** read desired state and create/update objects via the API; they do not replace etcd.
- **kubelet and running Pods** can continue executing for some time when API/etcd fail, but status updates, endpoints, scheduling, and automated recovery may be impacted.

### Etcd quorum is not application quorum

A three-Pod database StatefulSet or an application using its own leader election **does not automatically share etcd's quorum**. This lesson calculates majority for **etcd voting members**. If a system has its own database, queue, operator, or another control plane, each system requires separate analysis of its own consistency/HA rules.

## 3. Quorum formula and fault tolerance

With `N` being the number of **voting members** in the current membership configuration:

```text
Quorum (Q)           = floor(N / 2) + 1
Max failures (F)     = N - Q = floor((N - 1) / 2)
Quorum condition     = reachable voting members forming a majority >= Q
```

This is **consensus fault tolerance**; it does not guarantee that the API Server, DNS, storage, Pods, and applications still meet SLOs. Members whose processes are still running yet cannot communicate with a majority can also leave part of the cluster without quorum.

| Voting members N | Quorum Q | Max F member failures | If exactly F members are lost |
|---:|---:|---:|---|
| 1 | 1 | 0 | No voting-member redundancy |
| 2 | 2 | 0 | Losing one member loses majority |
| 3 | 2 | 1 | 2/3 remain, consensus can continue |
| 4 | 3 | 1 | 3/4 remain, fault tolerance still equals a 3-member cluster |
| 5 | 3 | 2 | 3/5 remain, consensus can continue |
| 6 | 4 | 2 | 4/6 remain, fault tolerance still equals a 5-member cluster |
| 7 | 4 | 3 | 4/7 remain, consensus can continue |

**Why are odd numbers usually chosen?** Both `N = 3` and `N = 4` tolerate only **one** failed member, while a four-member cluster requires an extra machine, disk, and Raft traffic. `N = 5` raises tolerance to **two**; `N = 6` adds no further tolerance. This is an availability and cost argument, **not** a claim that larger configurations are always faster or suitable for every infrastructure.

### Do not miscount members

- `N` is the number of **voting members** recorded in etcd's membership configuration, **not** the number of Kubernetes Nodes, visible `etcd` Pods, or endpoints in a load balancer.
- A **learner member**, if used in replacement/expansion workflows, follows the log but **does not have voting rights**; do not count learners in `N` or `Q` until promoted.
- A stopped voting member remains in the configuration and still counts toward `N` until removed from membership via a valid procedure. You cannot arbitrarily treat "currently alive machines" as the new denominator.
- For example, with three voting members A/B/C and A lost: `N` is still 3, `Q = 2`. B/C must be able to reach each other. If B is also lost, C alone does not automatically lower quorum to 1.

## 4. How does Raft help write data safely?

etcd uses **Raft consensus** to maintain a log of state changes. In steady state, one member acts as leader while the remaining voting members participate in consensus. A write is considered committed once the corresponding entry is stored/acknowledged by a **majority of voting members** under Raft rules; the leader then applies it and returns the result to the client.

```mermaid
sequenceDiagram
    participant K as kube-apiserver
    participant L as etcd leader A
    participant B as follower B
    participant C as follower C
    K->>L: Write object (Put/Txn)
    L->>B: Replicate Raft entry
    L->>C: Replicate Raft entry
    B-->>L: Acknowledge entry
    Note over L,B: Reached 2/3 voting members
    L-->>K: Write succeeds after commit
    C-->>L: Can catch up on log later
```

In a three-member cluster, leader A and follower B form a **2/3** majority, so follower C being slow or temporarily disconnected does not necessarily halt all writes. If A is lost, B and C must communicate to elect a new leader before continuing operations requiring consensus.

### Why is a majority required?

Any two majority sets of the same configuration must have **at least one overlapping member**. Because of this, two disconnected sides cannot both commit incompatible histories under the same Raft configuration. When a cluster partitions 2–1, the two-member side can continue; the one-member side cannot independently commit new data. This property prioritizes **consistency** over letting every network partition continue writing when split.

Example timeline:

```text
t0: A (leader), B, C communicate normally          => quorum 2/3
t1: A is lost; B and C can still communicate       => can elect new leader
t2: B becomes leader, C acknowledges new entries   => writes can continue
t3: C is also lost; only B remains active          => quorum lost
t4: Cannot commit new state updates                => API writes typically fail/wait
```

At `t2` there may be a **brief interruption during leader election**, even though total failures have not exceeded tolerance. At `t4`, increasing client timeouts or starting more API Servers will not allow B to commit alone. Either enough voting members must be restored, or a disaster recovery procedure must be executed if the majority is permanently lost.

## 5. Losing quorum affects writes and reads differently

The statement "when etcd loses quorum, it cannot read or write" is oversimplified. You must separate **writes**, **linearizable reads**, and **serializable reads**, and distinguish direct etcd API behavior from Kubernetes API Server responses.

### 5.1. Writes: require a majority to commit

`Put`, `Delete`, mutating transactions, and changes requiring Raft log entries **cannot commit safely without quorum**. A single member must not treat itself as a valid new cluster simply because peers are unreachable.

In Kubernetes, operations such as creating/editing Deployments, updating Pod status, changing ConfigMaps, renewing Leases, changing replicas, or recording Events can slow down, time out, or fail if the API Server cannot write through etcd. Controllers retrying does not create quorum.

### 5.2. Linearizable reads: prioritize seeing the latest committed data

A `linearizable` read guarantees in real-time order that if a write completed before the read began, the read will not return a state older than that write. etcd provides this read mode **by default** for normal KV Range requests; it requires confirming current consensus state and **depends on active quorum**.

If majority is lost or no stable leader exists, clients may encounter timeouts/`no leader` on linearizable requests. A follower holding a recent copy of data is **not enough** to guarantee by itself that the copy represents the latest cluster-committed state.

### 5.3. Serializable reads: can read local state, accepting staleness

etcd supports `serializable` reads for Range requests; these reads can be served from a **member's locally persisted state** without a new quorum confirmation round. Therefore, in some situations a member on the minority side of a network partition **can** serve serializable reads, but the result **may be stale** and does not prove the cluster can write or has a valid leader.

Do not treat this as a recovery mechanism for the Kubernetes API:

- Some clients, API Servers, and workflows require stronger semantics or depend on watch/reconcile.
- There is no guarantee every Kubernetes GET/LIST API request translates into a single direct `serializable` Range call to etcd; Kubernetes has its own caches, watches, and processing paths that vary by version.
- A stale read response can mislead operators or on-call engineers about replica counts, Leases, or leader assignments.
- **Do not** alter Kubernetes components' consistency read semantics just to make dashboards "show numbers" while quorum is lost.

| etcd state | Writes requiring consensus | Linearizable reads | Serializable reads on reachable member |
|---|---|---|---|
 Has quorum, stable leader | Succeed unless other errors occur | Can be served with freshness guarantees | Can be served, though potentially less fresh than quorum |
 Temporary leader loss, majority reachable | May pause/briefly time out until leader elected | May slow down/time out waiting for leader | Can read locally depending on member state |
 Quorum lost due to partition or multiple voting member failures | Cannot commit new writes | Cannot guarantee latest read via consensus | **May** read locally/stale; does not guarantee apps or Kubernetes API remain usable |
 No reachable members | No | No | No |

### 5.4. Watches and caches do not mean recovery

etcd Watch streams changes by revision; when disconnected or unhealthy, watches may stop receiving new events. The API Server uses a watch cache to optimize many Kubernetes read paths. Thus, a dashboard still showing old objects or a Pod still running **does not prove** etcd has a leader/quorum and can accept updates.

When verifying recovery, check **consistent reads and valid write capability** at the appropriate layer, controller reconciliation results, and application health; avoid generating heavy test load while the control plane is still unstable.

## 6. Network partitions: which side continues?

Losing quorum does not require machines to power off. Network breaks between peers can also split the cluster into groups that cannot see one another. With three voting members A/B/C:

```mermaid
flowchart LR
    subgraph P1["Partition 1: 2 voting members"]
      A["A"] <--> B["B"]
    end
    subgraph P2["Partition 2: 1 voting member"]
      C["C"]
    end
    P1 ~~~ P2
```

Side A/B has **2/3**, can continue consensus, and can elect a leader if needed. Side C has only **1/3**, cannot commit new writes, and cannot guarantee up-to-date linearizable reads. If the old leader was on C, it steps down when it loses quorum; side A/B can elect a new leader. When the network heals, C can resynchronize its log with the majority side.

In a four-member cluster partitioned `2–2`, **neither side reaches the 3/4 quorum**; as a result, neither side can write. In a five-member cluster partitioned `3–2`, only the 3-member side can write. An odd number of voting members avoids an even two-way split on a single bipartition, though availability still depends on actual communication among the majority.

**Never create two "active leaders" by booting each half as a separate new cluster.** Membership/restore intervention without fencing risks creating two Kubernetes histories that cannot merge automatically, causing state conflicts and corrupting orchestration data.

## 7. Availability Zone fault tolerance depends on member placement

Member-level fault tolerance is necessary but **not equivalent** to how many AZs can be lost. Count the voting members placed in each failure domain.

| Voting members config | AZ placement | Quorum | Loss of largest AZ | Retains quorum? |
|---|---|---:|---|---|
 3 | AZ-a: 1, AZ-b: 1, AZ-c: 1 | 2 | Loses 1 member | **Yes**, 2/3 remain |
 3 | AZ-a: 2, AZ-b: 1 | 2 | Loses AZ-a (2 members) | **No**, 1/3 remain |
 5 | AZ-a: 2, AZ-b: 2, AZ-c: 1 | 3 | Loses AZ-a or AZ-b (2 members) | **Yes**, 3/5 remain |
 5 | AZ-a: 3, AZ-b: 1, AZ-c: 1 | 3 | Loses AZ-a (3 members) | **No**, 2/5 remain |
 4 | AZ-a: 2, AZ-b: 2 | 3 | Loses one AZ (2 members) | **No**, 2/4 remain |

In self-managed clusters, etcd is typically deployed **stacked** (etcd on the same Node as control-plane components) or **external** (etcd members separated from control-plane Nodes). Both topologies must account for failure domains, disks, networking, and upgrades. A multi-AZ Kubernetes cluster with **worker Nodes across three zones** but all etcd voting members in one zone still has a single point of failure at the state storage layer.

Spanning etcd across distant **regions** increases Raft latency and sensitivity to packet loss because a majority must communicate over the network. Cross-region placement may mitigate certain infrastructure failures yet increases commit latency and the risk of leader elections caused by slow links. If the goal is DR for losing an entire region, consider **independent Kubernetes clusters per region** with a data recovery strategy rather than stretching an etcd cluster with unmeasured latency.

### Quorum alone is not enough for application HA

Even with 2/3 quorum intact, the control plane can still degrade if an API Server Node is lost, an admission webhook fails, etcd disk saturates, a load balancer cannot reach healthy API Servers, or resources are starved. Monitor the entire path: Kubernetes API → controllers → scheduling → kubelet → Service and application.

## 8. How does losing quorum concretely impact Kubernetes?

| Component/operation | When etcd cannot write state | What operators may observe |
|---|---|---|
 `kubectl apply`/PATCH/DELETE | Changes requiring commit may time out or fail | `context deadline exceeded`, `etcdserver: no leader`, HTTP 5xx |
 Deployment/ReplicaSet controller | Cannot persist status updates or create replacement Pods via API | Desired/available replicas diverge for long periods, rollouts stall |
 Scheduler | Cannot write new Pod bindings/assignments | Pods Pending, Nodes unassigned, scheduling fails to complete |
 HPA | Cannot update `scale` or corresponding status | Desired replicas not applied despite high metrics |
 Kubelet/Node status | Status/Leases may fail to persist | Stale Node readiness/Leases; API status untrustworthy |
 Service/EndpointSlice | Controllers cannot update endpoints for new Pods | Some existing traffic paths still work, new endpoints do not appear |
 RBAC/admission/resource config | Cannot commit policy or object updates | Creating/editing Roles, ConfigMaps, Secrets, and webhook configs fails |
 Already-running Pods/containers | Do not depend on etcd writes for every CPU instruction | **May continue serving**, though administration and self-healing are limited |

Note: the Kubernetes API can return different errors depending on version, gateway, admission, timeouts, and caching layers. A successful `kubectl get` while `kubectl apply` fails **is not enough to conclude the whole API is healthy or quorum is intact**. Conversely, a client request timeout does not by itself prove quorum loss: distinguish DNS, API Server, network, APF, webhooks, etcd, and authorization errors.

### Is application data automatically lost when etcd loses quorum?

No, you cannot conclude that. etcd stores **control-plane state**; a PVC containing application data is managed by its own storage backend. Losing etcd quorum can prevent Kubernetes from updating PVC/PV, controller, or Pod objects, but **does not mean volume data is immediately deleted**. The major risks lie in recklessly restoring an old snapshot, unsafely altering membership, or controllers/applications acting on stale state after recovery.

## 9. Before intervening: identify cluster type and operational authority

Investigation paths differ by deployment model:

- **Managed Kubernetes:** the provider may hide etcd Pods/endpoints and disallow reading membership or logs directly. Use control-plane metrics, audit/logs, service health, and platform support channels. Do not assume "the cluster has no etcd" just because `kubectl -n kube-system get pods` does not list it.
- **kubeadm/self-managed with stacked etcd:** etcd may appear as a static Pod/mirror Pod on control-plane Nodes, or be inspected via services/kubelet/journal on authorized hosts. If the API fails, `kubectl` may not run, so an independent Node/control-plane management path is required.
- **External etcd:** membership, peer addresses, and access credentials may live outside Kubernetes namespaces; inspect endpoints according to the etcd system's runbook.

Do not assume you can SSH into control-plane Nodes or use etcd client certificates. etcd access certificates/keys are highly sensitive because the store can contain Kubernetes Secrets and cluster-wide configuration. Never paste keys, tokens, or snapshots into chat, tickets, or uncontrolled stdout.

### Lightweight checks from the Kubernetes API

```bash
# Run from an authorized environment; set timeouts to avoid hanging indefinitely.
kubectl config current-context
kubectl --request-timeout=8s get --raw='/readyz?verbose'
kubectl --request-timeout=8s get namespace default

# Reference only if the environment deploys etcd as mirror Pods in kube-system.
kubectl -n kube-system get pods -l component=etcd -o wide
kubectl -n kube-system get pods -l component=kube-apiserver -o wide
```

The API Server's `/readyz` may include etcd-related checks, but `readyz` is an **API Server health signal**, not a substitute for verifying membership/quorum via metrics and member status. `kubectl` can also fail due to API endpoint loss even when etcd quorum is completely healthy.

## 10. Observing etcd directly when authorized

In self-managed environments, administrators can run `etcdctl` from a location with connectivity to the endpoints. Client addresses commonly use port **2379**, while Raft peer communication commonly uses **2380**; neither is guaranteed for every cluster. The client → etcd network path differs from peer → peer: a client reaching 2379 does not prove members can reach each other on 2380.

The examples below use placeholders and require valid TLS credentials in a secured shell environment. Do not copy/paste into a cluster without verifying endpoints, certificate paths, and permissions:

```bash
# View endpoint status, leader, term, index, and DB size.
etcdctl \
  --endpoints=https://<etcd-endpoint-a>:2379,https://<etcd-endpoint-b>:2379 \
  --cacert=<ca-cert-path> \
  --cert=<client-cert-path> \
  --key=<client-key-path> \
  endpoint status --write-out=table

# Check membership from a reachable cluster endpoint.
etcdctl \
  --endpoints=https://<etcd-endpoint-a>:2379 \
  --cacert=<ca-cert-path> \
  --cert=<client-cert-path> \
  --key=<client-key-path> \
  member list --write-out=table

# Health check may perform an internal proposal/write test,
# so run intentionally only when quorum verification is needed.
etcdctl \
  --endpoints=https://<etcd-endpoint-a>:2379,https://<etcd-endpoint-b>:2379 \
  --cacert=<ca-cert-path> \
  --cert=<client-cert-path> \
  --key=<client-key-path> \
  endpoint health --write-out=table
```

`<etcd-endpoint-a>`, `<ca-cert-path>`, etc. are placeholders that must be replaced with real configuration; the shell will not interpret them as valid arguments if left verbatim. When handling sensitive data, avoid exposing credential paths or secrets in terminal history/logs. In multi-endpoint environments, inspect **every member** and cluster-acknowledged membership rather than a single load balancer that could hide a failing member.

### Interpreting the output

| Field/signal | Meaning | Caution |
|---|---|---|
 `IS LEADER` | Whether the endpoint currently holds the leader role | A local leader does not prove majority remains during a network partition |
 `RAFT TERM` | Raft term epoch | Continuously rising terms with leader changes indicate instability |
 `RAFT INDEX` / `RAFT APPLIED INDEX` | Log progress and log application | Persistent lag must be evaluated alongside load and latency |
 `DB SIZE` | Backend DB size on the member | Do not assume quota/disk exhaustion alone; check filesystem and metrics |
 `member list` | Voting/learner members in the configuration | Unreachable members may still remain in membership |
 `endpoint health` | Checks serving capability per health-endpoint semantics | Not proof of zero errors, and may trigger a Raft proposal check |

**Never** run `member remove`, `member add`, `force-new-cluster`, delete data directories, restore, or alter election timeouts before accurately confirming topology and quorum state. Those operations can worsen an incident.

## 11. Metrics to monitor

Direct metrics from etcd and kube-apiserver connect Raft-layer symptoms to the Kubernetes API. Metric names, labels, and accessibility depend on etcd version, platform, scrape setup, and operational permissions.

| Example metric | What to read | How to use |
|---|---|---|
 `etcd_server_has_leader` | Whether a member sees a leader (0/1) | Inspect **per member** to detect leader loss or partitions |
 `etcd_server_is_leader` | Whether a member holds leadership | Track leadership and abnormal changes |
 `etcd_server_leader_changes_seen_total` | Counter of leader changes observed by a member | Continuous increases suggest network/disk/CPU/timeout instability |
 `etcd_server_proposals_pending` | Number of Raft proposals waiting to be processed | Sustained growth often accompanies consensus/disk bottlenecks |
 `etcd_server_proposals_failed_total` | Count of failed proposals | Correlate with logs and leader/quorum status |
 `etcd_disk_wal_fsync_duration_seconds_bucket` | Histogram of WAL sync latency | Diagnose disk latency |
 `etcd_disk_backend_commit_duration_seconds_bucket` | Histogram of backend commit latency | Diagnose backend I/O |
 `etcd_network_peer_round_trip_time_seconds_bucket` | Peer ↔ peer network latency if exposed | Locate slow or jittery peer paths/zones |
 `apiserver_request_total` | API Server requests by verb/code/resource | Check impact on API writes |
 `apiserver_request_duration_seconds_bucket` | API request latency | Detect p95/p99 spikes by verb/resource |
 `etcd_request_duration_seconds_bucket` | Latency of etcd operations seen by API Server | Link API slowdown to storage/etcd |

Query metrics with PromQL where Prometheus scrapes these endpoints, for example:

```promql
# etcd endpoints that do not see a leader.
etcd_server_has_leader == 0
```

```promql
# Rate of leader changes observed per endpoint over 10 minutes.
rate(etcd_server_leader_changes_seen_total[10m])
```

```promql
# p99 WAL fsync latency, in seconds.
histogram_quantile(
  0.99,
  sum by (instance, le) (
    rate(etcd_disk_wal_fsync_duration_seconds_bucket[5m])
  )
)
```

```promql
# p99 API Server interaction duration with etcd by operation.
histogram_quantile(
  0.99,
  sum by (operation, le) (
    rate(etcd_request_duration_seconds_bucket[5m])
  )
)
```

If a series is missing in Prometheus, check scrape targets, labels, and versions before concluding "the value is 0." `etcd_server_has_leader == 0` on **one member** signals that member sees no leader; it is insufficient to count live voting members or conclude the whole cluster lost quorum. Monitoring reachability may differ from Raft **peer-to-peer** connectivity; cross-check `member list`, logs, and actual topology.

### Meaningful alerting

An alert suite should distinguish:

- **Leader loss / repeated leader changes** across members over a sustained window.
- **Quorum margin** derived from membership and actual peer connectivity, not merely the count of Prometheus-scraped endpoints.
- **Elevated disk fsync/backend commit latency** alongside `proposals_pending` and API write latency.
- **API write failures/latency**, controller reconciliation lag, and stalled rollouts/Pod scheduling.
- **Loss of observability**, such as missing scrape targets, so "no error metrics" is not mistaken for a healthy system.

Urgent alerts should align with **administrative and application-serving capability**. Losing one follower briefly in a 3-member cluster may not halt API writes yet, but it drops redundancy from one fault to **zero redundancy**; that is a signal to act early rather than waiting for a second member failure.

## 12. Runbook when quorum loss is suspected

This runbook focuses on **investigation and decision-making**; membership changes, restores, and data operations are privileged tasks requiring platform-specific runbooks.

### Step A — confirm scope of impact

1. Record the start time, count of failing API requests, affected verbs/resources, and whether `kubectl apply`/GitOps/controllers still function.
2. Check user-facing services: ingress success rate, latency, Ready/Available Pod counts, and business data access.
3. Separate **API endpoint/LB**, **admission webhook**, **APF 429**, and **etcd** errors using error messages, metrics, and logs; do not attribute every `context deadline exceeded` to quorum.
4. Avoid running repeated `kubectl get all -A` loops or concurrent write tests while the API is overloaded.

### Step B — map actual quorum

1. Identify **N voting members** from membership, noting any learners.
2. Calculate `Q = floor(N/2)+1`; determine how many voting members can currently communicate with each other.
3. Cross-check Nodes, AZs, regions, peer URLs, TLS, network partitions, and disks.
4. Inspect logs for `no leader`, `leader changed`, `request timed out`, `failed to commit proposal`, and Raft/disk metrics.
5. Determine whether the failure is **transient** (network/Node reboot) or involves **permanently lost** members (dead disk, wiped data).

### Step C — choose the recovery branch

```mermaid
flowchart TD
    A["API writes failing, suspect etcd quorum"] --> B["Inspect membership and<br/>health of each voting member"]
    B --> C{"Can a majority still<br/>communicate with each other?"}
    C -->|"Yes"| D["Fix failing member, peer network,<br/>TLS, disk, and leader instability"]
    D --> E["Maintain quorum during every controlled<br/>replacement/upgrade step"]
    C -->|"No"| F{"Can enough existing<br/>members be recovered?"}
    F -->|"Yes"| G["Restore Node/network/disk<br/>to re-establish majority"]
    F -->|"No; permanent majority loss"| H["Trigger disaster recovery runbook<br/>snapshot/restore and fencing"]
    E --> I["Verify etcd and API writes,<br/>controller reconcile, services"]
    G --> I
    H --> I
```

**Quorum intact:** prioritize recovering the failed follower while keeping the majority running. If a member is permanently lost, replace it via a controlled membership procedure—often adding a learner and promoting only after it catches up on the log when supported by version/configuration. Never stop or replace multiple voting members at once.

**Quorum lost, members not permanently lost:** restore network paths or restart failed members per the runbook to re-establish majority. Once connectivity returns, etcd can elect a leader and synchronize logs **without restoring from backup**.

**Permanent majority loss:** the cluster cannot reconfigure membership through normal consensus. This is a **disaster recovery** scenario: identify a trusted snapshot/data source, fence/isolate old members, and recover under an approved procedure. Never spin up a new cluster on the minority side while old members might still return.

### Step D — verify recovery across layers

- etcd has the expected membership, a stable leader, and reachable required voting members.
- Consistent writes/reads succeed (per platform procedure); `etcdctl endpoint health`/metrics and logs show no persistent errors.
- Kubernetes API Server restores safe read and write operations; `readyz` is healthy and latency/error rates return to baseline.
- Scheduler and controllers catch up: Pending Pods get scheduled, Deployments reach `availableReplicas`, and HPA/operators resume updates.
- Services serve real requests, and dependencies and application data remain accurate; if a snapshot was restored, audit Kubernetes changes made after the snapshot and any lingering side effects.

## 13. Membership operations and protecting fault tolerance

### 13.1. Adding a member does not always help

Suppose a three-voting-member cluster A/B/C has lost C, while A/B can still communicate. Currently `N = 3`, `Q = 2`: **barely meeting quorum**. If you directly change the configuration to four voting members and the new member fails to start or connect, `Q` rises to **3**, potentially dropping the cluster from a working 2/3 to **2/4 without quorum**.

Adding a **learner** to sync logs before promoting is therefore a helpful safeguard during replacements when supported. However, every membership change must follow version-specific runbooks and current health; never run `member add` casually from a shortened cheat sheet. Whether to remove the failed member first or add a new member depends on safety/quorum conditions and the system's reconfiguration method.

### 13.2. Upgrades and maintenance

The goal is to **preserve quorum at every step**:

- Check leader, voting members, backup status, and fault-tolerance margin before starting.
- Never upgrade or restart multiple voting members concurrently beyond fault tolerance.
- Consider postponing maintenance if a 3-member cluster has already lost one member; there is zero margin for another failure.
- Verify each member after its step: properly joined cluster, caught up on Raft log, stable latency.
- Do not use autoscaling groups to resize etcd members dynamically like stateless workloads; member configuration must be managed deliberately.

More members can raise fault tolerance but increase peer replication fanout, network/disk overhead, and operational complexity. Choose member count based on actual risk and latency—typically **3 or 5 voting members**—rather than optimizing for "more is always better."

### 13.3. Backups, snapshots, and disaster recovery

Quorum protects consistency against member failures and partitions, but **it does not replace backups**. An accidental API deletion, a valid write of a broken configuration, or permanent majority loss requires a data recovery strategy.

- Take periodic snapshots, store them independently of the failure domains being protected against, and enforce encryption and access controls.
- Verify **actual restore capability** in an isolated environment; record etcd version, revision, hash, and Kubernetes API dependencies.
- Define **RPO/RTO**: maximum acceptable administrative data loss window and target control plane recovery time.
- With modern etcd v3, use `etcdutl` per version-accurate documentation to restore snapshots; do not assume `etcdctl snapshot restore` remains the standard procedure everywhere.
- After a restore, account for **revisions/compaction/watch caches/informers** and Kubernetes state rolling back to an earlier point. Controllers may hold stale cached state; recovery must be coordinated across the entire control plane.
- **Fence/isolate** old members before using restored data to prevent two independent etcd clusters from serving the cluster/applications simultaneously.

Etcd snapshots can contain Kubernetes Secrets and highly sensitive operational data. Apply control-plane-grade security controls even when Kubernetes-layer encryption at rest is enabled.

## 14. Practical reasoning scenarios

### Scenario A — three-member cluster loses one follower

**State:** A leader, B follower, and C follower. C suffers disk failure and stops.

**Calculation:** `N = 3`, `Q = 2`, A/B can communicate ⇒ **quorum remains**. Kubernetes API writes can continue, though capacity and latency may be affected. The cluster now has no redundancy against losing another member.

**Action:** repair or replace C via a safe runbook; monitor `has_leader`, proposals, disk metrics, and API latency. Do not restart A and B simultaneously to "refresh" them.

### Scenario B — leader dies, two followers still communicate

**State:** Leader A loses power; B and C remain healthy.

**Calculation:** B/C form a 2/3 majority and can elect a new leader. During election, clients may see timeouts or `no leader`; once elected, writes and linearizable reads can recover.

**Action:** inspect leader election duration, term, and peer network; distinguish a **transient disruption** from permanent quorum loss.

### Scenario C — network splits 1–2

**State:** A is isolated from B/C. An API Server that can only reach A may fail, even though B/C hold quorum.

**Calculation:** A has 1/3 ⇒ cannot write; B/C have 2/3 ⇒ can still write. **Whether an API Server can reach the majority side** becomes the practical condition for administering the cluster.

**Action:** fix routing and TLS/peer networking properly, inspect API endpoint load balancers and client endpoints; never promote A into a standalone cluster.

### Scenario D — five-member cluster loses two members

**State:** `N = 5`, two members lost, three remaining members have good connectivity.

**Calculation:** `Q = 3` ⇒ quorum intact, yet **zero redundancy remains**; losing a third member blocks commits. Do not perform ad-hoc membership changes while on the safety boundary.

**Action:** prioritize recovering/replacing members one by one, preserve log/consensus state, monitor network and disk, and avoid parallel maintenance.

### Scenario E — `kubectl get` succeeds while `kubectl apply` times out

**State:** On-call engineer sees some GETs return while POST/PATCH requests fail to complete.

**Analysis:** The API Server might be serving a read path from cache, or a member might allow stale serializable reads; **alternatively**, writes might be blocked by an admission webhook, APF, or another storage error. Two commands alone cannot prove "quorum is lost."

**Action:** inspect actual errors, `readyz`, API/etcd metrics, membership, and leader status. Especially avoid making risky data edits based on stale GET results.

### Scenario F — multi-AZ cluster with skewed member placement

**State:** A five-voting-member cluster placed `3–1–1` across three AZs.

**Calculation:** `Q = 3`. Losing the AZ with three members ⇒ only 2/5 remain and quorum is lost; having five members **does not guarantee surviving any single AZ loss**.

**Action:** redesign placement/failure domains through a quorum-preserving member migration plan; consider `2–2–1` or another suitable layout alongside control plane HA and networking.

## 15. Non-destructive thinking exercises

### Exercise 1 — fill in quorum

| N voting members | Required Q? | Max member losses? |
|---:|---:|---:|
| 3 | ? | ? |
| 4 | ? | ? |
| 5 | ? | ? |
| 7 | ? | ? |

**Answer:** `N = 3 → Q = 2, F = 1`; `N = 4 → Q = 3, F = 1`; `N = 5 → Q = 3, F = 2`; `N = 7 → Q = 4, F = 3`.

### Exercise 2 — does a learner increase quorum?

A cluster has three voting members A/B/C and adds learner D. What is the current quorum?  
**Answer:** Still **2/3 voting members** because D has not been promoted yet. Once D is promoted to a voting member, `N = 4`, `Q = 3`; this changes the consensus requirement and requires a safe plan.

### Exercise 3 — network analysis

A five-voting-member cluster splits into two groups, A/B and C/D/E, that cannot communicate with each other. Which side can commit?  
**Answer:** Group C/D/E has 3/5 ⇒ sufficient quorum; A/B has only 2/5 ⇒ cannot commit. A serializable read on an A/B member **might** return local data, but does not prove freshness and does not restore write capability.

### Exercise 4 — blast radius assessment

A Kubernetes cluster has three API Servers spread across three AZs, but only **one** etcd voting member. What happens if the AZ hosting etcd is lost?  
**Answer:** No etcd remains to persist API state. Three API Servers do not create additional voting members; automated scheduling/rollouts will fail to operate. Existing Pods may keep running. HA must be designed at **etcd**, not just at the API Server.

### Exercise 5 — draft a runbook using safe read-only checks

In an authorized self-managed lab, collect:

1. Voting and learner membership.
2. Leader/term and endpoint health.
3. Disk/network latency, pending proposals, and API request errors.
4. Member distribution across Nodes/AZs.
5. Plan to preserve quorum during single-member maintenance.

You do not need to shut down members, delete etcd Pods, alter membership, or induce real quorum loss in production to complete this exercise. You may use a **tabletop exercise** with hypothetical scenarios and historical metrics.

## 16. Common misconceptions

| Misconception | Reality |
|---|---|
 "Having three Kubernetes API Servers gives a 2/3 etcd quorum." | Quorum is based on **etcd voting members**, not API Server count. |
 "A four-member etcd cluster tolerates two failures because it has four machines." | Quorum is 3/4 ⇒ tolerates only one failure. |
 "Seeing two Running etcd Pods in a three-member cluster guarantees writes work." | Requires **valid voting membership, peer connectivity, a leader, and healthy storage**, not just Pod phase. |
 "One surviving member can automatically lower quorum to 1." | No; configuration/quorum does not automatically shrink when other members are lost. |
 "When quorum is lost, not a single byte can be read." | Linearizable reads cannot be guaranteed; local serializable reads **may** serve stale data in some cases. |
 "Reading from a minority member means the data is up to date." | False; local reads can be stale and do not prove consensus. |
 "API GET working means etcd is healthy." | The API has caches/other paths; cross-check write capability and metrics. |
 "Running Pods prove the control plane is healthy." | Existing Pods can keep serving even when reconciliation is paralyzed. |
 "Adding a fourth member helps a 3-member cluster tolerate more failures." | Both 3 and 4 tolerate only one failure; it increases quorum from 2 to 3. |
 "One member per AZ means the whole system is HA." | API Servers, LB, network, storage, Node capacity, and other dependencies still matter. |
 "Backups aren't needed because etcd replicates." | Consensus does not protect against accidental deletion or permanent majority loss. |
 "Restoring an old snapshot only affects harmless metadata." | Snapshots hold Kubernetes state, Secrets/Leases, and revisions; restores carry significant risk. |

## 17. Operational takeaways

- For `N` **voting members**, `quorum = floor(N/2) + 1`; tolerable member failures equal `floor((N-1)/2)`.
- **Writes** and **linearizable reads** depend on maintaining Raft majority/leadership; **serializable reads** may serve stale local data without restoring consensus.
- Under a network partition, the **majority** side can proceed; the **minority** side cannot independently commit a new history. Never skip fencing during disaster recovery.
- To survive AZ failures, spread **voting members** across failure domains, measure peer latency, and protect HA of the API Server, network, disks, and dependent workloads.
- In Kubernetes, **Pods running** and **the control plane being able to update state** are two distinct capabilities; verify both during incidents.
- During maintenance or recovery, prioritize **preserving quorum**, **verifying membership**, **protecting snapshots**, and following an approved runbook.

### Official references

- [etcd — FAQ: quorum, odd member counts, and fault tolerance](https://etcd.io/docs/v3.6/faq/)
- [etcd — API guarantees: linearizable and serializable reads](https://etcd.io/docs/v3.6/learning/api_guarantees/)
- [etcd — Failure modes: leader, member, and network partition](https://etcd.io/docs/v3.6/op-guide/failures/)
- [etcd — Disaster recovery](https://etcd.io/docs/v3.6/op-guide/recovery/)
- [Kubernetes — Operating etcd clusters](https://kubernetes.io/docs/tasks/administer-cluster/configure-upgrade-etcd/)
