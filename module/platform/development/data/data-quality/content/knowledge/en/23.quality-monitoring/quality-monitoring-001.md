# Distinguishing Quality Testing from Operational Data Observability

## Learning Objectives

After this lesson, learners can:

1. Distinguish **data quality testing** from **data observability**, identifying their overlap without treating them as a single tool or a single metric.
2. Explain why a pipeline with **green tests, job SUCCESS, and zero FAIL records** can still produce a data product that is **incomplete, untimely, untrustworthy, or not fully evaluated**.
3. Design **static and dynamic expectations**: approved rules/contracts, expected source manifests, golden regression suites, check coverage, freshness, volume, distribution, schema, lineage, availability, and processing progress.
4. Establish **SLIs/SLOs**, alerts, and release gates tied to **grain, source population, cutoff, units, owners, evidence, and business policy**.
5. Distinguish **source data errors, parser/validator bugs, infrastructure failures, missing sources, unfinalized references, late events, and issues in the monitoring system itself**.
6. Use **PostgreSQL** to build a three-day example with an independent source manifest, delivery attempts, DQ results, and telemetry; perform full reconciliation, detect missing/duplicate records, and identify the scenario of **0 FAIL on evaluated items while 42 records remain inconclusive**.
7. Use **Java 17+** to demonstrate aggregating metrics by distinct source identity, retaining attempts, and classifying auditable operational states.
8. Design dashboards, actionable alerts, incident response runbooks, monitoring correctness tests, and feedback loops from production incidents back into test suites.
9. State the limitations regarding **distribution drift, sample statistics, seasonality, privacy, retention, scope, and telemetry reliability**, avoiding exaggerating a green chart into an absolute quality certification.

**Context:** This is a self-contained lesson in the **Quality Monitoring** chapter, module **DATA_QUALITY**. The module evaluates data quality across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, combining data profiling, rules and metrics, anomaly detection, error record handling, pipeline monitoring, and controls using **SQL/Java**. The focus of this lesson is the question: **How does "tested correctly" differ from "observing production data properly"?**

> **Core Principle:** *Testing* verifies an **expected assertion** within a defined scope; *observability* helps detect and investigate the **ongoing state** of data along with its production, transport, and verification processes. **Green tests do not prove all sources arrived. A green dashboard does not prove all rules ran.** Both capabilities must be linked by the same source identifiers, rules, versions, timestamps, and evidence.

## 1. Opening Scenario: Green Tests, Running Pipeline, Yet Missing Data

A data product `orders_daily` aggregates orders from upstream. Assumed requirements:

- The producer has a **finalized manifest** stating that each day has **100 source order IDs** to be received and evaluated.
- Each order, after ingestion, runs through mandatory rules covering schema/field/reference, yielding a **conclusive PASS or FAIL result** when data and references are sufficient.
- The FINAL data product is released only after **source completeness, coverage of required rules, quality gates, and evidence** all pass.
- The application has a suite of **unit/golden regression tests** for the validator; the latest build still has these tests **PASS**.

Across three consecutive days, the following occurs:

| Source Day (UTC) | Expected source IDs | Distinct captured | Conclusive DQ | Conclusive PASS / FAIL | Notes |
| --- | ---: | ---: | ---: | --- | --- |
| 2026-12-07 | 100 | 100 | 100 | 100 PASS / 0 FAIL | Complete in example |
| 2026-12-08 | 100 | 100 | 100 | 98 PASS / 2 FAIL | Confirmed source errors |
| 2026-12-09 | 100 | **60** | **58** | **58 PASS / 0 FAIL** | 40 never arrived, 2 arrived but inconclusive |

On 2026-12-09 there is also **one delivery retry** for an already received source record; ingestion reports **61 attempts** but only **60 distinct records**. Notably:

```text
CI quality unit/regression tests:                PASS
Streaming consumer heartbeat:                   HEALTHY
Parser fatal errors among captured payloads:    0
Confirmed DQ failures on 09/12:                 0
Observed conclusive pass rate:                 58/58 = 100%

BUT:
Source coverage:                               60/100 = 60%
End-to-end conclusive validation coverage:     58/100 = 58%
Unaccounted for conclusive DQ:                  42 source IDs
  - 40 never captured
  - 2 captured but unready/error
Duplicate delivery attempts:                   1 extra attempt
Final release eligibility:                     INDETERMINATE/BLOCKED
```

If a dashboard only displays **"0 failed records"** and **"100% PASS among evaluated"**, operators may mistakenly assume the pipeline is safe. In reality, the data product still has **42/100 source IDs without a DQ verdict**, although we **must not** conclude that all 42 are invalid source data.

### 1.1. What Questions Can Tests Answer?

A test on a fixture:

```java
// Illustrative form: unit test for a rule.
assertEquals(
    "FAIL",
    evaluateCustomerRequired(null)
);
```

Verifies that **the CUSTOMER_REQUIRED rule handles NULL correctly in the test case**, without automatically verifying whether **40 source messages** on 2026-12-09 were ever received, or whether the producer stopped sending data.

### 1.2. What Can Observability Detect?

Observable production signals:

- Source manifest expects 100, but raw capture is only 60.
- Delivery attempts=61, distinct=60: there is a retry, **not 61 orders**.
- Conclusive DQ=58, meaning **two records arrived but have not finished evaluation**.
- Latest source event, raw ingest, validator completion, sink commit, and publication have different **latencies**.
- Is the FINAL data product being released while sources are still missing or required gates remain inconclusive?

Observability provides **evidence of symptoms and scope**, without automatically knowing whether the root cause lies in the producer, broker, parser, reference service, or checkpoint. Investigation via lineage and telemetry is required.

### 1.3. Do Not Call 0 FAIL Passing Quality

On 2026-12-09:

\[
\text{Observed pass rate}
 =\frac{58}{58}=100\%.
\]

However:

\[
\text{Conclusive DQ coverage}
 =\frac{58}{100}=58\%.
\]

**The two formulas do not contradict each other**: one measures the outcome on the **evaluated portion**, while the other measures **coverage against the expected population**. One must not infer 100% valid sources when only 58% of sources have a conclusion.

## 2. Two Concepts: Testing and Observation

### 2.1. Data Quality Testing

Testing constructs an **assertion** with specific pass/fail conditions, executed within a known **scope** and compared against an **expected outcome**, for example:

- Using a golden snapshot to prove a new Java validator version still catches `customer_id=NULL`.
- Using SQL assertions to prove `order_id` is unique in a finalized batch.
- Using property-based tests to probe negative/NULL/overflow values.
- Using contract tests to verify column types, nullability, and accepted domains.
- Using integration tests to verify that a missing reference source must yield `REFERENCE_NOT_READY`, not automatically PASS.

Outputs are typically **PASS/FAIL/SKIP with reasons**, specific diffs, and artifacts of **a single run**. Tests can run in CI, pre-merge, pre-deploy, on a schedule, or as a gate inside a production pipeline.

**Key takeaway:** Tests do not only run in simulated environments. **Data quality checks in production are affirmative assertions on real data.** They become **input signals for observability** when stored with timestamps, scope, and evidence.

### 2.2. Data Observability

Data observability is the ability to **collect, correlate, explain, and act upon evidence** about the state of data and pipelines during operation:

- Does data **arrive completely**, in the right partitions and on time?
- Is data **late** because of the producer or the validator?
- Have **volume, schema, distribution, null rate, uniqueness, or reference match** changed?
- Which rules **ran, did not run, failed with error, or lack evidence**?
- Which **owner** needs to be contacted, and which **data products/downstream consumers** are affected by the error?
- Is the monitoring system **receiving complete telemetry**, or has the monitor itself stopped working?

Observability encompasses **measurement, timelines, anomaly detection, SLIs/SLOs, alerts, tracing/lineage, and incident response**; it **does not replace** tested business rule logic.

### 2.3. The Relationship Is Not "Tests OR Observability"

```mermaid
flowchart LR
    A["Source/data contract"] --> B["Quality tests: assert expected behavior"]
    A --> C["Production source/pipeline/data"]
    B --> D["Build/release and production check artifacts"]
    C --> E["Signals: source, volume, schema, results, latency"]
    D --> F["Data observability: time series + scopes + lineage"]
    E --> F
    F --> G["Alert / triage / impact / incident"]
    G --> H["New regression fixture or stronger rule"]
    H --> B
```

A mature system **uses tests to define correctness boundaries**, uses **observability to detect when reality drifts outside those boundaries**, and turns real incidents into regression tests to prevent recurrence.

## 3. Direct Comparison by Purpose

| Perspective | Data Quality Testing | Operational Data Observability |
| --- | --- | --- |
| Core question | "Given this input/scope, does the result match expectations?" | "What is currently happening in production, and who is affected?" |
| Inputs | Fixtures, golden snapshots, defined batches or populations | Data events, lineage, source manifests, measurements, logs/metrics/traces |
| Expectations | Business rules, invariants, contracts, reviewed oracles | SLOs, baselines, change detection, heartbeats, freshness/volume bounds |
| Time | At a single run/cutoff | Time series across many runs/windows, with trends and lag |
| Precision | Exact or approved comparator | Multiple levels: exact metrics, approximate signals, sampled probes |
| Detects | Rule violations, mismatches, missing results within scope | Source gaps, drift, pipeline stalls, rising errors, lineage impact |
| Output | PASS/FAIL/NOT_EVALUATED, diff/evidence | SLIs, status, alerts, anomalies, incidents, root-cause hypotheses |
| Actors | Developers, QA, data stewards | Data platform, SRE, data stewards, producer/consumer owners |
| Best for | Preventing known regressions, proving contracts | Detecting unexpected changes, runtime incidents, downstream impact |
| Does not guarantee | That data outside test scope/expected sources arrived | That every business rule is correct, or every anomaly is an error |
| Must retain | Test version, expected/actual, artifacts | Source/metric grain, timestamps, thresholds, lineage, owners |
| Integration | Test results are an observability signal | Incidents can generate new fixtures/tests |

### 3.1. Common False Conclusions

```text
"CI tests PASS"        != "All production records arrived"
"Job SUCCESS"          != "All required rules evaluated"
"Zero detected errors" != "Zero true errors in entire expected source"
"Drift alert fired"    != "Business data is definitely invalid"
"Dashboard has charts" != "Observability can explain failure lineage"
"Rule FAIL"            != "The monitoring system itself is broken"
```

### 3.2. The Same Check Serving Two Roles

Example rule:

```sql
SELECT COUNT(*) AS null_customer_n
FROM orders
WHERE customer_id IS NULL;
```

- In a **CI fixture**, the assertion `null_customer_n=1` on a known golden dataset proves the validator does not miss errors.
- In **production**, measuring by `dataset,partition,as_of,run_id` and comparing against **policy/baseline** produces a time-series signal. If the record count is only 60 instead of 100, `null_customer_n=0` **does not prove completeness**; source completeness and evaluation coverage are required.

Clear naming, grain, and denominators prevent turning the same SQL into **two conflated types of claims**.

## 4. Define Observation Scope Before Setting Thresholds

### 4.1. Identity Axes

A measurement may require:

```text
data_product_id
source_system / topic / table
tenant / country / business_unit
dataset_version / schema_version
partition_date / event-time window
source manifest version
rule and policy version
evaluation_run_id / evaluation_as_of
measurement name + unit + grain
ingested_at / validated_at / observed_at
evidence_ref
```

Counting **orders** is not the same as counting **order_items**, **events**, **delivery attempts**, or **rule findings**. Many noisy alerts arise from comparing two metrics at different grains.

### 4.2. Expected Population Must Be Independent of What Arrived

For example, a manifest has 100 expected IDs. If you only use:

```sql
SELECT COUNT(*) FROM ingested_orders;
```

to set "expected=actual", a completely missing partition **never appears in the table to be checked**. To detect missing sources, you must obtain the **expected population** from a producer manifest, an authoritative source schedule, or a batch completion contract.

**For streams where total events are unknown upfront**, you can track producer heartbeats, sequences/checkpoints, min/max expected partitions, freshness, watermarks, and rate baselines; **do not invent an expected count of 100** when the source makes no such commitment.

### 4.3. Cutoffs and Source States

```text
event_at           -> business event happened
producer_sent_at   -> producer emitted
broker_append_at   -> broker accepted
ingested_at        -> consumer persisted raw
validated_at       -> DQ result persisted
published_at       -> consumers can read output
observed_at        -> monitor collected snapshot
evaluation_as_of   -> declared decision cutoff
```

A DQ result at `evaluation_as_of=01:00` must not use arrivals from 02:00 to **silently rewrite** history. Late events can trigger a new correction/run, but **the SLA violation at the old cutoff remains a historical fact**.

### 4.4. Source Gap, Rule Gap, and Evidence Gap Are Three Distinct Categories

1. **Source gap:** Manifest expects 100, raw capture has 60 ⇒ **40 source IDs** missing.
2. **Rule gap:** Out of 60 captured, 58 have verdicts, 2 are not conclusive ⇒ **2 evaluation gaps**.
3. **Evidence gap:** A verdict is recorded as PASS, but the source/validator artifact cannot be retrieved or the rule version mismatches ⇒ **must not be treated as trusted conclusive**.

Do not sum the source gap and rule gap into **42 "invalid data records"**. They are **42 cases lacking full conclusive DQ**; root cause classification and confidence must remain separate.

## 5. Testing, SLIs, SLOs, SLAs, and Alert Thresholds

### 5.1. Test Assertion

A test assertion has a scope and an outcome:

```text
Test case:  TC-CUSTOMER-NULL
Golden input: customer_id = NULL
Rule version: CUSTOMER_REQUIRED v3
Expected outcome: FAIL
Candidate outcome: FAIL
Regression test result: PASS
```

**A PASS test result here does not mean the record is valid**; it means the validator **correctly identified the error**. If the candidate returns PASS for a NULL record, the regression test must **FAIL**.

### 5.2. Service Level Indicators (SLIs)

An SLI is a measurement of **observed behavior within a specific scope and time window**:

| SLI | Numerator/denominator or measurement | Must define |
| --- | --- | --- |
| `source_capture_coverage` | Distinct captured / authoritative expected | Source identity, snapshot, completed manifest |
| `conclusive_dq_coverage` | Distinct expected records with all required verdicts / expected | Required rule manifest and evidence |
| `correctly_published_pct` | Outputs passing verified gates / expected eligible outputs | Eligibility and true population |
| `freshness_lag` | As-of − timestamp of latest valid data | Event vs ingest vs publish timestamp |
| `delivery_delay_p95` | Percentile of `ingested_at−producer_sent_at` | Sufficient sample, computed on proper attempts/entities |
| `validation_delay_p95` | Percentile of `validated_at−ingested_at` | Conclusive only or including pending, censoring |
| `schema_compatibility_pct` | Compatible messages / expected received messages | Schema version, parser errors |
| `source_duplicate_attempt_rate` | Extra attempts / deliveries | Use attempt grain, do not confuse with business duplicates |
| `confirmed_invalid_rate` | Distinct source records with verified FAIL / conclusive records | Do not use as population defect estimate if biased |

**An SLI measured over "records present" can look great when the source is losing data.** Dashboards should place **source coverage** next to the PASS rate and clearly state sampled/census, expected frame, and cutoff.

### 5.3. Service Level Objectives (SLOs)

**Illustrative policy** example, not a standard threshold for all enterprises:

```yaml
data_product: orders_daily
policy_version: dq-ops-demo-v1
evaluation_scope: source_day_utc
source_manifest_required: FINALIZED
slo:
  source_capture_coverage:
    target: 0.995
    deadline: next_day_01_00_utc
  conclusive_dq_coverage:
    target: 0.995
    deadline: next_day_01_15_utc
  published_data_freshness_minutes:
    max: 30
    applies_during: scheduled_publication_window
required_release_gates:
  - no_missing_critical_source_records
  - all_required_rules_conclusive_or_approved_disposition
  - no_confirmed_critical_rule_failure
  - evidence_verified
```

A **99.5%** SLO does not automatically authorize dropping **0.5% of critical records**: the release gate may require **100% critical source identity coverage**, while the SLO measures overall service reliability. **SLOs and hard gates are two different contracts.**

### 5.4. SLAs Are Commitments with Consequences Beyond Technical Scope

An SLA is usually a service commitment to consumers and may carry contractual consequences. An internal SLO is not automatically an SLA. This lesson does not assume any specific legal commitment for a company; measuring an SLA must be based on actual contracts, cutoffs, calendars, and penalties.

### 5.5. Alert Thresholds Differ from Release Decisions

An alert may fire when `source_coverage < 95%` after an expected time, while the final release gate requires `source_coverage=100%` for critical partitions. **Alerts** target early action; **gates** decide publication eligibility. Do not automatically treat a data product as eligible for final release simply because an alert threshold has not been crossed.

## 6. Evaluation State Must Be Separated from Operational State

### 6.1. Result of a Data Check

```text
PASS                  -> Measured, satisfies rule within scope
FAIL                  -> Measured, violates rule
NOT_EVALUATED         -> Required result not yet produced
EVALUATION_ERROR      -> Engine/IO/parse/rule execution error
REFERENCE_NOT_READY   -> Authoritative reference not ready/finalized
NOT_APPLICABLE        -> Out of scope with evidence and policy
REVIEW_REQUIRED       -> No trustworthy conclusion yet
CONFLICTING_RESULTS   -> Multiple conflicting results for the same key
```

### 6.2. Pipeline State

```text
HEALTHY        -> Worker/control plane operating per health probe
DEGRADED       -> Degraded throughput/capacity/dependency
PAUSED         -> Intentionally stopped receiving or processing
FAILED         -> A component/job reported an error
UNKNOWN        -> Insufficient trustworthy telemetry to evaluate
```

A pipeline can be **HEALTHY** in terms of heartbeat while **data completeness still FAILS**; conversely, the **pipeline may be FAILED** while yesterday's published data remains valid per the old snapshot. **Do not merge these two state axes.**

### 6.3. Decision States for a Data Product

Proposed semantics:

| Decision | When Appropriate? | Allowed for FINAL Publish? |
| --- | --- | --- |
| `ELIGIBLE_AFTER_ALL_GATES` | Expected scope complete, required rules/evidence complete, hard gates PASS | May proceed to approval |
| `BLOCKED_CONFIRMED_QUALITY_FAILURE` | Verified critical FAIL exists | No |
| `INDETERMINATE_MISSING_SOURCE` | Expected source incomplete, cannot prove absence of errors | No |
| `INDETERMINATE_EVALUATION` | Rule errors or pending references remain | No |
| `INDETERMINATE_MONITOR_UNTRUSTED` | Missing telemetry/source manifest/evidence | No |
| `PROVISIONAL_BY_APPROVED_POLICY` | Approved for limited purpose, scope, and recheck | Must not be labeled FINAL |

2026-12-07 in the fixture can pass **data prechecks**, 2026-12-08 has **2 known FAILs**, and 2026-12-09 has **missing sources/inconclusive results**. A monitor must distinguish **"errors observed"** from **"cannot yet tell whether errors exist"**; both may block final release, yet require different actions.

### 6.4. Blind Observability Failures

If the monitor stops collecting at 01:30 while the data pipeline keeps running, the dashboard might preserve **last-known green**. The UI must display **stale telemetry/unknown**, rather than turning stale numbers into "currently healthy":

```text
metric timestamp = 01:30
now              = 03:00
max telemetry age = 5 minutes
-> MONITOR_STALE / UNKNOWN
```

That is why we must **monitor the monitoring**: last-scrape time, probe errors, cardinality budget, collector lag, artifact access, and rule manifest drift.

## 7. Six DATA_QUALITY Dimensions and Production Signals

| Dimension | Common Test Assertions | Additional Observability Signals |
| --- | --- | --- |
| **Completeness** | Required fields present in fixture; batch expected files complete | Missing days/partitions, record counts, NULL rates by segment, source capture coverage |
| **Validity** | Type/domain/regex/format and parser edge cases | Invalid rates, unexpected schema/versions, invalid node types over time |
| **Accuracy** | Values matched against authoritative source, money/unit conversions | Reference version changes, match rates, deltas vs authoritative totals, reference lag |
| **Consistency** | Cross-field/foreign key/sum-reconciliation invariants | Deltas by day/source system, lost joins, cross-product fan-out, dependency freshness |
| **Uniqueness** | No duplicates per business key/grain-correct scope | Duplicate group trends, delivery retry volume, upsert conflicts, source vs transform duplicates |
| **Timeliness** | Event timestamps within fixture SLA | Freshness/lag p95, missing periods, late arrivals, watermark and publication timeliness |

### 7.1. Example of One Rule Not Covering All Dimensions

```sql
SELECT COUNT(*) AS missing_customer_n
FROM delivered_orders
WHERE customer_id IS NULL;
```

If the source only received 60/100 orders, `missing_customer_n=0` may hold **for the 60 captured** without proving completeness of the **100 expected**. Evaluating completeness requires **source manifest coverage**; evaluating accuracy requires authoritative references; evaluating timeliness requires timestamps/cutoffs. **Do not attach a single PASS flag to overall quality.**

### 7.2. An Anomaly Is Not Necessarily an Error

A promotional campaign causes volume to jump 300%, shifts the country mix, and increases average basket size. Observability may raise an anomaly; one cannot conclude the data is wrong if:

- The campaign is recorded in the operational calendar, and the schema remains valid.
- The source manifest is complete, currencies are valid, and totals reconcile.
- The shift appears specifically in the affected segment.

Anomalies should lead to **triage and verification**, not automatically turn into a business FAIL without an approved rule/threshold.

### 7.3. Conversely, Data Can Be Wrong While Volume Stays Flat

A transformation turns `currency=VND` into `USD` across the same 100 orders. A volume SLI of **100/100** will not catch this. You need **validity/accuracy/reference consistency** and potentially currency distribution monitoring. Do not monitor only "freshness + row count".

## 8. Signal Layers of a Useful Observability System

| Layer | Illustrative Signals | Why Needed |
| --- | --- | --- |
| **Source** | Producer manifest/version, files/partitions, watermark, event count | Proves the expected universe |
| **Ingestion** | Broker offsets, durable raw receipts, attempts, dropped/rejected | Detects losses before the evaluator |
| **Structure** | Parse success, schema IDs, field presence, nested shape | Detects schema drift, malformed payloads |
| **Quality** | Rule PASS/FAIL/error, metric units, evidence refs, coverage | Provides verdicts and confidence |
| **Quantitative** | Counts, null rates, distinct keys, distribution/skew, reconciliation | Detects abnormal shifts |
| **Operational** | Worker queues, throughput, CPU/memory, reference and sink health | Explains lag/slow completion |
| **Timeline** | Source event/ingest/validate/publish timestamps | Distinguishes late source from late pipeline |
| **Lineage** | Source→table→data product→consumers | Impact and ownership |
| **Consumption** | Query volume, consumer SLA, stale dashboards, downstream incidents | Prioritizes severity |
| **Self-monitoring** | Collector heartbeat, missing metrics, config/rule inventory | Avoids being "blind" while showing green |

### 8.1. Logs, Metrics, Traces, and Evidence Do Not Replace Each Other

- **Metrics:** suitable for tracking trends and thresholds like `captured_distinct_n`, `dq_fail_n`. Labels must be bounded; do not put raw customer IDs or emails into metric labels.
- **Logs:** record state transitions, reason codes, context. Do not dump sensitive payloads or unbounded logs per record.
- **Traces:** link source append → raw capture → validation → publish, useful for diagnosing latency; require appropriate sampling while still retaining an authoritative audit ledger.
- **Evidence/artifacts:** raw/source versions, rule findings, snapshots/digests/manifests, reconciliation results. This is the audit source that cannot be replaced by aggregate metric numbers alone.

**Metrics lose per-record granularity; artifacts can be lost if retention and permissions are not designed.** Mature systems link them via shared run/scope IDs and allow access-controlled drill-down.

### 8.2. Signal Ownership Assignment

| Error Signal | Suggested First Investigating Owner |
| --- | --- |
| Missing source manifest/file | Producer / source operations |
| Raw capture gap/broker commit | Ingestion / streaming platform |
| Parser/schema mismatch | Data contract / ingestion developer |
| Required rule missing | DQ rule engine / orchestration owner |
| Reference not ready | Reference data steward/service owner |
| Critical business rule FAIL | Data steward / business data owner |
| Evidence sink unresponsive | Storage/data platform |
| Alert stale/collector failure | Observability platform |
| Downstream published stale/partial | Data product owner / release approver |

**Owner assignment must not be guessed solely from symptoms.** For example, "rising DQ lag" could be caused by reference DB timeouts, overloaded queues, or missing events; telemetry is needed to pinpoint the root cause before assigning remediation.

## 9. Architecture Connecting Testing and Observability

### 9.1. Two Streams of Evidence Converging on One Data Product

```mermaid
flowchart TD
    S["Authoritative producer/source manifest"] --> R["Durable raw arrivals and source identities"]
    G["Golden fixtures + approved rules"] --> T["CI/integration/regression tests"]
    T --> C["Candidate build with verified rule versions"]
    C --> V["Production validator and transformation"]
    R --> V
    R --> O["Source coverage / freshness / volume"]
    V --> Q["Rule results + findings + evidence"]
    Q --> O
    P["Pipeline, reference and sink telemetry"] --> O
    O --> M["Time series, SLI/SLO, provenance and lineage"]
    M --> A["Alerts + incident investigation"]
    A --> N["New tests/fixtures and approved rule changes"]
    N --> G
    M --> D["Release gates and data-product owner"]
    Q --> D
```

### 9.2. Which Signal Should Come from Where?

| Signal | Relatively Authoritative Source | Must Reconcile |
| --- | --- | --- |
| Expected source records | Finalized producer manifest, batch/partition commitment | Signature/authority, version, source scope |
| Raw received | Durable raw ledger, broker delivery evidence | Deduplicate attempts and lost messages |
| Rule expected | Approved rule manifest/applicability | Required rules do not vanish on code change |
| Rule actual | Validator result ledger with rule version and evidence | Missing, duplicate, error, and mismatch |
| Reference readiness | Versioned reference snapshot/service state | Finalization timestamp |
| Validator health | Worker heartbeat, queue/latency, process metrics | Does not replace source/DQ metrics |
| Consumer impact | Data product publication/consumer lineage | What was published and who consumed it |
| Alert/incident | Monitoring event store and runbook logs | Whether alert was handled or collector was blind |

### 9.3. Observation Is Not a Copy of Source Data

Metrics typically record `captured_count=60` without proving **which 60 identities those are**. To trace back to sources, a durable ledger or source query containing record IDs/versions is needed. However, putting all sensitive IDs into **metric labels** is unreasonable for security and cardinality. The standard design is **aggregate metrics with bounded labels** + **restricted drill-down/evidence refs**.

### 9.4. Displayed Timestamps Must Have Four Markers

A dashboard tile for `source_coverage` should include:

```text
Metric:             source_capture_coverage
Value:              60.00%
Scope:              orders_daily / 2026-12-09 UTC
Expected frame:     producer manifest v1, FINALIZED
Observed as-of:     2026-12-10 02:00:00Z
Last metric refresh: 2026-12-10 01:59:50Z
Evidence:           restricted:reconciliation/2026-12-09
```

Without scope/cutoff/refresh, a number like `60%` does not tell you whether it is **before the deadline**, **past the deadline**, or **a historical snapshot**.

## 10. PostgreSQL: Source Model, DQ Results, and Telemetry

The SQL section uses **PostgreSQL**, runnable on a sandbox database. This is an **illustrative fixture** demonstrating observation by expected identity; it is not a production source certification suite. Do not execute on real data without authorization, and `restricted:...` refs are illustrative strings only.

### 10.1. Authoritative Daily Manifest Table

```sql
CREATE TABLE dq_mon_source_days (
    dataset_id              TEXT NOT NULL,
    source_day              DATE NOT NULL,
    manifest_version        TEXT NOT NULL,
    manifest_state          TEXT NOT NULL
        CHECK (manifest_state IN (
            'DRAFT','FINALIZED','REVOKED'
        )),
    expected_source_record_n INTEGER NOT NULL
        CHECK (expected_source_record_n >= 0),
    expected_complete_by    TIMESTAMPTZ NOT NULL,
    source_manifest_ref     TEXT NOT NULL,
    PRIMARY KEY (dataset_id, source_day)
);

CREATE TABLE dq_mon_expected_source_ids (
    dataset_id         TEXT NOT NULL,
    source_day         DATE NOT NULL,
    source_record_id   TEXT NOT NULL,
    source_version_id  TEXT NOT NULL,
    expected_ref       TEXT NOT NULL,
    PRIMARY KEY (
        dataset_id, source_day,
        source_record_id, source_version_id
    ),
    FOREIGN KEY (dataset_id,source_day)
        REFERENCES dq_mon_source_days(dataset_id,source_day)
);
```

**Separating the declared count from the identity listing is intentional.** You must check whether `expected_source_record_n` matches the number of IDs in the manifest. However, both numbers can be **wrong together** if the manifest lacks authority; production must verify the **source completeness commitment** independently.

### 10.2. Durable Arrivals Preserving Attempts and Source Versions

```sql
CREATE TABLE dq_mon_raw_deliveries (
    attempt_id        TEXT PRIMARY KEY,
    dataset_id        TEXT NOT NULL,
    source_day        DATE NOT NULL,
    source_record_id  TEXT NOT NULL,
    source_version_id TEXT NOT NULL,
    raw_durable       BOOLEAN NOT NULL,
    raw_evidence_ref  TEXT NOT NULL,
    ingested_at       TIMESTAMPTZ NOT NULL
);
```

At the **attempt grain**, a source record may be delivered multiple times upon retry. Do not put a UNIQUE constraint on `(dataset,day,source_record_id,version)` in the **attempts** table because the audit trail must be preserved. A settled/raw entity table can use a unique logical key + idempotency/content-conflict policy.

**Do not use an FK from raw deliveries to expected IDs to block anything outside the manifest**: you still need to see **unexpected source identities** to investigate producers sending to the wrong day/tenant/snapshot.

### 10.3. Rule Manifest and Evaluation Runs

```sql
CREATE TABLE dq_mon_expected_rules (
    dataset_id       TEXT NOT NULL,
    rule_id          TEXT NOT NULL,
    rule_version     TEXT NOT NULL,
    required         BOOLEAN NOT NULL,
    applies_to       TEXT NOT NULL,
    evaluation_mode  TEXT NOT NULL
        CHECK (evaluation_mode IN (
            'FULL_CENSUS','SAMPLE','WINDOW'
        )),
    PRIMARY KEY (dataset_id,rule_id)
);

CREATE TABLE dq_mon_eval_runs (
    run_id           TEXT PRIMARY KEY,
    dataset_id       TEXT NOT NULL,
    source_day       DATE NOT NULL,
    rule_bundle      TEXT NOT NULL,
    run_state        TEXT NOT NULL
        CHECK (run_state IN (
            'CREATED','RUNNING','PARTIAL',
            'FINISHED','FAILED'
        )),
    evaluation_as_of TIMESTAMPTZ NOT NULL,
    FOREIGN KEY (dataset_id,source_day)
        REFERENCES dq_mon_source_days(dataset_id,source_day),
    UNIQUE (run_id,dataset_id,source_day)
);
```

The example has **two required FULL_CENSUS rules** across all records:

- `AMOUNT_NONNEGATIVE`: amount in minor units is non-negative.
- `CUSTOMER_REFERENCE_EXISTS`: customer reference exists in a finalized snapshot; may return `REFERENCE_NOT_READY` if the authoritative source is not ready.

A record is completely evaluated only when **both rules are conclusive PASS/FAIL** with valid evidence. This lesson does not assume two rules represent all six dimensions: additional rules and dataset-level gates are checked in a real system.

### 10.4. Per-Rule Results by Run and Source Key

```sql
CREATE TABLE dq_mon_rule_results (
    result_id         TEXT PRIMARY KEY,
    run_id            TEXT NOT NULL
        REFERENCES dq_mon_eval_runs(run_id),
    source_record_id  TEXT NOT NULL,
    source_version_id TEXT NOT NULL,
    rule_id           TEXT NOT NULL,
    rule_version      TEXT NOT NULL,
    outcome           TEXT NOT NULL
        CHECK (outcome IN (
            'PASS','FAIL','EVALUATION_ERROR',
            'REFERENCE_NOT_READY','REVIEW_REQUIRED',
            'NOT_APPLICABLE'
        )),
    reason_code       TEXT,
    evidence_ref      TEXT,
    evaluated_at      TIMESTAMPTZ NOT NULL,
    CHECK (
        outcome NOT IN ('PASS','FAIL')
        OR NULLIF(BTRIM(evidence_ref),'') IS NOT NULL
    )
);
```

**Why `result_id` instead of UNIQUE(run,record,rule)?** We want to **observe duplicate result emissions/conflicts** in the results/attempts layer. Comparison views will group actuals by logical key and report if `>1`. Final settled-result storage can enforce UNIQUE alongside compare-on-conflict while still keeping attempts separate.

### 10.5. Telemetry Separate from DQ Verdicts

```sql
CREATE TABLE dq_mon_telemetry (
    sample_id              TEXT PRIMARY KEY,
    dataset_id             TEXT NOT NULL,
    source_day             DATE NOT NULL,
    sampled_at             TIMESTAMPTZ NOT NULL,
    worker_heartbeat_at    TIMESTAMPTZ,
    collector_heartbeat_at TIMESTAMPTZ,
    latest_raw_ingest_at   TIMESTAMPTZ,
    latest_dq_result_at    TIMESTAMPTZ,
    queue_depth_records    INTEGER NOT NULL
        CHECK (queue_depth_records >= 0),
    reference_service_state TEXT NOT NULL,
    evidence_sink_state    TEXT NOT NULL,
    telemetry_source_ref   TEXT NOT NULL
);
```

In production, telemetry is collected by an **independent** collector at multiple points with retention; this table only holds **one snapshot** to illustrate that **worker heartbeats do not substitute for source completeness**.

### 10.6. Snapshot vs. Time-Series Concepts

`dq_mon_telemetry` across multiple `sampled_at` timestamps forms a measurement series; each row is an **observation sample**, not full raw evidence. `dq_mon_rule_results` stores results by **run,source,rule**; results from runs with different references/cutoffs cannot be merged and called a single quality score.

## 11. PostgreSQL: Three-Day Fixture with Source Gap and DQ Gap

In this fixture, 2026-12-09 has **61 delivery attempts** but only 60 source IDs; 2026-12-08 has **2 verified FAILs**, and 2026-12-09 has **2 inconclusive records**. All numbers are completely synthetic for practice.

### 11.1. Creating Three Expected Manifests

```sql
INSERT INTO dq_mon_source_days (
    dataset_id,source_day,manifest_version,
    manifest_state,expected_source_record_n,
    expected_complete_by,source_manifest_ref
) VALUES
(
    'orders_daily',DATE '2026-12-07','source-v1',
    'FINALIZED',100,
    TIMESTAMPTZ '2026-12-08 01:00:00+00',
    'restricted:source-manifest/orders/2026-12-07/v1'
),
(
    'orders_daily',DATE '2026-12-08','source-v1',
    'FINALIZED',100,
    TIMESTAMPTZ '2026-12-09 01:00:00+00',
    'restricted:source-manifest/orders/2026-12-08/v1'
),
(
    'orders_daily',DATE '2026-12-09','source-v1',
    'FINALIZED',100,
    TIMESTAMPTZ '2026-12-10 01:00:00+00',
    'restricted:source-manifest/orders/2026-12-09/v1'
);
```

**Critical assumption:** The producer truly finalized a list of 100 IDs for each day. For streams without a producer manifest or reliable batch schedule, you cannot default expected=100; use another authoritative expectation source or the state `SOURCE_FRAME_UNKNOWN`.

### 11.2. Expected IDs List Independent of Raw Arrivals

```sql
INSERT INTO dq_mon_expected_source_ids (
    dataset_id,source_day,
    source_record_id,source_version_id,expected_ref
)
SELECT
    d.dataset_id,
    d.source_day,
    'O-' || to_char(d.source_day,'YYYYMMDD')
        || '-' || lpad(g.i::text,3,'0'),
    'V1',
    'restricted:expected/'
        || to_char(d.source_day,'YYYYMMDD')
        || '/' || lpad(g.i::text,3,'0')
FROM dq_mon_source_days AS d
CROSS JOIN generate_series(1,100) AS g(i)
WHERE d.dataset_id='orders_daily';
```

Expected identities on 2026-12-09 are:

```text
O-20261209-001
O-20261209-002
...
O-20261209-100
```

This is a **synthetic identity frame**; when working with real sources, check producer namespaces, keys/versions, duplicate business IDs, idempotency, and manifest trust, rather than merely generating sequences 1..100 inside the DQ system.

### 11.3. Raw Deliveries: 100, 100, 60 and One Retry

```sql
INSERT INTO dq_mon_raw_deliveries (
    attempt_id,dataset_id,source_day,
    source_record_id,source_version_id,
    raw_durable,raw_evidence_ref,ingested_at
)
SELECT
    'A1-' || e.source_record_id,
    e.dataset_id,
    e.source_day,
    e.source_record_id,
    e.source_version_id,
    TRUE,
    'restricted:raw/' || e.source_record_id || '/V1',
    ((e.source_day + 1)::timestamp AT TIME ZONE 'UTC')
        + INTERVAL '5 minutes'
FROM dq_mon_expected_source_ids AS e
WHERE e.dataset_id='orders_daily'
  AND (
      e.source_day < DATE '2026-12-09'
      OR RIGHT(e.source_record_id,3)::integer <= 60
  );

-- Second delivery attempt for the exact same source version.
INSERT INTO dq_mon_raw_deliveries (
    attempt_id,dataset_id,source_day,
    source_record_id,source_version_id,
    raw_durable,raw_evidence_ref,ingested_at
)
VALUES (
    'A2-O-20261209-042',
    'orders_daily',DATE '2026-12-09',
    'O-20261209-042','V1',TRUE,
    'restricted:raw/O-20261209-042/V1',
    TIMESTAMPTZ '2026-12-10 00:06:00+00'
);
```

2026-12-09 still has **60 distinct source IDs**, despite the additional delivery attempt. Both attempt rows for `042` have the same `source_record_id,source_version_id`; if payloads/fingerprints differ despite identical keys, report a **source content conflict**, rather than calling it an idempotent retry.

### 11.4. Creating Two Required Rules

```sql
INSERT INTO dq_mon_expected_rules (
    dataset_id,rule_id,rule_version,
    required,applies_to,evaluation_mode
) VALUES
(
    'orders_daily','AMOUNT_NONNEGATIVE','1.0.0',
    TRUE,'ALL_RECORDS','FULL_CENSUS'
),
(
    'orders_daily','CUSTOMER_REFERENCE_EXISTS','1.0.0',
    TRUE,'ALL_RECORDS','FULL_CENSUS'
);

INSERT INTO dq_mon_eval_runs (
    run_id,dataset_id,source_day,
    rule_bundle,run_state,evaluation_as_of
)
SELECT
    'R-' || to_char(source_day,'YYYYMMDD'),
    dataset_id,source_day,'rules-v1',
    CASE WHEN source_day=DATE '2026-12-09'
        THEN 'PARTIAL' ELSE 'FINISHED'
    END,
    ((source_day + 1)::timestamp AT TIME ZONE 'UTC')
        + INTERVAL '2 hours'
FROM dq_mon_source_days
WHERE dataset_id='orders_daily';
```

### 11.5. DQ Results: Confirmed Failures and Two Inconclusive States

Create one result for each `(run,distinct captured source,required rule)`. In the fixture, 2026-12-08 has two FAILs, while 2026-12-09 has two non-conclusive outcomes:

```sql
WITH distinct_captured AS (
    SELECT DISTINCT
        dataset_id,source_day,
        source_record_id,source_version_id
    FROM dq_mon_raw_deliveries
    WHERE raw_durable
),
candidate_pairs AS (
    SELECT
        r.run_id,c.source_day,
        c.source_record_id,c.source_version_id,
        q.rule_id,q.rule_version
    FROM distinct_captured AS c
    JOIN dq_mon_eval_runs AS r
      ON r.dataset_id=c.dataset_id
     AND r.source_day=c.source_day
    JOIN dq_mon_expected_rules AS q
      ON q.dataset_id=c.dataset_id
     AND q.required
     AND q.applies_to='ALL_RECORDS'
     AND q.evaluation_mode='FULL_CENSUS'
),
decided AS (
    SELECT
        p.*,
        CASE
            WHEN source_day=DATE '2026-12-08'
             AND RIGHT(source_record_id,3)='013'
             AND rule_id='AMOUNT_NONNEGATIVE'
                THEN 'FAIL'
            WHEN source_day=DATE '2026-12-08'
             AND RIGHT(source_record_id,3)='014'
             AND rule_id='CUSTOMER_REFERENCE_EXISTS'
                THEN 'FAIL'
            WHEN source_day=DATE '2026-12-09'
             AND RIGHT(source_record_id,3)='059'
             AND rule_id='CUSTOMER_REFERENCE_EXISTS'
                THEN 'EVALUATION_ERROR'
            WHEN source_day=DATE '2026-12-09'
             AND RIGHT(source_record_id,3)='060'
             AND rule_id='CUSTOMER_REFERENCE_EXISTS'
                THEN 'REFERENCE_NOT_READY'
            ELSE 'PASS'
        END AS outcome
    FROM candidate_pairs AS p
)
INSERT INTO dq_mon_rule_results (
    result_id,run_id,
    source_record_id,source_version_id,
    rule_id,rule_version,outcome,
    reason_code,evidence_ref,evaluated_at
)
SELECT
    'RES-' || run_id || '-' || source_record_id
        || '-' || rule_id,
    run_id,source_record_id,source_version_id,
    rule_id,rule_version,outcome,
    CASE outcome
        WHEN 'FAIL' THEN
            CASE rule_id
                WHEN 'AMOUNT_NONNEGATIVE'
                    THEN 'NEGATIVE_AMOUNT'
                ELSE 'CUSTOMER_REF_UNKNOWN'
            END
        WHEN 'EVALUATION_ERROR'
            THEN 'REFERENCE_LOOKUP_TIMEOUT'
        WHEN 'REFERENCE_NOT_READY'
            THEN 'REFERENCE_SNAPSHOT_UNFINALIZED'
        ELSE NULL
    END,
    'restricted:dq/' || run_id
        || '/' || source_record_id || '/' || rule_id,
    ((source_day + 1)::timestamp AT TIME ZONE 'UTC')
        + INTERVAL '10 minutes'
FROM decided;
```

In reality, `actual` must be produced by an engine running **independently** over raw/source/reference; you cannot trust a statement that generates `PASS` by default like the fixture. This code only constructs synthetic results to practice monitoring; it does **not** prove all six DQ dimensions were actually verified.

**Expected after INSERT:**

| Day | Expected rule pairs | Actual rule results | Conclusive pair results | FAIL pairs | Non-conclusive pair results |
| --- | ---: | ---: | ---: | ---: | ---: |
| 12/07 | 200 | 200 | 200 | 0 | 0 |
| 12/08 | 200 | 200 | 200 | 2 | 0 |
| 12/09 | 200 | 120 | **118** | 0 | **2** |

On 2026-12-09, **80 expected rule pairs are completely missing** because 40 records were not captured (2 rules per record); 2 pairs have non-conclusive results. In total, **82/200 required pairs lack a PASS/FAIL verdict**, while at the record grain only **42/100 source IDs are not fully validated**. Do not add two numbers of different grains.

### 11.6. Healthy Heartbeat Telemetry While Data Is Incomplete

```sql
INSERT INTO dq_mon_telemetry (
    sample_id,dataset_id,source_day,sampled_at,
    worker_heartbeat_at,collector_heartbeat_at,
    latest_raw_ingest_at,latest_dq_result_at,
    queue_depth_records,reference_service_state,
    evidence_sink_state,telemetry_source_ref
)
SELECT
    'S-' || to_char(d.source_day,'YYYYMMDD'),
    d.dataset_id,d.source_day,
    ((d.source_day + 1)::timestamp AT TIME ZONE 'UTC')
        + INTERVAL '2 hours',
    ((d.source_day + 1)::timestamp AT TIME ZONE 'UTC')
        + INTERVAL '1 hour 59 minutes 40 seconds',
    ((d.source_day + 1)::timestamp AT TIME ZONE 'UTC')
        + INTERVAL '1 hour 59 minutes 50 seconds',
    ((d.source_day + 1)::timestamp AT TIME ZONE 'UTC')
        + INTERVAL '5 minutes',
    ((d.source_day + 1)::timestamp AT TIME ZONE 'UTC')
        + INTERVAL '10 minutes',
    CASE WHEN d.source_day=DATE '2026-12-09'
        THEN 2 ELSE 0 END,
    CASE WHEN d.source_day=DATE '2026-12-09'
        THEN 'DEGRADED' ELSE 'HEALTHY' END,
    'HEALTHY',
    'restricted:telemetry/' || to_char(d.source_day,'YYYYMMDD')
FROM dq_mon_source_days AS d
WHERE d.dataset_id='orders_daily';
```

On 2026-12-09, the monitor samples at **02:00 UTC**; worker heartbeat is 20 seconds old, collector heartbeat is 10 seconds old (**both fresh under an assumed 60-second max age**), queue depth is 2 records, and the reference service is DEGRADED. However, the **40 unarrived source IDs** are not reflected in `queue_depth=2`. Looking only at CPU/heartbeat/queue depth can cause operators to miss an upstream source gap.

### 11.7. What Cannot Be Known from the Fixture

These tables lack a **signed producer send log, broker offset ledger, authoritative raw SHA-256, reference bytes, Kafka source pipeline checkpoints, or deployment approvals**. Thus conclusions hold only under the **assumption that the manifest and result metadata are trustworthy**. Do not treat them as production-grade certification or recommend auto-publishing.

## 12. PostgreSQL: Calculating Source Coverage and Detecting Duplicate Deliveries

### 12.1. Counting Delivery Attempts Separately from Distinct Source Versions

```sql
SELECT
    dataset_id,source_day,
    COUNT(*) AS delivery_attempt_n,
    COUNT(DISTINCT (
        source_record_id,source_version_id
    )) AS distinct_source_version_n,
    COUNT(*) -
        COUNT(DISTINCT (
            source_record_id,source_version_id
        )) AS extra_attempt_n
FROM dq_mon_raw_deliveries
WHERE dataset_id='orders_daily'
  AND raw_durable
GROUP BY dataset_id,source_day
ORDER BY source_day;
```

**Expected:**

| Source day | Delivery attempts | Distinct source versions | Extra attempts |
| --- | ---: | ---: | ---: |
| 12/07 | 100 | 100 | 0 |
| 12/08 | 100 | 100 | 0 |
| 12/09 | **61** | **60** | **1** |

`extra_attempt_n=1` **does not mean a source order was duplicated in business logic**. It only states there are more delivery attempts than distinct stored logical source identities. Payload fingerprints/versions must be checked to determine whether it is an identical retry or a conflicting record.

### 12.2. Manifest Expected→Raw: Finding Each Unarrived Source

```sql
SELECT
    e.dataset_id,e.source_day,
    e.source_record_id,e.source_version_id,
    e.expected_ref
FROM dq_mon_expected_source_ids AS e
LEFT JOIN (
    SELECT DISTINCT
        dataset_id,source_day,
        source_record_id,source_version_id
    FROM dq_mon_raw_deliveries
    WHERE raw_durable
) AS a
  ON a.dataset_id=e.dataset_id
 AND a.source_day=e.source_day
 AND a.source_record_id=e.source_record_id
 AND a.source_version_id=e.source_version_id
WHERE e.dataset_id='orders_daily'
  AND e.source_day=DATE '2026-12-09'
  AND a.source_record_id IS NULL
ORDER BY e.source_record_id;
```

**Expected:** **40 rows**, from `O-20261209-061` through `O-20261209-100`. These are **missing source deliveries at cutoff**, not source data confirmed to be invalid.

### 12.3. Raw→Manifest: Finding Unexpected Deliveries

```sql
SELECT
    a.dataset_id,a.source_day,
    a.source_record_id,a.source_version_id,
    COUNT(*) AS attempt_n
FROM dq_mon_raw_deliveries AS a
LEFT JOIN dq_mon_expected_source_ids AS e
  ON e.dataset_id=a.dataset_id
 AND e.source_day=a.source_day
 AND e.source_record_id=a.source_record_id
 AND e.source_version_id=a.source_version_id
WHERE a.dataset_id='orders_daily'
  AND a.raw_durable
  AND e.source_record_id IS NULL
GROUP BY
    a.dataset_id,a.source_day,
    a.source_record_id,a.source_version_id
ORDER BY a.source_day,a.source_record_id;
```

**Expected:** zero rows. If an unexpected record `O-20261209-101` arrives, investigate the **producer manifest/scope/version**, rather than adding the raw record into the expected denominator and declaring source coverage met.

### 12.4. Reconciling Declared Count Against the ID List

```sql
SELECT
    d.dataset_id,d.source_day,
    d.expected_source_record_n AS declared_n,
    COUNT(e.source_record_id) AS listed_n
FROM dq_mon_source_days AS d
LEFT JOIN dq_mon_expected_source_ids AS e
  ON e.dataset_id=d.dataset_id
 AND e.source_day=d.source_day
WHERE d.dataset_id='orders_daily'
GROUP BY
    d.dataset_id,d.source_day,
    d.expected_source_record_n
HAVING d.expected_source_record_n
    <> COUNT(e.source_record_id);
```

**Expected:** 0 rows in the fixture. **Limitation:** If the producer emitted an incomplete day and the system generated the expected manifest from received raw records, both would be missing equally; the query would still "match". A trustworthy conclusion requires a **manifest approved independently** of ingestion.

### 12.5. Duplicate Logical Keys in Deliveries

```sql
SELECT
    source_day,source_record_id,source_version_id,
    COUNT(*) AS attempt_count,
    ARRAY_AGG(attempt_id ORDER BY attempt_id)
        AS attempts,
    COUNT(DISTINCT raw_evidence_ref)
        AS distinct_raw_refs
FROM dq_mon_raw_deliveries
WHERE dataset_id='orders_daily'
GROUP BY source_day,source_record_id,source_version_id
HAVING COUNT(*) > 1
ORDER BY source_day,source_record_id;
```

**Expected:** `O-20261209-042` with attempts `A1`, `A2` and the same raw ref. **Identical ref text does not prove identical bytes**: production must compare immutable raw object versions, digests/canonical representations, and source authority. If payloads differ, open a **source/version integrity incident**.

## 13. PostgreSQL: Checking Full Required-Rule Coverage from Expected Manifest

### 13.1. Rolling Up Actuals to Preserve Duplicate Result Signals

```sql
CREATE VIEW dq_mon_rule_actual_rollup AS
SELECT
    run_id,source_record_id,source_version_id,rule_id,
    COUNT(*) AS emission_n,
    COUNT(DISTINCT rule_version) AS rule_version_n,
    COUNT(DISTINCT outcome) AS outcome_n,
    MIN(rule_version) AS min_rule_version,
    MAX(rule_version) AS max_rule_version,
    MIN(outcome) AS min_outcome,
    MAX(outcome) AS max_outcome,
    BOOL_AND(
        NULLIF(BTRIM(evidence_ref),'') IS NOT NULL
    ) AS all_have_evidence_refs
FROM dq_mon_rule_results
GROUP BY
    run_id,source_record_id,source_version_id,rule_id;
```

If the same record–rule has two emissions, we **do not arbitrarily pick one row** or rely on `MIN(outcome)` as the conclusion. `emission_n>1` signals **duplicate/conflicting results** that must be handled per idempotency policy.

### 13.2. Expected Source×Required Rule View, LEFT JOIN Actual

```sql
CREATE VIEW dq_mon_expected_pair_audit AS
SELECT
    t.dataset_id,t.source_day,t.run_id,
    e.source_record_id,e.source_version_id,
    q.rule_id,q.rule_version AS expected_rule_version,
    a.emission_n,
    a.min_rule_version,
    a.min_outcome AS actual_outcome,
    a.all_have_evidence_refs,
    CASE
        WHEN a.rule_id IS NULL
            THEN 'NOT_EVALUATED'
        WHEN a.emission_n <> 1
            THEN 'DUPLICATE_OR_CONFLICTING_RESULTS'
        WHEN a.min_rule_version IS DISTINCT FROM
             q.rule_version
            THEN 'RULE_VERSION_MISMATCH'
        WHEN a.min_outcome IN ('PASS','FAIL')
         AND NOT COALESCE(
             a.all_have_evidence_refs,FALSE
         )
            THEN 'INCOMPLETE_EVIDENCE'
        WHEN a.min_outcome IN ('PASS','FAIL')
            THEN a.min_outcome
        WHEN a.min_outcome IN (
            'EVALUATION_ERROR','REFERENCE_NOT_READY',
            'REVIEW_REQUIRED'
        ) THEN a.min_outcome
        WHEN a.min_outcome='NOT_APPLICABLE'
            THEN 'N_A_NEEDS_APPLICABILITY_EVIDENCE'
        ELSE 'INDETERMINATE'
    END AS audited_outcome
FROM dq_mon_eval_runs AS t
JOIN dq_mon_expected_source_ids AS e
  ON e.dataset_id=t.dataset_id
 AND e.source_day=t.source_day
JOIN dq_mon_expected_rules AS q
  ON q.dataset_id=t.dataset_id
 AND q.required
 AND q.applies_to='ALL_RECORDS'
 AND q.evaluation_mode='FULL_CENSUS'
LEFT JOIN dq_mon_rule_actual_rollup AS a
  ON a.run_id=t.run_id
 AND a.source_record_id=e.source_record_id
 AND a.source_version_id=e.source_version_id
 AND a.rule_id=q.rule_id;
```

**Limitation:** The view intentionally covers only the fixture's **two FULL_CENSUS/ALL_RECORDS rules**. Window/group rules, conditional applicability, sampling, or dataset-level reconciliations require expected manifests at their own scope/metric grain. A present `evidence_ref` still **does not prove artifact bytes were verified**; a real release gate must verify integrity and access permissions.

### 13.3. Checking the 200 Expected Pairs on 2026-12-09

```sql
SELECT
    source_day,audited_outcome,
    COUNT(*) AS expected_pair_n
FROM dq_mon_expected_pair_audit
WHERE dataset_id='orders_daily'
GROUP BY source_day,audited_outcome
ORDER BY source_day,audited_outcome;
```

**Expected:**

| Day | Audited pair state | Pair count |
| --- | --- | ---: |
| 12/07 | PASS | 200 |
| 12/08 | PASS | 198 |
| 12/08 | FAIL | 2 |
| 12/09 | PASS | **118** |
| 12/09 | EVALUATION_ERROR | 1 |
| 12/09 | REFERENCE_NOT_READY | 1 |
| 12/09 | NOT_EVALUATED | **80** |

The **80 NOT_EVALUATED pairs** result from **40 unreceived source IDs** times two required rules. If a rule execution were skipped on an already captured record, it would show up with the same `NOT_EVALUATED` state but a different root cause; it must be joined with raw capture to classify.

### 13.4. Listing "Check Debt" Still Non-Conclusive

```sql
SELECT
    source_record_id,
    source_version_id,
    rule_id,
    audited_outcome
FROM dq_mon_expected_pair_audit
WHERE dataset_id='orders_daily'
  AND source_day=DATE '2026-12-09'
  AND audited_outcome NOT IN ('PASS','FAIL')
ORDER BY source_record_id,rule_id;
```

**Expected:** **82 rows**. Two rows have non-conclusive results at `O-20261209-059` and `060` for `CUSTOMER_REFERENCE_EXISTS`; 80 rows lack results for source IDs 061–100. Do not treat 82 as "82 broken records": the grain here is **record–rule pairs**.

### 13.5. Finding Actual Rule Outputs Outside the Expected Matrix

```sql
SELECT
    a.run_id,a.source_record_id,
    a.source_version_id,a.rule_id,a.emission_n
FROM dq_mon_rule_actual_rollup AS a
LEFT JOIN dq_mon_expected_pair_audit AS e
  ON e.run_id=a.run_id
 AND e.source_record_id=a.source_record_id
 AND e.source_version_id=a.source_version_id
 AND e.rule_id=a.rule_id
WHERE a.run_id='R-20261209'
  AND e.rule_id IS NULL;
```

**Expected:** 0 rows in the fixture. If the engine emits a rule outside the manifest or a source not belonging to that day, the query must detect **unexpected results**. Optional diagnostics require a separate manifest/allowlist rather than silent removal.

## 14. PostgreSQL: Aggregating at Record Grain Without Taking PASS Rate on Incomplete Samples

### 14.1. Full Record-Level View and Raw Capture Relationship

```sql
CREATE VIEW dq_mon_record_audit AS
WITH per_record AS (
    SELECT
        dataset_id,source_day,run_id,
        source_record_id,source_version_id,
        COUNT(*) AS expected_rule_n,
        COUNT(*) FILTER (
            WHERE audited_outcome IN ('PASS','FAIL')
        ) AS conclusive_rule_n,
        BOOL_AND(
            audited_outcome IN ('PASS','FAIL')
        ) AS fully_conclusive,
        BOOL_OR(
            audited_outcome='FAIL'
        ) AS has_confirmed_fail
    FROM dq_mon_expected_pair_audit
    GROUP BY
        dataset_id,source_day,run_id,
        source_record_id,source_version_id
),
captured AS (
    SELECT DISTINCT
        dataset_id,source_day,
        source_record_id,source_version_id
    FROM dq_mon_raw_deliveries
    WHERE raw_durable
)
SELECT
    p.*,
    (c.source_record_id IS NOT NULL) AS captured,
    CASE
        WHEN c.source_record_id IS NULL
            THEN 'MISSING_SOURCE'
        WHEN NOT p.fully_conclusive
            THEN 'PENDING_OR_ERROR'
        WHEN p.has_confirmed_fail
            THEN 'COMPLETE_FAIL'
        ELSE 'COMPLETE_PASS'
    END AS record_state
FROM per_record AS p
LEFT JOIN captured AS c
  ON c.dataset_id=p.dataset_id
 AND c.source_day=p.source_day
 AND c.source_record_id=p.source_record_id
 AND c.source_version_id=p.source_version_id;
```

**Note on precedence:** A record that is not yet conclusive but already has one FAIL rule is tagged `PENDING_OR_ERROR` in this illustrative view (not PASS). In a release gate, a **confirmed critical FAIL can still BLOCK immediately** while pending obligations remain. Production should store **two independent flags** `has_confirmed_fail` and `fully_conclusive` rather than a single combined state.

### 14.2. Daily Aggregation

```sql
SELECT
    source_day,
    COUNT(*) AS expected_source_n,
    COUNT(*) FILTER (WHERE captured)
        AS captured_source_n,
    COUNT(*) FILTER (
        WHERE captured AND fully_conclusive
    ) AS fully_validated_source_n,
    COUNT(*) FILTER (
        WHERE fully_conclusive AND NOT has_confirmed_fail
    ) AS complete_pass_source_n,
    COUNT(*) FILTER (
        WHERE has_confirmed_fail
    ) AS confirmed_fail_source_n,
    COUNT(*) FILTER (
        WHERE NOT captured
    ) AS missing_source_n,
    COUNT(*) FILTER (
        WHERE captured AND NOT fully_conclusive
    ) AS captured_pending_n,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE captured)
          / NULLIF(COUNT(*),0),2
    ) AS capture_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE captured AND fully_conclusive
        ) / NULLIF(COUNT(*),0),2
    ) AS conclusive_dq_pct
FROM dq_mon_record_audit
WHERE dataset_id='orders_daily'
GROUP BY source_day
ORDER BY source_day;
```

**Expected:**

| Day | Expected | Captured | Fully DQ | Complete PASS | Confirmed FAIL | Missing source | Captured pending |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 12/07 | 100 | 100 | 100 | 100 | 0 | 0 | 0 |
| 12/08 | 100 | 100 | 100 | 98 | 2 | 0 | 0 |
| 12/09 | 100 | 60 | **58** | **58** | 0 | **40** | **2** |

On 2026-12-09, `capture_pct=60%`, `conclusive_dq_pct=58%`. These numbers can be computed automatically given a **correct** expected manifest. Production must add **source manifest state rules, rule version/evidence verification, unexpected results, and publication gating**.

### 14.3. A Misleading 100% Ratio

```sql
SELECT
    source_day,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE fully_conclusive
              AND NOT has_confirmed_fail
        ) / NULLIF(
            COUNT(*) FILTER (WHERE fully_conclusive),0
        ),2
    ) AS pass_rate_among_conclusive
FROM dq_mon_record_audit
WHERE dataset_id='orders_daily'
GROUP BY source_day
ORDER BY source_day;
```

**Expected:** 12/07 **100%**, 12/08 **98%**, 12/09 **100%**. Yet on 12/09 only **58/100** expected source records have a conclusive verdict. The PASS rate on the **evaluated portion** is not the business validity rate of the **entire population** if unevaluated records may be biased.

### 14.4. Do Not Turn Reference Errors into Source Errors

Two outcomes on 2026-12-09:

```text
O-20261209-059 CUSTOMER_REFERENCE_EXISTS:
  EVALUATION_ERROR / REFERENCE_LOOKUP_TIMEOUT

O-20261209-060 CUSTOMER_REFERENCE_EXISTS:
  REFERENCE_NOT_READY / REFERENCE_SNAPSHOT_UNFINALIZED
```

These are **inconclusive states**, not `FAIL` of source data. Alerts and runbooks must route to reference/validation service owners. When the reference recovers, you must **re-evaluate with the same source version and approved reference as-of**, recording a new result/run per policy; do not automatically flip to PASS.

## 15. PostgreSQL: Evaluating Freshness and Telemetry Health

### 15.1. Fresh Worker Heartbeat Does Not Prove Sufficient Data

```sql
SELECT
    source_day,sampled_at,
    worker_heartbeat_at,collector_heartbeat_at,
    queue_depth_records,reference_service_state,
    ROUND(
        EXTRACT(
            EPOCH FROM sampled_at-worker_heartbeat_at
        )::numeric,0
    ) AS worker_heartbeat_age_s,
    ROUND(
        EXTRACT(
            EPOCH FROM sampled_at-collector_heartbeat_at
        )::numeric,0
    ) AS collector_heartbeat_age_s,
    CASE
        WHEN worker_heartbeat_at IS NULL
          OR sampled_at-worker_heartbeat_at
             > INTERVAL '60 seconds'
            THEN 'WORKER_HEARTBEAT_STALE'
        ELSE 'WORKER_HEARTBEAT_FRESH'
    END AS worker_health_signal
FROM dq_mon_telemetry
WHERE dataset_id='orders_daily'
ORDER BY source_day;
```

**Expected:** all three days have worker heartbeat age=**20 seconds**, collector heartbeat age=**10 seconds**; health signal **WORKER_HEARTBEAT_FRESH**. 2026-12-09 is still missing 40 source IDs and has 2 inconclusive records. **Health probes indicate the worker is alive**, not that the data product is complete and valid.

**Limitation:** In production, `sampled_at`/`heartbeat_at` require clock synchronization and tolerance bounds. If a heartbeat timestamp is **in the future** relative to the sample, do not treat it as "very fresh"; detect clock skew/instrumentation errors. The simple query above does not yet catch future timestamps.

### 15.2. Raw Ingest Lag Differs from DQ Lag

```sql
SELECT
    source_day,
    sampled_at,
    latest_raw_ingest_at,
    latest_dq_result_at,
    ROUND(
        EXTRACT(
            EPOCH FROM sampled_at-latest_raw_ingest_at
        )::numeric / 60.0,2
    ) AS minutes_since_latest_raw_ingest,
    ROUND(
        EXTRACT(
            EPOCH FROM sampled_at-latest_dq_result_at
        )::numeric / 60.0,2
    ) AS minutes_since_latest_dq_result
FROM dq_mon_telemetry
WHERE dataset_id='orders_daily'
ORDER BY source_day;
```

**Expected:** across all three days, `minutes_since_latest_raw_ingest=115` and `minutes_since_latest_dq_result=110` because telemetry was sampled at 02:00 UTC, raw arrived at 00:05, and the evaluator finished at 00:10.

**However, do not automatically conclude 115 minutes is a freshness SLA failure.** This is **daily batch** data; once the day closes, new events are not expected every 5 minutes. You must use `expected_complete_by=01:00`, the source manifest, the event-time schedule, and the finished state. For a continuous stream, freshness SLOs are based on minimum cadence and appropriate event-time watermarks.

### 15.3. Checking Source Deadlines and Coverage

```sql
WITH coverage AS (
    SELECT
        dataset_id,source_day,
        COUNT(*) AS expected_n,
        COUNT(*) FILTER (
            WHERE captured
        ) AS captured_n
    FROM dq_mon_record_audit
    GROUP BY dataset_id,source_day
)
SELECT
    d.source_day,
    d.expected_complete_by,
    t.sampled_at,
    c.expected_n,c.captured_n,
    CASE
        WHEN d.manifest_state <> 'FINALIZED'
            THEN 'MANIFEST_NOT_FINALIZED'
        WHEN t.sampled_at < d.expected_complete_by
            THEN 'BEFORE_DEADLINE'
        WHEN c.captured_n < c.expected_n
            THEN 'SOURCE_COMPLETENESS_SLO_BREACH'
        ELSE 'SOURCE_COVERAGE_MET_BY_DEADLINE_AS_OBSERVED'
    END AS source_deadline_state
FROM dq_mon_source_days AS d
JOIN dq_mon_telemetry AS t
  ON t.dataset_id=d.dataset_id
 AND t.source_day=d.source_day
JOIN coverage AS c
  ON c.dataset_id=d.dataset_id
 AND c.source_day=d.source_day
WHERE d.dataset_id='orders_daily'
ORDER BY d.source_day;
```

**Expected:** 12/07 and 12/08 meet source coverage at the **02:00** snapshot; 12/09 is **SOURCE_COMPLETENESS_SLO_BREACH** because the 01:00 deadline passed with only 60/100 present. The phrase "AS_OBSERVED" highlights that the query only has the **snapshot at 02:00**, lacking a timeline proving the source IDs appeared **before 01:00**. To prove "by deadline", check `ingested_at<=expected_complete_by` for each expected source rather than just counting current rows.

### 15.4. Checking the Exact Count of On-Time Sources

```sql
SELECT
    d.source_day,
    d.expected_source_record_n,
    COUNT(e.source_record_id) FILTER (
        WHERE EXISTS (
            SELECT 1
            FROM dq_mon_raw_deliveries AS a
            WHERE a.dataset_id=e.dataset_id
              AND a.source_day=e.source_day
              AND a.source_record_id=e.source_record_id
              AND a.source_version_id=e.source_version_id
              AND a.raw_durable
              AND a.ingested_at <= d.expected_complete_by
        )
    ) AS distinct_expected_received_by_deadline
FROM dq_mon_source_days AS d
JOIN dq_mon_expected_source_ids AS e
  ON e.dataset_id=d.dataset_id
 AND e.source_day=d.source_day
WHERE d.dataset_id='orders_daily'
GROUP BY d.source_day,d.expected_source_record_n
ORDER BY d.source_day;
```

**Expected:** 100, 100, **60** received before the deadline; the retry at 00:06 does not inflate the distinct count. The query uses **source identities** from the manifest rather than summing attempts.

### 15.5. Collector Staleness Must Be Separated from Source Staleness

If a collector fails to emit metrics for 40 minutes, actual data may already be complete while the dashboard remains unaware. A check needs an **independent observation clock**:

```sql
SELECT
    sample_id,source_day,sampled_at,
    collector_heartbeat_at,
    CASE
        WHEN collector_heartbeat_at IS NULL
            THEN 'MONITOR_UNKNOWN'
        WHEN collector_heartbeat_at
             > sampled_at + INTERVAL '10 seconds'
            THEN 'CLOCK_SKEW_OR_BAD_TIMESTAMP'
        WHEN sampled_at-collector_heartbeat_at
             > INTERVAL '60 seconds'
            THEN 'MONITOR_STALE'
        ELSE 'MONITOR_FRESH_AT_SAMPLE'
    END AS monitor_state
FROM dq_mon_telemetry
WHERE dataset_id='orders_daily';
```

**Expected in fixture:** `MONITOR_FRESH_AT_SAMPLE` for all three samples. However, if **now** is several hours past `sampled_at`, those samples are **historical snapshots**, **not live status**. A production dashboard must compare a **trusted current collection clock** against `MAX(sampled_at)`, not just compare heartbeat against a timestamp within the same sample.

## 16. PostgreSQL: Evidence-Based Decisions Without Dropping Obligations

### 16.1. Daily Decision Classification Without Averaging Away Hard Gates

```sql
WITH day_counts AS (
    SELECT
        dataset_id,source_day,
        COUNT(*) AS expected_n,
        COUNT(*) FILTER (WHERE captured)
            AS captured_n,
        COUNT(*) FILTER (
            WHERE captured AND fully_conclusive
        ) AS conclusive_n,
        COUNT(*) FILTER (
            WHERE has_confirmed_fail
        ) AS confirmed_fail_n,
        COUNT(*) FILTER (WHERE NOT captured)
            AS source_missing_n,
        COUNT(*) FILTER (
            WHERE captured AND NOT fully_conclusive
        ) AS evaluation_pending_n
    FROM dq_mon_record_audit
    WHERE dataset_id='orders_daily'
    GROUP BY dataset_id,source_day
)
SELECT
    d.source_day,
    c.expected_n,c.captured_n,c.conclusive_n,
    c.confirmed_fail_n,c.source_missing_n,
    c.evaluation_pending_n,
    CASE
        WHEN c.confirmed_fail_n > 0
            THEN 'BLOCKED_CONFIRMED_QUALITY_FAILURE'
        WHEN d.manifest_state <> 'FINALIZED'
          OR c.expected_n <> d.expected_source_record_n
            THEN 'INDETERMINATE_SOURCE_CONTEXT'
        WHEN c.source_missing_n > 0
            THEN 'INDETERMINATE_MISSING_SOURCE'
        WHEN c.evaluation_pending_n > 0
            THEN 'INDETERMINATE_EVALUATION'
        WHEN c.expected_n = 0
            THEN 'INDETERMINATE_EMPTY_SCOPE'
        WHEN r.run_state <> 'FINISHED'
            THEN 'INDETERMINATE_RUN_NOT_FINALIZED'
        ELSE 'PRECHECK_CLEAR_PENDING_OTHER_GATES'
    END AS monitoring_precheck
FROM day_counts AS c
JOIN dq_mon_source_days AS d
  ON d.dataset_id=c.dataset_id
 AND d.source_day=c.source_day
JOIN dq_mon_eval_runs AS r
  ON r.dataset_id=c.dataset_id
 AND r.source_day=c.source_day
ORDER BY d.source_day;
```

**Expected:**

| Day | Monitoring precheck | Explanation |
| --- | --- | --- |
| 12/07 | PRECHECK_CLEAR_PENDING_OTHER_GATES | All 100 sources present, 2 required rules conclusive, 0 known FAILs |
| 12/08 | BLOCKED_CONFIRMED_QUALITY_FAILURE | 2 source records have verified FAIL |
| 12/09 | INDETERMINATE_MISSING_SOURCE | 40 source IDs missing; 2 captured still pending |

**Do not turn `PRECHECK_CLEAR_PENDING_OTHER_GATES` into publication authorization.** The illustrative query does **not** yet verify artifact bytes, reference snapshot authority, dataset/window rules, full schema/accuracy, downstream approvals, or other rules. When both a critical FAIL and pending records exist, the gate can **BLOCK** immediately while retaining `pending_count` so re-evaluation is not forgotten.

### 16.2. Guarding Against Missing Sources Masked by Duplicates

If on 12/09 there are 40 missing source identities but one of the 60 delivered is retried 40 times, `COUNT(delivery attempts)=100`, and a row-count reconciliation will report **false completeness**. You need:

```text
expected set of (source_namespace,record_id,version)
   vs
observed distinct set at same cutoff

AND
duplicates/extra attempts
AND
unexpected keys
AND
content-conflict checks
```

### 16.3. Do Not Offset a Missing Rule with a Repeated PASS Rule

If a source record requires two rules, but only one rule emits PASS twice, `COUNT(results)=2` does not prove completeness. `dq_mon_expected_pair_audit` distinguishes **one missing expected rule** from **one duplicated result key**, rather than using the total as proof.

### 16.4. Placing Expected Data Alongside Freshness Status

```text
Daily as-of snapshot 2026-12-10 02:00 UTC
Producer manifest 2026-12-09: FINALIZED
Source deadline:                  01:00 UTC
Captured source IDs:             60 / 100
DQ fully conclusive:             58 / 100
Known critical FAIL:             0
Reference:                       DEGRADED
Consumer worker heartbeat:       FRESH
Monitor collector heartbeat:     FRESH AT SAMPLE
Publication:                     NOT_ELIGIBLE_FINAL
```

This conveys far more useful information to operators than a single `"green"` badge. The distinction between **liveness** and **data readiness** is preserved.

## 17. Java 17+: Measuring Coverage from Expected Sources, Not Filtered Output

The following example runs in **plain JDK 17+** (no Kafka, Spring, or external libraries required). It constructs a **simulated manifest**, **delivery attempts**, and **rule results** matching the PostgreSQL figures:

- 12/07: 100/100 captured, 100 fully conclusive, 100 complete PASS.
- 12/08: 100/100 captured, 100 fully conclusive, 2 confirmed FAIL.
- 12/09: 60 distinct captured from 61 delivery attempts; 58 fully conclusive, 40 source missing, 2 reference rule unready/error.
- Decision for 12/09 is **INDETERMINATE_MISSING_SOURCE** even though the observed complete pass rate among the 58 conclusive records is 100%.

**Boundary:** The data in the code is hand-built from educational numbers, without a producer trust chain, source/object digests, a production rule engine, or durable storage. `PRECHECK_CLEAR_PENDING_OTHER_GATES` is an illustrative state, **not an approval**.

### 17.1. Complete Java Code

```java
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class QualityMonitoringVsTestingDemo {
    enum Outcome {
        PASS,
        FAIL,
        EVALUATION_ERROR,
        REFERENCE_NOT_READY
    }

    record SourceKey(
        LocalDate sourceDay,
        String sourceRecordId,
        String sourceVersionId
    ) {}

    record Delivery(
        String attemptId,
        SourceKey source,
        boolean durable
    ) {}

    record RuleSpec(
        String ruleId,
        String ruleVersion,
        boolean required
    ) {}

    record RuleKey(
        SourceKey source,
        String ruleId
    ) {}

    record ResultEmission(
        String resultId,
        RuleKey ruleKey,
        String ruleVersion,
        Outcome outcome,
        String evidenceRef
    ) {}

    record DailySummary(
        LocalDate sourceDay,
        int expectedSources,
        int deliveryAttempts,
        int capturedDistinct,
        int fullyConclusiveSources,
        int completePassSources,
        int confirmedFailedSources,
        int missingSources,
        int capturedPending,
        int expectedRulePairs,
        int conclusiveRulePairs,
        int duplicateDeliveryAttempts,
        int unexpectedCapturedKeys,
        int unexpectedResultKeys,
        int duplicateResultKeys,
        String precheckDecision
    ) {
        double sourceCoveragePct() {
            return expectedSources == 0
                ? Double.NaN
                : 100.0 * capturedDistinct / expectedSources;
        }

        double conclusiveCoveragePct() {
            return expectedSources == 0
                ? Double.NaN
                : 100.0 * fullyConclusiveSources / expectedSources;
        }

        double passRateAmongConclusivePct() {
            return fullyConclusiveSources == 0
                ? Double.NaN
                : 100.0 * completePassSources
                    / fullyConclusiveSources;
        }
    }

    static final RuleSpec AMOUNT =
        new RuleSpec(
            "AMOUNT_NONNEGATIVE", "1.0.0", true
        );

    static final RuleSpec CUSTOMER_REF =
        new RuleSpec(
            "CUSTOMER_REFERENCE_EXISTS", "1.0.0", true
        );

    static String sourceId(LocalDate day, int n) {
        String date = String.format(
            "%04d%02d%02d",
            day.getYear(), day.getMonthValue(),
            day.getDayOfMonth()
        );
        return "O-" + date + "-"
            + String.format("%03d", n);
    }

    static Set<SourceKey> expectedFor(LocalDate day) {
        Set<SourceKey> result = new HashSet<>();
        for (int n = 1; n <= 100; n++) {
            result.add(new SourceKey(
                day, sourceId(day,n), "V1"
            ));
        }
        return Set.copyOf(result);
    }

    static List<Delivery> deliveryFixture(
        List<LocalDate> days
    ) {
        List<Delivery> deliveries = new ArrayList<>();
        LocalDate affectedDay = LocalDate.of(
            2026, 12, 9
        );
        for (LocalDate day : days) {
            int n = day.equals(affectedDay) ? 60 : 100;
            for (int i = 1; i <= n; i++) {
                SourceKey key = new SourceKey(
                    day, sourceId(day,i), "V1"
                );
                deliveries.add(new Delivery(
                    "A1-" + key.sourceRecordId(),
                    key, true
                ));
            }
        }
        SourceKey retried = new SourceKey(
            affectedDay,
            sourceId(affectedDay,42), "V1"
        );
        deliveries.add(new Delivery(
            "A2-" + retried.sourceRecordId(),
            retried, true
        ));
        return List.copyOf(deliveries);
    }

    static int trailingSourceNumber(SourceKey key) {
        return Integer.parseInt(
            key.sourceRecordId()
                .substring(key.sourceRecordId().length() - 3)
        );
    }

    static Outcome simulatedRuleOutcome(
        SourceKey key, RuleSpec rule
    ) {
        LocalDate day8 = LocalDate.of(2026,12,8);
        LocalDate day9 = LocalDate.of(2026,12,9);
        int n = trailingSourceNumber(key);

        if (key.sourceDay().equals(day8)
                && n == 13
                && rule.ruleId().equals(
                    AMOUNT.ruleId()
                )) {
            return Outcome.FAIL;
        }
        if (key.sourceDay().equals(day8)
                && n == 14
                && rule.ruleId().equals(
                    CUSTOMER_REF.ruleId()
                )) {
            return Outcome.FAIL;
        }
        if (key.sourceDay().equals(day9)
                && n == 59
                && rule.ruleId().equals(
                    CUSTOMER_REF.ruleId()
                )) {
            return Outcome.EVALUATION_ERROR;
        }
        if (key.sourceDay().equals(day9)
                && n == 60
                && rule.ruleId().equals(
                    CUSTOMER_REF.ruleId()
                )) {
            return Outcome.REFERENCE_NOT_READY;
        }
        return Outcome.PASS;
    }

    static List<ResultEmission> resultFixture(
        List<Delivery> deliveries,
        List<RuleSpec> rules
    ) {
        Set<SourceKey> distinctDurable = new HashSet<>();
        for (Delivery attempt : deliveries) {
            if (attempt.durable()) {
                distinctDurable.add(attempt.source());
            }
        }

        List<ResultEmission> output = new ArrayList<>();
        for (SourceKey key : distinctDurable) {
            for (RuleSpec rule : rules) {
                Outcome outcome =
                    simulatedRuleOutcome(key,rule);
                String resultId = "RES-"
                    + key.sourceRecordId()
                    + "-" + rule.ruleId();
                output.add(new ResultEmission(
                    resultId,
                    new RuleKey(key,rule.ruleId()),
                    rule.ruleVersion(),outcome,
                    "restricted:dq/" + resultId
                ));
            }
        }
        return List.copyOf(output);
    }

    static boolean isConclusive(Outcome outcome) {
        return outcome == Outcome.PASS
            || outcome == Outcome.FAIL;
    }

    static DailySummary summarize(
        LocalDate day,
        Set<SourceKey> expected,
        List<Delivery> allDeliveries,
        List<ResultEmission> allResults,
        List<RuleSpec> approvedRules
    ) {
        Objects.requireNonNull(day);
        Objects.requireNonNull(expected);
        Objects.requireNonNull(allDeliveries);
        Objects.requireNonNull(allResults);
        Objects.requireNonNull(approvedRules);

        List<RuleSpec> required = approvedRules.stream()
            .filter(RuleSpec::required)
            .toList();
        if (required.isEmpty()) {
            throw new IllegalStateException(
                "Empty required-rule manifest"
            );
        }

        int attempts = 0;
        Set<SourceKey> capturedAll = new HashSet<>();
        for (Delivery d : allDeliveries) {
            if (!d.source().sourceDay().equals(day)) {
                continue;
            }
            attempts++;
            if (d.durable()) {
                capturedAll.add(d.source());
            }
        }

        Map<RuleKey,List<ResultEmission>> actual =
            new HashMap<>();
        for (ResultEmission r : allResults) {
            if (!r.ruleKey().source().sourceDay()
                    .equals(day)) {
                continue;
            }
            actual.computeIfAbsent(
                r.ruleKey(), ignored -> new ArrayList<>()
            ).add(r);
        }

        Set<SourceKey> capturedExpected = new HashSet<>(
            capturedAll
        );
        capturedExpected.retainAll(expected);
        int unexpectedCaptured = capturedAll.size()
            - capturedExpected.size();
        int duplicateDeliveryAttempts = attempts
            - capturedAll.size();

        Set<String> requiredRuleIds = new HashSet<>();
        for (RuleSpec spec : required) {
            if (!requiredRuleIds.add(spec.ruleId())) {
                throw new IllegalStateException(
                    "Duplicate rule in policy"
                );
            }
        }

        int unexpectedResultKeys = 0;
        int duplicatedResultKeys = 0;
        for (Map.Entry<RuleKey,List<ResultEmission>> entry
                : actual.entrySet()) {
            RuleKey key = entry.getKey();
            if (!expected.contains(key.source())
                    || !requiredRuleIds.contains(
                        key.ruleId()
                    )) {
                unexpectedResultKeys++;
            }
            if (entry.getValue().size() > 1) {
                duplicatedResultKeys++;
            }
        }

        int conclusiveSourceN = 0;
        int completePassSourceN = 0;
        int confirmedFailedSourceN = 0;
        int conclusiveRulePairN = 0;
        int capturedPendingN = 0;

        for (SourceKey source : expected) {
            boolean captured = capturedExpected.contains(
                source
            );
            boolean allConclusive = captured;
            boolean anyFail = false;

            for (RuleSpec spec : required) {
                RuleKey logical = new RuleKey(
                    source,spec.ruleId()
                );
                List<ResultEmission> results =
                    actual.get(logical);

                if (results == null
                        || results.size() != 1) {
                    allConclusive = false;
                    continue;
                }

                ResultEmission r = results.get(0);
                boolean trustedMetadata =
                    spec.ruleVersion().equals(
                        r.ruleVersion()
                    )
                    && r.evidenceRef() != null
                    && !r.evidenceRef().isBlank();

                if (!trustedMetadata
                        || !isConclusive(r.outcome())) {
                    allConclusive = false;
                    continue;
                }

                // Count expected-pair verdicts, not attempts.
                conclusiveRulePairN++;
                if (r.outcome() == Outcome.FAIL) {
                    anyFail = true;
                }
            }

            if (allConclusive) {
                conclusiveSourceN++;
                if (!anyFail) {
                    completePassSourceN++;
                }
            }
            if (anyFail) {
                confirmedFailedSourceN++;
            }
            if (captured && !allConclusive) {
                capturedPendingN++;
            }
        }

        int missingN = expected.size()
            - capturedExpected.size();
        String decision;
        if (confirmedFailedSourceN > 0) {
            decision = "BLOCKED_CONFIRMED_QUALITY_FAILURE";
        } else if (unexpectedCaptured > 0
                || unexpectedResultKeys > 0
                || duplicatedResultKeys > 0) {
            decision = "INDETERMINATE_INTEGRITY_OR_SCOPE";
        } else if (missingN > 0) {
            decision = "INDETERMINATE_MISSING_SOURCE";
        } else if (capturedPendingN > 0) {
            decision = "INDETERMINATE_EVALUATION";
        } else {
            decision = "PRECHECK_CLEAR_PENDING_OTHER_GATES";
        }

        return new DailySummary(
            day,expected.size(),attempts,
            capturedExpected.size(),conclusiveSourceN,
            completePassSourceN,confirmedFailedSourceN,
            missingN,capturedPendingN,
            expected.size()*required.size(),
            conclusiveRulePairN,
            duplicateDeliveryAttempts,
            unexpectedCaptured,unexpectedResultKeys,
            duplicatedResultKeys,decision
        );
    }

    static void verifyFixture(DailySummary s) {
        LocalDate day9 = LocalDate.of(2026,12,9);
        if (!s.sourceDay().equals(day9)) {
            return;
        }
        if (s.expectedSources() != 100
                || s.deliveryAttempts() != 61
                || s.capturedDistinct() != 60
                || s.fullyConclusiveSources() != 58
                || s.completePassSources() != 58
                || s.confirmedFailedSources() != 0
                || s.missingSources() != 40
                || s.capturedPending() != 2
                || s.expectedRulePairs() != 200
                || s.conclusiveRulePairs() != 118
                || s.duplicateDeliveryAttempts() != 1) {
            throw new AssertionError(
                "Monitoring fixture mismatch"
            );
        }
    }

    public static void main(String[] args) {
        List<LocalDate> days = List.of(
            LocalDate.of(2026,12,7),
            LocalDate.of(2026,12,8),
            LocalDate.of(2026,12,9)
        );
        List<RuleSpec> rules = List.of(
            AMOUNT,CUSTOMER_REF
        );
        List<Delivery> deliveries =
            deliveryFixture(days);
        List<ResultEmission> results =
            resultFixture(deliveries,rules);

        for (LocalDate day : days) {
            DailySummary summary = summarize(
                day,expectedFor(day),
                deliveries,results,rules
            );
            verifyFixture(summary);
            System.out.printf(
                "%s expected=%d captured=%d fully=%d "
                + "confirmedFail=%d missing=%d pending=%d "
                + "passRateAmongConclusive=%.2f%% %s%n",
                day,
                summary.expectedSources(),
                summary.capturedDistinct(),
                summary.fullyConclusiveSources(),
                summary.confirmedFailedSources(),
                summary.missingSources(),
                summary.capturedPending(),
                summary.passRateAmongConclusivePct(),
                summary.precheckDecision()
            );
        }
    }
}
```

### 17.2. Expected Output

```text
2026-12-07 expected=100 captured=100 fully=100 confirmedFail=0 missing=0 pending=0 passRateAmongConclusive=100.00% PRECHECK_CLEAR_PENDING_OTHER_GATES
2026-12-08 expected=100 captured=100 fully=100 confirmedFail=2 missing=0 pending=0 passRateAmongConclusive=98.00% BLOCKED_CONFIRMED_QUALITY_FAILURE
2026-12-09 expected=100 captured=60 fully=58 confirmedFail=0 missing=40 pending=2 passRateAmongConclusive=100.00% INDETERMINATE_MISSING_SOURCE
```

In the source code, `verifyFixture` is a **very small invariant test** on the 2026-12-09 example: if someone changes a count or logic and loses the pending count, the program throws `AssertionError`. However, it does not replace a full unit/integration/golden test suite for the monitoring engine itself.

### 17.3. What the Code Demonstrates Properly

1. The expected universe comes from `expectedFor(day)`, **independent of the captured list**.
2. Delivery attempts are counted **separately** from distinct captured source identities.
3. Each source record requires **two required rule verdicts**; one PASS does not compensate for an unready reference.
4. `RuleKey` includes source version and rule ID, preventing attempts from being confused with logical outcomes.
5. Duplicate result emissions are not overwritten: `Map<RuleKey,List<ResultEmission>>`.
6. No result ⇒ source lacks sufficient DQ, does not automatically PASS.
7. `EVALUATION_ERROR` and `REFERENCE_NOT_READY` are not counted as confirmed source FAILs.
8. A verified critical FAIL can block first even when pending items exist, while pending counts remain in the summary.
9. Percentages with denominator=0 return `NaN` rather than 100%; production should output **N/A/UNKNOWN** with a reason, not pass raw NaNs to the UI.
10. The precheck does not grant publication rights and does not claim to measure all dimensions.

### 17.4. Limitations to Fix for Real Systems

| Demo Limitation | Required for Production |
| --- | --- |
| Expected IDs generated `1..100` in Java | Approved producer manifest and immutable identity frame |
| Deliveries in an in-memory list | Durable raw capture, broker/source ledger, offset/replay semantics |
| Rule results simulated | Real evaluator, evidence artifacts, policy/applicability |
| Rule versions hardcoded | Approved versioned rule registry and config snapshot |
| Evidence is just a ref string | Digest/object version, content verification, restricted access |
| Payload fingerprints not compared | Compare-on-conflict for replays of the same logical source key |
| No metric timestamps | Event/ingest/validate/publish clocks, SLO cutoffs/watermarks |
| No partial conditional scopes | Manifest rules by tenant/record/window/dataset |
| No multiple test runs/corrections | Run ID, as-of, supersedes, append-only history |
| No source/consumer lineage analysis | Downstream impact graph and owner routing |
| No monitor health | Telemetry freshness and collector heartbeat |
| No release authority | Approvals, hard gates, privacy/retention, and audit |

**Special note:** Calling `Set.copyOf` to deduplicate source deliveries is right **when counting logical source keys**, but **does not mean duplicate delivery attempts can be dropped from audit**. The code keeps `List<Delivery>` and `duplicateDeliveryAttempts` separate; production must also compare **content fingerprints**, opening an integrity incident if the same key has different bytes.

## 18. Setting Baselines and Alert Thresholds with Justification

### 18.1. Three Threshold Categories

| Category | Example | Strengths | Limitations |
| --- | --- | --- | --- |
| **Business hard rule** | Must not release when critical partition is missing | Clear meaning, fail-closed | Requires a trustworthy expected source manifest |
| **Static threshold/SLO** | Capture coverage ≥99.5% before deadline | Easy to audit, stable | May not fit all tenants/days |
| **Adaptive/anomaly baseline** | Volume drops below normal variation for the same weekday | Detects unknown changes | Depends on seasonality, calendar, sample size, drift |

A product should use a **combination**: hard gates catch contract violations, SLO thresholds govern operational reliability, and anomaly detection uncovers shifts lacking explicit rules. **Do not turn an anomaly score into proof of invalid data.**

### 18.2. Static Threshold Example on Source Capture

Assume an SLO of source coverage ≥99% at 01:00 UTC once the manifest is FINALIZED. For 12/09 at 02:00, `60/100=60%` is a **clear breach**. However:

- Before the deadline, record **PROVISIONAL/IN_PROGRESS**; do not fire a critical incident prematurely if the upstream schedule allows delivery until 01:00.
- After the deadline, continue recording both missing ID count and missing age; do not report only 40%.
- If the manifest is not finalized, "60/100" may not be a valid denominator; report **UNKNOWN_SOURCE_FRAME** and investigate the contract.
- A 99% threshold does not replace a hard gate of **0 missing critical IDs** if one exists.

### 18.3. Adaptive Baselines Must Account for Calendars

Assume volumes on prior **Tuesdays**:

```text
900, 960, 940, 930, 970, 950, 945, 955
```

A new Tuesday with only 600 records may be an anomaly worth investigating. But you should not:

```text
Compare 600 to yesterday=200
-> conclude +200% increase -> healthy
```

because yesterday may have been a holiday. You must:

1. Select **comparable windows** sharing timezone/tenant/source/calendar.
2. Annotate seasonality, holiday/promotional windows, and product changes.
3. Have a minimum baseline sample count and handling for outliers/previous incidents.
4. Never use incident data to build the baseline for that same incident.
5. Apply baseline adjustment policies with owner/version, without un-audited auto-updates.

With only **two historical days** of 100 and 100 in the SQL fixture, there is insufficient evidence for a reliable statistical model. It can illustrate a **40% volume drop**, but **must not** be called a p-value, confidence interval, or anomaly probability.

### 18.4. Absolute vs. Relative Change

```text
Previous comparable expected volume: 100
Current captured volume:             60
Absolute delta:                     -40 records
Relative delta:                     -40%
```

If expected volume is only 2, dropping from 2 to 1 is -50% but could be natural variation; if expected is 10 million, a 1% drop is 100,000 records with major impact. Alerts should weigh **absolute impact, relative change, business criticality, and confidence**.

### 18.5. Histograms and Distributions Require Proper Segmentation

A null rate rising from 0.1% to 2% is a strong signal within the same source schema/mix. If a large tenant expands with an optional field, the overall rate changes while each segment stays normal (*mix shift*). Measure:

```text
null_rate by schema_version,tenant,country,source_day
invalid_amount_rate by currency/business_type
customer_reference_match_rate by reference_version
duplicate_group_rate by source_identity_scope
```

However, **do not put every customer_id or order_id into metric labels** (cardinality and privacy). Use bounded dimensions and drill down to restricted evidence when needed.

### 18.6. Hysteresis and Sustained Alerts

A metric oscillating around 95% can cause alerts to flap on/off continuously:

```text
Fire when coverage < 95% for 3 consecutive finalized checks.
Resolve when coverage >= 98% for 2 consecutive checks.
```

This is an **illustrative example**, unsuitable for every critical source gate. When events must be 100% present before cutoff, even one missing critical partition past the deadline may require immediate alerting. **Hysteresis reduces noise**; it must not turn a **hard gate** into a waiting game that ignores violations.

## 19. Actionable Alerts: Severity, Owner, and Impact

### 19.1. Every Alert Needs a Contract

A useful alert should contain:

```yaml
alert_id: DQ_SOURCE_COVERAGE_BELOW_DEADLINE
data_product: orders_daily
source_day_utc: 2026-12-09
trigger:
  manifest_state: FINALIZED
  after_deadline: true
  source_capture_coverage_below: 0.99
observed:
  expected_source_count: 100
  captured_distinct_count: 60
  missing_source_count: 40
severity: CRITICAL
owner_role: source_ingestion_oncall
evidence_ref: restricted:reconciliation/2026-12-09
runbook_ref: restricted:runbooks/dq-source-gap
```

**Values are simulated.** In production, alerts add event IDs, first_seen/last_seen, repeat/suppression reason, metric source freshness, tenant, policy version, impacted downstream products, and acknowledgment; never let an alert silently auto-resolve while sources are still missing.

### 19.2. Signal→Triage Matrix

| Signal | Possible Cause | Next Check | First Owner |
| --- | --- | --- | --- |
| Expected 100, captured 60 | Producer/ingestion/source gap | Manifest, broker deliveries, raw ledger | Producer + ingestion |
| Captured 60, evaluated 58 | Validator/reference pending | Rule attempts, reference state, queue | DQ/platform |
| Worker heartbeat healthy, data stale | Only liveness is good | Event vs ingest vs validation timestamps | Data product/oncall |
| Monitor heartbeat stale | Collector/exporter lost signal | Scrape, collector queue, telemetry sink | Observability platform |
| DQ FAIL rises, full coverage | Genuine source errors or rule change | Source samples, rule version, ref | Data steward |
| DQ FAIL drops suddenly, coverage drops | Filtering/skipping hard-to-check records | Expected source/rule matrix | DQ QA |
| Schema mismatch rises post-deploy | Producer contract change or parser bug | Schema registry, raw version | Producer/schema owner |
| Reference-not-ready rises | Slow reference snapshot, timeout | Ref as-of, QPS, circuit breaker | Reference owner |
| Duplicate attempts rise | Retry/ack/sink backpressure | Attempt ledger, content fingerprint | Ingestion/platform |
| Business totals drift while counts stay stable | Mapping/accuracy/join fan-out | Grain-specific reconciliation | Data engineering |
| Dataset-level rule did not run | Orchestration missing window/partition | Expected rule manifest, watermark | DQ rule owner |
| Output published while required gates pending | Release policy breach | Publication ledger, approvals | Data product/release |

### 19.3. Severity by Consequence, Not Percentage Alone

One missing source record in a **settlement ledger** can be more severe than 1,000 missing debug events. One doubled monetary amount can be more severe than a 30% traffic spike from a valid promotion. Severity should be based on:

- Data product contract, criticality of the field/record/window.
- Number of affected consumers, rollback/replay capability.
- Proximity to deadline, broker/source retention.
- Whether the data has already been **published or used for decisions**.
- Whether there is a **confirmed rule FAIL** or only an **unknown signal**.
- Whether evidence is trustworthy or telemetry is stale.

**Do not rank criticality by "largest red metric value"** when comparing metrics of different units and grains.

### 19.4. Avoiding Alert Storms and Masking Root Incidents

If a reference store outage causes 500 rule evaluations to return `REFERENCE_NOT_READY`, firing 500 on-call pages is unhelpful. Instead:

```text
Incident grouping key:
  reference_service + reference_version
  + region + first_seen_window

Impacted scope:
  affected data products
  affected required rules
  pending distinct source record count
```

Still retain **record-level evidence** to re-evaluate after recovery. Grouping alerts **does not** mean deduplicating/deleting findings or turning 500 pending items into one source defect.

## 20. Runbook for Investigating "Tests Green, Production Incomplete"

### Step 1 — Pin Point in Time, Purpose, and Scope

Open an incident with:

```text
data product and consumers
source day/window + timezone
approved source manifest/version
expected IDs/partitions count
raw capture cutoff
rule manifest/versions
evaluation run/as-of
last-known telemetry refresh and health
release status
```

If production has not yet reached its deadline, distinguish `IN_PROGRESS` from `BREACH`. If the monitor is too stale, **do not use old numbers to judge the current state**.

### Step 2 — Distinguish Three Types of Missingness

1. **Missing producer/source:** Record absent from producer/source commitment/delivery. Check producer manifest, scheduled exports, upstream outage.
2. **Missing ingestion:** Producer claims sent, broker/source has evidence, but raw ledger lacks it. Check partitions/offsets, consumer commits, DLQ, and retries.
3. **Missing evaluation:** Durable raw exists, but required results are not conclusive. Check rule executor, reference availability, evidence sink, schema/gating.

While root cause is unknown, record `SOURCE_NOT_OBSERVED_AT_CUTOFF` rather than immediately blaming "producer did not send".

### Step 3 — Run Bidirectional Source Reconciliation

- Expected→captured: find missing IDs.
- Captured→expected: find unexpected IDs.
- Attempts→distinct: find retries/duplicates.
- Same logical key→content fingerprint: detect conflicting payloads.
- Declared manifest count→listed expected IDs: verify the source frame.

In the 12/09 fixture, missing 061–100 and duplicate attempt 042 must surface separately. **Do not use `COUNT(*)=61` to claim 61 orders were received.**

### Step 4 — Check Full Required-Rule Coverage

- Expected source×required rules from the approved manifest.
- Actual results, outcomes, versions, evidence, and attempts.
- Pairs missing results, duplicates, errors, reference not ready, or N/A without evidence.
- Reconcile rule-level and record-level grains.
- Mark **confirmed defects** separately from **unknown evaluations**.

In the fixture, 82 required rule pairs are inconclusive, whereas only 42 records are not fully evaluated; record the units accurately.

### Step 5 — Use Telemetry to Explain Lag, Not Replace DQ Verdicts

```mermaid
flowchart TD
    A["Production data missing or delayed"] --> B{"Producer manifest finalized and trusted?"}
    B -->|"No"| C["SOURCE_FRAME_UNKNOWN: validate manifest/authority"]
    B -->|"Yes"| D{"Expected source IDs all in raw ledger?"}
    D -->|"No"| E["Source/ingestion branch: broker, manifest, retries, retention"]
    D -->|"Yes"| F{"All mandatory DQ verdicts conclusive?"}
    F -->|"No"| G["Evaluator/reference/evidence branch"]
    F -->|"Yes"| H{"Any confirmed critical FAIL?"}
    H -->|"Yes"| I["BLOCK + business/source remediation"]
    H -->|"No"| J["Check dataset/window gates, lineage and approvals"]
    E --> K["Evidence/impact/owner incident"]
    G --> K
    I --> K
```

When monitor liveness is healthy yet data is missing, do not reflexively scale up worker threads: the cause may lie at the **source producer**, and missing events are **not in the queue** for workers to process.

### Step 6 — Protect Data Products and Downstream Consumers

- Block/hold **FINAL publish** if critical sources or required DQ outcomes are missing.
- If policy permits **PROVISIONAL**, clearly state scope, coverage, unknowns, downstream restrictions, owner, and recheck deadline.
- Notify consumers who received incomplete data; establish a correction/retraction/version plan.
- Do not strip invalid records from the denominator and report "100% pass".
- Do not use missing telemetry =0 as proof that the job ran when the collector has lost signal.

### Step 7 — Replay/Reprocess and Reconcile After Recovery

```text
Verify source version/retention and replay rights
  -> capture missing source with source identity
  -> rerun required validation with pinned reference as-of
  -> persist verdict + evidence + disposition
  -> recalculate source and DQ coverage at new cutoff
  -> reconcile corrections with downstream outputs
  -> record final decision in a NEW versioned run
```

Do not overwrite the old as-of decision: if 12/09 missed cutoff and was backfilled to 100/100 on 12/11, **current final coverage may improve**, but **the historical SLO breach must remain** to measure reliability.

### Step 8 — Add Regression Tests to Prevent Recurrence

Production incidents must generate test cases:

- Missing 40 source IDs while all captured PASS.
- One delivery retry offsetting a missing row count.
- A required rule not running while the validator process exits=0.
- Reference timeout not turning into PASS.
- Stale monitoring collector not keeping prior green status.
- Downstream not publishing FINAL when a source gap exists.

This is the **feedback loop from observability back into test design**, not merely adding more dashboards.

## 21. Batch, Streaming, and CDC: Same Concepts, Different Measurements

### 21.1. Scheduled Batch and Source Commitments

An `orders_daily` batch may have:

```text
day D data emitted by producer until D+1 00:45 UTC
manifest finalized at D+1 00:50 UTC
source capture deadline D+1 01:00 UTC
required DQ decision deadline D+1 01:15 UTC
publish deadline D+1 01:30 UTC
```

Different milestones yield **three timeliness SLIs**:

1. **Producer/source timeliness:** producer completes and finalizes manifest on schedule.
2. **Ingestion timeliness:** all expected sources are durably captured on time.
3. **Validation/publication timeliness:** DQ verdicts are sufficient and the data product is published on time.

A batch can have **timely source delivery but slow DQ**, or **fast DQ processing but incomplete upstream delivery**. A fixture-based validator test cannot replace these three timing measurements.

### 21.2. Continuous Streams Often Lack Known Total Events Upfront

Many streams lack a daily finalized producer manifest. Substitute signals may include:

- Producer event rate/heartbeat and committed sequences.
- Broker append positions, consumer fetch positions, and durable capture checkpoints.
- Partition liveness, watermarks, ingestion/event-time gaps.
- Inflight/pending DQ validations, oldest pending age, queue/backpressure state.
- Downstream version/retraction/correction events.

**Caution:** Offset differences do not always equal business record counts (Kafka compaction/gaps, transactional visibility, multiple business records per message). Document **units and broker semantics**, and use a source/delivery ledger when precision is needed.

### 21.3. Stream Freshness and Watermarks Are Not the Same Metric

```text
latest event_at seen         = 10:00
latest broker_append_at      = 10:03
latest raw_ingested_at       = 10:04
latest fully_validated_at    = 09:57
event-time watermark        = 09:45
current clock               = 10:10
```

Depending on meaning:

- **Event freshness of observed events:** 10 minutes from latest `event_at`, which **does not prove all events before 10:00 arrived**.
- **Raw ingestion recency:** 6 minutes from latest raw ingest.
- **Validation completion recency:** 13 minutes from latest fully-validated event.
- **Watermark gap:** 25 minutes comparing current clock to watermark, per operator semantics.

A watermark is only an **event-time progress commitment/estimate based on framework and producer assumptions**; `MAX(event_at)` alone does not prove window completeness. Tests must ensure rules operate correctly under late/out-of-order events.

### 21.4. CDC Contains Partial Updates

For a `PATCH`:

```json
{
  "entity_id": "A-001",
  "operation": "PATCH",
  "change_sequence": 123,
  "changed_fields": {"address_city": "HCM"}
}
```

Fields **absent from a PATCH** must not be treated as missing fields in a **full entity snapshot**. Monitoring must understand `operation type`, `base_version`, `change_sequence`, snapshot rebuild policies, and tombstone semantics; a test on a **full row** may PASS while the production CDC assembler is broken.

### 21.5. Schema Evolution Can Legitimately Shift Metrics

When schema V1 evolves to V2, e.g., adding a new optional field, the null rate may rise due to older records. Segment by `schema_version` and run **contract/migration tests** to confirm expected behavior. Do not blindly silence null-rate alerts; review the **business meaning of the change** and version the baseline.

### 21.6. An Empty Population Can Be Valid, Not Automatically FAIL

A holiday genuinely has **0 expected orders** per a trustworthy manifest. `0 captured/0 expected` is not **100% coverage via arithmetic division**. States can be:

```text
source_scope_state = VALID_EMPTY
manifest_state     = FINALIZED
coverage_pct       = N/A
release_gate       = PASS only if empty is allowed by business policy
```

If there is no manifest and the raw table is empty, the state must be **UNKNOWN**, not VALID_EMPTY. A good monitoring system distinguishes **scheduled no-activity** from a **pipeline losing its source**.

## 22. Distribution Drift, Anomalies, and What Tests Do Not Catch Automatically

### 22.1. Schema Tests Pass While Distribution Shifts

Suppose `payment_method` has three valid values. Tests checking `IN ('CARD','BANK','WALLET')` all PASS. Yet production proportions shift:

| Payment method | Approved Baseline | Today |
| --- | ---: | ---: |
| CARD | 50% | 90% |
| BANK | 30% | 7% |
| WALLET | 20% | 3% |

No out-of-domain values exist, yet **distribution drift** occurred. Causes may be a campaign, business product change, a dropped input channel, or a mapping bug. Observability detects **changes needing investigation**, while supplemental tests/invariants can enforce **business expectations** if an authoritative policy exists.

### 22.2. Data Profiling Is a Measurement Foundation, Not an Automatic Verdict

A per-run profile includes:

```text
record_count
distinct entity_count
missing/null/empty fraction
min/max and quantiles
top values and category mix
distribution histogram
reference-match rate
late-arrival fraction
duplicate business key groups
```

Metrics must retain **denominator, source coverage, sampling method, and as-of**. If today's profile only covers 60/100 captured records, the histogram may shift solely because the 40 missing source records have a different distribution. Check **source population compatibility** before analyzing drift.

### 22.3. Common Drift Measurements

| Data Type | Illustrative Measurement Tools | Caution |
| --- | --- | --- |
| Numeric continuous | Quantile shifts, histogram distance, KS-style comparisons | Requires sample/frame assumptions |
| Categorical | Chi-square-style tests, Jensen–Shannon divergence | Sensitive to category grouping/smoothing |
| Missingness | Null/missing rate deltas by field/source | Skewed if schema/mix changes |
| Cardinality | Distinct key counts, duplicate groups | Do not use approximate cardinality in place of mandatory uniqueness |
| Time series | Seasonal residuals, rolling baselines | Do not build seasonal models from 2–3 points |
| Embeddings/text | Drift by embedding/semantic buckets | Model/reference versions must be pinned |

Do not apply one universal threshold to all distributions. Tests like KS/chi-square depend on **n, assumptions, and multiple testing**; a small p-value does not directly indicate business severity. Scanning thousands of fields/histograms hourly without multiple-comparison adjustments generates many false alarms.

### 22.4. Data Drift vs. Concept Drift vs. Pipeline Drift

- **Data/distribution drift:** `P(X)` changes, e.g., country mix.
- **Concept drift:** the relationship between `X` and the target/label changes, requiring ground truth to confirm; cannot be inferred from input histograms alone.
- **Pipeline/measurement drift:** parser, schema mapping, reference snapshot, sampling, or measurement logic changes, altering metrics even when business reality is unchanged.

In DATA_QUALITY, before concluding "user data changed", verify **measurement version and source frame**. A post-deploy drop in null rate could mean the code is **dropping NULL rows**, not that the source improved.

### 22.5. Alerts Must Be Verified Against Authoritative Sources

For example, country mix suddenly loses country B:

1. Check manifests and expected partitions by country.
2. Compare source deliveries and ingestion.
3. Check schema/mapping versions and reference versions.
4. Inspect authorized raw samples in B.
5. Determine whether an approved campaign or operational change occurred.
6. If it is a mapping/filter bug, create a regression test with **country B expected**.

Do not merely widen baseline thresholds to silence the alert before knowing why a segment vanished.

## 23. Monitoring Must Test Itself

### 23.1. "Who Monitors the Monitoring System?"

Failure modes:

| Monitor Failure | Effect | Control |
| --- | --- | --- |
| Collector stops | Last-known green persists | Missing-scrape/heartbeat probes, unknown state |
| Metrics emitted from cache | Stale numbers look fresh | Source event timestamp/as-of/collector ingest timestamp |
| Actual count used as expected | 40 missing hidden | Approved independent source manifest |
| Rule dropped from config | No more FAILs from that rule | Expected rule inventory/version checks |
| Dataset label changes post-deploy | Time series splits, alerts fail to read | Stable metric labels/version migration |
| High-cardinality source IDs | Metrics backend overloaded/drops series | Bounded labels, evidence drill-down |
| Incorrect timezone | Alerts miss deadlines | Explicit timezone/calendar tests |
| Missing metrics zero-filled | Unknown becomes 0 errors | Null/unknown semantics |
| Duplicate retries inflate | Counts inflated | Distinct source identities + attempt metrics |
| Telemetry ingest fails | Pipeline healthy but monitor blind | End-to-end synthetic probes + collector alerts |
| Metric parser changes unit | ms read as s | Unit contract/versioning tests |
| Looking only at p95 | Critical outliers masked | Critical path max/oldest age and per-source evidence |

### 23.2. Synthetic Canaries and End-to-End Probes

A separately tagged canary can flow through:

```text
known synthetic input
  -> expected producer event/manifest
  -> durable ingestion
  -> expected validation outcome
  -> evidence write
  -> metrics/alerts path
```

If the canary does not appear, the pipeline or monitor may be broken. **Do not let synthetic records flow into unsegregated production data products**; use a test namespace/canary flag, enforce access controls, and obtain approval if any business impact is possible.

### 23.3. Test Alert Logic Like Code

Example:

```text
Given:
  finalized manifest expected=100
  captured distinct=60
  sampled_at > expected_complete_by

Then:
  DQ_SOURCE_COVERAGE_BELOW_DEADLINE alert fires
  owner=source_ingestion_oncall
  release=NOT_ELIGIBLE_FINAL
```

Mutation tests:

```text
missing 40 + duplicate 40 attempts -> alert still fires
all records PASS but 2 rules not evaluated -> alert still fires
collector stale -> status UNKNOWN, not HEALTHY
valid empty manifest expected=0 -> N/A per policy, not divide-by-zero
one critical confirmed FAIL -> block even if SLO percentage high
```

These tests confirm the **monitor computes and alerts correctly**, while production monitoring tracks **real sources**. Both are required.

### 23.4. Defining Telemetry Reliability

A self-monitoring SLI set:

```text
metric_collection_success_pct
metric_sample_age_p95
missing_expected_metric_series_n
label_cardinality_by_metric
reference/evidence artifact accessibility
alert_delivery_and_ack_latency
telemetry_ingest_dedup_conflicts
```

Monitoring queries are also software: they can have bugs, break denominators, or mishandle NULLs. **Version queries, test them with intentional missing/duplicate fixtures, verify SQL–Java parity, and retain run reports.**

## 24. Security, Sensitive Data, and Retention in Observability

### 24.1. Increasing Observability Does Not Mean Copying All Data

A data pipeline containing names, emails, addresses, national IDs, or financial data may need error monitoring. If every FAIL writes full raw payloads into logs, traces, or metrics, observability becomes a **copy of sensitive data with weaker controls than the original source**.

| Object | Risk | Control |
| --- | --- | --- |
| Metrics labels | PII/record ID exposure and high cardinality | Bounded categorical labels, aggregate by approved tenant/region |
| Alert body | Raw bad values sent to broad channels | Reason code + counts + restricted evidence ref |
| Logs/traces | Exceptions carrying payloads, tokens, or SQL params | Sanitization, field allowlists, secure tracing |
| Raw source evidence | Overly broad access | Object versioning + RBAC/ABAC + access audit |
| Golden monitoring fixtures | Production data retained beyond policy | Synthetic/redacted, retention approvals |
| Dashboard exports | Easy download/sharing outside org | Access controls, export audit, minimal detail |
| DLQ/quarantine | Error source copies held indefinitely | Bounded retention + source refs + deletion lifecycle |
| Long-lived storage | Permission drift after schema/team changes | Periodic access review, classification, and lifecycle |

### 24.2. An Alert Without Raw Payloads

```json
{
  "alert_id": "DQ-SOURCE-GAP-20261209",
  "data_product": "orders_daily",
  "source_day": "2026-12-09",
  "policy_version": "dq-ops-demo-v1",
  "expected_source_n": 100,
  "captured_source_n": 60,
  "missing_source_n": 40,
  "evaluation_pending_source_n": 2,
  "source_manifest_ref": "restricted:source-manifest/orders/2026-12-09/v1",
  "evidence_ref": "restricted:reconciliation/orders/2026-12-09",
  "severity": "CRITICAL",
  "owner_role": "source_ingestion_oncall"
}
```

This alert suffices to open and route an incident; authorized investigators open detailed evidence. Even source references and dataset names can be sensitive in some organizations, requiring authorization by data product/tenant.

### 24.3. Do Not Use PII Hashes as "Default Anonymization"

Deterministic hashes of emails/phones can be brute-forced via dictionary attacks. When linking record-level findings across runs, prefer **restricted source identities**, authorized tokenization, or HMAC with proper key policies and risk review. **Do not** publish PII hashes as general metric labels and call them safely anonymized.

### 24.4. Retention Differs Between Metrics and Evidence

```text
High-resolution metrics -> short retention, aggregations/rollups
Alert/incident history   -> policy retention for audits
Raw source              -> source/classification retention
Validator artifacts     -> evidence retention, access rights
Golden fixtures         -> test-data retention/approval
Source replays          -> broker/log retention and legal basis
```

If raw data expires per policy, an old incident may retain only **aggregate evidence**; do not promise **exact raw byte replay**. Keeping evidence longer requires explicit authority, minimization, and data lifecycle controls, not automatic extension.

### 24.5. Separating Permission to Change Thresholds vs. Release Approval

An operator permitted to raise an alert threshold to reduce noise **does not necessarily** have authority to:

- Modify business hard gates.
- Delete expected source IDs/required rules.
- Update golden baselines to match new outputs.
- Convert unknown into PASS.
- Allow an incomplete data product to publish FINAL.

Separate permissions for **monitor configuration**, **rule/policy version approval**, **incident remediation**, **data product release**, and **audit review**. Every policy change needs a version, owner, effective time, and evidence.

## 25. Common Mistakes and Fixes

| Mistake | Why It Is Wrong | Replace With |
| --- | --- | --- |
| "CI PASS means production data is good" | Fixtures do not cover live sources | Tests + source/DQ operational observability |
| "Zero FAILs means 100% clean" | Data or rule evaluations may be missing | Expected frame and full coverage |
| "COUNT(raw rows)=COUNT(manifest)" | Duplicate attempts can mask missing items | Distinct identities, bidirectional anti-joins |
| "Worker is alive so pipeline finished" | Heartbeat only measures liveness | Capture+validation+publication readiness |
| "Process exit 0 is quality PASS" | Job success does not reflect defects | Separate outcome/evidence/release gates |
| "DQ FAIL=0 means rules ran" | Rules may be disabled/skipped | Expected required-rule manifest |
| "Missing data is invalid data" | Record has not arrived for evaluation | Source gap/unknown, not source-invalid |
| "Reference timeout means customer invalid" | Slow dependency, not bad source | REFERENCE_NOT_READY/EVALUATION_ERROR |
| "Stale metric sample still green" | Last-known value is not live | Monitor-of-monitor, unknown state |
| "0/0=100% completeness" | Undefined denominator or valid empty | N/A/UNKNOWN with source evidence |
| "A day with no data is an incident" | Could be a scheduled holiday/no-op | Producer/calendar commitment |
| "Volume spike is an error" | Valid campaign/business shift | Drift alert → triage/segmentation |
| "No volume drift means accuracy is fine" | Mapping can silently corrupt values | Accuracy/reference reconciliation |
| "Stable min/max is enough" | Misses missing partitions/categorical drift | Population and distribution metrics |
| "Using pass rate on captured as full quality" | Selection bias when hard records go missing | Conclusive coverage + invalid separately |
| "99% SLO allows missing a critical record" | Business hard gate may be 100% | SLO ≠ release gate |
| "Alert fired so block all data" | Anomaly is not always a data defect | Severity/verified impact/approved policy |
| "No alert fired so safe to publish" | Alert threshold differs from final gate | Independent release gate |
| "All ratios can sum into one quality score" | Different grains/denominators/units | Versioned dimension metrics & gates |
| "Low p95 means all records are timely" | Masks critical tail and missing/censored | Oldest pending, coverage, critical max |
| "Fresh source timestamp means all events arrived" | Max event_time does not prove coverage | Manifest/sequence/window completeness |
| "Fetch lag=0 means DQ lag=0" | Fetched but still awaiting validation | Durable validation progress |
| "Offset delta = exact record count" | Kafka gaps/multiple items per message | Ledger and declared grain/semantics |
| "Put record IDs in metric labels for debug" | High cardinality/PII | Restricted evidence drill-down |
| "Suppress alerts by deleting rules" | Dangerously alters denominator | Review thresholds, tune signals, keep required gates |
| "Delete historical incidents after backfill" | SLA breach still occurred | Versioned event history and corrections |
| "Just add workers when DQ lags" | Reference/DB may bottleneck worse | Profile bottleneck, bounded concurrency |
| "One dashboard replaces logs/evidence" | Cannot reconstruct sources and versions | Metrics+traces+lineage+artifacts |
| "Rule version doesn't matter" | Outcomes can change when config changes | Versioned rule/policy/reference |
| "Histogram drift is concept drift" | No target relationship ground truth | Measure `P(X)` and `P(Y|X)` properly by scope |
| "A few baseline points suffice statistically" | Lacks seasonality/uncertainty | Comparable history and minimum samples |
| "Apply dataset-level rule per record" | Wrong grain distorts error count | Expected scope/metric-specific checks |
| "Count findings instead of affected records" | One record can have multiple violations | DISTINCT source key vs finding count |
| "Use actual as expected" | Whole missing partition becomes invisible | Authoritative independent manifest |
| "Let monitor auto-tune policy without audit" | Shifting thresholds break historical comparability | Policy version/approval trail |
| "Green golden tests mean live monitor is healthy" | Collector/probes can fail | Independent telemetry health tests |
| "Healthy collector means numbers are right" | Measurement/query can have bugs | SQL/Java parity and synthetic missing/duplicate tests |
| "Raw ref text proves bytes" | Ref can be wrong/expired | Object version/digest/access verification |
| "Put raw payload in every alert" | Privacy/data breach | Sanitized reason + restricted evidence |
| "Treat provisional data as FINAL" | Consumer misreads assurance level | Scope label, restrictions, correction plan |

## 26. Test Suite for Combined Testing and Observability

The table below tests not only **data rules**, but also **denominators, metadata, incident detection, release policy, and monitoring itself**. Each case needs a scope/fixture/rule version and an independent expectation.

| Test | Scenario | Expected Result |
| --- | --- | --- |
| T01 | CI unit/golden test of validator PASSes | Only confirms behavior in fixture, does not auto-PASS production |
| T02 | Golden has customer NULL expected FAIL, candidate returns PASS | Regression test FAILs even if job exits with code 0 |
| T03 | All-positive test inputs, engine always PASSes | Missing negative-case coverage detected |
| T04 | Day 07 manifest expected 100, captured 100 | Source coverage 100/100 |
| T05 | Day 08 manifest expected 100, captured 100 | Source coverage 100/100; DQ still has 2 FAILs |
| T06 | Day 09 manifest expected 100, captured 60 | Source coverage 60%; do not declare source complete |
| T07 | Day 09 has 61 deliveries due to one retry | Distinct captured=60, extra attempt=1 |
| T08 | Missing 40 records + 40 duplicate delivery attempts | Attempt count may equal 100, yet capture coverage remains 60% |
| T09 | Manifest declared 100, but expected ID list only has 99 | Manifest inventory reconciliation FAILs |
| T10 | Source delivered ID outside manifest | Reverse anti-join reports UNEXPECTED_SOURCE |
| T11 | Same source ID/version but different raw digest | Integrity/conflict incident, no silent dedup |
| T12 | Day 07 has two required rules for all 100 source IDs | Expected rule pairs=200, conclusive=200 |
| T13 | Day 08 has 2 critical FAILs | BLOCKED_CONFIRMED_QUALITY_FAILURE despite full capture |
| T14 | Day 09 has 58 fully conclusive sources | Full record coverage 58/100 |
| T15 | Day 09 has 118 conclusive rule pairs | Conclusive pair coverage 118/200 |
| T16 | Day 09 has 40 missing records × 2 required rules | 80 NOT_EVALUATED expected pairs |
| T17 | Day 09 has 1 EVALUATION_ERROR, 1 REFERENCE_NOT_READY | 2 non-conclusive pairs, not source FAIL |
| T18 | Day 09 has 0 verified FAILs | Do not report whole source valid; 42 expected records remain not fully conclusive |
| T19 | Day 09 pass rate on 58 conclusive records | 100% observed, clearly showing 58% coverage |
| T20 | Required rule omitted from executor | Expected-rule LEFT JOIN reports missing |
| T21 | One rule PASS emitted twice, other rule missing | Missing+duplicate, do not treat total 2 results as full |
| T22 | Actual rule version differs from policy | INCOMPLETE_EVIDENCE/RULE_VERSION_MISMATCH |
| T23 | PASS result lacks evidence ref | Not treated as trusted conclusive |
| T24 | Evidence ref exists, but artifact bytes missing | Artifact verifier blocks release-grade PASS |
| T25 | NOT_APPLICABLE lacks scope/applicability evidence | Do not use to fill coverage |
| T26 | Reference version changes after rule ran | Context/integrity review or migration test |
| T27 | Worker heartbeat 20 seconds old | Worker liveness FRESH at sample, does not prove source complete |
| T28 | Collector heartbeat 10 seconds old | Monitor FRESH_AT_SAMPLE, does not prove currently live |
| T29 | Collector sends no telemetry for 40 minutes | UNKNOWN/MONITOR_STALE, not last-known green |
| T30 | Worker health good, yet 40 source IDs missing | SOURCE_COMPLETENESS incident |
| T31 | Queue depth=0, yet 40 sources never sent | Do not declare DQ pipeline done |
| T32 | Fetch/broker lag=0, yet DQ validation pending | Fire validation lag/coverage alert |
| T33 | Latest raw data 115 minutes old in daily batch | Do not auto-flag freshness breach outside release schedule |
| T34 | Source deadline 01:00, at 02:00 capture 60/100 | SOURCE_COMPLETENESS_SLO_BREACH |
| T35 | At 00:30 capture 60/100, deadline 01:00 | IN_PROGRESS; alert on forecast, do not declare past-due breach |
| T36 | Source arrives completely at 01:10, deadline 01:00 | Current coverage 100%, historical lateness breach retained |
| T37 | Source manifest still DRAFT | Do not calculate official 100% when expected frame unfinalized |
| T38 | Holiday expected 0 with valid evidence | Coverage N/A, source state VALID_EMPTY per policy |
| T39 | No manifest, raw=0 | UNKNOWN, do not assume valid empty |
| T40 | Confirmed rule FAIL alongside many pending required rules | BLOCK and retain pending counts |
| T41 | One critical source partition missing, yet aggregate 99.9% | Hard gate may BLOCK even if overall SLO met |
| T42 | Volume spike anomaly due to valid campaign | Alert for review, do not auto-tag data FAIL |
| T43 | Flat volume, wrong currency mapping | Accuracy/validity checks catch even while volume SLI is green |
| T44 | Tenant mix shift raises global null rate | Segment by tenant/schema, do not infer global defect |
| T45 | Baseline has only two days | Do not claim statistical significance/seasonality |
| T46 | Add 100 metrics with each record ID as label | High-cardinality/security test FAILs |
| T47 | Traces print error raw payload containing PII | Privacy gate BLOCKs |
| T48 | Fresh producer event-time, yet missing earlier sequence | Do not use max `event_at` as source completeness proof |
| T49 | Stream has offset gaps/compaction | Do not subtract offsets and call it exact business records |
| T50 | CDC PATCH only contains city field | Do not flag all other full-snapshot fields as missing |
| T51 | Schema V2 adds new optional field | Version-aware baseline; do not auto-flag business regression |
| T52 | Reference timeout causes 500 pending | Group incident by dependency, retain record-level evidence |
| T53 | Backfill completes Day 09 data on Day 11 | New run/correction, retain historical breach |
| T54 | Monitor zero-fills missing metric series | Do not interpret unknown=0 failures |
| T55 | Alert query uses COUNT(*) instead of DISTINCT source key | Retry/missing fixture catches the bug |
| T56 | Alert rule version changed without approval | Governance/version audit FAILs |
| T57 | SLO alert slow, yet final gate already FAILed | Publication BLOCKed independently of alert threshold |
| T58 | Partial result exported provisionally with label/permissions | Permitted consumers only, re-evaluation/expiry plan |
| T59 | Provisional output treated as FINAL by downstream settlement | Release/consumer contract incident |
| T60 | Empty batch allowed by source calendar | No false alert if evidence exists |
| T61 | Production data quality test emits FAIL | Collected as signal by run/scope, does not alter source manifest |
| T62 | Business rule disabled causing observed FAIL rate to drop | Expected rule inventory/coverage alert |
| T63 | Metric collector stale while business rules still PASS | Source quality and monitor health are two independent axes |
| T64 | Same rule metrics in different units (% vs fraction) | Unit contract/parser tests prevent 100x threshold errors |
| T65 | Incident lacks evidence ref/owner | Alert/actionability test FAILs |
| T66 | One source has 3 rule findings | 1 affected source, 3 findings, do not confuse denominators |
| T67 | Data product released on 98% weighted score despite critical FAIL | Hard gate precedence BLOCKs |
| T68 | Alert resolves because metric completely disappeared | Monitor stale alert, do not auto-resolve incident |
| T69 | Kafka message holds 3 business items | Record grain clarifies offset vs items, do not count as one |
| T70 | System reports healthy after restart, yet checkpoint mismatches | Source/DQ durable ledger reconciliation catches it |

### 26.1. Operational Invariants to Check Continuously

```text
For each finalized source manifest:
  all expected source identities are either captured
  or explicitly reported missing with evidence.

For each required applicable rule:
  an absent result never becomes PASS;
  a dependency error never becomes source-data FAIL.

For each monitoring sample:
  metric grain, denominator, cutoff, rule and source
  versions are recorded and consistent.

For each reported healthy pipeline:
  liveness does not imply source/DQ readiness.

For each final publication:
  required source, quality, window, evidence and
  approval gates have been evaluated.

For each incident remediation:
  new observations correct current status without
  overwriting historical breach evidence.
```

### 26.2. Checking SQL/Java Parity

Both implementations in this lesson must yield identical results at the **same grain/scope**:

```text
day 2026-12-07:  expected 100, captured 100, full 100, FAIL 0
day 2026-12-08:  expected 100, captured 100, full 100, FAIL 2
day 2026-12-09:  expected 100, captured  60, full  58, FAIL 0

09/12 rule pair audit:
  expected pair total = 200
  conclusive pairs    = 118
  non-conclusive emitted pairs = 2
  not evaluated pairs = 80

09/12 delivery attempts = 61
09/12 distinct captured  = 60
```

This is **logic reconciliation of the fixture**, not proof that raw source/reference bytes were independently verified or that all six DQ dimensions were evaluated. SQL/Java demonstrate verification through practice; applying to production requires real execution testing, integrity verification, policy approvals, and authoritative source systems.

## 27. Practice Exercises

### 27.1. Scenario A — Distinguishing Tests, Metrics, and Decisions

1. A golden test verifying `CUSTOMER_REQUIRED(NULL)=FAIL` passes. What does this prove? Does it prove today's production source received all orders?
2. A pipeline ingests 100 records and the job status is SUCCESS. What additional evidence is needed to conclude the data is ready for release?
3. A production DQ rule runs daily. Is that a **test** or **observability**? Explain its role in both systems.
4. Why can `0 FAIL` be true while the data product is still incomplete?
5. Distinguish `EVALUATION_ERROR` from `FAIL`; who should act first?
6. Explain why a +300% volume spike alert is not sufficient grounds to mark business data invalid.
7. A system has a dashboard, but stores neither expected source manifests nor lineage. What is the biggest blind spot?
8. Distinguish **worker liveness**, **DQ readiness**, and **final publication eligibility** with an example.

### 27.2. Scenario B — Calculating from the Three-Day Fixture

Assume all manifests are FINALIZED and policy mandates two required FULL_CENSUS rules per source record:

9. On 12/07, how many expected sources, captured sources, fully conclusive sources, and confirmed failures are there?
10. On 12/08, how many complete-pass records and complete-fail records are there?
11. On 12/09, how many expected rule pairs exist? How many actual rule results were emitted?
12. Out of 200 expected rule pairs on 12/09, how many are PASS, NOT_EVALUATED, EVALUATION_ERROR, and REFERENCE_NOT_READY?
13. Calculate source capture coverage and full conclusive DQ coverage for 12/09.
14. Calculate the observed pass rate on fully conclusive records for 12/09. Why must this not be called the validity of all 100 expected records?
15. The 61 delivery attempts on 12/09 correspond to how many distinct source IDs and how many extra delivery attempts?
16. 12/09 is missing 40 source IDs and has 2 captured pending: why not say "42 records FAIL"?
17. Suppose 40 extra attempts of source ID 042 arrive, making `COUNT(attempts)=100`; does coverage change?
18. With 100 expected sources, one rule PASSes on 60 source records and the second rule does not run, yielding 60 total result rows. Can you report 60% full DQ coverage? Why?

### 27.3. Scenario C — SQL Reconciliation

19. Write PostgreSQL to find **expected source identities without raw_durable deliveries** on 12/09.
20. Write SQL to count attempts and distinct source identities by `source_day`, computing `extra_attempt_count`.
21. Write SQL to find **duplicate delivery source keys** and retain attempt IDs.
22. Write SQL to list required record–rule pairs that are **non-conclusive** on 12/09 using the `dq_mon_expected_pair_audit` view.
23. Write SQL to count complete and incomplete records at the **record grain** from `dq_mon_record_audit`.
24. Write SQL to detect raw deliveries **outside the source manifest**.
25. Write SQL to check where **manifest declared count differs from expected ID list count**.
26. If one rule has two result emissions while another rule is missing, which check catches both and why is `COUNT(*)` insufficient?

### 27.4. Scenario D — SLI/SLO, Freshness, and Alerts

27. The 12/09 source deadline is `2026-12-10 01:00 UTC`. At `02:00 UTC` only 60/100 sources are present; how is the SLO classified? What if at 00:30 the same 60/100 are present?
28. A worker heartbeat at 01:59:40 and a monitor sample at 02:00 have what age in seconds? What does it prove?
29. `latest_raw_ingest_at` is 00:05 in a daily batch and sampled at 02:00. What is the measured lag in minutes? Is it automatically an SLA violation?
30. A monitor last received metrics at 01:00 and it is now 03:00; the dashboard still shows green. What state/signal is needed?
31. A source capture SLO is ≥99.5%, but the business gate requires 0 missing **critical** source IDs. If capture is 99.7% with one critical ID missing, can final publish proceed?
32. Why separate producer, ingest, validator, and publisher delays instead of using a single generic "freshness"?
33. A stream lacks an upfront countable manifest. Which signals would you choose to monitor completeness/freshness without inventing an expected count?
34. With an 8-week baseline for the same Tuesday, how do you account for holidays/campaigns before firing a drift alert?

### 27.5. Scenario E — Operations and Trustworthy Observability

35. Source schema V2 adds an optional field, causing the null rate to rise. Does this definitely mean data degraded? What must be checked?
36. A producer sends a CDC `PATCH` containing only one field. Why can a completeness rule designed for full snapshots raise false errors?
37. A missing-source incident is backfilled on 12/11. How do you accurately display current state and the historical SLO breach?
38. A monitoring metric carries each `customer_id` as a label and alerts print raw payloads. What are the risks and what should replace them?
39. A KPI improves after a required rule is disabled. How do tests and observability work together to detect this?
40. Propose a minimal incident report for 12/09 distinguishing source gap, evaluation gap, heartbeat health, reference status, owner, evidence, and publish eligibility.

## 28. Guided Answers and Explanations

### 28.1. Answers A — Questions 1–8

1. Only proves the **validator candidate handles NULL properly for the golden test and rule version under test**. Does not prove today's production source has all records/partitions or valid reference state.
2. Requires **expected source manifest, identity coverage, required-rule manifest, conclusive results/evidence, critical gates, source/reference versions, timeliness cutoff, publication approval**. `job SUCCESS` is merely an execution signal, not a business DQ verdict.
3. **Both, serving different roles:** When applying a rule to a scope and checking PASS/FAIL conditions, it is a **data quality check/test**. When storing outcomes, trends, coverage, timestamps, and alerts across runs, it becomes an **observability signal**. Observability also needs other source/lineage/telemetry data.
4. Out of 100 expected records, perhaps only 60 were captured and two remain unevaluated; unarrived records **have no rule results to FAIL**. `0 detected FAIL` differs from `0 true failures across the whole population`.
5. `FAIL` is a **measured data violation**; `EVALUATION_ERROR` is an **error while attempting to evaluate**. For EVALUATION_ERROR, investigate the evaluator/dependency and retry safely; do not automatically mark the source invalid. If a verified critical FAIL exists on another record, the gate may BLOCK immediately.
6. A volume surge can come from campaigns, holidays, or legitimate customer growth. Check source/contract, event mix, business calendar, accuracy, and impact; an anomaly only triggers triage.
7. Blind to **data that never arrived** and unable to trace **affected sources/consumers**. A `0 invalid` dashboard can stay green when a partition vanishes; cannot route to the right owner/root cause.
8. Regular worker pings ⇒ **liveness**. Yet expected100/captured60 ⇒ **readiness FAIL/UNKNOWN**. Final gate requires source, required rules, evidence, approval ⇒ **not eligible** despite healthy heartbeats.

### 28.2. Answers B — Questions 9–18

9. 12/07: **100 expected**, **100 captured**, **100 fully conclusive**, **0 confirmed failures**, 100 complete PASS.
10. 12/08: **98 complete-pass records**, **2 complete-fail records**; all 100 are fully conclusive.
11. **100×2=200 expected rule pairs**, **60×2=120 actual rule result emissions** (a raw retry did not generate an extra DQ result in the fixture).
12. **118 PASS**, **80 NOT_EVALUATED**, **1 EVALUATION_ERROR**, **1 REFERENCE_NOT_READY**, **0 FAIL** on 12/09. Total `118+80+1+1=200` expected pair states.
13. Source capture `60/100=60%`; fully conclusive DQ `58/100=58%`. Denominator comes from the expected source manifest, not 60.
14. `58/58=100%` over the **58 fully conclusive**. Since 42 expected sources lack a full verdict (40 unarrived, 2 inconclusive), the evaluated subset may not represent the entire population.
15. **60 distinct IDs**, **1 extra delivery attempt**; do not call it 61 source orders. Extra attempt=61−60=1 because every attempt in the fixture is durable within the same source scope.
16. **40 missing sources** have no payload to evaluate, **2 captured** are validator/reference pending. They are **not fully evaluated**, not confirmed FAIL. Assign separate reason codes and owners.
17. Coverage remains **60/100=60%**. Increasing attempts for one logical key does not create new expected source identities; if the same key has different payloads, investigate integrity.
18. **No**. There are 60 required results for one of the two rules across 60 records, yet **no record has both rules**, so full DQ coverage is **0% of 100 expected**; pair conclusive coverage is **60/200=30%** if all 60 outcomes are conclusive with valid evidence. These are two different metrics.

### 28.3. Answers C — Questions 19–26

19. Expected→raw anti-join:

```sql
SELECT e.source_record_id,e.source_version_id
FROM dq_mon_expected_source_ids AS e
LEFT JOIN (
    SELECT DISTINCT
        dataset_id,source_day,
        source_record_id,source_version_id
    FROM dq_mon_raw_deliveries
    WHERE raw_durable
) AS d
  ON d.dataset_id=e.dataset_id
 AND d.source_day=e.source_day
 AND d.source_record_id=e.source_record_id
 AND d.source_version_id=e.source_version_id
WHERE e.dataset_id='orders_daily'
  AND e.source_day=DATE '2026-12-09'
  AND d.source_record_id IS NULL;
```

Expected **40 IDs** from 061 to 100.

20. Separating raw attempts and distinct logical keys:

```sql
SELECT
    source_day,
    COUNT(*) AS delivery_attempt_n,
    COUNT(DISTINCT (
        source_record_id,source_version_id
    )) AS distinct_source_n,
    COUNT(*) - COUNT(DISTINCT (
        source_record_id,source_version_id
    )) AS extra_attempt_n
FROM dq_mon_raw_deliveries
WHERE dataset_id='orders_daily'
  AND raw_durable
GROUP BY source_day
ORDER BY source_day;
```

Expected on 12/09 is `61/60/1`.

21. Counting duplicate keys:

```sql
SELECT
    source_record_id,source_version_id,
    COUNT(*) AS n,
    ARRAY_AGG(attempt_id ORDER BY attempt_id)
        AS attempt_ids
FROM dq_mon_raw_deliveries
WHERE dataset_id='orders_daily'
  AND source_day=DATE '2026-12-09'
GROUP BY source_record_id,source_version_id
HAVING COUNT(*) > 1;
```

Expected `O-20261209-042` with `A1` and `A2`; proving an identical retry requires comparing real raw versions/digests.

22. From expected pair audit:

```sql
SELECT source_record_id,rule_id,audited_outcome
FROM dq_mon_expected_pair_audit
WHERE dataset_id='orders_daily'
  AND source_day=DATE '2026-12-09'
  AND audited_outcome NOT IN ('PASS','FAIL')
ORDER BY source_record_id,rule_id;
```

Expected **82 rows**, at the **pair grain**, not 82 source records.

23. From record-level audit:

```sql
SELECT
    COUNT(*) AS expected_source_n,
    COUNT(*) FILTER (
        WHERE captured AND fully_conclusive
    ) AS full_dq_n,
    COUNT(*) FILTER (
        WHERE NOT captured
    ) AS missing_source_n,
    COUNT(*) FILTER (
        WHERE captured AND NOT fully_conclusive
    ) AS evaluation_pending_n
FROM dq_mon_record_audit
WHERE dataset_id='orders_daily'
  AND source_day=DATE '2026-12-09';
```

Expected `100/58/40/2`. Counting at the distinct record grain avoids multiplying results across two rules.

24. Raw→expected anti-join:

```sql
SELECT DISTINCT
    d.source_record_id,d.source_version_id
FROM dq_mon_raw_deliveries AS d
LEFT JOIN dq_mon_expected_source_ids AS e
  ON e.dataset_id=d.dataset_id
 AND e.source_day=d.source_day
 AND e.source_record_id=d.source_record_id
 AND e.source_version_id=d.source_version_id
WHERE d.dataset_id='orders_daily'
  AND d.source_day=DATE '2026-12-09'
  AND d.raw_durable
  AND e.source_record_id IS NULL;
```

Expected 0 rows. If source 101 arrives outside the manifest, do not use it to offset other missing IDs.

25. Comparing declared vs. listed:

```sql
SELECT
    d.source_day,d.expected_source_record_n,
    COUNT(e.source_record_id) AS expected_id_n
FROM dq_mon_source_days AS d
LEFT JOIN dq_mon_expected_source_ids AS e
  ON e.dataset_id=d.dataset_id
 AND e.source_day=d.source_day
WHERE d.dataset_id='orders_daily'
GROUP BY d.source_day,d.expected_source_record_n
HAVING d.expected_source_record_n
    <> COUNT(e.source_record_id);
```

Expected 0 rows in the fixture; manifest authority must still be verified.

26. `dq_mon_rule_actual_rollup` reports `emission_n>1` for duplicate logical keys; `dq_mon_expected_pair_audit` starts from the expected rule matrix and flags rules without results. `COUNT(*)` may equal 2 even when those are **two emissions for the same rule**, rather than 2 different required rules.

### 28.4. Answers D — Questions 27–34

27. At **02:00**, past the **01:00** deadline, capture 60/100 ⇒ **SOURCE_COMPLETENESS_SLO_BREACH**. At **00:30**, still before the deadline ⇒ `IN_PROGRESS`; a predictive risk alert may fire, but do not call it an overdue breach.
28. `02:00−01:59:40=20 seconds`. Proves the worker recently emitted a heartbeat (liveness within sample context); does not prove all data was received or evaluated.
29. `02:00−00:05=115 minutes`. That is elapsed time from last raw ingest to sample. A daily batch **does not require continuous events every few minutes**; determining a violation requires checking source schedule/deadline, expected IDs, and freshness SLI type.
30. Report **MONITOR_STALE/UNKNOWN** based on last metric collection age, alert the collector or telemetry pipeline owner; do not use last-known green as live status.
31. **No**, if critical source identity is a mandatory hard gate. `99.7%` meets the overall SLO yet can still **FAIL the release gate** that mandates zero missing critical data.
32. Producer lag needs the producer owner; ingest lag needs the broker/consumer owner; validation lag needs the evaluator/reference owner; publish lag needs the release/sink owner. Merging into one freshness number obscures root cause and accountability.
33. Monitor **producer heartbeat/rate, broker sequence/offset commitments, raw and validated progress, source partitions, watermarks, oldest pending age, consumer lag, and downstream publish lag**. Document offset/unit semantics; do not infer expected volume from actuals.
34. Use **comparable seasonal windows** matching weekday, tenant/schema, calendar/holiday/promotion annotations, source availability, baseline version, and minimum sample size. Anomaly scores must be verified against source/contract before concluding a business defect.

### 28.5. Answers E — Questions 35–40

35. Not necessarily. A new optional field can legitimately yield nulls/missing values in source V1 or reflect a schema mix shift. Check **schema version/migration tests, segmentation, field presence semantics, and business contracts**, rather than unconditionally raising alert thresholds.
36. A PATCH carries only **deltas**, not a full entity snapshot; absent fields may remain unchanged from the base version. Need CDC operation/sequence/merge semantics and check completeness **after assembling the full version**.
37. Create a **new run/as-of correction** showing current completeness=100% if evidence passes, while retaining the **breach event/metric at the 01:00 deadline on 12/10** and recovery timestamp. Do not overwrite historical numbers to make SLOs look prettier.
38. Record IDs in metric labels cause **cardinality explosions** and can expose PII; raw payloads in alerts leak data. Use **aggregate metrics with bounded dimensions, sanitized reason codes, restricted refs, and audit/RBAC** for drill-down.
39. **Tests:** golden/manifest tests require the required rule to keep running and emit the right outcomes. **Observability:** compare expected rule inventory/coverage, rule versions, total conclusive pairs, and skipped/error counts across runs. A drop in FAIL rate while required results go missing must trigger a **suspicious coverage regression** alert, not "quality improved".
40. Example scoped incident report:

```json
{
  "incident_id": "INC-DQ-20261209-01",
  "data_product": "orders_daily",
  "source_day_utc": "2026-12-09",
  "observed_as_of": "2026-12-10T02:00:00Z",
  "producer_manifest_state": "FINALIZED",
  "source_manifest_ref": "restricted:source-manifest/orders/2026-12-09/v1",
  "expected_source_record_n": 100,
  "captured_distinct_source_n": 60,
  "raw_delivery_attempt_n": 61,
  "missing_source_n": 40,
  "required_rule_pair_n": 200,
  "conclusive_rule_pair_n": 118,
  "not_evaluated_rule_pair_n": 80,
  "evaluation_error_pair_n": 1,
  "reference_not_ready_pair_n": 1,
  "fully_conclusive_source_n": 58,
  "captured_pending_source_n": 2,
  "confirmed_invalid_source_n": 0,
  "worker_heartbeat_age_seconds_at_sample": 20,
  "collector_heartbeat_age_seconds_at_sample": 10,
  "reference_service_state": "DEGRADED",
  "source_deadline": "2026-12-10T01:00:00Z",
  "source_slo_state": "BREACHED",
  "release_decision": "INDETERMINATE_MISSING_SOURCE",
  "final_publication_allowed": false,
  "first_owner_role": "source_ingestion_oncall",
  "secondary_owner_role": "dq_reference_oncall",
  "source_diff_ref": "restricted:reconciliation/2026-12-09",
  "rule_diff_ref": "restricted:dq/run-R-20261209/pending"
}
```

**This is a simulated report.** A real incident requires actual immutable source/raw refs, metric collector trust, policy/rule/reference versions, impact/consumers, alert history, and approvers. An **INDETERMINATE** verdict does not dismiss severe risk; it states the system **lacks sufficient data to certify final quality**.

## 29. Checklist for Designing Non-Conflated Testing and Observability

### 29.1. Expectations and Testing Boundaries

- [ ] Every data quality rule has a **business purpose, rule ID/version, input scope, grain, metric unit, comparator/threshold, and owner**.
- [ ] Unit/integration/golden regression tests verify **both proper PASS and proper FAIL**, including negative/null/boundary/retry cases.
- [ ] Distinguish **test PASS** from **input record PASS**; expected known-invalid records remain in golden sets.
- [ ] Source manifest contains expected identities/partitions and source authority; **independent of actually received raw records**.
- [ ] Expected required-rule manifest is independent of actual results, covering conditional/record/window scopes appropriately.
- [ ] Use pinned schema/parser/rule/reference/timezone/cutoff when testing compatibility; version changes have dedicated migration tests.
- [ ] Do not treat `NOT_EVALUATED,EVALUATION_ERROR,REFERENCE_NOT_READY` as PASS or source-invalid.
- [ ] `NOT_APPLICABLE` has **scope/applicability evidence** and a policy version.
- [ ] Reconcile expected→actual and actual→expected; do not rely on total row counts alone as proof.
- [ ] Retain attempts/emissions to detect duplicates, while counting distinct **logical source/result keys** at the proper grain.
- [ ] Check same-key different-content as an integrity conflict; no silent deduplication via `DISTINCT`/`DO NOTHING`.

### 29.2. Operational Metrics and SLIs/SLOs

- [ ] Source coverage, rule evaluation coverage, and observed pass rate **are three distinct metrics**.
- [ ] Every metric declares scope, source version, as-of, `sampled_at`, unit, and denominator.
- [ ] Manifest declared count matches approved expected IDs; do not use actual count as expected frame.
- [ ] If expected=0 is valid, handle as **N/A per policy**; expected unknown ⇒ **UNKNOWN**, not 100%.
- [ ] Separate source/producer delay, raw-ingest delay, DQ-validation delay, and publication delay.
- [ ] Job/worker/collector heartbeats do not substitute for source/DQ completeness gates.
- [ ] Monitor freshness/collector liveness and **STALE/UNKNOWN** state; do not hold last-known green indefinitely.
- [ ] Track volume, null rate, domain, schema version, duplicate groups, reference match, data distribution, and lineage impact at the right grain.
- [ ] Alert on missing sources by **identity/partition**, not solely total row count deviation.
- [ ] Alert on required-rule missing/error, inaccessible artifacts, unexpected rules/sources, and version mismatches.
- [ ] Volume/drift alerts have baseline versions, sufficient comparable history, and segmentation; do not auto-tag data FAIL.
- [ ] SLOs define source scope, effective window, deadline, denominator, and business objective; do not use them to replace hard gates.
- [ ] Deadlines/holidays/calendars/timezones are explicitly declared; avoid arbitrary server local time.
- [ ] Historical SLO breaches are preserved even when backfill/corrections improve current state.

### 29.3. Monitoring Architecture and Response

- [ ] Logs/metrics/traces/evidence share correlating identifiers and appropriate access controls.
- [ ] Do not put raw customer/order IDs into metric labels causing cardinality explosions or PII leaks.
- [ ] Dashboards show **expected, captured, fully validated, confirmed FAIL, pending, and source missing** alongside timeframe.
- [ ] Decision outcomes separate pipeline health, monitoring health, and data-product publication readiness.
- [ ] When a confirmed critical FAIL exists, the gate BLOCKs; when source/rules/evidence are unknown, do not publish FINAL as PASS.
- [ ] Alerts include impact-based severity, owner, first_seen/last_seen, runbook link, restricted evidence refs, and acknowledgment.
- [ ] Route producer gaps, ingestion gaps, evaluator gaps, reference gaps, and monitor gaps using source/telemetry evidence.
- [ ] When a downstream dependency outage causes many pending items, group incidents sensibly while keeping individual source/rule findings.
- [ ] Before replay/backfill, verify source versions, broker retention, and permissions; use idempotent outputs/checkpoints.
- [ ] Historical runs and current corrections are **two distinct versions**, never overwriting past SLO evidence.
- [ ] If policy allows PROVISIONAL output, specify scope/consumer restrictions/owner/recheck/expiry; never label FINAL.
- [ ] Assess external/downstream impacts before authorizing republication and prepare a correction/retraction plan.
- [ ] Assign product owner/policy owner/security reviewer authority appropriately for changing rules, thresholds, and publishing.

### 29.4. Self-Verified Monitoring

- [ ] Mutation test injecting **40 missing + 40 extra attempts** does not fool source coverage.
- [ ] Mutation test dropping a required rule result and emitting a duplicate of another rule does not fool evaluation coverage.
- [ ] Test stale collector/worker, future timestamps, clock skew, and missing metric series.
- [ ] Test that valid empty populations and unknown source frames are handled differently.
- [ ] Test that zero FAILs on evaluated data with low source coverage ⇒ no final PASS.
- [ ] Test that critical gate FAIL takes precedence even when aggregate SLO/quality scores look high.
- [ ] Test that a drift alert during a valid business campaign triggers investigation, not an automatic source-invalid verdict.
- [ ] Verify source IDs/versions/trust and identical denominators across SQL and Java.
- [ ] On every schema/rule/monitor query change, run regression tests and record policy version/approval.
- [ ] Self-monitor metric collection, alert delivery, evidence access, and telemetry freshness.
- [ ] Synthetic canaries do not pollute business production and have isolated namespaces/permissions.
- [ ] Raw/evidence/golden sets have retention and privacy deletion lifecycles, avoiding unbounded copying to DLQs/observability.
- [ ] When evidence cannot be verified or the monitor is blind, report **INDETERMINATE/UNKNOWN**, never auto-authorize release.
- [ ] Periodically convert verified production incidents into **new tests/contracts** to prevent recurrence.

## 30. Summary

**Quality testing** answers: *"Given defined data, rules, and expectations, does the system evaluate correctly?"* **Operational data observability** answers: *"In live production, what data actually arrived, what is missing, how is it changing, which stage is slow or broken, and who is impacted?"* They intersect at DQ checks but **do not replace each other**.

Within the **DATA_QUALITY** module, a trustworthy system flows from **authoritative source expectations → identified captured data → required-rule outcomes/evidence → time-series metrics and coverage → lineage/alerts/runbooks → release decisions**. PostgreSQL reconciles **100 expected yet only 60 captured and 58 fully validated**; Java 17 shows how not to confuse **61 delivery attempts** with **60 distinct source records**. **A green test is only valid within its tested scope, and a green dashboard is only trustworthy when data, rule coverage, signal sources, and evidence are all fully observed at the right point in time.**
