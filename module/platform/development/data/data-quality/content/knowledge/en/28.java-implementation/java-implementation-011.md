# Designing Parallel Processing Without Distorting Validation Results

> **Chapter:** Java Implementation  
> **Module:** DATA_QUALITY  
> **Scope:** Controlling data quality across completeness, validity, accuracy, consistency, uniqueness, and timeliness in Java/SQL with reconcilable results across workers, partitions, retries, and source revisions.  
> **Objective:** Build a **semantically correct** parallel pipeline, not merely a fast one: canonicalize source identities, use immutable snapshots, maintain rule and thread safety, protect order-sensitive checks, aggregate via associative reductions, detect missing/duplicate/stale results, enforce publication barriers and outboxes, and run deterministic schedule-independent tests.

## 1. Why Can Parallel Execution Distort DATA_QUALITY Reports?

Suppose an orders table holds one million rows. A developer replaces a `for` loop with `parallelStream()`; the job runs faster, yet total failing records drop suspiciously, total money drifts slightly, and PASS rate reaches 100% even while one worker timed out. These symptoms arise **even when every single-row rule is completely accurate**.

Common pitfalls:

1. Two threads increment `int badCount`; non-atomic read-modify-write causes **lost updates**.
2. Multiple workers append to shared `ArrayList<RuleResult>` or `HashMap`; items drop, tear, or corrupt state.
3. Two partitions process duplicate deliveries of the same logical event; `LongAdder` counts **both attempts accurately**, yet the business metric is wrong.
4. `parallelStream().forEach(...)` does not guarantee encounter order; sharing a mutable `previousEvent` makes source-order checks randomly PASS or FAIL.
5. Different workers look up shifting `latest` customer reference versions; the same event flips PASS/FAIL depending on lookup timing.
6. A `CompletableFuture` fails; code uses `exceptionally(x -> PASS)` or drops failed futures, shrinking the denominator and turning the dashboard **falsely green**.
7. `double` values sum in differing orders; floating-point drift changes across partitionings, especially with large sums/offsets.
8. A stale worker commits after a retry already started a new generation; old results overwrite fresh decisions.
9. A partition receives zero rows; no task runs, emitting no results. If expected inventory derives from arrived data, missing sources still read as 100% present.
10. Outcomes of four rules get duplicated on event retry, even though business events should count once.

**Correctness in parallel systems goes far beyond thread safety.** A `ConcurrentHashMap` prevents structural memory corruption, yet never proves source keys are unique, reference versions match, every expected check executed, or downstream applied effects exactly once.

### 1.1. Invariants Preserved Across Worker Counts

Given the **same** authoritative source snapshot, rule versions, reference snapshot, cutoff, and expected manifests:

- The set of canonical **logical events** remains identical regardless of thread scheduling.
- Every expected `logical event × applicable/conditional rule` yields **exactly one trusted result** per run/generation or an explicit missing/error state.
- `P/F/U/N/A` verdicts for each stable evaluation key **never change** when worker count or task completion order changes.
- Expected/arrived/missing source key counts derive from **independent manifests**, never from scheduled task counts.
- Distinct bad business events **never** equal total rule FAIL instances when one event fails multiple rules.
- Monetary/aggregate totals sum **one authoritative version per business event**, never double-counting raw retries or source corrections.
- Stateful rules preserve ordering, keys, and watermarks per source contract rather than permuting sequences.
- Publication occurs only when **all required evidence passes**, producer/reference/consumer version proofs align, and policy permits.

### 1.2. A Useful Definition of “Determinism”

Let `D` be the set of canonical events in a pinned snapshot, `R` the rule catalog, `C` the context/references, and `P` the policy version. We require:

\[
\mathrm{TrustedEvaluation}(D,R,C)
= \mathrm{TrustedEvaluation}_{k,w,s}(D,R,C)
\]

for every valid sharding `k`, worker count `w`, and task completion order `s`. Equality compares the **map from evaluation key → outcome/reason/evidence**, not log line order or elapsed time. If a rule embeds randomness, wall-clock “now”, mutable references, or unpinned external lookups, this property **breaks**.

For policy:

\[
\mathrm{Policy}( \mathrm{TrustedEvaluation}, P )
\]

must yield identical logical decisions for identical trusted receipts and policy versions. Side effects apply **idempotently per generation**; the network cannot guarantee physical once-only delivery.

### 1.3. Three Fault Classes That Must Stay Separate

| Class | Examples | Representation |
| --- | --- | --- |
| **Data fault** | Negative PAID amount, missing customer, late arrival. | Rule outcome `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE`. |
| **Execution fault** | Future timeout, worker crash, stale commit, exhausted retries. | Execution/collection state `RETRYABLE_FAILURE/PERMANENT_FAILURE/MISSING_RESULT/STALE_RESULT`; never fabricates data FAIL. |
| **Operational decision** | `ACCEPT`, `ALERT`, `QUARANTINE`, `HOLD`, `REJECT_PUBLICATION`. | Versioned policy decision with reason and idempotent effect. |

Rule `FAIL` and executor `SUCCEEDED` happen together cleanly: the check ran **successfully and proved bad data**. Conversely, a future timeout provides zero evidence for data `FAIL` or `PASS`.

## 2. Evidence-Backed Parallel Architecture

### 2.1. End-to-End Processing Flow

```mermaid
flowchart TD
    A["Verified source manifest + expected windows"] --> B["Source/arrival reconciliation"]
    R["Raw delivery ledger + source revisions"] --> C["Canonicalization by stable logical key"]
    B --> C
    C --> D["Immutable canonical snapshot + run manifest"]
    V["Pinned rule/reference/policy versions"] --> D
    D --> E["Expected evaluation inventory"]
    D --> F["Deterministic keyed sharding"]
    E --> G["Reconciliation barrier"]
    F --> W1["Worker shard 0"]
    F --> W2["Worker shard 1"]
    F --> W3["Worker shard N"]
    W1 --> H["Versioned idempotent result ledger"]
    W2 --> H
    W3 --> H
    H --> G
    G --> I{"Coverage + versions + conflicts OK?"}
    I -->|No| J["HOLD / retry / escalate; no false PASS"]
    I -->|Yes| K["Deterministic policy evaluation"]
    K --> L["Atomic decision ledger + outbox"]
    L --> M["Consumer inbox + applied-generation proof"]
    M --> N["Metrics: source / rule / outcome / effect"]
```

### 2.2. Responsibility Boundaries

| Component | Must Do | Must Never Do |
| --- | --- | --- |
| Ingestion / canonicalizer | Persist raw deliveries, pick authoritative source revision, detect conflicts. | Count every retry as a new business event. |
| Run planner | Pin source/ref/rule/policy versions, define expected source/check keys. | Derive expected counts from succeeded workers. |
| Sharder | Partition **logical input keys** per partitioning/ordering contract. | Replace business keys with thread IDs. |
| Pure rule | Return typed outcome and reason from immutable inputs. | Write DBs, fire alerts, quarantine, or read mutable `latest`. |
| Executor | Manage worker attempts, timeouts, errors, resource budgets, receipts. | Catch any exception and return data PASS/FAIL. |
| Reconciler | Compare expected vs trusted actual; catch missing, stale, conflicts. | Drop failed tasks and shrink denominator. |
| Aggregator | Merge summaries using valid grain and associative algebra. | Use `COUNT(raw deliveries)` as logical event count. |
| Policy | Map trusted outcomes, severity, and risk into versioned actions. | Mutate source data or rewrite rules. |
| Effect store / consumer | Atomic commit, outbox, inbox, applied generation, audit. | Use transport delivery ID as business idempotency key. |

### 2.3. Four Protective Correctness Barriers

1. **Input barrier:** canonicalized source with trusted source/reference versions; never mix snapshots within a run.
2. **Evaluation barrier:** every expected check holds a trusted decision or explicit missing/error state; no fake partial completion.
3. **Publication barrier:** required source/rule quality gates satisfied (or versioned waiver approved), atomically sealing metric/decision generation.
4. **Consumer barrier:** mandatory downstream consumers applied the exact generation whenever business SLOs require end-to-end proof.

Here a barrier is a **logical condition verified via persisted state**, not merely Java’s in-memory `CyclicBarrier`. An in-RAM barrier guarantees neither DB commits nor durability across worker crashes.

## 3. Oracle Fixture: 16 Expected, 15 Arrived, 17 Raw Deliveries

To decouple correctness from CPU speed or thread schedules, we use a deterministic synthetic fixture. Source `T1/ORDERS_A`, batch `B20261210`, producer manifest `M1` is **assumed sealed/verified** expecting logical keys `E01..E16`. Fifteen canonical logical events `E01..E15` arrived, while `E16` is completely absent. The broker replayed `E04` and `E07` (same authoritative revision/payload), yielding **17 raw deliveries**.

### 3.1. Source Keys, Revisions, and Timestamps

Logical key:

```text
(tenant_id, source_system, batch_id, event_id)
```

`source_revision=1` across the fixture. Timestamps use **+07:00**; `event_at` for `En` equals `2026-12-10 08:00+07 + n minutes`. `first_ingested_at` equals event time + lag, with E12 deliberately carrying **negative lag** to test timestamp integrity. Raw replays retain identical logical event/revision/payload with distinct delivery IDs.

### 3.2. Table of 15 Arrived Logical Events

| Event | Customer | Status | Amount (VND) | First-arrival lag | Meaning |
| --- | --- | --- | ---: | ---: | --- |
| E01 | C01 | PAID | 100 | 2 min | Valid. |
| E02 | C02 | PAID | 200 | 1 min | Valid. |
| E03 | `" "` | PAID | 150 | 4 min | Customer required FAIL. |
| E04 | C04 | PAID | 80 | 3 min | Has one delivery replay. |
| E05 | C05 | PAID | -20 | 5 min | PAID amount FAIL. |
| E06 | C06 | PENDING | 60 | 30 min | Late FAIL; PAID rule N/A. |
| E07 | C07 | REFUNDED | -40 | 2 min | Has delivery replay; PAID rule N/A. |
| E08 | C08 | CANCELLED | 0 | 1 min | PAID rule N/A. |
| E09 | C09 | PAID | 90 | 3 min | Valid. |
| E10 | C10 | PAID | 110 | 4 min | Valid. |
| E11 | NULL | PENDING | 50 | 25 min | Customer FAIL and late FAIL. |
| E12 | C12 | PAID | 75 | **-2 min** | Clock integrity U; never auto-PASS. |
| E13 | C13 | UNKNOWN_CODE | 120 | 5 min | Status FAIL, PAID applicability U. |
| E14 | C14 | PAID | 130 | 2 min | Valid. |
| E15 | C15 | PAID | 140 | 18 min | Late FAIL. |
| E16 | **Unarrived** | — | — | — | Source missing per verified manifest. |

### 3.3. Four Versioned Rules and Denominators

| Rule | DATA_QUALITY Dimension | Population | Handling Missing Evidence |
| --- | --- | --- | --- |
| `CUSTOMER_REQUIRED@1` | Completeness | 15 canonical arrivals. | NULL/ASCII-space-only → FAIL per contract. |
| `STATUS_DOMAIN@1` | Validity | 15 canonical arrivals. | Status outside PAID/PENDING/CANCELLED/REFUNDED → FAIL. |
| `PAID_AMOUNT_POSITIVE@1` | Validity | Confirmed PAID; known non-PAID N/A. | `UNKNOWN_CODE` → U; never coerce to N/A or amount FAIL. |
| `ARRIVAL_WITHIN_15M@1` | Timeliness | 15 canonical arrivals with timestamps. | Negative lag → `U_CLOCK`; lag > 15 min → FAIL. |

These rules demonstrate **validity, completeness, and timeliness**. The fixture lacks independent invoice truth for accuracy, a customer reference snapshot for referential integrity, and consumer-applied receipts for downstream consistency—never declare all six dimensions PASS.

### 3.4. Expected Data Oracle, Independent of Sharding

```text
producer expected logical keys     16
arrived canonical logical events   15
source missing                      1 (E16)
raw delivery attempts              17
extra retry deliveries              2 (E04,E07)

CUSTOMER_REQUIRED       P=13 F=2  U=0 N/A=0
STATUS_DOMAIN           P=14 F=1  U=0 N/A=0
PAID_AMOUNT_POSITIVE    P=9  F=1  U=1 N/A=4
ARRIVAL_WITHIN_15M      P=11 F=3  U=1 N/A=0

total trusted rule instances       60 = 15 * 4
total outcomes                 P=47 F=7 U=2 N/A=4
distinct logical events with FAIL   6
rule FAIL instances                 7
canonical observed amount       1245 VND
canonical observed PAID amount  1055 VND
raw delivery amount             1285 VND
```

Six events incur at least one FAIL: **E03, E05, E06, E11, E13, E15**. Because E11 fails twice, there are **7 FAIL instances across 6 distinct bad logical events**. Summing amounts over raw deliveries adds E04’s replay (+80) and E07’s replay (-40), yielding `1245+80−40=1285 VND`, not the authoritative total.

### 3.5. Exact, Wrong, and Unknown Denominators

\[
\mathrm{source\_arrival\_coverage}=\frac{15}{16}=93{.}75\%.
\]

\[
\mathrm{paid\_amount\_pass\_share}
=\frac{9}{9+1}=90\%
\quad\text{(applicable trusted decisions).}
\]

\[
\mathrm{trusted\_evaluation\_coverage}=
\frac{\text{version-matched trusted results}}{60}.
\]

In a run with zero injected executor failures, `trusted=60/60` covers the **15 arrived canonical events**. It does not prove 100% source completeness—E16 is still missing. If one worker omits a result, the denominator of 60 **must never shrink** to whatever happened to run.

### 3.6. Illustrative Policy When Both Data and Measurement Complete

Policy `P1` specifies:

- `CUSTOMER`/`STATUS`/`PAID_AMOUNT` are **HARD**: trusted FAIL → **`QUARANTINE`**; HARD U with no FAIL → **`HOLD_FOR_EVIDENCE`**.
- `TIMELINESS` is **SOFT**: trusted FAIL or `U_CLOCK` without HARD issues → **`ACCEPT_WITH_ALERT`** (fixture policy choice; financial pipelines may HOLD clock-U instead).
- Records with no issues on applicable rules → **`ACCEPT`**.
- Missing/failed/stale mandatory result → **`HOLD/RETRY_EVALUATION`**, never `ACCEPT`.
- Batch publication requires 100% expected source keys: missing E16 → **`REJECT_PUBLICATION`** at batch scope regardless of the 15 row actions.

Expected row actions:

```text
QUARANTINE         4: E03,E05,E11,E13
ACCEPT_WITH_ALERT  3: E06,E12,E15
ACCEPT             8: E01,E02,E04,E07,E08,E09,E10,E14
HOLD/RETRY         0: fixture fully evaluated

batch publication: REJECT_PUBLICATION because E16 missing
```

E11’s primary action is `QUARANTINE` due to customer FAIL, yet its lateness FAIL stays recorded as evidence. E13 fails `STATUS` and gets applicability `U` on paid amount, remaining quarantined via HARD FAIL while preserving `U` in metrics. Actions shown here are **simulated decisions**, not live dispatched side effects.

### 3.7. Distribution Across Three Test Shards

Choosing test shard `p = numeric_event_id mod 3` (valid only for these pure per-row rules):

| Shard | Expected keys | Arrived canonical | Raw deliveries | Missing |
| --- | ---: | ---: | ---: | ---: |
| p0 | 5 | 5 | 5 | 0 |
| p1 | 6 | 5 | 7 | 1 (E16) |
| p2 | 5 | 5 | 5 | 0 |
| **Total** | **16** | **15** | **17** | **1** |

Both E04 and E07 hash to `p1`, creating 2 retries inside that shard. Comparing `p1 raw_count=7` against `p1 expected=6` tempts someone to think “p1 has one surplus business event”, whereas **p1 is still missing E16**. Always reconcile **deduplicated logical key sets** separately from raw attempt counts.

**Note:** partitioning by `event_id` breaks rules checking **per-customer sequence or CDC partition ordering** by splitting stateful histories. Section 5 distinguishes stateless per-row checks from keyed/stateful checks.

## 4. Thread Safety Does Not Guarantee Semantic Correctness

### 4.1. Lost Updates When Concurrent Workers Increment a Counter

```java
// BUG: counter++ performs read, add, write; not atomic.
class SharedBadCounter {
    int failCount = 0;
    void onFailure() {
        failCount++;
    }
}
```

When two threads both read `failCount=5` and both write `6`, one failure vanishes. `volatile int` does **not** fix `++`; `volatile` provides visibility/ordering, not atomic read-modify-write.

```java
import java.util.concurrent.atomic.LongAdder;

class ThreadSafeAttemptCounter {
    private final LongAdder attempts = new LongAdder();
    void observedAttempt() {
        attempts.increment();
    }
    long currentCount() {
        return attempts.sum();
    }
}
```

`LongAdder` handles high-contention attempt telemetry cleanly, yet `sum()` during concurrent updates is **not an atomic cross-metric snapshot**. Worse, receiving E04 twice makes `LongAdder` count **two attempts** accurately rather than one logical event. **Counter atomicity is not business-grain uniqueness.**

### 4.2. Thread-Unsafe Mutable Collections

```java
// BUG: ArrayList does not support concurrent adds safely.
List<RuleDecision> results = new ArrayList<>();
events.parallelStream().forEach(e ->
    results.add(checkRule(e))
);
```

Under contention, `ArrayList` drops elements, corrupts structure, or throws. For independent checks, prefer:

- Having each task emit **local immutable results**.
- Returning results via `Future`/`Callable` and merging in a coordinator.
- Reconciling expected keys against trusted receipts prior to publication.

Even `Collections.synchronizedList` prevents structural races without catching skipped expected checks, preserving deterministic business ordering, or deduplicating deliveries.

### 4.3. `ConcurrentHashMap` Does Not Know Which Revision Wins

```java
// Semantically HAZARDOUS even though the map is thread-safe.
ConcurrentHashMap<String,OrderEvent> latest =
    new ConcurrentHashMap<>();
events.parallelStream().forEach(e ->
    latest.put(e.logicalKey(), e)
);
```

If revisions 1 and 2 exist for one logical key, whichever thread wins the `put` race wins—potentially **overwriting rev2 with rev1**. Selecting an authoritative revision requires:

1. Tracking source event identity, source revision, and evidence/approvals.
2. Comparing revisions via an explicit contract comparator—never “arrived later” or “finished last”.
3. Classifying differing payloads on identical key+revision as a **conflict**, never picking one arbitrarily.
4. Enforcing transaction/CAS/fencing updates on durable current state.
5. Retaining rev1/rev2 history and triggering re-evaluations/retractions.

`ConcurrentHashMap.compute` makes updates atomic per **single key**, yet you still must code correct revision semantics—and in-memory maps never span durable result ledgers, outboxes, and consumers atomically.

### 4.4. `forEach` Guarantees No Ordering

```java
// BUG: previousEvent is shared mutable state across threads.
AtomicReference<OrderEvent> previous =
    new AtomicReference<>();
events.parallelStream().forEach(current -> {
    OrderEvent prev = previous.getAndSet(current);
    if (prev != null &&
        current.sourceSequence() < prev.sourceSequence()) {
        reportOutOfOrder(current);
    }
});
```

Although `AtomicReference` swaps atomically, “previous” tracks **thread scheduling order**, not producer sequence order. Re-running reports different “out-of-order defects”. For order-sensitive rules:

1. Group by `(tenant,source,producer_partition,producer_epoch)` or contract aggregate key.
2. Sort by `source_sequence,stable_event_id` within a **pinned snapshot**, or maintain keyed sequence/watermark state with buffering.
3. Process each **keyed sequence** along an ordered lane/chunk passing boundary state cleanly.
4. Distinguish **event-time regressions** from **arrival-order inversions** (late deliveries can be legitimate).

### 4.5. `ThreadLocal` Reduces Contention Without Enforcing Correctness

`ThreadLocal<MutableCounter>` isolates threads, yet:

- Thread pools reuse threads across runs and tenants, risking cross-tenant leaks if never cleared.
- Retrying a logical event onto another worker creates two local increments.
- Merging local counters still requires proper grain and associative reductions.
- If a worker crashes without returning its summary, summed survivor counters silently omit its faults.

Prefer **task-local state scoped to a task/shard/run**, immutable outputs, and controlled merging over persistent `ThreadLocal` globals.

### 4.6. Visibility, Happens-Before, and Publication

`Future.get()` provides a clean happens-before boundary: task writes precede caller reads under the `Future` contract. However:

- `Future.get()` never proves DB commits succeeded, consumers ACKs arrived, or source snapshots were complete.
- Reading non-volatile shared variables mutated externally bypasses `Future` memory guarantees.
- `shutdown()` returns without awaiting task completion—always call `Future.get`/`awaitTermination` and inspect exceptions.
- Cancelled or timed-out futures never imply `PASS`.
- Single-JVM synchronization never replaces distributed transactions or leases across pods.

### 4.7. Time-of-Check / Time-of-Use Races

Worker A validates against customer reference `R10` at 09:00 while worker B reads `R11` at 09:01, and the reducer combines both into the same metric generation. Both checks are individually “accurate” **for different reference snapshots**, yet their aggregate **mixes two incompatible as-of truths**. Prevent this by pinning a `run_manifest`:

```text
run_manifest:
  source_snapshot_id: S17
  reference_snapshot_id: R10
  rule_catalog_version: rules-v1
  policy_version: P1
  cutoff: 2026-12-10T12:00:00+07:00
```

All tasks validate against the exact same run context. If R10 isn’t ready, return `U` or a dependency execution failure per contract—**never** silently fall back to “latest R11” just to raise PASS counts.

## 5. Matching Parallelism Strategy to Rule Semantics

### 5.1. Data-Parallel Execution for Row-Independent Rules

The fixture’s four rules evaluate independently per canonical event:

```text
E01 -> CUSTOMER_REQUIRED, STATUS_DOMAIN, PAID_AMOUNT, TIMELINESS
E02 -> CUSTOMER_REQUIRED, STATUS_DOMAIN, PAID_AMOUNT, TIMELINESS
...
E15 -> CUSTOMER_REQUIRED, STATUS_DOMAIN, PAID_AMOUNT, TIMELINESS
```

With source snapshots, rules, and context pinned and stateless, splitting 15 events across 3, 5, or 7 shards with 1, 2, or 4 workers produces **identical** sorted evaluation-key outcomes.

### 5.2. Stateful Rules: Partition by Source Order Key, Not Arbitrary Event ID

`EVENT_TIME_MONOTONICITY` inspects predecessor events along a customer’s or CDC partition’s `source_sequence`. Splitting E05 and E06 from the same producer sequence across two shards hides cross-boundary regressions.

Sound design:

```text
business/source order key
  -> stable partition ownership
  -> sort / ordered state updates per key
  -> carry prior state across chunk boundaries
  -> register expected sequence range / watermark
  -> deterministic output by event logical key
```

If one key runs hot, parallelize by contiguous sequence chunks **carrying explicit boundary state** (predecessor events, rolling windows, prefix summaries) rather than random event-ID sharding. Windowed rules often require non-trivial state combiners beyond summing integers.

### 5.3. Per-Event vs Per-Batch vs Cross-Source Rules

| Rule | Grain | Safe Parallelization |
| --- | --- | --- |
| Required field, domain, regex | Logical event. | Independent shards; local immutable outputs then reconcile. |
| Numeric bounds / currency | Event + pinned rule/ref version. | Data parallel; enforce units and decimal scale/precision. |
| Customer as-of existence | Event + pinned reference snapshot. | Shard-local/cached immutable snapshot + readiness gate. |
| Uniqueness | Composite logical key across full scope. | Hash-route key to single owner or pre-canonicalize; exact global reconciliation. |
| Source sequence / ordering | Producer partition / aggregate epoch. | Keyed ordered processing with boundary state. |
| Timeliness | Expected logical event/window + first arrival. | Event-parallel post canonical first-arrival; compare source manifests. |
| Distribution drift | Dataset / cohort snapshot. | Mergeable sketches/histograms with stated error bounds; never average local p99s. |
| Referential consistency | Event / customer / reference as-of. | Pinned shared reference + match-count checks (avoid join fanout). |
| Batch completeness | Expected source keyspace / window. | Independent manifest partitions; exact set/key reconciliation. |
| Cross-source accuracy | Record pairs / temporal join. | Deterministic join keys, versioned truth, conflict detection. |

### 5.4. Work Stealing and Ordering

`ForkJoinPool`/`parallelStream` supports work stealing without preserving per-aggregate source order across arbitrary splits. Reserve work stealing for pure per-event rules; for keyed stateful checks, enforce **ordered lanes** or verified boundary-state merges.

Whenever `source_sequence` resets on producer restarts, include `producer_epoch` so sequences from distinct epochs never compare directly. Also keep consumer event time distinct from arrival time—late arrivals aren’t automatically invalid source data.

### 5.5. Hot Keys, Skew, and Fairness

Tenant-level sharding allows one huge tenant with 90% of events to saturate a worker while peers idle. Mitigate safely:

- Monitor expected vs arrived vs trusted counts per shard.
- Monitor queue depth, CPU, p95/p99, spilled state, and backlog via bounded labels.
- For pure per-row rules, sub-shard finely by event key within the large tenant.
- For keyed stateful rules, use specialized hot-key algorithms preserving boundary semantics.
- Maintain source manifests and cutoffs invariant regardless of sub-shard counts.

**Load-balancing shards must never alter denominators or rule semantics.**

### 5.6. An Entirely Absent Partition Is Still an Expected Partition

If manifest expects `p2` yet zero events arrive, a scheduler submitting tasks solely for arrived partitions creates zero futures for `p2`. Calling `allOf(submittedFutures)` declares “done” despite losing a third of the source. The planner must pull expected partitions and windows from an independent scheduler/manifest via an **expected task/run ledger** and source completeness gate.

## 6. Correct Reductions: Algebra Matters More Than Atomic Counters

### 6.1. Associativity, Commutativity, and Identity

A parallel `combine(a,b)` summary operation should satisfy:

\[
(a\oplus b)\oplus c = a\oplus(b\oplus c)
\]

with identity element `e` such that `a⊕e=e⊕a=a`. If merge order varies with completion timing, require commutativity **or** merge in a canonical deterministic order.

Valid examples:

- `long` integer counts absent overflow when each logical event counts **once**.
- Exact `BigDecimal.add` without intermediate `MathContext` rounding, under uniform currency/units.
- Set union over stable failed-event keys (exact deduplication, subject to memory budgets).
- Map merge `eval_key → immutable receipt` only when duplicate keys carry **identical** receipts (conflicting payloads must fail/quarantine).

Invalid naive sums:

- Distinct customers across shards: `distinct(A)+distinct(B)` double-counts multi-shard customers.
- Global p99: averaging per-shard p99s **never equals global p99**.
- “Latest revision”: `max` by arrival or thread completion time is non-authoritative.
- Medians/percentiles and sequence checks across unjoined boundaries.
- `COUNT(Fail)` summed across raw deliveries rather than canonical event/rule grain.

### 6.2. IEEE `double` Is Non-Associative in Computers

When adding numbers differing widely in magnitude, intermediate rounding alters results:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;
double left  = (a + b) + c;  // 1.0
double right = a + (b + c);  // 0.0
```

Never use `double` for financial sums or accuracy gates; use integer minor units with overflow checks or `BigDecimal`/numeric alongside currency, FX version, and explicit rounding rules. Where floating-point metrics are unavoidable, fix reduction order or compensated summation, declare tolerances, and never demand bitwise equality if algorithms don’t guarantee it.

### 6.3. `BigDecimal` Still Has Constraints

Unrounded `BigDecimal.add` is exact, provided:

- You account for **scale**: `new BigDecimal("1.0").equals(new BigDecimal("1.00"))` returns `false` despite `compareTo == 0`; normalize scale or compare numerically for value equality.
- You avoid passing rounding `MathContext` on intermediate sums (which makes totals sensitive to grouping order).
- You never sum multiple currencies without unit/FX conversion snapshots.
- Integer VND values in this fixture use `BigDecimal.valueOf(long)` rather than `double` conversions.

### 6.4. Avoid `reduce` with a Mutable Identity

```java
// BUG in parallel streams: shared mutable ArrayList identity/combiner.
List<String> bad = events.parallelStream().reduce(
    new ArrayList<>(),
    (list,e) -> {
        if (bad(e)) list.add(e.id());
        return list;
    },
    (left,right) -> {
        left.addAll(right);
        return left;
    }
);
```

Passing one mutable `new ArrayList<>()` identity violates parallel reduction non-interference rules. Use a proper parallel `collect(...)`, or even cleaner for DQ auditability: let each worker return an immutable list/map and have a deterministic reducer check key uniqueness and conflicts.

### 6.5. Even Thread-Safe Collectors Still Require Source Verification

`groupingByConcurrent` or `toConcurrentMap` handles concurrent in-memory maps safely, yet:

1. Proves nothing about expected source arrival completeness.
2. Cannot pick authoritative source revisions automatically.
3. Cannot reveal whether a rule worker crashed before producing a receipt.
4. Cannot prevent mixed reference snapshots.
5. Cannot guarantee side effects weren’t dispatched twice.

For strong auditability, persist **per-evaluation-key receipts** and derive aggregates only post-reconciliation rather than relying solely on shared volatile counters.

### 6.6. Map Merges Must Detect Conflicts Instead of Silent Last-Write-Wins

```java
static <K,V> void mergeExact(
    Map<K,V> target,
    Map<K,V> source
) {
    source.forEach((key,value) -> {
        V previous=target.putIfAbsent(key,value);
        if (previous!=null && !previous.equals(value)) {
            throw new IllegalStateException(
                "CONFLICTING_RESULT_FOR_SAME_KEY"
            );
        }
    });
}
```

This fragment assumes single-threaded reduction; concurrent merges require atomic map operations and durable CAS/unique constraints. Matching key + matching value can reflect a legitimate at-least-once retry (logged in attempts), whereas matching key + differing value must quarantine evidence rather than accepting both.

### 6.7. Set Unions of Bad Events and Memory Footprint

Computing distinct failing records accurately merges `Set<logicalKey>` across events with ≥1 FAIL and takes `size()`. Over billions of events, in-heap sets exhaust RAM and need:

- Database-enforced unique logical-key deduplication;
- Sharding exclusively by stable business key hash so each event is checked/counted once post-verification;
- External sort/merge or distributed exact aggregation;
- Approximate sketches (HLL) **only where approximation and error bounds are explicitly approved**, never on exact hard gates.

If worker counters show `FAIL=7` without retaining event identities, you cannot infer `distinctBadEvents=6` without overlap proof.

## 7. Build an Immutable Evaluation Plan Before Spawning Threads

### 7.1. Run Manifests Pin Every Required Version

```yaml
run_id: "DQ-PARALLEL-R1"
service: "DATA_QUALITY"
source:
  tenant: "T1"
  system: "ORDERS_A"
  batch: "B20261210"
  snapshot: "CANONICAL-S1"
  producer_manifest_id: "M1"
  manifest_sealed: true
  manifest_verified: true
  expected_logical_keys: 16
  arrived_canonical_keys: 15
rule_catalog:
  rule_set_version: "rules-v1"
  mandatory_rule_ids:
    - "CUSTOMER_REQUIRED@1"
    - "STATUS_DOMAIN@1"
    - "PAID_AMOUNT_POSITIVE@1"
    - "ARRIVAL_WITHIN_15M@1"
reference:
  snapshot_id: "NO_EXTERNAL_LOOKUPS_IN_FIXTURE"
  readiness: "NOT_APPLICABLE_FOR_THE_FOUR_RULES"
policy:
  version: "P1"
cutoff: "2026-12-10T12:00:00+07:00"
execution:
  worker_count: "variable benchmark parameter"
  shard_count: "variable benchmark parameter"
  run_generation: 1
```

Flags like `verified=true` in the fixture are **declared assumptions**, not signed cryptographic producer proofs. Production requires verifiable provenance/approvals, source evidence, expected keyspaces, and cutoffs. Reference changes open a new run generation rather than mutating a live shared context mid-run.

### 7.2. Expected Source Keys and Expected Evaluations Are Distinct Sets

```text
expectedSourceKeys = {E01..E16} (independent M1)
arrivedCanonical  = {E01..E15}

missingSource     = expectedSourceKeys - arrivedCanonical
                  = {E16}
unexpectedSource  = arrivedCanonical - expectedSourceKeys
                  = {}

expectedChecks =
  arrivedCanonical x 4 mandatory rule IDs
  = 15 x 4 = 60
```

E16 lacks any raw/canonical payload, so it does not spawn four fake **data-level FAILs**; source completeness reports one missing key instead. If a business contract requires tracking all `16×4=64` potential checks, mark E16’s four checks explicitly as **blocked-by-source-missing** coverage gaps rather than data validity failures.

### 7.3. Expected Check Keys Must Be Stable

```text
(run_id, source_snapshot_id,
 tenant_id, source_system, batch_id,
 event_id, source_revision,
 rule_set_version, rule_id, rule_version,
 reference_snapshot_id)
```

This composite identity deduplicates check results. `worker_id` and `attempt_id` belong to the **attempt ledger**, never the logical evaluation key; embedding `attempt_id` causes `COUNT(*)` to double-count retries. Real DQ products also fold **applicability contracts, timezone/currency policies, knowledge-as-of, and rule dependencies** into versioned contracts so stale cached verdicts are never reused across semantic changes.

### 7.4. Snapshot Immutability and Publish Isolation

```text
Phase A: seal source canonical snapshot S1
Phase B: derive expected checks for S1 and rules-v1
Phase C: parallel evaluate; workers only read S1
Phase D: reconcile trusted results
Phase E: policy P1 decides on exactly S1/rules-v1
Phase F: seal metric/policy generation G1
Phase G: outbox/consumer apply G1
```

If source correction S2 arrives during Phase C, never inject S2 into S1 mid-run. Plan **run G2** or invalidate/restart cleanly per policy while retaining committed historical G1. In streaming architectures, snapshots are immutable microbatches, windows, or checkpoints rather than full DB copies.

### 7.5. Rules Must Never Sample Worker Wall Clocks Arbitrarily

Evaluating freshness via `Instant.now().minus(eventAt) <= duration` flips answers if worker A runs at 08:59 and worker B at 09:01. For **age at publication cutoff**, pass a single `asOfCutoff` in run context; for **first-arrival timeliness**, measure source `event_at` against canonical `first_ingested_at` rather than `now`. That is a **metric semantics** choice, not merely performance tuning.

### 7.6. Rules Cannot Stay Pure Over a Mutable Reference Map

Declaring `final Map<String,CustomerState> ref` freezes the variable reference, **not** map contents or `CustomerState` entries. Build immutable snapshots/copies pinned by reference version; key any caches by `(reference_snapshot_id,tenant,source)` without refreshing behind running workers’ backs.

### 7.7. Handling Unready Reference Sources

When a reference snapshot is unsealed:

- If the rule runs and detects unready authoritative reference scope, return **`INSUFFICIENT_DATA/REFERENCE_NOT_READY`**.
- If lookup I/O times out, the executor records **`RETRYABLE_FAILURE` with no trusted outcome**.
- If a worker crashes before committing a receipt, the reconciler flags **`MISSING_RESULT`**.
- Only when a verified, finalized reference lacks the parent key may the rule return **`CONFIRMED_ORPHAN`** FAIL.

Each case demands different retry/hold handling—concurrency must never collapse them into one generic `failed=true`.

## 8. Barriers and Results: Never Publish Partial Runs by Accident

### 8.1. Every Expected Check Ends in an Outcome or Execution Gap

```text
ExpectedCheck(R1,S1,E09,ARRIVAL_WITHIN_15M@1)
  |-- SUCCEEDED + PASS
  |-- SUCCEEDED + FAIL
  |-- SUCCEEDED + INSUFFICIENT_DATA
  |-- SUCCEEDED + NOT_APPLICABLE
  |-- RETRYABLE_FAILURE / no outcome
  |-- PERMANENT_FAILURE / no outcome
  |-- MISSING_RESULT if no trusted receipt by cutoff
  |-- STALE_RESULT if snapshot/rule version differs
  |-- DUPLICATE_CONFLICT if same key has incompatible proofs
```

**Never** assign `outcome=FAIL` to a timeout. A single record might complete `CUSTOMER_REQUIRED` while missing `TIMELINESS`; audit event coverage against the **expected rule-key inventory**.

### 8.2. Set-Difference Reconciliation

\[
\mathrm{missingChecks}
=\mathrm{expectedChecks}
\setminus\mathrm{trustedResultKeys}.
\]

\[
\mathrm{unexpectedChecks}
=\mathrm{trustedResultKeys}
\setminus\mathrm{expectedChecks}.
\]

Before sealing, assert zero missing checks, zero unexpected checks, zero duplicate conflicts, and matching versions/evidence. Counting `expected=actual=60` alone is unsafe: one missing check plus one unexpected/duplicate receipt still sums to 60.

### 8.3. Effect of a Single Transient Failure on E09

Suppose E09’s `ARRIVAL_WITHIN_15M@1` times out once while its other three rules succeed:

```text
expected evaluation keys         60
successful trusted decisions     59
technical retryable failures      1
missing trusted evaluation keys   1

trusted outcomes on 59 checks:
  P=46  F=7  U=2  N/A=4
  (E09's timeliness PASS has not been produced)

E09 primary action:
  RETRY_EVALUATION / HOLD until trusted receipt exists

no new data FAIL for E09
```

While the 59 completed decisions remain trusted (`FAIL=7` on the 59-check scope), you **must not mark the run complete or source PASS**. Once E09 retries under the identical version and commits a trusted `PASS`, counts recover to `P47/F7/U2/N4` with `missing=0`.

### 8.4. In-RAM Barriers vs Durable Commit Barriers

`CompletableFuture.allOf(...).join()` only awaits **already submitted** futures—blind to missing source partitions or unscheduled tasks. `CountDownLatch` tracks local thread signals only; crashed workers or omitted submissions break naive assumptions.

Production needs a durable state machine:

```text
EXPECTED -> LEASED -> ATTEMPTED -> COMMITTED / FAILED
                                   |
                         trusted matching result?
                                   |
                             RECONCILED
                                   |
                       SEALED run generation
```

Even `COMMITTED` in one table does not certify evidence and outbox atomicity without transaction/constraint/fingerprint verification. On crash recovery, schedulers rebuild pending work from persisted inventory, not vanished `List<Future>` objects.

### 8.5. Partial Publication Can Be Legal—Only with a Versioned Waiver

An internal telemetry product might authorize partial publication with full transparency:

```text
source completeness: 15/16
evaluator completeness: 59/60
data outcomes available on 59 checks
data product generation: PARTIAL
approver, scope, validity, expiry, residual risk
```

Never disguise partial as “100% quality” by rewriting the denominator to 59 or dropping E16 from the manifest. Here, policy `P1` forbids partial source publication, so the batch stays **`REJECT_PUBLICATION`** despite 60/60 evaluation checks.

### 8.6. Only Score Six Dimensions When Matching Evidence Exists

The demo’s per-event rules cover completeness, validity, and timeliness only. Accuracy requires independent billing/invoice truth; consistency requires source/reference/consumer reconciliation; uniqueness requires logical/effect identity and canonicalization. Never label a four-rule `RecordScore` as six-dimensional “verified clean” without mandatory coverage across all remaining dimensions.

## 9. Java 17: Parallel Checker Suite with Deterministic Oracle

The Java program below:

1. Reads the in-memory synthetic fixture, separating 17 raw deliveries from 15 logical events.
2. Reconciles manifest `E01..E16`, detecting missing E16 without inventing synthetic rows.
3. Canonicalizes before sharding; differing payloads under identical key/revision fail cleanly.
4. Models immutable `record` types and pure rules for the four checks.
5. Builds all **60 expected evaluation keys** before launching worker threads.
6. Runs a bounded `ThreadPoolExecutor` where tasks return **local immutable results**.
7. Merges shard outputs via stable keys, `BigDecimal` sums, duplicate checks, and exact set reconciliation.
8. Evaluates row policy actions **strictly from trusted receipts**, unaffected by worker schedules.
9. Asserts identical logical reports across 1/3, 2/5, and 4/7 (workers/shards) plus an injected failure on E09.
10. Prints exact arithmetic checks without fabricating production latency or throughput numbers.

Save as `ParallelDqCorrectnessDemo.java` under **JDK 17** with zero third-party libraries. **This lesson did not execute or benchmark the code against external infrastructure**; printed outputs below state oracle assertions to verify when run in a lab.

### 9.1. Complete Program — Domain Model and Pure Rules

```java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class ParallelDqCorrectnessDemo {

    enum Outcome {
        PASS, FAIL, INSUFFICIENT_DATA, NOT_APPLICABLE
    }

    enum ExecState {
        SUCCEEDED, RETRYABLE_FAILURE, PERMANENT_FAILURE
    }

    enum Action {
        ACCEPT, ACCEPT_WITH_ALERT,
        QUARANTINE, HOLD_FOR_EVIDENCE,
        RETRY_EVALUATION
    }

    record Order(
        String tenant, String source, String batch,
        String id, long revision,
        String customerId, String status,
        BigDecimal amountVnd,
        Instant eventAt, Instant firstArrival,
        String payloadFingerprint
    ) {
        Order {
            Objects.requireNonNull(tenant);
            Objects.requireNonNull(source);
            Objects.requireNonNull(batch);
            Objects.requireNonNull(id);
            Objects.requireNonNull(amountVnd);
            Objects.requireNonNull(eventAt);
            Objects.requireNonNull(firstArrival);
            Objects.requireNonNull(payloadFingerprint);
            if (revision < 1) {
                throw new IllegalArgumentException(
                    "INVALID_SOURCE_REVISION"
                );
            }
        }

        String logicalKey() {
            return tenant+"|"+source+"|"+batch+"|"+id;
        }
    }

    record Delivery(
        String deliveryId, Order order
    ) {}

    record RunContext(
        String runId,
        String sourceSnapshotId,
        String ruleSetVersion,
        String policyVersion
    ) {}

    record Decision(
        Outcome outcome, String reasonCode,
        String evidenceRef
    ) {
        Decision {
            Objects.requireNonNull(outcome);
            Objects.requireNonNull(reasonCode);
            Objects.requireNonNull(evidenceRef);
        }
    }

    interface QualityRule {
        String id();
        String version();
        Decision evaluate(Order event, RunContext ctx);
    }

    static Decision result(
        Outcome outcome, String reason,
        Order e, RunContext ctx
    ) {
        // Locator for the synthetic fixture only;
        // NOT a cryptographic evidence signature.
        String evidence=ctx.sourceSnapshotId()
            +"|"+e.logicalKey()
            +"|rev="+e.revision();
        return new Decision(outcome,reason,evidence);
    }

    static boolean blankAsciiSpaces(String value) {
        if (value==null) return true;
        for (int i=0; i<value.length(); i++) {
            if (value.charAt(i)!=' ') return false;
        }
        return true;
    }

    static final Set<String> VALID_STATUSES =
        Set.of("PAID","PENDING","CANCELLED","REFUNDED");

    static final class CustomerRule
        implements QualityRule {
        public String id() { return "CUSTOMER_REQUIRED"; }
        public String version() { return "1"; }
        public Decision evaluate(Order e,RunContext c) {
            boolean bad=blankAsciiSpaces(e.customerId());
            return result(
                bad ? Outcome.FAIL : Outcome.PASS,
                bad ? "CUSTOMER_NULL_OR_BLANK"
                    : "CUSTOMER_PRESENT",
                e,c
            );
        }
    }

    static final class StatusRule
        implements QualityRule {
        public String id() { return "STATUS_DOMAIN"; }
        public String version() { return "1"; }
        public Decision evaluate(Order e,RunContext c) {
            boolean valid=e.status()!=null
                && VALID_STATUSES.contains(e.status());
            return result(
                valid ? Outcome.PASS : Outcome.FAIL,
                valid ? "STATUS_ALLOWED"
                      : "STATUS_UNKNOWN",
                e,c
            );
        }
    }

    static final class AmountRule
        implements QualityRule {
        public String id() {
            return "PAID_AMOUNT_POSITIVE";
        }
        public String version() { return "1"; }
        public Decision evaluate(Order e,RunContext c) {
            String status=e.status();
            if (status==null
                || !VALID_STATUSES.contains(status)) {
                return result(
                    Outcome.INSUFFICIENT_DATA,
                    "STATUS_UNKNOWN_FOR_APPLICABILITY",
                    e,c
                );
            }
            if (!"PAID".equals(status)) {
                return result(
                    Outcome.NOT_APPLICABLE,
                    "VERIFIED_NON_PAID_STATUS",
                    e,c
                );
            }
            boolean positive=e.amountVnd().signum()>0;
            return result(
                positive ? Outcome.PASS : Outcome.FAIL,
                positive ? "PAID_AMOUNT_POSITIVE"
                         : "PAID_AMOUNT_NON_POSITIVE",
                e,c
            );
        }
    }

    static class TimelinessRule
        implements QualityRule {
        public String id() {
            return "ARRIVAL_WITHIN_15M";
        }
        public String version() { return "1"; }
        public Decision evaluate(Order e,RunContext c) {
            Duration lag=Duration.between(
                e.eventAt(),e.firstArrival()
            );
            if (lag.isNegative()) {
                return result(
                    Outcome.INSUFFICIENT_DATA,
                    "CLOCK_INTEGRITY_UNKNOWN",
                    e,c
                );
            }
            boolean onTime=lag.compareTo(
                Duration.ofMinutes(15)
            )<=0;
            return result(
                onTime ? Outcome.PASS : Outcome.FAIL,
                onTime ? "ON_TIME"
                       : "ARRIVAL_LAG_ABOVE_15M",
                e,c
            );
        }
    }

    static final class TemporaryRuleFailure
        extends RuntimeException {
        TemporaryRuleFailure() {
            super("SYNTHETIC_TRANSIENT_DEPENDENCY");
        }
    }

    static final class FaultingTimelinessRule
        implements QualityRule {
        private final TimelinessRule delegate =
            new TimelinessRule();

        public String id() { return delegate.id(); }
        public String version() {
            return delegate.version();
        }
        public Decision evaluate(Order e,RunContext c) {
            if ("E09".equals(e.id())) {
                // Simulates a technical failure BEFORE
                // any trustworthy rule outcome exists.
                throw new TemporaryRuleFailure();
            }
            return delegate.evaluate(e,c);
        }
    }

    record Receipt(
        String evaluationKey,
        String logicalKey,
        String ruleId,
        String ruleVersion,
        ExecState state,
        Decision decision,
        String safeErrorCode
    ) {
        Receipt {
            Objects.requireNonNull(evaluationKey);
            Objects.requireNonNull(logicalKey);
            Objects.requireNonNull(ruleId);
            Objects.requireNonNull(ruleVersion);
            Objects.requireNonNull(state);
            if (state==ExecState.SUCCEEDED
                && decision==null) {
                throw new IllegalArgumentException(
                    "SUCCESS_WITHOUT_DECISION"
                );
            }
            if (state!=ExecState.SUCCEEDED
                && decision!=null) {
                throw new IllegalArgumentException(
                    "ERROR_CANNOT_HAVE_DQ_DECISION"
                );
            }
        }
    }

    record CanonicalSnapshot(
        List<Order> orders,
        int rawDeliveries,
        int replayDeliveries
    ) {
        CanonicalSnapshot {
            orders=List.copyOf(orders);
        }
    }

    static CanonicalSnapshot canonicalize(
        List<Delivery> deliveries
    ) {
        Map<String,Order> current=new LinkedHashMap<>();
        Set<String> deliveryIds=new HashSet<>();
        int replays=0;
        for (Delivery d : deliveries) {
            Objects.requireNonNull(d);
            if (!deliveryIds.add(d.deliveryId())) {
                throw new IllegalStateException(
                    "DUPLICATE_DELIVERY_ID"
                );
            }
            Order event=Objects.requireNonNull(d.order());
            Order previous=current.putIfAbsent(
                event.logicalKey(),event
            );
            if (previous!=null) {
                if (!previous.equals(event)) {
                    // Different revision or same-revision
                    // payload conflict needs an approved
                    // source revision/CAS protocol.
                    throw new IllegalStateException(
                        "SOURCE_VERSION_OR_PAYLOAD_CONFLICT"
                    );
                }
                replays++;
            }
        }
        List<Order> sorted=new ArrayList<>(current.values());
        sorted.sort(Comparator.comparing(
            Order::logicalKey
        ));
        return new CanonicalSnapshot(
            sorted,deliveries.size(),replays
        );
    }

    static Order order(
        int n,String customer,String status,
        long amount,long lagMinutes
    ) {
        String id=String.format(Locale.ROOT,"E%02d",n);
        Instant eventAt=OffsetDateTime.parse(
            "2026-12-10T08:00:00+07:00"
        ).toInstant().plus(
            Duration.ofMinutes(n)
        );
        return new Order(
            "T1","ORDERS_A","B20261210",
            id,1L,customer,status,
            BigDecimal.valueOf(amount),
            eventAt,
            eventAt.plus(
                Duration.ofMinutes(lagMinutes)
            ),
            "synthetic-payload-"+id
        );
    }

    static List<Delivery> rawFixture() {
        List<Order> canonical=List.of(
            order(1,"C01","PAID",100,2),
            order(2,"C02","PAID",200,1),
            order(3," ","PAID",150,4),
            order(4,"C04","PAID",80,3),
            order(5,"C05","PAID",-20,5),
            order(6,"C06","PENDING",60,30),
            order(7,"C07","REFUNDED",-40,2),
            order(8,"C08","CANCELLED",0,1),
            order(9,"C09","PAID",90,3),
            order(10,"C10","PAID",110,4),
            order(11,null,"PENDING",50,25),
            order(12,"C12","PAID",75,-2),
            order(13,"C13","UNKNOWN_CODE",120,5),
            order(14,"C14","PAID",130,2),
            order(15,"C15","PAID",140,18)
        );
        List<Delivery> raw=new ArrayList<>();
        Map<String,Order> byId=new HashMap<>();
        for (Order e : canonical) {
            byId.put(e.id(),e);
            raw.add(new Delivery(
                "DELIVERY-"+e.id(),e
            ));
        }
        raw.add(new Delivery(
            "REPLAY-E04",byId.get("E04")
        ));
        raw.add(new Delivery(
            "REPLAY-E07",byId.get("E07")
        ));
        return List.copyOf(raw);
    }

    static Set<String> expectedSourceKeys() {
        Set<String> expected=new LinkedHashSet<>();
        for (int n=1; n<=16; n++) {
            String id=String.format(Locale.ROOT,"E%02d",n);
            expected.add(
                "T1|ORDERS_A|B20261210|"+id
            );
        }
        return Set.copyOf(expected);
    }

    static List<QualityRule> rules(
        boolean injectFailure
    ) {
        return List.of(
            new CustomerRule(),
            new StatusRule(),
            new AmountRule(),
            injectFailure
                ? new FaultingTimelinessRule()
                : new TimelinessRule()
        );
    }

    static String evaluationKey(
        RunContext c,Order e,QualityRule rule
    ) {
        return c.runId()+"|"+c.sourceSnapshotId()
            +"|"+e.logicalKey()
            +"|rev"+e.revision()
            +"|"+c.ruleSetVersion()
            +"|"+rule.id()+"@"+rule.version();
    }

    static Receipt executeRule(
        QualityRule rule,Order e,RunContext c
    ) {
        String key=evaluationKey(c,e,rule);
        try {
            Decision decision=Objects.requireNonNull(
                rule.evaluate(e,c)
            );
            return new Receipt(
                key,e.logicalKey(),
                rule.id(),rule.version(),
                ExecState.SUCCEEDED,
                decision,null
            );
        } catch (TemporaryRuleFailure error) {
            return new Receipt(
                key,e.logicalKey(),
                rule.id(),rule.version(),
                ExecState.RETRYABLE_FAILURE,
                null,"DEPENDENCY_TEMPORARY"
            );
        } catch (RuntimeException error) {
            // A code/config failure is NOT a data FAIL.
            return new Receipt(
                key,e.logicalKey(),
                rule.id(),rule.version(),
                ExecState.PERMANENT_FAILURE,
                null,"RULE_EXECUTION_ERROR"
            );
        }
    }

    record ShardResult(
        List<Receipt> receipts,
        Set<String> logicalKeys,
        BigDecimal amountVnd,
        BigDecimal paidAmountVnd
    ) {
        ShardResult {
            receipts=List.copyOf(receipts);
            logicalKeys=Set.copyOf(logicalKeys);
        }
    }

    static ShardResult evaluateShard(
        List<Order> localOrders,
        List<QualityRule> rules,
        RunContext context
    ) {
        List<Receipt> receipts=new ArrayList<>();
        Set<String> keys=new HashSet<>();
        BigDecimal allAmount=BigDecimal.ZERO;
        BigDecimal paidAmount=BigDecimal.ZERO;

        for (Order e : localOrders) {
            if (!keys.add(e.logicalKey())) {
                throw new IllegalStateException(
                    "DUPLICATE_EVENT_WITHIN_SHARD"
                );
            }
            // Exact BigDecimal in VND; no intermediate
            // rounding, no mutable global counters.
            allAmount=allAmount.add(e.amountVnd());
            if ("PAID".equals(e.status())) {
                paidAmount=paidAmount.add(e.amountVnd());
            }
            for (QualityRule rule : rules) {
                receipts.add(
                    executeRule(rule,e,context)
                );
            }
        }
        return new ShardResult(
            receipts,keys,allAmount,paidAmount
        );
    }

    static List<List<Order>> partition(
        List<Order> orders,int shardCount
    ) {
        if (shardCount<1 || shardCount>32) {
            throw new IllegalArgumentException(
                "SHARD_COUNT_OUTSIDE_DEMO_BOUND"
            );
        }
        List<List<Order>> shards=new ArrayList<>();
        for (int s=0; s<shardCount; s++) {
            shards.add(new ArrayList<>());
        }
        for (Order e : orders) {
            int numericId=Integer.parseInt(
                e.id().substring(1)
            );
            int shard=Math.floorMod(
                numericId,shardCount
            );
            shards.get(shard).add(e);
        }
        List<List<Order>> frozen=new ArrayList<>();
        for (List<Order> shard : shards) {
            frozen.add(List.copyOf(shard));
        }
        return List.copyOf(frozen);
    }

    static List<ShardResult> evaluateParallel(
        List<Order> orders,
        List<QualityRule> rules,
        RunContext context,
        int workerCount,
        int shardCount
    ) throws InterruptedException, ExecutionException {
        if (workerCount<1 || workerCount>32) {
            throw new IllegalArgumentException(
                "WORKER_COUNT_OUTSIDE_DEMO_BOUND"
            );
        }
        List<List<Order>> shards=partition(
            orders,shardCount
        );
        // Bounded example: <=32 submitted shard tasks
        // and a queue that can hold all demo tasks.
        ThreadPoolExecutor executor=
            new ThreadPoolExecutor(
                workerCount,workerCount,
                0L,TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(32),
                new ThreadPoolExecutor.AbortPolicy()
            );
        try {
            List<Future<ShardResult>> futures=
                new ArrayList<>();
            for (List<Order> shard : shards) {
                Callable<ShardResult> task=() ->
                    evaluateShard(
                        shard,rules,context
                    );
                futures.add(executor.submit(task));
            }
            List<ShardResult> results=new ArrayList<>();
            // Gather in deterministic shard-ID order,
            // irrespective of task completion order.
            for (Future<ShardResult> future : futures) {
                results.add(future.get());
            }
            return List.copyOf(results);
        } finally {
            // On failure, interrupt unfinished tasks.
            // All submitted tasks are pure and in-memory.
            executor.shutdownNow();
        }
    }

    static Action decideForEvent(
        List<Receipt> receipts,
        List<QualityRule> rules
    ) {
        Map<String,Receipt> actual=new HashMap<>();
        Set<String> expectedRuleIds=new HashSet<>();
        for (QualityRule rule : rules) {
            if (!expectedRuleIds.add(rule.id())) {
                throw new IllegalStateException(
                    "DUPLICATE_RULE_IN_CATALOG"
                );
            }
        }
        for (Receipt r : receipts) {
            if (actual.putIfAbsent(
                    r.ruleId(),r)!=null) {
                return Action.HOLD_FOR_EVIDENCE;
            }
        }
        if (!actual.keySet().equals(expectedRuleIds)) {
            return Action.RETRY_EVALUATION;
        }
        for (Receipt r : actual.values()) {
            if (r.state()!=ExecState.SUCCEEDED) {
                return r.state()==ExecState.RETRYABLE_FAILURE
                    ? Action.RETRY_EVALUATION
                    : Action.HOLD_FOR_EVIDENCE;
            }
        }

        Set<String> hard=Set.of(
            "CUSTOMER_REQUIRED",
            "STATUS_DOMAIN",
            "PAID_AMOUNT_POSITIVE"
        );
        boolean hardFail=false;
        boolean hardUnknown=false;
        boolean softIssue=false;
        for (Receipt r : actual.values()) {
            Outcome outcome=r.decision().outcome();
            if (hard.contains(r.ruleId())) {
                if (outcome==Outcome.FAIL) {
                    hardFail=true;
                } else if (
                    outcome==Outcome.INSUFFICIENT_DATA
                ) {
                    hardUnknown=true;
                }
            } else if (r.ruleId().equals(
                    "ARRIVAL_WITHIN_15M")) {
                if (outcome==Outcome.FAIL
                    || outcome==Outcome.INSUFFICIENT_DATA) {
                    softIssue=true;
                }
            }
        }
        if (hardFail) return Action.QUARANTINE;
        if (hardUnknown) return Action.HOLD_FOR_EVIDENCE;
        if (softIssue) return Action.ACCEPT_WITH_ALERT;
        return Action.ACCEPT;
    }

    record Report(
        int sourceExpected,
        int arrivedCanonical,
        int rawDeliveries,
        int replayDeliveries,
        int expectedChecks,
        int trustedChecks,
        int executionFailures,
        int ruleFailInstances,
        int distinctBadLogicalEvents,
        BigDecimal canonicalAmount,
        BigDecimal paidAmount,
        Set<String> sourceMissing,
        Set<String> missingTrustedChecks,
        Map<Outcome,Long> outcomes,
        Map<Action,Integer> actions,
        List<Receipt> receipts,
        boolean publishEligible
    ) {
        Report {
            sourceMissing=Set.copyOf(sourceMissing);
            missingTrustedChecks=
                Set.copyOf(missingTrustedChecks);
            outcomes=Map.copyOf(outcomes);
            actions=Map.copyOf(actions);
            receipts=List.copyOf(receipts);
        }
    }

    static Report run(
        List<Delivery> raw,
        Set<String> sourceExpected,
        List<QualityRule> rules,
        RunContext context,
        int workers,
        int shards
    ) throws InterruptedException, ExecutionException {
        CanonicalSnapshot input=canonicalize(raw);

        Set<String> expectedEvaluationKeys=
            new HashSet<>();
        for (Order e : input.orders()) {
            for (QualityRule rule : rules) {
                if (!expectedEvaluationKeys.add(
                        evaluationKey(context,e,rule))) {
                    throw new IllegalStateException(
                        "DUPLICATE_EXPECTED_CHECK"
                    );
                }
            }
        }

        List<ShardResult> parts=evaluateParallel(
            input.orders(),rules,context,
            workers,shards
        );

        // Single-threaded, deterministic merge;
        // no shared mutable state between workers.
        Map<String,Receipt> actualByKey=new HashMap<>();
        Set<String> actualLogicalKeys=new HashSet<>();
        BigDecimal total=BigDecimal.ZERO;
        BigDecimal paid=BigDecimal.ZERO;

        for (ShardResult part : parts) {
            for (String key : part.logicalKeys()) {
                if (!actualLogicalKeys.add(key)) {
                    throw new IllegalStateException(
                        "LOGICAL_EVENT_IN_MULTIPLE_SHARDS"
                    );
                }
            }
            total=total.add(part.amountVnd());
            paid=paid.add(part.paidAmountVnd());
            for (Receipt r : part.receipts()) {
                if (!expectedEvaluationKeys.contains(
                        r.evaluationKey())) {
                    throw new IllegalStateException(
                        "UNEXPECTED_RULE_RESULT"
                    );
                }
                Receipt old=actualByKey.putIfAbsent(
                    r.evaluationKey(),r
                );
                if (old!=null) {
                    throw new IllegalStateException(
                        old.equals(r)
                          ? "DUPLICATE_EVAL_RECEIPT"
                          : "CONFLICTING_EVAL_RECEIPT"
                    );
                }
            }
        }

        if (actualLogicalKeys.size()
            !=input.orders().size()) {
            throw new IllegalStateException(
                "SHARD_DID_NOT_COVER_CANONICAL_INPUT"
            );
        }

        Set<String> unexpectedSource=
            new HashSet<>(actualLogicalKeys);
        unexpectedSource.removeAll(sourceExpected);
        if (!unexpectedSource.isEmpty()) {
            throw new IllegalStateException(
                "UNEXPECTED_SOURCE_LOGICAL_KEYS"
            );
        }
        Set<String> sourceMissing=
            new HashSet<>(sourceExpected);
        sourceMissing.removeAll(actualLogicalKeys);

        Set<String> trustedKeys=new HashSet<>();
        Set<String> badEvents=new HashSet<>();
        Map<Outcome,Long> outcomeCounts=
            new EnumMap<>(Outcome.class);
        for (Outcome outcome : Outcome.values()) {
            outcomeCounts.put(outcome,0L);
        }
        Map<String,List<Receipt>> byLogical=
            new HashMap<>();
        int technicalFailures=0;
        int failInstances=0;

        for (Receipt r : actualByKey.values()) {
            byLogical.computeIfAbsent(
                r.logicalKey(),
                ignored -> new ArrayList<>()
            ).add(r);

            if (r.state()!=ExecState.SUCCEEDED) {
                technicalFailures++;
                continue;
            }
            trustedKeys.add(r.evaluationKey());
            Outcome outcome=r.decision().outcome();
            outcomeCounts.merge(outcome,1L,Long::sum);
            if (outcome==Outcome.FAIL) {
                failInstances++;
                badEvents.add(r.logicalKey());
            }
        }

        Set<String> missingTrusted=
            new HashSet<>(expectedEvaluationKeys);
        missingTrusted.removeAll(trustedKeys);

        Map<Action,Integer> actions=
            new EnumMap<>(Action.class);
        for (Order e : input.orders()) {
            Action action=decideForEvent(
                byLogical.getOrDefault(
                    e.logicalKey(),List.of()
                ),rules
            );
            actions.merge(action,1,Integer::sum);
        }

        List<Receipt> orderedReceipts=
            new ArrayList<>(actualByKey.values());
        orderedReceipts.sort(Comparator.comparing(
            Receipt::evaluationKey
        ));

        boolean canPublish=
            sourceMissing.isEmpty()
            && missingTrusted.isEmpty()
            && technicalFailures==0
            && actions.getOrDefault(
                Action.QUARANTINE,0
            )==0
            && actions.getOrDefault(
                Action.HOLD_FOR_EVIDENCE,0
            )==0
            && actions.getOrDefault(
                Action.RETRY_EVALUATION,0
            )==0;

        return new Report(
            sourceExpected.size(),
            actualLogicalKeys.size(),
            input.rawDeliveries(),
            input.replayDeliveries(),
            expectedEvaluationKeys.size(),
            trustedKeys.size(),
            technicalFailures,
            failInstances,
            badEvents.size(),
            total,paid,
            sourceMissing,missingTrusted,
            outcomeCounts,actions,
            orderedReceipts,canPublish
        );
    }

    static void check(boolean ok,String reason) {
        if (!ok) throw new AssertionError(reason);
    }

    static int actions(Report r,Action action) {
        return r.actions().getOrDefault(action,0);
    }

    static long outcomes(Report r,Outcome outcome) {
        return r.outcomes().getOrDefault(outcome,0L);
    }

    static void assertBaseline(Report r) {
        check(r.sourceExpected()==16,
            "source expected=16");
        check(r.arrivedCanonical()==15,
            "canonical arrived=15");
        check(r.rawDeliveries()==17,
            "raw=17");
        check(r.replayDeliveries()==2,
            "replays=2");
        check(r.sourceMissing().size()==1,
            "one missing source event");
        check(
            r.sourceMissing().iterator().next()
                .endsWith("|E16"),
            "source missing E16"
        );
        check(r.expectedChecks()==60,"expected=60");
        check(r.trustedChecks()==60,"trusted=60");
        check(r.executionFailures()==0,
            "zero execution failures");
        check(r.missingTrustedChecks().isEmpty(),
            "no missing rule decision");
        check(r.receipts().size()==60,
            "sixty unique receipts");
        check(outcomes(r,Outcome.PASS)==47L,
            "47 P");
        check(outcomes(r,Outcome.FAIL)==7L,
            "7 F");
        check(outcomes(
            r,Outcome.INSUFFICIENT_DATA
        )==2L,"2 U");
        check(outcomes(
            r,Outcome.NOT_APPLICABLE
        )==4L,"4 NA");
        check(r.ruleFailInstances()==7,
            "seven rule FAIL instances");
        check(r.distinctBadLogicalEvents()==6,
            "six bad logical events");
        check(r.canonicalAmount().compareTo(
            BigDecimal.valueOf(1245)
        )==0,"canonical amount=1245");
        check(r.paidAmount().compareTo(
            BigDecimal.valueOf(1055)
        )==0,"paid amount=1055");
        check(actions(r,Action.QUARANTINE)==4,
            "four quarantined");
        check(actions(
            r,Action.ACCEPT_WITH_ALERT
        )==3,"three accepted with alert");
        check(actions(r,Action.ACCEPT)==8,
            "eight accepted");
        check(actions(r,Action.RETRY_EVALUATION)==0,
            "no retries");
        check(actions(r,Action.HOLD_FOR_EVIDENCE)==0,
            "no holds");
        check(!r.publishEligible(),
            "cannot publish when E16 missing");
    }

    public static void main(String[] args)
        throws Exception {

        List<Delivery> raw=rawFixture();
        Set<String> expected=expectedSourceKeys();
        RunContext context=new RunContext(
            "DQ-PARALLEL-R1","CANONICAL-S1",
            "rules-v1","P1"
        );
        List<QualityRule> normal=rules(false);

        // This is the same logical run evaluated in
        // memory with different scheduling layouts.
        Report sequential=run(
            raw,expected,normal,context,1,3
        );
        Report parallelTwo=run(
            raw,expected,normal,context,2,5
        );
        Report parallelFour=run(
            raw,expected,normal,context,4,7
        );

        assertBaseline(sequential);
        assertBaseline(parallelTwo);
        assertBaseline(parallelFour);
        check(sequential.equals(parallelTwo),
            "same logical report for 1 vs 2 workers");
        check(sequential.equals(parallelFour),
            "same logical report for 1 vs 4 workers");

        BigDecimal rawAmount=BigDecimal.ZERO;
        for (Delivery delivery : raw) {
            rawAmount=rawAmount.add(
                delivery.order().amountVnd()
            );
        }
        check(rawAmount.compareTo(
            BigDecimal.valueOf(1285)
        )==0,"raw delivery amount=1285");

        Report injected=run(
            raw,expected,rules(true),context,4,7
        );
        check(injected.expectedChecks()==60,
            "fault cannot change expected checks");
        check(injected.trustedChecks()==59,
            "one rule result missing due to error");
        check(injected.executionFailures()==1,
            "one transient execution failure");
        check(injected.missingTrustedChecks().size()==1,
            "one incomplete trusted evaluation");
        check(outcomes(injected,Outcome.PASS)==46L,
            "the missing E09 check was a PASS");
        check(outcomes(injected,Outcome.FAIL)==7L,
            "no manufactured data FAIL");
        check(outcomes(
            injected,Outcome.INSUFFICIENT_DATA
        )==2L,"data U remains two");
        check(outcomes(
            injected,Outcome.NOT_APPLICABLE
        )==4L,"data NA remains four");
        check(actions(
            injected,Action.RETRY_EVALUATION
        )==1,"incomplete E09 -> retry");
        check(actions(injected,Action.ACCEPT)==7,
            "one fewer accepted record");
        check(actions(
            injected,Action.ACCEPT_WITH_ALERT
        )==3,"existing alert records unchanged");
        check(actions(
            injected,Action.QUARANTINE
        )==4,"hard data FAIL count unchanged");
        check(!injected.publishEligible(),
            "technical failure cannot publish");

        System.out.println(
            "source expected=16 arrived=15 "
            +"raw=17 replays=2 missing=E16"
        );
        System.out.println(
            "rule expected=60 trusted=60 "
            +"P=47 F=7 U=2 NA=4 badEvents=6"
        );
        System.out.println(
            "amount=1245 paidAmount=1055 "
            +"rawAmount=1285 VND"
        );
        System.out.println(
            "worker/shard layouts 1/3,2/5,4/7 "
            +"have identical logical reports"
        );
        System.out.println(
            "fault injection: trusted=59 missing=1 "
            +"retryable=1 no added data FAIL"
        );
        System.out.println(
            "batch publication=REJECT due source E16"
        );
    }
}
```

### 9.2. Expected Output From Assertions (Not Live Execution Logs)

```text
source expected=16 arrived=15 raw=17 replays=2 missing=E16
rule expected=60 trusted=60 P=47 F=7 U=2 NA=4 badEvents=6
amount=1245 paidAmount=1055 rawAmount=1285 VND
worker/shard layouts 1/3,2/5,4/7 have identical logical reports
fault injection: trusted=59 missing=1 retryable=1 no added data FAIL
batch publication=REJECT due source E16
```

Save as `ParallelDqCorrectnessDemo.java` and run under JDK 17:

```text
javac ParallelDqCorrectnessDemo.java
java ParallelDqCorrectnessDemo
```

This program **has not been executed or benchmarked** against production databases or brokers. The output above shows **what the assertions expect**, not measured speed, GC, or P99 behavior over live infrastructure.

### 9.3. Guarantees Modeled by the Program

- `Order` is an immutable Java record carrying `BigDecimal`/`Instant` with no mutable `List`.
- Canonicalization executes **before** sharding, catches conflicts, and tracks raw replays separately.
- Expected source keys derive from the manifest model, **never** from arrived/raw counts.
- Expected evaluation keys are materialized prior to task submission; worker crashes cannot alter denominators.
- Tasks build only **local** `List<Receipt>`, `Set<logicalKey>`, and `BigDecimal` sums—zero shared `int++`.
- The executor caps concurrency with a bounded `ArrayBlockingQueue` and fixed thread pool rather than spawning one thread per event.
- `Future.get()` acts as the local task barrier; execution failures map to explicit technical states.
- The reducer checks logical/evaluation key uniqueness rather than doing silent last-write-wins.
- Only `SUCCEEDED` receipts contribute rule outcomes; errors leave missing trusted decisions triggering `RETRY`.
- Reports sort receipts by `evaluationKey` and verify deep structural equality across worker/shard layouts.
- `publishEligible=false` catches missing E16 (plus HARD FAILs), separating measurement completion from source completion.

### 9.4. Limitations of the Demo Program

| Present in Demo | Needed in Production |
| --- | --- |
| Synthetic immutable source manifest | Signed/versioned producer manifest and independent scheduler proof. |
| Single source revision per logical event | CDC revisions, same-revision conflicts, CAS current state, and retractions. |
| Zero external reference dependencies | Snapshot/valid-time lookups, readiness gates, timeouts/circuit breakers, bitemporal consistency. |
| Deterministic per-row checks | Stateful sequence/window checks anchored to producer epochs/partitions. |
| Single-process bounded thread pool | Distributed leases/fencing tokens, worker restarts, partial task recovery. |
| Immutable lists returned over Futures | Durable expected/attempt/trusted result ledgers, transactions, and indexes. |
| `Future.get` without production SLA deadlines | Per-task/run deadlines, bounded retries/backoff, poison-pill isolation. |
| One-shot in-memory reconciliation | Multi-node duplicate/stale checks, signed evidence, durable publication barriers. |
| Exact local `BigDecimal` sums | Currency/unit contracts, overflow/rounding, independent accuracy ledgers. |
| Action counts inside `Report` | Atomic decision/outbox/inbox persistence and consumer-applied generation verification. |
| Three static worker/shard configurations | Soak, chaos, race, and stress tests over many seeds, nodes, and skew distributions. |

**Note:** comparing three layouts reuses the **same `runId` in RAM** to verify identical logical reports; in production, never write three runs under one authoritative identity without attempt IDs, leases, and idempotent reconciliation.

### 9.5. Why Does Java `Report.equals` Work Here?

`Report` is a record wrapping immutable maps, sets, and sorted `List<Receipt>`. `Set.equals` and `Map.equals` ignore iteration order, receipts sort by stable `evaluationKey`, and fixture `BigDecimal`s share scale via `valueOf(long)` with zero intermediate rounding. Embedding `Instant.now()` or random UUIDs into receipts would break structural equality even when outcomes match. Production determinism should compare a **canonical semantic projection** rather than operational timestamps or worker hostnames.

### 9.6. Fail-Closed Without Fabricating Data `FAIL`s

In the injected failure scenario, E09 legitimately passes timeliness. `FaultingTimelinessRule` throws `TemporaryRuleFailure`, so `executeRule` returns `RETRYABLE_FAILURE` with `decision=null`. The report records `expected=60, trusted=59, missing=1, outcomes P46/F7/U2/N4`, shifting E09 from `ACCEPT` to `RETRY_EVALUATION`. Turning that caught exception into `Decision(FAIL)` inflates FAIL to 8 **without data proof**; returning `PASS` fakes completion. Both corrupt truth.

## 10. PostgreSQL: Source Manifests, Raw Attempts, and Canonical Snapshots

To verify Java invariants in SQL and demonstrate **durable data contracts**, we use schema `dq_parallel`. Statements below form an **isolated lab-schema fixture** with no production authority; reset cleanly between runs, noting `PRIMARY KEY`s reject duplicates instead of overwriting silently.

### 10.1. Independent Expected Source Keys

```sql
CREATE SCHEMA IF NOT EXISTS dq_parallel;

CREATE TABLE dq_parallel.producer_manifests (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    manifest_id text NOT NULL,
    sealed boolean NOT NULL,
    verified boolean NOT NULL,
    cutoff_at timestamptz NOT NULL,
    expected_logical_count bigint NOT NULL
        CHECK (expected_logical_count>=0),
    PRIMARY KEY (
        tenant_id,source_system,batch_id,manifest_id
    )
);

CREATE TABLE dq_parallel.expected_events (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    manifest_id text NOT NULL,
    event_id text NOT NULL,
    PRIMARY KEY (
        tenant_id,source_system,batch_id,
        manifest_id,event_id
    ),
    FOREIGN KEY (
        tenant_id,source_system,batch_id,manifest_id
    ) REFERENCES dq_parallel.producer_manifests (
        tenant_id,source_system,batch_id,manifest_id
    )
);

INSERT INTO dq_parallel.producer_manifests (
    tenant_id,source_system,batch_id,manifest_id,
    sealed,verified,cutoff_at,expected_logical_count
)
VALUES (
    'T1','ORDERS_A','B20261210','M1',
    true,true,'2026-12-10 12:00:00+07',16
);

INSERT INTO dq_parallel.expected_events (
    tenant_id,source_system,batch_id,
    manifest_id,event_id
)
SELECT
    'T1','ORDERS_A','B20261210','M1',
    'E'||LPAD(n::text,2,'0')
FROM generate_series(1,16) AS series(n);
```

Here `sealed=true, verified=true` is a **fixture assumption**, not real verification proven by an `INSERT`. Production requires verifying producer signatures/checkpoints, sequence/keyspaces, timestamps/cutoffs, and tenant/partition authority.

### 10.2. Landing Table Storing Every Delivery Attempt

```sql
CREATE TABLE dq_parallel.raw_deliveries (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    delivery_id text NOT NULL,
    event_id text NOT NULL,
    source_revision bigint NOT NULL
        CHECK (source_revision>=1),
    customer_id text,
    status text,
    amount_vnd numeric(18,0) NOT NULL,
    event_at timestamptz NOT NULL,
    received_at timestamptz NOT NULL,
    payload_fingerprint text NOT NULL,
    PRIMARY KEY (
        tenant_id,source_system,batch_id,delivery_id
    )
);

CREATE INDEX raw_dq_logical_idx
ON dq_parallel.raw_deliveries (
    tenant_id,source_system,batch_id,
    event_id,source_revision,received_at
);
```

`delivery_id` identifies an at-least-once delivery attempt, not a business event. Retries carry new delivery IDs sharing stable logical key, revision, and payload. In production, derive `payload_fingerprint` from signed canonical source digests rather than unverified arbitrary strings.

### 10.3. Loading 15 Original Deliveries Plus 2 Retries

```sql
WITH fixture (
    n,customer_id,status,amount_vnd,lag_minutes
) AS (
    VALUES
      (1,'C01'::text,'PAID'::text,100::numeric,2),
      (2,'C02','PAID',200,1),
      (3,' ','PAID',150,4),
      (4,'C04','PAID',80,3),
      (5,'C05','PAID',-20,5),
      (6,'C06','PENDING',60,30),
      (7,'C07','REFUNDED',-40,2),
      (8,'C08','CANCELLED',0,1),
      (9,'C09','PAID',90,3),
      (10,'C10','PAID',110,4),
      (11,NULL::text,'PENDING',50,25),
      (12,'C12','PAID',75,-2),
      (13,'C13','UNKNOWN_CODE',120,5),
      (14,'C14','PAID',130,2),
      (15,'C15','PAID',140,18)
)
INSERT INTO dq_parallel.raw_deliveries (
    tenant_id,source_system,batch_id,
    delivery_id,event_id,source_revision,
    customer_id,status,amount_vnd,
    event_at,received_at,payload_fingerprint
)
SELECT
    'T1','ORDERS_A','B20261210',
    'D-E'||LPAD(n::text,2,'0'),
    'E'||LPAD(n::text,2,'0'),
    1,customer_id,status,amount_vnd,
    '2026-12-10 08:00:00+07'::timestamptz
        + n*INTERVAL '1 minute',
    '2026-12-10 08:00:00+07'::timestamptz
        + (n+lag_minutes)*INTERVAL '1 minute',
    'synthetic-payload-E'||LPAD(n::text,2,'0')
FROM fixture;

INSERT INTO dq_parallel.raw_deliveries (
    tenant_id,source_system,batch_id,
    delivery_id,event_id,source_revision,
    customer_id,status,amount_vnd,
    event_at,received_at,payload_fingerprint
)
SELECT
    tenant_id,source_system,batch_id,
    'REPLAY-'||event_id,
    event_id,source_revision,customer_id,status,
    amount_vnd,event_at,
    received_at+INTERVAL '1 minute',
    payload_fingerprint
FROM dq_parallel.raw_deliveries
WHERE tenant_id='T1'
  AND source_system='ORDERS_A'
  AND batch_id='B20261210'
  AND event_id IN ('E04','E07')
  AND delivery_id LIKE 'D-E%';
```

This creates **17 raw rows** where E04 and E07 each have two deliveries yet remain one logical event per ID. Retries intentionally arrive 1 minute after initial delivery; never replace `first_ingested_at` with retry arrival times or sum retry amounts as second orders.

### 10.4. Detecting Same-Revision Payload Conflicts Before Picking Rows

```sql
SELECT
    tenant_id,source_system,batch_id,
    event_id,source_revision,
    COUNT(*) AS delivery_attempts,
    COUNT(DISTINCT payload_fingerprint)
        AS fingerprint_variants
FROM dq_parallel.raw_deliveries
WHERE tenant_id='T1'
  AND source_system='ORDERS_A'
  AND batch_id='B20261210'
GROUP BY
    tenant_id,source_system,batch_id,
    event_id,source_revision
HAVING COUNT(DISTINCT payload_fingerprint)>1
ORDER BY event_id,source_revision;
```

Expect **0 conflict rows** in the fixture. Note `COUNT(DISTINCT payload_fingerprint)` alone neither guarantees cryptographic integrity nor field-level equality if digests are missing, synthetic, or collide; production requires deterministic canonical digests, trusted producer signatures, and schema validation. Conflicts trigger quarantine and owner review—never `MAX(amount)` or last-delivery-wins.

### 10.5. Selecting One Canonical Event and First Arrival

```sql
CREATE VIEW dq_parallel.canonical_fixture_events AS
WITH ranked AS (
    SELECT
        d.*,
        MIN(received_at) OVER (
            PARTITION BY
                tenant_id,source_system,batch_id,
                event_id,source_revision
        ) AS first_ingested_at,
        ROW_NUMBER() OVER (
            PARTITION BY
                tenant_id,source_system,batch_id,
                event_id,source_revision
            ORDER BY received_at,delivery_id
        ) AS delivery_rank
    FROM dq_parallel.raw_deliveries AS d
    WHERE source_revision=1
)
SELECT
    tenant_id,source_system,batch_id,
    event_id,source_revision,customer_id,status,
    amount_vnd,event_at,first_ingested_at,
    payload_fingerprint
FROM ranked
WHERE delivery_rank=1;
```

**Explicit limitation:** this view canonicalizes a fixture **assumed consistent at revision 1**. It does not select across revision 2 updates, block same-revision conflicts on its own, pin transaction snapshots, or verify accuracy. Production requires authoritative revision selection and conflict blocking prior to freezing canonical snapshots.

### 10.6. Verifying Three Distinct Denominators in SQL

```sql
SELECT
    (SELECT COUNT(*)
     FROM dq_parallel.expected_events
     WHERE tenant_id='T1'
       AND source_system='ORDERS_A'
       AND batch_id='B20261210'
       AND manifest_id='M1') AS expected_source,
    (SELECT COUNT(*)
     FROM dq_parallel.raw_deliveries
     WHERE tenant_id='T1'
       AND source_system='ORDERS_A'
       AND batch_id='B20261210') AS raw_deliveries,
    (SELECT COUNT(*)
     FROM dq_parallel.canonical_fixture_events
     WHERE tenant_id='T1'
       AND source_system='ORDERS_A'
       AND batch_id='B20261210') AS canonical_events,
    (SELECT SUM(amount_vnd)
     FROM dq_parallel.raw_deliveries
     WHERE tenant_id='T1'
       AND source_system='ORDERS_A'
       AND batch_id='B20261210') AS raw_amount_vnd,
    (SELECT SUM(amount_vnd)
     FROM dq_parallel.canonical_fixture_events
     WHERE tenant_id='T1'
       AND source_system='ORDERS_A'
       AND batch_id='B20261210') AS canonical_amount_vnd;
```

Expect `16 expected, 17 raw, 15 canonical, 1285 raw VND, 1245 canonical VND`. Even when a Java `LongAdder` reliably counts 17 raw deliveries, 17 cannot stand in for source completeness. If a broken view duplicates canonical E04/E07, SQL/Java conformance tests must block publication.

### 10.7. Two-Way Anti-Join: Expected Manifest vs Canonical Arrivals

```sql
WITH expected AS (
    SELECT e.tenant_id,e.source_system,
           e.batch_id,e.event_id
    FROM dq_parallel.expected_events AS e
    JOIN dq_parallel.producer_manifests AS m
      ON m.tenant_id=e.tenant_id
     AND m.source_system=e.source_system
     AND m.batch_id=e.batch_id
     AND m.manifest_id=e.manifest_id
    WHERE e.tenant_id='T1'
      AND e.source_system='ORDERS_A'
      AND e.batch_id='B20261210'
      AND e.manifest_id='M1'
      AND m.sealed AND m.verified
),
arrived AS (
    SELECT tenant_id,source_system,batch_id,event_id
    FROM dq_parallel.canonical_fixture_events
    WHERE tenant_id='T1'
      AND source_system='ORDERS_A'
      AND batch_id='B20261210'
),
missing AS (
    SELECT e.event_id
    FROM expected AS e
    LEFT JOIN arrived AS a
      ON a.tenant_id=e.tenant_id
     AND a.source_system=e.source_system
     AND a.batch_id=e.batch_id
     AND a.event_id=e.event_id
    WHERE a.event_id IS NULL
),
unexpected AS (
    SELECT a.event_id
    FROM arrived AS a
    WHERE NOT EXISTS (
        SELECT 1 FROM expected AS e
        WHERE e.tenant_id=a.tenant_id
          AND e.source_system=a.source_system
          AND e.batch_id=a.batch_id
          AND e.event_id=a.event_id
    )
)
SELECT
    (SELECT COUNT(*) FROM expected) AS expected,
    (SELECT COUNT(*) FROM arrived) AS arrived,
    (SELECT COUNT(*) FROM missing) AS missing,
    (SELECT COUNT(*) FROM unexpected) AS unexpected,
    (SELECT STRING_AGG(event_id,',' ORDER BY event_id)
     FROM missing) AS missing_ids;
```

Expected output: `16 / 15 / 1 / 0 / 'E16'`. Always assert **set equality**, never `expectedCount=actualCount` alone: one unexpected key cancels out one missing key in raw counts while corrupting the dataset.

### 10.8. Independent SQL Rule Oracle

```sql
WITH scoped AS (
    SELECT *
    FROM dq_parallel.canonical_fixture_events
    WHERE tenant_id='T1'
      AND source_system='ORDERS_A'
      AND batch_id='B20261210'
),
flags AS (
    SELECT
        event_id,
        CASE WHEN customer_id IS NULL
            OR BTRIM(customer_id)=''
          THEN 'FAIL' ELSE 'PASS'
        END AS customer_result,
        CASE WHEN status IS NULL
             OR status NOT IN (
                'PAID','PENDING','CANCELLED','REFUNDED'
             )
          THEN 'FAIL' ELSE 'PASS'
        END AS status_result,
        CASE
          WHEN status IS NULL
            OR status NOT IN (
                'PAID','PENDING','CANCELLED','REFUNDED'
            ) THEN 'INSUFFICIENT_DATA'
          WHEN status<>'PAID' THEN 'NOT_APPLICABLE'
          WHEN amount_vnd>0 THEN 'PASS'
          ELSE 'FAIL'
        END AS amount_result,
        CASE
          WHEN first_ingested_at<event_at
            THEN 'INSUFFICIENT_DATA'
          WHEN first_ingested_at>
               event_at+INTERVAL '15 minutes'
            THEN 'FAIL'
          ELSE 'PASS'
        END AS timeliness_result
    FROM scoped
),
rule_rows AS (
    SELECT
        f.event_id,
        v.rule_id,v.outcome
    FROM flags AS f
    CROSS JOIN LATERAL (
        VALUES
          ('CUSTOMER_REQUIRED',customer_result),
          ('STATUS_DOMAIN',status_result),
          ('PAID_AMOUNT_POSITIVE',amount_result),
          ('ARRIVAL_WITHIN_15M',timeliness_result)
    ) AS v(rule_id,outcome)
)
SELECT
    rule_id,
    COUNT(*) AS calculated_instances,
    COUNT(*) FILTER (WHERE outcome='PASS') AS p,
    COUNT(*) FILTER (WHERE outcome='FAIL') AS f,
    COUNT(*) FILTER (
        WHERE outcome='INSUFFICIENT_DATA'
    ) AS u,
    COUNT(*) FILTER (
        WHERE outcome='NOT_APPLICABLE'
    ) AS na
FROM rule_rows
GROUP BY rule_id
ORDER BY rule_id;
```

Expect the exact table `13/2, 14/1, 9/1/1/4, 11/3/1` from section `3.4`. Note that this query acts as an **oracle recalculating predicates directly on the fixture**, **not** proof that Java workers ran or persisted trusted results. Section 11 pairs expected check inventories with a receipt ledger to verify parallel execution completeness.

## 11. Durable Ledger: Expected → Attempts → Trusted Results → Seal

### 11.1. DDL for Runs and Rule Catalog

```sql
CREATE TABLE dq_parallel.dq_runs (
    run_id text PRIMARY KEY,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    source_snapshot_id text NOT NULL,
    producer_manifest_id text NOT NULL,
    rule_set_version text NOT NULL,
    reference_snapshot_id text NOT NULL,
    policy_version text NOT NULL,
    expected_check_count bigint NOT NULL
        CHECK (expected_check_count>=0),
    cutoff_at timestamptz NOT NULL,
    run_state text NOT NULL CHECK (
        run_state IN (
            'PLANNED','EVALUATING','RECONCILING',
            'SEALED','HELD','FAILED'
        )
    ),
    generation bigint NOT NULL CHECK (generation>0)
);

CREATE TABLE dq_parallel.rule_catalog (
    rule_set_version text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    dimension text NOT NULL,
    mandatory boolean NOT NULL,
    severity text NOT NULL CHECK (
        severity IN ('HARD','SOFT')
    ),
    PRIMARY KEY (
        rule_set_version,rule_id,rule_version
    )
);

INSERT INTO dq_parallel.rule_catalog (
    rule_set_version,rule_id,rule_version,
    dimension,mandatory,severity
)
VALUES
('rules-v1','CUSTOMER_REQUIRED','1',
 'COMPLETENESS',true,'HARD'),
('rules-v1','STATUS_DOMAIN','1',
 'VALIDITY',true,'HARD'),
('rules-v1','PAID_AMOUNT_POSITIVE','1',
 'VALIDITY',true,'HARD'),
('rules-v1','ARRIVAL_WITHIN_15M','1',
 'TIMELINESS',true,'SOFT');

INSERT INTO dq_parallel.dq_runs (
    run_id,tenant_id,source_system,batch_id,
    source_snapshot_id,producer_manifest_id,
    rule_set_version,reference_snapshot_id,
    policy_version,expected_check_count,
    cutoff_at,run_state,generation
)
VALUES (
    'DQ-PARALLEL-R1',
    'T1','ORDERS_A','B20261210',
    'CANONICAL-S1','M1','rules-v1',
    'NO_EXTERNAL_LOOKUPS','P1',60,
    '2026-12-10 12:00+07','PLANNED',1
);
```

This run manifest assumes frozen inputs, references, and rule catalogs. `CREATE TABLE` alone does not enforce immutability; production restricts `UPDATE`/`DELETE`, versions catalog approvals, and tracks ownership. When source/reference versions advance, create a new run/generation rather than editing mid-flight.

### 11.2. Materializing Expected Checks Before Workers Launch

```sql
CREATE TABLE dq_parallel.expected_checks (
    check_id text PRIMARY KEY,
    run_id text NOT NULL
        REFERENCES dq_parallel.dq_runs,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    source_snapshot_id text NOT NULL,
    event_id text NOT NULL,
    source_revision bigint NOT NULL,
    rule_set_version text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    reference_snapshot_id text NOT NULL,
    UNIQUE (
        run_id,tenant_id,source_system,batch_id,
        event_id,source_revision,rule_id,rule_version
    )
);

INSERT INTO dq_parallel.expected_checks (
    check_id,run_id,
    tenant_id,source_system,batch_id,
    source_snapshot_id,event_id,source_revision,
    rule_set_version,rule_id,rule_version,
    reference_snapshot_id
)
SELECT
    'DQ-PARALLEL-R1|'
        ||c.event_id||'|'||r.rule_id||'@'||r.rule_version,
    'DQ-PARALLEL-R1',
    c.tenant_id,c.source_system,c.batch_id,
    'CANONICAL-S1',c.event_id,c.source_revision,
    r.rule_set_version,r.rule_id,r.rule_version,
    'NO_EXTERNAL_LOOKUPS'
FROM dq_parallel.canonical_fixture_events AS c
CROSS JOIN dq_parallel.rule_catalog AS r
WHERE c.tenant_id='T1'
  AND c.source_system='ORDERS_A'
  AND c.batch_id='B20261210'
  AND r.rule_set_version='rules-v1'
  AND r.mandatory;
```

Expect **60 expected checks**. `check_id` is abbreviated for readability in this **single-tenant/source/batch/run fixture**; production keys must span **all** identifying dimensions (tenant/source/batch/event/revision/source snapshot/rule set/version/reference snapshot/run generation), typically via deterministic canonical keys/digests with collision guards. The composite `UNIQUE` constraint blocks duplicate check planning.

### 11.3. Attempt Ledger: Multiple Attempts Can Belong to One Check

```sql
CREATE TABLE dq_parallel.execution_attempts (
    attempt_id text PRIMARY KEY,
    check_id text NOT NULL
        REFERENCES dq_parallel.expected_checks,
    worker_id text NOT NULL,
    lease_token bigint NOT NULL,
    started_at timestamptz NOT NULL,
    finished_at timestamptz,
    execution_state text NOT NULL CHECK (
        execution_state IN (
            'RUNNING',
            'SUCCEEDED',
            'RETRYABLE_FAILURE',
            'PERMANENT_FAILURE'
        )
    ),
    safe_error_code text
);

CREATE INDEX dq_attempts_by_check
ON dq_parallel.execution_attempts (
    check_id,lease_token
);
```

`attempt_id` tracks one worker attempt. Retries add rows to `execution_attempts` without inflating business denominators. `lease_token` ties to storage-enforced fencing; merely storing the column without validating it on commit **will not** stop stale workers.

### 11.4. Trusted Result: Exactly One Authoritative Decision per Check

```sql
CREATE TABLE dq_parallel.trusted_results (
    check_id text PRIMARY KEY
        REFERENCES dq_parallel.expected_checks,
    source_snapshot_id text NOT NULL,
    rule_set_version text NOT NULL,
    reference_snapshot_id text NOT NULL,
    rule_version text NOT NULL,
    outcome text NOT NULL CHECK (
        outcome IN (
            'PASS','FAIL',
            'INSUFFICIENT_DATA','NOT_APPLICABLE'
        )
    ),
    reason_code text NOT NULL,
    evidence_ref text NOT NULL,
    committed_attempt_id text NOT NULL
        REFERENCES dq_parallel.execution_attempts,
    decision_fingerprint text NOT NULL,
    committed_at timestamptz NOT NULL
);
```

The primary key guarantees **at most one row per check**, yet alone **does not validate** rule/source/reference versions. Reconciliation joins against `expected_checks` and `dq_runs` checking every version and revision. Stronger production schemas enforce composite FKs linking `(check_id, committed_attempt_id)` so a result can reference only an attempt belonging to that **exact `check_id`**, paired with immutable signed evidence and fencing.

### 11.5. State Before Workers Write Results

```sql
SELECT
    COUNT(*) AS expected_checks,
    COUNT(t.check_id) AS trusted_results_present,
    COUNT(*) FILTER (
        WHERE t.check_id IS NULL
    ) AS missing_results,
    COUNT(*) FILTER (
        WHERE t.outcome='PASS'
    ) AS passed,
    COUNT(*) FILTER (
        WHERE t.outcome='FAIL'
    ) AS failed
FROM dq_parallel.expected_checks AS e
LEFT JOIN dq_parallel.trusted_results AS t
  ON t.check_id=e.check_id
 AND t.source_snapshot_id=e.source_snapshot_id
 AND t.rule_set_version=e.rule_set_version
 AND t.rule_version=e.rule_version
 AND t.reference_snapshot_id=e.reference_snapshot_id
WHERE e.run_id='DQ-PARALLEL-R1';
```

Right after planning checks but before persistence: `expected=60, trusted=0, missing=60, PASS=0, FAIL=0`. **Never** conclude “0 FAIL means clean data”. Even though `10.8` computes `47 PASS / 7 FAIL`, an oracle query never proves 60 worker checks ran and committed.

### 11.6. Injecting an E09 Timeout Without Fabricating a Data FAIL

```sql
INSERT INTO dq_parallel.execution_attempts (
    attempt_id,check_id,worker_id,lease_token,
    started_at,finished_at,
    execution_state,safe_error_code
)
VALUES (
    'ATT-E09-TIMELINESS-1',
    'DQ-PARALLEL-R1|E09|ARRIVAL_WITHIN_15M@1',
    'worker-3',7,
    '2026-12-10 12:00:00+07',
    '2026-12-10 12:00:05+07',
    'RETRYABLE_FAILURE',
    'DEPENDENCY_TEMPORARY'
);
```

Because no trusted outcome was inserted for E09, reconciliation keeps it as **`MISSING_RESULT`**, never treating `RETRYABLE_FAILURE` as data `FAIL`. If an attempt timed out after DB commit / lost ACK, retries must inspect existing trusted results and verify fingerprint/version before acting again.

### 11.7. Reconciliation Must Catch Both Missing and Stale Receipts

```sql
WITH checked AS (
    SELECT
        e.check_id,
        e.run_id,e.event_id,e.rule_id,
        t.check_id AS persisted_check_id,
        t.outcome,
        CASE
          WHEN t.check_id IS NULL
            THEN 'MISSING_RESULT'
          WHEN t.source_snapshot_id<>e.source_snapshot_id
            OR t.rule_set_version<>e.rule_set_version
            OR t.rule_version<>e.rule_version
            OR t.reference_snapshot_id<>e.reference_snapshot_id
            THEN 'STALE_RESULT'
          ELSE 'MATCHING_RECEIPT'
        END AS receipt_state
    FROM dq_parallel.expected_checks AS e
    LEFT JOIN dq_parallel.trusted_results AS t
      ON t.check_id=e.check_id
    WHERE e.run_id='DQ-PARALLEL-R1'
)
SELECT
    receipt_state,COUNT(*) AS check_count
FROM checked
GROUP BY receipt_state
ORDER BY receipt_state;
```

Before persisting results: `MISSING_RESULT=60`. Once 59 trusted matches exist and E09 holds only a retryable attempt: `MATCHING_RECEIPT=59, MISSING_RESULT=1`. Whenever persisted rows carry mismatched versions, segregate `STALE_RESULT` outside `P/F/U/N/A` counts. Also check for unexpected result keys/run IDs and conflicting fingerprints in storage rather than relying solely on `expected LEFT JOIN`.

### 11.8. Verifying Rule Coverage from Persisted Worker Receipts

Once workers persist all 60 trusted receipts:

```sql
SELECT
    e.rule_id,
    COUNT(*) AS expected_instances,
    COUNT(t.check_id) FILTER (
        WHERE t.source_snapshot_id=e.source_snapshot_id
          AND t.rule_set_version=e.rule_set_version
          AND t.reference_snapshot_id=e.reference_snapshot_id
          AND t.rule_version=e.rule_version
    ) AS trusted_matching_results,
    COUNT(*) FILTER (
        WHERE t.outcome='PASS'
          AND t.source_snapshot_id=e.source_snapshot_id
          AND t.rule_set_version=e.rule_set_version
          AND t.reference_snapshot_id=e.reference_snapshot_id
          AND t.rule_version=e.rule_version
    ) AS passed,
    COUNT(*) FILTER (
        WHERE t.outcome='FAIL'
          AND t.source_snapshot_id=e.source_snapshot_id
          AND t.rule_set_version=e.rule_set_version
          AND t.reference_snapshot_id=e.reference_snapshot_id
          AND t.rule_version=e.rule_version
    ) AS failed
FROM dq_parallel.expected_checks AS e
LEFT JOIN dq_parallel.trusted_results AS t
  ON t.check_id=e.check_id
WHERE e.run_id='DQ-PARALLEL-R1'
GROUP BY e.rule_id
ORDER BY e.rule_id;
```

Never query an empty result table and take `failed=0` as business PASS. Unlike oracle `10.8`, this inspects the **actual committed ledger**, which still requires expected-keyset reconciliation, zero conflicts, verified evidence, and fenced commit state prior to publication.

## 12. Distributed Correctness: Leases, CAS, and Exactly-Once Business Effects

### 12.1. Race: Stale Worker Commits After a New Worker Wins

```text
09:00 worker A leases check X / token 10
09:01 worker A freezes for 90 seconds
09:02 lease expires
09:02 worker B leases X / token 11
09:03 worker B commits trusted result for S2 / generation 2
09:04 worker A resumes and tries to commit S1 / token 10
```

JVM `synchronized` blocks cannot protect separate worker hosts racing here. Storage must reject A using a **fencing token** or generation CAS. When snapshots S1 and S2 differ, they must never mix under one authoritative generation without an explicit correction policy.

### 12.2. Versioned Claim / Lease State

Track per check:

```text
check_id
current_generation
lease_owner
lease_token (monotonically increasing)
lease_expires_at
state = PENDING / LEASED / COMMITTED / FAILED
trusted_result_fingerprint
```

Claiming updates owner/token conditionally on expected generation. Committing checks `WHERE check_id=? AND lease_token=? AND generation=? AND state='LEASED'`; zero updated rows signals a stale worker and aborts publication. Enforce lease expiration against the coordinator/DB clock rather than local worker clocks.

### 12.3. Transactional Results and Publication Barrier

```sql
-- Design outline, not a ready-made production procedure:
--
-- BEGIN;
-- SELECT ... FROM dq_parallel.dq_runs
--  WHERE run_id=:run_id FOR UPDATE;
-- ASSERT run_state='RECONCILING'
--        AND generation=:expected_generation;
-- ASSERT expected source/partition inventory reconciled;
-- ASSERT expected rule checks = matching trusted results;
-- ASSERT no source/rule/reference version conflict;
-- ASSERT approved quality thresholds and waiver policy;
-- INSERT immutable metric snapshot generation G;
-- INSERT atomic publication/outbox decision;
-- UPDATE run_state='SEALED' WHERE same generation;
-- COMMIT;
```

Here `ASSERT` represents **business precondition checks** implemented in stored procedures, transactions, or application logic under proper isolation. Reading `COUNT(*)` across uncoordinated transactions invites TOCTOU races; use serializable/locked transactions or frozen immutable inputs.

### 12.4. Atomic Decision and Outbox Persistence

```sql
CREATE TABLE dq_parallel.policy_decisions (
    decision_id text PRIMARY KEY,
    run_id text NOT NULL REFERENCES dq_parallel.dq_runs,
    generation bigint NOT NULL,
    scope_type text NOT NULL CHECK (
        scope_type IN ('EVENT','BATCH','PRODUCT')
    ),
    scope_key text NOT NULL,
    policy_version text NOT NULL,
    action text NOT NULL,
    reason_code text NOT NULL,
    evidence_ref text NOT NULL,
    created_at timestamptz NOT NULL,
    UNIQUE (
        run_id,generation,scope_type,
        scope_key,policy_version
    )
);

CREATE TABLE dq_parallel.policy_outbox (
    effect_key text PRIMARY KEY,
    decision_id text NOT NULL
        REFERENCES dq_parallel.policy_decisions,
    topic text NOT NULL,
    payload jsonb NOT NULL,
    created_at timestamptz NOT NULL,
    delivered_at timestamptz
);
```

Event decisions and batch publication gates sit at **two distinct scopes**; never synthesize a fake event E16 with NULL fields just to force four row FAILs or let a synthetic row stand in for batch rejection. `scope_type='BATCH'` models batch gates cleanly.

### 12.5. At-Least-Once Message Delivery, Exactly-Once Effect

```mermaid
sequenceDiagram
    participant W as DQ worker
    participant DB as Result/Decision DB
    participant O as Outbox publisher
    participant C as Consumer inbox
    W->>DB: Commit trusted result with check key/token
    DB-->>W: Commit succeeds
    W--xDB: ACK lost, worker restarts
    W->>DB: Retry same logical check
    DB-->>W: Same trusted result; no duplicate decision
    DB->>O: Atomic decision + outbox
    O->>C: Publish effect key, generation
    C->>C: Inbox dedup + apply business effect
    C-->>O: ACK
    O->>C: Retry same message
    C->>C: Duplicate effect key -> no-op
```

Never promise physical once-only network delivery. Instead guarantee **exactly-once business effect per stable generation/effect key** via atomic outboxes, consumer inbox deduplication, fencing, and reconciliation. An un-idempotent consumer can still apply duplicate effects even when DQ ledger tables contain one row.

### 12.6. The `ON CONFLICT DO NOTHING` Trap

```sql
-- Insufficient if used alone:
-- INSERT ... ON CONFLICT DO NOTHING;
```

If workers A and B submit conflicting outcomes/fingerprints for the same key, `DO NOTHING` silently keeps whichever raced in first. You must read back the committed row and compare **full semantic fingerprint/version/evidence**:

- Identical ⇒ valid idempotent replay (record separate attempt if audited).
- Differing ⇒ `DUPLICATE_CONFLICT`/incident (never last-writer-wins).
- Differing source/rule/reference generation ⇒ re-evaluate or publish a new generation under authority rather than overwriting.

### 12.7. Corrections and Retractions on Source Revisions

Suppose E05 (PAID `-20`) is corrected by its owner to `+20` in source revision 2:

```text
old current:
  amount sum 1245, paid sum 1055
  PAID_AMOUNT_POSITIVE F=1, P=9
  FAIL instances=7
  distinct bad events=6

new current after authorized revision:
  amount sum 1285, paid sum 1095
  PAID_AMOUNT_POSITIVE F=0, P=10
  FAIL instances=6
  distinct bad events=5

logical arrived events still 15
source E16 still missing
```

Net sum delta is `+20−(−20)=+40 VND`. Never add revision 2 as a 16th event; **retract the old contribution before adding the new one**, or rebuild materialized metrics. Downstream append-only financial ledgers need idempotent reversal/compensation events rather than silent in-place overwrites. Retain historical FAILs, first arrivals, and prior metric generations.

### 12.8. Approximate Results and Data Correctness

Large pipelines may compute approximate cardinality sketches for monitoring, yet **never** substitute approximate uniqueness on exact hard gates. Whenever shard histograms/sketches merge approximately, disclose algorithm, error bounds, sampling unit, seed/version, and applicability. Never round money across shards or average local p99s simply because multi-threading made exact aggregation harder.

## 13. Stateful Rules: Staying Correct When Context Spans Rows or Time

### 13.1. Never Replace Sequence Order with Task Completion Order

Suppose a producer emits along aggregate `(tenant,source,aggregate_id,producer_epoch)`:

```text
source sequence:  1, 2, 3, 4, 5
event time:       09:00,09:02,09:01,09:04,09:05
arrival order:    1, 3, 2, 5, 4
```

If contract enforces **non-decreasing event time by source sequence**, sequence 3 is a regression (`09:01 < 09:02` at seq 2). Meanwhile, out-of-order arrivals `1, 3, 2, 5, 4` are a **transport phenomenon** valid under at-least-once/multi-path delivery—never classify every arrival inversion as a source event-time fault.

Any worker writing:

```java
// BUG: "previous" reflects thread scheduling order,
// NOT producer source sequence order.
Order previous = lastSeen.getAndSet(current);
if (previous != null &&
    current.eventAt().isBefore(previous.eventAt())) {
    fail(current);
}
```

emits timing-dependent FAILs. `AtomicReference` avoids memory races without restoring business ordering.

### 13.2. Approach 1: An Ordered Lane Per Key

Keyed stateful processor:

```text
key=(tenant,source,producer_partition,producer_epoch)

state:
  last_committed_sequence
  last_committed_event_time
  pending_out_of_order_events
  watermark / expected sequence range
  state_generation / lease token

process next verified sequence
  compare event time to previous event-time
  emit typed result with sequence/evidence
  atomically advance durable checkpoint
```

Buffer out-of-order arrivals boundedly within allowed lateness, or emit `U/pending` while predecessors are missing—**never** treat whichever event happened to arrive last as authoritative predecessor. Where sequences may reset or skip, enforce explicit epoch and range contracts.

### 13.3. Approach 2: Contiguous Segments with Boundary State

Suppose an aggregate holds 1M events ordered reliably by sequence, split into:

```text
segment A: sequence 1..250000
segment B: sequence 250001..500000
segment C: sequence 500001..750000
segment D: sequence 750001..1000000
```

Each segment validates internal pairs and emits:

```text
first_event(sequence, event_time)
last_event(sequence, event_time)
internal_regression_count
internal_pair_evidence
sequence_coverage_manifest
```

The reducer then explicitly validates **all three cross-segment seams** (`A.last→B.first`, `B.last→C.first`, `C.last→D.first`) alongside contiguous sequence proofs. Summing internal regression counts alone **drops every boundary regression**.

### 13.4. Why Simple Count `SUM`s Break on Sequence Checks

Consider:

```text
chunk A: (seq1, 09:00), (seq2, 09:10)
chunk B: (seq3, 09:05), (seq4, 09:20)

internal regression counts:
  A = 0, B = 0

cross-boundary:
  A.last 09:10 > B.first 09:05 => 1 regression

correct global count = 1, not 0
```

For associative merging, summaries must preserve **boundary state** and contiguous sequence extent. Counting regressions alone is not a monoid for sequence rules; a proper `combine(summaryA, summaryB)` inspects `A.last_time` vs `B.first_time` alongside sequence adjacency, and tests associativity across gaps, `U`, and truncated windows.

### 13.5. A Missing Predecessor Is Not Automatically an Event FAIL

If seq3 arrives before seq2, you cannot yet prove seq3 violated monotonicity. While predecessors or manifests remain incomplete:

- **Defer** seq3 inside a keyed buffer until seq2 arrives; or
- Emit **`INSUFFICIENT_DATA/MISSING_PREDECESSOR`** per contract and schedule re-evaluation; or
- Once the verified producer manifest confirms seq2 is truly absent past cutoff, open a source completeness issue.

Never substitute earlier seq1 for missing seq2 to fabricate PASS/FAIL without evidence.

### 13.6. Watermarks Never Prove Source Completeness

Watermarks track event-time progression under allowed-lateness rules. If an entire partition goes silent, nothing enters the stream; advancing past idle partitions without checking manifests still misses lost sources. Combine **independent source manifests/heartbeats**, expected partition/window inventories, and rule-receipt reconciliation.

### 13.7. Temporal Reference JOINs: Pinned Versions and Exactly-One Match

A rule `CUSTOMER_TIER_APPLIES_AT_EVENT_TIME` requires:

```sql
-- Schematic, not a complete fixture query:
event.event_at >= ref.valid_from
AND (
    ref.valid_to IS NULL
    OR event.event_at < ref.valid_to
)
AND ref.reference_snapshot_id = :pinned_snapshot
AND ref.tenant_id = event.tenant_id
AND ref.customer_id = event.customer_id
```

If one event joins two overlapping reference intervals, raw sums double despite thread safety. Group per **logical event** checking candidate count (`0`, `1`, `> 1`):

- Exactly 1 verified match → evaluate business condition and PASS/FAIL.
- 0 matches under verified complete reference → FAIL per coverage contract.
- 0 matches while reference CDC unready → `U`.
- `> 1` matches under verified reference → consistency/uniqueness FAIL (or policy escalation).
- API timeout → executor failure, never a reference data outcome.

### 13.8. Bitemporal Corrections Change Outcomes by Knowledge-As-Of

Suppose reference `R10` sealed at 10:00 and `R11` corrected an entry at 11:00 for a 09:00 event. One worker reading `R10` and another reading `R11` both look right under their own snapshots. Make metric generations reproducible:

```text
business event_at        = 09:00
source snapshot          = S1
reference knowledge_asof = R10 (or R11, chosen explicitly)
rule version             = rules-v1
metric generation        = G1 (or G2 after correction)
```

Retain original `G1` alongside corrected `G2`, tracking consumer applied versions and retractions. Never let background cache refreshers update customer tiers under running workers mid-run.

### 13.9. Window State and Data Skew Across Producer Partitions

A hot aggregate buffering huge out-of-order windows drives queue delays, heap/GC pressure, and checkpoint cost. Mitigate cleanly:

1. Cap pending out-of-order buffers by event count, time, and memory.
2. Apply backpressure and overflow policies rather than silent dropping.
3. Spill/persist state with checksums and versions.
4. Reconcile sequence gaps and late arrivals against manifests.
5. Track worst-key lag alongside global averages.
6. Apply ordered boundary-aware segmentation when proven valid.

**Distributed optimizations must preserve source sequence semantics.**

## 14. Designing Accurate Metrics Across Parallel Reductions

### 14.1. Every Metric Needs Explicit Grain and Trust State

| Metric | Counting Unit | Common Mistake |
| --- | --- | --- |
| Raw attempts | Delivery ID / attempt. | Counting attempts as business events. |
| Arrived logical events | Unique `(tenant,source,batch,event)` at authoritative current revision. | Counting corrections/replays as new records. |
| Missing sources | Verified expected keys/windows lacking authoritative arrivals. | Deriving expected from arrivals. |
| Rule FAIL instances | Unique logical evaluation keys holding trusted `FAIL`. | Summing retry attempts or stale revisions. |
| Distinct bad records | Unique logical events with ≥1 trusted `FAIL` in the run. | Summing per-rule FAIL instances. |
| Rule pass share | `P/(P+F)` across applicable trusted results. | Folding `N/A`, `U`, or `MISSING` into `PASS`. |
| Evaluator coverage | Matching trusted results / expected evaluable checks. | Setting denominator to succeeded futures. |
| Timeliness | First trusted arrival vs event/due timestamp. | Measuring last retry time or worker finish time. |
| Accuracy discrepancy | Event vs independent business truth at matching version/as-of. | Assuming valid format implies factual truth. |
| Consumer completion | Required consumers applying exact generation/version. | Assuming completed DQ workers mean updated consumers. |

### 14.2. Conditions for Publishing a Pass Share

For a rule yielding `P=9, F=1, U=1, N/A=4` across 15 arrivals:

\[
\mathrm{applicable\_pass\_share}
=\frac{9}{9+1}=0{.}9.
\]

When `P+F=0`, share is undefined—never default to 100%. Note also that `90%` here is **neither** 90% source completeness **nor** inclusive of `U`/`N/A`.

### 14.3. `U` Differs from `MISSING_RESULT`

In the fixture:

- E12 timeliness `U_CLOCK`: the rule completed and evidenced negative lag.
- E13 paid applicability `U`: the rule ran yet status fell outside known domains.
- Injected E09 timeliness transient failure: no data outcome exists; the expected check remains missing a trusted receipt.

A reducer reducing outcomes to `boolean failed` conflates `U` and execution gaps into “not failed”, inflating PASS shares. Keep typed outcomes and execution states explicit, enforcing coverage completeness before scoring.

### 14.4. Observed Quality Metrics and Source Coverage Coexist

Even when `evaluator_coverage=60/60=100%`, `source_arrival_coverage=15/16=93.75%`. A run can **cleanly finish measuring** that the source failed completeness; never tweak fixtures to force every metric green. Under a 100%-expected-keys contract, batch publication remains `HOLD/REJECT` even with all 60 checks evaluated.

### 14.5. Distinguishing Current Metrics from Historical SLAs

Suppose missing E16 arrives via backfill past cutoff:

```text
historical at cutoff:
  expected 16
  arrived 15
  missing 1
  source completeness 93.75%

current after backfill:
  expected 16
  arrived 16
  missing 0
  coverage 100%

historical timeliness breach:
  still recorded, not rewritten
```

A subsequent run generation evaluates E16’s 4 rules, updates current aggregates, and syncs consumer generations without rewriting historical cutoff breaches.

### 14.6. Approximate Distincts, Sketches, and Partition Cardinality

Per-shard `COUNT(DISTINCT customer_id)` values **cannot be added** when customers cross shards. HyperLogLog works for trend monitoring under declared error bounds and merge versions—never as proof for hard uniqueness gates. Where policy requires “zero duplicate business effects”, use exact idempotency ledgers or set equality, never HLL estimates.

### 14.7. Aggregate P95/P99 Over Raw Observations, Never Average Local Percentiles

If shard `p0` runs 10,000 rows at p99 = 10ms while `p1` runs 10 rows at p99 = 10s, averaging `(10ms+10s)/2` misrepresents true global tail latency. Measure tails properly:

- Collect properly grained event/run latency observations or merge approved quantile sketches.
- Report event counts, timeouts/censored runs, weighted mix, and uncertainty.
- Track worst-shard/hot-key latency for per-tenant SLOs.
- Never omit timed-out workers from latency denominators to make p99 look faster.

### 14.8. Accuracy and Consistency Require Independent Truth

Java `amount.signum() > 0` verifies PAID validity, **not** invoice accuracy. Accuracy requires independent billing truth as-of with defined tolerances, distinguishing false positives vs false negatives on labeled sets. Consistency compares source, versioned metrics, and consumer generation per business key; a numerically exact reducer still leaves downstream inconsistent until consumers apply retractions.

### 14.9. Pairing Quality Metrics with Measurement Health Alerts

A complete observability dashboard tracks:

```text
source expected/arrived/missing/unexpected
canonical duplicates/conflicting revisions
expected checks / trusted matching decisions
P / F / U / N/A / MISSING / STALE / CONFLICT
distinct bad logical events / rule failure instances
policy actions / quarantines / holds / waivers
retry attempts and dependency errors
metric seal version / consumer applied generation
run heartbeat / expected windows with no results
```

Specifically, when a DQ worker fleet dies silently, `FAIL=0` simply means **nothing arrived to write failures**. Independent expected-run monitors must alert on missing or stale runs rather than relying exclusively on evaluator-emitted metrics.

## 15. Testing Parallel Pipelines Rigorously: From Races to Chaos

### 15.1. Test Pyramid Tailored to Concurrency and DQ Semantics

| Test Layer | Target | Oracle |
| --- | --- | --- |
| Rule unit | P/F/U/N/A, NULL/blank, status, amount, clock. | Exact decision and reason on a single event. |
| Canonicalization | Raw retries, corrections, conflicts. | Stable logical keys and single authoritative revisions. |
| Sharding unit | Deterministic partitions, zero drops/duplications. | Disjoint shards whose union equals canonical input. |
| Reducer property | Associativity, identity, duplicate/conflict guards. | Identical semantic reports across tree permutations. |
| Multi-thread integration | 1/2/4/8 workers across varying shard counts. | Identical `eval_key→outcome` maps, sums, sets, actions. |
| Execution failure | Thrown Futures, retryable/permanent faults, timeouts. | Missing trusted check with zero fabricated data FAILs. |
| Ledger integration | Duplicate attempts, stale tokens/fencing, CAS. | Exactly one authoritative result per check/generation. |
| Policy isolation | HARD/SOFT/U/N/A/MISSING gates. | Deterministic actions on identical trusted inputs; pure rules. |
| Broker fault injection | Replay, lost ACK, outbox retry. | Exactly-once logical business effects. |
| Source/ref outage | Absent partition, CDC lag, snapshot drift. | Source U/missing and publish HOLD; zero fake PASS. |
| Load / soak | Hot keys, high cardinality, bursts, backpressure. | Stable correctness within SLA and heap budgets. |

Running `parallelStream` once and matching total counts is insufficient: races hide in small runs, and errors can cancel out. Test with **exact identity/version/coverage oracles** and active fault scheduling.

### 15.2. Metamorphic Test 1 — Permuting Raw Delivery Order

Shuffle the 17 raw deliveries under multiple random seeds. Canonical/trusted evaluation must preserve:

```text
must remain:
  sourceExpected 16
  canonicalArrived 15
  replays 2
  trusted checks 60
  outcomes P47 F7 U2 NA4
  distinctBadEvents 6
  amount 1245 VND
```

Across same-revision replays carrying original arrival timestamps, first arrival must equal the **minimum trusted arrival timestamp**, not whichever delivery iterated first. (Our Java demo stores `Order.firstArrival` directly for brevity; production tests must extract min arrival across raw attempts.)

### 15.3. Metamorphic Test 2 — Varying Worker and Shard Layouts

Execute identical logical snapshots across:

```text
1 worker / 3 shards
2 workers / 5 shards
4 workers / 7 shards
8 workers / 16 shards
```

Once receipts sort by semantic key, outcomes, reasons, authoritative evidence, source/metric counts, and policy actions must match bit-for-bit semantically—ignoring wall duration and thread IDs. For sequence-dependent rules, verify keyed ordered execution preserves sequence semantics across sharding changes.

### 15.4. Property Test 3 — Partitioning and Merging Across Arbitrary Trees

For summaries `A, B, C`:

```text
combine(combine(A,B),C)
    == combine(A,combine(B,C))

combine(A,empty) == A
combine(empty,A) == A
```

For exact `long`/`BigDecimal` sums and exact set unions, these hold absent overflow, rounding, or duplicate inputs. For ordered stateful checks, combiners carry boundary state and sequence ranges and are typically **non-commutative**—never swap `B` and `A`.

### 15.5. Property Test 4 — Appending Retries Keeps Logical Metrics Invariant

Append a third delivery of E04 with identical revision/payload and a fresh delivery ID:

```text
raw deliveries 17 -> 18
replay extras 2 -> 3
canonical events 15 -> 15
expected source 16 -> 16
trusted rule instances 60 -> 60
amount 1245 -> 1245
outcomes P47/F7/U2/N4 unchanged
```

If canonical count climbs, deduplication grain is broken. If raw count stays flat, retry auditing broke. (Note: never deduplicate two distinct legitimate events merely because payloads happen to match using `distinct(payload)`.)

### 15.6. Property Test 5 — Two FAILs on One Logical Event

E11 fails both Customer and Timeliness:

```text
rule FAIL instances contributed by E11 = 2
distinct bad logical events contributed by E11 = 1
```

Moving E11 between shards leaves both counts invariant. Compute distinct bad events via per-event OR flags or unique logical-key sets rather than summing per-shard distinct counts if keys could ever split.

### 15.7. Failure Injection 1 — Mid-Run Task Exception

```text
expected checks 60
59 successes, E09 TIMELINESS transient failure

expected:
  technical error 1
  trusted result count 59
  missing trusted check 1
  no additional data FAIL
  no final SEALED/PUBLISHED state
```

`Future.get()` wraps uncaught task exceptions in `ExecutionException`. Even when catching at task boundaries, propagate technical status into reconciliation—never discard the failed future and count just 59 successes. Leave the run incomplete with explicit reason, owner, and deadline.

### 15.8. Failure Injection 2 — Worker Dies After Commit, Before ACK

1. Worker A runs E09/TIMELINESS, commits trusted result.
2. ACK to coordinator is lost.
3. Lease expires; worker B retries the check.
4. Worker B reads committed result/fingerprint; creates neither a conflicting decision nor a second business effect.
5. Reconciler observes **one authoritative result** despite `attempts >= 2`.
6. Consumer applies exactly one generation effect via inbox deduplication.

Verify persisted **effect state**, not solely in-memory counters.

### 15.9. Failure Injection 3 — Stale Fencing Token

Worker A stalls holding lease token 7 while worker B acquires token 8 and commits the new generation. When A resumes, storage CAS with token 7 must **fail**, leaving authoritative state untouched. Test DB transaction isolation, retries, unique constraints, and phantom generation shifts via barriers/latches—without confusing Java thread latches for durable DB commits.

### 15.10. Failure Injection 4 — Reference Snapshot Shifts Across Shards

Force worker A to read reference `R10` while worker B reads `R11`:

- Within a run pinned to `R10`, B’s receipt fails reconciliation as **`STALE_RESULT/VERSION_MISMATCH`**.
- Never combine `R10` and `R11` outcomes in one generation’s P/F counts.
- Never fall back to `latest` to artificially hit 100% coverage.
- Once `R11` corrections are approved, open a new run generation to re-evaluate impacted events.

This represents a **measurement consistency failure**, not faulty event records.

### 15.11. Failure Injection 5 — Zero Arrivals on an Expected Partition

Suppose producer manifest expects 6 keys in `p1`, yet zero arrive:

```text
source expected p1: 6
arrived p1: 0
missing p1: 6

worker tasks for p1: perhaps 0
all submitted futures: may complete successfully

correct product verdict:
  SOURCE_INCOMPLETE
  not PASS just because no rule FAIL exists
```

Independent planners and manifest monitors must catch `p1` even when zero worker tasks ran; source inventories and check inventories sit at separate layers. Vital in streaming pipelines exposed to silent producers.

### 15.12. Failure Injection 6 — Timeout After Partial Shard Completion

A shard carrying 20 expected checks commits 12 trusted receipts before timing out. The reducer must never extrapolate `12 PASS ⇒ remaining 8 PASS`:

```text
expected set of 20 keys
trusted committed set of 12 keys
missing 8 keys
attempt/error states by each expected key
retry/resume with fencing
```

Re-running the full shard reconciles the 12 already committed receipts idempotently and evaluates the 8 pending checks without producing 32 results for 20 expected keys.

### 15.13. Numeric and Temporal Boundary Tests

| Input | Rule | Expected |
| --- | --- | --- |
| Customer NULL / ASCII-space-only | `CUSTOMER_REQUIRED` | `FAIL`. |
| Customer Unicode whitespace | `CUSTOMER_REQUIRED` | Follow versioned normalization; never assume Java == SQL. |
| PAID amount 0 | `PAID_AMOUNT_POSITIVE` | `FAIL`. |
| PAID amount -0.01 | `PAID_AMOUNT_POSITIVE` | `FAIL` if currency precision applies. |
| REFUNDED amount -40 | `PAID_AMOUNT_POSITIVE` | Verified `N/A`. |
| UNKNOWN_CODE amount 120 | `PAID_AMOUNT_POSITIVE` | `U` applicability; status `FAIL`. |
| First arrival at exactly 15 min | `ARRIVAL_WITHIN_15M` | `PASS`. |
| First arrival 15 min + 1 µs | `ARRIVAL_WITHIN_15M` | `FAIL` per contract precision. |
| First arrival prior to `event_at` | `ARRIVAL_WITHIN_15M` | `U` clock integrity; never apply `abs()`. |
| Same event/rev differing signed payloads | Canonicalization | Conflict; never last-writer-wins. |
| Approved rev 2 on logical event | Source correction | New generation, re-evaluation, and retractions. |
| Expected source key absent | Source manifest check | Source missing; never spawn synthetic row FAILs. |

### 15.14. Building Confidence in Concurrency Tests

Passing 100 clean local runs proves nothing about production race freedom. Combine:

- Immutable models, pure rule functions, and concurrency-invariant reviews.
- Static analysis, compiler warnings, and disciplined code reviews.
- Deterministic barrier injections, timeouts, and stale-token CAS tests.
- Bounded randomized-schedule / soak / chaos tests.
- Database transaction serializability and idempotency proofs.
- End-to-end independent source-to-consumer reconciliations.

Never use repeated `Thread.sleep(10)` loops as your primary race test; sleep tests flake and fail to trigger critical interleavings reliably.

## 16. Optimizing Performance Without Skipping Validation Correctness

### 16.1. Throughput Has Multiple Units That Must Be Labeled Accurately

```text
raw deliveries / second
canonical logical events / second
expected rule instances / second
trusted matching decisions / second
policy decisions / second
consumer applied effects / second
```

If 15 logical events × 4 rules generate 60 checks, that is **4 checks/event**; multiplying 17 raw attempts × 4 to report 68 distinct business decisions is wrong. At millions-of-events scale, skewed invalid/N/A/reference-heavy rules create unequal per-rule costs—profile realistic rule mixes and partitions.

### 16.2. CPU-Bound vs I/O-Bound Executor Sizing

Pure checks (requiredness, domains, simple regex) stay mostly CPU/memory-bandwidth bound. Reference lookups and DB writes turn I/O-bound, needing bounded concurrency, connection-pool caps, and timeouts. Spinning up `workers=1000` over a 20-connection JDBC pool saturates queues and DB locks, inflating latency and dropping coverage.

### 16.3. Bounded Queues and Backpressure

The demo configures `ThreadPoolExecutor` with a bounded `ArrayBlockingQueue`. Under production overload:

- Reject or defer upstream work with **explicit recorded status**, never silent drops.
- Use leases, queue credits, partition backpressure, and `retry-after`/backoff.
- Monitor offered rate, accepted rate, worker service rate, and queue depth.
- Report saturation/backpressure as operational incidents, never data FAILs.
- Never seal a batch while queued work or expected metrics remain pending.

`CallerRunsPolicy` applies natural backpressure cleanly in some services, yet steals the caller thread—never apply it blindly if the caller runs critical broker ACK loops without capacity planning.

### 16.4. Task Granularity and Scheduling Overhead

One task per event burns scheduling overhead; one task for an entire multi-million batch sacrifices parallelism and crash-recovery granularity. Size shards/microbatches around:

```text
task overhead
rule cost distribution
expected check count
reference snapshot reuse
checkpoint/write batch size
memory per in-flight task
replay and failure recovery cost
business deadline / tail latency
```

Test several chunk sizes on representative data, confirming identical **60 oracle outcomes** across every chunk size rather than tuning purely for max CPU utilization.

### 16.5. Snapshot-Safe Reference Caching

Reference cache keys must include `tenant_id, reference_snapshot_id, business_key, as_of` (or matching valid-time semantics). A bare `customerId→latestStatus` cache causes different events in one run to read conflicting versions as CDC ticks. Immutable per-snapshot caches or once-per-run preloads work cleanly provided privacy, TTL, and heap limits are respected.

### 16.6. Batch Inserts and Transaction Boundaries

Batching 500 receipts per DB transaction cuts I/O overhead, yet demands idempotent keys, commit tracking, and partial-failure resume logic. Never record `completed=500` **prior to** DB commit. If 300 receipts commit before a crash, replay must process the remaining 200 without duplicating those 300 trusted results. Monitor WAL generation, index bloat, connection pools, hot-key lock contention, and unique-constraint conflicts.

### 16.7. Aggregating P95/P99 Latency Across Shards

Worker A and worker B see different latency distributions; `AVG(workerP99)` is never global p99. Capture properly grained per-event/check latency samples or merge approved quantile sketches with documented error policies, while tracking worst-shard and worst-tenant tails explicitly. Always keep timeouts and cancellations inside SLA telemetry rather than filtering out slow failed runs.

### 16.8. Never Trade Correctness Gates for Headline Throughput

Compare two candidates:

```text
candidate A:
  100,000 checks/s
  0 MISSING_RESULT
  exact source/revision/consumer reconciliation

candidate B:
  140,000 checks/s
  10% checks silently dropped at peak
  dashboard computes PASS on remaining
```

Candidate B is **unacceptable** despite higher raw throughput. Prioritize **functional correctness + full measurement coverage** first, then optimize resource budgets, latency/cost, and scaling—always benchmarking identical source snapshots, rules, and expected populations.

### 16.9. Benchmark Workloads Must Exercise Failure Paths

| Scenario | What to Verify |
| --- | --- |
| Uniform 1M events | Baseline throughput and exact counts. |
| Single hot tenant / hot key | Skew, worker lag, memory, ordered lane behavior. |
| High-cardinality IDs | Hash/map/aggregation footprint. |
| 10% duplicate deliveries | Canonical counts and idempotent effects. |
| Burst source corrections | Re-evaluations/retractions and version fencing. |
| Unsealed reference | `U`/holds, recheck queues, zero false orphans. |
| Silent missing source partitions | Independent manifests catch missing tasks. |
| Worker restart / ACK loss | Exactly-once effects and zero stale overwrites. |
| Slow DB / reference lookups | Bounded queues, retries, and circuit breakers. |
| Mixed conditional `U/N/A` rules | Applicable P/F denominators remain exact. |
| Realistic wide payloads / entropy | Realistic JSON parsing/GC/I/O vs trivial strings. |
| Concurrent readers/writers | Snapshot isolation and consistent run outputs. |

Never extrapolate production throughput from hyper-compressible dummy payloads like `repeat('X')`. Record row widths, tenant skew, bursts, rule mix, CPU/RAM/I/O/network, and staged p50/p95/p99 latencies.

### 16.10. Observability Cardinality and Cost Guardrails

Keep metric labels at safe low-cardinality dimensions: `tenant tier / source / ruleId / version / outcome / bounded errorClass`—never event IDs, customer IDs, raw SQL, payload digests, or secrets. Keep granular evidence inside encrypted, ACL-protected stores tied by opaque correlation refs. Pair metrics with an **independent expected-run heartbeat** so silent worker fleets trigger immediate alerts.

## 17. Operational Runbook for Safe Parallel DATA_QUALITY Execution

### 17.1. Phase A — Lock Business Grain and Expected Sources

1. Specify tenant/source/batch/window, logical event key, source revision, and producer partition/epoch/sequence.
2. Verify expected source manifests/keyspaces, cutoffs, source SLAs, and silently absent partition rules.
3. Keep raw attempts, canonical events, and consumer effects strictly as **three distinct grains**.
4. Pin source/reference/rule/policy versions, valid-time/as-of rules, and owner approvals.
5. Sign off on six-dimension targets, mandatory rules, `P/F/U/N/A` contracts, and exception rules.
6. Separate pure per-row rules from keyed/stateful/cross-source rules and set memory/latency budgets.
7. Design PII masking, restricted evidence refs, ACLs, and retention up front.

**Exit criteria:** a versioned run plan defining authoritative snapshots and expected populations, not merely a thread count.

### 17.2. Phase B — Canonicalize and Seal Inputs

1. Persist raw deliveries, producer IDs, first trusted arrival timestamps, and source revisions.
2. Check duplicate delivery IDs, same-revision payload conflicts, and authoritative corrections.
3. Build exactly one authoritative current record per logical key under contract.
4. Reconcile canonical source keysets two ways against verified manifests (**missing and unexpected**).
5. Pin source snapshot `S1` and reference snapshot `R1`—forbid `latest` lookups during execution.
6. Quarantine conflicting inputs instead of `last-write-wins` and assign incident ownership.
7. Emit source completeness metrics tracking missing partitions even with zero arrivals.

**Exit criteria:** immutable logical inputs and source completeness proofs ready for check planning.

### 17.3. Phase C — Plan and Dispatch Bounded Tasks

1. Materialize the expected rule-instance inventory across canonical events and mandatory versioned rules.
2. Register scope-level checks for expected producer manifests and sequence coverage.
3. Route pure per-row checks across balanced shards; route keyed rules by producer/order-key state ownership.
4. Issue leases/fencing tokens, per-rule budgets, and bounded queues with backpressure.
5. Inject the identical pinned run context into every worker; forbid fallback to unpinned references.
6. Execute isolated rules returning typed outcomes or explicit technical execution states.
7. Commit attempts and trusted results atomically/idempotently keyed by stable check identities.

**Exit criteria:** provenance-rich receipts wholly independent of scheduling or broker retries.

### 17.4. Phase D — Reconcile Prior to Aggregating and Publishing

1. Diff expected source keys, partitions, and rule checks against **trusted actuals**.
2. Flag missing, stale, conflicting, out-of-run, duplicate receipts, and wrong source revisions.
3. Aggregate `P/F/U/N/A` exclusively from `SUCCEEDED` receipts matching exact context versions.
4. Sum `BigDecimal`/`long` values by unit/grain; deduplicate logical bad keys before counting distinct records.
5. For sequence/window rules, validate chunk boundary transitions alongside watermarks and manifests.
6. Verify independent accuracy truth and consumer-consistency generation links.
7. Evaluate row quarantine/alert/hold decisions separately from batch publication gates.
8. Seal the metric/policy generation transactionally alongside atomic outbox decisions.

**Exit criteria:** versioned metric snapshots conforming to contracts and policies—**never** hiding missing checks by shrinking denominators.

### 17.5. Phase E — Recovering When a Worker Dies Mid-Run

1. Independent monitor spots expected runs/checks missing matching trusted receipts at deadline.
2. Log attempt/heartbeat/lease failure without inventing data `FAIL/PASS`.
3. Check whether the worker committed before crashing by reading trusted results via stable key/fingerprint.
4. If uncommitted, acquire new fenced lease and dispatch clean retry under exact pinned context.
5. If already committed, skip duplicate writes and duplicate business effects cleanly.
6. Quarantine any conflicting receipt whose source/rule/version payload diverges.
7. Re-run set reconciliation before considering publication.

**Exit criteria:** lossless recovery without multiplying downstream effects.

### 17.6. Phase F — When References Are Unready or Shift Mid-Run

1. Verify reference snapshot manifests, CDC readiness, and valid-time horizons.
2. When unsealed, emit `U` per rule contract or executor HOLD—never emit fake orphan `FAIL`s.
3. When reference I/O times out, emit retryable execution failure with zero outcome.
4. If new reference `R2` appears mid-run, never mix `R1` and `R2` receipts without proven compatibility.
5. Open a new run generation once approved reference corrections settle.
6. Re-evaluate impacted events, retract old contributions, and reconcile consumers.
7. Retain historical `U`/`FAIL`/cutoffs and correction lineage.

### 17.7. Phase G — When a Source Revision Corrects Data

Example E05 `-20 → +20`:

1. Verify source-owner authority for revision 2 and its payload digest.
2. Identify impacted `PAID_AMOUNT_POSITIVE`, amount aggregates, current metrics, and policy actions.
3. Keep current event count at 15 rather than counting revision 2 as a 16th event.
4. Re-evaluate inside source snapshot `S2`/`rules-v1` (or approved catalog).
5. Update current sums by delta `+40`, decrement rule FAIL by 1, and decrement distinct bad events by 1.
6. E05 policy action may move `QUARANTINE → ACCEPT` in the new generation if mandatory checks hold.
7. Commit atomic compensation/retraction outbox events requiring consumer applied-generation proofs.
8. Preserve historical original `FAIL` and source-time audit evidence.

### 17.8. Phase H — Release, Canary, Rollback, and Closure

- Compare sequential baseline vs parallel candidate over **identical** canonical snapshot, rule, and reference versions.
- Ensure shadow/canary pipelines suppress duplicate external business effects.
- Watch check coverage loss, outcome map drift, version conflicts, and queue/worker tails.
- On any semantic discrepancy, `HOLD`/roll back the candidate even if throughput looks faster.
- Publish only once source coverage, mandatory decisions, evidence, and quality thresholds pass (or signed partial waiver applies).
- Confirm consumers apply exact generations reconciling financial deltas and expected source sets.
- Close incidents only with end-to-end source→evaluation→policy→consumer proof, owner sign-off, SLA audit, and recurrence monitors.

### 17.9. Sample Run Report

```yaml
report:
  service: "DATA_QUALITY"
  title: "Parallel checks without distorted results"
  example_status: "SYNTHETIC_ORACLE_NOT_PRODUCTION_RUN"
  run_id: "DQ-PARALLEL-R1"
  source_snapshot: "CANONICAL-S1"
  producer_manifest: "M1"
  rule_catalog: "rules-v1"
  policy_version: "P1"
  source:
    expected_logical: 16
    canonical_arrived: 15
    raw_deliveries: 17
    retry_deliveries: 2
    missing_source_ids:
      - "E16"
  checks:
    expected_on_arrived: 60
    expected_outcomes_if_all_success:
      PASS: 47
      FAIL: 7
      INSUFFICIENT_DATA: 2
      NOT_APPLICABLE: 4
    distinct_bad_logical_events: 6
  aggregate:
    canonical_amount_vnd: 1245
    canonical_paid_amount_vnd: 1055
    raw_attempt_amount_vnd: 1285
  actions_if_fully_evaluated:
    ACCEPT: 8
    ACCEPT_WITH_ALERT: 3
    QUARANTINE: 4
  batch_publication: "REJECT_PUBLICATION"
  reason: "E16 missing against verified expected source manifest"
  measured_production_latency_ms: null
  evidence_ref: "synthetic-fixture-not-signed"
```

This represents the **arithmetic oracle expectation**, not live executor telemetry or signed producer/consumer evidence. Operational production reports must pull `P/F/U/N/A` directly from the **reconciled trusted result ledger** rather than copying oracle expectations onto dashboards.

## 18. Anti-Patterns That Make Pipelines Faster Yet Corrupt DQ

### 18.1. Races and Shared Mutable State

| Anti-Pattern | Failure Mode | Proper Fix |
| --- | --- | --- |
| Multi-threaded `int failCount++` | Lost updates. | Task-local counts + controlled merge; atomic counters for attempt telemetry only. |
| `volatile int count++` | `volatile` never makes `++` atomic. | `AtomicLong`/`LongAdder` or task-local aggregation. |
| `parallelStream().forEach(ArrayList::add)` | Non-thread-safe `ArrayList` drops/corrupts items. | Immutable task outputs collected via `Future`s. |
| Shared mutable `HashMap` caches | Races, torn state, mixed versions. | Pinned immutable snapshots and version-keyed caches. |
| `ConcurrentHashMap.put(latest)` | Scheduling winner ≠ authoritative source revision. | Revision contract + conflict check + CAS. |
| Shared `AtomicReference previousEvent` | Tracks worker execution order instead of producer sequence. | Keyed ordered lanes + explicit boundary proofs. |
| Cross-run `ThreadLocal` metrics | Leaks stale counts across tenants/runs. | Task-scoped state cleaned strictly on boundaries. |
| Assuming `Future.get` equals DB/consumer done | `Future` proves local execution only. | Durable receipt, publish, and consumer barriers. |

### 18.2. Grain, Manifests, and Event Identity

| Anti-Pattern | Consequence | Proper Fix |
| --- | --- | --- |
| Raw `COUNT(*)` as business event count | E04/E07 replays inflate 15 into 17. | Canonical unique logical keys and revisions. |
| `COUNT(actual)` as `expected` | Dropped worker tasks still report 100% coverage. | Independent expected rule inventory. |
| Missing E16 omits it from denominator | Conceals incomplete source. | Verified producer manifest reconciliation. |
| Asserting count parity alone | Missing and unexpected IDs cancel out. | Two-way set difference / anti-join. |
| Picking randomly between conflicting payloads | Truth shifts with delivery order. | Same-revision conflict quarantine + owner escalation. |
| Summing old and revised records | Double-counts counts, sums, and downstream effects. | Retract old contributions / authoritative current state. |
| Keying by order ID without tenant/source | Merges colliding IDs across namespaces. | Composite namespaced logical event keys. |
| `distinctBadEvents = sum(FailByRule)` | Double-counts multi-failing E11. | Per-event OR flags or unique logical-key sets. |

### 18.3. Reducers and Parallel Techniques

| Anti-Pattern | Consequence | Proper Fix |
| --- | --- | --- |
| Shared mutable identity in parallel `reduce` | Races and broken associativity. | Immutable summaries or clean parallel `collect`. |
| Using `double` for currency | Sums drift with reduction tree shape. | `BigDecimal` or integer minor units with exact rules. |
| `AVG(local_p99)` | Not global p99. | Merge raw latency observations or quantile sketches. |
| `SUM(local_distinct_customer)` | Double-counts cross-shard customers. | Exact unions or authorized sketches with error bounds. |
| Merging shard summaries without uniqueness guards | Cross-shard duplicate events count twice. | Deterministic exclusive sharding + evaluation-key dedup. |
| Resetting LAG state cleanly per shard | Misses sequence regressions crossing chunk seams. | Keyed ordered lanes or boundary first/last summaries. |
| Sharding CDC sequence rules by `event_id` | Splits ordered aggregates and scrambles checks. | Shard by source partition/epoch/order key. |
| Swallowing future errors into empty lists | Drops checks while inflating PASS rate. | Propagate technical failures as `MISSING_RESULT` and HOLD. |
| Equating `allOf(submitted)` with all expected checks | Blind to unsubmitted sources/windows/checks. | Durable expected inventories and set reconciliation. |

### 18.4. Rules, References, and Outcome Semantics

| Anti-Pattern | Consequence | Proper Fix |
| --- | --- | --- |
| E12 negative lag ⇒ `PASS` since `-2 <= 15` | Hides clock integrity defects. | `U_CLOCK` + clock skew investigation. |
| E13 invalid status ⇒ amount `N/A` | Masks unprovable `PAID` applicability. | Status `FAIL` and dependent rule `U`. |
| Counting `N/A`, `U`, or `MISSING` as `PASS` | Destroys meaningful quality coverage. | Strict separation among `P/F/U/N/A` and execution gaps. |
| Unready reference miss ⇒ orphan `FAIL` | False positives caused by CDC lag. | `U`/readiness proof or retryable execution failure. |
| Worker A reads `R10`, Worker B reads `R11` in one run | Mixes incompatible as-of knowledge snapshots. | Pin reference snapshot and reject stale receipts. |
| Summing amounts over fanout reference joins | Inflates business totals silently. | Group per event verifying match count `0/1/>1`. |
| Positive amount ⇒ financial accuracy `PASS` | Misses invoice mismatches and billing drift. | Reconcile against independent authoritative truth. |
| Scoring only measured dimensions | Quality score climbs when evaluators crash. | Report coverage and explicit `NOT_MEASURED` states. |

### 18.5. Retries and Publication

| Anti-Pattern | Consequence | Proper Fix |
| --- | --- | --- |
| Last-writer-wins result commit | Stale workers overwrite fresh decisions. | Lease fencing + CAS generation guards. |
| Unchecked `ON CONFLICT DO NOTHING` | Drops conflicting receipts silently. | Read back, compare fingerprints/evidence, escalate conflicts. |
| Lost ACK ⇒ duplicate quarantine side effects | Double downstream mutations. | Transactional decision + outbox + consumer inbox. |
| Creating new logical check IDs per retry | Turns attempts into duplicated verdicts. | Immutable logical evaluation key + separate attempt ID. |
| Sealing batches missing mandatory checks | Publishes incomplete/corrupted figures. | Durable reconciliation barrier before seal. |
| Disabling expensive rules to hit throughput | Shrinks scope for fake-green dashboards. | Enforce fixed rule inventory and quality oracles. |
| Equating “worker done” with “consumer updated” | Downstream serves stale generations. | Applied-generation consumer checkpoints. |
| Letting backfills erase historical SLA breaches | Destroys timeliness audit trails. | Increment current metric generations while freezing past breaches. |

### 18.6. Three Fast Diagnostic Examples

**Example A — 17 successes reported, yet 16 expected business events:** If 17 counts raw deliveries, it cannot measure source coverage; canonical count is 15 against expected 16. Inspect E04/E07 replays and missing E16.

**Example B — 60 expected checks, 59 receipts returned, zero failures displayed:** One worker likely timed out. Completion requires all 60 trusted matching receipts; `0 FAIL` over 59 receipts never proves 60 PASSes.

**Example C — 8 workers yield a different total amount than 1 worker:** First inspect raw vs canonical deduplication, cross-shard duplicate keys, `BigDecimal`/currency normalization, and mixed source revisions rather than blaming floating-point math if exact decimals are already used.

## 19. Worked Practice Exercises

### Exercise 1 — Counter Race on Two Concurrent Threads

`failCount=5`. Two threads run `failCount++`, both reading `5` before writing.

**Answer:** both write `6`, incrementing by 1 instead of 2—a **lost update**. `volatile` fails to make read-modify-write atomic. `AtomicInteger`/`LongAdder` makes attempt counting atomic, while counting distinct logical failures still requires stable evaluation keys and deduplication.

### Exercise 2 — Why Does `LongAdder` Work Yet Dashboards Misreport?

A broker sends E04 twice (same logical source revision); `LongAdder` counts 17 raw deliveries across the fixture.

**Answer:** `rawDeliveries=17` is accurate at the transport layer, whereas `canonicalLogicalEvents=15`, `expectedSource=16`, `replayExtras=2`, and `missingSource=1`. Never report 17 as source completeness—atomic counters are blind to business grain and missing sources.

### Exercise 3 — Reconciling Three Partitions p0/p1/p2

Manifest expects E01..E16, sharded via `numericID mod 3`, with E04/E07 replays and missing E16.

**Answer:** `p0`: expected 5 / arrived 5 / raw 5; `p1`: expected 6 / arrived 5 / raw 7 / missing 1; `p2`: expected 5 / arrived 5 / raw 5. Totals align as 16 / 15 / 17 / missing 1. Notice `p1 raw 7 > expected 6` **never** means `p1` got an extra business event—`p1` is still missing E16.

### Exercise 4 — Counting P/F/U/N/A Across Four Rules

`CUSTOMER`: P13/F2; `STATUS`: P14/F1; `PAID_AMOUNT`: P9/F1/U1/N4; `TIMELINESS`: P11/F3/U1.

**Answer:** `P=47, F=7, U=2, N/A=4`, summing to `60=15×4`. Computing pass share from `(60−7)/60` treats `U` and `N/A` as `PASS`. Report pass shares per rule over applicable trusted outcomes alongside separate `U`, `N/A`, and coverage counts.

### Exercise 5 — Distinct Bad Logical Events

E03 Customer FAIL; E05 Paid-amount FAIL; E06 Late FAIL; E11 Customer+Late FAIL; E13 Status FAIL; E15 Late FAIL.

**Answer:** `distinctBadEvents=6`, `ruleFailInstances=7`. E11 fails twice yet counts as one logical event. Track per-event OR flags or unique logical-key unions rather than summing per-shard distinct bad counts if keys could ever repeat.

### Exercise 6 — Two Distinct Amount Totals

The 15 canonical events sum to `1245 VND`, while E04 replay adds `80` and E07 replay adds `-40`.

**Answer:** raw sum = `1245 + 80 − 40 = 1285 VND`, whereas canonical sum stays **1245 VND**. Canonical PAID sum is **1055 VND**, while raw PAID sum is `1055 + 80 = 1135 VND` (E07 is `REFUNDED`). Never publish raw transport sums as business revenue.

### Exercise 7 — Conditional Paid-Only Rule

Among 15 canonical events, 10 are PAID, 4 are known non-PAID, and 1 is `UNKNOWN_CODE`. One PAID amount is `-20`.

**Answer:** `P9, F1, N/A4, U1`. Conditional applicable pass share is `9/(9+1) = 90%`. E13 (`UNKNOWN_CODE`) fails `STATUS_DOMAIN` and gets `U` for paid-amount applicability—not `N/A` or amount `FAIL`. Negative REFUNDED E07 is verified `N/A` per rule v1.

### Exercise 8 — Event Time Later Than First Arrival?

E12 shows first-arrival lag = -2 minutes using `Duration.between(eventAt, firstArrival)`.

**Answer:** emit `INSUFFICIENT_DATA/CLOCK_INTEGRITY_UNKNOWN` per contract rather than `PASS` via `-2 <= 15`. Investigate producer/receiver clock skew, timezones, and timestamp provenance. Fixture policy classifies SOFT `U` as `ACCEPT_WITH_ALERT`, whereas high-risk systems may `HOLD`—state policy versions explicitly.

### Exercise 9 — Action Precedence and Action Counts

HARD rules are CUSTOMER, STATUS, PAID_AMOUNT; SOFT is TIMELINESS. All 60 rule checks SUCCEEDED.

**Answer:** `QUARANTINE=4` (E03,E05,E11,E13), `ACCEPT_WITH_ALERT=3` (E06,E12,E15), `ACCEPT=8` (E01,E02,E04,E07,E08,E09,E10,E14). `4+3+8=15`. Batch stays `REJECT_PUBLICATION` due to missing E16—row actions and batch gates sit at separate scopes.

### Exercise 10 — Shared `previous` Variable Inside Parallel Streams

A developer checks non-decreasing `eventAt` using `AtomicReference<Order> previous` inside `parallelStream().forEach`.

**Answer:** `AtomicReference` swaps atomically, yet “previous” captures thread scheduling order rather than source sequence order, flipping results between runs. Partition by authoritative producer order key/epoch, sort/buffer by verified sequence, check boundary seams, and reconcile expected manifests.

### Exercise 11 — Segmentation Missing Cross-Boundary Regressions

Chunk A holds seq1 (09:00) and seq2 (09:10); Chunk B holds seq3 (09:05) and seq4 (09:20). Each chunk counts only internal regressions.

**Answer:** both local counts return `0`, yet globally there is **1 regression** across `seq2 → seq3`. Summaries must retain boundary first/last timestamps and contiguous sequence proofs so combiners inspect every seam before summing internal counts.

### Exercise 12 — Float/Double Sums Sensitive to Reduction Trees

With `a=1e16, b=-1e16, c=1`, compute `(a+b)+c` and `a+(b+c)`.

**Answer:** standard IEEE-754 `double` evaluates `(a+b)+c = 1.0` while `a+(b+c) = 0.0` because `b+c` rounds away `1.0`. Never use `double` for money; use `BigDecimal` or integer minor units with explicit currency/rounding rules and avoid intermediate `MathContext` rounding.

### Exercise 13 — One Technical Failure Without Fabricating Data `FAIL`s

E09’s `ARRIVAL_WITHIN_15M` hits a transient failure (normally PASS) while all other rules succeed.

**Answer:** expected checks = 60, trusted results = 59, execution failures = 1, missing trusted checks = 1; trusted outcomes read `P46/F7/U2/N4`. E09 moves from `ACCEPT` to `RETRY_EVALUATION`. Do not bump `F` to 8 or invent a 47th `PASS`. Source E16 stays missing, keeping the batch unpublishable.

### Exercise 14 — `Future.allOf` Succeeds Yet the Batch Fails

A scheduler submits tasks strictly for the 15 arrived events; `allOf` finishes cleanly while the producer manifest expects 16 events.

**Answer:** `allOf` confirms only that the **15×4 submitted checks** finished, not that E16 arrived. Source completeness is `15/16 = 93.75%`, forcing `REJECT_PUBLICATION` under fixture policy. Use an independent planner/manifest rather than treating succeeded futures as expected source denominators.

### Exercise 15 — Duplicate Conflicting Evaluation Receipts

Two workers submit the same `evaluationKey` under rule version 1—one PASS, one FAIL—with differing evidence/source payloads.

**Answer:** raise **`DUPLICATE_CONFLICT`**, never first/last-writer-wins or `MAX(outcome)`. Verify source revision, snapshot, rule version, digest, and fencing tokens; legitimate corrections require opening a new version/generation. `PRIMARY KEY` / `ON CONFLICT DO NOTHING` alone fails to resolve conflicts safely.

### Exercise 16 — Stale Worker Commit

Worker A stalls on lease token 10; worker B wins token 11 and commits generation 2; worker A resumes and tries to commit.

**Answer:** storage CAS rejects A due to mismatched token/generation regardless of any in-JVM `synchronized` blocks. Keep A’s trace in the attempt ledger for debugging without letting it override generation 2’s authoritative trusted result.

### Exercise 17 — Mixed Knowledge Snapshots R10 and R11

One event reads customer reference R10 while another reads R11; the reducer sums both into run G1.

**Answer:** invalid measurement consistency. Enforce a pinned `reference_snapshot_id`/knowledge-as-of per run and reject stale receipts. If R11 represents an approved correction, re-evaluate impacted source events under new generation G2 while preserving G1 for audit.

### Exercise 18 — Source Revision Fixes E05

Approved revision 2 fixes E05 PAID from `-20` to `+20`. Everything else stays unchanged (E16 still unarrived).

**Answer:** current canonical sum rises `1245 → 1285 VND`; PAID sum rises `1055 → 1095 VND`; PAID `F` drops `1 → 0` and `P` rises `9 → 10`; rule FAIL instances drop `7 → 6` and distinct bad events drop `6 → 5`. Arrived logical count stays **15**, expected stays **16**, and missing E16 stays `1`. E05’s policy action moves to `ACCEPT` in the new generation while preserving the historical FAIL.

### Exercise 19 — Faster Candidate That Drops Checks

Baseline delivers 60/60 trusted checks in 2,000 ms. A new candidate completes 50/60 in 1,200 ms while dashboards compute `P/(P+F)` across just the 50 present receipts.

**Answer:** the candidate **fails correctness**, losing 10 expected trusted checks (83.33% coverage). A “40% speedup” obtained by dropping checks is invalid. Fix scheduler/worker reconciliation first, then compare latency/CPU/I/O over identical sources, rules, and expected inventories. Missing checks do not count as data FAILs yet enforce `HOLD` under mandatory coverage gates.

### Exercise 20 — Architecting an Auditable Distributed Java DQ System

A company runs at-least-once Kafka ingestion, Java workers, PostgreSQL, CDC references, order-event checks, uniqueness, drift, timeliness, producer replays, and source corrections—needing higher parallelism without distorting any of the six DQ dimensions. Propose an architecture and test gates.

**Suggested solution:**

1. **Data contracts:** fix source/tenant/event/revision identities, producer partitions/epochs, source manifests, and reference valid-time/knowledge-as-of rules.
2. **Input truth:** immutable raw delivery ledger, verified manifests, canonical authoritative revisions, conflict detection.
3. **Run planning:** pinned source/ref/rule/policy snapshots, materialized expected source/partition/rule inventories, generation IDs.
4. **Rule isolation:** pure Java per-event rules returning `P/F/U/N/A`, cleanly decoupled from technical executor states and policy decisions.
5. **Sharding:** deterministic hashing for stateless checks; keyed ordered lanes or boundary-aware segment state for sequence/window rules.
6. **Task execution:** bounded thread pools/queues/backpressure, deadlines, jittered retries, monotonic leases, and fencing.
7. **Result ledger:** one trusted receipt per evaluation key/generation alongside separate attempt ledgers, rejecting stale/conflicting submissions.
8. **Reducers:** exact `BigDecimal`/minor-unit sums, unique logical keys for bad records, zero averaging of local p99s, invariant semantic identities.
9. **Measurement coverage:** `expected − trusted = missing`; track `P/F/U/N/A/MISSING/STALE`, disallowing seals on missing mandatory checks.
10. **Quality gates:** completeness from source manifests, validity, accuracy against independent ledgers, referential consistency, uniqueness, and timeliness.
11. **Policy engine:** `HARD`/`SOFT` severities, hold/quarantine/alert separation, distinct record vs batch gates, and versioned waivers.
12. **Side effects:** atomic decision+outbox commits, consumer inbox deduplication, exactly-once logical business effects, retractions on approved corrections.
13. **Correctness tests:** 1/2/4/8 workers, raw shuffles, extra replays, missing partitions, sequence-crossing boundaries, reference shifts, worker crashes, ACK loss.
14. **Performance tests:** realistic payload sizes/entropy, hot-key skew, bursts, CDC corrections, CPU/heap/GC, reference QPS, end-to-end p99.
15. **Operations:** independent expected-run heartbeats, source-to-consumer reconciliations, restricted audit evidence, ownership, runbooks, canaries, and rollbacks.

**Acceptance bar:** identical **`evaluationKey → outcome` maps** and source/metric/effect invariants across every valid parallel topology. Never sacrifice correctness, measurement coverage, or auditability purely to boost checks/sec.

## 20. Final Checklist and Design Principles

### 20.1. Source Identity, Manifests, and Snapshots

- [ ] Logical business key includes tenant/source/batch/event ID and source revision.
- [ ] Delivery ID, logical key, source revision, rule check ID, and effect key remain separate.
- [ ] Expected source keyspaces, partitions, and windows stay independent of arrived events.
- [ ] Producer manifests include source, cutoff, sealed/verified proofs, and owners.
- [ ] Absent source events are never fabricated into 4 row-level rule FAILs.
- [ ] Reconcile both `expected − arrived` and `arrived − expected` rather than counts alone.
- [ ] Retain raw delivery attempts and first trusted arrival provenance.
- [ ] Same-revision payload conflicts quarantine for review rather than picking randomly.
- [ ] Authoritative source corrections carry versions, approvals, and source-of-truth proofs.
- [ ] Canonical input holds one authoritative revision per event as-of.
- [ ] Input snapshots seal prior to worker start—no shifting `latest` mid-run.
- [ ] Reference snapshots, knowledge-as-of, and valid-times pin cleanly for external lookups.
- [ ] Reference readiness checks precede lookups so unready references never trigger false orphans.
- [ ] Completely silent sources still trigger alerts via expected-manifest monitoring.
- [ ] Privacy, PII controls, restricted evidence refs, ACLs, and retention policies exist.

### 20.2. Rules, Source Order, and Deterministic Inputs

- [ ] Every rule specifies ID, version, dimension, applicability, reason codes, and target grain.
- [ ] Rule outputs return typed `PASS/FAIL/U/verified N/A`.
- [ ] Missing sources, unready references, or unprovable applicability never default to `PASS`.
- [ ] Per-event rules remain pure/stateless or inspect strictly immutable snapshot contexts.
- [ ] Rules never read `Instant.now()` when contracts require a shared run cutoff.
- [ ] Rules never emit alerts, quarantine rows, retry loops, or commit DB writes themselves.
- [ ] SQL and Java share versioned normalization contracts for NULLs, whitespace, and Unicode.
- [ ] Currency sums use `BigDecimal` or integer minor units—never `double` for money.
- [ ] Sequence/window rules bind exact order keys and producer epochs.
- [ ] Stateful processing preserves keyed ordering, watermarks, and segment boundary states.
- [ ] Arrival order is kept distinct from event-time and source business order.
- [ ] Sequence gaps reconcile against expected range manifests, not raw LAG alone.
- [ ] Temporal `JOIN`s enforce half-open intervals, pinned references, and exact `0/1/>1` match counts.
- [ ] Accuracy, consistency, and uniqueness validate against independent truths/effects beyond per-row checks.

### 20.3. Java Threading and Bounded Execution

- [ ] Never increment shared `int` or `volatile int` with `++` across threads.
- [ ] Never mutate `ArrayList` or `HashMap` concurrently without synchronization or strict ownership.
- [ ] Use atomic/`LongAdder` counters strictly at deduplicated, authorized grains.
- [ ] Never replace producer sequence ordering with shared `AtomicReference previousEvent`.
- [ ] Scope task-local states cleanly with clear lifecycles—no cross-run `ThreadLocal` leaks.
- [ ] Reference caches never refresh mid-run underneath pinned snapshots.
- [ ] `ExecutorService` bounds concurrency, queue capacity, timeouts, and backpressure.
- [ ] Track every submitted future’s completion, errors, and cancellations against expected checks.
- [ ] Technical exceptions never collapse into fake data `FAIL` or `PASS`.
- [ ] Retries enforce budgets, jittered backoff, deadlines, and circuit breakers.
- [ ] Worker leases enforce monotonic fencing tokens and generation CAS.
- [ ] `Future.get()`/`allOf` never stand in for durable DB or consumer commit proofs.
- [ ] Shard/chunk sizes balance CPU, I/O, GC, reference QPS, and SLAs.
- [ ] Hot-key rebalancing never breaks source order or coverage guarantees.

### 20.4. Reducers, Metrics, and Coverage

- [ ] Shards emit immutable summaries or receipt sets instead of mutating global final counters.
- [ ] Reducers verify identity elements and associativity at proper semantic grain.
- [ ] Duplicate logical/evaluation keys trigger verification rather than silent last-write-wins.
- [ ] Matching evaluation keys with differing payloads raise `DUPLICATE_CONFLICT`.
- [ ] Decimal additions avoid intermediate rounding that varies across reduction trees.
- [ ] Distinct bad logical events deduplicate by stable logical keys before counting.
- [ ] Total rule FAIL instances never masquerade as distinct bad record counts.
- [ ] Global quantiles never average shard-level p95/p99s.
- [ ] Distinct cross-shard customer counts never sum per-shard distincts.
- [ ] Expected rule-instance inventories materialize prior to task dispatch.
- [ ] Only `SUCCEEDED` receipts matching pinned versions contribute to `P/F/U/N/A`.
- [ ] `MISSING`, `STALE`, and technical errors remain isolated from data `P/F/U/N/A`.
- [ ] `U_CLOCK`, `U_REFERENCE`, and `N/A` carry explicit reason/applicability evidence.
- [ ] Evaluator coverage keeps its expected denominator constant even on worker crashes.
- [ ] Source coverage and trusted rule coverage report distinct denominators.
- [ ] `P/(P+F)` covers applicable trusted receipts only; zero denominator never outputs `100%`.
- [ ] Metric snapshots preserve run/source/rule/reference/policy versions, cutoffs, and evidence refs.
- [ ] Unmeasured dimensions explicitly state `NOT_MEASURED` rather than claiming six-dimensional `PASS`.

### 20.5. Policy, Persistence, and Consumers

- [ ] Policies define versioned IDs, `HARD`/`SOFT` severities, and owner approvals.
- [ ] Precedence cleanly handles `HARD FAIL`, `HARD U`, `SOFT FAIL/U`, and execution gaps.
- [ ] Row-level actions stay isolated from batch/product publication gates.
- [ ] Publication requires verified source/mandatory rule coverage or an approved versioned waiver.
- [ ] Missing E16 prevents batch `PASS` even when 60/60 rule checks pass.
- [ ] Rule receipts and decisions retain secondary failures without hiding multi-failing E11.
- [ ] Authoritative trusted results commit idempotently once per check/generation.
- [ ] Retry attempts live in a separate ledger without inflating business outcomes.
- [ ] Stale lease tokens and old generations cannot overwrite authoritative results.
- [ ] `ON CONFLICT DO NOTHING` never conceals differing payloads under an idempotency key.
- [ ] Decisions + outbox write atomically in one transaction so replays stay idempotent.
- [ ] Consumer inbox deduplication and applied-generation proofs are reconciled.
- [ ] Enforce exactly-once logical business effects without assuming physical network once-only delivery.
- [ ] Source corrections retract old contributions cleanly before applying new revisions.
- [ ] Backfills never wipe out historical lateness or source-missing SLA breaches.
- [ ] Audit/quarantine stores enforce ACLs, retention, ownership, recheck triggers, and closure proofs.

### 20.6. Testing, Performance, and Operations

- [ ] Unit tests cover `P/F/U/N/A`, NULL/blank, amounts, statuses, and timeliness/clock boundaries.
- [ ] Fixture suite tests 16 expected / 15 canonical / 17 raw, missing E16, and E04/E07 replays.
- [ ] Exact assertions verify `P47/F7/U2/N4`, 6 distinct bad events, and 7 FAIL instances.
- [ ] Exact assertions verify sums: `1245` canonical, `1055` PAID, `1285` raw VND.
- [ ] Policy assertions verify `QUARANTINE 4 / ALERT 3 / ACCEPT 8` and batch reject.
- [ ] Identical logical reports verified across `1/3`, `2/5`, and `4/7` worker/shard layouts.
- [ ] Shuffled raw delivery permutations leave canonical first-arrival and outcomes invariant.
- [ ] Injecting additional exact retries leaves current logical metrics invariant.
- [ ] Regression tests validate source sequences crossing shard boundaries.
- [ ] Fault injection verifies E09 transient timeout gives `expected=60 / trusted=59 / missing=1` with zero invented FAILs.
- [ ] Tests cover post-commit worker crashes, ACK loss, outbox retries, and inbox deduplication.
- [ ] Tests cover stale worker fencing tokens and mixed reference snapshots.
- [ ] Tests cover silent/missing source partitions, producer outages, and evaluator heartbeats.
- [ ] Tests cover source revision `n+1` corrections, retractions, and consumer-applied generations.
- [ ] Independent schedulers monitor missing/unstarted runs beyond worker self-reporting.
- [ ] Track offered/accepted/trusted rates, queue backlogs, CPU/heap/GC, and reference QPS.
- [ ] Measure `P50/P95/P99` at exact grain including timeouts rather than averaging shard percentiles.
- [ ] Benchmarks use representative row widths, entropy, skew, bursts, rule mixes, and corrections.
- [ ] Faster candidates ship only after matching semantic oracles and coverage gates.
- [ ] Canaries, rollbacks, and reopens carry end-to-end `source → DQ → policy → consumer` evidence.

### 20.7. Seven Core Principles to Remember

1. **Thread-safe does not mean business-correct.** Atomic counters can tally 17 raw deliveries accurately while getting business count 15 wrong; concurrent maps can overwrite newer revisions without authority logic.
2. **Fix grain before scaling concurrency.** Canonicalize source identities/revisions and pin source/ref/rule versions prior to sharding; retry attempts differ from logical events and effects.
3. **Absent data still requires explicit expectations.** Expected source manifests and expected rule inventories remain independent of arrivals or worker submissions, catching missing E16 and any `MISSING_RESULT`.
4. **Reducers need sound algebra and provenance.** Use exact `BigDecimal`/sums/set unions or boundary-aware state for ordered checks—never trust averaged local p99s, `double` money totals, or unsynchronized counters.
5. **Execution failures differ from data FAILs.** An E09 timeliness timeout yields 59 trusted results, 1 missing check, and a retry/hold—**never** synthesize PASS or FAIL to pad counts to 60.
6. **Distributed side effects require generations, CAS, and outbox/inbox.** Fencing blocks stale workers, idempotent check keys prevent retry double-counting, and retractions keep current and historical views aligned.
7. In **DATA_QUALITY**, parallel speedup only counts when all six dimensions—**completeness, validity, accuracy, consistency, uniqueness, and timeliness**—stay measured against **the right source, semantics, versions, denominators, and evidence**, with consumers applying matching generations. **Running faster while dropping a single expected check is never a data-quality optimization.**
