# Re-driving Failed Data After Fixing the Root Cause

In **DATA_PROCESSING**, failures do not always come from a "bad" record. A pipeline can stall because a parser lacks support for a new schema, a reference table was not ready, a sink temporarily disconnected, an algorithm mishandled `null`, or a retroactive correction altered earlier outputs. Once the root cause is fixed, the critical question is not merely **"how to rerun?"** but **"which exact records to reprocess, under which rules, from which state, without dropping or duplicating results?"**.

This lesson in the **Errors and Recovery** chapter teaches how to design a **re-drive/replay workflow after root-cause remediation**, spanning blast-radius identification, preserving failed records, selecting reprocessing strategies, idempotency, checkpoints, corrections, reconciliation, and safe publication. Examples use **Java 17, Java Collections, and Stream API** framed across **batch, micro-batch, streaming, joins, grouping/aggregation, and distributed processing**.

**Core principle:** *fixing the root cause only enables records to succeed; it does not automatically recover lost records, undo earlier wrong effects, or make old outputs consistent*. Reprocessing requires **pinned inputs, versioned contracts, explicit processing states, commit boundaries, and reconciliation evidence**.

## 1. End-to-End Scenario: Updating the Parser and Reprocessing Failed Records

An order stream carries monetary values:

| Record | Schema | Amount Content | Meaning |
|---|---|---|---|
| E1 | v1 | `"200.00"` | 200.00 currency units |
| E2 | v1 | `"50.00"` | 50.00 currency units |
| E3 | v2 | `"12500"` | 12,500 *minor units* = 125.00 currency units |
| E4 | v1 | `"not-a-number"` | Corrupted data, amount indeterminable |

The old parser understood only schema v1:

~~~text
Source E1(v1)  -> parse OK     -> sink APPLIED 200.00
Source E2(v1)  -> parse OK     -> sink APPLIED  50.00
Source E3(v2)  -> SCHEMA_UNSUPPORTED -> failed-record store
Source E4(v1)  -> MALFORMED_AMOUNT   -> failed-record store

Safely persisted total: 250.00
Records awaiting reprocessing: E3, E4
~~~

The team ships a parser upgrade supporting schema v2 via **minor units / 100**. Upon deploying the fix:

- **E3** must reprocess through the new parser and contribute **125.00**, bringing the total to **375.00**.
- **E4** still carries payload `not-a-number`: upgrading to parser v2 does not repair bad input. E4 must stay unresolved or receive an authoritative source correction.
- If E1 redelivers on a consumer restart, the sink must **not re-add 200.00**.
- If E3's output actually **wrote to the sink** yet the consumer lost the ACK, re-driving must still prevent double-counting.
- If the earlier 250.00 report already published as `FINAL`, apply **corrections, upserts, or a new report version** rather than silently appending without explanation.

Deploying a parser patch **is not** proof of successful recovery. Recovery is proven only when **all affected records settle**, totals are accurate without duplicates, and source/sink/checkpoint states are safe.

## 2. Distinguishing Retry, Re-drive, Replay, and Recompute

| Activity | Meaning | When Appropriate | Limitations |
|---|---|---|---|
| **Retry** | Re-execute a failed operation, usually with identical logic and input | HTTP 503, brief DB timeout | Cannot fix incompatible parsers or code bugs |
| **Re-drive from failure store/DLQ** | Reprocess records classified as failed | Parser or reference updated | Failure store must retain full raw payload and provenance |
| **Replay from source log** | Re-read a defined range of source positions | Missing DLQ, partition/range-wide failure | Source must still retain logs; risks re-reading succeeded records |
| **Recompute batch/partition** | Re-calculate an entire snapshot/chunk and swap outputs | Non-invertible aggregates, batch-wide dependencies | Requires staging/atomic publish and immutable snapshots |
| **Correction/retraction** | Retract old contributions then add corrected ones | Facts already impacted prior groups/totals | Sink and downstream must understand revisions |
| **Backfill** | Fill missing historical ranges | Late-arriving data or archive recovery | May touch closed states/finalized reports |
| **Compensation** | Execute a new business action offsetting prior side effects | External effects incapable of physical rollback | Does not delete old logs or blindly repeat effects |

**Do not call every action a retry.** A record failing due to unsupported `schemaVersion=2` will fail forever if merely retried against the old parser. Conversely, a 10-second DB glitch does not justify patching code or recomputing an entire month.

### Two Recovery Question Types

1. **Failure before valid output:** apply the record's contribution **once**; selectively re-driving only failed records may suffice.
2. **Wrong output already written:** identify old contributions, how to replace/retract them, and downstream dependencies; merely "running the fixed record again" will not remove stale wrong values.

## 3. Classify Failures Before Choosing Reprocessing

| Failure Type | Example | Root Remediation | Re-drive Policy |
|---|---|---|---|
| **Transient infrastructure** | HTTP 503, dropped DB connection | Restore source/sink, throttle load | Retry with backoff/deadline and idempotency |
| **Schema compatibility** | Payload v2, parser only handles v1 | Add decoder/migration for that version | Re-drive exact `SCHEMA_UNSUPPORTED` subset |
| **Malformed source data** | Price is nonsensical string | Fix upstream, issue correction/new version | Never guess-parse; require valid correction |
| **Reference unavailable** | Missing price in unbootstrapped snapshot | Wait for ref READY or fix reference source | Re-drive once verified snapshot/reference version exists |
| **Business validation** | Negative quantity violating contract | Fix upstream or approve rule adjustment | Quarantine/reprocess under appropriate rule version |
| **Logic bug** | Wrongly multiplied amount by 100 | Fix code, add regression tests, scope impact | Recompute/retract even "succeeded yet wrong" records |
| **State/order corruption** | Applied version 12 before 11 | Restore state, resolve gaps and ordering | Replay from proper checkpoint/snapshot |
| **Unknown sink outcome** | Write succeeded yet response timed out | Verify commit/result ID and idempotency | Safe retry, never double-add |
| **Poison message** | One event always crashes parser | Isolate/quarantine with reason, fix code or data | Never infinitely retry blocking the partition |
| **Non-deterministic external input** | `latest` lookup shifted between runs | Pin snapshots / record provenance | Cannot promise exact reproduction without history |

**Crucially:** exception class alone is insufficient. `IllegalArgumentException` can stem from input data, logic bugs, or schema drift. Rely on **failure stage, input version, error code, repeatability, and business contracts**.

### Never Equate "Permanent" with "Unfixable Forever"

A record may be **permanent for the current parser** yet become processable once a new decoder deploys. Separate failure states into:

- `failureCategory`: known root reason;
- `retryDisposition`: retry immediately, wait on dependency, wait for code fix, wait for data correction, or unprocessable;
- `resolutionStatus`: unresolved, re-driving, committed, re-failed;
- `rootCauseTicket/ruleVersion`: evidence of what changed to justify reprocessing.

## 4. Auditable Lifecycle of a Failed Record

~~~mermaid
flowchart TD
    A[Source record] --> B[Validate / process]
    B -->|Success| S[Commit sink/result]
    S --> C[Advance safe source checkpoint]
    B -->|Failure| F[Classify failure]
    F --> D[Durable failure envelope + reason]
    D --> X{Root cause fixed and eligible?}
    X -->|Not yet| W[WAITING_FOR_FIX]
    X -->|Yes| P[Re-drive planned with version + attempt]
    P --> R[Reprocess isolated/bounded]
    R -->|Still failing| D2[Re-fail with new reason / attempt]
    R -->|Valid| U[Idempotent upsert / correction]
    U --> V[Reconcile + commit resolution]
    V --> Z[RESOLVED with audit trail]
~~~

Some systems write failure envelopes to a DLQ and **commit the source offset** so partitions stay unblocked. This is contract-safe only when **the DLQ write is durable** and records remain retrievable. Other systems hold the source offset uncommitted to retry directly. Both carry distinct trade-offs; choose one explicit ACK protocol.

### Suggested States

| State | Meaning |
|---|---|
| `FAILED_RECORDED` | Raw input and failure durably persisted and locatable |
| `WAITING_FOR_FIX` | Preconditions for re-drive not yet met |
| `READY_FOR_REDRIVE` | Approved rule/code/reference versions and scope ready |
| `CLAIMED/IN_PROGRESS` | Worker holds lease/epoch authority for attempt |
| `REFAILED` | Attempted and failed again; records new cause |
| `RESULT_COMMITTED` | Required output effects safely written |
| `RESOLVED` | Durable resolution status and provenance recorded |
| `MANUAL_REVIEW` | Conflict, risky side effect, or non-automatable case |
| `EXPIRED/UNAVAILABLE` | Payload gone / retention prevents reprocessing |

Never transition to `RESOLVED` merely because a worker **sent** a request. When sink ACKs/commits are uncertain, verify via transaction/result identity before closing.

## 5. Failure Envelopes Must Retain Enough Data to Replay

Minimum error record structure:

~~~json
{
  "failureId": "orders/P2/offset-315/parser-v1",
  "source": {
    "system": "orders-log",
    "topic": "orders",
    "partition": 2,
    "offset": 315,
    "sourceSchemaId": "order-v2"
  },
  "record": {
    "tenantId": "T1",
    "eventId": "E3",
    "payloadLocation": "immutable-archive/object-version-57",
    "payloadSha256": "<real-digest-to-be-filled>"
  },
  "failure": {
    "stage": "parse",
    "category": "SCHEMA_UNSUPPORTED",
    "codeVersion": "parser-v1",
    "attemptNumber": 1,
    "observedAt": "2026-11-29T02:00:00Z"
  },
  "state": "WAITING_FOR_FIX"
}
~~~

Paths/digests/IDs here are **illustrative**, not verified runtime values. Real systems must retain the payload or a **retrievable immutable pointer**, codec/schema version, required timestamps, business keys, source position, and commit state.

### Why Retain the Raw Payload?

If old parser code misread `"12500"` as 12,500 main units instead of 125.00, the wrong normalized DTO already lost original schema/unit semantics. Storing only `"total=12500"` cannot distinguish raw input truth from parser bugs.

For parser-fix re-drives, keep **raw bytes/encoding** or readable source snapshots. You can retain normalized outputs for debugging too, provided you record **which parser version produced them**.

### Useful Provenance Fields

- `tenantId` and stable business/event ID; never mix tenants.
- Source ID, partition/offset, or file + object version + row locator.
- Schema ID, raw content digest, codec/charset.
- Failure stage and structured error code; sanitized stack trace.
- Code/rule/config/reference versions from the failing run.
- Attempt count, first/last failure timestamps, and retry budget.
- ACK/DLQ commit policy, current state, and remediation version.
- Parent/source event linkage for corrections/replacements.
- Output result key/revision and commit receipt upon resolution.

**Never dump passwords, tokens, sensitive payloads, or full customer PII into exception logs, metric labels, or uncontrolled DLQs.** DLQs often hold unvalidated strange inputs, requiring strict ACLs, size caps, schemas, retention, and encryption.

## 6. Failure Stores and DLQs Need Durable Contracts Too

One architecture:

~~~text
Source partition -> Parse / transform
                      |
          +-----------+--------------+
          |                          |
       Success                    Failure
          |                          |
       Main sink                 Durable DLQ
          |                          |
          +------ source ACK/checkpoint (per protocol)
~~~

Two common strategies:

**Hold record at source:** while unresolved, never commit progress past the failing record. Pro: source already holds the payload; con: a poison record blocks the partition, builds lag, and risks source retention expiry.

**Route record to DLQ:** durably persist the bad payload and provenance, and **only after durable DLQ commit** advance the source checkpoint per protocol. Pro: main path stays unblocked; con: requires managing a second data path and reconciling every record's fate.

### When Writing to the DLQ Fails

Never treat the record as handled and commit the source offset when DLQ writes fail, unless **another durable store** took ownership. Policies must specify: block/retry with backoff, fail partition, or safe staging.

### DLQ Does Not Mean Dropping Data

`main_processed` can be lower than `source_read` due to legitimate DLQ routing. Report:

~~~text
sourceUniqueRecords
  = mainCommitted
  + durableUnresolvedFailures
  + otherResolvedRoutes (per contract, non-overlapping)
~~~

When a DLQ record re-drives and commits to the main sink, **move its classification** from unresolved to resolved rather than counting both as independent records.

## 7. Selecting the Exact Subset to Reprocess

A re-drive needs an **input manifest** pinning the failure set, e.g.:

~~~yaml
redriveRunId: redrive-parser-v2-2026-11-29-01
sourceFailureStoreSnapshot: failed-orders-snapshot-007
selection:
  failureStage: parse
  failureCategory: SCHEMA_UNSUPPORTED
  priorCodeVersion: parser-v1
  schemaIds: [order-v2]
  originalSourceRange:
    topic: orders
    partition: 2
    startOffset: 300
    endNextOffset: 340
expectedFailureIds:
  - orders/P2/offset-315/parser-v1
  - orders/P2/offset-322/parser-v1
remediation:
  codeVersion: parser-v2
  ruleVersion: order-processing-v4
  schemaDecoder: order-v2-decoder-v2
destination:
  mode: idempotent-upsert
  resultNamespace: sales-current
  simulationFirst: true
~~~

This is an **illustrative example**, not an existing manifest. `expectedFailureIds` must be pinned from a snapshot; querying "all latest errors" dynamically mid-run shifts scope across workers and breaks reconciliation.

### When the Blast Radius Exceeds the DLQ

If a bug caused the system to **write wrong outputs without throwing exceptions**, those records **never entered the DLQ**. Re-driving only the DLQ misses them.

For instance, old code applied `amount * 100` to every v2 payload and succeeded. Locate **all affected facts in the source range/snapshot**, trace their output keys, and recompute/retract. Zero DLQ entries never proves zero corrupted numbers.

## 8. Match Recovery Strategy to Blast Radius

| Situation | Appropriate Strategy | Preconditions |
|---|---|---|
| Few records failed parsing; other outputs right | Re-drive **only failures** | Idempotent sink keys, no missing state dependencies |
| Batch file failed before writing output | Retry chunk from immutable source | Stable chunk/attempt IDs, isolated staging |
| Global aggregate published wrong numbers | Recompute entire partition/report | Versioned outputs / atomic swaps or retractions |
| Stateful stream version gap | Replay from valid checkpoint/state | Never apply deltas out of order |
| Missing reference became available | Re-drive pending facts per event-time policy | Pin history/ref versions and correction horizons |
| CDC bootstrap missed update range | Rebuild reference snapshot + log handoff; replay affected facts | Source snapshots/logs or archives intact |
| API timeout with uncertain side effect | Verify idempotency/result status before retrying | Never blindly resend risky mutations |
| Event already emitted wrong output | Update/retract by result revision | Downstream handles corrections |
| Raw input lost / retention expired | Report `REPLAY_UNAVAILABLE`; approved source backfill if any | Never fabricate payloads from totals |

### When Should You Not Re-drive Record by Record?

When outputs depend on **multi-event order** (state deltas, sessionization), **entire windows/datasets** (medians, exact distincts, global sorts), or a broken reference affecting **whole batches**, re-driving isolated failed records fails. Rebuild state or recompute the entire **affected output unit**.

## 9. Verify the Root-Cause Fix Before Launching Re-drive

Do not trigger reprocessing the instant a PR merges. A qualified remediation needs proof:

1. **Clear root cause:** parser/schema, source, reference, sink, race, rule, or policy?
2. **Quantified scope:** how many failures, wrongly written records, partitions/time ranges, and tenants?
3. **Immutably versioned fix:** code artifact digest, rule/config version, decoder version, and source correction version.
4. **Regression tests:** old broken inputs pass; old valid inputs stay unchanged; other invalid inputs still reject properly.
5. **Idempotency:** re-driving the same logical event twice leaves totals unchanged.
6. **Re-failure policy:** records cleared of the old error that hit a new error return cleanly to the failure store.
7. **Dry run / canary:** run a small slice in staging and diff counts/outputs before scaling up.
8. **Runbook and rollback:** if re-failures or diffs spike, how to pause intake and restore safe state?

**Never flip the schema-v2 parser into "turn unparseable strings into 0" just to empty the DLQ.** High success percentages are worthless when monetary figures are fake.

## 10. Which Versions Run During Reprocessing?

During recovery, at least two semantic choices exist:

| Goal | Source/Rule/Reference Versions to Use |
|---|---|
| **Reproduce finalized results** | Input snapshot + rule/ref/code **as originally pinned**, if available and valid |
| **Fix parser/code bug** | Original raw input + fixed parser/code; keep comparable rules intact |
| **Apply new business policy** | Input + intentionally updated rule version, yielding new output/restatement |
| **Backfill late-arriving reference** | Old facts + valid-time/historical reference per policy |
| **Repair source data** | Identified/versioned correction facts without mutating original raw bytes |
| **Recover from sink outage** | Same output/result identity and commit protocol; no need to alter unchanged logic |

Bumping code versions to fix a parser **does not automatically permit applying today's business rules** to historical records. If newer rules drop previously eligible orders, reports shift outside remediation scope. Re-drive manifests must **pin versions of every critical dependency**.

### Example of Unintended Rule Drift

Originally, filtering required `amount >= 100`. Parser v1 failed on schema v2. By the time the parser fix ships, production rules changed to `amount >= 150`. Running `E3=125` under "latest config" filters E3 out even though the goal was **recovering parser gaps** under the old rule. Explicitly choose between running **the old rule** or issuing an approved **restatement under the new rule**—never depend accidentally on deployment timing.

## 11. Java 17: Demonstrating Post-Fix Re-drive Without Double-Counting

The program below builds a small pipeline using **Java Collections and Stream API**. It captures failing records in a raw-preserving envelope, re-drives after enabling decoder v2, and applies **at most one contribution per `(tenantId,eventId)`** to the logical sink. It also replays E1 to demonstrate idempotency.

Declared assumptions:

- Schema v1 encodes decimal strings in **major currency units**; schema v2 encodes integer **minor units**.
- Amounts are non-negative with at most two decimal places per sample contract.
- A logical event `(tenantId,eventId)` is **immutable**; matching ID with differing amount is a conflict, not a valid correction.
- Events represent independent contributions; no ordered state updates or refunds/retractions.
- All Maps/Lists live **strictly in one JVM's RAM**; the demo **does not** implement brokers, durable DLQs, checkpoints, transactions, or multi-worker concurrency safety.

Save as `RedriveAfterFixDemo.java`:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Stream;

public final class RedriveAfterFixDemo {

    record SourcePosition(String topic, int partition, long offset) {
        SourcePosition {
            Objects.requireNonNull(topic, "topic");
            if (topic.isBlank() || partition < 0 || offset < 0) {
                throw new IllegalArgumentException("Invalid position");
            }
        }
    }

    record RawEvent(
            SourcePosition source, String tenantId,
            String eventId, int schemaVersion, String encodedAmount) {
        RawEvent {
            Objects.requireNonNull(source, "source");
            Objects.requireNonNull(tenantId, "tenantId");
            Objects.requireNonNull(eventId, "eventId");
            Objects.requireNonNull(encodedAmount, "encodedAmount");
            if (tenantId.isBlank() || eventId.isBlank()) {
                throw new IllegalArgumentException("Missing event identity");
            }
        }
    }

    record EventKey(String tenantId, String eventId) {}

    record ParsedEvent(EventKey key, BigDecimal amount) {}

    record FailedEnvelope(
            String failureId, RawEvent original,
            String failureCode, String parserVersion) {}

    static final class ProcessingFailure extends RuntimeException {
        final String code;

        ProcessingFailure(String code) {
            super(code);
            this.code = code;
        }
    }

    static final class Parser {
        final boolean supportsV2;

        Parser(boolean supportsV2) {
            this.supportsV2 = supportsV2;
        }

        String version() {
            return supportsV2 ? "parser-v2" : "parser-v1";
        }

        ParsedEvent parse(RawEvent raw) {
            if (raw.schemaVersion() == 2 && !supportsV2) {
                throw new ProcessingFailure("SCHEMA_UNSUPPORTED");
            }

            try {
                BigDecimal amount = switch (raw.schemaVersion()) {
                    case 1 -> new BigDecimal(raw.encodedAmount());
                    case 2 -> BigDecimal.valueOf(
                            Long.parseLong(raw.encodedAmount()), 2);
                    default -> throw new ProcessingFailure(
                            "SCHEMA_UNSUPPORTED");
                };

                if (amount.signum() < 0) {
                    throw new ProcessingFailure("NEGATIVE_AMOUNT");
                }

                // Never round arbitrarily when precision exceeds scale.
                amount = amount.setScale(
                        2, RoundingMode.UNNECESSARY);

                return new ParsedEvent(
                        new EventKey(raw.tenantId(), raw.eventId()),
                        amount);
            } catch (NumberFormatException | ArithmeticException e) {
                throw new ProcessingFailure("MALFORMED_AMOUNT");
            }
        }
    }

    static final class IdempotentSink {
        private final Map<EventKey, BigDecimal> applied =
                new HashMap<>();

        // Models single-application effect strictly in RAM.
        String apply(ParsedEvent event) {
            BigDecimal previous = applied.putIfAbsent(
                    event.key(), event.amount());

            if (previous == null) {
                return "APPLIED";
            }
            if (previous.compareTo(event.amount()) == 0) {
                return "ALREADY_APPLIED";
            }
            throw new IllegalStateException(
                    "CONFLICT_SAME_EVENT_ID: " + event.key());
        }

        BigDecimal total() {
            return applied.values().stream()
                    .reduce(new BigDecimal("0.00"), BigDecimal::add);
        }

        int committedEvents() {
            return applied.size();
        }
    }

    static FailedEnvelope handle(
            RawEvent raw, Parser parser, IdempotentSink sink) {
        try {
            ParsedEvent parsed = parser.parse(raw);
            String result = sink.apply(parsed);
            System.out.println(
                    raw.eventId() + " " + result
                    + " amount=" + parsed.amount());
            return null;
        } catch (ProcessingFailure failure) {
            System.out.println(
                    raw.eventId() + " FAILED " + failure.code);
            SourcePosition p = raw.source();
            String failureId = p.topic() + "/" + p.partition()
                    + "/" + p.offset() + "/" + parser.version();
            return new FailedEnvelope(
                    failureId, raw, failure.code, parser.version());
        }
    }

    public static void main(String[] args) {
        SourcePosition p1 = new SourcePosition("orders", 0, 10);
        SourcePosition p2 = new SourcePosition("orders", 0, 11);
        SourcePosition p3 = new SourcePosition("orders", 0, 12);
        SourcePosition p4 = new SourcePosition("orders", 0, 13);

        List<RawEvent> source = List.of(
                new RawEvent(p1, "T1", "E1", 1, "200.00"),
                new RawEvent(p2, "T1", "E2", 1, "50.00"),
                new RawEvent(p3, "T1", "E3", 2, "12500"),
                new RawEvent(p4, "T1", "E4", 1, "not-a-number"));

        IdempotentSink sink = new IdempotentSink();
        Parser oldParser = new Parser(false);
        List<FailedEnvelope> durableInRealSystem =
                new ArrayList<>();

        for (RawEvent raw : source) {
            FailedEnvelope failure = handle(raw, oldParser, sink);
            if (failure != null) {
                durableInRealSystem.add(failure);
            }
        }

        System.out.println("BEFORE_FIX_TOTAL=" + sink.total());
        System.out.println(
                "FAILED_COUNT=" + durableInRealSystem.size());

        Parser fixedParser = new Parser(true);

        // Simulate replay of an already-succeeded event.
        handle(source.get(0), fixedParser, sink);

        List<FailedEnvelope> unresolved = new ArrayList<>();
        for (FailedEnvelope failed : durableInRealSystem) {
            FailedEnvelope again = handle(
                    failed.original(), fixedParser, sink);
            if (again != null) {
                unresolved.add(again);
            }
        }

        System.out.println("AFTER_FIX_TOTAL=" + sink.total());
        System.out.println(
                "COMMITTED_EVENTS=" + sink.committedEvents());
        System.out.println("UNRESOLVED_COUNT=" + unresolved.size());
    }
}
~~~

Expected output lines:

~~~text
E1 APPLIED amount=200.00
E2 APPLIED amount=50.00
E3 FAILED SCHEMA_UNSUPPORTED
E4 FAILED MALFORMED_AMOUNT
BEFORE_FIX_TOTAL=250.00
FAILED_COUNT=2
E1 ALREADY_APPLIED amount=200.00
E3 APPLIED amount=125.00
E4 FAILED MALFORMED_AMOUNT
AFTER_FIX_TOTAL=375.00
COMMITTED_EVENTS=3
UNRESOLVED_COUNT=1
~~~

**Key points to understand properly:**

1. E3 succeeds once parser v2 supports the new schema; E4 stays failed because **the raw input itself is invalid**.
2. E1 replays yet `putIfAbsent` suppresses the logical duplicate inside the Map, avoiding adding 200.00 again.
3. `Stream.reduce` sums **current values** per event key rather than summing every attempt.
4. Same ID with differing amount throws conflict; production needs correction events/versions rather than silently picking the later one.
5. `HashMap` is unsafe for concurrent multi-threaded writes; databases with unique constraints/transactions/conditional upserts or single state owners are proper production mechanisms.
6. `FailedEnvelope` models saving raw event + reason; `ArrayList` is not durable. The variable name `durableInRealSystem` reminds us real systems require a failure store—**never claiming List is durable**.
7. No atomic protocol links sink, DLQ, and broker offsets. Do not call this an end-to-end exactly-once implementation.
8. If re-drive crashes after `sink.apply` yet before marking `RESOLVED`, the next run must inspect result keys and accept `ALREADY_APPLIED` as a valid resolution path **after verifying the output matches**.
9. The demo has no automated project test suite; it is an educational standalone Java 17 sample.

## 12. A Patch Can Fix the Parser Yet Alter Filtering Rules

Returning to `E3=125.00`:

~~~text
Original rule: accept only amount >= 100.00
Parser v1: unsupported schema v2 -> E3 FAILED

Parser v2: decodes E3 as 125.00
Current prod rule: accept only amount >= 150.00
~~~

Running blindly with "latest" code/config turns E3 from a schema failure into **FILTERED**, contributing 0 instead of 125.00. That may be intentional for a full restatement, yet **is not equivalent** to fixing the parser to finish the run under the original rules.

A re-drive plan must pin:

- **Raw input snapshot/source position** and schema/decoder version.
- **RuleSet** and effective parameters, including filters, dedup, null handling, windows, and join semantics.
- **Reference snapshot/history** and as-of timestamps.
- **Code artifacts/configs/feature flags** affecting outputs.
- **Output policy**: update current results, mint a new report revision, or retain historical outputs.
- **Idempotency scope**: event key, result key, revision, and tenant namespace.

Logging only `redriveWithVersion=latest` causes the exact same failure run today and tomorrow to yield two different outcomes.

## 13. Transitioning FAILED → RESOLVED Requires Commit Proof

After fixing the root cause, a worker reads a failure, processes it, and writes to the sink. Yet if the worker crashes **after sink commit, before marking RESOLVED**, the failure remains pending:

~~~text
Failure F-315 in WAITING_FOR_FIX
    -> Worker A claims
    -> Sink writes E3 successfully
    -> CRASH before writing RESOLVED
    -> Worker B picks up F-315
    -> Sink returns ALREADY_APPLIED for same result key/revision
    -> Verify output -> mark RESOLVED
~~~

If the second attempt blindly adds the amount again, totals double. Conversely, marking RESOLVED **before sink commit** and crashing makes the failure vanish from the queue while output is missing.

### Recoverable State Workflow

1. Select failures from an **immutable redrive manifest**.
2. Claim using leases/epochs/attempt IDs across multiple workers.
3. Parse and process with pinned schema, rule, and reference versions.
4. Compute stable result key/revision and check conflicts.
5. Write or verify output via idempotent upsert/transaction.
6. Write mandatory side outputs.
7. Reconcile failure against output key and commit receipt.
8. Mark RESOLVED with output commit ID/result revision.
9. On mid-way crashes, resume from **actual sink state**, never RAM variables.

When the failure store and sink live on **two separate systems**, consecutive writes are not atomic. Use shared commit protocols where possible, or embrace at-least-once attempts backed by **sink-scoped idempotency** and safe idempotent status updates.

| Crash Point | Risk | Recovery Approach |
|---|---|---|
| Before durable claim | Multiple workers grab same item | Atomic claim/lease |
| After claim, before processing | Failure stuck `IN_PROGRESS` | Lease timeout, fencing, retry budget |
| After parse, before sink | Recomputes from raw input | Never mark resolved early |
| After sink commit, before status | Duplicate write on retry | Result key/revision, verify receipt |
| After status, before sink | Permanent missing output | Forbid this order or use transactions |
| Sink timeout with unknown commit | May or may not have written | Query by idempotency key |
| Stale worker commits post-lease | Overwrites new owner's output | Fencing/conditional writes |

## 14. Source ACK, DLQ, and Checkpoints Are Two Progress Levels

Suppose P0 has three records:

~~~text
P0 offset 10: main sink COMMITTED
P0 offset 11: parser FAILED -> durable DLQ COMMITTED
P0 offset 12: main sink COMMITTED
~~~

Under a contract where **source records are processed or durably rerouted**, checkpoint `nextOffset=13` can be safe: offset 11 is business-unresolved, yet **a durable failure store took custody**. The system must still report one unresolved failure.

Conversely:

~~~text
P0 offset 10: main committed
P0 offset 11: DLQ write FAILED
P0 offset 12: main committed

Safe nextOffset (assuming prior to 10 is safe): 11
~~~

Never commit 13 just because offset 12 finished while offset 11 lacks **either a durable main result or a durable failure record**. Depending on connectors, frontiers may track positions/record IDs rather than assuming contiguous offsets (compaction, control records, read isolation).

### Two Frontiers Never to Conflate

- **Source-processing frontier:** records processed by main sink or durably handed to DLQ per policy; advances even while DLQ holds unresolved records.
- **Business-resolution frontier:** all failures in scope resolved per business contract; may trail far behind the source frontier.

A consumer group with `source lag=0` can still sit on **50,000 unresolved failures**. Never claim "pipeline has zero bad data" just because broker offsets caught up.

**Without a DLQ:** consumers keep the offset uncommitted and retry/pause at the source. Provenance is simpler, yet a poison record blocks the partition, grows lag, and risks log retention expiry. No single ACK model fits every source.

## 15. Idempotent Sinks and Corrections When Re-driving Written Data

A re-driven record encounters three sink states:

| Prior State | Desired Result | Handling |
|---|---|---|
| Result key absent | Apply contribution first time | Insert/commit |
| Same logical event, same payload/rule revision | Leave totals unchanged | No-op and verify |
| Same event ID with differing content | Never blindly add atop | Conflict or versioned correction |

### Example: Fixing Entire Aggregate Groups

~~~text
Old current-contribution:
  E7 -> group=VN, amount=100
  total(VN)=100

New corrected-contribution:
  E7 -> group=SG, amount=120

Correct:
  retract 100 from VN
  add 120 to SG

total(VN)=0; total(SG)=120
~~~

Logical state transition:

~~~text
old = currentContribution(eventId)
new = evaluate(correctedRawInput, pinnedRules)

consistent/atomic transition:
  if old exists: aggregate[old.group] -= old.amount
  if new exists: aggregate[new.group] += new.amount
  currentContribution[eventId] = new
  resultRevision[eventId] += 1
~~~

Require transactions, state checkpoints, or staged publishes to prevent mid-transition crashes. Operations like `min/max`, `distinct`, sessionization, or global rank lack simple inverses; affected groups/windows or snapshots may need full rebuilds.

Result keys must match **the true grain**: event, line-item, entity, window, or report. `resultRevision` prevents stale corrections from overwriting newer ones. Consumer dedup cannot replace sink idempotency when consumers crash after sink commit yet before checkpointing.

## 16. Batch: Re-drive One Chunk or Recompute Everything?

A batch snapshot manifest:

~~~text
Expected chunks: C0, C1, C2, C3

C0: committed partial
C1: FAILED parser
C2: committed partial
C3: committed partial
~~~

**Retrying only C1** fits when chunks are independent, partial aggregates merge properly, C1's source is immutable, and committed C0/C2/C3 outputs remain unaffected.

**Recomputing the whole report/partition** is needed when a bug corrupted outputs across many chunks, global sorts/sessions/medians cannot patch one partial, rules/references changed broadly, or outputs lack correction support.

### Batch Publication Rules

1. Pin snapshot ID and **chunk ID set** from the manifest.
2. Keep stable chunk IDs and separate attempt IDs; retrying C1 does not mint a new chunk.
3. Write outputs to staging partitioned by `(runId,chunkId,attemptId)`.
4. Select **exactly one logical committed attempt** per chunk.
5. Reconcile input counts, accepted/filtered/quarantined counts, and partial aggregates.
6. Global merge runs only once all mandatory chunks finish; never use `DISTINCT` to mask duplicate partials.
7. Publish output snapshots/report revisions **atomically per storage contract**, preserving prior lineage.

If a run finishes only three of four chunks, report `PARTIAL` listing missing items per contract; never mark it `FULL/COMPLETED`.

## 17. Streaming: Re-driving Records After Watermarks Passed

An event:

~~~text
Event E3:
  eventTime=10:03
  failedAt=10:04
  redriveAt=11:00

Tumbling window: [10:00,10:05)
~~~

**Event time remains 10:03.** Never push E3 into the 11:00 window just because it re-drove at 11:00.

| Window State | Handling |
|---|---|
| Window still open, accepting late events | Insert E3 into exact window and emit per trigger |
| Window provisional, within correction horizon | Emit upsert/retraction keyed by result revision |
| Window finalized, state past TTL or correction horizon | Backfill/recompute new version or side output/audit |

**Watermarks do not prove DLQ records will never re-drive later.** If business permits repairing errors a week later, retaining online window state for five minutes is insufficient; retain archives/raw snapshots for rebuilds or extend retention accordingly.

If a stream already emitted:

~~~text
W1 provisional rev1 = 100
W1 provisional rev2 = 120
W1 final       rev3 = 120
~~~

Re-driving +30 post-final under an adjustment policy should emit `W1 adjusted rev4=150` (or rebuild a versioned report), never re-emitting rev1–rev3 as fresh revenue.

## 18. Order-Dependent State: Never Re-drive Individual Deltas Arbitrarily

Consider an account:

~~~text
E10: accountVersion=10, balance += 100 -> APPLIED
E11: accountVersion=11, balance -= 20  -> FAILED
E12: accountVersion=12, balance += 50  -> ARRIVED
~~~

If the system requires **contiguous versioned deltas**, E12 must never commit onto state that skipped E11. You must:

- Buffer E12 awaiting E11; or
- Restore state from a valid snapshot and replay E11 and E12 in order; or
- Reorder merges only when **proven valid by algebraic/state invariants**.

| Operation | Re-drive Scope Often Required |
|---|---|
| Stateless per-fact map/filter | Individual failed record |
| Independent per-event enrichment | Failed record + reference snapshot |
| Per-key delta state | Sequence from known version/checkpoint |
| Session windows | Events affecting session boundaries |
| Global sort/rank | Candidate set affecting rankings |
| Exact distinct/min/max after correction | Affected group/window with full state or recompute |
| Join hit by historical reference fix | Facts matching affected keys/valid-time intervals |
| Wrongly published aggregates | Retraction or rebuild of output unit |

**The count of records throwing exceptions is not always the full recovery blast radius.** If one broken event corrupts state and subsequent events apply onto broken state, address the cascading impact.

`entityVersion`/source commit order differs from `eventTime`. Use reliable sequences for state deltas and event time for windowing; never treat timestamps as a universal ordering solution.

## 19. Joins and Enrichment After References Are Fixed

An order fails because no valid price version existed:

~~~text
Order O5 eventTime=10:03
Price reference has no active version at 10:03
O5 -> PENDING_REFERENCE
~~~

At 10:08, the reference stream publishes a price with `validFrom=10:02`. When re-driving O5, determine:

- Join against **latest at processing time** or **as-of event time**?
- Use **currently known** history or **as-known-at old report snapshot**?
- Did O5 already write a fallback price/`null`/0 that must retract?
- Did other orders "succeed" using the wrong price?
- Is sufficient history retained to look up prices at late facts' event times?

Before update:

~~~text
P1 [10:00,10:05) -> 100
P1 [10:05,+inf)  -> 120
~~~

After retroactive fix at 10:08:

~~~text
P1 [10:00,10:02) -> 100
P1 [10:02,10:05) -> 110
P1 [10:05,+inf)  -> 120
~~~

Under valid-time as-of using corrected history, O5 at 10:03 gets price 110. Yet a report closed prior to 10:08 may retain price 100 under **as-known-at** history. Both can be valid **when** snapshot contracts are explicitly documented.

### Implications for Re-driving

- **Pending facts with no output:** insert one valid contribution once references arrive.
- **Facts written with wrong/stale data:** retract/upsert old contributions.
- **Retroactive reference fixes:** locate all impacted facts, including ones never placed in the DLQ.
- **Reference changes group key:** move contributions from old group to new group.
- **Reference DELETEs:** apply tombstones and history per policy rather than letting "latest missing" erase historical facts.

If caches keep only the latest reference, rerunning tomorrow produces different results from identical raw facts. Reproducible recovery requires versioned history.

## 20. CDC/Bootstrap Bugs Cannot Be Cured Merely by Re-driving Facts

A failure can happen when loading a reference snapshot and tailing CDC:

~~~text
Reference DB snapshot at source position S
     -> UPDATE occurs during bootstrap
     -> CDC reader starts at a too-late position
     -> state misses UPDATE
     -> facts join wrong or miss references
~~~

Before re-driving facts, ensure:

1. Snapshot and CDC handoff share a consistent transaction/log position.
2. No updates drop between snapshot and log, and no duplicate deltas misapply.
3. Inserts/updates/deletes/tombstones handle properly, including retroactive corrections.
4. Reference state is READY at the required position/version.
5. For temporal joins, valid-time history and knowledge cutoffs remain intact.
6. All facts **that wrote wrong outputs** are identified, not just `REFERENCE_MISSING`.
7. Source snapshots/log archives exist for replay alongside idempotent sink corrections.

**Fixing the fact parser cannot heal a corrupted reference table.** Fix the layer generating the root cause to prevent repeat failures.

## 21. Distributed Re-drive: Leases, Fencing, and State Ownership

With thousands of failures, multiple workers can contend for the same failure:

~~~text
Failure F-315 READY
Worker A claims F-315, epoch=7
   -> processes slowly
Lease expires
Worker B claims F-315, epoch=8
   -> writes sink
Worker A wakes up
   -> tries writing sink too
~~~

An `IN_PROGRESS` flag fails when old owners can still send writes. Require:

- Atomic claims with leases, attempt IDs, and monotonic epochs/generations.
- Fencing/conditional commits at sinks or state stores where supported.
- Idempotent result keys and revisions so two attempts never double contributions.
- Epoch-checked status updates so old owners never overwrite newer `RESOLVED` states.
- Separation of stable business/event identity from worker attempt identity.
- Key-ordered re-drive when multiple failures on one entity must apply by version.
- Recovery of claims/positions from **durable stores** after crashes or rebalances, never old worker RAM maps.

### How to Partition the Failure Store?

Partition by failure ID or source partition to spread load, yet if state needs serial updates per `(tenantId,accountId)`, route to keyed owners or rebuild from checkpoints. Hashing individual `eventId`s lets version 12 and version 11 of one account race out of order on separate workers.

### Rescaling Workers During Re-drive

Scaling 4→8 workers increases concurrent claims without making operations on one hot key independent. Alongside throughput, monitor **ordering gaps, per-key queues, correction revisions, failed lease renewals, and sink conflicts**.

## 22. Backpressure: Do Not Let Re-drive Trigger a Second Outage

Suppose the DLQ accumulated 1,000,000 records during a week of parser bugs. Launching 100 workers immediately post-deploy to load everything into heap and hammer the DB can starve live traffic.

~~~mermaid
flowchart TD
    F[Durable failure store] --> P[Redrive scheduler + fixed manifest]
    P --> Q[Bounded queue / byte budget]
    Q --> W[Workers with per-key / tenant quota]
    W --> S[Idempotent sink / correction]
    S --> R[Committed result + resolution status]
    L[Live workload health] --> C{Capacity control}
    C -->|Reduce / pause| P
    C -->|Healthy| Q
~~~

### Estimating Capacity Needs

Given 10,000 failures and a sink budget of at most 250 successful commits/second dedicated to re-drive:

\[
T_{\mathrm{ideal}}\approx\frac{10\,000}{250}=40\ \text{seconds}.
\]

This is purely an **ideal throughput estimate**, not an SLA. Retries, re-failures, lookups, checkpoints, hot keys, contention, and live traffic headroom slow real execution. A 1M backlog at 250/s takes ~4,000 seconds by division alone.

### Boundaries to Keep Bounded

- Queued records and bytes awaiting processing post-DLQ read.
- In-flight futures/API lookups.
- DB connections, write batches, transactions.
- Per-key state and ordering queues for same-key corrections.
- Secondary retry queues/DLQs.
- Correction fan-out when one reference update touches many facts.
- Active workers/partitions and live-traffic priority.

Throttle using admission control, rate limits, and **feedback from sink latency/error rates**; pause re-drive whenever live SLAs face risk. Use bounded retries with backoff/jitter, deadlines, and quotas. Never place an unbounded retry queue behind a bounded intake queue.

### Preserve Source Retention

If recovery relies on retaining records in a broker yet re-drive pauses for days, monitor **retention deadlines**. Once source logs expire, holding offsets in job state does not preserve data. Archive/stage properly or raise blockers explicitly.

## 23. External Side Effects: Never Replay Blindly

A pipeline may compute aggregates while also calling external systems:

~~~text
Order event
  -> validate / aggregate revenue
  -> update customer reward points
  -> send email / webhook / payment instruction
~~~

Replaying to **fix a revenue report** does not automatically authorize re-sending customer emails, re-awarding loyalty points, or charging cards again.

| Effect Type | Example | Re-drive Policy |
|---|---|---|
| **Pure computation** | Parse/normalize/sum | Recompute freely from immutable inputs |
| **Idempotent state mutation** | Upsert `eventId → resultRevision` | Stable output key + conditional version |
| **External side effect** | Money transfer, email, webhook | Receipts/idempotency keys, disable, or compensate |
| **Non-reversible directly** | Customer-visible action already occurred | Record new audited adjustment without erasing history |

Even when APIs support idempotency keys, check **key scope and retention TTL**. If a provider retains keys for one day and re-drive runs a month later, resending is not harmless.

### Separate Replay Modes by Contract

~~~text
VERIFY_ONLY:
    recompute in staging; write no production outputs or external calls

APPLY_MISSING_RESULTS:
    insert missing result keys only; trigger no other side effects

APPLY_CORRECTIONS:
    upsert/retract by result revision and approval policy

REISSUE_EXTERNAL_ACTION:
    only when authorized with explicit idempotency/compensation contracts
~~~

Record modes in the manifest, restrict execution permissions, and enforce guards at sinks/adapters. Never use an unchecked boolean that accidentally lets a report replay trigger payments.

## 24. Immutable Re-drive Manifests and Verification Reports

Every recovery batch should start with a **manifest pinning its failure set** and conclude with a reconciliation report.

### Illustrative Manifest

~~~yaml
manifestVersion: "1"
redriveRunId: "redrive-schema-v2-2026-11-29-r1"
status: PLANNED
failureStoreSnapshot: "orders-dlq-snapshot-007"
selection:
  failureCategory: SCHEMA_UNSUPPORTED
  originalCodeVersion: parser-v1
  sourceSchemaVersion: order-v2
  expectedFailureCount: 3200
  expectedFailureIdsDigest: "<computed-digest>"
remediation:
  fixTicket: "issue-4728"
  parserArtifactDigest: "<parser-v2-artifact-sha256>"
  businessRuleDigest: "<original-rule-digest>"
  referenceSnapshotId: "price-snapshot-42"
execution:
  mode: APPLY_MISSING_RESULTS
  maxInFlight: 50
  maxCommittedEventsPerSecond: 200
  dryRunRequired: true
output:
  resultNamespace: "sales-current"
  idempotencyPolicy: "tenant-eventId-v2"
validation:
  requireAllFailuresAccountedFor: true
  requireNoDuplicateLogicalContribution: true
  requireCommitReceipts: true
~~~

IDs/digests above are **placeholders**, not computed checksums. Protect manifests against in-place edits. If rules, selections, code, or run intent change, create a new versioned run preserving lineage.

### Outcome Report for a Pinned Selection

~~~text
Selected unique failures:                   3,200
Resolved and main-output committed:         3,050
Resolved as valid FILTERED/no-output:         100
Still unresolved with new error:               40
Manual-review/conflict:                        10
Total accounted:                            3,200
~~~

This exemplifies **mutually exclusive outcomes at one cut**. Ending in FILTERED is a valid resolution when pinned rules dictate it. Never count attempts as multiple failures.

Distinguish statuses:

- `RUN_FINISHED`: all manifest tasks returned.
- `PARTIAL_WITH_UNRESOLVED`: remaining errors/conflicts documented with reasons.
- `FULLY_RECONCILED`: full evidence gathered, zero blockers per acceptance contract.
- `REPLAY_UNAVAILABLE`: missing raw sources, artifacts, permissions, or expired retention.

Never equate "run finished executing" with "all business data repaired".

## 25. Security, Storage, and Reprocessing Permissions

Failure stores may hold **unvalidated raw payloads**, sensitive PII, and untrusted external fields. Enforce:

- Separate **access controls** for DLQ/raw payloads; keep raw payloads out of general dashboards.
- **Encryption** at rest/in transit, key management, and read audits.
- **Retention** for sources, DLQs, and rule/code/reference artifacts matching business and legal requirements.
- **Log/trace redaction**: omit tokens, full emails, and payment details from exceptions/metrics.
- **Never execute payload content** as shell/SQL/AI instructions; treat it as untrusted data.
- **DLQ quotas and capacity alerts**, including when DLQ writes themselves fail.
- **Content digests and versions** to detect raw input tampering alongside protected manifests.
- **Authorized deletion:** once data is purged, report replay limits rather than keeping unauthorized copies.

A SHA-256 digest cannot reconstruct lost raw bytes. Hashing low-entropy fields remains vulnerable to guessing; never assume every digest is anonymous.

## 26. Reconciling Completeness and Post-Re-drive Metrics

### Separate Logical Events from Processing Attempts

For **unique logical events** at a fixed snapshot/cutoff:

~~~text
sourceUniqueValidEvents
  = mainCurrentCommitted
  + durableUnresolvedFailures
  + otherFinalExcludedRoutes

selectedFailureIds
  = resolvedMain
  + resolvedOtherAllowedRoute
  + stillUnresolved
  + manualReview
~~~

Equalities hold only when states are **mutually exclusive**, aligned in grain, and measured at the same cut. When source parsing fails before extracting an event ID, identify by controlled source position/raw digest.

One failure can undergo multiple physical attempts:

~~~text
attemptsPerformed >= selectedUniqueFailures
newLogicalContributions =
    count(distinct stableResultKeys newly committed)
~~~

When one source record spawned multiple failed envelopes across retries, deduplicate to **logical failure identity** before building the manifest rather than treating envelopes as distinct business items.

### Operational Metrics

| Metric | Purpose |
|---|---|
| `failure_store_unresolved_records` | Waiting logical failures |
| `failure_store_oldest_age_seconds` | Age of oldest lingering failure |
| `failure_store_records_by_category` | Breakdown across parser/ref/state/sink |
| `redrive_selected_records` | Size of pinned manifest |
| `redrive_attempts_total{status}` | Attempt outcomes (success/failure/timeout) |
| `redrive_resolved_logical_records_total` | Durably resolved records |
| `redrive_refailed_total{reason}` | Persistent/new errors |
| `redrive_manual_review_total` | Conflicts awaiting review |
| `redrive_idempotent_noops_total` | Replays of already-present outputs |
| `redrive_result_conflicts_total` | Result key/version conflicts |
| `redrive_new_contributions_total` | Newly applied contributions |
| `redrive_corrections_total` | Corrections/retractions applied |
| `redrive_correction_backlog` | Pending un-committed adjustments |
| `redrive_queue_depth` / `redrive_in_flight` | Load-limit utilization |
| `redrive_sink_commit_latency_seconds` | Impact on sink |
| `dlq_write_failures_total` | Risk of losing failures before durable handoff |
| `source_checkpoint_gap_records` | Unsafe gaps blocking source progress |
| `reference_snapshot_readiness` | Whether reference state is ready for replay |
| `replay_source_retention_remaining_seconds` | Time before source logs expire |
| `reconciliation_mismatches_total` | Count/sum/group discrepancies |

Avoid high-cardinality `eventId`, `failureId`, customer IDs, or tenant IDs in **metric labels**. Use access-controlled logs/traces/audits for record-level inspection.

### Priority Alerts

- Unresolved failures keep surging after deploying the fix.
- Re-failure rate for a category nears 100%.
- Sink latency spikes and live source lag grows while re-drive runs.
- DLQ writes fail yet source checkpoints advance.
- FINAL outputs commit before references reach READY.
- Outputs committed while failure statuses remain stuck `IN_PROGRESS`.
- Source retention nears expiry before re-drive/restore completes.
- Aggregate reconciliation mismatches despite workers reporting success.

## 27. Pre-Production Test Matrix

| Test Case | Scenario | Expected Outcome |
|---|---|---|
| Original parser bug | E3 schema v2 on parser v1 | `SCHEMA_UNSUPPORTED` |
| Fixed parser | E3 schema v2 on parser v2 | Minor units become 125.00 |
| Still-corrupted data | E4 `not-a-number` on parser v2 | `MALFORMED_AMOUNT`, never defaults to 0 |
| Replay succeeded event | Re-run E1 | `ALREADY_APPLIED`, total unchanged |
| Re-drive run twice | E3 committed, re-run again | Does not double 125.00 contribution |
| Same ID differing amount | E1 amount 200 → 201 without correction | Conflict, no silent overwrite |
| Old vs. new rules | Filter min100 → min150 | Uses pinned policy; documents intentional diffs |
| Missing raw payload | Envelope holds only exception string | Blocks blind replay clearly |
| Source object bytes mutated | Same path, new object version | Catches digest/version mismatch |
| Source retention expired | Old offset gone from log | `REPLAY_UNAVAILABLE`/archive/backfill per policy |
| Selection mutates mid-run | New errors enter DLQ | Immutable manifest keeps scope fixed |
| Multi-attempt failure | Same source position failed thrice | One logical failure; attempts counted separately |
| Unknown sink outcome | Post-commit timeout | Query receipt/idempotency before retrying |
| Crash after sink commit | Before writing RESOLVED | Retry no-ops, marks resolved after verify |
| Crash before sink commit | Not yet RESOLVED | Retries without losing record |
| RESOLVED before sink | Fault-injected crash | Test catches broken commit protocol |
| DLQ write failed | Offset 11 lacks durable handoff | Source checkpoint does not pass 11 |
| DLQ write succeeded | Main path still unprocessed | Source frontier advances; business unresolved remains |
| Retry budget exhausted | Prolonged HTTP 503 | Pause/fail with reason, no infinite retries |
| Poison message | Always throws error | Quarantine/manual review without halting cluster |
| Coarse range replay | Reprocess whole P0 with existing rows | Idempotent sink prevents double-counting |
| Batch retry partial | C1 attempts 1 & 2 both staged | Merge only one committed partial for C1 |
| Silent logic bug | Wrong output, zero exceptions | Caught by reconciliation, not DLQ alone |
| Old event time | E3 at 10:03, re-driven at 11:00 | Maps to 10:00 window and late policy |
| Expired window state TTL | E3 replayed a week later | Backfill/recompute or out-of-horizon report |
| Entity version gap | State v10, E11 fails, E12 arrives | Never applies E12 out of order |
| Multi-tenant same event ID | T1/E7 and T2/E7 | Never deduplicate across tenants |
| Retroactive temporal reference | O5 price fixed `validFrom=10:02` | Proper as-of/correction |
| As-known-at replay | Report closed before ref fix | Uses old historical ref snapshot |
| CDC bootstrap gap | Update missed at snapshot/log seam | Detect and fix ref state before re-driving facts |
| Group changed | E7 VN → SG | Retracts VN, adds SG |
| No shared transaction | Crash between aggregate and contribution state | Recovery prevents corrupted totals |
| Two contending workers | Same F-315 claimed twice | Fencing/conditional write prevents duplicates |
| Worker rebalance | Partition/claim changes owner | Proper state/lease handoff |
| Live SLO degradation | Sink overloaded during replay | Throttles/pauses re-drive |
| Full re-drive queue | Admission hits memory cap | Bounded; failures stay durable |
| Full DLQ | New failures cannot write | Never falsely ACKs source |
| Empty input selection | Manifest selects 0 failures | Valid no-op run, no fake outputs |
| Missing schema decoder | Old parser artifact expired | Clear blocker/version mismatch |
| External side effects | Replay payment event | Never re-issues unguarded transactions |
| Null/missing field | Amount null or blank | Quarantines per policy, never coerces to 0 |
| Reclassified to FILTERED | Parser fixed yet rules exclude record | Valid versioned resolution, not main APPLIED |
| Reconcile 3,200 failures | 3,050 + 100 + 40 + 10 | Matches selection, non-overlapping states |
| Out-of-order corrections | rev3 commits before rev2 | rev2 never overwrites backward |
| Security | Failure holds sensitive fields | DLQ/log redaction and ACLs |

### Invariant Checks

Given an input snapshot, pinned rule set, and independent reference implementation:

~~~text
selectedUniqueFailures
    = resolvedMain
    + resolvedOtherAllowedRoute
    + unresolvedFailed
    + manualReview

correctedCurrentAggregate
    = referenceAggregate(effectiveInput, pinnedRules)

noDuplicateContributionByResultKey = true
noSourceCheckpointGapWithoutDurableHandoff = true
everyResolvedFailureHasValidReceiptOrAllowedDisposition = true
~~~

Adjust reconciliation to **grain**: `flatMap` splitting one order into line items, 1–N joins, or window corrections emitting multiple revisions. Never force `inputRecordCount == outputRowCount` unconditionally. For money, prefer decimal/minor-unit arithmetic with explicit rounding/overflow guards.

### Intentional Fault Testing Instead of Hoping for Races

Use fake brokers, fake DLQs, fake sinks, and test barriers to force crashes at each boundary, drop ACKs, duplicate attempts, expire leases, and reorder events. Compare against pinned source snapshots; running a few rows in an IDE does not prove safety under load or multiple workers.

## 28. Post-Fix Deployment Runbook

### Phase A — Contain and Prevent Recurrence

1. **Identify root cause:** parser, payload, rules, CDC/references, state/order, or sink; record issue and versions.
2. **Stop ongoing failures:** roll back, toggle flags, or pause intake cleanly so backlog stops growing blindly.
3. **Preserve sources:** verify raw bytes, source snapshots, DLQs, CDC logs, and schema/code/rule artifacts remain accessible.
4. **Scope impact:** source partitions/ranges, time windows, tenants, failure categories, and **succeeded-yet-wrong outputs**.
5. **Prove remediation:** run regression suites covering original failures, valid rows, duplicates, malformed rows, conflicts, and edge cases.

### Phase B — Prepare Re-drive

6. **Pin immutable manifest:** failure IDs/source ranges, expected counts, fix artifacts, and pinned versions.
7. **Select strategy:** selective re-drive, source replay, keyed-state rebuild, chunk retry, full recompute, or correction.
8. **Pin semantics:** schema decoder, effective rules/configs, reference as-of, event-time/lateness policies, result revisions.
9. **Prepare idempotency:** result keys, unique constraints/conditional upserts, leases/fencing, side outputs, checkpoints.
10. **Dry run in staging:** verify semantic outputs, reason counts, aggregate diffs, and ensure no unintended external side effects.

### Phase C — Controlled Execution

11. **Canary subset:** one low-risk partition or tenant; verify output receipts and duplicate no-ops.
12. **Ramp within capacity:** bounded in-flight/bytes, per-key ordering, per-tenant quotas, retry backoff.
13. **Monitor:** resolved/re-failed/conflicts, correction backlogs, sink latency, live traffic, and source retention.
14. **Halt triggers:** if re-failures spike, reconciliation mismatches, or live SLAs degrade, pause intake and investigate; never arbitrarily reset offsets.

### Phase D — Verify, Publish, and Document

15. **Reconcile selection:** every failure has a valid outcome; zero missing/duplicate logical events.
16. **Reconcile results:** group/window totals match reference computations; source frontiers and side outputs align.
17. **Verify commit receipts:** every RESOLVED record holds durable proof or authorized disposition.
18. **Publish report revision:** atomic publish/upsert/retraction per policy, retaining old lineage.
19. **Archive evidence:** manifest, versions/digests, count diffs, sink receipts, unresolved exceptions, approvals.
20. **Close incident conditionally:** `FULLY_RECONCILED` if acceptance criteria met; `PARTIAL` if blockers remain.
21. **Prevent repeat:** add schema compatibility tests, failure alerts, DLQ retention checks, idempotency tests, and runbooks.

**`PARTIAL_WITH_UNRESOLVED` can still be an honest, valid outcome**, such as E3 recovered while E4 awaits source correction. Never coerce E4 into "success" by defaulting `amount=0` outside contract.

## 29. Common Mistakes

1. **Deploying a code fix and assuming the DLQ drains automatically:** failed records still must be re-driven.
2. **Infinitely retrying schema errors with the old parser:** never fixes the cause.
3. **Replaying sources without sink idempotency:** double-counts succeeded records.
4. **Pulling only from the DLQ when a bug wrote wrong outputs silently:** misses affected scope.
5. **Omitting raw payloads/schemas/source versions:** loses exact data needed for fixes.
6. **Replaying with "latest" rules:** unintentionally changes historical decisions.
7. **ACKing source after enqueueing in RAM:** crashes drop records.
8. **Committing past bad records before DLQ durability:** loses retry source.
9. **Equating consumer lag=0 with business backlog=0:** two separate frontiers.
10. **Marking RESOLVED before sink commit:** hides sink failures.
11. **Retrying writes post-timeout without checking receipts:** duplicates effects.
12. **Deduplicating by ID without tenant/namespace:** collides across entities.
13. **Treating same ID with differing payload as identical retry:** drops conflicts/corrections.
14. **Adding repaired amounts directly to aggregates:** forgets retracting wrong prior contributions.
15. **Patching min/max/distinct/rank via simple subtraction:** often requires recomputation.
16. **Assigning event time to re-drive wall clock:** shifts records into wrong windows.
17. **Applying version 12 ahead of failed version 11:** corrupts ordered state.
18. **Partitioning failures by source offset while breaking per-key order:** re-drives out of order.
19. **Fixing fact parsers while reference CDC state still misses updates:** joins keep failing.
20. **Scaling workers infinitely when the sink throttles:** triggers a second outage.
21. **Leaving retry/DLQ queues unbounded:** exhausts memory or disk.
22. **Ignoring broker retention:** source data expires days before re-drive runs.
23. **Replaying external payments/emails without idempotency:** duplicates external side effects.
24. **Skipping fencing for stale workers:** two attempts commit out of authority.
25. **Checking only grand totals:** missing and duplicated amounts cancel out.
26. **Counting attempts as logical failures resolved:** skews progress metrics.
27. **Merging both failed and retried chunk partials:** double-counts batch outputs.
28. **Publishing updated reports by overwriting in place:** exposes half-updated reads.
29. **Retaining sensitive payloads forever "for debugging":** creates security and compliance risks.
30. **Calling a run COMPLETED while unresolved conflicts remain:** lacks completeness proof.

## 30. Checklist for Designing Post-Fix Re-drive

- [ ] Root cause, fix version, and affected dataset scope identified.
- [ ] Distinguished **retry, re-drive, source replay, recompute, and correction**.
- [ ] Durable failure envelopes hold raw payload/pointer, source ID, schema, error code, and provenance.
- [ ] Valid retention and access controls cover sources, references, code/rule artifacts, and DLQs.
- [ ] Checked for **silent wrong outputs** outside the DLQ.
- [ ] Pinned immutable manifest: failure IDs/ranges, snapshot, expected counts, remediation digests.
- [ ] Pinned schema decoders, business rules, configs, code artifacts, and reference snapshots/history.
- [ ] Defined event-time, lateness, window state TTLs, and correction horizons.
- [ ] For stateful operators, used checkpoints/version sequences preserving ordering.
- [ ] For joins, verified reference CDC state is READY and temporal policies are clear.
- [ ] Result keys include tenant namespaces and stable identities; retries never double-count.
- [ ] When outputs were wrong, applied proper revisions/retractions/compensations/recomputes.
- [ ] DLQ and source ACKs perform **durable handoffs**; checkpoints never skip unsafe records.
- [ ] RESOLVED transitions only after sink commit/receipt or authorized disposition.
- [ ] Handled unknown sink outcomes and crashes between sink and status commits.
- [ ] Distributed runs enforce atomic claims/leases/fencing and per-key ordering.
- [ ] Batch runs enforce chunk manifests, staging, and merging one logical committed attempt.
- [ ] Streaming re-drives preserve event time, watermarks, and late-event policies.
- [ ] External side effects (transfers, emails) never replay without explicit authorization.
- [ ] Bounded in-flight items/bytes, retry backoff, sink throttling, and live-traffic priority enforced.
- [ ] Dry-run/canary tested duplicate replays, crashes, invalid data, and backdated references.
- [ ] Reconciled **selected failures = sum of non-overlapping terminal outcomes**.
- [ ] Verified outputs per result key/group/window and against independent reference computations.
- [ ] Monitored unresolved counts, oldest age, re-fails, conflicts, correction backlogs, and retention.
- [ ] Published new results via result revisions/versioned snapshots keeping old lineage.
- [ ] Refused `FULLY_RECONCILED` when unresolved items remain against strict completeness contracts.

**Key takeaway:** Re-driving failed data after fixing the root cause is a **stateful, verifiable recovery workflow**, not a "retry all" button. In **DATA_PROCESSING**, preserve **inputs and failure causes**, pin **rule/reference versions**, select **replay scopes preserving invariants**, enforce **idempotent sinks or corrections**, coordinate **checkpoints/ACKs**, and reconcile **both individual logical events and aggregated outputs**. Whether implemented with Java Collections, Stream API, or distributed batch/streaming engines, "the job finished" is only technical execution—**data accurately recovered without corrupting existing results** is true completion.
