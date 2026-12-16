# Managing Terms, Metric Definitions, and Authoritative Sources

A data quality report shows **"Customer ID completeness: 81.82%"**, while the operations team reports **75%** and the data governance team reports **66.67%**. None of the three teams necessarily calculated incorrectly: the first team may have computed it only over records that arrived in the system, the second over **all expected orders**, and the third may require Customer IDs to be **verified against an authoritative source**. A governance failure occurs when three ratios share **the same KPI name** without publishing their denominator, rule, authoritative source, and cutoff timestamp.

The lesson **"Managing Terms, Metric Definitions, and Authoritative Sources"** belongs to the **Quality Governance** chapter in the **DATA_QUALITY** module. It presents how to build a **business glossary**, a **metric contract**, and an **authoritative source register**, along with ownership, approval lifecycle, change history, and usage controls. Learners practice with **PostgreSQL** and **Java 17** to reproduce results on the same dataset, verify denominators, snapshots, uniqueness, and point-in-time reference sources.

The DATA_QUALITY scope evaluates data across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, rather than checking format alone. For check results to be explainable and comparable over time, each concept, rule, KPI, and authoritative source must have **clear semantics, scope of applicability, version, accountable owner, and traceable evidence**.

> **Core principle:** No single "authoritative source for all cases" or "completeness rate" exists independently of the business question. Organizations must govern **term → measurement → data source → time-based version → approval accountability → execution evidence** as an auditable contract.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **business glossary, data dictionary, data catalog, metric catalog, rule catalog, data contract, and authoritative source**.
2. Design a term with a **canonical name, definition, exclusions, examples, synonyms, owner, scope, effective interval, and version**.
3. Identify the **grain** of an entity, raw arrival, logical record, evaluation run, and finding before computing a KPI.
4. Write a **metric contract** specifying numerator, denominator, eligibility, `UNKNOWN` outcomes, cutoff time, snapshot, unit, grouping dimensions, and rounding rules.
5. Distinguish **completeness on received data** from **end-to-end completeness on expected data per manifest**.
6. Select an authoritative source by **concept/attribute, effective period, business domain, and intended purpose**, not merely by system name.
7. Distinguish **system of record, source of truth, golden record, reference data, and derivative/mart**.
8. Handle reference sources that are **missing, late, inconsistent, conflicting, or multi-versioned** without silently turning `UNKNOWN` into `FAIL` or `PASS`.
9. Manage **valid time, system time, evaluation as-of, publication time**, corrections, and historical restatements.
10. Design **RACI, approval workflows, semantic versioning, deprecation, and impact assessments**.
11. Apply governance to **completeness, validity, accuracy, consistency, uniqueness, and timeliness** using metrics with verifiable denominators.
12. Use PostgreSQL to build a sample dataset of **12 expected orders, 11 unique received orders, and 12 raw arrivals**, measuring KPIs of 9/12, 9/11, and 8/9.
13. Write Java 17 code to reproduce denominators and verify invariants using **shared definitions and pinned input snapshots**.
14. Build lineage from source → rule → metric → dashboard and detect **semantic drift**.
15. Detect governance anti-patterns such as **ambiguous metric naming, arbitrary source-of-truth switching, unversioned history edits, and using the latest reference to evaluate past data**.
16. Complete scenario exercises, checklists, and a metric contract change request template.

## 2. Why Is Term Governance Part of Quality Control?

Suppose four teams refer to "valid order count":

- **API team:** number of raw JSON payloads parsed successfully.
- **Payments team:** number of orders successfully reconciled with the settlement ledger.
- **Operations team:** number of orders with zero quality findings.
- **Product team:** number of orders in `CONFIRMED` status.

All four may represent **four distinct concepts** and cannot be merged under a single label `valid_orders`. If each team writes its own formula, the same dashboard will contain incomparable ratios, false alerts, and decisions with unclear accountability.

| Problem | Consequence | Governance Control |
|---|---|---|
| Term "received order" is ambiguous | Raw retries are counted as new orders | Define grain + identity |
| "Completeness" omits denominator | Dropped partitions still yield rising rates | Metric contract + manifest |
| "Valid customer" omits authority | Wrong master lookup; secondary sources disagree | Attribute-level source register |
| Metric applies latest policy to history | Past KPIs change silently | Versioned evaluation |
| Multiple teams share a metric name with different formulas | Conflicting reports | Certified metric IDs and aliases |
| Rule is disabled while dashboard stays green | Metric stops being checked | Rule coverage + self-monitoring |
| Reference outage treated as "not found" | Surge in false failures | `UNKNOWN` state and reference health |
| Records edited in place without keeping raw | Loss of audit trail and reproducibility | Immutable evidence + corrections |

Data quality is not just running an `IS NOT NULL` query. A trustworthy KPI must answer **"what is measured, on whom, from where, when, under which rule, who approved it, and which version?"**.

## 3. Distinguishing Six Key Metadata Layers

| Layer | Governed Content | DATA_QUALITY Example | Should Not Be Confused With |
|---|---|---|---|
| **Business glossary** | Business semantics and usage scope | "Confirmed order", "Customer ID present" | Physical column name |
| **Data dictionary** | Schema, type, nullability, unit, allowed values | `orders.customer_id TEXT`, `amount_vnd NUMERIC` | Evidence of business accuracy |
| **Data catalog/lineage** | Dataset, owner, path, versions, upstream/downstream | `raw.orders → canonical.orders → quality_metrics` | KPI calculation policy |
| **Metric catalog** | Formula, denominator, scope, snapshot, aggregation | `customer_id_present_expected_rate_v1` | A per-record check rule |
| **Rule catalog** | Predicate/expectation and entity outcome | `CUSTOMER_ID_PRESENT_v1` | Population-level aggregate metric |
| **Source-of-truth register** | Authoritative source by field, time, and domain | MDM verifies Customer ID at business date | "Most recently updated source" |

**Linked example:** the term **"Customer ID present"** is defined in the glossary; rule `CUSTOMER_ID_PRESENT_v1` runs on a canonical order; metric `customer_id_present_expected_rate_v1` aggregates across manifest-confirmed order IDs; `customer_master_snapshot_20261209` serves as the authoritative source for a separate **referential** check step. A record with a non-empty ID may **PASS completeness yet FAIL referential integrity**.

### 3.1. Identical Column Names Do Not Guarantee Identical Concepts

`customer_id` across CRM, Payments, and Sales API may belong to three different namespaces:

- CRM uses `crm_contact_id`; one contact may have multiple accounts.
- Payments uses `payer_account_id`; it may belong to someone else's payment account.
- Sales API uses `customer_id`; it may be a key generated by the order-intake system before MDM synchronization.

Never assume equal values can be joined without **a namespace, mapping rules, and effective timestamps**. "Same `TEXT` type" describes **representation**, not **entity identity**.

## 4. What Must a Complete Business Glossary Term Include?

A minimal glossary record:

| Field | Meaning |
|---|---|
| `term_id` | Stable, non-reusable identifier |
| `canonical_name` | Clear standardized name |
| `definition` | Necessary and sufficient conditions where possible |
| `domain` | Accountable business group/program |
| `scope/inclusions` | Included entities, sources, and statuses |
| `exclusions` | Excluded entities |
| `examples/counterexamples` | Passing cases and counterexamples |
| `synonyms` | Approved synonyms |
| `forbidden_aliases` | Misleading labels to avoid |
| `related_terms` | Relationships to other terms |
| `owner/steward` | Decision maker and maintainer |
| `effective_from/effective_to` | Effective interval of the concept |
| `version/status` | Draft, approved, active, deprecated |
| `evidence/approvals` | Links to business decisions and reviewers |

### 4.1. Example Term: "Expected Order"

~~~yaml
term_id: TERM_EXPECTED_ORDER
canonical_name: "Expected Order in Period"
domain: SalesOrder
definition: >
  A logical order key published by SALES_API
  in a closed manifest for the tenant, business date, and
  business status within contract scope.
grain: "tenant_id + order_id + business_version"
included_statuses: [CONFIRMED]
excluded:
  - "Test/synthetic"
  - "Raw retries with the same logical key"
  - "Orders canceled before qualifying under policy"
authority: "Sales API closed manifest"
valid_time_basis: "business_date in Asia/Ho_Chi_Minh"
owner: "Sales Data Owner"
steward: "Data Governance Steward"
version: "1.0.0"
status: APPROVED
~~~

This is **illustrative metadata within the lesson**, not a file to create in the module. The order's business version and manifest close time must be clearly defined; before closing, counts carry only **provisional** status.

### 4.2. Examples and Counterexamples

- **Counted:** `O001` is a `CONFIRMED` order present in the closed manifest for the date, tenant `T1`.
- **Not double-counted:** the same order `O008` is delivered twice due to retry with the same business version.
- **Not automatically counted:** raw `O999` appears at the consumer but is absent from the manifest—it must be investigated as an unexpected arrival rather than treated as an official order.
- **Inconclusive:** a partition manifest is not yet closed; unreceived orders must not yet be classified as period-end missing.

## 5. Metric Contract: A Formula Is Incomplete Without Population

A metric contract is an agreement covering **semantics + calculation + scope + source + time policy + quality + accountability**.

~~~text
metric_id
canonical_name
business_purpose
definition_version
owner, steward, reviewer
entity_grain, logical_key
scope: source, tenant, business status, currency, schema
eligible_population
source_manifest_or_authoritative_denominator
numerator_predicate
denominator_predicate
rule_id + rule_policy_version
required_evaluation_coverage
time_basis: event_at, business_date, timezone, window
snapshot_id, reference_snapshot_id, as_of
unknown/missing/not_applicable policy
dedup/correction policy
aggregation and dimensions
precision, rounding, unit, percent scale
minimum_sample_size, SLO/threshold, severity
lineage to datasets, dashboards and consumers
effective_from, effective_to, approval/status
~~~

Two KPIs using the same `COUNT` operation over **different populations** are two different metric contracts. Never change the denominator while keeping the same metric ID/version.

### 5.1. Formalizing Numerator, Denominator, and Coverage

Let `E` be the set of **expected logical order keys** from the closed manifest, `R` be the set of **unique observed keys** in canonical input, and `P` be the set of observed orders with non-NULL/non-empty/non-blank `customer_id`, within the same tenant, period, status, and policy:

\[
E=\{\text{expected logical order keys}\},
\quad R=\{\text{observed keys}\},
\quad
P=\{k\in R:\operatorname{nonblank}(customer\_id_k)\}.
\]

Three distinct measures:

\[
\operatorname{ArrivalCoverage}
=\frac{|E\cap R|}{|E|};
\]

\[
\operatorname{PresenceGivenObserved}
=\frac{|E\cap P|}{|E\cap R|};
\]

\[
\operatorname{PresenceAcrossExpected}
=\frac{|E\cap P|}{|E|}.
\]

If there is no expected set or the source is not closed, the first and third KPIs **lack a final denominator** and must not substitute received raw counts. The second formula speaks only **about observed records**, not lost records.

### 5.2. A Rule Outcome Is Not a Raw Field Flag

A record with `customer_id='   '` is **incomplete under the nonblank policy** even though it is not SQL `NULL`. A record with `customer_id='C010'` **PASSes presence** yet can still **FAIL referential integrity** if `C010` is not recognized by authoritative MDM at the business date.

If the reference source is unavailable or unclosed, **unknown reference verification** must be separated from **confirmed missing**. Do not label an ID "invalid" merely because the system could not reach the master.

## 6. Authoritative Source: Not the Nearest System or Latest Data

Distinguish the following concepts:

| Term | Meaning | Example |
|---|---|---|
| **System of record (SoR)** | System responsible for recording and maintaining transactions/events by domain | Sales API stores order lifecycle |
| **Source of truth (SoT)** | Authoritative source for **a specific decision/attribute** at a defined scope and as-of | MDM verifies customer identity |
| **Golden record** | Consolidated representative record built by entity resolution rules | Standardized customer profile across sources |
| **Reference data** | Lookup tables of values/codes/effective intervals | Currency codes, product catalog |
| **Derived mart** | Transformed/aggregated table serving BI | Daily order DQ dashboard |
| **External evidence** | Invoices, contracts, or ledgers used to verify a fact | Settlement ledger for settled amounts |

**A system can be the SoR for orders without being the SoT for every order attribute.** For instance, Sales API is authoritative for order event status; Billing ledger is authoritative for settled money; MDM is authoritative for customer identity; Product catalog is authoritative for effective SKUs.

### 6.1. Authoritative Source Matrix by Attribute

| Attribute/Concept | Primary Authority | Applicability Condition | Corroborating Source |
|---|---|---|---|
| Expected order IDs | Sales API closed manifest | Source + tenant + date + status | Raw ingestion receipts |
| Business order status | Order lifecycle ledger | Event/version effective time | Consumer order mart |
| Customer identity | MDM customer registry | Namespace + customer ID + as-of | CRM mapping |
| Transaction unit price | Signed quote/contract or contractual price authority | SKU, customer tier, effective time | Catalog snapshot |
| Valid discount | Promotion engine/approved rule | Campaign + eligibility + time | Order payload |
| Paid amount | Settlement/invoice ledger | Payment transaction/currency/as-of | Declared order amount |
| Rule evaluation | Versioned DQ evaluation ledger | Run + entity + policy | Metrics projection |
| Expected KPI denominator | Closed source manifest/eligible population contract | Window/source close | Query receipts and counts |

This is an **example matrix**, not an official rule for a specific enterprise. Each organization must establish owners, scope, precedence order, and verification authority based on its actual business.

## 7. Registering Authoritative Sources by Attribute, Time, and Decision Level

A useful **source-of-truth register** governs **authority scope**, rather than a single table `table_name → is_golden`.

| Metadata | Question to Answer |
|---|---|
| `authority_id` | Which authority decision receives a stable ID? |
| `business_term_id / attribute_id` | Authority for which concept and attribute? |
| `domain, tenant_scope, geography` | In which domain/region/tenant? |
| `source_system, dataset, schema` | What is the physical source? |
| `identity_namespace, mapping_rule` | How must source join keys be transformed? |
| `valid_from, valid_to` | From which business time is the value effective? |
| `recorded_from, recorded_to` | When did the system learn/record that version? |
| `source_close / publication watermark` | Is the dataset complete enough to conclude "absent"? |
| `priority / conflict_resolution` | If two sources conflict, who decides? |
| `freshness SLA / latency` | Did the source arrive on time? |
| `owner, steward, approver` | Who is accountable and who approves? |
| `sensitivity / access policy` | Who may view IDs, PII, or evidence? |
| `quality requirements` | Is the authoritative source checked for completeness, accuracy, and uniqueness? |
| `status, version, expiry` | When is the authority approved/expired? |

**"The latest record is always right" is false.** A correction arriving on Dec 10 may apply retroactively to a Dec 09 event; conversely, the newest master record may only take effect on Dec 11 and therefore cannot validate a Dec 09 order.

### 7.1. Two Time Dimensions to Distinguish

- **Valid time**: the period during which a value is actually effective in the business, typically a half-open interval `[valid_from,valid_to)`.
- **System/recorded time**: the period during which the version was recorded or known by the system; useful for answering "at the previous publication, what did we know?".

Example:

~~~text
customer_id = C004
valid_from = 2026-12-01
valid_to = NULL                     # no published end point
recorded_at = 2026-12-03T08:00+07

order_business_date = 2026-12-09
evaluation_as_of = 2026-12-10T09:00+07
reference_snapshot_id = MDM-SNAP-20261210
~~~

If the same identity has two overlapping effective intervals without a precedence policy, do not pick an arbitrary row with `LIMIT 1` and call it truth. Report **`REFERENCE_CONFLICT`**, require steward arbitration, or apply an approved tie-break policy while preserving provenance.

### 7.2. Incomplete Authoritative Sources: Distinguishing FAIL and UNKNOWN

| Situation | Reference Check Status | Reason |
|---|---|---|
| Master closed, exhaustive, record ID absent | **`FAIL_REFERENCE_MISSING`** | Authoritative evidence of absence in snapshot |
| Master timed out/snapshot unavailable | **`UNKNOWN_REFERENCE_UNAVAILABLE`** | Cannot verify |
| Master not source-closed, replication lagging | **`UNKNOWN_REFERENCE_INCOMPLETE`** | "Not yet seen" does not mean "does not exist" |
| Two equal-level active masters conflict | **`UNKNOWN_REFERENCE_CONFLICT`** or exception | No authority resolution yet |
| ID exists but outside effective period | **`FAIL_REFERENCE_NOT_EFFECTIVE`**, if policy confirms | Evidence based on valid time |
| ID in another namespace without approved mapping | **`UNKNOWN_MAPPING`** or contract FAIL | Direct join forbidden |
| Valid ID with one valid authoritative record | **`PASS_REFERENCE`** | Reference check succeeded |

Do not use a `LEFT JOIN reference ... WHERE reference.key IS NULL` pattern to automatically mark every unmatched record as an error: you need a **control confirming snapshot completeness, effective-time scope, and conflict rules** before treating negative lookup results as reliable.

### 7.3. When Two Sources Both Claim Authority

Arbitration workflow:

1. Identify the **exact attribute**, rather than asking "which source is right for the whole customer".
2. Check **authority scope**: Sales API for status, MDM for identity, Billing for paid amount.
3. Compare **valid time, recorded time, source freshness, and coverage**.
4. Check namespace mappings, correction semantics, and effective dates.
5. Check **external evidence** if needed, such as contracts or ledgers.
6. Record decision, reviewer, evidence, winner policy, and expiry conditions.
7. Assess downstream impacts and whether historical KPIs require restatement.
8. Retest with canary/reference conflict fixtures.

If a precedence rule is missing, mark **`unresolved conflict`** rather than defaulting to whichever source has more rows or a newer update timestamp.

## 8. Governing a Metric Across Its Lifecycle

A metric may flow through:

~~~mermaid
flowchart LR
  A["Propose term and KPI"] --> B["Steward checks semantics, source, and grain"]
  B --> C["Owner approves formula and authority"]
  C --> D["Data engineer implements rule + metric"]
  D --> E["Golden examples, SQL/Java, reconciliation"]
  E --> F{"Governance approval"}
  F -- "Not yet" --> G["Return to revise definition"]
  G --> B
  F -- "Passed" --> H["ACTIVE + version + lineage"]
  H --> I["Monitor adoption, quality, drift"]
  I --> J{"Change formula/scope?"}
  J -- "Yes" --> K["Impact assessment + new version"]
  K --> B
  J -- "No" --> L["Maintain / deprecate when needed"]
~~~

### 8.1. Typical Roles

| Role | Primary Responsibility | Must Not Do Unilaterally |
|---|---|---|
| **Business data owner** | Approve semantics, targets, exceptions, and risk | Change metrics without preserving history |
| **Data steward** | Maintain glossary, check duplicates/synonyms, resolve conflicts | Infer authoritative source from column name alone |
| **Metric owner / Analytics owner** | Define formula, denominator, groupings, interpretation | Merge two differently defined metrics under one name |
| **Data engineering** | Implement SQL/Java, store snapshots, pipelines, and lineage | Alter business definition to simplify a query |
| **DQ/rule owner** | Rule applicability, findings, thresholds, evaluation coverage | Treat `NOT_EVALUATED` as `PASS` |
| **Source system owner** | Source manifest, master/reference SLAs, corrections | Delete raw evidence after fixing |
| **Risk/Compliance (if applicable)** | Impact review, retention/privacy, publication gates | Rely solely on dashboards without evidence |
| **Consumer/dashboard owner** | Interpret metric version, display denominator and time | Hardcode a private "convenient denominator" |

### 8.2. Illustrative RACI

`R = Responsible` (executes), `A = Accountable` (decision accountability), `C = Consulted`, `I = Informed`.

| Task | Business owner | Steward | Data Eng | DQ owner | Consumer |
|---|---|---|---|---|---|
| Define business term | **A** | **R** | C | C | C |
| Select authoritative source | **A** | **R** | C | C | I |
| Implement metric | C | C | **R** | **A** | I |
| Regression and coverage checks | I | C | **R** | **A** | C |
| Change KPI version | **A** | **R** | C | C | C |
| Publication/restatement | **A** | C | **R** | C | I |

This is an **illustrative role assignment**, not a rigid org chart. An organization may choose a different `A` for implementation, but every decision needs **clear final accountability** and must prevent self-approval on high-risk changes.

## 9. Naming and Versioning Conventions for Terms, Rules, and Metrics

Never use a display name as an identifier key. Distinguish:

- **`term_id`**: `TERM_CUSTOMER_ID_PRESENT`.
- **`rule_id` + policy version**: `CUSTOMER_ID_PRESENT / 1.0.0`.
- **`metric_id` + definition version**: `customer_id_present_expected_rate / 1.0.0`.
- **`reference_source_id` + snapshot**: `CUSTOMER_MDM / MDM-SNAP-20261210`.
- **`evaluation_run_id` + input snapshot**: re-running the same metric on a different period's data.
- **`display_name`**: human-readable report label, which may change wording while preserving semantics.

### 9.1. When Must the Definition Version Change?

| Change | Changes KPI Meaning? | Action |
|---|---|---|
| Fix typo in description without changing scope | No | Audited metadata revision |
| Replace `COUNT(*)` with `COUNT(DISTINCT key)` to fix wrong grain | **Potentially major** | New definition version, backfill/restatement plan |
| Switch denominator from observed to expected | **Yes** | **New metric ID or major definition version** |
| Count `customer_id='   '` as `PASS` instead of `FAIL` | **Yes** | New rule + metric semantic version |
| Change "CONFIRMED" to "CONFIRMED or PAID" | **Yes** | New scope/denominator version |
| Optimize query only with proven identical output | No | Implementation/build version, golden regression |
| Switch authoritative source from MDM to CRM | **Potentially yes** | Authority approval, as-of impact + metric version |
| Change display rounding from 2 to 1 decimal place | Keeps raw ratio, changes display contract | Presentation version/metadata, check consumers |
| Change reference standard from "ID exists" to "ACTIVE" | **Yes** | New rule/metric version |
| Change alert threshold from 98% to 99% | Keeps measurement, changes alert decision | New **policy/threshold version** |

**Versioning is not arbitrary file renaming.** Maintain stable IDs, period-effective versions, approval statuses, change histories, and dashboard mappings. Semantic versioning (`MAJOR.MINOR.PATCH`) can be used if the organization clearly defines breaking semantic changes; never assume all patches are harmless.

### 9.2. Definition Lifecycle

~~~text
DRAFT → IN_REVIEW → APPROVED → ACTIVE
ACTIVE → DEPRECATED → RETIRED
IN_REVIEW → REJECTED
ACTIVE → CHANGE_REQUEST → NEW_VERSION
~~~

- **DRAFT**: not yet a production contract.
- **APPROVED**: semantics signed off, though implementation may not be live yet.
- **ACTIVE**: version permitted for use within a defined scope/time.
- **DEPRECATED**: still readable for historical comparison; no new consumers onboarded.
- **RETIRED**: not used for new evaluations; historical evidence retained if required by retention policy.

Never overwrite an older term/metric version and silently alter past dashboards. When intentionally correcting history, execute a **restatement** with version, approval, and explanation.

## 10. A Complete Metric Contract as Metadata

Example contract for **customer ID presence across all expected orders**, not referential integrity rate:

~~~yaml
metric_id: customer_id_present_expected_rate
definition_version: "1.0.0"
display_name: "Expected Orders with Customer ID Rate"
business_term_ids:
  - TERM_EXPECTED_ORDER
  - TERM_CUSTOMER_ID_PRESENT
dimension: completeness
entity_grain: "tenant_id + order_id + business_version"
scope:
  source: SALES_API
  tenant: T1
  business_status: CONFIRMED
  business_date_timezone: Asia/Ho_Chi_Minh
  synthetic_included: false
denominator:
  source: SALES_API_CLOSED_MANIFEST
  predicate: "eligible logical order keys"
numerator:
  predicate: >
    expected order has a canonical observed version,
    and trim(customer_id) is not empty or null
rule_id: CUSTOMER_ID_PRESENT
rule_policy_version: "1.0.0"
missing_input_policy: "count in denominator, not numerator"
unknown_input_policy: "provisional until source close"
deduplication:
  logical_key: "tenant_id + order_id + business_version"
  retry_policy: "do not count same-version retry twice"
time_basis: "business_date"
source_snapshot_id: "ORDERS-20261209-CLOSED"
result_unit: percent
rounding_display: "HALF_UP, 2 decimals"
aggregation: "ratio of sums, not average of partition rates"
breakdowns: [tenant, business_date, channel]
owner: SalesDataOwner
steward: DataGovernance
implementation_owner: DataEngineering
status: ACTIVE
valid_from: "2026-12-09"
~~~

**Distinguish metric from rule:** `CUSTOMER_ID_PRESENT` checks a single order; `customer_id_present_expected_rate` aggregates outcomes over **manifest expected keys**. The MDM master source is still required for a **separate referential integrity rule**, not hidden inside this presence metric.

### 10.1. Mandatory Definitions for Edge Cases

- **No closed manifest:** display **`PENDING/PROVISIONAL`**; do not compute 100% over observed alone.
- **One logical key with two identical raw deliveries:** one observed record, one duplicate transport event.
- **Two different payloads for the same key/version:** **`CONFLICT`**; do not arbitrarily pick the latest.
- **An order amended with a new version:** evaluate by canonical version and as-of; do not count both as two active orders.
- **Unknown reference:** exclude from the referential rule's `PASS` numerator; do not treat ID as missing if the master is unavailable.
- **Multiple channels/partitions:** total rate = **sum of numerators / sum of denominators**; never take a simple average of two percentages if sizes differ.
- **Zero denominator:** result is **`N/A/NO_ELIGIBLE_RECORDS`**, not arbitrarily 100% or 0%.
- **Rounded values:** retain raw integer counts and raw decimal ratios; apply rounding only at presentation.

## 11. Illustrative Dataset: 12 Expected Orders, 12 Raw Arrivals

Assume **SALES_API** publishes a **closed manifest** for business date **2026-12-09**, tenant **T1**, and **`CONFIRMED`** orders. The manifest contains **12 unique order IDs**: six `WEB` orders, six `POS` orders. All orders in this example are business version 1 with no corrections.

Data received at the consumer consists of:

- **12 raw arrival rows**, because `O008` was delivered **twice with the same payload/version**.
- Only **11 unique observed order IDs**.
- **`O012`** on `POS` is in the manifest but has **no arrival yet**.
- **`O003`** has `customer_id=SQL NULL`.
- **`O009`** has `customer_id=''` (empty string).
- **9 received order IDs have a nonblank customer ID**.
- `O010` has Customer ID `C010` which is **absent from the confirmed exhaustive MDM snapshot**.
- The remaining eight nonblank IDs each have exactly one valid MDM record at the business date.

### 11.1. Detailed Expected vs. Observed Table

| Order | Channel | In Manifest | Raw Arrivals | Canonical `customer_id` | Presence Rule |
|---|---|---|---:|---|---|
| **O001** | WEB | Yes | 1 | C001 | PASS |
| **O002** | WEB | Yes | 1 | C002 | PASS |
| **O003** | WEB | Yes | 1 | SQL NULL | **FAIL** |
| **O004** | WEB | Yes | 1 | C004 | PASS |
| **O005** | WEB | Yes | 1 | C005 | PASS |
| **O006** | WEB | Yes | 1 | C006 | PASS |
| **O007** | POS | Yes | 1 | C007 | PASS |
| **O008** | POS | Yes | **2** | C008 | PASS (one logical order) |
| **O009** | POS | Yes | 1 | Empty string | **FAIL** |
| **O010** | POS | Yes | 1 | C010 | PASS presence, **FAIL reference** |
| **O011** | POS | Yes | 1 | C011 | PASS |
| **O012** | POS | Yes | **0** | No input | **MISSING INPUT**, no rule outcome |

**Critical boundary:** `O012` has no evaluation record for the presence rule; never fabricate a **FAIL from an unexecuted validator**. However, if the **end-to-end presence** KPI is defined over the 12 expected keys, `O012` sits in the **denominator and not in the numerator**. Both statements are compatible because **rule outcome** and **metric population coverage** are separate layers.

### 11.2. Five Distinct KPIs, Each with Its Own Name and Denominator

| Metric Contract | Numerator | Denominator | Value |
|---|---:|---:|---:|
| `order_arrival_coverage_v1` | 11 received unique expected IDs | 12 expected IDs | **91.67%** |
| `customer_id_present_given_observed_v1` | 9 observed IDs with nonblank | 11 received expected IDs | **81.82%** |
| `customer_id_present_expected_rate_v1` | 9 expected IDs with nonblank input | 12 expected IDs | **75.00%** |
| `customer_ref_valid_among_populated_v1` | 8 nonblank with one valid MDM record | 9 checked nonblank | **88.89%** |
| `reference_verified_across_expected_v1` | 8 expected IDs with MDM-verified identity | 12 expected IDs | **66.67%** |

**Label warning:** The 66.67% KPI is **not "customer ID completeness"**; it measures a stronger condition (**input present, ID nonblank, and verified by the authoritative source**). Name it explicitly.

Channel cohorts:

| Channel | Expected | Observed Unique | Nonblank | Arrival Coverage | Presence Given Observed | Presence Across Expected |
|---|---:|---:|---:|---:|---:|---:|
| **WEB** | 6 | 6 | 5 | **100%** | **83.33%** | **83.33%** |
| **POS** | 6 | 5 | 4 | **83.33%** | **80.00%** | **66.67%** |
| **Total** | **12** | **11** | **9** | **91.67%** | **81.82%** | **75.00%** |

Combined rates must be computed as **\(\sum numerator/\sum denominator\)** (ratio of sums); never take a simple average of cohort percentages unless denominators are equal and the calculation is disclosed.

### 11.3. Raw Retries Are Not Business Duplicates

`O008` has two arrivals with the same `tenant_id,order_id,business_version,payload_hash`: a simulated idempotent retry. There are 12 arrivals but only 11 unique logical orders.

\[
\mathrm{ExtraDeliveryRows}=12-11=\boxed{1}.
\]

\[
\mathrm{RetryOverheadShare}=\frac1{12}
\approx\boxed{8.33\%}.
\]

8.33% is the **extra raw arrivals rate**, not a business duplicate order rate. If the same key/version has two different payload hashes, apply **conflict quarantine** instead of arbitrarily picking the latest.

## 12. Six Quality Dimensions Requiring Separate Semantics and Authorities

| Dimension | Illustrative Rule | KPI to Define | Source/Authority and Risk |
|---|---|---|---|
| **Completeness** | Nonblank Customer ID, all expected orders arrive | Present/expected; observed/expected | Manifest at source close |
| **Validity** | Currency in enum, amount is numeric VND | Valid/eligible evaluated | Schema/currency policy version |
| **Accuracy** | Amount matches invoice/ledger | Verified correct/comparable | Invoice/ledger as-of |
| **Consistency** | Declared total = sum(lines) − discount | Consistent/evaluable | Formula/tax/rounding semantics |
| **Uniqueness** | No duplicate logical entity version | Unique canonical entities / logical entities | Idempotency/correction policy |
| **Timeliness** | Arrival within SLA | On-time/expected eligible | Event time/watermark/timezone |

`O010` has nonblank `customer_id=C010`, so it **PASSes presence**, yet against the authoritative MDM snapshot it **FAILs referential integrity**. Do not "adjust" the presence KPI to reflect referential errors; that distorts the published semantics.

### 12.1. Display Names Must Trace Back to a Contract

Labels to avoid:

- "Valid data %" — omits rule and population.
- "Missing records %" — missing at source or checker?
- "Duplicate %" — duplicate raw rows, business keys, or evaluation pairs?
- "Freshness %" — from event, ingestion, or reference publication?
- "Correct customer %" — correct according to CRM, MDM, or legal records?

Good label: **"Expected CONFIRMED orders with nonblank customer_id rate — SALES_API T1, by business date, policy 1.0.0, CLOSED snapshot"**. Dashboards may show a shorter title, provided users can inspect **metric ID/version, numerator/denominator, time range, and authority**.

## 13. When the Authoritative Source Itself Has Errors: Verifying Trustworthiness

Marking a dataset `authoritative=true` does not guarantee it is always accurate or complete. The authoritative source itself must be checked for:

- **Uniqueness:** how many active records does a Customer ID have for the same effective interval? Are there overlaps?
- **Completeness:** does the snapshot contain all shards/tenants/partitions per manifest?
- **Validity:** do IDs, effective dates, currencies, and statuses conform to schema/domain?
- **Consistency:** do newer versions contradict older versions or identity mappings?
- **Accuracy:** is there external evidence for critical attributes?
- **Timeliness:** did the source arrive within SLA before the check window?

### 13.1. "Not Found" in an Incomplete Snapshot Is Not "Does Not Exist"

Assuming C010 is absent from MDM **can only yield `FAIL`** because this lesson specifies the MDM snapshot is **closed/exhaustive** for `T1` and Dec 09. If that condition no longer holds:

~~~text
MDM snapshot status = INCOMPLETE
customer_id = C010
lookup result = NOT_FOUND
quality conclusion = UNKNOWN_REFERENCE_INCOMPLETE
~~~

There is no authoritative evidence of absence. `NOT_FOUND` in an incomplete snapshot is not equivalent to `NOT_EXISTS` in the domain.

### 13.2. Point-in-Time Effectiveness

MDM holds two versions of `C004`:

| Customer ID | Valid from | Valid to (exclusive) | Status |
|---|---|---|---|
| C004 | 2026-01-01 | 2026-12-01 | LEGACY |
| C004 | 2026-12-01 | NULL | ACTIVE |

Order date **2026-12-09** matches only the second row. Using `ORDER BY updated_at DESC LIMIT 1` without checking effective intervals can wrongly evaluate November data against December master records.

### 13.3. A "Circular Authoritative Source" Cannot Verify Accuracy

Flawed approach:

~~~text
Sales API declares order.customer_id = C010
Sales API builds table known_customer_ids via DISTINCT
of those exact IDs from order payloads
DQ finds C010 in that table
=> concludes C010 is a real valid customer
~~~

This check only proves **a self-consistent set**, not accuracy. Reference lineage and an independent source are required; otherwise, report only "ID present" or "matches internal list".

## 14. Sensitive Metadata and Separation of Duties

Glossary/metric definitions should be easy to look up, whereas **reference sources and evidence** may contain sensitive PII or financial data.

| Component | Control |
|---|---|
| Term/KPI definitions | Broad internal read access; edits require approval |
| Source metadata/lineage | View owner/schema/time; no default raw access |
| Customer master PII | Least privilege, masking/tokenized join keys |
| Golden reference snapshot | Authorized reader/service accounts only |
| Quality finding evidence | Store reason/path/hash; avoid raw PII verbatim |
| Change approval/audit | Immutable history and separation of duties |
| Metric publication | Certified version and consumer contract |
| Correction/restatement | Approval, rollback/notification |

Customer IDs `C001`–`C011` in this lesson are synthetic. In production, never use sensitive IDs as canaries without approval and isolation.

## 15. Data Lineage: From Dashboard Numbers Back to Evidence

Lineage must answer: which **source, timestamp, rule/metric version, and transformations** produced a ratio?

~~~mermaid
flowchart TD
  A["Sales API closed manifest: 12 expected"] --> B["Population E"]
  C["Raw arrival ledger: 12 arrivals"] --> D["Dedup: 11 observed"]
  D --> E["Presence rule: 9 nonblank"]
  F["MDM snapshot + valid-time"] --> G["Reference rule: 8 verified"]
  E --> G
  B --> H["Expected presence: 9/12"]
  E --> H
  D --> I["Observed presence: 9/11"]
  E --> I
  G --> J["Reference validity: 8/9"]
  K["Catalog + policy approval"] --> H
  K --> I
  K --> J
  H --> L["Certified dashboard + alert"]
  I --> L
  J --> L
~~~

Three different ratios can all be valid **if they have distinct metric IDs and contracts**. The failure occurs when all three are displayed under the single label "Customer completeness" without disclosing denominators.

### 15.1. Metadata Attached to Each Run

~~~text
metric_run_id
metric_id, definition_version
business_window_start, business_window_end, timezone
source_manifest_id, source_closed_at
raw_snapshot_id, canonical_snapshot_id
rule_id, rule_policy_version
reference_snapshot_id, reference_health
source_row_count, unique_observed_count
eligible_count, evaluated_count, unknown_count
numerator, denominator, raw_ratio, displayed_ratio
calculated_at, published_at, implementation_build_id
approval_version, owner, consumer_contract_id
~~~

Persisting **numerator and denominator** is mandatory for reproducibility. Never store only `75%`, as you cannot tell whether it was 9/12, 75/100, or a rounded average.

## 16. Verifying Consistency Between Definition and Execution

A contract in the catalog can be misimplemented in SQL/Java. Verify:

| Invariant | Meaning |
|---|---|
| `numerator <= denominator` for count-based ratios | Prevents double counting |
| `denominator = manifest unique eligible keys` | Correct population |
| `observed_keys ⊆ expected_keys` or flag unexpected | Prevents source mixing |
| One canonical row per logical key/version | Prevents retry inflation |
| `nonblank_count <= unique_observed_count` | Condition ordering |
| `reference_verified_count <= nonblank_count` | Do not reference-check `NULL` |
| Every required rule has an evaluation or coverage finding | Detects skipped checkers |
| `rule_policy_version` matches metric contract | Prevents semantic drift |
| `reference_snapshot_id` is effective for the period | Prevents using latest for wrong period |
| Sum of cohort numerators/denominators equals total | Prevents aggregation errors |
| SQL and Java yield identical counts on the same snapshot | Implementation parity |
| Dashboard KPI recomputes from ledger at exact version | Prevents cache/filter drift |

There are 12 raw arrivals, but **11 distinct logical orders**. If SQL mistakenly uses raw `COUNT(*)` as the observed denominator, it may output 9/12 = 75%—**coincidentally matching the end-to-end KPI while using the wrong denominator and method**. A plausible number does not prove the definition is right.

### 16.1. Metric Contract Tests Need Positive and Negative Cases

- **Positive:** all expected arrive, all nonblank, MDM complete → all corresponding KPIs 100%.
- **Negative 1:** one expected ID missing → arrival coverage drops; conditional presence may stay unchanged.
- **Negative 2:** one customer ID `NULL`/blank → presence numerator drops.
- **Negative 3:** one arrival retried → raw count increases, unique observed unchanged.
- **Negative 4:** reference outage → reference metric `UNKNOWN/UNAVAILABLE`.
- **Negative 5:** manifest not source-closed → end-to-end provisional.
- **Negative 6:** two active MDM rows overlap → `REFERENCE_CONFLICT`, do not multiply numerator.
- **Negative 7:** policy changes nonblank semantics → version/approval gate alerts.
- **Negative 8:** metric grouping key mischanged → parity test catches divergence.

## 17. PostgreSQL: Building the Manifest and Raw Arrival Ledger

The examples below use **PostgreSQL**, **`TEMP TABLE/VIEW` within a single session**, without reading or modifying production. They simulate a closed source and complete reference snapshot; closed statuses are **declared as test fixtures**, not live connectivity checks to Sales API/MDM.

### 17.1. Manifest from the Authoritative Source

~~~sql
CREATE TEMP TABLE dq_gov_source_manifest (
    tenant_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    business_version INTEGER NOT NULL,
    channel TEXT NOT NULL CHECK (
        channel IN ('WEB','POS')
    ),
    business_date DATE NOT NULL,
    business_status TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    PRIMARY KEY (tenant_id,order_id,business_version)
);

INSERT INTO dq_gov_source_manifest
 (tenant_id,order_id,business_version,channel,
  business_date,business_status,source_system,
  source_snapshot_id)
VALUES
('T1','O001',1,'WEB','2026-12-09','CONFIRMED',
 'SALES_API','ORDERS-20261209-CLOSED'),
('T1','O002',1,'WEB','2026-12-09','CONFIRMED',
 'SALES_API','ORDERS-20261209-CLOSED'),
('T1','O003',1,'WEB','2026-12-09','CONFIRMED',
 'SALES_API','ORDERS-20261209-CLOSED'),
('T1','O004',1,'WEB','2026-12-09','CONFIRMED',
 'SALES_API','ORDERS-20261209-CLOSED'),
('T1','O005',1,'WEB','2026-12-09','CONFIRMED',
 'SALES_API','ORDERS-20261209-CLOSED'),
('T1','O006',1,'WEB','2026-12-09','CONFIRMED',
 'SALES_API','ORDERS-20261209-CLOSED'),
('T1','O007',1,'POS','2026-12-09','CONFIRMED',
 'SALES_API','ORDERS-20261209-CLOSED'),
('T1','O008',1,'POS','2026-12-09','CONFIRMED',
 'SALES_API','ORDERS-20261209-CLOSED'),
('T1','O009',1,'POS','2026-12-09','CONFIRMED',
 'SALES_API','ORDERS-20261209-CLOSED'),
('T1','O010',1,'POS','2026-12-09','CONFIRMED',
 'SALES_API','ORDERS-20261209-CLOSED'),
('T1','O011',1,'POS','2026-12-09','CONFIRMED',
 'SALES_API','ORDERS-20261209-CLOSED'),
('T1','O012',1,'POS','2026-12-09','CONFIRMED',
 'SALES_API','ORDERS-20261209-CLOSED');

CREATE TEMP TABLE dq_gov_source_control (
    source_snapshot_id TEXT PRIMARY KEY,
    source_system TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    business_date DATE NOT NULL,
    expected_logical_records INTEGER NOT NULL,
    is_closed BOOLEAN NOT NULL,
    closed_at TIMESTAMPTZ NOT NULL
);

INSERT INTO dq_gov_source_control VALUES
('ORDERS-20261209-CLOSED','SALES_API','T1',
 '2026-12-09',12,TRUE,
 TIMESTAMPTZ '2026-12-10 08:00:00+07');
~~~

**Governance condition:** it must be proven that this manifest was issued by the authoritative producer/source and closed all partitions for `T1`/Dec 09. Setting `is_closed=TRUE` here is a **test assumption**.

Check expected population:

~~~sql
SELECT
    COUNT(*) AS manifest_rows,
    COUNT(DISTINCT order_id)
      AS distinct_order_ids,
    COUNT(*) FILTER (WHERE channel='WEB')
      AS expected_web,
    COUNT(*) FILTER (WHERE channel='POS')
      AS expected_pos
FROM dq_gov_source_manifest;
~~~

Expected result: **12, 12, 6, 6**.

### 17.2. Raw Arrival Ledger Without Dropping Retries Before Storage

~~~sql
CREATE TEMP TABLE dq_gov_raw_arrival (
    arrival_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    business_version INTEGER NOT NULL,
    channel TEXT NOT NULL,
    business_date DATE NOT NULL,
    business_status TEXT NOT NULL,
    source_system TEXT NOT NULL,
    customer_id TEXT,
    payload_hash TEXT NOT NULL,
    received_at TIMESTAMPTZ NOT NULL
);

INSERT INTO dq_gov_raw_arrival
 (arrival_id,tenant_id,order_id,business_version,
  channel,business_date,business_status,source_system,
  customer_id,payload_hash,received_at)
VALUES
('a001','T1','O001',1,'WEB','2026-12-09',
 'CONFIRMED','SALES_API','C001','hash-001',
 '2026-12-10 07:01:00+07'),
('a002','T1','O002',1,'WEB','2026-12-09',
 'CONFIRMED','SALES_API','C002','hash-002',
 '2026-12-10 07:02:00+07'),
('a003','T1','O003',1,'WEB','2026-12-09',
 'CONFIRMED','SALES_API',NULL,'hash-003',
 '2026-12-10 07:03:00+07'),
('a004','T1','O004',1,'WEB','2026-12-09',
 'CONFIRMED','SALES_API','C004','hash-004',
 '2026-12-10 07:04:00+07'),
('a005','T1','O005',1,'WEB','2026-12-09',
 'CONFIRMED','SALES_API','C005','hash-005',
 '2026-12-10 07:05:00+07'),
('a006','T1','O006',1,'WEB','2026-12-09',
 'CONFIRMED','SALES_API','C006','hash-006',
 '2026-12-10 07:06:00+07'),
('a007','T1','O007',1,'POS','2026-12-09',
 'CONFIRMED','SALES_API','C007','hash-007',
 '2026-12-10 07:07:00+07'),
('a008','T1','O008',1,'POS','2026-12-09',
 'CONFIRMED','SALES_API','C008','hash-008',
 '2026-12-10 07:08:00+07'),
('a009','T1','O009',1,'POS','2026-12-09',
 'CONFIRMED','SALES_API','','hash-009',
 '2026-12-10 07:09:00+07'),
('a010','T1','O010',1,'POS','2026-12-09',
 'CONFIRMED','SALES_API','C010','hash-010',
 '2026-12-10 07:10:00+07'),
('a011','T1','O011',1,'POS','2026-12-09',
 'CONFIRMED','SALES_API','C011','hash-011',
 '2026-12-10 07:11:00+07'),
-- Repeat delivery: same logical key, same payload hash.
('a012','T1','O008',1,'POS','2026-12-09',
 'CONFIRMED','SALES_API','C008','hash-008',
 '2026-12-10 07:12:00+07');
~~~

`payload_hash` here is a readable synthetic label, **not a real SHA-256**. Production requires a hash/identity of the **full canonical raw payload**, including physical attributes and character/encoding policies; never use a self-assigned string to assert two payloads are equal.

~~~sql
SELECT
    COUNT(*) AS raw_arrivals,
    COUNT(DISTINCT (tenant_id,order_id,business_version))
      AS unique_logical_keys,
    COUNT(*) - COUNT(DISTINCT (
      tenant_id,order_id,business_version
    )) AS extra_delivery_rows
FROM dq_gov_raw_arrival;
~~~

Result: **12 raw, 11 unique, 1 extra delivery**.

### 17.3. Conflicting Duplicates Must Be Detected Before Selecting Canonical

~~~sql
SELECT
    tenant_id,order_id,business_version,
    COUNT(*) AS arrival_rows,
    COUNT(DISTINCT payload_hash)
      AS distinct_payload_hashes
FROM dq_gov_raw_arrival
GROUP BY tenant_id,order_id,business_version
HAVING COUNT(DISTINCT payload_hash)>1;
~~~

Expected **0 rows**. If the query returns rows, the same logical key/version has multiple distinct raw payloads: apply **`REVIEW/QUARANTINE/CONFLICT`** rather than using `DISTINCT ON` to pick one arbitrarily and discard evidence.

Since there are no conflicts in this demo, choose the earliest-received arrival to represent the retry:

~~~sql
CREATE TEMP VIEW dq_gov_canonical AS
SELECT DISTINCT ON (
    r.tenant_id,r.order_id,r.business_version
)
    r.arrival_id,r.tenant_id,r.order_id,
    r.business_version,r.channel,r.business_date,
    r.business_status,r.source_system,
    r.customer_id,r.payload_hash,r.received_at
FROM dq_gov_raw_arrival AS r
ORDER BY
    r.tenant_id,r.order_id,r.business_version,
    r.received_at,r.arrival_id;
~~~

**Do not use this view if the conflict query above returns rows.** The selected row only represents an idempotent retry; it does not replace correction rules with dedicated business versions/as-of handling.

### 17.4. Anchor Population to Manifest, Not Raw

~~~sql
CREATE TEMP VIEW dq_gov_population AS
SELECT
    m.tenant_id,m.order_id,m.business_version,
    m.channel,m.business_date,m.business_status,
    m.source_system,m.source_snapshot_id,
    c.arrival_id,
    c.customer_id,
    c.payload_hash,
    (c.arrival_id IS NOT NULL) AS observed,
    (
      c.arrival_id IS NOT NULL
      AND NULLIF(btrim(c.customer_id),'')
          IS NOT NULL
    ) AS customer_id_present
FROM dq_gov_source_manifest AS m
LEFT JOIN dq_gov_canonical AS c
  ON c.tenant_id=m.tenant_id
 AND c.order_id=m.order_id
 AND c.business_version=m.business_version
 AND c.channel=m.channel
 AND c.business_date=m.business_date
 AND c.business_status=m.business_status
 AND c.source_system=m.source_system;
~~~

Intentionally use **`LEFT JOIN` from the manifest** so `O012` still has a row in the population. Production must also check keys matching IDs but **differing in channel/status/source/time**: they require **`unexpected/context conflict`** handling rather than vanishing silently from results.

~~~sql
SELECT order_id,channel,observed,
       customer_id,customer_id_present
FROM dq_gov_population
ORDER BY order_id;
~~~

Expected **12 rows**; `O012 observed=false`; `O003/O009/O012 customer_id_present=false`. Among those three, **`O003/O009` have rule `FAIL`**, whereas **`O012` has no input so the rule was not evaluated**.

### 17.5. Detecting Raw Rows Outside Manifest or Wrong Scope

~~~sql
SELECT
    r.arrival_id,r.tenant_id,r.order_id,
    r.business_version,r.channel,r.business_date
FROM dq_gov_raw_arrival AS r
LEFT JOIN dq_gov_source_manifest AS m
  ON m.tenant_id=r.tenant_id
 AND m.order_id=r.order_id
 AND m.business_version=r.business_version
 AND m.channel=r.channel
 AND m.business_date=r.business_date
 AND m.business_status=r.business_status
 AND m.source_system=r.source_system
WHERE m.order_id IS NULL;
~~~

Expected **0 rows**. If present, do not force them into the **expected-order KPI** denominator before verifying authority: they may be wrong tenant, wrong date, wrong business status, or a genuine order missing from the manifest.

## 18. PostgreSQL: MDM Authoritative Source and Effective-Time Verification

### 18.1. Snapshot Control: "Not Found" Is Only Meaningful When the Source Is Complete

~~~sql
CREATE TEMP TABLE dq_gov_reference_control (
    snapshot_id TEXT PRIMARY KEY,
    authority_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    is_closed BOOLEAN NOT NULL,
    is_exhaustive BOOLEAN NOT NULL,
    published_at TIMESTAMPTZ NOT NULL
);

INSERT INTO dq_gov_reference_control VALUES
(
 'MDM-SNAP-20261210',
 'CUSTOMER_MDM_AUTHORITY_V1',
 'T1',
 TRUE,
 TRUE,
 TIMESTAMPTZ '2026-12-10 07:30:00+07'
);
~~~

In a real system, `closed/exhaustive` must be verified via the **MDM publication manifest**, not a flag written by the same consumer. If the master is still syncing, missing lookups must return **`UNKNOWN`** per policy.

### 18.2. Reference Data with Effective Versions

~~~sql
CREATE TEMP TABLE dq_gov_customer_mdm (
    snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    valid_from DATE NOT NULL,
    valid_to DATE,
    customer_status TEXT NOT NULL,
    PRIMARY KEY (
      snapshot_id,tenant_id,customer_id,valid_from
    ),
    CHECK (
      valid_to IS NULL OR valid_to>valid_from
    )
);

INSERT INTO dq_gov_customer_mdm
(snapshot_id,tenant_id,customer_id,
 valid_from,valid_to,customer_status)
VALUES
('MDM-SNAP-20261210','T1','C001',
 '2026-01-01',NULL,'ACTIVE'),
('MDM-SNAP-20261210','T1','C002',
 '2026-01-01',NULL,'ACTIVE'),
('MDM-SNAP-20261210','T1','C004',
 '2026-01-01','2026-12-01','LEGACY'),
('MDM-SNAP-20261210','T1','C004',
 '2026-12-01',NULL,'ACTIVE'),
('MDM-SNAP-20261210','T1','C005',
 '2026-01-01',NULL,'ACTIVE'),
('MDM-SNAP-20261210','T1','C006',
 '2026-01-01',NULL,'ACTIVE'),
('MDM-SNAP-20261210','T1','C007',
 '2026-01-01',NULL,'ACTIVE'),
('MDM-SNAP-20261210','T1','C008',
 '2026-01-01',NULL,'ACTIVE'),
('MDM-SNAP-20261210','T1','C011',
 '2026-01-01',NULL,'ACTIVE');
~~~

**There are 9 physical reference rows** but only **8 Customer IDs verifiable at 2026-12-09**. `C004` appears twice due to non-overlapping effective versions. `C010` is absent from the snapshot.

### 18.3. Detecting Valid-Time Overlaps in the Authority

~~~sql
SELECT
    a.customer_id,
    a.valid_from AS from_a,
    a.valid_to AS to_a,
    b.valid_from AS from_b,
    b.valid_to AS to_b
FROM dq_gov_customer_mdm AS a
JOIN dq_gov_customer_mdm AS b
  ON a.snapshot_id=b.snapshot_id
 AND a.tenant_id=b.tenant_id
 AND a.customer_id=b.customer_id
 AND a.valid_from<b.valid_from
 AND daterange(a.valid_from,a.valid_to,'[)')
     && daterange(b.valid_from,b.valid_to,'[)')
WHERE a.snapshot_id='MDM-SNAP-20261210';
~~~

Expected **0 rows**. If overlaps exist, do not use a random `LIMIT 1` to force a `PASS`; investigate the cause, the role of both effective versions, and the conflict-resolution policy. In a true bitemporal system, add **`recorded-from/to`** and select the version known at evaluation as-of.

### 18.4. One Reference Decision per Expected Order

~~~sql
CREATE TEMP VIEW dq_gov_rule_results AS
SELECT
    p.*,
    'CUSTOMER_ID_PRESENT'::TEXT AS presence_rule_id,
    '1.0.0'::TEXT AS presence_rule_version,
    CASE
      WHEN NOT p.observed THEN 'NOT_EVALUATED_NO_INPUT'
      WHEN p.customer_id_present THEN 'PASS'
      ELSE 'FAIL'
    END AS presence_outcome,
    ctrl.snapshot_id AS reference_snapshot_id,
    ref.active_reference_count,
    CASE
      WHEN NOT p.observed
        THEN 'NOT_EVALUATED_NO_INPUT'
      WHEN NOT p.customer_id_present
        THEN 'NOT_EVALUATED_NO_CUSTOMER_ID'
      WHEN NOT ctrl.is_closed
        OR NOT ctrl.is_exhaustive
        THEN 'UNKNOWN_REFERENCE_INCOMPLETE'
      WHEN ref.active_reference_count=0
        THEN 'FAIL_REFERENCE_MISSING'
      WHEN ref.active_reference_count=1
        THEN 'PASS'
      ELSE 'UNKNOWN_REFERENCE_CONFLICT'
    END AS reference_outcome
FROM dq_gov_population AS p
CROSS JOIN dq_gov_reference_control AS ctrl
LEFT JOIN LATERAL (
    SELECT COUNT(*) AS active_reference_count
    FROM dq_gov_customer_mdm AS m
    WHERE m.snapshot_id=ctrl.snapshot_id
      AND m.tenant_id=p.tenant_id
      AND m.customer_id=p.customer_id
      AND m.valid_from<=p.business_date
      AND (
        m.valid_to IS NULL
        OR p.business_date<m.valid_to
      )
      AND m.customer_status='ACTIVE'
) AS ref ON TRUE
WHERE ctrl.snapshot_id='MDM-SNAP-20261210'
  AND ctrl.tenant_id=p.tenant_id;
~~~

**Hidden assumptions in the demo:** a single MDM snapshot, and all source keys belong to `T1`. In production, join reference control by authority/domain, effective snapshot, tenant, namespace, and input/evaluation as-of; never cross join multiple snapshots and multiply the population.

~~~sql
SELECT
    order_id,channel,customer_id,
    observed,presence_outcome,
    reference_snapshot_id,
    active_reference_count,reference_outcome
FROM dq_gov_rule_results
ORDER BY order_id;
~~~

Expected:

- `O003`, `O009`: **presence `FAIL`**, reference **`NOT_EVALUATED_NO_CUSTOMER_ID`**.
- `O012`: **presence `NOT_EVALUATED_NO_INPUT`**, reference likewise.
- `O010`: presence **`PASS`**, reference **`FAIL_REFERENCE_MISSING`**.
- Remaining eight orders: presence `PASS` and reference `PASS`, with `O004` matching the exact effective row of `C004`.
- **No `UNKNOWN`** because the control snapshot is defined as complete and has no overlapping active records.

### 18.5. If the Reference Is Unavailable, Conclusion Logic Must Change

During an outage, do not re-run `NOT_FOUND` as if an empty authoritative snapshot existed. Set reference health to **`UNKNOWN_REFERENCE_UNAVAILABLE`** and **suspend/block decision-making reference KPIs** per policy. A metric ID whose contract requires "compute only when MDM is complete" must not publish 0/9 after an outage while still carrying `FINAL` status.

## 19. PostgreSQL: Computing Named Metrics with Transparent Denominators and Units

### 19.1. Counters at the Exact Expected-Order Grain

~~~sql
CREATE TEMP VIEW dq_gov_metric_counts AS
SELECT
    channel,
    COUNT(*) AS expected_orders,
    COUNT(*) FILTER (
      WHERE observed
    ) AS observed_orders,
    COUNT(*) FILTER (
      WHERE presence_outcome='PASS'
    ) AS present_ids,
    COUNT(*) FILTER (
      WHERE presence_outcome='FAIL'
    ) AS missing_id_on_observed,
    COUNT(*) FILTER (
      WHERE presence_outcome='NOT_EVALUATED_NO_INPUT'
    ) AS missing_input_orders,
    COUNT(*) FILTER (
      WHERE reference_outcome='PASS'
    ) AS reference_verified_ids,
    COUNT(*) FILTER (
      WHERE reference_outcome='FAIL_REFERENCE_MISSING'
    ) AS reference_missing_ids,
    COUNT(*) FILTER (
      WHERE reference_outcome LIKE 'UNKNOWN%'
    ) AS reference_unknown
FROM dq_gov_rule_results
GROUP BY channel;
~~~

~~~sql
SELECT
    channel,
    expected_orders,observed_orders,present_ids,
    missing_id_on_observed,missing_input_orders,
    reference_verified_ids,reference_missing_ids,
    reference_unknown
FROM dq_gov_metric_counts
ORDER BY channel;
~~~

Result:

| Channel | Expected | Observed | Present | Missing ID on Observed | Missing Input | Verified Ref | Missing Ref | Unknown Ref |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| WEB | 6 | 6 | 5 | 1 | 0 | 5 | 0 | 0 |
| POS | 6 | 5 | 4 | 1 | 1 | 3 | 1 | 0 |
| **Total** | **12** | **11** | **9** | **2** | **1** | **8** | **1** | **0** |

The counts table **must be retained** when publishing KPIs. Never persist only percentages.

### 19.2. Computing Total KPIs via Ratio of Sums, Not Average of Rates

~~~sql
WITH c AS (
    SELECT
      SUM(expected_orders) AS expected_n,
      SUM(observed_orders) AS observed_n,
      SUM(present_ids) AS present_n,
      SUM(reference_verified_ids) AS ref_verified_n,
      SUM(reference_missing_ids) AS ref_missing_n,
      SUM(reference_unknown) AS ref_unknown_n
    FROM dq_gov_metric_counts
)
SELECT
    expected_n,observed_n,present_n,
    ref_verified_n,ref_missing_n,ref_unknown_n,
    ROUND(
      100.0*observed_n/NULLIF(expected_n,0),2
    ) AS arrival_coverage_pct,
    ROUND(
      100.0*present_n/NULLIF(observed_n,0),2
    ) AS presence_given_observed_pct,
    ROUND(
      100.0*present_n/NULLIF(expected_n,0),2
    ) AS presence_across_expected_pct,
    CASE
      WHEN ref_unknown_n>0 THEN NULL
      ELSE ROUND(
        100.0*ref_verified_n/NULLIF(present_n,0),2
      )
    END AS reference_valid_given_populated_pct,
    CASE
      WHEN ref_unknown_n>0 THEN NULL
      ELSE ROUND(
        100.0*ref_verified_n/NULLIF(expected_n,0),2
      )
    END AS reference_verified_across_expected_pct
FROM c;
~~~

Expected:

~~~text
expected_n=12
observed_n=11
present_n=9
ref_verified_n=8
ref_missing_n=1
ref_unknown_n=0
arrival_coverage_pct=91.67
presence_given_observed_pct=81.82
presence_across_expected_pct=75.00
reference_valid_given_populated_pct=88.89
reference_verified_across_expected_pct=66.67
~~~

**Only publish the two reference metrics as `FINAL` when the reference snapshot is closed/exhaustive, the input source is closed, zero `UNKNOWN/CONFLICT` remain, and key-level coverage is reconciled.** The query above demonstrates the calculation method; production must verify preconditions in metric orchestration before assigning `FINAL`.

### 19.3. Cohort KPIs by Channel

~~~sql
SELECT
    channel,
    expected_orders,
    observed_orders,
    present_ids,
    ROUND(
      100.0*observed_orders/
      NULLIF(expected_orders,0),2
    ) AS arrival_pct,
    ROUND(
      100.0*present_ids/
      NULLIF(observed_orders,0),2
    ) AS observed_presence_pct,
    ROUND(
      100.0*present_ids/
      NULLIF(expected_orders,0),2
    ) AS expected_presence_pct
FROM dq_gov_metric_counts
ORDER BY channel;
~~~

Expected `WEB` **100.00 / 83.33 / 83.33**; `POS` **83.33 / 80.00 / 66.67**.

### 19.4. Preventing Metrics from Looking "Full Count" Despite Missing Keys

~~~sql
SELECT
    m.tenant_id,m.order_id,m.business_version,
    m.channel
FROM dq_gov_source_manifest AS m
LEFT JOIN dq_gov_canonical AS c
  ON c.tenant_id=m.tenant_id
 AND c.order_id=m.order_id
 AND c.business_version=m.business_version
WHERE c.arrival_id IS NULL;
~~~

The result contains only **O012**. This is a **key-set coverage** check; if `O003` were dropped and an out-of-manifest `O999` appeared, the raw count could still equal the expected 12, yet key-set reconciliation detects both discrepancies.

## 20. PostgreSQL: Governing Metric Contracts and Source Authority

A governance suite must not contain only SQL queries. It must hold **metadata with owner, status, effective interval, and authoritative sources**. The tables below are **illustrative `TEMP` models**; production requires approvals, auditing, and access control.

### 20.1. Versioned Metric Catalog

~~~sql
CREATE TEMP TABLE dq_gov_metric_catalog (
    metric_id TEXT NOT NULL,
    definition_version TEXT NOT NULL,
    metric_title TEXT NOT NULL,
    numerator_definition TEXT NOT NULL,
    denominator_definition TEXT NOT NULL,
    entity_grain TEXT NOT NULL,
    authority_id TEXT NOT NULL,
    rule_policy_version TEXT,
    owner_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
      status IN ('DRAFT','IN_REVIEW','APPROVED',
                 'ACTIVE','DEPRECATED','RETIRED')
    ),
    effective_from DATE NOT NULL,
    effective_to DATE,
    PRIMARY KEY (metric_id,definition_version),
    CHECK (
      effective_to IS NULL OR effective_to>effective_from
    )
);

INSERT INTO dq_gov_metric_catalog VALUES
(
 'order_arrival_coverage','1.0.0',
 'Expected Orders Received Rate',
 'Distinct expected keys with canonical arrival',
 'Eligible keys from closed Sales API manifest',
 'tenant_id+order_id+business_version',
 'AUTH_ORDER_MANIFEST_V1',NULL,
 'SalesDataOwner','ACTIVE','2026-12-09',NULL
),
(
 'customer_id_present_given_observed','1.0.0',
 'Nonblank Customer ID Among Received Orders',
 'Observed expected keys with nonblank Customer ID',
 'Distinct observed expected order keys',
 'tenant_id+order_id+business_version',
 'AUTH_ORDER_MANIFEST_V1','1.0.0',
 'SalesDataOwner','ACTIVE','2026-12-09',NULL
),
(
 'customer_id_present_expected_rate','1.0.0',
 'Expected Orders with Nonblank Customer ID',
 'Expected keys with canonical nonblank Customer ID',
 'Eligible keys from closed Sales API manifest',
 'tenant_id+order_id+business_version',
 'AUTH_ORDER_MANIFEST_V1','1.0.0',
 'SalesDataOwner','ACTIVE','2026-12-09',NULL
),
(
 'customer_ref_valid_among_populated','1.0.0',
 'Populated Customer IDs with Valid MDM Reference',
 'Nonblank IDs with exactly one valid MDM record',
 'Distinct observed expected keys with nonblank ID',
 'tenant_id+order_id+business_version',
 'AUTH_CUSTOMER_ID_V1','1.0.0',
 'CustomerDataOwner','ACTIVE','2026-12-09',NULL
),
(
 'reference_verified_across_expected','1.0.0',
 'Expected Orders with Verified Identity',
 'Expected orders with MDM-verified Customer ID',
 'Eligible keys from closed Sales API manifest',
 'tenant_id+order_id+business_version',
 'AUTH_CUSTOMER_ID_V1','1.0.0',
 'CustomerDataOwner','ACTIVE','2026-12-09',NULL
);
~~~

`numerator_definition` and `denominator_definition` are human-readable descriptions; production requires **testable expression IDs, compiled query build hashes, SQL/Java implementation versions, and lineage**, rather than executing arbitrary SQL text from a metadata cell.

### 20.2. Authoritative Source Register

~~~sql
CREATE TEMP TABLE dq_gov_authority_register (
    authority_id TEXT PRIMARY KEY,
    business_attribute TEXT NOT NULL,
    source_system TEXT NOT NULL,
    dataset_id TEXT NOT NULL,
    tenant_scope TEXT NOT NULL,
    valid_from DATE NOT NULL,
    valid_to DATE,
    source_close_required BOOLEAN NOT NULL,
    owner_id TEXT NOT NULL,
    approval_id TEXT NOT NULL
);

INSERT INTO dq_gov_authority_register VALUES
(
 'AUTH_ORDER_MANIFEST_V1','expected_order_population',
 'SALES_API','ORDERS-CLOSED-MANIFEST','T1',
 '2026-01-01',NULL,TRUE,
 'SalesDataOwner','APPR-001'
),
(
 'AUTH_CUSTOMER_ID_V1','customer_identity_existence',
 'CUSTOMER_MDM','CUSTOMER-MDM-SNAPSHOT','T1',
 '2026-01-01',NULL,TRUE,
 'CustomerDataOwner','APPR-002'
);
~~~

**Authority by attribute:** Sales API defines **expected order count**, MDM verifies **customer identity**. Never treat one system as the authoritative source for all fields simply because it holds many tables.

### 20.3. Detecting Conflicts/Duplicate Labels Before Certification

~~~sql
SELECT
    metric_title,COUNT(*) AS active_definitions
FROM dq_gov_metric_catalog
WHERE status='ACTIVE'
GROUP BY metric_title
HAVING COUNT(*)>1;
~~~

Expected **0 rows** in the demo. The query only finds duplicate labels; a governance review must also check **two metric IDs with equivalent formulas/semantics**, or the same metric ID with two incompatible versions.

Errors that must enter change review: same metric ID with a changed numerator and unchanged version; metric still `ACTIVE` despite an expired authority; `DEPRECATED` metric still gaining new consumers; metric using a rule version incompatible with the source; source changed without updating lineage.

## 21. PostgreSQL: Assertions for Source, Denominator, and Snapshot

These statements are **test templates for a CI/test environment**. During the authoring of this lesson, **these statements were not executed**.

### 21.1. Manifest Closed and Expected Key Count

~~~sql
SELECT
    c.source_snapshot_id,c.is_closed,
    c.expected_logical_records,
    COUNT(m.order_id) AS manifest_rows,
    COUNT(DISTINCT (
      m.tenant_id,m.order_id,m.business_version
    )) AS manifest_distinct_keys
FROM dq_gov_source_control AS c
LEFT JOIN dq_gov_source_manifest AS m
  ON m.source_snapshot_id=c.source_snapshot_id
 AND m.source_system=c.source_system
 AND m.tenant_id=c.tenant_id
 AND m.business_date=c.business_date
GROUP BY c.source_snapshot_id,c.is_closed,
         c.expected_logical_records;
~~~

Expected one row: **`is_closed=true`, `expected=12`, `manifest_rows=12`, `distinct_keys=12`**. If the source is unclosed or mismatched, `presence_across_expected` must be **`PROVISIONAL/HOLD`**, not `FINAL`.

### 21.2. A Faulty Reference JOIN Can Multiply Records

~~~sql
-- Intentionally wrong method: omits effective interval filter.
SELECT COUNT(*) AS joined_rows
FROM dq_gov_population AS p
JOIN dq_gov_customer_mdm AS m
  ON m.customer_id=p.customer_id
 AND m.tenant_id=p.tenant_id;
~~~

`C004` has two effective versions; `COUNT(*)` after the JOIN can exceed the number of orders with valid references. Filter by **snapshot, tenant, as-of valid time, and status**, then verify **at most one unique reference match per logical order**.

### 21.3. Assertions on Exact Grain and Counts

~~~sql
WITH c AS (
    SELECT
      COUNT(*) AS expected_n,
      COUNT(*) FILTER (WHERE observed) AS observed_n,
      COUNT(*) FILTER (
        WHERE presence_outcome='PASS'
      ) AS present_n,
      COUNT(*) FILTER (
        WHERE reference_outcome='PASS'
      ) AS verified_n
    FROM dq_gov_rule_results
)
SELECT
    expected_n,observed_n,present_n,verified_n,
    (
      expected_n=12
      AND observed_n=11
      AND present_n=9
      AND verified_n=8
      AND verified_n<=present_n
      AND present_n<=observed_n
      AND observed_n<=expected_n
    ) AS invariant_pass
FROM c;
~~~

Expected `invariant_pass=TRUE`. In production, counts 12/11/9/8 must come from the actual manifest/snapshot and observed data; hardcode them only in **golden fixture tests**.

### 21.4. CI Gate for a Stable Fixture

~~~sql
DO $check$
DECLARE
    n_expected INTEGER;
    n_observed INTEGER;
    n_present INTEGER;
    n_verified INTEGER;
BEGIN
    SELECT
      COUNT(*),
      COUNT(*) FILTER (WHERE observed),
      COUNT(*) FILTER (
        WHERE presence_outcome='PASS'
      ),
      COUNT(*) FILTER (
        WHERE reference_outcome='PASS'
      )
    INTO
      n_expected,n_observed,n_present,n_verified
    FROM dq_gov_rule_results;

    IF n_expected<>12 OR n_observed<>11
       OR n_present<>9 OR n_verified<>8 THEN
        RAISE EXCEPTION
          'Metric regression expected 12/11/9/8 got %/%/%/%',
          n_expected,n_observed,n_present,n_verified;
    END IF;
END
$check$;
~~~

Beyond count tests, perform **key-set reconciliation**: one missing record and one unexpected record can offset in `COUNT` yet still corrupt population and KPIs.

## 22. Unchanged Quality Yet Changed KPI Due to Semantic Change

Suppose an old dashboard used predicate **`customer_id IS NOT NULL`** (allowing empty strings), while the approved metric requires **nonblank after trim**.

On the same 12 expected orders:

- **Old policy requiring only non-NULL:** `O009` has an empty string yet is counted; numerator = 10, denominator = 12 → **83.33%**.
- **New policy requiring nonblank:** `O009` is excluded; numerator = 9, denominator = 12 → **75.00%**.

\[
\Delta_{\mathrm{definition}}
=75.00\%-83.33\%
\approx\boxed{-8.33\ \text{percentage points}}.
\]

The data **did not change**; the definition changed. Never announce "quality dropped by 8.33 percentage points" without disclosing the **rule definition change**. The exact difference before rounding is \(75-83\frac13=-8\frac13\) percentage points.

Similarly, if the numerator is 9 while the denominator changes from **11 observed** to **12 expected**, the rate changes from **81.82% to 75.00%**. That is a **metric contract change**, not automatically a degradation in source data.

### 22.1. Versioning Workflow Without Breaking History

1. Submit a **change request** with rationale, source/currency/tenant scope, and business impact.
2. Compare current vs. new numerator and denominator on the **same input snapshot**.
3. Classify as breaking semantic change, config change, or semantics-preserving optimization.
4. List affected metrics, downstream dashboards, alert policies, and consumer owners.
5. Approve a **new definition version** and effective date; never overwrite the old one.
6. Run **parallel evaluation** during transition, retaining both versions.
7. Publish whether dashboards show **separate series** or a historical restatement.
8. If restating, publish a new publication generation linked to the prior one.
9. Monitor drift/parity/notifications and rollback readiness.
10. Retire the old definition once consumer migration and retention obligations are resolved.

### 22.2. Classifying Causes of KPI Movement

| Cause Category | Example | Required Evidence |
|---|---|---|
| Source truly degraded | Producer drops IDs | Raw data + fixed rule/scope |
| Population mix shifted | POS share rises | Cohort counts/weights |
| Metric definition changed | Denominator 11 → 12 | Definition versions |
| Rule changed | Non-NULL → nonblank | Policy hash + golden cases |
| SoT changed | MDM → CRM | Authority decision + as-of |
| Reference lag/outage | Master missing partition | Health + `UNKNOWN` |
| Checker skipped | Partition not evaluated | Manifest vs. evaluations |
| Dashboard stale | Cache retains last week's result | Publication timestamps |

Do not treat a KPI delta as sufficient causal proof. Use **fixed snapshots**, versioned re-evaluation, and controls.

## 23. Thresholds, SLIs, and Alerts Must Also Be Governed

**Metric definition** specifies *what is measured*; **threshold policy** specifies *when to alert*.

~~~yaml
alert_policy_id: ORDER_CUSTOMER_PRESENCE_SLO
policy_version: "2.0.0"
metric_id: customer_id_present_expected_rate
metric_definition_version: "1.0.0"
scope: "T1/SALES_API/CONFIRMED/daily"
trigger:
  operator: "<"
  threshold_percent: 95.00
required_evidence:
  source_manifest_closed: true
  required_rule_coverage_complete: true
  no_blocking_unknown: true
  min_denominator: 1
severity: HIGH
owner: SalesDataOwner
~~~

The **95% threshold is an example**, not a universal standard. With 9/12 = 75%, the alert fires **once evidence conditions are met**. When the manifest is unclosed or evaluation is incomplete, emit a **coverage/monitoring incident** instead of asserting a `FINAL` metric.

### 23.1. Separate KPI States

- **`GOOD/BREACH`:** sufficient evidence exists; comparison against threshold is meaningful.
- **`PROVISIONAL`:** source window is still open; denominator is not finalized.
- **`UNKNOWN/UNTRUSTED`:** source, rule coverage, or reference could not be verified.

Never turn `UNKNOWN` green with `COALESCE(result,100)` and never report a master timeout as record `FAIL` without evidence.

### 23.2. A KPI Result Event Must Be Self-Describing

~~~text
metric_id = customer_id_present_expected_rate
definition_version = 1.0.0
business_date = 2026-12-09
tenant_id = T1
source_snapshot = ORDERS-20261209-CLOSED
source_closed = TRUE
rule_policy_version = 1.0.0
numerator = 9
denominator = 12
ratio_raw = 0.75
ratio_display = 75.00%
metric_state = FINAL
alert_policy_version = 2.0.0
alert_state = BREACH
reference_snapshot_id = NOT_REQUIRED_FOR_PRESENCE_METRIC
~~~

If a fix brings the numerator to 10/12, create a **new evaluation/publication version** rather than silently mutating published values and losing lineage.

## 24. Java 17: Computing the Same KPI Suite with Strongly Typed Contracts

The Java 17 example uses the **standard JDK**, with no JSON parser or database connection. It takes synthetic data equivalent to PostgreSQL and performs four tasks:

1. Retains **expected population from the manifest** as the authoritative denominator.
2. Deduplicates **idempotent raw retries** before counting observed logical records.
3. Separates **presence** from **point-in-time reference verification by business date**.
4. Computes percentages from integer counters and asserts parity to catch divergence from SQL.

The code is named `GovernedMetricsDemo.java` in the Java 17 practice project. It does not need to be run in STEP 4; it serves as an algorithm example and assertion suite ready for CI integration in real systems.

### 24.1. Java 17 Source

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class GovernedMetricsDemo {
    static final LocalDate BUSINESS_DATE =
        LocalDate.of(2026,12,9);

    static final String SOURCE_SNAPSHOT =
        "ORDERS-20261209-CLOSED";

    static final String MDM_SNAPSHOT =
        "MDM-SNAP-20261210";

    record Key(
        String tenantId,
        String orderId,
        int businessVersion
    ) {}

    record Expected(
        Key key,
        String channel,
        LocalDate businessDate
    ) {}

    record Arrival(
        String arrivalId,
        Key key,
        String channel,
        LocalDate businessDate,
        String customerId,
        String payloadHash
    ) {}

    record MdmRecord(
        String tenantId,
        String customerId,
        LocalDate validFrom,
        LocalDate validTo,
        String customerStatus
    ) {
        boolean validAt(LocalDate at) {
            return !validFrom.isAfter(at)
                && (validTo==null || at.isBefore(validTo))
                && "ACTIVE".equals(customerStatus);
        }
    }

    enum RefOutcome {
        PASS,
        FAIL_REFERENCE_MISSING,
        NOT_EVALUATED,
        UNKNOWN_REFERENCE,
        CONFLICT
    }

    record Assessed(
        Expected expected,
        Arrival actual,
        boolean hasCustomerId,
        RefOutcome refOutcome
    ) {
        boolean observed() {
            return actual!=null;
        }
    }

    record Counts(
        int expected,
        int observed,
        int nonblank,
        int referenceVerified,
        int missingInput,
        int missingCustomerId,
        int missingReference,
        int referenceUnknown
    ) {}

    record Metric(
        String metricId,
        String definitionVersion,
        int numerator,
        int denominator
    ) {
        String percentage() {
            if (denominator==0) {
                return "N/A";
            }

            return BigDecimal.valueOf(numerator)
                .multiply(BigDecimal.valueOf(100))
                .divide(
                    BigDecimal.valueOf(denominator),
                    2,
                    RoundingMode.HALF_UP
                )
                .toPlainString() + "%";
        }
    }

    static Key key(String orderId) {
        return new Key("T1",orderId,1);
    }

    static Expected expected(
        String orderId,String channel
    ) {
        return new Expected(
            key(orderId),channel,BUSINESS_DATE
        );
    }

    static Arrival arrival(
        String receipt,
        String orderId,
        String channel,
        String customerId
    ) {
        return new Arrival(
            receipt,
            key(orderId),
            channel,
            BUSINESS_DATE,
            customerId,
            "hash-" + orderId.substring(1)
        );
    }

    static List<Expected> manifest() {
        return List.of(
            expected("O001","WEB"),
            expected("O002","WEB"),
            expected("O003","WEB"),
            expected("O004","WEB"),
            expected("O005","WEB"),
            expected("O006","WEB"),
            expected("O007","POS"),
            expected("O008","POS"),
            expected("O009","POS"),
            expected("O010","POS"),
            expected("O011","POS"),
            expected("O012","POS")
        );
    }

    static List<Arrival> arrivals() {
        List<Arrival> list = new ArrayList<>();

        list.add(arrival("a001","O001","WEB","C001"));
        list.add(arrival("a002","O002","WEB","C002"));
        list.add(arrival("a003","O003","WEB",null));
        list.add(arrival("a004","O004","WEB","C004"));
        list.add(arrival("a005","O005","WEB","C005"));
        list.add(arrival("a006","O006","WEB","C006"));

        list.add(arrival("a007","O007","POS","C007"));
        list.add(arrival("a008","O008","POS","C008"));
        list.add(arrival("a009","O009","POS",""));
        list.add(arrival("a010","O010","POS","C010"));
        list.add(arrival("a011","O011","POS","C011"));

        // Retry with the exact same key + payload + version.
        list.add(arrival("a012","O008","POS","C008"));
        return List.copyOf(list);
    }

    static MdmRecord mdm(
        String customerId,
        String from,
        String to,
        String status
    ) {
        return new MdmRecord(
            "T1",
            customerId,
            LocalDate.parse(from),
            to==null ? null : LocalDate.parse(to),
            status
        );
    }

    static List<MdmRecord> mdmSnapshot() {
        return List.of(
            mdm("C001","2026-01-01",null,"ACTIVE"),
            mdm("C002","2026-01-01",null,"ACTIVE"),
            mdm(
                "C004","2026-01-01",
                "2026-12-01","LEGACY"
            ),
            mdm("C004","2026-12-01",null,"ACTIVE"),
            mdm("C005","2026-01-01",null,"ACTIVE"),
            mdm("C006","2026-01-01",null,"ACTIVE"),
            mdm("C007","2026-01-01",null,"ACTIVE"),
            mdm("C008","2026-01-01",null,"ACTIVE"),
            mdm("C011","2026-01-01",null,"ACTIVE")
        );
    }

    static Map<Key,Expected> expectedKeys(
        List<Expected> manifest
    ) {
        Map<Key,Expected> expected = new LinkedHashMap<>();

        for (Expected row : manifest) {
            if (expected.putIfAbsent(row.key(),row)!=null) {
                throw new IllegalStateException(
                    "Duplicate manifest key: "+row.key());
            }
        }
        return expected;
    }

    static Map<Key,Arrival> canonicalize(
        List<Arrival> raw,
        Map<Key,Expected> manifest
    ) {
        Map<Key,Arrival> result = new LinkedHashMap<>();

        for (Arrival a : raw) {
            Expected declared = manifest.get(a.key());

            if (declared==null) {
                throw new IllegalStateException(
                    "Unexpected source key: "+a.key());
            }

            if (!Objects.equals(
                    a.channel(),declared.channel())
                || !Objects.equals(
                    a.businessDate(),declared.businessDate())) {
                throw new IllegalStateException(
                    "Source context mismatch: "+a.key());
            }

            Arrival previous =
                result.putIfAbsent(a.key(),a);

            if (previous!=null
                && (!Objects.equals(
                        previous.payloadHash(),
                        a.payloadHash())
                    || !Objects.equals(
                        previous.customerId(),
                        a.customerId())
                    || !Objects.equals(
                        previous.channel(),
                        a.channel()))) {
                throw new IllegalStateException(
                    "Conflicting same-version payload: "
                    +a.key());
            }
        }

        return result;
    }

    static boolean nonblank(String raw) {
        // Per fixture: both NULL and ASCII blank strings fail.
        // Unicode whitespace requires a shared normalization policy.
        return raw!=null && !raw.trim().isEmpty();
    }

    static List<Assessed> assess(
        List<Expected> manifest,
        Map<Key,Arrival> canonical,
        List<MdmRecord> reference,
        boolean mdmClosed,
        boolean mdmExhaustive
    ) {
        List<Assessed> result = new ArrayList<>();

        if (!mdmClosed || !mdmExhaustive) {
            throw new IllegalStateException(
                "Reference health UNKNOWN: not final");
        }

        for (Expected e : manifest) {
            Arrival actual = canonical.get(e.key());
            boolean observed = actual!=null;
            boolean present = observed
                && nonblank(actual.customerId());

            RefOutcome ref = RefOutcome.NOT_EVALUATED;

            if (present) {
                int matches=0;

                for (MdmRecord candidate : reference) {
                    if (candidate.tenantId().equals(
                            e.key().tenantId())
                        && candidate.customerId().equals(
                            actual.customerId())
                        && candidate.validAt(
                            e.businessDate())) {
                        matches++;
                    }
                }

                if (matches==1) {
                    ref=RefOutcome.PASS;
                } else if (matches==0) {
                    ref=RefOutcome.FAIL_REFERENCE_MISSING;
                } else {
                    ref=RefOutcome.CONFLICT;
                }
            }

            if (ref==RefOutcome.CONFLICT) {
                throw new IllegalStateException(
                    "Overlapping reference matches: "
                    +e.key().orderId());
            }

            result.add(
                new Assessed(e,actual,present,ref)
            );
        }

        return List.copyOf(result);
    }

    static Counts aggregate(
        List<Assessed> records,
        String channelFilter
    ) {
        int expected=0,observed=0,nonblank=0;
        int verified=0,missingInput=0;
        int missingCustomer=0,missingReference=0;
        int referenceUnknown=0;

        for (Assessed r : records) {
            if (channelFilter!=null
                && !channelFilter.equals(
                    r.expected().channel())) {
                continue;
            }

            expected++;

            if (!r.observed()) {
                missingInput++;
                continue;
            }

            observed++;

            if (!r.hasCustomerId()) {
                missingCustomer++;
                continue;
            }

            nonblank++;

            switch (r.refOutcome()) {
                case PASS -> verified++;
                case FAIL_REFERENCE_MISSING ->
                    missingReference++;
                case UNKNOWN_REFERENCE ->
                    referenceUnknown++;
                case CONFLICT ->
                    throw new IllegalStateException(
                        "Reference conflict");
                case NOT_EVALUATED ->
                    throw new IllegalStateException(
                        "Unexpected non-evaluated reference");
            }
        }

        return new Counts(
            expected,observed,nonblank,verified,
            missingInput,missingCustomer,
            missingReference,referenceUnknown
        );
    }

    static Metric metric(
        String id,int numerator,int denominator
    ) {
        if (numerator<0 || denominator<0
            || numerator>denominator) {
            throw new IllegalArgumentException(
                "Invalid metric counts: "+id);
        }
        return new Metric(id,"1.0.0",numerator,denominator);
    }

    static void assertCount(
        int actual,int expected,String name
    ) {
        if (actual!=expected) {
            throw new AssertionError(
                name+" expected="+expected
                +" actual="+actual);
        }
    }

    static void reportChannel(
        String label,Counts c
    ) {
        System.out.printf(
            "%s expected=%d observed=%d nonblank=%d " +
            "mdm_verified=%d%n",
            label,c.expected(),c.observed(),
            c.nonblank(),c.referenceVerified()
        );
    }

    public static void main(String[] args) {
        boolean salesManifestClosed=true;
        boolean mdmSnapshotClosed=true;
        boolean mdmSnapshotExhaustive=true;

        if (!salesManifestClosed) {
            throw new IllegalStateException(
                "Expected population provisional");
        }

        List<Expected> sourceManifest=manifest();
        List<Arrival> raw=arrivals();
        Map<Key,Expected> expected =
            expectedKeys(sourceManifest);
        Map<Key,Arrival> canonical =
            canonicalize(raw,expected);

        List<Assessed> evaluated=assess(
            sourceManifest,canonical,mdmSnapshot(),
            mdmSnapshotClosed,mdmSnapshotExhaustive
        );

        Counts all=aggregate(evaluated,null);
        Counts web=aggregate(evaluated,"WEB");
        Counts pos=aggregate(evaluated,"POS");

        int retryExtra=raw.size()-canonical.size();

        assertCount(raw.size(),12,"raw arrivals");
        assertCount(canonical.size(),11,"unique observed");
        assertCount(retryExtra,1,"extra retry rows");
        assertCount(all.expected(),12,"expected");
        assertCount(all.observed(),11,"observed");
        assertCount(all.nonblank(),9,"present IDs");
        assertCount(all.referenceVerified(),8,"MDM verified");
        assertCount(all.missingCustomerId(),2,"blank or null");
        assertCount(all.missingInput(),1,"missing input");
        assertCount(all.missingReference(),1,"missing ref");
        assertCount(all.referenceUnknown(),0,"unknown ref");

        assertCount(web.expected(),6,"WEB expected");
        assertCount(web.observed(),6,"WEB observed");
        assertCount(web.nonblank(),5,"WEB present");
        assertCount(web.referenceVerified(),5,"WEB ref");

        assertCount(pos.expected(),6,"POS expected");
        assertCount(pos.observed(),5,"POS observed");
        assertCount(pos.nonblank(),4,"POS present");
        assertCount(pos.referenceVerified(),3,"POS ref");

        System.out.printf(
            "raw=%d unique_observed=%d retry_extra=%d%n",
            raw.size(),canonical.size(),retryExtra
        );

        reportChannel("ALL",all);
        reportChannel("WEB",web);
        reportChannel("POS",pos);

        List<Metric> metrics=List.of(
            metric(
              "order_arrival_coverage",
              all.observed(),all.expected()),
            metric(
              "customer_id_present_given_observed",
              all.nonblank(),all.observed()),
            metric(
              "customer_id_present_expected_rate",
              all.nonblank(),all.expected()),
            metric(
              "customer_ref_valid_among_populated",
              all.referenceVerified(),all.nonblank()),
            metric(
              "reference_verified_across_expected",
              all.referenceVerified(),all.expected())
        );

        for (Metric m : metrics) {
            System.out.printf(
                "%s@%s=%d/%d=%s%n",
                m.metricId(),
                m.definitionVersion(),
                m.numerator(),
                m.denominator(),
                m.percentage()
            );
        }
    }
}
~~~

### 24.2. Expected Output

~~~text
raw=12 unique_observed=11 retry_extra=1
ALL expected=12 observed=11 nonblank=9 mdm_verified=8
WEB expected=6 observed=6 nonblank=5 mdm_verified=5
POS expected=6 observed=5 nonblank=4 mdm_verified=3
order_arrival_coverage@1.0.0=11/12=91.67%
customer_id_present_given_observed@1.0.0=9/11=81.82%
customer_id_present_expected_rate@1.0.0=9/12=75.00%
customer_ref_valid_among_populated@1.0.0=8/9=88.89%
reference_verified_across_expected@1.0.0=8/12=66.67%
~~~

### 24.3. Pedagogical Boundaries and Productionization

- The code uses `trim()` for **ASCII whitespace in the fixture**; SQL `btrim()` and Java `trim()` are not completely equivalent across all Unicode characters. Production must standardize a normalization policy, use golden Unicode cases, and version changes.
- `payload_hash` is a synthetic label, not cryptographic evidence. Production requires hashing raw bytes/payload, canonicalization semantics, and collision resistance.
- `Map<Key,Arrival>` retains one representative for idempotent retries; when the same business key/version carries a different payload, the program **rejects** instead of picking a winner.
- `mdmClosed` and `mdmExhaustive` are set to `TRUE` in the example to simulate the source; production must read **trusted source publication metadata**. If the reference is unavailable, keep `UNKNOWN`/`HOLD` rather than reporting a false `FAIL_REFERENCE_MISSING`.
- This program **does not verify a real master source** and Java code was not executed during lesson authoring.
- `BigDecimal` is used only for **display percentages**; monetary values in production require exact decimal precision and separate unit/rounding policies.
- Java and SQL results simulate the same logic. Real parity verification requires running on the same immutable snapshot and checking exact key sets/outcomes, not just hardcoded counters.
- With multiple tenants, source systems, business versions, or reference snapshots, include all of them in keys and authority selection; do not hardcode `T1`/`2026-12-09` as in the fixture.

## 25. Governance Scenario: Request to Switch Authoritative Source from MDM to CRM

Suppose the Sales team proposes: "MDM updates slowly; let's take Customer ID from CRM as the authoritative source because CRM has more records and the dashboard will show a higher rate." This proposal **lacks sufficient justification** to switch authority. You must clarify **which concept** is being verified and **which source holds authority**.

### 25.1. Sample Change Request

~~~text
change_id: GOV-SOT-CUSTOMER-20261210-01
term: Customer Identity
affected_attribute: customer_id
current_authority: CUSTOMER_MDM / authority V1
proposed_authority: CRM / pending review
reason: MDM latency and source records not found
scope: tenant T1, SALES_API orders, date windows
current_metric_ids:
  customer_ref_valid_among_populated
  reference_verified_across_expected
proposed_effective_from: NOT_APPROVED
evidence_required:
  CRM record provenance
  ID namespace mapping accuracy
  overlapping/time-validity checks
  MDM vs CRM conflict sample
  snapshot completeness and freshness
  consumer/report impact
  replay on fixed data snapshot
owner: CustomerDataOwner
steward: DataGovernance
approvers: BusinessOwner, Security/Compliance if applicable
status: IN_REVIEW
~~~

**Never switch the authoritative source just to make KPIs "greener".** You must prove CRM genuinely holds authority for identity, or designate it only as a **supplementary source for evidence gathering**, insufficient for a `FINAL` conclusion.

### 25.2. Evaluation Using a Comparison Sample

On Customer IDs within the same scope/time:

| Group | Meaning | Action |
|---|---|---|
| Present in both MDM and CRM, same identity | Both sources agree | Verify provenance and sample |
| Present in MDM, absent in CRM | CRM may be incomplete | Do not automatically downgrade MDM |
| Absent in MDM, present in CRM | CRM may be fresher, or holds unverified contacts | Investigate effective time/authority |
| Present in both with different identities | Conflict | Steward resolves, preserve audit |
| Both unavailable | `UNKNOWN` | Do not auto-`PASS` |
| MDM receives new record after source close | Correction/restatement | Versioned reassessment |

**Do not use CRM presence as proof that "MDM is wrong"** if CRM originates from the same upstream; comparison must inspect lineage and actual verification authority. The review outcome may be: improve MDM sync SLA, add an exception workflow, use CRM as an **auxiliary reference**, or formally transfer authority by attribute and effective period. These outcomes carry different governance consequences.

### 25.3. When an Authoritative Source Switch Is Approved

Workflow:

1. Lock the new authority scope, mapping, effective date, and conflict-resolution policy.
2. Record the authority decision/version, data owner approval, and evidence sources.
3. Open **shadow validation**: run old MDM and new CRM on the **same raw input snapshot** without overwriting historical findings.
4. Compare matches/reference outcomes, misses, conflicts, `UNKNOWN`, and **coverage** by source/tenant/time.
5. Update rule/metric definition versions if semantics, denominators, or conditions change.
6. Run SQL/Java regressions and boundary tests (new IDs, inactive records, effective intervals, source outage).
7. Update lineage, dashboard labels, and consumers; define whether metric series have a breakpoint.
8. Approve the historical restatement policy; if restating the past, preserve **before and after publications**.
9. Monitor new authority health, conflicts, freshness, and missing IDs post-rollout.
10. Retire the old authority only after sufficient data/evidence and expiration of the rollback/replay horizon.

**Change outcomes must carry explicit states:** `APPROVED`, `REJECTED`, or `REQUIRES_MORE_EVIDENCE`. Never let an operator swap a reference URL config and treat it as a governance decision.

## 26. Common Pitfalls When Managing Terms, Metrics, and Authoritative Sources

| Pitfall | Why It Is Dangerous | Prevention |
|---|---|---|
| Using column name as business definition | Similar field names across different domains | Glossary term ID + scope |
| Using one "customer master" for all needs | Authority differs across identity, billing, contact | Attribute-level SoT |
| Everyone edits glossary without approval | Semantic drift | Owner + steward + review |
| One KPI name for multiple denominators | Conflicting numbers despite valid queries | Certified metric IDs |
| Omitting entity grain | Retries/findings inflate counts | Logical key + dedup policy |
| Counting raw arrivals as expected population | Lost source records are hidden | Independent manifest |
| Using `COUNT(*)` after SCD2 MDM JOIN | One ID has multiple effective versions | Temporal join + uniqueness |
| Running `COUNT(DISTINCT)` without keeping raw | Loses duplicate/conflict evidence | Immutable raw + canonical |
| Empty or blank values treated as `PASS` | Wrong completeness | Nonblank semantics + tests |
| Using current MDM to check last month's orders | Wrong valid time | Reference snapshot + effective interval |
| Picking `updated_at DESC LIMIT 1` as truth | Hides conflicting records | Conflict decision, no arbitrary winner |
| Unclosed master lookup miss treated as `FAIL` | False rejection | `UNKNOWN` + source-close gate |
| MDM outage reported as 0% on dashboard | Confuses missing reference with missing source | `UNKNOWN/UNTRUSTED` |
| Authoritative source derived from the same source field | Circular confirmation | Independent authority/lineage |
| Editing formula without versioning | History mutates silently | Definition versions/restatement |
| Changing alert threshold without audit | Incident behavior drift | Alert policy version |
| Modifying KPI to hit target | Metric gaming | Approvals and independent evidence |
| Mixing corrections with new orders | Wrong denominator | Business version/as-of |
| Not checking missing evaluations | Broken checker yields high PASS rate | Required rule coverage |
| Averaging percentages | Wrong total rate when sample sizes differ | Ratio of sums |
| Not defining `N/A` when denominator = 0 | Division by zero or arbitrary 100% | Explicit undefined policy |
| Rounding too early | Totals and cohorts diverge | Store exact counts/decimals |
| Omitting timezone/source close | Wrong period, late arrivals | Window contract |
| Omitting master provenance | Cannot prove accuracy | Authority/evidence links |
| Confusing SoR with SoT | Event recorder assumed authoritative for every field | Per-attribute decision |
| Skipping consumer impact assessment on metric change | Dashboards/alerts break semantics | Change-impact mapping |
| Altering raw data to beautify KPI | Loses audit trail, reference inconsistency | Correction version and approval |
| Not protecting PII in findings | Customer data exposure | Masking, least privilege |
| No owner assigned for source | Stale reference goes unhandled | Owner/SLA/escalation |
| Not checking SQL/Java metric parity | Two engines yield different rates for same metric | Golden snapshots + contract tests |
| Retiring old version too early | Cannot reproduce history | Retention/replay policy |

### 26.1. Four Verification Questions Before Trusting a KPI

1. **Population:** Is there independent evidence of expected record count, entity grain, and source close?
2. **Semantics:** Are metric ID/version, numerator, denominator, exclusions, timezone, unit, and rule policy clear?
3. **Authority:** If checking accuracy/reference, does the authoritative source hold authority for that attribute at as-of, and is the snapshot complete?
4. **Reproducibility:** Can SQL/Java be re-run on the same input/manifest/reference snapshots and produce the exact same counts?

If any of the four cannot be answered, the metric must display **insufficient evidence or provisional** rather than being interpreted as a verified quality figure.

## 27. Practice Exercise: Building a Metric Contract for a Second Source

Another company has **10 expected order IDs** in a closed manifest for tenant `T2`, business date `2026-12-09`, status `CONFIRMED`. All orders share one business version, schema, and unified rule policy. There are two channels `WEB`/`POS`, with **5 expected orders** each.

### 27.1. Exercise Dataset

| Order | Channel | In Manifest | Raw Arrivals | `customer_id` | Reference in Closed MDM Snapshot |
|---|---|---|---:|---|---|
| **A01** | WEB | Yes | 1 | U001 | Yes, valid |
| **A02** | WEB | Yes | 1 | U002 | Yes, valid |
| **A03** | WEB | Yes | 1 | SQL NULL | Reference not checked |
| **A04** | WEB | Yes | 1 | U004 | Yes, valid |
| **A05** | WEB | Yes | 1 | U005 | Yes, valid |
| **A06** | POS | Yes | 1 | U006 | Yes, valid |
| **A07** | POS | Yes | **2** | U007 | Yes, valid |
| **A08** | POS | Yes | 1 | Empty string | Reference not checked |
| **A09** | POS | Yes | 1 | U009 | **Does not exist in MDM** |
| **A10** | POS | Yes | **0** | No input | Reference not checked |

Both deliveries of **A07** share the same tenant, order ID, business version, and payload hash. The MDM snapshot is **closed, exhaustive, has no effective-interval overlaps, and uses the same namespace**. There are no unknown references in the exercise set except for hypothetical scenarios stated in specific questions.

### 27.2. Questions

1. Explain the difference between a **business glossary** and a **data dictionary** using the Customer ID example.
2. Why is `customer_id TEXT NOT NULL` insufficient to define "ID present" completeness?
3. Distinguish metric contract, rule catalog, and source-of-truth register.
4. Identify the grain of a raw arrival, business order, rule evaluation, and KPI.
5. How many expected logical orders are there?
6. How many raw arrival rows and how many unique observed orders are there?
7. How many duplicate extra delivery rows exist, and on which order?
8. What is the raw retry overhead share over raw arrivals?
9. How many observed orders have a nonblank Customer ID?
10. How many observed orders have a missing/blank Customer ID? How many expected IDs have not arrived?
11. Calculate **arrival coverage** over the expected population.
12. Calculate **Customer ID presence among observed**.
13. Calculate **Customer ID presence across expected**.
14. Calculate **reference validity among populated Customer IDs**.
15. Calculate **reference-verified across expected**.
16. Calculate arrival/presence counts and rates separately for `WEB` and `POS`.
17. Why shouldn't you take a simple average of the two presence-given-observed rates for `WEB`/`POS`?
18. Does `A09` fail the presence rule or the referential integrity rule?
19. Should `A10` be marked `FAIL` by the presence validator when there is no input? Is it included in the end-to-end denominator?
20. Explain why raw count = expected count does not prove data completeness.
21. If the MDM snapshot is not yet source-closed, what should the outcome of `A09` be?
22. If two MDM rows for `U004` have overlapping valid intervals, how must this be handled?
23. If the rule changes from nonblank to non-NULL only, how does the presence-across-expected numerator change?
24. If the presence denominator changes from expected to observed while the numerator stays the same, is it still the same metric version?
25. If another source sends an extra order `A11` not in the closed manifest, may `A11` be automatically added to the denominator?
26. If the `A07` retry has a different payload for the same business version, may it still be silently deduplicated?
27. If a record from `2026-11-20` is checked against the current `2026-12-10` customer master, which temporal conditions may be wrong?
28. Write draft SQL to find expected orders lacking canonical arrivals.
29. Write draft SQL to count nonblank customer IDs over **distinct logical orders**, not raw arrivals.
30. Write draft SQL to detect valid-time overlaps in the customer master.
31. List at least 15 key fields in a metric contract needed for reproducibility.
32. Give three reasons an authoritative snapshot may need to return `UNKNOWN` instead of `FAIL` when a key lookup misses.
33. If the same metric ID changes its numerator from 7 to 8 via a relaxed policy, is a new version needed? Why?
34. If the alert threshold changes from 95% → 90% without changing the metric, which layer must be versioned?
35. Name at least four roles involved in approving an authoritative source switch from MDM to CRM.
36. Outline a safe authoritative source switch process that preserves historical comparability.
37. When all 10 expected orders arrive with nonblank IDs, can you automatically conclude 100% customer accuracy?
38. If a dashboard shows 70% while another report shows 77.78%, what must be verified before claiming one side is wrong?
39. If a data mart built from Sales API itself contains `U009`, is it sufficient as an oracle confirming `U009` is a real customer?
40. Propose **golden tests** so a SQL implementation and a Java 17 implementation yield identical results.
41. When the policy requires a source-closed denominator while the source is still open, which KPI status should be displayed?
42. Outline a post-implementation checklist when releasing a new metric definition and historical restatement.

## 28. Suggested Answers and Explanations

### 28.1. Terms, Grain, and Sources

**Question 1.** The business glossary states **"Customer ID is a customer identifier verified by the MDM authority within a namespace and period"**, or a "Customer ID present" term checking nonblank only. The data dictionary records the physical column `orders.customer_id TEXT`, nullability, charset, and constraints. Schema **does not tell you** which customer entity that attribute represents.

**Question 2.** `TEXT NOT NULL` still permits `''` or `'   '`; nor does it prove the ID exists in MDM. Nonblank completeness requires a rule with a normalization policy; referential accuracy requires another authority.

**Question 3.** A metric contract defines aggregate calculation/numerator/denominator; a rule catalog defines predicate and outcome at entity grain; a source-of-truth register specifies the authoritative source **for attribute, domain, and as-of**.

**Question 4.** Raw arrival grain is one delivery/receipt ID. Business order grain is `(tenant,order_id,business_version)`. Rule evaluation grain is `(run,order_key,rule_id,policy_version)`. KPI grain is `(metric_id,definition_version,window,scope,snapshot)` with numerator/denominator over the chosen population.

### 28.2. Calculating Record Counts and Denominators

**Question 5.** Expected logical orders = **10**, per `A01`–`A10` from the closed manifest.

**Question 6.** Raw arrivals: `WEB` has 5, `POS` has 5 (`A06`, `A07` twice, `A08`, `A09`), totaling **10 raw rows**. Unique observed keys = **9** due to `A07` retry and `A10` missing.

**Question 7.** **1 duplicate extra raw row**, on `A07`; does not duplicate the business order.

**Question 8.** Retry overhead share \(1/10=\boxed{10\%}\) over raw arrivals; do not call it 10% duplicated business orders.

**Question 9.** Nonblank Customer IDs = **7**: `A01`, `A02`, `A04`, `A05`, `A06`, `A07`, `A09`.

**Question 10.** Missing/blank IDs among **observed** = **2** (`A03` NULL, `A08` empty); missing expected input = **1** (`A10`). Do not mark `A10` as a rule `FAIL` when no evaluation ran.

**Question 11.** Arrival coverage:

\[
\frac9{10}=\boxed{90\%}.
\]

**Question 12.** Presence among observed:

\[
\frac7{9}\approx\boxed{77.78\%}.
\]

**Question 13.** Presence across expected:

\[
\frac7{10}=\boxed{70\%}.
\]

**Question 14.** **6 nonblank IDs** are verified by MDM, while `U009` does not exist:

\[
\frac67\approx\boxed{85.71\%}.
\]

**Question 15.** Reference-verified across expected:

\[
\frac6{10}=\boxed{60\%}.
\]

This is not a presence KPI because it includes an authority verification condition.

**Question 16.** Channel breakdown:

| Cohort | Expected | Observed Unique | Nonblank | MDM Verified | Arrival Coverage | Presence Observed | Presence Expected |
|---|---:|---:|---:|---:|---:|---:|---:|
| WEB | 5 | 5 | 4 | 4 | **100%** | **80%** | **80%** |
| POS | 5 | 4 | 3 | 2 | **80%** | **75%** | **60%** |
| Total | **10** | **9** | **7** | **6** | **90%** | **77.78%** | **70%** |

**Question 17.** The simple average of 80% and 75% is **77.5%**, whereas the true rate over the observed set is \((4+3)/(5+4)=7/9\approx 77.78\%\). The two cohorts have denominators 5 and 4, so you must use **ratio of sums** or denominator-weighted average.

### 28.3. Rule Outcomes and Authority

**Question 18.** `A09` has nonblank `customer_id=U009`, so it **PASSes presence**. Because the closed/exhaustive MDM lacks `U009`, `A09` **`FAIL_REFERENCE_MISSING`** under the referential integrity rule. Do not turn it into a presence `FAIL`.

**Question 19.** `A10` **was not evaluated by the validator**, so the presence outcome is **missing evaluation/`NOT_EVALUATED_NO_INPUT`** depending on the state system, not a `FAIL` from an executed rule. However, `A10` remains in the **10 expected** denominator and outside the **7 nonblank** numerator of the end-to-end metric.

**Question 20.** There are **10 raw arrivals and 10 expected**, but one raw arrival for `A07` is duplicated while `A10` has not arrived. The two discrepancies offset in `COUNT`, while key-set coverage is only **9/10**.

**Question 21.** `UNKNOWN_REFERENCE_INCOMPLETE` (or equivalent status); do not treat `U009` as confirmed absent. It is only a provisional `NOT_FOUND`, lacking evidence of absence in a closed authoritative source.

**Question 22.** Report **`REFERENCE_CONFLICT`**, inspect effective intervals and recorded times; do not arbitrarily pick one version. The steward/authority owner resolves or applies an approved tie-break policy, retains audit trail, and re-evaluates.

**Question 23.** `A08` has an empty string, which is non-NULL. Requiring only non-NULL raises the presence-across-expected numerator from **7 to 8**, keeping denominator **10**: 70% → **80%**. The source did not change; this is a **rule semantics** change.

**Question 24.** No. Expected denominator = 10 yields 70%; observed denominator = 9 yields 77.78%. A different metric ID or semantic definition version is required, with clear labeling and consumer impact disclosure.

**Question 25.** Not yet. `A11` is an **unexpected arrival** relative to the closed manifest. Reconcile with the source authority/manifest correction: if the manifest missed it, release an approved new manifest version; never expand the denominator just because raw arrived.

**Question 26.** No. Two different payloads for the same logical key/business version constitute a **conflicting duplicate**; verify correction semantics, source authority, and quarantine rather than arbitrarily taking the last arrival.

**Question 27.** **Valid time** may be wrong (the newer master was not yet effective on Nov 20), as well as **recorded/system time** (at prior publication time the correction was unknown), namespace, and reference snapshot as-of. Choose per revalidation/restatement policy.

### 28.4. SQL, Metadata, and Change Governance

**Question 28.** Find expected keys not yet present in canonical arrivals:

~~~sql
SELECT m.tenant_id,m.order_id,m.business_version
FROM expected_manifest AS m
LEFT JOIN canonical_arrivals AS c
  ON c.tenant_id=m.tenant_id
 AND c.order_id=m.order_id
 AND c.business_version=m.business_version
WHERE c.order_id IS NULL;
~~~

`expected_manifest` and `canonical_arrivals` are illustrative exercise table names. In the main example, SQL implemented the same logic using `dq_gov_source_manifest` and `dq_gov_canonical`. Use **`LEFT JOIN` from expected** so missing records do not disappear.

**Question 29.** Compute numerator over **unique logical observed keys** after verifying same-key deliveries do not conflict:

~~~sql
WITH unique_observed AS (
  SELECT DISTINCT ON (
    tenant_id,order_id,business_version
  )
    tenant_id,order_id,business_version,
    customer_id
  FROM raw_arrivals
  ORDER BY
    tenant_id,order_id,business_version,
    received_at,arrival_id
)
SELECT COUNT(*) FILTER (
  WHERE NULLIF(btrim(customer_id),'') IS NOT NULL
) AS populated_ids
FROM unique_observed;
~~~

In production, **JOIN with the manifest matching source/tenant/scope** and **guard against conflicting duplicates**. This query is only a dedup sketch; never rely on `DISTINCT ON` alone as authority winner selection.

**Question 30.** Detect two overlapping versions:

~~~sql
SELECT a.customer_id,
       a.valid_from,a.valid_to,
       b.valid_from,b.valid_to
FROM customer_mdm AS a
JOIN customer_mdm AS b
  ON a.snapshot_id=b.snapshot_id
 AND a.tenant_id=b.tenant_id
 AND a.customer_id=b.customer_id
 AND a.valid_from<b.valid_from
 AND daterange(a.valid_from,a.valid_to,'[)')
     && daterange(b.valid_from,b.valid_to,'[)');
~~~

If overlaps exist, resolve by authority policy rather than picking the first row. If identical `valid_from` values repeat, a source uniqueness constraint or row IDs are also needed; `a.valid_from<b.valid_from` prevents symmetric double-counting rather than replacing same-start duplicate checks.

**Question 31.** At least 15 metadata fields: `metric_id, definition_version, canonical_name, business_term_ids, owner, steward, entity_grain, logical_key, source_system, eligible_population, numerator_predicate, denominator_predicate, manifest_source_id, source_close_policy, rule_id, rule_policy_version, reference_source_id, reference_snapshot_id, business_window, timezone, input_snapshot_id, correction_policy, dedup_policy, unknown_policy, unit, rounding_policy, breakdowns, effective_from/to, publication_generation, approval_id, lineage_ids`.

**Question 32.** At least three causes of `UNKNOWN`: (1) MDM snapshot not yet **source-closed**/replication lag; (2) registry/master **outage or timeout**; (3) two **conflicting/overlapping** unresolved authority versions; (4) no mapping from source ID namespace to master; (5) reference snapshot does not match the effective period. Never treat absence in an incomplete snapshot as `FAIL` evidence.

**Question 33.** Yes. Changing nonblank to non-NULL alters `A08`'s pass status and moves the numerator from 7→8 while raw data is unchanged. A **new rule policy version** is required along with matching metric definition/version and dashboard disclosure; the definition cannot stay identical.

**Question 34.** Change the **alert/threshold policy version**; the **metric definition version** does not necessarily change since the ratio/numerator/denominator are unchanged. Downstream alert history must record which policy applied at evaluation time.

**Question 35.** At least: **Customer Data Owner** accountable for identity semantics, **Data Steward** reviewing glossary/mapping/conflicts, **Source system owners** of MDM/CRM confirming SLAs and provenance, **Data Engineering/DQ owners** running tests/replays, **Business Data Owner** signing off impact, and **Security/Compliance** where PII or regulations apply.

**Question 36.** Lock raw/manifest/metric versions → design new authority scope → reconcile fixed sample between MDM and CRM → resolve unmapped/conflicted IDs and source-close → approve effective date/version → run shadow/parallel validation → update catalog/lineage/consumer contracts → decide audited historical restatement → canary and post-rollout monitoring. Never overwrite the reference source of past KPIs in place.

**Question 37.** No. Ten nonblank Customer IDs prove only **completeness of presence** across the expected population. Accuracy/identity correctness requires verification against an authoritative source with effective history; arbitrary non-empty IDs still pass nonblank checks.

**Question 38.** Compare **`metric_id`, `definition_version`, numerators and denominators (`7/10` vs `7/9`), scope, business date/source close, raw retry dedup, source snapshot, rule policy, and `as-of` time**. Both rates may be correct under two distinct populations; relabel to eliminate ambiguity.

**Question 39.** No. If the data mart copies `U009` from Sales API itself, the lookup shows only **self-consistency**, not independent authoritative verification. Inspect lineage and true verification authority to avoid circular validation.

**Question 40.** Golden cases should cover: all expected/observed valid → 100%; one expected missing → coverage drops; SQL `NULL` and blank → presence `FAIL`; raw retry with same hash → canonical counts unchanged; conflicting same-key hash → `CONFLICT`; MDM missing in closed snapshot → reference `FAIL`; MDM incomplete/outage → `UNKNOWN`; `C004` two non-overlapping valid-time versions → exactly one effective match; two overlapping active reference rows → conflict; changed definition/version → regression gate. Compare **exact key sets and counters**, not just rounded percentages.

**Question 41.** While the manifest remains open, the end-to-end expected-population metric must stay in **`PROVISIONAL/PENDING`** or **`UNKNOWN`** per contract. Conditional observed metrics may be reported under a separate label, but do not publish a final figure over a temporary denominator.

**Question 42.** Post-implementation checklist: new definition/version approved; owners and affected consumers notified; old/new computed on identical fixed snapshots; SQL/Java golden parity and alert policy tests pass; reference authority effective-time verified; lineage/mappings updated; publication generation/previous version retained; restatement policy signed off; canary monitoring and run coverage show no drop; dashboard labels display exact numerator/denominator; rollback/replay and support handoff ready.

### 28.5. Extension Exercise: If One Condition Changes, What Else Must Change?

Try altering one assumption in the exercise set:

- **`A08`** changes from empty string to `'  '`: under nonblank-after-trim, still `FAIL`; under non-NULL only, `PASS`. This shows **normalization is part of the rule definition**.
- **`A09`** has ID `U009` and MDM is not yet closed: **reference outcome changes from `FAIL` to `UNKNOWN`**; do not report 6/7 as final if the metric requires all reference checks verified.
- **`A10`** arrives validly with Customer ID `U010` verified by MDM: expected remains 10; observed rises 9→10; nonblank 7→8; verified 6→7. KPIs must be recomputed under a new snapshot/publication generation.
- **Manifest rises from 10 to 12 expected orders** while observed/nonblank remain 9/7: arrival coverage moves 9/10→9/12 = 75%, presence across expected 7/10→7/12 ≈ 58.33%. Verify whether this is a **valid population change** or a manifest bug before labeling it "quality drop".

Record **changed input conditions, policy/snapshot version, and new results**. Never preserve a KPI name/version when denominator semantics or standards have changed.

## 29. Implementation Checklist for Governing Terms, Metrics, and Authoritative Sources

### 29.1. Terms and Scope

- [ ] Stable **business term ID**, standard name, clear definition, and owner exist.
- [ ] **Inclusions, exclusions, examples, and counterexamples** are documented.
- [ ] **Domain, scope, tenant/source applicability, and identity namespace** are defined.
- [ ] **Business terms** are separated from physical column/schema names.
- [ ] Synonyms/forbidden aliases and mappings from old labels to new labels exist.
- [ ] Term effective time/version and approval history exist.
- [ ] Checked for duplicate, conflicting, or outdated terms when business processes change.

### 29.2. KPI and Rule Contracts

- [ ] Metric ID/version, owner, steward, consumers, and intended purpose are defined.
- [ ] Entity grain, logical key, business version, and dedup rule are approved.
- [ ] Eligible population has clear **scope/source/status/window/timezone**.
- [ ] Numerator and denominator are specified **sufficiently for reproduction**, not just "valid COUNT".
- [ ] Source manifest/authority exists for expected population.
- [ ] Handling defined for **missing input, NULL/blank, UNKNOWN, NOT_EVALUATED, NOT_APPLICABLE**.
- [ ] Rule ID/policy version and coverage requirements exist for rules feeding metrics.
- [ ] Uses **ratio of sums** when aggregating across partitions/cohorts.
- [ ] Denominator = 0 is defined as **`N/A`**, never arbitrarily 0%/100%.
- [ ] Unit, precision, rounding, threshold, and alert policy version exist.
- [ ] Does not merge **completeness, referential validity, accuracy, and timeliness** into one uninterpretable ratio.
- [ ] KPI has effective dates and statuses `DRAFT/APPROVED/ACTIVE/DEPRECATED/RETIRED`.
- [ ] SQL/Java implementation build hashes and golden tests are linked to the metric contract.
- [ ] Historical/restatement policy exists when changing formulas or denominators.

### 29.3. Authoritative Sources and Time

- [ ] Source-of-truth is defined by **attribute/domain**, not just whole systems.
- [ ] Verified **SoR vs. SoT vs. reference vs. golden record vs. derived mart**.
- [ ] Source owner, publication SLA, and completeness/source-close metadata exist.
- [ ] Valid time, system/recorded time, and evaluation as-of are defined.
- [ ] Effective intervals, statuses, and reference snapshot IDs exist for lookups.
- [ ] Rules exist for **conflicting sources, incomplete master, stale data, outages, or missing mappings**.
- [ ] Active reference overlaps and multiple matches are checked before asserting `PASS`.
- [ ] Current master is never blindly applied to historical transactions.
- [ ] Reference derived from the same raw field is never used to prove accuracy.
- [ ] Sensitive fields have access controls/masking, and evidence never leaks PII.
- [ ] Authority changes have owner, approval, effective date, and downstream impact assessment.

### 29.4. Data, Monitoring, and Publication

- [ ] Input manifest/key-set reconciliation exists beyond raw `COUNT`.
- [ ] Raw arrivals, canonical logical orders, and current business versions are separated.
- [ ] Duplicate retries with identical hash do not inflate the logical denominator.
- [ ] Conflicting duplicate payloads are controlled/quarantined, not hidden by `DISTINCT ON`.
- [ ] Missing expected keys are reported without fabricating `PASS/FAIL` rule outcomes.
- [ ] Rule results exist on the exact snapshot with **required evaluation coverage**.
- [ ] Metric invariants checked: `verified<=present<=observed<=expected` within matching scope.
- [ ] Dashboards show **numerator, denominator, version, window, as-of, and source**.
- [ ] Metric state **`FINAL/PROVISIONAL/UNKNOWN/UNTRUSTED`** is tracked.
- [ ] Synthetic canary/golden SQL and Java share identical inputs to detect semantic drift.
- [ ] Monitoring SLAs exist for source authority and dashboard freshness.
- [ ] Source/ref outages lead to `UNKNOWN`/escalation, never green status.
- [ ] Lineage spans manifest/raw/MDM/rule/evaluation to metric and dashboard.
- [ ] Owner/incident escalation exists for metric conflicts and reference disputes.
- [ ] Audit exists when configs, policies, glossaries, references, or alert thresholds change.
- [ ] Plan exists for correction/re-evaluation, re-publication, and downstream reconciliation.

### 29.5. Change Approval

- [ ] Change request states **business rationale, risk, scope, old/new semantics**.
- [ ] Distinguishes **clarification**, **implementation-only**, **rule semantics**, **metric denominator**, and **authority selection** changes.
- [ ] Approvals follow RACI, restricting self-approval on high-risk changes.
- [ ] Side-by-side old/new definitions run on **fixed snapshots**.
- [ ] Golden positive/negative/boundary cases exist and verify **both code and metadata**.
- [ ] Effective time, consumer communication, dashboard labels, and rollback exist.
- [ ] No silent history edits: historical restatements have explicit versions/approvals.
- [ ] Post-deploy metric monitoring and change-request closure criteria exist.

## 30. Summary: Semantics Are Part of Data Quality

Principles to remember:

1. **A term is not a column name.** It is a business definition with scope, examples, exclusions, owner, and effective period.
2. **A rule is not a metric.** A rule produces outcomes at entity grain; a metric aggregates over a published population.
3. **A metric is not just a ratio.** It requires numerator, denominator, eligibility, time window, rule version, unit, rounding, and snapshot.
4. **An authoritative source is not "the newest table".** Authority depends on attribute, domain, identity namespace, valid time, publication status, and verifiability.
5. **A system of record is not automatically the source of truth for every attribute.**
6. **`NULL`, empty string, blank, missing input, and missing reference are distinct phenomena** requiring a clear taxonomy.
7. In the illustrative dataset, there are **12 expected logical orders, 12 raw arrivals, yet only 11 distinct observed orders** due to one retry and one unreceived order.
8. There are **9 orders with nonblank customer IDs**, yielding presence among observed **9/11 = 81.82%** and presence across expected **9/12 = 75.00%**.
9. Among the nine present IDs, only **eight are verified by MDM at the business date**, yielding reference validity **8/9 = 88.89%** and verified across expected **8/12 = 66.67%**.
10. **`O012` missing input** is not an executed rule `FAIL`; it still belongs to the expected denominator of end-to-end coverage.
11. **`O010` nonblank without an authority match** is presence `PASS`, reference `FAIL`, without distorting the semantics of the presence metric.
12. **Effective-time master lookups and source-close health** are prerequisites for treating "not found" as reliable negative evidence.
13. **Changing authoritative sources or denominators without versioning** strips KPI time series of explainability.
14. **Never average ratios with different denominators** and never let raw retries/joins inflate logical entity counts.
15. **Glossary + source register + metric/rule catalog + data lineage + approvals + contract tests** form the integrated control suite.
16. **PostgreSQL and Java 17** can jointly verify counts on a fixture, while production must independently verify execution, authority, and published outputs.
17. **Certified figures must be reproducible**, not merely displayed on an attractive dashboard.

**The most important governance question:** *"Whenever a report says data reaches 75%, can we point to 75% of which set, under which definition, verified by which authoritative source, at what point in time, and who approved that measurement?"* Only when answered with metadata, SQL/Java, source snapshots, and audit evidence can an organization compare data **completeness, validity, accuracy, consistency, uniqueness, and timeliness** responsibly, consistently, and sustainably.
