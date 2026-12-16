# Reconciling Stream Results With Batch Processing Results

A sales system computes near-real-time revenue via **streaming** while running an end-of-period **batch** job for official reporting. Both outputs report **8 transactions** for the **10:00–10:05 UTC** window. Can they be declared consistent? **Not yet.** The stream may have dropped a late event, misassigned a next-window transaction into the current period, and miscalculated another transaction's amount. **Equal row counts do not prove that key sets or monetary values match.** Even identical total sums can mask two offsetting errors.

The lesson **"Reconciling Stream Results With Batch Processing Results"** belongs to the **Stream Controls** chapter of the **DATA_QUALITY** module. In this module, data quality is assessed across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, rather than format alone. Learners apply data profiling, define rules and metrics, detect anomalies, handle defective records, monitor pipelines, and practice using **PostgreSQL/Java**.

The topic focuses on **reconciliation/parity** between two ways of processing the same data: **streaming** prioritizes early updates with watermarks, grace periods, and revisions; **batch** can recompute a frozen set of events against a manifest. A prerequisite is that both results must be **comparable across source, time, grain, business definitions, and versions**. A batch output **is not automatically "absolute truth"**, just as continuous streaming does not guarantee correctness on its own.

> **Principle:** **Compare the exact same dataset, with the same meaning, at a defined comparison boundary; reconcile key sets and per-key values before inspecting totals.** When discrepancies appear, distinguish **valid latency/finality differences** from **confirmed data or logic bugs**, preserving evidence to issue versioned corrections.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the purpose of **stream-vs-batch** reconciliation and distinguish **parity**, **accuracy**, and **readiness**.
2. Design a **reconciliation contract** specifying dataset, source, tenant, event-time window, as-of time, source snapshot, grain, rule/semantic/reference versions, and measurement units.
3. Distinguish **streaming provisional/final revisions**, batch snapshots, and the **mature-enough-to-compare** criterion.
4. Reconcile **receipt/manifest**, **key sets**, **per-key values**, **groups/currencies**, and **consumer outputs**.
5. Identify discrepancies caused by **late/too-late events, event-time vs. processing-time windows, duplicate delivery, CDC reordering, joins, missing partitions, rounding, and semantic drift**.
6. Handle scenarios where **both counts match yet missing keys, extra keys, and value mismatches exist**.
7. Use PostgreSQL to persist two publication snapshots, verify compatibility, run `FULL OUTER JOIN` by key, catch out-of-window records, and produce discrepancy reports.
8. Use Java 17+ to validate metadata, guard against duplicate keys, and summarize discrepancies with reason codes.
9. Design **PASS / WARN / NOT_COMPARABLE / BLOCK / UNKNOWN** gates, owners, SLAs, restatements, and rollbacks.
10. Solve quantitative exercises, trace root causes, and build an operational runbook.

## 2. Where Do Stream and Batch Commonly Differ?

| Aspect | Streaming | Batch |
|---|---|---|
| Execution timing | Continuous or micro-batch | Scheduled, snapshot-based, or selected windows |
| Windowing | Event time, watermarks, allowed lateness, session/sliding windows | Event-time filter over locked window/cutoff |
| Intermediate outputs | May be **PROVISIONAL**, emitting multiple revisions | Typically one snapshot per run, though backfills/re-runs occur |
| Late events | Accepted within grace, routed to side output, or restated post-final | Included when running after sources stabilize |
| Duplicates/retries | Brokers usually deliver at least once; sinks must be idempotent | File/partition re-runs can still double-write |
| State ordering | Requires source version / CDC ordering, not arrival order alone | Usually sortable by sequence during rebuilds |
| Strength | Early detection, rapid response | Controlled recomputation over frozen data |
| Risks | Missing late events, summed revisions, watermark/TTL bugs | Wrong snapshot, wrong partitions, missed SLAs, sharing bugs with stream |

**Do not equate batch jobs with "ground truth."** If batch shares a buggy parser or reads the same incomplete source table, both outputs can match **by being equally wrong**. Proving accuracy requires **source manifests, independent authoritative sources, or business invariants** beyond parity checks.

### 2.1. Three Distinct Questions

- **Parity:** do streaming and batch return the **same result** under the same contract?
- **Correctness:** does the output accurately reflect events, rules, and authoritative records?
- **Fitness for use:** is this consumer allowed to consume this revision right now given remaining risks?

For instance, **parity PASS** where both computed gross instead of net means **accuracy FAIL**. Conversely, a **parity gap** because streaming emitted a preview while end-of-period batch saw late data may be an **EXPECTED_TEMPORARY_GAP**, not a pipeline bug—yet Finance may still need to wait for the final version.

## 3. Comparison Scope: "Same Data" Must Be Explicitly Defined

A minimal reconciliation contract:

```text
comparison_id            = cmp-orders-W0-001
dataset_id               = order_event_contribution
consumer_use_case        = FINANCE_SETTLEMENT
tenant_id                = T1
source_system            = ORDER_API
grain                    = (tenant_id,source_system,event_id)
source_snapshot_id       = raw-2026-12-10T10:15Z-v1
source_manifest_id       = manifest-W0-v1
window_start             = 2026-12-10T10:00:00Z
window_end               = 2026-12-10T10:05:00Z
window_policy            = [start,end) by event_at UTC
stream_publication_id    = stream-W0-r1
batch_publication_id     = batch-W0-r1
stream_finality          = FINAL_UNDER_GRACE_POLICY
batch_finality           = REPLAY_COMPLETED
stream_rule_version      = order-v3
batch_rule_version       = order-v3
semantic_version         = net-order-amount-v1
reference_version        = currency-map-v2
amount_unit              = integer minor units by currency
comparison_as_of         = 2026-12-10T10:15:00Z
owner                    = orders-data-owner
```

**Important:** Both publications may be generated at **different times**, so comparisons must record the **actual source snapshot each output covered**. If stream r1 froze once the watermark passed the deadline while the raw snapshot later received a late event, document an **explainable policy discrepancy** rather than claiming "identical source snapshots" simply because both share a raw table at comparison time.

### 3.1. What Must Align Before Computing Diffs

| Condition | Question |
|---|---|
| **Source/tenant** | Do both share the same source namespace, tenant, and security policies? |
| **Event-time window** | Do both use identical `[start,end)`, timezone, and window origin? |
| **Grain** | One event, one order state, one order line, or one payment transaction? |
| **Record identity** | Are event keys namespaced with consistent retry/CDC resolution? |
| **Cutoff / source snapshot** | Which source events did each engine see, and had all arrived? |
| **Rule/reference** | Do validity rules, mappings, rounding, currency, and statuses mean the same thing? |
| **Lateness policy** | Does stream support late firing and final/restatement? Does batch include too-late events? |
| **Output model** | Snapshot replacement, changelog, delta, or aggregate? |
| **Publication revision** | Are you comparing **pinned revisions** without mixing old and new? |
| **Consumer** | Is this an internal monitoring diff or settlement with hard SLAs? |

If any mandatory condition cannot be verified, return **NOT_COMPARABLE/UNKNOWN** instead of computing a flattering match rate over incompatible sets.

## 4. Time Windows and Finality States

For an **event-time** tumbling window:

\[
W_0=[10{:}00{:}00,\ 10{:}05{:}00)
\]

Exact timestamp `10:05:00` belongs to **W1**, not **W0**. Suppose the stream applies a **2-minute grace period** on the watermark:

- Before watermark crosses `10:05`, open outputs may be emitted/updated.
- While `10:05≤watermark<10:07`, streaming may accept late corrections per policy.
- Once `watermark≥10:07`, **W0 is treated as final under this grace policy**. A subsequent W0 event enters a durable side output requiring restatement.
- Batch running at `10:15` sees all arrived source events, including a W0 event that streaming rejected.

This is a **teaching model**, not the default across all engines: exact watermark, trigger, late-firing, state cleanup, and sink revision semantics depend on the framework used.

### 4.1. Policy Finality Does Not Equal Source Completeness

A window marked final because its watermark expired does not mean **100% of expected source events arrived**. If the source manifest expects 8 events and output contains 7 on-time events, **operational finality may hold**, yet **completeness fails**.

Distinguish:

- `STREAM_FINAL`: no longer updates automatically under the active grace policy.
- `SOURCE_COMPLETE`: source manifest/checkpoint confirms all expected keys arrived.
- `BATCH_FINAL`: batch completed over an immutable source snapshot.
- `BUSINESS_READY`: eligible for consumer use per policy, authorized, and passing all hard gates.

Set `READY` only when **all consumer-required conditions** hold—never from a single finality flag.

### 4.2. Revisions and Comparing the Exact Version

```text
stream W0 revision 1  → PROVISIONAL
stream W0 revision 2  → FINAL_UNDER_GRACE_POLICY
batch  W0 snapshot 1  → SOURCE_REPLAY_COMPLETE
comparison(W0, stream-r2, batch-s1, policy-v1)
```

If streaming emits `count=7` then `count=8`, sinks must not sum them to 15. Apply **upsert/replacement** by `(window,revision)` or contract-defined **delta/retraction**. Reconciliation reads **one pinned publication version**, never unconditionally `SUM`ming multiple revisions.

## 5. Running Example: Both Sides Show 8 Rows Yet Are Not Equivalent

The immutable raw snapshot at **as-of 10:15 UTC** holds 9 events: **8 belong to W0**, **E09 belongs to W1**. All share tenant `T1`, source `ORDER_API`, currency `VND`, and a grain of one contribution per event ID.

| Event | `event_at` (UTC) | Verified source `amount_minor` | Correct window |
|---|---|---:|---|
| E01 | 10:00:15 | 100,000 | W0 |
| E02 | 10:00:40 | 200,000 | W0 |
| E03 | 10:01:20 | 50,000 | W0 |
| E04 | 10:02:00 | 0 | W0 |
| E05 | 10:02:35 | 75,000 | W0 |
| E06 | 10:03:10 | 125,000 | W0 |
| E07 | 10:04:20 | 30,000 | W0 |
| **E08** | **10:04:45** | **20,000** | **W0; arrived post-final** |
| **E09** | **10:05:10** | **60,000** | **W1; outside W0** |

Amounts are **illustrative minor units of VND**, and E04's `0` is valid under an approved promotion rule. Never assume **every** zero amount is valid in real systems.

### 5.1. Two Publications Under Comparison

**Batch W0** recomputes from raw snapshot `raw-1015` using event time `[10:00,10:05)`:

```text
batch-W0-r1:
  E01 100000  E02 200000  E03 50000  E04 0
  E05  75000  E06 125000  E07 30000  E08 20000
  count = 8
  sum   = 600000 VND
```

**Stream W0** finalized before E08 arrived, also suffered a window-assignment bug on E09, and miscomputed E05:

```text
stream-W0-r1:
  E01 100000  E02 200000  E03 50000  E04 0
  E05  70000  E06 125000  E07 30000  E09 60000
  count = 8
  sum   = 635000 VND
```

**Both counts are 8, yet key sets differ.** E08 is a W0 event arriving **too late** and routed to side output; E09 is a W1 event wrongly placed into W0 by streaming; E05 was miscalculated by **−5,000** in streaming. Never lump all three into a single "row count mismatch" bug.

### 5.2. Decomposing Discrepancies Into Components

| Classification | Key | Batch | Stream | Impact |
|---|---|---:|---:|---:|
| **MISSING_IN_STREAM** | E08 | 20,000 | Absent | Stream short by 20,000 |
| **EXTRA_IN_STREAM** | E09 | Outside W0 | 60,000 | Stream extra 60,000 |
| **VALUE_MISMATCH** | E05 | 75,000 | 70,000 | Stream lower by 5,000 |
| **MATCH** | E01,E02,E03,E04,E06,E07 | Identical | Identical | 6 keys match |

Total delta:

\[
635{,}000-600{,}000
=(-20{,}000)+60{,}000-5{,}000
=35{,}000
\]

Across a **union of 9 keys**, there are **6 MATCH, 1 MISSING, 1 EXTRA, and 1 VALUE_MISMATCH**. Exactly **7 keys intersect** across both publications, and **1/7 intersecting keys has a value discrepancy**. Always state the denominator: `1/7` over shared keys differs from `1/8` over batch keys.

**Do not treat 35,000 VND as proof all errors were caught.** If one error is +10,000 and another −10,000, totals match despite two broken records. Per-key reconciliation catches both.

### 5.3. Why This Diff Must Never Receive a Single Blanket Fix

- **E08:** excluded by grace policy as too late; evaluate **late side output**, restatement rules, and deadlines.
- **E09:** **windowing** or scope leakage bug; fix event-time filtering/partitioning rather than labeling it "late intake."
- **E05:** **business value/transform** bug; inspect formulas, source truth, mappings, and versions instead of posting an arbitrary plug entry.

**If Finance needs all eight transactions with exact amounts, streaming r1 is `NOT_READY`.** An Ops consumer inspecting preliminary trends might tolerate a documented approved late event with limits, **yet E09 out-of-window and E05 wrong-amount must never be waived away**.

## 6. Seven Reconciliation Layers From Source to Consumer

A reliable workflow progresses across layers instead of opening with `COUNT(*)` on two target tables.

### 6.1. Layer 0 — Metadata and Permission Compatibility

Verify:

- `dataset_id`, tenant, source namespace;
- window, timezone, grain, event type;
- semantic/rule/reference versions;
- source snapshot and cutoff/finality;
- schema/consumer adapters, currency, units;
- publication ID, revision, approvals, and access rights.

Unexplained mismatches yield **NOT_COMPARABLE** or **BLOCK_CONTRACT** per risk. Never compare two sums carrying **different units, currencies, or populations**.

### 6.2. Layer 1 — Did Enough Source Data Arrive?

Reconcile:

\[
\text{receipt coverage}
=\frac{|\text{raw unique keys in W}|}
       {|\text{manifest expected unique keys in W}|}
\]

W0's manifest expects **8** and raw as-of end holds **8**, so source coverage is **100% as of 10:15**. Still, streaming publication r1 holds only **7 valid W0 keys**; eventual raw completeness does not retroactively update r1.

Persist **manifest/source watermarks** and dedicated evidence for `expected=0`. Without an expected count, return **UNKNOWN_SOURCE_COVERAGE**—never compute `raw/raw=100%`.

### 6.3. Layer 2 — Did Raw→Stream Decisions Drop Any Events?

Every in-scope raw event needs an explainable disposition:

```text
RAW W0
  ├── ACCEPTED_IN_WINDOW
  ├── ACCEPTED_LATE_WITHIN_GRACE
  ├── TOO_LATE_SIDE_OUTPUT
  ├── INVALID/QUARANTINE
  └── UNKNOWN_DECISION (never silently treat as PASS)
```

For E08, **raw capture and side-output reason exist**, proving it is not a missing source event. Omitting a late event from final output can be an **audited too-late rejection**; reports must still show it stayed out of publication and note consumer impact.

### 6.4. Layer 3 — Batch↔Stream Key Sets

Given sets `B` and `S`:

\[
B\setminus S=\{\text{E08}\},\qquad
S\setminus B=\{\text{E09}\}
\]

\[
B\cap S=\{\text{E01,...,E07}\}
\]

Never conclude from `|B|=|S|` alone. A **FULL OUTER JOIN on exact grain** or bidirectional `EXCEPT` queries uncover missing and extra keys.

### 6.5. Layer 4 — Per-Key Value/Semantic Reconciliation

For `k∈B∩S`, compare:

- amount **and currency** in normalized identical units;
- event timestamp, event type, order ID, and version;
- effective enum/canonical mappings/references as of event time;
- NULLs and rounding;
- derived fields computed under matching business rules.

Never conflate `0`, `NULL`, and missing fields. Never coerce `gross_amount` into `net_amount`. When both pipelines share **the same defective transform**, parity passes while accuracy still fails.

### 6.6. Layer 5 — Grouped Aggregate Reconciliation

Only after per-key identity and semantics align, compute:

```text
count_distinct_event_id
sum(amount_minor) by currency
sum(amount_minor) by tenant/merchant/day
count by status/source partition
refund/cancel-adjusted totals per policy
min/max/percentiles (never substituting for key checks)
```

Compare at the **same grain and key set**. If batch emits **order state** while stream emits **CDC events**, do not expect equal row counts; normalize into **canonical state/event contributions** or reconcile via business key and version lineage.

### 6.7. Layer 6 — Timeliness and Readiness

Values may achieve parity yet **streaming missed the deadline** or **batch lacks consumer authorization**. Readiness checks must verify:

- hard deadlines, freshness, p95 latency;
- snapshot finality and late-arrival impact;
- permissions/purpose/tenant isolation;
- policies, sign-offs, and publication limits;
- whether consumers have consumed the newest revision.

`RECONCILIATION_PASS` is **one piece of evidence**, not blanket publication clearance for every use case.

## 7. Is the Stream Output a Changelog or a Snapshot?

This is a frequent source of reconciliation bugs.

| Output shape | Record grain | How to reconcile with batch |
|---|---|---|
| **Raw event log** | One event ID | Match unique events / source manifest |
| **Per-event contribution** | One event's window contribution | Match key + contribution values |
| **Window aggregate snapshot** | One value per window/group | Match aggregate per window/group; retain key lineage for root cause |
| **Changelog/delta** | `+Δ`, `−Δ`, or retraction events | Fold full changelog through target revision before comparing |
| **Current entity state** | One entity at latest source version | Rebuild batch state honoring source version/CDC order |
| **SCD/history** | Multiple valid entity versions | Match by `(entity_id, effective interval/version)` |

### 7.1. Are Revisions Replacements or Deltas?

Suppose streaming emits:

```text
revision1: count=7
revision2: count=8
```

As **replacement snapshots**, the new figure is **8**, never `7+8=15`. If the topic emits **delta=+1**, consumers add `+1` to 7 to obtain 8. Payloads must carry `window_id, revision, change_type, idempotency_key`—never guess semantics from topic names.

### 7.2. Lineage Is Needed When Only Aggregates Survive

If the stream table stores only `(window,count,sum)`, you can spot aggregate drift against batch yet **cannot isolate E08, E09, or E05**. Maintain at least one lineage option:

- keyed `event_contribution` tables tagged with publication version;
- input key manifests/hashes mapped to windows;
- event-level side outputs, audit trails, and reconstruction from immutable raw;
- deterministic replay over pinned snapshots and rule versions.

**Never report "per-key mismatches = 0" from aggregate-only tables lacking keys.** That state is **NOT_MEASURED/UNKNOWN_KEY_PARITY**, never PASS.

## 8. Normalization Before Comparison: Permitted Transformations

Canonical normalization must be **versioned** without destroying evidence.

| Attribute | Rule |
|---|---|
| **Timestamps** | Compare UTC instants with explicit timezone/precision; assign windows by contract `event_at` |
| **Currency** | Compare per currency; never sum VND+USD; conversions require approved rates/as-of/versions |
| **Money** | Exact integer minor units or `NUMERIC` with documented rounding; never floating-point for settlement |
| **Code strings** | Trim/case-fold only if semantic contract permits; retain raw code and mapping version |
| **NULL** | Distinguish missing, explicit NULL, zero, and NOT_APPLICABLE |
| **Keys** | Namespace by tenant/source; never merge colliding raw event IDs across sources |
| **CDC** | Apply entity version/sequence order rather than arrival order |
| **Duplicates** | Same event ID/hash retry is no-op; same ID differing payload raises conflict |
| **Late events** | Check stored grace/watermark timestamps; manage side outputs and versioned restatements |
| **Reference data** | Join effective-as-of event/business time per contract, never blindly latest mapping |

A careless `CAST` or `COALESCE` can force tables to "match" while breaking **semantic meaning**. Normalization contracts must justify why every transform is valid.

## 9. CDC Reconciliation: Why One Event Does Not Always Equal One Row

Suppose order `O42` emits three events:

```text
U10: source_version=10, status=CREATED
U12: source_version=12, status=PAID
U11: source_version=11, status=CONFIRMED
```

Arrival order is `U10→U12→U11`. If streaming overwrites state in **arrival order**, final state ends at `CONFIRMED`, whereas batch rebuilding in **source-version order** produces `PAID`.

Reconcile as:

\[
\mathrm{state}_{stream}(O42,\,source\_version=12)
\stackrel{?}{=}
\mathrm{state}_{batch}(O42,\,source\_version=12)
\]

Never equate `3 raw CDC events` with `1 current order row`. Ensure:

1. Events carry stable identity and source version/LSN.
2. Source versions are verified free of conflicting payloads.
3. CDC events fold into state using versioned validity rules.
4. Both engines lock the same **source high-water mark**.
5. Final state compares by entity and source version.
6. Raw history and stale-update reasons remain logged.

A late CDC update **may need to update current entity state** yet **never silently alters a finalized window aggregate**. Both outputs need distinct recovery/restatement rules.

## 10. Determining When Both Outputs Are Mature Enough to Compare

Do not page on-call every time streaming emits an early provisional update.

```text
STREAM
  raw ingestion → watermark advances
      → provisional r1 → update r2 → final-under-grace
                                           │
BATCH                                      │
  source manifest closes                  │
      → immutable snapshot → replay → final batch
                                           │
                            comparison checkpoint
                                           │
                           compare + classify reasons
```

A **comparison readiness gate** verifies:

- Complete, trustworthy source manifest.
- Correct stream final watermark/policy and revision.
- Batch finished against pinned snapshot.
- Visible source event sets per engine are **explicitly documented** rather than silently mixing pre/post-late scopes.
- Compatible rule/reference/schema/semantic versions.
- No mid-comparison pending CDC/replays shifting projections.
- Same consumer scope and access rights.

### 10.1. Two Useful Comparison Modes

**Mode A — Same-cutoff parity.** Freeze the **exact same source high-water mark/event set** for both engines via shadow/replay runs. Tests **logic parity** free from post-cutoff arrivals.

**Mode B — Final-business completeness.** Batch recomputes over the complete end-of-period source snapshot and compares against the previously finalized stream publication. **Late events beyond grace** cause **expected gaps**. Label reasons, measure impact, and decide restatements rather than calling a post-final arrival a logic bug.

Our worked example uses **Mode B** (producing too-late E08), while uncovering **two real logic bugs**: E09 wrong window and E05 wrong value. After fixing those, Mode A over pinned raw confirms both engines agree cleanly.

### 10.2. Never Substitute a Wall-Clock Timeout for Finality

Waiting 10 wall-clock minutes does not guarantee completeness if a partition stalled. Combine **source watermarks, partition health, late cutoffs, manifests, and business deadlines**; timeouts trigger alerts/rollbacks rather than substituting for completeness evidence.

## 11. PostgreSQL: Modeling Raw Events and Two Independent Publications

Examples target **PostgreSQL 15+**. For clarity, data maps **one source event → one contribution**. Production facts representing entity states or window aggregates should adjust grain and comparison keys to match actual contracts.

### 11.1. Deduplicated Raw Events With Payload Identity Verification

```sql
CREATE TABLE dq_recon_raw_event (
    source_snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    amount_minor NUMERIC(24,0) NOT NULL,
    currency_code TEXT NOT NULL,
    raw_payload_hash TEXT NOT NULL,
    PRIMARY KEY (
        source_snapshot_id, tenant_id,
        source_system, event_id
    ),
    CHECK (BTRIM(event_id) <> ''),
    CHECK (BTRIM(currency_code) <> '')
);
```

This models a **safely deduplicated raw snapshot**, omitting raw delivery attempts. Upstream ingestion verifies **matching event ID/hash** as valid retries while routing **matching ID with differing hash** to quarantine/investigation—never silently hiding conflicts via `ON CONFLICT DO NOTHING`.

### 11.2. Publication Metadata

```sql
CREATE TABLE dq_recon_publication (
    publication_id TEXT PRIMARY KEY,
    processing_mode TEXT NOT NULL,
    dataset_id TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    window_end TIMESTAMPTZ NOT NULL,
    event_grain TEXT NOT NULL,
    semantic_version TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    reference_version TEXT NOT NULL,
    revision BIGINT NOT NULL,
    is_final BOOLEAN NOT NULL,
    published_at TIMESTAMPTZ NOT NULL,
    evidence_ref TEXT NOT NULL,
    CHECK (processing_mode IN ('STREAM','BATCH')),
    CHECK (window_end > window_start),
    CHECK (revision > 0),
    CHECK (BTRIM(evidence_ref) <> '')
);

CREATE TABLE dq_recon_contribution (
    publication_id TEXT NOT NULL
        REFERENCES dq_recon_publication(publication_id),
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    amount_minor NUMERIC(24,0) NOT NULL,
    currency_code TEXT NOT NULL,
    PRIMARY KEY (
        publication_id,tenant_id,source_system,event_id
    ),
    CHECK (BTRIM(currency_code) <> '')
);
```

Each contribution is identified by **publication ID + source event identity**. Publication IDs reference **immutable revisions**. Production requires **append-only audits, access controls, hashes, finality timestamps, and source offset bounds**, never mutating old publications in place via `UPDATE`.

**Do not treat `is_final=true` as source completeness.** Keep a separate manifest/checkpoint ledger, especially when streaming finalizes by grace expiration.

### 11.3. W0 Window Manifest

```sql
CREATE TABLE dq_recon_window_manifest (
    source_snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    window_end TIMESTAMPTZ NOT NULL,
    expected_unique_events BIGINT NOT NULL,
    is_closed BOOLEAN NOT NULL,
    is_verified BOOLEAN NOT NULL,
    manifest_ref TEXT NOT NULL,
    PRIMARY KEY (
        source_snapshot_id,tenant_id,
        source_system,window_start
    ),
    CHECK (window_end > window_start),
    CHECK (expected_unique_events >= 0)
);

INSERT INTO dq_recon_window_manifest
VALUES (
    'raw-1015','T1','ORDER_API',
    '2026-12-10T10:00:00Z',
    '2026-12-10T10:05:00Z',
    8, TRUE, TRUE, 'source-manifest-W0'
);
```

When **expected=0** is legitimate, `0/0` yields no coverage rate; apply an evidenced `EMPTY_VALID` policy rather than defaulting to 100%.

## 12. PostgreSQL: Seeding Sample Data and Two Publications

### 12.1. 9-Event Raw Snapshot

```sql
INSERT INTO dq_recon_raw_event (
    source_snapshot_id,tenant_id,source_system,
    event_id,event_at,amount_minor,
    currency_code,raw_payload_hash
)
VALUES
('raw-1015','T1','ORDER_API','E01',
 '2026-12-10T10:00:15Z',100000,'VND','h01'),
('raw-1015','T1','ORDER_API','E02',
 '2026-12-10T10:00:40Z',200000,'VND','h02'),
('raw-1015','T1','ORDER_API','E03',
 '2026-12-10T10:01:20Z', 50000,'VND','h03'),
('raw-1015','T1','ORDER_API','E04',
 '2026-12-10T10:02:00Z',     0,'VND','h04'),
('raw-1015','T1','ORDER_API','E05',
 '2026-12-10T10:02:35Z', 75000,'VND','h05'),
('raw-1015','T1','ORDER_API','E06',
 '2026-12-10T10:03:10Z',125000,'VND','h06'),
('raw-1015','T1','ORDER_API','E07',
 '2026-12-10T10:04:20Z', 30000,'VND','h07'),
('raw-1015','T1','ORDER_API','E08',
 '2026-12-10T10:04:45Z', 20000,'VND','h08'),
('raw-1015','T1','ORDER_API','E09',
 '2026-12-10T10:05:10Z', 60000,'VND','h09');
```

Hashes `h01...` are **mock labels**, not real checksums/SHA-256 digests. Never rely on mock labels for production integrity.

### 12.2. Metadata for Both Fixed Output Versions

```sql
INSERT INTO dq_recon_publication (
    publication_id,processing_mode,dataset_id,
    source_snapshot_id,tenant_id,source_system,
    window_start,window_end,event_grain,
    semantic_version,rule_version,reference_version,
    revision,is_final,published_at,evidence_ref
)
VALUES
(
    'batch-W0-r1','BATCH','order_event_contribution',
    'raw-1015','T1','ORDER_API',
    '2026-12-10T10:00:00Z','2026-12-10T10:05:00Z',
    'tenant+source+event_id',
    'net-amount-v1','order-v3','currency-map-v2',
    1,TRUE,'2026-12-10T10:15:30Z','batch-replay-evidence'
),
(
    'stream-W0-r1','STREAM','order_event_contribution',
    'raw-1015','T1','ORDER_API',
    '2026-12-10T10:00:00Z','2026-12-10T10:05:00Z',
    'tenant+source+event_id',
    'net-amount-v1','order-v3','currency-map-v2',
    1,TRUE,'2026-12-10T10:07:30Z','stream-final-evidence'
);
```

**Warning about `source_snapshot_id` in this example:** `raw-1015` is the **10:15 evaluation snapshot**; batch computed from it directly, while stream r1 finalized earlier and **missed E08**. Production metadata should never pretend streaming saw all of `raw-1015`. Track **consumed source offset bounds, progress snapshots, and late-side-output inventories** for stream r1 so its exact consumed input set is clear instead of sharing a single generic `source_snapshot_id`. The lesson pins the same evaluation snapshot ID to keep queries simple; real gates must confirm **input differences reflect watermark/grace policies** rather than treating r1 vs. batch r1 as same-cutoff parity.

### 12.3. Two Contribution Sets: Intentional Seeded Defects

```sql
-- Batch builds from immutable raw by event-time window.
INSERT INTO dq_recon_contribution (
    publication_id,tenant_id,source_system,
    event_id,event_at,amount_minor,currency_code
)
SELECT
    'batch-W0-r1',
    tenant_id,source_system,event_id,
    event_at,amount_minor,currency_code
FROM dq_recon_raw_event
WHERE source_snapshot_id = 'raw-1015'
  AND tenant_id = 'T1'
  AND source_system = 'ORDER_API'
  AND event_at >= '2026-12-10T10:00:00Z'
  AND event_at <  '2026-12-10T10:05:00Z';

-- DEFECTIVE TEST FIXTURE ONLY.
-- Stream skips E08 (too late), wrongly puts E09 into W0,
-- and applies a wrong amount to E05.
INSERT INTO dq_recon_contribution (
    publication_id,tenant_id,source_system,
    event_id,event_at,amount_minor,currency_code
)
SELECT
    'stream-W0-r1',
    tenant_id,source_system,event_id,
    event_at,
    CASE WHEN event_id = 'E05'
         THEN amount_minor - 5000
         ELSE amount_minor END,
    currency_code
FROM dq_recon_raw_event
WHERE source_snapshot_id = 'raw-1015'
  AND tenant_id = 'T1'
  AND source_system = 'ORDER_API'
  AND event_id IN (
      'E01','E02','E03','E04','E05','E06','E07','E09'
  );
```

The buggy `CASE` and broken window filter exist solely as a **seeded faulty fixture for learning reconciliation**, never recommended pipeline code. Batch reading raw directly cannot certify independent accuracy; proving true values requires ledger / source-of-truth verification.

## 13. SQL: Comparability Preflight

**Before running `FULL OUTER JOIN`**, compare metadata of both publications. `$1` is the stream ID, `$2` is the batch ID. This returns one row when both exist.

```sql
WITH s AS (
    SELECT * FROM dq_recon_publication
    WHERE publication_id = $1
),
b AS (
    SELECT * FROM dq_recon_publication
    WHERE publication_id = $2
)
SELECT
    s.publication_id AS stream_publication,
    b.publication_id AS batch_publication,
    s.revision AS stream_revision,
    b.revision AS batch_revision,
    s.is_final AS stream_is_final,
    b.is_final AS batch_is_final,
    (
        s.processing_mode = 'STREAM'
        AND b.processing_mode = 'BATCH'
        AND s.dataset_id = b.dataset_id
        AND s.tenant_id = b.tenant_id
        AND s.source_system = b.source_system
        AND s.window_start = b.window_start
        AND s.window_end = b.window_end
        AND s.event_grain = b.event_grain
        AND s.semantic_version = b.semantic_version
        AND s.rule_version = b.rule_version
        AND s.reference_version = b.reference_version
    ) AS core_contract_compatible,
    (
        s.source_snapshot_id = b.source_snapshot_id
    ) AS same_evaluation_raw_snapshot,
    CASE
        WHEN NOT s.is_final OR NOT b.is_final
            THEN 'WAIT_FOR_FINALITY'
        WHEN s.processing_mode <> 'STREAM'
          OR b.processing_mode <> 'BATCH'
          OR s.dataset_id <> b.dataset_id
          OR s.tenant_id <> b.tenant_id
          OR s.source_system <> b.source_system
          OR s.window_start <> b.window_start
          OR s.window_end <> b.window_end
          OR s.event_grain <> b.event_grain
          OR s.semantic_version <> b.semantic_version
          OR s.rule_version <> b.rule_version
          OR s.reference_version <> b.reference_version
            THEN 'NOT_COMPARABLE_CONTRACT'
        WHEN s.source_snapshot_id <> b.source_snapshot_id
            THEN 'NOT_COMPARABLE_INPUT_SCOPE'
        ELSE 'CORE_PRECHECK_PASS'
    END AS comparison_precheck
FROM s CROSS JOIN b;
```

Example expectation: `core_contract_compatible=true`, `same_evaluation_raw_snapshot=true`, `comparison_precheck=CORE_PRECHECK_PASS`. Yet **that covers core metadata only**. Production adds checks on **stream-consumed offsets and side outputs vs. full raw snapshot**, source manifests, watermarks, policy versions, permissions, and effective cutoffs. Where `precheck=CORE_PRECHECK_PASS` and E08 sits in late side output, log **INPUT_LATE_GAP** instead of pretending both engines consumed identical events.

Zero rows returned means a missing publication ID → **UNKNOWN_PUBLICATION**, never PASS. When multiple revisions exist, pass **exact pinned IDs** rather than grabbing `ORDER BY published_at DESC LIMIT 1`.

## 14. SQL: Reconciling Key Sets and Per-Event Values

The query below performs the core check, with `$1='stream-W0-r1'` and `$2='batch-W0-r1'`.

```sql
WITH stream_rows AS (
    SELECT
        tenant_id,source_system,event_id,event_at,
        amount_minor,currency_code
    FROM dq_recon_contribution
    WHERE publication_id = $1
),
batch_rows AS (
    SELECT
        tenant_id,source_system,event_id,event_at,
        amount_minor,currency_code
    FROM dq_recon_contribution
    WHERE publication_id = $2
),
compared AS (
    SELECT
        COALESCE(s.tenant_id,b.tenant_id) AS tenant_id,
        COALESCE(s.source_system,b.source_system)
            AS source_system,
        COALESCE(s.event_id,b.event_id) AS event_id,
        s.amount_minor AS stream_amount_minor,
        b.amount_minor AS batch_amount_minor,
        s.currency_code AS stream_currency,
        b.currency_code AS batch_currency,
        s.event_at AS stream_event_at,
        b.event_at AS batch_event_at,
        CASE
            WHEN s.event_id IS NULL THEN 'MISSING_IN_STREAM'
            WHEN b.event_id IS NULL THEN 'EXTRA_IN_STREAM'
            WHEN s.event_at IS DISTINCT FROM b.event_at
              OR s.currency_code IS DISTINCT FROM b.currency_code
              OR s.amount_minor IS DISTINCT FROM b.amount_minor
                THEN 'VALUE_MISMATCH'
            ELSE 'MATCH'
        END AS diff_reason
    FROM stream_rows AS s
    FULL OUTER JOIN batch_rows AS b
      ON b.tenant_id = s.tenant_id
     AND b.source_system = s.source_system
     AND b.event_id = s.event_id
)
SELECT *
FROM compared
WHERE diff_reason <> 'MATCH'
ORDER BY diff_reason,event_id;
```

Expected output:

| `event_id` | `diff_reason` | `stream_amount_minor` | `batch_amount_minor` |
|---|---|---:|---:|
| E09 | EXTRA_IN_STREAM | 60,000 | NULL |
| E08 | MISSING_IN_STREAM | NULL | 20,000 |
| E05 | VALUE_MISMATCH | 70,000 | 75,000 |

**Why `IS DISTINCT FROM`?** It handles NULLs cleanly where SQL's three-valued `NULL = NULL` does not yield TRUE. Still, **both sides being NULL** does not mean valid: enforce **validity gates** upstream to reject illegal NULL amounts up front.

### 14.1. Never Drop Namespaces in the Join

`event_id='E08'` across two tenants can identify two completely different events. Join on **`(tenant_id,source_system,event_id)`**, never just `event_id`. For multi-event CDC entities, include `event_version/operation_id` when required by contract.

### 14.2. Why Full Outer Join Beats Comparing Totals

- Key absent from stream → `MISSING_IN_STREAM`.
- Stream key absent from batch → `EXTRA_IN_STREAM`.
- Shared key with differing timestamp/amount/currency → `VALUE_MISMATCH`.
- Shared key with equal checked fields → `MATCH`.

A one-sided `LEFT JOIN` from batch to stream **misses extra stream keys**. Comparing `COUNT(*)` alone (both 8) hides both E08 and E09.

## 15. SQL: Discrepancy Summary With Denominators and Monetary Deltas

Reuse Section 14's `compared` CTE or materialize into an immutable staging table keyed by `comparison_id` holding data strictly from the **two pinned publication IDs** so reports remain reproducible.

```sql
WITH stream_rows AS (
    SELECT tenant_id,source_system,event_id,event_at,
           amount_minor,currency_code
    FROM dq_recon_contribution
    WHERE publication_id = $1
),
batch_rows AS (
    SELECT tenant_id,source_system,event_id,event_at,
           amount_minor,currency_code
    FROM dq_recon_contribution
    WHERE publication_id = $2
),
diff AS (
    SELECT
        s.event_id AS stream_key,
        b.event_id AS batch_key,
        s.amount_minor AS stream_amount,
        b.amount_minor AS batch_amount,
        CASE
            WHEN s.event_id IS NULL THEN 'MISSING_IN_STREAM'
            WHEN b.event_id IS NULL THEN 'EXTRA_IN_STREAM'
            WHEN s.event_at IS DISTINCT FROM b.event_at
              OR s.currency_code IS DISTINCT FROM b.currency_code
              OR s.amount_minor IS DISTINCT FROM b.amount_minor
                THEN 'VALUE_MISMATCH'
            ELSE 'MATCH'
        END AS reason
    FROM stream_rows AS s
    FULL OUTER JOIN batch_rows AS b
      ON b.tenant_id=s.tenant_id
     AND b.source_system=s.source_system
     AND b.event_id=s.event_id
)
SELECT
    (SELECT COUNT(*) FROM stream_rows) AS stream_rows,
    (SELECT COUNT(*) FROM batch_rows) AS batch_rows,
    COUNT(*) AS union_unique_keys,
    COUNT(*) FILTER (WHERE reason='MATCH') AS matched_keys,
    COUNT(*) FILTER (
        WHERE reason='MISSING_IN_STREAM'
    ) AS missing_in_stream,
    COUNT(*) FILTER (
        WHERE reason='EXTRA_IN_STREAM'
    ) AS extra_in_stream,
    COUNT(*) FILTER (
        WHERE reason='VALUE_MISMATCH'
    ) AS value_mismatch_keys,
    (SELECT SUM(amount_minor) FROM stream_rows)
        AS stream_amount_minor,
    (SELECT SUM(amount_minor) FROM batch_rows)
        AS batch_amount_minor
FROM diff;
```

Sample output:

```text
stream_rows           = 8
batch_rows            = 8
union_unique_keys     = 9
matched_keys          = 6
missing_in_stream     = 1
extra_in_stream       = 1
value_mismatch_keys   = 1
stream_amount_minor   = 635000
batch_amount_minor    = 600000
```

Matching `COUNT(*)` is therefore a **misleading indicator**; **`union_unique_keys=9`** immediately exposes one key unique to each side. Log `comparison_id, stream_publication_id, batch_publication_id, manifest_ref, policy_version, as_of` alongside reports.

### 15.1. Discrepancy Metrics Need Explicit Denominators Without Mixed Meanings

\[
\text{key-symmetric-diff count}
=|S\setminus B|+|B\setminus S|=2
\]

\[
\text{value mismatch share on common keys}
=\frac{1}{7}\approx14.29\%
\]

\[
\text{source-completeness of W0 stream}
=\frac{\text{valid W0 keys present in stream}}{8}
=\frac{7}{8}=87.5\%
\]

The last metric **excludes E09** because it belongs to W1 despite streaming misassigning it into W0. Never replace `7/8` with `8/8` from raw row counts.

### 15.2. Avoiding Offsetting Monetary Deltas

`stream_amount−batch_amount=+35,000` in the example. However, **absolute per-key amount difference** should be reported separately:

- Shared key E05 differs by `|70,000−75,000|=5,000`.
- Missing key E08 accounts for 20,000.
- Extra key E09 accounts for 60,000.

Summing **absolute deviations** gives **85,000**, unlike net delta **+35,000**. Both numbers inform investigations differently; never report the absolute sum as "financial loss" without understanding event types, refunds, and compensation semantics.

## 16. SQL: Catching Out-of-Window Assignments and Checking Expected Sources

### 16.1. Detecting Events Outside the Publication's Window

```sql
SELECT
    p.publication_id,
    c.event_id,
    c.event_at,
    p.window_start,
    p.window_end
FROM dq_recon_contribution AS c
JOIN dq_recon_publication AS p
  ON p.publication_id=c.publication_id
WHERE p.publication_id='stream-W0-r1'
  AND (
      c.event_at < p.window_start
      OR c.event_at >= p.window_end
  )
ORDER BY c.event_id;
```

Returns **E09**, whose `event_at=10:05:10` belongs to W1. This is a **KNOWN_HARD_FAILURE** for window correctness, not normal late-event variance.

### 16.2. Reconciling Manifest → Raw → Publication by Event Time

```sql
WITH m AS (
    SELECT *
    FROM dq_recon_window_manifest
    WHERE source_snapshot_id='raw-1015'
      AND tenant_id='T1'
      AND source_system='ORDER_API'
      AND window_start='2026-12-10T10:00:00Z'
),
raw_in_w AS (
    SELECT r.*
    FROM dq_recon_raw_event AS r
    JOIN m
      ON r.source_snapshot_id=m.source_snapshot_id
     AND r.tenant_id=m.tenant_id
     AND r.source_system=m.source_system
    WHERE r.event_at>=m.window_start
      AND r.event_at<m.window_end
),
stream_w AS (
    SELECT c.*
    FROM dq_recon_contribution AS c
    WHERE c.publication_id='stream-W0-r1'
)
SELECT
    m.expected_unique_events,
    m.is_closed,
    m.is_verified,
    (SELECT COUNT(*) FROM raw_in_w) AS raw_unique_in_w,
    (SELECT COUNT(*) FROM stream_w) AS stream_total_rows,
    (
        SELECT COUNT(*)
        FROM raw_in_w AS r
        LEFT JOIN stream_w AS s
          ON s.tenant_id=r.tenant_id
         AND s.source_system=r.source_system
         AND s.event_id=r.event_id
        WHERE s.event_id IS NULL
    ) AS raw_w_missing_in_stream,
    (
        SELECT COUNT(*)
        FROM stream_w AS s
        LEFT JOIN raw_in_w AS r
          ON r.tenant_id=s.tenant_id
         AND r.source_system=s.source_system
         AND r.event_id=s.event_id
        WHERE r.event_id IS NULL
    ) AS stream_outside_raw_window
FROM m;
```

Output: `expected=8`, `raw_unique_in_w=8`, `stream_total_rows=8`, `raw_w_missing_in_stream=1`, `stream_outside_raw_window=1`. The final two counts expose **missing E08 and out-of-scope E09**, despite equal row counts.

If no verified manifest exists, the query returns 0 rows or false flags: **UNKNOWN_SOURCE_COVERAGE**—never infer that raw is source-complete.

### 16.3. Checking Amounts by Currency

All amounts in the example are **VND**. Across multiple currencies, never add across them blindly:

```sql
SELECT
    publication_id,
    currency_code,
    COUNT(*) AS event_count,
    SUM(amount_minor) AS total_amount_minor
FROM dq_recon_contribution
WHERE publication_id IN ('stream-W0-r1','batch-W0-r1')
GROUP BY publication_id,currency_code
ORDER BY currency_code,publication_id;
```

Converting USD/VND for cross-currency totals requires an approved **FX rate version, effective timestamp, rounding policy, and business sign-off**, while still reconciling raw totals **per currency first**.

## 17. Late Side Output and Explainable Reconciliation

E08 has `event_at=10:04:45` and arrived after watermark crossed `10:07`, keeping it out of stream r1. Persist a transparent record:

```text
late_event_id          = E08
window_id              = W0
event_at               = 10:04:45Z
received_at            = 10:07:15Z
watermark_at_decision  = 10:07:05Z
window_end             = 10:05:00Z
grace                  = 2 minutes
decision               = TOO_LATE_SIDE_OUTPUT
accepted_into_r1       = false
raw_payload_hash       = h08
source_snapshot_id     = raw-1015
owner                  = orders-stream-owner
next_action            = RESTATEMENT_REVIEW
```

You cannot claim `late_gap=E08` purely from noting E08's absence in the stream; you need **side-output/audit data and watermark policy records**. Without evidence, report **UNKNOWN_MISSING_STREAM_KEY**, never guessing "it probably arrived late."

### 17.1. Distinguishing Three Reconciliations

1. **Source-to-raw:** manifest 8, raw W0 8 → complete intake as of 10:15.
2. **Raw-to-stream-decision:** raw W0 8 = valid W0 accepted 7 + too-late 1 → classified if backed by audit logs.
3. **Accepted-to-published:** 7 accepted for W0 must match 7 published for W0. Instead stream r1 emitted **8** by pulling in E09 → **publication correctness fail**, regardless of E08's documented late rejection.

**These are three distinct checks.** An **accepted-to-published PASS** proves neither source completeness nor absence of side-output omissions; a **raw-to-decision PASS** does not verify publications stayed inside window boundaries.

### 17.2. Never Let E08 Mask E05 and E09

Even if the owner accepts dropping E08 as overdue, still **BLOCK** on E05's wrong amount and E09's wrong window. Persist all active reason codes:

```text
GAP_TOO_LATE_WITH_EVIDENCE: E08
OUT_OF_WINDOW_PUBLISHED: E09
AMOUNT_MISMATCH: E05
source_receipt_coverage: 100% (at raw-1015)
stream_window_correct_key_coverage: 87.5%
publication_status: NOT_READY
```

## 18. Reconciliation Gates: PASS, WARN, BLOCK, UNKNOWN, NOT_COMPARABLE

| Outcome | Condition | Decision |
|---|---|---|
| **PASS** | Contract/source scopes compatible, completeness meets policy, keys/values/finality match | Usable as readiness evidence |
| **WARN / EXPECTED_TEMPORARY_GAP** | Provisional stream or permitted late omissions, evidenced and within deadline | Record limits; not final parity PASS |
| **BLOCK** | Wrong window, duplicate output, currency/value mismatch, stale CDC overwrite, permission breach, or hard SLA breach | Do not release officially to impacted consumers |
| **UNKNOWN** | Missing manifest, authoritative truth, watermark audit, finality flag, key lineage, or unexecuted check | Never infer PASS; gather evidence |
| **NOT_COMPARABLE** | Mismatched source/window/grain/semantic versions lacking an approved adapter | Do not compute parity percentage; align contracts or select another pair |
| **READY_WITH_LIMITATIONS** | Only deviations explicitly permitted by consumer policy, carrying approval, disclosures, owner, expiry, and restricted scope | Strictly scoped publication |

Real runs often encounter **hard failures paired with missing evidence**: e.g., E09 confirmed out-of-window while one partition lacks a manifest. Final status is **BLOCK**, while retaining `UNKNOWN_SOURCE_PARTITION`. Never let a single summary status erase secondary investigation reasons.

### 18.1. Consumer-Specific Gates

| Constraint | Finance settlement | Ops trend preview |
|---|---|---|
| Window/event key correctness | Hard gate | Hard gate unless policy defines custom projection |
| Per-key amount in right currency | Hard gate | May be inapplicable if Ops **never reads/exports amounts** (verify projection) |
| Missing late events | Usually requires restatement / full source pre-settlement | May allow temporary view with disclosure and expiry |
| Final publication revision | Mandatory | May accept labeled provisional data |
| Source manifest | Mandatory | Minimum policy-defined evidence required |
| Data permissions/tenant | Hard gate | Hard gate |
| Consumer deadline | Business hard gate | Approved operational SLA |

**Never widen amount-tolerance thresholds to hide per-key calculation errors.** Settlement data may require blocking over a single bad transaction even if batch-wide mismatch percentages over millions of rows appear tiny.

## 19. Java 17+: Comparing Metadata, Keys, and Values

This Java example compares **two pinned-version publications**. It touches no external sources, demonstrating per-event comparison and structured reason codes. Uses `BigDecimal` for integer minor units with separate totals per currency. Missing/duplicate keys or mismatched contract metadata are never silently ignored.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class StreamBatchReconciliation {
    record Key(String tenant, String source, String eventId) {}

    record Contribution(
        Key key,
        Instant eventAt,
        String currency,
        BigDecimal amountMinor
    ) {}

    record Contract(
        String dataset,
        String sourceSnapshot,
        String tenant,
        String source,
        Instant windowStart,
        Instant windowEnd,
        String grain,
        String semanticVersion,
        String ruleVersion,
        String referenceVersion,
        boolean isFinal
    ) {}

    record Publication(
        String publicationId,
        Contract contract,
        List<Contribution> rows
    ) {}

    record Finding(String reason, Key key, String detail) {}

    record Result(
        String status,
        int streamRowCount,
        int batchRowCount,
        Map<String, BigDecimal> streamTotals,
        Map<String, BigDecimal> batchTotals,
        List<Finding> findings
    ) {}

    private static Map<String, BigDecimal> totals(
            List<Contribution> rows) {
        Map<String, BigDecimal> sums = new LinkedHashMap<>();
        for (Contribution row : rows) {
            if (row.currency() != null
                    && row.amountMinor() != null) {
                sums.merge(
                    row.currency(), row.amountMinor(),
                    BigDecimal::add
                );
            }
        }
        return Map.copyOf(sums);
    }

    private static boolean comparable(Contract s, Contract b) {
        return s.isFinal()
            && b.isFinal()
            && Objects.equals(s.dataset(), b.dataset())
            && Objects.equals(s.sourceSnapshot(),
                              b.sourceSnapshot())
            && Objects.equals(s.tenant(), b.tenant())
            && Objects.equals(s.source(), b.source())
            && Objects.equals(s.windowStart(), b.windowStart())
            && Objects.equals(s.windowEnd(), b.windowEnd())
            && Objects.equals(s.grain(), b.grain())
            && Objects.equals(s.semanticVersion(),
                              b.semanticVersion())
            && Objects.equals(s.ruleVersion(), b.ruleVersion())
            && Objects.equals(s.referenceVersion(),
                              b.referenceVersion());
    }

    public static Result compare(
            Publication stream, Publication batch) {
        Objects.requireNonNull(stream);
        Objects.requireNonNull(batch);
        Objects.requireNonNull(stream.contract());
        Objects.requireNonNull(batch.contract());
        Objects.requireNonNull(stream.rows());
        Objects.requireNonNull(batch.rows());

        List<Finding> issues = new ArrayList<>();
        if (!comparable(stream.contract(), batch.contract())) {
            issues.add(new Finding(
                "NOT_COMPARABLE_CONTRACT", null,
                "Different contract/snapshot or nonfinal output"
            ));
            return new Result(
                "NOT_COMPARABLE", -1, -1,
                Map.of(), Map.of(), List.copyOf(issues)
            );
        }

        Map<Key, Contribution> s = new LinkedHashMap<>();
        Map<Key, Contribution> b = new LinkedHashMap<>();
        boolean duplicateKey = false;

        for (Contribution row : stream.rows()) {
            if (row == null || row.key() == null) {
                issues.add(new Finding(
                    "INVALID_STREAM_ROW", null, "Missing key"
                ));
                duplicateKey = true;
                continue;
            }
            if (s.putIfAbsent(row.key(), row) != null) {
                duplicateKey = true;
                issues.add(new Finding(
                    "DUPLICATE_STREAM_KEY", row.key(),
                    "Same key twice within publication"
                ));
            }
        }
        for (Contribution row : batch.rows()) {
            if (row == null || row.key() == null) {
                issues.add(new Finding(
                    "INVALID_BATCH_ROW", null, "Missing key"
                ));
                duplicateKey = true;
                continue;
            }
            if (b.putIfAbsent(row.key(), row) != null) {
                duplicateKey = true;
                issues.add(new Finding(
                    "DUPLICATE_BATCH_KEY", row.key(),
                    "Same key twice within publication"
                ));
            }
        }

        // Never let Maps silently overwrite duplicate keys.
        if (duplicateKey) {
            return new Result(
                "BLOCK_DUPLICATE_OR_INVALID_KEY",
                stream.rows().size(), batch.rows().size(),
                totals(stream.rows()), totals(batch.rows()),
                List.copyOf(issues)
            );
        }

        Contract c = stream.contract();
        Set<Key> union = new LinkedHashSet<>(s.keySet());
        union.addAll(b.keySet());

        for (Key key : union) {
            Contribution left = s.get(key);
            Contribution right = b.get(key);

            if (!Objects.equals(key.tenant(), c.tenant())
                    || !Objects.equals(key.source(), c.source())) {
                issues.add(new Finding(
                    "OUT_OF_SCOPE_KEY", key,
                    "Tenant/source not in contract"
                ));
            }

            if (left == null) {
                issues.add(new Finding(
                    "MISSING_IN_STREAM", key,
                    "Batch has key; stream has no key"
                ));
                continue;
            }
            if (right == null) {
                issues.add(new Finding(
                    "EXTRA_IN_STREAM", key,
                    "Stream key is absent from batch"
                ));
            }

            // Check both outputs against event-time window.
            for (Contribution row : new Contribution[]{left,right}) {
                if (row == null) continue;
                if (row.eventAt() == null
                        || row.currency() == null
                        || row.amountMinor() == null
                        || row.amountMinor().stripTrailingZeros()
                            .scale() > 0) {
                    issues.add(new Finding(
                        "INVALID_CONTRIBUTION", key,
                        "Missing time/currency/amount or noninteger minor unit"
                    ));
                    continue;
                }
                if (row.eventAt().isBefore(c.windowStart())
                        || !row.eventAt().isBefore(c.windowEnd())) {
                    issues.add(new Finding(
                        "OUT_OF_WINDOW", key,
                        row.eventAt().toString()
                    ));
                }
            }

            if (right == null) continue;

            boolean different =
                !Objects.equals(left.eventAt(), right.eventAt())
                || !Objects.equals(
                    left.currency(), right.currency())
                || left.amountMinor() == null
                || right.amountMinor() == null
                || left.amountMinor().compareTo(
                    right.amountMinor()) != 0;

            if (different) {
                issues.add(new Finding(
                    "VALUE_MISMATCH", key,
                    "Event time, currency or amount differs"
                ));
            }
        }

        return new Result(
            issues.isEmpty() ? "PASS" : "BLOCK",
            stream.rows().size(), batch.rows().size(),
            totals(stream.rows()), totals(batch.rows()),
            List.copyOf(issues)
        );
    }

    static Contribution row(
            String eventId, String eventAt, String amount) {
        return new Contribution(
            new Key("T1", "ORDER_API", eventId),
            Instant.parse("2026-12-10T" + eventAt + "Z"),
            "VND", new BigDecimal(amount)
        );
    }

    public static void main(String[] args) {
        Contract contract = new Contract(
            "order_event_contribution",
            "raw-1015", "T1", "ORDER_API",
            Instant.parse("2026-12-10T10:00:00Z"),
            Instant.parse("2026-12-10T10:05:00Z"),
            "tenant+source+event_id",
            "net-amount-v1", "order-v3", "currency-map-v2",
            true
        );

        Publication batch = new Publication(
            "batch-W0-r1", contract, List.of(
                row("E01","10:00:15","100000"),
                row("E02","10:00:40","200000"),
                row("E03","10:01:20","50000"),
                row("E04","10:02:00","0"),
                row("E05","10:02:35","75000"),
                row("E06","10:03:10","125000"),
                row("E07","10:04:20","30000"),
                row("E08","10:04:45","20000")
            )
        );

        Publication stream = new Publication(
            "stream-W0-r1", contract, List.of(
                row("E01","10:00:15","100000"),
                row("E02","10:00:40","200000"),
                row("E03","10:01:20","50000"),
                row("E04","10:02:00","0"),
                row("E05","10:02:35","70000"),
                row("E06","10:03:10","125000"),
                row("E07","10:04:20","30000"),
                row("E09","10:05:10","60000")
            )
        );

        Result result = compare(stream,batch);
        System.out.println(result.status());
        // BLOCK
        System.out.println(result.streamRowCount()
            + " / " + result.batchRowCount());
        // 8 / 8
        System.out.println(result.streamTotals());
        // {VND=635000}
        System.out.println(result.batchTotals());
        // {VND=600000}
        for (Finding f : result.findings()) {
            System.out.println(f.reason() + " " + f.key());
        }
        // VALUE_MISMATCH E05
        // EXTRA_IN_STREAM E09
        // OUT_OF_WINDOW E09
        // MISSING_IN_STREAM E08
    }
}
```

### 19.1. Notes on the Java Code

- This is a **pure in-memory illustration**. Real publications also require consumed offset/scope metadata and late side-output trails for **same-cutoff parity**; matching `sourceSnapshot` strings in this demo do not prove streaming ingested E08.
- `compare` returns **BLOCK** whenever compatible metadata still exhibits diffs. Where valid expected late gaps exist, a policy engine classifies **EXPECTED_LATE_GAP** separately from **UNEXPLAINED_MISMATCH**, rather than giving every missing key the same severity.
- The code enforces `NUMERIC` integer minor units; across currencies, **compare separately** rather than summing `streamTotals["VND"]+streamTotals["USD"]`.
- `putIfAbsent` flags duplicate keys rather than clearing retry evidence. Production needs raw delivery logs plus hash/identity versioning.
- `isFinal=true` does not verify source completeness. When stream is non-final or metadata differs, return `NOT_COMPARABLE` rather than fabricating parity scores.
- Never compare money using Java `double`; `BigDecimal.compareTo` compares numerical value while precision/scale contracts still need verification.
- The code neither publishes outputs nor alters facts or grants approvals; orchestrators enforce permissions, consumer deadlines, transactions, idempotency, and auditing.

## 20. Remediation: Fixing the Window, Fixing Value Calculation, and Restating Late Events

Three distinct remediations apply here:

1. **E09:** fix stream windowing so event time `10:05:10` routes to **W1**, never W0. Regression-test `[start,end)` boundary semantics.
2. **E05:** confirm true source amount 75,000 and fix the stream transform/rule/reference so stream emits **75,000**. Reconcile per-key values against source truth.
3. **E08:** raw belongs in W0 yet arrived post-final; decide to **restate W0** if consumers mandate completeness or policy allows restating finalized windows. Preserve late audit records and approvals.

Once approved, run a **replay / deterministic recomputation from immutable raw** using certified rule versions. **Never copy batch output directly over stream output to force parity PASS**: that fakes equality without proving stream logic was fixed.

### 20.1. Post-Remediation Revision

```text
stream-W0-r2:
  included E01,E02,E03,E04,E05,E06,E07,E08
  excluded E09 (belongs to W1)
  E05 amount_minor = 75000
  count=8
  sum=600000 VND

batch-W0-r1:
  included E01,E02,E03,E04,E05,E06,E07,E08
  count=8
  sum=600000 VND

per-key difference:
  missing=0, extra=0, value_mismatch=0
```

At this stage **parity can PASS**, once input scopes, versions, amount accuracy, and publication lineage are verified. **Finance readiness** still checks deadlines: if the restatement publishes after settlement cutoff, manage SLA/approvals explicitly despite accurate values.

### 20.2. Never Overwrite Publication r1

Record:

```text
publication_id      = stream-W0-r2
supersedes          = stream-W0-r1
reason_codes        = LATE_E08, WINDOW_MISROUTE_E09,
                      VALUE_CORRECTION_E05
source_snapshot     = raw-1015
rule_version        = order-v3-fixed-build
approved_by         = finance-data-owner
published_at        = ...
reconciliation_ref  = cmp-W0-r2
consumer_notify_ref = ...
```

Never update r1 in place so audits falsely make it look "always right." Any consumer that already read r1 may require **marking r1 superseded**, notifications, downstream report recalculation, and reconciling published deltas.

### 20.3. Guard Against Duplicate Corrections

- Publication unique key: `(dataset,window,group,revision)` plus payload hash.
- Monotonic revisions; repeating identical revision/hash → idempotent no-op.
- Repeating the same revision with a differing payload → **REVISION_CONFLICT**.
- Commit projection and outbox inside one transaction where architecture permits.
- Consumers must handle replacement/delta/retraction and ACK exact versions.
- Post-final restatements need approval/incident links—never merely slide watermarks backward to "re-pull" events.

## 21. Continuous Reconciliation Dashboards and Alerts

Do not show only "matching batch runs."

| Metric | Definition | Purpose |
|---|---|---|
| `expected_comparisons` | Scheduled window/group/consumer reconciliations | Denominator catching **unexecuted jobs** |
| `comparison_coverage` | Eligible comparable publication pairs / expected | Prevents hiding UNKNOWN |
| `not_comparable_count` | Mismatched metadata / source cutoff / grain | Fixes contracts |
| `key_symmetric_diff` | Missing + extra event keys | Exposes population divergence |
| `value_mismatch_keys` | Shared keys differing on key fields | Catches transform/semantic bugs |
| `out_of_window_event_count` | Published records whose event time sits outside window | Catches windowing bugs |
| `signed_amount_delta_by_currency` | Stream sum − Batch sum per currency | Aggregate delta |
| `absolute_amount_delta_by_key` | Sum of per-key absolute deltas per currency | Catches offsetting discrepancies |
| `expected_late_gap_count` | Missing keys backed by side-output/watermark audit | Policy-explained lateness |
| `unexplained_gap_count` | Missing keys lacking proven explanation | Top-priority investigation |
| `duplicate_output_keys` | Duplicate keys inside a publication | Broken exactly-once effect |
| `revision_churn` | Revisions per window and supersession count | Consumer stability |
| `source_manifest_coverage` | Unique raw / manifest expected | Source completeness |
| `reconciliation_lag` | Elapsed time from window finality to reconciliation completion | Reconciliation SLA |
| `restate_backlog_age` | Age of unresolved discrepancies | Outstanding remediation risk |
| `consumer_stale_version_count` | Consumers still serving superseded publications | Downstream staleness risk |

**Segment dashboards by tenant, source, window, consumer, policy, rule version, and currency.** A tiny settlement discrepancy can be a hard gate; a small count variance in a preview dashboard might pass with disclosures and expiry. Never inflate "parity percentage" by excluding uncompared windows from the denominator.

### 21.1. Alert Thresholds and Baselines

- **Hard gate:** wrong window, duplicate output, unauthorized data, high-impact value/key errors, stale CDC overwrites.
- **Unknown gate:** missing manifests, watermarks, source offsets, or schema/semantic evidence.
- **Warning:** provisional streams within grace or consumer-approved documented late gaps.
- **Trend:** reconciliation failure rates per source/partition, late-side-output backlogs, revision churn, latency.

Thresholds require sign-off **before seeing results**, with versions and owners—never loosen thresholds merely to raise PASS counts.

## 22. Runbook for Resolving Stream-vs-Batch Discrepancies

1. **Intake:** collect `comparison_id`, stream/batch publication IDs, status, and reason codes.
2. **Freeze evidence:** raw snapshots, source manifests, broker offsets, watermark/late-output logs, schema/semantic versions.
3. **Verify contract alignment:** event-time window, tenant, grain, currency, rule/reference versions, and source cutoffs; return `NOT_COMPARABLE` if incompatible.
4. **Separate causes:** missing, extra, value diff, out-of-window, duplicate, stale CDC, clock skew, incomplete source.
5. **Check source correctness:** inspect authoritative manifests or ledgers to learn which side is right; **never assume batch is automatically right**.
6. **Size blast radius:** affected event IDs, amounts/currencies, merchants/tenants, consumers, and published periods.
7. **Protect high-risk consumers:** gate Finance/settlement or access-sensitive feeds immediately on hard failures.
8. **Plan remediation:** parser/transform/window fix, replay, or late restatement with owner and approvals.
9. **Dry run over pinned raw:** recompute stream/batch independently and diff by key/amount before touching active outputs.
10. **Publish new revision:** use revisions/idempotency/outbox, `supersedes`, and audits; preserve prior revisions.
11. **End-to-end verification:** manifest→raw→decisions→publication, source keys and currency totals, deadlines/ACKs.
12. **Close incident:** add regression tests, tune alerts, obtain owner sign-off, and monitor against recurrence.

### 22.1. When Must You Halt Immediately?

- Unresolved payload conflict on the same event ID.
- Any Finance consumer reading wrong per-key amounts.
- W1 events appearing inside a W0 publication.
- Stream current entity state regressing source version under reordering.
- Unverified source snapshot/manifest or TOCTOU drift between check and commit.
- Revision conflict while sinks continue summing deltas.
- Broken tenant/PII permissions.
- Inability to identify which publication revision downstream consumers actually used.

Never run direct `UPDATE` statements on fact tables just to force numbers to "match batch" without root-cause evidence and rollback plans.

## 23. Practice Exercises With Solutions

### 23.1. Exercise A — Equal Row Counts Yet Differing Keys

Batch W0 holds `{E01,E02,E03,E04,E05,E06,E07,E08}`. Stream W0 holds `{E01,E02,E03,E04,E05,E06,E07,E09}`.

**Prompt:** Compute both counts, intersection, missing, extra, and union. Does matching row count justify parity PASS?

**Answer A:**

```text
|Batch| = 8
|Stream| = 8
Intersection = {E01,...,E07} → 7
Batch \ Stream = {E08}      → 1 missing
Stream \ Batch = {E09}      → 1 extra
Union = 9
```

**No.** Both have count 8 yet **symmetric key diff=2**. Investigate E08 late-side-output status, E09 window membership, and shared-key values.

### 23.2. Exercise B — Explaining Monetary Deltas

Batch totals **600,000**; stream totals **635,000**. Stream misses E08 (**20,000**), adds extra E09 (**60,000**), and understates E05 by **5,000**.

**Prompt:** Prove the total delta and compute total absolute discrepancy across all causes.

**Answer B:**

\[
\Delta_{\mathrm{signed}}=-20{,}000+60{,}000-5{,}000
=35{,}000
\]

\[
\Delta_{\mathrm{absolute}}=20{,}000+60{,}000+5{,}000
=85{,}000
\]

**35,000** represents net delta; **85,000** represents total absolute deviation across contributions here. Never label either figure real financial loss until mapped to settlement/refund/compensation mechanics.

### 23.3. Exercise C — Matching Totals Yet Wrong Per Key

Batch: `A=900,000`, `B=100,000`; stream: `A=100,000`, `B=900,000`, same currency and event window.

**Prompt:** Does summing catch the error? How many value mismatches exist?

**Answer C:** Both total **1,000,000** with `row_count=2` and identical key sets, yet **2 value mismatches** exist. Always compare amounts per key/currency rather than sums alone. Settlement feeds **BLOCK** on hard gate.

### 23.4. Exercise D — Gap From Late Source Arrival

Window W0 closed under stream grace at watermark `10:07`. Event E08 occurred `10:04:45`, arrived `10:07:15`, watermark at decision `10:07:05`. Batch ran at 10:15 and included E08.

**Prompt:** Which window owns E08? Can E08 simply be patched into finalized stream r1? What evidence proves an expected late gap?

**Answer D:** E08 belongs to **W0** because `event_at<10:05`. Under example policy (`watermark≥10:07`), it was too late. Never silently mutate final r1; persist **raw, watermark-at-decision, grace/policy version, late side output, and source event identity**, get approval if restatement is warranted, publish r2, and notify consumers. Absent evidence, label it **UNKNOWN** instead of guessing lateness.

### 23.5. Exercise E — Wrong Period From Ingestion Time

E09 occurred at `10:05:10Z` and arrived `10:05:11Z`; stream W0 spans `[10:00,10:05)` yet includes E09.

**Prompt:** Is E09 "arriving too late"? What must be checked?

**Answer E:** **No.** E09 belongs to **W1** by event time, not W0. This is **OUT_OF_WINDOW_PUBLISHED**, caused by broken window keys, join/filter bugs, timezone/precision bugs, or partitioning errors. Check window boundaries, grouping keys, event time vs. processing time, and boundary regression suites; **BLOCK** W0 for period-sensitive use cases.

### 23.6. Exercise F — Mismatched Grain: CDC Events vs. Order State

Source emits **3 events** for order O42: CREATED v10, PAID v12, and CONFIRMED v11 arriving out of order. Batch outputs **1 current order row**.

**Prompt:** Can you require `stream_event_count=batch_order_row_count`? Which final version must win if v12 is newest?

**Answer F:** No; the two datasets have **different grain**. Fold stream CDC by **source version**, have batch rebuild current state at the same cutoff, and compare **one current order O42 at v12**, not `3=1`. Never let late-arriving v11 overwrite v12. Matching version with differing payload raises a version conflict.

### 23.7. Exercise G — Double-Counted Revisions

Stream emits `revision1, count=7` and `revision2, count=8`, while batch final count=8. Consumers `SUM` both messages and show 15.

**Prompt:** What failed and how do you fix it?

**Answer G:** Consumers treated **replacement snapshots** as deltas, inflating counts. Use **per-window/group upserts keyed by monotonically increasing revision** to keep 8, or switch to proper delta/retraction contracts. Duplicate revision deliveries stay idempotent; matching revision with mismatched hash raises **REVISION_CONFLICT**.

### 23.8. Exercise H — Can Completeness Be Checked Without a Manifest?

Stream and batch both show `100,000 unique keys` with matching counts and sums; the source hasn't supplied an expected manifest and both read shared raw storage that could lack a partition.

**Prompt:** What are the parity and completeness verdicts?

**Answer H:** You may pass **parity over observed inputs** if key/value checks succeed under compatible contracts. Yet **source completeness is UNKNOWN**, because both engines may have dropped the exact same data. Never compute `100,000/100,000=100%` as observed/observed; check heartbeats, expected partitions, manifests, or authoritative sources before releasing to sensitive consumers.

### 23.9. Exercise I — Different Semantic Contracts

Stream computes `amount_minor=gross`, while batch computes `amount_minor=net`. Both contain 5,000 keys for the same window; totals differ by 10%.

**Prompt:** Should this raise a logic parity FAIL first or NOT_COMPARABLE? What is required to compare them?

**Answer I:** **NOT_COMPARABLE_CONTRACT** first, because identical field names carry differing business definitions. Use explicit semantic versions and exact tax/discount/refund adapters with effective dates and approval to normalize both to **net or gross**, then compare per key—never guess a 1.1 divisor.

### 23.10. Exercise J — Consumer-Specific Decisions

After fixing E09's window and E05's amount, streaming still omits too-late E08. Finance requires 100% of source keys pre-settlement; Ops only plots trends and allows temporary labeled figures with an owner/expiry.

**Prompt:** What are the decisions for both consumers?

**Answer J:** Finance is **NOT_READY** until restatement/source completeness and all hard gates pass. Ops **may be READY_WITH_LIMITATIONS** when policy permits missing late events, zero other errors remain, a **banner states 1 missing event, scope/as-of, owner, expiry, refresh plan**, and provisional figures are barred from settlement. If Ops also relies on an affected metric or out-of-window record, BLOCK instead of exempting it.

### 23.11. Exercise K — Designing a Regression Test Plan

A team fixes stream windowing and wants to prevent recurrence.

**Prompt:** Propose at least ten test cases for stream-batch reconciliation.

**Suggested Answer K:**

1. Event at exact `window_end` lands in the next window.
2. Late event **within grace** updates the right revision cleanly.
3. Too-late event routes to durable side output with watermark audit trail.
4. Equal batch/stream counts with **one missing and one extra key** still FAIL.
5. One-key amount error offset by another key's opposite delta still FAILS.
6. Matching event ID/hash retries do not duplicate publications.
7. Matching event ID with differing hash triggers `BLOCK_IDENTITY_CONFLICT`.
8. CDC v12 arriving prior to v11 avoids stale overwrites.
9. Consumer receiving multiple replacement revisions does not sum totals.
10. Missing manifest / source partition yields `UNKNOWN_COVERAGE`.
11. Differing semantics/grain/currency yield `NOT_COMPARABLE` without fake parity scores.
12. Events arriving post-final enter restatements only with proper approval.
13. Differing source cutoff/offset bounds report explicit input gaps rather than same-cutoff parity.
14. Source snapshots mutating between validation and commit are blocked via transactions/versions (anti-TOCTOU).
15. Any W1 event sitting inside W0 raises `BLOCK_OUT_OF_WINDOW`.
16. Consumers adopt new revisions cleanly while old revisions stay superseded/audited.

## 24. Common Pitfalls

| Pitfall | Consequence | Correct approach |
|---|---|---|
| Comparing `COUNT(*)` alone | Missing and extra keys cancel out | `FULL OUTER JOIN` / bidirectional `EXCEPT` |
| Comparing `SUM(amount)` alone | Offsetting errors cancel out | Per-key / per-currency value comparison |
| Assuming batch is always right | Shared bugs or wrong batch snapshot | Independent source manifests / authoritative truth |
| Comparing provisional stream with final batch and paging bugs | False alarms over valid grace arrivals | Comparison maturity / finality gating |
| Equating stream final with source complete | Too-late events still drop | Manifest and side-output reconciliation |
| Binning event-time windows by ingestion time | Transactions shift into wrong period | Contract-defined event-time windowing |
| Folding stream revisions with `SUM` | Inflated counts/sums | Replacement/upsert or delta/retraction semantics |
| Comparing CDC event counts to entity row counts | Broken grain | Normalize via source state/lineage |
| Using cross-partition offsets as entity version | Stale state overwrites newer versions | Source versions / CDC sequence numbers |
| Summing mixed currencies in one `SUM` | Meaningless totals | Group by currency and units |
| Mapping `NULL→0` so metrics reconcile | Conceals missing evidence | UNKNOWN states and validity gates |
| Certifying accuracy from shared raw input | Parity passes while both are wrong | Independent authoritative truth |
| Checking accepted↔published only | Hides late side outputs and source drops | Manifest→raw→decisions→output end-to-end |
| Grabbing arbitrary "latest published" | Mixes revisions | Pin publication IDs and versions |
| Copying batch output onto stream output | Fake parity leaving stream bug unfixed | Independent rebuild + regression tests |
| Overwriting finalized snapshots in place | Destroys audit/consumer history | Approved supersede/restate revisions |
| Omitting comparison coverage metrics | Failure rates drop when jobs stop running | Expected comparisons / UNKNOWN denominators |
| Waiving window bugs due to "small count" | Period leakage and monetary distortion | Enforce hard business gates |
| Ignoring consumer deadlines | Parity PASS yet released too late | Dedicated readiness SLAs |
| Skipping tenant/permission checks | Correct math over unauthorized data | Enforce access/purpose gates |

## 25. Key Takeaways

**Reconciling stream results with batch results** is never subtracting two end-of-day totals. First **freeze both pinned publication versions**, verify **source snapshots/offset bounds, event-time windows, grain, semantic/rule/reference versions, and finality**; then verify **manifest→raw**, classify **accepted/late side outputs/quarantine**, reconcile **key sets bidirectionally**, compare **values per key and currency**, and finally evaluate aggregates, deadlines, and consumer permissions. In our **8-vs-8** case, streaming still fails due to **missing E08, extra E09, and wrong amount E05**; the +35,000 net total simply reflects three distinct bugs with separate causes. Separate **expected late gaps** from **windowing/value bugs**, never equate batch with unverified ground truth, never allow revisions to sum or stale CDC writes to overwrite newer state, and release only with **complete evidence, passing hard gates, reconciled versions, clear approvals/owners, and auditable replay/restatement trails**.
