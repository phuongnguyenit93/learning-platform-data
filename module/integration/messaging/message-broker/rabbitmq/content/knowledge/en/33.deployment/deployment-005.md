# Readiness, Liveness, and Avoiding Misguided Broker Restarts

## 1. Context and Goals

This lesson belongs to the **Deployment** chapter of module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. In an asynchronous messaging system, publishers send messages through exchanges, queues, bindings, and routing; Java Client or Spring AMQP consumes with acknowledgements. Reliability also depends on publisher confirms, retries, dead-lettering, quorum queues, load limits, security, and cluster operability. A misconfigured health check can undermine these guarantees even when publisher and consumer code have zero bugs.

Consider a three-node RabbitMQ cluster in Kubernetes:

- `rabbit@rabbit-0`, `rabbit@rabbit-1`, and `rabbit@rabbit-2`, each with its own PersistentVolume.
- Queue `orders.critical` is a three-member quorum queue requiring a **2/3** majority.
- Several classic queues store data **only on their owning node**.
- Spring Boot producers use publisher confirms/returns; consumers ack after DB writes with idempotency.
- One node hits a **disk alarm** during peak hours, blocking publishers. The deployment's readiness probe runs `check_local_alarms`, and the liveness probe runs the exact same command.
- Kubernetes repeatedly kills and restarts the node under disk alarm; the restarted node has no time to catch up and still lacks disk space; producers retry, consumers redeliver, and the remaining two nodes take heavier load.

**The root problem was low disk space**, yet the liveness configuration turned resource pressure into a useless restart loop, reducing availability and risking loss of quorum.

This lesson answers: **when should a broker be pulled from traffic, when should you wait for it to self-recover, and when is restarting actually the right action?**

### 1.1. After This Lesson, You Will Be Able To

1. Distinguish the three Kubernetes probes—**startup**, **readiness**, and **liveness**—and their actual consequences.
2. Recognize **verification layers**: Erlang runtime, RabbitMQ application, TCP listeners, cluster metadata, quorum queues/streams, broker resource alarms, and end-to-end message flow.
3. Choose lightweight, low-false-positive probes for RabbitMQ; understand why **AMQP TCP readiness + no liveness probe** is RabbitMQ's recommended baseline.
4. Avoid the **StatefulSet `OrderedReady` + readiness requiring full broker boot** deadlock, especially when Khepri needs majority after a full-cluster outage.
5. Configure Kubernetes StatefulSet/Cluster Operator, PersistentVolumes, DNS, startup budgets, and graceful termination appropriately.
6. Use `rabbitmq-diagnostics`, management health endpoints, Prometheus, and logs to pinpoint the exact fault layer.
7. Separate **broker process**, **disk/memory alarms**, **quorum loss**, **network/DNS**, **TLS/auth**, and **consumer/backlog** issues.
8. Build a decision tree choosing **monitor / drain / retry / fix infrastructure / restart** rather than turning every bad signal into a liveness failure.
9. Design canary/fault-injection tests for failure modes, measuring recovery time and business event integrity.
10. Write runbooks with pre/post-restart gates to avoid message loss or redelivery storms.

> **Version scope:** Focuses on RabbitMQ **4.3+ with Khepri/Raft**, cross-checked against RabbitMQ **4.4** and current Kubernetes docs. RabbitMQ 4.2 and earlier may use the Mnesia metadata store; do not copy Mnesia partition recovery/`force_boot` tricks into 4.3+. Cluster Operator startup probe behavior depends on specific Operator/broker versions, detailed in the corresponding section.

## 2. Three Probes Are Three Different Operational Decisions

### 2.1. Meaning on the Kubernetes Side

| Probe | Question Asked | When Failure Threshold Is Reached | Should It Serve as a Business SLO? |
| --- | --- | --- | --- |
| **startupProbe** | Did the container finish starting within its allocated budget? | Kubelet **kills/restarts** the container; readiness/liveness stay paused until it passes | **No** |
| **readinessProbe** | Should this Pod be added to Service endpoints to accept new connections? | Pod marked **NotReady**, removed from matching Service traffic; container **keeps running** | **No**; it is only a traffic gate |
| **livenessProbe** | Is the process stuck in a broken state that **kill/restart** will fix? | Kubelet **kills/restarts** the container | **No**; should reflect genuinely unrecoverable failures only |
| **Monitoring/alerting** | Are cluster, queues, memory/disk, and end-to-end messaging meeting SLOs? | Fires alerts/tickets or triggers runbooks; **never kills the broker by default** | **Yes**, when metrics have matching semantics |

A readiness failure **does not** cause Kubernetes to restart the broker. A sustained liveness or startup failure **can**.

The startup probe runs only during startup; when configured, it temporarily **disables readiness/liveness checks** until startup passes. That helps slow-booting apps, yet for RabbitMQ, an overly short startup probe creates its own restart loop while the broker awaits metadata peers or replica sync.

### 2.2. Decision Model

```mermaid
flowchart TD
    S["An abnormal signal occurs"] --> Q{"Has the broker process itself died?"}
    Q -- Yes --> OS["Kubelet/OS process supervisor restarts per policy"]
    Q -- No --> R{"Is broker merely unready for new connections?"}
    R -- Yes --> RD["Readiness=false / pull new traffic; process stays up"]
    R -- No --> A{"Disk/memory alarm, backlog, quorum/network, DB?"}
    A -- Yes --> FIX["Preserve state; monitor, fix infra/cluster/app"]
    A -- No --> INV["Investigate exceptions, deadlocks/bugs, evidence"]
    INV --> DEAD{"Proof process is wedged and unrecoverable?"}
    DEAD -- Yes --> RESTART["Controlled change, verify quorum & backups before restart"]
    DEAD -- No --> FIX
```

Never build all three probes from one script like `rabbitmq-diagnostics check_running && check_alarms && check_virtual_hosts && synthetic_publish`. Such a script flags many problems that do **not share the same remediation**.

### 2.3. Disk Alarm Incident Example

```text
T0: Node A disk drops below RabbitMQ disk_free_limit.
T1: Broker raises disk alarm, triggers flow-control/blocks publishers.
T2: Probe runs check_local_alarms -> exits nonzero.
T3: If wired to liveness: kubelet restarts A.
T4: A reboots, disk is still full; alarm does not vanish.
T5: A must resync queues/logs, consuming even more disk/network.
T6: Probe fails again; restart loop continues.

Resolution:
  1. Alert on disk pressure.
  2. Protect quorum and keep node alive while viable.
  3. Expand disk/capacity, tune retention/backlog/producer ingress.
  4. Verify alarm self-clears per broker semantics.
  5. Reconcile confirms/acks—never restart solely due to an alarm.
```

A disk alarm is not a process crash. Restarting adds zero disk capacity and can trigger consumer redeliveries or follower catch-up load.

## 3. RabbitMQ Has Multiple Layers of "Healthy"

### 3.1. Conditions Being Checked

```mermaid
flowchart TB
    P["OS process / Erlang VM running"] --> Q["RabbitMQ application running"]
    Q --> L["AMQP TCP listener accepting connections"]
    L --> C["Khepri cluster metadata has majority"]
    C --> D["Quorum queue/stream members have their own majority"]
    D --> R["Exchanges + bindings + permissions working"]
    R --> X["Publisher confirms, consumer delivery/ack"]
    X --> B["Business DB/outbox/idempotency/SLO"]
```

This diagram shows **observation layers**; in practice one layer can partially work while another fails. For example:

- A node has port 5672 open while a quorum queue in another vhost lacks majority.
- Khepri cluster metadata has majority while a specific quorum queue on other nodes lacks majority.
- Broker accepts TCP yet app users fail login due to wrong password/vhost.
- Messages are delivered to consumers yet stay unacked due to a DB deadlock.
- A classic queue's definition still exists in metadata while the node holding that queue's data is offline.

**No single-node probe guarantees "all business transactions are fine."**

### 3.2. Comparing Common Checks

| Check | What It Proves | What It Does Not Prove | Where to Use |
| --- | --- | --- | --- |
| Process/PID | Container process exists | RabbitMQ app/AMQP listener ready | Kubelet `restartPolicy`/OS supervisor |
| `rabbitmq-diagnostics -q ping` | Erlang node responds and CLI authenticates with cookie | RabbitMQ app booted, cluster/queues have quorum | Investigation, not ideal readiness |
| `rabbitmq-diagnostics -q status` | RabbitMQ node/runtime summary | Full workload recovered | Investigation/manual checks |
| `rabbitmq-diagnostics -q check_running` | RabbitMQ application is running | Queues healthy, zero disk alarms | Investigation, not periodic liveness |
| `rabbitmq-diagnostics -q check_local_alarms` | Zero alarms on this node | Node will never need backpressure | Alerts/diagnostics; **never liveness** |
| `rabbitmq-diagnostics -q check_alarms` | Zero resource alarms on checked nodes | Business traffic actually processing | Monitoring, not node liveness |
| `rabbitmq-diagnostics -q check_port_listener 5672` | Listener registered on port | TCP handshake/AMQP login succeeds | Manual inspection |
| `rabbitmq-diagnostics -q check_port_connectivity` | TCP connections to listeners succeed | Protocol/auth/routing | TCP/network troubleshooting |
| Kubernetes `tcpSocket: 5672` | Pod AMQP TCP port accepts connections | TLS identity, user permissions, queue health | **Readiness baseline** |
| `rabbitmq-diagnostics -q check_virtual_hosts` | No failed vhost dependencies reported | Each queue has data/quorum | Alerts/diagnostics |
| `rabbitmq-diagnostics cluster_status` | Cluster members/running nodes view | All queue members/leaders healthy | Operational checks |
| `rabbitmq-queues quorum_status` | Member/leader state of **one** quorum queue | Other queues or app DB healthy | Queue-specific investigation |
| `rabbitmq-streams stream_status` | Stream leader/replicas of specific stream | Other AMQP queues healthy | Stream-specific investigation |
| Synthetic publish/consume | One messaging path actually works | Every queue/consumer/side effect healthy | **External monitoring/canary**, not liveness |

**`rabbitmq-diagnostics node_health_check` is a deprecated, intrusive legacy health check**; do not use it in new probes or dashboards. RabbitMQ recommends smaller checks with explicit meanings. See [RabbitMQ Monitoring](https://www.rabbitmq.com/docs/monitoring).

### 3.3. Cost of Exec/CLI Probes

Most `rabbitmq-diagnostics` commands connect over **Erlang distribution**, joining and leaving the distribution mesh on every invocation. Kubernetes `exec` probes also fork new processes. Running a bundle of CLI checks every 1–2 seconds across dozens of Pods burns CPU, RAM, and scheduler time while flooding logs.

Common consequences:

- High node CPU → check times out → false negative reported.
- Kubelet spawns concurrent `exec` calls → fork/process pressure spikes.
- CLI requires matching Erlang cookie/nodename; secret/hostname drift breaks the probe even when the listener still serves clients.
- An overly broad readiness check marks **all Pods NotReady**, emptying Service endpoints and triggering a client reconnect storm.

Therefore use **low-cost TCP readiness** and **dedicated Prometheus scraping** (commonly every 15–30 seconds per monitoring standards). Reserve CLI tools for runbooks and diagnostics—never turn them into restart-triggering watchdogs.

## 4. Recommended Baseline Configuration on Kubernetes

### 4.1. RabbitMQ Is a Stateful Workload

RabbitMQ maintains:

- Node identity bound to hostname/`RABBITMQ_NODENAME`;
- Data directory/PersistentVolume holding queue/stream data and metadata state;
- Erlang cookie, peer discovery, and inter-node mesh;
- Queue leaders, replicas, and consensus state;
- Persistent AMQP TCP connections disrupted if Pod addresses change.

Hence use **StatefulSet/PersistentVolumes** or the **RabbitMQ Cluster Operator**—never deploy production RabbitMQ as a stateless Deployment relying on liveness restarts. Never delete a PVC to "fix" an unready Pod.

### 4.2. Lightweight `readinessProbe` Example with `podManagementPolicy: Parallel`

**Illustrative config snippet** inside a **self-managed** StatefulSet (not a complete StatefulSet manifest):

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: rabbitmq
spec:
  serviceName: rabbitmq-headless
  replicas: 3
  # Critical: do not wait for the first Pod to become Ready before creating peers.
  podManagementPolicy: Parallel

  # selector, volumeClaimTemplates, template labels, Pod Security,
  # and RabbitMQ peer discovery must be configured separately.
  template:
    spec:
      terminationGracePeriodSeconds: 120
      containers:
        - name: rabbitmq
          image: rabbitmq:4.4-management
          ports:
            - name: amqp
              containerPort: 5672
          readinessProbe:
            tcpSocket:
              port: amqp
            periodSeconds: 10
            timeoutSeconds: 3
            failureThreshold: 3
            successThreshold: 1
          # Do not declare a livenessProbe just to check alarms/cluster state.
          # Kubelet still restarts the container if the main process exits
          # and Pod restartPolicy permits it.
```

**This is a fragment**; do not deploy directly since required fields and storage/security settings are omitted. `4.4-management` shows release tag format only; **production must pin an exact supported patch or digest** rather than assuming any tag is validated.

If AMQP uses TLS listener `5671` only, point readiness at the **active port**, never the disabled port 5672:

```yaml
# Replacement snippet inside container when TLS-only:
ports:
  - name: amqps
    containerPort: 5671
readinessProbe:
  tcpSocket:
    port: amqps
  periodSeconds: 10
  timeoutSeconds: 3
  failureThreshold: 3
```

TCP readiness **does not verify TLS certificates, AMQP SASL credentials, or topology**. It only checks whether the node accepts TCP connections on that port—which is precisely why it avoids overreacting to business-layer faults, rather than serving as an end-to-end guarantee.

### 4.3. Why a `livenessProbe` Is Usually Unnecessary

Per RabbitMQ monitoring documentation, the RabbitMQ Kubernetes Operator uses **TCP readiness** and **omits `livenessProbe`** as best practice. When the main process genuinely crashes/exits, Kubernetes restarts it per `restartPolicy` **without** needing a liveness probe.

Adding liveness checks like `check_alarms`, `check_virtual_hosts`, or synthetic publishes causes problems:

- Persistent disk/memory alarms do not vanish on restart.
- Network partitions/quorum loss require **restoring peers/network**, not killing surviving nodes.
- Brief traffic pauses during maintenance can trigger cascading false negatives.
- Restarting a node forces consumers to receive redelivered unacked messages.
- An otherwise healthy node unable to reach a monitoring backend gets killed over an external issue.

**Consider a liveness probe only if you can reliably detect an unrecoverable wedged state where restart is a proven remediation**, complete with thresholds, budgets, and quorum protections. By default, **having no liveness probe** is safer for RabbitMQ.

### 4.4. `startupProbe`: Optional, Must Not Trigger a Restart Loop

Kubernetes `startupProbe` gives slow-starting containers extra boot time before readiness/liveness run. However, **exceeding `startupProbe` failures kills the container**, unlike readiness.

If a startup gate is needed in a **self-managed StatefulSet**:

```yaml
# Example tuned to your own cluster's measured bootstrap time.
startupProbe:
  tcpSocket:
    port: amqp
  periodSeconds: 10
  timeoutSeconds: 3
  failureThreshold: 120  # roughly 20-minute budget at 10s intervals

readinessProbe:
  tcpSocket:
    port: amqp
  periodSeconds: 10
  timeoutSeconds: 3
  failureThreshold: 3
```

Pair with `podManagementPolicy: Parallel` so peers do not wait on the first Pod's startup/readiness. **120 × 10 seconds is an example**, not a universal standard; measure cold starts, log catch-up, Khepri majority, and failure cases.

If Kubernetes/Operator already configures a startup probe, **do not override it recklessly**. A startup check depending on target cluster size/metadata majority cannot pass until enough peers boot; with `Parallel` and a sensible budget, peers come up together. Raising thresholds indefinitely still will not fix real DNS/PVC/cookie errors.

### 4.5. Readiness Is Not a "Restart Trigger"

A `NotReady` Pod:

- Is removed from matching Kubernetes Service EndpointSlices, stopping **new connections** through that Service.
- May **keep existing TCP connections** open depending on Kubernetes dataplane, proxies/LBs, and clients.
- Does not close RabbitMQ connections/channels or migrate quorum queue leaders.
- Does not guarantee clients have another working endpoint; apps need reconnect logic, address lists, or load balancers.
- Does not fix `x-queue-type`, network partitions, or queue data issues.

Use readiness to divert new traffic and follow an **ops runbook** to resolve root causes. For maintenance, coordinate `rabbitmq-upgrade drain` and graceful shutdown—never treat `NotReady` as draining queue messages.

## 5. Cluster Operator: Let the Operator Manage Probes

### 5.1. Deployment Recommendation

RabbitMQ recommends the **RabbitMQ Cluster Kubernetes Operator** over DIY StatefulSets. The Operator manages stateful configs, replica scheduling, `preStop`, secrets, service routing, and rolling operations per supported releases.

When using the Operator:

1. Check both **Cluster Operator** and **RabbitMQ broker** versions.
2. Inspect the actual StatefulSet/Pod generated by the Operator: `readinessProbe`, `startupProbe`, `terminationGracePeriodSeconds`, `podManagementPolicy`, and `preStop`.
3. Configure via **`RabbitmqCluster` custom resource / documented overrides**.
4. Never `kubectl edit statefulset` directly and introduce drift: Operator reconciliation will overwrite it.
5. Do not assume newer Operator versions keep identical probe strategies from older releases.
6. Monitor `RabbitmqCluster.status.conditions` alongside Pod/EndpointSlice/queue health.

### 5.2. Recent Startup Probe Behavior to Check

Per current RabbitMQ Cluster Operator documentation:

- **Operator v2.22.0+** introduces a new startup probe mechanism.
- By default, the Operator uses HTTP health check `/api/health/checks/reached-target-cluster-size` when supported by the broker.
- That endpoint is available on **RabbitMQ 4.2.4+** and corresponding Tanzu backports.
- For brokers **older than 4.2.4**, annotation `rabbitmq.com/legacy-startup-probe: "true"` selects legacy behavior.

**This is Operator-version-specific**, unlike a simple DIY TCP-readiness manifest. Never copy the HTTP startup check into a DIY manifest without understanding authentication, restart budgets, and Operator peer discovery.

Example **`RabbitmqCluster` custom resource**:

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: RabbitmqCluster
metadata:
  name: orders-rabbitmq
spec:
  replicas: 3
  persistence:
    storage: 50Gi
  # Illustrative structure only; review defaults for
  # resources, security, anti-affinity, storageClass, and TLS.
```

When running an older broker image under a newer Operator, the legacy annotation may be needed:

```yaml
# ONLY when RabbitMQ version lacks the startup endpoint the Operator expects:
apiVersion: rabbitmq.com/v1beta1
kind: RabbitmqCluster
metadata:
  name: orders-rabbitmq
  annotations:
    rabbitmq.com/legacy-startup-probe: "true"
spec:
  replicas: 3
```

**Never apply the legacy annotation to RabbitMQ 4.3+/4.4 merely because you hit a startup timeout.** Find the root cause (majority, network, DNS, disk/PVC) and follow the Operator docs for your exact version.

### 5.3. PodDisruptionBudget and Graceful Termination

A `PodDisruptionBudget` (PDB) limits **voluntary evictions** during node maintenance or Kubernetes upgrades, yet:

- Does not stop physical server crashes, AZ outages, or network drops.
- Does not ensure queue quorum if queue replica placement is flawed.
- Does not stop a misconfigured liveness probe from killing containers.
- Does not replace `check_if_node_is_quorum_critical` prior to RabbitMQ node maintenance.

At Pod termination, the Operator's `preStop` can coordinate `rabbitmq-upgrade await_online_quorum_plus_one` and `drain`. DIY operators must implement equivalent majority checks, publisher/consumer impact handling, and sufficient termination budgets.

**Never use a PDB as an excuse to skip quorum checks or backups.**

## 6. Full-Cluster Restart Trap: `OrderedReady`, Khepri, and Majority

### 6.1. Why Can't the First Node Become Ready?

RabbitMQ **4.3+** stores metadata in **Khepri/Raft**. An existing three-node cluster A/B/C requires a **2/3 majority** to elect a Khepri leader and complete metadata startup after a full cluster stop.

```mermaid
flowchart TD
    STOP["A/B/C all stopped"] --> A["StatefulSet OrderedReady creates Pod A"]
    A --> WAIT["A waits for Khepri metadata majority 2/3"]
    WAIT --> R["Readiness needs TCP AMQP listener or check_running"]
    R --> FAIL["A stays NotReady"]
    FAIL --> BLOCK["Kubernetes does not create B until A is Ready"]
    BLOCK --> WAIT
```

**This is a deployment deadlock**, not evidence of data corruption. When StatefulSet waits for Pod 0 to become Ready before creating Pod 1, yet RabbitMQ needs a second peer to reach majority, both wait on each other forever.

### 6.2. How to Avoid the Deadlock

1. Use `podManagementPolicy: Parallel` on the RabbitMQ StatefulSet.
2. Keep **stable node names**, PersistentVolumes matched to Pod ordinals, and consistent Erlang cookies.
3. Use proper peer discovery/DNS; check Kubernetes headless services and CoreDNS.
4. Start enough nodes in parallel so Khepri reaches majority instead of waiting for node A to finish booting before creating B.
5. Let readiness reflect the **TCP listener**, not an end-of-chain business check.
6. After recovering from an outage, wait for quorum queues/streams to catch up and clients to reconnect before declaring the workload recovered.
7. Never "fix" this via `rabbitmqctl reset`, `force_reset`, deleting PVCs, or changing node names.

**Never try to fix this deadlock by raising readiness `initialDelaySeconds`.** If B is never created until A is Ready, waiting longer never breaks the circular dependency.

### 6.3. Metadata Majority Differs from Queue Majority

Suppose a five-node cluster A/B/C/D/E hosts queue `orders.critical` with quorum members A/D/E only.

```text
Khepri cluster: A B C D E => majority 3/5.
Orders quorum:  A D E     => majority 2/3.

Currently A/B/C are running; D/E have not booted yet:
  Khepri: 3/5 -> metadata operations can proceed.
  orders.critical: 1/3 -> queue lacks majority.

Pods A/B/C can be TCP Ready while orders.critical remains unavailable.
```

Conclusion: **Pod-level readiness does not replace queue-level quorum health**. Never force Pods A/B/C into a restart loop just because a queue on D/E hasn't recovered; bring up the right queue members and monitor/alert per queue.

### 6.4. Classic Queue Loses Its Data-Owning Node

In RabbitMQ 4.x, classic queues are not replicated like quorum queues. If node C holds a classic queue and permanently loses its disk, nodes A/B still know the queue definition in metadata, yet **hold no copy of that classic queue's messages to recover**.

Restarting A/B will not restore C's classic data. You must:

- Restore node C with its original data directory if safe/feasible.
- Or rely on backups/DR/outbox and business replay plans.
- Migrate critical HA workloads to an appropriate queue type in a **separate migration**.
- Reconcile publisher confirms, message IDs, and consumer DB commits.

## 7. Resource Errors: Never "Cure" Alarms by Restarting

### 7.1. Disk Alarm

RabbitMQ enforces a free-disk watermark to avoid running completely out of space. When a disk alarm triggers, publishers are **blocked/backpressured**; consumers can still run depending on state and policy.

**Root causes:** large message backlogs, quorum/stream replica logs, retention, growing DLQs, slow disks, undersized PVCs, or exhausted filesystem free space.

```bash
# Read-only; evaluate per node:
rabbitmq-diagnostics alarms
rabbitmq-diagnostics check_local_alarms

# Runtime summary:
rabbitmq-diagnostics status

# Queue backlogs by vhost:
rabbitmqctl list_queues -p /shop \
  name type messages_ready messages_unacknowledged consumers
```

**Correct actions:**

1. Confirm disk alerts via Prometheus/OS `df -h` and RabbitMQ alarms, verifying the exact PVC mount.
2. Protect data: never `purge`/delete critical queues just to clear the alarm.
3. Expand PVC/disk capacity if supported, or perform a backed-up storage expansion procedure.
4. Reduce ingress via backpressure/rate-limiting; let healthy consumers drain backlog.
5. Review retention policies and DLQ ownership; delete data only under approved policies.
6. Verify disk alarm clears, publisher confirms resume, and queue age drops.
7. Restart only if an independent root cause exists **that restarting actually fixes**, after verifying quorum and data safety.

A node under a disk alarm can still be liveness-healthy; liveness should never depend on the free-disk watermark.

### 7.2. Memory Alarm

Crossing the memory watermark triggers broker flow control; common causes include many connections/channels, queues/processes, huge messages, high prefetch/unacked counts, management caches, and GC/heap pressure.

```bash
# For investigation only—do not run every second in liveness:
rabbitmq-diagnostics memory_breakdown --unit MB
rabbitmq-diagnostics alarms
rabbitmq-diagnostics status
```

**Correct actions:** inspect node/Pod memory limits, VM memory, Erlang VM allocations, producer rates, consumer prefetch, high-cardinality metrics, or queue backlogs; tune capacity, backpressure, concurrency, and limits using benchmarks.

**Never** raise/lower the memory watermark or set `livenessProbe.failureThreshold=1` to "fix" alarms. Restarting temporarily clears memory while leaving traffic patterns intact—the issue returns alongside queue re-elections and recovery traffic.

### 7.3. High CPU, Garbage Collection, or Slow I/O

High p95 CPU on a node can cause `rabbitmq-diagnostics` or HTTP health endpoints to time out. That **does not prove** the broker is deadlocked.

- Reduce sampling/CLI probe frequency.
- Check OS CPU throttling, Erlang scheduler run queues, disk latency, and queue leaders.
- Check connection/channel churn, TLS handshakes, and topology redeclare loops.
- Check publisher rate vs. consumer ack rate and retry storms.
- If the broker is still making progress (acked/confirmed counts rising), **do not treat a probe timeout as a dead process**.

If there is solid evidence the Erlang VM is genuinely **wedged with zero progress**, gather diagnostics/logs/heap/scheduler evidence per runbook before restarting a single node safely without breaking quorum.

## 8. Network and Identity: An Unready Pod Does Not Mean RabbitMQ Has a Bug

### 8.1. Common Misattributed Error Groups

| Symptom | Actual Fault Layer | Do First |
| --- | --- | --- |
| `nxdomain` when Erlang node seeks peers | DNS/CoreDNS/headless service/caching | Check DNS and peer discovery |
| `no_epmd_port`, inter-node connection refused | Erlang distribution/network/firewall | Check EPMD port 4369, distribution port, and NetworkPolicies |
| `Invalid challenge reply` or cookie mismatch | Erlang cookie/nodename/permissions | Compare secrets/cookies; never rename nodes arbitrarily |
| Broker boots like a fresh empty node | Changed PVC mount, hostname, or data dir | Preserve original storage; verify identity before any reset |
| TLS handshake/`ACCESS_REFUSED` in Java client | CA/SAN/user/vhost/permissions | Fix security configuration; do not blindly restart broker |
| Quorum queue has no leader | Queue replica majority missing | Read `quorum_status` and recover missing members |
| Consumer stops subscribing after deploy | Spring `@RabbitListener`, auth, queue declaration | Inspect client logs, DLQ, queue, and connections |
| Publisher blocked by alarm on one node | Disk/memory flow control | Fix capacity/ingress; avoid restart loops |

### 8.2. Hostname and PVC Issues

RabbitMQ node identity depends on the node name bound to host identity. Kubernetes StatefulSets generate stable names such as `rabbitmq-server-0.rabbitmq-nodes.default.svc.cluster.local`. Changing hostname or mapping the wrong PVC causes:

- Erlang node fails to recognize old peers.
- RabbitMQ boots with a new empty data directory.
- Existing queue/stream data on the old directory is left behind.
- Khepri cluster identity may conflict with old members.
- Liveness restarts cannot fix data sitting at the wrong path.

Runbook:

1. Inspect the Operator-generated Pod YAML/StatefulSet, checking node names and `volumeMounts`.
2. Inspect PVC/PV bindings, mounted disk contents, and file permissions; **delete nothing**.
3. Compare `RABBITMQ_NODENAME`, `RABBITMQ_MNESIA_DIR`/data directory, and hostname against pre-change records.
4. Check Erlang cookie, peer DNS, and network.
5. If the node already booted with the wrong identity, halt further changes and run incident data recovery—do not reset surviving peers holding data.

### 8.3. TLS and Authentication Misconfigurations

A broker can remain Ready on TCP while producers/consumers fail because:

- Client does not trust the CA or certificate SAN misses the hostname.
- `amqp://` URI is used against TLS port `5671`, or vice versa.
- Credentials were rotated while the app has not refreshed.
- User lacks `read` on queue, `write` on exchange, or vhost access.
- Spring Boot container reconnects to the wrong Service endpoint.

Restarting RabbitMQ **will not fix wrong credentials in Java/Spring**. Clients must reconnect/recover; publishers handle unknown confirms; consumers handle acks/redelivery/idempotency.

```text
Kubernetes broker readiness: PASS (port 5671 open).
TLS client handshake: FAIL (hostname mismatch).
AMQP login: did not occur.
Business readiness: FAIL.

Correct action: fix client/certificate SAN/DNS/truststore—
do not kill RabbitMQ because an app failed authentication.
```

## 9. Quorum Loss: Repeated Restarts Make It Worse

### 9.1. Khepri Raft Metadata

RabbitMQ 4.3+ uses Khepri exclusively as its metadata store. Raft needs cluster majority to update metadata and complete startup in many full-cluster restart scenarios:

- 3 nodes → majority 2;
- 5 nodes → majority 3;
- 2 nodes → majority 2, tolerating zero node failures.

If only A survives in cluster A/B/C, **A cannot create majority by restarting itself**. Recover B or C with its existing node identity/data, or follow Khepri disaster recovery when members are permanently lost.

### 9.2. Quorum Queues and Streams Have Separate Consensus Groups

```text
Cluster nodes: A B C D E
Khepri: A B C online, 3/5 majority => metadata healthy.

Quorum queue payments:
  Members: C D E
  Online:  C (1/3)
  Queue 2/3 majority: LOST.

=> Restarting A or B does not help queue payments.
=> Recover D or E, or follow queue-level recovery per docs.
```

Inspect with:

```bash
rabbitmq-diagnostics cluster_status
rabbitmq-queues quorum_status -p /shop payments
rabbitmq-streams stream_status -p /shop audit.events

# Before stopping a node for maintenance:
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

Never run `reset`, `force_reset`, `forget_cluster_node`, or `force_boot` from legacy Mnesia guides to fix Khepri quorum loss unless following an official Khepri recovery runbook for your exact release.

### 9.3. Per-Queue Readiness Belongs Outside Pod Readiness

Why shouldn't `readinessProbe` run `quorum_status` across 500 queues?

1. High CPU/metadata/CLI overhead.
2. One broken queue marks **every Pod** NotReady if the probe checks cluster-wide state.
3. All client endpoints vanish, even for healthy queues.
4. Taking all Pods NotReady adds zero replicas back to the broken queue.
5. In multi-tenant brokers, one tenant's DLQ/backlog blocks every other tenant.
6. Topology/membership changes cause flapping probes.

**Track per-queue majority/leaders via monitoring and alerts**, paired with DR/runbooks—never embed them in node TCP readiness.

## 10. Application-Side Faults: Broker Restarts Do Not Fix Consumers

### 10.1. Spring AMQP Running Slowly

Suppose:

```text
RabbitMQ Ready = 0
RabbitMQ Unacked = 1,000
Consumers registered = 50
Spring listener p95 duration = 12 seconds
Business DB pool = exhausted
```

The queue is not stuck idle; messages are delivered to consumers awaiting ACK. Restarting RabbitMQ forces all 1,000 Unacked deliveries to redeliver, piling load and duplicate attempts onto an already choked DB.

**Right approach:** fix DB pools/transactions, reduce prefetch or listener concurrency when downstream is saturated, and measure business completion rates and backpressure. Never restart the broker "to push Unacked back to Ready."

### 10.2. Publishers Missing Confirms

When a connection drops before the broker's publisher confirm arrives, the publish outcome is **UNKNOWN**: the broker may have persisted the message yet lost the confirm, or never committed it.

- Keep event IDs/outbox state and retry under control.
- Consumers must be idempotent, tolerating redeliveries/duplicate publishes.
- Never use readiness/liveness as a substitute for publisher confirms/returns.
- If a confirm ACK arrives yet the message misses the queue, inspect `mandatory`/returns and exchanges/bindings—do not assume the broker needs a restart.
- Alert on publisher `NO_ROUTE` returns to fix routing/topology.

### 10.3. Retry/DLQ Storms and Backpressure Are Business Symptoms

An invalid message continuously failing with `basicNack(requeue=true)` triggers a hot retry loop. Both broker and consumer CPU spike, causing readiness/liveness probes to time out as a secondary symptom.

Remediation:

- Separate transient vs. permanent failures.
- Configure bounded retries, backoff/delay, and DLX/DLQ.
- Use poison-message handling, quorum delivery-limit, or dead-lettering per queue type/version.
- Track redelivery rates and business event IDs, not just total deliveries/s.
- Throttle input rates/scale consumers with measurements instead of restarting the cluster to clear loops.

**Message reliability and health probes are separate domains:** message safety requires confirms, acks, durability/quorum, outbox, and idempotency; probes only manage traffic routing and container lifecycle.

## 11. Observability Layer: Separate Metrics, Probes, and Synthetic Monitoring

### 11.1. Three Questions to Avoid False Alerts

| Question | Right Mechanism | Do Not Use |
| --- | --- | --- |
| Does the broker node still accept AMQP TCP? | TCP readiness | Full queue listing + DB query on every probe |
| Is the broker/cluster low on resources/quorum? | Prometheus, diagnostics, logs, alerts | Liveness fail → auto-restart |
| Are orders completing end-to-end within SLA? | Synthetic publish/consume + business metrics | Pod `Ready` as sole proof |

Prometheus metrics usually come from the `rabbitmq_prometheus` plugin on port `15692`; broker-side metrics and Spring Actuator/Micrometer listener metrics are distinct data sources.

### 11.2. Metrics to Monitor

| Group | Example Signals | When to Alert |
| --- | --- | --- |
| Node/Pod stability | Restarts, `OOMKilled`, `lastState`, `CrashLoopBackOff` | Unexpected spikes outside planned changes |
| RabbitMQ app readiness | AMQP TCP listener reachable, EndpointSlice membership | Sustained Pod `NotReady`, dropping endpoints |
| Cluster metadata | Expected vs. running nodes, Khepri majority | Metadata operations timing out |
| Quorum/stream health | Leader, online members, member sync, stream coordinator | Lost majority/leader |
| Resource alarms | Disk/memory alarms, free disk, memory used | Publishers blocked or nearing threshold |
| Client connections | Connection churn, AMQP auth failures, heartbeat disconnects | Reconnect storms |
| Queue health | Ready, Unacked, consumers, publishes/acks, redeliveries | Growing backlog, stuck consumers, DLQ growth |
| Publisher outcomes | Confirms/nacks/returns/UNKNOWN, confirm p95 | Slow broker or broken routing |
| Application | Spring listener p95, business commits, outbox age, idempotency skips | End-to-end SLO degradation |
| Storage/network | IOPS, latency, filesystem pressure, inter-node RTT | Slow fsync/replication |
| Probe stability | Readiness transitions, startup failures, probe runtime | Flapping probes, false negatives |

### 11.3. CLI Commands for Investigation, Not Liveness

```bash
# Deep checks. DO NOT embed all of these in a 5-second probe.
rabbitmq-diagnostics -q ping
rabbitmq-diagnostics -q check_running
rabbitmq-diagnostics -q status
rabbitmq-diagnostics -q listeners
rabbitmq-diagnostics -q alarms
rabbitmq-diagnostics -q check_local_alarms
rabbitmq-diagnostics -q check_port_listener 5672
rabbitmq-diagnostics -q check_virtual_hosts
rabbitmq-diagnostics cluster_status
rabbitmq-diagnostics check_if_node_is_quorum_critical

rabbitmqctl list_queues -p /shop \
  name type messages_ready messages_unacknowledged consumers

rabbitmq-queues quorum_status -p /shop orders.critical
rabbitmq-streams stream_status -p /shop audit.events
```

When TLS-only, check listener `5671` instead. Many CLI commands require the Erlang cookie and OS/CLI privileges; a CLI auth failure **does not automatically mean the broker AMQP listener is down**.

### 11.4. Analyzing `kubectl` When a Pod Is NotReady/Restarting

```bash
# Read-only commands; substitute your namespace/Pod names:
kubectl -n messaging get pods -o wide
kubectl -n messaging describe pod rabbitmq-server-0
kubectl -n messaging logs rabbitmq-server-0 -c rabbitmq --tail=200

# Fetch logs from the container prior to restart (if any):
kubectl -n messaging logs rabbitmq-server-0 \
  -c rabbitmq --previous --tail=200

# Inspect StatefulSet and generated Pods:
kubectl -n messaging get statefulset
kubectl -n messaging get endpointslices

# Inspect Operator-managed cluster resource:
kubectl -n messaging get rabbitmqclusters
kubectl -n messaging describe rabbitmqcluster orders-rabbitmq
```

Pod/CR names in examples are **illustrative**; the Operator follows its own naming conventions. Start from Pod Events, `Last State`, `Reason`, and `Restart Count` to separate:

- Probe failed;
- `OOMKilled`;
- Main process exit/crash;
- `ImagePullBackOff`;
- DNS failure;
- PVC `Pending`/mount error;
- Node pressure/eviction;
- Deployment image/secret change and rollback.

### 11.5. Distinguishing `OOMKilled` from `memory_alarm`

- **RabbitMQ memory alarm:** broker proactively backpressures publishers at the watermark; process stays alive and data remains safe.
- **Kubernetes `OOMKilled`:** kernel/container runtime killed the process for exceeding its memory limit; this is **process death**, and kubelet restarts per `restartPolicy`.

These two can be related yet **are not identical**. On `OOMKilled`, investigate container memory limit vs. actual usage, Erlang memory config, system reserves, and backlog/connection churn instead of letting restarts loop indefinitely. On a memory alarm alone, fix capacity/traffic rather than killing the node.

## 12. Runbook: Deciding Whether to Restart the Broker

### 12.1. The "Restart Is a Conditional Option" Rule

Only consider restarting when there is **evidence** the RabbitMQ process is stuck in a state unrecoverable by less disruptive remedies, or during **planned maintenance/upgrades** with quorum verified. Never translate "missed SLO" directly into "process deserves to be killed."

**Mandatory stop gate:** If cluster majority is lost, data directories/PVCs are unverified, or the target node is quorum-critical, **do not restart further** merely to turn a Pod status table green.

### 12.2. Decision Matrix

| Symptom | Restart Broker? | Reason and Correct Action |
| --- | --- | --- |
| Main RabbitMQ process crashed/exited | Kubelet/service manager restarts per policy; triage if recurring | Collect logs/exit code, check memory/disk, apply patches |
| Erlang VM truly wedged, zero progress confirmed by independent diagnostics | **Possibly**, per incident runbook | Preserve evidence, check quorum/node data, restart one node cleanly |
| Disk alarm, node still running | **Not by default** | Add disk, cut backlog/ingress, check retention |
| Memory alarm, process still running | **Not by default** | Reduce memory pressure, prefetch/traffic, add RAM |
| `OOMKilled` | Process already killed; investigate cause | Fix limits/RAM/usage; stop CrashLoop |
| Queue lacks majority | **Not by default** | Recover the **missing replica members**, do not restart healthy peers |
| Khepri waiting for majority after full stop | **No** | Start enough nodes and fix `OrderedReady`/peer connectivity |
| TLS SAN/CA mismatch | **No** | Fix certificates, DNS/truststore/client configuration |
| Consumer DB timeout | **No** | Tune app/DB pools, retry/backoff/prefetch |
| Poison message requeue loop | **No** | Bounded retries, DLX/DLQ, idempotency |
| Classic queue leader offline due to node crash | **May need to recover original node** | Preserve data dir, recover storage; do not restart entire cluster |
| Instance needs config/image upgrade | **Yes**, planned rolling restart | Gate on quorum, drain, one-at-a-time, postflight checks |
| Node has RabbitMQ app stopped for maintenance | Per operations runbook | `start_app`/start service for known cause, never reset node |
| HTTP management probe 15672 fails while AMQP 5672 runs | **Not by default** | Management plugin/network issue; measure AMQP path separately |
| Exec probe slow under high CPU | **Not by default** | Cut probe overhead, tune thresholds sensibly, profile node |

### 12.3. Step-by-Step Incident Response

**Step 1 — Scope the blast radius.**

```text
1. Which Pod/container is restarting?
2. Is it readiness NotReady or CrashLoopBackOff?
3. Did the main process exit? Is it OOMKilled or probe-failed?
4. Is the whole cluster affected or one node?
5. How are publisher/consumer/business SLOs impacted?
```

**Step 2 — Preserve state.**

- Capture Pod events, `kubectl logs --previous`, RabbitMQ logs, and metric snapshots.
- Record exact Kubernetes node, Pod ordinal, RabbitMQ nodename, PVC/PV, and RabbitMQ/Erlang release.
- Never delete PVCs, data directories, queues, vhosts, or runtime parameters before knowing the impact.
- Never run `force_reset`/`forget_cluster_node` to silence a liveness failure.

**Step 3 — Classify root cause.**

```mermaid
flowchart TD
    START["Broker/queue slow or NotReady"] --> S{"Did process exit?"}
    S -- Yes --> CRASH["Inspect OOMKilled/crash/exit code"]
    S -- No --> TCP{"Is AMQP TCP listener up?"}
    TCP -- No --> STARTUP["Check bootstrap, Khepri majority, DNS/PVC/TLS listener"]
    TCP -- Yes --> ALARM{"Disk/memory alarms?"}
    ALARM -- Yes --> RESOURCE["Resolve capacity/backpressure"]
    ALARM -- No --> Q{"Queue/stream missing leader/majority?"}
    Q -- Yes --> REPL["Recover members/network; do not kill healthy peers"]
    Q -- No --> APP["Check client auth/routing, consumer DB, retry/DLQ"]
    CRASH --> SAFE["Assess quorum/data before any further restarts"]
    STARTUP --> SAFE
    RESOURCE --> OBS["Monitoring and postflight business checks"]
    REPL --> OBS
    APP --> OBS
    SAFE --> OBS
```

**Step 4 — Apply the least-disruptive remediation.**

- Network → fix DNS, firewalls, TLS, Erlang distribution.
- Disk → expand/restore capacity, curb ingress, manage retention/backlog.
- Memory → audit connections, prefetch, heap/limits, retries.
- Quorum → restore missing members/leaders in the affected queue group.
- App → fix Spring listeners, DB, credentials, topology, retry/DLQ.
- Crash/bug → fix version, config, resource limits; controlled restart if needed.

**Step 5 — Re-verify.**

Never declare resolved solely because a Pod turns `Ready`. Verify node membership, Khepri majority, quorum/stream leaders, publisher confirms/returns, consumer acks, outbox, and business event IDs.

### 12.4. If You Truly Must Restart a Node

1. Confirm only one node is in scope and peers are healthy.
2. Run `rabbitmq-diagnostics check_if_node_is_quorum_critical` on the **exact node being stopped**.
3. Inventory classic queue leaders, quorum/stream members, and replica catch-up status.
4. Confirm survivors have disk/CPU/network headroom for `N-1` load.
5. Coordinate with clients: publisher outbox, confirms, retries; consumer ack/idempotency.
6. Run `rabbitmq-upgrade await_online_quorum_plus_one`/`drain` per supported version/policy.
7. Stop the node via Operator/service manager; preserve node identity and the **same persistent data directory**.
8. Start the old node; wait for app/listener, metadata membership, and queue/stream members to recover.
9. Wait for followers to catch up; verify zero persistent alarms and end-to-end messaging works.
10. **Only after postflight checks pass**, consider moving to another node.

```bash
# Read-only preflight on the node slated to stop:
rabbitmq-diagnostics cluster_status
rabbitmq-diagnostics check_if_node_is_quorum_critical

# MAINTENANCE commands: only inside an approved change window.
rabbitmq-upgrade await_online_quorum_plus_one
rabbitmq-upgrade drain

# Broker stopped/started by Operator or appropriate service manager.
# Never use rabbitmqctl reset/force_reset for normal restarts.
```

CLI semantics vary by RabbitMQ version; the Operator may embed checks/`preStop` natively. Never run `drain` inside a liveness probe or whenever a queue lacks consumers. If a node was drained yet the shutdown is canceled, run `rabbitmq-upgrade revive` where supported.

### 12.5. Graceful Termination and `terminationGracePeriodSeconds`

When deleting a Pod, Kubernetes marks endpoints terminating, executes the `preStop` hook (if present), sends SIGTERM, and waits up to the grace period before SIGKILL. Allocate sufficient time for broker drain/exit rather than shrinking it aggressively just for faster rollouts.

When the grace period is too short:

- Client connections are severed abruptly;
- In-flight publish outcomes become `UNKNOWN`;
- Unacked consumer deliveries redeliver;
- Quorum queue leader elections spike latency;
- Followers miss time to sync during maintenance before the next node stops.

The grace period **does not guarantee** every consumer business transaction finishes: apps still need outboxes and idempotency. Overly long periods can also slow rollouts/RTO; measure in a test cluster.

## 13. Pod Readiness vs. Spring Application Readiness

### 13.1. An App Depending on RabbitMQ Can Be NotReady While the Broker Is Healthy

Example Spring Boot app:

```yaml
spring:
  rabbitmq:
    addresses: rabbit-a.internal:5671,rabbit-b.internal:5671,rabbit-c.internal:5671
    virtual-host: /shop
    ssl:
      enabled: true
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        prefetch: 16
```

If the app fails to connect due to an invalid certificate, **fix the app's truststore/certificate**—do not restart a broker with healthy listeners and queues.

Determine whether some services can keep accepting requests and persist them into a **transactional outbox** while RabbitMQ is briefly unreachable. In that pattern, API readiness need **not** depend on immediate RabbitMQ connectivity, provided product contracts, backpressure, and outbox capacity allow.

Conversely, a synchronous RPC service needing the broker for immediate replies may treat broker connectivity as a required dependency. **Never copy one readiness rule across every app.**

### 13.2. Distinguish Exchange/Queue Availability from Business Outcomes

Request pipeline stages:

```text
HTTP request accepted → DB/outbox commit
    → publisher AMQP connect
    → broker exchange routing
    → queue durability/replication + publisher confirm
    → consumer delivery
    → DB transaction commit
    → consumer acknowledgement
```

- Broker TCP readiness covers only **part of the connect stage**.
- Publisher confirms reflect broker-side publish outcomes, not consumer DB commits.
- `mandatory`/returns catch unroutable messages; the broker can confirm ack alongside a return.
- Consumer acknowledgements can be lost; redelivery is valid and needs deduplication.
- Queue SLOs and business SLOs need separate metrics.

### 13.3. Avoid Dependency Loops Between Probes

An anti-pattern:

```text
RabbitMQ Pod readiness requires Spring consumer business success.
Spring consumer Pod readiness requires RabbitMQ Pod Ready via Service.
=> Both wait on each other and neither ever receives traffic.
```

Each service needs a **narrow, responsibility-scoped** health contract. Broker readiness = ability to accept connections; external synthetic monitoring detects stalled end-to-end pipelines. Never wire a distributed system into a circular probe dependency.

## 14. Common Probe Anti-Patterns

| Anti-Pattern | Consequence | Better Design |
| --- | --- | --- |
| `livenessProbe: rabbitmq-diagnostics check_alarms` | Disk/memory pressure triggers restart storm | Remove liveness; monitor alarms and fix capacity |
| Liveness checking `messages_ready == 0` | Normal backlogs kill the broker | Backlog is a metric/SLO, not liveness |
| Liveness publishing+consuming a test message | Bad topology/auth/queue ⇒ kills healthy broker | External synthetic monitoring |
| Liveness checking all quorum queues | One queue lacking quorum kills whole cluster | Per-queue alerts and replica recovery runbooks |
| Readiness `rabbitmq-diagnostics node_health_check` | Deprecated/intrusive check causing false negatives | TCP readiness + finer external checks |
| Readiness exec CLI every 1 second | Adds Erlang distribution/process pressure | 10s TCP readiness or sensible cadence |
| `OrderedReady` + readiness needing full boot | Full-cluster startup deadlock | `Parallel` pod policy |
| Startup threshold too short | Kills node waiting for quorum/catch-up | Budget from cold-start measurements; start peers |
| Probing port 5672 on TLS-only broker | Pod stuck `NotReady` forever | Probe actual port 5671 |
| Probing HTTP management 15672 with plugin disabled | Pod `NotReady` even while AMQP runs | TCP AMQP readiness |
| Wrong node data dir with restart loop | Broker boots as fresh empty cluster | Preserve PVC and verify identity |
| Marking all Pods `NotReady` when one vhost queue errors | Removes all AMQP entrypoints | Monitor workloads separately; avoid global `NotReady` |
| Huge `initialDelaySeconds` | Delays detecting genuinely broken startups | Measured startup budget + steady readiness |
| Liveness `failureThreshold=1` at 95% CPU | Probe timeout kills node too eagerly | Drop liveness or require hard failure proof |
| Running `kubectl rollout restart` as first-aid | Drops leaders/acks, risks losing quorum | Diagnose and run per-node preflight first |
| Assuming readiness false drains the node | Old clients stay connected, leaders stay put | Follow maintenance/drain runbook |
| Relying on PDB to "guarantee quorum never drops" | PDB ignores liveness/crashes/AZ outages | Queue-aware health + replica placement |
| Using a Spring app's `/actuator/health` as broker liveness | App DB outage restarts broker | Isolate service health per owner |
| Resetting node when Khepri majority is missing | Risks losing state/data without forming safe majority | Recover original members or official DR |

## 15. Hands-On Labs on a RabbitMQ Lab Cluster

### 15.1. Environment Setup

Use a **test Kubernetes namespace completely isolated from production**, or three lab VMs/containers:

- RabbitMQ 4.3+/4.4, three nodes, healthy metadata cluster.
- PersistentVolumes, node identities/Erlang cookie/peer DNS properly configured.
- Three-member quorum queue `lab.orders.critical`, one classic queue `lab.emails.classic`, and optionally stream `lab.audit`.
- Exchange `lab.events` with bindings and a least-privilege test user.
- A Java/Spring producer with confirms/returns and consumer acking after DB commit with stable event IDs.
- Prometheus/RabbitMQ plugin or at least CLI/management access to record metrics.
- Backups and permissions to wipe/recreate the **lab namespace** if needed.
- Never run fault injection, reset/delete commands, Pod kills, or capacity stress tests on production clusters.

### 15.2. Lab A — Readiness False Does Not Restart the Container

1. Deploy a test Pod with readiness probing TCP port 5672 or 5671 as appropriate.
2. Record Pod `restartCount`, `Ready`, and EndpointSlices beforehand.
3. In the lab, make the AMQP listener temporarily unavailable while keeping the container process alive using an approved method.
4. Observe the Pod turning `NotReady` and leaving Service endpoints.
5. Confirm **`restartCount` does not increase simply from readiness failing**.
6. Restore the listener; the Pod returns to `Ready` without restarting the container.
7. Note the impact on existing vs. new client connections.

**Pass criteria:** explain why readiness actions differ from liveness.

### 15.3. Lab B — Reproducing the Disk-Alarm Liveness Anti-Pattern

1. **Do not actually fill a real disk**; use a lab probe/harness simulation returning nonzero like `check_local_alarms`.
2. Attach the simulated alarm check to liveness on a **dummy test container** or recoverable test broker.
3. Watch kubelet restart the container after the failure threshold.
4. Prove restarting does not clear the underlying simulated alarm.
5. Move liveness off resource alarms and route alarms into Prometheus/monitoring.
6. Confirm readiness/metrics continue reporting accurately while the simulated alarm stays active.
7. Record `restartCount` and outage duration before/after the change.

**Pass criteria:** identify restart storms from bad probes without endangering a real quorum queue.

### 15.4. Lab C — `OrderedReady` Deadlock After Full-Cluster Restart

Test namespace only.

1. Start with three clustered brokers holding data identities/volumes.
2. Record `StatefulSet.podManagementPolicy`, readiness, and cluster node names.
3. On a test setup using `OrderedReady`, perform a controlled full stop/restart.
4. Observe Pod 0 starting yet waiting for Khepri majority while subsequent Pods never get created awaiting Ready.
5. Inspect logs proving `waiting for majority` rather than jumping to data loss conclusions.
6. Switch to `Parallel` through your test manifest/Operator mechanism.
7. Start enough peers to reach 2/3; verify metadata, queue health, and event IDs.
8. Never use `force_boot`/`reset` to break the startup hang.

**Pass criteria:** explain the deadlock as an **orchestration dependency cycle**, not a simple CPU or probe timeout issue.

### 15.5. Lab D — Khepri Healthy While One Quorum Queue Is Unhealthy

1. Use a **five-node** cluster and a three-member quorum queue on C/D/E (verify membership first).
2. In the lab, keep A/B/C online and cleanly stop D/E per a prepared scenario.
3. Metadata retains `3/5` majority while the queue drops to C (`1/3`).
4. Pod TCP readiness on A/B/C passes while operations on that queue are affected.
5. Never use queue-wide health as liveness on A/B/C.
6. Recover D or E; confirm the quorum queue regains majority/leader.
7. Reconcile publisher outcomes, consumer acks, and idempotency.

**Pass criteria:** separate node-level readiness, metadata-level majority, and queue-level majority.

### 15.6. Lab E — Wrong Port and Wrong TLS

1. Enable AMQPS listener 5671 on the test broker; optionally disable plaintext 5672.
2. Point `readinessProbe.tcpSocket` at 5672 and observe `NotReady`.
3. Update readiness to 5671 and observe `Ready` once the listener is up.
4. Attempt a client AMQPS connection with the wrong CA or SAN; TLS fails **despite the Pod being Ready**.
5. Attempt a client with valid CA/SAN yet wrong password; TLS passes, AMQP login fails.
6. Conclude: TCP readiness does not replace TLS/authn/authz checks.

**Pass criteria:** never restart the broker to fix client credentials or misconfigured readiness ports.

### 15.7. Lab F — Slow Consumer DB Causes Unacked to Climb

1. Producer publishes 100 event IDs and receives confirms.
2. Consumer intentionally slows down via test DB/stub, holding acks until commit.
3. Observe `Ready` dropping while `Unacked`, listener p95, and DB latency climb.
4. Confirm broker readiness does not flip into a liveness failure.
5. Reduce load or recover the DB; messages gradually ack.
6. Intentionally kill one consumer process in the lab prior to ack: redelivery occurs.
7. Verify the DB commits once thanks to idempotency.

**Pass criteria:** pinpoint the root cause in the application/DB rather than restarting the broker.

### 15.8. Lab G — Safe Planned Rolling Restart

1. Verify 3/3 cluster health and three-member queue majority.
2. Run `check_if_node_is_quorum_critical` on the target node.
3. Save baseline per-node disk/memory alarms, queue leaders, Ready/Unacked, and confirmed event IDs.
4. Use version/Operator drain/maintenance to stop **one** lab node.
5. Confirm peers keep majority and publisher/consumer recovery works.
6. Restart the old node with the **exact PVC and nodename**.
7. Wait for follower/leader states to stabilize; measure redeliveries, confirms, and app DB state.
8. Only after postflight passes, proceed to another node (if needed).

**Pass criteria:** contrast quorum-gated planned maintenance against bad-liveness restart loops.

### 15.9. Lab H — Broker Process Exit vs. NotReady

1. In a dummy container, configure readiness with no liveness.
2. Break readiness while keeping the process alive: Pod turns `NotReady` without restarting.
3. Have the main process exit in the test: kubelet restarts per Pod `restartPolicy`.
4. Inspect `lastState`/`restartCount` and Pod events.
5. Repeat with `startupProbe` exceeding failures; verify kubelet kills the container.
6. Summarize all three probe behaviors with collected evidence.

**Pass criteria:** identify exactly **who restarts the container and why**.

## 16. Probe and Recovery Test Matrix

| Test | Fault Injection / Scenario | Expected Outcome to Verify |
| --- | --- | --- |
| D01 | RabbitMQ AMQP listener ready, no liveness | Service endpoint active, container needs no liveness |
| D02 | TCP readiness fails while process runs | Pod `NotReady`, **no** restart from readiness |
| D03 | Liveness exceeds failure threshold | Kubelet restarts container |
| D04 | StartupProbe exceeds failure threshold | Kubelet restarts; readiness/liveness stayed paused before pass |
| D05 | Main process exits, no liveness | Restarted per container policy |
| D06 | Broker memory alarm while process runs | Resource alert fires, broker not killed |
| D07 | Broker disk alarm while process runs | Capacity alert fires, broker not killed |
| D08 | High CPU times out CLI probe | Expensive CLI kept out of liveness |
| D09 | `rabbitmq-diagnostics ping` passes while app stopped | Ping not mistaken for AMQP Ready |
| D10 | AMQP 5671 TLS-only, probe targets 5672 | `NotReady` from port mismatch; broker not reset |
| D11 | TCP readiness passes, app TLS CA wrong | App handshake fails; broker not root cause |
| D12 | TCP readiness passes, wrong RabbitMQ password | AMQP login fails; broker not restarted |
| D13 | TCP readiness passes, queue lacks majority | Caught by queue-level monitoring/DR |
| D14 | 3-node Khepri cluster with only one node online | No majority; recover peers, never `force_boot` |
| D15 | 5-node cluster metadata 3/5, queue 1/3 | Metadata and queue health isolated |
| D16 | Full-stop + `OrderedReady` + fully-booted readiness | Startup deadlock reproduced |
| D17 | Full-stop + `Parallel` + enough Khepri peers | Cluster boots through majority |
| D18 | Readiness relies on disabled Management UI plugin | False `NotReady` observed; switched to TCP readiness |
| D19 | Broken headless Service peer discovery DNS | Fix DNS/Service before restarting broker |
| D20 | Erlang cookie mismatch | Node cannot join peers; fix identity/secret |
| D21 | Wrong PVC mount / changed node name | Data preserved, no reset |
| D22 | Kubelet `OOMKilled` | Process death distinguished from RabbitMQ memory alarm |
| D23 | Queue `Ready` rises, consumer count=0 | Fix app/listener/auth, not liveness |
| D24 | High `Unacked` due to exhausted DB pool | Fix downstream, prefetch, idempotency |
| D25 | Poison message requeue hot loop | Backoff retry/DLX/DLQ, no restart |
| D26 | Publisher confirm `UNKNOWN` after disconnect | Outbox retry + deduplication |
| D27 | Readiness false with live TCP connections remaining | Readiness not assumed to drain clients |
| D28 | Operator overwrites manual StatefulSet edit | CR kept as source of truth, no drift |
| D29 | Older broker lacks startup check | Legacy Operator option used for matching version |
| D30 | PDB present yet node crashes | PDB does not prevent involuntary failures |
| D31 | Node quorum-critical during rolling maintenance | Runbook halts rollout |
| D32 | Node rejoins while followers still catching up | Next node held until synced |
| D33 | Classic queue data node lost | Cluster peers hold no message copies |
| D34 | Queue healthy, exporter scrape fails | Monitoring outage distinguished from broker outage |
| D35 | 100 Pods run 1s CLI probes | Probe overhead climbs; replaced with TCP + Prometheus |
| D36 | Broker restart during flaky WAN | Measure client reconnects, confirms, redeliveries |
| D37 | Certificate rotated with wrong SAN | TLS fails even though TCP port is Ready |
| D38 | Grace period too short during drain | `UNKNOWN` confirms/redeliveries spike |
| D39 | One vhost fails while others stay healthy | Cluster not killed over single-vhost failure |
| D40 | Broker app stopped for maintenance | `check_running` intentionally fails, not a process deadlock |

**Testing requirement:** log baseline, expected state, observed state, Pod events, CLI/metrics, and business event IDs. Run fault injection in a dedicated lab; never "stress test" production by breaking quorum, deleting PVCs, or filling disks.

## 17. On-Call Operator Runbook

### 17.1. Mandatory Questions Before Any Restart

1. **Who reported the failure?** Readiness, startup, liveness, OS crash, kubelet eviction, or monitoring?
2. **Did the process die?** `Last State`/exit code/`OOMKilled` or still running?
3. **Is the AMQP listener alive?** TCP 5672/5671 and `check_running`?
4. **Are there alarms?** Disk/memory needing resource remediation, or is the broker truly wedged?
5. **Does the cluster have majority?** Khepri 2/3, 3/5 per member count.
6. **Do quorum queues/streams have majority?** Exactly which queues are impacted?
7. **Does this node hold unique classic queue data?** If yes, restarting causes queue downtime.
8. **Is the client/application broken?** TLS/auth, publisher confirms/returns, Spring listeners, DB/HTTP?
9. **What root cause will restarting fix?** Is there root-cause proof or is it just the easiest button?
10. **Can it recover safely?** PVC, node identity, data directory, backups, peer connectivity?
11. **How will post-restart SLO be confirmed?** Event IDs, confirms, consumer acks, outbox, DLQ, latency?
12. **Are migrations/Operator reconciles running concurrently?** Avoid races and unwanted rollouts.

### 17.2. "Do Not Restart" Conditions

Never restart a broker solely because:

- Readiness is `NotReady` due to known DNS, port, or bootstrapping peer delays;
- Queue backlog grows while the business app/DB is the bottleneck;
- Memory/disk alarms are active yet the process continues making progress;
- A consumer app fails to connect due to password/SAN issues;
- One individual vhost/queue lacks quorum;
- Prometheus alerts show missing scrape data;
- PDB shows too few healthy Pods;
- The Operator is reconciling or a replica is catching up;
- You have not confirmed which PVC/data directory the Pod has mounted.

### 17.3. Preconditions Required for a Planned Restart

- [ ] Root cause identified or covered by a documented maintenance window.
- [ ] `check_if_node_is_quorum_critical` passes on the target node.
- [ ] Classic queue leaders and critical workloads reviewed.
- [ ] Khepri cluster and queue/stream majorities ready.
- [ ] Remaining nodes have enough CPU/disk/network headroom.
- [ ] Data directories/PVCs/nodename/cookie verified.
- [ ] Publisher outbox/confirms and consumer idempotency ready.
- [ ] Graceful drain/`preStop`/termination budget checked.
- [ ] Rollback/recovery plan and on-call owner in place.
- [ ] Post-restart queue/business health gates must pass before moving to the next node.

## 18. Quick Troubleshooting Reference

| Symptom | Likely Cause | Immediate Action |
| --- | --- | --- |
| `0/1 Ready`, `restartCount=0`, logs waiting for quorum | Pod awaiting Khepri peers | Check `Parallel`, peers, DNS/network |
| `CrashLoopBackOff`, `Liveness probe failed` | Overly strict liveness or real process fault | Inspect events/logs, separate failure types |
| `CrashLoopBackOff`, `OOMKilled` | Insufficient RAM/limit | Investigate memory allocation, limits, backlog |
| `Ready` yet publishers blocked | Disk/memory alarm or flow control | Inspect alarms, capacity |
| `Ready` yet Java client handshake fails | Wrong TLS/SAN/CA/port | Fix client/server TLS |
| `Ready` yet AMQP `ACCESS_REFUSED` | Vhost/resource permissions | Fix IAM/permissions |
| `Ready` yet consumer gets no messages | Queue/binding/consumer registration | Check topology, listener status, queue metrics |
| Broker CLI `ping` passes, `check_running` fails | App not booted/stopped | Check startup/quorum/maintenance |
| Probe 15672 fails while AMQP runs | Management plugin/API down/disabled | Use TCP AMQP readiness |
| New Pod boots like empty node | PVC/nodename mismatch | Halt changes, inspect original data |
| A/B healthy, C `NotReady` after restart | C syncing slowly, DNS, or plugin/port error | Check logs/replica status; do not stop A/B |
| Queue lacks leader while Pods are green | Missing per-queue majority | Recover queue members |
| Redelivery spike after restart | Lost in-flight acks | Dedupe/idempotency, check DB |
| `PRECONDITION_FAILED` on queue after deploy | App redeclares different type/args | Fix IaC/Spring topology; never delete queue with data |
| Disk alarm after full restart | Backlog/replica catch-up drives disk pressure | Expand disk/coordinate restore; avoid restart loops |
| Probe slows down as queue count grows | Heavy CLI/management probes | Use TCP readiness, separate monitoring |
| Service has no endpoints despite running Pod | Overly strict readiness | Check EndpointSlice and probe logs |
| Cluster Operator reverts manual probe edit | Drift in Operator-managed resource | Use `RabbitmqCluster` CR/overrides |
| Additional Pods never start under `OrderedReady` | Deployment deadlock | Switch to `Parallel` per supported procedure |
| Full-cluster restart lacks Khepri majority | Too few original nodes online | Recover peers/PVCs, never `force_boot` |

## 19. Self-Check Questions

1. **Does a readiness failure kill the RabbitMQ container?** — Not by itself; the Pod turns `NotReady` and drops out of matching Service endpoints.
2. **What does exceeding the liveness failure threshold do?** — Kubelet kills/restarts the container per policy.
3. **What does exceeding the `startupProbe` failure threshold do?** — Kubelet restarts it; readiness/liveness do not run until startup passes.
4. **Why shouldn't disk alarms drive liveness?** — Restarting does not free disk space and triggers restart storms.
5. **Is a memory alarm the same as `OOMKilled`?** — No; one is broker flow control, the other is the kernel killing the process.
6. **Per RabbitMQ Kubernetes monitoring docs, does the Operator declare a default `livenessProbe`?** — It recommends declaring no liveness probe.
7. **What readiness baseline fits RabbitMQ AMQP?** — A TCP check on the active AMQP 5672 or AMQPS 5671 port.
8. **Does TCP readiness verify username/password/TLS hostname?** — No.
9. **What does `rabbitmq-diagnostics ping` verify?** — Erlang runtime reachability and CLI auth, not that the RabbitMQ app fully booted.
10. **What does `check_running` verify?** — That the RabbitMQ application is running.
11. **Should `check_local_alarms` run in liveness?** — No; keep it for monitoring/diagnostics.
12. **Should `node_health_check` be used for modern probes?** — No, it is deprecated and intrusive.
13. **Why avoid running CLI commands every second in probes?** — High process/Erlang distribution overhead and false negatives.
14. **Where is `OrderedReady` dangerous during a full Khepri restart?** — Pod 0 waits for majority to become Ready while subsequent Pods await Pod 0 Ready before being created.
15. **What StatefulSet policy is recommended?** — `podManagementPolicy: Parallel`.
16. **How many nodes does a three-node Khepri cluster need for majority?** — Two.
17. **Does Khepri majority prove every quorum queue has a leader?** — No.
18. **If a three-member queue lives on D/E/C and only C is online, does it have majority?** — No, only 1/3.
19. **If a 4.x classic queue's data-owning node loses its disk, do peers hold message copies?** — No.
20. **When a PVC is misattached, should you wipe node state to spin up a fresh Pod quickly?** — No; preserve data and restore identity.
21. **Pod is `Ready` yet producer gets `ACCESS_REFUSED`—where is the fault?** — Authentication/authorization, not TCP readiness.
22. **Queue has `Ready=0`, `Unacked=1000`—can there still be a backlog?** — Yes, in-flight unacknowledged messages.
23. **If a publisher loses a confirm on disconnect, can it assume the message never reached the broker?** — No; outcome is `UNKNOWN`.
24. **Can a consumer ACK lost after DB commit cause redelivery?** — Yes; idempotency is required.
25. **What failure can an overly short `startupProbe` cause?** — Killing a node while bootstrapping/awaiting quorum and starting a restart loop.
26. **Should synthetic publish+consume serve as broker liveness?** — No, use external monitoring.
27. **Does a PDB stop kubelet liveness kills?** — No.
28. **Does readiness false move quorum leaders and drain existing clients?** — No.
29. **What command must run before a planned restart?** — `check_if_node_is_quorum_critical` alongside queue/node health checks.
30. **What new startup probe does Operator v2.22+ add?** — HTTP health check `reached-target-cluster-size` when supported by RabbitMQ 4.2.4+, per current docs.
31. **Must broker readiness and Spring app readiness match?** — No, they depend on each component's responsibilities.
32. **If a Prometheus scrape fails, should the broker be assumed dead?** — No; check network/exporter/process evidence.
33. **How should a RabbitMQ node disk alarm be handled first?** — Investigate disk/backlog and add disk/backpressure—never restart blindly.
34. **What must be fixed on a Pod hitting `OOMKilled` repeatedly?** — Memory capacity/limits/usage and workload root causes, not just restart retries.
35. **How do you know a restart truly succeeded?** — Matching identity/cluster/quorum, ready queues, confirms/acks, and business event IDs/SLOs met.

## 20. Production Deployment Checklist

- [ ] RabbitMQ uses StatefulSet/PVC or Cluster Operator, never stateless Deployment patterns.
- [ ] Node names, Erlang cookies, DNS/peer discovery, and PV bindings are stable.
- [ ] StatefulSet `podManagementPolicy: Parallel` avoids full-cluster startup deadlocks.
- [ ] RabbitMQ 4.3+ Khepri majority understood properly; no legacy Mnesia tricks.
- [ ] Readiness uses TCP AMQP/AMQPS on the right port with sensible thresholds.
- [ ] **Liveness disabled by default** on RabbitMQ; any custom liveness strictly vetted.
- [ ] If using `startupProbe`, failure-restarts understood and bootstrap budget sized.
- [ ] Disk/memory alarms, queue depth, or queue quorum never wired to liveness.
- [ ] Frequent CLI `exec` calls avoided inside probes.
- [ ] Monitoring covers disk/memory alarms, cluster/quorum, queue Ready/Unacked/redeliveries, and client error metrics.
- [ ] Dedicated synthetic end-to-end monitor isolated from production data.
- [ ] On-call dashboards separate probe failures, process exits, and `OOMKilled`.
- [ ] Operator/broker compatibility and startup probe defaults verified.
- [ ] Operator-managed StatefulSets never hand-edited outside CR/overrides.
- [ ] PDB protects voluntary disruptions while queue-aware quorum is still checked.
- [ ] Graceful drain/`preStop` and termination grace period tested.
- [ ] Never restart a quorum-critical node or while followers lag behind.
- [ ] Classic queue leaders/data inventoried with owned DR.
- [ ] Publisher confirms/returns, outbox, and consumer ack/idempotency measured.
- [ ] RabbitMQ TLS/credentials/vhost/permissions never conflated with TCP readiness.
- [ ] Spring app health contracts avoid dependency loops with broker readiness.
- [ ] Fault-injection lab tests alarms, full restarts, `OOMKilled`, and TLS/auth failures.
- [ ] Runbooks address disk/memory/network/PVC/quorum before restarting.
- [ ] Post-restart event IDs, DLQ, business commits, and SLOs reconciled.

## 21. Summary

**RabbitMQ needs health checks separated cleanly by purpose:**

- **Readiness:** a lightweight check for accepting **AMQP TCP** connections; `NotReady` only removes the Pod from new Service traffic without fixing queues or restarting the process.
- **Liveness:** a disruptive decision whose failure kills the node. The RabbitMQ Kubernetes Operator omits liveness probes as its baseline; process crashes are already handled by Kubernetes restart policies.
- **Startup:** grants boot time, yet exhausting its budget also triggers restarts; Khepri 4.3+ may await majority, requiring `Parallel` and enough peers.

**A broker unable to serve business traffic does not equal a broker that should be restarted.** Disk/memory alarms need capacity fixes; queue quorum needs member recovery; TLS/auth needs client credential fixes; consumer backlogs need DB/prefetch/retry fixes; PVC/nodename mismatches need data preservation; monitoring downtime must never turn into a kill signal.

When a restart is truly required, enforce **quorum preflight, one-node-at-a-time/drain, persistent identity, postflight queue health**, and end-to-end reconciliation of publisher confirms, consumer acks, and outbox/idempotency. The right decision **minimizes total downtime and message-loss risk**, rather than forcing Pod status tables green at all costs.

## References

- [RabbitMQ — Monitoring: Health Checks and Readiness Probes](https://www.rabbitmq.com/docs/monitoring): diagnostic levels, TCP readiness, and why liveness is omitted by default.
- [RabbitMQ — Deploying to Kubernetes (DIY)](https://www.rabbitmq.com/docs/install-kubernetes-diy): StatefulSet, PVCs, `podManagementPolicy: Parallel`, and TCP readiness.
- [RabbitMQ — Clustering](https://www.rabbitmq.com/docs/clustering): cluster restarts, peer discovery, node identity, and Khepri quorum.
- [RabbitMQ — Metadata Store and Khepri](https://www.rabbitmq.com/docs/metadata-store): metadata consensus vs. message data.
- [RabbitMQ — Clustering with Khepri](https://www.rabbitmq.com/docs/metadata-store/clustering): majority when restarting cluster nodes.
- [RabbitMQ — Network Partitions](https://www.rabbitmq.com/docs/partitions): Khepri from RabbitMQ 4.3+, partition semantics vs. Mnesia.
- [RabbitMQ — Resource Alarms](https://www.rabbitmq.com/docs/alarms): disk/memory thresholds, publisher flow control, and behavior.
- [RabbitMQ — rabbitmq-diagnostics CLI](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8): `ping`, `check_running`, alarms, port checks, and quorum-critical health.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft majority, leader elections, and replication.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): stream members, replication, and recovery.
- [RabbitMQ — Upgrading](https://www.rabbitmq.com/docs/upgrade): `await_online_quorum_plus_one`, maintenance drain, and rolling node safety.
- [RabbitMQ — Cluster Operator Usage](https://www.rabbitmq.com/kubernetes/operator/using-operator): `RabbitmqCluster` CR, `startupProbe` from Operator v2.22+, and legacy option.
- [RabbitMQ — Cluster Operator Troubleshooting](https://www.rabbitmq.com/kubernetes/operator/troubleshooting-operator): Pod restarts, DNS failures, `CrashLoopBackOff`, and status conditions.
- [RabbitMQ — Prometheus Plugin](https://www.rabbitmq.com/docs/prometheus): broker metrics, queue/resource monitoring.
- [RabbitMQ — Consumer Acks and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): confirm/ack semantics and redelivery.
- [Kubernetes — Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/): kubelet actions, thresholds, and EndpointSlices.
- [Kubernetes — StatefulSet](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/): pod management policy and stable network/storage identity.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): `RabbitTemplate` confirms, listener recovery, acknowledgements.
- [Spring Boot — RabbitMQ Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): Spring RabbitMQ client config and connection recovery.
