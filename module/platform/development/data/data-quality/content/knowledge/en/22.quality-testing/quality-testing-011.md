# Generating Synthetic Fault-Injected Data Without Exposing Sensitive Data

## 1. The Problem: Testing Data Quality Without Borrowing Real Data

A team building a **DATA_QUALITY** pipeline needs to test rules such as unique order keys, customer existence, valid email format, valid quantity and price, monetary total consistency, and timely event arrivals. Testing directly against production data sounds convenient because it “looks realistic,” yet copying part of a production database into development can expose **names, emails, addresses, phone numbers, account numbers, transaction behaviors, or confidential business records**. Merely renaming a few columns or hashing an identifier does not automatically make a dataset safe.

This lesson's approach is to **generate synthetic data entirely from the business contract**, inject known defects deliberately, run the validator on it, and compare **actual findings** against an independent **test oracle**. There is no need to read, download, or copy any real customer records.

Example test case:

```json
{
  "caseId": "C08",
  "orderId": "O-SYN-008",
  "customerId": "C-SYN-008",
  "email": "t08@example.invalid",
  "quantity": 0,
  "unitPrice": 5000,
  "declaredTotal": 0,
  "currency": "VND",
  "eventDate": "2026-12-09"
}
```

The email belongs to the reserved documentation/testing domain `example.invalid`; IDs carry the `SYN` prefix; quantity `0` is **deliberately** injected so `NON_POSITIVE_QUANTITY` fails. This sample carries **one expected outcome** and corresponds to no real person or order. It tests an error-handling branch without exposing any PII.

This lesson belongs to the **Quality Testing** chapter and supports the module's goal of assessing **completeness, validity, accuracy, consistency, uniqueness, and timeliness** through profiling, rules, metrics, anomaly detection, error handling, and pipeline monitoring with SQL/Java. **Syntactically valid input** does not imply valid business semantics; conversely, a deliberately flawed test case must be caught by the validator for the right rule, right reason, and right scope.

### Learning Objectives

After this lesson, you can:

1. Distinguish **synthetic-from-scratch**, **masked**, **pseudonymized**, **sampled**, **anonymized**, and **differentially private synthetic data**, and explain re-identification and linkage risks.
2. Author data contracts, rule catalogs, and **positive/negative test matrices** covering boundaries, missing/null values, uniqueness, referential checks, consistency, timeliness, and multi-fault cases.
3. Build fixtures with **synthetic IDs, non-deliverable email domains, fixed reference dates, and versioned seeds**, without relying on sensitive records.
4. Construct a **16-testcase / 11-expected-finding** suite verified in PostgreSQL SQL and pure Java 17 against an independent oracle with exact finding comparison.
5. Separate **deliberately injected bad values** from **generator bugs**, as well as test pass rates from production data quality rates.
6. Design **privacy gates, CI/CD gates, provenance, deterministic replay, negative testing, and leak controls across logs, artifacts, and test reports**.
7. Handle inconclusive states, synthetic fidelity limits, and when supplemental privacy verification is required.

## 2. “Synthetic” Does Not Automatically Mean “Leak-Proof”

### 2.1. Test Data Sources and Risk Levels

| Data category | How it is created | Risks to understand |
|---|---|---|
| **Synthetic from scratch via fake schema/logic** | Synthesizes IDs, emails, quantities, prices, event times, and key links without touching real rows. | Lowest re-identification risk for real rows, yet can still expose internal schemas, rules, or secrets through metadata, logs, or accidental inserts. |
| **Masked copy** | Copies real data and masks or replaces selected fields. | May retain quasi-identifiers, rare structures, cross-table relationships, and unmasked columns. |
| **Pseudonymized/tokenized** | Replaces identifiers with tokens while remaining linkable or reversible via mapping tables. | Often still constitutes personal data; secrets/maps and processing purposes must be strictly protected. |
| **Hashed identifiers** | Hashes real emails or IDs. | Small input spaces or predictable formats allow brute-force/dictionary reversal; hashing alone is not anonymization. |
| **Statistical generative synthetic** | Learns distributions/correlations from real data and generates new records. | Carries risks of memorization, membership/attribute inference, and reproducing rare outliers; requires governance and evaluation. |
| **Differentially private synthetic** | Training/generation mechanism with quantified privacy guarantees. | Guarantees depend on threat model, epsilon/delta, composition, implementation, and parameter bounds—not a license to drop access controls. |
| **Public/demo fixtures** | Openly licensed samples with invented data. | Verify license and provenance; never assume a dataset labeled “public” is PII-free. |

**Lesson recommendation:** use **fully invented fixtures from scratch**. Never read production, never copy “masked” rows, never extract top customers, never use real personal names, and never invent emails on real deliverable domains. If an organization genuinely needs production distributions to test realism, that is a **separate governed workflow** requiring formal approval, leakage risk assessment, source/feature restrictions, privacy audits, and access controls.

### 2.2. Leakage Risks Go Beyond Email Addresses

Artifacts can still identify individuals or reveal secrets through:

- **Direct identifiers:** real emails, phone numbers, national IDs, bank accounts, exact street addresses.
- **Quasi-identifiers:** combining birth date + small geographic area + occupation + unusual timestamp can re-identify individuals.
- **Rare outliers:** extreme transaction amounts, unusual attribute combinations, distinctive event sequences.
- **Relationship graphs:** a single pseudonymized token preserves linkability back to real records via mapping tables or auxiliary feeds.
- **Operational secrets:** API tokens, passwords, cryptographic key material, internal endpoints, or strategic customer names inside logs or fixtures.
- **Inference attacks:** generative models can leak traces of training examples even without copying exact rows verbatim.
- **Non-code artifacts:** test snapshots, failure dumps, attachments, debugger dumps, CI logs, screenshots, crash reports, and backups.

**Realism is never the highest priority** if achieved at the expense of privacy risk. Choose just enough realism **to test the stated semantics**, without imitating real users or lives.

### 2.3. Principles for Building Safe Fixtures

1. **Independent generation source:** derive from approved schemas and contracts, never by sampling real records.
2. **Obvious synthetic markers:** `SYN` in IDs, `example.invalid` for emails, source `SYNTHETIC_ORDER_API`.
3. **No accidental external side effects:** disable SMTP/SMS/payments/webhooks and route exclusively to sandboxes or stubs.
4. **Keep data in appropriate environments:** dedicated test namespaces, buckets, and schemas with TTLs and access policies.
5. **Prevent mixing into production:** set `synthetic=true`, fixture dataset IDs, source allowlists, and sink publication guards.
6. **Avoid excessive raw dumps:** CI reports log case IDs, rule IDs, and expected/actual reasons—not full raw payloads on failure.
7. **Use fixed seeds strictly for test reproducibility**, never using deterministic PRNGs to generate secrets.
8. **Review generated outputs themselves:** generators can be altered or accidentally fed sensitive inputs.

An address like `t01@example.invalid` is **not a deliverable email**, and you must never try sending mail to “verify” it. Notification tests must use a **fake transport or inbox** rather than switching to a real domain.

### 2.4. Short Threat Model Before Creating the Dataset

| Question | Answer in this lesson |
|---|---|
| Who can view the fixture? | Authorized developers, testers, and CI runners within the workspace. |
| Are any real inputs used? | **No**; generated solely from the public synthetic schema and rules in this lesson. |
| What sensitive content might appear? | No intentional PII; however source code, logs, or metadata could still leak secrets if carelessly written. |
| Are there network side effects? | **No**; SQL runs inside CTEs and Java runs in memory with no emails or payments sent. |
| What constitutes a privacy failure? | Data outside allowlists, signs of copied real records, raw secrets/PII, external sink calls, or unverifiable provenance. |
| Who authorizes use beyond learning? | The organization's data, security, and privacy owners under applicable policy. |

## 3. Designing from the Data Contract and Test Oracle

### 3.1. Illustrative Business Contract

Every order comes from source `SYNTHETIC_ORDER_API`, tenant `training`, event version `v1`. Within this lesson's scope:

| Field | Expected type | Rule |
|---|---|---|
| `case_id` | String | Test case identifier, **not the business order key**. |
| `order_id` | String | Unique within batch; prefixed with `O-SYN-`. |
| `customer_id` | Non-null String | Must exist in an independent **synthetic customer table**. |
| `email` | String | Accepts only synthetic pattern `name@example.invalid` so no external messages can leave. |
| `quantity` | Integer | `quantity > 0`. |
| `unit_price` | Decimal | `unit_price >= 0`, in VND per contract. |
| `declared_total` | Decimal | `quantity × unit_price`, **never auto-repaired** when wrong. |
| `currency` | String | `VND` (per this fixture contract only). |
| `event_date` | Date | `as_of - 7 days ≤ event_date ≤ as_of`. |

`as_of = DATE '2026-12-10'` is a **fixed test reference date**, never the current system date. Re-running next year produces identical expectations. Monetary amounts use **synthetic VND units**, not real revenue figures; no customer or partner distributions were sampled.

### 3.2. Rules and Dimensions

| Rule ID | Dimension | Deliberate fault |
|---|---|---|
| `DQ-CUSTOMER-REQUIRED` | Completeness | `MISSING_CUSTOMER_ID` |
| `DQ-EMAIL-SYNTHETIC` | Validity + privacy test guard | `INVALID_SYNTHETIC_EMAIL` |
| `DQ-QUANTITY` | Validity | `NON_POSITIVE_QUANTITY` |
| `DQ-UNIT-PRICE` | Validity | `NEGATIVE_UNIT_PRICE` |
| `DQ-LINE-TOTAL` | Consistency | `TOTAL_MISMATCH` |
| `DQ-CUSTOMER-REF` | Referential consistency | `UNKNOWN_CUSTOMER_ID` |
| `DQ-EVENT-DATE` | Timeliness/validity | `STALE_EVENT` or `FUTURE_EVENT` |
| `DQ-ORDER-UNIQUE` | Uniqueness | `DUPLICATE_ORDER_ID` |
| `DQ-CURRENCY` | Domain validity | `INVALID_CURRENCY` |

**Accuracy** in production requires comparing against authoritative sources (e.g., price catalogs, ledgers, verified addresses) at exact cutoffs. A `TOTAL_MISMATCH` test case proves the validator detects **arithmetic inconsistency**; it does not prove values match **real-world truth**. When a reference source is unavailable, dependent rules should report `NOT_EVALUATED` rather than defaulting to an accuracy failure.

### 3.3. Negative Testing Is Not a Real Quality Measurement

Planting a fixed quota of failing cases makes a test fixture **deliberately defect-heavy**. The failure rate on a fixture **is not production failure rate** and must never drive business decisions.

A fixture exists to test:

- **Per-rule sensitivity:** whatever fault is planted, the validator detects that exact fault.
- **Specificity on clean cases:** valid inputs under contract never raise false alarms.
- **Reason/location precision:** not merely flagging “something failed.”
- **Idempotency:** re-running or redelivering the fixture never multiplies logical findings.
- **Privacy safety:** neither inputs nor outputs contain real records or escape to external sinks.

The test oracle must be defined **independently of validator output**. Never capture actual findings and declare them expected; that produces a test that passes even if you delete every rule.

## 4. Controlled Fault-Injection Strategy

### 4.1. Starting from a Positive Baseline

Create clean baseline orders with:

```text
source=SYNTHETIC_ORDER_API
tenant=training
order_id=O-SYN-001..O-SYN-016
customer_id=C-SYN-001..C-SYN-016
email=t01@example.invalid..t16@example.invalid
currency=VND
quantity >=1
unit_price >=0
declared_total=quantity * unit_price
event_date=2026-12-09
```

Customer references draw from the synthetic table `C-SYN-001..C-SYN-020`. Never connect to a live CRM or production customer table. Each negative case applies a **single targeted mutation**, keeping all other attributes valid so the validator emits no unintended extra findings.

### 4.2. Fault Categories to Cover

| Category | Mutation | Test risk covered |
|---|---|---|
| Missing/null | `customer_id = NULL` | Do not confuse missing value with unknown reference. |
| Invalid format | `email = 'broken-address'` | Avoid accidentally using real domains; verify format/allowlist. |
| Lower boundary | `quantity = 0` | Positive-integer rule fails precisely at zero. |
| Negative numeric | `unit_price = -5000` | Never coerce negative prices to zero. |
| Cross-field mismatch | `declared_total ≠ qty×price` | Never silently recompute totals before testing. |
| Foreign key | `customer_id=C-SYN-999` absent from ref fixture | Must catch orphan foreign keys. |
| Stale event | `event_date=2026-11-30` | Compare against fixed `as_of`, never `CURRENT_DATE`. |
| Duplicate key | Two cases share `order_id` | Check uniqueness by **business key**, not `case_id`. |
| Domain invalid | `currency=USD` | Demo contract permits VND only. |
| Future event | `event_date=2026-12-12` | Never skip temporal upper bounds. |

**Note:** duplicate keys are a **cross-row relationship**, so you cannot assume every negative row acts in isolation if you accidentally duplicate another key. When mutations affect arithmetic operands, adjust `declared_total` intentionally whenever isolating `NEGATIVE_UNIT_PRICE`, otherwise `TOTAL_MISMATCH` will trigger too. Define the **oracle at both row and dataset level**.

### 4.3. One-Fault-at-a-Time vs. Fault Interaction

- **One-fault-at-a-time:** each case injects a single defect to isolate a specific rule and reason code; essential for unit tests.
- **Multi-fault:** one case contains multiple independent faults to verify validators do not abort after the first error and document FAIL counts **one failed document** despite multiple findings.
- **Dependency-blocked:** an invalid parent schema or missing required field blocks child rules; record `NOT_EVALUATED_DUE_TO_PARENT` instead of fabricating cascade faults.
- **Metamorphic:** semantics-preserving changes (reordering rows, retrying the same event, varying PRNG seed within rule bounds) preserve the same **outcome classes** once IDs are normalized.
- **Boundary pairs:** `quantity=0` FAILS and `quantity=1` PASSES; `unit_price=-1` FAILS and `0` PASSES; `event_date` on cutoff PASSES and one day earlier FAILS.

Always include boundary positives such as `unit_price=0` and exact cutoff dates: if every test case failed, an “always-FAIL” validator would pass a poorly designed negative-only suite.

### 4.4. Never Borrow Production Values for “Realism”

Never copy lists of names, rare postcodes, IP addresses, device IDs, session traces, API keys, or real order strings. Use invented equivalents instead:

```text
O-SYN-001, O-SYN-002, O-SYN-DUP-001
C-SYN-001, C-SYN-999
t01@example.invalid
2026-12-09
unit_price = 5000 synthetic VND
```

If multi-language or Unicode tests are needed, use **invented strings** such as `"mẫu-thử-đơn-A"` or neutral synthetic field values. When special formats (phone prefixes, bank accounts, payment cards) must be exercised, use **vendor-reserved test identifiers** inside isolated environments—never generate realistic-looking numbers and send them to external services.

## 5. Golden Dataset: 16 Cases, 11 Expected Findings

### 5.1. Test Case Table

Every row below is a **synthetic record**, representing no real human or transaction. Valid emails use `example.invalid`, IDs carry `SYN`, and dates are fixed. Valid customers belong to synthetic set `C-SYN-001` through `C-SYN-020`. Record C11 deliberately points to `C-SYN-999`, absent from that set.

| Case | Order ID | Customer ID | Email | Qty | Unit price | Declared total | Currency | Event date |
|---|---|---|---|---:|---:|---:|---|---|
| C01 | O-SYN-001 | C-SYN-001 | t01@example.invalid | 2 | 10,000 | 20,000 | VND | 2026-12-09 |
| C02 | O-SYN-002 | C-SYN-002 | t02@example.invalid | 1 | 15,000 | 15,000 | VND | 2026-12-09 |
| C03 | O-SYN-003 | C-SYN-003 | t03@example.invalid | 3 | 7,000 | 21,000 | VND | 2026-12-09 |
| C04 | O-SYN-004 | C-SYN-004 | t04@example.invalid | 1 | 0 | 0 | VND | 2026-12-09 |
| C05 | O-SYN-005 | C-SYN-005 | t05@example.invalid | 2 | 8,000 | 16,000 | VND | 2026-12-09 |
| C06 | O-SYN-006 | **NULL** | t06@example.invalid | 2 | 5,000 | 10,000 | VND | 2026-12-09 |
| C07 | O-SYN-007 | C-SYN-007 | **broken-address** | 1 | 5,000 | 5,000 | VND | 2026-12-09 |
| C08 | O-SYN-008 | C-SYN-008 | t08@example.invalid | **0** | 5,000 | 0 | VND | 2026-12-09 |
| C09 | O-SYN-009 | C-SYN-009 | t09@example.invalid | 2 | **−5,000** | **−10,000** | VND | 2026-12-09 |
| C10 | O-SYN-010 | C-SYN-010 | t10@example.invalid | 2 | 10,000 | **19,999** | VND | 2026-12-09 |
| C11 | O-SYN-011 | **C-SYN-999** | t11@example.invalid | 1 | 3,000 | 3,000 | VND | 2026-12-09 |
| C12 | O-SYN-012 | C-SYN-012 | t12@example.invalid | 1 | 4,000 | 4,000 | VND | **2026-11-30** |
| C13 | **O-SYN-DUP-001** | C-SYN-013 | t13@example.invalid | 2 | 9,000 | 18,000 | VND | 2026-12-09 |
| C14 | **O-SYN-DUP-001** | C-SYN-014 | t14@example.invalid | 1 | 6,000 | 6,000 | VND | 2026-12-09 |
| C15 | O-SYN-015 | C-SYN-015 | t15@example.invalid | 2 | 4,000 | 8,000 | **USD** | 2026-12-09 |
| C16 | O-SYN-016 | C-SYN-016 | t16@example.invalid | 1 | 1,000 | 1,000 | VND | **2026-12-12** |

**Design rationale:**

- C01–C05 are **positive controls**. C04 checks the boundary `unit_price=0`, which must PASS under contract.
- C06–C12 each introduce a single independent fault. For C09, `declared_total` equals **−10,000** to satisfy arithmetic multiplication so no secondary total fault fires.
- C13 and C14 share the **same business order ID**, so the uniqueness rule FAILS on **both rows**. `case_id` differs so each test case stays uniquely identifiable.
- C15 uses a currency outside the fixture domain; C16 uses an event date past the reference date. Never forward these values to real payment or timestamp services.

### 5.2. Independent Per-Case Oracle

| Case | Expected outcome | Exact reason code |
|---|---|---|
| C01–C05 | PASS | No findings. |
| C06 | FAIL | `MISSING_CUSTOMER_ID` |
| C07 | FAIL | `INVALID_SYNTHETIC_EMAIL` |
| C08 | FAIL | `NON_POSITIVE_QUANTITY` |
| C09 | FAIL | `NEGATIVE_UNIT_PRICE` |
| C10 | FAIL | `TOTAL_MISMATCH` |
| C11 | FAIL | `UNKNOWN_CUSTOMER_ID` |
| C12 | FAIL | `STALE_EVENT` |
| C13 | FAIL | `DUPLICATE_ORDER_ID` |
| C14 | FAIL | `DUPLICATE_ORDER_ID` |
| C15 | FAIL | `INVALID_CURRENCY` |
| C16 | FAIL | `FUTURE_EVENT` |

Expected totals:

```text
physical testcase rows       = 16
distinct case IDs            = 16
distinct business order IDs  = 15
PASS testcases               = 5
FAIL testcases               = 11
expected finding occurrences = 11
distinct reason codes        = 10
expected missing findings    = 0
unexpected findings          = 0
```

\[
\mathrm{FixturePositiveCaseShare} = \frac{5}{16} = 31.25\%.
\]

\[
\mathrm{FixtureNegativeCaseShare} = \frac{11}{16} = 68.75\%.
\]

These two ratios describe **deliberate test-suite design**, never production source quality KPIs. Treating them as production defect forecasts commits **selection bias** from planting 11 faults intentionally.

### 5.3. Oracles Must Check “The Right Error,” Not Just “An Error Occurred”

Suppose C08 has an injected quantity fault yet the validator emits `INVALID_CURRENCY`. The test must NOT pass simply because C08 failed once. Match at minimum:

```text
(case_id, rule_id, reason_code, expected outcome)
```

Here each negative row has exactly one expected finding, so an exact sorted reason list works. In multi-fault tests, compare the **multiset of findings** so duplicate occurrences and unexpected extra findings are never ignored.

**Missing finding:** oracle expects `TOTAL_MISMATCH` and actual omits it. **Unexpected finding:** actual adds `NEGATIVE_UNIT_PRICE` on a positive price. **Wrong classification:** oracle expects `UNKNOWN_CUSTOMER_ID` while actual reports `MISSING_CUSTOMER_ID`. All three are test failures.

### 5.4. Reference Fixtures Must Be Independent of the Table Under Test

If the FK check builds valid customers via `SELECT DISTINCT customer_id FROM orders`, then C11 **validates itself** because `C-SYN-999` sits inside `orders`. That creates a **broken test oracle**. Reference set `C-SYN-001..020` must be maintained **independently** and must never auto-expand from observed inputs.

Likewise, expected order keys and control totals come from the upfront synthetic contract—never read back from output tables and labeled “expected.”

## 6. Two-Gate Testing Framework: Behavioral Correctness and Privacy Safety

### 6.1. Fixture Lifecycle Flow

```mermaid
flowchart TD
    A["Approved schema + synthetic-only policy"] --> B["Generate positive baselines"]
    B --> C["Inject deliberate defect mutations"]
    A --> D["Independent expected findings oracle"]
    C --> E["Privacy/source preflight"]
    E --> F{"No real data / safe sink?"}
    F -->|"BLOCK"| G["Stop; purge restricted artifacts; incident"]
    F -->|"PASS"| H["Run DATA_QUALITY validator"]
    H --> I["Compare exact actual findings vs oracle"]
    D --> I
    I --> J{"Oracle matched?"}
    J -->|"No"| K["TEST_FAIL + minimal evidence"]
    J -->|"Yes"| L["TEST_PASS"]
    L --> M["Report rule coverage + privacy gate"]
    K --> M
```

**Two independent gates:**

- **Privacy/source gate:** verifies fixtures originate strictly from authorized synthetic sources, contain no sensitive fields, and reach no external sinks. If it FAILS, **stop immediately** without publishing payloads openly for debugging.
- **DQ behavior gate:** compares actual findings against the oracle, catching real defects with zero false positives. If it FAILS, the pipeline may contain logic bugs even when synthetic data is completely privacy-safe.

A test run passes overall **only when both** *privacy gate PASSES* and *behavior gate PASSES*. **Never** waive a privacy gate because behavioral unit tests are green.

### 6.2. What Should a Fixture Manifest Record?

```yaml
fixture_id: SYNTHETIC-QUALITY-011
fixture_version: v1
source_classification: GENERATED_FROM_SCHEMA_ONLY
environment: TEST_ISOLATED
generator_version: synthetic-order-v1
generator_seed: 20261210
rule_set_version: order-quality-v1
as_of_date: '2026-12-10'
expected_input_cases: 16
expected_positive_cases: 5
expected_negative_cases: 11
expected_issue_occurrences: 11
expected_distinct_order_ids: 15
external_network_calls_allowed: false
production_data_sources_allowed: false
```

This is an **illustrative manifest** explaining provenance, **not** a file required in your workspace. Production manifests should also record artifact digests, generation job IDs, policy approvers, environment IDs, retention periods, owners, and explicit expected rules/findings.

### 6.3. A Seed Is Not a Secret and Does Not Prove Privacy

Fixed seeds support repeatable tests and bug reproduction:

```text
seed = 20261210
generator_version = synthetic-order-v1
fixture_version = v1
```

However:

- `Random`/`SplittableRandom` with a fixed seed **does not protect tokens or passwords** and does not make real data “private.”
- If a generator reads real production records as input, a fixed seed still leaks training information.
- Changing generator versions or PRNG call order alters outputs even with the same seed.
- Retain **oracle/version/artifact digests** rather than relying on seed alone as proof.

**High reproducibility** = identical code/version, config, seed, timezone, fixture source, and oracle. **High privacy** = absence or protection of sensitive data per threat model—two distinct properties.

### 6.4. Can Regex Prove “100% Privacy Safety”?

No. Regex, email/secret scanners, allowlisted domains, and ID prefixes catch only **specific known patterns**, never proving zero re-identification risk. Privacy assurance combines **clean generation provenance**, data-flow isolation, code review, access controls, scanners, DLP, sink restrictions, and targeted privacy reviews.

A 16-digit regex can falsely flag synthetic IDs/amounts as payment cards; conversely, sensitive unstructured secrets may match no regex at all. Therefore privacy findings always require **human triage** and must **never be dismissed** simply because common patterns were absent.

## 7. PostgreSQL: Generating and Verifying 16 Cases Without Real Tables

The SQL below is **self-contained**, using only `VALUES`, `generate_series`, and PostgreSQL CTEs. It reads no user databases, creates or alters no persistent tables, and requires zero production connections. Use it directly to verify the Section 5 oracle.

### 7.1. Generating Fixtures, Running Rules, and Checking Expected Outcomes

```sql
WITH
settings(as_of, max_age_days) AS (
    VALUES (DATE '2026-12-10', 7::integer)
),
synthetic_customers(customer_id) AS (
    SELECT 'C-SYN-' || lpad(n::text, 3, '0')
    FROM generate_series(1,20) AS g(n)
),
fixtures(
    case_id, order_id, customer_id, email,
    quantity, unit_price, declared_total,
    currency, event_date
) AS (
    VALUES
        ('C01'::text,'O-SYN-001'::text,'C-SYN-001'::text,
         't01@example.invalid'::text,2::integer,10000::numeric,
         20000::numeric,'VND'::text,DATE '2026-12-09'),
        ('C02','O-SYN-002','C-SYN-002',
         't02@example.invalid',1,15000,15000,'VND',
         DATE '2026-12-09'),
        ('C03','O-SYN-003','C-SYN-003',
         't03@example.invalid',3,7000,21000,'VND',
         DATE '2026-12-09'),
        ('C04','O-SYN-004','C-SYN-004',
         't04@example.invalid',1,0,0,'VND',
         DATE '2026-12-09'),
        ('C05','O-SYN-005','C-SYN-005',
         't05@example.invalid',2,8000,16000,'VND',
         DATE '2026-12-09'),
        ('C06','O-SYN-006',NULL::text,
         't06@example.invalid',2,5000,10000,'VND',
         DATE '2026-12-09'),
        ('C07','O-SYN-007','C-SYN-007',
         'broken-address',1,5000,5000,'VND',
         DATE '2026-12-09'),
        ('C08','O-SYN-008','C-SYN-008',
         't08@example.invalid',0,5000,0,'VND',
         DATE '2026-12-09'),
        ('C09','O-SYN-009','C-SYN-009',
         't09@example.invalid',2,-5000,-10000,'VND',
         DATE '2026-12-09'),
        ('C10','O-SYN-010','C-SYN-010',
         't10@example.invalid',2,10000,19999,'VND',
         DATE '2026-12-09'),
        ('C11','O-SYN-011','C-SYN-999',
         't11@example.invalid',1,3000,3000,'VND',
         DATE '2026-12-09'),
        ('C12','O-SYN-012','C-SYN-012',
         't12@example.invalid',1,4000,4000,'VND',
         DATE '2026-11-30'),
        ('C13','O-SYN-DUP-001','C-SYN-013',
         't13@example.invalid',2,9000,18000,'VND',
         DATE '2026-12-09'),
        ('C14','O-SYN-DUP-001','C-SYN-014',
         't14@example.invalid',1,6000,6000,'VND',
         DATE '2026-12-09'),
        ('C15','O-SYN-015','C-SYN-015',
         't15@example.invalid',2,4000,8000,'USD',
         DATE '2026-12-09'),
        ('C16','O-SYN-016','C-SYN-016',
         't16@example.invalid',1,1000,1000,'VND',
         DATE '2026-12-12')
),
order_key_counts AS (
    SELECT order_id, COUNT(*) AS key_count
    FROM fixtures
    WHERE order_id IS NOT NULL
    GROUP BY order_id
),
actual_findings AS (
    SELECT
        f.case_id,'DQ-CUSTOMER-REQUIRED'::text AS rule_id,
        'MISSING_CUSTOMER_ID'::text AS reason_code
    FROM fixtures AS f
    WHERE f.customer_id IS NULL

    UNION ALL
    SELECT f.case_id,'DQ-EMAIL-SYNTHETIC',
           'INVALID_SYNTHETIC_EMAIL'
    FROM fixtures AS f
    WHERE f.email IS NULL
       OR f.email !~ '^[a-z0-9._%+-]+@example[.]invalid$'

    UNION ALL
    SELECT f.case_id,'DQ-QUANTITY','NON_POSITIVE_QUANTITY'
    FROM fixtures AS f
    WHERE f.quantity IS NOT NULL AND f.quantity <= 0

    UNION ALL
    SELECT f.case_id,'DQ-UNIT-PRICE','NEGATIVE_UNIT_PRICE'
    FROM fixtures AS f
    WHERE f.unit_price IS NOT NULL AND f.unit_price < 0

    UNION ALL
    SELECT f.case_id,'DQ-LINE-TOTAL','TOTAL_MISMATCH'
    FROM fixtures AS f
    WHERE f.quantity IS NOT NULL
      AND f.unit_price IS NOT NULL
      AND f.declared_total IS NOT NULL
      AND f.declared_total <> f.quantity * f.unit_price

    UNION ALL
    SELECT f.case_id,'DQ-CUSTOMER-REF','UNKNOWN_CUSTOMER_ID'
    FROM fixtures AS f
    WHERE f.customer_id IS NOT NULL
      AND NOT EXISTS (
          SELECT 1
          FROM synthetic_customers AS c
          WHERE c.customer_id = f.customer_id
      )

    UNION ALL
    SELECT f.case_id,'DQ-EVENT-DATE','STALE_EVENT'
    FROM fixtures AS f
    CROSS JOIN settings AS s
    WHERE f.event_date < s.as_of - s.max_age_days

    UNION ALL
    SELECT f.case_id,'DQ-ORDER-UNIQUE','DUPLICATE_ORDER_ID'
    FROM fixtures AS f
    JOIN order_key_counts AS k
      ON k.order_id = f.order_id
    WHERE k.key_count > 1

    UNION ALL
    SELECT f.case_id,'DQ-CURRENCY','INVALID_CURRENCY'
    FROM fixtures AS f
    WHERE f.currency IS DISTINCT FROM 'VND'

    UNION ALL
    SELECT f.case_id,'DQ-EVENT-DATE','FUTURE_EVENT'
    FROM fixtures AS f
    CROSS JOIN settings AS s
    WHERE f.event_date > s.as_of
),
expected_findings(case_id,rule_id,reason_code) AS (
    VALUES
        ('C06'::text,'DQ-CUSTOMER-REQUIRED'::text,
         'MISSING_CUSTOMER_ID'::text),
        ('C07','DQ-EMAIL-SYNTHETIC','INVALID_SYNTHETIC_EMAIL'),
        ('C08','DQ-QUANTITY','NON_POSITIVE_QUANTITY'),
        ('C09','DQ-UNIT-PRICE','NEGATIVE_UNIT_PRICE'),
        ('C10','DQ-LINE-TOTAL','TOTAL_MISMATCH'),
        ('C11','DQ-CUSTOMER-REF','UNKNOWN_CUSTOMER_ID'),
        ('C12','DQ-EVENT-DATE','STALE_EVENT'),
        ('C13','DQ-ORDER-UNIQUE','DUPLICATE_ORDER_ID'),
        ('C14','DQ-ORDER-UNIQUE','DUPLICATE_ORDER_ID'),
        ('C15','DQ-CURRENCY','INVALID_CURRENCY'),
        ('C16','DQ-EVENT-DATE','FUTURE_EVENT')
),
actual_by_case AS (
    SELECT
        case_id,
        COUNT(*) AS actual_issue_n,
        string_agg(
            rule_id || ':' || reason_code, ','
            ORDER BY rule_id,reason_code
        ) AS actual_signature
    FROM actual_findings
    GROUP BY case_id
),
oracle_by_case AS (
    SELECT
        case_id,
        COUNT(*) AS expected_issue_n,
        string_agg(
            rule_id || ':' || reason_code, ','
            ORDER BY rule_id,reason_code
        ) AS expected_signature
    FROM expected_findings
    GROUP BY case_id
),
compared AS (
    SELECT
        f.case_id,f.order_id,
        COALESCE(o.expected_issue_n,0) AS expected_issue_n,
        COALESCE(a.actual_issue_n,0) AS actual_issue_n,
        COALESCE(o.expected_signature,'PASS') AS expected_signature,
        COALESCE(a.actual_signature,'PASS') AS actual_signature,
        CASE WHEN
            COALESCE(a.actual_signature,'PASS') =
            COALESCE(o.expected_signature,'PASS')
        THEN 'MATCH' ELSE 'MISMATCH' END AS oracle_check
    FROM fixtures AS f
    LEFT JOIN actual_by_case AS a ON a.case_id=f.case_id
    LEFT JOIN oracle_by_case AS o ON o.case_id=f.case_id
)
SELECT
    case_id,order_id,
    expected_issue_n,actual_issue_n,
    expected_signature,actual_signature,
    oracle_check,
    COUNT(*) OVER () AS fixture_case_n,
    COUNT(*) FILTER (
        WHERE actual_issue_n=0
    ) OVER () AS actual_pass_case_n,
    COUNT(*) FILTER (
        WHERE actual_issue_n>0
    ) OVER () AS actual_fail_case_n,
    SUM(actual_issue_n) OVER () AS actual_issue_occurrences,
    COUNT(*) FILTER (
        WHERE oracle_check='MISMATCH'
    ) OVER () AS mismatched_case_n
FROM compared
ORDER BY case_id;
```

### 7.2. Expected Output

| Case | Expected issues | Actual issues | Oracle check |
|---|---:|---:|---|
| C01 | 0 | 0 | MATCH |
| C02 | 0 | 0 | MATCH |
| C03 | 0 | 0 | MATCH |
| C04 | 0 | 0 | MATCH |
| C05 | 0 | 0 | MATCH |
| C06 | 1 | 1 | MATCH |
| C07 | 1 | 1 | MATCH |
| C08 | 1 | 1 | MATCH |
| C09 | 1 | 1 | MATCH |
| C10 | 1 | 1 | MATCH |
| C11 | 1 | 1 | MATCH |
| C12 | 1 | 1 | MATCH |
| C13 | 1 | 1 | MATCH |
| C14 | 1 | 1 | MATCH |
| C15 | 1 | 1 | MATCH |
| C16 | 1 | 1 | MATCH |

Summary window columns **repeat across all 16 rows**:

```text
fixture_case_n          = 16
actual_pass_case_n      = 5
actual_fail_case_n      = 11
actual_issue_occurrences= 11
mismatched_case_n       = 0
```

**Never `SUM` window-summary columns across the 16 rows.** They summarize the whole fixture, not individual rows. `expected_signature` and `actual_signature` include `rule_id:reason_code` so a validator firing the wrong rule yet producing one FAIL is caught.

### 7.3. Why Uniqueness Must Evaluate the Full Dataset

`C13` and `C14` share `order_id='O-SYN-DUP-001'`. If a validator processes **each row in isolation** checking `COUNT(*)=1`, both pass erroneously. `order_key_counts` must group across **the full defined key scope**—here the batch. Production contracts typically scope by `(source, tenant, order_id)`; never merge across tenants if order IDs are only tenant-unique.

With two rows sharing one key, the query emits two `DUPLICATE_ORDER_ID` findings (one per affected row). **One duplicate key group** differs from **two affected rows** and from **one surplus row beyond the first**. Measuring duplicate surplus requires a defined authoritative source version or idempotency rule rather than assuming the first-arriving row wins.

### 7.4. Why C09 Does Not Emit an Extra Total Error

`quantity=2`, `unit_price=-5000`, and `declared_total=-10000`. Even though the negative price is **invalid**, the arithmetic equality `declared_total = quantity × unit_price` still holds. `DQ-LINE-TOTAL` checks **arithmetic consistency**, whereas `DQ-UNIT-PRICE` checks **domain validity**. A row can fail validity while passing arithmetic consistency; avoid collapsing distinct rules into a vague “everything invalid” flag.

If policy restricts total checks to run **only** once quantity and price pass domain checks, C09's total rule becomes `NOT_EVALUATED_DUE_TO_DEPENDENCY`, not PASS. That follows your **rule applicability contract**; the sample query deliberately demonstrates pure arithmetic equality and **must not** certify invalid negative invoices.

### 7.5. Testing Date Boundaries with Fixed As-Of

With `as_of = 2026-12-10` and `max_age_days = 7`, the earliest valid SLA date in this fixture is **2026-12-03**. Boundary cases:

```text
2026-12-03 -> PASS timeliness
2026-12-02 -> STALE_EVENT
2026-12-10 -> PASS (exact as_of date)
2026-12-11 -> FUTURE_EVENT
```

Never use `CURRENT_DATE` if golden tests must remain reproducible over time. Never confuse `event_date` with `ingested_at` when measuring real network/processing lag; this check exercises the **event-date domain against a fixed cutoff**.

### 7.6. Limitations of the SQL Example

A `VALUES` query cannot by itself prevent external code from **connecting to production**. In real CI/CD pipelines, enforce:

- Test DB accounts have zero `SELECT` privileges on production.
- Isolated test schemas/datasets and strict source allowlists.
- Zero copying of real records into CTEs, temporary tables, or snapshots.
- No raw row dumps in assertion failure logs; print `case_id, rule, reason`.
- TTL cleanup on fixtures and avoidance of unreviewed backups or debug dumps.

**Important:** the SQL above tests sample rule behavior. It **does not prove absence of PII** merely because emails use `example.invalid`; the privacy gate relies on clean generation provenance and auditing every emitted artifact and metadata field.

## 8. Java 17: Fixed-Seed Generator, Fault Injection, and Oracle Verification

To decouple **generator** from **validator**, this Java 17 program uses `SplittableRandom` to vary quantities/prices *strictly within synthetic bounds*, then injects targeted defects by `case_id`. There are no external parsers, databases, email servers, HTTP clients, or network calls. `SplittableRandom` provides test reproducibility—**never** secret/token generation.

Unlike Section 7's hardcoded SQL rows, **Java's positive baseline** generates different quantities and unit prices; **the oracle matches on fault types and finding counts**, not byte-for-byte payload equality with SQL. When exact payload parity is required, pin identical manifests/bytes from a single generator rather than matching only rule labels.

### 8.1. `SyntheticQualityFixture.java`

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.SplittableRandom;
import java.util.TreeMap;
import java.util.stream.Collectors;

public final class SyntheticQualityFixture {
    private static final LocalDate AS_OF =
        LocalDate.parse("2026-12-10");
    private static final long SEED = 20261210L;

    public record OrderCase(
        String caseId,
        String orderId,
        String customerId,
        String email,
        int quantity,
        BigDecimal unitPrice,
        BigDecimal declaredTotal,
        String currency,
        LocalDate eventDate
    ) {}

    public record Finding(
        String caseId,
        String ruleId,
        String reasonCode
    ) {}

    private SyntheticQualityFixture() {}

    private static String code(String prefix, int n) {
        return prefix + String.format(Locale.ROOT, "%03d", n);
    }

    private static String caseId(int n) {
        return String.format(Locale.ROOT, "C%02d", n);
    }

    // GENERATED FROM SCRATCH: no file reads, no production calls,
    // no real name or email lists.
    public static List<OrderCase> generate(long seed) {
        SplittableRandom random = new SplittableRandom(seed);
        List<OrderCase> out = new ArrayList<>();
        for (int n = 1; n <= 16; n++) {
            String testCaseId = caseId(n);
            String orderId = code("O-SYN-", n);
            String customerId = code("C-SYN-", n);
            String email = String.format(
                Locale.ROOT,"t%02d@example.invalid",n);
            int quantity = 1 + random.nextInt(3);
            BigDecimal price = BigDecimal.valueOf(
                1000L * (1 + random.nextInt(20)));
            LocalDate eventDate =
                LocalDate.parse("2026-12-09");
            String currency = "VND";

            // Positive boundary: zero-price item is permitted.
            if (n == 4) price = BigDecimal.ZERO;

            // Inject one deliberate fault per negative case.
            switch (n) {
                case 6 -> customerId = null;
                case 7 -> email = "broken-address";
                case 8 -> quantity = 0;
                case 9 -> price = price.negate();
                case 11 -> customerId = "C-SYN-999";
                case 12 -> eventDate =
                    LocalDate.parse("2026-11-30");
                case 13, 14 -> orderId = "O-SYN-DUP-001";
                case 15 -> currency = "USD";
                case 16 -> eventDate =
                    LocalDate.parse("2026-12-12");
                default -> { /* positive or C10 */ }
            }

            // Compute arithmetic consistency from mutated inputs.
            BigDecimal total = price.multiply(
                BigDecimal.valueOf(quantity));
            if (n == 10) {
                total = total.subtract(BigDecimal.ONE);
            }
            out.add(new OrderCase(
                testCaseId,orderId,customerId,email,
                quantity,price,total,currency,eventDate));
        }
        return List.copyOf(out);
    }

    public static Set<String> syntheticCustomerReferences() {
        Set<String> ids = new HashSet<>();
        for (int n = 1; n <= 20; n++) {
            ids.add(code("C-SYN-", n));
        }
        return Set.copyOf(ids);
    }

    private static void add(
        List<Finding> out,
        OrderCase row,
        String rule,
        String reason
    ) {
        out.add(new Finding(row.caseId(),rule,reason));
    }

    public static List<Finding> validate(
        List<OrderCase> rows,
        Set<String> referenceCustomers,
        LocalDate asOf
    ) {
        Map<String, Long> orderIdCounts = new HashMap<>();
        for (OrderCase row : rows) {
            if (row.orderId() != null) {
                orderIdCounts.merge(
                    row.orderId(),1L,Long::sum);
            }
        }

        List<Finding> findings = new ArrayList<>();
        for (OrderCase row : rows) {
            if (row.customerId() == null) {
                add(findings,row,"DQ-CUSTOMER-REQUIRED",
                    "MISSING_CUSTOMER_ID");
            }
            if (row.email() == null ||
                !row.email().matches(
                  "[a-z0-9._%+-]+@example[.]invalid")) {
                add(findings,row,"DQ-EMAIL-SYNTHETIC",
                    "INVALID_SYNTHETIC_EMAIL");
            }
            if (row.quantity() <= 0) {
                add(findings,row,"DQ-QUANTITY",
                    "NON_POSITIVE_QUANTITY");
            }
            if (row.unitPrice().signum() < 0) {
                add(findings,row,"DQ-UNIT-PRICE",
                    "NEGATIVE_UNIT_PRICE");
            }
            BigDecimal expectedTotal = row.unitPrice()
                .multiply(BigDecimal.valueOf(row.quantity()));
            if (row.declaredTotal()
                    .compareTo(expectedTotal) != 0) {
                add(findings,row,"DQ-LINE-TOTAL",
                    "TOTAL_MISMATCH");
            }
            // Missing customer ID is a completeness error;
            // do not also classify it as unknown reference.
            if (row.customerId() != null &&
                !referenceCustomers.contains(row.customerId())) {
                add(findings,row,"DQ-CUSTOMER-REF",
                    "UNKNOWN_CUSTOMER_ID");
            }
            if (row.eventDate().isBefore(asOf.minusDays(7))) {
                add(findings,row,"DQ-EVENT-DATE",
                    "STALE_EVENT");
            }
            if (orderIdCounts.getOrDefault(
                    row.orderId(),0L) > 1) {
                add(findings,row,"DQ-ORDER-UNIQUE",
                    "DUPLICATE_ORDER_ID");
            }
            if (!"VND".equals(row.currency())) {
                add(findings,row,"DQ-CURRENCY",
                    "INVALID_CURRENCY");
            }
            if (row.eventDate().isAfter(asOf)) {
                add(findings,row,"DQ-EVENT-DATE",
                    "FUTURE_EVENT");
            }
        }
        findings.sort(
            Comparator.comparing(Finding::caseId)
                .thenComparing(Finding::ruleId)
                .thenComparing(Finding::reasonCode));
        return List.copyOf(findings);
    }

    // Oracle is NOT derived from validate(): declared separately
    // per testcase requirements defined in Section 5.
    private static Map<String,String> expectedOracle() {
        return Map.ofEntries(
            Map.entry("C06",
                "DQ-CUSTOMER-REQUIRED:MISSING_CUSTOMER_ID"),
            Map.entry("C07",
                "DQ-EMAIL-SYNTHETIC:INVALID_SYNTHETIC_EMAIL"),
            Map.entry("C08",
                "DQ-QUANTITY:NON_POSITIVE_QUANTITY"),
            Map.entry("C09",
                "DQ-UNIT-PRICE:NEGATIVE_UNIT_PRICE"),
            Map.entry("C10",
                "DQ-LINE-TOTAL:TOTAL_MISMATCH"),
            Map.entry("C11",
                "DQ-CUSTOMER-REF:UNKNOWN_CUSTOMER_ID"),
            Map.entry("C12",
                "DQ-EVENT-DATE:STALE_EVENT"),
            Map.entry("C13",
                "DQ-ORDER-UNIQUE:DUPLICATE_ORDER_ID"),
            Map.entry("C14",
                "DQ-ORDER-UNIQUE:DUPLICATE_ORDER_ID"),
            Map.entry("C15",
                "DQ-CURRENCY:INVALID_CURRENCY"),
            Map.entry("C16",
                "DQ-EVENT-DATE:FUTURE_EVENT")
        );
    }

    // Format guard is only one layer of the privacy gate.
    // No string check alone can prove total absence of PII.
    public static void guardFixtureFormat(
        List<OrderCase> rows
    ) {
        Set<String> caseIds = new HashSet<>();
        for (OrderCase row : rows) {
            if (!caseIds.add(row.caseId()) ||
                !row.caseId().matches("C[0-9]{2}") ||
                !row.orderId().startsWith("O-SYN-") ||
                (row.customerId() != null &&
                 !row.customerId().startsWith("C-SYN-"))) {
                throw new IllegalStateException(
                    "SYNTHETIC_ID_GUARD_FAIL");
            }
            // Emails with @ must stay inside .invalid domain.
            // broken-address without @ is a negative format test.
            if (row.email() != null &&
                row.email().contains("@") &&
                !row.email().matches(
                    "[a-z0-9._%+-]+@example[.]invalid")) {
                throw new IllegalStateException(
                    "EXTERNAL_EMAIL_DOMAIN_GUARD_FAIL");
            }
        }
    }

    private static String signature(List<Finding> findings) {
        if (findings.isEmpty()) return "PASS";
        return findings.stream()
            .map(f -> f.ruleId() + ":" + f.reasonCode())
            .sorted()
            .collect(Collectors.joining(","));
    }

    public static void main(String[] args) {
        List<OrderCase> fixtures = generate(SEED);
        guardFixtureFormat(fixtures);
        List<Finding> actual = validate(
            fixtures,syntheticCustomerReferences(),AS_OF);
        Map<String,List<Finding>> byCase =
            actual.stream().collect(
                Collectors.groupingBy(Finding::caseId));
        Map<String,String> oracle = expectedOracle();

        int casesMatched = 0;
        int passed = 0;
        int failed = 0;
        for (OrderCase row : fixtures) {
            String actualSignature = signature(
                byCase.getOrDefault(row.caseId(),List.of()));
            String expectedSignature = oracle.getOrDefault(
                row.caseId(),"PASS");
            if (!actualSignature.equals(expectedSignature)) {
                throw new IllegalStateException(
                    "ORACLE_MISMATCH: " + row.caseId()
                    + " expected=" + expectedSignature
                    + " actual=" + actualSignature);
            }
            casesMatched++;
            if ("PASS".equals(actualSignature)) passed++;
            else failed++;
            // Do not print raw customer/email/amount to CI logs.
            System.out.println(
                row.caseId() + " -> " + actualSignature);
        }

        long distinctOrderIds = fixtures.stream()
            .map(OrderCase::orderId).distinct().count();
        if (fixtures.size() != 16 || casesMatched != 16 ||
            passed != 5 || failed != 11 ||
            actual.size() != 11 || distinctOrderIds != 15) {
            throw new IllegalStateException(
                "FIXTURE_CONTROL_TOTAL_MISMATCH");
        }
        System.out.println(
            "PASS: cases=16, clean=5, defective=11,"
            + " findings=11, distinctOrders=15");
    }
}
```

### 8.2. Running and Interpreting Results

In a Java 17 environment:

```text
javac SyntheticQualityFixture.java
java SyntheticQualityFixture
```

Expected output (abbreviated):

```text
C01 -> PASS
C02 -> PASS
C03 -> PASS
C04 -> PASS
C05 -> PASS
C06 -> DQ-CUSTOMER-REQUIRED:MISSING_CUSTOMER_ID
C07 -> DQ-EMAIL-SYNTHETIC:INVALID_SYNTHETIC_EMAIL
C08 -> DQ-QUANTITY:NON_POSITIVE_QUANTITY
C09 -> DQ-UNIT-PRICE:NEGATIVE_UNIT_PRICE
C10 -> DQ-LINE-TOTAL:TOTAL_MISMATCH
C11 -> DQ-CUSTOMER-REF:UNKNOWN_CUSTOMER_ID
C12 -> DQ-EVENT-DATE:STALE_EVENT
C13 -> DQ-ORDER-UNIQUE:DUPLICATE_ORDER_ID
C14 -> DQ-ORDER-UNIQUE:DUPLICATE_ORDER_ID
C15 -> DQ-CURRENCY:INVALID_CURRENCY
C16 -> DQ-EVENT-DATE:FUTURE_EVENT
PASS: cases=16, clean=5, defective=11, findings=11, distinctOrders=15
```

This is the **expected output deduced from the sample code's logic**, not a claim that Java was executed while authoring this text. Actual execution and domain review belong to dedicated QA verification.

### 8.3. Analysis of Key Design Decisions

**Build baseline first, inject faults afterward:** C09 negates the price **before** computing `total`, avoiding a spurious `TOTAL_MISMATCH`. C10 intentionally corrupts `total` **after** computing the exact product so only a consistency fault triggers.

**Check uniqueness after generating all 16 rows:** C13 and C14 share a business key so both fail; never alter `case_id` to duplicate it because `case_id` must stay unique to match oracle expectations.

**Keep reference data as an independent fixture:** `syntheticCustomerReferences()` builds 20 valid synthetic IDs. C11 references `C-SYN-999`, failing the FK check. C06 with null customer fails only the required check; do not run `UNKNOWN_CUSTOMER_ID` unconditionally on null.

**Use `BigDecimal` for money:** `unitPrice` and `declaredTotal` use exact decimals instead of `double`, avoiding floating-point precision artifacts causing false mismatches.

**Maintain the oracle as independent constants:** expectations come directly from test requirements rather than calling `validate()`. Because an engineer could still modify generator, validator, and oracle together in one commit, real projects review/version-control oracles separately and reinforce suites with mutation and independent tests.

**Privacy guards are just one layer:** checking prefixes and email domains alone cannot guarantee clean provenance or secret-free logs. Combine code review, isolated test environments, egress denials, and artifact controls.

### 8.4. Limitations of the Java Demo

- `quantity` is primitive `int`, so this demo **cannot represent missing, null, or wrong-type JSON quantities**. Testing schema/parser faults requires raw JSON fixtures and a parsing stage or nullable typed fields with presence flags.
- `unitPrice` and `declaredTotal` are assumed non-null post-schema preflight; production validators check required/type before instantiating `BigDecimal`.
- The Java rules follow one **chosen rule semantics**; if the reference service is unavailable, return `NOT_EVALUATED` rather than treating a missing snapshot as every customer being unknown.
- Zero external side effects are simulated; production code requires transactional idempotency and sandboxed sinks.
- Using the same seed across modified `generate()` implementations can change baseline amounts; never rely solely on one seed to claim byte-level parity with SQL.
- `caseId` is a test handle, not an order or business identity; never deduplicate production orders by it.
- The email rule checks a **specific synthetic domain**, not a general validator for real-world domains.

### 8.5. Extending with Metamorphic Tests

Verify invariants that must hold:

| Transformation | Expectation |
|---|---|
| Permute the order of the 16 rows. | Exact same set of findings by case/rule/reason; order-independent. |
| Re-run with identical seed + generator version. | Exact same fixture; actual and oracle match. |
| Change seed while preserving fault-injection policy. | Positive numbers may change, yet **exact same case-level reasons** hold. |
| Add a verified transport retry of C01 during ingestion. | Physical receipts rise, **logical cases** stay unchanged under source-event idempotency. |
| Fix C08 quantity alone from 0 → 1 and update total accordingly. | C08 finding disappears; if it persists, fail the test. |
| Fix C11 customer ID to `C-SYN-011`. | `UNKNOWN_CUSTOMER_ID` clears; other cases stay unchanged. |
| Change C04 currency to `USD`. | C04 fails `INVALID_CURRENCY` despite valid quantity and price. |
| Disable the uniqueness rule. | C13/C14 lose findings; oracle mismatches both. |
| Replace C02 email with a real domain. | Privacy/source format guard must `BLOCK` before behavioral tests run. |
| Replace `as_of` with current system date. | Golden test loses reproducibility; pin the fixed date instead. |

**Mutation testing** deliberately breaks a rule branch to confirm the suite fails—never confuse that with permission to feed real PII payloads into test systems. Negative testing evaluates **behavior**; privacy gates enforce **data handling**.

## 9. Checking Leakage and Sensitive Data Across the Fixture Lifecycle

### 9.1. Non-Interchangeable Control Layers

| Layer | Question | Expected evidence |
|---|---|---|
| **Generation provenance** | Is the fixture strictly free of production/CRM/warehouse reads? | Reviewed generator code, zero prod connectors, policy & provenance metadata. |
| **Synthetic values** | Do ID, email, and account fields stay inside allowlisted test domains? | Prefixed IDs, reserved domains, approved test tokens. |
| **Relationships & outliers** | Could the dataset accidentally mirror rare real individuals or links? | No sampling of raw rows; check provenance and outlier/uniqueness risks if trained on real data. |
| **Execution environment** | Can CI/test runners reach production networks or secrets? | Isolated credentials, egress blocks, fixture-only DB grants. |
| **Outputs & logs** | Do test failures dump raw payloads, headers, or tokens? | Minimal structured logs, redaction, artifact allowlists, retention rules. |
| **Storage/backups** | Could fixtures leak into shared buckets? | Isolated test namespaces, TTLs, access reviews, backup/deletion policy. |
| **Privacy assurance** | Is residual risk acceptable for the intended scope? | Threat-model review and data owner / security sign-off where required. |

**Scanners are a safety net, not standalone proof.** A generator emitting synthetic-looking IDs could still query `SELECT ... FROM production` for real monetary figures. Inspect **data sources** and **network/database permissions** first.

### 9.2. Privacy Preflight Pseudocode

```text
assert generator_inputs are approved schema, seed and test config
assert no production or customer data connector is enabled
assert test DB account has no read access to production
assert SMTP/SMS/payment/webhook paths point to stub or disabled sinks

generate fixtures in isolated namespace
check fixture provenance and approved synthetic markers
check reserved email domains / token patterns / secret scanning
check source links and logs for accidentally copied raw content
if any check fails:
    BLOCK publication / stop external side effects
    preserve minimal secure evidence and notify owner
else:
    run DATA_QUALITY behavior validation against fixed oracle
```

This describes a **policy blueprint**, not a concrete deployed API or absolute guarantee that every string is harmless. Scanners can flag synthetic 16-digit sequences as credit cards without knowing whether they are real, while filenames or attachments might leak secrets matching no regex pattern.

### 9.3. Standalone Domain Check Sample in PostgreSQL

All three rows below are **purely invented**, including `sample.test` (a reserved testing TLD). Row P01 is a **privacy-negative test case**: it uses a domain outside **this fixture's allowlist** (`example.invalid`), not any real person's email.

```sql
WITH candidate(case_id, email) AS (
    VALUES
      ('P00'::text, 't00@example.invalid'::text),
      ('P01', 't01@sample.test'),
      ('P02', 'broken-address')
)
SELECT
    case_id,
    CASE
        WHEN email LIKE '%@%'
         AND email !~ '^[a-z0-9._%+-]+@example[.]invalid$'
            THEN 'BLOCK_DOMAIN_NOT_ALLOWED'
        WHEN email NOT LIKE '%@%'
            THEN 'FORMAT_NEGATIVE_CASE'
        ELSE 'ALLOWED_SYNTHETIC_EMAIL'
    END AS fixture_guard_result
FROM candidate
ORDER BY case_id;
```

Output:

```text
P00 ALLOWED_SYNTHETIC_EMAIL
P01 BLOCK_DOMAIN_NOT_ALLOWED
P02 FORMAT_NEGATIVE_CASE
```

**Never treat `FORMAT_NEGATIVE_CASE` as a valid email.** It is a deliberately malformed input testing format rules and cannot send messages. When testing “syntactically valid email outside policy allowlist,” use a **reserved testing domain**, stub networking, and mark `expected_privacy_gate=BLOCK`. Never send probe messages to arbitrary external domains.

### 9.4. Why “Shuffled Real Data” Can Still Leak

Suppose you take 1,000 production rows and:

1. Replace names with random strings.
2. Keep transaction dates, ages, locations, and amounts untouched.
3. Shuffle row order.

Remaining attribute combinations can still **uniquely fingerprint** a person or transaction, allowing an attacker with auxiliary data to re-link individuals. Statistical generative models trained on real rows can likewise memorize rare records.

Never call those steps **proven anonymization**. Assessing any synthetic technique derived from real data is a separate discipline requiring a **threat model, membership/attribute inference testing, nearest-neighbor/memorization checks, rare-record controls, access governance**, and formal privacy guarantees. Statistical similarity checks supply only **supporting utility evidence**, never proof of absolute safety.

### 9.5. Pseudonymization and Dictionary Attacks

Avoid:

```text
synthetic_email = sha256(real_email)
synthetic_customer_id = md5(real_customer_id)
```

Inputs such as emails, customer IDs, and region codes come from small or structured domains vulnerable to **guessing and hash comparison**. Keyed HMAC/tokenization reduces casual reversal, yet **records may remain linkable to individuals**, and keys/maps must be guarded as sensitive secrets—never distributed as public data.

For this lesson, a simpler and threat-model-safe pattern is:

```text
synthetic_customer_id = "C-SYN-" + sequential_test_number
```

Zero mapping exists from real customers to synthetic IDs, leaving no secret table to compromise. This fits whenever the goal is testing **logic, boundaries, and failure handling** rather than reproducing personal behavioral distributions.

### 9.6. Preventing Test Fixtures from Triggering Real Effects

Even with zero PII, a test record carrying `amount=-5000`, `currency='USD'`, or duplicate keys can cause real damage if sent into live operations:

- **Email/SMS:** disable sending, use fake inboxes, and allowlist only approved internal test sinks.
- **Payments:** use sandbox credentials with zero real fund movement and block production endpoints.
- **Inventory/fulfillment:** stub stock, booking, and shipping APIs so no real reservations happen.
- **CRM/analytics:** tag records with `synthetic=true` and test source identifiers; deny ingestion into production aggregates.
- **Notifications/incident alerts:** route to test channels so injected errors never page on-call engineers.
- **Privacy/audit logs:** separate `incident-test` namespaces so compliance reports stay clean.

**The `SYN` prefix is not a firewall.** If a test runner holds production credentials, a single misconfiguration still pushes fake payloads into real sinks. Enforce **IAM permissions and network controls** at the receiver—not merely naming conventions.

## 10. Certifying Fixtures by Coverage and Reproducibility

### 10.1. Five Distinct Testing Tiers

| Tier | Example | What it proves |
|---|---|---|
| **Unit rule** | Quantity 0 ⇒ `NON_POSITIVE_QUANTITY`. | One rule works on specific values and types. |
| **Cross-field** | Declared 19,999 instead of 20,000. | Consistency logic and arithmetic semantics. |
| **Cross-record** | Two rows sharing an order ID. | Uniqueness across the dataset's defined key scope. |
| **Pipeline/e2e** | Quarantine, replay, retry, sink idempotency. | End-to-end orchestration never drops or duplicates records. |
| **Security/privacy** | Zero prod access, no egress, zero PII in logs. | Synthetic fixtures stay within threat-model bounds. |

A 16-row fixture suffices to **illustrate and regression-test targeted rules**, not to certify an entire pipeline for arbitrary schemas, inputs, and attacks.

### 10.2. Coverage Must Explicitly State Its Denominator

For the golden dataset:

\[
\mathrm{NegativeCaseDetection}
=\frac{\text{negative cases matching exact expected findings}}
{\text{designed negative cases}}.
\]

When working correctly:

\[
\mathrm{NegativeCaseDetection}=\frac{11}{11}=100\%.
\]

\[
\mathrm{PositiveCaseRejectionRate}
=\frac{\text{positive cases wrongly flagged FAIL}}
{\text{designed positive cases}}
=\frac{0}{5}=0\%.
\]

\[
\mathrm{ExactOracleCaseAgreement}
=\frac{16}{16}=100\%.
\]

**Never call** `11/11` “ML recall over production” or “100% accurate production data”: negative cases were crafted by the test team, not sampled as ground truth across live traffic. This figure certifies **this suite's ability** to catch planted defects.

### 10.3. Distinguishing Expected Issues, Observed Issues, and Affected Documents

| Concept | Count in golden set | Meaning |
|---|---:|---|
| Physical testcase rows | 16 | Test input units. |
| Distinct business order IDs | 15 | One duplicate key group exists. |
| Designed negative cases | 11 | Rows expected to FAIL. |
| Designed positive cases | 5 | Rows expected to PASS. |
| Expected issue occurrences | 11 | One finding per negative row. |
| Distinct reason codes | 10 | Duplicate reason repeats on C13 and C14. |
| Actual issue occurrences (when right) | 11 | Validator emits exact 11 findings. |
| Missing / unexpected findings (when right) | 0 / 0 | Exact oracle comparison. |

If tomorrow a single case carries **two faults**, total issues rise by 2 while failed-case count rises by 1. Never divide total findings by rows and call it “defect row rate”; that is **finding density**.

### 10.4. Multiple Positive Cases Are Essential

A trivial validator:

```text
validate(anything) -> FAIL
```

“detects” all negative cases if a test only asserts **some FAIL occurred**, yet rejects all clean baselines C01–C05. Always:

1. Maintain independent positive controls.
2. Match exact rule and reason codes, not boolean FAIL.
3. Include boundary positives (`quantity=1`, `price=0`, exact cutoff `event_date`).
4. Verify `NOT_EVALUATED`/dependency-blocked handling to prevent error cascades.
5. Run mutation tests deleting rule branches to confirm the suite actually catches regressions.

### 10.5. “Expected Failure” Tests Can Confuse Reporting

In CI, a negative test case **PASSES** whenever the validator **correctly returns FAIL**:

```text
Input C08: quantity=0
Validator outcome: FAIL/NON_POSITIVE_QUANTITY
Oracle comparison: MATCH
CI testcase status: PASS
```

Keep four columns strictly separate:

```text
expected_data_quality_outcome
actual_data_quality_outcome
oracle_comparison_status
ci_test_status
```

Never forward a `CI_PASS` event into a production data quality dashboard implying C08's data is clean. **Test suite PASS** and **audited data PASS** are completely separate concepts.

### 10.6. Parameters That Must Be Versioned

```text
fixture_id / fixture_version
generator_source_version / artifact digest
seed / PRNG implementation
schema_id / schema_version
rule_set_id / rule_versions
reference_fixture_version
as_of_date / timezone
expected_oracle_version
privacy_policy_version
target test environment / sink policy
```

If tonight's suite passes under v1 rules (`price >= 0`), and tomorrow v2 tightens to `price > 0`, C04 must either update its versioned expectation or stay pinned to the v1 suite. **Never silently rewrite the oracle to make a failing build green** without documenting the rule contract change.

### 10.7. Blocking Overly Trivial “Toy” Data Patterns

To stop validators from passing only oversimplified inputs, add **practical synthetic edge cases**:

- Unicode field values, leading/trailing spaces, escaped JSON characters, long strings, nested arrays, `null` vs missing keys.
- Decimals with varying scale, signed zero `±0`, and explicit rounding rules.
- 0 rows, 1 row, large batches, multi-partition sources.
- Out-of-order arrivals, retries, duplicate business keys vs duplicate transport receipts (distinct concepts).
- Stale/missing reference snapshots, `NOT_EVALUATED`, documented waivers/exceptions.
- Near-boundary time windows, source liveness checks, and manifest gaps.

Still generate every one from **invented schema/logic**, never by borrowing a “redacted” production trace. When scaling up stress tests, bound environments and resource quotas so tests never degrade live services.

## 11. Realism Fidelity vs. Generalization Limits

### 11.1. Three Quality Axes for Synthetic Fixtures

1. **Contract validity:** positive cases satisfy schema/business rules; negative cases break only their planted constraint.
2. **Testing utility:** cases span target boundaries, interactions, and pipeline paths; oracles catch regressions.
3. **Privacy/security:** zero real records, zero leaked secrets, controlled environments and outputs.

**Never maximize one axis by sacrificing the other two.** A hyper-realistic fixture copied from customer behaviors fails safety. A sterile fixture where every order is `quantity=1, price=1000` misses rounding bugs and distribution drift. Add **invented synthetic edge cases** rather than copying rare real users.

### 11.2. Classic Trap When Interpreting Fixture Distributions

When a test batch deliberately plants 11/16 failing cases, distributions like:

```text
quantity = 0 in C08
unit_price < 0 in C09
currency != VND in C15
event_date outside SLA in C12/C16
```

reflect **test construction**, not **data drift**. Never save this fixture's histogram as a production baseline for statistical monitors. To test a drift detector, craft **separate synthetic distributions** under a documented model (e.g., Baseline A vs Shifted B) with defined shift magnitude, sample size, and expected detection vs false-alarm oracles.

**Do not overstate realism:** passing a synthetic drift test built under simple independence assumptions does not prove a detector will perform identically on real feeds featuring seasonality, mixed sources, correlations, and missingness.

### 11.3. Self-Correcting Generators: Risk of “Always-Green Tests”

Broken test pattern:

```text
actual_findings = validate(fixtures)
expected_findings = actual_findings
assert actual_findings == expected_findings
```

That loop validates nothing. Worse still is a generator silently fixing negative cases via `COALESCE(NULL, 'C-SYN-001')` or `ABS(price)` **before the validator runs**, disarming the fault injection.

Proper workflow:

1. Declare the oracle from requirements.
2. Generate clean baselines.
3. Inject faults **after** any baseline normalization.
4. Pin the fixture snapshot and artifact digest.
5. Run the validator.
6. Compare **oracle vs actual**, failing on missing, extra, or mismatched reasons.
7. Update the oracle only alongside reviewed requirement versioning.

### 11.4. Must Accuracy Tests Always Use Real Data?

Not for all purposes. You can construct **two independent synthetic sources with known ground truth**:

```text
Synthetic authoritative price catalog:
  SKU-SYN-A -> 10000 VND
  SKU-SYN-B -> 15000 VND

Synthetic order line:
  SKU-SYN-A, observed_unit_price=11000 VND

Expected finding:
  PRICE_REFERENCE_MISMATCH
```

This tests **accuracy against a synthetic oracle**: the true catalog price is known independently as 10,000 VND. It proves the comparison code works, without claiming production catalogs are error-free.

Whenever an organization truly needs validation on real scenarios, isolate that work inside an **approved governed environment** with strict permissions, retention limits, privacy review, and independent sign-off—never drop real records into shared repo fixtures.

## 12. Testing Pipeline: From Fixtures to CI/CD and Reporting

### 12.1. Three Test-Data Tiers Never to Mix

| Tier | Purpose | Governance |
|---|---|---|
| **Unit fixtures** | Handful of rows per rule; fast and deterministic. | Safe in git repository once reviewed free of sensitive content. |
| **Integration fixtures** | Multi-source synthetic streams, DB references, transactions, Kafka/message mocks. | Isolated namespaces, service stubs, cleanup, test-only credentials. |
| **Load/chaos fixtures** | High-volume events, retries, backpressure, crashes, recovery. | Quota-bounded sandboxes, zero live sinks, synthetic source contracts. |

**Never pull staging data by default**, since staging holds real customer copies in many organizations. Calling an environment “test” does not automatically make its data synthetic or safe.

### 12.2. Example Test-Only Configuration

```yaml
fixture:
  id: SYNTHETIC-QUALITY-011
  mode: GENERATED_FROM_SCHEMA_ONLY
  seed: 20261210
  version: v1
  asOfDate: '2026-12-10'
privacy:
  noProductionSources: true
  allowedEmailDomain: example.invalid
  forbidExternalNetwork: true
  redactPayloadInLogs: true
  failClosedOnUnknownProvenance: true
qualityOracle:
  expectedCases: 16
  expectedCleanCases: 5
  expectedDefectiveCases: 11
  expectedIssueOccurrences: 11
outputs:
  sink: TEST_STUB
  persistRawPayload: false
  reportFields:
    - caseId
    - ruleId
    - reasonCode
    - oracleComparison
```

This is a **conceptual template**, not a specific framework syntax. Writing `forbidExternalNetwork: true` in YAML does not block sockets by itself; enforce real **network policies, ACLs, and scoped credentials**. Likewise, `persistRawPayload: false` must be enforced across logging, snapshots, crash dumps, and CI artifact collectors.

### 12.3. Recommended CI Pipeline

```mermaid
flowchart TD
    A["Review fixture schema / code + oracle"] --> B["Static secret/privacy scan"]
    B --> C["Generate synthetic fixtures isolated"]
    C --> D["Input/source allowlist + no-egress checks"]
    D --> E{"Privacy gate"}
    E -->|"BLOCK"| F["Do not publish payload; secure incident"]
    E -->|"PASS"| G["Validate fixture structure + expected counts"]
    G --> H["Execute SQL/Java DQ rules"]
    H --> I["Compare exact expected vs actual findings"]
    I --> J{"Behavior gate"}
    J -->|"FAIL"| K["Minimal CI report + block promotion"]
    J -->|"PASS"| L["Regression/edge test suite"]
    L --> M["Artifact privacy scan + retention check"]
    M --> N{"Final release gate"}
    N -->|"PASS"| O["Report signed fixture manifest + status"]
    N -->|"FAIL"| F
```

Even if behavioral tests pass, if a CI log prints a synthetic payload containing an accidentally pasted token or credential, the final privacy gate must FAIL. Never let “tests passed” publish unreviewed artifacts.

### 12.4. CI Output Should Separate Four Status Axes

```json
{
  "fixtureId": "SYNTHETIC-QUALITY-011",
  "fixtureVersion": "v1",
  "privacyGate": "PASS",
  "sourceProvenance": "GENERATED_FROM_SCHEMA_ONLY",
  "oracleComparison": "MATCH",
  "positiveCases": 5,
  "negativeCases": 11,
  "expectedFindings": 11,
  "actualFindings": 11,
  "unexpectedFindings": 0,
  "missingFindings": 0,
  "ciStatus": "PASS"
}
```

This shows the **expected report for the golden dataset**. Live runs must populate each field from **observed execution evidence** rather than hardcoding `PASS`. Whenever provenance, egress, or access checks cannot be verified, report `NOT_VERIFIED` and enforce **fail-closed** CI promotion per policy.

### 12.5. Why Avoid Dumping Raw Rows on Assertion Failures?

A concise diagnostic:

```text
FAIL C08 expected DQ-QUANTITY:NON_POSITIVE_QUANTITY
         actual   PASS
generatorVersion=synthetic-order-v1
fixtureDigest=<approved digest>
```

is plenty to pinpoint the logic bug while letting engineers inspect the fixture inside an authorized test sandbox. There is no need to dump `email, customer_id, address, payload, credentials` into public CI logs. When detailed debugging artifacts are needed, enforce ACLs, short TTLs, and reviews—a fixture **could** become contaminated with secrets due to an upstream bug despite safe design.

### 12.6. Keep CI Tests Out of Production Metrics

If real pipelines publish DQ metrics via brokers and topics:

- Route test runs to a dedicated **test topic/namespace**, isolated from live metrics.
- Tag envelopes with `synthetic=true` and test source metadata; production consumers reject unallowlisted sources.
- Exclude test events from operational SLOs and alerts so incidents never fire falsely.
- Use dedicated test quarantine/DLQ storage so synthetic floods never exhaust live quotas.
- Enforce cleanup/TTL on test topics, DBs, outboxes, object buckets, and screenshots.
- Preserve stable synthetic event identities during replay so transport retries never create extra logical orders.

**A test suite intentionally packed with faults** must never make an executive dashboard report that production quality dropped by 68.75%.

### 12.7. Retries and Deterministic Replay

Suppose a broker delivers C13 twice due to an ACK timeout:

```text
source event: SYN-EVT-C13 / v1
receipt A:  transport attempt 1
receipt B:  transport attempt 2
logical order ID: O-SYN-DUP-001
```

Both receipts belong to **one logical event**; transport duplication **differs from** the business-key collision between C13 and C14 because C13 and C14 are **two distinct events** sharing an order ID. The pipeline must:

1. Deduplicate receipts by source event ID/version (not by `order_id` alone).
2. Then evaluate business `order_id` uniqueness across canonical events.
3. Flag both C13 and C14 as affected rows when policy dictates.
4. Emit no third finding merely because C13 retried over transport.

Deduplicating by `order_id` **before** checking uniqueness would drop C13 or C14 and **conceal a real business-key collision**—a severe logic defect.

## 13. Runbook for Fixture Leaks, Oracle Mismatches, or Broken Pipelines

### 13.1. Suspected PII or Secrets in a Fixture

1. **Stop/quarantine** the fixture immediately and block further network transmission, artifact uploads, or log output.
2. Never paste raw payloads into public chats, issue trackers, or ordinary emails asking for help.
3. Trace **provenance**: generator code, connectors, seeds/configs, attached assets, and dependencies.
4. Classify exposed data; audit who accessed CI logs, buckets, caches, backups, and retention windows.
5. Restrict permissions, rotate/revoke compromised credentials if any secrets leaked, and escalate via organizational security/privacy incident channels.
6. Purge/remediate artifacts under policy while retaining **minimal secure forensic evidence**.
7. Fix the generator to synthesize cleanly from invented schemas/rules; add regression guards and revoke prod DB access.
8. Resume test jobs only after privacy and quality owners verify fixes and grant sign-off.

**Never declare data “anonymized” merely by stripping email fields** when quasi-identifiers still allow linkage. Evaluate real exposures by full data flow, attributes, and applicable regulations—never by one regex pass.

### 13.2. Safe Fixture, Yet Oracle Mismatch

Suppose C10 expects `TOTAL_MISMATCH` yet actual returns `PASS`:

1. Verify fixture version, `as_of`, seed, and generator version.
2. Inspect generated C10 values **inside the secure test sandbox**; confirm `declared_total ≠ quantity × unit_price`.
3. Verify `DQ-LINE-TOTAL` ran with proper applicability and wasn't disabled.
4. Inspect numeric precision: `BigDecimal`, currency/scale, tolerance, and null preconditions.
5. Confirm validator outputs persisted durably without silent filtering during serialization or sink writes.
6. Compare actual vs oracle **per `(case, rule, reason)`**, not just aggregate counts.
7. Fix the **rule/generator defect** or update reviewed requirements—never bend the oracle just to force a green build.

If C09 unexpectedly also emits `TOTAL_MISMATCH`, check whether the generator broke `declared_total` after negating unit price. That indicates either a **generator mutation bug** or divergent rule/oracle semantics.

### 13.3. Transport Retries Inflate Findings

If replaying C13 writes two findings:

- Inspect source event ID/version, broker offsets/attempts, and checkpoint/dedup state.
- Ensure source-event idempotency executes before scoring and before business-key uniqueness aggregation.
- Count physical receipts separately from distinct logical cases.
- Verify final finding keys include `(run, case_id, rule_id, rule_version, reason)` with idempotent upserts or unique constraints.
- Compare against the 11 expected oracle findings; any duplicate replay finding fails the suite.
- Verify alerting/ticketing sinks do not open duplicate tickets for the same logical issue.

Never “fix” duplicates via batch-wide `SELECT DISTINCT reason_code`: C13 and C14 share reason `DUPLICATE_ORDER_ID` yet are **two distinct affected cases** that must both remain visible.

### 13.4. Corrupted Reference Fixture

If a test author accidentally adds `C-SYN-999` to `syntheticCustomerReferences()`:

- C11 stops being an orphan ⇒ `UNKNOWN_CUSTOMER_ID` disappears.
- The oracle must flag a mismatch; **never change the oracle to PASS** when the test's purpose is orphan detection.
- Restore the independent reference fixture, pin its version, and review mutations.
- In multi-tenant setups, verify reference lookups match both `tenant_id` and snapshot so cross-tenant matches never leak pass statuses.

**Test fixtures encompass more than just the primary input table.** Reference datasets, manifests, and control totals must also be governed as first-class versioned test assets.

### 13.5. CI Fails Due to Environment Outage Rather Than Data

An unreachable reference service can leave lookup rules **unevaluated**:

```text
Data-level:
  VALIDITY: PASS / FAIL / NOT_EVALUATED

Execution-level:
  TEST_BLOCKED_BY_ENVIRONMENT
  TIMEOUT / REFERENCE_UNAVAILABLE
```

Never translate reference unavailability into `UNKNOWN_CUSTOMER_ID` across all rows; that turns an **environment dependency failure** into 16 fake customer-lookup errors. Apply bounded retries, use an isolated local reference fixture, or mark execution blocked—CI must never report PASS unless the oracle actually executed.

### 13.6. Pipeline Release Gate Decisions

Example release gate table:

| Criterion | Outcome if unmet |
|---|---|
| Fixture provenance verified free of production sources. | **BLOCK_PRIVACY**. |
| Data scanner + egress/stub checks pass policy. | **BLOCK_PRIVACY/SECURITY_REVIEW**. |
| 16 cases, 16 distinct case IDs, 15 order IDs confirmed. | **BLOCK_FIXTURE_INTEGRITY**. |
| Oracle with 11 expected findings reviewed & versioned. | **BLOCK_ORACLE_MISSING**. |
| Exact oracle agreement across all 16/16 cases. | **BLOCK_BEHAVIOR_REGRESSION**. |
| Zero false failures across positive controls C01–C05. | **BLOCK_FALSE_POSITIVES**. |
| Zero unexpected findings + verified idempotency. | **BLOCK_DUPLICATE_OR_MISCLASSIFIED_RESULT**. |
| Test logs/artifacts verified free of PII/secrets. | **BLOCK_ARTIFACT_PRIVACY**. |
| Reviewer, owner, and expiry metadata complete. | **HOLD_RELEASE** per policy. |

**A green synthetic test suite never replaces production canaries and observability.** It only certifies modeled scenarios. Post-deploy, keep monitoring profiling stats, data drift, invalid rates, source liveness, late arrivals, and downstream consumer impact on authorized telemetry.

## 14. Hands-On Exercises

Unless stated otherwise, all exercises reference **Section 5's 16-case golden dataset** with reference date **2026-12-10**. Mutations in each question are **independent scenarios**. State clearly the **rule, outcome, reason, testcase count, finding occurrence count, data provenance, and privacy status**.

### Exercise 1 — Choosing Safe Fixture Sources

Evaluate each approach:

1. A team pulls 100 production rows, drops customer names, and keeps dates, locations, and transaction amounts. Can this be called “guaranteed safe fake data”?
2. A team synthesizes ID `C-SYN-001`, email `t01@example.invalid`, and arithmetic prices strictly from the schema without reading real tables. What type of data is this?
3. A team SHA-256 hashes real emails to generate customer IDs. What risks remain?
4. A team trains a generative model on real transaction feeds and samples synthetic records. Why is an additional privacy assessment necessary?
5. Does using a fixed PRNG seed make outputs generated from production data anonymous?
6. A fixture contains no emails or phone numbers, yet embeds an API token and internal endpoint URLs. Should the privacy/security gate pass?
7. A test sends `t01@example.invalid` into the live production email service. Since the input is synthetic, is this practice safe?
8. Contrast “schema-generated synthetic data” with “tokenized real-person data.”

### Exercise 2 — Golden Dataset and Oracle

1. How many physical testcase rows, distinct case IDs, and distinct business order IDs exist?
2. Which cases PASS and which FAIL?
3. List all 11 expected findings with `case_id` and `reason_code`.
4. Why are **both** C13 and C14 flagged as duplicate-affected rows?
5. Why does C09 **not** trigger `TOTAL_MISMATCH` despite a negative unit price?
6. Why does C06 not simultaneously emit `UNKNOWN_CUSTOMER_ID`?
7. How many **distinct reason codes** and total **finding occurrences** are expected?
8. Compute negative cases / total fixture rows and explain why it is **not** production defect prevalence.

### Exercise 3 — Single-Value SQL Mutations

Evaluate independently against the original oracle to see if the test catches each change:

1. Change C08 quantity from 0 to 1 while keeping `declared_total = 0`. Which rules FAIL on C08?
2. Change C08 quantity from 0 to 1 **and** `declared_total` to 5000. Does C08 still FAIL?
3. Change C09 unit price from −5000 to 5000 while keeping `declared_total = −10000`. What happens to C09?
4. Change both C09 unit price and declared total to 5000 and 10000. What is C09's verdict?
5. Change C11 customer ID to `C-SYN-011`. What happens to C11?
6. Change C15 currency to `VND`. What happens to C15?
7. Change only C13 order ID to `O-SYN-013`. Is C14 still a duplicate? Why?
8. If someone accidentally inserts `C-SYN-999` into the synthetic reference fixture, what happens to C11 and the oracle?

### Exercise 4 — Date Boundaries

Given `as_of = 2026-12-10` and `max_age_days = 7`:

1. Is event date `2026-12-03` PASS, STALE, or FUTURE?
2. Event date `2026-12-02`?
3. Event date `2026-12-10`?
4. Event date `2026-12-11`?
5. Why does C12 (`2026-11-30`) FAIL?
6. Which rule does C16 (`2026-12-12`) violate?
7. If tests used `CURRENT_DATE` instead of a fixed `as_of`, what would happen a month later?
8. Suppose an event has an in-bounds `event_date` yet reaches the broker past SLA. Can overall timeliness be declared fully PASS?

### Exercise 5 — Running the Java Generator

1. What is the role of `SplittableRandom(SEED)` in the demo?
2. Is `SplittableRandom` suitable for generating passwords, auth tokens, or cryptographic keys?
3. Why must C04 have `unitPrice = 0` and still PASS?
4. Why does Java compute `declaredTotal` **after** injecting unit-price and quantity mutations?
5. Which rule in `SyntheticQualityFixture.validate` needs visibility over the entire batch before firing?
6. If you change the seed while keeping the fault-injection policy fixed, must the actual finding count change?
7. If rule `DQ-ORDER-UNIQUE` is deleted, which cases trigger oracle mismatches?
8. Why does the Java example not fully test missing/null JSON `quantity` even though it tests null `customerId`?
9. Why verify exact `(case, rule, reason)` rather than printing `findings=11` alone?

### Exercise 6 — Transport Duplicates vs. Business-Key Duplicates

Suppose the source emits 16 logical test events and the broker redelivers C13 twice more (**2 extra receipts**) during an integration run.

1. How many physical receipts and distinct logical testcase events arrive?
2. C13 and C14 share one order ID; what kind of duplication is this?
3. C13 and its two redelivery receipts represent what kind of duplication?
4. After accurate transport deduplication, how many business-key duplicate-affected rows are expected?
5. What breaks if a validator deduplicates by business key **before** checking uniqueness?
6. If an issue ledger uses `reason_code` as its primary key, which findings get lost?
7. If a worker crashes after sink publish and retries, what mechanism prevents creating a second ticket?
8. Can the 18 physical receipts be reported as 18 logical orders?

### Exercise 7 — Test Metrics and Denominators

1. Compute `FixturePositiveCaseShare` and `FixtureNegativeCaseShare`.
2. With 11/11 negative cases caught accurately, compute `NegativeCaseDetection`.
3. If the validator falsely fails C04 while still catching all 11 negative cases accurately, compute `PositiveCaseRejectionRate` across the five positive controls.
4. Under Question 3's flaw, how many cases match the exact oracle assuming no other errors?
5. If neither C13 nor C14 is flagged as duplicate, how many exact oracle matches remain?
6. Why does `count(distinct order_id) = 15` not imply only 15 testcase rows exist?
7. If one case gains three new independent faults, do failed-document count and finding occurrences rise equally?
8. Can the fixture's rule pass rate serve as a production drift baseline? Why?

### Exercise 8 — Privacy-Negative Tests Without Real Data

1. Is `t01@sample.test` (a reserved test domain outside the allowlist) suitable for testing a privacy-domain gate?
2. For a string lacking `@` like `broken-address`, what should the privacy-domain gate and email-format rule each return?
3. A developer puts `consumer@example.com` in a fixture solely to test invalid domains. Should it be switched to `sample.test` with a no-egress guard?
4. Why is regex scanning insufficient to prove zero PII?
5. A dynamic field key named like an internal account code was copied from production while its value was randomized. Does risk remain?
6. If a test runner holds production DB credentials while the generator synthesizes every row, should the privacy/source gate approve the run?
7. What steps are required if a CI artifact accidentally captures an API key?
8. Compare HMAC/tokenization vs. invented sequential IDs regarding linkability back to real people.

### Exercise 9 — CI/CD and Failure Handling

1. Write the test pipeline stages from source review through final promotion gate.
2. When CI sees `validator outcome = FAIL` for C08 and `oracle = MATCH`, does the CI testcase PASS or FAIL?
3. If the reference service times out, should all rows be reported as `UNKNOWN_CUSTOMER_ID`?
4. If behavioral tests pass yet an artifact scan spots a secret, what must the final gate decide?
5. If actual findings total 11 yet one case reports the wrong reason code, should CI pass?
6. When the amount domain rule changes, how should fixture and oracle versions be updated?
7. Why must test jobs avoid publishing into production analytics or ticketing systems?
8. Propose a concise CI summary containing source, privacy, behavior, and fixture counts without raw PII.

### Exercise 10 — Extended Design Scenarios

Suppose you want to expand testing to **synthetic price-catalog accuracy**, nested item schemas, and arrival timeliness:

1. Construct synthetic catalog entry `SKU-SYN-A → 10000 VND` and order line price `11000`. Define the rule and oracle.
2. In nested JSON with an `items` array of two elements, what JSON path identifies a quantity defect on the second item?
3. If parent `items` is a string instead of an array, should you report `/items/1/quantity`?
4. If an order event is redelivered with the exact same version and payload, what happens to the logical issue count?
5. When source calendars feature holidays and source-specific SLAs, can one global `max_age_days` serve all sources?
6. To test distribution drift without real data, specify **two synthetic distributions** with sample sizes, cutoffs, and expected shift detection.
7. If you ultimately need to test a rare defect seen in production, why must you never copy that raw production record into git?
8. List at least ten manifest + release-evidence fields needed to keep fixtures auditable.

## 15. Answers and Worked Solutions

### 15.1. Exercise 1 — Safe Synthetic Sources

1. **No.** Stripping names from 100 production rows never guarantees safety: dates, locations, amounts, and relationships act as quasi-identifiers, alongside linkage, duplicate-record, and provenance risks.
2. Generating IDs, emails, and arithmetic prices strictly from schema without touching real people is **fully invented synthetic-from-scratch**, ideal for behavioral rule testing.
3. Unsalted SHA-256 hashes of real emails remain vulnerable to **dictionary/guessing reversal** over predictable domains and retain cross-dataset linkability. Never label them anonymous.
4. Models trained on real rows can memorize rare outliers, enabling membership or attribute inference; privacy evaluation, governance policies, and training-data authorization are required.
5. A fixed seed gives reproducibility; it **never** anonymizes outputs if production records fed the generator.
6. API tokens and internal endpoints are **security-sensitive**; the privacy/security gate must `BLOCK`/review rather than passing merely because PII is absent.
7. Unsafe under test-isolation rules: synthetic inputs still trigger side effects, log pollution, and external traffic. Use fake transports, stub inboxes, or sandboxes and deny production access.
8. Schema-generated synthetic data **never maps** from real customers. Tokenization/pseudonymization originates from real people and may carry reversible maps or linkability; govern it as re-identifiable data.

### 15.2. Exercise 2 — Golden Dataset

```text
Physical testcase rows:      16
Distinct case IDs:          16
Distinct business order IDs:15
PASS:                       C01..C05 (5)
FAIL:                       C06..C16 (11)
Expected issue occurrences: 11
Distinct reason codes:      10
```

Oracle:

| Case | Expected reason |
|---|---|
| C06 | `MISSING_CUSTOMER_ID` |
| C07 | `INVALID_SYNTHETIC_EMAIL` |
| C08 | `NON_POSITIVE_QUANTITY` |
| C09 | `NEGATIVE_UNIT_PRICE` |
| C10 | `TOTAL_MISMATCH` |
| C11 | `UNKNOWN_CUSTOMER_ID` |
| C12 | `STALE_EVENT` |
| C13 | `DUPLICATE_ORDER_ID` |
| C14 | `DUPLICATE_ORDER_ID` |
| C15 | `INVALID_CURRENCY` |
| C16 | `FUTURE_EVENT` |

C13 and C14 are **two distinct rows sharing a business order ID**; since uniqueness applies batch-wide, **both affected rows** emit findings. One duplicate key group can generate multiple findings.

C09 has `quantity × unit_price = 2 × (−5000) = −10000`, matching `declared_total`, so **arithmetic consistency does not fail**; validity still fails for negative price. C06 `customer_id = NULL` is a **missing value**, not a concrete orphan foreign key; the reference check is skipped by precondition.

\[
\mathrm{NegativeCaseShare}
=\frac{11}{16}=68.75\%.
\]

This ratio reflects **deliberately injected fixture faults**, never live production defect rates.

### 15.3. Exercise 3 — Single-Value Mutations

Independent outcomes:

| Change | Resulting findings | Impact vs. original oracle |
|---|---|---|
| C08 qty 0→1, total still 0 | `TOTAL_MISMATCH`; **no more** `NON_POSITIVE_QUANTITY`. | C08 **MISMATCHES** (wrong reason). |
| C08 qty 0→1, total→5000 | C08 **PASSES**. | Original oracle still expects FAIL ⇒ mismatch. |
| C09 price −5000→5000, total still −10000 | `TOTAL_MISMATCH`; price validity PASSES. | C09 mismatches. |
| C09 price→5000 and total→10000 | C09 **PASSES**. | Original oracle mismatches. |
| C11 customer ID→C-SYN-011 | C11 **PASSES**. | Original oracle mismatches. |
| C15 currency→VND | C15 **PASSES**. | Original oracle mismatches. |
| C13 order ID→O-SYN-013 | Neither C13 nor C14 duplicates anymore. | Both C13 and C14 oracle entries mismatch. |
| Add `C-SYN-999` to reference fixture | C11 stops being orphan, becomes PASS. | C11 mismatches; reference fixture corrupted the test. |

**Whenever inputs change deliberately**, update a **newly versioned/approved testcase and oracle** or restore the original fixture—never delete expected faults to hide regressions. Specifically, changing C08's quantity without adjusting total shifts the fault from **quantity validity** to **arithmetic consistency** rather than creating clean data.

### 15.4. Exercise 4 — Dates and Cutoffs

| Event date | Rule verdict under fixed `as_of` |
|---|---|
| 2026-12-03 | PASS, exact lower boundary. |
| 2026-12-02 | `STALE_EVENT`. |
| 2026-12-10 | PASS, exact `as_of`. |
| 2026-12-11 | `FUTURE_EVENT`. |
| C12 = 2026-11-30 | `STALE_EVENT`. |
| C16 = 2026-12-12 | `FUTURE_EVENT`. |

`CURRENT_DATE` causes **test drift over wall-clock time**: the exact same fixture silently flips from PASS to `STALE_EVENT` weeks later. Valid `event_date` alone **never guarantees** delivery SLA: full timeliness also depends on `event_time`, `ingested_at`, `processed_at`, timezones, source clocks, and contract SLAs.

### 15.5. Exercise 5 — Java

`SplittableRandom(SEED)` generates **reproducible numeric baselines** across identical generator versions; it is **not cryptographically secure** and must never generate passwords, secrets, or auth tokens. C04 sets `unitPrice = 0` to verify the **inclusive positive boundary** `price >= 0`. Java computes `declaredTotal` **after** mutating unit price/quantity so C08/C09 avoid extraneous consistency findings, then alters C10 alone.

Uniqueness must inspect every `order_id` in the batch; row-by-row isolation causes false passes on C13/C14. Changing seeds changes amounts yet preserves **5 PASS / 11 FAIL and 11 expected findings** because generated baselines stay positive and dependent fields stay aligned.

Removing `DQ-ORDER-UNIQUE` drops C13/C14 findings ⇒ **2 oracle mismatches**. Because Java uses primitive `int quantity`, missing/null/wrong-type inputs require raw JSON / schema stages or boxed nullable wrappers with presence flags. Checking `count(findings) = 11` alone misses cases where one finding disappears and an unrelated one fires instead.

### 15.6. Exercise 6 — Two Kinds of Duplication

Two retry deliveries for C13 bring physical receipts to:

\[
16+2=\boxed{18}.
\]

Distinct logical test events remain **16**. C13 and C14 sharing an order ID form a **duplicate business key**. C13 and its two redeliveries are **duplicate transport deliveries** tied to one source event ID/version.

After proper transport deduplication, **two affected business-key rows (C13, C14)** and **one duplicate key group** remain. Business-key deduplication prior to uniqueness enforcement would strip one row and mask the collision. Keying an issue ledger solely on `reason_code` collapses C13 and C14 into one finding, losing an expected finding.

To prevent duplicate tickets after crash/retry, enforce **stable logical issue keys**, consumer idempotency, and unique/transactional inbox/outbox tables. **18 receipts do not equal 18 logical orders**; count business effects only after resolving source identity and retries.

### 15.7. Exercise 7 — Exact Denominators

\[
\mathrm{FixturePositiveCaseShare}
=\frac{5}{16}=31.25\%.
\]

\[
\mathrm{FixtureNegativeCaseShare}
=\frac{11}{16}=68.75\%.
\]

\[
\mathrm{NegativeCaseDetection}
=\frac{11}{11}=100\%.
\]

If C04 fails falsely while all negative cases pass detection:

\[
\mathrm{PositiveCaseRejectionRate}
=\frac{1}{5}=20\%.
\]

With only C04 false-failing, exact oracle agreement is:

\[
\frac{15}{16}=93.75\%.
\]

If C13 and C14 both fail to flag as duplicates while all others match:

\[
\frac{14}{16}=87.50\%.
\]

`COUNT(DISTINCT order_id) = 15` occurs because C13 and C14 share a business key—**not** because a testcase row was lost; row count stays 16. Adding three independent faults to one case changes totals depending on prior status:

- On a previously **positive case**, failed-case count rises by **1**, issue occurrences rise by **3**.
- On an already **FAIL** case, failed-case count stays unchanged (**+0**), issue occurrences rise by **3** (unless replacing an existing fault).

**Never use fixture FAIL rates as production drift baselines**: the 11 faults were **deliberately planted**, not sampled from live customer flows.

### 15.8. Exercise 8 — Privacy-Negative Cases

`t01@sample.test` uses a **reserved testing domain** outside the `example.invalid` allowlist, making it safe and effective for unit-testing `privacy-domain gate = BLOCK` without real network risk. `broken-address` (lacking `@`) passes the domain-allowlist check configured for negative format inputs yet must FAIL the **email-format rule**; passing the domain guard does not mean the address is valid.

`consumer@example.com` is an example domain yet **outside this policy allowlist**; better to use a non-deliverable testing TLD like `sample.test`. Always **deny external egress** rather than attempting live delivery to test addresses.

Regex detects only known patterns—it cannot verify clean source provenance or exclude linkage/outliers. Copying a dynamic field key named like a real account identifier still leaks **key metadata** even if its value is randomized. If a test runner holds production credentials, the privacy/source gate must **BLOCK/REVIEW** under least privilege because excess credentials invite accidental dependency leakage.

When a CI artifact leaks an API key: block publication, restrict access, run incident response, **revoke/rotate credentials**, audit logs/caches/backups, and patch the leaking config/code. HMAC/tokenization relies on secret keys/maps and preserves individual linkability; invented sequential IDs **never derive from real people**, leaving zero reversible linkage.

### 15.9. Exercise 9 — CI/CD and Incident Handling

Recommended sequence:

1. Review schema, generator source, and independent oracle.
2. Statically scan code/config and confirm zero production connectors or sources.
3. Generate fixtures in an isolated sandbox with fixed seed, version, and cutoff.
4. Enforce privacy/source preflight, allowlists, safe sinks, and no-egress controls.
5. Verify case counts, IDs, independent reference fixtures, and artifact digests.
6. Run SQL/Java quality rules and store structured verdicts.
7. Match exact `(case, rule, reason)` including multiset duplicates.
8. Execute regression, metamorphic, boundary, and fault-interaction tests.
9. Privacy-scan CI logs, outputs, and artifacts; enforce TTL retention.
10. Gate promotion on both privacy gate **and** behavioral gate with audit/reviewer sign-off.

C08 producing `FAIL/NON_POSITIVE_QUANTITY` with `oracle = MATCH` yields **CI testcase PASS**. Reference timeout ⇒ mark dependent checks `NOT_EVALUATED` or CI `BLOCKED_BY_ENVIRONMENT`, never misreporting all rows as `UNKNOWN_CUSTOMER_ID`. Artifact leaking a secret ⇒ **BLOCK_PRIVACY** regardless of green DQ assertions.

Matching total 11 with a mismatched reason code still **FAILS exact oracle comparison**. When domain rules change, update `rule_version, fixture_version, oracle_version` through review rather than silently editing expectations. Never route test runs into production metrics/tickets where they distort dashboards or trigger real operational pages.

Minimal safe report (zero raw payloads):

```text
fixture=SYNTHETIC-QUALITY-011/v1
source_provenance=GENERATED_FROM_SCHEMA_ONLY
privacy_gate=PASS_IF_VERIFIED
environment=TEST_ISOLATED
test_cases=16
positive_cases=5
negative_cases=11
expected_findings=11
actual_findings=11
missing_findings=0
unexpected_findings=0
oracle_status=MATCH_IF_VERIFIED
ci_status=PENDING_UNTIL_RUN
```

**Never assert `PASS` before verification tools actually execute.** Values shown here illustrate fixture expectations; live CI reports must reflect actual execution telemetry.

### 15.10. Exercise 10 — Extensions

**Accuracy fixture**:

```text
catalog fixture: SKU-SYN-A -> 10000 VND
order line:      SKU-SYN-A, observed_price=11000 VND
rule:            DQ-PRICE-REFERENCE
expected:        PRICE_REFERENCE_MISMATCH
reference:       catalog-fixture-v1/as_of=2026-12-10
```

Never read live price catalogs or claim synthetic prices match real markets. Inside a nested JSON `items` array, quantity on the second element sits at **`/items/1/quantity`** (0-based indexing). If `items` is a string, report **`/items EXPECTED_ARRAY`** and mark child checks `NOT_EVALUATED_DUE_TO_PARENT` instead of fabricating `/items/1/quantity` errors.

Transport redeliveries sharing identical event ID, version, and payload leave logical issue counts unchanged after deduplication. Calendars and SLAs varying by holiday, source, or partition require **explicit policy versions and timezones**; one global `max_age_days` cannot represent every contract.

Synthetic drift test isolated from negative-rule suites:

| Distribution | Qty=1 | Qty=2 | Qty=3 | Sample n |
|---|---:|---:|---:|---:|
| Baseline A | 70% | 20% | 10% | 2,000 |
| Shifted B | 30% | 40% | 30% | 2,000 |

Pin both seeds and generator versions, alongside sampling tolerances, minimum `n`, and detection thresholds. Never claim a **drift detector is universally verified** merely because synthetic histograms differ; evaluate false positives/negatives under approved statistical methodology. Neither distribution samples real production users.

Never copy a rare production record verbatim into git: even with redacted emails, extreme outliers and unique relationships enable re-identification or business-secret exposure. Build an **invented logically equivalent edge case** (e.g., extreme magnitude, unusual rounding, missing lookup key) allowed under specification.

An auditable fixture manifest captures:

```text
fixture_id, fixture_version
generator_code_version, generator_artifact_digest
seed, prng_version
schema_id, schema_version
rule_set_id, rule_versions
reference_fixture_id, reference_fixture_version
as_of_date, timezone
expected_case_count, expected_issue_multiset
source_provenance_classification
privacy_policy_version, privacy_gate_result
isolated_environment_id, egress_policy
sink_stub_id, log_redaction_policy
run_id, run_timestamp, test_oracle_result
artifact_retention, owner, reviewer
```

Fields holding sensitive operational metadata (environment IDs, source refs, repo links) still require proper ACLs. **Auditability does not mean public accessibility.**

## 16. Checklist for Fault-Injected Synthetic Data with Privacy Protection

### 16.1. Provenance and Data Classification

1. **Zero production copies:** generate exclusively from schemas and synthetic contracts, never by sampling real records.
2. **Verified provenance:** generator source, connectors, fixture versions, and approvals are auditable.
3. **Never confuse pseudonymization with anonymization:** hashes and tokens remain linkable to individuals.
4. **Assess rare-outlier risks:** never lift distinctive values, timestamps, or relationships from real records.
5. **Obvious synthetic markers:** `O-SYN-...`, `C-SYN-...`, emails under `example.invalid`.
6. **Non-deliverable contact targets:** stub SMTP/SMS/payments/fulfillment with zero external egress.
7. **Protect metadata too:** exclude secrets, internal endpoints, and real customer/tenant names from configs and logs.
8. **Scoped access and purpose:** restrict to test namespaces with TTLs, ACLs, and retention enforcement.

### 16.2. Content Correctness and Fault Injection

9. **Clear field/type contracts:** monetary domains, currency, dates, and identity/reference scopes.
10. **Strong positive baselines:** include boundary positives, never negative-only suites.
11. **Intentional fault injection:** know expected failures upfront without accidentally planting side faults.
12. **Independent oracles:** never capture validator outputs as expected truth.
13. **Verify exact reason codes:** assert `(case_id, rule_id, reason_code)`, not boolean pass/fail or totals alone.
14. **Handle unevaluable states properly:** missing dependencies ⇒ `NOT_EVALUATED`, never fabricated FAILs.
15. **Independent reference fixtures:** keep orphan `C-SYN-999` absent; never derive references from input rows.
16. **Match uniqueness to grain:** keep `case_id`, source event ID, and business order ID distinct.
17. **Deduplicate transport before business-key uniqueness:** retries must never hide duplicate orders.
18. **Pin fixed date/clock cutoffs:** avoid `CURRENT_DATE` in reproducible golden tests.
19. **Exact decimal math:** use `numeric`/`BigDecimal` with explicit rounding rules for money.
20. **Version all rules:** review fixtures/oracles and keep history whenever policies evolve.

### 16.3. CI, Privacy Gates, and Operations

21. **Separate privacy gates from behavior gates:** both must pass for promotion.
22. **Revoke production access:** test runners and DB accounts cannot read production or invoke live sinks.
23. **Scan outputs, logs, and artifacts:** minimize debug verbosity and enforce redaction + TTLs.
24. **Never trust scanners blindly:** verify generation provenance and data flows, not just PII regexes.
25. **Lock fixture manifests:** pin generator version, seed, digest, reference version, and rule versions.
26. **Check exact control counts:** 16 cases, 15 business IDs, 5 clean, 11 negative, 11 issue occurrences.
27. **Check exact oracle matches:** fail on missing, extra, or mismatched reasons even when counts match.
28. **Separate test PASS from data PASS:** intentionally failing data makes a CI test PASS.
29. **Never publish fixture failure rates as production KPIs:** negative counts were deliberately planted.
30. **Guard replay and side effects:** idempotency, stable source keys, and test-only outboxes/sinks.
31. **Incident readiness:** suspected PII/secrets ⇒ stop/block, secure evidence, remediate, and re-approve.
32. **Verify boundaries and interactions:** missing/null, negatives, FK orphans, duplicates, dates, cross-field sums.
33. **Distinguish environment/reference outages:** unreachable lookups are not customer data errors.
34. **Respect test scope limits:** small suites verify targeted rules, never all possible edge cases or universal leakage immunity.

### 16.4. Four Self-Check Questions

**Question 1:** There are 16 testcase rows, 15 distinct order IDs, and 11 expected findings. Did the system lose one testcase?

**Answer:** No. C13 and C14 have distinct `case_id` values yet share an `order_id` to test uniqueness. All 16 test cases remain intact.

**Question 2:** C08 has `quantity=0` and the validator emits `NON_POSITIVE_QUANTITY`. Does C08's CI testcase PASS or FAIL?

**Answer:** **CI PASS** when the oracle expects that exact finding. Yet C08's **data-quality outcome is FAIL**.

**Question 3:** A fixture extracted from production hashed all emails yet retained rare locations and timestamps. Can it go straight into git since no real emails appear?

**Answer:** Not by default. Hashing does not guarantee anonymity, and quasi-identifiers/outliers permit re-identification; either run an approved privacy process or replace it with invented synthetic data.

**Question 4:** Two test runs emit 11 findings each, yet Run A flags C10 with `TOTAL_MISMATCH` while Run B flags C10 with `NEGATIVE_UNIT_PRICE`. Do they achieve parity?

**Answer:** No. **Finding-count parity is not oracle parity**; compare exact `(case, rule, reason)` and versions.

### 16.5. Implementation Decision Summary

| Need | Do | Avoid |
|---|---|---|
| Rule unit tests | Invented positive baseline + targeted mutations + oracle. | Sampling live production rows. |
| FK / accuracy tests | Independent reference fixture with version/as-of. | Deriving expected references from input rows. |
| Uniqueness tests | Two logical events sharing business key with distinct case/event IDs. | Deduplicating by business key before running uniqueness. |
| Replay tests | Increase physical receipts while preserving logical IDs and expected findings. | Counting every receipt as a new order. |
| Privacy boundary tests | Reserved domains, zero egress, allowlists, scans, provenance. | Sending fake emails/payments through live services. |
| Drift tests | Two synthetic distributions with pinned size, seed, and shift oracle. | Treating negative-fixture failure rates as baselines. |
| CI promotion | Privacy provenance gate + exact behavioral oracle + artifact review. | Editing oracles for green builds or waiving privacy failures. |

**Key takeaway:** **Fault-injected synthetic data must fail in the right places and remain genuinely synthetic.** In this lesson, 16 invented orders generate **5 positive controls, 11 negative cases, and 11 expected findings** without reading a single real customer or transaction; SQL and Java 17 verify **the right rules, right reasons, and right counts**. Yet a fixture stays safe only when **provenance, environment isolation, network egress, logs, artifacts, retention, and access permissions** are all enforced together. Keep **test correctness** distinct from **privacy safety**, and never treat hashed/masked records or production-trained models as anonymous by default. That discipline lets **DATA_QUALITY** pipelines thoroughly verify completeness, validity, consistency, uniqueness, and timeliness without ever exposing sensitive data.