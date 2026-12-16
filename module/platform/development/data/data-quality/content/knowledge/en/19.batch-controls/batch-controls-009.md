# Handling Failed Batches, Retries, and Per-Partition Backfills

> **Chapter:** Batch Controls  
> **Module:** DATA_QUALITY  
> **Objective:** Classify incidents accurately per batch and partition; select the right retry, replay, or backfill strategy; establish input/output manifests, check keys and versions, handle idempotency and concurrent overwrites; validate all six quality dimensions before publishing; practice PostgreSQL, Java 17, quarantine operations, checkpoint/SLA monitoring, and post-rerun reconciliation.

## 1. A Failed Batch Report Does Not Mean All Data Is Bad

A pipeline receives orders from `SALES_A` and `SALES_B`, partitioned by `business_date`. Each night, the job loads finalized orders into `curated.orders` and builds `daily_revenue`.

Suppose the Dec 09 job processes 10 logical partitions (each partition is a `tenant + source + business_date` combination):

| Partition | Expected Source | Received | Job Status | Initial Conclusion |
| --- | ---: | ---: | --- | --- |
| T1/SALES_A/2026-12-09 | 5,000 orders | 5,000 | Ran, checks passed | Publishable under policy. |
| T1/SALES_B/2026-12-09 | 3,000 orders | 2,200 | Ingestion short by 800 | **Source incomplete**; cannot declare complete. |
| T2/SALES_A/2026-12-09 | 2,000 orders | 2,000 | Timed out after partial write to staging | Inspect attempt and staging; do not assume data is bad. |
| T2/SALES_B/2026-12-09 | 1,000 orders | 1,000 | Validity rule caught unrecognized code | Confirmed **DQ FAIL** under locked rules. |

There are **three distinct problems** here: missing input, execution failure, and rule-violating data. Managing with only two states (`SUCCESS`/`FAILED`) invites three dangerous mistakes:

1. Rerunning the entire month when one partition timed out, raising cost and overwrite risk.
2. Labeling records `FAIL` when they could not be evaluated because source input had not arrived.
3. Writing directly into serving tables before partitions clear quality gates, exposing half-baked results to users.

**Principle:** operate on the **exact logical partition, input version, run attempt, and quality evidence**; publish only reproducible datasets with complete sources confirmed by policy.

### 1.1. Four Outcomes Often Confused

| Term | Question Answered | Example |
| --- | --- | --- |
| **Batch execution status** | Did the job run cleanly technically? | `SUCCEEDED`, `FAILED`, `TIMED_OUT`. |
| **Source readiness** | Is source input complete and stable for checking? | Manifest `source_complete=true`, watermark locked. |
| **Data-quality outcome** | Did rules pass on the data? | `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE`. |
| **Publish status** | Has this result version been activated for consumers? | `STAGED`, `PUBLISHED`, `REPLACED`, `BLOCKED`. |

`execution_status = SUCCEEDED` **does not prove** quality PASS; `DQ_FAIL` does not mean every worker crashed. Nor does a job timeout automatically make source data FAIL.

## 2. Understanding Batch, Partition, Attempt, and Version

### 2.1. Batch, Partition, Attempt

A **batch** is an orchestration unit defined by schedule, inputs, and policy. A **partition** is an independently loadable, validatable, reconcilable, and publishable unit under the business contract. An **attempt** is a specific execution run producing a versioned result for a partition or group of partitions.

Example design:

```text
batch_id        = orders-close-2026-12-09
tenant_id       = T1
source_system   = SALES_A
business_date   = 2026-12-09
partition_key   = T1|SALES_A|2026-12-09
source_snapshot = source-checkpoint-881
transform_ver   = orders-standardize-v5
rule_set_ver    = orders-dq-v4
attempt_id      = run-20261210T0200Z-03
generation_id   = gen-009184
```

**Do not conflate:** `batch_id` is for orchestration scheduling; `attempt_id` is for an execution run; `generation_id` is for a materialized output version; `source_snapshot` is for an immutable input. A partition can have many attempts, yet usually only one **active generation** at any time.

### 2.2. Partition by Which Timestamp?

| Timestamp | Meaning | Risk If Misused |
| --- | --- | --- |
| `event_at` | When the transaction actually happened. | Bucketing late arrivals into ingestion day instead of business date. |
| `business_date` | Date under contracted timezone/calendar. | Shifting days by forcing UTC arbitrarily. |
| `ingested_at` | When source entered the pipeline. | Historical backfills landing in today's partition. |
| `source_updated_at` | When the source last mutated the record. | Late updates failing to refresh the original event date. |
| `batch_started_at` | When the job began running. | Next-day retries producing the wrong `business_date`. |
| `published_at` | When output went live. | Confusing publication timestamp with data effective timestamp. |

A Dec 09 order arriving on Dec 11 may require **reloading the Dec 09 partition** and its dependent aggregates, never automatically placing it in Dec 11 simply because that is when the retry ran.

### 2.3. A Logical Partition Is Not Necessarily a Physical Directory

`tenant + source + business_date` is a **logical partition**. It can map to:

- One physical daily table partition holding multiple tenants and sources.
- A dedicated object-storage prefix.
- A collection of Parquet/Delta/Iceberg files backed by a manifest and snapshot.
- A warehouse partition key or a stream processor batch scope.

Never assume a daily `TRUNCATE PARTITION` drops only one tenant/source when the physical partition hosts multiple groups. Every replacement must filter by the **full logical key** or leverage the storage engine's snapshot/copy-on-write mechanism.

### 2.4. A Manifest Lists Everything That **Must** Exist

A trustworthy partition manifest might look like:

```yaml
partition_key:
  tenant_id: "T1"
  source_system: "SALES_A"
  business_date: "2026-12-09"
source_snapshot_id: "SALES_A-20261209-final-v3"
source_complete: true
source_watermark: "2026-12-10T01:00:00+07:00"
expected_logical_order_count: 5000
expected_distinct_order_count: 5000
schema_version: "source-order-v7"
business_calendar_version: "calendar-v3"
transform_version: "orders-standardize-v5"
rule_set_version: "orders-dq-v4"
expected_consumer_set_version: "orders-consumers-v2"
```

Without a complete manifest, never infer "0 expected records" merely because staging is empty. **Completely absent sources or partitions must remain visible via the expected-partitions registry.**

## 3. Classify Failures Before Choosing a Rerun Strategy

### 3.1. Root-Cause Matrix

| Failure Category | Symptoms | Initial Response | Trap |
| --- | --- | --- | --- |
| **Transient infrastructure** | Network timeout, pod killed, temporary connection drop. | Bounded retry + backoff with identical input/version. | Unbounded retries overload systems. |
| **Source not ready** | Missing manifest, unfinalized watermark, late partition. | `WAIT_FOR_SOURCE`; recheck at deadline. | Rerunning identical missing input accomplishes nothing. |
| **Schema/contract error** | Parse failure after producer deploy, semantic shift. | Isolate, fix parser/contract version, backfill scope. | Retrying old code keeps failing identically. |
| **DQ hard-rule FAIL** | Unrecognized enum codes, confirmed invalid amounts. | Quarantine / owner remediation; block publication. | Incrementing retries as if it were an infra outage. |
| **Resource exhaustion** | OOM, disk full, query killed. | Profile resources, chunk/repartition/replan. | Retrying the same oversized batch repeats OOM. |
| **Partial staging write** | Partial files/rows written before crash. | Discard uncommitted generation or replace idempotently. | Appending blindly creates duplicates. |
| **Consumer publish failure** | Staging passed, yet updating active pointer failed. | Retry publish CAS without recomputing needlessly. | Overwriting a newer active generation. |
| **Published output has transform bug** | Raw is valid; old ETL/rule version was buggy. | Fix transform + rebuild/backfill affected partitions. | Corrupting valid source data to match broken logic. |
| **Late historical change** | Backdated adjustments, CDC replay, late corrections. | Reopen partition by checkpoint plus dependents. | Reprocessing only today's partition. |
| **Missing check results** | Quality worker timed out with no result row. | Re-run checks; hold data ineligible to publish. | Treating "0 reported errors" as PASS. |

### 3.2. Retryability Classification

**Transient/retryable** when the exact same operation over the exact same source snapshot can succeed once temporary conditions (network, lock, worker) recover. **Permanent/non-retryable** when input or logic must change first (incompatible schema, confirmed rule failure). **Uncertain** when evidence is incomplete (source incomplete, reference unavailable, unknown event status).

Never classify mechanically by HTTP status or SQLSTATE alone: `unique_violation` could be an already-committed idempotent request or two conflicting payloads; inspect the existing key and hash first. `timeout` can occur **after COMMIT**; never spawn a new generation or re-append before checking the state ledger.

### 3.3. Distinguish Current Failure From Audit Trail

A partition might FAIL at 10:00, reprocess, and PASS at 11:00. Both outcomes must stay in audit history:

```text
attempt_01 = TIMED_OUT (staging partial, not published)
attempt_02 = SUCCEEDED, DQ PASS, generation G2 published
incident   = recovered after validation
```

Never delete `attempt_01` just to show "100% success" on dashboards; measure **current active generation quality** separately from **first-attempt failure rate** and **recovery time**.

## 4. Choosing Retry, Restart, Replay, or Backfill

### 4.1. Four Operations With Distinct Meanings

| Action | Input / Transform | When to Use |
| --- | --- | --- |
| **Retry attempt** | Reruns the exact same operation over **identical immutable input snapshot, schema, transform, and rule policy**. | Transient infra error; check timeout. |
| **Restart from checkpoint** | Resumes incomplete steps from a verified checkpoint while preserving input and versions. | Large staged jobs with consistent checkpoints. |
| **Replay** | Re-reads an identified event/snapshot stream to rebuild state idempotently. | Missing events, CDC lag/gaps, lagging consumers. |
| **Backfill / reprocess partition** | Creates a **new generation** for a historical partition, optionally using approved new inputs, transforms, or reference versions. | Bug fixes, late arrivals, backdated corrections, schema migrations. |

Never call an action a "retry" if it silently swapped the source snapshot or rule version. That is a **reprocess under new inputs/policy**, requiring provenance, approval, and comparable outputs.

### 4.2. Decision Rules

1. **Source unsealed** → wait for manifest/watermark; if past SLA, evaluate a dedicated timeliness rule; never assume data accuracy failed.
2. **Job failed before commit** → check staging generation; bounded retry or restart from an atomic checkpoint.
3. **Job failed post-commit before ACK** → inspect the generation ledger; if already published, return idempotent success without publishing twice.
4. **Hard DQ FAIL** → quarantine/fix/apply policy waiver; retries never turn bad data into PASS.
5. **Transform/reference changed** → author a backfill plan pinning source, transform, policy versions, and affected partitions.
6. **Consumer lost checkpoint** → replay/rebuild the consumer without needlessly re-ingesting valid source outputs.
7. **Multiple partitions impacted** → follow the dependency-driven scope plan; never blindly "rerun all."

### 4.3. What Can Be Safely Retried?

A `SELECT` over an immutable snapshot is easy to rerun safely. Steps with side effects are risky:

- Direct `INSERT` into an active table can create duplicate rows.
- Calling payment APIs, sending emails, or emitting alerts can execute **twice**.
- Adding deltas to aggregates can double-count.
- Marking an input file "done" before consumer commit can lose outputs.

Auto-retry only operations proven **idempotent** or guarded by keys and transactions; irreversible business side effects require dedicated policies.

## 5. Batch States Must Capture Both Data and Publication

### 5.1. Partition Generation State Machine

```mermaid
flowchart TD
    A["EXPECTED_PARTITION from manifest"] --> B["WAITING_FOR_SOURCE"]
    B -->|Ready snapshot| C["CLAIMED + leased attempt"]
    C --> D["STAGING generation G"]
    D --> E["VALIDATING DQ + reconciliation"]
    E --> F{"Quality gate satisfied?"}
    F -->|No: verified FAIL| G["BLOCKED + quarantine/remediate"]
    F -->|Unknown/U/MISSING| H["PENDING_EVIDENCE + recheck"]
    F -->|Yes| I["VALIDATED generation G"]
    I --> J["CAS publish active pointer"]
    J -->|Commit| K["PUBLISHED G + outbox"]
    J -->|Conflict| L["STALE_ATTEMPT / reconciliation"]
    C -->|Transient error| M["RETRY_WAIT bounded"]
    D -->|Worker crash| M
    M -->|New fenced attempt| C
    G -->|Fix + new generation| C
    H -->|Inputs/evidence ready| C
    K --> N["Consumer rebuild / receipts"]
    N --> O["END_TO_END_RECONCILED"]
```

`PUBLISHED` means the active pointer switched to the new generation; it **does not automatically prove** every consumer caught up. `END_TO_END_RECONCILED` is a separate gate backed by expected consumer manifests/checkpoints and SLAs.

### 5.2. Execution Status and Quality Outcome Must Stay Separate

| Execution | Source Readiness | DQ Outcome | Publish |
| --- | --- | --- | --- |
| `SUCCEEDED` | `READY` | `PASS` | Can become `PUBLISHED` when gate checks pass. |
| `SUCCEEDED` | `READY` | `FAIL` | `BLOCKED` or evidence-backed partial policy. |
| `SUCCEEDED` | `NOT_READY` | `INSUFFICIENT_DATA` | `NOT_PUBLISHED`. |
| `TIMED_OUT` | Uncertain | No trusted result yet | `STAGED` or `UNPUBLISHED`. |
| `SUCCEEDED` | `READY` | `NOT_APPLICABLE` for **one rule** | Still requires remaining rules and policy confirmation. |

Never set `quality_outcome = PASS` for **an entire partition** simply because zero rules executed. If **`expected_rules`** is empty due to misconfiguration, record `CONFIGURATION_GAP`; if an applicable rule lacks a result, mark `MISSING_RESULT` at collection time—**never** default to N/A.

### 5.3. Even an Empty Partition Must Be Evaluated

If an approved calendar marks a holiday and expects 0 events, row-count reconciliation can PASS. Measures like mean amount may be N/A or U per applicability policy. If 5,000 are expected, 0 are observed, and the snapshot is sealed, completeness FAILS; prior to sealing, it is U. **"0 rows" never automatically implies PASS, FAIL, or N/A.**

## 6. Scoped Recovery: One Partition or the Dependent Graph?

### 6.1. Build an Impact Graph Before Backfilling

Orders from `2026-12-09` may feed:

- `curated.orders` by `tenant/source/business_date`.
- `daily_sales` for Dec 09.
- `weekly_sales` containing Dec 09.
- `customer_lifetime_value` or 7/30-day rolling feature windows.
- Published executive reports and commission payouts for that period.

Rebuilding `curated.orders` without updating daily/weekly aggregates leaves data **inconsistent across layers**.

```mermaid
flowchart LR
    A["Source partition 2026-12-09"] --> B["Curated orders G2"]
    B --> C["Daily revenue: 2026-12-09"]
    C --> D["Weekly/Monthly revenue"]
    B --> E["Customer rolling 30-day features"]
    D --> F["Published reports"]
    E --> G["ML / downstream consumers"]
```

Each node has its own **recomputation unit**. Never assume derived tables share the same partition: a 30-day rolling window may require rebuilding **many subsequent dates** after one historical day changes.

### 6.2. Derive Affected Partitions From Root Cause

| Root Cause | Minimal Sensible Scope | Additional Checks |
| --- | --- | --- |
| One late source file for day D | Tenant / source / day D. | Outputs and post-D windows depending on D. |
| Rate multiplication bug in `v5` for 5 days | Every partition processed under `v5`. | May span multiple tenants/sources beyond alerted dates. |
| Mapping rule fix effective date E | Partitions, sources, and event types subject to mapping. | Reference version and as-of semantics. |
| Consumer cache error on one partition | Consumer projection / derived output. | Does source need rebuild? Usually no. |
| Customer identity mapping changed | Linked facts, potentially spanning years. | Privacy isolation and per-customer aggregates. |
| Source B missed sending for one day | Expected partition for B on that day. | Do not needlessly reload Source A. |

**Base scope selection** on transformation lineage, source manifests, rule versions, and dependency graphs. Never scope solely by the few records flagged by one detector: many equally broken records may lack alerts.

### 6.3. Oversized Partitions: Split Execution Chunks While Keeping Transaction Boundaries

For a 100M-row partition, split into **work chunks** by hash range, file ID, or stable source sequence for parallel processing. Still enforce:

1. Each chunk has a unique ID, expected count, and checksum.
2. Checkpoints persist **after chunk output commits durably**.
3. No chunk writes directly to the active generation before the partition gate passes.
4. Mark the partition `STAGED_COMPLETE` only once every expected chunk has receipts/manifests.
5. Validate partition-wide aggregates prior to atomic publication.

**Chunk** is the execution unit; **partition** remains the atomic publication unit here.

### 6.4. Cross-Partition Dependencies

A tenant-wide uniqueness rule on `customer_id + order_reference` can catch duplicates spanning two days. Checking partition D in isolation misses a collision sitting in D−1. Run global/cross-partition checks or query the appropriate reference scope. Golden records and ledgers often carry cross-day constraints too.

Thus, "per-partition backfill" never excuses **ignoring cross-partition rules**. Enforce both local and global checks per contract; the publish gate may require both.

## 7. Idempotency and Effectively-Once Effects in Batches

### 7.1. What Does Idempotent Mean?

An operation `f` is idempotent if applying it repeatedly to the same identified input yields the exact same final state:

\[
f(f(S, I), I) = f(S,I)
\]

For partition reloads, ensure:

- Rerunning **identical input snapshot + transform version + config** produces the identical logical result.
- A `generation_id` writes once or cleanly rebuilds without appending duplicates.
- Publishing the same generation multiple times triggers no extra side effects.
- Consumers handle redelivered publish events via an inbox/dedupe keyed by `event_id` and version.

Never use `CURRENT_TIMESTAMP`, random UUIDs, or unstable iteration order as business keys across reruns; doing so turns the exact same source record into a brand-new row.

### 7.2. Immutable Generations and Active Pointer Pattern

Instead of:

```sql
-- Anti-pattern: mutating live partition in place exposes partial data.
DELETE FROM curated_orders
WHERE business_date = :day;

INSERT INTO curated_orders
SELECT ... FROM incoming_orders;
```

Use:

```text
source snapshot S1
  -> attempt A1
  -> staging G1 (immutable output)
  -> DQ validated G1
  -> atomic active pointer: partition P -> G1

source snapshot S2 (late fixes)
  -> attempt A2
  -> staging G2
  -> DQ validated G2
  -> compare-and-swap P active G1 -> G2
```

Readers query a version-stable pointer/snapshot. Never read `G2` pre-publish; never mix slices of G1 and G2 within one logical partition.

### 7.3. Why `generation_id` Is Not an Idempotency Key

If every retry mints a fresh `G2a`, `G2b`, staging can accumulate multiple outputs for identical inputs. Compute a:

```text
build_fingerprint = hash(
    partition_key,
    source_snapshot_id,
    transform_version,
    rule_set_version,
    material_parameters,
    output_schema_version
)
```

The fingerprint identifies the **same build plan**, whereas `generation_id` identifies a specific materialized output. Publish at most one generation per fingerprint per policy, or verify deterministic equivalence; never assume matching hashes imply byte-identical data unless inputs, salts, and canonicalization are verified.

### 7.4. Fencing Tokens to Block Stale Workers

Worker A acquires a 10-minute lease and stalls; Worker B receives a new lease and begins rebuilding. If A wakes up and commits `G_old` after B, it can overwrite newer results.

Solve this with a **monotonic fencing token** (or `attempt_epoch`) incremented by the database on each lease claim:

```text
lease A: token 41  -- expired
lease B: token 42  -- active
late A tries publish with token 41 -> REJECT
B publish with token 42        -> allowed when CAS matches
```

**Lease expiry alone does not halt a paused process.** Every authoritative state mutation must validate the fencing token via compare-and-swap. On object stores, write staging into generation/attempt-scoped prefixes so stale workers cannot corrupt active staging files.

### 7.5. Exactly-Once Delivery vs Effectively-Once Effects

Brokers and outboxes normally deliver **at-least-once**. A consumer receiving an event twice still applies only one effect via:

- An inbox keyed on `(consumer, event_id)`.
- Updating projection and inbox inside the **same consumer transaction**.
- Monotonic versions per logical partition/key rejecting stale overwrites.
- Full-snapshot recomputation or keyed idempotent adjustments.

Never claim "end-to-end exactly-once" simply because the producer wrote once or the broker deduplicates. External side effects (SMS, payments) need dedicated idempotency and compensation rules.

## 8. Safe Partition Reload Lifecycle

### 8.1. Approved Plan

```yaml
reprocess_plan_id: "BACKFILL-20261210-015"
reason_code: "LATE_ORDERS_AND_CORRECTED_FX_POLICY"
partition:
  tenant_id: "T1"
  source_system: "SALES_A"
  business_date: "2026-12-09"
input_snapshot_id: "orders-SA-20261209-final-v4"
source_manifest_version: "manifest-v4"
transform_version: "orders-standardize-v6"
rule_set_version: "orders-quality-v5"
output_schema_version: "orders-curated-v3"
expected_active_generation: "gen-009184"
target_generation: "gen-009208"
approval_ref: "data-owner-approved-015"
required_outputs:
  - "curated.orders"
  - "daily_revenue:2026-12-09"
  - "rolling_customer_spend:2026-12-09..2027-01-08"
```

All dates and IDs are illustrative. In production, compute rolling-window spans from exact formulas, lookback definitions, and effective dates rather than assuming every 30-day window spans 31 days.

### 8.2. Step-by-Step Execution

1. **Freeze plan**: lock expected partition/source manifest, snapshot, rule/transform versions, output schema, dependencies, and approval.
2. **Claim lease**: acquire a unique fencing token; never allow two workers to write the same generation.
3. **Build staging**: write to an unpublished generation with idempotent record keys; record chunk checksums and counters.
4. **Seal staging**: forbid further appends; confirm all expected chunks and file/object receipts.
5. **Validate**: profile data and evaluate completeness, validity, accuracy, consistency, uniqueness, timeliness, and source-to-output reconciliation.
6. **Gate**: verify hard rules PASS, complete evidence, source readiness, and consumer scope policies. Unresolved U or missing mandatory rules **never pass**.
7. **Atomic publish**: flip active generation pointer via compare-and-swap + fencing; persist audit and outbox inside the same transaction where feasible.
8. **Propagate**: rebuild or notify derived tables and consumers following the dependency graph with versioned checkpoints.
9. **Reconcile**: verify all required outputs and consumers, closing coverage and SLAs.
10. **Finalize**: archive/GC obsolete staging per retention/rollback policies and close the incident with evidence; never casually purge raw inputs.

### 8.3. Which Stages May Retry?

| Stage | Retryable? | Condition |
| --- | --- | --- |
| Read immutable snapshot | Yes | Verified checksum/snapshot ID; input immutable. |
| Build staging chunk | Yes | Idempotent chunk key or clean temporary output replacement. |
| Seal / validate | Yes | Same immutable generation, deterministic rules/refs. |
| Publish CAS | Conditional | Check active pointer, token, and ledger; if already committed, return already-published. |
| Notification / outbox relay | Yes | At-least-once delivery + consumer inbox. |
| Business side effects | Not by default | Needs dedicated idempotency or approval/compensation. |
| Update source truth | Never via batch replay | Must come from source owner or formal correction workflow. |

### 8.4. Controlling Rollbacks

**Rolling back a pointer** from G2 to G1 is safe only when:

- G1 remains schema-, reference-, and contract-compatible with consumers.
- G2 has not triggered irreversible external side effects.
- The rollback creates a new audited version and event notifying consumers.
- Valid newly committed source updates are not silently lost.
- Policy permits reverting to an older generation with owner sign-off.

Often, **roll-forward** with a repaired G3 is safer than reverting to a flawed G1. Never call "deleting G2" a rollback when downstream already consumed G2.

## 9. PostgreSQL: Manifest, Generations, and Active Partitions

This is an **illustrative PostgreSQL schema** built for readability and extensibility. It models immutable generations, per-partition publish versioning, and an in-DB outbox. Production systems require permissions, retention policies, migrations, monitoring, full transaction orchestration, and snapshot immutability verification. Parameters such as `:batch_id` and `:dataset_id` denote application prepared-statement parameters.

### 9.1. Partition Inventory and Serving Pointer

```sql
CREATE SCHEMA IF NOT EXISTS dq_batch;

CREATE TABLE dq_batch.partition_inventory (
    dataset_id text NOT NULL,
    partition_key text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    business_date date NOT NULL,
    active_generation_id uuid,
    publish_seq bigint NOT NULL DEFAULT 0
        CHECK (publish_seq >= 0),
    fencing_token bigint NOT NULL DEFAULT 0
        CHECK (fencing_token >= 0),
    lease_owner text,
    lease_until timestamptz,
    PRIMARY KEY (dataset_id, partition_key),
    UNIQUE (
        dataset_id, tenant_id, source_system, business_date
    )
);
```

**Critical:** `partition_inventory` must contain one row for every expected partition—even when a source sent zero events. Populate it from an independent business calendar, source catalog, or manifest rather than `SELECT DISTINCT` on ingested tables.

### 9.2. Source Manifest per Batch

```sql
CREATE TABLE dq_batch.batch_expected (
    batch_id text NOT NULL,
    dataset_id text NOT NULL,
    partition_key text NOT NULL,
    source_snapshot_id text NOT NULL,
    source_manifest_version text NOT NULL,
    source_complete boolean NOT NULL DEFAULT false,
    expected_logical_count bigint
        CHECK (expected_logical_count >= 0),
    expected_distinct_keys bigint
        CHECK (expected_distinct_keys >= 0),
    source_watermark timestamptz,
    expected_by timestamptz NOT NULL,
    PRIMARY KEY (batch_id, dataset_id, partition_key),
    FOREIGN KEY (dataset_id, partition_key)
        REFERENCES dq_batch.partition_inventory(
            dataset_id, partition_key
        )
);
```

`expected_logical_count = NULL` means the denominator is unknown—**never** coerce it to 0. `source_complete = true` must rest on signed closure confirmation or verified watermark/manifest evidence; a bare boolean proves nothing on its own. To swap source snapshots or manifests, issue a **new batch plan/manifest version** rather than mutating input metadata on an already-validated generation.

### 9.3. Materialized Output per Attempt

```sql
CREATE TABLE dq_batch.generations (
    generation_id uuid PRIMARY KEY,
    batch_id text NOT NULL,
    dataset_id text NOT NULL,
    partition_key text NOT NULL,
    source_snapshot_id text NOT NULL,
    transform_version text NOT NULL,
    rule_set_version text NOT NULL,
    output_schema_version text NOT NULL,
    build_fingerprint text NOT NULL,
    claimed_fencing_token bigint NOT NULL,
    generation_state text NOT NULL CHECK (
        generation_state IN (
            'BUILDING','SEALED','VALIDATING','VALIDATED',
            'BLOCKED','ABANDONED','PUBLISHED'
        )
    ),
    created_at timestamptz NOT NULL,
    sealed_at timestamptz,
    validated_at timestamptz,
    input_record_count bigint,
    staged_record_count bigint,
    output_checksum text,
    FOREIGN KEY (batch_id, dataset_id, partition_key)
        REFERENCES dq_batch.batch_expected(
            batch_id, dataset_id, partition_key
        )
);

CREATE TABLE dq_batch.staged_orders (
    generation_id uuid NOT NULL
        REFERENCES dq_batch.generations(generation_id),
    source_record_id text NOT NULL,
    amount_vnd numeric(20,2),
    currency_code text NOT NULL,
    source_payload_hash text NOT NULL,
    parse_ok boolean NOT NULL,
    PRIMARY KEY (generation_id, source_record_id)
);
```

In this example, one generation holds **one logical partition**, and `source_record_id` is unique within that partition's namespace. For event logs holding multiple revisions of an order, construct **current-state per contract** prior to insert or switch grain to `event_id`; never drop valid events merely because `order_id` repeats.

**Each attempt can mint its own generation**; reusing old staging on retry demands strict checkpoints and fencing on every write. This pattern favors a **new generation per restart** so stale workers cannot touch active staging. `build_fingerprint` groups generations sharing inputs/configs, yet matching hashes still require content checks and determinism verification.

### 9.4. Expected DQ Rules and Results

```sql
CREATE TABLE dq_batch.expected_rules (
    generation_id uuid NOT NULL
        REFERENCES dq_batch.generations(generation_id),
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    mandatory boolean NOT NULL DEFAULT TRUE,
    hard_gate boolean NOT NULL DEFAULT FALSE,
    PRIMARY KEY (generation_id, rule_id)
);

CREATE TABLE dq_batch.rule_results (
    generation_id uuid NOT NULL,
    rule_id text NOT NULL,
    execution_status text NOT NULL CHECK (
        execution_status IN (
            'SUCCEEDED','FAILED','TIMED_OUT','NOT_STARTED'
        )
    ),
    quality_outcome text CHECK (
        quality_outcome IN (
            'PASS','FAIL','INSUFFICIENT_DATA',
            'NOT_APPLICABLE'
        )
    ),
    applicability_verified boolean NOT NULL DEFAULT FALSE,
    reason_code text,
    evidence_ref text,
    evaluated_at timestamptz,
    PRIMARY KEY (generation_id, rule_id),
    FOREIGN KEY (generation_id, rule_id)
        REFERENCES dq_batch.expected_rules(
            generation_id, rule_id
        )
);
```

An expected rule **lacking a result row** must be caught via `LEFT JOIN` from `expected_rules`. `NOT_APPLICABLE` is valid only when **applicability is formally proven**. Maintain a separate append-only `rule_result_attempts` table for rule retries; `rule_results` stores the authoritative outcome per generation, never borrowing an old PASS from another generation.

### 9.5. Outbox for Generation Changes

```sql
CREATE TABLE dq_batch.publish_outbox (
    event_id uuid PRIMARY KEY,
    dataset_id text NOT NULL,
    partition_key text NOT NULL,
    generation_id uuid NOT NULL
        REFERENCES dq_batch.generations(generation_id),
    publish_seq bigint NOT NULL,
    event_type text NOT NULL
        CHECK (event_type = 'PARTITION_GENERATION_PUBLISHED'),
    payload jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    dispatched_at timestamptz,
    UNIQUE (dataset_id, partition_key, publish_seq),
    FOREIGN KEY (dataset_id, partition_key)
        REFERENCES dq_batch.partition_inventory(
            dataset_id, partition_key
        )
);
```

`PRIMARY KEY` and `UNIQUE` prevent duplicate physical inserts, **not semantic duplicates**: a producer could emit two distinct event IDs for the same logical order. Enforce business keys, sequence order, and manifest contracts upstream.

## 10. PostgreSQL: Claiming Leases and Fencing Stale Workers

### 10.1. Lease Claim With Fencing Token

Assuming the partition exists in `partition_inventory` and `batch_expected`:

```sql
UPDATE dq_batch.partition_inventory AS p
SET
    fencing_token = p.fencing_token + 1,
    lease_owner = :worker_id,
    lease_until = clock_timestamp()
        + INTERVAL '10 minutes'
WHERE p.dataset_id = :dataset_id
  AND p.partition_key = :partition_key
  AND (
      p.lease_until IS NULL
      OR p.lease_until <= clock_timestamp()
  )
  AND EXISTS (
      SELECT 1
      FROM dq_batch.batch_expected AS e
      WHERE e.batch_id = :batch_id
        AND e.dataset_id = p.dataset_id
        AND e.partition_key = p.partition_key
        AND e.source_complete IS TRUE
        AND e.source_snapshot_id <> ''
  )
RETURNING
    p.fencing_token,
    p.active_generation_id,
    p.publish_seq,
    p.lease_until;
```

If **0 rows** return, never assume the partition "succeeded": inputs may not be ready, another lease may be active, or the key may not exist. Inspect state with evidence. If 1 row returns, bind the token to generation/attempt metadata. Guard against `bigint` overflow via operational maintenance rather than letting it fail silently.

### 10.2. Lease Renewal Never Reclaims Ownership After Token Advances

```sql
UPDATE dq_batch.partition_inventory
SET lease_until = clock_timestamp()
    + INTERVAL '10 minutes'
WHERE dataset_id = :dataset_id
  AND partition_key = :partition_key
  AND fencing_token = :claimed_token
  AND lease_owner = :worker_id
  AND lease_until > clock_timestamp()
RETURNING fencing_token, lease_until;
```

0 rows returned → **ownership lost**; abort publication and mark private staging `ABANDONED` if permitted. Once a lease expires, a new worker claims a higher token. Enforce token verification **at every authoritative state transition**, not merely at job startup.

### 10.3. Creating a Generation After Claiming

Persist `generations` with the exact `claimed_fencing_token`, source snapshot, and policy version. If an earlier retry left a generation whose token is no longer current, **do not reuse it for publishing**. Retain staging/metadata for audit or checksum comparison by a fresh attempt, yet grant publication rights strictly under an active token and valid checks.

### 10.4. Race Conditions and Lease Limits

Worker A can:

1. Claim token 41 and read source snapshot S.
2. Freeze for longer than 10 minutes.
3. Worker B claims token 42 and builds/validates G2.
4. Worker A wakes up and finishes writing staging G1.

G1 exists physically, yet it **cannot flip the active pointer** once token 41 is obsolete. However, if A writes to shared tables **unchecked by token** or collides on the same staging path as B, publish-time fencing alone cannot protect staging. Isolate staging via **generation-specific paths**, immutability/checksums, access controls, and validation barriers on every shared write.

## 11. PostgreSQL: Profiling and Manifest Verification Before Publish

### 11.1. Key-Scoped Writes Avoid Appending Duplicates

On a finalized source snapshot, clean and classify events before inserting into `staged_orders`. Illustrative single-row insert:

```sql
INSERT INTO dq_batch.staged_orders (
    generation_id,
    source_record_id,
    amount_vnd,
    currency_code,
    source_payload_hash,
    parse_ok
) VALUES (
    :generation_id,
    :source_record_id,
    :amount_vnd,
    'VND',
    :source_payload_hash,
    :parse_ok
);
```

Inserting the same `source_record_id` twice inside one generation triggers a PK failure **instead of silently inflating rows**. When retrying a chunk, either start a new generation or replace the chunk transactionally after checking token and checkpoint. Never use `ON CONFLICT DO NOTHING` and report all records loaded: doing so hides conflicting payloads under the same key.

### 11.2. Staging Profiling

```sql
SELECT
    generation_id,
    COUNT(*) AS staged_rows,
    COUNT(DISTINCT source_record_id)
        AS distinct_logical_keys,
    COUNT(*) FILTER (WHERE parse_ok IS FALSE)
        AS parse_failed_rows,
    COUNT(*) FILTER (
        WHERE amount_vnd IS NULL
    ) AS missing_amount_rows,
    COUNT(*) FILTER (
        WHERE amount_vnd < 0
    ) AS negative_amount_rows,
    MIN(amount_vnd) AS min_amount_vnd,
    MAX(amount_vnd) AS max_amount_vnd,
    ROUND(AVG(amount_vnd), 2) AS mean_known_amount,
    PERCENTILE_CONT(0.5) WITHIN GROUP (
        ORDER BY amount_vnd
    ) AS median_known_amount
FROM dq_batch.staged_orders
WHERE generation_id = :generation_id
GROUP BY generation_id;
```

**Caveat:** `COUNT(DISTINCT ...)` over staging counts only logical keys **accepted into staging**, missing keys rejected upstream. True completeness needs a key-level expected manifest, raw receipt counts, quarantine counts, and a stable snapshot. Aggregates ignore `NULL`, so report missing counts separately.

### 11.3. Reconciling Counts Against Expectations, Not Observed

```sql
WITH observed AS (
    SELECT
        generation_id,
        COUNT(*)::bigint AS n_rows,
        COUNT(DISTINCT source_record_id)::bigint
            AS n_distinct_keys
    FROM dq_batch.staged_orders
    WHERE generation_id = :generation_id
    GROUP BY generation_id
)
SELECT
    e.batch_id,
    e.partition_key,
    e.source_complete,
    e.expected_logical_count,
    e.expected_distinct_keys,
    COALESCE(o.n_rows, 0) AS observed_rows,
    COALESCE(o.n_distinct_keys, 0)
        AS observed_distinct_keys,
    CASE
        WHEN e.source_complete IS DISTINCT FROM TRUE
          OR e.expected_logical_count IS NULL
          OR e.expected_distinct_keys IS NULL
            THEN 'INSUFFICIENT_DATA'
        WHEN COALESCE(o.n_rows, 0)
                <> e.expected_logical_count
          OR COALESCE(o.n_distinct_keys, 0)
                <> e.expected_distinct_keys
            THEN 'FAIL'
        ELSE 'PASS'
    END AS manifest_count_outcome
FROM dq_batch.generations AS g
JOIN dq_batch.batch_expected AS e
  ON e.batch_id = g.batch_id
 AND e.dataset_id = g.dataset_id
 AND e.partition_key = g.partition_key
LEFT JOIN observed AS o
  ON o.generation_id = g.generation_id
WHERE g.generation_id = :generation_id;
```

This assumes expected count reflects **eligible curated orders**, excluding separately tracked rejects/quarantine. When policy permits controlled rejects, reconcile raw, accepted, rejected, and quarantined counts via an explicit conservation equation rather than forcing `expected raw = accepted curated`.

**Key takeaway:** while `source_complete` is unverified, return `INSUFFICIENT_DATA` even if counts happen to match. Matching counts **do not prove matching keysets**: one missing key and one unexpected key cancel out. For high-risk data, reconcile full keysets/hashes or independent control totals.

### 11.4. Two Types of Discrepancies to Separate

| Scenario | Outcome / Interpretation |
| --- | --- |
| `expected = 5,000`, `received = 4,500`, source unsealed | U for completeness; await source readiness. |
| `expected = 5,000`, source sealed, `staged = 4,500` | Completeness FAIL across verified scope. |
| `expected = 0`, source sealed, `staged = 0` | Count can PASS; evaluate remaining rules for applicability. |
| `expected = NULL`, `staged = 0` | Never infer 0 expected from 0 observed; U / config gap. |
| `expected = 5,000`, `staged = 5,000`, yet 10 keys differ | Count PASS yet **key-set reconciliation FAIL**. |
| `expected = 5,000`, `staged = 5,000`, wrong value scale | Count PASS yet accuracy/semantics may FAIL. |
| `expected = 5,000`, `staged = 5,000`, rule job timed out | Completeness may PASS, yet quality gate lacks results. |

### 11.5. Key-Set Reconciliation

To pinpoint missing or unexpected keys, the manifest needs an authoritative key list or sealed source snapshot. Suppose illustrative view `source_expected_keys` holds `(generation_id, source_record_id)` (illustrative only, omitted from DDL above):

```sql
WITH missing AS (
    SELECT m.source_record_id
    FROM source_expected_keys AS m
    WHERE m.generation_id = :generation_id
      AND NOT EXISTS (
          SELECT 1
          FROM dq_batch.staged_orders AS s
          WHERE s.generation_id = m.generation_id
            AND s.source_record_id = m.source_record_id
      )
),
unexpected AS (
    SELECT s.source_record_id
    FROM dq_batch.staged_orders AS s
    WHERE s.generation_id = :generation_id
      AND NOT EXISTS (
          SELECT 1
          FROM source_expected_keys AS m
          WHERE m.generation_id = s.generation_id
            AND m.source_record_id = s.source_record_id
      )
)
SELECT 'MISSING' AS difference_kind, source_record_id
FROM missing
UNION ALL
SELECT 'UNEXPECTED', source_record_id FROM unexpected;
```

Zero differences are meaningful only if `source_expected_keys` comes from a **complete, trusted snapshot**, not a copy of staged keys. Independent keyset reconciliation combined with counts, hashes, and monetary control totals beats `COUNT(*)` alone.

## 12. PostgreSQL: From Rule Results to the Quality Gate

### 12.1. Never Treat "0 Results" as "0 Errors"

The rule catalog is frozen per generation. Missing results or worker timeouts must resolve as **unmeasured**, never ignored:

```sql
WITH effective_rules AS (
    SELECT
        e.generation_id,
        e.rule_id,
        e.mandatory,
        e.hard_gate,
        r.execution_status,
        r.quality_outcome,
        r.evidence_ref,
        CASE
            WHEN r.rule_id IS NULL
              OR r.execution_status IS DISTINCT FROM 'SUCCEEDED'
                THEN 'MISSING_RESULT'
            WHEN r.quality_outcome = 'NOT_APPLICABLE'
             AND r.applicability_verified IS TRUE
             AND NULLIF(BTRIM(r.evidence_ref), '') IS NOT NULL
                THEN 'NOT_APPLICABLE'
            WHEN r.quality_outcome IN ('PASS','FAIL')
             AND NULLIF(BTRIM(r.evidence_ref), '') IS NOT NULL
                THEN r.quality_outcome
            WHEN r.quality_outcome = 'INSUFFICIENT_DATA'
             AND NULLIF(BTRIM(r.reason_code), '') IS NOT NULL
                THEN 'INSUFFICIENT_DATA'
            ELSE 'MISSING_RESULT'
        END AS effective_outcome
    FROM dq_batch.expected_rules AS e
    LEFT JOIN dq_batch.rule_results AS r
      ON r.generation_id = e.generation_id
     AND r.rule_id = e.rule_id
    WHERE e.generation_id = :generation_id
)
SELECT
    generation_id,
    rule_id,
    mandatory,
    hard_gate,
    execution_status,
    quality_outcome,
    effective_outcome
FROM effective_rules
ORDER BY rule_id;
```

Examples:

| Rule | Execution | Trustworthy Outcome | Decision |
| --- | --- | --- | --- |
| `SOURCE_MANIFEST_COMPLETE` | `SUCCEEDED` | `PASS` | One piece of source readiness evidence. |
| `AMOUNT_VALID` | `SUCCEEDED` | `FAIL` | Block publication via hard gate. |
| `CUSTOMER_REFERENCE_EXISTS` | `SUCCEEDED` | U (reference unsealed) | Await reference; cannot PASS yet. |
| `UNIQUE_ORDER_KEY` | `TIMED_OUT` | No outcome yet | `MISSING_RESULT`; re-run rule. |
| `REALTIME_SLA` on approved backfill | `SUCCEEDED` | `NOT_APPLICABLE` with proof | Waive this specific SLA rule without waiving all timeliness checks. |

### 12.2. Evaluating the Generation Gate

```sql
WITH effective_rules AS (
    SELECT
        e.rule_id,
        e.mandatory,
        e.hard_gate,
        CASE
            WHEN r.rule_id IS NULL
              OR r.execution_status IS DISTINCT FROM 'SUCCEEDED'
                THEN 'MISSING_RESULT'
            WHEN r.quality_outcome = 'NOT_APPLICABLE'
             AND r.applicability_verified IS TRUE
             AND NULLIF(BTRIM(r.evidence_ref), '') IS NOT NULL
                THEN 'NOT_APPLICABLE'
            WHEN r.quality_outcome IN ('PASS','FAIL')
             AND NULLIF(BTRIM(r.evidence_ref), '') IS NOT NULL
                THEN r.quality_outcome
            WHEN r.quality_outcome = 'INSUFFICIENT_DATA'
             AND NULLIF(BTRIM(r.reason_code), '') IS NOT NULL
                THEN 'INSUFFICIENT_DATA'
            ELSE 'MISSING_RESULT'
        END AS effective_outcome
    FROM dq_batch.expected_rules AS e
    LEFT JOIN dq_batch.rule_results AS r
      ON r.generation_id = e.generation_id
     AND r.rule_id = e.rule_id
    WHERE e.generation_id = :generation_id
),
rule_gate AS (
    SELECT
        COUNT(*) AS expected_rule_count,
        COUNT(*) FILTER (
            WHERE effective_outcome = 'FAIL'
        ) AS verified_fail_count,
        COUNT(*) FILTER (
            WHERE hard_gate IS TRUE
              AND effective_outcome = 'FAIL'
        ) AS hard_fail_count,
        COUNT(*) FILTER (
            WHERE mandatory IS TRUE
              AND effective_outcome NOT IN (
                  'PASS','NOT_APPLICABLE'
              )
        ) AS mandatory_not_decided_count,
        COUNT(*) FILTER (
            WHERE effective_outcome IN (
                'MISSING_RESULT','INSUFFICIENT_DATA'
            )
        ) AS unknown_rule_count
    FROM effective_rules
)
SELECT
    expected_rule_count,
    verified_fail_count,
    hard_fail_count,
    mandatory_not_decided_count,
    unknown_rule_count,
    CASE
        WHEN expected_rule_count = 0
            THEN 'CONFIGURATION_GAP'
        WHEN hard_fail_count > 0
            THEN 'BLOCK_HARD_FAIL'
        WHEN verified_fail_count > 0
            THEN 'REVIEW_OTHER_VERIFIED_FAIL'
        WHEN mandatory_not_decided_count > 0
            THEN 'PENDING_EVIDENCE'
        WHEN unknown_rule_count > 0
            THEN 'PENDING_OPTIONAL_POLICY_DECISION'
        ELSE 'RULES_READY'
    END AS rule_gate_proposal
FROM rule_gate;
```

**Note:** `NOT_APPLICABLE` on a mandatory rule is accepted only with verified applicability proof. Some hard rules may **forbid N/A under policy**, requiring metadata checks. This query encodes a **conservative** policy: any FAIL triggers review, and any unapproved U/MISSING blocks release. Systems allowing partial publication must attach a documented waiver separating factual outcomes from risk acceptance.

### 12.3. Ready Source and Passing DQ Are Separate Gates

Promoting to `VALIDATED` requires all of:

- `batch_expected.source_complete = true` backed by provenance-checked snapshot/manifest.
- Defined `expected_logical_count` and `expected_distinct_keys`, reconciled against staging.
- Ready source keys, values, and references per rule requirements.
- Non-empty `expected_rules`, with mandatory and hard gates passing policy.
- Staging **`SEALED`** (no writer appending), immutable checksum and manifest stored.
- Worker holds the current lease/token, not an expired attempt right.

**Never declare "100% completeness" from `COUNT(*)` over received rows alone.** You need an expected source inventory and explicit seal confirmation.

## 13. PostgreSQL: Publishing a Generation via Compare-and-Swap

### 13.1. Why an Atomic Pointer?

Deleting active rows and re-inserting lets consumers observe an empty partition. Appending rows first and deleting old ones later lets consumers observe both G1 and G2 (double counting). With a pointer:

```text
Before COMMIT:  P -> G1
After COMMIT:   P -> G2
No visible intermediate mix for one partition.
```

In PostgreSQL, one transaction updates the pointer and inserts the outbox event atomically. Multi-partition reports needing cross-source atomic consistency for day D require repeatable-snapshot transactions or a shared publish set/epoch; per-partition pointers provide atomicity strictly at **partition level**.

### 13.2. Guarded Publication Transaction

**Service/procedure preconditions:** generation is `VALIDATED` for the planned input/manifest, expected-rule gate passed, staging is sealed, reconciliations PASSED, approval is valid, expected active generation matches plan, and lease/token is active.

```sql
BEGIN;

-- Step 1: lock partition pointer; read current version.
SELECT
    active_generation_id,
    publish_seq,
    fencing_token,
    lease_owner,
    lease_until
FROM dq_batch.partition_inventory
WHERE dataset_id = :dataset_id
  AND partition_key = :partition_key
FOR UPDATE;

-- Application/stored procedure verifies all preconditions
-- and generation's source snapshot / validation evidence.
-- If any condition fails: ROLLBACK.

-- Step 2: guarded CAS. IS NOT DISTINCT FROM handles
-- NULL expected_active_generation_id for initial publish.
UPDATE dq_batch.partition_inventory AS p
SET
    active_generation_id = :new_generation_id,
    publish_seq = p.publish_seq + 1,
    lease_owner = NULL,
    lease_until = NULL
FROM dq_batch.generations AS g
WHERE p.dataset_id = :dataset_id
  AND p.partition_key = :partition_key
  AND p.active_generation_id IS NOT DISTINCT
      FROM :expected_active_generation_id
  AND p.fencing_token = :claimed_token
  AND p.lease_owner = :worker_id
  AND p.lease_until > clock_timestamp()
  AND g.generation_id = :new_generation_id
  AND g.dataset_id = p.dataset_id
  AND g.partition_key = p.partition_key
  AND g.claimed_fencing_token = p.fencing_token
  AND g.generation_state = 'VALIDATED'
RETURNING
    p.active_generation_id, p.publish_seq;

-- Step 3: assert exactly one row updated.
-- The application binds the returned publish_seq.
-- If row count != 1: ROLLBACK, investigate conflict/lease.

-- Step 4: write publish event in SAME transaction.
INSERT INTO dq_batch.publish_outbox (
    event_id,
    dataset_id,
    partition_key,
    generation_id,
    publish_seq,
    event_type,
    payload
) VALUES (
    :publish_event_id,
    :dataset_id,
    :partition_key,
    :new_generation_id,
    :returned_publish_seq,
    'PARTITION_GENERATION_PUBLISHED',
    jsonb_build_object(
        'dataset_id', :dataset_id,
        'partition_key', :partition_key,
        'generation_id', :new_generation_id,
        'publish_seq', :returned_publish_seq
    )
);

UPDATE dq_batch.generations
SET generation_state = 'PUBLISHED'
WHERE generation_id = :new_generation_id
  AND generation_state = 'VALIDATED';

-- Assert exactly one row in final UPDATE too.
COMMIT;
```

**This is a transaction skeleton paired with application checks**, not a self-aborting standalone script when `UPDATE ... RETURNING` yields 0 rows. Production code must enforce **row-count assertions, approvals, gates, outbox writes, and state updates** inside a stored procedure or transaction coordinator that rolls back on any error. Never copy the SQL while ignoring the `ROLLBACK` comments.

### 13.3. Avoiding Double Publication of One Generation

Suppose the app times out after COMMIT and retries publishing the same `new_generation_id`:

1. Read the active pointer; if it **already references that generation** and the corresponding outbox/ledger entry matches `publish_seq`, confirm `ALREADY_PUBLISHED`.
2. If active points to another generation with a higher `publish_seq`, never overwrite it with the older generation; classify as `SUPERSEDED` or `STALE_PLAN` and audit.
3. If active still points to G1 while the lease expired or token rotated, do not publish using the stale token.
4. Never allocate a new `publish_seq` for an HTTP retry carrying the same `publish_event_id`.
5. For identical build fingerprints across distinct generations, verify policy and source snapshots rather than assuming publication from configuration hashes alone.

Outbox events deliver at-least-once; consumers track `event_id` and `(dataset_id, partition_key, publish_seq)` to prevent duplicate or out-of-order application.

### 13.4. Readers Query Only the Active Generation

```sql
SELECT
    p.dataset_id,
    p.partition_key,
    p.active_generation_id,
    p.publish_seq,
    s.source_record_id,
    s.amount_vnd,
    s.currency_code
FROM dq_batch.partition_inventory AS p
JOIN dq_batch.staged_orders AS s
  ON s.generation_id = p.active_generation_id
WHERE p.dataset_id = :dataset_id
  AND p.partition_key = :partition_key;
```

This implements **materialized versioned output**. Never bypass the active generation filter by scanning `staged_orders` directly, as that includes failed staging and historical runs. Multi-partition reports require repeatable-snapshot isolation or a pinned `published_dataset_snapshot_id` for cross-partition atomicity.

### 13.5. New Pointer Does Not Mean Downstream Tables Updated

`publish_seq = 42` on `curated.orders` may have committed while `daily_revenue` sits at seq 41. Track:

```text
source_generation_published = G2, seq 42
consumer = daily_revenue
consumer_applied_generation = G1, seq 41
consumer_state = LAGGING (or FAIL after its SLA)
```

End-to-end monitoring needs expected consumer sets, applied checkpoints, reconciliation proof, and independent deadlines. "Event delivered" alone does not prove downstream correctness.

## 14. Historical Partition Backfills and Late Data

### 14.1. Building a Backfill Run Plan

A disciplined plan specifies:

```text
reason: source_late / correction / transform_bug / policy_migration
tenant/source/partition list: explicit & approved
source snapshot / CDC checkpoint: immutable identifiers
business event-time range: explicit
source expected manifest version: verified
transform/schema/reference/rule versions: pinned
expected active generations: per partition
output dependencies: daily/weekly/rolling windows/consumers
parallelism/retry budget: bounded
publish gate: hard rules, coverage, owner
reconciliation checks: counts, distinct keys, hashes, totals
rollback/forward-fix: documented
```

Never run `WHERE business_date >= :start_date` while omitting `tenant/source`, especially when physical tables share multiple logical partitions.

### 14.2. Late Arrivals Often Need Two Measurements

Suppose day D closed at T0, yet the source emits late arrivals or corrections afterward. You must:

- **Update completeness/accuracy** for the new version from source snapshot S2.
- **Preserve historical timeliness evidence**: an event arriving past SLA actually happened late; backfilling never erases historical lateness.
- Keep `event_at` (business date) distinct from `ingested_at` (arrival date).
- Approve a **window-reopening policy**: may day D republish after T0, and who receives restatements?

Even if all records eventually land and current completeness is 100%, the pipeline still **FAILED timeliness in the original SLA period**. Never retroactively turn past SLA scores into PASS because a backfill finished.

### 14.3. Concurrent Backfills and Live Batches

If a live job produces G10 while a backfill builds G9 for the same partition:

1. Each worker holds its own snapshot/manifest and fencing token.
2. Active pointer CAS blocks stale plans from overwriting newer work.
3. Publish ordering policies must evaluate **authoritative input/source version**, effective dates, and approvals—not merely `created_at`.
4. If a backfill uses a newer transform over an older source snapshot, never blindly call it "newer" than the live batch.
5. Consumers rely on monotonic `publish_seq`; generation semantic correctness still rests on policy and evidence.

You may need to **rebase** the backfill: rebuild G11 from the newest source snapshot paired with the approved transform instead of pushing obsolete G9/G10.

### 14.4. Dependent Aggregation Windows

If a correction on day D touches `rolling_7d_total` computed over D..D+6, the backfill plan must identify **every affected output date**, checking calendar closing boundaries, grace windows, and filters. Weekly rollups may follow ISO weeks or custom business calendars—verify policy before assuming calendar math.

### 14.5. Snapshot + CDC Checkpoint for Full Reconstruction

When a consumer loses event history or a partition is corrupted:

1. Capture an immutable snapshot at a source/CDC-supported position `S`.
2. Build staging anchored at `S`.
3. Replay events strictly **after `S`** by offset/sequence with deduplication.
4. Confirm the target catches up to the publish-approved checkpoint.
5. Switch the active pointer via CAS, keeping a rollback horizon.

Taking a snapshot at offset 1000 yet replaying from 1100 drops 1001..1099. Replaying from before 1000 without idempotency double-counts. **Wall-clock timestamps cannot substitute for stable CDC positions.**

## 15. Java 17: Cause-Driven Recovery Decisions

The Java 17 snippet below is a **side-effect-free planner**. It does not touch PostgreSQL, brokers, or execute retries. Its purpose is mapping **failure evidence** to safe actions, separating "job failed" from "data FAILED," and halting attempts whose fencing token expired.

### 15.1. Failure and Action Model

```java
import java.util.Objects;

public final class BatchRecoveryPlanner {
    public enum FailureCause {
        TRANSIENT_INFRA,
        SOURCE_NOT_READY,
        SCHEMA_OR_CONTRACT,
        VERIFIED_DATA_QUALITY_FAIL,
        RESOURCE_EXHAUSTED,
        PARTIAL_STAGING,
        PUBLISH_OUTCOME_UNCERTAIN,
        CONSUMER_LAG_OR_GAP,
        HISTORICAL_CORRECTION,
        UNKNOWN
    }

    public enum Action {
        RETRY_SAME_SNAPSHOT,
        WAIT_FOR_SOURCE,
        FIX_CONTRACT_AND_REPROCESS,
        QUARANTINE_AND_REMEDIATE,
        SPLIT_OR_RESIZE_JOB,
        NEW_FENCED_GENERATION,
        CHECK_PUBLISH_LEDGER,
        REPLAY_OR_REBUILD_CONSUMER,
        PLAN_PARTITION_BACKFILL,
        STOP_STALE_WORKER,
        REQUIRES_MANUAL_TRIAGE,
        EXHAUSTED_RETRY_BUDGET
    }

    public record RecoveryContext(
        String partitionKey,
        String sourceSnapshotId,
        String transformVersion,
        String ruleSetVersion,
        FailureCause failureCause,
        boolean sourceReady,
        boolean inputSnapshotImmutable,
        boolean operationIdempotent,
        boolean sideEffectsAlreadyReconciled,
        long claimedFencingToken,
        long currentFencingToken,
        int attemptsSoFar,
        int maxAttempts
    ) {}

    public record Decision(
        Action action,
        String reasonCode,
        boolean autoRetryAllowed
    ) {}

    public static Decision decide(RecoveryContext c) {
        Objects.requireNonNull(c, "context");

        if (blank(c.partitionKey())
                || blank(c.sourceSnapshotId())
                || blank(c.transformVersion())
                || blank(c.ruleSetVersion())
                || c.failureCause() == null
                || c.claimedFencingToken() <= 0
                || c.currentFencingToken() <= 0
                || c.attemptsSoFar() < 0
                || c.maxAttempts() < 1) {
            return out(
                Action.REQUIRES_MANUAL_TRIAGE,
                "INVALID_OR_UNTRUSTED_RECOVERY_CONTEXT",
                false
            );
        }

        if (c.claimedFencingToken()
                != c.currentFencingToken()) {
            return out(
                Action.STOP_STALE_WORKER,
                "FENCING_TOKEN_REVOKED",
                false
            );
        }

        if (c.failureCause()
                == FailureCause.PUBLISH_OUTCOME_UNCERTAIN) {
            // Timeout can occur AFTER commit; check ledger first.
            return out(
                Action.CHECK_PUBLISH_LEDGER,
                "MUST_VERIFY_ACTIVE_POINTER_AND_OUTBOX",
                false
            );
        }

        if (c.failureCause()
                == FailureCause.CONSUMER_LAG_OR_GAP) {
            return out(
                Action.REPLAY_OR_REBUILD_CONSUMER,
                "SOURCE_GENERATION_MAY_ALREADY_BE_CORRECT",
                false
            );
        }

        if (!c.sourceReady()) {
            return out(
                Action.WAIT_FOR_SOURCE,
                "SOURCE_MANIFEST_OR_WATERMARK_NOT_READY",
                false
            );
        }

        return switch (c.failureCause()) {
            case TRANSIENT_INFRA ->
                decideTransientRetry(c);

            case SOURCE_NOT_READY ->
                out(
                    Action.WAIT_FOR_SOURCE,
                    "SOURCE_CLOSED_FLAG_NEEDS_VERIFICATION",
                    false
                );

            case SCHEMA_OR_CONTRACT ->
                out(
                    Action.FIX_CONTRACT_AND_REPROCESS,
                    "REQUIRES_VERSIONED_TRANSFORM_OR_SCHEMA",
                    false
                );

            case VERIFIED_DATA_QUALITY_FAIL ->
                out(
                    Action.QUARANTINE_AND_REMEDIATE,
                    "VERIFIED_RULE_FAILURE_IS_NOT_RETRYABLE",
                    false
                );

            case RESOURCE_EXHAUSTED ->
                out(
                    Action.SPLIT_OR_RESIZE_JOB,
                    "REPLAN_CHUNKS_OR_RESOURCE_LIMITS",
                    false
                );

            case PARTIAL_STAGING ->
                out(
                    Action.NEW_FENCED_GENERATION,
                    "DO_NOT_APPEND_TO_UNTRUSTED_PARTIAL_STAGE",
                    false
                );

            case HISTORICAL_CORRECTION ->
                out(
                    Action.PLAN_PARTITION_BACKFILL,
                    "INCLUDE_DEPENDENT_OUTPUTS_AND_APPROVAL",
                    false
                );

            case UNKNOWN ->
                out(
                    Action.REQUIRES_MANUAL_TRIAGE,
                    "NO_CONFIRMED_FAILURE_CAUSE",
                    false
                );

            case PUBLISH_OUTCOME_UNCERTAIN,
                 CONSUMER_LAG_OR_GAP ->
                throw new IllegalStateException(
                    "Handled before switch");
        };
    }

    private static Decision decideTransientRetry(
        RecoveryContext c
    ) {
        if (c.attemptsSoFar() >= c.maxAttempts()) {
            return out(
                Action.EXHAUSTED_RETRY_BUDGET,
                "RETRY_BUDGET_EXHAUSTED",
                false
            );
        }
        if (!c.inputSnapshotImmutable()
                || !c.operationIdempotent()
                || !c.sideEffectsAlreadyReconciled()) {
            return out(
                Action.REQUIRES_MANUAL_TRIAGE,
                "RETRY_PRECONDITIONS_NOT_MET",
                false
            );
        }
        return out(
            Action.RETRY_SAME_SNAPSHOT,
            "BOUNDED_RETRY_WITH_BACKOFF",
            true
        );
    }

    private static Decision out(
        Action action, String reason, boolean retry
    ) {
        return new Decision(action, reason, retry);
    }

    private static boolean blank(String s) {
        return s == null || s.isBlank();
    }
}
```

### 15.2. Safety Conditions of the Planner

| Input | Action | Why |
| --- | --- | --- |
| `TRANSIENT_INFRA`, source ready, immutable, idempotent, current token, budget left | `RETRY_SAME_SNAPSHOT` | Safe rerun over identical input/version. |
| `TRANSIENT_INFRA` with unverified side effects | `REQUIRES_MANUAL_TRIAGE` | Operation might have committed partially. |
| `PUBLISH_OUTCOME_UNCERTAIN` after timeout | `CHECK_PUBLISH_LEDGER` | Unknown whether COMMIT succeeded. |
| `SOURCE_NOT_READY`, manifest unsealed | `WAIT_FOR_SOURCE` | Retries cannot synthesize missing source data. |
| `VERIFIED_DATA_QUALITY_FAIL` | `QUARANTINE_AND_REMEDIATE` | Truly bad data will not turn valid on retry. |
| `SCHEMA_OR_CONTRACT` | `FIX_CONTRACT_AND_REPROCESS` | Needs a new versioned logic/contract fix. |
| `PARTIAL_STAGING` | `NEW_FENCED_GENERATION` | Avoids appending onto broken partial staging. |
| `CONSUMER_LAG_OR_GAP` | `REPLAY_OR_REBUILD_CONSUMER` | Avoids tampering with valid source output. |
| `HISTORICAL_CORRECTION` | `PLAN_PARTITION_BACKFILL` | Needs dependency graph, rebaseline, approval. |
| Current token differs from worker token | `STOP_STALE_WORKER` | Stale worker lost publish rights. |
| Retry budget exhausted | `EXHAUSTED_RETRY_BUDGET` | Page owner rather than looping infinitely. |

### 15.3. What `decide` Does Not Prove by Itself

- `sourceReady = true` is reliable only when backed by verified manifest/watermark checks; callers must not hard-code it.
- `sideEffectsAlreadyReconciled = true` requires evidence from ledgers, inboxes, or external providers—not merely "request dispatched."
- On an actual retry, workers must **claim a fresh fencing token** or act inside a valid active lease. The planner does not mint tokens.
- `NEW_FENCED_GENERATION` requires isolating obsolete staging so stale attempts cannot regain publish eligibility.
- Retry budgets require **exponential backoff + jitter**, total elapsed caps, overload protection, and cancellation; the planner supplies policy, not scheduling.
- `HISTORICAL_CORRECTION` requires owner confirmation of source truth and scope; an anomaly alone does not prove a source correction.
- Never use `double` for money; this Java example handles metadata/decisions only. Monetary/FX math must use `BigDecimal` with approved rounding policies.

### 15.4. Essential Java Test Cases

```text
1. transient + immutable + idempotent -> RETRY_SAME_SNAPSHOT
2. same event after unknown publish commit -> CHECK_PUBLISH_LEDGER
3. token 41 vs current 42 -> STOP_STALE_WORKER
4. source incomplete -> WAIT_FOR_SOURCE
5. hard DQ FAIL -> QUARANTINE_AND_REMEDIATE
6. schema changed -> FIX_CONTRACT_AND_REPROCESS
7. staging partial -> NEW_FENCED_GENERATION
8. consumer checkpoint gap -> REPLAY_OR_REBUILD_CONSUMER
9. backdated source correction -> PLAN_PARTITION_BACKFILL
10. retry attempts exhausted -> EXHAUSTED_RETRY_BUDGET
11. missing snapshot/policy version -> REQUIRES_MANUAL_TRIAGE
12. non-idempotent external side effect -> no automatic retry
```

## 16. SQL and Monitoring KPIs Across Expected Partitions

### 16.1. Never Build Dashboards Solely From Partitions That Ran

For every batch, start from `batch_expected` so missing sources remain visible:

```sql
SELECT
    e.batch_id,
    e.dataset_id,
    e.partition_key,
    e.source_snapshot_id,
    e.source_complete,
    e.expected_logical_count,
    e.expected_by,
    p.active_generation_id,
    p.publish_seq,
    g.batch_id AS active_generation_batch,
    g.generation_state AS active_generation_state,
    CASE
        WHEN e.source_complete IS DISTINCT FROM TRUE
            THEN 'SOURCE_NOT_READY'
        WHEN e.expected_logical_count IS NULL
            THEN 'EXPECTED_COUNT_UNKNOWN'
        WHEN g.generation_id IS NULL
            THEN 'NO_ACTIVE_GENERATION'
        WHEN g.batch_id IS DISTINCT FROM e.batch_id
            THEN 'CURRENT_BATCH_NOT_PUBLISHED'
        WHEN g.source_snapshot_id
                IS DISTINCT FROM e.source_snapshot_id
            THEN 'SOURCE_SNAPSHOT_MISMATCH'
        WHEN g.generation_state <> 'PUBLISHED'
            THEN 'ACTIVE_GENERATION_NOT_FINAL'
        ELSE 'PUBLISHED_FOR_BATCH'
    END AS partition_progress
FROM dq_batch.batch_expected AS e
JOIN dq_batch.partition_inventory AS p
  ON p.dataset_id = e.dataset_id
 AND p.partition_key = e.partition_key
LEFT JOIN dq_batch.generations AS g
  ON g.generation_id = p.active_generation_id
WHERE e.batch_id = :batch_id
ORDER BY e.dataset_id, e.partition_key;
```

`CURRENT_BATCH_NOT_PUBLISHED` need not halt operations if policy allows serving the previous batch's active generation temporarily. Yet for **batch progress tracking**, this batch is incomplete. Likewise, an empty `batch_expected` table does not imply "zero expected partitions": reconcile against the independent schedule and source registry.

### 16.2. Source Readiness and Publish Coverage Ratios

```sql
WITH progress AS (
    SELECT
        e.batch_id,
        e.partition_key,
        e.source_complete,
        e.expected_logical_count,
        CASE
            WHEN g.generation_id IS NOT NULL
             AND g.batch_id = e.batch_id
             AND g.source_snapshot_id
                 = e.source_snapshot_id
             AND g.generation_state = 'PUBLISHED'
                THEN 1 ELSE 0
        END AS current_batch_published
    FROM dq_batch.batch_expected AS e
    JOIN dq_batch.partition_inventory AS p
      ON p.dataset_id = e.dataset_id
     AND p.partition_key = e.partition_key
    LEFT JOIN dq_batch.generations AS g
      ON g.generation_id = p.active_generation_id
    WHERE e.batch_id = :batch_id
)
SELECT
    COUNT(*) AS expected_partitions,
    COUNT(*) FILTER (
        WHERE source_complete IS TRUE
    ) AS source_ready_partitions,
    COUNT(*) FILTER (
        WHERE expected_logical_count IS NULL
    ) AS unknown_expected_count_partitions,
    COALESCE(SUM(current_batch_published), 0)
        AS published_partitions,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE source_complete IS TRUE
        ) / NULLIF(COUNT(*),0), 2
    ) AS source_ready_coverage_percent,
    ROUND(
        100.0 * COALESCE(
            SUM(current_batch_published),0
        ) / NULLIF(COUNT(*),0), 2
    ) AS current_batch_publish_coverage_percent
FROM progress;
```

**These are partition-level coverage ratios**, not row completeness, consumer reconciliation, or record accuracy rates. If expected partitions equal 0 due to a missing manifest, `NULL` is proper—never coerce to 100%. Because partition sizes vary widely, also track expected logical-key coverage per policy (never weighting only by observed counts when sources are missing).

### 16.3. Additional Operational KPIs

| KPI | Denominator and Unit | When Useful |
| --- | --- | --- |
| `source_arrival_coverage` | Received expected logical keys / expected keys, per snapshot. | Catches missing sources or partitions. |
| `staging_reconciliation_coverage` | Expected keys matching staged key/payload / expected keys. | Catches drops or broken transforms. |
| `DQ_rule_decision_coverage` | Mandatory rule instances with P/F / mandatory applicable instances. | Prevents publishing when rules time out or return U. |
| `retry_rate` | Extra attempts / batches or logical partition jobs. | Execution health signal. |
| `first_attempt_success_share` | Jobs succeeding on first attempt / expected jobs. | Prevents retries from hiding instability. |
| `recoverable_failure_share` | Recoverable incidents / confirmed execution failures. | Evaluates retry/recovery design. |
| `quarantine_record_rate` | Quarantined logical records / raw expected logical records. | Separates data errors from job failures. |
| `active_generation_freshness` | Time from source watermark/effective time to active publish. | SLA / timeliness check. |
| `publish_cas_conflict_rate` | Rejected CAS calls / publish attempts. | Surfaces concurrent reruns and stale workers. |
| `consumer_checkpoint_lag` | Pending `publish_seq` / required consumer per partition. | Checks downstream consistency. |
| `full_end_to_end_coverage` | Reconciled expected partition-consumer obligations / total expected. | Measures true completion. |
| `backfill_latency` | Time from approval/readiness to validated/published/reconciled. | Tracks recovery stage durations. |
| `incident_reopen_share` | Reopened incidents / resolved incidents per cohort. | Evaluates fix durability. |

**Never conflate** retry count with bad-record count: a job can retry 5 times across 1,000,000 spotless records, while a job succeeding on try 1 can hold 100,000 bad records.

### 16.4. Alert by Root Cause, Not Just "Batch Failed"

| Alert | Trigger Condition | Action |
| --- | --- | --- |
| `SOURCE_NOT_READY_OVER_SLA` | Expected source still incomplete past deadline. | Inspect producer/manifest; update timeliness rule. |
| `RETRY_BUDGET_EXHAUSTED` | Attempt count exceeds policy cap. | Investigate root cause; stop infinite retries. |
| `STAGING_PARTIAL_OR_UNSEALED` | Missing chunk receipts/manifests. | Quarantine staging; launch new generation/restart. |
| `VALIDATION_MISSING` | Expected rule lacks result row. | Rerun QA worker; block publish. |
| `HARD_DQ_FAILURE` | Hard rule FAIL backed by evidence. | Remediate/quarantine; await owner decision. |
| `STALE_FENCING_TOKEN` | Lease token rotated underneath worker. | Block stale publish; log conflict investigation. |
| `PUBLISH_OUTBOX_STALLED` | Publish committed while event remains undispatched. | Retry relay; check outbox backlog. |
| `CONSUMER_BEHIND_SLA` | Consumer checkpoint trails `publish_seq` past SLA. | Replay/rebuild consumer and reconcile. |
| `SCHEMA_OR_METRIC_DRIFT` | Source/transform versions diverge from contract. | Analyze semantics; do not blindly label valid change as bad data. |
| `BACKFILL_DEPENDENCY_GAP` | Curated published while aggregates remain stale. | Recompute dependents; keep incident open. |

**When one root cause triggers multiple alerts**, deduplicate and group by incident ID, source, partition, and transform version rather than firing a million pages for one bug.

## 17. Operational Runbook for Retries and Backfills

### 17.1. Preflight

1. Confirm `batch_id`/`dataset_id`/`partition_key`, tenant, source, and business date per business calendar.
2. Read the locked manifest: source snapshot ID, watermark, expected keys/counts, versions, and owner.
3. Classify the failure: execution, missing source, DQ FAIL, schema, publish, or downstream.
4. Inspect source, active generation, outbox, and attempts to determine whether COMMIT succeeded prior to timeout.
5. Map dependent derived outputs and risk tier before locking scope.
6. Never start a backfill without confirmed source truth and approved policy changes.

### 17.2. Recovery

1. Transient error + proven idempotency → bounded retry with backoff keeping identical inputs, transforms, and rules.
2. Incomplete source → WAIT, monitor SLA and recheck; never fabricate expected = 0.
3. Partial staging → cancel/mark abandoned, claim a new token, and build a fresh independent generation.
4. DQ FAIL → quarantine and fix at source/transform owner; revalidate on a new snapshot.
5. Historical change → approve backfill plan and dependents; build isolated staging rather than deleting live data.
6. Uncertain publish → inspect ledger, pointer, and outbox prior to retrying.
7. Consumer lag → replay/rebuild consumer without forcing valid sources to reprocess.

### 17.3. Validation and Publish

1. Seal staging and verify chunk receipts, checksums, and expected manifest.
2. Profile NULLs, distinct keys, ranges, units, currency, duplicates, and source arrival.
3. Reconcile counts **plus keysets and control totals** against a trusted snapshot.
4. Execute every expected DQ rule, recording P/F/U/N/A with evidence alongside execution status.
5. Verify cross-partition dependencies, uniqueness/business constraints, and hard gates.
6. Publish via CAS/fencing and atomic outbox; never truncate or append directly onto live tables.
7. Confirm `publish_seq`, active generation, and outbox events; never log `SUCCESS` solely from "publish requested."

### 17.4. Post-Publish

1. Reconcile required consumers against `publish_seq`, checkpoints, and semantic correctness.
2. Rebuild affected daily/weekly/rolling aggregates, features, caches, and reports, issuing restatements as needed.
3. Check SLAs/timeliness at both source and target milestones; preserve historical lateness records.
4. Compute full coverage against the expected manifest, exposing remaining U, MISSING, or gaps.
5. Document RCA across source, transform, infra, and validation/monitoring gaps.
6. Harden defenses via contract tests, failure injection, replay/idempotency tests, and runbook updates.
7. Close incidents only with owner sign-off and evidence per closure policy; retain failed attempt history.

## 18. Design Traps and Resilience Testing

### 18.1. Common Anti-Patterns

| Anti-Pattern | Consequence | Replacement |
| --- | --- | --- |
| Live `DELETE/INSERT` across multiple transactions. | Readers observe 0, missing, or duplicate rows. | Immutable generation + atomic pointer. |
| Rerunning a job while silently swapping input snapshot. | Cannot reconcile before vs after. | Pin snapshot/version or open a new reprocess plan. |
| Blindly appending to old staging after timeout. | Duplicate chunks/records or mixed attempts. | New generation; idempotent fenced chunks. |
| Lacking an expected partition manifest. | Silent sources disappear from dashboards. | Independent inventory + `batch_expected`. |
| Using `MAX(ingested_at)` to prove source completeness. | One fresh source masks a stalled source. | Scoped source watermark and expected IDs. |
| Conflating data FAIL with worker TIMEOUT. | Wrongfully quarantining valid data; wrong recovery tactic. | Separate quality outcome from execution status. |
| Treating missing rule results as PASS. | Inflated scores; unvetted release. | `LEFT JOIN expected_rules` + missing-result handling. |
| Marking N/A when reference is missing. | Drops critical rules from denominator. | `INSUFFICIENT_DATA` + owner/recheck. |
| Omitting version fencing. | Stale worker overwrites newer publish. | Monotonic token + CAS. |
| Retrying publish after client timeout without ledger check. | Increments `publish_seq` or emits duplicate events. | Check active pointer/outbox; idempotent response. |
| Comparing `COUNT(*)` alone. | Missing and extra keys cancel out; values wrong. | Keysets, checksums/control totals, accuracy rules. |
| Minting new IDs on every retry. | Same logical record turns into duplicates. | Stable source/business IDs and generation-scoped staging. |
| Rerunning every date to fix one day. | High cost and unintended overwrite risk. | Impact graph + exact affected partitions/outputs. |
| Rebuilding day D while skipping rolling windows. | Features and aggregates diverge. | Dependency-aware backfill. |
| Treating consumer ACK as downstream correctness. | Caches/aggregates hold stale or wrong payloads. | Verify applied seq, content reconciliation, checkpoints. |
| Purging failed attempts. | Cannot measure first-pass stability or run RCA. | Append-only attempt/decision ledger. |
| Auto-retrying permanent schema errors infinitely. | Overload and DLQ spam without fixing root cause. | Retry taxonomy + bounded budget. |
| Rerun triggering external side effects twice. | Double-charging or duplicate emails. | Dedicated idempotency / compensation. |
| Rolling back pointer and deleting new outputs blindly. | Drops valid data and breaks external state alignment. | Approved roll-forward / rollback protocol. |
| Evaluating rules only on accepted rows. | Quarantine and missing source drop out of coverage. | Expected, raw, accepted, and quarantine accounting. |

### 18.2. Failure-Injection Scenarios

Every DATA_QUALITY team should periodically test these scenarios against safe test data and snapshots:

1. **Crash pre-staging commit:** generation stays unsealed; rerun produces zero duplicates.
2. **Crash post-staging commit, pre-checkpoint update:** chunk retry avoids double-counting.
3. **Crash post-validation, pre-publish:** generation stays invisible on active views.
4. **Crash post-publish COMMIT, pre-ACK:** retry returns `ALREADY_PUBLISHED` when ledger matches.
5. **Relay delivers publish event twice:** consumer inbox/dedupe blocks duplicate side effects.
6. **Worker A stalls past lease, B claims new token:** A's publish attempt is rejected.
7. **Source B vanishes completely:** batch coverage drops rather than reporting SUCCESS.
8. **Rule worker times out:** `MISSING_RESULT` surfaces; gate refuses to auto-PASS.
9. **Confirmed accuracy rule FAIL:** bounded infra retries never clear the FAIL.
10. **Equal-count key swap:** reconciliation catches both missing and unexpected IDs.
11. **Event v9 arrives before v8:** consumer handles gaps per contract.
12. **Backfill D collides with live job D:** CAS/fencing blocks stale overwrites.
13. **Source switches unit/currency silently:** semantic contracts and accuracy rules halt bad output.
14. **Reprocess D without rebuilding rolling window:** dependency check blocks incident closure.
15. **Valid source batch yet consumer loses checkpoint:** replay consumer without altering valid source.

### 18.3. Proving Retries Actually Created Zero Duplicates

A test must compare **identical logical keysets**, not counts alone:

```text
Input S, transform V:
  first run => G1
  transient failure => retry => G2

Expected:
  key_set(G1) == key_set(G2)
  canonical_content_hash(G1) == canonical_content_hash(G2)
  source_snapshot_id == S
  transform_version == V
  one active generation per partition at a time
  no duplicate consumer effect for repeated publish event
```

When transforms emit non-deterministic metadata like `processed_at`, separate semantic content hash fields from technical execution metadata instead of demanding whole-file byte identity across harmless timestamp differences. **Business-relevant outputs** must remain deterministic for identical inputs/policies, with any allowed variance controlled.

### 18.4. Before/After Retry Numbers Can Mislead

A report states:

```text
Before retry: 500 invalid / 10,000 observed = 5%
After retry:  50 invalid / 8,000 observed = 0.625%
```

You cannot claim an 8× quality improvement if 2,000 records vanished from input after retry. Compare across:

- Identical `expected logical keys` (10,000) or identical locked cohort.
- Counts of absent, quarantined, duplicate, unknown, N/A, and missing-rule records.
- Identical `rule_set_version`, transform, normalization, and reference versions.
- Identical grain, source snapshot time, and business calendar.
- Source readiness and deadlines.

"Fewer error counts" is merely a **signal**; claiming real quality improvement requires proving completeness was never traded for superficial validity.

## 19. Practice Exercises With Solutions

### Exercise 1 — Classify Four Partitions

A batch contains A: 5,000/5,000 PASS; B: 2,200/3,000 source unsealed; C: 2,000/2,000 staging timeout; D: 1,000/1,000 verified contract code violations.

**Answer:** A can publish once rules and consumer policies clear; B is `INSUFFICIENT_DATA` for completeness until source seals (evaluate timeliness separately if past SLA); C is an execution failure, safe to retry on the frozen snapshot/policy after inspecting staging; D is a verified DQ FAIL requiring quarantine/remediation, **never** unbounded retries.

### Exercise 2 — `COUNT(*)` Is Insufficient

The manifest expects keys `A,B,C,D`. Staging holds `A,B,C,X`. Both have four rows.

**Answer:** Counts match, yet keyset reconciliation yields `MISSING = D` and `UNEXPECTED = X`. ID completeness/consistency **failed**; never publish from `COUNT(*)` alone.

### Exercise 3 — Unsealed Source With Matching Count

Expected count is estimated at 5,000 while `source_complete = false`; staging also holds 5,000.

**Answer:** Completeness cannot PASS yet because the expectation is not reliably sealed; late corrections or replacements may still arrive. Keep U, monitor manifest/watermark, and never treat matching counts as source finality proof.

### Exercise 4 — Empty Staging Table

Under an approved calendar, Source A is closed on Sundays with sealed manifest `expected = 0`; Source B's sealed manifest expects 2,000 yet staging has 0.

**Answer:** A can PASS count reconciliation while amount/mean rules resolve to N/A or U per applicability; B **FAILS** completeness once snapshots are sealed. Never lump both under "zero rows = FAIL."

### Exercise 5 — Choose Retry vs Reprocess

| Scenario | Answer |
| --- | --- |
| Worker drops network reading snapshot S; staging unpublished. | Bounded retry on identical snapshot/policy after state inspection. |
| Producer schema changed; current parser breaks. | Fix parser/contract version + reprocess. |
| 10% of source partition arrives late. | Await source closure; then open new plan/backfill. |
| Verified accuracy hard rule FAILS against receipts. | Remediate/quarantine; no auto-retry. |
| Source output valid; consumer cache missed latest seq. | Replay/rebuild consumer. |
| Transform `v5` bug impacted five days. | Rebuild affected partitions under approved `v6`; rebuild dependents. |

### Exercise 6 — Publish Timeout Post-COMMIT

Client missed ACK. Active pointer already moved `P → G2` and outbox holds `event_id = E2`.

**Answer:** Return `ALREADY_PUBLISHED` once generation, `publish_seq`, and decision match; do not bump seq, rerun source, or emit another logical event. The outbox relay may redeliver; consumer inbox deduplicates.

### Exercise 7 — Lease A Expires

A claims token 41 and stalls. B claims token 42 and publishes G2. A wakes up and tries publishing G1.

**Answer:** CAS requiring `p.fencing_token = 41` fails; A must halt. Checking leases only at job startup is insufficient; check tokens at the **commit boundary**.

### Exercise 8 — Reuse the Same Generation on Every Retry?

The first chunk run processes 100 rows and crashes after inserting 50. The retry runs `INSERT` for all 100 rows into the same staging generation.

**Answer:** This triggers PK conflicts, duplicates, or wrong counts. Safer options are minting a new generation, or transactional atomic chunk replacement keyed by `chunk_id` with durable checkpoints and fencing. Never run `ON CONFLICT DO NOTHING` and assume all 100 rows match current payloads.

### Exercise 9 — Backfilling by Business Date

An order has `event_at = 2026-12-09` and `ingested_at = 2026-12-11`. Revenue aggregates follow `business_date` in `Asia/Ho_Chi_Minh`.

**Answer:** Derive `business_date` per contract/timezone; if it maps to Dec 09, reload partition Dec 09 and dependent outputs/windows. Never drop it into Dec 11 simply due to ingestion date. Evaluate timeliness separately if past SLA.

### Exercise 10 — Rolling Window

A metric `rolling_7d_spend` on day `t` sums data from `t−6..t`. A correction hits day D.

**Answer:** Dependent outputs across **D..D+6** can shift (subject to closing boundaries/filters). Schedule rebuilds for those affected output dates once day D passes its gate rather than reloading only day D of the fact table.

### Exercise 11 — SQL Coverage Calculation

A batch manifest expects 12 partitions: 10 have `source_complete = true`, and 9 hold active generations matching the current batch/snapshot.

```text
source_ready_coverage = 10/12 ≈ 83.33%
current_batch_publish_coverage = 9/12 = 75%
```

**Answer:** Do not report `9/9 = 100%` while three partitions lack output. If `batch_expected` itself dropped two partitions due to catalog bugs, reconcile the expected inventory independently before trusting denominator 12.

### Exercise 12 — SQL Catching Missing Rules

Generation G has expected rules `R1, R2, R3`. Actual outcomes show `R1 = PASS`, `R3 = NOT_APPLICABLE` lacking proof, and `R2` missing a result row.

**Answer:** R1 PASSES if backed by valid evidence; R2 is `MISSING_RESULT`; R3 **cannot be treated as N/A** in scoring without applicability evidence—it stays unknown/invalid-result. The quality gate fails even though zero explicit FAILs were logged.

### Exercise 13 — Two Copies Wrong Together

Both the source snapshot and staged output record amounts ×10; control totals match cleanly.

**Answer:** Automated consistency between the two copies may PASS, yet accuracy FAILS when reconciled against authoritative receipts/business truth. **Agreement is not truth.**

### Exercise 14 — Running the Java Planner

Verify branches of `BatchRecoveryPlanner`:

1. `TRANSIENT_INFRA`, current token, immutable input, idempotent, retries left → `RETRY_SAME_SNAPSHOT`.
2. Publish timeout with uncertain commit → `CHECK_PUBLISH_LEDGER`.
3. Token 41 vs current 42 → `STOP_STALE_WORKER`.
4. `SOURCE_NOT_READY` → `WAIT_FOR_SOURCE`.
5. `VERIFIED_DATA_QUALITY_FAIL` → `QUARANTINE_AND_REMEDIATE`.
6. `SCHEMA_OR_CONTRACT` → `FIX_CONTRACT_AND_REPROCESS`.
7. `PARTIAL_STAGING` → `NEW_FENCED_GENERATION`.
8. Consumer gap → `REPLAY_OR_REBUILD_CONSUMER`.
9. Retry budget exhausted → `EXHAUSTED_RETRY_BUDGET`.

**Note:** the planner executes no transactions; executors must re-verify tokens and active pointers under locks prior to every commit.

### Exercise 15 — Backfill vs Live Batch Race

A backfill builds from snapshot S1 while a live batch has already published newer S2. The backfill has a higher transform version over older S1.

**Answer:** Never decide "newer" purely by transform version or job start timestamp. CAS/fencing blocks blind overwrites; owners must inspect input/version semantics, potentially rebasing the backfill onto S2 + new transform to mint the next generation. Never roll back valid S2 merely because a backfill took longer.

### Exercise 16 — End-to-End Scenario

A source switches `currency_code` from USD to VND while the transform stays unchanged, corrupting 2,000 orders across partitions D1..D3. Across the 3 partitions, D2 also lacks 300 source IDs; the pipeline published D1 and D3 while D2 timed out. Design a recovery plan covering:

1. **Classification:** separate the semantic/accuracy transform bug, missing D2 source data, and D2 execution timeout.
2. **Scope:** every source/tenant/partition under the mapping by effective date—not solely the 2,000 alerted records.
3. **Source:** verify raw truth and currency policy; never alter valid source inputs.
4. **Fix:** versioned transform and approved unit/FX rules; keep raw snapshots and build new generations.
5. **D2:** await complete manifest/expected IDs; if past SLA, record timeliness FAIL per policy rather than calling timeout an accuracy failure.
6. **Validation:** keysets, raw-to-curated amounts, reference rates, nulls/validity, duplicate/retry checks, totals, and cross-partition rules.
7. **Publish:** stage + seal + quality gate + fencing/CAS + outbox; never wipe live D1/D3 prematurely.
8. **Dependents:** recompute daily/weekly/rolling aggregates, caches, and reports; verify consumer checkpoints/seqs.
9. **Metrics:** expected partitions, record coverage, U/Missing, verified FAIL, reprocessing lag, and full reconciliation coverage.
10. **RCA:** currency semantic contracts, schema compatibility tests, pre-publish reconciliations, and source-completeness monitors.

**Closure criteria:** every record/partition in the impact manifest reaches a policy-approved resolution; mandatory rules carry evidence; required outputs/consumers reach target checkpoints; owners accept residual risks with audit trails. Never close merely because three workers exited `0`.

## 20. Operational Checklists and Key Takeaways

### 20.1. Pre-Rerun Checklist

- [ ] Locked exact `dataset/batch/tenant/source/partition` per business calendar, never substituting ingest date for event date.
- [ ] Obtained independent manifest with expected partitions/keys/counts, source snapshot, and watermark.
- [ ] Classified cause as retryable, permanent, or unknown; never loop retries on confirmed DQ FAILs.
- [ ] Scoped affected partitions and derived outputs via impact graph and approvals.
- [ ] Pinned immutable snapshot, transform, rule, schema, and reference versions.
- [ ] Separated `batch_id`, `attempt_id`, `generation_id`, and `publish_seq`.
- [ ] Configured bounded retry budget, backoff/jitter, cancellation, owner, and escalation.
- [ ] Protected staging and commits with leases, fencing tokens, and generation-scoped paths.
- [ ] Established dedicated policies for non-idempotent external side effects.

### 20.2. Pre-Publish Checklist

- [ ] Staging sealed; all expected chunks/objects verified via receipts and checksums.
- [ ] Counted at true logical grain rather than conflating delivery attempts or CDC updates with orders.
- [ ] Confirmed source completeness per manifest rather than inferring from `MAX(timestamp)`.
- [ ] Reconciled counts **and keysets**, payload/control totals, NULLs, and quarantine.
- [ ] Verified P/F/U/N/A rule evidence; caught missing results from `expected_rules`.
- [ ] Enforced hard gates and mandatory coverage; validated N/A applicability proofs.
- [ ] Verified global/cross-partition constraints where applicable.
- [ ] Committed `VALIDATED` generation with versions, owner, and snapshot references.
- [ ] Guarded publish CAS/fencing against expected active generation, rolling back if 0 rows update.
- [ ] Committed pointer, outbox, and generation state atomically; reconciled publish timeouts against ledger.

### 20.3. Post-Publish and Incident Closure Checklist

- [ ] Active views read strictly published generations without mixing old staging.
- [ ] `publish_seq` stayed monotonic; consumer inboxes reject duplicate and out-of-order events.
- [ ] Rebuilt and reconciled dependent derived partitions and rolling windows.
- [ ] Confirmed required consumers applied expected generations, checkpoints, and payloads.
- [ ] Computed arrival, scoring, publish, and consumer coverage using the true **expected denominator**.
- [ ] Preserved historical timeliness breaches even after backfill restoration.
- [ ] Retained audit trails covering attempts, root causes, and retry/rollback/forward-fix actions.
- [ ] Corrected or restated previously published reports/entries per owner and regulation.
- [ ] Closed incidents strictly with evidence and approval; tracked prevention tasks with owners, dates, and regression tests.

### 20.4. Key Takeaways

- **Retry** re-executes identical snapshots/policies for recoverable failures; **replay** reconstructs event/data streams by checkpoint; **backfill/reprocess** builds new generations across defined historical partitions and dependents. Never lump every action under "rerun."
- **A clean partition load requires complete expected sources, immutable staging, evidence-backed quality rules, atomic publication, and reconciled consumer checkpoints.** Job SUCCESS ≠ DQ PASS; published ≠ end-to-end reconciled.
- Use **manifests/expected keys, stable grain, generation IDs, idempotency, fencing tokens, and compare-and-swap** to block duplicate inserts, silent missing sources, and stale-worker overwrites.
- Keep **PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE** quality verdicts distinct from execution, rule-collection, and publication statuses. Never turn missing results into PASS or N/A.
- Across **DATA_QUALITY**, combine data profiling, PostgreSQL, Java 17, key reconciliation, monitoring, SLAs, replay controls, and regression suites to safeguard **completeness, validity, accuracy, consistency, uniqueness, and timeliness**—even across failures and historical reloads.
