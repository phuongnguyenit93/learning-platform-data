# Pod Disruption Budgets and One-Node-at-a-Time RabbitMQ Maintenance

## Lesson Objectives

A three-node RabbitMQ cluster running on Kubernetes can keep serving most workloads while one node undergoes maintenance, **but only when topology, online replica counts, and surviving node capacity permit**. A Kubernetes `PodDisruptionBudget` (PDB) caps how many Pods can be *evicted* concurrently during voluntary maintenance. RabbitMQ also provides **quorum-critical** checks, **maintenance mode**, and **graceful shutdown** to block unsafe operations on quorum queues, streams, or consensus-backed metadata stores.

If miscoordinated—for example, setting a PDB yet running force-delete, stopping two Pods together, slashing `terminationGracePeriodSeconds`, or starting maintenance when a replica is already offline—Java/Spring AMQP apps can still suffer disconnects, publisher confirm timeouts, stalled consumers, or unavailable quorum queues.

This lesson belongs to the **Deployment** chapter of the RabbitMQ module. After this lesson, you will be able to:

1. Distinguish **Kubernetes node drain**, **RabbitMQ node drain**, **PDB**, **`preStop` hooks**, and **readiness**.
2. Configure a PDB accurately for a three-node `RabbitmqCluster`, inspect `disruptionsAllowed`, and recognize PDB limits.
3. Verify RabbitMQ **quorum health** before maintaining each node without equating `Ready` Pods with per-queue replica majorities.
4. Execute **one-at-a-time maintenance** on Kubernetes/Cluster Operator and understand how VM/systemd differs.
5. Define **go/no-go** gates, post-restart verification, rollbacks for prolonged stalls, and impact monitoring on publishers/consumers.
6. Design staging tests proving quorum holds, data avoids duplicate processing, and recovery targets are met.

> **Scope:** Examples focus on RabbitMQ 4.x, Kubernetes `policy/v1` API, and the RabbitMQ Cluster Operator. Hook behavior, CRD fields, and defaults can vary by Operator version. Before production operations, inspect the **actual generated** StatefulSet/Pod configs and RabbitMQ/Kubernetes release notes.

## 1. A Single Maintenance Action Spans Multiple Layers

```text
               Operator / automation
                         |
         +---------------+----------------+
         |                                |
  Kubernetes control plane        RabbitMQ Cluster Operator
         |                                |
  PodDisruptionBudget              RabbitmqCluster CR
         |                         StatefulSet / PVC
      Eviction API                        |
         |                          Pod lifecycle
   kubectl drain NODE            preStop / termination
         |                                |
         +----------------+---------------+
                          |
                   RabbitMQ node A
              quorum checks / drain / stop
                          |
                   Broker cluster B, C
                          |
              Java / Spring AMQP clients
             reconnect / confirms / ack
```

Four terms to distinguish:

| Term | Controlled By | Protects What | What It Does **Not** Guarantee |
| --- | --- | --- | --- |
| **PodDisruptionBudget** | Kubernetes Eviction API | Limits **voluntary evictions** of selector-matched Pods | Does not inspect individual quorum queues; does not stop node crashes; does not directly gate StatefulSet rolling updates |
| **`kubectl drain <K8S_NODE>`** | Kubernetes | Cordons node, evicts workloads via Eviction API, awaits graceful termination | Does not automatically shift RabbitMQ queue leaders or restore quorum |
| **RabbitMQ `rabbitmq-upgrade drain`** | RabbitMQ CLI | Puts **broker node** into maintenance mode, stops client traffic, tries moving quorum queue leaders | Does not cordon/evict the Kubernetes Pod; does not alter PDBs or Kubernetes scheduling |
| **`preStop` hook + termination grace** | Kubelet and Pod/Operator | Lets the app run safe shutdown checks before process termination | Cannot stop power loss/VM crashes; bounded by finite grace time |

**Never confuse the two "drain" commands:** `kubectl drain` targets a **Kubernetes worker node** via the Eviction API; `rabbitmq-upgrade drain` targets a **RabbitMQ broker node** inside RabbitMQ.

On Operator-managed Kubernetes, **normally prefer Kubernetes-native flows and Operator-provided hooks** rather than running uncoordinated delete/restart sequences. VM/systemd setups use `rabbitmq-upgrade drain` directly inside their runbook.

## 2. Prerequisite: Real Quorum of Queues, Streams, and Metadata

Consider a three-node cluster:

```text
                     RabbitMQ cluster orders-rmq
                  +---------------------------------+
                  |                                 |
                  |  orders-rmq-server-0 (Node A)   |
                  |       quorum leader Q           |
                  |                                 |
                  |  orders-rmq-server-1 (Node B)   |
                  |       quorum follower Q         |
                  |                                 |
                  |  orders-rmq-server-2 (Node C)   |
                  |       quorum follower Q         |
                  +---------------------------------+

Quorum queue Q has replica set {A, B, C}
Raft majority = floor(3/2) + 1 = 2 replicas online
```

If B and C are healthy, stopping A triggers a leader election and the queue keeps running on 2/3 replicas after a brief pause. Yet if C is already offline, stopping A leaves only B (1/3)—**no quorum remains**. PDB and readiness show Pod availability, while final safety demands inspecting **each queue/stream's replica set and internal health**.

| Online Replicas of Queue Q | Safe Write Capacity (3-Replica Group) | Maintenance Action |
| --- | --- | --- |
| **3/3** | Has majority; tolerates one replica loss | May **consider** stopping one node after preflight |
| **2/3** | Retains majority, zero redundancy left | **Never stop another** node hosting an online replica |
| **1/3** | No majority | Halt maintenance and restore quorum |
| **0/3** | Zero replicas online | Follow incident recovery runbook, never rolling maintenance |

Having three RabbitMQ Pods **does not automatically** give every queue three replicas. A queue might be a non-replicated classic queue, a single-replica quorum queue, or placed unevenly. Quorum queues and streams have **separate** replica groups; metadata storage (such as Khepri) also maintains its own quorum.

### 2.1. Never Confuse Availability with Consistency

Quorum queues use consensus to safeguard data. Without majority, the minority cannot safely accept normal commits. Actions like "shrink replicas/force-delete to unblock" can cause unrecoverable data loss.

Having majority is only **necessary**, not sufficient: the two remaining nodes must also hold enough CPU, RAM, disk IOPS, network, and FD headroom for shifted connections, leader changes, quorum replication, and backlogs.

## 3. PodDisruptionBudget: Purpose, Authority, and Limits

`PodDisruptionBudget` is a Kubernetes `policy/v1` resource selecting Pods by label selector and declaring **one of two** constraints:

- `minAvailable`: minimum Pods that must remain healthy/available after eviction.
- `maxUnavailable`: maximum Pods allowed unavailable after eviction.

For a three-Pod cluster targeting one-node-at-a-time maintenance, these two snippets are typically equivalent:

```yaml
# Variant A — choose one or the other, never set both together:
spec:
  minAvailable: 2
```

```yaml
# Variant B — used in the full manifest below:
spec:
  maxUnavailable: 1
```

`maxUnavailable: 1` is usually clearer if replica count changes. **Never set both `minAvailable` and `maxUnavailable` simultaneously.** Kubernetes computes budgets from Pod status and the controller's desired replicas. With percentages, Kubernetes **rounds up**, so use integers when you need strictly "one Pod."

### 3.1. What a PDB Can and Cannot Prevent

| Event | Directly Gated by PDB? | Explanation |
| --- | --- | --- |
| `kubectl drain` worker node using Eviction API | **Yes** | Eviction is rejected/waits if budget would be exceeded |
| Voluntary API eviction | **Yes** | Eviction API enforces the PDB |
| Physical node/VM sudden crash | **No** | Involuntary disruption; Pods can be lost even with budget = 0 |
| `OOMKilled`/container crash | **No** | PDB cannot stop process death |
| Direct `kubectl delete pod` | **Not guaranteed** | Direct deletion bypasses Eviction API budget checks |
| Force delete `--grace-period=0 --force` | **No** | Skips graceful shutdown and risks breaking quorum |
| StatefulSet/Deployment rolling update | **Not directly gated** | Update controller uses its own strategy; unavailable Pods still consume budget |
| RabbitMQ queue with one replica | **Cannot make it HA** | PDB does not replicate messages or add quorum replicas |

**Conclusion:** PDB is a **guardrail against concurrent voluntary evictions**, not a complete high-availability solution. Pair it with replica placement/quorum checks, StatefulSet update strategies, Operator `preStop`, proper storage, and client recovery.

### 3.2. Healthy Pods, Remaining Budget, and Real Math

Assuming `spec.replicas = 3` and PDB `maxUnavailable = 1`:

| Pod States | Expected Budget | Safe to Maintain Another Node? |
| --- | --- | --- |
| 3 Ready and PDB state synced | `disruptionsAllowed = 1` | Can proceed **if RabbitMQ quorum checks PASS** |
| 2 Ready, 1 NotReady | `disruptionsAllowed = 0` | **No** |
| 1 Ready, 2 NotReady | `disruptionsAllowed = 0` | Incident—do not perform maintenance |
| 3 Ready yet one quorum replica failed | PDB may still report 1 | **No**—never rely on PDB alone; check live quorum |

`disruptionsAllowed` reflects evictions allowed **at the moment the PDB controller last observed state**, not a future promise. Inspect `currentHealthy`, `desiredHealthy`, `expectedPods`, and `observedGeneration`; if out of sync, wait and recheck.

### 3.3. Watch Out for Empty Selectors and `unhealthyPodEvictionPolicy`

In `policy/v1`, an **empty selector** can match **every Pod in the namespace**. Never deploy a PDB with `selector: {}` or unverified labels.

PDB supports `unhealthyPodEvictionPolicy`, such as `IfHealthyBudget` and `AlwaysAllow`. Kubernetes recommends considering `AlwaysAllow` so stuck unhealthy Pods do not block drains forever. For RabbitMQ, however, a `NotReady` Pod may still hold a critical replica; **never use this setting to bypass quorum checks**. With the Operator, keep hooks and live quorum checks active and change policies only after understanding full impacts.

## 4. Creating a PDB for the RabbitMQ Cluster Operator

Suppose RabbitMQ CR `orders-rmq` runs in namespace `messaging`. First check Pod labels:

```bash
kubectl -n messaging get pods --show-labels
kubectl -n messaging get rabbitmqclusters orders-rmq
kubectl -n messaging get statefulsets
```

Inspect the exact labels **generated by the Operator**. RabbitMQ Cluster Operator docs use selector `app.kubernetes.io/name: <RabbitmqCluster resource name>`. The example assumes cluster Pods carry:

```text
app.kubernetes.io/name=orders-rmq
```

PDB manifest:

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

**Only create the PDB after verifying the selector matches the exact RabbitMQ Pods you intend to protect.** Never guess the selector solely from the StatefulSet name, and never accidentally target Java/Spring AMQP app Pods instead of the broker.

Verify and apply:

```bash
# Preview: read-only check on cluster, deletes nothing
kubectl -n messaging get pods \
  -l app.kubernetes.io/name=orders-rmq -o wide

# Once manifest is reviewed and saved:
kubectl apply -f rabbitmq-pdb.yaml

# Verify live budget and conditions
kubectl -n messaging get pdb orders-rmq-pdb
kubectl -n messaging describe pdb orders-rmq-pdb
kubectl -n messaging get pdb orders-rmq-pdb -o yaml
```

Targeting 3 Pods, expected pre-maintenance output is:

```text
NAME              MIN AVAILABLE   MAX UNAVAILABLE   ALLOWED DISRUPTIONS
orders-rmq-pdb    N/A             1                 1
```

This is **illustrative output**, not output captured from a live cluster.

**Never assume a PDB exists automatically just because a `RabbitmqCluster` CR was created.** Operator docs note PDB creation is **optional** and may be operator/admin-managed. Run `kubectl get pdb` before relying on its protection.

## 5. RabbitMQ Cluster Operator: `preStop` and Termination Grace

PDB tracks Pod availability only; the Operator must also coordinate stopping the **RabbitMQ process**. The Cluster Operator manages StatefulSet, PVCs, and Pods across their stateful lifecycle. Per current Operator/Upgrade docs:

- Operator-generated StatefulSets include a **`preStop` hook** for graceful, quorum-aware shutdown.
- `preStop` waits on **`online quorum plus one`** so stopping this node will not strip majority from any queue/stream.
- `terminationGracePeriodSeconds` gives the hook enough budget. Operator docs note a **default of 604800 seconds (7 days)** so the grace period does not expire while waiting on quorum; this is a protective ceiling, **not** an expectation that normal shutdowns take seven days.
- The Operator commonly uses a **TCP readiness probe on the AMQP port** and omits a liveness probe; overly deep readiness checks can deadlock cluster boots and rolling restarts.

### 5.1. Why Must Termination Grace Be Long Enough?

```mermaid
sequenceDiagram
    participant O as Operator / kubectl
    participant K as Kubelet
    participant P as RabbitMQ Pod A
    participant C as RabbitMQ Nodes B,C

    O->>K: Eviction / termination of Pod A
    K->>P: Run preStop hook
    P->>C: Check online queue/stream quorum
    alt Sufficient quorum if A stops
        C-->>P: Safe to leave cluster temporarily
        P-->>K: preStop completes
        K->>P: Send stop signal and wait for graceful termination
    else A is quorum-critical
        C-->>P: Insufficient quorum if A stops
        Note over P,K: preStop waits to protect data
        Note over O: Operator must restore quorum first
    end
```

If another node is down and Pod A is the final member maintaining majority, the hook will **wait indefinitely**. That is a safety feature, not a reason to default to `kubectl delete pod --force --grace-period=0`.

### 5.2. Inspecting Operator-Generated Configuration

```bash
# View RabbitmqCluster and Operator status
kubectl -n messaging get rabbitmqclusters orders-rmq -o yaml

# Inspect live StatefulSet without hand-editing it
kubectl -n messaging get statefulsets
kubectl -n messaging get statefulset orders-rmq-server -o yaml

# View lifecycle hook, readiness, and termination grace on a Pod
kubectl -n messaging get pod orders-rmq-server-0 -o yaml
```

StatefulSet/Pod names are **examples matching common Operator naming**; substitute actual names from `kubectl get` if different. All commands above are **read-only** verification checks.

**Never** hand-edit an Operator-managed StatefulSet expecting reconciliation not to overwrite it. When changing resources, termination grace, or rolling settings, update the **`RabbitmqCluster` CR** via Operator-supported fields and verify the regenerated manifests.

### 5.3. `quorumStatus` in the `RabbitmqCluster` CR

Supporting Operator versions populate:

```yaml
status:
  quorumStatus: "ok"
```

Common values:

| `status.quorumStatus` | Interpretation | Safe for Maintenance? |
| --- | --- | --- |
| `ok` | No quorum-critical node detected | Proceed to **live checks** |
| `ok (1 unavailable)` | At least one node could not be checked | **Investigate** before stopping anything |
| `quorum-critical: <pod>` | Stopping the named Pod breaks quorum | **Do not stop that Pod** |
| `quorum-critical: ... (N unavailable)` | Critical member present and unreachable node(s) | **Halt maintenance**, recover cluster |
| `unavailable` | Unable to assess quorum / cluster not ready | **Do not maintain** |

Quick check (if supported by your Operator version):

```bash
kubectl -n messaging get rabbitmqcluster orders-rmq \
  -o jsonpath='{.status.quorumStatus}{"\n"}'
```

`quorumStatus` updates during reconciliation loops, **not in real time**; it can lag by minutes or show `unavailable` on Management API/TLS/network issues. It is a **decision aid**, not a replacement for running `rabbitmq-diagnostics check_if_node_is_quorum_critical` right before action. The field alone **does not block Pod deletion**; enforcement comes from `preStop` and how eviction runs.

## 6. Preflight: What Must Be Checked Before Any Maintenance

Assume:

```text
Kubernetes namespace:  messaging
RabbitmqCluster:       orders-rmq
RabbitMQ pods:         orders-rmq-server-0/1/2
Node slated to stop:   orders-rmq-server-0
Kubernetes worker:     worker-a.example.internal
Critical queue:        orders.created.q (quorum, 3 replicas)
```

### 6.1. Checking Kubernetes and PDB

```bash
kubectl -n messaging get rabbitmqclusters orders-rmq
kubectl -n messaging get pods -o wide \
  -l app.kubernetes.io/name=orders-rmq
kubectl -n messaging get pdb orders-rmq-pdb
kubectl -n messaging describe pdb orders-rmq-pdb

# Live StatefulSet and update/ready conditions
kubectl -n messaging get statefulsets
kubectl -n messaging get events --sort-by=.metadata.creationTimestamp
```

**Kubernetes Go/No-Go:**

- Expected three Pods present, all healthy/Ready, and PVCs `Bound`.
- PDB selects the right Pods with `disruptionsAllowed >= 1`.
- No other Pod `Terminating` and no concurrent rollout/update.
- Another Kubernetes worker has capacity for the replacement Pod and compatible PV/PVC zone attachment.
- No overlapping planned drains/cluster upgrades affecting RabbitMQ.

If PDB shows `disruptionsAllowed = 0`, **never raise `maxUnavailable` to force maintenance**. Find out why a Pod is NotReady, readiness fails, selector/replicas mismatch, or an eviction/rollout is active.

### 6.2. Checking RabbitMQ Cluster and Live Quorum

On the Pod slated to stop, via `kubectl exec`:

```bash
# Check cluster, node names, network partitions, maintenance state
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmqctl cluster_status

# Check cluster resource alarms
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics alarms

# Critical: exit code MUST be 0 on the exact node SLATED TO STOP
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics check_if_node_is_quorum_critical

# Inspect specific critical queue, leader, and online members
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-queues quorum_status \
  --vhost orders-prod orders.created.q
```

Outcomes:

- If `check_if_node_is_quorum_critical` exits **non-zero**, **do not stop** this node; identify affected quorum queues/streams and restore online replicas first.
- If a queue lacks its planned replica count, never infer queue safety from `Pod Ready`.
- Also check quorum queue **initial replica synchronization** after recent membership changes or added nodes per your version's runbook/CLI.
- If the broker has memory/disk alarms, client reconnects or replica catch-up can worsen pressure. Clear resource alarms first.

**Never use `rabbitmq-upgrade await_online_quorum_plus_one` as an unbounded read-only health check without a timeout:** it **blocks** waiting for quorum, making it suited to `preStop`/automated runbooks. For immediate pre-maintenance checks, run `check_if_node_is_quorum_critical` and check its exit code.

### 6.3. Checking Applications and Data

- Java/Spring AMQP publishers configure multiple broker endpoints or health-checked LBs, with confirms enabled and pending events tracked.
- Consumers use manual ack, support reconnect/recovery, and handle redeliveries idempotently.
- Queue backlog/DLQ is not spiking abnormally; zero poison-message retry storms.
- Surviving nodes have capacity for shifted connections, CPU, RAM, disk, and Raft replication.
- Backup/restore plan, rollback/cancellation steps, and active dashboard monitoring ready.

Begin maintenance **only when Kubernetes + RabbitMQ quorum + application readiness** all pass.

## 7. Runbook A — Maintaining a Kubernetes Worker Node

Applies when a RabbitMQ Pod sits on a worker node needing OS/kernel/host maintenance. When the Cluster Operator provides quorum-safe `preStop`, **use the Kubernetes Eviction API via `kubectl drain`** so the hook orchestrates safe shutdown.

### Step A1 — Verify the Right Node

```bash
kubectl get nodes -o wide
kubectl -n messaging get pod orders-rmq-server-0 -o wide
kubectl -n messaging get pdb orders-rmq-pdb
```

Verify the exact Kubernetes worker name for `NODE` in `kubectl drain`. **Kubernetes worker names are not** RabbitMQ node names (`rabbit@...`) and do not match Pod names.

### Step A2 — Execute a Single Drain

```bash
# IMPACT: run only inside an approved maintenance window after preflight PASSES.
# worker-a.example.internal must be the exact worker running the target Pod.
kubectl drain worker-a.example.internal --ignore-daemonsets
```

`kubectl drain` cordons the worker, tries evicting managed Pods via the Eviction API, and waits for graceful termination. If the Eviction API blocks due to PDB, drain retries/waits—**never pass `--disable-eviction` to bypass PDB**.

In production, draining affects **all eligible workloads on that worker**, not just RabbitMQ. Check other Pods/PDBs on the host to avoid unintended service impacts. `--delete-emptydir-data` deletes ephemeral data on Pods using `emptyDir`; **never** add that flag without auditing Pods first. RabbitMQ data directories must never reside on `emptyDir` when durability is required.

### Step A3 — Watch Pod Shutdown and Broker Health

```bash
# Run from a second monitoring terminal during drain
kubectl -n messaging get pods -o wide \
  -l app.kubernetes.io/name=orders-rmq
kubectl -n messaging describe pdb orders-rmq-pdb

# Inspect cluster status from a surviving healthy RabbitMQ Pod
kubectl -n messaging exec orders-rmq-server-1 -- \
  rabbitmqctl cluster_status
kubectl -n messaging exec orders-rmq-server-1 -- \
  rabbitmq-diagnostics alarms
```

Watch for:

- Critical queues/streams keep quorum.
- Publisher connections on the stopped Pod reconnect to surviving nodes; confirm latency may blip briefly.
- Consumers continue or recover cleanly; redeliveries can occur for unacked messages.
- Broker PVC data **stays intact**; the replacement Pod schedules only where workers/zones/storage permit.

**A Pod lingering in `Terminating` is not automatically a bug:** `preStop` may be waiting on quorum. Inspect status, events, logs, and `quorumStatus`; **never force-delete** without identifying why it waits and accepting data consequences.

### Step A4 — Finish Host Maintenance and Return the Worker

Once `kubectl drain` finishes and planned host work completes:

```bash
# IMPACT: run only once the host is healthy again
kubectl uncordon worker-a.example.internal

# Inspect Pods, StatefulSet, PDB, and cluster
kubectl -n messaging get pods -o wide \
  -l app.kubernetes.io/name=orders-rmq
kubectl -n messaging get statefulsets
kubectl -n messaging get pdb orders-rmq-pdb
```

If the replacement Pod already started on another worker, uncordoning does not move it back; do not delete the Pod merely "to rebalance." Wait for replica sync, queue health, consumer recovery, and metrics to stabilize before maintaining the next worker.

## 8. Runbook B — Rolling Restart/Upgrade of RabbitMQ Pods

RabbitMQ version/config/Operator upgrades typically update the **`RabbitmqCluster` CR or Operator-managed deployment**. Key rules:

- Let the **RabbitMQ Cluster Operator** drive StatefulSet/Pod rollouts; never hand-edit the underlying StatefulSet where Operator reconciliation applies.
- Verify valid RabbitMQ upgrade paths, feature flags, Erlang compatibility, and plugin compatibility. Never jump versions blindly.
- Roll **one node at a time**, waiting for each restarted node to stabilize before advancing.
- Optionally rebalance queue/stream leaders after maintenance if skewed; this is a separate operation with its own impact.

### 8.1. PDB Is Not the Sole Safety Lock for Rolling Updates

Kubernetes **does not directly use PDBs to gate** rolling updates of workload controllers like StatefulSets. Rolling Pods still consume `disruptionsAllowed`, yet StatefulSet update strategies and hooks actually control shutdowns.

Therefore:

1. Maintain a PDB to block **external voluntary evictions** during rollouts.
2. Verify the Operator-generated StatefulSet update strategy and pod management policy.
3. Keep `preStop` quorum safety checks and termination grace intact.
4. Apply changes through the Operator CR via versioned upgrade workflows; never manually restart multiple Pods together.
5. Check quorum/replica health after every single Pod update.

If considering `kubectl rollout restart statefulset/orders-rmq-server` while the Operator reconciles, verify impacts against an approved runbook; **do not treat it as the default substitute for Operator-managed upgrades**.

### 8.2. Pre-, Mid-, and Post-Rollout Verification Pattern

```bash
# Before:
kubectl -n messaging get rabbitmqcluster orders-rmq -o yaml
kubectl -n messaging get pods -o wide -l app.kubernetes.io/name=orders-rmq
kubectl -n messaging get pdb orders-rmq-pdb

# During CR/Operator-managed rollout:
kubectl -n messaging get pods -w
kubectl -n messaging get events --sort-by=.metadata.creationTimestamp

# After Pod returns:
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmqctl cluster_status
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics alarms
```

For each Pod, verify it is **`Ready`**, accepting connections, queue/stream replicas are online with no abnormal sync backlog, and `check_if_node_is_quorum_critical` clears the next node. Never make "`Pod Ready`" your sole criterion to advance: TCP readiness passes before all replicas finish syncing.

### 8.3. Why Never Shrink `terminationGracePeriodSeconds` to a Few Seconds?

A quorum-critical Pod may need to wait for another node to recover; with too short a grace period, kubelet kills the process before `preStop` finishes. Operator docs note a long **604800-second** default for safety. Shorten it only after understanding workload sync/recovery times, maintenance windows, and data risks.

**If a rollout hangs, treat it as a signal to check quorum and storage**, never force-deleting Pods just to push deployment progress ahead of data safety.

## 9. Runbook C — Maintaining a RabbitMQ Node on VM/systemd

For VM clusters **lacking Kubernetes PDBs**, use RabbitMQ's built-in maintenance mode to minimize disruption:

### Step C1 — Check Node and Quorum

```bash
rabbitmqctl -n rabbit@rmq-a cluster_status
rabbitmq-diagnostics -n rabbit@rmq-a alarms

# Non-zero exit => DO NOT stop A
rabbitmq-diagnostics -n rabbit@rmq-a \
  check_if_node_is_quorum_critical

rabbitmq-queues -n rabbit@rmq-a \
  quorum_status --vhost orders-prod orders.created.q
```

### Step C2 — Enter Maintenance Mode

```bash
# IMPACT: node A stops accepting clients, closes existing connections,
# and attempts to transfer quorum queue leaders elsewhere.
rabbitmq-upgrade -n rabbit@rmq-a drain

# Observe cluster status from another node
rabbitmqctl -n rabbit@rmq-b cluster_status
```

Per RabbitMQ docs, `drain`:

- Suspends client connection listeners.
- Closes existing client connections so apps reconnect to other nodes.
- Attempts to move quorum queue leaders/primary replicas if safe to do so.
- Marks the node in maintenance mode so it is deprioritized for new leader placement.

**Does not prevent dropped TCP connections:** every client connected directly to the drained node must reconnect. Unresolved publisher confirms and consumer acks must follow at-least-once semantics.

### Step C3 — Stop, Maintain, and Restart

```bash
# Only on the target VM after preflight and drain finish
sudo systemctl stop rabbitmq-server

# After maintenance finishes
sudo systemctl start rabbitmq-server

# Verify
rabbitmq-diagnostics -n rabbit@rmq-a status
rabbitmqctl -n rabbit@rmq-b cluster_status
rabbitmq-diagnostics -n rabbit@rmq-b alarms
```

Restarting a node **automatically exits maintenance mode**. If canceling maintenance after `drain` **without restarting**, run:

```bash
rabbitmq-upgrade -n rabbit@rmq-a revive
```

`revive` returns the node to normal service; it does not necessarily move queue leaders back to node A. Wait for the node and replicas to recover before maintaining B or C.

### 9.1. Never Mix VM Procedures Arbitrarily into Kubernetes

**Important warning:** running `rabbitmq-upgrade drain` **manually before** `kubectl drain` in a PDB-protected cluster closes listeners, turning the Pod **`NotReady`**, dropping PDB `disruptionsAllowed` to `0`, and preventing the Eviction API from evicting that exact Pod. Therefore, on Operator/Kubernetes deployments, use the **Operator-provided workflow** and `preStop` safety—or follow an explicitly coordinated PDB runbook—never copy raw VM runbooks blindly onto Operator-managed Pods.

## 10. Impact on Java and Spring AMQP Publishers/Consumers

PDBs do not seamlessly "migrate" live TCP connections between nodes. When a RabbitMQ Pod stops:

- Publishers/consumers with sockets connected to that Pod see connection close/socket errors and must **reconnect** to another Pod/endpoint.
- Connections to other nodes stay open yet may see confirm latency spikes while quorum queue leaders re-elect.
- Publishers missing `basic.ack` confirms enter an **unknown** state: the message may have committed while the confirm was lost. Retrying can create duplicates.
- Consumers that committed business state before `basic.ack` was lost can receive redeliveries after recovery. Idempotency is required.
- **Publisher confirms ≠ consumer acknowledgements ≠ business transaction commits.**

### 10.1. Resilient Spring Boot Configuration

Lab/private network example:

```yaml
spring:
  rabbitmq:
    addresses: rmq-a.internal:5672,rmq-b.internal:5672,rmq-c.internal:5672
    virtual-host: orders-prod
    username: orders_app
    password: ${RABBITMQ_PASSWORD}
    requested-heartbeat: 20s
    connection-timeout: 10s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 50
        concurrency: 4
```

In Kubernetes, `addresses` can target a Service/LB or multiple failover broker endpoints; never hardcode only the single Pod slated to stop. Production requires TLS (typically AMQPS 5671), CA chains, and hostname verification; plaintext 5672 here is not a production security baseline.

Spring-managed `CachingConnectionFactory` and listener containers provide built-in recovery; never spawn duplicate consumers inside reconnect callbacks. Keep pending events in an outbox, track confirm correlation, and retry with backoff.

### 10.2. Manual ACK and Idempotency Across Pod Failover

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

public class OrderEventConsumer {
    private final OrderService orderService;

    public OrderEventConsumer(OrderService orderService) {
        this.orderService = orderService;
    }

    @RabbitListener(queues = "orders.created.q")
    public void onMessage(Message message, Channel channel)
            throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();

        // processOnceFromJsonBody: hypothetical business method that
        // extracts eventId from payload and commits business state +
        // processed_message_id in the same database transaction.
        orderService.processOnceFromJsonBody(message.getBody());

        // Ack on the exact channel that received delivery, after DB commit.
        channel.basicAck(tag, false);
    }
}
```

This **illustrates execution order**, not a complete app. If the business handler throws, your listener/error handler must trigger bounded retry/DLQ per policy; never ACK failed work. Delivery tags are valid only on the channel that received the message; after reconnect, never attempt to ack using stale tags on a new channel.

## 11. Monitoring to Decide Whether to Stop the Next Node

Suggested per-node and application dashboard signals:

| Layer | Signal | Go / No-Go |
| --- | --- | --- |
| Kubernetes | Pod `Ready`/`Terminating`, PDB `disruptionsAllowed`, nodes/PVCs/events | Zero unexpected down Pods; budget allows **one** eviction |
| Operator | `RabbitmqCluster.status.quorumStatus`, reconciliation health | No node quorum-critical or abnormally `unavailable` |
| RabbitMQ | `cluster_status`, network partitions, online quorum/stream members, leader health | Healthy replica sets, zero lost quorum |
| RabbitMQ resources | Memory/disk alarms, free disk headroom, CPU, FDs, replication traffic | Not risking publisher blocks or restarts |
| App publishers | Connection close/recovery, confirm ack/nack/timeout, pending outbox | Unknown outcomes not growing uncontrolled |
| App consumers | Ack success/s, unacked, redeliveries, DLQ, oldest event age | Processing continues; backlog/catch-up within limits |
| Latency | Confirm latency p95/p99, end-to-end processing lag | Within defined SLO or back to baseline after each node |

**Decision rule:** Only maintain the next node once the prior Pod recovered (or remaining online replicas safely allow stopping another), quorum health checks pass, **and** resources have headroom. In a three-node cluster, the simplest, safest rule is to **wait until all three nodes are healthy again** before stopping the next one.

### 11.1. Essential Alerts

- PDB `disruptionsAllowed = 0` during a maintenance window expecting evictions.
- Pod stuck `Terminating` with status showing quorum-critical.
- Unscheduled RabbitMQ node down or cluster network partition.
- Quorum queue/stream has an offline replica or no leader.
- Rising publisher confirm timeouts/nacks or blocked state.
- Rising Ready/unacked backlogs, message age, or DLQ/redeliveries.
- Memory/disk alarms or dangerously low PVC headroom.
- Replica resynchronization incomplete while automation tries stopping the next node.

Never hardcode one short timeout across every cluster. Quorum replica sync duration depends on backlog size, disk/IOPS, network, and RabbitMQ version.

## 12. When Maintenance Stalls: Safe Troubleshooting

| Symptom | Possible Cause | Diagnosis and Safe Action |
| --- | --- | --- |
| `kubectl drain` waits due to PDB `disruptionsAllowed=0` | Another Pod `NotReady`; active eviction; wrong selector/replicas | `describe pdb`, `get pods -o wide`; heal broken Pod first, **never bypass PDB** |
| RabbitMQ Pod `Terminating` for a long time | `preStop` waiting on quorum, PVC/I/O, or blocked shutdown | Check `quorumStatus`, live quorum checks/logs; recover replicas instead of force-deleting |
| PDB `disruptionsAllowed=1` yet quorum check FAILS | Queue/stream replicas placed unevenly or member broken | Halt maintenance, check `quorum_status` and replica health; **quorum check takes priority** |
| 3 Pods `Ready` yet queue lacks leader | TCP readiness does not guarantee queue/stream state | Diagnose Raft leaders, replicas, partitions; pause maintenance |
| Replacement Pod `Pending` | Lack of CPU/memory, anti-affinity/zone, PVC attach failure | `describe pod`, `get pvc`, storage events; fix capacity/scheduling |
| Restarted Pod boots yet never `Ready` | DNS/node names, Erlang cookie, plugins, file permissions, TLS, or recovery | Inspect Pod logs/events, `rabbitmq-diagnostics`, and PVC data |
| Post-rollout RabbitMQ version incompatibility | Unsupported upgrade path/feature flags/Erlang/plugins | Halt rollout, check release notes and recovery plan; never blindly downgrade |
| Publishers disconnected en masse | LB/backends or RabbitMQ drain closed listeners | Verify reconnect hosts/TLS, outbox, confirms; throttle retry storms |
| Consumers receive duplicate messages | Lost ACK or channel reconnect | Dedupe by `eventId`, manual ack after DB commit |
| Memory/disk alarm after one Pod stops | Surviving nodes overloaded by failover or replica catch-up | Postpone maintenance, throttle publishers, safely expand capacity |

### 12.1. When Must You **Never** Force-Delete?

Never force-delete if:

- The Operator marks the Pod `quorum-critical`.
- Only bare majority remains and the target node holds one of those surviving replicas.
- The PVC is still attached or you cannot confirm the old RabbitMQ process exited—risking dual writers and data corruption.
- The cluster has an active network partition or unclear membership/recovery state.
- No recovery plan exists and data owners have not accepted message loss.

If `preStop` hangs, **investigate which component lost quorum first**. "Deleting it so it stops hanging" is not a quorum fix. Force deletion belongs only in a dedicated disaster-recovery runbook after evaluating data impact and recovery preconditions.

## 13. Staging Tests: Does the PDB Actually Protect the Cluster?

Use a three-node staging cluster with three-replica quorum queues, simulated payloads, and publisher/consumer apps using confirms and manual ACKs.

### 13.1. Scenario 1 — Single Voluntary Eviction

1. Verify three Pods `Ready`, PDB `maxUnavailable: 1`, `disruptionsAllowed: 1`, and quorum checks `PASS`.
2. Drain the Kubernetes worker holding one RabbitMQ Pod via the Eviction API.
3. Verify the Pod stops through `preStop`, peers keep quorum, and connected clients reconnect.
4. Measure brief pauses in publisher confirms, consumer deliveries, redeliveries, and queue backlog.
5. Bring the node/Pod back, wait for full replica health, and verify PDB `disruptionsAllowed` returns to 1.

**Expected result:** never two concurrent voluntary evictions from the same PDB; broker-confirmed and business-committed data suffers zero corruption thanks to confirms/acks/idempotency.

### 13.2. Scenario 2 — One Node Already Missing

1. In an **isolated lab**, simulate one Pod becoming `NotReady` or legitimately evicted.
2. Verify PDB reports `disruptionsAllowed = 0` for the three-Pod, `maxUnavailable: 1` cluster.
3. Run RabbitMQ quorum-critical checks on the next candidate node.
4. Evaluate `kubectl drain` per the lab runbook; the PDB must reject/block a second eviction.
5. Restore the Pod and replica health **before ending the test**.

**No need to force-delete Pods** to demonstrate PDB behavior: the goal is observing the budget and Eviction API protection in action.

### 13.3. Scenario 3 — PDB Does Not Block Involuntary Failures

In the lab, simulate an unexpected node outage (never force-delete production). Observe that PDB **cannot stop the outage**, `currentHealthy` drops, queues continue if majority survives, and no further voluntary evictions should occur during recovery.

### 13.4. Scenario 4 — Rolling Updates and `preStop`

Verify the Operator-managed rolling update workflow:

- Before moving to the next node, Operator/Pod lifecycle waits for safe conditions.
- While a node has not synced replicas, inspect `quorumStatus` and live quorum.
- Never slash `terminationGracePeriodSeconds` just to run tests faster.
- Collect time series to measure **actual** rollout duration rather than inventing arbitrary SLAs.

### 13.5. Sample Test Report Template

| Field | Record |
| --- | --- |
| RabbitMQ / Operator / Kubernetes versions | Exact versions and upgrade path tested |
| Topology | Pod count, quorum queues/streams, replica placement |
| PDB | Selector, `maxUnavailable`, allowed disruptions before/during/after |
| Quorum | Output of `check_if_node_is_quorum_critical` before every eviction |
| Kubernetes | Events, Pod `Ready`/`Terminating`, PVC bind/attach |
| Application | Confirm latency, pending outbox, ack rate, redeliveries/DLQ |
| Capacity | CPU/RAM/disk/FD on surviving two nodes and replica sync |
| Outcome | Data integrity, event lag SLO, rollback notes, lessons learned |
| Remaining risk | Untested scenarios: AZ loss, disk fault, WAN partition |

## 14. Go/No-Go Checklist and Review Questions

### 14.1. Pre-Node Checklist

- [ ] Only **one** RabbitMQ maintenance activity running; no parallel Operator/StatefulSet rollouts.
- [ ] RabbitMQ cluster status healthy, zero partitions, critical quorum queues/streams have full online replicas.
- [ ] `check_if_node_is_quorum_critical` passes cleanly on the target node.
- [ ] Zero incomplete initial replica syncs or missing replicas.
- [ ] `policy/v1` PDB selects the **right Pods**, with `disruptionsAllowed >= 1` when using Kubernetes Eviction API.
- [ ] StatefulSet/Operator `preStop`, `terminationGracePeriodSeconds`, PVCs, and readiness verified.
- [ ] Surviving nodes have CPU/RAM/disk/FD/network headroom for shifted load.
- [ ] Publisher confirms, manual consumer ACKs, retry/idempotency, and client reconnects tested.
- [ ] Zero memory/disk alarms or rapidly growing backlog/DLQ.
- [ ] Rollback/cancellation steps, on-call owner, dashboards, and maintenance window defined.
- [ ] After each node: Pods and quorum healthy, replica sync finished, and latency/backlog back to baseline **before stopping the next node**.

### 14.2. Self-Check Questions

**Q1.** Three-Pod RabbitMQ cluster, PDB `maxUnavailable=1`. One Pod is `NotReady`, two are `Ready`. Should you maintain another Pod?

> **No.** PDB normally drops to `disruptionsAllowed=0`; stopping another risks breaking majority on three-replica quorum queues. Recover the Pod and verify quorum first.

**Q2.** Does a PDB keep a RabbitMQ quorum queue online if a Kubernetes worker crashes unexpectedly?

> **No.** PDB controls **voluntary evictions** only; crash survival depends on replica counts, placement, quorum, and surviving node capacity.

**Q3.** Are `kubectl drain worker-a` and `rabbitmq-upgrade drain` the same command?

> **No.** One cordons/evicts Pods on a Kubernetes node; the other puts a RabbitMQ broker node into maintenance mode, stops listeners, and tries shifting queue leaders.

**Q4.** Does a PDB `maxUnavailable=1` directly gate a Kubernetes StatefulSet rolling update?

> **No.** Workload controllers follow their own update strategy. Unavailable Pods reduce available PDB budget, yet PDB does not directly enforce StatefulSet rollout pacing.

**Q5.** A Pod is stuck `Terminating` because `preStop` awaits quorum. Should you run `--grace-period=0 --force`?

> **Not by default.** Identify which replica is missing/quorum-critical and recover it. Force-deleting risks breaking quorum and losing data.

**Q6.** Is RabbitMQ Cluster Operator `quorumStatus=ok` enough to stop a Pod immediately?

> **Not enough.** `quorumStatus` updates per reconciliation loop and can be stale. Run live `check_if_node_is_quorum_critical`, check PDB, readiness, PVCs, and resource headroom.

**Q7.** After `rabbitmq-upgrade drain` on a VM, do you need `revive` once the node restarts cleanly?

> **No.** Restarting exits maintenance mode automatically. `revive` is for canceling maintenance without restarting.

**Q8.** A RabbitMQ Pod is `Ready`, yet a quorum queue has no leader or a follower is still syncing. Is it safe to move to the next Pod?

> **No.** TCP readiness does not guarantee queue replica state. Wait for full quorum/replicas and sync before proceeding.

**Q9.** A publisher missed its confirm when a Pod stopped. Can you assume the message was not saved before retrying?

> **No.** The quorum may have committed it while the confirm was lost. Safe retries require stable message IDs, an outbox, and consumer idempotency.

**Q10.** Why shouldn't you run RabbitMQ `drain` manually before `kubectl drain` in a PDB cluster without a coordinated runbook?

> Because RabbitMQ `drain` stops listeners and makes the Pod `NotReady`, dropping PDB `disruptionsAllowed` to `0` so the Kubernetes Eviction API **blocks evicting that Pod**. On Operator setups, prefer Kubernetes-native flows and built-in `preStop` hooks.

## References

- [RabbitMQ — Using the Cluster Kubernetes Operator](https://www.rabbitmq.com/kubernetes/operator/using-operator): `RabbitmqCluster`, PDB `maxUnavailable: 1`, `preStop`, and termination grace.
- [RabbitMQ — Quorum Status Monitoring](https://www.rabbitmq.com/kubernetes/operator/quorum-status): `status.quorumStatus`, quorum-critical classification, and `preStop` hook interaction.
- [RabbitMQ — Upgrading RabbitMQ](https://www.rabbitmq.com/docs/upgrade): rolling upgrades, `check_if_node_is_quorum_critical`, `await_online_quorum_plus_one`, `drain`/`revive`, and client reconnection.
- [RabbitMQ — rabbitmq-upgrade CLI](https://www.rabbitmq.com/docs/man/rabbitmq-upgrade.8): maintenance and quorum check commands.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft majority, leader elections, replicas, and data safety.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): RabbitMQ node health/readiness and Kubernetes probe recommendations.
- [Kubernetes — Specifying a PodDisruptionBudget](https://kubernetes.io/docs/tasks/run-application/configure-pdb/): `policy/v1`, `minAvailable`, `maxUnavailable`, selectors, and budget behavior.
- [Kubernetes — Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/): voluntary/involuntary disruptions, Eviction API, and rolling update limits.
- [Kubernetes — Safely Drain a Node](https://kubernetes.io/docs/tasks/administer-cluster/safely-drain-node/): drain/uncordon procedure and graceful termination.
- [Kubernetes — kubectl drain](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_drain/): drain flags and warnings against bypassing the Eviction API.
- [RabbitMQ — Troubleshooting the Cluster Operator](https://www.rabbitmq.com/kubernetes/operator/troubleshooting-operator): Pod termination blocked by quorum-critical state and safe investigation.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): data guarantees when clients disconnect during maintenance.

**Takeaway:** A PDB **caps voluntary evictions**, yet **neither inspects RabbitMQ quorum nor stops crashes**. With the RabbitMQ Cluster Operator, pair `maxUnavailable: 1` (with verified selectors), Operator `preStop` quorum checks, adequate grace periods, and **strictly one-node-at-a-time maintenance**. Always check live quorum/replicas, wait for recovery, track Java/Spring confirms/acks, and never force-delete as a shortcut while shutdown awaits quorum.
