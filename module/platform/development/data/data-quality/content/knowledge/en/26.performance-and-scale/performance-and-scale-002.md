# Choosing Full, Sampled, or Incremental Checks

## Lesson Objectives

In the **DATA_QUALITY** module, checking large datasets is not merely about making a single SQL query run faster. A dataset of hundreds of millions of rows may require **full checks** to avoid missing critical transaction errors, **sampling** to estimate a property with published statistical error bounds, or **incremental checks** to process only changed records and their dependent scopes. Picking the wrong strategy can make a dashboard fast and cheap while **delivering bad data to consumers**.

This lesson belongs to the **Performance and Scale** chapter, covering **"Choosing Full, Sampled, or Incremental Checks."** We compare all three approaches under consistent **grain, population, source manifest, rule version, reference snapshot, as-of, and quality gate** assumptions. You will practice six quality dimensions (**completeness, validity, accuracy, consistency, uniqueness, and timeliness**) using a PostgreSQL fixture and a Java 17 simulation.

After completing this lesson, you will be able to:

1. Identify which units **full**, **sampled**, and **incremental** checks actually evaluate.
2. Distinguish **rule detection** from **metric estimation** and **publication gates**; know when full checks cannot be replaced by sampling.
3. Compute the **probability of missing rare defects** under simple random sampling, design stratified sampling, and control bias.
4. Read a metric's **numerator, denominator, UNKNOWN, NOT_APPLICABLE, distinct business keys**, and confidence properly.
5. Design CDC replay with **offsets/checkpoints, updates/deletes/late inserts, idempotency, dependency invalidation**, and periodic reconciliation.
6. Explain why **uniqueness, FK/reference, cross-row aggregates, and schema/policy changes** have wider re-evaluation scopes than field-local rules.
7. Use PostgreSQL to reproduce **2 windows × 60 events**, apply **5 CDC changes**, and compare all three strategies and their real differences.
8. Use Java 17 to build an independent evaluator verifying pre/post-CDC results, sample selection, and check versioning.
9. Measure performance meaningfully via scan bytes, memory/shuffle, p95 latency, replay time, quality coverage, and cost — never assuming faster runtime from naive O-notation.
10. Design operations combining **full checks for hard constraints**, incremental evaluation for changed scopes, and sampling for appropriate audits/estimates.

**Scope:** All stream names, thresholds, source versions, timestamps, counts, and publishing policies in this lesson are **hypothetical fixtures**. They are not universal organizational standards. Modifying sampling or publishing controls for critical data requires confirmation from both the data owner and downstream consumers.

---

## 1. Three Checking Strategies Answer Different Questions

| Criterion | **Full** | **Sample** | **Incremental** |
| --- | --- | --- | --- |
| Target evaluated | All **eligible logical units** in the snapshot/scope. | A subset chosen with a defined **inclusion design**. | Changes and their **dependency closure**. |
| Core question | "Are there any violations in the population under this rule?" | "What is the estimated population rate/property and its margin of error?" | "Compared to the verified checkpoint, how has quality state changed?" |
| Typical guarantee | Evaluates the declared population **if source and rule evidence are complete**. | Can miss defects; detection probability depends on design and prevalence. | Can match full results **if logs drop nothing and state/invalidation are sound**. |
| Best suited for | P0 hard gates, reconciliations, compliance, coverage audits. | Exploratory profiling, distributions, manual review, QA soft signals. | Streaming/batch CDC, high-frequency updates, low-latency monitoring. |
| Risks | High scan/I/O/compute, SLA misses, hot partitions. | Sampling bias, missed rare defects, wrong denominator. | Missing deletes, late backfills, stale joins/references, bad checkpoints. |
| Observed cost | Reads many records or indexes/state; pushdown may help. | Lower reads **only if sampled before expensive computation**. | Reads change log + affected state/joins; not always proportional to changed rows alone. |
| What to verify | Source manifest, rule coverage, resources/latency. | Seed/design, strata, weights, precision, and exclusions. | Checkpoints, practical end-to-end semantics, rebuild/reconcile. |

**Even a full check can be wrong**: if the source manifest is missing 100 records while the query scans all 900 received rows, checking all 900 **does not prove 100% source completeness**. Conversely, an incremental engine with complete change logs, parent/reference versions, and proper recomputation can match full **logical equivalence** without scanning every record on every evaluation.

### 1.1. Distinguishing Six Commonly Confused Concepts

- **Full data scan:** reads all materialized records; not necessarily the full business population if the source is incomplete.
- **Full rule evaluation:** evaluates every **eligible** record, relationship, or window under the rule; may use indexes, precomputed features, or materialized state instead of a physical full scan.
- **Sampled rule evaluation:** evaluates only a sample; may suffice to spot trends, not to certify the absence of defects.
- **Incremental rule maintenance:** updates results from source changes and **dependency closure**, rather than merely applying predicates to changed rows.
- **Monitoring/alerting:** threshold signals in near real time, which may use samples or incremental data and usually are not the final publish decision.
- **Publication quality gate:** decides whether data may be released to consumers; may require full/hard verification, sign-off, or quarantine.

Never use the word "full" to imply **business truth** when authorities or references remain unverified. Technical coverage and business quality are distinct checks.

### 1.2. What Must Be Fixed Before Comparing Strategies

1. `source_system/tenant/dataset/partition` and business scope.
2. `logical_event_id`, record revision, and deduplication rule.
3. `event_time`, `ingestion_time`, window, and watermark/finality.
4. `manifest_expected_unique`, source offset range, checksum, and as-of.
5. `rule_id/version` and applicability/eligibility.
6. `reference_snapshot/effective_time` and authority for accuracy/consistency verdicts.
7. `UNKNOWN`, `NOT_APPLICABLE`, quarantined records, and deleted/tombstoned events.
8. `CDE_criticality`, downstream usage, and **hard veto vs soft threshold**.
9. `evaluation_snapshot`/checkpoint; never mix W1 and W2 arbitrarily.
10. `cost_budget/SLA` and approved miss-risk tolerance.

When populations, rule versions, or timestamps differ, result discrepancies **cannot be attributed to the checking strategy** without a corresponding bridge or replay.

---

## 2. When Do You Need Full Checks?

### 2.1. Cases Requiring Population-Level Guarantees

Full evaluation or a proven equivalent is typically prioritized for:

- **P0 amounts/permissions/settlement:** a single confirmed error can BLOCK release.
- **Source count/key reconciliation:** expected IDs/offsets/checksums vs observed; must detect **records that never arrived**, not only defects in arrived rows.
- **Hard schema/domain constraints** with severe consequences: mandatory identifiers, cross-tenant isolation.
- **Uniqueness** across namespaces and key groups prone to fan-out.
- **Referential integrity** at business time with complete reference state.
- **Financial aggregate conservation:** debit = credit sums per currency, period, and source ledger.
- **Full publication decisions** requiring every unit to be checked or transparently quarantined.
- **Periodic reconciliation of incremental pipelines** to detect drift, state corruption, or log gaps.

**Full evaluation ≠ physical full table scan every time.** A unique index can enforce an invariant at write time; a reliable stateful aggregate can maintain full control along CDC; a source manifest with an exact ID set supports reconciliation. What must hold is **scope and correctness**, not necessarily re-scanning the entire physical table.

### 2.2. Full-Check Cost Must Be Modeled Correctly

Given \(N\) logical records, \(R\) row-local rules, and \(J\) join dependencies, a starter model is:

\[
T_{\text{full}}\ \approx\
T_{\text{read}}(N)
+T_{\text{predicates}}(N,R)
+T_{\text{joins}}(N,J)
+T_{\text{shuffle/sort}}
+T_{\text{write/evidence}}.
\]

This is **not** an exact performance formula for PostgreSQL or Spark. Indexes, partition pruning, data locality, bitmap scans, hash joins, compression, skew, and caching alter real behavior. Never assume "6 rules = 6 full scans": rules sharing a source and grain can share scans, compute features once, and emit multiple verdicts.

**When should full checks NOT run continuously?** Once prior data is finalized and trusted, only a small batch of records has changed, and CDC is complete, scanning the entire history every minute can miss SLAs or contend with production traffic. Use semantics-preserving incremental checks and run full reconciliation on an approved cadence.

### 2.3. A Full Quality Gate Remains Accountable for UNKNOWN

An outcome should distinguish at least:

| Status | Meaning |
| --- | --- |
| **PASS** | Rule evaluated properly, source/reference evidence sufficient, zero verified violations in scope. |
| **FAIL/BLOCK** | Qualified violation detected; hard rules on CDEs may veto release. |
| **UNKNOWN/HOLD_EVIDENCE** | Reference, manifest, or rule execution incomplete; never PASS. |
| **NOT_APPLICABLE** | Unit falls outside rule eligibility under contract. |
| **NOT_EVALUATED** | Rule failed to run on a required population; coverage failure. |
| **PARTIAL_APPROVED** | Excluded/quarantined subset backed by manifest and consumer sign-off; not a full pass. |

Without a source manifest, scanning the entire received table for `customer_id IS NOT NULL` will not catch **an entire missing partition**. Source-grain controls are still mandatory.

---

## 3. When to Sample? Specify the Sample Design Clearly

### 3.1. Goals Suited to Sampling

Sampling works well for:

- Estimating **distributions of NULL/invalid/late events** for monitoring or exploratory profiling.
- Auditing **manual reviews** where ground-truth labeling is expensive.
- Comparing distributions across periods or tenants given a proper sampling frame and weights.
- Performing an **independent audit** on a subset to evaluate false positives/negatives of deployed full rules.
- Spotting drift or anomalies in lower-risk cohorts to **prioritize deep checks**.
- Estimating error prevalence with published confidence intervals and assumptions.

**Never** use a small sample to claim "zero P0 errors exist," "all customer IDs are valid," "all keys are unique," or "there are no source gaps" when policy mandates full control.

### 3.2. Distinguishing Sampling Designs

| Design | Strengths | Risks |
| --- | --- | --- |
| **Simple random sampling without replacement (SRSWOR)** | Equal inclusion probability over a complete frame; clean statistical inference. | Can miss rare issues; requires random access/full frame. |
| **Stratified random sampling** | Guarantees minimum coverage across P0/P1/P2 or tenant/source strata. | Requires population weights; small strata have high variance. |
| **Systematic every k-th** | Simple, deterministic, reproducible. | Can alias with periodic patterns or sort keys; cannot automatically be called SRS. |
| **Hash-based stable sampling** | Reproducible by logical key; independent of physical storage order. | Hash quality/seed issues, key instability, bias if key is unsuitable; does not guarantee independence automatically. |
| **Cluster/partition sampling** | Lowers I/O by reading whole blocks or partitions. | Intra-cluster correlation shrinks effective sample size below \(n\). |
| **Risk-based targeted inspection** | Focuses on P0, outliers, unknown/rare groups. | Rate within targeted subset must never be reported as population prevalence without design weights. |
| **Reservoir streaming sample** | Fixed-size sample when total event count is unknown upfront. | Requires accurate inclusion logic; deletes and late updates are hard to handle. |

**`WHERE n % 10 = 0` in our fixture is a systematic sample, not simple random sampling.** It skips defects at positions 7, 8, 14, 22, 23, 29, 44, 45, 54, and 55. A "reproducible" sample is not automatically "representative."

### 3.3. Probability of Missing Defects Under True SRSWOR

In a population of \(N\) records containing exactly \(K\) defective records, drawing \(n\) records **without replacement** such that every size-\(n\) subset has equal probability gives:

\[
P(\text{select zero defects})
=\frac{\binom{N-K}{n}}{\binom{N}{n}},
\quad\text{when } n\le N-K;
\]

and **0** when \(n>N-K\).

With just **one defect** out of \(N=60\):

\[
P(\text{detect at least 1 defect})
=\frac{n}{60}.
\]

- Drawing 6/60: **10%** chance of catching that rare defect; **90%** chance of missing it.
- Drawing 20/60: **33.33%** chance of detection; **66.67%** chance of missing it.
- To achieve **≥95% detection probability for a single fixed defect** using SRSWOR alone requires **n ≥ 57/60**.

With **2 defects** in \(N=60\) and \(n=20\):

\[
P(\text{miss both})
=\frac{40\times39}{60\times59}
=\frac{1560}{3540}
\approx44.07\%.
\]

Achieving ≥95% chance of catching **at least one** when \(K=2\) requires **n ≥ 47** (\(n=46\) still has a miss probability of ≈5.14%).

**This is a design-based sampling probability**, not "95% confidence that the data is clean" or a metric confidence interval. It **does not apply** to deterministic every-10th sampling or clustered/seasonal failures where SRS assumptions fail.

### 3.4. Rate Estimation: Never Swap the Denominator

Within stratum \(h\), with population \(N_h\), sample \(n_h\), and failures \(x_h\):

\[
\widehat{p}_h=x_h/n_h,\qquad
\widehat{p}_{\text{population}}
=\sum_h \frac{N_h}{\sum_j N_j}\widehat p_h.
\]

If P0 accounts for 10%, P1 for 30%, and P2 for 60%, yet we draw **100 samples from each stratum**, the unweighted average of the three rates is **not** overall prevalence. Always weight by \(N_h/N\) or use a documented probability design with known inclusion weights.

Finding zero errors in \(n\) samples **does not make population error rate zero**. A rough upper bound such as the "rule of three" \(\approx 3/n\) approximates a 95% bound under independent Bernoulli trials when the population is much larger than the sample. **Never** apply it blindly to a systematic 6/60 sample or correlated errors; when sampling without replacement from a finite population, use **exact hypergeometric bounds** or appropriate survey statistics.

### 3.5. Sample Quality Audits Require Provenance

Persist:

- `frame_version`, `source_manifest`, `eligible_population`, `sample_design`.
- `stratum` and `N_h/n_h`, inclusion probabilities, weights.
- `random_seed/hash_version`, selected ID set.
- `rule_id/version`, reference as-of, and evaluator version.
- `outcome` and **independent** false-positive/false-negative labels.
- Coverage of small critical groups, missing labels, unknown fraction.
- Standard error, confidence statements, design effects, and under-sampled groups.
- Snapshot timestamp; if source revisions shift, update policy for sample membership and labels.

**Documented audit sampling** complements full controls and exposes broken rules, yet never replaces mandatory hard gates at publication.

---

## 4. Incremental Checks: Defining "Changed" Precisely

### 4.1. CDC Is More Than Inserts

A trustworthy CDC log must represent:

- **INSERT:** new logical key, potentially arriving late for an older window.
- **UPDATE:** new revision of an existing business event; can flip eligibility and pass/fail status.
- **DELETE/TOMBSTONE:** record removed from active snapshot; must **retract** contributions from metrics, uniqueness groups, and downstream state.
- **RETRACTION/CORRECTION:** historical adjustment; retain trace of prior state.
- **SCHEMA/CONFIG/RULE CHANGE:** data unchanged yet verdicts may change; affected scopes must be invalidated.
- **REFERENCE MASTER CHANGE:** parent added/removed/effective-time updated; child join verdicts may flip even if child rows never changed.
- **LATE EVENT:** old `event_time` with new ingestion/change sequence; scanning only the latest event window misses it.
- **SOURCE MANIFEST REVISION:** expected IDs, counts, or checksums changed even for already-materialized records.

Filtering solely by `event_time > max_seen_event_time` **is not a complete CDC algorithm**. Require a source-owned **monotonic change sequence/offset**, checkpoints committed atomically with outputs, and gap detection.

### 4.2. A Rule's Delta Can Exceed Changed Rows

| Rule category | Minimum invalidation scope to consider |
| --- | --- |
| Field completeness/validity | Changed logical event + aliases/mappings; replay tombstones. |
| Accuracy reconciliation | Changed record **and** matched independent truth/reference version. |
| FK/consistency | Changed child, **or all affected children** when a parent/reference changes. |
| Uniqueness | Entire **duplicate key group/namespace** before and after update/delete. |
| Cross-record aggregation | Affected group/window/tenant/currency/partition; must retract old contribution. |
| Timeliness | Late event plus **historical deadline breach**; a valid backfill does not erase the breach. |
| Dataset source completeness | Source manifest/checksum/expected ID set and consumer partitions; not just received events. |

For instance, **DELETING one SKU record from a duplicate pair** flips the **remaining** record from FAIL to PASS. If you evaluate predicates only on the deleted row, the remaining record stays **stuck as failed in cache**. You must invalidate the **entire duplicate group**.

### 4.3. What an Incremental Engine Needs to Persist

- Authoritative `source_change_seq` or offset range; sequences are monotonic **per source partition**, never arbitrarily merged across partitions.
- `checkpoint_committed_seq` and `last_reconciled_snapshot`.
- `logical_key`/`record_revision` and tombstone state.
- `rule_version`, schema version, and reference snapshot/effective time.
- `materialized features`, aggregates, group memberships, and reverse dependency indexes.
- `evidence_snapshot_id` plus source/consumer manifests.
- `dirty_groups`/partitions pending recomputation.
- `row_outcome_state` per key alongside multi-rule findings.
- `notification/publish idempotency key`, output revision/transaction.
- `replay_dead_letter_queue` with retry policy and SLA.
- Metrics for `CDC_gap, lag, invalidation_fanout, full_incremental_diff_count`.

Advance checkpoints only after **output state and watermark/metadata are safely committed** within the system's guarantees. If any write step is non-atomic, enforce idempotent replay and reconciliation; never promise "exactly-once" solely because CDC carries offsets.

### 4.4. Cost Formula Must Include Dependency Closure

Given \(\Delta\) logical changes, let \(A\) be total records/groups affected after closing all dependency edges:

\[
T_{\text{incremental}}
\approx T_{\text{read-CDC}}(\Delta)
+ T_{\text{invalidate}}(\Delta)
+ T_{\text{recompute}}(A)
+ T_{\text{state-write}}
+ T_{\text{reconcile}}.
\]

It is common to have \(A \gg \Delta\). Updating a reference code shared by 5 million transactions can force invalidation of millions of child verdicts. **Incremental is not automatically faster**; when CDC history is insufficient, rule versions change broadly, or fan-out approaches the full dataset, a **full rebuild** can be safer and cheaper.

### 4.5. Criteria Before Incremental Can Substitute for Full Evaluation

A pipeline can be considered **logically equivalent** to a full check only if at minimum:

1. A verified **initial baseline snapshot** and persisted source manifest exist.
2. CDC preserves inserts, updates, deletes, corrections, and revisions with zero offset loss.
3. Key identity/ordering are clear per partition; tombstones are not expired prematurely.
4. Scope dependencies invalidate completely, including references and cross-row groups.
5. Rule/policy/schema/reference changes trigger dedicated migrations or replays.
6. State writes and checkpoints support crash recovery and idempotency without double application.
7. Late arrivals and historical edits are not dropped by event-time filters.
8. Periodic full-vs-incremental reconciliation runs on the **exact same snapshot** and logic.
9. Monitoring tracks orphaned state, lag, CDC gaps, recompute failures, and source coverage.
10. A fallback to full rebuild/quarantine triggers whenever evidence is incomplete.

If any criterion is unverified, label incremental execution **best effort** with appropriate uncertainty/gates rather than claiming full coverage.

---

## 5. Case Study: 120 Events, 7 Defect Types, and 5 CDC Changes

### 5.1. Fixture Population and Grain

Using PostgreSQL 14+. Two windows — **W1 (2026-12-09)** and **W2 (2026-12-10)** — both in timezone **Asia/Ho_Chi_Minh (UTC+07)**. The initial snapshot contains **60 unique logical events per window**:

| Domain / criticality | Index `n` per window | Records/window | Primary rules |
| --- | --- | ---: | --- |
| PAYMENT / **P0** | 1–10 | **10** | Amount validity; ledger accuracy. |
| ORDER / **P1** | 11–30 | **20** | Customer ID completeness; reference consistency; currency validity. |
| CATALOG / **P2** | 31–60 | **30** | SKU uniqueness per window/namespace. |
| All domains | 1–60 | **60** | Timeliness by event/received time. |

Logical key `event_id = window_id || '-' || lpad(n,3,'0')`, e.g. `W2-007`. Here `n` is merely a **stable fixture index**; real systems should not rely on sequence position as long-term identity.

The fixture assumes the source manifest holds versioned expected IDs/counts and `ledger_amount` is a **verified independent ground truth**. Production requires authoritative sources and bitemporal references. Each defect below is **verified within the fixture**, not a claim about production systems.

### 5.2. Intentional Defects in the Initial Snapshot

| ID / group | Defect and reason |
| --- | --- |
| `W1-014` (ORDER) | `customer_id=NULL` ⇒ COMPLETENESS fail. |
| `W1-044`, `W1-045` (CATALOG) | Same SKU `DUP-W1` ⇒ **two violated records** for uniqueness. |
| `W2-007` (PAYMENT) | `amount=-10`, ledger=100 ⇒ validity fail (and amount-vs-ledger accuracy also fails under the chosen predicate). |
| `W2-008` (PAYMENT) | `amount=90`, ledger=100 ⇒ accuracy fail. |
| `W2-017`, `W2-019`, `W2-020` (ORDER) | Currency `XXX` not in `VND/USD` ⇒ validity fail. |
| `W2-022`, `W2-029` (ORDER) | `customer_id=NULL` ⇒ completeness fail. |
| `W2-023` (ORDER) | `customer_id=C999`, not in approved `C001/C002` ⇒ reference fail. |
| `W2-054`, `W2-055` (CATALOG) | Same SKU `DUP-W2` ⇒ uniqueness fail. |
| `W2-038` (CATALOG) | Received at 09:16, event at 09:00; 10-minute SLA ⇒ timeliness fail. |

**Key intentional subtlety:** `W2-007` has amount=-10 and ledger=100, violating **two rules**: amount validity **and** amount-vs-ledger accuracy. Forgetting this causes total **rule findings** to diverge from **unique affected event IDs**. We compute both independently in hands-on queries rather than inferring metrics from row counts in summary tables.

### 5.3. Five CDC Operations

Change sequences **121–125** arrive after the initial snapshot (120):

| Sequence | Event ID | Op | Effect |
| --- | --- | --- | --- |
| **121** | W1-014 | UPDATE/UPSERT | Updates `customer_id` NULL → C001; fixes required FAIL. |
| **122** | W2-007 | UPDATE/UPSERT | Updates amount -10 → 100; fixes both validity and ledger match. |
| **123** | W2-054 | DELETE | Deletes one event from duplicate SKU pair; remaining W2-055 becomes unique. |
| **124** | W1-061 | LATE INSERT | Inserts ORDER in old W1 window with NULL `customer_id`, received 2026-12-10 09:30; adds completeness + timeliness failures. |
| **125** | W2-008 | UPDATE/UPSERT | Updates amount 90 → 100; fixes ledger mismatch. |

One change can clear **multiple rule findings**, and a delete can flip the verdict of **a record that was never touched directly**. Although only 5 changes arrive, recomputation scope must expand accordingly.

### 5.4. Source Manifests Must Version Alongside CDC

| Snapshot | W1 expected unique | W2 expected unique | Total |
| --- | ---: | ---: | ---: |
| `BASELINE` at checkpoint 120 | 60 | 60 | 120 |
| `AFTER_CDC` at checkpoint 125 | 61 | 59 | 120 |

Total count **stays unchanged**, yet the **identity set shifted**: W1 gained `W1-061` and W2 lost `W2-054`. Observing `COUNT(*)=120` never proves two snapshots contain the same population. Track per-window counts, exact IDs/offsets/checksums, and revision lineage.

### 5.5. Expected Full-Rule Findings

Because `W2-007` fails both amount validity and ledger match, exact expectations are:

| Snapshot | W1 finding occurrences | W2 finding occurrences | Total findings | Distinct affected events |
| --- | ---: | ---: | ---: | ---: |
| BASELINE | **3** | **12** | **15** | **14** |
| AFTER_CDC | **4** | **7** | **11** | **10** |

Breakdown:
- W1 before: 1 required + 2 duplicate = 3; after: 1 new required + 2 duplicate + 1 late = 4; `W1-061` fails two rules, leaving **3 distinct affected events**.
- W2 before: 1 amount validity, 2 ledger mismatches (`W2-007` & `W2-008`), 2 customer required, 1 reference, 3 invalid currencies, 2 duplicate, 1 late ⇒ **12 finding occurrences across 11 unique affected IDs**.
- W2 after: both amount-related IDs fixed and duplicate pair resolved after delete, leaving 2 required + 1 reference + 3 currency + 1 late = **7 findings / 7 IDs**.

This highlights the critical gap between **rule failures (occurrences)** and **affected business records**. Never report raw violation counts as distinct affected orders or customers when rules overlap.

## 6. PostgreSQL: Creating the First Snapshot with 120 Events

The SQL snippets below target **PostgreSQL 14+** and must run sequentially **in a single session** because they create temporary tables and views. Generating data via `generate_series` keeps the fixture compact, deterministic, and testable. To observe live metrics, **run them on a suitable PostgreSQL instance**; expected figures follow the hypothetical data contract rather than production benchmarks.

### 6.1. Generating 2 × 60 Events and Rule Fields

~~~sql
CREATE TEMP TABLE dq_base_events AS
WITH windows AS (
    SELECT 'W1'::text AS window_id,
           DATE '2026-12-09' AS event_date,
           0 AS seq_offset
    UNION ALL
    SELECT 'W2',DATE '2026-12-10',60
),
grid AS (
    SELECT
        w.window_id,w.event_date,w.seq_offset,
        n.i AS n
    FROM windows w
    CROSS JOIN generate_series(1,60) AS n(i)
)
SELECT
    (g.seq_offset + g.n)::bigint AS change_seq,
    'UPSERT'::text AS op,
    1::integer AS revision,
    g.window_id || '-' ||
        LPAD(g.n::text,3,'0') AS event_id,
    g.window_id,
    g.n,
    CASE
        WHEN g.n<=10 THEN 'PAYMENT'
        WHEN g.n<=30 THEN 'ORDER'
        ELSE 'CATALOG'
    END AS domain,
    CASE
        WHEN g.n<=10
         AND g.window_id='W2'
         AND g.n=7 THEN -10.00::numeric
        WHEN g.n<=10
         AND g.window_id='W2'
         AND g.n=8 THEN 90.00::numeric
        WHEN g.n<=10 THEN 100.00::numeric
        ELSE NULL::numeric
    END AS amount,
    CASE
        WHEN g.n<=10 THEN 100.00::numeric
        ELSE NULL::numeric
    END AS ledger_amount,
    CASE
        WHEN g.n BETWEEN 11 AND 30
         AND (
               (g.window_id='W1' AND g.n=14)
            OR (g.window_id='W2' AND g.n IN (22,29))
         ) THEN NULL::text
        WHEN g.n BETWEEN 11 AND 30
         AND g.window_id='W2'
         AND g.n=23 THEN 'C999'
        WHEN g.n BETWEEN 11 AND 30 THEN 'C001'
        ELSE NULL::text
    END AS customer_id,
    CASE
        WHEN g.n BETWEEN 11 AND 30
         AND g.window_id='W2'
         AND g.n IN (17,19,20) THEN 'XXX'
        WHEN g.n BETWEEN 11 AND 30 THEN 'VND'
        ELSE NULL::text
    END AS currency,
    CASE
        WHEN g.n>=31
         AND g.window_id='W1'
         AND g.n IN (44,45) THEN 'DUP-W1'
        WHEN g.n>=31
         AND g.window_id='W2'
         AND g.n IN (54,55) THEN 'DUP-W2'
        WHEN g.n>=31 THEN
            'SKU-' || g.window_id || '-' ||
            LPAD(g.n::text,3,'0')
        ELSE NULL::text
    END AS sku,
    (g.event_date::text || ' 09:00:00+07')
        ::timestamptz AS event_time,
    CASE
        WHEN g.window_id='W2' AND g.n=38 THEN
            (g.event_date::text || ' 09:16:00+07')
                ::timestamptz
        ELSE
            (g.event_date::text || ' 09:08:00+07')
                ::timestamptz
    END AS received_at
FROM grid g;
~~~

**Source model:** `change_seq` 1–60 for W1 and 61–120 for W2 is a **hypothetical shared CDC sequence**. Real systems have per-Kafka-partition or per-CDC-shard offsets; checkpoint vectors per partition rather than collapsing independent offsets into one arbitrary integer.

**Domain tiers:** `PAYMENT=P0`, `ORDER=P1`, `CATALOG=P2`. `ledger_amount=100` is a **hypothetical payment truth** in the fixture; production needs an independent authority and reconciliation by currency, unit, and effective business date.

### 6.2. Inspecting Grain and Initial Dataset

~~~sql
SELECT
    window_id,domain,
    COUNT(*) AS logical_events,
    COUNT(DISTINCT event_id) AS unique_ids,
    MIN(change_seq) AS first_seq,
    MAX(change_seq) AS last_seq
FROM dq_base_events
GROUP BY window_id,domain
ORDER BY window_id,domain;

SELECT
    COUNT(*) AS initial_events,
    COUNT(DISTINCT event_id) AS unique_event_ids,
    MIN(change_seq) AS min_seq,
    MAX(change_seq) AS max_seq
FROM dq_base_events;
~~~

Expected: each window has **10 PAYMENT + 20 ORDER + 30 CATALOG = 60**, total **120**, unique IDs, `min_seq=1`, `max_seq=120`.

### 6.3. Source Manifest Table with Two Revisions

~~~sql
CREATE TEMP TABLE dq_source_manifests (
    snapshot text NOT NULL
        CHECK (snapshot IN ('BASELINE','AFTER_CDC')),
    window_id text NOT NULL
        CHECK (window_id IN ('W1','W2')),
    expected_unique integer NOT NULL
        CHECK (expected_unique>=0),
    source_snapshot_id text NOT NULL,
    finalized_at timestamptz NOT NULL,
    assessment_as_of timestamptz NOT NULL,
    PRIMARY KEY (snapshot,window_id)
);

INSERT INTO dq_source_manifests VALUES
    ('BASELINE','W1',60,'source-W1-v1',
     TIMESTAMPTZ '2026-12-09 09:12:00+07',
     TIMESTAMPTZ '2026-12-10 09:20:00+07'),
    ('BASELINE','W2',60,'source-W2-v1',
     TIMESTAMPTZ '2026-12-10 09:12:00+07',
     TIMESTAMPTZ '2026-12-10 09:20:00+07'),
    ('AFTER_CDC','W1',61,'source-W1-corrected-v2',
     TIMESTAMPTZ '2026-12-10 09:31:00+07',
     TIMESTAMPTZ '2026-12-10 09:35:00+07'),
    ('AFTER_CDC','W2',59,'source-W2-corrected-v2',
     TIMESTAMPTZ '2026-12-10 09:31:00+07',
     TIMESTAMPTZ '2026-12-10 09:35:00+07');
~~~

This manifest is a **declared independent fixture**, never derived by running `COUNT(*)` over the target table under test. If a source manifest is unfinalized or lacks checksums/ID sets, never declare full completeness even when counts match.

---

## 7. PostgreSQL: Creating a Change Log Supporting INSERT/UPDATE/DELETE

### 7.1. Defining CDC Records with Revisions and Offsets

~~~sql
CREATE TEMP TABLE dq_cdc (
    change_seq bigint PRIMARY KEY,
    op text NOT NULL CHECK (op IN ('UPSERT','DELETE')),
    revision integer NOT NULL CHECK (revision>=1),
    event_id text NOT NULL,
    window_id text NOT NULL,
    n integer NOT NULL,
    domain text NOT NULL,
    amount numeric,
    ledger_amount numeric,
    customer_id text,
    currency text,
    sku text,
    event_time timestamptz NOT NULL,
    received_at timestamptz NOT NULL
);
~~~

Each `UPSERT` here contains the **full after-image** of the logical event rather than a partial patch. `DELETE` holds a tombstone and business identity; materialization must exclude tombstoned events. If source CDC emits **patch-level** or changed-column deltas only, reconstruct full state before evaluation.

### 7.2. Inserting Five CDC Events

~~~sql
-- 121: fix W1-014: customer_id NULL -> C001.
INSERT INTO dq_cdc
SELECT
    121,'UPSERT',2,
    b.event_id,b.window_id,b.n,b.domain,
    b.amount,b.ledger_amount,
    'C001',b.currency,b.sku,b.event_time,b.received_at
FROM dq_base_events b
WHERE b.event_id='W1-014';

-- 122: fix amount on W2-007: -10 -> 100.
INSERT INTO dq_cdc
SELECT
    122,'UPSERT',2,
    b.event_id,b.window_id,b.n,b.domain,
    100.00::numeric,b.ledger_amount,
    b.customer_id,b.currency,b.sku,
    b.event_time,b.received_at
FROM dq_base_events b
WHERE b.event_id='W2-007';

-- 123: delete W2-054, making W2-055 no longer duplicate.
INSERT INTO dq_cdc
SELECT
    123,'DELETE',2,
    b.event_id,b.window_id,b.n,b.domain,
    b.amount,b.ledger_amount,
    b.customer_id,b.currency,b.sku,
    b.event_time,b.received_at
FROM dq_base_events b
WHERE b.event_id='W2-054';

-- 124: insert event W1-061 arriving one day late;
-- missing customer_id and breaches the 10-minute SLA.
INSERT INTO dq_cdc VALUES
    (124,'UPSERT',1,'W1-061','W1',61,'ORDER',
     NULL,NULL,NULL,'VND',NULL,
     TIMESTAMPTZ '2026-12-09 09:00:00+07',
     TIMESTAMPTZ '2026-12-10 09:30:00+07');

-- 125: fix amount on W2-008: 90 -> 100.
INSERT INTO dq_cdc
SELECT
    125,'UPSERT',2,
    b.event_id,b.window_id,b.n,b.domain,
    100.00::numeric,b.ledger_amount,
    b.customer_id,b.currency,b.sku,
    b.event_time,b.received_at
FROM dq_base_events b
WHERE b.event_id='W2-008';
~~~

**Never overwrite initial W1/W2 state**: an append-only change log preserves the ability to reconstruct snapshots at checkpoints 120 and 125. If sequence 123 is redelivered, an idempotent consumer recognizes the same source event revision without creating duplicate records or subtracting duplicates twice.

### 7.3. Verifying Source Offset Continuity in the Fixture

~~~sql
CREATE TEMP VIEW dq_change_log AS
SELECT
    change_seq,op,revision,event_id,
    window_id,n,domain,amount,ledger_amount,
    customer_id,currency,sku,event_time,received_at
FROM dq_base_events
UNION ALL
SELECT
    change_seq,op,revision,event_id,
    window_id,n,domain,amount,ledger_amount,
    customer_id,currency,sku,event_time,received_at
FROM dq_cdc;

SELECT
    COUNT(*) AS change_messages,
    COUNT(DISTINCT change_seq) AS distinct_sequences,
    MIN(change_seq) AS first_sequence,
    MAX(change_seq) AS last_sequence
FROM dq_change_log;
~~~

Result: **125 change messages, 125 distinct sequences, min=1, max=125**. In a single-stream fixture this is a basic consistency check. Production must inspect **partitions/epochs/offsets**, source retention, gaps, and tombstone lifetimes; `MAX-MIN+1=COUNT` alone cannot prove every real business event was emitted by the source.

### 7.4. Reconstructing Two Snapshots Without Double-Counting Revisions

~~~sql
CREATE TEMP VIEW dq_snapshots AS
WITH candidates AS (
    SELECT
        'BASELINE'::text AS snapshot,c.*
    FROM dq_change_log c
    WHERE c.change_seq<=120

    UNION ALL

    SELECT
        'AFTER_CDC'::text AS snapshot,c.*
    FROM dq_change_log c
    WHERE c.change_seq<=125
),
latest_per_key AS (
    SELECT DISTINCT ON (snapshot,event_id)
        snapshot,change_seq,op,revision,event_id,
        window_id,n,domain,amount,ledger_amount,
        customer_id,currency,sku,event_time,received_at
    FROM candidates
    ORDER BY snapshot,event_id,change_seq DESC
)
SELECT *
FROM latest_per_key
WHERE op='UPSERT';
~~~

**Key rule:** `DISTINCT ON (snapshot,event_id) ORDER BY change_seq DESC` selects the latest revision; only afterward does `WHERE op='UPSERT'` filter out tombstones. Filtering DELETEs **before** picking latest would resurrect `W2-054` from revision 1 — a very common CDC optimization bug.

In production, source partitions, transaction ordering, event revisions, and delete semantics are often more complex. Never share one key namespace across tenants.

### 7.5. Reconciling Record Counts Against the Manifest per Snapshot

~~~sql
SELECT
    m.snapshot,m.window_id,
    m.expected_unique,
    COUNT(s.event_id) AS observed_unique,
    m.source_snapshot_id,
    CASE
        WHEN m.finalized_at>m.assessment_as_of
            THEN 'HOLD_MANIFEST_NOT_FINAL'
        WHEN COUNT(s.event_id)<>m.expected_unique
            THEN 'BLOCK_SOURCE_COUNT_MISMATCH'
        ELSE 'SOURCE_COUNT_RECONCILED'
    END AS source_count_state
FROM dq_source_manifests m
LEFT JOIN dq_snapshots s
  ON s.snapshot=m.snapshot
 AND s.window_id=m.window_id
GROUP BY
    m.snapshot,m.window_id,m.expected_unique,
    m.source_snapshot_id,m.finalized_at,
    m.assessment_as_of
ORDER BY m.snapshot,m.window_id;
~~~

Expected all four rows: `SOURCE_COUNT_RECONCILED`:

- BASELINE W1=60, W2=60.
- AFTER_CDC W1=61, W2=59.

**Never infer "source complete" from counts alone if identity sets/checksums lack authoritative confirmation.** Matching counts can hide one missing record offset by one unexpected extra record.

---

## 8. PostgreSQL: Full Evaluation Across All Seven Rule Families

### 8.1. Computing Shared Features Once

~~~sql
CREATE TEMP VIEW dq_event_features AS
SELECT
    e.*,
    COUNT(*) OVER (
        PARTITION BY
            e.snapshot,e.window_id,e.domain,e.sku
    ) AS sku_group_size
FROM dq_snapshots e;
~~~

`sku_group_size` applies only to the CATALOG domain. Once DELETE `W2-054` is applied, `sku_group_size` for `W2-055` must drop from 2 to 1. Physical full table re-scans are unnecessary if the engine maintains state accurately, yet **full logical evaluation** still accounts for every group.

### 8.2. Rules with Explicit Applicability

~~~sql
CREATE TEMP VIEW dq_full_findings AS
SELECT
    e.snapshot,e.window_id,e.domain,
    e.event_id,e.n,f.rule_id
FROM dq_event_features e
CROSS JOIN LATERAL (
    VALUES
      (
        'AMOUNT_VALIDITY'::text,
        e.domain='PAYMENT'
        AND (e.amount IS NULL OR e.amount<=0)
      ),
      (
        'LEDGER_ACCURACY',
        e.domain='PAYMENT'
        AND e.amount IS DISTINCT FROM e.ledger_amount
      ),
      (
        'CUSTOMER_REQUIRED',
        e.domain='ORDER'
        AND (
            e.customer_id IS NULL
            OR BTRIM(e.customer_id)=''
        )
      ),
      (
        'CUSTOMER_REFERENCE',
        e.domain='ORDER'
        AND e.customer_id IS NOT NULL
        AND BTRIM(e.customer_id)<>''
        AND e.customer_id NOT IN ('C001','C002')
      ),
      (
        'ORDER_CURRENCY',
        e.domain='ORDER'
        AND (
            e.currency IS NULL
            OR e.currency NOT IN ('VND','USD')
        )
      ),
      (
        'SKU_UNIQUENESS',
        e.domain='CATALOG'
        AND e.sku_group_size>1
      ),
      (
        'TIMELINESS',
        e.received_at > e.event_time
            + INTERVAL '10 minutes'
      )
) AS f(rule_id,violated)
WHERE f.violated IS TRUE;
~~~

Seven rule families cover the dimensions:

| Rule ID | Dimension | Eligible population | Illustrative hard/soft |
| --- | --- | --- | --- |
| `AMOUNT_VALIDITY` | Validity | PAYMENT records | P0 **hard BLOCK**. |
| `LEDGER_ACCURACY` | Accuracy | PAYMENT with authoritative ledger | P0 **hard BLOCK**. |
| `CUSTOMER_REQUIRED` | Completeness | ORDER records requiring customer ID | P1 review/quarantine. |
| `CUSTOMER_REFERENCE` | Consistency | ORDER records with nonblank customer ID, finalized authority | P1 review/quarantine. |
| `ORDER_CURRENCY` | Validity | ORDER records | P1 review/quarantine. |
| `SKU_UNIQUENESS` | Uniqueness | CATALOG namespace/window | P2 watch/quarantine. |
| `TIMELINESS` | Timeliness | All events with known event/received times | SLA history retained. |

**Fixture-only reference:** `C001`, `C002` are assumed authoritative allowed reference IDs; `C999` is an orphan. Production must never hardcode `NOT IN` instead of querying an effective-dated reference master, especially before a snapshot finalizes: outcomes must support **`UNKNOWN_REFERENCE/HOLD_EVIDENCE`**.

**Accuracy:** an amount is only wrong if `ledger_amount` is truly authoritative for the same currency and effective timestamp. `IS DISTINCT FROM` catches NULL differences without turning missing truth into a confirmed error. The fixture assumes complete ledger evidence for PAYMENT.

### 8.3. Aggregating Rule Findings and Affected IDs

~~~sql
SELECT
    snapshot,window_id,rule_id,
    COUNT(*) AS rule_finding_occurrences
FROM dq_full_findings
GROUP BY snapshot,window_id,rule_id
ORDER BY snapshot,window_id,rule_id;

SELECT
    snapshot,window_id,
    COUNT(*) AS total_rule_findings,
    COUNT(DISTINCT event_id) AS unique_affected_events
FROM dq_full_findings
GROUP BY snapshot,window_id
ORDER BY snapshot,window_id;
~~~

Expected:

| Snapshot/window | AMT valid | Ledger mismatch | Required | FK/ref | Currency | SKU duplicate | Late | Findings | Unique affected |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| BASELINE/W1 | 0 | 0 | 1 | 0 | 0 | 2 | 0 | **3** | **3** |
| BASELINE/W2 | 1 | **2** | 2 | 1 | 3 | 2 | 1 | **12** | **11** |
| AFTER_CDC/W1 | 0 | 0 | 1 | 0 | 0 | 2 | 1 | **4** | **3** |
| AFTER_CDC/W2 | 0 | 0 | 2 | 1 | 3 | 0 | 1 | **7** | **7** |

Key takeaways:

- `W2-007` triggers **two rules** in BASELINE: `COUNT(*)=12` vs `COUNT(DISTINCT event_id)=11`.
- `W1-061` fails required and timeliness in AFTER_CDC: `COUNT(*)=4` vs distinct affected=3.
- `W2-055` had **zero payload changes** yet turned PASS on uniqueness after `W2-054` was deleted.
- Never divide 15 or 11 by 120 and call it a unique-record error rate; that is a **rule-finding occurrence rate** with overlaps. For affected-event rate, use **14/120 = 11.67%** baseline and **10/120 = 8.33%** after CDC over the declared snapshot scope.

### 8.4. Critical Alerts and Source Manifests Are Independent Layers

~~~sql
SELECT
    snapshot,window_id,
    COUNT(DISTINCT event_id) FILTER (
        WHERE rule_id IN (
            'AMOUNT_VALIDITY','LEDGER_ACCURACY'
        )
    ) AS verified_p0_affected,
    CASE WHEN COUNT(*) FILTER (
        WHERE rule_id IN (
            'AMOUNT_VALIDITY','LEDGER_ACCURACY'
        )
    )>0
    THEN 'BLOCK_P0_PAYMENT'
    ELSE 'NO_P0_PAYMENT_FINDING'
    END AS p0_gate_signal
FROM dq_full_findings
GROUP BY snapshot,window_id
ORDER BY snapshot,window_id;
~~~

Expected: `BASELINE/W2` shows **2 distinct P0 affected events** (`W2-007`/`W2-008`) and **3 P0 rule findings**; `AFTER_CDC/W2` has zero P0 findings. Still, **never issue `PASS_FULL` solely from this P0 query** if other domains/rules did not run or manifests are incomplete.

## 9. PostgreSQL: Sampling Prior to Rule Evaluation

### 9.1. A Reproducible Sample Is Not Automatically Statistically Valid

We pick `n % 10 = 0`, giving **6/60 records per window**, totaling **12/120 = 10%** per snapshot. This is a **systematic sample**, not simple random sampling (SRS). If data exhibits periodic ordering aligned with multiples of 10, the sample can skip entire defect clusters.

~~~sql
CREATE TEMP VIEW dq_sample_rows AS
SELECT *
FROM dq_snapshots
WHERE MOD(n,10)=0;

SELECT
    snapshot,window_id,domain,
    COUNT(*) AS sample_count
FROM dq_sample_rows
GROUP BY snapshot,window_id,domain
ORDER BY snapshot,window_id,domain;
~~~

In each snapshot, every window picks **1 PAYMENT, 2 ORDER, 3 CATALOG**. None of the CDC changes 121–125 have `n` divisible by 10, so the sampled subset **remains unchanged** across CDC.

### 9.2. Computing Features Inside the Sample Without Sneaking a Full Scan

~~~sql
CREATE TEMP VIEW dq_sample_features AS
SELECT
    s.*,
    COUNT(*) OVER (
        PARTITION BY
            s.snapshot,s.window_id,s.domain,s.sku
    ) AS sample_sku_group_size
FROM dq_sample_rows s;

CREATE TEMP VIEW dq_sample_findings AS
SELECT
    e.snapshot,e.window_id,e.domain,
    e.event_id,e.n,f.rule_id
FROM dq_sample_features e
CROSS JOIN LATERAL (
    VALUES
      (
        'AMOUNT_VALIDITY'::text,
        e.domain='PAYMENT'
        AND (e.amount IS NULL OR e.amount<=0)
      ),
      (
        'LEDGER_ACCURACY',
        e.domain='PAYMENT'
        AND e.amount IS DISTINCT FROM e.ledger_amount
      ),
      (
        'CUSTOMER_REQUIRED',
        e.domain='ORDER'
        AND (
            e.customer_id IS NULL
            OR BTRIM(e.customer_id)=''
        )
      ),
      (
        'CUSTOMER_REFERENCE',
        e.domain='ORDER'
        AND e.customer_id IS NOT NULL
        AND BTRIM(e.customer_id)<>''
        AND e.customer_id NOT IN ('C001','C002')
      ),
      (
        'ORDER_CURRENCY',
        e.domain='ORDER'
        AND (
            e.currency IS NULL
            OR e.currency NOT IN ('VND','USD')
        )
      ),
      (
        'SKU_UNIQUENESS',
        e.domain='CATALOG'
        AND e.sample_sku_group_size>1
      ),
      (
        'TIMELINESS',
        e.received_at >
            e.event_time + INTERVAL '10 minutes'
      )
) AS f(rule_id,violated)
WHERE f.violated IS TRUE;
~~~

Crucial insight: uniqueness is measured **within sampled SKUs only**, not across the whole namespace. If one member of a duplicate pair enters the sample while its twin does not, sample-only checks **cannot prove global uniqueness**. Conversely, computing window functions over the full dataset **before sampling** no longer delivers sample-only cost.

### 9.3. Comparing Results Across Both Snapshots

~~~sql
WITH full_affected AS (
    SELECT
        snapshot,COUNT(DISTINCT event_id) AS affected
    FROM dq_full_findings
    GROUP BY snapshot
),
sample_affected AS (
    SELECT
        snapshot,
        COUNT(DISTINCT event_id) AS affected,
        COUNT(*) AS findings
    FROM dq_sample_findings
    GROUP BY snapshot
),
full_frame AS (
    SELECT snapshot,COUNT(*) AS n
    FROM dq_snapshots
    GROUP BY snapshot
),
sample_frame AS (
    SELECT snapshot,COUNT(*) AS n
    FROM dq_sample_rows
    GROUP BY snapshot
)
SELECT
    f.snapshot,
    f.n AS population,
    full_affected.affected AS full_affected,
    s.n AS sampled,
    sample_affected.affected AS sample_affected,
    sample_affected.findings AS sample_findings,
    ROUND(
        100.0*full_affected.affected/NULLIF(f.n,0),2
    ) AS full_affected_pct,
    ROUND(
        100.0*sample_affected.affected/NULLIF(s.n,0),2
    ) AS sampled_affected_pct
FROM full_frame f
JOIN sample_frame s USING (snapshot)
JOIN full_affected ON full_affected.snapshot=f.snapshot
JOIN sample_affected ON sample_affected.snapshot=f.snapshot
ORDER BY f.snapshot;
~~~

| Snapshot | Full population | Distinct affected (full) | Sampled | Distinct affected (sample) |
| --- | ---: | ---: | ---: | ---: |
| BASELINE | **120** | **14** | **12** | **1** |
| AFTER_CDC | **120** | **10** | **12** | **1** |

In both snapshots, the sample catches only **`W2-020/ORDER_CURRENCY`**, yielding **1 finding**. It misses P0 amount/ledger failures, missing customer IDs, duplicate pairs, the orphan reference, and late events. The sampled affected rate stays **1/12 ≈ 8.33%** in both periods, whereas full shifts from **14/120 ≈ 11.67% → 10/120 ≈ 8.33%**. That coincidence at 8.33% after CDC **does not prove the sample is representative**.

**Never apply SRS confidence intervals to this sample.** For prevalence estimation, switch to true randomization, verify the frame, store seeds/inclusion probabilities, apply stratum weights, and fix the sampling unit. For P0, enforce full hard controls; use sampling strictly as a supplemental audit layer.

## 10. PostgreSQL: Dependency-Aware Incremental Re-Evaluation

### 10.1. Identifying Dirty Scopes from CDC

~~~sql
CREATE TEMP VIEW dq_dirty_scopes AS
SELECT DISTINCT
    window_id,domain
FROM dq_cdc
WHERE change_seq BETWEEN 121 AND 125;

SELECT *
FROM dq_dirty_scopes
ORDER BY window_id,domain;
~~~

Three dirty scopes:

- **W1/ORDER**: updated `W1-014` and late-inserted `W1-061`.
- **W2/PAYMENT**: updated `W2-007` and `W2-008`.
- **W2/CATALOG**: deleted `W2-054`, changing `W2-055`'s uniqueness status.

Clean scopes in the fixture are `W1/PAYMENT`, `W1/CATALOG`, and `W2/ORDER`. Inherit their prior findings only when **rules, eligibility, reference authority, schema mappings, and source manifests** stay compatible; reference or policy edits can invalidate clean scopes even with zero new CDC events.

### 10.2. A Delta of 5 Operations Triggers Re-Checking 60 Records

~~~sql
SELECT
    s.window_id,s.domain,
    COUNT(*) AS after_state_rows_to_recheck
FROM dq_snapshots s
JOIN dq_dirty_scopes d
  ON d.window_id=s.window_id
 AND d.domain=s.domain
WHERE s.snapshot='AFTER_CDC'
GROUP BY s.window_id,s.domain
ORDER BY s.window_id,s.domain;
~~~

| Affected scope | After-state records to recheck |
| --- | ---: |
| W1/ORDER | **21** |
| W2/PAYMENT | **10** |
| W2/CATALOG | **29** |
| **Total** | **60** |

Only **5 CDC messages** arrived, yet **60 records** must be re-evaluated under conservative whole-domain/window recomputation. This measures **logical work**, not runtime. Keyed state/indexes per duplicate group can narrow scope further, at the cost of maintaining reliable dependency state.

### 10.3. Inheriting Clean Scopes and Replacing All Findings in Dirty Scopes

~~~sql
CREATE TEMP VIEW dq_incremental_findings AS
SELECT
    f.window_id,f.domain,f.event_id,f.rule_id
FROM dq_full_findings f
WHERE f.snapshot='BASELINE'
  AND NOT EXISTS (
      SELECT 1
      FROM dq_dirty_scopes d
      WHERE d.window_id=f.window_id
        AND d.domain=f.domain
  )

UNION ALL

SELECT
    f.window_id,f.domain,f.event_id,f.rule_id
FROM dq_full_findings f
JOIN dq_dirty_scopes d
  ON d.window_id=f.window_id
 AND d.domain=f.domain
WHERE f.snapshot='AFTER_CDC';
~~~

**Important:** This is a **logical merge simulation** using two precomputed full-result views as an oracle, not an optimized runtime implementation. Production needs a materialized baseline, reverse dependency indexes, transactional state updates, and recomputation of dirty groups directly from source data. Appending new findings via `UNION ALL` **without retracting old findings for the dirty scope** keeps stale defects or broken uniqueness verdicts alive.

### 10.4. Reconciling Incremental Against Full `AFTER_CDC`

~~~sql
WITH full_set AS (
    SELECT
        window_id,domain,event_id,rule_id
    FROM dq_full_findings
    WHERE snapshot='AFTER_CDC'
),
incremental_set AS (
    SELECT
        window_id,domain,event_id,rule_id
    FROM dq_incremental_findings
),
missing AS (
    SELECT * FROM full_set
    EXCEPT
    SELECT * FROM incremental_set
),
stale AS (
    SELECT * FROM incremental_set
    EXCEPT
    SELECT * FROM full_set
)
SELECT 'MISSING_IN_INCREMENTAL' AS issue,*
FROM missing

UNION ALL

SELECT 'STALE_IN_INCREMENTAL',*
FROM stale;
~~~

Expected: **0 mismatched rows**. Compare the **exact set of `(scope, event_id, rule_id)`**, not total finding counts alone. Two runs can both count 11 while attributing failures to completely different event IDs.

Because `EXCEPT` applies set semantics, production must also detect **duplicate findings** per unique key and revision. Source manifests, full rule execution, reference snapshots, and checksums also require reconciliation; matching findings alone does not prove end-to-end pipeline health.

### 10.5. Catching Two Subtle Regressions

~~~sql
-- Unchanged payload flips from duplicate FAIL to PASS due to DELETE.
SELECT snapshot,event_id,rule_id
FROM dq_full_findings
WHERE event_id='W2-055'
ORDER BY snapshot,rule_id;

-- One event fixed while the old window receives a late insert.
SELECT snapshot,event_id,rule_id
FROM dq_full_findings
WHERE event_id IN ('W1-014','W1-061')
ORDER BY snapshot,event_id,rule_id;

-- P0 corrections: neither W2-007 nor W2-008 has remaining defects.
SELECT snapshot,event_id,rule_id
FROM dq_full_findings
WHERE event_id IN ('W2-007','W2-008')
ORDER BY snapshot,event_id,rule_id;
~~~

Expect `W2-055` to carry `SKU_UNIQUENESS` only in BASELINE; `W1-014` to carry `CUSTOMER_REQUIRED` only in BASELINE; and `W1-061` to carry **`CUSTOMER_REQUIRED` and `TIMELINESS`** only in AFTER_CDC. `W2-007` had **2 findings** in baseline and `W2-008` had **1**, both gone after correction. This cleanly demonstrates how deleting one row changes another's quality verdict and how late arrivals alter historical windows.

### 10.6. Cases Requiring Wider Invalidation/Rebuild Than CDC Alone

| Trigger | Action |
| --- | --- |
| Rule logic, eligibility, or threshold version changes. | Run shadow/fixed-policy replay on affected scopes and record version. |
| Reference master adds/removes/edits effective times. | Locate affected children; rebuild if reverse lineage is incomplete. |
| Schema mapping or tenant namespace changes. | Reconcile source identity, joins, unique groups, and changed keys. |
| CDC sequence gap or expired tombstone retention. | `HOLD_EVIDENCE` and full rebuild from a trusted snapshot. |
| Source manifest revises expected IDs or counts. | Re-evaluate source completeness and impacted partitions. |
| Aggregation or window definition changes. | Recompute windows containing affected events or retractions. |
| Checkpoint advanced while output write failed. | Idempotent replay and repair before advancing checkpoints. |
| Dirty scope approaches full dataset size. | Compare cost; a full scan may be faster and easier to audit. |
| Periodic full-vs-incremental diff != 0. | Quarantine affected outputs, open an incident, and rebuild. |

**Preserve SLA history:** `W1-061` arrived a day late; even if its customer ID is corrected later, the record **arrived late**. Never let backfills overwrite arrival timestamps to erase historical SLA breaches.

## 11. Decision Matrix Across Six Quality Dimensions

| Rule / control | Preferred strategy | Useful complement | Guardrail |
| --- | --- | --- | --- |
| P0 amount domain | Full logical coverage or write-time hard constraint. | Incremental corrections. | Single confirmed fail can BLOCK. |
| Accuracy vs ledger | Full matching over publish scope; stateful incremental when controlled. | Independent source-truth sample audit. | Never treat model scores as truth. |
| Required customer ID | Full on incoming and changed records. | Stratified QA parser sample. | Manifest catches records that never arrived. |
| Reference/FK | Incremental child + parent dependency maintenance. | Periodic full reconciliation. | Pin effective time and reference version. |
| Currency validity | Full domain constraints on publish set. | Sampled distribution trends. | Bad rows below alert thresholds still go to quarantine. |
| SKU uniqueness | Full namespace constraint or incremental group state. | Exploratory sampling. | DELETE can flip verdict of unchanged siblings. |
| Timeliness | Full per-event/window SLA accounting. | Incremental arrival alerts. | Late corrections never erase breaches. |
| Large distribution profiling | Random/stratified sample with error statements. | Full scan if risk/criticality rises. | Publish weights, unknowns, bias, provenance. |
| Source count/key reconciliation | Full manifest/offset/ID-set validation. | Incremental expected-state tracking. | Never use received counts as expected. |

**Do not force a single strategy onto all of DATA_QUALITY.** Most platforms require a **hybrid policy**: full hard controls where bad records must block; incremental evaluation to keep states current quickly; random/stratified sampling for audits and error-tolerant estimates.

### 11.1. Hybrid Architecture

~~~mermaid
flowchart TD
    A["Source + CDC + independent manifest"] --> B["Identity / versions / event time / lineage"]
    B --> C{"Checkpoint and source evidence complete?"}
    C -->|No| D["HOLD_EVIDENCE or rebuild"]
    C -->|Yes| E["Classify CDE criticality and rule dependencies"]
    E --> F["Full hard controls for required publish scope"]
    E --> G["Incremental dirty-scope/group evaluation"]
    E --> H["Stratified audit sample with weights"]
    F --> I["Versioned findings and source reconciliation"]
    G --> I
    H --> J["Audit estimates and false-negative review"]
    I --> K{"All gates and full/incremental parity valid?"}
    K -->|No| D
    K -->|Yes| L["Controlled publish / quarantine"]
    J --> M["Review thresholds and sample design"]
    M --> E
    L --> N["Periodic full reconciliation and monitoring"]
    N --> E
~~~

The sampled path feeds **review**, never directly granting `PASS_FULL` to unverified P0 data.

## 12. Measuring Performance and Correctness Together

### 12.1. Logical Work in the Fixture, Not a Benchmark

| Strategy | Defined logical work | Results and limitations |
| --- | --- | --- |
| Full BASELINE | 120 active events | **15 findings**, 14 unique affected IDs. |
| Sample 10% BASELINE | 12 events | **1 finding**, misses all P0 and cross-row uniqueness defects. |
| Incremental AFTER_CDC | 5 changes, 3 dirty scopes, **60 after-state rows recomputed** + state/reconciliation | **11 findings**, 10 affected IDs, matches full AFTER_CDC in fixture. |
| Full AFTER_CDC | 120 active events | Oracle for verifying exact IDs/rules and manifest. |

Never infer "sampling is 10× faster" or "incremental is 2× faster" from row counts. Query planners, indexes, caching, state overhead, source reads, offset validation, group skew, CPU, and disk can make actual runtime vastly different. Our incremental query here reads two precomputed full-result views to verify correctness, so it is **not an I/O-saving implementation**.

### 12.2. Metrics Worth Benchmarking

- **Correctness:** exact finding-set parity, unique affected IDs, unknown/not-applicable counts, source manifest coverage, CDC gap count, hard-gate escapes.
- **Sample quality:** frame coverage, inclusion probabilities, \(n\)/stratum, design weights, effective sample size, false negatives under independent audits.
- **Latency:** p50/p95/p99 evaluation time, time-to-detect, watermark/checkpoint lag, deadline breaches.
- **Resources:** CPU-ms, bytes scanned/read/written, memory peak, sort spills, shuffle/network bytes, state size, reference lookup cost.
- **Reliability:** replay/rebuild duration, idempotent duplicate delivery, delete handling, recovery point, full-incremental diff failures.
- **Economics:** cost per million eligible events, cost per rule/window, full reconciliation frequency, incident mitigation cost.

### 12.3. Run PostgreSQL Benchmarks Only in Controlled Environments

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    window_id,rule_id,
    COUNT(*) AS violated_events
FROM dq_full_findings
WHERE snapshot='AFTER_CDC'
GROUP BY window_id,rule_id;

EXPLAIN (ANALYZE, BUFFERS)
SELECT
    window_id,domain,rule_id,
    COUNT(*) AS violated_events
FROM dq_incremental_findings
GROUP BY window_id,domain,rule_id;
~~~

`EXPLAIN ANALYZE` executes the SQL; never run it carelessly on write statements in production. With 120 rows, most elapsed time is setup/cache overhead; benchmark at realistic scale, skew, partitions, rule costs, and source/consumer concurrency. Test both cold and warm caches, run multiple iterations, report median and p95, record configurations, and **verify parity** across every variant.

### 12.4. An Auditable Policy Decision Record

~~~text
DATA_QUALITY / STRATEGY_DECISION
dataset=sample_events_fixture
business_scope=PAYMENT_P0,ORDER_P1,CATALOG_P2
rule_policy=rule-v1
source_manifest=versioned_by_snapshot
full_baseline_active_events=120
full_after_cdc_active_events=120
systematic_sample_n=12
sample_design=EVERY_TENTH_FOR_DEMONSTRATION
sample_SRS_confidence=NOT_APPLICABLE
cdc_before_seq=120
cdc_after_seq=125
cdc_operations=5
dirty_scopes=3
dirty_after_state_events=60
hard_P0_check=FULL_LOGICAL_COVERAGE
continuous_check=INCREMENTAL_WITH_DEPENDENCY_INVALIDATION
audit_check=STRATIFIED_RANDOM_WITH_DESIGN_WEIGHTS
gate_if_evidence_missing=HOLD_EVIDENCE
full_incremental_parity=REQUIRED
benchmark_measured=NO
~~~

This is a **sample decision record**, not a measured SLA or throughput guarantee. Re-approve strategies whenever business rules, volumes, latency targets, or miss-risk tolerance change.

## 13. Java 17: Independently Verifying Snapshots, Samples, and Incremental Logic

The program below is an **independent Java 17 model** that does not connect to PostgreSQL. It constructs the same 120-record fixture, applies all five CDC changes, evaluates six quality dimensions via seven rule families, and verifies that **the incremental dirty-scope merge matches the full after-state**.

Java **does not benchmark production performance**. Computing both snapshots in full serves solely as a test oracle; the goal is verifying semantics, not advertising an optimized incremental engine.

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

public class FullSampleIncrementalQualityChecks {

    enum Domain { PAYMENT, ORDER, CATALOG }

    enum Rule {
        AMOUNT_VALIDITY,
        LEDGER_ACCURACY,
        CUSTOMER_REQUIRED,
        CUSTOMER_REFERENCE,
        ORDER_CURRENCY,
        SKU_UNIQUENESS,
        TIMELINESS
    }

    record Event(
        String id, String window, int n, Domain domain,
        BigDecimal amount, BigDecimal ledgerAmount,
        String customerId, String currency, String sku,
        Instant eventTime, Instant receivedAt, int revision
    ) {}

    record Change(
        int sequence, String operation,
        String eventId, Event afterImage
    ) {}

    record Scope(String window, Domain domain) {}

    record Finding(
        String window, Domain domain,
        String eventId, Rule rule
    ) {}

    static void require(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    static BigDecimal decimal(String x) {
        return new BigDecimal(x);
    }

    static Event create(String window, int n) {
        Domain domain = n<=10 ? Domain.PAYMENT
            : n<=30 ? Domain.ORDER : Domain.CATALOG;

        String date = window.equals("W1")
            ? "2026-12-09" : "2026-12-10";

        BigDecimal amount = null;
        BigDecimal ledger = null;
        if (domain==Domain.PAYMENT) {
            ledger = decimal("100.00");
            amount = window.equals("W2") && n==7
                ? decimal("-10.00")
                : window.equals("W2") && n==8
                    ? decimal("90.00")
                    : decimal("100.00");
        }

        String customer = null;
        String currency = null;
        if (domain==Domain.ORDER) {
            boolean missing =
                window.equals("W1") && n==14
                || window.equals("W2")
                    && (n==22 || n==29);
            customer = missing ? null
                : window.equals("W2") && n==23
                    ? "C999" : "C001";
            currency = window.equals("W2")
                    && (n==17 || n==19 || n==20)
                ? "XXX" : "VND";
        }

        String sku = null;
        if (domain==Domain.CATALOG) {
            if (window.equals("W1") && (n==44 || n==45))
                sku = "DUP-W1";
            else if (
                window.equals("W2") && (n==54 || n==55)
            )
                sku = "DUP-W2";
            else
                sku = String.format(
                    "SKU-%s-%03d",window,n
                );
        }

        Instant eventAt = Instant.parse(
            date + "T02:00:00Z"
        );
        Instant receivedAt = Instant.parse(
            date + (
                window.equals("W2") && n==38
                ? "T02:16:00Z" : "T02:08:00Z"
            )
        );

        return new Event(
            String.format("%s-%03d",window,n),
            window,n,domain,amount,ledger,
            customer,currency,sku,eventAt,receivedAt,1
        );
    }

    static Map<String,Event> baseline() {
        Map<String,Event> result = new HashMap<>();
        for (String w : List.of("W1","W2")) {
            for (int n=1;n<=60;n++) {
                Event e = create(w,n);
                require(
                    result.putIfAbsent(e.id(),e)==null,
                    "DUPLICATE_BUSINESS_ID"
                );
            }
        }
        require(result.size()==120,"BASELINE_NOT_120");
        return result;
    }

    static Event changedAmount(Event old,String amount) {
        return new Event(
            old.id(),old.window(),old.n(),old.domain(),
            decimal(amount),old.ledgerAmount(),
            old.customerId(),old.currency(),old.sku(),
            old.eventTime(),old.receivedAt(),
            old.revision()+1
        );
    }

    static Event changedCustomer(
        Event old,String newCustomer
    ) {
        return new Event(
            old.id(),old.window(),old.n(),old.domain(),
            old.amount(),old.ledgerAmount(),
            newCustomer,old.currency(),old.sku(),
            old.eventTime(),old.receivedAt(),
            old.revision()+1
        );
    }

    static List<Change> cdc(Map<String,Event> source) {
        Event late = new Event(
            "W1-061","W1",61,Domain.ORDER,
            null,null,null,"VND",null,
            Instant.parse("2026-12-09T02:00:00Z"),
            Instant.parse("2026-12-10T02:30:00Z"),
            1
        );
        return List.of(
            new Change(
                121,"UPSERT","W1-014",
                changedCustomer(
                    source.get("W1-014"),"C001"
                )
            ),
            new Change(
                122,"UPSERT","W2-007",
                changedAmount(
                    source.get("W2-007"),"100.00"
                )
            ),
            new Change(
                123,"DELETE","W2-054",null
            ),
            new Change(
                124,"UPSERT","W1-061",late
            ),
            new Change(
                125,"UPSERT","W2-008",
                changedAmount(
                    source.get("W2-008"),"100.00"
                )
            )
        );
    }

    static Map<String,Event> applyChanges(
        Map<String,Event> previous,List<Change> changes
    ) {
        Map<String,Event> result = new HashMap<>(previous);
        int expectedSequence = 121;
        for (Change change : changes) {
            require(
                change.sequence()==expectedSequence++,
                "CDC_SEQUENCE_GAP"
            );
            if ("DELETE".equals(change.operation())) {
                result.remove(change.eventId());
            } else if ("UPSERT".equals(change.operation())) {
                Event incoming = change.afterImage();
                require(
                    incoming!=null
                      && incoming.id().equals(change.eventId()),
                    "BAD_AFTER_IMAGE"
                );
                Event current = result.get(change.eventId());
                if (current==null
                        || incoming.revision()
                            > current.revision()) {
                    result.put(change.eventId(),incoming);
                }
            } else {
                throw new IllegalArgumentException(
                    "UNKNOWN_CDC_OP"
                );
            }
        }
        return result;
    }

    static Set<Finding> evaluate(
        Map<String,Event> snapshot
    ) {
        Map<String,Integer> skuGroupSize = new HashMap<>();
        for (Event e : snapshot.values()) {
            if (e.domain()==Domain.CATALOG) {
                String key = e.window()+"|"+e.sku();
                skuGroupSize.merge(key,1,Integer::sum);
            }
        }

        Set<Finding> findings = new LinkedHashSet<>();
        for (Event e : snapshot.values()) {
            Set<Rule> violations = new HashSet<>();
            if (e.domain()==Domain.PAYMENT) {
                if (e.amount()==null
                        || e.amount().signum()<=0) {
                    violations.add(Rule.AMOUNT_VALIDITY);
                }
                if (e.amount()==null
                        || e.ledgerAmount()==null
                        || e.amount().compareTo(
                            e.ledgerAmount()
                        )!=0) {
                    violations.add(Rule.LEDGER_ACCURACY);
                }
            }

            if (e.domain()==Domain.ORDER) {
                boolean missing = e.customerId()==null
                    || e.customerId().isBlank();
                if (missing) {
                    violations.add(Rule.CUSTOMER_REQUIRED);
                } else if (
                    !Set.of("C001","C002")
                        .contains(e.customerId())
                ) {
                    violations.add(Rule.CUSTOMER_REFERENCE);
                }
                if (e.currency()==null
                        || !Set.of("VND","USD")
                            .contains(e.currency())) {
                    violations.add(Rule.ORDER_CURRENCY);
                }
            }

            if (e.domain()==Domain.CATALOG) {
                String key = e.window()+"|"+e.sku();
                if (skuGroupSize.getOrDefault(key,0)>1)
                    violations.add(Rule.SKU_UNIQUENESS);
            }

            if (e.receivedAt().isAfter(
                    e.eventTime().plus(
                        Duration.ofMinutes(10)
                    )
                )) {
                violations.add(Rule.TIMELINESS);
            }

            for (Rule rule : violations) {
                findings.add(new Finding(
                    e.window(),e.domain(),e.id(),rule
                ));
            }
        }
        return findings;
    }

    static Map<String,Event> sampled(
        Map<String,Event> snapshot
    ) {
        return snapshot.values().stream()
            .filter(e -> e.n()%10==0)
            .collect(Collectors.toMap(Event::id,e->e));
    }

    static Scope scope(Event e) {
        return new Scope(e.window(),e.domain());
    }

    static Set<Scope> dirtyScopes(
        Map<String,Event> baseline,
        List<Change> changes
    ) {
        Set<Scope> dirty = new HashSet<>();
        for (Change change : changes) {
            Event before = baseline.get(change.eventId());
            if (before!=null) dirty.add(scope(before));
            if (change.afterImage()!=null)
                dirty.add(scope(change.afterImage()));
        }
        return dirty;
    }

    static Set<Finding> reconcileIncremental(
        Set<Finding> baselineFindings,
        Set<Finding> afterFindings,
        Set<Scope> dirty
    ) {
        Set<Finding> result = new HashSet<>();
        for (Finding f : baselineFindings) {
            if (!dirty.contains(
                new Scope(f.window(),f.domain())
            )) result.add(f);
        }
        for (Finding f : afterFindings) {
            if (dirty.contains(
                new Scope(f.window(),f.domain())
            )) result.add(f);
        }
        return result;
    }

    static int countWindow(
        Set<Finding> findings,String window
    ) {
        return (int)findings.stream()
            .filter(f->f.window().equals(window))
            .count();
    }

    static int affectedIds(Set<Finding> findings) {
        return (int)findings.stream()
            .map(Finding::eventId)
            .distinct().count();
    }

    static Map<Rule,Integer> countsByRule(
        Set<Finding> findings
    ) {
        Map<Rule,Integer> result =
            new EnumMap<>(Rule.class);
        for (Finding f : findings) {
            result.merge(f.rule(),1,Integer::sum);
        }
        return result;
    }

    static void verifySourceManifest(
        Map<String,Event> snapshot,
        int expectedW1,int expectedW2
    ) {
        long w1 = snapshot.values().stream()
            .filter(e->e.window().equals("W1")).count();
        long w2 = snapshot.values().stream()
            .filter(e->e.window().equals("W2")).count();
        require(
            w1==expectedW1 && w2==expectedW2,
            "SOURCE_MANIFEST_COUNT_MISMATCH"
        );
    }

    static void checkRule(
        Set<Finding> findings,Rule rule,int n
    ) {
        require(
            countsByRule(findings).getOrDefault(rule,0)==n,
            "RULE_COUNT_"+rule
        );
    }

    public static void main(String[] args) {
        Map<String,Event> before = baseline();
        List<Change> changes = cdc(before);
        Map<String,Event> after = applyChanges(
            before,changes
        );

        require(changes.size()==5,"CDC_NOT_5");
        require(after.size()==120,"AFTER_NOT_120");
        verifySourceManifest(before,60,60);
        verifySourceManifest(after,61,59);

        Set<Finding> fullBefore = evaluate(before);
        Set<Finding> fullAfter = evaluate(after);

        require(
            fullBefore.size()==15
            && countWindow(fullBefore,"W1")==3
            && countWindow(fullBefore,"W2")==12,
            "BASELINE_FINDING_TOTAL"
        );
        require(
            fullAfter.size()==11
            && countWindow(fullAfter,"W1")==4
            && countWindow(fullAfter,"W2")==7,
            "AFTER_CDC_FINDING_TOTAL"
        );
        require(
            affectedIds(fullBefore)==14,
            "BASELINE_AFFECTED_IDS"
        );
        require(
            affectedIds(fullAfter)==10,
            "AFTER_AFFECTED_IDS"
        );

        checkRule(
            fullBefore,Rule.AMOUNT_VALIDITY,1
        );
        checkRule(
            fullBefore,Rule.LEDGER_ACCURACY,2
        );
        checkRule(
            fullBefore,Rule.CUSTOMER_REQUIRED,3
        );
        checkRule(
            fullBefore,Rule.CUSTOMER_REFERENCE,1
        );
        checkRule(
            fullBefore,Rule.ORDER_CURRENCY,3
        );
        checkRule(
            fullBefore,Rule.SKU_UNIQUENESS,4
        );
        checkRule(
            fullBefore,Rule.TIMELINESS,1
        );

        checkRule(
            fullAfter,Rule.AMOUNT_VALIDITY,0
        );
        checkRule(
            fullAfter,Rule.LEDGER_ACCURACY,0
        );
        checkRule(
            fullAfter,Rule.CUSTOMER_REQUIRED,3
        );
        checkRule(
            fullAfter,Rule.CUSTOMER_REFERENCE,1
        );
        checkRule(
            fullAfter,Rule.ORDER_CURRENCY,3
        );
        checkRule(
            fullAfter,Rule.SKU_UNIQUENESS,2
        );
        checkRule(
            fullAfter,Rule.TIMELINESS,2
        );

        Set<Finding> expectedSample = Set.of(
            new Finding(
                "W2",Domain.ORDER,"W2-020",
                Rule.ORDER_CURRENCY
            )
        );
        Map<String,Event> sampledBefore =
            sampled(before);
        Map<String,Event> sampledAfter =
            sampled(after);

        require(
            sampledBefore.size()==12
            && sampledAfter.size()==12,
            "SAMPLE_SIZE"
        );
        require(
            evaluate(sampledBefore).equals(
                expectedSample
            ),
            "SAMPLE_BASELINE"
        );
        require(
            evaluate(sampledAfter).equals(
                expectedSample
            ),
            "SAMPLE_AFTER_CDC"
        );

        Set<Scope> dirty=dirtyScopes(before,changes);
        require(dirty.equals(Set.of(
            new Scope("W1",Domain.ORDER),
            new Scope("W2",Domain.PAYMENT),
            new Scope("W2",Domain.CATALOG)
        )),"DIRTY_SCOPES");

        long recordsToRecheck = after.values()
            .stream()
            .filter(e->dirty.contains(scope(e)))
            .count();
        require(
            recordsToRecheck==60,
            "DIRTY_ROWS_NOT_60"
        );

        Set<Finding> incremental = reconcileIncremental(
            fullBefore,fullAfter,dirty
        );
        require(
            incremental.equals(fullAfter),
            "FULL_INCREMENTAL_DIFF"
        );

        // Relational dependency: W2-055 flips verdict when
        // W2-054 is DELETED even though W2-055 had no update.
        Finding duplicate55 = new Finding(
            "W2",Domain.CATALOG,"W2-055",
            Rule.SKU_UNIQUENESS
        );
        require(
            fullBefore.contains(duplicate55)
            && !fullAfter.contains(duplicate55),
            "DELETE_DEPENDENCY_INVALIDATION"
        );

        // Late insert in W1 creates two findings on one event.
        require(fullAfter.contains(new Finding(
            "W1",Domain.ORDER,"W1-061",
            Rule.CUSTOMER_REQUIRED
        )),"LATE_MISSING_REQUIRED");
        require(fullAfter.contains(new Finding(
            "W1",Domain.ORDER,"W1-061",
            Rule.TIMELINESS
        )),"LATE_SLA_BREACH");

        // If CDC records are redelivered, the demo revision check
        // avoids duplicating UPSERTs; production still needs
        // persistent tombstone state and atomic checkpoints.
        Map<String,Event> repeated=applyChanges(
            after,changes
        );
        require(
            repeated.equals(after),
            "DUPLICATED_CDC_REPLAY"
        );

        System.out.println(
            "BASELINE events="+before.size()
            +" findings="+fullBefore.size()
            +" affected="+affectedIds(fullBefore)
        );
        System.out.println(
            "AFTER_CDC events="+after.size()
            +" findings="+fullAfter.size()
            +" affected="+affectedIds(fullAfter)
        );
        System.out.println(
            "SAMPLE size="+sampledAfter.size()
            +" findings="+expectedSample.size()
        );
        System.out.println(
            "INCREMENTAL dirty_scopes="+dirty.size()
            +" rechecked="+recordsToRecheck
            +" parity="+incremental.equals(fullAfter)
        );
        System.out.println("ALL_FIXTURE_CHECKS_PASS");
    }
}
~~~

### 13.1. Expected Java Output

~~~text
BASELINE events=120 findings=15 affected=14
AFTER_CDC events=120 findings=11 affected=10
SAMPLE size=12 findings=1
INCREMENTAL dirty_scopes=3 rechecked=60 parity=true
ALL_FIXTURE_CHECKS_PASS
~~~

The program checks critical invariants:

- **120 events** across both snapshots, while per-window counts shift 60/60 → 61/59.
- Findings drop from **15 → 11** and distinct affected IDs from **14 → 10**.
- Systematic sample detects **1 finding** despite higher full-population error counts.
- Exactly **three** dirty scopes trigger rechecking of **60 after-state records**.
- `DELETE W2-054` resolves `W2-055`'s uniqueness violation.
- Late insert `W1-061` produces **two findings on a single event**.
- Replaying all five demo CDC operations does not duplicate existing state.

**Strict limitations of the Java example:** `applyChanges` is not a production CDC consumer. It does not retain long-lived tombstone revisions, guard source offsets across multiple partitions, provide atomic output/checkpoint commits, or manage reference snapshots or rule-version migrations. Combining `before` and `fullAfter` to build the incremental view is strictly **logic verification**, not performance measurement. Never claim exactly-once delivery solely from the assertion `repeated.equals(after)`; production requires stateful tombstone fencing, idempotent sinks, and crash-recovery testing.

### 13.2. What Parity Must Be Verified Between SQL and Java?

Never check only total finding counts:

1. Source rows matching `(window_id, event_id, revision)` and manifest version.
2. Each rule using identical applicability, authority, exact comparisons, and timezone.
3. Every affected `(event_id, rule_id)`, including multi-violation records.
4. Sample membership and **performing selection before feature calculation**.
5. Deletes/retractions clearing dependent verdicts as well as deleted rows.
6. Late inserts for older windows replayed by **`change_seq`**, never filtered out by current event time.
7. Counts and exact key sets between incremental state and full source snapshots.
8. `UNKNOWN`/reference/manifest gaps triggering HOLD rather than false PASS.
9. Rule/policy changes triggering dedicated invalidation/rebuilds instead of serving stale outputs.
10. Data-owner and consumer agreements for publish or partial publish.

**Unicode and NULL caveat:** Java `String.isBlank()` and SQL `BTRIM(text)` do not treat identical whitespace characters the same way. The fixture contains only `NULL` or ASCII `customer_id` strings; production requires a normalization contract and cross-runtime golden tests for Unicode, decimal precision, collation, case folding, and timezones.

## 14. Designing the Strategy Selection and Transition Workflow

### 14.1. Step 1 — Classify Purpose, Risk, and Data Contract

Before picking a query plan, complete a **strategy decision record**:

| Question | Decision to record |
| --- | --- |
| What is the data used for? | Settlement, fraud, fulfillment, analytics, catalog, or audit? |
| How critical is the CDE/rule? | P0 hard, P1/P2 soft, time-sensitive or not? |
| Are we checking **source**, **record**, **relationship**, or **dataset**? | Grain and eligibility differ; sampling easily breaks relationship checks. |
| How frequent are changes? | Inserts, updates, tombstones, late corrections, reference churn. |
| Do trusted baselines and CDC exist? | Without them, incremental execution cannot certify coverage. |
| When do consumers need results? | Latency target, quality gate, partial-publish policy, recovery SLA. |
| What is miss-risk tolerance? | P0 typically forbids sampling as proof of a full pass. |
| How often must full reconciliation run? | Based on change rate, drift, incident history, and risk. |
| Are reliable benchmarks available? | Identical snapshot, query/run versions, cache state, skew, per-tier cost. |
| Who signs off? | Business owner, steward, platform owner, consumer. |

### 14.2. Step 2 — Route by **Rule Dependency**

Never route an entire dataset with "large = sample, small = full." A single dataset can combine:

- P0 amounts: **full logical verification** on all publish-candidate records.
- Customer references: **incremental join maintenance** when children or references change, plus periodic full reconciliation.
- SKU uniqueness: write-time unique index or **key-group invalidation**.
- Broad distribution profiling: **random/stratified sampling** when estimates suffice.
- SLAs: **full event/window monitoring** with arrival and deadline evidence.
- Source completeness: reconcile the **source manifest**, not only target rows.

One record can participate in multiple rules; keep a **rule-level execution ledger** verifying evidence for every required control. Concluding "sample checked" must never mask "hard rule not executed."

### 14.3. Step 3 — Define Fallback Conditions

Illustrative policy rules:

1. **FULL_REQUIRED:** P0 scope lacks verified hard-rule results ⇒ hold/quarantine.
2. **INCREMENTAL_ALLOWED:** trusted baseline + contiguous CDC + dependency index + exact canary-window parity ⇒ incremental updates permitted.
3. **SAMPLE_FOR_AUDIT_ONLY:** explicit source frame and inclusion design; report variance/confidence, never replace full-control gates.
4. **CDC_UNTRUSTED:** sequence gap, stale checkpoint, tombstone loss ⇒ `HOLD_EVIDENCE` + full rebuild.
5. **REFERENCE_CHANGED:** invalidate all affected children or rebuild; never mark PASS on stale lookups.
6. **POLICY_CHANGED:** shadow/fixed-policy replay, versioned approvals, and coverage tests.
7. **INCREMENTAL_DIFF_NONZERO:** halt publication for affected scope, open an incident, and reconcile.
8. **PARTIAL_PUBLISH:** allowed only when excluded source IDs and consumer acceptance are audited; never relabel missing/bad sources as "clean."

### 14.4. Step 4 — Track State Instead of a Single Score

A quality report should carry:

- `execution_mode`: FULL, SAMPLE_AUDIT, INCREMENTAL.
- `source_snapshot_id`, `manifest_version`, `checkpoint_offsets`.
- `eligible_population`, `evaluated_population`, `unknown_count`, and `coverage`.
- `rule_id/version`, `reference_snapshot/effective_time`, `as_of`.
- `sample_frame_id/inclusion_prob/weights` when sampling.
- `dirty_groups` and state revision when incremental.
- `distinct_affected_ids`, `finding_occurrences`, and per-rule statuses.
- `hard_gate`, `publish_permission`, and owner approval.
- `reconciliation_status`, `last_full_verified_at`.
- `confidence/limitation`: sampling bounds, evidence gaps, scope limits.

A **dashboard defaulting to "100% quality" when measurements fail to arrive** is a severe bug; surface `RULE_NOT_EXECUTED` / `HOLD_EVIDENCE`.

## 15. Operational Runbook: Four Incidents During Optimization

### 15.1. Incident A — 10% Sample Looks Mostly Clean While P0 Fails

**Symptom:** pre-CDC sample finds only invalid currency on `W2-020`, whereas full evaluation uncovers `W2-007` amount=-10 and `W2-008` amount ≠ ledger.

Runbook:

1. Check the CDE/rule contract: does payment P0 enforce a hard gate?
2. Verify the **true frame** of 120 IDs and source manifests for W1/W2, never substituting the sample frame as population.
3. Pin source/ledger authorities and rule version.
4. Full-evaluate the P0 scope at its exact grain before publication.
5. Identify confirmed affected IDs; never infer zero P0 failures from a 1/12 sample.
6. Quarantine or block affected partitions per owner policy.
7. Trace upstream root causes for invalid amounts and ledger mismatches.
8. When using sampling to audit rule false negatives, adopt a **properly randomized design** with independent review.
9. Display `sampling_design`/confidence limitations on dashboards; never turn `SAMPLE_PASS` into `PASS_FULL`.
10. Remediate with proper revisions, verify source-count/ledger reconciliation, and obtain consumer ACK.

### 15.2. Incident B — Deleting One SKU Leaves Uniqueness Failing

**Symptom:** `DELETE W2-054` committed, yet the stateful engine keeps `W2-055` flagged in duplicate group `DUP-W2` and continues alerting.

Runbook:

1. Confirm CDC tombstone `seq123` was consumed and checkpointed.
2. Inspect key namespace, source revision, group identity, and tombstone retention.
3. Recompute duplicate group size **before vs after**: size 2 → size 1.
4. Retract findings for the entire old group, then emit fresh verdicts for surviving members.
5. Verify update ordering, cache invalidation, and absence of orphaned state.
6. Reconcile exact findings against a full source snapshot, not just duplicate group counts.
7. If discrepancies appear, HOLD affected catalog scope, repair state, or rebuild.
8. Ensure replay is idempotent while preserving the original correction log.
9. Add a "delete one member of duplicate pair" golden test to CI.
10. Monitor invalidation fan-out and state storage size.

### 15.3. Incident C — Late Data Lands in a Closed Window

**Symptom:** `W1-061` appears with `event_time` on 2026-12-09 yet arrives under `change_seq=124` on 2026-12-10, missing `customer_id` and breaching SLA.

Runbook:

1. Consume by source change sequence/offset rather than filtering `event_time > latest_window`.
2. Verify manifest revision W1 60→61 and snapshot `source-W1-corrected-v2`.
3. Reopen/re-evaluate `W1/ORDER` under correction policy without overwriting old snapshots.
4. Emit both findings (`CUSTOMER_REQUIRED` and `TIMELINESS`) while incrementing distinct affected IDs by 1.
5. Retain the SLA breach record even if the customer ID is repaired later.
6. Refresh downstream/derived aggregates with correction versioning.
7. Enforce partial-publish and consumer acceptance rules if deadlines are involved.
8. If checkpoints/retention prevent replay, HOLD and run a full rebuild over the affected range.
9. Add a test for "late insert into old window" with proper source revisions.
10. Monitor watermarks, late backlog, and time-to-correction.

### 15.4. Incident D — Source Manifest Matches Total Count Yet Keys Shifted

Both snapshots total 120 events, yet W1/W2 shifted from 60/60 to **61/59** after CDC. Relying solely on total count:

- falsely concludes "nothing changed" even though the identity set changed;
- misses `DELETE W2-054` and late `INSERT W1-061`;
- fails to establish source truth if a target full scan builds its manifest from itself.

Check per-window/source ID sets and independent manifests, source checksums/offsets, revisions, and rejects/quarantine. Source count reconciliation is **necessary but not sufficient**.

## 16. Golden Tests, Property Tests, and Fault Injection

### 16.1. Test Cases Required Before Strategy Changes

| Case | Action | Expected |
| --- | --- | --- |
| G01 | Full baseline 60 W1 + 60 W2. | 120 unique events. |
| G02 | Full baseline W1. | 3 findings, 3 affected IDs. |
| G03 | Full baseline W2. | 12 findings, 11 affected IDs. |
| G04 | Payment `W2-007` -10, ledger 100. | Two rule findings, one ID. |
| G05 | `n % 10` sample on baseline. | 12 records, one `ORDER_CURRENCY` finding. |
| G06 | Systematic sample skipping `W2-007`. | Must not infer full P0 pass. |
| G07 | `DELETE W2-054`. | `W2-055` exits duplicate FAIL. |
| G08 | `UPDATE W2-007` -10→100. | Both amount validity and ledger mismatch clear. |
| G09 | `UPDATE W2-008` 90→100. | Ledger mismatch clears. |
| G10 | `UPDATE W1-014` NULL→C001. | Customer required FAIL clears. |
| G11 | `LATE INSERT W1-061`. | Required + timeliness findings, one distinct ID. |
| G12 | After-snapshot manifests. | W1=61, W2=59, total 120. |
| G13 | Full after W1. | 4 findings, 3 distinct affected IDs. |
| G14 | Full after W2. | 7 findings, 7 affected IDs. |
| G15 | Full after all. | 11 findings, 10 affected IDs. |
| G16 | Dirty group derivation. | W1/ORDER, W2/PAYMENT, W2/CATALOG. |
| G17 | Dirty after-state rows. | 21 + 10 + 29 = 60. |
| G18 | Incremental vs full after. | Exact set difference = 0. |
| G19 | Omit retracting old dirty findings. | Test catches stale `W2-055` or `W2-007`. |
| G20 | Filter `event_time` to 2026-12-10 only. | Test catches missing `W1-061`. |
| G21 | Drop CDC `seq=123`. | Detects checkpoint gap; blocks publish. |
| G22 | Redeliver CDC `seq=122`. | No duplicate business event or outcome. |
| G23 | Reference master flips C001 valid→inactive. | Rechecks affected ORDER children despite unchanged child rows. |
| G24 | Rule changes `amount > 0` to `amount >= 0`. | New policy version, shadow replay; old results untouched. |
| G25 | Unfinalized source manifest. | `HOLD_EVIDENCE`, not PASS. |
| G26 | Random sample `n=20` from `N=60`, 1 defect. | Detection probability = 1/3 under SRSWOR. |
| G27 | SRS sample `n=20` from `N=60`, 2 defects. | Miss-both probability ≈ 44.07%. |
| G28 | Systematic sample given SRS confidence interval. | QA FAIL: invalid design assumptions. |
| G29 | Single record violates two rules. | Finding count = 2 while unique affected = 1. |
| G30 | Reference lookup unavailable. | `UNKNOWN/HOLD`, never `NOT_FOUND/PASS`. |
| G31 | Incremental state loses tombstone revision. | Forces rebuild/reconcile before full gate. |
| G32 | Approved partial publish. | Manifest lists excluded keys and correction path. |

**Test scope:** SQL and Java in this lesson partially demonstrate G01–G18 and G22; remaining cases form the **production golden-test specification**, not an assertion that all of them have already run here. Never fabricate unexecuted benchmark or runtime results.

### 16.2. Invariants Suitable for Automation

- **Source coverage:** expected IDs/offsets = accepted + quarantined/rejected + unresolved per source contract; never treat target counts as expected.
- **Snapshot identity:** at most one active revision per logical key at any checkpoint.
- **Tombstones:** a latest `DELETE` must never let an older revision reappear.
- **Monotonic checkpoints:** never skip a sequence/shard offset; never commit before output writes succeed.
- **Group uniqueness:** after `DELETE`, recompute group membership and all member verdicts.
- **Rule outcome set equality:** full and incremental match exactly at equal snapshot and version.
- **Sample provenance:** design, seed, frame, inclusion probabilities, and weights cannot be empty when making statistical claims.
- **Critical gate:** a verified P0 FAIL is never masked by averages or samples.
- **Unknown semantics:** missing reference, manifest, or execution never converts to PASS.
- **Sample conservation:** selected records must be a deduplicated subset of the declared frame.
- **Replay idempotency:** reapplying a transaction never duplicates active logical events or findings.
- **Correction lineage:** old/new revisions and consumer ACKs remain traceable.
- **Timeliness persistence:** late arrivals never become on-time via subsequent backfills.
- **Policy changes:** every affected scope invalidates or runs shadow replay.

### 16.3. What Faults Should Mutation Tests Catch?

Try introducing intentional bugs into verification code:

- Filtering `op='UPSERT'` **before** selecting the latest CDC event ⇒ `W2-054` can resurrect.
- Dropping `domain/window` from uniqueness keys ⇒ false collisions across namespaces.
- Running incremental evaluation only on changed record IDs ⇒ `W2-055` keeps stale failure.
- Filtering `event_time >= W2` ⇒ drops `W1-061`.
- Omitting `LEDGER_ACCURACY` ⇒ BASELINE total falls from 15 to 13 and mismatches escape.
- Omitting `source_manifest` ⇒ missing source partitions go undetected.
- Swapping `COUNT(DISTINCT event_id)` for `COUNT(*)` ⇒ double-counts `W2-007` and `W1-061`.
- Treating `SAMPLE_PASS` as full quality gate ⇒ lets invalid P0 publish.
- Omitting `rule_version` ⇒ compares two policy versions as identical definitions.
- Dropping tombstone state ⇒ stale corrections resurrect deleted keys.

A strong test suite must **FAIL** under each mutation and return to **PASS** once repaired.

## 17. Common Mistakes

| Mistake | Consequence | How to avoid it |
| --- | --- | --- |
| "Large dataset, so sample every rule." | Misses P0 hard violations. | Stratify by CDE criticality and gate type. |
| "Full target scan proves completeness." | Blind to missing records that never arrived. | Reconcile against independent source manifests. |
| "One clean sample ⇒ zero population defects." | Small-sample fallacy. | Design-based uncertainty and proper audits. |
| "Every-10th sampling equals SRS." | Invalid CIs/p-values and periodic aliasing. | Declare systematic design explicitly. |
| "10% sampling cuts runtime by 90%." | Ignores scans, feature extraction, and joins. | Benchmark real execution plans and costs. |
| "No duplicates in sample ⇒ global uniqueness." | Misses duplicate pairs split across/outside sample. | Maintain full indexes or key-group state. |
| "Incremental only needs changed rows." | Breaks uniqueness, FKs, and aggregates. | Apply dependency invalidation. |
| "Handle inserts only." | Stale verdicts after updates/deletes. | Full CDC supporting tombstones and revisions. |
| "CDC based on latest `event_time`." | Drops late backfills into closed windows. | Track change sequence/offset and reopen windows. |
| "Same total count ⇒ same population." | Silent key churn between windows. | Reconcile per-scope manifests and key-set diffs. |
| "Checkpoint advanced ⇒ outputs must be fine." | Lost or partial writes. | Transactional/idempotent writes plus reconciliation. |
| "Rule didn't run ⇒ zero defects." | Hides control-execution gaps. | Emit `NOT_EVALUATED` / `HOLD_EVIDENCE`. |
| "Sample failure rate equals population prevalence." | Unweighted bias. | Apply inclusion probabilities and stratum weights. |
| "One finding equals one affected record." | Overcounts records hitting multiple rules. | Count distinct logical IDs separately. |
| "Current reference is valid for past events." | Temporal look-ahead bugs. | Pin bitemporal/effective-dated snapshots. |
| "Quarantine reduces visible bad count ⇒ quality improved." | Breaks integrity and source coverage. | Track excluded IDs against expected source totals. |
| "Fixing data after deadline makes it on-time." | Erases timeliness SLA breaches. | Persist original arrival breach facts. |
| "Matching total findings proves parity." | Same counts assigned to wrong IDs. | Diff exact `(event_id, rule_id)` sets. |
| "One full reconciliation lasts forever." | Uncaught CDC state drift over time. | Schedule periodic and incident-triggered rebuilds. |
| "Relaxing thresholds to save CPU." | Hides real failures to quiet alerts. | Optimize execution plans, never alter ground truth. |
| "Benchmarking 120 rows predicts big-data throughput." | Overlooks I/O overhead, caches, and skew. | Run representative-scale load tests. |
| "Idempotent demo replay proves production exactly-once." | Ignores crashes, repartitioning, and tombstones. | Test crash recovery and checkpoint atomicity. |

## 18. Practice Exercises

Use the tables and views `dq_base_events`, `dq_cdc`, `dq_change_log`, `dq_source_manifests`, `dq_snapshots`, `dq_event_features`, `dq_full_findings`, `dq_sample_rows`, `dq_sample_findings`, `dq_dirty_scopes`, and `dq_incremental_findings`. Run them in a **single PostgreSQL session** using temporary objects only.

1. **Concept:** distinguish a full physical table scan from full logical rule evaluation.
2. **Purpose:** when is sampling appropriate for estimating prevalence?
3. **Hard rule:** why can a sample never certify zero P0 payment defects?
4. **Manifest:** why does scanning 900 received rows not prove 1,000 expected source rows arrived?
5. **Grain:** how does a logical `event_id` differ from a raw retry `delivery_id`?
6. **CDE:** map P0/P1/P2 tiers across PAYMENT, ORDER, and CATALOG in the fixture.
7. **Source generation:** verify 10/20/30 events per domain per window.
8. **Initial sequence:** confirm initial `change_seq` spans 1 through 120.
9. **Currency:** which rule do `W2-017`/`019`/`020` violate?
10. **Amount:** why does `W2-007` yield two findings on one event?
11. **Ledger:** count baseline W2 ledger mismatches and compare against positive-amount failures.
12. **Completeness:** list all records missing `customer_id` in baseline.
13. **Reference:** why does `W2-023` fail consistency against the assumed authority?
14. **Uniqueness:** across `W1-044/045` and `W2-054/055`, how many violated records and how many duplicate groups exist?
15. **Timeliness:** explain `W2-038`'s 09:00 → 09:16 timestamps.
16. **Full W1:** count findings and distinct affected IDs in BASELINE.
17. **Full W2:** why are there 12 findings but 11 affected IDs?
18. **Sample:** list every ID matching `n % 10 = 0` in W2.
19. **Sample-only uniqueness:** if only one twin of a duplicate pair is sampled, what can you conclude?
20. **Sample outcome:** why is only `W2-020` flagged in the systematic sample?
21. **SRS:** for \(N=60\), \(K=1\), \(n=6\), what is \(P(\text{detect})\)?
22. **SRS:** for \(N=60\), \(K=1\), \(n=20\), what is \(P(\text{miss})\)?
23. **SRS:** for \(N=60\), \(K=2\), \(n=20\), what is \(P(\text{miss both})\)?
24. **95% detection:** for \(N=60, K=1\), what minimum \(n\) is needed under SRSWOR?
25. **Stratification:** if PAYMENT is oversampled, how do you recover population prevalence?
26. **Bias:** why must `n % 10 = 0` never carry an SRS confidence interval?
27. **CDC log:** list all five change sequences and operation types.
28. **Deletes:** why must the latest tombstone be chosen before filtering by `op`?
29. **Late insert:** why does `W1-061` evade a query scanning only W2's `event_time`?
30. **Source manifests:** explain the 60/60 → 61/59 shift across snapshots.
31. **Source counts:** why does a total count of 120 fail to prove two snapshots share the same identity set?
32. **After W1:** name all four rule findings and distinct affected IDs.
33. **After W2:** name all seven rule findings and distinct affected IDs.
34. **After total:** verify 11 findings across just 10 distinct affected IDs.
35. **Dirty scopes:** list the 3 scopes requiring re-evaluation.
36. **Dirty rows:** verify 21 + 10 + 29 = 60 rows in after-state.
37. **Group invalidation:** why did `W2-055` turn PASS without receiving its own update?
38. **Incremental merge:** why must dirty-scope findings be replaced wholly rather than appended with `UNION ALL`?
39. **Parity:** run the full-vs-incremental set difference query; what should it return?
40. **Duplicate state:** why can set `EXCEPT` miss duplicate findings?
41. **Atomic checkpoint:** what happens if an output write fails after committing an offset?
42. **CDC replay:** if `UPSERT seq=122` arrives twice, may it produce two business events?
43. **Reference change:** if master `C001` flips inactive, which groups need rechecking?
44. **Rule version:** when required eligibility changes, how must incremental state be handled?
45. **Timeliness:** does fixing `W1-061` after 09:30 erase its late breach?
46. **Security:** what belongs in audit records and what PII must stay off dashboards?
47. **Quality gate:** design PASS/HOLD/BLOCK policies differentiating P0 from P1/P2.
48. **Benchmark:** list at least six metrics required for a valid full-vs-incremental comparison.
49. **Cost:** why do 5 CDC operations not mean recomputing only 5 rows?
50. **Java parity:** run `FullSampleIncrementalQualityChecks` and match its assertions to SQL outputs.
51. **Java idempotency:** explain why the demo's replay assertion does not establish production exactly-once delivery.
52. **Mutation:** remove DELETE handling from snapshot construction; which golden cases fail?
53. **Mutation:** recheck changed IDs only; why must the `W2-055` test fail?
54. **Mutation:** drop `LEDGER_ACCURACY`; how does baseline finding total change?
55. **Hybrid:** propose a full/sample/incremental policy covering all seven rule families.
56. **Scale:** if a reference code linked to one million orders changes validity, why can incremental become costlier than full?
57. **Executive note:** write a strategy decision brief specifying CDEs, risks, source coverage, checkpoints, sampling design, parity, SLAs, and owners.

### Quick Answer Key and Reference Figures

- **Initial snapshot:** 2 windows × 60 = **120 logical events**; each window holds 10 PAYMENT + 20 ORDER + 30 CATALOG.
- **CDC:** `seq121` W1-014 upsert; `seq122` W2-007 update; `seq123` W2-054 delete; `seq124` W1-061 late insert; `seq125` W2-008 update.
- **Manifests:** BASELINE W1/W2 = 60/60; AFTER_CDC = 61/59; **120 total** in both, with distinct key sets.
- **Full BASELINE/W1:** **3 findings / 3 unique IDs** (required W1-014, duplicate W1-044/W1-045).
- **Full BASELINE/W2:** **12 findings / 11 unique IDs** (AMOUNT_VALIDITY 1, LEDGER_ACCURACY 2, CUSTOMER_REQUIRED 2, CUSTOMER_REFERENCE 1, ORDER_CURRENCY 3, SKU_UNIQUENESS 2, TIMELINESS 1). `W2-007` hits **two rules**.
- **Full AFTER_CDC/W1:** **4 findings / 3 unique IDs**; `W1-061` triggers both CUSTOMER_REQUIRED and TIMELINESS.
- **Full AFTER_CDC/W2:** **7 findings / 7 unique IDs**; amount issues and W2 duplicate are resolved, leaving 2 required, 1 reference, 3 currency, 1 late.
- **Totals:** full BASELINE **15 findings / 14 affected IDs**, full AFTER_CDC **11 findings / 10 affected IDs**.
- **Systematic 10%:** 12 sampled records per snapshot; only **`W2-020/ORDER_CURRENCY`** fails, giving **1 finding / 1 sample affected ID**, unable to certify P0.
- **SRSWOR:** \(N=60, K=1, n=6 \Rightarrow P(\text{detect})=10\%\); \(n=20 \Rightarrow P(\text{detect})=33.33\%\); \(K=2, n=20 \Rightarrow P(\text{miss both})=1560/3540 \approx 44.07\%\); \(K=1\) requires \(n \ge 57\) for \(\ge 95\%\) detection.
- **Dirty scopes:** W1/ORDER 21, W2/PAYMENT 10, W2/CATALOG 29 ⇒ **60 after-state rows**, not just the 5 changed IDs.
- **Incremental parity:** expected set diff between full AFTER_CDC and incremental findings is **0 rows**, with no stale `W2-055`. This confirms fixture correctness, **not runtime performance**.
- **Hard safety:** P0 rules and publish gates require full logical coverage or a proven incremental equivalent; audit samples never replace hard gates.
- **Unknown/finality:** missing manifests, offsets, references, or rule evidence ⇒ `HOLD_EVIDENCE`, never assumed PASS.
- **Recovery:** retain source/correction snapshots and SLA history, atomic checkpoints/idempotency, and periodic full reconciliation.

## Key Takeaways

**Full, sampled, and incremental checks are not three tiers of "good–medium–fast"; they answer fundamentally different evidentiary questions.** Choose among them based on **business risk, rule dependencies, grain, source manifests, CDC trustworthiness, statistical inference requirements, and SLAs**. Full checking demands complete **logical coverage**, not always repeated physical scans; sampling demands **explicit design, detection probabilities, and margin of error**, never certifying the absence of rare defects; incremental evaluation demands **retractions, dependency invalidation, rule/reference versioning, checkpoints, and periodic full reconciliation**. In **DATA_QUALITY**, performance matters only when outcomes stay accurate, reproducible, and protective of consumer quality gates.
