# At-Most-Once Guarantees (at-most-once)

Suppose a Java consumer reads payment events from a log, then normalizes, validates, filters `PAID`, and sums daily revenue. The consumer **marks the offset complete before writing the result**. If the application loses power between the two actions, the event may go unprocessed, yet the next run reads from the new offset. Operators observe **no duplicate transaction processing**, while the report is still missing money.

This is the core trade-off of **at-most-once guarantees**: for a clearly defined message unit and delivery scope, the system **does not redeliver a message after acknowledging or advancing past it**, so **processing or results can be lost** when failures occur.

This lesson belongs to the **Result Guarantees** chapter of the **DATA_PROCESSING** module. It connects directly to pipelines for **normalization, filtering, transformation, grouping, joining, and aggregation** using **Java 17, Collections, and Stream API**, while examining **batch, streaming, distributed processing, state, time windows, backpressure, retries, errors, and result verification**.

**Critical scope:** "at-most-once" can refer to **delivery of a message over one hop**, **handler invocations**, or **business effects**. These three concepts **are not automatically equivalent**. This lesson always specifies which part is promised.

## 1. What Does At-Most-Once Mean?

For a logical delivery identifier `m` and a specific receiving boundary, **at-most-once delivery** means the number of times `m` is delivered to the receiver within the guaranteed scope **never exceeds one**:

```text
deliveryAttempts(m) ∈ {0, 1}

At-most-once does NOT require:
deliveryAttempts(m) = 1
```

Because it can be **0**, at-most-once is **not** a promise that every message is processed, every record is saved, every transaction reaches the sink, or every report is complete. A message may:

- Never reach the receiver due to network loss when the source does not retry;
- Be marked read by the source, followed by an application crash before processing;
- Enter the handler without reaching the sink and be dropped on error;
- Be dropped by retention policies, queue limits, or overload shedding under a **loss-permitted** contract;
- Be delivered **once**, yet its effect in a downstream system fails.

### 1.1. "At Most Once" Does Not Mean "Exactly Once"

| Property | At-most-once | At-least-once | Exactly-once effect |
| --- | --- | --- | --- |
| Can a record fail to be applied? | **Yes** | No within replay/retention and recovery assumptions, if protocol is sound | No within transaction/durable source scope per contract |
| Can it be redelivered on failure? | No within the guaranteed delivery scope | **Yes** | Delivery may still repeat, but logical effects are deduplicated |
| Can there be multiple deliveries of the same logical message? | No, within the defined scope | Yes | Yes |
| Is dedup/idempotency still needed at the sink? | Still potentially needed for source-emitted duplicates or independent side-effect retries | Usually needed | **Equivalent mechanism needed** such as transactions/unique keys/consistent state |
| Primary risk | **Data/result loss** | **Duplicate processing** | Source–state–sink coordination cost and scope boundaries |
| Recovery cost | Can be low since no replay | Requires retaining/replaying state | Requires an exactly-once effect protocol |

**Exactly-once processing effect** does not mean every network packet or message is transmitted only once. Producers/consumers may retry multiple times, yet only one effect is **committed**. Conversely, at-most-once delivery does not prove each transaction is accounted for exactly once: if a producer emits **two distinct event IDs for the same transaction**, the transport may deliver each event once while downstream still counts it twice.

### 1.2. Three Identifiers to Distinguish

```text
sourcePosition = (topic="payments", partition=2, offset=105)
deliveryId     = "provider-attempt-998"
businessKey    = (tenantId="T1", eventId="E5")
```

- **Source position:** identifies a location in the source, such as an offset in a partition; tracks read progress.
- **Delivery attempt:** a transmission attempt that may receive a new ID on retry.
- **Business event key:** a stable logical event identifier protecting business effects.

If a provider generates a new `deliveryId` for each webhook retry, deduplicating by delivery ID **fails to recognize duplicate events**. If two tenants share the same `eventId`, deduplicating by `eventId` alone **wrongly drops valid events**. If an order has revisions, `(tenantId,orderId,revision)` can identify a change, while `(tenantId,orderId)` keys the current state.

### 1.3. "Once" Must Be Bound to a Boundary

A pipeline can span multiple hops:

```mermaid
flowchart LR
    P["Producer"] -->|"delivery A"| B["Broker / inbox"]
    B -->|"delivery B"| C["Java consumer"]
    C -->|"write request C"| S["Database"]
    S --> O["Dashboard / report"]
```

The broker not redelivering a message to the consumer at hop B **does not prove** the consumer wrote to the database successfully at hop C. The database accepting a write **does not prove** a payment was recorded only once if upstream emitted two distinct logical events for the same transaction.

When describing an "at-most-once system," answer at minimum:

1. **Which unit?** Source record, delivery attempt, event key, side effect, or output snapshot?
2. **Within what scope?** One consumer group, one partition, one session, one source snapshot, or end-to-end?
3. **When is it considered acknowledged?** Message ACK, offset commit, inbox write, checkpoint advance, or sink write?
4. **Which failures are covered?** Timeouts, restarts, network partitions, partial batch writes, reshards, retries?
5. **How long is the commitment valid?** Within a single run, across retention, or across the entire event lifecycle?

## 2. Common Mechanism: Acknowledging Before Processing

An obvious way to achieve **no redelivery** on the source→consumer hop is to **mark the message as received/passed before processing**:

```mermaid
sequenceDiagram
    participant C as Java consumer
    participant Q as Source / broker
    participant S as Sink
    C->>Q: Receive message at offset 5
    C->>Q: Commit nextOffset=6
    Q-->>C: Commit succeeded, durably recorded
    Note over C: Error/crash before processing
    Note over Q: On recovery, consumer starts at 6
    C->>Q: Read from offset 6
    Q-->>C: Message offset 6
    Note over S: Message offset 5 has no effect
```

In this example, **the source commitment was durably persisted before the handler processed the record**. When the application crashes, it never gets another chance to receive offset 5 through the normal replay mechanism because the source checkpoint already advanced to 6.

> Calling `commit()` or `ack()` is not enough. You must determine **whether the operation succeeded durably**, what the commit scope is, and whether the source respects that progress upon consumer restart. If the commit fails or times out with an unknown outcome, do not assume at-most-once just because the function was called.

### 2.1. Points Where Processing Can Be Lost

```text
(1) Consumer receives data at offset n
(2) Durably persists cursor/ACK advancing to n+1
(3) Parse / validate / normalize
(4) Apply event to group/window state
(5) Durably write sink/audit/quarantine

If crashing between (2) and (5), the source may
not redeliver offset n even though effects are incomplete.
```

| Failure Point | Offset Marked? | Behavior Across Restart |
| --- | --- | --- |
| Before acknowledging offset | No | May be retried per source protocol, if data still exists |
| After offset commit, before validate | Yes | **May lose the entire decision** for the record |
| After validate, before writing result | Yes | **May lose the business effect** |
| After updating RAM state, before persisting state | Yes | **May lose state** on crash |
| After sink write succeeded | Yes | Effect may exist, yet commit outcome still needs verification |
| After sink timeout with unknown commit status | Yes | Cannot guess whether effect occurred; requires lookup/idempotency if business demands |

**Do not confuse "read" with "successfully processed."** The gap lies in the order of **ack/commit**, read progress, business state, and sink writes.

### 2.2. ACK-Before vs. ACK-After: Single-Message View

| Idealized Configuration | Order | When Failing in Between | Trade-Off |
| --- | --- | --- | --- |
| **ACK/commit before processing** | `ACK → PROCESS → SINK` | Not redelivered, may be lost | At-most-once delivery on the stated hop |
| **ACK/commit after durable processing** | `PROCESS → SINK → ACK` | May redeliver if ACK failed | At-least-once on replayable hop |
| **Appropriate transaction/idempotency protocol** | Coordinated `PROCESS/STATE/SINK + PROGRESS` | May replay without multiplying effects | Exactly-once effect within guaranteed scope |

This is a pedagogical model, **not an automatic configuration provided by every broker**. For example, periodic **auto-commit** may commit an offset **before or after** some records are processed; calling that mode "always at-most-once" is inaccurate without inspecting the exact ordering and API contract.

### 2.3. Pre-Committing an Entire Batch: Losing the Tail

Suppose a consumer polls batch `[100,150)` and commits `nextOffset=150` **before** processing:

```text
Commit nextOffset=150: DONE
Process offsets 100..119: DONE
Process offset 120: CRASH
Offsets 120..149: no effects
Restart: read from offset 150
```

Out of 50 records in the batch, only the first 20 completed; **the remaining 30 lost processing** under the no-replay policy. This reduces commit operations, yet **widens the data-loss window**. Committing per record shrinks the loss window at higher overhead, while still not guaranteeing the just-committed record cannot be lost.

For multi-partition sources, track **progress per partition**. Never use the highest offset of one partition as a shared offset and skip other partitions.

## 3. What Is Guaranteed vs. What Is Not Guaranteed

### 3.1. What Can Be Asserted When Conditions Hold

When both source and receiver accurately enforce at-most-once delivery at a boundary:

- **A source record will not be redelivered more than once** within that contract's scope.
- After a successful source commit, the consumer can resume from the new cursor instead of replaying old records.
- Replay/reconciliation overhead for that delivery link alone may be lower.
- Operators accept the risk of losing records to simplify or lower latency for certain best-effort workloads.

These statements require **specific assumptions**: the source honors ACK/cursors, commits are durable, no two owners process the same record outside the contract, and no alternate channel replays events.

### 3.2. What Cannot Be Inferred

**At-most-once does NOT automatically guarantee**:

- Every record is delivered at least once;
- Every record is parsed/validated and audited;
- Every valid event appears in aggregates;
- No two **differently-IDed events** represent the same transaction;
- No side effect is written twice by application-level retries after timeout;
- A parallel `HashMap`/`Collector` is thread-safe;
- Checkpoints, RAM queues, sinks, and source progress share a consistent transaction;
- Global ordering across partitions or event-time window completeness;
- Zero data loss when sources/queues fill, retention expires, or workers crash;
- That the result qualifies as an **exactly-once business effect**.

### 3.3. Zero Duplicates Does Not Prove Complete Data

If a system has 100 source records and only 92 reach the sink, with none written twice:

```text
duplicateEffects = 0
missingEffects = 8
```

It may satisfy **"no replay"** on the source hop, yet **violates** a contract requiring revenue across all 100 records. With an **at-most-once** source, `duplicateRate≈0` is **insufficient** to declare the system accurate.

## 4. When Is At-Most-Once Acceptable?

Choose guarantees based on **the consequence of dropping an event**, not throughput alone.

| Data Type | Might At-Most-Once Fit? | Key Condition |
| --- | --- | --- |
| Best-effort, high-frequency telemetry | **Possibly** | Sample loss acceptable; track drop rate and coverage |
| Continuously updated status dashboards | **Possibly** | Newer snapshots supersede old ones; "stale" state still exists |
| Mouse cursor position / livestream presence | **Possibly** | Newer values render older ones obsolete |
| Approximate metrics from published sampling | **Possibly** | Disclose sampling/loss policy and error bounds |
| Re-creatable auxiliary notifications | **Possibly** | Rebuild path exists or alerts expire |
| Ledgers, payments, mandatory revenue reconciliation | **Usually not** | Must retain all valid events, replay, and idempotency |
| Strictly consistent inventory management | **Usually not** | Losing one mutation corrupts final state |
| Mandatory security/compliance audits | **Usually not** | Cannot silently omit evidence |
| Changelogs driving primary materialized views | **Usually not** | Missing a revision leaves wrong final state |
| Event-time windows requiring complete results | **Usually not** | Windows can miss events while still looking valid |

**Distinguish intentional dropping from unexpected loss.** Sampling 1/10 of events by contract is an explicit policy; randomly losing 10% due to early ACKs does not produce an unbiased statistical sample if loss probability depends on group, payload, peak load, or partition.

### 4.1. Example of Lossy Telemetry

An FPS monitoring app emits 60 samples/second and a dashboard only needs the latest reading:

- If `fps=58` is dropped and `fps=59` arrives right after, viewers may accept seeing only 59.
- If you need **exact counts of dropped frames** or to diagnose a 100 ms incident, losing samples can skew analysis.
- If users rely on **safety alerts**, never assume those are merely best-effort telemetry.

No guarantee is "best" without stating **SLOs, mandatory data, and acceptable error bounds**.

## 5. Data Example: No Redelivery Yet Revenue Is Still Short

Consider **12 source records** at offsets `0..11` in **one simulated partition**. Each record carries:

```text
sourcePosition = ("payment-events", partition=0, offset)
businessKey    = (tenantId, eventId)
status         = PAID | CANCELLED
amountVnd      = non-negative integer
eventTime      = ISO-8601 timestamp with offset
businessDay    = LocalDate(eventTime, Asia/Ho_Chi_Minh)
```

The pipeline computes revenue by `GroupKey=(businessDay,tenantId)`, counting only **unique valid PAID** records. Valid `CANCELLED` records are excluded from the metric; duplicate deliveries with the same business key and normalized payload are not added again; schema failures or conflicts go to `REJECTED`.

**Frozen dataset:**

| Offset | Logical Key | Status | Amount VND | VN Date | Explanation |
| ---: | --- | --- | ---: | --- | --- |
| 0 | T1/E1 | PAID | 100 | 29/11 | Valid |
| 1 | T1/E2 | PAID | 200 | 29/11 | Valid |
| 2 | T2/E1 | PAID | 50 | 29/11 | Valid, different tenant |
| 3 | T1/E3 | CANCELLED | 300 | 29/11 | Valid but excluded from revenue |
| 4 | T1/E4 | PAID | 80 | **28/11** | Valid |
| **5** | **T1/E5** | **PAID** | **500** | **29/11** | **Lost due to crash after pre-commit** |
| 6 | T2/E2 | PAID | 125 | 29/11 | Valid |
| 7 | T1/E2 | ` paid ` | 200 | 29/11 | Duplicate of offset 1, same `Instant` |
| 8 | T1/E6 | PAID | -5 | 29/11 | REJECTED: negative amount |
| 9 | T1/E7 | PAID | 75 | 29/11 | Valid |
| 10 | T2/E3 | PAID | 40 | **28/11** | Valid |
| 11 | T1/E1 | PAID | 999 | 29/11 | REJECTED: event key conflicts with offset 0 |

**Without crash:**

```text
sourceRecords=12
handled=12
acceptedUnique=9
duplicate=1
rejected=2
includedPAID=8
excludedCANCELLED=1
sum=1170 VND
```

**When pre-committing offset 5 then crashing before handler:**

```text
sourceRecords=12
handled=11
skippedOffsets={5}
acceptedUnique=8
duplicate=1
rejected=2
includedPAID=7
excludedCANCELLED=1
sum=670 VND

lostAmount = 1170 - 670 = 500 VND
```

No **offset** was executed twice by the handler in the simulation. Yet **offset 5 was skipped**, leaving exactly 500 VND missing. This illustrates the difference between **no redelivery** and **complete results**.

### 5.1. Per-Group Comparison

| GroupKey | Full Input Count/Sum | After At-Most-Once Crash | Discrepancy |
| --- | --- | --- | --- |
| 2026-11-28 / T1 | 1 / 80 | 1 / 80 | 0 |
| 2026-11-28 / T2 | 1 / 40 | 1 / 40 | 0 |
| 2026-11-29 / T1 | 4 / 875 | **3 / 375** | **Missing 1 and 500 VND** |
| 2026-11-29 / T2 | 2 / 175 | 2 / 175 | 0 |
| **Total** | **8 / 1,170** | **7 / 670** | **Missing 1 and 500 VND** |

Even when grand totals match, comparing **each GroupKey** remains essential: missing 100 VND in T1 and overcounting 100 VND in T2 can cancel out globally while per-tenant reports are still wrong.

## 6. Java 17: Simulating Pre-Commit, Crash, and Recovery

The program below uses Java Collections and Stream API to produce **two results from the same snapshot**:

1. **`fullReference`:** scans all 12 source records by offset, normalizes, and aggregates a baseline.
2. **`atMostOnce`:** before invoking the handler for each offset, updates `nextCommittedExclusive=offset+1` in a **simulated checkpoint**; at offset 5, simulates a crash after updating the cursor and **before invoking the handler**.
3. Continues with **the same simulated checkpoint** to show the consumer resuming from offset 6. Finally, reconciles handled count, skipped offsets, unique events, groups, and total amount.

**Important:** `Checkpoint` in this code is only **RAM state simulating a durable cursor**. The "restart" simply invokes the method again in the same JVM—**not a real process kill/restart**, and it does not write to a broker or database. Therefore, the program **illustrates semantics and potential failures** without proving durability or delivery guarantees of a real system.

### 6.1. Complete Source Code

Save as `AtMostOnceGuaranteeDemo.java` when practicing on Java 17:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.stream.IntStream;

public class AtMostOnceGuaranteeDemo {
    static final ZoneId BUSINESS_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");
    static final int CRASH_OFFSET = 5;

    record Raw(String tenantId, String eventId, String status,
               String amountVnd, String eventTime) {}
    record Delivery(int offset, Raw raw) {}
    record EventKey(String tenantId, String eventId) {}
    record Event(EventKey key, String status, BigDecimal amountVnd,
                 Instant eventTime, LocalDate businessDay) {}

    record GroupKey(LocalDate day, String tenantId)
            implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int dayCompare = day.compareTo(other.day);
            return dayCompare != 0
                ? dayCompare : tenantId.compareTo(other.tenantId);
        }
    }

    // Exact BigDecimal; immutable record to avoid shared-state races.
    record Stats(long count, BigDecimal sum) {
        static Stats zero() {
            return new Stats(0, BigDecimal.ZERO);
        }
        Stats plus(Stats other) {
            return new Stats(
                Math.addExact(count, other.count),
                sum.add(other.sum)
            );
        }
    }

    record Audit(int offset, String decision, String reason) {}

    static final class DataProblem extends RuntimeException {
        DataProblem(String code) { super(code); }
    }
    static final class SimulatedCrash extends RuntimeException {
        SimulatedCrash(int offset) {
            super("CRASH_AFTER_PRECOMMIT_AT_OFFSET_" + offset);
        }
    }

    static String required(String value, String code) {
        if (value == null || value.isBlank()) {
            throw new DataProblem(code);
        }
        return value.trim();
    }

    static Event normalize(Raw raw) {
        String tenant = required(raw.tenantId(), "MISSING_TENANT");
        String id = required(raw.eventId(), "MISSING_EVENT_ID");
        String status = required(raw.status(), "MISSING_STATUS")
            .toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new DataProblem("INVALID_STATUS");
        }

        // Sample contract: non-negative integer VND, no floating point.
        String money = required(raw.amountVnd(), "MISSING_AMOUNT");
        if (!money.matches("[0-9]+")) {
            throw new DataProblem("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(money);

        Instant eventTime;
        try {
            eventTime = OffsetDateTime.parse(
                required(raw.eventTime(), "MISSING_EVENT_TIME")
            ).toInstant();
        } catch (DateTimeParseException ex) {
            throw new DataProblem("INVALID_EVENT_TIME");
        }

        return new Event(
            new EventKey(tenant, id), status, amount, eventTime,
            eventTime.atZone(BUSINESS_ZONE).toLocalDate()
        );
    }

    // Handler/sink state lives in RAM: not a durable ledger.
    static final class Ledger {
        final Map<EventKey, Event> unique = new LinkedHashMap<>();
        final Map<GroupKey, Stats> groups = new TreeMap<>();
        final List<Audit> audit = new ArrayList<>();
        final List<Integer> handledOffsets = new ArrayList<>();
        long accepted, duplicate, rejected, included, excluded;

        void process(Delivery delivery) {
            handledOffsets.add(delivery.offset());
            Event event;
            try {
                event = normalize(delivery.raw());
            } catch (DataProblem problem) {
                rejected++;
                audit.add(new Audit(
                    delivery.offset(), "REJECTED", problem.getMessage()));
                return;
            }

            Event old = unique.putIfAbsent(event.key(), event);
            if (old != null) {
                if (old.equals(event)) {
                    duplicate++;
                    audit.add(new Audit(
                        delivery.offset(), "DUPLICATE", "SAME_EVENT"));
                } else {
                    rejected++;
                    audit.add(new Audit(
                        delivery.offset(), "REJECTED", "CONFLICTING_ID"));
                }
                return;
            }

            accepted++;
            audit.add(new Audit(
                delivery.offset(), "ACCEPTED", "VALID_UNIQUE"));
            if (!event.status().equals("PAID")) {
                excluded++;
                return;
            }
            included++;
            GroupKey key = new GroupKey(
                event.businessDay(), event.key().tenantId());
            groups.merge(
                key, new Stats(1, event.amountVnd()), Stats::plus
            );
        }

        BigDecimal totalAmount() {
            return groups.values().stream()
                .map(Stats::sum)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        }
        long totalCount() {
            return groups.values().stream()
                .mapToLong(Stats::count).sum();
        }
        void checkInternalInvariants() {
            if (handledOffsets.size() != audit.size()
                    || handledOffsets.size() !=
                        accepted + duplicate + rejected
                    || unique.size() != accepted
                    || accepted != included + excluded
                    || included != totalCount()) {
                throw new IllegalStateException(
                    "INTERNAL_RECONCILIATION_FAILED");
            }
        }
    }

    // Simulates a "durably persisted" checkpoint.
    // In practice, must wait for source confirmation of commit success.
    static final class Checkpoint {
        int nextCommittedExclusive = 0;

        void precommit(int expectedOffset) {
            if (nextCommittedExclusive != expectedOffset) {
                throw new IllegalStateException(
                    "UNEXPECTED_OFFSET_" + expectedOffset);
            }
            nextCommittedExclusive = expectedOffset + 1;
        }
    }

    // One run; on crash, caller invokes again with same checkpoint.
    static void processAtMostOnce(
            List<Delivery> source, Checkpoint checkpoint,
            Ledger ledger, int crashOffset) {
        for (int position = checkpoint.nextCommittedExclusive;
             position < source.size(); position++) {
            Delivery delivery = source.get(position);
            if (delivery.offset() != position) {
                throw new IllegalStateException(
                    "SOURCE_OFFSET_NOT_CONTIGUOUS");
            }

            // At-most-once decision point:
            // cursor advances BEFORE handler sees the record.
            checkpoint.precommit(delivery.offset());

            // Crashing here prevents this offset from being redelivered.
            if (delivery.offset() == crashOffset) {
                throw new SimulatedCrash(delivery.offset());
            }
            ledger.process(delivery);
        }
    }

    static Ledger fullReference(List<Delivery> source) {
        Ledger result = new Ledger();
        for (Delivery delivery : source) {
            result.process(delivery);
        }
        return result;
    }

    static void expectGroup(
            Ledger ledger, String day, String tenant,
            long count, String amount) {
        GroupKey key = new GroupKey(
            LocalDate.parse(day), tenant);
        Stats actual = ledger.groups.get(key);
        if (actual == null || actual.count() != count
                || actual.sum().compareTo(
                    new BigDecimal(amount)) != 0) {
            throw new IllegalStateException(
                "WRONG_GROUP_" + key);
        }
    }

    static void assertNoReprocessing(
            Ledger ledger, int sourceSize) {
        Set<Integer> uniqueOffsets =
            new HashSet<>(ledger.handledOffsets);
        if (uniqueOffsets.size() != ledger.handledOffsets.size()) {
            throw new IllegalStateException(
                "REPROCESSED_SOURCE_OFFSET");
        }
        if (ledger.handledOffsets.stream()
                .anyMatch(i -> i < 0 || i >= sourceSize)) {
            throw new IllegalStateException(
                "HANDLED_UNKNOWN_SOURCE_OFFSET");
        }
    }

    static List<Delivery> sampleSource() {
        List<Raw> raw = List.of(
            new Raw("T1", "E1", "PAID", "100",
                "2026-11-28T17:01:00Z"),
            new Raw("T1", "E2", "PAID", "200",
                "2026-11-28T17:02:00Z"),
            new Raw("T2", "E1", "PAID", "50",
                "2026-11-28T17:03:00Z"),
            new Raw("T1", "E3", "CANCELLED", "300",
                "2026-11-28T17:04:00Z"),
            new Raw("T1", "E4", "PAID", "80",
                "2026-11-28T16:59:00Z"),
            // Offset 5: processing lost after precommit then crash.
            new Raw("T1", "E5", "PAID", "500",
                "2026-11-28T17:05:00Z"),
            new Raw("T2", "E2", "PAID", "125",
                "2026-11-28T17:06:00Z"),
            // Same E2/T1, same Instant, different offset representation.
            new Raw("T1", "E2", " paid ", "200",
                "2026-11-29T00:02:00+07:00"),
            new Raw("T1", "E6", "PAID", "-5",
                "2026-11-28T17:08:00Z"),
            new Raw("T1", "E7", "PAID", "75",
                "2026-11-28T17:09:00Z"),
            new Raw("T2", "E3", "PAID", "40",
                "2026-11-28T16:55:00Z"),
            // Conflict: same event key E1/T1 but different amount.
            new Raw("T1", "E1", "PAID", "999",
                "2026-11-28T17:01:00Z")
        );
        return IntStream.range(0, raw.size())
            .mapToObj(i -> new Delivery(i, raw.get(i)))
            .toList();
    }

    public static void main(String[] args) {
        List<Delivery> source = sampleSource();
        Ledger baseline = fullReference(source);
        Checkpoint checkpoint = new Checkpoint();
        Ledger reduced = new Ledger();
        int crashes = 0;

        try {
            processAtMostOnce(
                source, checkpoint, reduced, CRASH_OFFSET);
        } catch (SimulatedCrash ex) {
            crashes++;
            System.out.println("SIMULATED_CRASH offset=5"
                + " after=PRECOMMIT before=HANDLER");
        }

        // Simulated "recovery" with checkpoint still in RAM.
        // Does not restart JVM or read durable storage.
        processAtMostOnce(source, checkpoint, reduced, -1);

        baseline.checkInternalInvariants();
        reduced.checkInternalInvariants();
        assertNoReprocessing(reduced, source.size());

        Set<Integer> lostPositions = IntStream
            .range(0, source.size()).boxed()
            .collect(java.util.stream.Collectors.toCollection(
                TreeSet::new));
        lostPositions.removeAll(reduced.handledOffsets);

        if (source.size() != 12 || crashes != 1
                || checkpoint.nextCommittedExclusive != 12
                || !lostPositions.equals(Set.of(5))
                || baseline.handledOffsets.size() != 12
                || reduced.handledOffsets.size() != 11
                || baseline.accepted != 9
                || baseline.duplicate != 1
                || baseline.rejected != 2
                || baseline.included != 8
                || baseline.excluded != 1
                || reduced.accepted != 8
                || reduced.duplicate != 1
                || reduced.rejected != 2
                || reduced.included != 7
                || reduced.excluded != 1
                || baseline.totalAmount().compareTo(
                    new BigDecimal("1170")) != 0
                || reduced.totalAmount().compareTo(
                    new BigDecimal("670")) != 0
                || baseline.groups.size() != 4
                || reduced.groups.size() != 4) {
            throw new IllegalStateException(
                "GOLDEN_EXPECTATION_FAILED");
        }

        expectGroup(baseline, "2026-11-28", "T1", 1, "80");
        expectGroup(baseline, "2026-11-28", "T2", 1, "40");
        expectGroup(baseline, "2026-11-29", "T1", 4, "875");
        expectGroup(baseline, "2026-11-29", "T2", 2, "175");
        expectGroup(reduced, "2026-11-28", "T1", 1, "80");
        expectGroup(reduced, "2026-11-28", "T2", 1, "40");
        expectGroup(reduced, "2026-11-29", "T1", 3, "375");
        expectGroup(reduced, "2026-11-29", "T2", 2, "175");

        System.out.printf(
            "SOURCE records=%d referenceHandled=%d"
            + " accepted=%d included=%d sum=%s%n",
            source.size(), baseline.handledOffsets.size(),
            baseline.accepted, baseline.included,
            baseline.totalAmount().toPlainString());
        System.out.printf(
            "AT_MOST_ONCE nextCommittedExclusive=%d handled=%d"
            + " skipped=%s accepted=%d duplicate=%d rejected=%d"
            + " included=%d excluded=%d sum=%s%n",
            checkpoint.nextCommittedExclusive,
            reduced.handledOffsets.size(), lostPositions,
            reduced.accepted, reduced.duplicate,
            reduced.rejected, reduced.included, reduced.excluded,
            reduced.totalAmount().toPlainString());
        System.out.printf(
            "MISSING_EFFECTS count=%d amount=%s%n",
            baseline.totalCount() - reduced.totalCount(),
            baseline.totalAmount().subtract(
                reduced.totalAmount()).toPlainString());
        reduced.groups.forEach((key, stats) ->
            System.out.printf(
                "%s | %s | count=%d sum=%s VND%n",
                key.day(), key.tenantId(),
                stats.count(), stats.sum().toPlainString()));
        System.out.println("NO_REPROCESSING=PASS");
        System.out.println("COMPLETENESS=FAIL_EXPECTED");
    }
}
```

### 6.2. How to Run and Expected Output

```text
javac AtMostOnceGuaranteeDemo.java
java AtMostOnceGuaranteeDemo
```

```text
SIMULATED_CRASH offset=5 after=PRECOMMIT before=HANDLER
SOURCE records=12 referenceHandled=12 accepted=9 included=8 sum=1170
AT_MOST_ONCE nextCommittedExclusive=12 handled=11 skipped=[5] accepted=8 duplicate=1 rejected=2 included=7 excluded=1 sum=670
MISSING_EFFECTS count=1 amount=500
2026-11-28 | T1 | count=1 sum=80 VND
2026-11-28 | T2 | count=1 sum=40 VND
2026-11-29 | T1 | count=3 sum=375 VND
2026-11-29 | T2 | count=2 sum=175 VND
NO_REPROCESSING=PASS
COMPLETENESS=FAIL_EXPECTED
```

The last two lines **do not contradict each other**: the system processed no offset twice, yet **one effect is missing** compared to the full source.

### 6.3. Offset-by-Offset Walkthrough

```text
Initially: checkpoint.nextCommittedExclusive = 0

offset 0:
  precommit next=1 -> handler -> T1/E1 +100
...
offset 4:
  precommit next=5 -> handler -> T1/E4 +80

offset 5:
  precommit next=6 -> CRASH (HANDLER NOT CALLED)

simulated restart:
  read checkpoint.next=6
offset 6..11:
  precommit each position -> handler
  does not go back to offset 5

End:
  checkpoint.next=12
  sourceRecords=12
  handlerInvocations=11
  skipped=[5]
```

Key details:

- **Offset 5 belongs to a valid 500 VND transaction**, so losing its processing lowers revenue by exactly 500.
- Offset 7 is a **duplicate business event** of offset 1, even at a different source offset. The transport may deliver **each offset at most once**, yet input data can still contain two records for the same logical event. Business deduplication is a separate layer of protection.
- Offset 8 is **invalid data**; even under at-most-once, if the handler is actually invoked, we must classify it as `REJECTED`, not lump it together with records **lost before processing**.
- Offset 11 shares event key `T1/E1` with a different amount (100→999); it must not be treated as a content-identical duplicate delivery. The example's rule sends it to `REJECTED/CONFLICTING_ID`.
- Offsets 4 and 10 fall on **28/11 in Vietnam time**, showing that grouping depends on **event time**, not when the consumer restarts.

### 6.4. Simulation Limitations and Risks

The program has **no** durable checkpoint, HTTP server, Kafka, durable queue, database transactions, or real restarts. `Checkpoint` and `Ledger` remain on the heap when the method throws `SimulatedCrash`. An actual killed process loses those variables.

To implement at-most-once across restarts requires at least a **source with durable checkpoints/ACKs and guaranteed resumption from the committed position**. If the source commit fails, the application must decide again per protocol; never treat calling `precommit()` in RAM as a real commit.

The code also holds the entire source, audit log, dedup map, and output map in RAM, fitting a **finite illustrative problem**. It does **not** prove the pipeline can run unboundedly without running out of memory. Production requires checkpoints, retention, bounded buffers, state backends, and dedicated error policies.

## 7. At-Most-Once Across Ingestion Protocols

You cannot claim a product or API "is at-most-once" from its name alone. You must examine the **order of ACK and processing**, redelivery contracts, and consumer configuration.

### 7.1. Broker/Log: Commit Offset Before Invoking Handler

An **illustrative, SDK-agnostic** algorithm:

```text
for each partition:
    batch = poll()
    commit position past batch and WAIT_FOR_DURABLE_SUCCESS
    if commit failed or outcome unknown:
        DO NOT process batch under assumed at-most-once
        resolve commit status / follow failure policy
    for record in batch:
        parse -> validate -> transform -> sink

After crash:
    resume from committed position
```

This path risks **losing every unprocessed record in the pre-committed batch**. Per-partition `poll` handling, offset management, and commit mechanics vary by broker; the pseudocode above describes only the semantic strategy.

**You cannot simply enable auto-commit and label it at-most-once.** Time-based auto-commit can fire **after** handlers begin (sometimes causing replay) or fire too early (dropping data). You must verify the exact sequence in which the application determines and commits offsets, whether the source can redeliver during rebalances, and whether the sink performs independent retries of side effects.

### 7.2. Message Queue: ACK Before Processing

A queue API that ACKs/deletes a message before processing:

```text
message = receive()
ack(message)                // wait for confirmation if contract supports it
doBusinessProcessing(message)
```

If a crash occurs after ACK, the message may disappear from the queue even though no result was persisted. If `ack` fails or times out, behavior must follow the queue contract; **do not assume calling ACK means it succeeded**.

Conversely, `process → durable sink → ack` can cause **redelivery** after a crash before ACK, yielding at-least-once delivery if the queue retains/retries properly and requiring downstream idempotency.

### 7.3. Webhook Push: Source Sends Once Without Retry

A producer issuing an HTTP POST and **not retrying** on network timeout can create best-effort/at-most-once attempt behavior on the producer side. However:

- The producer only knows it **sent the request**, not whether the endpoint wrote successfully.
- The endpoint may have processed it while the response was lost; if another component also resends it, effects may duplicate.
- If the producer emits **two different logical messages** for the same transaction, one delivery per message can still cause double counting.
- If the webhook enters a RAM queue and the server returns `2xx` before durable persistence, a crash loses the event even though the sender believes it was received.

Before calling a webhook pipeline "at-most-once," verify: **does the producer retry, on which statuses, is `eventId` stable, at what milestone does ingress ACK, and is there a durable inbox?**

### 7.4. At-Most-Once of a Scheduled Job Task

A scheduler may try to avoid running two task attempts for the same `jobId`. Yet if the task runs once and crashes before writing all outputs, the remaining data is still missing. Conversely, if the scheduler reruns the task while the sink uses idempotent upserts, **task execution count > 1** does not mean **business effect count > 1**.

Do not use the same word "once" for **task execution**, **record delivery**, and **database effect** without specifying the subject.

## 8. Business Results: Missing Data Can Still Satisfy the Delivery Guarantee

At-most-once is often discussed as a choice for "no duplicate records." Yet in the DATA_PROCESSING module, computation includes additional stages:

```mermaid
flowchart LR
    S["Committed source"] --> C["Early ACK/commit"]
    C --> P["Validate/normalize"]
    P --> D["Dedup/event state"]
    D --> F["Filter"]
    F --> J["Join/enrichment"]
    J --> G["Group/window aggregate"]
    G --> K["Sink"]
    C -. "Crash/lost milestone" .-> L["Missing records in all downstream stages"]
```

**Losing a single input can affect multiple metrics**:

- `count` decreases by one if the missing record qualified for a group.
- `sum` decreases by the missing record's amount, distorting revenue discrepancies or risk metrics.
- `min/max` can be wrong if the missing record happened to be an extremum.
- `distinctCustomers` can drop if it was a customer's sole appearance.
- `average` can rise or fall depending on the missing value; it is not merely subtracting a value from the numerator.
- A missing event before a **join** can drop multiple output pairs under a one-to-many join contract.
- A missing event before **window membership** can cause **multiple windows** to undercount simultaneously.
- A missing revision can leave a materialized view stuck at **stale state** even if all earlier deliveries were complete.

### 8.1. Filtering Does Not Fix Lost Data

Never lump these four situations into a single "dropped record" branch:

| Situation | Meaning | Example |
| --- | --- | --- |
| **EXCLUDED_BY_RULE** | Valid event outside the metric | `CANCELLED` excluded from `PAID` revenue |
| **REJECTED** | Handler saw record and found contract violation | `amountVnd=-5` |
| **DUPLICATE** | Handler saw repeated logical event by key/payload | `T1/E2` emitted twice |
| **MISSING_BEFORE_HANDLER** | No decision because record was skipped after early ACK/commit | Offset 5 in the Java demo |

`REJECTED` carries `sourceRef/reason` only when the handler actually processed the record and wrote a trace. A record that **never entered the handler** usually has no record-level audit entry. Detecting its absence requires comparing against a **manifest, source log, offset/record count, or independent reference source**.

### 8.2. Dedup State Can Also Be Affected

Suppose valid event `E1` is sent at offset 5 and lost before the handler. Later, the producer sends a new delivery of **the same E1** at offset 10:

1. An at-most-once consumer can process offset 10 once.
2. Because dedup state never saw E1 at offset 5, offset 10 may be accepted as **the first occurrence**.
3. The result **may recover by sheer luck** if the producer resends identical content, though **this is not a guarantee** of at-most-once.
4. If the producer **does not resend**, the effect is permanently lost within the committed source range.
5. If offset 10 carries a different revision, apply revision rules rather than treating all matching `eventId`s as duplicates.

You cannot use an accidentally correct final result as proof that "every delivery was processed."

### 8.3. Corrections/Revisions Are Riskier Than Append-Only

Suppose order `T1/O9` goes through a sequence of changes:

```text
revision 1: PAID 100 VND
revision 2: PAID 150 VND
revision 3: CANCELLED
```

If revision 2 is lost at an at-most-once step, yet revision 3 is applied against current state with proper retraction logic, final state may still end up CANCELLED. However, if revision 3 is lost, the system may keep `PAID 150` forever despite cancellation. If revision 2 changed the date/segment and revision 3 depended on it, losing revision 2 can even cause **retraction from the wrong group**.

Thus, a materialized view consuming an at-most-once change stream often requires **full snapshots or periodic reconciliation** when business rules demand complete accuracy. When the source cannot replay enough history, rebuilding from the source system of record may be necessary instead of "retrying an event" that was already discarded.

## 9. Batch, Streaming, and Distributed Processing

### 9.1. Batch: Batch Pre-Commit Creates Large Loss Windows

In batch ETL, a 1,000,000-record file is processed in 10,000-row chunks. If a job marks chunk 42 "DONE" **before** writing output, crashing after 1,000/10,000 rows can lose **9,000 rows** when the scheduler skips the marked chunk.

To fix this when **data loss is unacceptable**:

- Put chunks in `IN_PROGRESS` and mark `DONE` only after the output/manifest has committed appropriately.
- Tag every attempt with `runId`, `chunkId`, and `attemptId`; publish only one attempt.
- Use key/version-idempotent output or transactions for safe retries.
- Reconcile source file manifests, record counts, checksums, and per-group sums.
- If the job only requires best-effort, document **chunk-drop policies**, loss rates, and metric impact.

A batch run assembling partials from multiple partitions **is not automatically complete** if a partial was marked finished too early and dropped data.

### 9.2. Streaming: Offsets, Retention, and Long-Lived State

In continuous streaming, a source may never terminate. When consuming at-most-once:

- Early ACK/commit can lose entire events when a worker crashes.
- Consumers still need bounds on `maxPollRecords`, `inFlightBytes`, queue sizes, and state cardinality.
- When committing across multiple partitions, track **a vector of source positions**, not a single shared offset.
- Some engines/brokers can still redeliver under specific scenarios despite an application's early-ACK design; never declare a guarantee without testing real failures/rebalances.
- If an event is dropped before window state, the engine can emit **incomplete results and close the window** on watermark; watermarks cannot recover data that never arrived.
- If later repair is required, ensure **replay/backfill** from a trusted source that retains events, or a reconcilable correction/version path.

**At-most-once does not vanish just because you use a window/aggregation framework.** A streaming engine may offer strong internal checkpoints, while end-to-end guarantees still depend on **source, sink, effect, and commit configuration**.

### 9.3. Event Time, Watermarks, and Sliding Windows

Example of a 10-minute window sliding every 5 minutes:

```text
E5.eventTime = 10:07
E5 belongs to:
  [10:00,10:10)
  [10:05,10:15)

E5 is lost before handler:
  both windows miss E5's contribution.
```

If the same `E5` is later resent under an appropriate logical revision, the engine must use the **original event time**, not assign it by replay time. Updating both windows also depends on **allowed lateness**, state retention, and retraction/upsert policies. **Do not blindly add the resent event to the current window** just because it was processed at 10:30.

Reconciling sliding windows must use **membership counts** rather than assuming `sum(window.count)=includedUnique` for all configurations. If an event belonging to two windows is lost, two contributions are missing; the unique event count is still short by **one**.

### 9.4. Distributed Execution: Different Partitions Can Lose Different Offsets

In a consumer group with three source partitions:

```text
partition p0: checkpoint nextOffset=101
partition p1: checkpoint nextOffset=260
partition p2: checkpoint nextOffset=44
```

If p1's worker crashes after committing offset 260, some records before 260 **may never have been processed**. The offset vector states where the consumer **intends to resume**, not that every prior record produced an effect.

Changing worker counts or rebalancing:

- Partitions may change owners, yet events already marked past **do not magically reappear**.
- If source retention is insufficient, rebuilding after detecting loss becomes difficult.
- A hot partition may lose more records if the application pre-commits large batches right when it is overloaded.
- **Adding threads** cannot recover data already skipped before handlers.
- **Changing partition counts** requires state migration/checkpointing/fencing to avoid both losing and duplicating state during rescaling.

If business keys route by `(tenantId,orderId)` while results aggregate by `(day,tenantId,segment)`, losing an order upstream causes downstream partials to undercount; shuffling/merging **cannot recreate lost data**.

## 10. Backpressure and At-Most-Once Are Independent Concerns

A source can emit faster than the processor/sink. For example:

```text
offeredRate = 12,000 events/s
sinkEquivalentCapacity = 8,000 events/s
backlogGrowth ≈ 4,000 events/s
after 60 seconds ≈ 240,000 events
```

At-most-once **is not a capacity-scaling solution**. It only defines delivery/retry behavior. If a system **drops on queue full**, state clearly that this is **load shedding / violating or exercising an explicitly permitted loss contract**, not an inherent benefit of at-most-once.

### 10.1. RAM Queues and Early ACKs

```text
source -> consumer ACKs immediately -> bounded RAM queue -> worker -> sink
```

If the queue fills up after the consumer already ACKed, an un-enqueued record may be lost. If enqueued and the process crashes, queued records are also lost. A fixed-capacity `ArrayBlockingQueue` prevents **OOM**, yet **provides zero durability**.

Options:

- For **best-effort**, drop with statistics, exposing `droppedRecords`, reasons, sources, and error bounds.
- For **mandatory data**, instead of early ACK, use a durable inbox, replayable sources, and post-effect commits—meaning reconsidering the guarantee.
- When sources/brokers support holding backlogs, **slow down polling/fetching and cap in-flight work** rather than buffering everything in RAM.
- When sinks are slow, use batching, partial aggregation, concurrency throttling, state stores, and retention monitoring; do not claim these automatically deliver exactly-once.

### 10.2. Do Not Let Retry Storms Create False Duplicates

If an independent downstream step retries an HTTP/DB write after a timeout, at-most-once delivery from the source **does not stop side effects from executing multiple times**. For instance, the database received and committed `+100` while the response was lost; the worker retries `UPDATE total=total+100`, potentially adding 200 even though the source delivered only once.

If the business requires **at-most-once effect** at the sink, you must use **idempotency keys, unique constraints, versioned upserts, or transactions** at the sink boundary; when commit status is uncertain, query/resolve per contract rather than blindly retrying non-idempotent additions.

## 11. Observability: Detecting Data Loss Requires a Reference Source

An at-most-once system without replay can drop records **without the handler logging anything about them**. Therefore, observe both **the source side** and **the receiver side**.

| Metric | Meaning | Limitation |
| --- | --- | --- |
| `source_records_emitted` | Records emitted by source in snapshot/scope | Not always provided by producers |
| `source_checkpoint_next_offset` | Source position intended for resumption | **Does not prove** all prior offsets were processed |
| `handler_invocations` | Actual handler invocations | Excludes records lost before handler |
| `accepted_unique` | Valid events accepted and deduplicated | Excludes records that never reached handler |
| `duplicate_deliveries` | Business events received repeatedly by handler | Being 0 does not prove completeness |
| `rejected_by_reason` | Contract-violating records inspected | Excludes records dropped before validation |
| `sink_committed_count` | Durably persisted decisions/effects | Must distinguish row counts from event counts |
| `precommit_to_handler_gap` | Gap between committed cursor and handler-processed position | Meaningful only if instrumentation is safe |
| `skipped_source_positions` | Source positions lacking corresponding decisions | Requires manifests/sequences or independent reconciliation |
| `queue_drop_count/by_reason` | Data dropped due to quota/capacity | Attach sourceRef and policy when possible |
| `missing_group_count/sum` | Deviation from full recompute | Requires identical source snapshot and rule version |
| `source_retention_remaining` | Time left for replay/backfill | Past retention, repairs may be impossible |
| `sink_latency_p95/p99` | Whether sink latency increases post-ACK risk | Low latency does not prove completeness |

### 11.1. A Misleading Equation

If you reconcile only **records that entered the handler**, you may observe:

```text
handlerInvocations
    = acceptedUnique + duplicate + rejected

11 = 8 + 1 + 2
```

The equation **holds**, yet **fails to catch that offset 5 was lost**, because both numerator and denominator cover only the 11 handled records. Detecting the gap requires:

```text
sourceSnapshotRecords
    = handlerInvocations + missingBeforeHandler

12 = 11 + 1
```

In production, you must also account for **pending/in-flight** records, failed transactions, source retries, and join fanout. Never compare `sourceRecords` emitted up to a new offset against `handlerInvocations` still in progress and conclude data is missing; freeze **the same scope, cutoff time, and final state**.

### 11.2. Contiguous Offsets Alone Do Not Prove Zero Effect Gaps

A checkpoint `nextOffset=12` can result from either:

```text
Path A: processed all offsets 0..11
Path B: pre-committed all 0..11,
        yet failed to process offset 5
```

Both yield `nextOffset=12`. **Checkpoints do not replace output manifests.** If the source has purged record 5 and no data exists to recompute from that source, an independent source of record or backup is needed; sometimes **full recovery is impossible**.

### 11.3. Recording Evidence Without Making False Promises

You can log/emit metrics at milestones:

```text
DELIVERED(sourceRef)
PRECOMMITTED(sourceRef)
HANDLER_STARTED(sourceRef)
PROCESSED(sourceRef, decision)
SINK_COMMITTED(sourceRef, outputVersion)
```

However, if those logs reside only in RAM within the same crash-prone process, absence of a log **is not absolute proof**. Accurate reconciliation requires **a sufficiently durable independent source, durable audits/manifests, and comparisons by sourceRef/offset vector**. This overhead can negate the simplicity advantage of at-most-once, which is why critical data usually demands stronger guarantees.

## 12. Designing the Result Contract: Choosing Guarantees by Consequence

Before choosing at-most-once, define:

| Question | Examples of Appropriate Answers |
| --- | --- |
| What is a record? | A temperature reading; an order change request; a payment transaction |
| Consequence of losing a record? | Minor telemetry error; missed notification; ledger discrepancy |
| Can it be rebuilt from the source system? | New snapshot available, or source log retained 30 days |
| Are duplicate records acceptable? | Can dedup by `(tenantId,eventId)` |
| Is per-key ordering required? | Order revisions must follow version rules |
| Are consistent state/windows needed? | 5-minute window must hold all event-time records in the frozen scope |
| Must every record produce an audit trail? | Yes for compliance events |
| Who is the source of truth? | Origin ledger, immutable event log, or periodic snapshot |
| What is the error tolerance? | Max 0.1% telemetry sample loss, zero lost monetary transactions |
| Recovery SLA? | Rebuildable within 1 hour from durable source snapshot |

A **sound engineering decision** might use at-most-once for **UI refresh bulletins** where newer snapshots replace older ones, while using **at-least-once delivery + idempotent sinks** for **reconciled transactions**. One application can apply different guarantees across **two data channels**, provided contracts and metrics never bleed together.

### 12.1. At-Most-Once May Suffice for Latest-Value Problems

For a dashboard showing only `latest temperature`, if the 10:00:00 sample drops while 10:00:01 arrives, the monitoring goal may still be met. Still, **last-write-wins** must be defined by **event version/time and conflict rules**, not arbitrarily by "whichever thread finished last" when data arrives out of order.

If the dashboard needs the **exact count of threshold breaches per day**, dropping samples makes the count wrong. Even within telemetry, **different metrics require different guarantees**.

### 12.2. Strengthening Guarantees When Requirements Tighten

Starting from a best-effort pipeline, you can upgrade each boundary:

1. **Durable source:** retain event logs/inboxes long enough to replay within SLA.
2. **ACK after safe milestone:** never finalize progress before effects are durably persisted or replayable.
3. **Business identity:** choose proper dedup/version keys; separate duplicates from revisions.
4. **State/sink:** transactions or idempotent upserts/changelogs; versioned output keys.
5. **Reconciliation:** periodically cross-check against an independent source on identical snapshot/offset/rule version.
6. **Late/correction path:** update previously emitted groups and windows, or backfill per policy.
7. **Failure injection:** crash-test at every milestone before claiming the guarantee holds.

**Never simply change a configuration label** from at-most-once to exactly-once. If the sink supports only non-idempotent additions, committing offsets after sink writes still leaves a retry window that duplicates effects.

## 13. Testing At-Most-Once Guarantees Within Scope

Happy-path tests cannot distinguish at-most-once from at-least-once, because both process all data when no errors occur. You must **inject faults precisely at commit/handler/sink boundaries**.

### 13.1. Fault Matrix

| Fault Injection Point | Expectation for a Valid Pre-Commit At-Most-Once Path | What Must Be Verified |
| --- | --- | --- |
| Before source commit succeeds | Do not treat as committed when status is unclear | Do not assume offset advanced |
| **Right after pre-commit, before handler** | Record may be lost, not redelivered past committed cursor | Zero handler invocations; gap against source detected |
| After parse, before state update | Record may lose effect | Audit/ledger reconciled against source |
| After RAM state update, before state snapshot | State may be lost on restart | Checkpoint and source cursor diverge |
| After sink commit, before app receives response | Effect may already exist despite lost response | Do not replay non-idempotent additions |
| After whole-batch source pre-commit, mid-batch | Unprocessed batch tail may be lost | Accurate count of missing offsets |
| Source commit timeout with unknown outcome | Progress cannot be confirmed | Do not pick an arbitrary interpretation |
| Executor queue full after ACK | Events may drop if no alternate store exists | Drop metrics / ACK contract |
| Worker rebalance while old owner still runs | Risk of violating single-execution at processing layer | Fencing and ownership protocol |
| Producer emits two source records for same event | Transport may deliver each record once | Separate business-key dedup |
| Sink retries after timeout | May duplicate side effects | Sink idempotency/transaction |
| Watermark closes window while events are missing | Window may emit incomplete final results | Source completeness/late/backfill |

### 13.2. Testing No-Reprocessing and Completeness Are Separate Tests

**No-reprocessing test** in simulation:

```java
Set<Integer> uniqueHandledOffsets = new HashSet<>(
    ledger.handledOffsets
);
if (uniqueHandledOffsets.size()
        != ledger.handledOffsets.size()) {
    throw new AssertionError("SOURCE_OFFSET_HANDLED_TWICE");
}
```

**Completeness test** requires the source set:

```java
Set<Integer> missing = IntStream.range(0, source.size())
    .boxed()
    .collect(java.util.stream.Collectors.toSet());
missing.removeAll(ledger.handledOffsets);

// In the demo, a crash is intentionally injected at offset 5:
if (!missing.equals(Set.of(5))) {
    throw new AssertionError("UNEXPECTED_SOURCE_GAP");
}
```

These snippets illustrate **verification ideas on a finite List**: with a real broker/cluster, determining the target offset set, in-flight state, per-partition cutoffs, and durable outcome tracking is more complex.

### 13.3. Golden Datasets to Avoid False Self-Consistency

A pipeline can verify:

```text
handled = accepted + duplicate + rejected
```

and still **miss records lost before the handler**. At minimum, use one independent benchmark:

- A source snapshot/manifest containing source record identities and checksums;
- An origin transaction table or authoritative system of record;
- An immutable log retaining the exact range and version;
- A full recompute via independent code/SQL outside the regular processing path.

Compare **sets of business event keys**, final state, group counts, `count`, `sum`, revision status, and watermark/window versions—not just grand totals. Matching totals can hide canceling missing and duplicate errors.

### 13.4. PASS/FAIL Criteria Must Follow the Contract, Not Just the Name

In the Java example:

```text
NO_REPROCESSING=PASS
COMPLETENESS=FAIL_EXPECTED
```

If the contract is **best-effort at-most-once delivery**, this outcome may fall within acceptable limits provided operators observe it and have a `loss budget`. If the contract is **no lost payments**, this is a **business FAIL**, even though the "no reprocessing" test passed.

## 14. Common Misconceptions

| Misconception | Why It Is Wrong | Correct Understanding |
| --- | --- | --- |
| "At-most-once = every event exactly once" | Can be **0 times** | No more than one delivery within scope |
| "No duplicates means accurate" | Events can be lost before handler | Completeness/reconciliation is required |
| "Calling ACK means committed" | ACK can fail or time out | Wait for durable confirmation per API |
| "Auto-commit is always at-most-once" | Commit timing can fall before or after processing | Inspect mechanisms and run real crash tests |
| "Early ACK never loses data" | Crash between ACK and sink | At-most-once accepts loss risk |
| "Committed offset proves every record processed" | Offsets track progress, not an outcome manifest | Compare source positions with handler/sink evidence |
| "One partition offset = one eventId" | Source position differs from business identity | Keep both keys |
| "Without source redelivery, the sink cannot double count" | Workers can retry side effects | Idempotent sinks/transactions |
| "An in-RAM `HashSet` suffices for dedup" | Restarts lose the set | Durable state needed for cross-crash guarantees |
| "Bounded queues prevent loss" | RAM queues crash or drop when full | ACK contract, durable inbox, or loss policy |
| "Adding threads/partitions fixes lost events" | Pre-committed skipped events stay skipped | Change guarantee/replay, fix bottlenecks |
| "Watermark means all old events arrived" | Watermark is a progress signal with assumptions | Late-event/backfill and completeness |
| "`CANCELLED` is a lost record" | It was processed, just excluded from PAID metrics | Distinguish excluded from missing |
| "All source duplicates are redeliveries" | Sources can emit multiple independent records | Dedup by logical ID, revision policy |
| "At-most-once suits all data for low latency" | Losing financial/audit events has severe impact | Choose by business requirements |
| "Matching sums mean every group is right" | Per-group errors can cancel out | Compare union of GroupKeys + count/sum |
| "Losses can always be fixed after source retention expires" | Records no longer exist to rebuild | Retain origin sources/backups as needed |

## 15. Practice Exercises

**Exercise 1 — Semantics.** For a record `m`, explain why `deliveryAttempts(m)=0` still fits at-most-once. If a system processes every record exactly once, can it be called at-most-once? What makes the second requirement stronger?

**Exercise 2 — ACK Ordering.** Consider `commit offset → process data → write sink`. If a crash happens after commit and before handler, what occurs on consumer restart? Contrast this with `write sink → commit offset` crashing in between.

**Exercise 3 — Batch Pre-Commit.** A consumer polls `[100,150)`, commits nextOffset 150, processes 100..119, and crashes at 120. Without replay, how many records lack effects? Why does per-record pre-commit shrink the loss window without eliminating it?

**Exercise 4 — Java Numbers.** In the 12-record example, after crashing at offset 5: how many handler invocations, accepted unique, duplicate, rejected, included, and excluded records are there? What is the remaining revenue? Why doesn't `nextCommittedExclusive=12` prove completeness?

**Exercise 5 — Dedup vs. Delivery.** Two different offsets carry `T1/E2` with identical amount and `Instant` but different timestamp formatting. Does offset-level at-most-once allow the handler to receive both? Why is business deduplication still required?

**Exercise 6 — Bad Data vs. Missing Data?** Classify: (a) valid `CANCELLED`, (b) negative amount, (c) duplicate delivery with identical event key/content, (d) a source offset skipped after pre-commit. Which case lacks handler-level audit entries without an independent reference source?

**Exercise 7 — Sink Retry.** Event E7 is processed once by the consumer; `UPDATE revenue=revenue+75` actually commits while the client times out, and the app retries the statement. How can the result go wrong? Does at-most-once source delivery protect the sink?

**Exercise 8 — Two Windows.** Event E5 belongs to two sliding windows `[10:00,10:10)` and `[10:05,10:15)`. It is lost on the source side before the handler. Reconciliation should report how many missing **logical events** and how many missing **window memberships**?

**Exercise 9 — Backpressure.** Source emits 12,000 events/s while the sink completes only 8,000 events/s. After 60 seconds without throttling, roughly how large is the backlog? Why is switching to at-most-once and dropping on queue full not a way to increase sink capacity?

**Exercise 10 — Right Scope.** A topic has partition p0 pre-committed at nextOffset 100 and p1 at nextOffset 250. Can a single number `250` mean "all processed up to here" for the whole topic? List the metadata needed to separate progress evidence from result evidence.

**Exercise 11 — Two Metrics.** The same temperature telemetry is used to (a) display the latest reading, and (b) count exact threshold breaches. If dropping some samples is permitted, must both use the same guarantee? Explain.

**Exercise 12 — Upgrading Guarantees.** A system ACKs webhooks right after putting payloads into RAM, and workers update revenue via `total=total+amount`. Propose a plan to reduce data loss and duplication across crashes, covering durable storage, source replay, idempotency, and reconciliation.

**Exercise 13 — Crash After Sink Write.** A consumer pre-committed, the sink wrote successfully, and the response was lost. Why can you not infer "sink failed" from a timeout alone? When unsure whether an effect applied, what is the safe solution for financial data?

**Exercise 14 — Independent Reconciliation.** A source manifest lists 1,000 valid events, the handler saw 990, and `handled=accepted+duplicate+rejected` balances perfectly. Can you claim the pipeline processed everything? What extra checks are needed before definitively reporting 10 missing events?

**Exercise 15 — State Revision Loss.** An order's changelog has rev1 PAID 100, rev2 PAID 150, rev3 CANCELLED. If rev3 is lost under at-most-once, how is the remaining state wrong? Why might full snapshots/reconciliation be needed even when duplicate count is 0?

**Self-check hints:**

1. At-most-once permits **0 or 1**; "exactly once" also requires **no loss**.
2. Pre-commit risks lost effects; post-sink commit risks redelivery if crashing before ACK, requiring idempotency.
3. **30 records** (offsets 120..149) unprocessed; per-record commit still leaves a post-ACK loss window.
4. **11 handled, 8 accepted, 1 duplicate, 2 rejected, 7 included, 1 excluded, total 670 VND**; the final checkpoint holds no evidence that the handler ran offset 5.
5. Two **distinct source records** can each be delivered once; business dedup stops E2 from being added twice.
6. (a) EXCLUDED, (b) REJECTED, (c) DUPLICATE, (d) MISSING_BEFORE_HANDLER; (d) may lack handler-level audits.
7. May add **150 instead of 75 VND**; no source redelivery does not stop side-effect retries.
8. **1 logical event, 2 memberships** missing.
9. **240,000-event backlog**; dropping shifts loss levels rather than raising sink throughput.
10. Need **per-partition** offsets/checkpoints, source snapshots, and sink/state outcome evidence.
11. Latest display can be best-effort; exact threshold counts require more complete data.
12. Durable inbox/log before ACK, replayable source, proper checkpoints, dedup/idempotent sink, and full reconciliation.
13. Timeouts do not prove commit failure; query state/idempotency keys or transactions rather than blindly adding.
14. Not enough; require **matching source scope/cutoff, zero remaining in-flight work, and manifest/offset/ID comparison**.
15. May retain **PAID 150** despite CANCELLED; reconcile latest state from a durable source.

## 16. Checklist Before Choosing At-Most-Once

| Check | Expected Answer Before Deployment |
| --- | --- |
| **Guarantee unit** | Source record, handler invocation, or side effect explicitly specified |
| **ACK/commit boundary** | Pre/post-processing order and success confirmation documented |
| **Acceptable loss level** | Loss budget/SLO defined or zero-loss requirement confirmed |
| **Critical records** | Best-effort never applied to mandatory ledgers/audits lacking recovery paths |
| **Authoritative reference** | Independent manifest/log/snapshot exists to detect missing data |
| **Event identity** | Separates source offset, delivery attempt, and business event key |
| **Source duplicates** | Dedup/version policy independent of transport |
| **Failure testing** | Crash tested before/after ACK, sink write, rebalance, and retry |
| **Queues and resources** | Bounded records/bytes, backpressure, transparent drop policy |
| **Windows/late data** | Event-time state, watermarks, correction/backfill if needed |
| **Partitions/offsets** | Progress vector, partition ownership, and rescaling rules |
| **Output semantics** | Versioned snapshots/upserts/deltas; downstream retries do not double-add |
| **Result reporting** | Separates `NO_REPROCESSING`, `COMPLETENESS`, and `BUSINESS_RECONCILIATION` |

### Takeaways

- **At-most-once means "no more than once" at a defined boundary**, so a message may be delivered **0 times**. It is not a promise that **every event appears in the final result**.
- **Commit/ACK before processing** avoids redelivery yet opens a **data-loss window on crash**, especially when pre-committing whole batches. Commit/ACK after durable sink writes enables retries and requires idempotency.
- **At-most-once delivery differs from at-most-once business effect**: producers may emit two source records for one transaction, applications may retry sinks, and revisions/corrections require separate state and identity handling.
- Across **batch, streaming, distributed execution, joins, and time windows**, a single missing record can skew multiple groups/windows even when equations over **handler inputs** still balance. Proving completeness requires reconciling against **the exact source snapshot, offset vector, and ruleVersion**.
- **Choose guarantees by the consequence of losing records**: at-most-once can fit best-effort telemetry, whereas financial or mandatory audit data usually requires replay, durable state/sinks, idempotency, and stronger reconciliation.
