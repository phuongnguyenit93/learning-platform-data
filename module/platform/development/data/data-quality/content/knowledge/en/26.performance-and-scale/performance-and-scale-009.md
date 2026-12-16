# Memory Management When Checking Data and Storing Error Samples

## Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish **source data**, **data-quality check state**, **counters/sketches**, **error record samples**, **durable writer queues**, and **published results** within a memory budget.
2. Explain the memory complexity of per-record validation, batch/chunk processing, JOIN/reference lookups, DISTINCT/uniqueness checks, and error sampling.
3. Design a **single-pass** validation pipeline, bounding open partitions and heap-retained items instead of accumulating all failed records inside a `List`.
4. Define a memory budget covering **heap limits, record size caps, cache/reference state, exact-key state, sample bytes, writer queues, runtime overhead, and GC headroom**.
5. Compare **first-K, reservoir sampling, hash-based bottom-K, priority sampling, and stratified quotas**, recognizing bias, reproducibility, ordering effects, and rare-defect cohorts.
6. Build bounded sample storage **per source × rule** with cardinality guards, stable identities and ranks, byte caps, masking/privacy, and retention/TTL policies.
7. Separate **sampling to save memory** from **losing evidence**: every failure must still be counted and retain an appropriate quarantine/audit pointer, whereas debug samples are only a small subset.
8. Recognize when exact stream uniqueness cannot fit in constant memory and requires **partition-scoped state, TTLs, state stores, external sorting, or approximate sketches with disclosed error bounds**.
9. Practice in **PostgreSQL** generating 12,000 synthetic events, evaluating four DQ rules, taking hash-ranked top-K samples, reconciling counts, and explaining memory/sort implications.
10. Practice in **Java 17** generating events via iteration, counting defects, checking duplicates within partition scope, maintaining bounded deterministic bottom-K heaps, and passing golden tests.
11. Design backpressure, disk spilling, checkpoint/restart, reconciliation, observability, and test suites for skew, oversized payloads, retries, late data, writer outages, and low-volume cohorts.
12. Connect this topic to all six dimensions—**completeness, validity, accuracy, consistency, uniqueness, and timeliness**—of the **DATA_QUALITY** service.

## 1. The problem: accurate data quality checks running out of memory

In the **Performance and Scale** chapter, a `DATA_QUALITY` job may evaluate rules completely accurately on 100,000 records yet hit `OutOfMemoryError` at 100 million records. The root cause rarely lies in the rule formula itself; it comes from **materializing every record, collecting every defect, retaining large payloads, building unbounded hash tables, or using unbounded sample-writer queues**.

A typical scenario:

> An orders pipeline validates 20 million events/hour. After a producer emits a wrong type for `amount_vnd`, the error rate spikes from 0.1% to 20%. The job collects every bad record in an `ArrayList<ErrorRecord>` to export JSON. Heap usage balloons from a few hundred MB to multiple GB, GC thrashes continuously, and the worker dies. Because the worker crashed before committing counters and checkpoints, the dashboard ends up looking as if “zero errors occurred”.

There are at least three mistakes here:
- **No bound on error objects** during an error-rate spike.
- **Equating debug samples with the full set of auditable failures**.
- **Failing to decouple metric/quarantine/checkpoint commits from sample-storage capacity**.

The right approach uses bounded state and clearly separates **exact counting**, **minimal evidence retention**, **diagnostic sampling**, and **recovery**.

### 1.1. Three decisions that must stay separate

| Question | Component responsible | Requirement |
| --- | --- | --- |
| How many violations occurred? | Counters/metric aggregation by grain | Complete and accurate over the eligible population |
| Which records must be retained, quarantined, or reconciled? | Durable event/manifest/error ledger | Never dropped arbitrarily due to sample caps |
| Which examples should investigators see? | **Bounded, redacted diagnostic sampler** | Quota-enforced, unbiased within policy, retention-bound |
| Is the data cleared for publication? | DQ gates + evidence + business policy | Never substitute sample counts for failure counts |

Observing three samples never implies total violations equal three. One source may have 67 late events while retaining only 3 samples, yet the metric must still read 67.

### 1.2. The true goal of optimization

It is not merely “using less heap”. The system must:
- Never corrupt numerators or denominators under overload.
- Never alter business-key, watermark, timezone, or rule-version semantics.
- Enforce measurable, testable bounds on in-memory state.
- Provide spill or policy-compliant reject/hold behavior when inputs exceed resources.
- Emit alerts for sample drops, checkpoint lag, writer backlog, and memory pressure.
- Never leak PII or secrets in samples or logs.
- Never produce a **false PASS** when monitoring fails.
- Preserve reproducibility via source offsets, partitions, manifests, and versions.

## 2. Categories of memory inside a validation job

### 2.1. Do not lump everything together as “data memory”

A Java worker can consume memory across:

| Component | Example | Required limit |
| --- | --- | --- |
| Input decoding | Byte buffers, compressed blocks, JSON parser | Max frame size, max nesting, chunk size |
| Active record(s) in flight | Event + schema/metadata | Max event payload; avoid duplicate copies |
| Rule state | Counts, null/invalid frequencies, histograms | Max group cardinality, per-window eviction |
| Exact reference/cache | Key lookups, schema mappings | Entry/byte cap, LRU/TTL; cache miss ≠ invalid |
| Uniqueness state | HashSet keys, exact matching | Partition/window bound or external state store |
| Diagnostic samples | Redacted sample projections | **K per stratum, max strata, max bytes/sample** |
| Async writer queue | Pending sample/error pointers | Bounded queue, timeout/backpressure policy |
| Database query memory | Sort/hash/aggregate, temporary results | Query plan, `work_mem`, indexes, spill |
| Network/storage batches | Compressed output staging | Batch bytes and retry cap |
| JVM runtime overhead | Object headers, pointers, GC, metaspace | Heap headroom, native/off-heap budget |
| Thread stacks | Executor workers, parser threads | Thread concurrency limit |
| Snapshot/checkpoint buffers | State serialization, WAL | Incremental snapshots, max in-flight writes |

Monitor **process/container peak RSS** alongside `used heap`. Heap can remain below `-Xmx` while the container is still `OOMKilled` due to direct buffers, thread stacks, mmap regions, or page cache counted against container limits.

### 2.2. Preliminary budget formula

A model for capacity discussions:

\[
M_{\mathrm{process}}
\approx M_{\mathrm{heap}}+M_{\mathrm{direct}}
+M_{\mathrm{thread}}+M_{\mathrm{native}}+M_{\mathrm{mapping}}
\]

and within heap:

\[
M_{\mathrm{heap,live}}
\lesssim M_{\mathrm{decode}}+
M_{\mathrm{active\_rules}}+
M_{\mathrm{key\_state}}+
M_{\mathrm{samples}}+
M_{\mathrm{writer\_queue}}+
M_{\mathrm{other}}.
\]

The $\lesssim$ symbol emphasizes that this is an **assumption-driven model**, not exact footprint measurement. Object headers, alignment, backing arrays, hash-table load factors, GC behavior, and library caches require explicit headroom and empirical measurement.

### 2.3. Bound concurrency and strata, not just per-object size

Suppose each serialized sample is capped at 256 bytes. Even if you keep at most 3 samples per **source × rule**, if source IDs come from untrusted input and explode to 1 million, memory still grows unbounded.

Therefore enforce all of:
- `MAX_SOURCES=3` in the fixture.
- `MAX_RULES=4`.
- `MAX_STRATA=MAX_SOURCES×MAX_RULES=12`.
- `K_PER_STRATUM=3`.
- `MAX_LIVE_SAMPLES=12×3=36`.
- `MAX_SERIALIZED_SAMPLE_BYTES=256`.

This bounds the **serialized sample projection footprint** at:

\[
B_{\mathrm{samples,serialized}}
\le 12\times 3\times 256
=\mathbf{9,216\ bytes}.
\]

This is **not** the full Java heap limit: sample objects also hold strings, ranks, `PriorityQueue` arrays, and JVM overhead. These numbers are **synthetic learning values** illustrating the mechanism, not production defaults.

### 2.4. Size for worst-case conditions, not averages

When normal error rates sit at 0.1%, tests with a few bad rows pass effortlessly. Yet after a schema break upstream, 100% of events can fail a rule. With an unbounded `List<Error>`:

\[
M_{\mathrm{unbounded}}=O(N_{\mathrm{bad}}).
\]

With 12 fixed strata and fixed $K$:

\[
M_{\mathrm{sample\_state}}=O(12K),
\]

regardless of how large $N_{\mathrm{bad}}$ grows, **provided the stratum universe is capped** and per-sample payload caps are enforced—while failure counters still cover every single record.

## 3. Choose rule grain and state lifetime before optimizing

### 3.1. How long does state live?

| DQ rule | Can it run in O(1) per record? | State required |
| --- | --- | --- |
| Field-type validity | Yes | Counters, rule/schema version |
| Attribute completeness | Yes | Seen/missing counters over eligible physical rows |
| Expected-key coverage | Not from physical rows alone | Expected-key manifest / join state |
| Basic timeliness | Yes if clocks exist | Event/ingest timestamps and per-window counters |
| Ledger accuracy | Needs reference | Versioned external lookup/cache with bounded concurrency |
| Cross-field consistency | Usually yes | Single record and rule counters |
| Cross-source consistency | Not trivially | Buffered joins, windows, and state TTL |
| Exact uniqueness within window | Needs seen keys or external state | $O(\text{distinct keys in window})$ if using `HashSet` |
| Exact uniqueness across all history | Impossible in constant memory for unbounded keys | Persistent index/state store / external sort |
| Distinct estimation | Can use approximate sketches | Explicit error/false-positive contract |

**Never** advertise exact uniqueness as “$O(1)$ memory” by merely moving a `HashSet` into an unbounded object cache. State clearly where exact state lives: heap, RocksDB/state store, database index, or local disk spill.

### 3.2. Windowed state and eviction

In the lab fixture:
- One **partition = source × window**, holding exactly 1,000 physical events.
- Exact duplicate detection uses one `HashSet` scoped to the current partition only.
- Once the partition finishes and counters commit, the set is discarded/reused.
- At any instant, at most **one partition is active**.
- DQ counters move to a tiny summary table without retaining raw physical rows.

In production, multiple partitions process concurrently; compute:

\[
M_{\mathrm{key\_state}}
\approx P_{\mathrm{active}}\times
N_{\mathrm{unique/window}}\times
B_{\mathrm{entry,heap}}
\]

where $P_{\mathrm{active}}$ is active open partitions. Multiplying parallelism by 4 without raising the memory budget scales state pressure roughly linearly.

### 3.3. Eviction has business semantics

Never clear key state the moment a parser finishes its buffer if the window is not yet `FINAL` and late arrivals/replays remain possible. Require:
1. Window definitions based on event time and watermarks.
2. State retention across allowed lateness.
3. Eviction only after satisfying finality contracts.
4. Policy for post-eviction late events (**retraction, restatement, reject, or quarantine**), never silently counted as fresh normal data.
5. Persisted source offsets/checkpoints and state version identifiers.
6. Idempotent downstream publication checks.

## 4. Why storing every bad record in memory is hazardous

### 4.1. A widespread mistake

~~~java
// Anti-pattern illustration — DO NOT use at scale.
List<String> everyBadPayload = new ArrayList<>();
for (String payload : unboundedInput) {
    if (!isValid(payload)) {
        everyBadPayload.add(payload);
    }
}
~~~

Memory extends beyond raw JSON string bytes to reference arrays, backing byte/char arrays, nested deserialized trees, retained parser buffers, and GC overhead. Worse, keeping raw PII inside error samples can breach processing purpose and retention rules.

### 4.2. Four required output artifacts

1. **Counters/metrics:** total eligible, passed, and failed counts by dataset/rule/window with commit/replay guarantees.
2. **Error evidence ledger:** source event ID, snapshot/offset, rule ID, reason, revision, and manifest/reference pointer—durable when legal/financial/audit demands apply, **independent of the debug sampler cap**.
3. **Diagnostic samples:** redacted, size-bounded, small in count so engineers understand failure modes, governed by selection policy and retention.
4. **Incident/consumer verdicts:** severity, data owner, hard gates, publication status, and remediation tracking.

Never turn the sampler into the sole source of evidence. During error spikes when the sampler drops candidates, increment `sample_candidates_seen`/`sample_not_retained` counters while **total rule failures** never shrink.

### 4.3. Defer constructing sample projections

Inside the validation loop:
- Compute rule flags and required counters first.
- Compute sample rank only for failing candidates.
- Construct/redact the sample projection only when its rank qualifies for the current top-K (where feasible).
- Reject oversized payloads right at the parser/gateway per contract rather than allocating a giant log string.
- Handle redaction failures explicitly: **never emit raw data**, emit `SAMPLE_REDACTION_FAILED`, and alert operators.

This optimizes the allocation path: building an error object or JSON string for **every** failure prior to checking the cap generates severe GC churn even when live heap stays small.

## 5. Error sampling methods and bias

### 5.1. First-K: easy to code, rarely representative

Retain the first three errors per rule/source:

~~~text
if sample_count[stratum] < 3:
    keep(redacted_error)
else:
    increment(rejected_by_sample_cap)
~~~

Pros: no ranking or PRNG needed, deterministic on input order, cheap. Cons: when inputs arrive sorted by event time or partition, samples reflect only the beginning of the period and miss late defects. **First-K is not a random sample.**

Use First-K when the goal is simply “first few failures to inspect”, **never** advertise it as representative of the full error distribution.

### 5.2. Reservoir sampling (Algorithm R)

For a stratum with unknown failure count $n$ and quota $K$:
1. Keep the first $K$ failures.
2. Upon encountering the $i$-th failure ($i > K$), draw an integer uniformly from $[1, i]$.
3. If the integer is $\le K$, replace the sample at that slot.
4. Otherwise, discard the candidate.

Assuming a proper random source:

\[
P(\text{each failure is retained})=\frac{K}{n}.
\]

Reservoir sampling uses $O(K)$ memory, **yet depends on stream ordering and RNG state**. Replaying under different chunking or parallelism alters selected samples; reproducibility requires pinning seed and stream order.

### 5.3. Stable hash-based Bottom-K (used in this lesson)

For each stable sample identity $\mathit{id}$, compute rank:

\[
r(\mathit{id})=H(\mathrm{seedVersion}\parallel
\mathrm{source}\parallel\mathrm{rule}\parallel
\mathrm{window}\parallel \mathit{id}).
\]

Retain the **$K$ smallest ranks** per `source × rule`. When the hash distributes nearly uniformly and IDs cannot manipulate ranks, the result approximates a random subset independent of traversal order. Two chunks merge cleanly by taking bottom-K of the union of their local bottom-Ks.

**Requirements**:
- Sample identities must distinguish physical deliveries/revisions; never reuse a shared business key across separate deliveries and overwrite slots.
- Hash, salt, and canonical encoding must match identically across all workers.
- Define deterministic tie-breaking for hash collisions or identical IDs.
- Prevent inputs from supplying untrusted custom strata to blow up map cardinality.
- Use **keyed HMAC** against adversarial inputs or guessing risks; raw hashes/public seeds do **not** anonymize PII.
- Never run `ORDER BY event_at LIMIT 3` and call it near-random.

### 5.4. Per-stratum quotas and global budget

If one source emits 100,000 failures while another emits just 3, a global bottom-K=3 often starves the smaller source. Stratification preserves visibility:
- $K=3$ per `source × rule`.
- Priority overrides for CDE/high-severity rules are allowed, **provided quotas are explicitly versioned**.
- Enforce hard caps on total strata and total live samples to bound memory.
- Record `candidates_seen` and `samples_retained` per stratum so sampling fractions stay transparent.
- Close/evict samples by window/TTL instead of maintaining an endlessly growing multi-year reservoir.

**Never** present a 3/1,000 sample for a rare rule as “representative of enterprise-wide errors”; it is a conditional stratum sample whose selection probability varies with stratum failure volume.

### 5.5. Sampling both rare and newly emerging failures

A practical budget splits slots across:
- Deterministic bottom-K for stable representation.
- Small $K$ reserved for **first/newly seen reason codes** or new schema versions.
- Small $K$ for **most recent windows** during active incidents.
- Priority quotas for critical rules.

Every sub-tier **must count toward the global cap**. Adding “just a few extra special samples” outside the cap breaks bounded memory guarantees.

## 6. Error samples must not carry raw sensitive data

### 6.1. Persist only a minimal projection

A useful diagnostic sample typically needs only:

~~~json
{
  "dataset": "orders",
  "window": 2,
  "rule_id": "INVALID_TYPE",
  "finding_code": "AMOUNT_JSON_STRING",
  "event_token": "synthetic_orders_w2_e0019",
  "source_offset": "simulated:orders:w2:19",
  "rule_version": "dq-fixture-v1",
  "observed_type": "string"
}
~~~

Here `event_token` is a synthetic identifier **containing zero PII**. Production must never store raw customer emails, phones, payment data, auth headers, free-text bodies, or raw IDs without explicit justification. When stable tokens are needed, use managed-key HMACs rather than guessable public hashes.

### 6.2. Small on the wire, large on the heap

Suppose serialized JSON is 160 bytes. In Java, the live heap footprint includes:
- Six `String` references plus the `String` objects themselves.
- Backing byte/char arrays, rank hashes, and priority-queue nodes.
- Auxiliary metadata for sample IDs, rules, and timestamps.
- Potentially one copy in a logger and another in a writer if carelessly coded.

Therefore:
- Profile allocations with JFR/JMH in a realistic environment.
- Enforce UTF-8 byte limits on the serialized projection.
- Never rely on `String.length()` as UTF-8 byte size (multi-byte characters differ).
- Reuse pooled buffers and avoid retaining slices pointing into large raw input buffers.
- Once serialized, drop references to parsed trees and original JSON strings immediately.

### 6.3. Byte caps, overflow, and access control

Illustrative policy: 256 UTF-8 bytes per **sample projection**, max 36 live samples. When a projection exceeds the cap:
1. Emit only whitelisted fields and redacted descriptive attributes.
2. Truncate descriptive fields if policy allows, preserving valid UTF-8 and flagging `TRUNCATED`.
3. If meaning or redaction cannot be preserved safely, **drop the sample** and record a projection error.
4. Never truncate a raw source record and pretend it suffices as correction evidence.
5. Audit viewer permissions and enforce data retention/deletion rules including backups where required.

Security and privacy must be enforced in serializers, stores, APIs, and loggers—documentation recommendations alone are never enough.

## 7. The six DQ dimensions and memory footprint per check

| Dimension | Standard measurement | What drives memory growth |
| --- | --- | --- |
| **Completeness** | Expected keys / required fields present? | Expected-key manifests, source/reference joins |
| **Validity** | Types, formats, enums, ranges valid? | Deserialization trees, regex backtracking, schema lookups |
| **Accuracy** | Matches ledger / source of truth? | Reference indexes, random lookup caches, join/sort state |
| **Consistency** | Cross-field/cross-source constraints? | Multi-stream buffered joins, state TTL |
| **Uniqueness** | Duplicate business keys? | Exact seen-key sets, idempotency ledgers |
| **Timeliness** | Event vs ingest/availability deadlines? | Out-of-order buffers, watermarks, window state |

A sound streaming design **does not force** every dimension into constant memory. Instead, it explicitly accounts for **exact state costs**, when to externalize state, and when outputs are approximate.

### 7.1. Attribute completeness vs expected-key coverage

In the fixture, rule `MISSING_FIELD` counts physical records missing a required attribute:

\[
\mathrm{attribute\_completeness} =
1-\frac{\mathrm{missing\_field}}{\mathrm{observed\_physical}}.
\]

This never implies every **expected source event ID** arrived. Expected-key coverage requires an independent key manifest and duplicate-aware matching:

\[
\mathrm{key\_coverage}=
\frac{\mathrm{matched\_distinct\_expected\_keys}}{\mathrm{expected\_keys}}.
\]

Both belong to Completeness, yet differ in **grain and state requirements**.

### 7.2. Exact uniqueness has an information-theoretic lower bound

Determining whether an arbitrary key ever appeared in **all prior history** requires state scaling with distinct keys (or querying a persistent store). A `Bloom filter` caps memory and quickly filters **definite negatives**, yet produces false positives; never treat a Bloom hit as proven duplicate status without exact store confirmation.

A `HyperLogLog` sketch estimates distinct counts with bounded error, **never** identifying which exact event collided for quarantine. Every approximate structure requires explicit error/FP contracts and business sign-off before touching hard gates.

## 8. Golden dataset: 12,000 events across 12 partitions

### 8.1. Synthetic data contract

- Sources: `orders`, `customers`, `inventory`.
- Windows/partitions: `W0, W1, W2, W3` (four independent windows, already `FINAL` in the fixture).
- Each `source × window` contains **1,000 physical deliveries** → total **3 × 4 × 1,000 = 12,000**.
- Four rules: `INVALID_TYPE`, `MISSING_FIELD`, `DUPLICATE_KEY`, `LATE_EVENT`.
- A single record can fail multiple rules in reality; **this fixture intentionally places index ranges disjointly** to keep rule counts clean.
- Diagnostic samples: max **$K=3$ per `source × rule`**, max 12 strata and 36 slots.
- Serialized sample summary capped at 256 bytes; theoretical serialized projection cap ≤ 9,216 bytes, **excluding Java heap overhead**.
- One exact business-key set serves **only the partition currently in flight**, then is freed; no stream-wide in-memory set.
- No reference source of truth or cross-source consistency dataset exists here; **accuracy and consistency** are **not evaluated** in this fixture (never assign them 100%).
- Physical delivery identity differs from business key; under replay, physical IDs, offsets, and revisions must be tracked separately.

### 8.2. Failure table by source × window

| Source | Window | Observed | `INVALID_TYPE` | `MISSING_FIELD` | `DUPLICATE_KEY` | `LATE_EVENT` |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| orders | W0 | 1,000 | 2 | 0 | 0 | 10 |
| orders | W1 | 1,000 | 5 | 1 | 2 | 12 |
| orders | W2 | 1,000 | 20 | 2 | 4 | 30 |
| orders | W3 | 1,000 | 3 | 0 | 1 | 15 |
| customers | W0 | 1,000 | 1 | 3 | 0 | 5 |
| customers | W1 | 1,000 | 1 | 2 | 1 | 6 |
| customers | W2 | 1,000 | 2 | 5 | 1 | 8 |
| customers | W3 | 1,000 | 2 | 4 | 2 | 4 |
| inventory | W0 | 1,000 | 4 | 0 | 1 | 8 |
| inventory | W1 | 1,000 | 6 | 0 | 1 | 14 |
| inventory | W2 | 1,000 | 8 | 1 | 3 | 25 |
| inventory | W3 | 1,000 | 5 | 0 | 1 | 9 |

All counts represent **rule-level failure observations**, not distinct failing records when rules overlap in general data.

### 8.3. Golden totals

| Source | Physical rows | Invalid | Missing attribute | Duplicate business key | Late |
| --- | ---: | ---: | ---: | ---: | ---: |
| orders | 4,000 | 30 | 3 | 7 | 67 |
| customers | 4,000 | 6 | 14 | 4 | 23 |
| inventory | 4,000 | 23 | 1 | 6 | 56 |
| **Total** | **12,000** | **59** | **18** | **17** | **146** |

Total **240 rule-failure observations**. Within this specific fixture, rule index ranges do not overlap, so 240 physical deliveries each fail one rule; **never generalize 240 as distinct failing records in production** where one record can fail multiple rules.

### 8.4. Retained sample bounds in the fixture

Each `source × rule` retains up to 3 samples. Every stratum has at least 3 failures **except `inventory × MISSING_FIELD`, which has only 1 failure**.

| Source | Invalid samples | Missing samples | Duplicate samples | Late samples | Total samples |
| --- | ---: | ---: | ---: | ---: | ---: |
| orders | 3 | 3 | 3 | 3 | 12 |
| customers | 3 | 3 | 3 | 3 | 12 |
| inventory | 3 | **1** | 3 | 3 | 10 |
| **Total** | **9** | **7** | **9** | **9** | **34** |

Hence:
- **Max slots = 36**, yet **actual retained = 34**, not 36.
- **Candidates seen = 240**, retained 34, not retained 206.
- Serialized sample bytes ≤ **34 × 256 = 8,704 bytes**.
- Theoretical all-slot cap remains **9,216 bytes**.
- The sample cap never lowers the total count of 240 rule failures.

### 8.5. How exact synthetic duplicates are generated

Within each partition, given `D = duplicate_count`:
- Ordinals `50..(50+D−1)` assign keys `K50..`.
- Ordinals `100..(100+D−1)` **reuse those matching business keys** instead of `K100..`.
- All other ordinals receive `K<ordinal>`.

The exact seen-key set records each original key once, then spots the second occurrence at ordinals `100..`, producing exact duplicate count `D`. Because `D ≤ 4`, those keys never overlap invalid indices `0..19`, missing indices at the tail of the window, or late indices `300..`, keeping error classes disjoint in the fixture.

### 8.6. Synthetic failure predicates for reproduction

Per source/window:
- `INVALID_TYPE` if `index < invalid_count`.
- `MISSING_FIELD` if `index >= 1000 - missing_count`.
- `DUPLICATE_KEY` if `business_key` is already in the seen set (never hardcode by index).
- `LATE_EVENT` if `300 <= index < 300 + late_count`.

Rule evaluation inspects one transient event at a time without retaining all 12,000 events. Both SQL and Java implement these predicates matching the golden counts.

## 9. Metrics that must be tracked when optimizing memory

| SLI / metric | Grain / definition | Why it matters |
| --- | --- | --- |
| `processed_records_total` | Source/window/run | Denominator and checkpoint progress |
| `dq_failures_total{rule}` | Source/rule/window | Independent of sample caps |
| `diagnostic_sample_candidates_total` | Source/rule | Volume offered to sampler |
| `diagnostic_samples_retained` | Source/rule | Actual retained quota |
| `diagnostic_sample_not_retained_total` | Source/rule | Ranked/capped out, not lost failures |
| `sample_projection_rejected_total` | Rule/reason | Oversize or redaction failures |
| `sample_writer_queue_depth` | Worker | Backpressure signal |
| `sample_writer_lag_seconds` | Worker/target | Diagnostic availability latency |
| `sample_writer_dropped_total` | Reason/priority | Must stay separate from DQ failures |
| `exact_key_state_entries` | Partition/worker | Uniqueness RAM and TTL pressure |
| `active_partition_count` | Worker | State multiplication factor |
| `heap_used_after_gc_bytes` | Worker | Live heap trend (sampled, not per record) |
| `jvm_allocated_bytes_rate` | Worker | GC churn/allocation cost |
| `container_memory_working_set_bytes` | Pod/process | Off-heap/native OOM visibility |
| `gc_pause_p95_seconds` | Instance | Tail latency and timeouts |
| `checkpoint_age_seconds` | Worker | Replay and coverage impact |
| `spill_bytes_total` | Worker/job | State spilling to disk |
| `late_events_after_finalization_total` | Source/window | Window restatement integrity |
| `quality_evidence_final_coverage` | Windows | Monitor downtime ≠ clean data |
| `error_ledger_write_failures_total` | Source/run | Protects audit evidence |

Memory SLOs must pair with measurement-integrity SLOs: a worker that stays online by **losing 40% of failure counts** under memory pressure has failed. Label cardinality must also be capped: never put `event_id`, `raw_error`, or `user_id` into metric labels lest time series explode.

## 10. Reference architecture: accurate checks, small samples, durable storage

~~~mermaid
flowchart TD
    A["Source partitions / bounded chunks"] --> B{"Frame size / parse guard"}
    B -->|Too large| Q["Quarantine pointer + resource error"]
    B -->|OK| C["Record-level DQ rules"]
    C --> D["Exact counters by source / rule / window"]
    C --> E["Bounded key state + watermark"]
    C --> F["Error ledger pointer / stable ID"]
    C --> G["Whitelisted stratum + deterministic rank"]
    G --> H["Top K per source-rule, global cap"]
    H --> I["Redacted projection <= byte cap"]
    I --> J["Bounded writer queue"]
    J --> K["Durable sample store + TTL"]
    J -->|Backpressure/failure| L["Error metrics + retry/hold policy"]
    D --> M["Checkpoint + metric reconciliation"]
    E --> M
    F --> N["Durable audit/quarantine, independent of sample cap"]
    M --> O["Quality gates / dashboards"]
    K --> P["Diagnostic sample viewer, RBAC"]
    L --> O
~~~

**Critical rule:** when an error ledger is mandatory for auditing, ledger write failures must trigger **policy-compliant `FAIL`/`HOLD`/retry**, never “keep going normally because samples succeeded”. Diagnostic sample writers may carry lower priority than metrics and evidence ledgers, provided sample drops are counted transparently.

## 11. PostgreSQL: generating 12,000 events without loading raw files

### 11.1. Data definition and assumptions

The queries target **PostgreSQL 14+**, executed sequentially within **one session** using `TEMP TABLE`/`TEMP VIEW`. No production schema is needed; all data is synthetic.

The config table has **12 rows** (3 sources × 4 windows). Its failure columns serve as **reference expectations**, not precomputed results; we synthesize event-level data from the config and measure it back to catch discrepancies.

~~~sql
CREATE TEMP TABLE dq_mem_fixture (
    source_id TEXT NOT NULL
      CHECK (source_id IN ('orders','customers','inventory')),
    window_id INTEGER NOT NULL
      CHECK (window_id BETWEEN 0 AND 3),
    expected_events INTEGER NOT NULL
      CHECK (expected_events=1000),
    observed_events INTEGER NOT NULL
      CHECK (observed_events=1000),
    invalid_n INTEGER NOT NULL
      CHECK (invalid_n BETWEEN 0 AND 50),
    missing_n INTEGER NOT NULL
      CHECK (missing_n BETWEEN 0 AND 50),
    duplicate_n INTEGER NOT NULL
      CHECK (duplicate_n BETWEEN 0 AND 20),
    late_n INTEGER NOT NULL
      CHECK (late_n BETWEEN 0 AND 50),
    PRIMARY KEY (source_id,window_id)
);

INSERT INTO dq_mem_fixture (
    source_id,window_id,expected_events,observed_events,
    invalid_n,missing_n,duplicate_n,late_n
)
VALUES
  ('orders',0,1000,1000,2,0,0,10),
  ('orders',1,1000,1000,5,1,2,12),
  ('orders',2,1000,1000,20,2,4,30),
  ('orders',3,1000,1000,3,0,1,15),
  ('customers',0,1000,1000,1,3,0,5),
  ('customers',1,1000,1000,1,2,1,6),
  ('customers',2,1000,1000,2,5,1,8),
  ('customers',3,1000,1000,2,4,2,4),
  ('inventory',0,1000,1000,4,0,1,8),
  ('inventory',1,1000,1000,6,0,1,14),
  ('inventory',2,1000,1000,8,1,3,25),
  ('inventory',3,1000,1000,5,0,1,9);
~~~

Goal: **avoid creating a 12,000-row raw JSON table** purely for illustration. `generate_series` emits per-partition ordinals. In real systems, stream via cursors/chunks rather than materializing everything on the application heap.

### 11.2. Generating the event stream from the 12 config rows

~~~sql
CREATE TEMP VIEW dq_mem_synthetic_events AS
SELECT
    f.source_id,
    f.window_id,
    g.ordinal,
    f.source_id || ':W' || f.window_id
      || ':E' || lpad(g.ordinal::TEXT,4,'0')
        AS delivery_id,
    CASE
      WHEN g.ordinal>=100
       AND g.ordinal<100+f.duplicate_n
        THEN 'K'||(g.ordinal-50)::TEXT
      ELSE 'K'||g.ordinal::TEXT
    END AS business_key,
    (g.ordinal<f.invalid_n) AS invalid_type,
    (g.ordinal>=f.observed_events-f.missing_n)
      AS missing_field,
    (
      g.ordinal>=300
      AND g.ordinal<300+f.late_n
    ) AS late_event
FROM dq_mem_fixture AS f
CROSS JOIN LATERAL
  generate_series(0,f.observed_events-1)
    AS g(ordinal);
~~~

- `delivery_id` is the synthetic **physical delivery** identifier.
- `business_key` represents a business key that can collide within a `source × window`.
- `invalid_type`, `missing_field`, and `late_event` are illustrative predicates; in production they derive from real schema/field checks and timestamps.
- Each `(source_id, window_id, ordinal)` appears once in the fixture.
- Never assume every real duplicate is a retry of the same physical delivery; track stable event IDs, revisions, and source offsets.

### 11.3. Exact duplicate detection using a window function

~~~sql
CREATE TEMP VIEW dq_mem_flags AS
SELECT
    e.*,
    (
      ROW_NUMBER() OVER (
        PARTITION BY
          source_id,window_id,business_key
        ORDER BY ordinal
      ) > 1
    ) AS duplicate_key
FROM dq_mem_synthetic_events AS e;
~~~

This marks the first occurrence of each business key as non-duplicate and subsequent occurrences as duplicates. In production, define precedence by event time, source commit, or revision rather than relying arbitrarily on `ordinal` if order is untrusted.

**Important SQL memory note:** `ROW_NUMBER() OVER ... ORDER BY` can trigger `Sort` or `WindowAgg` over all events. PostgreSQL uses `work_mem` and spills to temporary files when exceeded—**a view gives no $O(1)$ memory guarantee**. Inspect `EXPLAIN (ANALYZE, BUFFERS, SETTINGS)` in representative test environments and monitor temp disk bytes.

### 11.4. Exact counts per source × window

~~~sql
CREATE TEMP VIEW dq_mem_metrics AS
SELECT
    source_id,window_id,
    COUNT(*) AS observed,
    COUNT(*) FILTER (WHERE invalid_type)
      AS invalid_count,
    COUNT(*) FILTER (WHERE missing_field)
      AS missing_count,
    COUNT(*) FILTER (WHERE duplicate_key)
      AS duplicate_count,
    COUNT(*) FILTER (WHERE late_event)
      AS late_count
FROM dq_mem_flags
GROUP BY source_id,window_id;
~~~

Compare against expected configuration:

~~~sql
SELECT
    f.source_id,f.window_id,
    f.observed_events,m.observed,
    f.invalid_n,m.invalid_count,
    f.missing_n,m.missing_count,
    f.duplicate_n,m.duplicate_count,
    f.late_n,m.late_count
FROM dq_mem_fixture AS f
JOIN dq_mem_metrics AS m
  ON m.source_id=f.source_id
 AND m.window_id=f.window_id
ORDER BY f.source_id,f.window_id;
~~~

This must return **12 rows** with every expected/actual pair equal. Never reuse `COUNT(*)` from another join as the input population without guarding against row multiplication.

## 12. PostgreSQL: error events, stratum quotas, and deterministic samples

### 12.1. Exploding one record into multiple rule-failure observations

~~~sql
CREATE TEMP VIEW dq_mem_error_events AS
SELECT
    f.source_id,
    f.window_id,
    f.ordinal,
    f.delivery_id,
    f.business_key,
    errors.rule_id,
    f.source_id || '|' || errors.rule_id
      || '|' || f.window_id || '|' || f.ordinal
        AS sample_identity
FROM dq_mem_flags AS f
CROSS JOIN LATERAL (
  VALUES
    ('INVALID_TYPE'::TEXT,f.invalid_type),
    ('MISSING_FIELD'::TEXT,f.missing_field),
    ('DUPLICATE_KEY'::TEXT,f.duplicate_key),
    ('LATE_EVENT'::TEXT,f.late_event)
) AS errors(rule_id,is_bad)
WHERE errors.is_bad;
~~~

Each physical event can emit multiple `rule_id` rows if multiple rules fail—**ideal** for per-rule totals, though asking how many physical deliveries failed requires `COUNT(DISTINCT delivery_id)`. In this fixture, predicates are disjoint.

### 12.2. Metric totals independent of sample caps

~~~sql
SELECT
    rule_id,
    COUNT(*) AS rule_failure_observations
FROM dq_mem_error_events
GROUP BY rule_id
ORDER BY rule_id;
~~~

Expected:

~~~text
DUPLICATE_KEY  17
INVALID_TYPE   59
LATE_EVENT    146
MISSING_FIELD  18
TOTAL         240
~~~

The `TOTAL` line is the sum of the rule totals, not a separate row returned by the query.

### 12.3. Hash-ranked bottom-K per source × rule

The SQL example uses `md5` **strictly for deterministic simulation ordering** with zero security claims. Never use MD5 as an anonymization token or MAC; production should consider keyed HMAC-SHA256 with managed keys, versioned seeds, and identical ranking across all workers.

~~~sql
CREATE TEMP VIEW dq_mem_ranked_errors AS
SELECT
    e.*,
    md5(
      'dq-mem-seed-v1|' || e.source_id || '|'
      || e.rule_id || '|' || e.window_id || '|'
      || e.ordinal
    ) AS sample_rank_hash,
    ROW_NUMBER() OVER (
      PARTITION BY e.source_id,e.rule_id
      ORDER BY
        md5(
          'dq-mem-seed-v1|' || e.source_id
          || '|' || e.rule_id || '|'
          || e.window_id || '|' || e.ordinal
        ),
        e.window_id,
        e.ordinal
    ) AS sampling_rank
FROM dq_mem_error_events AS e;
~~~

- Retains the 3 smallest hashes per `source × rule`.
- Tie-break `(window_id, ordinal)` prevents nondeterminism on identical hash ranks.
- Samples span **all four windows** within each `source × rule` rather than taking 3 per window.
- If production needs per-window samples, include `window` in the stratum and **recalculate `max_strata × K`**.
- SQL `ROW_NUMBER` may sort **all error candidates**, unlike the bounded Java heap in the next section—never claim this query runs in $O(K)$ RAM.

### 12.4. Retain only redacted sample projections within the byte cap

~~~sql
CREATE TEMP VIEW dq_mem_samples AS
WITH candidates AS (
  SELECT
      source_id,window_id,ordinal,delivery_id,
      rule_id,sample_rank_hash,
      jsonb_build_object(
        'source',source_id,
        'window',window_id,
        'rule',rule_id,
        'event_token',delivery_id,
        'sample_rank',sample_rank_hash
      ) AS redacted_projection
  FROM dq_mem_ranked_errors
  WHERE sampling_rank<=3
)
SELECT
    *,
    octet_length(redacted_projection::TEXT)
      AS projection_utf8_bytes
FROM candidates
WHERE octet_length(redacted_projection::TEXT)<=256;
~~~

IDs and payloads here are **purely synthetic and carry no personal data**. In production, apply whitelisted projections and tokenization/authorization before serializing—never pull raw fields from PII-bearing payloads.

Filtering `octet_length(...) <= 256` suffices for this demo; in production, oversize samples must increment `sample_projection_rejected_total` rather than vanishing silently. Moreover, sample byte counts exclude database row metadata, WAL, indexes, or Java heap objects.

### 12.5. Golden retention counts

~~~sql
SELECT
    source_id,rule_id,
    COUNT(*) AS retained_samples
FROM dq_mem_samples
GROUP BY source_id,rule_id
ORDER BY source_id,rule_id;
~~~

Expect **34 retained samples** across sources:
- `orders`: `3 + 3 + 3 + 3 = 12`.
- `customers`: `3 + 3 + 3 + 3 = 12`.
- `inventory`: `3 + 1 + 3 + 3 = 10`.

If the projection byte cap rejects a candidate, retained samples can fall below quota. **Never backfill a rank-4 candidate without an explicit selection/redaction policy.** In this fixture all fields are short, so every candidate passes.

### 12.6. Reconciling samples against failure totals

~~~sql
WITH per_stratum AS (
  SELECT
      source_id,rule_id,
      COUNT(*) AS failures
  FROM dq_mem_error_events
  GROUP BY source_id,rule_id
), retained AS (
  SELECT
      source_id,rule_id,
      COUNT(*) AS kept
  FROM dq_mem_samples
  GROUP BY source_id,rule_id
)
SELECT
    p.source_id,p.rule_id,p.failures,
    COALESCE(r.kept,0) AS samples_retained,
    p.failures-COALESCE(r.kept,0)
      AS failures_not_in_diagnostic_sample
FROM per_stratum AS p
LEFT JOIN retained AS r
  ON r.source_id=p.source_id
 AND r.rule_id=p.rule_id
ORDER BY p.source_id,p.rule_id;
~~~

Total `failures_not_in_diagnostic_sample = 206`. Those **206** are **not skipped checks**—merely rule-failure observations omitted from the diagnostic sample set.

## 13. SQL: golden assertions on totals and sample caps

### 13.1. Zero mismatch between computed metrics and fixture config

~~~sql
WITH mismatches AS (
  SELECT
    f.source_id,f.window_id
  FROM dq_mem_fixture AS f
  LEFT JOIN dq_mem_metrics AS m
    ON m.source_id=f.source_id
   AND m.window_id=f.window_id
  WHERE m.source_id IS NULL
     OR m.observed IS DISTINCT FROM
        f.observed_events
     OR m.invalid_count IS DISTINCT FROM f.invalid_n
     OR m.missing_count IS DISTINCT FROM f.missing_n
     OR m.duplicate_count IS DISTINCT FROM f.duplicate_n
     OR m.late_count IS DISTINCT FROM f.late_n
)
SELECT * FROM mismatches
ORDER BY source_id,window_id;
~~~

Expected: **0 rows**.

### 13.2. Verify sample cap across every stratum

~~~sql
SELECT
  source_id,rule_id,COUNT(*) AS kept
FROM dq_mem_samples
GROUP BY source_id,rule_id
HAVING COUNT(*)>3;
~~~

Expected: **0 rows**.

### 13.3. Verify global sample cap and total event conservation

~~~sql
WITH events AS (
  SELECT COUNT(*) AS physical_count
  FROM dq_mem_synthetic_events
), errors AS (
  SELECT COUNT(*) AS failure_observations
  FROM dq_mem_error_events
), samples AS (
  SELECT
      COUNT(*) AS kept,
      COALESCE(MAX(projection_utf8_bytes),0)
        AS max_projection_bytes
  FROM dq_mem_samples
)
SELECT
    events.physical_count,
    errors.failure_observations,
    samples.kept,
    samples.max_projection_bytes,
    (
      events.physical_count=12000
      AND errors.failure_observations=240
      AND samples.kept=34
      AND samples.kept<=36
      AND samples.max_projection_bytes<=256
    ) AS golden_pass
FROM events
CROSS JOIN errors
CROSS JOIN samples;
~~~

Expected: `golden_pass = TRUE`.

## 14. SQL planner: why can a window query still spill?

### 14.1. Logical views are not in-memory streaming engines

The following operators introduce blocking stages:
- `ROW_NUMBER() OVER (PARTITION BY ... ORDER BY ...)` requires sorting or suitably pre-sorted/indexed inputs.
- `COUNT(DISTINCT)` builds hash/sort state.
- Large reference joins use hash tables or random nested-loop lookups.
- `ORDER BY ... LIMIT K` can use top-N heaps, yet `PARTITION BY source, rule` across multiple strata alters the plan.
- Parallel workers allocate working memory per operator.
- Lateral multi-rule expansion multiplies row counts prior to filtering.
- Building `JSONB` projections for every error prior to ranking inflates allocations and temp bytes.

**Never** look at the final row count (34) and assume the query holds only 34 rows in memory. The SQL executor may buffer 240 error rows, 12,000 source rows, or—at real scale—gigabytes of intermediate data.

### 14.2. Inspecting the plan in a test environment

~~~sql
-- Run only against a fixture/test database within an agreed budget.
EXPLAIN (ANALYZE, BUFFERS, SETTINGS)
SELECT source_id,rule_id,window_id,ordinal
FROM dq_mem_samples
ORDER BY source_id,rule_id,window_id,ordinal;
~~~

Inspect:
- Sort method: quicksort vs top-N heapsort vs external merge.
- Sort memory and disk usage reported.
- Buffers: shared/local/temp hit/read/written.
- Parallel workers, count of sort/hash nodes, actual rows, and timings.
- Dataset skew, join cardinality, and `work_mem`.
- Database temp disk and I/O under high error rates.
- Plan stability as partition counts grow or source indexes change.

Never raise `work_mem` server-wide merely to eliminate one query's spill; preserve capacity and tenant isolation. Every sort/hash node and parallel worker allocates independently. When targeting p95 latency, weigh memory, CPU, spill bytes, disk pressure, and throughput together.

### 14.3. Using indexes, partition pruning, and pre-aggregation properly

- Filter early by dataset/source/window when investigating incidents.
- Project only columns required by rules; avoid `SELECT *` on giant JSON payloads.
- Leverage upstream ordering by source offsets when semantics allow to curb buffering.
- Partition/batch by source and event-time window; externalize exact key state.
- Power dashboards from summaries/counts rather than querying raw error payloads on refresh.
- At massive scale, favor streaming engines with incremental state + checkpoints over full raw scans every minute.
- Never alter skip/quarantine policies just to speed up queries; correctness and evidence gates stay unchanged.

## 15. Designing Java state: single active partition, fixed strata, bottom-K

### 15.1. Invariants to enforce

The Java program in Section 16 intentionally enforces these invariants:

1. **Never build a 12,000-element event list.** Each event is generated in a loop from `Config` and an ordinal, checked, and discarded.
2. **One exact business-key set for the in-flight partition.** The fixture has 1,000 records/window, bounding the set at 1,000 distinct integer keys.
3. **12 static strata:** 3 declared source IDs × 4 rule IDs. Inputs carrying unknown sources/rules are **rejected/routed** rather than growing unbounded map keys.
4. Each `PriorityQueue` retains at most **3 samples**, bounding total live samples at **36**.
5. **Count failures first**, then run ranked sampling.
6. Each sample's rank hashes `(source, rule, window, ordinal, seedVersion)`, keeping selection invariant under partition reordering.
7. Java uses **MD5 purely to match PostgreSQL's built-in `md5()` demo ranking** with identical canonical hashes; it is **not** a security or anonymization primitive.
8. Construct JSON projections only for samples that enter bottom-K; never retain raw payloads or call event `toString()` in logs.
9. During mass error storms, retained sample counts hit their cap while failure counters keep incrementing accurately.
10. Tests assert **logical live-state bounds** rather than brittle heap-RSS thresholds distorted by GC/JVM noise; real memory benchmarking is a separate activity.

### 15.2. Keeping the “worst” retained rank at the head of the `PriorityQueue`

To retain the $K$ **smallest** hashes, the top of the bounded heap must hold the **largest currently retained** rank:

~~~text
heap = max-heap of K selected samples
for each error candidate:
    rank = stable_hash(candidate.identity)
    if heap.size < K:
        insert candidate
    else if candidate.rank < heap.peek().rank:
        evict heap.peek()  // the worst retained rank
        insert candidate
    else:
        ignore diagnostic candidate
    always increment DQ failure counters separately
~~~

Use a max-heap by rank, not a min-heap: flipping the comparator retains the $K$ largest hashes instead of matching SQL's smallest-$K$. Ties require deterministic tie-breaking independent of arrival order.

### 15.3. Actual sample and exact-state memory in the fixture

In the fixture:
- **Max live samples = 36** (actual 34).
- **Serialized projections actual ≤ 8,704 bytes**; all-slot theoretical cap = 9,216 bytes.
- **Max active seen business keys = 1,000** within a partition.
- **12 immutable partition counters** afterward; in production, counters also require lifecycle/retention rather than unbounded growth.
- **Writer queues** are not modeled in the snippet; production needs an independent bounded queue and must never assume in-heap Java samples are already durable.

Never read `8,704 bytes` as “the job uses only 8,704 bytes of heap”. `HashSet` entries, strings/objects, arrays, MD5 digest allocations, JVM overhead, and I/O buffers dominate real memory.

## 16. Java 17: hands-on single-pass pipeline and bounded sampler

### 16.1. Standalone class matching the 12 SQL fixture configs

Save the code below as `BoundedDqSamplerDemo.java` in a Java 17 test project. It relies exclusively on the Java standard library. **Neither `javac` nor `java` was run during authoring**; learners can execute it in an appropriate environment to verify outputs.

In production, replace MD5 with keyed HMAC-SHA256 using a secret key and versioned seed whenever inputs may adversarially influence ranking. MD5 appears here strictly to match PostgreSQL's built-in `md5()` demo function and **must never be used for security, passwords, or pseudonymization**.

### 16.2. Complete Java 17 code

~~~java
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.PriorityQueue;
import java.util.Set;

public final class BoundedDqSamplerDemo {
    static final List<String> SOURCES =
        List.of("orders","customers","inventory");
    static final List<String> RULES =
        List.of(
            "INVALID_TYPE","MISSING_FIELD",
            "DUPLICATE_KEY","LATE_EVENT");

    static final int PER_STRATUM_K = 3;
    static final int MAX_STRATA = 12;
    static final int MAX_SAMPLES = 36;
    static final int MAX_SAMPLE_UTF8_BYTES = 256;
    static final int EVENTS_PER_PARTITION = 1000;
    static final String HASH_SEED_VERSION = "dq-mem-seed-v1";

    record Config(
        String source,int window,
        int invalidN,int missingN,
        int duplicateN,int lateN
    ) {}

    record PartitionMetrics(
        String source,int window,
        int physical,int invalid,
        int missing,int duplicate,int late
    ) {}

    record Sample(
        String source,String rule,
        int window,int ordinal,
        String rank
    ) {
        String deliveryId() {
            return source + ":W" + window + ":E"
                + String.format(Locale.ROOT,"%04d",ordinal);
        }

        String identity() {
            return source+"|"+rule+"|"
                +window+"|"+ordinal;
        }

        String projection() {
            // Only synthetic identifiers and whitelisted fields.
            return "{\"source\":\""+source
                +"\",\"window\":"+window
                +",\"rule\":\""+rule
                +"\",\"event_token\":\""+deliveryId()
                +"\",\"sample_rank\":\""+rank+"\"}";
        }
    }

    static final Comparator<Sample> BEST_FIRST =
        Comparator.comparing(Sample::rank)
            .thenComparingInt(Sample::window)
            .thenComparingInt(Sample::ordinal);

    static final Comparator<Sample> WORST_FIRST =
        BEST_FIRST.reversed();

    static void must(boolean condition,String name) {
        if (!condition) {
            throw new IllegalStateException(name);
        }
    }

    static String md5Rank(
        String source,String rule,int window,int ordinal
    ) {
        String canonical =
            HASH_SEED_VERSION+"|"+source+"|"+rule
            +"|"+window+"|"+ordinal;
        try {
            MessageDigest md=MessageDigest.getInstance("MD5");
            return HexFormat.of().formatHex(
                md.digest(canonical.getBytes(
                    StandardCharsets.UTF_8)));
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(
                "Training hash unavailable",ex);
        }
    }

    static final class BottomK {
        private final Map<String,PriorityQueue<Sample>>
            buckets = new LinkedHashMap<>();
        private final Map<String,Long>
            candidateCounts = new LinkedHashMap<>();

        BottomK() {
            for (String src:SOURCES) {
                for (String rule:RULES) {
                    String key=src+"|"+rule;
                    buckets.put(key,new PriorityQueue<>(
                        PER_STRATUM_K,WORST_FIRST));
                    candidateCounts.put(key,0L);
                }
            }
            must(buckets.size()==MAX_STRATA,
                "Unexpected stratum cardinality");
        }

        private String checkedKey(
            String source,String rule
        ) {
            if (!SOURCES.contains(source)
                || !RULES.contains(rule)) {
                throw new IllegalArgumentException(
                    "Unknown source/rule stratum");
            }
            return source+"|"+rule;
        }

        private void offer(Sample candidate) {
            String key=checkedKey(
                candidate.source(),candidate.rule());
            PriorityQueue<Sample> heap=buckets.get(key);

            // Replayed sample identity must not occupy two slots.
            for (Sample x:heap) {
                if (x.window()==candidate.window()
                    && x.ordinal()==candidate.ordinal()) {
                    return;
                }
            }

            if (heap.size()<PER_STRATUM_K) {
                heap.offer(candidate);
            } else if (
                BEST_FIRST.compare(candidate,heap.peek())<0
            ) {
                heap.poll();
                heap.offer(candidate);
            }
            must(heap.size()<=PER_STRATUM_K,
                "Per-stratum cap broken");
        }

        void observe(
            String source,String rule,
            int window,int ordinal
        ) {
            String key=checkedKey(source,rule);
            candidateCounts.put(
                key,candidateCounts.get(key)+1L);
            offer(new Sample(
                source,rule,window,ordinal,
                md5Rank(source,rule,window,ordinal)));
        }

        // Selection-only merging; counters must be merged separately.
        void mergeSelectedFrom(BottomK other) {
            for (Sample x:other.samples()) {
                offer(x);
            }
        }

        List<Sample> samples() {
            List<Sample> selected=new ArrayList<>();
            for (PriorityQueue<Sample> heap:buckets.values()) {
                selected.addAll(heap);
            }
            selected.sort(
                Comparator.comparing(Sample::source)
                .thenComparing(Sample::rule)
                .thenComparing(BEST_FIRST));
            return List.copyOf(selected);
        }

        long candidatesSeen() {
            long result=0L;
            for (long x:candidateCounts.values()) {
                result+=x;
            }
            return result;
        }

        int selectedCount(String source,String rule) {
            return buckets.get(checkedKey(source,rule)).size();
        }

        int stratumCount() {
            return buckets.size();
        }

        int liveSamples() {
            int result=0;
            for (PriorityQueue<Sample> q:buckets.values()) {
                result+=q.size();
            }
            return result;
        }

        void assertBounds() {
            must(stratumCount()==MAX_STRATA,
                "Unbounded strata");
            must(liveSamples()<=MAX_SAMPLES,
                "Global live sample cap broken");
            for (PriorityQueue<Sample> q:buckets.values()) {
                must(q.size()<=PER_STRATUM_K,
                    "Per-stratum cap broken");
            }
        }
    }

    record Run(
        List<PartitionMetrics> metrics,
        BottomK sampler,
        int peakExactKeys
    ) {}

    static List<Config> fixture() {
        return List.of(
            new Config("orders",0,2,0,0,10),
            new Config("orders",1,5,1,2,12),
            new Config("orders",2,20,2,4,30),
            new Config("orders",3,3,0,1,15),
            new Config("customers",0,1,3,0,5),
            new Config("customers",1,1,2,1,6),
            new Config("customers",2,2,5,1,8),
            new Config("customers",3,2,4,2,4),
            new Config("inventory",0,4,0,1,8),
            new Config("inventory",1,6,0,1,14),
            new Config("inventory",2,8,1,3,25),
            new Config("inventory",3,5,0,1,9)
        );
    }

    static int businessKey(Config cfg,int ordinal) {
        // Occurrences 100..(100+D-1) repeat keys 50..(50+D-1).
        if (ordinal>=100
            && ordinal<100+cfg.duplicateN()) {
            return ordinal-50;
        }
        return ordinal;
    }

    static PartitionMetrics processPartition(
        Config cfg,BottomK sampler,
        int[] peakKeys
    ) {
        must(SOURCES.contains(cfg.source()),
            "Unknown source in fixture");
        must(cfg.window()>=0 && cfg.window()<4,
            "Unexpected window");
        must(cfg.invalidN()>=0 && cfg.invalidN()<=50
            && cfg.missingN()>=0 && cfg.missingN()<=50
            && cfg.duplicateN()>=0 && cfg.duplicateN()<=20
            && cfg.lateN()>=0 && cfg.lateN()<=50,
            "Invalid fixture generator settings");

        Set<Integer> seenBusinessKeys=new HashSet<>();
        int physical=0;
        int invalid=0,missing=0,duplicate=0,late=0;

        for (int ordinal=0;
             ordinal<EVENTS_PER_PARTITION;ordinal++) {
            physical++;

            // Independent field/clock predicates.
            boolean badType=ordinal<cfg.invalidN();
            boolean missingAttr=
                ordinal>=EVENTS_PER_PARTITION-cfg.missingN();
            boolean lateArrival=
                ordinal>=300 && ordinal<300+cfg.lateN();

            // Exact uniqueness within current source-window only.
            int key=businessKey(cfg,ordinal);
            boolean duplicated=!seenBusinessKeys.add(key);

            if (badType) {
                invalid++;
                sampler.observe(
                    cfg.source(),"INVALID_TYPE",
                    cfg.window(),ordinal);
            }
            if (missingAttr) {
                missing++;
                sampler.observe(
                    cfg.source(),"MISSING_FIELD",
                    cfg.window(),ordinal);
            }
            if (duplicated) {
                duplicate++;
                sampler.observe(
                    cfg.source(),"DUPLICATE_KEY",
                    cfg.window(),ordinal);
            }
            if (lateArrival) {
                late++;
                sampler.observe(
                    cfg.source(),"LATE_EVENT",
                    cfg.window(),ordinal);
            }

            // No retained raw events or unbounded error list.
        }

        must(physical==EVENTS_PER_PARTITION,
            "Physical row conservation");
        must(seenBusinessKeys.size()
             ==EVENTS_PER_PARTITION-duplicate,
            "Exact key cardinality changed");
        must(invalid==cfg.invalidN()
            && missing==cfg.missingN()
            && duplicate==cfg.duplicateN()
            && late==cfg.lateN(),
            "Rule counter mismatch for "
              +cfg.source()+" W"+cfg.window());

        peakKeys[0]=Math.max(
            peakKeys[0],seenBusinessKeys.size());
        sampler.assertBounds();

        // The partition-scoped exact set is discarded here.
        return new PartitionMetrics(
            cfg.source(),cfg.window(),
            physical,invalid,missing,duplicate,late);
    }

    static Run run(
        List<Config> input,
        boolean reversePartitions
    ) {
        List<Config> order=new ArrayList<>(input);
        if (reversePartitions) {
            Collections.reverse(order);
        }

        BottomK sampler=new BottomK();
        List<PartitionMetrics> metrics=new ArrayList<>();
        int[] peakKeys={0};
        for (Config cfg:order) {
            metrics.add(processPartition(
                cfg,sampler,peakKeys));
        }

        metrics.sort(
            Comparator.comparing(PartitionMetrics::source)
              .thenComparingInt(PartitionMetrics::window));

        return new Run(
            List.copyOf(metrics),sampler,peakKeys[0]);
    }

    static BottomK mergedFromPartitionTopK(
        List<Config> input
    ) {
        BottomK merged=new BottomK();
        for (Config cfg:input) {
            BottomK local=new BottomK();
            int[] ignoredPeak={0};
            processPartition(cfg,local,ignoredPeak);
            merged.mergeSelectedFrom(local);
        }
        return merged;
    }

    static void checkSampleProjection(Sample sample) {
        byte[] bytes=sample.projection().getBytes(
            StandardCharsets.UTF_8);
        must(bytes.length<=MAX_SAMPLE_UTF8_BYTES,
            "Projection exceeds byte budget");
        must(!sample.projection().contains("password")
            && !sample.projection().contains("email"),
            "Unwanted sensitive field label");
    }

    static void golden(
        List<Config> source,
        Run normal,Run reversed,
        BottomK merged
    ) {
        must(source.size()==12,
            "Expected 12 source-window configs");
        must(normal.metrics().equals(reversed.metrics()),
            "Partition order changed DQ metrics");
        must(normal.peakExactKeys()==1000,
            "Expected peak 1000 exact business keys");
        must(reversed.peakExactKeys()==1000,
            "Reversed run changed peak exact state");

        long physical=0,invalid=0,missing=0,dups=0,late=0;
        Map<String,long[]> bySource=new HashMap<>();
        for (PartitionMetrics x:normal.metrics()) {
            physical+=x.physical();
            invalid+=x.invalid();
            missing+=x.missing();
            dups+=x.duplicate();
            late+=x.late();
            long[] values=bySource.computeIfAbsent(
                x.source(),k -> new long[4]);
            values[0]+=x.invalid();
            values[1]+=x.missing();
            values[2]+=x.duplicate();
            values[3]+=x.late();
        }

        must(physical==12000
            && invalid==59 && missing==18
            && dups==17 && late==146,
            "Global counts changed");

        must(java.util.Arrays.equals(
            bySource.get("orders"),new long[]{30,3,7,67}),
            "orders error counts");
        must(java.util.Arrays.equals(
            bySource.get("customers"),new long[]{6,14,4,23}),
            "customers error counts");
        must(java.util.Arrays.equals(
            bySource.get("inventory"),new long[]{23,1,6,56}),
            "inventory error counts");

        long totalErrorObservations =
            invalid+missing+dups+late;
        must(totalErrorObservations==240,
            "Total rule failures mismatch");

        BottomK sampler=normal.sampler();
        sampler.assertBounds();
        reversed.sampler().assertBounds();
        merged.assertBounds();

        must(sampler.candidatesSeen()==240
            && reversed.sampler().candidatesSeen()==240,
            "Sample candidates must count every rule failure");
        must(sampler.liveSamples()==34
            && reversed.sampler().liveSamples()==34
            && merged.liveSamples()==34,
            "Retained sample count mismatch");

        must(sampler.selectedCount(
            "inventory","MISSING_FIELD")==1,
            "Rare inventory missing rule should retain one");
        for (String src:SOURCES) {
            for (String rule:RULES) {
                int kept=sampler.selectedCount(src,rule);
                must(kept<=PER_STRATUM_K,
                    "Per-stratum quota");
                if (!(src.equals("inventory")
                    && rule.equals("MISSING_FIELD"))) {
                    must(kept==3,
                        "Expected 3 samples for this stratum");
                }
            }
        }

        // Deterministic order-independent top K.
        List<Sample> samples=sampler.samples();
        must(samples.equals(reversed.sampler().samples()),
            "Sampling depends on partition iteration order");
        must(samples.equals(merged.samples()),
            "Global bottom K differs from merged local bottom K");

        long serializedBytes=0L;
        Set<String> sampleIds=new HashSet<>();
        for (Sample x:samples) {
            checkSampleProjection(x);
            must(sampleIds.add(x.identity()),
                "Duplicated physical sample identity");
            must(x.rank().equals(md5Rank(
                x.source(),x.rule(),x.window(),x.ordinal())),
                "Sample rank not reproducible");
            serializedBytes+=x.projection().getBytes(
                StandardCharsets.UTF_8).length;
        }
        must(serializedBytes<=34L*MAX_SAMPLE_UTF8_BYTES,
            "Actual projection budget broken");
        must(serializedBytes<=
            MAX_SAMPLES*MAX_SAMPLE_UTF8_BYTES,
            "Theoretical projection budget broken");

        must(240-sampler.liveSamples()==206,
            "Not-retained debug candidate count mismatch");

        // Stratum cardinality attack must not create buckets.
        boolean rejectedUnknown=false;
        try {
            sampler.observe(
                "untrusted-unbounded-source","INVALID_TYPE",0,0);
        } catch (IllegalArgumentException ok) {
            rejectedUnknown=true;
        }
        must(rejectedUnknown
            && sampler.stratumCount()==12,
            "Unknown source grew sample strata");

        // Rerun with the same seed/canonical rank is reproducible.
        must(normal.metrics().size()==12,
            "Aggregated metric cardinality");
    }

    public static void main(String[] args) {
        List<Config> cfg=fixture();
        Run normal=run(cfg,false);
        Run reversed=run(cfg,true);
        BottomK merged=mergedFromPartitionTopK(cfg);
        golden(cfg,normal,reversed,merged);

        System.out.printf(
            Locale.ROOT,
            "physical=12000 invalid=59 missing=18 "
              +"duplicate=17 late=146%n");
        System.out.printf(
            Locale.ROOT,
            "rule_failures=240 samples=%d max_samples=%d "
              +"not_retained=%d peak_exact_keys=%d%n",
            normal.sampler().liveSamples(),
            MAX_SAMPLES,
            normal.sampler().candidatesSeen()
                -normal.sampler().liveSamples(),
            normal.peakExactKeys()
        );
        System.out.println(
            "Golden tests PASS: SQL fixture parity, "
              +"bounded bottom K, stable merge");
    }
}
~~~

### 16.3. Expected program output

~~~text
physical=12000 invalid=59 missing=18 duplicate=17 late=146
rule_failures=240 samples=34 max_samples=36 not_retained=206 peak_exact_keys=1000
Golden tests PASS: SQL fixture parity, bounded bottom K, stable merge
~~~

This simulated output contains **counts derived directly from the code logic**, not an executed compiler run during Markdown authoring.

### 16.4. Why sample order-independence still carries conditions

- **Partitions** can reorder without changing bottom-K selected identities.
- Within **a single partition**, exact duplicate detection relies on canonical event ordering; shuffling ordinals changes which occurrence of a business key is deemed first and shifts the **error identity**. Hence the program **does not** claim invariant uniqueness semantics if business record order changes.
- Merging per-stratum local bottom-Ks equals the global bottom-K **provided** hash functions and tie-breakers match, local $K \ge$ global $K$, and candidate identities/flags match.
- The Java snippet allocates a `Sample` object and hash string for every failing candidate; live heap is bounded, yet **allocation rate still scales with failures**. Production can compare ranks prior to allocating `Sample`, reuse digest/buffers, and measure via JFR/JMH.
- The code runs sequentially on one worker; `PriorityQueue` is not thread-safe. Parallel production runs need partition ownership, synchronized/immutable merges, or actors paired with a global cap.
- Java tracks only in-memory samples and counters here and **does not persist a durable error ledger**. Pipelines with audit mandates require a durable writer and checkpoint independent of the sampler.
- Demo MD5 is strictly non-cryptographic ranking; changing the hash algorithm or seed requires bumping the sample policy version and resetting expected selected IDs.

## 17. Bound analysis and limits at real scale

### 17.1. Time and memory across approaches

| Approach | Time per candidate | Live memory | Caveat |
| --- | --- | --- | --- |
| Keep every error in `ArrayList` | $O(1)$ amortized append | **$O(E)$** | OOM during error storms |
| First-K per stratum | $O(1)$ | **$O(SK)$** | Biased toward input order |
| Reservoir Algorithm R | $O(1)$ expected | **$O(SK)$** | Depends on RNG and stream order |
| Bottom-K with max-heap | **$O(\log K)$** on swap; hash per candidate | **$O(SK)$** | Identity/rank/collisions, cardinality guard |
| Window exact uniqueness `HashSet` | $O(1)$ average per key | **$O(U_{\mathrm{window}})$** | Large $U_{\mathrm{window}}$ or skew blows up RAM |
| Disk-backed exact key store | I/O & cache dependent | Heap bounded by caches | Disk I/O, TTL/checkpoints, durability |
| Bloom filter | $O(h)$ | Fixed bit array | False positives; requires exact confirm |
| HyperLogLog | Near $O(1)$ | Fixed sketch | Approx distinct only; no duplicate IDs |
| Full SQL sort/window | $O(E\log E)$ typical | Operator-dependent; may spill | `work_mem` × nodes/workers |
| Grouped SQL aggregates | $O(N)$ scan | Group-cardinality dependent | High-cardinality `GROUP BY` |

In the table, $E$ is rule-failure observations, $S$ permitted strata, $K$ per-stratum quota, $U_{\mathrm{window}}$ distinct keys per window, and $N$ total records. Big-O notations are algorithmic approximations; per-candidate hashing and string allocation carry substantial cost when $E$ is large.

### 17.2. Guard against “hidden” cardinality expansion

A common mistake:

~~~java
// Uncapped source IDs => O(unbounded strata).
Map<String,List<String>> examplesBySource = new HashMap<>();
examplesBySource.computeIfAbsent(
    event.source(),x -> new ArrayList<>())
    .add(event.errorText());
~~~

Even if each list caps at 3 items, map keys can still grow without limit. Never key strata by `userId`, `eventId`, `exceptionMessage`, or raw field values; use a finite source/rule catalog or quota coordinator. Map unknown labels into a **bounded controlled bucket** or reject/quarantine rather than allocating arbitrary new keys.

### 17.3. Stress testing under rising error rates

A benchmark should hold record shapes and quotas fixed while varying:
- 0%, 0.1%, 1%, 10%, and 100% failure rates.
- Source/rule key cardinalities.
- Partition sizes and active partition counts.
- Raw payload sizes (p50/p95/max).
- Writer latency/availability and disk bandwidth.
- Duplicate and key-cardinality skew.
- GC tuning, heap limits, and container limits.

Measure: throughput, allocated bytes/record, live heap after GC, peak RSS, GC pause p95/p99, queue depth, spill bytes, sample drops, counter accuracy, and checkpoint lag.

**Never** extrapolate a tiny run into “handles 100 million records in 10 MB”. Set SLOs and resource budgets from representative benchmarks with clear confidence bounds.

## 18. Backpressure: sample writer queues also need bounds

### 18.1. An unbounded queue still causes OOM

Bounded bottom-K caps in-heap samples at 36, yet the pipeline can still crash if it emits samples into an unbounded writer queue:

~~~java
// Design flaw: unbounded backlog of pending diagnostic writes.
java.util.concurrent.BlockingQueue<String> queue =
    new java.util.concurrent.LinkedBlockingQueue<>();
// If the writer slows down, the queue grows unbounded even though the sampler caps at K.
~~~

Each window emits a fresh bottom-K batch; when the object store or DB stalls, output piles up. Cap **max queued entries, max queued bytes, retry buffers, and timeouts**.

Illustrative policy:
- Bounded queue of **64 diagnostic projections**, max 256 UTF-8 bytes each.
- Serialized queued payload ceiling **64 × 256 = 16,384 bytes**, **excluding heap/envelope overhead**.
- Source readers must enforce bounded in-flight batches, max active partitions, and pause/resume flow control.
- When the writer saturates, apply an audited policy: timeout-bounded blocking, quota-bounded durable spilling, or dropping **diagnostic samples only** if policy allows.
- Mandatory source failure counters and error ledgers must still succeed—never suppress failure metrics because the sample writer lags.

### 18.2. Three behaviors when the queue fills

| Behavior | When appropriate | Conditions |
| --- | --- | --- |
| **`BLOCK_WITH_TIMEOUT`** | Samples are vital for investigation and latency budget permits | Bounded wait; do not stall heartbeats/checkpoints |
| **`SPILL_TO_DURABLE_STORE`** | Must retain samples while RAM is tight | Disk quota, encryption, fsync, TTL, cleanup |
| **`DROP_DIAGNOSTIC_SAMPLE_ONLY`** | Samples are non-mandatory evidence | Increment sample-drop counter; never hide from dashboards |
| **`FAIL_OR_HOLD_ESSENTIAL_LEDGER`** | Mandatory audit/error ledger write fails | Never report data `PASS`; retry/idempotent checkpoint |

A 100% error storm must be tested alongside a writer outage. Letting the job keep running while dropping the error ledger or keeping yesterday's green dashboard is a **quality system defect**, not a valid optimization.

### 18.3. Estimating queue fill time

Suppose the writer drains 500 projections/s while upstream pushes 1,000 projections/s steadily into a 64-entry queue:

\[
\Delta r=1,000-500=500\mathrm{\ items/s},
\quad t_{\mathrm{fill}}\approx 64/500
=\mathbf{0.128\ s}.
\]

This fluid approximation ignores bursts, batching, retries, and network jitter. Takeaway: a 64-slot queue absorbs **tiny micro-bursts**, not sustained throughput bottlenecks. Propagate backpressure, scale writer capacity, or throttle diagnostic emissions per quota without dropping essential DQ failures.

### 18.4. Protecting writers from high-cardinality fan-out

Never open a separate queue or file per user or event ID; unbounded destinations explode open handles and buffers. Writers should target finite destinations/shards, batch by bytes/time, cap open handles, and enforce retention.

Monitor:
- `writer_queue_depth` and `writer_queue_bytes`.
- `writer_batch_latency_p95`, retries, and last successful write timestamp.
- `diagnostic_samples_persisted` vs `samples_selected_in_heap`.
- `sample_not_retained_by_rank` separately from `sample_writer_failed`.
- `error_ledger_write_failure` and critical gate alerts.
- `source_backpressure_duration`, throughput, and checkpoint lag.

## 19. Checkpoints, replay, and counter accuracy

### 19.1. Why samples in heap cannot drive recovery alone

Suppose a job counts 240 rule failures, holds 34 diagnostic samples, and crashes before committing counters:
- If source offsets committed first: the next run skips those records while metrics never wrote → **missed errors**.
- If counters committed before offsets: replay **double-counts**.
- If sampler resets and seed/canonical encoding shifted: newly chosen IDs diverge from prior runs.
- If uniqueness state is lost: replay may classify a different occurrence as the duplicate.
- If a writer persisted samples yet its ack got lost: non-idempotent retries write duplicate sample rows.

Coordinate consistency across **source positions, rule state, metric sink, evidence ledger, sampler state, sample store, and checkpoints**.

### 19.2. Minimal checkpoint metadata

| Field | Purpose |
| --- | --- |
| Source offsets / partition IDs | Re-read exact physical deliveries |
| Source event ID and revision | Deduplicate replays without double counting |
| Rule/schema/contract versions | Re-evaluate with identical semantics |
| Manifest/reference snapshot IDs | Finality and accuracy evidence |
| Window start/end, watermark/cutoff | Eviction and late corrections |
| Numerator/denominator state | Ensure metrics never confuse samples for counts |
| Exact key-state snapshot | Scope-accurate uniqueness |
| Sampler policy ID/seed/algorithm/K/strata | Reproduce selected identities |
| Sample store write status/idempotency | Prevent duplicate sample writes on retry |
| Checkpoint transaction ID/commit time | Distinguish as-was-known vs restated |
| Error ledger offset/commit | Keep audit evidence intact |

Call a pipeline “exactly once” only when source, sink, checkpoint, and transaction semantics end-to-end uphold it. `At-least-once` ingestion paired with idempotent sinks can still keep metrics exact when identities and ledgers align; never claim automatic exactly-once just because Kafka or a database is present.

### 19.3. Physical delivery vs logical business key

In the fixture:
- `delivery_id = orders:W1:E0100` is the physical delivery identity.
- `business_key = K50` collides with ordinal 50 within the same partition.
- Sampler identity encodes `(source, rule, window, ordinal)`—**never use a colliding business key as the sample ID**.

In production, sources retry identical deliveries, send correction revisions, or emit new physical events carrying an old business key. Handle each distinctly:
- Identical replay → idempotent skip by delivery/revision.
- Conflicting payload under same delivery identity → `HOLD_CONFLICT`, never last-write-wins.
- Duplicate business key on a distinct delivery → uniqueness violation per contract.
- Authoritative correction → immutable revision/restatement without erasing raw records.

### 19.4. Bounded scope of order independence

The Java demo reverses the **12 partitions**, not ordinals inside a partition. That verifies stable-hash bottom-K is order-independent **across partitions**.

Reversing ordinals inside one partition shifts which occurrence of a business key is checked first, changing which row triggers `DUPLICATE_KEY` and thus altering the **set of failure observations**. Out-of-order resilience requires pinning canonical first occurrence (source commit/timestamp/sequence) or waiting until window `FINAL` and emitting retractions. A sampler cannot rescue an underspecified uniqueness predicate.

## 20. Memory for reference lookups and cross-stream consistency

### 20.1. Accuracy: never stuff the whole ledger into Java heap

Amount accuracy checks often look up an authoritative source of truth:
- Use a bounded LRU cache capped by bytes and entries with TTL tied to reference version.
- Enforce concurrent lookup limits, timeouts, retry/backoff, and circuit breakers.
- Batch lookups by partition when cheaper than random single-row queries.
- Never equate cache misses or reference timeouts with business mismatches.
- When the reference snapshot is not yet `FINAL`, accuracy is `UNKNOWN`/`ERROR_EVALUATING`, never 100%.
- For massive reconciliations, push down to partitioned database joins or external sorts within explicit spill and resource budgets.

Track reference caches separately; tiny top-K samples **never** prevent a huge lookup cache or `HashMap` from OOMing.

### 20.2. Cross-stream consistency: pending state ≈ arrival rate × wait time

If a payment stream lags behind orders, pending join keys accumulate:

\[
N_{\mathrm{pending}}\approx
\mathrm{arrival\_rate}\times \mathrm{average\_waiting\_time},
\]

near steady state; treat this as a sizing guide rather than a burst guarantee.

Require:
1. Clear business join keys and event-time windows/allowed lateness.
2. Max outstanding keys/bytes, TTL, and checkpoints.
3. Watermarks closing state semantically cleanly.
4. Disk-backed state whenever memory estimates exceed budget.
5. Retractions/restatements for late arrivals rather than silently flagging unmatched items as inconsistent.
6. Error ledgers holding pointers rather than dumping raw cross-stream payloads into samples.
7. Explicit `UNKNOWN` status on reference unavailability/lag instead of false failure markings.

### 20.3. Full-history exact uniqueness never takes $O(1)$ RAM

An unbounded stream's `HashSet` of every historical key grows forever. Options:
- Persistent unique indexes with transactional guarantees.
- Disk-backed key/value state stores with window TTLs.
- External sort/dedup for large batches.
- Bloom prefilters (with false positives) **paired with exact confirmation**, never treating a Bloom hit as duplicate proof.
- HyperLogLog purely for distinct cardinality estimation, never per-record duplicate identification.
- Partitioning/sharding by business key when semantics permit—never random repartitioning that splits matching keys across workers.

State exact **closure milestones** and **watermark/retention grounds** whenever claiming bounded memory.

## 21. Input guards, skew, and hidden “unbounded memory”

### 21.1. Oversized records strike before reaching the sampler

A multi-dozen-MB JSON payload consumes megabytes during parsing **long before hitting the 256-byte sampler**. Enforce:
- Max transport frame bytes prior to deserialization.
- Max JSON depth, member/element counts, and string/field lengths.
- Compressed/decompressed byte limits and decompression-ratio caps.
- Streaming parsers rather than building giant raw DOM trees.
- CPU/time guards on regexes, mappings, and nested transforms.
- Pointer-based reject/quarantine with reason codes and ACLs—never dump raw records to logs.
- Distinguish `REJECTED_RESOURCE_LIMIT`/`ERROR_EVALUATING` from measured rule failures over valid raw rows.

Never silently truncate a raw record and declare `PASS` on the surviving fragment. If resource guards block inspection, report insufficient evidence or processing error per contract.

### 21.2. Hot keys and oversized partitions inflate exact state

The fixture holds ≤ 1,000 business keys per partition. If a real partition holds 10 million distinct keys, `HashSet` still OOMs even while the sampler stays capped at $K=3$ per stratum.

Mitigations:
1. Cap active open partitions/windows and concurrent readers.
2. Track exact-state entries and bytes per partition.
3. Spill to disk-backed key stores, unique indexes, or external sort.
4. Repartition by stable business key when semantics allow.
5. Maintain idempotent checkpoints paired with watermarks and TTLs.
6. Define fail/hold behavior on budget breach—never silently drop keys from the set.
7. Prevent hot-partition OOM via backpressure and shard handling.

### 21.3. Metric label cardinality

Never attach `event_id`, `customer_id`, `raw_error_text`, or `source_offset` as monitoring labels:

~~~text
# Do NOT do this:
dq_error_total{event_id="E000001",message="bad amount"}
dq_error_total{event_id="E000002",message="bad amount"}

# Use finite dimensions:
dq_error_total{dataset="orders",rule="INVALID_TYPE",source="orders"}
dq_error_total{dataset="orders",rule="LATE_EVENT",source="orders"}
~~~

Event IDs and payload pointers belong in access-controlled error ledgers or diagnostic stores. Give monitoring dimensions a strict cardinality budget; if window IDs appear in labels, bound time-series counts and lifecycles too.

### 21.4. A complete quota covers counts, bytes, time, and concurrency

| Limit | Example | Without it |
| --- | --- | --- |
| Physical frame bytes | Max record size | Parser OOM before validation |
| Decoding depth | Max JSON nesting | Stack/CPU exhaustion |
| Active partitions | Max 2 or 4 depending on RAM | Exact state multiplies by concurrency |
| Key cardinality | Max keys/window or disk store | Unbounded `HashSet` growth |
| Allowed strata | `source × rule` whitelist | Dynamic map cardinality explosion |
| Sample count | Per-stratum $K$ and global cap | Error storms hoard samples |
| Sample UTF-8 bytes | ≤ 256 in fixture | One huge string breaks count caps |
| Queue entries/bytes | 64 pending, 256 bytes each | Writer outage causes OOM |
| Queue timeouts/retries | Bounded backoff | Thread/network starvation |
| Spill space | Disk quota + cleanup | Full disk breaks co-located jobs |
| Retention | TTL + purge audit | Object store grows unbounded |
| Reference cache | Entries + bytes + TTL | Lookup caches exhaust heap |
| Metric labels | Finite vocabulary | Millions of time series |

No single “max memory” knob covers every path. Assign explicit owners to state, queues, reference caches, checkpoints, and diagnostic storage.

### 21.5. Sample access controls and retention

Even a small sample can leak PII via sensitive emails, tokens, or amounts:
- Whitelist projections and redact before queueing/storing.
- Never log raw payloads when projection construction fails.
- Fixture synthetic IDs **do not** substitute for real data tokenization.
- Use key-managed HMACs for pseudonymous IDs; demo MD5 is strictly for ranking.
- Encrypt in transit and at rest, enforce RBAC, and audit reads.
- Define sample TTLs and deletion rules, including backups if mandated.
- Use samples purely for diagnosis—never mutate balances/statuses from diagnostic samples.
- Check multi-byte UTF-8 lengths explicitly; `String.length()` does not equal serialized bytes.

## 22. Capacity planning and stress testing

### 22.1. Example 512 MiB container budget

| Component | Illustrative budget |
| --- | ---: |
| JVM `-Xmx` | 256 MiB |
| Direct buffers | 64 MiB |
| Native / metaspace / thread stacks | 80 MiB |
| Mmap / file buffers / working set | 32 MiB |
| Safety headroom | **80 MiB** |
| **Total** | **512 MiB** |

This is **purely an experimental budget template**, not a guarantee that peak RSS stays inside limits. Thread counts, GC choice, kernel accounting, JVM version, and native allocations shift actual usage—measure container RSS/working set, not Java heap alone.

### 22.2. How sample footprint scales with quotas

With 12 strata and a 256-byte sample cap:
- $K=3$: $12\times 3\times 256 = \mathbf{9,216\ bytes}$.
- $K=100$: $12\times 100\times 256 = \mathbf{307,200\ bytes}$.
- If strata bloat to 100,000 at $K=3$: $100,000\times 3\times 256 = \mathbf{76,800,000\ bytes}$.

Those numbers measure **serialized projections alone**, excluding Java objects, heap wrappers, string overhead, exact-key states, SQL sorts, or writer queues. Capping **stratum count** matters just as much as capping $K$.

### 22.3. Benchmarks must test error storms

Independent variables:
- $N$: 12k → 120k → 12M records.
- Error rates: 0%, 0.1%, 1%, 10%, 100%.
- Payload sizes: p50/p95/p99/max and multi-byte UTF-8.
- Hot sources/rules and business-key skew.
- 1, 2, 4, and 8 active partitions.
- Writer states: healthy, slow, HTTP 429, timeouts, offline, near-full disk.
- Source replays, corrections, and late arrivals.
- Reference cache hits, misses, and outages.
- Heap, container, GC settings, and thread counts.

Measurements:
- Checked physical rows and rule failure counts vs oracle.
- Allocated bytes/record, post-GC live heap, peak RSS, GC pauses.
- Throughput, p95/p99 latency, and checkpoint age.
- Live strata/sample counts/bytes and key-state size.
- Selected vs persisted samples, drop reasons, and queue depth.
- SQL spill/temp bytes, reference cache memory, and disk pressure.
- Evidence status (`FINAL`/`UNKNOWN`) and source backlog.
- Verification of redaction, access controls, and sample TTLs.

**Never** pass a benchmark on throughput alone if records or failures were silently dropped. An accurate claim reads: *sampler holds $O(S\times K)$ live slots with bounded $S$; exact uniqueness holds $O(\text{distinct keys/window})$; SQL sorting can spill—hence the full pipeline does not run in strict $O(1)$ memory*.

## 23. Anti-patterns to avoid

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Holding every error in `ArrayList` | $O(\text{errors})$ heap, GC/OOM | Bounded diagnostic samples + durable ledger |
| Keeping raw JSON in diagnostic samples | PII leakage, huge bytes | Redacted whitelisted projection |
| $K=3$ per source with unbounded source IDs | Unbounded map strata | Whitelists / bounded buckets |
| $K=3$ per rule with free-form rule strings | Cardinality explosion | Versioned rule catalog |
| No per-sample byte cap | Count cap fails on giant strings | UTF-8 byte cap |
| Using `String.length()` for byte size | Multi-byte UTF-8 overflow | `getBytes(UTF_8).length` |
| Calling First-K “random/unbiased” | Positional input-order bias | Design-valid reservoir / bottom-K |
| Using public MD5 to protect PII | Insecure exposure | Keyed HMAC + access controls |
| Unversioned rank seed/hash | Replays fail reproducibility | Versioned sampler policy |
| No tie-breaker on hash collisions | Nondeterminism | Rank + canonical identity tie-break |
| Global top-3 across entire stream | Small sources starved of samples | Stratified quotas |
| $K$ per window without capping windows | Unbounded sample growth | Cap active windows and retention |
| Ignoring duplicate sample identities | Replays burn multiple slots | Stable identity + idempotency |
| Counting failures only from retained samples | Artificially deflated DQ error rates | Count all rule violations independently |
| Unbounded queue for slow sample writer | OOM at sink stage | Bounded queue + backpressure |
| Audit ledger fails yet pipeline returns PASS | Lost audit evidence | `HOLD`/`FAIL` + retries |
| Committing offsets before counters, then crash | Missed failures | Coordinated checkpoints/sinks |
| Committing counters before offsets, non-idempotent replay | Double-counted defects | Idempotent keys |
| Clearing uniqueness set before watermark | Misses late duplicates | Finality and retractions |
| In-memory `HashSet` for all-time exact uniqueness | $O(\text{all distinct keys})$ | Persistent state store / TTL |
| Treating Bloom hits as duplicate proof | False positives | Exact store lookup |
| Using HLL to quarantine specific records | Lacks record identity | Exact lookup |
| Loading entire reference table into Java heap | OOM on large dimensions | Bounded cache / DB join |
| Treating reference timeouts as accuracy mismatches | False defect attribution | `UNKNOWN`/`ERROR` |
| Assuming PostgreSQL `ROW_NUMBER` runs in $O(K)$ RAM | Unexpected sort/spill | Plan inspection + resource caps |
| Cranking up server-wide `work_mem` | Concurrent queries cause OOM | Per-query tuning and isolation |
| Parsing giant records before frame guard | OOM prior to sampling | Transport/frame size limits |
| Putting raw exception text into metric labels | Time-series explosion | Low-cardinality fixed label set |
| Skipping 100% error-rate stress tests | Memory storms undetected until prod | Stress test failure paths |
| Monitoring heap while ignoring direct/RSS | Off-heap container OOMKills | Container working-set SLIs |
| Opening concurrent partitions without summing state | State scales with parallelism | Strict partition concurrency cap |
| Treating sample persistence as fixing source errors | Masked evidence gaps | Separate raw ledger and remediation |
| Returning `PASS` when evaluator overloads | False data confidence | `ERROR_EVALUATING`/`HOLD` |
| No owner on OOM alerts | Repeat outages | Runbook and capacity ownership |

Bottom line: cutting memory **must never lose exact counts, evidence provenance, or accountability for bad data**.

## 24. Worked Exercises

### Exercise A — How many physical records?

Three sources, four windows each, 1,000 deliveries per window.

**Solution:** $3\times 4\times 1,000=\mathbf{12,000}$ physical deliveries. Never materialize all 12,000 as one `List` in Java.

### Exercise B — Total failures across the four rules

Rule totals: `INVALID_TYPE = 59`, `MISSING_FIELD = 18`, `DUPLICATE_KEY = 17`, `LATE_EVENT = 146`.

**Solution:** $59+18+17+146=\mathbf{240}$ rule-failure observations. Never call that distinct affected records in general production data because one record can breach multiple rules.

### Exercise C — Invalid rate for `orders` W2

`orders` W2 has 20 invalid out of 1,000.

**Solution:** Invalid rate = **2%**, validity rate = 98% under the physical-row type check in the fixture. Do not equate this with monetary accuracy.

### Exercise D — Total late events for `orders`

The four `orders` windows have late counts `10, 12, 30, 15`.

**Solution:** $10+12+30+15=\mathbf{67}$ late events across 4,000 physical deliveries; late rate = **1.675%**. Deadlines and clocks in the fixture are synthetic.

### Exercise E — Missing-attribute total for `customers`

`customers` has missing counts `3, 2, 5, 4` across `W0–W3`.

**Solution:** Total **14 / 4,000** physical deliveries lack the attribute; attribute completeness = **99.65%**. Never call this expected-key coverage without an independent manifest.

### Exercise F — Total exact duplicates in `inventory`

`inventory` `W0–W3` has duplicate counts `1, 1, 3, 1`.

**Solution:** **6** duplicate business-key occurrences. Business keys differ from physical delivery IDs; duplicate occurrences are still physical deliveries that must be counted.

### Exercise G — Theoretical sample slot ceiling

3 sources, 4 rules, $K=3$ per stratum.

**Solution:** $3\times 4\times 3=\mathbf{36}$ max live samples, **provided the source/rule universe is strictly bounded**.

### Exercise H — Actual retained sample count

11 strata have at least 3 failures while `inventory × MISSING_FIELD` has only 1 failure.

**Solution:** $11\times 3+1=\mathbf{34}$ samples, not 36. The sampler never fabricates two extra samples to pad quotas.

### Exercise I — Serialized byte budget

Max 256 UTF-8 bytes per sample projection; 34 actual vs 36 max slots.

**Solution:** Actual retained projection bytes ≤ $34\times 256=\mathbf{8,704}$. Theoretical all-slot cap = $36\times 256=\mathbf{9,216}$ bytes, **not total Java heap**.

### Exercise J — Failures excluded from diagnostic samples

240 rule-failure observations vs 34 retained samples.

**Solution:** **206** observations are omitted from diagnostic samples. This **does not** mean 206 checks were skipped or dropped from the error ledger.

### Exercise K — Is First-K representative?

A failure surge hits W2 while code retains the first three errors from W0.

**Solution:** **Not** temporally representative; First-K biases toward early arrival order. Use reservoir/hash bottom-K sampling per assumptions or reserve budget-bounded slots for recent/rare cohorts.

### Exercise L — Reservoir Algorithm R

A stratum receives $n=100$ failures with $K=3$. Assuming uniform RNG and fixed stream, what is each failure's retention probability?

**Solution:** $K/n = \mathbf{3\%}$ per failure under Algorithm R guarantees. That alone does not imply causal or temporal representativeness across unmodeled factors.

### Exercise M — Does Bottom-K keep identical samples if partitions reorder?

Hash ranks hash stable identities; inputs arrive in another partition order while flags and within-partition canonical ordinals stay identical.

**Solution:** **Yes**, given identical hash, seed, tie-breaking, and candidate set. The Java demo verifies equality across normal, reversed-partition, and merged local top-K runs.

### Exercise N — Is reordering ordinals inside a partition always invariant?

The exact uniqueness code flags the second occurrence by ordinal order.

**Solution:** **No guarantee.** Changing arrival order without a canonical precedence key can mark ordinal 50 as the duplicate instead of 100. Pin source commit/sequence order or re-evaluate once `FINAL`.

### Exercise O — Why must sample ID differ from business key?

Event ordinal 100 carries `business_key = K50`, colliding with ordinal 50 yet holding a distinct delivery ID.

**Solution:** Duplicate business keys are rule findings; sampler identities must distinguish **both physical deliveries**. Using business key as sample ID could overwrite/collapse separate failure instances.

### Exercise P — Peak exact-key state in the fixture

Each partition holds 1,000 ordinals, some non-duplicate.

**Solution:** Peak `HashSet` size is **1,000 keys** when $D=0$, not 12,000, because the loop checks one partition and frees the set. Opening four partitions concurrently multiplies the bound by 4.

### Exercise Q — Can a Bloom filter directly quarantine exact duplicates?

A Bloom filter reports “possibly present” for a key.

**Solution:** **Not on its own**, due to false positives. Always verify against an exact index/state store before blocking or quarantining records, especially on critical/CDE gates.

### Exercise R — HyperLogLog and exact identity

HLL estimates distinct count; can it pinpoint whether event E001 was duplicated?

**Solution:** **No.** HLL estimates approximate cardinality, not a membership dictionary of identities.

### Exercise S — Unknown sources inflating strata

Inputs inject 500,000 new source IDs while the sampler limits 3 samples per source.

**Solution:** Without whitelists/global caps, sample state still balloons to **$O(500,000\times K)$**. Unknown strata must be rejected, bucketed under strict caps, or routed to governance.

### Exercise T — Is demo MD5 safe for PII tokens?

The SQL/Java demo computes `md5('dq-mem-seed-v1|...')`.

**Solution:** **No.** MD5 serves strictly as a non-cryptographic ranking demo. Production with sensitive data requires properly keyed HMACs and never exposes raw PII/IDs in projections.

### Exercise U — `String.length()` vs UTF-8 bytes

Does a 120-character Vietnamese message always fit in 120 UTF-8 bytes?

**Solution:** **No**; accented characters occupy multiple UTF-8 bytes. Enforce `getBytes(StandardCharsets.UTF_8).length` alongside projection whitelists.

### Exercise V — Can a bounded queue fix a sustained throughput deficit?

Writer handles 500 samples/s, producer pushes 1,000 samples/s, queue holds 64 items.

**Solution:** The queue fills in roughly $64/(1,000-500)=\mathbf{0.128}$ seconds under the fluid model. Apply backpressure, scale writers, or trim diagnostics; tiny queues absorb bursts only.

### Exercise W — Sample writer fails

The sampler retained 34 samples, yet the writer queue timed out. Can the error ledger be treated as complete?

**Solution:** **Never assume so.** Diagnostic sample persistence and essential error ledgers are separate paths. Mandatory ledger failures must trigger `HOLD`/`FAIL`/`RETRY` per contract while tracking sample writer failures separately.

### Exercise X — At-least-once replay

A crash before checkpoint causes an event to run twice. Counters increment twice while the sampler keeps one ID. Is the DQ metric now right?

**Solution:** **No**; sampler dedup does not fix metric numerators. Enforce delivery/revision identity, coordinated checkpoints, and idempotent metric/evidence sinks.

### Exercise Y — Does PostgreSQL `ROW_NUMBER` run in $O(K)$ memory?

The final ranked-errors query outputs only 34 samples.

**Solution:** **No guarantee.** SQL processes all 240 error rows (or far more at scale) and can sort/hash/spill intermediate buffers; inspect `EXPLAIN` plans, temp bytes, and parallel workers.

### Exercise Z — Is raising `work_mem` server-wide always safe?

A top-K query spills to disk, so a team sets `work_mem` very high globally.

**Solution:** **No.** `work_mem` multiplies across active operators, workers, and concurrent sessions, risking OOM. Prefer query/index/partition tuning, isolation, and load testing.

### Exercise AA — Reference cache miss on accuracy

A reference lookup times out, returning no price in cache. Should we log an accuracy mismatch?

**Solution:** **Never automatically.** Reference outages yield `UNKNOWN`/`ERROR_EVALUATING` per contract; only finalized references returning confirmed `NOT_FOUND` or differing values signal coverage/mismatch defects.

### Exercise AB — Per-window sample quotas

Switching from `source × rule` to `source × rule × window` (3 × 4 × 4) with $K=3$ and max 256 bytes requires what ceiling?

**Solution:** **48 strata**, **144 max samples**, and $144\times 256=\mathbf{36,864}$ bytes of serialized projections prior to heap overhead—a deliberate trade-off for per-window visibility.

### Exercise AC — 100% error storm

On a bad day, all 12,000 events fail a rule while the sampler stays capped at 3 per `source × rule`. What still grows?

**Solution:** **Rule failure counters, hashing CPU/allocation churn, error ledger write volume, and possibly exact-key state**, while live diagnostic sample slots stay capped. Stress test 100% failures and writer outages together.

### Exercise AD — Worker OOM prior to `FINAL`

A worker hits OOM before committing window metrics, leaving no row on the dashboard. Does that mean 0 errors?

**Solution:** **No.** Mark the window `PENDING`/`ERROR_EVALUATING` or alert on missing evidence; recover from checkpoints, reconcile source manifests/offsets, and re-evaluate. Never turn monitor crashes into data `PASS`.

## 25. Golden tests `G01–G50` and acceptance criteria

### 25.1. Test matrix

| ID | Check | Expected outcome |
| --- | --- | --- |
| `G01` | Source count | **3: `orders`, `customers`, `inventory`** |
| `G02` | Windows per source | **4: `W0–W3`** |
| `G03` | `source × window` partitions | **12** |
| `G04` | Physical records per partition | **1,000** |
| `G05` | Total physical deliveries | **12,000** |
| `G06` | Active DQ rules practiced | **4** |
| `G07` | Total `INVALID_TYPE` observations | **59** |
| `G08` | Total `MISSING_FIELD` observations | **18** |
| `G09` | Total `DUPLICATE_KEY` observations | **17** |
| `G10` | Total `LATE_EVENT` observations | **146** |
| `G11` | Total rule-failure observations | **240** |
| `G12` | `orders` `INVALID_TYPE` total | **30** |
| `G13` | `orders` `MISSING_FIELD` total | **3** |
| `G14` | `orders` `DUPLICATE_KEY` total | **7** |
| `G15` | `orders` `LATE_EVENT` total | **67** |
| `G16` | `customers` `INVALID_TYPE` total | **6** |
| `G17` | `customers` `MISSING_FIELD` total | **14** |
| `G18` | `customers` `DUPLICATE_KEY` total | **4** |
| `G19` | `customers` `LATE_EVENT` total | **23** |
| `G20` | `inventory` `INVALID_TYPE` total | **23** |
| `G21` | `inventory` `MISSING_FIELD` total | **1** |
| `G22` | `inventory` `DUPLICATE_KEY` total | **6** |
| `G23` | `inventory` `LATE_EVENT` total | **56** |
| `G24` | `orders` W2 `INVALID_TYPE` | **20 / 1,000 = 2%** |
| `G25` | `customers` missing-attribute rate | **14 / 4,000 = 0.35%** |
| `G26` | `inventory` W2 `DUPLICATE_KEY` | **3** |
| `G27` | Permitted sample strata | **3 × 4 = 12** |
| `G28` | $K$ per stratum | **3** |
| `G29` | Live sample ceiling | **36** |
| `G30` | Actual diagnostic samples | **34** |
| `G31` | Samples in `inventory × MISSING_FIELD` | **1** |
| `G32` | Retained samples in all other strata | **3 per stratum** |
| `G33` | Excluded from diagnostic samples | **240 − 34 = 206** |
| `G34` | Max bytes per projection | **256 UTF-8 bytes** |
| `G35` | Serialized bytes if all 36 slots filled | **9,216** |
| `G36` | Serialized byte cap for 34 actual samples | **8,704** |
| `G37` | Max active exact business keys in fixture | **1,000** |
| `G38` | Never materialize 12,000 event objects | Generate/check one ordinal at a time |
| `G39` | Duplicate physical identity differs from business key | **True; ordinal 100 has key `K50`** when $D>0$ |
| `G40` | Reverse order of 12 partitions | **Metrics and samples unchanged** |
| `G41` | Merge per-partition local bottom-K | **Identical selected identities** |
| `G42` | Unknown `source/rule` stratum | **Rejected; bucket count stays unchanged** |
| `G43` | Replayed selected sample identity | **Never occupies two slots** |
| `G44` | Canonical MD5 ranking matches SQL and Java | Same seed/input string; **never for security** |
| `G45` | SQL `ROW_NUMBER`/top-K | Can sort/spill; **never claim $O(K)$ RAM** |
| `G46` | Reference accuracy without fixture | **`NOT_ASSESSED`**, never 100% |
| `G47` | Cross-source consistency without fixture | **`NOT_ASSESSED`**, never 100% |
| `G48` | Writer queue overflow | Backpressure/reason logged; DQ counters unaffected |
| `G49` | Worker OOM prior to `FINAL` | **`UNKNOWN`/`ERROR`**, never 0 errors |
| `G50` | Full SQL–Java fixture conservation readback | **Identical 12 configs and 240 failures** |

**Note:** Semantic items such as `G45–G49` represent **test requirements and negative cases**, not proof that production systems were executed here. The small fixture illustrates mechanisms rather than serving as a production throughput benchmark.

### 25.2. SQL verifying each partition against expected counts

After creating `dq_mem_fixture` and `dq_mem_metrics` in Section 11:

~~~sql
WITH differences AS (
  SELECT
      f.source_id,f.window_id,
      f.observed_events,m.observed,
      f.invalid_n,m.invalid_count,
      f.missing_n,m.missing_count,
      f.duplicate_n,m.duplicate_count,
      f.late_n,m.late_count
  FROM dq_mem_fixture AS f
  LEFT JOIN dq_mem_metrics AS m
    ON m.source_id=f.source_id
   AND m.window_id=f.window_id
  WHERE m.source_id IS NULL
     OR f.observed_events IS DISTINCT FROM m.observed
     OR f.invalid_n IS DISTINCT FROM m.invalid_count
     OR f.missing_n IS DISTINCT FROM m.missing_count
     OR f.duplicate_n IS DISTINCT FROM m.duplicate_count
     OR f.late_n IS DISTINCT FROM m.late_count
)
SELECT * FROM differences ORDER BY source_id,window_id;
~~~

Expected: **0 rows**. Per-group comparison catches errors shifted from W1 to W2 that global totals would mask.

### 25.3. SQL assertions for global counts, sample cap, and rare stratum

~~~sql
WITH e AS (
  SELECT
      COUNT(*) AS total_physical
  FROM dq_mem_synthetic_events
), bad AS (
  SELECT
      COUNT(*) AS total_rule_failures
  FROM dq_mem_error_events
), smp AS (
  SELECT
      COUNT(*) AS kept,
      COALESCE(MAX(projection_utf8_bytes),0)
        AS max_sample_bytes
  FROM dq_mem_samples
), rare AS (
  SELECT
      COUNT(*) AS inventory_missing_samples
  FROM dq_mem_samples
  WHERE source_id='inventory'
    AND rule_id='MISSING_FIELD'
)
SELECT
    e.total_physical,
    bad.total_rule_failures,
    smp.kept,
    rare.inventory_missing_samples,
    (
      e.total_physical=12000
      AND bad.total_rule_failures=240
      AND smp.kept=34
      AND smp.kept<=36
      AND rare.inventory_missing_samples=1
      AND smp.max_sample_bytes<=256
    ) AS golden_pass
FROM e CROSS JOIN bad CROSS JOIN smp CROSS JOIN rare;
~~~

Expected: `golden_pass = TRUE`. Still check `COUNT(*) <= 3` per stratum; a sum of 34 does not prove every stratum honored its quota.

### 25.4. SQL checking sample selection repeatability

Because ranks use deterministic expressions, identical views, data, and ranking algorithms select identical error identities. Verify zero duplicate sample identities:

~~~sql
SELECT
    source_id,rule_id,window_id,ordinal,
    COUNT(*) AS duplicate_selected_rows
FROM dq_mem_samples
GROUP BY source_id,rule_id,window_id,ordinal
HAVING COUNT(*)>1;
~~~

Expected: **0 rows**. With real replays/versions, check `(physical_delivery_id, revision, rule_id)` rather than synthetic `ordinal`.

### 25.5. Additional negative tests in deployment environments

| Case | Expected behavior |
| --- | --- |
| Error rate spikes to 100% | Counters remain exact; samples stay capped at $K$ |
| Unregistered source ID | Rejected/quarantined; never allocates unbounded Map buckets |
| `K = 0` or huge `K` in config | Reject invalid config or clamp to approved quota |
| Sample projection > 256 UTF-8 bytes | Never persist raw; record `OVERSIZE` reason |
| Projection contains PII | Redact/enforce ACL prior to persistence |
| MD5/HMAC seed drifts across chunks | Refuse silent merge across policy versions; reconcile |
| Identical hash ranks | Canonical identity tie-breaker applied |
| Duplicate sample candidate on replay | Never consumes two slots |
| Writer queue fills | Backpressure or evidenced sample-only drops |
| Essential error ledger unavailable | Fail/`HOLD`; never silently report `PASS` |
| Source offset replay | Counters stay idempotent / reconcile cleanly |
| Exact-key state restored incompletely | `NOT_FINAL`/`ERROR`; never assume unique |
| Watermark not yet `FINAL` | Never publish final quality `PASS` |
| Key set exceeds memory budget | Spill or `HOLD` per contract |
| Reference lookup times out | Accuracy `UNKNOWN`, never automatic mismatch |
| Bloom filter positive | Confirm against exact store before quarantine |
| DB sort spills | Trigger resource alert; inspect `EXPLAIN` and tune |
| Container RSS exceeds headroom | Capacity alert; throttle concurrency |
| Metrics attach `event_id` label | Blocked by cardinality policy |
| Privacy TTL expires | Purge durable store per rule and audit |
| Same physical ID with new revision | Versioned correction rather than blind drop |
| Low-volume source has one failure | Sample retained without starvation from large sources |

## 26. Implementation Checklist

- [ ] Define `source/window/rule` grain, numerators/denominators, and all six `DATA_QUALITY` dimensions.
- [ ] Separate raw error ledger, diagnostic samples, metrics, and publication gating.
- [ ] Never construct unbounded `List<Event>` or `List<Error>` in production paths.
- [ ] Read sources via cursors/streams/chunks with parser input byte caps.
- [ ] Define max active partitions/windows and per-worker concurrency.
- [ ] Align exact uniqueness scope/horizon with persistent state stores and eviction rules.
- [ ] Evict state only when watermarks/finality allow, supporting late corrections.
- [ ] Never treat Bloom/HLL approximations as exact duplicate proofs.
- [ ] Enforce entry, byte, TTL, and concurrency budgets on reference caches.
- [ ] Never turn `UNKNOWN`/`ERROR` evidence into metric `PASS`.
- [ ] Enforce per-stratum $K$ alongside hard caps on total strata and global live samples.
- [ ] When quotas apply per window, include TTL and active window counts in global bounds.
- [ ] Make sample ranks deterministic/canonical with pinned policy/seed versions.
- [ ] Enforce tie-breakers, replay deduplication, and stable physical delivery identities.
- [ ] Never reuse demo MD5 for security tokens or PII pseudonymization.
- [ ] Restrict samples strictly to redacted whitelisted projections.
- [ ] Measure projection caps in UTF-8 bytes rather than character counts.
- [ ] Ensure retained sample objects hold no unintentional reference to large raw buffers/trees.
- [ ] Verify `PriorityQueue` comparators retain the **$K$ smallest hashes**.
- [ ] Never allow full sample quotas to decrement `dq_failures_total`.
- [ ] Track selected-in-heap and persisted-to-store counters separately.
- [ ] Cap writer queues by entries, bytes, and wait times with explicit retry/backpressure policies.
- [ ] Ensure failures writing essential evidence ledgers cause `HOLD`/`FAIL`, never false `PASS`.
- [ ] Coordinate checkpoints across source offsets, counters, exact state, and sinks.
- [ ] Keep replays idempotent so failures are never double-counted.
- [ ] Enforce frame, decompression, and JSON-depth guards prior to large allocations.
- [ ] Strip raw event IDs and PII from high-cardinality monitoring labels and logs.
- [ ] Monitor SQL sorts, hashes, spills, and temp disk space.
- [ ] Load-test `work_mem` and parallelism under concurrency rather than tweaking globally blindly.
- [ ] Leave headroom across JVM heap, direct, native, and RSS inside container limits.
- [ ] Stress test 100% failure rates alongside writer outages.
- [ ] Verify throughput/latency targets alongside correctness and coverage gates.
- [ ] Assign owners and runbooks for OOMs, checkpoint lag, and failed sample writes.
- [ ] Verify SQL fixture contains **12 `source × window` rows** and 12,000 physical events.
- [ ] Verify SQL/Java rule totals match **59 / 18 / 17 / 146** (total **240**).
- [ ] Verify actual retained samples **34 / 36 max**, leaving 206 unretained observations.
- [ ] Verify max exact-key set in the fixture is 1,000.
- [ ] Validate all 30 worked exercises `A–AD` and 50 golden cases `G01–G50`.
- [ ] Explicitly state demo boundaries and unexecuted compiler/SQL disclaimers.

## 27. Summary

1. **Counting errors and storing error samples are separate tasks.** In this `DATA_QUALITY` fixture, 12,000 records emit **240 rule-failure observations**, while the diagnostic sampler retains **34 samples**—never let 240 collapse to 34 in quality metrics.
2. **Sample memory stays bounded only when $K$, stratum count, bytes per sample, and state lifetime are all bounded.** `K=3 × 12 strata` caps live slots at 36; capping serialized projections at 9,216 bytes **never implies** total Java heap stays at 9,216 bytes.
3. **Stable hash-based bottom-K is reproducible and mergeable** when identities, ranks, and tie-breakers align; never confuse First-K with random sampling, and never substitute public MD5 for secure HMACs.
4. **Exact uniqueness demands exact state.** The fixture keeps at most 1,000 distinct business keys per partition and discards them; full-history checks require persistent external state or defined windows.
5. **SQL can still sort and spill** even when outputting only 34 samples; inspect query plans and temp/disk bytes rather than claiming $O(K)$ memory for SQL views.
6. **Parsers, reference caches, writer queues, checkpoints, and native memory can all cause OOMs** even with bounded samplers—budget holistically and stress test under error storms.
7. **Backpressure must never silently drop essential failures or evidence.** Under slow sample writers, shed only diagnostic samples per policy with explicit drop metrics while DQ verdicts still `FAIL`/`UNKNOWN` truthfully.
8. **Privacy and operational accountability belong inside memory design.** Keep samples minimal and redacted with TTLs and access audits; never let worker OOMs make dashboards read zero errors.
9. Strong performance and scale mean **preserving correctness, transparent evidence, and controlled resource bounds** across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**—not merely minimizing bytes on one lucky test run.
