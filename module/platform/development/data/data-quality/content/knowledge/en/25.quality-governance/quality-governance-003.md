# Managing Critical Data Elements and Related Rules

## Lesson Objectives

Not every data field carries the same risk. A typo in a product description can be corrected in the next update cycle; however, an erroneous **payment amount, customer identifier, or access permission** can directly impact reconciliation, reporting, safety, and operational obligations. Therefore, **DATA_QUALITY** requires a governed **Critical Data Element (CDE) catalog** with owners, usage contracts, quality rules, measurement evidence, and a change lifecycle.

This lesson belongs to the **Quality Governance** chapter, covering **"Managing Critical Data Elements and Related Rules"**. The goal is not to build a column spreadsheet labeled "critical", but to turn the catalog into a **verifiable decision mechanism**: which elements matter, why, who is accountable, which rules apply, which denominators are valid, when to block, when to remediate, and how to prove a change will not break consumers.

Content stays aligned with the **DATA_QUALITY** module scope: evaluating **completeness, validity, accuracy, consistency, uniqueness, and timeliness**; practicing data profiling, rule and metric design, anomaly detection, defective-record handling, pipeline monitoring, and quality gates with **PostgreSQL and Java 17**.

After this lesson, learners can:

1. Define a **Critical Data Element (CDE)** as a **contracted business data concept**, not merely a physical column.
2. Establish **catalog inclusion criteria**, `P0/P1/P2` criticality tiers, approval, and retirement.
3. Record **owner, steward, authoritative source, grain, consumers, security classification, SLA, effective interval, and lineage**.
4. Link a CDE to multiple **rules across quality dimensions** with ID/version, applicability scope, predicates, denominators, severities, and actions.
5. Distinguish **critical elements**, **defect findings**, **alerts**, **approved exceptions**, and **data publication authorization**.
6. Control the **propose → review → approve → deploy → monitor → change → retire** lifecycle.
7. Reproduce an example with **4 CDEs, 6 rules, 2 windows, and 12 measurements** in PostgreSQL checking scope, denominators, policy, and hard gates.
8. Write Java 17 applying the same rules and reconciling decisions against SQL outputs.
9. Design testing, monitoring, runbooks, audit trails, approval authorities, and non-destructive defect handling.
10. Practice scenarios involving ownership disputes, missing ground truth, threshold changes, downstream impact, exceptions, waivers, and lifecycle transitions.

**Note:** Table names, versions, units, counts, timestamps, and thresholds in this lesson are **synthetic learning data**. "`P0/P1/P2`" is an illustrative tiering scheme, not a universal standard. Any rules deployed in production must be approved by owners and consumers under real contracts.

---

## 1. What Is a CDE and Why Does It Need a Governed Catalog?

A **Critical Data Element (CDE)** is a data element that plays a **critical role in a decision, business process, risk control, or reporting obligation**; errors in it can cause major consequences or require evidence-backed controls. What is "critical" is determined by the business and consumers—it **cannot be inferred solely from column names** or `NULL` rates.

Examples:

- **`payment.amount`**: payment amount; requires valid domain, currency unit, and reconciliation against an authoritative source.
- **`customer.customer_id`**: linking identifier; requires completeness, uniqueness, and consistent referential integrity.
- **`order.currency`**: order currency unit; must belong to valid codes matching transaction context.
- **`catalog.sku`**: product SKU identifier; requires uniqueness control within its namespace.

A single business concept such as **"customer identifier used for reconciliation"** may appear in multiple places:

| System | Physical Field Name | Meaning |
| --- | --- | --- |
| Order intake API | `customerId` | Customer identifier in the intake request. |
| Event stream | `buyer_id` | Alias normalized per producer contract. |
| Data warehouse | `dim_customer.customer_key` | Analytics join key, possibly a surrogate key. |
| Reconciliation table | `customer_external_ref` | Authoritative code from partner source. |

**Do not assume** these four fields represent the exact same CDE or are interchangeable. You need **versioned mappings, namespaces, effective times, cardinality, and sources of truth**. A data owner may recognize them as the same concept or split them into distinct CDEs if business requirements differ.

### 1.1. A CDE Catalog Is Not a Miniature Data Dictionary

| Data Dictionary / Schema Registry | CDE Catalog and Controls |
| --- | --- |
| Knows which fields/tables/types exist. | Knows **why a concept matters**, its scope, and which consumers depend on it. |
| Lists nullability, types, enums. | Captures **impact tier, owner, steward, SLA, business meaning, authoritative source**. |
| Describes producer schema versions. | Links **physical mappings and cross-system lineage**. |
| Can be auto-generated from metadata. | Requires **business sign-off**, evidence, and change governance. |
| Detects format errors. | Monitors **six quality dimensions**, unknowns/evidence, and quality gates. |
| Schema changes create technical versions. | Changing CDE semantics or rules requires **downstream impact approval**. |

The CDE registry and data catalog should **link together** via IDs/versions rather than creating two conflicting sources of truth. The CDE catalog provides the **accountability and control layer**, while the data dictionary provides technical structure.

### 1.2. What Is the Right Unit to Govern?

A CDE should have:

- **Stable CDE ID**: does not change when a column is renamed.
- **Business name and semantic definition**.
- **Business scope**: tenant, region, product, source, transaction type.
- **Business grain**: one payment, one customer master row, one order item, or one SKU in a namespace.
- **Authoritative source** and versioned **physical mappings**.
- **Data owner** deciding contracts, priorities, and risk acceptance.
- **Data steward** maintaining definitions, issue workflows, and evidence.
- **Consumer contracts**: who uses it, for what purpose, deadlines, and impact of defects.
- **Relevant DQ dimensions and rule IDs**.
- **Quality gate/alert ownership**, exception policy, and correction paths.
- **Security classification, retention, access control**, and auditing.
- **Lifecycle/effective dates**: candidate, approved, change-controlled, retired.
- **Evidence references**: decision records, policy versions, steward approvals.

**One element may have multiple physical mappings.** Never finalize a CDE solely by field name without checking grain and semantics: the name `amount` might mean gross amount, net amount, minor units, or currency-converted value.

## 2. A Principled Process for Selecting Critical Data

### 2.1. Five Prioritization Questions

Evaluate every CDE candidate along five dimensions:

1. **Consequence of error:** money, access permissions, mandatory reporting, safety, fraud, customer impact.
2. **Blast radius:** how many datasets, consumers, decisions, and products depend on it.
3. **Difficulty to detect/remediate:** is there an independent verification source; is backfill safe/idempotent?
4. **Usage deadline:** are there SLAs or non-deferrable decisions?
5. **Control gap:** what profiling/rules/manifests/ownership currently exist, and what is missing?

An internal scoring matrix can **prioritize investigation**, yet should not be treated as objective truth if weights are unapproved. A hard condition—such as an access code used in authorization—may mandate **`P0`** even if its total weighted score is moderate.

### 2.2. Illustrative `P0/P1/P2` Tiering

| Tier | Illustrative Meaning | Governance Consequence |
| --- | --- | --- |
| **`P0` – Critical** | Errors can cause financial loss, wrong permissions, material harm, or critical control breaches. | Mandatory owner, steward, strong evidence, hard quality gates, explicit on-call/correction paths. |
| **`P1` – High** | Significant impact on processes or consumers, with controlled handling paths. | Rules with clear numerator/denominator, review thresholds, tickets/SLAs, quarantine/partial publish contracts. |
| **`P2` – Standard controlled** | Important to a consumer/use case with generally lower consequence than P0/P1. | Monitored, assigned owner, approved defect limits; do not abandon data below paging thresholds. |

**Tiers belong to business context and use case, not data types.** A `boolean` "withdrawal allowed" can be `P0`; a decorative image `decimal` can be `P2`. If the same field serves two consumers with different meanings, maintain **per-contract criticality** or split registry entries by semantic scope.

### 2.3. When Should a CDE Proposal Be Rejected or Deferred?

Examples:

- **Exact semantics are unclear**; two teams define "customer" differently.
- No **business owner** accepts accountability.
- **Authoritative source** and verification method are undefined.
- **Grain**, population, or denominator cannot be identified.
- The catalog already has an equivalent CDE lacking a mapping, risking duplicate entries.
- No clear rationale explains why the field is critical to a process or consumer.
- The candidate holds sensitive data without a classification/access policy.

Rejection is not always necessary; leave it in **`CANDIDATE` / `NEEDS_EVIDENCE`**, assign an owner to resolve, and **never fabricate `APPROVED` status**.

## 3. Mandatory Metadata for a CDE

### 3.1. An Auditable Registry Record

| Group | Attributes | Control Question |
| --- | --- | --- |
| Identity | `cde_id`, display name, business definition, taxonomy | Which concept is this and how does it differ from others? |
| Scope | Domain, tenant/source/region, physical mappings, grain | Over which record set do rules execute? |
| Criticality | `criticality` and justification | What is the impact of error, and who decided the tier? |
| Accountability | owner, steward, producer, consumer, on-call | Who approves, handles defects, and receives fixes? |
| Authority | authoritative source, approved reference, evidence quality | How is truth determined? |
| Quality | Rule IDs, dimensions, thresholds, numerator/denominator | What is checked, and what counts as sufficient evidence? |
| Operations | SLA, lineage, gates, quarantine, reprocessing | Who is blocked and how is data repaired? |
| Security | privacy class, access roles, retention | Does it contain PII/secrets, and who may view evidence? |
| Version | CDE version, policy effective interval, change ticket | Which semantics/controls were effective at processing time? |
| Governance | status, approvals, exceptions, review cadence | Is the record approved and when is it next reviewed? |

**CDE definitions** and **rule definitions** are separate version streams. For instance, the business meaning of `ORDER_CURRENCY` can remain unchanged while the allowlist rule expands from VND/USD to include EUR. Changing a rule must not overwrite historical measurements from the old allowlist.

### 3.2. RACI: Separating Decision Authority from Execution

| Activity | Data Owner | Data Steward | Producer/Engineer | Consumer/QA |
| --- | --- | --- | --- | --- |
| Approve semantic definition, tier | **Accountable** | Consulted, prepares dossier | Consulted | Confirms impact |
| Create/maintain registry | Approves | **Responsible** | Supplies mappings | Reviews |
| Design rules and denominators | Approves business policy | **Responsible for business logic** | **Responsible for implementation** | Verifies acceptance |
| Testing and source profiling | Receives results | Verifies evidence | Builds/tests pipeline | QA, reviews samples |
| Incident/remediation | Prioritizes and decides risk | Coordinates/verifies | Repairs source/pipeline | Confirms corrected data |
| Change threshold/waiver | **Approves with rationale** | Assesses/records | Deploys with version | Agrees if contract impacted |
| Retire/merge CDE | **Approves** | Assesses lineage | Migration/backfill | Confirms zero active consumers |

**One person may wear multiple hats** in small organizations, yet accountabilities must still be logged separately. For high-risk cases, enforce **separation of duties**: the rule author should not be the sole approver loosening thresholds or granting critical exceptions.

### 3.3. Rule Ownership ≠ Pipeline Ownership

Suppose `R_CUST_FK` detects a `customer_id` that fails to join to customer master:

- **Data steward** owns the definition of "valid reference" and exception policy.
- **Master-data owner** owns the authoritative reference data and its effectiveness.
- **Producer engineer** is responsible for sending keys per contract.
- **Platform engineer** is responsible for join execution, watermarks, rule execution, and quarantine.
- **Consumer** confirms whether repaired data is fit for use.

When a rule fails, do not assume the CDE owner caused the bug. **Ownership coordinates remediation; it does not assign causal blame.**

## 4. Linking CDEs to Quality Dimensions and Rules

### 4.1. Six Quality Dimensions on the Catalog

| Dimension | CDE-Related Example | Proper Evidence | Pitfall |
| --- | --- | --- | --- |
| **Completeness** | Required `customer_id`, manifest expected/source. | Eligible records, required fields, expected IDs from authority. | Using received as expected, ignoring unarrived records. |
| **Validity** | `amount > 0` by transaction type; currency in allowlist. | Versioned domain policy, amount units, source type. | Regex-only checks ignoring semantics. |
| **Accuracy** | Payment amount matches settlement authority. | Authoritative ledger/document, as-of reconciliation. | Treating model scores/predictions as ground truth. |
| **Consistency** | `customer_id` references right namespace and effective period. | Reference snapshot, tenant scope, effective time. | Using current reference for historical events. |
| **Uniqueness** | SKU unique per catalog namespace and product grain. | Business keys, revision/tombstone, duplicate groups. | Treating every retry as a business duplicate. |
| **Timeliness** | CDE ready before consumer deadline. | Event/ingest/publish times, final watermark, SLA. | Late backfills erasing breach history. |

Not every CDE needs **the exact same six rules**. The catalog needs a **justified coverage matrix**: which dimensions are mandatory, not applicable, unverified, or controlled at dataset level. **Lacking a rule** on a dimension never implies quality `PASS`.

### 4.2. One CDE Can Have Multiple Rules at Different Grains

Example `CUSTOMER_ID`:

- `R_CUST_REQ`: record-level; fails when ID is missing on a row requiring an ID.
- `R_CUST_FK`: relationship-level; **eligible** only when an ID is present/normalized; fails when key is missing in master at right scope/as-of.
- `R_CUST_UNQ`: dataset-level; checks uniqueness within the defined namespace.
- `R_CUST_SLA`: pipeline/window-level; checks readiness deadline.
- `R_CUST_CORRECTION`: workflow-level; confirms all critical quarantines are resolved before publish.

These rules have **different denominators**. If `W2` has **500 records**, of which 3 lack `customer_id`:

- The required rule evaluates **500 eligible**, **3 fail**.
- The FK rule has **497 eligible**, **2 fail** among lookupable IDs, and **3 `NOT_APPLICABLE`** due to missing keys.
- Never assign those 3 keyless records as **`FK PASS`**, nor count them as **three independent orphan errors**.
- Never add `3 required fails + 2 FK fails` to claim unique affected records without record-level evidence proving the sets do not overlap.

### 4.3. Defining a Rule Contract Before Implementation

Every rule should record:

1. Stable `rule_id`, `rule_version`, and `cde_id`.
2. `dimension`, `severity/criticality`, control type.
3. `applicability`: source, tenant, transaction type, eligible grain.
4. `predicate` and normalization: e.g., `amount > 0` for settled payments.
5. `reference/as-of` and source authority, if using a lookup.
6. `denominator`: total population, eligible, expected source, delivered…
7. `numerator`: distinct failed logical units, not raw retries.
8. `UNKNOWN` / `NOT_APPLICABLE` semantics, never folded into `PASS`.
9. `threshold_pct`, `min_fail_count`, hard veto, and action.
10. `owner/steward`, SLA, notification, quarantine/retry/correction.
11. `effective_from/to`, approvals, reference and config versions.
12. `golden tests`, negative cases, mutation tests, and monitoring metrics.

**A critical rule (hard gate)** can block on **a single verified failure**; a **soft alert rule** may require **both an absolute count and a percentage** to curb noise. **Never use a soft alert threshold to auto-allow publishing bad records.**

## 5. Catalog and Rule Governance Lifecycle

### 5.1. From Proposal to Approval

*The diagram below shows the decision-authority flow; data state and rule state must be versioned separately.*

~~~mermaid
flowchart TD
    A["CDE candidate proposed"] --> B["Confirm semantic definition, scope and grain"]
    B --> C{"Owner, authority and consumers known?"}
    C -->|No| D["NEEDS_EVIDENCE: assign steward and follow-up"]
    D --> B
    C -->|Yes| E["Assess criticality, lineage, sensitivity and impact"]
    E --> F["Draft rule catalog, metric denominators and gates"]
    F --> G["Golden tests, data profiling and consumer review"]
    G --> H{"Business owner approves?"}
    H -->|No| I["REJECT / REVISE with rationale"]
    I --> B
    H -->|Yes| J["APPROVED with effective version and controls"]
    J --> K["Deploy with shadow/canary and monitored evidence"]
    K --> L{"Change or retirement requested?"}
    L -->|Change| M["Impact analysis and new version approval"]
    M --> F
    L -->|Retire| N["Verify no active critical consumer or migrate mappings"]
    N --> O["RETIRED with historical audit retained"]
~~~

**Never** promote a candidate to approved merely because a SQL rule runs. Approval must cover **business meaning**, scope, impact, owner, and control level. Similarly, a passing code test does not prove business fitness.

### 5.2. Minimum Lifecycle States

**CDE lifecycle**:

- `CANDIDATE`: proposed; not yet an official contract.
- `NEEDS_EVIDENCE`: missing owner/source/grain/consumer details.
- `APPROVED`: business meaning and ownership approved.
- `UNDER_REVIEW`: open change request or risk finding.
- `DEPRECATED`: preparing migration away from CDE/mapping; still monitoring consumers.
- `RETIRED`: not used for new operations; audit retained.

**Rule lifecycle**:

- `DRAFT`: logic lacks approval.
- `TESTED`: passed technical/golden tests; not yet production-approved.
- `APPROVED`: version effective within scope.
- `SHADOW`: evaluates without controlling official publication/alerts.
- `SUSPENDED`: rule has an issue; requires time-bounded replacement control/waiver.
- `RETIRED`: no longer evaluated going forward; history retained.

A `SUSPENDED` rule does not make its CDE auto-`PASS`; specify compensating controls and suspension end time.

### 5.3. Changes Require Versioning and Effective Time

Scenario: `R_ORDER_CCY:v1` triggers `REVIEW` when **≥10 bad records** and **≥2% eligible**, and someone wants to change it to **≥10 and ≥4%**.

Required steps:

1. Identify intent: reduce noise, shifting source distribution, or contract change?
2. Pin the **same input snapshot** and rule logic to compare v1/v2 outcomes.
3. Verify whether **genuinely bad records** are still quarantined.
4. Assess impact on all consumers, not just summary dashboards.
5. Obtain approvals from owner, steward, consumers, and relevant risk roles.
6. Create `rule_version=v2`, `effective_from`, and change ticket; **never edit historical v1**.
7. Run shadow/canary, checking FP/FN and publication conditions.
8. Roll back if v2 exceeds risk tolerance.
9. Track verified rule violations **separately from alert volume**.
10. Update the data catalog and runbooks.

In `W2`, `12/400 = 3%`. Under v1 (2% threshold) it returns **`REVIEW`**; under v2 (4% threshold) it shifts to **`WATCH`**, **yet the 12 bad records did not become valid**, and strict publication gates still require handling.

### 5.4. Waivers/Exceptions Are Governed Objects

A **time-bounded waiver** is not deleting a rule. Minimum record fields:

- CDE, rule, version, and affected keys/partitions.
- Business justification and why immediate remediation is impossible.
- Risk acceptance: authorized party, scope, and consequences.
- Evidence of consumer impact, source authority, and criticality.
- Effective start/end dates, expiration, and review triggers.
- **Compensating control**: manual reconciliation, quarantine, partial publish.
- Audit ID, approval signature, and status.
- Correction owner and deadline.
- Expiration monitoring to revert hard gates to default.

**Reject** permanent waivers, wildcards across all `P0`s, or self-approval by the rule author when separation of duties applies. **Never** delete failed records from baseline metrics: report gross violations, waived subset, and unwaived violations separately without rewriting quality history.

---

## 6. Running Case Study: Four CDEs, Six Rules, Two Windows

### 6.1. Approved Catalog of the Hypothetical System

| CDE ID | Concept | Tier | Data Owner | Steward | Consumers |
| --- | --- | --- | --- | --- | ---: |
| `PAYMENT_AMOUNT` | Settled transaction amount | **P0** | finance | payment-steward | 4 |
| `CUSTOMER_ID` | Customer ID used for linking | **P0** | customer-platform | identity-steward | 3 |
| `ORDER_CURRENCY` | Order currency code | **P1** | commerce | order-steward | 2 |
| `CATALOG_SKU` | Product SKU per namespace | **P2** | catalog | catalog-steward | 1 |

Consumer counts are **hypothetical catalog dependency counts**; they do **not** prove each consumer actually ingested bad data. Realized impact requires delivery/sink logs and consumer confirmation.

### 6.2. Approved Rules Table

| Rule | CDE | Dimension | Type | Threshold / Handling |
| --- | --- | --- | --- | --- |
| `R_AMT_POS` | `PAYMENT_AMOUNT` | Validity | **P0 hard** | Amount out of domain: **1 verified `FAIL` ⇒ `BLOCK`**. |
| `R_AMT_RECON` | `PAYMENT_AMOUNT` | Accuracy | **P0 hard** | Verified ledger reconciliation mismatch: **1 `FAIL` ⇒ `BLOCK`**. |
| `R_CUST_REQ` | `CUSTOMER_ID` | Completeness | **P0 hard** | Required ID missing: **1 `FAIL` ⇒ `BLOCK`**. |
| `R_CUST_FK` | `CUSTOMER_ID` | Consistency | **P0 hard** | FK missing/ineffective in authority: **1 `FAIL` ⇒ `BLOCK`**. |
| `R_ORDER_CCY` | `ORDER_CURRENCY` | Validity | **P1 soft** | **≥10 `FAIL` and ≥2% eligible ⇒ `REVIEW`**; below threshold stays `WATCH`. |
| `R_SKU_UNQ` | `CATALOG_SKU` | Uniqueness | **P2 soft** | **≥3 `FAIL` and ≥1% eligible ⇒ `REVIEW`**; below threshold stays `WATCH`. |

**Timeliness** is tracked via source manifests, pipeline windows, publish SLAs, and a flow-level rule (e.g., `R_PAYMENT_PUBLISH_SLA`); exercises ask to extend the catalog. Never claim six rules completely cover all six dimensions for every CDE.

**SKU uniqueness convention:** `fail_count` in `R_SKU_UNQ` is the **number of logical records belonging to duplicate groups**, not the count of duplicate key groups or extra copies. For example, four records across two duplicate groups equal **4 violated records**; the rule must preserve namespaces and record IDs for reproduction.

### 6.3. Two Data Windows

Window `W1` = **2026-12-09**, `W2` = **2026-12-10**; identical logical grain, identical rule versions, each window having a finalized source manifest.

| Window | Rule | Population | Eligible | FAIL | UNKNOWN | N/A | FAIL / Eligible |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| W1 | `R_AMT_POS` | 1,000 | 1,000 | 0 | 0 | 0 | 0.00% |
| W1 | `R_AMT_RECON` | 1,000 | 1,000 | 0 | 0 | 0 | 0.00% |
| W1 | `R_CUST_REQ` | 500 | 500 | 0 | 0 | 0 | 0.00% |
| W1 | `R_CUST_FK` | 500 | 500 | 0 | 0 | 0 | 0.00% |
| W1 | `R_ORDER_CCY` | 400 | 400 | 2 | 0 | 0 | **0.50%** |
| W1 | `R_SKU_UNQ` | 200 | 200 | 4 | 0 | 0 | **2.00%** |
| W2 | `R_AMT_POS` | 1,000 | 1,000 | **1** | 0 | 0 | **0.10%** |
| W2 | `R_AMT_RECON` | 1,000 | 1,000 | **2** | 0 | 0 | **0.20%** |
| W2 | `R_CUST_REQ` | 500 | 500 | **3** | 0 | 0 | **0.60%** |
| W2 | `R_CUST_FK` | 500 | **497** | **2** | 0 | **3** | **0.40%** |
| W2 | `R_ORDER_CCY` | 400 | 400 | **12** | 0 | 0 | **3.00%** |
| W2 | `R_SKU_UNQ` | 200 | 200 | **1** | 0 | 0 | **0.50%** |

**Denominator rule:** `population = eligible + unknown + not_applicable` within the **same rule/window**. `fail_count <= eligible`. For `R_CUST_FK/W2`, the three records lacking `customer_id` from the required rule are **`N/A` for FK** (no key to look up), making **2/497** the FK failure rate over evaluable records. **`UNKNOWN`** is for records lacking evidence while potentially in scope (unfinalized reference…), reported and handled separately, never merged into `PASS`.

### 6.4. Results to Reproduce

Rule-level outcome conventions:

- **`BLOCK`:** a `P0` hard rule has at least one verified `FAIL`.
- **`REVIEW`:** a soft rule meets or exceeds **both `min_count` and `trigger_pct`**.
- **`WATCH`:** verified `FAIL`s exist below alert thresholds; records still need handling.
- **`PASS`:** zero `FAIL`s, complete evidence, rule applicable.
- **`HOLD_EVIDENCE`:** missing manifest/version, broken invariant, or `UNKNOWN` requiring verification.
- **`NO_ELIGIBLE`:** zero eligible records, not 100% `PASS`.

| Window | `PAYMENT_AMOUNT` (2 rules) | `CUSTOMER_ID` (2 rules) | `ORDER_CURRENCY` | `CATALOG_SKU` |
| --- | --- | --- | --- | --- |
| **W1** | `PASS`, `PASS` | `PASS`, `PASS` | **`WATCH`** | **`REVIEW`** |
| **W2** | `BLOCK`, `BLOCK` | `BLOCK`, `BLOCK` | **`REVIEW`** | **`WATCH`** |

Total 12 rule evaluations: **4 `PASS`, 4 `BLOCK`, 2 `REVIEW`, 2 `WATCH`**.

**Strict gate per CDE/window** (an illustrative owner-approved policy):

| Window | `PAYMENT_AMOUNT` | `CUSTOMER_ID` | `ORDER_CURRENCY` | `CATALOG_SKU` |
| --- | --- | --- | --- | --- |
| **W1** | `PASS_FULL` | `PASS_FULL` | `HOLD_RECORD_QUARANTINE` | `HOLD_RECORD_QUARANTINE` |
| **W2** | `BLOCK_PUBLISH` | `BLOCK_PUBLISH` | `HOLD_RECORD_QUARANTINE` | `HOLD_RECORD_QUARANTINE` |

**Alert threshold differs from publish authorization:** `W1` currency has 2 fails/400 = 0.5%, below `REVIEW` for the soft rule; yet 2 records **still have invalid currency codes** and cannot auto-pass into "full quality" output under a strict gate. `W2` currency 12/400 = 3% triggers `REVIEW`. For `P0`, a single verified failure can `BLOCK` even at **1/1,000 = 0.1%**.

---

## 7. PostgreSQL: Building a CDE Registry with Metadata Checks

Examples use **PostgreSQL 14+**; all tables and views are **`TEMP`**, executed sequentially within **the same session**. Data solely illustrates linking catalog/rules/evidence.

### 7.1. CDE Registry Table

~~~sql
CREATE TEMP TABLE gov_cde (
    cde_id text PRIMARY KEY,
    display_name text NOT NULL,
    business_domain text NOT NULL,
    criticality text NOT NULL
        CHECK (criticality IN ('P0','P1','P2')),
    data_owner text NOT NULL CHECK (BTRIM(data_owner)<>''),
    data_steward text NOT NULL CHECK (BTRIM(data_steward)<>''),
    producer_dataset text NOT NULL,
    business_grain text NOT NULL,
    privacy_class text NOT NULL
        CHECK (privacy_class IN ('INTERNAL','CONFIDENTIAL')),
    lifecycle text NOT NULL CHECK (
        lifecycle IN (
            'CANDIDATE','NEEDS_EVIDENCE','APPROVED',
            'UNDER_REVIEW','DEPRECATED','RETIRED'
        )
    ),
    consumer_count integer NOT NULL CHECK (consumer_count >= 0),
    cde_version text NOT NULL,
    effective_from timestamptz NOT NULL
);

INSERT INTO gov_cde VALUES
    ('PAYMENT_AMOUNT','Payment Amount','finance',
     'P0','finance','payment-steward','payment_events',
     'one settled payment','CONFIDENTIAL',
     'APPROVED',4,'cde-v1',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('CUSTOMER_ID','Customer Identifier','identity',
     'P0','customer-platform','identity-steward','customer_events',
     'one customer-bearing event','CONFIDENTIAL',
     'APPROVED',3,'cde-v1',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('ORDER_CURRENCY','Order Currency Code','commerce',
     'P1','commerce','order-steward','order_events',
     'one order','INTERNAL',
     'APPROVED',2,'cde-v1',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('CATALOG_SKU','Product SKU Code','catalog',
     'P2','catalog','catalog-steward','catalog_items',
     'one SKU record in catalog namespace','INTERNAL',
     'APPROVED',1,'cde-v1',
     TIMESTAMPTZ '2026-12-01 00:00:00+07');
~~~

In production:

- IDs must be **independent of physical names**; renaming a field in a migration does not create a new business CDE if semantics are unchanged.
- `display_name` is a UI label, **not** a join key.
- Data classification must enforce **legal contracts and actual access controls**.
- Owner/steward map to active directory/identities; avoid retired group names.
- Physical mappings can be **many-to-many**, with schema versions and valid time.
- Consumer counts are secondary statistics; persist **explicit consumer lineage relations** rather than an unverifiable count alone.

### 7.2. The Registry's Own Quality Must Also Be Measured

~~~sql
SELECT
    cde_id,
    criticality,
    data_owner,
    data_steward,
    privacy_class,
    lifecycle,
    consumer_count,
    effective_from
FROM gov_cde
ORDER BY cde_id;

-- Registry test: approved P0 missing owner/steward
-- or having no recognized consumer dependency.
SELECT cde_id
FROM gov_cde
WHERE criticality='P0'
  AND lifecycle='APPROVED'
  AND (
      data_owner IS NULL
      OR BTRIM(data_owner)=''
      OR data_steward IS NULL
      OR BTRIM(data_steward)=''
      OR consumer_count=0
  );
~~~

The last check returns **0 rows** on the fixture. This **does not** mean "every `P0` CDE must have at least one consumer count" in every architecture; here it is a **hypothetical auxiliary registry rule** requiring enterprise agreement. A new CDE without consumers yet can remain in `CANDIDATE`.

## 8. PostgreSQL: Rule Catalog with Owner, Dimension, and Effectiveness

### 8.1. Creating the Rule Table with FK to CDE

~~~sql
CREATE TEMP TABLE gov_rules (
    rule_id text PRIMARY KEY,
    cde_id text NOT NULL REFERENCES gov_cde(cde_id),
    quality_dimension text NOT NULL CHECK (
        quality_dimension IN (
            'COMPLETENESS','VALIDITY','ACCURACY',
            'CONSISTENCY','UNIQUENESS','TIMELINESS'
        )
    ),
    rule_version text NOT NULL,
    hard_block boolean NOT NULL,
    min_fail_count integer NOT NULL CHECK (min_fail_count >= 1),
    trigger_pct numeric(7,4) NOT NULL
        CHECK (trigger_pct BETWEEN 0 AND 100),
    eligibility_definition text NOT NULL,
    rule_owner text NOT NULL CHECK (BTRIM(rule_owner)<>''),
    rule_state text NOT NULL CHECK (
        rule_state IN (
            'DRAFT','TESTED','APPROVED',
            'SHADOW','SUSPENDED','RETIRED'
        )
    ),
    effective_from timestamptz NOT NULL
);

INSERT INTO gov_rules VALUES
    ('R_AMT_POS','PAYMENT_AMOUNT','VALIDITY',
     'rule-v1',TRUE,1,0,
     'settled payments; verified amount domain',
     'finance','APPROVED',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('R_AMT_RECON','PAYMENT_AMOUNT','ACCURACY',
     'rule-v1',TRUE,1,0,
     'settled payments with authoritative ledger evidence',
     'finance','APPROVED',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('R_CUST_REQ','CUSTOMER_ID','COMPLETENESS',
     'rule-v1',TRUE,1,0,
     'customer-bearing events requiring ID',
     'customer-platform','APPROVED',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('R_CUST_FK','CUSTOMER_ID','CONSISTENCY',
     'rule-v1',TRUE,1,0,
     'events with nonblank ID and finalized master reference',
     'customer-platform','APPROVED',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('R_ORDER_CCY','ORDER_CURRENCY','VALIDITY',
     'rule-v1',FALSE,10,2,
     'orders requiring ISO-like approved business currency code',
     'commerce','APPROVED',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('R_SKU_UNQ','CATALOG_SKU','UNIQUENESS',
     'rule-v1',FALSE,3,1,
     'distinct SKU records in effective catalog namespace',
     'catalog','APPROVED',
     TIMESTAMPTZ '2026-12-01 00:00:00+07');
~~~

For `P0` **hard rules**, `trigger_pct=0` is solely a catalog placeholder; the evaluator must prioritize `hard_block` when `fail_count>=1`. Never use 0% to decide `REVIEW`.

Each `rule_id` in the fixture has only **one version**. Production should use a **composite key `(rule_id,rule_version)` and non-overlapping effective intervals**, plus a `rule_assignment` table specifying which version runs per CDE/scope/window. Never `UPDATE` the v1 row to write v2.

### 8.2. Coverage Matrix by CDE × Dimension

~~~sql
SELECT
    c.cde_id,
    c.criticality,
    r.quality_dimension,
    STRING_AGG(
        r.rule_id||':'||r.rule_version,
        ', ' ORDER BY r.rule_id
    ) AS approved_rules
FROM gov_cde c
JOIN gov_rules r ON r.cde_id=c.cde_id
WHERE c.lifecycle='APPROVED'
  AND r.rule_state='APPROVED'
GROUP BY c.cde_id,c.criticality,r.quality_dimension
ORDER BY c.cde_id,r.quality_dimension;
~~~

CDE `PAYMENT_AMOUNT` has two rules in Validity/Accuracy; `CUSTOMER_ID` has two in Completeness/Consistency; `ORDER_CURRENCY` has Validity; `CATALOG_SKU` has Uniqueness.

**Never interpret blank cells as `PASS`.** Use a dedicated checklist: `REQUIRED_CONTROLLED`, `NOT_APPLICABLE_APPROVED`, `PENDING_DESIGN`, `COVERED_BY_DATASET_CONTROL`; approvers must justify uncovered dimensions and review them periodically.

## 9. PostgreSQL: Windows, Manifests, and Evidence Versioning

### 9.1. Two Evaluation Windows

In this example, `W1` and `W2` are two 5-minute event-time windows on different days:

- **W1:** `[2026-12-09 09:00, 09:05)` in UTC+07; manifest finalized at 09:12; assessed at 09:15.
- **W2:** `[2026-12-10 09:00, 09:05)` in UTC+07; manifest finalized at 09:12; assessed at 09:15.

~~~sql
CREATE TEMP TABLE gov_windows (
    window_id text PRIMARY KEY,
    window_start timestamptz NOT NULL,
    window_end timestamptz NOT NULL,
    source_finalized_at timestamptz NOT NULL,
    assessment_as_of timestamptz NOT NULL,
    CHECK (window_start < window_end),
    CHECK (source_finalized_at >= window_end),
    CHECK (assessment_as_of >= window_end)
);

INSERT INTO gov_windows VALUES
    ('W1',
     TIMESTAMPTZ '2026-12-09 09:00:00+07',
     TIMESTAMPTZ '2026-12-09 09:05:00+07',
     TIMESTAMPTZ '2026-12-09 09:12:00+07',
     TIMESTAMPTZ '2026-12-09 09:15:00+07'),
    ('W2',
     TIMESTAMPTZ '2026-12-10 09:00:00+07',
     TIMESTAMPTZ '2026-12-10 09:05:00+07',
     TIMESTAMPTZ '2026-12-10 09:12:00+07',
     TIMESTAMPTZ '2026-12-10 09:15:00+07');
~~~

**Finalized does not mean `PASS`.** It only indicates the source has a scope-confirmation mechanism; if a final manifest is missing records, the source gap must be investigated. With stream watermarks, track allowed lateness, partition idleness, and independent source manifests rather than assuming a closed window means complete data.

### 9.2. Manifest by CDE × Window

~~~sql
CREATE TEMP TABLE gov_source_manifests (
    cde_id text NOT NULL REFERENCES gov_cde(cde_id),
    window_id text NOT NULL REFERENCES gov_windows(window_id),
    expected_count bigint NOT NULL CHECK (expected_count >= 0),
    finalized_at timestamptz NOT NULL,
    source_snapshot_id text NOT NULL,
    PRIMARY KEY (cde_id,window_id)
);

INSERT INTO gov_source_manifests VALUES
    ('PAYMENT_AMOUNT','W1',1000,
     TIMESTAMPTZ '2026-12-09 09:12:00+07','payment-W1-v1'),
    ('CUSTOMER_ID','W1',500,
     TIMESTAMPTZ '2026-12-09 09:12:00+07','customer-W1-v1'),
    ('ORDER_CURRENCY','W1',400,
     TIMESTAMPTZ '2026-12-09 09:12:00+07','order-W1-v1'),
    ('CATALOG_SKU','W1',200,
     TIMESTAMPTZ '2026-12-09 09:12:00+07','catalog-W1-v1'),
    ('PAYMENT_AMOUNT','W2',1000,
     TIMESTAMPTZ '2026-12-10 09:12:00+07','payment-W2-v1'),
    ('CUSTOMER_ID','W2',500,
     TIMESTAMPTZ '2026-12-10 09:12:00+07','customer-W2-v1'),
    ('ORDER_CURRENCY','W2',400,
     TIMESTAMPTZ '2026-12-10 09:12:00+07','order-W2-v1'),
    ('CATALOG_SKU','W2',200,
     TIMESTAMPTZ '2026-12-10 09:12:00+07','catalog-W2-v1');
~~~

This table simulates an **independent authoritative manifest**, rather than taking `expected_count` from the DQ results table itself. **`expected_count=0`** does not automatically mean error or `PASS`: you need a contract explaining empty windows, source status, and deadlines.

Since one CDE may span multiple datasets, production requires `source_system`, `tenant_id`, `partition_key`, `semantic_mapping_version`, `manifest_checksum`, source ID ranges, and snapshot/payload digests. The fixture contains one logical source scope per CDE/window, keeping the example key simple.

## 10. PostgreSQL: Loading Individual Rule Measurements

### 10.1. Measurement Table Preserving Full Population

~~~sql
CREATE TEMP TABLE gov_rule_measurements (
    rule_id text NOT NULL REFERENCES gov_rules(rule_id),
    window_id text NOT NULL REFERENCES gov_windows(window_id),
    population_count bigint NOT NULL CHECK (population_count >= 0),
    eligible_count bigint NOT NULL CHECK (eligible_count >= 0),
    failed_count bigint NOT NULL CHECK (failed_count >= 0),
    unknown_count bigint NOT NULL CHECK (unknown_count >= 0),
    not_applicable_count bigint NOT NULL
        CHECK (not_applicable_count >= 0),
    measured_at timestamptz NOT NULL,
    evidence_ref text NOT NULL,
    PRIMARY KEY (rule_id,window_id)
);

INSERT INTO gov_rule_measurements VALUES
    ('R_AMT_POS','W1',1000,1000,0,0,0,
     TIMESTAMPTZ '2026-12-09 09:15:00+07','evidence:amtpos-W1'),
    ('R_AMT_RECON','W1',1000,1000,0,0,0,
     TIMESTAMPTZ '2026-12-09 09:15:00+07','evidence:recon-W1'),
    ('R_CUST_REQ','W1',500,500,0,0,0,
     TIMESTAMPTZ '2026-12-09 09:15:00+07','evidence:required-W1'),
    ('R_CUST_FK','W1',500,500,0,0,0,
     TIMESTAMPTZ '2026-12-09 09:15:00+07','evidence:fk-W1'),
    ('R_ORDER_CCY','W1',400,400,2,0,0,
     TIMESTAMPTZ '2026-12-09 09:15:00+07','evidence:currency-W1'),
    ('R_SKU_UNQ','W1',200,200,4,0,0,
     TIMESTAMPTZ '2026-12-09 09:15:00+07','evidence:unique-W1'),

    ('R_AMT_POS','W2',1000,1000,1,0,0,
     TIMESTAMPTZ '2026-12-10 09:15:00+07','evidence:amtpos-W2'),
    ('R_AMT_RECON','W2',1000,1000,2,0,0,
     TIMESTAMPTZ '2026-12-10 09:15:00+07','evidence:recon-W2'),
    ('R_CUST_REQ','W2',500,500,3,0,0,
     TIMESTAMPTZ '2026-12-10 09:15:00+07','evidence:required-W2'),
    ('R_CUST_FK','W2',500,497,2,0,3,
     TIMESTAMPTZ '2026-12-10 09:15:00+07','evidence:fk-W2'),
    ('R_ORDER_CCY','W2',400,400,12,0,0,
     TIMESTAMPTZ '2026-12-10 09:15:00+07','evidence:currency-W2'),
    ('R_SKU_UNQ','W2',200,200,1,0,0,
     TIMESTAMPTZ '2026-12-10 09:15:00+07','evidence:unique-W2');
~~~

Understand clearly what is **not proven by the aggregate table alone**:

- `R_AMT_RECON` has 2 `FAIL`s representing mismatches against an independent authority. Never assume they are the same record as `R_AMT_POS`'s 1 `FAIL`, nor guaranteed to be distinct.
- `R_CUST_FK` has 3 `N/A` because "missing ID cannot be looked up for FK", **not 3 orphans**.
- `R_SKU_UNQ` has 4 records belonging to duplicate groups in `W1`; you cannot deduce the number of duplicate groups from this aggregate.
- `UNKNOWN` is 0 in the fixture; if a reference authority lags in production, produce `UNKNOWN`/`HOLD` rather than setting `FALSE` on lookups lacking evidence.
- `evidence_ref` is a **synthetic reference**, not a real document. Production must protect record-level evidence with ACLs, snapshots, and retained hashes.

### 10.2. Coverage Check: Which Rule/Window Pairs Are Missing?

Using an `INNER JOIN` directly on measurements allows an unexecuted rule to **vanish from the dashboard**, producing fake pass rates. Generate **expected combinations** from the active catalog first.

~~~sql
WITH expected AS (
    SELECT
        r.rule_id,r.cde_id,w.window_id
    FROM gov_rules r
    CROSS JOIN gov_windows w
    JOIN gov_cde c ON c.cde_id=r.cde_id
    WHERE r.rule_state='APPROVED'
      AND c.lifecycle='APPROVED'
      AND r.effective_from<=w.window_start
      AND c.effective_from<=w.window_start
)
SELECT
    e.rule_id,e.cde_id,e.window_id,
    CASE WHEN m.rule_id IS NULL
         THEN 'MISSING_MEASUREMENT' END AS measurement_issue,
    CASE WHEN src.cde_id IS NULL
         THEN 'MISSING_SOURCE_MANIFEST' END AS manifest_issue
FROM expected e
LEFT JOIN gov_rule_measurements m
  ON m.rule_id=e.rule_id
 AND m.window_id=e.window_id
LEFT JOIN gov_source_manifests src
  ON src.cde_id=e.cde_id
 AND src.window_id=e.window_id
WHERE m.rule_id IS NULL OR src.cde_id IS NULL
ORDER BY e.window_id,e.rule_id;
~~~

Fixture result: **0 missing rows**. Expect **6 rules × 2 windows = 12 assessments**, plus **4 CDEs × 2 windows = 8 manifests**. Production must expand expected pairs by **tenant/source partition** and **version policy**; generating expected pairs solely from received records keeps gaps hidden.

### 10.3. Checking Invariants, Timestamps, and Policies

~~~sql
CREATE TEMP VIEW gov_measurement_evidence AS
SELECT
    m.rule_id,
    m.window_id,
    r.cde_id,
    r.quality_dimension,
    r.rule_version,
    r.hard_block,
    r.min_fail_count,
    r.trigger_pct,
    r.rule_owner,
    r.rule_state,
    c.criticality,
    c.data_owner,
    c.data_steward,
    c.consumer_count,
    c.lifecycle AS cde_lifecycle,
    c.cde_version,
    w.window_start,
    w.window_end,
    w.assessment_as_of,
    src.expected_count,
    src.finalized_at,
    src.source_snapshot_id,
    m.population_count,
    m.eligible_count,
    m.failed_count,
    m.unknown_count,
    m.not_applicable_count,
    m.measured_at,
    m.evidence_ref,
    CASE
        WHEN r.rule_state<>'APPROVED'
          OR c.lifecycle<>'APPROVED'
            THEN 'HOLD_REGISTRY'
        WHEN r.effective_from>w.window_start
          OR c.effective_from>w.window_start
            THEN 'HOLD_VERSION'
        WHEN src.finalized_at>m.measured_at
          OR w.source_finalized_at>m.measured_at
          OR m.measured_at<w.window_end
          OR m.measured_at>w.assessment_as_of
            THEN 'HOLD_EVIDENCE_TIME'
        WHEN m.population_count<>src.expected_count
            THEN 'BLOCK_POPULATION_MISMATCH'
        WHEN m.eligible_count+m.unknown_count
                 +m.not_applicable_count<>m.population_count
          OR m.failed_count>m.eligible_count
            THEN 'BLOCK_COUNT_INVARIANT'
        ELSE 'EVALUABLE'
    END AS evidence_state
FROM gov_rule_measurements m
JOIN gov_rules r ON r.rule_id=m.rule_id
JOIN gov_cde c ON c.cde_id=r.cde_id
JOIN gov_windows w ON w.window_id=m.window_id
JOIN gov_source_manifests src
  ON src.cde_id=r.cde_id
 AND src.window_id=m.window_id;
~~~

Notes:

- `population_count` from the authoritative manifest and rule assessment must share the **exact same grain**. Where a source manifest has a count yet missing IDs, reconcile key sets/checksums, not counts alone.
- `eligible + unknown + not_applicable = population` is the contract **of this fixture**, where every source event maps to exactly one applicability/evidence bucket.
- `failed <= eligible` protects the numerator, though it does not prove every `FAIL` is a unique business ID; source profiling needs detailed evidence.
- `EVALUABLE` only states **measurements have sufficient evidence/valid version/timing**; it does **not** mean quality `PASS`.
- A measurement-level `BLOCK_*` must block publication even when the fail rate is unknown, never auto-setting it to 0.

~~~sql
SELECT
    window_id,rule_id,cde_id,
    expected_count,population_count,eligible_count,
    failed_count,unknown_count,not_applicable_count,
    evidence_state
FROM gov_measurement_evidence
ORDER BY window_id,rule_id;
~~~

Expected: all **12 rows are `EVALUABLE`**; `R_CUST_FK/W2` has `500 = 497 + 0 + 3`. Without complete manifests or finalized reference masters, production must never declare `EVALUABLE` merely because SQL ran.

## 11. PostgreSQL: Rule Decisions, Thresholds, and Publication Gates

### 11.1. Computing Rates Over `eligible` and Determining Outcomes

~~~sql
CREATE TEMP VIEW gov_rule_decisions AS
SELECT
    e.*,
    ROUND(
        100.0*e.failed_count
            /NULLIF(e.eligible_count,0),2
    ) AS failure_pct,
    CASE
        WHEN e.evidence_state<>'EVALUABLE'
            THEN 'HOLD_EVIDENCE'
        WHEN e.unknown_count>0
            THEN 'HOLD_EVIDENCE'
        WHEN e.eligible_count=0
            THEN 'NO_ELIGIBLE'
        WHEN e.failed_count=0
            THEN 'PASS'
        WHEN e.hard_block
            THEN 'BLOCK'
        WHEN e.failed_count>=e.min_fail_count
         AND e.failed_count::numeric*100
                >= e.eligible_count::numeric*e.trigger_pct
            THEN 'REVIEW'
        ELSE 'WATCH'
    END AS rule_outcome,
    CASE
        WHEN e.evidence_state<>'EVALUABLE'
            THEN e.evidence_state
        WHEN e.unknown_count>0
            THEN 'UNKNOWN_EVIDENCE_REQUIRES_REVIEW'
        WHEN e.eligible_count=0
            THEN 'NO_ELIGIBLE_POPULATION'
        WHEN e.failed_count=0
            THEN 'NO_CONFIRMED_FAILURE'
        WHEN e.hard_block
            THEN 'P0_HARD_RULE_VIOLATION'
        WHEN e.failed_count>=e.min_fail_count
         AND e.failed_count::numeric*100
                >= e.eligible_count::numeric*e.trigger_pct
            THEN 'SOFT_THRESHOLD_EXCEEDED'
        ELSE 'CONFIRMED_FAILURE_BELOW_ALERT_THRESHOLD'
    END AS decision_reason
FROM gov_measurement_evidence e;
~~~

**Condition ordering must not be arbitrarily reordered.**

- If count invariants fail or the source is unfinalized, return **`HOLD_EVIDENCE`** before checking fail rates.
- If `UNKNOWN > 0`, do not drop it from the population and declare overall `PASS`; apply a severity-based policy explicitly.
- If `eligible = 0`, fail rate is undefined and outcome is **`NO_ELIGIBLE`**, not 100% `PASS`.
- If `failed = 0` with complete evidence and `eligible > 0`, the rule **`PASS`es**.
- If a **hard rule** has even one `FAIL` ⇒ **`BLOCK`**, undiluted by a low percentage.
- A soft rule enters `REVIEW` only when **both** `min_fail_count` and `trigger_pct` are met, compared **unrounded**.
- A soft rule with `FAIL`s below threshold ⇒ **`WATCH`**, never silently ignored or discarded.

### 11.2. Inspecting the 12 Measurements

~~~sql
SELECT
    window_id,
    cde_id,
    criticality,
    rule_id,
    eligible_count,
    failed_count,
    unknown_count,
    not_applicable_count,
    failure_pct,
    rule_outcome,
    decision_reason,
    data_owner
FROM gov_rule_decisions
ORDER BY window_id,cde_id,rule_id;
~~~

Expected:

| Rule | W1 | W2 |
| --- | --- | --- |
| `R_AMT_POS` | **`PASS` (0/1000)** | **`BLOCK` (1/1000)** |
| `R_AMT_RECON` | **`PASS` (0/1000)** | **`BLOCK` (2/1000)** |
| `R_CUST_REQ` | **`PASS` (0/500)** | **`BLOCK` (3/500)** |
| `R_CUST_FK` | **`PASS` (0/500)** | **`BLOCK` (2/497)** |
| `R_ORDER_CCY` | **`WATCH` (2/400)** | **`REVIEW` (12/400)** |
| `R_SKU_UNQ` | **`REVIEW` (4/200)** | **`WATCH` (1/200)** |

One confirmed amount defect in `R_AMT_RECON` can trigger `BLOCK` even when the affected share is `2/1000 = 0.20%`. That reflects **business criticality + verified evidence**, not severity inferred from a percentage.

### 11.3. Aggregating to CDE/Window Without Duplicating Records

~~~sql
CREATE TEMP VIEW gov_cde_publication_gates AS
WITH per_cde AS (
    SELECT
        window_id,
        cde_id,
        criticality,
        data_owner,
        data_steward,
        consumer_count,
        COUNT(*) AS approved_rules_evaluated,
        SUM(failed_count) AS rule_failure_occurrences,
        COUNT(*) FILTER (WHERE rule_outcome='BLOCK')
            AS blocked_rules,
        COUNT(*) FILTER (WHERE rule_outcome='REVIEW')
            AS reviewed_rules,
        COUNT(*) FILTER (WHERE rule_outcome='WATCH')
            AS watched_rules,
        COUNT(*) FILTER (
            WHERE rule_outcome IN ('HOLD_EVIDENCE','NO_ELIGIBLE')
        ) AS evidence_hold_rules
    FROM gov_rule_decisions
    GROUP BY
        window_id,cde_id,criticality,data_owner,
        data_steward,consumer_count
)
SELECT
    p.*,
    CASE
        WHEN blocked_rules>0
            THEN 'BLOCK_PUBLISH'
        WHEN evidence_hold_rules>0
            THEN 'HOLD_EVIDENCE'
        WHEN reviewed_rules>0 OR watched_rules>0
            THEN 'HOLD_RECORD_QUARANTINE'
        ELSE 'PASS_FULL'
    END AS publication_gate
FROM per_cde p;

SELECT
    window_id,cde_id,criticality,
    approved_rules_evaluated,
    rule_failure_occurrences,
    blocked_rules,reviewed_rules,watched_rules,
    publication_gate
FROM gov_cde_publication_gates
ORDER BY window_id,cde_id;
~~~

**Never** call `rule_failure_occurrences` the count of **unique affected records**. Two rules on the same CDE can both fail on one event. Counting distinct affected keys requires record-level evidence keyed by `(source,tenant,logical_event_id,rule_version)` with proper union/deduplication, not `SUM(failed_count)`.

Strict gate results:

| CDE | W1 Gate | W2 Gate |
| --- | --- | --- |
| `PAYMENT_AMOUNT` | **`PASS_FULL`** | **`BLOCK_PUBLISH`** |
| `CUSTOMER_ID` | **`PASS_FULL`** | **`BLOCK_PUBLISH`** |
| `ORDER_CURRENCY` | **`HOLD_RECORD_QUARANTINE`** | **`HOLD_RECORD_QUARANTINE`** |
| `CATALOG_SKU` | **`HOLD_RECORD_QUARANTINE`** | **`HOLD_RECORD_QUARANTINE`** |

**Meaning of `HOLD_RECORD_QUARANTINE`:** a hypothetical policy **disallowing full dataset publication** until bad records are repaired/quarantined and consumers accept the remaining subset. It does **not** mean all 400 orders must be deleted or held indefinitely. To enable `PASS_PARTIAL`, define clear rules for excluded key sets, post-exclusion completeness, consumer contracts, and correction/replay.

### 11.4. Comparing Outcome Counts Across Windows

~~~sql
SELECT
    window_id,rule_outcome,
    COUNT(*) AS rule_evaluations
FROM gov_rule_decisions
GROUP BY window_id,rule_outcome
ORDER BY window_id,rule_outcome;

-- Verify conservation of evaluation count in fixture:
SELECT
    COUNT(*) AS assessments,
    COUNT(DISTINCT rule_id) AS catalog_rules,
    COUNT(DISTINCT cde_id) AS catalog_cdes
FROM gov_rule_decisions;
~~~

- W1: **4 `PASS`, 1 `REVIEW`, 1 `WATCH`**.
- W2: **4 `BLOCK`, 1 `REVIEW`, 1 `WATCH`**.
- Overall: **12 assessments, 6 rules, 4 CDEs**.

Do not add the 12 assessment rows into "12 business records": each assessment is **one rule over one window**, with its own population and eligibility. When comparing periods, hold policy versions and denominators constant so policy edits are not mistaken for real data shifts.

## 12. Separating Defect Detection, Alerting, and Publication Decisions

### 12.1. Five Governance Data Layers

| Layer | Example | Storage |
| --- | --- | --- |
| **Registry** | `CUSTOMER_ID` `P0` owned by `customer-platform`. | CDE semantic version, owner/steward, source mappings. |
| **Rule configuration** | `R_CUST_FK:v1` checks orphans over eligible IDs. | Rule version, eligibility, threshold, tests/approvals. |
| **Evidence** | W2: 497 eligible, 2 orphans, 3 `N/A`. | Immutable measures + source/reference snapshots. |
| **Decision** | `BLOCK`, reason `P0_HARD_RULE_VIOLATION`. | Derived with effective policy version; never overwritten. |
| **Response** | Incident, quarantine, correction, and consumer ACK. | Audit log with owner, SLA, status, revision. |

Maintain **lineage** from every decision back to its exact evidence and rule version. If a rule threshold changes and runs in shadow v2, create a **new decision version** rather than overwriting v1 evidence.

### 12.2. Why Alert Severity and Publication Gates Differ

Suppose `P1` `ORDER_CURRENCY` in `W1` fails **2/400 = 0.5%**:

- The soft alert rule only enters **`WATCH`** (below the 10-record and 2% review threshold).
- The measurement table and incident trail must still record the 2 failed records.
- If a consumer requires **valid currency codes** on every exported row, those two records must be repaired or quarantined.
- If the owner permits publishing valid subsets, use a **partial publish manifest** and disclose excluded IDs.
- Never use `WATCH` to mark all 400 records as `PASS`.

Conversely, `PAYMENT_AMOUNT` `W2` needs just 1 out-of-domain record to trigger a hard `BLOCK` due to **high business risk weight**, not high failure volume.

### 12.3. Unexecuted Rules Cannot Become `PASS`

If `R_CUST_FK` fails to run because the reference service timed out:

- The 3 `N/A` records due to missing `customer_id` (already known) can still be identified.
- However, the remaining 497 records **lack evidence for FK classification**.
- They must be **`UNKNOWN`/`NOT_EVALUATED`**, not `FK PASS`.
- The quality gate should return **`HOLD_EVIDENCE`** or `BLOCK` per policy, never releasing based on "zero `FAIL`s".
- Incidents must distinguish **`DATA_QUALITY_FAILURE`** from **`DQ_CONTROL_EXECUTION_FAILURE`**.

Never default `failed_count = 0` when a job times out; doing so fabricates quality assurance and destroys monitoring integrity.

## 13. SQL: Testing a Threshold Change Without Overwriting Official Results

Suppose the owner proposes `R_ORDER_CCY:v2` loosening the percentage threshold from **2% to 4%**, keeping `min_fail_count=10`. On the **same W1/W2 measurements**:

~~~sql
WITH original AS (
    SELECT
        window_id,rule_id,
        eligible_count,failed_count,
        rule_outcome AS official_v1_outcome
    FROM gov_rule_decisions
    WHERE rule_id='R_ORDER_CCY'
),
shadow AS (
    SELECT
        *,
        CASE
            WHEN failed_count=0 THEN 'PASS'
            WHEN failed_count>=10
             AND eligible_count>0
             AND failed_count::numeric*100
                    >= eligible_count::numeric*4
                THEN 'REVIEW'
            ELSE 'WATCH'
        END AS shadow_v2_outcome
    FROM original
)
SELECT
    window_id,rule_id,eligible_count,failed_count,
    official_v1_outcome,shadow_v2_outcome
FROM shadow
ORDER BY window_id;
~~~

| Window | FAIL/Eligible | Official v1 | Shadow v2 |
| --- | --- | --- | --- |
| W1 | 2/400 = 0.50% | `WATCH` | `WATCH` |
| W2 | 12/400 = 3.00% | **`REVIEW`** | **`WATCH`** |

**Correct conclusion:** v2 **lowers notification severity** in `W2` without **reducing failed records**. Strict holds on affected records **do not automatically vanish**.

Checks required before approving v2:

- Why loosen the threshold, and which consumers might lose a signal?
- Was false-positive adjudication done, or is it merely alert fatigue?
- Did error and base rates shift due to source/tenant mix?
- Are below-threshold records audited so severe defects are not missed?
- Was the threshold evaluated over multiple windows, holdout data, and unknown coverage?
- Are `effective_from`, approvals, change request, rollback, and monitoring ready?
- For `P0`-linked rules, can soft alerts be loosened while keeping the hard veto?
- How are snapshot/reference/test evidence stored and signed?

**Never edit `gov_rules` v1 in place** in this lesson to simulate v2; use a separate shadow query. Production needs a **multi-version registry** and an assignment table binding effective versions by date/scope.

## 14. Java 17: Same Policy, Same Inputs, Same Decisions

The example below uses Java 17 and the standard library to replicate the exact **4 CDEs, 6 rules, 2 windows, 12 measurements** from SQL. It illustrates **typed registry → rule evaluation → per-CDE publication gate**. It **does not connect to PostgreSQL** and **does not verify the business truth of source evidence**; that remains the responsibility of owners, manifests, reference authorities, and audits.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

public class GovernedCriticalDataElements {

    enum Tier { P0, P1, P2 }

    enum Dimension {
        COMPLETENESS, VALIDITY, ACCURACY,
        CONSISTENCY, UNIQUENESS, TIMELINESS
    }

    enum Outcome {
        PASS, WATCH, REVIEW, BLOCK,
        HOLD_EVIDENCE, NO_ELIGIBLE
    }

    enum Gate {
        PASS_FULL, HOLD_RECORD_QUARANTINE,
        HOLD_EVIDENCE, BLOCK_PUBLISH
    }

    record Cde(
        String id, Tier tier,
        String owner, String steward,
        int consumerCount, String lifecycle
    ) {}

    record Rule(
        String id, String cdeId,
        Dimension dimension, boolean hardBlock,
        int minFailCount, BigDecimal triggerPct,
        String ruleVersion, String state
    ) {}

    record Window(
        String id, Instant start,
        Instant end, Instant finalizedAt
    ) {}

    record Measure(
        String ruleId, String windowId,
        long population, long eligible,
        long failed, long unknown,
        long notApplicable,
        Instant measuredAt
    ) {}

    static void require(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    static Map<String,Cde> cdes() {
        return Map.of(
            "PAYMENT_AMOUNT",
            new Cde(
                "PAYMENT_AMOUNT",Tier.P0,
                "finance","payment-steward",4,"APPROVED"
            ),
            "CUSTOMER_ID",
            new Cde(
                "CUSTOMER_ID",Tier.P0,
                "customer-platform","identity-steward",
                3,"APPROVED"
            ),
            "ORDER_CURRENCY",
            new Cde(
                "ORDER_CURRENCY",Tier.P1,
                "commerce","order-steward",2,"APPROVED"
            ),
            "CATALOG_SKU",
            new Cde(
                "CATALOG_SKU",Tier.P2,
                "catalog","catalog-steward",1,"APPROVED"
            )
        );
    }

    static List<Rule> catalog() {
        return List.of(
            new Rule(
                "R_AMT_POS","PAYMENT_AMOUNT",
                Dimension.VALIDITY,true,1,
                BigDecimal.ZERO,"rule-v1","APPROVED"
            ),
            new Rule(
                "R_AMT_RECON","PAYMENT_AMOUNT",
                Dimension.ACCURACY,true,1,
                BigDecimal.ZERO,"rule-v1","APPROVED"
            ),
            new Rule(
                "R_CUST_REQ","CUSTOMER_ID",
                Dimension.COMPLETENESS,true,1,
                BigDecimal.ZERO,"rule-v1","APPROVED"
            ),
            new Rule(
                "R_CUST_FK","CUSTOMER_ID",
                Dimension.CONSISTENCY,true,1,
                BigDecimal.ZERO,"rule-v1","APPROVED"
            ),
            new Rule(
                "R_ORDER_CCY","ORDER_CURRENCY",
                Dimension.VALIDITY,false,10,
                new BigDecimal("2"),"rule-v1","APPROVED"
            ),
            new Rule(
                "R_SKU_UNQ","CATALOG_SKU",
                Dimension.UNIQUENESS,false,3,
                new BigDecimal("1"),"rule-v1","APPROVED"
            )
        );
    }

    static Map<String,Window> windows() {
        return Map.of(
            "W1",
            new Window(
                "W1",
                Instant.parse("2026-12-09T02:00:00Z"),
                Instant.parse("2026-12-09T02:05:00Z"),
                Instant.parse("2026-12-09T02:12:00Z")
            ),
            "W2",
            new Window(
                "W2",
                Instant.parse("2026-12-10T02:00:00Z"),
                Instant.parse("2026-12-10T02:05:00Z"),
                Instant.parse("2026-12-10T02:12:00Z")
            )
        );
    }

    static Measure m(
        String ruleId, String windowId,
        long population, long eligible,
        long failed, long unknown,
        long notApplicable
    ) {
        String day = windowId.equals("W1")
            ? "2026-12-09" : "2026-12-10";
        return new Measure(
            ruleId,windowId,population,eligible,
            failed,unknown,notApplicable,
            Instant.parse(day + "T02:15:00Z")
        );
    }

    static List<Measure> measurements() {
        return List.of(
            m("R_AMT_POS","W1",1000,1000,0,0,0),
            m("R_AMT_RECON","W1",1000,1000,0,0,0),
            m("R_CUST_REQ","W1",500,500,0,0,0),
            m("R_CUST_FK","W1",500,500,0,0,0),
            m("R_ORDER_CCY","W1",400,400,2,0,0),
            m("R_SKU_UNQ","W1",200,200,4,0,0),

            m("R_AMT_POS","W2",1000,1000,1,0,0),
            m("R_AMT_RECON","W2",1000,1000,2,0,0),
            m("R_CUST_REQ","W2",500,500,3,0,0),
            m("R_CUST_FK","W2",500,497,2,0,3),
            m("R_ORDER_CCY","W2",400,400,12,0,0),
            m("R_SKU_UNQ","W2",200,200,1,0,0)
        );
    }

    static Map<String,Long> sourceManifestCounts() {
        // CDE + window -> expected logical records.
        return Map.of(
            "PAYMENT_AMOUNT|W1",1000L,
            "CUSTOMER_ID|W1",500L,
            "ORDER_CURRENCY|W1",400L,
            "CATALOG_SKU|W1",200L,
            "PAYMENT_AMOUNT|W2",1000L,
            "CUSTOMER_ID|W2",500L,
            "ORDER_CURRENCY|W2",400L,
            "CATALOG_SKU|W2",200L
        );
    }

    static Outcome evaluate(
        Measure x, Rule r, Cde c,
        Window w, Long expectedSourcePopulation
    ) {
        if (x == null || r == null || c == null
                || w == null || expectedSourcePopulation == null
                || !"APPROVED".equals(r.state())
                || !"APPROVED".equals(c.lifecycle())
                || !r.cdeId().equals(c.id())
                || !r.id().equals(x.ruleId())
                || !w.id().equals(x.windowId())) {
            return Outcome.HOLD_EVIDENCE;
        }

        if (x.population() < 0
                || x.eligible() < 0
                || x.failed() < 0
                || x.unknown() < 0
                || x.notApplicable() < 0
                || x.population() != expectedSourcePopulation
                || x.failed() > x.eligible()
                // Use subtraction to avoid long addition overflow.
                || x.eligible() > x.population()
                || x.unknown() > x.population()-x.eligible()
                || x.notApplicable()
                     != x.population()-x.eligible()-x.unknown()
                || x.measuredAt().isBefore(w.finalizedAt())
                || x.measuredAt().isBefore(w.end())) {
            return Outcome.HOLD_EVIDENCE;
        }

        if (x.unknown() > 0) return Outcome.HOLD_EVIDENCE;
        if (x.eligible() == 0) return Outcome.NO_ELIGIBLE;
        if (x.failed() == 0) return Outcome.PASS;
        if (r.hardBlock()) return Outcome.BLOCK;

        boolean countExceeded =
            x.failed() >= r.minFailCount();

        // Compare unrounded to avoid SQL integer division differences.
        boolean ratioExceeded =
            BigDecimal.valueOf(x.failed())
                .multiply(BigDecimal.valueOf(100))
                .compareTo(
                    BigDecimal.valueOf(x.eligible())
                        .multiply(r.triggerPct())
                ) >= 0;

        return countExceeded && ratioExceeded
            ? Outcome.REVIEW : Outcome.WATCH;
    }

    static Gate publicationGate(List<Outcome> outcomes) {
        if (outcomes.isEmpty())
            return Gate.HOLD_EVIDENCE;

        if (outcomes.contains(Outcome.BLOCK))
            return Gate.BLOCK_PUBLISH;

        if (outcomes.contains(Outcome.HOLD_EVIDENCE)
                || outcomes.contains(Outcome.NO_ELIGIBLE))
            return Gate.HOLD_EVIDENCE;

        if (outcomes.contains(Outcome.REVIEW)
                || outcomes.contains(Outcome.WATCH))
            return Gate.HOLD_RECORD_QUARANTINE;

        return Gate.PASS_FULL;
    }

    static String rate(Measure x) {
        if (x.eligible() == 0) return "N/A";
        return String.format(
            Locale.ROOT,"%.2f%%",
            100.0*x.failed()/x.eligible()
        );
    }

    public static void main(String[] args) {
        Map<String,Cde> cdeMap = cdes();
        Map<String,Window> windowMap = windows();
        Map<String,Long> expectedPopulations =
            sourceManifestCounts();

        Map<String,Rule> ruleMap = new HashMap<>();
        for (Rule r : catalog()) {
            require(
                ruleMap.putIfAbsent(r.id(),r)==null,
                "DUPLICATE_RULE_ID"
            );
            require(
                cdeMap.containsKey(r.cdeId()),
                "UNKNOWN_CDE_" + r.id()
            );
        }

        List<Measure> rows = measurements();
        require(cdeMap.size()==4,"EXPECTED_4_CDES");
        require(ruleMap.size()==6,"EXPECTED_6_RULES");
        require(rows.size()==12,"EXPECTED_12_MEASUREMENTS");
        require(
            expectedPopulations.size()==8,
            "EXPECTED_8_MANIFEST_PAIRS"
        );

        List<Outcome> expectedOutcomes = List.of(
            Outcome.PASS,
            Outcome.PASS,
            Outcome.PASS,
            Outcome.PASS,
            Outcome.WATCH,
            Outcome.REVIEW,

            Outcome.BLOCK,
            Outcome.BLOCK,
            Outcome.BLOCK,
            Outcome.BLOCK,
            Outcome.REVIEW,
            Outcome.WATCH
        );

        Map<String,List<Outcome>> byCdeWindow =
            new HashMap<>();
        Map<Outcome,Integer> outcomeCounts =
            new EnumMap<>(Outcome.class);

        for (int i=0;i<rows.size();i++) {
            Measure x = rows.get(i);
            Rule r = ruleMap.get(x.ruleId());
            Cde c = cdeMap.get(r.cdeId());
            Window w = windowMap.get(x.windowId());
            String key = c.id() + "|" + x.windowId();

            Outcome actual = evaluate(
                x,r,c,w,expectedPopulations.get(key)
            );
            require(
                actual==expectedOutcomes.get(i),
                "WRONG_OUTCOME_" + x.ruleId()
                    + "_" + x.windowId()
            );

            byCdeWindow
                .computeIfAbsent(key,k->new ArrayList<>())
                .add(actual);
            outcomeCounts.merge(actual,1,Integer::sum);

            System.out.printf(
                "%s/%s cde=%s failed=%d eligible=%d "
                + "rate=%s outcome=%s%n",
                x.windowId(),r.id(),c.id(),
                x.failed(),x.eligible(),rate(x),actual
            );
        }

        require(
            outcomeCounts.getOrDefault(Outcome.PASS,0)==4,
            "PASS_TOTAL"
        );
        require(
            outcomeCounts.getOrDefault(Outcome.BLOCK,0)==4,
            "BLOCK_TOTAL"
        );
        require(
            outcomeCounts.getOrDefault(Outcome.REVIEW,0)==2,
            "REVIEW_TOTAL"
        );
        require(
            outcomeCounts.getOrDefault(Outcome.WATCH,0)==2,
            "WATCH_TOTAL"
        );
        require(byCdeWindow.size()==8,"GATE_SCOPE_SIZE");

        Map<String,Gate> expectedGates = Map.of(
            "PAYMENT_AMOUNT|W1",Gate.PASS_FULL,
            "CUSTOMER_ID|W1",Gate.PASS_FULL,
            "ORDER_CURRENCY|W1",Gate.HOLD_RECORD_QUARANTINE,
            "CATALOG_SKU|W1",Gate.HOLD_RECORD_QUARANTINE,
            "PAYMENT_AMOUNT|W2",Gate.BLOCK_PUBLISH,
            "CUSTOMER_ID|W2",Gate.BLOCK_PUBLISH,
            "ORDER_CURRENCY|W2",Gate.HOLD_RECORD_QUARANTINE,
            "CATALOG_SKU|W2",Gate.HOLD_RECORD_QUARANTINE
        );

        for (Map.Entry<String,Gate> entry :
                expectedGates.entrySet()) {
            Gate actual = publicationGate(
                byCdeWindow.get(entry.getKey())
            );
            require(
                actual==entry.getValue(),
                "WRONG_GATE_" + entry.getKey()
            );
            System.out.println(
                "GATE " + entry.getKey() + " = " + actual
            );
        }

        // Shadow changes threshold from 2% to 4%,
        // without erasing FAIL=12 or changing official source gate.
        Rule r1 = ruleMap.get("R_ORDER_CCY");
        Rule proposedV2 = new Rule(
            r1.id(),r1.cdeId(),r1.dimension(),
            false,10,new BigDecimal("4"),
            "rule-v2","APPROVED"
        );
        Measure orderW2 = rows.get(10);
        Outcome shadow = evaluate(
            orderW2,proposedV2,
            cdeMap.get("ORDER_CURRENCY"),
            windowMap.get("W2"),
            expectedPopulations.get("ORDER_CURRENCY|W2")
        );
        require(shadow==Outcome.WATCH,"SHADOW_V2_MISMATCH");

        // Missing source/reference evidence does not turn into PASS.
        Measure withUnknown = m(
            "R_ORDER_CCY","W1",
            400,399,2,1,0
        );
        require(
            evaluate(
                withUnknown,r1,
                cdeMap.get("ORDER_CURRENCY"),
                windowMap.get("W1"),
                expectedPopulations.get("ORDER_CURRENCY|W1")
            )==Outcome.HOLD_EVIDENCE,
            "UNKNOWN_MUST_HOLD"
        );

        // Zero eligible => not 100% PASS.
        Measure noEligible = m(
            "R_ORDER_CCY","W1",
            400,0,0,0,400
        );
        require(
            evaluate(
                noEligible,r1,
                cdeMap.get("ORDER_CURRENCY"),
                windowMap.get("W1"),
                expectedPopulations.get("ORDER_CURRENCY|W1")
            )==Outcome.NO_ELIGIBLE,
            "NO_ELIGIBLE_IS_NOT_PASS"
        );

        System.out.println(
            "CDE_REGISTRY_RULE_AND_GATE_CHECKS_PASS"
        );
    }
}
~~~

### 14.1. Interpreting the Output Correctly

Expected Java results:

- `R_AMT_POS` and `R_AMT_RECON` W1 `PASS`; W2 **`BLOCK` at 1/1000** and **`BLOCK` at 2/1000** respectively.
- `R_CUST_REQ` W2 `BLOCK` 3/500; `R_CUST_FK` W2 `BLOCK` **2/497**, with three keyless records **`N/A`** for FK.
- `R_ORDER_CCY` W1 `WATCH` 2/400 = 0.50%, W2 `REVIEW` 12/400 = 3.00%.
- `R_SKU_UNQ` W1 `REVIEW` 4/200 = 2%, W2 `WATCH` 1/200 = 0.50%.
- Totals: **`PASS` 4 / `BLOCK` 4 / `REVIEW` 2 / `WATCH` 2**, with all eight publication gates matching SQL.
- In the shadow test, `W2` `R_ORDER_CCY` moves from **`REVIEW` v1 → `WATCH` v2** when raising threshold 2%→4%, while **12 `FAIL`s remain**.
- A measurement with `unknown_count=1` and one with `eligible_count=0` must never default to `PASS`.

**Java limitations:** Does not read real source manifests, check semantic mappings, verify reviewer/ledger authority, or manage rule effective intervals, transactional writes, or correction receipts. The example simulates structures and logic and **does not replace the CDE and rule approval workflow**. Production should separate `Policy Registry`, `Evidence Store`, `Decision Engine`, `Incident/Exception Workflow`, and `Publishing Control`.

### 14.2. Comparing SQL and Java with Decimals or `NULL`

SQL uses `numeric` and `NULLIF`; Java uses `BigDecimal` for threshold comparisons. Never:

- Use `(failed/eligible)*100` with integer division.
- Use pre-rounded `ROUND(...,2)` percentages in predicates.
- Reorder `UNKNOWN` and `failed_count=0` checks.
- Treat `null` from a reference lookup as `false` or `PASS`.
- Assume Java `trim()` and SQL `BTRIM` share identical Unicode semantics.
- Skip verifying owner/rule versions in the evaluation window.
- Use offset-less local timestamps when checking effectiveness.

A strong test suite includes **boundary golden cases**, running both SQL and Java on the exact same snapshot version and comparing every outcome and evidence reason. **Never** compare only the total of 12 outcomes because errors can cancel out.

## 15. Governing Exceptions, Remediation, and Publication Authority

### 15.1. Exceptions Can Be Valid, Yet Require Evidence

Common scenarios:

- **Source schema migration underway**; requires a formal migration window.
- **Reference master update delayed**; new keys have not arrived in the snapshot.
- **Promotional price** valid per contract, yet flagged falsely by a legacy rule.
- **One partition arrived late**, with consumer deadline adjusted by agreement.
- **Catalog SKU duplicate** across two product variants with distinct namespaces.
- **Test-tenant records** outside production rule scope.

Classify each case as **rule exception**, **data correction**, **policy clarification**, or **out-of-scope record**. Never label every false alert an exception; you may need to **fix the rule and run regressions**. Never label an evidence-lacking `P0` record `GOOD` just to meet a deadline.

### 15.2. Practice: A Waiver Table Must Not Auto-Apply to Gates

~~~sql
CREATE TEMP TABLE gov_waiver_requests (
    waiver_id text PRIMARY KEY,
    cde_id text NOT NULL REFERENCES gov_cde(cde_id),
    rule_id text NOT NULL REFERENCES gov_rules(rule_id),
    window_id text NOT NULL REFERENCES gov_windows(window_id),
    affected_key_count bigint NOT NULL
        CHECK (affected_key_count >= 0),
    requested_by text NOT NULL,
    reason text NOT NULL,
    request_state text NOT NULL
        CHECK (request_state IN (
            'PENDING','APPROVED','REJECTED','EXPIRED'
        )),
    approved_by text,
    valid_until timestamptz,
    compensating_control text
);

INSERT INTO gov_waiver_requests VALUES (
    'WAIVER-ORDER-001',
    'ORDER_CURRENCY','R_ORDER_CCY','W1',2,
    'commerce-oncall',
    'Review currency-code exception before partial publish',
    'PENDING',NULL,NULL,NULL
);

SELECT
    w.waiver_id,w.cde_id,w.rule_id,w.window_id,
    w.affected_key_count,w.request_state,
    w.approved_by,w.valid_until,
    d.rule_outcome
FROM gov_waiver_requests w
JOIN gov_rule_decisions d
  ON d.rule_id=w.rule_id
 AND d.window_id=w.window_id;
~~~

Result: `WAIVER-ORDER-001` is still **`PENDING`**, and `R_ORDER_CCY/W1` remains **`WATCH`**; the strict gate in `gov_cde_publication_gates` **does not change**. Having a "waiver request" does not authorize publishing.

**Production preflight checks must also verify:** `waiver.cde_id == rule.cde_id`, distinct affected IDs, approvals/permissions, validity interval, compensating controls, consumer ACK, and effective scope. The fixture does not use waivers to shrink `fail_count` or alter publication gates. When a waiver is approved, issue a **separately versioned/audited publish decision** without modifying original measurements.

### 15.3. Can a `P0` Have an Exception?

There is no single answer; it depends on law, contracts, and risk appetite:

- Some controls are **strictly non-waivable**, such as certain access violations or safety conditions.
- Some situations allow only **quarantining all affected keys**, forbidding partial publish.
- Some allow owners to grant time-bounded exceptions backed by **evidenced compensating controls**.
- Some "errors" are false positives due to bad references; fix the authority/rule and re-evaluate instead of issuing a bogus waiver.

**Never use waivers to bypass missing source evidence.** When the system does not know whether records are valid or invalid, approvals must disclose uncertainty rather than turning unknown into pass.

### 15.4. Quarantine Must Have Lineage and a Remediation Path

A quarantined record needs:

- `logical_event_id`, `source_system`, `tenant`, and `source_revision`.
- `cde_id`, `rule_id/version`, reason code, and severity.
- Event/ingest/check timestamps, source/reference snapshots.
- `original_payload_ref` protected by ACL.
- `quarantine_state`: `OPEN`/`REVIEWED`/`CORRECTED`/`REJECTED`.
- `correction_version`, approver, deadline, and re-run outcome.
- `sink_delivery_state` and consumer ACK if previously published.
- `dedup/idempotency key` so replay never creates duplicate business effects.

When multiple rules fail on the same record for a CDE: quarantine **by record identity** while keeping **all reason codes**. Never erase rule failure traces so dashboards look cleaner post-correction. Publish a new revision, reconcile the source manifest, and retain originals.

### 15.5. Distinguishing Four State Groups

| Group | Example | Must Not Be Confused With |
| --- | --- | --- |
| **CDE lifecycle** | `APPROVED`/`RETIRED` | Rule executed `PASS`. |
| **Rule version state** | `APPROVED`/`SHADOW`/`SUSPENDED` | Dataset meets quality bar. |
| **Measurement outcome** | `PASS`/`WATCH`/`REVIEW`/`BLOCK`/`UNKNOWN` | Consumer authorization to read data. |
| **Publication decision** | `PASS_FULL`/`HOLD`/`BLOCK`/`PASS_PARTIAL` (if approved) | Alert notification acknowledged. |

An acknowledged incident does not prove data is fixed. A disabled rule does not make data valid. A retired CDE must not purge historical audit logs if consumers still need reproducibility.

## 16. Managing CDE Lineage and Impact Scope

### 16.1. Do Not Just Count Consumers — Verify Dependencies

For instance, `PAYMENT_AMOUNT` has four registered consumers. A verified `R_AMT_RECON` violation in `W2` affects two events. To assess blast radius:

1. Identify the authoritative source and affected source IDs.
2. Pin `window/source_snapshot/producer_version`.
3. Identify all derived datasets, reports, and APIs consuming `PAYMENT_AMOUNT`.
4. Check which consumers actually received `W2` and **which revision**.
5. Check whether aggregates/sums/materialized views were impacted.
6. Confirm **actual realized impact** vs. potential exposure.
7. Coordinate corrections/retractions with consumer owners.
8. Preserve SLA breaches and sent notices even after subsequent data repair.

**Two mismatches** are confirmed rule failures; **four consumers** are potential lineage dependents. Never claim "eight defective transactions" or "four broken systems" from mere multiplication or metadata counts.

### 16.2. Lineage Shows What Happens When Retiring a CDE

When preparing to retire `ORDER_CURRENCY` in favor of a new field:

- List every published physical mapping.
- Classify active, dormant, and unverified consumers.
- Confirm migration path for the new version; support backfills/historical reads.
- Run consistency tests between old and new fields over identical source IDs.
- Check whether rules like `R_ORDER_CCY` already have replacements.
- Ask consumers whether different currency conversions or FX snapshots are needed.
- Block retirement if critical consumers have not signed off or lack fallbacks.
- Set `DEPRECATED` with an effective window and preserve historical rule outcomes.
- Move to `RETIRED` only after full lineage and migration verification.

If a new field keeps the same name yet shifts meaning from ISO currency code to currency symbol, that is a **semantic breaking change**, not a simple rename.

### 16.3. Impact Tier Can Shift by Consumer

A `P2` `CATALOG_SKU` in a website catalog can become `P0` in a warehouse fulfillment workflow where robots use SKU for physical picking. When a new use case emerges:

- Review criticality with the new consumer.
- Update semantic scope or create a scoped child CDE per use case.
- Add source contracts, uniqueness namespaces, and safety validations.
- Adjust alerts/quality gates accordingly rather than merely flipping label `P2`→`P0`.
- Record `effective_from`, owner, tests, and release approvals.
- Retain `P2` history so versioned metrics remain comparable.

Criticality must be **reviewed whenever data feeds a new decision**, not solely on an annual schedule.

## 17. Governance Dashboards and Control Effectiveness Metrics

A dashboard showing only a "DQ score" cannot answer **"which CDE is unprotected and what must we do?"**. Separate **catalog posture**, **control execution**, **actual data quality**, and **remediation effectiveness**.

### 17.1. Four KPI Groups

| Group | Metrics | Proper Interpretation |
| --- | --- | --- |
| **Registry governance** | `approved_cde_count`, `owner_assignment_rate`, `steward_review_overdue_count`, `critical_consumer_mapping_coverage` | Measures **catalog governance maturity**, not valid record rate. |
| **Rule coverage & execution** | `required_dimension_coverage`, `approved_rule_coverage`, `rule_execution_coverage`, `unknown_evidence_rate` | A CDE lacking rules or failing jobs must never count as `PASS`. |
| **Data outcomes** | `failed_unique_count`, `failed_rate_by_eligible`, `hard_block_count`, `source_gap`, `quality_gate_state` | Exact denominator/grain, pinned version/as-of. |
| **Remediation & impact** | `quarantine_age`, `critical_issue_resolution_time`, `corrected_replay_count`, `consumer_ack_lag`, `SLA_breach_count` | Measures remediation effectiveness without erasing defect history. |

### 17.2. "Rule Coverage" KPIs Require an Official Denominator

Suppose 6 approved rules exist in the registry, and all 6 execute in `W1`:

\[
\mathrm{RuleExecutionCoverage}_{W1}
=\frac{6}{6}=100\%.
\]

Yet `W1` still has **`WATCH`/`REVIEW`** and two CDEs at **`HOLD_RECORD_QUARANTINE`**. **100% rule execution coverage does not mean 100% data quality.**

Conversely, if `W2` lacks a measurement for `R_AMT_RECON`, only 5/6 may run; never report 0 `FAIL`s for the missing rule. `gov_expected_combinations` must emit **`MISSING_MEASUREMENT`** and trigger risk gates by criticality.

**Dimension coverage** also needs an owner-approved expectation list. Do not enforce `6 dimensions × 4 CDEs = 24 mandatory` if certain dimensions make no sense for a CDE; equally, never allow "not applicable" without rationale and approval.

### 17.3. Reporting Version/Scope on Every Snapshot

A report may include:

~~~text
DATA_QUALITY / CDE_GOVERNANCE_REVIEW
report_id=CDE-DEMO-W2
window=W2:2026-12-10T09:00:00+07:00/09:05:00+07:00
assessment_as_of=2026-12-10T09:15:00+07:00
manifest_finalized_at=2026-12-10T09:12:00+07:00
cde_registry_version=cde-v1
rule_catalog_version=rule-v1
approved_cdes=4
approved_rules=6
expected_rule_assessments=6
observed_rule_assessments=6
evaluation_states=EVALUABLE:6
rule_outcomes=BLOCK:4,REVIEW:1,WATCH:1
customer_id_required=3/500_FAIL
customer_fk=2/497_FAIL,3_NOT_APPLICABLE
order_currency=12/400_FAIL
catalog_sku=1/200_FAIL
payment_amount_domain=1/1000_FAIL
payment_reconciliation=2/1000_FAIL
CDE_PAYMENT_AMOUNT_gate=BLOCK_PUBLISH
CDE_CUSTOMER_ID_gate=BLOCK_PUBLISH
CDE_ORDER_CURRENCY_gate=HOLD_RECORD_QUARANTINE
CDE_CATALOG_SKU_gate=HOLD_RECORD_QUARANTINE
waiver_requests_pending=1_demo_W1_not_effective_W2
production_impact=NOT_ASSESSED_IN_FIXTURE
next_action=notify_owners_quarantine_and_verify_authority
~~~

This is a **synthetic fixture report**, not production evidence. CDE/rule/version names on dashboards must point to readable registry snapshots; threshold or owner edits require separate revision records.

### 17.4. Why an Average Quality Score Misleads

Suppose you sum `(eligible - fail) / eligible` across 12 assessments, weighted by rule evaluations, and label it "system-wide quality". The score can look **very high** because `PAYMENT` has 1,000 rows per rule, despite:

- **Verified accuracy mismatches** in `P0`.
- `R_CUST_REQ` missing keys on 3/500 records.
- `R_ORDER_CCY` having 12 invalid currency codes.
- SKU uniqueness violated in both windows.
- Summed denominators **counting the same logical events multiple times** when one CDE has several rules.

A composite score is useful only when **grain, weights, missing/unknown handling, rule versions, and veto flags are contracted**. Never let a high soft score override a **`P0` hard gate**.

### 17.5. Designing Practical Governance Alerts

Maintain distinct alert classes:

- **`MISSING_OWNER_OR_STEWARD`**: critical CDE lacks an active owner.
- **`RULE_NOT_EXECUTED`**: expected rule/window lacks a measurement.
- **`INCOMPLETE_MANIFEST`**: missing source population/authority.
- **`HARD_RULE_FAILURE`**: `P0` rule has a confirmed failure.
- **`HIGH_RATE_SOFT_RULE`**: exceeds both count and rate thresholds.
- **`WAIVER_EXPIRING`**: active waiver approaching expiration.
- **`UNAPPROVED_RULE_CHANGE`**: production outcome produced by unapproved policy.
- **`CRITICAL_CONSUMER_ADDED`**: new dependency altering tier or SLA.
- **`RETIREMENT_BLOCKED`**: `DEPRECATED` CDE still has unmigrated consumers.
- **`CORRECTION_BACKLOG_OVER_SLA`**: unresolved quarantine past SLA.
- **`REFERENCE_STALENESS`**: missing reference for the required business as-of.

**Notifications** can be deduplicated per CDE/rule/incident episode to curb noise, yet **finding evidence and quality gates must never be silenced**. An acknowledged incident does not mean the rule `PASS`ed.

## 18. Runbooks for Three Governance Scenarios

### 18.1. Scenario A: `P0` Amount Error Post-Deploy

**Symptoms:** `W2` shows 1 invalid amount and 2 ledger mismatches; both `R_AMT_POS` and `R_AMT_RECON` return `BLOCK`.

Runbook:

1. Verify `rule-v1` and `W2` source manifest were finalized at as-of.
2. Capture affected event IDs and original/corrected payload refs under ACL.
3. Distinguish **domain invalid** from **accuracy mismatch**; do not sum them into 3 distinct affected events without checking overlap.
4. Confirm ledger authority/version, transaction currency, and rounding.
5. Identify which consumers received `W2` data and under which revision.
6. Maintain `BLOCK_PUBLISH` for affected scope per contract; coordinate with Finance owner.
7. If caused by code/config/reference, create an RCA; never force amounts positive arbitrarily.
8. Idempotently reprocess/backfill with a corrected revision; reconcile sums/counts.
9. Verify hard-rule errors are resolved and other rules/manifests did not regress.
10. Obtain consumer ACK and owner sign-off; preserve incident/timeliness history.

**Never** relax hard thresholds because the aggregate score looks high. One verified defect can carry business impact that percentages fail to capture.

### 18.2. Scenario B: `P1` Invalid Currency Exceeding `REVIEW`

**Symptoms:** `W2` `12/400 = 3%` invalid, v1 threshold `>=10` and `>=2%`, owner `commerce`.

Runbook:

1. Verify the 12 records are distinct logical order IDs in the eligible population.
2. Check currency codes against the approved domain policy/version and source exchange context.
3. Check whether a new campaign/market introduced legal/finance-approved currencies.
4. If codes are valid yet the rule is stale, update the rule via change request and golden tests.
5. If codes are invalid, quarantine the 12 records and check downstream usage.
6. Do not bump the threshold to 4% solely to silence the alert; shadow v2 requires impact review.
7. Issue record-level or scoped time-bounded exceptions/waivers if permitted.
8. Reconcile data completeness post-quarantine; never label partial output as full.
9. Track correction SLA, reviewer evidence, and consumer ACKs.
10. Keep official v1 outcome for `W2`; evaluate v2 only as a shadow revision.

### 18.3. Scenario C: FK Master Arriving Later Than ID Source

**Symptoms:** `CUSTOMER_ID/W2` has 3 missing IDs, 2 FK failures, 497 eligible.

Separate:

- **Missing `customer_id`**: record truly lacks mandatory ID ⇒ fails required rule.
- **FK not found/invalid**: ID is present, yet finalized master confirms absence or ineffectiveness at event time ⇒ confirmed FK fail.
- **`UNKNOWN_REFERENCE`**: master unfinalized/late; cannot conclude orphan.
- **`N/A`**: no key available for FK lookup (e.g., the 3 keyless records).
- **Reference conflict**: multiple active rows in the same namespace; requires ambiguity status.

Actions:

1. Pin source event IDs, tenant, and source revision.
2. Pin master data snapshot, CDC offset, business valid time, and recorded time.
3. Verify the two FK failures under the finalized authority.
4. If the master lacked evidence, transition those records to **`UNKNOWN`** rather than false `FAIL`.
5. Fix missing IDs at source/producer or quarantine; never insert a generic default ID.
6. Rejoin after correction with effectivity checks, unique parent checks, and cross-tenant scoping.
7. Never overwrite lookup history with the current master snapshot.
8. Update rule measurements and decision revisions with lineage; preserve originals.
9. Confirm consumers do not create orphan/duplicate business entities after replay.

**Required and FK rules have different eligibility**—the central lesson of this example. A reporting system combining both denominators into 1,000 customer events conflates grains and corrupts dashboards.

## 19. Testing Registry/Rules Before Approval

### 19.1. Golden Cases for Rule Logic and CDE Gates

| Case | Input | Expected |
| --- | --- | --- |
| G01 | `P0` amount, eligible 1,000, fail 0, final evidence. | `PASS`. |
| G02 | `P0` amount, eligible 1,000, confirmed fail 1. | `BLOCK`. |
| G03 | `P0` recon, confirmed fail 2/1,000. | `BLOCK`, regardless of percentage. |
| G04 | `P1` currency, fail 9/400 = 2.25%. | `WATCH` because count is below 10. |
| G05 | `P1` currency, fail 10/500 = 2.00%. | `REVIEW` at inclusive boundary. |
| G06 | `P1` currency, fail 10/600 ≈ 1.67%. | `WATCH` because rate is below 2%. |
| G07 | `P1` currency, fail 12/400 = 3.00%. | `REVIEW`. |
| G08 | `P1` currency shadow v2, fail 12/400, threshold 4%. | `WATCH`; 12 violations still remain. |
| G09 | `P2` SKU, fail 3/300 = 1.00%. | `REVIEW` at inclusive boundary. |
| G10 | `P2` SKU, fail 2/100 = 2.00%. | `WATCH` due to insufficient count. |
| G11 | `P2` SKU, fail 1/200 = 0.50%. | `WATCH`; strict gate still `HOLD`. |
| G12 | FK population 500, eligible 497, `N/A` 3, fail 2. | `BLOCK`; rate = 2/497. |
| G13 | FK population 500, eligible 497, `N/A` 0. | `HOLD_EVIDENCE` due to broken count invariant. |
| G14 | Population 500, eligible 500, fail 501. | `HOLD_EVIDENCE`/`BLOCK_INVARIANT`, no rate computed. |
| G15 | Population 400, eligible 399, unknown 1, fail 0. | `HOLD_EVIDENCE`, not `PASS`. |
| G16 | Population 400, eligible 0, `N/A` 400, fail 0. | `NO_ELIGIBLE`, not `PASS`. |
| G17 | Manifest unfinalized at assessment as-of. | `HOLD_EVIDENCE`, not quality `PASS`. |
| G18 | `DRAFT` rule appears on production path. | `HOLD_REGISTRY`/cannot form official gate. |
| G19 | `CANDIDATE` CDE with written rule. | Not yet an approved CDE. |
| G20 | Missing measurement for `P0` recon. | Coverage failure; never conclude pass. |
| G21 | `W1` `P1` `WATCH` 2/400. | Strict gate `HOLD_RECORD_QUARANTINE`. |
| G22 | `W2` `P0` `BLOCK` and other rule `PASS`. | CDE gate `BLOCK_PUBLISH`. |
| G23 | Waiver request `PENDING`. | Does not alter gate. |
| G24 | New critical consumer added. | Impact review/tier recalibration. |

This is a **list of cases that should be tested**, not a claim that all 24 cases are already implemented as executable tests in the fixture. Java illustrates part of them and PostgreSQL shows core measurements; production needs an independent golden test suite, owner reviews, and full CI automation.

### 19.2. Property, Mutation, and Contract Tests

- **Rule identity:** each `(rule_id,version,scope,effective_time)` uniquely identifies one policy.
- **Population conservation:** `eligible + unknown + N/A = population` per contract; `failed <= eligible`.
- **Hard-rule veto:** a confirmed `P0` violation can never become `PASS`/`REVIEW` due to a low rate.
- **Count monotonicity:** with identical eligible count and threshold, increasing `FAIL` must not turn `REVIEW` into `WATCH` or `BLOCK` into `PASS`.
- **Applicability independence:** `N/A` records cannot be marked `PASS` to boost rates.
- **Unknown independence:** missing evidence must yield `UNKNOWN`, never auto-fill `FALSE`.
- **Policy versioning:** threshold changes create a new version while preserving replayability of older policies.
- **Owner approval:** missing signature/role/effective time blocks releasing a new rule.
- **Coverage:** expected rules that did not run must never vanish from dashboards.
- **Dedup:** raw retries do not increase logical `failed_count`, and CDC updates are not dropped.
- **Privacy:** never expose raw payment/customer PII in alerts.
- **Quarantine idempotency:** identical source revision and rule version never spawn duplicate business records.
- **Source/reference as-of:** historical events use exact effective-dated source/authority data.
- **Rollback:** rolling back rule v2 leaves v1 history intact; canary metrics compare on the same snapshot.
- **Waiver expiration:** expiry restores default gates, forbidding unbounded allowlists.
- **Retirement control:** a CDE with active critical consumers cannot be retired before migration.

Useful mutation tests:

- Change `>=` to `>` on 2%/1% thresholds ⇒ G05/G09 must fail.
- Drop `min_fail_count` ⇒ G04/G10 falsely emit `REVIEW`.
- Remove hard veto ⇒ G02/G03 yield wrong outcomes.
- Replace `eligible_count` with `population_count` for FK ⇒ G12 gets wrong denominator.
- Fold `UNKNOWN` into 0 `FAIL` ⇒ G15 falsely reports `PASS`.
- Honor `PENDING` waiver ⇒ G23 wrongly changes publication gate.
- Apply rule v2 to window `W1` when `effective_from` is after `W1` ⇒ test fails.
- Use current reference instead of event as-of ⇒ temporal contract test fails.

**Code and rule tests do not prove ground truth.** An independent authoritative source is required to verify that a "confirmed `FAIL`" is a genuine business defect rather than just the output of the same predicate.

## 20. Common Mistakes in CDE Governance

| Mistake | Impact | Prevention |
| --- | --- | --- |
| Labeling every field critical. | Overload; no risk differentiation. | Criticality backed by business/consumer justification. |
| Defining CDE as just a physical column name. | Renames/schema migrations lose meaning. | Stable semantic CDE ID and versioned mappings. |
| Failing to specify grain. | Double-counted or misapplied rates. | Namespace/event identity/source window. |
| Lacking real owner/steward. | Nobody approves/corrects defects. | RACI, assignments, and reviews. |
| Treating system owner as data truth authority. | Technical team picks wrong business meaning. | Business owner and authoritative reference. |
| Assuming CDE `APPROVED` means data `PASS`. | Skips actual checks. | Lifecycle differs from outcome. |
| Allowing `TESTED` rules to self-publish. | Lacks business approval. | Separate rule state/effective versions. |
| Storing rule results without source snapshots. | Unreproducible. | Manifest/as-of/evidence lineage. |
| Treating missing measurements as 0 fails. | Masks control outages. | Expected rule-window coverage. |
| Counting `UNKNOWN` or `N/A` as `PASS`. | Fake quality rates. | Dedicated status buckets and denominators. |
| Using `population` instead of `eligible`. | Wrong FK rates and applicability. | Explicitly documented eligibility criteria. |
| Letting soft thresholds `PASS` below-threshold errors. | Bad data leaks downstream. | `WATCH` + quarantine/independent gates. |
| Using weighted averages on `P0` to ignore defects. | Critical defects hidden. | Hard veto, consumer approval. |
| Calling `SUM(failed_count)` unique affected records. | Multi-rule violations double-counted. | Union record-level affected IDs. |
| Changing rule versions by `UPDATE`ing v1. | Destroys historical replay. | Append-only versioned registry. |
| Changing allowlists without notifying consumers. | Silent contract breakage. | Contract change review/canary. |
| Unbounded, unapproved waivers. | Controls lose effectiveness. | Scope/expiry/compensating controls. |
| Hiding/editing failed counts after waivers. | Corrupts audits; fake green reports. | Separate gross, waived, and unwaived counts. |
| Retiring a CDE with active consumers. | Breaks downstream and historical reports. | Lineage/migration/ACK. |
| Monitoring only DQ scores. | Misses missing rules/owners/sources. | Governance + execution + data + remediation KPIs. |
| Leaving source/consumer evidence unprotected. | Sensitive data leaks. | ACLs, masking, retention, audits. |
| Backfills overwriting SLA breach history. | Misstates timeliness. | Original/corrected publish timestamps. |
| Measuring quality only on received rows. | Hides missing source records. | Independent source manifest/expected IDs. |
| Loosening thresholds due to high alert volume. | Fewer alerts while real defects stay. | Independent adjudication, shadow/holdouts, reviews. |

## 21. Practice Exercises

Use tables `gov_cde`, `gov_rules`, `gov_windows`, `gov_source_manifests`, `gov_rule_measurements`, `gov_waiver_requests` and views `gov_measurement_evidence`, `gov_rule_decisions`, `gov_cde_publication_gates`. **Do not** touch directories/paths outside the lesson; all tests use the isolated fixture only.

1. **Concepts:** why can `payment.amount` and `customer.customer_id` be CDEs?
2. **Data dictionary:** state three differences between a schema registry and a CDE catalog.
3. **Semantic ID:** does renaming `buyer_id` to `customer_id` in a pipeline require changing the CDE ID? Under what conditions?
4. **Grain:** state the proper grain of `CATALOG_SKU` when multiple stores share the same SKU.
5. **Criticality:** distinguish `P0/P1/P2` and who holds approval authority.
6. **Candidate:** when must a proposal remain `NEEDS_EVIDENCE` instead of auto-`APPROVED`?
7. **Ownership:** distinguish data owner, data steward, producer, and consumer.
8. **Mapping:** create an example of one CDE with two physical columns carrying versions/effective intervals.
9. **RACI:** who is accountable for the business truth of `R_AMT_RECON`?
10. **Authority:** is a model-generated score ground truth for accuracy?
11. **Six dimensions:** give an example check for completeness, validity, accuracy, consistency, uniqueness, and timeliness.
12. **Coverage:** why can't a dimension lacking any rule automatically report `PASS`?
13. **Rule contract:** list six mandatory fields required to reproduce an evaluation.
14. **`P0` hard:** why does 1/1,000 invalid amount still `BLOCK`?
15. **Soft gate:** why check both `min_count` and ratio?
16. **Catalog SQL:** confirm there are exactly 4 CDEs with tiers `P0/P0/P1/P2`.
17. **Rule SQL:** count `APPROVED` rules and total rules per CDE.
18. **Window SQL:** distinguish `W1`/`W2` by date and `source_finalized_at`.
19. **Manifest:** why must `expected_count` never come from counting target rows?
20. **Measurement:** verify totals of 12 assessments and 8 manifest pairs.
21. **FK eligibility:** in `W2`, why 500 population, 497 eligible, and 3 `N/A`?
22. **FK rate:** compute `2/497` as a two-decimal percentage.
23. **Required rate:** compute `3/500` and contrast it with the FK error rate.
24. **Order W1:** what outcome does `2/400` yield, and why?
25. **Order W2:** what outcome does `12/400` yield, and why?
26. **SKU W1:** what outcome does `4/200` yield? Does `fail_count` mean the number of duplicate groups?
27. **SKU W2:** what outcome does `1/200` yield? Is it eligible for auto-`PASS_FULL`?
28. **Accuracy W2:** `R_AMT_RECON` has 2 confirmed `FAIL`s; minimum conditions to consider them verified?
29. **Coverage:** if `W2` measurement for `R_CUST_FK` is missing, what does the preflight query return?
30. **Evidence:** if the source manifest is unfinalized at measurement as-of, what should the outcome be?
31. **Unknown:** if a reference required by FK has not arrived, may we assign `fail=0` and `pass=true`?
32. **Zero eligible:** if population is 500, eligible 0, and `N/A` 500, is it 100% `PASS`?
33. **Count invariant:** if `eligible + unknown + N/A != population`, is the quality metric trustworthy?
34. **Boundary:** for the order soft rule, fail 10 / eligible 500 at 2% threshold, what is the result?
35. **Min count:** is fail 9 / eligible 400 = 2.25% enough for `REVIEW`?
36. **Percent below:** is fail 10 / eligible 600 ≈ 1.67% enough for `REVIEW`?
37. **SKU boundary:** fail 3 / eligible 300 = 1% with min count 3 ⇒ outcome?
38. **Aggregation:** prove `W1` has 4 `PASS`, 1 `WATCH`, 1 `REVIEW`.
39. **Aggregation:** prove `W2` has 4 `BLOCK`, 1 `REVIEW`, 1 `WATCH`.
40. **Publication:** list all eight CDE/window gates in the fixture.
41. **Sum counts:** why can't `SUM(failed_count)` across two `P0` rules be called unique affected records?
42. **Soft alert vs. publish:** explain `W1` `ORDER_CURRENCY` `WATCH` yet strict gate `HOLD_RECORD_QUARANTINE`.
43. **Shadow:** change order threshold 2%→4%; how do `W2` v1/v2 outcomes differ?
44. **Rule version:** why not `UPDATE` v1 directly if historical comparison is needed?
45. **Waiver:** can `PENDING` `WAIVER-ORDER-001` flip a gate to `PASS`?
46. **Waiver approval:** what fields beyond `request_state` are required to apply an exception?
47. **Quarantine:** design a record-level correction log that does not duplicate business records.
48. **Lineage:** are all four `PAYMENT_AMOUNT` consumers guaranteed to be impacted in reality?
49. **Security:** what information in `PAYMENT_AMOUNT` and `CUSTOMER_ID` evidence must be protected?
50. **Lifecycle:** before retiring `ORDER_CURRENCY`, what approvals and tests are required?
51. **Risk tier change:** catalog SKU is adopted by a critical warehouse picking system; what must be re-reviewed?
52. **Monitoring:** design a dashboard covering registry, execution, DQ outcomes, and remediation.
53. **Mutation:** remove `min_fail_count` from Java/SQL; which golden cases catch the bug?
54. **Java:** run `GovernedCriticalDataElements` and reconcile all 12 outcomes + 8 gates against SQL.
55. **Timeliness:** add rule `R_PAYMENT_PUBLISH_SLA` with owner, eligible population, event/publish times, and deadline without breaking amount grain.
56. **P0 incident:** outline 10 steps to handle an amount mismatch while preserving source/consumer evidence.
57. **Capstone governance:** write a complete governance dossier for `CUSTOMER_ID` covering semantic definition, owner/steward, mappings, rules, source authority, impact, status, evidence, version, and correction path.

### Quick Check Answers

- **CDE catalog:** `PAYMENT_AMOUNT` `P0`, `CUSTOMER_ID` `P0`, `ORDER_CURRENCY` `P1`, `CATALOG_SKU` `P2`. Each CDE has data owner/steward, grain, privacy class, consumer count, and effective version.
- **Rule catalog:** 6 `APPROVED` rules covering 5 dimensions in the fixture: Completeness, Validity, Accuracy, Consistency, Uniqueness. **Timeliness** requires an additional window-level contract rule.
- **Source evidence:** two windows each with 4 per-CDE manifests finalized prior to measurement; **8 manifest pairs**. **12 expected rule-window assessments**, zero missing.
- **FK W2:** `500 = 497 eligible + 0 UNKNOWN + 3 N/A`, `FAIL=2` ⇒ error rate **2/497 ≈ 0.40%**, yet **`P0` hard `BLOCK`**. `R_CUST_REQ/W2` is `3/500 = 0.60%`.
- **W1 outcomes:** `P0` amount 2 `PASS`, `P0` customer 2 `PASS`, order **`WATCH` 2/400 = 0.50%**, SKU **`REVIEW` 4/200 = 2.00%**. Totals: **`PASS` 4, `WATCH` 1, `REVIEW` 1**.
- **W2 outcomes:** `P0` amount **`BLOCK` 1/1000 and 2/1000**; `P0` customer **`BLOCK` 3/500 and 2/497**; order **`REVIEW` 12/400 = 3.00%**; SKU **`WATCH` 1/200 = 0.50%**. Totals: **`BLOCK` 4, `REVIEW` 1, `WATCH` 1**.
- **Both windows:** 12 assessments = **4 `PASS`, 4 `BLOCK`, 2 `REVIEW`, 2 `WATCH`**.
- **Publication gates:** `W1` `PAYMENT_AMOUNT` and `CUSTOMER_ID` **`PASS_FULL`**, `ORDER_CURRENCY` and `CATALOG_SKU` **`HOLD_RECORD_QUARANTINE`**; `W2` `PAYMENT_AMOUNT` and `CUSTOMER_ID` **`BLOCK_PUBLISH`**, remaining two **`HOLD_RECORD_QUARANTINE`**.
- **Shadow 4% currency threshold:** `W1` `WATCH`→`WATCH`; `W2` **`REVIEW`→`WATCH`**, while **12/400 failed** remains unchanged and strict quality gates stay intact.
- **`PENDING` waiver:** does not alter rule outcomes or publication gates; requires owner approvals, scope/keys, effective dates, expiry, and compensating controls.
- **Missing/`UNKNOWN`/`N/A`:** never auto-`PASS`. Unfinalized source manifest or reference ⇒ `HOLD_EVIDENCE`; `eligible=0` ⇒ `NO_ELIGIBLE`.
- **Record-level impacted counts:** never add failure counts across rules to claim unique affected records; union logical event IDs at matching grain/scope.
- **RCA/correction:** preserve original source and rule versions, repair at the rightful authority, run idempotent quarantine/backfills, and record consumer ACKs and SLA history.
- **Criticality governance:** business owners and consumers determine tiers/acceptance; engineers own execution and must never downgrade criticality to curb alerts.

## Key Takeaways

**A Critical Data Element catalog is an accountable, evidence-backed governance system—not a list of columns labeled "critical".** Every CDE needs a **business definition, scope/grain, owner, steward, authority, consumer impact, version, and quality contracts**; every rule needs **applicability, denominator, threshold, severity, approval, and evidence lineage**. Separate **registry lifecycle, rule lifecycle, data-quality outcomes, and publication gates**. A record below an alert threshold does not become valid; an unexecuted rule does not become `PASS`; and an unapproved waiver does not validate bad data. Only when CDEs are governed with SQL/Java, source manifests, testing, monitoring, and versioned corrections can **DATA_QUALITY** reliably safeguard critical data-driven decisions.
