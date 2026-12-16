# Surveying a Flawed Customer, Order, and Payment Dataset

A payment report may show that **total collected amount matches total orders**, yet still have duplicate customer IDs, orders referencing non-existent people, payments recorded for orders in `DRAFT` status, invalid timestamp data, and a late payment arriving after the report was closed. If you only count total rows or check whether columns match their data types, these errors are easily missed. Conversely, if you sum all error findings and call that the "number of invalid transactions," a transaction with multiple defects will be counted multiple times.

The lesson **"Surveying a Flawed Customer, Order, and Payment Dataset"** belongs to the **Integrated Practice** chapter of the **DATA_QUALITY** module. This is a self-contained practical lesson built from **three synthetic datasets—Customer, Order, and Payment**—walking through the full lifecycle: understanding sources, data profiling, distinguishing type/representation errors from business errors, measuring the six quality dimensions, checking referential relationships, multi-table reconciliation, error handling, alerting, re-evaluation, and publishing metrics with provenance. Learners are provided with PostgreSQL and Java 17 examples, hands-on exercises with answer keys, test invariants, and checklists.

> **Core Principle:** A dataset is only evaluated reliably when you establish **the counting unit (grain), source scope, exact definition of each rule, authoritative reference source, time period, check execution status, and how unknown results are handled**. A SQL query returning 0 errors does not by itself prove good data quality if the check skipped data or failed to run.

All customer IDs, order IDs, payment IDs, and monetary amounts in this lesson **are synthetically generated for instructional purposes**, not real information. The illustrative reporting period is **December 9, 2026 in `Asia/Ho_Chi_Minh`**. The simulated thresholds, rules, and statuses are for practice only, not general rules of a real payment system. The SQL/Java code is educational material; **it is not claimed to have been executed and tested at the STEP 4 content-authoring stage**.

## 1. Learning Objectives and Deliverables

After this lesson, learners can:

1. Explain the data relationship **Customer (1) → (n) Order (1) → (n) Payment**, distinguishing a logical entity from a raw source row or a message delivery attempt.
2. Identify the source, schema, business key, **physical/logical grain**, business scope, and dataset closure conditions.
3. Preserve raw values and provenance before normalization, type casting, deduplication, or data repair.
4. Profile **row counts, NULL/blank values, distinct counts, frequencies, min/max, ranges, outliers, statuses, distributions, timestamps, and duplicate records**.
5. Distinguish **presence errors**, **representation/conversion errors**, **business rule errors**, **referential errors**, **multi-record conflicts**, and **check execution errors**.
6. Write PostgreSQL queries using `COUNT FILTER`, `GROUP BY`, `NULLIF`, `NOT EXISTS`, `LEFT JOIN`, `ROW_NUMBER`, `LATERAL`, and appropriate timestamp/monetary types.
7. Distinguish **physically missing parent**, **INACTIVE parent**, **parent without a valid date**, **duplicate parent**, and **UNKNOWN lookup** because the reference source is incomplete.
8. Validate Order conditions: status, customer ID, amount, currency, timestamps, and chronology against Customer.
9. Distinguish **payment deliveries**, **logical payments**, **settled/payment-success events**, and FAILED/REFUNDED attempts; avoid multiplying amounts due to JOINs.
10. Reconcile an order paid in multiple installments, a late payment, an order with duplicate records, and unverified transactions.
11. Compute metrics for **completeness, validity, accuracy, consistency, uniqueness, and timeliness** with transparent numerators/denominators, scopes, and evaluation coverage.
12. Explain why passing format and referential checks **does not confirm real-world accuracy** without an independent source of truth.
13. Write Java 17 code using immutable `record`, `long`, `Instant`, `OffsetDateTime`, structured conversion results, and a findings ledger.
14. Classify **PASS / FAIL / UNKNOWN / NOT_EVALUATED / CHECK_ERROR** per rule rather than using a single boolean flag.
15. Design quarantine, approved correction, idempotent replay, re-evaluation, and versioned publication.
16. Build a dashboard showing error counts **by dimension**, **by rule**, **by entity**, and **evaluation coverage**, without double counting.
17. Produce a triage runbook for source, parser, customer reference, payment, timeliness, and pipeline teams.
18. Solve an independent exercise set and build golden tests to prevent false PASS caused by duplicate data, wrong tenant, wrong time, or unclosed data.

**The practical deliverable** of this lesson is a package of **data-profile report + rule/evidence ledger + reconciliation report + action plan**. In real-world application, these four deliverables must use the same source snapshots and rule policy version.

## 2. Business Model and Counting Units (Grain)

### 2.1. Customer → Order → Payment Relationship

~~~mermaid
flowchart LR
 C["Customer\ncustomer_id"] -->|"1:n (logical)"| O["Order\norder_id, customer_id"]
 O -->|"1:n (logical)"| P["Payment\npayment_id, order_id"]
 C --> R["Customer master/profile"]
 O --> V["Order validation"]
 P --> S["Payment status and settlement"]
 R --> D["Referential & chronology"]
 V --> D
 S --> T["Reconciliation and reporting"]
 D --> T
 T --> F["DQ findings & metrics"]
~~~

**Customer** represents a customer within the scope of an identity source. **Order** is a purchase commitment that may be paid across multiple installments. **Payment** is a payment event or payment status change, which does not imply that every row represents settled funds.

In production, real keys may be **`(tenant_id,identity_namespace,customer_id)`**, **`(tenant_id,source_system,order_id,order_version)`**, and **`(tenant_id,payment_id,source_version)`**. The fixture simplifies this to a single tenant `T1`, a single namespace, and a fixed snapshot to focus on core techniques.

### 2.2. Four Grains That Must Not Be Interchanged

| Grain | Key in Example | What Does It Measure? |
|---|---|---|
| **Physical Customer row** | `customer_row_id` | Number of Customer source rows, including duplicates |
| **Logical Customer** | normalized `customer_id` + namespace | One customer identity; may be ambiguous when two rows share an ID |
| **Physical Order row** | `order_row_id` | Number of Order source rows, including exact duplicates |
| **Logical Order** | `order_id` per tenant/source | One Order; canonicalize only when sufficient evidence exists |
| **Physical Payment row/delivery** | `payment_row_id` | Number of delivery rows, including duplicate deliveries |
| **Logical Payment** | `payment_id` and source version | One logical payment, without inflating money |
| **Rule finding** | `(entity,rule,policy,generation)` | One specific rule violation |
| **Affected entity** | distinct logical identity | Number of entities affected by ≥1 rule |

An Order with **two SUCCESS Payments** is not automatically a uniqueness error: split payment is valid under the business contract. However, **two delivery records with the same payment ID and identical payload** are duplicate physical deliveries; summing both will distort revenue. A **Customer with two rows sharing the same customer ID but having different emails** is an identity conflict; you cannot arbitrarily pick `LIMIT 1` and declare the data clean.

### 2.3. Scope and Business Period of the Lesson

- `tenant_id='T1'`; reporting time `business_day=2026-12-09` in `Asia/Ho_Chi_Minh`.
- **Eligible** Orders for order revenue checks are Orders with `status='CONFIRMED'`. `DRAFT`/`CANCELLED` Orders must still be retained to check for **SUCCESS Payments occurring on ineligible statuses**.
- Customer is recorded as `ACTIVE` or `INACTIVE`; a CONFIRMED Order must reference **exactly one** ACTIVE Customer at the time the Order occurred. For raw Customer data with invalid timestamps, do not automatically mark the as-of condition as PASS.
- Payment has statuses `SUCCESS`, `FAILED`, and `REFUNDED`. Only SUCCESS reconciled against an authority may be used as production settled amount; the fixture **assumes SUCCESS is a paid signal for practice**, which does not prove bank settlement.
- Amount uses **whole VND** in this lesson, parseable as signed `BIGINT/long`, but amounts of CONFIRMED Orders and SUCCESS Payments must be **>0**.
- Currency allows only **VND** in this example data product. A USD amount can still parse as a number but violates the feed's domain rule.
- The illustrative payment deadline is **≤10 minutes after order_at**, calculated using `Instant`. Payments after the deadline are recorded as `LATE_AFTER_SLA`; whether policy permits accepting and restating them is a separate decision.
- Raw source snapshots are assumed **CLOSED** for the three fixture datasets. In production, if not yet CLOSED or coverage is insufficient, **"non-existence" findings must not be finalized as FINAL**.

### 2.4. Distinguishing Timestamps

| Time | Meaning |
|---|---|
| `customer_created_at` | When the Customer became effective/created per contract |
| `order_at` | When the Order occurred |
| `payment_at` | When the Payment was executed/business-recorded |
| `received_at` | When the source was received by the pipeline; may differ from event-time |
| `evaluated_at` | When the DQ rule ran |
| `source_closed_at` | When the publisher confirmed source completeness |
| `correction_recorded_at` | When a change was recorded in the audit system |

An Order created before the Customer's creation date **may indicate an invalid temporal relationship** even if the Customer row currently exists. A Payment arriving late after period close may need to be stored under a **correction generation**, never by altering the original event time to arrival time to evade SLA.

## 3. Overview of the Three Raw Datasets in the Scenario

**Fixed dataset (golden fixture): 12 Customer rows, 18 Order rows, and 23 Payment rows.** Intentional defects are planted for learners to discover through profiling rather than being given outcomes upfront as if a clean table already existed.

| Dataset | Physical Rows | Business Key | Things to Discover |
|---|---:|---|---|
| `customer_raw` | **12** | `customer_id` | Blank ID; duplicate conflicting ID; null/bad email; invalid country; unparseable created_at; inactive parent/created after order |
| `order_raw` | **18** | `order_id` | Exact duplicate; missing/orphan/ambiguous customer; bad-type/negative/zero amount; USD; invalid time; DRAFT/CANCELLED |
| `payment_raw` | **23** | `payment_id` | Exact duplicate delivery; FAILED/REFUNDED vs SUCCESS; invalid amount; negative/zero SUCCESS; orphan payment; payment on DRAFT; split payment and late payment |

Do not try to isolate every defect into completely separate records: a customer with an invalid email can still be referenced by an Order; an Order with a customer reference defect can still appear in Payment; a Payment referencing a valid Order does not prove the Order itself is valid. **Findings are allowed to overlap**, so aggregated metrics must use the proper grain and denominator.

## 4. Customer Dataset: 12 Rows and Signals to Discover

The table below shows the exact data to be loaded into PostgreSQL in the hands-on section. Emails use the synthetic domain `example.test`.

| Raw row | customer_id | email | country | status | created_at (+07 time, unless noted) |
|---|---|---|---|---|---|
| C01 | CU001 | an@example.test | VN | ACTIVE | 01/12 08:00 |
| C02 | CU002 | binh@example.test | VN | ACTIVE | 02/12 08:00 |
| **C03** | CU003 | `chi.example.test` | VN | ACTIVE | 03/12 08:00 |
| **C04** | CU004 | dung@example.test | VN | **INACTIVE** | 03/12 08:00 |
| **C05** | CU005 | **SQL NULL** | VN | ACTIVE | 03/12 09:00 |
| **C06** | CU006 | em@example.test | **XX** | ACTIVE | 03/12 10:00 |
| **C07** | CU007 | phuong@example.test | VN | ACTIVE | 04/12 08:00 |
| **C08** | CU007 | **phuong2@example.test** | VN | ACTIVE | 04/12 08:00 |
| **C09** | CU008 | gia@example.test | VN | ACTIVE | **2026-02-30 09:00** (non-existent date) |
| C10 | CU009 | han@example.test | VN | ACTIVE | 05/12 08:00 |
| **C11** | **three spaces** | noid@example.test | VN | ACTIVE | 05/12 09:00 |
| **C12** | CU010 | kiet@example.test | VN | ACTIVE | **10/12 08:00** |

Basic profiling findings to discover:

- **12 physical rows**, **1 blank Customer ID**, **11 rows with a nonblank ID**.
- There are **10 distinct nonblank customer IDs** (`CU001–CU010`), and **1 key `CU007` appears twice**. You must not arbitrarily pick C07 or C08 to construct a "clean Customer."
- **1 missing email** (C05) and **1 email failing the fixture's simple regex** (C03). These are two distinct finding types.
- **1 country outside the allowlist `{VN}`** (C06). Do not conclude the user's actual nationality/residence is wrong unless business policy is strictly VN-only.
- **1 unparseable `customer_created_at`** (C09); do not impute another date.
- C12 has a valid timestamp, but it occurs **after** the timestamp of Order ORD015 referencing CU010; this is **cross-entity chronology**, not a date parsing error.
- C04's `INACTIVE` is a domain-understood status; an error only arises when the business rule requires **ACTIVE at order time**.

**Profiling question:** Among these 12 rows, is the number of "real customers" 12, 11, or 10? **Insufficient evidence to conclude.** There are 10 distinct **nonblank IDs**, but CU007 is an identity conflict; one ID might be mistakenly assigned to two people, or one person may have an updated email. Only MDM/source authority can determine whether there are one or multiple logical entities.

## 5. Order Dataset: 18 Rows and One Exact Duplicate

Each Order has `order_row_id`, `order_id`, `customer_id`, `order_at_text`, `gross_amount_text`, `currency`, `order_status`. Unless stated otherwise, currency is VND, status is CONFIRMED, and order time is on 2026-12-09 in +07.

| Raw row | order_id | Customer | Order time (+07) | Gross amount text | Status/currency | Signal |
|---|---|---|---|---|---|---|
| O01 | ORD001 | CU001 | 09:00 | 120000 | CONFIRMED VND | Standard case |
| O02 | ORD002 | CU002 | 09:10 | 250000 | CONFIRMED VND | Split payment allowed |
| O03 | ORD003 | CU003 | 09:20 | 70000 | CONFIRMED VND | Customer email invalid, ref still exists |
| **O04** | ORD004 | CU004 | 09:30 | 80000 | CONFIRMED VND | Customer INACTIVE |
| **O05** | ORD005 | **CU999** | 09:40 | 99000 | CONFIRMED VND | Customer physical orphan |
| **O06** | ORD006 | **blank** | 09:45 | 50000 | CONFIRMED VND | Missing child key |
| **O07** | ORD007 | CU005 | 10:00 | **12x00** | CONFIRMED VND | Unparseable amount |
| **O08** | ORD008 | CU006 | 10:10 | **−500** | CONFIRMED VND | Parseable, non-positive amount |
| **O09** | ORD009 | **CU007** | 10:20 | 50000 | CONFIRMED VND | Two physical Customer versions/rows |
| **O10** | ORD010 | CU001 | 10:30 | 200000 | CONFIRMED **USD** | Wrong currency for VND feed |
| **O11** | ORD011 | CU002 | 10:40 | 300000 | **CANCELLED** VND | Outside confirmed population |
| **O12** | ORD012 | CU001 | **2026-02-30 12:00** | 40000 | CONFIRMED VND | Invalid date |
| **O13** | ORD013 | CU001 | 12:00 | **0** | CONFIRMED VND | Nonpositive amount |
| O14 | ORD014 | CU009 | 12:10 | 150000 | CONFIRMED VND | Original |
| **O15** | **ORD014** | CU009 | 12:10 | **150000** | CONFIRMED VND | **Exact duplicate** of O14 |
| **O16** | ORD015 | **CU010** | 12:20 | 90000 | CONFIRMED VND | Customer created on 10/12 |
| **O17** | ORD016 | CU008 | 13:00 | 110000 | CONFIRMED VND | Parent created_at invalid |
| **O18** | ORD017 | CU001 | 14:00 | 100000 | **DRAFT** VND | Not eligible to receive SUCCESS per policy |

Among **18 physical Order rows**, **16 have status CONFIRMED** and **2 are out of scope** (ORD011 CANCELLED, ORD017 DRAFT). There are **17 distinct `order_ids`** across the entire source, and **15 distinct CONFIRMED `order_ids`** after verifying O14/O15 as exact duplicate physical rows. **Deduplicate exact records only after verifying source/version**, never `GROUP BY order_id MAX(amount)` to mask cases where the same key has conflicting data.

### 5.1. Errors That Must Not Be Grouped Together

- ORD006 missing `customer_id`: **COMPLETENESS / MISSING_CHILD_KEY**.
- ORD005 `customer_id=CU999` nonblank, parent absent from CLOSED Customer snapshot: **REFERENTIAL / ORPHAN_NO_PARENT**.
- ORD004 parent CU004 exists but is `INACTIVE`: **PARENT_INACTIVE**, not a physical orphan.
- ORD009 parent CU007 has **two raw rows with the same identity**: **AMBIGUOUS_REFERENCE**, do not pick one arbitrarily.
- ORD007 `12x00`: **CONVERSION_ERROR**; do not emit a business finding "amount<=0".
- ORD008 amount -500 and ORD013 amount 0: **BUSINESS_AMOUNT_NOT_POSITIVE** after parsing.
- ORD010 USD: currency is a valid string, but **BUSINESS_CURRENCY_NOT_ALLOWED**.
- ORD012 non-existent timestamp: **TIME_CONVERSION_ERROR**; do not score timeliness when no `Instant` exists.
- ORD015 parent CU010 created after Order: **CUSTOMER_CREATED_AFTER_ORDER**, while the timestamp itself is valid.
- ORD016 Customer CU008 has invalid date: **TEMPORAL_REFERENCE_NOT_EVALUATED**, do not automatically report "Customer created after Order" when `created_at` is unknown.

## 6. Payment Dataset: 23 Deliveries, Multiple Statuses, and One Very Late Payment

The `Payment` table stores physical `payment_row_id`, business `payment_id`, `order_id`, `payment_at_text`, `amount_text`, `currency`, and `payment_status`. Rows showing time `09:05` mean `2026-12-09T09:05:00+07:00`, unless a separate date is noted.

| Raw row | payment_id | order_id | Amount text | Time | Status | Check Purpose |
|---|---|---|---:|---|---|---|
| P01 | PAY001 | ORD001 | 120000 | 09:05 | SUCCESS | Matches |
| P02 | PAY002 | ORD002 | 100000 | 09:15 | SUCCESS | Payment 1 |
| P03 | PAY003 | ORD002 | 150000 | 09:18 | SUCCESS | Payment 2; sums to 250000 |
| P04 | PAY004 | ORD003 | 70000 | 09:30 | SUCCESS | Order has invalid customer email |
| P05 | PAY005 | ORD004 | 80000 | 09:35 | SUCCESS | Order references INACTIVE |
| P06 | PAY006 | ORD005 | 99000 | 09:50 | SUCCESS | Order has orphan customer |
| P07 | PAY007 | ORD006 | 50000 | 09:50 | SUCCESS | Order missing customer ID |
| P08 | PAY008 | ORD007 | 12000 | 10:05 | SUCCESS | Order gross amount invalid |
| **P09** | PAY009 | ORD008 | **−500** | 10:15 | SUCCESS | Non-positive SUCCESS amount |
| P10 | PAY010 | ORD009 | 50000 | 10:25 | SUCCESS | Customer ambiguous |
| **P11** | PAY011 | ORD010 | 200000 | 10:35 | SUCCESS **USD** | Currency outside VND feed |
| P12 | PAY012 | ORD012 | 40000 | 12:10 | SUCCESS | Order time invalid |
| **P13** | PAY013 | ORD013 | **0** | 12:05 | SUCCESS | SUCCESS amount equals 0 |
| P14 | PAY014 | ORD014 | 150000 | 12:20 | SUCCESS | Original payment |
| **P15** | **PAY014** | ORD014 | 150000 | 12:20 | SUCCESS | **Exact duplicate delivery** of P14 |
| P16 | PAY015 | ORD015 | 90000 | 12:25 | SUCCESS | Customer created next day |
| P17 | PAY016 | ORD016 | 110000 | 13:05 | SUCCESS | Parent created_at invalid |
| **P18** | PAY017 | **ORD017** | 100000 | 14:05 | SUCCESS | DRAFT Order received SUCCESS |
| **P19** | PAY018 | **ORD999** | 60000 | 14:30 | SUCCESS | **Payment orphan Order** |
| **P20** | PAY019 | ORD001 | **abc** | 09:07 | FAILED | Amount parse error, not SUCCESS revenue |
| **P21** | PAY020 | ORD002 | **40000** | **10/12 10:00** | SUCCESS | **Late after SLA; may cause 40000 overpay** |
| P22 | PAY021 | ORD001 | 20000 | 09:08 | FAILED | Valid amount but not SUCCESS |
| P23 | PAY022 | ORD017 | 30000 | 14:15 | REFUNDED | Do not sum as SUCCESS |

Raw profiling results:

- **23 physical Payment rows**, including **20 SUCCESS**, **2 FAILED**, and **1 REFUNDED**.
- There are **22 distinct `payment_ids`**; `PAY014` appears twice identically in the same source version. After confirming exact duplicate, there are **19 logical SUCCESS payments**, not 20.
- **1 SUCCESS Payment cannot find an Order**: PAY018 → ORD999.
- **1 SUCCESS Payment paid for a DRAFT Order**: PAY017 → ORD017.
- **2 SUCCESS payments with non-positive amounts**: PAY009 (-500), PAY013 (0); these are business errors, not parse errors.
- **1 SUCCESS payment in USD inside a VND-only feed**: PAY011.
- **1 payment amount text with invalid type**: PAY019 `abc`, even though status is FAILED. Whether a failed attempt's amount is required to be checked depends on the schema contract; the fixture chooses to check conversion for all present payment amounts.
- PAY020 belongs to Order ORD002 but occurred **the next day**, roughly 24 hours and 50 minutes after the Order; deadline/grace policy and correction handling must be evaluated. This money must not be turned into 09/12 revenue simply because it has a valid Order ID.

### 6.1. Do Not Sum Payment Rows Without Fixing Grain

For ORD014:

~~~text
Order ORD014:
  physical order rows       = 2 (O14, O15)
  logical order count       = 1 after exact duplicate verification
Payment PAY014:
  physical payment rows     = 2 (P14, P15)
  logical SUCCESS payments  = 1
  confirmed amount          = 150000 VND
~~~

If you join raw Order directly with raw Payment on `order_id`, ORD014 produces **2×2=4 JOIN rows** and a total amount of `4×150000=600000`. That is a **fan-out error**, not an actual collection of 600000. Audited canonicalization is required **before aggregating**, or else use reliable logical payment identities.

### 6.2. One Order Can Validly Have Multiple Payments

ORD002 has PAY002 (100000) and PAY003 (150000), totaling **250000 VND**, equal to `gross=250000`. This is a valid split payment under policy. PAY020 (40000) on 10/12 is **an additional SUCCESS after SLA**. If summing all successes under the current snapshot, the total is **290000**, a **+40000** variance above gross. If reporting "paid within SLA" as of 09/12, only 250000 counts **on-time for the period**; PAY020 requires a separate **late/correction finding**, never silently overwriting historical results.

## 7. Investigation Methodology Without Losing Evidence

### 7.1. Recommended Sequence

~~~mermaid
flowchart TD
 A["Source manifest + raw snapshots C/O/P"] --> B["Inventory & physical profiling"]
 B --> C["Schema / presence / representation checks"]
 C --> D["Typed fields + exact-duplicate analysis"]
 D --> E["Rule applicability and business validation"]
 E --> F["Reference joins with authority / as-of"]
 F --> G["Temporal + multi-record consistency"]
 G --> H["Payment reconciliation / source-of-truth"]
 H --> I["Metrics with grain and coverage"]
 I --> J["Findings / quarantine / incidents"]
 J --> K["Approved corrections + versioned re-evaluation"]
 K --> L["Publication + consumer ACK"]
~~~

**Step 1 — Inventory.** Lock down data product name, source/snapshot, expected rows, schema version, partitions, business day, and ownership. Do not take `COUNT(*)` at the sink as proof of source completeness.

**Step 2 — Raw profiling.** Count physical rows, value distributions, distinct keys, NULL/blank values, duplicate groups, raw timestamps, and sample anomalies. Do not delete duplicates or alter text yet.

**Step 3 — Versioned parsing and normalization.** Build typed fields (`BIGINT/long`, `TIMESTAMPTZ/Instant`), separating conversion errors from domain failures. Do not coerce `"abc"` to 0 or `2026-02-30` to another date.

**Step 4 — Intra-table quality rules.** Amount >0, currency VND, required keys, valid status, and reporting day scope. Rules missing typed inputs receive `NOT_EVALUATED_DEPENDENCY`.

**Step 5 — Cross-table quality rules.** Check `Order.customer_id→Customer` and `Payment.order_id→Order`, uniqueness, Customer ACTIVE, chronology, state transition, payment deadline, and multi-payment sums. Do not use a fan-out JOIN to compute revenue.

**Step 6 — Evidence ledger and metrics.** A finding has rule/policy/source version/row key/field/reason; one affected logical entity may have multiple findings. Metrics need numerator/denominator and `not_evaluated/unknown`.

**Step 7 — Repair and publication.** Only source owners repair data with evidence; re-evaluate and reconcile downstream, preserving old results and correction versions.

### 7.2. Metric Discipline

There are three **distinct** questions:

1. **Issue rate on raw rows**: the denominator is physical records, which may include exact duplicate deliveries.
2. **Issue rate on logical entities**: the denominator is after verified canonicalization, not assumed equal to raw rows by default.
3. **FAIL rate among evaluated records/rules**: the denominator is completed applicable checks, while UNKNOWN/NOT_EVALUATED must report coverage separately.

For `CU007`, the distinct ID count is only 1, yet two physical customer rows have different emails; **you must not pick one** and declare unique customer verified. For `PAY014`, you may collapse exact duplicate deliveries when source identity/version/hash match and the contract permits, while keeping evidence of both attempts.

### 7.3. When UNKNOWN Does Not Mean FAIL

- Customer MDM is not CLOSED ⇒ do not conclude `CU999` does not exist in reality; only "not seen in incomplete snapshot."
- Order amount `12x00` ⇒ typed value unknown; numeric positivity not yet evaluated.
- Customer created_at Feb 30 ⇒ chronology with Order unknown, even though physical parent CU008 exists.
- Payment PAY020 arrives after close ⇒ requires late/correction policy before attributing to period revenue.
- Rule execution timeout ⇒ no data-quality outcome produced; requires CHECK_ERROR and an appropriate gate.

**UNKNOWN semantics must be preserved across SQL, Java, alerting, and dashboards.** A system reporting 100% PASS merely because it dropped uncheckable cases is not a trustworthy quality measurement system.

## 8. Profiling Checklist Before Writing Any Complex Rule

### 8.1. Surveying Structure and Missingness Rates

For each dataset, the investigator must record:

| Check Group | Customer | Order | Payment |
|---|---|---|---|
| Physical rows | 12 | 18 | 23 |
| Null/blank keys? | C11 customer_id | O06 customer_id | No missing payment_id |
| Duplicate identities? | CU007 2 physical rows | ORD014 2 physical rows | PAY014 2 deliveries |
| Conversion errors? | C09 created_at | O07 amount; O12 time | P20 amount |
| Numeric bounds/ranges | No monetary field | −500 to 300000 among parseable values | −500 to 200000 among parseable values, excluding USD semantics |
| Categorical status | ACTIVE/INACTIVE | CONFIRMED/CANCELLED/DRAFT | SUCCESS/FAILED/REFUNDED |
| Currency | Not applicable | VND/USD | VND/USD |
| Parent references | Identity master self-scope | Customer | Order |
| Cross-row invariants | Unique customer identity | Unique order ID, status chronology | Unique payment ID, aggregation by Order |
| Business time | Created_at | Order_at | Payment_at, deadline/late |
| Additional authority | CRM/MDM, identity verification | Contract/order service | Settlement ledger/PSP |

**Warning about min/max:** Minimum/maximum values are only meaningful over **the parseable subset**, with uniform units and defined filters. Taking `min(gross_amount)` after excluding `12x00` without disclosing conversion coverage can make the report look artificially clean. Never sum USD and VND as the same quantity to compute averages.

### 8.2. Domain-Specific Statistics Instead of a Single Global Rate

For Customer, check distribution by `country`, `status`, email missing/invalid rates, distinct ID, source version, and age. For Order, check amount by status, currency, customer key, order time, number of Orders per Customer, and duplicate keys. For Payment, check status, payment count per Order, Order→Payment latency, currency, amount, orphans, refunds, and duplicate deliveries.

**Counter-example:** A `status` field has 100% of values parseable as `String`, yet a `SUCCESS` row in Payment references a `DRAFT` Order. The defect is **cross-entity consistency**, not a String parser failure.

### 8.3. Missing, Zero, Negative, and Invalid Text

For `gross_amount_text`:

- `NULL`, `""`, whitespace-only: **missing/blank**.
- `"12x00"`: **conversion/representation invalid**; cannot evaluate `gross>0`.
- `"-500"` or `"0"`: **typed value can be created**, but FAILS the positive amount rule.
- `"300000"`: typed and positive, but still depends on currency, Order status, and payment reconciliation.
- `"200000"` with currency USD: must not be added into VND revenue.
- `"9223372036854775808"` (extended scenario): integer syntax may be valid, yet overflows signed 64-bit; do not turn a Long parser error into a business upper-limit FAIL.

**Layered counting:** If an Order has an invalid amount, that is **one Order with a conversion finding**; rules using amount have `NOT_EVALUATED_DEPENDENCY`. If an Order has both USD currency and a null Customer ID, those can be **two independent findings**, yet still one affected logical Order.

## 9. Data Closure Rules and Conditions Prohibiting a PASS Declaration

### 9.1. Source Manifest and Reconcilability

Assume the three raw tables have been closed by the publisher and carry source snapshot IDs:

~~~text
CUSTOMER_SNAPSHOT = CUST-20261210-01 (CLOSED / EXHAUSTIVE)
ORDER_SNAPSHOT    = ORD-20261210-01  (CLOSED / EXHAUSTIVE)
PAYMENT_SNAPSHOT  = PAY-20261210-01  (CLOSED / EXHAUSTIVE)
BUSINESS_DAY      = 2026-12-09 Asia/Ho_Chi_Minh
RULE_POLICY       = DQ-INTEGRATED-V1
EVALUATION_RUN    = RUN-20261210-01
~~~

These are **assumed fixture labels**, not proof that production is closed. In a real system, every manifest must contain **expected partitions, count/key coverage, close/watermark evidence, and owner**.

Specifically, if the Customer source is not CLOSED, CU999 cannot be confirmed permanently non-existent; if the Payment source is not CLOSED, an Order cannot be concluded to have no Payment; partial ingestion will cause **false missing** findings.

### 9.2. Three Outcome Layers to Keep Separate

| Layer | Example Statuses | Must Not Infer |
|---|---|---|
| **Parsing/representation** | `PARSED, MISSING, INVALID_TEXT, INVALID_DATE, OVERFLOW` | PARSED does not mean BUSINESS_PASS |
| **Data quality rule** | `PASS, FAIL, UNKNOWN, NOT_EVALUATED` | UNKNOWN does not mean FAIL/PASS |
| **Rule execution/publication** | `COMPLETED, TIMEOUT, PARTIAL, HOLD, PROVISIONAL, FINAL` | TIMEOUT does not mean bad data |

When `Customer.created_at` is invalid, `Order.customer_created_before_order` cannot yet have PASS/FAIL. However, `Order.customer_id` has a nonblank value and a physical parent match, so **physical reference presence** still has separate evidence.

### 9.3. Dependency Diagram

~~~mermaid
flowchart TD
 R["Raw input"] --> N["Presence + lexical parsing"]
 N --> T["Typed values"]
 T --> B["Single-row business rules"]
 T --> X["As-of / chronology"]
 R --> K["Identity keys + source versions"]
 K --> J["Customer→Order→Payment joins"]
 J --> X
 B --> S["Payment status & currency"]
 J --> S
 S --> A["Paid sum by canonical Order"]
 A --> F["Reconciliation vs gross amount"]
 B --> F
 X --> G["DQ status & coverage"]
 F --> G
 G --> P["Publish / quarantine / correction"]
~~~

When a parent rule is incomplete, only rules **dependent on that parent** become UNKNOWN; independent rules such as amount text conversion can still run. Avoid both extremes: **halting all checks when one field fails**, or **marking FAIL on all rules despite missing inputs**.

## 10. Rule Catalog for the Practice Case

| Rule ID | Dimension | Unit | Predicate / Semantics |
|---|---|---|---|
| `CUST-ID-REQ` | Completeness | Customer raw row | customer_id nonblank |
| `CUST-ID-UNIQUE` | Uniqueness | Customer business ID | Exactly one canonical identity per key |
| `CUST-EMAIL-REQ` | Completeness | Customer row | email required |
| `CUST-EMAIL-FMT` | Validity | Present Customer email | Meets approved format policy (does not prove mailbox exists) |
| `CUST-COUNTRY` | Validity/domain | Customer row | country allowed per VN-only source |
| `CUST-CREATED-PARSE` | Validity | Customer row | created_at has timezone, is a valid date |
| `ORDER-ID-UNIQUE` | Uniqueness | Order business ID | No conflicting duplicate; exact retry linked with lineage |
| `ORDER-CUST-REQ` | Completeness | CONFIRMED Order | Customer key nonblank |
| `ORDER-CUST-REF` | Referential | CONFIRMED Order with key | Physical customer exists in authoritative snapshot |
| `ORDER-CUST-ACTIVE` | Referential/business | Order with resolved parent | Parent ACTIVE at order time |
| `ORDER-CUST-TIME` | Temporal consistency | Order + valid parent created_at | Customer created_at ≤ order_at |
| `ORDER-AMT-PARSE` | Validity | Order raw row | VND integer text → long/BIGINT |
| `ORDER-AMT-POS` | Business validity | CONFIRMED Order with typed amount | amount>0 |
| `ORDER-CURRENCY` | Business validity | CONFIRMED Order | currency VND |
| `ORDER-TIME-PARSE` | Validity | Order raw row | Valid ISO offset timestamp |
| `PAY-ID-UNIQUE` | Uniqueness | Payment business ID | Each logical payment has one canonical payload/version |
| `PAY-ORDER-REF` | Referential | Payment with order_id | Order exists by key and snapshot |
| `PAY-ORDER-STATUS` | Consistency | SUCCESS Payment | Order in eligible status to receive payment, e.g. CONFIRMED |
| `PAY-AMT-PARSE` | Validity | Payment raw row | amount text parseable; does not mask FAILED |
| `PAY-AMT-POS` | Business validity | SUCCESS Payment with typed amount | amount>0 |
| `PAY-CURRENCY` | Business validity | SUCCESS Payment | currency VND |
| `PAY-TIME-PARSE` | Validity | Payment raw row | Timestamp with valid offset |
| `PAY-AFTER-ORDER` | Temporal consistency | Payment+Order time parsed | payment_at≥order_at, barring exception policy |
| `PAY-WITHIN-SLA` | Timeliness | SUCCESS + valid times | payment_at−order_at ≤10 minutes |
| `ORDER-PAID-SUM` | Consistency/accuracy proxy | Confirmed logical Order | SUM SUCCESS VND canonical payments vs gross |
| `LEDGER-ACCURACY` | Accuracy | Payment + external authority | Compare amount/status against real settlement ledger |
| `DQ-COVERAGE` | Evaluation completeness | Rule×eligible cohort | Completed checks / planned checks |

**Do not replace `LEDGER-ACCURACY` with `ORDER-PAID-SUM`.** Two tables emitted by the same producer may match each other while both being wrong compared to actual funds; that is internal consistency, not accuracy backed by an independent authority.

### 10.1. Applicability and Non-Rigid Severity

`ORDER-AMT-POS` applies only to CONFIRMED in this fixture. ORD011 CANCELLED is not an error merely because it has no SUCCESS payments; ORD017 DRAFT is the subject of **the Payment status rule**, not counted in confirmed revenue. A DRAFT Order having `gross_amount_text` can still undergo raw profiling like other Orders.

Errors affecting settlement, identity, or financial reporting may result in **HOLD/QUARANTINE** based on risk. An invalid email format may only be a warning, whereas a missing customer key on a payment requiring identity verification can be critical. Never infer severity solely from error counts.

### 10.2. Distinguishing Coverage and Quality

For example, with `ORDER-AMT-POS`: there are 16 **physical CONFIRMED rows**, but two ORD014 rows are exact duplicates. Once canonicalized to 15 **logical CONFIRMED Orders**, there are **14 parseable order amounts** and **1 conversion error** (ORD007), with two amounts **≤0** (ORD008, ORD013).

\[
\mathrm{AmountParseCoverage}=\frac{14}{15}\approx93{,}33\%.
\]

\[
\mathrm{NonPositiveAmongParsed}=\frac{2}{14}\approx14{,}29\%.
\]

\[
\mathrm{KnownPositiveAmongAllConfirmed}
=\frac{12}{15}=80\%.
\]

These three ratios answer **three different questions**. Do not convert ORD007 into an amount business FAIL when no typed number exists; do not use the 16 physical rows denominator if the metric is declared for the logical Order population of 15.

## 11. Referential Checking Model: Physical Match, ACTIVE, and Chronology

### 11.1. Count More Than a Single Boolean EXISTS

For special Orders:

| Order | Child key | Physical Customer rows | ACTIVE physical rows | Temporal evidence | Specific Conclusion |
|---|---|---:|---:|---|---|
| ORD004 | CU004 | 1 | **0** | Valid parent timestamp | `PARENT_INACTIVE` |
| ORD005 | CU999 | **0** | 0 | No parent | `ORPHAN_NO_PARENT` |
| ORD006 | blank | N/A | N/A | No lookup | `MISSING_CHILD_KEY` |
| ORD009 | CU007 | **2** | **2** | Both created 04/12 | `AMBIGUOUS_PARENT` |
| ORD015 | CU010 | 1 | 1 | Created 10/12, Order 09/12 | `CUSTOMER_CREATED_AFTER_ORDER` |
| ORD016 | CU008 | 1 | 1 | Created_at unparseable | `TEMPORAL_REFERENCE_NOT_EVALUATED` |

Other Orders have a physical parent, yet one should not declare full identity verification PASS solely based on `customer_id`. CU003 has an invalid email, CU005 a missing email, and CU006 country XX: those are **Customer-level findings**, which do not automatically make the Order foreign key an orphan.

### 11.2. Dependency Direction Between Order and Payment

If `PAY018.order_id=ORD999` and the Order source is CLOSED, that is a **payment orphan**. If the Payment arrived while the Order source is still OPEN, it can only be labeled **reference not ready**. If a Payment references ORD014 which has two exact duplicate raw Order rows, a direct JOIN produces two matches but **there are not necessarily two business Orders**; the canonical order must be confirmed. If duplicate Orders have differing amounts, escalate to `AMBIGUOUS_ORDER_REFERENCE`, never using MAX/LIMIT.

### 11.3. Do Not Equate Physical FK With Business Truth

A database can enforce a foreign key from Order to Customer if both tables live in the same DB and have a unique key. However, **an FK only guarantees key existence in the constrained table**, not that the Customer is ACTIVE, valid at Order time, represents the real person, or matches an external snapshot. For multi-source, batch/stream, and SCD2 data, additional DQ rules beyond physical FKs are required.

## 12. Order–Payment Reconciliation and Timing Issues

### 12.1. Selecting the Right Payment Subset to Sum

In the fixture:

\[
\mathrm{PaidSignalSum(order)}=
\sum_{\substack{\text{logical Payment}\\status=\text{SUCCESS}\\currency=\text{VND}\\amount>0}}
\mathrm{amount}.
\]

This is a **paid signal from a simulated source**, not settlement backed by bank documents. You must also retain:

- **SUCCESS records failing quality** (amount≤0, USD, orphan, DRAFT) in the evidence ledger, never silently deleting them to declare all payment quality PASS.
- **FAILED/REFUNDED** in a separate stream, never summing them into SUCCESS by default. REFUNDED requires determining sign conventions and linking reversals to compute **net revenue**.
- **Duplicate deliveries** deduplicated by payment identity/version/hash with evidence, without multiplying funds.
- **Late SUCCESS** after deadline recorded separately, with an as-of cutoff and restatement policy; do not automatically classify all late payments as lost or wrong money.

### 12.2. Orders With Straightforward Reconciliation

| Order | Gross typed / currency | SUCCESS logical payments | Corresponding Sum | Scoped Conclusion |
|---|---|---|---:|---|
| ORD001 | 120000 VND | PAY001 | 120000 | Matches; FAILED payments not summed |
| ORD002 | 250000 VND | PAY002 + PAY003 | **250000** within SLA | Matches within SLA, but PAY020 arrives later |
| ORD003 | 70000 VND | PAY004 | 70000 | Amount matches; customer email invalid separately |
| ORD004 | 80000 VND | PAY005 | 80000 | Amount matches; Customer INACTIVE |
| ORD005 | 99000 VND | PAY006 | 99000 | Amount matches; Customer CU999 orphan |
| ORD006 | 50000 VND | PAY007 | 50000 | Amount matches; missing Customer ID |
| ORD007 | **INVALID amount** | PAY008=12000 | N/A | Cannot conclude paid in full/short |
| ORD008 | **−500 VND** | PAY009=−500 | N/A | Both Order and Payment amounts non-positive |
| ORD009 | 50000 VND | PAY010=50000 | 50000 | Amount matches; CU007 ambiguous |
| ORD010 | **200000 USD** | PAY011=200000 USD | Outside VND report | Do not sum USD as VND |
| ORD012 | 40000 VND | PAY012=40000 | 40000 | Amount matches; Order time invalid |
| ORD013 | **0 VND** | PAY013=0 | N/A | Do not treat "0=0" as Quality PASS |
| ORD014 | 150000 VND | PAY014=150000 | 150000 | Matches only after canonicalizing both Order and Payment |
| ORD015 | 90000 VND | PAY015=90000 | 90000 | Amount matches; Customer created after Order |
| ORD016 | 110000 VND | PAY016=110000 | 110000 | Amount matches; chronology not yet verifiable |

**"Amount matches" in the table is not a global PASS conclusion.** An Order can match in total yet have wrong Customer, currency, time, or status. This is a classic illustration of distinct quality dimensions.

### 12.3. Pay-Late and Double Counting With ORD002

~~~text
Order ORD002 gross amount       = 250000 VND
Payment PAY002 (09:15)          = 100000 VND
Payment PAY003 (09:18)          = 150000 VND
Paid within 10-minute SLA       = 250000 VND
Payment PAY020 (next day 10:00) =  40000 VND
All SUCCESS logical payments    = 290000 VND
Difference to gross             = +40000 VND
~~~

Note that **individual Payment SLA** and **total paid within window** are two different checks. PAY020 is a paid signal arriving about **24 hours 50 minutes** after the Order. If the contract only allows collection within 10 minutes, this may be an overpayment or duplicate business action; if a valid supplemental customer payment occurred, it may be a correction/adjustment. Do not guess the cause. **Settlement ledger and payment authority** must confirm the final financial state.

### 12.4. Two Questions at Two Different Points in Time

**At period-end cutoff**: "According to the closed source when publishing the 09/12 report, was ORD002 recorded as having collected the full 250000?" It can PASS with the first two payments and complete coverage.

**After PAY020 occurs on 10/12**: "Does the new 40000 impact ORD002, why, and is it allowed into the old report or must a correction be recorded?" This is a problem of **timeliness, reconciliation, versioning, and restatement**, never silently mutating historical tables without notification.

## 13. PostgreSQL: Creating Raw Customer, Order, and Payment As-Is

The SQL queries in the following sections are **hands-on exercises for PostgreSQL**. Run them in **the same session** so `TEMP TABLE` and `TEMP VIEW` objects persist; you can run them in a sandbox DB with permissions to create temporary objects. **Do not run directly on production**, and no permissions to modify any business tables are required.

### 13.1. Raw Customer Table

~~~sql
CREATE TEMP TABLE dq_ip_customers (
    customer_row_id TEXT PRIMARY KEY,
    customer_id TEXT,
    email TEXT,
    country_code TEXT,
    customer_status TEXT NOT NULL,
    created_at_text TEXT,
    source_snapshot_id TEXT NOT NULL
        DEFAULT 'CUST-20261210-01'
);

INSERT INTO dq_ip_customers (
    customer_row_id,customer_id,email,country_code,
    customer_status,created_at_text
) VALUES
('C01','CU001','an@example.test','VN','ACTIVE',
 '2026-12-01T08:00:00+07:00'),
('C02','CU002','binh@example.test','VN','ACTIVE',
 '2026-12-02T08:00:00+07:00'),
('C03','CU003','chi.example.test','VN','ACTIVE',
 '2026-12-03T08:00:00+07:00'),
('C04','CU004','dung@example.test','VN','INACTIVE',
 '2026-12-03T08:00:00+07:00'),
('C05','CU005',NULL,'VN','ACTIVE',
 '2026-12-03T09:00:00+07:00'),
('C06','CU006','em@example.test','XX','ACTIVE',
 '2026-12-03T10:00:00+07:00'),
('C07','CU007','phuong@example.test','VN','ACTIVE',
 '2026-12-04T08:00:00+07:00'),
('C08','CU007','phuong2@example.test','VN','ACTIVE',
 '2026-12-04T08:00:00+07:00'),
('C09','CU008','gia@example.test','VN','ACTIVE',
 '2026-02-30T09:00:00+07:00'),
('C10','CU009','han@example.test','VN','ACTIVE',
 '2026-12-05T08:00:00+07:00'),
('C11','   ','noid@example.test','VN','ACTIVE',
 '2026-12-05T09:00:00+07:00'),
('C12','CU010','kiet@example.test','VN','ACTIVE',
 '2026-12-10T08:00:00+07:00');
~~~

`customer_row_id` represents the physical source row; **do not place `UNIQUE(customer_id)`** on the raw table because the goal is to **observe** C07/C08 sharing the same ID. Only a verified canonical table is suitable for enforcing business-key constraints per policy.

### 13.2. Raw Order Table

~~~sql
CREATE TEMP TABLE dq_ip_orders (
    order_row_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL,
    customer_id TEXT,
    order_at_text TEXT,
    gross_amount_text TEXT,
    currency TEXT,
    order_status TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL
        DEFAULT 'ORD-20261210-01'
);

INSERT INTO dq_ip_orders (
    order_row_id,order_id,customer_id,
    order_at_text,gross_amount_text,currency,order_status
) VALUES
('O01','ORD001','CU001',
 '2026-12-09T09:00:00+07:00','120000','VND','CONFIRMED'),
('O02','ORD002','CU002',
 '2026-12-09T09:10:00+07:00','250000','VND','CONFIRMED'),
('O03','ORD003','CU003',
 '2026-12-09T09:20:00+07:00','70000','VND','CONFIRMED'),
('O04','ORD004','CU004',
 '2026-12-09T09:30:00+07:00','80000','VND','CONFIRMED'),
('O05','ORD005','CU999',
 '2026-12-09T09:40:00+07:00','99000','VND','CONFIRMED'),
('O06','ORD006','   ',
 '2026-12-09T09:45:00+07:00','50000','VND','CONFIRMED'),
('O07','ORD007','CU005',
 '2026-12-09T10:00:00+07:00','12x00','VND','CONFIRMED'),
('O08','ORD008','CU006',
 '2026-12-09T10:10:00+07:00','-500','VND','CONFIRMED'),
('O09','ORD009','CU007',
 '2026-12-09T10:20:00+07:00','50000','VND','CONFIRMED'),
('O10','ORD010','CU001',
 '2026-12-09T10:30:00+07:00','200000','USD','CONFIRMED'),
('O11','ORD011','CU002',
 '2026-12-09T10:40:00+07:00','300000','VND','CANCELLED'),
('O12','ORD012','CU001',
 '2026-02-30T12:00:00+07:00','40000','VND','CONFIRMED'),
('O13','ORD013','CU001',
 '2026-12-09T12:00:00+07:00','0','VND','CONFIRMED'),
('O14','ORD014','CU009',
 '2026-12-09T12:10:00+07:00','150000','VND','CONFIRMED'),
('O15','ORD014','CU009',
 '2026-12-09T12:10:00+07:00','150000','VND','CONFIRMED'),
('O16','ORD015','CU010',
 '2026-12-09T12:20:00+07:00','90000','VND','CONFIRMED'),
('O17','ORD016','CU008',
 '2026-12-09T13:00:00+07:00','110000','VND','CONFIRMED'),
('O18','ORD017','CU001',
 '2026-12-09T14:00:00+07:00','100000','VND','DRAFT');
~~~

The two physical rows O14/O15 share the same business fields in the fixture. In a real system, you must also compare `source_version`, `producer_event_id`, source manifest, and payload hash before merging. **Same `order_id` with different amount/status** must be a **conflicting duplicate**, never silently resolved with `MIN/MAX`.

### 13.3. Raw Payment Table

~~~sql
CREATE TEMP TABLE dq_ip_payments (
    payment_row_id TEXT PRIMARY KEY,
    payment_id TEXT NOT NULL,
    order_id TEXT,
    payment_at_text TEXT,
    amount_text TEXT,
    currency TEXT,
    payment_status TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL
        DEFAULT 'PAY-20261210-01'
);

INSERT INTO dq_ip_payments (
    payment_row_id,payment_id,order_id,
    payment_at_text,amount_text,currency,payment_status
) VALUES
('P01','PAY001','ORD001',
 '2026-12-09T09:05:00+07:00','120000','VND','SUCCESS'),
('P02','PAY002','ORD002',
 '2026-12-09T09:15:00+07:00','100000','VND','SUCCESS'),
('P03','PAY003','ORD002',
 '2026-12-09T09:18:00+07:00','150000','VND','SUCCESS'),
('P04','PAY004','ORD003',
 '2026-12-09T09:30:00+07:00','70000','VND','SUCCESS'),
('P05','PAY005','ORD004',
 '2026-12-09T09:35:00+07:00','80000','VND','SUCCESS'),
('P06','PAY006','ORD005',
 '2026-12-09T09:50:00+07:00','99000','VND','SUCCESS'),
('P07','PAY007','ORD006',
 '2026-12-09T09:50:00+07:00','50000','VND','SUCCESS'),
('P08','PAY008','ORD007',
 '2026-12-09T10:05:00+07:00','12000','VND','SUCCESS'),
('P09','PAY009','ORD008',
 '2026-12-09T10:15:00+07:00','-500','VND','SUCCESS'),
('P10','PAY010','ORD009',
 '2026-12-09T10:25:00+07:00','50000','VND','SUCCESS'),
('P11','PAY011','ORD010',
 '2026-12-09T10:35:00+07:00','200000','USD','SUCCESS'),
('P12','PAY012','ORD012',
 '2026-12-09T12:10:00+07:00','40000','VND','SUCCESS'),
('P13','PAY013','ORD013',
 '2026-12-09T12:05:00+07:00','0','VND','SUCCESS'),
('P14','PAY014','ORD014',
 '2026-12-09T12:20:00+07:00','150000','VND','SUCCESS'),
('P15','PAY014','ORD014',
 '2026-12-09T12:20:00+07:00','150000','VND','SUCCESS'),
('P16','PAY015','ORD015',
 '2026-12-09T12:25:00+07:00','90000','VND','SUCCESS'),
('P17','PAY016','ORD016',
 '2026-12-09T13:05:00+07:00','110000','VND','SUCCESS'),
('P18','PAY017','ORD017',
 '2026-12-09T14:05:00+07:00','100000','VND','SUCCESS'),
('P19','PAY018','ORD999',
 '2026-12-09T14:30:00+07:00','60000','VND','SUCCESS'),
('P20','PAY019','ORD001',
 '2026-12-09T09:07:00+07:00','abc','VND','FAILED'),
('P21','PAY020','ORD002',
 '2026-12-10T10:00:00+07:00','40000','VND','SUCCESS'),
('P22','PAY021','ORD001',
 '2026-12-09T09:08:00+07:00','20000','VND','FAILED'),
('P23','PAY022','ORD017',
 '2026-12-09T14:15:00+07:00','30000','VND','REFUNDED');
~~~

**Intentionally keeping `PAY019.amount_text='abc'` despite FAILED status:** raw profiling must catch the malformed text. However, the business rule **"SUCCESS amount must be positive"** does not apply to FAILED in this fixture, so parser error and business applicability are reported separately.

### 13.4. Confirming Exact Total Raw Rows

~~~sql
SELECT 'CUSTOMER' AS entity,COUNT(*) AS raw_rows
FROM dq_ip_customers
UNION ALL
SELECT 'ORDER',COUNT(*)
FROM dq_ip_orders
UNION ALL
SELECT 'PAYMENT',COUNT(*)
FROM dq_ip_payments
ORDER BY entity;
~~~

Expected:

~~~text
CUSTOMER | 12
ORDER    | 18
PAYMENT  | 23
~~~

If row counts do not match, stop and re-check the `INSERT` statements in the **temporary session**. Do not alter expected numbers to legitimize an incomplete source; in production compare against CLOSED source manifests.

## 14. PostgreSQL: Profiling Raw Keys, NULLs, Duplicates, and Statuses

### 14.1. Profiling Customer Without Dropping Raw Rows

~~~sql
SELECT
    COUNT(*) AS physical_rows,
    COUNT(*) FILTER (
      WHERE NULLIF(btrim(customer_id),'') IS NULL
    ) AS missing_customer_id_rows,
    COUNT(DISTINCT NULLIF(btrim(customer_id),''))
      AS distinct_nonblank_customer_ids,
    COUNT(*) FILTER (
      WHERE email IS NULL OR btrim(email)=''
    ) AS missing_email_rows,
    COUNT(*) FILTER (
      WHERE email IS NOT NULL AND btrim(email)<>''
        AND email !~
          '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$'
    ) AS malformed_email_rows,
    COUNT(*) FILTER (
      WHERE country_code IS DISTINCT FROM 'VN'
    ) AS country_outside_vn_rows,
    COUNT(*) FILTER (
      WHERE customer_status='INACTIVE'
    ) AS inactive_rows
FROM dq_ip_customers;
~~~

Expected:

~~~text
physical_rows                   = 12
missing_customer_id_rows        = 1
distinct_nonblank_customer_ids  = 10
missing_email_rows              = 1
malformed_email_rows            = 1
country_outside_vn_rows         = 1
inactive_rows                   = 1
~~~

PostgreSQL's `btrim` strips standard spaces by default, which does not necessarily match Java's `String.isBlank` across all Unicode whitespace. The golden fixture uses only ASCII spaces, so do not use this result to claim a comprehensive normalization policy. The email regex illustrates **shape validation** only; it does not confirm the mailbox exists or belongs to the right Customer.

### 14.2. Inspecting Duplicate Customer IDs

~~~sql
SELECT
    NULLIF(btrim(customer_id),'') AS customer_key,
    COUNT(*) AS physical_rows,
    COUNT(DISTINCT email) AS distinct_nonnull_emails,
    ARRAY_AGG(customer_row_id ORDER BY customer_row_id)
      AS source_row_ids
FROM dq_ip_customers
WHERE NULLIF(btrim(customer_id),'') IS NOT NULL
GROUP BY NULLIF(btrim(customer_id),'')
HAVING COUNT(*)>1;
~~~

Expected only `CU007` with **2 physical rows**, **2 distinct emails**, `{C07,C08}`. Because the emails differ and there is no correction/version authority, this is **AMBIGUOUS_CUSTOMER_IDENTITY**; you cannot simply use `ROW_NUMBER ORDER BY row_id` to pick an official Customer.

### 14.3. Surveying Order by Status and Duplicate Rows

~~~sql
SELECT
    order_status,
    COUNT(*) AS physical_rows,
    COUNT(DISTINCT order_id) AS distinct_order_ids
FROM dq_ip_orders
GROUP BY order_status
ORDER BY order_status;
~~~

Expected:

| Status | Physical | Distinct order IDs |
|---|---:|---:|
| CANCELLED | 1 | 1 |
| CONFIRMED | **16** | **15** |
| DRAFT | 1 | 1 |

~~~sql
SELECT order_id,COUNT(*) AS physical_rows,
       ARRAY_AGG(order_row_id ORDER BY order_row_id)
         AS rows
FROM dq_ip_orders
GROUP BY order_id
HAVING COUNT(*)>1;
~~~

Returns `ORD014: 2 rows O14/O15`. You must verify whether **canonical fields and source version** match, without deleting a row before recording duplicate evidence.

### 14.4. Profiling Payment and Statuses

~~~sql
SELECT
    payment_status,
    COUNT(*) AS physical_rows,
    COUNT(DISTINCT payment_id) AS distinct_payment_ids
FROM dq_ip_payments
GROUP BY payment_status
ORDER BY payment_status;
~~~

Expected:

| Payment status | Physical rows | Distinct payment IDs |
|---|---:|---:|
| FAILED | 2 | 2 |
| REFUNDED | 1 | 1 |
| SUCCESS | **20** | **19** |

~~~sql
SELECT payment_id,COUNT(*) AS deliveries,
       ARRAY_AGG(payment_row_id ORDER BY payment_row_id)
         AS source_rows
FROM dq_ip_payments
GROUP BY payment_id
HAVING COUNT(*)>1;
~~~

Returns `PAY014: 2 deliveries P14/P15`. **A duplicate payment ID with identical amount/status/timestamp** can be a retry, whereas differing payloads are a **conflicting duplicate**. `COUNT(DISTINCT payment_id)` does not replace canonical payload verification.

### 14.5. Group Counts Do Not Prove Accuracy

An Order with `status=CONFIRMED` and a valid amount can still have an invalid customer relationship; a Payment with `status=SUCCESS` may still be unsettled at the bank. SQL `GROUP BY` only describes observed data, not business truth. Every metric must state its **source authority**, or label it "source self-report" rather than "accuracy verified."

## 15. PostgreSQL: Maintaining a Conversion Error Ledger and Safe Typed Views for the Fixture

A SQL statement such as:

~~~sql
-- WRONG for raw datasets: fails the entire statement upon hitting O07.
SELECT order_id,gross_amount_text::BIGINT
FROM dq_ip_orders;
~~~

is not the right way to survey raw data because `'12x00'` cannot be cast. A dataset with timestamp Feb 30 cannot be unconditionally cast with `::timestamptz` either. A real system needs a **parser/validator layer** that persists per-row/field outcomes; downstream SQL uses only **confirmed typed values**.

### 15.1. Simulated Parse Error Ledger for the Four Bad Fields

In the fixture, **four physical rows have conversion errors**: Customer C09, Order O07/O12, and Payment P20. We load the **classified results under a standard policy** into a temporary evidence table:

~~~sql
CREATE TEMP TABLE dq_ip_parse_errors (
    entity_type TEXT NOT NULL,
    physical_row_id TEXT NOT NULL,
    field_name TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    parser_policy TEXT NOT NULL,
    PRIMARY KEY (entity_type,physical_row_id,field_name)
);

INSERT INTO dq_ip_parse_errors (
    entity_type,physical_row_id,field_name,
    reason_code,parser_policy
)
VALUES
('CUSTOMER','C09','created_at_text',
 'INVALID_OFFSET_DATETIME','STRICT_ISO_V1'),
('ORDER','O07','gross_amount_text',
 'INVALID_INTEGER_TEXT','ASCII_INTEGER_V1'),
('ORDER','O12','order_at_text',
 'INVALID_OFFSET_DATETIME','STRICT_ISO_V1'),
('PAYMENT','P20','amount_text',
 'INVALID_INTEGER_TEXT','ASCII_INTEGER_V1');
~~~

**Important to understand:** this parse ledger is **golden evidence for the synthetic fixture**, not the output of a general SQL parser running on arbitrary input. In production, Java 17 or a standardized parser must persist **versioned field-level outcomes**, and downstream SQL casts only raw fields marked `PARSED`. Never hardcode failing record IDs in production.

### 15.2. Customer View With Typed Timestamp Only on Parser-Cleared Rows

~~~sql
CREATE TEMP VIEW dq_ip_customers_typed AS
SELECT
    c.*,
    NULLIF(btrim(c.customer_id),'') AS customer_key,
    CASE
      WHEN e.physical_row_id IS NULL
        THEN c.created_at_text::TIMESTAMPTZ
      ELSE NULL::TIMESTAMPTZ
    END AS created_at,
    CASE
      WHEN e.physical_row_id IS NULL
        THEN 'PARSED'
      ELSE e.reason_code
    END AS created_parse_state
FROM dq_ip_customers AS c
LEFT JOIN dq_ip_parse_errors AS e
  ON e.entity_type='CUSTOMER'
 AND e.physical_row_id=c.customer_row_id
 AND e.field_name='created_at_text';
~~~

In the fixture, the view has **12 rows**, **11 parsed `created_at`**, and **1 parse error**. A row with `created_at IS NULL` could be **MISSING_REQUIRED_FIELD** or **INVALID_TEXT** depending on raw data and the ledger; `NULL` in a typed field is not a complete reason code.

### 15.3. Order View Separating Typed Amount and Typed Time

~~~sql
CREATE TEMP VIEW dq_ip_orders_typed AS
SELECT
    o.*,
    NULLIF(btrim(o.customer_id),'') AS customer_key,
    CASE
      WHEN money_error.physical_row_id IS NULL
        THEN o.gross_amount_text::BIGINT
      ELSE NULL::BIGINT
    END AS gross_amount_vnd_or_raw_unit,
    CASE
      WHEN time_error.physical_row_id IS NULL
        THEN o.order_at_text::TIMESTAMPTZ
      ELSE NULL::TIMESTAMPTZ
    END AS order_at,
    CASE
      WHEN money_error.physical_row_id IS NULL
        THEN 'PARSED'
      ELSE money_error.reason_code
    END AS amount_parse_state,
    CASE
      WHEN time_error.physical_row_id IS NULL
        THEN 'PARSED'
      ELSE time_error.reason_code
    END AS time_parse_state
FROM dq_ip_orders AS o
LEFT JOIN dq_ip_parse_errors AS money_error
  ON money_error.entity_type='ORDER'
 AND money_error.physical_row_id=o.order_row_id
 AND money_error.field_name='gross_amount_text'
LEFT JOIN dq_ip_parse_errors AS time_error
  ON time_error.entity_type='ORDER'
 AND time_error.physical_row_id=o.order_row_id
 AND time_error.field_name='order_at_text';
~~~

The column `gross_amount_vnd_or_raw_unit` is intentionally named so as **not to call USD "VND"**: when `currency='USD'`, the integer 200000 is merely an amount in raw USD units and must not be summed with VND. **Valid data type does not mean valid currency.**

Expected: **18 rows**, **17 parsed amounts**, **17 parsed times**; these counts are on physical Order rows. Across **15 logical confirmed Orders**, there are **14 parsed amounts** and **14 parsed order times** because exact duplicate O15 does not represent an additional business Order.

### 15.4. Typed Payment View

~~~sql
CREATE TEMP VIEW dq_ip_payments_typed AS
SELECT
    p.*,
    CASE
      WHEN money_error.physical_row_id IS NULL
        THEN p.amount_text::BIGINT
      ELSE NULL::BIGINT
    END AS payment_amount_raw_unit,
    p.payment_at_text::TIMESTAMPTZ AS payment_at,
    CASE
      WHEN money_error.physical_row_id IS NULL
        THEN 'PARSED'
      ELSE money_error.reason_code
    END AS amount_parse_state
FROM dq_ip_payments AS p
LEFT JOIN dq_ip_parse_errors AS money_error
  ON money_error.entity_type='PAYMENT'
 AND money_error.physical_row_id=p.payment_row_id
 AND money_error.field_name='amount_text';
~~~

All 23 payment timestamps in the fixture are valid ISO offset strings. `amount_text='abc'` in P20 is guarded by the evidence ledger so the view **never casts the invalid string**. Expected **23 rows, 22 parsed amounts, 1 invalid**. Across 22 logical payments after canonicalization, **21 amounts are parsed**.

### 15.5. Counting Conversion Coverage Without Turning Errors Into 0

~~~sql
SELECT
    COUNT(*) AS physical_order_rows,
    COUNT(*) FILTER (
      WHERE amount_parse_state='PARSED'
    ) AS parsed_amount_rows,
    COUNT(*) FILTER (
      WHERE time_parse_state='PARSED'
    ) AS parsed_time_rows
FROM dq_ip_orders_typed;

SELECT
    COUNT(*) AS physical_payment_rows,
    COUNT(*) FILTER (
      WHERE amount_parse_state='PARSED'
    ) AS parsed_amount_rows
FROM dq_ip_payments_typed;
~~~

Expected Order `18/17/17`, Payment `23/22`. Do not write `COALESCE(gross_amount_vnd_or_raw_unit,0)` to "enable aggregation," because that turns unparseable O07 into a fake 0-amount Order and triggers a business finding with no evidence.

### 15.6. Limitations That Must Be Stated Explicitly

- PostgreSQL `::TIMESTAMPTZ` may differ from Java `OffsetDateTime.parse` in accepted lexical formats and timezone settings. Use only typed values certified by a shared parser contract, or verify parity with golden fixtures.
- A `CASE` selecting casts via a ledger here depends on the ledger being **complete, non-stale, and matching the input snapshot**. If the parser ledger misses an error row, the query can still fail; that is an evaluation execution/coverage issue, not an excuse to catch-all and mark every record invalid.
- Source rows with NULL/blank do not appear among the four parse errors because the fixture has no missing required numeric/time values. In production, separate **MISSING_REQUIRED_FIELD** from `INVALID_INTEGER_TEXT`/`INVALID_OFFSET_DATETIME`.
- If a long integer is lexically valid in digits yet overflows signed 64-bit, SQL casting can still fail; the parser must classify overflow before typed writes.
- Even when a typed amount parses, `currency='USD'` excludes the amount from VND aggregation; no spontaneous currency conversion is allowed.
- Do not treat a valid `created_at` as a verified customer identity. Parsing and authority are two separate layers.

## 16. PostgreSQL: Canonicalize Only When Duplicate Payloads Are Proven Identical

### 16.1. Proving a Business Key Does Not Have Conflicting Payloads

~~~sql
CREATE TEMP VIEW dq_ip_order_identity_profile AS
SELECT
    order_id,
    COUNT(*) AS physical_rows,
    COUNT(DISTINCT (
       customer_id,order_at_text,gross_amount_text,
       currency,order_status,source_snapshot_id
    )) AS distinct_payloads
FROM dq_ip_orders
GROUP BY order_id;

CREATE TEMP VIEW dq_ip_payment_identity_profile AS
SELECT
    payment_id,
    COUNT(*) AS delivery_rows,
    COUNT(DISTINCT (
       order_id,payment_at_text,amount_text,
       currency,payment_status,source_snapshot_id
    )) AS distinct_payloads
FROM dq_ip_payments
GROUP BY payment_id;
~~~

In the fixture:

- `ORD014` has `physical_rows=2`, `distinct_payloads=1`.
- `PAY014` has `delivery_rows=2`, `distinct_payloads=1`.
- All other keys have one row and one payload variant.

**Warning:** Composite row equality in PostgreSQL follows SQL semantics across the listed columns; **a duplicate is considered exact only when every field distinguishing a canonical business event is included**, including `source_version` or `producer_event_id` if required by the contract. If two events share an ID with differing payload fields, `distinct_payloads>1` and you must **HOLD identity**; never arbitrarily pick first/last/max.

### 16.2. Canonical Order View (Only After Conflict Guard)

~~~sql
CREATE TEMP VIEW dq_ip_orders_canonical AS
WITH ranked AS (
    SELECT
      t.*,
      i.physical_rows,
      i.distinct_payloads,
      ROW_NUMBER() OVER (
        PARTITION BY t.order_id
        ORDER BY t.order_row_id
      ) AS rn
    FROM dq_ip_orders_typed AS t
    JOIN dq_ip_order_identity_profile AS i
      ON i.order_id=t.order_id
)
SELECT *
FROM ranked
WHERE rn=1
  AND distinct_payloads=1;
~~~

### 16.3. Canonical Payment View

~~~sql
CREATE TEMP VIEW dq_ip_payments_canonical AS
WITH ranked AS (
    SELECT
      t.*,
      i.delivery_rows,
      i.distinct_payloads,
      ROW_NUMBER() OVER (
        PARTITION BY t.payment_id
        ORDER BY t.payment_row_id
      ) AS rn
    FROM dq_ip_payments_typed AS t
    JOIN dq_ip_payment_identity_profile AS i
      ON i.payment_id=t.payment_id
)
SELECT *
FROM ranked
WHERE rn=1
  AND distinct_payloads=1;
~~~

Expected:

~~~sql
SELECT
  (SELECT COUNT(*) FROM dq_ip_orders) AS order_physical,
  (SELECT COUNT(*) FROM dq_ip_orders_canonical) AS order_logical,
  (SELECT COUNT(*) FROM dq_ip_orders_canonical
   WHERE order_status='CONFIRMED') AS confirmed_logical,
  (SELECT COUNT(*) FROM dq_ip_payments) AS payment_physical,
  (SELECT COUNT(*) FROM dq_ip_payments_canonical) AS payment_logical,
  (SELECT COUNT(*) FROM dq_ip_payments_canonical
   WHERE payment_status='SUCCESS') AS success_logical;
~~~

~~~text
order_physical=18
order_logical=17
confirmed_logical=15
payment_physical=23
payment_logical=22
success_logical=19
~~~

### 16.4. Invariant Against Masking Conflicts

~~~sql
SELECT order_id,physical_rows,distinct_payloads
FROM dq_ip_order_identity_profile
WHERE distinct_payloads>1;

SELECT payment_id,delivery_rows,distinct_payloads
FROM dq_ip_payment_identity_profile
WHERE distinct_payloads>1;
~~~

The fixture returns **0 rows** on both queries. However, do not **assume** this holds on other datasets. If a conflict occurs, `dq_ip_*_canonical` excludes that key and must record **CONFLICTING_DUPLICATE/NOT_EVALUATED** rather than silently dropping the entity from the denominator. Canonicalization must include a **coverage report**:

~~~sql
SELECT
    (SELECT COUNT(DISTINCT order_id) FROM dq_ip_orders)
      AS distinct_order_keys,
    (SELECT COUNT(*) FROM dq_ip_orders_canonical)
      AS canonicalized_order_keys,
    (SELECT COUNT(*) FROM dq_ip_order_identity_profile
     WHERE distinct_payloads>1)
      AS conflicting_order_keys;
~~~

Expected `17,17,0`. When conflicts exist, downstream denominators must explicitly report **unresolved keys**, never labeling the remainder 100% source completeness.

### 16.5. Why Not Canonicalize Customer CU007?

Customer rows C07/C08 share `customer_id` but have **different emails**, so there is insufficient evidence whether this is a delivery retry, an approved update, or two entities mistakenly assigned the same ID. `dq_ip_customers_typed` intentionally preserves **both rows** so the referential check detects `2 ACTIVE candidates` for ORD009. Picking one would create a **false PASS** for Customer uniqueness and lose the clue needed to fix the source.

## 17. PostgreSQL: Order → Customer Reference With Full Scope and Clear Semantics

### 17.1. Counting Parent Candidates Without Multiplying Order Rows

~~~sql
CREATE TEMP VIEW dq_ip_order_customer_eval AS
SELECT
    o.order_id,
    o.customer_key,
    o.order_status,
    o.order_at,
    o.time_parse_state,
    refs.physical_parents,
    refs.active_parents,
    refs.invalid_parent_dates,
    refs.active_created_at,
    CASE
      WHEN o.customer_key IS NULL
        THEN 'MISSING_CHILD_KEY'
      WHEN refs.physical_parents=0
        THEN 'ORPHAN_NO_PARENT'
      WHEN refs.active_parents=0
        THEN 'PARENT_INACTIVE'
      WHEN refs.active_parents>1
        THEN 'AMBIGUOUS_PARENT'
      WHEN o.order_at IS NULL
        THEN 'ORDER_TIME_NOT_EVALUATED'
      WHEN refs.invalid_parent_dates>0
        THEN 'PARENT_TIME_NOT_EVALUATED'
      WHEN refs.active_created_at>o.order_at
        THEN 'CUSTOMER_CREATED_AFTER_ORDER'
      ELSE 'PASS'
    END AS relationship_outcome
FROM dq_ip_orders_canonical AS o
LEFT JOIN LATERAL (
    SELECT
       COUNT(*) AS physical_parents,
       COUNT(*) FILTER (
         WHERE c.customer_status='ACTIVE'
       ) AS active_parents,
       COUNT(*) FILTER (
         WHERE c.customer_status='ACTIVE'
           AND c.created_parse_state<>'PARSED'
       ) AS invalid_parent_dates,
       MAX(c.created_at) FILTER (
         WHERE c.customer_status='ACTIVE'
       ) AS active_created_at
    FROM dq_ip_customers_typed AS c
    WHERE c.customer_key=o.customer_key
) AS refs ON TRUE
WHERE o.order_status='CONFIRMED';
~~~

`LEFT JOIN LATERAL` returns one aggregated row per canonical Order, even when **no Customer exists**, avoiding duplicating Order rows for CU007. **Order-time** and **Customer-time** are separate checks: if the order timestamp is invalid, chronology cannot be evaluated even though physical/ACTIVE candidates are still observable.

In a real system, you must add `tenant_id,identity_namespace,reference_snapshot_id,valid_from,valid_to` and a source readiness gate. The fixture has one tenant and one Customer status snapshot assumed **meaningful as-of**; production must not use "current" status to score historical records without effective-time records.

### 17.2. Referential/Chronology Outcome Distribution

~~~sql
SELECT relationship_outcome,
       COUNT(*) AS confirmed_logical_orders
FROM dq_ip_order_customer_eval
GROUP BY relationship_outcome
ORDER BY relationship_outcome;
~~~

Expected:

| Outcome | Logical confirmed Orders | Example |
|---|---:|---|
| PASS | **8** | ORD001, ORD002, ORD003, ORD007, ORD008, ORD010, ORD013, ORD014 |
| MISSING_CHILD_KEY | 1 | ORD006 |
| ORPHAN_NO_PARENT | 1 | ORD005 |
| PARENT_INACTIVE | 1 | ORD004 |
| AMBIGUOUS_PARENT | 1 | ORD009 |
| ORDER_TIME_NOT_EVALUATED | 1 | ORD012 |
| PARENT_TIME_NOT_EVALUATED | 1 | ORD016 |
| CUSTOMER_CREATED_AFTER_ORDER | 1 | ORD015 |
| **Total** | **15** | One terminal relationship outcome per Order |

Note that `ORD007` has relationship PASS yet **invalid amount text**; `ORD008` has relationship PASS yet **negative amount**; `ORD010` has relationship PASS yet **USD currency**. Never confuse relationship PASS with **overall Order PASS**.

### 17.3. Physical Orphan Using NOT EXISTS

~~~sql
SELECT o.order_id,o.customer_key
FROM dq_ip_orders_canonical AS o
WHERE o.order_status='CONFIRMED'
  AND o.customer_key IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM dq_ip_customers_typed AS c
      WHERE c.customer_key=o.customer_key
  );
~~~

Expected only `ORD005/CU999`. `ORD006` is missing a child key so it is not counted as a strict orphan; `ORD004` has an inactive Customer, and `ORD009` has two parent rows: neither is **physically missing a parent**.

### 17.4. Detecting Missing Child Separately

~~~sql
SELECT order_id,customer_id
FROM dq_ip_orders_canonical
WHERE order_status='CONFIRMED'
  AND customer_key IS NULL;
~~~

Expected `ORD006`. If a source uses the literal string `'NULL'` instead of SQL NULL, a separate representation policy is required; `btrim` will not turn that string into NULL.

### 17.5. Separating Customer Row Quality From Order Relation Quality

The following SQL finds only Orders referencing a Customer with a missing or badly formatted email:

~~~sql
SELECT DISTINCT
    o.order_id,c.customer_key,c.customer_row_id,
    c.email
FROM dq_ip_orders_canonical AS o
JOIN dq_ip_customers_typed AS c
  ON c.customer_key=o.customer_key
WHERE o.order_status='CONFIRMED'
  AND (
       c.email IS NULL OR btrim(c.email)=''
       OR c.email !~
       '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$'
  )
ORDER BY o.order_id,c.customer_row_id;
~~~

Expected `ORD003→C03` (malformed email) and `ORD007→C05` (missing email). A **Customer email finding** may affect contact reliability, yet does not mean the Order lacks a Customer reference. If accuracy/identity verification is a critical requirement, a different authority is needed.

## 18. PostgreSQL: Checking Payment → Order Without Inflating Payment Counts

### 18.1. Having an Order Parent Does Not Guarantee a Valid Order

~~~sql
CREATE TEMP VIEW dq_ip_payment_order_eval AS
SELECT
    p.payment_id,
    p.order_id,
    p.payment_status,
    p.payment_amount_raw_unit,
    p.amount_parse_state,
    p.currency AS payment_currency,
    p.payment_at,
    o.order_status,
    o.order_at,
    o.gross_amount_vnd_or_raw_unit,
    CASE
      WHEN o.order_id IS NULL
        THEN 'ORPHAN_ORDER'
      WHEN p.payment_status='SUCCESS'
       AND o.order_status<>'CONFIRMED'
        THEN 'SUCCESS_ON_UNCONFIRMED_ORDER'
      ELSE 'REFERENCE_OR_STATUS_OK'
    END AS reference_status_outcome,
    CASE
      WHEN o.order_id IS NULL
        THEN 'NOT_EVALUATED_NO_ORDER'
      WHEN o.order_at IS NULL
        THEN 'NOT_EVALUATED_ORDER_TIME'
      WHEN p.payment_at<o.order_at
        THEN 'PAYMENT_BEFORE_ORDER'
      WHEN p.payment_status<>'SUCCESS'
        THEN 'NOT_APPLICABLE_NON_SUCCESS'
      WHEN o.order_status<>'CONFIRMED'
        THEN 'NOT_APPLICABLE_NON_CONFIRMED'
      WHEN p.payment_at-o.order_at
           > INTERVAL '10 minutes'
        THEN 'LATE_AFTER_SLA'
      ELSE 'WITHIN_SLA'
    END AS timing_outcome
FROM dq_ip_payments_canonical AS p
LEFT JOIN dq_ip_orders_canonical AS o
  ON o.order_id=p.order_id;
~~~

**Details to read:** The query preserves `PAY018` even without an Order because it uses `LEFT JOIN` and parent-null classification. `PAY014` joins to **one canonical Order ORD014** after duplicate verification, without multiplying Payments. Time comparison uses `TIMESTAMPTZ` with offset, never `substring` on raw text.

### 18.2. Referential and Status Cases

~~~sql
SELECT
    reference_status_outcome,
    COUNT(*) AS logical_payments
FROM dq_ip_payment_order_eval
GROUP BY reference_status_outcome
ORDER BY reference_status_outcome;
~~~

Expected:

~~~text
ORPHAN_ORDER                      = 1  (PAY018)
SUCCESS_ON_UNCONFIRMED_ORDER      = 1  (PAY017)
REFERENCE_OR_STATUS_OK            = 20
TOTAL                             = 22
~~~

`PAY022` is REFUNDED on DRAFT ORD017; the fixture rule `SUCCESS_ON_UNCONFIRMED_ORDER` applies only to SUCCESS. REFUNDED may require a **separate refund lifecycle rule**, never calling it SUCCESS or adding it as paid amount.

### 18.3. Checking Deadline for SUCCESS on CONFIRMED Order

~~~sql
SELECT
    timing_outcome,
    COUNT(*) AS logical_payments
FROM dq_ip_payment_order_eval
WHERE payment_status='SUCCESS'
GROUP BY timing_outcome
ORDER BY timing_outcome;
~~~

Expected:

| Timing outcome | Count | Evidence |
|---|---:|---|
| WITHIN_SLA | **15** | SUCCESS, has CONFIRMED Order, valid times, ≤10 minutes |
| LATE_AFTER_SLA | **1** | PAY020 → ORD002 |
| NOT_EVALUATED_NO_ORDER | 1 | PAY018 |
| NOT_EVALUATED_ORDER_TIME | 1 | PAY012 → ORD012 |
| NOT_APPLICABLE_NON_CONFIRMED | 1 | PAY017 → ORD017 DRAFT |
| **Total SUCCESS logical** | **19** | Physical deliveries not multiplied |

This counter evaluates **the timeliness rule for SUCCESS Payments on CONFIRMED Orders with valid timestamps**, not all 22 Payments. Since business SLA does not apply to FAILED/REFUNDED, they must record `NOT_APPLICABLE` and stay out of the SLA rate numerator/denominator.

### 18.4. Condition Ordering in CASE

`PAY017` has a DRAFT Order and valid times, matching the status predicate so it is `NOT_APPLICABLE_NON_CONFIRMED`. `PAY018` lacks an Order, so `NOT_EVALUATED_NO_ORDER` must take precedence instead of subtracting SQL NULL in `p.payment_at-o.order_at` and calling it on-time. `PAY012` has an Order but invalid Order time, so `NOT_EVALUATED_ORDER_TIME`. **A CASE condition returning NULL/UNKNOWN is not automatically business FALSE**, hence explicit prerequisite-missing states are required.

### 18.5. Checking Positive Amount and Currency for SUCCESS Separately

~~~sql
SELECT
    payment_id,order_id,
    payment_amount_raw_unit,currency,payment_status
FROM dq_ip_payments_canonical
WHERE payment_status='SUCCESS'
  AND (
    payment_amount_raw_unit<=0
    OR currency IS DISTINCT FROM 'VND'
  )
ORDER BY payment_id;
~~~

Expected three payments: `PAY009 (-500)`, `PAY011 (USD)`, and `PAY013 (0)`. `PAY019 invalid amount` is FAILED so it **receives no FAIL outcome for the SUCCESS amount>0 rule**, though it still has a parse finding. **PAY020 late** does not fail amount positivity or currency.

## 19. PostgreSQL: Multi-Payment Order Reconciliation Without Fan-Out

### 19.1. The Wrong Way: Raw JOIN Then SUM

~~~sql
-- BUG ILLUSTRATION ONLY: do not use for revenue.
SELECT
    o.order_id,
    COUNT(*) AS physical_join_rows,
    SUM(p.amount_text::BIGINT)
        AS WRONG_paid_vnd
FROM dq_ip_orders AS o
JOIN dq_ip_payments AS p
  ON p.order_id=o.order_id
WHERE o.order_id='ORD014'
GROUP BY o.order_id;
~~~

For ORD014, 2 Order rows × 2 Payment rows = **4 JOIN rows**. This wrongly computes `WRONG_paid_vnd=600000`, **4 times** the logical paid signal of `150000`. This is a textbook example of **fan-out** and duplicate deliveries.

Do not fix this with `SUM(DISTINCT amount)`. If an Order has **two valid payments with the same amount 100000**, `SUM(DISTINCT amount)` sums **100000 instead of 200000**. Deduplicate by **payment identity/version**, never by amount.

### 19.2. Counting Physical Fan-Out vs Canonical Count

~~~sql
SELECT
    COUNT(*) AS physical_join_rows,
    COUNT(DISTINCT o.order_id)
      AS distinct_order_ids,
    COUNT(DISTINCT p.payment_id)
      AS distinct_payment_ids
FROM dq_ip_orders AS o
JOIN dq_ip_payments AS p
  ON p.order_id=o.order_id
WHERE o.order_id='ORD014';
~~~

Expected `4, 1, 1`. Yet `COUNT(DISTINCT payment_id)` is only a count: you must check that `PAY014` has no conflicting payloads before aggregating. Two arrivals with the same ID but different amounts may be a correction or conflicting data, never arbitrarily picked.

### 19.3. Aggregating Logical Payments Before Comparing to Order

~~~sql
CREATE TEMP VIEW dq_ip_positive_vnd_paid_by_order AS
SELECT
    order_id,
    COUNT(*) AS success_positive_vnd_payment_n,
    SUM(payment_amount_raw_unit)::BIGINT
      AS paid_signal_sum_vnd
FROM dq_ip_payments_canonical
WHERE payment_status='SUCCESS'
  AND currency='VND'
  AND amount_parse_state='PARSED'
  AND payment_amount_raw_unit>0
GROUP BY order_id;
~~~

This view measures **positive VND SUCCESS signals** and **does not prove bank settlement**. Failed/refunded, non-positive SUCCESS, USD, and unparseable amounts do not contribute to the sum, yet their individual findings must be preserved. `paid_signal_sum_vnd` at the Order level may still include late, orphan, or status-issue Payments—evaluating those requires separate joins and rules.

### 19.4. Reconciling Amounts Only on Money-Eligible Orders

~~~sql
CREATE TEMP VIEW dq_ip_order_amount_reconciliation AS
SELECT
    o.order_id,
    o.gross_amount_vnd_or_raw_unit AS gross_vnd,
    COALESCE(p.success_positive_vnd_payment_n,0)
      AS payment_count,
    COALESCE(p.paid_signal_sum_vnd,0)
      AS paid_signal_sum_vnd,
    COALESCE(p.paid_signal_sum_vnd,0)
      -o.gross_amount_vnd_or_raw_unit
      AS paid_minus_gross_vnd,
    CASE
      WHEN p.paid_signal_sum_vnd IS NULL
        THEN 'NO_SUCCESS_PAID_SIGNAL'
      WHEN p.paid_signal_sum_vnd
           =o.gross_amount_vnd_or_raw_unit
        THEN 'AMOUNT_MATCHED'
      WHEN p.paid_signal_sum_vnd
           >o.gross_amount_vnd_or_raw_unit
        THEN 'PAID_SIGNAL_ABOVE_GROSS'
      ELSE 'PAID_SIGNAL_BELOW_GROSS'
    END AS amount_outcome
FROM dq_ip_orders_canonical AS o
LEFT JOIN dq_ip_positive_vnd_paid_by_order AS p
  ON p.order_id=o.order_id
WHERE o.order_status='CONFIRMED'
  AND o.currency='VND'
  AND o.amount_parse_state='PARSED'
  AND o.gross_amount_vnd_or_raw_unit>0;
~~~

This is **amount-only reconciliation** over 11 Orders meeting amount/currency/status eligibility; it does not yet enforce Customer/master/time/publish-gate checks. Therefore `AMOUNT_MATCHED` is not `GLOBAL_DATA_QUALITY_PASS`.

### 19.5. Expected Reconciliation Output

~~~sql
SELECT
    order_id,gross_vnd,payment_count,
    paid_signal_sum_vnd,
    paid_minus_gross_vnd,amount_outcome
FROM dq_ip_order_amount_reconciliation
ORDER BY order_id;
~~~

Expected:

| Order | Gross VND | Positive VND SUCCESS Count | Paid Signal Sum | Amount Outcome |
|---|---:|---:|---:|---|
| ORD001 | 120.000 | 1 | 120.000 | MATCHED |
| ORD002 | 250.000 | **3** | **290.000** | **ABOVE by 40.000** |
| ORD003 | 70.000 | 1 | 70.000 | MATCHED |
| ORD004 | 80.000 | 1 | 80.000 | MATCHED |
| ORD005 | 99.000 | 1 | 99.000 | MATCHED |
| ORD006 | 50.000 | 1 | 50.000 | MATCHED |
| ORD009 | 50.000 | 1 | 50.000 | MATCHED |
| ORD012 | 40.000 | 1 | 40.000 | MATCHED amount; time unverified |
| ORD014 | 150.000 | **1** | 150.000 | MATCHED after dedup |
| ORD015 | 90.000 | 1 | 90.000 | MATCHED; Customer chronology FAIL |
| ORD016 | 110.000 | 1 | 110.000 | MATCHED; Customer time UNKNOWN |
| **Total** | **1.109.000** | **13** | **1.149.000** | **+40.000** |

Across 11 Orders, total payment count is **13** because ORD002 has three SUCCESS payments; each other Order has one. This counts **logical positive VND SUCCESS Payments** belonging to these 11 Orders, excluding orphan PAY018, PAY017 on DRAFT, and PAY008 on an Order with invalid gross.

### 19.6. Aggregation Assertions

~~~sql
SELECT
    COUNT(*) AS reconcilable_order_n,
    COUNT(*) FILTER (
      WHERE amount_outcome='AMOUNT_MATCHED'
    ) AS matched_n,
    COUNT(*) FILTER (
      WHERE amount_outcome='PAID_SIGNAL_ABOVE_GROSS'
    ) AS above_n,
    COUNT(*) FILTER (
      WHERE amount_outcome='PAID_SIGNAL_BELOW_GROSS'
    ) AS below_n,
    SUM(gross_vnd) AS total_gross_vnd,
    SUM(paid_signal_sum_vnd) AS total_paid_signal_vnd
FROM dq_ip_order_amount_reconciliation;
~~~

Expected `11,10,1,0,1109000,1149000`. **Do not say "10/11 orders are completely valid"** because those 10 matched Orders still include inactive Customer, orphan, missing ID, invalid Customer time, and invalid Order date.

### 19.7. Ledger of All Positive VND SUCCESS Payments Outside This Scope

~~~sql
SELECT
    COUNT(*) AS logical_success_vnd_positive_n,
    SUM(payment_amount_raw_unit)::BIGINT AS amount_vnd
FROM dq_ip_payments_canonical
WHERE payment_status='SUCCESS'
  AND currency='VND'
  AND amount_parse_state='PARSED'
  AND payment_amount_raw_unit>0;
~~~

Expected **16 logical payments**, totaling **1.321.000 VND**. The **172.000 VND** difference from `1.149.000` on the 11 eligible-reconcilable Orders consists of **PAY008=12.000** (Order gross invalid), **PAY017=100.000** (DRAFT), and **PAY018=60.000** (orphan Payment). This is **not lost money**; it is the portion **outside the amount-only reconciliation scope** that must be inspected separately.

### 19.8. On-Time Reconciliation Must Not Be Confused With All SUCCESS

~~~sql
SELECT
    p.order_id,
    SUM(p.payment_amount_raw_unit)::BIGINT
      AS paid_within_sla_signal_vnd
FROM dq_ip_payments_canonical AS p
JOIN dq_ip_orders_canonical AS o
  ON o.order_id=p.order_id
WHERE p.payment_status='SUCCESS'
  AND p.currency='VND'
  AND p.payment_amount_raw_unit>0
  AND o.order_status='CONFIRMED'
  AND o.order_at IS NOT NULL
  AND p.payment_at>=o.order_at
  AND p.payment_at<=o.order_at
       + INTERVAL '10 minutes'
GROUP BY p.order_id
ORDER BY p.order_id;
~~~

For ORD002, the result is **250000** from PAY002+PAY003; PAY020 falls outside SLA. For ORD012, the query returns no row because `order_at` is invalid. Do not take ORD012's absence from this query as proof of **no payment**; the proper status is `NOT_EVALUATED_ORDER_TIME` for SLA.

### 19.9. Population Changes Require Recomputing KPIs

If the producer repairs O07 from `"12x00"` to `"12000"` with authority, ORD007 enters the amount-reconcilable scope in a new input version; the denominator increases from 11 to 12. If the source sends another Payment to fix ORD002, paid sums and outcomes change. **Never compare before/after rates without stating input snapshots, policy, source versions, and denominator changes.**

## 20. Aggregated Metrics and Avoiding Double-Counting Findings

### 20.1. A Table of "Verifiable" Metrics per Scope

| Metric | Numerator | Denominator | Value | Notes |
|---|---:|---:|---:|---|
| Customer ID missing physical | 1 | 12 physical rows | **8.33%** | C11 blank |
| Customer ID duplicate-group count | 1 | 10 distinct nonblank IDs | **10.00% of IDs have duplicates** | CU007 |
| Customer email missing physical | 1 | 12 | **8.33%** | C05 |
| Customer email malformed among populated | 1 | 11 nonmissing email rows | **9.09%** | C03 |
| Customer created_at parse failure | 1 | 12 | **8.33%** | C09 |
| Confirmed Order distinct IDs | 15 | 17 distinct Order IDs all statuses | **15 IDs** | Population count, not a quality rate |
| Order amount conversion failure | 1 | 15 logical confirmed | **6.67%** | ORD007 |
| Order amount nonpositive among parsed | 2 | 14 parsed confirmed | **14.29%** | ORD008/ORD013 |
| Order missing Customer key | 1 | 15 logical confirmed | **6.67%** | ORD006 |
| Physical Customer orphan among populated keys | 1 | 14 nonblank confirmed | **7.14%** | ORD005 |
| Ambiguous Customer parent among populated | 1 | 14 | **7.14%** | ORD009 |
| Customer relationship FULL PASS | 8 | 15 logical confirmed | **53.33%** | Relationship rule family only, not global PASS |
| Payment exact duplicate ID groups | 1 | 22 distinct payment IDs | **4.55%** | PAY014 |
| Payment amount parse failure | 1 | 22 logical payments | **4.55%** | PAY019 FAILED |
| SUCCESS amount nonpositive | 2 | 19 logical SUCCESS | **10.53%** | PAY009/PAY013 |
| SUCCESS wrong currency | 1 | 19 logical SUCCESS | **5.26%** | PAY011 |
| SUCCESS orphan Order | 1 | 19 logical SUCCESS | **5.26%** | PAY018 |
| SUCCESS on unconfirmed Order | 1 | 19 logical SUCCESS | **5.26%** | PAY017 |
| SUCCESS SLA eval coverage | 16 | 19 logical SUCCESS | **84.21%** | Excludes orphan, DRAFT, invalid order time |
| SLA late among evaluated | 1 | 16 eligible/checkable SUCCESS | **6.25%** | PAY020 |
| Amount reconciliation MATCHED | 10 | 11 reconcilable Orders | **90.91%** | Does not represent global quality |
| Amount reconciliation ABOVE | 1 | 11 | **9.09%** | ORD002, +40000 |

Every ratio must carry **run/source snapshots, rule version, time window, eligibility, data grain, and evaluation state**. `8/15=53.33% relationship PASS` cannot substitute for `10/11=90.91% amount reconciliation matched`; the two checks answer **two different questions**.

### 20.2. Overlapping Errors Must Not Be Summed Directly

Examples:

- ORD007 has an Order amount conversion error **and** Customer CU005 missing email.
- ORD008 has a negative amount **and** Customer CU006 country XX.
- ORD002 has a paid-sum overage after late PAY020, yet Customer relation still PASSES.
- ORD014 has duplicate physical Order and duplicate Payment delivery, yet is one logical Order/Payment after exact dedup.
- ORD016 has a Customer `created_at` parse error; the Order physical parent exists, yet chronology cannot be finalized.

Summing `Order-invalid + Customer-invalid + Payment-invalid` will **multiply affected entities** and mix three entity types into one denominator. Report:

\[
\mathrm{AffectedOrders}
=\left|
\bigcup_{\text{applicable rules}}
\{\text{distinct order keys with confirmed FAIL}\}
\right|.
\]

If a rule remains UNKNOWN/NOT_EVALUATED, it does not belong in the **confirmed failing keys** set, yet must appear in **evaluation coverage and unresolved risks**.

### 20.3. Do Not Sum Denominators Across Different Grains

Do not sum 12 Customer rows + 18 Order rows + 23 Payment rows and compute an overall "55% good data" rate without a defined **composite scoring model**. If the business wants an aggregate score, it must publish **weights, eligibility, dependency dedup, unknown handling, and impact**, avoiding a single Customer defect unfairly penalizing thousands of Orders multiple times.

### 20.4. Source Data Alone Does Not Prove External Accuracy

Customer–Order–Payment datasets reconciling internally with each other can still be **jointly wrong**. Proving accuracy additionally requires:

- Authoritative Identity/KYC/CRM records to verify the Customer belongs to the real person.
- Order contract/version and price catalog to confirm item quantity/price/discount.
- PSP/bank settlement ledger to confirm the Payment actually settled, refunded, or charged back.
- Effective FX rates/rounding/tax policy for currency conversion.
- Source manifest to verify completeness rather than relying on observed raw rows.
- Audit trail and approvals for corrections.

Without these sources, dashboards should label figures **internally consistent amount / source-declared SUCCESS**, never calling them **bank-settled accurate revenue**.

## 21. PostgreSQL: Recording Auditable Findings by Rule and Identity

### 21.1. Evidence Ledger Table

~~~sql
CREATE TEMP TABLE dq_ip_findings (
    run_id TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_key TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    dimension TEXT NOT NULL,
    source_snapshot_ref TEXT NOT NULL,
    evidence_ref TEXT,
    evaluation_status TEXT NOT NULL
        CHECK (evaluation_status IN (
            'FAIL','UNKNOWN','NOT_EVALUATED'
        )),
    PRIMARY KEY (
      run_id,entity_type,entity_key,
      rule_id,policy_version
    )
);
~~~

One row can represent one rule outcome on one entity in one run; production typically also needs **source version, input hash, reference snapshot, timestamps, owner, severity, approval, issue generation, correction link, and audit data**. This demo table must not be treated as a full replacement for a production finding ledger.

### 21.2. Inserting Findings From Parse Evidence

~~~sql
INSERT INTO dq_ip_findings (
    run_id,entity_type,entity_key,rule_id,
    policy_version,reason_code,dimension,
    source_snapshot_ref,evidence_ref,evaluation_status
)
SELECT
    'RUN-20261210-01',
    e.entity_type,e.physical_row_id,
    CASE
      WHEN e.field_name LIKE '%at_text'
        THEN 'TIMESTAMP_PARSE'
      ELSE 'AMOUNT_PARSE'
    END,
    'DQ-INTEGRATED-V1',
    e.reason_code,'VALIDITY',
    CASE e.entity_type
      WHEN 'CUSTOMER' THEN 'CUST-20261210-01'
      WHEN 'ORDER' THEN 'ORD-20261210-01'
      ELSE 'PAY-20261210-01'
    END,
    e.field_name,
    'FAIL'
FROM dq_ip_parse_errors AS e;
~~~

**Note on grain:** The parse finding key uses **physical row ID** to pinpoint the exact failing raw row. Entity/business findings below use **logical Order/Payment IDs** after canonicalization. In production, store **`physical_raw_ref + logical_entity_ref`** together to avoid confusion during drill-downs.

### 21.3. Inserting Relationship Findings

~~~sql
INSERT INTO dq_ip_findings (
    run_id,entity_type,entity_key,rule_id,
    policy_version,reason_code,dimension,
    source_snapshot_ref,evidence_ref,evaluation_status
)
SELECT
    'RUN-20261210-01','ORDER',
    x.order_id,'ORDER_CUSTOMER_RELATION',
    'DQ-INTEGRATED-V1',
    x.relationship_outcome,
    CASE
      WHEN x.relationship_outcome IN (
        'MISSING_CHILD_KEY'
      ) THEN 'COMPLETENESS'
      WHEN x.relationship_outcome IN (
        'ORDER_TIME_NOT_EVALUATED',
        'PARENT_TIME_NOT_EVALUATED'
      ) THEN 'CONSISTENCY'
      ELSE 'REFERENTIAL'
    END,
    'ORD-20261210-01 + CUST-20261210-01',
    x.customer_key,
    CASE
      WHEN x.relationship_outcome IN (
        'ORDER_TIME_NOT_EVALUATED',
        'PARENT_TIME_NOT_EVALUATED'
      ) THEN 'NOT_EVALUATED'
      ELSE 'FAIL'
    END
FROM dq_ip_order_customer_eval AS x
WHERE x.relationship_outcome<>'PASS';
~~~

Here `ORD012` and `ORD016` are stored as **NOT_EVALUATED** for the chronology family rather than turned into confirmed data FAILs. `ORD005` physical orphan, `ORD006` missing key, `ORD009` ambiguous, and `ORD015` created-after-order retain their exact reason codes.

### 21.4. Inserting Payment Timing and Status Findings

~~~sql
INSERT INTO dq_ip_findings (
    run_id,entity_type,entity_key,rule_id,
    policy_version,reason_code,dimension,
    source_snapshot_ref,evidence_ref,evaluation_status
)
SELECT
    'RUN-20261210-01','PAYMENT',
    x.payment_id,'PAYMENT_REFERENCE_STATUS',
    'DQ-INTEGRATED-V1',
    x.reference_status_outcome,
    'CONSISTENCY',
    'PAY-20261210-01 + ORD-20261210-01',
    x.order_id,'FAIL'
FROM dq_ip_payment_order_eval AS x
WHERE x.reference_status_outcome
    <>'REFERENCE_OR_STATUS_OK';

INSERT INTO dq_ip_findings (
    run_id,entity_type,entity_key,rule_id,
    policy_version,reason_code,dimension,
    source_snapshot_ref,evidence_ref,evaluation_status
)
SELECT
    'RUN-20261210-01','PAYMENT',
    x.payment_id,'PAYMENT_SLA',
    'DQ-INTEGRATED-V1',
    x.timing_outcome,
    'TIMELINESS',
    'PAY-20261210-01 + ORD-20261210-01',
    x.order_id,
    CASE
      WHEN x.timing_outcome='LATE_AFTER_SLA'
        THEN 'FAIL'
      ELSE 'NOT_EVALUATED'
    END
FROM dq_ip_payment_order_eval AS x
WHERE x.payment_status='SUCCESS'
  AND x.timing_outcome IN (
    'LATE_AFTER_SLA',
    'NOT_EVALUATED_NO_ORDER',
    'NOT_EVALUATED_ORDER_TIME'
  );
~~~

**Important:** `NOT_APPLICABLE_NON_CONFIRMED` is excluded from this findings table and must be recorded in a **separate rule-evaluation ledger with status `NOT_APPLICABLE`**, never merged into `NOT_EVALUATED` in coverage metrics. `PAY017` is a DRAFT Order, so the SLA rule **does not apply**, unlike `PAY018` missing an Order and `PAY012` missing a typed Order time. The full rule-evaluation ledger is explained in the next section.

### 21.5. Counting by Findings vs by Entity

~~~sql
SELECT
    entity_type,evaluation_status,
    COUNT(*) AS finding_rows,
    COUNT(DISTINCT entity_key)
      AS affected_entity_keys
FROM dq_ip_findings
GROUP BY entity_type,evaluation_status
ORDER BY entity_type,evaluation_status;
~~~

Because a Payment can simultaneously have `PAYMENT_REFERENCE_STATUS` and `PAYMENT_SLA` findings, **`COUNT(*)` can exceed `COUNT(DISTINCT entity_key)`**. Use `COUNT(DISTINCT)` only after deciding grain and rule version; if measuring business Order impact from Payment findings, map Payment→Order with reference resolution while avoiding orphans.

### 21.6. Versioning and Idempotency Rules

A production evaluation key may look like:

~~~text
(run_id,source_snapshot_id,
 entity_type,tenant_id,entity_business_key,
 source_version,rule_id,policy_version,
 evaluation_generation)
~~~

Immutable recording rule: **the same key/generation never produces two terminal results**. An approved correction gets a new source version + evaluation generation, keeping `superseded_evaluation_id` and `approved_correction_id`. Retries on the same input must not inflate affected-entity counts or spawn endless new incidents.

**Never update an old finding in place from FAIL to PASS and lose history.** When properly repaired, create a **new evaluation**, compare old/new key sets, and close the issue once source completeness, re-evaluation, and downstream reconciliation pass.

## 22. Rule-Evaluation Ledger: PASS, FAIL, UNKNOWN, NOT_EVALUATED, and NOT_APPLICABLE

The findings ledger in Section 21 stores **issues and unresolved conditions**. To compute **rule coverage** properly, you need a status ledger across **all planned/applicable rule evaluations**, including PASS. If you only store FAIL findings, SQL `COUNT(*)=0` could mean clean data or **no checks ran at all**.

### 22.1. Complete State Model

| State | Meaning | Counted in Completed PASS/FAIL? |
|---|---|---|
| **PASS** | Rule ran with full evidence and condition satisfied | Yes |
| **FAIL** | Rule ran with full evidence and violation found | Yes |
| **NOT_EVALUATED** | Rule depends on missing field/reference; or skipped with reason | No |
| **UNKNOWN** | Insufficient authority/source readiness to decide | No |
| **CHECK_ERROR** | Validator timed out/failed/partial | No |
| **NOT_APPLICABLE** | Policy proves rule does not apply | Excluded from planned-applicable denominator |
| **EXEMPTED** | Approved exception, retaining original evidence and expiry | Does not convert data FAIL into PASS |

For instance, PAY017 is SUCCESS on a DRAFT Order. It has a **FAIL on the status rule**, yet **NOT_APPLICABLE on the SLA rule for CONFIRMED Orders**. That is not because the checker lacked data. PAY018 lacks an Order parent so it is **UNKNOWN/NOT_EVALUATED on SLA**, never assumed on-time. PAY012 has an Order yet invalid `order_at`, so SLA cannot be evaluated either.

### 22.2. SQL Illustrating Rule-Evaluation States for SLA

~~~sql
CREATE TEMP VIEW dq_ip_payment_sla_states AS
SELECT
    payment_id,order_id,payment_status,
    timing_outcome,
    CASE
      WHEN payment_status<>'SUCCESS'
        THEN 'NOT_APPLICABLE'
      WHEN timing_outcome='NOT_APPLICABLE_NON_CONFIRMED'
        THEN 'NOT_APPLICABLE'
      WHEN timing_outcome IN (
        'NOT_EVALUATED_NO_ORDER',
        'NOT_EVALUATED_ORDER_TIME'
      ) THEN 'NOT_EVALUATED'
      WHEN timing_outcome='WITHIN_SLA'
        THEN 'PASS'
      WHEN timing_outcome IN (
        'LATE_AFTER_SLA',
        'PAYMENT_BEFORE_ORDER'
      ) THEN 'FAIL'
      ELSE 'CHECK_ERROR'
    END AS rule_state
FROM dq_ip_payment_order_eval;
~~~

~~~sql
SELECT rule_state,COUNT(*) AS logical_payments
FROM dq_ip_payment_sla_states
GROUP BY rule_state
ORDER BY rule_state;
~~~

Expected:

~~~text
PASS           15
FAIL            1
NOT_EVALUATED   2
NOT_APPLICABLE  4
TOTAL          22
~~~

Among the four NOT_APPLICABLE records are **2 FAILED, 1 REFUNDED, and 1 SUCCESS on a DRAFT Order**. The two NOT_EVALUATED records are **PAY018 orphan Order** and **PAY012 invalid Order time**.

### 22.3. Two Coverage Definitions That Must Be Named Accurately

**Evaluated rate across all SUCCESS payments:**

\[
\mathrm{CompletedAmongSuccess}=\frac{16}{19}
\approx\boxed{84{,}21\%}.
\]

This includes 1 SUCCESS on DRAFT in the broad denominator, so it is **not the denominator for a rule applying only to CONFIRMED Orders**.

**Required/potentially applicable SLA rule coverage** (excluding 1 confirmed NOT_APPLICABLE SUCCESS on DRAFT, while keeping 1 unverified orphan in the planned set):

\[
\mathrm{SlaRuleEvaluationCoverage}
=\frac{15\ \mathrm{PASS}+1\ \mathrm{FAIL}}
{19\ \mathrm{SUCCESS}-1\ \mathrm{known\ NOT\_APPLICABLE}}
=\frac{16}{18}
\approx\boxed{88{,}89\%}.
\]

Among the 16 completed evaluations:

\[
\mathrm{SlaPassGivenCompleted}=\frac{15}{16}
=\boxed{93{,}75\%}.
\]

**Do not announce "93.75% of all Payments are on time"**: 2 cases could not be evaluated and 1 is known not-applicable. When PAY018's resolution reveals it is not a CONFIRMED Order, the planned denominator must be updated per policy version with evidence; never treat 18 as permanent.

### 22.4. Per-Rule Evaluation Conservation Condition

Every `(run,entity,rule,policy,source_version)` must have **exactly one** terminal evaluation state or a bounded pending state with an owner. Retry attempts must not produce two terminal outcomes. If the pipeline halts midway, `planned_rules−completed_rules` is needed to report coverage gaps.

A publication gate condition might be:

~~~text
required_rule_coverage >= approved_minimum
AND no_critical_unresolved_FAIL
AND no_critical_UNKNOWN_or_CHECK_ERROR
AND source_and_reference_snapshots_approved
AND consumer_contract_allows_publication
~~~

This is an example **policy expression**, not an imposition of a universal threshold. Some consumers may still receive incomplete PROVISIONAL data by agreement, provided they are clearly informed of scope, exceptions, and risks.

## 23. PostgreSQL: Numeric Profiling, Quantiles, and Anomaly Candidates

Even after keeping data-quality dimensions separate, you still need to inspect **value distributions** to detect outliers and drift. Do not assume an outlier is bad data; it is a **signal requiring investigation**.

### 23.1. Amount Cohort Suitable for Statistical Comparison

We take only **logical CONFIRMED Orders** with parseable gross amount, VND currency, and positive amount. The set contains 11 amounts:

~~~text
40000, 50000, 50000, 70000, 80000,
90000, 99000, 110000, 120000, 150000, 250000
~~~

This is the **amount-eligible** population, not all 18 raw Order rows. Invalid ORD007, negative ORD008, USD ORD010, and zero ORD013 are excluded from percentiles for this purpose, though they still require findings/coverage reporting.

### 23.2. PostgreSQL Query

~~~sql
SELECT
    COUNT(*) AS order_count,
    MIN(gross_amount_vnd_or_raw_unit) AS min_amount,
    PERCENTILE_CONT(0.25) WITHIN GROUP (
      ORDER BY gross_amount_vnd_or_raw_unit
    ) AS p25,
    PERCENTILE_CONT(0.50) WITHIN GROUP (
      ORDER BY gross_amount_vnd_or_raw_unit
    ) AS median,
    PERCENTILE_CONT(0.75) WITHIN GROUP (
      ORDER BY gross_amount_vnd_or_raw_unit
    ) AS p75,
    MAX(gross_amount_vnd_or_raw_unit) AS max_amount
FROM dq_ip_orders_canonical
WHERE order_status='CONFIRMED'
  AND currency='VND'
  AND amount_parse_state='PARSED'
  AND gross_amount_vnd_or_raw_unit>0;
~~~

Expected:

| n | Min | P25 | Median | P75 | Max |
|---:|---:|---:|---:|---:|---:|
| 11 | 40.000 | **60.000** | **90.000** | **115.000** | 250.000 |

IQR:

\[
\mathrm{IQR}=115000-60000=\boxed{55000}.
\]

Upper Tukey fence \(Q_3+1{,}5\times IQR=115000+82500=197500\). `ORD002=250000` exceeds 197500 and can be flagged **OUTLIER_CANDIDATE**. However, ORD002 has **two valid payments summing to exactly 250000 within 10 minutes**; a large value by itself **is not an error**.

### 23.3. Quantiles Do Not Replace Domain Rules

If a data product has a business max of 1 million VND and an Order is 250000, it **does not violate the max** even though it exceeds the Tukey outlier threshold. Conversely, an Order with amount -500 might not be flagged by some statistical algorithms if excluded from the sample, yet still **violates the positivity rule**. Keep two check groups separate:

- **Deterministic business rules**: approved constraints.
- **Statistical anomaly signals**: require baseline, sample size, seasonality, segmentation, and human/business review.

Do not use IQR/PSI as "proof that a customer paid the wrong amount." Nor mix USD into VND quantiles by treating them as the same unit.

### 23.4. Cross-Period Drift Requires a Valid Baseline

If this month has more 250000 Orders than last month, the distribution may shift due to promotions, channel mix, a producer unit bug, or missing partitions. Before using PSI/KS/quantile shift:

1. Verify periods and CLOSED/EXHAUSTIVE populations.
2. Select matching currency/status/tenant policy.
3. Keep bins/normalization/baseline version consistent.
4. Check sample size and low-count bins.
5. Compare source/channel/customer cohorts to avoid Simpson's paradox.
6. State clearly that drift is a **signal**, not a count of invalid records.
7. Update baselines only after business review.

## 24. Invariants That Catch Calculation or Pipeline Bugs

Invariants do not replace data quality rules, but they catch **flawed measurements**, fan-out, or missing result writes.

| Invariant | Why It Matters | Expected Fixture |
|---|---|---|
| Properly closed source rows | Never measure on incomplete data | Customer 12, Order 18, Payment 23 |
| Order business identity conservation | Physical vs canonical | 18 physical / 17 logical, 1 exact extra |
| Payment business identity conservation | Do not multiply arrivals | 23 physical / 22 logical, 1 exact extra |
| Confirmed Order scope | Do not count DRAFT/CANCELLED | 16 physical / 15 logical |
| Customer ID missing/duplicate | Do not assume unique | 1 blank, CU007 duplicate 2 rows |
| Parser coverage on raw | Do not use COALESCE(0) | Customer time 11/12; Order amount 17/18; Order time 17/18; Payment amount 22/23 |
| Order relationship outcome conservation | One terminal relationship outcome per confirmed logical Order | 8 PASS + 7 other =15 |
| Payment status physical counts | FAILED excluded from SUCCESS amount | 20 SUCCESS, 2 FAILED, 1 REFUNDED |
| Payment status canonical counts | One logical Payment ID | 19 SUCCESS, 2 FAILED, 1 REFUNDED |
| Payment ref status outcomes | Do not drop orphan Payments | 20 ref/status okay +1 orphan +1 DRAFT SUCCESS=22 |
| SLA evaluation states | Do not turn UNKNOWN into PASS | 15 PASS +1 FAIL +2 NOT_EVALUATED +4 NOT_APPLICABLE=22 |
| Money reconciliation scope | Do not sum foreign currency | 11 Orders; gross 1109000, paid signal 1149000 |
| Amount matches vs mismatches | Do not treat match=GLOBAL PASS | 10 matched, 1 above |
| Positive VND SUCCESS signals across all logical payments | Do not multiply duplicates | 16 payments, total 1321000 |
| Full source authority | "Not found" requires CLOSED reference | Fixture assumes CLOSED; production must prove it |
| Output transaction | Findings+metrics+publication consistent | Never assert solely from raw tables |
| Replay idempotency | Same event/source version does not multiply issues | Same evaluation key never has 2 terminal states |

### 24.1. SQL Golden Assertions

~~~sql
DO $check$
DECLARE
  nc INTEGER;
  no INTEGER;
  np INTEGER;
  logical_order_n INTEGER;
  logical_payment_n INTEGER;
  confirmed_order_n INTEGER;
  success_payment_n INTEGER;
  relationship_pass INTEGER;
  recon_order_n INTEGER;
  matched_n INTEGER;
  above_n INTEGER;
  gross_sum BIGINT;
  paid_sum BIGINT;
BEGIN
  SELECT COUNT(*) INTO nc FROM dq_ip_customers;
  SELECT COUNT(*) INTO no FROM dq_ip_orders;
  SELECT COUNT(*) INTO np FROM dq_ip_payments;

  SELECT COUNT(*) INTO logical_order_n
  FROM dq_ip_orders_canonical;

  SELECT COUNT(*) INTO logical_payment_n
  FROM dq_ip_payments_canonical;

  SELECT COUNT(*) INTO confirmed_order_n
  FROM dq_ip_orders_canonical
  WHERE order_status='CONFIRMED';

  SELECT COUNT(*) INTO success_payment_n
  FROM dq_ip_payments_canonical
  WHERE payment_status='SUCCESS';

  SELECT COUNT(*) INTO relationship_pass
  FROM dq_ip_order_customer_eval
  WHERE relationship_outcome='PASS';

  SELECT
    COUNT(*),
    COUNT(*) FILTER (
      WHERE amount_outcome='AMOUNT_MATCHED'
    ),
    COUNT(*) FILTER (
      WHERE amount_outcome='PAID_SIGNAL_ABOVE_GROSS'
    ),
    SUM(gross_vnd),
    SUM(paid_signal_sum_vnd)
  INTO
    recon_order_n,matched_n,above_n,
    gross_sum,paid_sum
  FROM dq_ip_order_amount_reconciliation;

  IF nc<>12 OR no<>18 OR np<>23
     OR logical_order_n<>17
     OR logical_payment_n<>22
     OR confirmed_order_n<>15
     OR success_payment_n<>19
     OR relationship_pass<>8
     OR recon_order_n<>11
     OR matched_n<>10
     OR above_n<>1
     OR gross_sum<>1109000
     OR paid_sum<>1149000
  THEN
    RAISE EXCEPTION
      'Integrated DQ fixture or rule mismatch';
  END IF;
END
$check$;
~~~

These are **golden fixture assertions**, not fixed target values for real data. In production, expected population and rule results must derive from the approved manifest/rule catalog; never hardcode `expected PASS=8` and tweak the source to match.

### 24.2. Negative Tests Matter More Than a Single PASS Test

A system that `PASSES` on clean data yet also PASSES when a source table is missing, a query times out, or the parser drops malformed records is unsafe. Golden tests must verify:

- Missing Customer source snapshot ⇒ referential UNKNOWN, never allowing all Orders to PASS.
- Parse failure ⇒ dependent amount/time rules NOT_EVALUATED, no false business FAIL.
- Customer CU007 conflict ⇒ do not pick an arbitrary parent.
- Order ORD014/PAY014 duplicates ⇒ do not multiply amount by 4×.
- Orphan Payment PAY018 ⇒ retain a finding, never vanish due to INNER JOIN.
- Payment PAY017 on DRAFT ⇒ state inconsistency, do not score SLA as a confirmed Order.
- Late Payment PAY020 ⇒ flagged, and reconciliation changes if evaluating the full current snapshot.
- Same source correction retry ⇒ never creates two logical payments or two findings in the same generation.
- Source/consumer version mismatch ⇒ hold/provisional, never publish a new FINAL from stale metrics.

## 25. Java 17: Profiling Three Datasets and Reconciling by Logical Identity

The SQL section showed set-based implementation. The `IntegratedDataQualityDemo.java` example uses **standard JDK 17 with zero external dependencies**, illustrating the same synthetic 12 Customers, 18 Orders, and 23 Payments, an error-coded parser, duplicate-identity guard, and metrics at the right grain.

**Limitations:** The Java demo holds all sources in memory, with no DB transactions, schema registry, MDM authority, PSP settlement, streaming checkpoints, or RBAC. It does not guarantee crash recovery; production requires source manifests, a persistent ledger, an idempotent outbox, and separate QA processes. **No code was executed in STEP 4**, and the output below is the expected output when learners run it.

### 25.1. Self-Contained Source Code — Data and Model

~~~java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.math.RoundingMode;
import java.time.Duration;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;

public final class IntegratedDataQualityDemo {

    record Customer(
        String sourceRow,
        String id,
        String email,
        String country,
        String status,
        String createdText
    ) {}

    record Order(
        String sourceRow,
        String id,
        String customerId,
        String orderAtText,
        String amountText,
        String currency,
        String status
    ) {}

    record Payment(
        String sourceRow,
        String id,
        String orderId,
        String paymentAtText,
        String amountText,
        String currency,
        String status
    ) {}

    record OrderPayload(
        String customerId,
        String orderAtText,
        String amountText,
        String currency,
        String status
    ) {}

    record PaymentPayload(
        String orderId,
        String paymentAtText,
        String amountText,
        String currency,
        String status
    ) {}

    record Parsed<T>(
        T value,
        String errorCode
    ) {
        boolean ok() {
            return errorCode==null;
        }

        static <T> Parsed<T> success(T value) {
            return new Parsed<>(value,null);
        }

        static <T> Parsed<T> failure(String code) {
            return new Parsed<>(null,code);
        }
    }

    static String at(String day,String hhmm) {
        return day+"T"+hhmm+":00+07:00";
    }

    static String atDay(String hhmm) {
        return at("2026-12-09",hhmm);
    }

    static String inputTime(String value) {
        return value.contains("T")
            ? value
            : atDay(value);
    }

    static Customer c(
        String row,String id,String email,
        String country,String status,
        String day,String hhmm
    ) {
        return new Customer(
            row,id,email,country,status,at(day,hhmm));
    }

    static Order o(
        String row,String id,String customerId,
        String time,String amount,
        String currency,String status
    ) {
        return new Order(
            row,id,customerId,inputTime(time),
            amount,currency,status);
    }

    static Payment p(
        String row,String id,String orderId,
        String time,String amount,
        String currency,String status
    ) {
        return new Payment(
            row,id,orderId,inputTime(time),
            amount,currency,status);
    }

    static List<Customer> customers() {
        return List.of(
            c("C01","CU001","an@example.test",
                "VN","ACTIVE","2026-12-01","08:00"),
            c("C02","CU002","binh@example.test",
                "VN","ACTIVE","2026-12-02","08:00"),
            c("C03","CU003","chi.example.test",
                "VN","ACTIVE","2026-12-03","08:00"),
            c("C04","CU004","dung@example.test",
                "VN","INACTIVE","2026-12-03","08:00"),
            c("C05","CU005",null,
                "VN","ACTIVE","2026-12-03","09:00"),
            c("C06","CU006","em@example.test",
                "XX","ACTIVE","2026-12-03","10:00"),
            c("C07","CU007","phuong@example.test",
                "VN","ACTIVE","2026-12-04","08:00"),
            c("C08","CU007","phuong2@example.test",
                "VN","ACTIVE","2026-12-04","08:00"),
            c("C09","CU008","gia@example.test",
                "VN","ACTIVE","2026-02-30","09:00"),
            c("C10","CU009","han@example.test",
                "VN","ACTIVE","2026-12-05","08:00"),
            c("C11","   ","noid@example.test",
                "VN","ACTIVE","2026-12-05","09:00"),
            c("C12","CU010","kiet@example.test",
                "VN","ACTIVE","2026-12-10","08:00")
        );
    }

    static List<Order> orders() {
        return List.of(
            o("O01","ORD001","CU001","09:00",
                "120000","VND","CONFIRMED"),
            o("O02","ORD002","CU002","09:10",
                "250000","VND","CONFIRMED"),
            o("O03","ORD003","CU003","09:20",
                "70000","VND","CONFIRMED"),
            o("O04","ORD004","CU004","09:30",
                "80000","VND","CONFIRMED"),
            o("O05","ORD005","CU999","09:40",
                "99000","VND","CONFIRMED"),
            o("O06","ORD006","   ","09:45",
                "50000","VND","CONFIRMED"),
            o("O07","ORD007","CU005","10:00",
                "12x00","VND","CONFIRMED"),
            o("O08","ORD008","CU006","10:10",
                "-500","VND","CONFIRMED"),
            o("O09","ORD009","CU007","10:20",
                "50000","VND","CONFIRMED"),
            o("O10","ORD010","CU001","10:30",
                "200000","USD","CONFIRMED"),
            o("O11","ORD011","CU002","10:40",
                "300000","VND","CANCELLED"),
            o("O12","ORD012","CU001",
                "2026-02-30T12:00:00+07:00",
                "40000","VND","CONFIRMED"),
            o("O13","ORD013","CU001","12:00",
                "0","VND","CONFIRMED"),
            o("O14","ORD014","CU009","12:10",
                "150000","VND","CONFIRMED"),
            o("O15","ORD014","CU009","12:10",
                "150000","VND","CONFIRMED"),
            o("O16","ORD015","CU010","12:20",
                "90000","VND","CONFIRMED"),
            o("O17","ORD016","CU008","13:00",
                "110000","VND","CONFIRMED"),
            o("O18","ORD017","CU001","14:00",
                "100000","VND","DRAFT")
        );
    }

    static List<Payment> payments() {
        return List.of(
            p("P01","PAY001","ORD001","09:05",
                "120000","VND","SUCCESS"),
            p("P02","PAY002","ORD002","09:15",
                "100000","VND","SUCCESS"),
            p("P03","PAY003","ORD002","09:18",
                "150000","VND","SUCCESS"),
            p("P04","PAY004","ORD003","09:30",
                "70000","VND","SUCCESS"),
            p("P05","PAY005","ORD004","09:35",
                "80000","VND","SUCCESS"),
            p("P06","PAY006","ORD005","09:50",
                "99000","VND","SUCCESS"),
            p("P07","PAY007","ORD006","09:50",
                "50000","VND","SUCCESS"),
            p("P08","PAY008","ORD007","10:05",
                "12000","VND","SUCCESS"),
            p("P09","PAY009","ORD008","10:15",
                "-500","VND","SUCCESS"),
            p("P10","PAY010","ORD009","10:25",
                "50000","VND","SUCCESS"),
            p("P11","PAY011","ORD010","10:35",
                "200000","USD","SUCCESS"),
            p("P12","PAY012","ORD012","12:10",
                "40000","VND","SUCCESS"),
            p("P13","PAY013","ORD013","12:05",
                "0","VND","SUCCESS"),
            p("P14","PAY014","ORD014","12:20",
                "150000","VND","SUCCESS"),
            p("P15","PAY014","ORD014","12:20",
                "150000","VND","SUCCESS"),
            p("P16","PAY015","ORD015","12:25",
                "90000","VND","SUCCESS"),
            p("P17","PAY016","ORD016","13:05",
                "110000","VND","SUCCESS"),
            p("P18","PAY017","ORD017","14:05",
                "100000","VND","SUCCESS"),
            p("P19","PAY018","ORD999","14:30",
                "60000","VND","SUCCESS"),
            p("P20","PAY019","ORD001","09:07",
                "abc","VND","FAILED"),
            p("P21","PAY020","ORD002",
                "2026-12-10T10:00:00+07:00",
                "40000","VND","SUCCESS"),
            p("P22","PAY021","ORD001","09:08",
                "20000","VND","FAILED"),
            p("P23","PAY022","ORD017","14:15",
                "30000","VND","REFUNDED")
        );
    }


    static String key(String value) {
        if (value==null) return null;
        String trimmed=value.trim();
        return trimmed.isEmpty()?null:trimmed;
    }

    static Parsed<Long> parseMoney(String value) {
        if (value==null || value.trim().isEmpty()) {
            return Parsed.failure(
                "MISSING_REQUIRED_AMOUNT");
        }

        String text=value.trim();

        if (!text.matches("-?[0-9]+")) {
            return Parsed.failure(
                "INVALID_INTEGER_TEXT");
        }

        try {
            return Parsed.success(
                Long.parseLong(text));
        } catch (NumberFormatException overflow) {
            return Parsed.failure(
                "OUT_OF_RANGE_LONG");
        }
    }

    static Parsed<Instant> parseTime(String value) {
        if (value==null || value.trim().isEmpty()) {
            return Parsed.failure(
                "MISSING_REQUIRED_TIME");
        }

        String text=value.trim();
        boolean hasOffset=text.endsWith("Z")
            || text.matches(
                ".*[+-][0-9]{2}:[0-9]{2}$");

        if (!hasOffset) {
            return Parsed.failure("MISSING_OFFSET");
        }

        try {
            return Parsed.success(
                OffsetDateTime.parse(
                    text,
                    DateTimeFormatter.ISO_OFFSET_DATE_TIME
                ).toInstant());
        } catch (DateTimeParseException invalid) {
            return Parsed.failure(
                "INVALID_OFFSET_DATETIME");
        }
    }

    static OrderPayload content(Order o) {
        return new OrderPayload(
            o.customerId(),o.orderAtText(),
            o.amountText(),o.currency(),o.status());
    }

    static PaymentPayload content(Payment p) {
        return new PaymentPayload(
            p.orderId(),p.paymentAtText(),
            p.amountText(),p.currency(),p.status());
    }

    static Map<String,Order> canonicalOrders(
        List<Order> raw
    ) {
        Map<String,Order> out=new LinkedHashMap<>();

        for (Order o : raw) {
            Order old=out.putIfAbsent(o.id(),o);

            if (old!=null
                && !content(old).equals(content(o))) {
                // An actual pipeline would quarantine
                // the conflicting key and retain both.
                throw new IllegalStateException(
                    "CONFLICTING_ORDER "+o.id());
            }
        }

        return out;
    }

    static Map<String,Payment> canonicalPayments(
        List<Payment> raw
    ) {
        Map<String,Payment> out=new LinkedHashMap<>();

        for (Payment p : raw) {
            Payment old=out.putIfAbsent(p.id(),p);

            if (old!=null
                && !content(old).equals(content(p))) {
                throw new IllegalStateException(
                    "CONFLICTING_PAYMENT "+p.id());
            }
        }

        return out;
    }

    static Map<String,List<Customer>> customersById(
        List<Customer> raw
    ) {
        Map<String,List<Customer>> refs=
            new LinkedHashMap<>();

        for (Customer c : raw) {
            String id=key(c.id());

            if (id!=null) {
                refs.computeIfAbsent(
                    id,k -> new ArrayList<>()).add(c);
            }
        }

        return refs;
    }

    enum Relationship {
        PASS,
        MISSING_CHILD_KEY,
        ORPHAN_NO_PARENT,
        PARENT_INACTIVE,
        AMBIGUOUS_PARENT,
        ORDER_TIME_NOT_EVALUATED,
        PARENT_TIME_NOT_EVALUATED,
        CUSTOMER_CREATED_AFTER_ORDER
    }

    static Relationship relationship(
        Order order,
        Map<String,List<Customer>> references
    ) {
        String customerKey=key(order.customerId());

        if (customerKey==null) {
            return Relationship.MISSING_CHILD_KEY;
        }

        List<Customer> candidates=
            references.getOrDefault(
                customerKey,List.of());

        if (candidates.isEmpty()) {
            return Relationship.ORPHAN_NO_PARENT;
        }

        List<Customer> active=candidates.stream()
            .filter(c ->
                "ACTIVE".equals(c.status()))
            .toList();

        if (active.isEmpty()) {
            return Relationship.PARENT_INACTIVE;
        }

        if (active.size()>1) {
            return Relationship.AMBIGUOUS_PARENT;
        }

        Parsed<Instant> orderTime=
            parseTime(order.orderAtText());

        if (!orderTime.ok()) {
            return Relationship.ORDER_TIME_NOT_EVALUATED;
        }

        Parsed<Instant> customerTime=
            parseTime(active.get(0).createdText());

        if (!customerTime.ok()) {
            return Relationship.PARENT_TIME_NOT_EVALUATED;
        }

        if (customerTime.value().isAfter(
            orderTime.value())) {
            return Relationship.CUSTOMER_CREATED_AFTER_ORDER;
        }

        return Relationship.PASS;
    }

    enum Sla {
        PASS,
        FAIL_LATE,
        FAIL_BEFORE_ORDER,
        NOT_EVALUATED_NO_ORDER,
        NOT_EVALUATED_ORDER_TIME,
        NOT_APPLICABLE
    }

    static Sla sla(
        Payment payment,
        Map<String,Order> orders
    ) {
        if (!"SUCCESS".equals(payment.status())) {
            return Sla.NOT_APPLICABLE;
        }

        Order order=orders.get(payment.orderId());

        if (order==null) {
            return Sla.NOT_EVALUATED_NO_ORDER;
        }

        if (!"CONFIRMED".equals(order.status())) {
            return Sla.NOT_APPLICABLE;
        }

        Parsed<Instant> orderTime=
            parseTime(order.orderAtText());

        if (!orderTime.ok()) {
            return Sla.NOT_EVALUATED_ORDER_TIME;
        }

        Parsed<Instant> paymentTime=
            parseTime(payment.paymentAtText());

        if (!paymentTime.ok()) {
            // The fixture has no invalid payment time.
            throw new IllegalStateException(
                "PAYMENT_TIME_UNAVAILABLE "+
                payment.id());
        }

        Duration delay=Duration.between(
            orderTime.value(),paymentTime.value());

        if (delay.isNegative()) {
            return Sla.FAIL_BEFORE_ORDER;
        }

        if (delay.compareTo(
            Duration.ofMinutes(10))>0) {
            return Sla.FAIL_LATE;
        }

        return Sla.PASS;
    }

    static void require(
        long actual,long expected,String label
    ) {
        if (actual!=expected) {
            throw new AssertionError(
                label+" expected="+expected+
                " actual="+actual);
        }
    }

    static void require(
        boolean condition,String label
    ) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    static String pct(
        int numerator,int denominator
    ) {
        if (denominator==0) return "N/A";

        return BigDecimal.valueOf(numerator)
            .multiply(BigDecimal.valueOf(100))
            .divide(
                BigDecimal.valueOf(denominator),
                2,RoundingMode.HALF_UP
            ).toPlainString()+"%";
    }


    public static void main(String[] args) {
        List<Customer> customerRaw=customers();
        List<Order> orderRaw=orders();
        List<Payment> paymentRaw=payments();

        Map<String,List<Customer>> customerRefs=
            customersById(customerRaw);
        Map<String,Order> orderById=
            canonicalOrders(orderRaw);
        Map<String,Payment> paymentById=
            canonicalPayments(paymentRaw);

        int customerBlankIds=0;
        int customerDateParsed=0;
        int orderAmountParsed=0;
        int orderTimeParsed=0;
        int paymentAmountParsed=0;

        for (Customer c : customerRaw) {
            if (key(c.id())==null) customerBlankIds++;
            if (parseTime(c.createdText()).ok()) {
                customerDateParsed++;
            }
        }

        for (Order o : orderRaw) {
            if (parseMoney(o.amountText()).ok()) {
                orderAmountParsed++;
            }
            if (parseTime(o.orderAtText()).ok()) {
                orderTimeParsed++;
            }
        }

        for (Payment p : paymentRaw) {
            if (parseMoney(p.amountText()).ok()) {
                paymentAmountParsed++;
            }
        }

        int confirmed=0;
        int confirmedAmountParsed=0;
        int confirmedAmountNonpositive=0;

        Map<String,Relationship> relationshipByOrder=
            new LinkedHashMap<>();
        Map<Relationship,Integer> relationshipCounts=
            new LinkedHashMap<>();

        for (Relationship relationship :
            Relationship.values()) {
            relationshipCounts.put(relationship,0);
        }

        for (Order order : orderById.values()) {
            if (!"CONFIRMED".equals(order.status())) {
                continue;
            }

            confirmed++;

            Parsed<Long> amount=
                parseMoney(order.amountText());

            if (amount.ok()) {
                confirmedAmountParsed++;

                if (amount.value()<=0) {
                    confirmedAmountNonpositive++;
                }
            }

            Relationship relationship=
                relationship(order,customerRefs);

            relationshipByOrder.put(
                order.id(),relationship);
            relationshipCounts.merge(
                relationship,1,Integer::sum);
        }

        int successLogical=0;
        int successNonpositive=0;
        int successWrongCurrency=0;
        int successOrphanOrder=0;
        int successOnDraft=0;
        int positiveSuccessVndCount=0;

        BigInteger positiveSuccessVndSum=
            BigInteger.ZERO;

        Map<String,BigInteger> paidByOrder=
            new HashMap<>();

        Map<String,Sla> slaByPayment=
            new LinkedHashMap<>();
        Map<Sla,Integer> slaCounts=
            new LinkedHashMap<>();

        for (Sla state : Sla.values()) {
            slaCounts.put(state,0);
        }

        for (Payment payment : paymentById.values()) {
            Sla state=sla(payment,orderById);

            slaByPayment.put(payment.id(),state);
            slaCounts.merge(state,1,Integer::sum);

            if (!"SUCCESS".equals(payment.status())) {
                continue;
            }

            successLogical++;
            Parsed<Long> amount=
                parseMoney(payment.amountText());

            if (amount.ok()
                && amount.value()<=0) {
                successNonpositive++;
            }

            if (!"VND".equals(payment.currency())) {
                successWrongCurrency++;
            }

            Order parent=
                orderById.get(payment.orderId());

            if (parent==null) {
                successOrphanOrder++;
            } else if (!"CONFIRMED".equals(
                parent.status())) {
                successOnDraft++;
            }

            if (amount.ok()
                && amount.value()>0
                && "VND".equals(payment.currency())) {
                BigInteger money=BigInteger.valueOf(
                    amount.value());

                positiveSuccessVndCount++;
                positiveSuccessVndSum=
                    positiveSuccessVndSum.add(money);

                paidByOrder.merge(
                    payment.orderId(),money,
                    BigInteger::add);
            }
        }

        int reconcilableOrders=0;
        int amountMatched=0;
        int paidAbove=0;
        int paidBelow=0;

        BigInteger grossSum=BigInteger.ZERO;
        BigInteger paidSum=BigInteger.ZERO;

        for (Order order : orderById.values()) {
            Parsed<Long> gross=
                parseMoney(order.amountText());

            if (!"CONFIRMED".equals(order.status())
                || !"VND".equals(order.currency())
                || !gross.ok()
                || gross.value()<=0) {
                continue;
            }

            reconcilableOrders++;
            BigInteger expected=BigInteger.valueOf(
                gross.value());
            BigInteger paid=paidByOrder.getOrDefault(
                order.id(),BigInteger.ZERO);

            grossSum=grossSum.add(expected);
            paidSum=paidSum.add(paid);

            int comparison=paid.compareTo(expected);

            if (comparison==0) {
                amountMatched++;
            } else if (comparison>0) {
                paidAbove++;
            } else {
                paidBelow++;
            }
        }

        // Fixture-size invariants.
        require(customerRaw.size(),12,"customer raw rows");
        require(orderRaw.size(),18,"order raw rows");
        require(paymentRaw.size(),23,"payment raw rows");
        require(customerRefs.size(),10,"distinct customer IDs");
        require(customerBlankIds,1,"blank customer IDs");
        require(
            customerRefs.get("CU007").size(),2,
            "CU007 physical refs");
        require(orderById.size(),17,"logical orders");
        require(paymentById.size(),22,"logical payments");
        require(confirmed,15,"confirmed logical orders");
        require(successLogical,19,"logical SUCCESS payments");

        // Parser coverage invariants.
        require(customerDateParsed,11,"customer time parsed");
        require(orderAmountParsed,17,"order amount parsed");
        require(orderTimeParsed,17,"order time parsed");
        require(paymentAmountParsed,22,"payment amount parsed");
        require(
            confirmedAmountParsed,14,
            "confirmed amount parsed");
        require(
            confirmedAmountNonpositive,2,
            "confirmed nonpositive amounts");

        // Referential and temporal invariants.
        require(
            relationshipCounts.get(Relationship.PASS),
            8,"relationship PASS");
        require(
            relationshipCounts.get(
                Relationship.MISSING_CHILD_KEY),
            1,"missing customer key");
        require(
            relationshipCounts.get(
                Relationship.ORPHAN_NO_PARENT),
            1,"physical customer orphan");
        require(
            relationshipCounts.get(
                Relationship.PARENT_INACTIVE),
            1,"inactive parent");
        require(
            relationshipCounts.get(
                Relationship.AMBIGUOUS_PARENT),
            1,"duplicate parent");
        require(
            relationshipCounts.get(
                Relationship.ORDER_TIME_NOT_EVALUATED),
            1,"bad order time");
        require(
            relationshipCounts.get(
                Relationship.PARENT_TIME_NOT_EVALUATED),
            1,"bad parent time");
        require(
            relationshipCounts.get(
                Relationship.CUSTOMER_CREATED_AFTER_ORDER),
            1,"customer created after order");

        require(
            relationshipByOrder.get("ORD005")
                ==Relationship.ORPHAN_NO_PARENT,
            "ORD005 orphan");
        require(
            relationshipByOrder.get("ORD006")
                ==Relationship.MISSING_CHILD_KEY,
            "ORD006 missing key");
        require(
            relationshipByOrder.get("ORD009")
                ==Relationship.AMBIGUOUS_PARENT,
            "ORD009 ambiguous parent");
        require(
            relationshipByOrder.get("ORD015")
                ==Relationship.CUSTOMER_CREATED_AFTER_ORDER,
            "ORD015 created-after-order");
        require(
            relationshipByOrder.get("ORD016")
                ==Relationship.PARENT_TIME_NOT_EVALUATED,
            "ORD016 date UNKNOWN");

        // Payment status/SLA invariants.
        require(successNonpositive,2,"nonpositive SUCCESS");
        require(successWrongCurrency,1,"wrong currency");
        require(successOrphanOrder,1,"orphan payment");
        require(successOnDraft,1,"SUCCESS on DRAFT");
        require(
            slaCounts.get(Sla.PASS),15,
            "SLA PASS");
        require(
            slaCounts.get(Sla.FAIL_LATE),1,
            "late payment");
        require(
            slaCounts.get(Sla.FAIL_BEFORE_ORDER),0,
            "before-order payment");
        require(
            slaCounts.get(Sla.NOT_EVALUATED_NO_ORDER),
            1,"SLA missing Order");
        require(
            slaCounts.get(Sla.NOT_EVALUATED_ORDER_TIME),
            1,"SLA invalid Order time");
        require(
            slaCounts.get(Sla.NOT_APPLICABLE),
            4,"SLA not applicable");

        require(
            slaByPayment.get("PAY020")
                ==Sla.FAIL_LATE,
            "PAY020 very late");
        require(
            slaByPayment.get("PAY017")
                ==Sla.NOT_APPLICABLE,
            "PAY017 DRAFT");
        require(
            slaByPayment.get("PAY018")
                ==Sla.NOT_EVALUATED_NO_ORDER,
            "PAY018 orphan");

        // Money must be counted only once per
        // logical payment; no raw JOIN fan-out.
        require(
            positiveSuccessVndCount,16,
            "positive VND SUCCESS logical payments");
        require(
            positiveSuccessVndSum.longValueExact(),
            1_321_000L,
            "positive VND success source signal sum");
        require(
            reconcilableOrders,11,
            "amount-reconcilable Orders");
        require(amountMatched,10,"matched amount Orders");
        require(paidAbove,1,"above-gross Orders");
        require(paidBelow,0,"below-gross Orders");
        require(
            grossSum.longValueExact(),1_109_000L,
            "gross amount total");
        require(
            paidSum.longValueExact(),1_149_000L,
            "paid source signal total");
        require(
            paidByOrder.get("ORD002").longValueExact(),
            290_000L,
            "ORD002 after late payment");

        System.out.printf(Locale.ROOT,
            "customer_raw=%d order_raw=%d "+
            "payment_raw=%d%n",
            customerRaw.size(),orderRaw.size(),
            paymentRaw.size());

        System.out.printf(Locale.ROOT,
            "customer_ids=%d order_logical=%d "+
            "confirmed_logical=%d payment_logical=%d "+
            "success_logical=%d%n",
            customerRefs.size(),orderById.size(),
            confirmed,paymentById.size(),
            successLogical);

        System.out.printf(Locale.ROOT,
            "customer_time_parsed=%d/12 "+
            "order_amount_parsed=%d/18 "+
            "order_time_parsed=%d/18 "+
            "payment_amount_parsed=%d/23%n",
            customerDateParsed,orderAmountParsed,
            orderTimeParsed,paymentAmountParsed);

        System.out.printf(Locale.ROOT,
            "relationship_pass=%d/15 "+
            "missing=1 orphan=1 inactive=1 "+
            "ambiguous=1 time_unknown=2 "+
            "created_after=1%n",
            relationshipCounts.get(Relationship.PASS));

        System.out.printf(Locale.ROOT,
            "sla_pass=%d sla_late=%d "+
            "sla_not_evaluated=%d "+
            "sla_not_applicable=%d%n",
            slaCounts.get(Sla.PASS),
            slaCounts.get(Sla.FAIL_LATE),
            slaCounts.get(Sla.NOT_EVALUATED_NO_ORDER)
              +slaCounts.get(
                Sla.NOT_EVALUATED_ORDER_TIME),
            slaCounts.get(Sla.NOT_APPLICABLE));

        System.out.printf(Locale.ROOT,
            "positive_vnd_success_n=%d "+
            "positive_vnd_success_sum=%s%n",
            positiveSuccessVndCount,
            positiveSuccessVndSum);

        System.out.printf(Locale.ROOT,
            "reconciliation_orders=%d matched=%d "+
            "above=%d gross=%s paid=%s%n",
            reconcilableOrders,amountMatched,
            paidAbove,grossSum,paidSum);

        System.out.printf(Locale.ROOT,
            "amount_parse_coverage_confirmed=%s "+
            "sla_pass_given_evaluated=%s%n",
            pct(confirmedAmountParsed,confirmed),
            pct(
                slaCounts.get(Sla.PASS),
                slaCounts.get(Sla.PASS)
                  +slaCounts.get(Sla.FAIL_LATE)));
    }
}
~~~

### 25.2. Expected Output

~~~text
customer_raw=12 order_raw=18 payment_raw=23
customer_ids=10 order_logical=17 confirmed_logical=15 payment_logical=22 success_logical=19
customer_time_parsed=11/12 order_amount_parsed=17/18 order_time_parsed=17/18 payment_amount_parsed=22/23
relationship_pass=8/15 missing=1 orphan=1 inactive=1 ambiguous=1 time_unknown=2 created_after=1
sla_pass=15 sla_late=1 sla_not_evaluated=2 sla_not_applicable=4
positive_vnd_success_n=16 positive_vnd_success_sum=1321000
reconciliation_orders=11 matched=10 above=1 gross=1109000 paid=1149000
amount_parse_coverage_confirmed=93.33% sla_pass_given_evaluated=93.75%
~~~

### 25.3. Why This Java 17 Model Is Useful

- `record` models immutable source rows; `OrderPayload/PaymentPayload` compare **business content** without treating a different `sourceRow` as a new business entity.
- `Parsed<T>` carries a typed value or `errorCode`; `parseMoney("12x00")` differs from `parseMoney("-500")`, and `parseTime("2026-02-30...")` prevents fabricated chronology.
- `Map<String,List<Customer>>` retains **both Customer rows for CU007** so ambiguous references are detected.
- `canonicalOrders/canonicalPayments` collapse only when payloads are identical. If a source version emits conflicting payloads, the demo **throws an explicit exception**; production must quarantine and record a conflict finding rather than letting the entire job crash and lose evidence.
- `relationship` returns one priority-ordered reason code; a PASS in relationship **does not replace** amount/currency/accuracy PASS.
- `sla` checks `SUCCESS` on CONFIRMED Orders with typed timestamps, then compares `Duration`; PAY020 is flagged late, while PAY018/PAY012 are not falsely scored on-time.
- `BigInteger` is used when summing simulated source totals to avoid unexpected overflow; if real money has fractional parts, use `BigDecimal` or an integer minor-unit contract.
- Assertions anchor **logical vs physical counts** and per-key outcomes. Any fan-out bug or fixture mutation triggers a mismatch instead of producing a falsely green dashboard.
- **Do not use this code directly to adjust real monetary amounts**: it lacks settlement sources, FX, chargebacks/refunds, time-effective Customer statuses, and persistence.

### 25.4. Implementation Limitations Compared to Production

1. No `tenant_id` in the Java records; production needs scoped typed keys rather than joining all tenants under the same `customer_id`.
2. No source/customer SCD2 versions or effective intervals; ACTIVE status is interpreted against a fixed lesson snapshot rather than historically accurate as-of records.
3. No full JSON schema/presence distinction, unified Unicode normalization, or strict source manifests.
4. No reference source readiness; production must emit `UNKNOWN_REFERENCE` when MDM is incomplete.
5. No bank/PSP pay-success verification, so outputs represent **source-declared paid signals**.
6. `LinkedHashMap` lives only in-process; restarts lose state and provide no exactly-once effect guarantees.
7. `throw IllegalStateException` on conflicting duplicates exposes bugs in the demo, whereas production must **quarantine + continue safely** per business contract.
8. `parseTime` uses ISO with offset and `trim()` on an ASCII fixture; production should also test Unicode whitespace, DST, default timezones, and SQL parser parity.
9. No audit approvals, incidents, public metric publication, transactional outbox, or consumer ACK.
10. The code in this lesson is **instructional material**, not compiled/tested at STEP 4; dedicated QA and integration testing belong to a separate phase.

## 26. Operations, Cleansing, and Error Handling in an Integrated Pipeline

A finding only creates value when backed by an **owner, impact level, containment measure, remediation path, evidence, and re-evaluation**. There is no safe one-size-fits-all "auto-fix" for every Customer/Order/Payment defect.

### 26.1. Remediation Assignment Table on the Fixture

| Finding / Group | Party to Verify | Allowed Action After Approval | Prohibited Action |
|---|---|---|---|
| C11 blank Customer ID | CRM/source owner | Populate proper ID with source evidence | Invent an arbitrary ID and treat as valid person |
| CU007 duplicate conflicting emails | MDM/data steward | Verify versions/identity, merge or update mapping with history | `LIMIT 1` by row ID |
| C03 invalid email | Customer producer/contract owner | Correct address from verified source | Append `@example.test` automatically |
| C05 NULL email | CRM owner | Correct if required by policy | Attach another customer's email |
| C06 country XX | Country/code catalog steward | Determine whether XX is invalid code or VN-only rule is wrong | Silently change XX→VN |
| C09 invalid created_at | CRM source/time owner | Repair timestamp using event evidence | Change Feb 30 to Mar 02 without evidence |
| C04 INACTIVE/ORD004 | Customer/status business owner | Verify effective status at order time; grant exception if valid | Force ACTIVE so Payment PASSES |
| ORD005 Customer CU999 orphan | Order producer + MDM owner | Verify true ID/authority; issue source correction | Create a "ghost Customer" |
| ORD006 missing child key | Order producer | Backfill key with provenance | Default to CU001 |
| ORD007 gross text `12x00` | Order producer/parser owner | Fix raw representation, re-verify amount | Change to 12000 without evidence |
| ORD008 −500 / ORD013 0 | Business rule owner | Check if misrouted refund/adjustment feed; reroute if needed | Apply `ABS()` or change 0 to 1 |
| ORD010 USD | Currency/payment owner | Route to proper currency or FX per authority/time | Relabel as VND and sum directly |
| ORD012 invalid timestamp | Order producer | Fix from source event-time evidence | Fill `now()` to pass check |
| ORD014 exact physical dup | Ingestion/idempotency owner | Canonicalize to one logical Order, retain raw attempts | Delete raw history without audit |
| ORD015 Customer created after Order | CRM+Order owner | Investigate onboarding/backfill/clock/version | Alter `order_at` to fit narrative |
| ORD016 parent created time unknown | CRM source owner | Fix Customer time then re-evaluate chronology | Mark temporal PASS while parent is invalid |
| PAY014 exact delivery dup | Payment platform owner | Deduplicate by payment ID+payload+version | `SUM(DISTINCT amount)` across all Payments |
| PAY017 SUCCESS on DRAFT | Order/payment lifecycle owner | Verify state transition; hold/reconcile side effects | Promote DRAFT Order to CONFIRMED without authority |
| PAY018 missing Order ORD999 | Order producer/payment owner | Check source completeness, mapping, re-evaluate | Synthesize a zero-amount Order |
| PAY019 amount `abc` (FAILED) | Payment parser/source owner | Record parse finding, fix if field required | Coerce to 0 or count in SUCCESS |
| PAY020 late +40.000 | Payment/settlement owner | Check refund/duplicate/extra charge, restatement | Silently delete Payment or alter event time |

### 26.2. Four Control Behaviors Before Resolution

1. **HOLD:** block publishing financial/identity-critical actions when required evidence is missing, conflicts exist, or defects risk downstream side effects.
2. **QUARANTINE:** isolate affected raw entities from downstream pipelines while preserving source refs and replay criteria. Never delete inputs.
3. **PROVISIONAL:** allow consumers to receive the verified subset with explicit **scope, gaps, unknowns, expiry, and residual risk**, if permitted by contract.
4. **CONTINUE_WITH_APPROVED_EXCEPTION:** record exception ID, owner, reason, valid-time, expiry, and accepted risk. An exception **never converts a FAIL into valid data**.
5. **RETRY/RE-EVALUATE:** reserved for transient execution/source-readiness issues; use bounded backoff, absolute deadline, and idempotency. Do not endlessly retry an unchanged `"12x00"` string.

Each behavior requires **approval authority**. For instance, holding PAY020 for reconciliation does not mean automatically refunding the payment; reversing a financial transaction is a business action requiring authority.

### 26.3. Audited Remediation Workflow

~~~mermaid
flowchart TD
 A["Rule finding + source evidence"] --> B{"Source/authority sufficient?"}
 B -- "No" --> C["UNKNOWN / hold / restore source"]
 B -- "Yes" --> D["Assign producer/MDM/payment owner"]
 D --> E["Root cause verified"]
 E --> F["Approved correction or policy change"]
 F --> G["New source version, immutable history"]
 G --> H["Parse + business + referential + time"]
 H --> I["Reconcile payment & consumer state"]
 I --> J{"All required checks and ACK pass?"}
 J -- "No" --> D
 J -- "Yes" --> K["Resolve issue + monitor + prevent recurrence"]
 C --> B
~~~

A correction must record at minimum:

~~~text
correction_id, correction_type
source_system, tenant_id, entity_type, entity_business_key
before_source_version, after_source_version
before_raw_evidence_ref, after_raw_evidence_ref
reason_code, root_cause_evidence, authorized_actor
business_valid_time, correction_recorded_time
rule_policy_version, reference_snapshot_id
old_evaluation_id, new_evaluation_generation
downstream_impacts, replay_idempotency_key
publication_version, consumer_ACKs, approval_and_residual_risk
~~~

**Do not delete historical results**: the number of errors that actually occurred in prior source versions must remain reproducible. When a correction changes population or eligibility, recompute both **numerator and denominator** of KPIs.

### 26.4. Data Lacking an Independent Source of Truth

Without a settlement ledger or bank evidence, we only know that the Payment source self-reported `SUCCESS`. Even if gross and paid-signal SUMs match, that **is not proof that cash arrived in the bank account**. Retain `ACCURACY_NOT_VERIFIED_EXTERNALLY` as a metadata/coverage gap rather than fabricating a data FAIL or PASS.

### 26.5. Reporting for Two Different Audiences

**Data/engineering on-call** needs raw row refs, parser errors, source manifests, affected keys, query plans, rule execution states, and remediation owners.

**Business/finance consumers** need verified source counts, held counts, financially impacted Orders, cutoff times, reference coverage, restatement impact, residual risk, and **approved decisions**. Never hand them a meaningless total like "17 bad records."

## 27. Monitoring and Alerting From the Practice Case

### 27.1. Proposed Alert Taxonomy

| Alert ID | Group | Illustrative Condition | Handling Direction |
|---|---|---|---|
| `DQ.CUST.ID_MISSING` | Completeness | Blank customer key >0 | CRM source; ID correction |
| `DQ.CUST.IDENTITY_CONFLICT` | Uniqueness | One Customer key has ≥2 conflicting payloads | MDM steward; hold identity matching |
| `DQ.ORDER.AMT_PARSE` | Validity | Unparseable amount text | Producer/parser; quarantine |
| `DQ.ORDER.CUSTOMER_ORPHAN` | Referential | Parent absent from CLOSED authority | Order producer/MDM; inspect full keys |
| `DQ.ORDER.CUSTOMER_INACTIVE` | Consistency | Inactive at order as-of | Customer business owner |
| `DQ.ORDER.CUSTOMER_CREATED_LATE` | Temporal | Customer created after order | Temporal/source RCA |
| `DQ.PAY.SUCCESS_ON_DRAFT` | Consistency | SUCCESS references DRAFT Order | Lifecycle/payment owner |
| `DQ.PAY.DUPLICATE_DELIVERY` | Uniqueness | Same payment ID/source version payload repeated | Idempotency owner |
| `DQ.PAY.SLA_LATE` | Timeliness | SUCCESS outside 10-min deadline | Payment pipeline/business |
| `DQ.PAY.PAID_ABOVE_GROSS` | Consistency/accuracy investigation | Valid paid signal sum > gross | Finance/settlement reconciliation |
| `DQ.REFERENCE.NOT_READY` | Source readiness | Authority shard/snapshot incomplete | MDM/platform |
| `DQ.RULE.NOT_EVALUATED` | Check execution | Critical rule skipped/timeout | DQ runner/DBA |
| `DQ.PUBLICATION.STALE` | Publication | Old snapshot shown as FINAL | Publication owner |

**Do not assign a single count threshold to all rules.** One conflicting duplicate may be immediately critical if side effects are non-idempotent; a malformed email may be batched periodically; an unavailable source checker may trigger HOLD even with zero confirmed data failures.

### 27.2. Sample Alert Contract

~~~yaml
alert_id: DQ.PAY.PAID_ABOVE_GROSS
rule_id: ORDER-PAID-SUM
asset: ORDER_PAYMENT_INTEGRATED
primary_group: CONSISTENCY
scope:
  tenant: T1
  business_date: "2026-12-09"
  currency: VND
entity_grain: logical_order_id
source_snapshots:
  customer: CUST-20261210-01
  order: ORD-20261210-01
  payment: PAY-20261210-01
policy_version: DQ-INTEGRATED-V1
metric:
  numerator: reconciled_orders_paid_above_gross
  denominator: amount_reconcilable_confirmed_orders
  observed_numerator: 1
  observed_denominator: 11
business_gate: APPROVAL_REQUIRED_FOR_CRITICAL_ACTION
primary_owner: PAYMENT_FINANCE_OWNER
secondary_owner: DATA_QUALITY_ONCALL
runbook_id: RUNBOOK-ORDER-PAYMENT-RECONCILIATION
close_requires:
  - VERIFIED_CAUSE
  - VERSIONED_CORRECTION_OR_APPROVED_EXCEPTION
  - FULL_REVALIDATION
  - DOWNSTREAM_RECONCILIATION
  - CONSUMER_ACK
~~~

This is an illustrative configuration; role names and thresholds are synthetic. Real systems also need `first_seen`, `last_seen`, confidence, severity, source-close evidence, minimum denominator, correlation/incident key, and on-call rota routing.

### 27.3. Group-Specific Issues Requiring Dedicated Owners

- **C09 invalid date**: fix Customer time in CRM, never alter Order time to evade chronology.
- **CU007 conflicting identity**: data steward determines the true Customer and update history; do not cancel a payment just because a customer row is duplicated.
- **ORD005 orphan**: requires closed Customer authority; check whether CU999 exists in another namespace or producer mapping failed.
- **ORD014/PAY014 duplicates**: protect idempotency, distinguishing transport retries from business duplicates.
- **PAY020 overage**: investigate settlement/refund/correction; **do not claim real overpayment occurred** based solely on synthetic signals.
- **Checker timeout reading Reference**: UNKNOWN, never classify all customer keys as orphans or PASS.

### 27.4. Hysteresis and Incident Keys

Rate-based metrics may need persistence: e.g., open when `missing_rate>0.5%` across two complete periods, close when below `0.3%` for three periods with sufficient correction evidence. Critical synchronous gates must **not** wait two periods if financial loss risk is immediate.

An incident key should include `(alert_id,tenant,asset,window,policy_version)`; an alert occurrence key adds `(checkpoint/evaluation_generation)`. Retries on the same checkpoint only update occurrence metadata without opening new tickets; persistent breaches on new checkpoints update the OPEN incident. If a RESOLVED issue recurs, reopen or create a new incident generation per policy.

## 28. Mandatory Integrated Test Matrix

| Test | Fixture/Scenario | Correct Conclusion |
|---|---|---|
| 1 | Customer C11 blank ID | MISSING_CHILD/IDENTITY_REQUIRED, do not invent ID |
| 2 | Customer CU007 with 2 emails | AMBIGUOUS_IDENTITY, no LIMIT 1 |
| 3 | Customer C03 email missing `@` | INVALID_EMAIL_SHAPE, does not prove wrong identity |
| 4 | Customer C05 email NULL | MISSING_EMAIL, not a parse error |
| 5 | Customer C06 country XX | COUNTRY_OUTSIDE_POLICY per VN-only |
| 6 | Customer C09 date Feb 30 | DATE_CONVERSION_ERROR |
| 7 | Customer CU010 created 10/12, ORD015 on 09/12 | CUSTOMER_CREATED_AFTER_ORDER |
| 8 | ORD005 CU999 physical orphan | ORPHAN when reference CLOSED |
| 9 | ORD006 blank `customer_id` | MISSING_CHILD_KEY, not ORPHAN |
| 10 | ORD004 CU004 INACTIVE | PARENT_INACTIVE, not physical orphan |
| 11 | ORD009 CU007 has two parent candidates | AMBIGUOUS_PARENT, not PASS |
| 12 | ORD016 parent created date invalid | CHRONOLOGY_NOT_EVALUATED |
| 13 | ORD007 amount `12x00` | INVALID_INTEGER_TEXT, positivity NOT_EVALUATED |
| 14 | ORD008 gross −500 | BUSINESS_AMOUNT_NOT_POSITIVE |
| 15 | ORD013 gross=0 | BUSINESS_AMOUNT_NOT_POSITIVE |
| 16 | ORD010 gross USD | BUSINESS_CURRENCY_NOT_ALLOWED |
| 17 | ORD012 order time Feb 30 | TIME_CONVERSION_ERROR, SLA NOT_EVALUATED |
| 18 | ORD011 CANCELLED | Excluded from confirmed revenue scope |
| 19 | ORD017 DRAFT | Excluded from confirmed revenue scope |
| 20 | O14/O15 both ORD014 | 2 physical, 1 logical if exact |
| 21 | P14/P15 both PAY014 | 2 physical, 1 logical if exact |
| 22 | Raw JOIN O14/O15×P14/P15 | 4 wrong rows; canonical SUM 150000 |
| 23 | ORD002 PAY002+PAY003 | Valid split payment 250000 |
| 24 | ORD002 plus PAY020 40000 next day | Late, total paid signal 290000, over by 40000 |
| 25 | PAY019 FAILED amount `abc` | Parse error; excluded from SUCCESS amount |
| 26 | PAY021 FAILED amount 20000 | Not summed into revenue |
| 27 | PAY022 REFUNDED amount 30000 | Not summed as SUCCESS, needs separate refund policy |
| 28 | PAY009 SUCCESS amount −500 | BUSINESS_AMOUNT_NOT_POSITIVE |
| 29 | PAY013 SUCCESS amount 0 | BUSINESS_AMOUNT_NOT_POSITIVE |
| 30 | PAY011 SUCCESS USD | Not summed as VND |
| 31 | PAY017 SUCCESS on DRAFT | State consistency FAIL; SLA NOT_APPLICABLE |
| 32 | PAY018 references ORD999 | PAYMENT_ORPHAN; timing NOT_EVALUATED |
| 33 | PAY012 references Order invalid time | SLA NOT_EVALUATED |
| 34 | Reference Customer manifest OPEN | Referential UNKNOWN, not FINAL physical orphan |
| 35 | Payment source manifest OPEN | Missing Payment inconclusive |
| 36 | One-sided left join missing parent | Retain unmatched rows, no INNER JOIN |
| 37 | Identical payment amount, different payment IDs | Do not use `SUM(DISTINCT amount)` |
| 38 | Same payment ID conflicting amount | HOLD identity, do not pick first |
| 39 | Parser throws error on unrelated DB outage | CHECK_ERROR, not Data FAIL |
| 40 | Source publishes one correction twice | Idempotent evaluation, do not multiply issues |
| 41 | Correction changes denominator | Recompute numerator and denominator |
| 42 | Bank ledger absent | Accuracy UNKNOWN/NOT_VERIFIED, not auto PASS |
| 43 | Drift in amount but valid business campaign | Review baseline, do not auto-quarantine |
| 44 | Different UTC offset but same Instant | Same business-day membership |
| 45 | Clock skew and stalled watermark | SOURCE/TIMELINESS triage, do not alter `event_at` |
| 46 | Amount SUM overflows long | Aggregation type capacity issue, do not blame each record |
| 47 | Source rows = expected but duplicate hides missing | Exact key-set comparison catches the gap |
| 48 | Alert re-sent same checkpoint | One incident occurrence, no duplicate paging |
| 49 | Data repaired but consumer has not ACKed | Do not mark RESOLVED prematurely |
| 50 | Required DQ rule NOT_EVALUATED | HOLD/UNKNOWN per criticality, no green dashboard |

### 28.1. Test PASS Is Not Data PASS

A unit test PASSING because the engine **correctly detected an error** does not make the inspected Order/Payment good data. For example, ORD005 test PASS means SQL/Java **correctly flagged `ORPHAN_NO_PARENT`**, not that ORD005 passes referential integrity. Test reports must separate **test execution PASS** from **data-quality rule FAIL**.

### 28.2. Boundary Tests to Add When Changing Input Contracts

- `Long.MIN_VALUE/MAX_VALUE` and ±1 outside range.
- Decimal/currency scale, leading zeros, `+` signs, Unicode digits, locale.
- `NULL`/empty/whitespace/literal `"NULL"` in keys.
- ISO offset `Z`, `+07:00`, missing offset, leap years, and non-existent dates.
- `≤10 minutes` exact boundary; `10 minutes + 1 second` late.
- Payment SUCCESS before Order; late correction beyond period close.
- Order DRAFT transitioning to CONFIRMED across event sequence, source version/recorded-time.
- Same Order/Payment ID with changing payload and unclear authority.
- Customer ACTIVE/INACTIVE by valid-time, SCD2 overlapping/gaps.
- Empty dataset, incomplete source manifest, rule timeout, missing consumer ACK.

### 28.3. Testing Limitations in This Lesson

This lesson presents **golden inputs and expected outcomes**, without claiming Java/SQL was executed in STEP 4. When implementing a real workflow, run it in a test environment, verify per-entity/per-rule outputs, and test failure modes via integration tests, fault injection, source manifests, and consumer reconciliation. Dedicated QA of the entire module is a separate process.

## 29. Independent Exercise: Surveying Another Store Chain

A test store `SHOP_B` provides **8 Customer rows, 11 Order rows, and 15 Payment rows**. All three source snapshots are **assumed CLOSED/EXHAUSTIVE**; business date `2026-12-09 Asia/Ho_Chi_Minh`, all money values in **whole VND**, with statuses and source versions held fixed. Only CONFIRMED Orders belong to the revenue population. Each Payment has one business ID, though it may have multiple physical deliveries. The SUCCESS Payment deadline is **≤10 minutes after CONFIRMED Order**, measured by event-time.

### 29.1. SHOP_B Customer Dataset

| Raw | customer_id | status | email | created_at |
|---|---|---|---|---|
| K01 | B001 | ACTIVE | bao@example.test | 01/12 08:00+07 |
| K02 | B002 | ACTIVE | linh@example.test | 01/12 09:00+07 |
| K03 | B003 | **INACTIVE** | mai@example.test | 02/12 08:00+07 |
| K04 | B004 | ACTIVE | **SQL NULL** | 02/12 09:00+07 |
| K05 | B005 | ACTIVE | ngan@example.test | 03/12 08:00+07 |
| K06 | **B005** | ACTIVE | **ngan2@example.test** | 03/12 08:00+07 |
| K07 | B006 | ACTIVE | oi@example.test | **2026-02-30 09:00+07** |
| K08 | **blank** | ACTIVE | phong@example.test | 04/12 08:00+07 |

All Customers in the fixture belong to the same synthetic tenant/namespace; there is insufficient evidence to merge K05/K06 into one canonical Customer because their emails differ.

### 29.2. SHOP_B Order Dataset

| Raw | order_id | customer_id | gross_amount_text | order_at | status |
|---|---|---|---|---|---|
| J01 | Q001 | B001 | 100000 | 09:00 | CONFIRMED |
| J02 | Q002 | B002 | 200000 | 09:10 | CONFIRMED |
| J03 | Q003 | B003 | 50000 | 09:20 | CONFIRMED |
| J04 | Q004 | **B999** | 80000 | 09:30 | CONFIRMED |
| J05 | Q005 | **blank** | 60000 | 09:40 | CONFIRMED |
| J06 | Q006 | **B005** | 90000 | 09:50 | CONFIRMED |
| J07 | Q007 | B004 | **ab12** | 10:00 | CONFIRMED |
| J08 | Q008 | B001 | **−100** | 10:10 | CONFIRMED |
| J09 | Q009 | B002 | 150000 | 10:20 | CONFIRMED |
| J10 | **Q009** | B002 | 150000 | 10:20 | CONFIRMED, exact duplicate J09 |
| J11 | Q010 | B006 | 120000 | 10:30 | **DRAFT** |

Times without a date follow ISO format with offset `+07:00`, e.g., 09:00 is `2026-12-09T09:00:00+07:00`. Do not force-cast amount `ab12`; Customer K07/B006 has an invalid created time, yet Q010 is DRAFT so it falls outside the CONFIRMED Orders Customer relationship cohort.

### 29.3. SHOP_B Payment Dataset

| Raw | payment_id | order_id | amount_text | payment_at | status |
|---|---|---|---|---|---|
| Z01 | PM001 | Q001 | 100000 | 09:05 | SUCCESS |
| Z02 | PM002 | Q002 | 120000 | 09:15 | SUCCESS |
| Z03 | PM003 | Q002 | 80000 | 09:18 | SUCCESS |
| Z04 | PM004 | Q003 | 50000 | 09:25 | SUCCESS |
| Z05 | PM005 | Q004 | 80000 | 09:35 | SUCCESS |
| Z06 | PM006 | Q005 | 60000 | 09:45 | SUCCESS |
| Z07 | PM007 | Q006 | 90000 | 09:55 | SUCCESS |
| Z08 | PM008 | Q007 | 12000 | 10:05 | SUCCESS |
| Z09 | PM009 | Q008 | **−100** | 10:15 | SUCCESS |
| Z10 | PM010 | Q009 | 150000 | 10:25 | SUCCESS |
| Z11 | **PM010** | Q009 | 150000 | 10:25 | SUCCESS, exact duplicate Z10 |
| Z12 | PM011 | **Q010** | 120000 | 10:35 | SUCCESS on DRAFT |
| Z13 | PM012 | **Q999** | 30000 | 10:45 | SUCCESS orphan |
| Z14 | PM013 | Q002 | **20000** | **10/12 10:00+07** | SUCCESS late |
| Z15 | PM014 | Q001 | **bad** | 09:07 | FAILED |

The dataset contains no REFUNDED, USD, or invalid Payment timestamp; however, learners must still explain how those affect design. Duplicate rows must be checked for matching payload/source version rather than blindly running `DROP DUPLICATES` prior to profiling.

## 30. 50 Practice Questions on the SHOP_B Dataset

### 30.1. Data Inventory and Customer Profiling

1. How many physical rows are in each table, and what is the total physical row count?
2. How many Customer rows have a nonblank ID, and how many distinct nonblank IDs exist?
3. How many duplicate Customer ID key groups exist, and which ID?
4. How should a Customer ID duplicated with differing emails be classified?
5. How many Customers have a missing ID, missing email, INACTIVE status, and unparseable `created_at`?
6. Can we state "6 Customer IDs = 6 verified unique real customers"?
7. If the Customer source is not CLOSED, can we conclude B999 definitely does not exist?
8. Why is an invalid Customer `created_at` a conversion error whereas an Order created before a Customer with a valid timestamp is a business error?
9. Why is an email regex alone insufficient to conclude a real customer exists?
10. Which additional fields are needed in the Customer source for multi-tenant and SCD2 deployments?

### 30.2. Order Scope and Customer Relationship

11. How many physical Order rows and distinct Order IDs exist across the entire source?
12. How many physical CONFIRMED Orders and logical CONFIRMED Orders exist?
13. Which Order key is an exact duplicate; why must raw evidence be preserved?
14. Which CONFIRMED Orders are missing a Customer key vs being a physical orphan?
15. Which Order references an INACTIVE Customer?
16. Which Order has an ambiguous Customer parent?
17. How many CONFIRMED Orders PASS the relationship check under the simplified policy?
18. Among the 9 logical CONFIRMED Orders, how many gross amounts can be parsed?
19. How many CONFIRMED Orders have a non-positive gross amount after parsing?
20. How many CONFIRMED Orders have positive gross amount, VND currency, and are eligible for amount reconciliation?
21. Why is Q007 not scored `AMOUNT_NOT_POSITIVE` when raw text is `ab12`?
22. Q010 is DRAFT: should it be included in the confirmed revenue denominator?
23. Why can we not pick `MAX(email)` of K05/K06 to declare Q006 has a valid Customer?
24. Compute the missing Customer key rate and strict physical orphan rate on the logical CONFIRMED scope.
25. Compute the relationship PASS rate on the logical CONFIRMED scope.

### 30.3. Payment Profiling and Reconciliation

26. How many physical Payment rows, unique Payment IDs, and logical SUCCESS Payments exist?
27. Which Payment is an exact duplicate, and how would a raw JOIN multiply Q009's paid amount?
28. How many SUCCESS Payments have amount ≤0, and which payment?
29. Which Payment is SUCCESS on DRAFT, and which payment is an orphan Order?
30. How many amount conversion errors exist in Payment raw? Is it a SUCCESS business error?
31. How many SUCCESS Payments are eligible for the 10-minute SLA check? How many PASS/LATE?
32. Across all canonical Payments, how many are NOT_APPLICABLE and NOT_EVALUATED for SLA?
33. What is Q002's total SUCCESS paid signal within 10 minutes? What is it if including late PM013?
34. Exactly how many Orders are eligible for amount reconciliation (CONFIRMED, VND, parsed gross>0)?
35. Among those Orders, how many matched and how many paid above gross?
36. What is the total gross VND of the reconcilable Orders?
37. What is the total paid signal VND on the reconcilable Orders?
38. How many positive-amount logical SUCCESS VND payments exist across the entire dataset?
39. What is the total positive SUCCESS VND signal across all Payments? Why does it differ from the paid total on the 7 reconcilable Orders?
40. Why is `SUM(DISTINCT amount)` not a safe way to deduplicate Payments?

### 30.4. SQL Authoring, Governance, and Operations

41. Sketch SQL to find logical CONFIRMED Orders that are Customer orphans, separate from missing child keys.
42. Sketch SQL to detect duplicate Orders and conflicting payload variants.
43. Sketch SQL to count SUCCESS Payments per Order without raw JOIN multiplication.
44. Sketch SQL to find SUCCESS Payments on DRAFT Orders or missing Orders.
45. Describe how to compare Payment time against Order time using `Instant` or `TIMESTAMPTZ`, handling missing references/times.
46. If the Customer source fixes B005's email and merges both physical rows via a correction, what must be audited?
47. If `PM013` is a duplicate business charge, what must be checked before refund/replay?
48. If the PAYMENT source is not CLOSED, can the report "Q002 had no extra payment" be FINAL?
49. Propose at least 12 golden tests across all three tables covering NULL, duplicate, referential, parse, timing, and publication.
50. Write an honest DQ dashboard summary: population, main error counts, amount reconciliation, and accuracy/coverage limitations.

**Note for learners:** Numerical questions have a single answer under the **fixed fixture and policy**. Whenever source snapshots, business statuses, currency, validity intervals, or correction rules change, populations and outcomes must be recomputed; never treat fixed fixture answers as general business rules.

## 31. Answers and Solutions for the 50 SHOP_B Practice Questions

### 31.1. Customer Inventory and Reference Source

**Question 1.** Physical rows: **Customer=8, Order=11, Payment=15**, totaling **34 raw rows**. This is total physical lines across three entity types, not 34 valid business events or 34 logical business entities.

**Question 2.** There are **7 Customer rows with a nonblank ID**, yet only **6 distinct nonblank IDs**: B001, B002, B003, B004, B005, B006.

**Question 3.** **One duplicate ID group `B005`**, consisting of K05/K06. There are two physical rows for one key with two different emails.

**Question 4.** Flag as **AMBIGUOUS_CUSTOMER_IDENTITY** or `CONFLICTING_DUPLICATE` and route to an MDM steward to verify identity/source versions. Never pick an email alphabetically or with `MAX(email)` to hide the conflict.

**Question 5.** **Missing Customer ID=1** (K08); **missing email=1** (K04); **INACTIVE=1** (K03); **invalid created_at=1** (K07/B006).

**Question 6.** No. Six nonblank IDs are merely the set of **observed identifiers**, not six verified real customers: B005 is conflicted and may involve mapping errors, aliases, or identity merges/splits. Customer/MDM authority is required.

**Question 7.** No. If the Customer source is not CLOSED/EXHAUSTIVE, B999's absence is insufficient to prove a FINAL physical orphan. The result must be `UNKNOWN_REFERENCE_NOT_READY`, holding the Order and retrying after source-close.

**Question 8.** `2026-02-30` cannot parse into a valid instant, making it a conversion/validity error. An Order created before a Customer **having a valid typed timestamp** violates chronology/business temporal rules, not parsing. In SHOP_B, Q010 DRAFT is outside the confirmed relationship population, yet B006's `created_at` remains independently invalid.

**Question 9.** Regex only validates minimal email shape; it does not check mailbox existence, ownership, identity deduplication, or source of truth. A well-formed email can still belong to someone else or remain unverified.

**Question 10.** At minimum: `tenant_id, identity_namespace, customer_business_key, customer_source_system, source_version, valid_from, valid_to, recorded_at, status_effective_at, source_snapshot_id, identity_merge_id, approved_correction_id`; plus SCD2 overlap/gap checks and authority readiness.

### 31.2. Order Scope and Referential Relationship

**Question 11.** **11 physical Order rows**, **10 distinct Order IDs** Q001–Q010. Q009 has two physical rows.

**Question 12.** **10 physical CONFIRMED rows**; after exact duplicate Q009, **9 logical CONFIRMED Orders**. Q010 DRAFT falls outside the confirmed revenue population.

**Question 13.** Q009 (J09/J10). Retain both raw source rows to detect retries/duplicate deliveries; canonicalize only when all required identity/content/version fields match with audit. Never delete raw evidence.

**Question 14.** Q005 has a **missing Customer key** (blank). Q004 has **physical orphan B999** if the Customer snapshot is CLOSED. The two errors have different remediation owners.

**Question 15.** Q003 references B003/K03 `INACTIVE`.

**Question 16.** Q006 references B005, which has **two ACTIVE physical Customer rows** K05/K06 with different emails → `AMBIGUOUS_PARENT`.

**Question 17.** There are **5/9 relationship PASS**: Q001, Q002, Q007, Q008, Q009. The four other outcomes: Q003 INACTIVE, Q004 ORPHAN, Q005 MISSING_CHILD_KEY, Q006 AMBIGUOUS_PARENT.

**Question 18.** **8/9** amounts parse successfully, excluding Q007 `ab12`.

**Question 19.** **1** non-positive typed amount: Q008 `-100`. Q007 is not in the parsed amounts denominator since it has no typed number.

**Question 20.** **7** Orders eligible for amount reconciliation: Q001, Q002, Q003, Q004, Q005, Q006, Q09. Q007 has a conversion error; Q008 amount<0; Q010 DRAFT is out of population.

**Question 21.** `ab12` cannot be converted to an integer per contract, so it gets `INVALID_INTEGER_TEXT`; amount positivity is **NOT_EVALUATED_DEPENDENCY**. No typed amount exists to prove `≤0`.

**Question 22.** No. Q010 DRAFT is a raw Order that can be profiled and used to detect status-inconsistent SUCCESS Payment events, yet it **is not a CONFIRMED Order** and does not enter the confirmed gross/revenue denominator.

**Question 23.** B005 has two differing emails; `MAX(email)` merely picks a string lexicographically without verifying the real person or effective version. Q006 needs authority resolution and an identity conflict finding.

**Question 24.** Missing key rate over 9 confirmed logical Orders:

\[
\frac1{9}=\boxed{11{,}11\%}.
\]

There are 8 Orders with a nonblank Customer key. **Strict physical orphan rate among populated keys**:

\[
\frac1{8}=\boxed{12{,}50\%}.
\]

If reporting orphan share across all 9 confirmed Orders, it is `1/9=11.11%`; metric names and denominators must differ, never reusing one name for both metrics.

**Question 25.** Relationship PASS rate:

\[
\frac5{9}\times100
=\boxed{55{,}56\%}.
\]

This covers only the simplified relationship family, proving neither overall data validity nor financial accuracy.

### 31.3. Payment Identity, Statuses, and Monetary Totals

**Question 26.** **15 physical Payment rows**, **14 distinct Payment IDs**, of which **13 are logical SUCCESS Payments**; there is 1 logical FAILED Payment PM014.

**Question 27.** PM010 has two physical deliveries Z10/Z11. Raw JOIN with Q009 produces 2 physical Order rows × 2 Payment rows = **4 JOIN rows**. `SUM(p.amount)` on the raw JOIN yields `4×150000=600000` wrongly; canonical amount is only **150000**.

**Question 28.** **1 logical SUCCESS amount ≤0**: PM009 `-100`. This is a typed business FAIL, not a conversion failure.

**Question 29.** PM011 SUCCESS references Q010 DRAFT. PM012 SUCCESS references Q999 which has no Order parent.

**Question 30.** **One Payment amount conversion error**: PM014 `bad`, status FAILED. It remains a field validity issue if amount is required, yet **SUCCESS amount>0** is not evaluated since that rule does not apply to FAILED.

**Question 31.** **11 logical SUCCESS Payments eligible for SLA evaluation**: 13 SUCCESS minus 1 DRAFT (NOT_APPLICABLE) and 1 orphan Order (NOT_EVALUATED). There are **10 PASS** and **1 FAIL_LATE** (PM013).

**Question 32.** Among 14 canonical Payment records, **NOT_APPLICABLE=2** (PM011 SUCCESS on DRAFT, PM014 FAILED), **NOT_EVALUATED=1** (PM012 orphan). Remaining **10 PASS and 1 FAIL_LATE**, totaling `2+1+10+1=14`.

**Question 33.** Q002 has PM002=120000 and PM003=80000 within 10 minutes → **200000 VND**, matching gross. PM013 next day adds 20000 → **220000 VND**, a **+20000** variance if summing all current SUCCESS signals.

**Question 34.** **7 amount-reconcilable confirmed Orders**: Q001, Q002, Q003, Q004, Q005, Q006, Q009.

**Question 35.** **6 matched**, **1 paid above gross** (Q002, +20000). Zero paid below in this subset.

**Question 36.** Total eligible gross:

\[
100000+200000+50000+80000+60000+90000+150000
=\boxed{730000\ \mathrm{VND}}.
\]

**Question 37.** Total paid signal for the seven Orders, including late PM013:

\[
730000+20000=\boxed{750000\ \mathrm{VND}}.
\]

**Question 38.** There are **12 positive-amount logical SUCCESS VND payments**. Total logical SUCCESS 13 minus PM009 amount −100. Failed PM014 is not summed.

**Question 39.** Total positive SUCCESS VND signal across all Payments:

\[
\boxed{912000\ \mathrm{VND}}.
\]

The difference from `750000` on the seven eligible-reconcilable Orders is `162000`, consisting of PM008/Q007=12000 (gross invalid), PM011/Q010=120000 (DRAFT), and PM012/Q999=30000 (orphan Payment). **Do not call 162000 verified lost or over-collected money**, as settlement ledger and business classification are still needed.

**Question 40.** `SUM(DISTINCT amount)` deduplicates by **value**, not by Payment identity. Two Payments with distinct IDs both equal to 100000 must sum to 200000, whereas `SUM(DISTINCT)` yields only 100000. Deduplicate by `payment_id+version+payload evidence` before summing.

### 31.4. SQL, Governance, and Re-Evaluation

**Question 41.** Assuming `shop_b_orders_canonical` and `shop_b_customers` are canonicalized schemas with evidence:

~~~sql
SELECT o.order_id,o.customer_key
FROM shop_b_orders_canonical AS o
WHERE o.order_status='CONFIRMED'
  AND o.customer_key IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM shop_b_customers AS c
      WHERE c.customer_key=o.customer_key
  );

SELECT order_id
FROM shop_b_orders_canonical
WHERE order_status='CONFIRMED'
  AND customer_key IS NULL;
~~~

Expected: the first query returns Q004; the second returns Q005. In production, add tenant/namespace/source snapshot/reference readiness.

**Question 42.** SQL detecting duplicate keys and payload variants:

~~~sql
SELECT
    order_id,
    COUNT(*) AS physical_rows,
    COUNT(DISTINCT (
      customer_id,order_at_text,gross_amount_text,
      currency,order_status,source_snapshot_id
    )) AS payload_variants
FROM shop_b_order_raw
GROUP BY order_id
HAVING COUNT(*)>1;
~~~

Expected Q009: 2 rows, 1 payload variant. If `payload_variants>1`, do not arbitrarily pick one row; HOLD canonicalization for that key.

**Question 43.** First use `shop_b_payments_canonical` with verified duplicate deliveries, aggregating by logical key:

~~~sql
SELECT order_id,
       COUNT(*) AS successful_logical_payment_n,
       SUM(amount_vnd) AS paid_signal_vnd
FROM shop_b_payments_canonical
WHERE payment_status='SUCCESS'
  AND currency='VND'
  AND amount_vnd>0
GROUP BY order_id;
~~~

When comparing to Order, join **from canonical Order (one row per `order_id`)** to the aggregate (one row per `order_id`). Never join raw↔raw and then SUM.

**Question 44.** Query using LEFT JOIN to preserve orphans:

~~~sql
SELECT
    p.payment_id,p.order_id,
    CASE
      WHEN o.order_id IS NULL
        THEN 'ORPHAN_ORDER'
      WHEN o.order_status<>'CONFIRMED'
        THEN 'SUCCESS_ON_UNCONFIRMED_ORDER'
    END AS reason
FROM shop_b_payments_canonical AS p
LEFT JOIN shop_b_orders_canonical AS o
  ON o.order_id=p.order_id
WHERE p.payment_status='SUCCESS'
  AND (
    o.order_id IS NULL
    OR o.order_status<>'CONFIRMED'
  );
~~~

Expected PM012 orphan and PM011 SUCCESS on DRAFT.

**Question 45.** Use typed `TIMESTAMPTZ`/`Instant`; after verifying the Order exists, is CONFIRMED, and both timestamps parsed successfully, check:

~~~sql
p.payment_at >= o.order_at
AND p.payment_at <= o.order_at
                   + INTERVAL '10 minutes'
~~~

If Order missing → `NOT_EVALUATED_NO_ORDER`; invalid Order time → `NOT_EVALUATED_ORDER_TIME`; DRAFT → `NOT_APPLICABLE`; invalid payment time → parser failure + SLA NOT_EVALUATED, never automatically on-time.

**Question 46.** Required audit items: old/new Customer source versions, K05/K06 raw refs, identity authority decision, email provenance, valid-time/recorded-time, approved correction ID, affected Orders Q006, old/new relation findings, re-evaluation generation, consumer impact, and supersession history. Never delete the conflicting record before verification.

**Question 47.** Verify whether Payment PM013 actually settled, check PSP/bank ledger and duplicate business charges, refund/chargeback status, idempotency key, the earlier two installments, source/correction versions, as-of reporting policy, downstream side effects, and approvals. **Never trigger an automatic refund** merely because source signals sum to 220000 > gross 200000.

**Question 48.** No. If the Payment source is not CLOSED, absence or completeness of payments lacks FINAL evidence; the result requires `PROVISIONAL/UNKNOWN_SOURCE_NOT_READY` per business gate. This differs from PM013 where the event source is closed yet occurred past the deadline.

**Question 49.** Golden tests should include: customer missing ID; duplicate B005 conflicting email; INACTIVE parent B003; B999 orphan when MDM CLOSED; reference UNKNOWN when OPEN; blank Order customer ID; unparseable Order amount `ab12`; negative Order amount −100 business FAIL; exact duplicate Q009; PM010 exact delivery duplicate; negative PM009 SUCCESS; PM011 on DRAFT; orphan PM012; late PM013; PM014 FAILED invalid amount; Q002 split payments; sum after late +20000; full source count vs key-set equality; per-rule NOT_EVALUATED/NOT_APPLICABLE; correction replay idempotency; consumer ACK before closure; per-entity/reason SQL–Java parity.

**Question 50.** Scoped report:

> `SHOP_B`, period 09/12/2026, closed synthetic data: **8 Customer raw rows, 11 Order raw rows, 15 Payment raw rows**. There are **6 distinct nonblank Customer IDs** with a B005 identity conflict; one missing Customer ID and one invalid `created_at`. There are **9 logical CONFIRMED Orders** from 10 physical CONFIRMED rows; relationship PASS is **5/9**, with one inactive, one orphan, one missing child ID, and one ambiguous parent. There are **14 logical Payments**, including **13 SUCCESS** and one FAILED; PM010 duplicate delivery retained evidence; PM014 has an amount parse error. SLA checks yield **10 PASS, 1 LATE, 1 NOT_EVALUATED, and 2 NOT_APPLICABLE**. Among **7 Orders eligible for amount comparison**, **6 amount-matched**, while Q002 has paid signal exceeding gross by **20.000 VND** after a late Payment. Total gross is **730.000 VND**, and source-declared SUCCESS paid signals total **750.000 VND** in this subset; external settlement sources are unverified, so **actual revenue accuracy is not claimed**. Identity/Payment issues require owner assignment, correction/revalidation, and downstream reconciliation.

This report includes **population, scope, unknowns, numerators/denominators, and reference limitations**; it avoids using a single "all valid" percentage to mask multi-dimensional defects.

## 32. Integrated Customer – Order – Payment Practical Checklist

### 32.1. Before Profiling

- [ ] Identified **data product name, source system, tenant/namespace, business-day/timezone, and owner** for all three datasets.
- [ ] Obtained source manifests with **expected partitions/keys, snapshot ID, close status, watermark, and data arrival timestamps**.
- [ ] Defined logical grain for Customer, Order, and Payment **separately** from physical ingestion row/delivery grain.
- [ ] Identified which Order statuses belong to the revenue cohort; which Payment status counts as a paid signal; how Refunds/chargebacks are handled.
- [ ] Documented source versions and schema contracts, including NULL, blank, types, currencies, and timestamp offsets.
- [ ] Identified which sources of truth can verify **Customer identity, Order contracts, and bank/PSP settlement**.
- [ ] Established raw data read permissions/limits and PII/financial payload security policies.
- [ ] Defined rules for canonicalizing exact duplicates, conflict cases, and correction versions.
- [ ] Published source/reference readiness criteria; never mark absent rows as data FAIL when the snapshot is OPEN.
- [ ] No need to read or modify files/modules outside the lesson scope to guess metadata.

### 32.2. Per-Table Profiling

- [ ] Counted physical rows, distinct business IDs, NULL/blank values, and key duplicates per table.
- [ ] Customer: email shape/missingness, country code, status, created time, identity conflicts, and valid-time.
- [ ] Order: status distribution, customer key, amount text, currency, order time, duplicate business IDs.
- [ ] Payment: status distribution, payment/order ID, amount/currency, event-time, duplicate deliveries, split payments, and refunds.
- [ ] Used `COUNT(DISTINCT logical_key)` only after establishing grain; never assumed one physical row equals one business entity.
- [ ] Profiled typed min/max/quantiles alongside **currency, status, and conversion coverage**.
- [ ] Separated `conversion_error_count`, `missing_required_count`, and `not_evaluated_dependency_count`.
- [ ] Did not drop malformed raw rows from the denominator to artificially raise data quality.
- [ ] Did not coerce invalid amount=0, timestamp=now, or blank Customer ID=UNKNOWN just to pass rules.
- [ ] Kept source/baseline/sampling scopes on distributions; never called PSI or IQR candidates a data FAIL.

### 32.3. Single-Table and Cross-Table Rules

- [ ] Customer required key, nonblank identity, and uniqueness checked; conflicting duplicates never resolved by arbitrarily picking one row.
- [ ] Parent Customer ACTIVE and valid-time applied accurately as-of business time; reference source CLOSED before concluding orphan.
- [ ] Order CONFIRMED population canonicalized, with coverage reported for unresolved duplicates.
- [ ] Order amount parsed and amount>0 are **two separate rules**.
- [ ] Amount currency checked before SUM; never sum USD into VND without approved FX semantics.
- [ ] Payment order reference uses `LEFT JOIN/NOT EXISTS` without dropping orphan rows.
- [ ] Payment SUCCESS on DRAFT/CANCELLED checked for status consistency.
- [ ] Payment FAILED/REFUNDED excluded from SUCCESS revenue by default.
- [ ] Valid split payments not flagged as duplicates simply because an Order has multiple payments.
- [ ] Same payment ID/payload/version has idempotency handling; conflicting duplicates generate conflict findings.
- [ ] Normalized event-times to `Instant/TIMESTAMPTZ`, checking SLA by duration rather than string comparison.
- [ ] Customer-before-Order and Payment-after-Order evaluated only when timestamps/references have sufficient evidence.
- [ ] `PASS/FAIL/NOT_EVALUATED/UNKNOWN/NOT_APPLICABLE/CHECK_ERROR` kept distinct.
- [ ] No LEFT JOIN fan-out inflating affected entities or monetary totals.
- [ ] Reconciliation computed strictly within defined scope; amount matched is not global quality PASS.
- [ ] External ledger/identity authority required for accuracy; self-consistency is insufficient.

### 32.4. PostgreSQL and Java 17

- [ ] Run SQL sequentially across Sections 13–24 in **the same test session**, avoiding bulk raw casts on unparsed fields.
- [ ] TEMP raw tables preserve original values, source row IDs, and snapshot refs.
- [ ] Typed views cast only fields with parse evidence; parse/error ledgers match the proper generation.
- [ ] Canonical Order/Payment built only for keys with one verified payload variant.
- [ ] Customer CU007 retains both rows until a steward resolves identity.
- [ ] SQL aggregates by logical payment ID before joining Order; never uses `SUM(DISTINCT amount)` to deduplicate.
- [ ] SQL uses explicit denominators, `NULLIF` for zero denominators, and missing coverage states.
- [ ] Java 17 separates `NumberFormatException` conversion errors from typed-domain failures.
- [ ] Java `OffsetDateTime/Instant` never assigns an implicit timezone to offset-less inputs.
- [ ] Java uses typed keys/records and duplicate conflict guards, never forcing unmatched references to PASS.
- [ ] Java–SQL metrics reconciled **per key/reason and snapshot/policy**, not solely by matching totals.
- [ ] Golden assertions on the synthetic fixture verify pre-computed expected outputs, never treated as production targets.

### 32.5. Remediation, Recovery, and Publication

- [ ] Every finding carries `entity_key, rule_id, reason_code, source/ref snapshot, policy_version, evidence_ref`.
- [ ] One affected logical entity may have multiple findings yet is counted only once when reporting entity impact.
- [ ] Metrics pair **rates/confidence** with **evaluation coverage/unknowns**.
- [ ] Critical missing checks or unresolved duplicates trigger HOLD/PROVISIONAL per policy, never ignored.
- [ ] Runbook specifies owner, severity, triage queries, containment, remediation, re-evaluation, and close criteria.
- [ ] Quarantine retains raw data; corrections have approval and source version; replay is idempotent.
- [ ] Late Payments/after-close corrections create new publication generations and follow restatement policy.
- [ ] Refunds/chargebacks are not automatically treated as valid negative payments in arbitrary feeds.
- [ ] Downstream consumer ACK/reconciliation verified before closing incidents with side effects.
- [ ] Reports explicitly state **completeness, validity, accuracy, consistency, uniqueness, and timeliness** per dimension, avoiding an opaque single score.
- [ ] Golden tests, tabletop/fault injection, and post-incident reviews used to update rules and prevention controls.
- [ ] Threshold, baseline, or status policy changes go through change-control/versioning and compare data under consistent semantics.

### 32.6. Five Final Questions When Reporting End-to-End Chain Quality

1. **Have all sources arrived completely?** If Customer/Order/Payment snapshots are not CLOSED, which negative findings cannot yet be finalized?
2. **Which unit is being counted?** Physical row, logical entity, Payment delivery, rule finding, or affected Order?
3. **Which layer holds the defect?** Missing data, parse failure, invalid business value, unmatched reference, temporal inconsistency, or checker failure?
4. **Have money and timing been reconciled properly?** Are SUCCESS Payments, refunds, duplicates, splits, late payments, currencies, and authorities handled per policy?
5. **Are results reproducible and actions safe?** Do you have source/ref/policy versions, evidence, owners, approved corrections, re-evaluation, and consumer ACKs?

A report that cannot answer these questions should be labeled **PROVISIONAL/INCOMPLETE** rather than **CERTIFIED**.

## 33. Summary: Surveying Three Tables Is a Cross-System Evidence Problem

1. **Profiling must start from raw data and grain:** the main set has **12 Customer, 18 Order, and 23 Payment physical rows**; never treat 53 rows as 53 logical business transactions.
2. **Identity uniqueness cannot be solved by DISTINCT alone:** CU007 has two Customer rows with differing emails; steward verification is needed rather than picking one row.
3. **Exact delivery duplicates must not multiply money:** ORD014 has two physical rows and PAY014 has two physical deliveries; a raw JOIN can produce **4 fake rows / 600.000 VND** instead of **1 logical paid signal of 150.000 VND**.
4. **Completeness and referential integrity are distinct dimensions:** ORD006 has a missing child key, ORD005 is orphan CU999; the two require different repair owners.
5. **Parent existence does not guarantee active/as-of validity:** ORD004 has an INACTIVE parent; ORD015's Customer was created after the Order; ORD016's chronology cannot be checked due to an invalid Customer timestamp.
6. **Parse success is not business validity:** `-500` and `0` parse successfully yet violate `amount>0`; `12x00` and Feb 30 fail to parse at all.
7. **Currency is part of semantics:** ORD010/PAY011 in USD must not be added into a VND report even though numeric values parse cleanly.
8. **Do not conflate SUCCESS, FAILED, and REFUNDED:** raw Payment has **20 SUCCESS, 2 FAILED, 1 REFUNDED**; after verifying duplicate PAY014, only **19 logical SUCCESS**.
9. **Multiple Payments per Order is normal:** ORD002 paid twice (100.000 and 150.000) within SLA; a split payment is not a duplicate.
10. **Late payments must be tracked separately:** PAY020 adds 40.000 VND to ORD002 the next day, bringing current paid signal to 290.000 (+40.000 over gross); settlement/correction evidence is required.
11. **Orphan Payments must not vanish via INNER JOIN:** PAY018→ORD999 and PAY017 SUCCESS on DRAFT ORD017 require separate handling.
12. **Timeliness requires typed event times and applicability:** among 19 logical SUCCESS payments, **15 PASS SLA, 1 LATE, 2 NOT_EVALUATED, 1 NOT_APPLICABLE**, alongside 3 non-SUCCESS not applicable.
13. **Relationship PASS has limited scope:** among 15 logical CONFIRMED Orders, **8 PASS relationship** and 7 do not; 2 of those have unevaluated chronology.
14. **Amount reconciliation is not global quality:** among 11 amount-reconcilable Orders, **10 matched, 1 above gross**; a matched Order can still have invalid Customer/time/status.
15. **Monetary totals need provenance:** 11 Orders have 1.109.000 VND gross and 1.149.000 VND paid-source signal; total positive source SUCCESS VND signal is 1.321.000 VND, which is not automatically settled bank revenue.
16. **Different numerators and denominators yield different insights:** business FAIL among evaluated, known PASS across raw, and required-rule coverage do not substitute for each other.
17. **Data quality spans six complementary dimensions:** completeness, validity, accuracy, consistency, uniqueness, and timeliness, alongside referential integrity, drift, monitoring, and source readiness.
18. **Avoid double counting:** one Order can trigger multiple rule findings; affected logical entity counts must use union keys rather than summing finding rows.
19. **PostgreSQL** supports profiling, anti-joins, canonicalization, aggregation, temporal checks, and evidence ledgers; snapshot/policy semantics are still required.
20. **Java 17** supports typed parsers, immutable models, duplicate guards, and rule outcomes; in-memory results are not yet a production-grade pipeline.
21. **Self-consistent source data does not prove accuracy:** PSP/bank ledgers, CRM/MDM authorities, and effective-time pricing/contract sources are needed.
22. **Correction/replay must not erase history:** repairs require owners, approvals, versions, old/new evaluations, and downstream reconciliation.
23. **Good monitoring catches unexecuted checks too**, as well as incomplete sources and stale publications; a dashboard showing "0 FAIL" does not mean "every rule PASSED."
24. **The SHOP_B exercise** reinforces the same principles on an independent fixture: distinct keys differ from physical rows, missing differs from orphan, and late payments must not be folded into old reports without audit trails.
25. The goal of **DATA_QUALITY** is to enable **evidence-backed** explainability and remediation, not merely making queries succeed or dashboards turn green.

**End-of-lesson self-check:** *"If a Customer has duplicate identities, an Order is duplicated, a Payment arrives in multiple installments, one installment arrives after cutoff, and a reference source is incomplete, how many Orders and how much VND can I publish as verified—along with the exact scope, timestamp, source of truth, and unevaluated items—without fabricating money, erasing evidence, or overclaiming?"*

Once you can answer this using **data profiling, rule catalogs, PostgreSQL, Java 17, findings ledgers, reconciliation, and versioned remediation**, you have mastered how to systematically audit a flawed **Customer – Order – Payment** data chain in an auditable, actionable way.
