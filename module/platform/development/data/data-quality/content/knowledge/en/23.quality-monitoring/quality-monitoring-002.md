# Collecting Metrics, Logs, and Check Evidence

> **Chapter:** Quality Monitoring  
> **Module:** DATA_QUALITY  
> **Objective:** Design the collection of metrics, structured logs, and evidence for evaluations of completeness, validity, accuracy, consistency, uniqueness, and timeliness. Learners will correctly identify grain, denominators, and source readiness; store PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE results alongside missing-result states; monitor the source, rule engine, and downstream separately; and practice data profiling, PostgreSQL SQL, Java 17, alerting, and auditable traceability runbooks.

## 1. Scenario: A Green Dashboard with Insufficient Data

The `orders` pipeline receives data from sales sources and evaluates six quality dimensions using versioned rules. Last night the dashboard reported:

```text
job_status = SUCCEEDED
quality_alerts = 0
available_rule_results = 1120
```

An operator might conclude “no errors”. However, the source has **1,200 expected documents**, while only **1,160 raw documents** arrived at the ingest store. Out of those 1,160 documents, **1,120 parsed successfully**. The post-parse check suite was expected to have 1,120 rule instances for an illustrative measurement, with:

| Check State | Count | Meaning |
| --- | ---: | --- |
| `PASS` | 800 | The rule applies and is satisfied according to evidence. |
| `FAIL` | 100 | The rule applies and a violation is backed by evidence. |
| `INSUFFICIENT_DATA` | 40 | The rule applies but lacks reference/source data to conclude. |
| `NOT_APPLICABLE` with evidence | 160 | The rule does not apply to a verified subtype. |
| `MISSING_RESULT` | 20 | The rule was expected to run but lacks a trustworthy result, e.g., timeout. |
| **Total** | **1,120** | Exact denominator of the post-parse check layer. |

In addition, **40 expected documents never arrived** and **40 raw documents failed to parse**. These cases lie **outside** the 1,120 selected rule instances, yet they must appear in the two arrival/parse measurements. One should not count “20 missing rule results” in place of “40 missing source documents”: these are **different failure layers**.

### 1.1. Multiple Ratios That Are All True Yet Answer Different Questions

\[
\mathrm{source\_arrival\_coverage}
=\frac{1160}{1200}\approx96.67\%
\]

\[
\mathrm{parse\_success\_among\_arrived}
=\frac{1120}{1160}\approx96.55\%
\]

\[
\mathrm{rule\_decision\_coverage}
=\frac{800+100}{1120-160}
=\frac{900}{960}=93.75\%
\]

\[
\mathrm{pass\_share\_among\_decided}
=\frac{800}{800+100}\approx88.89\%
\]

**None of the ratios above allows claiming that “88.89% of the 1,200 expected documents are wholly valid”.** They have different denominators, different grains, and measure only one layer across multiple quality dimensions. To publish an aggregate score, weights/coverage, U/N/A policies, and the expected population must be defined separately.

### 1.2. Three Questions Answered by Three Signal Types

| Operational Question | Primary Signal | Example |
| --- | --- | --- |
| **How much, how fast/slow, and in what trend?** | *Metrics*. | `source_arrival_coverage=96.67%` in window W. |
| **What happened during a specific run or record?** | *Structured logs/events*. | Worker retry attempt 3 due to reference timeout. |
| **What basis proves a PASS/FAIL/U/N/A decision?** | *Evidence* and lineage. | Manifest S12, rule v4, payload hash, reference snapshot R9. |

Metrics answer magnitude/trajectory; logs answer execution progress and diagnosis; evidence answers **why the conclusion is trustworthy**. A `"DQ PASS"` log does not replace evidence: it must show **what input was checked, under which rule, against which reference data version, and at what point in time**.

### 1.3. Lesson Objectives

After completing this practice, learners will be able to:

1. Identify the unit of measurement, expected population, window, snapshot, source, and denominator before computing KPIs.
2. Separate DQ outcomes from execution/collection states without losing U/N/A/M.
3. Define a metric contract with numerator/denominator, rule version, business time, and freshness.
4. Design logs carrying `run_id/attempt_id/correlation_id` without leaking PII.
5. Store evidence with provenance, hashes, versions, access controls, retention, and reproducibility paths.
6. Build expected-vs-observed reconciliation SQL and auditable metric collection.
7. Write Java 17 code for a result collector with deduplication and consistent metric/log emission.
8. Set up alerts with denominators, SLAs, and runbooks to find root causes and check downstream impact.

## 2. Clearly Defining Metrics, Logs, Traces, Results, and Evidence

### 2.1. Quantitative Indicators (*Metrics*)

Metrics typically express measured values over **time and a low-cardinality label set**: received document counts, parse FAIL rate, rule FAIL count, reference readiness, p95 latency, pending backlog age.

A trustworthy metric point must carry at least:

```yaml
metric_id: "dq.rule_decision_coverage"
metric_version: "v1"
window_start: "2026-12-10T09:00:00+07:00"
window_end_exclusive: "2026-12-10T10:00:00+07:00"
window_timezone: "Asia/Ho_Chi_Minh"
tenant_scope: "T1"
source_system: "SALES_A"
rule_id: "CUSTOMER_REFERENCE_EXISTS"
rule_version: "v4"
numerator: 900
denominator: 960
value: 0.9375
aggregation_grain: "expected_applicable_rule_instance"
input_snapshot_id: "orders-snapshot-S12"
reference_snapshot_id: "customer-ref-R9"
evaluation_cutoff: "2026-12-10T10:15:00+07:00"
collection_state: "COMPLETE_AS_OF_CUTOFF"
```

This is an **illustrative schema**, not a mandatory format for all metrics systems. You cannot arbitrarily turn the denominator into “all documents” because `aggregation_grain` here is **applicable rule instances**.

### 2.2. Structured Logs

Logs describe **specific operational events and decisions**:

```json
{
  "timestamp": "2026-12-10T10:15:02Z",
  "severity": "WARN",
  "service": "DATA_QUALITY",
  "event_name": "RULE_ATTEMPT_FINISHED",
  "run_id": "RUN-20261210-09",
  "attempt_id": "A-003",
  "rule_id": "CUSTOMER_REFERENCE_EXISTS",
  "source_system": "SALES_A",
  "tenant_bucket": "tenant-tier-1",
  "execution_status": "TIMEOUT",
  "result_state": "MISSING_RESULT",
  "reason_code": "REFERENCE_LOOKUP_TIMEOUT",
  "duration_ms": 30000,
  "trace_id": "trace-example-001",
  "evidence_ref": "restricted-attempt-evidence-A003"
}
```

Logs include `attempt_id` to trace the run and `trace_id` to link steps, but you should **not** put `event_id`, `customer_id`, payloads, tax IDs, account numbers, or secrets into metric labels. For logs, individual identifiers should only appear when necessary and must be protected with appropriate access controls and retention.

### 2.3. Distributed Traces and Correlation

A trace can connect:

```text
ingest receipt
  -> decode/parse
  -> validate contract
  -> execute quality rules
  -> reference lookup
  -> persist decision
  -> publish outbox
  -> consumer apply/reconcile
```

`trace_id` correlates timings, bottlenecks, and spans; however, **traces do not automatically contain full evidence**, and many systems use sampling. Once traces expire past retention, decision audits must still exist through the ledger/evidence manifest according to policy.

### 2.4. A Check Result Is a Business Record of the DQ System

A `RuleEvaluationResult` typically contains:

```text
evaluation_key =
  (run_id, tenant_id, source_system, logical_event_id,
   rule_id, rule_version, decision_version)

outcome = PASS | FAIL | INSUFFICIENT_DATA | NOT_APPLICABLE
reason_code
applicability_evidence
input_snapshot_id / payload_hash
reference_snapshot_id / checkpoint
evaluated_at
evidence_ref
```

This is an **auditable decision record**, not just an event log; it requires proper keys, versioning, and transactions. PASS/FAIL belongs to the data evaluation. A job `SUCCEEDED` belongs to **execution** and does not automatically mean PASS.

### 2.5. Check Evidence

Evidence can include:

- A source manifest containing owner-verified expected keys/counts/checkpoints.
- The hash/locator of the raw payload or an accessible immutable source snapshot.
- The executed SQL/contract/rule version and parameters.
- A certified reference snapshot and effective-time range.
- Failing key sets, row-level predicate evidence, and reconciliation outputs.
- Producer/consumer checkpoints, acceptance receipts, incident logs, and approvals.

An evidence record must allow someone else to **trace back the rule, input, and conclusion**, rather than merely holding a descriptive string like `"record invalid"`.

### 2.6. One Signal Type Cannot Replace All Three

| Which Type Is Missing? | Consequence |
| --- | --- |
| Missing metrics | Cannot detect rising U rates, delayed sources, or error trends. |
| Missing logs/traces | Difficult to identify which run, retry, or step timed out. |
| Missing evidence/lineage | Cannot verify whether FAIL is a real defect or false positive; hard to audit/reprocess. |
| Missing expected manifests | Completely absent source keys are invisible in any KPI computed from observed data. |
| Missing versioned decisions | Retries/corrections produce multiple PASS/FAIL records with no way to know which is authoritative. |

## 3. Grain, Denominator, Timestamps, and Versions: The First Contract of Monitoring

### 3.1. Grains Are Not Interchangeable

| Unit | Key / Perspective | Counting Example |
| --- | --- | --- |
| **Source window** | `tenant,source,window_id` | Did all scheduled partitions arrive? |
| **Partition** | `source,partition_id,source_checkpoint` | Is one shard stuck? |
| **Raw delivery** | `delivery_id` | How many messages did the broker deliver? |
| **Logical event** | `tenant,source,event_id,source_revision` | How many business transactions are there? |
| **Rule instance** | `logical_event_id,rule_id,rule_version` | How many checks are expected? |
| **Rule attempt** | `rule_instance,attempt_id` | How many retries/timeouts occurred? |
| **Decision version** | `rule_instance,decision_version` | Was there a PASS→FAIL revision after correction? |
| **Consumer receipt** | `consumer_id,decision_version` | Which output version was applied? |
| **Evidence artifact** | `evidence_ref,version` | Which proof artifacts are preserved? |

**One record can have multiple attempts and decision versions.** Do not count attempts as documents; do not add all historical decision revisions into current-state error rates. Distinguish `delivery_count` from `distinct_logical_event_count`; a source sending duplicate delivery IDs may still represent **one valid event**.

### 3.2. Denominators Must Come from an Independent Source When Measuring Completeness

Suppose `SALES_B` is expected to send 10,000 events per day but sends nothing. A dashboard that only groups over received records has no row for `SALES_B`; displaying “no errors” is meaningless.

Whenever possible, use:

1. **Source manifest**: expected partitions/keys/counts sealed by the producer.
2. **Sequence/offset ledger**: sequence/CDC position ranges committed by the source.
3. **Approved business schedule**: sources and dates/hours obligated to deliver data.
4. **Independent control totals**: snapshot counts, total transactions, or documents from an authoritative source.

Never create `expected_count=COUNT(observed)` and then report 100% arrival coverage. An unsealed manifest may hold preliminary expectations: completeness at that time should be U/PROVISIONAL rather than final PASS or FAIL.

### 3.3. Event Time, Processing Time, and Evaluation Time

| Timestamp | Meaning | Where Used |
| --- | --- | --- |
| `event_at` | When the transaction actually occurred per source contract. | Business windows, as-of reference, timeliness rules. |
| `ingested_at` | When the raw message arrived at ingest. | Arrival latency and pipeline monitoring. |
| `processed_at` | When the worker processed the message. | Finding queue lag and throughput. |
| `evaluated_at` | When the rule produced a decision. | Check auditing and rule freshness. |
| `published_at` | When the decision/curated generation was published. | Publish SLAs and downstream sync. |
| `consumer_applied_at` | When the target applied the revision. | End-to-end delivery SLAs. |
| `manifest_sealed_at` | When the producer proved the expected scope is complete. | Deciding when missing items can be concluded. |

Do not replace `event_at` with `ingested_at` just to “get a valid date”. An 09:00 event arriving at 10:00 must belong to the 09:00 business cohort if the contract requires event time; observing ingest latency still belongs to 10:00. **Two time axes** are needed instead of mixing them.

### 3.4. Windows and Data Cutoff

Example window `[09:00,10:00)` in timezone `Asia/Ho_Chi_Minh`:

```text
window_start = 09:00 inclusive
window_end   = 10:00 exclusive
source_watermark = 09:58
reference_watermark = 09:40
manifest_sealed = false
```

Final completeness for the entire window cannot be declared while the source has not yet verified completeness. Late events or retroactive reference CDC corrections can create a **metric revision**; distinguish `provisional` from `final_as_of_cutoff`, and always store `metric_version/measurement_run_id`.

### 3.5. N/A Must Not Be Used to Hide Missing Data

A rule checking shipping tracking numbers does not apply to in-store pickup orders **if delivery mode=PICKUP has been verified**. That is N/A. If delivery mode is absent because the source omitted the field or the parser crashed, do not assign N/A; assign U, a validity/completeness FAIL on the relevant rule, or MISSING_RESULT if the rule did not run.

### 3.6. Version Everything That Can Change the Conclusion

A metric can change even when source data stays identical, because:

- Rule version changes mandatory conditions.
- Data schema/parser normalizes differently.
- Reference snapshot is corrected retroactively.
- Thresholds/tolerances or business calendars change.
- Cohort/denominator policies change.
- Late events arrive after the cutoff.

Therefore store `rule_id + rule_version`, `metric_definition_version`, `source_snapshot_id`, `reference_snapshot_id`, `calculated_as_of`, and the **revision number**. Do not overwrite yesterday's values under a different definition and compare the chart as a homogeneous series.

## 4. DQ Outcomes and Collection Status Are Two Independent Axes

### 4.1. Four States of an Executed Check

| DQ Outcome | Short Definition | Mandatory Evidence |
| --- | --- | --- |
| `PASS` | The rule applies and is satisfied. | Trustworthy rule/snapshot/scope, measured value meets criteria. |
| `FAIL` | The rule applies and a violation is evidenced. | Applicability condition, source readiness, and failure predicate. |
| `INSUFFICIENT_DATA` | The rule lacks enough input/reference/evidence to decide. | Missing reason, required evidence, owner/recheck trigger. |
| `NOT_APPLICABLE` | The rule definitely does not apply within scope. | Applicability proof: type/version/business condition. |

For example, `LEFT JOIN reference` returning `NULL` when reference CDC is still lagging → U, **not** automatic FAIL “customer does not exist”. An unknown `country` field → a tax-ID rule scoped to VN/BUSINESS may be U; do not default to N/A.

### 4.2. Execution Status

```text
execution_status =
  NOT_STARTED | RUNNING | SUCCEEDED | FAILED | TIMEOUT | CANCELLED
collection_status =
  EXPECTED | RECEIVED | MISSING_RESULT | STALE_RESULT
quality_outcome =
  PASS | FAIL | INSUFFICIENT_DATA | NOT_APPLICABLE
```

If a worker times out, **there is no trustworthy quality outcome**. If the worker executes successfully and returns `INSUFFICIENT_DATA` because the reference has not arrived yet, outcome U is a **valid evaluator decision**. If the worker returns PASS but the evidence hash differs from the input snapshot, the collector should mark it **untrusted/MISSING_RESULT** for that measurement run instead of publishing PASS.

### 4.3. Commonly Confused Cases

| Phenomenon | DQ Outcome | Operational Status |
| --- | --- | --- |
| SALE has usable customer ID, reference/contract sufficient. | PASS required-field. | Execution SUCCEEDED. |
| SALE has blank customer ID, clear contract. | FAIL required-field. | Execution SUCCEEDED. |
| `event_type` unknown, conditional rule. | U for dependent rule; type rule may FAIL. | Execution SUCCEEDED. |
| REFUND proven excluded from SALE rule. | N/A. | Execution SUCCEEDED. |
| Reference arrived only through 09:55, event at 10:00. | U referential existence. | Execution SUCCEEDED. |
| SQL rule crashed before writing decision. | No trustworthy outcome. | FAILED/MISSING_RESULT. |
| Result came from source snapshot S10, expected S11. | Old result unusable for new run. | STALE_RESULT/RE-EVALUATE. |
| Source manifest expects event E9, raw has not arrived. | Cannot run event-level rules yet. | MISSING_SOURCE; after deadline may FAIL source completeness. |

**Avoid a single combined enum.** “Quality outcome” and “job execution” are two separate questions that must stay separated in schemas, metrics, and runbooks.

### 4.4. A Mandatory Check That Did Not Run Must Not Disappear

If the system only records results actually returned, a dead rule worker produces zero rows and the dashboard shows `COUNT(FAIL)=0`. You must generate **expected rule instances independently** from the rule catalog + expected entities/partitions, then LEFT JOIN results:

```text
expected = 100
PASS = 75
FAIL = 10
U = 5
verified_NA = 5
MISSING_RESULT = 5

100 = 75 + 10 + 5 + 5 + 5
```

A clean partition **does not prove** every individual decision is right, but it guarantees no state disappears from the denominator. Also check versions, source completeness, and evidence.

### 4.5. Policy on Zero Denominator

If zero rule instances are expected in a window due to a valid holiday backed by a manifest:

- `expected=0` is verified.
- Certain rule-level KPIs may be `NOT_APPLICABLE`/**not defined**; depending on contract, do not force 100%.
- The source schedule check can still PASS if holiday evidence and zero-expected proof are trusted.

If expected is unknown and observed is zero, that is a **monitoring/configuration blind spot**, not zero errors. The dashboard should display `NO_EXPECTED_SCOPE` or `INSUFFICIENT_DATA` with an owner.

## 5. Building a Reconcilable Metric Contract

### 5.1. Minimum Fields

| Field | Why Needed |
| --- | --- |
| `metric_id`, `definition_version` | Mathematical meaning and schema evolution. |
| `source/tenant/cohort` | Avoids merging two distinct populations. |
| `window_start/end`, timezone, `as_of_cutoff` | Time bounds and cutoff point. |
| `grain` | Logical event, rule instance, partition, consumer receipt? |
| `numerator`, `denominator` | Enables recomputation; never store just 97.3%. |
| `unit`, `value_format` | Count, ratio, milliseconds, bytes, VND. |
| `source_snapshot/manifest_id` | Proves the measured population. |
| `rule/reference/version` | Identifies which policy performed the evaluation. |
| `readiness_state`, `coverage_state` | Indicates whether the ratio is provisional or complete. |
| `evidence_ref`, `calculated_at` | Reproducibility and auditability. |
| `revision/previous_revision` | Handles late data, backfills, and corrections. |
| `owner`, `threshold/SLO_version` | Ensures alerts have an accountable owner. |

### 5.2. Separate Raw Counters and Computed Ratios

Prefer storing **sufficiently granular counts** alongside ratio definitions. For example:

```text
dq_expected_rule_instances_total = 960
dq_rule_pass_total = 800
dq_rule_fail_total = 100
dq_rule_insufficient_total = 40
dq_rule_missing_result_total = 20

decision_coverage = (800+100)/960 = 93.75%
```

Do not store only the ratio 0.9375; when aggregating across two tenants, you need the denominators. Also do not recount using `COUNT(*)` over a ledger containing **all retries and revisions**; you need the current authoritative result per rule instance.

### 5.3. Never Average Ratios Across Unequal Denominators

Tenant A has 9 PASS out of 10 decided; tenant B has 100 PASS out of 200 decided:

```text
A pass rate = 9/10 = 90%
B pass rate = 100/200 = 50%
simple mean = 70%          <-- not the system-wide rate
weighted aggregate = 109/210 ≈ 51.90%
```

This is a classic source of confusion related to **mix shift / Simpson's paradox**. To compare over time, preserve segmentation by tenant/source/type and version, and disclose sample composition shifts; an apparent improvement in the aggregate rate may stem from shifting toward a lower-risk group rather than fixing any rule issues.

### 5.4. Rules for Latency Metrics

Latency is a **distribution**, not just an average:

- `event_to_ingest_ms`: `ingested_at − event_at`.
- `ingest_to_evaluate_ms`: `evaluated_at − ingested_at`.
- `evaluate_to_publish_ms`: `published_at − evaluated_at`.
- `publish_to_consumer_ms`: `consumer_applied_at − published_at`.

Track p50/p95/p99 alongside **sample count**, grouped by source/tenant and late-event conditions. Never add the p95 of two partitions and call that the overall p95. If there are no samples because the pipeline halted, the latency metric is **missing data**; do not report `0 ms` as if it were fast.

### 5.5. Histograms and Outliers

A few very long timeouts can be masked by an average; histograms measuring bucket counts reveal tail latency and SLA breach rates. For monetary accuracy, `difference_amount` requires a unit and cohort; never put raw customer IDs or payload hashes into histogram metric labels. Logs and evidence hold details; metrics hold only permitted group distributions.

## 6. Metric Catalog Across Six Quality Dimensions

### 6.1. Completeness

At minimum, measure at **two levels**:

1. **Source arrival completeness**: expected logical records/partitions arrived at the raw store, using an independent manifest.
2. **Field/relationship completeness**: expected applicable rule instances have usable required values or expected child links present.

\[
\mathrm{arrival\_coverage}
=\frac{|\text{received expected keys}|}{|\text{expected keys from manifest}|}
\]

\[
\mathrm{required\_field\_pass\_share}
=\frac{P_{\text{required}}}
{P_{\text{required}}+F_{\text{required}}+U_{\text{required}}+M_{\text{required}}}
\]

This is the **coverage over the full applicable denominator**, not the pass share solely over decided records. Verified N/A with proof is excluded from the applicable set; if applicability is still unknown, do not silently drop it from the denominator or mark it N/A. A separate **applicability unknown** metric may be needed.

**Example:** 1,000 expected files, 950 received; of 950 received, 900 parse; 850 applicable field checks have P=700, F=100, U=30, M=20. `arrival_coverage=95%`, `required_field_pass_share=700/850≈82.35%`. The two ratios have different scopes—do not automatically multiply/divide them to fabricate “total data quality” without a defined composite model.

### 6.2. Validity

Metric groups:

- `schema_parse_success_count` / expected raw receipts.
- `domain_code_violation_count` / expected applicable code checks.
- `range_violation_count` / numeric value checks with sufficient input.
- `conditional_rule_coverage` by `document_type, schema_version`.
- `unsupported_schema_rate` and count of events with unrecognized versions.

**Do not** treat successful parsing as business validity: `amount="100"` parses as a string, yet the contract may require a JSON number; `country="XX"` matches a two-character pattern yet is not accepted by the catalog. Metrics must state rule/version and error class; do not mix wrong type with missing path.

### 6.3. Accuracy

For accuracy to report trustworthy `PASS/FAIL`, a **reference truth source** is required:

```text
truth_match_count
truth_mismatch_count
truth_unavailable_count
truth_reviewed_count
reference_source_version
evidence_confidence / sample_design
```

If a pipeline compares curated amount against raw amount while both are wrong due to a source defect, “MATCH” only proves consistency between two copies, not real-world accuracy. When truth review uses **purposive sampling** to hunt defects, report results by sample and sampling methodology; do not extrapolate an error rate to the full population without a proper sampling design and weights.

### 6.4. Consistency

Monitor:

- `reconciliation_matched_keys` and `reconciliation_missing_or_extra_keys`.
- `aggregate_amount_difference` along with currency/rounding policy.
- `cross_system_contract_mismatch` by source.
- `reference_version_mismatch` and count of events joined against the wrong snapshot.
- `consumer_revision_lag` between authoritative decisions and receiving systems.

Reconciliation must be **two-way**: expected keys absent from curated **and** curated keys absent from expected. `expected_count = actual_count` does not prove the two key sets are equal. An aggregate amount difference of 0 can also result from positive and negative errors canceling out; row-level reconciliation is necessary.

### 6.5. Uniqueness

Distinguish:

| Grain | Appropriate Metric | Do Not Infer |
| --- | --- | --- |
| Raw delivery | Retry count, repeated same event ID/payload hash. | Do not conclude every retry is a duplicate business event. |
| Logical event | Distinct event keys per tenant/source/version. | Do not discard valid events sharing the same order ID. |
| Current projection | `current_key_duplicate_count`, authoritative key. | Do not enforce a blanket UNIQUE constraint on append-only history. |
| Entity matching | Candidate duplicate pairs, false merge/split incidents. | Do not merge two people because their names look alike. |

If the broker delivers one event three times, `raw_delivery_count=3`, `logical_event_count=1` can be completely valid. The invariant in the current projection is one authoritative state per key; multi-revision event history remains valid. Metrics must state scope and how CDC/tombstones are handled.

### 6.6. Timeliness

Track separately:

1. `source_event_arrival_lag`.
2. `source_watermark_lag` per partition.
3. `reference_readiness_lag` (reference needed by rules).
4. `rule_evaluation_lag` and `pending_age`.
5. `quality_decision_publish_lag`.
6. `consumer_applied_lag` and `sla_breach_count`.

When a partition never arrives, latency measurements **on observed events** can look great; you still need `expected_partition_presence` and `last_successful_check_at`. An SLA breach incident **does not vanish from history** simply because next-day backfill made current data complete.

### 6.7. Multi-Dimensional Metrics Without Conflating Meanings

A composite score may weight P/F by severity/weights, but it must:

- Explicitly state the aggregation level (record, rule instance, partition, or dataset).
- Publish U/M/N/A and **measurement coverage** alongside the score.
- Verify each component was measured against its expected population.
- Version weights, thresholds, and denominators.
- Avoid comparing scores across periods with differing rule sets/cohorts without restatement/harmonization.

An increase in FAIL rate after improving measurement coverage may mean **the system is seeing defects previously missed**, rather than actual data quality worsening. Monitor both data quality and measurement quality.

## 7. Coverage, Source Health, and Pipeline Progress

### 7.1. Need a Manifest per Source Window

A source can provide:

```yaml
source_manifest_id: "SALES_A-20261210-W09"
source_system: "SALES_A"
tenant_id: "T1"
window_id: "2026-12-10T09:00+07/10:00+07"
expected_event_count: 1000
expected_partitions: ["p00", "p01", "p02", "p03"]
expected_key_range_ref: "restricted-expected-keys-S12"
source_checkpoint: "topic-08-offset-141250"
source_watermark: "2026-12-10T10:00:00+07:00"
sealed: true
sealed_at: "2026-12-10T10:20:00+07:00"
producer_signature_ref: "manifest-signature-S12"
```

These fields are **producer-attested metadata**. `sealed=true` cannot be self-assigned by the consumer upon seeing `MAX(event_at)` cross the window end. A source expecting 1,000 records across 4 partitions that only delivers p00, p01, p03 still has a **source gap**, even if p03 contains records newer than the window.

### 7.2. Partition and Cohort Coverage

Sometimes a window matches the **total count** yet has skewed distribution:

```text
expected by partition: [250, 250, 250, 250]
received by partition: [300, 250, 200, 250]
total expected = 1000
total observed = 1000
```

Total counts match, yet p00 has 50 unexpected deliveries or p02 is missing 50. If the source permits count skew, **expected key/sequence proof** is needed rather than fixed counts; what matters is checking the true contract, not assuming partitions are balanced in every system.

### 7.3. Watermarks Are Progress Signals, Not Absolute Truth

`event_time_watermark` is defined by connector/stream engine semantics and late-event policies. By itself it does not prove:

- Every expected source key has arrived.
- The customer registry reference is sealed.
- Downstream consumers have applied decision revisions.
- No retroactive corrections will occur later.

For reference checks, independent **reference coverage/readiness** is needed. When the source watermark reaches 10:00 while the reference is only verified through 09:40, `CUSTOMER_REFERENCE_EXISTS` for a 09:55 event may be U. If the source SLA is overdue and closed, a **timeliness rule** may FAIL even while the **referential rule** stays U.

### 7.4. Distinguishing Backlog from Data Defects

| Case | Signals to Collect | Action |
| --- | --- | --- |
| Source has not sent partition | Expected manifest, source/CDC gap, due time. | Source completeness/ingestion owner. |
| Raw arrived, parse FAIL | Parse error code, raw evidence hash, schema. | Producer/serializer/contract owner. |
| Parser OK, rule worker timeout | Expected rule instance, attempt logs, MISSING_RESULT. | Retry worker/infra; do not conclude DQ yet. |
| Rule ran, reference not ready | U with required_ref_time and checkpoint. | Monitor reference readiness/pending; do not assign FAIL. |
| Rule FAIL with evidence | Evidence/ref, severity, violated predicate. | Quarantine or remediate per risk policy. |
| Decision published, consumer unapplied | Outbox ack, consumer version/checkpoint. | Reconcile/replay downstream. |
| New ref correction flips PASS→FAIL | Reference snapshot diff, decision ledger revisions. | Re-evaluate affected events, update aggregates. |

### 7.5. Freshness of the Observability System Itself

A dashboard shows `quality_fail_count=0` yet has received **no new metric points for 6 hours**. A stale zero does not prove there are currently no FAILs. Monitor:

```text
last_metric_emitted_at
last_metric_ingested_at
last_successful_evaluation_at
last_manifest_seen_at
metric_pipeline_lag
expected_metric_heartbeat
collection_gap_count
```

Do not rely solely on a heartbeat emitted by the very worker at risk of dying. Monitor independently from the scheduler/expected schedule, metric ingestion, and source ledger to detect **monitoring blind spots**.

### 7.6. Insufficient Data Must Have a Recovery Path

A trustworthy U should record a specific `reason_code` plus:

- `required_reference_snapshot` or `required_event_time`.
- `observed_reference_coverage` / watermark.
- `retry_trigger` and `next_check_after`.
- `owner` and `business_deadline`.
- `pending_attempt_count`/age.
- Policy action `HOLD/PUBLISH_PROVISIONAL/ESCALATE` per risk policy.

U is not “leave it forever”. Track state transitions U→P/F once evidence is complete; never silently remove U from the denominator upon timeout.

## 8. Designing Structured Logs for the Rule Engine

### 8.1. Standard Event Names and Log Fields

To enable workflow querying, use stable `event_name` values:

```text
SOURCE_MANIFEST_SEALED
SOURCE_GAP_DETECTED
RAW_RECEIPT_RECORDED
DOCUMENT_PARSE_FAILED
RULE_EVALUATION_STARTED
RULE_EVALUATION_FINISHED
RULE_EVALUATION_TIMED_OUT
EVIDENCE_SEALED
QUALITY_DECISION_PERSISTED
QUALITY_DECISION_SUPERSEDED
QUALITY_OUTBOX_DISPATCHED
CONSUMER_DECISION_APPLIED
METRIC_WINDOW_FINALIZED
DQ_ALERT_OPENED
DQ_ALERT_RESOLVED
```

Each log should carry `schema_version, event_name, timestamp, severity, service, run_id, attempt_id, trace_id, rule/source/scope, duration, reason_code, result or error_class` **when applicable**. Do not pad every field with `null` and call the logs “standardized”.

### 8.2. Example Log for an Evidenced U Check

```json
{
  "timestamp": "2026-12-10T03:16:14Z",
  "schema_version": "dq-log-v2",
  "level": "INFO",
  "service": "DATA_QUALITY",
  "event_name": "RULE_EVALUATION_FINISHED",
  "run_id": "RUN-W09",
  "attempt_id": "ATT-081",
  "trace_id": "trace-7f1",
  "rule_id": "CUSTOMER_REFERENCE_EXISTS",
  "rule_version": "v4",
  "event_key_ref": "restricted-event-key-A17",
  "input_snapshot_id": "orders-S12",
  "reference_snapshot_id": "customer-R9",
  "quality_outcome": "INSUFFICIENT_DATA",
  "reason_code": "REFERENCE_WATERMARK_BEHIND_EVENT",
  "required_event_time": "2026-12-10T09:55:00+07:00",
  "reference_complete_through": "2026-12-10T09:40:00+07:00",
  "execution_status": "SUCCEEDED",
  "evaluation_duration_ms": 12,
  "evidence_ref": "evidence-ATT-081"
}
```

The log states that **the rule ran successfully** but **lacked reference data**, so it must not fire a “data FAIL” alert merely for U. Appropriate alerts are `reference_ready_lag` or `pending_age` if thresholds/SLAs are exceeded.

### 8.3. Example Log for an Entirely Different Execution Failure

```json
{
  "timestamp": "2026-12-10T03:17:00Z",
  "schema_version": "dq-log-v2",
  "level": "ERROR",
  "service": "DATA_QUALITY",
  "event_name": "RULE_EVALUATION_TIMED_OUT",
  "run_id": "RUN-W09",
  "attempt_id": "ATT-082",
  "rule_id": "CUSTOMER_REFERENCE_EXISTS",
  "execution_status": "TIMEOUT",
  "collection_status": "MISSING_RESULT",
  "error_class": "REFERENCE_SERVICE_TIMEOUT",
  "retryable": true,
  "attempt_number": 2,
  "duration_ms": 30000,
  "trace_id": "trace-7f2"
}
```

**Do not record `quality_outcome=FAIL`** because no check reached a conclusion. If a request times out **after the DB committed the decision** yet before the ACK, read the ledger by idempotency key before replaying; a client timeout log does not prove the transaction rolled back.

### 8.4. Log Levels and Signal-to-Noise

| Level | Use For | Avoid |
| --- | --- | --- |
| DEBUG | Selectivity details, rule steps when controlled-enabled. | Raw PII/payloads by default in production. |
| INFO | Run start/finish, decision commit, manifest sealed. | Emitting a log for every field of every record unnecessarily. |
| WARN | Slow reference, long-lived U, missing keys under investigation. | Turning every valid N/A into a warning. |
| ERROR | Worker crash, persistence failure, evidence hash mismatch. | Treating every record DQ FAIL as a system ERROR requiring a pager. |

Record-level DQ FAIL is normally a **data evaluation event**; alert/pager severity depends on scale, business impact, and SLO, not always ERROR level.

### 8.5. Correlation Between Attempts and Decisions

`attempt_id` increments on retry; `evaluation_key` stays constant for the same logical event/rule/source version; `decision_version` increments when a new authoritative conclusion is produced. A single request may execute multiple times:

```text
ATT-1: TIMEOUT, no trusted result
ATT-2: SUCCEEDED -> INSUFFICIENT_DATA
ATT-3: SUCCEEDED -> PASS after reference ready
```

Metric `attempt_timeout_count=1`, current quality PASS, decision history shows U→PASS, and expected event count remains **1**. Do not count three attempts as three documents.

### 8.6. Sampling Logs Without Losing Truth

You may sample **DEBUG/INFO** logs to control costs, but do not use sampled logs as the **sole source** of expected/FAIL/decision counts. Authoritative results must be written to a ledger or properly accounted store, with metrics aggregated from there or from guaranteed transactional counters. Critical events (audit, security, publish, final decision revisions) require appropriate retention/sampling policies plus log-drop rate monitoring.

### 8.7. Logs Are Data with Their Own Quality

Collect `logs_dropped_total`, `log_ingest_lag`, `invalid_log_schema_count`, and `trace_sampling_policy_version`. A clogged log pipeline yielding “0 error logs” because nothing arrives is not a healthy service. Logs/traces also require versioning, parseability, and access controls like any data pipeline.

## 9. Check Evidence: Designing for Traceability and Reproducibility

### 9.1. A Good Evidence Record Must Answer Seven Questions

1. **What was checked?** Dataset, event ID/partition, tenant/source, logical grain.
2. **Which version?** Source snapshot, payload hash, schema/rule/reference versions.
3. **When?** Business as-of, source cutoff, evaluated_at, recorded_at.
4. **By what rule?** Rule ID, parameter/threshold version, SQL/code revision.
5. **Against which proof sources?** Manifest, reference snapshot, truth source, signed approvals.
6. **What was the result and explanation?** Outcome, reason_code, measured value, sample size.
7. **Who can verify it?** Owner, access permissions, retention, and reproduction path.

`"invoice missing"` is insufficient; `"INVOICE/v2, path $.seller.id absent, evaluated on payload hash H at schema v2/rule v4, source manifest S12, expected key INV-2001"` is investigable evidence.

### 9.2. Evidence by Scale

| Level | Example | Storage Approach |
| --- | --- | --- |
| Source window | Expected count, partition/key manifest, checkpoint | Immutable manifest + metadata and signature/checksum as needed. |
| Rule run | SQL template/hash, parameters, code digest, run context | Rule/evaluation ledger linked to artifact. |
| Record failure | Key/path, observed type, predicate, reason | Restricted row evidence/URI without exposing raw values publicly. |
| Reference lookup | Snapshot ID, valid interval, watermark, row version | As-of reference evidence ref. |
| Aggregate metric | Numerator/denominator, cohort snapshot, calculation version | Metric snapshot/ledger and source refs. |
| Publish/consumer | Decision version, outbox key, ack/checkpoint | Append-only event/outbox/inbox logs. |
| Incident | Owner, RCA, affected range, approval, remediation | Incident audit log linking to original evidence. |

### 9.3. Keys and Evidence Manifests

```yaml
evidence_id: "EV-RUN-W09-RULE-04-v1"
evidence_type: "RULE_EVALUATION"
evidence_version: 1
scope:
  tenant_id: "T1"
  source_system: "SALES_A"
  window_id: "W09"
  evaluation_key_ref: "restricted-event-key-17"
rule:
  id: "CUSTOMER_REFERENCE_EXISTS"
  version: "v4"
  code_digest: "sha256:illustrative-code-digest"
input:
  source_manifest_id: "SALES_A-20261210-W09"
  input_snapshot_id: "orders-S12"
  payload_hash_ref: "restricted-payload-hash"
  reference_snapshot_id: "customer-R9"
  reference_checkpoint: "registry-offset-840"
decision:
  outcome: "INSUFFICIENT_DATA"
  reason_code: "REFERENCE_COVERAGE_BEHIND_EVENT"
  measured_value: null
  evaluated_at: "2026-12-10T10:16:14+07:00"
artifact:
  locator: "restricted://evidence/EV-RUN-W09-RULE-04-v1"
  content_sha256: "sha256:illustrative-not-real"
  sealed: true
  access_class: "RESTRICTED_DQ_AUDIT"
  retention_policy: "DQ_AUDIT_V2"
```

Strings containing `illustrative` **are not real SHA-256 hashes**. In a real system, compute hashes using an approved algorithm over **policy-canonicalized bytes**, verify integrity on read, and ensure the evidence locator is accessible under authorization. `sealed=true` is a state **verified by the storage/audit workflow**, not an arbitrary boolean sent by a worker.

### 9.4. Hashes, Provenance, and the Limits of “Immutability”

Hashes detect whether an artifact changed, **not** whether it was originally accurate or came from a trusted source. A more reliable workflow:

1. Producer or trusted collector creates the artifact from the source snapshot/manifest.
2. Compute the digest over canonical representation (recording version/algorithm).
3. Store content in write/edit-controlled storage with retention and versioning.
4. Record digest, locator, who/when/seal provenance in the evidence manifest.
5. When another party inspects it, read the authorized artifact and verify digest/lineage.
6. If a legitimate correction occurs, create a **new evidence version** rather than replacing old evidence silently.

If the requirement includes **tamper resistance against administrators or legal audit**, add digital signatures, WORM/append-only controls, separation of duties, and environment-level audit trails—not just SHA-256 checked on the same database where someone modifying data could also modify the hash.

### 9.5. Do Not Create “Detailed” Logs by Exposing Sensitive Data

**Prefer logging**: `rule_id`, `json_path`, `error_kind`, `value_type`, `source_revision`, `manifest_id`, `evidence_ref`, `duration_ms`. For `customer_id`, `tax_id`, addresses, and financial data:

- Never use them as metric labels.
- Never write plaintext into public logs/alerts.
- Keep raw/row evidence in restricted storage accessed under least privilege.
- For small domains, simple hashes remain vulnerable to brute force; use tokenization/HMAC or an appropriate design.
- Enforce retention windows aligned with contracts and regulations, handling deletion/anonymization requests per policy.
- Audit who views evidence, when, and why; never use data-quality monitoring as a bypass around ACLs.

### 9.6. Multi-Tier Retention

Not all data should be kept for the same duration:

| Data | Typical Retention Consideration | Notes |
| --- | --- | --- |
| High-cardinality DEBUG logs | Short and sampled. | Cost and PII risk. |
| Aggregated metrics | Can be long for trend comparisons. | Loses row-level detail; record definition versions. |
| Decision ledger/manifest | Per audit/backfill horizon. | Versioned, access-restricted. |
| Raw payloads/row evidence | Per consent/contract/retention. | Do not retain indefinitely merely for replay. |
| Incident/approval | Per compliance policy. | Record residual risk and owner. |
| Reference snapshots | Sufficient to reproduce as-of within valid horizon. | May contain PII; requires history/erasure policy. |

Once raw evidence passes legal retention expiry, do not **fabricate** evidence from dashboard totals. Represent historical verification limitations explicitly, preserve permitted minimal metadata, and obtain owner scope/risk review.

### 9.7. Post-Correction Evidence Does Not Erase Prior Conclusions

A document initially FAILed under snapshot S10 and PASSed after corrected snapshot S11. Keep:

```text
decision_version=1, source_snapshot=S10, FAIL, reason=MISSING_REQUIRED_FIELD
decision_version=2, source_snapshot=S11, PASS, supersedes=1
```

The current projection may show PASS v2; audit history still shows there was a FAIL and how long remediation took. Likewise, a retroactive reference correction can flip PASS→FAIL; monitoring must emit decision revisions, metric revisions, and downstream reconciliation rather than silently overwriting historical numbers.

## 10. Signal Collection Architecture and Commit Points

### 10.1. Data Flow and Signal Flow

```mermaid
flowchart TD
    A["Producer/source ledger + expected manifests"] --> B["Raw ingest receipts"]
    A --> C["Source expected-key/partition inventory"]
    B --> D["Parser + profiling/structure checks"]
    D --> E["Rule catalog/version + expected checks"]
    E --> F["DQ evaluator + reference snapshot"]
    F --> G["Attempt logs/traces"]
    F --> H["Versioned rule decisions"]
    H --> I["Evidence manifest + restricted artifacts"]
    H --> J["Current authoritative results"]
    J --> K["Aggregate metrics by expected scope"]
    C --> K
    B --> K
    E --> K
    G --> K
    K --> L["Metrics store + dashboards + alert manager"]
    J --> M["Publish/outbox + consumers"]
    M --> N["Consumer applied checkpoints"]
    N --> K
    L --> O["Runbook/incident + source/owner remediation"]
    O --> P["Re-evaluate/backfill/reconcile"]
    P --> F
```

**Data/check paths join signal paths** via `run_id`, manifest ID, rule version, and evidence refs. A dashboard must not compute FAIL rates from sampled logs, nor measure completeness from `COUNT(*)` of a curated table containing only records that passed checks.

### 10.2. Where to Commit so Evidence Is Not Lost

A reliable flow for each evaluation:

1. **Persist expected work** (manifests/rule instances) before workers execute; if a worker dies, something exists to detect MISSING.
2. Worker logs attempt state/trace; pins input/reference snapshots.
3. Produce outcome and evidence candidate; verify types/evidence validity.
4. Persist the **authoritative decision** and outbox/commit marker **in one transaction or an equivalent reconciliation protocol**.
5. Commit first, then notify downstream; retries must be idempotent.
6. Compute derived metrics from **expected work and current authoritative decisions**, not from worker log emission counts.
7. Close the window once source/decision/consumer readiness is proven; emit revisions if late data/corrections arrive.

**Important:** an external artifact outside the DB may already be written while the decision transaction rolls back; safe staging lifecycles and cleanup/garbage collection are required. Conversely, a committed decision with a missing evidence link is an **audit integrity incident**. Separate `PENDING_EVIDENCE` and `SEALED_EVIDENCE`, and do not publish verdicts based on unavailable evidence.

### 10.3. At-Least-Once Delivery and Exactly-Once Effect

A worker can time out **after committing** a decision. If a retry writes the same rule result again and increments a counter twice, metrics are wrong. Therefore:

- Each evaluation key must carry an **idempotency key** derived from run/input/rule/snapshot version.
- Ledger/outbox tables enforce unique constraints and check payload hash conflicts.
- Aggregators can recompute from authoritative rows (easier to audit) rather than incrementing blindly on every retry.
- If using streaming counters, enforce **exactly-once effect** per key/transition; do not promise network-wide exactly-once delivery.
- Metric revisions require CAS/sequence guards so stale snapshots cannot overwrite newer snapshots.

### 10.4. Boundary Between Observability and Business Decisions

A FAIL on `CUSTOMER_STATUS_RULE` may trigger quarantine; it does not automatically authorize canceling transactions or issuing refunds. Alerts need owners, runbooks, and action policies. Operations needs visibility into:

```text
data verdict     = PASS/FAIL/U/N/A
execution health = SUCCEEDED/FAILED/TIMEOUT
publish gate     = ALLOW/HOLD/QUARANTINE/WAIVED_BY_APPROVAL
incident state   = OPEN/INVESTIGATING/MITIGATED/VERIFIED_CLOSED
```

Do not turn `incident CLOSED` into `data PASS`, and do not set `publish ALLOW` if mandatory U/M lacks proper waiver/risk acceptance.

### 10.5. Source→Metric Lineage Example

```text
manifest S12 -> expected event keys W09
raw receipts D001 ... Dnn -> parse classifications
rule catalog v4 -> expected rule instances
evaluator attempt ATT-081 -> result U, evidence EV-081
attempt ATT-082 -> TIMEOUT, no trusted result
current decisions at cutoff C10 -> numerator/denominator
metric definition M-v2 -> snapshot metric revision 1
alert policy SLO-v3 -> incident INC-001 (if threshold breached)
consumer ACKs -> eventual reconciliation/metric revision 2
```

Every arrow must be verifiable under the same namespace/snapshot/version; correctness cannot be reconstructed from a `trace_id` alone if traces are sampled or expired.

## 11. PostgreSQL: Data Model for Source, Checks, Attempts, and Evidence

The queries below use **PostgreSQL**. Schema `dq_monitor` is dedicated to this practice. Timestamp columns use `timestamptz` for instants, while business windows have a timezone and `[start,end)` boundaries. The `:run_id` notation in subsequent explanations represents an **application bind parameter**, not automatic `psql` variable syntax.

### 11.1. Expected Source Windows and Expected Logical Events

```sql
CREATE SCHEMA IF NOT EXISTS dq_monitor;

CREATE TABLE dq_monitor.source_windows (
    run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    window_id text NOT NULL,
    window_start timestamptz NOT NULL,
    window_end timestamptz NOT NULL,
    expected_event_count bigint NOT NULL
        CHECK (expected_event_count >= 0),
    source_sealed boolean NOT NULL DEFAULT false,
    keyspace_verified boolean NOT NULL DEFAULT false,
    source_checkpoint text,
    source_complete_through timestamptz,
    sealed_at timestamptz,
    manifest_evidence_ref text,
    PRIMARY KEY (
        run_id, tenant_id, source_system, window_id
    ),
    CHECK (window_end > window_start)
);

CREATE TABLE dq_monitor.expected_events (
    run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    window_id text NOT NULL,
    event_id text NOT NULL,
    expected_event_at timestamptz NOT NULL,
    PRIMARY KEY (
        run_id, tenant_id, source_system, event_id
    ),
    FOREIGN KEY (
        run_id, tenant_id, source_system, window_id
    ) REFERENCES dq_monitor.source_windows (
        run_id, tenant_id, source_system, window_id
    )
);
```

In this model `expected_event_count` can be reconciled against the row count of `expected_events`; if a manifest provides only a **count without a key list**, do not synthesize dummy IDs and treat them as source proof. Production may store expected ranges/checkpoints/partitions more compactly, as long as there is a way to prove **missing partitions/keys**. `keyspace_verified=true` requires independent evidence, never inferred from consumer-observed data.

### 11.2. Raw Receipts: Multiple Deliveries May Belong to One Logical Event

```sql
CREATE TABLE dq_monitor.raw_receipts (
    run_id text NOT NULL,
    delivery_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    source_revision bigint NOT NULL DEFAULT 1,
    event_type text,
    event_at timestamptz,
    ingested_at timestamptz NOT NULL,
    parse_status text NOT NULL CHECK (
        parse_status IN ('PARSED','PARSE_FAILED')
    ),
    payload_hash text NOT NULL,
    error_code text,
    PRIMARY KEY (run_id, delivery_id)
);

CREATE INDEX receipt_by_logical_event
ON dq_monitor.raw_receipts (
    run_id, tenant_id, source_system, event_id
);
```

Do not place a foreign key from `raw_receipts` to `expected_events` because the system also needs to detect **unexpected keys**. `event_at` may be SQL NULL if the raw payload fails to parse; never substitute ingest time and call it event time. `source_revision` helps distinguish source corrections from duplicate deliveries—a policy is needed to determine the authoritative revision.

### 11.3. Inventory of Checks Required to Run

```sql
CREATE TABLE dq_monitor.expected_checks (
    run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    applicable_expected boolean,
    mandatory boolean NOT NULL DEFAULT true,
    reference_snapshot_id text,
    PRIMARY KEY (
        run_id, tenant_id, source_system, event_id, rule_id
    ),
    FOREIGN KEY (
        run_id, tenant_id, source_system, event_id
    ) REFERENCES dq_monitor.expected_events (
        run_id, tenant_id, source_system, event_id
    )
);
```

`applicable_expected=NULL` means the applicability condition is **undetermined**. This feature prevents turning unknown into N/A. `expected_checks` may only be generated after parsing and schema selection (as in this exercise's fixture), in which case **the source/parse gate must carry its own separate metrics**; you must also verify the expected rule count per parseable document against a **trusted rule catalog** to avoid an empty rule configuration showing 100% PASS on the dashboard.

### 11.4. Attempt Logs with Execution Status

```sql
CREATE TABLE dq_monitor.rule_attempts (
    run_id text NOT NULL,
    attempt_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    rule_id text NOT NULL,
    attempt_number integer NOT NULL
        CHECK (attempt_number >= 1),
    execution_status text NOT NULL CHECK (
        execution_status IN (
            'NOT_STARTED','RUNNING','SUCCEEDED',
            'FAILED','TIMEOUT','CANCELLED'
        )
    ),
    started_at timestamptz NOT NULL,
    finished_at timestamptz,
    error_class text,
    trace_id text,
    PRIMARY KEY (run_id, attempt_id),
    FOREIGN KEY (
        run_id, tenant_id, source_system, event_id, rule_id
    ) REFERENCES dq_monitor.expected_checks (
        run_id, tenant_id, source_system, event_id, rule_id
    )
);

CREATE INDEX attempts_by_rule
ON dq_monitor.rule_attempts (
    run_id, rule_id, execution_status, started_at
);
```

One expected check can have multiple attempts. **Never treat `COUNT(*)` of `rule_attempts` as expected checks.** `finished_at` should be populated for terminal states; the sample DDL omits that cross-column constraint, which production should enforce/test. If an attempt ends in TIMEOUT, no DQ outcome exists yet; a previous SUCCEEDED attempt may already have committed a decision, so check the authoritative ledger before retrying.

### 11.5. Evidence Catalog and Authoritative Results for a Run

```sql
CREATE TABLE dq_monitor.evidence_catalog (
    evidence_id text PRIMARY KEY,
    evidence_type text NOT NULL,
    artifact_locator text NOT NULL,
    digest_algorithm text NOT NULL,
    artifact_digest text NOT NULL,
    sealed boolean NOT NULL DEFAULT false,
    access_class text NOT NULL,
    retention_policy text NOT NULL,
    created_at timestamptz NOT NULL,
    sealed_at timestamptz
);

CREATE TABLE dq_monitor.rule_results_current (
    run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    decision_version bigint NOT NULL
        CHECK (decision_version >= 1),
    attempt_id text NOT NULL,
    quality_outcome text NOT NULL CHECK (
        quality_outcome IN (
            'PASS','FAIL','INSUFFICIENT_DATA',
            'NOT_APPLICABLE'
        )
    ),
    reason_code text NOT NULL,
    applicability_verified boolean NOT NULL,
    evidence_id text REFERENCES dq_monitor.evidence_catalog(
        evidence_id
    ),
    input_payload_hash text NOT NULL,
    reference_snapshot_id text,
    evaluated_at timestamptz NOT NULL,
    PRIMARY KEY (
        run_id, tenant_id, source_system, event_id, rule_id
    ),
    FOREIGN KEY (
        run_id, tenant_id, source_system, event_id, rule_id
    ) REFERENCES dq_monitor.expected_checks (
        run_id, tenant_id, source_system, event_id, rule_id
    ),
    FOREIGN KEY (
        run_id, attempt_id
    ) REFERENCES dq_monitor.rule_attempts (
        run_id, attempt_id
    )
);
```

This is the **current projection** of authoritative decisions for a run, not the full history of a real system. Production should have an **append-only decision ledger**, `supersedes_decision_id`, version guards/CAS, audit events, and a transactional outbox. DDL alone does not guarantee immutable evidence or sound proof; a foreign key to an evidence row can still point to an unsealed artifact. The collector layer must verify `sealed=true` and version/evidence integrity before accepting P/F/N/A.

### 11.6. Versioned Metric Snapshots with Evidence References

```sql
CREATE TABLE dq_monitor.metric_snapshots (
    run_id text NOT NULL,
    metric_id text NOT NULL,
    metric_definition_version text NOT NULL,
    scope_key text NOT NULL,
    metric_revision bigint NOT NULL
        CHECK (metric_revision >= 1),
    numerator numeric(24,6),
    denominator numeric(24,6),
    value numeric(24,10),
    unit text NOT NULL,
    collection_state text NOT NULL CHECK (
        collection_state IN (
            'PROVISIONAL','COMPLETE_AS_OF_CUTOFF',
            'INSUFFICIENT_DATA','REVISED'
        )
    ),
    calculated_at timestamptz NOT NULL,
    evidence_id text REFERENCES dq_monitor.evidence_catalog(
        evidence_id
    ),
    PRIMARY KEY (
        run_id, metric_id, metric_definition_version,
        scope_key, metric_revision
    ),
    CHECK (
        denominator IS NULL OR denominator >= 0
    )
);
```

`scope_key` is a canonical scope identifier registered with the definition (tenant/source/window/rule/snapshot), **not raw PII**. Compute ratios and validate numerator/denominator **before committing** a metric snapshot. For a new revision, append a row and update the current metric pointer with a version guard; never overwrite prior values silently.

### 11.7. Rules That DDL Alone Does Not Yet Enforce

- Only one authoritative decision version at a time per rule instance.
- Result `rule_version` matches `expected_checks`.
- `attempt_id` genuinely belongs to the same event/rule/tenant/source, not merely the same `run_id`.
- PASS/FAIL/N/A has sealed evidence and a policy-validated verdict.
- U carries reason/owner/recheck and does not silently close on timeout.
- Egress/consumer outbox and decision commit share a transaction; retries are idempotent.
- Metrics derive from the proper source manifest, expected work, and as-of cutoff.
- Any schema-invalid or evidence-missing results remain **accounted** without becoming verified P/F.

Production systems may enforce these via triggers, unique constraints, views, or transactional application validation; this lesson separates SQL DDL, collector logic, and policy logic so learners clearly see that **“valid DB constraints” do not equal “sufficient quality evidence”**.

## 12. PostgreSQL: Test Fixture with Duplicates, Parse Errors, and Missing Results

The small fixture below lets you re-run all queries. It uses **10 expected logical events**, **9 raw deliveries covering 8 logical events**, where E03 is delivered twice, E08 fails to parse, and E09/E10 have not arrived. There are **7 parsed events**, generating 7 expected checks: P=3, F=1, U=1, N/A=1, M=1.

### 12.1. Sealing One Source Window and Ten Expected Events

```sql
INSERT INTO dq_monitor.source_windows (
    run_id, tenant_id, source_system, window_id,
    window_start, window_end, expected_event_count,
    source_sealed, keyspace_verified,
    source_checkpoint, source_complete_through,
    sealed_at, manifest_evidence_ref
) VALUES (
    'RUN1','T1','SALES_A','W09',
    '2026-12-10 09:00:00+07',
    '2026-12-10 10:00:00+07',
    10,
    true, true,
    'topic-08-offset-300',
    '2026-12-10 10:00:00+07',
    '2026-12-10 10:20:00+07',
    'producer-verified-manifest-M1'
);

INSERT INTO dq_monitor.expected_events (
    run_id, tenant_id, source_system,
    window_id, event_id, expected_event_at
)
SELECT
    'RUN1','T1','SALES_A','W09',
    'E' || LPAD(n::text, 2, '0'),
    '2026-12-10 09:00:00+07'::timestamptz
      + n * INTERVAL '1 minute'
FROM generate_series(1,10) AS g(n);
```

`source_sealed=true` and `keyspace_verified=true` **are merely assumptions for a fixture with ground truth**. In production, real evidence/signatures/checkpoints must be verified; never trust two producer-supplied booleans as final proof without verification.

### 12.2. Nine Deliveries, Eight Logical Events, and One Parse Error

```sql
WITH deliveries(delivery_id, event_id) AS (
    VALUES
      ('D01','E01'),
      ('D02','E02'),
      ('D03','E03'),
      ('D04','E04'),
      ('D05','E05'),
      ('D06','E06'),
      ('D07','E07'),
      ('D08','E08'),
      ('D09','E03')
)
INSERT INTO dq_monitor.raw_receipts (
    run_id, delivery_id, tenant_id, source_system,
    event_id, source_revision, event_type, event_at,
    ingested_at, parse_status, payload_hash, error_code
)
SELECT
    'RUN1', d.delivery_id, 'T1','SALES_A',
    d.event_id, 1,
    CASE WHEN d.event_id = 'E06'
         THEN 'HEARTBEAT' ELSE 'SALE' END,
    CASE WHEN d.event_id = 'E08' THEN NULL
         ELSE '2026-12-10 09:00:00+07'::timestamptz
          + SUBSTRING(d.event_id FROM 2)::integer
            * INTERVAL '1 minute'
    END,
    '2026-12-10 09:10:00+07'::timestamptz
      + SUBSTRING(d.delivery_id FROM 2)::integer
        * INTERVAL '1 minute',
    CASE WHEN d.event_id = 'E08'
         THEN 'PARSE_FAILED' ELSE 'PARSED' END,
    'hash-' || d.event_id,
    CASE WHEN d.event_id = 'E08'
         THEN 'INVALID_JSON' ELSE NULL END
FROM deliveries AS d;
```

In this example `event_id` sits on the **envelope** even when payload E08 fails to parse; if a real system only places the ID inside malformed JSON, use source offset/delivery/manifest reconciliation and record the unidentifiable status rather than inventing an ID.

### 12.3. Generating Expected Checks Only from 7 Parsed Logical Events

```sql
INSERT INTO dq_monitor.expected_checks (
    run_id, tenant_id, source_system, event_id,
    rule_id, rule_version, applicable_expected,
    mandatory, reference_snapshot_id
)
SELECT
    e.run_id,
    e.tenant_id,
    e.source_system,
    e.event_id,
    'CUSTOMER_REFERENCE_EXISTS',
    'v1',
    CASE WHEN e.event_id = 'E06'
         THEN false ELSE true END,
    true,
    'customer-ref-R1'
FROM dq_monitor.expected_events AS e
WHERE e.run_id = 'RUN1'
  AND EXISTS (
      SELECT 1
      FROM dq_monitor.raw_receipts AS r
      WHERE r.run_id = e.run_id
        AND r.tenant_id = e.tenant_id
        AND r.source_system = e.source_system
        AND r.event_id = e.event_id
        AND r.parse_status = 'PARSED'
  );
```

In the fixture, E06 is verified by the source as HEARTBEAT so **the customer check rule for SALE** does not apply. A real system must derive applicability from **validated type/schema**, not hardcoded event IDs. These seven checks belong to the *post-parse layer*: E08 parse failure and E09/E10 missing source must be accounted in the **two preceding layers**, not assigned fake P/F on checks that could never be generated.

### 12.4. Attempt Logs: E07 Times Out, Others Succeed

```sql
INSERT INTO dq_monitor.rule_attempts (
    run_id, attempt_id, tenant_id,
    source_system, event_id, rule_id, attempt_number,
    execution_status, started_at, finished_at,
    error_class, trace_id
)
SELECT
    e.run_id, 'ATT-' || e.event_id, e.tenant_id,
    e.source_system, e.event_id, e.rule_id, 1,
    CASE WHEN e.event_id = 'E07'
         THEN 'TIMEOUT' ELSE 'SUCCEEDED' END,
    '2026-12-10 10:25:00+07'::timestamptz,
    '2026-12-10 10:26:00+07'::timestamptz,
    CASE WHEN e.event_id = 'E07'
         THEN 'RULE_WORKER_TIMEOUT' ELSE NULL END,
    'trace-' || e.event_id
FROM dq_monitor.expected_checks AS e
WHERE e.run_id = 'RUN1';
```

E07 **has no trusted rule result** even though the attempt is recorded. In practice, a post-COMMIT timeout may require checking the ledger before retrying; the sample data assumes E07 did not commit.

### 12.5. Six “Sealed” Evidence Entries in the Fixture

```sql
INSERT INTO dq_monitor.evidence_catalog (
    evidence_id, evidence_type, artifact_locator,
    digest_algorithm, artifact_digest,
    sealed, access_class, retention_policy,
    created_at, sealed_at
)
SELECT
    'EV-E' || LPAD(n::text, 2, '0'),
    'RULE_EVALUATION',
    'restricted://dq-fixtures/E' || LPAD(n::text, 2, '0'),
    'SHA-256',
    'illustrative-only-digest-E' || LPAD(n::text, 2, '0'),
    true,
    'DQ_AUDIT_RESTRICTED',
    'TRAINING_FIXTURE',
    '2026-12-10 10:26:00+07'::timestamptz,
    '2026-12-10 10:26:00+07'::timestamptz
FROM generate_series(1,6) AS g(n);
```

**Do not use `illustrative-only-digest-*` as real hashes.** The fixture sets `sealed=true` to demonstrate query verification; a production system must verify digests/content/ACLs/retention and never accept illustrative strings as proof.

### 12.6. Six Results: P3, F1, U1, N/A1

```sql
INSERT INTO dq_monitor.rule_results_current (
    run_id, tenant_id, source_system, event_id,
    rule_id, rule_version, decision_version, attempt_id,
    quality_outcome, reason_code, applicability_verified,
    evidence_id, input_payload_hash,
    reference_snapshot_id, evaluated_at
)
SELECT
    e.run_id, e.tenant_id, e.source_system, e.event_id,
    e.rule_id, e.rule_version,
    1, 'ATT-' || e.event_id,
    CASE e.event_id
      WHEN 'E03' THEN 'FAIL'
      WHEN 'E05' THEN 'INSUFFICIENT_DATA'
      WHEN 'E06' THEN 'NOT_APPLICABLE'
      ELSE 'PASS'
    END,
    CASE e.event_id
      WHEN 'E03' THEN 'REFERENCE_KEY_ABSENT_VERIFIED'
      WHEN 'E05' THEN 'REFERENCE_NOT_READY'
      WHEN 'E06' THEN 'VERIFIED_HEARTBEAT_NOT_SALE'
      ELSE 'REFERENCE_KEY_FOUND'
    END,
    true,
    'EV-' || e.event_id,
    'hash-' || e.event_id,
    'customer-ref-R1',
    '2026-12-10 10:26:00+07'::timestamptz
FROM dq_monitor.expected_checks AS e
WHERE e.run_id = 'RUN1'
  AND e.event_id IN (
      'E01','E02','E03','E04','E05','E06'
  );
```

This sample assumes E03 has proof that the customer key is absent after reference readiness, whereas E05 lacks reference readiness, so **FAIL** and **U** must be separated. E07 has no `rule_results_current` row, placing it in `MISSING_RESULT` via LEFT JOIN from expected checks.

### 12.7. Expectations Table for Self-Reconciliation

| Set | Expected |
| --- | ---: |
| Source manifest logical events | 10 (E01–E10) |
| Raw delivery rows | 9 |
| Unique raw logical events | 8 (E01–E08) |
| Unique parsed logical events | 7 (E01–E07) |
| Unique parse-failed logical events | 1 (E08) |
| Missing source logical events | 2 (E09, E10) |
| Expected rule instances after parse | 7 |
| Verified PASS | 3 (E01,E02,E04) |
| Verified FAIL | 1 (E03) |
| INSUFFICIENT_DATA | 1 (E05) |
| Verified N/A | 1 (E06) |
| MISSING_RESULT | 1 (E07) |

**Four facts hold simultaneously:** incomplete source arrival, one parse failure, one duplicate delivery, and one rule timeout. A dashboard looking only at `COUNT(*)` in `rule_results_current` sees 6 outcomes and misses most of the issues.

## 13. PostgreSQL: Querying Coverage and Evidence from Expected Scope

### 13.1. Counting Source Expected, Arrived, Parsed, Parse-Failed, and Deliveries

The query below counts by expected logical event key. It **does not** double-count E03 because of two deliveries:

```sql
WITH per_expected AS (
    SELECT
        e.run_id,
        e.tenant_id,
        e.source_system,
        e.event_id,
        w.source_sealed,
        w.keyspace_verified,
        receipt.delivery_count,
        receipt.has_parsed,
        receipt.has_parse_failure
    FROM dq_monitor.expected_events AS e
    JOIN dq_monitor.source_windows AS w
      ON w.run_id = e.run_id
     AND w.tenant_id = e.tenant_id
     AND w.source_system = e.source_system
     AND w.window_id = e.window_id
    LEFT JOIN LATERAL (
        SELECT
            COUNT(*)::bigint AS delivery_count,
            COALESCE(
                BOOL_OR(r.parse_status = 'PARSED'), false
            ) AS has_parsed,
            COALESCE(
                BOOL_OR(r.parse_status = 'PARSE_FAILED'), false
            ) AS has_parse_failure
        FROM dq_monitor.raw_receipts AS r
        WHERE r.run_id = e.run_id
          AND r.tenant_id = e.tenant_id
          AND r.source_system = e.source_system
          AND r.event_id = e.event_id
    ) AS receipt ON TRUE
    WHERE e.run_id = 'RUN1'
)
SELECT
    COUNT(*) AS expected_logical_events,
    COUNT(*) FILTER (
        WHERE delivery_count > 0
    ) AS received_logical_events,
    COUNT(*) FILTER (
        WHERE has_parsed
    ) AS parsed_logical_events,
    COUNT(*) FILTER (
        WHERE has_parse_failure AND NOT has_parsed
    ) AS only_parse_failed_logical_events,
    COUNT(*) FILTER (
        WHERE delivery_count = 0
    ) AS missing_source_events,
    SUM(delivery_count) AS raw_delivery_count,
    BOOL_AND(
        source_sealed AND keyspace_verified
    ) AS source_ready
FROM per_expected;
```

Expected fixture output: `10,8,7,1,2,9,true`. With real data, if a logical key has **conflicting payload hashes/source revisions**, you need a conflict metric and must pick the authoritative revision before calling it parseable. `BOOL_OR(PARSED)` is only a minimum coverage check meaning **“at least one delivery parsed”**; it does not replace version/conflict validation and must not be taken as source truth.

### 13.2. Checking Received Keys Outside the Manifest

```sql
SELECT DISTINCT
    r.run_id, r.tenant_id, r.source_system, r.event_id
FROM dq_monitor.raw_receipts AS r
WHERE r.run_id = 'RUN1'
  AND NOT EXISTS (
      SELECT 1
      FROM dq_monitor.expected_events AS e
      WHERE e.run_id = r.run_id
        AND e.tenant_id = r.tenant_id
        AND e.source_system = r.source_system
        AND e.event_id = r.event_id
  );
```

This fixture has no unexpected keys, yet the query still needs to run. Having observed count equal source expected count **does not prove** key-set equality; E09 could be missing while EXTRA arrived instead, keeping both counts equal.

### 13.3. Checking Duplicate Deliveries or Differing Payloads

```sql
SELECT
    run_id, tenant_id, source_system, event_id,
    COUNT(*) AS deliveries,
    COUNT(DISTINCT payload_hash) AS payload_variants,
    CASE
      WHEN COUNT(DISTINCT payload_hash) > 1
        THEN 'POSSIBLE_REVISION_OR_CONFLICT'
      WHEN COUNT(*) > 1
        THEN 'DUPLICATE_DELIVERY_CANDIDATE'
      ELSE 'SINGLE_DELIVERY'
    END AS diagnosis
FROM dq_monitor.raw_receipts
WHERE run_id = 'RUN1'
GROUP BY run_id, tenant_id, source_system, event_id
HAVING COUNT(*) > 1;
```

E03 appears twice with the same `payload_hash`. That can be a normal duplicate delivery; do not double-count it in customer quality. If hashes differ, check source revision/CDC semantics: **differing hashes alone do not prove bad data**, as they may be valid corrections.

### 13.4. Classifying Each Expected Rule Instance with Evidence

A trustworthy collector checks not just `quality_outcome`, but also attempt, version, input hash, and sealed evidence. The query below picks **one row per expected check**:

```sql
WITH classified AS (
    SELECT
        e.run_id,
        e.tenant_id,
        e.source_system,
        e.event_id,
        e.rule_id,
        e.rule_version,
        e.applicable_expected,
        r.quality_outcome,
        r.reason_code,
        a.execution_status,
        ev.sealed AS evidence_sealed,
        CASE
          WHEN r.event_id IS NULL
            THEN 'MISSING_RESULT'
          WHEN a.execution_status IS DISTINCT FROM 'SUCCEEDED'
            THEN 'MISSING_RESULT'
          WHEN r.rule_version IS DISTINCT FROM e.rule_version
            THEN 'STALE_RESULT'
          WHEN r.reference_snapshot_id IS DISTINCT FROM
               e.reference_snapshot_id
            THEN 'STALE_RESULT'
          WHEN source_input.payload_variants <> 1
            OR source_input.has_parsed IS DISTINCT FROM true
            OR r.input_payload_hash IS DISTINCT FROM
               source_input.payload_hash
            THEN 'STALE_RESULT'
          WHEN r.quality_outcome IN ('PASS','FAIL')
           AND e.applicable_expected IS TRUE
           AND ev.sealed IS TRUE
            THEN r.quality_outcome
          WHEN r.quality_outcome = 'NOT_APPLICABLE'
           AND e.applicable_expected IS FALSE
           AND r.applicability_verified IS TRUE
           AND ev.sealed IS TRUE
            THEN 'NOT_APPLICABLE'
          WHEN r.quality_outcome = 'INSUFFICIENT_DATA'
           AND NULLIF(BTRIM(r.reason_code), '') IS NOT NULL
           AND ev.sealed IS TRUE
            THEN 'INSUFFICIENT_DATA'
          ELSE 'MISSING_RESULT'
        END AS effective_outcome
    FROM dq_monitor.expected_checks AS e
    LEFT JOIN dq_monitor.rule_results_current AS r
      ON r.run_id = e.run_id
     AND r.tenant_id = e.tenant_id
     AND r.source_system = e.source_system
     AND r.event_id = e.event_id
     AND r.rule_id = e.rule_id
    LEFT JOIN dq_monitor.rule_attempts AS a
      ON a.run_id = r.run_id
     AND a.attempt_id = r.attempt_id
     AND a.tenant_id = e.tenant_id
     AND a.source_system = e.source_system
     AND a.event_id = e.event_id
     AND a.rule_id = e.rule_id
    LEFT JOIN dq_monitor.evidence_catalog AS ev
      ON ev.evidence_id = r.evidence_id
    LEFT JOIN LATERAL (
      SELECT
          MIN(x.payload_hash) AS payload_hash,
          COUNT(DISTINCT x.payload_hash) AS payload_variants,
          COALESCE(
              BOOL_OR(x.parse_status = 'PARSED'),false
          ) AS has_parsed
      FROM dq_monitor.raw_receipts AS x
      WHERE x.run_id = e.run_id
        AND x.tenant_id = e.tenant_id
        AND x.source_system = e.source_system
        AND x.event_id = e.event_id
    ) AS source_input ON TRUE
    WHERE e.run_id = 'RUN1'
)
SELECT
    event_id, rule_id, applicable_expected,
    quality_outcome, execution_status,
    evidence_sealed, effective_outcome, reason_code
FROM classified
ORDER BY event_id, rule_id;
```

Expected:

```text
E01 PASS
E02 PASS
E03 FAIL
E04 PASS
E05 INSUFFICIENT_DATA
E06 NOT_APPLICABLE
E07 MISSING_RESULT
```

`STALE_RESULT` is a check state meaning **untrusted regarding version/input**, outside the four data outcomes. To maintain the partition `P+F+U+NA+M=N`, reporting may **fold STALE_RESULT into M** after logging its count and reason separately. Never treat STALE_RESULT as valid old PASS/FAIL.

**Query limitation:** it verifies that evidence metadata says `sealed=true`, without reading the artifact to recompute SHA-256; production requires an independent evidence verification workflow. It also assumes one authoritative result per check/run via the primary key; corrections must create decision ledger versions, current projections, and CAS-guarded metric revisions.

### 13.5. Computing Ratios from True Expected Checks

Reuse the **entire `classified` CTE** from Section 13.4 and replace the final SELECT with:

```sql
SELECT
    COUNT(*) AS expected_check_instances,
    COUNT(*) FILTER (
        WHERE effective_outcome = 'PASS'
    ) AS pass_count,
    COUNT(*) FILTER (
        WHERE effective_outcome = 'FAIL'
    ) AS fail_count,
    COUNT(*) FILTER (
        WHERE effective_outcome = 'INSUFFICIENT_DATA'
    ) AS insufficient_count,
    COUNT(*) FILTER (
        WHERE effective_outcome = 'NOT_APPLICABLE'
    ) AS verified_na_count,
    COUNT(*) FILTER (
        WHERE effective_outcome IN (
            'MISSING_RESULT','STALE_RESULT'
        )
    ) AS missing_or_stale_count,
    COUNT(*) FILTER (
        WHERE applicable_expected IS TRUE
    ) AS applicable_expected_count,
    COUNT(*) FILTER (
        WHERE applicable_expected IS NULL
    ) AS applicability_unknown_count,
    ROUND(
        COUNT(*) FILTER (
            WHERE effective_outcome IN ('PASS','FAIL')
        )::numeric
        / NULLIF(
            COUNT(*) FILTER (
                WHERE applicable_expected IS TRUE
            ), 0
        ), 4
    ) AS rule_decision_coverage,
    ROUND(
        COUNT(*) FILTER (
            WHERE effective_outcome = 'PASS'
        )::numeric
        / NULLIF(
            COUNT(*) FILTER (
                WHERE effective_outcome IN ('PASS','FAIL')
            ), 0
        ), 4
    ) AS pass_share_among_decided
FROM classified;
```

Exact results for the fixture:

```text
expected_check_instances = 7
PASS=3, FAIL=1, U=1, verified_NA=1, MISSING=1
applicable_expected_count = 6
rule_decision_coverage = 4/6 ≈ 0.6667
pass_share_among_decided = 3/4 = 0.7500
```

`NULLIF(denominator,0)` yields **SQL NULL** when there is no denominator; dashboards should render "not defined/no applicable scope" per policy instead of defaulting to 0% or 100%.

If `applicability_unknown_count>0`, publish separately the count of rule instances whose applicability branch is undetermined; they **must not automatically become N/A** and cannot be used to claim “overall decision coverage is sufficient”. In the sample data this count is 0 because E01–E07 were all classified by event type. In production, you need an applicability-resolution metric over the **entire expected rule inventory**, since a coverage metric limited to known-applicable instances can mask unclassified groups.

### 13.6. Detecting Orphan Rule Results and Unsealed Source Metrics

In addition to LEFT JOINing from expected checks, check for results outside the expected inventory:

```sql
-- In the demo tables with a FK to expected_checks, this query usually returns 0.
-- It remains a useful control when data spans multiple stores
-- or is ingested prior to FK enforcement.
SELECT r.run_id, r.event_id, r.rule_id
FROM dq_monitor.rule_results_current AS r
WHERE r.run_id = 'RUN1'
  AND NOT EXISTS (
      SELECT 1
      FROM dq_monitor.expected_checks AS e
      WHERE e.run_id = r.run_id
        AND e.tenant_id = r.tenant_id
        AND e.source_system = r.source_system
        AND e.event_id = r.event_id
        AND e.rule_id = r.rule_id
  );
```

And inspect source window status:

```sql
SELECT
    run_id, tenant_id, source_system, window_id,
    expected_event_count, source_sealed,
    keyspace_verified, source_checkpoint,
    source_complete_through, sealed_at
FROM dq_monitor.source_windows
WHERE run_id = 'RUN1'
  AND (
      source_sealed IS DISTINCT FROM true
      OR keyspace_verified IS DISTINCT FROM true
      OR source_checkpoint IS NULL
      OR sealed_at IS NULL
  );
```

If the window is not sealed yet, do not convert `missing_source_count` into confirmed FAIL solely from absent records; keep it provisional/U and watch SLAs. If the window is sealed and E09/E10 remain missing, completeness FAILs at the **source layer**—do not fold those two FAILs into the **seven post-parse rule instances**.

### 13.7. Manifest Count Must Match the Expected Inventory

Even when a window carries `expected_event_count` metadata, loading the expected key inventory might miss rows. Run an independent reconciliation:

```sql
SELECT
    w.run_id,
    w.tenant_id,
    w.source_system,
    w.window_id,
    w.expected_event_count AS declared_expected_count,
    COUNT(e.event_id) AS inventoried_expected_keys,
    CASE
      WHEN w.source_sealed
       AND w.keyspace_verified
       AND COUNT(e.event_id) = w.expected_event_count
        THEN 'MANIFEST_INVENTORY_MATCH'
      ELSE 'MANIFEST_NOT_READY_OR_COUNT_MISMATCH'
    END AS inventory_state
FROM dq_monitor.source_windows AS w
LEFT JOIN dq_monitor.expected_events AS e
  ON e.run_id = w.run_id
 AND e.tenant_id = w.tenant_id
 AND e.source_system = w.source_system
 AND e.window_id = w.window_id
WHERE w.run_id = 'RUN1'
GROUP BY
    w.run_id, w.tenant_id, w.source_system,
    w.window_id, w.expected_event_count,
    w.source_sealed, w.keyspace_verified;
```

The fixture returns `MANIFEST_INVENTORY_MATCH` with `10=10`. **Count equality still does not prove the expected keys are the true set**: verify manifest signature/provenance and source snapshot/sequence ranges; one extra ID offsetting one missing ID still yields matching counts. This check only catches discrepancies between **metadata count and the inventory table**, which is a separate layer from source arrival.

## 14. PostgreSQL: Freshness, Latency, and Versioned Metric Snapshots

### 14.1. Computing Latency per Logical Event, Not per Delivery

Because E03 was sent twice by the broker, to measure *first arrival latency*, take only the first **validly received** timestamp per logical event. Illustrative query on the fixture:

```sql
WITH per_event AS (
    SELECT
        r.tenant_id,
        r.source_system,
        r.event_id,
        MIN(r.event_at) AS event_at,
        MAX(r.event_at) AS latest_declared_event_at,
        MIN(r.ingested_at) AS first_ingested_at,
        COUNT(DISTINCT r.payload_hash) AS payload_variants
    FROM dq_monitor.raw_receipts AS r
    WHERE r.run_id = 'RUN1'
      AND r.parse_status = 'PARSED'
    GROUP BY r.tenant_id, r.source_system, r.event_id
),
stable_events AS (
    SELECT
        tenant_id, source_system, event_id,
        EXTRACT(
            EPOCH FROM (first_ingested_at - event_at)
        ) * 1000 AS arrival_latency_ms
    FROM per_event
    WHERE payload_variants = 1
      AND event_at = latest_declared_event_at
)
SELECT
    source_system,
    COUNT(*) AS sampled_logical_events,
    ROUND(AVG(arrival_latency_ms), 2) AS mean_arrival_ms,
    PERCENTILE_CONT(0.50) WITHIN GROUP (
        ORDER BY arrival_latency_ms
    ) AS p50_arrival_ms,
    PERCENTILE_CONT(0.95) WITHIN GROUP (
        ORDER BY arrival_latency_ms
    ) AS p95_arrival_ms,
    MAX(arrival_latency_ms) AS max_arrival_ms
FROM stable_events
GROUP BY source_system;
```

This measures **over the 7 parsed logical events**, excluding the two missing expected events E09/E10 and parse-failed E08. Viewing only p95 here hides source gaps; display `expected/arrived/parsed` alongside it. For deliveries with conflicting `event_at/source revision`, the query intentionally excludes them from the stable set; emit an **excluded_count** metric and reconciliation pipeline rather than dropping them from the population.

### 14.2. Never Use MAX(event_at) as Proof of Completeness

```sql
SELECT
    MAX(event_at) AS max_event_at_seen,
    MAX(ingested_at) AS latest_ingest_at,
    COUNT(*) AS delivery_count,
    COUNT(DISTINCT (
        tenant_id, source_system, event_id
    )) AS distinct_logical_event_count
FROM dq_monitor.raw_receipts
WHERE run_id = 'RUN1';
```

`MAX(event_at)` only shows the **highest timestamp seen**, not whether E09/E10 arrived. A future-dated event from clock skew can push max far ahead. To prove completeness, use independent expected keys/manifests/checkpoints—never highest timestamps.

### 14.3. Detecting Pending U and SLA Breaches Using a Fixed Cutoff

Suppose a pending result has `evaluated_at=10:26` and `reason_code=REFERENCE_NOT_READY`. Evaluate backlog age:

```sql
SELECT
    r.event_id,
    r.rule_id,
    r.quality_outcome,
    r.reason_code,
    r.evaluated_at,
    EXTRACT(
        EPOCH FROM (
            '2026-12-10 11:00:00+07'::timestamptz
            - r.evaluated_at
        )
    ) / 60 AS minutes_since_evaluation
FROM dq_monitor.rule_results_current AS r
WHERE r.run_id = 'RUN1'
  AND r.quality_outcome = 'INSUFFICIENT_DATA';
```

**Note:** age since `evaluated_at` is not necessarily true **pending age** if U was previously detected across earlier attempts; production needs `first_entered_pending_at`, `last_rechecked_at`, and `business_deadline` from a decision/pending ledger. Never reset pending age on each retry to evade SLAs.

### 14.4. Storing a Metric Ratio with Numerator, Denominator, and Proof

Create an illustrative artifact for a metric point from the fixture:

```sql
INSERT INTO dq_monitor.evidence_catalog (
    evidence_id, evidence_type, artifact_locator,
    digest_algorithm, artifact_digest,
    sealed, access_class, retention_policy,
    created_at, sealed_at
) VALUES (
    'EV-METRIC-RUN1',
    'METRIC_RECONCILIATION',
    'restricted://dq-fixtures/metric-RUN1',
    'SHA-256',
    'illustrative-only-metric-digest',
    true,
    'DQ_AUDIT_RESTRICTED',
    'TRAINING_FIXTURE',
    '2026-12-10 10:35:00+07',
    '2026-12-10 10:35:00+07'
);

WITH expected AS (
    SELECT COUNT(*)::numeric AS n
    FROM dq_monitor.expected_events
    WHERE run_id = 'RUN1'
      AND tenant_id = 'T1'
      AND source_system = 'SALES_A'
),
arrived AS (
    SELECT COUNT(*)::numeric AS n
    FROM dq_monitor.expected_events AS e
    WHERE e.run_id = 'RUN1'
      AND e.tenant_id = 'T1'
      AND e.source_system = 'SALES_A'
      AND EXISTS (
        SELECT 1
        FROM dq_monitor.raw_receipts AS r
        WHERE r.run_id = e.run_id
          AND r.tenant_id = e.tenant_id
          AND r.source_system = e.source_system
          AND r.event_id = e.event_id
      )
)
INSERT INTO dq_monitor.metric_snapshots (
    run_id, metric_id, metric_definition_version,
    scope_key, metric_revision, numerator, denominator,
    value, unit, collection_state,
    calculated_at, evidence_id
)
SELECT
    'RUN1',
    'dq.source_arrival_coverage',
    'v1',
    'T1|SALES_A|W09|source-manifest-M1',
    1,
    a.n,
    e.n,
    a.n / NULLIF(e.n,0),
    'ratio',
    'COMPLETE_AS_OF_CUTOFF',
    '2026-12-10 10:35:00+07'::timestamptz,
    'EV-METRIC-RUN1'
FROM expected AS e
CROSS JOIN arrived AS a;
```

Result ratio **8/10 = 0.8**. `collection_state='COMPLETE_AS_OF_CUTOFF'` means **measurement of arrived events as of the sealed scope/cutoff is complete**, **not** that data quality PASSed: coverage is only 80%, with two expected events missing. A real system sets complete status only after verifying manifest + keyspace + evidence integrity; the fixture assumes those proofs.

### 14.5. Metric Revisions After Late Data or Corrections

If E09 arrives late and the producer verifies the payload belongs to the same expected window, `received` changes 8→9, coverage 0.8→0.9. Do not overwrite metric revision 1's row:

```text
metric_id/source_scope = dq.source_arrival_coverage / T1-SA-W09
revision 1: 8/10, as_of=10:35, COMPLETE_AS_OF_CUTOFF
revision 2: 9/10, as_of=11:05, REVISED
revision 2 supersedes revision 1
```

When it is a **late delivery past SLA**, current coverage may rise yet the **historical timeliness breach** must be preserved. For windowed summary tables, version guards must prevent metric revision 1 from overwriting revision 2 during collector retries.

### 14.6. Checking Completeness of Metric Snapshots

A monitoring system also needs an expected metric inventory:

```text
expected_metrics_per_window =
  source_arrival_coverage
  parse_success_share
  mandatory_rule_decision_coverage
  applicable_rule_fail_share
  pending_reference_age
  publish/consumer_checkpoint_lag
```

If the source, evaluator, or metrics pipeline stops, seeing no new metric series points is a **monitoring failure**, not metric value=0. Use `last_successful_metric_at` from a scheduler/independent observer, expected-window checks, or an externally monitored `present`/heartbeat signal. Never build the expected metric list from the metrics that happened to arrive.

## 15. Emitting Metrics to the Monitoring System: Cardinality, Sampling, and Cost

### 15.1. Layering Sources of Truth and Display Signals

| Layer | Contents | Strengths / Limits |
| --- | --- | --- |
| Source & expected manifests | Raw data, expected key ranges, checkpoints | Ground truth for completeness; can be large. |
| Decision/evidence ledger | Outcome per rule instance/version | Audit/replay; contains sensitive metadata requiring ACLs. |
| Aggregate metric snapshots | Numerator/denominator/cohort/window/definition version | Reproducible, easy to reconcile. |
| Monitoring time series | Low-cardinality counts/gauges/histograms | Fast dashboards/alerts; should not be the sole audit source. |
| Logs/traces | Diagnostic events with correlation IDs | Debugging; varies in sampling/retention. |

Choose an auditable data store for decisions/evidence; Prometheus/OpenTelemetry or equivalent platforms serve to **emit signals** from verified data rather than replacing the ledger.

### 15.2. Counters, Gauges, and Histograms

**Counters** suit cumulative operational event counts such as `rule_attempt_timeout_total` or `evidence_verification_failures_total`, with emission/replay guards against double-counting.

**Gauges** suit `pending_rule_instances`, `metric_pipeline_lag_seconds`, `current_reference_readiness_percent`, and `last_successful_run_timestamp_seconds`; gauges represent instantaneous state, not cumulative historical totals.

**Histograms** suit `dq_rule_evaluation_duration_seconds` and `source_arrival_lag_seconds`. Choose buckets aligned with SLAs and include sample counts. Never apply undisclosed sampling rates and extrapolate total durations/ratios from sampled logs.

### 15.3. Illustrative Monitoring Exposition Example

```text
# TYPE dq_rule_attempts_total counter
dq_rule_attempts_total{service="DATA_QUALITY",rule="CUSTOMER_REFERENCE_EXISTS",status="TIMEOUT",source="SALES_A"} 2

# TYPE dq_pending_rule_instances gauge
dq_pending_rule_instances{service="DATA_QUALITY",rule="CUSTOMER_REFERENCE_EXISTS",source="SALES_A"} 23

# TYPE dq_last_successful_evaluation_timestamp_seconds gauge
dq_last_successful_evaluation_timestamp_seconds{service="DATA_QUALITY",source="SALES_A"} 1796880000
```

These numbers are examples and **do not correspond directly to fixture RUN1**. Unix-second timestamps must be generated from real timestamps, not mismatched date strings. When exporting to a metrics backend, follow the naming/semantic conventions of the deployed platform and instrumentation version.

### 15.4. Never Put High-Cardinality IDs in Metric Labels

Labels that are **generally reasonable** under bounded scope:

```text
service, environment, bounded_source, rule_id,
rule_version_group, outcome, execution_status,
severity, region
```

Labels that are **dangerous** when cardinality is nearly unbounded:

```text
event_id, document_id, customer_id, raw_sql,
payload_hash, evidence_id, trace_id, attempt_id,
full_error_message, arbitrary_user_id
```

One time series per event/document causes cardinality explosions, high cost, and PII exposure risks. Detailed data belongs in permission-controlled ledgers/logs/traces. If tenants number in the millions, consider tenant **tiers/segments** or DB/warehouse metric snapshots rather than making every tenant a time-series label.

### 15.5. Metrics Emitted from Retries Must Avoid Double-Counting

A worker might emit an increment to `rule_decision_pass_total` and then crash before ACK. Upon retry, it sends the increment again; monitoring counts two PASSes. Safe approaches:

1. Persist the authoritative decision with an idempotency key.
2. Recompute metrics from latest decisions/expected inventory or transactional change events with an inbox.
3. Emit **window-level value/snapshot versions** when reconciliation is needed.
4. Deduplicate/reconcile on the collector; never assume an HTTP call to a metric backend is exactly-once.

Attempt counters may increment because retries are real operational events, yet **never** treat them as counts of logical data PASS/FAIL.

### 15.6. Sampling and Total Countability

If the log pipeline samples 10% of INFO events, `COUNT(*)` on sampled logs is **not** total raw receipts. Histograms may sample per policy while recording sampling rate/estimates, but **do not measure expected completeness from sampled events** without proper statistical methodology and confidence intervals. Publish-gating checks and critical SLAs should use **full accounting** or source manifest/control-total evidence, not sampled traces alone.

### 15.7. Tracking Observability Costs

Operational metrics for the monitoring system itself:

- `log_bytes_ingested_per_day`, `log_drop_count`, and retention tiers.
- `metric_active_series_count`, label cardinality per source.
- `evidence_storage_bytes`, artifact verification queue.
- `metric_ingestion_lag`, `evidence_seal_latency`.
- `cost_per_1m_rule_instances` split across compute/storage/egress.
- `audit_lookup_success_rate` for evidence refs still within retention.

Never optimize cost by stopping the persistence of **critical decision-sealing evidence** without a risk review. Instead, trim DEBUG verbosity, aggregate low-cardinality metrics, and pick policy-aligned retention tiers.

## 16. Java 17: Collecting Results with Denominators, Versions, and Evidence

This section provides **a standalone Java 17 class compilable with standard JDK 17**. It simulates the **measurement collector** layer without accessing a DB, writing files, or sending real metrics. Inputs are lists of expected rule instances and authoritative decisions; output is counts/ratios. Key points: **do not count attempts**, reject duplicate current decisions, verify versions/hashes/references, and distinguish N/A/U/M.

### 16.1. A Metric Collector Driven by Expected Work

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class QualityMonitoringCollector {

    public enum Outcome {
        PASS, FAIL, INSUFFICIENT_DATA, NOT_APPLICABLE
    }

    public enum Effective {
        PASS, FAIL, INSUFFICIENT_DATA, NOT_APPLICABLE,
        MISSING_RESULT, STALE_RESULT
    }

    public record Key(
        String runId,
        String tenantId,
        String sourceSystem,
        String eventId,
        String ruleId
    ) {}

    public record Expected(
        Key key,
        String ruleVersion,
        String payloadHash,
        String referenceSnapshotId,
        Boolean applicableExpected
    ) {}

    public record Decision(
        Key key,
        String ruleVersion,
        String payloadHash,
        String referenceSnapshotId,
        Outcome outcome,
        String reasonCode,
        boolean executionSucceeded,
        boolean applicabilityVerified,
        boolean evidenceSealed
    ) {}

    public record Report(
        long expected,
        long applicableExpected,
        long pass,
        long fail,
        long insufficient,
        long verifiedNotApplicable,
        long missing,
        long stale,
        Double decisionCoverage,
        Double passShareAmongDecided
    ) {}

    public static Effective classify(
        Expected expected,
        Decision decision
    ) {
        Objects.requireNonNull(
            expected, "Expected rule instance is required"
        );
        if (decision == null || !decision.executionSucceeded()) {
            return Effective.MISSING_RESULT;
        }
        if (!Objects.equals(
                    expected.key(), decision.key())
                || !Objects.equals(
                    expected.ruleVersion(), decision.ruleVersion())
                || !Objects.equals(
                    expected.payloadHash(), decision.payloadHash())
                || !Objects.equals(
                    expected.referenceSnapshotId(),
                    decision.referenceSnapshotId())) {
            return Effective.STALE_RESULT;
        }
        if (!decision.evidenceSealed()
                || decision.outcome() == null) {
            return Effective.MISSING_RESULT;
        }

        return switch (decision.outcome()) {
            case PASS -> Boolean.TRUE.equals(
                    expected.applicableExpected())
                ? Effective.PASS
                : Effective.MISSING_RESULT;
            case FAIL -> Boolean.TRUE.equals(
                    expected.applicableExpected())
                ? Effective.FAIL
                : Effective.MISSING_RESULT;
            case NOT_APPLICABLE -> Boolean.FALSE.equals(
                    expected.applicableExpected())
                && decision.applicabilityVerified()
                ? Effective.NOT_APPLICABLE
                : Effective.MISSING_RESULT;
            case INSUFFICIENT_DATA ->
                decision.reasonCode() != null
                && !decision.reasonCode().isBlank()
                ? Effective.INSUFFICIENT_DATA
                : Effective.MISSING_RESULT;
        };
    }

    public static Report summarize(
        List<Expected> expectedList,
        List<Decision> currentDecisions
    ) {
        Objects.requireNonNull(expectedList);
        Objects.requireNonNull(currentDecisions);

        Map<Key, Expected> expectedByKey = new HashMap<>();
        for (Expected e : expectedList) {
            if (e == null || e.key() == null
                    || expectedByKey.putIfAbsent(
                        e.key(), e) != null) {
                throw new IllegalArgumentException(
                    "Duplicate or invalid expected check"
                );
            }
        }

        Map<Key, Decision> decidedByKey = new HashMap<>();
        for (Decision d : currentDecisions) {
            if (d == null || d.key() == null
                    || !expectedByKey.containsKey(d.key())
                    || decidedByKey.putIfAbsent(
                        d.key(), d) != null) {
                throw new IllegalArgumentException(
                    "Unexpected/duplicate current decision"
                );
            }
        }

        long pass = 0, fail = 0, unknown = 0;
        long notApplicable = 0, missing = 0, stale = 0;
        long applicableExpected = 0;

        for (Expected expected : expectedList) {
            if (Boolean.TRUE.equals(
                    expected.applicableExpected())) {
                applicableExpected++;
            }
            Effective state = classify(
                expected, decidedByKey.get(expected.key())
            );
            switch (state) {
                case PASS -> pass++;
                case FAIL -> fail++;
                case INSUFFICIENT_DATA -> unknown++;
                case NOT_APPLICABLE -> notApplicable++;
                case MISSING_RESULT -> missing++;
                case STALE_RESULT -> stale++;
            }
        }

        long decided = pass + fail;
        Double decisionCoverage = applicableExpected == 0
            ? null
            : (double) decided / applicableExpected;
        Double passShare = decided == 0
            ? null
            : (double) pass / decided;

        return new Report(
            expectedList.size(),
            applicableExpected,
            pass, fail, unknown, notApplicable,
            missing, stale,
            decisionCoverage, passShare
        );
    }

    public static void main(String[] args) {
        List<Expected> expected = new ArrayList<>();
        List<Decision> results = new ArrayList<>();
        for (int i = 1; i <= 7; i++) {
            String eventId = "E" + String.format("%02d", i);
            Key k = new Key(
                "RUN1", "T1", "SALES_A", eventId,
                "CUSTOMER_REFERENCE_EXISTS"
            );
            expected.add(new Expected(
                k, "v1", "hash-" + eventId,
                "customer-ref-R1", i != 6
            ));
            if (i == 7) {
                // Worker TIMED_OUT -> no trustworthy decision.
                continue;
            }
            Outcome outcome = switch (i) {
                case 3 -> Outcome.FAIL;
                case 5 -> Outcome.INSUFFICIENT_DATA;
                case 6 -> Outcome.NOT_APPLICABLE;
                default -> Outcome.PASS;
            };
            String reason = switch (i) {
                case 3 -> "REFERENCE_KEY_ABSENT_VERIFIED";
                case 5 -> "REFERENCE_NOT_READY";
                case 6 -> "VERIFIED_HEARTBEAT_NOT_SALE";
                default -> "REFERENCE_KEY_FOUND";
            };
            results.add(new Decision(
                k, "v1", "hash-" + eventId,
                "customer-ref-R1",
                outcome, reason,
                true, true, true
            ));
        }

        Report report = summarize(expected, results);

        if (report.expected() != 7
                || report.pass() != 3
                || report.fail() != 1
                || report.insufficient() != 1
                || report.verifiedNotApplicable() != 1
                || report.missing() != 1
                || report.stale() != 0
                || report.applicableExpected() != 6) {
            throw new AssertionError(
                "Unexpected monitoring report: " + report
            );
        }

        // Demo output: only bounded aggregate counts.
        // Use a proper structured logging library in production.
        System.out.printf(
            "expected=%d applicable=%d pass=%d fail=%d "
              + "unknown=%d na=%d missing=%d stale=%d%n",
            report.expected(), report.applicableExpected(),
            report.pass(), report.fail(), report.insufficient(),
            report.verifiedNotApplicable(),
            report.missing(), report.stale()
        );
        System.out.printf(
            "decision_coverage=%s pass_share_decided=%s%n",
            report.decisionCoverage(),
            report.passShareAmongDecided()
        );
    }
}
```

### 16.2. Expected Output

```text
expected=7 applicable=6 pass=3 fail=1 unknown=1 na=1 missing=1 stale=0
decision_coverage=0.6666666666666666 pass_share_decided=0.75
```

Java returns `Double=null` for ratios lacking a denominator; **never** return a fake `1.0` when `expected=0`. Format/round appropriately when exporting metrics (e.g., `0.6667`), while preserving integer numerator/denominator so reporting precision is not lost. This number reflects only **rule decision coverage over the 7 parsed events**, not `source arrival=8/10` or `parse success=7/8`.

### 16.3. Safeguards Provided by the Code

| Mechanism | Failure Mode Prevented |
| --- | --- |
| `Map<Key,Expected>` duplicate check | Duplicate rule instances in expected catalog. |
| `Map<Key,Decision>` duplicate check | Counting two authoritative decisions for the same run/rule. |
| Comparing `key/ruleVersion/payloadHash/referenceSnapshotId` | Using stale results or mismatched context. |
| `executionSucceeded` | Timeout turning into data FAIL. |
| `evidenceSealed` | Trusting P/F without proof. |
| `Boolean.TRUE/FALSE` for applicability | UNKNOWN defaulting to N/A. |
| `reasonCode` for U | Ensuring U is explainable. |
| Separating `missing` and `stale` | Easier alerting for execution errors vs. version sync issues. |
| Not counting attempts in `summarize` | Retries multiplying logical rule instances. |

### 16.4. Limitations to Address for Production

This demo class **does not verify evidence artifact contents**, read manifests/expected source windows, run SQL, store decision ledgers/metric versions, or manage U ownership or incident closure. `Decision.evidenceSealed=true` is merely caller-supplied input; production requires:

1. **Trusted evidence verifier** reading evidence manifests, permissions, and hashes before publishing P/F/N/A.
2. **Authoritative decision store** with CAS/versioning and pinned source snapshots.
3. **Persistence/outbox** committing decisions and signals under idempotency keys.
4. **Metrics writer** emitting metric ID/definition/denominator/revision without double-counting.
5. **Stateful pending manager** tracking first-U-at, retry triggers/deadlines, and reference readiness.
6. **Consumer reconciliation** verifying downstream data applied the right decision/version.

If a `PASS` decision arrives while `applicableExpected=null`, the demo collector marks it `MISSING_RESULT` (untrusted applicability), **never turning it into N/A or PASS**. Production systems may use `INSUFFICIENT_DATA_FROM_MEASUREMENT` instead of MISSING, provided it stays **separate from verified DQ PASS/FAIL** with a clearly documented taxonomy.

### 16.5. Tests for the Collector

Add tests yourself:

1. E02 returns `PASS` with a different `referenceSnapshotId` → `STALE_RESULT`.
2. E06 is N/A with `applicabilityVerified=false` → `MISSING_RESULT`, not verified N/A.
3. E03 is FAIL with `evidenceSealed=false` → `MISSING_RESULT`, not verified FAIL.
4. E05 is U with `reasonCode=""` → `MISSING_RESULT`.
5. Add two results with the same `Key` → collector rejects duplicates without double-counting.
6. Remove all expected checks → denominator 0, `decisionCoverage=null`, not 100%.
7. Submit a result whose event key is absent from expected → reject unexpected output.
8. Change amount/currency in source while keeping old payload hash in expected → test data lineage/canonical-hash conflict; ensure callers recompute hashes from the **actual payload** before collecting.

**Takeaway from the Java example:** generating quality reports requires **first verifying the expected measurement set, execution status, and evidence**, and only then counting P/F/U/N/A. Skipping these layers makes code run fast while rendering charts untrustworthy.

## 17. SLIs, SLOs, and Actionable Alerts

### 17.1. SLI Is the Measurement, SLO Is the Target, Alert Is an Operational Decision

Example for a sales source:

```yaml
service: "DATA_QUALITY"
sli_id: "source_arrival_coverage_by_cutoff"
definition_version: "v2"
scope:
  source: "SALES_A"
  grain: "expected_logical_event"
  window: "hourly"
slo:
  target: 0.995
  evaluation_period: "rolling_30_days"
  cutoff_policy: "manifest_sealed_plus_15m"
alert:
  condition: "coverage_below_slo_and_expected_scope_verified"
  minimum_expected_sample: 100
  owner: "sales-data-ingestion"
  severity: "based_on_impact_and_duration"
```

**This is an illustrative SLO, not a universal standard.** A 99.5% target and minimum 100 expected events must be chosen based on risk, source schedule, business impact, and manifest reliability; do not apply it blindly to a source emitting 5 records/day.

### 17.2. Separating SLIs Across Three Domains

| Domain | SLI | Guarantee Provided |
| --- | --- | --- |
| **Input data** | Source arrival, parse success, expected partition coverage. | Source is complete/readable within scope. |
| **Measurability** | Rule execution coverage, P/F decision coverage, U/M age, evidence integrity. | Check system has sufficient evidence to conclude. |
| **Post-check data** | Confirmed fail rate, reference consistency, uniqueness, truth-sample accuracy, timeliness. | Observed data quality conforms to contract. |
| **Consumed output** | Decision publish, consumer applied version, checkpoint reconciliation. | Downstream consumers receive the right approved version. |

An SLO on “rules scored on time” is a **measurement SLO**, not necessarily “percentage of valid source records”. A spike in U may come from reference lag; a spike in FAIL may mean the measurement system found more real defects after coverage improved.

### 17.3. Do Not Page On-Call for Every Single-Record FAIL

One record missing `customer_id` is a data defect suited for quarantine/ticketing; it rarely merits waking up on-call. Page when:

- A critical source loses an entire partition/window.
- Confirmed FAIL rate crosses threshold on a **trustworthy denominator**.
- Mandatory U/M counts are large or pending age breaches SLA.
- Reference CDC/manifest fails to advance across multiple windows.
- Evidence integrity mismatches or consumers apply wrong decision revisions.
- A data product hard gate is BLOCKED and threatens a deadline.

Every alert needs a runbook, business impact, owner, and action. If on-call can do nothing besides “check the dashboard”, adjust routing or add a remediation workflow.

### 17.4. Multi-Window and Minimum Sample Thresholds

An error rate over 2 events fluctuates wildly; naive arithmetic alerts like `FAIL/2 > 10%` are noisy. Combine:

1. **Fast window** to catch sudden spikes or hard safety violations.
2. **Long window** to confirm trends and limit false positives.
3. **Minimum sample/expected counts** tailored by source type.
4. **Absolute count/impact** for critical defects even when the denominator is small.
5. **Data readiness**: while the source is unsealed, alert on readiness/missing evidence instead of “quality failure rate rising”.

If the organization uses SLOs/error budgets, **burn-rate alerts** over fast/slow windows can work well. Always expose numerator/denominator and violation nature; never fold `U/MISSING` into “confirmed data error” just to produce one simple number.

### 17.5. Routing Alerts by Failure Type

| Situation | Signal | Primary Owner |
| --- | --- | --- |
| E09/E10 missing after source sealed | `source_gap_count=2` | Producer/ingestion. |
| E08 parse FAIL | `parse_failure_count=1` | Producer schema/serializer. |
| E03 customer reference absent verified | `confirmed_fail_count=1` | DQ data steward/source business owner. |
| E05 U due to unsealed reference | `reference_pending_count=1` | Reference CDC/registry owner. |
| E06 N/A with proof | `verified_not_applicable_count=1` | No incident needed; monitor unusual subtype shares. |
| E07 timeout with no decision | `missing_result_count=1` | Rule engine/infra owner. |
| Dashboard silent for 2 hours | `metric_pipeline_stale` | Observability/scheduler owner. |
| Consumer holds decision v1 after v2 published | `consumer_revision_lag` | Downstream consumer/data product owner. |

These alerts can occur together in one major incident. Correlate by `run_id/source/window/reference checkpoint` and deduplicate incidents to avoid paging storms for one root cause, while recording **each impact category** in evidence.

### 17.6. Alert States and Ack/Closure

```text
DETECTED -> OPEN -> ACKNOWLEDGED -> INVESTIGATING
         -> MITIGATED -> VERIFIED_CLOSED
         -> REOPENED (if new evidence or regression)
```

`MITIGATED` may mean a source replay has started, whereas `VERIFIED_CLOSED` requires **expected keys accounted, rule results rechecked, consumers reconciled, and historical SLA breaches retained**. Never close an alert simply because a new metric value dropped after the denominator changed.

### 17.7. Alerting on the Monitoring System Itself

Maintain an independent signal for when:

```text
expected_window_exists = true
last_metric_ingest_age > allowed_delay
OR last_manifest_seen_age > source_schedule_allowance
OR expected_check_inventory_not_created
OR evidence_verification_worker_stopped
```

If the collector stops completely, “0 quality failures” means **no data**, not a healthy service. Heartbeats emitted by the same collector can also stop when the collector dies; use a scheduler/source-of-truth outside the collector to detect absences.

### 17.8. Alert False Positives

Whenever alert thresholds change:

- Evaluate over historical windows with compatible cohorts/definition versions.
- Compare TP/FP/FN/TN against owner-reviewed incidents/ground truth.
- Preserve valid exceptions: holidays, planned maintenance, manifest-backed zero-volume sources.
- Measure not only precision on fired alerts: also inspect missed incidents.
- Never “fix” false alarms by converting U→N/A or dropping problematic sources from the denominator.

Monitoring alerts are themselves **a rule set needing quality testing**, not exempt from data profiling, edge cases, and regression tests.

## 18. Runbook: Investigating from a Dashboard Number Back to Source Evidence

### 18.1. Hands-On Scenario from Fixture RUN1

Window W09's dashboard shows:

```text
source arrival: 8/10 = 80%
parse success on arrived logical events: 7/8 = 87.5%
rule decision coverage on applicable instances: 4/6 ≈ 66.67%
pass share among decided: 3/4 = 75%
verified FAIL: E03
U due to reference readiness: E05
verified N/A: E06
missing rule result: E07
raw E03 duplicate delivery: D03 and D09
```

**All of these signals are simultaneously true** with zero contradiction. Reporting only “FAIL count = 1” blinds operators to missing E09/E10, unparseable E08, unchecked E07, and reference-waiting E05.

### 18.2. Step A — Verify Metric Freshness and Meaning

1. Identify `metric_id` and `definition_version`; inspect numerator/denominator, not merely a percentage.
2. Check `tenant,source,window_id,rule_id,rule_version,as_of_cutoff`.
3. Inspect `calculated_at` and `last_metric_ingested_at`; verify whether the metric is stale.
4. Check source/manifest sealed status, keyspace verification, snapshots/checkpoints.
5. Compare revisions of the metric for the same scope; avoid reading an old revision after a backfill.
6. Compare only against baselines sharing semantics/cohorts without mixing populations.

If `metric_definition_version` or the denominator changed from yesterday, do not jump to conclusions about quality improving/degrading. Perform a restatement or mix/coverage shift analysis.

### 18.3. Step B — Trace Expected Source Keys

1. Extract expected events E01–E10 from the source manifest.
2. Group raw receipts by `tenant,source,event_id`; observe E01–E08 arrived, E03 repeated.
3. Anti-join expected→raw to identify missing E09/E10; if manifest is sealed/verified and past cutoff, confirm a source completeness issue.
4. Verify E08 has raw evidence and parse error `INVALID_JSON`; do not assign parse PASS.
5. Check for unexpected deliveries outside the manifest; count equality is insufficient.
6. Record queries/results/evidence refs while keeping sensitive raw payloads out of incident messages.

### 18.4. Step C — Trace Expected Rule Instances

1. Select the **seven parsed events** for the rule example; confirm why E08/E09/E10 generated no expected check in the post-parse layer.
2. Inspect rule catalog `CUSTOMER_REFERENCE_EXISTS/v1` and applicability.
3. LEFT JOIN expected checks→attempts→current results→evidence catalog.
4. E01/E02/E04 PASS, E03 FAIL with proof, E05 U due to reference, E06 N/A with subtype proof, E07 M.
5. For E07, inspect `ATT-E07 TIMEOUT`, retry worker/reconcile; never manufacture a fake FAIL verdict.
6. For E05, check reference coverage and pending age; schedule a recheck rather than assuming customer non-existence.
7. For E03, use reference snapshot/effective time to confirm a true violation rather than trusting `JOIN NULL` blindly.

### 18.5. Step D — Route, Remediate, and Check Impact

| Issue Group | Action | Closure Evidence |
| --- | --- | --- |
| Missing source E09/E10 | Producer replay / reconcile source ranges. | Expected IDs have receipts or approved business exclusion; SLA history preserved. |
| Parse error E08 | Fix serializer/transform and version schema. | New raw revision parses; rule re-evaluation has evidence. |
| Verified FAIL E03 | Quarantine / review source business record. | Corrected source or approved waiver, rule decision revision. |
| Reference pending E05 | Reference owner seals snapshot/keyspace through event time. | Rule recheck P/F, pending closed with proof. |
| Missing result E07 | Rule engine retry; inspect ledger to avoid duplicate commits. | Verified decision persisted, idempotent evidence link. |
| Duplicate D09 | Verify deduplication and current projection. | Single logical effect; raw audit preserves both deliveries. |
| Consumer stale | Replay outbox / version guard. | Applied version/checkpoint and materialized totals correct. |

Never trigger a blanket “rerun all” without pinning source/rule/reference versions and verifying idempotency. When bad data has already been published, run impact analysis by partitions/windows/consumers plus a backfill/reconciliation runbook.

### 18.6. Step E — Recompute Metrics and Preserve History

After remediation:

1. Rebuild expected/observed/current decision counts for the same source snapshot or create a new audited snapshot/version.
2. Emit a new metric revision; **never delete prior metric revisions**.
3. Verify rule decision versions, source correction provenance, and reprocessing checkpoints.
4. Reconcile downstream; if errors affected published reports, rebuild impacted partitions/aggregates.
5. Preserve historical freshness/timeliness SLA violations even when current completeness rises.
6. Recompute measurement coverage/P/F/U/M post-fix without altering sample sizes/cohorts covertly.
7. Close the incident only if owners accept residual U/M, recheck evidence exists, and post-fix monitoring is scheduled.

### 18.7. Evidence-First Incident Record Template

```yaml
incident_id: "INC-DQ-RUN1-W09"
service: "DATA_QUALITY"
state: "INVESTIGATING"
tenant_id: "T1"
source_system: "SALES_A"
window_id: "W09"
source_manifest_id: "producer-verified-manifest-M1"
source_checkpoint: "topic-08-offset-300"
observations:
  expected_logical_events: 10
  arrived_logical_events: 8
  parseable_logical_events: 7
  duplicate_deliveries: 1
  expected_rule_instances: 7
  verified_pass: 3
  verified_fail: 1
  insufficient_data: 1
  verified_not_applicable: 1
  missing_rule_results: 1
evidence:
  missing_source_keys_ref: "restricted:E09-E10"
  parse_failure_ref: "restricted:E08"
  rule_failure_ref: "EV-E03"
  reference_pending_ref: "EV-E05"
  timeout_trace_ref: "trace-E07"
owners:
  source: "sales-ingestion"
  parser: "sales-schema-steward"
  reference: "customer-registry"
  evaluator: "dq-platform"
next_action: "reconcile source and rerun missing checks"
closure_requirements:
  - "expected key coverage accounted"
  - "mandatory U/M reviewed or resolved"
  - "consumers reconciled to authoritative decisions"
  - "historical SLA breaches and RCA retained"
```

Values like `restricted:...` and `EV-E03` are **illustrative identifiers** and do not replace real artifacts. Incidents should store permission-controlled references and evidence hashes where available, rather than embedding full source payloads.

### 18.8. Anti-Patterns in Quality Monitoring

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Looking only at `job_status=SUCCEEDED`. | Misses data FAILs, U, and missing sources. | Three layers (source/execution/DQ) plus evidence. |
| `COUNT(FAIL)=0` on an empty result table. | Dead workers or sources produce a false-green dashboard. | Expected inventory + stale metric alerts. |
| Computing denominator from PASS rows. | Rate is always 100%. | Independent expected manifests / expected rule instances. |
| Folding U into FAIL or N/A. | Misdiagnosis and misleading reports. | Taxonomy separating 4 outcomes + M. |
| Counting retries as multiple FAILs. | Inflated error counts / alert storms. | Idempotent decision keys, separate attempt metrics. |
| Averaging percentages across tenants. | Aggregate ratio ignores true denominators. | Sum numerators/denominators at matching grain. |
| Using sampled INFO logs for counts. | Silently drops 90% of events. | Ledger/manifest accounting; log sampling for diagnosis only. |
| Putting event/customer IDs in metric labels. | Cardinality explosion and PII leaks. | Low-cardinality labels; details in restricted evidence store. |
| Storing hashes without artifacts/versions. | Cannot prove original inputs. | Verified evidence locator + digest + retention. |
| Using max event time to prove full source. | Misses key ranges/partitions. | Producer manifests/checkpoints. |
| Joining history against latest reference. | False FAIL/PASS on historical runs after CDC edits. | As-of snapshots and reference completeness. |
| Deleting old metrics/decisions on correction. | Loses audit and SLA history. | Append revisions / `supersedes`. |
| Assuming outbox dispatched means consumer applied. | Downstream stays stale. | Applied version/checkpoint reconciliation. |
| Closing alerts when source count matches. | Missing keys may be masked by extra keys. | Two-way set equality / sequence / manifest proof. |
| Not monitoring the metrics pipeline itself. | Silent dashboards look clean. | Independent expected-heartbeat / ingest lag. |

### 18.9. Verifying That Remediation Truly Succeeded

An incident is only resolved from a data perspective when:

- Expected raw/source/partition scope is accounted for with evidence.
- Mandatory rule instances have trusted P/F, verified N/A, or remaining U/M handled per policy.
- True FAILs are fixed at the source/transform or carry documented risk acceptance; PASS is never faked.
- Result reference/contract versions match the run, and all required evidence refs remain retrievable.
- Publish/consumer checkpoints and derived aggregates are reconciled.
- Metric revisions, outage durations, and historical SLA breaches are preserved.
- RCA records root cause, owner, regression tests, and an observation window.

Do not demand that every FAIL disappear **at all costs**: genuine bad records belong in quarantine/tickets. The goal is **knowing accurately how high quality is, what remains unknown, and which actions completed**, not merely turning dashboards green.

## 19. Practice Exercises with Answers

### Exercise 1 — Separating Metrics, Logs, and Evidence

A dashboard reports `dq_fail_count=10`; logs record `RULE_EVALUATION_FINISHED`; evidence stores source snapshot/rule ID/version. Explain the distinct role of each.

**Answer:** Metric `dq_fail_count=10` states there are **10 FAIL units within a scope/time/grain**, though understanding the rate requires the denominator and definition. Logs record **which execution attempt** produced the result, timing, and reason, aiding system debugging. Evidence binds **input/rule/reference/snapshot/output** so correctness can be verified independently. Never use a one-line `"PASS"` log as evidence, nor `COUNT(error logs)` as a definitive event count when logs undergo sampling or retries.

### Exercise 2 — Computing Source Arrival and Parse Coverage

A source expects 1,200 logical documents, receives 1,160, and parses 1,120.

**Answer:**

```text
source_arrival_coverage = 1160/1200 ≈ 96.67%
missing_source_documents = 1200-1160 = 40
parse_success_among_arrived = 1120/1160 ≈ 96.55%
unparseable_received_documents = 1160-1120 = 40
```

Do not merge `40 missing source` and `40 parse failures` into one error; the source delivered the parse failures but never sent the missing records. If computing parse success over the entire expected source, `1120/1200≈93.33%` is the **end-to-end usable-arrival share**, not parse success **among arrived documents**.

### Exercise 3 — Partitioning Rule Results

Among 1,120 selected expected rule instances: PASS 800, FAIL 100, U 40, verified N/A 160, MISSING 20.

**Answer:** `800+100+40+160+20=1120`. Applicable denominator under the illustrative contract = `1120-160=960`. Decision coverage = `900/960=93.75%`; pass share among decided = `800/900≈88.89%`. The 20 MISSING are not DQ FAILs; the 40 U require reference/source readiness; the 160 N/A require applicability proofs. Never claim 88.89% of all 1,200 source documents passed.

### Exercise 4 — Seven Rule Instances from the SQL Fixture

Fixture RUN1 has parsed E01–E07. E03 FAILs, E05 is U, E06 is N/A, E07 timed out, and the rest PASS.

**Answer:** `expected=7, P=3, F=1, U=1, NA=1, M=1`; applicable=6; `decision_coverage=4/6≈66.67%` and `pass_share_among_decided=3/4=75%`. Timed-out E07 has no DQ result row, so an `expected_checks` row is required for LEFT JOIN to surface MISSING_RESULT.

### Exercise 5 — Retries Increase Raw Count Without Increasing Events

Raw receipts include D01–D08 delivering E01–E08, plus D09 redelivering E03 with the same payload hash.

**Answer:** `raw_delivery_count=9`, `distinct_logical_event_count=8`. Retrying E03 can be valid under at-least-once transport and **does not** multiply expected events or rule FAILs. When the same event ID has differing payload hashes, distinguish valid corrections from conflicts; never discard one copy solely by ID.

### Exercise 6 — A Completely Missing Source Does Not Appear in Results

A system builds a dashboard using only `COUNT(*) GROUP BY source` over received records. `SALES_B` sends zero records despite being scheduled to deliver.

**Answer:** Use `expected_source_windows/partitions` from an independent scheduler or producer manifest and LEFT JOIN observed receipts. Before the source seals, completeness may stay U/provisional; past deadline with verified manifests, the absence concludes as source completeness FAIL. **Never** treat `SALES_B` vanishing from the dashboard as zero errors.

### Exercise 7 — U Differs from MISSING_RESULT

E05 has result `INSUFFICIENT_DATA` because the reference watermark only reached 09:40 for an 09:55 event; E07 timed out without writing a result.

**Answer:** E05 holds an evaluated **DQ outcome U** with reason `REFERENCE_NOT_READY` and a pending recheck. E07 is an **execution/collection MISSING_RESULT** requiring worker/timeout investigation and ledger inspection if commit state is uncertain. Assign FAIL to neither; the reference delivery SLA can FAIL **separately** once overdue.

### Exercise 8 — N/A Only with Evidence

A customer-existence rule applies to SALE; E06 has verified type=HEARTBEAT. E11 lacks `event_type` because of corrupted data.

**Answer:** E06 can be verified N/A, whereas E11 needs validity classification on the discriminator plus **U** on the dependent rule—or M if the worker never ran. N/A is not a default bucket for hard-to-handle records.

### Exercise 9 — Metric Ratio Across Two Tenants

Tenant A PASSes 9/10; Tenant B PASSes 100/200.

**Answer:** simple mean = `(90%+50%)/2=70%` is not the overall ratio; weighted by denominator = `(9+100)/(10+200)=109/210≈51.90%`. When comparing across periods, also inspect shifting cohorts, versions, and weights.

### Exercise 10 — Two Key Sets with Equal Counts

Manifest expects `{E1,E2,E3,E4}`; curated contains `{E1,E2,E3,EXTRA}`. The KPI checks `count=4` and reports PASS.

**Answer:** Count equality is far too weak. `expected_minus_observed={E4}`, `observed_minus_expected={EXTRA}`. Use bidirectional `EXCEPT`/anti-joins on composite keys against the sealed source manifest; completeness/integrity metrics must raise an error even when total counts match.

### Exercise 11 — Low Latency Caused by Missing Source Data

Only 7 records parsed, all ingested within 100 ms. The source expects 10 logical events, with 2 missing and 1 parse FAIL.

**Answer:** p95 latency on 7 parsed records may be low and accurate, yet it **does not measure** missing events or parse failures. The dashboard needs sample count, source arrival `8/10=80%`, parse among arrived `7/8=87.5%`, and completeness SLAs. Never use fast p95 to mask missing expected population.

### Exercise 12 — Keep PII Out of Metric Labels

An engineer proposes metric `dq_rule_fail_total{customer_id="C1001",tax_id="..."}` for easy log lookup.

**Answer:** Wrong due to high cardinality, PII exposure, and cost. Use low-cardinality labels like `rule_id,source,region,severity,outcome`; row/event details go into restricted evidence/structured logs with ACLs and retention. Metrics display FAIL counts, not customer lists.

### Exercise 13 — Hashes and Evidence

An evidence row sets `sealed=true` and `sha256="abc"`, yet the stored object at the locator is unreadable and the digest was never verified.

**Answer:** Insufficient proof. Hashes require an algorithm, canonical byte representation, accessible locator, real digest, and provenance/ACL. `sealed` must come from a controlled workflow; a self-asserted boolean does not prove the artifact is right or untampered. Without verifiable evidence, P/F cannot be trusted per policy → the collector flags untrusted/missing and opens an incident/recheck.

### Exercise 14 — Source Window Has Fresh Timestamp Yet Misses a Partition

A source expects p00–p03. Partition p03 already delivered a 10:00 event while p02 is absent; `MAX(event_at)=10:00`.

**Answer:** MAX timestamp **does not** prove keyspace completeness. Use partition manifests, expected offsets/key ranges, and source owner sealing. Track p02 missing/pending without auto-PASSing merely because a global watermark or max advanced. If the contract permits late arrivals, issue metric revisions/reconciliations after closing.

### Exercise 15 — Java Collector with Version Mismatch

`Expected(E01)` specifies rule v1, payload hash H1, and reference R1. `Decision(E01)` reports PASS using payload H0 or reference R0.

**Answer:** `STALE_RESULT`, not verified PASS even when `evidenceSealed=true`. Re-evaluation is required under the matching input/rule/reference context. In a summary partition, stale results must be accounted under the **untrusted/missing class** with a dedicated reason, never lumped directly into DQ FAIL.

### Exercise 16 — Metric Correction After Late Data

A window emitted revision 1 with arrival coverage 8/10 at 10:35. E09 arrives at 11:05; the system allows historical updates.

**Answer:** Write metric revision 2 `9/10=90%` with `as_of=11:05`, keeping revision 1 and lineage. If E09 arrived past SLA, historical timeliness FAIL/violation remains preserved. Do not delete revision 1 or rewrite late data as though no incident occurred.

### Exercise 17 — Monitoring the Monitoring System Itself

A dashboard receives no new metric points for 6 hours while its last point reads `quality_fail_count=0`. Workers may have stopped.

**Answer:** Implement an independent expected metric schedule/heartbeat, `last_metric_ingested_at`, `last_successful_evaluation_at`, source/window inventory, and a **metric pipeline stale** alert. Do not display 0 as “no errors”; distinguish `NO_DATA`, `NOT_APPLICABLE`, and verified zero.

### Exercise 18 — Capstone Case: Designing Signal Collection for DATA_QUALITY

An organization processes orders nightly in batch and intraday via streaming. Checks cover required fields, customer reference IDs, amounts, duplicates, and timeliness. The source experiences late CDC, worker retries, partial quarantines, and asynchronous downstream revisions. Design the architecture, metrics, logs, evidence, SQL controls, alerts, and closure process.

**Suggested step-by-step solution:**

1. **Lock contracts and grain:** source window/partition, raw delivery, logical event, rule instance, attempt, decision version, consumer; namespace tenant/source and event time/business time.
2. **Source manifests:** ingest independent expected keys/ranges/counts/checkpoints; monitor sealed/readiness and detect wholly absent sources.
3. **Rule inventory:** generate expected checks from a versioned catalog, keeping applicability TRUE/FALSE/UNKNOWN and checking rule catalog coverage.
4. **DQ results:** record PASS/FAIL/U/N/A with reasons/evidence; isolate execution/collection MISSING/STALE on a separate axis.
5. **Logs/traces:** correlate run/attempt/trace IDs, source checkpoints, error classes, retries; never log PII or treat sampled traces as total counts.
6. **Evidence:** source snapshots, payload hashes, rule/threshold/reference versions, query code digests, manifest/row proof, and sealed artifacts with ACLs/retention.
7. **Data model:** PostgreSQL expected sources, receipts, expected checks, attempts, current decisions + append-only ledger, evidence catalog, metric revisions/outbox.
8. **SQL controls:** expected-vs-observed LEFT JOIN, two-way anti-join, distinct logical keys, conflicting hashes, parse/accounting checks, P/F/U/N/A/M partitioning, freshness/lag with sample counts.
9. **KPIs:** arrival, parse, decision coverage, confirmed fails, reference U backlog, missing results, data timeliness, consumer applied versions; keep numerator/denominator/grain/definition version.
10. **Java collector:** verify key/rule/payload/reference alignment, sealed evidence, and applicability; reject duplicate current decisions and avoid counting attempts as rule instances.
11. **Monitoring output:** low-cardinality counters/gauges/histograms; keep record details in restricted ledgers/logs, and monitor pipeline staleness/cost.
12. **Alerts & runbooks:** route source gaps, parser failures, verified FAILs, pending references, evaluator timeouts, and consumer lag to distinct owners with SLAs/impact.
13. **Corrections/replays:** pin source/rule/reference versions, enforce idempotent ledger/outbox/inbox updates; late data emits metric/decision revisions without erasing historical SLA breaches.
14. **Closure:** reconcile expected partitions/events, mandatory outcomes, and consumers; preserve RCA/approvals, regression tests, post-fix monitoring, and residual risk.

**Exercise conclusion:** a system that merely collects logs or draws pretty charts does not monitor data. It must prove **which sources were expected, which checks actually ran, which results are trustworthy, where the basis resides, and which version downstream received**.

## 20. Implementation Checklist and Key Takeaways

### 20.1. Defining Measurements

- [ ] Maintain an **independent expected source/partition manifest**, source checkpoint, sealed cutoff, and owner.
- [ ] Explicitly define grain: delivery, logical event, rule instance, attempt, current decision, or consumer receipt.
- [ ] Every KPI includes `metric_id, definition_version, window, timezone, as_of_cutoff, numerator, denominator, unit`.
- [ ] Distinguish `event_at, ingested_at, evaluated_at, published_at`, and consumer apply time.
- [ ] Pin rule ID/version and source/schema/reference snapshot/threshold versions.
- [ ] Represent zero-denominator ratios as **not defined/insufficient scope**, never defaulting to 100%.
- [ ] Never use `COUNT(observed)` as the expected denominator for completeness.
- [ ] Never rely on `MAX(timestamp)` or a lone heartbeat as proof of source completeness.
- [ ] Dashboards never average percentages across cohorts with different denominators; aggregate counts at matching grain.
- [ ] Cover all six dimensions: completeness, validity, accuracy, consistency, uniqueness, timeliness.
- [ ] Display quality metrics alongside **measurement coverage and readiness**, not pass rate alone.

### 20.2. Collecting Rule Results and Logs

- [ ] Maintain an expected checks inventory from the rule catalog; worker timeouts never make results vanish.
- [ ] **PASS/FAIL/U/N/A** are measurement outcomes; **MISSING/STALE** are separate collection/execution states.
- [ ] N/A requires applicability proof; U requires reason, owner, and recheck trigger/deadline.
- [ ] PASS/FAIL requires adequate evidence and matching rule/payload/reference versions; reject stale decisions.
- [ ] Track attempts/retries separately without double-counting logical decisions and source events.
- [ ] Structured logs include event name, run/attempt/trace IDs, error class, duration, and correlation.
- [ ] Use appropriate log levels; record-level DQ FAIL does not automatically mean system ERROR.
- [ ] DEBUG/INFO sampling never loses authoritative source/rule counts.
- [ ] Never put event IDs, customer IDs, tax IDs, or payload hashes into metric labels.
- [ ] Monitor the log pipeline itself, trace sampling, and metric ingestion lag.

### 20.3. Storing Evidence and Publishing Metrics

- [ ] Evidence answers scope, input, rule, version, as-of, result, and lineage.
- [ ] Link source manifest, rule code/SQL digest, payload/reference snapshots, and proof/decisions.
- [ ] Verify artifact digests on canonical bytes; `sealed=true` comes from a trusted workflow.
- [ ] Evidence enforces ACLs, retention, access auditing, sensitive-data controls, and erasure rights.
- [ ] Corrections create **new versions** of evidence/decisions without deleting history.
- [ ] Metric snapshots preserve numerator/denominator, definition version, revision, and `calculated_at`.
- [ ] When late data arrives, current completeness may increase, but historical SLA breaches remain recorded.
- [ ] Decision/outbox/metric writers enforce idempotency and transactions/CAS/version guards.
- [ ] Consumers are reconciled on **applied version/checkpoint**, not merely outbox dispatch.
- [ ] Store independent source/truth evidence before claiming accuracy; identical copies alone are insufficient.

### 20.4. Alerting and Operations

- [ ] Maintain transparent SLIs/SLOs with sample counts, source readiness, and threshold versions.
- [ ] Route alerts to the right owners: producer, parser, reference, rule engine, DQ steward, consumer.
- [ ] Wholly missing sources, missing rule executions, and stale monitoring have independent alerts.
- [ ] Select fast/long windows, business calendars, and minimum samples based on risk.
- [ ] Alerts include owner, impact, evidence ref, runbook, deadline, and correlation/incident deduplication.
- [ ] Runbooks verify numerator/denominator/source snapshot before trusting charts.
- [ ] During remediation, check two-way source sets and re-evaluate over the full expected scope.
- [ ] Reconcile metric/decision revisions, outbox replays, and consumer aggregates.
- [ ] Incident closure requires evidence + source/measurement/consumer accounting, not merely a green job.
- [ ] Maintain regression tests for late events, duplicate deliveries, reference readiness, timeouts, and lost evidence.
- [ ] Periodically review alert/rule FP/FN rates against controlled ground-truth samples.

### 20.5. Final Principles

1. **Count the right denominator before evaluating any ratio.** Expected source keys, expected rule instances, and consumer receipts are distinct sets. A completely absent source must never vanish from the dashboard.
2. **Metrics answer “how much”, logs/traces answer “what happened”, and evidence answers “on what basis”.** Never substitute one for another; a job success log does not prove data correctness.
3. **Keep P/F/U/N/A and MISSING/STALE separate.** When references are not sealed, do not jump to FAIL; when rule workers time out, do not emit false PASS; when a rule does not apply, require proof.
4. **Version everything that can change a conclusion.** Rules, metric definitions, source manifests, reference snapshots, decisions, evidence, cutoffs, and consumer applied states all need lineage; retroactive fixes never erase audit or SLA history.
5. **Monitoring must monitor its own observability.** Zero alerts from a halted pipeline is a blind spot. Track source completeness, metric/log freshness, evidence integrity, and downstream reconciliation.
6. **Protect sensitive data while remaining explainable.** Use verifiable hashes, permissioned locators, policy retention, and low-cardinality metrics; never hoard unrestricted PII in the name of “complete evidence”.
7. For **DATA_QUALITY**, combine data profiling, PostgreSQL, Java 17, rule catalogs, source manifests, decision ledgers, pipeline monitoring, and runbooks to evaluate **completeness, validity, accuracy, consistency, uniqueness, and timeliness** over real data with trustworthy, reproducible evidence.
