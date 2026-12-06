# Coordinating Input Acknowledgment with Output Writes

> **Result Guarantees · DATA_PROCESSING** — In a data processing pipeline, reading a record **does not mean** processing for that record is complete. If a consumer acknowledges input (*ACK / commit source progress*) before outputs are durably persisted, failures can **lose contributions**. If outputs write first and ACKs follow, failures between those two steps can cause the source to **redeliver** and the sink to **double-count**. Result guarantees therefore demand consistent design across **sources, processing, state, and outputs**, rather than just a `save()` call followed by an `ack()`. This lesson belongs to the **DATA_PROCESSING** module, where data is normalized, filtered, transformed, joined, grouped, and aggregated with Java Collections/Stream API, batch, streaming, and distributed processing. The focus is **coordinating input acknowledgment with output writes**, including durability mechanisms, idempotency, inbox/outbox, transactions, checkpoints, retries, late data, and reconciliation.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **receiving a record**, **processing**, **durably writing outputs**, **acknowledging the source**, and **publishing results to readers**.
2. Explain two error-prone orderings: **ACK before write** and **write before ACK without duplicate protection**.
3. Analyze failure windows: before transactions, post-commit pre-ACK, post-outbox send before marking sent, and coordinator/worker stops.
4. Describe **at-most-once**, **at-least-once**, **exactly-once effects**, and scope limits of guarantees; avoid equating "never delivered twice" with "never applied twice."
5. Design **idempotency** keys at event and mutation levels; distinguish **source offset/position** from **business eventId**.
6. Apply **transactional inbox/outbox** or appropriate engine commit/checkpoint mechanisms so ACKs still protect outputs.
7. Handle **invalid, filtered, unmatched, duplicate, and retryable failures** by policy without silently dropping data.
8. Write a Java 17 simulation featuring a partitioned/offset source, inbox/outbox transactions, ACKs, a relay, and an idempotent sink, then reconcile all failure branches.
9. Connect these guarantees to batch, micro-batch, streaming, distributed execution, event-time windows, watermarks, state, and backpressure.

## 2. Name Every Milestone Accurately

Consider a payment event:

```text
Source log P0:offset=17  E101  PAID 100000
        ↓
[1] Consumer receives (DELIVERED)
        ↓
[2] Parse / validate / dedup / filter / join / calculate
        ↓
[3] Write durable inbox + outbox/state (COMMITTED)
        ↓
[4] Acknowledge input (ACK / commit source position)
        ↓
[5] Relay forwards outbox to sink (retryable)
        ↓
[6] Sink applies single mutation (APPLIED)
        ↓
[7] Mark outbox delivered (DELIVERED_TO_SINK)
        ↓
[8] Readers observe current result (VISIBLE / PUBLISHED)
```

**Milestones are not equivalent.** After step [3], the record is durably persisted in inbox/outbox yet **not necessarily visible on dashboards**. After step [4], the source may stop redelivering; therefore the system must **self-recover unsent outbox entries**. After step [6], the relay may crash before marking step [7], so the next send must be recognized by the sink as **the same mutation**.

| Milestone | What Happened | What **Cannot** Yet Be Concluded |
|---|---|---|
| `RECEIVED` | Consumer observed the message | Data is valid or durably handled |
| `PROCESSED_IN_MEMORY` | Transform ran in RAM | Results survive a crash |
| `DB_COMMITTED` | Example inbox/outbox transaction committed | External sink applied and dashboard updated |
| `SOURCE_ACKED` | Source progress accepted per protocol | All out-of-transaction outputs finished delivering |
| `OUTBOX_APPLIED` | Sink persisted mutation by idempotency key | Relay knows and cleared the entry |
| `OUTBOX_MARKED` | System recorded successful delivery | Business period closed or free of corrections |
| `BUSINESS_FINAL` | Period passed reconciliation/approval criteria | No future adjusting entries can occur |

### 2.1. Queue ACKs and Log Offset Commits Differ

Message-acknowledgment queues may confirm **individual messages** per protocol. Partitioned logs like Kafka typically track **processed positions** per partition: a committed offset usually means **the next position to read**. ACKing one record at a high offset **does not mean** all lower offsets finished processing.

Example:

```text
Partition P0:
offset 0  COMMITTED
offset 1  IN_PROGRESS
offset 2  COMMITTED

Safe contiguous position eligible to confirm:
nextCommittedOffset = 1
NOT 3
```

Jumping to offset 3 can skip offset 1 after a restart. Consumers running concurrently inside one partition must **track completed offsets and advance only along a contiguous gap-free prefix**.

### 2.2. When Can ACK Before Final Output Completion Be Valid?

ACKing right after **inbox + outbox have durably committed** can be valid even before the final sink holds the output: the system has durably accepted responsibility for delivering the outbox later. Conversely, ACKing after in-RAM computation alone is generally **insufficient**.

Ask precisely: **"At the moment of ACK, where is the data or output-write intent stored, and can it be recovered and proven?"**

## 3. Two Execution Orders and Two Ways to Lose Correctness

### 3.1. ACK Before Writing Results: Risk of Loss

```text
read E01
ACK offset E01       ← source advances
crash
DB write never happened

After restart: E01 may not be redelivered.
Revenue is short 100000.
```

This is a *lost effect* failure. Retries alone cannot rescue it; once the source acknowledges E01 and retention expires, the system may **have no input left to rerun**.

### 3.2. Write Before ACK Without Duplicate Guard: Risk of Multiplying Results

```text
read E01
UPDATE revenue = revenue + 100000   ← database commit
crash before ACK
source redelivers E01
UPDATE revenue = revenue + 100000   ← added again

Revenue is wrong: +200000 instead of +100000.
```

This is a *duplicate effect* failure. "Write then ACK" is the right direction for many at-least-once designs, yet **insufficient** when writes are not idempotent.

### 3.3. Minimal Failure Matrix

| Failure | Can Source Redeliver? | Could Output Already Be Written? | Protection Needed |
|---|---|---|---|
| Crash before commit | Yes, if un-ACKed | Not durably inside that transaction | Retry same source/scope |
| Commit succeeded, crash before ACK | Yes | **Yes** | Inbox/idempotency; never write twice |
| ACK succeeded, crash before outbox relay | Source may not redeliver | External sink may lack output | Durable outbox + recovering relay worker |
| Sink applied mutation, relay crashes before mark delivered | Relay may resend | **Yes** | Sink idempotent by mutationId |
| Sink write errored with unknown commit status | May retry | Unknown | Query idempotency key or outcome before adding |
| Old worker returns after failover | May keep sending | May overwrite newer state | Fencing tokens, conditional writes, versions |
| Output published, historical event amended | Not necessarily retry-related | Old result may need updating | Versions/retractions/correction generations |

This table does not replace the semantics of specific brokers or databases. Every step must rely on **the infrastructure's actual guarantees** and the transaction scope it truly supports.

## 4. Guarantee Levels: Applied to *What*?

| Term | Common Meaning | What Must Be Stated |
|---|---|---|
| **At-most-once** | A message's effect may be lost on failure; no proactive replay in chosen scope | Lost at which step? |
| **At-least-once delivery/processing** | Replay prevents drops, yet the same message/event may process repeatedly | Where is dedup/idempotency enforced? |
| **Exactly-once processing/effect** | Logical results apply once within the guaranteed scope | Which sources, state, and sinks participate? |
| **Effectively-once** | Deliveries may repeat, while business effects occur once via idempotency/reconciliation | Keys, TTLs, transactions, definition of "once" |

**Never promise system-wide exactly-once if source, state, and external sinks do not share a consistent protocol.** An engine offering exactly-once across internal state and topics does not automatically make outbound emails, payment API calls, or external databases execute once.

A properly scoped statement looks like:

> "The source may redeliver at-least-once; using unique eventIds and unique constraints in one transaction, report staging holds one contribution per event within inbox retention. The relay may resend; the sink enforces unique mutationIds and atomic aggregate updates, so each mutation applies once."

This states **exact scope** instead of using "processed exactly once" as a slogan.

### 4.1. Transport Duplication Differs from Business Duplication

- Re-reading the same **source partition + offset** after a crash: redelivery of the same source position.
- Two different source positions sharing **eventId**: producer likely emitted the same logical event twice.
- Two different eventIds sharing **orderId/version**: possible business duplication requiring a business-key contract.
- `OrderPaid` and `RefundIssued` sharing `orderId`: usually two valid ledger entries—**never** drop via `distinct(orderId)`.
- Two snapshots `O101/v1` and `O101/v2`: need version selection and retracting old contributions when KPIs track current state.

**Offset ACKs do not replace eventId dedup, and eventId dedup does not replace business version logic.**

## 5. Designing Keys to Acknowledge and Write Accurately

A source event may carry:

```json
{
  "sourceSystem": "order-service",
  "partition": "P0",
  "offset": 17,
  "eventId": "E101",
  "orderId": "O101",
  "orderVersion": 2,
  "type": "OrderPaid",
  "amountVnd": "100000",
  "occurredAt": "2026-11-01T09:02:00Z"
}
```

Different keys serve different duties:

| Key | Example | Meaning |
|---|---|---|
| **Source position** | `(topic,P0,17)` | Read/recovery progress |
| **Event identity** | `(order-service,E101)` | Same logical event even if re-emitted by source |
| **Business state** | `(orderId,orderVersion)` | Enforces entity update ordering |
| **Mutation identity** | `contribution:order-service:E101` | Send output repeatedly yet apply once |
| **Aggregate key** | `(metric,windowStart,region)` | Target bucket for adding contributions |
| **Output result version** | `v5` on an aggregate key | Selects active result, stops stale overwrites |
| **Run/generation** | `G17/S42` | Separates recomputations, snapshots, and contracts |

**Requirement:** idempotency keys must stay **stable across retries**. If every retry generates a fresh UUID for the same operation, the sink cannot tell two mutations apart. Conversely, matching keys with differing payloads must raise a **conflict**, never be silently "ignored as a normal duplicate."

### 5.1. Keys Need Namespaces

If two sources both emit `eventId=E101`, storing bare `E101` wrongly drops a valid event. Use `(sourceSystem,eventId)` or a source-guaranteed globally unique ID.

If an event lacks an ID, record the error by **source position** so processing doesn't stall forever; never assume source position is a stable business ID if producers re-emit the event elsewhere.

### 5.2. Idempotency Retention

If the inbox keeps IDs for seven days while the source can replay thirty days, an old event risks being counted as new after ID expiry.

Define:

- Source replay/retention duration.
- Inbox/unique constraint retention duration.
- Generation-scoped backfill capabilities.
- How duplicates are handled under newer business versions.
- Recovery procedures when duplicates arrive outside retention.

Purging IDs affects **correctness**, not merely storage size.

## 6. Transactional Inbox/Outbox Model

A practical solution when consumers write to **a transactional database** and then forward outputs to **another sink** is **inbox + outbox**.

```mermaid
flowchart LR
    S["Broker / source<br/>at-least-once"] --> C["Consumer<br/>validate + dedup"]
    C --> T["Single DB transaction<br/>inbox + outbox/quarantine"]
    T -->|COMMIT succeeded| A["ACK source / offset"]
    T -->|Error| N["No ACK<br/>retry/defer"]
    T --> O["Durable outbox"]
    O --> R["Retryable relay"]
    R --> K["Idempotent sink<br/>UNIQUE mutationId"]
    K --> D["Mark outbox delivered"]
    K --> M["Materialized report"]
```

### 6.1. Transaction 1: Consumer Accepts Responsibility

Inside **one transaction on the same database**, valid handling can:

1. Check/insert `inbox(sourceSystem,eventId,payloadFingerprint,decision)` under a unique key.
2. If the event is new and contributes validly, write `outbox(mutationId,groupKey,amount,...)`.
3. If permanently invalid or unmatched per contract, persist **rejected/quarantined state with reason**.
4. Commit the transaction.
5. **Only after commit succeeds**, ACK the source or advance contiguous offsets.

If the event already exists in the inbox with **the same fingerprint**, the transaction creates no new outbox row; it can still ACK **the new source position** because the logical event is already durably handled. If fingerprints differ, raise **CONFLICT** and do not ACK as a benign duplicate until resolved by policy.

### 6.2. Transaction 2: Relay Forwards the Outbox

The relay reads `PENDING` entries, calls the sink with a **stable mutationId**, waits for sink confirmation, and marks `DELIVERED` in the origin database. Since sink and outbox do not share a transaction, a window opens:

```text
sink applies mutation successfully
relay crashes
outbox not yet marked delivered
relay restarts, resends same mutationId
```

The fix is **making the sink deduplicate by mutationId**, rather than assuming the relay "only sends once."

### 6.3. ACK Right After Outbox Commit Does Not Mean Output Is Visible

Outbox means a **durable commitment to deliver**. If the relay lags or errors, the source may already be ACKed while dashboards still lack the record.

Monitor:

- `outbox_pending_count` and age of pending items.
- `relay_attempts_total`, `relay_failures_total`.
- `sink_applied_count`, `sink_duplicate_mutations_total`.
- Latency from **source event → inbox commit → sink apply → publish**.
- Alerts when outboxes grow continuously or stall on sink errors.

If the product demands ACKs only after **the final sink actually applied**, use a protocol matching that requirement instead of equating a transactional outbox with a cross-system transaction.

## 7. Illustrative SQL: Input Inbox, Output Intent, and ACK

Conceptual PostgreSQL example:

```sql
CREATE TABLE processed_event (
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    outcome TEXT NOT NULL,
    reason TEXT,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (source_system, event_id)
);

CREATE TABLE contribution_outbox (
    mutation_id TEXT PRIMARY KEY,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    region TEXT NOT NULL,
    amount_vnd NUMERIC(20,0) NOT NULL,
    delivered_at TIMESTAMPTZ
);
```

Consumer transaction outline:

```text
BEGIN;
    INSERT processed_event(source,event_id,payload_hash,outcome,reason)
    ... ON CONFLICT DO NOTHING;

    If insert succeeded and event is INCLUDED:
        INSERT contribution_outbox(mutation_id,source,event_id,...)
        -- same transaction, stable mutation_id

    If insert conflicted:
        SELECT payload_hash/outcome of existing row
        If payload differs → raise CONFLICT, do not treat as duplicate

COMMIT;
ACK source position if COMMIT confirmed successful.
```

Conflict checks and outbox writes must execute with proper isolation and unique constraints. If a commit error leaves **commit status unknown**, the consumer should inspect by idempotency key before deciding; **never ACK based on assumptions**.

### 7.1. Sink Applies Mutations Atomically

A database-backed sink can run **a single transaction**:

```text
BEGIN;
    INSERT INTO applied_mutation(mutation_id)
    VALUES (:mutation_id)
    ON CONFLICT DO NOTHING;

    ONLY IF newly inserted:
        UPSERT aggregate(metric, window_start, region):
            count = count + 1
            sum_vnd = sum_vnd + :amount
COMMIT;
```

If `applied_mutation` inserts while `SUM` fails to update, the transaction **must roll back both**. Committing them separately leaves a crash gap that loses or double-counts contributions. The Java code below simulates atomicity by **swapping a single state object in memory**, which does not substitute for real DB transactions.

### 7.2. Rejected Records Also Need Durable Recording

- **Invalid:** malformed payload, bad amount → persist reason/quarantine then ACK per contract; infinite retries won't fix deterministic bad data.
- **Filtered:** valid record outside KPI scope, e.g., `CANCELLED` → persist outcome then ACK.
- **Unmatched:** missing customer reference. May be **transient** if reference tables lag (defer/retry), or **permanent** under a frozen snapshot (quarantine then ACK).
- **Duplicate:** same eventId, same fingerprint → emit no output, ACK source position.
- **Conflict:** same eventId, differing fingerprint → isolate/investigate; never arbitrarily keep "last arrived."

**Never ACK an unpersisted infrastructure failure just by returning `null` from a `catch` block.**

## 8. Java 17: Simulating ACK, Inbox/Outbox, and Three Failure Windows

The Java 17 program below is **a deterministic single-JVM simulation** using `record`, `Map`, `Set`, `BigDecimal`, Java Streams, and grouping. There is no real broker, database transaction, or network. The goal is illustrating **decisions at every milestone** and building clear reconciliation checks.

### 8.1. Data Contract

- Source has **two partitions** P0 and P1, offsets starting at 0; **11 unique source positions** total.
- There are **10 logical eventIds** E01–E10. E02 appears at both **P0:1 and P1:4**, representing the producer/source emitting the same event at two positions.
- Event E07 at P1:0 commits to the database while the consumer crashes **before ACK**; source replays and the inbox catches the duplicate.
- E02 at P0:1 fails on its first try **before DB commit**; no ACK, retries, then commits once.
- When the relay sends E01's mutation, the sink applies it yet the relay crashes **before marking the outbox delivered**; retrying E01 is suppressed from double-adding at the sink.
- E03 has status `CANCELLED` → FILTERED; E04 has customer C99 missing from snapshot → UNMATCHED; E05 has amount `"bad"` → INVALID.
- Remaining events are `PAID` with positive integer VND. Reference regions: `C01 → Bắc`, `C02 → Nam`.
- Aggregated into **5-minute UTC event-time windows**: `[09:00,09:05)`, `[09:05,09:10)`. This is a finite slice; the demo omits watermarks, late policies, and business version updates.
- Only mutations actually applied by the sink appear in the live report.

### 8.2. Source Table

| Position | Event | Customer | Status | Amount (VND) | Event Time | New Outcome |
|---|---|---|---|---:|---|---|
| P0:0 | E01 | C01 | PAID | 100000 | 09:00:10 | INCLUDED / Bắc 09:00 |
| P0:1 | E02 | C02 | PAID | 80000 | 09:01:20 | INCLUDED / Nam 09:00 |
| P0:2 | E03 | C01 | CANCELLED | 30000 | 09:02:10 | FILTERED |
| P0:3 | E04 | C99 | PAID | 50000 | 09:03:00 | UNMATCHED/quarantine |
| P0:4 | E05 | C01 | PAID | `"bad"` | 09:04:00 | INVALID/quarantine |
| P0:5 | E06 | C02 | PAID | 70000 | 09:06:40 | INCLUDED / Nam 09:05 |
| P1:0 | E07 | C01 | PAID | 50000 | 09:02:30 | INCLUDED / Bắc 09:00 |
| P1:1 | E08 | C02 | PAID | 40000 | 09:07:30 | INCLUDED / Nam 09:05 |
| P1:2 | E09 | C01 | PAID | 30000 | 09:08:00 | INCLUDED / Bắc 09:05 |
| P1:3 | E10 | C02 | PAID | 60000 | 09:04:50 | INCLUDED / Nam 09:00 |
| P1:4 | E02 | C02 | PAID | 80000 | 09:01:20 | DUPLICATE of P0:1 |

**Expectation:** 11 source positions, 13 deliveries due to two retries, **10 unique inbox rows** (**7 INCLUDED, 1 FILTERED, 1 INVALID, 1 UNMATCHED**); 7 outbox mutations and 7 actual sink applications totaling **430,000 VND**.

### 8.3. Self-Contained Java 17 Program

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;
import java.util.*;

public class InputAckOutputCommitDemo {
    enum Kind { INCLUDED, FILTERED, INVALID, UNMATCHED }
    enum CommitKind { NEW, DUPLICATE }
    enum Fault {
        NONE, BEFORE_DB_COMMIT, AFTER_DB_COMMIT_BEFORE_ACK
    }

    record SourceRecord(
        String partition, long offset, String eventId,
        String orderId, String customerId, String statusText,
        String amountText, String occurredAtText
    ) {}

    record Payload(
        String orderId, String customerId, String status,
        String amount, String occurredAt
    ) {}

    record GroupKey(Instant windowStart, String region) {}
    record Totals(long count, BigDecimal amount) {
        static Totals merge(Totals a, Totals b) {
            return new Totals(
                Math.addExact(a.count(), b.count()),
                a.amount().add(b.amount()));
        }
    }

    record Decision(
        Kind kind, String reason,
        GroupKey group, BigDecimal amount
    ) {}
    record InboxRow(
        Payload payload, Kind kind, String reason
    ) {}
    record OutboxEntry(
        String mutationId, GroupKey group, BigDecimal amount
    ) {}

    record DbState(
        Map<String, InboxRow> inbox,
        Map<String, OutboxEntry> outbox,
        Set<String> markedDelivered
    ) {}

    record SinkState(
        Set<String> appliedMutationIds,
        Map<GroupKey, Totals> report
    ) {}

    static final Map<String, String> REGIONS = Map.of(
        "C01", "Bắc", "C02", "Nam");

    static String upper(String input) {
        return input == null
            ? "" : input.strip().toUpperCase(Locale.ROOT);
    }

    static String trimmed(String input) {
        return input == null ? "" : input.strip();
    }

    static String normalizedTime(String input) {
        String t = trimmed(input);
        try {
            return OffsetDateTime.parse(t).toInstant().toString();
        } catch (DateTimeParseException ex) {
            // Invalid time stays in normalized text for conflict checks.
            return t;
        }
    }

    static Payload payloadOf(SourceRecord raw) {
        return new Payload(
            upper(raw.orderId()),
            upper(raw.customerId()),
            upper(raw.statusText()),
            trimmed(raw.amountText()),
            normalizedTime(raw.occurredAtText()));
    }

    static String inboxKey(SourceRecord raw) {
        String eventId = upper(raw.eventId());
        // Single-source demo. Production must prepend sourceSystem.
        if (!eventId.isBlank()) {
            return "EVT:" + eventId;
        }
        // Missing eventId: record invalid by source position.
        return "POS:" + raw.partition() + ":" + raw.offset();
    }

    static Instant windowStart(Instant t) {
        long sec =
            Math.floorDiv(t.getEpochSecond(), 300L) * 300L;
        return Instant.ofEpochSecond(sec);
    }

    static Decision classify(SourceRecord raw, Payload value) {
        if (upper(raw.eventId()).isBlank() ||
                value.orderId().isBlank() ||
                value.customerId().isBlank()) {
            return new Decision(
                Kind.INVALID, "MISSING_KEY", null, null);
        }
        if (!value.status().equals("PAID") &&
                !value.status().equals("CANCELLED")) {
            return new Decision(
                Kind.INVALID, "INVALID_STATUS", null, null);
        }
        if (!value.amount().matches("[0-9]+")) {
            return new Decision(
                Kind.INVALID, "INVALID_AMOUNT", null, null);
        }
        BigDecimal amount = new BigDecimal(value.amount());
        if (amount.signum() <= 0) {
            return new Decision(
                Kind.INVALID, "INVALID_AMOUNT", null, null);
        }

        Instant time;
        try {
            time = OffsetDateTime.parse(
                value.occurredAt()).toInstant();
        } catch (DateTimeParseException ex) {
            return new Decision(
                Kind.INVALID, "INVALID_TIME", null, null);
        }

        if (value.status().equals("CANCELLED")) {
            return new Decision(
                Kind.FILTERED, "NOT_PAID", null, null);
        }
        String region = REGIONS.get(value.customerId());
        if (region == null) {
            return new Decision(
                Kind.UNMATCHED, "NO_REFERENCE", null, null);
        }

        return new Decision(
            Kind.INCLUDED, "OK",
            new GroupKey(windowStart(time), region), amount);
    }

    static final class SimulatedFailure
            extends RuntimeException {
        SimulatedFailure(String message) { super(message); }
    }

    static final class Database {
        // Copy-on-write swaps a single state object in one JVM.
        // NOT a transaction across multiple processes/databases.
        private DbState state = new DbState(
            Map.of(), Map.of(), Set.of());

        synchronized CommitKind commit(
            SourceRecord raw, boolean failBeforeCommit
        ) {
            String key = inboxKey(raw);
            Payload payload = payloadOf(raw);
            InboxRow existing = state.inbox().get(key);

            if (existing != null) {
                if (!existing.payload().equals(payload)) {
                    throw new IllegalStateException(
                        "EVENT_ID_CONFLICT " + key);
                }
                return CommitKind.DUPLICATE;
            }

            Decision decision = classify(raw, payload);
            Map<String, InboxRow> newInbox =
                new HashMap<>(state.inbox());
            Map<String, OutboxEntry> newOutbox =
                new HashMap<>(state.outbox());

            newInbox.put(
                key,
                new InboxRow(
                    payload, decision.kind(), decision.reason()));
            if (decision.kind() == Kind.INCLUDED) {
                // Stable ID even if the relay retries.
                newOutbox.put(
                    key, new OutboxEntry(
                        key, decision.group(), decision.amount()));
            }

            if (failBeforeCommit) {
                throw new SimulatedFailure(
                    "BEFORE_DB_COMMIT");
            }

            // Simulate atomic commit of inbox + outbox.
            state = new DbState(
                Map.copyOf(newInbox),
                Map.copyOf(newOutbox),
                state.markedDelivered());
            return CommitKind.NEW;
        }

        synchronized List<OutboxEntry> pending() {
            return state.outbox().values().stream()
                .filter(e -> !state.markedDelivered()
                    .contains(e.mutationId()))
                .sorted(Comparator.comparing(
                    OutboxEntry::mutationId))
                .toList();
        }

        synchronized void markDelivered(String mutationId) {
            if (!state.outbox().containsKey(mutationId)) {
                throw new IllegalStateException(
                    "UNKNOWN_OUTBOX_ID");
            }
            Set<String> marked =
                new HashSet<>(state.markedDelivered());
            marked.add(mutationId);
            state = new DbState(
                state.inbox(), state.outbox(),
                Set.copyOf(marked));
        }

        synchronized int inboxCount() {
            return state.inbox().size();
        }

        synchronized int outboxCount() {
            return state.outbox().size();
        }

        synchronized int deliveredCount() {
            return state.markedDelivered().size();
        }

        synchronized Map<Kind, Long> classificationCounts() {
            EnumMap<Kind, Long> counts =
                new EnumMap<>(Kind.class);
            for (Kind kind : Kind.values()) {
                counts.put(kind, 0L);
            }
            for (InboxRow row : state.inbox().values()) {
                counts.merge(row.kind(), 1L, Long::sum);
            }
            return counts;
        }
    }

    static final class SourceCursor {
        // ACKed offsets may have gaps.
        // Only the contiguous prefix starting at 0 can commit.
        private final Map<String, Long> next =
            new TreeMap<>();
        private final Map<String, Set<Long>> ackedAhead =
            new HashMap<>();

        void ack(SourceRecord raw) {
            String p = raw.partition();
            long cursor = next.getOrDefault(p, 0L);
            if (raw.offset() < cursor) {
                return; // Repeated ACK for an already-passed position.
            }
            Set<Long> pending = ackedAhead.computeIfAbsent(
                p, ignored -> new HashSet<>());
            pending.add(raw.offset());

            while (pending.remove(cursor)) {
                cursor++;
            }
            next.put(p, cursor);
        }

        long nextOffset(String partition) {
            return next.getOrDefault(partition, 0L);
        }
    }

    static final class Consumer {
        final Database db;
        final SourceCursor source;
        int deliveries, failBefore, failAfter;
        int inboxNew, inboxDuplicates, ackCalls;

        Consumer(Database db, SourceCursor source) {
            this.db = db;
            this.source = source;
        }

        void deliver(SourceRecord raw, Fault fault) {
            deliveries++;
            try {
                CommitKind result = db.commit(
                    raw, fault == Fault.BEFORE_DB_COMMIT);
                if (result == CommitKind.NEW) {
                    inboxNew++;
                } else {
                    inboxDuplicates++;
                }

                if (fault == Fault.AFTER_DB_COMMIT_BEFORE_ACK) {
                    failAfter++;
                    System.out.printf(
                        "FAIL_AFTER_COMMIT_BEFORE_ACK %s:%d%n",
                        raw.partition(), raw.offset());
                    return; // No ACK: source will redeliver.
                }

                source.ack(raw);
                ackCalls++;
            } catch (SimulatedFailure injected) {
                failBefore++;
                System.out.printf(
                    "FAIL_BEFORE_COMMIT %s:%d%n",
                    raw.partition(), raw.offset());
                // No ACK; DB wrote nothing from this attempt.
            }
        }
    }

    static final class ReportingSink {
        private SinkState state = new SinkState(
            Set.of(), Map.of());
        int duplicateMutations;

        synchronized void apply(OutboxEntry entry) {
            if (state.appliedMutationIds().contains(
                    entry.mutationId())) {
                duplicateMutations++;
                return;
            }

            Set<String> applied =
                new HashSet<>(state.appliedMutationIds());
            applied.add(entry.mutationId());

            Map<GroupKey, Totals> report =
                new HashMap<>(state.report());
            report.merge(
                entry.group(),
                new Totals(1L, entry.amount()),
                Totals::merge);

            // Simulates unique mutation + aggregate in
            // an atomic transaction at the sink.
            state = new SinkState(
                Set.copyOf(applied), Map.copyOf(report));
        }

        synchronized Map<GroupKey, Totals> report() {
            return state.report();
        }

        synchronized int appliedCount() {
            return state.appliedMutationIds().size();
        }
    }

    static final class Relay {
        final Database db;
        final ReportingSink sink;
        int attempts, failureAfterSink;

        Relay(Database db, ReportingSink sink) {
            this.db = db;
            this.sink = sink;
        }

        void sendOne(
            OutboxEntry entry, boolean failBeforeMark
        ) {
            attempts++;
            sink.apply(entry);
            if (failBeforeMark) {
                failureAfterSink++;
                System.out.println(
                    "RELAY_CRASH_AFTER_SINK " +
                    entry.mutationId());
                return;
            }
            db.markDelivered(entry.mutationId());
        }

        void drain() {
            for (OutboxEntry entry : db.pending()) {
                sendOne(entry, false);
            }
        }
    }

    static SourceRecord row(
        String partition, long offset, String id,
        String customer, String status, String amount,
        String time
    ) {
        // Sample data uses eventIds like E01, E02, ...
        return new SourceRecord(
            partition, offset, id,
            "O" + id.substring(1),
            customer, status, amount, time);
    }

    public static void main(String[] args) {
        List<SourceRecord> p0 = List.of(
            row("P0", 0, "E01", "C01", "PAID", "100000",
                "2026-11-01T09:00:10Z"),
            row("P0", 1, "E02", "C02", "PAID", "80000",
                "2026-11-01T09:01:20Z"),
            row("P0", 2, "E03", "C01", "CANCELLED", "30000",
                "2026-11-01T09:02:10Z"),
            row("P0", 3, "E04", "C99", "PAID", "50000",
                "2026-11-01T09:03:00Z"),
            row("P0", 4, "E05", "C01", "PAID", "bad",
                "2026-11-01T09:04:00Z"),
            row("P0", 5, "E06", "C02", "PAID", "70000",
                "2026-11-01T09:06:40Z")
        );
        List<SourceRecord> p1 = List.of(
            row("P1", 0, "E07", "C01", "PAID", "50000",
                "2026-11-01T09:02:30Z"),
            row("P1", 1, "E08", "C02", "PAID", "40000",
                "2026-11-01T09:07:30Z"),
            row("P1", 2, "E09", "C01", "PAID", "30000",
                "2026-11-01T09:08:00Z"),
            row("P1", 3, "E10", "C02", "PAID", "60000",
                "2026-11-01T09:04:50Z"),
            row("P1", 4, "E02", "C02", "PAID", "80000",
                "2026-11-01T09:01:20Z")  // eventId matches P0:1
        );

        Database db = new Database();
        SourceCursor source = new SourceCursor();
        Consumer c = new Consumer(db, source);

        // P0:2 finishes while P0:1 is still missing.
        c.deliver(p0.get(0), Fault.NONE);
        c.deliver(p0.get(2), Fault.NONE);
        System.out.println(
            "ACK_GAP P0 nextOffset=" + source.nextOffset("P0"));

        // P0:1 fails BEFORE DB commit; retry the same event.
        c.deliver(p0.get(1), Fault.BEFORE_DB_COMMIT);
        c.deliver(p0.get(1), Fault.NONE);
        for (int i = 3; i < p0.size(); i++) {
            c.deliver(p0.get(i), Fault.NONE);
        }

        // P1:0 commits to DB yet crashes before ACK.
        // Retry finds E07 in inbox, avoids creating second outbox.
        c.deliver(
            p1.get(0), Fault.AFTER_DB_COMMIT_BEFORE_ACK);
        c.deliver(p1.get(0), Fault.NONE);

        // Ack offset 2 before 1: cursor must stay at 1.
        c.deliver(p1.get(2), Fault.NONE);
        System.out.println(
            "ACK_GAP P1 nextOffset=" + source.nextOffset("P1"));
        c.deliver(p1.get(1), Fault.NONE);
        c.deliver(p1.get(3), Fault.NONE);
        c.deliver(p1.get(4), Fault.NONE);

        ReportingSink sink = new ReportingSink();
        Relay relay = new Relay(db, sink);

        // E01 applied at sink without marking outbox.
        OutboxEntry e01 = db.pending().stream()
            .filter(e -> e.mutationId().equals("EVT:E01"))
            .findFirst().orElseThrow();
        relay.sendOne(e01, true);

        // Resend E01 and all other pending mutations.
        relay.drain();

        Map<Kind, Long> kinds = db.classificationCounts();
        Map<GroupKey, Totals> report = sink.report();

        long reportCount = report.values().stream()
            .mapToLong(Totals::count).sum();
        BigDecimal revenue = report.values().stream()
            .map(Totals::amount)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        System.out.printf(
            "deliveries=%d preCommitFaults=%d " +
            "postCommitAckFaults=%d inboxNew=%d " +
            "inboxDuplicates=%d ackCalls=%d%n",
            c.deliveries, c.failBefore, c.failAfter,
            c.inboxNew, c.inboxDuplicates, c.ackCalls);

        System.out.printf(
            "sourceNextOffset P0=%d P1=%d%n",
            source.nextOffset("P0"), source.nextOffset("P1"));

        System.out.printf(
            "inbox=%d INCLUDED=%d FILTERED=%d " +
            "INVALID=%d UNMATCHED=%d%n",
            db.inboxCount(),
            kinds.get(Kind.INCLUDED),
            kinds.get(Kind.FILTERED),
            kinds.get(Kind.INVALID),
            kinds.get(Kind.UNMATCHED));

        System.out.printf(
            "outboxCreated=%d outboxDelivered=%d " +
            "relayAttempts=%d sinkApplied=%d " +
            "sinkDuplicateMutations=%d%n",
            db.outboxCount(), db.deliveredCount(),
            relay.attempts, sink.appliedCount(),
            sink.duplicateMutations);

        report.entrySet().stream()
            .sorted(Comparator
                .comparing(
                    (Map.Entry<GroupKey, Totals> e) ->
                        e.getKey().windowStart())
                .thenComparing(e -> e.getKey().region()))
            .forEach(entry -> System.out.printf(
                "%s | %s | count=%d | revenue=%s%n",
                entry.getKey().windowStart(),
                entry.getKey().region(),
                entry.getValue().count(),
                entry.getValue().amount().toPlainString()));

        System.out.printf(
            "reportCount=%d reportRevenue=%s%n",
            reportCount, revenue.toPlainString());

        long classified = kinds.values().stream()
            .mapToLong(Long::longValue).sum();
        if (p0.size() + p1.size() != 11
                || c.deliveries != 13
                || c.failBefore != 1 || c.failAfter != 1
                || c.inboxNew != 10 || c.inboxDuplicates != 2
                || c.ackCalls != 11
                || source.nextOffset("P0") != 6
                || source.nextOffset("P1") != 5
                || db.inboxCount() != classified
                || kinds.get(Kind.INCLUDED) != 7
                || kinds.get(Kind.FILTERED) != 1
                || kinds.get(Kind.INVALID) != 1
                || kinds.get(Kind.UNMATCHED) != 1
                || db.outboxCount() != 7
                || db.deliveredCount() != 7
                || relay.attempts != 8
                || sink.appliedCount() != 7
                || sink.duplicateMutations != 1
                || reportCount != 7
                || revenue.compareTo(
                    new BigDecimal("430000")) != 0) {
            throw new AssertionError(
                "RECONCILIATION_FAILED");
        }
    }
}
```

### 8.4. Expected Output

```text
ACK_GAP P0 nextOffset=1
FAIL_BEFORE_COMMIT P0:1
FAIL_AFTER_COMMIT_BEFORE_ACK P1:0
ACK_GAP P1 nextOffset=1
RELAY_CRASH_AFTER_SINK EVT:E01
deliveries=13 preCommitFaults=1 postCommitAckFaults=1 inboxNew=10 inboxDuplicates=2 ackCalls=11
sourceNextOffset P0=6 P1=5
inbox=10 INCLUDED=7 FILTERED=1 INVALID=1 UNMATCHED=1
outboxCreated=7 outboxDelivered=7 relayAttempts=8 sinkApplied=7 sinkDuplicateMutations=1
2026-11-01T09:00:00Z | Bắc | count=2 | revenue=150000
2026-11-01T09:00:00Z | Nam | count=2 | revenue=140000
2026-11-01T09:05:00Z | Bắc | count=1 | revenue=30000
2026-11-01T09:05:00Z | Nam | count=2 | revenue=110000
reportCount=7 reportRevenue=430000
```

### 8.5. Explaining the Three Failures and Two Duplicate Types

**Failure 1 — Before DB commit at P0:1.** E02's first attempt stopped before mutating `DbState`, leaving **no inbox/outbox** and **no ACK**. Retrying E02 persisted durably and ACKed P0:1. The prior ACK for P0:2 had been buffered, yet the source cursor refused to jump past the gap.

**Failure 2 — After DB commit, before ACK at P1:0.** E07 already had inbox and outbox entries. Because no ACK ran initially, the source redelivered P1:0. Retry saw the matching eventId/fingerprint, emitted no second outbox entry, and **ACKed position P1:0**.

**Failure 3 — After sink apply, before outbox mark.** E01 already added 100,000 VND at the sink. The relay crashed before marking sent; `drain()` sent E01 again. The sink already held `mutationId=EVT:E01`, so the second send **added zero money** and the relay then marked the outbox delivered.

Two inbox duplicate types:

- **Redelivery of the same source position:** E07 at P1:0 resent after a missed ACK.
- **Duplicate event at a different source position:** E02 at P0:1 and P1:4.

In both cases, the source had **distinct positions needing ACKs**, while the business event generated **only one outbox mutation**.

### 8.6. Invariants and Reconciliation

```text
Unique source positions:
  P0 = 6 (offsets 0..5)
  P1 = 5 (offsets 0..4)
  total = 11

Delivery attempts:
  11 positions delivered at least once
  + 1 retry after PRE-DB-COMMIT fault (E02)
  + 1 retry after POST-COMMIT/PRE-ACK fault (E07)
  = 13

Database attempts:
  13 deliveries
  = 1 failed before DB commit
  + 10 newly committed inbox rows
  + 2 deduplicated inbox deliveries

Inbox:
  10 logical events = 7 INCLUDED
                    + 1 FILTERED
                    + 1 INVALID
                    + 1 UNMATCHED

Source acknowledgment:
  11 unique positions acknowledged
  P0 next committed offset = 6
  P1 next committed offset = 5

Outbox:
  7 mutation records created
  7 marked delivered
  8 relay sends = 7 first-time sink applications
                + 1 duplicate E01 ignored by sink

Bắc / [09:00,09:05):
  E01 100000 + E07 50000 = 150000 (2)

Nam / [09:00,09:05):
  E02 80000 + E10 60000 = 140000 (2)

Bắc / [09:05,09:10):
  E09 30000 = 30000 (1)

Nam / [09:05,09:10):
  E06 70000 + E08 40000 = 110000 (2)

SUM(report.count)   = 7
SUM(report.revenue) = 430000 VND
```

Here **inbox count (10)** differs from **source positions (11)** and **delivery attempts (13)**. **Outbox entries (7)** differs from **relay sends (8)**. These differences match the idempotency contract rather than indicating lost data.

### 8.7. Intentional Limitations of the Example

- `Database` and `ReportingSink` merely swap **a single state object in RAM** under `synchronized` to simulate atomicity. They **do not survive process restarts**, lack real durability, cross-machine isolation, or real crash recovery.
- `SourceCursor` illustrates only contiguous-offset logic. Real Kafka/queues have specific APIs, ownership, and ack/commit semantics; the sample talks to no broker.
- `row()` expects sample eventIds shaped like `E01` to derive orderIds. When inputs lack eventIds, the parser can record invalid entries by source position, though sample generation does not produce that case.
- Payload fingerprints are simulated via `record Payload`; production needs reliable schema canonicalization, hashing/content comparison, sourceSystem namespacing, and transactional conflict checks.
- The customer snapshot is static; `UNMATCHED` acts as a durable rejection in the demo. In production, if reference rows can arrive late, defer/retry/backfill instead of auto-ACKing under demo rules.
- Every `PAID` record in the demo is **an independent transactional event**, not a versioned order snapshot. Do not apply mechanically where updates/cancellations/refunds need retractions.
- 5-minute **UTC event-time** windows serve only for grouping; there are no watermarks, allowed lateness, state TTLs, or early/correction emissions.
- Real sinks require **unique mutations + aggregate updates in one transaction**; checking IDs in RAM does not protect across processes.
- Outbox entries relay sequentially by `mutationId`; production with multiple relays needs locking/claiming/leases and sink-side idempotency.
- The example verifies control flow **on simulated data**; it does not prove real-world end-to-end exactly-once, load performance, or replace next-step QA and compilation.

## 9. Handling Out-of-Order Offset Completion Properly

A consumer processes offsets in one partition concurrently:

```text
offset 10: written to DB
offset 11: calling enrichment
offset 12: written to DB
offset 13: written to DB
```

Never commit position `14` while offset 11 has not completed per policy. Crashing and resuming at 14 can lose offset 11.

One approach tracks:

```text
nextCommittable = 11
completedAhead = {12,13}

When offset 11 DB commits:
  completedAhead adds 11
  while nextCommittable is in completedAhead:
      remove that offset and advance cursor

nextCommittable = 14
```

Track progress/ownership **per partition** and coordinate across rebalances. A consumer that lost partition ownership must generally stop committing offsets on behalf of the new owner; follow broker group-membership/epoch protocols.

### 9.1. Never Skip Offsets to "Dodge" Poison Records

If offset 11 carries deterministically invalid payload, the safe choice is **persisting a durable outcome** `INVALID`/DLQ/quarantine with source position and reason, then advancing the cursor. If the error is a transient infrastructure timeout, hold the record for bounded retries/deferral; never mark "processed" without a durable output home.

Depending on ordering needs, consumers can pause the partition, route to a dedicated retry queue, or interleave; every choice must prevent business-order loss and double counting.

## 10. Alternatives to Inbox/Outbox

Inbox/outbox is a practical design, **not the only option**.

### 10.1. Transactional Read–Process–Write Within One Platform

Some streaming platforms allow writing outputs to topics and committing source offsets **inside one compatible transaction**. Properly configured, downstream consumers using the matching isolation mode see only committed transaction results.

This does not automatically extend to external databases or HTTP APIs. Verify:

- Are source and output topics managed by the transaction coordinator?
- Are consumer offsets included in the transaction via platform support?
- How do state stores/changelogs restore at checkpoints?
- Does the external sink provide a compatible transactional connector?
- What happens when a producer/worker is fenced or rebalanced?

**In-broker transactions do not atomically synchronize with external APIs.**

### 10.2. Two-Phase Commit / Checkpoint-Aligned Sinks

A streaming engine can coordinate:

```text
1. Receive and process events.
2. Create checkpoint barrier / state snapshot.
3. Sink prepares or writes unpublished transaction.
4. Checkpoint completes successfully.
5. Commit output and source progress per protocol.
6. On failure, restore matching state + source position.
```

Details depend on the engine/connector; not every sink supports `prepare/commit` or recovering prior transactions. You must handle coordinator crashes, transaction timeouts, fencing, and saved checkpoints with pending commits.

### 10.3. Direct Idempotent Upsert

When source and database support proper constraints, a consumer can execute one transaction:

```text
INSERT eventId into applied_events if absent
UPDATE aggregate only if eventId is new
COMMIT
ACK source
```

This **avoids an outbox** when **the main database is the sole final sink** and all protected operations fit inside that transaction. If notifications must also reach another service afterward, the dual-system side-effect problem returns and an outbox may still be needed.

### 10.4. Rerunning an Entire Generation

For fixed-manifest batch runs, another choice is:

```text
S42 / G17 → build outputs in staging
All partitions complete + reconcile → publish generation G17
Retry a partition → replace that partition's staging partial
Never append twice to the published report
```

"Input ACK" here may mean **task/partition accepted by coordinator**, not per-event broker ACK. Keep those two levels distinct.

## 11. Batch: Confirming a Partition Only After Durable Partials

In distributed batch, each logical partition can spawn multiple attempts due to stragglers/node failures:

```text
P1#1 slow
P1#2 runs speculatively, writes partial staging
Coordinator ACCEPTS P1#2
P1#1 returns late → IGNORED
```

The coordinator should confirm logical partition completion only if:

1. The partial matches **manifest, source checksum/object version**, and algorithm.
2. It was **durably written** to staging.
3. There is **one winner** for `(runId,partitionId,contractVersion)`.
4. Parsed/rejected counts reconcile per policy.
5. Side effects were not written directly to live sinks before selecting the winner.

If only 3/4 partitions are accepted, never publish a complete report under a 4-partition manifest. Once complete, merge partials, apply global dedup if needed, then publish the generation via transactions/CAS and fencing.

### 11.1. Task ACK and Event ACK Are Two Independent Layers

Selecting one partial for P1 **does not remove duplicate eventIds** appearing in both P1 and P2. Conversely, globally deduplicating E01 **does not ensure** the coordinator accepts only one attempt for P1.

Design separately:

- **Scheduler layer:** one selected result per logical partition.
- **Data layer:** each logical event contributes per contract.
- **Publication layer:** one active generation/report, blocking stale worker overwrites.

## 12. Streaming and Checkpoints: More Than ACKing Single Records

A streaming pipeline can maintain state:

```text
sourcePosition per partition
seenEventIds / inbox
orderId → businessVersion/currentContribution
(windowStart,region) → count,sum
watermark / timers / allowed lateness
output mutation sequence / resultVersion
```

After a crash, restoring offsets without state is dangerous. Restoring state without offsets is equally dangerous.

| Restored State | Restored Source Position | Risk |
|---|---|---|
| Contains E01 | Before E01 | Replay; must be idempotent |
| Missing E01 | After E01 | Lost contribution |
| Consistent pair | Checkpoint boundary | Sound basis for recovery per contract |

### 12.1. Event Time and Processing Acknowledgment Differ

An event with `occurredAt=09:02` arriving at `09:17` still belongs to event-time window `[09:00,09:05)`. Whether it updates an already-emitted window depends on watermarks, allowed lateness, and resultVersions.

Never infer from `ACK offset` that:

- Every event before `09:05` has arrived.
- No delayed data remains on other partitions.
- The report satisfies **business close**.
- `FINAL_BY_POLICY` results will permanently never need corrections.

ACK reflects **read/responsibility progress**, watermarks reflect **event-time progression**, and business close reflects **data/financial workflows**.

### 12.2. Windows Can Publish Multiple Versions

Example:

```text
(window=09:00, region=Bắc)
v1 PRELIMINARY 100000
v2 ON_TIME     100000
v3 CORRECTION  150000
```

If output is **snapshot/upsert**, only **v3=150000** is current; never add v1+v2+v3. If output is **delta**, require mutationIds/sequences so each delta applies once. Source redelivery does not alter output semantics.

### 12.3. When Events Arrive Too Late

If a pipeline rejects an event because `windowEnd + allowedLateness` elapsed, durably record:

```text
eventId, sourcePosition, eventTime, windowKey,
reason=TOO_LATE, amount, processingPolicyVersion
```

and ACK if the contract permits transferring responsibility to a side output. If reports must be complete under post-hoc audits, provide a **backfill/correction generation** or adjustment entries rather than silently dropping.

## 13. Distributed Processing: Rebalances, Fencing, and Failover

When a worker misses heartbeats, the coordinator can reassign partitions to another worker. The old worker may not actually be stopped, causing:

```text
Owner A / epoch 11 reads P0
Coordinator moves P0 to owner B / epoch 12
A wakes up and attempts to commit stale offsets/outputs
```

If source/sink fails to check ownership/epochs, A can overwrite B's progress or outputs. Require:

- Proper consumer-group/generation protocols with the broker.
- Monotonically increasing fencing tokens or authoritative ownership checks.
- CAS/conditional writes at storage/sinks by source/business version and generation.
- Checkpoint and state transfer across rebalances.
- Cross-node idempotency by event/mutation.
- Never treat `cancel(true)` as proof that an external RPC stopped.

### 13.1. Split-Brain Coordinators

If two coordinators both believe they are leader, one may ACK too early while the other publishes stale data. Use leader election, storage transactions, or write-target fencing. An in-memory `HashMap` inside one leader offers zero protection when leadership changes.

### 13.2. Worker Changes Must Not Alter Idempotency Keys

If E01 first runs on Worker A and retries on Worker B, both workers must use **identical eventId/mutationId and source snapshot/contract**. Keys like `workerId+randomUuid` generated per attempt are generally invalid.

## 14. When the Sink Slows Down: Backpressure and ACK

Suppose a source sends 5,000 events/s while the pipeline durably writes only 3,000 events/s. Over 10 minutes, an idealized backlog grows by:

\[
(5000-3000)\times600=1{,}200{,}000\ \text{events}.
\]

You cannot "solve" backlog by ACKing events before writing if zero data loss is required. Use:

- **Bounded in-flight** items and queues with byte and record limits.
- **Rate limits** and concurrency limits matched to real resources.
- **Backpressure** from sinks to upstream stages, and from consumers to sources/brokers when possible.
- Retries with **exponential backoff + jitter**, bounded in count and total duration.
- Broker retention monitoring; prolonged backlogs can exceed retention windows.
- Outbox relay quotas and DLQ/alerts for aging items.
- Batch sizes, flushes, and transaction timeouts tuned to SLAs.
- Pending vs. committed reconciliation to confirm whether backlog **remains in durable storage or was dropped**.

**Caller timeouts do not prove the sink failed to commit.** When database or HTTP calls time out, handle **unknown outcomes** via idempotency, status queries, or transaction protocols before retrying.

## 15. Error Handling at Every Stage

### 15.1. Input Errors

- Parse/validation errors: durable **invalid** with reason.
- Business data outside KPI: **filtered**, ACKable once outcome is persisted per rules.
- Missing reference: **unmatched**, deferrable or rejectable per frozen snapshot.
- Duplicate: **zero new contribution**, still ACK matching source position.
- Conflict: **never silently drop** when same ID has different payload; quarantine/investigate.

### 15.2. Mid-Pipeline Errors

- External enrichment join timeout: retryable within deadline and contract; do not convert into `filtered`.
- Lost partials before commit: do not ACK; recompute.
- DB transaction errors: do not ACK when commit status is uncertain.
- Worker crash: source redelivery/checkpoint recovery; sink must be idempotent.

### 15.3. Output Errors

- Sink returns ACK: relay marks delivered.
- Sink commits while ACK drops: relay resends with **same mutationId**; sink avoids applying twice.
- Sink rejects due to quota: backoff/retry within budget; keep outbox durable.
- Sink returns conflict on same mutationId with different payload: **halt/isolate**, never treat as benign duplicate.
- Sink returns stale resultVersion: conditional UPSERT prevents older versions overwriting newer ones.
- Past retention/idempotency horizon: reconcile/rebuild by generation rather than claiming unbounded exactly-once.

### 15.4. Watch Out for Multi-System Side Effects

If a consumer writes a DB, calls REST, and sends email without reliable distributed transactions, one run can succeed on two effects and fail on the third.

Use **outboxes per intended effect**, mutationIds/idempotency at every receiver, and **workflows/sagas/reconciliation** to compensate irreversible actions. A `done=true` flag in one database never proves external systems all succeeded.

## 16. Reconciling Beyond Revenue Totals Alone

A report may show the right `SUM` over 7 received events while still missing an unread partition or misclassifying valid events as invalid. Verify across multiple layers.

### 16.1. Source-Level Invariants

```text
sourcePositions
 = positionsAcked + positionsUnacked

Per-partition:
  committedNextOffset never passes the first
  offset lacking a durable outcome.
```

Under concurrent processing, account for completed-ahead offset buffers and ensure ownership/rebalances never lose that state.

### 16.2. Inbox/Outbox-Level Invariants

```text
inboxNew
 = INCLUDED + FILTERED + INVALID + UNMATCHED
 = 7 + 1 + 1 + 1 = 10

outboxCreated = INCLUDED = 7

inboxDuplicateDeliveries = 2
  (1 source redelivery E07 + 1 cross-position duplicate E02)

deliveredMutations <= outboxCreated
```

With business updates/retractions, `outboxCreated=INCLUDED` may no longer hold; one event might emit signed mutations or touch multiple groups. Invariants must **match the grain contract**, never be applied blindly.

### 16.3. Sink-Level Invariants

```text
relayAttempts = sinkFirstApply + sinkDuplicateApply
              = 7 + 1 = 8

SUM(report.count) = 7
SUM(report.amount) = 430000 VND

Results by (windowStart,region):
09:00 Bắc = 150000
09:00 Nam = 140000
09:05 Bắc =  30000
09:05 Nam = 110000
```

When sinks receive snapshots/corrections rather than deltas, **never sum all historical outputs**. Select the active version by `(groupKey,resultVersion,generation)` or consume changelogs with proper semantics.

### 16.4. Metrics to Monitor

| Metric | Meaning |
|---|---|
| `source_delivery_attempts_total` | Deliveries received, potentially including replays |
| `source_position_committed{partition}` | Source-acknowledged progress |
| `offset_gap_count` | Gaps during concurrent per-partition processing |
| `inbox_new_total` | New logical events durably recorded |
| `inbox_duplicate_total` | Blocked redeliveries/duplicate events |
| `inbox_conflict_total` | Same eventId with differing fingerprints |
| `invalid/quarantine/unmatched_total` | Branches excluded from KPIs |
| `outbox_pending_count` | Mutations awaiting delivery |
| `outbox_oldest_age_seconds` | Output delay level |
| `relay_retry_total` | Outbox resend count |
| `sink_applied_mutations_total` | Mutations newly accepted by sink |
| `sink_duplicate_mutations_total` | Retried mutations cleanly skipped |
| `db_unknown_commit_total` | Transactions with ambiguous commit status |
| `source_to_sink_latency_p99` | End-to-end SLA to visible results |
| `checkpoint_duration_ms` | Time to snapshot state and source positions |
| `consumer_lag/watermark_lag` | Source lag and event-time progress |
| `published_generation` | Active report version |

Never use unbounded eventIds or mutationIds as metric labels; put them in access-controlled traces/logs with defined retention.

## 17. Mandatory Failure Tests

| Scenario | How to Simulate | Required Outcome |
|---|---|---|
| Crash before DB commit | Throw before transaction commit | Zero ACK, zero inbox/outbox; retry writes once |
| Crash after DB commit before ACK | Throw after transaction, skip ACK | Redelivery hits inbox duplicate; zero new outbox |
| ACK higher offset with gap | Process offset 2 before 1 | Source progress stays before offset 1 |
| Duplicate at two source positions | Same E02 at P0 and P1 | One mutation; ACK both positions after durable outcome |
| Same eventId with different payload | Change E02 amount on resend | Conflict raised; never silently dropped |
| Invalid payload | Amount `"bad"` | Durable quarantine, zero revenue added |
| Transient missing reference | Customer table lags | Defer/backfill; never assign arbitrary region |
| Sink commits then loses ACK | Relay crashes after `apply` before `mark` | Retry does not double-count |
| Sink idempotency key expires | Replay past TTL | Retention/reconcile/backfill policy protects |
| Crash during aggregate update | Between mutationId insert and UPDATE sum | Transaction rolls back both or commits both |
| Multiple relays send one mutation | Run two relay workers | Sink unique/CAS still applies once |
| Consumer group rebalance | Stale worker continues processing | Ownership/fencing blocks stale offset commits |
| Checkpoint rewinds offset | Restore old state and replay | Zero double counting |
| Batch partition retry | Rerun an accepted partial | Single winner; totals never double |
| N:M join | Multiply items and promotions | Never sum order revenue across multiplied rows |
| Late event amends window | Emit correction after ON_TIME | Sink picks newer resultVersion accurately |
| Backfill finishes after live | G2 builds from older snapshot | Catch-up/CAS/fencing before publishing |
| Large outbox backlog | Block sink while source emits | Backpressure, monitor retention and latency |
| Coordinator dies | Restart from storage | Zero loss of accepted partials, inbox, or positions |
| End-to-end reconciliation | Compare source/inbox/outbox/sink | Exact event counts and group/revenue figures |

## 18. Common Mistakes

1. **"Calling `ack()` means outputs are published."** ACKs track progress solely per source protocol.
2. **"DB write then ACK makes double-counting impossible."** A crash window remains between commit and ACK.
3. **"ACK first for higher throughput."** Events vanish if workers die before durable writes.
4. **"Writing outbox means the final sink has the data."** The relay can still be backlogged.
5. **"Relays only send once."** Lost ACKs between relay and sink trigger resends.
6. **"Generating a fresh random eventId on every retry."** Destroys idempotency.
7. **"Offset equals eventId."** One logical event can appear at multiple offsets.
8. **"Resent eventId with a different amount is just a duplicate."** It may be a conflict.
9. **"With an inbox, contiguous source offsets no longer matter."** You can still commit past partition gaps.
10. **"Never ACK on invalid records."** Poison records stall partitions; use durable quarantine.
11. **"Missing reference means filter out."** It may be valid data needing deferral/backfill.
12. **"Broker exactly-once makes external APIs automatically exactly-once."** Guarantees do not cross boundaries automatically.
13. **"An in-JVM `HashSet` is durable dedup."** Restarts wipe IDs.
14. **"A canceled worker can no longer write."** In-flight RPCs may finish; use fencing/conditional writes.
15. **"Both partition attempts computed right, so sum both."** They are two tries of one logical task.
16. **"Every output snapshot is a brand-new transaction."** Use upserts/resultVersions or changelogs.
17. **"Source ACKs permit closing all event-time windows."** Watermarks and late policies are separate mechanisms.
18. **"Checking global revenue total is enough."** Can hide missing sources, wrong regions, wrong windows, or duplicate versions.
19. **"On uncertain commit, retry with a new mutation ID."** Multiplies side effects.
20. **"Just retry infinitely when sinks slow down."** Triggers retry storms and retention expiry.
21. **"Short inbox retention makes no difference."** Replays past TTL look new.
22. **"Return `SUCCESS` on all exceptions."** Masks data bugs and uncommitted transactions.

## 19. Questions and Practice Exercises

1. Explain the differences between `RECEIVED`, `DB_COMMITTED`, `SOURCE_ACKED`, `OUTBOX_APPLIED`, and `PUBLISHED`.
2. Why can ACKing the source **before** durable persistence lose events?
3. Why can writing the sink **before** ACK without idempotency double-count on crashes?
4. A client sends a transaction and disconnects before receiving COMMIT ACK. How must it determine status before retrying?
5. Compare `(partition,offset)`, `(sourceSystem,eventId)`, and `mutationId`. Why are all three needed?
6. Two E02 records at P0:1 and P1:4 share identical eventId/payload. How many inbox/outbox mutations must be created and how many source positions ACKed?
7. If P0:2 finishes before P0:1, what is the safe next committed offset? Explain via `completedAhead`.
8. In the example, why are there 13 delivery attempts yet only 11 source positions and 10 inbox rows?
9. Why does the inbox store E07 once even though the client/source missed the first ACK?
10. Why did the outbox hold 7 entries and the relay send 8 times while the sink applied only 7 mutations?
11. Recompute the four revenue groups and prove the `430000 VND` total from the source table.
12. If unique mutationId is removed from the sink, what happens when the relay resends E01?
13. If E02 repeats with amount `90000`, what does the code do? Why not pick "the newer amount" automatically?
14. Design a transaction handling `INVALID_AMOUNT` so the source can be ACKed without losing auditability.
15. When C99 is missing from the reference table due to CDC lag, which policy fits better: ACK after quarantine or defer? Which business criteria decide?
16. A consumer has offsets 10, 11, 12, 13; only 10, 12, 13 committed to DB. When can next offset=14 be committed?
17. When can you skip an outbox and just run transactional inbox + aggregate directly inside one database?
18. Why do Kafka transactions between source and output topics not automatically ensure an external database wrote exactly once?
19. Design an output contract with `resultVersion` for revenue windows emitting PRELIMINARY → ON_TIME → CORRECTION; how do you avoid SUMming versions?
20. A stateful stream processor crashes between checkpoint and sink commit. Which state/offsets must be restored to avoid losing or duplicating data?
21. If event time passed the watermark and window state was evicted, where should outcomes persist durably before ACKing?
22. Design idempotency retention when a broker retains 7 days while backfills run up to 90 days.
23. An old worker keeps writing after rebalance. Where must fencing tokens be checked?
24. A batch job has 4 partitions with only 3 partials accepted. Can a full report publish yet? How does this differ from message-broker ACKs?
25. With a 5,000 events/s source and 3,000 events/s sink over 10 minutes, roughly how much does the backlog grow? Why is early ACK not a data-preservation strategy?
26. Propose at least 12 metrics covering source progress, inbox/outbox, sink idempotency, checkpoints, lag, and errors.
27. Write a test sending the same mutationId concurrently via two parallel relays. Which constraint keeps the sink from applying it twice?
28. If the inbox persisted an event while the outbox failed to write, which transaction invariant broke? What is the consequence?
29. Draw the state machine for input events from DELIVERED to SOURCE_ACKED and output mutations from PENDING to APPLIED/MARKED; include crash/retry branches.
30. Propose a checklist proving "each event contributes once" across **source → validate → dedup → join → aggregate → sink**, even with late data and business version updates.

**Takeaways:** **Coordinating input acknowledgment with output writes** is not merely picking whether to call `ack()` before or after `save()`. You must establish **the point of durable responsibility**. ACKing before reaching that point risks data loss; writing before ACKing without idempotency risks duplication. Transactional **inbox/outbox**, contiguous per-partition offset commits, sinks with **unique mutationIds**, checkpoints, and fencing make systems resilient across retries, lost ACKs, and node failures. In **DATA_PROCESSING**, combine these guarantees with normalization, filtering, joins, aggregation, event-time windows, backpressure, and reconciliation across **source sets, valid contributions, applied mutations, and current results**—never mistaking multiple deliveries for multiple business transactions.
