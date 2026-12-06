# Writing Runbooks for Backfill, Reconciliation, and Failed Record Handling

> **Chapter: Operations and Observability — module `DATA_PROCESSING`.** Once a pipeline normalizing, filtering, transforming, grouping, joining, and aggregating via Java Collections or the Stream API is deployed, the work is not over. Systems must still handle late-arriving data, read/write failures, inconsistent checkpoints, rule bugs, and malformed records. This lesson builds **runbooks**: executable, verifiable operational guides for **backfill/replay**, **reconciliation**, and **failed record handling**. Principles apply across batch, streaming, and distributed processing, noting state, windows, backpressure, retries, and result reliability.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish missing-data backfills, event replays, full recomputations, and corrections to published outputs.
2. Write runbooks specifying **entry criteria, owners, scope, execution commands, stop points, evidence, and completion criteria**.
3. Lock identical data cuts, rules, and business semantics to reconcile full recomputation against incremental processing.
4. Separate transient errors from corrupt records (*poison records*), route them to quarantine/DLQ, fix root causes, and replay safely.
5. Design dashboards, alerts, and drills for backlogs, recovery times, reconciliation, rejected records, checkpoints, and sinks.

## 2. Three Related Activities with Distinct Goals

| Activity | When executed | Target outcome | Biggest risk |
| --- | --- | --- | --- |
| **Backfill** | Missing data range; historical rule fix; stream outage | Produce accurate results for the missing/affected scope | Duplicate writes, overwrites, missing state, sink overload |
| **Reconciliation** | Post-backfill, rule rollout, incident, or scheduled audit | Prove outputs align with sources and contracts | Comparing misaligned cuts, ignoring per-key discrepancies |
| **Error handling** | Parser/schema/validation/lookup or sink failure | Isolate bad data, retain traceability, enable reprocessing | Data loss, infinite retries, leaking sensitive payloads |

**Backfilling** is not simply "rerunning the job." Before acting, determine what is missing or wrong, which input cut to use, whether state must be rebuilt, where outputs go, and which version readers will see. **Reconciliation** is not merely comparing total row counts; verify by key, window, and version. **Failed records** do not vanish when routed to a DLQ: they remain data debt requiring an owner and closure criteria.

## 3. Practice Scenario: Revenue by Customer and Day

A pipeline ingests payment events with fields:

```text
eventId, customerId, eventTime, amountCents, status, schemaVersion
```

Logical flow: read data → validate schema → normalize `customerId` → filter `status=PAID` and valid amounts → deduplicate by `eventId` → group by `(customerId, UTC-day)` → sum `amountCents` → write versioned output to sink.

```mermaid
flowchart LR
    A[(Source / event log)] --> B[Parse + validate]
    B -->|Valid| C[Normalize / deduplicate]
    B -->|Invalid data| Q[(Quarantine / DLQ)]
    C --> D[Group + window + aggregate]
    D --> S[(Candidate sink)]
    S --> R[Reconcile at cut]
    R -->|PASS| P[Publish version]
    R -->|FAIL| I[Investigate / rerun]
    Q --> T[Triage + fix data]
    T -->|Approved for replay| A
```

Sample input batch (records belonging to the same UTC day):

| Row | `eventId` | `customerId` | `amountCents` | `status` | Expected handling |
| --- | --- | --- | ---: | --- | --- |
| 1 | `e-01` | ` a ` | 1,200 | PAID | Normalize key to A, add 1,200 |
| 2 | `e-02` | `A` | 300 | PAID | Add 300 |
| 3 | `e-02` | `A` | 300 | PAID | Identical replay, ignore duplicate effect |
| 4 | `e-03` | `b` | 800 | PAID | Add 800 to B |
| 5 | `e-04` | `A` | 500 | PENDING | Valid yet excluded from revenue |
| 6 | `e-05` | `B` | `abc` | PAID | Invalid amount format, route to quarantine |

Using valid records and **before reprocessing row 6**, manual calculation gives: `A = 1,500 cents`, `B = 800 cents`. The batch has **6 rows read**, **5 validly parsed**, **4 unique valid eventIds**, **1 replayed record**, and **1 data-error record**. Among the four unique valid events, three `PAID` events contribute to totals and one `PENDING` event does not. Always state the denominator for each metric; otherwise "processed" numbers mislead.

If row 6 is later corrected to a valid amount while keeping `eventId=e-05`, the new result depends on data-correction rules and input version; **reconcile against the approved dataset**, never silently changing expected numbers without documenting why.

## 4. Recommended Runbook Structure

A useful runbook tells the on-call operator **when to act, what to do, why, and where to stop**. Use a consistent template:

| Field | Required content |
| --- | --- |
| Runbook ID / version | e.g., `DP-OPS-BACKFILL-01`, owner, last updated date |
| Symptom / trigger | Missing data gap, mismatch, high lag, schema errors, specific alert |
| Impact | Tenant/dataset, tables/consumers, event-time span, estimated record count |
| Permissions and approvals | Who may run, who approves, who reconciles, who publishes |
| Source scope | Snapshot ID, manifest/checksum, or per-partition offset vectors |
| Rules and state | Schema/rule/code versions, watermark/late policies, matching checkpoints/state |
| Write target | Candidate path/table/version, idempotency keys, current active pointer |
| Entry criteria | Source retains data, sufficient quota, backup/rollback ready, stakeholders notified |
| Execution steps | Dry-run, chunked execution, monitoring, reconciliation, approval, publish |
| Stop points / rollback | When to pause/cancel; which prior version can be restored |
| Completion criteria | Processed milestone, allowed discrepancy, DLQ status, verified counts and audit |
| Evidence | `operationId`, logs, manifests, checkpoints, reconciliation report, approvals |

Commands and tool names in operational docs must match the **actually running** system. Never prescribe wiping checkpoints or truncating sinks as default steps. If backfill tooling does not yet exist in an environment, document the **expected API/CLI contract** and verify implementation before promoting the runbook to production.

## 5. Backfill Runbook: From Detection to Candidate Output

### 5.1. Step 0 — Isolate the Incident and Choose a Strategy

Before taking action, confirm:

- Were inputs lost, dropped by filters, processed by buggy rules, misjoined, miswindowed, or is **the sink simply not displaying** existing results?
- How far back can the source replay (retention), and are consistent snapshots, CDC logs, or immutable input files available?
- Do you need to **catch up** unprocessed data, **replay** a log segment, **rebuild** all state, or **recompute** outputs from clean inputs?
- Is the live pipeline still running or will it pause? Could two jobs write concurrently to the same state/sink?
- Are we fixing raw data, processing rules, or both? Which consumers are affected?

| Symptom | Preferred approach to evaluate | Why |
| --- | --- | --- |
| Job stopped before commit, consistent checkpoint, unchanged rules | Resume from valid checkpoint | Avoids recomputing completed work |
| Source retains full logs, sink idempotent, state lost | Restore state/checkpoint or rebuild from trusted source cut | Keeps offsets and state aligned |
| Aggregation or join rules changed semantics | Rebuild/recompute under new rule version into new candidate | Old state may be incompatible |
| Only specific partitions/days missing | Narrow-scope backfill after verifying dependencies | Cuts load and limits blast radius |
| Published output wrong while source intact | Build corrected candidate and conditionally swap version | Keeps readers on intact data and supports rollback |

### 5.2. Step 1 — Lock Scope and Source Cut

A plan can be expressed like this (values illustrative only, not an existing environment config):

```yaml
operationId: dp-backfill-20261129-01
tenantId: tenant-a
datasetId: daily-revenue
reason: "Recompute after validation-rule correction"
eventTimeRange: "2026-11-20T00:00:00Z/2026-11-22T00:00:00Z"
sourceSnapshot: source-snapshot-187
sourceOffsets:
  partition-0: 52490
  partition-1: 68770
ruleVersion: revenue-rule-v7
schemaVersion: 3
stateStrategy: rebuild-from-source
candidateTarget: revenue/versions/dp-backfill-20261129-01
expectedActiveVersion: v6
maxParallelism: 4
approvalId: change-review-241
```

**Distinguish `eventTimeRange` from `sourceOffsets`:** an event with an older event time can still arrive at a newer offset. Offset cuts must ensure the reconciled dataset covers late-event policies. For multi-partition logs, specify offsets **per partition** with consistent inclusive/exclusive conventions; never invent one global offset. For file batches, record file lists and checksums; for DBs, use snapshots or appropriate transaction isolation.

Also pin rule digests, schemas, mappings, lookup table versions, timezones, and window policies. A command like "backfill yesterday" is too ambiguous when event time and processing time differ.

### 5.3. Step 2 — Assess Impact and Authorization

1. Estimate record counts, partition counts, group keys, windows, state size, and runtime.
2. Verify source retention; preserve raw sources or manifests throughout backfill and reconciliation.
3. Check CPU, heap, disk, network, DB connections, sink throughput, and tenant quotas; never let backfills starve live traffic.
4. Confirm read access to sources, write access only to **candidate** namespaces, and job-scoped checkpoint privileges; backfill operators should not implicitly hold publish authority.
5. Record the plan, approvals, operator identity, and deadline; if conditions shift, re-evaluate before running.

### 5.4. Step 3 — Dry-Run and Prepare Rollback

Run a small sample or plan simulation to verify read scope, record counts, rule version, target path, and resources. Dry-runs must never affect live serving sinks. Record the **currently active version**, current checkpoints, source/sink health, required state/snapshot backups, and how to revert.

When state for the new rule differs from the old rule, prefer a fresh state namespace or versioned rebuild. Never assume an old-rule checkpoint is compatible with new rules. Test recovery and post-replay deduplication beforehand.

### 5.5. Step 4 — Execute with Throttling and Monitoring

An ideal CLI forces explicit declaration of key parameters. This is a **pseudocommand illustrating the contract**, not an existing binary in the repository:

```text
dpctl backfill plan --operation-id dp-backfill-20261129-01
dpctl backfill dry-run --operation-id dp-backfill-20261129-01
dpctl backfill start --operation-id dp-backfill-20261129-01
dpctl backfill status --operation-id dp-backfill-20261129-01
dpctl backfill pause --operation-id dp-backfill-20261129-01
```

During execution, monitor `input_records`, `valid_records`, `duplicate_records`, `error_records`, `output_records`, `source_lag`, `sink_latency`, `retry_count`, `backpressure`, `checkpoint_duration`, and JVM metrics. If the sink saturates or backlog grows unexpectedly, **throttle concurrency/rate** or pause at a safe point. Rerunning with the same `operationId` must rely on job state and idempotency rather than launching duplicate parallel writes.

**Mandatory stop points:** source or rules differ from approved plan; wrong tenant namespace; insufficient replay retention; state/checkpoints fail consistent recovery; sink errors lack safe retry strategies; DLQ exceeds agreed thresholds; or candidate output fails reconciliation. On stop, preserve progress and reason; never declare success simply because the process exited.

### 5.6. Step 5 — Reconcile, Approve, and Publish

1. Wait until all partitions reach the cut, sink writes finish, and the candidate closes/publishes cleanly for consistent reading.
2. Verify input/valid/rejected counts, uniqueness, DLQ status, and business invariants.
3. Reconcile the candidate against baseline on **identical data, rules, timezone/watermarks, and error handling**.
4. On any discrepancy, hold the candidate unpublished and investigate by key/window; never dismiss mismatches just because global totals match.
5. After passing gates and approvals, an authorized publisher switches the **version pointer** via transaction/CAS or atomic manifest matching the sink. Backfill workers write only candidates.
6. Monitor downstream queries; archive reports, rule digests, input cuts, `operationId`, timestamps, and before/after versions. To roll back, revert the pointer to the verified prior version per authorized workflow.

## 6. Reconciliation: Choosing a Trustworthy Comparison Standard

### 6.1. Matching Semantics and Observation Points

Comparison is meaningful only when **full recomputation** and **incremental processing** observe equivalent record sets:

- **Source:** same snapshot or offset vector, with agreed late-event cutoff.
- **Rules:** same normalization/filter/join/group/window logic, schemas, timezones, rounding, and lookup versions.
- **Error data:** same drop/quarantine/fix policies and identical reprocessed records.
- **Result state:** both committed and finalized through the cut; avoid comparing provisional against final outputs.
- **Arithmetic:** monetary totals use integer `long` cents or `BigDecimal` with fixed scale/rounding; never use exact `double` equality for money.

```mermaid
flowchart LR
    A[Source cut + rule version] --> B[Full recompute / oracle]
    A --> C[Incremental up to same cut]
    B --> D[Canonicalize by key/window]
    C --> E[Canonicalize by key/window]
    D --> F[Diff keys + values + counts]
    E --> F
    F -->|0 discrepancies per policy| G[PASS + report]
    F -->|Discrepancies found| H[FAIL / investigate]
```

For CDC/upserts, full recomputation must reconstruct the **latest state** per record rather than summing every change message. For append-only events, avoid double-counting identical IDs. Joins can shift cardinality; windows require understanding provisional vs. final emissions and allowed lateness.

### 6.2. Multi-Layer Reconciliation

| Layer | Checks | Catches |
| --- | --- | --- |
| Cut metadata | Input cut, rule digest, schema version, watermark | Two runs not comparing the same dataset |
| Counts | Read, parsed, valid, filtered, duplicate, rejected, emitted | Dropped records, over-filtering, parse bugs |
| Identity | Unique keys/event IDs, missing/extra keys, tombstones | Double writes, omissions, resurrected deletes |
| Values | Sums/counts per `(customerId, windowStart)` | Wrong totals, wrong keys, wrong windows |
| Integrity | Manifests/checksums and commit/publish status | Missing files/batches, data mutated after checks |
| Business | Daily totals, completed orders, refunds, source cross-checks | Rule bugs shared by both algorithms |

Sample report (all numbers illustrative, in cents):

| Key `(customerId, UTC-day)` | Baseline | Candidate | Delta | Result |
| --- | ---: | ---: | ---: | --- |
| `(A, 2026-11-20)` | 1,500 | 1,500 | 0 | PASS |
| `(B, 2026-11-20)` | 800 | 1,100 | +300 | FAIL, suspect duplicate or wrong source cut |
| `(C, 2026-11-20)` | 0 | 0 | 0 | PASS |

If a key has zero valid records, you **need not store a zero row**, though comparisons must explicitly define whether `missing key` and `zero value` are contractually equivalent. In reports allowing negative amounts/credits, never filter out negative groups as errors.

### 6.3. Java 17 Example: Per-Key Map Reconciliation

The snippet below compares two maps **already normalized to matching keys**. It uses `BigInteger` for deltas to prevent overflow when subtracting two `long` values exceeds `long` range.

```java
package example.processing.ops;

import java.math.BigInteger;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class ReconcileTotals {
    private ReconcileTotals() {}

    public record Difference(String key, Long expected, Long actual,
                             BigInteger delta) {}

    // Each map is an immutable snapshot at the same cut and rule version.
    // A missing key differs from an actual total of 0.
    public static Map<String, Difference> compare(
            Map<String, Long> expected, Map<String, Long> actual) {
        Objects.requireNonNull(expected, "expected");
        Objects.requireNonNull(actual, "actual");

        Set<String> allKeys = new HashSet<>(expected.keySet());
        allKeys.addAll(actual.keySet());
        Map<String, Difference> diff = new HashMap<>();
        for (String key : allKeys) {
            Long left = expected.get(key);
            Long right = actual.get(key);
            if (!Objects.equals(left, right)) {
                BigInteger delta = left == null || right == null
                        ? null
                        : BigInteger.valueOf(right).subtract(
                                BigInteger.valueOf(left));
                diff.put(key, new Difference(key, left, right, delta));
            }
        }
        return Map.copyOf(diff);
    }
}
```

Example JUnit 5 test:

```java
package example.processing.ops;

import static org.junit.jupiter.api.Assertions.*;
import java.math.BigInteger;
import java.util.Map;
import org.junit.jupiter.api.Test;

class ReconcileTotalsTest {
    @Test
    void reportsDifferentValuesAndMissingKeys() {
        var expected = Map.of("A", 1500L, "B", 800L, "C", 0L);
        var actual = Map.of("A", 1500L, "B", 1100L, "D", 0L);

        var diff = ReconcileTotals.compare(expected, actual);
        assertEquals(3, diff.size());
        assertFalse(diff.containsKey("A"));
        assertEquals(BigInteger.valueOf(300), diff.get("B").delta());
        assertNull(diff.get("C").actual()); // missing key
        assertNull(diff.get("D").expected()); // extra key
    }

    @Test
    void exactMatchHasNoDifferences() {
        assertTrue(ReconcileTotals.compare(Map.of("A", 1L),
                Map.of("A", 1L)).isEmpty());
    }
}
```

**Code scope:** this is an in-memory map diff for illustration; it does not enforce source cuts, transactions, or sink consistency. For large tables, never load every key into RAM; reconcile by partition/bucket using aggregate queries or streaming merge joins over sorted sets. When using checksums to localize differences, apply canonical serialization, deterministic ordering, and consistent `null` encoding.

### 6.4. Acceptance Thresholds and PASS/FAIL Decisions

For exact integer cents and strict accounting, **never apply arbitrary tolerances** to ignore a few cents difference; per-key mismatch must normally be 0 or backed by an explicitly approved business waiver. For approximate metrics (such as approximate distinct counts), accept error only within the algorithm's contractual error bound and matching test assumptions. Reports must display `missing_keys`, `extra_keys`, `mismatched_keys`, `absolute_delta`, and completeness checks rather than a bare `success` flag.

## 7. Failed Records: Classify Before Retrying

Not all failures recover on retry. Classify by **origin, recoverability, and impact**:

| Error class | Example | Priority action |
| --- | --- | --- |
| **Transient dependency** | DB timeout, temporary broker disconnect, HTTP 503 | Bounded retry, backoff + jitter, preserve idempotency key |
| **Throttling / capacity** | Sink returns 429, queue full, disk nearly full | Reduce rate/concurrency, backpressure, alert; never retry infinitely |
| **Data validation** | Missing ID, amount `abc`, invalid status | Quarantine record with reason; never retry unchanged forever |
| **Schema incompatibility** | New field unreadable by parser | Check schema registry/version, upgrade parser or migrate, then replay |
| **Reference / join missing** | Missing key in lookup table | Wait for reference data per SLA or quarantine with expiry; confirm inner/left join |
| **Poison record** | Payload consistently crashes transform | Quarantine so healthy stream proceeds per policy; investigate bug/data |
| **State/checkpoint corruption** | Restore fails decoding snapshot | Halt affected scope; restore valid checkpoint or rebuild from source |
| **Business conflict** | Same `eventId` with differing payload | Never pick one blindly; investigate source or versioning rules |

A "skip errors so the pipeline keeps going" policy can quietly drop revenue with zero alerts. Conversely, one bad record stalling an entire partition delays valid data. Establish explicit **fail-fast**, **quarantine**, **retry**, or **wait-for-dependency** contracts per error class.

### 7.1. Required Fields in Quarantine Records

A DLQ/quarantine entry should retain **enough metadata to reproduce/investigate**, without necessarily copying sensitive payloads into logs:

```json
{
  "errorId": "dlq-20261129-00017",
  "eventId": "e-05",
  "source": "payments",
  "partition": 1,
  "offset": 68752,
  "eventTime": "2026-11-20T10:15:00Z",
  "schemaVersion": 3,
  "ruleVersion": "revenue-rule-v7",
  "errorCode": "INVALID_AMOUNT",
  "errorStage": "validate",
  "payloadRef": "restricted://quarantine/2026/11/29/dlq-00017",
  "payloadDigest": "sha256:<digest>",
  "attempts": 1,
  "status": "OPEN"
}
```

`payloadRef` points to a quarantine store with separate **ACLs, encryption, and retention**; the URI/digest strings above are illustrative. Never put tokens, passwords, PII, or raw payloads into metric labels or public logs. Include `operationId`/trace ID, exception class, detection time, code version, and worker when needed for debugging. Avoid unstructured exception messages as `errorCode` since they aggregate poorly and can leak sensitive data.

### 7.2. Lifecycle of a Failed Record

```mermaid
stateDiagram-v2
    [*] --> DETECTED
    DETECTED --> RETRYING: Transient error
    RETRYING --> RESOLVED: Succeeded
    RETRYING --> QUARANTINED: Retry budget exhausted
    DETECTED --> QUARANTINED: Data / poison error
    QUARANTINED --> TRIAGED: Owner classifies
    TRIAGED --> READY_TO_REPLAY: Data/rule fixed and approved
    TRIAGED --> ACCEPTED_EXCLUSION: Approved permanent exclusion
    READY_TO_REPLAY --> REPLAYED: Replayed with defined key/version
    REPLAYED --> VERIFIED: Reconciliation PASS
    REPLAYED --> QUARANTINED: Failed again
    VERIFIED --> RESOLVED
    ACCEPTED_EXCLUSION --> CLOSED_WITH_REASON
    RESOLVED --> [*]
    CLOSED_WITH_REASON --> [*]
```

Quarantine is a **work-in-progress state**, not data counted in outputs. Permanent exclusions require an authorized owner, documented reason, and business impact; reconciliation reports must list excluded record counts. Never delete DLQ metadata right after a successful replay if audit/lineage requires it.

### 7.3. Retries with Explicit Bounds

An example policy for network errors: maximum 5 attempts, exponential backoff starting at 200 ms, capped at 10 seconds, with jitter, total retry duration bounded inside the batch/job SLA. These numbers are **examples**—tune to sink timeouts, source retention, load, and real SLOs. Retries must preserve the same idempotency key and recognize commit ambiguity on timeout; never double-add totals merely because the client missed a response.

In streams, decide what happens on poison records: pause the partition, durably write quarantine then advance offset, or fail the job. **Never commit offsets before a record succeeds or is durably quarantined per contract**, as mid-flight crashes erase evidence. With multiple consumers, use consistent write/commit protocols or idempotent replays. Ensure the system cannot spin indefinitely on one record causing log storms and runaway backlogs.

## 8. Safely Reprocessing from the DLQ

A DLQ replay runbook should include:

1. **Triage:** group error types, affected tenants/partitions/offsets, counts, and numerical impact; find root cause.
2. **Fix root cause:** fix source records with versioning, upgrade schemas/parsers, populate missing lookup data, or patch rules. Never silently alter payloads while keeping metadata pretending it was the original.
3. **Define identity:** publish rules on whether to keep original `eventId` or emit a new correction event; prevent dedup logic from mis-handling differing payloads under an old ID.
4. **Verify scope:** confirm replay respects tenant, date, and dataset boundaries; lock input/cut/rules and target.
5. **Replay into candidate or idempotent-update pipeline:** throttle batch size/rate rather than dumping the entire DLQ into an overloaded sink.
6. **Reconcile:** verify the event applied once per contract; inspect old windows if eventTime already passed the watermark.
7. **Close record:** record result, version, approver, final status, and checksum; close only after verified processing or approved exclusion.

For append-only streams, correction events need explicit delta or supersede semantics. For CDC/upserts, updates/deletes must **retract the old contribution before applying the new one**; re-adding the entire amount inflates revenue. For closed windows, follow explicit published-output revision/version policies rather than silently rewriting outputs unbeknownst to downstream.

## 9. Observability and Alerting During Operations

### 9.1. Metrics to Collect

| Signal | Illustrative metric | Interpretation / requirements |
| --- | --- | --- |
| Input data | `records_received_total` | Total by source/job, never attach `eventId` as label |
| Output data | `records_emitted_total` | Separate final records, changelog updates, and filtered events |
| Error data | `records_rejected_total{reason}` | Separate schema/validation/lookup/business; bounded reason values |
| Retries | `retry_attempts_total{cause}` | Spikes indicate dependency outages |
| DLQ | `dlq_open_records`, `dlq_oldest_age_seconds` | Alert by age and data impact, not raw count alone |
| Reconciliation | `reconcile_mismatched_keys`, `reconcile_delta_cents` | Pair with cut ID and rule version in logs/reports, avoid high-cardinality labels |
| Backfill | `backfill_records_processed`, `backfill_remaining_records` | Track progress and estimated ETA at steady throughput |
| Streaming | `source_lag`, `watermark_lag_seconds` | Separate read backlog from event-time lateness |
| State | `state_bytes`, `open_windows`, `checkpoint_duration_seconds` | Watch retention, slow checkpoints, and OOM risk |
| Sink | `sink_errors_total`, `sink_latency_seconds`, `sink_backpressure` | Tied to commit errors, batches, and retries |
| JVM/worker | CPU, heap, GC pauses, RSS, OOM counts | Track resource pressure from backfills and queues |

Avoid high-cardinality metric labels: `eventId`, `operationId`, `customerId`, stack traces, and dynamic URLs belong in protected **logs/traces/audits**, not global metric dimensions. Finite labels like `environment`, `pipeline`, `stage`, `errorCode`, and `tenantTier` are acceptable if observability policy allows.

### 9.2. Alerts Must Drive Action

| Illustrative trigger | Pre-check | First action |
| --- | --- | --- |
| DLQ oldest age exceeds SLA | Distinguish fresh records from old backlog | Assign owner, inspect error groups and impact |
| Reconciliation mismatch after completed cut | Are source cut/rules/schemas truly identical? | Block publish, export per-key diff |
| Backfill sink errors or latency spike | DB connections, quotas, batch size, retry storm | Throttle rate / pause at safe checkpoint |
| Consecutive checkpoint failures | Storage, size, timeout, state version | Stop inconsistent commit risk; restore cleanly |
| Stalled watermark while input rises | Late events, idle partitions, skewed sources | Inspect per-partition progress, window/state, lateness policy |
| Throughput drops, GC pauses/RSS climb | Payload/record size, state cardinality, backpressure | Investigate load distribution and memory before adding workers |

Concrete thresholds must come from **SLOs, system capacity, and real recovery times**. Never page on every DLQ record if normal inputs have an accepted error rate; use ratios, ages, error categories, and business impact. Link every alert to its runbook, dashboard, owner, and escalation path.

## 10. Handling Tricky Scenarios

| Scenario | Risk | Action |
| --- | --- | --- |
| Backfilling an already-published day | Readers see mixed old and new rows | Write immutable candidate, reconcile, swap pointer atomically |
| Timeout after sink committed | Retry writes twice | Idempotency keys/transactions, query commit state when uncertain |
| Old checkpoint yet new rules | State violates contract, totals wrong | Rebuild state or run verified migration from source |
| Unfrozen input cut while source updates | Full and incremental compare different sets | Lock snapshot/offset vector, wait for matching cut |
| Late tombstone/delete | Deleted record resurrects | Retain deletion/dedup versions long enough, test replays |
| Poison event stalls partition | Lag spikes, blocks subsequent healthy events | Durable quarantine or halt per policy before committing offset |
| Dedup TTL shorter than replay window | Old events re-counted | Align retention to replay policy or enforce sink idempotency |
| Records fixed after reconciliation | Approval no longer matches published data | Verify digests/manifests, build new candidate, re-approve |
| DB reconciliation mismatches on timezone | Same event lands in different days | Standardize `eventTime`, timezones, window boundaries |
| Backfilling many partitions concurrently | Hot keys, state/sink contention, lost order | Cap concurrency, partition by key, use fencing/leases and transactions |

### 10.1. When Should You Roll Back?

Consider rolling back when a newly published version causes discrepancies exceeding tolerance, breaks data contracts, or severely impacts downstream. Reverting `active_version` is usually safer than hand-patching rows when outputs are versioned. However, sink rollback **cannot recall** external exports, emails, or third-party transactions already triggered from bad data. Runbooks must list impacted consumers, compensating/correction notices, and post-remediation verification.

### 10.2. When Must Errors Never Be Auto-Skipped?

Never auto-skip missing identifier keys, tenant authorization errors, monetary calculation bugs, conflicting payloads under the same `eventId`, state/checkpoint corruption, or unverifiable data cuts. A high `success` percentage does not excuse errors skewing financial totals or access controls. Require explicit classification rules, authorized decision-makers, and audit trails.

## 11. Completion Report After Backfill and Reconciliation

Every operation should emit an **evidence bundle** so someone who did not run it can still verify it:

```text
Operation:       dp-backfill-20261129-01
Status:          VERIFIED (or FAILED / PARTIAL / CANCELLED)
Tenant/Dataset:  tenant-a / daily-revenue
Input Cut:       source-snapshot-187 + per-partition offsets
Rule Version:    revenue-rule-v7 (with digest)
Output Version:  candidate dp-backfill-20261129-01
Source Counts:   received / parsed / valid / duplicate / quarantined
Sink Counts:     emitted / committed / rejected
Reconciliation:  mismatched_keys / missing_keys / extra_keys / delta
DLQ:             open count, reasons, owner, SLA
Execution:       started_at / completed_at / retry_count / checkpoints
Resources:       max CPU / heap / sink latency / backlog
Approval:        request ID, reviewer, publish decision
Publication:     old_version -> new_version (if published)
Rollback:        version and conditions to revert
Evidence:        manifests, checksums, audits, logs, traces, report URI
```

Statuses must carry precise semantics: job-level `COMPLETED` means only that workers exited per protocol; `VERIFIED` requires reconciliation checks to pass; `PUBLISHED` requires the version to be served post-approval. A job finishing while thousands of DLQ records remain unresolved must be marked **partial/with exclusions**, never equated to complete data.

## 12. Runbook Drills and Recovery Testing

Before trusting a runbook in operations, rehearse on simulated data with a hand-computed oracle:

1. **Happy path:** backfill a small batch and reconcile per key; accurate outputs, zero DLQ.
2. **Duplicate replay:** replay `e-02` multiple times; sink never double-adds revenue.
3. **Poison record:** record with `amountCents=abc` is durably quarantined, valid records continue per policy, reports reflect exclusions accurately.
4. **Fix failed record:** supply corrected payload/version, replay exact scope, verify new output; error history remains traceable.
5. **Crash before commit:** restart from matching checkpoint/offset and verify zero lost data.
6. **Crash after sink commit:** replay safely with idempotency; totals do not double.
7. **Rule change:** old state rejected or migrated/rebuilt accurately, reconciled against full recomputation.
8. **Late events:** old windows adjust or records drop per documented policy.
9. **Slow sink:** rate limiters/backpressure keep queues and resources bounded; operation pauses/resumes cleanly.
10. **Publish/rollback:** only reconciled candidates publish, rollbacks carry audits, and consumers see consistent versions.

After drills, measure **RTO** (target/maximum recovery time per published goal) and **RPO** (acceptable data loss), plus backlog catch-up duration, numeric accuracy, and downstream impact. Never claim RPO = 0 if sources lack retention or commit paths can drop events. Numbers must derive from measurements and service contracts.

## 13. Practice Exercises

**Exercise 1 — Draft a backfill runbook.** A pipeline reports missing November 20 revenue for tenant A; source data remains intact yet the sink wrote partially. Draft a plan covering source cut, state strategy, candidate target, quotas, approvals, metrics, stop points, reconciliation, and publication.

**Exercise 2 — Per-key reconciliation.** Baseline has `A=1500`, `B=800`; candidate has `A=1500`, `B=1100`, `C=0`. Compute mismatches, extra keys, and deltas; explain why comparing total key counts or grand totals across all customers is insufficient to prove correctness.

**Exercise 3 — Error classification.** For five cases—DB timeout, `amountCents=abc`, missing customer in join, `eventId` conflict, and unreadable checkpoint—choose `retry`, `quarantine`, `fail`, or `wait`, and state replay prerequisites.

**Exercise 4 — Post-crash recovery.** Source replays a batch after sink committed yet before offset persisted. Design idempotency keys, state/offsets, and a test proving revenue is never added twice.

**Exercise 5 — Late-arriving data.** An event timestamped `10:04:59.999` arrives after window `[10:00, 10:05)` published. Write handling steps grounded in watermarks/allowed lateness and versioned output updates.

## 14. Checklist Before Closing a Data Incident

- [ ] Identified root cause, missing/incorrect scope, and business owner.
- [ ] Source replay cut, snapshot/offset vector, and rule/schema/join versions locked and reproducible.
- [ ] Runbook covers permissions/approvals, quotas, dry-run, idempotency, stop points, and rollback.
- [ ] State, checkpoints, dedup, and late-event/window policies are compatible with backfill.
- [ ] Job writes to versioned candidate without exposing partial writes to readers.
- [ ] Verified completeness, duplicates, rejections, and per-key/window reconciliation.
- [ ] Failed records carry error codes, owners, deadlines, statuses, replay paths, and audits.
- [ ] Retries/backpressure are bounded; zero infinite retry loops or runaway queues.
- [ ] Publication occurred only after reconciliation/approval, retaining prior version for rollback.
- [ ] Dashboards, alerts, operational evidence, and downstream checks updated.
- [ ] Rehearsed primary failure points and measured real recovery times and data-loss exposure.

**Takeaway:** effective data pipeline runbooks connect three practices: **controlled backfill → reconciliation on identical cuts → end-to-end resolution of failed records**. Success must be proven by per-key/window outputs, consistent source–state–sink alignment, and an audit trail clear enough for another operator to recover or re-investigate independently.
