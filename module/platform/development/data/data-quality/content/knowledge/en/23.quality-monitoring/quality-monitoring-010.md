# Linking Alerts to Provenance and Downstream Consumers

**Chapter:** Quality Monitoring  
**Module:** `DATA_QUALITY`  
**Language:** English

A payment data table exhibits 120 missing transaction keys compared with the bank’s manifest. The monitoring system fires alert `DQ_KEYSET_INCOMPLETE`. If the notification only says “120 rows missing”, the on-call engineer still does not know: **which source is missing, at which step the loss occurred, which reports or business systems consume the data, whether publishing should stop, and who needs to be alerted immediately**.

In a real data system, an incident can propagate across many layers: producer → file/broker → raw table → normalization → join → curated table → materialized view → dashboard, API, or model. To make the right call, we must link three types of evidence:

1. **Measured quality:** rule, scope, snapshot, denominator, measurement state, and outcome.
2. **Data origin and path (*provenance/lineage*):** which source produced the data, which transform/reference versions it passed through, and which dependencies were effective at that point in time.
3. **Data-consuming systems (*downstream consumers*):** which reports, models, APIs, operations, decision systems, and owners may be affected.

For instance, `settlement_daily` may serve mandatory financial reconciliation, while `payment_exploration_dashboard` uses similar data for experimentation. The same data shortfall may be a **hard release gate** for reconciliation yet only a **transparent warning with usage limitations** for a research product, depending on approved policy. Conversely, an upstream source alert **does not automatically prove** all downstream consumers received bad data: you must inspect the lineage path, time window, field scope, active snapshot, refresh state, and usage permissions.

This lesson builds monitoring aligned with the `DATA_QUALITY` focus: assessing **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, using data profiling and quality rules, handling anomalies/bad records, monitoring pipelines, and writing practical controls in **PostgreSQL/SQL and Java 17+**.

**Scope:** all system names, IDs, dates, figures, diagrams, schemas, and datasets below are **illustrative simulations for learning**; they do not describe any live infrastructure. “Having a lineage edge” is evidence of a **registered dependency**, not proof of root cause. Sections clearly distinguish **dependency**, **potential impact**, **confirmed data exposure**, and **confirmed consumer failure**.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **data provenance, lineage, dependency, ownership, blast radius, root-cause hypothesis, and consumer impact**.
2. Design a graph model of `asset/field/transform/consumer` with versions, tenant/source scope, business period, as-of time, and confidence levels.
3. Link an alert to a concrete measurement by **asset, rule, dimension, snapshot, grain, window, and policy**.
4. Traverse upstream edges to locate **potentially involved sources**, without jumping to root-cause conclusions lacking evidence.
5. Traverse downstream to identify **potentially affected consumers**, filtering by consumed fields, refresh timing, contract, snapshot, and intended usage.
6. Build an **impact assessment** distinguishing published, unpublished, unverified, unrefreshed, and release-gate-blocked states.
7. Route alerts to data producers, pipeline owners, data stewards, consumer owners, on-call responders, and release decision-makers.
8. Design alert fingerprints, dedup, grouping, correlation, escalation, and lifecycles without erasing independent alerts.
9. Write SQL to store assets/lineage/alerts, query ancestors/descendants, and audit graph coverage, stale metadata, cycles, and silent sources.
10. Use Java 17+ to perform bounded lineage traversal, preserve evidence paths, and prevent “no impact” conclusions when the graph is incomplete.
11. Apply the six DQ dimensions to incident runbooks, quarantine/replay, versioned restatement, historical SLAs, and release decisions.
12. Design dashboards and production tests that reduce **mean time to detect, identify impacted consumers, notify, and recover** without masking `CHECK_ERROR/PENDING`.

## 1. What Questions Must a DQ Alert Answer?

### 1.1. Five Practical Questions

| Question | Required evidence | Pitfall to avoid |
| --- | --- | --- |
| **What happened?** | Rule ID, dimension, expected/observed, threshold, grain, measurement state. | “120 errors” without knowing whether they are 120 receipts, keys, or orders. |
| **Where and when did it happen?** | Asset, tenant/source, business period, event time, as-of, input/output snapshot. | Mixing two versions or two time periods. |
| **Where did the data come from?** | Upstream lineage path, manifest, transform/code version, reference snapshot. | Treating a dependency edge as certain root cause. |
| **Who might be affected?** | Downstream consumers, field usage, materialization, refresh state, active snapshot, intended usage. | Alerting every registered consumer even if they have not read the faulty data. |
| **What must be done, and who owns it?** | Severity, critical usage, owner, on-call, release gate, runbook, SLA, privacy policy. | Marking an alert “FYI” when settlement actually needs to halt. |

An alert record containing only `message` and `created_at` is insufficient for reproducible investigation. Conversely, an alert payload carrying full customer records is unnecessary and risks exposing PII. Detailed evidence should reside in a protected store referenced via an **opaque evidence reference**.

### 1.2. Distinguishing Four Assertion Levels

~~~text
DEPENDENCY:
  Dashboard D has a lineage path from table T.

POTENTIALLY_IMPACTED:
  An alert on T sharing field/scope/window may affect D.

EXPOSURE_CONFIRMED:
  D refreshed/used the exact snapshot containing faulty data.

BUSINESS_EFFECT_CONFIRMED:
  There is evidence that D published wrong metrics or a business
  decision used the faulty data.
~~~

Never jump straight from `DEPENDENCY` to `BUSINESS_EFFECT_CONFIRMED`. A dataset may have been blocked before publish; a dashboard may still be reading an older snapshot; or the FAIL rule may sit on a field the consumer does not read. Conversely, when the graph is incomplete, you **must not** conclude “no consumers impacted”; the accurate state is usually **UNKNOWN_LINEAGE_COVERAGE**.

### 1.3. The Goal of Monitoring Is Not Sending More Notifications

A sound system reduces time to:

- Accurately detect defects **against complete denominators**.
- Trace verifiable **source–transform–consumer paths**.
- Group alerts belonging to the same incident without deleting independent findings.
- Deliver the right context to authorized decision-makers.
- Block publishing when required sources or measurements are untrusted.
- Revalidate after fixes and determine which consumers require **invalidation, refresh, or restatement**.

## 2. From Quality Rules to Business Context

### 2.1. An Alert Carries at Least Three Data Layers

**Measurement layer** describes what was measured:

~~~text
rule_id / rule_version / dimension
asset_id / field_path / business_key_grain
tenant_id / source_system / business_period
snapshot_id / evaluation_id / policy_version
expected_count / observed_count / denominator
measurement_state / outcome / severity
first_seen_at / evaluated_at / evidence_ref
~~~

**Dependency layer** describes the path:

~~~text
producer/source -> raw -> normalized -> curated
transform_id/code_digest/reference_snapshot
edge_type / upstream_field / downstream_field
valid_from / valid_to / coverage_scope / lineage_version
edge_confidence / metadata_last_verified_at
~~~

**Consumer layer** describes the impact:

~~~text
consumer_id / consumer_type / owner / oncall
input_asset_id / consumed_fields / intended_usage
active_snapshot / last_refresh / last_successful_read
criticality / business_decision_deadline / SLA
permission_scope / impacted_state / notification_state
~~~

If `source_manifest` is missing, completeness measurement may be UNKNOWN. If graph registration is missing, consumer impact is UNKNOWN. If refresh evidence is missing, exposure is POTENTIAL — never fabricate CONFIRMED.

### 2.2. Choosing the Right Unit and Count

| Unit | Example | Error if confused |
| --- | --- | --- |
| Physical receipt | Kafka record, file row. | Retries create phantom “extra payments”. |
| Logical event key | `(tenant,source,event_id)`. | Merges two tenants into one. |
| Event revision | `(logical key,source revision)`. | Treats an old revision as current. |
| Business operation | `(tenant,operation_type,operation_id)`. | Misses duplicate charges across two event IDs. |
| Alert instance | One rule, scope, snapshot, evaluation. | Re-running the same check creates multiple incidents. |
| Root-cause candidate | One node/edge with supporting evidence. | Counts a candidate as verified root cause. |
| Consumer dependency | One path/edge; possibly multiple paths. | Counts one consumer multiple times due to multiple paths. |
| Affected consumer | One system/dashboard/model per snapshot/scope. | Confuses number of consumers with number of views/refresh jobs. |

One **alert** may touch 20 consumers, and one **consumer** may have three lineage paths to the same source. Dashboards must count **distinct consumer IDs**, not sum graph traversal paths as the number of broken systems.

### 2.3. Mandatory Scope Contract

A correlation query is trustworthy only when source and consumer share matching conditions:

\[
C=(\mathrm{tenant}, \mathrm{source}, \mathrm{businessPeriod},
\mathrm{snapshot}, \mathrm{field}, \mathrm{usage}, \mathrm{policy}).
\]

Each lineage edge must state which scope it applies to; a join may apply only to source A, not source B. If an edge lacks tenant/source metadata, that is a **coverage gap**, not grounds to apply or exclude arbitrarily.

## 3. Running Example: Payment Source → Serving Data → Consumers

An organization runs a simulated pipeline:

~~~text
PAYMENT_GATEWAY_A   BANK_SETTLEMENT
        |                 |
        v                 v
raw_payment_events   raw_bank_entries
        |                 |
        v                 v
normalized_payments  normalized_bank
        |                 |
        +-----+-----------+
              |
              v
      reconciliation_job
              |
              v
       settlement_daily
          /    |     \
         v     v      v
 finance_report payment_api risk_feature_daily
                 |             |
                 v             v
           merchant_portal  risk_model
~~~

Suppose `settlement_daily` consumes both the gateway and bank sources for one business date, tenant `A`, and two authoritative manifests; reconciliation must follow **business operation mapping** rather than comparing raw receipt counts directly. A single payment may correspond to multiple ledger entries; the mapping must be approved by the business domain.

### 3.1. Source Incident: 120 Missing Bank Operation IDs

~~~text
business_date = 2026-12-09
tenant = A
bank_expected_operation_ids = 1,000
bank_observed_distinct_operation_ids = 880
bank_manifest = COMPLETE (authoritative)
bank_keyset_missing = 120
bank_keyset_coverage = 88%

DQ rule = BANK_KEYSET_COMPLETE
measurement_state = COMPLETE
outcome = FAIL
source_snapshot = BANK-SNAP-09
candidate_output = SETTLEMENT-CANDIDATE-09-v2
~~~

With a complete manifest and authoritative keyset, this is a confirmed completeness failure for the bank source within the fixed scope. **Do not** immediately infer that 120 payments were lost: bank operation IDs and payment IDs may differ in grain; mapping is required.

### 3.2. Status of the Three Consumers

| Consumer | Relationship to data | Current status | Preliminary assessment |
| --- | --- | --- | --- |
| `finance_report` | Reads published `settlement_daily` by business date. | Still on snapshot `v1`; candidate `v2` is unpublished. | **POTENTIAL_DEPENDENCY**, no evidence of reading v2 yet. |
| `payment_api` | Returns only `payment_status` from normalized gateway table. | Does not read bank/reconciliation fields. | **NOT_IMPACTED_FOR_THIS_RULE** *if field-level lineage is complete and contract confirms*. |
| `risk_model` | Uses feature `bank_match_ratio` from settlement candidate in batch training. | Training job is waiting on the stage gate. | **BLOCKED_BEFORE_USE**, no confirmed model exposure yet. |

**If** `finance_report` already refreshed from v2 before the gate caught FAIL, investigate `EXPOSURE_CONFIRMED`. **If** the report has not refreshed, a **freshness** issue still arises if it requires v2 by a deadline: simultaneously, there may be **no bad-data exposure** yet **late data delivery**.

### 3.3. Two Competing Root-Cause Hypotheses

**Hypothesis H1 — Bank source missed records**: manifest confirms 1,000 expected operations, raw bank has only 880, missing 120 keys. If raw ingestion shows complete watermarks/segments and verified hashes, verify source delivery vs manifest discrepancy.

**Hypothesis H2 — Transform dropped 120 keys**: raw bank contains all 1,000, yet normalized holds 880 after an `INNER JOIN` or invalid filter.

The alert on `settlement_daily` may look identical under H1 and H2, but **owners and fixes differ**. Traversing lineage lists where to inspect; comparing manifests and keysets at each hop identifies **the first step where an evidenced discrepancy appears**. Never treat a downstream alert as proof that an upstream producer caused the defect.

## 4. Six Quality Dimensions Shape Lineage Traversal

| DQ dimension | Alert pattern | Nodes/paths to inspect | Typical consumer impact |
| --- | --- | --- | --- |
| **Completeness** | Missing expected file, source key, mandatory field. | Source registry → manifest → ingestion → filtered output. | Reports miss transactions; models under-train. |
| **Validity** | Invalid currency enum, JSON type, amount≤0 for CAPTURE. | Producer schema → parser → normalization/quarantine. | API fails parsing; pipeline drops/holds records. |
| **Accuracy** | Amount mismatch vs authoritative ledger. | Original transaction → FX/reference → transform → serving. | Financial reports wrong; unsafe monetary decisions. |
| **Consistency** | Orphan customer, cross-source status conflict. | SCD reference/temporal join → dependent fields. | Dashboards show wrong customer linkage. |
| **Uniqueness** | Duplicate logical event or double business effect. | Retry/CDC/inbox/dedup/output sink/operation ledger. | Double counting, risk of double charging. |
| **Timeliness** | Source ready past deadline, stale feature refresh. | Source heartbeat → watermark → output ready → consumer refresh. | SLA missed even if dataset is complete after backfill. |

### 4.1. One Alert Can Affect Multiple Dimensions Without Multiplying Bad Records

A completely absent bank source can trigger **completeness = UNKNOWN/FAIL** depending on the manifest, **timeliness = breach** once past deadline, and **accuracy = unmeasurable** because no ledger exists. Never sum three findings into “three faulty transactions” or treat `CHECK_ERROR` as invalid data.

### 4.2. Measurement State Differs from Product State

~~~text
metric measurement:
  COMPLETE / PENDING / CHECK_ERROR / PARTIAL

DQ outcome:
  PASS / FAIL / UNKNOWN / NOT_APPLICABLE

consumer impact:
  NOT_A_DEPENDENCY / POTENTIAL / EXPOSED /
  BLOCKED_BEFORE_USE / UNKNOWN_COVERAGE

release:
  READY / HOLD / BLOCKED / SUPPRESSED / PUBLISHED
~~~

A `FAIL` measurement can leave a product `BLOCKED_BEFORE_USE`; a `CHECK_ERROR` measurement can put a product on `HOLD` without confirming bad data. A genuine `COMPLETE_ZERO` source requires manifest proof; never assume “no alert” means healthy data.

## 5. Understanding Provenance, Lineage, Dependency, and Impact

### 5.1. Data Provenance: The Story of One Observation

**Provenance** describes where a record/value originated, when it arrived, and what transformations touched it. A useful evidence chain includes:

~~~text
source_manifest_id
physical_receipt_id (file path + row number
  or topic/partition/offset)
tenant + source + business_event_id + revision
raw_payload_digest / schema_version
transform_build_digest + config/rule_policy_version
reference_snapshot_id + canonicalization_version
output_snapshot_id + output_business_key
validation_rule_id + evaluation_id
~~~

**Do not** equate physical receipt with logical event: one event may be re-sent; one business operation may emit multiple event revisions. The provenance of one output row may link to **many input records** via joins or aggregations. Restrict evidence/PII exposure and enforce retention.

### 5.2. Data Lineage: A Graph of Transformation Relationships

A common model treats sources, datasets/tables, fields, transforms/jobs, and consumers as **nodes**, with **edges** describing relationships:

| Edge type | Meaning | Caution |
| --- | --- | --- |
| `READS_FROM` | Job reads a dataset. | Does not prove every field is used. |
| `PRODUCES` | Job writes an asset/output. | Multiple outputs may exist with different policies. |
| `DERIVES_FROM` | Field/dataset is derived from another input. | Projections may not preserve 1:1 grain. |
| `JOINS_WITH` | Depends on reference/customer dimension. | Must match as-of and tenant/source scope. |
| `CONSUMED_BY` | Consumer depends on data asset. | May not have refreshed/used the faulty snapshot. |
| `FILTERS` | Transform drops records per predicate. | Missing rows can be expected if filtering is valid. |
| `AGGREGATES` | N inputs → one or more group outputs. | Counts/multiplicity are not strictly preserved. |
| `REPLACES_VERSION` | New snapshot/field version supersedes older one. | Do not delete historical lineage/evidence. |

Lineage is a **directed graph** that can branch widely. Complex pipelines often contain workflow-level cycles (feedback loops) or erroneous metadata; protect traversals against infinite loops. Never blindly assume a DAG.

### 5.3. Dependency Is Not Causality

If `settlement_daily` depends on `normalized_bank` and `normalized_payments`, an alert at settlement produces **two upstream dependency candidates**. Only after verifying:

~~~text
manifest completeness
per-hop input/output keyset
transformation policy/filter
source/reference as-of
pipeline errors / quarantine reasons
actual observed missing keys
~~~

can you determine which step first introduced the discrepancy. The bug may lie **at the measured node itself** (e.g., wrong output aggregation), not necessarily in an upstream source. In incident reports, label:

~~~text
candidate_cause
evidence_support_level
first_confirmed_bad_hop
confirmed_root_cause
uncertain_dependencies
~~~

so responders do not mistake **inference** for **evidence**.

### 5.4. Graph Coverage and Confidence

Not every system declares complete lineage. A path parsed from SQL, extracted from query logs, or entered manually carries different confidence than one recorded via runtime job manifests and output snapshot IDs.

| Coverage/evidence | Example | How to use |
| --- | --- | --- |
| **Verified runtime lineage** | Job commit manifest logs input/output snapshots, build digest. | Use for high-confidence scoping; still verify actual exposure. |
| **Verified contract lineage** | Producer/consumer contract approved by owner. | Use to assess expected dependencies and source scopes. |
| **Discovered lineage** | Static parser reads SQL job definitions. | Suggests impact; check dynamic SQL, UDFs, branches. |
| **Inferred lineage** | Matching column names or partial query history. | Never treat as verified; treat as hypothesis. |
| **Unknown lineage** | Asset lacks metadata or metadata expired. | Raise `LINEAGE_COVERAGE_GAP` and investigate; never conclude safe. |

A large graph with stale metadata is not inherently more reliable than a smaller graph reconciled against runtime executions.

## 6. Designing Nodes, Edges, and Consumer Contracts

### 6.1. Node Identities Must Be Stable and Versioned

Separate **logical asset ID** from **physical deployment**:

~~~text
logical asset:
  dataset://settlement_daily

physical representation:
  postgres://warehouse/public/settlement_daily
  object://bucket/table/snapshot=S2

version:
  schema_version
  snapshot_id
  transformation_version
  environment (dev/stage/prod)
~~~

Do not merge staging and production tables merely because both are named `settlement_daily`; a staging alert must never page all production consumers due to a missing environment boundary.

### 6.2. Field-Level Lineage Complements Table-Level Lineage

Suppose from the same `normalized_payments`:

~~~text
field payment_status
  -> payment_api.status

field amount_minor + currency
  -> settlement_daily.net_amount
  -> finance_report.net_revenue

field bank_match_status
  -> risk_feature_daily.bank_match_ratio
  -> risk_model
~~~

If a defect affects only `bank_match_status`, consumer `payment_api` reading only `payment_status` **may** remain unaffected, **provided** actual queries and field metadata are trustworthy. If lineage is only table-level, retain `POTENTIAL_IMPACT` for `payment_api` or mark `UNKNOWN_FIELD_COVERAGE`, rather than dropping it by guesswork.

A **field path** can be:

~~~text
column: settlement_daily.bank_match_status
JSON path: raw_orders.items[*].price.amount
metric: finance_report.net_settlement_amount
feature: risk_feature_daily.bank_match_ratio
~~~

With nested JSON, `items[*]` can change cardinality when flattened; field lineage alone does not guarantee uniqueness or parent–child consistency.

### 6.3. Edges Must Carry Effective Time Ranges and Scopes

Edge metadata should record:

~~~text
from_node / to_node / edge_type
from_field_path / to_field_path
tenant_scope / source_scope / environment
valid_from / valid_to (half-open interval)
code_digest / sql_version / reference_version
metadata_source / verified_at / verification_level
edge_id / graph_version / evidence_ref
~~~

For example, before Dec 01 a report read `settlement_daily_v1`; after Dec 01 it switched to `settlement_daily_v2`. When investigating an alert from Nov 15, do not use today’s graph to conclude the report read v2 back then. Store graph history or query the appropriate **lineage as-of**.

### 6.4. Consumer Contracts Need Both “Whether Used” and “When Used”

| Metadata | Example | Why needed |
| --- | --- | --- |
| Consumer type | API, dashboard, model, extract, alerting rule. | Different risks and owners. |
| Dataset/field dependency | `settlement_daily.net_amount`. | Filter blast radius by field. |
| Refresh mode | On-demand, hourly, daily snapshot. | Consumer may not have seen the candidate yet. |
| Active input snapshot | `SETTLEMENT-S1`. | Confirm exposure instead of guessing from logical lineage. |
| Last successful refresh | `2026-12-10T06:00+07`. | Evaluate timeliness and stale results. |
| Intended usage | Financial settlement, exploratory analytics. | Different criticality levels. |
| Consumer deadline/SLO | `08:00+07` for report. | Stale valid data can still cause a business delay. |
| Owner/on-call | Steward, finance reporting team. | Route to the right responder. |
| Permission/consent | Usage allowed / suppressed. | Good quality does not imply permission to use. |
| Evidence/access | Secure run/event refs. | Support verification without exposing sensitive data. |

**Contract registration** does not prove the consumer is running: combine it with observed query/job runs and publish manifests. An unregistered consumer may still appear in query logs; that is an **UNKNOWN_CONSUMER_DISCOVERY_GAP** to monitor.

## 7. Monitoring Architecture Linking Source, Lineage, and Consumers

~~~mermaid
flowchart TD
    R[Expected source registry + manifests] --> V[Input completeness checks]
    S[Raw + transform + reference snapshots] --> V
    V --> A[DQ observations + rule verdicts]
    L[Versioned lineage graph] --> C[Alert correlation + impact traversal]
    U[Consumer contracts + usage/refresh evidence] --> C
    A --> C
    C --> D{Enough evidence for severity and scope?}
    D -->|Confirmed violation| E[Incident + verified findings]
    D -->|CHECK_ERROR / graph gap| F[Hold + coverage uncertainty]
    D -->|Potential impact| G[Consumer impact assessment]
    E --> G
    F --> G
    G --> H[Route to source, pipeline, consumer owners]
    H --> I{Business and governance release gate}
    I -->|Block| J[Keep last-known-good / quarantine / repair]
    I -->|May publish| K[Atomic promotion + notification]
    J --> M[Reprocess/revalidate with new versions]
    M --> A
    K --> N[Monitor consumer refresh and exposure]
    N --> C
~~~

Here the **graph** supplies dependency candidates, **manifests** supply source readiness, **DQ observations** prove per-check defects, and **consumer usage** supplies exposure. No single layer alone suffices to certify “all downstream is safe”.

## 8. Designing Alerts That Link Across Layers

### 8.1. Recommended Alert Envelope

~~~json
{
  "alertId": "ALERT-20261210-BANK-001",
  "alertFingerprint": "dq:v3:bank-keyset:A:2026-12-09:BANK-SNAP-09",
  "ruleId": "BANK_KEYSET_COMPLETE",
  "ruleVersion": "3",
  "dimension": "COMPLETENESS",
  "assetId": "normalized_bank",
  "fieldPath": null,
  "tenantId": "A",
  "sourceSystem": "BANK_SETTLEMENT",
  "businessDate": "2026-12-09",
  "businessGrain": "(tenant,bank_operation_id)",
  "sourceManifestId": "BANK-MANIFEST-09",
  "inputSnapshotId": "BANK-SNAP-09",
  "outputSnapshotId": "BANK-NORMALIZED-09",
  "policyVersion": "DQ-POLICY-v3",
  "evaluationId": "EVAL-BANK-09-02",
  "measurementState": "COMPLETE",
  "outcome": "FAIL",
  "expectedKeys": 1000,
  "observedDistinctKeys": 880,
  "missingKeys": 120,
  "lineageGraphVersion": "LINEAGE-2026-12-10-v1",
  "impactState": "POTENTIAL_IMPACT",
  "causeState": "NOT_YET_CONFIRMED",
  "evidenceRef": "secure-ref:evidence/bank-keyset-09",
  "detectedAt": "2026-12-10T01:10:00Z"
}
~~~

**Note:** `alertFingerprint` is written in human-readable form for illustration; production may store a stable hashed/versioned key to avoid bloat and information leakage. Never include PII or raw financial payloads. Keeping `causeState` unconfirmed is **honest engineering discipline**, even when numeric check results are clearly FAIL.

### 8.2. Fingerprint, Group Key, and Incident ID Are Not the Same

- **Alert instance ID:** one concrete detection tied to an evaluation/snapshot.
- **Fingerprint:** recognizes the same rule/scope/snapshot across retries; avoids multiplying alerts when a checker reruns.
- **Group key:** clusters alerts likely tied to the same incident, e.g., same source/period/lineage path. May evolve with correlation.
- **Incident ID:** operational ticket tracking owner, timeline, decisions, remediation, and confirmed/eliminated hypotheses.

One incident may group 30 correlated alerts across downstream tables, yet must retain all **30 rule evaluations** with evidence for auditing. Conversely, two incidents across two tenants should never be merged merely because they share `rule_id`.

### 8.3. When Should an Incident Be Reopened?

Example:

~~~text
Evaluation E1:
  bank source snapshot S1
  missing 120 IDs -> incident I1

Evaluation E2:
  same S1, checker replay
  missing 120 IDs -> update I1, no duplicate page

Evaluation E3:
  source correction snapshot S2
  missing 20 IDs -> new measurement under I1

Evaluation E4:
  following business date, separate S3
  missing 80 IDs -> separate scope/incident unless
  verified same continuing upstream outage
~~~

A repeated rule FAIL does not automatically mean two independent source incidents. Nor should I1 auto-close merely because an **optional checker stopped running**, producing no new alerts.

## 9. From Alert to Upstream: Verified Source Attribution

### 9.1. Finding Ancestors Is Not Finding “The Culprit”

With graph edges `upstream → downstream`, walk backward from the alerted asset along edges to locate:

~~~text
alert asset
  <- transformation inputs
  <- reference/lookup inputs
  <- raw datasets
  <- source producers / manifests
~~~

The result is the **set of dependencies with a path** in the as-of graph. To pinpoint cause, add a step of **boundary reconciliation**:

| Hop | Inspection | If already wrong upstream | If valid upstream but wrong downstream |
| --- | --- | --- | --- |
| Producer → raw | Manifest, checksums, expected keyset, ingestion gap. | Strengthens source/delivery hypothesis. | Ingest/parser/capture hypothesis. |
| Raw → normalized | Per-key mapping, rule predicate, quarantine coverage. | Upstream error carried over or validly filtered. | Transform/canonicalization likely. |
| Normalized → joined | Parent/reference cardinality, as-of, keyset. | Upstream defect may still be gated. | Join fanout, orphan handling, wrong reference. |
| Joined → aggregate | Grouping keys, currency unit, sums, revisions. | Error may propagate into aggregate. | Aggregate/rounding/partition logic. |
| Aggregate → serving | Promotion manifest, active snapshot, view query. | Candidate faulty but unpublished. | Serving pointer/view/refresh issue. |

**“Likely” always requires evidence.** Never automatically blame the furthest upstream node just because every consumer connects from it.

### 9.2. Finding the “First Bad Hop” Requires Expected Counts at Every Step

Suppose the bank source manifest expects 1,000 keys:

~~~text
source manifest expects:         1000 distinct bank IDs
raw_bank snapshot:              1000
normalized_bank snapshot:        880
settlement candidate:            880 mapped IDs
~~~

Within a 1:1 mapping scope with no authorized exclusions, **raw→normalized** is the first confirmed hop losing keys. The bug likely sits in filter/parser/transform, **not bank under-delivery**. However, if those 120 records were validly quarantined per policy, curated 880 **may be correct** while usable coverage is below threshold; inspect quarantine decisions before accusing the transform of dropping records.

Conversely:

~~~text
source manifest expects:         1000
raw_bank snapshot:               880
normalized_bank snapshot:        880
~~~

You cannot solely blame the bank producer before checking delivery file manifests, skipped partitions, ingest offsets, and source transport logs. The producer may have sent everything while ingestion missed a partition.

### 9.3. Root Cause May Involve Multiple Sources

A post-join discrepancy may result simultaneously from:

- Late-arriving payment source corrections.
- Non-finalized bank ledger source.
- Customer reference SCD with overlapping valid intervals.
- New code changing currency rounding.

Do not force every incident into a **single** source cause if evidence only supports multi-factor failure. A **root-cause hypothesis graph** can attach confidence/evidence per edge; never compute confidence by summing hop counts as an “error probability”.

### 9.4. Selecting the Graph at Alert Time

Lineage edge `bank→settlement` might be added on Dec 10 after a deployment. An alert evaluated for an output snapshot built on Dec 09 needs the **build/version actually executed**, not just event time. Record four timestamps:

~~~text
data_business_as_of
transformation_executed_at
graph_valid_as_of
graph_metadata_observed_at
~~~

If the as-of graph cannot be resolved, report `LINEAGE_VERSION_UNKNOWN` and temporarily broaden notified consumers when risk is high; never assume the current graph represents historical truth.

## 10. From Alert to Downstream: Bounded Blast Radius

### 10.1. Basic Rules

Starting at the FAILing node, traverse `upstream → downstream` to form the set of **candidate consumers**. Then filter each path:

1. Edges exist and are **effective** for the relevant transform/snapshot/version.
2. Never accidentally cross **environment, tenant/source, or permission boundaries**.
3. Consumer **field/metric dependencies** intersect affected fields, if trustworthy field lineage exists.
4. Business period/window overlaps; do not attribute today’s defect to last month’s frozen dashboard.
5. Which **active snapshot** is the consumer actually reading; has the faulty output been published?
6. Does refresh/read evidence confirm the consumer read the affected snapshot?
7. Did any suppression/filter/remediation rule halt propagation between hops?
8. If metadata is missing, assign **UNKNOWN_COVERAGE** rather than defaulting to `NOT_IMPACTED`.

A reachable path is a **candidate signal**, not proof of exposure.

### 10.2. Useful Impact-State Table

| Impact state | Condition | Action |
| --- | --- | --- |
| `NOT_A_DEPENDENCY` | Verified graph and scope confirm no path exists. | Do not page this consumer; archive evidence. |
| `POTENTIAL_DEPENDENCY` | Lineage path exists, active snapshot unknown. | Send context to owner if critical; inspect refresh logs. |
| `BLOCKED_BEFORE_USE` | Faulty candidate gated; consumer did not read snapshot. | Track freshness/SLA; report delayed data if overdue. |
| `EXPOSURE_CONFIRMED` | Verified consumer read/refresh of exact affected snapshot. | Notify owner; freeze/refresh/restatement. |
| `BUSINESS_EFFECT_CONFIRMED` | Evidence that report/decision/side effect was corrupted. | Critical/finance/security incident per impact. |
| `NOT_IMPACTED_VERIFIED` | Lineage path exists, but verified field/scope or sanitization blocks error entirely. | Record exclusion evidence; never assign if metadata missing. |
| `UNKNOWN_LINEAGE_COVERAGE` | Graph/consumer logs/snapshot metadata missing. | Prioritize inspection and alert proportional to risk. |

Do not cram **freshness failure** and **wrong-value exposure** into a single flat enum when a consumer can suffer both: store at least `exposure_state`, `data_correctness_impact`, and `availability/timeliness_impact`.

### 10.3. Field Propagation Can Stop at a Transform

For instance, `raw_phone_number` has bad formatting, but a transform normalizes it under verified rules and outputs a valid `canonical_phone`. Consumers reading only the canonical field **may not be exposed to the raw error** if the transform has complete handling evidence. Still, provenance of the canonical value traces back to raw; graph edges alone do not prove the fix worked. Verify:

~~~text
transforming_rule_version
quarantine/correction outcomes
per-key expected vs observed canonical values
verified output snapshot
consumer field usage
~~~

### 10.4. An Unpublished Candidate Still Creates Timeliness Impact

If `settlement_daily v2` is blocked at 07:45, `finance_report` continues reading v1 while needing today’s data before 08:00:

- **Correctness exposure:** no evidence finance read faulty v2.
- **Timeliness risk:** may FAIL if v1 does not cover today’s reporting date.
- **Action:** preserve last-known-good, notify consumer owner of delay and request business workaround; never publish faulty v2.

Never equate “not exposed to wrong values” with “no impact”; delayed data can be a major business impact.

## 11. Assessing Severity by Usage, Not Just Percentages

### 11.1. Separating Technical Severity from Business Criticality

A rule reporting `missing=120/1000=12%` is a completeness metric. Real severity also needs:

~~~text
confirmed vs uncertain measurement
field/business key affected
source/customer/tenant scope
critical business operations or decisions
deadline/time sensitivity
number and criticality of reachable consumers
confirmed exposure and side effects
privacy/security/financial integrity concerns
active publish gate and previous-good availability
owner/incident escalation policy
~~~

**Never let a weighted score override a hard gate.** For example, one confirmed duplicate external capture can be critical even at a 0.001% rate, whereas a 10% NULL alert on an optional tag may be only WARN for usages not needing that tag.

### 11.2. Illustrative Severity Rubric

| Level | Typical evidence/condition | Recipients |
| --- | --- | --- |
| `CRITICAL` | Confirmed duplicate financial effect; privacy breach; critical service using wrong data. | Incident commander + affected business owner + security/finance. |
| `HIGH` | Mandatory settlement data FAIL, complete source with bad keyset; release blocked near deadline. | Data platform on-call + source/consumer owners. |
| `MEDIUM` | Noncritical report has incomplete source, uncertain impact; or substantial graph coverage gap. | Steward + product owner, SLA-tracked ticket. |
| `LOW/WARN` | Notable drift without confirmed violation, optional metric exceeding soft threshold. | Dashboard/owner monitoring; do not call data invalid. |
| `UNKNOWN/PENDING` | Checker outage, unfinalized source, missing lineage metadata. | Platform/checker/metadata owner; hold gate if mandatory. |

Severity is a **policy decision** with owner, scope, approval, and version; examples never replace an organization’s rules.

### 11.3. Prioritize by Critical Path, Not Edge Count

If a source feeds 50 noncritical dashboards and 1 payroll system, **consumer count=51** does not automatically make it riskier than an incident affecting a single payment capture API. Weight by **business usage criticality** and actual exposure. Nor can you state “50 dashboards are wrong” if 49 have not refreshed from the affected snapshot.

### 11.4. SLAs and Escalation

An alert requires:

~~~text
time_to_ack_target
time_to_classify_impact_target
time_to_restore_source_target
consumer_notification_deadline
business_data_ready_deadline
revalidation_window
fallback/escalation_when_owner_unreachable
~~~

All timestamps must carry time zones. A backfill the next day may fix **current completeness** without erasing `on_time_at_original_deadline=FAIL`. Notification SLA measures from incident detection to owner acknowledgment, not from source event time if the alert fired late.

## 12. Routing to the Right Owner: Who Does What?

### 12.1. Not Every Alert Recipient Should Fix the Source

| Role | Primary responsibility | Example action |
| --- | --- | --- |
| **Source producer/owner** | Manifest/schema/delivery semantics, source corrections. | Verify bank exported all files/operations. |
| **Ingestion/pipeline owner** | Parsers, offsets, transforms/filters/joins, sinks. | Check whether raw→normalized dropped keys. |
| **Data steward/quality owner** | Rule contract, applicability, severity, evidence, data usage. | Confirm validity of exclusions/quarantine. |
| **Lineage/catalog owner** | Graph completeness/versioning, owner/consumer registration. | Add missing edge/field lineage. |
| **Consumer owner** | Business impact, deadlines, refreshes, communication. | Retain prior report, warn users, rerun. |
| **Incident commander/on-call** | Coordinate critical incidents, escalation. | Direct concurrent resolution tracks. |
| **Release/data product owner** | Publish/HOLD, snapshot promotion, rollback/restatement. | Hold unverified candidate from promotion. |
| **Security/privacy owner** | Permissions, consent, suppression, exposure review. | Halt release of prohibited data. |

The alert router should not rely solely on **last code committer** or **table name** to assign ownership. Owner contracts require `effective_from/to`, primary/backup contacts, on-call schedules, and escalation when unreachable.

### 12.2. One Alert May Require Parallel Workstreams

For a bank completeness FAIL:

~~~text
TECHNICAL INVESTIGATION:
  bank source steward + ingestion owner
  -> locate first bad hop and verify manifest

BUSINESS IMPACT:
  settlement release owner + finance report owner
  -> block publish, assess report delay risk

METADATA UNCERTAINTY:
  lineage/catalog owner
  -> verify edges/snapshot coverage if graph incomplete
~~~

Do not let the data platform unilaterally decide which payments to drop from accounting, nor ask the finance report owner to debug parsers. An incident can have **one coordinator** with clearly assigned workstream owners.

### 12.3. Notification Contract

A consumer notification should stay concise and restricted to verifiable statements:

~~~text
Incident: INC-DQ-BANK-09
Asset: settlement_daily
Scope: tenant A, business date 2026-12-09
Finding: bank keyset 880/1000, 120 missing IDs (confirmed)
Affected snapshot: candidate-S2 (not published)
Consumer: finance_report (last active=S1)
Exposure: not confirmed / candidate blocked before use
Business impact: latest report may miss deadline
Action: keep S1, do not use S2, await verified restatement
Owner: settlement-data on-call
Next verification: recheck source manifest + amount reconciliation
Evidence: secure-ref:INC-DQ-BANK-09
~~~

Never write “the financial report is wrong” if the report still reads S1. Once verified that the report refreshed S2, emit a **consumer-impact event** with timestamp, owner, and impact.

### 12.4. Alert Lifecycle

A practical lifecycle:

~~~text
DETECTED -> TRIAGED -> IMPACT_ASSESSING
    -> ACKNOWLEDGED / OWNED
    -> MITIGATING / QUARANTINED / HOLDING
    -> FIX_APPLIED -> REVALIDATING
    -> RECOVERED / RELEASED -> CLOSED
~~~

Transitions are not strictly linear; an incident may revert to `TRIAGED` if a source correction reveals a new finding. `CLOSED` does not mean erasing history; retain evaluation snapshots, notification acknowledgments, impact decisions, and override approvals per retention policy.

## 13. PostgreSQL: Designing Lineage Graph and Monitoring Data

The SQL blocks below illustrate **PostgreSQL 14+** in an **isolated test environment**. To run them as a lab, keep the same database session/transaction for the `TEMP TABLE`s and fixtures that follow; **do not run this DDL on a real production schema**. For readability, the lesson uses `TEXT` IDs; production can use UUIDs, RLS, partitioning, schema registries, graph stores, and SCD history as needed.

### 13.1. Defining Versioned, Effective-Dated Nodes and Edges

~~~sql
CREATE TEMP TABLE dq_nodes (
    node_id TEXT PRIMARY KEY,
    node_kind TEXT NOT NULL CHECK (
        node_kind IN (
            'SOURCE','DATASET','TRANSFORM','CONSUMER'
        )
    ),
    logical_name TEXT NOT NULL,
    environment TEXT NOT NULL,
    owner_team TEXT NOT NULL,
    active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TEMP TABLE dq_edges (
    edge_id TEXT PRIMARY KEY,
    upstream_node_id TEXT NOT NULL
        REFERENCES dq_nodes(node_id),
    downstream_node_id TEXT NOT NULL
        REFERENCES dq_nodes(node_id),
    edge_type TEXT NOT NULL CHECK (
        edge_type IN (
            'PRODUCES','DERIVES_FROM',
            'JOINS_WITH','CONSUMED_BY'
        )
    ),
    upstream_field_path TEXT,
    downstream_field_path TEXT,
    tenant_scope TEXT,
    source_scope TEXT,
    environment TEXT NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    lineage_version TEXT NOT NULL,
    evidence_level TEXT NOT NULL CHECK (
        evidence_level IN (
            'VERIFIED_RUNTIME',
            'VERIFIED_CONTRACT',
            'DISCOVERED','INFERRED'
        )
    ),
    verified_at TIMESTAMPTZ,
    evidence_ref TEXT,
    CHECK (
        valid_to IS NULL OR valid_to > valid_from
    ),
    CHECK (upstream_node_id <> downstream_node_id)
);

CREATE INDEX dq_edges_upstream_idx
    ON dq_edges(upstream_node_id, lineage_version);
CREATE INDEX dq_edges_downstream_idx
    ON dq_edges(downstream_node_id, lineage_version);
~~~

**Model limitation:** `valid_from/to` denotes the effective interval of **edge metadata/transform deployment** specified by contract, not automatically business event time. Production should record **graph `observed_at`**, deployment/code digests, and input/output snapshot links. Edges labeled `DERIVES_FROM` here point **upstream→downstream**; even though the phrase “derived from” reads backward, all traversals consistently follow these physical columns.

### 13.2. Storing Consumer Contracts and Exposure Evidence

~~~sql
CREATE TEMP TABLE dq_consumers (
    consumer_node_id TEXT PRIMARY KEY
        REFERENCES dq_nodes(node_id),
    intended_usage TEXT NOT NULL,
    criticality TEXT NOT NULL CHECK (
        criticality IN (
            'CRITICAL','HIGH','MEDIUM','LOW'
        )
    ),
    owner_team TEXT NOT NULL,
    oncall_route TEXT NOT NULL,
    active_input_snapshot_id TEXT,
    last_successful_refresh_at TIMESTAMPTZ,
    contract_deadline TIMESTAMPTZ,
    registered_fields TEXT[] NOT NULL
        DEFAULT ARRAY[]::TEXT[],
    usage_evidence_level TEXT NOT NULL CHECK (
        usage_evidence_level IN (
            'VERIFIED_READ','REGISTERED_ONLY','UNKNOWN'
        )
    )
);

CREATE TEMP TABLE dq_consumer_reads (
    read_id TEXT PRIMARY KEY,
    consumer_node_id TEXT NOT NULL
        REFERENCES dq_consumers(consumer_node_id),
    input_snapshot_id TEXT NOT NULL,
    read_at TIMESTAMPTZ NOT NULL,
    field_paths TEXT[] NOT NULL,
    verified BOOLEAN NOT NULL,
    evidence_ref TEXT NOT NULL
);
~~~

`active_input_snapshot_id` in the consumer contract reflects **latest** metadata state and does not replace historical `dq_consumer_reads`. If a consumer reads multiple input assets, production needs a **consumer input binding** table per asset/snapshot/field; this simplified example assumes one primary input for illustration.

### 13.3. Alert Observations Must Bind to Rule Scope

~~~sql
CREATE TEMP TABLE dq_alerts (
    alert_id TEXT PRIMARY KEY,
    alert_fingerprint TEXT NOT NULL,
    asset_node_id TEXT NOT NULL
        REFERENCES dq_nodes(node_id),
    rule_id TEXT NOT NULL,
    dimension TEXT NOT NULL CHECK (
        dimension IN (
            'COMPLETENESS','VALIDITY','ACCURACY',
            'CONSISTENCY','UNIQUENESS','TIMELINESS'
        )
    ),
    field_path TEXT,
    tenant_id TEXT NOT NULL,
    source_system TEXT,
    business_date DATE NOT NULL,
    input_snapshot_id TEXT NOT NULL,
    output_snapshot_id TEXT,
    lineage_version TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    evaluation_id TEXT NOT NULL,
    measurement_state TEXT NOT NULL CHECK (
        measurement_state IN (
            'COMPLETE','PENDING','CHECK_ERROR',
            'PARTIAL_WITH_CONFIRMED_FAIL'
        )
    ),
    outcome TEXT NOT NULL CHECK (
        outcome IN (
            'PASS','FAIL','UNKNOWN','NOT_APPLICABLE'
        )
    ),
    expected_keys BIGINT,
    observed_keys BIGINT,
    evidence_ref TEXT NOT NULL,
    detected_at TIMESTAMPTZ NOT NULL,
    CHECK (
        expected_keys IS NULL OR expected_keys >= 0
    ),
    CHECK (
        observed_keys IS NULL OR observed_keys >= 0
    ),
    CHECK (
        (measurement_state = 'COMPLETE'
            AND outcome <> 'UNKNOWN')
        OR
        (measurement_state IN (
            'PENDING','CHECK_ERROR'
        ) AND outcome = 'UNKNOWN')
        OR
        (measurement_state =
            'PARTIAL_WITH_CONFIRMED_FAIL'
            AND outcome = 'FAIL')
    )
);

CREATE UNIQUE INDEX dq_alert_evaluation_idx
    ON dq_alerts(
        asset_node_id, rule_id, tenant_id,
        business_date, input_snapshot_id,
        policy_version, evaluation_id
    );
~~~

**Production design additions:**

- `rule_instance_id` when a rule evaluates individual fields/partitions/JSON paths; the current key illustrates one instance per rule/scope.
- Source manifest ID, expected-source registry, business grain, threshold/unit, exact missing/extra keysets, and verified snapshot version.
- Partition/tenant ACLs, metadata provenance/graph coverage, verification-attempt/incident IDs.
- States like `SUPPRESSED, REJECTED, NOT_READY` belong in a separate **release/decision model**, not stuffed into `measurement_state`.
- Never infer `COMPLETE` merely because a worker exited; validator status must reflect **the scope actually completed**.
- Write a new alert record on re-evaluation rather than overwriting prior versions. The unique index per evaluation blocks duplicate writes on retry; production needs idempotent upserts and immutable history.

### 13.4. Metadata Requires Its Own Verification Mechanisms

Foreign keys ensure `node_id` exists; they **do not prove** an edge is right, complete, or valid. Similarly, `dq_consumers.active_input_snapshot_id` can be stale. Production design should include:

~~~text
expected_asset_registry
expected_consumer_dependency_registry
edge_verification_sla
graph_snapshot_manifest / graph_version
source_heartbeat_and_manifest_evidence
consumer_refresh/read_capture_coverage
metadata_staleness_rules
manual_override_approval_and_expiry
~~~

Do not merely measure the percentage of nodes with an owner; an unregistered consumer **drops out of the denominator** unless backed by an independent **expected consumer inventory**.

## 14. PostgreSQL: Building the Graph and Alert Fixture

### 14.1. End-to-End Nodes

~~~sql
INSERT INTO dq_nodes(
    node_id,node_kind,logical_name,environment,owner_team
) VALUES
 ('src-gw','SOURCE','PAYMENT_GATEWAY_A',
  'prod','payments-source'),
 ('src-bank','SOURCE','BANK_SETTLEMENT',
  'prod','bank-source'),
 ('raw-gw','DATASET','raw_payment_events',
  'prod','data-ingestion'),
 ('raw-bank','DATASET','raw_bank_entries',
  'prod','data-ingestion'),
 ('norm-gw','DATASET','normalized_payments',
  'prod','payments-data'),
 ('norm-bank','DATASET','normalized_bank',
  'prod','bank-data'),
 ('settlement','DATASET','settlement_daily',
  'prod','settlement-data'),
 ('risk-feature','DATASET','risk_feature_daily',
  'prod','risk-features'),
 ('finance-report','CONSUMER','finance_report',
  'prod','finance-reporting'),
 ('risk-model','CONSUMER','risk_model',
  'prod','risk-ml'),
 ('payment-api','CONSUMER','payment_api',
  'prod','payment-api');
~~~

In this graph, a dataset node represents a **logical asset**, while `snapshot_id` lives in alerts and consumer contracts. This makes dependency querying convenient but **cannot prove which exact snapshot traversed an edge**; traversal output therefore remains *candidate impact* until reconciled against runtime versions.

### 14.2. Directed Edges with Versions and Field Dependencies

~~~sql
INSERT INTO dq_edges(
    edge_id,upstream_node_id,downstream_node_id,
    edge_type,upstream_field_path,downstream_field_path,
    tenant_scope,source_scope,environment,
    valid_from,valid_to,lineage_version,
    evidence_level,verified_at,evidence_ref
) VALUES
 ('e1','src-gw','raw-gw','PRODUCES',
  NULL,NULL,'A','PAYMENT_GATEWAY_A','prod',
  TIMESTAMPTZ '2026-12-01T00:00:00Z',NULL,'L-v3',
  'VERIFIED_RUNTIME',TIMESTAMPTZ '2026-12-10T00:00:00Z',
  'secure-ref:edge/e1'),
 ('e2','src-bank','raw-bank','PRODUCES',
  NULL,NULL,'A','BANK_SETTLEMENT','prod',
  TIMESTAMPTZ '2026-12-01T00:00:00Z',NULL,'L-v3',
  'VERIFIED_RUNTIME',TIMESTAMPTZ '2026-12-10T00:00:00Z',
  'secure-ref:edge/e2'),
 ('e3','raw-gw','norm-gw','DERIVES_FROM',
  NULL,NULL,'A','PAYMENT_GATEWAY_A','prod',
  TIMESTAMPTZ '2026-12-01T00:00:00Z',NULL,'L-v3',
  'VERIFIED_RUNTIME',TIMESTAMPTZ '2026-12-10T00:00:00Z',
  'secure-ref:edge/e3'),
 ('e4','raw-bank','norm-bank','DERIVES_FROM',
  NULL,NULL,'A','BANK_SETTLEMENT','prod',
  TIMESTAMPTZ '2026-12-01T00:00:00Z',NULL,'L-v3',
  'VERIFIED_RUNTIME',TIMESTAMPTZ '2026-12-10T00:00:00Z',
  'secure-ref:edge/e4'),
 ('e5','norm-gw','settlement','DERIVES_FROM',
  'amount_minor','net_amount_minor',
  'A',NULL,'prod',
  TIMESTAMPTZ '2026-12-01T00:00:00Z',NULL,'L-v3',
  'VERIFIED_CONTRACT',TIMESTAMPTZ '2026-12-09T12:00:00Z',
  'secure-ref:edge/e5'),
 ('e6','norm-bank','settlement','JOINS_WITH',
  'bank_operation_id','bank_match_status',
  'A','BANK_SETTLEMENT','prod',
  TIMESTAMPTZ '2026-12-01T00:00:00Z',NULL,'L-v3',
  'VERIFIED_RUNTIME',TIMESTAMPTZ '2026-12-10T00:00:00Z',
  'secure-ref:edge/e6'),
 ('e7','settlement','finance-report','CONSUMED_BY',
  'net_amount_minor','net_settlement_amount',
  'A',NULL,'prod',
  TIMESTAMPTZ '2026-12-01T00:00:00Z',NULL,'L-v3',
  'VERIFIED_CONTRACT',TIMESTAMPTZ '2026-12-09T12:00:00Z',
  'secure-ref:edge/e7'),
 ('e8','settlement','risk-feature','DERIVES_FROM',
  'bank_match_status','bank_match_ratio',
  'A','BANK_SETTLEMENT','prod',
  TIMESTAMPTZ '2026-12-01T00:00:00Z',NULL,'L-v3',
  'VERIFIED_RUNTIME',TIMESTAMPTZ '2026-12-10T00:00:00Z',
  'secure-ref:edge/e8'),
 ('e9','risk-feature','risk-model','CONSUMED_BY',
  'bank_match_ratio','risk_feature_bank_ratio',
  'A',NULL,'prod',
  TIMESTAMPTZ '2026-12-01T00:00:00Z',NULL,'L-v3',
  'VERIFIED_CONTRACT',TIMESTAMPTZ '2026-12-09T12:00:00Z',
  'secure-ref:edge/e9'),
 ('e10','norm-gw','payment-api','CONSUMED_BY',
  'payment_status','payment_status',
  'A','PAYMENT_GATEWAY_A','prod',
  TIMESTAMPTZ '2026-12-01T00:00:00Z',NULL,'L-v3',
  'VERIFIED_CONTRACT',TIMESTAMPTZ '2026-12-09T12:00:00Z',
  'secure-ref:edge/e10');
~~~

In the fixture, `norm-bank → settlement → risk-feature → risk-model` is **a path capable of propagating bank mismatches**. `payment-api` only has an edge from `norm-gw`, so it is unreachable from `norm-bank` in the **declared graph**. Meanwhile, `finance-report` is reachable from `settlement`, but **field-level analysis** must check whether the rule affects `net_amount_minor` or only `bank_match_status` before assuming it is broken.

### 14.3. Consumer Contracts and Read Logs

~~~sql
INSERT INTO dq_consumers(
    consumer_node_id,intended_usage,criticality,
    owner_team,oncall_route,active_input_snapshot_id,
    last_successful_refresh_at,contract_deadline,
    registered_fields,usage_evidence_level
) VALUES
 ('finance-report','financial_reporting','CRITICAL',
  'finance-reporting','oncall:finance','SETTLEMENT-S1',
  TIMESTAMPTZ '2026-12-10T06:00:00+07',
  TIMESTAMPTZ '2026-12-10T08:00:00+07',
  ARRAY['net_amount_minor'], 'VERIFIED_READ'),
 ('risk-model','credit_risk_scoring','HIGH',
  'risk-ml','oncall:risk','RISK-FEATURE-S1',
  TIMESTAMPTZ '2026-12-10T05:30:00+07',
  TIMESTAMPTZ '2026-12-10T09:00:00+07',
  ARRAY['bank_match_ratio'], 'REGISTERED_ONLY'),
 ('payment-api','payment_status_lookup','HIGH',
  'payment-api','oncall:payments','NORM-GW-S1',
  TIMESTAMPTZ '2026-12-10T06:30:00+07',
  TIMESTAMPTZ '2026-12-10T08:00:00+07',
  ARRAY['payment_status'],'VERIFIED_READ');

INSERT INTO dq_consumer_reads(
    read_id,consumer_node_id,input_snapshot_id,read_at,
    field_paths,verified,evidence_ref
) VALUES
 ('read-finance-S1','finance-report','SETTLEMENT-S1',
  TIMESTAMPTZ '2026-12-10T06:00:00+07',
  ARRAY['net_amount_minor'],TRUE,
  'secure-ref:read/finance-S1'),
 ('read-payments-S1','payment-api','NORM-GW-S1',
  TIMESTAMPTZ '2026-12-10T06:30:00+07',
  ARRAY['payment_status'],TRUE,
  'secure-ref:read/payments-S1');
~~~

`risk-model` is only registered and lacks verified read logs; never mark it `EXPOSURE_CONFIRMED`. `finance-report` has read evidence for `SETTLEMENT-S1`, not candidate `SETTLEMENT-S2`.

### 14.4. Evidenced and Contextualized Alert

~~~sql
INSERT INTO dq_alerts(
    alert_id,alert_fingerprint,asset_node_id,
    rule_id,dimension,field_path,tenant_id,
    source_system,business_date,input_snapshot_id,
    output_snapshot_id,lineage_version,policy_version,
    evaluation_id,measurement_state,outcome,
    expected_keys,observed_keys,evidence_ref,detected_at
) VALUES
 ('alert-bank-09',
  'bank-keyset:A:2026-12-09:BANK-SNAP-09',
  'norm-bank','BANK_KEYSET_COMPLETE',
  'COMPLETENESS','bank_operation_id','A',
  'BANK_SETTLEMENT',DATE '2026-12-09',
  'BANK-SNAP-09','BANK-NORMALIZED-09',
  'L-v3','DQ-POLICY-v3','EVAL-09-02',
  'COMPLETE','FAIL',
  1000,880,'secure-ref:alert/bank-09',
  TIMESTAMPTZ '2026-12-10T01:10:00Z');
~~~

Notice the alert originates at `norm-bank` with `field_path='bank_operation_id'`. Detecting loss propagation across a transform producing `bank_match_status` requires mappings capable of tracking **field-category transformations** (event IDs → bank match metric), not merely exact field-path string equality. The next table-level query is intentionally **conservative**: retrieve candidate paths, then verify semantic impact in a dedicated step.

## 15. PostgreSQL: Safely Traversing Upstream and Downstream Paths

### 15.1. Cycle-Guarded Downstream Traversal

Goal: starting from `alert-bank-09` at node `norm-bank`, find consumers **with a dependency path** in graph version `L-v3`. Accept only edges matching tenant/source/environment, effective at the alert’s **evaluation/`detected_at` timestamp**, and bounded in hop depth to protect resources.

~~~sql
WITH RECURSIVE
selected_alert AS (
    SELECT a.*
    FROM dq_alerts AS a
    WHERE a.alert_id = 'alert-bank-09'
),
eligible_edges AS (
    SELECT e.*
    FROM dq_edges AS e
    CROSS JOIN selected_alert AS a
    WHERE e.lineage_version = a.lineage_version
      AND e.environment = 'prod'
      AND e.valid_from <= a.detected_at
      AND (
            e.valid_to IS NULL
            OR a.detected_at < e.valid_to
          )
      AND (
            e.tenant_scope IS NULL
            OR e.tenant_scope = a.tenant_id
          )
      AND (
            e.source_scope IS NULL
            OR e.source_scope = a.source_system
          )
),
walk AS (
    SELECT
        a.asset_node_id AS node_id,
        ARRAY[a.asset_node_id]::TEXT[] AS path,
        0 AS depth,
        NULL::TEXT AS via_edge
    FROM selected_alert AS a

    UNION ALL

    SELECT
        e.downstream_node_id AS node_id,
        w.path || e.downstream_node_id AS path,
        w.depth + 1 AS depth,
        e.edge_id AS via_edge
    FROM walk AS w
    JOIN eligible_edges AS e
      ON e.upstream_node_id = w.node_id
    WHERE w.depth < 12
      AND NOT (
          e.downstream_node_id = ANY(w.path)
      )
)
SELECT
    c.consumer_node_id,
    n.logical_name AS consumer_name,
    c.intended_usage,
    c.criticality,
    c.owner_team,
    c.active_input_snapshot_id,
    c.usage_evidence_level,
    w.depth AS path_hops,
    w.path AS dependency_path
FROM walk AS w
JOIN dq_consumers AS c
  ON c.consumer_node_id = w.node_id
JOIN dq_nodes AS n
  ON n.node_id = w.node_id
ORDER BY c.criticality, c.consumer_node_id, w.depth;
~~~

Expected output paths:

~~~text
norm-bank -> settlement -> finance-report
norm-bank -> settlement -> risk-feature -> risk-model
~~~

`payment-api` does not appear in the **currently declared graph**, because it connects only from `norm-gw`. **This is not absolute proof of no impact** if the graph is incomplete or the API has an unregistered access path. In particular, `finance-report` reads `net_amount_minor`, while the bank alert is on bank operation coverage; semantic field propagation and data accuracy checks are needed to conclude whether amounts are affected.

**Query properties:**

- `ARRAY[path]` detects visited nodes so cyclic graphs do not loop infinitely.
- `w.depth<12` bounds traversal. If capped while unvisited descendants remain, the state is **PARTIAL_TRAVERSAL**, not “no further consumers”.
- A consumer may appear in **multiple rows** across distinct paths; count `DISTINCT consumer_node_id` when counting affected consumers.
- `eligible_edges` filters by the alert’s tenant/source; this rule is **conservative against metadata** yet cannot model all multi-source joins. If an edge leaves `source_scope` NULL or metadata unverified, mark uncertainty rather than treating it as guaranteed.
- `environment='prod'` is a fixture assumption; production should supply environment and graph-as-of from trusted evaluation context instead of hardcoding and risking mixing staging.

### 15.2. Querying Upstream Ancestors from the Same Alert

~~~sql
WITH RECURSIVE
selected_alert AS (
    SELECT *
    FROM dq_alerts
    WHERE alert_id = 'alert-bank-09'
),
eligible_edges AS (
    SELECT e.*
    FROM dq_edges AS e
    CROSS JOIN selected_alert AS a
    WHERE e.lineage_version = a.lineage_version
      AND e.environment = 'prod'
      AND e.valid_from <= a.detected_at
      AND (
          e.valid_to IS NULL
          OR a.detected_at < e.valid_to
      )
      AND (
          e.tenant_scope IS NULL
          OR e.tenant_scope = a.tenant_id
      )
      AND (
          e.source_scope IS NULL
          OR e.source_scope = a.source_system
      )
),
ancestors AS (
    SELECT a.asset_node_id AS node_id,
           ARRAY[a.asset_node_id]::TEXT[] AS path,
           0 AS depth
    FROM selected_alert AS a
    UNION ALL
    SELECT
        e.upstream_node_id,
        w.path || e.upstream_node_id,
        w.depth + 1
    FROM ancestors AS w
    JOIN eligible_edges AS e
      ON e.downstream_node_id = w.node_id
    WHERE w.depth < 12
      AND NOT (e.upstream_node_id = ANY(w.path))
)
SELECT
    a.node_id, n.node_kind, n.owner_team,
    a.depth, a.path AS reverse_dependency_path
FROM ancestors AS a
JOIN dq_nodes AS n
  ON n.node_id = a.node_id
ORDER BY a.depth, a.node_id;
~~~

Expected: `norm-bank`, `raw-bank`, `src-bank`. This is an **upstream dependency path**; do not automatically declare `src-bank` the root cause. Pinpointing the origin requires checking source manifests, file/offset evidence, raw keysets, and every normalization hop.

### 15.3. Attaching Verification Level and Freshness to Each Path

A path’s trustworthiness cannot exceed the weakest link among its edges. When `VERIFIED_RUNTIME` and `DISCOVERED` edges mix, never present the whole path as verified because one edge was verified. Return:

~~~text
path_nodes
path_edge_ids
weakest_edge_evidence_level
oldest_edge_verified_at
graph_version
graph_traversal_complete
consumer_registration_complete
exposure_verification_state
~~~

In production, persist `edge IDs` alongside node paths; each step may carry multiple edge types or field mappings between the same two nodes. Query 15.1 keeps only node paths for readability and is therefore insufficient alone to trace *each* field transformation.

## 16. PostgreSQL: Confirming Whether Consumers Read the Faulty Snapshot

### 16.1. Comparing Actual Read Logs Against Affected Snapshots

Suppose `settlement candidate S2` has not been published, and `risk feature candidate R2` is also pending. Having a consumer dependency does not establish exposure.

~~~sql
WITH affected_inputs(
    consumer_node_id, affected_snapshot_id
) AS (
    VALUES
      ('finance-report','SETTLEMENT-S2'),
      ('risk-model','RISK-FEATURE-S2')
),
usage_evidence AS (
    SELECT
        a.consumer_node_id,
        a.affected_snapshot_id,
        c.active_input_snapshot_id,
        c.usage_evidence_level,
        COUNT(r.read_id) FILTER (
            WHERE r.verified
        ) AS verified_reads_of_affected_snapshot,
        MAX(r.read_at) FILTER (
            WHERE r.verified
        ) AS last_verified_affected_read
    FROM affected_inputs AS a
    JOIN dq_consumers AS c
      ON c.consumer_node_id = a.consumer_node_id
    LEFT JOIN dq_consumer_reads AS r
      ON r.consumer_node_id = a.consumer_node_id
     AND r.input_snapshot_id = a.affected_snapshot_id
    GROUP BY
        a.consumer_node_id, a.affected_snapshot_id,
        c.active_input_snapshot_id,
        c.usage_evidence_level
)
SELECT *,
    CASE
      WHEN verified_reads_of_affected_snapshot > 0
        THEN 'EXPOSURE_CONFIRMED'
      WHEN active_input_snapshot_id = affected_snapshot_id
        THEN 'ACTIVE_POINTER_NEEDS_READ_CONFIRMATION'
      ELSE 'EXPOSURE_NOT_CONFIRMED'
    END AS preliminary_exposure_state
FROM usage_evidence;
~~~

Both `finance-report` and `risk-model` are expected to have **no confirmed reads** of candidates S2/R2. **Never assign `NOT_IMPACTED`** merely because the query found no read log; logs may be missing or consumers may query outside observed channels. Concluding `BLOCKED_BEFORE_USE` requires verified publish gate/pointer history plus access-log coverage.

### 16.2. Evaluating Field Overlap Only When Mappings Are Explicit

A simple check:

~~~sql
SELECT
    consumer_node_id, intended_usage,
    registered_fields,
    'bank_match_ratio' = ANY(registered_fields)
        AS directly_uses_bank_match_ratio
FROM dq_consumers;
~~~

In the fixture, `risk-model` uses `bank_match_ratio`, `finance-report` uses `net_amount_minor`, and `payment-api` uses `payment_status`. Yet the bank alert sits on `bank_operation_id`. Inferring propagated field impact requires **hop-by-hop transformation mapping**:

~~~text
bank_operation_id
  -> settlement.bank_match_status
  -> risk_feature_daily.bank_match_ratio
  -> risk_model.risk_feature_bank_ratio
~~~

In `dq_consumers`, `registered_fields` captures only the consumer’s **direct input** fields, not complete transitive field lineage. Checking `= ANY` aids triage only; it cannot drop `finance-report` from candidate consumers on its own.

### 16.3. Consumers Without Read Logs

For `risk-model` with `usage_evidence_level=REGISTERED_ONLY`:

~~~text
dependency path = verified contract path
actual consumption = unknown
active input metadata = RISK-FEATURE-S1
affected candidate = RISK-FEATURE-S2
exposure = not confirmed
deadline risk = possible
~~~

Send **“candidate S2 is blocked; model refresh risks delay”**, rather than claiming `risk_model` already ingested corrupted features.

## 17. PostgreSQL: Auditing Graph Coverage and Stale Metadata

### 17.1. Unverified or Stale Edges

~~~sql
SELECT
    e.edge_id, e.upstream_node_id,
    e.downstream_node_id,
    e.evidence_level,
    e.verified_at,
    CASE
      WHEN e.verified_at IS NULL
        THEN 'VERIFICATION_MISSING'
      WHEN e.evidence_level NOT IN (
          'VERIFIED_RUNTIME','VERIFIED_CONTRACT'
      ) THEN 'NOT_VERIFIED'
      WHEN e.verified_at <
           TIMESTAMPTZ '2026-12-10T08:00:00+07'
           - INTERVAL '14 days'
        THEN 'STALE_EDGE_EVIDENCE'
      ELSE 'RECENT_VERIFIED_EVIDENCE'
    END AS metadata_state
FROM dq_edges AS e
WHERE e.lineage_version = 'L-v3'
ORDER BY e.edge_id;
~~~

The 14-day threshold is purely illustrative. Runtime edges of streaming jobs may need frequent re-verification; manual contracts may carry longer SLAs provided versions and effective dates exist. **Never apply one uniform threshold across all metadata types** without policy backing.

### 17.2. Sources or Consumers Missing from Graph Inventory

~~~sql
WITH expected_inventory(
    node_id, expected_kind
) AS (
    VALUES
      ('src-bank','SOURCE'),
      ('src-gw','SOURCE'),
      ('finance-report','CONSUMER'),
      ('risk-model','CONSUMER'),
      ('payment-api','CONSUMER'),
      ('unregistered-extract','CONSUMER')
)
SELECT
    i.node_id, i.expected_kind,
    n.node_kind AS observed_kind,
    CASE
      WHEN n.node_id IS NULL
        THEN 'MISSING_CATALOG_NODE'
      WHEN n.node_kind <> i.expected_kind
        THEN 'NODE_KIND_MISMATCH'
      ELSE 'REGISTERED'
    END AS inventory_state
FROM expected_inventory AS i
LEFT JOIN dq_nodes AS n
  ON n.node_id = i.node_id
ORDER BY i.node_id;
~~~

Expected: `unregistered-extract` reports **MISSING_CATALOG_NODE**. This is a **metadata coverage failure**, not evidence on whether the extract received faulty data. Never report “affected consumers = 0” when the consumer inventory itself is incomplete.

### 17.3. Detecting Cycles in the Graph

~~~sql
WITH RECURSIVE paths AS (
    SELECT
        e.upstream_node_id AS start_node,
        e.downstream_node_id AS node_id,
        ARRAY[
            e.upstream_node_id,
            e.downstream_node_id
        ]::TEXT[] AS path,
        e.upstream_node_id = e.downstream_node_id
            AS has_cycle,
        1 AS depth
    FROM dq_edges AS e
    WHERE e.lineage_version = 'L-v3'
      AND e.environment = 'prod'

    UNION ALL

    SELECT
        p.start_node,
        e.downstream_node_id,
        p.path || e.downstream_node_id,
        e.downstream_node_id = ANY(p.path),
        p.depth + 1
    FROM paths AS p
    JOIN dq_edges AS e
      ON e.upstream_node_id = p.node_id
    WHERE NOT p.has_cycle
      AND p.depth < 20
      AND e.lineage_version = 'L-v3'
      AND e.environment = 'prod'
)
SELECT DISTINCT
    start_node, node_id, path AS cycle_path
FROM paths
WHERE has_cycle;
~~~

The fixture is expected to contain no cycles. If a cycle is found, verify whether it represents a **valid runtime feedback loop** or erroneous metadata; traversals must guard against cycles. The 20-hop limit means the check **does not cover cycles deeper than 20 hops**; never treat 0 rows as absolute proof of acyclicity without assessing depth/coverage.

## 18. Alert Correlation, Dedup, and Alert-Storm Prevention

### 18.1. One Upstream Incident Often Triggers Multiple Downstream Findings

For example, a bank source shortfall:

~~~text
ALERT-1: raw_bank expected 1000, observed 880
ALERT-2: normalized_bank expected 1000, observed 880
ALERT-3: settlement bank-match-count lower than expected
ALERT-4: risk_feature bank_match_ratio anomalous
ALERT-5: risk_model input not refreshed by deadline
~~~

They may stem from the same incident, yet each finding has a distinct **dimension, root key, output scope, and evidence**. Alert orchestration should:

1. Use an idempotent **fingerprint** so evaluation retries do not emit duplicate pages.
2. Keep every **rule result** immutable.
3. Form a **candidate incident group** based on source, period, graph paths, incident timing, and symptom pattern.
4. Merge into a confirmed incident only when supported by evidence, human approval, or strong correlation policy.
5. Send **one consolidated notification** to on-call when the chain is clear, while keeping all grouped alerts inspectable.
6. Never suppress a **new critical symptom** just because an upstream warning is open.

### 18.2. Choosing Appropriate Grouping Keys

A fingerprint should include:

~~~text
fingerprint_version
environment / tenant
rule_id / rule_version
asset_id / affected_field
business_period / source_scope
input_snapshot / policy_version
optional rule_instance_key
~~~

If the fingerprint includes `evaluation_id`, every retry generates a “new” alert; if it omits `tenant`, two independent customers collide. If it omits `source_snapshot`, a new correction/version lacks a distinct measurement; distinguish **dedup key** from **incident grouping key**.

### 18.3. Querying How Many Times the Same Fingerprint Fired

~~~sql
SELECT
    alert_fingerprint,
    COUNT(*) AS evaluation_count,
    COUNT(*) FILTER (
        WHERE outcome = 'FAIL'
    ) AS confirmed_fail_evaluations,
    COUNT(*) FILTER (
        WHERE measurement_state = 'CHECK_ERROR'
    ) AS checker_errors,
    MIN(detected_at) AS first_seen_at,
    MAX(detected_at) AS last_seen_at
FROM dq_alerts
GROUP BY alert_fingerprint
ORDER BY last_seen_at DESC;
~~~

The fixture currently has one evaluation. If the same fingerprint has three evaluations after retries, those are **three measurements**, not three distinct business incidents. Resolve source/consumer scope and correction version before grouping. `COUNT(*)` over the alert table is not `invalid_business_events`.

### 18.4. Graph-Based Correlation Must Not Suppress Independent Alerts

A latency FAIL on a consumer API may coincide with a bank source outage, yet **is unlikely caused by the bank** if the API only reads gateway status. The graph shows the API is unreachable from bank in the fixture; temporal proximity is insufficient for auto-merging. Never let a correlation engine pick a “nearest common upstream” and auto-close child incidents without evidence.

### 18.5. Alert Fatigue vs Signal Fidelity

| Strategy | Benefit | Risk |
| --- | --- | --- |
| Dedup retries by fingerprint/evaluation. | Avoids repeat pages when checkers rerun. | Swallows a new correction if fingerprint omits snapshot. |
| Group related downstream alerts. | Reduces notification flood. | Masks independent critical errors. |
| Suppress downstream duplicate *pages*. | Single point of contact on-call. | Consumer owners miss that their SLAs slipped. |
| Rate-limit notifications. | Protects notification channels. | Without critical bypass, misses severe incidents. |
| Policy-based severity downgrade. | Avoids paging on minor drift. | Must never downgrade confirmed hard gates. |
| Owner-approved alert expiry. | Prevents zombie alerts. | Must not delete evaluation/finding history. |

Every suppression needs `reason, scope, approver, expires_at`. When the correlation engine is unavailable, **fail safely**: preserve mandatory incident evidence and at least one escalation route rather than going silent.

## 19. Operational Metrics for Alert–Lineage–Consumer Systems

### 19.1. Do Not Collapse Coverages into One Number

At least three independent denominators are needed:

1. **Expected source scopes:** every source/tenant/business period expected by the product, including sources sending zero rows.
2. **Expected mandatory rule instances:** every mandatory rule/scope/path scheduled to run, including stalled checkers.
3. **Expected consumer dependencies:** the consumers/dependency edges expected in the catalog/contract inventory, including missing graph nodes.

If any of the three is missing, dashboards can still look **100% green** simply by counting observed rows.

### 19.2. Metrics and SLIs Table

| Metric | Formula/unit | Design warning |
| --- | --- | --- |
| `source_scope_coverage` | Verified source scopes / expected source scopes. | Silent sources must sit in the denominator. |
| `logical_keyset_coverage` | Observed distinct expected keys / expected keys, given complete manifest. | Retries must not inflate coverage. |
| `mandatory_eval_coverage` | Completed rule instances / expected instances. | `CHECK_ERROR`/`PENDING` do not count as complete. |
| `confirmed_invalid_event_count` | Distinct business keys with confirmed FAIL. | Rule failures ≠ event failures. |
| `technical_checker_error_count` | Rule/checker executions in `CHECK_ERROR`. | Never label this count as invalid data. |
| `alert_to_lineage_link_rate` | Alerts with verified asset+version mapping / applicable alerts. | Missing-source alerts may lack asset? Track state explicitly. |
| `lineage_edge_verified_coverage` | Verified required edges / expected edges. | Do not use “all discovered edges” as denominator. |
| `lineage_metadata_age_p95` | Verification age by edge type. | Low P95 can hide a stale critical edge. |
| `consumer_registration_coverage` | Registered expected consumers / expected inventory. | Unknown consumers may read data. |
| `consumer_usage_capture_coverage` | Consumers with read/refresh evidence / expected monitored consumers. | Missing read log ≠ unread. |
| `potentially_impacted_consumers` | Distinct reachable consumers in scope. | Reachable ≠ exposed. |
| `confirmed_exposed_consumers` | Distinct consumers with verified reads of affected snapshot. | Incomplete logs undercount; report coverage. |
| `business_effect_confirmed` | Confirmed wrong decisions/side effects. | Requires ledger/decision evidence. |
| `alert_to_ack_latency` | ACK time − first notification time. | Record time zone and on-call schedule. |
| `alert_to_impact_map_latency` | Impact map ready − detected time. | Persistent graph gaps must surface separately. |
| `consumer_notify_latency` | Consumer notified − exposure confirmed/impact triage. | Do not report false SLA pass if delivery failed. |
| `repair_to_revalidation_latency` | DQ verified − fix deployed/source corrected. | Code fix alone is not evidence. |
| `last_known_good_age` | Current time − published good snapshot time. | Serving overly stale data is also an issue. |
| `historical_on_time_rate` | On-time at original deadline / expected events. | Backfills do not erase breaches. |
| `quarantine_backlog_p95_age` | P95 age of open cases. | One event can trigger multiple rule findings. |

### 19.3. Two Types of Dashboards

**Platform/on-call dashboard:** rule errors, root-cause candidates, source manifests, graph path coverage, stale edges, checker health, owner routing, and retries.

**Business/consumer dashboard:** which data products are unverified, active vs candidate snapshot, correctness/timeliness impact, fitness for intended usage, expected recovery decisions, owners, and authorized shareable source evidence.

Never emit PII-bearing source event IDs as metric labels. Use aggregate counts and **opaque incident/evidence refs** to prevent cardinality explosion and data leaks.

### 19.4. An Alert Is Not “Resolved” Just Because It Stopped Firing

If a checker times out or an alert router exhausts quota, **seeing no new alerts** may mean monitoring is blind. Track:

~~~text
expected_checker_runs
completed_checker_runs
last_successful_evaluation_at
alert_router_health
notification_delivery_acks
lineage_graph_refresh_at
consumer_monitoring_coverage
~~~

**Monitoring the monitor** is its own DQ control group. Missing mandatory results mean `MISSING_RESULT/CHECK_ERROR`, never PASS.

## 20. Java 17+: Bounded Lineage Traversal Without Fabricating Conclusions

In a Java service, you can traverse the graph from an alert node across edges provided by a catalog service. The code below implements **candidate impact traversal**; it does not directly assert root cause or exposure. It is written as pure functions for reproducible unit/property testing and sends no real alerts.

### 20.1. Defining Inputs, Paths, and Report

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class LineageImpactTraversal {
    private LineageImpactTraversal() {}

    public enum EvidenceLevel {
        VERIFIED_RUNTIME,
        VERIFIED_CONTRACT,
        DISCOVERED,
        INFERRED
    }

    public record Edge(
            String edgeId,
            String upstreamNode,
            String downstreamNode,
            String environment,
            String tenantScope,
            String sourceScope,
            Instant validFrom,
            Instant validTo,
            EvidenceLevel evidenceLevel,
            Instant verifiedAt,
            boolean scopeVerified) {}

    public record Request(
            String alertNode,
            String environment,
            String tenantId,
            String sourceSystem,
            Instant graphAsOf,
            int maxHops,
            int maxExpandedStates,
            boolean consumerInventoryComplete) {}

    public record EvidencePath(
            List<String> nodes,
            List<String> edges,
            boolean allEdgesVerified) {}

    public record Report(
            Map<String, List<EvidencePath>> candidateConsumers,
            boolean traversalComplete,
            boolean consumerInventoryComplete,
            List<String> warnings) {}

    private record WalkState(
            String node,
            List<String> nodes,
            List<String> edges,
            boolean verified,
            int hops) {}

    private static boolean filled(String text) {
        return text != null && !text.isBlank();
    }

    private static boolean withinScope(
            Edge edge, Request req) {
        if (!req.environment().equals(edge.environment())) {
            return false;
        }
        if (edge.tenantScope() != null
                && !edge.tenantScope().equals(req.tenantId())) {
            return false;
        }
        if (edge.sourceScope() != null
                && !edge.sourceScope().equals(
                    req.sourceSystem())) {
            return false;
        }
        if (edge.validFrom().isAfter(req.graphAsOf())) {
            return false;
        }
        return edge.validTo() == null
            || req.graphAsOf().isBefore(edge.validTo());
    }

    private static boolean trustworthy(
            Edge edge, Request req) {
        boolean provenance = edge.evidenceLevel()
                == EvidenceLevel.VERIFIED_RUNTIME
            || edge.evidenceLevel()
                == EvidenceLevel.VERIFIED_CONTRACT;
        // 30 days is an illustrative freshness policy for the lab.
        boolean fresh = edge.verifiedAt() != null
            && !edge.verifiedAt().isAfter(req.graphAsOf())
            && !edge.verifiedAt().isBefore(
                req.graphAsOf().minus(Duration.ofDays(30)));
        return provenance && fresh && edge.scopeVerified();
    }

    private static <T> List<T> append(
            List<T> list, T item) {
        List<T> result = new ArrayList<>(list);
        result.add(item);
        return List.copyOf(result);
    }

    public static Report findCandidateConsumers(
            Request req,
            List<Edge> edges,
            Set<String> registeredConsumerNodes) {

        Objects.requireNonNull(req);
        Objects.requireNonNull(edges);
        Objects.requireNonNull(registeredConsumerNodes);
        if (!filled(req.alertNode())
                || !filled(req.environment())
                || !filled(req.tenantId())
                || !filled(req.sourceSystem())
                || req.graphAsOf() == null
                || req.maxHops() < 1
                || req.maxExpandedStates() < 1) {
            throw new IllegalArgumentException(
                "Incomplete alert scope or traversal limits");
        }

        Map<String, List<Edge>> outgoing = new HashMap<>();
        for (Edge edge : edges) {
            if (edge == null
                    || !filled(edge.edgeId())
                    || !filled(edge.upstreamNode())
                    || !filled(edge.downstreamNode())
                    || !filled(edge.environment())
                    || edge.validFrom() == null
                    || edge.evidenceLevel() == null) {
                throw new IllegalArgumentException(
                    "Invalid edge metadata");
            }
            if (edge.validTo() != null
                    && !edge.validTo().isAfter(
                        edge.validFrom())) {
                throw new IllegalArgumentException(
                    "Invalid half-open edge validity");
            }
            if (withinScope(edge, req)) {
                outgoing.computeIfAbsent(
                    edge.upstreamNode(), ignored ->
                        new ArrayList<>()).add(edge);
            }
        }

        Map<String, List<EvidencePath>> matches =
                new HashMap<>();
        List<String> warnings = new ArrayList<>();
        ArrayDeque<WalkState> queue = new ArrayDeque<>();
        queue.add(new WalkState(
                req.alertNode(),
                List.of(req.alertNode()),
                List.of(),
                true, 0));

        boolean complete = true;
        int expanded = 0;
        while (!queue.isEmpty()) {
            if (expanded >= req.maxExpandedStates()) {
                complete = false;
                warnings.add("MAX_EXPANDED_STATES_REACHED");
                break;
            }
            WalkState current = queue.removeFirst();
            expanded++;

            if (registeredConsumerNodes.contains(
                    current.node())
                    && current.hops() > 0) {
                matches.computeIfAbsent(
                    current.node(), ignored ->
                        new ArrayList<>()
                ).add(new EvidencePath(
                    current.nodes(), current.edges(),
                    current.verified()));
            }

            List<Edge> next = outgoing.getOrDefault(
                    current.node(), List.of());
            if (current.hops() >= req.maxHops()) {
                if (!next.isEmpty()) {
                    complete = false;
                    warnings.add("MAX_HOPS_REACHED_AT:"
                            + current.node());
                }
                continue;
            }

            for (Edge edge : next) {
                if (current.nodes().contains(
                        edge.downstreamNode())) {
                    warnings.add(
                        "CYCLE_EDGE_SKIPPED:" + edge.edgeId());
                    continue;
                }
                queue.addLast(new WalkState(
                    edge.downstreamNode(),
                    append(
                        current.nodes(), edge.downstreamNode()),
                    append(current.edges(), edge.edgeId()),
                    current.verified()
                        && trustworthy(edge, req),
                    current.hops() + 1));
            }
        }

        if (!req.consumerInventoryComplete()) {
            warnings.add("UNKNOWN_CONSUMER_INVENTORY");
        }
        if (matches.isEmpty()) {
            warnings.add(
                "NO_REGISTERED_CONSUMER_PATH_NOT_PROOF_OF_SAFETY");
        }

        Map<String, List<EvidencePath>> result =
                new HashMap<>();
        for (var entry : matches.entrySet()) {
            result.put(
                entry.getKey(),
                List.copyOf(entry.getValue()));
        }
        return new Report(
            Map.copyOf(result),
            complete,
            req.consumerInventoryComplete(),
            List.copyOf(warnings));
    }
}
~~~

### 20.2. Key Design Properties in the Code

**1. Graph direction:** `upstreamNode → downstreamNode`. This traversal **only walks downstream**. Root-cause discovery needs a separate backward traversal and per-hop evidence.

**2. Effective time:** `[validFrom,validTo)`; if an edge did not exist at `graphAsOf`, do not include it when evaluating history.

**3. Scope:** edges declaring a mismatched tenant/source are excluded; if scope is omitted yet traversed, `scopeVerified=false` prevents marking the path “all edges verified”. A metadata resolver must clarify whether NULL means explicit wildcard or unknown rather than granting cross-tenant visibility.

**4. Confidence level:** a `DISCOVERED/INFERRED` or stale edge forces `allEdgesVerified=false`. This is an **evidence flag**, not a probability.

**5. Bounds:** hitting max hops or expanded states sets `traversalComplete=false`. Missing consumers may be truncated rather than independent.

**6. Cycles:** already-visited nodes on a path are skipped with a warning; this prevents infinite loops, though legitimate feedback loops have runtime semantics requiring separate inspection.

**7. Coverage:** `consumerInventoryComplete` comes from an independent catalog/contract inventory. Registered consumers alone are insufficient if the expected inventory is unverified.

**8. Exposure:** the code only returns candidate paths; it **does not** read `dq_consumer_reads` or active snapshots and therefore **never** concludes confirmed exposure.

**9. Cardinality:** when a consumer has multiple paths, the list retains all evidence paths; report `distinct consumer count` to avoid inflating blast radius.

**10. Time/memory:** path-preserving traversal grows rapidly on branching graphs; production requires max depth/state/path budgets, indexing, pagination, and returning `PARTIAL` with warnings.

### 20.3. Testing on a Small Graph

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Set;

public final class LineageImpactTraversalDemo {
    private LineageImpactTraversalDemo() {}

    private static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        Instant since = Instant.parse("2026-12-01T00:00:00Z");
        Instant verified = Instant.parse("2026-12-09T00:00:00Z");
        var evidence =
            LineageImpactTraversal.EvidenceLevel
                .VERIFIED_RUNTIME;
        var edges = List.of(
            new LineageImpactTraversal.Edge(
                "e-bank-settlement",
                "norm-bank","settlement","prod",
                "A","BANK_SETTLEMENT",
                since,null,evidence,verified,true),
            new LineageImpactTraversal.Edge(
                "e-settlement-finance",
                "settlement","finance-report","prod",
                "A","BANK_SETTLEMENT",
                since,null,evidence,verified,true),
            new LineageImpactTraversal.Edge(
                "e-settlement-risk",
                "settlement","risk-feature","prod",
                "A","BANK_SETTLEMENT",
                since,null,evidence,verified,true),
            new LineageImpactTraversal.Edge(
                "e-risk-model",
                "risk-feature","risk-model","prod",
                "A","BANK_SETTLEMENT",
                since,null,evidence,verified,true),
            new LineageImpactTraversal.Edge(
                "e-gateway-api",
                "norm-gw","payment-api","prod",
                "A","PAYMENT_GATEWAY_A",
                since,null,evidence,verified,true)
        );

        var request = new LineageImpactTraversal.Request(
            "norm-bank", "prod",
            "A", "BANK_SETTLEMENT",
            Instant.parse("2026-12-10T01:10:00Z"),
            10, 100, true);

        var report =
            LineageImpactTraversal.findCandidateConsumers(
                request, edges,
                Set.of(
                    "finance-report",
                    "risk-model",
                    "payment-api"));

        check(report.traversalComplete(),
                "Unexpected partial traversal");
        check(report.candidateConsumers()
                .containsKey("finance-report"),
                "Finance dependency not found");
        check(report.candidateConsumers()
                .containsKey("risk-model"),
                "Risk dependency not found");
        check(!report.candidateConsumers()
                .containsKey("payment-api"),
                "Unrelated gateway API falsely traversed");

        var insufficient = new LineageImpactTraversal.Request(
            "norm-bank","prod","A","BANK_SETTLEMENT",
            request.graphAsOf(),
            1,100,false);
        var partial =
            LineageImpactTraversal.findCandidateConsumers(
                insufficient,edges,Set.of("risk-model"));
        check(!partial.traversalComplete(),
                "Depth-limit must not imply complete reachability");
        check(!partial.consumerInventoryComplete(),
                "Unknown consumer inventory was hidden");

        System.out.println("Lineage traversal checks passed");
    }
}
~~~

**Expected:** `finance-report` and `risk-model` appear in **candidate impact paths**; `payment-api` has no path in the fixture. This test does not establish that they read the faulty snapshot. With `maxHops=1`, traversal truncates while downstream edges remain; `partial` must report `traversalComplete=false`, never “risk-model is safe”.

### 20.4. Unit/Property Tests to Add

- Reordering edges yields the same **candidate set**, modulo display path ordering.
- Duplicate identical edges do not inflate **distinct consumer count**, even with extra paths; deduplicate edge IDs at ingestion.
- Edges from another tenant never appear; missing tenant/source scope forces `allEdgesVerified=false`.
- Edges valid only after as-of do not create historical consumer dependencies.
- An edge with `valid_to=as_of` is inactive due to half-open intervals.
- A cycle `A→B→C→A` terminates cleanly with a warning.
- Hitting depth/maxStates reports `traversalComplete=false`.
- A consumer missing from the expected inventory sets `consumerInventoryComplete=false`; never conclude zero impact.
- `DISCOVERED` edges prevent marking the path fully verified.
- A consumer reached by two lineage paths counts as **one** when counting distinct impacted consumers.
- A staging alert never traverses production edges across environment boundaries.
- Candidate paths never auto-promote to `EXPOSURE_CONFIRMED`; verified read/refresh evidence is required.

## 21. Runbook: From First Alert to Consumer Recovery

### 21.1. Step 1 — Verify the Measurement Is Grounded

Before attributing root cause, check:

~~~text
alert_id / fingerprint / rule_id / rule_version
asset/node and environment
tenant/source / business period
input/output/source/reference snapshot IDs
expected numerator/denominator and business grain
source registry + manifest state
measurement_state and outcome
evaluation coverage / checker error
raw/evidence access permissions
~~~

If `measurement_state=CHECK_ERROR`, do not claim “the source has 120 bad records” when the checker failed to evaluate. For mandatory rules, set `HOLD/RELEASE_BLOCKED_CHECK_ERROR` and route to platform/checker owners. If one missing key is already confirmed, you may fail immediately, but partial scan status must remain explicit.

### 21.2. Step 2 — Pin Graph, Source, and Data Snapshots

For reproducibility:

~~~text
source_manifest_id
source_snapshot_id
reference_snapshot_id
transformation_build_digest
rule_policy_version
lineage_graph_version
output_candidate_snapshot_id
consumer_active_snapshot_at_detected
consumer_read/refresh evidence window
verification_as_of
~~~

If the source supplies the missing 120 keys mid-investigation, the new snapshot may pass, yet “initially missing 120” must never be erased from the incident. Revalidation must create a new `evaluation_id` with its own source snapshot/correction version.

### 21.3. Step 3 — Analyze Hop by Hop to Verify Cause

For `BANK_KEYSET_COMPLETE`:

1. Reconcile the bank manifest’s expected keyset against ingested **raw bank**.
2. If raw is missing keys, inspect delivered files, offsets, checksums, manifest completeness, quarantine, and producer vs ingestor logs.
3. If raw is complete, inspect **normalized bank**: parsing, null/type checks, filter predicates, canonicalization, dedup/merge, and revision policies.
4. If normalized is complete, inspect **settlement join**: reference snapshot, tenant/source keys, valid time, join fanout/orphan policies.
5. If settlement candidate is valid yet consumer output is wrong, inspect **publish pointer, materialized view, refresh, and consumer SQL/query**.
6. Mark `first_confirmed_bad_hop` with input/output keyset evidence while keeping **uneliminated hypotheses** open.

Under valid quarantining, `raw 1,000 → accepted 880` can be legitimate if 120 records violate rules. Hence **decision partition coverage** is required before treating row reduction as transform loss.

### 21.4. Step 4 — Build the Consumer Impact Matrix

| Consumer | Potential dependency? | Verified use of affected snapshot? | Business action |
| --- | --- | --- | --- |
| Finance report | Has table-level path. | No: read evidence is S1 only. | Keep S1; check deadline/freshness. |
| Risk model | Has field/feature path. | Unknown: insufficient read evidence. | Hold feature refresh/training; owner checks input version. |
| Payment API | No path in current graph. | Needs independent graph inventory check. | Do not page as confirmed affected; track metadata gap. |
| Unregistered extract | Unknown: in inventory, missing graph node. | Unknown. | Catalog owner investigates; do not declare safe. |

**Never** send the same “your data is wrong” message to all four. Distinguish `POTENTIAL, EXPOSED, BLOCKED, UNKNOWN` with tailored actions.

### 21.5. Step 5 — Stay Safe During Remediation

If the candidate is unpublished:

- Keep the **last-known-good snapshot**; never push a bad publish to hit a dashboard deadline.
- Quarantine/hold invalid records and preserve raw/evidence per privacy policy.
- Fix source ingestion, transformation, or reference data only within authorized scope.
- Rerun source completeness, keyset, per-key, join, totals, all six DQ dimensions, and expected mandatory rules.
- Publish a **new** candidate with version attestation rather than mutating a snapshot treated as immutable.

If the candidate was already published:

- Record **first exposure** and verified impacted consumer reads.
- Halt/limit further distribution; choose data pointer rollback/restatement or business remediation per use case.
- Notify consumer owners; trigger cache invalidation/refresh/model retraining where warranted.
- If external payments/emails already executed, data rollback does not undo them; reconcile provider/operation ledgers and approve compensation.

### 21.6. Step 6 — Verify Downstream Recovery

Never close an incident simply because the source keyset recovered. Require:

~~~text
source corrected and authoritative manifest COMPLETE
raw -> normalized -> curated per-hop checks verified
all mandatory rule executions completed and PASS/approved NA
candidate output snapshot published under governance gate
consumer refresh/read confirmed if required
no stale bad cache/feature/model remains
business report restated/annotated if necessary
historical timeliness breach retained if late
notification/acknowledgment and audit complete
~~~

A model trained on faulty features may require evaluation/retraining; fixing the feature table today **does not fix yesterday’s model artifact**. Likewise, an exported PDF or emailed financial report may need a versioned restatement notice; updating a database view alone is insufficient.

### 21.7. Closing Incidents with Multi-Faceted Outcomes

~~~text
technical_remediation = COMPLETED
data_quality_revalidation = PASS
consumer_exposure = NOT_CONFIRMED / CONFIRMED
consumer_recovery = COMPLETED / PENDING
business_impact = UNKNOWN / CONFIRMED / NONE_WITH_EVIDENCE
historical_SLA_breach = TRUE/FALSE
privacy_review = CLEARED / HOLD
final_incident_state = ...
~~~

Never mark `CLOSED` while mandatory consumer recovery remains pending or suppressed data remains unhandled. An **authorized owner** must formally accept any residual risk where policy permits.

## 22. Managing Source Corrections, Replays, and Historical Versions

### 22.1. Source Corrections Change Alert Impact Over Time

Suppose on Dec 10 the bank supplies the missing 120 IDs:

~~~text
EVAL-1, source S1:
  expected 1000, observed 880
  COMPLETE / FAIL
  candidate settlement S2 blocked

EVAL-2, corrected source S2:
  expected 1000, observed 1000
  COMPLETE / PASS
  candidate settlement S3 under revalidation
~~~

Do not delete `EVAL-1`. It remains truth for source snapshot S1; the alert may transition to `RESOLVED_AFTER_REVALIDATION`, while deadline consumer impact stays tracked separately.

### 22.2. Replays Require Event and Business-Operation Idempotency

A Kafka receipt may replay after an uncommitted offset:

~~~text
physical receipt key: topic/partition/offset
logical data event: tenant/source/event_id/revision
business operation: tenant/operation_type/operation_id
DQ case identity: event version + rule/policy/scope
alert evaluation: asset/rule/scope/snapshot/evaluation_id
~~~

Never use an alert ID as a payment provider idempotency key, and never rely solely on `event_id` against double-charging when distinct events map to the same business operation. Use inbox/outbox patterns, unique constraints, stable operation tokens, side-effect ledgers, and provider reconciliation.

### 22.3. Distinguishing Code Rollback from Data and Consumer Rollback

| Action | Scope | Things that do not automatically change |
| --- | --- | --- |
| Roll back transform code | Pipeline build. | Published serving snapshots; materialized caches. |
| Roll back active data pointer | Data product active snapshot. | External API/payment side effects; emailed reports. |
| Recompute/restate dataset | New corrected output version. | Historical SLAs and past audit timelines. |
| Refresh consumer dashboard | Dashboard/cache. | Previously trained models or exported PDFs. |
| Retrain/re-evaluate model | New model artifact. | Decisions/scores already emitted earlier. |

A practical alert–lineage system must specify **which downstream artifacts require remediation**, not merely list consumer IDs.

### 22.4. Timeliness As-Of and “Impact Cleared” Are Not the Same

If 120 bank IDs arrive at 10:00 past an 08:00 settlement deadline:

- Current keyset coverage reaches 100% after backfill.
- Historical `on_time_at_08:00` remains FAIL.
- Finance reports may have missed cutoff; owner must evaluate restatement.
- Risk model training may run late; feature as-of must be recorded.
- The alert may mark **source recovered**, while the **consumer timeliness incident** stays open.

Never treat “alert turned green” as proof every consumer recovered.

## 23. Security, Data Permissions, and Disclosure

### 23.1. Lineage Is Sensitive Metadata

Graphs reveal which systems process health, payment, identity, or customer data; table/field names and dependency edges themselves can be sensitive internal metadata. Therefore:

- Restrict graph/alert visibility by tenant, asset, intended usage, and need-to-know.
- Never allow tenant A users to browse tenant B sources across a shared intermediate dataset.
- Redact/hash IDs per policy; predictable hash keys are still vulnerable to dictionary probing.
- Sign/audit modifications to lineage edges and consumer registrations; prevent developers from editing the graph to evade incident routing.
- External notifications must carry only actionable context without exposing internal sources/PII.
- Audit who viewed evidence, updated consumer impact states, and approved releases.

### 23.2. Do Not Leak Faulty Records in Notifications

Safe notification template:

~~~text
Severity: HIGH
Finding: 120/1000 expected bank operation IDs missing
Asset: settlement_daily
Scope: tenant A, business date 2026-12-09
Data status: candidate blocked, active S1 retained
Potential consumers: finance_report, risk_model
Exposure: not confirmed / under investigation
Evidence: secure-ref:incident/INC-09
Action: verify source delivery and consumer deadline
~~~

**Never** post raw bank operation IDs, account details, settlement payloads, customer emails, or tokens into shared Slack/email channels. When a finance owner must inspect specific operations, provide an ACL-protected restricted evidence query.

### 23.3. Governance Can Legitimately Alter Consumer Impact Paths

If privacy erasure/suppression takes effect prior to replay, expected output **must change per permissions**, even if pure business logic would regenerate the same rows. Never enforce “bitwise-identical replay” at the cost of re-emitting prohibited data.

If a consumer loses permission for a field, the graph may retain the **historical record** for auditing while closing the active usage edge’s validity window. Separate **historical lineage** from **permitted active dependencies**.

### 23.4. Critical Incidents

A `DUPLICATE_PAYMENT_EFFECT` alert evidenced by a provider ledger must route to authorized finance/security/incident owners, yet **must never auto-cancel/refund solely from a graph traversal**. Financial remediation is a governed business action requiring protocol and approval. Graphs scope impact; they do not bypass authorization boundaries.

## 24. Monitoring Lineage for Batch and Streaming

### 24.1. Batch: Manifests, Cutoffs, and Source States

For batch pipelines, the expected-source registry needs:

~~~text
required_source:
  tenant = A
  source = BANK_SETTLEMENT
  business_period = 2026-12-09
  expected_manifest_id = manifest-bank-09
  deadline = 2026-12-10 08:00 +07
  required_for_usage = financial_settlement

observed:
  manifest_state = COMPLETE
  expected_keys = 1000
  observed_distinct_keys = 880
  checker_state = COMPLETE
  data_outcome = FAIL
~~~

If both manifest and records are missing, the state is **MISSING_MANIFEST/UNKNOWN**; do not call it complete-zero or default expected=0. Only when a `COMPLETE` manifest confirms 0 keys under valid authority and scope is an empty output **COMPLETE_ZERO**, with 0/0 error rate recorded as N/A.

### 24.2. SQL: Expected-Source Grid Catching Silent Sources

~~~sql
WITH required_sources(
    tenant_id, source_system, business_date,
    required_for_usage
) AS (
    VALUES
      ('A','PAYMENT_GATEWAY_A',DATE '2026-12-09',
       'financial_settlement'),
      ('A','BANK_SETTLEMENT',DATE '2026-12-09',
       'financial_settlement')
),
manifest_status(
    tenant_id, source_system, business_date,
    manifest_state, expected_key_count
) AS (
    VALUES
      ('A','PAYMENT_GATEWAY_A',DATE '2026-12-09',
       'COMPLETE',1000::BIGINT),
      ('A','BANK_SETTLEMENT',DATE '2026-12-09',
       'COMPLETE',1000::BIGINT)
),
observed_keys(
    tenant_id, source_system, business_date,
    observed_distinct_keys
) AS (
    VALUES
      ('A','PAYMENT_GATEWAY_A',DATE '2026-12-09',
       1000::BIGINT),
      ('A','BANK_SETTLEMENT',DATE '2026-12-09',
       880::BIGINT)
)
SELECT
    r.source_system,
    m.manifest_state,
    m.expected_key_count,
    o.observed_distinct_keys,
    CASE
      WHEN m.source_system IS NULL
        THEN 'MISSING_MANIFEST'
      WHEN m.manifest_state <> 'COMPLETE'
        THEN 'MANIFEST_NOT_FINAL'
      WHEN m.expected_key_count IS NULL
        THEN 'UNKNOWN_EXPECTED'
      WHEN o.source_system IS NULL
        THEN 'NOT_OBSERVED_NEEDS_CHECK'
      WHEN m.expected_key_count = 0
       AND o.observed_distinct_keys = 0
        THEN 'COMPLETE_ZERO_WITH_MANIFEST'
      WHEN o.observed_distinct_keys
           <> m.expected_key_count
        THEN 'COUNT_MISMATCH'
      ELSE 'COUNTS_MATCH_KEYSET_NOT_YET_PROVEN'
    END AS source_measurement_hint
FROM required_sources AS r
LEFT JOIN manifest_status AS m
  ON m.tenant_id = r.tenant_id
 AND m.source_system = r.source_system
 AND m.business_date = r.business_date
LEFT JOIN observed_keys AS o
  ON o.tenant_id = r.tenant_id
 AND o.source_system = r.source_system
 AND o.business_date = r.business_date
ORDER BY r.source_system;
~~~

**Expected:** bank = `COUNT_MISMATCH`, gateway = `COUNTS_MATCH_KEYSET_NOT_YET_PROVEN`. The query cannot prove the exact IDs match; verify **expected keysets/checksums** and canonical business identities. When a source is completely absent, `LEFT JOIN` retains the expected row, whereas `INNER JOIN` drops silent sources from reports.

### 24.3. Streaming: Offsets and Watermarks Do Not Replace Business Completeness

Streaming uses:

~~~text
topic/partition/offset + physical receipt identity
event_id/source_revision + logical business identity
event_time / processing_time / ingestion_time
watermark / allowed lateness
reference snapshot/as-of
consumer checkpoint, last read snapshot
window finality + retractions/restatement
~~~

`Kafka consumer lag=0` means the consumer caught up with available broker offsets, **not** that the bank producer emitted every business event or that join parents arrived. A completely dead source can yield **0 consumed events, lag=0**, while business contracts still expect heartbeats/manifests.

### 24.4. Event-Time Windows and Downstream Notifications

For a 10-minute risk-feature window:

~~~text
window event_time: [09:00,09:10)
allowed lateness: 5 minutes
watermark currently: 09:12
expected window finality: after 09:15
parent bank source: still PENDING
~~~

At 09:12, a missing parent can be `PENDING`; do not page consumers claiming confirmed data errors. Once past finality or authoritative manifest with keys still missing, the rule turns `COMPLETE/FAIL`. When a late correction arrives at 09:20, create a new evaluation/revision and assess feature refresh without overwriting historical readiness.

### 24.5. Many Forms of “Consuming Data”

Consumer exposure occurs through:

- Direct API queries against published snapshots.
- Auto-refreshing dashboards or users opening stale caches.
- CSV/PDF/BI extracts copying data outside the warehouse.
- Model training runs or batch feature materialization.
- Reverse ETL/webhooks pushing records to partner systems.
- Automated downstream alerting/decision rules.

Warehouse query logs cannot track all **externalized exports**; pair an owner/asset inventory with multi-system access/event logging under clear security and retention policies.

## 25. SQL: Checking Mandatory DQ Rules and Linking Consumers

### 25.1. Rules That Failed to Run Must Surface as Gaps

~~~sql
WITH expected_rules(
    asset_id, rule_id, policy_version, mandatory
) AS (
    VALUES
      ('normalized_bank','SOURCE_MANIFEST',
       'DQ-POLICY-v3',TRUE),
      ('normalized_bank','BANK_KEYSET_COMPLETE',
       'DQ-POLICY-v3',TRUE),
      ('normalized_bank','AMOUNT_RECONCILIATION',
       'DQ-POLICY-v3',TRUE),
      ('normalized_bank','OPTIONAL_DESCRIPTION',
       'DQ-POLICY-v3',FALSE)
),
rule_results(
    asset_id, rule_id, policy_version,
    measurement_state, outcome
) AS (
    VALUES
      ('normalized_bank','SOURCE_MANIFEST',
       'DQ-POLICY-v3','COMPLETE','PASS'),
      ('normalized_bank','BANK_KEYSET_COMPLETE',
       'DQ-POLICY-v3','COMPLETE','FAIL'),
      ('normalized_bank','AMOUNT_RECONCILIATION',
       'DQ-POLICY-v3','CHECK_ERROR','UNKNOWN')
)
SELECT
    e.rule_id,
    COALESCE(r.measurement_state,'MISSING_RESULT')
      AS measurement_state,
    COALESCE(r.outcome,'UNKNOWN') AS outcome,
    CASE
      WHEN r.rule_id IS NULL
        THEN 'MISSING_RESULT'
      WHEN r.measurement_state <> 'COMPLETE'
        THEN 'INCOMPLETE_VERIFICATION'
      WHEN r.outcome = 'PASS'
        THEN 'VERIFIED_PASS'
      ELSE 'NON_PASS'
    END AS gate_state
FROM expected_rules AS e
LEFT JOIN rule_results AS r
  ON r.asset_id = e.asset_id
 AND r.rule_id = e.rule_id
 AND r.policy_version = e.policy_version
WHERE e.mandatory
ORDER BY e.rule_id;
~~~

Here `SOURCE_MANIFEST=PASS`, `BANK_KEYSET_COMPLETE=FAIL`, and `AMOUNT_RECONCILIATION=CHECK_ERROR/UNKNOWN`. Never lump confirmed keyset FAILs with technical checker errors into invalid-data counts, nor drop unexecuted rules from dashboards.

### 25.2. Conditionally Routing Alerts to Owner Channels

~~~sql
SELECT
    c.consumer_node_id,
    n.logical_name,
    c.criticality,
    c.owner_team,
    c.oncall_route,
    c.active_input_snapshot_id,
    c.contract_deadline,
    c.usage_evidence_level
FROM dq_consumers AS c
JOIN dq_nodes AS n
  ON n.node_id = c.consumer_node_id
WHERE c.consumer_node_id IN (
    'finance-report', 'risk-model'
)
ORDER BY
    CASE c.criticality
      WHEN 'CRITICAL' THEN 1
      WHEN 'HIGH' THEN 2
      WHEN 'MEDIUM' THEN 3
      ELSE 4
    END, c.consumer_node_id;
~~~

This query fetches routes for the **two potential consumers** identified by traversal, without assuming exposure. In production, the `IN (...)` list must originate from **scope-checked verified impact traversal** under ACLs; never pass unvalidated IDs from untrusted payloads.

### 25.3. Graph and Rule Coverage Belong Beside DQ Results

Recommended dashboard row:

~~~text
asset: normalized_bank
business_date: 2026-12-09
DQ measurement: COMPLETE/FAIL
expected_keys: 1000
observed_keys: 880
expected_rules: 3
completed_rules: 2
technical_check_errors: 1
lineage graph: L-v3
graph_traversal: COMPLETE (within registered graph)
consumer_inventory: INCOMPLETE (one expected consumer absent)
potentially_impacted_consumers: 2 registered
confirmed_exposed_consumers: UNKNOWN / needs read evidence
release: BLOCKED
~~~

Never place `consumer_count=2` next to “2 broken systems” when only two dependency paths exist. Label `potentially_impacted` vs `confirmed_exposed` explicitly.

### 25.4. SQL: Pinpointing Missing/Extra Keys and Per-Hop Changes

Reference model comparing verified manifest IDs against normalized output IDs:

~~~sql
WITH expected_bank_ids(
    tenant_id, bank_operation_id
) AS (
    VALUES
      ('A','B001'),
      ('A','B002'),
      ('A','B003'),
      ('A','B004')
),
normalized_bank_ids(
    tenant_id, bank_operation_id
) AS (
    VALUES
      ('A','B001'),
      ('A','B002'),
      ('A','B004'),
      ('A','X999')
),
missing AS (
    SELECT * FROM expected_bank_ids
    EXCEPT SELECT * FROM normalized_bank_ids
),
extra AS (
    SELECT * FROM normalized_bank_ids
    EXCEPT SELECT * FROM expected_bank_ids
)
SELECT 'MISSING' AS state, * FROM missing
UNION ALL
SELECT 'EXTRA' AS state, * FROM extra;
~~~

Expected: `MISSING B003` and `EXTRA X999`. Identical counts of 4 still conceal mismatched keysets. Note that `EXCEPT` strips multiplicity; where valid duplicates exist, use bag/multiset comparisons (`EXCEPT ALL`) or `GROUP BY` counts per grain. To locate the **first bad hop**, run the equivalent check on raw and normalized under the same source snapshot and authorized exclusions, then compare results.

### 25.5. SQL: Checking Verified Read Evidence

~~~sql
SELECT
    c.consumer_node_id,
    c.active_input_snapshot_id,
    r.input_snapshot_id AS actually_read_snapshot,
    r.read_at,
    r.field_paths,
    r.evidence_ref
FROM dq_consumers AS c
JOIN dq_consumer_reads AS r
  ON r.consumer_node_id = c.consumer_node_id
WHERE c.consumer_node_id = 'finance-report'
  AND r.verified
ORDER BY r.read_at DESC;
~~~

The fixture shows `finance-report` read `SETTLEMENT-S1`. If the affected candidate is `SETTLEMENT-S2`, this query **does not confirm S2 was read**. Still, assess **logging coverage**, query caches, and external exports; absence of an S2 read row in a test table does not prove S2 was never accessed outside audited logging.

## 26. Common Alert–Lineage–Consumer Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Alerts contain only rule name and error count. | Source, snapshot, grain, owner, and impact unknown. | Alert envelope with scope, version, expected/observed, evidence. |
| Using physical `COUNT(*)` for business keyset completeness. | Retries mask missing IDs. | Distinct logical IDs vs authoritative manifest/keyset. |
| Scanning only sources that have rows. | Silent sources vanish from dashboards. | Expected-source registry + left join. |
| Assuming no alerts means healthy data. | Checkers may never have run. | Expected mandatory rule instances, `CHECK_ERROR`/`MISSING_RESULT`. |
| Treating `CHECK_ERROR` as confirmed invalid data. | Fake defect counts, misrouted owners. | Separate measurement state and data outcome. |
| Treating checker timeouts as PASS due to zero violations. | Unsafe releases. | `HOLD`/`BLOCK` for mandatory checks. |
| Filtering consumers by field using table-level lineage only. | False-negative impact. | Verified field-level mappings or `UNKNOWN_FIELD_COVERAGE`. |
| Concluding source is at fault solely from graph edge. | Misattributed root cause. | Per-hop reconciliation and first confirmed bad hop. |
| Applying “latest” graph to historical snapshots. | False paths, wrong owners. | Versioned/as-of lineage and deployment digests. |
| Ignoring tenant/source/environment during traversal. | Cross-tenant impact/metadata leak. | Scope binding and ACLs. |
| Treating NULL edge scope as “verified all tenants”. | False confidence. | Explicit wildcard vs unknown semantics and verification level. |
| Building graphs strictly from registered assets. | Unregistered consumers stay invisible. | Expected consumer inventory and coverage metrics. |
| Unbounded traversal on cyclic graphs. | Infinite loops, CPU/memory exhaustion. | Cycle guards and hop/state/path budgets. |
| Reporting truncated traversals as “no impact”. | Severe false negatives. | `PARTIAL_TRAVERSAL` and metadata gap alerts. |
| Counting graph paths as impacted consumers. | Inflated blast radius. | Distinct consumer IDs per state. |
| Treating lineage reachability as proof of exposure. | Unfounded “your data is wrong” alerts. | Verified consumer read/refresh snapshots. |
| Treating missing read logs as “not read”. | Blind to exports, caches, off-platform access. | Track access-log coverage + inventory; UNKNOWN when lacking. |
| Blocking candidates without alerting consumer SLAs. | Consumers stall on overly stale last-known-good. | Track correctness and timeliness impact concurrently. |
| Consumer read S1 while alert hits S2, labeled EXPOSED. | Wrong snapshot context. | Join actual consumed snapshot IDs. |
| Setting impact=NONE after quarantine without measuring output. | Unknown whether sanitized output is right. | Verify transformation/quarantine decisions. |
| Every upstream alert pages all downstream consumers. | Alert fatigue, wrong responders. | Candidate impact + usage/severity/owner routing. |
| Paging source owners without notifying financial consumers. | Business deadlines missed. | Multi-workstream incident routing. |
| Correlating alerts purely by timestamp proximity. | Merges unrelated defects; loses child incidents. | Source/scope/path evidence; separate hypothesis from confirmation. |
| Fingerprints omit tenant/period. | Merges incidents across customers. | Versioned, scope-aware fingerprints. |
| Fingerprints include evaluation ID. | Retries spam dozens of pages. | Separate fingerprint from evaluation attempts. |
| Deduplicating by deleting rule evaluations. | Breaks auditability, distorts metrics. | Immutable evaluations; group pages separately. |
| Unversioned alert rules/policies. | Cannot explain historical quality shifts. | Version rules/policies with effective dates. |
| Overwriting old FAILs when source correction PASSes. | Erases historical reality. | New evaluation/snapshot plus resolution timeline. |
| Letting backfills overwrite historical `ready_at`. | Fabricates SLA compliance. | Preserve deadline as-of and restatement events. |
| Rolling back only code when data is corrupt. | Bad serving data/exports/models persist. | Manage data promotion and consumer recovery separately. |
| Assuming data pointer rollback undoes external payments. | Duplicate charges/side effects remain. | Provider ledger reconciliation and stable operation keys. |
| Using source event ID alone for business-effect uniqueness. | Distinct events may map to one operation. | Contract-defined business operation keys. |
| Alert bots post raw identifiers and payloads. | PII/secrets leak into chat/email. | Opaque evidence refs, ACLs, and redaction. |
| Treating lineage metadata as public. | Exposes sensitive data architectures. | Metadata access controls and audits. |
| Assigning CRITICAL severity purely by path count. | Misjudges real business risk. | Weight by usage, confirmed exposure, and hard-gate policies. |
| Letting high quality scores offset duplicate payment captures. | Hazardous releases. | Independent critical hard gates. |
| Closing incidents as soon as source data PASSes. | Consumers keep broken caches/models/reports. | End-to-end consumer recovery verification. |
| Leaving quarantine cases without owners/SLAs. | Unresolved backlogs pile up silently. | Case lifecycle, escalation, and evidence. |
| Ignoring alert-router/lineage-collector health. | Blind monitoring shows green dashboards. | Monitoring-of-monitoring. |
| Allowing stale metadata without degrading state. | Misrouting and false-negative impact. | `verified_at` SLAs per edge and consumer type. |
| Ignoring privacy erasures during replay. | Prohibited records get re-published. | Governance gates before reprocess/publish. |

## 27. Boundary Test Case Suite

Each test should specify **precondition, input snapshot/graph version, expected measurement state, and evidence**. The suite covers **negative tests** (intentional faults), **chaos tests** (dropped checkers/metadata/transport), and **consumer-impact checks**. Never execute mutations capable of triggering real financial transactions in production.

### 27.1. Group A — Quality Measurement and Source Data (T01–T15)

| Case | Scenario | Expected outcome |
| --- | --- | --- |
| **T01** | Bank manifest expects 1,000 IDs; normalized has 880. | `COMPLETE/FAIL`, missing=120, coverage=88%. |
| **T02** | Gateway has 1,000 logical IDs yet 1,020 receipts from retries. | Logical coverage 100%; never report 102% completeness. |
| **T03** | Required bank source has zero rows and no manifest. | `MISSING_MANIFEST/UNKNOWN`; not `complete-zero`. |
| **T04** | Authoritative `COMPLETE` manifest expects 0, output has 0. | `COMPLETE_ZERO`; 0/0 error rate is N/A. |
| **T05** | Expected `{B001,B002,B003}`, observed `{B001,B002,X999}`. | Missing B003 and extra X999 despite equal counts. |
| **T06** | Raw holds all IDs; normalized drops 120 during filtering. | First confirmed bad hop raw→normalized absent valid exclusions. |
| **T07** | Raw has 880 while manifest expects 1,000. | Investigate producer/transport/ingestion before blaming source owner alone. |
| **T08** | Raw 1,000, accepted 880, valid quarantine 120. | Do not call missing; verify decision partition and usable coverage. |
| **T09** | Amount rule checker times out. | `CHECK_ERROR/UNKNOWN`, not confirmed amount-invalid. |
| **T10** | Mandatory DQ rule produces no result. | `MISSING_RESULT`, release `HOLD`, report coverage gap. |
| **T11** | Profiler halts after finding one missing key. | Confirmed FAIL + partial scan; do not report total missing=1. |
| **T12** | Source manifest `PENDING` before deadline. | `PENDING/UNKNOWN`; do not page confirmed completeness failure. |
| **T13** | Per-key E100 amount −100, E102 +100. | Aggregate matches yet per-key accuracy FAILs. |
| **T14** | Two current rows share logical ID after retry. | Uniqueness FAIL at current grain. |
| **T15** | `bank_operation_id` and `payment event_id` differ in grain. | Do not compare IDs/receipts directly; apply business mapping. |

### 27.2. Group B — Graph and Consumer Impact (T16–T30)

| Case | Scenario | Expected outcome |
| --- | --- | --- |
| **T16** | Alert at `norm-bank`, fixture graph. | Candidate paths to `finance-report` and `risk-model`. |
| **T17** | `payment-api` reads only `norm-gw`. | Unreachable from bank branch; still verify inventory completeness. |
| **T18** | Edge scoped to tenant B while alert is tenant A. | Never traverse cross-tenant edges. |
| **T19** | Edge `valid_from` is after alert as-of. | Ignore future edges in historical evaluation. |
| **T20** | Edge `valid_to = alert_as_of`. | Inactive under half-open interval. |
| **T21** | Graph contains cycle `A→B→C→A`. | Traversal halts cycle cleanly and logs warning. |
| **T22** | `maxHops=1` while consumer lies 3 hops away. | `PARTIAL_TRAVERSAL`; never proclaim consumer safe. |
| **T23** | Graph has 10,000 paths with `maxStates=100`. | Bounds enforced; report partial status and coverage gap. |
| **T24** | One consumer reachable via three paths from an alert. | Count 1 distinct consumer; preserve all 3 evidence paths. |
| **T25** | Consumer uses only `payment_status`; alert on bank-match. | Do not exclude or confirm impact without verified field mapping. |
| **T26** | `INFERRED` edge lies between source and consumer. | Candidate path returned with `allEdgesVerified=false`. |
| **T27** | Edge verified 60 days ago under 14-day freshness policy. | `STALE_EDGE_EVIDENCE`; trigger re-verification. |
| **T28** | Expected consumer `unregistered-extract` lacks catalog node. | `MISSING_CATALOG_NODE`; never report “0 consumers”. |
| **T29** | Consumer reading S1; defect sits in candidate S2. | Not confirmed S2 exposure; evaluate timeliness impact. |
| **T30** | Consumer read log confirms reading faulty published S2 + affected fields. | `EXPOSURE_CONFIRMED` and escalation. |

### 27.3. Group C — Alerts, Ownership, and Orchestration (T31–T45)

| Case | Scenario | Expected outcome |
| --- | --- | --- |
| **T31** | Same alert fingerprint/evaluation retried three times. | No duplicate pages; retain attempt evidence. |
| **T32** | Same rule and date across different tenants. | Never merge incidents across missing tenant keys. |
| **T33** | Source correction creates a new snapshot. | New evaluation preserving prior FAIL audit trail. |
| **T34** | 4 downstream alerts share verified symptom/cause. | Group into candidate incident while retaining child rule results. |
| **T35** | API latency alert fires during bank outage with unrelated graph. | Do not auto-group solely on timestamp proximity. |
| **T36** | Critical duplicate capture found alongside open bank warning. | Separate critical incident or escalation; never suppress. |
| **T37** | Source owner lacks an on-call route. | `OWNER_ROUTE_GAP` plus fallback escalation. |
| **T38** | Finance consumer deadline nears while candidate is on `HOLD`. | Notify freshness risk even without bad-data exposure. |
| **T39** | `risk_model` has registered dependency without read logs. | `POTENTIAL`/`UNKNOWN`, never `EXPOSED`. |
| **T40** | `finance_report` verified as having refreshed affected S2. | Exposure confirmed; consumer owner notified. |
| **T41** | Model trained on faulty features. | Dedicated remediation of model artifacts/decisions after data fix. |
| **T42** | Incident created yet notification delivery failed. | Delivery pending/escalate; never mark acknowledged. |
| **T43** | Alert suppression expires. | Restore routing per policy while retaining waiver audit. |
| **T44** | Rule policy changes mid-incident. | Re-evaluate with versions; never confuse policy drift with data fix. |
| **T45** | Incident correlation service goes down. | Do not drop hard-gate incidents; use fallback routing and emit `CHECK_ERROR`. |

### 27.4. Group D — Recovery, Security, and History (T46–T60)

| Case | Scenario | Expected outcome |
| --- | --- | --- |
| **T46** | Bank backfills 120 IDs past deadline. | Current completeness can PASS; historical on-time remains FAIL. |
| **T47** | Source fixed and candidate PASSes, yet consumer cache holds faulty S2. | Consumer recovery incident remains open. |
| **T48** | Roll back active pointer to S1 after duplicate payment effects. | Data pointer does not undo provider effects; reconcile externally. |
| **T49** | Outbox emits, crashes before ACK, broker redelivers. | Stable event/operation IDs prevent duplicate effects. |
| **T50** | Provider times out after potentially capturing payment. | `UNKNOWN_EFFECT`; never retry with a brand-new token. |
| **T51** | Consumer misses deadline while holding last-known-good S1. | Timeliness incident despite no wrong-value exposure. |
| **T52** | Alert bot posts raw bank IDs and PII into shared chat. | Privacy/security violation; redact and audit access. |
| **T53** | Tenant A user queries tenant B graph nodes. | Access blocked/audited; zero metadata leakage. |
| **T54** | Erasure takes effect before replay. | Suppress prohibited records even if valid in prior snapshot. |
| **T55** | Graph updated post-incident without preserving history. | `LINEAGE_VERSION_GAP`; never rewrite historical paths with current graph. |
| **T56** | Quarantine case lacks owner and SLA. | Lifecycle/ownership gap; escalate. |
| **T57** | Dashboard shows zero invalid count because checker never ran. | `CHECK_ERROR`/mandatory coverage gap; never green. |
| **T58** | 1 confirmed critical wrong business effect in 1M events. | Hard gate and incident despite tiny rate. |
| **T59** | Source DQ PASSes while faulty exported PDF remains unrecovered. | Consumer remediation/restatement stays pending. |
| **T60** | Source fixed and checks PASS, yet consent withdrawn. | Privacy governance still BLOCKs release. |

### 27.5. Essential Mutation Checks

Supplement the tests above with **mutation checks**: delete an edge, flip `tenant_scope`, alter a read snapshot ID, stall a checker, add a duplicate consumer path, age out a policy version, or change a manifest expected count. A strong suite must change outcomes or uncertainty whenever mutations alter underlying evidence.

Tests asserting only that the count of reachable nodes stays constant are too weak: changing a field mapping or consumer snapshot can completely alter impact while keeping node counts unchanged. Assert **paths, scopes, evidence levels, as-of times, read versions, and owner routes** case by case.

## 28. Practice Exercises

### Exercise A — Missing Keyset Alert and Locating the First Bad Hop

A bank source has a `COMPLETE` manifest for 1,000 operation IDs under tenant A, business date 2026-12-09. The `BANK_KEYSET_COMPLETE` evaluator on `normalized_bank` observes only 880 IDs. Two hypotheses:

~~~text
Case H1:
  manifest expected IDs: 1000
  raw_bank IDs:          1000
  normalized_bank IDs:    880
  quarantine IDs:           0

Case H2:
  manifest expected IDs: 1000
  raw_bank IDs:           880
  normalized_bank IDs:    880
  quarantine IDs:           0
~~~

**Prompts:**

1. Compute the missing key count and normalized keyset coverage.
2. Under H1, which hop is the **first confirmed bad hop** if the approved raw→normalized mapping is 1:1 with no filtering?
3. Under H2, can we definitively conclude the bank producer dropped data? What extra evidence is required?
4. If H1 instead had 120 valid quarantine cases, would “120 records were lost” still be accurate?
5. If the source manifest is completely missing, what are the measurement state and outcome?
6. Identify three owners who must engage and their separate responsibilities.
7. Suggest mandatory evidence fields for the incident record.
8. If a post-deadline correction restores 1,000 IDs in raw and normalized, how is the historical SLA updated?

### Exercise B — Lineage Graph and Consumer Impact

Given the graph:

~~~text
bank_source -> raw_bank -> normalized_bank
                                  |
                                  v
                            settlement_daily
                             /         \
                            v           v
                       finance_report  risk_features
                                           |
                                           v
                                       risk_model

payment_source -> normalized_payments -> payment_api
                                  |
                                  +----> settlement_daily
~~~

Alert on `normalized_bank`, tenant A, unpublished snapshot S2; `finance_report` has read settlement S1; `risk_model` only has a registered dependency.

**Prompts:**

1. List the **candidate consumers** reachable from the alert in the graph.
2. Why is `payment_api` outside reachability in this example graph yet still dependent on verifying the expected consumer inventory?
3. Should `finance_report` be labeled `EXPOSURE_CONFIRMED`? Why or why not?
4. Should `risk_model` be labeled confirmed affected?
5. If lineage is table-level only and `finance_report` reads `net_amount` while the defect is on `bank_match_status`, can finance be excluded immediately?
6. If a valid edge `risk_features→normalized_bank` is added creating a cycle, how must traversal protect itself?
7. If the query stops at `maxHops=2` while `risk_model` is 3 hops away, what flag must be attached?
8. Identify consumers facing **timeliness impact** even without reading the faulty snapshot.

### Exercise C — SQL and Java Guards for Graph Metadata

A platform team maintains a PostgreSQL catalog with `dq_nodes`, `dq_edges`, `dq_consumers`, and `dq_consumer_reads`. A traversal job lacks tenant filtering and returns tenant B’s consumer for a tenant A alert. In addition, a 40-day-old `DISCOVERED` edge is treated as VERIFIED, and the inventory omits an external extract consumer.

**Prompts:**

1. Identify the three independent design flaws.
2. Write SQL predicates enforcing tenant, environment, lineage version, and time-effective edges.
3. Explain why an edge with `NULL source_scope` cannot automatically be treated as verified for all sources.
4. Write a `LEFT JOIN` query checking expected consumers against registered nodes.
5. Modify Java traversal logic to return `traversalComplete=false` when truncated by `maxHops` or `maxStates`.
6. If `consumerInventoryComplete=false`, may unseen consumers be assigned `NOT_IMPACTED`?
7. Explain how to store historical/as-of graph versions.
8. Propose two unit-test mutations catching false-negative blast radius errors.

### Exercise D — Correlation, Ownership, and Notifications

An incident generates:

~~~text
A1 raw_bank missing 120/1000
A2 normalized_bank missing 120/1000
A3 settlement bank-match incomplete
A4 risk_model feature stale
A5 payment_api latency high at same timestamp
~~~

Suppose A1–A4 share paths/evidence tied to the bank source, whereas A5 reads only gateway status. Three teams exist: `bank-source`, `data-ingestion`, `risk-ml`, plus a `finance-reporting` team requiring latest settlement before 08:00.

**Prompts:**

1. Which alerts can be provisionally grouped into one incident? What confirms grouping?
2. Why should A5 not be auto-merged solely due to matching timestamp?
3. Design a fingerprint preventing A2 retries from re-paging while keeping tenant B alerts separate from tenant A.
4. Outline appropriate routing tracks for source, pipeline, and consumer owners.
5. Draft a concise notice for the `finance_report` owner while candidate v2 is blocked and they read v1.
6. If A4 indicates stale features before the model’s deadline, what impact type must be reported?
7. If the correlation service fails, what must the monitoring system preserve?
8. List required acknowledgment and audit fields.

### Exercise E — Stream Windows, Silent Sources, and SLAs

A pipeline evaluates event-time window `[09:00,09:10)` with 5 minutes allowed lateness. At 09:12, the bank source has not arrived and shows no heartbeat; at 09:16 there is still no manifest and one checker times out; at 09:20 the source delivers a correction. Consumer `risk_model` requires refresh by 09:18.

**Prompts:**

1. At 09:12, should the system confirm FAIL for missing parent? Why or why not?
2. At 09:16, how should the missing manifest be classified?
3. Does a checker timeout mean “0 invalid”?
4. Does `Kafka lag=0` prove the source delivered completely?
5. How does the 09:20 correction affect current completeness vs historical on-time metrics?
6. `risk_model` did not ingest bad features yet missed its 09:18 refresh deadline: how should its impact be classified?
7. What edge/snapshot window metadata does the graph need to prevent misrouted alerts?
8. Sketch a dashboard showing expected vs observed source, rule, and consumer refresh status.

### Exercise F — Replay, Exports, and Privacy

A financial report was exported to PDF from `SETTLEMENT-S2` before an amount discrepancy surfaced. The data platform fixed the source and published `SETTLEMENT-S3`, yet the PDF had already been emailed to a partner. An outbox event sent before crashing ahead of ACK; a payment provider call timed out. Later, a customer invokes privacy suppression/erasure.

**Prompts:**

1. Once S3 passes, can the `finance_report` incident be closed immediately?
2. Which downstream artifacts must be inventoried?
3. Does switching the warehouse active snapshot update previously exported external artifacts?
4. Which identity keys and ledgers prevent double side effects?
5. What state should the timed-out provider call carry, and why must you never retry with a new idempotency token?
6. Can privacy suppression/erasure legitimately make replay output differ from the original despite identical business inputs?
7. How should alerts and evidence be stored to remain auditable without leaking PII?
8. Who should participate in restatement/compensation/notification decisions?

### Exercise G — Designing a Complete Monitoring System

A data platform operates 50 sources, 200 datasets, 800 consumers, thousands of rule instances, and both batch/stream jobs. Current snapshot:

~~~text
expected mandatory DQ rule instances: 2000
completed mandatory evaluations:       1960
confirmed failed instances:               12
CHECK_ERROR:                               20
PENDING:                                   10
MISSING_RESULT:                            10

expected consumer registrations:         800
registered consumers:                    760
consumers with verified read coverage:   600

alert lineage traversal:
  registered reachable consumers:         35
  confirmed reads of affected snapshot:    4
  traversal reached maxStates cap:       true
~~~

**Prompts:**

1. Compute mandatory evaluation completion coverage.
2. Compute registered consumer coverage and verified read coverage against expected 800.
3. May the platform announce “35 impacted consumers” as confirmed business failures?
4. Assess `traversalComplete` and the risk of undiscovered consumers.
5. Distinguish confirmed failed rule instances, checker errors, pending checks, and missing results.
6. Design appropriate impact states and routing policies.
7. Propose a schema data model plus at least 10 metrics/SLIs and evidence versioning.
8. Outline a 3-tier test plan: unit graph traversal, integration source/consumer inventories, and chaos incident/replay.
9. Name two critical gates that must never be offset by a weighted quality score.
10. Explain how to measure operational effectiveness without naively minimizing total alert count.

## 29. Answer Key and Verification Guide

### Answer A — Provenance and First Bad Hop

1. `1000−880=120 IDs` missing; normalized keyset coverage = `880/1000=88%`, **assuming** expected set and observed identity share the same business grain and the manifest is authoritative. Counts alone do not prove exact keyset match, yet at least 120 are missing if observed unique keys are a subset of expected; if extra keys exist, perform two-way set diff.
2. Under H1, once **raw keyset genuinely matches expected keyset** and the transform is 1:1 with no filters, raw→normalized is the first confirmed hop breaking keyset preservation. Knowing only `COUNT(DISTINCT)=1000` in raw does not prove raw integrity without diffing IDs; run bidirectional `EXCEPT` first.
3. **No.** Losses could occur at the bank producer, broker/file transport, connector ingestion dropping partitions, parser drops, or unfinalized snapshots. Inspect delivery manifests/checksums, raw file refs/offsets, ingest errors, source heartbeats, and raw-vs-manifest IDs.
4. If the 120 current events were **validly quarantined** with reasons, evidence, and policy authority, there may be no **silent drop**. Accepted coverage becomes 88% and **usable completeness falls below threshold**, yet the 1,000/1,000 decision partition stays intact; inspect quarantine IDs rather than counting quarantine as missing.
5. Without a source manifest: `MISSING_MANIFEST` and outcome `UNKNOWN/INCOMPLETE_EXPECTATION`. May stay `PENDING` before deadline or `CHECK_ERROR` on registry failure; never claim FAIL or `COMPLETE_ZERO` without evidence.
6. **Bank source owner** verifies delivery; **ingestion/transform owner** locates the first bad hop; **data quality/settlement steward** adjudicates policy/quarantine and business release. Consumer owners engage where deadlines/impacts apply.
7. `tenant,source,business_date,source_manifest_id,expected_keyset_ref,input/output_snapshot_id,transform_version,policy_version,rule_id,evaluation_id,measurement_state,outcome,missing/extra_count,first_bad_hop_evidence_ref,owner,detected_at,decision,consumer_impact_state`.
8. Emit `EVAL-2` on the corrected source snapshot so current completeness can PASS; preserve historical `on_time_at_deadline=FAIL` if recovered past cutoff. Consumer recovery requires separate verification of refreshes/restatements.

### Answer B — Reachability and Exposure

1. Candidate consumers: **finance_report** and **risk_model** downstream of `normalized_bank→settlement_daily`. Since `risk_features` is a data asset, it is an intermediate node rather than a business consumer. Count distinct consumers across paths.
2. `payment_api` connects only from the gateway branch in the current graph and is thus unreachable from the bank branch. However, the expected inventory may miss an edge or consumer; verify inventory completeness/metadata version before assigning `NOT_IMPACTED_VERIFIED`.
3. **No.** Finance read evidence points to settlement S1, whereas the bank alert affects unpublished candidate S2. Assign `POTENTIAL_DEPENDENCY`/`BLOCKED_BEFORE_USE` once publish gating is verified, while tracking **freshness deadlines**.
4. **No.** `risk_model` only shows a registered dependency without verified read/refresh logs of the affected snapshot, yielding `POTENTIAL/UNKNOWN_EXPOSURE` plus training delay risk.
5. **No.** Table-level paths cannot prove a bank-match defect leaves `net_amount` untouched. Field transformation mappings, join semantics, and per-key output accuracy checks are needed; keep uncertainty open until verified.
6. Maintain a path set/array to avoid revisiting nodes, cap depth/states, and log cycles. Business feedback loops require dedicated graph/version semantics checks without looping infinitely.
7. `PARTIAL_TRAVERSAL` or `traversalComplete=false`; omitting `risk_model` from truncated output never proves independence.
8. `finance_report` faces delayed current-period data while S2 is on `HOLD`; `risk_model` faces delayed feature refresh even without reading faulty data.

### Answer C — Metadata Scopes and Traversal

1. First flaw: **cross-tenant traversal** from missing scope filters; second: **trusting stale/discovered edges as verified**; third: **incomplete consumer inventory** causing false-negative blast radius.
2. Example filter for a selected alert:

   ~~~sql
   SELECT e.*
   FROM dq_edges AS e
   JOIN dq_alerts AS a
     ON a.alert_id = 'alert-bank-09'
   WHERE e.lineage_version = a.lineage_version
     AND e.environment = 'prod'
     AND e.valid_from <= a.detected_at
     AND (
       e.valid_to IS NULL
       OR a.detected_at < e.valid_to
     )
     AND (
       e.tenant_scope IS NULL
       OR e.tenant_scope = a.tenant_id
     )
     AND (
       e.source_scope IS NULL
       OR e.source_scope = a.source_system
     );
   ~~~

   **Note:** NULL scope in this illustration means an edge **is not excluded**, **not** permission/lineage proof across all scopes. Production must clarify NULL=explicit wildcard vs unknown alongside ACLs.
3. NULL may indicate missing metadata rather than an approved wildcard. Traversing an unknown-scope edge produces candidates flagged `scopeVerified=false`, escalates the metadata gap, and avoids calling the path fully verified.
4. Check against an independent expected inventory:

   ~~~sql
   WITH expected_consumer(node_id) AS (
     VALUES ('finance-report'),
            ('risk-model'),
            ('unregistered-extract')
   )
   SELECT x.node_id,
          CASE
            WHEN n.node_id IS NULL
              THEN 'MISSING_REGISTRATION'
            ELSE 'REGISTERED'
          END AS state
   FROM expected_consumer AS x
   LEFT JOIN dq_nodes AS n
     ON n.node_id = x.node_id
    AND n.node_kind = 'CONSUMER';
   ~~~

5. If outgoing edges exist when `maxHops` is hit, set `traversalComplete=false`; similarly if the queue remains non-empty when `maxExpandedStates` exhausts. Return `MAX_HOPS/MAX_STATES` and investigate further for high-risk alerts.
6. **No.** Mark `UNKNOWN_LINEAGE_COVERAGE` or `POTENTIAL` depending on scope. `NOT_IMPACTED_VERIFIED` requires complete graphs, edges, and valid field/snapshot exclusions.
7. Version edges/nodes with half-open effective intervals, deployment/code digests, graph versions, `verified_at`/`observed_at` timestamps, source/output snapshot IDs, and immutable historical graph manifests.
8. Mutation 1 deletes edge `norm-bank→settlement`: traversal yields no paths while the **inventory/coverage check** must flag the gap. Mutation 2 switches tenant A→B or shifts `validFrom` past alert time: traversal must exclude it, retaining uncertainty if coverage is incomplete. Add a third mutation shifting read snapshot S1→S2: only **exposure** changes.

### Answer D — Alert Grouping and Recipients

1. A1–A4 form a **candidate incident group** sharing the bank source/period because paths connect and symptoms align. Confirm grouping after per-hop reconciliation/source evidence, not merely because all four turned red.
2. A5 derives from gateway status and its latency may be API-specific; graph topology and symptoms do not support bank causation. Temporal correlation alone is false causal inference.
3. Include version, environment, tenant, rule ID, asset, business period, source, snapshot/policy, and optional rule instance in the fingerprint while omitting `evaluation_id`. Tenant B gets a distinct fingerprint from tenant A.
4. Bank source owner handles manifest/delivery; ingestion owner inspects raw/normalized transforms; `risk-ml` manages feature refresh/consumer SLA; `finance-reporting` handles deadline/correctness notifications while release owner holds the candidate. An incident commander coordinates critical events.
5. Example: “Tenant A period 12/09: bank keyset 880/1000; candidate settlement S2 is blocked; report currently reads S1 with no confirmed bad-data reads, yet faces risk of missing the 08:00 deadline. Do not consume S2; settlement team is revalidating under evidence secure-ref:INC-09.”
6. Confirmed **timeliness/availability impact** once the deadline passes; never assert wrong-feature exposure without read evidence.
7. Preserve immutable rule evaluations, incident evidence, fallback paging for critical hard gates, and `CORRELATOR_CHECK_ERROR` alerts. Never drop all alerts because grouping failed.
8. `alert_id,incident_id,group_key,owner_route,notification_id,delivery_attempt,status,delivered_at,acknowledged_at,ack_actor,scope/version,evidence_ref,suppression_reason/expiry,escalation_level`.

### Answer E — Windows and Deadlines

1. At 09:12, the 5-minute allowed lateness after 09:10 has not elapsed; missing parent stays `PENDING`, not confirmed orphan prior to finality.
2. At 09:16, past the illustrative 09:15 finality time yet **without a manifest**: classify `SOURCE_NOT_READY/MISSING_MANIFEST` and raise a source SLA breach if policy considers it due. Exact missing business IDs remain unconfirmed absent an authoritative expected set.
3. Timeout equals `CHECK_ERROR/UNKNOWN`, neither `0 invalid` nor confirmed data FAIL.
4. No. `Kafka lag=0` only shows broker messages currently present were read; it cannot prove the producer emitted every business operation.
5. The 09:20 correction can satisfy **current completeness**, while **historical on-time at the 09:18 model refresh deadline** or 09:15 window remains FAIL. Retain both old and new evaluations.
6. `risk_model` experiences a **timeliness breach** despite no confirmed wrong-value exposure. Notify the consumer owner of delayed features and fallback policies.
7. `event_time/window_start/end, watermark, allowed_lateness, source/reference snapshot, graph version, tenant, producer delivery state, consumer feature as-of, last refresh/read`.
8. Display expected vs observed source scopes, manifests/watermarks, keyset checks, mandatory checker completion/errors, graph freshness, candidate vs active snapshots, consumer read/refresh states, and SLA deadlines.

### Answer F — Exports, Side Effects, and Permissions

1. **No.** Passing source/data revalidation does not repair already-exported PDFs or external decisions made on wrong amounts; consumer recovery stays open.
2. PDF exports, BI caches, API responses, email attachments, reverse ETL deliveries, model features/artifacts, and business decisions backed by read evidence.
3. No. Updating a warehouse pointer neither deletes nor replaces previously delivered external copies. Notify owners/recipients and issue versioned restatements per workflow.
4. Transport receipt ID, stable event/version ID, stable outbox message ID, **business operation key**, and provider idempotency/reconciliation ledgers. Never mint a fresh payment operation solely to work around redelivery.
5. `UNKNOWN_EFFECT` whenever a timeout occurs after the provider might have executed the command; query provider/ledger status using the stable token before retrying. A new token risks double charging.
6. Yes. Suppression/erasure may forbid previously valid records from reappearing in current output; “bitwise-identical replay” tests require permission-as-of preconditions and governance overrides.
7. Use opaque refs, redacted reasons/snapshot IDs, scope-bound ACLs, versioned audits, retention rules, and access logs. Keep raw PII out of alerts/pagers.
8. Finance/reporting owner, data product/release owner, source steward, privacy/security owner, and payment ops/provider owner depending on impact; compensation typically needs financial/legal sign-off.

### Answer G — Metrics and Coverage

1. `mandatory_evaluation_coverage=1960/2000=98%`. 40 instances are **incomplete**: 20 `CHECK_ERROR` + 10 `PENDING` + 10 `MISSING_RESULT`. The `12 confirmed fails` sit inside the **1,960 completed**, not added to 40.
2. `consumer_registration_coverage=760/800=95%`; `verified_read_coverage=600/800=75%` against expected inventory; if all 600 sit inside the 760 registered, coverage among registered is `600/760≈78.95%`.
3. **No.** 35 represents **registered reachable candidate consumers** from a bounded graph walk; 4 verified reads only confirm affected snapshot usage across 4 consumers (still needing field/context and business-effect verification). Never claim 35 confirmed wrong business decisions.
4. `traversalComplete=false` due to hitting `maxStates`. Deeper or wider branches may be missed; combined with 40 unregistered consumers and missing read logs, `UNKNOWN_COVERAGE` is severe.
5. `12 confirmed FAIL` are rules with evidenced violations; 20 `CHECK_ERROR` failed to measure; 10 `PENDING` await preconditions; 10 `MISSING_RESULT` lacked evaluations. Never sum them as “52 invalid records”.
6. Use states `POTENTIAL_DEPENDENCY, BLOCKED_BEFORE_USE, EXPOSED_CONFIRMED, UNKNOWN_LINEAGE_COVERAGE, NOT_IMPACTED_VERIFIED`; split technical triage (source/transform owners), business impact (critical consumers), and metadata remediation (catalog owner). Critical source/payment effects require hard gates and an incident commander.
7. Schema needs `nodes,edges,graph_versions,asset_snapshots,source_manifests,expected_rules,rule_results,alerts,incidents,consumer_contracts,consumer_reads,impact_assessments,notifications`. Metrics: required-source coverage, keyset coverage, rule completion, `CHECK_ERROR`, missing results, verified-edge coverage, consumer registration/read coverage, candidate vs exposed consumers, partial traversal rate, alert-to-ACK, alert-to-impact-map, consumer notification delay, last-known-good age, historical SLA, and quarantine backlog.
8. **Unit:** Java graph traversal scope/cycle/cap tests. **Integration:** PostgreSQL fixtures, expected source/consumer inventories, read/snapshot evidence, alert routing. **Chaos:** checker/catalog outage, silent source, delayed events, Kafka redelivery, lost outbox ACK, concurrent publish and corrective replay.
9. Two critical gates: **confirmed duplicate payment effect** and **unapproved privacy/erasure disclosure**. In financial settlement, add source completeness and amount reconciliation hard gates. Weighted scores must never mask a critical breach.
10. Track time-to-detect, time-to-impact-map, notification ACK, coverage of sources/rules/lineage/consumers, investigated false positives, missed critical incidents, recovery time, and historical deadline breaches — never optimize merely for fewer alerts, because silence from broken monitoring is a failure.

## 30. Checklist for Implementing Lineage- and Consumer-Aware Alerting

### 30.1. Source Data and Measurements

- [ ] Maintain an **expected-source registry** per tenant/source/business period/intended usage, not only tables with existing rows.
- [ ] Capture authoritative manifests/checksums/expected keysets or expected counts; distinguish count-level from keyset-level coverage.
- [ ] Give every DQ rule a dimension, grain, numerator/denominator, threshold, policy version, owner, and applicability.
- [ ] Bind input/source/reference/output snapshot IDs and verification-as-of to each measurement.
- [ ] Distinguish **physical receipts, event revisions, current logical keys, business operations, and quarantine cases**.
- [ ] Never use transport retries to inflate business keyset coverage.
- [ ] Record full measurement states: `COMPLETE, PENDING, CHECK_ERROR, PARTIAL_WITH_CONFIRMED_FAIL`.
- [ ] Never convert `CHECK_ERROR/MISSING_RESULT` into `PASS` or confirmed invalid data.
- [ ] Maintain expected mandatory rule instances independently of executed results.
- [ ] Preserve evidenced violations even when scans terminate partially, without fabricating totals.
- [ ] Guard against completely absent sources, permitting `COMPLETE_ZERO` only with manifest confirmation.

### 30.2. Lineage/Provenance Graph

- [ ] Node identities separate logical asset, physical environment, snapshot/version, and consumer.
- [ ] Edge direction upstream→downstream is defined consistently.
- [ ] Record edge types, field paths, transform/code/reference versions, and evidence refs.
- [ ] Track effective intervals `[valid_from,valid_to)`, graph versions, and metadata `verified_at`.
- [ ] Enforce tenant/source/environment scopes; prevent cross-tenant traversal.
- [ ] Give unknown/wildcard scopes distinct semantics; never equate NULL with verified-all.
- [ ] Track verified-runtime/contract/discovered/inferred evidence levels without mislabeling unverified edges.
- [ ] Measure expected node/edge/consumer coverage against an independent inventory.
- [ ] Enforce metadata freshness SLAs per edge type with a catalog owner.
- [ ] Guard traversals with cycle checks, `maxHops`/`maxStates`, and `PARTIAL_TRAVERSAL`.
- [ ] Count consumers reached across multiple paths once in distinct consumer metrics.
- [ ] Retain path/evidence IDs per hop rather than just hop counts.
- [ ] Preserve historical graph/edge snapshots for past incident analysis.

### 30.3. Consumer Contracts and Impact

- [ ] Consumer registrations include type, owner, on-call, intended usage, criticality, and deadline.
- [ ] Capture field/metric dependencies for critical usages or surface table-level uncertainty.
- [ ] Record active input snapshots and verified read/refresh logs before concluding exposure.
- [ ] Track coverage across read logs, exports, caches, and off-platform consumers.
- [ ] Label graph reachability `POTENTIAL`, never promoting to `EXPOSURE_CONFIRMED` without evidence.
- [ ] Evaluate **timeliness impact** separately when consumers miss SLAs waiting on gated candidates.
- [ ] Require decision/operation evidence outside the graph before declaring confirmed business effect.
- [ ] Never convert unknown consumer/path coverage into `NOT_IMPACTED`.
- [ ] Map downstream artifacts needing remediation: reports/caches/exports/models/APIs/features.
- [ ] Require owner sign-off for restatements, retraining, or partner notifications.

### 30.4. Alert Correlation and Incident Routing

- [ ] Alert fingerprints include tenant/source/asset/rule/policy/snapshot/window and version.
- [ ] Evaluation retries do not spam pages while keeping immutable evaluation history.
- [ ] Group keys and incident IDs remain distinct from fingerprints.
- [ ] Correlation uses lineage/symptom/source evidence rather than timestamps alone.
- [ ] Independent critical findings are never suppressed beneath an open upstream warning.
- [ ] Owner routes include primary/backup/on-call SLAs and escalation when unreachable.
- [ ] Maintain parallel tracks for technical investigation, business impact, and metadata uncertainty.
- [ ] Notifications report only verified facts, consumer impact state, and concrete actions.
- [ ] Track notification delivery/ACK; never mark acknowledged on failed delivery.
- [ ] Suppressions/waivers carry scope, approver, reason, and expiration date.
- [ ] Provide safe fallback paths when alert routers, correlators, or catalogs go down.

### 30.5. Recovery, Releases, and Sensitive Data

- [ ] Block promotion of candidates failing mandatory FAIL/`CHECK_ERROR` gates; retain last-known-good.
- [ ] After source/transform fixes, **revalidate hop by hop**, not just final row counts.
- [ ] Backfills create new source/output/evaluation versions without overwriting history.
- [ ] Preserve original deadlines and `ready_at` metrics; never fabricate historical SLA passes.
- [ ] For exposed consumers, verify refreshes, restatements, caches, exports, and model artifacts.
- [ ] Never equate data pointer rollbacks with undoing external financial or email effects.
- [ ] Enforce stable logical/business-operation identities plus inbox/outbox/ledger reconciliation on replay.
- [ ] Evaluate privacy suppressions/erasures prior to replay and publication.
- [ ] Enforce tenant/intended-usage ACLs on lineage/alert/evidence metadata.
- [ ] Keep raw PII, credentials, and full payloads out of notifications.
- [ ] Audit evidence access, impact-verdict updates, and release approvals.
- [ ] Close incidents only once both data revalidation and policy-required consumer recovery finish.

### 30.6. Monitoring the Monitoring System

- [ ] Track SLIs for **expected source coverage**, **mandatory evaluation coverage**, and **consumer inventory coverage**.
- [ ] Monitor verified edge ratios, metadata age, and partial traversal counts.
- [ ] Report candidate vs exposed consumers using **distinct IDs**, not path counts.
- [ ] Track alert-to-ACK and alert-to-impact-map latencies by severity.
- [ ] Monitor notification delivery success, owner escalations, and unresolved consumer recoveries.
- [ ] Track last-known-good age, data-ready lag, and historical SLA breaches.
- [ ] Alert on checker, lineage-collector, or router outages so “zero alerts” never means “all good”.
- [ ] Add regression, mutation, and chaos tests after every major incident.

## 31. Mini-Project: Building an Alert–Lineage–Consumer System on Synthetic Data

### 31.1. Inputs and Scope

Use the PostgreSQL `TEMP TABLE`s from Sections 13–14 in an isolated test environment and the Java 17+ implementation from Section 20. The project requires no live production connections or real on-call paging.

### 31.2. Lab Steps

1. Load fixtures for sources, datasets, consumers, and the 880/1,000 bank-keyset alert.
2. Run upstream and downstream traversal queries, saving `dependency_path` for each potentially impacted consumer.
3. Intentionally insert a cycle edge `risk-model→norm-bank`; verify traversal terminates cleanly with warnings and never hangs.
4. Change an edge’s `tenant_scope` from A to B; verify tenant A’s alert traversal no longer follows that edge.
5. Set an edge’s `valid_to` prior to `detected_at`; verify historical traversal drops the edge properly.
6. Insert a consumer read row for `SETTLEMENT-S2` and verify `EXPOSURE_CONFIRMED` triggers only when `verified=true` with matching field/snapshot scope.
7. Delete one expected consumer registration **in the simulated fixture**; verify the inventory query flags it missing rather than falsely shrinking blast radius.
8. Simulate an amount checker `CHECK_ERROR` and source bank `MISSING_MANIFEST`; verify the release gate holds (`HOLD`) without inventing invalid-record counts.
9. Simulate bank correction S3 restoring 1,000 keys; emit a new evaluation, preserve the old FAIL, and verify consumer data and timeliness recovery separately.
10. Export an incident report containing only aggregate counts, evidence refs, owner routes, and impact states — zero raw bank operation IDs or PII.

### 31.3. Passing Criteria

A strong mini-project must demonstrate:

~~~text
1. 120 missing bank keys -> COMPLETE/FAIL (when manifest verified).
2. Upstream path finds bank dependencies but does NOT claim root cause.
3. Downstream paths identify potential finance/risk consumers.
4. Candidate S2 not published -> no automatic confirmed exposure.
5. Missing graph/consumer metadata -> UNKNOWN_COVERAGE, not SAFE.
6. Technical CHECK_ERROR != confirmed invalid data.
7. One consumer reached by two paths counted once.
8. Owner routing includes technical and business responsibilities.
9. Correction has new version; historic FAIL/SLA retained.
10. No PII exposed; no real financial side effects executed.
~~~

## 32. Summary of Source – Alert – Consumer Relationships

A trustworthy data monitoring system rests on a **chain of evidence**:

\[
\text{Expected source + scope}
\rightarrow \text{DQ measurement}
\rightarrow \text{Lineage candidates}
\rightarrow \text{Consumer usage evidence}
\rightarrow \text{Impact decision + action}.
\]

Each arrow is a **verification step**, never automatic causal inference. Whenever a link is missing, surface uncertainty explicitly and route to the appropriate owner.

**Key takeaways:**

- **An alert is valuable only when linked to source, transform, snapshot, and consumer.** A bare rule ID and count cannot support investigation.
- **Lineage dependency is not causality.** Upstream traversal yields hypotheses; per-hop reconciliation confirms the first bad hop.
- **Reachable consumer does not mean exposed consumer.** Active/read/refresh/export evidence plus field/scope/window matching are required.
- **Missing metadata never proves safety.** Maintain expected asset/consumer inventories, freshness SLAs, and traversal-completeness states.
- **Alerts can FAIL even while candidates sit unpublished.** Correctness exposure may be zero while consumer timeliness still faces risk.
- **Missing sources, technical checker outages, and data violations are three separate issues.** `CHECK_ERROR/MISSING_RESULT` means neither PASS nor confirmed invalid data.
- **Root/correlation grouping must preserve individual rule evaluations.** Never delete independent alerts or critical findings to shrink notification volume.
- **Response spans multiple owners:** producer, ingestion, steward, consumer, release, and security/privacy, each acting within defined authority.
- **Fixing the source alone is not enough to close an incident.** Verify datasets, exports, dashboards, models, and external business effects recovered or received restatements.
- **Retain snapshot/policy/graph versions and historical SLAs.** Today’s backfill never erases yesterday’s missed deadline.
- Within `DATA_QUALITY`, monitoring must span **completeness, validity, accuracy, consistency, uniqueness, and timeliness** across both pipelines **and** consuming systems, anchored in auditable evidence, data permissions, and transparent release decisions.
