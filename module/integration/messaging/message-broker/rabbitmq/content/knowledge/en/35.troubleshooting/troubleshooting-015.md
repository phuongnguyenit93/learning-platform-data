# Evidence-Driven Incident Handling and Avoiding Arbitrary Data Purges

> **Chapter:** Troubleshooting  
> **Context:** Asynchronous RabbitMQ messaging systems using exchanges, queues, bindings, and Java or Spring AMQP consumers; with publisher confirms, consumer acknowledgements, retry/DLQ, quorum queues, resource limits, and multi-node clusters.  
> **Operational goal:** Diagnose based on evidence, reduce blast radius, and protect data/recoverability. A queue depth chart dropping to 0 does **not** mean an incident is resolved.
>
> Illustrative commands target authorized environments; always verify RabbitMQ version, virtual host, and intent before executing. Sections involving deletion/reset are marked dangerous and included solely to explain **safety gates**, never as default workflows. Never run destructive drills in production.

## 1. Scenario: Queue Spikes and a Proposal to "Purge It Clean"

On a peak day, `orders.created.q` sees its pending message count climb rapidly. Grafana triggers a `messages_ready` threshold alert. An operator suggests:

```text
"The queue is near a million messages. Just purge it and redeploy the consumer;
once the graph hits zero we're fine."
```

Yet those messages may be **orders already acknowledged as accepted** via publisher confirms, sitting unprocessed because of a slow database. Purging can erase them from the queue without sending them to the DLQ, without business owner consent, and without any copy to replay. When customers ask why their orders vanished, the dashboard has erased the remaining evidence.

A different team investigates systematically:

1. Record **incident start time, impact scope, current evidence, and owner**.
2. Inspect broker/cluster health, queue type, ready/unacked, consumer counts, ACK rates, DLQ, and publisher confirms.
3. Discover consumers are failing database authentication after a secret rotation; the broker itself is healthy.
4. Fix the secret following change control, recover consumers, preserve `eventId`s, and drain the backlog under control.
5. Reconcile producer outbox, queue/DLQ, and business commits; close the incident only when zero unexplained `eventId`s remain.

**Divergent outcomes:** purging hides the symptom while risking data loss; evidence-driven response resolves the root cause and preserves auditability.

### Core Questions

- Are messages **awaiting delivery**, **in processing**, **dead-lettered**, **retrying**, or **actually committed by business logic**?
- What data sits in the queue? Critical business records, reconstructible events, or droppable telemetry?
- Can we throttle producers, harden consumers, or isolate faulty traffic rather than deleting messages?
- If deletion is mandated by policy or emergency, **who approves it**, what ledger proves its scope, and what is the recovery/reconciliation plan?

## 2. Learning Objectives

After this lesson, learners can:

1. Apply the incident response lifecycle: **detect → triage → protect → gather evidence → hypothesize → test → recover → reconcile → postmortem**.
2. Separate RabbitMQ symptoms from root causes in producers, consumers, DBs, networking, TLS, or topology configuration.
3. Read `messages_ready`, `messages_unacknowledged`, consumers, publish/deliver/ack/redeliver rates, quorum health, resource alarms, and DLQs.
4. Collect **read-only** CLI/metrics/log evidence with timestamps while avoiding secret or sensitive payload leaks.
5. State precisely what queue purging does, does not do, and why purge cannot act as a rollback.
6. Compare safer alternatives: backpressure, fixing consumers, bounded scaling, fixing routing/retries, quarantine for poison messages, and idempotent replay.
7. Establish **safety gates** for purge/delete/TTL/overflow/force recovery, covering ownership, approvals, event ledgers, RPO/RTO, DR, and monitoring.
8. Build runbooks for disk alarms, backlogs, retry storms, DLQs, publisher confirm timeouts, lost quorum, and suspected duplicate/lost messages.
9. Write Java/Spring AMQP producers and consumers honoring at-least-once delivery, publisher confirms, ACK-after-commit, and stable event IDs.
10. Prove incident resolution via **business-outcome reconciliation**, never via a queue-depth graph alone.

## 3. Incident Handling Principles: Preserve Options Before Mutating

During an incident, good actions are **reversible** and **preserve evidence**.

| Level | Examples | When Appropriate? |
| --- | --- | --- |
| **Observation / read-only** | Metrics, logs, status, queue arguments, cluster/quorum status | Immediately from the start with proper access |
| **Controlled impact reduction** | Rate-limit producers, pause test flows, restore consumer credentials | Once scope and owners are identified |
| **Risky runtime changes** | Scale consumers, tune prefetch, adjust TTL/overflow policies, shift routing | After hypothesis/testing and data-impact evaluation |
| **Cluster-critical interventions** | Restart quorum-critical node, force recovery, reset node, forget member | Only per version runbook/explicit approval with specialists |
| **Data-destructive actions** | Purge queue, delete queue/vhost, drop DLQ, delete PVC, delete outbox rows | **Never by default**; strictly behind strict safety gates |

**Prioritize preserving messages over turning dashboards green.** In order/payment systems, a backed-up queue is a symptom to fix, while unprocessed messages remain business obligations.

### Practical Priority Order

1. Protect human safety, system stability, and regulatory compliance.
2. Stop or contain **ongoing damage** via small, monitored interventions.
3. Preserve data, metadata, evidence, and recovery paths.
4. Isolate the fault domain and pursue root cause with falsifiable hypotheses.
5. Restore processing progressively while measuring impact, duplicates, and data loss.
6. Reconcile SLO/RPO/RTO and close the incident with documented evidence.

Even **pausing producers** is an impactful change: it can cause upstream HTTP APIs to reject orders or time out; weigh backpressure, queueing, and outbox buffering per business requirements rather than reflexively "stopping all producers."

## 4. Separating Three Planes: Broker, Application, and Business

```mermaid
flowchart TD
    P[Producer / transactional outbox] -->|basic.publish| EX[Exchange / routing]
    EX --> Q[(RabbitMQ queue)]
    Q --> C[Consumer / retry controller]
    C --> DB[(Business database)]
    C -->|basic.ack after commit| Q
    P -.->|Publisher confirm / return| EX
    Q -.->|dead-letter when configured| DLQ[(DLQ / quarantine)]
    OBS[Observability] -.-> P
    OBS -.-> Q
    OBS -.-> C
    OBS -.-> DB
```

- **Broker plane:** RabbitMQ nodes, queues, replication, listeners, resource alarms, flow control.
- **Application plane:** producer connections, confirms/returns, consumer ACKs, retry/backoff, connection recovery.
- **Business plane:** was the order persisted? Was a transfer duplicated? Which events remain uncommitted? Are retention rules satisfied?

One plane can appear green while another is red:

```text
RabbitMQ AMQP port: reachable
Cluster status: 3 nodes connected
Quorum queue: 3/3 replicas online
Queue ready: 125,000
Consumer count: 8
Consumer ACK rate: 0
Database credentials: expired

=> Broker healthy, business pipeline unhealthy.
=> Purging the queue would destroy evidence of pending work.
```

### Verification Questions

- For which event IDs did the producer receive confirms?
- Are exchange bindings/routing correct? Any mandatory returns?
- How many deliveries did consumers **ACK**? What is the **`unacked`** state?
- Which event IDs did consumers **COMMIT to the DB**?
- How many events moved to DLQ/retry? Can they be replayed safely?
- Does the broker/cluster show resource alarms or quorum loss?
- Are end-to-end processing SLOs satisfied or breached?

## 5. Classifying Incident Severity by Business Impact, Not Queue Depth

| Illustrative Severity | Indicators | Priority |
| --- | --- | --- |
| **SEV-1** | Suspected loss of confirmed messages, duplicate payments, lost quorum on critical flows, full disk threatening data | Incident commander, freeze destructive actions, protect data and audit trails |
| **SEV-2** | Backlog age breaches SLO, widespread consumer failures, prolonged resource alarms, critical DLQ surging | Verify pipeline, restore throughput progressively |
| **SEV-3** | Non-critical internal queue lagging with active recovery and within SLO | Triage, mitigate impact, resolve within SLA window |
| **Maintenance** | Temporary test queue containing zero real data; ownership and retention verified | Execute via change process; still capture evidence |

**Severity cannot be deduced from "one million messages" alone**: 1 million telemetry events may matter far less than 10 payment events. Establish owner, data classification, business impact, and SLOs.

### Impact Scope

Identify:

- Single queue or entire vhost?
- Single node or entire cluster? One availability zone or multiple?
- One consumer group or all clients?
- Which events are affected and since what timestamp?
- How much lag is tolerable? Does per-aggregate ordering matter?
- Are there confirmed event IDs not yet committed?
- Is there customer impact or regulatory/legal exposure?

## 6. Who Is Authorized to Decide on Destructive Operations?

| Role | Typical Authority & Responsibilities |
| --- | --- |
| **Incident commander (IC)** | Coordinates response, logs decisions, manages communications, enforces stop/go gates |
| **RabbitMQ/SRE owner** | Assesses broker, quorum, storage, topology, and command validity |
| **Application owner** | Evaluates confirms, consumer ACK, retries, idempotency, and release impact |
| **Data/business owner** | Confirms data classification, RPO, business impact of loss, and approves deletions |
| **Database owner** | Inspects business commit ledger, transactions, outbox, and replayability |
| **Security/compliance** | Handles incidents involving sensitive data, retention, access control, and audits |
| **On-call executor** | Executes exact approved commands on the verified cluster/vhost/queue and logs evidence |

Having CLI access **does not grant authority to accept data loss**. Separate "can execute technically" from "is authorized to decide."

### Four-Eyes Principle

For production purge/delete/reset, organizations should require at least:

1. Requester provides evidence and rationale.
2. Data owner approves scope and potential data loss.
3. SRE/Platform approves technical/quorum safety.
4. Executor re-verifies the target immediately prior to execution.
5. IC records timestamp, decision, rollback/compensation plan, and follow-up.

Specific sign-off tiers follow organizational policy, but **never allow a cron script to auto-purge critical queues based on depth thresholds**.

## 7. Incident Timeline: Every Event Must Be Auditable

```text
2026-11-28 10:02:00+07  Alert: oldest pending event age > 5m
2026-11-28 10:03:14+07  IC acknowledged; SEV-2, affected vhost orders
2026-11-28 10:04:05+07  Snapshot: queue ready/unacked, consumers, alarms
2026-11-28 10:05:31+07  Correlated DB error starts at 10:00:40
2026-11-28 10:07:10+07  Hypothesis: consumer cannot authenticate DB
2026-11-28 10:10:00+07  Dry-run: repaired credential on one canary
2026-11-28 10:12:20+07  Consumer ACK rate + DB commits resume
2026-11-28 10:18:00+07  Controlled scale; backlog age falling
2026-11-28 10:39:00+07  Outbox/committed event reconciliation PASS
2026-11-28 10:42:00+07  IC closed mitigation; postmortem scheduled
```

This is strictly an **illustrative timeline**. In real incidents, derive timestamps from monitoring logs and deployments while accounting for timezones, NTP synchronization, clock skew, and scrape delays.

### What an Evidence Entry Should Capture

```yaml
incident: "INC-EXAMPLE-20261128"
collected_at_utc: "2026-11-28T03:04:05Z"
collected_by: "oncall-platform"
environment: "prod"
cluster: "orders-rmq"
vhost: "orders"
queue: "orders.created.q"
source: "rabbitmqctl-list_queues-and-prometheus"
observation:
  messages_ready: 125000
  messages_unacknowledged: 0
  consumer_count: 8
  ack_rate_per_second: 0
  broker_alarms: []
hypothesis: "consumer downstream DB authentication error"
confidence: "under-investigation"
proposed_action: "repair consumer credentials on canary; NO PURGE"
approval_ticket: "INC-EXAMPLE"
secret_values_included: false
```

Record **observed values and timestamps**, not screenshots alone. A snapshot never proves root cause by itself; it lets you test or falsify hypotheses.

## 8. Gated Incident Response Workflow

```mermaid
flowchart TD
    A[Alert / user report] --> B[Identify impact, owners, SLO]
    B --> C[Preserve evidence and data]
    C --> D[Read-only broker/app/DB triage]
    D --> E{Hypothesis supported?}
    E -->|No| D
    E -->|Yes| F[Choose reversible mitigation]
    F --> G[Test canary / narrow blast radius]
    G --> H{Technical and business checks pass?}
    H -->|No| I[Stop, rollback reversible change]
    I --> D
    H -->|Yes| J[Progressive recovery + monitoring]
    J --> K[Reconcile IDs, duplicates, DLQ, outcomes]
    K --> L{RPO/RTO/SLO and audit PASS?}
    L -->|No| D
    L -->|Yes| M[Close incident, postmortem]
    F -.-> X{Requires destructive purge/delete?}
    X -->|Yes| Y[Independent data-safety approval gate]
    Y --> J
```

Even non-destructive actions carry risk: adding consumers can overload the DB; throttling publish rates can cause upstream HTTP errors. **Constraining blast radius** and **measuring after each change** matter far more than running lots of commands.

### Four Critical Gates

- **Gate 1 — Evidence:** do not touch data before recording queue type, ready/unacked, consumer state, and business impact.
- **Gate 2 — Hypothesis:** every intervention must state which causal mechanism it addresses.
- **Gate 3 — Data safety:** any deletion or replication-altering operation requires independent review.
- **Gate 4 — Recovery proof:** queue depth returning to 0 is insufficient; require producer/consumer/business reconciliation.

## 9. Gathering Evidence Safely: Read-Only First

Initial RabbitMQ CLI diagnostic set:

```bash
# Run on an authorized node/management host with matching Erlang cookie.
# Never pass credentials via argv; vhost/queue names are illustrative.
rabbitmq-diagnostics -q status
rabbitmq-diagnostics -q alarms
rabbitmq-diagnostics -q listeners
rabbitmqctl cluster_status

# Scope to one vhost and relevant counters.
rabbitmqctl list_queues -p orders \
  name type durable messages_ready messages_unacknowledged consumers

rabbitmqctl list_exchanges -p orders name type durable
rabbitmqctl list_bindings -p orders \
  source_name destination_name destination_kind routing_key
rabbitmqctl list_policies -p orders

# For an identified quorum queue:
rabbitmq-queues quorum_status -p orders orders.created.q
```

Some field names and syntax vary by RabbitMQ version and queue type; check `--help`. Avoid polling every object continuously on very large clusters because Management API/per-object queries impose overhead.

### Why Record the Queue Type Too?

A durable classic queue is **not automatically replicated**. Quorum queues have leaders/members/majority; streams use different log/offset/retention mechanics. Two queues showing `messages_ready=100000` can require completely different recovery and data-safety plans.

### Read Commands That Still Require Care

`rabbitmqctl list_connections`, `list_channels`, or Management API queries can output sensitive metadata (client IPs, usernames, internal topology). Store only the minimum needed per policy. Never use the Management `get messages` endpoint in production just to "peek at a few messages" unless you understand its ACK/requeue options and side effects.

## 10. Evidence Must Come from Multiple Independent Sources

| Source | What It Proves | Limitations |
| --- | --- | --- |
| RabbitMQ node diagnostics | Alarms, listeners, runtime, node membership | Does not prove DB COMMIT |
| Queue metrics | Ready/unacked, consumers, publish/deliver/ack rates | Cannot distinguish business completion from bad ACKs |
| Quorum/stream diagnostics | Leader/member/offset status | Does not replace the business event ledger |
| Producer confirms/outbox | Which events confirmed, retried, or in-doubt | Confirm does not equal consumer success |
| Consumer logs/metrics | Exceptions, processing latency, ACK/retries | Logs can drop due to crashes or sampling |
| Database ledger | Which business event IDs committed | Must be compared against producer events and DLQ |
| DLQ/quarantine records | Messages diverted from the main flow | Does not by itself prove processed or lost |
| Infrastructure | CPU/RAM/disk IOPS, network, PVC/OS events | Healthy resources do not guarantee valid routing |
| Change/audit timeline | Config, deployments, secret rotations | Time correlation alone is not causation |

**Every major conclusion needs corroboration from two sides**: e.g., "consumers fail to ACK due to DB failure" requires RabbitMQ ACK rate near 0 **plus** matching consumer DB failure logs/traces; "recovered" requires ACK rate restoration **plus** DB ledger reconciliation.

## 11. Collect Time-Series Metrics Rather Than a Single Snapshot

Instantaneous values mislead:

- `ready=0` because consumers are **holding large numbers of unacked deliveries**, not because work finished.
- `ready=0` because the queue was just purged, not because publishing stopped.
- `consumers=10` yet every consumer is blocked on the DB; ACK rate stays near 0.
- `publish/s=1000` while the exchange fans out to three queues; downstream workload multiplies.
- `redeliver/s` is high due to a crash/requeue tight loop, not useful throughput.
- `unacked=0` because consumers use `autoAck`, silently losing messages on business errors.
- DLQ shows 0 simply because no DLX is configured or the DLQ does not exist.
- Free disk rising after an operation does not prove messages were safely stored elsewhere.

### Observation Window

Capture at least:

1. Baseline prior to the alert.
2. Timestamp of the latest change/deployment.
3. Backlog growth/drain trend over a sufficiently wide window.
4. Producer valid confirms vs. returned/nacked/in-doubt outcomes.
5. Consumer deliveries, ACKs, redeliveries, and DB commits.
6. Queue/DLQ routing, TTL, overflow, and delete events.
7. Per-node disk/network/memory resource alarms.
8. Impact on p95/p99 processing latency and oldest uncommitted event age.

**Never put event IDs into metric labels**: this causes cardinality explosion. Keep event IDs in ledgers, databases, and traces stored appropriately.

## 12. Interpreting RabbitMQ Message States Accurately

| State | Actual Meaning | Common Trap |
| --- | --- | --- |
| **Ready** | Message sitting in queue ready for delivery | Does not mean it has never been delivered before |
| **Unacknowledged** | Broker delivered and awaits consumer ACK/NACK | May redeliver if channel/connection closes |
| **Delivered/Redelivered counters** | Delivery attempts and redelivery-flagged attempts | Not a count of **unique business events** |
| **Acknowledged** | Consumer sent ACK for a delivery to the broker | ACK can happen before DB COMMIT if code is buggy |
| **Dead-lettered** | Message routed via DLX/policy on qualifying condition | Delivery destination is not guaranteed if topology/policy is broken |
| **Expired** | TTL elapsed and queue processed expiration | Cannot assume message reached a DLQ unless configured |
| **Dropped/rejected by limits** | Queue length/overflow/routing dropped the message | Broker limits must be explicitly monitored |
| **Publisher confirmed** | Broker sent confirm for that publish attempt | Does not mean a consumer COMMITTED it |
| **Returned** | Mandatory publish had no valid route (under matching conditions) | A confirm ACK can still arrive alongside it |
| **In-doubt publish** | Client lost track of outcome after timeout/disconnect | Retries must reuse a **stable logical event ID** |

**At-least-once delivery permits duplicates.** If a consumer commits to the DB and crashes before ACK, the broker can redeliver. Never rely solely on the `redelivered` flag for deduplication; enforce event IDs and unique constraints / idempotency ledgers.

## 13. Why `messages_ready` and `messages_unacknowledged` Must Be Read Together

Suppose a queue reports:

```text
messages_ready          = 0
messages_unacknowledged = 800
consumers               = 20
consumer prefetch       = 40
consumer ACK rate       = 0
```

Queue depth reads "ready=0," yet **800 deliveries remain held unacknowledged**; consumers may be hung, waiting on the DB, or slow to ACK. Running purge normally **does not delete unacked deliveries**; once consumers disconnect, they return to `ready` for redelivery.

Conversely:

```text
messages_ready          = 200000
messages_unacknowledged = 0
consumers               = 0
```

This usually indicates missing subscribers/listeners or intentional accumulation; diagnose why consumers are absent instead of dismissing 200,000 messages as "junk."

### Useful Throughput Approximation

```text
publish_in_rate   = 800 messages/s
consumer_ack_rate = 500 messages/s

net_growth ≈ +300 messages/s (simple single-queue approximation)
after 10 minutes ≈ 180,000 additional queued messages
```

This formula is only an **approximation** when counters match the same queue/vhost without TTL, drops, DLX, or multi-destination fanout. If TTL or overflow is discarding messages, slow growth or shrinking depth **proves zero successful processing**.

## 14. Evidence Requires a Minimal "Chain of Custody"

When suspecting message loss or authorizing destructive actions:

- Record timestamp and who captured the evidence.
- Record source, cluster ID/vhost/queue, version, and environment.
- Preserve policy-**redacted** raw outputs (and checksums if required for forensic/compliance audits).
- Capture snapshots both before and after actions; never edit raw images/logs without annotation.
- Separate **facts** (counters, logs, event IDs) from **hypotheses** (DB timeout driving backlog).
- Link change tickets, approvals, exact commands, and target identifiers.
- Enforce evidence retention and access controls matching data classification.
- Avoid retaining unnecessary PII in payloads; restrict viewers.
- Standardize on UTC/timezones and note clock offsets.

### Sample Fact → Hypothesis → Test Table

| Fact | Hypothesis | Cheap / Safe Verification Test | Conclusion |
| --- | --- | --- | --- |
| `ready` climbing, `ACK/s=0` | Consumer fault | App error logs + registration + DB health | Need app evidence |
| Disk alarm & broker blocks publishes | Low disk headroom | Free disk, growth trend, queue retention | Do not purge |
| Quorum 1/3 online | Lost majority | Per-queue members + node/network state | Do not restart surviving nodes |
| Return rate spikes | Missing binding | Diff definitions/bindings; test isolated exchange | Fix topology under review |
| DLQ surging rapidly | Poison message/retry storm | Sample metadata via approved flow; exception types | Isolate fault class |
| Confirm timeout while queue processes | Network/ack ambiguity | Correlate stable event IDs, outbox/ledger | Outcome IN_DOUBT |

Update hypotheses as new evidence emerges. Never lock onto a conclusion upfront and cherry-pick logs to defend it.

## 15. Resource Alarms: Do Not Purge Merely Because Producers Are Blocked

RabbitMQ raises resource alarms when memory or free disk crosses safety thresholds. Affected producer connections may be blocked or throttled via flow control. During an alarm:

- Publisher timeouts/in-doubt outcomes **do not mean the broker lost messages**.
- Queue depths may still shift as active consumers drain messages.
- Disk utilization does not always drop immediately upon ACK because storage backends and compaction reclaim space asynchronously.
- When one cluster node runs out of resources, impact can propagate across publishers/flows on other nodes.
- Lowering `disk_free_limit` just to silence the alarm reduces safety margins without adding physical disk space.

### Inspection Sequence

```bash
rabbitmq-diagnostics -q alarms
rabbitmq-diagnostics -q status
rabbitmqctl cluster_status
rabbitmqctl list_queues -p orders \
  name type messages_ready messages_unacknowledged consumers
```

Correlate free disk, IOPS/latency, node memory, ingress/ACK rates, queue byte sizes (if available), and backlog growth rate.

### Preferred Remediations

1. Check for producer bursts or consumer downtime.
2. Recover consumers/downstream systems if that is the cause.
3. Throttle or pause **scoped** controllable producers.
4. Expand disk capacity via supported storage procedures without overwriting the data directory.
5. Apply **pre-approved** retention/TTL/overflow policies strictly for droppable data streams.
6. Check DLQ/retry queues and replicas so rescuing one queue does not break another.
7. Monitor broker unblocking, confirms, and end-to-end SLO recovery.

**Never** manually delete `/var/lib/rabbitmq`, Docker volumes, or PVCs to free disk space. Quorum/stream stores and cluster identity can be irreversibly corrupted.

## 16. Backlog Sizing: Calculate in Bytes and Recovery Time

A queue holding 200,000 tiny few-byte messages differs vastly from one holding 200,000 multi-MiB payloads.

Rough back-of-the-envelope calculation:

```text
publish_rate            = 500 messages / second
average_body            = 2 KiB / message
consumer_down           = 1 hour
new_queued_messages     = 500 × 3,600 = 1,800,000
logical_payload         = 1,800,000 × 2 KiB
                        = 3,686,400,000 bytes
                        ≈ 3.43 GiB

If consumer returns at:
  publish rate = 500 msg/s
  ACK rate     = 800 msg/s
  net drain    ≈ 300 msg/s
  pure backlog drain time ≈ 1,800,000 / 300
                         = 6,000 seconds ≈ 100 minutes
```

**Simplified estimate:** omits headers, per-message storage overhead, replication, fsync, DLQ/retry amplification, redeliveries, consumer DB capacity, queue-type behavior, and storage compaction. A 3-member quorum queue incurs replicated log and network overhead; never treat 3.43 GiB as sufficient cluster-wide disk capacity.

### Right Sizing Questions

- Ingress bytes/sec and stored bytes per destination?
- Which replication/durable queue types are used?
- How long can the DB/downstream stay unavailable?
- Do multiple queues duplicate each logical event?
- Could TTL or delivery limits expire/dead-letter queued messages?
- Once consumers recover, does **sustained ACK rate** exceed publish rate?
- Does sufficient headroom remain if one node or AZ goes offline?
- How long must backlogs be retained per policy?

**Never decide to purge from message count alone**; weigh business value, reconstructibility, age, byte budget, and SLOs.

## 17. Separating Network Faults from Business Faults

RabbitMQ can accept TCP connections while:

- Producer called `basicPublish` and lost the connection before confirm arrived.
- Quorum queue lacks majority to commit as desired.
- Consumer disconnected and unacked messages were requeued.
- AMQPS certificate rotation prevents some clients from reconnecting.
- Messages enter an exchange with mismatched bindings and trigger mandatory returns.
- Broker disk alarm engages flow control, timing out producers.

```mermaid
flowchart TD
    A[Publisher reports failure] --> B{DNS/TCP/TLS/AMQP login?}
    B -->|Fail| NET[Network/auth runbook; preserve outbox]
    B -->|Pass| C{Publish confirm received?}
    C -->|NACK| N[Review cause; keep event pending]
    C -->|Timeout/disconnect| U[IN_DOUBT; reconcile by stable ID]
    C -->|ACK| D{Mandatory return?}
    D -->|Yes| R[Unroutable; review bindings]
    D -->|No| E[Broker accepted; check consumer/business ledger]
```

**Never alter queues/DLQs before classifying the outcome.** After a confirm timeout, retrying with the same logical event ID can create duplicates; consumers must be idempotent.

## 18. Publisher Confirms and Mandatory Returns Are Evidence, Not Magic Exactly-Once

### Distinguishing Outcomes

| Outcome | Meaning | Action |
| --- | --- | --- |
| Confirm **ACK** + no return | Broker accepted publish attempt per semantics; likely routed | Retain link to event ID; do not assume business commit |
| Confirm **NACK** | Broker did not positively confirm the attempt | Keep outbox pending; bounded retry |
| **Returned** with mandatory | Unroutable to any valid queue per routing rules | Fix topology; never mark as successfully published |
| **Timeout/connection loss** before confirm | Uncertain whether broker accepted the message | **`IN_DOUBT`**, reconcile and retry using same event ID |
| Consumer ACK | Delivery acknowledged back to broker | Still verify business commit when processing has side effects |

### Note on Multiple Destination Queues

Routing one publish to multiple queues replicates a logical event into multiple copies. A single producer ACK does not prove every consumer group processed it. Maintain separate ledgers per processing contract where required.

### What Not to Do

- Generate a brand-new event ID just because confirm timed out.
- Delete an outbox entry the moment `basicPublish` returns before confirm arrives.
- Look solely at message counts to claim "zero lost events."
- Mark an order "success" before the consumer commits.
- Purge a queue to "clear duplicates" instead of fixing idempotency.

## 19. Consumer ACK: Check Ordering Before Claiming "Processed"

With **manual ACK** or Spring `AcknowledgeMode.AUTO` on synchronous listeners, deliveries are normally ACKed after successful processing. Yet business integrity still breaks if code ACKs before transaction commit or hands off to an async worker and returns early.

```mermaid
sequenceDiagram
    participant R as RabbitMQ
    participant C as Consumer
    participant DB as Business DB / inbox
    R->>C: Deliver eventId=evt-104
    C->>DB: BEGIN; apply if new; COMMIT
    DB-->>C: Commit success
    C-->>R: basic.ack
    Note over C,R: Crash after DB commit but before ACK?
    R-->>C: Redelivery later
    C->>DB: Duplicate eventId detected
    DB-->>C: Already committed
    C-->>R: basic.ack
```

**At-least-once delivery** protects against message loss if a consumer fails before ACK, meaning duplicate deliveries are normal. Consumers must handle stable `eventId`s, DB unique constraints, and idempotency keys on external side effects.

### Spring ACK Modes

| Mode | When Does the Broker Consider Delivery ACKed? | Risk |
| --- | --- | --- |
| AMQP `autoAck=true` / Spring `AcknowledgeMode.NONE` | Immediately upon delivery, without waiting for handler completion | Crash post-delivery can lose work |
| Spring `AcknowledgeMode.AUTO` | Container ACKs once synchronous listener completes cleanly | Requires properly configured retry/error handlers |
| Spring `AcknowledgeMode.MANUAL` | Application calls `basicAck`/`basicNack` explicitly | Risk of double-ACK or early ACK if coded improperly |

If a developer executes asynchronous logic and the listener returns before the `CompletableFuture` finishes, premature ACK occurs **unless the framework is configured as async-aware**. Never solve this by purging the queue.

## 20. Retry Storms and Poison Messages: Separate Transient from Permanent Faults

When a message has a schema or business error, a naive consumer loops repeatedly:

```text
Delivery -> exception -> basicNack(requeue=true)
         -> Delivery -> exception -> requeue=true
         -> ...
```

Consequences:

- CPU and log I/O spike even while **business throughput stays near 0**.
- Queue `ready` can stay deceptively low as messages churn continuously.
- `redeliver` rate surges while ACK rate drops.
- Backlog age climbs, stalling the consumer group.
- Applications may crash-loop reconnects, triggering a restart storm.
- Quorum queues enforce version/config-dependent delivery limits; once hit, messages dead-letter or drop depending on policy.

### Correct Strategy

1. Separate **transient** faults (DB outage, HTTP 503, network) from **permanent** faults (invalid schema, unsupported event type).
2. Enforce bounded retries with exponential backoff/delay; never spin a tight requeue loop.
3. Configure DLX/DLQ or quarantine destinations with clear owners and retention.
4. Alert on DLQ growth and oldest DLQ message age.
5. Replay only after fixing the root cause and verifying deduplication.
6. Test poison messages in staging with bounded retry counts.
7. Never crank retry limits to infinity merely because "the message is important."
8. Verify dead-letter transfer semantics for your queue type/policy/version rather than assuming every route is at-least-once.

### A Common Trap

`basicNack(requeue=false)` **does not automatically send messages to a DLQ**. Dead-lettering occurs only when qualifying topology/policies are configured; otherwise, RabbitMQ discards the message. Always verify DLX configuration, queue bindings, TTL, and delivery limits.

## 21. DLQs Are Evidence Vaults, Not Default Trash Bins

DLQs commonly hold:

- Schema/validation failure messages.
- Messages exhausting retry budgets or delivery limits.
- Messages expired from queues configured with a DLX.
- Messages dead-lettered by queue length/overflow under matching policy.
- Messages rejected/NACKed with `requeue=false` and a DLX route.

**A DLQ is still a regular queue**, requiring proper durability/replication, storage, permissions, monitoring, retention, purge controls, and an owner.

### Questions Before Replaying

| Question | Why It Matters |
| --- | --- |
| What are the message ID and schema version? | Deduplication and compatibility |
| What do `x-death` headers show? | Reveals hops/reasons, though never replaces business ledgers |
| Does the underlying bug still exist? | Premature replay causes another storm |
| What is the target exchange/queue for replay? | Prevents loops |
| Are consumers proven idempotent? | Prevents double-charging |
| Replay one message at a time or in batches? | Controls blast radius and throttling |
| Are sensitive payloads involved? | Governs payload access and retention |
| Who approves and monitors the replay? | Accountability |

**Never purge a DLQ just because dashboards show red.** If compliance retention mandates deletion, document exact scope and conditions; act per data classification, not SRE metric pressure.

## 22. Quorum Queues: When Majority Is Lost, Preserving Data Beats Forcing Online

Quorum queues rely on consensus-based replication. With **three replicas**, majority is **two**:

```text
3/3 members available -> normal operation
2/3 members available -> can still form majority, reduced redundancy
1/3 members available -> no majority for normal committed operations
```

A three-node RabbitMQ cluster does not guarantee every queue has three replicas; **check each queue's actual membership**.

### What Not to Do While Quorum Is Lost

- Restart a remaining node hosting critical replicas.
- Delete PVCs or data directories to force a "clean rejoin."
- Run `rabbitmqctl reset`/`forget_cluster_node` casually.
- Force leader recovery without reading version-specific safety caveats/runbooks.
- Purge/delete a queue simply because it stops returning confirms.
- Scale down the cluster during replica catch-up.
- Leave auto-remediation enabled if it can restart multiple nodes simultaneously.

### Priority Actions

1. Inspect cluster membership, network partitions, disk/PVC status, and node identities.
2. Check queue leaders, members, online replicas, and catch-up/recovery state.
3. Restore networking or failed nodes with their durable data intact.
4. Defer maintenance on remaining majority nodes.
5. Once majority returns, verify publisher confirms and consumer redelivery/ACKs.
6. Reconcile outbox/consumer ledgers since some publishes entered `IN_DOUBT`.

Safe inspection commands:

```bash
rabbitmqctl cluster_status
rabbitmq-diagnostics -q alarms
rabbitmq-queues quorum_status -p orders orders.created.q

# Use strictly for maintenance checks, NEVER as a liveness probe:
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

**Purging fixes neither network partitions nor lost majority.** Deleting data on surviving replicas makes recovery worse.

## 23. Classic Queues and Streams Have Different Incident Semantics

| Type | Key Considerations | Common Mistake |
| --- | --- | --- |
| Durable classic queue | Durable on its host queue/node storage, not automatically multi-node replicated | Assuming a 3-node cluster = 3 copies of a classic queue |
| Quorum queue | Leader, replicas, majority, replicated log | Restarting a quorum-critical node |
| Stream | Append-only log, retention, consumer offsets at read positions | Running `purge_queue` as if a stream were a standard AMQP queue |
| Temporary/auto-delete queue | Lifecycle may bind to connection/consumer | Mistaking expected ephemeral queue removal for data loss requiring force recovery |
| Dead-letter queue | Destination queue with its own policies/storage | Treating DLQ as an unmonitored dumping ground |

For Streams, inspect **offsets, retention, stream leader/replication**, and stream-specific tooling. Never apply a classic/quorum queue purge runbook blindly to Streams.

## 24. Safer Alternatives to Purging

| Symptom | Reversible Action | Post-Action Check |
| --- | --- | --- |
| Consumer DB fault | Fix secret/DB connectivity; canary consumer | ACK rate + business commits |
| Insufficient consumer capacity | Scale moderately; benchmark prefetch/DB pool | Throughput > ingress; p99/DB headroom |
| Producer burst growing disk | Rate-limit/bounded publish; upstream buffering/outbox | Disk growth trend and timeouts |
| Poison-message loop | Bounded retry; monitored quarantine/DLQ | Redelivery drops; DLQ owner tracks |
| Wrong binding | Fix topology under change review | Mandatory returns, queue destinations |
| Disk alarm | Recover consumers, add disk capacity, throttle ingress | Alarm clears + SLO/ledger |
| Quorum lacks majority | Restore node/network/disk without restarting more nodes | Online replicas + confirms |
| Bad credential rotation | Canary rollout/revert credential per IAM process | Auth failures fall, consumer registration |
| Bad schema migration | Dual-read/compatibility fix, deduped replay | Event IDs reconciled |
| Single tenant sending bad events | Isolate tenant flow/routing within scope | Healthy tenants keep flowing |
| Retry/DLQ swelling | Fix permanent fault; manage replay/retention | DLQ age + audit |

**No option is completely zero-risk.** For instance, adding consumers hurts when DB pools are full; tightening TTL can drop valid queued messages. Every action still needs measurement and a rollback path.

## 25. What Does Purging a Queue Actually Do?

On a standard RabbitMQ queue, **purge queue** deletes messages currently **ready in the queue** at execution time. It is a **data mutation**, not a "consumer restart" or "cache clear."

Distinguish clearly:

- **Ready:** messages queued awaiting delivery → deleted by purge.
- **Unacked:** deliveries already sent to consumers awaiting ACK → purge normally **does not delete** them; upon consumer disconnect they can return to `ready`.
- **In-flight:** messages currently being published/confirmed or processed → state changes concurrently, creating race conditions.
- **DLQ/retry queues:** **separate queues** → purging the main queue does not purge the DLQ and vice versa.
- **Publisher outbox:** resides in an external DB/app → purging RabbitMQ does not erase it.
- **Business database:** committed in the app DB → purging does not roll back business transactions.

While producers and consumers stay active, queue counters before running purge **do not represent a frozen message set**; you cannot guarantee deleting an exact batch using only a queue name and a point-in-time count.

### Dangerous Command to Recognize — **Never Run as Default Troubleshooting**

```bash
# DANGER - DESTRUCTIVE DATA OPERATION.
# Use strictly in exercises on a dedicated lab queue or after
# approval, data classification, scope validation, and recovery plan PASS.
rabbitmqctl purge_queue -p lab diagnostics.disposable.q
```

RabbitMQ Management UI/API also exposes a purge button. **Control-plane RBAC and audit logging** must prevent accidental clicks in production. Never copy a lab command, swap `-p` to production, and bypass data classification, SLOs, and owner approvals.

## 26. What Purging Does Not Do (Common Myths)

| False Belief | Reality to Know |
| --- | --- |
| "Purge just clears cache; restart brings messages back" | Messages are deleted from the queue and do not return on restart |
| "Purge deletes only bad messages" | Purge wipes ready messages **indiscriminately (good and bad)** |
| "Purge clears unacked too so the queue is spotless" | Unacked messages are typically untouched and can requeue on disconnect |
| "Purge moves messages to the DLQ" | Purge is **not** DLX/reject; never expect DLQ copies |
| "Purge fixes publisher confirm timeouts" | Timeouts are `IN_DOUBT`; purge can delete messages the broker accepted |
| "Purge fixes lost quorum" | Fixes neither network, replicas, nor majority |
| "Purge fixes a broken DB root cause" | DB stays broken and the backlog immediately rebuilds |
| "Queue depth 0 post-purge = all processed" | Uncommitted business work may have been destroyed |
| "Definitions export lets us restore messages" | Definitions export metadata/topology only, **not message payloads** |
| "Three quorum replicas let us undo a purge" | Replication replicates queue deletions too—it is not a recycle bin |
| "Purge atomically deletes an exact 100,000 IDs" | Concurrent publishes/deliveries mean snapshot counts ≠ fixed ID sets |
| "Purging all queues in a vhost is like one queue" | Blast radius multiplies drastically; requires strict scope review |

### When **Might** Purge Be a Legitimate Request?

For example, a **dedicated test queue** holding fully reconstructible synthetic data whose owner approved discarding, or a compliance/security deletion order following formal review. Even then, follow a **controlled execution plan**, never as a shortcut for a throughput incident.

## 27. Safety Gates Before Data-Destructive Operations

Production purge/delete/expire-all operations may be considered only when every **evidence-backed** gate below passes:

| Gate | Mandatory Question | Required State |
| --- | --- | --- |
| **G1 — Identity** | Exact cluster, environment, vhost, queue name, and queue type? | Capture runtime identity and double-check |
| **G2 — Ownership** | Who owns the data and holds authority to accept data loss? | Data owner / IC approval |
| **G3 — Classification** | Does the queue hold payments, orders, PII, audit, telemetry, or test data? | Classified with explicit retention/compliance rules |
| **G4 — Scope** | Can a targeted **ID/subset** be handled instead of wiping all ready messages? | Minimal blast radius verified |
| **G5 — Alternatives** | Can we fix consumers, rate-limit, or quarantine instead? | Attempted or explicitly ruled out with reasons |
| **G6 — In-flight** | Are producers/consumers still publishing or consuming? | Concurrency controls defined |
| **G7 — Counts** | Current ready/unacked, retry/DLQ, age, and replicated members? | Timestamped snapshot |
| **G8 — Ledger** | Which IDs are confirmed, committed, or in-doubt? | Reconciled against authoritative source |
| **G9 — Restore** | Can data be recreated? From which source, tools, and in what timeframe? | Tested restore/replay plan |
| **G10 — RPO/RTO** | Are maximum loss and downtime within approved limits? | Business sign-off |
| **G11 — Access** | Who executes, how is identity verified, and how is audit logged? | Four-eyes and change ticket |
| **G12 — Aftercare** | Who monitors, closes the incident, and compensates missing IDs? | Clear monitoring/rollback/compensation |

If any critical gate is **UNVERIFIED**, the default is **NO-GO**, absent an authorized formal emergency exception with documented leadership sign-off and rationale.

### Note on "Queue Empty"

`messages_ready=0` and `messages_unacknowledged=0` are helpful checks when decommissioning, yet **insufficient to prove business completion**. Messages may have expired via TTL, dropped, misrouted, or been confirmed by the producer without consumer commit, or be sitting in retry/DLQ. Always verify ledgers and routes.

## 28. Auditable Purge Decision Template

```yaml
operation_request:
  action: "PURGE_QUEUE"
  environment: "STAGING_ONLY_EXAMPLE"
  cluster: "rmq-lab"
  vhost: "qa"
  queue: "disposable.loadtest.q"
  ticket: "CHG-EXAMPLE"
  business_owner: "qa-owner"
  operator: "platform-oncall"
  reviewer: "second-operator"
  requested_at_utc: "2026-11-28T04:10:00Z"
  classification: "synthetic-test-only"
  reason: "End of isolated load test; all events intentionally disposable"
  readback:
    queue_type: "classic"
    messages_ready: 10000
    messages_unacknowledged: 0
    consumers: 0
    publishers_stopped: true
    routing_disabled_for_test: true
  checks:
    restore_required: false
    cross_queue_impact: false
    compliance_approval: "NOT_REQUIRED_FOR_SYNTHETIC_TEST"
    confirmation_from_owner: "APPROVED"
    independent_review: "APPROVED"
    execution_status: "NOT_EXECUTED"
    post_action_audit: "PENDING"
```

This is purely an **illustrative report template**. Never include passwords, credentialed URIs, or private keys in tickets. Real approvals must attach live snapshots and follow company policy. `NOT_EXECUTED` must never be reported as a completed operation.

### Pre-Execution Readback

Prior to any approved destructive change, the executor must **re-read the target** from the exact session/tool about to run: cluster, vhost, queue, live state, version, identity, and timestamp. If anything unexpected shifted between approval and execution → **halt and re-review**.

## 29. When an Incident Is Severe Enough That Someone Demands an Emergency Purge

For example, a queue receives malicious payloads or unauthorized data subject to legal erasure. Emergencies may require deletion within legal bounds, yet **emergency never means reckless improvisation**.

Decision flow:

1. IC classifies the Security/Privacy incident and convenes Security/Data/Legal authorities.
2. Isolate the harmful publish/consume path within scope without widening impact.
3. Retain only **legally permissible minimal metadata/evidence**; avoid copying PII/payloads violating retention policy.
4. Evaluate selective filtering vs. full queue purge.
5. Account for copies in DLQ, retry queues, alternate bindings, logs, replicas, snapshots, and consumer caches; **purging one queue does not erase copies across the rest of the system**.
6. Assess data loss and downstream compensation.
7. Execute under restricted RBAC runbook with formal approval or documented emergency exception.
8. Verify outcome, plug the upstream leak, and issue required notifications.

**Never promise "purge guarantees erasure from every backup/replica."** Compliance erasure requires an end-to-end data-lifecycle process; broker purge touches only one store.

## 30. Isolating Poison Messages: Never Wipe an Entire Queue to Drop One Message

A single malformed message can trap consumers in endless requeues. The goal is moving it out of the **normal processing path** while preserving evidence and preventing duplicates.

### Options

- Cap consumer retries using structured error handlers and clearly routed DLQs.
- Patch the consumer to accept legacy schemas or emit a controlled validation failure.
- In application-owned protocols, build a **quarantine processor** storing `eventId`, reason, and governed metadata/sanitized payload references, issuing ACK only after safe persistence.
- Use delayed retry queues with backoff instead of tight requeue loops.
- Filter specific message IDs at the **application consumer level upon receipt**; never attempt a "selective ID purge" since RabbitMQ queue purge has no per-ID filter.
- Segregate queues by version, tenant, or criticality to bound future blast radius.

### Logical Quarantine Pattern

```text
receive eventId E
  -> validate schema
  -> if permanent invalid:
       write quarantine record E with reason (transactionally)
       ensure durable storage/route for recovery
       ACK original only after quarantine confirmed
  -> else:
       apply business transaction with idempotency key E
       ACK original only after commit
```

**Cross-system actions lack automatic RabbitMQ+DB atomic transactions.** A crash between quarantine DB commit and broker ACK can create duplicate quarantine attempts; enforce unique `eventId` / idempotent upserts. When relying on broker DLX routing, verify dead-letter guarantees for your exact queue type/version; never assume a NACK always creates a durable DLQ copy.

## 31. Replaying DLQ/Retry Properly: "Re-running" Also Mutates Data

Replaying is not blindly republishing everything. An event that previously failed partway through a consumer may have already committed partial side effects. Replaying with fresh event IDs or without rate limits can trigger duplicate orders or double payments.

### Controlled Replay Procedure

1. Confirm the underlying bug/error class is fixed or isolated.
2. Identify the source of event IDs: DLQ, application quarantine, outbox, or upstream event log.
3. Capture counts, schema versions, poison reasons, age/retention, and approvals.
4. Verify consumer idempotency, DB unique constraints, and external API idempotency keys.
5. Preserve the **stable `eventId`** alongside necessary correlation/causation metadata.
6. Scope replay by ID range, customer/tenant, or auditable batches.
7. Run a **canary of a few events**, verifying publisher confirms and business COMMITs.
8. Throttle concurrency/rate to match DB and consumer headroom.
9. Monitor DLQ growth, returns/NACKs, redeliveries, and consumer business latency.
10. Reconcile total event IDs against outcomes.
11. Log replay batch, operator, approvals, start/end timestamps, and anomalies.
12. Close only once every event ID resolves to an explainable state.

### Why Must Replays Use a Ledger?

```text
Logical event E:
  Producer publish attempt #1 -> broker accepted
  Consumer DB commit -> ACK lost
  Event E redelivered, consumer dedup
  DLQ replay may deliver E again
  Consumer dedup E, no second business effect

Result:
  3 physical deliveries, 1 logical business action.
```

**Physical delivery count does not equal business transaction count.** Hence `redelivered`/`ack` metrics cannot replace an event ledger.

### Do Not "Peek Harmlessly" at Queued Messages

RabbitMQ Management API `get messages` includes ACK/requeue modes. Picking the wrong mode can **consume messages permanently or requeue them out of order**, even triggering DLQ/TTL side effects. Prefer metrics, sanitized logs, outbox/ledgers, or approved quarantine tooling. Never inspect raw payloads if they contain PII without proper clearance.

## 32. Isolating Faulty Flows by Route/Tenant Without Hurting the Cluster

When a single routing key or tenant injects poison events, consider:

- Upstream rate-limiting scoped strictly to that flow.
- Pausing the affected producer/consumer **scoped by owner** while healthy flows keep running.
- Redirecting events through a versioned quarantine exchange/queue preserving correlation and event IDs.
- Splitting consumer groups or queues by tenant/priority if architecture allows.
- Applying circuit breakers/bulkheads in application services.
- Preventing retry storms from starving quorum or disk across other queues.
- Avoiding live binding edits until multi-queue routing and ordering impacts are understood.

### Changing Bindings Can Create Message Gaps

When modifying routing keys, concurrent producers may send events to old routes, new routes, or nowhere if steps run out of order. **Publisher confirms + mandatory returns + canaries + versioned topology** detect gaps; purging cannot.

### Changing TTL/Overflow Also Destroys Data

Tightening policies so backlogs expire faster carries **essentially the same data-loss consequence** as deleting directly when messages are business-critical. Policy reviews must document which events may expire/drop and where replay sources live.

## 33. Transactional Outbox and Idempotent Inbox Protect Against Manual Hacks

```mermaid
sequenceDiagram
    participant O as Orders DB / Outbox
    participant P as Outbox Dispatcher
    participant R as RabbitMQ
    participant C as Consumer
    participant I as DB Inbox/Unique Ledger
    O->>P: event E pending
    P->>R: publish E (mandatory, persistent)
    alt Confirm ACK and routed
      R-->>P: Confirm ACK
      P->>O: Mark dispatched
    else NACK / return / timeout
      R-->>P: NACK/return/IN_DOUBT
      P->>O: Keep for replay/reconciliation
    end
    R->>C: deliver E
    C->>I: applyOnce(E) + COMMIT
    I-->>C: committed or duplicate
    C-->>R: basic.ack
```

**Outbox and inbox do not guarantee exactly-once physical delivery.** They achieve idempotent business outcomes across crashes, retries, and duplicates.

### When a Purge Has Already Occurred

If messages were wiped, **an outbox does not guarantee everything can be replayed**: the dispatcher may have marked rows dispatched upon confirm under a cleanup/retention policy. Verify whether a durable replayable event log or retained outbox payloads still exist. Never promise "we can replay from outbox" when only a `SENT` status flag remains without payloads.

## 34. Spring AMQP Example: Publisher Retaining Auditable Confirm/Return State

A minimal sample showing **publisher confirm correlation**; production code adds outbox transactions, retries, and metrics:

```java
package com.example.orders.messaging;

import java.util.UUID;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import org.springframework.amqp.AmqpException;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class ConfirmedOrderPublisher {
    private final RabbitTemplate template;

    public ConfirmedOrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public enum Outcome {
        CONFIRMED_ROUTED, NACKED, RETURNED, IN_DOUBT
    }

    public Outcome send(String eventId, byte[] payload)
            throws InterruptedException {
        // eventId stays stable across retries; attemptId does not.
        String attemptId = eventId + ":" + UUID.randomUUID();
        CorrelationData correlation = new CorrelationData(attemptId);

        try {
            template.convertAndSend(
                "orders.events",
                "orders.created",
                payload,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    return message;
                },
                correlation);

            CorrelationData.Confirm confirm =
                correlation.getFuture().get(5, TimeUnit.SECONDS);

            if (!confirm.isAck()) {
                return Outcome.NACKED;
            }
            if (correlation.getReturned() != null) {
                return Outcome.RETURNED;
            }
            return Outcome.CONFIRMED_ROUTED;

        } catch (TimeoutException
                 | ExecutionException
                 | AmqpException e) {
            // A failure to observe a confirm is NOT proof of non-delivery.
            return Outcome.IN_DOUBT;
        }
    }
}
```

**Required configuration:** Spring Boot/AMQP must enable correlated publisher confirms, publisher returns, and `mandatory=true`. Otherwise, `getReturned()` is meaningless for unroutable detection. Waiting synchronously per event here is purely illustrative; under high load, use async confirms with bounded in-flight limits.

### Reference Configuration Snippet

```yaml
spring:
  rabbitmq:
    addresses: rmq-a.internal:5671,rmq-b.internal:5671,rmq-c.internal:5671
    virtual-host: orders
    username: orders_publisher
    password: ${RABBITMQ_PASSWORD}
    ssl:
      enabled: true
      verify-hostname: true
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Verify exact property keys against your **deployed Spring Boot version**. Inject passwords via secret manager / environment variables; never commit real credentials or log credentialed URIs.

### Why Does This Code Matter When Analyzing a Purge?

If a queue is wiped, `CONFIRMED_ROUTED` proves only that the broker once accepted and routed the message; it never proves the consumer committed it. To assess impact, join the outbox table against the business inbox table via **`eventId`**.

## 35. Spring AMQP Example: ACK After Commit, Permanent Errors to Quarantine/DLQ

An **illustrative** listener using manual ACK and an idempotent DB service:

```java
package com.example.orders.messaging;

import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class SafeOrderListener {
    private final OrderInboxService inbox;

    public SafeOrderListener(OrderInboxService inbox) {
        this.inbox = inbox;
    }

    @RabbitListener(queues = "orders.created.q", ackMode = "MANUAL")
    public void onMessage(Message message, Channel channel)
            throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        String eventId = message.getMessageProperties().getMessageId();

        try {
            // Idempotent DB transaction:
            // eventId unique constraint + business change in one commit.
            inbox.applyOnce(eventId, message.getBody());

        } catch (InvalidOrderEventException permanent) {
            // Reject/no requeue; DLX/DLQ must be configured and tested.
            channel.basicReject(tag, false);
            return;

        } catch (TransientOrderDependencyException transientFailure) {
            // Example chooses non-requeue to avoid a tight loop;
            // a retry/DLQ controller owns bounded delayed retries.
            channel.basicNack(tag, false, false);
            return;
        }

        // ACK only after business transaction returned committed.
        // If this ACK fails after commit, redelivery must be idempotent.
        channel.basicAck(tag, false);
    }
}
```

`OrderInboxService` and both exception classes are **business components you must implement**; this is not standalone compilable source. In this design, DLX/DLQ routing is explicitly wired and a retry controller handles categorized failures. `basicNack(..., false, false)` does **not** magically delay retries; without an active DLX, messages can be discarded. Other exceptions must follow a tested container policy so they do not trigger requeue loops.

### Why Enforce Transaction Boundaries?

If `applyOnce` committed while `basicAck` failed, the broker redelivers, and the unique `eventId` prevents duplicate business effects. Conversely, if ACK ran before `applyOnce` and the DB commit failed, the message is lost—and no purge can bring it back.

### Never Accidentally ACK Multiple Deliveries

A `deliveryTag` is scoped **per channel**. Never pass tags across channels, and avoid `multiple=true` unless parallel deliveries on that channel are strictly ordered and tracked. Closing a channel due to an ACK error redelivers unacked deliveries.

## 36. Java AMQP Client Example: Capturing Connection State Without Touching Queues

```java
package com.example.rabbitmq.diagnostics;

import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public final class AmqpConnectivityEvidence {

    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_AMQPS_URI");
        if (uri == null || !uri.startsWith("amqps://")) {
            throw new IllegalArgumentException(
                "A secret-backed AMQPS URI is required");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.enableHostnameVerification();
        factory.setConnectionTimeout(5_000);
        factory.setHandshakeTimeout(5_000);
        factory.setAutomaticRecoveryEnabled(false);

        try (Connection connection = factory.newConnection("incident-probe")) {
            System.out.println("AMQP login PASS");
            // Does not publish, consume, purge or declare any queue.
            // This alone does NOT verify quorum or business SLO.
        } catch (Exception e) {
            System.err.println("AMQP probe failed: "
                               + e.getClass().getSimpleName());
            throw e;
        }
    }

    private AmqpConnectivityEvidence() {}
}
```

Use strictly in environments with a valid **CA/truststore** and authorized network access. Never log the URI/password or pass secrets on the CLI. `setAutomaticRecoveryEnabled(false)` suits a one-shot probe only—it is **not recommended for production apps**.

**Separate health layers:** `AMQP login PASS` proves neither valid exchange/bindings, quorum queue majority, publisher confirm ACKs, nor business commits.

## 37. Reconciling Event IDs Before and After Recovery

Reconciliation answers one business question:

> Out of the set of logical events the producer declared must be processed, which ones have committed in the business consumer, which are pending, which failed, and which lack evidence?

### A Ledger Model

```text
Producer outbox events:
  evt-001 confirmed
  evt-002 confirmed
  evt-003 in_doubt
  evt-004 confirmed

Consumer inbox/business committed events:
  evt-001 committed
  evt-004 committed

DLQ/quarantine:
  evt-002 permanent_invalid (has replay plan)

Unknown:
  evt-003 requires broker/outbox investigation

Invariant:
  Every required logical event eventually has a supported outcome:
  committed, pending/retry, quarantined with owner, or documented loss.
```

Never declare `evt-003` lost simply because consumer logs lack it; it may still sit in a queue/unacked state or have timed out at confirm. Never call `evt-002` handled just because it entered the DLQ; it still requires resolution or approved exclusion.

### Sample SQL ID Reconciliation

**Illustrative** PostgreSQL query finding outbox event IDs missing a `COMMITTED` record in the consumer ledger:

```sql
SELECT o.event_id, o.created_at, o.publish_state
FROM order_outbox AS o
LEFT JOIN order_inbox AS i
  ON i.event_id = o.event_id
 AND i.processing_state = 'COMMITTED'
WHERE o.created_at >= :incident_start
  AND o.created_at < :incident_end
  AND i.event_id IS NULL
ORDER BY o.created_at;
```

Table, column, and parameter names are illustrative and require real business schemas. This query **only lists IDs not yet marked `COMMITTED` in the ledger**; never treat them all as lost—cross-check against queue state, retries, DLQ, retention, and `IN_DOUBT` status. On large datasets, partition/index by time and run against an authorized read replica.

### Sets to Reconcile

- `P`: logical events the producer was obligated to deliver under the business contract.
- `C`: logical events the consumer has COMMITTED.
- `Q`: events evidenced as still queued / in-flight.
- `D`: events sitting in DLQ / quarantine.
- `R`: events currently in retry / outbox pending processing.
- `L`: events confirmed lost or approved to drop by the data owner.

Ideally, **every event in `P` maps to an explainable state**. Sets can temporarily overlap due to redeliveries, confirm races, and async timing; never substitute simple count subtraction for ID-level reconciliation.

## 38. Runbook A — Disk Alarm, Rapidly Growing Queue, and Pressure to Purge

**Symptom:** RabbitMQ free-disk alarm fires, publishers get blocked, `orders.created.q` swells to hundreds of thousands of messages.

### Phase 1 — Data and Impact

1. IC declares the incident and locks the time window.
2. Identify affected vhosts, queues, and tenants.
3. Capture read-only metrics: alarms, free disk, ingress, ready/unacked, ACKs, DLQ, queue type.
4. Measure backlog payload bytes and expected retention window.
5. Check quorum/stream members and data directory health.
6. Identify why the backlog grew: DB outage, disabled listeners, retry storm, or traffic burst.
7. Classify whether messages are reconstructible or mandatory to retain.

### Phase 2 — Relieve Pressure

- If the DB is down, restore DB/credentials and canary a consumer.
- On producer burst, rate-limit by tenant/priority using appropriate outboxes/buffers.
- If disk is filling up, expand storage via supported procedures.
- On retry storms, bound attempts and quarantine the poison class.
- Never drop `disk_free_limit` near 0 merely to clear the alarm.
- Never delete PVCs, manually erase queue data files, or purge the DLQ.

### Phase 3 — Verification

- Disk alarm clears and free-disk trend stabilizes.
- Publisher confirms/returns and ACK rates recover.
- Backlog growth transitions into a controlled drain.
- Quorum redundancy remains intact with zero data-directory loss.
- Producer event IDs and consumer commits reconcile with zero unexplained losses.

**When is dropping data allowed?** Only when the stream was explicitly designed as **loss-tolerant** under pre-approved retention/overflow policies—never improvised mid-incident.

## 39. Runbook B — Consumers Disappeared, `Ready` Rising, DB Down

**Symptom:** `consumers=0` or consumers remain connected with ACK rate near 0; backlog age breaches SLA.

### Evidence

```bash
rabbitmqctl list_queues -p orders \
  name messages_ready messages_unacknowledged consumers
rabbitmq-diagnostics -q alarms
```

Correlate:

- Spring listener bean/container status.
- Auth/vhost/queue declaration failures.
- DB connection pool exhaustion, DB migrations, secret rotations.
- Consumer deployment/replica counts and Pod Ready events.
- Prefetch and concurrent in-flight counts.
- Retry/DLQ rates and poison message exceptions.

### Layered Mitigation

1. Fix the confirmed consumer connection or DB issue.
2. Canary a single instance and verify ACK strictly after business COMMIT.
3. If an app bug causes duplicates, keep load low and fix before scaling.
4. Increase concurrency gradually only while DB headroom exists.
5. Measure net drain rate, backlog age, and disk pressure.
6. Log actual committed event IDs after recovery, not just aggregate counts.
7. If producers cannot be halted, engage contract-compliant backpressure/circuit breakers.

**Avoid:** switching to `acknowledge-mode=none` to push `ready` down, swallowing exceptions so Spring `AUTO` ACKs early, or purging to erase depth.

## 40. Runbook C — Poison Message / Retry Storm and Rising DLQ

**Symptom:** same error class repeats rapidly, high redelivery rate, spiking CPU/log I/O; the queue appears "busy" while SLOs degrade.

### Evidence Gathering

- Consumer exception class and sanitized message schema version.
- Routing key, message IDs (in secure ledgers), attempt counters.
- `messages_ready`/`unacked`, redeliver/ACK rates.
- DLQ name/type, retention, policies, dead-letter routes.
- Any DLQ→main queue loop or retry TTL→DLX→retry loop?
- Quorum delivery limits and dead-letter strategy per version/config.

### Recovery

1. Stop or throttle the specific retry worker if looping.
2. Route **permanent failures** to quarantine/DLQ with clear retention and ownership.
3. Apply bounded delayed retries with backoff for transient errors.
4. Roll out schema compatibility fixes via canary.
5. Replay only a small batch of fixed event IDs with deduplication verified.
6. Monitor unique committed counts and DLQ age.
7. Tune alerts by error class and retry budget.

**Never** purge an entire main queue to drop one poison message, and never purge a DLQ before an owner triages it.

## 41. Runbook D — Publisher Confirm Timeout and Suspected Message Loss

**Symptom:** producer publishes and times out waiting for confirm, while consumers may still process some events.

### Classify Outcomes

- **Confirm ACK:** broker confirmed publish per semantics.
- **Confirm NACK:** attempt was rejected.
- **Mandatory return:** unroutable; fix routing.
- **Timeout/disconnect:** **`IN_DOUBT`**; broker may or may not have received the message.

### Evidence

1. Stable `eventId`, `attemptId`, and timestamps.
2. Exchange/routing key, confirms/NACKs/returns.
3. Connection lifecycle, broker node, queue quorum status.
4. Resource alarms, disk I/O, and network/reconnect logs.
5. Outbox/pending state and consumer ledger.
6. DLQ/retry paths and schema errors.

### Recovery

- Never purge queues or outbox rows while outcomes remain unknown.
- Retry with bounded backoff reusing the **same `eventId`** and a fresh `attemptId`.
- Consumers must deduplicate on `eventId`, never on `attemptId`.
- Fix missing bindings or lost quorum/networking where evidenced.
- Reconcile `IN_DOUBT` events against committed IDs.
- Close only once zero unexplained IDs remain and business SLOs recover.

## 42. Runbook E — Quorum Queue Lacks Majority

**Symptom:** cluster AMQP endpoints stay reachable, yet publisher confirms stall/time out and critical queues stop serving.

### Triage

```bash
rabbitmqctl cluster_status
rabbitmq-queues quorum_status -p orders orders.created.q
rabbitmq-diagnostics -q alarms

# Evaluate node before maintenance:
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

### Do Not Execute

- Restart the last surviving node holding useful replicas.
- Delete PVCs or reset cluster identity.
- Purge/delete queues to "recreate quorum."
- Run force recovery without version-specific specialists/procedures.
- Deploy unrelated topology changes that muddy diagnostics.

### Remediation

Restore the original data-bearing members, nodes, network, or disk; inspect topology placement; allow replicas to catch up; and scale traffic back up only once majority is verified. Quorum safety takes priority over recovery speed. Conclude with canary confirms/ACKs and ID reconciliation.

## 43. Runbook F — Suspected Duplicate Business Effects or Data Loss Post-Action

**Symptom:** two payment charges for one logical event, inconsistent order states, or confirmation that someone purged a queue.

### Preserve Evidence Immediately

1. Record who/when/what via RabbitMQ audit logs, change tickets, and dashboard events.
2. **Halt any further destructive actions** within incident scope.
3. Snapshot queue/cluster topology, ready/unacked, DLQ/retry, outbox, and ledger.
4. Preserve logs, metrics, and backups per data/security policies without leaking PII.
5. Identify impacted `eventId`s and exact purge/rotation/deploy timestamps.
6. Never claim "everything is lost" or "nothing was lost" prior to ID reconciliation.
7. Separate data recovery, external compensation (refunds), customer notifications, and compliance reporting.

### Recovery Options

| Situation | What Can Be Considered |
| --- | --- |
| Producer outbox retains payload / retained log | Approved replay using stable `eventId` |
| DLQ retains messages | Fix root cause and replay with dedup |
| DB COMMITTED then ACK lost | Deduplicate by `eventId`; skip duplicate side effects |
| Quorum queue messages were purged | Do not assume restart or replicas can restore them |
| Definitions export available | Restores topology metadata only, **never messages** |
| Supported backup/DR snapshot exists | Verify consistency/version/identity before restoring per runbook |
| No replay source exists | Record confirmed loss; handle business compensation and RCA |

### Closure

Business owner signs off on recovered, compensated, and lost IDs, financial cost, and communications. SRE confirms guardrails are added so purging is never a casual convenience.

## 44. Runbook G — Messages Containing PII/Secrets or Policy-Prohibited Content

**Symptom:** messages discovered containing tokens, disallowed customer data, or content subject to legal deletion requests.

### Why Not Purge Ad Hoc?

One logical event may have been copied across **multiple queues** via exchanges, retry/DLQs, producer outboxes, databases, logs, traces, object stores, analytics, backups, and consumer caches. **Purging one queue fails to remove every copy**, while wiping thousands of legitimate messages alongside it.

### Procedure

1. IC classifies as a Security/Privacy incident and convenes authorized leads.
2. Isolate the publishing source without spawning extra sensitive copies in logs/tickets.
3. Scope impacted event IDs, destinations, and retention using authorized metadata.
4. Security/Data/Legal decide which evidence stays vs. what must be deleted and when.
5. Plan controlled per-store deletion rather than treating queue purge as a universal fix.
6. Record risk/approvals/actions/audit trail per policy.
7. Audit log redaction, schema validation, and producer safeguards to prevent recurrence.
8. Reconcile business impact and compliance outcomes.

Never treat this guide as blanket permission to destroy evidence or violate retention mandates. Every action requires legal authority and approved scope.

## 45. Incident Communication: State Only Evidence-Backed Facts

Clear status updates separate:

- **Observed:** facts seen directly, with timestamps and sources.
- **Impact:** affected user/business flows.
- **Unknown:** unverified aspects—especially potential message loss.
- **Action:** approved steps and executors.
- **Next check:** upcoming verification criterion.
- **Owner:** accountable lead.

> Example internal update — 10:14 ICT: ACK rate on `orders.created.q` dropped near 0 starting at 10:00; backlog is rising. Quorum remains intact; no evidence of message purging. Consumer logs show DB authentication errors; correlating against recent secret rotation. Zero data-deletion actions taken. Testing one consumer canary; load will scale only after verifying business COMMITs and outbox/inbox reconciliation. Cannot yet confirm all events are safe.

### Decision Flow

```mermaid
flowchart LR
    A[Metrics + sanitized logs] --> IC[Incident commander]
    B[App/DB ledger and SLO] --> IC
    C[Queue/quorum/storage state] --> IC
    D[Security if relevant] --> IC
    IC --> UP[Stakeholder status]
    IC --> AP[Decision/approval audit]
    AP --> TEST[Canary then verification]
    TEST --> IC
```

Avoid saying "no data was lost" based only on `cluster_status` and a queue screenshot. Even confirm-timed-out events may have been accepted by the broker.

## 46. Postmortem: Why Was Purge Ever Seen as a Fix?

Look beyond blaming who ran the command; examine systemic flaws:

1. Did dashboards show queue counts while omitting oldest pending business age?
2. Could on-call view `ready` **and** `unacked`/DLQ/ACK rates together?
3. Did RabbitMQ admin credentials grant purge/delete rights to too many people?
4. Was a lab "disk full → purge" snippet copied into production runbooks?
5. Did producers lack an outbox or did consumers ACK prior to business COMMIT?
6. Were retries unbounded and DLQs ownerless?
7. Did storage lack headroom for a single node or DB failure?
8. Did auto-remediation restart quorum-critical nodes?
9. Was topology/config drift unguarded?
10. Did the lack of an `eventId` ledger make proving message loss impossible?
11. Were secret/certificate rotations deployed without canaries?
12. Did the team mistake definitions export for message backups?
13. Was there no data-owner approval gate for destructive actions?
14. Were backup/recovery drills never rehearsed?

### Verifiable Action Items

| Systemic Gap | Control | Proof of Completion |
| --- | --- | --- |
| Easy ad-hoc purges | RBAC/approval gate and audit logging | Zero purges outside formal change control |
| Misleading alerts | Alert on ACK rate, oldest event age, DLQ, business SLOs | Simulated outage triggers exact expected alerts |
| Duplicate side effects | Unique idempotency keys / external API idempotency | Crash-after-commit test PASS |
| Unreconcilable flows | Outbox/inbox/ledger correlation | Logical ID report reconciles cleanly |
| Retry storms | Bounded retry + DLQ/quarantine | Poison test causes zero tight loops |
| Disk pressure | Byte-based backlog + capacity sizing | One-node-down stress test PASS |
| Maintenance quorum loss | Per-queue checks, safe rollout/PDBs | Failover drill PASS |
| Secret rotation lockout | Overlapping credentials/certs + canary | Reconnect/ACK test PASS |
| Definitions-only backups | Full DR plan + restore drills | Measured and approved RPO/RTO |

Every action item needs an owner and a verification test—not merely "be more careful" in a doc.

## 47. One-Page On-Call Diagnostic Matrix

| Symptom | Minimal Evidence | Likely Cause | Do Not Do |
| --- | --- | --- | --- |
| `ready↑, ACK/s≈0` | Consumers, app/DB errors, unacked | Downstream outage | Purge main queue |
| `unacked↑, ready≈0` | Prefetch, latency, connection state | Consumers holding in-flight | Assume queue drained |
| `redeliver/s↑` | Exception class, retry mode | Requeue loop | Switch to `autoAck` to hide errors |
| `DLQ↑` | DLX/queue binding, error class | Poison/schema/retries exhausted | Purge DLQ |
| `returns↑` | Exchange, routing key, bindings | Unroutable | Trust confirm ACK alone |
| `confirm timeout↑` | Alarms, quorum, disk/network | `IN_DOUBT` publishes | Retry using a new ID |
| `disk alarm` | Free disk, queue byte growth | Backlog or I/O pressure | Delete data dir |
| `memory alarm` | Node memory, connections/channels | Memory pressure | Raise watermark near 100% |
| `quorum unavailable` | Per-queue members/leader | Majority lost | Reset / delete PVC |
| `connection churn↑` | TLS, auth, LB, rollouts | Reconnect storm | Set infinite retries |
| `queue missing` | Operator/definition events | Delete/drift/migration | Recreate and claim messages restored |
| `business duplicate` | Ledger, ACK timing | Redelivery / missing idempotency | Purge queue to "remove duplicates" |
| `depth=0 post-incident` | Purge audit, TTL, DB commits | Processed **or** dropped | Close incident immediately |

One symptom can stem from multiple causes; this table generates **hypotheses**, never conclusions.

## 48. Pre-, Mid-, and Post-Change Incident Checklist

### Before Acting

- [ ] Incident ID, severity, data owner, and IC clearly assigned.
- [ ] Target cluster, environment, vhost, queue, and queue type confirmed.
- [ ] Captured ready/unacked, consumers, DLQ/retry, publish/ACK/return/confirm rates, and alarms/quorum.
- [ ] Documented business impact, RPO/RTO/SLO, and `eventId` ledger.
- [ ] Aligned app/DB errors and deployment/secret changes along the timeline.
- [ ] Redacted and stored evidence within authorized access boundaries.
- [ ] Recorded hypothesis and reversible verification test.
- [ ] Evaluated safer alternatives to purging.
- [ ] If destructive: owner approvals, replay/restore plan, and Gates G1–G12 all passed.

### During Action

- [ ] Executor re-verifies target/state right before running commands.
- [ ] Never expand blast radius beyond approved scope.
- [ ] Never restart quorum-critical nodes or arbitrarily reset clusters/PVCs.
- [ ] Never weaken TLS/security controls to mask unrelated faults.
- [ ] Collect metrics/ledger readings after each canary; stop if behavior diverges.
- [ ] Log every command/change, timestamp, and approval in audit records.

### After Action

- [ ] Root cause resolved, not merely queue counters.
- [ ] Publisher confirms/mandatory returns and consumer ACK-after-COMMIT verified.
- [ ] Backlog/oldest pending age, DLQ, and retries within SLO/plan.
- [ ] Every required `eventId` reconciled to an explainable outcome.
- [ ] RPO/RTO or deviations approved by business owner.
- [ ] Runbooks, postmortem/action items, and on-call ownership updated.

## 49. Practice A — DB Outage, Recover Consumers Without Purging

**Scope:** **isolated lab** RabbitMQ and database; synthetic event IDs.

1. Create `lab.orders.q`, publisher confirms, and an idempotent consumer using an inbox table.
2. Publish 1,000 synthetic events; record confirmed IDs and committed IDs.
3. In the lab, induce a controlled DB outage so ACK rate drops.
4. Collect queue ready/unacked, consumer exceptions, disk trend, and incident timeline.
5. Write your hypothesis and cross-check DB evidence.
6. **Do not purge.** Restore DB connectivity or credentials.
7. Canary one consumer and verify ACK strictly follows transaction commit.
8. Gradually scale concurrency while DB headroom remains.
9. Measure net drain rate and oldest pending age.
10. Reconcile committed, pending/retry, and DLQ event IDs.

**PASS:** zero messages purged; every logical event has an explicit outcome; duplicate deliveries cause zero duplicate business effects.

## 50. Practice B — Poison Event and Deduped DLQ Replay

**Scope:** 20 synthetic events in a lab vhost, including one invalid schema payload.

1. Provision queue, DLX/DLQ, and bounded retries (no tight loop).
2. Publish 20 distinct IDs and record confirms.
3. Capture the poison event's exception alongside redelivery/ACK counters.
4. Confirm 19 valid events COMMIT while the bad event lands in quarantine/DLQ per policy.
5. Patch the consumer schema and run a canary test.
6. Replay **only the failed event**, keeping its stable `eventId`.
7. Confirm no further poison loops or double business effects occur.
8. Log the replay batch, approval, outcomes, and retained evidence.

**PASS:** main queue not purged; DLQ not deleted unverified; all 20 event IDs accounted for.

## 51. Practice C — Understanding Purge on a Disposable Queue (Never Apply to Production)

**Mandatory scope:** vhost `lab`, queue `lab.disposable.q`, zero user data, producers stopped, and owner confirms events are disposable.

1. Record queue type, ready/unacked, consumers, and timestamp.
2. Predict how purge will affect `ready` vs. `unacked`.
3. Draft Gates G1–G12 approval for synthetic data, explicitly separated from production.
4. **Only when environment/instructor permits**, run a controlled lab purge.
5. Re-read counters and verify messages did not magically move to DLQ.
6. Demonstrate that definitions export does not restore message bodies/data.
7. Regenerate synthetic events from the test source.
8. Repeat the workload on another lab queue, this time **recovering the consumer without purging**.
9. Compare queue depth and ledger results between both runs.

**PASS:** accurately explains purge's scope and destructiveness; distinguishes `depth=0` from business COMMIT.

## 52. Practice D — Lost Quorum and `IN_DOUBT` Publishes

**Scope:** three RabbitMQ nodes in approved staging, a 3-member quorum queue, and a tested recovery runbook.

1. Record members/leader and publisher-confirmed event IDs.
2. Induce a single-node failure **in staging** preserving majority and measure confirm latency.
3. Run maintenance safety checks before any additional node fault.
4. Inject bounded network loss around publisher confirms to produce `IN_DOUBT` outcomes.
5. Do not purge, reset, force-recover, or delete PVCs.
6. Restore the member/network and wait for replicas to catch up.
7. Retry `IN_DOUBT` logical event IDs via outbox with dedup.
8. Reconcile producer events, consumer commits, and retry/DLQ.
9. Record processing p95/p99 and actual RTO.

**PASS:** quorum/data safety preserved without destructive shortcuts; `IN_DOUBT` records treated as unknown until proven otherwise.

## 53. Sample Incident Closure & Verification Report

| Section | Required Evidence |
| --- | --- |
| Incident scope | ID, severity, cluster/vhost/queue, owners, affected services |
| Business impact | SLO/RPO/RTO, timeframe, and affected business event count |
| Observations | Timestamped CLI, metrics, redacted logs |
| Queue/cluster | Type, ready/unacked, consumers, quorum/leader, alarms |
| Routing | Exchanges/bindings/policies and mandatory returns |
| Producer | Confirms ACK/NACK, in-doubt IDs, outbox state |
| Consumer | ACK/commit ordering, retry/DLQ, idempotency proof |
| Reasoning | Facts, hypotheses, tests, falsified hypotheses |
| Action | Mitigation, owners, approvals, scope, and recovery/rollback |
| Data safety | Whether purge/delete/force-recovery ran; safety gate evidence |
| Reconciliation | Committed, pending, retry, quarantined, and lost IDs |
| Closure | SLO, RPO/RTO, postmortem tasks, stakeholder update |

**Insufficient closure statement:** "Queue is empty now, RabbitMQ looks normal."

**Evidence-backed closure statement:** "Consumer DB authentication failure drove ACK rate near 0. Cluster kept quorum; zero purges/deletions executed. Following a canary credential fix, ACKs and business commits resumed and backlog drained within SLO. Outbox/inbox reconciliation by `eventId` shows zero unexplained discrepancies; remaining DLQ items have assigned owners/plans."

## 54. Common Mistakes and Better Alternatives

| Mistake | Impact | Better Alternative |
| --- | --- | --- |
| Purging because backlog is big | Deletes valid messages | Fix ACK/DB cause and sizing |
| Purging because disk alarm fired | Data loss without fixing root cause | Expand storage + backpressure |
| Purging DLQ because alerts turn red | Loses replay/audit trail | Assign DLQ owner, bounded retries |
| Deleting PVC during quorum failure | Destroys replica/metadata | Restore network/storage |
| Checking only `ready` | Misses unacked/DLQ/drops | Combine counters + event ledger |
| ACKing before COMMIT | Loses business events | ACK strictly after commit |
| Equating confirm with consumer success | False durability assumption | Pair outbox + inbox ledger |
| Retrying with a new event ID | Duplicate business actions | Stable event ID + fresh attempt ID |
| Deduplicating via `redelivered` flag | Does not uniquely identify events | Unique logical `eventId` |
| Requeuing poison messages infinitely | Hot consumer/queue, breached SLO | Bounded retry/quarantine |
| Assuming `NACK(false)` guarantees DLQ | Untested DLX config | Verify DLX policies/routes |
| Treating definitions export as backup | Missing payloads on restore | Design proper DR/message recovery |
| Using GET messages just to peek | Mutates state via ACK/requeue | Read-only metadata |
| Scaling consumers unboundedly | Crushes DB further | Benchmark against downstream |
| Shortening TTL to "clean up data" | Silently expires business events | Review retention rules |
| Running apps with admin credentials | Accidental purges possible | Enforce least privilege |
| Restarting quorum-critical nodes | Loses majority | Run pre-maintenance quorum checks |
| Skipping timelines | Cannot pinpoint change/root cause | Timestamped evidence |
| Closing incident once broker looks green | Business still broken | Reconcile events + verify SLOs |
| Pasting payloads/secrets into tickets | Data leak | Share sanitized controlled evidence |

## 55. Self-Check Questions

1. Why is high queue depth insufficient reason to call messages "junk"?
2. How does a healthy broker differ from a healthy business pipeline?
3. Why record timestamps and owners on every piece of evidence?
4. Do `ready=0` and `unacked=800` mean the queue has finished draining?
5. Does the `redelivered` flag uniquely identify a business event?
6. What does a producer confirm ACK guarantee?
7. Should a confirm timeout be treated as failed or `IN_DOUBT`?
8. What do mandatory returns help detect?
9. Why must consumers ACK after business COMMIT?
10. What risk arises if a consumer crashes after COMMIT but before ACK?
11. Which metrics should guide investigation during a disk alarm?
12. Why can increasing consumer concurrency unboundedly backfire?
13. How many online members does a 3-replica quorum queue need to commit normally?
14. Why must you never restart the last node when quorum is already degraded?
15. Does a durable classic queue imply replication?
16. How do Stream offsets/retention differ from standard AMQP queue purging?
17. Which messages does queue purge primarily delete?
18. Does purging automatically move messages to the DLQ?
19. Can unacked deliveries still redeliver after a purge?
20. Why is purge not a rollback?
21. Do exported definitions include message bodies?
22. Which owners, approvals, and evidence do Gates G1–G12 require?
23. Why is a point-in-time snapshot count not a list of event IDs to delete?
24. When is purging a disposable test queue valid?
25. Why is purging one queue insufficient to erase sensitive data across a system?
26. How do you isolate a poison message while preserving evidence?
27. Does `NACK(requeue=false)` always send a message to the DLQ?
28. Why does a DLQ require an explicit owner and retention policy?
29. How can replaying a DLQ cause duplicate business side effects?
30. Why do replays require a stable logical `eventId`?
31. What happens if quarantine commit succeeds and broker ACK fails?
32. Does an outbox always keep enough payload to replay after a purge?
33. Does physical delivery count equal business commit count?
34. Which CLI commands support read-only diagnostics?
35. Why are time-series metrics needed instead of a single snapshot?
36. If AMQP login passes, can you infer healthy queue quorum?
37. If an `eventId` is absent from the DB ledger, is the message definitely lost?
38. How can a secret-rotation timeline verify a consumer failure hypothesis?
39. Which purge safeguards should a postmortem add?
40. When is mitigation deemed successful and when may an incident close?
41. Which criteria prove RPO/RTO/SLO recovery?
42. Why do changing TTL and purging at the same time complicate reconciliation?

## 56. Takeaways

**RabbitMQ troubleshooting is an evidence-driven discipline, not dashboard cleanup.**

- **Measure rightly:** queue type, ready/unacked, publisher confirms/mandatory returns, ACK/redelivery, retry/DLQ, alarms/quorum, and business ledgers.
- **Classify cleanly:** separate producer, consumer/DB, topology/routing, connection, resource limit, poison message, and replicated queue availability faults.
- **Preserve data:** favor root-cause fixes, canaries, backpressure, bounded retries, quarantine, outbox, and idempotent replay.
- **Never purge arbitrarily:** purge wipes ready messages, ignores unacked deliveries, does not trigger DLX, cannot roll back via restart, and fixes neither DB failures nor lost quorum.
- **Gate destructive actions:** enforce target identity, data owner, classification, replay/restore plan, RPO/RTO, independent approval, audit trail, and post-checks.
- **Prove recovery:** confirm ACK/returns, ACK-after-COMMIT, reconciled event IDs, owned DLQs, and restored business SLOs.
- **Prevent recurrence:** RBAC/limits/monitoring, tested runbooks, rehearsals, and owned postmortems.

**An empty queue proves zero absence of data loss; a full queue proves zero lack of message value.** Only data contracts, corroborated evidence, and business outcomes determine which actions are safe.

## Official References

### RabbitMQ

- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues)
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl)
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength)
- [RabbitMQ — Flow Control](https://www.rabbitmq.com/docs/flow-control)
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Clustering](https://www.rabbitmq.com/docs/clustering)
- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist)
- [RabbitMQ — Definitions Export and Import](https://www.rabbitmq.com/docs/definitions)
- [RabbitMQ — Backup and Restore](https://www.rabbitmq.com/docs/backup)
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference)
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control)

### Java and Spring

- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/)
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring Boot — AMQP/RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
