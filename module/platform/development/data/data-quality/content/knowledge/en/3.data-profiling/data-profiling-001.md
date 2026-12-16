# Data Profiling and the Questions It Must Answer

An order source has **11 data deliveries**, yet deduplicating by event ID leaves **10 unique events**. Meanwhile, a pipeline report states that **100% of records passed format validation**. Can we conclude the data is complete and ready for use? **No.** The source confirmed **12 events** were expected; one event arrived after the cutoff; two events have different IDs but share the same business key; one monetary value is 0; one currency differs from the contract; and some fields are required only conditionally.

This is where **data profiling** is needed: a systematic investigation of **structure, composition, distributions, relationships, timing, and data trustworthiness**, designed to learn *what is present*, *what is missing*, *what deviates from expectations*, *what cannot yet be confirmed*, and *whom to ask before writing rules*. Profiling does not stop at counting `NULL`s or checking formats; it bridges **data exploration** and **fit-for-purpose quality control design**.

The lesson **"Data Profiling and the Questions It Must Answer"** belongs to the **Data Profiling** chapter of the **DATA_QUALITY** module. The module scope covers **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, practicing data profiling, establishing rules/metrics, detecting anomalies, handling error records, and monitoring pipelines with **SQL and Java**. All records, reference sources, organization names, thresholds, and timestamps in this lesson are **hypothetical learning fixtures**, not production data or policies.

> **Principle:** Every profiling conclusion must explicitly state **population/grain, snapshot timestamp, numerator/denominator, NULL/N/A/UNKNOWN policy, source evidence, rule version, and measurement limits**. Clean-looking numbers from an incomplete dataset can drive wrong decisions.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain data profiling and distinguish it from validation, data quality testing, monitoring, and root-cause analysis.
2. Ask questions about **source, owner, intended use, data contract, observation unit (grain), keys, timing, and references** before running queries.
3. Choose the right **population and denominator** for each metric; never use delivery attempts as canonical event counts.
4. Analyze **schema, data types, missing data, value domains, uniqueness, distributions, freshness, timeliness, consistency, and evidence-backed accuracy**.
5. Separate `NULL`, blank, malformed, not applicable, unmeasured, and unresolved dependencies.
6. Reconcile **expected source** against observed data using a verified manifest; distinguish late arrivals from never-observed events.
7. Profile by tenant/source/partition/time window to uncover **concentrated errors**, rather than viewing overall rates alone.
8. Use descriptive statistics such as counts, distincts, min/max, median, percentiles, histograms, and outlier groups without immediately calling every outlier an error.
9. Evaluate **sampling vs. full scan, approximation error, representativeness, and the risk of missing rare events**.
10. Build a profiling question set tailored to each quality dimension and data source.
11. Structure a **reproducible profile report** and turn findings into **hypotheses, rules, tests, and verification requests**.
12. Write PostgreSQL 15+ SQL and Java 17 to profile a fixture featuring a manifest, retries, duplicate business keys, conditional requiredness, and a reference ledger.
13. Correctly interpret **90 rule observations = 73 PASS + 9 FAIL + 2 UNKNOWN + 6 N/A** across 10 canonical events × 9 rules without confusing them with 9 failing events.
14. Establish baselines and monitoring once metric semantics are clear, while preserving privacy and protecting evidence.
15. Solve worked exercises and cross-check data against expected result tables.

## 2. What Data Profiling Is—and What It Is **Not**

**Data profiling** is a methodical exploration to describe actual dataset characteristics and test hypotheses about them. Outputs typically consist of **statistics and evidence**, such as:

- Total records, distinct identities, completeness by partition and source manifest.
- Which fields are missing, empty, mistyped, out of domain, or in wrong units.
- Allowed value sets / newly appearing values; min, max, median, p90, frequencies.
- Duplicate keys, unexpected many-to-one groups, unmatched reference rates.
- Late-arrival rates, lag intervals, watermarks, and freshness.
- Cross-field relationships: status vs. email, amount vs. currency, event time vs. receipt time.
- Evidence quality: authoritative source vs. sample or estimate.

**Profiling primarily aims to discover, describe, and raise questions.** A distribution containing a large value may be a legitimate transaction, not automatically a defect. Conversely, a column with 0% NULLs may still contain 100% semantically wrong values.

### 2.1. Distinguishing Five Activities Often Lumped Together as "Data Checking"

| Activity | Core question | Output |
|---|---|---|
| **Profiling** | What characteristics does the actual data have? | Profiles, outliers, hypotheses |
| **Contract/quality-rule design** | Which conditions are permitted or disallowed? | Business rules, metric contracts |
| **Validation/testing** | Do data and engines comply with the contract? | PASS/FAIL/UNKNOWN against an oracle |
| **Monitoring** | Have quality and measurability changed over time? | Baselines, alerts, run history |
| **Root-cause analysis** | Why did a violation occur? | Timeline, evidence, causal hypotheses |

A SQL predicate `WHERE amount_minor=0` can help **profile** and surface zero values; only when the contract confirms confirmed-order amounts must be `>0` does it become a **validity violation**. Profiling and rule design are closely linked, but neither replaces the other.

### 2.2. Critical Boundaries

- **Format ≠ validity:** string `'2026-02-31'` looks like a date yet is not a valid calendar date.
- **Validity ≠ accuracy:** amount `2000` is well-typed and positive, yet an authoritative ledger records `2500`.
- **Field completeness ≠ source completeness:** 100% non-NULL event IDs in a table can still miss two source events.
- **Event uniqueness ≠ business uniqueness:** different event IDs sharing the same order ID may be a business duplicate.
- **Freshness ≠ timeliness:** a table updated moments ago does not mean events arrived before the cutoff.
- **One rule PASS ≠ record ready:** a positive amount does not prove the currency is right.
- **No errors found ≠ no errors exist:** the issue may simply be unmeasured or lack a reference.

## 3. Start by Asking "What Is This Data For?"

Before running `SELECT COUNT(*)`, ask about the **consumer's goal**:

| Consumer / use case | Priorities | Example questions |
|---|---|---|
| Finance settlement | Monetary accuracy, source completeness, business uniqueness, cutoff | Are transactions missing or double-counted? |
| Customer 360 | Customer ID, referential integrity, entity matching | Is every order linked to the right customer? |
| Operational dashboard | Freshness, counts, valid statuses | Does the system reflect operations in time? |
| Fraud investigation | Outliers, provenance, event time | Is a large value real or a source bug? |
| ML feature pipeline | Missingness, distribution/drift, leakage, training-serving parity | Have features shifted domain or pattern? |
| Audit/compliance | Lineage, version history, access control | Can we reconstruct the snapshot and explain decisions? |

No single quality threshold fits every consumer. An exploratory dashboard might read an annotated subset; full-source Finance settlement might require **zero critical duplicates** and a complete manifest. **Profiling verifies fitness for purpose**, rather than inventing acceptance policy unilaterally.

### 3.1. Six Entry Questions

1. Which **decisions** does this dataset support, and who is accountable if it is wrong?
2. What constitutes **one logical record**: HTTP attempt, event, order, line item, or fact?
3. What is the **source of truth** for expected counts, semantics, currency, and timestamps?
4. What level of **completeness and timeliness** is required before consumers read it?
5. Which rules are **approved by the business owner**, and which are only profiling hypotheses?
6. When defects are found, who can **correct the source or authoritative reference**?

## 4. Define Grain Before Counting

One event can appear multiple times across pipeline layers:

```text
source business event
          ↓
delivery attempts / retries
          ↓ identity and payload conflict check
canonical source event
          ↓ quality rule evaluations
event × rule observations
          ↓ consumer-specific disposition
accepted / quarantined / pending
          ↓ transformation/aggregation
fact rows / analytic records
```

**Never use row counts from different layers interchangeably as the same denominator.**

| Grain | Suggested key | Appropriate questions |
|---|---|---|
| Delivery attempt | `attempt_id` | How many deliveries occurred? Retry rate? |
| Canonical source event | `(tenant,source,event_id)` | How many unique source events? |
| Business event | `(tenant,source,order_id,event_kind)` | Are there business duplicates? |
| Rule result | `(run,event_id,rule_id,rule_version)` | Were all rules evaluated? |
| Ledger reference | `(reference_snapshot,event_id)` | Is there accuracy evidence? |
| Fact | `(publish_revision,business_grain)` | Was accepted data materialized properly? |

### 4.1. Transport Duplicates Differ from Business Duplicates

Suppose E008 has two attempts D008 and D008R with identical payloads. That is **one** canonical event. Meanwhile E007 and E009 have different event IDs for the same order O007: if the contract allows only one `SALE_CONFIRMED` event per business key, those are **two events in one business-duplicate group**.

Running `COUNT(DISTINCT event_id)` blindly over attempts can hide **same-ID/different-payload conflicts**. Check payload hashes or canonical business fields before deduplicating, and retain all attempts for operational reconciliation.

## 5. Lock Snapshot and Time Semantics Before Measuring

A profile can shift mid-scan simply because new data keeps arriving. Pin the following:

```text
dataset/source          ORDER_API
tenant                  T1
source snapshot         orders-profile-W0-v1
business event window   [10:00Z,10:10Z)
evaluation as-of        10:20Z
receipt cutoff         10:15Z (inclusive)
manifest version        manifest-W0-v1
reference snapshot      ledger-R1-verified
rule catalog            profile-rules-v1
normalization policy    ascii-blank-v1 (fixture)
timestamp semantics     UTC / Instant
```

Yesterday's run evaluated against today's reference **is not equivalent** to evaluating with the policy-matched historical reference. For streaming sources, distinguish **event time**, **ingestion/receipt time**, **processing time**, **publish time**, and **knowledge-as-of**.

### 5.1. Which Time Semantics Are Profiling Questions?

- Is `event_at` producer-declared or server-recorded?
- How much source clock skew is possible?
- Is the business window half-open `[start,end)` or closed at both ends?
- Does the cutoff apply to first valid receipt or last retry attempt?
- Do late events count toward eventual completeness?
- Do late events retain their cutoff-breach history?
- Does as-of refer to data receipt time or profiling rerun time?
- Do source partitions reflect event-time or ingestion-time partitioning?

Answers must become explicit metadata rather than relying on the host machine's default time zone.

## 6. Unified Fixture: 10 Canonical Events Observed When Source Requires 12

Hypothetical source is `ORDER_API`, tenant `T1`, event kind `SALE_CONFIRMED`. Verified manifest:

```text
P0 expected canonical unique  6
P1 expected canonical unique  6
total expected               12

observed P0                   6
observed P1                   4
total observed               10

received before cutoff:
  P0                          6
  P1                          3
  total                       9

raw delivery attempts        11
identical retries             1 (E008)
canonical unique events      10
same-ID payload conflicts     0
```

The manifest gives only **counts per partition**, not a full inventory of expected IDs. Therefore, the **two IDs not yet received as of evaluation time are unknown**: never guess names or amounts for them.

### 6.1. Event Data

The event window is `[2026-12-10T10:00:00Z,10:10:00Z)`. E001…E010 have event times 10:00Z…10:09Z. Default first receipt is 30 seconds after event time; E009 arrived at 10:17Z (late), E010 arrived **exactly at cutoff 10:15Z**. E008 had an identical retry at 10:19Z.

| Event | Part | Order | Customer | Status | Email | Amount minor | Currency | Characteristics |
|---|---|---|---|---|---|---:|---|---|
| E001 | P0 | O001 | C001 | SUBMITTED | NULL | 1,000 | VND | Normal |
| E002 | P0 | O002 | C002 | FULFILLED | a@example.test | 2,000 | VND | Ledger records 2,500 |
| E003 | P0 | O003 | **'   '** | SUBMITTED | NULL | 3,000 | VND | Blank customer |
| E004 | P0 | O004 | C004 | SUBMITTED | NULL | **0** | VND | Non-positive |
| E005 | P0 | O005 | C005 | FULFILLED | **NULL** | 5,000 | VND | Conditional email missing |
| E006 | P0 | O006 | C006 | **PENDING_X** | NULL | 6,000 | VND | Unknown status |
| E007 | P1 | **O007** | C007 | SUBMITTED | NULL | 7,000 | VND | Business-key duplicate with E009 |
| E008 | P1 | O008 | C008 | FULFILLED | b@example.test | 8,000 | **USD** | Wrong currency; has retry |
| E009 | P1 | **O007** | C009 | SUBMITTED | NULL | 9,000 | VND | Duplicate and late |
| E010 | P1 | O010 | C010 | SUBMITTED | NULL | 10,000 | VND | Received exactly at cutoff |

**Amount minor** in this fixture represents integer units of the respective currency; **never add 8,000 USD to VND**. For the nine VND events, source ledger `ledger-R1-verified` provides reference amounts for all nine: **E002 has source 2,000 vs. ledger 2,500 VND**, while the remaining eight VND events match. E008 lacks a comparable VND reference, so **accuracy is UNKNOWN**—neither marked FAIL due to numeric difference nor granted PASS.

### 6.2. Source and Timing Results

| Partition | Expected | Observed as-of | By cutoff | Missing as-of | Missed cutoff |
|---|---:|---:|---:|---:|---:|
| P0 | 6 | 6 | 6 | 0 | 0 |
| P1 | 6 | 4 | 3 | **2** | **3** |
| **Total** | **12** | **10** | **9** | **2** | **3** |

\[
\text{source completeness as-of}
=\frac{10}{12}\times100\approx83.3333\%.
\]

\[
\text{source on-time completeness}
=\frac{9}{12}\times100=75\%.
\]

The **three missed-cutoff events** comprise E009 (which arrived late) plus the **two source events with unknown IDs**. They are not **three missing-as-of events**. Without a manifest, `10/10=100%` measures only "how much we saw of what we saw," not source completeness.

## 7. Thirty Opening Questions Before Profiling

Use this checklist in discovery sessions with producers, data stewards, and consumers. Each question needs an **answering owner, evidence, and open uncertainties**, not merely a checked box.

| Category | Profiling question | Why it matters |
|---|---|---|
| Source | **Q01.** Who are the data owner and producer? | Authority to confirm contracts/fix data |
| Source | **Q02.** Is the source CDC, batch, API, or stream? | Completeness patterns, late/retry behavior |
| Source | **Q03.** Is there a source manifest, checksum, or sequence? | Independent expected count |
| Source | **Q04.** Is the snapshot final/closed? | Whether FINAL can be declared |
| Grain | **Q05.** What does one logical row represent? | Avoid counting attempts as events |
| Grain | **Q06.** What are the source key and business key? | Defines duplicates |
| Grain | **Q07.** Can an order legitimately have multiple event kinds/versions? | Avoids false duplicates |
| Schema | **Q08.** Which schema contract and version apply? | Schema drift |
| Schema | **Q09.** Which fields are conditionally required by status? | Conditional completeness |
| Schema | **Q10.** Do NULL, blank, zero, and sentinels differ semantically? | Missingness semantics |
| Domain | **Q11.** Where is the status enum defined? | Validity |
| Domain | **Q12.** Are unit, currency, and time zone fixed? | Consistency |
| Domain | **Q13.** What are amount scale, precision, and rounding rules? | Monetary correctness |
| Reference | **Q14.** Which authoritative source verifies accuracy? | Prevents ungrounded accuracy claims |
| Reference | **Q15.** Is the reference versioned or effective-dated? | Historical reproducibility |
| Reference | **Q16.** Is a missing reference FAIL or UNKNOWN? | Separates availability from absence |
| Time | **Q17.** Who stamps event time, and what is max clock skew? | Timeliness validity |
| Time | **Q18.** Is the cutoff inclusive or exclusive? | Boundary correctness |
| Time | **Q19.** Does the SLA measure first receipt or last attempt? | Retries must not mask lateness |
| Time | **Q20.** What time zone or seasonality governs the business window? | Comparable periods |
| Coverage | **Q21.** Can expected partitions have zero rows? | Left join from manifest |
| Coverage | **Q22.** Are quarantined rows excluded from profiles? | Survivorship bias |
| Profiling | **Q23.** Full scan or sample? | Error bounds and coverage |
| Profiling | **Q24.** Should we stratify by tenant/source/partition? | Concentrated defects |
| Profiling | **Q25.** Which histograms/percentiles are appropriate? | Anomaly detection |
| Consumer | **Q26.** Who uses each field and what is the impact if wrong? | Risk-aware thresholds |
| Consumer | **Q27.** Which rules are hard gates vs. WARN? | Publication control |
| Operations | **Q28.** Who receives incidents when defects appear? | Actionability |
| Operations | **Q29.** What are run/evidence retention and ACL policies? | Audit and privacy |
| Lifecycle | **Q30.** After correction/replay, who verifies closure? | Deployment alone is not resolution |

### 7.1. Unanswered Questions Must Not Be Assumed

For example, if it is unknown **whether one order ID allows multiple valid event kinds**, record `UNIQUENESS_CONTRACT_PENDING`. You may run profiling to observe O007 repeating, **but never declare a business-rule violation** until the owner confirms the uniqueness grain. In this fixture we assume `SALE_CONFIRMED` allows at most one event per business key.

## 8. Choosing Profiling Levels

| Level | Target | Common statistics |
|---|---|---|
| **Dataset** | Entire source/snapshot | Counts, bytes, partitions, freshness, schema |
| **Column** | Single column | NULL/blank/type/domain, min/max, top values, cardinality |
| **Cross-column** | Two or more columns in same event | Conditional requiredness, consistency, correlations |
| **Cross-record** | Across multiple events | Unique keys, sequence gaps, duplicates, outliers |
| **Cross-dataset** | Events ↔ ledger/dimension/fact | Referential integrity, reconciliations |
| **Time series** | Across snapshots/windows | Baselines, drift, seasonality, late rates |
| **Operational evidence** | Pipeline/rule engine | Missing checks, idempotency, reference availability |

A **schema parse** error can prevent a row from ever entering the canonical table; profiling only successfully parsed rows would show 0% malformed. Profile **ingest rejections** separately and reconcile against raw attempt/record counts.

### 8.1. Template for a Well-Formed Profiling Question

Instead of asking "is this column good?", ask:

> "In snapshot W0 at canonical source event grain, how many FULFILLED events lack a post-trim email, out of how many FULFILLED events with verified status, compared against the source by cutoff and per partition?"

This question defines **population, applicability condition, measurement, grouping, and timing**, making both the SQL query and metric contract testable.

## 9. Profiling Structure and Schema

Questions:

- Are required fields present with the expected logical types and nullability?
- Do added/dropped columns match contracts and compatibility rules?
- Do numeric amounts mix locale strings like `"1,000"` and `"1.000"`?
- Do timestamps include offsets/time zones, proper precision, and plausible ranges?
- Are there unknown fields from schema evolution or nested repeated fields?
- Does one schema version mix multiple incompatible semantic versions?

Evidence:

```text
schema_contract_id
schema_version
source_payload_format
required field set
nullable / conditional requirements
logical type + unit
unknown field policy
parser error count by partition
actual observed type distribution
evidence sample IDs (redacted)
```

### 9.1. Physical Type Differs from Semantic Type

`amount_minor BIGINT` having the right physical type is insufficient if the producer sends **cents** while the consumer expects **VND**. `event_at TEXT` may contain valid ISO timestamps, yet the schema should specify typed timestamps and time zones. `customer_id` looks like an arbitrary string, yet its semantic type is a namespaced, referenced **identifier**.

### 9.2. Metadata SQL Is for Discovery—Not Automatically a Contract

```sql
-- Example assuming the table lives in test schema "dq_stage".
SELECT column_name,data_type,is_nullable
FROM information_schema.columns
WHERE table_schema='dq_stage'
  AND table_name='order_events'
ORDER BY ordinal_position;
```

This query template assumes an **existing table**; it will not execute without `dq_stage.order_events`. `information_schema` reveals **actual database metadata**, not whether data honors the business contract. Compare against the approved catalog before declaring drift.

## 10. Profiling Completeness: Three Different Denominators

**Completeness is more than `NOT NULL`.** Distinguish:

1. **Source completeness:** did we receive everything the source committed? Denominator = expected source population from an authoritative manifest.
2. **Attribute completeness:** within the observed canonical population, is a required field present? Denominator depends on unconditional vs. conditional applicability.
3. **Evaluation completeness:** how many rule results exist out of required event–rule pairs? Denominator = expected required pairs, never actual checks taken as expected.

### 10.1. Source Completeness on the Fixture

`expected=12`, `observed=10`, `onTime=9`:

- As-of `10/12≈83.33%`.
- Cutoff `9/12=75%`.
- Missing-as-of **2 by count**, **unknown identities/amounts**.
- Missed-cutoff **3 by count**, consisting of late E009 and two unseen events.

### 10.2. Unconditional Attribute Completeness

Customer is required across **10 canonical events**:

```text
present customer (nonblank): 9
missing/blank:               1 (E003)
completeness:              9/10 = 90%
```

E003 holds `'   '`; checking `customer_id IS NOT NULL` alone would **miscount** it as present. Maintain a versioned trim/normalization policy covering Unicode and NBSP as required.

### 10.3. Conditional Completeness of Email

The fixture has **8/10 NULL emails**, yet we must not claim an "80% email violation rate." The rule requires email only when `status='FULFILLED'`:

| Status | Event count | Email present | Rule outcome |
|---|---:|---:|---|
| FULFILLED | 3 (E002,E005,E008) | 2 | PASS 2, FAIL 1 |
| SUBMITTED | 6 | 0 | NOT_APPLICABLE 6 |
| PENDING_X | 1 (E006) | 0 | UNKNOWN 1 |

**Known-applicable email completeness**:

\[
\frac{2}{3}\times100\approx66.6667\%.
\]

**Raw non-null email share** is `2/10=20%`. The two rates mean different things. E006 has an unknown status → **insufficient evidence to tell whether email is required**, hence UNKNOWN—**never** N/A or PASS.

## 11. Profiling Validity: Domains, Ranges, and Relationships

A value can match its storage type yet violate semantic rules:

| Rule/condition | Fixture failure | Follow-up question |
|---|---|---|
| `amount_minor>0` | E004 amount 0 | Are refunds or free orders valid? |
| `status∈{SUBMITTED,FULFILLED}` | E006 PENDING_X | New enum or producer bug? |
| `currency='VND'` | E008 USD | Is the single-currency source contract accurate? |
| `event_at∈[start,end)` | None | Are out-of-window events sitting in ingest rejects? |
| `email conditional` | E005 missing, E006 applicability unknown | Which status mapping and policy apply? |

Profiling should record **min/max and unexpected values**, then ask owners to confirm rules. An amount of 0 might be valid for free trials; in this fixture `SALE_CONFIRMED` specifies `>0`, so it is FAIL.

### 11.1. Questions to Ask for Every Field

- How is present distinguished from missing?
- Are sentinels like `'N/A'`, `'UNKNOWN'`, `-1` valid values or encoded missingness?
- Which type and value set are actually allowed? Have versions changed?
- Does the condition apply to every row or only a subset?
- Is the boundary `>` or `>=`, and what decimal scale/rounding applies?
- When a dependency/reference is unavailable, is the outcome UNKNOWN or ERROR?
- Should violations block consumers or merely warn?

## 12. Profiling Accuracy: Requires an Authoritative Reference

**Accuracy cannot be verified from a single table** without an independent trusted truth source. Source amount 2,000 may be arithmetically valid, yet the authoritative ledger for E002 records **2,500 VND**.

Fixture ledger:

```text
source snapshot             orders-profile-W0-v1
reference snapshot          ledger-R1-verified
reference grain             (tenant,source,event_id)
reference currency          VND
known-comparable VND events 9
matching                   8
mismatching                1 (E002)
unknown due to wrong unit  1 (E008 USD)

E002:
 source amount 2000 VND
 ledger amount 2500 VND
 signed delta -500 VND
 absolute delta 500 VND
```

Known-comparable accuracy pass rate is **8/9≈88.8889%**. PASS share across all observed canonical events is **8/10=80%**, alongside **1 UNKNOWN**. The two rates are not interchangeable.

### 12.1. Mandatory Questions Before Reconciling

1. Is the ledger truly authoritative for this exact transaction and event time?
2. Can one source event map to multiple ledger entries (fees/refunds/splits)?
3. Do join keys include tenant/source and revision?
4. Which reference snapshot/effective time was selected?
5. Are currency, minor units, scale, and rounding aligned?
6. When a reference is missing, is it a verified `NOT_FOUND` or a connector timeout?
7. How do signed delta, absolute delta, and confirmed loss differ?
8. Does resolution require producer/reference data fixes or merely rule re-evaluation?

A **500 VND absolute discrepancy** must not yet be called a "financial loss." If the reference is wrong or an adjustment sits outside snapshot scope, investigate before assigning blame.

## 13. Profiling Consistency: Is the Same Meaning Expressed Uniformly?

Consistency checks several forms:

- **Intra-record:** status vs. email applicability; amount vs. currency.
- **Cross-record:** same customer ID with conflicting attributes, invalid state transitions.
- **Cross-source:** source amount vs. ledger; source order IDs vs. dimension tables.
- **Cross-layer:** canonical events vs. facts, timestamp conversions, aggregated sums.
- **Cross-period:** code/reference/unit policies changing without versioning the metric series.

For instance, E008 has amount 8,000 with `currency=USD`, whereas the source contract specifies VND only. **Never auto-convert USD to VND** or treat 8,000 as 8,000 VND. A positivity check may PASS while consistency FAILs and accuracy stays UNKNOWN.

### 13.1. Data Contracts Need Unit Semantics

```yaml
field: amount_minor
physical_type: BIGINT
semantic_type: money
currency_field: currency_code
expected_currency: VND
minor_unit_policy: approved-currency-scale
rounding_policy: explicit
missing_policy: FAIL
source_contract_version: order-source-v1
```

Without unit semantics, min/max and SUM may execute cleanly in SQL while being **semantically wrong**.

## 14. Profiling Uniqueness and Identity

The same `order_id` appearing twice is **insufficient** to declare a defect: an order can have multiple line items or event kinds. Establish grain first.

The fixture specifies **one `SALE_CONFIRMED` event per**:

```text
tenant + source_system
  + normalized_order_id + event_kind
```

Results:

- **10** distinct canonical event IDs.
- **9** distinct business keys.
- **1** duplicate business-key group: O007.
- **2** affected canonical events: E007 and E009.
- **1** identical transport retry E008, **not** a business duplicate.

### 14.1. Questions That Prevent False Positives

- Can the same order legitimately carry multiple event kinds?
- Do corrections/CDC updates inherit the event ID or mint a new one?
- Are tenant/source namespaces part of the key?
- Should casing, whitespace, Unicode, or zero-padding be normalized before comparing?
- How are NULL/blank IDs treated: invalid, unknown, or grouped separately?
- Can a business key span multiple partitions?
- Are same-ID payload changes preserved as conflicts or masked by `DISTINCT`?

**Grouping by partition** would miss O007 if E007 and E009 landed in different partitions. For scope-wide uniqueness, group by the **true business key**, excluding partitions outside the contract key.

## 15. Profiling Timeliness and Freshness: Two Distinct Questions

A table written at 10:19 might only reflect **E008's retry**; it does not prove the latest business event arrived.

Fixture:

```text
evaluation as-of                 10:20Z
source event window             [10:00Z,10:10Z)
latest event-time               10:09Z (E010)
latest canonical first receipt  10:17Z (E009)
latest raw attempt              10:19Z (E008 retry)
receipt cutoff                  10:15Z

event-time freshness at as-of  11 minutes
first-receipt recency           3 minutes
raw attempt recency             1 minute

E009 first received at 10:17Z
    → late by 2 minutes after cutoff

E010 first received at 10:15Z
    → on-time if cutoff inclusive
```

Other timing questions to profile:

- Is freshness measured by **latest eventAt**, **latest first receipt**, or **last successful batch**?
- How do source schedules, holidays, time zones, and watermarks shape SLAs?
- Are there implausible future or ancient `eventAt` values?
- Do events arrive out of order?
- How are late events corrected or reprocessed?
- How does the business separate **on-time completeness** from **eventual completeness**?

Never use `now()` inside a replay when aiming to reproduce the same snapshot/as-of; inject a fixed clock or explicit as-of parameter.

## 16. Profiling Distributions: Never Automatically Turn Outliers into Errors

Amount distribution across the **9 VND canonical events** (excluding USD E008 from VND analysis):

```text
Sorted VND amount_minor:
0,1000,2000,3000,5000,6000,7000,9000,10000

count VND                 9
min                       0
median / p50           5000
continuous p90         9200
max                   10000
sum                   43000 VND
mean                 4777.7778 VND
nonpositive count         1
```

**Never add** E008's 8,000 USD to 43,000 VND. PostgreSQL `PERCENTILE_CONT(0.9)` interpolates between 9,000 and 10,000: position `1+(9-1)×0.9=8.2`, yielding **9,200**. `PERCENTILE_DISC` can pick the observed **10,000**, so document the method.

### 16.1. Other Useful Distribution Measures

- **Cardinality:** `COUNT(DISTINCT)`, distinct-to-population ratio.
- **Top values/frequency:** status, country, category, source partition.
- **Null/blank rates:** missingness types and applicability conditions.
- **Histograms/quantiles:** p50, p90, p99 within matching unit/segment.
- **Spread/skew:** IQR, standard deviation when sample size and assumptions fit.
- **Cross-tabs/correlations:** status×email, currency×amount, partition×lateness.
- **Distribution drift:** PSI/JS divergence/KS tests given baselines and proper design.
- **Cardinality drift:** appearing/disappearing values, distinct ratio, long tail.
- **Arrival patterns:** counts per minute/day, gaps, seasonal cadence.

### 16.2. Do Not Over-Infer from Nine Points

Median and p90 above **describe the fixture**, not a robust baseline. An amount of 10,000 is not necessarily anomalous; legitimate enterprise orders can be falsely flagged by global thresholds. Profile within **comparable peer segments**, seasonality, source plans, and consumer risk.

## 17. Expected Results at Rule-Observation Grain

Data profiling detects candidate anomalies; once the **hypothetical contract** is confirmed, nine checks can be quantified:

| Rule | PASS | FAIL | UNKNOWN | N/A | Meaning |
|---|---:|---:|---:|---:|---|
| CUSTOMER_REQUIRED | 9 | 1 | 0 | 0 | E003 blank |
| AMOUNT_POSITIVE | 9 | 1 | 0 | 0 | E004 zero |
| STATUS_DOMAIN | 9 | 1 | 0 | 0 | E006 PENDING_X |
| CURRENCY_EXPECTED | 9 | 1 | 0 | 0 | E008 USD |
| BUSINESS_UNIQUE | 8 | 2 | 0 | 0 | E007,E009 |
| RECEIPT_CUTOFF | 9 | 1 | 0 | 0 | E009 late |
| EMAIL_IF_FULFILLED | 2 | 1 | 1 | 6 | E005 missing, E006 unknown |
| LEDGER_ACCURACY | 8 | 1 | 1 | 0 | E002 mismatch, E008 unknown |
| EVENT_WINDOW | 10 | 0 | 0 | 0 | All in-window |
| **Total** | **73** | **9** | **2** | **6** | **90 observations** |

Formula: **90 = 10 canonical events × 9 required rules**. These are **90 observations**, not 90 source events. There are **9 FAIL occurrences** across **8 unique event IDs with at least one FAIL**:

```text
E002 ledger accuracy FAIL
E003 customer required FAIL
E004 amount positive FAIL
E005 conditional email FAIL
E006 status FAIL, email UNKNOWN
E007 business uniqueness FAIL
E008 currency FAIL, ledger accuracy UNKNOWN
E009 business uniqueness FAIL, cutoff FAIL

E001 and E010:
  all required checks PASS or proven N/A
```

E009 is **one event with two FAILs**. Never report `9/10` as the failing-event rate; in this fixture **8/10=80% of observed canonical events have at least one FAIL**, under a hard-FAIL-only policy. Only **two events (E001, E010)** have zero hard FAIL/UNKNOWN outcomes, yet **that still does not make a full-source data product READY** because the manifest shows two missing events.

### 17.1. N/A and UNKNOWN Must Remain Separate

- E001 status SUBMITTED → email **NOT_APPLICABLE**, not PASS.
- E005 FULFILLED, email NULL → **FAIL**.
- E006 status PENDING_X has unknown applicability → email **UNKNOWN**.
- E008 currency USD violates contract → **FAIL currency**; ledger accuracy **UNKNOWN**.
- E002 amount 2,000 is positive → **PASS positivity**, yet reference **FAIL accuracy**.

## 18. Building a Reproducible Profile Report

A report should separate **metadata, source coverage, column profiles, cross-column findings, temporal, reference, outcome coverage, and actions**.

```yaml
profile_id: dq-profile-W0-v1
module: DATA_QUALITY
source_scope:
  tenant: T1
  source: ORDER_API
  event_kind: SALE_CONFIRMED
snapshot_id: orders-profile-W0-v1
business_window_start: 2026-12-10T10:00:00Z
business_window_end: 2026-12-10T10:10:00Z
cutoff: 2026-12-10T10:15:00Z
evaluation_as_of: 2026-12-10T10:20:00Z
manifest:
  id: manifest-W0-v1
  closed: true
  verified: true
  expected_p0: 6
  expected_p1: 6
reference:
  id: ledger-R1-verified
  currency_policy: VND
grain: canonical_source_event
rule_catalog: profile-rules-v1
measurement_state: FINAL_FOR_OBSERVED_POPULATION
source_coverage:
  expected: 12
  observed: 10
  on_time: 9
  missing_as_of_by_count: 2
  missed_cutoff_by_count: 3
  overall_source_complete: false
rule_observations:
  expected: 90
  actual: 90
  pass: 73
  fail: 9
  unknown: 2
  not_applicable: 6
limitations:
  - missing_source_event_ids_unknown
  - missing_source_amounts_unknown
  - accuracy_unknown_for_wrong_currency
  - no_claim_of_production_readiness
```

This is an **illustrative template**, lacking live manifest signatures or an actual evidence store. In production, store `ruleVersion` and `normalizationVersion` per rule, comparator as-of/reference selection, run ID, immutable evidence checksums, and access permissions.

## 19. PostgreSQL 15+ SQL: Self-Contained Column Profile Query

The first query uses `VALUES` to avoid modifying any table. It summarizes **10 canonical events**, excluding E008's raw retry; the source manifest is checked separately.

```sql
WITH canonical(
  event_id,part_id,order_id,customer_id,
  status_code,email,amount_minor,currency_code
) AS (
  VALUES
  ('E001','P0','O001','C001','SUBMITTED',
   NULL::TEXT,1000::BIGINT,'VND'),
  ('E002','P0','O002','C002','FULFILLED',
   'a@example.test',2000::BIGINT,'VND'),
  ('E003','P0','O003','   ','SUBMITTED',
   NULL::TEXT,3000::BIGINT,'VND'),
  ('E004','P0','O004','C004','SUBMITTED',
   NULL::TEXT,0::BIGINT,'VND'),
  ('E005','P0','O005','C005','FULFILLED',
   NULL::TEXT,5000::BIGINT,'VND'),
  ('E006','P0','O006','C006','PENDING_X',
   NULL::TEXT,6000::BIGINT,'VND'),
  ('E007','P1','O007','C007','SUBMITTED',
   NULL::TEXT,7000::BIGINT,'VND'),
  ('E008','P1','O008','C008','FULFILLED',
   'b@example.test',8000::BIGINT,'USD'),
  ('E009','P1','O007','C009','SUBMITTED',
   NULL::TEXT,9000::BIGINT,'VND'),
  ('E010','P1','O010','C010','SUBMITTED',
   NULL::TEXT,10000::BIGINT,'VND')
)
SELECT
  COUNT(*) AS canonical_events,
  COUNT(DISTINCT event_id) AS distinct_event_ids,
  COUNT(DISTINCT BTRIM(order_id)) AS distinct_order_ids,
  COUNT(*) FILTER (
    WHERE NULLIF(BTRIM(customer_id),'') IS NULL
  ) AS missing_or_blank_customer,
  COUNT(*) FILTER (
    WHERE amount_minor IS NULL OR amount_minor<=0
  ) AS amount_nonpositive_or_missing,
  COUNT(*) FILTER (
    WHERE status_code IS NULL
       OR status_code NOT IN (
         'SUBMITTED','FULFILLED'
       )
  ) AS invalid_status,
  COUNT(*) FILTER (
    WHERE currency_code IS DISTINCT FROM 'VND'
  ) AS unexpected_currency,
  COUNT(*) FILTER (
    WHERE email IS NULL
  ) AS raw_null_email_count,
  COUNT(*) FILTER (
    WHERE status_code='FULFILLED'
  ) AS known_email_applicable_count,
  COUNT(*) FILTER (
    WHERE status_code='FULFILLED'
      AND NULLIF(BTRIM(email),'') IS NULL
  ) AS missing_required_email
FROM canonical;
```

Golden result:

```text
canonical_events              10
distinct_event_ids            10
distinct_order_ids             9
missing_or_blank_customer      1
amount_nonpositive_or_missing  1
invalid_status                 1
unexpected_currency            1
raw_null_email_count           8
known_email_applicable_count   3
missing_required_email         1
```

### 19.1. Why Use `NULLIF(BTRIM(customer_id),'')`?

`IS NULL` misses `'   '`. The demo uses ASCII spaces; in production, versioned normalization must explicitly define Unicode, NBSP, zero-width marks, and locale handling. PostgreSQL `BTRIM` and Java `String.strip` do not necessarily agree on every Unicode whitespace character; write cross-runtime golden tests.

### 19.2. Why Does `NOT IN` Require Handling NULL Separately?

`NULL NOT IN ('SUBMITTED','FULFILLED')` evaluates to SQL UNKNOWN, not TRUE. `WHERE status_code NOT IN (...)` **drops** NULL rows. If NULL is invalid, write `status_code IS NULL OR ...`.

## 20. SQL: Per-Status Profile and Conditional Requiredness

Standalone example simplified to two columns to illustrate **applicability**:

```sql
WITH events(event_id,status_code,email) AS (
  VALUES
  ('E001','SUBMITTED',NULL::TEXT),
  ('E002','FULFILLED','a@example.test'),
  ('E003','SUBMITTED',NULL::TEXT),
  ('E004','SUBMITTED',NULL::TEXT),
  ('E005','FULFILLED',NULL::TEXT),
  ('E006','PENDING_X',NULL::TEXT),
  ('E007','SUBMITTED',NULL::TEXT),
  ('E008','FULFILLED','b@example.test'),
  ('E009','SUBMITTED',NULL::TEXT),
  ('E010','SUBMITTED',NULL::TEXT)
),
evaluation AS (
  SELECT
    event_id,status_code,
    CASE
      WHEN status_code='FULFILLED'
       AND NULLIF(BTRIM(email),'') IS NULL
        THEN 'FAIL'
      WHEN status_code='FULFILLED'
        THEN 'PASS'
      WHEN status_code='SUBMITTED'
        THEN 'NOT_APPLICABLE'
      ELSE 'UNKNOWN'
    END AS outcome
  FROM events
)
SELECT
  outcome,COUNT(*) AS n
FROM evaluation
GROUP BY outcome
ORDER BY outcome;
```

Expected: **PASS 2, FAIL 1, NOT_APPLICABLE 6, UNKNOWN 1**. Never fold UNKNOWN into NOT_APPLICABLE to shrink the denominator. If the status reference is unreachable, separate `ERROR/UNKNOWN` per evidence availability.

## 21. SQL: VND Statistics Without Mixing USD

```sql
WITH amounts(event_id,amount_minor,currency_code) AS (
  VALUES
    ('E001',1000::BIGINT,'VND'),
    ('E002',2000::BIGINT,'VND'),
    ('E003',3000::BIGINT,'VND'),
    ('E004',0::BIGINT,'VND'),
    ('E005',5000::BIGINT,'VND'),
    ('E006',6000::BIGINT,'VND'),
    ('E007',7000::BIGINT,'VND'),
    ('E008',8000::BIGINT,'USD'),
    ('E009',9000::BIGINT,'VND'),
    ('E010',10000::BIGINT,'VND')
)
SELECT
  COUNT(*) AS total_events,
  COUNT(*) FILTER (
    WHERE currency_code='VND'
  ) AS vnd_events,
  COUNT(*) FILTER (
    WHERE currency_code<>'VND'
  ) AS other_currency_events,
  MIN(amount_minor) FILTER (
    WHERE currency_code='VND'
  ) AS vnd_min,
  PERCENTILE_CONT(0.5)
    WITHIN GROUP (ORDER BY amount_minor)
    FILTER (WHERE currency_code='VND')
    AS vnd_median,
  PERCENTILE_CONT(0.9)
    WITHIN GROUP (ORDER BY amount_minor)
    FILTER (WHERE currency_code='VND')
    AS vnd_p90,
  MAX(amount_minor) FILTER (
    WHERE currency_code='VND'
  ) AS vnd_max,
  SUM(amount_minor) FILTER (
    WHERE currency_code='VND'
  ) AS vnd_sum
FROM amounts;
```

Expected: **total 10, VND 9, other 1, min 0, median 5000, p90=9200, max 10000, sum 43000 VND**. In PostgreSQL, `PERCENTILE_CONT` is an interpolated percentile; clarify whether consumers want `PERCENTILE_DISC` or continuous.

### 21.1. When Separating by Currency Still Isn't Enough

If VND and USD have **different minor-unit scales**, averaging raw `amountMinor` across currencies is even worse. Missing or unverified currency codes belong in `UNKNOWN_UNIT`—never assign a default currency or auto-convert using live FX rates while profiling a historical snapshot.

## 22. SQL: Source Completeness via Verified Manifest

This query surfaces empty partitions too by **LEFT JOINing from the manifest**. Both as-of and cutoff are fixed.

```sql
WITH manifest(part_id,expected_unique) AS (
  VALUES ('P0',6),('P1',6)
),
canonical(event_id,part_id,first_received_at) AS (
  VALUES
  ('E001','P0',TIMESTAMPTZ '2026-12-10T10:00:30Z'),
  ('E002','P0',TIMESTAMPTZ '2026-12-10T10:01:30Z'),
  ('E003','P0',TIMESTAMPTZ '2026-12-10T10:02:30Z'),
  ('E004','P0',TIMESTAMPTZ '2026-12-10T10:03:30Z'),
  ('E005','P0',TIMESTAMPTZ '2026-12-10T10:04:30Z'),
  ('E006','P0',TIMESTAMPTZ '2026-12-10T10:05:30Z'),
  ('E007','P1',TIMESTAMPTZ '2026-12-10T10:06:30Z'),
  ('E008','P1',TIMESTAMPTZ '2026-12-10T10:07:30Z'),
  ('E009','P1',TIMESTAMPTZ '2026-12-10T10:17:00Z'),
  ('E010','P1',TIMESTAMPTZ '2026-12-10T10:15:00Z')
),
asof_counts AS (
  SELECT
    part_id,
    COUNT(DISTINCT event_id) AS observed_asof,
    COUNT(DISTINCT event_id) FILTER(
      WHERE first_received_at<=
        TIMESTAMPTZ '2026-12-10T10:15:00Z'
    ) AS observed_by_cutoff
  FROM canonical
  WHERE first_received_at<=
    TIMESTAMPTZ '2026-12-10T10:20:00Z'
  GROUP BY part_id
)
SELECT
  m.part_id,m.expected_unique,
  COALESCE(o.observed_asof,0) AS observed_asof,
  COALESCE(o.observed_by_cutoff,0)
    AS observed_by_cutoff,
  m.expected_unique-
    COALESCE(o.observed_asof,0) AS missing_asof,
  m.expected_unique-
    COALESCE(o.observed_by_cutoff,0) AS missed_cutoff
FROM manifest m LEFT JOIN asof_counts o
  ON o.part_id=m.part_id
ORDER BY m.part_id;
```

Expected:

```text
P0 expected 6 observed 6 cutoff 6 missing 0 missed 0
P1 expected 6 observed 4 cutoff 3 missing 2 missed 3

TOTAL expected 12 observed 10 cutoff 9
```

**Assumes** the manifest is `CLOSED+VERIFIED`. In real pipelines, verify signatures/authority plus expected partitions, unexpected partitions, duplicate event IDs, and payload conflicts before declaring `FINAL`.

## 23. SQL: Duplicate Business Keys and Same-ID Retries

### 23.1. Business Duplicate: Two Event IDs Sharing O007

```sql
WITH canonical(event_id,tenant,source,order_id,event_kind) AS (
  VALUES
  ('E001','T1','ORDER_API','O001','SALE_CONFIRMED'),
  ('E002','T1','ORDER_API','O002','SALE_CONFIRMED'),
  ('E003','T1','ORDER_API','O003','SALE_CONFIRMED'),
  ('E004','T1','ORDER_API','O004','SALE_CONFIRMED'),
  ('E005','T1','ORDER_API','O005','SALE_CONFIRMED'),
  ('E006','T1','ORDER_API','O006','SALE_CONFIRMED'),
  ('E007','T1','ORDER_API','O007','SALE_CONFIRMED'),
  ('E008','T1','ORDER_API','O008','SALE_CONFIRMED'),
  ('E009','T1','ORDER_API','O007','SALE_CONFIRMED'),
  ('E010','T1','ORDER_API','O010','SALE_CONFIRMED')
)
SELECT tenant,source,
  BTRIM(order_id) AS normalized_order,
  event_kind,
  COUNT(DISTINCT event_id) AS affected_events,
  ARRAY_AGG(event_id ORDER BY event_id)
    AS affected_ids
FROM canonical
GROUP BY tenant,source,BTRIM(order_id),event_kind
HAVING COUNT(DISTINCT event_id)>1;
```

Expected: **O007 → {E007,E009}, affected_events 2**. Do not group by partition because O007 spans partitions. For business events allowing multiple valid revisions, include revision/status semantics per approved contract.

### 23.2. Raw Retries: Count Before Canonicalizing

```sql
WITH attempts(attempt_id,event_id,payload_digest) AS (
  VALUES
    ('D001','E001','h001'),
    ('D002','E002','h002'),
    ('D003','E003','h003'),
    ('D004','E004','h004'),
    ('D005','E005','h005'),
    ('D006','E006','h006'),
    ('D007','E007','h007'),
    ('D008','E008','h008'),
    ('D008R','E008','h008'),
    ('D009','E009','h009'),
    ('D010','E010','h010')
)
SELECT
  COUNT(*) AS attempt_count,
  COUNT(DISTINCT event_id) AS source_event_ids,
  COUNT(*)-COUNT(DISTINCT event_id)
    AS additional_attempts
FROM attempts;
```

Expected: **11 attempts, 10 event IDs, 1 extra attempt**. To verify identical retries, check `COUNT(DISTINCT payload_digest)=1` per `event_id`, ensuring the **digest canonicalizes the business payload properly** without receipt timestamps. For same-ID different-digest cases, preserve conflict evidence/quarantine; never pick a winner via `DISTINCT ON`.

## 24. SQL: Profiling Accuracy Against an Authoritative Reference

Simplified example holding one record per event ID, with source amount/currency and verified VND reference:

```sql
WITH source(event_id,amount_minor,currency_code) AS (
  VALUES
    ('E001',1000::BIGINT,'VND'),
    ('E002',2000::BIGINT,'VND'),
    ('E003',3000::BIGINT,'VND'),
    ('E004',0::BIGINT,'VND'),
    ('E005',5000::BIGINT,'VND'),
    ('E006',6000::BIGINT,'VND'),
    ('E007',7000::BIGINT,'VND'),
    ('E008',8000::BIGINT,'USD'),
    ('E009',9000::BIGINT,'VND'),
    ('E010',10000::BIGINT,'VND')
),
ledger(event_id,expected_amount_vnd) AS (
  VALUES
    ('E001',1000::BIGINT),
    ('E002',2500::BIGINT),
    ('E003',3000::BIGINT),
    ('E004',0::BIGINT),
    ('E005',5000::BIGINT),
    ('E006',6000::BIGINT),
    ('E007',7000::BIGINT),
    ('E009',9000::BIGINT),
    ('E010',10000::BIGINT)
),
comparison AS (
  SELECT s.event_id,
    CASE
      WHEN s.currency_code IS DISTINCT FROM 'VND'
        THEN 'UNKNOWN'
      WHEN l.event_id IS NULL
        THEN 'UNKNOWN'
      WHEN s.amount_minor IS NULL
        THEN 'UNKNOWN'
      WHEN s.amount_minor IS DISTINCT FROM
           l.expected_amount_vnd
        THEN 'FAIL'
      ELSE 'PASS'
    END AS outcome,
    CASE
      WHEN s.currency_code='VND'
       AND l.event_id IS NOT NULL
       AND s.amount_minor IS NOT NULL
      THEN s.amount_minor-l.expected_amount_vnd
      ELSE NULL
    END AS signed_delta
  FROM source s LEFT JOIN ledger l
    ON s.event_id=l.event_id
)
SELECT outcome,COUNT(*) AS events,
       SUM(ABS(signed_delta)) AS abs_delta_vnd
FROM comparison
GROUP BY outcome
ORDER BY outcome;
```

Expected: **PASS 8 / FAIL 1 / UNKNOWN 1**; FAIL absolute delta **500 VND**. The query uses fixture reference `ledger-R1-verified`. In production, reference keys require tenant/source, valid/effective time, and revision; **missing references due to timeouts** are not `REFERENCE_NOT_FOUND` and must never be marked PASS.

## 25. SQL: Checking That Source and Rule Results Are Neither Multiplied Nor Dropped

In a real evaluator, expected pairs = canonical events × required applicable rules in the catalog.

```sql
-- Pattern on HYPOTHETICAL existing tables.
-- Adjust run/source/ruleVersion keys to match real schema.
WITH expected AS (
  SELECT e.event_id,r.rule_id
  FROM dq_stage.canonical_events e
  CROSS JOIN dq_stage.required_rules r
  WHERE e.snapshot_id='orders-profile-W0-v1'
),
actual AS (
  SELECT event_id,rule_id,
         COUNT(*) AS result_rows
  FROM dq_stage.check_results
  WHERE snapshot_id='orders-profile-W0-v1'
  GROUP BY event_id,rule_id
)
SELECT e.event_id,e.rule_id,
       COALESCE(a.result_rows,0) AS actual_rows
FROM expected e LEFT JOIN actual a
 ON a.event_id=e.event_id AND a.rule_id=e.rule_id
WHERE COALESCE(a.result_rows,0)<>1;
```

Do not run this pattern without an existing `dq_stage` schema. Rule-contract coverage passes only if this returns zero rows **and** `expected` genuinely contains 90 pairs. If `expected` is empty due to missing source data, quality cannot be declared PASS; the **source manifest gate** remains independent.

## 26. Java 17: Reproducible Data Profiling Program

The `ProfilingQuestionsDemo` class below simulates an exploratory pipeline:

1. Creates **11 raw attempts** from the fixture.
2. Canonicalizes by source identity, collapsing only E008's identical-payload retry.
3. Catches same-ID/different-payload conflicts.
4. Pins `Clock.fixed`, manifest, and ledger reference.
5. Computes expected/observed/cutoff counts and missingByCount.
6. Profiles fields, status/currency/keys, and VND distribution statistics.
7. Evaluates **9 typed rule observations/event**.
8. Aggregates counts, per-rule outcomes, and unique failed events.
9. Prints unresolved questions without turning profiling into release approval.

Code targets **JDK 17** in `ProfilingQuestionsDemo.java` of a separate practice project, using only the standard library.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

public final class ProfilingQuestionsDemo {
    private ProfilingQuestionsDemo() {}

    public enum Outcome {
        PASS, FAIL, UNKNOWN, NOT_APPLICABLE, ERROR
    }

    public enum Rule {
        CUSTOMER_REQUIRED, AMOUNT_POSITIVE,
        STATUS_DOMAIN, CURRENCY_EXPECTED,
        BUSINESS_UNIQUE, RECEIPT_CUTOFF,
        EMAIL_IF_FULFILLED, LEDGER_ACCURACY,
        EVENT_WINDOW
    }

    public record Event(
        String id,String tenant,String source,
        String partition,String orderId,String eventKind,
        String customerId,String status,String email,
        Long amountMinor,String currency,Instant eventAt
    ) {}

    public record Attempt(
        String attemptId,Event payload,Instant receivedAt
    ) {
        public Attempt {
            Objects.requireNonNull(attemptId);
            Objects.requireNonNull(payload);
            Objects.requireNonNull(receivedAt);
            if(attemptId.isBlank())
                throw new IllegalArgumentException(
                    "EMPTY_ATTEMPT_ID");
        }
    }

    public record Canonical(
        Event event,Instant firstReceivedAt,int attempts
    ) {}

    public record Manifest(
        String id,Map<String,Integer> expectedByPartition,
        boolean closed,boolean verified
    ) {
        public Manifest {
            Objects.requireNonNull(id);
            expectedByPartition=Map.copyOf(
                expectedByPartition);
            for(var e:expectedByPartition.entrySet()) {
                if(e.getKey().isBlank()||e.getValue()<0)
                    throw new IllegalArgumentException(
                        "INVALID_MANIFEST");
            }
        }
        public long expected() {
            return expectedByPartition.values().stream()
                .mapToLong(Integer::longValue).sum();
        }
    }

    public record Context(
        String snapshotId,
        Instant windowStart,Instant windowEnd,
        Instant cutoff,Instant asOf,
        Manifest manifest,String ledgerVersion,
        Map<String,Long> expectedVndAmount
    ) {
        public Context {
            Objects.requireNonNull(snapshotId);
            Objects.requireNonNull(windowStart);
            Objects.requireNonNull(windowEnd);
            Objects.requireNonNull(cutoff);
            Objects.requireNonNull(asOf);
            Objects.requireNonNull(manifest);
            Objects.requireNonNull(ledgerVersion);
            expectedVndAmount=Map.copyOf(
                expectedVndAmount);
            if(!windowStart.isBefore(windowEnd)
                ||cutoff.isBefore(windowEnd)
                ||asOf.isBefore(cutoff)) {
                throw new IllegalArgumentException(
                    "INVALID_TIME_CONTEXT");
            }
        }
    }

    public record BusinessKey(
        String tenant,String source,
        String orderId,String eventKind
    ) {}

    public record Check(
        String eventId,Rule rule,Outcome outcome,
        String reason
    ) {
        public Check {
            Objects.requireNonNull(eventId);
            Objects.requireNonNull(rule);
            Objects.requireNonNull(outcome);
            if((outcome==Outcome.FAIL
                ||outcome==Outcome.UNKNOWN
                ||outcome==Outcome.ERROR)
                &&(reason==null||reason.isBlank())) {
                throw new IllegalArgumentException(
                    "NONPASS_NEEDS_REASON");
            }
        }
    }

    public record Counts(
        long pass,long fail,long unknown,long na,long error
    ) {
        public long total() {
            return pass+fail+unknown+na+error;
        }
    }

    public record SourceProfile(
        long expected,long observed,long onTime,
        Map<String,Long> observedByPart,
        Map<String,Long> onTimeByPart,
        boolean manifestTrusted
    ) {
        public SourceProfile {
            observedByPart=Map.copyOf(observedByPart);
            onTimeByPart=Map.copyOf(onTimeByPart);
        }
    }

    static String norm(String raw) {
        if(raw==null)return null;
        String value=raw.strip();
        return value.isEmpty()?null:value;
    }

    static Instant time(String hhmmss) {
        return Instant.parse(
            "2026-12-10T"+hhmmss+"Z");
    }

    static String id(String prefix,int i) {
        return prefix+String.format(
            Locale.ROOT,"%03d",i);
    }

    static void verify(boolean ok,String message) {
        if(!ok)throw new AssertionError(message);
    }

    public static List<Attempt> fixture() {
        long[] amount={
            1000L,2000L,3000L,0L,5000L,
            6000L,7000L,8000L,9000L,10000L
        };
        List<Attempt> attempts=new ArrayList<>();

        for(int i=1;i<=10;i++) {
            boolean fulfilled=i==2||i==5||i==8;
            String status=i==6?"PENDING_X"
                :fulfilled?"FULFILLED":"SUBMITTED";
            String email=i==2?"a@example.test"
                :i==8?"b@example.test":null;
            Instant eventAt=time(String.format(
                Locale.ROOT,"10:%02d:00",i-1));
            Instant received=i==9?time("10:17:00")
                :i==10?time("10:15:00")
                    :eventAt.plusSeconds(30);

            Event e=new Event(
                id("E",i),"T1","ORDER_API",
                i<=6?"P0":"P1",
                i==9?"O007":id("O",i),
                "SALE_CONFIRMED",
                i==3?"   ":id("C",i),
                status,email,amount[i-1],
                i==8?"USD":"VND",eventAt);

            attempts.add(new Attempt(
                id("D",i),e,received));

            if(i==8) {
                // Retry: business payload identical;
                // receipt timestamp belongs to transport.
                attempts.add(new Attempt(
                    "D008R",e,time("10:19:00")));
            }
        }
        return List.copyOf(attempts);
    }

    public static List<Canonical> canonicalize(
        List<Attempt> attempts
    ) {
        Set<String> seenAttemptIds=new HashSet<>();
        Map<String,List<Attempt>> grouped=
            new HashMap<>();

        for(Attempt a:attempts) {
            if(!seenAttemptIds.add(a.attemptId()))
                throw new IllegalArgumentException(
                    "DUPLICATE_ATTEMPT_ID");
            grouped.computeIfAbsent(
                a.payload().tenant()+"|"
                +a.payload().source()+"|"
                +a.payload().id(),
                ignored->new ArrayList<>()).add(a);
        }

        List<Canonical> out=new ArrayList<>();
        for(var entry:grouped.entrySet()) {
            List<Attempt> batch=entry.getValue();
            Event payload=batch.get(0).payload();

            if(batch.stream().anyMatch(a->
                !a.payload().equals(payload))) {
                throw new IllegalArgumentException(
                    "SOURCE_EVENT_PAYLOAD_CONFLICT:"
                    +entry.getKey());
            }
            Instant first=batch.stream()
                .map(Attempt::receivedAt)
                .min(Comparator.naturalOrder())
                .orElseThrow();
            out.add(new Canonical(
                payload,first,batch.size()));
        }
        out.sort(Comparator.comparing(
            c->c.event().id()));
        return List.copyOf(out);
    }

    public static Context fixtureContext(Clock clock) {
        Map<String,Long> ledger=new HashMap<>();
        for(Canonical c:canonicalize(fixture())) {
            Event e=c.event();
            if("VND".equals(e.currency())) {
                ledger.put(e.id(),
                    e.id().equals("E002")
                        ?2500L:e.amountMinor());
            }
        }
        return new Context(
            "orders-profile-W0-v1",
            time("10:00:00"),time("10:10:00"),
            time("10:15:00"),clock.instant(),
            new Manifest("manifest-W0-v1",
                Map.of("P0",6,"P1",6),
                true,true),
            "ledger-R1-verified",ledger);
    }

    public static void validate(
        Context context,List<Canonical> events
    ) {
        Set<String> ids=new HashSet<>();
        for(Canonical c:events) {
            Event e=c.event();
            if(!"T1".equals(e.tenant())
                ||!"ORDER_API".equals(e.source())
                ||!"SALE_CONFIRMED".equals(
                    e.eventKind())) {
                throw new IllegalArgumentException(
                    "WRONG_SOURCE_SCOPE");
            }
            if(!ids.add(e.id()))
                throw new IllegalArgumentException(
                    "DUPLICATE_CANONICAL_EVENT_ID");
            if(c.firstReceivedAt().isAfter(
                context.asOf())) {
                throw new IllegalArgumentException(
                    "RECEIPT_AFTER_ASOF");
            }
        }
    }

    public static SourceProfile sourceProfile(
        Context context,List<Canonical> events
    ) {
        validate(context,events);
        Map<String,Long> observed=new HashMap<>();
        Map<String,Long> onTime=new HashMap<>();
        for(Canonical c:events) {
            observed.merge(
                c.event().partition(),1L,Long::sum);
            if(!c.firstReceivedAt().isAfter(
                context.cutoff())) {
                onTime.merge(
                    c.event().partition(),1L,Long::sum);
            }
        }
        long timely=onTime.values().stream()
            .mapToLong(Long::longValue).sum();

        return new SourceProfile(
            context.manifest().expected(),
            events.size(),timely,observed,onTime,
            context.manifest().closed()
                &&context.manifest().verified());
    }

    static Check check(
        Event e,Rule rule,Outcome outcome,
        String reason
    ) {
        return new Check(
            e.id(),rule,outcome,reason);
    }

    public static List<Check> evaluate(
        Context context,List<Canonical> events
    ) {
        validate(context,events);

        Map<BusinessKey,Long> groupSize=
            new HashMap<>();
        for(Canonical c:events) {
            Event e=c.event();
            if(norm(e.orderId())!=null) {
                BusinessKey key=new BusinessKey(
                    e.tenant(),e.source(),
                    norm(e.orderId()),e.eventKind());
                groupSize.merge(key,1L,Long::sum);
            }
        }

        List<Check> results=new ArrayList<>();
        for(Canonical c:events) {
            Event e=c.event();

            boolean customer=norm(e.customerId())!=null;
            results.add(check(e,Rule.CUSTOMER_REQUIRED,
                customer?Outcome.PASS:Outcome.FAIL,
                customer?null:"MISSING_CUSTOMER"));

            boolean amount=e.amountMinor()!=null
                &&e.amountMinor()>0;
            results.add(check(e,Rule.AMOUNT_POSITIVE,
                amount?Outcome.PASS:Outcome.FAIL,
                amount?null:"NON_POSITIVE_AMOUNT"));

            boolean knownStatus=
                "SUBMITTED".equals(e.status())
                ||"FULFILLED".equals(e.status());
            results.add(check(e,Rule.STATUS_DOMAIN,
                knownStatus?Outcome.PASS:Outcome.FAIL,
                knownStatus?null:"INVALID_STATUS"));

            boolean vnd="VND".equals(e.currency());
            results.add(check(e,Rule.CURRENCY_EXPECTED,
                vnd?Outcome.PASS:Outcome.FAIL,
                vnd?null:"UNEXPECTED_CURRENCY"));

            String order=norm(e.orderId());
            BusinessKey key=new BusinessKey(
                e.tenant(),e.source(),order,e.eventKind());
            boolean unique=order!=null
                &&groupSize.getOrDefault(key,0L)==1L;
            results.add(check(e,Rule.BUSINESS_UNIQUE,
                unique?Outcome.PASS:Outcome.FAIL,
                unique?null:"DUPLICATE_BUSINESS_KEY"));

            boolean timely=!c.firstReceivedAt()
                .isAfter(context.cutoff());
            results.add(check(e,Rule.RECEIPT_CUTOFF,
                timely?Outcome.PASS:Outcome.FAIL,
                timely?null:"LATE_RECEIPT"));

            if("FULFILLED".equals(e.status())) {
                boolean email=norm(e.email())!=null;
                results.add(check(
                    e,Rule.EMAIL_IF_FULFILLED,
                    email?Outcome.PASS:Outcome.FAIL,
                    email?null:"MISSING_FULFILLED_EMAIL"));
            } else if("SUBMITTED".equals(e.status())) {
                results.add(check(
                    e,Rule.EMAIL_IF_FULFILLED,
                    Outcome.NOT_APPLICABLE,null));
            } else {
                results.add(check(
                    e,Rule.EMAIL_IF_FULFILLED,
                    Outcome.UNKNOWN,
                    "UNRESOLVED_STATUS_APPLICABILITY"));
            }

            if(!vnd) {
                results.add(check(
                    e,Rule.LEDGER_ACCURACY,
                    Outcome.UNKNOWN,
                    "CURRENCY_NOT_COMPARABLE"));
            } else {
                Long reference=context
                    .expectedVndAmount().get(e.id());
                if(reference==null||e.amountMinor()==null) {
                    results.add(check(
                        e,Rule.LEDGER_ACCURACY,
                        Outcome.UNKNOWN,
                        "REFERENCE_UNAVAILABLE"));
                } else {
                    boolean equal=reference.equals(
                        e.amountMinor());
                    results.add(check(
                        e,Rule.LEDGER_ACCURACY,
                        equal?Outcome.PASS:Outcome.FAIL,
                        equal?null:"LEDGER_AMOUNT_MISMATCH"));
                }
            }

            boolean inWindow=e.eventAt()!=null
                &&!e.eventAt().isBefore(
                    context.windowStart())
                &&e.eventAt().isBefore(
                    context.windowEnd());
            results.add(check(e,Rule.EVENT_WINDOW,
                inWindow?Outcome.PASS:Outcome.FAIL,
                inWindow?null:"EVENT_OUTSIDE_WINDOW"));
        }
        return List.copyOf(results);
    }

    public static Map<Rule,Counts> rollup(
        List<Check> checks
    ) {
        Map<Rule,Counts> counts=
            new EnumMap<>(Rule.class);
        for(Rule rule:Rule.values()) {
            long p=0,f=0,u=0,na=0,err=0;
            for(Check c:checks) {
                if(c.rule()!=rule)continue;
                switch(c.outcome()) {
                    case PASS -> p++;
                    case FAIL -> f++;
                    case UNKNOWN -> u++;
                    case NOT_APPLICABLE -> na++;
                    case ERROR -> err++;
                }
            }
            counts.put(rule,new Counts(p,f,u,na,err));
        }
        return Map.copyOf(counts);
    }

    public static long vndTotal(
        List<Canonical> events
    ) {
        long sum=0;
        for(Canonical c:events) {
            Event e=c.event();
            if("VND".equals(e.currency())
                &&e.amountMinor()!=null) {
                sum=Math.addExact(sum,e.amountMinor());
            }
        }
        return sum;
    }

    public static double quantileVnd(
        List<Canonical> events,double q
    ) {
        if(q<0||q>1)
            throw new IllegalArgumentException(
                "INVALID_QUANTILE");
        List<Long> sorted=events.stream()
            .map(Canonical::event)
            .filter(e->"VND".equals(e.currency())
                &&e.amountMinor()!=null)
            .map(Event::amountMinor)
            .sorted().toList();

        if(sorted.isEmpty())return Double.NaN;
        double index=q*(sorted.size()-1);
        int lo=(int)Math.floor(index);
        int hi=(int)Math.ceil(index);
        return sorted.get(lo)+
            (index-lo)*(sorted.get(hi)-sorted.get(lo));
    }

    public static void main(String[] args) {
        Clock fixed=Clock.fixed(
            time("10:20:00"),ZoneOffset.UTC);
        Context context=fixtureContext(fixed);
        List<Attempt> attempts=fixture();
        List<Canonical> events=canonicalize(attempts);
        SourceProfile source=sourceProfile(
            context,events);
        List<Check> checks=evaluate(
            context,events);

        long pass=checks.stream().filter(
            c->c.outcome()==Outcome.PASS).count();
        long fail=checks.stream().filter(
            c->c.outcome()==Outcome.FAIL).count();
        long unknown=checks.stream().filter(
            c->c.outcome()==Outcome.UNKNOWN).count();
        long na=checks.stream().filter(
            c->c.outcome()==Outcome.NOT_APPLICABLE).count();

        Set<String> failingIds=checks.stream()
            .filter(c->c.outcome()==Outcome.FAIL)
            .map(Check::eventId)
            .collect(Collectors.toSet());

        Set<String> pairs=checks.stream()
            .map(c->c.eventId()+":"+c.rule())
            .collect(Collectors.toSet());

        verify(attempts.size()==11,
            "11 raw attempts");
        verify(events.size()==10,
            "10 canonical events");
        verify(events.stream().filter(
            c->c.attempts()==2).count()==1,
            "one identical retry");

        verify(source.manifestTrusted()
            &&source.expected()==12
            &&source.observed()==10
            &&source.onTime()==9,
            "verified source 12/10/9");

        verify(checks.size()==90
            &&pairs.size()==90,
            "90 unique event-rule observations");
        verify(pass==73&&fail==9
            &&unknown==2&&na==6,
            "73/9/2/6 exact counts");
        verify(failingIds.equals(Set.of(
            "E002","E003","E004","E005",
            "E006","E007","E008","E009")),
            "eight distinct failed events");
        verify(vndTotal(events)==43000L,
            "43000 VND raw total");
        verify(quantileVnd(events,0.5)==5000.0
            &&quantileVnd(events,0.9)==9200.0,
            "VND median/p90");

        System.out.println(
            "attempts=11 canonical=10 expected=12");
        System.out.println(
            "sourceAsOf=10/12 onTime=9/12");
        System.out.println(
            "checks=90 PASS="+pass+" FAIL="+fail
            +" UNKNOWN="+unknown+" N/A="+na);
        System.out.println(
            "uniqueFailedEvents="+failingIds.size());
        System.out.println(
            "VND total="+vndTotal(events)
            +" median="+quantileVnd(events,0.5)
            +" p90="+quantileVnd(events,0.9));
        System.out.println(
            "Finance full-source gate: NOT READY "
            +"(source incomplete and hard failures)");
    }
}
```

### 26.1. Expected Printed Output

```text
attempts=11 canonical=10 expected=12
sourceAsOf=10/12 onTime=9/12
checks=90 PASS=73 FAIL=9 UNKNOWN=2 N/A=6
uniqueFailedEvents=8
VND total=43000 median=5000.0 p90=9200.0
Finance full-source gate: NOT READY
```

### 26.2. Known Limitations

- The code runs on an in-memory fixture and **does not** prove SQL transaction isolation or queue exactly-once semantics.
- The fixture hardcodes verified manifest/reference data; production needs authority, signatures, and evidence references.
- `Event.equals` detects payload mismatches in the demo; production requires canonical serialization/digests and schema versions.
- `String.strip()` may differ from SQL `BTRIM()` on Unicode.
- `quantileVnd` uses `double` strictly for **descriptive statistics**, never floating point for monetary reconciliation; money summation uses `long` and `Math.addExact`, while production should consider `BigDecimal`/`NUMERIC` with currency policies.
- The code stores `Outcome` without full evidence/measurement revisions; production should separate `Measurement.FINAL/UNTRUSTED/MISSING` and source rule lineage.
- Accepted/fact publication is omitted because **profiling is not a materialization decision**; consumer-specific gates must be implemented separately.

## 27. JUnit Jupiter 5: Testing Golden Profiling Outcomes

A sound profile needs tests with **independent oracles**, rather than asserting expected values by calling the method under test. For a Java 17 project with `junit-jupiter`, place the following in `ProfilingQuestionsDemoTest.java`:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ProfilingQuestionsDemoTest {
    ProfilingQuestionsDemo.Context context;
    List<ProfilingQuestionsDemo.Canonical> events;

    @BeforeEach
    void setup() {
        context=ProfilingQuestionsDemo.fixtureContext(
            Clock.fixed(
                ProfilingQuestionsDemo.time("10:20:00"),
                ZoneOffset.UTC));
        events=ProfilingQuestionsDemo.canonicalize(
            ProfilingQuestionsDemo.fixture());
    }

    @Test
    void manifestVsObservedAndCutoff() {
        var source=ProfilingQuestionsDemo.sourceProfile(
            context,events);
        assertAll(
            ()->assertTrue(source.manifestTrusted()),
            ()->assertEquals(12,source.expected()),
            ()->assertEquals(10,source.observed()),
            ()->assertEquals(9,source.onTime()),
            ()->assertEquals(6L,
                source.observedByPart().get("P0")),
            ()->assertEquals(4L,
                source.observedByPart().get("P1")),
            ()->assertEquals(3L,
                source.onTimeByPart().get("P1"))
        );
    }

    @Test
    void retryIsNotAnEleventhSourceEvent() {
        assertEquals(11,
            ProfilingQuestionsDemo.fixture().size());
        assertEquals(10,events.size());
        assertEquals(1,events.stream()
            .filter(c->c.attempts()==2).count());
    }

    @Test
    void allNineRulesRunOncePerCanonicalEvent() {
        var checks=ProfilingQuestionsDemo.evaluate(
            context,events);
        assertEquals(90,checks.size());
        assertEquals(90,checks.stream()
            .map(c->c.eventId()+":"+c.rule())
            .distinct().count());
    }

    @ParameterizedTest
    @CsvSource({
        "PASS,73",
        "FAIL,9",
        "UNKNOWN,2",
        "NOT_APPLICABLE,6"
    })
    void exactOutcomeCounts(String code,long expected) {
        var outcome=ProfilingQuestionsDemo.Outcome
            .valueOf(code);
        var count=ProfilingQuestionsDemo.evaluate(
            context,events).stream()
            .filter(c->c.outcome()==outcome)
            .count();
        assertEquals(expected,count);
    }

    @Test
    void accuracyUnknownForWrongCurrency() {
        var check=ProfilingQuestionsDemo.evaluate(
            context,events).stream()
            .filter(c->c.eventId().equals("E008")
                &&c.rule()==ProfilingQuestionsDemo
                    .Rule.LEDGER_ACCURACY)
            .findFirst().orElseThrow();
        assertEquals(
            ProfilingQuestionsDemo.Outcome.UNKNOWN,
            check.outcome());
        assertEquals(
            "CURRENCY_NOT_COMPARABLE",check.reason());
    }

    @Test
    void missingEmailAndUnknownApplicabilityDiffer() {
        var checks=ProfilingQuestionsDemo.evaluate(
            context,events);
        var outcomes=checks.stream()
            .filter(c->c.rule()==ProfilingQuestionsDemo
                .Rule.EMAIL_IF_FULFILLED)
            .collect(Collectors.toMap(
                ProfilingQuestionsDemo.Check::eventId,
                ProfilingQuestionsDemo.Check::outcome));
        assertAll(
            ()->assertEquals(
                ProfilingQuestionsDemo.Outcome.FAIL,
                outcomes.get("E005")),
            ()->assertEquals(
                ProfilingQuestionsDemo.Outcome.UNKNOWN,
                outcomes.get("E006")),
            ()->assertEquals(
                ProfilingQuestionsDemo.Outcome.NOT_APPLICABLE,
                outcomes.get("E001"))
        );
    }

    @Test
    void exactFailedEventIdentities() {
        var ids=ProfilingQuestionsDemo.evaluate(
            context,events).stream()
            .filter(c->c.outcome()==
                ProfilingQuestionsDemo.Outcome.FAIL)
            .map(ProfilingQuestionsDemo.Check::eventId)
            .collect(Collectors.toSet());

        assertEquals(Set.of(
            "E002","E003","E004","E005",
            "E006","E007","E008","E009"),ids);
    }

    @Test
    void currencySafeDistribution() {
        assertEquals(43000L,
            ProfilingQuestionsDemo.vndTotal(events));
        assertEquals(5000.0,
            ProfilingQuestionsDemo.quantileVnd(
                events,0.5));
        assertEquals(9200.0,
            ProfilingQuestionsDemo.quantileVnd(
                events,0.9));
    }

    @Test
    void alteredSameIdPayloadMustBeRejected() {
        var attempts=new ArrayList<>(
            ProfilingQuestionsDemo.fixture());
        var original=attempts.get(0).payload();
        var changed=new ProfilingQuestionsDemo.Event(
            original.id(),original.tenant(),
            original.source(),original.partition(),
            original.orderId(),original.eventKind(),
            original.customerId(),original.status(),
            original.email(),9999L,
            original.currency(),original.eventAt());

        attempts.add(new ProfilingQuestionsDemo.Attempt(
            "D001_MUTATED",changed,
            ProfilingQuestionsDemo.time("10:19:00")));

        assertThrows(IllegalArgumentException.class,
            ()->ProfilingQuestionsDemo.canonicalize(
                attempts));
    }
}
```

**This is instructional code**, not a claim that tests have been compiled or executed. When moving to a real project, add integration tests for PostgreSQL, manifest verification, source identity conflicts, Unicode normalization, reference timeouts, temporal boundaries, and scale/overflow.

## 28. Denominators, Measurement State, and Trustworthiness

A report must display the **right denominators**:

| Measurement | Numerator | Denominator | Notes |
|---|---:|---:|---|
| Source observed completeness | 10 | 12 expected | Manifest verified |
| Source on-time completeness | 9 | 12 expected | Cutoff inclusive |
| Customer presence | 9 | 10 observed canonical | E003 blank |
| Known-applicable email presence | 2 | 3 FULFILLED | E006 applicability UNKNOWN |
| Currency VND conformance | 9 | 10 observed canonical | E008 USD |
| Unique event IDs | 10 | 10 canonical | Excluding attempts |
| Business key uniqueness at event level | 8 | 10 canonical | 2 affected IDs |
| Ledger accuracy among comparable | 8 | 9 comparable VND | E008 UNKNOWN |
| Rule evaluation coverage | 90 | 90 expected pairs | Does not replace source gate |

### 28.1. Outcome State vs. Measurement State

`Outcome=FAIL` can mean **fully measured and confirmed defective**. `Outcome=UNKNOWN` can mean **evaluated yet lacking unit/reference/applicability**. `MISSING_MEASUREMENT` means the check **never ran or failed to persist**.

```text
Evaluation result:
  PASS / FAIL / UNKNOWN / NOT_APPLICABLE / ERROR

Measurement state:
  FINAL / PROVISIONAL / MISSING / UNTRUSTED

Source evidence state:
  VERIFIED_CLOSED / UNVERIFIED / OPEN
```

Never turn `MISSING_MEASUREMENT` into `PASS`, and never default to 100% when expected population=0 without an approved valid-empty policy. Sometimes a report should display **"not computable / UNKNOWN"** instead of a number.

## 29. Sampling or Full Scan?

With 10 canonical events, a full scan is trivial. With billions of events, distinguish:

| Method | Best suited for | Limitations |
|---|---|---|
| Full-scope deterministic | Hard uniqueness, critical completeness/reconciliation | Potentially high compute cost |
| Stratified sample | Estimating profiles by tenant/partition/risk | Requires weights/confidence intervals |
| Random sample | Fast exploration of large distributions | Easily misses rare high-impact errors |
| Systematic sample | Periodic patterns, audits | May align with periodic source patterns |
| Approximate sketches/HLL | Cardinality estimation at massive scale | Does not replace exact hard gates |
| Reservoir/stream sample | Long-running streaming data | Distribution depends on sampling design |
| Incremental profile | Updating from new partitions | Corrections/retractions must be handled |

### 29.1. The "Clean Sample" Trap

A 100-event sample with zero errors does not prove a billion events have zero errors. Confidence intervals and sampling errors require knowing the **sampling design**; never treat `sample PASS rate` as a guarantee for hard quality acceptance.

### 29.2. Metadata to Record When Sampling

```text
population ID and size
sampling frame
strata and inclusion probabilities
sample size by group
seed / deterministic selection rule
as-of / snapshot
estimator and weighting
confidence method / uncertainty
missingness and exclusions
limitations
```

If partition P1 has only four observed events while the manifest expects six, sampling from observed rows **cannot discover** the two missing IDs; reconcile source metadata separately.

## 30. Stratified Profiling: Avoiding Masked Concentrated Errors

Data may have a 100% rate in P0 while P1 is source-incomplete:

```text
P0 expected 6 observed 6 ontime 6
   source observed completeness 100%

P1 expected 6 observed 4 ontime 3
   source observed completeness 66.6667%
   on-time completeness          50.0000%

Global observed completeness
   10/12 = 83.3333%
```

Stratify further by:

- Tenant, source system, entity type.
- Business window, event day/weekday/hour.
- Producer version/schema version, connector, pipeline release.
- Region, country, currency, and channel where contracts permit.
- First-time vs. existing customer, order value band.
- Reference data version and data correction revision.

### 30.1. Simpson's Paradox and Weighting

`(pass_P0+pass_P1)/(n_P0+n_P1)` is an event-weighted rate; averaging `(rate_P0+rate_P1)/2` weights partitions equally. The two match only in special cases. If population mix shifts over time, the aggregate rate can worsen even while every subgroup rate improves. Always publish **group denominators and weighting policy**.

## 31. From One-Time Profile to Baseline

A day-one profile gives an **initial reference point**, not yet a stable baseline. To build a baseline:

1. Lock the metric contract and maintain rule/normalization versions.
2. Gather enough business windows/cycles representing normal source schedules.
3. Check gaps, retry/late corrections, and historical reference availability.
4. Stratify by source, tenant, weekday, seasonality, and producer version.
5. Exclude **known incidents** while separating legitimate seasonal swings.
6. Compute median/MAD/quantiles or suitable models; record the training window.
7. Propose thresholds aligned with **consumer impact** and owner approvals.
8. Monitor the monitor itself to separate **zero errors** from **unmeasured**.
9. When rule semantics change, build a new baseline or run a backtest/bridge; never splice series silently.

### 31.1. When Should Alerts Fire?

- Clear hard-rule violations, especially uniqueness/accuracy/reference failures.
- Source manifest missing partitions or completeness below contract.
- Timeliness breaching source schedules/cutoffs.
- Drift/outliers backed by evidence relative to baseline and business segment.
- Collector failing to report on schedule, unavailable references, or missing evaluations.

Never tune thresholds solely to quiet alerts at the expense of consumer risk. Statistical anomalies trigger investigation; hard contract failures are control events with distinct priority.

## 32. Turning Findings into Investigation Questions

A strong profiling output pairs **observations, evidence, potential impact, and open questions**.

| Finding | What is known | What is unknown | Questions for owner |
|---|---|---|---|
| P1 missing 2 by count | Verified expected 6 vs. observed 4 | IDs/amounts of the two events | Does source have a sequence inventory/replay? |
| E003 customer blank | Requiredness fails | Which mapping produced blank? | Upstream NULL/sentinel? |
| E004 amount 0 | Invalid under fixture contract | Valid free-order exception? | Should contract allow zero? |
| E006 status PENDING_X | Outside approved domain | New enum or producer bug? | Where is the schema change request? |
| E008 USD | Violates currency contract | Unit mapping/source exception? | Who can fix amount/currency? |
| O007 E007/E009 | Two IDs share business key | Duplicate submit or correction? | What are event/revision semantics? |
| E009 late | First receipt 10:17 > cutoff 10:15 | Producer/queue lag root cause | Traces or clock skew? |
| E002 ledger mismatch 500 | Comparable and differs from reference | Wrong source or wrong ledger revision? | Ledger effective time and owner? |
| Email E005 missing | FULFILLED + NULL email | Which source supplies email? | Valid conditional exemption? |

**Never record root cause as "producer bug" from a rule FAIL alone.** Confirm the violation first, then establish root cause via traces, replays, and corroborating evidence.

## 33. Which Questions Should Be Prioritized First?

Use this investigation sequence:

1. **Can we trust the measurement?** Are manifest, source snapshot, and collector complete?
2. **What is the consumer risk?** Do missing sources, settlement duplicates, or monetary mismatches carry hard impact?
3. **What is the affected scope?** Distinct event IDs, partitions, tenants, business groups.
4. **Can we safely isolate?** Quarantine/hold only impacted scope rather than halting the entire pipeline unnecessarily.
5. **Who can verify the cause?** Source owner, reference owner, engineering.
6. **What evidence closes the question?** New source revision, exact reconciliation, next-window monitoring.

A dashboard ranking issues solely by `COUNT(rule_failures)` can misprioritize: one critical monetary mismatch may generate only one failing row. Assign severity, scope, urgency, and uncertainty per approved policy; never call "amount potentially affected" a confirmed loss.

## 34. Lifecycle of a Profiling Report

```text
SOURCE CONTRACT + BUSINESS QUESTION
             ↓
     VERIFIED SNAPSHOT/AS-OF
             ↓
      GRAIN + POPULATION
             ↓
 STRUCTURE / COLUMN / RELATION PROFILE
             ↓
  MANIFEST / REFERENCE / TEMPORAL CHECK
             ↓
  EVIDENCE + UNKNOWN / N/A EXPLICIT
             ↓
  FINDINGS + ROOT-CAUSE HYPOTHESES
             ↓
  RULE PROPOSALS + OWNER REVIEW
             ↓
  GOLDEN TESTS + VERSIONED METRICS
             ↓
  MONITORING + REPLAY/CORRECTIONS
```

### 34.1. Never Mutate Data Directly from a Profiling Script

Profiling must be **read-only**. Seeing E002 differ from the ledger by 500 does not authorize running `UPDATE source_amount=2500`. Owners must establish authority, correction revisions, lineage, quarantine, and consumer impact. A rerun on a corrected snapshot should produce a **new revision**, never overwriting historical evidence.

### 34.2. Composite Data Quality Scores Are Secondary

Dimension scores can be aggregated with business weights, yet a 95/100 score does not make an incomplete manifest complete or remove a settlement duplicate. Consumer readiness depends on **hard gates** and measurement trustworthiness, never a composite score alone.

## 35. Privacy and Safety During Profiling

Profiling often touches raw data directly. Before running:

- Profile only **authorized scope**; never export full raw PII.
- Use **aggregate counts, hashed/opaque event IDs, and restricted evidence refs**.
- Limit sample rows in reports; redact emails, phones, and payment details.
- Follow retention, purpose limitation, access/audit, and encryption policies.
- Never write confidential payloads into SQL/Java/JUnit/CI logs.
- Never run live production `UPDATE`/`DELETE` or ungoverned temp tables.
- Enforce query timeouts/resource budgets, running against read replicas or test snapshots where permitted.
- Label approximate stats as estimated with error bounds.
- Guard against small-group re-identification when publishing reports.

In this fixture, `a@example.test` and `b@example.test` are synthetic; real reports should show only **counts** or restricted evidence refs.

## 36. Performance: Profiling at Scale While Remaining Trustworthy

With billions of rows:

### 36.1. Categorize Scan Tiers

- **Cheap metadata:** schemas, partition inventories, file sizes, manifests; fast, but never replaces row-level profiles.
- **Partition-scoped aggregation:** daily/hourly, tenant/source segments; leverages pruning.
- **Exact critical checks:** identity conflicts, business-grain uniqueness, source/fact parity.
- **Approximate exploratory checks:** sampled histograms, top-k, distinct estimates when strictly generating hypotheses.
- **Incrementally maintained profiles:** update by partition while handling late arrivals, corrections, deletions, and SCD revisions.

### 36.2. Query Design

- `SELECT` only the columns being profiled; avoid `SELECT *` or full raw exports.
- Guarantee a consistent snapshot across related queries.
- Use stats/`EXPLAIN` for planning, without treating optimizer estimates as audit-exact counts.
- Bound grouping cardinality; full distinct lists can be huge.
- Record query hashes, snapshot IDs, row counts, predicates, normalized keys, and durations.
- Never run `LIMIT 1000` and publish it as a global NULL rate; it describes only those 1,000 rows.
- Hard uniqueness gates must be exact or followed by exact verification, never HLL alone.

## 37. Sixty-Question Test Matrix

These IDs are **proposed test cases**, not a claim that 60 automated tests have been executed.

| ID | Scenario | Expected / answer |
|---|---|---|
| P01 | Receive exact 11 raw attempts | `attempt_count=11` |
| P02 | E008 identical-payload retry | One canonical E008 |
| P03 | Same-ID changed payload | Conflict, never silent dedup |
| P04 | Duplicate attempt ID | Reject |
| P05 | Canonical unique source IDs | 10 |
| P06 | Distinct business keys | 9 |
| P07 | Duplicate group O007 | E007,E009 |
| P08 | Cross-partition duplicate | Still detected |
| P09 | Same order in different tenant | Different namespace |
| P10 | Same order with different event kind | Governed by business contract |
| P11 | Verified manifest expected | 12 |
| P12 | P0 expected/observed | 6/6 |
| P13 | P1 expected/observed | 6/4 |
| P14 | Missing as-of | 2 by count |
| P15 | Source as-of rate | 10/12 |
| P16 | Source on-time rate | 9/12 |
| P17 | E009 received late | FAIL cutoff |
| P18 | E010 at inclusive cutoff | PASS |
| P19 | Cutoff + 1 ns | FAIL |
| P20 | EventAt at windowStart | PASS |
| P21 | EventAt at windowEnd | FAIL |
| P22 | Unverified manifest | UNKNOWN/UNTRUSTED |
| P23 | Expected partition unobserved | Missing count, never omitted |
| P24 | Manifest expected 0 | Valid-empty policy |
| P25 | E003 whitespace customer | Missing after trim |
| P26 | Null customer | Missing |
| P27 | Non-blank customer | Present |
| P28 | E004 amount 0 | Non-positive |
| P29 | Amount -1 | Invalid per contract |
| P30 | Positive USD amount E008 | Positivity PASS, currency FAIL |
| P31 | E006 status PENDING_X | Domain FAIL |
| P32 | SQL NOT IN with NULL | Handle IS NULL separately |
| P33 | Raw NULL email | 8/10 |
| P34 | Known-applicable email | 3 |
| P35 | Applicable email present | 2 |
| P36 | Conditional email FAIL | E005 |
| P37 | Conditional email UNKNOWN | E006 |
| P38 | Email N/A on SUBMITTED | 6 events |
| P39 | Comparable VND ledger | 9 |
| P40 | Ledger PASS | 8 |
| P41 | Ledger FAIL | E002, abs delta 500 |
| P42 | Ledger accuracy UNKNOWN | E008 |
| P43 | Reference timeout | UNKNOWN/ERROR, not NOT_FOUND |
| P44 | Event–rule count | 10×9=90 |
| P45 | Rule PASS count | 73 |
| P46 | Rule FAIL count | 9 |
| P47 | Rule UNKNOWN count | 2 |
| P48 | Rule N/A count | 6 |
| P49 | Distinct failed events | 8 |
| P50 | Missing rule result | Evaluation coverage failure |
| P51 | Duplicate rule-result pair | Executor/result conflict |
| P52 | VND events | 9 |
| P53 | VND raw total | 43000 |
| P54 | VND median | 5000 |
| P55 | VND continuous p90 | 9200 |
| P56 | USD included in VND SUM | Reject unit mixing |
| P57 | Raw retry at 10:19 | Does not refresh event freshness |
| P58 | Two missing source IDs | IDs/amounts UNKNOWN |
| P59 | High profile score, hard source FAIL | Consumer not READY |
| P60 | Correction/replay | New revision, old evidence retained |

## 38. Twenty Worked Exercises

### 38.1. Exercise A — Purpose of Profiling

Someone runs `COUNT(*)` and `COUNT(col)` and claims data quality has been checked. Comment?

**Solution:** Insufficient. You also need grain, verified expected source, schema/domains, distributions, cross-column conditional rules, uniqueness, timeliness, accuracy references, evidence/coverage, and consumer purpose. Count/null checks are only **one part** of profiling.

### 38.2. Exercise B — 11 Attempts, 10 Events

A source has 11 delivery attempts; E008 was sent twice with identical payloads.

**Solution:** **10** canonical unique events, **1** extra transport attempt. Never use 11 as the event-quality denominator. Same-ID/different-payload must be flagged as a conflict rather than dropped.

### 38.3. Exercise C — Source Completeness

Manifest P0=6, P1=6; as-of observed P0=6, P1=4.

**Solution:** Expected 12, observed 10, missing 2 by count. Completeness `10/12≈83.3333%`. Never assume the two missing IDs are E011/E012 if the manifest lacks an ID inventory.

### 38.4. Exercise D — On-Time Differs from As-Of

E009 arrived at 10:17Z after cutoff 10:15Z; E010 arrived exactly at cutoff. Two source IDs are still missing as of evaluation.

**Solution:** On-time 9/12=75%, missed-cutoff 3: late E009 + two unseen. As-of observed 10/12; E009 still belongs to observed-as-of.

### 38.5. Exercise E — Blank Differs from NULL

E003 customer contains three spaces.

**Solution:** Under fixture normalization, `NULLIF(BTRIM(customer_id),'') IS NULL`; customer completeness is **9/10**. Plain `IS NOT NULL` misses blanks.

### 38.6. Exercise F — Raw Missing Email

Eight events have NULL email; only FULFILLED E005 is missing email. E006 has an invalid status.

**Solution:** Raw email NULL share **8/10=80%**; conditional requiredness PASS 2 / FAIL 1 / N/A 6 / UNKNOWN 1; known-applicable completeness **2/3≈66.6667%**. Never call 80% the violation rate.

### 38.7. Exercise G — UNKNOWN or N/A?

E006 has status `PENDING_X` (neither SUBMITTED nor FULFILLED) and NULL email.

**Solution:** Status validity FAIL; email applicability **UNKNOWN**, because evidence is insufficient to know whether email is required. Never mark N/A just to raise pass rates.

### 38.8. Exercise H — Positivity and Currency

E008 has amount 8,000, currency USD, while the source expects VND only.

**Solution:** Amount positivity PASS, currency contract FAIL, and ledger accuracy UNKNOWN due to incomparable unit/reference. Never add 8,000 USD to VND.

### 38.9. Exercise I — Evidence-Backed Accuracy

E002 has amount 2,000 VND; reference ledger-R1 confirms 2,500 VND.

**Solution:** FAIL accuracy, signed delta -500 VND, absolute delta 500 VND. Do not call it a confirmed financial loss; verify authoritative reference and transaction semantics.

### 38.10. Exercise J — One Duplicate Group, Two Affected IDs

E007/E009 have different source IDs for the same order O007 and event kind.

**Solution:** One duplicate business-key group, **two affected events**; 9/10 distinct business keys. If the contract specifies one `SALE_CONFIRMED` per order, both E007 and E009 violate uniqueness.

### 38.11. Exercise K — Rolling Up Rule Outcomes

Nine required rules across 10 canonical events.

**Solution:** Expected 90 observations: **73 PASS + 9 FAIL + 2 UNKNOWN + 6 N/A**. Verify 90 **unique event–rule pairs**, not merely row count 90.

### 38.12. Exercise L — How Many Unique Failed Events?

E009 fails uniqueness and cutoff; E006 fails status and has email UNKNOWN; E008 fails currency and has ledger UNKNOWN.

**Solution:** **8 unique failed event IDs**: E002, E003, E004, E005, E006, E007, E008, E009. There are 9 FAIL occurrences because E009 has two FAILs; UNKNOWN does not add to FAIL.

### 38.13. Exercise M — Unit-Consistent Distribution

Nine VND amounts: 0, 1000, 2000, 3000, 5000, 6000, 7000, 9000, 10000.

**Solution:** Min 0, median 5,000, continuous p90=9,200, max 10,000, sum 43,000 VND. USD E008 is excluded from VND sums and histograms.

### 38.14. Exercise N — Is an Outlier Always Wrong?

E010 amount 10,000 is the maximum value.

**Solution:** **Do not automatically conclude it is wrong.** Investigate against segment/baseline. E010 passes positivity and ledger checks in the fixture; outlier flags are signals, not proof of accuracy FAIL.

### 38.15. Exercise O — What Does Freshness Measure?

At as-of 10:20Z, last raw retry was 10:19Z, latest canonical first receipt 10:17Z, latest `eventAt` 10:09Z.

**Solution:** Raw attempt recency 1 minute, first-receipt recency 3 minutes, event-time freshness 11 minutes. Each measures a different layer; retries do not bring new source events.

### 38.16. Exercise P — Incomplete Profile

A dashboard computes rule pass rates across 10 observed events and sees 90/90 checks ran. Can it report 100% source quality?

**Solution:** No. **Evaluation coverage is 90/90=100% on observed events**, yet source completeness is 10/12≈83.33%. Two unreceived events could not be evaluated.

### 38.17. Exercise Q — SQL NULL Trap

A query uses `WHERE status NOT IN ('SUBMITTED','FULFILLED')` to find invalid statuses.

**Solution:** For NULL, `NOT IN` returns UNKNOWN, so the query misses NULL rows. Use `status IS NULL OR status NOT IN (...)` and pin blank/sentinel contract rules.

### 38.18. Exercise R — Sampling a Clean Partition

A sample from P0 shows expected=observed=6. A learner declares the entire source complete.

**Solution:** Wrong. P1 has expected 6, observed 4. Per-partition manifests and full source coverage are required; clean P0 cannot extrapolate to P1.

### 38.19. Exercise S — SQL and Java Disagreement

PostgreSQL `BTRIM` treats a Unicode string as present while Java `strip` treats it as blank.

**Solution:** **Normalization mismatch**. Write cross-runtime Unicode/locale golden vectors, version the normalization policy, and ensure SQL/Java share exact semantics before comparing metrics.

### 38.20. Exercise T — After Profiling, Who Decides READY?

The profile shows two missing source events, one late arrival, a business duplicate, and a ledger mismatch. Finance wants full-source settlement.

**Solution:** **Not READY / BLOCK** under the hypothetical hard source and financial gates, even though many checks PASS. Profiling presents evidence, risks, and unresolved questions; business/data consumer owners approve policies or waivers, not ad-hoc SQL authors.

## 39. Twenty-Step Runbook: From Questions to Usable Results

1. Identify use case, owner, and **consequences of bad data**.
2. Document source contract, versions, schema, and source/canonical/business grain.
3. Capture immutable source snapshot, event window, cutoff, as-of, and time zone.
4. Read verified manifest: expected partitions, counts, and IDs if available.
5. Check raw attempts, retries, and payload conflicts **before** canonicalizing.
6. Compare source expected vs. observed and detect missing/unexpected partitions.
7. Profile schema/parse rejects and field physical/logical types.
8. Define missingness: NULL, blank, malformed, sentinel, N/A.
9. Profile column counts, distincts, min/max, and top values.
10. Segregate units/currencies before histograms, sums, or percentiles.
11. Check cross-column conditional requirements.
12. Check business uniqueness across the right namespace/grain, including cross-partition.
13. Check event-time/receipt-time and inclusive/exclusive boundaries.
14. Reconcile against authoritative references, preserving UNKNOWN when uncomparable.
15. Verify expected rule results and measurement completeness.
16. Stratify findings by tenant/source/partition/window.
17. Separate **confirmed violations** from **outliers** and **root-cause hypotheses**.
18. Produce a profile report with numerators/denominators, source, evidence, and limitations.
19. Review with producer/data steward/consumer to lock rules, actions, and hard gates.
20. Persist profile lineage, build baselines/monitoring, and replay with new revisions upon correction.

### 39.1. Sample Stakeholder Summary Statement

> "On snapshot `orders-profile-W0-v1`, the manifest verifies 12 source events, of which 10 arrived as of 10:20Z and 9 arrived before the 10:15Z cutoff. Across the 10 canonical events, 9 checks/event produced 90 outcomes (73 PASS, 9 FAIL, 2 UNKNOWN, 6 N/A). One business-key duplicate group involves E007/E009; VND accuracy has one mismatch (E002, absolute delta 500 VND) and one incomparable USD event (E008). Evidence does not support using this feed for full-source Finance settlement; producer and ledger owners must verify missing items, defects, and remediation policy."

This is a **fixture-specific conclusion**, not representative of production data.

## 40. Common Pitfalls

| Mistake | Consequence | Right practice |
|---|---|---|
| Starting with COUNT without defining grain | Incomparable counts | Contract + population first |
| Using raw attempts as event counts | Retries inflate event counts | Canonicalize with evidence |
| `DISTINCT` before payload-conflict check | Masks source identity conflicts | Digest verification |
| Treating observed as expected | Source automatically looks 100% | Verified manifest |
| Skipping `LEFT JOIN` from expected partitions | Drops missing P1 | Manifest → observed join |
| Reporting missing IDs when only counts are known | Fabricates evidence | Mark identities unknown |
| Mixing late arrivals with missing-as-of | Double counting | Separate cutoff vs. as-of |
| Using latest retry as newest event | False freshness | Separate eventAt vs. first receipt |
| Mixing UTC/local dates without pinning timezone | Window drift | Typed Instant/TIMESTAMPTZ |
| Omitting `endExclusive` boundary | Overlapping windows | Half-open `[start,end)` |
| NULL-only check, ignoring blank/sentinel | Under-counts missingness | Versioned normalization |
| Treating column-wide NULL emails as FAIL | False conditional errors | Applicable denominator |
| Unknown status → email N/A | Hides dependency | UNKNOWN |
| Turning UNKNOWN/ERROR into PASS | False green | Typed outcomes/evidence |
| Adding USD into VND | Wrong monetary totals | Segregate units |
| Positivity PASS → Accuracy PASS | Conflates dimensions | Verified ledger/reference |
| Reference timeout → not found | Wrong root cause | UNKNOWN/ERROR |
| Using `COUNT(DISTINCT order)` to pick a winner | Hides business duplicates | Affected-group evidence |
| Confusing 9 FAILs with 9 failing events | Double-counts E009 | Distinct failed IDs |
| P90 without stating algorithm | SQL/Java diverge | Document CONT/DISC |
| Treating outliers as automatic data errors | False positives | Owner review + context |
| Profiling only accepted facts | Masks quarantined anomalies | Profile canonical/raw separately |
| Green sample → clean entire source | Misses rare errors | Scope and confidence |
| `LIMIT 1000` → global metric | Selection bias | Sample contract |
| Approximate distinct as hard uniqueness gate | Sketch error | Exact verification |
| Output has code version but lacks reference | Unreproducible | Full lineage |
| Merging metrics across rule versions | False trend/drift | Metric contract versioning |
| Collector down → `fail_count=0` | Unmeasured looks clean | MISSING_MEASUREMENT |
| Posting raw PII in tickets | Data leak | Opaque IDs / restricted refs |
| Profile script `UPDATE`s production | Breaks audit/source authority | Read-only, approved corrections |
| High composite score → Finance READY | Bypasses hard gates | Consumer-specific readiness |

## 41. Key Takeaways

**Data profiling begins with asking the right questions**, not with a chart or a SQL query. Before measuring, establish **who uses the data, what a row means, how many source records are expected, whether the source is final, which fields are conditionally required, and which units, timestamps, and references are authoritative**.

In the fixture, **11 raw attempts correspond to 10 canonical events**, while the manifest expects **12**; **10/12** arrived as-of and **9/12** met the cutoff. Nine checks per event yield **90 outcomes = 73 PASS + 9 FAIL + 2 UNKNOWN + 6 NOT_APPLICABLE**, yet only **8 unique event IDs** carry at least one FAIL. Verified accuracy across nine VND events is **8/9 PASS**, with USD E008 remaining UNKNOWN. The VND distribution has **sum 43,000, median 5,000, continuous p90=9,200**, without mixing USD.

The greatest value of data profiling is **knowing what has been proven and what cannot yet be concluded**. Follow-up questions evolve into **rule contracts, tests, remediation actions, and monitoring signals backed by clear denominators, evidence, and owners**. Only then does DATA_QUALITY empower safe decision-making rather than merely certifying that data "matches a format."
