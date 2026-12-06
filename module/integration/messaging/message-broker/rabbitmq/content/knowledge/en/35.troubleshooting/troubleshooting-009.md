# Slow Publishers Due to Confirms, Disk Alarms, or Memory Alarms

A Java service publishing events to RabbitMQ normally sustains 3,000 messages/s. After order volume spikes, throughput plunges to 80 messages/s while the outbox table keeps growing. Publisher logs report `waitForConfirmsOrDie timeout`. Operations suspects **publisher confirms are too slow**, while the RabbitMQ Management UI shows several connections in state `blocked`. Should you disable confirms to speed up? Lower `disk_free_limit`, raise the memory watermark, or add more publisher threads? Any of those moves can worsen a data incident if you haven't found the true cause yet.

This lesson belongs to the **Troubleshooting** chapter of the RabbitMQ module. We will separate the three direct causes behind the title: **(1) how the publisher waits for confirms reduces throughput**, **(2) disk resource alarms blocking publishing**, and **(3) memory resource alarms blocking publishing**. We must also rule out issues with look-alike symptoms: slow queue leader/replication or disk fsync, transient flow control, network/TLS bottlenecks, connection/channel churn, unroutable events, unsafe shared-channel usage, and application-side limits. Coverage spans Java Client, Spring AMQP, exchanges/bindings, quorum queues, publisher returns/confirms, consumer ACKs, retry/DLQ, monitoring, and safe recovery runbooks.

> **First rule:** Never disable publisher confirms, lower `disk_free_limit`, or raise `vm_memory_high_watermark` to "keep publishers moving" before knowing whether the broker is protecting data. A publisher confirm is the **broker's acceptance receipt**, a resource alarm is a **backpressure safeguard**, and a publish timeout is normally an **`UNKNOWN` outcome**—never proof that the broker missed the message.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Trace `basic.publish → routing → queue acceptance → publisher confirm` accurately and distinguish confirms from consumer ACKs.
2. Distinguish **send call latency**, **time-to-confirm**, **confirmed throughput**, **mandatory returns/NACKs**, and **outbox lag**.
3. Spot the **sync-wait-per-message confirm** anti-pattern and pick batched or bounded-in-flight asynchronous confirms.
4. Explain `confirm.select`, publisher-side `basic.ack`/`basic.nack`, delivery sequence numbers, `multiple=true`, and confirm ordering.
5. Understand how persistent messages in durable classic queues vs. quorum queues tie confirm latency to disk fsync or majority acceptance.
6. Diagnose memory alarms, disk alarms, `blocked`/`blocking` connection states, and transient flow control.
7. Use `rabbitmq-diagnostics alarms/status/memory_breakdown`, `rabbitmqctl list_connections/list_channels`, Management UI/HTTP API, and Prometheus to pinpoint bottlenecks.
8. Interpret memory high watermarks and disk free limits properly, sizing RAM/disk with headroom—especially on Kubernetes.
9. Instrument publisher latency, confirm windows, ACK/NACK/returns, and blocking callbacks in Java Client and Spring AMQP.
10. Run safe labs with synthetic data, triggering resource alarms strictly on a disposable broker, restoring thresholds, and reconciling message IDs.
11. Build an incident runbook with explicit GO/HOLD/ROLLBACK criteria preserving data safety, outboxes, and idempotency.

## 2. Isolating Which Stage of "Slow Publisher" Is Actually Slow

```mermaid
flowchart LR
  APP["Java / Spring App\nDB outbox → publisher"] --> PUB["basic.publish\nclient/channel/socket"]
  PUB --> CON["TCP / TLS / connection\nblocked? network?"]
  CON --> EX["Exchange and bindings\nroute → queue(s)"]
  EX --> QUE["Queue leader\nmemory + disk / Raft replication"]
  QUE --> CONF["Publisher basic.ack / basic.nack\non publishing channel"]
  CONF --> APP
  EX -.-> RET["basic.return if mandatory and NO_ROUTE"]
  RET -.-> APP
```

| Metric | Meaning | Easily Confused With |
|---|---|---|
| **publish attempted/s** | Rate of application publish calls | Broker accepted/s |
| **publish-call duration** | How long the send method takes to return | Broker confirm latency |
| **confirm latency** | Time from publish to publisher ACK/NACK | Consumer processing latency |
| **outstanding/unconfirmed** | Publishes still awaiting broker confirmation | Queue `messages_unacknowledged` |
| **confirm ACK/s** | Broker confirmations issued per second | Unique business success/s |
| **NACK/s** | Broker unable to accept responsibility for publish | Unroutable return |
| **mandatory return/s** | Broker found no destination queue for the message | Publish NACK |
| **blocked duration** | Duration connection spent under alarm backpressure | JVM thread `BLOCKED` state |
| **outbox oldest age** | Oldest business event not yet confirmed routable | Ready messages in broker queue |

**Two distinct "Unacked" metrics:** `rabbitmq_detailed_channel_messages_unconfirmed` measures **publishes awaiting broker confirms**, whereas `rabbitmq_detailed_queue_messages_unacked` measures **deliveries awaiting consumer ACKs**. Both can rise simultaneously on a dashboard, yet they demand separate investigations.

### Sample Timeline

```text
10:00:00.000  DB transaction COMMITs order + outbox(eventId=E-42)
10:00:00.005  Publisher sends E-42 (mandatory=true, persistent)
10:00:00.007  Socket write returns; DOES NOT prove broker accepted
10:00:00.120  Broker accepts E-42 across quorum majority
10:00:00.125  Publisher receives basic.ack (sequence 42)
10:00:00.130  App marks outbox E-42 accepted+routable
10:00:00.200  Consumer receives E-42
10:00:00.250  Consumer COMMITs business transaction, then basic.acks delivery
```

**Publisher ACK and consumer ACK are independent.** Broker confirmation never waits for consumers to finish; conversely, a publisher confirm ACK does not guarantee consumers processed the event.

## 3. Decision Tree: Slow Confirms vs. Broker Blocking

```mermaid
flowchart TD
  START["Publisher throughput drops / timeouts"] --> AL{"rabbitmq-diagnostics alarms\nshows memory/disk alarm?"}
  AL -->|Yes| RES["BRANCH 2/3: resource alarm\nCheck alarming node, RAM/disk, and blocked connections"]
  AL -->|No| ST{"list_connections state\nblocked / blocking?"}
  ST -->|Yes| FLOW["Check alarm history,\ntransient flow/TCP, connection usage"]
  ST -->|No| CONF{"Confirm latency/unconfirmed rising?\nHigh quorum/disk p99?"}
  CONF -->|Yes| WAIT{"Publisher waiting per message?"}
  WAIT -->|Yes| BATCH["BRANCH 1: stop-and-wait\nSwitch to batched/async bounded confirms"]
  WAIT -->|No| HOT["Inspect queue leader/replication/fsync/network\nand publisher throughput budget"]
  CONF -->|No| OTHER["Measure app DB outbox / thread pool / TLS /\nchannel churn / wrong exchange / mandatory returns"]
  RES --> VERIFY["Protect data; monitor, fix root cause,\nnever drop confirms"]
  BATCH --> VERIFY
  HOT --> VERIFY
  FLOW --> VERIFY
  OTHER --> VERIFY
```

**Inspect a time series**, not a single snapshot: alarms can flap between CLI checks, and publishers may transition through `blocked` and `unblocked` before you look. Correlating **alarm onset → `connection.blocked` event → confirm backlog → outbox lag** gives far stronger proof than any lone counter.

### Initial Signal Table

| Observation | Top Hypothesis | What to Verify |
|---|---|---|
| No alarms, waiting per message, throughput ≈ 1/RTT | **Confirm stop-and-wait** | Client code, publish→confirm histogram |
| Disk alarm active, publisher connections blocked | **Disk free < `disk_free_limit`** | Per-node free space, PV mounts, disk usage |
| Memory alarm active, publishers blocked | **RabbitMQ mem > watermark** | Memory breakdown, cgroup/RSS, queue states |
| No alarms, high unconfirmed, confirms trickle in | **Disk fsync/quorum/queue bottleneck** | Queue leader/members, I/O p99, CPU/network |
| Fast publish calls yet low confirmed/s | Async publishes buffered/unACKed | In-flight count, channel/NACK/returns, NO_ROUTE |
| Fast confirm ACK yet events missing from queue | **Unroutable** or wrong exchange/queue | Mandatory return + route check |
| Frequent TCP reconnects / channel churn | Client instability, TLS, auth, or channel errors | Broker/app logs, `list_connections` |
| Connection `flow` without `blocked`, no alarms | Transient broker flow control | Flow metrics, resource usage, rates |

## 4. Publisher Confirms: What Do They Guarantee?

In AMQP 0-9-1, clients enable confirms on a channel via `confirm.select` before publishing. RabbitMQ responds with `basic.ack`/`basic.nack` referencing the **publish sequence number**. An ACK can confirm **one** or **multiple** sequences (`multiple=true`), and confirms may arrive **out of publish order** because target queues have differing durability steps.

```mermaid
sequenceDiagram
    participant P as Java Publisher
    participant X as Exchange
    participant Q as Quorum Queue
    P->>X: confirm.select / basic.publish seq=101
    X->>Q: Route persistent message
    Q->>Q: Raft replication → majority acceptance
    Q-->>P: basic.ack seq=101 (publisher confirm)
    Note over P,Q: Does not wait for consumer ACK
```

Typical confirmation points by queue type:

- **Persistent message + durable classic queue:** broker confirms once persisted safely, often via **disk batching**; under steady load, ACK latency can reach hundreds of milliseconds even without alarms.
- **Persistent message + quorum queue:** broker confirms after **quorum replicas** accept and report back to the leader, involving Raft replication, leader disk, and network.
- **Unroutable:** if the message enters zero queues, the broker can still send a publisher ACK; with `mandatory=true`, **`basic.return` arrives before the publisher ACK**. Thus ***confirm ACK never proves routing succeeded***.
- **Consumer ACK:** confirms consumer delivery settlement only; unrelated to publisher confirms.

Never assume 1 publisher ACK = 1 isolated fsync. RabbitMQ batches disk writes and confirmations, which is why blocking for an ACK after **every single publish** yields poor throughput even on a healthy broker.

### ACK, NACK, RETURN, and UNKNOWN

| Outcome | What Broker / Correlation Signals | Publisher Action |
|---|---|---|
| **Confirm ACK**, no Return | Broker accepted publish (and routed if routing matched queues) | Mark outbox accepted; still distinct from consumer success |
| **Confirm ACK + mandatory Return** | Message **did not route to any queue** | Do NOT mark routing succeeded; inspect bindings/routing |
| **Confirm NACK** | Broker could not take responsibility for the publish | Bounded retry keeping the same `eventId`/idempotency |
| **Channel closed / connection lost / confirm timeout** | **UNKNOWN** outcome; message may have persisted | Keep outbox pending; reconcile/retry safely |
| **Protocol exception** (missing exchange) | Channel likely closed—not a `NO_ROUTE` return | Fix exchange/permissions/topology before retrying |

**Never retry synchronously inside the RabbitMQ Java Client I/O callback thread** on NACK: enqueue the `eventId` back into a bounded work queue/outbox relay processed by publisher threads. Publishing directly inside confirm callbacks risks thread-safety bugs, backpressure stalls, and deadlocks.

## 5. Why Waiting for Confirm After Every Message Kills Throughput

Consider the naive loop:

```java
channel.confirmSelect();
for (byte[] payload : messages) {
    channel.basicPublish("orders.events", "order.created",
            true, properties, payload);
    channel.waitForConfirmsOrDie(10_000);
}
```

Every message pays a full **network + broker durability + confirmation round trip** before the next message leaves. With p50 confirm latency ≈ 20 ms, single-channel throughput caps near ~50 messages/s even if the broker handles thousands/s:

\[
\mu_{\text{stop-and-wait}} \lesssim \frac{1}{L_{\text{confirm}}}
\]

At 100 ms/confirm, ideal throughput is ~**10 messages/s/channel** before CPU, serialization, or socket overhead.

### Comparing Three Approaches

| Approach | Complexity | Throughput Potential | Risks and Mitigations |
|---|---|---|---|
| **A. Sync per message** | Low | Low (stop-and-wait bottleneck) | Simple, unsuitable for sustained high throughput |
| **B. Batch publish then sync wait** | Medium | Higher; amortizes RTT/fsync | Preserve batch IDs; retry `UNKNOWN` safely on timeout |
| **C. Async confirms + bounded in-flight** | Higher | Strong when window is tuned | Map `seq → eventId`, handle NACK/return, memory cap, recovery |

Batch example:

```java
channel.confirmSelect();
int batchSize = 100;
int sentInBatch = 0;
for (byte[] payload : messages) {
    channel.basicPublish("orders.events", "order.created",
            true, properties, payload);
    sentInBatch++;
    if (sentInBatch == batchSize) {
        channel.waitForConfirmsOrDie(10_000);
        sentInBatch = 0;
    }
}
if (sentInBatch > 0) {
    channel.waitForConfirmsOrDie(10_000);
}
```

**Never treat a batch timeout as proof the whole batch failed.** A timeout means some confirm results are unknown; several messages in that batch may already be accepted. Proper handling stores `eventId`s in an outbox, tracks individual publishes/confirms (or retries `UNKNOWN` with consumer dedup), and bounds batch sizes so JVM heap stays safe.

### Pipelined Confirm Window to Prevent Overload

A robust async publisher enforces a **cap on unconfirmed events** (e.g., 100–1,000 as a lab starting point). When alarms slow confirms, the window fills up; the publisher **stops polling more outbox rows**, pushing backpressure onto durable storage instead of hoarding millions of payloads in JVM heap.

```text
pendingOutboxRows = durable DB
inFlightWindow = 200

while (hasPending && !shutdown) {
  waitUntil(inFlightCount < 200);
  publish(nextEventId, payload);
  track(sequenceNumber -> eventId);
}

onConfirm(ACK):
  if (noReturnFor(eventId)) markOutboxAccepted();
  releaseWindowSlot();

onConfirm(NACK/timeout/connectionLost):
  keepOutboxPendingOrUnknown();
  releaseWindowSlot only after reconciling channel generation;
  retry via bounded scheduler, preserving eventId;
```

This is **pseudocode**, lacking automatic connection recovery and ordering guarantees. Production implementations need channel generations, per-message correlation, bounded futures/timeouts, jittered retries, and strict checks ensuring `return` callbacks settle before acceptance.

## 6. Disk Branch: When RabbitMQ Runs Short on Storage

RabbitMQ enforces a **free disk space alarm**: if free space on the message/database filesystem drops below `disk_free_limit`, the broker **blocks publishing connections**. Even transient messages can page to disk under RAM pressure; accepting unbounded publishes would fill the filesystem and crash the broker.

```mermaid
flowchart LR
  P["Publishers"] --> B["RabbitMQ publishers blocked"]
  D["Node X: free disk space\n< disk_free_limit"] --> B
  B --> T["App socket backpressure;\nconfirm waits / timeouts"]
  Q["Existing queues"] --> C["Consumers keep draining\nif queues remain available"]
  C --> FREE["Shrink backlog / free disk\nper retention and queue type"]
  FREE -.-> D
```

### Disk Alarm Thresholds

Current RabbitMQ docs note a default `disk_free_limit` of **50 MB**—convenient for booting dev tutorials on small drives, **unsafe for production**. Production checklists recommend setting the free disk alarm watermark at least roughly equal to the broker's **memory high watermark**, adjusted for peak write rates, retention, I/O, and recovery margins.

Example `rabbitmq.conf`:

```ini
# Production-sized watermark illustration; size to actual workload.
disk_free_limit.absolute = 4Gi
```

Runtime override command (operational tool—**never** run blindly mid-incident):

```bash
# Runtime only: update rabbitmq.conf to persist across restarts.
rabbitmqctl set_disk_free_limit 4Gi
```

**Warning:** Dropping `disk_free_limit` from `4Gi` to `50MiB` just to silence the alarm lets publishers keep filling a nearly full disk until the broker crashes or suffers severe write errors. Always **expand real disk capacity, throttle ingress, drain backlogs, or review retention** first. Adjust thresholds only after headroom analysis—never as a "fix" for disk saturation.

### Disk Alarm vs. Disk I/O Bottleneck

| Symptom | Disk Alarm Firing? | What Publishers See | What Else to Measure |
|---|---|---|---|
| Disk free below watermark | Yes | Blocked connections, publish timeouts | Free bytes, PV usage, alarming node |
| Ample free space yet high fsync p99 | Usually no | High confirm latency even while `running`/`flow` | Disk latency/IOPS, write throughput |
| Slow quorum leader replication | Not necessarily | Slow confirms from followers/network/disk | Majority/leader, network RTT, Raft metrics |
| Persistent store batching fsyncs | No | Confirm ACKs take hundreds of ms | Confirm histogram; batch vs. sync-per-message |
| Read-only filesystem / CSI I/O error | Possibly | Queue errors, disconnects, `UNKNOWN` confirms | Pod/OS logs, mount health, data safety |

**Lots of free space does not guarantee fast disk.** A 200 GiB volume with poor IOPS or throttling still drags down persistent confirms. On Kubernetes, check **PVC/PV specs, storage classes, CSI/disk throttling, and node fsync p95/p99**—not merely `df -h`.

### Node/Queue Placement and Storage Scope

If a quorum queue's leader sits on node A with followers on B and C, inspect **all three nodes A, B, and C**: majority acceptance involves followers, so one slow disk can drag replication. Furthermore, **an alarm on any single node blocks publishers cluster-wide**, so checking only the node your Java publisher connects to is never enough.

## 7. Memory Branch: When the Erlang VM Crosses Its Watermark

RabbitMQ configures `vm_memory_high_watermark`, defaulting around **0.6 (60%) of recognized RAM**. When a node's footprint exceeds this limit, it raises a **memory alarm** and applies backpressure to publishers cluster-wide. Note that this threshold is where **publisher throttling begins**, **not a hard RAM ceiling**: RabbitMQ can still allocate above the watermark, and the OS or Kubernetes can still `OOMKill` the process.

```ini
# Illustrative: for a 4Gi container limit, leave comfortable headroom.
vm_memory_high_watermark.absolute = 2Gi
```

RabbitMQ docs recommend setting an **absolute memory watermark inside containers/Kubernetes**, because cgroup limit detection is not accurate in every runtime environment. Never pin the watermark near the cgroup limit expecting alarms to stop OOMKills; leave headroom for runtime buffers, the Erlang VM, kernel caches, and traffic spikes.

### Using Memory Breakdown to Find the Culprit

```bash
rabbitmq-diagnostics status
rabbitmq-diagnostics memory_breakdown --unit megabytes
rabbitmq-diagnostics alarms
```

| Memory Consumer | Example Cause | Action |
|---|---|---|
| Queue processes / message metadata | Many queues/bindings, deep backlogs | Audit queue counts, TTL/retention, drain rate |
| Binary messages / buffers | Oversized payloads, unpaged queued messages | Cap payload size, throttle rates, review queue types |
| Connections / channels | Connection leaks, high churn | Connection pooling, channel reuse, publisher limits |
| Erlang processes / ETS | Queue replicas, plugins, metadata | Inspect node/process/memory breakdown |
| Plugin / management metrics state | Huge queue/connection cardinality | Tune management scrape/stats or plugin footprint |
| JVM app heap (outside broker) | Unbounded pending confirm futures/outbox payloads | Inspect app heap metrics and bound confirm windows |

**Never confuse a Java publisher heap OOM with a RabbitMQ broker memory alarm.** An app JVM can hold 2 million pending futures because callbacks stalled while the broker stays calm, or RabbitMQ can raise an alarm while app heap looks fine. Monitor both ends.

### Does Raising the Memory Watermark Solve It?

Consider raising it only if broker memory is well utilized, host/container RAM has **verified headroom**, latency/GC look healthy, and the owner approves. Bumping `0.6` to `0.9` inside a 4 GiB Pod can cause RabbitMQ to be `OOMKilled` before publisher throttling takes effect. **Default to curbing producer ingress, shrinking buffers/in-flight windows, fixing consumer draining, adding RAM, or distributing queues.**

Runtime command with immediate effect (shown for awareness—**never** use it to dodge legitimate alarms):

```bash
# Verify current limits in rabbitmq-diagnostics status.
# Run only with approved sizing and rollback plan:
rabbitmqctl set_vm_memory_high_watermark absolute 2Gi
```

Runtime overrides vanish on restart unless mirrored in `rabbitmq.conf`. Prefer reviewed, declarative configuration.

## 8. Connection States: `running`, `flow`, `blocking`, and `blocked`

RabbitMQ Management UI and CLI show connection states. **`flow` and `blocked` are not the same**:

| State | Mechanism | Proper Interpretation |
|---|---|---|
| `running` | Normal operation | Does not by itself prove confirms/queues have zero bottlenecks |
| `flow` | **Transient flow control**: broker briefly throttles fast publishers so queues/replication catch up | Caused by broker throughput saturation, usually without memory/disk alarms |
| `blocking` | A resource alarm is active, though this connection has **not yet** published to trigger throttling | Not actively blocked yet |
| `blocked` | Resource alarm active and broker **paused reading** from this publishing connection | Publisher sends/confirms may stall or timeout |
| `closing`/`closed` | Connection shutting down or closed | Inspect close reason, TLS/heartbeats/churn |

Per RabbitMQ docs, during node memory/disk alarms, **consumer-only** connections are not blocked by alarms and can keep draining queues. Since a single TCP connection can both publish and consume, **separate publisher and consumer connections** architecturally so publish backpressure never stalls consumer ACKs.

### What a Blocked Connection Means on the Client

The broker stops **reading frames** from the blocked publisher socket, creating **TCP backpressure**; depending on socket buffers, `basicPublish` may initially return, block, or throw timeout/I/O exceptions while pending confirms stall. Never write:

```java
// WRONG: returning from send != broker accepted.
channel.basicPublish(exchange, key, props, payload);
outbox.markPublished(eventId);
```

Always keep **outbox rows pending** until receiving a confirm ACK without mandatory return—or mark `UNKNOWN` if the connection drops.

### Transient Flow Control Does Not Always Fire `connection.blocked`

The Java Client `BlockedListener` reacts to **resource alarms**, not every transient `flow` throttle. Seeing zero `handleBlocked` callbacks **does not prove the broker isn't flow-controlling publishers**. Inspect `rabbitmqctl list_connections name state`, publish rates, and queue metrics.

### Feedback Loop Model

```mermaid
flowchart TB
  LOAD["Publisher sends too fast"] --> HOT["Queue/replication/disk falls behind"]
  HOT --> FLOW["Broker transient flow or alarm"]
  FLOW --> LAT["Pending confirms and outbox age climb"]
  LAT --> RETRY{"Does app retry immediately and infinitely?"}
  RETRY -->|Yes| STORM["Retry storm / duplicate publishes / heap exhaustion"]
  STORM --> LOAD
  RETRY -->|No| BOUND["Bounded in-flight + backoff\nPreserve idempotency"]
  BOUND --> REC["Match arrival rate to true capacity"]
```

**Retries must shed load**, never amplify pressure. Throttle publish rate, shrink batches, use exponential backoff with jitter and circuit breakers, and retain events safely in a durable outbox rather than deleting messages.

## 9. Measuring Confirm Latency Properly

Construct histograms over exact boundaries:

```text
eventId=E-1001
publish timestamp       = 12:00:00.000
local send returned     = 12:00:00.004
broker confirm ACK time = 12:00:00.105
confirm latency         = 105 ms
publish call duration   = 4 ms
```

Timing `RabbitTemplate.convertAndSend()` or `Channel.basicPublish()` and calling it "confirm latency" measures the wrong thing on async APIs. Measure **the interval from publish invocation to confirm callback/future completion**, alongside:

- p50/p95/p99 confirm latency.
- Outstanding/unconfirmed count and age of the oldest pending item.
- Attempted/s, confirmed/s, returned/s, NACK/s.
- Duration spent in `connection.blocked` and `flow` states (where observable).
- Queue ingress, queue type, leader/followers, persistent vs. transient bytes.
- Producer thread pool/backpressure stats, outbox pending count, and oldest pending age.

### Little's Law for the Confirm Window

Near **steady state**, if publisher acceptance rate is \(\lambda\) events/s and mean confirm latency is \(W\) seconds, average in-flight publishes awaiting confirmation equal roughly:

\[
L = \lambda \times W
\]

For 2,000 confirmed messages/s with 50 ms mean confirm latency:

\[
L \approx 2000 \times 0.05 = 100 \text{ unconfirmed events}
\]

This is an **ideal baseline**, omitting p99 spikes, bursts, redeliveries, payload bytes, and RAM caps. With 1,000 in-flight 1 MiB payloads, the app buffers **~1 GiB raw bytes** before overhead. Bound your window by **count + total bytes + oldest age**, never letting it grow unchecked just to hit a synthetic benchmark.

**During prolonged alarms when confirms stall**, steady state breaks down and Little's Law cannot predict a finite `W`. Never multiply numbers to claim an app can absorb infinite backlog in RAM.

## 10. Gathering Read-Only Evidence with RabbitMQ CLI

First pin down the exact **cluster, broker node, vhost, exchange, queue, and publisher connection name**.

```bash
# Health and resources from a running RabbitMQ node.
rabbitmq-diagnostics status
rabbitmq-diagnostics alarms
rabbitmq-diagnostics memory_breakdown --unit megabytes
rabbitmqctl cluster_status

# Per connection: state=running/flow/blocking/blocked.
rabbitmqctl list_connections \
  name user vhost state channels send_pend

# Publisher confirm mode and unconfirmed count per channel.
rabbitmqctl list_channels \
  name vhost confirm messages_unconfirmed

# Target queue / type / Ready / Unacked / consumers.
rabbitmqctl list_queues -p / \
  name type state messages_ready messages_unacknowledged consumers

# If quorum queue:
rabbitmq-queues quorum_status -p / orders.created.q
```

**Important caveats:**

1. Channel `messages_unconfirmed` is **not** consumer `messages_unacknowledged`.
2. `confirm=true` shows the channel enabled confirms, not that your app implemented callbacks safely.
3. Zero alarms on one node is **insufficient**: check every peer node and historical timelines.
4. Filter `list_queues` by vhost or queue on huge clusters; never scrape CLI snapshots every second.
5. High `send_pend` shows data queued for writing to the client socket—diagnose network/socket pressure rather than assuming disk lag.

### Kubernetes-Specific Evidence

```bash
# Read-only; verify exact namespace and cluster name.
kubectl -n messaging get rabbitmqcluster orders-rmq -o yaml
kubectl -n messaging get pods,pvc -o wide
kubectl -n messaging get events --sort-by=.metadata.creationTimestamp

# Execute CLI inside a Ready RabbitMQ Pod.
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics alarms
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics memory_breakdown --unit megabytes
```

When a PV approaches full, check PVC/storage class/CSI/node filesystems; never wipe PVCs or queues without a recovery plan. Always distinguish cgroup memory limits/`OOMKilled` from RabbitMQ's memory watermark—they are separate mechanisms.

## 11. Management UI and HTTP API: Locating Blocked Connections

Check the Management UI in sequence:

1. **Overview / Nodes:** memory usage, memory watermark, free disk, disk limit, node alarms, total publish/confirm rates.
2. **Connections:** names, client identity, `running`/`flow`/`blocked`/`blocking` states, channel counts, send pending.
3. **Channels:** confirm mode, `messages_unconfirmed`, publish/confirm/return rates.
4. **Exchanges:** publish-in, publish-out, unroutable drops/returns.
5. **Queues:** queue type, Ready/Unacked, leader/quorum members, ingress, ACK rates.
6. **App dashboard:** outbox oldest age, confirm histograms, blocked callback durations, thread pools/heap.

### HTTP API Examples

```bash
# Local disposable management endpoint; use HTTPS in production.
# Pull passwords from a secret manager and disable shell tracing.
curl --fail --silent \
  --user "${RABBITMQ_USERNAME}:${RABBITMQ_PASSWORD}" \
  "http://127.0.0.1:15673/api/nodes"

# Inspect connections; fields depend on broker version.
curl --fail --silent \
  --user "${RABBITMQ_USERNAME}:${RABBITMQ_PASSWORD}" \
  "http://127.0.0.1:15673/api/connections" |
  jq '.[] | {name, user, vhost, state, channels, send_pend}'

# URL-encode queue names and vhosts; "/" -> "%2F".
curl --fail --silent \
  --user "${RABBITMQ_USERNAME}:${RABBITMQ_PASSWORD}" \
  "http://127.0.0.1:15673/api/queues/%2F/orders.created.q" |
  jq '{name, type, state, messages, messages_ready,
       messages_unacknowledged, consumers}'
```

**Never log raw production JSON blindly**: responses may hold sensitive client properties, usernames, routing details, or internal metadata. Extract only needed fields, enforce separate Management API RBAC, and keep management admin credentials out of publisher runtimes.

### Metrics That Must Not Be Equated

- Exchange `publish in/s` differs from queue `enqueue/s` under fanouts or mandatory returns.
- `Messages confirmed/s` measures broker publish acceptance, **not** consumer `ACK/s`.
- Elevated `messages_unconfirmed` can signal slow fsync, quorum lag, or alarms—correlate logs and connection states.
- Management API fields may be omitted or `null` when idle: **missing ≠ 0**.

## 12. Prometheus: Tracking Confirm Backlogs, Flow Control, and Resources

The RabbitMQ Prometheus plugin typically listens on port `15692`. `/metrics` provides **aggregated** metrics by default, while `/metrics/detailed` exposes per-object families (exchanges, connections, channels). Per-object scraping adds cost, so enable only what you need for publisher diagnostics.

```bash
# Node metrics (aggregated).
curl --fail 'http://127.0.0.1:15693/metrics'

# Exchange publish/confirmed/unroutable counts.
curl --fail \
  'http://127.0.0.1:15693/metrics/detailed?family=exchange_metrics'

# Channel outstanding publishes; carries high cardinality cost.
curl --fail \
  'http://127.0.0.1:15693/metrics/detailed?family=channel_metrics'

# TCP pending packets, channel counts, etc.
curl --fail \
  'http://127.0.0.1:15693/metrics/detailed?family=connection_metrics'
```

**Note:** `/metrics/detailed` requires valid `family=...` query parameters; never call it bare and assume "the broker has no metrics." On clusters with tens of thousands of connections/channels, channel-level scraping can overload monitoring—use targeted or time-boxed scrapes instead of blowing up cardinality mid-incident.

### Exchange PromQL Queries (Counters)

```promql
# Publish attempts observed by the broker per exchange.
rate(
  rabbitmq_detailed_exchange_messages_published_total{
    job="rabbitmq-exchanges"
  }[5m]
)

# Broker publisher confirmations per exchange.
rate(
  rabbitmq_detailed_exchange_messages_confirmed_total{
    job="rabbitmq-exchanges"
  }[5m]
)

# Mandatory=true messages returned due to NO_ROUTE.
rate(
  rabbitmq_detailed_exchange_messages_unroutable_returned_total{
    job="rabbitmq-exchanges"
  }[5m]
)

# Non-mandatory unroutable messages dropped.
rate(
  rabbitmq_detailed_exchange_messages_unroutable_dropped_total{
    job="rabbitmq-exchanges"
  }[5m]
)
```

### Channel / Connection PromQL Queries (Gauges)

```promql
# Publishes still awaiting broker confirm per channel.
rabbitmq_detailed_channel_messages_unconfirmed{
  job="rabbitmq-publisher-channels"
}

# Packets pending send over the network connection.
rabbitmq_detailed_connection_pending_packets{
  job="rabbitmq-connections"
}
```

**Never use `rate(channel_messages_unconfirmed[5m])` as confirms/s**: it is a gauge, not a counter. Similarly, never subtract aggregate `attempted/s - confirmed/s` across mismatched scrape times or nodes and declare "lost messages"—confirmation latency, fanouts, returns, and counter resets distort naive subtraction.

### Charts Worth Standardizing

| Chart | Source | Key Signal |
|---|---|---|
| Confirm latency p50/p95/p99 | **App** Micrometer/OTel Timer | Disk, quorum, or client wait bottleneck |
| Attempted vs. confirmed vs. returned vs. NACK | App + exchange metrics | Routing, errors, and acceptance |
| Unconfirmed per publisher channel | Channel detailed metric | Saturated confirm window |
| Connection states `flow`/`blocked` | Management UI/API/CLI | Distinguishes flow control vs. alarms |
| Broker memory used / watermark | Node metrics + diagnostics | Memory alarm proximity |
| Disk free bytes / disk limit | Node metrics + CSI/node | Disk alarm / capacity shortage |
| Queue Ready/Unacked & consumer ACK | Queue detailed metrics | Whether downstream drains free disk/memory |
| Quorum leader/members, Raft health | Queue CLI/Prometheus | Replication bottlenecks |
| JVM pending futures/heap | Application | Async producer memory leaks |
| Outbox oldest age | Application DB | Whether business publish backlog actually clears |

A **broker node metric** may appear across multiple scrape targets or cluster-wide; separate **node-local** from **cluster-global** series so you never triple-count a 3-node cluster. Confirm latency histograms belong in the application, since only the client knows `publish_time → confirm_time` per `eventId`.

## 13. Java Client: Handling `connection.blocked` and `connection.unblocked`

RabbitMQ Java Client supports `BlockedListener`. In AMQP 0-9-1, this is a **connection-level notification** for resource alarms (memory or disk). It measures blocked time accurately, **but misses transient `flow` throttling**.

```java
package example.rabbitpublisher;

import com.rabbitmq.client.BlockedListener;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.io.IOException;
import java.time.Instant;
import java.util.concurrent.atomic.AtomicLong;

public final class BlockedConnectionExample {
    public static Connection connect() throws Exception {
        ConnectionFactory f = new ConnectionFactory();
        f.setHost(System.getenv().getOrDefault(
                "RABBITMQ_HOST", "127.0.0.1"));
        f.setPort(Integer.parseInt(System.getenv().getOrDefault(
                "RABBITMQ_PORT", "5673")));
        f.setUsername(System.getenv("RABBITMQ_USERNAME"));
        f.setPassword(System.getenv("RABBITMQ_PASSWORD"));
        f.setAutomaticRecoveryEnabled(true);

        Connection connection =
                f.newConnection("publisher-with-blocked-listener");
        AtomicLong blockedAtNs = new AtomicLong(-1L);
        connection.addBlockedListener(new BlockedListener() {
            @Override
            public void handleBlocked(String reason) throws IOException {
                blockedAtNs.compareAndSet(-1L, System.nanoTime());
                System.err.println(
                        "RabbitMQ resource BLOCKED: " + reason
                        + " at " + Instant.now());
            }

            @Override
            public void handleUnblocked() throws IOException {
                long firstNs = blockedAtNs.getAndSet(-1L);
                if (firstNs >= 0) {
                    double seconds =
                        (System.nanoTime() - firstNs) / 1_000_000_000.0;
                    System.err.printf(
                            "RabbitMQ UNBLOCKED after %.2fs%n", seconds);
                }
            }
        });
        return connection;
    }
}
```

**Limitations:** If a connection drops or recovers while blocked, the listener may miss a clean `blocked → unblocked` cycle. Cap outstanding confirms, track sockets/reconnects, and reset timers per connection generation—never let a stale `blockedAtNs` make you believe a broker stayed blocked post-failover.

**Security:** Never log AMQP URLs with embedded passwords or raw payloads. Because `reason` may reveal infrastructure details, keep it inside access-controlled production logs.

## 14. Java Client: Benchmarking Single vs. Batch Confirms

Measure both modes **on identical workloads** to isolate stop-and-wait slowdowns. The snippet below declares a durable exchange/queue on a **single-node lab**, sends persistent messages with `messageId` and `mandatory=true`, and waits for confirms:

```java
package example.rabbitpublisher;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BlockedListener;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;

public final class ConfirmModesLab {
    static final String EXCHANGE = "lab.publisher.events";
    static final String ROUTING = "orders.demo";
    static final String QUEUE = "lab.publisher.q";

    static ConnectionFactory factory() {
        ConnectionFactory f = new ConnectionFactory();
        f.setHost("127.0.0.1");
        f.setPort(5673);
        f.setVirtualHost("/");
        f.setUsername(System.getenv("RABBITMQ_USERNAME"));
        f.setPassword(System.getenv("RABBITMQ_PASSWORD"));
        return f;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1 ||
            !(args[0].equals("single") || args[0].equals("batch"))) {
            throw new IllegalArgumentException(
                    "Usage: ConfirmModesLab single|batch");
        }
        final String mode = args[0];
        final int count = 200;  // bounded lab workload
        final int batchSize = mode.equals("single") ? 1 : 50;
        AtomicInteger returned = new AtomicInteger();

        try (Connection connection =
                    factory().newConnection("confirm-modes-lab");
             Channel ch = connection.createChannel()) {
            connection.addBlockedListener(new BlockedListener() {
                @Override
                public void handleBlocked(String reason) {
                    System.err.println("RESOURCE BLOCKED: " + reason);
                }
                @Override
                public void handleUnblocked() {
                    System.err.println("RESOURCE UNBLOCKED");
                }
            });
            ch.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.DIRECT, true);
            ch.queueDeclare(QUEUE, true, false, false, null);
            ch.queueBind(QUEUE, EXCHANGE, ROUTING);
            ch.confirmSelect();
            ch.addReturnListener(ret -> returned.incrementAndGet());
            long started = System.nanoTime();
            int outstandingThisBatch = 0;

            try {
                for (int i = 0; i < count; i++) {
                    String id = "BENCH-" + mode + "-" + i;
                    byte[] payload = (
                            id + ";synthetic-order-event")
                            .getBytes(StandardCharsets.UTF_8);
                    AMQP.BasicProperties props =
                            new AMQP.BasicProperties.Builder()
                                    .messageId(id)
                                    .contentType("text/plain")
                                    .deliveryMode(2)
                                    .build();
                    ch.basicPublish(
                            EXCHANGE, ROUTING, true, props, payload);
                    outstandingThisBatch++;
                    if (outstandingThisBatch >= batchSize) {
                        ch.waitForConfirmsOrDie(15_000);
                        outstandingThisBatch = 0;
                    }
                }
                if (outstandingThisBatch > 0) {
                    ch.waitForConfirmsOrDie(15_000);
                }
            } catch (Exception failure) {
                System.err.println(
                        "Publish/confirm outcome UNKNOWN for some messages: "
                        + failure.getClass().getSimpleName());
                throw failure;
            }

            double seconds =
                    (System.nanoTime() - started) / 1_000_000_000.0;
            System.out.printf(
                    "mode=%s total=%d returned=%d elapsed=%.3fs"
                    + " batchSize=%d rate=%.1f/s%n",
                    mode, count, returned.get(), seconds,
                    batchSize, count / seconds);
            if (returned.get() != 0) {
                throw new IllegalStateException(
                        "Unroutable publish(s) detected!");
            }
        }
    }
}
```

### Benchmark Accuracy Notes

- `single`: waits for confirm after **each message**, exposing stop-and-wait directly.
- `batch`: sends 50 messages before waiting; against remote brokers this usually boosts throughput noticeably. **Never hardcode "20× faster"** because network RTT, disk, and quorum latency vary.
- `deliveryMode(2)` and durable queues mimic persistent workloads, though **a single-node classic queue does not test HA**.
- `mandatory=true` + `ReturnListener` detects `NO_ROUTE`, yet console success only proves **broker publish acceptance** in the lab—not consumer business completion.
- If `waitForConfirmsOrDie` times out, some messages may already be persisted while others aren't; this lab omits an outbox for retries/reconciliation. **Never deploy this class as a production publisher.**
- Real apps must correlate `messageId`/`eventId` inside return handlers rather than merely incrementing an `AtomicInteger`.
- Never share this `Channel` concurrently across publisher threads; Java Client channels require serialization or channel-per-thread/lease pools.

### Why Not Replace Confirms with `tx.select` / `tx.commit`?

AMQP transactions impose massive overhead compared to publisher confirms; RabbitMQ officially recommends confirms for reliable publishing. Never turn on AMQP transactions just to get synchronous confirmation on hot paths. When tying DB writes to publishes, use a **transactional outbox**—never treat AMQP transactions as distributed ACID transactions with your database.

## 15. Spring Boot / Spring AMQP: Correlated Confirms and Returns

Spring AMQP's `RabbitTemplate` supports correlated confirms, futures, and callbacks. Example configuration:

```yaml
spring:
  application:
    name: order-outbox-relay
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST:/}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
```

With `publisher-confirm-type: correlated`, Spring `CachingConnectionFactory` and `RabbitTemplate` populate `CorrelationData.getFuture()` per publish. Enable both `publisher-returns` **and** `mandatory` to catch `NO_ROUTE`. Per Spring reference docs, when using `CorrelationData`, Spring guarantees any `returned` message is populated before the confirm future completes.

### Non-Blocking Future Pattern

```java
package example.rabbitpublisher;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public final class CorrelatedEventPublisher {
    private final RabbitTemplate rabbit;
    private final OutboxService outbox;

    public CorrelatedEventPublisher(
            RabbitTemplate rabbit, OutboxService outbox) {
        this.rabbit = rabbit;
        this.outbox = outbox;
    }

    public void sendOne(String eventId, String payload) {
        // Outbox row MUST already be committed before calling.
        CorrelationData cd = new CorrelationData(eventId);
        rabbit.convertAndSend(
                "orders.events", "orders.created", payload,
                msg -> {
                    msg.getMessageProperties().setMessageId(eventId);
                    msg.getMessageProperties().setDeliveryMode(
                            MessageDeliveryMode.PERSISTENT);
                    return msg;
                },
                cd);

        cd.getFuture()
          .orTimeout(10, TimeUnit.SECONDS)
          .whenComplete((confirm, error) -> {
              // Callback ONLY records durable state asynchronously;
              // never publish/retry directly inside the callback.
              if (error != null || confirm == null) {
                  outbox.markOutcomeUnknown(eventId);
                  return;
              }
              if (!confirm.isAck()) {
                  outbox.markPendingRetry(eventId, confirm.getReason());
                  return;
              }
              if (cd.getReturn() != null) {
                  outbox.markUnroutable(eventId);
                  return;
              }
              outbox.markBrokerAccepted(eventId);
          });
    }
}
```

Here `OutboxService` is a **business interface you must implement** with DB persistence, optimistic locking/idempotent updates, and retry policies. This shows the **correlation flow** rather than a full production transaction/lease engine: real code must bound in-flight futures, catch synchronous `convertAndSend` exceptions (e.g., I/O errors), schedule retries from a separate worker, and isolate blocking DB work onto its own thread pool.

**Important note:** `CompletableFuture.orTimeout(...)` can fail the future **before a delayed broker ACK arrives**, transitioning the state to `UNKNOWN`. Never mark a row `FAILED PERMANENT` or delete it merely on timeout. If the DB sits at `UNKNOWN`, outbox reconciliation retries using the **exact same `eventId`**.

### Alternative: `RabbitTemplate` `ConfirmCallback` / `ReturnsCallback`

```java
rabbitTemplate.setConfirmCallback((correlationData, ack, cause) -> {
    // Publisher ACK/NACK, not consumer ACK.
    // Never log raw payload/PII.
});

rabbitTemplate.setReturnsCallback(returned -> {
    // NO_ROUTE: check exchange, routing key, bindings, vhost.
});
```

Each `RabbitTemplate` registers only **one `ConfirmCallback` and one `ReturnsCallback`** per API; alternatively use per-publish `CorrelationData` futures for cleaner correlation. If callbacks perform DB writes, offload to a bounded executor and measure latency so callbacks never stall the confirm pipeline.

### Channel Cache and Publisher Connection Separation

Spring `CachingConnectionFactory` pools channels. A tiny channel cache forces constant **channel churn**, wasting CPU/handshakes and inflating confirm times. Measure channel open/close rates, pending confirms, and callback throughput before enlarging caches. For apps that both publish and consume, configure a separate publisher connection factory so resource alarms/flow control do not choke consumer ACKs.

## 16. Docker Lab: Isolating All Three Causes of Slow Publishers

This lab uses a **disposable RabbitMQ broker**, synthetic data, and Docker. Here we deliberately trigger **memory/disk alarms via runtime threshold changes**, without filling host disks, touching production PVs, or deleting real data.

### Lab Architecture

```mermaid
flowchart LR
  JAVA["Java ConfirmModesLab\nsingle / batch"] --> CON["AMQP 127.0.0.1:5673\nblocked/unblocked listener"]
  CON --> X["lab.publisher.events\nDIRECT"]
  X --> Q["lab.publisher.q\nclassic durable demo"]
  CLI["rabbitmqctl\nlab-only watermark changes"] --> BROKER["Disposable RabbitMQ 4.x\nmanagement + Prometheus"]
  BROKER --> CON
  BROKER --> X
```

**Never extrapolate single-node classic numbers to a 3-node quorum cluster.** This lab teaches confirmation and blocking *mechanics*, not production HA performance or recovery benchmarks.

### 16.1. Running Local RabbitMQ

On POSIX shells (Linux/macOS/WSL/Git Bash); in Windows PowerShell replace line-continuation `\` with backticks or run on one line:

```bash
docker run --rm -d \
  --name rabbitmq-publisher-lab \
  -p 127.0.0.1:5673:5672 \
  -p 127.0.0.1:15673:15672 \
  -p 127.0.0.1:15693:15692 \
  -e RABBITMQ_DEFAULT_USER=publisher_lab \
  -e RABBITMQ_DEFAULT_PASS=local_demo_only \
  rabbitmq:4-management

docker exec rabbitmq-publisher-lab \
  rabbitmq-plugins enable rabbitmq_prometheus

docker exec rabbitmq-publisher-lab rabbitmq-diagnostics status
docker exec rabbitmq-publisher-lab rabbitmq-diagnostics alarms
```

All ports bind to **loopback**. Demo credentials are strictly for the **lab** broker—never reuse on shared networks or commit to Git. Production requires pinned image digests, TLS, KMS/Secrets, PVs, and backups. Because the container uses `--rm` without volumes, stopping it deletes all state.

### 16.2. Java Dependency and Environment

In a Java 17+ project, add:

```xml
<dependency>
  <groupId>com.rabbitmq</groupId>
  <artifactId>amqp-client</artifactId>
  <!-- Use version from your build BOM rather than hardcoding arbitrarily. -->
</dependency>
```

Place `ConfirmModesLab.java` (Section 14) in its matching package and export credentials:

```bash
export RABBITMQ_USERNAME=publisher_lab
export RABBITMQ_PASSWORD=local_demo_only
```

Run the class from your IDE with program argument `single` or `batch` (or via Maven/Gradle with `amqp-client` on classpath).

### 16.3. Verifying Topology

`ConfirmModesLab` declares a durable direct exchange and classic durable queue bound on `orders.demo`. After running at least one mode, verify:

```bash
docker exec rabbitmq-publisher-lab rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged consumers

docker exec rabbitmq-publisher-lab rabbitmqctl list_channels \
  name confirm messages_unconfirmed

curl --fail \
  'http://127.0.0.1:15693/metrics/detailed?family=exchange_metrics'
```

With no consumer attached, Ready grows and **stays up**—expected in this lab. Publisher confirm ACKs still succeed: **consumer absence does not stop the broker from confirming publishes accepted by a durable queue**.

## 17. Lab A — Comparing Per-Message vs. Batched Confirm Throughput

**Goal:** Rule out "slow because of broker disk alarm" when the publisher is actually running synchronous stop-and-wait confirms per message.

1. Confirm `rabbitmq-diagnostics alarms` is empty.
2. Run `ConfirmModesLab single` (200 synthetic messages).
3. Record elapsed time, messages/s, and confirm wait metrics.
4. Run `ConfirmModesLab batch` (200 synthetic messages, batch size 50).
5. Check `list_channels messages_unconfirmed` mid-run and per-exchange confirmed rates.
6. Repeat several times after warm-up on identical disk/CPU/network.

| Illustrative Observation | `single` | `batch` |
|---|---|---|
| Publishes | 200 | 200 |
| Max wait-for-confirm calls | 200 | 4 |
| Persistent messages | Yes | Yes |
| Confirms enabled | Yes | Yes |
| Hypothesis | Every message pays its own RTT/fsync | Batching amortizes waiting overhead |

**The table describes the algorithm, not fabricated benchmark results.** Locally, both modes may look fairly fast; across high-RTT links, the gap widens sharply. If batched publishing is still slow, inspect **disk I/O, quorum replication, flow/alarms, connection/channel churn, and app bottlenecks**.

**Sanity check:** Ending Ready near 400 after both runs with no consumer is normal. Never run `purge` to imitate clearing a prod queue; stopping the lab container cleans everything.

## 18. Lab B — Triggering a Memory Alarm Without Exhausting Host RAM

RabbitMQ docs explain setting the memory high watermark to `0` to **block publishers immediately**. Use this strictly on your confirmed disposable **`rabbitmq-publisher-lab`** container—never on production or shared brokers.

### 18.1. Trigger

```bash
# ONLY on rabbitmq-publisher-lab.
docker exec rabbitmq-publisher-lab \
  rabbitmqctl set_vm_memory_high_watermark 0

# Verify alarm fires:
docker exec rabbitmq-publisher-lab rabbitmq-diagnostics alarms
docker exec rabbitmq-publisher-lab rabbitmqctl list_connections \
  name state channels send_pend
```

### 18.2. Observe

- Run `ConfirmModesLab batch` in a **second terminal**. Watch it stall, print `RESOURCE BLOCKED: ...` from `BlockedListener`, or fail on confirm wait timeout.
- In Management UI Connections, observe states shifting to `blocked` or `blocking` depending on whether the connection attempted to publish.
- Confirm via `rabbitmq-diagnostics alarms` that this is a **memory alarm** rather than guessing from a confirm timeout.
- Expect zero new publisher confirm ACKs while blocked; earlier publishes may already be accepted.

### 18.3. Mandatory Restore

```bash
# Restore default relative threshold on the lab.
docker exec rabbitmq-publisher-lab \
  rabbitmqctl set_vm_memory_high_watermark 0.6

docker exec rabbitmq-publisher-lab rabbitmq-diagnostics alarms
docker exec rabbitmq-publisher-lab rabbitmqctl list_connections \
  name state channels
```

If a real container used a threshold other than `0.6`, restore its **exact pre-test value**. Once cleared, new publishes flow again; any `UNKNOWN` outcomes still need controlled retries via `eventId`/outbox. Re-run `batch` to confirm normal operation.

**Takeaway:** Confirm timeouts can be a *symptom of an alarm*, not a batching bug. **Disabling publisher confirms never fixes broker memory pressure.**

## 19. Lab C — Triggering a Disk Alarm with an Artificial Watermark

Never fill a real Docker host filesystem. Instead, on the **disposable lab broker**, set `disk_free_limit` above available free disk so the alarm triggers safely.

### 19.1. Trigger

```bash
# ONLY on disposable broker. Never run in prod.
# 100TB exceeds free disk on almost any lab host.
docker exec rabbitmq-publisher-lab \
  rabbitmqctl set_disk_free_limit 100TB

docker exec rabbitmq-publisher-lab rabbitmq-diagnostics alarms
docker exec rabbitmq-publisher-lab rabbitmqctl list_connections \
  name state channels
```

If your lab host happens to have >100 TB free, verify free space first and pick a higher limit rather than filling the disk. Notice publishers get blocked whenever ***free space < configured limit***—even before filesystem space hits zero.

### 19.2. Observe

- Run `ConfirmModesLab batch` and watch blocked callbacks/timeouts mirror the memory alarm.
- Compare `rabbitmq-diagnostics alarms`: a **disk alarm** is explicitly reported even though publisher symptoms look identical.
- Inspect Management UI node free disk vs. configured limit and log alarm start/clear timestamps.
- Do not infer storage corruption from an alarm induced by a synthetic threshold.

### 19.3. Mandatory Restore

```bash
# Default for dev/demo RabbitMQ images is 50MB.
# In real environments, always restore the exact pre-incident limit.
docker exec rabbitmq-publisher-lab \
  rabbitmqctl set_disk_free_limit 50MB

docker exec rabbitmq-publisher-lab rabbitmq-diagnostics alarms
```

**Never use "lower disk limit to 50MB" as a production fix.** This solely restores the **dev image lab default**; production limits require real headroom (at least near the memory watermark per RabbitMQ production checklists).

### 19.4. Lab Cleanup

```bash
# Stop only the disposable lab container; leave other containers untouched.
docker stop rabbitmq-publisher-lab
```

With `--rm` and no mounted volumes, all synthetic queues/messages vanish. Before running any threshold command, double-check your **Docker context** and container name—never paste `set_vm_memory_high_watermark 0` or `set_disk_free_limit 100TB` into shared clusters.

## 20. When No Alarms Are Active Yet Confirms Stay Slow

This branch is crucial: **`alarms = none` never guarantees broker health or fast confirms**.

| Bottleneck | Signal | Verification / Fix |
|---|---|---|
| **Stop-and-wait publisher** | Normal confirm latency yet low confirmed/s | Switch to batched or async bounded window |
| **Disk fsync latency** | No alarm, high disk p99, high persistent confirm p99 | Inspect storage IOPS/throughput, utilization, PV/CSI latency |
| **Quorum replication** | Slow leader/follower, Raft leader elections | Check `quorum_status`, network RTT, member placement |
| **Hot single queue** | Adding publisher channels yields zero throughput gain | Test workload sharding across multiple queues |
| **Fanout to many queues** | One publish waits on multiple destination queues | Audit exchange bindings/types; prune needless fanouts |
| **Network latency/loss** | Elevated RTT, TCP retransmits, TLS handshakes | Inspect NICs, proxies/LBs, region locality |
| **Channel churn / shared channel** | Rapid channel opens/closes, protocol errors | Fix concurrency/channel caching; never share raw publish channels |
| **App DB outbox bottleneck** | High broker confirmed/s yet slow outbox drain | Tune DB selects/locks/transactions and relay threads |
| **CPU cgroup throttling** | Publisher/consumer JVM throttled on CPU | Inspect app CPU throttling and worker stacks |
| **Unroutable routing** | Rising `basic.return NO_ROUTE` alongside ACK | Fix exchanges, bindings, routing, vhost; enforce mandatory returns |
| **Connections in `flow`** | Broker throttling publishers without resource alarms | Tune rate shaping, queue capacity, disk/network |

### Fanout Latency Follows the Slowest Routed Queue

When a fanout exchange routes an event to **three** queues, RabbitMQ confirms only after **those routed queues** accept it. If one queue sits on a sluggish leader or slow disk, confirms slow down even if the other two queues are fast. Inspect **all exchange bindings and every queue's type, leader, and members**—never just the biggest queue.

### Classic vs. Quorum vs. Stream

Benchmark comparisons must match durability guarantees. A `nonpersistent + auto-delete classic queue` outperforms a `persistent 3-member quorum queue + confirms`, **yet offers totally different durability**. RabbitMQ Streams/Super Streams use append-only retention and offsets well suited to high-throughput logs, not direct drop-in replacements for AMQP work queues needing per-message consumer ACKs, retries, and DLQs.

### Disk Saturation vs. Capacity

A node with 100 GiB free still suffers 200 ms fsync p99 if IOPS saturate. Raising disk watermarks accomplishes nothing; optimize storage I/O, spread quorum leaders, reduce write amplification, or upgrade disk class. **Never shrink quorum member counts arbitrarily** just to "speed up confirms," as that sacrifices HA/Raft safety.

## 21. Timeout / Connection Loss = `UNKNOWN`; Transactional Outbox Is the Anchor

Whenever the broker goes `blocked` or the publisher hits `waitForConfirmsOrDie timeout`, the client **cannot know** whether the queue persisted the message. Naive error handling risks data loss or duplicate orders:

```mermaid
sequenceDiagram
  participant DB as Outbox DB
  participant P as Publisher
  participant R as RabbitMQ
  participant C as Consumer
  DB->>P: E-42 PENDING
  P->>R: basic.publish E-42
  R->>R: Persist / quorum accepts E-42
  Note over P,R: Network drops before confirm ACK reaches publisher
  P->>DB: E-42 stays UNKNOWN/PENDING
  P->>R: Retry SAME eventId E-42 after recovery
  R->>C: Deliver E-42 (possibly twice)
  C->>C: UNIQUE(eventId) inbox + transaction
  C-->>R: ACK after clean or dedup-safe commit
```

### Brief Definitions: Outbox & Inbox

- **Transactional outbox:** Persist business mutations and the pending outbox event in a single DB transaction in the producing service. The relay marks it done only after receiving **broker confirm ACK** with verified routing.
- **Consumer inbox:** Insert the processed `eventId` under a unique constraint **inside the same transaction** as business changes. When retries after `UNKNOWN` cause redeliveries, skip duplicate side effects and ACK cleanly.
- **Idempotent external APIs:** External calls (e.g., payment gateways) need provider idempotency keys, fencing, or sagas—a local DB inbox alone cannot reverse an external HTTP call sent mid-transaction.

### Reference SQL Schema

```sql
-- PostgreSQL illustration; adapt to your schema and transaction model.
CREATE TABLE outbox_event (
    event_id UUID PRIMARY KEY,
    aggregate_id TEXT NOT NULL,
    payload JSONB NOT NULL,
    state TEXT NOT NULL CHECK (
        state IN ('PENDING', 'IN_FLIGHT', 'UNKNOWN', 'ACCEPTED')
    ),
    attempt_count INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_attempt_at TIMESTAMPTZ,
    broker_accepted_at TIMESTAMPTZ
);

CREATE TABLE inbox_event (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (consumer_name, event_id)
);
```

Inside the relay, `IN_FLIGHT` does not mean "sent"; enforce leases/timeouts moving crashed `IN_FLIGHT` rows back to `UNKNOWN` so outbox rows never wedge permanently. Transition to `ACCEPTED` strictly on matching confirm ACK + channel generation without mandatory return. On NACK/Return, move to retry or quarantine by cause; on timeout, **preserve replayability with deduplication**.

### Why Broker Confirm ACK ≠ Exactly-Once

The broker can confirm a publish and consumers can apply it, yet if the publisher misses the ACK and retries, duplicates still happen. Quorum queues replicate queue state via majority consensus, **never deduplicating business logic**. End-to-end exactly-once semantics demand business-layer idempotency and transactions—never advertise "enabling publisher confirms eliminates duplicates."

### Never Retry Batches Infinitely Post-Alarm

A tight loop:

```text
while (confirmTimeout) {
  resendEveryPendingMessageImmediately();
}
```

multiplies publishes, swells pending memory, and prolongs alarms. Instead:

1. Temporarily shrink concurrency and outbox batch sizes.
2. Apply exponential backoff with jitter and capped retry rates.
3. Respect `connection.blocked`/alarms; keep rows safely in the durable outbox until the broker recovers.
4. Reconnect gently—never open 10,000 sockets the instant an alarm clears.
5. Retry using the **exact same stable `eventId`/idempotency key**.
6. Track oldest pending age and reconcile previously accepted events.

## 22. Picking the Right Remediation on Disk Alarms

Disk alarms are a **safety guardrail against full disks**, not random bugs. Follow this priority order:

| Step | Action | Verification |
|---|---|---|
| 1 | Pinpoint **which node(s)** hold the alarm | `rabbitmq-diagnostics alarms` per node, logs/metrics |
| 2 | Identify the filesystem storing RabbitMQ data | PV/volume, `rabbitmq-diagnostics status` database dir |
| 3 | Measure free bytes, IOPS, latency, queue bytes | OS/CSI/cloud metrics (never look only at inodes or space) |
| 4 | Curate/throttle producer ingress cleanly | Retain in outbox; keep confirms enabled |
| 5 | Confirm consumers drain and queues retain majority | Ready/Unacked, ACK success/s, quorum status |
| 6 | Expand **real disk capacity** if needed | CSI expansion, storage plan, filesystem resize |
| 7 | Adjust retention/TTL policies | Strictly with business sign-off for expirations |
| 8 | Safely prune **old logs, core dumps, or temp files** if verified safe | Never touch RabbitMQ database/message files |
| 9 | Verify alarm clears and publisher ACKs resume | Time series, `blocked → unblocked`, falling outbox age |
| 10 | Update capacity plan and change record | Size watermarks for peak + DR margins |

**Never manually delete** `/var/lib/rabbitmq/mnesia`, quorum Raft logs, stream segment files, or PV/PVCs to free space. RabbitMQ manages internal formats and replicas; manual file deletion corrupts queues or destroys cluster majority.

### Why Disk Alarms Persist Even with Active Consumers

Common causes:

- Consumers aren't ACKing, so true backlog never shrinks.
- Messages are dead-lettering/replicating, or disk compaction/retention segments take time to reclaim.
- Large DLQs or retention streams retain old disk footprints.
- Quorum leaders/members are unavailable, blocking draining.
- Non-RabbitMQ logs or sidecar files consume the shared filesystem.
- Throttled PV disk classes burst out of credits, stalling fsync/compaction.

Cutting producer ingress only stops growth; **it does not instantly free occupied blocks**. Trace retention, consumer success, and storage compaction for your queue type.

## 23. Picking the Right Remediation on Memory Alarms

| Signal | Possible Meaning | Action |
|---|---|---|
| Queue bytes / Ready surging | Burst ingress outpaces drain | Rate-limit producers, check consumers |
| Rapidly climbing connections/channels | Connection leak or pool misconfig | Cleanly close idle leaks, reuse channels |
| High `binary` in `memory_breakdown` | Huge payloads buffered in RAM | Shrink payload sizes, cap send rates |
| Large Erlang processes / ETS | Heavy queue/stream replicas or plugin state | Revisit sizing, topology, plugin overhead |
| Alarm firing despite low Pod RSS | Memory accounting, cgroup, or limit mismatch | Inspect actual watermark, cgroup stats, diagnostics |
| Pod `OOMKilled` with zero alarms | Cgroup ceiling hit below/independently of watermark | Lower watermark relative to cgroup limit for headroom |
| App heap OOM, zero broker alarms | Unbounded pending confirm futures | Cap in-flight windows, use DB outbox, profile GC |

### Kubernetes Memory Guidance

If a Pod's memory limit is 4 GiB and RabbitMQ's watermark sits at 3.9 GiB, the kernel can **`OOMKill` the container** before backpressure stabilizes due to untracked memory or brief spikes. Set `vm_memory_high_watermark.absolute` with proven headroom, watching Erlang memory, Pod RSS/cgroup usage, host memory, and GC.

**Never push the watermark near or above the cgroup limit.** Size nodes/Pods properly and enforce admission control. In a 3-node cluster, repeated OOMKills bounce queue leaders around—and losing two members stalls quorum. Restore cluster majority before tuning publisher concurrency.

### Sharing One Connection Between Publishers and Consumers

When worker apps both consume and publish replies over **the same TCP connection**, resource alarms can stall unrelated consumer traffic via socket backpressure. Prefer **separate connection factories/physical connections** where architecture allows, while avoiding thousands of idle sockets. In Spring, check caching policies and real connection metrics rather than assuming two `RabbitTemplate`s automatically open separate TCP connections.

## 24. Configuring Thresholds: Protect Data, Never Chase "Zero Alarms"

Sample production node thresholds:

```ini
# Size carefully around cgroups, payload size, quorum overhead, and retention.
vm_memory_high_watermark.absolute = 2Gi
disk_free_limit.absolute = 4Gi
```

If a container limit is only 2 GiB, `2Gi` leaves **zero headroom**. If host disk free sits at 3 GiB, `4Gi` triggers an immediate alarm until storage expands or limits match real capacity. Never copy sample numbers unverified into live clusters.

### Runtime Overrides vs. Persistent Config

| Method | Effect | Operational Notes |
|---|---|---|
| `rabbitmqctl set_vm_memory_high_watermark ...` | Alters runtime memory threshold | Lost on restart; log change record |
| `rabbitmqctl set_disk_free_limit ...` | Alters runtime disk threshold | Mirror into `rabbitmq.conf` for persistence |
| `rabbitmq.conf` in VM/container | Startup configuration | Apply via rolling restart runbook; watch config drift |
| `RabbitmqCluster.spec.rabbitmq.additionalConfig` | Operator-managed config | Verify CRD/operator version and rolling behavior |

**Before adjusting thresholds mid-alarm, confirm whether doing so risks full disks or OOMKills.** A conservative threshold purposefully blocks publishers *before* disk runs dry so recovery headroom exists—never disable it casually.

### Rough Disk & Memory Budgeting

Suppose 3 quorum members store 5 million 1 KiB messages with a 1.6 write/metadata overhead factor:

\[
D_{\mathrm{aggregate}} \approx
5{,}000{,}000 \times 1024 \times 1.6 \times 3
\approx 22.9\,\text{GiB}
\]

This estimates **aggregate cluster payload footprint for one workload**, not total PVC size; add message store metadata, WAL/retention, per-node skew, rebalance headroom, disk free watermarks, OS overhead, logs/backups, and burst room. Quorum queues and Khepri/stream storage have distinct footprints—**benchmark on your exact production queue type and replica count**.

A 10 MiB/s 15-minute burst adds ~9 GiB of raw ingress if consumers stall, even before replication. Fire rate limits and backlog alerts well before headroom evaporates.

## 25. SLOs, Alerts, and Proof Publishers Have Recovered

A dashboard showing only `publish/s` cannot distinguish two systems:

- System A: attempted=10,000/s, confirmed=1,000/s, 9,000/s piling into JVM pending futures.
- System B: attempted=1,000/s, confirmed=1,000/s, p99=100 ms, outbox age steadily falling.

System B is **far healthier** despite lower attempted volume. Build a publisher reliability scorecard:

| SLI / SLO | Suggested Definition | Measurement |
|---|---|---|
| Successful accepted rate | Confirmed ACKs **without mandatory returns** per second | App confirm/returns + outbox |
| Confirm latency p95/p99 | Publish → ACK/NACK for same correlation | Client timer/histogram |
| Oldest unconfirmed age | Age of oldest unsettled publish | Pending map + outbox |
| Outstanding count / bytes | Current in-flight window | App gauge + RabbitMQ channel metric |
| Blocked connection duration | Time spent under resource alarm blocks | `BlockedListener` / app metrics |
| No-route / return rate | Mandatory returns per exchange/event | `RabbitTemplate` returns / RabbitMQ exchange metrics |
| NACK / `UNKNOWN` rate | Broker NACKs + timeouts/disconnects | Publisher callbacks/futures |
| Outbox oldest pending age | Oldest business event awaiting broker acceptance | DB query + app metric |
| Broker free disk headroom | Free bytes minus configured limit | Node/CSI disk telemetry |
| Broker memory headroom | Watermark minus accounted memory | Diagnostics/Prometheus |
| Consumer unique successes | Deduplicated business commits/s | Inbox/transaction audits |

### Alert Patterns

1. **Resource alarm active:** top priority—publishers may block across the cluster.
2. **Blocked > threshold** with climbing outbox age: proves real business lag.
3. **Sustained `confirmed/s < attempted/s`** while `unconfirmed` grows: saturated window or slow broker.
4. **Confirm p99 > SLO with zero alarms:** inspect disk fsync, queue leader, network, and client batching.
5. **Spiking NACK/Return rates:** check resources, routing, permissions, and topology—not just capacity.
6. **Disk free approaching watermark:** warn **early** so storage expands before alarms block traffic.
7. **Growing app pending futures/bytes:** catches producer memory leaks during slow confirms.
8. **Consumer ACK/s falling with climbing Ready:** signals impending disk/memory pressure before publisher alarms fire.

**Exact alarm/byte metric names vary across exporters and RabbitMQ releases.** Verify live `/metrics` names and versioned docs before finalizing PromQL rules. If a metric disappears because scraping failed, **missing ≠ alarm cleared**—alert separately on `up == 0` / no-data.

### Evidence Bundle to Capture Before and After Incidents

```text
UTC timestamp / cluster / node / vhost / exchange / queue
RabbitMQ + Erlang versions, queue type, and quorum member count
App release + Java Client / Spring AMQP version
Publisher attempts / ACKs / NACKs / returns / UNKNOWN per 5m
Confirm p50/p95/p99 and oldest outstanding age
Outstanding count and bytes (per app and per channel)
Connection states running/flow/blocking/blocked
Node alarms + free disk/watermark + used memory/watermark
IOPS / disk fsync p99 / network RTT / CPU/GC
Queue ingress/Ready/Unacked; consumer successful ACK rate
Outbox pending oldest age; business accepted/processed eventIds
Action taken, approver, rollback condition, verification result
```

Never place passwords, private keys, Erlang cookies, or raw customer payloads into incident logs. Store message IDs strictly inside access-controlled logs with retention policies.

## 26. Incident Runbook: Slow Publishers and Confirm Timeouts

### Minutes 0–5: Protect Against Data Loss

1. Confirm exact publisher service, broker cluster, vhost, exchange, and queue type; log **time of onset**.
2. Run `rabbitmq-diagnostics alarms` **across all relevant nodes**, check `list_connections` states, and inspect `BlockedListener` logs.
3. Check app **confirm ACK/NACK/return/`UNKNOWN`**, oldest pending outbox age, queue ingress, and consumer ACK rates.
4. Temporarily **rate-limit publish intake** if broker/app are overwhelmed while **keeping the outbox durable**.
5. Never disable confirms, swap in `tx.select`, purge queues, delete PVCs, raise memory watermarks recklessly, or cut disk limits solely to clear alerts.

### Minutes 5–15: Pick One Primary Branch

| Scenario | Decisive Evidence | Priority Action |
|---|---|---|
| **Confirm stop-and-wait** | Zero alarms, healthy queues, waiting per publish | Switch to bounded batch/async; watch confirm p95/p99 |
| **Disk alarm** | Disk alarm firing, free < disk limit, blocked publishers | Curb ingress; expand disk / drain / adjust retention |
| **Memory alarm** | Memory alarm firing, mem > watermark | Inspect memory breakdown, shrink bursts/buffers, add RAM safely |
| **Transient `flow`** | Connections in `flow`, zero resource alarms | Locate queue/disk/network bottleneck; shape publish rates |
| **Slow quorum / disk fsync** | High confirm latency, high leader/I/O p99, zero alarms | Check replica members, storage class, leader placement |
| **Routing / channel errors** | Mandatory returns or channel exceptions | Fix bindings, permissions, exchanges, routing |
| **App-side bottleneck** | Broker confirmed/s healthy, outbox relay/DB/threads lagging | Fix app DB, thread pools, or channel cache |

### Minutes 15–30: Minimal Targeted Changes

- On **alarms:** throttle publishers safely, expand capacity, or help consumers drain—never "fix" by altering confirm APIs.
- On **stop-and-wait:** canary batches of 50–200 on synthetic/small slices preserving persistence, mandatory returns, and stable `eventId`s.
- On **slow disk fsync:** lower write rates, fix storage bottlenecks, or upgrade IOPS/volume tiers cleanly.
- On **missing quorum members:** restore majority before ramping traffic—never shrink Raft replicas for speed.
- On **full unconfirmed windows:** pause pulling new outbox rows rather than allocating millions of futures.
- On **routing errors:** fix topology and permissions; never mark `NO_ROUTE` as accepted.

After every tweak, compare **confirmed-and-routable/s**, p99, in-flight depth, memory/disk headroom, consumer success/s, and outbox age over matching traffic windows. Roll back if `UNKNOWN`/return rates jump or business SLOs worsen.

### Recovery Verification: Confirm Zero Loss or Duplication

```text
[ ] Zero active resource alarms; blocked duration back to 0
[ ] Publish connections return to running/healthy
[ ] Confirm ACK/s and confirmed+routable throughput meet SLO
[ ] No abnormal NACK/Return/UNKNOWN spikes
[ ] Outstanding window leak-free; JVM heap stable
[ ] Disk free + memory headroom adequate for next burst
[ ] Quorum members / queue leader healthy
[ ] Outbox oldest age falling; pending row count bounded
[ ] Consumer unique successes and DLQ/retries audited
[ ] Producer retries produced zero duplicate business side effects
[ ] Change record and postmortem capture prevention steps
```

**Never declare recovery solely because `connection.blocked` vanished.** Once unblocked, stop-and-wait publishers still crawl; conversely, fast batching that marks `NO_ROUTE` accepted still fails reliability.

## 27. Six Real-World Diagnostic Cases

### Case A — Slow Publisher with Zero Broker Alarms

A Java publisher sits in another region (`RTT = 40 ms`), publishing persistent events followed by `waitForConfirmsOrDie(5000)` in a 10,000-event loop. Confirm p50 ≈ 50 ms, capping single-channel throughput around 20 events/s.

**Diagnosis:** Stop-and-wait. **Action:** switch to batched or bounded async confirms while preserving mandatory returns; monitor confirmed+routable/s, p99, and outbox age. No disk watermark tuning needed when free headroom looks healthy.

### Case B — Disk Alarm After Bulk Data Import

A durable queue carries a deep backlog; node B has 2 GiB free under `disk_free_limit=4Gi`. RabbitMQ raises a disk alarm, publisher connections switch to `blocked`, and app confirm futures time out.

**Diagnosis:** Broker protecting storage—not a Java Client "confirm bug." **Action:** rate-limit producers, restore consumer draining, expand disk/review retention while keeping safe watermarks. Never drop the limit to 50 MB and let producers fill the filesystem.

### Case C — Memory Alarm After Payload Growth

Payloads grow from 2 KiB to 1 MiB while an async-confirm app runs with an unbounded in-flight window. Queue/binary/connection RAM surges; Pod nears its 4 GiB limit and RabbitMQ's 2 GiB watermark triggers alarms blocking producers.

**Diagnosis:** Payload burst + unbounded buffering, not a callback bug. **Action:** cap payload sizes/in-flight bytes, offload large blobs to object storage with references where security allows, rate-limit producers, and add RAM if justified.

### Case D — No Alarms Yet Poor Persistent Confirm p99

A 3-member quorum queue saturates volume IOPS, spiking fsync p99 while node RAM and free disk stay plentiful. Both `single` and `batch` publishers lag far behind baseline.

**Diagnosis:** Storage/replication throughput bottleneck. **Action:** measure queue leader/replica disk latency, network RTT, and quorum status; upgrade storage tier/capacity without touching `disk_free_limit`. Consider queue sharding if hot-queue contention limits throughput and domain ordering permits.

### Case E — Publisher ACKed Yet Queue Received Nothing

Service publishes to an existing exchange with a typo (`routingKey=orders.cretaed`) and no matching binding under `mandatory=false`; the broker ACKs publishes while dropping them as unroutable.

**Diagnosis:** Misrouting, not absent consumers. **Action:** enable `mandatory=true` + returns, fix exchange/bindings/routing/vhost, never mark returned rows accepted in the outbox, and replay safely with deduplication.

### Case F — Alarm Cleared Yet Connection Churn Persists

Disk expands and alarms clear, yet a container opens a fresh `ConnectionFactory.newConnection()` and channel **per event**, driving TLS handshakes, channel churn, high GC, and terrible confirm latency.

**Diagnosis:** Client lifecycle anti-pattern. **Action:** reuse long-lived connections and thread-safe/leased channels via Spring caching, bound publisher workers, and inspect reconnect/heartbeat logs instead of spinning up a 1,000-thread pool opening 1,000 sockets.

## 28. Anti-Patterns to Avoid

| Anti-Pattern | Harm | Better Alternative |
|---|---|---|
| Disabling publisher confirms on timeouts | Destroys proof of durable broker acceptance | Keep confirms; fix alarms, capacity, or wait pattern |
| Equating `basicPublish()` return with confirm ACK | Marks published before broker persistence | Wait for correlated confirm callback/future |
| Treating publish ACK as consumer completion | Violates reliability boundaries | Audit consumer ACKs and DB inbox separately |
| Confirm ACK without mandatory returns | Silently confirms unroutable publishes | `mandatory=true` + `ReturnsCallback` |
| Sync confirm per event over WAN | 1 RTT/event throughput floor | Batched or bounded async in-flight |
| Unbounded 100k-message payload batches | JVM OOM and massive retry blast radius | Cap count, total bytes, and age |
| Retrying inside Java I/O callback threads | Channel races, deadlocks, retry storms | Offload to outbox workers with bounded retry |
| Marking all pending items `FAILED` on disconnect | Causes data loss or blind duplicates | Mark `UNKNOWN`; retry with stable `eventId` + inbox |
| Dropping idempotency on quorum queues | Missed publisher ACKs still create duplicates | Enforce unique `eventId` + transactional inbox |
| Equating `connection.blocked` and `flow` | Confuses resource alarms with transient throttling | Check connection states and `rabbitmq-diagnostics alarms` |
| Raising memory watermark right to container limit | Triggers `OOMKilled` and quorum outages | Keep safe headroom + rate limits |
| Dropping disk limit to 50 MB in prod | Full disks, corruption, failed restarts | Expand storage and drain backlogs |
| Assuming high free disk = fast I/O | Saturated IOPS/fsync still kills confirms | Monitor disk p95/p99 I/O metrics |
| Checking disk only on the publisher's node | Alarms propagate cluster-wide | Inspect every node in the cluster |
| Purging queues to unblock brokers | Deletes live business events | Approved recovery and retention controls |
| Deleting `/var/lib/rabbitmq` to free disk | Destroys data, node identity, and quorum | Follow CSI/queue lifecycle runbooks |
| Shrinking quorum replicas for faster confirms | Compromises HA and Raft safety | Shard queues, upgrade storage, size capacity |
| Benchmarking transient classic instead of durable quorum | Compares mismatched durability guarantees | Keep matching queue type, persistence, and replicas |
| Timing Spring `convertAndSend` as confirm latency | Measures local handoff, not broker round trip | Time `CorrelationData.getFuture()` completion |
| Ignoring mandatory returns | Marks `NO_ROUTE` accepted | Correlate `eventId` with return callbacks |
| Using queue `unacked` to track unconfirmed publishes | Confuses consumer vs. publisher layers | Track channel `messages_unconfirmed` |
| Concluding `/metrics/detailed` empty = no data | Missing `family` query parameter | Scrape explicit families matching version |
| Putting `eventId` into Prometheus labels | Explodes TSDB cardinality | Keep IDs in controlled logs/traces |
| Restarting all 3 broker nodes to clear alarms | Quorum disruption and duplicate recovery | Fix resource pressure; restart safely if required |
| Dropping guardrails once threshold edits silence alerts | Hides root causes and increases risk | Review disk/memory budgets and SLOs properly |

## 29. Hands-On Labs and Observation Drills

Run the drills below strictly on a **disposable Docker lab**. Testing on 3-node staging/quorum clusters requires change approval and isolated fault-injection harnesses—never use synthetic thresholds to block production publishers.

### Exercise A — Triaging Without Alarms

Assume:

```text
Java Publisher:
  basicPublish() call duration p95 = 2ms
  confirm latency p95 = 80ms
  waitForConfirmsOrDie() after each publish
  attempted/s = 12, confirmed/s = 12

Broker:
  disk alarm = false
  memory alarm = false
  connection state = running
  quorum queue healthy
```

Question: Why is throughput far below the expected 2,000/s? Would raising `disk_free_limit` help? Change **only** per-message sync waits to batched waits and re-measure with identical payloads and durability.

**Expected:** Per-message confirms force stop-and-wait with zero evidence of resource alarms. Batched or bounded async windows raise throughput while you continue watching ACKs, returns/`UNKNOWN`, and heap.

### Exercise B — Cluster-Wide Blocking from One Disk Alarm

Suppose a 3-node cluster uses `disk_free_limit.absolute=4Gi`, and node B drops to 1.5 GiB free:

```text
Node rabbit@a: free 10Gi; no local shortage
Node rabbit@b: free 1.5Gi; disk alarm
Node rabbit@c: free 8Gi; no local shortage

Publisher connected to rabbit@a:
  connection state = blocked
  confirm timeouts, rising outstanding age
```

Question: Why is the publisher on node A still blocked? List **three read-only checks** to run before changing thresholds and explain how the outbox protects data.

**Expected:** Resource alarms block publishers **cluster-wide**. Inspect node B's alarm/filesystem, queue backlog/drain rates, and the app outbox; curb ingress and expand real disk rather than lowering thresholds to let producers fill the drive.

### Exercise C — Memory Alarms vs. JVM OOMs

Suppose a publisher allocates one `CompletableFuture` per event, leaving 500,000 pending futures; broker reports zero memory alarms while the publisher Pod gets `OOMKilled`.

Question: Why won't raising the RabbitMQ memory watermark help? What limits will you set, and where should unconfirmed payloads live?

**Expected:** Java heap exhausted, not RabbitMQ memory; enforce bounded in-flight count/bytes/age alongside a durable transactional outbox and bounded async completion.

### Exercise D — Reading `basic.return` Alongside `basic.ack`

`eventId=E-101` is published with `mandatory=true` to an existing exchange whose routing key matches no binding. The broker emits `basic.return NO_ROUTE` followed by publisher confirm `basic.ack`.

Question: Should the outbox row transition to `ACCEPTED`? Why?

**Expected:** **No.** Confirm ACK can still fire on unroutable publishes; the return proves no queue received it. Fix bindings/routing and retry idempotently.

### Exercise E — Same Timeout, Two Different Truths

1. Publisher sends `E-202`; broker persists it, then the connection drops before the confirm arrives.
2. Publisher sends `E-203`; connection gets blocked **before** the broker receives it, so confirm never arrives.

Both time out on the client. Can exception classes alone tell them apart?

**Expected:** No. Without confirms, both are **`UNKNOWN`** to the publisher. Keep rows pending in the outbox and retry with the same `eventId` paired with consumer inbox deduplication. Correlate broker/app logs separately rather than guessing business truth from exception types.

### Exercise F — Misread Metrics

A dashboard displays:

```text
messages_ready = 0
messages_unacked = 20,000
channel_messages_unconfirmed = 15,000
publisher confirmed/s = 1,000
consumer ACK/s = 20
```

Question: Can you conclude publishers finished sending everything? Which two separate bottlenecks might exist?

**Expected:** No. Unconfirmed publishes and unacked consumer deliveries are **separate in-flight windows**: 15,000 publishes still await broker confirmation while 20,000 deliveries await consumer ACKs. Investigate broker publish acceptance/alarms and downstream consumer handlers in parallel.

### Lab Checklist

1. Never use customer data or expose the broker to public IPs.
2. Confirm exact Docker context, container name, and ports before editing thresholds.
3. Capture alarm-free baselines: confirmed/s, latency, Ready/Unacked, app heap.
4. Vary **one variable** per run: single→batch or synthetic memory/disk limits.
5. Record `blocked`/`unblocked` events and metrics over matching time windows.
6. Restore exact initial thresholds after finishing.
7. Stop only the **lab** container you created; never touch unrelated volumes or brokers.
8. Explain why retries preserve `messageId`/outbox rows and rely on consumer deduplication.

## 30. Self-Check Questions

1. How do publisher confirms and consumer acknowledgements differ?
2. Does returning from `Channel.basicPublish()` prove the broker accepted the message?
3. Why does `waitForConfirmsOrDie()` after every message throttle throughput near `1 / confirm latency`?
4. What are the three publisher confirm strategies and their main trade-offs?
5. When a batch confirm times out, can you assume none of the batch reached the broker?
6. Beyond event count, what else must async confirms bound?
7. Does a publisher confirm ACK guarantee the message routed to at least one queue?
8. What extra signal does `mandatory=true` enable, and in what order do Return and ACK arrive?
9. How does a publisher NACK differ from a mandatory Return?
10. When a connection drops before confirm, what outcome belongs in the outbox?
11. Why are a stable `eventId` and transactional inbox required when publishers retry?
12. When RabbitMQ writes persistent messages to a durable classic queue, what step typically precedes confirms?
13. On a quorum queue, what condition from majority members precedes confirms?
14. Why can disk fsync batching yield hundreds of milliseconds of confirm latency without alarms?
15. Roughly what default `vm_memory_high_watermark` do current docs state?
16. Is the RabbitMQ high watermark a hard memory limit?
17. Why use absolute memory thresholds inside containers?
18. Is the default 50 MB disk free limit safe for production?
19. How does RabbitMQ's production checklist advise sizing disk free limits relative to memory watermarks?
20. When a disk alarm fires, what state can publisher connections enter?
21. How do `running`, `flow`, `blocking`, and `blocked` differ?
22. Do resource alarms affect publishers connected to other nodes in the cluster?
23. Why can consumer-only connections keep working while publishers sit `blocked`?
24. Does Java `BlockedListener` receive notifications for every transient `flow` event?
25. If `rabbitmq-diagnostics alarms` reports zero alarms, what else still slows confirms?
26. How do you distinguish low free disk space from disk IOPS/fsync bottlenecks?
27. Which RabbitMQ CLI command shows per-channel `messages_unconfirmed`?
28. At which layer do `messages_unconfirmed` and `messages_unacknowledged` differ?
29. Which RabbitMQ Prometheus metric exposes per-channel unconfirmed publishes?
30. Which metric exposes per-exchange publisher confirm counters?
31. Why shouldn't `rate(channel_messages_unconfirmed)` be used as confirmed/s?
32. Which Spring AMQP settings enable correlated confirms and mandatory returns?
33. What interval does `CorrelationData.getFuture()` measure?
34. Why shouldn't Java Client retries execute directly inside confirm I/O callback threads?
35. Why separate broker resource alarms from JVM publisher heap OOMs?
36. During a broker disk alarm, may you delete `/var/lib/rabbitmq` to free space?
37. Does changing `disk_free_limit.absolute` fix high disk fsync p99 when free space is plentiful?
38. Once publishers unblock yet outbox age fails to drop, what must you inspect?
39. Why can a fanout exchange feeding multiple quorum queues elevate confirm p99?
40. What criteria allow safely closing a slow-publisher incident?

**Answer hints:** (1) broker confirming publisher vs. consumer confirming delivery; (2) no; (3) stop-and-wait round trip per confirm; (4) sync-per-message (low throughput), batch (medium), bounded async (strong yet complex); (5) no; (6) bytes, age, CPU/heap, retries; (7) no; (8) `basic.return` arrives before `basic.ack` on unroutable mandatory sends; (9) broker unable to accept vs. no matching route; (10) `UNKNOWN`; (11) retries can duplicate; (12) durable disk persistence; (13) quorum replica acceptance/confirmation; (14) batched fsync; (15) 0.6 of recognized RAM; (16) no; (17) avoids inaccurate cgroup detection; (18) no; (19) at least roughly equal to memory high watermark depending on workload; (20) `blocked`/`blocking`; (21) normal / transient flow / alarm without publish / alarm blocking publishes; (22) yes; (23) alarms mainly block publish traffic; (24) no; (25) stop-and-wait, flow, disk I/O, quorum, network, client channel churn; (26) free space limit vs. storage I/O latency/IOPS; (27) `rabbitmqctl list_channels ... messages_unconfirmed`; (28) publisher in-flight vs. consumer unacked; (29) `rabbitmq_detailed_channel_messages_unconfirmed`; (30) `rabbitmq_detailed_exchange_messages_confirmed_total`; (31) gauge, not counter; (32) `publisher-confirm-type: correlated`, `publisher-returns: true`, `template.mandatory: true`; (33) publish-to-confirm latency; (34) thread safety, deadlocks, backpressure; (35) resources in two separate processes; (36) no, causes data loss; (37) no; (38) app confirm logic, pending futures, outbox DB, routing, queue/consumer throughput; (39) publish waits on all routed queues; (40) zero alarms, confirmed+routable SLO met, headroom restored, outbox/inbox reconciled, zero duplicate side effects.

## 31. Key Takeaways

- **Slow publishers do not always mean broker disk/memory alarms.** Measure every boundary: publish call, confirm latency, unconfirmed window, blocked duration, free disk, memory usage, queue leaders, and downstream drains.
- **Publisher confirms are a safety mechanism.** Never drop confirms just to boost attempted/s; replace sync-per-message waits with batched or **bounded in-flight** async confirms when stop-and-wait is the bottleneck.
- **Publisher confirm ACK proves neither consumer completion nor routing.** For mandatory publishes, capture `basic.return`/`ReturnsCallback` so `NO_ROUTE` is never marked accepted.
- **Disk alarms** trigger when free space drops below disk limits; the 50 MB dev default is unsafe for production, which needs substantial headroom and capacity planning. Slow **disk I/O** can spike confirm p99 without triggering any alarm.
- **Memory alarms** fire when RabbitMQ memory crosses its watermark (~60% recognized RAM by default); this triggers **backpressure**, not a hard cap. Inside containers, use absolute watermarks leaving headroom below cgroup limits.
- **`flow` ≠ `blocked`**: transient broker throttling differs from resource alarms; `blocking` marks connections that haven't yet triggered a publish block. Alarms block publishers **cluster-wide** while consumer-only connections continue draining.
- **Never raise memory watermarks or slash disk limits just to silence alarms** before finding root causes. Curb producer ingress, add real capacity, let consumers drain, and bound retries.
- **Confirm timeouts and dropped sockets are `UNKNOWN`**, not guaranteed failures. Use a transactional outbox, stable `eventId`s, bounded retries, and a consumer inbox/idempotency store.
- RabbitMQ CLI/Management/Prometheus expose node alarms, connection states, channel unconfirmed counts, and exchange confirms/returns; the **application** must measure confirm p95/p99 and oldest outbox age.
- Close incidents only when the broker is healthy, confirms and routing succeed, outboxes drain, unique business events commit, and zero duplicate side effects occur.

## References

- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): publisher ACK/NACK mechanics, disk/quorum acceptance, confirm latency, and ordering.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): flow control, unroutable messages, publisher channel concurrency, and resource alarms.
- [RabbitMQ — Resource Alarms](https://www.rabbitmq.com/docs/alarms): memory/disk alarms, `blocked`/`blocking` connections, cluster-wide impact.
- [RabbitMQ — Free Disk Space Alarms](https://www.rabbitmq.com/docs/disk-alarms): 50 MB dev default, `disk_free_limit`, and runtime tuning.
- [RabbitMQ — Memory Threshold](https://www.rabbitmq.com/docs/memory): 0.6 default, absolute watermarks, container/cgroup guidance.
- [RabbitMQ — Production Checklist](https://www.rabbitmq.com/docs/production-checklist): disk free headroom, memory/disk sizing, operational safeguards.
- [RabbitMQ — Flow Control](https://www.rabbitmq.com/docs/flow-control): transient `flow` vs. persistent resource alarms.
- [RabbitMQ — Connections](https://www.rabbitmq.com/docs/connections): connection lifecycles, flow/backpressure, separate publisher/consumer connections.
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): publisher channel reuse/concurrency, flow, channel churn.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): queue, channel, connection, and node resource indicators.
- [RabbitMQ — Prometheus/Grafana](https://www.rabbitmq.com/docs/prometheus): `/metrics/detailed`, channel unconfirmed, exchange confirmed/returned metrics.
- [RabbitMQ — rabbitmqctl Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `list_connections`, `list_channels`, `set_vm_memory_high_watermark`/`set_disk_free_limit`.
- [RabbitMQ — rabbitmq-diagnostics Manual](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8): alarms, status, `memory_breakdown`.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): majority acceptance, queue leaders/replication.
- [RabbitMQ — Backups and Data Safety](https://www.rabbitmq.com/docs/backup): queue data, definitions, and restoration.
- [RabbitMQ — Tutorial #7 Java Publisher Confirms](https://www.rabbitmq.com/tutorials/tutorial-seven-java): sync-per-message, batched, and async confirm patterns.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): Java confirms/returns, blocked listeners, connection recovery.
- [Spring AMQP — RabbitTemplate Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `CorrelationData` futures, mandatory returns, callbacks.
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer Timers, Prometheus, and application-level SLIs.
