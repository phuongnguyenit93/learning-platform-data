# Retention, Replay, and Pipeline Recovery on Alibaba Cloud

## 1. Context: Consumer Offline for 36 Hours, Backlog Rising, and Data Expiring

An Orders service running on Spring Boot and ACK stores orders and payments in RDS/PolarDB and publishes `OrderPaid` events to update loyalty points, send emails, and sync reports. A buggy deployment stops the loyalty consumer from Friday night through Sunday morning while producers keep writing to the broker. Once fixed, two questions emerge:

1. **Are the messages still in the broker?** If retention is 24 hours, events from 36 hours ago may already be purged; moving consumer offsets cannot resurrect expired bytes.
2. **If re-read, will business side effects run twice?** Messages processed earlier without ACKs/commits can redeliver; re-invoking loyalty awards, payments, or emails without idempotency causes real damage.

A runbook saying merely "restart Pods and reset offsets to earliest" is **unsafe**. You must evaluate **retention windows, current progress, missing intervals, replayability, destination state, event order, and catch-up drain speed**.

Within the **Messaging and Event Processing** chapter of **CLOUD_PROVIDERS_ALIBABA**, this lesson centers on **ApsaraMQ for RocketMQ 5.x**, contrasting **ApsaraMQ for Kafka**, **Simple Message Queue (SMQ, formerly MNS)**, and **EventBridge**. Concepts connect to VPC, ECS/ACK/Function Compute, RDS/PolarDB, OSS, RAM, monitoring, and cost controls. Examples use synthetic data and never replace edition- or Region-specific documentation for live accounts.

### 1.1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **message retention, offset retention, visibility timeouts, ACKs/commits, retries, DLQs, replays, redrives, backfills, and disaster recovery**.
2. Determine the **earliest readable point**, backlog depth, oldest message age, and data-loss exposure prior to triggering replays.
3. Execute controlled **RocketMQ 5.x timestamp or latest progress resets**, accounting for delayed and waiting-retry limitations.
4. Explain Kafka **log offsets**, group committed offsets, timestamp/partition resets, and dual retention lifecycles.
5. Understand why **SMQ queues cannot rewind past `DeleteMessage`**, requiring external ledgers, OSS archives, or outboxes for replays.
6. Differentiate **EventBridge event bus routing**, source-backed replayable event streams, Event Tracking, and target error handling.
7. Design **idempotent consumers**, aggregate versioning, durable inboxes/outboxes, post-commit checkpoints, ledgers, and safe redrives.
8. Size backlog catch-up capacity and choose **retention ≥ detection + outage + recovery + safety margin** balanced against cost.
9. Write alerts, escalation paths, reset permissions, audited recovery runbooks, and full verification labs.

**Core principle:** *Retention is the readable window; replay is the act of re-reading; recovery is restoring accurate business state.* These three are never synonymous.

## 2. Glossary: 10 Frequently Conflated Concepts

| Term | Short definition | Example and limit |
|---|---|---|
| **Message retention** | How long a broker keeps stored message bytes | Past expiry, messages purge even if unACKed |
| **Consumer offset / progress** | Checkpoint where a group resumes reading | Kafka partition offsets; RocketMQ group progress |
| **Offset retention** | How long broker keeps a group's progress metadata | **Distinct** from message payload retention |
| **Visibility / invisible duration** | How long a checked-out message hides from other workers | SMQ queues and RocketMQ `SimpleConsumer` per protocol |
| **Retry** | Broker/consumer re-attempts a failed delivery | Bounded by retry counts, intervals, and DLQ rules |
| **Dead-letter topic/queue (DLQ)** | Destination for messages exhausting retries | Carries separate retention and access policies |
| **Replay / rewind** | Re-reading still-retained broker messages via progress reset | Risks duplicate business side effects |
| **Re-drive** | Republishing failed/archived records back into processing | Often assigns a **new message** with a new broker `MessageId` |
| **Backfill** | Reconstructing events/state from non-broker durable stores | RDS outboxes, OSS archives, CDC/transaction logs |
| **Recovery / reconciliation** | Verifying and repairing **business state** post-incident | Comparing orders/payments/points against authoritative ledgers |

### 2.1. Four Separate Clocks

```text
eventOccurredAt       = when the business fact occurred at the source
brokerStoredAt        = when the broker stored the message (governs retention per product)
consumerProcessedAt   = when the consumer committed its business transaction
consumerCommittedAt   = when ACK/offset commit was recorded
```

A producer can republish yesterday's event **today**—making `eventOccurredAt` old while `brokerStoredAt` is brand new. RocketMQ distinguishes client send timestamps from **broker message retention timestamps**. Track freshness via event/business time, yet measure retention using broker-defined clocks—**never trust a single client clock** in retention investigations.

### 2.2. Bytes Intact, Business State Still Broken

An `OrderPaid` record may remain in the broker while a buggy consumer ACKed it during a DB failure. Replaying recovers it **only if still retained**—yet if a consumer processes it twice and double-awards points, reading 100% of messages still corrupts state. Correctness needs three layers:

```text
Broker:     event bytes retained and delivered cleanly.
Consumer:   offset/ACK reflects committed transactions.
Business:   side effect applied logically once and reconciled.
```

## 3. Retention and Replay Differences Across Alibaba Cloud Services

| Service | What retains data | Typical replay path | After expiry / deletion |
|---|---|---|---|
| **ApsaraMQ for RocketMQ 5.x** | Messages held for instance storage duration; groups track consumption progress | Reset group/topic progress by timestamp or latest; triage DLQs separately | Gone from broker; backfill from source/outbox/archive |
| **ApsaraMQ for Kafka** | Append logs per topic/partition retention; group offsets tracked separately | Stop group, reset offsets by timestamp, partition, or latest | Purged log segments unreadable; recover from source/archive |
| **SMQ queue** | Messages stay until `DeleteMessage` or retention expiry | Redelivers on visibility timeout if undeleted; redrive from DLQ/external store | `DeleteMessage` ends queue copy; no Kafka-style offset rewind |
| **SMQ topic** | Routes/fans out to subscriptions under topic policy | Replay from source journal or surviving target queues | Topics are not rewindable durable event logs |
| **EventBridge event bus** | Receives, filters, and routes events to targets | Delivery retries / target DLQs; replay from external archive | Event Tracking is not a replayable message archive |
| **EventBridge event stream** | Streams from sources carrying source-specific offsets/retention | Pick start offset/time or resume checkpoint **where source permits** | Bounded strictly by source retention |

**Version note:** retention spans, reset APIs, and replay mechanics depend on edition, broker/SDK version, instance, and Region. **RocketMQ 5.x** cannot blindly reuse **RocketMQ 4.x** offset procedures, and **Kafka group offsets** bear no relation to SMQ `ReceiptHandle`s.

### 3.1. Long Retention Alone Never Grants "End-to-End Exactly Once"

30-day retention does not prevent duplicate emails during replays. Enforcing exact business outcomes requires **idempotency keys, DB transactions/inboxes, dedupe, and reconciliation**, plus provider-side idempotency/reconciliation on email and payment APIs.

### 3.2. Separate Storage Cleanup from Group Progress

- **RocketMQ:** message age starts at broker storage/visibility depending on message type; consumer group positions never pause TTL cleanup.
- **Kafka:** topic logs and consumer group offsets follow separate lifecycles; expired group metadata still leaves retained segments seekable via reset/start policy.
- **SMQ:** deleting a message differs from advancing a cursor; single queues are not designed for independent multi-group log rewinds.
- **EventBridge:** rule matching and Event Tracking do not equate to Kafka log replay.

## 4. Retention Budgets and Messaging RPO/RTO

Size retention from an **actual end-to-end outage timeline**, not product defaults alone:

```text
T0     earliest unconsumed message in the group
T1     monitoring detects incident
T2     on-call triages and ships fix
T3     consumer restarts
T4     backlog finishes draining
T5     business reconciliation completes
```

**Broker retention** must span at least `T4 - T0` to protect unconsumed events. If silent corruption affected earlier already-ACKed records, add a retrospective investigation window too:

```text
Required retention window > detection delay
                          + maximum outage/repair
                          + backlog drain duration
                          + replay investigation window
                          + safety margin
```

This is capacity planning, **not an API constraint**. Whenever recovery horizons exceed broker maximums, pair brokers with **durable event journals** (outboxes, OSS, MaxCompute, or long-retention CDC).

### 4.1. RPO, RTO, and Data Freshness Differ

| SLO | Question answered | How to verify |
|---|---|---|
| **Recovery Point Objective (RPO)** | Max acceptable lost business data? | Compare source event journal vs. processed ledger |
| **Recovery Time Objective (RTO)** | How fast does processing resume? | Measure downtime separately from backlog drain duration |
| **Consumer lag SLO** | How far behind producers are consumers? | Lag count + oldest pending message age |
| **End-to-end freshness** | How long until source facts hit BI/APIs? | `businessEffectCommittedAt - eventOccurredAt` |
| **Reconciliation SLA** | When are counts/amounts reconciled and healed? | Cutoff count/amount/state reports |

**Never equate achieving RTO with draining the backlog:** pods can turn healthy in 10 minutes while taking 3 hours to drain. Distinguish "service restored" from "all business effects reconciled."

### 4.2. Backlog Accumulation and Catch-Up Drain Math

Suppose producers emit `5,000 events/s` while a degraded consumer processes `3,000/s` for 20 minutes:

```text
Backlog increase = (5000 - 3000) × 20 × 60
                 = 2,400,000 events

Post-fix consumer achieves 8,000/s while producers stay at 5,000/s:
Net drain rate = 8,000 - 5,000 = 3,000 events/s
Estimated drain time = 2,400,000 / 3,000 = 800s ≈ 13 min 20 s
```

Real rates drop under retries, FIFO hot keys, network saturation, broker throttling, and RDS/OSS bottlenecks. **While processing rate <= ingest rate, backlogs never clear**—raising retention only postpones eventual expiry.

## 5. RocketMQ 5.x: Time-Based Retention Independent of ACK State

Per **ApsaraMQ for RocketMQ 5.x — Message storage and cleanup** (updated **2026-03-11**), brokers retain messages for a configured **storage duration** and clean them up upon expiration **regardless of whether consumers ACKed them**. Storage clocks track broker timestamps (with message-type-specific validity rules for scheduled/transactional messages)—never compute expiry solely from client send clocks.

### 5.1. Limits and Retention Policies

2026 **RocketMQ 5.x instance specifications / usage limits** describe:

| Parameter | RocketMQ 5.x managed reference | Meaning |
|---|---|---|
| Minimum retention | **24 hours** | Shorter retention is unsupported in limit tables |
| Maximum retention | **720 hours = 30 days** | Multi-month replay demands an external archive |
| Common default | **3 days** | Always verify actual instance setting; never assume immutable |
| Cleanup trigger | Elapsed storage duration, ignoring group ACKs | Extended consumer downtime risks data expiry |
| Config scope | Instance/edition and control plane | Distinct from group retry backoff settings |

Alibaba Cloud's cloud-native RocketMQ 5.x commits to **honoring the configured retention window**, unlike open-source local-disk deployments that purge early under disk pressure. Yet **human error, misconfiguration, resource deletion, outages, and source bugs** still require runbooks and backups—retention guarantees never imply zero-effort DR or exactly-once semantics.

### 5.2. Backlog Expiry Scenario

| UTC timestamp | Event |
|---|---|
| `2026-11-27 00:00` | `OrderPaid` stored on broker |
| `2026-11-27 06:00` | Loyalty consumer breaks, stops ACKing |
| `2026-11-28 06:00` | Under 24h retention, earliest messages start expiring |
| `2026-11-29 00:00` | Consumer fixed; 2026-11-27 events already purged |

**Rewinding offsets to Nov 27 cannot recover purged messages.** When OLTP `orders/payments` or an outbox ledger survives, recover via **idempotent backfill** preserving historical versions—never synthesize events carelessly from mutable current states.

### 5.3. Retries Do Not Extend Retention

Messages retrying or stuck inflight remain subject to storage lifecycle limits per product docs. Never assume an actively retrying message stays immune forever; track **`Ready`, `Inflight`, `WaitingRetry`, `Commit`, `DLQ`, and `Discard`**. When **`Retain Dead-letter Messages`** moves an event into a DLQ, it creates a **new DLQ message whose retention starts at DLQ entry**, independent of the source message.

### 5.4. Picking Retention Length

- **Simple email alerts:** brief expected outages; a few days paired with outboxes/DLQs works.
- **T+1 analytics:** if downstream freezes 3 days for upgrades/holidays, retention must cover catch-up plus reconciliation; multi-month backfills belong in event archives.
- **Payments / inventory:** shorter broker retention is acceptable **only when** authoritative DB ledgers/outboxes permit full reconstruction.
- **Multi-Region / DR:** plan per Region, replication latency, and failover cutoffs—storage duration never guarantees cross-Region DR.

## 6. RocketMQ 5.x: Replaying via `ConsumerGroup` Progress Reset

**Consumer progress** marks where a **group** reads next in a topic. In RocketMQ 5.x, groups are isolated: resetting `cg_loyalty` **leaves `cg_email` untouched** on the same topic.

### 6.1. Supported Reset Operations

| Operation | Effect | Risk profile |
|---|---|---|
| **Start from time (`SPECIFIED_TIME`)** | Group rereads **retained/visible** messages near the chosen timestamp | Duplicate business side effects; cold-read load |
| **Start from latest (`LATEST_OFFSET`)** | Skips pending backlog to start at log tail | **Silently skips unfinished work** |
| **No reset; restart consumers** | Resumes from saved checkpoint using retries | Preserves existing poison/lag issues, minimal blast radius |
| **Provision a new group** | Starts from policy initial position (often `latest` in 5.x) | May miss older events or duplicate fan-out side effects |

Per **Consumer progress management**, brokers locate offsets **near the requested timestamp** rather than promising transaction-exact cutoffs. Because new 5.x groups typically initialize at the **maximum offset when consumption starts**, creating a new consumer group is **not a reliable way to replay older retained events**.

### 6.2. Reset Scope and Exclusions

The **`ResetConsumeOffset`** OpenAPI targets **instance, `ConsumerGroup`, and topic** using `SPECIFIED_TIME` or `LATEST_OFFSET`. Documentation emphasizes it resets **progress only for messages currently in visible state**, never directly resetting messages still **`scheduled/delayed` or `WaitingRetry`**.

Large rewinds drive heavy **cold historical reads** into brokers, RDS, OSS, Function Compute, and quotas. Treat resets as **data-impacting operational changes** requiring least privilege and approvals.

### 6.3. Console Reset Runbook

**Never run these steps on Production without explicit approval.**

1. Record **Region, instance ID, topic, group ID, message type, broker/SDK versions**, lag, oldest age, and replay reason.
2. Inspect **Message Traces** and cross-reference `eventId`s against business ledgers to pinpoint the broken window.
3. Confirm target timestamps fall **inside storage duration**; expired periods cannot be reset.
4. Throttle/pause consumer deployments per procedure and let inflight ACKs/commits settle cleanly. Follow Console prompts regarding active client state for your version.
5. Open **ApsaraMQ for RocketMQ Console → Instances → Groups → Group Details → Reset Consumer Offset**, choosing the exact topic and **Start from time** for replay (or `latest` **solely under signed backlog-skip acceptance**).
6. Verify time zones and add a **safety overlap margin** ahead of boundary jitter, trusting inboxes to drop overlaps.
7. Start consumers **throttled** with auditing; monitor oldest age, lag, retries, DLQs, throughput, and business uniqueness.
8. Reconcile source vs. sink by `eventId`/aggregate version, archive the report, and exit replay throttling once lag normalizes.

2026 **Manage groups** docs note `Start from latest` can take **2–3 minutes to apply** while pausing all group consumers—never spam-click it, and never treat `latest` as a "lag fixer," since skipping loses business work.

### 6.4. Illustrative OpenAPI Request

```http
PATCH /instances/{instanceId}/consumerGroups/{consumerGroupId}/consumeOffsets/{topicName}
Content-Type: application/json

{
  "resetType": "SPECIFIED_TIME",
  "resetTime": "2026-11-28 10:00:00"
}
```

Live API calls require full endpoint hostnames, signatures, Region, API version, and RAM permission `rocketmq:ResetConsumeOffset`; verify exact `resetTime` timezone/format in docs and **never hard-code AccessKeys** in runbooks.

### 6.5. When Not to Reset

- Consumers crash because new code fails parsing legacy schemas: **fix compatibility first**, otherwise replays just regenerate failures.
- Millions of `OrderPaid` events already succeeded while ACKs dropped: reconcile ledgers/inboxes before replaying so points and emails never double.
- Events aged out past retention: backfill from authoritative DB/archives instead.
- A single FIFO `MessageGroup` has a poison event: isolate via retry/DLQ/version guards rather than rewinding the whole topic and worsening head-of-line blocking.
- A group subscribes to multiple topics and only one needs recovery: scope resets strictly to the impacted topic where supported.

## 7. RocketMQ 5.x Retries and DLQs vs. Replays

### 7.1. Retries Target Single Failed Messages; Replays Rewind Windows

**Retry:** consumer returns `FAILURE`/times out; broker redelivers that event per policy. **Replay:** operator rewinds group progress to re-read **batches of events**. Never rewind an entire day just to fix **one poison message** solvable via DLQ triage.

Per June 2026 **Consumption retries**, RocketMQ 5.x gRPC **`PushConsumer`** uses step backoffs for unordered groups and fixed intervals for ordered groups, while **`SimpleConsumer`** relies on `InvisibleDuration` and explicit renewals. gRPC groups read server-side policies whereas some Remoting SDKs use client settings—never mix defaults across SDK generations.

### 7.2. DLQs Discard Messages Unless Retention Is Turned On

Per **Dead-letter messages** (2026):

- **Dead-letter retention is OFF by default** in several RocketMQ 5.x configurations.
- When retries exhaust with **Retain Dead-letter Messages** ON, messages move to the **configured DLQ topic**; when OFF, messages **discard**.
- DLQ topics must be **NORMAL or FIFO**—never assign the original topic as its own DLQ.
- Moving to a DLQ mints a **new broker `MessageId`** while keeping user properties and payload body.
- **DLQ retention starts upon arrival in the DLQ topic**, requiring independent retention sizing from the source topic.
- DLQs persist independently: deleting a consumer group does not delete its DLQ topic; manage DLQ ACLs and redrive controls cleanly.

### 7.3. Recovery Flow Diagram

```mermaid
flowchart TD
    EVENT["OrderPaid e1001"] --> READY["RocketMQ topic ready"]
    READY --> CONS["cg_loyalty consumer"]
    CONS --> VALID{"Business commit OK?"}
    VALID -->|Yes| ACK["ACK / Commit"]
    VALID -->|Transient error| RET["Retry policy"]
    RET --> CONS
    VALID -->|Retries exhausted| POLICY{"Retain DLQ enabled?"}
    POLICY -->|Yes| DLQ["Separate dead-letter topic"]
    POLICY -->|No| LOST["Discard; needs source reconciliation"]
    DLQ --> TRIAGE["Classify + patch + controlled re-drive"]
```

**Forbid infinite automated `DLQ → source topic → DLQ` loops**—they multiply duplicate effects and bills. Assign DLQ owners, rate limits, state checks, and audit logs.

### 7.4. Decision Table: Retry vs. DLQ vs. Replay

| Symptom | Choice | Why |
|---|---|---|
| OSS returns 503 for a few seconds | Bounded backoff retry | Transient hiccup; no group rewind needed |
| `schemaVersion=7` rejected by v6 consumers | Quarantine/DLQ, deploy parser fix | Retrying identical payload infinitely fails |
| 2,000 events ACKed prematurely before DB commit | Window replay + inbox/reconciliation | Restores dropped side effects |
| Events discarded after max retries | Backfill from source/outbox if intact | DLQ has nothing when retention was OFF |
| Topic holds 7 days; group lost last 1 hour | Targeted time reset after bug fix | Bytes remain in broker; safe to reprocess |
| Messages expired 10 days ago | Reconstruct / source replay | Offset reset cannot revive purged segments |

## 8. Kafka: Log Retention Differs from Consumer Offset Retention

Kafka persists partition append logs separately from group committed offset metadata, running two independent lifecycles:

```text
Kafka topic orders-events, partition 0:
  earliest available offset = 1200
  log end offset            = 8000

Group cg-analytics committed offset = 4500
  -> can re-read 4500..7999 (still inside log retention)

Group cg-loyalty committed offset = 250
  -> offset 250 fell behind earliest available; bytes purged
  -> handle out-of-range error and backfill missing range
```

**Offsets are neither timestamps nor reset to 0 on segment cleanup.** Pruning advances `logStartOffset`; resetting earlier than `logStartOffset` cannot recover deleted bytes.

### 8.1. Retention Layers in ApsaraMQ for Kafka

| Retention | Applies to | On expiry | Never assume |
|---|---|---|---|
| **Message retention** | Partition log segment bytes | Eligible segments deleted | Group offsets deleted simultaneously |
| **Consumer offset retention** | Group/topic/partition metadata | Inactive group offsets expire per engine rules | Topic message payloads also deleted |
| **App dedup retention** | Inboxes / outboxes / processed IDs | Consumer forgets older IDs | Broker grants external DB exactly-once |
| **DLQ / archived logs** | Separate DLTs / OSS archives | Error/audit recovery horizon ends | Equal retention with source topics |

Per Sept 2026 **Kafka instance specification** and **Modify message configurations**, retention depends on edition and Region: some specs list **7 days default (24h–365d)** while **Reset consumer offsets** examples mention **3 days**. Always record the **live instance/topic values** in runbooks instead of assuming one universal default. Consumer offset retention is commonly **7 days default (24h–30d)** where configurable.

### 8.2. Kafka Cleans Up by Log Segment, Not Per Message

Per **Why is an expired message retained?** (2026-03), Kafka deletes entire **log segments** rather than individual records. Expired messages may briefly remain readable until their segment closes and cleanup sweeps run—**never rely on unread expired segments as an SLA or backup**.

### 8.3. Offset Retention and Active Groups

Groups remain **active** while valid consumers stay subscribed; 2026 docs note offsets for **active groups** can persist beyond nominal offset-retention intervals, whereas long-idle groups lose committed offsets. Losing offsets **never deletes retained topic logs**—though restarting consumers depend on `auto.offset.reset` (`earliest`/`latest`) or explicit resets.

### 8.4. Modifying Retention Can Trigger Rolling Restarts

**ApsaraMQ for Kafka — Modify message configurations** warns that changing retention, max message size, or offset retention can initiate **rolling broker restarts**, briefly breaking client connections. Schedule changes during maintenance windows and consider peer groups sharing the cluster.

## 9. Kafka Replays: Reset by Time or Partition—Never While Online

### 9.1. ApsaraMQ for Kafka Reset Modes

| Option | Effect | When appropriate |
|---|---|---|
| **Latest** | Skips entire unread backlog for group/topic | Strictly with signed business acceptance to drop/reconstruct |
| **Specified point in time** | Moves to records nearest timestamp still in log | Scoped failure-window replay |
| **Specific partition offset** | Rewinds chosen partitions only | Isolating single-partition consumer failures |
| **New recovery group** | Starts from explicit offset/time independently | Parallel testing or writing isolated quarantine sinks |

Per **Reset consumer offsets**, **ApsaraMQ for Kafka blocks resetting offsets while consumers remain active**. **Stop all consumers in the group**, wait at least `session.timeout.ms` (e.g., 10,000 ms default) for broker group eviction, and then execute—otherwise live consumers overwrite your reset.

### 9.2. Kafka Group Reset Runbook

1. **Inventory:** instance/Region, group, topics, partitions, broker/client versions, retention, `logStart`/`logEnd`, committed offsets, and quotas.
2. **Diagnose:** separate bugs, rebalance storms, timeouts, and partition skew—offset resets never fix root causes.
3. **Target:** pick UTC timestamps and convert to per-partition offsets, confirming values >= `logStartOffset`.
4. **Freeze:** scale Deployments to 0, pause cron/FC jobs sharing `group.id`, wait out `session.timeout.ms`, verify group inactive.
5. **Scope:** target solely impacted **topics and partitions** rather than hitting Reset All Topics blindly.
6. **Apply:** **ApsaraMQ for Kafka Console → Instances → Groups → Group Details → Reset Consumer Offset** matching approved time/partition/latest scope.
7. **Resume:** start consumers with **manual post-DB commits** and safe idempotency, capping `max.poll.records`/concurrency.
8. **Measure:** monitor offsets, lag, oldest age, processed IDs, duplicate skips, DLQs, and downstream health.
9. **Validate:** reconcile source vs. sink totals per day/currency/aggregate; archive before/after offsets and operator metadata.

### 9.3. Why Pre-Commit Is Hazardous

```text
BAD:
  poll batch [100..199] -> commit offset 200 -> process
  worker crashes after processing 100..120
  broker assumes next is 200 -> messages 121..199 skipped

BETTER:
  poll message 100 -> durable business effect / idempotent inbox commit
  -> commit offset 101
  on crash before offset commit: message 100 replays, inbox suppresses duplicate
```

**Kafka offset semantics:** committed offsets point to **the next record to fetch**, not the last processed offset. When parallelizing within one partition, track contiguous completion watermarks rather than committing offset 200 while 150 lags.

### 9.4. Controlled Kafka Consumer Pseudocode

```java
// Pseudocode, NOT a production-ready class.
props.put("enable.auto.commit", "false");
props.put("group.id", "cg-orders-recovery-lab");
props.put("auto.offset.reset", "earliest"); // applies only to brand-new groups without commits

while (running) {
    ConsumerRecords<String, String> records = consumer.poll(Duration.ofSeconds(1));
    for (ConsumerRecord<String, String> record : records) {
        // Dedupe + business mutation inside one durable TX;
        // record.key() does NOT substitute for a business eventId.
        processExactlyOneBusinessEffect(record);
        // Advance partition watermark strictly across contiguous completed records.
    }
    consumer.commitSync(); // sequential illustration over completed batch
}
```

Production code needs rebalance listeners, graceful shutdown, in-flight draining, commit-failure handling, and poison-record isolation. Setting `auto.offset.reset=earliest` **never overrides existing committed offsets**—rewinding an active group requires the offline reset workflow.

### 9.5. When a New Group Beats In-Place Reset

Launching an isolated **recovery group** lets you read retained history into a **staging/quarantine sink** without disturbing Production—always setting explicit starting offsets/timestamps so `latest` defaults never skip data, and disabling real email/payment side effects unless guarded cleanly.

## 10. SMQ Queues: Visibility, Retention, and `DeleteMessage`

**Simple Message Queue (formerly MNS)** follows a **queue model**: producers call `SendMessage`, consumers call `ReceiveMessage` (receiving a `ReceiptHandle`), process work, and call `DeleteMessage`. Un-deleted messages become visible again once **`VisibilityTimeout`** lapses.

```mermaid
sequenceDiagram
    participant P as Producer
    participant Q as SMQ Queue
    participant A as Worker A
    participant B as Worker B
    P->>Q: SendMessage m100
    A->>Q: ReceiveMessage
    Q-->>A: Body + ReceiptHandle (invisible)
    alt A commits and deletes
        A->>Q: DeleteMessage(current ReceiptHandle)
        Note over Q: m100 no longer available in queue
    else A crashes/no delete
        Note over Q: Visibility timeout expires
        B->>Q: ReceiveMessage
        Q-->>B: Redelivery, new receipt context
    end
```

### 10.1. SMQ Retention

**SMQ Limits (2026-05-14)** caps **queues at 7 days max** and **topics at 1 day** under documented policies; a June 2026 FAQ notes a **4-day queue default (345,600 s)** with `MessageRetentionPeriod` configurable from **60–604,800 seconds** (1 min–7 days). Always inspect live **`QueueAttributes`/`TopicAttributes`** before incidents, as editions/Regions differ.

**Retention runs from enqueue timestamp** and never resets on repeated `ReceiveMessage` pulls, nor do visibility timeouts extend retention—expired messages drop even if never processed cleanly.

### 10.2. `DeleteMessage` Cannot Be Undone via Offset Reset

Once **`DeleteMessage` succeeds**, the queue discards that message permanently—SMQ has no Kafka-style cursor rewind. If `email-worker` deleted a message despite a failed send, recover by querying **source event journals / outboxes / OSS archives** and **publishing a fresh message** carrying the original `eventId` (plus distinct `redriveId`) under rate control.

### 10.3. Sizing Visibility Timeout Above Processing p99

| Job duration | Candidate visibility | Verify |
|---|---|---|
| 1–3 s | Default ~30 s | Is a 30 s crash-recovery wait acceptable? |
| 30–60 s | Above p99 + margin (or renew) | Do shutdowns/scale-ins release leases cleanly? |
| 5–10 min | `ChangeMessageVisibility` + heartbeats | How fast do crashed jobs redeliver? |
| Longer than max | Split into checkpointed steps / workflows | Never set near-infinite timeouts |

**`ReceiptHandle` changes on every delivery**—always delete with the latest handle, and enforce DB idempotency because slow handlers racing timeouts can double-run across workers.

### 10.4. SMQ Topics and Fan-Out Subscriptions

SMQ topics push to subscribed queues or HTTP endpoints, each maintaining independent queues and retention. Distinguish **topic-to-queue push retries** from **downstream queue-worker receive/delete/DLQ cycles**.

### 10.5. Recovering Failed SMQ Messages

1. Determine whether the message was **deleted**, sits **invisible**, moved to **DLQ**, or **expired**.
2. If **invisible**, wait out visibility or adjust cautiously—never inject duplicates while worker A might still commit.
3. If in **DLQ**, fix validation/code, confirm DB lacks the effect, and redrive keeping **original `eventId`**.
4. If **deleted/expired**, **reconstruct** strictly from durable sources—never try resetting queue offsets.
5. Throttle redrives and reconcile side effects.

## 11. EventBridge: Event Buses, Event Streams, and Event Tracking Differ

**EventBridge Event Bus** receives, filters, and routes events to targets; **Event Streams** continuously move data from supported sources to sinks with source-dependent **starting offsets**; **Event Tracking** inspects routing traces. Never confuse all three with an infinite replay archive.

### 11.1. Component Roles

| Component | Strengths | Typical recovery | Limits |
|---|---|---|---|
| **Event bus** | N:M filtering, transforms, fan-out | Target retries / DLQ; backfill from external archives | Not an append log with rewindable offsets |
| **Event stream** | 1:1 source-to-sink streaming | Seek `earliest`/`latest`/position per source capabilities | Bounded by source retention |
| **Event Tracking** | Traces receive/filter/deliver steps | Debugs dropped or failing targets | Traces are **not** replayable archives |
| **EventHouse** (where available) | Stores and queries event history | Can act as durable store per product specs | Not every bus auto-persists there |

Per 2026 **What is EventBridge?**, event streams support **consumption replay** per source, whereas buses focus on routing. **Check Console/SDK/Region support rather than relying on roadmap replay labels** without an explicit durable archive path.

### 11.2. Event Streams Reading from SLS: `Earliest` vs. `Latest`

Per **Create an event stream from Simple Log Service** (2026-03):
- **`Earliest Offset`:** begins from earliest retained logs in the source SLS Logstore.
- **`Latest Offset`:** skips historical logs written prior to stream startup.

Applies strictly inside **SLS Logstore retention** and supported connectors—never generalize `Earliest Offset` to arbitrary connectors lacking offset support.

### 11.3. EventBridge Retries and DLQs Cover Routing Delivery

```mermaid
flowchart LR
    SOURCE["Event source / SLS / Queue"] --> EB["EventBridge rule or event stream"]
    EB --> DEST["FC / SMQ / RocketMQ / HTTP target"]
    EB --> ERR["Retry policy for delivery failure"]
    ERR --> DLQ["Configured dead-letter target"]
    DEST --> APP["Downstream app processing / ACK"]
```

**EventBridge delivery success** confirms arrival at the target endpoint, not target business completion. Downstream SMQ queues and FC functions carry their own visibility, retry, and transaction boundaries—correlate every hop by ID.

### 11.4. Event Tracking Never Replaces Event Archives

**EventBridge → Event Tracking** queries `Receive → Filter → Deliver` traces within trace retention/quota bounds. **Never build zero-RPO recovery around trace UIs**; persist vital events in **OSS, SLS, EventHouse, or DB journals** with explicit versioning and retention.

## 12. Matching Recovery Plans to Data State

Classify both **broker bytes** and **business state** upfront:

| Broker still has bytes? | Business effect committed? | Right recovery plan |
|---|---|---|
| Yes | No | Retry or replay **exact event/window**, then commit + ACK |
| Yes | Already accurate | Replay safe once **inbox/idempotency** suppresses duplicates |
| Yes | Applied wrongly | Run ledger **correction/compensation** prior to redriving |
| No | No | **Backfill** from RDS outbox, OSS journal, or CDC with source metadata |
| No | Already accurate | No republish needed; log broker gap reconciliation |
| No | Unknown | Inspect ledgers/destinations first—**never** emit blind replays |

### 12.1. Sometimes DLQ Triage Alone Suffices

If 20 v3-schema events hit the DLQ due to a v2 parser, **never rewind the entire 3-day topic**—patch the parser, inspect those 20 entries, redrive in small batches, and check idempotency.

### 12.2. Sometimes Single-Partition Reset Suffices

If only Kafka Partition 7 mis-committed offsets `100000..100250`, freeze the group and **reset Partition 7 alone** where supported instead of re-reading healthy partitions.

### 12.3. Sometimes Full Projection Rebuild Is Needed

When multi-week logic corruption spans past broker retention, no offset rewind helps. **Rebuild projections** from authoritative RDS/PolarDB snapshots at logical checkpoint `L0` + delta outbox/archive events post-`L0`, guarding against gaps or double-counted boundary writes.

### 12.4. Resetting to `Latest` Discards Work—It Never Repairs Data

For business-critical groups, `LATEST_OFFSET` is valid strictly with signed **business acceptance** that skipped items will be rebuilt externally or safely ignored—document scope, estimated skipped count, approvers, and reconciliation owners. Never skip data merely to clear red dashboards.

## 13. Durable Event Journals: Building Backfill Safety Beyond Broker Expiry

### 13.1. Transactional Outbox in RDS/PolarDB

Orders DB performs both writes in **one transaction**:

```sql
-- Sample MySQL for lab environments; NEVER run directly in Production.
CREATE TABLE outbox_events (
  event_id VARCHAR(80) PRIMARY KEY,
  aggregate_id VARCHAR(80) NOT NULL,
  aggregate_version BIGINT NOT NULL,
  event_type VARCHAR(64) NOT NULL,
  schema_version INT NOT NULL,
  payload_json JSON NOT NULL,
  status VARCHAR(16) NOT NULL DEFAULT 'PENDING',
  created_at DATETIME(6) NOT NULL,
  published_at DATETIME(6) NULL,
  KEY idx_outbox_status_created (status, created_at)
) ENGINE=InnoDB;

START TRANSACTION;
UPDATE orders SET status='PAID', version=version+1
WHERE order_id=1001 AND status='CREATED';
-- Application MUST check affectedRows=1 before inserting the event:
INSERT INTO outbox_events (
  event_id, aggregate_id, aggregate_version, event_type,
  schema_version, payload_json, created_at
) VALUES (
  'evt-order-1001-v7','1001',7,'OrderPaid',
  1,JSON_OBJECT('orderId','1001','status','PAID'),NOW(6)
);
COMMIT;
```

Requires a `version` column on `orders` and transition validation in code. Roll back everything if the update fails; publish deterministic `event_id`s and mark `SENT` post-ACK while keeping consumer inboxes against relay crash duplicates.

### 13.2. Decouple Outbox/Archive Retention from Broker Retention

When brokers retain 3 days while business demands 90-day replays, never delete events upon publish:
1. Archive **immutable compact event journals** to OSS partitioned by date with manifests and checksums.
2. Keep metadata pointers in RDS tracking hot-to-cold handoffs.
3. Preserve `schemaVersion`, `aggregateVersion`, `eventOccurredAt`, and source TX positions.
4. Tie purges to privacy/retention rules and drill restores regularly.
5. Keep claim-check external objects alive across the full replay horizon.

**Raw OSS objects lack intrinsic ordering**: maintain manifests, ordering keys, `eventId`s, and checkpoints for ordered backfills.

### 13.3. Re-Driving Journal Records as Fresh Broker Messages

```text
Source event E:
    eventId          = evt-order-1001-v7
    sourceVersion    = 7
    occurredAt       = 2026-11-28T05:00:00Z
    replayRunId      = null

Re-drive copy:
    eventId          = evt-order-1001-v7          # PRESERVED
    sourceVersion    = 7
    occurredAt       = original time
    replayRunId      = recovery-20261129-001       # NEW METADATA
    brokerMessageId  = NEW ID (assigned by broker)
```

Keeping `eventId` stops duplicates cleanly in consumer inboxes while `replayRunId` traces audits. For full **projection recalculations**, write into an **isolated recovery sink or distinct `consumerName`/version** under owner approval rather than disabling live production idempotency.

### 13.4. Consistent Snapshot + Delta Checkpoints

For major projection rebuilds:

```text
1. Snapshot authoritative source at logical point L0.
2. Persist snapshot + source watermark/CDC offset L0.
3. Apply delta events AFTER L0 with dedup and ordering checks.
4. Verify row counts, aggregate versions, monetary sums, and checksums.
5. Cut readers over to the verified projection behind quality gates.
```

Snapshotting at 01:00 and replaying deltas from 03:00 opens a **2-hour data hole**; starting earlier overlaps safely only with strict idempotent deduplication.

## 14. Idempotent Inboxes: Surviving Repeated Replays Safely

### 14.1. Unique-Constraint Inbox Table

```sql
CREATE TABLE processed_events (
  consumer_name VARCHAR(80) NOT NULL,
  event_id VARCHAR(80) NOT NULL,
  payload_sha256 CHAR(64) NOT NULL,
  result_code VARCHAR(32) NOT NULL,
  processed_at DATETIME(6) NOT NULL,
  PRIMARY KEY (consumer_name, event_id)
) ENGINE=InnoDB;
```

Inside **one RDS transaction**, insert `(consumer_name, event_id)` and mutate business state. On duplicate key conflicts, cross-check stored hash/result, skip side effects, and ACK—never rely on unlocked `SELECT EXISTS` checks before updates.

### 14.2. Commit Strictly Before ACKing / Committing Offsets

```mermaid
sequenceDiagram
    participant C as Consumer
    participant DB as RDS/PolarDB Inbox + Business
    participant M as Message Broker
    M-->>C: Event E
    C->>DB: BEGIN; dedup E; apply effect; COMMIT
    DB-->>C: Committed (or already processed)
    C->>M: ACK / Commit offset
    Note over C,M: Crash before ACK -> redelivery; DB dedup suppresses duplicate
```

**ACK before commit** loses data; **commit before ACK** safely redelivers into the durable inbox. Because external payments/emails stay outside the local DB transaction, back them with provider idempotency keys and `PENDING`/`CONFIRMED` reconciliation states.

### 14.3. Parallel Processing in Kafka Consumers

Because Kafka commits the **next offset to read**, async worker pools completing offset 102 before 101 must never commit offset 103 yet. Commit solely **contiguous completed offsets per partition**, releasing partition ownership cleanly during rebalances.

### 14.4. Size Inbox Retention Generously

```text
Inbox dedup retention >= broker retention
                      + max retry/DLQ re-drive delay
                      + manual incident replay window
                      + margin
```

Pruning inboxes after 3 days when DLQs or archives redrive after 30 days triggers double execution—protect monetary flows with durable business constraints compliant with accounting horizons while minimizing stored PII.

### 14.5. Idempotency Does Not Fix Out-of-Order Business Transitions

Receiving `OrderShipped(v9)` ahead of `OrderPaid(v7)` passes unique `eventId` checks yet breaks **causal order**. Enforce `aggregateVersion` checks and state machines (`CREATED → PAID → SHIPPED`) alongside per-group FIFO ordering.

## 15. Use an Isolated Recovery Lane Instead of Rewinding Production Blindly

Isolate big historical replays from live customer traffic whenever possible:

```mermaid
flowchart LR
    SRC["Orders RDS/outbox"] --> MAIN["RocketMQ/Kafka main topic"]
    SRC --> OSS["Durable OSS event archive"]
    MAIN --> PROD["Production consumer group"]
    OSS --> CHECK["Recovery manifest + validator"]
    CHECK --> RL["Recovery publisher (rate limited)"]
    RL --> RT["Recovery topic / isolated group"]
    RT --> ST["Staging projection"]
    ST --> VERIFY["Business reconciliation"]
    VERIFY --> SWITCH["Controlled publish/switch"]
```

This lets teams test new parsers, recalculate projections safely, track isolated lag, and protect live traffic—while remembering temporary recovery topics/groups/DBs incur cost and need scheduled teardown.

### 15.1. Comparing Three Recovery Strategies

| Strategy | Pros | Cons | Best when |
|---|---|---|---|
| **In-place offset reset** | Fast, zero new topics | Touches entire live group; reloads cold data / side effects | Narrow window, proven inbox, maintenance window |
| **Isolated replay group / sink** | Shields live production; allows side-by-side diffs | Extra cost; needs explicit start offsets | Testing code/schema fixes or quality gates |
| **Rebuild from snapshot + outbox / OSS journal** | Recovers past broker expiry | Complex `L0` cutoff, load, and schema evolution | Original broker bytes purged or long backfills |

### 15.2. Replay Manifest Template

```yaml
# Operator specification, NOT an Alibaba Cloud API YAML.
replayRunId: replay-orders-20261129-001
environment: staging
source:
  product: apsaramq-rocketmq-5x
  instance: REPLACE_WITH_LAB_INSTANCE
  topic: orders_events_normal_lab
scope:
  consumerGroup: cg_loyalty_lab
  startUtc: "2026-11-28T00:00:00Z"
  endUtc: "2026-11-28T06:00:00Z"
strategy: isolated-replay
reason: loyalty-projection-correction
sourceLedger: orders-outbox
maxEventsPerSecond: 100
businessSideEffectsEnabled: false
requiresApproval: true
expected:
  distinctEventIds: 1200
  duplicateEffects: 0
  reconciledAggregateCount: 1200
cleanup:
  recoveryTopic: after-review
  manifestAndAudit: retain-by-policy
```

All quantities above are synthetic placeholders. Capture timezones, topics/groups/partitions, source journals, snapshot checkpoints, schema versions, `replayRunId`, throttling caps, permitted side effects, cost caps, owners, and rollback plans—never storing credentials.

### 15.3. Throttling and Ordering Under Backfill Load

Slamming RDS with 10 million unthrottled `UPDATE`s causes cascading failures. Enforce `maxInflight`, bounded pools, rate caps, safe batching, and quotas—maintaining **per-aggregate ordering** or version checks wherever `orderId` sequence matters.

### 15.4. Promotion / Cutover Quality Gates

```text
Recovered event count vs source journal: PASS
Distinct business event IDs: PASS
Per-aggregate highest version: PASS
Critical sums/payment/loyalty balances: PASS
No unexpected downstream side effects: PASS
Consumer lag and oldest age acceptable: PASS
Approval from data/business owner: PASS
```

Only cut over readers once gates pass; compensate irreversible external actions (emails/charges) instead of blind re-execution.

## 16. Classify Incidents Before Picking Recovery Steps

| Incident | Data still recoverable? | Priority first step |
|---|---|---|
| Consumer Pod OOM/restart; broker intact | Yes, within retention | Fix OOM, resume progress, track drain |
| Schema mismatch puts 50 events in DLQ | Yes if DLQ retention ON | Patch parser, canary-redrive DLQ |
| Consumer ACKed ahead of DB commit | Yes if retained or journaled | Reconcile DB, backfill gaps, patch code |
| Producer published ahead of DB commit | Phantom event possible | Validate authoritative source before applying |
| Kafka offset accidentally reset to `latest` | Bytes still in log if retained | Stop group, reset to retained time/partition |
| RocketMQ `latest` skipped a day | Replayable if still inside retention | Approved time reset + inbox dedupe |
| Source messages aged out of retention | Gone from broker | Backfill from RDS/outbox/OSS/CDC; log RPO if missing |
| SMQ queue deleted already | Gone from queue receive | Backfill from durable source journal |
| DLQ retention OFF; poison dropped | Gone from DLQ | Reconstruct from source ledger + log incident |
| FIFO hot group blocked by poison event | Subsequent events queued | Triage retry/DLQ preserving aggregate sequence |
| EventBridge HTTP target errored | In retry/DLQ per rule settings | Inspect Event Tracking, retries, and target state |
| Regional outage | Dependent on multi-AZ/DR design | Execute DR plan after verifying authoritative writer |
| Replay caused double loyalty/payments | Corrupted despite healthy broker | Pause redrive, deduplicate, reconcile, compensate |
| Consumer lag=0 yet BI lacks data | Early ACK or stalled sink ETL | Trace source-to-sink end-to-end |

### 16.1. Capture Evidence Before Touching Offsets or DLQs

Preserve `messageId`, original `eventId`, topic, group, attempt count, broker store time, `schemaVersion`, `aggregateVersion`, error codes, DLQ entry time, and affected DB state—**masking PII via hashes/IDs** rather than dumping raw bodies into tickets. Never start troubleshooting by blindly resetting offsets.

### 16.2. `Latest` Cuts Tech Lag While Breaking Business Integrity

Jumping to `latest` drops lag counters to 0 instantly, silently discarding 100,000 unpaid/paid events unless rebuilt externally. **Never let noisy technical alarms pressure operators into discarding business state.** Any approved skip requires documented `acceptedDataLossWindow`, `reconciliationOwner`, and change approval.

## 17. Monitoring Retention Headroom, Lag, and End-to-End Recovery

### 17.1. Minimal Telemetry

| Metric | Purpose | Example alert |
|---|---|---|
| **Consumer lag count** | Unprocessed message depth | Climbing steadily above producer rate |
| **Consumer lag latency / oldest age** | Wait duration of oldest unread event | Exceeds 25% of broker retention |
| **Retention headroom** | `configuredRetention - oldestPendingAge` | Approaching 0 or trailing recovery SLA |
| **Incoming publish rate** | Ingest TPS / byte rate | Bursts exceed downstream caps |
| **Successful commit rate** | True business commits/s | Trails publish rate persistently |
| **Retry rate/count** | Repeated processing faults | Spikes post-deploy |
| **DLQ ingress/count** | Poison/exhausted failures needing triage | > 0 on business-critical groups |
| **Offset commit progress** | Confirms cursor advances | Stalled offsets despite `Running` pods |
| **Consumer online / concurrency** | Pod/SDK connectivity | Offline group or HPA under-scaled |
| **Source outbox pending age** | Unsent producer rows | Broker lag low while outbox stalls |
| **Sink business completeness** | Reconciled source vs. sink totals | 1,000 emitted vs. 995 applied |
| **Target p95/p99 latency** | Downstream DB/API pressure during replays | RDS/OSS/FC bottlenecked under scaling |
| **Cost & storage** | Retained bytes, DLQs, archives, traffic | Spend spikes from extended retention |

### 17.2. Calculating Headroom to Guide Action

```text
retention_headroom = broker_retention_window - oldest_pending_message_age

Example:
  broker retention = 72 hours
  oldest pending age = 60 hours
  headroom = 12 hours

If code fix needs 8h + backlog drain needs 10h:
  needed 18h > headroom 12h
  => insufficient margin to catch up safely via broker alone.
```

When headroom runs tight: archive source events immediately, extend broker retention **if SKU limits allow and approved**, accelerate fixes, scale consumer capacity safely within downstream limits, or prepare journal backfills.

### 17.3. Product-Specific Alibaba Cloud Signals

**RocketMQ 5.x:** monitor **`ConsumerLagPerGidTopic`**, **`ConsumerLagLatencyPerGidTopic`**, throttling metrics, DLQ counts, and Message Traces (watching FIFO head-of-line blocks).

**Kafka:** track per-partition committed offsets, `logStart`/`logEnd`, accumulated lag, rebalances, online consumers, and commit errors. Note that **missing/expired committed offsets can display `0` or blank lag** in some console views—never read blank lag as zero backlog!

**SMQ:** watch visible/invisible/delayed counts, receive/delete rates, message age, push errors, and queue DLQs; rising invisible counts may signal worker crashes or slow handlers.

**EventBridge:** monitor Event Tracking traces, target errors, retries/DLQs, stream source offsets, FC invocations, and downstream queues—never equate `delivered to SMQ` with `order processed`.

### 17.4. Few, Actionable Alerts

- **Warning:** oldest age > 20–30% retention or backlog climbing for 10 min → prepare capacity.
- **Critical:** `headroom < estimated_recovery_time + margin` → prioritize preservation and escalate.
- **Correctness:** inbox hash conflict or payment/loyalty mismatch → **halt replays** pending owner review.
- **DLQ:** DLQ count > 0 or spiking → verify DLQ retention toggle and target exist.
- **Security:** unauthorized retention edits, offset resets, or replay runs without change tickets.

Adjust thresholds for real SLAs, volumes, and on-call response times—alerting at hour 23 of a 24h retention window leaves no time to recover.

## 18. Unified Runbook: Before → Execute → Verify → Close

### 18.1. Before: Confirm Replay Feasibility

1. **Classify fault:** lost consumption, corrupted effect, poison message, source gap, or stream routing bug.
2. **Lock scope:** environment/Region, service, instance, topics, groups, UTC time range, partitions/`MessageGroup`s, and schema versions.
3. **Check data:** configured retention, earliest readable offset/timestamp, oldest pending age, last clean checkpoint, DLQ rules, and outbox archives.
4. **Enforce single-writer isolation:** stop competing live and recovery writers from colliding without locks/idempotency.
5. **Audit side effects:** identify payments/emails/points/inventory touched and verify durable inbox/provider idempotency.
6. **Pick strategy:** retry/DLQ, in-place reset, isolated replay, or source backfill per Section 12.
7. **Size resources:** event count, GB, retry %, broker quotas, downstream writes/s, cost, and window.
8. **Secure approvals:** business/data owners, SRE, security, runbook ID, and rollback plan.

### 18.2. Execute: Canary, Throttle, and Trace

1. Export/backup **manifests, offsets, and group metadata** without copying raw PII.
2. Deploy root-cause fixes via canary first.
3. Pause/stop affected consumers per broker rules (mandatory full group stop in Kafka).
4. Set starting position with safe overlap—never `latest` by reflex.
5. Open recovery **heavily rate-limited** across a 10–100 event canary verifying dedupe and output.
6. Ramp throughput gradually while watching sink CPU/locks/IO and broker throttles.
7. For long replays, checkpoint independently per `replayRunId` and always ACK after sink commits.
8. Halt immediately on data mismatches, unintended side effects, or retry loops.

### 18.3. Verify: Beyond Message Counts

```text
Producer/source event journal:
  distinctEventIds, aggregateVersions, source transaction status
      |
      v
Consumer inbox:
  committedEventIds, duplicateSuppressed, errors/quarantine
      |
      v
Business sink:
  orders/loyalty/inventory, amounts per currency, state versions
      |
      v
Monitoring:
  lag count, oldest age, DLQ, end-to-end freshness, latency SLO
```

Verify **`sum(points)`, `count(OrderPaid)`, and payment ledgers** at matching cutoffs—`lag = 0` with 100 mis-ACKed events still fails acceptance. Explicitly track eventual consistency windows and reconciliation SLAs.

### 18.4. Close: Harden Processes and Clean Up

1. Archive manifest, UTC bounds, before/after offsets, event counts, skipped/failed IDs, costs, and approvals.
2. Confirm no active publishers/consumers depend on temporary **recovery groups/topics** before deleting.
3. Restore HPA/concurrency/quotas from recovery settings back to steady state.
4. Add regression tests for schema evolution, ACK-before-commit, disabled DLQs, retention expiry, and restarts.
5. Schedule the next retention/DR drill; enlarge retention or build OSS archives if you came dangerously close to expiry.

## 19. Replay Security: Offset Resets Can Harm Data

### 19.1. Separate Read, Processing, and Control Roles

| Role | Needed permissions | Never grant |
|---|---|---|
| Orders producer | Publish to approved topics | Reset arbitrary group offsets or delete topics |
| Loyalty consumer runtime | Subscribe/ACK `loyalty` group; read/write scoped DB | Full topic admin or production replays |
| Analytics consumer | Subscribe `analytics` group; write data mart | Invoke PSPs or read raw secrets |
| Incident operator | View metrics, traces, DLQs, statuses | Unapproved `latest` resets or DLQ purges |
| Recovery lead / SRE | Scoped offset resets / redrives with approval & audit | Unrestricted cross-region/account admin |
| Security / auditor | Audit resets, policy edits, access logs | Modify source transactions |
| Data / business owner | Approve scopes, loss acceptance, corrected writes | Unnecessary raw production credentials |

**RAM** governs Alibaba Cloud's control plane. Per 2026 OpenAPI docs, RocketMQ `ResetConsumeOffset` maps to action `rocketmq:ResetConsumeOffset`—scope strictly to approved instances/groups under JIT approvals and never give runtime apps group-rewind rights. Kafka, SMQ, and EventBridge use their own RAM action names; never copy RocketMQ policies verbatim across services.

### 19.2. Network Paths and Sensitive Data

```text
VPC/application ACK/ECS
  -> private broker endpoint / relevant SDK TLS & credentials
  -> consumer business DB/OSS

Recovery environment:
  -> restricted service identity
  -> read-only OSS event archive
  -> staging topic/sink
  -> approved publish/correction path
```

- Never open public broker/RDS endpoints "for fast replay troubleshooting"—debug Region, VPC, SGs/CIDRs, TLS/CAs, and protocols cleanly.
- **OSS event archives** hold multi-year PII: enforce bucket policies, KMS encryption, object versioning/retention, least privilege, and audits.
- Mask **emails, phone numbers, tokens, and payment PANs** in DLQs/traces/tickets, logging redacted `eventId`s/hashes only.
- Keep AccessKeys, secrets, and signed OSS URLs out of manifests, screenshots, and scripts.
- Honor **privacy deletion/consent rules** across multi-year replays so deleted users never resurrect via old backups.

### 19.3. Audit Retention, Overwrite, and Replay Actions

Log every change to:
1. RocketMQ/Kafka/SMQ **message retention policies**.
2. Kafka offset resets or RocketMQ progress resets.
3. Group creation/deletion, starting position, and subscription edits.
4. DLQ retain toggles, max retries, and DLQ target assignments.
5. DLQ redrives, archive rebuilds, and recovery publishers.
6. Topic/queue/archive/inbox/outbox purges or deletions.
7. Staging-to-production projection cutovers.

Every audit record captures **who, why, scope, UTC timestamps, before/after state, approver, affected event counts, and reconciliation results**.

## 20. FinOps: Hidden Costs of Long Retention and Replays

### 20.1. Approximate Storage Footprint

At **2,000 messages/s**, **2 KiB** average payload, and **7-day** retention:

```text
Messages per day = 2,000 × 86,400 = 172,800,000
Payload bytes per day ≈ 172,800,000 × 2 KiB ≈ 329.6 GiB
Payload bytes for 7 days ≈ 2.25 TiB (excluding overhead)
```

This reflects **raw payload bytes only**, excluding broker metadata, replication, compression, disk/network accounting, and edition billing models. Never fabricate quotes using guessed replication multipliers.

### 20.2. Replay Cost Drivers

| Item | Driver | Mitigation |
|---|---|---|
| Broker storage | Long retention, payload size, DLQs | Align retention with SLOs and legal minimums |
| Broker read/write requests | Rewinds trigger re-reads; redrives trigger writes | Throttle and scope tightly by topic/partition/window |
| Kafka log partitions | Segment replication storage and broker capacity | Avoid over-partitioning indiscriminately |
| DLQ / quarantine | Long-lived bad payloads and retry traffic | Assign owners + prune post-verification while keeping audit metadata |
| OSS event archives | Object counts, API calls, versioning, KMS, retrievals | Compress, partition manifests, apply lifecycle tiers |
| Recovery groups / topics | Temporary broker and consumer compute | Quota staging resources and clean up post-approval |
| ECS / ACK / FC / ECI | Worker CPU/RAM, replicas, invocations | Enforce HPA `maxReplicas` and prevent retry storms |
| RDS / PolarDB / OSS sinks | Extra reads, writes, locks, IOPS, egress | Bound concurrency, batch cleanly, deduplicate |
| Monitoring / auditing | High-volume logs, traces, SLS, CloudMonitor | Sample traces, redact fields, cap log retention |
| Networking | Cross-AZ/Region egress and endpoints | Co-locate Regions matching data residency |
| Incident labor | Repeated manual recovery and reconciliation | Drill runbooks and automate safely |

### 20.3. Increase Retention vs. Archive?

| Scenario | Reasonable option | Trade-off |
|---|---|---|
| Typical 2–6 hour consumer outage | Multi-day broker retention + inbox | Simple with comfortable safety buffer |
| Occasional 2-week outages | Extended broker retention if edition/budget fit | RocketMQ 5.x caps at 30 days; raises storage metering |
| 6-month historical replays | OSS / warehouse event journal | Requires indexing, manifests, replay pipeline, audits |
| Tracing one payment event | Immutable RDS ledger + Message Trace | Broker traces are not permanent sources of truth |
| T+1 event reporting | Event archive + MaxCompute batch/CDC | Higher latency and ETL cost |
| Regional disaster recovery | Multi-Region replicated journal / DR | RPO/RTO bound by topology, conflicts, and spend |

**Never slash retention below real recovery lead times** just to trim storage bills—losing one day of payment events costs far more than annual broker storage. Conversely, holding raw sensitive payloads in brokers for 365 days when audit metadata suffices wastes money and widens risk.

### 20.4. Config Changes Can Disrupt Live Traffic

Changing certain Kafka topic configs initiates **rolling restarts**, forcing reconnects during maintenance windows. Tweaking RocketMQ 5.x retention/DLQ rules likewise carries edition bounds. **Raising TTL today never resurrects segments purged yesterday.**

## 21. Lab Exercise: Offline Consumer, Scoped Replay, and Reconciliation

### 21.1. Environment and Assumptions

Run strictly inside an approved, budgeted **Alibaba Cloud lab account**—never Production:

```text
Region:                  Approved lab Region
Primary broker:          ApsaraMQ for RocketMQ 5.x (NORMAL topic)
Topic:                   orders_replay_lab
ConsumerGroup:           cg_loyalty_replay_lab
Consumer mode:           concurrent delivery
Dead-letter topic:       orders_replay_dlq_lab
DB:                      Lab RDS MySQL (orders, outbox, processed_events)
SDK:                     RocketMQ 5.x gRPC or instance-supported client
Retention:               Verified lab setting >= 24h
Producer events:         20 synthetic OrderPaid events with unique eventIds
Optional Kafka:          1 topic, 2 partitions, group cg_kafka_replay_lab
Optional SMQ:            1 queue, 2 workers, valid TTL/visibility
Optional EventBridge:    event stream over earliest/latest-capable source
Rate limit:              Low within lab quotas; never stress-test Production
```

If live cloud provisioning rights are unavailable, submit **design manifests, SQL queries, simulated timelines, and expected results** clearly labeled without claiming live execution. Where executed live, document edition, Region, SDK, and redacted resource IDs.

### 21.2. Prepare Event Journal and Inbox

Create `outbox_events` and `processed_events` from Sections 13–14 inside **lab RDS** with unique keys and indexes. Emit synthetic events matching:

```json
{
  "eventId": "evt-order-1001-paid-v1",
  "eventType": "OrderPaid",
  "aggregateId": "1001",
  "aggregateVersion": 1,
  "schemaVersion": 1,
  "occurredAt": "2026-11-29T05:00:00Z",
  "data": {
    "orderId": "1001",
    "points": 100
  }
}
```

Prepare 20 unique `eventId`s carrying `expectedDistinctEventIds=20` in your journal manifest. Consumers claim `(consumer_name, event_id)` and **award points in one DB transaction**, ACKing strictly post-commit. Track `processed_count`, `duplicate_suppressed`, and per-user/order totals.

### 21.3. Experiment 1 — Baseline Delivery

1. Provision a RocketMQ `NORMAL` topic and consumer group in the Console (avoid implicit auto-creation).
2. Keep subscription filters identical across group instances.
3. Publish the first 10 events, wait for completion, and verify **10 unique inbox rows** plus matching points.
4. Record send receipts, broker `MessageId`s, business `eventId`s, and group progress.
5. Verify against the **durable business ledger**, never solely consumer callback counts.

### 21.4. Experiment 2 — Pause Consumer and Watch Backlog

1. Stop/scale down the lab consumer without deleting the group or topic.
2. Publish the remaining 10 events and watch `ConsumerLagPerGidTopic` and `ConsumerLagLatencyPerGidTopic` rise.
3. Compute `retention_headroom` from configured retention and oldest pending message age.
4. Resume the consumer, let the remaining 10 process, and confirm **20 total inbox rows** with 0 duplicate effects.
5. Compare actual drain duration against `backlog / net drain rate`, explaining discrepancies from retries, startup delay, and processing latency.

### 21.5. Experiment 3 — Replay an Already-Processed Window

1. Identify the UTC window spanning the first 10 events and confirm it lies within retention.
2. **Isolate external effects** if any unguarded email/payment calls exist.
3. Execute **Reset Consumer Offset → Start from specified time** on the lab group/topic in the Console.
4. Restart the consumer rate-limited; callbacks increase while **inbox rows remain strictly 20** and loyalty points stay unchanged.
5. Log duplicate-suppressed `eventId`s, broker `MessageId`s, and before/after group progress.
6. Apply safety overlap near boundaries rather than assuming microsecond timestamp precision.

### 21.6. Experiment 4 — Poison Messages and DLQs

1. Enable **Retain Dead-letter Messages** on the lab group pointing to a valid DLQ topic (`NORMAL`/`FIFO`).
2. Emit an event carrying `schemaVersion=999` or a controlled validation failure.
3. Set a low lab retry count (if allowed) and watch it land in the DLQ upon exhaustion.
4. Record original `eventId`, pre/post-DLQ broker `MessageId`s, arrival time, and DLQ retention.
5. Patch the consumer/transform and **canary-redrive one event**, confirming the ledger prevents double entries.
6. Verify DLQ visibility depended on enabling retention upfront (OFF risks silent discard).

### 21.7. Experiment 5 — Controlled Kafka Reset (Optional per Access)

1. Provision a 2-partition lab Kafka topic and a group with `enable.auto.commit=false` committing strictly post-DB TX.
2. Publish keyed records, recording per-partition offsets and timestamps.
3. Consume them and log committed offsets alongside `logStart`/`logEnd`.
4. **Stop all consumers**, waiting past `session.timeout.ms` until inactive.
5. Use Console **Reset Consumer Offset → Selected topic → Specified time or partition offset**.
6. Resume and confirm replayed records hit inbox deduplication cleanly without committing ahead of inflight work.
7. **Never run `Latest` resets on important data**—if demonstrating `Latest`, use a disposable no-effect topic documenting skipped records.

### 21.8. Experiment 6 — SMQ Visibility and No-Offset Replay (Optional per Access)

1. Provision a lab SMQ queue checking **`MessageRetentionPeriod`** and `VisibilityTimeout`.
2. Send one event with fixed `eventId`, call `ReceiveMessage`, and intentionally **skip `DeleteMessage`**.
3. Wait past visibility expiry, receive from worker 2, observe the **fresh `ReceiptHandle`**, and verify inbox dedupe.
4. Delete using worker 2's active handle, then confirm `ReceiveMessage` returns empty.
5. From your outbox journal, **publish a fresh message** carrying the same application `eventId` and verify consumer deduplication blocks double effects.
6. Document why Kafka/RocketMQ offset resets do not exist in SMQ.

### 21.9. Experiment 7 — EventBridge / SLS (Optional per Access)

Where permitted, configure an SLS-backed EventBridge stream choosing `earliest`/`latest`, confirm sink arrivals, trigger target failures into a DLQ, and trace `Receive`/`Filter`/`Deliver` inside **Event Tracking** (noting traces cannot substitute for archives). If SLS access is unavailable, submit architecture diagrams and runbooks.

### 21.10. Experiment 8 — Simulated Retention Expiry and Source Backfill

**No need to wait days** for live expiry. Model a 24h broker retention vs. 36h consumer outage losing one day of events, and walk through reconstruction:

```text
Source orders/outbox journal
  -> query eventIds in missing time range
  -> generate recovery manifest + checksums
  -> publish to staging topic with replayRunId
  -> validated consumer inbox/aggregateVersion
  -> reconcile business sink and publish if PASS
```

Distinguish **broker-retained replays** from **journal backfills for expired periods**. Where privacy deletions purged source logs too, document an explicit RPO gap rather than inventing vanished bytes.

## 22. Acceptance Matrix and Recovery Report Template

| ID | Verification | Passing criteria |
|---|---|---|
| T01 | Product differentiation | Never tries Kafka offset resets on SMQ queues or EventBridge buses |
| T02 | Retention inventory | Records exact live settings across RocketMQ, Kafka, SMQ, and EventBridge sources |
| T03 | Time semantics | Distinguishes `occurredAt`, `brokerStoredAt`, `processedAt`, `committedAt` |
| T04 | Group isolation | Rewinding `loyalty` leaves `email` group progress untouched |
| T05 | RocketMQ pause/resume | Resumes from saved group progress within retention |
| T06 | RocketMQ time reset | Re-reads retained events near requested timestamp cleanly |
| T07 | RocketMQ latest reset | Explains **backlog skip** and requires approval upfront |
| T08 | RocketMQ delayed/retry | Knows resets skip direct `scheduled`/`waiting-retry` states |
| T09 | RocketMQ DLQ | Retention ON, distinct DLQ topic, original `eventId` preserved |
| T10 | DLQ `MessageId` | Recognizes broker `MessageId` changes while app `eventId` stays constant |
| T11 | Kafka dual retention | Separates payload retention from group offset metadata retention |
| T12 | Kafka group stop | Verifies all consumers stopped ahead of reset |
| T13 | Kafka partition reset | Scopes resets strictly to impacted topics/partitions |
| T14 | Kafka manual commits | Commits offsets strictly post-DB TX over contiguous completions |
| T15 | Kafka expired logs | Never claims resets recover deleted segments |
| T16 | SMQ visibility | Missing `DeleteMessage` triggers redelivery with fresh `ReceiptHandle` |
| T17 | SMQ `DeleteMessage` | No post-delete rewind; backfills from durable sources |
| T18 | EventBridge tracking | Separates delivery traces from durable event archives |
| T19 | Event stream sources | Applies `earliest`/`latest` strictly per connector and source retention |
| T20 | Durable outbox | Business TX and outbox record commit atomically |
| T21 | Idempotent inbox | Replays yield zero duplicate business effects |
| T22 | Aggregate ordering | Enforces version checks preserving state machine validity |
| T23 | Retention headroom | Calculates margin accurately against repair + drain times |
| T24 | Business reconciliation | Source journal counts match sink totals at cutoffs |
| T25 | Rate limits | Throttled replay protects RDS, OSS, FC, and SLOs |
| T26 | Security & audit | Resets and redrives enforce ownership, approvals, least privilege |
| T27 | FinOps | Models broker retention, DLQs, OSS, groups, compute, egress |
| T28 | Expired-data backfill | Reconstructs cleanly via snapshots + delta journals without fabrication |
| T29 | Incident runbooks | Covers ACK-before-commit, poison pills, expired logs, wrong resets |
| T30 | Cleanup | Removes temporary recovery infra so lingering spend stops |

### 22.1. Evidence Form

```text
Environment / Region / Broker product / edition / SDK:
Incident ID / UTC start / UTC end / detectedAt:
Topic(s) / group(s) / partition(s) / message types:
Broker retention and earliest readable timestamp/offset:
Offset retention and consumer state (where applicable):
Oldest pending message age / retention headroom:
Source event journal/checkpoint/snapshot availability:
Last good business event ID / aggregate version:
Cause: producer, broker, consumer, network, schema or target:
Selected strategy: retry, DLQ, reset, isolated replay or source backfill:
Approval / audit ticket / operator identity:
Replay start/end in UTC / estimated distinctEventIds:
Before and after offsets or group progress:
Canary result / throughput / retry / DLQ / application p99:
Number of events replayed / duplicate suppressed / failures:
Business counts, monetary totals (by currency), state versions:
Data gap and approved RPO impact if any:
Costs by broker, archive, workers, DB, network and monitoring:
Remaining blockers and cleanup action/date:
```

### 22.2. Reporting Without Live Lab Access

When restricted to documentation review without cloud accounts, submit diagrams, sample parameters, calculations, and expected outcomes clearly marking live metrics/IDs **`Not executed / Hypothetical`**. Never fabricate Console screenshots or report untested `PASS` verdicts.

## 23. Production Checklist: Recovering Safely Across Consumer Failures and Expirations

### 23.1. Pre-Incident Design

- [ ] Every event carries a **stable app `eventId`**, `eventType`, `schemaVersion`, `aggregateId`/`version`, and `occurredAt`.
- [ ] Critical producers use transactional outboxes or equivalent atomic publication guarantees.
- [ ] Consumers enforce durable inboxes/idempotency and ACK/commit strictly post-DB commit.
- [ ] External payment/email APIs use provider idempotency keys and timeout reconciliation.
- [ ] Explicit **broker retention policies** exist, never conflated with offset retention or visibility timeouts.
- [ ] Retention spans detection + repair + drain + safety margin.
- [ ] Multi-month replay needs are backed by OSS/journal/snapshot+CDC archives with tested restores.
- [ ] Privacy deletion, legal holds, and retention rules govern archives, DLQs, logs, and inboxes.
- [ ] **FIFO/per-aggregate ordering** or version checks protect stateful workflows.
- [ ] Group subscriptions, filters, and versions are controlled so group swaps never silently skip events.
- [ ] RocketMQ 5.x DLQ retention enabled on critical groups targeting valid dead-letter topics.
- [ ] Kafka manual/auto-commit, rebalance draining, and contiguous watermark tracking verified.
- [ ] SMQ visibility timeouts and `ReceiptHandle` lifecycles tested across worker crashes.
- [ ] EventBridge retries, DLQs, and stream source offsets documented per connector without calling buses archives.

### 23.2. Detection and Response

- [ ] Track producer publish errors, outbox age, and broker/group delivery telemetry.
- [ ] Monitor **lag count + oldest age + retention headroom**, never lag counts alone.
- [ ] Alert on consumer errors, retries, DLQ ingress, and business completeness gaps.
- [ ] Escalate immediately whenever headroom dips below estimated recovery time.
- [ ] Runbooks capture exact topic/group/partition/offset inventories, timezones, SDKs, and Regions.
- [ ] Recovery scopes tightly to affected groups/topics/partitions/windows—never global defaults.
- [ ] Kafka resets confirm all consumers stopped beforehand.
- [ ] RocketMQ resets verify targets sit within retention and never treat `latest` as a fix.
- [ ] Never try resetting `delayed`/`waiting-retry` items or purged log history via offsets.
- [ ] Canary replays run with external side effects disabled or dedupe verified.
- [ ] Rate limits, bounded inflight, and RDS/OSS/FC protections remain active while draining.
- [ ] Audits log operator, approvals, before/after progress, RPO gaps, and reconciliation results.
- [ ] Quality gates validate business sums, aggregate versions, and duplicate suppression.

### 23.3. Permissions and Cost

- [ ] RAM/API privileges for resets, retention edits, and DLQs follow least privilege and approvals.
- [ ] Private VPC endpoints, TLS, secrets, and OSS archive buckets harden access properly.
- [ ] Zero raw PII/secrets appear in routing keys, logs, DLQ triage tickets, or manifests.
- [ ] Estimated costs include retained bytes, redrives, retry amplification, and sink compute.
- [ ] Budget/cost alerts monitor recovery topics, groups, EventBridge streams, OSS archives, and temp workers.
- [ ] Temp recovery resources terminate cleanly post-incident without harming audit/archive data.
- [ ] Periodic drills exercise **offline > TTL, poison DLQ, mistaken offset resets, and source/archive backfills**.

## 24. Official Alibaba Cloud Reference Documentation

References below match **2026** Alibaba Cloud documentation; retention bounds, APIs, message types, reset modes, and pricing vary across Regions, editions, connectors, and releases—always verify live Console settings and RAM permissions beforehand.

### 24.1. ApsaraMQ for RocketMQ 5.x

- [Message storage and cleanup](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/message-storage-and-cleanup) — time-based retention independent of consumption state (2026-03).
- [Usage limits](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/usage-limits) — 24–720h retention, quotas (2026).
- [Instance specifications](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/instance-specifications) — default retention and edition specs (2026).
- [Consumer progress management](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumer-progress-management) — latest/time resets and scheduled/retry limitations.
- [Manage consumer groups](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/manage-groups) — Console resets, skipping via `latest`, 2–3 min pause note (2026-07).
- [ResetConsumeOffset OpenAPI](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/api-rocketmq-2022-08-01-resetconsumeoffset) — group/topic time-based resets and RAM actions (2026-08).
- [Consumption retries](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumption-retries) — Push/SimpleConsumer retry rules and state machine (2026-06).
- [Dead-letter messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/dead-letter-messages) — retention toggle, DLQ topics, new broker `MessageId` (2026).
- [Messages and timestamps](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/messages) — broker storage clocks and retry metadata (2026).

### 24.2. ApsaraMQ for Kafka

- [Reset consumer offsets](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/user-guide/reset-consumer-offsets) — group stop, timestamp/partition/latest resets (2026-09).
- [Manage consumer offsets](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/how-can-i-manage-consumer-offsets-in-the-console) — manual/auto commits and recovery (2026-03).
- [Modify message configurations](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/user-guide/modify-message-configurations) — retention changes and rolling restarts (2026-09).
- [Instance specifications and retention](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/user-guide/instance-specification-configuration-and-management) — message and offset retention by edition (2026).
- [Why expired messages are retained](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/why-is-an-expired-message-retained) — segment-based cleanup (2026-03).
- [Why expired consumer offsets remain](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/why-are-expired-consumer-offsets-retained) — active groups vs. offset metadata lifecycle (2026-08).
- [Consumer lag display may be blank](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/why-is-the-accumulated-messages-value-of-a-group-0-or-empty) — uncommitted or expired offsets (2026-03).

### 24.3. Simple Message Queue (Formerly MNS)

- [SMQ product limits](https://www.alibabacloud.com/help/en/mns/product-overview/limits) — queue/topic retention, sizes, and quotas (2026-05).
- [Extend SMQ message retention](https://www.alibabacloud.com/help/en/mns/support/how-do-i-extend-the-retention-period-of-a-message-in-mns) — 4-day default, queue `MessageRetentionPeriod` 60–604,800 s (2026-06).
- [Message visibility](https://www.alibabacloud.com/help/en/mns/developer-reference/visible-messages) — visible/invisible states, receive/delete, and redeliveries (2026-03).
- [ChangeMessageVisibility](https://www.alibabacloud.com/help/en/mns/developer-reference/changemessagevisibility) — adjusting processing leases.
- [Get started with queues](https://www.alibabacloud.com/help/en/mns/getting-started/get-started-with-queues) — send, receive, delete lifecycle.
- [Get started with topics](https://www.alibabacloud.com/help/en/mns/getting-started/get-started-with-topics) — fan-out subscriptions and destinations.

### 24.4. EventBridge

- [What is EventBridge?](https://www.alibabacloud.com/help/en/eventbridge/product-overview/what-is-eventbridge) — bus, stream, EventHouse, replay concepts (2026).
- [Manage event streams](https://www.alibabacloud.com/help/en/eventbridge/user-guide/manage-event-streams) — source/filter/transform/sink, retries/DLQs (2026-03).
- [Use Simple Log Service as event source](https://www.alibabacloud.com/help/en/eventbridge/user-guide/log-service) — earliest/latest offsets from SLS (2026-03).
- [Event Tracking overview](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-query-overview) — querying Receive/Filter/Deliver traces (2026-08).
- [Query events by ID/time](https://www.alibabacloud.com/help/en/eventbridge/user-guide/query-events) — event inspection and traces (2026).
- [EventBridge feature updates 2026](https://www.alibabacloud.com/help/en/eventbridge/product-overview/2026) — EventHouse and commercial availability.

**Conclusion:** Recoverability means far more than "keep broker messages longer." Teams must know **where bytes still live, what consumers actually committed, whether business side effects remain valid**, and how to throttle re-reads from brokers or durable archives without spawning duplicates or breaking order. Size retention to span real response windows, enable and govern DLQs, scope offset resets strictly under approval, and combine outboxes, inboxes, archives, headroom telemetry, and business reconciliation so **replays** deliver **verifiable recovery**.
