# Isolating Repeatedly Failing Records from the Main Processing Flow

> **Chapter:** Errors and Recovery  
> **Module:** DATA_PROCESSING  
> **Objective:** Identify repeatedly failing records (*poison record/poison message*), distinguish permanent data errors from transient infrastructure failures, design bounded retries and auditable isolation routes (*quarantine/dead-letter*), and continue processing valid data without dropping source inputs, duplicating outputs, or misreporting progress. Apply Java Collections and Stream API to simulate streams, then extend to batch, streaming, and distributed systems.

A pipeline receives payment events in order. The first record is valid; the second has an amount field containing the string **abc**. The worker fails parsing, the consumer does not acknowledge the offset, and the broker redelivers **that exact message**. If the code immediately retries without classifying the cause, the partition can stall indefinitely on that single message: valid payments behind it are blocked, retry counts spike, and the sink gets overloaded.

The fix is not "skip all errors". We must **move unprocessable records per policy out of the main processing path durably, with a reason and capability to repair/replay**, while keeping source progress and business results safe.

**Core focus:** Isolating a repeatedly failing record to unblock the main flow **is considered successful only when that record remains traceable, has an accountable follow-up owner, and source progress never advances past unguaranteed effects**.

## 1. What Does "Repeatedly Failing Record" Mean?

Distinguish at least three phenomena:

- **Poison record:** The record's own content/schema is rejected by the current processor; retrying the same payload, code, and configuration keeps failing. Examples: `amount=abc`, non-ISO timestamps, missing required keys.
- **Repeated transient failure:** The record is valid, yet a dependency is down, rate-limiting, or timing out. Retrying can help **if** bounded by deadlines, backoff, and idempotency.
- **Replay/duplicate:** The same logical event is redelivered due to at-least-once semantics or genuine source replay. It may be completely valid, not poison; handle via dedup/inbox at the business boundary.

A failing record can appear repeatedly for two distinct reasons:

1. **One source position is redelivered:** Topic P0 offset 102 keeps arriving from the broker because the consumer cannot commit a processing decision.
2. **Multiple source positions carry the same logical event or error pattern:** Duplicates sharing an eventId, or multiple file rows sharing an incompatible schema.

Both require investigation, yet **never conflate offset with eventId**: offset identifies source position; eventId identifies the logical event per contract. Two different offsets may be a replay, whereas one single offset may be redelivered across multiple attempts.

### Example of a Stalled Partition

~~~text
Partition payments/0:
  offset 100 -> E01, amount=100.00 -> SUCCESS
  offset 101 -> E02, amount=abc    -> PARSE_ERROR
  offset 102 -> E03, amount=40.00  -> waiting
  offset 103 -> E04, amount=25.00  -> waiting

Without quarantine:
  poll 101 -> parse error -> no commit -> poll 101 -> ...
~~~

If the system durably quarantines E02, records that offset 101 was decided, and moves on to offset 102, the partition avoids permanent deadlock. However, permission to **move on** does not mean E02 was repaired or accepted as a valid payment.

## 2. Classify Errors Before Choosing an Action

| Error/Situation | Example | Retry Immediately? | Typically Appropriate Action |
| --- | --- | --- | --- |
| Permanent format error | `amount=abc` | No | Quarantine with reason and raw reference |
| Missing required field | Empty `eventId` | No with same payload | Quarantine, notify upstream or schema evolution |
| Enum/unit outside contract | Unsupported currency | No if contract violation | Route to unsupported/invalid branch per policy |
| Expected business filter | `status=PENDING` excluded from PAID metric | No | FILTER/ROUTE; do not tag as system error |
| HTTP 429 / rate limit | Sink throttles requests | Yes, per Retry-After | Backoff + jitter + retry budget |
| HTTP 503 / brief outage | DB or API temporarily down | Possibly | Bounded retry, circuit breaker, defer |
| Client timeout after DB COMMIT | ACK lost | Only if safe | Query operation key or idempotent retry |
| Two records same eventId, differing payloads | E01=100 and E01=90 | Do not pick arbitrarily | Conflict side output or version-resolution policy |
| Identical replay | E01 delivered twice | Not a data error | Already-applied/REPLAY; never double effects |
| Missing dimension expected to arrive | SKU missing in catalog | Depends on SLA | Pending/deferred enrichment; never invent category |
| Code bug failing all records | Mass NullPointerException | Do not quarantine entire source as poison | Halt/deploy fix, retain source for replay |
| State store corrupt/unrestorable | Bad checkpoint | Not a single-record error | Halt operator and restore state |
| Worker cancelled | Shutdown/rebalance | Do not retry on old worker | Propagate cancellation, transfer ownership safely |

**Never catch every Exception and classify it as INVALID_INPUT.** Swallowing database outages, missing permissions, or logic bugs routes thousands of valid records to the DLQ instead of raising an infrastructure incident.

Conversely, never retry an unparseable string like `abc` thousands of times only to keep discovering it is still `abc`.

### Two Labels That Must Stay Separate

- **Error class:** PERMANENT_DATA, TRANSIENT_DEPENDENCY, CONTRACT_CONFLICT, UNKNOWN_OUTCOME, SYSTEM_FATAL, CANCELLED.
- **Processing decision:** COMMITTED, FILTERED, QUARANTINED, RETRY_DEFERRED, FAILED_RUN, REPLAY.

One error class can map to different decisions depending on policy. For instance, an invalid data record may stop **the entire batch** if reporting mandates 100% of payments, rather than quarantining row-by-row and continuing.

## 3. Why Infinite Retries Reduce Reliability

~~~mermaid
flowchart TD
    A["A bad record at partition head"] --> B["Worker parses / calls sink"]
    B --> C["Exception"]
    C --> D{"Classify & cap retries?"}
    D -- "No" --> E["Retry same record immediately"]
    E --> B
    E --> F["Lag, logs, CPU, I/O spike"]
    F --> G["Valid records behind it stall"]
    D -- "Yes" --> H{"Data error or transient?"}
    H -- "Permanent data" --> I["Durable quarantine"]
    H -- "Transient dependency" --> J["Budgeted backoff / defer"]
    I --> K["Confirm decision & safe progress"]
    J --> L["Retry when eligible"]
~~~

A poison message can cause:

- **Head-of-line blocking:** Valid events behind it in the same partition stall.
- **Retry amplification:** One logical record generates thousands of attempts.
- **Resource exhaustion:** Parse CPU, network, threads, and logs waste resources.
- **Duplicate effects:** If failure occurs after sink commit, blind retries double-apply.
- **Checkpoint starvation:** One unresolved source position blocks the frontier.
- **Noise:** Logs flood with the same stack trace, masking root causes or new incidents.
- **Wrongly "resolved" data:** A broad catch that acks without persisting decisions loses data repairability.

**No fixed retry count fits every failure.** Deterministic parser errors under the same schema can quarantine immediately. Transient network errors warrant a few backed-off attempts. Widespread outages need circuit breakers/admission control rather than raising `maxAttempts`.

## 4. Three-Tier Model: Main Flow, Deferred Flow, and Isolation Flow

A clean design separates:

1. **Main processing path:** Normalize, validate, filter, dedup, transform, aggregate, and sink valid records.
2. **Retry/deferred path:** Valid records blocked by recoverable failures; durably retained with deadlines, attempts, and `nextEligibleAt`.
3. **Quarantine/dead-letter path:** Records needing investigation/repair or past policy limits; carrying source identity, reason, payload reference, and controlled replayability.

~~~mermaid
flowchart TD
    S["Source event"] --> V["Decode + validate + classify"]
    V -->|"Valid"| M["Main transform / dedup / sink"]
    V -->|"Permanent data error"| Q["Quarantine / DLQ"]
    M -->|"Commit success"| A["Safe source progress"]
    M -->|"Transient failure"| R["Retry policy: budget / backoff"]
    R -->|"Can keep trying"| M
    R -->|"Defer threshold reached"| D["Durable deferred task"]
    Q --> X["Durable decision / audit"]
    D --> Y["Durable retry ownership"]
    X --> A
    Y --> A
    Q --> O["Investigate + repair + controlled replay"]
~~~

**Not every isolated error is a final dead-letter.** Missing catalog records may wait in a pending queue for the dimension. Schema violations go to quarantine. Tasks exceeding interactive deadlines defer to batch reconciliation. Branch names must reflect real semantics.

### When May a Record Leave the Main Path?

Only with one of these proofs:

- The business effect committed idempotently.
- A valid FILTERED/REPLAY decision was recorded per contract.
- The bad record was durably handed off to quarantine.
- The deferred work was durably handed off to a retry queue with an owner, SLA, and recovery path.
- The entire job/partition was kept FAILED to retry from a safe boundary without acking past data.

If the quarantine sink is down, dropping the record from memory and committing the offset is not a safe handoff.

## 5. Source Key, Business Key, and Failure Fingerprint

A record requires several distinct keys:

| Key | Example | Used For |
| --- | --- | --- |
| Source identity | `(topic,partition,offset)` | Reconciling ACKs/cursors and redeliveries |
| Logical event identity | `(tenantId,eventId)` | Preventing duplicate business writes |
| Processing contract version | `(schemaVersion,ruleVersion)` | Knowing which parser/rules rejected it |
| Quarantine decision key | `(sourceIdentity,ruleVersion,decisionType)` | Avoiding duplicate quarantine rows per decision |
| Retry task key | `(sourceIdentity,stage,operationVersion)` | Preserving identity across retry attempts |
| Attempt ID | `(taskKey,attemptNo)` | Tracing execution attempts, never as output key |
| Failure fingerprint | `(reasonCode,stage,exceptionClass,parserVersion)` | Grouping similar failures for analysis |

**Never use failure fingerprints to deduplicate payments.** Two distinct transactions both containing `amount=abc` share an error fingerprint yet require **two** quarantine decisions by source identity.

Conversely, one source position redelivered repeatedly must not spawn thousands of independent DLQ records while content and policy stay unchanged. Key quarantine storage by a stable decision key.

### Same eventId with Differing Payloads

If E01 already has canonical `amount=100.00`, another message with E01 and `amount=90.00` is a **conflict**, not an identical replay. Store details for investigation or apply version resolution per update contract.

Picking "first wins" or "last wins" by worker completion order yields nondeterministic results across nodes.

### Keep Raw Payloads Out of Metric Labels

Event data may be sensitive. `ReasonCode` should come from a bounded set like `NON_NUMERIC_AMOUNT`, `MISSING_ID`, `CONFLICT_EVENT_ID`. Store payloads via protected references with ACLs, encryption, and retention—never dump full payloads into logs/metrics.

## 6. Stage-Specific Decision Policies

A record can fail at parsing, validation, join, sink, or checkpoint. One retry policy cannot fit all stages.

| Stage | Specific Failure | Suggested Decision | Precondition to Advance |
| --- | --- | --- | --- |
| Decode | Invalid JSON, missing field | QUARANTINE_DATA | Durably store raw reference/reason |
| Normalize | Malformed amount | QUARANTINE_DATA | Record schemaVersion/parserVersion |
| Filter | Valid PENDING outside PAID report | FILTERED | Durable route decision per policy |
| Dedup | Same ID/payload | REPLAY | Emit no extra effect |
| Dedup | Same ID, differing payload | CONFLICT | Do not pick an amount arbitrarily |
| Join | Dimension not arrived yet as expected | RETRY_DEFERRED/PENDING | Pending state/TTL and deadline |
| Join | Dimension matches multiple rows | DATA_QUALITY_FAILURE | Halt or quarantine per contract |
| Aggregate | Overflow, unit mismatch | DATA_QUALITY_FAILURE | Never publish corrupted totals |
| Sink | 429/503/connection error | RETRYABLE | Idempotent key, deadline, backoff |
| Sink | Timeout where commit may have happened | UNKNOWN_OUTCOME | Query outcome or idempotent retry |
| Checkpoint | Unable to persist state/progress | OPERATOR_FAILURE | Never ack past durable boundary |
| Quarantine sink | Unable to persist error record | DELIVERY_FAILURE | Never "skip" input without handoff |
| Publish | Required shard incomplete | INCOMPLETE_RESULT | Hold staging; do not publish final |

**Protocols must clarify which branches are mandatory.** For instance, auditing INVALID decisions may be required before advancing source progress, whereas a failing optional side metric need not stall the whole partition.

### How Many Retries in Total?

A pragmatic policy might combine:

- Clear data errors: at most **one classification pass**, then quarantine if no external dependency is involved.
- Transient failures: at most **3 attempts** within an operation, using exponential backoff with jitter.
- If unfinished: transition to `RETRY_DEFERRED` with `nextEligibleAt` and durable ownership; never classify as INVALID.
- Enforce a **global retry budget** and concurrency cap so failing dependencies are not pushed into retry storms.
- Enforce deadlines, max age, and circuit breakers; past thresholds, escalate for manual review or batch reconciliation per policy.

Numbers are **teaching examples**, not universal defaults.

## 7. Fixture: Main Flow Advances Despite Corrupted Records

The example source is a single partition starting at offset **0**. Each record has a distinct source position, while eventId E01 appears twice due to logical replay. Output collects `PAID` payments in `USD`.

| Offset | eventId | status | amount | currency | Outcome |
| ---: | --- | --- | ---: | --- | --- |
| 0 | E01 | PAID | 100.00 | USD | COMMITTED |
| 1 | E02 | PAID | abc | USD | QUARANTINED:NON_NUMERIC_AMOUNT |
| 2 | E03 | PAID | 40.00 | USD | COMMITTED after two transient sink errors |
| 3 | E04 | PENDING | 80.00 | USD | FILTER_STATUS |
| 4 | E01 | PAID | 100.00 | USD | REPLAY, not re-added |
| 5 | E05 | PAID | -5.00 | USD | QUARANTINED:NON_POSITIVE_AMOUNT |
| 6 | E06 | PAID | 25.00 | USD | COMMITTED |
| 7 | E07 | PAID | 20.00 | USD | RETRY_DEFERRED because sink stayed down |
| 8 | E08 | PAID | 30.00 | EUR | FILTER_CURRENCY |
| 9 | E09 | PAID | 10.00 | USD | COMMITTED |

To illustrate the two types of "repetition", we also simulate **redelivering the exact source position offset 1** after E02 was quarantined. That redelivery must return **ALREADY_DECIDED** and **must not add a second quarantine record**. It does not count as a new source record at offset 10.

### Post-Pass Reconciliation

| Branch | Source Records |
| --- | ---: |
| New COMMITTED | 4 |
| REPLAY of same business eventId at another offset | 1 |
| QUARANTINED due to data errors | 2 |
| FILTER_STATUS | 1 |
| FILTER_CURRENCY | 1 |
| RETRY_DEFERRED | 1 |
| **Total source positions** | **10** |

\[
10=4+1+2+1+1+1.
\]

The sink committed four unique PAID payments:

\[
100+40+25+10=175.00\ \mathrm{USD}.
\]

E07=20.00 has not succeeded yet; the total unique PAID **if E07 succeeds later** will be 195.00 USD. Never publish 175.00 as a complete final report while E07 remains pending.

### Contiguous Commit Frontier

If decisions at offsets 0–6 are durably persisted and offset 7 remains DEFERRED **without durable handoff**, the next safe contiguous offset is **7**, even though offsets 8 and 9 finished.

~~~text
offset 0 .. 6: terminal decisions safely committed
offset 7     : deferred, no durable handoff
offset 8 .. 9: terminal decisions, but frontier cannot jump
safeNextOffset = 7
~~~

A consumer may process later records in RAM or write idempotent outcomes, yet it cannot take **max processed offset = 9** and commit `nextOffset=10`. Doing so risks dropping E07 on restart.

If E07 is handed off to a **durable** retry queue via a proper protocol, ownership has transferred safely and the frontier can advance once 8–9 also commit durably. Even then, E07 remains an obligation in the retry subsystem, not SUCCESS.

## 8. Designing Isolation Routes with Explicit Decisions

A processor should not "handle errors" merely by logging and moving on. Represent each source position's outcome as a **typed decision**:

~~~text
COMMITTED        : new business effect confirmed
REPLAY           : same eventId/payload already applied, not re-added
FILTER_STATUS    : valid data outside the PAID branch
FILTER_CURRENCY  : valid data outside the USD branch
QUARANTINED      : corrupted data with durable isolation decision
RETRY_DEFERRED   : dependency temporarily down, event still owed
FAILED_RUN       : could not reach a safe boundary; hold for recovery
~~~

**RETRY_DEFERRED is not a terminal decision** without durable storage. A job/consumer can mark it *safely handed off* only when the retry subsystem actually owns the event and can resume after a crash.

### Decision Procedure

1. Check whether **source identity** already has a committed decision in the inbox/decision store.
2. Decode and validate schema; map permanent errors to quarantine decisions per policy.
3. Classify status/currency; valid out-of-scope records still receive routes/reasons.
4. Check payment logical `eventId`: identical payload is REPLAY, differing payload is CONFLICT.
5. Write business fact/sink with an idempotency key.
6. On dependency errors, apply bounded retries, deadlines, budgets, and backoff.
7. When immediate retries exhaust, **defer durably** or leave source progress uncommitted.
8. Advance frontier/ACK only once every prior boundary is safely resolved.

Not every system needs one single table holding all states, yet **every decision must answer**: "where did this source position go, under which rule, and who owns follow-up?".

### Moving from a Poison Loop to Forward Progress

~~~mermaid
sequenceDiagram
    participant S as Source partition
    participant W as Worker
    participant Q as Quarantine store
    participant D as Decision/progress store
    S->>W: Offset 101, E02 amount=abc
    W->>W: Parse -> PERMANENT_DATA
    W->>Q: PutIfAbsent stable quarantine key
    Q-->>W: Durable confirm
    W->>D: Record terminal QUARANTINED decision
    D-->>W: Durable confirm
    W->>S: Ack/advance safe position per protocol
    S->>W: Offset 102, E03 valid
    W->>W: Continue main processing
~~~

This diagram is a **conceptual model**. Writes to Q and D **are not automatically atomic** across separate systems. If a crash happens between them, rely on **at-least-once delivery, idempotent PutIfAbsent, retries, and reconciliation**. When Q and D share one DB transaction, decision, quarantine metadata, and progress can commit atomically. If the source broker is separate from the DB, never claim end-to-end exactly-once simply because the DB transaction committed.

## 9. Java 17: Isolating Poison Records, Detecting Redeliveries, and Holding the Frontier

The example below simulates Section 7's decisions using **Java Collections and Stream API**. It is an **in-memory demonstration** to clarify logic—not a production broker, DLQ, or checkpoint integration.

Key details to observe:

- A **SourceKey** identifies source partition/offset; redelivering the same source position creates no second quarantine record.
- An **eventId** identifies logical payments; E01 appears at offsets 0 and 4, yet only one fact commits.
- Invalid E02/E05 records are quarantined without reaching the business sink.
- E03 simulates two transient sink errors before succeeding.
- E07 fails all three sink attempts, is marked RETRY_DEFERRED, and receives **no final source decision**.
- E08/E09 still compute in the simulation, yet the safe frontier **stops at offset 7**.
- Results are verified using `groupingBy`, reducing, and state reconciliation.
- Small millisecond full jitter and sleeps are illustrated; **random timing never affects business results**, while production needs overall budgets/timeouts, schedulers, and durable retry queues.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.*;
import java.util.concurrent.ThreadLocalRandom;
import java.util.stream.Collectors;

public class QuarantinePoisonRecordsDemo {
    enum Outcome {
        COMMITTED,
        REPLAY,
        QUARANTINED,
        FILTER_STATUS,
        FILTER_CURRENCY,
        RETRY_DEFERRED,
        ALREADY_DECIDED
    }

    record SourceKey(String stream, int partition, long offset) {}

    record Raw(
        SourceKey source,
        String eventId,
        String statusText,
        String amountText,
        String currencyText
    ) {}

    record Normalized(
        String eventId,
        String status,
        String currency,
        BigDecimal amount
    ) {}

    record Payment(String eventId, BigDecimal amount) {}

    record Decision(Outcome outcome, String reason) {}

    record SavedDecision(Raw original, Decision decision) {}

    record QuarantineRecord(
        SourceKey source,
        String eventId,
        String reasonCode
    ) {}

    static final class DataError extends IllegalArgumentException {
        private final String reasonCode;

        DataError(String reasonCode) {
            super(reasonCode);
            this.reasonCode = reasonCode;
        }

        String reasonCode() {
            return reasonCode;
        }
    }

    static String required(String value, String reason) {
        if (value == null || value.isBlank()) {
            throw new DataError(reason);
        }
        return value.trim();
    }

    static Normalized normalize(Raw raw) {
        Objects.requireNonNull(raw, "raw");
        Objects.requireNonNull(raw.source(), "source");

        String id = required(raw.eventId(), "MISSING_EVENT_ID");
        String status = required(
            raw.statusText(), "MISSING_STATUS"
        ).toUpperCase(Locale.ROOT);

        String currency = required(
            raw.currencyText(), "MISSING_CURRENCY"
        ).toUpperCase(Locale.ROOT);

        if (!Set.of("PAID", "PENDING").contains(status)) {
            throw new DataError("UNSUPPORTED_STATUS");
        }
        if (!Set.of("USD", "EUR").contains(currency)) {
            throw new DataError("UNSUPPORTED_CURRENCY");
        }

        BigDecimal amount;
        try {
            amount = new BigDecimal(required(
                raw.amountText(), "MISSING_AMOUNT"
            )).setScale(2, RoundingMode.UNNECESSARY);
        } catch (NumberFormatException ex) {
            throw new DataError("NON_NUMERIC_AMOUNT");
        } catch (ArithmeticException ex) {
            throw new DataError("INVALID_AMOUNT_SCALE");
        }

        if (amount.signum() <= 0) {
            throw new DataError("NON_POSITIVE_AMOUNT");
        }

        return new Normalized(id, status, currency, amount);
    }

    static final class TemporarySinkFailure extends Exception {
        TemporarySinkFailure(String message) {
            super(message);
        }
    }

    static final class DemoSink {
        private final Map<String, Payment> committed =
            new TreeMap<>();

        private final Map<String, Integer> attemptCounts =
            new HashMap<>();

        private int totalCalls;

        boolean upsert(Payment payment)
                throws TemporarySinkFailure {
            totalCalls++;
            int current = attemptCounts.merge(
                payment.eventId(), 1, Integer::sum
            );

            // Sink for E03 recovers after two failures.
            if (payment.eventId().equals("E03")
                    && current <= 2) {
                throw new TemporarySinkFailure(
                    "503: temporary unavailable"
                );
            }

            // E07 continues failing across the fixture.
            if (payment.eventId().equals("E07")) {
                throw new TemporarySinkFailure(
                    "429: rate limited"
                );
            }

            Payment existing = committed.putIfAbsent(
                payment.eventId(), payment
            );

            if (existing != null
                    && !existing.equals(payment)) {
                throw new IllegalStateException(
                    "CONFLICT_EVENT_ID: " + payment.eventId()
                );
            }

            // true = new insert; false = identical replay.
            return existing == null;
        }

        Map<String, Payment> snapshot() {
            return Map.copyOf(committed);
        }

        int totalCalls() {
            return totalCalls;
        }
    }

    static final class Processor {
        private final DemoSink sink = new DemoSink();

        // In production: use a durable decision/inbox store.
        private final Map<SourceKey, SavedDecision> finalized =
            new HashMap<>();

        // In production: use a durable quarantine/DLQ store.
        private final Map<SourceKey, QuarantineRecord> quarantine =
            new LinkedHashMap<>();

        // In production: durable retry queue.
        private final Map<SourceKey, Raw> deferred =
            new LinkedHashMap<>();

        private int retryCalls;

        Decision finalizeSource(Raw raw, Decision decision) {
            finalized.put(
                raw.source(), new SavedDecision(raw, decision)
            );
            deferred.remove(raw.source());
            return decision;
        }

        Decision handle(Raw raw)
                throws InterruptedException {
            Objects.requireNonNull(raw, "raw");

            SavedDecision previous = finalized.get(raw.source());
            if (previous != null) {
                if (!previous.original().equals(raw)) {
                    throw new IllegalStateException(
                        "SOURCE_POSITION_CONFLICT: " + raw.source()
                    );
                }
                return new Decision(
                    Outcome.ALREADY_DECIDED, "SOURCE_REDELIVERY"
                );
            }

            Normalized value;
            try {
                value = normalize(raw);
            } catch (DataError badData) {
                QuarantineRecord record = new QuarantineRecord(
                    raw.source(),
                    raw.eventId(),
                    badData.reasonCode()
                );
                quarantine.putIfAbsent(raw.source(), record);

                // In-memory simulation of decision + quarantine.
                return finalizeSource(
                    raw,
                    new Decision(
                        Outcome.QUARANTINED,
                        badData.reasonCode()
                    )
                );
            }

            if (value.status().equals("PENDING")) {
                return finalizeSource(
                    raw,
                    new Decision(
                        Outcome.FILTER_STATUS, "NOT_PAID"
                    )
                );
            }

            if (!value.currency().equals("USD")) {
                return finalizeSource(
                    raw,
                    new Decision(
                        Outcome.FILTER_CURRENCY, "NOT_USD"
                    )
                );
            }

            Payment payment = new Payment(
                value.eventId(), value.amount()
            );

            // Three total attempts max; never loop endlessly.
            for (int attempt = 1; attempt <= 3; attempt++) {
                if (Thread.currentThread().isInterrupted()) {
                    throw new InterruptedException(
                        "Processor cancelled"
                    );
                }

                if (attempt > 1) {
                    retryCalls++;
                }

                try {
                    boolean newEffect = sink.upsert(payment);
                    return finalizeSource(
                        raw,
                        new Decision(
                            newEffect
                                ? Outcome.COMMITTED
                                : Outcome.REPLAY,
                            newEffect
                                ? "NEW_PAYMENT"
                                : "ALREADY_APPLIED"
                        )
                    );
                } catch (TemporarySinkFailure failure) {
                    if (attempt == 3) {
                        deferred.put(raw.source(), raw);
                        // Source position not yet finalized.
                        return new Decision(
                            Outcome.RETRY_DEFERRED,
                            "TRANSIENT_SINK_EXHAUSTED"
                        );
                    }

                    // Tiny full jitter for illustration, not
                    // a production operational scheduler.
                    long capMs = 5L << (attempt - 1);
                    long pauseMs = ThreadLocalRandom
                        .current().nextLong(capMs + 1);
                    Thread.sleep(pauseMs);
                }
            }

            throw new AssertionError("Unreachable");
        }

        long contiguousSafeNextOffset() {
            long next = 0L;
            while (finalized.containsKey(
                    new SourceKey("payments", 0, next))) {
                next++;
            }
            return next;
        }

        Map<SourceKey, QuarantineRecord> quarantine() {
            return Map.copyOf(quarantine);
        }

        Map<SourceKey, Raw> deferred() {
            return Map.copyOf(deferred);
        }

        Map<String, Payment> committed() {
            return sink.snapshot();
        }

        int sinkCalls() {
            return sink.totalCalls();
        }

        int retryCalls() {
            return retryCalls;
        }
    }

    static Raw r(
            long offset, String id, String status,
            String amount, String currency) {
        return new Raw(
            new SourceKey("payments", 0, offset),
            id, status, amount, currency
        );
    }

    public static void main(String[] args)
            throws InterruptedException {
        List<Raw> source = List.of(
            r(0, "E01", "PAID",    "100.00", "USD"),
            r(1, "E02", "PAID",    "abc",    "USD"),
            r(2, "E03", "PAID",    "40.00",  "USD"),
            r(3, "E04", "PENDING", "80.00",  "USD"),
            r(4, "E01", "PAID",    "100.00", "USD"),
            r(5, "E05", "PAID",    "-5.00",  "USD"),
            r(6, "E06", "PAID",    "25.00",  "USD"),
            r(7, "E07", "PAID",    "20.00",  "USD"),
            r(8, "E08", "PAID",    "30.00",  "EUR"),
            r(9, "E09", "PAID",    "10.00",  "USD")
        );

        Processor processor = new Processor();

        List<Decision> decisions = new ArrayList<>();
        for (Raw raw : source) {
            decisions.add(processor.handle(raw));
        }

        // Same offset 1 redelivered from broker:
        // Produces no second quarantine entry.
        Decision again = processor.handle(source.get(1));

        Map<Outcome, Long> counts = decisions.stream()
            .collect(Collectors.groupingBy(
                Decision::outcome,
                () -> new EnumMap<Outcome, Long>(
                    Outcome.class
                ),
                Collectors.counting()
            ));

        BigDecimal committedTotal =
            processor.committed().values().stream()
                .map(Payment::amount)
                .reduce(
                    new BigDecimal("0.00"),
                    BigDecimal::add
                );

        if (decisions.size() != 10
                || counts.get(Outcome.COMMITTED) != 4
                || counts.get(Outcome.REPLAY) != 1
                || counts.get(Outcome.QUARANTINED) != 2
                || counts.get(Outcome.FILTER_STATUS) != 1
                || counts.get(Outcome.FILTER_CURRENCY) != 1
                || counts.get(Outcome.RETRY_DEFERRED) != 1
                || again.outcome() != Outcome.ALREADY_DECIDED
                || processor.quarantine().size() != 2
                || processor.deferred().size() != 1
                || processor.sinkCalls() != 10
                || processor.retryCalls() != 4
                || processor.contiguousSafeNextOffset() != 7
                || committedTotal.compareTo(
                    new BigDecimal("175.00")
                ) != 0) {
            throw new AssertionError(
                "Isolation or accounting failed"
            );
        }

        System.out.println("sourceRecords=" + source.size());
        System.out.println("outcomes=" + counts);
        System.out.println(
            "sameOffsetRedelivery=" + again.outcome()
        );
        System.out.println(
            "quarantineEntries=" + processor.quarantine().size()
        );
        System.out.println(
            "deferredEntries=" + processor.deferred().size()
        );
        System.out.println(
            "sinkCalls=" + processor.sinkCalls()
            + ", retries=" + processor.retryCalls()
        );
        System.out.println(
            "committedTotal=" + committedTotal
        );
        System.out.println(
            "safeNextOffset="
            + processor.contiguousSafeNextOffset()
        );
    }
}
~~~

Expected key output (label order in EnumMap follows enum declaration):

~~~text
sourceRecords=10
outcomes={COMMITTED=4, REPLAY=1, QUARANTINED=2, FILTER_STATUS=1, FILTER_CURRENCY=1, RETRY_DEFERRED=1}
sameOffsetRedelivery=ALREADY_DECIDED
quarantineEntries=2
deferredEntries=1
sinkCalls=10, retries=4
committedTotal=175.00
safeNextOffset=7
~~~

### Why Doesn't This Lesson End with "All 10 Records Processed"?

- The program **issued interim decisions for 10 source positions**, yet **E07 was not written to the sink**.
- E02/E05 quarantines live **in RAM**, not surviving process crashes.
- Source frontier 7 is an illustrative computation over the finalized decisions Map; it is **not a real broker ACK**.
- When the source redelivers offset 1 within the same process, the existing `SavedDecision` prevents creating a third quarantine record. Production requires a durable inbox/decision store to preserve that across restarts.
- There are **10 sink calls** total: **6 primary calls** from valid source messages needing sink writes plus **4 retries**: 2 for E03, 2 for E07.
- Unique committed payments are E01, E03, E06, E09 totaling 175.00. E07=20.00 remains pending and must not be added as succeeded.
- E01 replay at offset 4 is caught via `eventId`, distinct from **source redelivery** of offset 1 caught via `SourceKey`.

### What Java Stream API Provides and Does Not Provide

The example uses Stream API to count branches and reduce totals **over finite collections**. It **is not** a streaming engine:

- No broker consumer groups, offset commits, or checkpoints.
- No transactional DLQ, durable retry queue, or external sink.
- No backpressure, watermarks, or keyed state restores.
- No fencing when an old worker loses ownership.
- No multi-process exactly-once effect guarantees.

The example illustrates **classification contracts and invariants**, not real persistence/commit mechanisms. Never copy `finalizeSource` with two in-memory Map mutations as a substitute for DB transactions in production.

## 10. From Demo to a Durable Isolation Protocol

Production needs an **atomic boundary** defining when "this record is quarantined and source progress may advance".

### Case: One Database Manages Decisions and Quarantine

If business output, quarantine, inbox, and cursors reside in **one transactional relational database**, structure one logical transaction:

~~~text
BEGIN TRANSACTION
  upsert source_decision by (source,partition,offset,ruleVersion)
  if invalid:
      insert quarantine record by stable decision key
  if accepted:
      insert canonical event by logical event key
      update aggregate/outbox if truly new
  update safe contiguous cursor only for resolved ranges
COMMIT
~~~

Use unique constraints, conflict handling, and proper isolation. With concurrent commits on the same logical key, never check-then-insert non-atomically; rely on database constraints/transactions and detect conflicts.

### Case: Source Broker and DLQ Are Separate Systems

No shared transaction exists by default. A practical protocol:

1. Receive source message with fixed source position.
2. Construct a quarantine message with a **stable key** and full provenance.
3. Publish to DLQ with durable producer/broker confirmation.
4. Only after confirmation and guards against ambiguous ACKs, commit source progress.
5. If a crash happens after DLQ publish yet before source ACK, the original is redelivered; producer/consumer or DLQ sink must be idempotent by source decision key.
6. If DLQ publish fails, **do not ack the source** as safely quarantined.

**Broker producer idempotence does not necessarily deduplicate two publishes sharing a logical operation identity across separate producer sessions.** Verify the platform's real guarantee or use inbox/outbox tables or transactional integration.

### Handoff to a Durable Retry Queue

If a valid event cannot write to the business sink due to a dependency outage, move it to a retry queue instead of blocking the partition:

~~~text
BEGIN durable handoff
  create deferred task keyed by original source identity
  store immutable payload reference + nextEligibleAt + attempts
  transfer ownership to retry subsystem
  mark original source position resolved-by-handoff
COMMIT/HANDOFF CONFIRMATION
~~~

**Resolved-by-handoff is not a COMMITTED business effect.** Final reports must still account for unresolved deferred tasks; never publish "100% complete" merely because every source offset received a handoff decision.

## 11. Designing Investigable and Repairable Quarantine/DLQ Records

An isolation record needs **far more than exception.message**. It must answer:

- Which record failed, from which source, and at which position?
- Which `schemaVersion`, `ruleVersion`, and processor build processed it?
- What were the stage, `reasonCode`, and `errorClass`?
- Is the original payload or immutable reference still readable for replay?
- How many attempts ran, and when did the latest attempt occur?
- Who is authorized to repair/replay, and what closes it as RESOLVED?

### Sample Metadata Schema

~~~yaml
quarantineKey: payments-p0-o1-validate-v3
source:
  stream: payments
  partition: 0
  offset: 1
logicalEventId: E02
schemaVersion: payment-v3
ruleVersion: paid-usd-v2
processorBuild: example-build-17
stage: NORMALIZE
reasonCode: NON_NUMERIC_AMOUNT
errorClass: PERMANENT_DATA
deliveryAttemptCount: 1
payloadReference: secure-immutable-object-reference
payloadHash: sha256-of-canonical-raw-bytes
status: QUARANTINED
replayStatus: NOT_REQUESTED
~~~

This sample is **an illustrative structure**, not real incident data. Timestamps, build IDs, and versions must come from runtime environments rather than fabricated values masquerading as audit evidence.

### Full Payload or Reference?

| Storage Option | Advantages | Risks |
| --- | --- | --- |
| Inline payload in DLQ | Easy standalone replay | Large broker storage, sensitive data exposure |
| Immutable object reference | Handles huge payloads, separate ACLs | Expiring links / deleted objects |
| Redacted payload + hash | Safer monitoring | Insufficient to replay |
| Encrypted payload + checksum | Accurate replay and audit | Key management, retention, and authorization |

If payloads stay in broker retention for only a few days while operators investigate a week later, **source offset alone cannot recover data**. Enforce matching retention or another immutable snapshot.

Never place raw payloads, tokens, customer identifiers, or sensitive data into metric labels. Quarantines may contain untrusted inputs, so validate sizes, enforce ACLs, encrypt, audit access, and restrict replay actions.

### Distinct Retention Lifecycles

Separate TTLs for:

- Quarantine payload and metadata, supporting investigation/replay.
- Inbox/source-decision keys, preventing duplicate quarantine rows on redelivery.
- Dedup state for `eventId`, preventing duplicate effects when replaying repaired records.
- Retry/deferred tasks, requiring deadline and escalation policies.
- Audit history per business compliance requirements.

Never apply a single blanket TTL without considering replay horizons, data retention regulations, and historical correction capabilities.

## 12. Repair, Validation, and Controlled Replay Workflow

A quarantine helps only with a clear recovery path; yet replays must never turn one payment into two.

~~~mermaid
flowchart TD
    Q["Quarantined record"] --> I["Inspect reason/source/rule"]
    I --> D{"Bad data or buggy processor?"}
    D -- "Processor/config bug" --> F["Fix code/config with version"]
    D -- "Invalid payload" --> G["Repair from authoritative source"]
    F --> V["Validate with new rule"]
    G --> V
    V --> R["Create controlled replay task"]
    R --> S["Idempotent processing/staging"]
    S --> C{"Business effect present?"}
    C -- "Same effect" --> A["Mark already applied"]
    C -- "New valid effect" --> B["Commit effect/correction"]
    C -- "Conflict" --> X["Hold for manual review"]
    A --> Z["Close quarantine with audit"]
    B --> Z
    X --> I
~~~

### Processing Steps

1. Select the quarantine set explicitly by source identity, `reasonCode`, `schemaVersion`, and data range.
2. Keep original records immutable; create repaired records or correction events with provenance.
3. Verify evidence from authoritative sources and obtain approvals if needed.
4. Re-run validation/normalization under the pinned target `ruleVersion`.
5. Distinguish **replaying the same event** from **content-changing updates/corrections**.
6. Create a replay task with stable ID, actor, deadline, and immutable source reference.
7. Write business effects idempotently, detecting conflicts by `eventId`/version.
8. Reconcile accepted, rejected, replayed, sums, and coverage.
9. Transition quarantine to RESOLVED only with proof of committed output or an authorized terminal disposition.

### Example: Repairing Amount from an Authoritative Source

E02 has `amount=abc`. Suppose investigation confirms from the authoritative source that the real amount is **40.00 USD**; we create a repair:

~~~text
Original:
  sourcePosition=payments/0/1
  eventId=E02
  amountText=abc
  decision=QUARANTINED

Repair:
  repairId=REP-001
  originalSourcePosition=payments/0/1
  correctedAmount=40.00 USD
  evidenceReference=verified-source-reference
  targetRuleVersion=paid-usd-v3
  action=REPROCESS_WITH_PROVENANCE
~~~

Once E02 commits once, the fixture's 175.00 USD total rises to **215.00 USD**. If E07=20.00 USD also commits afterward, valid unique PAID payments reach **235.00 USD**.

**Never guess `amount=abc` means 40.00** without evidence. That figure merely illustrates a repair backed by verified new evidence. Without verification, leave the record quarantined or escalate.

### Error-Free Parsing Does Not Prove Correct Output

Updated code might parse the payload cleanly yet apply the wrong currency or dimension version. After every replay, check identities, amounts, statuses, join cardinalities, per-key totals, source cutoffs, and side effects—not merely absence of exceptions.

### Replay Topics and New Offsets

Sending a repaired record to a replay topic assigns it a **new source position**. Keep linking `originalSourceKey` and business `eventId` to preserve lineage. Never treat the new offset as an independent never-seen payment.

## 13. Batch: Isolate Bad Rows While Preserving Job Completeness

In batch, one poison record can trigger repeated whole-file retries. A 1,000-row file with 997 valid rows and 3 unparseable amounts follows two different contracts:

| Contract | Handling | Final State |
| --- | --- | --- |
| **Strict all-or-nothing** | Write staging, detect 3 errors, do not publish final | FAILED/REQUIRES_FIX |
| **Tolerant with quarantine** | Write 997 valid rows, durably quarantine 3 rows, publish coverage | PARTIAL or SUCCESS_WITH_QUARANTINE per contract |

**Never blindly call 997/1000 "100% complete".** Financial reports requiring all mandatory entries may fail the whole batch; operational dashboards may permit clearly labeled partial figures.

### Chunk Boundaries

When splitting a file into chunks `[0,100)`, `[100,200)`, ...:

- Mark a chunk COMMITTED only when every source row in it has a durable terminal decision or safe handoff.
- Under strict contracts, staging may run yet publishing blocks while unfixed invalids remain.
- Under tolerant contracts, publish alongside raw/valid/quarantined counts, coverage ratio, and scope.
- Never retry an entire file over one deterministically bad poison row.
- When retrying a chunk, preserve stable chunk identity to avoid re-appending committed data.
- If an invalid row has ordering/entity dependencies with later rows, verify integrity before letting the main path proceed.

### Failing Chunk Mid-File

| Chunk | Source range | State |
| --- | --- | --- |
| C0 | `[0,100)` | COMMITTED |
| C1 | `[100,200)` | QUARANTINE_WRITE_FAILED |
| C2 | `[200,300)` | COMMITTED |
| C3 | `[300,400)` | STAGED |

C1 lacks a durable decision, so the contiguous frontier stays at **100**, not 300. Metadata can retain committed C2 for reuse, yet never use `maxCommittedEnd` as a safe cursor skipping C1.

### Java Collections and Stream API for Error Statistics

After producing a **Decision** per row:

~~~java
Map<Outcome, Long> counts = decisions.stream()
    .collect(Collectors.groupingBy(
        Decision::outcome,
        () -> new EnumMap<Outcome, Long>(Outcome.class),
        Collectors.counting()
    ));
~~~

Never write a map function catching Exceptions and returning `null`, followed by `filter(Objects::nonNull)`, and call the remainder complete input. Emit side-output reasons and source locations for invalids. With `parallelStream`, never mutate an unsynchronized shared `ArrayList` or `HashMap` inside callbacks; use collectors or concurrency-safe sinks.

## 14. Streaming: Poison Records and Partition Committed Offsets

In partitioned log sources, offsets only have meaning **within each partition**. Never infer partition 1's progress from partition 0's offset.

~~~text
Partition 0:
  100 COMMITTED
  101 QUARANTINED (durable)
  102 COMMITTED
  103 RETRY_DEFERRED (no durable handoff yet)
  104 FILTERED (durable)

Safe nextOffset = 103, not 105
~~~

A consumer may process offsets concurrently, yet it must track **committed ranges/decisions** so it never jumps past pending offset 103. When maintaining per-partition ordering, pause just that partition while other partitions continue.

### Quarantined Records Can Affect Subsequent Events

In a `CREATE → UPDATE → CANCEL` workflow on one entity, quarantining CREATE while immediately applying UPDATE creates a business-invalid orphan state.

Distinguish:

- **Independent events:** Can hand off poison and keep processing.
- **Predecessor-dependent keyed state:** Buffer/hold same-entity events until prerequisites resolve.
- **Strictly ordered workflows:** Halt the affected scope or run designed corrections/compensations.
- **Optional side branches:** Independent branches may proceed while keeping decisions/progress consistent.

**Quarantining one event does not prove all subsequent events are eligible to mutate state.**

### Consumer Rebalances and Redeliveries

When worker A loses partition ownership, worker B may receive an already-quarantined yet un-ACKed offset. B must detect **ALREADY_DECIDED** via the durable inbox/`sourceKey`, avoiding extra DLQ writes or re-applying business effects.

Old worker A may still emit late side outputs after revocation. Enforce fencing/leases/epochs or idempotent sink constraints to block conflicting decisions.

### Micro-Batch Checkpoints

A micro-batch has 1,000 records, 3 invalid. Finishing map/filter is not enough to commit the checkpoint. Ensure main outputs, quarantine side outputs, keyed state, and source positions follow the real engine and sink protocols.

If the main sink participates in framework transactions while the DLQ sits elsewhere, **checkpoint PASS alone does not prove all DLQ records persisted durably**. Use separate handoff/retry protocols.

### Failing Quarantine Sinks

When the quarantine sink is down, pause the source instead of unconditionally acking. Once it recovers, retry **writing the quarantine decision** rather than re-parsing the same poison record thousands of times.

## 15. Late Events, JOINs, and Schema Errors Are Distinct Axes

An event routed to a side output is not necessarily poison:

- **Late event:** Valid yet `eventTime` trails watermark; may need correction/backfill.
- **Malformed timestamp:** Unparseable `eventTime`; schema data error.
- **Missing JOIN match:** Reference hasn't arrived or taken effect yet; may stay pending.
- **Conflicting update:** Source version/payload mismatch needing resolution.
- **Replay:** Same logical event redelivered; never double-counted.

### Finalized Windows

A valid PAID payment with `eventTime=09:04` arrives after `[09:00,09:05)` finalized per policy. Route it to **late side output or correction**—never label it `NON_NUMERIC_AMOUNT` just for being late.

If `amount=abc`, that remains a parse error regardless of window finality. Emit accurate `reasonCode`s so operations can fix the right root cause.

### Waiting for Dimensions Differs from Retrying a Poison Record

A valid fact with `productId=SKU-7` may fail to JOIN if the catalog updates slowly. Hold pending keyed state with deadlines/TTLs and deferred enrichment instead of inventing a fake category to let it pass.

Conversely, if a fact JOINs **two dimension rows** with overlapping valid-time intervals, money doubles. That is a reference cardinality violation, unfixable by retrying the JOIN forever.

### Unequal TTLs

Window state may purge after finalization, yet payment identity must stay protected across the entire replay horizon. A replay 24 hours later must never become a new transaction merely because window state expired after a few minutes. Maintain durable fact stores/inbox keys or proper reconciliation.

## 16. Distributed Systems: Stopping Multiple Workers from Duplicating Quarantine Decisions

In multi-node clusters, the same source position can process concurrently during rebalances, timeouts, or speculative execution. Two workers classifying identically into an append-only DLQ create two quarantine rows.

A stable decision key:

~~~text
decisionKey = (
  sourceNamespace,
  topicOrFile,
  partitionOrChunk,
  sourcePosition,
  ruleVersion,
  decisionType
)
~~~

Idempotent quarantine writes ensure multiple attempts produce **one logical decision** within the same policy scope. When parser/`ruleVersion` changes or the record is repaired, create a recovery revision with lineage rather than overwriting historical investigation records.

### Leases and Fencing

~~~mermaid
sequenceDiagram
    participant C as Coordinator
    participant A as Worker A epoch12
    participant B as Worker B epoch13
    participant Q as Quarantine store
    A->>C: Timeout / lease lost
    C->>B: Assign partition epoch13
    B->>Q: Put decision for offset101
    Q-->>B: Durable confirmation
    A->>Q: Late write with epoch12
    Q-->>A: Reject stale epoch or idempotent duplicate
    B->>C: Commit safe progress
~~~

Attaching an epoch to messages is insufficient unless **the receiver validates tokens**. Sinks/state stores must enforce unique/version checks or real fencing.

### Upgrading the Parser

A record INVALID under schema v1 can become valid under v2. Preserve history:

~~~text
sourceKey=payments/0/101
decision(v1)=QUARANTINED/NON_NUMERIC_AMOUNT
decision(v2)=COMMITTED_AFTER_VERIFIED_REPAIR
businessEffectKey=(tenant,eventId,operationVersion)
~~~

Quarantine decision history differs from business effect identity. Repairs must link back to originals, separating true replays from valid corrections/updates.

### Cluster-Wide Retry Budgets

If each worker retries 100 times per minute, scaling from 5 to 50 workers multiplies retry traffic tenfold against unchanged DB capacity. Enforce global/per-dependency retry budgets, bounded concurrency, backpressure, and circuit breakers.

**Quarantine shields the main path from poison; capping transient retries shields dependencies from retry storms.** Both must still keep event identities, source progress, and side effects consistent.

## 17. Metrics and Alerts to Prove Poison Is Truly Isolated

Counting raw exceptions is insufficient. A system can "log lots of errors" without revealing how many **distinct source records** block progress or were safely handed off.

| Metric | Meaning | Notes |
| --- | --- | --- |
| `source_records_seen_total` | Source positions received | Redeliveries can push attempts > unique positions |
| `source_redeliveries_total` | Same source identity redelivered | Distinct from replaying same eventId at new offset |
| `business_replay_total` | Logical eventId already applied | Not a poison record |
| `validation_invalid_total{reason}` | Data errors by reason | Keep label cardinality bounded |
| `quarantine_decisions_total{reason}` | Successfully persisted quarantine decisions | Never count same sourceKey twice |
| `quarantine_delivery_attempts_total` | Write attempts to DLQ/quarantine | Can exceed unique decisions |
| `quarantine_write_failures_total` | Quarantine persistence failures | Risk of stalling source advance |
| `quarantine_pending_count` | Records awaiting repair | Must have age/owner |
| `quarantine_oldest_age_seconds` | Oldest unresolved record | Detects neglected backlogs |
| `quarantine_replayed_total` | Replay jobs executed | Not automatically succeeded |
| `quarantine_resolved_total` | Records closed after verification | Requires business effect evidence |
| `retry_attempts_total` | Extra attempts for transient failures | Do not mix with poison redeliveries |
| `retry_deferred_count` | Valid work awaiting retry | Never label invalid |
| `retry_budget_exhausted_total` | Exhausted immediate retry capacity | Needs backlog/recovery policy |
| `source_safe_next_offset` | Durable progress frontier | Never use fetched max |
| `source_partition_lag` | Main-path lag | Poison may block just one partition |
| `dlq_storage_bytes` | Payload/metadata volume | Needs quotas and retention |
| `checkpoint_failures_total` | Failed checkpoints | Indicates missing state/progress |
| `sink_idempotent_replays_total` | Duplicate writes caught | Never add revenue twice |
| `failure_classification_unknown_total` | Unclassified errors | Alert before auto-quarantining |

### Reading the Fixture Numbers Correctly

Across 10 source positions:

\[
N_{\mathrm{source}}=
4\ \mathrm{COMMITTED}
+1\ \mathrm{REPLAY}
+2\ \mathrm{QUARANTINED}
+1\ \mathrm{FILTER\_STATUS}
+1\ \mathrm{FILTER\_CURRENCY}
+1\ \mathrm{DEFERRED}
=10.
\]

- There are **2 unique quarantine decisions**: E02 at offset 1, E05 at offset 5.
- When offset 1 is redelivered, **one more source delivery attempt** occurs without increasing **unique quarantined records**.
- There is 1 business replay (E01 at offset 4), distinct from source redelivery at offset 1.
- There are **10 sink calls**: 6 primary calls from valid source records reaching the business sink plus 4 retry calls.
- There is **1 deferred record** (E07); without durable handoff, the source frontier stops at **nextOffset 7**.
- Committed payment value is **175.00 USD**, not the projected post-repair/retry total.

**Never call a poison record "business-processed successfully" just because DLQ delivery succeeded.** That is an operational handoff allowing isolation from the main path, not a valid payment fact.

### When to Alert?

Combine signals to diagnose incidents:

1. Same `sourceKey` redelivered excessively, rising partition consumer lag.
2. Sudden spike in unique quarantines after deploying new schemas/rules.
3. Quarantine write failures stalling safe frontier progress.
4. Multiple source positions sharing the same reason/fingerprint, indicating producer schema drift.
5. Retry amplification rising while sink goodput drops; infrastructure failures may be disguised as poison.
6. Quarantined records aging unassigned or replay tasks failing repeatedly.
7. Source offsets ACKed with no durable decision/side output found: **data-trace loss incident**.
8. Repeated consumer rebalances, stale workers attempting writes, and rising conflict decisions.

Never use `eventId` or raw payloads as free-form metric labels due to high cardinality and data leakage risks. Put source-identity details inside access-controlled audit logs.

## 18. Test Matrix: No Lost Data, No Stalled Streams, No Duplicated Effects

Testing only "throws exception" is insufficient. Prove **decisions, resource lifecycles, source progress, and sink effects** all hold across repeated failures and recovery.

| Test case | Input/Situation | Expected Outcome |
| --- | --- | --- |
| First valid row | E01=100.00 | One new payment |
| Poison `amount=abc` | E02 at offset 1 | Quarantine NON_NUMERIC_AMOUNT |
| Negative amount row | E05=-5.00 | Quarantine NON_POSITIVE_AMOUNT |
| Valid PENDING | E04 | FILTER_STATUS, no DLQ |
| EUR outside USD branch | E08 | FILTER_CURRENCY, not marked invalid |
| Logical payment replay | E01 at offsets 0 and 4 | One business effect, offset 4 REPLAY |
| Redelivery of same source position | Offset 1 after quarantine | ALREADY_DECIDED; no extra DLQ entry |
| Same source position, differing payload | Offset 1 with changed content | Raise SOURCE_POSITION_CONFLICT |
| Same eventId, differing amount | E01=100 then E01=90 | Not duplicate; report conflict/update policy |
| E03 sink fails twice | 503,503,success | 3 calls; 2 retries; one effect |
| E07 sink fails all 3 attempts | Continuous 429/503 | RETRY_DEFERRED, source not finalized |
| Zero retry budget | Sink transient failure | No infinite retries; hold pending |
| Retry-After exceeds deadline | Server requests wait | Handoff/defer, no unbounded sleep |
| Parser hits new bug | System exception on all records | Halt operator; do not mass-quarantine source |
| Quarantine store timeout | Invalid E02 while DLQ unacked | Do not commit source as quarantined |
| DLQ committed yet ACK lost | Same source redelivery | Idempotent decision key, one logical quarantine |
| Crash between DLQ and progress store | Two systems lacking shared transaction | Safe resume/handoff, no lost source |
| Source ACK before durable handoff | Crash inside gap | Test catches event-loss risk |
| Unpersisted deferred E07 | Offset 7 deferred, 8/9 done | Frontier stays at 7 |
| Durable handoff for E07 | Retry queue accepted ownership | Source may advance per protocol; business stays pending |
| Chunk mid-file fails | C1 pending, C2 committed | Frontier never passes C1 |
| Required entity event quarantined | CREATE then UPDATE | Do not blindly apply UPDATE without predecessor |
| Optional side metric fails | Main payment succeeds | Policy-driven; don't force cancelling all |
| Two workers same `sourceKey` | Concurrent decision writes | One logical decision, conflict managed |
| Stale worker after rebalance | Old epoch sends late write | Fencing/version check rejects |
| New schemaVersion | Previously invalid record now valid | Replay with provenance; keep old audit |
| Finalized window | Late valid payment | Late/correction side output, not poison |
| Join missing reference | Dimension not arrived yet | Pending/timeout policy, never invent dimension |
| Source snapshot mutated | Old file overwritten | Do not blindly resume by old row index |
| DLQ retention expired | Payload deleted | Alert lost replayability; enforce retention policy |
| Poison surge post-deploy | 90% messages invalid | Stop treating as per-record errors; check schema drift |
| Entire source offline | Dependency outage | Circuit breaker/backpressure, no mass DLQ |
| Backfill repaired E02 | Verified 40.00 USD evidence | Commit once, total 215.00 |
| Retry E07 after recovery | Commit +20.00 USD | Total 235.00 if E02 repaired |
| Crash after sink commit / before ACK | E01 redelivered | One business effect via idempotency |

### Invariant 1 — Branch-Level Source Conservation

For the fixture:

\[
10=4\ \mathrm{newCommitted}+1\ \mathrm{replay}
+2\ \mathrm{quarantined}+2\ \mathrm{filtered}
+1\ \mathrm{deferred}.
\]

A record may undergo multiple **delivery attempts**, yet receives exactly one **primary processing outcome** in this tally.

### Invariant 2 — Quarantine Decisions Have Stable Keys

For `sourceKey` K under the same `ruleVersion`:

\[
\mathrm{quarantinePut}(K);
\mathrm{quarantinePut}(K)
\Longrightarrow
\text{one logical decision}.
\]

This requires unique constraints/idempotent writes in quarantine storage; an unprotected `List.append` fails it.

### Invariant 3 — Safe Cursor Never Passes Unresolved Gaps

Across offsets 0..9 with offset 7 non-terminal:

\[
\mathrm{safeNextOffset}=7.
\]

With a durable handoff for offset 7 and all other decisions durable, the frontier may advance to 10 per source protocol. That reflects **transferred responsibility**, not that payment E07 succeeded.

### Invariant 4 — Payments Never Double from Retries

Four recorded payments:

\[
100+40+25+10=175\ \mathrm{USD}.
\]

Do not add offset 4 (E01 replay) as another 100. After repairing E02 with verified evidence and committing 40, the total becomes 215; once E07 succeeds and commits 20, the total reaches 235. Never merge future steps into one "final result" before they happen.

### Invariant 5 — Compare Baseline and Recovery on Matching Input Scope

An error-free run over all valid facts can differ from a run with quarantines/deferreds because **the accepted sets differ**. Compare over identical snapshots, `ruleVersion`, repair decisions, and cutoffs—or reconcile alongside quarantine/deferred side outputs.

## 19. Progressive Practice Exercises

### Exercise 1 — Separate Poison, Transient, and Replay

Given `amount=abc`, HTTP 503, redelivered same `eventId`, missing JOIN dimension, `status=PENDING`, and corrupted state store, assign error class, decision type, and retry policy.

**Success criteria:** Do not call every record excluded from payment aggregates poison; do not infinitely retry permanent errors.

### Exercise 2 — Run the Java 17 Fixture

Run `QuarantinePoisonRecordsDemo`. Swap E02 and E05 positions while keeping source positions consistent with the new dataset, then verify outcome counts and committed totals.

**Success criteria:** Quarantine counts/logic stay accurate, source identities stay stable, and invariants hold.

### Exercise 3 — Test Source Redelivery

Call `Processor.handle` again for the `Raw` at offset 1 after initial processing. Add another call for offset 1 with a different `amountText`.

**Success criteria:** Identical record returns `ALREADY_DECIDED` without extra quarantine entries; differing payload raises `SOURCE_POSITION_CONFLICT`.

### Exercise 4 — Design Durable Quarantine

Replace the in-memory Maps with decision and quarantine tables enforcing unique keys. Simulate crashes after quarantine insert before progress, and after progress before quarantine insert in a flawed design.

**Success criteria:** Identify the gap; design transactions or at-least-once + idempotent handoffs losing no records.

### Exercise 5 — Bounded Retries with Backoff/Jitter

Keep E03 failing twice then succeeding, and E07 failing continuously. Add per-dependency retry budgets and `Retry-After` minimums.

**Success criteria:** E07 remains deferred, never tagged INVALID; no infinite attempt loop.

### Exercise 6 — Split Batch into Chunks

Split 400 rows into four chunks; put an invalid row in C1 while the DLQ sink fails, and C2 commits.

**Success criteria:** Show frontier stops before C1, reuse C2 properly, and block publishing final reports missing mandatory shards/rows.

### Exercise 7 — Replay After Data Repair

Using new evidence, repair E02 from `amount=abc` to `40.00` and run a provenance-tracked replay task. Then let E07 write successfully.

**Success criteria:** Committed totals progress 175 → 215 → 235 USD, E01 replay is not re-added, and quarantine transitions to RESOLVED only after validation.

### Exercise 8 — Streaming Event-Time and Entity Ordering

A `CREATE` for order O01 is quarantined, followed by an `UPDATE` for O01. On another partition, a payment arrives late past the final window.

**Success criteria:** Know when to block the same business key; never confuse late events with malformed events.

### Exercise 9 — Two Workers Handling One Source Position

Worker A sends to DLQ then loses its lease; worker B takes the partition and writes the decision; A sends a late ACK. Design fencing and unique decision keys.

**Success criteria:** Only one logical quarantine decision exists, source offsets never jump wrongly, and stale workers cannot overwrite revisions.

### Exercise 10 — Monitoring and Runbook

Design a dashboard separating source redeliveries, business replays, unique quarantines, DLQ delivery attempts, safe offset, retry deferred backlog, and sink committed facts. Add an alert when one `reasonCode` spikes post-deploy.

**Success criteria:** Clear source/schema-drift incident actions, proper backpressure, and traceability for controlled repair/replay.

## 20. Checklist for Safely Isolating Repeatedly Failing Records

- [ ] Separate poison records, repeated transient failures, and replays/duplicates.
- [ ] Separate source position, logical `eventId`, and business entity/version.
- [ ] Record `errorClass`, `stage`, `reasonCode`, and rule/schema version.
- [ ] Never retry clearly malformed data infinitely.
- [ ] Never swallow infrastructure failures or code bugs and mass-label `INVALID_INPUT`.
- [ ] Define strict, tolerant, partial, and completeness levels before running.
- [ ] Emit explicit decisions: COMMITTED/REPLAY/FILTERED/QUARANTINED/DEFERRED.
- [ ] Use a stable source decision key for quarantine writes to prevent DLQ duplicates.
- [ ] Same `sourceKey` with differing payload must be treated as a source conflict.
- [ ] Same `eventId` with differing canonical payload must follow a conflict/version policy.
- [ ] Quarantine includes source identity, payload reference/hash, reason, and provenance.
- [ ] Protect sensitive payloads: ACLs, encryption, retention, and audits.
- [ ] Never put raw payloads/customer IDs into metric labels.
- [ ] Advance progress only after isolation/handoff decisions are durable per protocol.
- [ ] If the quarantine sink fails, never ack the source as processed successfully.
- [ ] Source progress never skips unresolved gaps in a partition/chunk.
- [ ] `RETRY_DEFERRED` records have an owner, deadline, and durable retry queue or held offset.
- [ ] Transient retries enforce max attempts, backoff + jitter, budgets, and circuit breakers.
- [ ] Cap concurrency and queues with backpressure instead of sleeping unbounded workers.
- [ ] Quarantining poison must not break ordering of dependent business events.
- [ ] Never confuse late events, missing JOINs, or status filters with schema errors.
- [ ] Separate retention for DLQ, `eventId` dedup, retry tasks, and window state.
- [ ] Rebalances/speculative execution enforce leases/fencing against stale writers.
- [ ] Business sink writes are idempotent across source redeliveries and ambiguous ACKs.
- [ ] Maintain a verification/repair/replay workflow for quarantined data with approval/provenance.
- [ ] Never fabricate repair data lacking source evidence.
- [ ] Close quarantine only after verified replay/correction outcomes.
- [ ] Reconcile raw source counts, outcomes, quarantines, deferreds, and committed facts.
- [ ] Test crashes before/after DLQ publish, source ACK, sink commit, and checkpoints.
- [ ] Monitor poison-loop lag, duplicate DLQ attempts, backlog age, and unknown failures.
- [ ] When errors surge across records post-deploy, investigate schema drift rather than auto-DLQing the whole source.
- [ ] Publish final only when completeness contracts and quality gates pass.

**Key takeaway:** Repeatedly failing bad records can stall an entire partition or trigger retry storms, yet **ignoring them unrecorded loses data**. A DATA_PROCESSING pipeline must **classify causes, bound transient retries, durably quarantine poison records, retain source identities and reasons, advance offsets only after safe handoffs, and provide an idempotent repair/replay path**. Applying these principles across Java Collections/Stream API, batch, streaming, and distributed systems keeps valid records flowing while ensuring **every source input has a traceable decision, every logical event has its exact permitted business effect, and every unfinished record retains a recovery path**.
