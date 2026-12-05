# Post-Incident Recovery and Reconciliation Runbook for RabbitMQ and Spring AMQP

## 1. Purpose of This Runbook

In the **SPRING_AMQP** module, applications emit messages via `RabbitTemplate`, exchanges, routing keys, and bindings; consume via `@RabbitListener`; and rely on publisher confirms, acknowledgments, retries, dead-letter queues (DLQs), transactions, and observability. During an incident, **reconnecting to RabbitMQ** is only part of the job. The on-call operator must also prove:

- **Accepted** business requests were not lost.
- Messages that may have published while losing confirms **are not resent blindly** into duplicate side effects.
- Messages processed and committed to the DB before consumer ack loss **do not record business effects twice** after redelivery.
- Retries/DLQs neither spin in infinite loops nor hide failed messages.
- Restored queues, exchanges, bindings, vhosts, permissions, and consumers match valid configuration.
- Once traffic resumes, backlogs drain, latency returns within SLO, and reconciliation records explain every event.

A **runbook** is an executable incident procedure specifying owners, observable signals, safe actions, stop conditions, and evidence. Unlike conceptual documentation, every step answers: *what did we observe, what do we do, how do we verify, and when must we halt?*

> **Rule number one:** Never delete queues, purge messages, reset offsets/business states, swap DLXs, or replay an entire DLQ just to turn a dashboard "green." Any action capable of dropping or duplicating work requires explicit scope, an owner, a rollback plan, and reconciliation evidence.

### End-to-End Scenario

Assume an ordering platform has:

```mermaid
flowchart LR
    API["Order API"] --> DB[("Orders DB<br/>outbox_events")]
    DB --> OUT["Outbox publisher<br/>RabbitTemplate"]
    OUT -->|"orders.created"| EX["Exchange<br/>orders.events"]
    EX --> Q["Queue<br/>orders.work"]
    Q --> CON["@RabbitListener<br/>orders-consumer"]
    CON --> LED[("DB<br/>processed_events<br/>order_projection")]
    Q -->|"reject / TTL / delivery limit"| DLX["DLX"]
    DLX --> D["orders.dead<br/>DLQ"]
    OP["Incident operator"] -.-> OUT
    OP -.-> Q
    OP -.-> D
    OP -.-> LED
```

Each business event carries a durable `eventId`. The producer writes a **Transactional Outbox** row when creating an order; a worker publishes with **correlated publisher confirms**; the consumer inserts a `processed_events` marker and updates projections in the **same DB transaction**, and the container ACKs once the service succeeds. This architecture illustrates reconciliation—not every system already has all pieces; without an outbox or idempotency markers, post-incident certainty drops substantially.

## 2. Severity, Roles, and Stop Conditions

### 2.1. Severity Classification

| Level | Examples | Priority |
|---|---|---|
| **SEV-1 / suspected data loss or corruption** | Confirmed customer requests missing events, duplicate processing creating double charges, deleted queue/DLX, suspected dropped messages. | Activate incident command, **halt unapproved replays and topology edits**, preserve evidence. |
| **SEV-2 / hard outage or severe degradation** | Consumers down, publishers blocked, rapidly growing backlog, DB disconnected, retry storm. | Contain blast radius, prevent spread, restore processing path controllably. |
| **SEV-3 / slowdown below major-incident threshold** | Brief backlog spike still within retention/SLO, isolated poison messages in DLQ. | Investigate and remediate within normal ops windows; watch trends. |

Severity boundaries must align with internal SLO/RTO/RPO. This table is an operational example, **not a mandatory rule** for every organization.

### 2.2. Roles

- **Incident commander (IC):** decides severity, scope, priorities, authorization for replays/traffic resumption, and incident closure.
- **RabbitMQ operator / SRE:** checks nodes, cluster, queue leaders, memory/disk alarms, connections, permissions, topology, and recovery mechanics.
- **Application owner:** checks `RabbitTemplate`, publisher confirms, `@RabbitListener`, retries, outbox, DLQ, and release versions.
- **Database / business owner:** reconciles event IDs, transactions, and real business effects; decides which records need compensation.
- **Communications owner:** posts status updates on agreed channels/cadence; never claims "zero data loss" before reconciliation finishes.

At minimum, assign one person to **approve state-changing actions** and one to record the **timeline and evidence**.

### 2.3. Hard Stop Conditions

Do not proceed with replays, scaling consumers, or editing topology if:

1. The exact **broker/cluster/vhost/queue** is unverified or you risk targeting the wrong environment.
2. You do not yet know which events committed to the DB vs. did not, or lack idempotency keys.
3. The DLQ holds malformed payloads/schemas whose bug is not yet fixed.
4. Publisher confirms/returns are unobserved and routing keys/bindings may be broken.
5. The broker is under memory/disk alarms and the proposed action only adds load.
6. An operator plans to delete or purge resources without evidence, a rollback plan, and approval.

## 3. Overall Flow: Detect → Contain → Recover → Reconcile

```mermaid
flowchart TD
    A["Alert / Incident reported"] --> B["Confirm environment & scope<br/>Record incident ID & timestamps"]
    B --> C["Preserve evidence<br/>Snapshot metrics/logs/outbox/DLQ"]
    C --> D{"Where is the bottleneck?"}
    D -->|"Publish/confirm"| P["Publishers, flow/blocked,<br/>outbox, returns"]
    D -->|"Routing/topology"| R["Exchanges, bindings,<br/>queues, vhosts, permissions"]
    D -->|"Consume/ack"| U["Listeners, unacked, DB,<br/>retries, redeliveries"]
    D -->|"DLQ/poison"| Q["Triage DLQ,<br/>x-death, root cause"]
    P --> E["Fix root cause, bounded recovery"]
    R --> E
    U --> E
    Q --> E
    E --> F["Reconcile event IDs & DB state"]
    F --> G{"Unexplained gaps<br/>or duplicates remain?"}
    G -->|"Yes"| H["Halt load/replay,<br/>investigate & compensate with approval"]
    H --> F
    G -->|"No"| I["Ramp traffic gradually, monitor drain/SLO"]
    I --> J["Closeout, postmortem,<br/>prevent recurrence"]
```

This is an **iterative, checkpointed workflow**. "RabbitMQ came back up" does not close an incident while the outbox stays backed up, DLQ keeps growing, or the business DB misses events.

## 4. First Ten Minutes: Preserve Evidence Before Mutating Anything

On-call sequence:

1. Open an **incident ID**, recording detection `UTC timestamp`, environment, cluster/vhost, service versions, recent deployments/changes, and user symptoms.
2. Inspect aligned dashboards across the same window: ingress, publisher confirms/returns, queue ready/unacked, consumer counts, ACKs, redeliveries, retries, DLQ, and DB/HTTP errors.
3. Assess whether **data loss or duplicate side-effect risk** exists; if yes, declare SEV-1 and restrict mutations.
4. Snapshot RabbitMQ state and logs **before restarting**. Restarts wipe connection error traces, flip unacked back to ready, and reshuffle consumer assignments.
5. Inspect outbox `PENDING`/`UNKNOWN` counts, oldest record age, and affected event IDs across the window.
6. Verify live topology names, exchanges/queues/bindings, and arguments (TTL, DLX, quorum policies, delivery limits).
7. Bound operations to a **clear start/end time window** and recorded `eventId`s rather than treating the entire system's messages as your blast scope.
8. If load shedding is required, use admission control, rate limits, or pausing publisher dispatch; **never shut down apps blindly** before checking pending messages and DB commits.

### 4.1. Read-Only RabbitMQ Inspection Commands

Commands assume shell/CLI access on the broker for vhost `/orders` and sample queue `orders.work`. They **do not modify queues**:

```bash
rabbitmq-diagnostics status
rabbitmq-diagnostics alarms

rabbitmqctl list_queues -p /orders \
  name type durable messages messages_ready \
  messages_unacknowledged consumers

rabbitmqctl list_connections \
  name user vhost state channels

rabbitmqctl list_bindings -p /orders
rabbitmqctl list_permissions -p /orders
```

If a command or field is unsupported on your RabbitMQ version, check `--help` or version docs—do not assume the broker is corrupt. On managed cloud brokers, use the Management API/console instead of shell CLI.

**Never mix up vhosts:** `orders.work` can exist simultaneously in multiple vhosts; ensure application connections target the exact one.

### 4.2. HTTP Management API

When the Management plugin is enabled and reachable over the admin network:

```text
GET /api/overview
GET /api/queues/%2Forders/orders.work
GET /api/queues/%2Forders/orders.dead
GET /api/connections
GET /api/consumers/%2Forders
```

`/orders` URL-encodes as `%2Forders`. Example:

```bash
# Observer credentials must never hardcode passwords in command history.
curl -sS -u observer \
  'https://rabbitmq-management.internal/api/queues/%2Forders/orders.work' |
  jq '{
    name, vhost, type, messages, messages_ready,
    messages_unacknowledged, consumers,
    publish_rate: (.message_stats.publish_details.rate // null),
    ack_rate: (.message_stats.ack_details.rate // null),
    redeliver_rate: (.message_stats.redeliver_details.rate // null)
  }'
```

`message_stats` fields may be absent; preserve the distinction between **no data** and `0`. Never use the HTTP "get messages" API to inspect payloads without knowing **`ackmode`**: reading via the Management UI/API can act as a destructive consume that alters message state.

### 4.3. Application and Data Evidence

Capture:

| Source | Evidence |
|---|---|
| Producer | Events durably accepted by API, outbox `PENDING`/`SENDING`/`CONFIRMED`/`UNKNOWN` counts, correlation IDs, publisher confirm ACK/NACK/timeouts, returns. |
| Broker | Queue depth/ready/unacked, consumer counts, alarms, connection `flow`/`blocked`, DLQ, bindings/TTL/DLX, queue leader/quorum health. |
| Consumer | Listener instances/consumer tags, exception classes, latency, retry counts, redeliveries, last processed event ID, service version. |
| Database | `processed_events` idempotency markers, business rows, transaction/audit logs, rollbacks/commits, reconciliation counts. |
| Release | Deployment timestamps, config edits, secret rotations, queue policy migrations, feature flags. |

Never paste sensitive payloads, passwords, or tokens into incident channels; store evidence in access-controlled locations with defined retention.

## 5. Read Signals Accurately Before Recovering

### 5.1. Queue Depth Is Not Active Successful Work

For classic/quorum queues:

\[
\text{Depth}=\text{messages\_ready}+\text{messages\_unacknowledged}
\]

| Signal | Likely Meaning | Investigation Path |
|---|---|---|
| Ready rises, `consumers = 0` | Listeners unregistered, wrong queue/vhost, auth error. | Connections, `@RabbitListener`, container startup, permissions. |
| Ready rises, unacked near `concurrency × prefetch` | Slow handler/DB; consumer credits full. | DB pool, latency, thread dumps, ack rate. |
| Ready ≈ 0, high unacked, sustained `ack = 0` | Hung listener or missing manual ack. | Channels, timeouts, transactions, delivery tags. |
| Exchange publish rises, queue stays empty | Wrong routing key/binding, unroutable publishes, or routed elsewhere. | Returns, mandatory, topology. |
| High redeliveries, low acks | Hot requeue loop, restarts, or poison messages. | Retry policy, `x-death`, exceptions, DLQ. |
| DLQ climbs steadily | Schema/business bugs, exhausted retry budget, TTL/length/delivery limits. | Group by reason/event ID; never replay unconditionally. |
| Publisher connection `blocked` | Resource alarm (memory/disk). | Check alarms and resources; throttle producers. |
| Publisher connection `flow` | Transient broker flow control. | Queue/storage/replication throughput, confirm latency. |

Spring AMQP's `AcknowledgeMode.AUTO` means **the container sends consumer acks after the listener succeeds**, not RabbitMQ no-ack. With `AcknowledgeMode.MANUAL`, the app must call `basicAck`/`basicNack` with the exact delivery tag and channel.

### 5.2. Distinguish Ways Messages "Disappear"

- **Ack:** broker removes message from queue after consumer ack.
- **Nack/reject `requeue=true`:** message returns to deliverable state; risks hot loops.
- **Nack/reject `requeue=false`:** message routes to DLX if configured; otherwise discarded.
- **TTL / queue length limit / quorum delivery limit:** broker dead-letters or drops per configuration.
- **Unroutable publish:** message enters no queue if bindings miss.
- **Unsafe DLX forwarding:** dead-lettering is an internal publish; some setups do **not** guarantee zero message loss en route to a DLQ.

Therefore **"work queue hit 0" never proves 100% of business events succeeded**. Reconcile using event IDs, outbox rows, and DB state—not queue counts alone.

## 6. Scenario A — Broker Disconnects or Node Restarts

### Symptoms

- Producers hit `AmqpConnectException`, timeouts, closed channels/connections, or missing publisher confirms.
- `@RabbitListener` loses consumers and logs connection recovery.
- Queue `ready` climbs; `unacked` flips back to `ready` once the broker detects closed client connections.

### Safe Actions

1. **Identify root cause:** node down, DNS/TLS/auth, network partition, full disk, memory alarm, or misconfigured URI/vhost.
2. Inspect cluster/node and quorum health **before mass-restarting**. For quorum queues, prioritize restoring quorum/leadership; restarting multiple nodes simultaneously degrades availability.
3. Verify broker/vhost and topology remain intact; never delete queues just because an app logs `PRECONDITION_FAILED`.
4. Once broker/cluster stabilizes, confirm Spring AMQP re-establishes connections and listener containers re-register consumers.
5. If `RabbitAdmin` manages topology, confirm `Declarable` beans redeclare **where appropriate**; never assume unmanaged queues/arguments auto-regenerate.
6. Re-verify `publisher confirms` and `mandatory returns` with a uniquely identified test message before broadly replaying outbox/DLQ.
7. Resume outbox workers rate-limited, watching backlog, unknown outcomes, and redeliveries; never equate "connected" with "reconciled."

**Spring AMQP vs. RabbitMQ Java Client:** Spring's `CachingConnectionFactory` and listener containers manage connection/channel recovery, and `RabbitAdmin` redeclares eligible `Declarable` beans after reconnects. Spring **does not rely on the raw RabbitMQ Java Client's automatic recovery**; by default Spring disables Java Client auto-recovery to avoid conflicts. Never enable both hoping to "recover twice as fast."

### Verification Criteria

- Broker alarms/leaders/quorum healthy; fresh connections stable.
- Live consumer counts match expectations per broker/vhost/queue.
- Test publish to target exchange confirms and **routes to the intended queue**.
- Ack/business completion rates return above 0; backlog trends downward when ingress is throttled.
- Outbox `UNKNOWN`/`PENDING` rows resolve per reconciliation rules; DB shows zero duplicate side effects.

**Do not:** restart the entire cluster, delete queues for `RabbitAdmin` to recreate, or arbitrarily point traffic at another broker without a replication/migration plan.

## 7. Scenario B — Publishers `blocked` by Memory/Disk Alarms

RabbitMQ protects nodes exceeding memory watermarks or falling below disk thresholds by **blocking publishing connections**. In a cluster, an alarm on one node can block publishers across other nodes. **Consumer-only connections** typically continue receiving and acking to drain backlogs.

### Symptoms

```text
Publisher: timeouts / slow or missing confirms
Broker: memory alarm or disk alarm
Connections: "blocked" / "blocking"
Queue: ready count and disk/memory usage may rise
Consumer: can still keep draining
```

### Runbook

1. Use `rabbitmq-diagnostics alarms`, node metrics, free disk, memory breakdowns, and queue stats to confirm a **genuine alarm** rather than app latency.
2. **Throttle or pause ingress** to publishers; ensure requests persist durably in an outbox or return explicit rejections.
3. Keep consumers running if safe; locate the queue driving backlog, DB faults, retry storms, or storage/replication bottlenecks.
4. Free resources via approved steps: recover DB, expand disk controllably, shed traffic, fix retry loops. **Never purge queues** for "quick relief" without reconciliation.
5. Wait for alarms to clear and publishing connections to unblock; watch confirms/returns and outstanding publishes.
6. Restart outbox dispatchers gradually, measuring drain rates and keeping outbox age within SLO.

**Note:** When a broker blocks publishers, timeouts do not prove messages were lost; the broker may have received a publish whose confirm dropped or arrived late. Unconfirmed outbox records stay **`UNKNOWN`** until proven otherwise. Retries must preserve `eventId` and rely on consumer idempotency.

## 8. Scenario C — Consumers Stopped, Hung, or DB Unresponsive

### Distinguish Three States

| State | Signal | Intervention |
|---|---|---|
| **Consumers absent** | `consumers=0`, ready rises. | Check app startup, listener beans, queue/vhost, credentials, container recovery. |
| **Consumers holding deliveries without acking** | High unacked, `ack≈0`, high thread/DB latency. | Inspect thread dumps, DB pools, transaction locks, timeouts, manual acks. |
| **Consumers failing continuously** | Redeliveries/rejects/DLQ climb; repeated exceptions. | Stop hot requeue loops, fix root cause, classify retries vs. poison messages. |

### Runbook for `@RabbitListener`

1. Confirm the exact queue and **`containerFactory`** on `@RabbitListener`, especially in multi-broker apps.
2. Check ack mode: `AUTO`, `MANUAL`, or `NONE`. For `MANUAL`, trace delivery tags/channels and code paths skipping `basicAck`/`basicNack`.
3. Inspect downstream: DB connection pool, slow queries, locks, HTTP timeouts, CPU/GC/thread pools. **Never blindly scale consumers** while the DB is already saturated.
4. For poison messages, apply retry budgets + DLQ per policy; for transient errors, use backoff/delayed retries instead of immediate `requeue=true` loops.
5. When rolling-restarting consumers, verify **unacked deliveries requeue** on channel/connection close and surviving consumers pick them up; trace event IDs to verify idempotency.
6. Raise concurrency/prefetch only after root health recovers; monitor DB load, unacked counts, redeliveries, business throughput, and ordering.

**Key insight:** Consumer acks are not atomic with DB transactions. A message can **commit to the DB and lose its ack**, causing broker redelivery. This is expected under at-least-once delivery; block duplicate effects via unique `eventId`/idempotency—never by disabling acks or purging messages.

### Controlled Rolling Restart

```text
1. Select one instance/consumer to drain
2. Stop accepting new deliveries via graceful shutdown
3. Wait for in-flight work/acks within a realistic timeout
4. Log any deliveries still unacked at timeout
5. Let the broker redeliver upon channel closure
6. Monitor redeliveries, DB duplicate suppression, ready/unacked
7. Move to the next instance only once stable
```

Never kill all consumers simultaneously unless containment requires it; doing so triggers a redelivery storm and slows recovery.

## 9. Scenario D — Wrong Topology, Permissions, or Unrouted Messages

Symptoms easily mistaken for a broker outage:

- `ACCESS_REFUSED`: app user lacks required permissions; producers need **write on exchanges**, consumers need **read on queues**, `RabbitAdmin` needs configure/write/read per operation.
- `NOT_FOUND` on declare/consume/passive declare: missing queue or wrong vhost.
- `PRECONDITION_FAILED - inequivalent arg`: queue already exists with incompatible type/DLX/TTL/durability.
- Publisher confirm ACK yet consumers see nothing: broker processed the exchange publish, yet routing keys/bindings failed to reach the intended queue; inspect publisher returns/mandatory.

### Runbook

1. Compare **approved topology manifests** against live exchanges/queues/bindings/arguments and user permissions.
2. Check recent release/config edits; never apply altered queue arguments directly onto an existing queue without a migration plan.
3. If resources are missing, use IaC/`RabbitAdmin` with an authorized **topology provisioner**; never grant `.*` to runtime apps as a quick fix.
4. When identically named queues exist across vhosts/brokers, verify `ConnectionFactory` targets; routing factories do not sync topology across brokers.
5. Publish a uniquely identified **canary event**; trace confirm/return, queue ingress, consumer commit, and ack.
6. Reconcile publishes from before the canary: accepted requests that never routed must be recovered from **durable sources**, never assumed to exist on the broker.

**Do not:** swap production queue types or DLX by deleting and recreating queues; doing so loses messages and disrupts co-consumers.

## 10. Scenario E — Growing DLQ, Poison Messages, and Retry Storms

A DLQ is usually a **symptom** of another fault: incompatible schemas, missing fields, DB constraints, missing permissions, or exhausted retry budgets. Dead-lettering triggers via reject/nack `requeue=false`, message TTL, queue length limits, or quorum delivery limits depending on queue type.

### 10.1. DLQ Triage Procedure

1. **Measure** DLQ depth, growth rate, oldest message age, and matching listener error codes.
2. **Group** by `eventType`, `schemaVersion`, exception category, source queue, and `x-death.reason`; never sample one message and assume all share the same cause.
3. **Inspect source:** active listener versions, DLX/bindings, retry policies, TTLs, queue types (classic/quorum).
4. **Check prior DB commits** by matching `eventId` against `processed_events`/business state; never replay events that already produced valid side effects.
5. Fix root cause (code/config/data migration) and test in staging with scrubbed payloads.
6. Only after approval, **re-drive in small batches**, watching confirms/returns, acks, errors/DLQ, and duplicates.
7. Halt immediately if the DLQ grows again or a message class fails repeatedly; return to classification.

### 10.2. Reading the `x-death` Header Correctly

RabbitMQ records dead-letter history by `queue` and `reason` in the `x-death` header (AMQP 0-9-1), with reasons like `rejected`, `expired`, `maxlen`, or `delivery_limit`. Helpful for diagnostics, yet note:

- A message can traverse **multiple queues**, with dead-letter entries aggregated per `{queue, reason}` pair.
- `redelivered` does not count business-level retry attempts.
- `x-death` is not the sole authority on **allowed replay count**; enforce an application-level retry budget/ledger.
- Messages may have passed through an intermediate retry queue before landing in the terminal DLQ.

### 10.3. DLX Is Not an Absolute Guarantee

Dead-lettering is an internal broker republish. Under traditional at-most-once dead-lettering, messages can fail to reach the target if the target is unavailable without internal confirms. **Quorum queues** support **at-least-once dead-lettering** when policy/topology preconditions hold, introducing extra overhead, limits, and potential target duplicates. **Never assume every DLQ is lossless** merely because queues are durable.

If the DLQ link comes from a policy and an operator plans to change `dead-letter-strategy`, assess impact on unsettled messages mid-transition; some policy edits can drop in-flight dead-lettered messages. Keep settings frozen during an incident until evaluated.

### 10.4. Never Use `purge` to "Fix" a DLQ

`purge` deletes ready messages in a queue and destroys incident evidence; it never fixes poison payloads. A DLQ dashboard dropping to 0 after a purge **does not** prove data was processed.

## 11. Reconciliation: Determining Which Events Actually Need Recovery

### 11.1. Three Distinct Sources of Truth

Never rely on queue depth alone:

1. **Business acceptance source:** committed orders or outbox events (the app returned accepted/success per contract).
2. **Processing source:** `processed_events` markers and committed consumer business state.
3. **Transport source:** publisher confirms/returns, broker queues/DLQs, retry logs, and outbox dispatcher state.

Define the **commitment boundary** clearly. If an API returns success before writing a durable outbox row, even the outbox cannot recover every request; inspect HTTP gateway logs/upstream records or have clients retry via idempotency keys.

### 11.2. Minimal Event-ID Ledger

PostgreSQL example:

```sql
CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_id VARCHAR(80) NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    exchange_name VARCHAR(128) NOT NULL,
    routing_key VARCHAR(128) NOT NULL,
    payload JSONB NOT NULL,
    state VARCHAR(20) NOT NULL
       CHECK (state IN ('PENDING', 'SENDING', 'CONFIRMED', 'UNKNOWN')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    confirmed_at TIMESTAMPTZ,
    last_error TEXT
);

CREATE TABLE processed_events (
    consumer_name VARCHAR(80) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

`outbox_events` must be inserted in the **same DB transaction** as the business request it represents. `processed_events` must be inserted in the **same transaction** as the consumer's business update. `CONFIRMED` only means the broker confirmed the publish per contract—it does not replace `processed_events`. `UNKNOWN` marks events whose broker receipt remains uncertain.

Production tables also need `attempt_count`, `next_attempt_at`, `lease_owner`, `lease_until`, `broker_key` (if multi-broker), `payload_hash`, `schema_version`, `trace_id`, and an audit trail. These prevent concurrent dispatchers from double-sending, support controlled retries, and prove recovery.

### 11.3. SQL Reconciliation — From Committed Outbox Rows

Suppose a logical consumer group is `orders-projection-v1` and the incident spans a clear UTC window:

```sql
-- Example bounds: half-open [start, end) avoids double-counting boundaries.
-- Replace UTC timestamps for your real incident; never copy blindly to production.
WITH accepted AS (
    SELECT event_id, created_at, state
    FROM outbox_events
    WHERE created_at >= TIMESTAMPTZ '2026-11-25 10:00:00+00'
      AND created_at <  TIMESTAMPTZ '2026-11-25 11:00:00+00'
)
SELECT a.event_id, a.created_at, a.state,
       CASE WHEN p.event_id IS NULL
            THEN 'NOT_MARKED_PROCESSED'
            ELSE 'PROCESSED'
       END AS processing_status
FROM accepted a
LEFT JOIN processed_events p
       ON p.event_id = a.event_id
      AND p.consumer_name = 'orders-projection-v1'
ORDER BY a.created_at, a.event_id;
```

Interpret results carefully:

- `CONFIRMED + PROCESSED`: broker confirmed publish and consumer committed; still verify business state if anomalies are suspected.
- `CONFIRMED + NOT_MARKED_PROCESSED`: **do not** jump to "lost"; the message may sit in ready, unacked, retry queue, DLQ, or mid-processing.
- `PENDING/UNKNOWN + PROCESSED`: consumer already committed even though producer missed the confirm; **do not replay into duplicate side effects**.
- `PENDING/UNKNOWN + NOT_MARKED_PROCESSED`: candidates to investigate and controllably retry—not automatically lost.

`created_at` filters by **acceptance time**, yet messages may publish late or process later. Add a **grace period** for in-flight/retry work during incident audits and separate `event_id` identity from processing timestamps.

### 11.4. Quantifying Gap Scope

```sql
WITH scoped AS (
    SELECT o.event_id, o.state
    FROM outbox_events o
    WHERE o.created_at >= TIMESTAMPTZ '2026-11-25 10:00:00+00'
      AND o.created_at <  TIMESTAMPTZ '2026-11-25 11:00:00+00'
)
SELECT s.state,
       COUNT(*) AS accepted_events,
       COUNT(p.event_id) AS processed_events,
       COUNT(*) - COUNT(p.event_id) AS not_marked_processed
FROM scoped s
LEFT JOIN processed_events p
       ON p.consumer_name = 'orders-projection-v1'
      AND p.event_id = s.event_id
GROUP BY s.state
ORDER BY s.state;
```

This yields a **candidate set**, not a count of "lost messages." Combine broker/queue states, retries/DLQ, task states, and before/after business records to confirm real faults. When multiple consumer groups read one event (billing, analytics, notification...), reconcile **each group independently**.

### 11.5. Reconcile Business State, Not Just Markers

A marker proves the consumer recorded completion, yet older buggy code could have misapplied logic. For `OrderCreated`, also verify:

- Does `orders` hold the right `orderId`, status, amount, and currency?
- Does the target projection hold the right version?
- Do external side effects (payments/emails) show matching idempotency keys or provider ledger rows?
- For out-of-order events, did version/sequence checks apply properly?

**End-to-end exactly-once** is not guaranteed by RabbitMQ acks, publisher confirms, or isolated DB transactions. Recovery rests on **at-least-once + idempotency + reconciliation**, plus compensating actions if side effects misfired.

## 12. Publisher States and "Unknown Outcomes"

### 12.1. Why a Lost Confirm Does Not Mean a Failed Publish

Scenario:

```mermaid
sequenceDiagram
    participant O as Outbox worker
    participant B as RabbitMQ
    participant C as Consumer
    O->>B: basic.publish(eventId=E1)
    B->>C: deliver E1
    B--xO: publisher confirm lost to network
    C->>C: DB commits event E1
    C->>B: basic.ack
    Note over O,B: Outbox remains UNKNOWN even though consumer processed it
    O->>B: retry E1 (when needed)
    B->>C: deliver E1 again
    C->>C: Idempotent: skips second side effect
```

In RabbitMQ, publisher confirms and consumer acknowledgments are **independent**. The broker may receive and route a message while the producer misses its confirm; duplicate deliveries upon reconnect/retry are completely normal.

### 12.2. Outbox State Handling Rules

| State | Safe Action | Do Not Infer |
|---|---|---|
| `PENDING` | Eligible to send under worker/lease/retry budgets. | Does not guarantee zero prior sends if state updates lagged. |
| `SENDING` | On lease expiry, check prior outcome; transition to `UNKNOWN` if uncertain. | Never allow two dispatchers to publish concurrently unchecked. |
| `CONFIRMED` | Never blindly republish just because consumer lacks a marker; check queues/DLQ/retries first. | Does not mean business logic ran. |
| `UNKNOWN` | Check markers/queues/logs; if retrying, **keep `eventId` unchanged** with idempotent downstream. | Never treat a timeout as a definite NACK. |

**Publisher return + mandatory:** a confirm ACK does not prove queue routing if no binding matched. When contracts require routing, enable `mandatory` and inspect `ReturnedMessage`; never mark a returned event successful just because confirm ACK arrived.

### 12.3. Bounded Dispatcher Pseudocode

```text
foreach outbox candidate from database with durable lease:
    if eventId already COMPLETED by intended consumer:
        mark reconciliation record, do not emit side effect again
        continue

    resolve immutable target broker/exchange/routingKey from event record
    publish with correlated confirm + mandatory returns

    if returned or confirm NACK:
        record failure, backoff, investigate topology
    else if confirm ACK and no return:
        mark CONFIRMED (broker stage only)
    else if timeout/connection lost:
        mark UNKNOWN, keep payload and eventId for replay

    always bound in-flight and retry rate
```

Never let client-supplied message headers pick brokers or tenants. In multi-broker setups, store the verified broker key in the outbox and retry against **the original target**; change targets only via an approved migration/failover plan.

## 13. Safe DLQ Re-Drive: Never Create a Second Loop

**Re-driving** means controllably reading failed messages and **republishing** them down a valid path. It does **not** mean deleting the DLQ or blindly copying queue-to-queue.

### 13.1. Prerequisites

Before replaying:

1. **Root cause is fixed** (schema migration, DB, permissions, service bug) with regression tests.
2. You have an explicit **list of `eventId`s** in scope—never replay every message merely because they share a queue.
3. Already-succeeded messages are identified to filter duplicates via idempotency/unique constraints.
4. Target exchange/routing key is verified via canary and publisher confirms/returns.
5. Source DLQ messages are preserved until destination acceptance is proven; never ack early.
6. **Batch size, rate, retry budget**, execution window, owner, and kill switch are defined.
7. Dashboards track `DLQ depth, work ready/unacked, error rate, business completed`.

### 13.2. Small-Batch Re-Drive Algorithm

```text
Re-drive job is DISABLED by default; starts only on IC approval

For each selected DLQ message (manual acknowledgment):
  extract trusted eventId; verify payload/schema and target tenant
  query processed_events + business state
  if already processed:
      record DUPLICATE_SKIPPED in audit
      handle source DLQ message per approved policy
  else:
      build fresh publish with original immutable eventId
      publish to approved exchange/routing key
      await publisher confirm AND verify no mandatory return
      if confirmed+routed:
          ack ORIGINAL DLQ delivery on its own channel
          write reconciliation audit row
      else:
          keep source DLQ message for later investigation
          STOP/PAUSE job; never hot-requeue forever

After every batch:
  check new DLQ/retry rate, consumer business success, duplicate counts
  continue only while all guardrails pass
```

**Non-atomic window:** republishing can succeed while the process crashes **before acking the source DLQ**. On restart, the source message redelivers. Thus replays carry **at-least-once semantics** and must keep event IDs and idempotency intact. Never claim "exactly once" just because you waited for publisher confirms.

### 13.3. Never Build an Auto-Retry Loop on Schema Errors

Never attach a DLQ listener that immediately consumes and republishes back to the work queue whenever a message arrives. A poison message will spin endlessly (`work → DLQ → work`) without fixing anything. Safer design:

- Keep re-drive workers **disabled by default**, enabled only per incident/job ID.
- Allow filtering by **specific `eventId` sets**, never "ALL."
- Cap re-drive attempts **per `eventId`**, not merely counting `redelivered`.
- Maintain a **parking/terminal queue** or `UNRECOVERABLE` status once budgets exhaust.
- Never auto-delete source DLQ messages while destination confirmation is uncertain.

**Distinguish replay from compensation:** if an event already triggered an erroneous side effect (double charge, duplicate email), re-driving cannot undo it. Execute an audited compensating action approved by the business owner.

## 14. Spring AMQP: Observable Recovery Configuration

### 14.1. Producer: Confirms and Returns

```yaml
# Spring Boot example; manage environment secrets via a secret manager.
spring:
  rabbitmq:
    host: rabbitmq.internal
    port: 5672
    virtual-host: /orders
    username: orders-publisher
    password: ${RABBITMQ_PUBLISHER_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

`publisher-confirm-type=correlated` attaches correlation IDs to track per-message futures/callbacks; `publisher-returns=true` + `mandatory=true` catches unroutable publishes. **Never log sensitive payloads inside return/confirm callbacks.**

Example using `CorrelationData`:

```java
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

// template is injected; eventId is durably persisted in the outbox.
CorrelationData correlation = new CorrelationData(eventId);
template.convertAndSend(
        "orders.events", "orders.created", payload, correlation);

// Simplified example; production uses async dispatchers, timeouts,
// durable state machines, and avoids blocking request threads long-term.
CorrelationData.Confirm confirm =
        correlation.getFuture().get(10, TimeUnit.SECONDS);

if (!confirm.isAck() || correlation.getReturned() != null) {
    // Mark failure or needs-investigation; NEVER mark processed.
} else {
    // Publish confirmed+routed per config; NOT equivalent to consumer DB commit.
}
```

If `get(...)` times out or disconnects, treat as **`UNKNOWN`**, not `definitely not published`. When queues are missing, exchanges are wrong, or policies change, compare publisher confirms against returns/routing. When using `RabbitTemplate` inside channel-bound transactions, understand confirm timing and transaction lifecycles—and never copy blocking calls into a listener thread awaiting ack.

### 14.2. Consumer: Ack After DB Commit, Idempotency

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersConsumer {
    private final OrderProjectionService service;

    public OrdersConsumer(OrderProjectionService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.work")
    public void handle(OrderCreatedEvent event) {
        service.applyIdempotently(event); // transaction committed on return
        // AUTO acknowledgment is sent by the listener container upon success.
    }
}
```

`OrderCreatedEvent` is an illustrative payload type requiring a matching message converter and schema. `OrderProjectionService` must run `@Transactional` via a Spring bean/proxy called from the listener, committing `processed_events` and business state **in the same DB transaction**.

Never fire-and-forget downstream API calls and return from the listener; the container can ack before downstream work finishes. With `MANUAL` mode, call `basicAck` on the **exact channel and delivery tag** only after protected transactions/side effects complete.

### 14.3. Listener Container and Queue Recovery

Reference configuration:

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RecoveryListenerConfig {
    @Bean("ordersListenerFactory")
    SimpleRabbitListenerContainerFactory ordersListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(6);
        factory.setPrefetchCount(20);
        factory.setMissingQueuesFatal(true);
        return factory;
    }
}
```

With `@RabbitListener(containerFactory="ordersListenerFactory")`, the listener uses this factory. `missingQueuesFatal=true` (default in many setups) fails loudly when mandatory queues vanish, though it can halt startup/containers if a queue is absent. `false` lets recovery loops retry with backoff when queues are temporarily absent; **never use it to mask prolonged broken topology**. Choose per environment and alerting, checking exact semantics for your container type and Spring AMQP version.

When **IaC/provisioners** manage topology and runtime apps lack `configure` permissions, never expect runtime `RabbitAdmin` to recreate missing queues after a crash. When a queue is genuinely lost, handle **data loss and migration** before recreating it.

## 15. Evaluating Recovery: Set-Based Reconciliation Instead of Raw Totals

### 15.1. Per-Event Outcome Matrix

| Evidence | Conclusion | Required Action |
|---|---|---|
| Outbox committed + consumer marker + valid business state | Event processed cleanly. | Do not replay; preserve audit and monitor consistency. |
| Outbox confirmed + no marker + work ready | Event waiting; not lost. | Restore consumers and wait within SLA. |
| Outbox confirmed + no marker + work unacked | Likely processing or hung. | Measure latency/channels; never manually ack/purge. |
| Outbox confirmed + no marker + in DLQ | Failed with recorded reason. | Triage DLQ, fix root cause, re-drive with approval. |
| Outbox `UNKNOWN` + marker/business state exists | Old publish arrived and processed. | Record reconciled; do not repeat side effects. |
| Outbox `UNKNOWN` + no marker/broker evidence | Insufficient proof of processing. | Idempotently retry to original target; watch confirms. |
| API returned accepted yet **no outbox row** | Acceptance contract likely violated. | Audit upstream logs; restore from origin or compensate. |
| Conflicting duplicate markers/business state | Likely idempotency bug or race condition. | Halt replays; inspect transactions and unique constraints. |

**Note:** A processed and acked message **no longer sits in the queue**. You cannot inspect current queue state to prove a message never existed. You need logs, outbox rows, DB markers, and audits.

### 15.2. Cohort Reconciliation Formula

For a logical consumer group and accepted-event window, define sets:

- `A`: **durably accepted** event IDs.
- `P`: event IDs with valid committed consumer business side effects.
- `I`: event IDs **validly in-flight** (ready/unacked/retry within SLA deadlines).
- `F`: event IDs in recorded failure states (DLQ/parking/`UNRECOVERABLE`) **with** a remediation plan.
- `E`: event IDs handled via **approved** compensation or exclusion with clear audit trails.

Target invariant:

\[
A \subseteq P \cup I \cup F \cup E
\]

This models **accountability**, not a broker-provided equation. Once an incident ends and cohort waiting windows elapse, **every event in `A` must sit in an explained terminal state**: cleanly completed, failed with a remediation/compensation decision, or approved exclusion. Never leave `UNKNOWN` buckets without an owner and next action.

**Never compare raw totals alone:** `1,000 accepted` and `1,000 processed` can still hide **one dropped event plus one double-processed event** unless you join by event ID.

### 15.3. Pre-Closure Status Queries

```sql
SELECT state, COUNT(*) AS events,
       MIN(created_at) AS oldest_created_at
FROM outbox_events
GROUP BY state
ORDER BY state;

SELECT consumer_name,
       COUNT(*) AS unique_committed_events,
       MAX(processed_at) AS last_processed_at
FROM processed_events
GROUP BY consumer_name
ORDER BY consumer_name;
```

These track trends, **not complete reconciliation**; still join by `event_id` and inspect cohorts, broker queues, and DLQs.

## 16. Phased Traffic Recovery

### Phase 0 — Freeze and Protect Data

- Restrict unapproved topology/policy changes and replays.
- Preserve snapshots, logs, and outbox state; identify authoritative sources.
- If pausing producers, pause only **broker dispatch** while keeping request persistence durable; never return API success while messages sit only in RAM.

### Phase 1 — Restore Infrastructure

- Broker/cluster free of critical alarms; quorum/leaders and network/TLS/auth healthy.
- Topology and permissions valid; zero declare/consume errors.
- Canary producer confirms and routes; canary listener commits DB and acks.

### Phase 2 — Open Consumers and Drain

- Start consumer groups at planned concurrency.
- Monitor `messages_ready`, `messages_unacknowledged`, ack rates, redeliveries, DB pools, and DLQ.
- Throttle ingress if needed to let queues drain; keep retry/DLQ budgets steady.

### Phase 3 — Ramp Producers/Outbox Incrementally

Example:

```text
10% traffic / 5 min
  -> check health + confirms + consumer commits + backlog
25% traffic / 5 min
  -> check health + DLQ + DB + duplicates
50% traffic / 5 min
  -> check p95/p99 latency, alarms, outbox age
100% traffic once IC approves and SLOs hold
```

Percentages and durations are **examples**—size to real capacity and blast radius. When a large backlog remains, jumping producers straight to 100% can drag recovery out for hours.

### Phase 4 — Reconcile and Close Incident

Close only when:

1. Zero service-impacting alarms or connection instability remain.
2. Zero **`UNKNOWN` or missing-business-state cohorts lack classification and an owner**.
3. Outbox lag/queue backlog is within recovery SLOs or under an approved monitoring plan.
4. DLQ/retry loops are calm; poison messages are isolated with remediation owners.
5. Canaries and sampled live events reconcile end-to-end.
6. Timeline, evidence, config changes, and approvals are archived.

**Never close solely because `queue depth=0`.** Misrouted messages, TTL drops, or purged DLQs also yield depth 0.

## 17. Operational Do's and Don'ts Checklist

| Situation | Do | Avoid |
|---|---|---|
| Broker down | Check alarms, quorum, network, and restore in order. | Mass-restarting every node without checking quorum. |
| Publisher timeout | Record `UNKNOWN`, keep `eventId`, retry idempotently within bounds. | Marking "definitely unsent" and minting a fresh event ID. |
| High unacked | Inspect threads/DB/acks; drain gracefully. | Calling `purge` thinking all messages are sitting idle. |
| Ready climbing | Find bottleneck; throttle ingress or scale consumers controllably. | Adding consumers onto an already saturated DB. |
| Growing DLQ | Group by cause, fix root bug, re-drive in small batches. | Replaying the whole DLQ without checking side effects. |
| Bad binding | Provision via IaC/authorized admin and run a canary. | Granting full configure/write/read to producers as a quick fix. |
| Confirm ACK yet queue empty | Check mandatory returns, topology, vhost, routing keys. | Declaring "processed" based on publish confirms. |
| Missing DB data post-incident | Reconcile `eventId`s against durable accepted sources. | Relying solely on raw publish/ack totals. |
| Committed event redelivers | Verify idempotency marker; block repeat side effects. | Deleting messages unaudited or disabling acks. |
| DLX target unavailable | Verify dead-letter strategy and target health. | Assuming DLX can never drop messages. |

## 18. Pre-Production Recovery Drills

Runbooks must be **validated in staging/test against a real broker**. Minimum drill suite:

### 18.1. Disconnect While Publisher Awaits Confirm

1. Emit an outbox event with a known `eventId` and record state.
2. Sever the connection controllably mid-publish/confirm.
3. Observe some events landing in `UNKNOWN`.
4. Restore the broker and retry with the **same `eventId`**.
5. Verify consumer idempotency: business side effect occurs once despite multiple deliveries.

### 18.2. Consumer Commits DB Then Loses Ack

1. Let a listener commit its DB transaction.
2. Drop the channel before the broker receives the consumer ack.
3. Let the broker redeliver the message.
4. Confirm `processed_events` blocks a second side effect.

### 18.3. Poison Message to DLQ and Re-Drive

1. Send a malformed message so it lands in the DLQ.
2. Capture `x-death`, failure cause, and event ID; deploy the parser/schema fix to staging.
3. Re-drive 1–5 approved scoped events preserving original event IDs.
4. Verify publish confirm+route, timely source DLQ ack, and target DB state.
5. Deliberately drop the connection between "confirmed republish" and "source DLQ ack": confirm duplicate replays remain safe.

### 18.4. Broker Resource Alarms / Backlog

1. Strictly in isolated staging, simulate a slow downstream or resource limit with a rollback plan.
2. Observe `flow`/`blocked` connections and publisher in-flight/unknown counts.
3. Throttle producers while consumers drain.
4. Recover and ramp traffic in phases, measuring time back to SLO.

**Drill PASS criteria:** zero unexplained lost accepted events, zero duplicate side effects, end-to-end canary PASS, backlog/DLQ assigned owners, and recovery within defined thresholds. Never test solely whether a service process restarts itself.

## 19. Incident Report and Postmortem Template

```text
INCIDENT ID: INC-YYYYMMDD-NNN
SEVERITY: ...
SYSTEM / ENVIRONMENT / CLUSTER / VHOST: ...
START (UTC): ...
DETECTION (UTC): ...
MITIGATED (UTC): ...
RECOVERED (UTC): ...

USER IMPACT:
  Delayed/failed requests count:
  Affected SLO/RTO/RPO:

EVIDENCE:
  RabbitMQ alarms, queue ready/unacked, DLQ:
  Publisher confirm/return, outbox oldest age:
  Consumer ack/redelivery, DB errors:
  Logs/metrics/traces archived at:

ROOT CAUSE / CONTRIBUTING FACTORS:
  ...

ACTIONS / OWNERS / APPROVALS:
  ...

RECONCILIATION:
  Accepted events (cohort): ...
  Processed unique IDs: ...
  Pending/in-flight: ...
  DLQ/parking/compensated: ...
  Unknown/unexplained IDs: ...
  Final business state validated by: ...

GO/NO-GO:
  Canary confirmed+routed+committed+acked: PASS/FAIL
  No unexplained loss/duplicate: PASS/FAIL
  Backlog and latency within SLO: PASS/FAIL
  DLQ/retry stable: PASS/FAIL

FOLLOW-UP:
  Fix owner / deadline / regression test / runbook update:
```

### Questions Every Postmortem Must Answer

- Why didn't alerts fire sooner? Were dashboards watching only queue depth while ignoring outbox/DB?
- Why didn't publishers distinguish `CONFIRMED` from `UNKNOWN`? Were correlation data or returns missing?
- Did consumers ack before DB commit or suffer duplicate side effects from missing idempotency?
- Who holds authority over topology, DLX policies, and DLQ replays, and is there an audit trail?
- Did any manual step destroy evidence or extend downtime?
- What tests must be added: reconnects, missing queues, blocked publishers, poison DLQs, or fail-after-confirm replays?
- How can we cut **MTTD** (time to detect), **MTTR** (time to recover), and **time to reconcile** via controlled alerts, runbooks, and automation?

## 20. Self-Check Questions

1. Why doesn't a restarted RabbitMQ broker mean the incident is resolved?
2. Does a publisher confirm timeout prove the message never reached the broker?
3. A consumer committed to DB before losing its connection prior to ack. Can the message redeliver, and how do you prevent double side effects?
4. Why doesn't `messages_ready=0` prove all events succeeded?
5. What approvals and evidence are required before replaying a DLQ?
6. For `CONFIRMED` events lacking a `processed_events` marker, why shouldn't you republish immediately?
7. Why must reconciliation join by `eventId` sets rather than checking `accepted = processed` totals?
8. Why must retrying an outbox event keep the exact same `eventId` and broker target?
9. If a RabbitMQ memory/disk alarm blocks publishers, should you raise watermarks or purge queues immediately?
10. How does transient `flow` differ from publisher `blocked` caused by a resource alarm?
11. To safely move a DLQ message back to the work queue, when should you ack the source DLQ delivery?
12. Post-incident, what criteria verify a cohort can be closed with zero forgotten events?

**Suggested Answers:** (1) outbox, ready/unacked queues, DLQ, and business DB still remain; (2) no, the outcome may be unknown; (3) yes, use an idempotent consumer and transaction; (4) messages may be unacked, in DLQ, unroutable, expired by TTL, or dropped; (5) fixed root cause, event ID scope, idempotency, confirms/returns, approvals, and guardrails; (6) message may still sit in ready/unacked/retry/DLQ—reconcile first; (7) identical totals can mask one lost event and one double-processed event; (8) preserves identity, partitioning/permissions, and deduplication; (9) no, diagnose the root cause and shed load; (10) `flow` is transient throttling while `blocked` protects against breached resource watermarks; (11) after confirmed, non-returned republish—still keep idempotency if source ack fails; (12) every accepted event holds a terminal outcome or an assigned, evidenced pending/failure decision.

## 21. Summary

A **post-incident recovery and reconciliation runbook** in Spring AMQP goes far beyond restarting RabbitMQ or applications. A rigorous workflow must:

1. **Preserve evidence and contain scope** across producers, broker, topology, consumers, retries/DLQ, and databases.
2. **Safely restore** connections, quorum, listeners, producers, backpressure, and routing without dropping queues or triggering retry storms.
3. **Reconcile by event ID** across durable acceptance sources, publisher confirms/returns, queues/retries/DLQs, and DB transactions.
4. **Replay controllably** using immutable event IDs, publisher confirms, idempotent consumers, and audit trails.
5. **Reopen traffic in phases** gated on canaries, backlog, latency, DLQs, and operational sign-off.
6. **Run postmortems** to sharpen alerts, fault-injection tests, and runbooks before the next incident.

In reliable asynchronous systems, "zero connection errors" is only a **technical recovery signal**—"every accepted request has an accounted-for business outcome" is **full recovery**.

## References

- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): delivery guarantees, publisher confirms, retries after connection failures, and duplicate potential.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basic.ack`/`basic.nack`, consumer redelivery, publisher confirms, and unknown outcomes.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): `blocked`/`blocking`, consumer behavior under resource alarms, and publisher protection.
- [RabbitMQ — Flow Control](https://www.rabbitmq.com/docs/flow-control): transient flow control and the meaning of connection state `flow`.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): DLX, `x-death`, dead-letter causes, and safety limits when republishing.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): leaders/quorum, delivery limits, and conditional at-least-once dead-lettering.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): ready/unacked queues, publish/deliver/ack rates, broker node/connection metrics.
- [RabbitMQ — rabbitmqctl Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `list_queues`, `list_connections`, `list_bindings`, and permissions.
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, recovery, and `RabbitAdmin` redeclaration.
- [Spring AMQP — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `missingQueuesFatal`, recovery backoff, acknowledgments, and consumer lifecycle.
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `RabbitTemplate`, `CorrelationData`, `mandatory`, and returns.
