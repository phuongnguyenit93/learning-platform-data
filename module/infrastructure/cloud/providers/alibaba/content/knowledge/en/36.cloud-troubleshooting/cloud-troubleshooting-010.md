# Growing Message Backlogs and Duplicate Consumer Processing on Alibaba Cloud

## 1. Context: Two Symptoms That Often Appear Together

In the `CLOUD_PROVIDERS_ALIBABA` module, Java/Spring Boot applications running on ECS or ACK may publish and consume events via **ApsaraMQ for RocketMQ**, **ApsaraMQ for Kafka**, or **Simple Message Queue (SMQ, formerly MNS)**. A worker processing orders, generating invoices in OSS, updating RDS, and sending notifications may run fine on low-traffic days yet begin accumulating **message backlogs**, experiencing **redelivery/duplicate consumption**, or creating **duplicate business side effects** during network glitches, slow dependencies, container restarts, or improper ACK settings.

This lesson belongs to the **Troubleshooting** chapter and focuses on **"Growing message backlogs and duplicate consumer processing."** Two distinct phenomena must be separated:

- **Growing message backlog**: the rate at which messages are produced or become ready exceeds the rate of **validly processed and acknowledged completions**. Users receive delayed outcomes, and backlogs nearing retention risk losing unprocessed messages.
- **Duplicate consumer processing**: a message is redelivered/re-read, or the same business event appears multiple times. *Re-reading* is normal under **at-least-once** delivery; **creating two invoices, sending two emails, or double-charging** is a business bug that must be prevented via idempotency.

After this lesson, learners can:

1. Read **produce rate, successful-ACK rate, backlog, consumer lag, inflight, oldest-message age, retries, DLQ, offset commit, and visibility timeout**.
2. Separate **RocketMQ 5.x PushConsumer/SimpleConsumer**, **Kafka consumer groups**, and **SMQ/MNS queues**—never applying one broker's ACK/offset rules to all three.
3. Gather evidence using consoles, **CloudMonitor**, **ARMS**, **SLS**, Kubernetes Events, JVM/DB metrics, and message traces.
4. Analyze root causes: producer bursts, offline consumers, capped concurrency, partition skew, poison messages, slow RDS/OSS/HTTP, retry storms, timeouts, ACK/commit errors, and consumer rebalances.
5. Design **at-least-once + idempotent consumers** using unique keys and RDS transactions, and protect external side effects via outbox/idempotency keys.
6. Drain backlogs safely, inspect DLQs/replays, and **never reset offsets just to turn dashboards green** if that drops business data.
7. Write incident runbooks, SLOs/alerts, capacity plans, and safe lab exercises inducing delays/duplicates on dummy data.

**Running scenario:** `order-api` on ACK publishes `order.created` events to a queue/topic; `fulfillment-worker` on ECS/ACK consumes them, inserts a shipment record into RDS, creates an invoice in OSS, and emits a follow-up event. During peak hours, the dashboard shows 240,000 unacknowledged messages, order fulfillment slows down, and customers receive two emails for one order. Operations must determine whether it is **redelivery or the same business event published twice**, and contain data damage before scaling up workers.

> **Safety:** examples use synthetic resources and messages; **never** reset consumer offsets, delete topics/queues, purge DLQs, edit visibility timeouts, or mass-scale concurrency in production without change approval. Throughput/threshold figures are illustrative, and exact metric names/features depend on edition, region, protocol, and SDK. Clearly separate **observed evidence**, **hypotheses**, and **authorized actions**.

## 2. Architecture and Message Lifecycle

### 2.1. End-to-End Path

```mermaid
flowchart LR
    APP["Spring Boot order-api"] --> OUTBOX["RDS transaction + outbox"]
    OUTBOX --> PUB["Outbox publisher"]
    PUB --> MQ["ApsaraMQ RocketMQ/Kafka or SMQ"]
    MQ --> CON["Consumer group / worker ACK-ECS"]
    CON --> DB["RDS: shipment + dedupe ledger"]
    CON --> OSS["OSS / downstream API"]
    CON --> ACK["ACK / commit offset / delete receipt"]
    ACK --> MQ
    MQ --> RETRY["Retry schedule / redelivery"]
    RETRY --> CON
    MQ --> DLQ["DLQ / quarantine where supported"]
    CON -.-> OBS["CloudMonitor + ARMS + SLS"]
    MQ -.-> OBS
```

**Note:** this diagram is conceptual and does not depict an atomic distributed transaction spanning RDS, OSS, and the broker. **RocketMQ ACK, Kafka offset commit, and SMQ DeleteMessage** are distinct operations. Producers and consumers must define clearly when business work is durably committed.

### 2.2. States to Track

| Term | Meaning | Impact on Incidents |
| --- | --- | --- |
| **Ready/visible** | Messages available for consumers to fetch | Steadily rising means consumers cannot keep up |
| **Inflight/invisible** | Delivered to a consumer but not yet acknowledged | High count + rising age indicates slow handlers, stuck threads, or lost ACKs |
| **Processed + acknowledged/committed** | Business logic completed and broker recorded progress | More meaningful throughput signal than raw `receive` rate |
| **Retry/redelivery** | Broker/client re-delivers on failure, timeout, or missing ACK | Normal under at-least-once; increases load and cost |
| **Dead-letter** | Unprocessable message moved to DLQ per retry policy if enabled | Never assume DLQ retention is enabled by default on every plan |
| **Retention** | How long the broker keeps message data per config | Old backlogs risk expiring past retention and losing readability |
| **Consumer group** | Group sharing consumption per subscription semantics | Identify the exact group; never lump unrelated groups' lag together |
| **Business event ID** | Stable ID for a logical event across deliveries | More reliable dedupe key than counting receives |
| **Message ID** | Physical message ID assigned by broker/producer | Two distinct message IDs can carry the same business event, so broker ID alone is insufficient |

**Distinguish three duplication types:**

1. **Broker redelivery**: the exact same physical message/ID is redelivered due to missing ACK or commit.
2. **Producer duplicate**: producer retries or workflow replays emit multiple broker messages sharing one `business_event_id`.
3. **Business duplicate**: consumer executes side effects twice; either case above can trigger it without idempotency.

Seeing the same `message_id` in two log lines **does not prove** two shipments were created; verify the ledger, order ID, and DB/OSS/payment outcomes.

## 3. Backlogs Are an Arrival Rate vs Completion Rate Problem

### 3.1. Queue Equations

Let:

- $\lambda$ be the **rate of newly arriving messages per second** (messages/s).
- $\mu$ be the **rate of business messages validly processed and committed per second**.
- $L(t)$ be the number of unfinished messages at time $t$.

In a simplified model ignoring retries, delayed messages, and partitioning:

```text
L(t + dt) ≈ max(0, L(t) + (lambda - mu) * dt)

If lambda = 1,200 msg/s and mu = 800 msg/s:
  backlog grows ~400 msg/s
  = 24,000 msg/min
  = 240,000 msg after 10 minutes

If backlog is 240,000, ingress drops to 1,000 msg/s,
and consumers achieve 1,600 msg/s:
  net drain rate = 600 msg/s
  theoretical drain time = 240,000 / 600
                         = 400 seconds (~6.7 minutes)
```

This is a **minimal estimate**. Real systems face retries, DLQs, partition skew, throttling, variable message sizes, slow transactions, and consumer polling/caching overhead. Always measure over 1–5 minute windows alongside business-SLI age rather than projecting from one backlog snapshot.

### 3.2. Receive Rate Differs from Completion Rate

Suppose consumers pull 1,500 msg/s yet only 900 msg/s commit cleanly, 400 msg/s fail/retry, and 200 stay inflight: receive metrics look high while **the backlog refuses to shrink**. During investigations, measure at minimum:

- Produce rate by topic and **message type**.
- Receive/delivery attempt rate.
- Successful processing rate **after transaction commit**.
- Broker ACK/commit success and failure rates.
- Retry attempts per business event.
- DLQ/quarantine rate and unacked/inflight counts.
- **Oldest unprocessed age** and end-to-end event latency.

### 3.3. Little's Law and Age

In steady state, $L \approx \lambda \times W$, where $W$ is average time in system. However, during growing backlogs and shifting loads, do not use Little's Law directly to claim SLO compliance. A queue with **just 100 messages** is still severe if oldest message age is 40 minutes against a 2-minute order SLA.

## 4. Comparing RocketMQ, Kafka, and SMQ/MNS Mechanics

| Aspect | ApsaraMQ for RocketMQ 5.x | ApsaraMQ for Kafka | Simple Message Queue (SMQ, MNS) |
| --- | --- | --- | --- |
| Processing unit | Topic, consumer group, queue, Push/SimpleConsumer | Topic, partition, consumer group, offsets | Queue, visible/invisible messages, receipt handle |
| On success | Push: return `ConsumeResult.SUCCESS`; Simple: `AckMessage` | Commit corresponding offset *after* processing | `DeleteMessage` using valid receipt handle |
| On failure | Retries per consumer type/policy; DLQ or discard | Offset not committed → re-read on restart/rebalance; app handles retries | Not deleted; becomes visible again after visibility timeout |
| Backlog metric | `ConsumerLag` = ready + inflight per 5.x docs | End offset minus committed offset per partition | Visible/invisible/delayed counts and message age |
| Causes of reprocessing | Retries, timeouts, lost ACKs, business/producer duplicates | Crash between DB commit and offset commit, rebalance, producer duplicates | Visibility expiry, stale receipt handle, failed `DeleteMessage` |
| Scaling out | By queue/mode, concurrency bounds, ordered MessageGroup | Bounded by active partition count for that group | Add clients within quotas/downstream capacity |
| Specific pitfalls | FIFO head-of-line blocking; DLQ retention may be off | `max.poll.interval.ms`, rebalances, offset reset/retention | `ReceiptHandle` rotates on every receive; visibility timeout |

**Never copy Kafka offset rules onto RocketMQ SimpleConsumer or SMQ.** Likewise, SMQ/RocketMQ SimpleConsumer visibility mechanisms do not substitute for Kafka offset commits.

### 4.1. At-Least-Once Semantics

All three systems can redeliver messages during retries or recovery under specific conditions. Even where **exactly-once transport** is supported in a topology, **it does not guarantee exactly-once side effects across RDS, OSS, and HTTP**. To keep business state safe, consumers must be **idempotent** and track business event IDs in durable storage.

## 5. ApsaraMQ for RocketMQ 5.x: Reading Backlogs and Retries Properly

### 5.1. Distinguishing Ready vs Inflight

Per RocketMQ 5.x dashboards:

```text
consumer_lag = ready_messages + inflight_messages

ready_messages:
  not yet fetched by consumers, currently ready to deliver

inflight_messages:
  delivered to clients, not yet successfully ACKed

consumer_lag_time:
  age of the oldest unfinished message
  (not merely time spent waiting in ready state)
```

In **CloudMonitor**, key metrics include `ConsumerLag`, `ConsumerLagPerGidTopic`, `ConsumerLagLatencyPerGid`, and `ConsumerLagLatencyPerGidTopic`. Compare by **instance/topic/group**; two groups on the same topic track independent progress.

### 5.2. PushConsumer

- SDK automatically fetches, caches, and invokes your listener, which returns `ConsumeResult.SUCCESS` or `ConsumeResult.FAILURE`.
- If the listener throws an exception or exceeds processing time, the SDK marks it failed and retries per policy.
- The listener thread **may still be running** when a timeout triggers—a classic source of duplicate side effects without idempotency.
- Retry intervals typically back off for unordered messages; ordered messages follow different retry rules.
- Measure **listener processing time, local cached message count, thread pools/GC, and retry counts**.

Never equate "received from broker" with "ACKed." Inspect `Consumed / Failed / No Response` traces and SDK logs.

### 5.3. SimpleConsumer

Valid flow:

1. `ReceiveMessage` with `InvisibleDuration` sized to processing time.
2. Execute **durable, idempotent** business work.
3. Call `AckMessage` upon success.
4. If processing runs long, call `ChangeInvisibleDuration` **before invisibility expires**.
5. On crash/missing ACK, the message becomes deliverable again after timeout.

An `InvisibleDuration` that is too short triggers redelivery while the first job still runs; too long delays recovery after consumer crashes. 5.x docs cite a **10s–12h** range for SimpleConsumer under current limits—verify exact version/protocol docs.

### 5.4. Retries, Ordered Messages, and DLQ

**PushConsumer** handles unordered messages via state transitions `Ready → Inflight → WaitingRetry → Ready`; current default max retries is often **16**, with differences between **gRPC 5.x and Remoting 4.x** protocols. Do not apply one retry schedule table to both protocols. **SimpleConsumer** relies on `InvisibleDuration`.

For **FIFO/ordered MessageGroups**, one slow or failing message blocks all subsequent messages in that group; adding consumers beyond parallel group counts will not unblock it. For **Dead Letter Messages** in RocketMQ 5.x, **Retain Dead-letter Messages may default to disabled** in group policies; when off, exhausting retries discards messages. Check this beforehand, especially for payments or order fulfillment.

### 5.5. Steps to Collect Evidence

1. Open **ApsaraMQ for RocketMQ → Instances → Topics/Groups → Dashboard**, choosing the **exact group, topic, and region**.
2. Inspect `Consumer Lag`, `Ready/Inflight`, `Consumer Lag Time`, local caches, send/receive counts, and throttled requests.
3. Open **Message Traces** for a frequently retried `message_id`: delivery timestamps, consumer host, `Consumed/Failed/No Response`, retry counts.
4. Correlate SDK client logs and ARMS/SLS traces by `business_event_id` to see whether handlers committed to DB.
5. For ordered messages, pinpoint the **head-of-line blocking message** and check for deadlocks or long DB transactions.
6. Check group retry/DLQ retention; never set retry limits to 0 or enable discard just to "zero out lag."

Sources: [RocketMQ 5.x monitoring](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/monitoring-and-alerting), [Consumer types](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumer-types), and [Consumption retries](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumption-retries).

## 6. ApsaraMQ for Kafka: Offsets, Lag, and Rebalances

### 6.1. Lag Is Calculated from Committed Offsets

Per topic/partition, approximately:

```text
lag_per_partition = log_end_offset - committed_next_offset

lag_per_consumer_group = sum(lag_per_partition)

Example:
  partition-0: end 1,000; committed 880  => lag 120
  partition-1: end 2,000; committed 1,790 => lag 210
  total lag = 330 messages
```

**Committed offset** usually marks the **next offset to read** (meaning prior offsets are processed)—do not confuse it with last-fetched position. If an app **reads without committing**, dashboards show rising lag even though business writes succeeded. Conversely, **early auto-commit before DB writes finish** makes lag charts look clean while **dropping business work** on crashes.

Offline groups or nonexistent offsets have version/instance-specific semantics; **zero lag on an offline group does not prove everything was consumed**. Check group membership, committed offsets, and monitoring rules.

### 6.2. Why Kafka Consumers Re-Read Records

- DB transaction commits, then **consumer crashes before offset commit**.
- Consumer group **rebalance** triggered by scaling, rolling deploys, missed heartbeats, exceeding `max.poll.interval.ms`, or partition count changes.
- Client auto-commit/async commit misaligned with business transaction boundaries.
- Manual offset reset to the past, or expired offsets falling back to `auto.offset.reset`.
- Producer retries emitting **multiple Kafka records for one business event**.
- Async worker threads committing a later offset **before an earlier record finishes**.

### 6.3. Key Parameters

| Parameter | Impact | Operational Guidance |
| --- | --- | --- |
| `enable.auto.commit` | Commits offsets periodically regardless of business state | For critical flows, prefer manual commit *after* work; weigh throughput trade-offs |
| `max.poll.records` | Max records returned per poll | Size small enough so processing finishes well under poll deadline |
| `max.poll.interval.ms` | Max allowed gap between polls | Slow handlers trigger rebalances; measure latency before bumping |
| `session.timeout.ms` / `heartbeat.interval.ms` | Detects offline consumers | Avoid false evictions without making failure recovery sluggish |
| `max.partition.fetch.bytes` | Bytes fetched per partition | Avoid heap/OOM on large payloads |
| `auto.offset.reset` | Behavior if group lacks valid offset | Never use `latest` to silently skip important backlogs |
| Partition count | Parallelism ceiling per group | With 4 partitions, 20 consumers leave 16 idle in that group |

**Note:** there is no "universal best config." If processing one record takes 2 seconds and `max.poll.records=500` runs sequentially, one batch takes 1,000s—breaching `max.poll.interval.ms=300000` (5 minutes). Shrink batches, speed up handlers, or process asynchronously while **committing offsets in order and bounding inflight records**.

### 6.4. Inspect Before Touching Offsets

- In ApsaraMQ for Kafka, select **instance/topic/consumer group**.
- Inspect topic throughput, `message_accumulation`/`message_accumulation_onetopic` (or edition equivalents), active consumer count, and committed offsets.
- Check rebalance history and app logs for `CommitFailedException`, `RebalanceInProgressException`, long GC pauses, timeouts, and broker throttling.
- Compare DB/HTTP/OSS latencies with Kafka poll/processing metrics; trace records sharing business IDs.
- Check retention: if oldest age approaches data retention, escalate as an urgent data-loss risk.

**Resetting offsets** can **skip or replay massive swaths of data**. Per ApsaraMQ docs, **stop all consumers in the group before resetting**; on a live group, active commits overwrite the reset. Never use `latest` or `earliest` casually just to clear lag alerts.

Sources: [Kafka consumer backlog](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/message-stacking), [Client parameters](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/rules-for-configuring-client-parameters), and [Rebalance details](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/user-guide/view-rebalance-details).

## 7. Simple Message Queue (SMQ, Formerly MNS): Visibility Timeout and Receipt Handles

### 7.1. Receive/Delete Lifecycle

```mermaid
stateDiagram-v2
  [*] --> Visible: Producer sends
  Visible --> Invisible: ReceiveMessage
  Invisible --> Deleted: DeleteMessage(valid ReceiptHandle)
  Invisible --> Invisible: ChangeMessageVisibility
  Invisible --> Visible: Timeout / no successful delete
  Deleted --> [*]
```

When a consumer receives a message, the broker returns a `ReceiptHandle` and marks the message **invisible**. The consumer must call **`DeleteMessage`** after succeeding; if visibility expires first, the message becomes visible again for another consumer.

Each **new receive** generates a **new receipt handle**, so deleting with an old handle fails; inspect **Message Trace** for receive/delete/visibility-change calls and consumer IPs. Visibility timeouts do not enforce exactly-once processing if consumers crash, drop packets, or fail `DeleteMessage` after DB commits.

### 7.2. Metrics and How to Read Them

| CloudMonitor Metric | Meaning | Scenario |
| --- | --- | --- |
| `NumberOfMessagesVisible` | Ready messages waiting | Consumers offline/slow or producer burst |
| `NumberOfMessagesInvisible` | Received messages within visibility window | Stuck handlers, long timeouts, missing deletes |
| `NumberOfMessagesDelayed` | Messages not yet deliverable | Do not mistake normal delayed messages for abnormal backlog |
| Age/retention/receive-delete rates | End-to-end health and latency | Pair with app metrics where broker omits certain latencies |

2026 docs announce legacy fields **`ActiveMessages`, `InactiveMessages`, and `DelayMessages`** in `GetQueueAttributes` are transitioning to return 0—use the **new CloudMonitor metrics** instead of polling legacy API fields.

### 7.3. Size Visibility Timeouts to Processing Latency

Suppose job p99 is **80 seconds** while queue visibility timeout is **30 seconds**:

```text
00s: consumer A receives, handle H1, invisible until 30s
30s: message becomes visible again; consumer B receives, handle H2
40s: consumer A still writing DB / uploading file
80s: consumer A completes business action
90s: consumer B executes the same action again

Fix: idempotent business logic; set adequate visibility
or call ChangeMessageVisibility before expiration.
```

**`ChangeMessageVisibility`** extends visibility from the moment of the API call—it **does not add onto the original remaining duration**. Use bounded heartbeat renewals rather than holding messages indefinitely. For very long jobs, split into smaller checkpointed tasks rather than one multi-hour message.

Sources: [SMQ queue model](https://www.alibabacloud.com/help/en/mns/developer-reference/queue-queue), [ChangeMessageVisibility](https://www.alibabacloud.com/help/en/mns/developer-reference/changemessagevisibility), and [CloudMonitor metrics](https://www.alibabacloud.com/help/en/mns/user-guide/cloudmonitor-metrics).

## 8. Fast Triage Runbook: Where Is the Backlog Growing?

### 8.1. Grouping Symptom Patterns

| Chart Pattern | Priority Hypothesis | Evidence Needed |
| --- | --- | --- |
| Produce jumps 3×, successful ACK flat | Producer burst or real traffic surge | Topic ingress, upstream release/campaign, capacity |
| Normal produce, successful ACK drops to 0 | Consumers offline, auth/network, crash, revoked group | Online group count, Pod/ECS status, errors |
| High receive rate, low successful ACK | Handler failures/retries, slow DB/OSS/HTTP | Retry counts, stack traces, dependency latencies |
| Low ready, very high inflight | Clients pulling without finishing | Thread dumps, DB locks, visibility/ACK deadlines |
| Only one Kafka partition / RocketMQ MessageGroup stuck | Poison message / ordering / head-of-line block | Per-partition/group metrics, message traces |
| Backlog grows alongside Pod restarts | OOM, failed readiness, rebalances | ACK Events, JVM GC, Kafka coordinator logs |
| Low backlog count yet very high oldest age | Small subset stuck, count masks severity | Oldest unprocessed age, ordered queues |
| Backlog starts after consumer deploy | Code regression, schema incompatibility, DB permissions | Git SHA, deployment revision, release logs |
| Produce/receive steady yet duplicate side effects | Broken idempotency or commit ordering | Unique constraints, event ledger, DB/OSS audits |

### 8.2. Decision Tree

```mermaid
flowchart TD
  A["Alert: backlog / duplicate"] --> B["Confirm product + topic + group + region"]
  B --> C{"Consumers online?"}
  C -->|No| D["Restore connectivity / process / permissions"]
  C -->|Yes| E{"High receive, low ACK?"}
  E -->|Yes| F["Find failure / timeout / poison message"]
  E -->|No| G{"Produce > successful throughput?"}
  G -->|Yes| H["Check CPU, DB, partitions, capacity; scale with control"]
  G -->|No| I["Check metrics / offsets / inflight / retention"]
  D --> J["Verify recovery + business invariants"]
  F --> J
  H --> J
  I --> J
  J --> K["Lag age drops and zero business duplicates"]
```

**Critical step:** confirm **which consumer group** is impacted. One topic can feed `billing`, `email`, and `analytics` groups; `analytics` lag does not mean billing is stuck, though it still risks hitting retention and losing analytics data.

## 9. Incident Step 0: Preserve Data and Containment

When duplicate emails, payments, or shipments are detected, do not immediately scale up consumer replicas. Execute:

1. **Open incident:** assign severity by revenue/data impact, incident commander, broker/app/DB owners, and comms channel.
2. **Contain external side effects:** pause only the duplicating consumer group/job per procedure; consider read-only/degraded mode.
3. **Preserve messages and evidence:** never delete/purge topics, purge DLQs, reset offsets, or shrink retention.
4. **Capture baseline:** UTC timestamp, product/region/instance/topic/group, backlog, age, retries, produce/ACK rates, remaining retention.
5. **Check for data corruption/loss:** cross-check RDS business IDs, outbox, OSS object versions, and payment provider ledgers—not just HTTP 200.
6. **Stop bleeding:** if caused by a new code release, roll back the version **while preserving the idempotency ledger and committed data**, and control live workers.
7. **Notify stakeholders/customers** per impact; do not claim "technically recovered" before auditing duplicate business side effects.

A workaround like "ACK everything to clear retries" drops unprocessed events; it is acceptable only if events are **durably persisted into an owned quarantine/DLQ** with retention, a replay plan, and verification.

## 10. Gathering Evidence: Broker → Consumer → Dependency

### 10.1. Minimum Evidence Bundle

```yaml
# Internal incident record schema; not an Alibaba Cloud API.
incident_id: INC-MQ-007
observed_at_utc: "2026-11-29T08:00:00Z"
environment: production
messaging_product: "ApsaraMQ-for-RocketMQ-5x"
instance_id: "<actual-instance-id>"
topic_or_queue: "order-created"
consumer_group: "fulfillment-workers"
consumer_sdk_version: "<actual-version>"
application_git_sha: "<actual-git-sha>"
message_ids_sample: ["<redacted-id>"]
business_event_ids_sample: ["<redacted-event-id>"]
broker:
  produce_rate_msg_s: null
  delivery_attempt_rate_msg_s: null
  success_ack_rate_msg_s: null
  consumer_lag: null
  oldest_message_age_seconds: null
  retry_rate_msg_s: null
  dlq_count: null
application:
  pod_restarts: null
  processing_p95_ms: null
  hikari_pending_connections: null
  db_error_rate: null
business:
  duplicate_side_effects: null
  completed_orders_per_min: null
decision: "investigating"
```

Any `null` field means **unmeasured**—never display `null` as `0` on dashboards. Resource and message IDs may be sensitive; log only required metadata, never PII/payment payloads.

### 10.2. Correlating Four Telemetry Sources

| Source | What to Observe | Limitations |
| --- | --- | --- |
| **ApsaraMQ console / CloudMonitor** | Backlog, oldest age, online groups/throughput, throttling | Metrics may be aggregated/delayed; lacks DB commit state |
| **SLS structured logs** | `business_event_id`, attempt count, exceptions, DB commit outcome | Missing logs if Pod crashes or SLS lags; never log secrets |
| **ARMS traces/JVM** | Dependency latencies, HTTP/RDS/OSS calls, threads, GC, pool saturation | Sampling may miss certain retries |
| **ACK/ECS/RDS metrics** | Pod OOM/restarts, CPU, memory, network, RDS QPS/IOPS/locks | Healthy nodes do not prove consumers are completing work |
| **Business ledger** | Completed event IDs, shipments, payments, invoices | Must check side effects outside DB transactions |
| **ActionTrail / release history** | Config edits, RAM changes, autoscale, Git/deploys | Does not replace broker event traces |

### 10.3. Read-Only Kubernetes Commands

```bash
# Run only in verified cluster and namespace.
kubectl config current-context
kubectl get deployment -n order-production
kubectl get pods -n order-production -l app=fulfillment-worker -o wide
kubectl describe deployment fulfillment-worker -n order-production
kubectl get events -n order-production --sort-by=.lastTimestamp
kubectl top pods -n order-production

# Inspect label-filtered logs only when free of PII/secrets.
kubectl logs -n order-production -l app=fulfillment-worker \
  --since=15m --tail=300 --prefix=true
```

With many Pods and fragmented logs, query SLS by `trace_id`/`business_event_id` rather than assuming "zero errors" from tailing 300 lines on one Pod. Watch for `OOMKilled`, failing liveness probes, HPA scale events, and `Ready` Pods whose consumer threads crashed internally.

## 11. Root Cause Group A: Producer Bursts or Publish Loops

### 11.1. Producers Emitting Too Many Messages

Causes:

- Genuine campaign/import surge exceeding consumer capacity.
- Producer retrying on send ACK timeout, **re-publishing** the same business event.
- App **writes DB and publishes** without an outbox, crashes between steps, and a buggy reconciliation job replays duplicates.
- Event routing loop where a downstream handler re-triggers its own event, amplifying traffic.
- CI deploy altering topics/tags/groups or double-publishing during cutovers.

Checks:

1. Group by `business_event_id` in outbox tables or logs to measure **how many broker messages exist per business event**.
2. Compare producer `send success`, timeouts/retries, topic ingress, and upstream order creation rates.
3. Inspect headers `source_service`, `event_type`, and `correlation_id` for publish loops.
4. For OSS/RDS/EventBridge triggers, check target mappings and fan-out—avoid running webhook triggers and polling jobs emitting identical events.

### 11.2. Stopping Producer Storms Without Losing Requests

Rate-limit non-critical emitters or buffer upstream writes after reviewing business SLAs. For critical business events, use a **transactional outbox** persisting events once with a unique ID and publishing asynchronously with status tracking. Even then, the outbox publisher can emit duplicates if broker ACKs drop—so **consumers must still be idempotent**.

## 12. Root Cause Group B: Slow, Stuck, or Offline Consumers

### 12.1. Diagnosing via Throughput and Saturation

| Signal | Check | Action After Confirming |
| --- | --- | --- |
| Worker CPU > 90%, rising processing p99 | Profile hot methods, GC/heap, JSON parsing, CPU throttling | Optimize code/calls, scale capacity carefully |
| Low CPU yet very high message p95 | RDS locks/pool, OSS/API timeouts, network/DNS | Fix downstream, enforce timeouts/bulkheads—do not scale blindly |
| Sustained HikariCP pending > 0 | DB `max_connections`, slow SQL, `pool size × Pod count` | Optimize SQL/transactions, balance pools; avoid excessive connections |
| Online consumer count = 0 | Process health, RAM/ACL, credentials, network, broker endpoint | Restore connectivity, group subscription/secrets |
| One Kafka partition lag high | Key skew, hot partition, slow record | Inspect business keys, partitioning, ordering |
| One RocketMQ MessageGroup blocked | Ordered message retries/locks/deadlocks | Quarantine poison message per policy without breaking FIFO |
| Receive throttling | Instance quotas, CU/bandwidth, client concurrency | Check quotas/billing/specs before scaling |
| OOM or full GC | Heap/local cache, oversized batches, large payloads | Shrink batches/inflight, fix memory, controlled restart |
| DB committed yet ACK failed | Broker network, expired receipt, Kafka commit/rebalance | Enforce idempotency + restore ACK/offset path |

**Adding workers does not always raise $\mu$.** In Kafka, partition count caps active consumers per group; in ordered RocketMQ, each `MessageGroup` serializes sequentially; and downstream RDS/APIs often act as the true ceiling.

### 12.2. Rough Capacity Estimation

Suppose each worker sustains `100 msg/s` across 8 workers:

```text
consumer_sustainable_rate = 8 × 100 = 800 msg/s

producer_avg_rate = 1,200 msg/s
backlog_growth = 400 msg/s

To drain a 240,000 backlog in 10 minutes:
  required_net_drain = 240,000 / 600 = 400 msg/s
  target_success_rate = 1,200 + 400 = 1,600 msg/s

Needs ~16 workers IF scaling linearly,
HOWEVER verify partition/ordering ceilings, RDS/OSS capacity,
RAM/quotas, connection pools, and retry amplification first.
```

Spinning up 16 workers when RDS handles only 800 writes/s worsens the crash. Scale stepwise (8 → 10 → 12) while tracking **successful ACKs**, DB latency, and error rates before adding more.

## 13. Root Cause Group C: Retry Storms and Poison Messages

### 13.1. What Is a Poison Message?

A message with an invalid schema, missing required fields, forbidden business state, oversized payload, or permanently missing target resource will **fail repeatedly**. Returning failure every time causes:

- RocketMQ retries up to its cap, then moves to DLQ or discards if DLQ retention is off.
- Kafka keeps reprocessing the record if the consumer refuses to commit/skip without a recovery handler.
- SMQ returns the message to visible after visibility timeout, burning receive/delete quotas.

**Never "fix" poison messages by increasing retries indefinitely.** Classify failures:

| Category | Examples | Strategy |
| --- | --- | --- |
| **Transient** | RDS failover, OSS 503, temporary HTTP 429 | Retry with backoff/jitter, capped attempts/deadlines |
| **Capacity/throttling** | Full DB pool, broker receive quota | Lower fetch/concurrency, apply backpressure; never use retries as rate limits |
| **Permanent** | Unsupported schema version, invalid business ID | Move to durable quarantine/DLQ with retention, alert owner, controlled fix/republish |
| **Unknown** | Novel post-deploy exception | Preserve evidence, bound blast radius, investigate before skipping |
| **Non-idempotent side effect** | Payment call timed out after potential charge | Query status by idempotency key before retrying |

### 13.2. DLQ Is Not a Trash Can

A proper DLQ/quarantine captures:

- Source topic/group, `message_id`, `business_event_id`, event type/schema version, failure code.
- First/last failure UTC timestamps, attempt count, trace ID, payload checksum (never expose PII).
- TTL/retention, RAM/ACL permissions, and audit logs.
- **Rate-limited replay tooling** with batch review/approval, idempotency keys, and dry runs.
- Post-replay proof: data invariants and event ledger checks, not just "DLQ = 0."

Never replay an entire DLQ before deploying and verifying the code/schema fix. When a poisoned record blocks FIFO ordering, make an explicit business decision to **skip, compensate, or quarantine and proceed** while preserving ordering guarantees.

### 13.3. Retry Amplification

If producers re-publish 3 times and consumers retry 5 times, a non-deduplicated handler could execute **15 times** for a single business event. Reducing retries lowers load yet never eliminates duplicates entirely; **idempotency is mandatory**.

## 14. Root Cause Group D: Lost ACKs, Out-of-Order Commits, and Timeouts

### 14.1. Three Hazardous Timing Windows

```mermaid
sequenceDiagram
  participant MQ as Broker
  participant C as Consumer
  participant DB as RDS
  MQ->>C: Deliver event E1
  C->>DB: BEGIN + dedupe + business writes
  DB-->>C: COMMIT successful
  Note over C,MQ: Consumer crashes before ACK
  MQ->>C: Redeliver E1
  C->>DB: Check unique ledger, no-op if already committed
  DB-->>C: Already processed
  C->>MQ: ACK/commit progress
```

- **ACK before DB commit:** broker marks done yet DB fails → lost business update.
- **DB commit before ACK:** if ACK fails, broker redelivers → **at-least-once**, safe when handlers are idempotent.
- **External call outside transaction:** payment/email succeeds then consumer crashes → DB ledger alone is insufficient unless external calls use idempotency keys and status queries.

### 14.2. Avoiding False Success

Never return `SUCCESS`/ACK/delete just because an external call was sent without confirming outcome. If downstream times out, query status by business ID or persist a **pending reconciliation** record before acknowledging the broker. ACKing after durably storing a work item in an **internal durable outbox/inbox** with guaranteed retries is safe; ACKing while only buffered in JVM heap is unsafe.

### 14.3. Per-Partition Kafka Commits

When processing Kafka batches across worker threads, **never commit offset $N+1$** while an earlier offset in the same partition is unfinished. Committing past unfinished work and crashing permanently skips those records on restart. Enforce **per-partition completion tracking**, sequential per-partition execution, or a framework with strict contiguous commit semantics.

## 15. Idempotent Consumers with RDS MySQL: Preventing Duplicate Side Effects

### 15.1. Durable, Properly Scoped Deduplication Keys

**Prefer** a producer-generated business event ID minted **once per business event** and preserved across retries. Never use per-attempt IDs or per-request trace IDs as dedupe keys.

Scope keys as `consumer_name + business_event_id` so independent groups like `billing` and `shipping` can each process the event once. Pair with a unique business constraint such as `shipment.order_id` to guard against producers emitting **two event IDs for the same order**.

### 15.2. Example SQL Schema

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(80) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    processed_at TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    PRIMARY KEY (consumer_name, event_id)
) ENGINE=InnoDB;

CREATE TABLE shipments (
    shipment_id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    order_id VARCHAR(80) NOT NULL,
    status VARCHAR(24) NOT NULL,
    created_at TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    UNIQUE KEY uk_shipments_order_id (order_id)
) ENGINE=InnoDB;

CREATE TABLE outbox_events (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    event_id VARCHAR(128) NOT NULL,
    type VARCHAR(120) NOT NULL,
    payload_json JSON NOT NULL,
    published_at TIMESTAMP(3) NULL,
    UNIQUE KEY uk_outbox_event_id (event_id)
) ENGINE=InnoDB;
```

This schema assumes one logical shipment per order; systems supporting split shipments need a more specific **unique business key**. Retain `processed_events` **at least as long as redelivery or DLQ replay windows** (or use a longer-lived ledger); purging ledgers too early allows old replayed events to execute twice.

### 15.3. Executing Dedupe and Business Writes in One Transaction

Pseudocode:

```text
handle(event):
  validate schemaVersion, eventId, businessKey
  begin MySQL transaction
    INSERT INTO processed_events(consumer, eventId)
      # unique violation => another committed processing exists
    INSERT shipment/order state with unique business key
    INSERT outbox event with deterministic id
  commit MySQL transaction

  only after COMMIT:
    ACK RocketMQ / commit Kafka offset / Delete SMQ message

if unique violation:
  rollback current transaction
  verify processed_events for this same consumer/event ID is committed
  ACK as safe duplicate; do not create business side effects

if DB timeout / transient error:
  do not ACK, retry later with backoff

if permanent invalid event:
  persist in durable quarantine with audit & replay owner
  then ACK only if quarantine policy guarantees no lost business work
```

**Atomicity covers only writes inside the same InnoDB transaction.** Never call OSS/payment APIs **inside the DB transaction assuming they roll back with the DB**. Use an outbox dispatcher paired with idempotency keys on external APIs.

### 15.4. Spring Boot Java: `TransactionTemplate` + Ledger

Illustrative skeleton assuming configured `JdbcTemplate`, Spring transaction manager, and DAOs. Production code needs mapping, validation, error classification, and tests tailored to your engine/SDK:

```java
import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class FulfillmentHandler {
    private final JdbcTemplate jdbc;
    private final TransactionTemplate transaction;

    public FulfillmentHandler(JdbcTemplate jdbc,
                              TransactionTemplate transaction) {
        this.jdbc = jdbc;
        this.transaction = transaction;
    }

    public record OrderCreated(String eventId, String orderId) {}

    public void handle(OrderCreated e) {
        requireValid(e);
        try {
            transaction.executeWithoutResult(status -> {
                jdbc.update("""
                    INSERT INTO processed_events(consumer_name, event_id)
                    VALUES (?, ?)
                    """, "fulfillment", e.eventId());

                jdbc.update("""
                    INSERT INTO shipments(order_id, status)
                    VALUES (?, 'REQUESTED')
                    """, e.orderId());

                jdbc.update("""
                    INSERT INTO outbox_events(event_id, type, payload_json)
                    VALUES (?, 'shipment.requested', JSON_OBJECT('orderId', ?))
                    """, "shipment:" + e.orderId(), e.orderId());
            });
        } catch (DuplicateKeyException duplicate) {
            // Do not assume every duplicate key means "already processed."
            Integer count = jdbc.queryForObject("""
                SELECT COUNT(*)
                FROM processed_events
                WHERE consumer_name = ? AND event_id = ?
                """, Integer.class, "fulfillment", e.eventId());
            if (count == null || count != 1) {
                throw duplicate; // conflict on shipment/outbox -> investigate
            }
        }
    }

    private void requireValid(OrderCreated e) {
        if (e == null || e.eventId() == null || e.eventId().isBlank()
            || e.orderId() == null || e.orderId().isBlank()) {
            throw new IllegalArgumentException("Invalid event identity");
        }
    }
}
```

**Code properties:**

- The transaction rolls back atomically if any insert fails before commit; replays see the committed ledger and skip duplicate writes.
- `DuplicateKeyException` could fire on a business unique key instead, so **verify the ledger entry committed** before treating it as a safe duplicate; otherwise investigate or quarantine.
- If DB committed yet broker ACK failed, the next redelivery finds the ledger entry and ACKs safely.
- Outbox dispatchers emitting `shipment.requested` separately can still duplicate on lost broker ACKs, so downstream consumers also need idempotency.
- Under high load, tune indexes, ledger retention, deadlock retries, and batch sizes; this example **does not prove external exactly-once**.
- Validate event schema versions, signatures/authorization, payload sizes, and business state transitions before writing; never log PII payloads.

## 16. Listener Logic Examples for RocketMQ 5.x and Kafka

### 16.1. RocketMQ PushConsumer: ACK Only After Transaction

Listener pseudocode (SDK-version independent):

```java
MessageListener listener = message -> {
    try {
        // Parse message into validated OrderCreated.
        OrderCreated event = deserializeAndValidate(message);
        handler.handle(event);  // COMMIT RDS before returning
        return ConsumeResult.SUCCESS;
    } catch (RetryableProcessingException ex) {
        logSafeFailure(ex);
        return ConsumeResult.FAILURE;
    } catch (Exception ex) {
        // Permanent error: persist to durable quarantine per policy.
        // Never return SUCCESS until safely quarantined.
        logSafeFailure(ex);
        return ConsumeResult.FAILURE;
    }
};
```

**Illustrative fragment:** `OrderCreated`, `deserializeAndValidate`, and `logSafeFailure` are app-defined; `MessageListener` and `ConsumeResult` reflect RocketMQ 5.x PushConsumer interfaces—check imports/SDK versions for your project. With **`SimpleConsumer`**, call `AckMessage` after `handler.handle` finishes rather than returning `ConsumeResult`.

**Important:** returning `FAILURE` forever on permanent errors retries until DLQ or discard per group policy; enable **Retain Dead-letter Messages** and alerts first rather than relying on retries as your primary handling strategy for known invalid events.

### 16.2. Kafka Manual Commit: Process First, Commit Second

**Conceptual structure** of a synchronous consumer; supply real dependencies, credentials, topic names, and full exception handling:

```java
// org.apache.kafka.clients.consumer.KafkaConsumer/ConsumerRecord...
Properties props = new Properties();
props.put("bootstrap.servers", "<approved-broker-endpoint>");
props.put("group.id", "fulfillment-workers");
props.put("enable.auto.commit", "false");
props.put("max.poll.records", "50");
// Add key/value deserializers, TLS/SASL via secret manager,
// and request/session/poll timeouts suited to broker version.

try (KafkaConsumer<String, String> consumer = new KafkaConsumer<>(props)) {
    consumer.subscribe(List.of("order-created"));
    while (running) {
        ConsumerRecords<String, String> batch =
            consumer.poll(Duration.ofSeconds(1));

        for (ConsumerRecord<String, String> record : batch) {
            handler.handle(parseAndValidate(record.value())); // DB COMMIT
            TopicPartition tp =
                new TopicPartition(record.topic(), record.partition());
            consumer.commitSync(Map.of(
                tp, new OffsetAndMetadata(record.offset() + 1)
            ));
        }
    }
}
```

**Not production-complete code:** add imports, deserializers, error handling, rebalance listeners, clean shutdown, and observability. Committing every record lowers throughput; in production, commit in batches **strictly up to the highest contiguous completed offset per partition**. `commitSync` failures can still trigger redelivery, so handlers must remain idempotent.

**Never commit offsets inside `finally`** when handlers fail, and never enable auto-commit while assuming offsets track DB commits.

### 16.3. SMQ Delete Message After Processing

```text
msg, receiptHandle = ReceiveMessage(queue)

try:
    validate and commit business transaction
    DeleteMessage(queue, currentReceiptHandle)
except transient:
    if time_remaining_is_short:
        ChangeMessageVisibility(currentReceiptHandle, approved_duration)
    log failure, leave message for redelivery

# A ReceiptHandle from a prior Receive may have expired
# or become invalid; never delete using a stale handle.
```

Pseudocode only, not literal Java SDK syntax. When a job overruns visibility timeout, the original consumer may still be writing DB while a second consumer picks up the message—idempotency is always required.

## 17. Draining Backlogs Safely: Raising $\mu$ Without Creating New Failures

### 17.1. Recovery Sequence

1. **Confirm root cause and duplicate impact**; contain duplicate side effects first if ongoing.
2. **Heal dependencies:** resolve RDS slow queries/pools/locks, OSS 5xx, HTTP timeouts, RAM/ACLs, or VPC/network issues.
3. **Stabilize code:** roll back buggy workers or deploy idempotency hotfixes via CI/CD with canarying.
4. **Assess capacity:** check partition/MessageGroup counts, node CPU/heap, broker throttling, and downstream QPS headroom.
5. **Scale concurrency stepwise** within bounds (e.g., 8 → 10 → 12), checking successful ACKs, errors, and age.
6. **Throttle producers carefully** if contracts permit; never drop order/payment events.
7. **Quarantine poison messages** under policy with retention, audits, and replay plans.
8. **Track backlog drain:** both message count and oldest age must decline steadily, with flat DLQs.
9. **Reconcile business fallout:** duplicate shipments, invoices, payments, or emails sent.
10. **Close incident** only when data integrity and business latency meet SLOs, not just because lag nears zero.

### 17.2. Safe Scaling Diagram

```mermaid
flowchart TD
    DET["Identified broker/topic/group and error"] --> FIX{"Dependency/code currently failing?"}
    FIX -->|Yes| REPAIR["Fix dependency, idempotency, retries"]
    FIX -->|No| CAP["Capacity analysis"]
    REPAIR --> CAP
    CAP --> LIMIT{"Enough partitions/queue groups & downstream headroom?"}
    LIMIT -->|No| DESIGN["Clear bottleneck, adjust architecture"]
    LIMIT -->|Yes| SCALE["Canary scale, bounded concurrency"]
    DESIGN --> MEASURE["Measure ACK rate, age, errors"]
    SCALE --> MEASURE
    MEASURE --> PASS{"Age dropping, DLQ flat, business safe?"}
    PASS -->|No| STOP["Stop scaling, roll back and investigate"]
    PASS -->|Yes| MORE["Monitor until backlog drains"]
```

**Protect stateful/ordered consumers:** scaling consumers triggers Kafka rebalances or RocketMQ FIFO reassignments, temporarily increasing redeliveries. Respect business invariants and avoid flapping replica counts on jittery alerts.

### 17.3. When Raising Limits Backfires

- Oversized Kafka `max.poll.records` lengthens polls and triggers rebalances.
- High RocketMQ PushConsumer concurrency over a tiny RDS pool multiplies timeouts/retries.
- Adding SMQ receive clients with short visibility timeouts increases overlapping execution.
- Cutting retry intervals to "drain faster" triggers retry storms during dependency outages.
- CPU-based HPA ignores I/O-bound lag and fails to scale.
- Lag-based HPA without max replica / downstream guardrails floods DB connections.

## 18. Offset Resets, Replays, and DLQs: High Data-Loss Risk Actions

### 18.1. Decision Matrix

| Action | Outcome | Risk | Policy |
| --- | --- | --- | --- |
| Kafka reset offset to `latest` | Skips queued backlog | **Drops unprocessed messages**, risking lost orders/payments | Only with business-owner approval, export/backup, and change ticket |
| Kafka reset offset to past | Replays many records | Duplicate side effects | Requires idempotency/replay plan and stopping group before reset |
| Delete queue/topic/DLQ | Destroys messages/evidence | Often unrecoverable from broker | Never do just to clear alerts |
| Change RocketMQ retry/DLQ policy | Alters retry window/caps | Discards, breaks ordering, spikes load | Test per protocol/edition and review |
| Lower SMQ visibility timeout | Faster redelivery | Concurrent duplicate processing | Only after measuring latency with proven idempotency |
| Add many consumers | Higher concurrency ceiling | RDS/OSS saturation, rebalances | Scale incrementally after capacity checks |
| Move to durable quarantine | Isolates poison messages cleanly | Missing ACKs keep retrying; weak storage drops data | Schema, retention, audit, and replay tooling |
| Pause producers | Halts ingress | Upstream business delays | Needs business approval and durable persistence |

### 18.2. Controlled Replay Procedure

1. Define **scope**: topic/partition/group, event IDs, UTC window, and source (DLQ vs broker retention).
2. **Snapshot evidence** and ID lists/checksums without copying sensitive PII payloads to unsecured files.
3. Verify which **side effects** already completed in RDS/OSS/external providers.
4. Test the code/schema fix in staging using masked/synthetic messages.
5. Run a tiny canary replay, verifying idempotency ledgers and business invariants.
6. Ramp batch size/rate within caps without re-triggering downstream overload.
7. Reconcile totals: **newly processed**, **skipped via dedupe**, **failed**, and **unknown**.
8. Preserve audit logs and never purge the original DLQ until retention/verification finishes.

**Never use offset resets as a default fix** for poison messages: Kafka offsets apply **per partition** and skip healthy messages alongside bad ones.

## 19. Monitoring and Alerting: Track Age, Lag, and Data Correctness

### 19.1. Three SLI Groups

**Delivery SLIs:**

- Produce rate, successful ACK/commit rate, consumer lag/backlog trend.
- Oldest unprocessed age, p95 end-to-end delay, event delivery SLA.
- Retry rate, DLQ count, and retention headroom.

**Consumer health:**

- Online consumer count, poll/receive latency, timeouts, local buffers/inflight.
- JVM heap/GC, thread pools, CPU, HikariCP active/pending, HTTP/RDS/OSS latencies.
- Broker/ACL/RAM errors, network disconnects, Pod restarts/rebalances.

**Business correctness:**

- Completed orders, valid emails/invoices issued.
- Duplicate side-effect counts, idempotency suppression counts.
- Outbox publishing delay, unprocessed event age, payment reconciliation.
- Messages **dropped via offset skip** must be 0 unless explicitly approved.

### 19.2. Illustrative Alert Thresholds

| SLI | Lab Threshold | Notes |
| --- | --- | --- |
| Oldest unprocessed age | > 120s for 3 intervals | Better than alerting solely on small message counts |
| Lag growth | > 5,000 msg/min for 5 min | Inspect producer bursts and $\mu$ |
| ACK success rate | < 90% of attempts for 3 min | Inspect retries/DB errors |
| Online consumers | 0 for > 60s while ingress > 0 | Broker/identity/deploy incident |
| DLQ count | > 0 on critical payment/shipping flows | Triage poison message and business impact |
| RDS pool pending | > 0 continuously for 60s | Downstream bottleneck/overload |
| Duplicate payments/shipments | Any confirmed violation | Immediate escalation and containment |
| Kafka rebalances | Anomalous spike over baseline | Inspect polls/GC/deployments |
| Retention headroom | Oldest age approaching retention | Prioritize data preservation over cost optimization |

All thresholds are **examples**, not Alibaba Cloud defaults. For RocketMQ, docs note backlog counts can be noisy; for low-volume time-sensitive flows, rely on **lag time/age**. Separate **message count** and **wait age** alerts, and alert on **missing telemetry** as a loss of observability.

### 19.3. Sample Structured Log

```json
{
  "timestamp": "2026-11-29T08:15:23Z",
  "service": "fulfillment-worker",
  "environment": "staging",
  "product": "RocketMQ-5x",
  "topic": "order-created",
  "consumer_group": "fulfillment",
  "business_event_id": "evt-example-42",
  "message_id": "broker-message-id-redacted",
  "attempt": 3,
  "trace_id": "sample-trace-id",
  "outcome": "already_processed",
  "db_transaction_committed": true,
  "ack_result": "success",
  "processing_ms": 48,
  "error_code": null
}
```

Never log payment card details, access tokens, full customer info, or connection secrets. Propagate a consistent `business_event_id` across produce, consume, and replay.

## 20. Recovery Costs and Capacity Planning

Backlog and duplication costs extend beyond the broker:

- **ApsaraMQ:** instance specs/throughput, message storage/retention, requests, and traffic by edition.
- **ACK/ECS:** extra Pod/node-hours, instance sizing, HPA/Cluster Autoscaler.
- **RDS:** retry/duplicate writes, IOPS/CPU/connections, slow queries.
- **OSS:** PUT uploads, object versions, API calls, storage.
- **SLS/ARMS/CloudMonitor:** log spikes from retries, trace sampling/retention.
- **External APIs:** email/SMS, payment gateway fees, chargeback/customer risks.
- **Engineering/incident effort:** on-call time, data reconciliation, replay tooling, postmortems.

If backlogs stem from retry storms, **scaling consumers increases bills without clearing distinct business events**. Track cost per **valid completed business event**, not raw receive attempts.

```text
cost_per_1m_successful_business_events =
  allocated_messaging_and_processing_cost
  / (completed_valid_business_events / 1,000,000)

retry_amplification =
  total_receive_or_handler_attempts / distinct_business_event_ids

net_drain_rate =
  successful_completed_business_events_per_second
  - new_distinct_business_events_per_second
```

Account for regional pricing, edition differences, and timing—never assume one flat USD rate. Higher retention or DLQ storage fees may be essential to protect data; never delete them mid-incident just to trim bills.

## 21. Hands-On Labs: Handling Backlogs and Duplicates Safely

### 21.1. Lab A — Measuring and Calculating Backlogs

1. Use an **isolated staging topic/queue** or simulator: produce 120 msg/s while consumers sustain 80 msg/s.
2. Over 5 minutes, compute theoretical backlog `(120 - 80) × 300 = 12,000` messages.
3. Measure actual ingress, ACK success, ready/inflight, and oldest age; explain any variance.
4. After checking DB headroom, raise completion throughput to 160 msg/s and estimate drain duration.
5. Record dashboards and verify **actual backlog** falls—not just receive counts rising.

### 21.2. Lab B — Inducing Redelivery Without Duplicate Side Effects

1. Create `processed_events`/`shipments`/`outbox_events` in **staging RDS MySQL or Testcontainers MySQL** using Section 15's schema.
2. Emit `order.created` with `event_id=evt-101`, `order_id=ORD-101`.
3. Simulate a crash/ACK failure **after DB commit** and before broker ACK.
4. Let the broker or test harness redeliver the same event.
5. Confirm **two attempts** yielded only **one shipment** and **one outbox event**.
6. Emit a **new event ID with the same order ID** to exercise the unique business key; confirm the handler enforces business policy without creating a second shipment.

### 21.3. Lab C — Timeout / Rebalance / Visibility

Pick the branch matching your tooling:

- **RocketMQ 5.x SimpleConsumer:** in a test-only group, set `InvisibleDuration` shorter than processing time and watch redelivery; then tune it or call `ChangeInvisibleDuration` before expiry. Never test with handlers causing live external side effects.
- **Kafka:** shrink `max.poll.records` or simulate slow processing in a test group to observe poll interval/rebalance behavior and compare committed offsets pre/post-crash. Never reset production offsets.
- **SMQ:** enqueue a synthetic message, receive without deleting, watch it reappear after visibility timeout, and observe the new `ReceiptHandle`. Test `ChangeMessageVisibility` extension in lab.
- **No cloud account:** run a local simulator/test harness tracking `ready/inflight/ack/redelivery` states and label the run simulated.

### 21.4. Lab D — Poison Messages and DLQ

1. Send an event missing required schema fields to the test queue.
2. Confirm the handler classifies it `permanent` without infinitely retrying DB/HTTP calls.
3. Verify retry policies and **DLQ retention enabled** for your edition/environment.
4. Route the event to durable quarantine with metadata/replay ID, omitting PII payloads.
5. Fix the test consumer schema, replay one approved message, and check ledger and invariants.
6. Never delete queues, DLQs, or reset offsets to wrap up the lab.

### 21.5. Lab E — Incident Report

Template:

```yaml
incident: INC-LAB-MQ-010
product: "RocketMQ-5x-or-Kafka-or-SMQ"
environment: staging
topic_or_queue: "<actual-topic-or-queue>"
consumer_group: "<actual-group>"
hypothesis: "DB timeout reduced successful ACK rate"
baseline:
  produce_rate_msg_s: 120
  successful_ack_rate_msg_s: 120
during_fault:
  produce_rate_msg_s: 120
  successful_ack_rate_msg_s: 80
  estimated_backlog_growth_msg_s: 40
action:
  - "Fix DB bottleneck"
  - "Canary scale after capacity check"
data_integrity:
  duplicate_business_side_effects: 0
  replay_checked: true
results:
  backlog_trend: "decreasing after fix"
  oldest_age_trend: "decreasing after fix"
status: "example-only-not-measured"
```

**Passing criteria:** explains backlogs and redelivery for the **exact broker type**, proves produce rate differs from successful ACK rate, isolates at least one bottleneck, simulates post-commit ACK failure with **zero duplicate shipments**, demonstrates safe quarantine/replay, and avoids data loss from offset resets.

## 22. Operational Checklists and Review Questions

### 22.1. Response Checklist

- [ ] Verified **region, instance, topic/queue, consumer group, environment**.
- [ ] Measured **produce rate, successful ACK rate, lag/age, inflight, retries, and DLQ**.
- [ ] Checked online group status, SDK/app versions, deploys, and recent change timestamps.
- [ ] Correlated logs/traces by `business_event_id` alongside broker message IDs.
- [ ] Separated producer duplicates, broker redeliveries, and duplicate business side effects.
- [ ] Verified DB/OSS/API bottlenecks, HikariCP/GC/CPU, and quotas.
- [ ] Checked Kafka `max.poll.interval.ms`/commits, RocketMQ retries/invisibility, SMQ visibility/receipts.
- [ ] Avoided deleting queues/DLQs, resetting offsets, or scaling consumers blindly.
- [ ] Verified dedupe ledger, unique business constraints, and external idempotency/compensation plans.
- [ ] Verified backoff, quarantine/replay, DLQ retention settings, and audits.
- [ ] Measured recovery via **successful events + oldest age + business correctness**, not delivery attempts.
- [ ] Configured alerts for backlog nearing retention and duplicate business side effects.
- [ ] Filed RCA report, rollback plan, action items, and owners.

### 22.2. Review Questions

1. Can backlogs grow even when `ReceiveMessage` counts rise? Why?
2. Why does RocketMQ `ConsumerLag` separate ready and inflight messages?
3. In Kafka, how do fetched offset and committed offset differ?
4. Why can Kafka auto-commit before a DB transaction finishes lose business operations?
5. How does a Kafka rebalance triggered by exceeding `max.poll.interval.ms` produce duplicates?
6. How does MNS rotating receipt handles on each receive affect `DeleteMessage`?
7. When does RocketMQ SimpleConsumer extend visibility, and how does PushConsumer ACK?
8. Why can one `message_id` be delivered multiple times while creating only one shipment?
9. Is deduplicating by broker message ID enough if a producer emits two messages for one business event?
10. How must a handler behave when consumer ACK fails after DB commit?
11. When does adding consumer replicas fail to reduce backlog and worsen incidents?
12. Why can resetting Kafka offsets to `latest` lose customer orders?
13. How do poison messages and transient RDS failovers differ in retry policy?
14. Why must DLQ retention be verified instead of assumed enabled by default?
15. How do you prove recovery when lag reaches 0 yet payments remain inconsistent?
16. With 240,000 backlog, $\lambda=1{,}000\text{ msg/s}$, and $\mu=1{,}600\text{ msg/s}$, what is the theoretical drain time?
17. How do oldest-message age and message count differ when defining SLOs?
18. Which metrics are needed to compute cost per **one million completed business events**?

## 23. Official References

- [ApsaraMQ for RocketMQ 5.x — Consumer types](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumer-types): PushConsumer, SimpleConsumer, acknowledgments, and timeouts.
- [ApsaraMQ for RocketMQ 5.x — Consumption retries](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumption-retries): retry states, `InvisibleDuration`, group policies, DLQ, and discard behavior.
- [ApsaraMQ for RocketMQ 5.x — Message monitoring and alerts](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/monitoring-and-alerting): `ConsumerLag`, retry/throughput, and CloudMonitor.
- [ApsaraMQ for RocketMQ 5.x — Dashboards](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/dashboards): ready + inflight, oldest latency, and backlog semantics.
- [ApsaraMQ for RocketMQ 5.x — Message traces](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/message-traces): delivery attempts, ACK/failure/no response.
- [ApsaraMQ for RocketMQ 5.x — Troubleshooting](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/troubleshooting): stuck ordered queues and client-side causes.
- [ApsaraMQ for RocketMQ 5.x — Alert rules for accumulation](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/use-cases/configure-the-monitoring-and-alerting-feature-for-risk-warning): alerting on message counts and lag time.
- [ApsaraMQ for Kafka — Message accumulation](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/message-stacking): backlog/offset formulas, causes, and remediation.
- [ApsaraMQ for Kafka — Consumer best practices](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/best-practices-for-consumers): poll loops, partitions, throughput, and errors.
- [ApsaraMQ for Kafka — Client parameter rules](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/rules-for-configuring-client-parameters): auto-commit, poll intervals, fetch/offsets.
- [ApsaraMQ for Kafka — Rebalance details](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/user-guide/view-rebalance-details): rebalance reasons and frequency.
- [ApsaraMQ for Kafka — Reset consumer offsets](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/user-guide/reset-consumer-offsets): stopping consumers requirement and skip/replay risks.
- [ApsaraMQ for Kafka — CloudMonitor](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/user-guide/monitoring-and-alerting): `message_accumulation` and per-instance consumer metrics.
- [Simple Message Queue — Queue model](https://www.alibabacloud.com/help/en/mns/developer-reference/queue-queue): at-least-once, long polling, visibility.
- [Simple Message Queue — ChangeMessageVisibility](https://www.alibabacloud.com/help/en/mns/developer-reference/changemessagevisibility): extending visibility before timeout.
- [Simple Message Queue — Message trace](https://www.alibabacloud.com/help/en/mns/user-guide/message-track): Receive/Delete/ReceiptHandle and retry evidence.
- [Simple Message Queue — CloudMonitor metrics](https://www.alibabacloud.com/help/en/mns/user-guide/cloudmonitor-metrics): visible/invisible/delayed metrics.
- [Simple Message Queue — GetQueueAttributes](https://www.alibabacloud.com/help/en/mns/developer-reference/api-mns-open-2022-01-19-getqueueattributes): deprecation of legacy fields in favor of CloudMonitor.

*Lesson for module `CLOUD_PROVIDERS_ALIBABA`, verified against product documentation through **2026-11-29**. Verify exact SDK/protocol/edition/region and obtain approval before adjusting ACKs, offsets, retries, DLQs, quotas, or billing in production; all lab exercises use synthetic data. This step completes knowledge authoring only and precedes subsequent academic Content QA.*
