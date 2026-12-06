# Cluster Loss of Majority, Internal DNS Errors, and Replicas Falling Behind

## Learning Objectives

A three-node RabbitMQ cluster reports three `Running` Pods, yet publishers occasionally time out, consumers stop receiving messages on several queues, and the logs contain `leader election`, `nodedown`, or `epmd error: nxdomain`. After the network is restored, the service remains slow because one follower is still downloading the Raft log. These are symptoms that may be related, but they are **not synonymous**.

This lesson belongs to the **Troubleshooting** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. The content connects exchanges/queues/bindings/routing, Java Client/Spring AMQP, publisher confirms, consumer acknowledgements, retry/DLX, quorum queues, security, capacity, and Kubernetes/VM cluster operations.

Upon completing this lesson, you can:

1. Separate the three failure layers: **RabbitMQ node connectivity**, **Raft majority/leader availability**, and **replica catch-up lag**.
2. Calculate majority for quorum queues and understand that **an N-node cluster does not guarantee that a queue has N members**.
3. Distinguish between losing a leader during an election window, genuinely losing majority, and having a slow follower while the majority remains operational.
4. Read `rabbitmq-diagnostics cluster_status`, `rabbitmq-queues quorum_status`, `check_if_node_is_quorum_critical`, and Kubernetes `RabbitmqCluster.status.quorumStatus`.
5. Inspect internal DNS, StatefulSet/headless Service, EndpointSlice, CoreDNS, node names, Erlang cookie, EPMD `4369`, and distribution `25672`.
6. Understand the impact of replica lag caused by network, disk IOPS, CPU/GC, WAL/segments, Khepri metadata, and quorum queue leader placement.
7. Recover an isolated node **without** using `force_reset`, deleting PVCs, or forcing a minority to accept writes.
8. Write Java/Spring Boot producers/consumers with publisher confirms, manual ACK, outbox/inbox, and idempotent reconnect/retry.
9. Build dashboards/alerts for cluster, quorum, network, and recovery SLOs; practice fault injection on a three-node lab.
10. Make safe maintenance/rollback decisions with PDBs, quorum-critical checks, and business event completeness verification.

> **Scope and Safety:** Actions that create network partitions, block DNS, shut down Pods, or throttle disk in this lesson are **strictly for an isolated lab cluster** with test data copies and a verified recovery plan. In production, start with **read-only** commands and investigate the current state. Do not delete Raft logs, do not run `rabbitmqctl reset`/`force_reset`, do not delete PVCs, and do not force-delete quorum-critical Pods as a "quick fix." RabbitMQ 4.3 introduces several major changes compared to 4.1/4.2; when operating, read documentation for the **exact version**.

## 1. Three Failure Layers: Do Not Conflate Them

Separate signals into three layers:

| Layer | Question | Typical Symptoms | What Is Not Yet Concluded |
| --- | --- | --- | --- |
| **Node/cluster connectivity** | Can RabbitMQ Erlang nodes see and connect to each other? | `nodedown`, missing nodes in `cluster_status`, `nxdomain`, `no_epmd_port` | Not yet clear which queues lost majority |
| **Quorum queue/Raft** | Does the specific queue still have majority members online and an elected leader? | Offline members in `quorum_status`, leader election, publish NACK/timeout | Not every queue in the cluster is down |
| **Replica catch-up** | Has a returning follower received enough missing log entries/snapshots? | Follower behind, disk/network saturated, member recovering | Does not imply consumer Ready/Unacked backlog is growing |

A **single node** can simultaneously:

- Return `rabbitmq-diagnostics status` successfully while losing contact with its peers.
- Serve TCP `5672` while a required queue leader/quorum is unavailable.
- Have one follower catching up while the leader and another follower still commit and consumers continue processing.
- Report Pod Ready per probes while applications experience publish timeouts due to queue membership or a disk alarm.

### Failure Flow Diagram

```mermaid
flowchart TB
    A["Kubernetes Pod/VM running"] --> B{"Node DNS + EPMD + distribution?"}
    B -->|"No"| NET["Node connectivity / peer discovery failure"]
    B -->|"Yes"| C{"Queue Raft members online meet majority?"}
    C -->|"No"| DOWN["Queue unavailable: do not force writes"]
    C -->|"Yes"| D{"Elected leader present?"}
    D -->|"Not yet"| ELECT["Election window: wait / investigate election churn"]
    D -->|"Yes"| E{"Follower just returned and lagging?"}
    E -->|"Yes"| LAG["Catch up: monitor disk/network/raft progress"]
    E -->|"No"| F["Check publish confirms, routes, consumers"]
    NET --> G["Fix DNS/ports/cookie/network then observe Raft"]
    G --> C
```

**Principle:** look from **cluster → vhost → queue → leader/members → application**. Never conclude "RabbitMQ is healthy" merely because the management dashboard opens or `up=1`.

## 2. Raft Majority, Leader Election, and Data Safety

Quorum queues store multiple **member** replicas and use Raft. Each queue has one **leader** and **followers**. The leader coordinates state transitions, replicates log entries, and waits for a **majority of members** to acknowledge before committing. When the leader becomes unreachable, the side holding a majority can elect a new leader.

### 2.1. Majority Formula

\[
\operatorname{majority}(N)=\left\lfloor\frac{N}{2}\right\rfloor+1
\]

| Members of **one queue** | Majority | Maximum unavailable tolerated, if remaining members can communicate |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

For example, queue `orders.billing.q` has three members A, B, C:

- A + B can reach each other, C is offline → **2/3**, the queue can continue after an election if a new leader is needed.
- Only C is running and cannot reach A/B → **1/3**, C is in the minority and **cannot commit new writes**.
- A is running, B/C are both offline → **1/3**, the queue is unavailable even though AMQP connections to A may still exist.
- A/B/C are all Running, but C **cannot be connected to** → the requirement is **reachability**, not merely container status.

```mermaid
flowchart LR
    subgraph A["Majority 2/3: can make progress"]
      L["A<br/>Leader"] <-->|"Raft replication"| F["B<br/>Follower"]
    end
    M["C<br/>Isolated minority"] -. "Unreachable" .-> L
    M -. "Unreachable" .-> F
    CLI["Producer"] --> L
    L --> ACK["Confirm when broker satisfies commit semantics"]
```

**No cluster-wide leader:** RabbitMQ does not have a single "cluster leader" for all queues. **Each quorum queue** has its own Raft leader/member set; the metadata store or stream coordinator also has independent Raft state. Losing one queue leader does not mean the entire cluster has lost metadata majority.

### 2.2. Broker Node Count Differs from Queue Member Count

If a cluster has three RabbitMQ nodes, a queue `audit.q` with **one quorum member** still cannot tolerate losing that member node. Another queue with three members can tolerate one unavailable member. Adding a new broker node **does not automatically guarantee** that all existing quorum queues immediately expand their member sets.

Therefore, check `rabbitmq-queues quorum_status` **for each critical queue**, or the Management API/monitoring equivalent, rather than inferring from `spec.replicas: 3`/Pods Ready=3.

### 2.3. Losing a Leader Differs from Losing Majority

| Event | Expected Outcome | What the Application Must Do |
| --- | --- | --- |
| One follower disconnects; leader + majority remain | Queue can continue committing | Monitor catch-up; no failover needed yet |
| Leader disconnects; majority followers remain | Brief interruption during election, then new leader operates | Retry with backoff, handle publisher confirms/UNKNOWN |
| Neither side has majority | Neither side is permitted to advance Raft writes | Keep in outbox; do not force acceptance of publishes |
| Follower returns and is behind | Receives missing log entries/snapshots; leader can continue | Monitor replication lag, disk/CPU/network |
| DNS just recovered, peers not yet connected | May take time for reconnect, resolve cache, or TLS/auth | Verify nodes actually rejoin before another rollout |

RabbitMQ Raft-based features **prioritize data safety over availability** when majority is lost: a minority must never unilaterally accept writes and create a divergent history. Therefore, attempting to "force a minority node to become leader via reset" can destroy consistency.

### 2.4. RabbitMQ 4.3: Khepri Metadata Also Uses Majority

Starting with **RabbitMQ 4.3**, RabbitMQ uses **Khepri** exclusively—a Raft-based metadata store; Mnesia and legacy partition handling mechanisms such as `pause_minority` have been removed. This means:

- **Quorum queues** require a majority of **queue members**.
- **Khepri metadata** requires a majority of the metadata Raft group, typically involving cluster members.
- **Streams/stream coordinators** also have their own replication/group semantics.
- A queue may be healthy while metadata operations are restricted, or vice versa; analysis must target the exact **Raft group**.

For RabbitMQ **prior to 4.3**, a cluster may use Mnesia or Khepri metadata depending on configuration/version; do not copy 4.2 `pause_minority` documentation into a 4.3 runbook. Record the exact server version in the incident report.

## 3. Initial Investigation: Capture Current State Before Fixing

In the early phase, do not restart the entire cluster. Collect snapshots from **multiple nodes**, because a partition can cause each side to view the cluster differently.

### 3.1. Read-Only Commands on a RabbitMQ Node

```bash
# On each accessible RabbitMQ node:
rabbitmq-diagnostics status
rabbitmq-diagnostics cluster_status
rabbitmq-diagnostics alarms
rabbitmq-diagnostics listeners

# Check whether the node is quorum-critical: non-zero => do not shut down.
rabbitmq-diagnostics check_if_node_is_quorum_critical

# Critical quorum queue; replace vhost and queue name with actual values:
rabbitmq-queues quorum_status orders.billing.q --vhost /orders

# Inventory queue types and backlog:
rabbitmqctl list_queues -p /orders \
  name type messages_ready messages_unacknowledged \
  messages consumers
```

Running the CLI on the same host/container as RabbitMQ is usually straightforward because it has the matching Erlang cookie/node-name. If running the CLI remotely, matching network/permissions/cookie and longname settings are required; do not blame "node down" solely on a CLI call with mismatched credentials.

### 3.2. Reading Output by Layer

**`cluster_status`** reports node membership/running nodes from the perspective of the queried node; if A reports B missing while C sees B, there may be a partition or asymmetric routing. **`quorum_status`** shows the **leader/followers** of a single queue, not a cluster-wide snapshot of all queues. **`check_if_node_is_quorum_critical`** serves as a **gate before intentionally stopping a node**; it does not by itself prove the entire cluster is healthy in all respects.

Record in your log/monitoring notes:

| Information Group | Values |
| --- | --- |
| Version and timestamp | RabbitMQ, Erlang/OTP, Operator, K8s versions, start timestamp |
| Cluster and node identities | `rabbit@hostname` / longnames, vhost, instance/pod, node/AZ |
| Node reachability | Running/missing members per node, network partition logs |
| Queue-specific Raft | Queue name/type, leader, member list, online count, catch-up |
| Storage/system | Disk free, IOPS latency, memory/alarms, CPU throttling, network RTT |
| Client impact | Confirm ACK/NACK/UNKNOWN, returns, consumer lag/redelivery, oldest outbox age |
| Deployment changes | DNS/CoreDNS, NetworkPolicy, certificates/cookie, OS clock, storage, rolling restarts |

### 3.3. Ask Immediately Actionable Questions

1. **Has one queue lost quorum or multiple queues?** If only `orders.billing.q`, do not assume all queues are down.
2. **Is the node truly lost or is DNS failing to resolve?** A Running container and reachable pod IP are not sufficient for an Erlang node name.
3. **Is the leader lost or is a follower slow?** If majority remains, focus on catch-up rather than emergency recovery.
4. **Has someone already started draining/upgrading another node?** Never continue maintenance while a remaining node is critical.
5. **Is there a disk alarm or full volume?** Network may be healthy while Raft writes stall due to disk.
6. **Are publish timeouts resulting in UNKNOWN?** Keep records in the outbox; do not hot-retry or generate a new `eventId`.

## 4. Symptom Matrix: DNS, Connectivity, Majority, or Replica Lag?

| Symptom | Primary Hypothesis | Discriminating Check |
| --- | --- | --- |
| `epmd error for host ...: nxdomain` at boot | Pod FQDN DNS not yet created or negative cache | DNS Service/EndpointSlice, `nslookup` from Pod/utility |
| `{error,no_epmd_port}` | Incorrect DNS, `epmd` not running, or port `4369` blocked | Host resolution, listeners, port 4369 connectivity |
| Erlang cookie mismatch / `authentication failed` | Peers use different secrets/cookies or wrong file permissions | `erlang_cookie_sources`, Secret/OS perms (never log the cookie) |
| `cluster_status` sees only 1 node while Pods Ready=3 | NetworkPolicy, peer discovery, distribution ports, identity | Pod-to-pod DNS, 4369/25672, node names |
| AMQP 5672 reachable but queue publish times out | Queue lacks leader/majority, resource alarm, binding/routing | `quorum_status`, alarms, publisher returns |
| Repeated queue leader elections | Intermittent network, CPU pauses, disk latency | Log timestamps, RTT, node I/O/CPU |
| One follower `behind` while publisher confirms still succeed | Member catching up, leader+majority healthy | Quorum status, Raft progress/logs, IOPS |
| Multiple followers lagging simultaneously | Slow network/storage, overloaded leader, frequent partitions | Node metrics, cluster logs, Raft members |
| Queue `Ready` increasing | Slow/offline consumer, producer too fast | Consumer count/ACK rates, app processing p99 |
| `Unacked` increasing, `Ready` low | Prefetch too high or ACK/handler stuck | Delivery logs, consumer threads/DB |
| `quorumStatus=unavailable` | Operator cannot reach API/Pods/TLS, or cluster down | Per-pod Management API health, Operator logs |
| PDB prevents drain | Insufficient healthy Pods, quorum-critical or readiness | `kubectl describe pdb`, quorum checks |

**Remember:** quorum **replica lag** means a follower is missing Raft entries relative to the leader. Queue **backlog** means messages waiting for consumers. Both charts may correlate during disk/CPU overload, but you cannot use `messages_ready` to measure replica lag.

## 5. Internal DNS on Kubernetes: StatefulSet, Service, and Node Name

With the RabbitMQ Cluster Operator, brokers typically run inside a **StatefulSet**; each Pod has a stable name and network identity via a **headless Service**.

Example `RabbitmqCluster`:

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: RabbitmqCluster
metadata:
  name: orders-rmq
  namespace: messaging
spec:
  replicas: 3
  persistence:
    storage: 20Gi
  resources:
    requests:
      cpu: "1"
      memory: 2Gi
    limits:
      cpu: "2"
      memory: 2Gi
```

This is an **illustrative lab manifest**; an appropriate Cluster Operator/CRD and StorageClass must exist before applying. In troubleshooting, we only read the state of an **already created** instance—we do not install or scale a running production cluster ad hoc.

### 5.1. Three Different DNS Names in the Same Cluster

| DNS | Role | Example |
| --- | --- | --- |
| **Client Service** | AMQP applications connect to broker endpoints | `orders-rmq.messaging.svc.cluster.local` |
| **Headless Service** | Discovery/endpoints for StatefulSet pods | `orders-rmq-nodes.messaging.svc.cluster.local` |
| **Pod stable FQDN** | Individual node identity, part of Erlang `RABBITMQ_NODENAME` | `orders-rmq-server-1.orders-rmq-nodes.messaging.svc.cluster.local` |

```mermaid
flowchart TB
    APP["Java/Spring Boot<br/>AMQP client"] --> SVC["orders-rmq Service<br/>ClusterIP"]
    SVC --> P0["server-0<br/>Pod/PVC-0"]
    SVC --> P1["server-1<br/>Pod/PVC-1"]
    SVC --> P2["server-2<br/>Pod/PVC-2"]
    H["orders-rmq-nodes<br/>Headless Service"] -. "DNS Pod FQDN" .-> P0
    H -. "DNS Pod FQDN" .-> P1
    H -. "DNS Pod FQDN" .-> P2
    P0 <-->|"Erlang distribution"| P1
    P1 <-->|"Erlang distribution"| P2
    P0 <-->|"Erlang distribution"| P2
```

**Never replace the Pod FQDN in a node name with the client Service DNS.** All nodes can resolve `orders-rmq.messaging.svc.cluster.local`, but that is a load-balanced address across **multiple Pod IPs** and does not provide a unique identity per Erlang node. Node names must remain stable across Pod restarts with their corresponding PVCs.

### 5.2. Start with the Kubernetes API Before Exec-ing into a Pod

```bash
# Read-only; adjust namespace/cluster to match the actual environment.
kubectl -n messaging get rabbitmqcluster orders-rmq -o yaml
kubectl -n messaging get statefulsets,pods,services -o wide
kubectl -n messaging get service orders-rmq-nodes -o yaml

# EndpointSlice of the headless Service:
kubectl -n messaging get endpointslices \
  -l kubernetes.io/service-name=orders-rmq-nodes -o wide

kubectl -n messaging get pods \
  -l app.kubernetes.io/name=orders-rmq -o wide

# Events/conditions if a Pod is not ready or not scheduled.
kubectl -n messaging describe pod orders-rmq-server-1
kubectl -n messaging get events --sort-by='.lastTimestamp'
```

Label values created by the Operator vary across releases; if `-l app.kubernetes.io/name=orders-rmq` returns no Pods, **use `kubectl get pods --show-labels`** to check actual labels instead of concluding Pods vanished. An `EndpointSlice` missing a Pod IP may result from a Pod not yet Ready, a mismatched selector, or the Service not publishing unready endpoints; verify `publishNotReadyAddresses` and readiness status.

### 5.3. Checking DNS from **Inside the Network Namespace**

If the RabbitMQ image includes `getent`/`nslookup`:

```bash
# Verify resolving a peer FQDN from server-0:
kubectl -n messaging exec orders-rmq-server-0 -- \
  getent hosts \
  orders-rmq-server-1.orders-rmq-nodes.messaging.svc.cluster.local

# Verify self FQDN on server-0:
kubectl -n messaging exec orders-rmq-server-0 -- \
  getent hosts \
  orders-rmq-server-0.orders-rmq-nodes.messaging.svc.cluster.local
```

If the container lacks `getent`, **do not install packages into a production image** or alter its entrypoint. Use a **platform-approved debug Pod** in the matching namespace and network policy, or the RabbitMQ diagnostic resolver below.

On a RabbitMQ node or CLI with a matching Erlang runtime:

```bash
# CLI inspects DNS via the Erlang resolver, not just libc resolver:
rabbitmq-diagnostics resolver_info

# --offline resolves hostname in CLI's context without contacting a remote node.
rabbitmq-diagnostics resolve_hostname \
  orders-rmq-server-1.orders-rmq-nodes.messaging.svc.cluster.local \
  --address-family IPv4 --offline

# Run on a RabbitMQ node to check the server's resolver context.
rabbitmq-diagnostics resolve_hostname \
  orders-rmq-server-1.orders-rmq-nodes.messaging.svc.cluster.local \
  --address-family IPv4
```

**Distinction:** `getent` relies on the OS resolver, whereas `rabbitmq-diagnostics resolve_hostname` reflects the Erlang runtime path that RabbitMQ uses. If they yield different results, inspect `/etc/hosts`, `/etc/resolv.conf`, Erlang `inetrc`/lookup order, IPv4/IPv6, and DNS caches.

### 5.4. DNS Errors When a Pod Starts Up

A characteristic failure:

```text
epmd error for host
orders-rmq-server-1.orders-rmq-nodes.messaging.svc:
nxdomain (non-existing domain)

Error during startup: {error,no_epmd_port}
```

A Pod may have just been created while the DNS cache still holds an **NXDOMAIN** entry from before the EndpointSlice was updated. RabbitMQ needs to resolve its own hostname and peers **immediately at boot**. If CoreDNS negative caching persists too long, the Pod may enter `CrashLoopBackOff` and then become Ready later once the cache expires.

RabbitMQ Kubernetes troubleshooting documentation recommends considering reducing the **CoreDNS cache interval** to roughly **5–10 seconds** in affected environments instead of the ~30-second default in some configurations. This is a **shared DNS infrastructure** change that only platform admins should execute after evaluating DNS load, rollout/rollback, and version; **do not edit the CoreDNS ConfigMap yourself** over a single lookup failure.

Check:

1. Does the Pod have `metadata.name` and `spec.hostname/subdomain` matching the headless service?
2. Does Service `orders-rmq-nodes` have `clusterIP: None` and a selector matching Pod labels?
3. Does the EndpointSlice contain the right endpoint IPs/hostnames and conditions?
4. Is `publishNotReadyAddresses` configured appropriately for DNS resolution **before readiness**?
5. Are CoreDNS pods Ready, Service `kube-dns` healthy, and NetworkPolicy allowing UDP/TCP 53?
6. Is the Pod using the right `dnsPolicy`, and does `/etc/resolv.conf` contain the necessary search domains?
7. Does DNS fail **only at startup** (negative cache) or **continuously** (Service/endpoint/network/config)?

### 5.5. DNS in Kubernetes Is Not Just UDP 53

DNS queries primarily use UDP 53, though TCP 53 may be used for large responses, fallbacks, or certain resolvers. A NetworkPolicy allowing only UDP 53 can cause intermittent, hard-to-reproduce lookup failures. In addition:

- CoreDNS accesses the Kubernetes API to learn Services/EndpointSlices.
- Pod↔Pod TCP distribution still requires dedicated ports after DNS succeeds.
- TLS/mTLS requires certificate SANs matching the Pod FQDN; valid DNS with failed TLS verification still breaks communication.
- Existing K8s Service endpoints do not prove that EPMD or the Erlang distribution port is accepting connections.

### 5.6. Do Not Change the Node Name as a "Quick DNS Workaround"

Changing `RABBITMQ_NODENAME` on a Pod that already has a PVC can cause it to be treated as a **different node** from its previous metadata/member identity. With quorum/Raft state, that is not a harmless rename. Fix the DNS/StatefulSet identity properly; never rename node names en masse without a migration/backup/quorum plan.

## 6. Both VMs and Kubernetes Need: Node Names, Erlang Cookie, Ports

DNS is necessary, but **not sufficient**. RabbitMQ nodes also require inter-node authentication and communication over Erlang distribution.

### 6.1. Short Names / Long Names and Hostname Resolution

Erlang node names take the form `rabbit@hostname`. When using an FQDN such as `rabbit@rmq1.internal.example`, RabbitMQ and the CLI must consistently configure **longnames**:

```bash
# Illustrative environment variables before starting a node
# in deployment config; DO NOT change a live node's identity ad hoc.
export RABBITMQ_USE_LONGNAME=true
export RABBITMQ_NODENAME=rabbit@rmq1.internal.example
```

When running the CLI externally:

```bash
rabbitmq-diagnostics --longnames -n rabbit@rmq1.internal.example status
```

**Note:** if a cluster already uses shortnames, you cannot simply flip `RABBITMQ_USE_LONGNAME` on a running cluster and expect all members to rejoin normally. Align config, certificates, DNS, and on-disk node identity according to your version runbook.

### 6.2. Erlang Cookie

Nodes in the same RabbitMQ cluster must share the **same Erlang cookie**, and file permissions must remain secure (typically `0600` owned by the OS user). A mismatched cookie can cause authentication/`nodedown` errors even when DNS and ports are reachable.

```bash
# Reports only where the CLI reads the cookie; does not print the secret.
rabbitmq-diagnostics erlang_cookie_sources

# Inspect server node and CLI identity via status.
rabbitmq-diagnostics status
```

In Kubernetes, the cookie is typically managed by the Operator via a Secret. Never paste a literal cookie into chat/tickets/logs, do not expose the Secret to arbitrary ServiceAccounts, and **do not rotate the cookie on a single Pod** while the cluster is running. Cross-node credential rotation requires a synchronized procedure.

### 6.3. Ports to Verify

| Default Port | Component | Is This the Only Port Needed? |
| --- | --- | --- |
| `4369/TCP` | Erlang Port Mapper Daemon (**EPMD**) locates distribution ports | No, EPMD does not replace distribution connections |
| `25672/TCP` | Erlang inter-node distribution (default AMQP port + 20000) | Configurable; check actual listener |
| `5672/TCP` | AMQP 0-9-1 client | Not a Raft replication port |
| `5671/TCP` | AMQPS client when TLS is enabled | May be disabled or customized |
| `15672/TCP` | Management UI/API HTTP per config | Monitoring/control API, does not replace distribution |
| `15692/TCP` | Prometheus RabbitMQ plugin per config | Metrics, does not replace cluster communication |
| `6000–6500/TCP` | Stream replication in common configurations | Only when using Streams; follow version/config |

For Raft quorum queues, replication traffic normally flows over **Erlang distribution**, not TCP 5672 used by publishing applications. A configuration permitting AMQP clients while blocking 25672 between RabbitMQ Pods can lead to **accepted client connections while quorum makes no progress**.

On a node where CLI runs:

```bash
rabbitmq-diagnostics listeners
rabbitmq-diagnostics status
```

From a Linux VM on the same network:

```bash
# Connectivity check only (when nc is available).
nc -vz rmq1.internal.example 4369
nc -vz rmq1.internal.example 25672

# Check DNS first to avoid confusing connection refused with NXDOMAIN.
getent ahostsv4 rmq1.internal.example
```

In Kubernetes, NetworkPolicy must allow the exact **pod selectors, namespace selectors, and both ingress/egress** for RabbitMQ Pods. If cloud firewalls/security groups/NACLs block traffic, updating in-cluster NetworkPolicy alone is not enough.

### 6.4. Decision Table Once DNS Resolves

| DNS | TCP 4369 | TCP 25672 | Erlang auth | Investigation Direction |
| --- | --- | --- | --- | --- |
| Fail | Unreliable | Unreliable | Unreliable | DNS Service/Endpoints/CoreDNS/hosts |
| OK | Fail | Uncertain | Uncertain | EPMD listener, firewall, NetworkPolicy |
| OK | OK | Fail | Uncertain | Distribution port/routing, port range, TLS firewall |
| OK | OK | OK | Fail | Erlang cookie, longname, node identity, timeouts |
| OK | OK | OK | OK | Raft queue members, disk/CPU/GC, leader election |

**Caution:** a single successful `nc -vz` does not prove Raft traffic is healthy regarding latency/loss, nor does it detect intermittent packet drops. Use broker logs + metrics/RTT over a sufficiently long window.

## 7. Lagging Followers and Catch-Up: Different from Consumer Backlog

### 7.1. Catch-Up Mechanism

Raft followers of a quorum queue receive log entries from the leader. If a follower goes temporarily offline and returns while majority remains active, it must synchronize the entries it missed; if needed data has already been compacted, a snapshot transfer may be required according to the running version's mechanism.

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher
    participant L as Raft Leader A
    participant F1 as Follower B
    participant F2 as Follower C (offline)
    P->>L: Publish E1..E100
    L->>F1: Replicate entries
    F1-->>L: Acknowledge replication
    L-->>P: Publisher confirms (majority satisfied)
    Note over F2: Offline, log index behind
    F2->>L: Reconnect and discover leader
    L-->>F2: Missing log entries / snapshot if required
    F2-->>L: Catch-up progress
    Note over L,F2: Healthy follower is no longer behind
```

**Leader + one up-to-date follower** in a 3-member queue can commit even while the third follower lags; however, if another member fails, the queue becomes very fragile. Never perform a rolling restart of a healthy node while another member is still lagging or offline.

### 7.2. Common Causes of Slow Replicas

| Category | Cause | Evidence to Inspect |
| --- | --- | --- |
| Network | Loss/jitter, high cross-AZ latency, conn resets, firewall state | RTT, retransmits, Raft reconnect logs |
| Disk | PVC IOPS throttle, high fsync latency, disk full/resource alarm | Disk utilization/await/free, RabbitMQ alarms |
| CPU | Busy Erlang schedulers, Kubernetes CPU throttling, GC pauses | Process/container CPU, scheduler metrics, logs |
| Resource contention | Many queue leaders/streams, large backfill workload, compaction | Per-node queue placement, disk write rate |
| Startup/recovery | Newly rebooted node, large backlog of missing entries, WAL/snapshot | Boot logs, replica progress per version |
| Topology/network DNS | Peer host re-resolution failure, changed Pod IP, node name mismatch | EndpointSlice/Service, Erlang name resolution |
| Quorum membership | Member never added/grown or already removed | Queue-specific member list |
| Version/config | Mixed incompatible versions, feature flags, configuration drift | Release matrix, server/operator logs |

**Do not confuse:** a slow consumer DB causes `messages_ready` to rise while quorum replicas may still be completely caught up. Conversely, fast consumer ACKs do not mean a follower has finished catching up.

### 7.3. Diagnosing Catch-Up on the Exact Queue

```bash
# Check the same queue from reachable nodes:
rabbitmq-queues quorum_status orders.billing.q --vhost /orders

# Check running nodes/partitions/alarms:
rabbitmq-diagnostics cluster_status
rabbitmq-diagnostics alarms

# Context: inspect node resource state and queue backlog.
rabbitmqctl list_queues -p /orders \
  name type messages_ready messages_unacknowledged
```

Inspect **leader, followers, online/offline state, Raft indices, or sync status** as emitted by your version's command/API. Do not assume every RabbitMQ release exposes a metric named `replica_lag_seconds` or that every output has a `commit_index` field; verify `rabbitmq-queues help quorum_status` and actual Prometheus exporter metrics.

In RabbitMQ 4.3+, a returning node with an intact Raft log normally synchronizes missing entries automatically; it **does not require** manually running a destructive "full sync." If a follower lost its PVC/data or its member identity changed, that is a **different incident class** requiring an approved quorum membership/data recovery runbook.

### 7.4. Four Mistakes When a Follower Lags

1. **Restarting the leader** to "force a leader change": may drop the queue below majority or increase election churn.
2. **Deleting WAL/segment files** to free disk space: corrupts state and causes message loss.
3. **Increasing producers/in-flight** during IOPS-induced replica lag: worsens disk pressure and lag.
4. **Adding a broker node and assuming the queue gained a follower**: queue membership must be verified, never inferred from cluster size.

### 7.5. When to Wait vs. When to Intervene

**You can observe and let catch-up continue** if leader+majority are healthy, missing entries are shrinking, storage/network have headroom, and confirm p99 and business SLOs remain acceptable.

**Escalate / prepare a maintenance plan** if lag keeps growing, the follower fails to reconnect, disk/CPU I/O is saturated, leader elections repeat, publisher confirms/consumer ACKs degrade, or another remaining member is scheduled for maintenance.

**Never perform state-destructive actions** merely because a replica has not caught up within a few minutes after a restart. Measure the **trend**, not just a single snapshot.

## 8. RabbitMQ Cluster Operator: Reading quorumStatus Properly

When RabbitMQ is deployed via the **RabbitMQ Cluster Operator**, you can inspect:

```bash
kubectl -n messaging get rabbitmqcluster orders-rmq \
  -o jsonpath='{.status.quorumStatus}'

kubectl -n messaging describe rabbitmqcluster orders-rmq
kubectl -n messaging get statefulset orders-rmq-server
kubectl -n messaging get pdb -o wide
```

Per RabbitMQ Operator documentation, `status.quorumStatus` is computed via the **reconciliation loop**, based on health check API calls to RabbitMQ Pods. It is a **maintenance-assistance signal**, not a per-publish data-plane health check.

| `quorumStatus` | Meaning | Maintenance Decision |
| --- | --- | --- |
| `ok` | No quorum-critical node detected in the latest check | May continue evaluation; still verify queue/client SLOs |
| `ok (1 unavailable)` | One Pod unreachable by health check; no critical node detected yet | **Do not drain another node** until unavailable Pod is investigated |
| `quorum-critical: orders-rmq-server-0` | Stopping the named Pod could make quorum unavailable | **Do not stop/restart** that Pod |
| `quorum-critical: A, B (N unavailable)` | Multiple critical nodes and unavailable peers | Fragile state; halt rolling maintenance |
| `unavailable` | Cannot check nodes or cluster not ready | Do not assume data loss; inspect Pod/API/TLS/DNS |
| Empty/missing field | Unsupported version or not yet reconciled/status absent | Check version docs; run CLI queue checks |

### 8.1. Limitations of Operator Status

- Updates only when the Operator reconciles; not a millisecond-level stream.
- If the Operator cannot reach a Pod's **Management API**, it may mark it unavailable even if the Pod/Raft is operating.
- When TLS is enabled, certificate SANs must match the **Pod stable FQDN**; the Operator may fail peer verification even when DNS A records resolve.
- Changing queue membership via CLI/API outside the Operator can cause status to lag behind reality.
- `quorumStatus` does not block `kubectl delete pod --force`; Pod preStop/PDB protect certain graceful shutdown paths, not forced deletion.

Therefore, **before stopping a node**, in addition to checking Operator status, run:

```bash
kubectl -n messaging exec orders-rmq-server-1 -- \
  rabbitmq-diagnostics check_if_node_is_quorum_critical

kubectl -n messaging exec orders-rmq-server-1 -- \
  rabbitmq-queues quorum_status orders.billing.q --vhost /orders
```

If the quorum-critical check exits non-zero or output is uncertain → **halt maintenance** and inspect queue/stream/metadata online members. Never treat an inability to run CLI checks as "no critical member."

### 8.2. PodDisruptionBudget Does Not Replace Quorum Checks Either

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-rmq-pdb
  namespace: messaging
spec:
  maxUnavailable: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: orders-rmq
```

**This is an example**; labels must match the actual pods created by the Operator. A PDB restricts **voluntary evictions** like `kubectl drain`, and does not help with VM crashes, force-deleted Pods, disk failures, or network partitions. Nor does it understand which queues hold majority; check `quorumStatus` and members separately.

## 9. Safe Recovery Runbooks by Cause

### 9.1. Phase 0 — Protect Data and Freeze Dangerous Actions

In the first 5–10 minutes of an incident:

1. **Halt new rolling upgrades, scale-downs, or node drains.** Avoid stopping a healthy node "just to see."
2. Separate **read-only actions** (logs, DNS, status) from mutating/recovery actions (restarts, policy changes, PVCs, queue membership).
3. Record the exact cluster name, vhost, queue, version, leader/members, and reachable/unreachable nodes from each side.
4. For publisher confirmations not yet received: mark **UNKNOWN** and retain in durable outbox. Do not flood retries with new eventIds.
5. For unacknowledged consumer deliveries: prepare for **redelivery** after reconnect; inbox/idempotency protects DB side effects.
6. Check `disk_free_limit`/memory alarms, leader elections, network, and storage before selecting a remediation.
7. Assign an incident owner and record timestamps; never run `reset` or `forget_cluster_node` by guesswork.

### 9.2. Phase A — DNS/EPMD/Node Identity Not Working

**Indicators:** `nxdomain`, `no_epmd_port`, peer discovery error, `cluster_status` missing a node despite Pod Running.

Procedure:

1. Compare Pod hostname/`RABBITMQ_NODENAME` against DNS under the headless Service, EndpointSlices, and Kubernetes namespace.
2. Resolve Pod self/peers **from inside the Pod** using both Erlang `resolve_hostname` and the OS resolver.
3. If DNS does not resolve: check CoreDNS readiness, negative caching, `publishNotReadyAddresses`, selectors, and NetworkPolicy TCP/UDP 53.
4. If DNS works but EPMD fails: check TCP `4369`; if EPMD succeeds but distribution fails: check TCP `25672` or custom port.
5. If transport succeeds but cluster join fails: verify short/long node names, Erlang cookie/permissions, TLS/cert SANs, and server logs.
6. Fix the **infrastructure/root cause**; do not change a Pod to a new node name or delete its PVC. Let RabbitMQ reconnect automatically and then verify Raft majority/catch-up.

**Stop gate:** do not start another upgrade/restart until `cluster_status` and `quorum_status` are consistent, DNS resolution stays stable across multiple probes, and clients confirm publish/consume.

### 9.3. Phase B — Majority Lost but Peers Can Be Recovered

**Indicators:** a 3-member queue has only one online/reachable member, or cluster metadata majority is lost; producers time out/NACK and consumer deliveries stall.

1. Confirm the **nominal members** of the queue and the **actually online/reachable members**.
2. Determine whether the missing node is due to **network**, **VM suspend**, **Pod scheduling/PVC attach**, **disk full**, **Erlang cookie**, or a process crash.
3. Prioritize **restoring the original members with intact PVCs/data identities**.
4. If caused by a network partition, restore connectivity between sides (DNS, CNI, firewalls, security groups); **never force a minority to become leader**.
5. If a process stopped, perform a controlled restart of the **stopped node** after verifying volume/config/identity. Do not restart the healthy leader and other members simultaneously.
6. Wait for queue members to reconnect and replay logs; verify leader/majority, then publisher confirms and consumer ACKs.
7. If **multiple members permanently lost data** and majority cannot be reached, this is a **special data recovery scenario**; involve DBA/platform/vendor runbooks, backup/replay, and approved data-loss decisions. Never unilaterally run `force_reset`.

**Do not run:** `rabbitmqctl force_reset`, `rabbitmqctl reset`, `rabbitmqctl forget_cluster_node`, `rabbitmq-queues shrink`, delete quorum queue, or delete PVC in order to "form a new majority." These administrative commands have specialized emergency uses in dedicated documentation, not as default steps, and can **lose messages/metadata**.

### 9.4. Phase C — Majority Healthy but Follower Catch-Up Is Slow

1. Preserve the **leader + healthy majority members**; do not intentionally stop another node.
2. Measure the trend of follower catch-up, log replay/snapshot progress; do not rely on queue `Ready` to measure Raft lag.
3. Check NIC RTT/packet loss, PVC IOPS, fsync latency, disk pressure, CPU throttling, and Erlang scheduler saturation.
4. Temporarily pause backfill/bulk producers and reduce ingress rate if storage is saturated; do not raise publisher in-flight unboundedly.
5. Distinguish repeated leader elections (network problem) from steady catch-up (recovery).
6. Monitor health checks/node-critical status as the follower completes catch-up; verify every queue retains its contracted member count.
7. If no progress occurs, escalate to DBA/platform or RabbitMQ specialists with version-specific logs/metrics; **never delete WAL/segment files**.

### 9.5. Phase D — Verify Full Recovery

**Four** criteria must be satisfied:

| Pillar | Verification Question |
| --- | --- |
| **Topology/network** | Is DNS stable, do Erlang nodes see each other, and are partition/epmd failures gone? |
| **Raft** | Do queue/metadata groups have majority, a stable leader, online members, and complete/safely progressing catch-up? |
| **Application** | Have publisher confirms/mandatory returns, consumer ACK/redelivery, outbox age, and processing p99 returned to SLO? |
| **Data integrity** | Are source outbox, inbox/DB, and DLQ/Retry reconciled by event IDs with no missing or duplicate side effects? |

**Never close an incident solely because 3/3 Pods are Ready or the RabbitMQ UI loads again.**

## 10. Decision Examples: 5 Scenarios Requiring Different Responses

### Scenario A — Follower C Drops for 30 Seconds

A 3-member queue: leader A, followers B/C. C goes offline while A–B communicate normally. Confirm latency rises only slightly; the queue can continue. When C returns, Raft synchronizes the delta automatically. **Action:** keep A/B running, monitor catch-up, do not restart A/B; verify lag shrinks before maintenance.

### Scenario B — Leader A Is Isolated, B–C Remain Connected

B/C retain a 2/3 majority and elect a new leader after the election window. In-flight publishes may NACK/time out or lose confirms. **Action:** producer outbox marks UNKNOWN and retries with backoff using the same `eventId`; consumer stays idempotent.

### Scenario C — Only A Remains Accessible

In a 3-member queue, A is a 1/3 minority. It cannot commit new writes, even though A still serves TCP AMQP and Management. **Action:** restore B/C or the network to regain majority; never enable writes on A via reset.

### Scenario D — B Reaches C via Pod IP but Cannot Resolve Pod FQDN

Inspect Service/headless Service, EndpointSlice, CoreDNS negative cache, and `RABBITMQ_USE_LONGNAME`. IP reachability is **insufficient** when Erlang identity relies on hostnames. **Action:** fix DNS/identity, then verify distribution and Raft; never hardcode an IP in the node name.

### Scenario E — C Returns, Ready=0, but Log Replication Is Incomplete

Queue `Ready=0` only means no messages are waiting for delivery. C still lags on Raft entries/snapshots; if B subsequently drops, A–C may not be ready as expected. **Action:** measure catch-up and run quorum-critical checks; do not drain/upgrade B yet. Never rely on Ready/Unacked to conclude a replica has caught up.

## 11. Designing for Availability Upfront: Placement and Upgrades

### 11.1. Failure Domains Matter More Than Replica Count

Three quorum members across three Pods on the **same worker node** cannot survive a single node failure. On Kubernetes:

- Use Pod anti-affinity / topology spread across `kubernetes.io/hostname` and `topology.kubernetes.io/zone`.
- Verify **actual placement**, not merely that anti-affinity appears in the spec.
- Storage/PVC zone topology must align with node rescheduling; an AZ-bound volume will not automatically mount in another AZ.
- Use a PDB to constrain voluntary evictions alongside quorum-critical hooks.
- Configure NetworkPolicy for peer-to-peer ports and test after every CNI/CoreDNS change.

### 11.2. Rolling Upgrades Are Conditional Sequences

Before restarting the next node:

1. Confirm queue quorum and Khepri metadata health with no node-critical warnings.
2. Run `rabbitmq-diagnostics check_if_node_is_quorum_critical` on the **node slated to stop**.
3. Verify the previously restarted follower has caught up and publisher confirm p99 / consumer ACK rates are stable.
4. Check data PVCs, disk/memory alarms, network/DNS, and CPU.
5. Proceed **one node at a time** along a supported upgrade path.
6. Wait for the cluster to meet all conditions before advancing to the next node.

RabbitMQ provides `rabbitmq-upgrade await_online_quorum_plus_one` to help wait for sufficient online members during rolling upgrades; many Operator deployments include similar preStop hooks. This is **not** a substitute for monitoring and should not be used to "unblock" a cluster that has already lost majority.

### 11.3. A New Node Does Not Immediately Rebalance Queues

Increasing `RabbitmqCluster.spec.replicas` to add RabbitMQ broker nodes does not necessarily add quorum queue replicas onto the new node. Inspect the **member set per queue**. Operations like `rabbitmq-queues grow/shrink` alter membership with significant side effects and can induce lag while transferring large volumes of data; they require full planning, version-specific documentation, and approval—never include them in a missing-DNS recovery playbook.

## 12. Java Client: Reconnect, Publisher Confirms, and UNKNOWN State

When a queue loses majority, a Java producer may still hold an open AMQP connection to a RabbitMQ node. However, publishes will not necessarily be committed/confirmed. During a network partition, a TCP socket may continue accepting writes briefly before heartbeats detect the failure.

### 12.1. Connection Recovery Does **Not** Automatically Replay Unconfirmed Messages

The RabbitMQ Java Client includes automatic connection/topology recovery (enabled by default in modern client versions). It can reconnect and recover channels/listeners/topology, yet it:

- Does not automatically buffer/replay publishes while the connection is down.
- Does not guarantee a message written to the socket reached the broker.
- Does not automatically turn a publish timeout into a definitive NACK.
- Does not resolve channel-level configuration errors such as `PRECONDITION_FAILED 406`.
- May change **delivery tags/sequence scopes** after topology/consumer recovery; never reuse them as business IDs.

Persist the **business event** in a durable outbox before dispatching. Each publish attempt gets its own `attemptId`; `eventId` must stay unchanged across retries.

### 12.2. Java Client Connecting to Multiple Broker Endpoints

Minimal template:

```java
package com.example.rabbitmq.ha;

import com.rabbitmq.client.Address;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.List;

public final class ClusterConnection {
    public static Connection open() throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));
        factory.setVirtualHost("/orders");
        factory.setRequestedHeartbeat(30);
        factory.setConnectionTimeout(10_000);
        factory.setAutomaticRecoveryEnabled(true);
        factory.setTopologyRecoveryEnabled(true);
        factory.setNetworkRecoveryInterval(5_000);

        // Lab: three independent DNS endpoints.
        // On K8s, you can use the platform-provided ClusterIP Service.
        List<Address> addresses = List.of(
                new Address("rmq-a.internal", 5672),
                new Address("rmq-b.internal", 5672),
                new Address("rmq-c.internal", 5672));
        return factory.newConnection(addresses, "orders-publisher");
    }
}
```

In production, **use TLS** when required by policy, with CA trust and hostname verification; the example above is strictly for an internal lab network. Never hardcode credentials in source code or point endpoints at the public Internet. Even when using a Kubernetes ClusterIP Service, the Client Service DNS resolves to Pods but **does not substitute for** queue-specific Raft availability: a client may connect to a node that does not host a queue member, while RabbitMQ internally routes commands to the leader per its semantics.

### 12.3. Publishing with Confirms Without Deleting Outbox Before ACK

```java
package com.example.rabbitmq.ha;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import java.nio.charset.StandardCharsets;

public final class ConfirmedPublisher {
    public enum Outcome { ACKED_ROUTING_UNVERIFIED, UNKNOWN }

    // Call exactly ONCE on each new publishing channel.
    public void enableConfirms(Channel channel) throws Exception {
        channel.confirmSelect();
    }

    // Simple single-attempt method. Channel is owned by the publishing thread.
    public Outcome tryPublish(
            Channel channel,
            String eventId,
            String json) throws Exception {

        // Caller already invoked enableConfirms(channel) before the first attempt.

        var props = new AMQP.BasicProperties.Builder()
                .messageId(eventId)
                .contentType("application/json")
                .deliveryMode(2)
                .build();

        try {
            channel.basicPublish(
                    "orders.events", "orders.created",
                    true, props,
                    json.getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(5_000);
            // basic.return is not handled in this demo:
            // broker ACK does not prove routing to a queue.
            return Outcome.ACKED_ROUTING_UNVERIFIED;
        }
        catch (Exception e) {
            // The broker may have committed before the confirm was lost.
            // Keep the outbox record and retry the same eventId with backoff.
            return Outcome.UNKNOWN;
        }
    }
}
```

**This is a simplified model, not a complete production publisher:** `waitForConfirmsOrDie` only checks ACK/NACK and **does not distinguish mandatory returns**. Therefore, the enum returns `ACKED_ROUTING_UNVERIFIED` rather than `CONFIRMED`; with `mandatory=true`, the producer must handle `basic.return` to classify **UNROUTABLE** even when a confirm ACK arrives. The caller must invoke `enableConfirms` once upon channel creation. If the channel closes or becomes invalid, the caller must recreate it rather than continuing to use it.

In production, use callbacks/`CorrelationData` to track sequences/attempts, bound in-flight count/bytes, keep settlement queues bounded, and persist to a durable outbox. Never trigger synchronous publish retries directly inside the Java Client I/O confirm callback.

### 12.4. Required States in the Outbox

```text
PENDING
   | dispatch attemptId=eventId:3
   v
IN_FLIGHT
   | ACK + routed         -> CONFIRMED
   | Publisher NACK       -> NACKED (retry bounded)
   | basic.return         -> UNROUTABLE (repair routing)
   | Timeout/disconnect   -> UNKNOWN (reconcile/retry)

Retry:
  same eventId + new attemptId + backoff/jitter.
```

**Losing quorum majority disallows promising "publish success":** if the application must return a synchronous response on publish, it must distinguish "HTTP request accepted" from "broker confirmed," or adopt an outbox-pending workflow with a clear response contract.

## 13. Spring Boot / Spring AMQP: Resilient Publisher/Consumer Without Masking Errors

### 13.1. Spring Boot AMQP 0-9-1 Configuration

Example application service in Kubernetes namespace `messaging`:

```yaml
spring:
  rabbitmq:
    host: orders-rmq.messaging.svc.cluster.local
    port: 5672
    virtual-host: /orders
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    requested-heartbeat: 30s
    connection-timeout: 10s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 20
        concurrency: 2
        max-concurrency: 4
```

These retry/heartbeat/prefetch values are only **starting points for benchmarking**. When using AMQPS instead of plaintext AMQP, configure `spring.rabbitmq.ssl.*`/SSL bundles matching your Spring Boot version, hostname verification, and actual TLS port (typically 5671). In production, credentials must come from Kubernetes Secrets or a secret store—never committed to Git.

### 13.2. Correlated Publisher: Success Only When ACKed and Not Returned

```java
package com.example.orders;

import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class QuorumAwarePublisher {
    private final RabbitTemplate rabbit;
    private final SettlementSink settlements;

    public QuorumAwarePublisher(
            RabbitTemplate rabbit, SettlementSink settlements) {
        this.rabbit = rabbit;
        this.settlements = settlements;
    }

    public void sendAttempt(String eventId, String json) {
        String attemptId = eventId + ":" + UUID.randomUUID();
        CorrelationData data = new CorrelationData(attemptId);

        try {
            rabbit.convertAndSend(
                    "orders.events",
                    "orders.created",
                    json,
                    data);
        }
        catch (Exception e) {
            // Sending may fail before or after the client writes to the socket:
            // conservatively mark UNKNOWN and let outbox reconcile.
            settlements.enqueueUnknown(eventId, attemptId);
            return;
        }

        data.getFuture()
                .orTimeout(5, TimeUnit.SECONDS)
                .whenComplete((confirm, error) -> {
                    if (error != null) {
                        settlements.enqueueUnknown(eventId, attemptId);
                    }
                    else if (!confirm.isAck()) {
                        settlements.enqueueNack(eventId, attemptId);
                    }
                    else if (data.getReturn() != null) {
                        settlements.enqueueUnroutable(eventId, attemptId);
                    }
                    else {
                        settlements.enqueueConfirmed(eventId, attemptId);
                    }
                });
    }
}
```

`SettlementSink` is an application-implemented interface with methods `enqueueUnknown`, `enqueueNack`, `enqueueUnroutable`, and `enqueueConfirmed`. It should hand work off to a durable outbox settlement worker rather than executing blocking JDBC calls inside the callback. `orTimeout` completes the future exceptionally on timeout; a **late ACK** may still arrive afterward, so keep the state as UNKNOWN and reconcile rather than deleting the outbox row or generating a new `eventId`.

**Converter note:** `convertAndSend(String json,...)` with the default converter does not automatically set `contentType=application/json`. Configure a proper JSON converter/`MessagePostProcessor`, `messageId`, and body encoding if downstream consumers rely on them. This snippet demonstrates **confirm correlation**, not a production message schema.

### 13.3. Consumer Manual ACK After Commit, Handling Redelivery

```java
package com.example.billing;

import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingListener {
    private final BillingService service;

    public BillingListener(BillingService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.billing.q",
                    ackMode = "MANUAL")
    public void handle(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();
        String eventId = message.getMessageProperties().getMessageId();

        try {
            // processOnce must commit DB + inbox idempotency
            // in a single transaction before returning.
            service.processOnce(eventId, message.getBody());
        }
        catch (PermanentEventException bad) {
            // Safe only when DLX/DLQ is properly configured.
            channel.basicReject(tag, false);
            return;
        }
        catch (Exception transientError) {
            // Avoid hot requeue loop. NACK false -> DLX/retry topology.
            channel.basicNack(tag, false, false);
            return;
        }

        // ACK sits OUTSIDE the try handler: if basicAck throws IOException,
        // do not send an extra NACK on the same channel/delivery tag.
        channel.basicAck(tag, false);
    }
}
```

`BillingService` and `PermanentEventException` are application-defined types. When majority is lost or the channel drops after DB commit, the broker can **redeliver**; a unique inbox/business constraint on `eventId` prevents duplicate side effects. If the queue lacks a DLX, `basicReject(false)`/`basicNack(false,false)` may **drop the message**, so retry/DLQ routing and attempt limits are prerequisites before running.

### 13.4. Do Not Increase Concurrency When a Queue Has No Leader

Loss of quorum majority is not a consumer throughput bottleneck. Scaling from 4 to 100 consumers while a queue lacks a leader only creates reconnect/recovery storms, driving up logs, CPU, and connection counts. Restore **Raft reachability** first, then decide consumer scaling based on database/API headroom.

### 13.5. Reconciling Late Confirmations and Outbox

If the Spring correlation future timed out and the broker subsequently ACKs:

- The business event keeps the exact same `eventId`.
- Outbox status transitions must be idempotent (never let a late callback overwrite a terminal state erroneously).
- Each publish retry carries a distinct `attemptId`, whereas the consumer inbox keys strictly on **`eventId`** for the same business stream.
- If a downstream side effect is external to the DB (such as an HTTP payment call), enforce a provider idempotency key / dedicated transaction boundary.
- Never use a publisher confirm to claim that a consumer has committed; publisher confirm and consumer ACK are independent signals.

## 14. Observing Replica/Quorum, DNS, and Business Health

A solid dashboard combines **three metric layers and one event layer**:

| Layer | Data | Source |
| --- | --- | --- |
| Kubernetes/DNS | Pod readiness/restarts, EndpointSlice count, CoreDNS SERVFAIL/NXDOMAIN, DNS latency, Node/AZ placement | `kube-state-metrics`, CoreDNS, CNI, Kubernetes events |
| RabbitMQ node | Per-node `up`, node alarms, connection/channel churn, disk free, memory, CPU/network | `rabbitmq_prometheus`, OS/node exporter |
| Quorum queues | Leader/member availability, quorum-critical nodes, Raft election/replica progress | `rabbitmq-queues quorum_status`, Operator `quorumStatus`, Raft/queue metrics |
| Business | Confirm ACK/NACK/returns/UNKNOWN, oldest outbox age, consumer ACK/redelivery, DB commits | Java/Spring Micrometer, logs/traces/outbox/inbox |

### 14.1. Per-Node Prometheus Scraping

Never scrape a load-balanced RabbitMQ Client Service and assume you are observing the whole cluster. Example:

```yaml
scrape_configs:
  - job_name: rabbitmq-nodes
    scrape_interval: 15s
    static_configs:
      - targets:
          - rmq-a.internal:15692
          - rmq-b.internal:15692
          - rmq-c.internal:15692
        labels:
          environment: lab

  - job_name: rabbitmq-critical-queues
    scrape_interval: 15s
    metrics_path: /metrics/detailed
    params:
      family: [queue_coarse_metrics, queue_delivery_metrics]
      vhost: [/orders]
    static_configs:
      - targets:
          - rmq-a.internal:15692
          - rmq-b.internal:15692
          - rmq-c.internal:15692
        labels:
          environment: lab
```

Targets/labels are lab examples only. On Kubernetes, use PodMonitor/ServiceMonitor/discovery to scrape **each Pod**. `/metrics/detailed` **returns no metrics by default** unless `family` parameters are supplied. For queue families, reconcile leader/replica ownership before calling `sum` across `instance` so logical queues are not double-counted.

### 14.2. Diagnostic PromQL **With Known Limitations**

```promql
# Is the node's exporter/endpoint up?
up{job="rabbitmq-nodes"}
```

```promql
# Ready backlog: this is NOT Raft follower lag.
rabbitmq_detailed_queue_messages_ready{
  job="rabbitmq-critical-queues"
}
```

```promql
# Redelivery rate caused by consumer/channel recovery.
rate(
  rabbitmq_detailed_queue_messages_redelivered_total{
    job="rabbitmq-critical-queues"
  }[5m]
)
```

**No universal inference exists** such that "Ready=0 ⇒ replica caught up" or "`up=1` ⇒ quorum healthy." For Raft leader/member/replication metrics, use the `ra_metrics` family and inspect **version-exact metric names/labels** from `/metrics/detailed?family=ra_metrics`, rather than assuming every release exposes `replica_lag_seconds`. Several key facts still must come from `quorum_status`/Management API and structured logs.

### 14.3. Recommended Application Metrics

| Recommended Metric | Type | Alert / Use Case |
| --- | --- | --- |
| `app_rabbitmq_publish_confirm_latency_seconds` | histogram | p95/p99 spikes during leader elections/disk load |
| `app_rabbitmq_publish_unknown_total` | counter | Confirm timeouts/disconnects |
| `app_rabbitmq_publish_nack_total` | counter | Broker rejections of publish attempts |
| `app_rabbitmq_unroutable_total` | counter | Wrong exchange/binding/routing |
| `app_outbox_oldest_pending_age_seconds` | gauge | Event publishing/commit SLA |
| `app_consumer_processing_seconds` | histogram | DB/API bottlenecks |
| `app_consumer_redelivered_total` | counter | Redeliveries/failovers |
| `app_business_committed_total` | counter | Actual idempotent side effects |

The `app_*` names are **application-defined metrics**, not built into RabbitMQ. Never put `eventId`/`orderId`/`attemptId` into Prometheus labels; use access-controlled, sampled logs/traces to inspect individual events.

## 15. Alerts and Incident Timeline: Do Not Rely Only on RabbitMQ Management UI

### 15.1. Recommended Alerts

| Signal | Suggested Priority | Why? |
| --- | --- | --- |
| RabbitMQ node exporter `up=0` for 2–5 minutes | Warning/critical depending on replica health | One node cannot be scraped; affected queues still unknown |
| Running RabbitMQ node count lower than expected | Warning | Detects unreachable node; requires quorum gate |
| Raft quorum unavailable for critical queue | **Critical** | Business event pipeline cannot commit progress |
| `quorumStatus=quorum-critical` or unavailable Pods | Warning/critical by maintenance context | Must not stop additional nodes |
| Continuous leader elections | Warning/critical when sustained | Network/disk/CPU instability, confirm tail latency |
| Replica lag rising steadily over several windows | Warning | Catch-up falling behind, shrinking resilience |
| Rising DNS NXDOMAIN/SERVFAIL/timeouts | Warning/critical if affecting broker pods | Pod unable to resolve peers |
| Erlang distribution socket connect failures | Warning | Peers cannot establish/re-establish connections |
| Active disk/memory resource alarm | Critical | Can block producers |
| Rising publisher UNKNOWN/NACK or confirm p99 | Critical if SLO impacted | Application unsure whether broker accepted events |
| Spike in consumer redelivery after failover | Warning | Requires idempotency/poison detection |
| Outbox oldest pending age exceeds SLA | Critical | Business events stopped progressing |

**Alerting rule:** a missing metric series does not mean "value equals 0." Distinguish:

- **Target DOWN**: `up=0` with a series present for an expected target.
- **Target MISSING**: target disappeared from Kubernetes discovery; no `up` series exists for an expected node.
- **Business SLO violated**: events fail to complete by deadline; can occur even when every exporter reports `up=1`.

### 15.2. Prometheus Alert for a Known Target

In an environment with an explicit node list and corresponding `job`:

```yaml
groups:
  - name: rabbitmq-replication-safety
    rules:
      - alert: RabbitMQNodeMetricsDown
        expr: up{job="rabbitmq-nodes"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "RabbitMQ metrics endpoint unreachable"
          description: "Node {{ $labels.instance }} needs investigation"

      - alert: RabbitMQPublisherUnknownSpiking
        expr: |
          sum by(service)(
            rate(app_rabbitmq_publish_unknown_total[5m])
          ) > 0.1
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "Publish confirmations becoming unknown"
          description: "Check Raft quorum, connectivity, disk and app outbox"
```

`app_rabbitmq_publish_unknown_total` is an **illustrative application-instrumented counter**, not a RabbitMQ exporter metric. The `0.1/s` threshold is an arbitrary placeholder requiring traffic-based tuning. Prometheus must load `rule_files` with appropriate Alertmanager routing; note that `up==0` **does not detect a target missing entirely** from discovery, so add a separate inventory/expected-target alert.

### 15.3. Raft-Specific Alerts Must Not Rely on Guessed Metric Names

`/metrics/detailed?family=ra_metrics` exposes Raft measurements depending on version. When building alerts:

1. Scrape the `ra_metrics` family on each RabbitMQ Pod.
2. Inspect actual exporter output, metric types (counter/gauge), and `vhost`/`queue`/`node` labels.
3. Map business-critical queues to their actual member sets; avoid confusing a 2/3 queue with a 2/3 node cluster.
4. If reliable metrics are absent, run a scheduled **read-only quorum status probe** with bounded frequency/permissions and emit dedicated application/operator metrics.
5. Alert when quorum is lost, follower lag fails to drop, election churn persists, **and** business confirms/age suffer.
6. Never confuse `rabbitmq_detailed_queue_messages_ready` with a Raft log-index gap.

### 15.4. Example Incident Timeline

```text
10:00:00  CoreDNS negative cache hit when Pod server-2 is newly created
10:00:05  server-2 logs epmd host nxdomain, Pod CrashLoopBackOff
10:00:10  Majority leader server-0 + follower server-1 stay operational
10:01:00  Another process begins draining server-1
10:01:10  Queue loses 2/3 => publish timeouts, outbox UNKNOWN rises
10:02:00  Team pauses drain, checks PDB/quorumStatus
10:03:00  DNS/EndpointSlice for server-2 stabilizes; server-2 rejoins
10:04:00  Raft catch-up starts; leader/members online satisfy majority
10:07:00  Follower catches up; publisher confirms recover
10:10:00  Bounded outbox replay; consumer redeliveries handled via inbox dedup
10:20:00  Reconcile eventIds between source/inbox and verify p99 latency
```

**Lesson:** an initial DNS issue did not make the queue unavailable (A+B remained). Continuing maintenance on node B before C had caught up turned the incident into a loss of majority. PDBs and quorum-critical checks help prevent this, while outbox/inbox handle the producer/consumer disruption window.

## 16. Troubleshooting: Root-Cause Differentiation Table

| Symptom | Verification Step | Remediation | What Not to Do |
| --- | --- | --- | --- |
| Pod `Running`, cannot resolve peer FQDN | `getent`/`resolve_hostname`, EndpointSlice, CoreDNS | Fix DNS/headless/NetworkPolicy | Change `RABBITMQ_NODENAME` to Pod IP |
| `epmd error ... nxdomain` only at startup | Pod creation time, CoreDNS negative cache | Wait / lower cache via platform process | Delete PVC / force-reset node |
| `no_epmd_port` after DNS succeeds | Port `4369`, EPMD process/firewall | Fix EPMD connectivity | Expose 5672 publicly |
| EPMD works but nodes do not join | `25672`, Erlang cookie, longnames | Fix distribution/auth/naming | Print cookie to logs |
| Node boots as a new standalone node | Differing node name/PVC/peer discovery config | Restore original identity + peers per runbook | Manually merge data dirs |
| 3 Pods Ready but `cluster_status` shows only 2 | Network partition or readiness health mismatch | Query multiple nodes; compare pods/IP/FQDN | Treat Pods=3 as healthy cluster |
| 3-member queue has 2 online | One unavailable, majority intact | Protect the 2 members; recover the third | Drain one of the remaining members |
| 3-member queue has 1 online | Majority lost | Restore original 2 members / network | Force-reset minority / remove member |
| Leader vanished, two followers online | Raft election in progress | Observe election/confirms; bounded retry | Restart another follower |
| Follower catch-up taking long | Network/disk/CPU/large log gap | Measure trend, storage/IO, throttle bulk load | Delete WAL/segments |
| `up=1` yet publishers time out | Queue Raft unavailable, alarms, routing | Quorum status + alarms + returns | Unbounded producer concurrency scaling |
| `quorumStatus=unavailable` | Operator API/TLS/DNS or cluster down | Per-pod API + TLS SANs + Operator logs | Assume all queues are lost |
| `quorumStatus=ok (1 unavailable)` | Health check cannot reach one Pod | Investigate unavailable Pod before maintenance | Treat as all-green |
| TLS fails after Pod names change | SAN missing FQDN, wrong CA/peer verify | Reissue cert with proper SAN/trust | Disable TLS verify in production |
| Disk alarm active and follower lagging | Disk pressure or IOPS throttling | Resize storage/IOPS, reduce ingress | Lower `disk_free_limit` to force writes |
| Consumer redeliveries spike after election | Channel/ACK loss | Inbox idempotency, bounded retry | Switch to auto-ACK for cleaner graphs |
| Outbox pending rises despite Ready=0 | Broker not routing/confirming, no leader | Confirms/returns/quorum, source outbox | Assume events were processed |
| StatefulSet Pod stuck Terminating | Quorum-critical preStop or PVC issue | PDB/quorum status, Operator logs | Force-delete because it seems slow |
| One queue unhealthy while others work | Different member sets/leaders | Queue-specific `quorum_status` | Restart the entire cluster |

## 17. Lab Drills on a Cluster: 20 Practice Exercises

**Environment requirements:** a three-node RabbitMQ Cluster Operator deployment across three worker hosts/AZs (or three VMs/containers with separate storage), a **three-member quorum queue**, an isolated namespace/vhost, synthetic event IDs, and a test app with outbox/inbox. Fault injection exercises are described at an approved operational level; **never run on production**, and never use data-destructive commands. If only a single-node cluster is available, perform only the DNS/metrics/quorum-math/Java theory exercises and **never claim majority was tested**.

### Exercise 1 — Calculate Queue Majority

Fill out the table for N=1, 2, 3, 4, 5, 7 and maximum tolerated failures. Sketch a 3-member queue A/B/C and identify which side may commit under partition A | B+C.

**PASS:** understand these are members of **a single Raft group**, not necessarily the entire broker cluster.

### Exercise 2 — Read `cluster_status` from Multiple Nodes

```bash
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics cluster_status
kubectl -n messaging exec orders-rmq-server-1 -- \
  rabbitmq-diagnostics cluster_status
kubectl -n messaging exec orders-rmq-server-2 -- \
  rabbitmq-diagnostics cluster_status
```

**PASS:** identify membership/running nodes in each view. If views diverge, investigate networking before making changes.

### Exercise 3 — Verify Quorum Queue Leader/Members

Create a three-member test queue `lab.quorum.q` and run `rabbitmq-queues quorum_status lab.quorum.q --vhost /orders`. Compare the queue's member set with the three RabbitMQ Pod nodes.

**PASS:** identify leader/followers and online count; avoid confusing a 1-member quorum queue with a 3-node cluster.

### Exercise 4 — Verify Pod Self/Peer DNS

From Pod `server-0`, resolve the Pod FQDNs of `server-0` and `server-1` using Erlang `resolve_hostname` and `getent hosts` where available.

**PASS:** explain the difference between a Pod stable FQDN and the Client Service DNS.

### Exercise 5 — EndpointSlice and CoreDNS

Inspect `kubectl get svc orders-rmq-nodes -o yaml`, EndpointSlices, and Pod readiness. Run `nslookup`/`getent` repeatedly from a test debug Pod.

**PASS:** locate the exact selector, `publishNotReadyAddresses`, Pod IP, and DNS name without modifying production CoreDNS config.

### Exercise 6 — `NXDOMAIN` Can Stem from Negative Caching

In the lab, simulate looking up a Pod FQDN before its endpoint exists, then create the Pod/EndpointSlice and measure how long lookups take to return an A record. Evaluate TTL/negative caching under lab config.

**PASS:** distinguish transient startup `NXDOMAIN` from a persistent wrong Service selector.

### Exercise 7 — EPMD and Erlang Distribution Ports

Test TCP 4369/25672 between Pods using an approved debug utility; cross-check `rabbitmq-diagnostics listeners` and NetworkPolicy.

**PASS:** never assume opening 5672 for AMQP clients suffices for clustering.

### Exercise 8 — Erlang Cookie/Longnames

**Read-only:** inspect `rabbitmq-diagnostics erlang_cookie_sources`, node names, and longname settings; never print cookie contents. Write a config note summarizing identity requirements.

**PASS:** understand cookies must match, longnames must be consistent, and node identities must not be changed arbitrarily once PVCs exist.

### Exercise 9 — One Follower Temporarily Unavailable

In the three-node lab cluster, use an approved **graceful stop of one member** (if allowed by quorum-critical checks) or a platform-approved network test fault. Observe leader+majority continuing and confirmed producer event IDs.

**PASS:** A+B continue while C is offline; never restart A and B simultaneously.

### Exercise 10 — Leader Election When the Leader Is Unavailable

Select a test queue and identify its leader via `quorum_status`. In the lab, temporarily take the leader offline while two followers remain healthy. Measure election duration, publish NACK/UNKNOWN, and post-recovery consumer redeliveries.

**PASS:** inbox dedup prevents duplicate side effects; never claim all in-flight confirms definitely failed.

### Exercise 11 — Losing Majority

Only in an **isolated lab**, create a scenario on a 3-member queue where **no group retains 2/3 connectivity** per an approved test plan. Observe that the queue becomes unavailable while AMQP TCP may remain reachable.

**PASS:** publishes do not succeed on the minority; restore network/original members and reconcile event IDs. Never reset or delete Raft state.

### Exercise 12 — Follower Catch-Up After Reconnect

Keep a follower offline for a bounded window while continuing to publish test events on the majority, then bring the follower back. Monitor quorum status, logs, and disk/network throughput.

**PASS:** majority continues; follower synchronizes missing entries without confusing this with consumer queue `Ready`.

### Exercise 13 — Disk IOPS Slowing a Follower

Using **managed, throttled lab storage**, vary I/O capability or apply bounded disk test load; observe confirm p99, leader elections, and catch-up. Never fill production disks with `dd`.

**PASS:** distinguish disk latency from DNS failures and measure IOPS/await instead of resetting queues.

### Exercise 14 — Resource Alarms Differ from Lost Majority

In the lab broker, trigger a disk alarm by adjusting the threshold (with rollback) instead of filling the volume. Compare `rabbitmq-diagnostics alarms` and `quorum_status`.

**PASS:** understand a disk alarm blocks publishers even when Raft majority exists; do not conflate the two faults.

### Exercise 15 — Operator `quorumStatus`

Inspect `RabbitmqCluster.status.quorumStatus` across `ok`, `ok (N unavailable)`, `quorum-critical`, and `unavailable` states using lab outputs or synthetic examples.

**PASS:** disallow rolling maintenance whenever unavailable/critical states exist.

### Exercise 16 — PDB and Drain Gate

Inspect the lab's PodDisruptionBudget, Pod placement, and `check_if_node_is_quorum_critical` before executing an authorized voluntary node drain. Observe PDB blocking behavior.

**PASS:** never delete the PDB or force-delete Pods to "bypass" quorum protections.

### Exercise 17 — Java Client Recovery Does Not Replay Publishes

Send test events using publisher confirms and a durable outbox, then disrupt the client↔broker network in the lab. Observe that automatic reconnect restores the connection only; unconfirmed attempts must be retried by the application.

**PASS:** `eventId` remains unchanged, and the producer never marks SENT merely because `basicPublish` returned.

### Exercise 18 — Spring Consumer ACK/Redelivery

Configure manual ACK after database commit, then simulate channel/connection loss before ACK. Verify the event is redelivered while `processOnce` enforces a unique inbox key.

**PASS:** duplicate deliveries produce zero duplicate business side effects.

### Exercise 19 — Grafana/Prometheus Alerting

Scrape all nodes and build a dashboard with `up`, Pod restarts, free disk, queue `Ready`/`Unacked`, ACK/redelivery rates, and app UNKNOWN/outbox age. Simulate one target going down and one target disappearing from discovery.

**PASS:** distinguish exporter DOWN from MISSING and never equate `up=1` with healthy quorum.

### Exercise 20 — Recovery Checklist and Postmortem

Given the scenario: `server-2` DNS fails at boot, `server-1` is being drained, publisher UNKNOWN increases, and `server-0` still serves AMQP TCP. Draft a prioritized runbook:

1. Pause the drain.
2. Determine queue majority from its member set.
3. Inspect DNS/headless/CoreDNS for `server-2`.
4. Safely restore `server-2`/`server-1` and monitor catch-up.
5. Perform bounded outbox replay with inbox dedup.
6. Reconcile eventIds/DLQ and capacity metrics.

**PASS:** no reset/force-delete/quorum shrink; demonstrate verified data recovery rather than merely `Pods Ready=3`.

## 18. Quick On-Call Decision Runbook

When paged for RabbitMQ majority loss, on-call engineers should follow an **evidence-driven** decision checklist rather than guessing actions. The table below suggests an **ordering**; every production cluster needs its own runbook, RTO/RPO, and escalation owners.

### 18.1. Decision Table

| Investigation Finding | Priority Path | Stop Condition |
| --- | --- | --- |
| Pod self/peer DNS fails | Fix Service/EndpointSlice/CoreDNS/NetworkPolicy; wait for resolver stability | Do not change node name/cookie/PVC |
| DNS OK, EPMD `4369` fails to connect | Check process listener/transport/firewall | Do not assume 5672 reachable = healthy cluster |
| EPMD OK, distribution `25672` fails | Fix network ports/security groups/CNI | Do not restart leader as a guess |
| Ports OK, Erlang auth fails | Verify cookie source/permissions/longnames | Never print cookie or rotate a single node |
| Queue keeps majority, follower offline | Protect remaining members, fix missing member | Never drain a healthy member |
| Majority intact, single leader election | Wait out election, check publisher UNKNOWN and p99 | If elections repeat, investigate network/storage |
| Queue lost majority, members still have data | Restore connectivity/original node identities/volumes | Never `force_reset`/shrink/delete PVC |
| Majority stable, follower lag steadily decreasing | Maintain network/disk headroom, observe until caught up | Never restart leader or alter membership |
| Majority stable, follower lag increasing | Check IOPS/CPU/network, throttle bulk ingress | Never ramp up producer traffic |
| Disk alarm on a node | Reduce ingress, restore storage headroom per runbook | Never lower limit to force writes |
| Queue healthy yet outbox lagging | Check routing, confirms, consumer capacity | Never equate queue health with business success |
| Permanent data loss of >= majority members | Escalate to DR/vendor, determine recovery strategy/RPO | Never create a new cluster ad hoc via destructive CLI |

### 18.2. Minimal 10-Command Observation Sequence

Template for Kubernetes RabbitMQ Cluster Operator; substitute actual names:

```bash
# 1. Kubernetes RabbitMQ CR / quorum summary
kubectl -n messaging get rabbitmqcluster orders-rmq -o yaml

# 2. Node/Pod placement
kubectl -n messaging get pods -o wide

# 3. Service/headless DNS source
kubectl -n messaging get svc orders-rmq orders-rmq-nodes

# 4. Headless endpoints
kubectl -n messaging get endpointslices \
  -l kubernetes.io/service-name=orders-rmq-nodes -o wide

# 5. Operator logs; look for reconcile/TLS/Pod check failures
kubectl -n rabbitmq-system logs \
  deployment/rabbitmq-cluster-operator --tail=100

# 6. Node 0 view
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics cluster_status

# 7. Node 1 view
kubectl -n messaging exec orders-rmq-server-1 -- \
  rabbitmq-diagnostics cluster_status

# 8. Queue-specific Raft health
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-queues quorum_status orders.billing.q --vhost /orders

# 9. Disk/memory alarms
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics alarms

# 10. Maintenance decision for node 0
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics check_if_node_is_quorum_critical
```

If a Pod is not running/unreachable, `kubectl exec` will fail: that is itself a **finding**, not a reason to halt the entire investigation. Inspect `kubectl logs --previous`, Pod events, PVC/CSI status, and run commands against another live member. Never take output from **only one node** during a partition and assume all nodes share the same view.

### 18.3. Sample Incident Report

```yaml
incident:
  id: INC-RMQ-EXAMPLE
  severity: SEV2
  first_seen: "2026-11-28T01:15:00Z"
  environment: lab
  cluster: orders-rmq
  rabbitmq_version: "4.3.x"
  symptoms:
    - "quorum-status: unavailable on one critical queue"
    - "server-2: DNS NXDOMAIN while booting"
    - "publisher confirms UNKNOWN increased"
  cluster_views:
    server_0: "sees server_0 and server_1"
    server_1: "sees server_0 and server_1"
    server_2: "pod restarting / unreachable"
  queue:
    name: orders.billing.q
    vhost: /orders
    members_expected: 3
    majority_required: 2
    members_online: 2
  decision:
    - "Pause maintenance on server_1"
    - "Fix DNS and verify Erlang distribution"
    - "Allow server_2 to rejoin with existing PVC"
    - "Observe follower catch-up"
    - "Reconcile outbox/inbox event IDs"
  forbidden_actions:
    - force_reset
    - delete_pvc
    - force_delete_quorum_critical_pod
```

The information above represents a **simulated scenario**, not an actual incident. In production, avoid putting secrets, personal IPs, or customer payloads in reports. Separate `actual findings` from `assumptions`, record sources and timestamps, and update as node views change.

## 19. Pre/Post-Remediation Production Checklist

### A. Root-Cause Isolation

- [ ] Identified RabbitMQ/Kubernetes/Operator versions, short/long node names, and affected vhosts/queues.
- [ ] Checked `cluster_status` from multiple nodes, not just Pods Ready.
- [ ] Obtained **per-quorum-queue member sets**, majority requirements, and queue leaders.
- [ ] Did not infer quorum queue replication factor solely from broker node count.
- [ ] Captured separate status for Khepri metadata majority on RabbitMQ 4.3+.
- [ ] Separated DNS resolution failures, EPMD/distribution port failures, and cookie/longname auth failures.
- [ ] Verified Pod FQDN, headless Service selector, EndpointSlices, Pod readiness, and CoreDNS/network policies.
- [ ] If `nxdomain` appeared at boot, evaluated negative DNS caching and endpoint timing.
- [ ] Verified both UDP/TCP 53, Erlang 4369/25672, and any custom ports.
- [ ] Did not replace stable Erlang node names with IPs on StatefulSets backed by PVCs.
- [ ] Distinguished queue consumer backlog from Raft follower replication lag.
- [ ] Collected logs/metrics on leader elections, follower recovery, disk IOPS/CPU/network.

### B. Protecting Majority and Data

- [ ] Paused rolling upgrades, scale-downs, and node drains while quorum is unhealthy.
- [ ] Ran `check_if_node_is_quorum_critical` prior to every voluntary stop.
- [ ] Checked `RabbitmqCluster.status.quorumStatus` while accounting for reconciliation timing limits.
- [ ] Confirmed PDB and topology spread/anti-affinity match actual Pod placement.
- [ ] Never force-deleted quorum-critical Pods or deleted PVCs/Raft logs to "restart fresh."
- [ ] Did not execute `reset/force_reset/forget_cluster_node/shrink` without recovery approval.
- [ ] When majority was missing, prioritized recovering **original members + persisted identities/data**.
- [ ] If multiple members suffered permanent data loss, escalated to DR/vendor and RPO decision makers.
- [ ] Never forced a minority to accept writes or attempted split-brain "fixes" via hacks.
- [ ] Avoided deploying new releases while a follower is catching up with tight capacity.

### C. Application and Capacity

- [ ] Producer enables publisher confirms, mandatory returns, and retains records in outbox until ACK.
- [ ] Outcomes categorized into ACK+routed, NACK, UNROUTABLE, and UNKNOWN.
- [ ] Retries preserve business `eventId`, generate distinct `attemptId`s, and use backoff/jitter with bounded in-flight.
- [ ] Consumer performs manual/container ACK after DB commit with inbox idempotency.
- [ ] Retry/DLX/DLQ have explicit owners and avoid hot requeue loops that overload the broker.
- [ ] During lost majority, avoid blindly scaling producers/consumers; restore Raft reachability.
- [ ] Checked disk/memory alarms, IOPS, network RTT, and CPU throttling.
- [ ] Avoided slamming the entire outbox immediately after reconnect; ramp up within capacity.
- [ ] Application metrics track publish UNKNOWN/returns, consumer redelivery, and oldest outbox age.

### D. Recovery Verification

- [ ] Pod self/peer DNS resolves reliably via the Erlang runtime to exact FQDNs.
- [ ] Nodes report consistent cluster views; EPMD/distribution work properly.
- [ ] Every critical queue has an elected leader, majority online members, and complete/healthy catch-up.
- [ ] No unexpected election churn or partition alarms remain.
- [ ] Operator status shows no uninvestigated critical/unavailable states; PDB/maintenance gates restored.
- [ ] Publisher confirms and actual routing with mandatory returns verified.
- [ ] Consumers commit/ACK normally, redeliveries drop, and handler p95/p99 meet SLOs.
- [ ] Backlog/source outbox age and DLQ are not growing abnormally.
- [ ] Outbox/inbox event IDs reconciled; duplicate physical deliveries produced no duplicate side effects.
- [ ] Incident report captures timeline, root cause, before/after configuration, owner, and follow-up preventive actions.

## 20. Self-Check Questions

1. Does having 3 Running Pods in a RabbitMQ cluster guarantee every quorum queue has 3 members?
2. What is the majority for queues with 1, 2, 3, 4, and 5 members?
3. Can a 3-member queue with only 1 reachable member accept confirmed writes?
4. In a 3-member queue, what happens if the leader is lost while 2 followers can still communicate?
5. What is the difference between **node unreachable** and **quorum queue lost majority**?
6. Why can running `rabbitmq-diagnostics cluster_status` on only one node be insufficient?
7. What does `rabbitmq-queues quorum_status` add that `cluster_status` cannot determine?
8. Why does RabbitMQ 4.3 introduce an additional metadata majority concern with Khepri?
9. What are the key differences in partition handling between 4.2 and 4.3?
10. Does `RabbitmqCluster.status.quorumStatus=ok (1 unavailable)` allow continuing to drain another node?
11. Why can `quorumStatus` become stale right after changing queue membership directly?
12. When should `check_if_node_is_quorum_critical` be used?
13. Does PodDisruptionBudget protect against voluntary disruptions or all failure types?
14. How does a Client ClusterIP Service DNS differ from a headless Pod FQDN?
15. What role does `orders-rmq-server-1.orders-rmq-nodes.messaging.svc.cluster.local` play in Erlang node identity?
16. Why might RabbitMQ nodes still fail to join a cluster even when Pod IPs are reachable?
17. When boot logs report `nxdomain`, what should you inspect in Service/EndpointSlice/CoreDNS?
18. How can negative DNS caching push a Pod into `CrashLoopBackOff` and then let it become Ready later?
19. Why must a NetworkPolicy permit UDP/TCP 53 in addition to AMQP ports?
20. Which port does EPMD normally use? What is the typical distribution port?
21. Why is opening `5672` between RabbitMQ Pods insufficient for peer-to-peer Raft?
22. What does the Erlang cookie do? Should it ever be printed to logs/CI?
23. When using FQDN node names, how must `RABBITMQ_USE_LONGNAME` be applied?
24. What does `resolve_hostname` verify differently from `getent`?
25. Why should you never arbitrarily change `RABBITMQ_NODENAME` on a Pod with an existing PVC?
26. How does follower catch-up lag differ from consumer queue `Ready` backlog?
27. Does a follower that has not yet caught up necessarily cause publisher unavailability if the leader and majority remain?
28. Which disk/network/CPU causes prolong follower catch-up?
29. Why can increasing publisher in-flight during disk saturation worsen lag?
30. When a 3-member quorum queue has only two members online, should you rolling-restart one of those two?
31. When majority is lost, why is `force_reset`/deleting Raft files dangerous?
32. If a node is partitioned while its PVC/data remains intact, what recovery approach should take priority?
33. Does Java Client automatic recovery automatically buffer and replay unconfirmed publishes?
34. Why must a publisher confirm timeout be treated as UNKNOWN rather than definitely FAILED?
35. Can a mandatory return and a confirm ACK occur together for an unroutable message?
36. When a consumer commits to the DB and then loses the ACK, how can redelivery cause duplicate side effects?
37. Why does an application need a unique inbox key based on the business `eventId`?
38. Does `up{job="rabbitmq-nodes"}=1` prove that queues have majority?
39. How does a target disappearing from service discovery look different from `up=0`?
40. What evidence is needed to conclude that a replica has caught up?
41. Why does adding a RabbitMQ node not guarantee existing queue member sets expand?
42. Once network DNS recovers, why wait for Raft catch-up before continuing upgrades?
43. How can a resource alarm cause publish timeouts even while quorum remains healthy?
44. Why can you not close an incident based solely on `Pods Ready=3/3`?
45. What are the four pillars that must be verified before declaring full recovery?

## 21. References

Official documentation changes substantially **between RabbitMQ 4.1, 4.2, and 4.3**, especially around Khepri and partitions. Before executing recovery actions, record the running version and consult the matching branch docs:

- [RabbitMQ — Quorum Queues: Raft, Members, Leader Election and Catch-up](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Clustering and Network Partitions (RabbitMQ 4.3+)](https://www.rabbitmq.com/docs/partitions)
- [RabbitMQ — Network Partitions (RabbitMQ 4.2)](https://www.rabbitmq.com/docs/4.2/partitions)
- [RabbitMQ — Clustering Guide: Erlang Cookie, Names, Ports](https://www.rabbitmq.com/docs/clustering)
- [RabbitMQ — Cluster Formation and Peer Discovery](https://www.rabbitmq.com/docs/cluster-formation)
- [RabbitMQ — Networking: Erlang Resolver and Node Names](https://www.rabbitmq.com/docs/networking)
- [RabbitMQ — Troubleshooting Network Connectivity](https://www.rabbitmq.com/docs/troubleshooting-networking)
- [RabbitMQ — Quorum and Operational Health Checks](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Upgrading RabbitMQ (Quorum Critical Checks)](https://www.rabbitmq.com/docs/upgrade)
- [RabbitMQ — RabbitmqCluster Operator: Using Operator](https://www.rabbitmq.com/kubernetes/operator/using-operator)
- [RabbitMQ — Cluster Operator: Quorum Status Monitoring](https://www.rabbitmq.com/kubernetes/operator/quorum-status)
- [RabbitMQ — Cluster Operator Troubleshooting (DNS NXDOMAIN)](https://www.rabbitmq.com/kubernetes/operator/troubleshooting-operator)
- [RabbitMQ — Monitoring in Kubernetes](https://www.rabbitmq.com/kubernetes/operator/operator-monitoring)
- [RabbitMQ — Prometheus Metrics and Family Filters](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability and Publisher Recovery](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Java Client API Guide: Automatic Recovery](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Tutorial 7 (Java): Publisher Confirms](https://www.rabbitmq.com/tutorials/tutorial-seven-java)
- [Spring AMQP — RabbitTemplate and Publisher Confirm Callbacks](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Listener Containers and Manual ACK](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring Boot — RabbitMQ AMQP 0-9-1](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Kubernetes — StatefulSets and Stable Pod Identity](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)
- [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/)
- [Kubernetes — Services, Headless Services and EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes — Pod Disruptions and PodDisruptionBudgets](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
