# Distinguishing Transient Failures from Failures Unfixable by Retrying

A Java pipeline reads payment events from a broker, normalizes data, looks up customer segments, filters `PAID` status, aggregates daily revenue, and writes to a database. Three events happen at the same time: the lookup service returns `503 Service Unavailable` for a few seconds; a record contains `amountVnd=-10` violating the contract; and a database write committed on the server yet the response was lost to a timeout.

If the program **retries every error identically**, the negative-amount record wastes resources indefinitely, while the already-committed write may **double-count revenue**. If the program **never retries any error**, a brief network blip drops valid transactions. Therefore, proper error handling is not wrapping a `catch (Exception e) { retry(); }` loop, but **classifying the cause, determining recoverability, deadlines, impact on side effects, and where pending state is stored**.

This lesson belongs to the **Errors and Recovery** chapter of the **DATA_PROCESSING** module. The goal is to apply Java Collections and Stream API to design pipelines for **normalization, filtering, transformation, joining, grouping, and aggregation**, while preserving correctness in **batch, streaming, and distributed systems**, even with state, time windows, backpressure, retries, checkpoints, and late data.

## 1. Separating Error Nature from the Decision to Retry

Two questions **must not be conflated**:

1. **Can the cause change over time without modifying the record itself?** For instance, network connectivity can recover, whereas a syntactically invalid timestamp string does not become valid after a few seconds.
2. **Is retrying safe and useful right now?** Even when the cause is transient, retrying a non-idempotent monetary write after a timeout risks duplicate effects; once the retry budget is exhausted, transition to a pending/investigation state—**never declare the data permanently invalid**.

Key concepts:

- **Transient failure** (*transient failure*): a condition likely to recover within the defined processing scope, such as network glitches, 503 maintenance windows, database lock timeouts, or 429 overload.
- **Non-retryable as-is failure** (*non-retryable as-is*): re-executing **the same payload, same schema, same rules, and same dependency state** yields no different useful outcome; e.g., negative amount when the contract requires non-negative, invalid timestamp strings, missing business keys, or conflicting revisions.
- **Operational/configuration failure** (*operational/configuration failure*): may require operators to fix secrets, ACLs, schemas, or deployments—not a data error. It can persist, yet **valid data must never be routed to REJECTED**.
- **Ambiguous outcome** (*ambiguous outcome*): the client timed out or lost the response and **does not know** whether the sink side effect committed. Inspect state, idempotency keys, or transactions before repeating a mutating write.
- **Retry budget exhausted**: allowed attempts or elapsed deadline have run out; this is an **orchestration state** (pending, escalated, dead-lettered per policy), **not proof that the root cause became a permanent business error**.

| Classification | Example | Typically Appropriate Decision | What Not to Do |
| --- | --- | --- | --- |
| **Transient dependency** | 503, connection reset before response | Bounded retry, backoff+jitter, keep input durable | Retry endlessly without bounds |
| **Throttling** | 429 with `Retry-After` | Slow down per guidance, cap concurrency | Spin up 100 more workers to retry faster |
| **Permanent data violation** | Negative amount, invalid timestamp, non-enum status | REJECTED/QUARANTINE with reason and sourceRef | Retry same data indefinitely |
| **Unresolved reference** | Customer missing in an **incomplete** snapshot | PENDING/retry when dimension may arrive late | Declare customer permanently nonexistent |
| **Stable reference mismatch** | Customer truly absent in a finalized snapshot | REJECTED or business exception route | Blindly retry lookup against unchanged snapshot |
| **Configuration failure** | Bad token, permissions, schema version | PAUSE/BLOCKED and alert ops; fix config then resume | Mark all records as INVALID_DATA |
| **Ambiguous side effect** | DB committed while client timed out | Probe idempotency/transaction, retry with stable key | Repeat unprotected `UPDATE total=total+amount` |
| **Deterministic code bug** | `NullPointerException` failing every record in code | Halt lane/deploy hotfix, retain data for replay | Retry forever without fixing code |

**Never decide solely from an exception class or HTTP status code.** `404` may mean a genuinely nonexistent resource, or an unsynchronized dimension under eventual consistency. `401` typically requires token/credential refresh or repair before retrying, while `403` typically requires fixing permissions. A `500` may be transient or deterministically triggered by the same payload. Classification must consider **API contract, business context, attempt history, and operational signals**.

## 2. Bad Records Are Not Bad Services

In DATA_PROCESSING, separate at least three verification layers:

```mermaid
flowchart TD
    A["Source record + sourceRef"] --> B{"Validate schema / normalize"}
    B -->|"Violates data contract"| R["REJECTED: durable audit/quarantine"]
    B -->|"Valid"| C{"Dependency / join available?"}
    C -->|"503, 429, timeout"| P["PENDING: budgeted retry"]
    C -->|"Missing in finalized snapshot"| R
    C -->|"Reference data present"| D["Create decision / contribution"]
    D --> E{"Sink committed?"}
    E -->|"Durable success"| F["APPLIED: finalize progress"]
    E -->|"Timeout, unknown outcome"| U["Query idempotency/commit status"]
    U -->|"Committed / not yet committed"| E
    P -->|"Recovered"| C
    P -->|"Budget exhausted"| H["Durable pending / DLQ / alert"]
```

### 2.1. Data Errors That Cannot Self-Heal via Repetition

Example contract for a payment event:

```text
tenantId: nonblank
eventId: nonblank
status: PAID | CANCELLED
amountVnd: non-negative integer string >= 0
eventTime: ISO-8601 with timezone offset
customerId: nonblank, must match finalized dimension
```

The following records **do not turn valid** when re-run under the same logic:

| Input | Why Invalid? | Handling |
| --- | --- | --- |
| `amountVnd="-10"` | Violates non-negative money rule | REJECTED with `INVALID_AMOUNT` |
| `status="COMPLETEDD"` | Value outside enum | REJECTED with `INVALID_STATUS` |
| `eventTime="2026-13-99"` | Unparseable offset timestamp | REJECTED with `INVALID_EVENT_TIME` |
| `eventId=""` | Missing deduplication identity | REJECTED with `MISSING_EVENT_ID` |
| Same `(tenantId,eventId)` with different amount | Conflicting logical identity | CONFLICT/REJECTED per contract |
| `revision=2` followed by stale event with `revision=1` | Stale version, not network corruption | STALE per version policy; do not retry into becoming newer |

**REJECTED does not mean erasing every trace.** Write sourceRef, error code, rule/schema version, and processing state to durable audit/quarantine **before acknowledging source completion**. If the quarantine route itself fails, that is an **infrastructure error eligible for retry/halting**—never treat the record as successfully rejected.

### 2.2. Missing Reference Data: Know Whether the Snapshot Is Complete

A pipeline joins `payment.customerId` with `customer.segment`:

```text
Payment: (tenant=T1, customer=C99)

Case A:
  dimensionSnapshot=2026-11-29-v7 is finalized
  C99 does not exist and business contract mandates C99 exist
  -> business error unfixable by retrying the same snapshot

Case B:
  dimensionSnapshot is still loading; C99 is expected later
  -> PENDING per event-time deadline / reference watermark

Case C:
  dimension service returns 503
  -> unknown whether C99 exists
  -> infrastructure failure, NEVER tag UNKNOWN_CUSTOMER
```

A lookup failure due to an **unreachable service** provides zero evidence that the **business key is missing**. Tagging 503s as `UNKNOWN_CUSTOMER` drops valid transactions and hinders recovery if offsets were prematurely committed.

### 2.3. Write-Outcome Errors Differ from Input Errors

```text
Sink receives:
  upsert (tenant=T1,eventId=E5,amount=125)

Sink commits: SUCCESS
Response: LOST
Client sees: TIMEOUT
```

If the client repeats an unguarded `INSERT` or `UPDATE total=total+125`, money doubles. This is an **uncertain write outcome**, not a malformed payment record, and cannot be solved merely by asking "is timeout retryable?".

The usual fix is a **stable idempotency key per logical effect** paired with transactional/versioned upserts. On retry, the sink must recognize "effect E5 already received" and **not add it a second time**. When commits span multiple groups/windows, enforce atomic/changelog contracts to avoid half-applied corrections.

## 3. Decision Policy: Retry, Reject, Pending, Block, or Commit?

There need not be only two states `SUCCESS` and `FAILED`. Pipelines need **orchestration states** to preserve correctness across bad records and flaky infrastructure.

| Decision | Meaning | When Can Source Progress Advance? |
| --- | --- | --- |
| `APPLIED` | Logical effect durably persisted/guaranteed | When state/sink and source progress follow a safe protocol |
| `EXCLUDED` | Valid data excluded from a **specific metric** | After the decision is audited/recorded per contract |
| `DUPLICATE` | Logical event already applied, redelivered | After verifying prior state is durable |
| `REJECTED` | Record violated contract, quarantined with reason | **Only when** required quarantine/audit is durably written |
| `PENDING_RETRY` | Recoverable failure, not yet finished | Do not commit past without durable pending handoff |
| `BLOCKED_CONFIG` | Blocked by secret/schema/permission/systemic fault | Hold/replay, fix configuration and re-evaluate |
| `UNKNOWN_COMMIT` | Unclear if side effect committed | Check idempotency or transaction status first |
| `STALE_REVISION` | Change older than latest state | Per revision contract, with required audit |

**Subtle trap:** Moving an event to `PENDING_RETRY` and committing the source offset is **safe only if** the record itself, reason, attempts, deadline, and replayability have been **durably transferred** to an independent inbox/pending queue. Keeping `PENDING` only in an in-memory `ArrayList` while committing offsets loses records on crash.

### 3.1. Retryability Is Not a Permanent Property of a Payload

```text
Attempt 1: service returns HTTP 503 -> RETRYABLE
Attempt 2: service returns HTTP 503 -> RETRYABLE
Attempt 3: retry budget exhausted  -> PENDING/ESCALATED

Never relabel as INVALID_DATA
simply because 3 attempts failed.
```

Once the service recovers or an operator intervenes, the original event can be retried in **another run** with its own budget and trace. Conversely, `-10` should not burn all three attempts while schema and rules remain unchanged.

### 3.2. Retrying Must Be a Safe Operation

Before retrying, ask:

1. **Is recovery actually possible?** If identical input and deterministic state always fail, retrying is wasteful.
2. **Does the operation have side effects?** Pure dimension reads retry easily; monetary writes require idempotency.
3. **Did the prior attempt definitely fail?** Write timeouts are usually **ambiguous**.
4. **Is there a deadline or freshness SLO?** Retrying too long misses window deadlines, expires API tokens, or exceeds source retention.
5. **Can data survive a worker crash?** Requires durable retry storage and proper checkpoints.
6. **Does retrying one record block an entire partition?** Handle ordering, poison pills, and pending/DLQ routing per contract.

### 3.3. Stable Error Labels for Operations

Every failure record should include minimum metadata:

```text
sourceRef
tenantId / logicalEventId (if permitted in logs)
stage = VALIDATE | NORMALIZE | JOIN | AGGREGATE | SINK
errorCode = INVALID_AMOUNT | LOOKUP_UNAVAILABLE | ...
classification = DATA_PERMANENT | TRANSIENT | CONFIG | AMBIGUOUS
attemptNumber, maxAttempts, firstSeenAt, lastAttemptAt
nextRetryAt (if any), deadline
schemaVersion / ruleVersion / referenceSnapshot
sourcePartition/offset or file/chunk ID
idempotencyKey, lastKnownCommitStatus
decision = REJECTED | PENDING | APPLIED | ...
```

Log only identifiers allowed by security policy; never record access tokens, card numbers, sensitive PII, or full raw payloads without justification and authorization. Traces exist for **reconciliation and recovery**, not unbounded log bloat.

## 4. Retry Policy: Caps, Backoff, Jitter, and Retry-After

A retry policy needs a **resource budget**, not `while (true)`.

| Component | Role | Policy Example |
| --- | --- | --- |
| `maxAttempts` | Caps **total attempts**, including the initial one | 3 attempts, not 3 extra retries |
| `maxElapsedTime` | Caps total lifetime of a retry cycle | Stay within freshness/dependency SLO |
| `initialDelay` | Avoid immediate retry on network/quota failures | 100 ms based on measurements |
| `exponentialBackoff` | Increase delay to give dependencies time to recover | Base × 2^retryIndex, capped |
| `jitter` | Spread retry times to prevent synchronized bursts | Controlled randomization in range |
| `Retry-After` | Respect server throttling/maintenance hints when valid | 429/503 may supply delta seconds or HTTP-date |
| `retryBudget` system-wide | Prevent retries from starving new load and sinks | Max in-flight retries/bytes/requests per second |
| `deadline/TTL` | Stop once business deadline passes | Route to PENDING/DLQ/backfill per policy |

An illustrative sequence:

```text
attempt 1 -> 503
wait ~100 ms + jitter
attempt 2 -> 503
wait ~200 ms + jitter
attempt 3 -> SUCCESS

This is an illustrative schedule, not mandatory sleep on every workload.
```

**Avoid `Thread.sleep` inside CPU-bound workers whenever a dependency slows down** if it pins thousands of threads idle. In real streaming systems, prefer **bounded schedulers/backoff queues** or proper async connectors while controlling ordering and checkpoint boundaries.

### 4.1. Formulas and Guardrails

One form of exponential backoff:

```text
baseDelay(k) = min(maxDelay, initialDelay × 2^(k-1))
actualDelay(k) = jitter(baseDelay(k))
```

Applies to the **k-th retry** following a failed attempt. When implementing, guard against arithmetic overflow, standardize ms/s units, bound total elapsed time, and honor `Retry-After` per contract. Never let a malformed or huge `Retry-After` header hang a worker forever: validate and apply an upper bound.

### 4.2. Retry Storms and Circuit Breakers

Suppose 10,000 events/s call an unhealthy lookup service. If every event retries three times within a second, call volume spikes toward **30,000 calls/s**. A recovering service gets knocked down immediately again.

Mitigations:

- Cap **retry concurrency**, queued bytes, and request rate;
- Apply jitter so workers do not wake at the exact same millisecond;
- Trip a circuit breaker on widespread dependency failures, allowing **limited probes** later;
- Bulkhead: prevent one slow dependency from exhausting threads/connections of other sinks;
- Retry strictly on classified exceptions/codes, **never retry every Exception**;
- Monitor success-after-retry, attempt counts, and per-dependency backlogs;
- On `429`, obey quotas and `Retry-After` instead of scaling up concurrency.

Circuit breakers **do not replace** durable pending/inbox queues: an open circuit stops calling the broken dependency, while mandatory data must still be retained safely or explicitly rejected.

## 5. End-to-End Dataset: Separating Real Errors from Pending Failures

Suppose a source snapshot contains **16 deliveries** across two tenants. Input data must normalize `status`, `eventTime`, and `amountVnd`, join against a **finalized customer dimension snapshot**, and aggregate revenue by `(businessDay,tenantId,segment)`. In the example, all amounts are whole VND, source timestamps include offsets, and business days follow `Asia/Ho_Chi_Minh`.

| # | Event key | Amount VND | Simulated Event | Final Run Decision |
| ---: | --- | ---: | --- | --- |
| 1 | T1/E1 | 100 | Valid PAID | INCLUDED |
| 2 | T1/E2 | 200 | Lookup 503 **twice**, 3rd succeeds | INCLUDED after retry |
| 3 | T2/E3 | 50 | Valid PAID | INCLUDED |
| 4 | T1/E4 | 75 | Lookup 429 **once**, 2nd succeeds | INCLUDED after retry |
| 5 | T1/E5 | 125 | Sink **applied effect**, first response timed out | INCLUDED after idempotent retry |
| 6 | T2/E6 | 80 | Valid PAID | INCLUDED |
| 7 | T1/E7 | 120 | Valid PAID | INCLUDED |
| 8 | T1/E8 | -10 | Violates non-negative money rule | REJECTED immediately |
| 9 | T1/E9 | 30 | `status=BOGUS` outside enum | REJECTED immediately |
| 10 | T1/E10 | 65 | Customer C9 absent in **complete** snapshot | REJECTED, no retry |
| 11 | T2/E11 | 40 | Lookup returns 503 across all **3 attempts** | PENDING, **not INVALID_DATA** |
| 12 | T1/E12 | 500 | Valid CANCELLED | EXCLUDED from PAID metric |
| 13 | T1/E1 | 100 | Redelivered E1, identical post-normalization payload | DUPLICATE |
| 14 | T1/E1 | 999 | Same event key, conflicting amount | REJECTED/CONFLICT |
| 15 | T2/E15 | 60 | Valid PAID | INCLUDED |
| 16 | T1/E16 | 25 | PAID at 23:58 on **28/11** | INCLUDED |

In the snapshot:

```text
receivedDeliveries = 16
includedPaid = 9
excludedCancelled = 1
duplicate = 1
rejected = 4
pending = 1

16 = 9 + 1 + 1 + 4 + 1
```

**E11 is unresolved.** Hence the aggregated total at the end of this pass **is not a final complete report of all source data**. If E11 succeeds later with 40 VND, the total increases by 40 VND; if truly unrecoverable, handle per data contract rather than silently dropping it.

### 5.1. Successfully Applied Groups in This Run

| Business Day | Tenant | Segment | Count | Sum VND |
| --- | --- | --- | ---: | ---: |
| 2026-11-28 | T1 | VIP | 1 | 25 |
| 2026-11-29 | T1 | NEW | 2 | 325 |
| 2026-11-29 | T1 | VIP | 3 | 295 |
| 2026-11-29 | T2 | TRIAL | 3 | 190 |
| **Total Applied** | | | **9** | **835** |

If E11 succeeds in a later retry run, group `2026-11-29 / T2 / TRIAL` becomes **count=4, sum=230**, totaling **10 PAID, 875 VND**. The 40 VND gap between 835 and 875 is **40 VND pending**, never labeled `REJECTED` or `DUPLICATE`.

### 5.2. Retry Numbers

In the Java demo below:

```text
maxAttemptsPerRecord = 3

E2: 503, 503, SUCCESS          -> 3 attempts, 2 retries
E4: 429, SUCCESS               -> 2 attempts, 1 retry
E5: AMBIGUOUS_TIMEOUT, SUCCESS -> 2 attempts, 1 retry
E11: 503, 503, 503             -> 3 attempts, 2 retries, PENDING

serviceAttempts (including error-free records) = 18
retryTransitions = 6
retryableFailuresObserved = 7
sinkCalls = 10
uniqueSinkEffects = 9
```

**Service attempts do not equal source deliveries**: parse errors are rejected before calling dependencies, duplicates are caught before lookups, and one event can span multiple attempts. That is why **delivery count, logical event count, attempt count, and sink effect count** must be tracked separately.

## 6. Java 17: Retry Recoverable Failures, Reject Bad Data, Hold Pending

The code below is self-contained, using Java 17, `Map`, `List`, `record`, `BigDecimal`, and the Stream API for reconciliation. It connects to no real HTTP/DB: a simulated lookup produces 503/429 **by call count**, and a simulated sink holds an **idempotency map** to prevent double-counting after timeouts.

Workflow per delivery:

1. **Normalize and validate** before calling services: `INVALID_*` data errors reject immediately without retries.
2. **Compare logical event key against completed events:** identical payload is `DUPLICATE`, conflicting payload is `REJECTED/CONFLICT`.
3. **Lookup dimension** in the complete snapshot: 503/429 are transient; absent C9 is a true data mismatch.
4. For `PAID`, **write effect by idempotency key** `(tenant,eventId)`. Models E5: the sink writes first, then throws a timeout on attempt 1, returning success on retry without re-adding.
5. After 3 failed attempts while the dependency remains down, record **PENDING**. A real system must commit source progress only after pending state is durably persisted.

### 6.1. Complete Program

Save as `RetryClassificationDemo.java`:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;

public class RetryClassificationDemo {
    static final int MAX_ATTEMPTS = 3;
    static final ZoneId BUSINESS_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");

    record CustomerKey(String tenantId, String customerId) {}
    record EventKey(String tenantId, String eventId) {}
    record Raw(String sourceRef, String tenantId, String eventId,
               String customerId, String status, String amountVnd,
               String eventTime) {}

    record Event(EventKey key, String customerId, String status,
                 BigDecimal amountVnd, Instant eventTime) {}

    record GroupKey(LocalDate businessDay, String tenantId,
                    String segment) implements Comparable<GroupKey> {
        @Override public int compareTo(GroupKey other) {
            int d = businessDay.compareTo(other.businessDay);
            if (d != 0) return d;
            int t = tenantId.compareTo(other.tenantId);
            return t != 0 ? t : segment.compareTo(other.segment);
        }
    }

    record Effect(Event event, GroupKey group) {}
    record Audit(String sourceRef, String decision,
                 String reason, int attempts) {}

    record Stats(long count, BigDecimal sum) {
        static Stats zero() {
            return new Stats(0, BigDecimal.ZERO);
        }
        Stats plus(Stats other) {
            return new Stats(Math.addExact(count, other.count),
                             sum.add(other.sum));
        }
    }

    static final class DataProblem extends RuntimeException {
        DataProblem(String code) { super(code); }
    }
    static final class TransientFailure extends RuntimeException {
        TransientFailure(String code) { super(code); }
    }
    static final class OperationalBlocker extends RuntimeException {
        OperationalBlocker(String code) { super(code); }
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
        String customer = required(
            raw.customerId(), "MISSING_CUSTOMER");
        String status = required(raw.status(), "MISSING_STATUS")
            .toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new DataProblem("INVALID_STATUS");
        }

        // Data model: non-negative whole VND.
        String money = required(raw.amountVnd(), "MISSING_AMOUNT");
        if (!money.matches("[0-9]+")) {
            throw new DataProblem("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(money);
        Instant time;
        try {
            time = OffsetDateTime.parse(
                required(raw.eventTime(), "MISSING_EVENT_TIME")
            ).toInstant();
        } catch (DateTimeParseException ex) {
            throw new DataProblem("INVALID_EVENT_TIME");
        }
        return new Event(
            new EventKey(tenant, id), customer, status, amount, time);
    }

    // Completed reference snapshot per demo contract.
    static final class DemoLookup {
        final Map<CustomerKey, String> snapshot = Map.of(
            new CustomerKey("T1", "C1"), "VIP",
            new CustomerKey("T1", "C2"), "NEW",
            new CustomerKey("T2", "C1"), "TRIAL"
        );
        final Map<EventKey, Integer> calls = new HashMap<>();

        String segment(Event event) {
            int call = calls.merge(event.key(), 1, Integer::sum);
            String id = event.key().eventId();
            String tenant = event.key().tenantId();
            if (tenant.equals("T1") && id.equals("E2") && call <= 2) {
                throw new TransientFailure("LOOKUP_503");
            }
            if (tenant.equals("T1") && id.equals("E4") && call == 1) {
                throw new TransientFailure("LOOKUP_429");
            }
            if (tenant.equals("T2") && id.equals("E11")) {
                throw new TransientFailure("LOOKUP_503");
            }

            String segment = snapshot.get(new CustomerKey(
                tenant, event.customerId()));
            if (segment == null) {
                throw new DataProblem(
                    "UNKNOWN_CUSTOMER_COMPLETE_SNAPSHOT");
            }
            return segment;
        }
    }

    // Simulated sink: one logical effect is added only once.
    // In production, map + addition require real durable storage
    // transactions/constraints; in-memory Map does not survive crashes.
    static final class DemoSink {
        final Map<EventKey, Effect> applied = new HashMap<>();
        final Map<GroupKey, Stats> groups = new TreeMap<>();
        final Map<EventKey, Integer> calls = new HashMap<>();

        void applyIdempotently(Event event, GroupKey group) {
            int call = calls.merge(event.key(), 1, Integer::sum);
            Effect desired = new Effect(event, group);
            Effect previous = applied.putIfAbsent(
                event.key(), desired);
            if (previous == null) {
                groups.merge(group,
                    new Stats(1, event.amountVnd()), Stats::plus);
            } else if (!previous.equals(desired)) {
                throw new OperationalBlocker(
                    "SINK_IDEMPOTENCY_CONFLICT");
            }

            // E5: effect applied then response lost (timeout).
            if (event.key().equals(new EventKey("T1", "E5"))
                    && call == 1) {
                throw new TransientFailure(
                    "SINK_TIMEOUT_AFTER_COMMIT");
            }
        }

        long count() {
            return groups.values().stream()
                .mapToLong(Stats::count).sum();
        }
        BigDecimal sum() {
            return groups.values().stream()
                .map(Stats::sum)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        }
        int callCount() {
            return calls.values().stream().mapToInt(i -> i).sum();
        }
    }

    static final class Processor {
        final DemoLookup lookup = new DemoLookup();
        final DemoSink sink = new DemoSink();
        final Map<EventKey, Event> completed = new LinkedHashMap<>();
        final List<Audit> audit = new ArrayList<>();
        int serviceAttempts = 0;
        int retryTransitions = 0;
        int retryableFailures = 0;

        void consume(Raw raw) {
            Event event;
            try {
                event = normalize(raw);
            } catch (DataProblem problem) {
                audit.add(new Audit(
                    raw.sourceRef(), "REJECTED",
                    problem.getMessage(), 0));
                return; // Do not retry contract-violating input.
            }

            Event previous = completed.get(event.key());
            if (previous != null) {
                String decision = previous.equals(event)
                    ? "DUPLICATE" : "REJECTED";
                String reason = previous.equals(event)
                    ? "SAME_EVENT" : "CONFLICTING_EVENT_ID";
                audit.add(new Audit(
                    raw.sourceRef(), decision, reason, 0));
                return;
            }

            for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
                serviceAttempts++;
                try {
                    // One attempt may call both lookup and sink.
                    String segment = lookup.segment(event);
                    if (event.status().equals("CANCELLED")) {
                        completed.put(event.key(), event);
                        audit.add(new Audit(
                            raw.sourceRef(), "EXCLUDED",
                            "CANCELLED_NOT_PAID", attempt));
                        return;
                    }

                    GroupKey group = new GroupKey(
                        event.eventTime().atZone(BUSINESS_ZONE)
                            .toLocalDate(),
                        event.key().tenantId(), segment);
                    sink.applyIdempotently(event, group);
                    completed.put(event.key(), event);
                    audit.add(new Audit(
                        raw.sourceRef(), "INCLUDED",
                        "SINK_EFFECT_CONFIRMED", attempt));
                    return;
                } catch (TransientFailure failure) {
                    retryableFailures++;
                    if (attempt < MAX_ATTEMPTS) {
                        retryTransitions++;
                        // Demo: immediate retry for determinism.
                        // Production: backoff+jitter, Retry-After,
                        // bounded scheduler, and durable pending.
                        continue;
                    }
                    audit.add(new Audit(
                        raw.sourceRef(), "PENDING",
                        "RETRY_BUDGET_EXHAUSTED:"
                            + failure.getMessage(), attempt));
                    return;
                } catch (DataProblem problem) {
                    audit.add(new Audit(
                        raw.sourceRef(), "REJECTED",
                        problem.getMessage(), attempt));
                    return;
                } catch (OperationalBlocker blocker) {
                    audit.add(new Audit(
                        raw.sourceRef(), "BLOCKED",
                        blocker.getMessage(), attempt));
                    return;
                }
            }
        }

        long decisions(String label) {
            return audit.stream()
                .filter(a -> a.decision().equals(label))
                .count();
        }
    }

    static Raw raw(int sequence, String tenant, String eventId,
                   String customer, String status, String amount,
                   String eventTime) {
        return new Raw("source#" + sequence, tenant, eventId,
                       customer, status, amount, eventTime);
    }

    static List<Raw> sample() {
        return List.of(
            raw(1, "T1", "E1", "C1", "PAID", "100",
                "2026-11-29T10:01:00+07:00"),
            raw(2, "T1", "E2", "C2", "PAID", "200",
                "2026-11-29T10:02:00+07:00"),
            raw(3, "T2", "E3", "C1", "PAID", "50",
                "2026-11-29T10:03:00+07:00"),
            raw(4, "T1", "E4", "C1", "PAID", "75",
                "2026-11-29T10:04:00+07:00"),
            raw(5, "T1", "E5", "C2", "PAID", "125",
                "2026-11-29T10:05:00+07:00"),
            raw(6, "T2", "E6", "C1", "PAID", "80",
                "2026-11-29T10:06:00+07:00"),
            raw(7, "T1", "E7", "C1", "PAID", "120",
                "2026-11-29T10:07:00+07:00"),
            raw(8, "T1", "E8", "C1", "PAID", "-10",
                "2026-11-29T10:08:00+07:00"),
            raw(9, "T1", "E9", "C1", "BOGUS", "30",
                "2026-11-29T10:09:00+07:00"),
            raw(10, "T1", "E10", "C9", "PAID", "65",
                "2026-11-29T10:10:00+07:00"),
            raw(11, "T2", "E11", "C1", "PAID", "40",
                "2026-11-29T10:11:00+07:00"),
            raw(12, "T1", "E12", "C2", "CANCELLED", "500",
                "2026-11-29T10:12:00+07:00"),
            // Redelivered E1 same Instant (UTC), status has whitespace.
            raw(13, "T1", "E1", "C1", " paid ", "100",
                "2026-11-29T03:01:00Z"),
            // Same event key but conflicting amount payload.
            raw(14, "T1", "E1", "C1", "PAID", "999",
                "2026-11-29T10:01:00+07:00"),
            raw(15, "T2", "E15", "C1", "PAID", "60",
                "2026-11-29T10:15:00+07:00"),
            raw(16, "T1", "E16", "C1", "PAID", "25",
                "2026-11-28T23:58:00+07:00")
        );
    }

    static void checkGroup(DemoSink sink, String day, String tenant,
                           String segment, long count, String sum) {
        GroupKey key = new GroupKey(
            LocalDate.parse(day), tenant, segment);
        Stats found = sink.groups.get(key);
        if (found == null || found.count() != count
                || found.sum().compareTo(new BigDecimal(sum)) != 0) {
            throw new IllegalStateException("WRONG_GROUP:" + key);
        }
    }

    public static void main(String[] args) {
        List<Raw> source = sample();
        Processor processor = new Processor();
        source.forEach(processor::consume);
        DemoSink sink = processor.sink;

        long included = processor.decisions("INCLUDED");
        long excluded = processor.decisions("EXCLUDED");
        long duplicate = processor.decisions("DUPLICATE");
        long rejected = processor.decisions("REJECTED");
        long pending = processor.decisions("PENDING");
        long blocked = processor.decisions("BLOCKED");

        if (source.size() != 16
                || processor.audit.size() != source.size()
                || included + excluded + duplicate + rejected
                    + pending + blocked != source.size()
                || included != 9 || excluded != 1
                || duplicate != 1 || rejected != 4
                || pending != 1 || blocked != 0
                || processor.completed.size() != 10
                || processor.serviceAttempts != 18
                || processor.retryTransitions != 6
                || processor.retryableFailures != 7
                || sink.applied.size() != 9
                || sink.callCount() != 10
                || sink.groups.size() != 4
                || sink.count() != included
                || sink.sum().compareTo(
                    new BigDecimal("835")) != 0) {
            throw new IllegalStateException(
                "DEMO_RECONCILIATION_FAILED");
        }

        checkGroup(sink, "2026-11-28", "T1", "VIP", 1, "25");
        checkGroup(sink, "2026-11-29", "T1", "NEW", 2, "325");
        checkGroup(sink, "2026-11-29", "T1", "VIP", 3, "295");
        checkGroup(sink, "2026-11-29", "T2", "TRIAL", 3, "190");

        System.out.printf(
            "received=%d included=%d excluded=%d duplicate=%d"
            + " rejected=%d pending=%d blocked=%d%n",
            source.size(), included, excluded, duplicate,
            rejected, pending, blocked);
        System.out.printf(
            "serviceAttempts=%d retryTransitions=%d"
            + " retryableFailures=%d sinkCalls=%d uniqueEffects=%d%n",
            processor.serviceAttempts,
            processor.retryTransitions,
            processor.retryableFailures,
            sink.callCount(), sink.applied.size());
        sink.groups.forEach((key, value) ->
            System.out.printf(
                "%s | %s | %s | count=%d sum=%s VND%n",
                key.businessDay(), key.tenantId(), key.segment(),
                value.count(), value.sum().toPlainString()));
        System.out.printf("appliedCount=%d appliedSum=%s%n",
            sink.count(), sink.sum().toPlainString());
        System.out.println("RECONCILIATION=PASS");
        System.out.println("FINAL_COMPLETENESS=PENDING_E11");
    }
}
```

### 6.2. Compilation and Expected Output

Practice with Java 17:

```text
javac RetryClassificationDemo.java
java RetryClassificationDemo
```

```text
received=16 included=9 excluded=1 duplicate=1 rejected=4 pending=1 blocked=0
serviceAttempts=18 retryTransitions=6 retryableFailures=7 sinkCalls=10 uniqueEffects=9
2026-11-28 | T1 | VIP | count=1 sum=25 VND
2026-11-29 | T1 | NEW | count=2 sum=325 VND
2026-11-29 | T1 | VIP | count=3 sum=295 VND
2026-11-29 | T2 | TRIAL | count=3 sum=190 VND
appliedCount=9 appliedSum=835
RECONCILIATION=PASS
FINAL_COMPLETENESS=PENDING_E11
```

### 6.3. Reading the Results Properly

- `E2` is a **valid transaction**: lookup returned 503 twice then succeeded, applying **one 200 VND effect**.
- `E4` hit 429 on its first attempt: once permitted again, it succeeded with **75 VND**, creating no duplicate events.
- `E5` had the sink write **125 VND** and then throw a simulated timeout. The second call saw the **matching idempotency key and payload**, without incrementing sum again.
- `E8` and `E9` were rejected **before any dependency call**; repeating the same inputs still violates schema/rules.
- `E10` was rejected because the customer does not exist in the **finalized snapshot**. If the snapshot were incomplete, the decision would differ.
- `E11` tried 3 times and still got 503: the program chose **PENDING**, never turning a technical outage into `UNKNOWN_CUSTOMER`.
- `E12` is valid yet `CANCELLED`, hence **EXCLUDED**, absent from the 9 PAID transactions.
- `E13` is a normalized duplicate delivery; `E14` shares the logical ID with a different monetary amount, isolated under the **conflict policy**.
- `E16` belongs to **28/11** despite arriving after events from the 29th; grouping uses **event time**, not retry time.

### 6.4. Intentional Limitations of the Demo

1. `DemoLookup` uses a **hardcoded fault script**, not an HTTP client. 429/503 are **simulated**, without real `Retry-After` headers.
2. Attempts execute **immediately** so the demo stays deterministic. Production must use **backoff+jitter and bounded schedulers**, never copying this loop as an operational retry policy.
3. `DemoSink` keeps idempotency and groups in **RAM**; effect addition and dedup maps are merely simulated. Across crashes, you need **transactions or durable unique constraints** and consistent source progress.
4. `PENDING` currently resides in an in-memory `List<Audit>`; **never commit the source offset for E11** as completed in production. Transition it to a durable pending/inbox or leave it unacked on the source for replay.
5. The program does not implement actual Kafka partition assignment, consumer offset commits, window triggers, distributed checkpoints, DLQs, circuit breakers, or service authentication.
6. The demo assumes the source is traversed **sequentially**, so `completed` and `DemoSink` experience no concurrent threads. For multi-threading, enforce **logical key ownership/atomicity**; `HashMap` is not thread-safe.
7. `RECONCILIATION=PASS` proves only that **16 source deliveries were classified** and **9 applied effects** match the run's golden dataset; `FINAL_COMPLETENESS=PENDING_E11` reminds us the snapshot **cannot yet be considered completely finished**.

## 7. Preserving Source Progress When a Record Must Wait

Error classification is only the **first step**. A pipeline must also know **where a record goes when unfinished** and **when the source can be acknowledged**.

### 7.1. A Partition with Contiguous Offsets

Suppose a consumer receives:

```text
partition p0:
  offset 100: valid, applied
  offset 101: lookup 503, pending
  offset 102: valid, applied
  offset 103: valid, applied
```

Never commit `nextOffset=104` merely because the handler reached 103 if 101 **lives only in RAM**, because on crash the source may not redeliver 101. Two options exist:

**Option A — strict ordering:** stop partition progress at 101, run bounded retry/backoff, and let the broker retain later offsets within retention. Pros: simplifies ordering and replay; cons: causes **head-of-line blocking** for 102–103.

**Option B — transfer to durable pending:** durably persist `offset=101`, replayable payload or source reference, reason, attempts, deadline, and idempotency key to a dedicated pending store; only once that handoff commits per contract may the consumer advance past 101 and later offsets. When pending recovers, apply **one logical effect**. Pros: avoids blocking the whole partition; cons: complicates reconciliation, ordering, and result completeness.

**The two options are not always interchangeable.** If 101 and 102 are two revisions of **the same order**, processing 102 while 101 is pending may require a revision/state policy to avoid writing backward or missing corrections. If 101 produces a value needed by a downstream join, 102 may also need to wait by key.

### 7.2. ACK/Commit for Rejected Records

A rejected `amount=-10` record **need not block a partition forever**. You can do:

```text
validate -> REJECTED
  -> durable quarantine/audit
  -> commit source position
```

However, if writing quarantine fails:

```text
validate -> REJECTED (in-memory decision)
  -> quarantine storage 503
  -> Do NOT commit as error-handled complete
```

The subsequent failure belongs to the **quarantine service**, rather than the data record suddenly flipping from permanent to transient. Classify **each layer's failure separately**, never collapsing the whole pipeline into a single `retryable` boolean.

### 7.3. Source–State–Sink Are Not Automatically Atomic When Called Sequentially

```text
1. Read input
2. Compute state / write sink
3. Commit source offset
```

If a crash occurs after step 2 before step 3, the same input may be redelivered. If the sink runs a non-idempotent `UPDATE total=total+amount`, totals double. Flipping to:

```text
1. Read input
2. Commit source offset
3. Write sink
```

creates a data-loss window on crash after 2 before 3 (**at-most-once risk**). Guaranteeing an exact-once effect requires **proper transactions, idempotent effects aligned with source progress**, or engine-supported state/checkpoint protocols. Swapping two lines of code and assuming no crashes does not solve it.

### 7.4. Replaying from a DLQ

When a durably quarantined/pending record is ready to rerun:

- Keep the **original logical event key and sourceRef**; attach a separate `replayRunId/attemptId` rather than inventing a new eventId.
- Check schema/rule/reference versions; parser upgrades or newly finalized snapshots may be required.
- Apply idempotency based on **effect identity**, not delivery attempt.
- If the record already wrote partially to a sink, resolve the **ambiguous effect** prior to replay.
- If repaired through a business workflow, persist the **correction and audit trail** rather than silently overwriting the original event.

A DLQ is not an "unbounded trash bin". It requires retention policies, access controls, root-cause categorization, inspection/selection/replay tooling, spike alerts, and post-processing verification.

## 8. Batch: A Single Bad Record Does Not Mean the Whole Batch Failed

A batch `[100,150)` has 50 records:

- 47 valid records ready to complete;
- 1 deterministic `INVALID_AMOUNT` record;
- 1 record with lookup `503` needing retry;
- 1 record whose sink write timed out with unknown commit status.

Wrong implementation:

```java
for (Raw record : batch) {
    try {
        process(record);
    } catch (Exception exception) {
        retryWholeBatch(batch); // May re-add the 47 records again.
    }
}
```

A proper policy chooses **retry granularity** matching batch atomicity:

| Situation | Approach |
| --- | --- |
| Batch is an all-or-nothing transaction | Retry whole batch once rollback is confirmed, with idempotency/transaction key |
| Sink allows per-row partial success | Persist committed row outcomes and retry only unfinished rows, or idempotently upsert all |
| One record violates schema | Quarantine record with sourceRef, continue others if contract permits |
| Lookup 503 for a subset of records | Keep pending per record/key; avoid blocking whole batch if allowed |
| Batch forbids partial outcomes | Stop/roll back entire batch with clear trace |
| Partial aggregate written before crash | Tag attempt; merge each **logical partial** only once |

**A batch is not transactional** merely because an API returns a list of results. A JDBC batch, for example, can execute partially depending on transaction/driver/database mechanics, requiring verification of actual commit behavior.

### 8.1. Partial Aggregation and Retries

In data processing, batch A has `(count=3,sum=150)` for T1/VIP, and batch B has `(count=2,sum=200)`. The true total is `(count=5,sum=350)`. If batch B is submitted twice after a timeout, merging the partial twice yields `(count=7,sum=550)`.

A partial should carry:

```text
partialId = (sourceSnapshot, partition, startOffset, endOffset,
             metricVersion, groupKey)
attemptId = ID of current run

source coverage: [startOffset,endOffset)
commitStatus: STAGED | COMMITTED | ABORTED
```

Only **one logical partial version** is published per range/metric when that range is genuinely complete. If rerun under a new rule version, emit a **new version** or perform a controlled rebuild; never add results from different rule definitions together.

### 8.2. Exhausting the Retry Budget in Batch

If 49/50 records completed and the 50th remains pending, never mark the batch **fully reconciled**. You can:

- Publish a **PRELIMINARY** or `partial` version with `pendingCount=1`;
- Hold output as non-final until pending resolves;
- Route pending to a compensation/changelog contract, provided downstream handles **versioned corrections**;
- Mark `INCOMPLETE` and alert on deadline breach.

The choice depends on business rules. Financial reports requiring "complete through offset n" cannot silently drop a pending record while marking the snapshot final.

## 9. Streaming: Retries, Backpressure, and Late Data

In streaming, sources emit continuously, so prolonged transient failures cause **backlogs**.

### 9.1. Prolonged Transient Failures Turn Into Overload

Suppose:

```text
sourceOffered = 12,000 records/s
normal processor/sink = 15,000 records/s
sink during continuous 503 = 0 records/s
```

If the sink stalls for 30 seconds, up to **360,000 unfinished records** accumulate while the source keeps producing. **Never** spin each record retrying continuously in a thread: use bounded queues, throttle admission/polling, durable backlogs, and resource-capped retry budgets.

When the sink recovers:

- Calculate true catch-up headroom: `capacity - newArrivalRate`;
- Throttle replay so the sink does not overload again;
- Track `oldestUnprocessedAge` and risk of exceeding broker retention;
- Advance source progress only after durable effects or safe handoffs;
- Distinguish error retries from consumer-restart redeliveries;
- Verify completeness once backlog drains to normal.

### 9.2. Event Time Does Not Change Because a Retry Was Delayed

Event `E4` has `eventTime=10:07`, arrives at 10:07, yet lookup 503 only recovers at 10:18. If metrics use event time, E4 still belongs to windows:

```text
W=10 minutes; S=5 minutes
[10:00,10:10)
[10:05,10:15)
```

Do not move it to window 10:15–10:25 just because **processing time** is 10:18. Earlier windows may already have emitted, requiring **watermarks/allowed lateness, upserts/retractions, or backfills** per contract. Watermarks reflect engine event-time progress assumptions, not proof that all older events have arrived.

### 9.3. One Pending Event Can Affect Multiple Windows

If an unprocessed event belongs to **two overlapping windows**, the source shows **1 pending logical event**, yet aggregates lack **2 window memberships**. Reconciliation must account for:

```text
uniqueIncludedEvents
validWindowMemberships
expectedContributionsPerWindow
appliedContributionsPerWindow
lateOrPendingContributions
```

Never assert `sum(window.count)=uniqueIncludedEvents` when sliding windows overlap. If a correction shifts event time from 10:07 to 10:16, **retract** contributions from the old windows and **add** to the new ones; retrying cannot simply add the amount again.

### 9.4. Watermarks and Slow Partitions

Partition p0 has watermark 10:25 while backlogged partition p1 has watermark 10:05. When the engine merges both, it must not conclude all windows before 10:20 are final solely from p0. Idle-partition handling and exact framework watermark rules may be required.

If p1 lags due to a 503 dependency, adding threads to p0 does not fix global event-time lag. Measure **per-partition backlog/lag, per-dependency errors, state bytes, and watermark lag**, and apply appropriate pause/retry/backfill policies.

## 10. Distributed Processing: Ownership, Poison Records, and Partial Failures

### 10.1. Independent Partitions and Per-Key Ordering

In a cluster, a lookup failure on partition p2 does not require stopping p0/p1. Yet if a sequence of events sharing `(tenantId,orderId)` lives on p2, moving a later revision to another worker to "bypass" the failing one breaks **revision ordering**.

Options:

| Failing Unit | Appropriate Coordination |
| --- | --- |
| Stateless single-record parse | Isolate bad record; continue others if unordered |
| Lookup for one customer key | Hold pending by key, optionally holding same-key facts during incomplete joins |
| Latest order revision | Preserve ownership by `(tenantId,orderId)`, resolve gaps/revisions |
| Hot group key aggregation | Partial/salting for mergeable operations; never salt order state arbitrarily |
| Region-wide sink DB outage | Throttle pipeline-wide admission, backoff, durable backlog |
| Single partition hit by poison record | Durable quarantine and audited offset advance, or halt partition per contract |

### 10.2. A Consistently Failing Record Cannot Retry Forever

A **poison pill** is a record causing the same step to fail deterministically—such as a parser choking on a new schema or a deterministic payload exception. If the runtime redelivers infinitely ahead of a cursor, the entire partition **stalls**.

Remediation flow:

1. Determine whether it is a **data-contract violation** or a **bug/configuration** issue.
2. If data is genuinely invalid, write **durable quarantine** with sourceRef and reason, then advance source per policy.
3. If a bug or incompatible code, **halt processing or move to pending to deploy a fix**; never label everything bad data.
4. If unreadable due to format/version, store raw bytes/manifest securely so replay can run once the parser upgrades.
5. Advance the offset only after the error decision and recoverability have a **durable trail**.

**Not every repeatedly failing record is a permanent poison pill.** A service returning 503 a hundred times for the same record may still succeed once fixed; that is a prolonged infrastructure outage, not proof of a bad payload.

### 10.3. Rebalances Can Run Retries Concurrently

Suppose worker A processes E5 and times out at the sink; a consumer group rebalance assigns the partition to worker B, which replays E5. During the overlap:

- A may still be retrying its write;
- B may start processing anew;
- Both workers may observe different state versions;
- If the sink uses non-idempotent addition, revenue can double.

Safeguards needed:

- **Fencing tokens/owner epochs** or runtime guarantees blocking old owners from committing;
- **Idempotent effect keys** stable across rebalances/restarts;
- **State checkpoints** aligned with source positions;
- **Logical partial IDs** distinct from attempt IDs;
- **Monitoring** stale ownership, duplicate effect attempts, and reconciliation mismatches.

Exactly-once effects cannot be achieved merely by scaling workers or using `ConcurrentHashMap` inside one JVM.

### 10.4. System-Wide Failures Must Not Become Millions of Data Errors

When DB credentials break, secrets expire, schema registries fail, or regional networking drops, millions of events appear "unprocessable". Recording all of them as `REJECTED` prevents automatic recovery once config is restored.

Enforce **dependency/system-level classification**, halt/circuit-break, retain/replay the source, and raise an **incident** alert rather than inflating "data quality" rejections. After fixing config, reconcile the processed backlog and committed effects.

## 11. Reconciling Error States and Real Effects

In the Java example:

```text
sourceDeliveries
  = included + excluded + duplicate + rejected + pending + blocked

16 = 9 + 1 + 1 + 4 + 1 + 0

completedUnique = included + excluded = 10
appliedSinkUnique = included = 9
sum(group.count) = appliedSinkUnique = 9
sum(group.sum) = 835 VND
```

**This reconciles the run, not complete source closure**: E11 remains pending. A durably pending record confirmed later must carry a **new run/version ID** without **inventing a new business event ID**.

### 11.1. Why Global Totals Alone Are Insufficient

A 100 VND transaction missing from T1/VIP and an extra 100 VND erroneously added to T2/TRIAL yield the exact same global total while both groups are wrong.

Compare:

```text
sourceSnapshot / sourcePartitionOffsetVector
schemaVersion / filterRuleVersion / joinReferenceSnapshot
businessTimezone / windowConfig
pendingLedgerVersion / quarantineVersion
sourceEffectId / sinkOutputVersion
latestEntityState / groupCount / groupSum
```

For a finalized source cut with **zero pending**, run an independent full recompute and compare **the union of all GroupKeys, counts, sums, and logical event identities**, not one global scalar. While pending items exist, distinguish `PRELIMINARY` from `FINAL`.

### 11.2. Equations Not to Misapply Across Scopes

- `received=accepted+duplicate+rejected` is **incomplete** whenever `PENDING/BLOCKED` exists.
- `accepted=paid+excluded` holds only if "accepted" means resolved logical events under this definition.
- `sum(group.count)=included` holds in the demo **without join fanout or window overlap**; sliding windows require **membership counts**.
- `sink.writeCalls=appliedEvents` is usually **false** under retries: E5 made **two calls** for one effect.
- `retryAttempts=sourceDeliveries` is usually **false**: one delivery may take multiple attempts or reject before dependency calls.
- `checkpointNextOffset=processedCount` is usually **false** with multiple partitions, gaps, pending items, or source retries.

### 11.3. Ensuring Completeness of the Error Route

Every `REJECTED` decision must retain data sufficient for tracing and replay decisions. If quarantine/audit writing fails, the record is **PENDING/UNCOMMITTED**, not "cleanly rejected". Once routed to a DLQ, preserve its original identity so replays do not emit a new business effect.

Separate dashboards:

```text
INPUT HEALTH:
  received, accepted unique, duplicate, rejected
  pending, blocked, oldest pending age

RETRY HEALTH:
  attempts, retries, exhausted budget, success-after-retry
  429/503, retry-after, circuit state, dependency latency

SINK HEALTH:
  unique committed effects, ambiguous outcomes
  idempotent no-op, commit failures, retries

COMPLETENESS:
  input snapshot/offset vector, output version
  pending contribution count/sum
  reconciliation diff by group and event key
```

## 12. Observing Errors: Measure Recoverability Instead of Counting Exceptions

A dashboard showing only `exceptions_total` cannot answer "is the pipeline losing data?", "are retries helping?", or "when the sink recovers, will it catch up with the source?".

| Metric | Purpose | Anomaly Signal |
| --- | --- | --- |
| `data_rejected_by_code` | Classified data-contract violations | Sudden spike after schema change |
| `transient_failure_by_dependency` | Technical failures by lookup, broker, sink | 503/timeouts concentrated on one dependency |
| `retry_attempts_total` | Total attempts, including retries | Many attempts with few successes |
| `success_after_retry_total` | Retries yielding useful completion | Drops sharply under steady source load |
| `retry_budget_exhausted_total` | Records forced to pending/escalation | Pending aging without recovery |
| `pending_records/bytes` | Unresolved volume | Unbounded growth nearing capacity |
| `oldest_pending_age` | Oldest unresolved pending record | Risk of breaching SLO, retention, lateness |
| `quarantine_write_failures` | REJECTED decisions lacking durable trail | Cannot safely commit source |
| `idempotency_noop_count` | Valid retries of already-applied effects | Rises after sink timeouts |
| `ambiguous_commit_outcome_count` | Unknown whether prior write succeeded | Risk of double effect on blind retries |
| `sink_committed_effects` | Durably written logical effects | Mismatches completed count |
| `source_lag_per_partition` | Backlog from retries/pauses | Partition hit by poison or service outage |
| `retry_queue_depth/bytes` | Resources consumed by retries | Retries starving new input budget |
| `checkpoint_age/failures` | Ability to recover accurately | Heavy replays, stalled commits |
| `watermark_lag` and `late_records` | Event-time delay from backlogs | Windows closing late or needing backfill |
| `reconciliation_diff_by_group` | Wrong business numbers per group | Drops, duplicates, join fanouts, or time shifts |

### 12.1. Separate Error Rate from Data Quality Rate

If a 2-minute database 503 outage stalls 200,000 records, reporting "200,000 bad data records" is a **misdiagnosis**. Metrics should show:

```text
Incident: SINK_UNAVAILABLE, affectedRecords=200000
Data quality errors: unchanged
Recovery: pending/replaying once sink recovers
```

Conversely, if a release changes a parser and starts rejecting previously valid status values, **data_rejected_by_code** spikes; this may be a **software/schema compatibility bug**, not the source suddenly emitting bad data. Always cross-check `schemaVersion` and `ruleVersion` before concluding.

### 12.2. Alert by Root Cause and Impact

Avoid firing one million alerts for one million records hitting the same 503. A sound design alerts on:

- **Dependency incidents** at the service level, annotated with impacted partitions/tenants and backlog;
- **Data contracts** by reason code, source, and schema version;
- **Pending threshold breaches**, retention risks, window delays, and unsettled monetary amounts;
- **Idempotency conflicts**, since matching logical event keys with differing payloads/effects signal source bugs or data corruption;
- **Completeness mismatches** when a FINAL output exhibits missing or extra items on reconciliation.

## 13. Error and Recovery Test Matrix

Running only the happy path never proves retry correctness. **Inject faults at every boundary** and inspect attempt counts, record states, source progress, and real effects.

| Scenario | Expected Behavior | Invariant to Assert |
| --- | --- | --- |
| Negative amount | Immediate REJECTED, no lookup/sink retries | One audit record, no money added |
| Status outside enum | REJECTED before dependency calls | Zero retry budget wasted |
| Timestamp missing/bad offset | REJECTED with `INVALID_EVENT_TIME` | Never substitutes processing time |
| Customer absent in finalized snapshot | REJECTED/UNKNOWN_CUSTOMER per policy | Never retries infinitely against same snapshot |
| Customer absent while dimension still loading | PENDING by key/snapshot | Never conflates with nonexistent |
| Lookup 503 twice then success | Bounded retry and exactly one effect | Attempts=3, effectCount=1 |
| Lookup 429 with valid Retry-After | Throttle, retry after required minimum | No retry storm |
| Continuous lookup 503 exhausting budget | PENDING/ESCALATED, never REJECTED | Pending durably retained/replayed |
| Invalid token/ACL | BLOCKED_CONFIG and alert ops | Never turns all events into bad data |
| HTTP response timeout after sink commit | Check idempotency and retry safely | One logical effect |
| Sink uncommitted and timed out | Retry with stable effect key | Eventually applies once or tracked pending |
| Sink committed, worker crashes before offset commit | Replay handled idempotently | Money never added twice |
| Quarantine storage 503 | Do not commit as quarantined | Raw/sourceRef remains recoverable |
| Batch with 49 valid + 1 invalid | Partial success/rollback per contract | All 50 decisions reconciled |
| Partial-success batch retried as a whole | Transactions or idempotency guard each effect | Already-committed rows never doubled |
| Two revisions of same order arrive out of order | Correct revision/stale/conflict handling | Latest entity state accurate |
| Partition hits a poison message | Durable quarantine or halt per policy | Offset never silently skipped |
| Rebalance during sink retry | Owner epoch/fencing and idempotent write | No two writers apply twice |
| Region-wide dependency overload | Backoff, circuit breaker, durable backlog | Bounded in-flight/bytes |
| Late event after window emitted | Upsert/retraction/backfill per policy | Same event-time membership |
| Replay DLQ after schema fix | Preserve original ID and replay audit | No fabricated business events |

### 13.1. Test "Never Treat Data Errors as Transient"

For `amount=-10`:

```text
normalizeAttempts = 1
lookupCalls = 0
sinkCalls = 0
decision = REJECTED/INVALID_AMOUNT
```

If the system retries it 10,000 times before returning REJECTED, the retry policy **wasted resources** and risked blocking valid records. Fix by classifying at parse/validation before creating retry tasks.

### 13.2. Test "Never Treat Infrastructure Failures as Bad Data"

For lookup `503`:

```text
Input E11 remains schema-valid.
Dimension snapshot contains E11's customer.
Lookup returns 503 across all attempts in current run.

expectedDecision = PENDING
not REJECTED/UNKNOWN_CUSTOMER
```

If a system outputs `UNKNOWN_CUSTOMER` when unable to reach the reference service, it miscommits and drops a valid record. Tests must verify **where pending state lives** and source offset advancement rules.

### 13.3. Test Timeout After Commit

Two-phase simulation:

```text
Attempt 1:
    sink.commit(effectId=E5, amount=125)
    response lost -> client sees TIMEOUT

Attempt 2:
    sink.apply(effectId=E5, amount=125)
    sees effectId already committed -> NO-OP/SUCCESS

expected:
    sinkCalls=2
    uniqueEffectCount=1
    sumAdded=125
```

Add a variant with **same effectId and amount=999**: the sink must enforce a **conflict policy**, never treating a different payload as the same valid effect to skip or overwrite blindly. Halting and investigating the source may be required.

### 13.4. Test Backpressure and Retention

Keep the sink failing for 60 seconds while the source emits 10,000 events/s:

- Confirm **no RAM queue grows unboundedly**;
- Source slows down or backlog remains in broker/inbox per contract;
- `retryAttempts` does not spin in a hot CPU loop;
- Alerts fire for `oldestPendingAge` and retention headroom;
- After recovery, backlog drains at a rate matching spare capacity;
- Reconcile all logical effects against the same source snapshot/offset cutoff.

If backlogs cannot be retained long enough, make an **explicit, documented trade-off**. Never claim "zero-loss financial data" while letting source retention expire and delete records before the sink finishes.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `catch(Exception) -> retry` | Data errors and code bugs get retried | Classify by stage, exception/code/contract |
| `catch(Exception) -> REJECTED` | Network/config outages become bad data | Separate TRANSIENT/CONFIG/AMBIGUOUS |
| Treating 503 as nonexistent customer | Drops valid transactions | Distinguish unreachable dependency vs. stable absence |
| Treating every 404 as permanent | Breaks under eventual consistency or delayed sync | Inspect API/snapshot contract |
| Retrying 429 immediately | Increases load and prolongs throttling | Respect Retry-After, backoff+jitter |
| Retrying a poison record endlessly | Blocks partition and grows backlog | Durable quarantine or stop/hotfix |
| Relabeling exhausted budget as INVALID_DATA | Loses true error state | PENDING/ESCALATED with sourceRef |
| Retrying `UPDATE total=total+amount` after timeout | Double-counts if first write committed | Idempotency/transactions/versioned upserts |
| Using delivery attempt ID as logical event ID | Retries carry new IDs and add money again | Stable business event key |
| ACK when pending exists only in RAM | Crash loses events | Durable pending handoff or keep source uncommitted |
| ACK before quarantine is durable | Loses trace/raw input | Commit only after durable quarantine |
| Putting all failures in one retry queue | One dead dependency stalls whole pipeline | Bulkheads, per-key/partition budgets |
| Using unbounded queues to avoid drops | OOM on prolonged outages | Bounded records/bytes, source backpressure |
| Retrying too fast right after service recovers | Triggers another retry storm | Jitter, circuit breakers, rate control |
| Equating few duplicates with correctness | May have missing/pending effects | Source-to-sink reconciliation |
| Checking only global sums | Group errors cancel out | Compare union of GroupKeys, counts/sums |
| Using processing time for delayed retries | Corrupts business windows | Event time, lateness, corrections |
| Summing failed partials and retried partials | Doubles aggregates | Logical partial ID + commit status |
| Adding threads to fix 503s | Pushes failing dependency harder | Throttling, backoff, dependency recovery |
| Printing `RECONCILIATION=PASS` while pending exists without notice | Readers mistake interim snapshot for final | Label `PRELIMINARY/PENDING` clearly |

## 15. Practice Exercises

**Exercise 1 — Classification.** Classify these situations: (a) `amount=-10`, (b) lookup 503, (c) expired token returning HTTP 401, (d) sink timeout after write, (e) record with malformed eventTime syntax. For each, choose retry/reject/pending/block/commit-check and explain why.

**Exercise 2 — Retry budget.** With `maxAttempts=3`, an event lookup returns 503 on all three calls. Should the event be tagged `INVALID_DATA` or `PENDING`? If the consumer wants to commit past that event's offset, what durability condition is mandatory?

**Exercise 3 — HTTP 404.** A payment references customer C99 and lookup returns 404. In what two scenarios can the exact same 404 lead to different decisions? Base your answer on reference snapshot completeness and eventual consistency policies.

**Exercise 4 — Timeout after commit.** Writing `T1/E5=125 VND` actually committed, yet the response was lost. The app retries twice more. Using bare `UPDATE sum=sum+125`, by how much could the total grow? Specify the key and protocol to prevent duplication.

**Exercise 5 — Java demo.** Across the lesson's 16 deliveries, identify `INCLUDED`, `EXCLUDED`, `DUPLICATE`, `REJECTED`, `PENDING`. Why is `serviceAttempts=18` larger than deliveries, while `uniqueSinkEffects=9` is smaller than `sinkCalls=10`?

**Exercise 6 — 429.** A service returns 429 with Retry-After 2 seconds while 1,000 workers hit the limit together. What happens if all workers retry immediately? Explain how to combine jitter, retry budgets, quotas, and circuit breakers.

**Exercise 7 — Poison record.** A message triggers a deterministic parse error and the consumer keeps getting it redelivered. What are two solutions if the cause is truly a malformed payload vs. a parser bug after a new schema rollout?

**Exercise 8 — Per-partition offsets.** Partition p0 has offsets 100,101,102; 101 hits lookup 503 while 102 succeeds. Why is committing nextOffset=103 dangerous? Compare halting the partition at 101 vs. moving 101 to durable pending.

**Exercise 9 — Batch partials.** Batch A yields partial `(count=3,sum=150)`, batch B `(count=2,sum=200)`. After a timeout, B is resent and both B copies merge. What are the wrong count/sum? What `partialId` and commit statuses are needed?

**Exercise 10 — Reconciling pending.** A snapshot has 100 records; the handler decides 90 INCLUDED, 5 EXCLUDED, 2 REJECTED, 1 DUPLICATE, and 2 PENDING. Can `FINAL_COMPLETE` be reported? If pending revenue might be 300 VND, what must the report state?

**Exercise 11 — Event time and retries.** E4 has eventTime 10:07; lookup recovers at 10:18. With 10-minute sliding windows every 5 minutes, which windows does E4 belong to? What must happen if windows already emitted and state was cleaned up?

**Exercise 12 — Revisions.** Order O1 has rev1 PAID 100, rev2 PAID 150, rev3 CANCELLED. If rev2 is pending while rev3 arrives, what risks arise from partitioning by eventId and processing in arbitrary parallel order? Propose a keyed state/revision policy.

**Exercise 13 — Load test.** The sink fails for 30 seconds while the source sends 12,000 records/s. Estimate the backlog if nothing drops and the sink processes zero records. Why is a 10,000-record RAM queue insufficient without a durable source/backpressure?

**Exercise 14 — Failing quarantine.** A negative-amount record is classified REJECTED, yet quarantine storage returns 503. May the source offset commit? Which failure should be retried and why?

**Exercise 15 — Test design.** Choose five fault-injection points to distinguish: retrying data bugs, transient recoverable failures, ambiguous commits, lost pending items, and replay double-counting. State at least two invariants to check per case.

**Exercise 16 — Business-driven policy.** A telemetry stream allows sampling, whereas a payment stream cannot lose events. Both hit sink 503s. Must they share identical retry/queue/DLQ behavior? Explain using completeness, retention, and loss budgets.

### Reference Hints

1. (a) and (e) are data errors unfixable by retrying the same payload; (b) transient; (c) operational/config requiring credential/permission repair before retry; (d) ambiguous, requiring effect/idempotency inspection.
2. **PENDING/ESCALATED**, not INVALID_DATA; advancing past requires durable pending handoff and replayability.
3. Incomplete snapshot allows pending; finalized snapshot with mandatory key contract yields REJECTED.
4. Applied three times non-idempotently adds **375 VND** instead of 125; use stable effect keys with transactions/unique constraints/versions.
5. **9 INCLUDED, 1 EXCLUDED, 1 DUPLICATE, 4 REJECTED, 1 PENDING**; retries make attempts exceed deliveries, while E5 writes one effect across two sink calls.
6. Retry storms keep overloading the service; respect Retry-After, jitter, and concurrency/rate caps.
7. Malformed payload: durable quarantine then advance offset per policy; parser bug: halt/hold/replay after hotfix rather than blindly tagging invalid data.
8. If 101 is only pending in RAM, committing 103 and crashing loses 101; halt partition or use durable handoff.
9. Correct result `count=5,sum=350`, wrong if B merges twice `count=7,sum=550`; count only one committed logical partial.
10. **Not yet**, 2 pending remain; report PRELIMINARY status and disclose pending count/amount without adding it to committed sums.
11. `[10:00,10:10)` and `[10:05,10:15)`; event-time windows, late correction/backfill if already cleaned up.
12. Route by `(tenantId,orderId)` with revision state to avoid backward writes, retract/add properly, and handle gaps/pending.
13. Generates **360,000 backlogged records**; hold in durable broker/inbox or throttle source rather than buffering everything in RAM.
14. **Never** treat quarantine as complete; retry the quarantine's infrastructure error while retaining the source record for replay.
15. Crash before/after sink commit, 503→success, permanent bad payload, crash after RAM pending, rebalance after write; verify uniqueness and completeness by source/commit/GroupKey.
16. Best-effort telemetry can drop with metrics and loss budgets; payments require durability, safe retries, idempotency, reconciliation, and sufficient retention.

## 16. Checklist Before Putting a Retry Policy into Production

| Question | What Must Be Answered |
| --- | --- |
| **Error definition** | Is there an error taxonomy by stage, data, infra, config, and ambiguous commit? |
| **Retry scope** | Retry a record, batch, logical effect, or entire task? |
| **Idempotency** | Can retrying an already-committed sink call produce a new effect? |
| **Budgets** | Are max attempts, elapsed time, bytes, concurrency, and retry age bounded? |
| **Backoff** | Are jitter/Retry-After used to prevent retry storms? |
| **Durability** | Do pending, DLQ, and quarantine genuinely survive crashes? |
| **Checkpoints** | Does source progress avoid advancing past unsaved state? |
| **References** | Are missing keys due to slow snapshots separated from true mismatches? |
| **Schema/config** | Are code bugs, expired tokens, and ACL errors prevented from becoming data REJECTED? |
| **State/keys** | Are identity, revisions, ordering, and ownership preserved across retries/rebalances? |
| **Windows** | Are event time, lateness, and corrections/backfills defined? |
| **Metrics** | Are deliveries, attempts, retries, pending, and committed effects tracked separately? |
| **Reconciliation** | Are source snapshots/offset vectors, versions, and GroupKeys compared? |
| **Recovery** | Are investigation runbooks, replay procedures, retention limits, and FINAL criteria in place? |

### Key Takeaways

- **Transient failures** are recoverable conditions; **non-retryable as-is failures** are records/conditions guaranteed not to change if repeated. Exhausting the retry budget **does not turn a network outage into a data error**.
- **Classify by stage and contract**: parse/validation failures → audited REJECTED; 503/429 dependencies → bounded retry or PENDING; config/ACL → BLOCKED; post-write sink timeouts → resolve **ambiguous outcomes** via idempotency.
- **Retries alone do not guarantee correctness** unless ACKs, checkpoints, state, and sinks coordinate. An event held pending only in RAM cannot be treated as processed when committing source progress.
- In **batch, streaming, and distributed processing**, prevent retry storms, poison pills, hot partitions, and duplicated partials across crashes/rebalances while preserving event time, late-event policies, revision state, and accurate retractions.
- **Reconciliation must include PENDING and BLOCKED**, separate **attempt counts** from **committed effects**, and verify full logical identities and per-group counts/sums. While pending records remain, never publish results as **complete FINAL** if the contract demands all data.
