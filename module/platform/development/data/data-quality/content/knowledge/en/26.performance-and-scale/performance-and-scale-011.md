# Benchmarking Performance with Data Representative of Real Volume

> **Chapter:** Performance and Scale  
> **Module:** `DATA_QUALITY`  
> **Goal:** Design data-quality benchmarks grounded in realistic volume, distributions, and operational behavior; capture evidence-backed workload profiles without exposing sensitive data; generate training datasets with missing sources, NULL/blank fields, bad codes, replays, skew, and late arrivals; measure PostgreSQL and Java 17 against identical logic, denominators, and snapshots; interpret throughput, latency, tail latency, memory, I/O, CPU, cost, and scaling; and avoid optimizations that appear faster yet erode completeness, validity, accuracy, consistency, uniqueness, or timeliness of `DATA_QUALITY` outputs.

## 1. The real problem: fast benchmarks on easy data prove nothing

A DQ operations team needs to validate tens of millions of transaction events daily. On a laptop, they benchmark 10,000 uniform random rows with zero NULLs, zero duplicates, zero late arrivals, zero reference gaps, and a single formatting rule. The query flies. In production, the same service faces:

- One large tenant generates nearly 90% of traffic, skewing `GROUP BY` or state stores onto a single key.
- One popular customer ID appears in most transactions, creating a **hot key** across joins, dedup, or reference lookups.
- Events arrive in batch bursts or flash sales rather than smoothly per second; P99 latency spikes even while average throughput stays flat.
- Entire **source partitions fail to arrive**: `COUNT(FAIL)` across arrived rows returns 0 without proving completeness.
- Brokers redeliver identical events; non-idempotent consumers double-apply business effects.
- A slice of `customer_id` rows holds SQL `NULL` or empty strings, invalid status domains, and invalid business amounts; exception and quarantine branches burn CPU and I/O.
- Reference snapshots/CDC lag behind, causing DQ to emit **`INSUFFICIENT_DATA`** instead of `PASS`/`FAIL`; rule timeouts drop check results.
- Frequent source corrections and backfills alter current versions, forcing re-evaluation and consumer reconciliation.
- Wide tables, bloated JSON, compression ratios, and index/cache behavior diverge sharply from tiny test datasets.

Thus even a 10-million-row benchmark with uniform keys, zero defects, and happy-path rules **can remain unrepresentative**. “Representative” means capturing **what actually drives cost and correctness**, not merely row count.

### 1.1. Two questions to answer together

1. **Performance:** How many expected records and bytes does the DQ pipeline process, in what duration, at what CPU/RAM/I/O/temp spill, P95/P99, and monetary cost under target load?
2. **Correctness / coverage:** Over that exact workload, did it capture full source scope, catch mandatory defects, distinguish `P/F/U/N/A/MISSING_RESULT`, prevent duplicate processing, track exact source revisions, and prove consumers applied the right generation?

A pipeline processing 20 million rows/hour while dropping 10% of rule instances via timeouts is not a `DATA_QUALITY` win. A query finishing quickly because it misfiltered tenant/window scopes or marked missing sources `NOT_APPLICABLE` proves zero genuine speed.

### 1.2. Four benchmark types

| Type | Goal | What not to over-infer |
| --- | --- | --- |
| **Microbenchmark** | Measure pure predicate/parse/hash/JVM loop cost under fixed settings. | Does not represent end-to-end pipelines or DB contention. |
| **Query benchmark** | Inspect query plans, rows read, CPU/I/O, sort/hash/spill, and grouping on a snapshot. | Does not prove source completeness, consumer recovery, or real-time SLAs. |
| **Pipeline benchmark** | Measure ingest → canonicalize → evaluate → aggregate → persist/consume. | Without source truth/references, throughput says nothing about DQ correctness. |
| **Capacity / resilience test** | Identify saturation, retry/late/backfill handling, backpressure, P99, and recovery under load. | Cannot replace security/privacy reviews or business-rule validation. |

A practical workflow starts with query benchmarks, scales up to pipeline/capacity tests, and **re-verifies all metric outputs**. Never treat a single lucky run's wall time as a final verdict.

### 1.3. Reconciled measurement diagram

```mermaid
flowchart TD
    A["Verified source manifests + workload profile"] --> B["Anonymized/replayable input generator"]
    B --> C["Ingest/parse/canonicalize"]
    C --> D["DQ rules + reference readiness"]
    D --> E["Multi-metric aggregation"]
    E --> F["Versioned metric snapshots"]
    F --> G["Required consumer applied proof"]
    A --> H["Independent correctness oracle"]
    H --> I{"Compare counts, keys, outcomes, versions"}
    F --> I
    I -->|PASS| J["Evaluate latency, throughput, cost"]
    I -->|FAIL or unknown| K["Investigate: benchmark not accepted"]
    J --> L["Capacity decision with headroom"]
```

**Principle:** Never mark a run's speed a success while source, evaluator, or consumer correctness evidence is missing.

## 2. “Realistic volume” must be described as a vector, not one number

### 2.1. Workload fingerprint

A workload description should capture:

```yaml
workload_profile_id: "dq-pos-profile-v1"
business_grain: "tenant,source,batch,event_id"
observation_window: "historical representative periods"
expected_source_volume:
  daily_p50: "measured separately"
  daily_p95: "measured separately"
  peak_business_window: "measured separately"
logical_vs_transport_deliveries: "separate"
input_width:
  row_bytes_p50: "measured"
  row_bytes_p95: "measured"
  json_payload_size_distribution: "measured"
distribution:
  tenant_share_top1: "measured"
  key_hotspot_share_top1: "measured"
  partition_skew: "measured"
  null_blank_invalid_rate: "measured by rule"
  duplicate_delivery_rate: "measured by stable key"
  correction_and_replay_rate: "measured by revision"
event_time:
  event_to_first_arrival_lag_p50_p95_p99: "measured"
  arrival_burst_p95_p99_per_minute: "measured"
dependencies:
  reference_snapshot_readiness: "measured"
  consumer_lag: "measured"
conditions:
  cache_and_concurrency: "recorded"
  source_schema_rule_versions: "pinned"
privacy: "aggregates and synthetic payloads only"
```

Fields marked `measured` require verified telemetry—**this lesson possesses no live production numbers**. A profile missing observations gets marked `PROFILE_INCOMPLETE`; never invent “peak production 100,000 rows/s” just to bootstrap a benchmark.

### 2.2. Dimensions that drive nonlinear cost growth

| Dimension | Why it matters | Representative measurement |
| --- | --- | --- |
| Expected logical events per window | Scope requiring checks, even if sources fail to arrive. | Closed manifest vs observed keys. |
| Raw deliveries / event | Retries add parsing/ingest work and risk duplicate effects. | Delivery ledger keyed by composite logical key/revision. |
| Width bytes / row | Large JSON/arrays inflate reads, parsing, network, and memory. | Percentiles of serialized bytes; column widths. |
| Tenant / partition skew | One massive key or partition bottlenecks workers. | Top-N shares, histograms, max/median partition sizes. |
| High-cardinality grouping | `GroupAggregate`/`HashAggregate` swells state and spills. | Group cardinalities; exploratory sketches + exact audits. |
| `NULL`/blank/invalid rates | Exception branches, quarantine, rule logic, and logs surge. | Profiled per rule version and source cohort. |
| Missing source windows | Zero rows to scan, yet breaks completeness and deadlines. | Expected manifest vs arrived sources. |
| Event lag / out-of-order | Stretches state retention, watermarks, and re-evaluation. | Lag distribution and extreme tails per source. |
| Corrections / retractions | Forces metric/consumer updates or rebuilds. | Revision rates, correction ages, affected windows. |
| Reference join fanout | Multiplies rows or stalls lookups if uniqueness/as-of fails. | Candidate multiplicity, readiness, effective intervals. |
| Rule count / complexity | Regex, parsing, lookups, and `U`/`N/A` branches vary wildly. | CPU per rule class, verified outcome coverage. |
| Concurrent readers / writers | Drives contention, WAL traffic, cache pressure, tail latency. | Mixed load running DQ, ingest, and consumers together. |
| Index / storage layout | Alters scan selectivity, compression, spills, and bloat. | `EXPLAIN`/`BUFFERS`, row widths, index sizes, state age. |

### 2.3. Shape matters more than averages

Two sources both average 1 million records/hour:

```text
Source A: ~16,667 events/minute steady
Source B: ~1,000,000 events in one minute,
          nearly 0 across the other 59 minutes
```

Hourly totals match, yet peak queue depth, transaction sizes, memory pressure, and watermark latency differ drastically. Benchmarking steady 16,667 events/minute and declaring “handles 1 million/hour” fails catastrophically on Source B. Measure **burst widths**, peak concurrency, per-minute p95/p99 arrival rates, and post-burst drain times.

### 2.4. Rare, expensive records can dominate runtime

Even a 0.1% slice with huge payloads or unindexed reference lookups can consume most CPU and latency. Include **rare-but-expensive cohorts** deliberately even though pure random sampling captures few of them. Oversample rare edge cases for **performance stress testing**, while publishing stress results separately from weighted production estimates—never use oversampled stress runs as real incidence estimates.

### 2.5. Benchmark profiles themselves need quality checks

If a workload profile comes from a stale collector or one logging only successful events, “low duplicate rates” may simply mean retries weren't logged. Require:

- Independent expected/run source manifests decoupled from downstream tables.
- Timestamps, as-of markers, versions, owners, and missing-data notes.
- Actual vs expected sample coverage per partition, tenant, and window.
- Clear distinction across **event-time**, **first arrival**, **retry arrival**, and **processed time**.
- Trusted reference/consumer checkpoints and measurement-health checks.

## 3. Collecting representative data safely and reproducibly

### 3.1. Select observation windows purposefully

A realistic sampling calendar typically spans:

1. Normal business days (median volume).
2. Calendar peak days: period close, promotions, month-end, payroll, or cutovers.
3. Observed arrival-burst / traffic-spike windows.
4. Post-outage source backfills and replays.
5. Schema, rule, reference upgrade, and correction windows.
6. The largest tenant plus sources carrying unusual payload shapes.
7. Valid zero-volume windows backed by verified empty manifests **alongside** expected windows that failed to arrive.

Avoid calling a single “quiet week” representative load—and avoid projecting **average cost** strictly from an extreme peak week. Evaluate multiple labeled scenarios with separate scenario weights.

### 3.2. Never dump raw production PII for benchmarking

Representativeness depends on **statistical properties**, not raw personal data:

- Match length/byte distributions of IDs and strings using synthetic identifiers.
- Match `NULL`/blank/invalid rates alongside rule applicability and source cohorts.
- Preserve correlations among tenant, status, amount, lag, and retries where they affect cost.
- Preserve top-N hot-key shares and histograms using pseudonymous synthetic keys.
- Match JSON shape, nested depths, cardinalities, fragmentation, and compression ratios within policy.
- Replay aggregated event-time/burst schedules without raw customer payloads or secrets.
- Apply access classification, TTLs, retention, and audits; keep real IDs out of metric labels.

**Do not hash once and assume anonymization.** Small keyspaces and correlated fields remain re-identifiable; use approved synthetic generation/governance with re-identification checks. Whenever real production data is unavoidable for debugging, confine it inside policy-approved controlled environments—never export casually.

### 3.3. “Production representative” vs “intentional stress”

| Dataset | Goal | How to report |
| --- | --- | --- |
| Representative profile | Estimate latency, cost, and capacity under production mix. | With scenario weights, coverage, and evidence. |
| Peak profile | Validate SLAs under known peak windows. | Specify selected peak percentile and period. |
| Stress beyond peak | Map saturation limits and headroom. | Never describe as normal traffic. |
| Failure injection | Exercise retries, corrections, `U`/`MISSING`, reference outages. | Report injected rates separately—not real prevalence. |
| Minimal deterministic fixture | Verify arithmetic, rules, and oracles. | Never extrapolate 12k-row timings to production capacity. |

### 3.4. Protect metric definitions when sampling

Sampling 1% of arrived rows cannot prove **source completeness**, because arrived rows never include completely absent expected keys. To measure missing sources, draw from the **expected manifest/keyspace** and probe arrival presence, or reconcile verified counts/sequences across the whole scope. Similarly, a failure rate sampled from a `failed_events` table never represents overall source defect prevalence.

### 3.5. Minimum profile report contents

```text
profile_version, scope, time window, sampling method
source expected/arrived/delivery counts + seal proof
row width p50/p95/p99, payload types
volume/burst rate p50/p95/p99 by time bucket
tenant/partition/key distribution and top-N share
null/blank/invalid/status mixes by rule version
duplicate delivery vs legitimate revisions
event-to-first-arrival p50/p95/p99 and late fraction
reference/truth readiness and rule result collection coverage
consumer applied generations and backfill rates
confidence/uncertainty, missing instruments, privacy controls
```

When a critical dimension is missing, state the gap explicitly instead of fabricating placeholder figures to declare a “representative” benchmark.

## 4. End-to-end fixture: controllable data with skew and defects

To teach accurate measurement, we build a fixture **small enough for exact hand-checking**: 12,000 expected logical events for source `POS_A` on `2026-12-10`. This is **not** a claim that production handles only 12,000 events; scale testing requires calibrating generators against Section 3 profiles.

### 4.1. Intentional distributions

| Component | Construction rule | Known outcome |
| --- | --- | --- |
| Expected keys | `n = 1..12,000` | 12,000 events. |
| Two tenants | `n <= 10,800` → `T_HOT`, rest `T_COLD` | 90% vs 10% expected split. |
| Business partitions | `p(n mod 12)` | 12 partitions, 1,000 expected each. |
| Missing source | `n mod 200 = 0` | 60 events with zero raw delivery. |
| Retry delivery | `n mod 250 = 0` on arrived events | 36 extra deliveries after subtracting 12 overlapping missing keys. |
| Customer missing | `n mod 100 = 1` | 120 records: 60 SQL `NULL`, 60 blank strings. |
| Hot customer key | `n mod 10` in `0..6` (when not missing) → `C-HOT` | 8,220 arrived records sharing one key. |
| Invalid status | `n mod 300 = 2` | 40 invalid status codes. |
| Invalid `PAID` amount | `n mod 150 = 3` | 80 negative `PAID` amounts. |
| Late arrivals | `n mod 80 = 1` | 150 events delayed > 15 minutes. |
| Multi-defect rows | `n mod 400 = 1` | 30 rows both missing customer and arriving late. |

**Note:** Modulo rules create deterministic test features for exact arithmetic reconciliation, which introduce synthetic periodicities unlike real production data. This is a **correctness + skew fixture**, not a natural production traffic generator; representative benchmarks calibrate against observed joint distributions and rare cohorts.

### 4.2. Fixed arithmetic walkthrough

- Missing: `12,000 / 200 = 60` → arrived unique `11,940`.
- Retry candidates: `12,000 / 250 = 48`; divisible by both 200 and 250 means multiples of 1,000 (`12`) → extra deliveries `48 − 12 = 36` → raw deliveries `11,940 + 36 = 11,976`.
- Customer missing: `n mod 100 = 1` gives `120` (disjoint from missing source). Half `n mod 200 = 1` (`NULL`) and half `n mod 200 = 101` (blank).
- Status invalid: `12,000 / 300 = 40` (disjoint from missing source).
- Negative `PAID` amount: `12,000 / 150 = 80` (disjoint from missing source).
- Late arrivals: `12,000 / 80 = 150` (disjoint from missing source).
- Overlap `customer missing ∩ late`: `n mod 400 = 1` → `30`.
- All other defect pairs are disjoint by residue in this fixture.

Therefore:

\[
\mathrm{rule\_fail\_instances}=120+40+80+150=390
\]

\[
\mathrm{distinct\_bad\_logical\_events}
=120+40+80+150-30=360.
\]

**390 failure instances do not mean 390 distinct bad events.** Out-of-manifest arrivals, reference `U`, worker `MISSING_RESULT`, and consumer faults require separate accounting; this fixture measures four row-level rule flags over the arrived canonical population.

### 4.3. Business rule assumptions for the fixture

1. Source published a **verified expected manifest** of 12,000 keys; past cutoff, 60 absent keys confirm completeness `FAIL`.
2. Each logical `(tenant_id, source_system, batch_id, event_id)` carries one authoritative revision in the fixture; duplicate transport deliveries never spawn new business events.
3. `customer_id` is mandatory; SQL `NULL` or blank after `BTRIM` → `FAIL`.
4. Valid statuses are `PAID`, `PENDING`, `CANCELLED`, `REFUNDED`; `UNKNOWN_CODE` → validity `FAIL`.
5. Rule `PAID_AMOUNT_POSITIVE` applies strictly when `status='PAID'`: `PAID` amount $\le 0$/`NULL` → `FAIL`; other valid statuses → verified `N/A`; unrecognized status → `U`.
6. Timeliness checks **`first ingested_at − event_at` $\le 15$ minutes**; negative lags (ingest before event time) require separate clock/integrity audits.
7. Real accuracy demands an independent billing oracle; positive amounts never prove invoice correctness alone.
8. Evaluators here use direct SQL predicates rather than representing a production **expected-vs-actual DQ execution ledger**.

### 4.4. Known ratios—never treat them as production benchmark baselines

`source_arrival_coverage = 11,940 / 12,000 = 99.5%`; extra deliveries / arrived logical `36 / 11,940 ≈ 0.3015%`; customer missing among arrived `120 / 11,940 ≈ 1.005%`; late among arrived `150 / 11,940 ≈ 1.256%`; distinct bad events `360 / 11,940 ≈ 3.015%`. **Never** report these fixture ratios as production incidence without live profiling; they serve solely to catch bugs in pipelines dropping defects, shifting grain, or scanning the wrong scope.

## 5. PostgreSQL: preparing the fixture with measurable data and load

Run SQL exercises in an **isolated sandbox database**, never production. The 12,000-event fixture acts strictly as an arithmetic oracle; timings at this tiny size never reflect production capacity. Run `CREATE`/`INSERT` scripts **once on a clean schema**, verifying storage quotas and permissions in real test environments beforehand.

### 5.1. Expected table decoupled from deliveries

```sql
CREATE SCHEMA IF NOT EXISTS dq_scale;

CREATE TABLE dq_scale.expected_events (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    partition_key text NOT NULL,
    event_id text NOT NULL,
    manifest_id text NOT NULL,
    manifest_verified boolean NOT NULL,
    due_at timestamptz NOT NULL,
    PRIMARY KEY (
        tenant_id,source_system,batch_id,event_id
    )
);

CREATE INDEX expected_partition_scope_idx
ON dq_scale.expected_events (
    tenant_id,source_system,batch_id,partition_key
);
```

`expected_events` must **never** be built via `SELECT DISTINCT` from raw deliveries—doing so erases all 60 missing events from the denominator.

### 5.2. Raw deliveries preserving replay identity

```sql
CREATE TABLE dq_scale.raw_deliveries (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    partition_key text NOT NULL,
    event_id text NOT NULL,
    delivery_id text NOT NULL,
    source_revision integer NOT NULL
        CHECK (source_revision >= 1),
    customer_id text,
    status text,
    amount_vnd numeric(18,0),
    event_at timestamptz NOT NULL,
    ingested_at timestamptz NOT NULL,
    payload_hash text NOT NULL,
    payload_bytes_target integer NOT NULL
        CHECK (payload_bytes_target > 0),
    payload_text text NOT NULL,
    PRIMARY KEY (
        tenant_id,source_system,batch_id,delivery_id
    )
);

CREATE INDEX raw_source_revision_idx
ON dq_scale.raw_deliveries (
    tenant_id,source_system,batch_id,
    event_id,source_revision DESC,ingested_at
);
```

`payload_bytes_target` measures **logical payload text** length; because the generator fills `repeat('X', ...)`, PostgreSQL compresses/TOASTs it aggressively. **Never** use disk sizes from this fixture to estimate production JSON storage—calibrate entropy, compression, and TOAST against measured production profiles in approved testbeds.

### 5.3. Seed the 12,000 expected keys

```sql
INSERT INTO dq_scale.expected_events (
    tenant_id,source_system,batch_id,partition_key,
    event_id,manifest_id,manifest_verified,due_at
)
SELECT
    CASE WHEN n <= 10800 THEN 'T_HOT'
         ELSE 'T_COLD' END,
    'POS_A','B20261210',
    'p' || (n % 12)::text,
    'O' || LPAD(n::text,6,'0'),
    'MANIFEST-B20261210-V1',true,
    '2026-12-10 12:00:00+07'::timestamptz
FROM generate_series(1,12000) AS g(n);
```

`n mod 12` places **1,000 expected keys** into each partition `p0..p11` (`T_HOT`: 10,800; `T_COLD`: 1,200). Tenant names are purely synthetic labels.

### 5.4. Seed the 11,940 arrived logical events

`CASE` clauses match Section 4's fixture rules. `event_at` increments per second, and all fixture arrivals precede 12:00:

```sql
WITH n AS (
    SELECT x AS event_number
    FROM generate_series(1,12000) AS g(x)
    WHERE x % 200 <> 0
),
fields AS (
    SELECT
        event_number,
        CASE
          WHEN event_number <= 10800
            THEN 'T_HOT'
          ELSE 'T_COLD'
        END AS tenant_id,
        'p' || (event_number % 12)::text
            AS partition_key,
        'O' || LPAD(event_number::text,6,'0')
            AS event_id,
        'D' || LPAD(event_number::text,6,'0')
            AS delivery_id,
        CASE
          WHEN event_number % 200 = 1 THEN NULL::text
          WHEN event_number % 200 = 101 THEN ''::text
          WHEN event_number % 10 BETWEEN 0 AND 6
            THEN 'C-HOT'
          ELSE 'C-' ||
               LPAD((event_number % 1000)::text,4,'0')
        END AS customer_id,
        CASE
          WHEN event_number % 300 = 2
            THEN 'UNKNOWN_CODE'
          WHEN event_number % 10 BETWEEN 0 AND 6
            THEN 'PAID'
          WHEN event_number % 10 = 7
            THEN 'PENDING'
          WHEN event_number % 10 = 8
            THEN 'CANCELLED'
          ELSE 'REFUNDED'
        END AS status,
        CASE
          WHEN event_number % 150 = 3
            THEN -100::numeric
          WHEN event_number % 10 = 9
            THEN -40::numeric
          WHEN event_number % 10 = 8
            THEN 0::numeric
          ELSE 100::numeric
        END AS amount_vnd,
        CASE
          WHEN event_number % 1000 = 7 THEN 32768
          WHEN event_number % 20 = 0 THEN 4096
          ELSE 256
        END AS payload_bytes_target
    FROM n
),
timed AS (
    SELECT
        f.*,
        '2026-12-10 08:00:00+07'::timestamptz
          + event_number * INTERVAL '1 second'
          AS event_at,
        CASE
          WHEN event_number % 80 = 1
            THEN INTERVAL '30 minutes'
          ELSE INTERVAL '2 seconds'
        END AS first_arrival_lag
    FROM fields AS f
)
INSERT INTO dq_scale.raw_deliveries (
    tenant_id,source_system,batch_id,partition_key,
    event_id,delivery_id,source_revision,customer_id,
    status,amount_vnd,event_at,ingested_at,payload_hash,
    payload_bytes_target,payload_text
)
SELECT
    tenant_id,'POS_A','B20261210',partition_key,
    event_id,delivery_id,1,customer_id,
    status,amount_vnd,
    event_at,event_at+first_arrival_lag,
    md5(event_id || '-fixture-rev1'),
    payload_bytes_target,
    repeat('X',payload_bytes_target)
FROM timed;
```

`md5(...)` values are **fixture checksum labels**, not cryptographic signatures proving real source payloads are authentic; they let the exercise confirm same-revision replay equivalence. Real data relies on canonical payload digests, provenance, ACLs, and collision-safe policies.

### 5.5. Seed the 36 extra replay deliveries

`n mod 250 = 0` yields 48 candidates, of which 12 also satisfy `n mod 200 = 0` leaving **no raw row to copy**. The insert duplicates exactly 36 arrived events with distinct `delivery_id`s and identical logical keys/hashes:

```sql
INSERT INTO dq_scale.raw_deliveries (
    tenant_id,source_system,batch_id,partition_key,
    event_id,delivery_id,source_revision,customer_id,
    status,amount_vnd,event_at,ingested_at,payload_hash,
    payload_bytes_target,payload_text
)
SELECT
    tenant_id,source_system,batch_id,partition_key,
    event_id,
    'R' || SUBSTRING(delivery_id FROM 2),
    source_revision,customer_id,
    status,amount_vnd,event_at,
    ingested_at+INTERVAL '60 seconds',
    payload_hash,payload_bytes_target,payload_text
FROM dq_scale.raw_deliveries
WHERE batch_id='B20261210'
  AND delivery_id LIKE 'D%'
  AND SUBSTRING(delivery_id FROM 2)::integer % 250 = 0;
```

Run once only; re-running trips the primary key constraint rather than turning off constraints. Extra deliveries reflect legitimate transport retries that **must never** double-count canonical amounts or business effects.

### 5.6. Canonical view requiring conflict/version guards in production

```sql
CREATE VIEW dq_scale.canonical_events AS
SELECT DISTINCT ON (
    tenant_id,source_system,batch_id,event_id
)
    tenant_id,source_system,batch_id,partition_key,
    event_id,source_revision,customer_id,status,
    amount_vnd,event_at,ingested_at,payload_hash,
    payload_bytes_target
FROM dq_scale.raw_deliveries
ORDER BY
    tenant_id,source_system,batch_id,event_id,
    source_revision DESC,ingested_at ASC,delivery_id ASC;
```

Because every row in the fixture carries revision 1 with identical hashes on replay, `DISTINCT ON` outputs the exact 11,940 canonical events. In production, **never** rely on this simple view as a truth manager: same-revision conflicting payloads require quarantine, revision `n+1` requires valid-time/sequence ordering, and consumer effects must retract/compensate per contract.

### 5.7. Validate fixture state before timing queries

```sql
WITH raw AS (
    SELECT
      COUNT(*) AS deliveries,
      COUNT(DISTINCT (
          tenant_id,source_system,batch_id,event_id
      )) AS distinct_logical
    FROM dq_scale.raw_deliveries
    WHERE batch_id='B20261210'
),
expected AS (
    SELECT COUNT(*) AS expected_logical
    FROM dq_scale.expected_events
    WHERE batch_id='B20261210'
      AND manifest_verified
),
canonical AS (
    SELECT COUNT(*) AS arrived_logical
    FROM dq_scale.canonical_events
    WHERE batch_id='B20261210'
)
SELECT
    e.expected_logical,
    c.arrived_logical,
    r.deliveries,
    r.distinct_logical,
    e.expected_logical-c.arrived_logical
        AS missing_logical,
    r.deliveries-r.distinct_logical
        AS extra_deliveries
FROM expected AS e
CROSS JOIN canonical AS c
CROSS JOIN raw AS r;
```

Expected:

```text
expected_logical = 12000
arrived_logical  = 11940
deliveries      = 11976
distinct_logical= 11940
missing_logical = 60
extra_deliveries= 36
```

Checking counts alone is **insufficient** if one expected key vanished and an unexpected key took its place; run two-way set equality in Section 6. Any benchmark failing this oracle must not be published for performance.

## 6. PostgreSQL: verifying distributions, missing sources, and skew before benchmarking

### 6.1. Two-way expected-vs-arrived key checks

```sql
-- Expected key not present in canonical events.
SELECT e.tenant_id,e.partition_key,e.event_id
FROM dq_scale.expected_events AS e
WHERE e.batch_id='B20261210'
  AND e.manifest_verified
  AND NOT EXISTS (
      SELECT 1
      FROM dq_scale.canonical_events AS c
      WHERE c.tenant_id=e.tenant_id
        AND c.source_system=e.source_system
        AND c.batch_id=e.batch_id
        AND c.event_id=e.event_id
  )
ORDER BY e.event_id;
```

Expect **60 rows** (event numbers `200, 400, ..., 12,000`). Check the reverse:

```sql
-- Arrived canonical key absent from the manifest.
SELECT c.tenant_id,c.partition_key,c.event_id
FROM dq_scale.canonical_events AS c
WHERE c.batch_id='B20261210'
  AND NOT EXISTS (
      SELECT 1
      FROM dq_scale.expected_events AS e
      WHERE e.tenant_id=c.tenant_id
        AND e.source_system=c.source_system
        AND e.batch_id=c.batch_id
        AND e.event_id=c.event_id
  );
```

Expect **0 rows**. Before a manifest is `verified/sealed`, gaps read `PROVISIONAL`/`INSUFFICIENT_DATA` until cutoff; the fixture explicitly seals the manifest with clear `due_at`.

### 6.2. Measure per-partition skew

```sql
WITH expected AS (
    SELECT partition_key,COUNT(*) AS expected_count
    FROM dq_scale.expected_events
    WHERE batch_id='B20261210'
    GROUP BY partition_key
),
arrived AS (
    SELECT partition_key,COUNT(*) AS arrived_count
    FROM dq_scale.canonical_events
    WHERE batch_id='B20261210'
    GROUP BY partition_key
),
deliveries AS (
    SELECT partition_key,COUNT(*) AS delivery_count
    FROM dq_scale.raw_deliveries
    WHERE batch_id='B20261210'
    GROUP BY partition_key
)
SELECT
    e.partition_key,e.expected_count,
    COALESCE(a.arrived_count,0) AS arrived_count,
    COALESCE(d.delivery_count,0) AS delivery_count,
    e.expected_count-COALESCE(a.arrived_count,0)
        AS missing_count,
    COALESCE(d.delivery_count,0)
      -COALESCE(a.arrived_count,0)
        AS extra_delivery_count
FROM expected AS e
LEFT JOIN arrived AS a USING (partition_key)
LEFT JOIN deliveries AS d USING (partition_key)
ORDER BY
    SUBSTRING(e.partition_key FROM 2)::integer;
```

Results check out via modulo residues:

| Partition | Expected | Arrived | Raw deliveries | Missing | Extra deliveries |
| --- | ---: | ---: | ---: | ---: | ---: |
| `p0` | 1,000 | 980 | 984 | 20 | 4 |
| `p1` | 1,000 | 1,000 | 1,000 | 0 | 0 |
| `p2` | 1,000 | 1,000 | 1,008 | 0 | 8 |
| `p3` | 1,000 | 1,000 | 1,000 | 0 | 0 |
| `p4` | 1,000 | 980 | 984 | 20 | 4 |
| `p5` | 1,000 | 1,000 | 1,000 | 0 | 0 |
| `p6` | 1,000 | 1,000 | 1,008 | 0 | 8 |
| `p7` | 1,000 | 1,000 | 1,000 | 0 | 0 |
| `p8` | 1,000 | 980 | 984 | 20 | 4 |
| `p9` | 1,000 | 1,000 | 1,000 | 0 | 0 |
| `p10` | 1,000 | 1,000 | 1,008 | 0 | 8 |
| `p11` | 1,000 | 1,000 | 1,000 | 0 | 0 |
| **Total** | **12,000** | **11,940** | **11,976** | **60** | **36** |

**Never** sum per-partition distinct customer counts to get global distinct customers—`C-HOT` appears in every partition. Expected/arrived event counts sum here only because business partitions in this fixture are disjoint.

### 6.3. Check hot tenants and hot business keys

```sql
SELECT
    tenant_id,
    COUNT(*) AS canonical_events,
    COUNT(*) FILTER (
        WHERE customer_id='C-HOT'
    ) AS hot_customer_events,
    ROUND(
        100.0*COUNT(*) FILTER (
            WHERE customer_id='C-HOT'
        ) / NULLIF(COUNT(*),0),2
    ) AS hot_customer_share_pct
FROM dq_scale.canonical_events
WHERE batch_id='B20261210'
GROUP BY tenant_id
ORDER BY canonical_events DESC;
```

Full batch top customers:

```sql
SELECT
    customer_id,
    COUNT(*) AS event_count
FROM dq_scale.canonical_events
WHERE batch_id='B20261210'
  AND customer_id IS NOT NULL
GROUP BY customer_id
ORDER BY event_count DESC
LIMIT 10;
```

Expect `C-HOT` at **8,220 canonical events** (`≈ 68.84%` of 11,940). `T_HOT` has **10,746 arrived** (10,800 expected minus 54 missing); `T_COLD` has **1,194** (1,200 minus 6). This creates strong **hot-tenant/hot-customer skew** unlike uniform data; joining or grouping on customer overloads a single task. Note `8,220` is synthetic, not measured production traffic.

### 6.4. Measure logical width and check compression

```sql
SELECT
    payload_bytes_target,
    COUNT(*) AS deliveries,
    MIN(OCTET_LENGTH(payload_text)) AS min_bytes,
    MAX(OCTET_LENGTH(payload_text)) AS max_bytes,
    SUM(OCTET_LENGTH(payload_text)) AS logical_text_bytes
FROM dq_scale.raw_deliveries
WHERE batch_id='B20261210'
GROUP BY payload_bytes_target
ORDER BY payload_bytes_target;
```

Running over raw deliveries includes the 36 replays, shifting counts in the 256/4096/32768 buckets relative to the canonical profile. Inspect canonical widths cleanly:

```sql
SELECT payload_bytes_target,COUNT(*) AS canonical_rows
FROM dq_scale.canonical_events
WHERE batch_id='B20261210'
GROUP BY payload_bytes_target
ORDER BY payload_bytes_target;
```

Expect **11,388 rows at 256 bytes**, **540 rows at 4,096 bytes**, and **12 rows at 32,768 bytes** canonically. `OCTET_LENGTH` measures logical ASCII characters; physical disk footprints depend on `pg_column_size`/`pg_total_relation_size`, TOAST, and compression. Because `repeat('X')` compresses trivially, never cite this fixture as “representative storage size”.

### 6.5. Measure tail first-arrival lag without mixing replay times

```sql
SELECT
    COUNT(*) AS arrived,
    COUNT(*) FILTER (
        WHERE ingested_at > event_at
          + INTERVAL '15 minutes'
    ) AS late,
    percentile_cont(0.5) WITHIN GROUP (
        ORDER BY EXTRACT(
            EPOCH FROM (ingested_at-event_at)
        )
    ) AS lag_p50_seconds,
    percentile_cont(0.95) WITHIN GROUP (
        ORDER BY EXTRACT(
            EPOCH FROM (ingested_at-event_at)
        )
    ) AS lag_p95_seconds,
    percentile_cont(0.99) WITHIN GROUP (
        ORDER BY EXTRACT(
            EPOCH FROM (ingested_at-event_at)
        )
    ) AS lag_p99_seconds
FROM dq_scale.canonical_events
WHERE batch_id='B20261210';
```

Expect **late = 150**, `p50 = 2s`, `p95 = 2s`, `p99 = 1,800s` (30 minutes). About 1.26% of rows sit in the 30-minute tail; monitoring p95 alone completely misses this timeliness breach. Real P99 thresholds vary across windows, sources, and versions—**never compare tails across mismatched cohorts**.

### 6.6. Per-minute arrival vs event-time distributions

```sql
SELECT
    DATE_TRUNC('minute',ingested_at) AS arrival_minute,
    COUNT(*) AS arrivals
FROM dq_scale.raw_deliveries
WHERE batch_id='B20261210'
GROUP BY DATE_TRUNC('minute',ingested_at)
ORDER BY arrivals DESC,arrival_minute
LIMIT 10;
```

Profiling **deliveries** (including retries) tests ingestion load. Profiling DQ rules per **business event** uses canonical logical rows and first-arrival timestamps. Production profiling also inspects per-second peaks and multi-minute bursts; the fixture's 1-event/sec steady stream **does not** simulate real flash-sale bursts.

### 6.7. Confirm zero same-revision payload conflicts

```sql
SELECT
    tenant_id,source_system,batch_id,
    event_id,source_revision,
    COUNT(*) AS deliveries,
    COUNT(DISTINCT payload_hash) AS payload_variants
FROM dq_scale.raw_deliveries
GROUP BY
    tenant_id,source_system,batch_id,
    event_id,source_revision
HAVING COUNT(DISTINCT payload_hash)>1;
```

Fixture returns **0 rows**. In production, hashes do not replace source-revision semantics: conflicting authoritative values under identical key/revision require investigation prior to canonical selection, while legitimate new correction revisions are not invalid duplicates.

## 7. PostgreSQL: `DATA_QUALITY` metrics at exact grain

Before timing queries, build an **oracle** capable of catching errors caused by join optimization, aggregation bugs, or parallelism. The rule-flags layer over canonical rows below models logic rather than representing an operational **evaluator results ledger**.

### 7.1. Shared rule evaluations

```sql
CREATE VIEW dq_scale.rule_flags AS
SELECT
    c.tenant_id,c.source_system,c.batch_id,
    c.partition_key,c.event_id,c.source_revision,
    c.customer_id,c.status,c.amount_vnd,
    c.event_at,c.ingested_at,
    (c.customer_id IS NULL) AS customer_null,
    (
        c.customer_id IS NOT NULL
        AND BTRIM(c.customer_id)=''
    ) AS customer_blank_nonnull,
    (
        c.customer_id IS NULL
        OR BTRIM(c.customer_id)=''
    ) AS customer_missing,
    (
        c.status IS NULL
        OR c.status NOT IN (
            'PAID','PENDING','CANCELLED','REFUNDED'
        )
    ) AS status_invalid,
    CASE
      WHEN c.status IS NULL
        OR c.status NOT IN (
            'PAID','PENDING','CANCELLED','REFUNDED'
        ) THEN 'U'
      WHEN c.status<>'PAID' THEN 'N'
      WHEN c.amount_vnd>0 THEN 'P'
      ELSE 'F'
    END AS paid_amount_outcome,
    (
        c.ingested_at >
        c.event_at + INTERVAL '15 minutes'
    ) AS arrived_late,
    EXTRACT(
        EPOCH FROM (c.ingested_at-c.event_at)
    ) AS first_arrival_lag_seconds
FROM dq_scale.canonical_events AS c;
```

**Rule assumptions:** `PAID` with NULL amount fails because the rule mandates a positive amount. Unknown status emits `U` for applicability on the `PAID`-only rule, while status validity fails separately. Negative `REFUNDED` amounts are permitted under the `PAID`-only rule (separate refund rules may exist). The fixture has zero NULL timestamps; production must check timestamp validity and clock skew before treating negative lag as “on time”.

### 7.2. Combined aggregation over the canonical population

```sql
SELECT
    COUNT(*) AS arrived_logical,
    COUNT(*) FILTER (
        WHERE customer_null
    ) AS customer_null_rows,
    COUNT(*) FILTER (
        WHERE customer_blank_nonnull
    ) AS customer_blank_rows,
    COUNT(*) FILTER (
        WHERE customer_missing
    ) AS customer_missing_rows,
    COUNT(*) FILTER (
        WHERE status_invalid
    ) AS status_invalid_rows,
    COUNT(*) FILTER (
        WHERE paid_amount_outcome='P'
    ) AS paid_amount_pass,
    COUNT(*) FILTER (
        WHERE paid_amount_outcome='F'
    ) AS paid_amount_fail,
    COUNT(*) FILTER (
        WHERE paid_amount_outcome='N'
    ) AS paid_amount_na,
    COUNT(*) FILTER (
        WHERE paid_amount_outcome='U'
    ) AS paid_amount_unknown,
    COUNT(*) FILTER (
        WHERE arrived_late
    ) AS late_rows,
    COUNT(*) FILTER (
        WHERE customer_missing
           OR status_invalid
           OR paid_amount_outcome='F'
           OR arrived_late
    ) AS bad_logical_rows,
    SUM(
        customer_missing::integer
       +status_invalid::integer
       +(paid_amount_outcome='F')::integer
       +arrived_late::integer
    ) AS rule_fail_instances,
    SUM(amount_vnd) AS observed_amount_vnd,
    SUM(amount_vnd) FILTER (
        WHERE status='PAID'
    ) AS observed_paid_amount_vnd
FROM dq_scale.rule_flags
WHERE batch_id='B20261210';
```

Results **must equal**:

| Metric | Value |
| --- | ---: |
| Arrived canonical | 11,940 |
| Customer SQL `NULL` / blank | 60 / 60 |
| Customer missing | 120 |
| Status invalid | 40 |
| `PAID` amount `P/F/N/A/U` | 8,220 / 80 / 3,600 / 40 |
| Arrived late (> 15 min) | 150 |
| Distinct logical rows with $\ge 1$ `FAIL` | 360 |
| Total rule `FAIL` instances | 390 |
| `SUM` amount canonical (VND) | 890,000 |
| `SUM` amount `status='PAID'` only (VND) | 814,000 |

Arithmetic verification: 8,340 records have residue `n mod 10` in `0..6` after subtracting missing sources; 80 of them carry `-100` instead of `+100` → `8,340 × 100 − 80 × 200 = 818,000`. Residues 7, 8, and 9 contribute `+120,000`, `0`, and `-48,000` respectively → **`890,000`**. Within the 8,340 `PAID`-residue rows, 40 have `UNKNOWN_CODE` status at `+100` each, leaving status `PAID` sum = **`814,000`**.

**Note:** Totals 890,000 and 814,000 are **observed amounts**, proving zero accuracy against an independent billing truth—this is fixture arithmetic, not independently reconciled revenue.

### 7.3. Combining source completeness and row rules via manifest `LEFT JOIN`

```sql
WITH joined AS (
    SELECT
        e.tenant_id,e.partition_key,
        e.event_id AS expected_event_id,
        r.event_id AS arrived_event_id,
        r.customer_missing,r.status_invalid,
        r.paid_amount_outcome,r.arrived_late,
        r.amount_vnd
    FROM dq_scale.expected_events AS e
    LEFT JOIN dq_scale.rule_flags AS r
      ON r.tenant_id=e.tenant_id
     AND r.source_system=e.source_system
     AND r.batch_id=e.batch_id
     AND r.event_id=e.event_id
    WHERE e.batch_id='B20261210'
      AND e.manifest_verified
),
aggregates AS (
    SELECT
        CASE
          WHEN GROUPING(tenant_id)=1
            THEN 'ALL_TENANTS'
          ELSE tenant_id
        END AS tenant_level,
        CASE
          WHEN GROUPING(partition_key)=1
            THEN 'ALL_PARTITIONS'
          ELSE partition_key
        END AS partition_level,
        GROUPING(tenant_id) AS tenant_total_flag,
        GROUPING(partition_key) AS partition_total_flag,
        COUNT(*) AS expected,
        COUNT(arrived_event_id) AS arrived,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NULL
        ) AS missing_source,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NOT NULL
              AND customer_missing
        ) AS customer_fail,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NOT NULL
              AND status_invalid
        ) AS status_fail,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NOT NULL
              AND paid_amount_outcome='P'
        ) AS paid_pass,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NOT NULL
              AND paid_amount_outcome='F'
        ) AS paid_fail,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NOT NULL
              AND paid_amount_outcome='N'
        ) AS paid_na,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NOT NULL
              AND paid_amount_outcome='U'
        ) AS paid_unknown,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NOT NULL
              AND arrived_late
        ) AS late,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NOT NULL
              AND (
                  customer_missing OR status_invalid
                  OR paid_amount_outcome='F'
                  OR arrived_late
              )
        ) AS bad_logical_rows,
        SUM(amount_vnd) AS observed_amount_vnd
    FROM joined
    GROUP BY GROUPING SETS (
        (tenant_id,partition_key),
        (tenant_id),
        ()
    )
)
SELECT
    tenant_level,partition_level,
    tenant_total_flag,partition_total_flag,
    expected,arrived,missing_source,
    customer_fail,status_fail,
    paid_pass,paid_fail,paid_na,paid_unknown,
    late,bad_logical_rows,observed_amount_vnd,
    ROUND(
        arrived::numeric / NULLIF(expected,0),4
    ) AS arrival_coverage,
    ROUND(
        paid_pass::numeric
        / NULLIF(paid_pass+paid_fail,0),4
    ) AS paid_amount_pass_share
FROM aggregates
ORDER BY tenant_total_flag,tenant_level,
         partition_total_flag,partition_level;
```

This is a **logical single aggregate over the joined dataset**, not necessarily one physical scan: PostgreSQL reads expected rows, canonical/raw rows, potentially sorts/dedups/joins, and builds `GROUPING SETS`. Counting `expected` from the **verified manifest** ensures all 60 completely absent keys stay visible in output.

### 7.4. Two ratios whose denominators must never be swapped

\[
\mathrm{source\_arrival\_coverage}
=\frac{11,940}{12,000}=99.5\%.
\]

\[
\mathrm{paid\_amount\_pass\_share}
=\frac{8,220}{8,220+80}
\approx 99.0361\%.
\]

Non-applicable (`N/A = 3,600`) and unknown (`U = 40`) records **must stay out** of the `PAID`-only rule denominator. The 60 missing arrivals must not automatically become row-level `PAID FAIL` either, since those rows never reached predicate evaluation. If you need an end-to-end source + quality gate metric, define a composite SLI with its **own denominator and evidence rules** rather than mixing denominators.

### 7.5. Same count, wrong key set

Suppose source missed `O000200` yet emitted an unexpected event `X`; arrived equals expected in count. `COUNT(*)` may show 100% while the key set is corrupted. Verified source coverage requires **two-way anti-joins**, manifest signatures/sequences, and zero duplicate canonical keys. Count-only manifests prove count parity, not identity-set completeness.

### 7.6. Actual rule results vs computed rule flags

`dq_scale.rule_flags` derives outcomes directly in SQL; it **never proves** a production rule worker actually ran and persisted trusted verdicts. End-to-end benchmarks require expected rule instances plus an actual-results table tracking:

```text
source key/version + rule ID/version
applicability snapshot + reference as-of
attempt ID + execution state
outcome P/F/U/verified N/A when succeeded
input payload hash + evidence seal
evaluated_at + collection/commit timestamp
```

`LEFT JOIN` expected → actual to count `MISSING_RESULT` or stale/mismatched outputs—never let `COUNT(FAIL) = 0` during worker timeouts count as a benchmark victory.

## 8. Benchmarking PostgreSQL properly: plans, caches, workloads, resources

### 8.1. Separate “test-data generation time” from “workload time”

Including `generate_series`, MD5 calculation, and `INSERT` inside timed runs measures **generator overhead**, not DQ query performance. Seed data **once** in staging, verify fixtures and planner stats, then benchmark `SELECT` queries against the fixed snapshot. When benchmarking end-to-end ingestion/ETL, measure generator/producer rates separately from ingest→persist and total latencies.

### 8.2. Refresh statistics after seeding and record test conditions

```sql
ANALYZE dq_scale.expected_events;
ANALYZE dq_scale.raw_deliveries;

SELECT
    current_setting('server_version') AS postgres_version,
    current_setting('work_mem') AS work_mem,
    current_setting('max_parallel_workers_per_gather')
        AS parallel_workers_per_gather;
```

In real testbeds, record row counts, indexes, storage layout, vacuum/bloat state, concurrency, RAM/CPU specs, disk tier, warm/cold cache regime, pool settings, and snapshot digests. **Never** flip `enable_seqscan=off` or spike `work_mem` in production just to force a pretty plan; test all tuning under controlled load.

### 8.3. Baseline: one query per check

```sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE, SETTINGS)
SELECT COUNT(*) AS n
FROM dq_scale.canonical_events
WHERE batch_id='B20261210';

EXPLAIN (ANALYZE, BUFFERS, VERBOSE, SETTINGS)
SELECT COUNT(*) AS missing_customer
FROM dq_scale.canonical_events
WHERE batch_id='B20261210'
  AND (
      customer_id IS NULL
      OR BTRIM(customer_id)=''
  );
```

Both queries invoke the canonical view and may repeat sort/unique work unless materialized/indexed. Still, **two queries do not automatically double physical I/O** because cache, index usage, and parallelism differ. Inspect actual plans and buffer counters before concluding.

### 8.4. Combined: computing multiple metrics on shared input

```sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE, SETTINGS)
SELECT
    COUNT(*) AS arrived,
    COUNT(*) FILTER (
        WHERE customer_missing
    ) AS customer_missing,
    COUNT(*) FILTER (
        WHERE status_invalid
    ) AS invalid_status,
    COUNT(*) FILTER (
        WHERE paid_amount_outcome='F'
    ) AS invalid_paid_amount,
    COUNT(*) FILTER (
        WHERE arrived_late
    ) AS late,
    SUM(amount_vnd) AS amount_vnd
FROM dq_scale.rule_flags
WHERE batch_id='B20261210';
```

When this beats separate queries, check whether it reduced bytes read, repeated sorts, startup overhead, or temp spills. When it runs slower, inspect predicate CPU, view inlining, scan width, parallelism, and contention—never rewrite and guess without measuring.

### 8.5. Execution-plan signals to understand

| `EXPLAIN` signal | Potential cost driver | What to inspect |
| --- | --- | --- |
| `Seq Scan` / `Parallel Seq Scan` | Reads many rows; can still be optimal for full batches. | Actual rows/blocks, selectivity, I/O bandwidth. |
| `Index Scan` / `Index Only Scan` | Random reads or visibility-map heap fetches. | Heap fetches, buffers, hit ratio. |
| `Sort` / `Unique` | Canonical `DISTINCT ON` or version ordering. | Sort method, memory, disk spills. |
| `HashAggregate` / `GroupAggregate` | Group count, hash table state, sort cost. | Batches, memory, temp written. |
| `Hash Join` / `Nested Loop` / `Merge Join` | Manifest/reference join overhead and fanout. | Estimated vs actual rows, join duplicates. |
| `Materialize` / `CTE Scan` | Intermediate buffering in RAM or temp disk. | Reused rows, temp reads/writes. |
| `Buffers shared hit/read` | Cache hits vs disk reads. | Record warm/cold cache explicitly; never add blindly. |
| `temp read/written` | Sort/hash disk spills. | Spill bytes, storage contention, per-worker share. |
| `Planning Time` / `Execution Time` | Query startup vs execution engine work. | Variance across runs vs end-to-end latency. |

A single `SELECT` aggregate can traverse multiple scans and sort nodes; “one logical query” never implies “one physical disk pass”.

### 8.6. Benchmark across diverse load regimes

| Scenario | Purpose | What to preserve |
| --- | --- | --- |
| Median day | Baseline cost and steady state. | Typical source mix, payloads, concurrency. |
| High-volume day | Validate scan/index/memory scaling under load. | Realistic row count + width + skew. |
| Burst minute | Test queues, backpressure, and P99. | Empirical arrival schedule and peak width. |
| High-NULL / high-invalid | Stress exception and quarantine paths. | Rule eligibility, log volume, error sinks. |
| Replay / backfill | Verify duplicate, correction, and idempotent paths. | Stable keys and source revisions. |
| Reference-degraded | Test `U`, lookup retries, and `MISSING_RESULT` gates. | Reference readiness and timeouts. |
| Concurrent mixed workload | Measure shared contention across ingest/DQ/consumers. | Transactions, job mixes, pool sizes. |

Never present an oversampled worst-case stress run as average operating cost. **Publish cost and capacity per scenario**, then combine via empirically evidenced occurrence weights if forecasting blended averages.

### 8.7. Execution plans do not show full system latency

`EXPLAIN ANALYZE` on a `SELECT` omits network queues, serialization, parsing, ingestion, checkpointing, worker dispatch, outbox writes, consumer lag, and business deadlines. Also track:

```text
source_expected_to_arrived_lag
raw_ingest_latency
canonicalize/revision_guard_latency
rule_queue_wait + rule_execution_latency
reference_lookup_latency and U rate
metric_snapshot_seal_latency
outbox_to_consumer_applied_latency
end_to_end_expected_window_completion
```

A 500 ms query never finishes reports in 500 ms if upstream arrives late, references lag, or consumer rebuilds take 20 minutes.

### 8.8. Avoiding cache-skewed benchmarks

Run balanced repetitions (e.g., ABBA or seeded randomization), include warm-up rounds for warm-cache comparisons, and document cache regime explicitly. Never flush OS/DB caches on shared environments. Report empirical medians and p95/p99 alongside distributions and uncertainty when sample counts suffice—never declare “P99 reliably under threshold” from 3 runs.

## 9. Representative sampling: stratification, weights, and statistical traps

### 9.1. Why 1% random sampling is still insufficient

If a rare defect occurs at 0.1%, a 100-event sample sees zero defects with probability:

\[
(1-0.001)^{100}\approx 90.48\%.
\]

Seeing zero failures in 100 rows **never proves 0% defects**. For performance, tiny samples also miss wide payloads, out-of-order tails, corrections, and hot-key pressure. Nor can you multiply 1%-sample runtime by 100 to project 100% scale: RAM spills, caches, and partitions scale nonlinearly.

### 9.2. Trap: periodic sampling hitting periodic failures

In the fixture, sources go missing on `n mod 200 = 0`. Suppose an analyst samples “1% of expected keys” via `n mod 100 = 0`:

- Out of 12,000 expected keys, exactly 120 keys are selected.
- All 60 missing keys (multiples of 200) land inside the sample.
- The sample reports **missing rate = 60/120 = 50%**.
- True fixture missing rate is **60/12,000 = 0.5%**.

Picking `n mod 100 = 1` captures zero missing keys and reports **0% missing**. Same sample size, two periodic rules produce 0% vs 50% around truth 0.5%. That is **periodic aliasing**: structured ID sampling correlating with data generation patterns.

Query exposing the trap:

```sql
WITH checked AS (
    SELECT
        e.event_id,
        SUBSTRING(e.event_id FROM 2)::integer AS n,
        (
            c.event_id IS NULL
        ) AS missing
    FROM dq_scale.expected_events AS e
    LEFT JOIN dq_scale.canonical_events AS c
      ON c.tenant_id=e.tenant_id
     AND c.source_system=e.source_system
     AND c.batch_id=e.batch_id
     AND c.event_id=e.event_id
    WHERE e.batch_id='B20261210'
      AND e.manifest_verified
)
SELECT
    n % 100 AS sample_residue,
    COUNT(*) AS sampled_expected,
    COUNT(*) FILTER (WHERE missing) AS sampled_missing,
    ROUND(
        100.0*COUNT(*) FILTER (WHERE missing)
        / NULLIF(COUNT(*),0),2
    ) AS missing_pct
FROM checked
WHERE n % 100 IN (0,1)
GROUP BY n % 100
ORDER BY sample_residue;
```

Output shows `sample_residue = 0 → 120 expected, 60 missing, 50%` vs `sample_residue = 1 → 120 expected, 0 missing, 0%`. Modulo sampling over sequential IDs/partitions invites catastrophic bias.

### 9.3. Stable key-hash sampling with stratification

A seeded reproducible option:

```sql
-- Roughly 2/16 = 12.5% hash sample:
SELECT e.tenant_id,e.partition_key,e.event_id
FROM dq_scale.expected_events AS e
WHERE e.batch_id='B20261210'
  AND e.manifest_verified
  AND LEFT(
      md5(
          e.tenant_id || '|' ||
          e.event_id || '|seed-v1'
      ),1
  ) IN ('0','1');
```

**This is pseudo-random hash selection**, giving no guarantee of exact 12.5% per finite stratum, and MD5 here serves purely for demo selection—not anonymization or canonical payload integrity. For small tenants/partitions, stratify explicitly so hash samples never miss critical rare cohorts.

### 9.4. Meaningful risk- and load-based stratification

Production stratification typically uses:

```text
tenant tier (hot / normal / rare)
source system and schema version
business window (normal / peak / recovery)
partition and key hotness bucket
payload width bucket
status/rule applicability bucket
first-arrival lag bucket
retry/revision category
reference readiness and consumer tier
```

Avoid taking a giant Cartesian product creating empty cells; focus on **cost- and defect-driving interactions**. Disclose uncertainty and boost targeted samples whenever rare strata have small counts.

### 9.5. Weighting to estimate population totals

The fixture has `T_HOT` (90% expected) and `T_COLD` (10%). If you draw 200 expected keys from each tenant (400 total) to inspect the small tenant closely, **never** take an unweighted mean across both tenants:

\[
\widehat{p}_{\text{weighted}}
=0.9\widehat{p}_{\text{hot}}
+0.1\widehat{p}_{\text{cold}}.
\]

Each sampled hot key represents `10,800 / 200 = 54` expected keys; each cold key represents `1,200 / 200 = 6`. With a design-weighted estimator:

\[
\widehat{p}=
\frac{\sum_{i\in \text{sample}}w_i y_i}
{\sum_{i\in \text{sample}}w_i},
\]

where $y_i=1$ for confirmed defects and $0$ otherwise, and $w_i=N_h/n_h$ under probability sampling in stratum $h$. Unobserved truth or selection bias breaks this formula automatically; explicitly disclose unassessed strata.

### 9.6. Stress-oversampling rare errors vs incidence estimation

To test a parser against 500 malformed JSONs, engineers may **intentionally inject** a 20% malformed rate. That finds CPU bottlenecks and quarantine saturation nicely, yet must never imply production runs at 20% malformed. Disclose:

```yaml
scenario: "INJECTED_MALFORMED_STRESS"
malformed_ratio_in_test: 0.20
origin: "synthetically injected"
production_prevalence: "not estimated by this run"
purpose: "failure-path capacity and isolation"
```

Average-cost forecasts require a separate **representative mix** combined via verified occurrence weights. Where nonlinear queueing/contention dominates, weighted averages of per-scenario latencies also cannot reliably predict system-wide P99.

### 9.7. Effective sample size and uncertainty

With positive weights, a simple diagnostic is:

\[
n_{\mathrm{eff}}\approx
\frac{(\sum_i w_i)^2}{\sum_i w_i^2}.
\]

If a handful of sample weights dominate, $n_{\mathrm{eff}}$ shrinks sharply below raw $n$. This flags instability **without replacing proper design-based variance estimation**. High percentiles like p99 event latency or rare defects need sufficient tail observations; 100 samples never justify multi-decimal p99 claims.

### 9.8. Sampling never replaces mandatory hard gates

Sampling works well for profiling hot keys or payload widths, whereas hard gates—**all expected partitions arrived**, **zero duplicate financial effects**, **mandatory rule coverage**, **verified customer references on critical payouts**—require exact verification within policy scope. Zero defects in 5,000 samples never proves 100% batch compliance when policy mandates full evaluation.

## 10. Scaling from fixture to representative load generators

### 10.1. Set scaling levels and scenarios before benchmarking

Keep the tiny **12,000-expected** fixture for SQL/Java verification, then run **profile-calibrated** larger benchmarks:

| Scale label | Expected logical keys | Used for |
| --- | ---: | --- |
| `correctness` | 12,000 | Assertions, edge cases, exact arithmetic. |
| `small` | 120,000 | Planner/cache inspection, warm-up, basic indexes. |
| `medium` | 1,200,000 | Hash/sort RAM, partition pruning. |
| `large` | 12,000,000 | Throughput bottlenecks, disk spills, WAL/storage pressure. |
| `representative peak` | **Set by production profile** | Replaying peak arrivals, bursts, widths, concurrency. |
| `stress` | **Above measured peak, per risk policy** | Saturation, recovery drain, and headroom. |

120k/1.2M/12M are **illustrative lab tiers**, not commitments or real module workloads; actual production data may differ vastly in size.

### 10.2. What must be preserved when scaling

Simply changing `generate_series(1, 12000000)` does not keep a benchmark “representative”, because fixed modulo rules preserve only **averages**, losing:

- Arrival bursts and burst durations over time.
- Joint correlations across status, amount, tenant, tier, and reference joins.
- Realistic 32 KiB / 1 MiB payload clusters, entropy, and compression ratios.
- Hot-key scope across tenants and reference join fanout.
- Corrections per source version, out-of-order arrivals, and CDC lag.
- Concurrent ingestion traffic arriving while DQ jobs execute.
- Valid empty partitions vs missing expected windows.
- Realistic cache warmth, index/table bloat, vacuum, and WAL activity.

Decouple **shape generation** (keys, widths, temporal curves, defect patterns) from **scale factor**. Re-profile generated outputs against target histograms and abort if drift exceeds tolerance.

### 10.3. Example profile-driven generation config

```yaml
scenario_id: "POS_A_REPRESENTATIVE_PEAK_V1"
profile_evidence_ref: "restricted-profile-placeholder"
source_manifest_version: "manifest-profile-v1"
seed: 20261210
target_expected_logical_events: 1200000
tenant_distribution:
  hot_tier_share: 0.90
  cold_tier_share: 0.10
partition_distribution:
  type: "empirical_histogram"
  histogram_ref: "restricted-partition-hist-placeholder"
payload_width:
  type: "empirical_joint_distribution"
  correlated_with: ["tenant_tier","status","source_version"]
arrival_pattern:
  type: "empirical_time_buckets"
  bucket_seconds: 1
  peak_trace_ref: "restricted-arrival-curve-placeholder"
replay_and_corrections:
  per_source_revision: true
  first_delivery_vs_retry: "separate distributions"
quality_cases:
  null_blank_invalid: "conditional on source and schema"
  source_missing: "manifest-driven, not row filtering alone"
  reference_unavailable: "separate injected scenario"
privacy:
  synthetic_only: true
  no_production_identifiers: true
validation:
  compare_generated_vs_target_histograms: true
  require_expected_key_set_checks: true
  require_rule_outcome_oracle: true
```

This is a **config template, not live profile telemetry**. Engineers populate real refs, bounds, and arrival curves from verified telemetry—never invent numbers to declare production readiness.

### 10.4. Joint correlations matter more than marginal rates

Suppose production has 2% giant payloads, yet **80% of those giant payloads hit one hot tenant** right at batch cutoff. Generators matching independent marginals `P(large) = 2%` and `P(hot_tenant) = 90%` understate worker peak memory badly. Model joint distributions—at minimum `tenant × payload_width × arrival_burst`, `status × amount × rule_cost`, and `reference_readiness × replay`.

### 10.5. Do not confuse logical row width with physical storage width

`repeat('X', 32768)` creates huge logical strings that PostgreSQL compresses heavily. In real benchmarks run:

```sql
SELECT
    COUNT(*) AS rows_seen,
    MIN(OCTET_LENGTH(payload_text)) AS logical_min,
    MAX(OCTET_LENGTH(payload_text)) AS logical_max,
    SUM(OCTET_LENGTH(payload_text)) AS logical_total,
    SUM(pg_column_size(payload_text)) AS stored_value_sizes
FROM dq_scale.raw_deliveries
WHERE batch_id='B20261210';
```

`pg_column_size` shows per-value stored footprint yet omits page, index, WAL, and disk throughput costs—measure `pg_total_relation_size`, TOAST, index sizes, and actual I/O counters. Never extrapolate 100×-compressible `X` strings onto 1 TB of diverse JSON.

### 10.6. Balance representative defects with targeted failure injection

Maintain two suites:

- **Representative:** empirically verified `NULL`, blank, invalid, retry, late, and correction rates with true source/tenant mixes.
- **Stress:** deliberately elevated risk drivers (10× retries, reference outages, pathological skew, 100% single-partition backlog) with injected config explicitly labeled.

When regressions strike, run controlled one-factor-at-a-time or factorial tests to isolate root causes instead of changing row width, hot-key share, and rule count simultaneously and guessing.

### 10.7. Metadata and reproducibility

Every benchmark dataset records:

```text
dataset_id + generator_version + seed
source expected manifest ID and verified cutoff
row_count/bytes/hash and source_revision policy
tenant/partition/key/status/width/lag histograms
intended scenario vs observed post-generation profile
source schema/rule/reference catalog versions
privacy classification, retention, owner
creation timestamp, data refresh/restatement policy
```

For A/B runs, verify **identical input digests and profiles**—same row count means nothing if skew, widths, lateness, or reference readiness shifted.

## 11. Reading scaling curves, throughput, latency, and saturation

### 11.1. Throughput requires explicit units and population

\[
\mathrm{throughput}_{\mathrm{canonical}}
=\frac{\#\text{canonical logical records actually verified}}
{\text{elapsed wall-clock seconds}}.
\]

With 12,000 expected and 11,940 arrived, finishing 11,940 in 4 seconds yields `2,985 canonical records/s`—**never** report `3,000 records/s` by dividing 12,000 expected over 4 seconds. Report `expected_scope_completion_rate` and source coverage alongside. High throughput while sources or rules sit `MISSING` does not pass quality.

### 11.2. Stage vs end-to-end latency

```text
event occurred
  -> first source arrival
  -> raw durable write
  -> queue start
  -> parser + rule evaluation
  -> metric run sealed
  -> required consumer applied
```

Trace stages via correlation IDs on coherent clock bases. Source-to-arrival lag reflects upstream producers; processor tuning cannot fix already-late arrivals. **End-to-end latency** through consumer apply is never equal to a single SQL query's runtime. Negative durations from clock skew demand investigation rather than hiding behind `ABS(...)`.

### 11.3. P50/P95/P99 including bad runs

Across e.g. 100 independent runs, inspect full distributions and tails rather than `AVG` alone, specifying:

- **Unit/grain** measured: per event, per batch, or per run (three distinct populations).
- **Percentile method** (nearest-rank, linear interpolation, t-digest, etc.) and sample count.
- **Explicit accounting for timed-out/cancelled runs**—never drop failures silently.
- **Cache regime**, warm-up, concurrency, and run order.
- **95% CIs** or appropriate variance disclosures when comparing candidates.

Never label the max of 5 runs a “stable P99”; tail percentiles need ample samples at the exact target grain.

### 11.4. Saturation and queue growth

Illustrative queue model:

```text
arrival rate during burst = 3,000 logical events/s
verified service rate      = 2,400 logical events/s
burst duration             = 60 seconds

approximate backlog growth:
  (3,000-2,400)*60 = 36,000 logical events
```

If arrivals fall to 1,500/s afterward while service stays 2,400/s, **net drain rate** is 900/s → minimum `36,000 / 900 = 40 seconds` to clear backlog assuming constant rates, zero retries, no contention, and no stalls. This is an **illustrative queue model**, not a measurement; degraded throughput under deep queues can stretch real recovery far longer.

### 11.5. Capacity checks must include headroom and dependencies

An acceptance table typically asks:

| Question | Required measurements |
| --- | --- |
| Does peak finish before business deadline? | Source seal → verified DQ snapshot → consumer applied time. |
| Is throughput adequate under concurrent ingest/queries? | Verified events/s under mixed concurrent load. |
| Does memory stay bounded under hot-key surges? | Peak RSS, hash state, spills, GC, queue sizes. |
| Do reference lookups spike `U`/timeouts? | Reference readiness, lookup latency, `MISSING_RESULT` counts. |
| Do replays/backfills double-apply effects? | Idempotency/revision proofs, source/consumer reconciliation. |
| How much burst buffer exists? | Queue growth, drain time, backpressure, disk budget. |
| Are CPU/network/disk near saturation? | Per-resource percentiles, queue wait, read/write bytes/s. |

Never apply a blind “30% headroom” rule across every system; derive thresholds from peak traces, business deadlines, recovery SLAs, and tested auto-scaling behavior.

### 11.6. Expected scaling curves as $N$ grows

For one scan and fixed-cost rules, runtime scales nearly linearly in $N$ across a band, yet bends sharply once data spills past caches, triggers external sorts, bloats indexes, or saturates I/O:

```text
small N        : startup/planning dominates
medium N       : CPU/row processing dominates
large N        : I/O + memory/spill dominates
peak arrivals  : concurrency + queueing dominates P99
```

Never multiply 10,000-row runtime by 10,000 to project 100-million-row capacity; benchmark across multiple orders of magnitude past RAM/cache boundaries, watching plan flips, memory, and I/O.

### 11.7. Score speed only after protecting correctness

A candidate wins only when:

1. Exact **12,000 expected**, 11,940 arrived, 60 missing, and 36 retries match the oracle.
2. Rule outcomes, distinct bad events, amounts, and reference states match accurately.
3. Zero source, revision, conflict, or consumer effects are dropped or double-applied.
4. Baseline and candidate ran on **identical snapshots, cutoffs, rule sets**, profiles, and sample counts.
5. Runtime, CPU, I/O, memory, tails, variance, and concurrency are all reported.
6. Gains exceed measurement noise, operational complexity, and maintenance risk.

A candidate 30% faster that silently emits 100% `PASS` on timeouts is a **correctness regression** and must be rejected regardless of throughput.

## 12. Java 17: benchmark harness separating oracle checks from timed loops

The code below uses standard **JDK 17** with zero DB/file/network dependencies or external benchmarking frameworks. It:

1. Generates logical events following the exact modulo fixture rules without allocating physical JSON/TOAST blobs.
2. Tracks expected, arrived, replay deliveries, `NULL`/blank, status, `PAID` amount, late, hot-key, and bad-row counts.
3. Validates all 12,000-event invariants prior to timing.
4. Warms up several iterations, times iterations via `System.nanoTime()`, and consumes results through a `volatile` sink.
5. Prints p50/p95 **in-memory scan loop** durations without misrepresenting them as production latencies or PostgreSQL benchmarks.

### 12.1. Complete Java 17 program

```java
import java.util.Arrays;

public final class RepresentativeDqBenchmark {

    private static volatile long observedSink;

    static final class Counts {
        long expected;
        long arrived;
        long rawDeliveries;

        long customerSqlNull;
        long customerBlankNonNull;
        long customerMissing;
        long hotCustomer;
        long invalidStatus;

        long paidPass;
        long paidFail;
        long paidNA;
        long paidUnknown;
        long late;
        long badLogicalRows;
        long failInstances;

        long observedAmountVnd;
        long paidAmountVnd;
        long rawAmountVnd;
        long canonicalLogicalPayloadBytes;
        long rawLogicalPayloadBytes;

        final long[] expectedByPartition = new long[12];
        final long[] arrivedByPartition = new long[12];
        final long[] deliveriesByPartition = new long[12];

        long missingExpected() {
            return expected - arrived;
        }

        long retryDeliveries() {
            return rawDeliveries - arrived;
        }

        long digest() {
            return expected
                + arrived*3L
                + rawDeliveries*5L
                + badLogicalRows*7L
                + failInstances*11L
                + observedAmountVnd*13L
                + paidAmountVnd*17L
                + hotCustomer*19L
                + canonicalLogicalPayloadBytes;
        }
    }

    static boolean missing(int n) {
        return n % 200 == 0;
    }

    static boolean customerNull(int n) {
        return n % 200 == 1;
    }

    static boolean customerBlank(int n) {
        return n % 200 == 101;
    }

    static boolean invalidStatus(int n) {
        return n % 300 == 2;
    }

    static boolean isPaid(int n) {
        return !invalidStatus(n)
            && n % 10 <= 6;
    }

    static boolean invalidPaidAmount(int n) {
        // By the fixture's status and amount policy,
        // n % 150 == 3 is always PAID and negative.
        return isPaid(n) && n % 150 == 3;
    }

    static boolean late(int n) {
        return n % 80 == 1;
    }

    static long amount(int n) {
        if (n % 150 == 3) return -100L;
        if (n % 10 == 9) return -40L;
        if (n % 10 == 8) return 0L;
        return 100L;
    }

    static int logicalPayloadBytes(int n) {
        if (n % 1000 == 7) return 32768;
        if (n % 20 == 0) return 4096;
        return 256;
    }

    static Counts scan(int expectedKeys) {
        if (expectedKeys <= 0) {
            throw new IllegalArgumentException(
                "Expected key count must be positive"
            );
        }

        Counts t = new Counts();
        for (int n=1; n<=expectedKeys; n++) {
            int partition = n % 12;
            t.expected++;
            t.expectedByPartition[partition]++;

            // This record has an expected manifest key
            // but no raw receipt or canonical event.
            if (missing(n)) {
                continue;
            }

            t.arrived++;
            t.rawDeliveries++;
            t.arrivedByPartition[partition]++;
            t.deliveriesByPartition[partition]++;

            boolean sqlNull = customerNull(n);
            boolean blank = customerBlank(n);
            boolean customerFail = sqlNull || blank;
            boolean statusFail = invalidStatus(n);
            boolean paid = isPaid(n);
            boolean amountFail = invalidPaidAmount(n);
            boolean lateArrival = late(n);

            if (sqlNull) t.customerSqlNull++;
            if (blank) t.customerBlankNonNull++;
            if (customerFail) t.customerMissing++;
            if (!customerFail && n % 10 <= 6) {
                t.hotCustomer++;
            }
            if (statusFail) t.invalidStatus++;

            if (statusFail) {
                t.paidUnknown++;
            } else if (!paid) {
                t.paidNA++;
            } else if (amountFail) {
                t.paidFail++;
            } else {
                t.paidPass++;
            }

            if (lateArrival) t.late++;

            int flags = 0;
            if (customerFail) flags++;
            if (statusFail) flags++;
            if (amountFail) flags++;
            if (lateArrival) flags++;

            t.failInstances += flags;
            if (flags > 0) t.badLogicalRows++;

            long value = amount(n);
            t.observedAmountVnd += value;
            t.rawAmountVnd += value;
            if (paid) t.paidAmountVnd += value;

            int width = logicalPayloadBytes(n);
            t.canonicalLogicalPayloadBytes += width;
            t.rawLogicalPayloadBytes += width;

            // An at-least-once replay adds transport
            // load but NOT a new canonical business event.
            if (n % 250 == 0) {
                t.rawDeliveries++;
                t.deliveriesByPartition[partition]++;
                t.rawAmountVnd += value;
                t.rawLogicalPayloadBytes += width;
            }
        }
        return t;
    }

    static void check(
        boolean condition, String description
    ) {
        if (!condition) {
            throw new AssertionError(description);
        }
    }

    static void assertTwelveThousandFixture(
        Counts t
    ) {
        check(t.expected==12000, "expected");
        check(t.arrived==11940, "arrived");
        check(t.rawDeliveries==11976, "deliveries");
        check(t.missingExpected()==60, "source missing");
        check(t.retryDeliveries()==36, "retries");
        check(t.customerSqlNull==60, "SQL null");
        check(t.customerBlankNonNull==60, "blank");
        check(t.customerMissing==120, "customer missing");
        check(t.hotCustomer==8220, "hot key");
        check(t.invalidStatus==40, "status invalid");
        check(t.paidPass==8220, "paid pass");
        check(t.paidFail==80, "paid fail");
        check(t.paidNA==3600, "paid NA");
        check(t.paidUnknown==40, "paid unknown");
        check(t.late==150, "late");
        check(t.badLogicalRows==360, "distinct bad rows");
        check(t.failInstances==390, "failed rule instances");
        check(t.observedAmountVnd==890000L, "amount");
        check(t.paidAmountVnd==814000L, "PAID amount");
        check(t.rawAmountVnd==893600L, "raw amount");
        check(
            t.paidPass+t.paidFail+t.paidNA+t.paidUnknown
                ==t.arrived,
            "P/F/N/U partition"
        );
        check(
            t.customerMissing==
                t.customerSqlNull+t.customerBlankNonNull,
            "missing customer partition"
        );
        check(
            t.canonicalLogicalPayloadBytes==5520384L,
            "canonical logical payload width"
        );
        check(
            t.rawLogicalPayloadBytes==5575680L,
            "raw logical payload width"
        );

        long expectedTotal=0, arrivedTotal=0;
        long deliveryTotal=0;
        for (int p=0; p<12; p++) {
            expectedTotal += t.expectedByPartition[p];
            arrivedTotal += t.arrivedByPartition[p];
            deliveryTotal += t.deliveriesByPartition[p];
            check(
                t.expectedByPartition[p]==1000,
                "expected partition "+p
            );
            long expectedMissing =
                (p==0 || p==4 || p==8) ? 20 : 0;
            check(
                t.expectedByPartition[p]
                -t.arrivedByPartition[p]
                ==expectedMissing,
                "partition missing "+p
            );
            long replayExtra =
                (p==0 || p==4 || p==8) ? 4
                : (p==2 || p==6 || p==10) ? 8
                : 0;
            check(
                t.deliveriesByPartition[p]
                -t.arrivedByPartition[p] == replayExtra,
                "partition retry "+p
            );
        }
        check(expectedTotal==12000, "all expected");
        check(arrivedTotal==11940, "all arrived");
        check(deliveryTotal==11976, "all receipts");
    }

    // Nearest-rank percentile on per-run durations.
    // With only a few runs this is highly uncertain.
    static long nearestRank(
        long[] sorted, double q
    ) {
        int index = (int)Math.ceil(q*sorted.length)-1;
        return sorted[Math.max(
            0,Math.min(index,sorted.length-1)
        )];
    }

    public static void main(String[] args) {
        int expected = args.length==0
            ? 12000 : Integer.parseInt(args[0]);

        // Hard cap prevents accidental huge toy runs.
        if (expected<=0 || expected>12000000) {
            throw new IllegalArgumentException(
                "Toy run supports 1..12,000,000 expected keys"
            );
        }

        // Correctness must be checked outside timed loop.
        Counts groundTruth = scan(12000);
        assertTwelveThousandFixture(groundTruth);

        for (int warm=0; warm<5; warm++) {
            Counts x = scan(expected);
            observedSink = x.digest();
        }

        long[] durations = new long[11];
        Counts last = null;

        for (int run=0; run<durations.length; run++) {
            long start=System.nanoTime();
            last=scan(expected);
            durations[run]=System.nanoTime()-start;
            observedSink=last.digest();
        }
        Arrays.sort(durations);

        long p50ns=nearestRank(durations,0.50);
        long p95ns=nearestRank(durations,0.95);
        double verifiedEventsPerSecond =
            (double)last.arrived*1000000000.0
            / Math.max(1L,p50ns);

        System.out.printf(
            "expected=%d arrived=%d raw=%d missing=%d "
              + "retries=%d bad=%d failInstances=%d%n",
            last.expected,last.arrived,
            last.rawDeliveries,last.missingExpected(),
            last.retryDeliveries(),last.badLogicalRows,
            last.failInstances
        );
        System.out.printf(
            "in_memory_scan_p50_ms=%.3f "
              + "in_memory_scan_p95_ms=%.3f "
              + "canonical_events_per_second=%.1f%n",
            p50ns/1000000.0,
            p95ns/1000000.0,
            verifiedEventsPerSecond
        );
        // Keep output observable; do not use this
        // as a real ingest/parse/DB/consumer benchmark.
        System.out.println("digest="+observedSink);
    }
}
```

### 12.2. Expected **arithmetic** values, not fixed timings

With `expected = 12,000`:

```text
expected                12000
arrived                 11940
rawDeliveries           11976
missingExpected            60
retryDeliveries            36
customerSqlNull            60
customerBlankNonNull       60
customerMissing           120
hotCustomer              8220
invalidStatus              40
paidPass                 8220
paidFail                   80
paidNA                   3600
paidUnknown                40
late                      150
badLogicalRows            360
failInstances             390
observedAmountVnd      890000
paidAmountVnd          814000
rawAmountVnd           893600
canonicalLogicalBytes 5520384
rawLogicalBytes       5575680
```

**No fixed p50/p95 timings appear here**: runtimes exist only when measured on a specific host and JVM. At 12,000 records, JIT warm-up and OS scheduling noise dominate; never use microbenchmarks directly for warehouse sizing.

### 12.3. Why this Java toy benchmark does not represent production

It performs modulo math and increments counters—it **does not**:

- Parse JSON/Protobuf/Avro bytes, decompress, or allocate strings/objects.
- Run reference joins, query truth tables, or load versioned DQ rule catalogs.
- Read network/storage, write WAL/transactions, or enqueue/commit consumer outputs.
- Maintain high-cardinality hash maps or spill intermediate aggregates.
- Experience stream arrival schedules, concurrency, backpressure, or payload GC pressure.
- Handle persisted retraction/correction state or `P/F/U/N/A/M` result ledgers.

Any printed `canonical_events_per_second` measures **synthetic loop speed** only. It verifies logic and minimal predicate cost—**never** “our `DATA_QUALITY` engine sustains X events/s in production”.

### 12.4. Making benchmarks more realistic

1. Pre-materialize synthetic records with calibrated widths/entropy outside the timed loop when measuring evaluators alone.
2. Split ingestion parsing, validation, reference lookups, aggregation, and persistence into stage timers.
3. Use JMH for Java microbenchmarks with proper warm-up, forks, blackholes, and documented JVM/hardware flags.
4. Run full staging pipelines across representative windows, tenant hot keys, and arrival traces.
5. Capture CPU, allocation rates, GC pauses, memory, I/O, queue waits, and P99 at the proper grain.
6. Verify `P/F/U/N/A/M` and source/consumer reconciliation against independent SQL/Java truth oracles.
7. Retain run manifests and evidence—never publish performance charts without verified correctness.

### 12.5. Compiler, runtime, and numeric precision traps

- Use `System.nanoTime()` solely for intra-process elapsed time, never for business timestamps.
- JVM JIT and dead-code elimination can optimize away fake loops; `volatile` sinks help simple demos but never replace JMH blackholes.
- `long` sums overflow at huge scale; use `Math.addExact`, `BigInteger`, or `BigDecimal` per domain units.
- `double` suffices for throughput display; **never** use `double` for monetary sums.
- `p95` across 11 runs picks nearly the max element via nearest-rank and carries huge uncertainty; gather sufficient runs for tail metrics.
- `n % ...` patterns create artificial correlations and low branch cost—far lighter than JSON/regex/reference lookups.

## 13. Measuring workloads with skew, width, and join fanout

### 13.1. A hot key decouples cost from row count

In the fixture, `C-HOT` appears in `8,220 / 11,940` canonical events (~**68.84%**). If a pipeline hash-partitions by `customer_id`, one worker shoulders most traffic while others sit idle. Benchmarks reporting total rows/s without **per-worker throughput, queue backlog, CPU, and watermark lag** miss the bottleneck.

```sql
SELECT
    customer_id,
    COUNT(*) AS n,
    SUM(amount_vnd) AS observed_amount_vnd
FROM dq_scale.canonical_events
WHERE batch_id='B20261210'
GROUP BY customer_id
ORDER BY n DESC
LIMIT 10;
```

Use this profiling query to spot skew. Because it builds hash-aggregate state across keys, measure its memory/plan too—never run unbounded high-cardinality scans repeatedly on billion-row tables without quotas.

### 13.2. Duplicate reference rows on a hot key multiply output

Suppose a reference snapshot lacks uniqueness at the target business effective time:

```sql
WITH reference_candidates (
    customer_id,ref_row_id
) AS (
    VALUES
      ('C-HOT'::text,'R1'::text),
      ('C-HOT'::text,'R2'::text)
)
SELECT
    COUNT(*) AS joined_rows,
    COUNT(DISTINCT (
        c.tenant_id,c.source_system,
        c.batch_id,c.event_id
    )) AS unique_source_events
FROM dq_scale.canonical_events AS c
LEFT JOIN reference_candidates AS r
  ON r.customer_id=c.customer_id
WHERE c.batch_id='B20261210';
```

Expect **20,160 joined rows** while **distinct source logical events remains 11,940**: the hot key's 8,220 events doubled, adding **8,220** extra rows. This is **synthetic fanout from duplicate references**—never claim 20,160 business events or double producer output.

In SCD2/historical references, two rows for one ID can legitimately cover **disjoint effective intervals**. Production queries must join on `tenant, key, valid_from <= event_at < valid_to` alongside source/reference snapshots and readiness proofs; overlapping active intervals signal a consistency defect—never mask fanout lazily with `DISTINCT` after the join.

### 13.3. Evaluate join cost and correctness together

With a 1-million-row reference dimension and a hot join key, hash joins can:

- Consume large memory and spill.
- Multiply row counts prior to aggregation.
- Corrupt counts and sums while finishing fast or slow depending on the plan.
- Create severe CPU skew on one shard.
- Trigger duplicate consumer effects absent strict aggregation guards.

Benchmarks need two paired checks:

```text
EXPLAIN actual join rows vs estimated join rows
AND
unique source logical keys before join
  == expected join output grain after business constraints
```

A “fast optimized join” achieved by dropping effective-time predicates can still **corrupt data**. Reject any speedup that regresses accuracy, consistency, or uniqueness.

### 13.4. Width distribution and entropy change I/O behavior

The fixture uses three text widths (`256`, `4,096`, `32,768` bytes). Yet all rows repeat `'X'`, making TOAST/compression completely unlike production JSON. To test I/O realistically:

1. Measure serialized byte p50/p95/p99 per source/schema/tenant alongside entropy and compression ratios.
2. Generate synthetic payloads matching **shape, width, and entropy** without real PII.
3. Record `pg_total_relation_size`, TOAST/index sizes, and actual `Buffers`/read bytes.
4. Project/parse the exact columns touched by benchmarked rules—JSON parsing rules must actually parse payload strings.
5. Test schema evolutions increasing nested fields and nullable arrays.

Running `SELECT COUNT(*)` without touching `payload_text` finishes fast **without exercising JSON parsing**. Never claim “benchmarked 32 KiB payloads” simply because wide columns sat unread on disk.

### 13.5. Indexing strategies carry write overhead

Composite indexes on `(tenant, source, batch, event, revision)` speed canonicalization and selective slices, yet piling on per-rule indexes:

- Slows ingestion inserts and updates.
- Increases WAL volume and replication lag.
- Amplifies table bloat and `VACUUM` load.
- Displaces hot data pages in buffer cache with index pages.

One sequential batch scan can outperform millions of random probes. Compare `Seq Scan`, `Bitmap`/`Index Scan`, and materialized canonical snapshots at realistic scale measuring **total write + read** cost, not one isolated `SELECT`. Prune partitions by business key while ensuring expected manifests and late windows remain covered.

### 13.6. Isolate the load generator when needed

When one machine generates JSON, inserts into DB, and runs DQ queries simultaneously, generator CPU starves the engine and fakes “slow DQ”. Track separately:

```text
producer/synthetic generator CPU and achieved output rate
broker/ingest queue throughput and backlog
database CPU/read/write/temp/lock pressure
DQ worker CPU/heap/GC and rule latency
consumer apply/checkpoint latency
```

Trying to push 50k events/s while the generator maxes out at 20k/s exposes a **generator bottleneck**, not 50k/s DQ capacity. Record **actual offered rate**, accepted rate, verified service rate, and source-to-consumer completeness separately.

## 14. Batch, stream, corrections, and incidents: time belongs in realistic loads

### 14.1. Manifest- and deadline-driven batches

A valid batch benchmark starts from **expected windows**, not arrived files alone:

```text
expected partition P0 ... PN, sealed version M
 -> arrived files/keys/deliveries/revisions
 -> data profiling and DQ rule instances
 -> confirmed source missing vs not-yet-sealed
 -> verified/provisional metric snapshots
 -> consumer application and business deadline
```

When an expected partition never arrives, the job can “finish in 2 seconds” simply because nothing arrived to scan—that is not meeting a 100%-source SLA. On the fixture, 60/12,000 keys are absent; honest telemetry reports **99.5% arrival coverage**, never 100% PASS simply because 11,940 arrived rows checked quickly.

### 14.2. Streams need arrival curves, not static row sets

Two runs with identical 1 million rows, statuses, and amounts behave completely differently across arrival shapes:

```text
Scenario STEADY:
  1,000,000 events spaced evenly over 10 minutes

Scenario BURST:
  1,000,000 events arrive within 20 seconds
  followed by silence
```

A stateful DQ engine sees totally different buffer depths, watermarks, rate limits, backpressure, and checkpoints. Replay anonymized arrival traces, record achieved offered rates, and distinguish **input lag** from **processing lag**.

### 14.3. Bursts require measured recovery times

Never stop the benchmark stopwatch the moment queues peak. Measure:

1. Pre-burst baseline latency and throughput.
2. Queue backlog peak during the burst, drops, and retry counts.
3. Peak memory, WAL, disk, temp spill, and CPU saturation.
4. Time from burst end until queues drain completely.
5. Source completeness and rule-result coverage at cutoff.
6. Consumer applied-version lag once DQ finishes draining.
7. Historical deadline breaches even after late reprocessing completes cleanly.

Reporting “processed 1 million rows” while dropping 5,000 events unmentioned invalidates the benchmark.

### 14.4. At-least-once retries vs exactly-once business effects

Duplicate raw deliveries naturally arise under broker retries. Business metrics track logical events and revisions, never `delivery_id`. Stress test:

```text
Step 1: source emits O000250 revision 1
Step 2: consumer applies business effect and commits
Step 3: ACK is lost
Step 4: broker replays same source event
Step 5: consumer must not apply same effect twice
```

Keying consumer idempotency on `delivery_id` lets `O000250`'s two delivery IDs double-apply business effects. Use stable `(tenant, source, event_id, revision, effect_type)` keys backed by transactional outbox/inbox tables and correction logic. **Never promise exactly-once network delivery; enforce exactly-once business effects** per contract.

### 14.5. Late corrections are not brand-new events

Suppose a `PAID` event initially carrying `-100` receives an authoritative correction to `+100` in revision 2:

```text
old current contribution:
  observed amount -100, paid_amount FAIL +1

new current contribution:
  observed amount +100, paid_amount PASS +1

required metric delta:
  observed amount +200
  paid amount +200
  paid FAIL -1
  paid PASS +1
  logical event count unchanged
```

If a streaming accumulator adds revision 2 without retracting the old state, `COUNT` and `SUM` break. Append-only ledgers may require compensating reversal entries rather than mutations; benchmarks must include retraction/rebuild cost and provenance overhead.

### 14.6. Watermarks do not replace manifests

Watermarks track event-time progression per lateness policy—they never prove all expected events arrived from upstream. If an entire partition failed to send, surviving partitions still advance the watermark past cutoff. Maintain **independent expected manifests/keyspaces, rule inventories, and consumer checkpoints**.

### 14.7. Test unready references and evaluator timeouts

Happy-path `P/F` workloads run far lighter than workloads experiencing:

- 10% of records waiting on reference CDC.
- Lookup keys failing because snapshots aren't sealed yet.
- Rule timeouts and partial result collection.
- Valid `N/A` business exceptions.
- Reference backfills forcing bulk re-evaluation of `U` results.
- Multiple source versions and out-of-order corrections.

**The 10% figure above is an illustrative stress setup**, not real prevalence. Benchmarks must account reference `U`, worker `MISSING_RESULT`, and true `FAIL` independently. Queueing/retry branches reduce apparent throughput yet reflect reality honestly.

### 14.8. Never rewrite historical latency after backfill

Backfilling late events recovers current completeness to 100%, yet the historical timeliness breach remains a fact. Recovery benchmarks must preserve:

```text
on_time_at_original_cutoff
late_arrived_after_cutoff
source_current_completeness
rule_re_evaluation_coverage
consumer_current_generation_applied
time_to_end_to_end_recovery
```

Never overwrite `event_at` or `first_detected_at` on backfill to make P99/SLAs look clean. Emit versioned metric revisions documenting reasoned state updates.

## 15. Benchmarks must check quality across six dimensions and checker health

### 15.1. Six dimensions and mandatory evidence

| `DATA_QUALITY` dimension | Checks in representative workload | Evidence that must not be missing |
| --- | --- | --- |
| **Completeness** | Expected source keys/partitions; missing required fields. | Verified manifest, applicability, cutoff. |
| **Validity** | Status domain, conditional amounts, data types/ranges. | Rule catalog/version, valid exceptions. |
| **Accuracy** | Match against independent billing truth at same event/version. | Truth provenance, currency/rounding policies. |
| **Consistency** | Cross-layer value agreement; source/consumer applied versions. | Source snapshot, reference as-of, consumer checkpoints. |
| **Uniqueness** | Canonical logical keys; zero duplicate business effects. | Delivery/revision semantics, idempotency ledgers. |
| **Timeliness** | First-arrival lag, expected window cutoffs, consumer recovery. | Event-time integrity, source due time, `applied_at`. |

This lesson's fixture includes **oracles only for source arrival, four row rules, and amount arithmetic**. It **omits** independent billing truth, reference registries, and consumer ACKs—so you cannot claim all six dimensions passed verification from the fixture alone. State that boundary clearly in every report.

### 15.2. Outcomes `P/F/U/N/A` and execution states `MISSING`/`STALE`

```text
Quality outcomes:
  PASS
  FAIL
  INSUFFICIENT_DATA  (U)
  NOT_APPLICABLE with proof (N/A)

Collection/execution states:
  SUCCEEDED
  MISSING_RESULT
  STALE_RESULT / VERSION_MISMATCH
  FAILED_EXECUTION / TIMEOUT
```

When peak load causes a worker timeout on a required rule:

- **Never** flip unassessed records automatically to data `FAIL`.
- **Never** treat `COUNT(FAIL) = 0` as 100% pass.
- Compare expected instances vs trusted collected verdicts to expose coverage gaps.
- Trigger monitoring incidents per policy and hold critical publication gates.
- A benchmark run can succeed at **exposing measurement saturation** while failing the product quality SLO.

### 15.3. Separate correctness oracle checks from performance scoring

An **acceptance gate** checklist:

| Gate | Passes when | Fails / unknown when |
| --- | --- | --- |
| Scope | Expected manifest reconciles two-way with canonical keys. | Missing/unexpected keys go unaccounted. |
| Rule semantics | `P/F/U/N/A` match rule versions on truth fixtures. | Wrong applicability, `NULL`/blanks leak, false `PASS`. |
| Runtime coverage | Every expected rule instance has a trusted verdict or explicit missing status. | Worker drops results while dashboards stay green. |
| Uniqueness | Retries and revisions never double business effects. | Replay like `D12` inflates sums or counts. |
| Timing | Timeliness tracks first arrival, cutoffs, and historical breaches. | Backfills rewrite event times or erase breaches. |
| Output | Metric numerators/denominators/versions and consumer scopes match. | Mixed generations on dashboards; stale consumers. |
| Performance | Latency, throughput, and cost meet SLOs under representative/peak loads. | Timeouts, spills, or tails exceed approved deadlines. |

A run recording a data-completeness `FAIL` of 60 missing events **still scores as a valid DQ benchmark** if it reports that failure accurately and gates publication per policy. Never massage test inputs until everything passes before measuring performance—benchmarks prove engines **detect defects accurately** under load.

### 15.4. Fixture invariant checks

```text
expected = 12000
arrived = 11940
missing_expected = 60
raw = 11976
extra_delivery = 36

customer_P + customer_F = 11820 + 120 = 11940
status_P + status_F = 11900 + 40 = 11940
paid_amount_P + F + N + U
  = 8220 + 80 + 3600 + 40 = 11940
timeliness_on_time + late
  = 11790 + 150 = 11940

distinct_bad = 360
rule_fail_instances = 390
observed_amount = 890000 VND
observed_PAID_amount = 814000 VND
```

These arithmetic invariants catch row fanout and grain bugs. Yet they are **necessary arithmetic checks**, insufficient by themselves to prove independent data accuracy or causal correctness—self-consistent buggy rules still add up, so always pair them with negative fixtures, independent truth, and contract audits.

### 15.5. Measure completeness against expectations, never arrivals alone

Queries reading only canonical events “see” 11,940 rows and cannot notice 60 absent events. Reporting `arrived = 11,940, all_checked = 11,940` as 100% completeness commits a denominator bug. Anchor on the expected manifest:

\[
\mathrm{arrival\_coverage}=\frac{11,940}{12,000}=0.995.
\]

Conditional rules compute `PASS` share strictly over **applicable trusted decisions**, never raw deliveries. When a source is not yet sealed, mark source completeness `U`/provisional rather than artificially forcing 60 `FAIL`s.

### 15.6. False positives and false negatives in benchmarks

Catching 120 missing customers via a predicate does not establish 100% production precision or recall. Measure detector accuracy by:

1. Maintaining independently labeled ground truth over the exact same source and rule versions.
2. Counting `TP/FP/FN/TN` at **correct grain and applicability**, isolating `U/N/A/M`.
3. Covering edge cases: business exceptions, Unicode whitespace, formatting variants.
4. Measuring across representative source mixes or using proper stratified weights.
5. Disclosing sample size, confidence, and unlabeled regions—never reporting prevalence from stress-injected samples.

Accurate **performance profiling** likewise hinges on exercising exception-heavy code paths; benchmarks skipping error branches understate true production cost when diagnosing noisy streams.

## 16. Designing auditable benchmark experiments

### 16.1. Complete experiment card

Prior to running, document:

```yaml
experiment_id: "DQ-PERF-EXP-001"
service_name: "DATA_QUALITY"
objective: "Compare repeated rule queries vs combined aggregation"
workload_profile_id: "profile-to-be-verified"
dataset:
  fixture: "dq_scale / B20261210"
  expected_manifest: "MANIFEST-B20261210-V1"
  source_snapshot: "canonical revision-1"
  dataset_checksum: "to-be-calculated"
  expected_keys: 12000
  expected_arrived: 11940
  expected_raw_deliveries: 11976
  privacy_class: "SYNTHETIC"
semantics:
  rule_set_version: "dq-fixture-rules-v1"
  source_event_key: "tenant,source,batch,event_id"
  manifest_verified: true
  reference_truth_ready: "not included in fixture"
execution:
  database_version: "record at run"
  hardware_and_storage: "record at run"
  indexes_and_stats: "record at run"
  cache_regime: "WARM/COLD explicitly recorded"
  concurrent_jobs: "record at run"
  warmup_runs: 3
  measured_runs: 20
  test_order: "balanced A/B with fixed seed"
acceptance:
  require_exact_metric_oracle: true
  require_expected_source_coverage_accounting: true
  require_run_timeout_accounting: true
  require_no_unexplained_duplicate_business_effects: true
measurements:
  - "query execution p50/p95"
  - "shared buffers read/hit, temp spill"
  - "CPU, memory, rows/s, bytes/s"
  - "end-to-end metric run seal latency"
  - "DQ rule result coverage and consumer apply lag"
```

`to-be-recorded` fields and the warm-up/20-run counts represent an **illustrative test plan**, not executed logs. Size run counts and cache protocols to variance, resource budgets, and target tail precision—never populate `"measured"` fields before running.

### 16.2. Compare identical inputs in balanced order

An experiment contrasting two candidates:

```text
Candidate A: multiple individual COUNT/SUM queries
Candidate B: one conditional aggregate with FILTER

For every round:
  use the same immutable source snapshot
  use the same expected manifest and rule catalog
  require identical output counts and evidence coverage
  record elapsed + CPU + I/O + memory/spills
  alternate/randomize A/B order
```

If A runs on cold cache and B on warm cache, `B < A` reflects test order rather than query efficiency. If A reads 11,940 canonical rows while B reads 11,976 raw deliveries, neither outputs nor speeds compare fairly. **Equal correctness scope is mandatory before comparing speed.**

### 16.3. Independent vs controlled variables

| Variable | Fixed during A/B comparisons | When testing sensitivity |
| --- | --- | --- |
| `N` expected/arrived | Identical manifest and snapshot. | Multi-scale sweeps across `N`. |
| Width / entropy | Identical synthetic payload set. | Dedicated width stress profiles. |
| Hot-key share | Identical key distribution. | Skew sensitivity tests. |
| Ingest bursts | Identical replay arrival trace. | Burst/recovery sensitivity runs. |
| Rule mix | Identical rule/regex/reference versions. | Rule-cost sensitivity sweeps. |
| Retries / corrections | Identical event sequence. | Failure-injection scenarios. |
| Hardware / DB config | Identical host, parameters, indexes. | Controlled tuning tests. |
| Concurrency | Identical readers/writers/background load. | Mixed-workload tests. |
| Cache state | Balanced and recorded. | Report cold vs warm separately. |

Never change five variables at once and attribute speedups to a single new index; control confounders and keep evidence.

### 16.4. Illustrative comparison **— not an executed benchmark**

Suppose over one shared snapshot expecting **1,200,000 events** with **1,194,000 canonical arrived**, both methods pass the correctness oracle. Numbers below are **hypothetical training figures to practice reading results**, not real PostgreSQL/Java measurements:

| Measurement | A — separate queries | B — combined query |
| --- | ---: | ---: |
| Arrived canonical rows evaluated | 1,194,000 | 1,194,000 |
| End-to-end calculation wall time | 120 s | 90 s |
| P95 query/metric-run latency | 140 s | 110 s |
| Temp spill | 4 GiB | 5 GiB |
| Expected/source coverage | 99.5% | 99.5% |
| Output correctness oracle | `PASS` | `PASS` |

Compute:

\[
\mathrm{speedup}=120/90=1.333\ldots
\]

\[
\mathrm{throughput_A}=1,194,000/120=9,950\ \text{events/s}.
\]

\[
\mathrm{throughput_B}=1,194,000/90
\approx 13,266.7\ \text{events/s}.
\]

B cuts wall time by 25% in this **hypothetical case**, yet spills more temp bytes. Under shared-disk contention at peak hours, extra spills can slow neighbors or degrade P99—validate under mixed concurrency. Meanwhile, 99.5% source coverage is **accurately measured** yet **FAILs source completeness** under a 100% policy; never release data as `PASS` purely on arithmetic benchmark accuracy.

### 16.5. Never infer global P95 from group P95s

Given separate P95 latencies for hot and cold tenants, `AVG(P95_hot, P95_cold)` is not the system-wide P95. Compute global percentiles directly over combined **event/run observations** or merge error-bounded quantile sketches—summary percentiles per group alone cannot reconstruct exact global quantiles.

### 16.6. Disclose confidence and uncertainty

`p50(B) < p50(A)` across two runs could be pure noise. Collect sufficient runs, use paired comparisons on matched snapshots, and report distributions and valid CIs. Avoid naive bootstrapping over time-series latency observations that exhibit burst autocorrelation without block/window resampling respecting temporal dependence.

### 16.7. Capacity pass/fail gates need more than one metric

Governance criteria often span:

```text
Correctness:
  every expected source window accounted
  trusted mandatory rule decisions or explicit U/MISSING
  zero unreviewed source-version conflicts
  no duplicate business effects
  metric snapshot versions consistent

Performance:
  median and tail end-to-end latency within approved SLO
  peak burst queue drains before business deadline
  CPU/RAM/temp/WAL/network within resource budget
  throughput stable under concurrent writers and consumers
  no unbounded retry/quarantine/backfill growth

Evidence:
  dataset profile/seed and resource context stored
  comparisons run on equivalent snapshots
  run counts, timeouts and variance disclosed
  source/consumer as-of and reviewer recorded
```

Actual thresholds require **business and operations owner sign-off** grounded in peak traces and business deadlines—never copy arbitrary defaults like `P99 < 200ms` or `CPU < 70%` blindly onto every `DATA_QUALITY` service.

### 16.8. Unit-normalized cost accounting and limits

Useful cost metrics:

```text
CPU-seconds / 1M verified logical events
read bytes / 1M canonical records
temporary spill bytes / run
memory peak / partition and by hot-key share
network ingress bytes / raw delivery
checkpoint and outbox size / metric generation
cost per 1M evaluated mandatory rule instances
reprocessing cost per corrected business window
consumer recovery lag and completeness
```

Normalize by **verified logical events** only under known grain and source coverage, alongside **raw deliveries** for ingest cost and **expected logical events** for planning. Evaluating 100 rules/row differs completely in CPU from 2 rules/row; normalize per `rule-instance` for fair comparison.

## 17. Runbook: measuring, verifying, deciding, and monitoring post-optimization

### 17.1. Phase A — Build an evidence-backed workload baseline

1. Pin sources, tenants, data products, business windows, grain, and event/revision semantics.
2. Gather verified source manifests and source/consumer coverage histories.
3. Profile volume, widths, tenant/partition skew, key hotspots, lateness, retries, and corrections over time.
4. Record producer schemas, rule/reference catalog versions, and business calendars.
5. Select median, high, peak, recovery, and rare-cohort windows with population weights where estimating totals.
6. Audit profiler coverage, missing instruments, and privacy/retention/ACL controls.
7. Freeze a versioned, reviewer-approved workload fingerprint.

**Deliverable:** a trusted multi-dimensional workload profile rather than “10 million rows”.

### 17.2. Phase B — Generate data and validate against oracles

1. Seed the tiny deterministic fixture pinning seeds, generator versions, and expected manifests.
2. Generate scaled datasets matching calibrated joint distributions and arrival traces.
3. Inject mandatory defect families: missing sources, `NULL`/blanks, invalid statuses, replay duplicates, late arrivals, corrections, reference `U`, and worker measurement gaps within scope.
4. Reconcile expected keys two-way and canonicalize to one authoritative revision.
5. Validate post-generation distributions, widths, entropy, and hot-key shares against target profiles.
6. Record dataset digests, physical disk sizes, and evidence provenance.
7. Fix generator/profile mismatches immediately—**never benchmark on invalid inputs**.

**Deliverable:** reproducible synthetic/governed datasets faithful on both clean and defect paths.

### 17.3. Phase C — Run controlled baseline vs candidate benchmarks

1. Seed datasets before starting timers unless measuring end-to-end ingestion including load.
2. Pin source/rule/reference snapshots and expected output inventories.
3. Run planned warm-up/cold-cache schedules across balanced multi-round orders.
4. Capture SQL plans/`BUFFERS`/spills, JVM CPU/heap/GC, queue waits, per-worker skew, and verified throughput.
5. Exercise median, high-volume, burst, replay, reference-degraded, and concurrent mixed loads.
6. Include timeouts, cancellations, missing metrics, and retries/drops—never strip them out.
7. Reconcile outputs against truth oracles right after every run.

**Deliverable:** raw telemetry paired with provenance, error rates, and uncertainty bounds.

### 17.4. Phase D — Optimization decision gate

For every candidate:

- **Correctness regression** → reject/fix and re-test regardless of speedups.
- Correct yet slow → isolate stage/plan bottlenecks.
- High throughput yet overdue P99 or queue recovery → inspect queueing, skew, spills, and concurrency.
- Passing both → evaluate index/refresh/WAL/storage overhead and rollout risk.
- Missing source/measurement evidence → `INCONCLUSIVE`; assign owner and re-verify—never auto-`PASS`.

Promote to production only under formal approvals, canary/shadow plans, and verified rollbacks—never ship solely from laptop runs.

### 17.5. Phase E — Canary/shadow and release verification

1. Run candidates in shadow against real snapshots/traffic replays without duplicating business effects.
2. Diff baseline vs candidate on source keys, DQ verdicts, `U`/`MISSING` coverage, and metric snapshots.
3. Track P95/P99, verified throughput, and queue drain under real concurrency.
4. Scope canaries by tenant/window with expected manifests and consumer checks.
5. Promote metric generations only after expected outputs and consumer version ACKs match.
6. On mismatches or hard-gate triggers, roll back/`HOLD` while preserving forensic logs.
7. After corrections/backfills, verify historical SLAs separately from current-state accuracy.

### 17.6. Phase F — Long-term monitoring to prevent silent degradation with scale

Monitor continuously:

```text
expected source windows vs arrived partitions
raw deliveries per authoritative event/revision
processor queue input rate vs verified service rate
peak CPU / memory / temporary spill / GC
hot tenant/key share and worst worker backlog
event-to-first-arrival P50/P95/P99
source-to-metric seal and consumer apply P95/P99
mandatory rule expected-vs-actual coverage
reference readiness U, rule MISSING/STALE
late corrections/retractions pending
source schema/payload width/drift distribution
metric revision/canary reconciliation failures
```

Critically, keep an **independent monitor heartbeat**: if the telemetry collector dies, speed and error charts flatten or drop to zero. Alert from expected run/metric inventories whenever collectors go silent rather than trusting collector-driven dashboards alone.

### 17.7. Sample benchmark report template

```yaml
benchmark_report:
  service: "DATA_QUALITY"
  title: "Realistic-volume performance with DQ correctness"
  benchmark_status: "EXAMPLE_NOT_EXECUTED"
  workload:
    profile_id: "profile-to-be-verified"
    fixture_id: "dq-scale-B20261210-v1"
    expected_keys: 12000
    canonical_keys: 11940
    raw_deliveries: 11976
    source_missing_keys: 60
    replay_extra_deliveries: 36
    max_hot_customer_events: 8220
    late_events: 150
  correctness_oracle:
    customer_missing: 120
    invalid_status: 40
    paid_amount_invalid: 80
    distinct_bad_events: 360
    rule_fail_instances: 390
    observed_amount_vnd: 890000
    observed_paid_amount_vnd: 814000
  performance_measurements:
    sql_p50_ms: null
    sql_p95_ms: null
    end_to_end_p99_ms: null
    cpu_seconds_per_million_events: null
    temp_spill_bytes: null
    verified_service_rate_per_second: null
  missing_evidence:
    - "No production representative workload profile attached"
    - "No runtime measurements executed in this lesson"
    - "No independent financial truth/consumer checkpoint"
  next_step:
    owner: "DQ performance owner"
    action: "Calibrate, run controlled benchmark, verify oracle"
```

All performance fields stay `null` because this lesson authors methodology and fixtures **without executing live benchmarks**. Keeping unmeasured metrics `null` is far more honest than filling in handsome fake P99 numbers.

## 18. Anti-patterns to catch before trusting benchmark claims

### 18.1. Flaws in data representativeness

| Anti-pattern | Why it breaks benchmarks | Fix |
| --- | --- | --- |
| “One million rows is representative.” | Ignores skew, width, bursts, rule mix, corrections. | Use a multi-dimensional workload fingerprint. |
| Generating uniformly distributed IDs. | Hides hot keys/tenants, masking join/state skew. | Preserve top-N shares and joint distributions. |
| Sampling 1% from received rows only. | Missing sources have zero rows to sample. | Sample against verified expected manifests. |
| Modulo periodic ID sampling. | Aliases with partitions, missingness, or retry patterns. | Use hash sampling/stratification and bias tests. |
| Unweighted equal sampling across hot/cold tenants. | Overweights small or rare tenants. | Weight estimates by population/selection probabilities. |
| Oversampling defects for stress and reporting as prevalence. | Injected rates do not reflect production incidence. | Separate stress figures from representative prevalence. |
| Copying raw production PII into dev. | Privacy and security violation. | Use governed synthetic/profile-driven generators. |
| Assuming `repeat('X')` represents storage scale. | Compresses/TOASTs differently from diverse JSON. | Match both logical widths and real entropy/I/O. |
| Matching only marginal status/width rates. | Loses joint `peak tenant × wide payload` correlations. | Validate joint distributions and hotspot couplings. |
| Picking one quiet week as “typical all year”. | Misses peaks, backfills, schema migrations. | Span normal, peak, recovery, and calendar cohorts. |
| Ignoring rare cohorts due to tiny counts. | Skips worst-case CPU and lookup failures. | Stress rare cohorts explicitly with separate weights. |
| Setting expected = 0 when zero rows arrive. | Shows 100% green when upstream sources die. | Anchor expectations in independent manifests/schedules. |

### 18.2. Flaws in `DATA_QUALITY` measurement

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Counting `COUNT(raw_deliveries)` as business events. | Replays inflate denominators and numerators. | Use canonical logical keys + version semantics. |
| Treating `COUNT(FAIL) = 0` as clean data. | Masks worker timeouts and missing verdicts. | Audit expected vs actual decision inventories. |
| Failing to distinguish SQL `NULL` and blank strings. | Misses required-field violations. | Standardize normalization rules and conformance tests. |
| Marking `status=UNKNOWN` as `PAID` amount `N/A`. | Hides unverified applicability. | Emit `U` on dependent rules and fail status separately. |
| Treating positive `PAID` amount as accuracy proof. | Can disagree with real invoices. | Reconcile against independent truth and versions. |
| Deleting duplicate raw keys as business duplicates. | Destroys valid revisions or distinct events. | Enforce `(tenant, source, event, revision, effect)` contracts. |
| Joining references on bare customer ID. | SCD2/tenant fanout corrupts counts and sums. | Enforce as-of effective intervals and uniqueness checks. |
| Ignoring 60 missing keys when scanning canonical views. | Inflates source completeness to 100%. | Run manifest-driven anti-joins. |
| Summing 390 rule failures as 390 bad records. | Double-counts the 30 overlapping rows. | Combine predicates with `OR` per logical event. |
| Adding `COUNT(DISTINCT)` across partitions. | Double-counts shared customers across partitions. | Union exact sets or merge compatible sketches cleanly. |
| Averaging two P99s. | Produces a meaningless non-percentile number. | Combine raw observations or valid quantile sketches. |
| Marking backfilled late events `PASS` retroactively. | Erases historical SLA breaches. | Keep first arrival immutable; track metric revisions. |
| Treating unknown source truth as 0 financial loss. | Hides unassessed exposure. | Report confirmed, estimated, and unknown tiers separately. |
| Substituting mean latency for P99. | Hides tails and slow recovery windows. | Measure grain-exact percentiles (`event/batch/run`). |

### 18.3. Flaws in performance engineering and methodology

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Timing `generate_series` inside DQ queries. | Measures data generation rather than validation. | Pre-seed data; isolate ingest/query/end-to-end timings. |
| Single-shot SQL timing. | Noise from cold caches, JIT, OS scheduling. | Warm up, run balanced repetitions, disclose regime. |
| Candidate reads fewer rows or skips rules vs baseline. | “Fast” by skipping required work. | Match exact output/coverage oracles first. |
| Omitting PostgreSQL versions, settings, and indexes. | Plans become irreproducible. | Record full experiment manifests. |
| Forcing indexes or CTE materializations blindly. | Can hurt plans and inflate spills. | Drive tuning from `EXPLAIN` and real workloads. |
| Measuring SQL runtime without queue/consumer lag. | Blind to end-to-end business deadline compliance. | Instrument end-to-end stage timers. |
| Computing throughput using 12,000 expected / seconds. | Credits 60 missing unarrived keys as processed. | Measure arrived/verified per stage alongside coverage. |
| Excluding timeouts from P99. | Survivorship bias paints overly rosy tails. | Publish timeout, censored, and error rates openly. |
| Running A cold and B warm. | Unfair comparison favoring B. | Alternate/randomize A/B order and pin cache states. |
| Trusting P95 from 5 runs. | Tiny sample ruins tail confidence. | Run larger sample counts and report uncertainty. |
| Sharing one host for load generator and DB. | Resource contention blurs bottlenecks. | Isolate and instrument each host/component separately. |
| Aiming for 50k events/s while generator caps at 20k/s. | Never actually stressed DQ at target rate. | Track offered, accepted, and verified service rates separately. |
| Skipping reference cardinality/fanout checks. | Fast queries emit silently doubled counts/sums. | Validate key uniqueness and grain constraints. |
| Indexing every single rule predicate. | Write amplification and table bloat. | Benchmark full pipeline read + write impact. |
| Treating a Java modulo toy loop as cluster SLA proof. | Ignores I/O, parsing, network, and DB contention. | Separate JMH microbenchmarks from staging E2E runs. |
| “One SQL `SELECT` = one disk pass.” | Views, dedup, joins, and spills add extra scans. | Check `EXPLAIN`/`BUFFERS` reality. |
| Silencing alarms so benchmarks appear green. | Fast runs with zero operational safety. | Monitor expected metrics and collector heartbeats. |

### 18.4. Architectural choice when combining rules into one query slows down

Folding every check into one giant `SELECT` isn't always optimal. A staged alternative separates:

1. **Stage 1:** Canonicalize sources/revisions while retaining conflict and manifest evidence.
2. **Stage 2:** Compute shared cheap flags and additive aggregates in one logical scan.
3. **Stage 3:** Run heavy regex, reference, or accuracy checks sharded/asynchronously with timeout accounting.
4. **Stage 4:** Join trusted decisions to the expected rule catalog to compute `P/F/U/N/A/M`.
5. **Stage 5:** Seal versioned metrics, reconcile sources/consumers, and publish.

Offloading Stage 3 trims critical paths and increases parallelism yet introduces snapshot-skew risks—pin versions, inventories, and atomic publishing carefully. **Fast designs count only when outputs still reconcile end-to-end.**

### 18.5. Questions to ask anyone claiming “we optimized it”

- Does the benchmark match production **shape, width, skew, and bursts**, backed by empirical telemetry?
- Are expected manifests complete, and were missing sources included in the test?
- How many raw deliveries, canonical events, and consumer effects occurred?
- What were exact `P/F/U/N/A/MISSING` counts—did rule coverage drop?
- Were baseline and candidate pinned to identical source, rule, and reference snapshots?
- Were peak concurrency, index write overhead, temp spills, P99, and burst recovery measured?
- How many runs executed, with cache state, JIT warm-up, and timeouts documented?
- Across corrections and replays, did metrics and consumers stay idempotent?
- Do P99 and cost claims carry error bars, explicit units, sample counts, and workload profiles?
- Does independent accuracy truth exist, and did the owner sign off residual risk?

If core questions lack answers, mark the claim **`BENCHMARK_INCONCLUSIVE`** and demand real evidence instead of trusting an isolated millisecond figure.

## 19. Worked Practice Exercises

### Exercise 1 — What makes a workload representative?

A DQ team tests 1 million uniform random rows: 100% valid customer IDs, zero retries, fixed 256-byte rows, even arrival rate across the hour. Production exhibits a hot tenant, dozens of JSON variants, 2% oversized payloads, bursty arrivals, and laggy references.

**Answer:** Despite hitting 1 million rows, the dataset is **unrepresentative**. Capture empirical tenant/partition shares, payload width/entropy distributions, burst curves, `NULL`/invalid/retry/correction rates, reference readiness, and concurrency. Separate representative runs from stress fault-injection tests, and never clone raw PII just to preserve distributions.

### Exercise 2 — Expected, arrived, and raw deliveries

The fixture has 12,000 expected keys omitting `n % 200 == 0`; arrived events with `n % 250 == 0` replay once.

**Answer:** 60 missing, 11,940 arrived canonical, 48 replay candidates minus 12 absent keys (`n % 1,000 == 0`) = 36 extra deliveries; raw total = 11,976. **Never** report `11,976 / 12,000` as coverage because the numerator double-counts retries.

### Exercise 3 — Per-partition missing and replay distribution

Business partitions are `p(n mod 12)`. Missing occurs when `n mod 200 == 0`; retries occur when `n mod 250 == 0` on arrived rows.

**Answer:** `p0`, `p4`, `p8` each have 20 missing and 4 replays (expected 1,000 → arrived 980, raw 984); `p2`, `p6`, `p10` each have 8 replays and 0 missing (arrived 1,000, raw 1,008); all others have 0 missing and 0 retries. Totals sum cleanly to 60 missing and 36 extra deliveries.

### Exercise 4 — `NULL`, blanks, and a hot key

Customer misses when `n mod 100 == 1` (`NULL` if `n mod 200 == 1`, blank if `n mod 200 == 101`). Other rows with `n mod 10` in `0..6` carry `C-HOT`.

**Answer:** 120 customer missing among arrived (60 `NULL`, 60 blank); `C-HOT` appears on 8,220 / 11,940 canonical events (**≈ 68.84%**). Hot keys skew grouping and lookups without automatically breaking reference correctness—verify join uniqueness and as-of intervals explicitly.

### Exercise 5 — Invalid statuses and `PAID` applicability

`status = 'UNKNOWN_CODE'` at `n mod 300 == 2`; negative amount `-100` at `n mod 150 == 3`; remaining statuses map by `n mod 10`.

**Answer:** `status_invalid = 40`; `PAID_AMOUNT_POSITIVE` over arrived produces **`P = 8,220`, `F = 80`, `N/A = 3,600`, `U = 40`** (`8,220 + 80 + 3,600 + 40 = 11,940`). `PAID` pass rate among applicable rows is `8,220 / 8,300 ≈ 99.0361%`. Never convert `U` to `N/A` when status is unknown.

### Exercise 6 — Distinguishing rule failures vs distinct bad records

Counts show 120 customer missing, 40 invalid status, 80 invalid `PAID` amount, and 150 late arrivals; 30 records are both missing customer and late.

**Answer:** Total rule `FAIL` instances = `120 + 40 + 80 + 150 = 390`, whereas distinct bad logical events = `390 − 30 = 360` (other rule pairs don't overlap in the fixture). Combine flags with `OR` per logical key before counting distinct defective records.

### Exercise 7 — Observed total amount vs `PAID` amount

Default amount is 100, except `-100` (`n % 150 == 3`), `-40` (`n % 10 == 9`), `0` (`n % 10 == 8`), excluding missing sources (`n % 200 == 0`) and tagging invalid status (`n % 300 == 2`).

**Answer:** Canonical observed `SUM = 890,000 VND`; `PAID`-only `SUM = 814,000 VND`. Raw delivery sum adding 36 replays (`+3,600`) reaches **893,600 VND** yet does not represent canonical revenue. Positive `PAID` amounts ≠ financial accuracy; verify against independent billing truth.

### Exercise 8 — Tail latency invisible to P95

Across 11,940 canonical events, 150 experience 30-minute lag while all others take 2 seconds.

**Answer:** `P50 = 2s`, `P95 = 2s`, `P99 = 1,800s` under standard percentile definitions because the slow tail exceeds 1% (`150 / 11,940 ≈ 1.256%`). Under a 15-minute timeliness SLO, 150 events breached while P95 alone stayed oblivious.

### Exercise 9 — Missing records have zero rows for predicate checks

A canonical view shows 11,940 rows and every row ran all predicates. A dashboard reports “100% quality evaluated”.

**Answer:** That holds strictly over the **arrived canonical scope**, not expected source scope. Given verified manifest 12,000 with 60 absent, source completeness is **99.5%**. Production must further reconcile expected rule instances against trusted worker verdicts—SQL view expressions do not prove pipeline execution.

### Exercise 10 — Modulo sampling traps

Sample `n mod 100 == 0` vs `n mod 100 == 1` over 12,000 expected keys (120 keys each).

**Answer:** `mod 100 == 0` captures all 60 missing keys → **50%** missing; `mod 100 == 1` captures 0 missing → **0%**; population truth is `60 / 12,000 = 0.5%`. Periodic data patterns wreck deterministic residue sampling. Use seeded hash sampling, stratification, and bias checks—and rely on exact manifests for completeness gates.

### Exercise 11 — Weighted estimation when oversampling small tenants

`T_HOT` holds 90% of population with 1% sample defect rate; `T_COLD` holds 10% with 5% sample defect rate (200 expected keys drawn per tenant).

**Answer:** Unweighted mean `(1% + 5%)/2 = 3%` is **wrong** for the population. Stratified weighted estimate is `0.9 × 1% + 0.1 × 5% = 1.4%` assuming valid probability sampling and complete labels per stratum (weights `54` hot vs `6` cold). Report CIs/coverage explicitly given small sample counts ($n=200$ per stratum).

### Exercise 12 — Join blowup from two reference rows on a hot key

`C-HOT` appears in 8,220 canonical events; the lookup table has two rows for `C-HOT` while all other keys have 0 matches under `LEFT JOIN`.

**Answer:** Output grows to `11,940 + 8,220 = 20,160` joined rows while distinct logical events remain 11,940. Computing `SUM(amount)` afterward double-counts `C-HOT`. Enforce reference uniqueness and valid as-of intervals instead of hiding join bugs behind `DISTINCT`.

### Exercise 13 — Row width illusions

Generating `repeat('X', 32768)` produces tiny DB disk usage, leading teams to claim “PostgreSQL blasts through 32 KiB JSON”.

**Answer:** Wrong. `OCTET_LENGTH` measures uncompressed text length while repeating `'X'` compresses/TOASTs trivially and unread columns cost almost zero CPU/I/O. Match realistic synthetic JSON entropy, verify `pg_total_relation_size`/TOAST, actually parse JSON in SQL/workers, and never copy real PII into test benches.

### Exercise 14 — Speedup conditional on correctness

Over 1,194,000 arrived canonical rows, Method A takes 120s (4 GiB spill) while Method B takes 90s (5 GiB spill).

**Answer:** Speedup `120 / 90 ≈ 1.333×`; arrived throughput A = `9,950` events/s vs B ≈ `13,266.7` events/s. B cuts wall time by 25% hypothetically yet spills 1 GiB more temp disk, risking P99/disk contention under concurrent load. Accept only after both pass oracle parity and concurrency SLOs—never declare B universally better.

### Exercise 15 — Arrival bursts, backlogs, and drain times

Over 60s, traffic arrives at 3,000 events/s against 2,400/s capacity; afterward arrivals drop to 1,500/s while service stays 2,400/s.

**Answer:** Backlog accumulates `(3,000 − 2,400) × 60 = 36,000` events; net drain rate 900/s requires roughly `36,000 / 900 = 40` seconds post-burst assuming constant rates, no retries, and zero pauses. Include source completeness, consumer lag, and tail recovery in benchmarks.

### Exercise 16 — Revising a source correction without double-counting

Arrived `PAID` event `n=3` initially carried `-100`; revision 2 corrects amount to `+100`, keeping all else identical.

**Answer:** Current observed `SUM`: `890,000 → 890,200 VND`; current `PAID SUM`: `814,000 → 814,200 VND`; `PAID F: 80 → 79`, `PAID P: 8,220 → 8,221`; distinct bad rows `360 → 359`; rule fail instances `390 → 389`. Arrived logical events stay **11,940**. Retract `-100` then add `+100` (or rebuild)—never treat revision 2 as a fresh event, and retain historical SLAs/revisions.

### Exercise 17 — Fake “clean” dashboards caused by lost telemetry

Under peak load, workers fail to emit verdicts for 10% of expected rule instances; the `FAIL` table shows only 5 rows, and dashboards display “5 FAIL, 99.99% PASS”.

**Answer:** The report hides missing denominators and **`MISSING_RESULT`**. Track expected rule inventories, trusted verdicts, execution statuses, snapshot/rule versions, `U`/`N/A`, timeouts, and evidence seals. High throughput while losing 10% of DQ measurements violates measurement coverage SLOs—hold/escalate per mandatory policy without turning missing checks into `PASS` or data `FAIL`.

### Exercise 18 — Designing a representative `DATA_QUALITY` benchmark

An organization operates batch and streaming sources totaling millions of daily logical events with one hot tenant, wide JSON payloads, CDC corrections, retries, and cutoff SLAs. Propose the benchmark plan and acceptance rules.

**Ordered Solution:**

1. **Workload profile:** measure verified expected counts, tenant/partition shares, row width/entropy, key skew, burst curves, and retry/correction/late rates.
2. **Safety:** replace PII with statistical profiles and synthetic generators governed by ACLs, retention, and reviewers.
3. **Data grain:** keep business logical keys/revisions, raw delivery IDs, and consumer effect IDs distinct.
4. **Source manifests:** anchor expected keys/sequences/windows independently of arrived tables with as-of/seal proofs.
5. **Fixtures:** pair the deterministic 12k oracle with scaled datasets calibrated on joint distributions, not simple row scaling.
6. **Defect suites:** cover `NULL`/blanks, invalid codes, whole missing partitions, reference `U`, worker gaps, and replays/corrections.
7. **Correctness baseline:** build SQL/Java oracles for counts, `P/F/U/N/A/M`, amounts, timestamps, unexpected keys, and current revisions.
8. **Candidate designs:** optimize only after exact parity—via shared flags/conditional aggregates, partitioning, indexes, or materializations justified by metrics.
9. **Scenarios:** test normal, high, peak, burst/recovery, mixed concurrency, reference degradation, and pathological skew.
10. **Controlled experiments:** hold snapshots and rule/reference versions constant; alternate A/B order; record warm-up/cache regimes across sufficient runs.
11. **Performance telemetry:** track `EXPLAIN/BUFFERS`, CPU, RAM, spills, WAL/disk, GC, network, verified throughput, and grain-matched P50/P95/P99.
12. **End-to-end tracing:** source → DQ evaluation → metric seal → consumer apply, capturing queue growth, drain, and historical SLAs.
13. **Scale breakpoints:** sweep `N`, payload widths, skew, and partitions to locate hash/sort spill and queueing knees.
14. **Acceptance gates:** pass correctness/evidence gates first, then latency, capacity, cost SLOs, and headroom.
15. **Reproducibility:** archive seeds, dataset digests, profiles, hardware/versions/configs, raw metrics, and CIs/uncertainty.
16. **Rollout:** canary/shadow runs, metric reconciliation, idempotent revisions, rollbacks, independent collectors, and incident owners.

**Core principle:** a representative benchmark does not merely stuff more rows through a query—it recreates realistic cost drivers and operational hazards, proving **`DATA_QUALITY` still catches defects accurately, preserves evidence, and meets deadlines** at scale.

## 20. Checklists and Conclusion

### 20.1. Before generating datasets and benchmarking

- [ ] Define `DATA_QUALITY` service boundaries, owners, business goals, data products, and source/tenant/window scopes.
- [ ] Distinguish business logical events, transport deliveries, source revisions, and consumer effects.
- [ ] Anchor expected source manifests/sequences/keyspaces independently of arrived rows.
- [ ] Confirm manifest finality (`sealed`/`verified` vs provisional) and explicit cutoff deadlines.
- [ ] Pin source schemas, business rules, reference snapshots, and metric definitions by version.
- [ ] Track expected, arrived canonical, and raw delivery counts **separately**.
- [ ] Include p50/p95/peak calendar volumes per source cohort in the workload profile.
- [ ] Include physical/logical row widths, payload types/entropy, and schema variability.
- [ ] Measure top tenant/key hotspot shares, partition skew, and grouping cardinalities.
- [ ] Measure `NULL`/blank, invalid status, conditional applicability, and `U`/`N/A` rates.
- [ ] Measure retries, source corrections, duplicate deliveries, and duplicate **business effects** separately.
- [ ] Measure event-to-first-arrival P50/P95/P99, arrival bursts, queue waits, and consumer lags.
- [ ] Pin reference/truth/evaluator readiness alongside expected mandatory rule inventories.
- [ ] Never draw completeness samples solely from arrived rows.
- [ ] Guard against periodic aliasing, enforce stratified sample weights, and quantify uncertainty.
- [ ] Keep datasets synthetic or governed transformations—zero unapproved copies of PII/secrets.
- [ ] Record seeds/versions/digests and run **post-generation distribution validation**.
- [ ] Distinguish representative baselines, peak traces, stress runs, and fault-injection suites.

### 20.2. Before publishing benchmark findings

- [ ] Validate tiny oracle counts, keys, amounts, and rule flags prior to scaling up.
- [ ] Verify two-way expected-vs-arrived key anti-joins rather than count equality alone.
- [ ] Enforce canonical key uniqueness per `(tenant, source, batch, event, revision)` policy.
- [ ] Detect same-revision payload conflicts without randomly picking winners.
- [ ] Never mistake raw delivery counts or reference join fanout for logical expected events.
- [ ] Separate SQL `NULL` and non-null blanks with consistent normalization contracts.
- [ ] Evaluate `PAID` `P/F/U/N/A` strictly against applicable denominators; never turn unknown into `N/A`.
- [ ] Separate distinct bad logical rows from summed rule `FAIL` instances.
- [ ] Ground accuracy in independent billing truth rather than positive amounts or totals.
- [ ] Pair referential integrity checks with readiness/as-of proofs; SQL `NULL` joins ≠ guaranteed orphans.
- [ ] Spot `MISSING`/`STALE` rules by comparing expected vs actual decision inventories.
- [ ] Ensure totally absent sources still generate expected/coverage metrics and owner alerts.
- [ ] Attach external evidence across accuracy, consistency, uniqueness, and timeliness.
- [ ] Run A/B comparisons on identical datasets, snapshots, versions, and cutoffs.
- [ ] Exclude data-generator runtime from DQ query timings.
- [ ] Execute warm-ups, sufficient repetitions, balanced order, pinned cache regimes, and uncertainty bounds.
- [ ] Publish actual offered rate, accepted rate, verified service rate, and queue backlog.
- [ ] Record `EXPLAIN (ANALYZE, BUFFERS)`, shared hits/reads, spills, CPU/RAM/WAL/network, and indexes.
- [ ] Never claim every aggregate `SELECT` executes in a single physical disk scan.
- [ ] Account index write amplification, materialized-view refreshes, dedup, and revision processing.
- [ ] Verify group cardinalities and reference join fanout with actual plans and row counts.
- [ ] Report latency at its exact grain (event, batch, metric run, consumer); never mix P99s.
- [ ] Retain timed-out, cancelled, and failed runs transparently in statistics.
- [ ] Sweep across multiple `N` values, widths, skew factors, bursts, and mixed concurrent loads.
- [ ] Ground capacity decisions in SLOs, business deadlines, and approved headroom.

### 20.3. Batch, streaming, recovery, and auditing

- [ ] Anchor batch completeness on verified manifests rather than scanned rows alone.
- [ ] Keep streaming watermarks, historical event times, and immutable first arrivals distinct.
- [ ] Ensure retries after commit/ACK drops never double business aggregates.
- [ ] Ensure revision `n+1` source corrections retract and recompute prior effects per contract.
- [ ] Align `MIN`/`MAX`, `DISTINCT`, and percentiles with state, rebuild, and approximation policies.
- [ ] Never allow backfills to erase historical timeliness SLA breaches.
- [ ] Stamp metric snapshots with run/version, expected inventory, cutoff, evidence ref, and revision.
- [ ] Seal/publish trusted runs only when expected outputs and coverage thresholds hold.
- [ ] Track consumer applied-version checkpoints and reconcile restated effects.
- [ ] Test totally absent partitions, reference `U`, worker timeouts, and source conflicts.
- [ ] Guard telemetry collectors with independent heartbeats catching silent/stale runs.
- [ ] Keep customer IDs and raw payloads out of metric labels; enforce ACLs and retention.
- [ ] Clearly distinguish synthetic fixtures, assumptions, unmeasured items, and uncertainty.
- [ ] Assign runbooks, owners, canary/rollbacks, and post-rollout regression watches.

### 20.4. Seven core rules to remember

1. **Representative does not mean simply “lots of rows”.** Capture volume, width, skew, bursts, missing/retry/corrections, rule/reference complexity, and real concurrency.
2. **High speed never excuses missing data.** Expected source keys, canonical arrived events, and applicable rule instances hold distinct denominators; missing sources and `MISSING_RESULT` must stay visible.
3. **Sampling misleads even at large sizes.** Periodic aliasing, oversampled stress suites, and received-only frames skew rates—use sound designs, weights, and explicit intervals.
4. **One fast SQL query does not prove a fast pipeline.** Query plans/I/O ignore JSON parsing, ingestion, reference calls, metric seals, consumer applies, and business deadlines.
5. **P95 misses P99 and burst recovery.** Tail latencies, hot-key skew, spills, backpressure, and drain under ongoing traffic determine survival.
6. **Revisions, retries, and corrections are normal workload.** Preserve idempotency, retractions, current/historical metrics, and consumer versions rather than double-counting transport retries.
7. In **`DATA_QUALITY`**, accept an optimization only when test data is truly representative **and** all six dimensions—**completeness, validity, accuracy, consistency, uniqueness, and timeliness**—stay accurate, evidenced, reconcilable, and within approved time and resource budgets.
