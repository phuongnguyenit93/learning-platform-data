# Building a Failure Matrix to Verify Delivery Guarantees

**Chapter:** Delivery Guarantees  
**Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — Building asynchronous messaging systems with RabbitMQ, understanding exchanges, queues, bindings, routing, and sending/receiving via Java/Spring AMQP; practicing publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

An order-processing system has a publisher emitting `OrderCreated` events and a consumer updating inventory. A developer claims: "We use durable queues, persistent messages, publisher confirms, and manual ACK, so it is impossible to lose or double-process an event." That claim **lacks sufficient foundation**. If the connection drops after the broker stores an event but before the publisher receives its confirm, the publisher may resend the same event. If the consumer updates its database and loses the ACK, the broker may redeliver the event. If the exchange finds no matching queue, the publisher may get a confirm ACK for a discarded message. If a queue has TTL or `drop-head` overflow, a message can be confirmed at publish time and still vanish by policy.

To test delivery guarantees rigorously, rather than running a few ad-hoc checks of "publish and see if the queue got a message," you need a **failure-injection matrix**. Every row defines the **fault point**, **pre-fault state**, **possible outcomes**, **evidence to collect**, **invariant to assert**, and **recovery path**. The matrix separates three layers that are often conflated:

- **RabbitMQ-layer delivery:** how a publish is accepted, routed, stored, and delivered.
- **Application-layer processing:** whether a delivery triggers a business side effect.
- **System-wide recoverability:** when an outcome is uncertain, whether a durable source exists to retry, inspect, and deduplicate.

> **Core message:** "At-least-once delivery" does not mean "exactly-once business processing." To verify a guarantee, you must state the **counting unit**, **failure model**, **observation window**, and **prerequisites** explicitly.

## 1. Learning Objectives

After this lesson, you can:

1. Precisely define `at-most-once`, `at-least-once`, and `exactly-once effect` scoped to **logical events**, **queues**, **deliveries**, and **business side effects**.
2. Map the state progression from database/outbox through publish, routing, publisher confirm, consumer delivery, business commit, and consumer ACK.
3. Build matrix rows for network faults, timeouts, crashes, leader failover, queue overflow, TTL, no-route, retries, and dead-lettering.
4. Distinguish **confirmed**, **unconfirmed**, **definitely unrouted**, and **unknown (`UNKNOWN`)** outcomes.
5. Express expected results as a **set of valid possibilities** on network breaks rather than collapsing every timeout into "message lost."
6. Design test oracles backed by `eventId`, `publishAttemptId`, `consumerName`, database state, and logs/metrics rather than queue depth alone.
7. Write a Java RabbitMQ client verifying baseline, redelivery, duplicate publish, and mandatory return scenarios.
8. Configure Spring AMQP with correlation data and manual acknowledgements.
9. Evaluate durability conditions for durable classic/quorum queues, overflow, TTL, and at-least-once dead-lettering.
10. Write test reports stating evidence strength, test limitations, and pass/fail/inconclusive verdicts.

## 2. Three Guarantee Types to Distinguish

### 2.1. At-Most-Once: May Lose, Does Not Actively Redeliver the Same Delivery

Under auto-ack consumption, the broker considers a delivery settled upon dispatch per that mode's semantics. A consumer can die mid-processing, causing **lost business tasks**. This fits workloads tolerating dropped telemetry samples, yet is unsuitable for asserting order processing.

```text
Publish E-01 → Queue → Auto-ack delivery → Consumer crashes
                                    ↓
                    No requeue for this delivery
                    because broker treats it as complete
```

**Terminology bound:** at-most-once for **one queued message** does not prevent a logical event from appearing twice if the publisher itself republishes the same `eventId`.

### 2.2. At-Least-Once: Prioritizes Not Dropping, Accepts Possible Redelivery

A typical architecture:

- Producer persists work durably (e.g., transactional outbox).
- Publisher uses confirms and checks mandatory returns / routing contracts.
- When uncertain whether the broker accepted, producer retries with the **same `eventId`**.
- Queue/replication has suitable durability, with no policy intentionally dropping messages before processing.
- Consumer sends manual ACK **after** business commit; unACKed deliveries can requeue.
- Consumer handles duplicates safely.

```mermaid
flowchart LR
    DB[("DB + Outbox")] --> P["Outbox relay<br/>publish + confirm"]
    P --> X{"RabbitMQ exchange"}
    X --> Q[("Durable / quorum queue")]
    Q --> C["Consumer manual ACK"]
    C --> B[("Business DB<br/>idempotent commit")]
    B -->|"Commit succeeded"| ACK["Consumer ACK"]
    P -.->|"Missing confirm → retry<br/>same eventId"| X
    C -.->|"Crash before ACK → redelivery"| Q
```

At-least-once is **conditional**: broker and downstream eventually recover; developers do not purge/delete queues; retention/TTL/overflow do not intentionally evict messages; durable work sources stay intact; retries are not permanently aborted; permissions and topology remain valid.

### 2.3. Exactly-Once Effect: Business Outcome Is Not Duplicated

"Exactly-once" always begs the question: *exactly once what?*

- A **publish attempt** can send one message to a queue.
- A **logical event** can be published multiple times after reconnects.
- A **queued message** can be delivered multiple times if unACKed.
- A **business side effect** can be made idempotent so it happens once **per business key**, even across multiple deliveries.

Idempotency example:

```text
Logical event: E-101 = reserve stock for order O-101
Publish attempts: P1, P2 (P1 ACK lost)
Consumer deliveries: D1, D2, D3 (D2 crashes before ACK)
Business transaction applied: 1 time

=> At-least-once delivery, effectively-once business effect
   within the designed key and database transaction scope.
```

**There is no automatic "end-to-end exactly-once"** solely from publisher confirms and consumer ACKs. Side effects outside the database, such as emails or payment APIs, need their own idempotency keys or durable workflows.

### 2.4. Scope Summary Table

| Claim | Valid when | Do not extrapolate |
|---|---|---|
| "At-most-once delivery" | Delivery marked done immediately, no retry on consumer death | Producer cannot publish duplicates |
| "At-least-once delivery" | Durable source, confirms, manual ACK, retries, and proper retention exist | Handler runs only once |
| "Idempotent processing" | DB records `eventId` and side effect in one transaction | Zero duplicate deliveries/logs ever occur |
| "Durable queue" | Queue definition survives restarts per config | Unconfirmed transient messages are durable |
| "Persistent message + confirm" | Broker accepted per queue durability rules | Consumer finished or data survives any disaster |
| "Quorum queue" | Quorum replicas accepted message and recovery conditions hold | Survives losing majority or entire storage infra |
| "At-least-once DLX" | Quorum source, valid DLX config, and final target ready | Zero duplicates in DLQ |

## 3. Turning Vague Promises into Verifiable Invariants

Before writing the matrix, define **invariants**. Each invariant applies only within its stated failure model and scope.

| Code | Invariant to verify | Condition |
|---|---|---|
| **I-P1** | Each `eventId` is persisted to a durable outbox in the same DB transaction as the business mutation | DB transaction commits cleanly |
| **I-P2** | Outbox event is not deleted until publisher has valid confirm and routing evidence | Relay has a durable status machine |
| **I-R1** | Unroutable publish to exchange is **not** counted as delivered to business queue | `mandatory=true` and returns/AE inspected |
| **I-Q1** | Confirmed, non-expired/non-overflowed/non-deleted messages are retained per queue fault tolerance | Durable/persistent/quorum config and bounded faults |
| **I-C1** | Consumer does not ACK before business transaction and idempotency marker commit | Appropriate manual ACK / Spring `AUTO` |
| **I-C2** | Duplicate deliveries create no duplicate business effect | Unique key + transaction, or idempotent external target |
| **I-C3** | UnACKed delivery after channel close can be redelivered | Manual ACK, broker detects close/loss |
| **I-D1** | Rejected messages reach valid DLQ or are intentionally marked discarded | DLX bindings, queue policy, retry strategy |
| **I-O1** | A test is marked PASS only with full evidence for its oracle | Logs, traces, DB snapshots, broker metrics |
| **I-O2** | Never infer from NACK/timeout that "all queues definitely received nothing" | Partial routing / unknown outcomes can occur |

### 3.1. Writing Invariants Quantitatively

Instead of "no duplicates":

```text
Given:
  consumer_name = inventory-reserver
  event_id      = E-101
  workload      = reserve stock exactly once per event

Expected after convergence:
  count(processed_events where consumer='inventory-reserver'
                         and event_id='E-101') = 1

  delta(reserved_quantity for order O-101) = requested quantity

Allowed:
  delivery_attempt_count(E-101) >= 1

Not allowed:
  second stock decrement for E-101
```

"Convergence" here means after the system recovers and policy-driven retries have had sufficient time to run. Never enforce a zero-second deadline on an asynchronous system.

### 3.2. Defining Observation Domain and Assumptions

A test specification should record at minimum:

```yaml
scenario_id: F-CONSUMER-AFTER-DB-COMMIT
event_id: E-101
queue: orders.work
queue_type: quorum
publisher_confirms: true
mandatory: true
consumer_acknowledge: manual
idempotency: database-unique-key
fault: consumer_connection_closed_after_db_commit_before_ack
recovery: new_consumer_after_connection_close
assertion: business_effect_count_equals_1
allowed_delivery_attempts: ">= 2"
exclusions: [queue_deleted, retention_expired, majority_storage_loss]
```

This is a **test-case documentation template**, not a YAML file for a worker to create in a repository. Its fields align engineering and operations on exactly what was verified.

## 4. Timeline: Fault-Injection Points

A complete processing chain can define these milestones:

```mermaid
sequenceDiagram
    participant API as Order API
    participant DB as Business DB / Outbox
    participant P as Publisher
    participant B as RabbitMQ
    participant Q as Queue
    participant C as Consumer
    participant S as Side-effect DB

    API->>DB: T0: COMMIT order + outbox E1
    P->>DB: T1: Read E1 to publish
    P->>B: T2: basic.publish(E1)
    B->>Q: T3: Route / accept / persist
    B-->>P: T4: Publisher confirm ACK
    P->>DB: T5: Mark outbox sent
    Q-->>C: T6: Deliver E1
    C->>S: T7: Commit idempotency + business effect
    C-->>B: T8: Consumer ACK
    Note over P,C: Faults in each T0..T8 interval yield different outcomes
```

**Critical testing intervals:**

- **T0–T1:** API process dies after DB commit but before publishing.
- **T2–T3:** publish frame leaves client; broker may not have received it.
- **T3–T4:** broker stored it, yet confirm has not reached publisher.
- **T4–T5:** confirm arrived; relay has not yet marked outbox sent.
- **T5–T6:** message sits in queue, exposed to queue policies/failover.
- **T6–T7:** consumer received it, has not yet committed business work.
- **T7–T8:** business work committed, ACK has not reached broker.
- **After T8:** consumer ACKed; replaying the same event via a new publish can still occur.

At **T3–T4**, an outage prevents the publisher from knowing whether the message is persisted. At **T7–T8**, an outage prevents the consumer from knowing whether the broker received the ACK. These are the two classic **unknown outcome windows**.

## 5. Structuring the Failure Matrix

A useful matrix includes these columns:

1. **ID**: stable identifier for automation/regression.
2. **Fault point**: publisher, network, routing, queue, consumer, DB, DLX, cluster.
3. **Fault injection**: exact fault action; **isolated lab only**.
4. **Pre-fault state**: event committed? confirm arrived? delivery Unacked?
5. **Possible outcomes**: `LOST`, `DUPLICATE`, `REDELIVERED`, `UNKNOWN`, `PARTIAL`, `BLOCKED`, `EXPECTED_DROP`.
6. **Oracle / invariant**: concrete PASS/FAIL condition.
7. **Evidence**: publisher attempt logs, confirms/returns, queue snapshots, inbox/outbox, and business DB.
8. **Recoverability**: requires retry, DLQ, backoff, idempotency, failover, or operator action.

One scenario may have **multiple valid outcomes**. For example, a network partition before confirm: the message **may** or **may not** have been saved by the broker. The only accurate expected result covering both branches is **the publisher cannot conclude**; the system must retain the outbox row and retry safely.

## 6. Matrix A — Publisher and Network Failures

| ID | Fault / timing | Possible outcomes | Invariant and evidence to verify |
|---|---|---|---|
| **P-00** | Baseline: persistent publish, durable queue, confirm ACK, valid route | Broker accepts publish responsibility | Confirm ACK + no-return + `eventId` in queue or consumer log |
| **P-01** | API crashes after DB + outbox commit, before relay reads | Message unpublished at crash time | **I-P1/I-P2**: outbox stays `NEW`; relay recovers and sends |
| **P-02** | Relay crashes before `basicPublish` | Possibly no publish attempt occurred | Outbox not marked `SENT` without confirm |
| **P-03** | Network drops after `basicPublish`, before confirm | `UNKNOWN`: broker may or may not have received | Never assert `LOST`; retry same `eventId`; idempotent consumer |
| **P-04** | Broker stores message yet confirm ACK is lost | Republish can produce 2 queued copies sharing `eventId` | Business side effect occurs once per key |
| **P-05** | Relay receives ACK, dies before marking outbox `SENT` | Outbox stays `NEW` and republishes | Event not lost; duplicate publish tolerated; idempotency PASS |
| **P-06** | Broker sends publisher NACK | Publish unconfirmed; partial delivery possible across multiple queues | Record NACK attempt, retain event; never assume all queues missed |
| **P-07** | Publisher sends to nonexistent exchange | Channel-level error, channel closes | Classify topology/permission error; no hot retry, never mark `SENT` |
| **P-08** | Timeout due to broker flow/disk alarm | `UNKNOWN` or slow, pending builds up | Outstanding window and durable store stay bounded |
| **P-09** | Consumer already succeeded, outbox relay retries sent event | Same logical event seen again | Subscription/aggregate idempotency protects side effect |
| **P-10** | Process restarts mid-batch before confirms | Part of batch may already be queued | Every unconfirmed event stays in outbox for controlled retry |

**Matrix A conclusion:** ensuring no logical event is lost **does not** come from checking whether `basicPublish` throws an exception. It comes from combining **durable source + confirms + safe retries + idempotent consumers**. <https://www.rabbitmq.com/docs/reliability>

### 6.1. P-03: Two Histories Indistinguishable from the Client

```mermaid
sequenceDiagram
    participant P as Publisher
    participant B as Broker
    participant Q as Queue

    Note over P,Q: History A: message never reached broker
    P-xB: basic.publish E1 lost on network
    Note over P: Timeout, no ACK

    Note over P,Q: History B: broker received, ACK was lost
    P->>B: basic.publish E1
    B->>Q: Accept E1
    B--xP: Publisher confirm ACK lost
    Note over P: Timeout, also no ACK
```

The publisher observes the **exact same symptom**: no ACK arrived. If the system chooses **not to retry**, History A loses the event. If it **retries**, History B creates a duplicate. To satisfy **at-least-once**, systems choose to retry and rely on downstream deduplication.

### 6.2. No Default "Exactly-Once Publish" by `messageId`

RabbitMQ does not automatically deduplicate by `messageId`, `correlationId`, `eventId`, or body hash. Two `basicPublish` calls carrying the same `eventId` remain two independent publish attempts.

Therefore the oracle must separate:

```text
logicalEventId=E-101
  publishAttempts = [P-001, P-002]
  queueCopies     = [copy-from-P-001, copy-from-P-002]
  deliveries      = [D-001, D-002, D-003]
  businessEffect  = one database update
```

## 7. Matrix B — Routing, Queue Policies, and Clustering

| ID | Fault / configuration | Possible outcomes | Verification check |
|---|---|---|---|
| **R-01** | No binding; `mandatory=false` | Message may be dropped, confirm still ACKs | Compare routing graph and queue Ready; never equate ACK with routed |
| **R-02** | No binding; `mandatory=true` | `basic.return` then confirm ACK | Record return and confirm for matching `eventId` |
| **R-03** | Alternate exchange routes to parking queue | No return, yet event misses business queue | Inspect AE bindings and parking queue |
| **R-04** | Single fanout publish hits 3 queues | 3 distinct queued copies, 1 per queue | Count per destination queue, not total consumer log lines |
| **R-05** | Multiple bindings reach the same queue | One queued copy per queue per publish | Inspect `messageId` + bindings, ruling out publish retries |
| **Q-01** | Queue has short TTL, no consumers | Message expires, discarded or DLXed | May be **expected drop**; do not conclude broker "lost for no reason" |
| **Q-02** | `max-length` with `drop-head` | Older messages evicted to make room for newer ones | Confirm ACK on older message does not block policy eviction |
| **Q-03** | `max-length` with `reject-publish` | New publishes may NACK | Monitor publisher NACKs and queue depth |
| **Q-04** | Fanout: one queue rejects publish, another accepts | Publisher NACK, yet **partial success** can occur | Check `eventId` in **each destination queue** |
| **Q-05** | Durable queue + persistent message without confirms | Broker crash before persisting can lose it | Test failure window in lab; never assume `durable=true` suffices |
| **Q-06** | Publisher receives confirm for persistent message on durable queue | Broker accepted responsibility per persistence semantics | Test node restart within defined failure model |
| **Q-07** | Quorum queue leader fails while majority survives | Leader election and brief publisher/consumer pause | Verify confirmed messages, quorum health, recovery |
| **Q-08** | Quorum majority lost | Queue cannot continue confirming/delivering normally | Never promise availability or durability beyond fault tolerance |
| **Q-09** | Queue/cluster data deleted or all disk replicas lost | Data loss outside single-node failover model | Never treat publisher confirms as backups |
| **Q-10** | Auto-delete/exclusive queue loses owner connection | Resource disappears after connection close | Distinguish lifecycle policy from durability bugs |

Verification sources: [Publisher Confirms](https://www.rabbitmq.com/docs/confirms), [Queue Length Limit](https://www.rabbitmq.com/docs/maxlength), [TTL](https://www.rabbitmq.com/docs/ttl), [Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues).

### 7.1. R-02: Returned Message and Confirm ACK Can Appear Together

```text
Publisher basic.publish(
    exchange = orders.events,
    routingKey = order.unknown,
    mandatory = true
)

Exchange exists, routes to zero queues:
  → broker basic.return(NO_ROUTE)
  → broker basic.ack (publisher confirm)

Conclusion:
  broker processed the publish request,
  yet no destination queue matched routing.
```

Checking `confirm.isAck()` alone falsely returns PASS. The oracle must verify **both return presence and business routing requirements**. When an AE exists, events may enter a parking queue with no return; inspect topology and expected destination queues.

### 7.2. Q-04: Publisher NACK Does Not Mean Every Queue Failed

RabbitMQ's queue-length documentation confirms: when a publish routes to multiple queues and **one queue rejects** due to `reject-publish` overflow, the broker sends a publisher NACK while other queues **can still enqueue** the message.

```mermaid
flowchart LR
    P["Publish E-42"] --> X{"Fanout exchange"}
    X --> QA[("Queue A full<br/>reject-publish")]
    X --> QB[("Queue B has space<br/>accepts E-42")]
    QA -.->|"One destination rejects"| N["Publisher NACK"]
```

**Result:** "publisher NACK" signals **the entire publish cannot be assumed accepted by every target**; yet assuming "nobody got it" is also wrong. Full retries must pair with per-subscription idempotency.

### 7.3. Quorum Queues: Confirms Only Hold Within the Failure Model

Quorum queues with publisher confirms wait for replication/acceptance per quorum rules. If a minority node dies while majority survives, the queue can elect a new leader and continue after a brief outage. If majority is lost, never promise continued availability. If all storage replicas are deleted or lost, the broker cannot restore lost data like a backup system.

During drills, state explicitly:

```text
queue_type: quorum
members: 3
fault: stop 1 member (minority)
not_the_same_as: stop 2 members (majority lost)
confirm_scope: publishes ACKed before fault
assertion: acknowledged messages eventually available
            after remaining quorum recovers
```

A single-node Docker lab **does not prove** quorum failover. Verifying majority/minority requires a **real multi-node lab cluster** tested against that topology.

## 8. Matrix C — Consumer, ACK, and Business Database Failures

| ID | Fault point | Possible outcomes | Oracle to verify |
|---|---|---|---|
| **C-00** | Baseline manual ACK after DB commit | One delivery and one side effect | DB changed once, ACKed, queue drained |
| **C-01** | Broker auto-ack, consumer dies before DB commit | Business task can be lost | Delivery does not requeue under auto-ack; business effect equals 0 |
| **C-02** | Manual ACK, consumer dies **before** DB transaction | Message can requeue/redeliver | After recovery, handler runs and commits once |
| **C-03** | Manual ACK, DB transaction rolls back, channel closes | Message can redeliver | No partial DB side effect; eventual retry |
| **C-04** | DB committed, consumer dies **before ACK** | Redelivery; handler may run twice | Unique idempotency key; business effect occurs once |
| **C-05** | Consumer calls ACK, connection drops before broker receives | ACK outcome `UNKNOWN`; redelivery possible | No repeated side effect on redelivery |
| **C-06** | Consumer ACKs **before DB commit**, DB then fails | Business work can be lost | Test **must FAIL** the at-least-once processing guarantee |
| **C-07** | Two consumers on one queue, one dies with Unacked | Delivery moves to surviving consumer | Correlate `eventId`/`redelivered`, no double effect |
| **C-08** | Invalid-schema message NACK/requeued infinitely | Retry storm, no forward progress | Bounded retry/poison policy and DLQ exist |
| **C-09** | Consumer ACKs wrong delivery tag / channel | Channel exception; other Unacked deliveries can requeue | Verify error handling, tag scope, and idempotency |
| **C-10** | Spring listener retries internally multiple times | One delivery invokes handler multiple times | Handler side effects are idempotent |
| **C-11** | Handler committed, yet email API send timed out | External side effect may have executed | External idempotency key or state workflow |
| **C-12** | Graceful shutdown with Unacked messages | Some commit/ACK, others requeue | No silent drops; recovery follows policy |

### 8.1. C-04 Is the Most Important Idempotency Test

```mermaid
sequenceDiagram
    participant Q as Queue
    participant C1 as Consumer A
    participant DB as Database
    participant C2 as Consumer B

    Q->>C1: Deliver E-100, redelivered=false
    C1->>DB: Insert processed_events + update stock
    DB-->>C1: COMMIT succeeded
    C1--xQ: ACK never reaches broker
    Note over Q: Message still broker's responsibility
    Q->>C2: Redeliver E-100
    C2->>DB: Insert same unique (consumer,E-100)
    DB-->>C2: Duplicate key: already processed
    C2-->>Q: ACK, do not update stock again
```

**PASS oracle:** two delivery logs may exist, with one `processed_events` row and one business mutation. Never demand "delivery count equals 1," as that is not an at-least-once guarantee.

### 8.2. C-06: A Negative Test Designed to FAIL

If a consumer executes:

```java
channel.basicAck(tag, false);
database.updateStock(event); // fails after ACK
```

the broker may already have removed the delivery and will not requeue after the DB error. **This violates** the "at-least-once business processing" contract. Your matrix must include tests that **catch violations**, not merely happy paths that all pass.

### 8.3. Natural Crashes vs. Intentional Fault Injection

In real outages, steps may or may not have completed when a process is killed. To test `afterCommitBeforeAck` reliably, place a hook/barrier directly after DB commit and before `basicAck`, instead of `sleep(100)` and killing processes at random. Enable fault hooks only in build/test profiles; production must never expose endpoints allowing arbitrary crashes or ACK delays by ID.

## 9. Matrix D — Retries, Dead-Lettering, Retention, and Clustering

| ID | Fault / policy | Possible outcomes | Verification check |
|---|---|---|---|
| **D-01** | Invalid JSON/schema, consumer loops `requeue=true` | Hot loop and rising delivery count per queue/version semantics | Bounded retry/poison policy stops loop |
| **D-02** | Consumer `requeue=false`, DLX has valid route | Message moves to DLQ if broker/target accept | Check DLQ `eventId` and `x-death` |
| **D-03** | `requeue=false` with missing DLX/binding | Message may be dropped | Test passes only if discard behavior is explicitly specified |
| **D-04** | DLX target down under at-most-once strategy | Loss risk when broker republishes to DLX | Never claim default DLX = at-least-once |
| **D-05** | Quorum source at-least-once DLX, target down | Source retains pending dead letters and retries; backlog may grow | Verify source retention and transfer once target recovers |
| **D-06** | Quorum at-least-once DLX retries on ambiguous target confirm | Target may hold duplicates | Idempotency / DLQ consumer avoids duplicate processing |
| **D-07** | Quorum source at-least-once DLX combined with `drop-head` | Does not satisfy at-least-once strategy prerequisites | Enforce `reject-publish` and required configs |
| **D-08** | Switching strategy at-least-once → at-most-once with pending DLs | Pending dead letters may be dropped per docs | Block or alert on dangerous policy edits |
| **D-09** | Retry queue TTL expires | Message dead-letters onward if configured | Monitor transfers, routing, and max attempts |
| **D-10** | Queue max-length causes retry queue to drop messages | Expected loss per policy; may breach SLO | Test retention/backpressure as part of contract |
| **D-11** | Repeated redeliveries hit quorum `delivery-limit` | Message moves to DLQ or gets discarded | Check delivery count, RabbitMQ version, and DLX |
| **D-12** | Operator replays an already-processed DLQ event | New publish attempt, duplicate logical event | Idempotency and replay-identity audit |

Key reminders:

- **Dead-lettering is an internal republish**, which can also fail.
- Standard dead-lettering **does not use internal publisher confirms** between source and DLQ by default.
- Quorum queues support **at-least-once dead-lettering** under specific configs, though retries can create duplicates in the DLQ.
- At-least-once dead-lettering requires **`overflow=reject-publish`** (not `drop-head`) plus additional broker/strategy prerequisites; check docs for your exact version before deploying.
- While the source holds pending dead letters, they **consume queue length/load limits**, potentially causing external publishers to be rejected when full.
- In RabbitMQ 4.3+, `basic.reject` vs `basic.nack` with requeue behave **differently** regarding poison-message delivery counts on quorum queues; test against your actual broker version.

Sources: [Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) and [Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues).

## 10. End-to-End Test Case Design Process

### 10.1. Pick a Concrete Guarantee

Example:

> "Every SQL-committed `OrderCreated` eventually increments reserved inventory once, even if the consumer dies after commit before ACK, provided broker and database recover and the message was not removed by retention/overflow."

This statement states its **scope and preconditions**. It is far stronger than "the app uses manual ACK."

### 10.2. Pick the Fault Boundary and Injection Method

From `T0..T8` in Section 4, pick one boundary. For `T7–T8`, hook right after DB commit and before `basicAck`. Never "kill randomly" and assume you hit the target boundary.

### 10.3. Isolate Test Data

- Use a **dedicated lab vhost** or randomized queue suffixes.
- Each test uses a unique `eventId` and `scenarioId`.
- No competing consumers running on the test queue.
- Disable TTL/overflow in baseline durability tests unless those policies are under test.
- Record broker version, queue type, replication, policies, and consumer settings.
- Use a fresh/reset DB state per scenario so business deltas are clear.

### 10.4. Capture Pre-Fault State

```text
scenario=F-C04
eventId=E-101
outboxStatus=PUBLISHED
publisherConfirm=ACK
queueType=quorum
deliveryCountObserved=1
businessEffectCount=1  # already committed
consumerAckSent=false
faultHook=AFTER_DB_COMMIT_BEFORE_ACK
```

### 10.5. Inject Fault, Recover, and Await Convergence

- Close the exact consumer channel, disconnect a client, or kill the **lab process**.
- Recover the consumer per plan.
- Wait until expected delivery/DB state appears or a **reasonable deadline expires**.
- On timeout, distinguish "liveness FAIL" from "insufficient evidence / test environment not recovered."
- Never promise "zero message loss under all conditions" from one 10-second run.

### 10.6. Evaluate Against the Test Oracle

```text
PASS if:
  eventId from redelivery == original eventId
  businessEffectCount(eventId, consumer) == 1
  consumer eventually ACKs / message no longer pending
  no unhandled DLQ/poison event remains

FAIL if:
  businessEffectCount(eventId, consumer) > 1
  no eventual processing despite healthy restored environment
  event marked SENT without route/confirm evidence
  retry source was discarded without explicit policy
```

### 10.7. State the Evidence Level Explicitly

Three levels can be used:

| Level | What exists? | Permitted claim |
|---|---|---|
| **E1 — Logic simulation** | Unit tests of state machines / retries | Outcome-handling logic works against mocks |
| **E2 — Real lab broker** | Real RabbitMQ, channel close, ACK/NACK, queue snapshots | Delivery mechanics work in lab config |
| **E3 — Cluster fault injection** | Multi-node cluster, proxy/network faults, real DB, state checks | Guarantee verified within the target failure model |

A single-node E2 test cannot claim E3 verification of quorum failover.

## 11. Java AMQP 0.9.1 Lab: Four Scenarios with Explicit Oracles

This lab is self-contained without needing a test framework. It executes **four safely reproducible scenarios** against a lab RabbitMQ broker:

1. **Baseline:** confirmed + mandatory publish, manual consumer ACK.
2. **Redelivery:** consumer reads yet closes channel **before ACK**; new consumer receives redelivery.
3. **Duplicate publish:** emits the **same logical `eventId` twice** to simulate retry after an unclear confirm on the first attempt; consumer sees two copies yet idempotency records one logical event.
4. **Unroutable:** mandatory publish to a direct exchange with no bound queues; verifies **RETURN + publisher confirm ACK**.

**Honest limitations:** scenario 2 uses a **controlled channel close**, not an OS crash or random network drop. Scenario 3 **simulates retry impact** via two intentional publishes rather than losing a real ACK packet. Testing a crash between DB commit and ACK requires dedicated DB hooks from Section 13.

### 11.1. Environment

RabbitMQ AMQP 0.9.1 at `localhost:5672`; JDK 17+. If no broker is running, launch a **dedicated lab container**:

```bash
docker run -d --name rabbitmq-delivery-matrix-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=labuser \
  -e RABBITMQ_DEFAULT_PASS=labpass \
  rabbitmq:4.4.1-management
```

Do not start the container if those ports are already bound. Credentials `labuser/labpass` are strictly for an isolated lab. For production, use secrets/TLS and least privilege; never delete volumes or kill nodes shared with others.

Maven dependency for the AMQP 0.9.1 Java client:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
</dependency>
```

Real projects should follow team dependency management and supported RabbitMQ versions. The program uses the raw Java client so ACK/NACK milestones are explicit.

### 11.2. Program

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

public final class DeliveryGuaranteeMatrixLab {
    private static final long CONFIRM_TIMEOUT_MS = 5_000;

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass");

        String runId = UUID.randomUUID()
                .toString().substring(0, 8);
        String prefix = "lab.delivery." + runId;
        String baselineQueue = prefix + ".baseline";
        String requeueQueue = prefix + ".requeue";
        String duplicateQueue = prefix + ".duplicate";
        String unboundExchange = prefix + ".unbound";

        // Set illustrates idempotency within ONE JVM only.
        // Never use it to claim exactly-once across process crashes.
        Set<String> processedInMemory = new HashSet<>();
        Set<String> returnedIds = ConcurrentHashMap.newKeySet();

        try (Connection connection =
                     factory.newConnection("delivery-matrix-" + runId);
             Channel admin = connection.createChannel();
             Channel publisher = connection.createChannel();
             Channel consumer = connection.createChannel()) {

            admin.queueDeclare(
                    baselineQueue, true, false, false, null);
            admin.queueDeclare(
                    requeueQueue, true, false, false, null);
            admin.queueDeclare(
                    duplicateQueue, true, false, false, null);
            admin.exchangeDeclare(
                    unboundExchange, BuiltinExchangeType.DIRECT, true);

            publisher.addReturnListener(returned -> {
                String id = returned.getProperties().getMessageId();
                returnedIds.add(id);
                System.out.println("RETURN eventId=" + id
                        + " reason=" + returned.getReplyText());
            });

            publisher.confirmSelect();

            // F-BASELINE:
            publishConfirmed(publisher, "", baselineQueue, "E-BASE");
            expectReady(admin, baselineQueue, 1);
            GetResponse baseline = getRequired(consumer, baselineQueue);
            require("E-BASE".equals(messageId(baseline)),
                    "Baseline eventId must match");
            consumer.basicAck(
                    baseline.getEnvelope().getDeliveryTag(), false);
            expectReady(admin, baselineQueue, 0);
            System.out.println("PASS baseline: confirmed + consumed + ACK");

            // F-REDELIVERY:
            publishConfirmed(
                    publisher, "", requeueQueue, "E-REQUEUE");

            try (Channel unfinished = connection.createChannel()) {
                GetResponse first = getRequired(
                        unfinished, requeueQueue);

                require("E-REQUEUE".equals(messageId(first)),
                        "First delivery eventId must match");
                require(!first.getEnvelope().isRedeliver(),
                        "First lab delivery should not be redelivered");

                // Deliberately DO NOT ACK: closing channel makes
                // broker requeue the unacknowledged delivery.
            }

            // Use a different consumer channel to receive again.
            GetResponse again = pollRequired(
                    consumer, requeueQueue, 5_000);

            require("E-REQUEUE".equals(messageId(again)),
                    "Redelivered eventId must match");
            require(again.getEnvelope().isRedeliver(),
                    "Redelivery flag expected after channel close");

            consumer.basicAck(
                    again.getEnvelope().getDeliveryTag(), false);
            expectReady(admin, requeueQueue, 0);
            System.out.println(
                    "PASS redelivery: one publish, multiple deliveries");

            // F-DUPLICATE-PUBLISH:
            // Two publish attempts for the same logical event.
            publishConfirmed(
                    publisher, "", duplicateQueue, "E-DUP");
            publishConfirmed(
                    publisher, "", duplicateQueue, "E-DUP");
            expectReady(admin, duplicateQueue, 2);

            for (int i = 0; i < 2; i++) {
                GetResponse delivery = getRequired(
                        consumer, duplicateQueue);
                String id = messageId(delivery);

                require("E-DUP".equals(id),
                        "Both deliveries must carry same eventId");

                boolean firstTime = processedInMemory.add(id);
                System.out.println("DELIVERY eventId=" + id
                        + " firstLogicalProcessing=" + firstTime);

                consumer.basicAck(
                        delivery.getEnvelope().getDeliveryTag(), false);
            }

            require(processedInMemory.size() == 1,
                    "Only one logical ID should be processed in lab");
            expectReady(admin, duplicateQueue, 0);
            System.out.println(
                    "PASS duplicate publish: 2 messages, 1 logical ID");

            // F-UNROUTABLE:
            // Exchange exists yet has NO queue bindings.
            publishConfirmed(
                    publisher, unboundExchange,
                    "does.not.match", "E-NO-ROUTE");

            require(returnedIds.contains("E-NO-ROUTE"),
                    "mandatory return expected for no-route");
            System.out.println(
                    "PASS unroutable: basic.return + confirm ACK");

            System.out.println("ALL LAB SCENARIOS PASS");
            System.out.println("Lab prefix to clean up: " + prefix);
        }

        // Three durable queues and exchange remain after closing
        // connection. Delete ONLY resources matching this run's
        // printed prefix via UI/CLI once results are recorded.
    }

    private static void publishConfirmed(
            Channel channel, String exchange,
            String routingKey, String eventId) throws Exception {

        AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .contentType("text/plain")
                        .contentEncoding("UTF-8")
                        .deliveryMode(2)
                        .build();

        channel.basicPublish(
                exchange,
                routingKey,
                true, // mandatory: detect unroutable publishes
                properties,
                eventId.getBytes(StandardCharsets.UTF_8));

        // Lab keeps one unconfirmed publish at a time.
        // Confirm ACK can still happen for no-route.
        channel.waitForConfirmsOrDie(CONFIRM_TIMEOUT_MS);
    }

    private static GetResponse getRequired(
            Channel channel, String queue) throws Exception {

        GetResponse response = channel.basicGet(queue, false);
        if (response == null) {
            throw new IllegalStateException(
                    "Expected a delivery in queue " + queue);
        }
        return response;
    }

    private static GetResponse pollRequired(
            Channel channel, String queue, long maxWaitMs)
            throws Exception {

        long deadline = System.nanoTime()
                + maxWaitMs * 1_000_000L;

        do {
            GetResponse response = channel.basicGet(queue, false);
            if (response != null) {
                return response;
            }
            Thread.sleep(25); // Bounded polling in lab only.
        } while (System.nanoTime() < deadline);

        throw new IllegalStateException(
                "No redelivery within timeout: " + queue);
    }

    private static String messageId(GetResponse delivery) {
        return delivery.getProps().getMessageId();
    }

    private static void expectReady(
            Channel channel, String queue, int expected)
            throws Exception {

        int actual = channel.queueDeclarePassive(queue)
                .getMessageCount();

        if (actual != expected) {
            throw new IllegalStateException(
                    queue + ": ready=" + actual
                    + ", expected=" + expected);
        }
    }

    private static void require(boolean condition, String reason) {
        if (!condition) {
            throw new IllegalStateException(reason);
        }
    }
}
```

### 11.3. Expected Output

```text
PASS baseline: confirmed + consumed + ACK
PASS redelivery: one publish, multiple deliveries
DELIVERY eventId=E-DUP firstLogicalProcessing=true
DELIVERY eventId=E-DUP firstLogicalProcessing=false
PASS duplicate publish: 2 messages, 1 logical ID
RETURN eventId=E-NO-ROUTE reason=NO_ROUTE
PASS unroutable: basic.return + confirm ACK
ALL LAB SCENARIOS PASS
Lab prefix to clean up: lab.delivery.<run-id>
```

**Interpretation:**

- Baseline proves the simple path in the **lab configuration**.
- Redelivery proves **one publish** can yield **multiple deliveries**.
- Duplicate publish proves two publish attempts sharing `messageId` create **two queued copies**; the in-memory `Set` **illustrates the algorithm only**, not crash-durable idempotency.
- No-route proves publisher confirm ACK **is not enough** to conclude delivery to the business queue.
- This lab **does not prove** 3-node quorum durability, process-crash database atomicity, or at-least-once DLX.

### 11.4. Notes on Using Oracles in Code

`queueDeclarePassive(...).getMessageCount()` reports **Ready at measurement time**, excluding Unacked deliveries and ACKed message history. The code deliberately runs **no external consumers**, sets no TTL/overflow, and uses fresh queue names so results are clear.

If another consumer or unexpected policy exists, Ready may differ from publish count; never assume RabbitMQ "lost messages" from one snapshot.

## 12. Spring AMQP: Instrumenting to Collect Matrix Evidence

Spring supports correlated publisher confirms, publisher returns, listener acknowledgements, and retries. During tests, instrument **both publisher and consumer**.

### 12.1. Publisher Configuration with Confirms and Returns

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    # Password via SPRING_RABBITMQ_PASSWORD in lab
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 5
        concurrency: 2
```

This assumes Spring Boot with RabbitMQ AMQP 0.9.1. With the `direct` container, some listener properties sit under a different namespace; check your project's framework version.

### 12.2. Recording Publisher Outcomes by `eventId`

```java
import java.util.concurrent.CompletableFuture;

import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class MatrixPublisher {
    private final RabbitTemplate template;

    public MatrixPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public CompletableFuture<CorrelationData.Confirm> publish(
            String eventId, String payload) {

        CorrelationData data = new CorrelationData(eventId);

        // Caller must persist the event in outbox before calling.
        template.convertAndSend(
                "orders.events",
                "order.created",
                payload,
                msg -> {
                    msg.getMessageProperties().setMessageId(eventId);
                    msg.getMessageProperties()
                            .setHeader("eventId", eventId);
                    return msg;
                },
                data);

        data.getFuture().whenComplete((confirm, error) -> {
            if (error != null) {
                recordUnknown(eventId, error);
                return;
            }

            if (!confirm.isAck()) {
                recordNack(eventId, confirm.getReason());
                return;
            }

            if (data.getReturn() != null) {
                recordUnroutable(
                        eventId, data.getReturn().getReplyText());
                return;
            }

            recordBrokerAccepted(eventId);
        });

        return data.getFuture();
    }

    // Pseudocode hooks: application must implement DB/logging.
    private void recordUnknown(String id, Throwable e) { }
    private void recordNack(String id, String reason) { }
    private void recordUnroutable(String id, String reason) { }
    private void recordBrokerAccepted(String id) { }
}
```

**Why not call `recordBrokerAccepted` right after `convertAndSend`?** Because sending does not mean receiving a publisher confirm. `CorrelationData.getFuture()` carries the confirmation; with returns enabled, Spring populates the returned message before completing the confirm future per documented callback rules.

**Limitations:** `record...` methods are illustrative hooks only. Production must update state atomically, handle races across confirm/timeout/reconnect, and never let a stale timeout overwrite an already-confirmed state.

### 12.3. Manual-ACK Consumer with Test-Only Fault Hook

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class MatrixOrderConsumer {
    private final IdempotentOrderService service;
    private final TestFaultHook faultHook;

    public MatrixOrderConsumer(
            IdempotentOrderService service,
            TestFaultHook faultHook) {
        this.service = service;
        this.faultHook = faultHook;
    }

    @RabbitListener(
            queues = "orders.work",
            ackMode = "MANUAL")
    public void onMessage(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();
        String eventId = message.getMessageProperties()
                .getMessageId();

        try {
            service.processOnceInTransaction(eventId, message.getBody());

            // Test-profile hook only: pause/stop after DB commit
            // and before consumer ACK to simulate C-04.
            faultHook.afterCommitBeforeAck(eventId);

            channel.basicAck(tag, false);

        } catch (FatalSchemaException bad) {
            channel.basicReject(tag, false); // DLX if present

        } catch (TransientBusinessException temporary) {
            // Prefer delayed/backoff retry over hot requeue.
            channel.basicNack(tag, false, false);
        }
    }
}
```

Interfaces/classes `IdempotentOrderService`, `TestFaultHook`, `FatalSchemaException`, and `TransientBusinessException` must be **implemented by your application**. This example will not run standalone without them.

**Important:** a fault hook can close/terminate the exact consumer connection to test redelivery, yet **production must never expose an endpoint** able to trigger that by arbitrary `eventId`. If the hook throws after commit while the container's channel stays alive, check whether the container/error-handler sends NACK; a proper C-04 test controls **connection/channel lifecycle** to prove broker redelivery rather than just throwing an exception.

### 12.4. Spring `AUTO` Differs from Broker Auto-Ack

`spring.rabbitmq.listener.simple.acknowledge-mode=auto` means **the container ACKs after the handler succeeds**, unlike `basicConsume(autoAck=true)`. In matrix case C-01 testing **broker-level** auto-ack, the Spring equivalent is `AcknowledgeMode.NONE`, or Java client `basicConsume(..., true, ...)`; never call Spring `AUTO` at-most-once simply because of the word "auto."

## 13. Durable Business-Effect Oracle: SQL Unique Constraint + Transaction

The Java lab's `HashSet` works only inside a single JVM. To verify **process-crash failures**, the test oracle must survive restarts.

### 13.1. Illustrative Schema

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE inventory_reservations (
    order_id VARCHAR(100) PRIMARY KEY,
    reserved_quantity BIGINT NOT NULL
);

CREATE TABLE delivery_test_observations (
    scenario_id VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    attempt_id VARCHAR(100) NOT NULL,
    phase VARCHAR(100) NOT NULL,
    observed_at TIMESTAMP NOT NULL
);
```

`delivery_test_observations` rows should be recorded carefully as **evidence**, never replacing business tables. In real systems, schemas, data types, migrations, and retention must align with platform standards.

### 13.2. Idempotent Transaction

Conceptual PostgreSQL-style SQL:

```sql
BEGIN;

WITH claimed AS (
    INSERT INTO processed_events
        (consumer_name, event_id, processed_at)
    VALUES
        ('inventory-reserver', 'E-101', CURRENT_TIMESTAMP)
    ON CONFLICT (consumer_name, event_id) DO NOTHING
    RETURNING event_id
)
INSERT INTO inventory_reservations (order_id, reserved_quantity)
SELECT 'O-101', 3 FROM claimed
ON CONFLICT (order_id)
DO UPDATE SET reserved_quantity =
    inventory_reservations.reserved_quantity
    + EXCLUDED.reserved_quantity;

COMMIT;
```

**Meaning of `WITH claimed`:** `INSERT ... RETURNING` emits a row only for an **unprocessed `eventId`**. If the unique key exists, the CTE is empty, so `INSERT ... SELECT FROM claimed` neither inserts a reservation nor adds quantity again. Real business logic must also enforce stock availability, quantity checks, concurrency, and order states inside the **same transaction**, rather than blindly adding quantities.

A safe programmatic pattern:

```java
transactionTemplate.executeWithoutResult(tx -> {
    boolean firstProcessing = processedEvents
            .insertIfAbsent("inventory-reserver", event.eventId());

    if (firstProcessing) {
        inventory.reserve(event.orderId(), event.quantity());
    }
});

// After commit succeeds:
// channel.basicAck(deliveryTag, false);
```

`insertIfAbsent` is an illustrative application API that must be backed by unique constraints / SQL capable of resolving multi-consumer contention inside a transaction. The ID condition must also be **subscription-scoped**; event E-101 needs independent processing by inventory and audit, never blocked across services by one global flag.

### 13.3. Oracles Outside the Database

If the side effect is sending an email or capturing a payment, a `processed` row in the DB **does not prove the external service received only one request**. The matrix must add:

- `externalRequestId` / idempotency key accepted by the target service.
- True side-effect count verified via provider audit logs.
- Behavior when the request timed out after the provider executed.
- Retry/backoff/compensation rules when the API lacks idempotency support.

Never claim "exactly-once effect" outside the DB without matching guarantees.

## 14. Safely Rehearsing Network, Broker, and Quorum Faults

Real fault-injection runs only **against privately owned lab resources**. Commands below are **test examples**, never instructions to run on shared company brokers.

### 14.1. Simulating Connection Loss via Channel Close

In Java client, closing a channel before ACK safely verifies requeue without killing the broker:

```java
Channel unfinished = connection.createChannel();
GetResponse delivery = unfinished.basicGet(queue, false);

// Deliberately skip ACK in the lab.
// Close channel so broker releases Unacked delivery.
unfinished.close();

// Another consumer (separate channel) receives and ACKs.
```

**This proves redelivery**, not resilience against a cluster node crash.

### 14.2. Broker Process-Crash Lab Needs a Dedicated Broker

To test Q-05/Q-06 on a single node:

1. Use a **dedicated lab container** with a named volume persisting state across restarts.
2. Double-check container name/ID and queue prefixes; never touch other brokers.
3. Publish persistent messages to a durable queue, distinguishing confirmed from unconfirmed messages.
4. In a controlled fault window, abruptly stop the lab broker (e.g., killing the container process).
5. Restart the **same volume**; compare IDs and publisher/outbox states.
6. Do not expect deterministic loss of unconfirmed messages: they **may** already have flushed to disk before the crash.

Illustrative lab commands:

```bash
# ONLY after verifying this is your private lab broker.
docker kill rabbitmq-delivery-matrix-lab

# Restart the same container, keeping existing volume/data intact.
docker start rabbitmq-delivery-matrix-lab
```

**Note:** `docker kill` induces a process crash, yet without a proper persistent volume, results after restarts or container recreation do not represent a durable queue's failure model. Never run `docker rm -v` / `compose down -v` on environments holding data you want to retain.

### 14.3. Quorum Failover Lab Requires Multiple Nodes

To verify Q-07:

- Cluster of at least three **lab** RabbitMQ nodes, with a quorum queue genuinely spanning three members.
- Publisher writes with confirms, storing `eventId` and confirm timestamps.
- Wait for confirms on a batch of messages, then stop exactly **one** node hosting the leader.
- Observe leader election / quorum health; reconnect publisher/consumer as needed.
- Wait for the remaining majority to recover and inspect confirmed messages within scope.
- Restart the stopped node; observe resync and confirm zero lost business effects.

**Never compare a one-node lab with a three-node cluster and claim the same SLO.** Also never stop two nodes in a three-node cluster expecting majority to survive; that tests loss of quorum and unavailability.

### 14.4. Network Emulation via Proxy Must Target the Right Failure Window

A test proxy like Toxiproxy (if permitted by your organization) can drop connections or inject latency between the **lab app** and lab broker. To prove P-03:

1. Publisher holds a stable outbox ID.
2. Log a marker right before publish/confirm.
3. Inject the fault right after frames leave, before the app observes the confirm.
4. Mark `UNKNOWN` on the client when confirm is lost.
5. Recover and retry the same `eventId`.
6. Count publish attempts, queue copies/deliveries, and business effects.

When unsure whether the broker received the first publish, **never force a conclusion that the message was lost**; report "two outcomes possible; system guarantees zero loss via retry."

## 15. Observing the System via Metrics and Logs

A trustworthy matrix report relies on more than app stdout logs.

| Metric | Role |
|---|---|
| `publisher_publish_attempts_total` | Total publish calls; differs from logical event count |
| `publisher_confirm_ack_total` | Broker-ACKed publishes |
| `publisher_confirm_nack_total` | Broker-NACKed publishes |
| `publisher_returns_total` | Unroutable mandatory publishes |
| `publisher_unknown_outcome_total` | Timeouts / disconnects before confirm |
| `outbox_pending_count` / `outbox_oldest_age_seconds` | Durable pending work and oldest waiting age |
| `queue_messages_ready` | Messages awaiting delivery in queue |
| `queue_messages_unacknowledged` | Dispatched deliveries awaiting ACK |
| `consumer_deliveries_total` | Total consumer deliveries including redeliveries |
| `consumer_redeliveries_total` | Deliveries flagged `redelivered` |
| `consumer_ack_total` / `consumer_nack_total` | Settled / rejected deliveries |
| `business_effects_applied_total` | Side effects actually committed |
| `idempotency_duplicates_suppressed_total` | Duplicate events safely skipped |
| `dlq_messages_ready` / `dlq_oldest_age` | Quarantined backlog awaiting action |
| `quorum_unavailable_events_total` | Quorum unavailability / failover occurrences in clustered setups |
| `queue_overflow_rejects_total` | Policy rejections when queue hits capacity |

**Metric names are instrumentation suggestions**, not claims that RabbitMQ exporters emit these exact names by default. Tag logs/traces with `scenarioId`/`runId`; **never use `eventId` as a Prometheus label** due to cardinality explosion.

### 15.1. Evidence That Can Mislead

| Single piece of evidence | Why it is insufficient |
|---|---|
| Queue `Ready=0` | Messages may be consumed/ACKed, expired/overflowed/dropped, or never routed |
| Publisher confirm ACK | Does not prove right business queue or consumer commit |
| No `basic.return` | Alternate exchange / parking route may exist, or `mandatory` disabled |
| Consumer log "received" | Does not prove DB transaction committed |
| Consumer log "ACK sent" | Connection may have dropped before broker received ACK |
| `redelivered=false` | Publisher may have republished logical event with same `eventId` as a new message |
| One row in `processed_events` | Does not prove external API/email side effects did not repeat |
| Successful node restart | Does not prove broker crash inside the exact failure window was tested |
| Broker currently healthy | Does not prove no partition or quorum loss occurred at failure time |

### 15.2. CLI for Lab Queue/Vhost Inspection

Illustrative read-only commands:

```bash
rabbitmqctl list_queues -p / \
  name type durable messages_ready messages_unacknowledged consumers

rabbitmqctl list_exchanges -p / name type

rabbitmqctl list_bindings -p / \
  source_name destination_name destination_kind routing_key
```

Supported flags vary across RabbitMQ CLI releases; check `--help` if a column name is rejected. With Docker, use `docker exec rabbitmq-delivery-matrix-lab` only for your lab container. On PowerShell, put commands on a single line or use PowerShell's backtick continuation rather than copying Bash's `\`.

## 16. Complete Test Matrix Template for Handover

A test artifact (e.g., spreadsheet or test management record) should include at minimum:

| Column | Example | Purpose |
|---|---|---|
| `ScenarioId` | C-04 | Case identifier |
| `Guarantee` | At-least-once + idempotent effect | Guarantee under test |
| `Environment` | RabbitMQ 4.4 / quorum 3 nodes | Defines failure model |
| `InitialState` | DB committed, delivery Unacked | Defines starting state |
| `FaultHook` | `AfterDbCommitBeforeAck` | Exact injection point |
| `ExpectedOutcomes` | Redelivery; no duplicate business effect | Can permit multiple valid outcomes |
| `RecoverySteps` | Reconnect consumer | Intentional recovery |
| `Evidence` | trace, DB query, broker metrics | Verification method |
| `Invariant` | `effectCount(E-101)=1` | PASS condition |
| `TimeBudget` | 30 s in lab | Liveness bound |
| `Observed` | D1, D2; effect=1 | Measured output |
| `Verdict` | `PASS` / `FAIL` / `INCONCLUSIVE` | Never guess when evidence is missing |
| `Owner` | Messaging team | Issue owner |
| `Reproduction` | Lab command / test name | Reproducibility |
| `Notes` | TTL policy disabled | Document exceptions and noise |

### 16.1. Example of a Fully Populated Test Row

```text
ScenarioId: C-04
Guarantee: at-least-once processing + idempotent effect
RabbitMQ: 4.4, queue=orders.work, type=quorum, members=3
App: inventory-reserver build abc123
Event: E-101 / Order O-101
Precondition: outbox CONFIRMED; manual ACK; DB is healthy
Fault: stop consumer after DB COMMIT before basicAck
Recovery: restart consumer, allow broker redelivery
Expected: delivery attempt count >=2 (when ACK truly withheld)
          business reservation count for E-101 =1
          eventual ACK and queue drain
Observed: attempts=2; processed rows=1; DB delta=3; final Unacked=0
Verdict: PASS for this failure model
Not tested: entire cluster storage loss, payment API timeout, DLX outage
```

If redelivery failed to occur because you **accidentally ACKed before closing the channel**, the case must not PASS; mark it **`INCONCLUSIVE` or `SETUP ERROR`** and inject the fault at the proper point.

## 17. Prioritized Regression Test Suite

You do not need to run the entire matrix on every pipeline. Tier it:

### 17.1. Tier 1 — Every Pull Request (Fast, Deterministic)

- State-machine unit tests: `NEW` → `PENDING` → `CONFIRMED` / `NACK` / `UNKNOWN`.
- Unique key / idempotency inside DB transaction.
- Manual ACK only after commit.
- Invalid schema → reject/DLQ.
- Stable `eventId` across retries.
- Distinguish publisher ACK from returned messages.
- Simulated duplicate publish after confirm timeout.
- Queue declaration/arguments check via lab container integration test.

### 17.2. Tier 2 — Every Build / Staging Release

- Java client against real RabbitMQ testing the four Section 11 scenarios.
- Spring listener rollback/requeue and manual ACK.
- `afterDbCommitBeforeAck` fault hook with real test DB.
- Publisher connection reset with pending outbox items.
- Queue overflow `reject-publish`, TTL, and DLX routing.
- Verify absence of sustained retry storms / CPU spikes.
- Measure recovery lag and DLQ accumulation.

### 17.3. Tier 3 — Periodic Cluster Drills

- Quorum leader failover losing a minority node.
- Publisher confirms during rolling restarts.
- Quorum unavailable when majority is lost; verify clean application backpressure.
- DLX target unavailable then recovered under at-least-once quorum source.
- Cluster alerts, logs, and runbooks.
- Graceful shutdown / scale-down with Unacked messages.
- Restore from backup/DR—a distinct failure model from simple node restarts.

**Never run Tier 3 inside shared CI if it can disrupt another team's resources.** Every test requires an isolated environment and clear rollback/cleanup.

## 18. Misconceptions the Matrix Must Catch

| Misconception | Counterexample test |
|---|---|
| "Publisher ACK means the consumer finished" | P-00 then stop consumer; publisher ACKed yet business effect is still 0 |
| "Durable queue alone stops persistent message loss" | Q-05: crash before confirm / durable write |
| "Timeout means broker never received it" | P-04: confirm lost after broker persisted |
| "One publish guarantees one business effect" | C-04: consumer redelivery after commit |
| "Same `messageId` makes RabbitMQ dedupe automatically" | P-04/P-09: two publish attempts with same `eventId` |
| "Producer NACK means zero queues received it" | Q-04: fanout with one full queue |
| "No return means it reached the intended queue" | R-03: AE parking queue |
| "Spring `AUTO` equals broker auto-ack" | C-01 contrasting Spring `NONE` vs `AUTO` |
| "Infinite requeue fixes bad payloads eventually" | D-01: poison-message loop |
| "Default DLX guarantees at-least-once" | D-04/D-05: target down, comparing strategies |
| "Quorum survives every failure type" | Q-08/Q-09: majority/storage loss |
| "One passing lab run proves every failure mode" | E1/E2/E3 evidence levels |

## 19. Practice Questions and Exercises

### Exercise A — Identifying Expected Outcomes

A publisher sends persistent `E-1` to a durable queue, yet the network drops before the publisher receives a confirm. Choose the correct answer:

1. Broker definitely never received E-1.
2. Broker definitely received E-1.
3. E-1 may or may not have been accepted by the broker; publisher must handle `UNKNOWN`.

**Answer:** (3). Retrying may create a duplicate; not retrying may lose the event.

### Exercise B — Counting Across Four Units

During a drill:

- Logical events: 10.
- Publisher retries 3 events after lost confirms; total publish attempts: 13.
- Some attempts routed successfully; the queue held 12 copies.
- Consumer received 14 deliveries due to redeliveries.
- Database committed 10 business effects.

Explain why **14 deliveries is not automatically a bug**, whereas 11 business effects would indicate an idempotency violation under a one-effect-per-event contract.

### Exercise C — Fixing a Flawed Matrix Row

A test states:

```text
Fault: disconnect publisher after basicPublish
Expected: queue Ready=0
PASS when Ready=0
```

Fix it:

- Which outcomes must **Expected** allow?
- Which **evidence** must be added?
- **After retry**, which invariant must be asserted?
- Why can a single `Ready` snapshot never prove loss?

### Exercise D — Designing a No-Route Test

A fanout exchange has zero bindings. Publisher enables `mandatory=true`.

1. Can the broker send `basic.return`?
2. Can the broker simultaneously send a publisher confirm ACK?
3. If the exchange has an AE routing to a parking queue, how does the test change?
4. If the exchange **does not exist**, is that `NO_ROUTE` or a channel error?

### Exercise E — Describing Post-DB-Commit Side Effects

Consumer C1 commits an inventory deduction and disconnects before ACKing. C2 receives `E-42`. Design the unique key and transaction so C2 ACKs without deducting stock twice. If the side effect calls a payment API, what extra guarantee is required?

### Exercise F — Guarantees Across Multiple Queues

One publish of `E-101` fans out to Q1 and Q2. Q1 triggers `reject-publish` because it is full, while Q2 has space.

1. Can the publisher receive a NACK?
2. Could Q2 already have received `E-101`?
3. If the producer retries, how does Q2 avoid double-processing?
4. What must the matrix assert separately for Q1 and Q2?

### Exercise G — Distinguishing DLX Modes

Given a source quorum queue with at-least-once dead-lettering whose DLX target temporarily loses quorum, state the expected behavior, backlog/duplicate risks, and why you must not switch overflow casually to `drop-head` while dead letters are pending.

### Exercise H — Designing a Regression Suite

From Matrices A–D, select:

- 4 Tier 1 (unit) tests.
- 3 Tier 2 (broker integration) tests.
- 2 Tier 3 (cluster) tests.
- One invariant per test.
- One evidence artifact to verify each.
- One **uncovered** failure mode to report honestly.

## 20. Checklist Before Signing Off on Delivery Guarantees

- [ ] Guarantee explicitly specifies **logical event**, **delivery**, or **business effect**.
- [ ] Prerequisites listed: queue type, durability, persistence, TTL/overflow, broker version.
- [ ] Stable `eventId` schema across publisher retries.
- [ ] Outbox event written in the same DB transaction as the business event where dual-write gaps must be closed.
- [ ] Publisher enables confirms, timeouts, and `UNKNOWN` handling; never marks `SENT` prematurely.
- [ ] Mandatory returns and AE/routing contract checks exist when exact destination delivery is required.
- [ ] Never assumes a publisher NACK means zero target queues received the message.
- [ ] Consumer ACKs only after business commit, never before side effects.
- [ ] Subscription-scoped unique constraints/idempotency implemented.
- [ ] Publisher retries and broker redeliveries distinguished in logs and metrics.
- [ ] Tests place fault hooks directly at the DB-commit/consumer-ACK or publish/confirm boundaries.
- [ ] Never relies solely on queue `Ready=0`.
- [ ] DLX/DLQ verified for routability, retention, failure behavior, and at-least-once strategy where needed.
- [ ] Poison messages have bounded retries/backoff and a terminal stop.
- [ ] Quorum tests explicitly state node/member counts and minority/majority failure models.
- [ ] Tested actual consumer process crash/restart in lab, not merely throwing exceptions.
- [ ] Verified producer timeouts, lost confirm ACKs, channel closes, and no-route handling.
- [ ] Outstanding caps / backpressure prevent retry storms.
- [ ] Every matrix row records `PASS`/`FAIL`/`INCONCLUSIVE` with concrete evidence.
- [ ] Explicitly documents **what was not verified**.
- [ ] Logs/traces redact sensitive payloads; metrics avoid high-cardinality `eventId` labels.
- [ ] Fault-injection tests run exclusively on privately owned lab resources.
- [ ] Cleaned up test queues/exchanges/prefixes without purging or deleting shared volumes.

## 21. Summary and References

**Six core conclusions:**

1. **A delivery guarantee is not a boolean.** Distinguish "no lost logical events," "possible redelivery," "one business effect per `eventId`," and "quorum tolerates one node loss."
2. **Failure matrices must target ambiguous windows:** publish accepted yet confirm lost; business committed yet consumer ACK lost.
3. **At-least-once requires the full chain:** durable source, confirms, routing checks, suitable queues/retention, controlled retries, manual consumer ACK, and idempotency.
4. **One fault can have multiple valid outcomes.** Timeouts/disconnects do not prove loss, and fanout NACKs do not prove all queues rejected.
5. **Queue policies and dead-letter strategies belong to the delivery contract.** TTL, overflow, at-most-once DLX, or losing quorum majority can alter expected outcomes.
6. **A single lab run does not prove the whole system safe.** Combine unit, broker integration, cluster failover, and DB idempotency tests, reporting evidence limits honestly.

Official documentation to read alongside your deployed broker and client versions:

1. [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): publisher reconnect/retry, consumer redelivery, message safety, and idempotency.
2. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher ACK/NACK, mandatory return ordering, manual ACK, redelivery after connection loss.
3. [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publisher returns, confirm strategies, flow control, routing, and invalid exchanges.
4. [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, quorum safety, leader failover, at-least-once dead-lettering, and duplicate caveats.
5. [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): DLX safety, republishing, and at-least-once prerequisites.
6. [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): `drop-head`, `reject-publish`, partial routing when one queue rejects.
7. [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl): message expiry and expected-drop conditions.
8. [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, reconnection, and acknowledgement timeouts.
9. [RabbitMQ — Java Client API Guide](https://rabbitmq.github.io/rabbitmq-java-client/api/current/): consumer callbacks, channel lifecycle, automatic recovery, and publisher confirms.
10. [RabbitMQ Tutorial #7 — Publisher Confirms (Java)](https://www.rabbitmq.com/tutorials/tutorial-seven-java): per-message, batch, and asynchronous confirms.
11. [Spring AMQP — AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `CorrelationData`, returns, publisher confirms, and error reporting.
12. [Spring AMQP — Listener Acknowledgement](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): differences between Spring `AUTO`, `MANUAL`, and `NONE`.
13. [Spring AMQP — Asynchronous Listener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): ACK/NACK after async completion and error policies.

When **building a failure matrix aligned to exact boundaries and verifying via `eventId`, broker confirms, consumer deliveries, outbox/inbox, and business databases**, vague claims of "no lost messages" turn into measurable, repeatable guarantees with clear boundaries—the foundation for operating reliable RabbitMQ systems in practice.
