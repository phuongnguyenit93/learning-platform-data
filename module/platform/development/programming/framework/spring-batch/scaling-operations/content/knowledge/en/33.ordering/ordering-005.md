# Sequence Numbers in Messages

## 1. Scenario: All Messages Arrive, Yet Results Are Still Wrong

Suppose a Spring Batch system processes account balance changes using remote chunking. The manager reads three sorted events and dispatches them through a message broker:

```text
Account ACC-42:
  sequence = 101: open period, balance = 1,000
  sequence = 102: debit 200
  sequence = 103: credit 50

Manager publishes:      101 -> 102 -> 103
Worker receives:        101 -> 103 -> 102
Worker commits:         103 -> 101 -> 102  (if processed concurrently without constraints)
Expected result:        850, per business rules and without duplicate processing
```

Even when **all three messages are delivered successfully**, workers may commit **out of order**. If a message is redelivered, the physical processing count can even exceed three. For events like “set state”, “transition order from CREATED to PAID then SHIPPED”, or “post ledger entries by period”, out-of-order processing corrupts data.

A **sequence number** is ordering metadata **within a defined scope**. It helps detect missing, duplicate, late, or out-of-order messages, but **has no magical power** to force brokers, executors, writers, and databases to commit in order.

This lesson belongs to the **Ordering** chapter in the **SPRING_BATCH_SCALING_OPERATIONS** module. When scaling Spring Batch via multi-threaded steps, parallel steps, partitioning, remote chunking, and distributed workers, sequence numbers must be designed alongside correlation, retry/restart, backpressure, and transaction guards.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **sequence number**, **correlation ID**, **message ID**, **sequence size**, **Kafka offset**, and **business version**.
2. Determine the ordering scope to guarantee: **system-wide, per `JobInstance`, per partition, per entity/key, or a finite message group**.
3. Understand how Spring Integration uses `correlationId`, `sequenceNumber`, and `sequenceSize` for aggregators/resequencers.
4. Distinguish transport-layer sequence headers from Spring Batch Integration's `ChunkRequest.getSequence()`.
5. Handle duplicates, gaps, out-of-order arrivals, late replies, and post-commit crashes without corrupting the sink.
6. Design keyed readers/partitioners and writers that both scale and remain restartable.
7. Test ordering through failure injection rather than assuming guarantees from FIFO or `ORDER BY`.

## 2. “Ordering” Is a Contract, Not a Generic Property

Before attaching sequence numbers to messages, answer these questions:

- **What unit must be ordered?** Events for the same account, or **every** event in a batch?
- **What is the order based on?** Source commit order, business order, log append order, or manager publish order?
- **Who must preserve the order?** Broker delivery, worker processing, **database commits**, output files, or the final consumer?
- **What happens on a gap?** Wait, retry, quarantine, skip per business rule, or fail the job?
- **What happens on replay?** Which key identifies an old message? Where is applied progress stored?
- **Does the contract hold across restarts?** Same `JobInstance`, snapshot, partition mapping, and sequence namespace?

For example, a batch job building **per-account balance projections** may require ordering only **within each account**. Two different accounts can be processed concurrently without conflict:

```text
Account A: A#1 -> A#2 -> A#3
Account B: B#1 -> B#2 -> B#3

Valid:
  A#1 | B#1 | B#2 | A#2 | A#3 | B#3

Invalid if business requires A in exact sequence:
  A#1 | A#3 | A#2
```

Forcing a **single global sequence** across all accounts can slash throughput by serializing naturally independent work. Always pick **the narrowest ordering scope that satisfies the business contract**.

### 2.1. Three Layers to Separate

| Layer | Example | Guarantees Next Layer Is Ordered? |
| --- | --- | --- |
| **Publish order** | Producer emits event #1 then #2 | Does not guarantee delivery/commit order |
| **Delivery order** | Consumer receives #1 then #2 | Does not guarantee processing/commit order when async |
| **Commit / side-effect order** | DB applies #1 then #2 | This is the layer that must be protected for stateful business logic |

**Reading in order does not mean writing in order.** `JdbcPagingItemReader` may use `ORDER BY sequence`, yet async processors, remote chunking, or retries can cause chunk #12 to commit before chunk #11.

## 3. Six Easily Confused Concepts

| Field / Concept | Purpose | Typical Scope | What Not to Infer |
| --- | --- | --- | --- |
| `messageId` | Identifies a message/envelope | One delivery or event envelope depending on design | Is a business sequence number |
| `correlationId` | Groups related requests/replies or messages | Request, batch, scatter-gather group | Orders messages by itself |
| `sequenceNumber` | Position within **one sequence/group** | Typically 1..N for a finite group | Monotonic across the entire system |
| `sequenceSize` | Expected total elements in a group | Finite group of known size | Equals number of successfully committed items/chunks |
| Kafka `partition+offset` | Record position in a partition log | One topic-partition | Topic-wide order or business version |
| `sourceVersion` / business sequence | Update version/order of an entity | Specific entity/key and source | Automatically guaranteed by timestamps or DB sequences |

**Important:** two messages with the same `sequenceNumber=5` but different `correlationId`s are **not duplicates**. Conversely, two deliveries sharing `correlationId + sequenceNumber` may be a replay **or** conflicting data; also compare event identity/hash and business rules.

### 3.1. Sample Message

```json
{
  "headers": {
    "correlationId": "billing-2026-11:aggregate-ACC-42",
    "sequenceNumber": 2,
    "sequenceSize": 3,
    "messageId": "transport-9d8a"
  },
  "payload": {
    "businessBatchId": "billing-2026-11",
    "aggregateId": "ACC-42",
    "eventId": "event-8f21",
    "sourceVersion": 102,
    "operation": "DEBIT",
    "amount": 200
  }
}
```

This is an **illustrative envelope**, not a default JSON format automatically serialized by Spring Integration, RabbitMQ, or Kafka. When choosing a transport, decide whether each field is a **native header** or payload property and whether it survives serialization/adapters.

### 3.2. Never Omit the Namespace

A valid sequence requires at least:

```text
(sequence namespace, sequence number)

Example:
(namespace = "billing-2026-11 / ACC-42", number = 102)
```

Using bare integer `102` causes collisions across two accounts, two business batches, or two reruns. On restart, the namespace must retain **the same logical identity**; on an intentional **reprocess** producing independent results, decide whether to issue a new namespace/version or reuse old event identities for deduplication.

## 4. Why Can Messages Arrive Out of Order?

```mermaid
flowchart LR
    S["Producer: #1, #2, #3"] --> Q[("Message broker")]
    Q --> W1["Worker 1: #1, slow processing"]
    Q --> W2["Worker 2: #2, fast processing"]
    Q --> W3["Worker 3: #3, retry"]
    W1 --> DB[("Business sink")]
    W2 --> DB
    W3 --> DB
    DB --> OBS["Possible commit order: #2, #1, #3"]
```

Common causes:

- Multiple concurrent producers: **the order the app creates events** can differ from broker arrival order.
- Network retries/timeouts and broker redeliveries make older messages reappear after newer ones.
- Consumer concurrency, prefetch, partition assignment, and thread pools allow tasks to finish at varying speeds.
- Processors calling APIs with variable latency; a job can **read #1 first yet commit #2 first**.
- A worker crashes after DB commit but before ACK/reply, causing the same work item to be re-dispatched.
- A `JobInstance` restart re-reads items/chunks around a checkpoint.
- Rebalances/scale-ins shift the same stream key across consumer generations.
- Broker priority/delay/retry queues alter delivery order relative to publish order.

To design properly, distinguish:

1. **Ordering at source:** who issues the sequence and under what contract?
2. **Ordering in transport:** within what scope does the broker preserve order?
3. **Ordering at sink:** what condition prevents a version/event from being applied wrongly?

Relying solely on step 2 is insufficient for systems needing correctness after failures.

## 5. Spring Integration: `correlation`, `sequenceNumber`, and `sequenceSize`

Spring Integration provides common message headers:

- `IntegrationMessageHeaderAccessor.CORRELATION_ID`: key grouping related messages.
- `IntegrationMessageHeaderAccessor.SEQUENCE_NUMBER`: message position within the sequence.
- `IntegrationMessageHeaderAccessor.SEQUENCE_SIZE`: expected element count of a finite sequence.

A **Splitter** typically sets these headers when splitting one message into parts. With a publish-subscribe channel or recipient-list router, automatic sequence headers depend on `applySequence` and endpoint configuration; **never assume every channel attaches sequence headers automatically**.

### 5.1. Example Building a Message With Headers (Java)

```java
import org.springframework.integration.IntegrationMessageHeaderAccessor;
import org.springframework.messaging.Message;
import org.springframework.messaging.support.MessageBuilder;

record WorkMessage(
        String batchId,
        String entityId,
        String eventId,
        long sourceVersion,
        String command) {}

class WorkEnvelopeFactory {

    static Message<WorkMessage> message(
            WorkMessage payload,
            String correlationId,
            int position,
            int expectedCount) {

        if (position < 1 || expectedCount < position) {
            throw new IllegalArgumentException("Invalid sequence metadata");
        }

        return MessageBuilder.withPayload(payload)
                .setHeader(
                        IntegrationMessageHeaderAccessor.CORRELATION_ID,
                        correlationId)
                .setHeader(
                        IntegrationMessageHeaderAccessor.SEQUENCE_NUMBER,
                        position)
                .setHeader(
                        IntegrationMessageHeaderAccessor.SEQUENCE_SIZE,
                        expectedCount)
                .build();
    }
}
```

This snippet illustrates **a finite message group with a known `expectedCount`**, such as three work messages for one composite request. It does **not** automatically:

- Persist messages to a broker;
- Issue sequences safely across multiple producers;
- Guarantee messages are consumed in order;
- Deduplicate redeliveries;
- Save a business cursor for restarts.

**Never arbitrarily set `sequenceSize` to the total record count of an entire job** when a group represents only a few replies. Group size must match **the unit gathered by the aggregator/resequencer**. For unbounded streams with unknown N, use a different release strategy instead of fabricating a fixed count.

### 5.2. Aggregator: Waits for Group Parts, Not a Business Correctness Engine

Suppose there is a group:

```text
correlationId = request-ABC
sequenceSize  = 3

Received:
  sequenceNumber=2
  sequenceNumber=1
  sequenceNumber=3

Aggregator can gather all three parts and release the group.
```

In Spring Integration, the default aggregator typically groups by `correlationId` and releases based on `sequenceSize`. However:

- **Receiving three messages** does not prove the sequence numbers are **distinct 1, 2, 3** if the release strategy does not thoroughly check duplicates. `SimpleSequenceSizeReleaseStrategy` optimizes for performance; **do not treat it as a business deduplication validator**.
- If some parts are filtered/skipped before the aggregator, the group may **never complete** if size stays at the original N.
- Groups need timeouts, error/discard policies, and persisted state if the manager crashes.
- **Aggregator output** is typically a message containing payloads; it does not automatically ensure a downstream async writer commits in business order.

**Check Spring Integration docs for your exact version:** duplicate handling, partial releases, and group expiry vary. If business correctness requires every exact sequence, add dedicated validation and integration tests.

### 5.3. Resequencer: Emits in Known Sequence Order

Spring Integration provides a **Resequencer** to group by `correlationId` and re-emit messages ordered by `sequenceNumber` without merging payloads.

```text
Input:    (#3, #1, #2)
                |
                v
          Resequencer
                |
                v
Output:   (#1, #2, #3)
```

Yet this only protects **emission order at the resequencer endpoint**. If an executor with 10 consumers sits right behind it, #3 can still commit before #2.

**Limits:** resequencers fit relatively short chains with few gaps. If there are millions of entity streams with long-lived gaps, never hold unbounded messages in memory; use a durable `MessageGroupStore`, timeouts, retention, and backpressure.

### 5.4. Group State Storage and Expiry

| Issue | Consequence | Mitigation |
| --- | --- | --- |
| Group never reaches N | Manager hangs forever without a timeout | Bounded group timeout, error flow |
| Group stored only in memory | JVM restart loses partially collected groups | Durable message store if contract requires it |
| Duplicate sequences arrive | Group count can mislead release logic | Event identity + sequence validation |
| Message arrives after group release | May be discarded or form a stale group depending on config | Late-message policy, audit, and retention |
| Group ID reused across jobs | Replies from another job mix together | Unique correlation namespace |
| Too-early expiry/cleanup | Later replay lacks dedup state | Retention tied to SLA/retry window |
| Waiting on many gaps | Buffer swells, head-of-line blocking | Window cap + explicit quarantine/fail |

**Never enable partial release when business rules forbid dropping a sequence.** “Skip #2 and continue #3 on timeout” might boost throughput while corrupting business projections.

## 6. Remote Chunking: `ChunkRequest` Sequence Is Not Commit Order

In Spring Batch Integration, **remote chunking** typically looks like:

```mermaid
flowchart LR
    MR["Manager: ItemReader"] --> C["ChunkRequest seq 1,2,3..."]
    C --> REQ[("Request broker")]
    REQ --> W1["Worker A"]
    REQ --> W2["Worker B"]
    W1 --> SINK[("Business sink")]
    W2 --> SINK
    W1 --> REP[("Reply channel")]
    W2 --> REP
    REP --> AGG["Reply aggregation / manager"]
    AGG --> JR[("JobRepository")]
```

Spring Batch provides `ChunkRequest<T>` containing items and a **chunk sequence** (`getSequence()` API), alongside `JobInstance` identity and `StepContribution` in supporting versions. This sequence helps **identify a chunk request belonging to one dispatch run**, but must be kept distinct from **the Spring Integration `sequenceNumber` message header** used in flow correlation/aggregation.

**Never assume `ChunkRequest.getSequence() == headers['sequenceNumber']` across all configurations.** The two values belong to **different protocol layers**; sequence mapping and scope depend on implementation/version. Treat them as equivalent only after verifying against your exact source, logs, and tests.

### 6.1. Chunk Dispatch Order Does Not Guarantee Commit Order

Suppose the manager sends:

```text
ChunkRequest #10: account A events, versions 100..109
ChunkRequest #11: account A events, versions 110..119

Worker 1 (#10): waits 3 seconds on external API
Worker 2 (#11): writes DB after 100 ms
```

Even though the manager reads in order, **chunk #11 can commit before chunk #10**. Avoid this whenever output logic requires strict ordering.

**Design options:**

1. Route **the same business key** to one sequential processing unit or single-owned partition.
2. Use a **version-aware/sequence-aware** sink with the right rules; if skipping numbers is forbidden, **wait for #10** rather than writing #11.
3. If operations are commutative/idempotent, document explicitly that physical commit order does not affect output.
4. If global output order is needed, add a sequential final stage or total-order coordinator, trading off throughput and latency.
5. Do not treat “just increment a sequence header” as a promise that Spring Batch will serialize writers in order.

### 6.2. Out-of-Order Replies Can Still Be Valid

```text
Requests sent: #10, #11, #12
Replies seen:  #12, #10, #11
```

If replies represent **independent chunk completions**, the manager may only need to **correlate and gather all results** rather than demanding replies arrive in request order. **Reply order** and **business write order** are separate problems.

Never fabricate a success reply for #11 just because #12 returned. If reply #11 is lost after the worker commits, reconcile sink state before re-driving.

### 6.3. JMS: Preserving Correlation/Sequence Headers on the Reply Adapter

Current Spring Batch Integration documentation notes that for **JMS transport** in Spring Integration **7.0.6+**, the `DefaultJmsHeaderMapper` on inbound adapters has a restrictive default allowlist; without configuration, `correlationId`, `sequenceNumber`, and `sequenceSize` may **not be mapped back**, causing the reply aggregator to fail or hang.

Sample **header mapper** snippet (not a full remote chunking flow):

```java
import org.springframework.integration.jms.DefaultJmsHeaderMapper;

DefaultJmsHeaderMapper replyHeaderMapper =
        new DefaultJmsHeaderMapper(
                "correlationId",
                "sequenceNumber",
                "sequenceSize");

// Attach replyHeaderMapper to the right JMS inbound/message-driven
// channel adapter receiving worker replies for the version in use.
```

**Verify:**

- The mapper is wired onto **the actual inbound reply adapter**, not left as an unused bean.
- Header values survive serialization/deserialization and cross-version transport.
- `correlationId` matches the group awaited on the manager.
- `sequenceNumber` and `sequenceSize` have valid definitions for that group.
- Missing/duplicate replies surface as observable timeouts/errors rather than silent success.

Never invent or rewrite headers on workers without understanding Spring Batch Integration conventions. If using RabbitMQ/AMQP or Kafka instead of JMS, verify adapter mappings and header serialization for that transport rather than **blindly copying JMS allowlist rules**.

## 7. Remote Partitioning: `partitionName` Is Not `sequenceNumber`

In **remote partitioning**, the manager dispatches **StepExecution**s with `ExecutionContext`s to workers; each partition has a distinct logical ID/name, such as:

```text
workerStep:range-0000
workerStep:range-0001
workerStep:range-0002
```

Suffixes `0000`, `0001` merely name and correlate logical partitions; they do **not** mean partition 0001 must commit after partition 0000. Each partition is designed to be **independent and non-overlapping**.

| Component | Purpose | Is Not |
| --- | --- | --- |
| Partition name | Logical input / `StepExecution` identifier | Global event order |
| `StepExecution` ID | Tracks one step execution | Business event sequence |
| `ExecutionContext` | Stores snapshot/range/checkpoint | Cluster-wide FIFO queue |
| `ChunkRequest` sequence | Identifies a chunk request in remote chunking | Input partitioning split |
| Business sequence/version | Defines ordering for one entity | `JobExecution` count |

If each entity has order-dependent events, ensure **every event for an entity belongs to one exact partition** and applies sequentially/per rules. Partitioning purely by time could put account A#10 in last month's partition and A#11 in next month's partition, running on two workers concurrently. If cross-partition ordering is required, add coordination or redesign partition boundaries.

## 8. Choosing Sequence Scope: Global, Per-Partition, or Per-Entity?

| Scope | Benefit | Limitation |
| --- | --- | --- |
| **Global sequence** | Single total order | Hard to issue accurately across producers; creates bottlenecks |
| **Per business batch** | Easy reconciliation and `JobInstance` recovery | Later batches can still overlap dependencies with prior batches |
| **Per transport partition** | Fits Kafka partition logs | Ordered only within one partition, not topic-wide |
| **Per entity/aggregate key** | Lets many keys run in parallel | Must route same key together and maintain per-key cursors |
| **Per request/reply group** | Pairs cleanly with Spring Integration aggregators | Groups are short-lived and do not represent full business history |
| **Per producer instance** | Fast issuance, no shared coordinator | Establishes no ordering across producer instances |

**Default guideline for stateful business logic:** use **per-entity sequences**, route each entity to the same shard/partition, or guard with a **transactional sequence gate** at the sink. Only independent keys should parallelize aggressively.

### 8.1. A Sequence Is Not a Timestamp

The following fields **are not equivalent**:

```text
eventTime      = 10:00:01
ingestionTime  = 10:00:07
databaseId     = 1051
sourceVersion  = 14
messageSeq     = 3
kafkaOffset    = 97821
```

`eventTime` tells **when the business event occurred**, yet clocks skew and events arrive late. `databaseId` from a DB sequence can be allocated **before commit**, offering no commit-order guarantee. Kafka offset is a log position within **one partition**, not directly an account's update version. A system can carry all of these fields simultaneously because they answer **different questions**.

## 9. Issuing Sequence Numbers at the Source: Choosing a Durable Anchor

A single producer incrementing an in-RAM counter can emit 1,2,3 during normal runs yet fail on restart:

```text
Producer P1:
  issues seq=10, publishes successfully
  issues seq=11, crashes before publish
  restarts and only remembers seq=9 in RAM
  re-issues seq=10 for a different event

=> Collision; unclear whether event #11 exists.
```

**An in-memory counter is insufficient** whenever sequence numbers are part of a business/recovery contract.

### 9.1. Issuance Strategies by Requirement

| Issuance Method | Good Fit | Risk |
| --- | --- | --- |
| In-memory counter | Short flow without crash-recovery needs | Duplicates/jumps after restart |
| DB sequence / auto-increment | Efficient unique ID generation | Issuance order **does not equal commit order**; has gaps |
| Transactional row counter per entity | Per-key ordering required | Row lock contention on hot keys; needs bounded transactions |
| Transactional outbox + per-key ordering | DB source needing durable publish | Relay/dispatcher must preserve ordering policy |
| Kafka offset per partition | Append-only event log per partition | Not an inherent per-entity business version |
| Fixed manifest ordinal | Immutable batch input with deterministic order | Must preserve manifest/order across restarts |

### 9.2. Beware Database Sequences

```text
T1: fetches nextval -> 200, not yet COMMITted
T2: fetches nextval -> 201, COMMITs first
Consumer sees #201 first
T1: COMMITs #200 later
```

If a consumer strictly demands `last+1` on a database sequence without a commit-aware protocol, it may **stall on #200**, or if it skips gaps, misreport completeness. Database sequences do not roll back issued numbers when transactions roll back: **gaps can be valid**.

**If the business forbids gaps**, the producer needs a dedicated commit protocol, such as locking each entity's state row inside the same transaction that creates the event/outbox, plus explicit gap/retry rules. Never treat `MAX(id)` as proof that all lower-ID transactions have committed.

### 9.3. What Does a Transactional Outbox Do — and Not Do?

A solid pattern:

1. Inside the business transaction, update the aggregate and insert an outbox event with **eventId + aggregateId + sourceVersion**.
2. Commit the transaction.
3. Outbox relay publishes events and records delivery via retries.
4. Consumer deduplicates/sequence-gates by ID and version.

Yet a transactional outbox **does not automatically keep total order** if multiple relay workers dispatch events for the same aggregate concurrently. Route/serialize per aggregate, enforce version/commit ordering, and test duplicates/retries. “Outbox” provides durability, **not every ordering decision automatically**.

## 10. Handling Duplicates, Gaps, and Late-Arriving Events

Suppose for account A, the sink has confirmed `lastAppliedSequence = 5`.

| Incoming Event | Situation | Handling Under Strict Sequence Rules |
| --- | --- | --- |
| A#6 | Exact next step | Apply in transaction, advance cursor to 6 |
| A#5 with same eventId/hash | Duplicate/replay | Verify against ledger then idempotent ACK |
| A#4 | Stale/late arrival | Reconcile against history; do not re-apply |
| A#5 with **different** eventId/hash | Conflict at same sequence | Fail/quarantine; never silently drop |
| A#8 | Gap #6, #7 | Persist in durable pending store / wait with timeout; do not apply now |
| A#6 hits two workers simultaneously | Concurrent duplicate | Unique constraint/row lock ensures only one commits |
| B#1 | Independent key | Can process concurrently with account A |

**Never ACK and forget** a valid #8 while #6 is missing unless there is a durable pending store or guaranteed delayed broker redelivery. If #8 is ACKed and purged everywhere, #6 arriving later can never complete the chain.

### 10.1. Two Distinct Business Modes

**Strict-order mode:** each event depends on prior events (sequential ledger entries, state workflows). The apply condition is:

```text
incomingSequence == lastAppliedSequence + 1
```

**Latest-version-wins mode:** each event carries **the complete state snapshot** of the entity. If the incoming version is newer, keep the newer snapshot and discard older ones:

```text
incomingVersion > currentVersion
```

The two modes **are not interchangeable**. If #8 is `balance = balance + 50`, applying #8 before #6/#7 breaks balances; keeping only the highest version loses skipped additions. If #8 is an authoritative full snapshot `balance=850`, applying a higher version can be valid per contract.

### 10.2. Always Check for Payload Conflicts

Same `(aggregateId, sequence)` with a different eventId or payloadHash signals **data corruption or a producer bug**, not a harmless duplicate. Treat as a safe replay only if both event identity and payload/operation match. Never let two producers overwrite each other via “last arrival wins” when business rules forbid it.

## 11. SQL: Sequence Gating at the Sink

PostgreSQL example for debit/credit updates that must apply **in exact order**.

### 11.1. Schema Storing Cursor and Applied Events

```sql
CREATE TABLE account_projection (
    account_id TEXT PRIMARY KEY,
    last_sequence BIGINT NOT NULL DEFAULT 0,
    balance NUMERIC(20, 2) NOT NULL DEFAULT 0,
    CHECK (last_sequence >= 0)
);

CREATE TABLE applied_account_event (
    account_id TEXT NOT NULL,
    event_sequence BIGINT NOT NULL,
    event_id TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (account_id, event_sequence),
    UNIQUE (event_id)
);

CREATE TABLE pending_account_event (
    account_id TEXT NOT NULL,
    event_sequence BIGINT NOT NULL,
    event_id TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    payload JSONB NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (account_id, event_sequence)
);
```

**Example contract:** sequences start at 1 for each new account; if importing history already at version 100, seed `last_sequence=100` from a reconciled checkpoint. Never let `pending_account_event` grow unbounded: enforce limits, TTLs, retry/reconciliation, and access controls.

### 11.2. Transactional Algorithm With Row Locks

```text
BEGIN TRANSACTION

1. Ensure account_projection row exists (if business rules permit creation).
2. SELECT last_sequence, balance
     FROM account_projection
    WHERE account_id = :accountId
      FOR UPDATE;

3. If incomingSequence == last_sequence + 1:
     - INSERT applied_account_event with eventId + payloadHash.
     - UPDATE account_projection:
         balance = balance + :delta
         last_sequence = :incomingSequence
     - COMMIT.

4. If incomingSequence <= last_sequence:
     - Check applied_account_event by account + sequence.
     - If eventId + payloadHash match: duplicate -> COMMIT/no-op.
     - If different or ledger entry missing: ERROR/RECONCILE.

5. If incomingSequence > last_sequence + 1:
     - Do not update balance.
     - ROLLBACK this transaction.
     - Save event to pending store in a separate durable transaction
       or keep message unacked/retried per contract.
     - Report missing range/timeout; do not claim applied.
```

This is a **pseudocode protocol**, not a single copy-paste SQL transaction. Coordinate **pending persistence and ACK** carefully: acknowledge the message only after pending storage is durably committed or guaranteed redelivery exists; never write pending rows inside the same transaction being rolled back.

### 11.3. Illustrative Conditional Update

```sql
-- Execute inside a transaction on the target account row.
-- Predicate last_sequence = seq - 1 prevents jumping across gaps.
UPDATE account_projection
SET
    balance = balance + :delta,
    last_sequence = :incomingSequence
WHERE account_id = :accountId
  AND last_sequence = :incomingSequence - 1;
```

If the update affects **one row**, the sequence advances cleanly by one step. **If 0 rows are affected**, do not jump to assuming a duplicate: it could be a gap, stale event, missing account, or conflict. Query state/ledger to classify, and insert the event log **in the same transaction** when atomicity is required.

With concurrent workers, row locks or versioned conditional updates prevent races; unique constraints on `applied_account_event` block two events sharing a sequence. Even then, handle deadlocks/timeouts with bounded retries.

### 11.4. Why `WHERE incoming > current` Is Not Enough

```sql
-- Appropriate only when output has latest-full-state-wins semantics:
UPDATE account_projection
SET last_sequence = :incomingSequence
WHERE account_id = :accountId
  AND last_sequence < :incomingSequence;
```

This statement **allows jumping from 5 to 8** without #6/#7; it is invalid for calculations depending on every event. For last-write-wins projections, conditional version comparison works, provided deletes, tombstones, event corrections, and version conflicts are explicitly defined.

## 12. Buffering, Resequencing, and Head-of-Line Blocking

When #8 arrives while waiting for #6, the system can buffer early messages:

```text
lastApplied = 5
pending = {8, 9}

Receive #6 -> apply #6
Receive #7 -> apply #7
Drain      -> apply #8, then #9
lastApplied = 9
```

If #7 **never arrives**, the buffer cannot drain under strict-order mode.

### 12.1. Per-Key and System-Wide Bounds

- `maxPendingPerKey`: maximum buffered events per aggregate, e.g., 100 (illustrative).
- `maxGapAge`: maximum time a gap waits before alerting/incident, e.g., 5 minutes.
- `maxTotalPendingBytes`: quota across the whole service/pending store.
- `maxConcurrentKeys`: number of business streams processed concurrently.
- `maxInFlightPerKey`: for strict side effects, typically only one logical writer may commit a step at a time.
- `dead-letter/quarantine`: on conflicts, poison pills, or SLA-breaching gaps, never silently “skip numbers”.

Values should be benchmarked and tied to real broker retention/capacity. Unbounded queues or in-memory maps risk OOM during bursts or prolonged per-key gaps.

### 12.2. Head-of-Line Blocking: Know the Trade-Off

A key missing #6 can block subsequent messages for **that key**, without blocking other keys. Designing an unconditional global FIFO/sequence lets a single stuck head message **halt the entire cluster**.

**Recommendation:** group by business key, partition by key, or use independent lanes. Reserve global total ordering strictly for cases where the business genuinely requires it.

### 12.3. What Should a Timeout Mean?

A timeout should surface an **explicit business state**:

```text
sequence-gap-detected(account=ACC-42, expected=6, received=8)
-> retry missing event retrieval / reconciliation
-> if unrecoverable, fail/quarantine per SLA
-> never pretend "sequence #6 was processed"
```

Enabling `sendPartialResultOnExpiry` or partial sequence release can fit *best-effort* reporting; for financial ledgers requiring every event, never treat timeouts as an excuse to drop data gaps.

## 13. Spring Batch: An `ORDER BY` Reader Still Needs a Worker Strategy

A cleanly ordered SQL source:

```sql
SELECT account_id, event_sequence, event_id, delta
FROM sealed_account_event
WHERE snapshot_id = :snapshotId
  AND account_id >= :fromAccount
  AND account_id < :toAccount
ORDER BY account_id ASC, event_sequence ASC;
```

The query reads in order. Yet if the worker Step processes multiple concurrent chunks or dispatches remote chunks in parallel, **commit order can still diverge**.

### 13.1. Designing Partitions to Keep One Key on One Worker

A solid approach:

1. Freeze an **immutable snapshot/manifest** for the `JobInstance`.
2. Split partitions by **`account_id` ranges or hashes**, never splitting the same account across uncoordinated workers.
3. Provide a `@StepScope` reader per `StepExecution`, with SQL sorting by `account_id + event_sequence`.
4. Within each worker, run a **sequential chunk step** when strict per-key order is needed; do not attach a multi-threaded `TaskExecutor` inside the worker merely for speed.
5. Use a transactional sequence gate and ledger in the writer to survive retries.
6. Different partitions/keys still run concurrently.
7. On restart, keep `partitionName → account range/hash bucket` and the snapshot constant.

**There is no free “strict global order plus arbitrary fan-out of every event” without coordination costs.** If global output order is needed at publish time, add a sequential final merge/publish step or a separate ordered log consumer.

### 13.2. Per-`StepExecution` Java Reader, Spring Batch 5.x

Assumed source schema:

```sql
CREATE TABLE sealed_account_event (
    snapshot_id TEXT NOT NULL,
    account_id TEXT NOT NULL,
    event_sequence BIGINT NOT NULL,
    event_id TEXT NOT NULL,
    delta NUMERIC(20, 2) NOT NULL,
    PRIMARY KEY (snapshot_id, account_id, event_sequence),
    UNIQUE (snapshot_id, event_id)
);
```

Reader reading only a sealed snapshot:

```java
record AccountEvent(
        String accountId,
        long eventSequence,
        String eventId,
        BigDecimal delta) {}

@Bean("orderedAccountReader")
@StepScope
JdbcPagingItemReader<AccountEvent> orderedAccountReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['snapshotId']}")
            String snapshotId,
        @Value("#{stepExecutionContext['fromAccount']}")
            String fromAccount,
        @Value("#{stepExecutionContext['toAccount']}")
            String toAccount) {

    Map<String, Order> order = new LinkedHashMap<>();
    order.put("account_id", Order.ASCENDING);
    order.put("event_sequence", Order.ASCENDING);

    return new JdbcPagingItemReaderBuilder<AccountEvent>()
            .name("orderedAccountReader")
            .dataSource(dataSource)
            .selectClause(
                "SELECT account_id, event_sequence, event_id, delta")
            .fromClause("FROM sealed_account_event")
            .whereClause(
                "WHERE snapshot_id = :snapshotId " +
                "AND account_id >= :fromAccount " +
                "AND account_id < :toAccount")
            .parameterValues(Map.of(
                "snapshotId", snapshotId,
                "fromAccount", fromAccount,
                "toAccount", toAccount))
            .sortKeys(order)
            .rowMapper((rs, rowNum) -> new AccountEvent(
                rs.getString("account_id"),
                rs.getLong("event_sequence"),
                rs.getString("event_id"),
                rs.getBigDecimal("delta")))
            .pageSize(200)
            .saveState(true)
            .build();
}
```

This snippet omits **full imports/config/Step/Writer**; `JdbcPagingItemReader` relies on sort keys for paging/restarts and requires **unique sort keys across the queried set**. Here, for a fixed `snapshot_id`, `(account_id, event_sequence)` is unique by primary key.

**Points to verify:**

- `snapshot_id` truly points to **immutable** data; no inserts/deletes/updates after sealing.
- Account ranges do not overlap, contain no policy-violating gaps, and all events for an account sit in one exact logical partition.
- `@StepScope` creates a reader per worker `StepExecution`; it does **not** make a mutable singleton writer thread-safe.
- Reader `ORDER BY` cannot fix mutable inputs or out-of-order async writers.
- `pageSize=200` does not have to equal `chunk(200)`; benchmark both settings for your workload.
- In Spring Batch 6.x, builder APIs may differ; verify against your actual version.

### 13.3. Chunk Boundaries Can Split One Account Across Multiple Chunks

```text
chunk #10: ACC-42 seq 100..199
chunk #11: ACC-42 seq 200..299
```

With a **sequential worker step**, chunk #10 completes before chunk #11 in local execution. Under **remote chunking**, however, the two chunks can land on two different workers, so writer #11 must wait if strict sequence is required. Keeping a key inside one partition **is insufficient** if that partition still dispatches chunks concurrently.

### 13.4. Partition Count and `gridSize`

`Partitioner.partition(int gridSize)` generates `Map<String, ExecutionContext>` using application logic. `gridSize` is a hint, not a guarantee that every implementation creates exactly N partitions. Across restarts, **partition names and mappings must remain stable**; never shift account ranges just because worker pods were added or `gridSize` increased. Increasing partitions can improve CPU utilization, yet splitting the same key across unordered writers **degrades correctness**. Choose partitioning from business keys before optimizing throughput.

## 14. Kafka: What Scope Do Offsets and Keys Guarantee?

Kafka assigns **increasing offsets within each topic-partition log**. A consumer group distributes partitions across consumers, yet an offset is not a **topic-wide global sequence**.

```text
Topic orders:
  partition-0: offset 10, 11, 12...
  partition-1: offset 90, 91, 92...

No natural relationship exists implying:
  partition-0 offset 11 must occur before
  partition-1 offset 90.
```

With a stable business key and suitable partitioner, events for the same key route consistently to the same partition, preserving an **append-log** order for that key. However:

- Multiple producers writing the same key need a **business ordering protocol**, not just a hash key.
- Changing partition counts or partitioners alters **key → partition mappings**; plan migrations explicitly.
- A consumer polling by offset yet offloading asynchronously to an executor can still **commit side effects out of order**.
- Retry pipelines routing records to retry topics or DLTs can apply items out of original stream order.
- A Kafka producer with retries, **idempotence disabled**, and `max.in.flight.requests.per.connection > 1` can append records out of send order on retries. Check producer configs for your version.
- Committed offsets do not guarantee the target DB sink committed; crash windows still require idempotency.

### 14.1. Example Message Key From Aggregate

```java
// Producer event example outside Spring Batch, not a complete
// Kafka remote chunking configuration.
ProducerRecord<String, String> record =
        new ProducerRecord<>(
                "account-events",
                event.accountId(),       // Kafka record key
                serializeEvent(event)); // event contains business sequence/version

producer.send(record);
```

The record key determines the partition via the partitioner, but **does not replace business `eventSequence`**. Consumers still check sequence, deduplication, and gaps at the sink.

### 14.2. Offsets Do Not Have to Be Contiguous Per Business Key

If account A appears at offsets 100, 108, and 120 because other accounts interleave, that is **not** a gap for A. Never expect A's Kafka offsets to increment 100→101→102. Use per-key business sequences to verify completeness.

## 15. RabbitMQ/JMS: FIFO Does Not Mean In-Order Commits

RabbitMQ provides queues and consumer deliveries, yet with multiple consumers or multiple unacked deliveries in flight, completion order does not necessarily match queue order.

```text
Queue delivery:   msg A#1 -> msg A#2
Consumer-1:       A#1 calling slow API
Consumer-2:       A#2 writes DB first
```

`prefetch` caps unacked deliveries per consumer; it **does not** create business commit order. Lowering `prefetch=1` reduces per-consumer in-flight buffering, yet with **multiple consumers**, commit order can still invert.

When per-key ordering is mandatory:

- Use routing/sharding so the same key processes sequentially on one consumer lane, or
- Allow multiple workers while enforcing a DB sequence gate with wait/gap handling, or
- Serialize per key ahead of the side-effect stage.

**ACK order** does not equal DB commit order or manager reply order. With JMS, verify header mappings and transaction semantics against your exact adapter; never assume `JMSMessageID` or `JMSCorrelationID` is a business sequence.

## 16. Retry and Restart: Sequences Must Not Change Per Attempt

In Spring Batch, **restarting** a failed `JobInstance` creates a new `JobExecution` for **the same `JobInstance`**, whereas an **intentional rerun** is typically a new `JobInstance` with new identifying parameters.

If a business event is resent after a worker crash:

```text
First attempt:
  businessBatchId = B-2026-11
  accountId       = ACC-42
  eventId         = EVT-123
  eventSequence   = 103
  jobExecutionId  = 900
  transportId     = MSG-1

Restart/redelivery:
  businessBatchId = B-2026-11
  accountId       = ACC-42
  eventId         = EVT-123
  eventSequence   = 103   (remains unchanged)
  jobExecutionId  = 901   (may differ)
  transportId     = MSG-2 (may differ)
```

**Business event identity and sequence remain constant across retries/restarts.** Never use `JobExecutionId`, delivery tags, or attempt numbers as primary business deduplication keys.

### 16.1. Crash After Commit Before ACK/Reply

```mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Broker
    participant W as Worker
    participant DB as Database
    M->>Q: Chunk/Event seq=103
    Q->>W: Deliver seq=103
    W->>DB: Apply seq=103 and COMMIT
    Note over W,Q: Worker crashes before ACK/reply
    Q-->>W: Redeliver seq=103
    W->>DB: Check ledger: already applied -> no-op
    W->>Q: Protocol ACK/reply
```

If a worker merely checks `seq <= last` and ACKs without checking **eventId/payloadHash**, a different event accidentally issued the same sequence can be silently dropped. If the worker adds funds again without a guard, replay doubles the side effect.

**Verify in practice:** a chunk writer committing to the DB does not mean the manager received the reply or persisted its checkpoint; transactions across brokers, DBs, HTTP, and `JobRepository` are rarely atomic.

### 16.2. Where Should Sequence Checkpoints Live?

| State | Appropriate Storage | Why |
| --- | --- | --- |
| Reader row/file position | `StepExecution`'s `ExecutionContext` | Spring Batch restart |
| Input snapshot/manifest/partition ID | Identifying `JobParameters` + manifest registry + `ExecutionContext` | Keeps inputs stable |
| Last applied business sequence per key | **Durable business DB/ledger** | Independent of `JobExecution` and broker replays |
| Request/reply correlation | Transport metadata / message group store | Correlates replies accurately |
| Pending out-of-order events | Durable pending store or unacked broker messages per protocol | Survives worker restarts |
| Kafka consumer offset | Consumer group/offset protocol | Tracks log position |
| Last published business version | Projection/publish registry | Prevents older versions overwriting newer ones |

Never stuff millions of per-account `lastSequence` entries into the manager's `ExecutionContext`. It bloats metadata and is not transactionally updated by Spring Batch alongside every external side effect. Use a ledger/cursor table with unique keys.

### 16.3. Never Re-Issue Message Sequences on Retry

If a retry generates a new event with `sequence=104` merely because sending `103` timed out, the system can end up with **two separate business operations** or a gap at 103. Retries must resend **the same logical message** with its original eventId/sequence and separate attempt metadata.

Issue a new sequence only for a genuinely **new business operation** or an independently defined correction event.

## 17. Ordering Is Not the Same as Exactly-Once or Completeness

Three independent properties:

| Property | Question | Mechanism |
| --- | --- | --- |
| **Ordering** | Was event 2 applied before event 1? | Per-key sequences, single-writer lanes, gates/resequencers |
| **Deduplication/idempotency** | If event 2 is delivered twice, does it take effect twice? | EventId/sequence ledger, unique constraints |
| **Completeness** | Was event 1 lost? | Snapshot/manifest coverage, gap detection, reconciliation |

A system can be:

- **In order yet missing events:** applies #1 and #3 without noticing missing #2 if it only sorts arrived events.
- **Complete yet out of order:** processes #3, #1, #2 and corrupts state transitions.
- **In order initially yet duplicated on replay:** #1, #2, #2, #3 due to missing deduplication.
- **Deduplicated yet incomplete:** receives #1 and #3, never receiving #2.
- **All three satisfied:** identifies namespaces/event IDs accurately, never jumps gaps, applies once semantically, and reconciles against the source set.

**Never treat `ORDER BY`, Kafka offsets, or `sequenceNumber` alone as sufficient proof of all three properties.**

## 18. Metrics and End-to-End Ordering Observability

### 18.1. Suggested Metrics

| Metric | Diagnostics |
| --- | --- |
| `message_sequence_gap_detected_total` | Events jumped past expected sequence |
| `message_out_of_order_received_total` | Delivery differed from expected sequence |
| `message_duplicate_detected_total` | Replay verified with matching identity |
| `message_sequence_conflict_total` | Same sequence with differing eventId/hash |
| `message_resequence_pending_count` | Messages currently waiting on gaps |
| `message_resequence_oldest_age_seconds` | Age of oldest waiting message |
| `message_sequence_expected_lag` | Distance expected → highest seen per key |
| `message_group_timeout_total` | Aggregator/resequencer failed to complete group |
| `message_missing_correlation_total` | Lost headers/correlation metadata |
| `remote_chunk_missing_replies_total` | Chunks lacking valid replies |
| `message_redelivery_total` | Broker redeliveries |
| `sequence_apply_transaction_failures_total` | DB gate/ledger conflicts or deadlocks |
| `batch_partition_duration_seconds` | Skew and stragglers |
| `job_restart_count` | Recovery/replay rate |
| `business_reconciliation_mismatch_total` | Output violates business contract |
| `sequence_pending_bytes` | Memory/disk overload risk |

These are **suggested names**, not default metrics provided out of the box by Spring Batch/Micrometer/Brokers. Avoid high-cardinality labels like `accountId` or `eventId` in metrics; keep them in authorized structured logs/traces and audit stores.

### 18.2. Logs Tracing One Event Across Layers

```json
{
  "businessBatchId": "billing-2026-11",
  "jobInstanceId": 100,
  "jobExecutionId": 205,
  "stepExecutionId": 708,
  "partitionName": "range-004",
  "aggregateId": "ACC-42",
  "eventId": "EVT-123",
  "eventSequence": 103,
  "messageCorrelationId": "corr-66",
  "chunkSequence": 18,
  "deliveryAttempt": 2,
  "workerGeneration": "worker-3-g7",
  "sinkLastAppliedSequence": 103,
  "outcome": "duplicate-noop"
}
```

These fields are a **custom log schema**, not automatically populated by the framework. Specifically keep `eventSequence` in payload, `chunkSequence`, and header `sequenceNumber` distinct; collapsing them into a single `seq` field makes debugging lost replies or replays very difficult.

### 18.3. Alert on Gap Age, Not Only Gap Count

Some sequences arrive slightly out of order and resolve within milliseconds. True warning signs are:

- Gaps persisting longer than business thresholds.
- Pending buffers growing while `lastApplied` stops advancing.
- A hot key causing severe head-of-line blocking.
- Duplicates spiking after rolling deploys or broker outages.
- Correlation headers disappearing and reply groups timing out.
- Sink reporting `COMPLETED` while business projections contain sequence gaps.
- After restart, `lastAppliedSequence` **regresses** or the writer accepts stale events improperly.

## 19. Test Plan: Actively Force Ordering to Break

An integration test sending #1, #2, #3 in order and getting full results **does not prove correctness under concurrency**. Deliberately inject reordering, duplicates, dropped messages, and crashes.

| Test | Input / Fault Injection | What Must Be Proven |
| --- | --- | --- |
| In-order | #1 → #2 → #3 | All applied, cursor=3 |
| Reordered input | #3 → #1 → #2 | Applied in business sequence or cleanly pending/failed |
| Duplicate | #1 → #2 → #2 → #3 | #2 produces only one business effect |
| Conflict | Two different events both #2 | Conflict detected, never silently dropped |
| Gap | #1, #3 missing #2 | #3 not applied under strict-order mode |
| Late arrival | #2 arrives after timeout | Valid recovery/correction policy executes |
| Filtered item | Group size=3 yet #2 filtered | Does not hang forever; explicit release/policy applies |
| Multiple keys | A#1, B#1, A#2, B#2 | Cross-key concurrency works while per-key order holds |
| Hot key | 90% load on one account | Measurable head-of-line / throughput trade-off |
| Worker crash before commit | Roll back event #2 | Retry does not advance cursor prematurely |
| Worker crash **after commit** | Event #2 DB commits then ACK lost | Replay is no-op; ledger and cursor stay accurate |
| Manager crash | Reply #3 already at broker | No fabricated success; correlation/recovery succeeds |
| Broker redelivery | #2 redelivered while #3 waits | No duplicate side effects |
| Lost header mapping | JMS inbound drops `correlationId` | Aggregator fails/times out observably |
| Restart same `JobInstance` | Step failed, snapshot unchanged | Sequence mapping/ledger stays consistent |
| New rerun | Different identifying params, same source | Explicit dedup/reprocess policy applies |
| Partition rebalancing | Same key shifts worker on retry | No concurrent out-of-sequence execution |
| Pending store crash | #3 ACKed after durable pending write | #3 survives restart |
| Scale-in | Consumer killed mid-chunk | Same business cursor, zero double-apply |
| Replay Kafka offset | Consumer crashes before offset commit | Sink stays idempotent, version never regresses |

### 19.1. Test Verifying Strict Order and Deduplication

```text
Arrange:
  businessKey = ACC-42
  cursor = 0
  messages = [#1, #2, #3]
  expected balance = initial + delta1 + delta2 + delta3

Act:
  deliver #2 before #1
  deliver #2 again
  delay #3
  crash worker after #2 DB COMMIT, before ACK
  restart same JobInstance / same manifest
  release #3

Assert:
  final lastAppliedSequence = 3
  ledger contains exactly one event per sequence 1..3
  duplicate #2 has identical eventId/hash and no second effect
  balance equals expected
  no pending gap remains
  JobRepository and transport status are reconciled
```

This is a **test scenario**, not proof of execution. When building the test harness, use fault hooks/barriers or a broker proxy to control failure timing precisely; random `Thread.sleep` calls make tests flaky and often miss the **post-commit** window.

### 19.2. SQL Assertions

```sql
-- Find duplicate or conflicting sequences in staging data
-- if the schema records multiple delivery attempts.
SELECT account_id, event_sequence, COUNT(*)
FROM received_event_attempt
WHERE business_batch_id = :batchId
GROUP BY account_id, event_sequence
HAVING COUNT(*) > 1;

-- Check sink state and progression:
SELECT account_id, last_sequence, balance
FROM account_projection
WHERE account_id = :accountId;

-- Reconcile applied ledger:
SELECT event_sequence, event_id, payload_hash
FROM applied_account_event
WHERE account_id = :accountId
ORDER BY event_sequence;
```

`received_event_attempt` is an **illustrative audit table**, not part of Section 11's schema, and must be created by the test harness/application if needed. Counting multiple deliveries **does not equal business duplication**: a validly redelivered message can appear multiple times in delivery audits while applying once in business state.

For sources starting at sequence 1 with **no allowed gaps**, you can reconcile `MIN=1, MAX=COUNT(DISTINCT sequence)` per account in sealed data. However, if the source allows valid gaps (rolled-back DB sequences, rule-based filters, deletes), verify against an **expected event list/manifest** instead of assuming contiguous numbering.

## 20. Performance: How Much Scalability Does Sequencing Allow?

### 20.1. Per-Key Ordering Has Natural Parallelism Limits

Suppose 100,000 accounts each require strict order while remaining independent of one another. Hashing account IDs across 16 workers where each worker processes its assigned accounts sequentially still utilizes multiple CPUs and I/O channels. However:

- One **hot account** with 1 million sequential events can dominate the critical path.
- Every event for that account must pass through one lane/gate or an appropriately fast protocol.
- Many small accounts scale nearly linearly as long as the sink has headroom.
- Adding workers helps only when **many independent keys** exist and partition mapping is balanced.

### 20.2. Resequence Buffers Consume Resources Proportional to Gaps

Suppose 10,000 accounts are each missing one event, buffering 50 messages per account at 2 KB payload each:

```text
10,000 keys × 50 messages/key × 2 KB
≈ 1,000,000 KB ≈ 1 GB payload (decimal)
```

That excludes message headers, indexes, replication, heap objects, and retention. Hence bounded pending buffers, per-key and global quotas, and a **gap-resolution process** are essential. Resequencing creates zero extra throughput while a head-of-line event remains missing.

### 20.3. Architecture Selection Trade-Offs

| Architecture | Ordering Strength | Throughput / Cost |
| --- | --- | --- |
| Single worker for entire job | Easy to reason about read/write order | Hard to scale, bottleneck |
| Multiple workers, each key assigned one lane | Strict per-key if workers stay truly sequential | Scales with independent keys |
| Multiple workers + DB sequence gate | Blocks out-of-order writes at sink | Lock/gap-buffer and retry overhead |
| Resequencer ahead of sequential writer | Ordered emission for finite groups | Memory/latency, writer bottleneck |
| Full-state version-aware UPSERT | Tolerates out-of-order arrivals under proper semantics | Unsuitable for deltas needing every event |
| Globally ordered log/service | Total order from one sequenced source | Expensive coordination, single hot path |
| Unordered + idempotent commutative ops | Maximum parallelism when mathematically valid | Inapplicable to many business domains |

**Recommendation:** enforce strict ordering only where correctness demands it rather than making it a blanket default for the whole batch. Many **per-record independent** ETL transformations never need re-ordering merely to match input order if business outputs are order-independent.

## 21. Case Study: Invoices, Payments, and Shipping Statuses

An e-commerce platform ingests **30 million events/day** to build an order-status projection. Each order has:

```text
ORDER-9:
  version 1: CREATED
  version 2: PAYMENT_AUTHORIZED
  version 3: PAID
  version 4: SHIPPED
```

### 21.1. Flawed Design

The manager's `JdbcPagingItemReader` runs `ORDER BY version` on the source, then remote chunking dispatches chunks to eight workers. Version 4 writes before version 3 because a later chunk's worker runs faster. The sink executes:

```sql
UPDATE order_projection
SET status = :incomingStatus
WHERE order_id = :orderId;
```

When version 3 arrives late, status downgrades from `SHIPPED` back to `PAID`. The job eventually finishes `COMPLETED`, yet customers see the wrong status. Increasing `prefetch` or adding consumers does not fix ordering.

### 21.2. Improved Design

1. The source issues meaningful per-order `sourceVersion`, unique `eventId`, and durable storage.
2. Ingest into a durable log/staging; freeze the input snapshot/manifest for the `JobInstance`.
3. Partition events by **`orderId`** or route the same order into the same sequential lane.
4. For events carrying **full state**, `UPDATE ... WHERE current.version < incoming.version` prevents downgrades.
5. For events carrying **preconditioned state transitions**, use `expectedVersion=current+1` or a state-machine validator; never jump straight from CREATED to SHIPPED if intermediate steps are mandatory.
6. If version #3 arrives late, persist in pending/quarantine per contract and reconcile; never claim completion while missing.
7. Retries/redeliveries keep the same `eventId`/version; writer ledgers prevent duplicate side effects.
8. `JobRepository` tracks `StepExecution`s but **does not replace** the business cursor/ledger.
9. When a worker crashes post-commit, replay verifies as no-op; when the manager loses a reply, correlation recovers.
10. Publish projections only after correctness checks pass, not merely because queues are empty or job status is `COMPLETED`.

### 21.3. When Can Latest-Version-Wins Be Used?

If `ORDER-9 version 4` carries **the entire current state** (depending on zero side effects from version 3), accepting version 4 before version 3 and dropping version 3 via `sourceVersion` can be valid if source contracts and consumers allow it. If version 3 triggers a **capture payment** command that must run exactly once, dropping version 3 because version 4 is higher causes lost payments. Never use a single rule for both **state projections** and **command processing**.

## 22. Common Misconceptions

| Claim | Reality |
| --- | --- |
| “If a message has `sequenceNumber`, the broker delivers in order automatically.” | The header is just metadata; explicit ordering mechanisms are required. |
| “`correlationId` is the same as sequence.” | Correlation groups messages; sequence defines position within the group. |
| “`sequenceSize` is the count of successfully processed chunks.” | It is the expected group size per protocol. |
| “Same sequence number in two groups means a duplicate.” | Must compare namespace/correlation and event identity. |
| “The default aggregator always catches every duplicate sequence.” | Verify release strategy and business deduplication. |
| “Resequencer guarantees DB commits happen in order even with async downstream.” | It guarantees emission order at the endpoint only, not at the sink. |
| “`ChunkRequest.getSequence` equals the `sequenceNumber` header.” | Two layers maintain distinct sequences; verify any mapping. |
| “Remote partitioning `partition-0001` must run after `0000`.” | Partition names impose no execution order. |
| “Kafka offsets are a topic-wide global order.” | Offsets are ordered only within each partition. |
| “Kafka record keys automatically ensure per-key business versions.” | Keys govern routing; business sequences must still be managed. |
| “RabbitMQ FIFO with multiple consumers guarantees FIFO commits.” | Processing and commit order can still invert. |
| “`prefetch=1` serializes the entire queue across multiple consumers.” | Each consumer holds one in-flight delivery, yet overall processing stays concurrent. |
| “DB auto-increment always matches commit order.” | IDs may be allocated pre-commit and can contain gaps. |
| “`ORDER BY sequence` on the reader guarantees workers commit in order.” | Parallel chunks or remote workers can commit out of order. |
| “A higher version is always safe to write.” | True only for latest-full-state semantics; deltas need strict sequencing/ledgers. |
| “If #8 arrives, skip #6/#7 to keep the job fast.” | Can lose business events; depends strictly on contract. |
| “Sequence numbers guarantee exactly-once.” | Requires an event ledger, idempotency, and transactions/reconciliation. |
| “`JobExecutionId` works well as event identity across restarts.” | `JobExecutionId` changes; business `eventId` must remain stable. |
| “Group timeout means we can declare success.” | Timeouts require explicit failure/correction policies. |
| “All accounts must share one global sequence.” | Per-key ordering is usually enough and scales far better. |
| “An empty queue means zero gaps remain.” | Unacked, pending, or late messages may still exist. |

## 23. Self-Check Questions

**Question 1.** Messages arrive with `correlationId=A, seq=1` and `correlationId=B, seq=1`. Are they duplicates?

*Hint:* No. Two distinct groups belong to different sequence namespaces.

**Question 2.** The manager publishes remote chunks #10 and #11 in order, yet the worker for #11 commits before #10. Is anything violated?

*Hint:* Transport-wise, not necessarily; business-wise, it depends on whether chunks share dependencies. If the same account has strict-order events, protect commit order / sequence gates.

**Question 3.** Account has `lastAppliedSequence=5` and receives event #8. Should you run `WHERE last_sequence < 8` and apply immediately?

*Hint:* No, if events are deltas/state transitions requiring #6/#7. Gap handling is needed; version-aware overwrites fit only full-state semantics.

**Question 4.** Why does Kafka offset 120 for account A not prove offset 119 also belongs to account A?

*Hint:* A partition holds multiple keys; offsets order the shared partition log rather than forming a contiguous per-entity sequence.

**Question 5.** If event #2 arrives twice with **two different `eventId`s** for the same account and sequence, what should happen?

*Hint:* Conflict. Inspect event identity/payload and fail/quarantine rather than treating it as a safe replay.

**Question 6.** A worker commits event #3 then dies before broker ACK. Restart creates a new `JobExecutionId`. Which idempotency key must stay unchanged?

*Hint:* Aggregate ID + `eventId` + `sourceVersion`/operation, never `JobExecutionId` or delivery attempt.

**Question 7.** A Spring Integration resequencer emits #1, #2, #3 in order into an 8-thread executor. Is the sink guaranteed to commit in order?

*Hint:* No. Keep a single-writer lane per key or enforce a sequence gate at the sink.

**Question 8.** When a group has `sequenceSize=3` yet #2 is filtered out, will the default aggregator always release?

*Hint:* Never assume so. Configure a custom release strategy, compensation, or appropriate timeout/error policy.

## 24. Production Deployment Checklist

- [ ] Ordering scope defined explicitly: **global / `JobInstance` / partition / entity / request group**.
- [ ] Clear rules for **publish, delivery, and commit order**, identifying where strict ordering is mandatory.
- [ ] `correlationId`/namespace prevents collisions across groups, jobs, and reruns.
- [ ] `sequenceNumber` and `sequenceSize` carry accurate semantics for finite message groups.
- [ ] Spring Integration header sequences are never confused with `ChunkRequest.getSequence()`.
- [ ] Serialization/header mapping verified across the broker; for JMS, reply header mapper checked.
- [ ] `eventId`/`sourceVersion` and durable business cursors exist independently of `JobExecutionId`.
- [ ] Producer sequences are issued durably and align with business transaction/commit order.
- [ ] Commit order is never inferred solely from DB sequences/auto-increment or event timestamps.
- [ ] Explicit choice made between strict sequence gates and latest-full-state-wins.
- [ ] Worker deduplication checks `eventId`/sequence + payload hash and flags conflicts.
- [ ] Missing sequences enter durable pending storage or contractual retries — never ACK-and-forget.
- [ ] Pending store has capacity limits, deadlines, retention, cleanup, and metrics.
- [ ] Strategy exists to prevent cluster-wide head-of-line blocking when only one key has a gap.
- [ ] If per-key ordering is needed, all events for the same key share compatible routing/ownership.
- [ ] `@StepScope` readers use deterministic unique sorts and immutable input snapshots.
- [ ] `ORDER BY` is never treated as a remote commit-order guarantee.
- [ ] Partition IDs/manifests never mutate when restarting the same `JobInstance`.
- [ ] All replays/duplicates have idempotent writers and transactional ledgers.
- [ ] For Kafka: tested same-key routing, offsets/rebalances, producer retries, and async consumers.
- [ ] For RabbitMQ/JMS: tested multiple consumers, prefetch, ACK timing, and lost replies.
- [ ] Tested out-of-order arrivals, gaps, duplicates, conflicting sequences, late events, and restarts.
- [ ] Fault injection tests cover crashes **after DB commit but before ACK/reply**.
- [ ] Alerts exist for gap age, pending counts, group timeouts, duplicates/conflicts, and data mismatches.
- [ ] Business outputs are reconciled for completeness/order/version, not just `Job` status.
- [ ] Security: never blindly trust externally attached headers; validate namespace/size/sequence.
- [ ] Benchmarked latency, backlog, and peak throughput under the chosen ordering policy.

## References

- [Spring Integration — Message](https://docs.spring.io/spring-integration/reference/message.html): `IntegrationMessageHeaderAccessor` and identity/sequence headers.
- [Spring Integration — Aggregator](https://docs.spring.io/spring-integration/reference/aggregator.html): correlation strategy, release strategy, `SimpleSequenceSizeReleaseStrategy`, duplicates/expiry.
- [Spring Integration — Resequencer](https://docs.spring.io/spring-integration/reference/resequencer.html): grouping by correlation, ordering by sequence, and resequencing limits.
- [Spring Integration — Message Store](https://docs.spring.io/spring-integration/reference/message-store.html): stateful aggregation, persistent group stores, and lifetimes.
- [Spring Batch — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, partitioning, remote chunking, and remote steps.
- [Spring Batch Integration — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html): chunk requests/replies, correlation, and JMS header mappers.
- [Spring Batch API — ChunkRequest](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/integration/chunk/ChunkRequest.html): `getSequence()`, items, and `JobInstance` identity.
- [Spring Batch — Database ItemReaders and ItemWriters](https://docs.spring.io/spring-batch/reference/readers-and-writers/database.html): `JdbcPagingItemReader` and unique sort keys.
- [Spring Batch — Late Binding of Job and Step Attributes](https://docs.spring.io/spring-batch/reference/step/late-binding.html): `@StepScope`, `ExecutionContext`, and partition contexts.
- [Spring Batch — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): checkpoints/`ItemStream` and restart behavior.
- [Apache Kafka — Producer Configuration](https://kafka.apache.org/documentation/#producerconfigs): idempotent producers, retries, in-flight ordering.
- [Apache Kafka — Consumer Configuration](https://kafka.apache.org/documentation/#consumerconfigs): polling, offsets, rebalances, and consumer semantics.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): delivery ACK/redelivery and publisher confirms.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): limits unacked messages without guaranteeing commit order.
- [PostgreSQL — INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): unique/conditional upserts for event ledgers.

**Remember:** `sequenceNumber` tells **where a message sits inside a group**, yet it must be paired with **correlation namespaces, business event identities, gap detection, durable cursors, retry/restart handling, and idempotent writers** to preserve correctness. When scaling Spring Batch, the effective approach is usually **preserving strict ordering per business key, parallelizing across independent keys, and reconciling at the sink** — never assuming FIFO, `ORDER BY`, or a sequence header alone guarantees system-wide commit order.
