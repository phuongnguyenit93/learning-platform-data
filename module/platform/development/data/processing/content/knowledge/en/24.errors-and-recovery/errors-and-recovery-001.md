# Classifying Data Errors, Program Defects, and Infrastructure Failures

> **Chapter:** Errors and Recovery  
> **Module:** DATA_PROCESSING — Designing data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and Stream API. Learners distinguish batch, streaming, and distributed processing while managing state, time windows, backpressure, errors, and result verification.

A pipeline reads payment events from a broker, parses JSON, normalizes region codes, joins an exchange rate table, groups by 5-minute windows, and updates revenue. Within the same minute, the system encounters three phenomena:

- The first event has `amount="một trăm"`, violating the numeric format contract.
- The second event causes a processing branch to access an out-of-bounds array element because the developer did not check the size.
- The third event is valid, but querying the reference data store times out due to network issues or service overload.

If all of them are treated merely as `Exception` and "retried three times", the malformed event will continue to fail, the programming bug may create an error loop across the entire partition, while the network error may resolve after the service recovers. If all of them are treated as "bad data" and skipped, revenue may be undercounted and serious incidents hidden.

**Error classification is a decision about root cause, blast radius, and recovery policy — not simply based on the exception class name.** We must clearly distinguish:

1. **Data error** (*data error*): a record or dataset does not satisfy the published input/business contract while the system is operating correctly.
2. **Program defect** (*programming error/defect*): the code, algorithm, or processing invariant is buggy; the data may be completely valid, yet the result or execution flow is wrong.
3. **Infrastructure failure** (*infrastructure/operational failure*): a required dependency or resource fails to respond on time or according to contract — network, broker, database, disk, permissions, quota, deployment configuration.
4. **Unknown/insufficient evidence**: symptoms may belong to multiple groups; the system must preserve a safe state and investigate rather than forcing it into a convenient category.

Additionally, a record **rejected by a valid rule** (for example, counting only `PAID` and filtering out `CANCELLED`) is usually a **business decision**, not an error. Do not call policy-compliant filtering "data corruption".

## 1. Learning Outcomes

After this lesson, learners can:

1. Distinguish data errors, program defects, infrastructure failures, and valid business rejections based on evidence at each stage.
2. Determine whether a failure is **input-deterministic** (*deterministic*), transient (*transient*), persistent (*persistent*), retryable, requires quarantine, or requires stopping the entire job.
3. Design policies for `REJECTED`, `FAILED_DATA`, `RETRY_PENDING`, `FAILED_JOB`, and `COMMIT_UNKNOWN` without silently dropping invalid inputs or hiding incidents.
4. Use Java 17 to simulate record classification, catch errors at proper boundaries, perform bounded retries for infrastructure failures, and halt on program invariant violations.
5. Understand why `NumberFormatException` can be a data error at a parser boundary while `IllegalStateException` can signal an internal bug; an exception name alone does not conclude the cause.
6. Coordinate retries, idempotency, durable quarantine, checkpoints, backpressure, state snapshots, and source offsets to prevent data loss or duplication.
7. Distinguish recovery in batch, streaming, and distributed processing; handle pre-/post-commit failures, rebalances, worker timeouts, late data, and rule/version changes.
8. Design reason codes, metrics, logs, traces, and fault-injection tests to justify recovery decisions.

## 2. Placing Errors in the Right Pipeline Stage

A typical pipeline:

```mermaid
flowchart TD
    S["Source: file / broker / API"] --> P["Parse & validate schema"]
    P --> N["Normalize / canonicalize"]
    N --> V["Validate business contracts"]
    V --> D["Dedup / resolve revision"]
    D --> J["Enrich / join reference"]
    J --> G["Group / aggregate / window"]
    G --> O["Sink: stage / commit / publish"]
    O --> A["Checkpoint / acknowledge source"]

    P --> E["Data errors / quarantine"]
    N --> E
    V --> E
    D --> C["Conflict resolution policy"]
    J --> I["Infra outage? Reference data error? Code bug?"]
    G --> B["State invariant / implementation defect"]
    O --> T["Transient / persistent / commit unknown"]
```

**The same symptom at different stages may require different policies.** Failing to parse `amount` when reading raw CSV can be a data error. Failing to parse a number that **the program itself just serialized** from an already-validated object may signal a bug or code-version incompatibility. A join that cannot find a product code may be a data/reference error or a valid order waiting for a late-arriving reference table — you must know the join contract before concluding.

### Quick Identification Matrix

| Symptom | Likely Cause | Reasonable Initial Reaction |
| --- | --- | --- |
| Only one line has invalid JSON; other lines run normally | Data error | Record reason, quarantine/repair per policy |
| One record has an unsupported currency | Data contract or business rejection policy | Verify rule; do not blindly retry |
| `NullPointerException` in an internal function with normalized input | Bug or precondition violation between stages | Stop affected scope, preserve evidence, fix code |
| DB query times out, but retry may succeed | Transient infrastructure failure | Bounded retry/backoff, idempotency |
| DB reports `permission denied` | Infrastructure/configuration, usually persistent | Stop/fail clearly, restore permissions; do not hot-retry |
| Disk spool is full | Resource/capacity exhaustion | Backpressure, limit new intake, alert |
| Same event ID but different amount | Data/revision conflict | Resolver or quarantine by identity/version |
| Commit RPC times out after server may have written | Commit outcome unknown | `COMMIT_UNKNOWN`, reconcile or idempotent retry |
| A worker produces an absurd negative total despite valid input | Bug, mutated data, or state corruption | Check lineage, invariants, versions, and replay |
| A partition has no new events | Not necessarily an error | Distinguish idle, empty source, backpressure, and disconnect |

**Do not use a single `Exception.getClass()` lookup table to decide every case automatically.** The cause must be verified using phase, contract, source metadata, dependency error code, retry attempt, commit state, and blast radius.

## 3. Data Errors: Records Violating the Contract

A **data error** occurs when incoming data fails to meet published requirements even though the parsing/validation code operates correctly.

Common categories:

| Category | Example | Suggested Reason Code |
| --- | --- | --- |
| Syntax/encoding | Unclosed JSON brace, invalid UTF-8 | `MALFORMED_JSON`, `BAD_ENCODING` |
| Type and format | `amount="abc"`, unparseable date | `BAD_AMOUNT`, `BAD_TIMESTAMP` |
| Required fields | Missing `eventId`, `region` | `MISSING_FIELD` |
| Value range | Negative amount when contract allows only non-negative numbers | `OUT_OF_RANGE` |
| Normalization/keys | Empty key after strip, invalid region code | `BAD_KEY`, `UNKNOWN_REGION` |
| Reference | Product ID not found in selected snapshot | `REFERENCE_NOT_FOUND` |
| Identity conflict | Same `eventId+revision` with different payload | `CONFLICTING_EVENT` |
| Data cardinality | Record expected to join 1–1 matches 5 rows | `CARDINALITY_CONFLICT` |
| Time | Invalid event time, or past policy limit | `BAD_EVENT_TIME`, `TOO_LATE` |

### Scoped Handling of Data Errors

A single bad row does not necessarily force the whole batch to stop. If the contract permits exclusion and reporting, it can be handled as follows:

1. Identify the **logical source position** and event ID if available.
2. Safely record the raw input or a reference to it, along with schema/rule version.
3. Produce a stable reason code rather than storing only `Exception.toString()`.
4. Durably persist the error decision to **quarantine/DLQ/decision ledger** if required by the contract.
5. Acknowledge source progress only after the eligible decision has committed.
6. Allow repair and reprocessing under a versioned workflow without double-counting old data.

Do not silently default `amount=0` for every unparseable record just to keep the pipeline "flowing": that is **guessing data** and can hide actual monetary values.

### Distinguishing Bad Data from a Valid Business Rejection

Suppose a report only counts `PAID` transactions. A schema-valid `CANCELLED` record may produce:

```text
disposition = REJECTED
reason      = NOT_PAID
source      = partition-0/offset-18
```

This is not `FAILED_DATA`. Conversely, `status="??? "` outside the allowed status list may be `FAILED_DATA/BAD_STATUS`. The policy must specify whether **schema validation runs before or after filtering** and never let the same record fall into two terminal groups nondeterministically.

### When Should a Reference Error Not Be Quarantined Immediately?

An order has `productId=X`, but the current reference table has not yet received version X. There are at least three possibilities:

- Bad order / nonexistent code against a valid catalog → data error.
- Catalog arrived late; the order can be enriched once the reference updates → wait/retry with a deadline based on event-time/version.
- Lookup service is timing out → infrastructure failure, not `REFERENCE_NOT_FOUND`.

If code catches every lookup exception and returns `Optional.empty()`, it can turn a network outage into "product does not exist", losing valid enrichment.

## 4. Program Defects: Violated Invariants and Logic

**Program defects** include wrong algorithms, API misuse, synchronization bugs, calculation errors, and false assumptions in code. Input data may be completely valid.

Examples:

- `ArrayIndexOutOfBoundsException` from accessing `list.get(1)` when the code assumed a list of size 1 has two items.
- Using `parallelStream().forEach` to write into a shared `ArrayList`, causing races and lost data.
- Summing both old and new revisions of an event, doubling revenue.
- Using `double` for calculations requiring exact decimals, or rounding at the wrong stage.
- Switching event time to processing time after a restart, placing records into the wrong window.
- Using `Map.of` or `HashMap` and relying on unguaranteed iteration order.
- Committing the highest seen offset while tasks at lower offsets have not finished.
- `NullPointerException` because the code failed to handle a state allowed by the internal contract.
- Two threads updating an unsynchronized mutable accumulator.

**Some bugs only corrupt results without throwing exceptions.** Hence invariants, count/amount reconciliation, checksums, replay oracles, and edge-case tests are required; "no stack trace" cannot be used as proof of correctness.

### Do Not Auto-Quarantine Inputs on a Bug

A bug can affect many records, many keys, or an entire code version. If you convert every `RuntimeException` into `FAILED_DATA` and ack it, you can silently drop all orders hitting a broken branch.

A safer policy is usually:

1. **Halt the affected scope** (record worker, partition, stage, or job) depending on architecture and independence.
2. Keep source positions/checkpoints behind unpersisted effects.
3. Log the error with `codeVersion`, rule/reference version, input fingerprint, and trace.
4. Investigate and fix the code or roll back the version.
5. Replay from the pinned source/snapshot using the fixed code and an idempotent sink.
6. Reconcile outputs before and after the fix; if wrong outputs were published, apply appropriate corrections/backfills.

For financial calculations, a violated invariant usually requires failing fast rather than emitting "good enough" results.

### An Exception Is a Signal, Not a Verdict

`NumberFormatException` usually reflects malformed data **at the parse boundary**. But if it comes from a numeric string just serialized by the code itself where the contract guarantees parseability, it may reflect a bug. `IllegalArgumentException` can likewise be an input error at a public API, or a bug when internal code passes invalid arguments.

To classify accurately, establish an intentional **translation layer**: at the entrypoint, validate data and return a `DataProblem` with a reason; inside core processing, preserve invariant errors as bugs to trigger halting/investigation. Do not write `catch (Exception e) { return badRecord; }` around the entire pipeline.

## 5. Infrastructure Failures: Unresponsive Dependencies and Resources

Infrastructure includes brokers, DBs, object stores, networks, DNS, disks, schedulers, credentials, memory, quotas, dependent APIs, and other operational components.

Separate **transient** from **persistent/non-self-healing** failures:

| Situation | Typical Nature | Policy |
| --- | --- | --- |
| Connection reset, broker leader switch | Potentially transient | Bounded retry, backoff, observe |
| HTTP 429 with valid `Retry-After` | Transient but requires throttling | Respect retry-after/rate limit |
| DB timeout | Unclear whether transaction committed | Distinguish read timeout from write commit unknown |
| DNS timeout | Potentially transient | Moderate retry, alert past threshold |
| Disk 100% | Will not self-heal without cleanup/expansion | Pause intake or spill safely; handle quota |
| Expired credentials | Requires refresh or intervention | Do not hot-retry forever if unrefreshable |
| Permission denied | Usually persistent/config | Fail clearly, fix permissions/config |
| Storage object not found | Could be wrong path/schema/version or unpublished data | Verify contract before calling it a data error |
| OOM kill | Resource exhaustion, possibly from memory leak or load | Analyze heap, bound queues/state, don't just restart |
| Cluster node died | Infrastructure | Reassignment/checkpoint/fencing, replay |
| Commit response lost | Outcome uncertain | Query operation/commit ID status; idempotent retry |

### Not Every Infrastructure Failure Is Retryable

A policy-based `403 Forbidden`, a database table missing a required column, or a fixed disk quota that is full cannot be cured simply by sleeping. With unbounded retries, the system can:

- Cause a retry storm and further overload the dependency.
- Hold partition/window state for too long.
- Grow backlogs and memory unboundedly.
- Issue duplicate write requests when commit status is unknown.
- Lose checkpoint capability if source retention expires.

**Retryability is a property of the specific operation and error code**, not a generic "infrastructure" label.

## 6. Four Questions Before Choosing an Action

When an incident occurs, gather evidence to answer:

1. **What failed?** Parsing a record, computing logic, fetching reference data, writing to sink, committing a transaction, or acking the source?
2. **Did the data violate a contract?** Is there a reason code and schema/rule version proving the violation, or is it just a guess from a stack trace?
3. **Does repeating the same input under the same conditions reproduce it?** Is it input-deterministic, a code-version bug, or load/network-dependent?
4. **Have side effects already occurred?** Not written, staged, committed, or **unknown**?
5. **What is the blast radius?** A single record, key, partition, window, tenant, worker, whole job, or whole cluster?
6. **Who owns retry/commit authority?** Source owner, current worker attempt, orchestrator, or framework checkpoint?

A condensed decision tree:

```mermaid
flowchart TD
    E["Error at stage"] --> C{"Data contract violation confirmed?"}
    C -->|Yes| D["FAILED_DATA / quarantine or reject"]
    C -->|Unclear| I{"Invariant/code violated?"}
    I -->|Yes| B["PROGRAM_DEFECT: stop, alert, fix/replay"]
    I -->|Unclear| F{"Dependency/resource failure?"}
    F -->|Yes, transient| R["RETRY_PENDING + backoff + budget"]
    F -->|Yes, persistent| S["PAUSE / FAIL JOB + escalation"]
    F -->|Insufficient evidence| U["UNKNOWN: hold safely, investigate"]
    R --> W{"Sink write has uncertain outcome?"}
    W -->|Yes| K["COMMIT_UNKNOWN: reconcile/idempotency"]
    W -->|No| T["Retry if authority and budget remain"]
```

This is an identification model, **not a rigid priority order**. An invalid record can simultaneously hit a network failure when writing to quarantine; both must be handled. If a code bug triggers because input was unvalidated, the root cause may include **both missing validation and a bug**, rather than picking one label and discarding the rest.

### Record Root Cause and Cascading Causes

For example: DB outage → retry storm → full queue → producer timeout → stalled watermark → windows stop emitting. Downstream symptoms are consequences of the earlier outage. Classifying `producer timeout` as a data error simply because messages arrived late leads to the wrong response.

Record `rootCause` once verified, `observedFailure` at each stage, and `classificationConfidence` when still uncertain. Never fabricate certainty without full logs/traces.

## 7. Policy Matrix: Quarantine, Retry, Stop, or Fail the Whole Job?

| Classification | Retry same input immediately? | Can reach terminal state? | When to ack/checkpoint? |
| --- | --- | --- | --- |
| `REJECTED_BY_POLICY` | Not needed | Yes, if rule is valid | After required decision/evidence is durable |
| `FAILED_DATA` | Usually no, unless repair/late-dependency applies | Yes, durable quarantine/failed decision | After eligible side output/decision commits |
| `PROGRAM_DEFECT` | Do not hot-retry same code without justification | Do not arbitrarily treat as record error | Do not ack past incomplete effects; fix/rollback first |
| `INFRA_TRANSIENT` | Yes, **bounded retry + backoff** | Not yet, unless budget exhausted with failure policy | After required effects commit |
| `INFRA_PERSISTENT` | Do not retry indefinitely | Job/partition PAUSED/FAILED, or escalate | Do not ack unguaranteed records |
| `COMMIT_UNKNOWN` | Idempotent retry or query operation ID | Only after reconciliation | Do not ack based solely on timeout |
| `UNKNOWN_CAUSE` | Investigate; cautious retry only if safe | Do not auto-drop | Keep checkpoint safe |

**Terminal in record processing does not mean "revenue success".** A `FAILED_DATA` record may be operationally terminal once durably quarantined, yet it remains invalid data needing quality reporting. A record being retried is **PENDING**, not terminal FAILED.

### Can You Skip a Data Error to Process Later Records?

Yes, if business boundaries allow records to be independent and a valid decision has been recorded. However, for a sequential ledger of balance mutations, skipping a bad command mid-stream can corrupt subsequent state. In that case, halt by key/partition until resolved; do not apply "quarantine and move on" blindly to every stream.

### Can You Retry a Bug Hoping It Disappears?

A race-condition bug may vanish on retry; that is even more dangerous because it hides the root cause. Controlled restarts/replays may be used during incident mitigation, but **retry must never be treated as a code fix**. Measure frequency, build a reproduction, fix the invariant, and verify.

## 8. Java 17: Classifying Records, Halting Bugs, and Retrying Infrastructure Failures

The following self-contained example intentionally separates three boundaries:

- **Input validation:** `classify` converts invalid records into a `Decision(FAILED_DATA)` with a reason. `CANCELLED` is `REJECTED`, not an error.
- **Program invariant:** a **fault injection** makes the code throw `IllegalStateException` at a specified offset. When triggered, the run halts immediately; no `FAILED_DATA` is written and that record is not acked.
- **Infrastructure sink:** a simulated sink triggers a transient **pre-commit** failure for one offset and a **post-commit** lost-response failure for another. The consumer performs bounded retries with the same logical ID; the idempotent sink prevents duplicating decisions.

**Note:** Both `SimulatedSink` and `Checkpoint` are in-memory objects kept within the same JVM for simulation. This example **does not prove durability across process kills or power loss**. Production requires a durable decision ledger/transaction, checkpointing, and proper fencing/ownership mechanisms.

Input consists of five records:

| Offset | Content | Expected Classification |
| ---: | --- | --- |
| 0 | `PAID/HCM/100.00` | SUCCESS |
| 1 | `CANCELLED/HN/50.00` | REJECTED/NOT_PAID |
| 2 | `PAID/HCM/oops` | FAILED_DATA/BAD_AMOUNT |
| 3 | `PAID/HN/20.00` | SUCCESS; sink transient pre-commit failure, then retry |
| 4 | `PAID/HCM/40.00` | SUCCESS; sink commits then loses response, idempotent retry |

Save as `ErrorClassificationRecoveryDemo.java`, using Java 17+:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

public class ErrorClassificationRecoveryDemo {
    enum Disposition {
        SUCCESS, REJECTED, FAILED_DATA
    }

    record RawEvent(
        long offset,
        String eventId,
        String status,
        String region,
        String amountText
    ) {
        RawEvent {
            if (offset < 0) {
                throw new IllegalArgumentException(
                    "Source offset cannot be negative");
            }
        }
    }

    record Decision(
        long offset,
        String eventId,
        Disposition disposition,
        String reason,
        String region,
        BigDecimal amount
    ) {
        Decision {
            Objects.requireNonNull(disposition, "disposition");
            Objects.requireNonNull(reason, "reason");
        }
    }

    static Decision dataFailure(
        RawEvent raw, String reason
    ) {
        return new Decision(
            raw.offset(), raw.eventId(),
            Disposition.FAILED_DATA,
            reason, null, null
        );
    }

    static Decision classify(RawEvent raw) {
        String id = raw.eventId() == null
            ? "" : raw.eventId().strip();
        if (!id.matches("[A-Za-z0-9-]{1,40}")) {
            return dataFailure(raw, "BAD_EVENT_ID");
        }

        String status = raw.status() == null
            ? "" : raw.status().strip()
                .toUpperCase(Locale.ROOT);
        if (!Set.of("PAID", "CANCELLED")
                .contains(status)) {
            return dataFailure(raw, "BAD_STATUS");
        }

        String region = raw.region() == null
            ? "" : raw.region().strip()
                .toUpperCase(Locale.ROOT);
        if (!Set.of("HCM", "HN")
                .contains(region)) {
            return dataFailure(raw, "BAD_REGION");
        }

        String amountText = raw.amountText() == null
            ? "" : raw.amountText().strip();
        if (!amountText.matches(
                "(0|[1-9][0-9]*)(\\.[0-9]{1,2})?")) {
            return dataFailure(raw, "BAD_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(amountText)
            .setScale(2, RoundingMode.UNNECESSARY);

        if (status.equals("CANCELLED")) {
            return new Decision(
                raw.offset(), id, Disposition.REJECTED,
                "NOT_PAID", null, null
            );
        }
        return new Decision(
            raw.offset(), id, Disposition.SUCCESS,
            "ACCEPTED", region, amount
        );
    }

    static final class TransientSinkFailure
            extends RuntimeException {
        TransientSinkFailure(String message) {
            super(message);
        }
    }

    static final class CommitOutcomeUnknown
            extends RuntimeException {
        CommitOutcomeUnknown(String message) {
            super(message);
        }
    }

    // Simulates a synchronous sink, idempotent by offset
    // of ONE single partition. Not a durable DB.
    static final class SimulatedSink {
        private final Map<Long, Decision> decisions =
            new HashMap<>();
        private final Set<Long> failBeforeOnce =
            new HashSet<>();
        private final Set<Long> failAfterOnce =
            new HashSet<>();

        void injectTransientBefore(long offset) {
            failBeforeOnce.add(offset);
        }

        void injectUnknownAfter(long offset) {
            failAfterOnce.add(offset);
        }

        void commit(Decision decision) {
            // If the same operation already committed, return
            // idempotently without applying the contribution twice.
            Decision previous = decisions.get(decision.offset());
            if (previous != null) {
                if (!previous.equals(decision)) {
                    throw new IllegalStateException(
                        "Conflicting replay at offset "
                        + decision.offset());
                }
                return;
            }

            if (failBeforeOnce.remove(decision.offset())) {
                throw new TransientSinkFailure(
                    "Injected outage before sink commit");
            }

            decisions.put(decision.offset(), decision);

            if (failAfterOnce.remove(decision.offset())) {
                // Side effect HAS occurred, but client receives
                // an error instead of commit confirmation.
                throw new CommitOutcomeUnknown(
                    "Injected lost commit response");
            }
        }

        int uniqueDecisions() {
            return decisions.size();
        }

        Map<Disposition, Long> counts() {
            return decisions.values().stream()
                .collect(Collectors.groupingBy(
                    Decision::disposition,
                    Collectors.counting()
                ));
        }

        Map<String, BigDecimal> revenue() {
            return decisions.values().stream()
                .filter(d -> d.disposition()
                    == Disposition.SUCCESS)
                .collect(Collectors.toMap(
                    Decision::region,
                    Decision::amount,
                    BigDecimal::add
                ));
        }
    }

    static final class Checkpoint {
        private long nextOffset;

        long nextOffset() {
            return nextOffset;
        }

        void advance(long expected) {
            if (nextOffset != expected) {
                throw new IllegalStateException(
                    "Unsafe or duplicate checkpoint advance");
            }
            nextOffset = Math.addExact(expected, 1L);
        }
    }

    static final class Stats {
        int classificationAttempts;
        int sinkAttempts;
        int transientErrors;
        int unknownCommitResponses;
        int retriedOperations;
    }

    static Stats consume(
        List<RawEvent> source,
        SimulatedSink sink,
        Checkpoint checkpoint,
        Long injectedProgramBugAt
    ) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(sink, "sink");
        Objects.requireNonNull(checkpoint, "checkpoint");
        Stats stats = new Stats();
        long next = checkpoint.nextOffset();

        for (RawEvent raw : source) {
            if (raw.offset() < next) {
                continue; // Already acked in this run.
            }
            if (raw.offset() != next) {
                throw new IllegalStateException(
                    "Missing/unexpected source position");
            }

            stats.classificationAttempts++;

            // Simulate internal BUG: not an input error.
            if (injectedProgramBugAt != null
                    && raw.offset()
                        == injectedProgramBugAt.longValue()) {
                throw new IllegalStateException(
                    "Injected programming defect");
            }

            Decision decision = classify(raw);

            // Only retry errors identified by the application as
            // infrastructure/transient or commit unknown.
            final int maxAttempts = 3;
            boolean committed = false;

            for (int attempt = 1;
                    attempt <= maxAttempts; attempt++) {
                stats.sinkAttempts++;
                try {
                    sink.commit(decision);
                    // Only ack AFTER sink commit confirmation.
                    checkpoint.advance(next);
                    next++;
                    committed = true;
                    break;
                } catch (TransientSinkFailure problem) {
                    stats.transientErrors++;
                } catch (CommitOutcomeUnknown unknown) {
                    // Do NOT ack by guessing.
                    // Retrying the same operation ID (offset) will
                    // be handled idempotently by the sink.
                    stats.unknownCommitResponses++;
                }

                if (attempt < maxAttempts) {
                    stats.retriedOperations++;
                    // Production: bounded exponential backoff
                    // with jitter, deadline, and cancellation.
                }
            }

            if (!committed) {
                // Do not advance checkpoint past this input.
                throw new IllegalStateException(
                    "Retry budget exhausted at offset "
                    + raw.offset());
            }
        }
        return stats;
    }

    static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        List<RawEvent> input = List.of(
            new RawEvent(0, "e0", "PAID", "HCM", "100.00"),
            new RawEvent(1, "e1", "CANCELLED", "HN", "50.00"),
            new RawEvent(2, "e2", "PAID", "HCM", "oops"),
            new RawEvent(3, "e3", "PAID", "HN", "20.00"),
            new RawEvent(4, "e4", "PAID", "HCM", "40.00")
        );

        // Case 1: BUG at offset 3. The first three records are
        // saved; record 3 is not acked and must halt.
        SimulatedSink bugSink = new SimulatedSink();
        Checkpoint bugCheckpoint = new Checkpoint();
        boolean bugStopped = false;
        try {
            consume(input, bugSink, bugCheckpoint, 3L);
        } catch (IllegalStateException failure) {
            if (!"Injected programming defect"
                    .equals(failure.getMessage())) {
                throw failure;
            }
            bugStopped = true;
        }
        check(bugStopped, "Program bug must stop the run");
        check(bugCheckpoint.nextOffset() == 3,
            "Bug must not skip offset 3");
        check(bugSink.uniqueDecisions() == 3,
            "Wrong partial commit before bug");

        // Case 2: no BUG. Sink transient failure at 3,
        // and lost response after commit at 4.
        SimulatedSink sink = new SimulatedSink();
        sink.injectTransientBefore(3L);
        sink.injectUnknownAfter(4L);

        Checkpoint checkpoint = new Checkpoint();
        Stats stats = consume(input, sink, checkpoint, null);

        check(checkpoint.nextOffset() == 5,
            "All records must be acknowledged");
        check(sink.uniqueDecisions() == 5,
            "Every record needs one durable decision");
        check(stats.classificationAttempts == 5,
            "Unexpected classification count");
        check(stats.sinkAttempts == 7,
            "Expected two extra sink attempts");
        check(stats.transientErrors == 1
                && stats.unknownCommitResponses == 1
                && stats.retriedOperations == 2,
            "Incorrect retry classification");

        Map<Disposition, Long> counts = sink.counts();
        check(counts.getOrDefault(
                Disposition.SUCCESS, 0L) == 3L,
            "Wrong successful decisions");
        check(counts.getOrDefault(
                Disposition.REJECTED, 0L) == 1L,
            "Wrong business rejections");
        check(counts.getOrDefault(
                Disposition.FAILED_DATA, 0L) == 1L,
            "Wrong data-error decisions");

        Map<String, BigDecimal> revenue = sink.revenue();
        check(revenue.get("HCM").compareTo(
                new BigDecimal("140.00")) == 0,
            "Wrong HCM revenue");
        check(revenue.get("HN").compareTo(
                new BigDecimal("20.00")) == 0,
            "Wrong HN revenue");

        // Same source redelivered after checkpoint:
        // records before nextOffset must not be re-applied.
        consume(input, sink, checkpoint, null);
        check(sink.uniqueDecisions() == 5
                && checkpoint.nextOffset() == 5,
            "Replay changed committed result");

        System.out.println(
            "Bug run stopped: next=3, sink=3");
        System.out.println(
            "Recovered run: next=5, sink=5");
        System.out.println(
            "Sink attempts=7, retries=2, commitUnknown=1");
        System.out.println(
            "Decisions: SUCCESS=3 REJECTED=1 FAILED_DATA=1");
        System.out.println(
            "Revenue HCM=140.00 HN=20.00");
        System.out.println("Reconciliation: PASS");
    }
}
```

Expected output:

```text
Bug run stopped: next=3, sink=3
Recovered run: next=5, sink=5
Sink attempts=7, retries=2, commitUnknown=1
Decisions: SUCCESS=3 REJECTED=1 FAILED_DATA=1
Revenue HCM=140.00 HN=20.00
Reconciliation: PASS
```

### 8.1. Why Does the Program Not Retry Programming Bugs?

In the first case, `IllegalStateException("Injected programming defect")` occurs before the sink commits offset 3. It is **allowed to propagate**, the run stops, and the checkpoint stays at `nextOffset=3`. If the code caught all `RuntimeException`s and turned them into `FAILED_DATA`, it could unfairly discard record 3 even though the input is completely valid.

Other programming bugs can occur **after** the sink has written, so production must inspect commit status and idempotency before rerunning; do not assume "bug → no side effect".

### 8.2. Why Does Retrying the Sink Not Double Revenue?

The sink is keyed by the logical identity of **source offset within one simulated partition**. When committing offset 4, it stores the decision and intentionally throws `CommitOutcomeUnknown`. The consumer has not acked, so it retries the same decision. Next time, `sink.commit` finds the exact same decision and no-ops; only after receiving confirmation does the checkpoint advance.

**Real systems:** offset alone is insufficient for business deduplication across partitions. You need a `(sourceId,partitionId,offset)` namespace for source operations, plus `(tenantId,eventId,revision)` when logic requires event-level uniqueness. An idempotent sink must also compare payload/version or apply conflict resolution, rather than only storing `seenId`.

### 8.3. Why Is FAILED_DATA Still Acked in the Demo?

The `FAILED_DATA/BAD_AMOUNT` decision is written to the **same simulated sink**, modeling a durable decision/quarantine store. Once the sink confirms, the record has a policy-compliant terminal outcome so the checkpoint can advance.

In production, if the DLQ is down and the invalid record has not been stored anywhere recoverable, **do not ack** merely because parsing failed. You need durable quarantine or an explicitly approved loss policy.

### 8.4. Limitations Not to Forget

- The program simulates every step in RAM; there is no real broker, durable disk, networking, or transactions.
- `Sink.commit` is synchronous, whereas real RPCs can lose connectivity both before and after commit.
- The retry loop **does not sleep** so the simulation remains deterministic; production must include backoff, jitter, timeouts, cancellation, rate limits, and processing budgets.
- `RawEvent` is read from a `List` with contiguous offsets 0..4; there is no multi-partitioning or opaque checkpoint cursor.
- The model has only one terminal outcome per input, without simulating multi-row fan-out/joins, sliding windows, or corrections.
- `HashMap` is not thread-safe for sharing across multiple workers; this is a sequential demo. For concurrent sinks, rely on transactions/unique constraints or appropriate atomic protocols.
- `Decision` does not store rule/schema versions; real systems need such metadata to reproduce errors and determine whether old decisions remain valid when policies change.
- `Retry budget exhausted` currently fails **the run**; it is not automatically converted into a `FAILED_DATA` record.
- No Content QA/code execution was performed during authoring. The example is illustrative and must still be tested in an appropriate environment during verification.

## 9. Java Exception Handling: Catch at the Right Layer, Preserve Cause

A common design is to have parsers/validators convert **expected input errors** into typed result values, while letting code-invariant errors cross exception boundaries.

Example Java 17 result type:

```java
sealed interface ParseResult
    permits Parsed, InvalidData {}

record Parsed(BigDecimal amount)
    implements ParseResult {}

record InvalidData(String reason)
    implements ParseResult {}

static ParseResult parseAmount(String raw) {
    if (raw == null
            || !raw.matches("[0-9]+(\\.[0-9]{1,2})?")) {
        return new InvalidData("BAD_AMOUNT");
    }
    return new Parsed(new BigDecimal(raw));
}
```

This is an **illustrative snippet** that must be placed inside a class with `java.math.BigDecimal` imported when run standalone. Using a dedicated type avoids using `null` or exceptions to represent every business rejection case.

### Do Not Catch `Throwable` or `Error` Indiscriminately

Serious errors such as `OutOfMemoryError` may leave the JVM unable to continue reliably. Never use `catch (Throwable)` to report a record data error and still ack it. Similarly, do not swallow `InterruptedException` in tasks undergoing shutdown; respect cancellation and restore the interrupt flag where appropriate.

If a blocking API throws `InterruptedException`:

```java
try {
    future.get();
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    // Stop accepting new work, keep checkpoint safe.
    throw interrupted;
}
```

The snippet assumes `future` is an already-declared `Future`. `interrupt` does not guarantee that side effects of a remote request have rolled back; production needs fencing/idempotency to handle late callbacks.

### Preserve Cause Chain and Reason Code

When wrapping errors, preserve the root cause:

```java
throw new IllegalStateException(
    "Cannot load reference snapshot version=" + version,
    original
);
```

In this snippet, `version` and `original` are context variables. Do not replace them with an empty message or drop the stack trace. Also do not use `original.getMessage()` as a high-stability reason code: messages may vary by driver, locale, or contain sensitive data.

## 10. Proper Retry: Budget, Backoff, Jitter, and Side-Effect Classification

Sensible retries require knowing **whether an action is safe to retry**.

### Retry Budget

Parameters to define:

| Parameter | Meaning |
| --- | --- |
| `maxAttempts` | Total executions; whether the first attempt is included must be stated explicitly |
| `initialBackoff` | Wait duration after the first failure |
| `maxBackoff` | Maximum wait cap |
| `jitter` | Prevents multiple workers from retrying simultaneously |
| `overallDeadline` | Deadline for the entire record/operation |
| `retryableCodes` | Error codes from dependencies that may be retried |
| `circuitBreakerThreshold` | Threshold to pause/fail-fast when a dependency is broken |
| `maxInFlight` | Cap on pending requests to avoid overload |
| `idempotencyKey` | Operation identity when repeated application is possible |
| `checkpointPolicy` | Source position advances only after durable outcomes |

An illustrative backoff formula:

\[
d_n = \min(d_{\max},\ d_0\cdot 2^{n-1}) + \text{jitter}_n.
\]

This is not an exact latency promise; jitter and deadlines must be bounded so they do not exceed the budget. Do not put unbounded `Thread.sleep` inside consumer threads causing consumer groups to lose partition ownership.

### Retriable Does Not Mean Idempotent

A DB timeout allows retrying the connection, yet whether the server-side **write** committed remains unknown. If the write is `total += amount`, retrying can add twice. Use an operation ID and idempotent transactions/upserts or reconcile before acking.

An HTTP API returning 429 can usually be retried per `Retry-After` if the contract allows. An API returning `400` for invalid data usually cannot be fixed by retrying the same payload; if `400` occurred because the client built the request wrong, the root cause may be a bug.

### Circuit Breakers and Backpressure

When many workers retry 1,000 times together, an infrastructure outage can turn into a **retry storm**. Combine:

- A circuit breaker stopping calls to an unhealthy dependency for an observation window.
- Bounded queues/in-flight limits to cap pending records.
- Temporarily pausing the source when downstream falls behind.
- Returning accepted only when the source has a contract-compliant storage/recovery path.
- Grouping alerts by incident ID rather than firing millions of independent alerts.

**Backpressure preserves data accountability**, whereas retry addresses transient failures of an operation. The two mechanisms are related but do not replace each other.

## 11. A Sink Error Can Differ Entirely from a Parser Error

Consider three errors:

```text
Parser:
  NumberFormatException when processing raw.amountText="oops"

Business stage:
  IllegalStateException("count invariant violated")

Sink:
  TimeoutException when committing transaction
```

At the parser, if the format is contract-defined and the raw input genuinely violates it, mapping to `FAILED_DATA/BAD_AMOUNT` is reasonable. At the business stage, a violated invariant may be a bug requiring halting and investigation. At the sink, a timeout **cannot tell** whether the commit occurred, requiring `COMMIT_UNKNOWN` and a safe protocol.

Using a catch-all wrapper:

```java
try {
    processEverything(record);
} catch (Exception any) {
    log.warn("Bad record", any);
    acknowledge(record);
}
```

is a **dangerous anti-pattern**: it hides bugs, loses data on infrastructure failures, and confuses acking with successful processing.

### Recommended Classification Boundaries

1. **Parse/validation boundary:** return `Result<Valid,DataProblem>` with a clear reason.
2. **Business decision boundary:** return `SUCCESS/REJECTED` or an intentional violation; do not use exceptions for normal control flow.
3. **Internal invariant boundary:** throw an error with context so the coordinator can halt/recover; do not disguise it as bad data.
4. **External dependency boundary:** map driver/API errors into `TRANSIENT`, `PERSISTENT`, or `COMMIT_UNKNOWN` based on the API contract.
5. **Run coordinator:** decide retry/quarantine/pause/fail and checkpointing; do not let individual helpers ack the source.
6. **Sink publication boundary:** publish results only via transaction/manifest/commit protocols.

## 12. Finite Batch: Single-Record Failure vs. Whole-Job Failure

In batch, an input snapshot and expected record count can be pinned, making reconciliation over a finite scope straightforward.

### A 100-Record Batch

Suppose:

- 90 valid records processed and durably written.
- 5 records violated the data contract and were durably quarantined.
- 3 records were filtered according to policy.
- 2 records remain unprocessed because a database outage halted the job.

At halt time:

\[
100=90+5+3+2.
\]

**The last two records are UNPROCESSED**, not `FAILED_DATA`. The job cannot claim `COMPLETED` if the contract requires processing all 100 records. Likewise, a durably quarantined error record differs from one whose error decision only existed in RAM without durable persistence.

A reconciliation table:

| Group | Count | Durable Decision? |
| --- | ---: | --- |
| SUCCESS | 90 | Yes |
| FAILED_DATA_QUARANTINED | 5 | Yes |
| REJECTED_BY_POLICY | 3 | Yes if required by audit contract |
| UNPROCESSED | 2 | Not yet |
| **Total input snapshot** | **100** | **98 resolved, 2 pending** |

### Can a Job Complete with Error Records?

Yes, if the contract allows e.g. "completed with quarantined data errors" and quality thresholds are defined. The status should be `PUBLISHED_WITH_RECORD_ERRORS` or equivalent, **not** disguised as "all records succeeded".

If the contract demands 100% validity, even 1 data error record can fail the job. That is a **product/quality decision**, not a technical constraint forcing every pipeline to behave identically.

### Staging and Publishing

Batch outputs should be written to separate staging keyed by `runId/attemptId`, validated for input count/output amount/schema, and only then published via an appropriate manifest/transaction. Program or infrastructure failures mid-way must not expose partially written files to readers as final results.

When retrying a chunk, select only one valid attempt for the same source range; never merge two artifacts from the same chunk as two independent revenue portions.

## 13. Streaming: Errors Must Coordinate with Offsets, Checkpoints, and State

Streaming runs unboundedly, so the entire history cannot be reconciled in one shot. Reconcile **by partition + offset range/checkpoint epoch + version**.

Suppose a consumer fetched offsets 100–104:

```text
Offset 100: SUCCESS, sink committed
Offset 101: FAILED_DATA, quarantine committed
Offset 102: INFRA_TRANSIENT, pending retry
Offset 103: SUCCESS, sink committed
Offset 104: SUCCESS, sink committed

Safe nextOffset = 102
```

Even though offset 104 finished, the checkpoint must not "jump" to 105 because 102 lacks a durable decision or equivalent recovery handoff. For parallel processing, compute the **contiguous resolved prefix**, not `maxCompletedOffset+1`.

### Data Errors Can Advance Checkpoints If Quarantine Is Safe

If offset 101 has bad schema and is durably stored in the DLQ, it can serve as a **terminal decision** eligible for acking per policy. If the DLQ suffers an infrastructure failure, offset 101 remains pending for its side output; do not ack just to "unblock" the partition.

### Program Defects in Stateful Operators

Suppose a bug in `Collectors.groupingBy` or state updates doubles window totals. If a new offset was already checkpointed while the state snapshot reflects corrupted state, restarting from the last acked offset will not fix it. You must:

- Find a valid checkpoint/savepoint before the affected point.
- Pin the fixed code/rule/reference version.
- Replay/backfill the source within retention.
- Use upserts/retractions/corrections for any wrongly published sink outputs.
- Reconcile totals by window/key against the input snapshot.

**Checkpointing does not automatically fix a logic bug already written into state.** A technically consistent snapshot can still contain **wrong business results**.

### Watermarks, Late Data, and Timeouts

An event with an old timestamp is not necessarily a "data error". It may be valid yet delayed by backlog, retries, or idle partitions. Classify per contract:

- **ON_TIME:** processed before the window fires.
- **LATE_ACCEPTED:** arrives later within allowed lateness, updating the window.
- **TOO_LATE:** beyond policy, routed to side output/quarantine or dropped with audit.
- **BAD_EVENT_TIME:** unparseable timestamp or outside valid bounds.

Never overwrite event time with processing time to "fix errors"; that breaks window grouping and hides infrastructure lag.

## 14. Distributed Processing: One Symptom Across Many Workers

In distributed processing, an error observed on one worker can affect **the entire stage**:

- Task A fails due to a bad record.
- Task B cannot read the same reference table due to permissions.
- Task C crashes with OOM when a hot key generates excessive state.
- Task D receives a retry of the same source range after the coordinator timed out A.
- An old worker still issues a sink write callback after a new owner has started.

### Classification by Blast Radius

| Scope | When Typical | Coordination Impact |
| --- | --- | --- |
| Record | Malformed JSON, invalid key | Quarantine/reject per contract |
| Key or session | Sequence conflict, inconsistent state | Pause one key/window or fail affected scope |
| Partition/chunk | Poison event blocks offset, DB timeout on partition | Retry/reassign from safe checkpoint |
| Task/worker | OOM, JVM crash, connection pool failure | Restart worker, observe root cause |
| Stage | Shared bug, incompatible schema migration | Fail/pause stage, rollback/fix |
| Job | Cannot publish consistent result | Report FAILED/INCOMPLETE |
| Cluster/dependency | Broker/database unavailable | Circuit breaker, backpressure, incident |

**A single-record data error does not inherently fail the whole cluster**, if the contract permits record isolation. However, **a shared code bug** can impact all workers even if it initially appears only on one partition containing rare data.

### Attempt ID, Logical Task ID, and Fencing

`(jobId,partition,sourceRange)` can identify a logical unit of contribution. `attemptId` identifies the execution attempt; `ownerEpoch`/fencing token identifies who still holds commit authority. If two attempts compute a partial aggregate, the global result must not add both merely because they arrived from different workers.

During retries after infrastructure failures, keep the **logical contribution ID** constant across attempts while tracking attempt IDs for tracing and commit authority. When worker A loses ownership, the sink should reject stale updates from A if required by the protocol.

### OOM: Infrastructure or Bug?

OOM is a **memory exhaustion symptom**, not always from a single root cause. It can result from:

- Unbounded queues under overload.
- `groupingBy` retaining entire `List`s of records instead of summaries.
- Key/window state not cleaning up when watermarks stall.
- Memory leaks from caches lacking TTLs.
- Extreme data skew / hot keys.
- Deployment RAM limits set too low for valid workloads.

Analyze heap/state/queues/backpressure rather than silently dropping large records or endlessly raising memory limits to "cure" a leak bug.

## 15. Pre-Commit vs. Post-Commit Infrastructure Failures: Different Semantics

A DB write has at least three observable outcomes:

| Client Observation | What Can Be Known | Rule |
| --- | --- | --- |
| Request not sent / failed before receiver could process, with API evidence | No side effect from that attempt | May retry if action and ownership remain valid |
| Server confirms commit success | Effect is durable per DB contract | May checkpoint corresponding progress |
| Timeout/disconnect after request sent | **May have committed or not** | `COMMIT_UNKNOWN`, query status or idempotent retry |

Do not treat every `SocketTimeoutException` as "retry guaranteed uncommitted". A timeout on a **read-only lookup** differs from a timeout on a **write transaction**. Record the operation ID and distinguish request protocols.

### Outbox and Inbox

When the DB and broker are separate systems, **transactional outbox** can be used: write the business mutation and an outbox row in the same DB transaction. A publisher relays the outbox to the broker; the consumer uses an idempotent inbox/operation key for retries. Outbox narrows inconsistency windows, though **it does not automatically create end-to-end exactly-once** across all external services.

### Source Retention Exhaustion

If source retention has already deleted offsets needed by an older checkpoint, you cannot silently `seek latest` and claim completeness. That is a data-loss/source-gap condition requiring **restore, backfill, or raising a BLOCKER**, depending on the contract. An operational issue has turned into data-loss risk if no recovery source exists.

## 16. State and Time Windows: Recovery Must Preserve Consistency

An operator aggregating revenue by `(region,windowStart)` maintains accumulators, dedup IDs, event-time progress, and watermarks. On failure:

1. Source offsets and state snapshots must correspond to **the same checkpoint**.
2. If an event incremented state but the offset rolled back, replay needs dedup/transactions or state restoration prior to the event.
3. If the offset advanced while the state snapshot lacks the event, restarts will lose that contribution.
4. If window version 1 was published and a late correction produces version 2, the sink must **upsert/retract**, not sum two snapshots.
5. TTLs for dedup/window state must cover the replay horizon and allowed lateness; expiring too early lets duplicates slip through.

### Difference Between Data Errors and Late Events

A syntactically invalid timestamp is a data error. A valid timestamp belonging to an older window that arrives later due to infrastructure lag or idleness is a **policy-governed late event**. It does not automatically become corrupted data.

With idle partitions, the combined watermark may stall; if marked idle, the watermark advances and windows fire. When the partition resumes, old events may need corrections, side outputs, or policy-compliant drops. Do not alter window boundaries after restarts to avoid handling lateness.

## 17. Reason Codes, Logs, and Metrics: Separating by Root Cause and State

An error-decision schema should include at minimum:

| Field | Purpose |
| --- | --- |
| `sourceId, partitionId, offset` or file/row/cursor | Locate source record |
| `tenantId,eventId,revision` | Business identity and conflict detection |
| `runId,logicalTaskId,attemptId,ownerEpoch` | Distinguish logical work from attempt |
| `phase` | `PARSE`, `VALIDATE`, `JOIN`, `STATE`, `SINK`, `CHECKPOINT` |
| `errorCategory` | `DATA`, `PROGRAM`, `INFRA`, `UNKNOWN` |
| `reasonCode` | Stable code such as `BAD_AMOUNT`, `DB_TIMEOUT` |
| `disposition` | `REJECTED`, `FAILED_DATA`, `RETRY_PENDING`, `FAILED_JOB`… |
| `retryable` and `attemptNumber` | Bounded orchestration decisions |
| `eventTime,processedAt` | Distinguish source time from processing time |
| `schemaVersion,ruleVersion,referenceVersion` | Reproduce/compare results |
| `sinkOperationId,commitStatus` | Distinguish durable write from commit unknown |
| `checkpointEpoch,checkpointNext` | Resumable position |
| `payloadHash/originalPointer` | Lookup source and detect payload conflicts |

Not every error has an `eventId`: broken JSON may fail before parsing the ID. Use source position and fingerprint/raw reference sufficient for verification.

### Metrics to Track

| Metric | Meaning |
| --- | --- |
| `input_fetched_attempts_total` | Fetch count, may increase on replay |
| `logical_input_unique_total` | Logical records by identity and scope |
| `data_errors_total{reason}` | Data-error decisions by reason |
| `business_rejected_total{reason}` | Valid business rejections |
| `program_defects_total{stage}` | Invariant/program defects |
| `infra_failures_total{dependency,code}` | Dependency incidents |
| `retry_attempts_total` | Retry attempts, may exceed logical events |
| `retry_exhausted_total` | Operations exhausting budget |
| `commit_unknown_total` | Uncertain commit responses |
| `quarantine_committed_total` | Error records durably persisted in side output |
| `sink_committed_unique_total` | Unique committed contributions/decisions |
| `checkpoint_lag` | Unconfirmed source progress gap |
| `in_flight_count`, `queue_depth` | Pending/active work |
| `backpressure_wait_seconds` | Time downstream stalls upstream |
| `window_state_bytes`, `watermark_lag` | State pressure / event-time progress |
| `replay_total`, `dedup_hit_total` | Post-error recovery behavior |
| `publication_reconciliation_gap` | Difference between expected logical contributions and output |
| `permanent_infra_blocked_count` | Scopes halted due to non-transient failures |

### Avoid Metric Cardinality Explosion

Do not use individual `eventId`s, raw payloads, stack traces, or SQL error messages as time-series metric **labels**. Keep details in access-controlled traces/logs with bounded retention, while metrics use stable category/stage/reason labels.

### One Record Can Be Retried Multiple Times

If an event hits two DB errors before committing successfully:

- `infra_failures_total` increments by 2.
- `retry_attempts_total` may increment by 2.
- `sink_committed_unique_total` increments by 1.
- `FAILED_DATA` increments by 0.

Do not sum attempt counters and unique counters as if they were mutually exclusive partitions of the same dataset.

## 18. Stage-by-Stage Reconciliation Invariants

### Invariant 1 — Every Logical Record Has a Clear Work Status

For a finite snapshot, partitioned into non-overlapping sets:

\[
N_{\mathrm{expected}} =
N_{\mathrm{terminal\ resolved}}+
N_{\mathrm{pending/unprocessed}}.
\]

Among records with terminal decisions allowed by policy:

\[
N_{\mathrm{terminal\ resolved}}
=N_{\mathrm{success}}+
N_{\mathrm{rejected}}+
N_{\mathrm{failedDataQuarantined}}+
N_{\mathrm{otherExplicitTerminal}}.
\]

Choose the right **scope and unit**: do not use `sourceFetchedAttempts` as `N_expected` when replays occur, and do not use post-grouping output rows as the logical input count.

### Invariant 2 — Ack Never Exceeds Durable Outcomes

A per-partition prefix checkpoint may advance only past records with contract-eligible durable effects/decisions. Infrastructure-retry tasks still block the checkpoint; a failing DLQ prevents `FAILED_DATA` from becoming durably terminal.

### Invariant 3 — Retries Do Not Change Business Results

With the same logical contribution ID and rule/reference version, crash replay must not double revenue or create two final result copies. Reprocessing may happen multiple times, provided the sink enforces proper transactional/idempotent semantics.

### Invariant 4 — Valid Data Never Becomes a Data Error Because a Dependency Is Down

If an exchange rate cannot be fetched due to DB timeout, classify it as **lookup unavailable/infra** or pending, never fabricating `UNKNOWN_CURRENCY` just because the lookup returned nothing. That is the difference between a valid *not found* response and a *failed query*.

### Invariant 5 — Program Defects Are Not Auto-Quarantined as Source Errors

A violated invariant requires halting/investigating at the proper scope. If a process tries to "keep going" after corrupting results without a repair protocol, the new checkpoint can lock in broken business state.

### Invariant 6 — Published Output Must Reconcile

For aggregation by `(region,currency,window)` where each logical sale contributes once:

\[
\sum_{\text{published groups, currency=c}}\mathrm{amountTotal}
=\sum_{\text{accepted contributions, currency=c}}\mathrm{amount}.
\]

If an event fans out across multiple windows or a revision replaces an old contribution, redefine the contribution set according to window/correction policy before comparing.

## 19. Anti-Patterns That Lose or Duplicate Data

| Anti-Pattern | Why It Is Wrong | Replacement |
| --- | --- | --- |
| `catch(Exception) → log + ack` | Hides bugs/infra issues, drops uncommitted records | Catch by boundary, explicit states |
| Infinite retry on `BAD_AMOUNT` | Cannot fix bad data | Durable quarantine/repair |
| Infinite retry on `permission denied` | Persistent issue won't self-heal | Fail/pause and fix permissions |
| Commit offset right after `poll` | Skips unprocessed messages on crash | Commit contiguous durable-effect prefix |
| `sendAsync` then increment `published` | Sink hasn't confirmed yet | Wait for commit protocol |
| Write DB timeout then re-call `ADD` | Can double-count | Operation ID, reconcile/idempotency |
| DLQ fails yet ack bad record | Loses record trace | Hold offset or fail-safe per contract |
| Catch `NullPointerException` as `INVALID_INPUT` | Hides bugs/missing invariants | Fix validation/invariants, monitor |
| Treat `CANCELLED` as data corruption | Distorts data quality metrics | `REJECTED_BY_POLICY` |
| Let bugs in accumulators pass through | May publish wrong reports | Fail-fast, direct oracle, replay |
| Default missing values to 0 without policy | Fabricates revenue | Reason/repair, do not guess |
| Dedup only in in-memory `HashSet` | Restarts forget IDs, replay duplicates | Durable state, transactions/retention |
| Checkpoint without snapshotting keyed state | Offset/state skew causes loss/duplication | Consistent checkpoint |
| Use `maxCompletedOffset` in parallel processing | Skips unprocessed holes | Contiguous ack prefix |
| Mix retry attempts into input counts | Breaks reconciliation | Separate logical records from attempts |
| Treat all late events as bad data | Drops valid delayed data | Event-time lateness policy |
| Add more workers when DB is overloaded | Worsens retry storms/backpressure | Measure bottlenecks/limit in-flight |
| Delete staging after crash before checking commit | Can lose recoverable outputs | Check commit status and cleanup scope |
| Merge same partial from two attempts | Double-counts partial aggregate | Logical contribution ID/fencing |
| Treat happy-path tests as sufficient | Bugs appear only on crashes | Boundary fault injection |

## 20. Testing Error Classification and Recovery

Critical tests must actively inject faults and check **final outcomes**, not merely assert that an exception was thrown.

| Test | Setup | Expected Outcome |
| --- | --- | --- |
| Malformed JSON | Unclosed brace | `FAILED_DATA/MALFORMED_JSON` or batch fail per policy |
| Bad amount | `"oops"` | `FAILED_DATA/BAD_AMOUNT`, no hot retry |
| Filtered status | Valid `CANCELLED` | `REJECTED/NOT_PAID`, excluded from revenue |
| Truly missing reference | Lookup succeeds, key absent | Clear `UNMATCHED`/data error per policy |
| Reference service timeout | Lookup cannot complete | `INFRA_TRANSIENT`, not marked missing |
| Transform bug | Inject invariant failure | Halt run/partition, do not ack past |
| Parallel Stream race | Shared mutable accumulator | Test detects nondeterministic results |
| Disk quota full | Spill write fails | Backpressure/pause/fail, no silent drop |
| Permission denied | Sink returns auth error | Do not hot-retry forever; alert |
| HTTP 429 | API returns retry-after | Proper rate-limit/backoff |
| Network reset on read-only lookup | No side effects | Safe retry within budget |
| Sink commit timeout | Write may have occurred | `COMMIT_UNKNOWN`, reconcile/idempotent retry |
| Crash before sink | Record computed in RAM | Replay, not pre-acked |
| Crash after sink before ack | Sink committed, source unacked | Replay does not duplicate result |
| DLQ unavailable | Data error record, quarantine fails | Do not ack past error record |
| Retry budget exhausted | Dependency never recovers | Pending/fail run, do not turn into data error |
| Offset hole | 100/102/103 done, 101 pending | Checkpoint does not pass 101 |
| Multiple partitions | p0 fast, p1 failing | Per-partition checkpoints |
| Rebalance while old attempt still runs | Both A/B issue callbacks | Fencing; only one authority commits |
| Source retention expired | Checkpoint points to deleted offset | Restore/backfill or report missing data |
| Batch 100 records, 2 unread | DB disconnect mid-job | `UNPROCESSED=2`, not counted as `FAILED_DATA` |
| Schema change | Field renamed | Classify contract/version properly; don't swallow |
| Bad code after deploy | Same input before/after version | Rollback/fix + replay oracle |
| Window late event | Old event arrives after watermark | Late update/quarantine per policy |
| Correction | New revision changes region/amount | Retract old/add new, no doubling |
| All-idle source | No events yet, not EOF | Do not falsely declare finite completion |
| Concurrent shutdown | Failure during drain/commit | Safe checkpoint, in-flight tracked |
| Quarantine replay | Fix data then backfill | New version, don't stack on old data |
| Retry storm | Many workers timing out together | Circuit breaker, bounded in-flight |
| Payload conflict | Same ID/version, different amount | Reject conflict or clear resolver |

### Fault Injection at Every Boundary

```text
read -> admission -> parse -> validate -> transform
     -> join -> aggregate/state -> sink stage -> sink commit
     -> checkpoint -> publish/visibility
```

Inject failures **before and after** each step, recover from corresponding source/state/sink, and compare against an **oracle** computed from the same input snapshot and policy. Verify:

- Set of decided logical IDs.
- Counts of terminal/pending/failed/quarantined records.
- Total amounts by currency, region, and window.
- Counts of blocked corrections, replays, and duplicates.
- Job state: PUBLISHED, FAILED, COMMIT_UNKNOWN, or PARTIAL.
- Per-partition checkpoints and ownership authority.
- State size, backlog, and cleanup impact.

Never include uncommitted in-memory results in reconciliation as if they were published data.

## 21. Operations and Investigation: Short Runbook

When a "pipeline ERROR" alert fires:

1. **Identify scope:** runId, source range, partition, offset, worker/attempt, code/rule/reference version.
2. **Locate failing stage:** parser, validation, transformation, state, join, sink, checkpoint, or publish.
3. **Check input/contract:** is there a reason proving bad data, or just an unclassified exception?
4. **Check dependencies:** are broker/DB/reference healthy, or are there 429s, timeouts, permission errors, or disk full?
5. **Check side effects:** did the sink commit; is there an operation ID or is it `COMMIT_UNKNOWN`?
6. **Choose policy:** data quarantine/repair, bug rollback/fix, or infra retry/backoff/pause/escalate.
7. **Preserve progress:** do not commit across pending gaps; checkpoint/state must align.
8. **Recover:** replay by logical source position and version with dedup/idempotency/fencing.
9. **Reconcile:** verify counts/amounts and output version; never declare completion while records remain unprocessed.
10. **Close incident:** root cause, data impact, corrective actions, and regression tests.

A "low revenue" incident can stem from bad data, a calculation bug, or an unpublished sink. The runbook must distinguish all three rather than "restarting the service" and calling it fixed.

## 22. Practice Exercises

A platform processes sales events across three partitions, each record containing:

```text
sourceId, partitionId, offset,
tenantId, eventId, revision,
status, region, currency, amount, eventTime
```

Pipeline stages:

```text
poll broker
  -> parse/schema validation
  -> normalize
  -> dedup/revision
  -> join reference table by event time
  -> filter status PAID
  -> groupBy(region,currency,5-minute-window)
  -> sink upsert/decision ledger
  -> checkpoint
```

During an operational shift:

- p0 has a record `amount="oops"`; the next five records are valid.
- p1 reference lookup times out; simultaneously, a different product code **does not exist** in the confirmed reference snapshot.
- p2 has a worker throwing `NullPointerException` in the correction branch; the input record is completely valid.
- A DB commit for a partial revenue batch times out and it is unclear whether it committed.
- An old worker sends a callback after being rebalanced away.
- The watermark stalls because one partition emits no data; later, late events arrive.
- Both RAM queues and disk spool are nearing quota.

Complete the following:

1. Build a table classifying each situation into **DATA/PROGRAM/INFRA/UNKNOWN or business rejection**, noting evidence to inspect and potential misclassifications.
2. Design reason codes and a decision structure containing source position, event ID, revision, stage, code version, attempt, and commit status.
3. Specify which records can be quarantined, which must remain pending retry, and which require halting the partition/job to fix code.
4. Explain why a lookup timeout must not be turned into `REFERENCE_NOT_FOUND` without a valid answer from the reference store.
5. Design a Java 17 parser returning a typed result for data errors without catching `Exception` across the entire pipeline and acking.
6. Propose bounded exponential backoff, jitter, retry budget, circuit breaker, and in-flight limits for DB/reference calls.
7. Design an operation ID/idempotent sink to recover from `COMMIT_UNKNOWN` without double-counting.
8. Choose the safe checkpoint for p0 if the data-error record has not yet been written to quarantine while subsequent offsets have completed.
9. Design the correction bug fix and backfill to retract old contributions and add new ones to the exact key-window.
10. Specify a watermark/allowed-lateness policy for late events after a partition was idle without mutating source timestamps.
11. Design owner epoch/fencing so late callbacks from an old worker cannot commit once a new owner takes over.
12. Create a reconciliation table for 1,000 logical records covering SUCCESS, REJECTED, FAILED_DATA_QUARANTINED, and UNPROCESSED; explain how it differs from retry attempts.
13. Propose at least 12 fault-injection tests spanning parse, process, join, sink commit, DLQ, checkpoint, rebalance, and publish.
14. Propose metrics and alerts for data quality, bug rate, dependency latency, retry storms, commit unknown, source lag, and state size.
15. Write a short *decision record* comparing three options: dropping error records, stopping the whole job, or quarantining and continuing; state when the contract allows each.

**Completion criteria:** a reviewer can identify **which error category applies based on what evidence, which scope is impacted, which records have durable decisions, which are pending, whether retry/quarantine/fail actions are safe, and how to prove post-recovery revenue is neither lost nor duplicated**.

## Key Takeaways

**Data errors, program defects, and infrastructure failures can manifest as similar exceptions yet demand different responses.** Contract-confirmed data errors typically need rejection/quarantine/repair; program defects require protecting invariants, halting the affected scope, and fixing/replaying; infrastructure failures require separating transient from persistent, using bounded retries or failing/pausing. When sink commit status is unknown, acknowledge `COMMIT_UNKNOWN` and recover via idempotent/reconciliation protocols.

In DATA_PROCESSING, error classification must pair with **decision states, durability, offsets/checkpoints, keyed/window state, late-data policies, ownership/fencing, and reconciliation metrics**. Never equate policy-filtered records with data errors; never turn bugs into "bad input" to skip them; never ack past records lacking durable effects just to make a pipeline look fast. **A trustworthy pipeline does not merely handle the happy path—it explains why errors occurred, which data remains safe, which recovery action fits, and what final results were actually published.**
