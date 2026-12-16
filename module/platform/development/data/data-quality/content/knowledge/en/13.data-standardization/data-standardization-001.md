# Designing an Ordered and Verifiable Cleaning Pipeline

## Learning Objectives

After this lesson, you will be able to:

1. Explain why **data cleaning order** affects correctness, reproducibility, and data quality metrics.
2. Design a **cleaning pipeline with an explicit contract**, from immutable source data to standardized tables, quarantine tables, and verification results.
3. Distinguish between **surface normalization**, **parsing**, **validity checks**, **reference mapping**, **identity resolution**, **deduplication**, and **publication**.
4. Preserve raw data, transformation lineage, error reason codes, rule versions, and snapshots to prove that a change is safe.
5. Write **PostgreSQL** examples that handle VND monetary strings, ISO timestamps with offsets, country aliases, and duplicate/conflicting records without letting type casts on invalid data break the entire batch.
6. Implement the equivalent pipeline in **Java 17** with immutable types, strict parsers, and `ACCEPT` / `REJECT` / `HOLD_CONFLICT` / `SKIP_IDENTICAL_REPLAY` dispositions.
7. Build a verification suite including **conservation counts, total amount reconciliation, idempotency checks, DATA_QUALITY dimension checks, stage-by-stage monitoring**, and transformation-order analysis exercises.

## 1. Why "Cleaning Complete" Is Not Enough to Trust Data

In the **DATA_QUALITY** module, data quality is not just about values matching a format. A trustworthy pipeline must control **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, while preserving evidence of which rules the data went through.

Suppose the system receives an order with the following raw fields:

~~~text
order_id_raw = " 00042 "
amount_raw   = "1.250.000"
currency_raw = " vnd "
country_raw  = "Viet Nam"
event_at_raw = "2026-12-09T09:00:00+07:00"
~~~

A cleaning pipeline matching a **specific source contract** can produce:

~~~text
order_id     = "00042"
amount_minor = 1250000
currency     = "VND"
country_code = "VN"
event_at     = 2026-12-09T02:00:00Z
~~~

However, if done in the wrong order or by guessing:

- Casting `" 00042 "` to integer `42` **loses leading zeros**, potentially merging two different entities.
- Running `REPLACE(amount_raw, '.', '')` on **all** strings turns `"12.34"` into `1234` even though the thousands grouping is invalid.
- Replacing an unrecognized country with `"VN"` **makes metrics look clean while hiding errors**.
- Picking the row with the largest `row_id` as the "latest record" can overwrite a valid order with faulty replay data.
- Replacing `event_at_raw` with the ingestion timestamp makes end-to-end latency appear shorter than it actually is.

**A good cleaning pipeline must transform values in a controlled manner and retain the ability to answer:** what was the original value, which rule produced the new value, which events were rejected, why, and what is the impact on the final numbers?

## 2. Cleaning and Quality Control: Not a Single Action

### 2.1. Operation Categories

| Category | Question | Example | Correct Action |
|---|---|---|---|
| **Surface normalization** | Do representations differ while preserving the same meaning? | `" vnd "` → `"VND"` | Perform only when approved by the contract |
| **Parsing** | Can the string be converted to the target type per source grammar? | `"1.250.000"` → `1250000` VND | Validate the pattern before casting |
| **Validity check** | Does the value belong to a valid domain/condition? | SALE amount must be positive | Attach a reason code if violated |
| **Reference mapping** | Does the alias have a governed canonical mapping? | `"Viet Nam"` → `"VN"` | Use an approved, versioned mapping |
| **Cross-field check** | Are the fields semantically aligned and consistent? | SALE has positive amount, right currency | Evaluate after successful parsing |
| **Identity / uniqueness** | Does the same event/entity already exist? | Order `00042` resent with identical content | Verify business key and payload |
| **Reconciliation** | Does the output match expected lists/values? | Raw → accepted + rejects + hold + replay | Reconcile row counts and valid total amount |
| **Publication gate** | Is the output trustworthy enough to serve consumers? | Unresolved conflicting order ID | Block/quarantine based on risk |

**Not every differing value needs to be fixed**, and not every error has a safe replacement value. For IDs, monetary amounts, or sensitive information, an ungrounded "auto-fix" can introduce more severe accuracy defects than the original raw data.

### 2.2. The Six DATA_QUALITY Dimensions in a Cleaning Pipeline

| Dimension | Risk Example | Verification |
|---|---|---|
| **Completeness** | Missing `order_id` or an event failing to reach the target | Required fields, source–target manifest |
| **Validity** | `"12.34"` violates VND monetary grammar; Feb 30 does not exist | Regex, strict calendar checks |
| **Accuracy** | Modifying amounts without source documents; using wrong exchange rates | Reconciliation against authoritative source |
| **Consistency** | Unmapped `"Viet Nam"`; country outside reference catalog | Versioned crosswalk/reference |
| **Uniqueness** | Replay of an already processed record; two different payloads sharing a business key | Comparing keys and normalized payloads |
| **Timeliness** | Records stuck in quarantine past SLA | Error age, event-to-publish latency |

Achieving one dimension must not degrade another. For example, dropping all invalid rows might raise the validity rate in the `clean` table, yet cause **completeness against the expected source to drop**. Results must be reported on both the received set and the source denominator.

## 3. Design Principles Before Writing Code

### 3.1. Raw Data Must Be Traceable and Never Overwritten

Prefer a multi-layered design:

~~~text
RAW (immutable)
   -> STANDARDIZED (representation and type verified)
   -> VALIDATED (passes business rules)
   -> RESOLVED (keys, duplicates, and conflicts handled)
   -> PUBLISHED (eligible to be served)

Every failed step:
   -> QUARANTINE / HOLD
   -> exception record + rule version + source reference
~~~

RAW should retain the **original payload or an immutable reference**, source, observation timestamp, offset/batch, event ID, and a verification hash if needed. Never delete raw data such that a discrepancy can no longer be reproduced later.

### 3.2. Every Rule Has Its Own Contract

At a minimum, specify:

- `rule_id`, `rule_version`, owner, and effective date.
- Dataset/source, grain, keys, schema version.
- Applicability condition (`APPLIES_IF`) and eligible population.
- Input values and **accepted input grammar**.
- Transformation/check logic, output type, NULL policy.
- Error codes, severity, action (`REJECT`/`HOLD`/`WARN`).
- Tolerance limits, currency, timezone, reference catalogs.
- Cutoff/snapshot, publication conditions, and evidence trail.

Illustrative contract example for a VND order source:

~~~yaml
contract_id: ORDER-PORTAL-VN-v1
source_system: PORTAL_VN
grain: one current order per source order_id
business_key: [source_system, order_id]
order_id:
  type: text
  strip_outer_ascii_spaces: true
  preserve_leading_zeros: true
  case_sensitive: true
amount:
  source_type: text
  currency: VND
  grammar: digits with optional dot groups of exactly three
  target_unit: VND integer minor unit
  sign_rule: strictly_positive_for_sale
currency:
  accepted_code_after_ascii_trim_and_upper: VND
country:
  reference: approved_country_alias_map_v1
event_at:
  format: ISO-8601 date-time with explicit +07:00 offset
  strict_calendar: true
deduplication:
  same_business_key_same_normalized_payload: identical_replay
  same_business_key_different_payload: hold_conflict
publication:
  no_failed_rules: true
  no_unresolved_conflicts: true
~~~

**This is an illustrative specification for this lesson**, not an external config file or a universal rule for all sources. The example only considers `SALE` orders with positive amounts. Sources with `REFUND`, different currencies, DST, or different identifiers must have their **own contracts**.

### 3.3. Outcome States Should Be Kept Separate

| Status | Meaning | Handling |
|---|---|---|
| `ACCEPT` | Eligible for publication per snapshot and version | Idempotent publish |
| `REJECT` | Evidenced error; cannot be safely transformed | Quarantine, return details to source |
| `HOLD_CONFLICT` | Same business key but differing normalized payloads | Do not auto-pick a winner |
| `SKIP_IDENTICAL_REPLAY` | Verified replay matching the canonical payload | Do not double-count; keep retry trail |
| `PENDING_REFERENCE` | Reference catalog or authoritative source not ready yet, still within deadline | Re-evaluate with a deadline |
| `UNKNOWN` | Insufficient evidence to evaluate | Do not treat as PASS |
| `NOT_APPLICABLE` | Outside rule scope with an explicit reason | Report separately from the applicable denominator |

Do not use **a single `is_valid` column** to represent the entire record state, because a row can pass parsing yet fail identity resolution. Store both **stage results** and the **final disposition**.

## 4. Correctly Ordered Cleaning Pipeline

~~~mermaid
flowchart LR
    A["1. Ingest immutable RAW"] --> B["2. Verify source, schema, grain"]
    B --> C["3. Contracted surface normalization"]
    C --> D["4. Shape check / strict parse"]
    D --> E["5. Domain check & reference lookup"]
    E --> F["6. Cross-field checks"]
    F --> G["7. Resolve business key, replay/conflict"]
    G --> H["8. Reconcile, measure metrics & verify"]
    H --> I{"Eligible?"}
    I -->|Yes| J["9. Idempotent publish + audit"]
    I -->|No| K["Quarantine / hold / alert"]
~~~

### Step 1 — Ingest Raw Data and Record Evidence

Record `raw_record_id`, `source_system`, schema version, batch/offset, original payload, `ingested_at`, and a reference to the manifest. Do not normalize or alter values at this step.

If the schema cannot be read, still store the original payload and the **schema error**; do not drop rows and report a count of 0.

### Step 2 — Confirm Source, Grain, Schema, and Units

Before transforming, verify:

- Is the source `PORTAL_VN` or another source with different conventions?
- Does one row represent a **current order**, an **order event**, or a **payment attempt**?
- Is `amount_raw` in **integer VND** units or two-decimal-place format?
- Does `event_at_raw` include an offset or is it just a local date-time?
- Does `order_id` distinguish `"00042"` from `"42"`?

Do not use a generic money parser to guess between `"1,234.56"` and `"1.234,56"`. If the locale is unknown, **REJECT/UNKNOWN_SOURCE_CONTRACT** rather than guessing and silently producing wrong amounts.

### Step 3 — Safe Surface Normalization

Perform only committed transformations, for example:

- Strip **leading/trailing ASCII spaces** from `order_id`, `currency`, and country aliases.
- Convert `currency` codes to ASCII uppercase when the contract states case-insensitivity.
- Apply Unicode NFC normalization to **permitted text**; do not apply this arbitrarily to all source IDs.
- Preserve **leading zeros** in `order_id`.
- Do not strip Vietnamese diacritics or hyphens to increase match rates unless governed by policy.

This is a **representation normalization** step, not a step that declares the record factually correct.

### Step 4 — Validate Grammar Before Parsing

Example `amount_raw` for the `PORTAL_VN` source:

~~~text
"1250000"   -> valid
"1.250.000" -> valid
"125.000"   -> valid
"12.34"     -> invalid thousands grouping
"1,250,000" -> violates source convention
"-40.000"   -> invalid for SALE
"NaN"       -> not a monetary amount
~~~

Always **validate the grammar before stripping grouping separators and casting**. Running `REPLACE(amount_raw, '.', '')` across the whole dataset turns `"12.34"` into `"1234"`, creating a plausible-looking but semantically wrong value.

For timestamps, a regex for `YYYY-MM-DDTHH:MM:SS+07:00` still **does not prove that Feb 30 exists**. You must validate the Gregorian calendar, hour/minute/second bounds, and offset; a strict parser or safe date validator is mandatory.

### Step 5 — Domain and Reference Checks

After parsing:

- For SALE orders in this example: `amount_minor > 0`.
- `currency = VND`.
- Country must map through an **approved alias catalog**; do not use fuzzy matching by default.
- Event time must be valid and within the accepted range if required by the contract.
- Do not fill missing amounts with 0: zero is **a business value**, not equivalent to missing.

Reference catalogs must also have a **version, owner, and effective period**. If two aliases are simultaneously active and point to different codes, that is a **reference conflict** to be resolved, not a situation to pick a mapping randomly.

### Step 6 — Cross-Field Checks

Example cross-field rule:

~~~text
IF event_type = SALE
THEN amount_minor > 0
AND currency = VND
AND event_at is valid
AND order_id is present
~~~

In a broader pipeline:

- `REFUND` has its own sign policy.
- `settlement_date` must not be arbitrarily inferred from ingest time.
- The sum of line items must match the order total according to tax/fee rules.
- A payment can only link to a valid order under the contract.

Do not declare `VALID` simply because each individual column parsed cleanly.

### Step 7 — Key Resolution and Duplicates

Once **trustworthy business keys and normalized payloads** are available, match within the same scope:

- **Same key, same normalized payload:** likely an **identical replay**.
- **Same key, different payload:** **conflict** if the target table allows only one record and no versioning rule applies.
- **Different business keys with the same amount/name:** do not automatically treat as duplicates.
- **Different raw IDs with the same business key:** distinct technical raw IDs do not prove two orders are different.

In this example, the dataset is a **current-orders table**; for an event log, the key and dedup logic must instead use `event_id` or an agreed idempotency key.

### Step 8 — Reconciliation and Verification

At a minimum:

\[
N_{\mathrm{raw}}
= N_{\mathrm{accepted}}
+ N_{\mathrm{rejected}}
+ N_{\mathrm{replay}}
+ N_{\mathrm{held}}
\]

This formula holds when each **raw row** has exactly one final disposition. Per-rule failures can **overlap**, because a single row may violate multiple conditions.

Additionally compute:

- Number of published business keys.
- Number of expected source IDs not yet in the target.
- Total output amount **across the publishable set**.
- Unresolved conflict count, error age, parse failure rate, and reference errors.
- Before–after quality per stage by denominator and snapshot.

### Step 9 — Idempotent Publication, Retaining Exceptions

Publish only eligible records along with `rule_version`, `reference_version`, `snapshot_id`, and `published_at`. Retain raw records and dispositions in an access-controlled audit/quarantine store.

Never **DELETE** error records or overwrite the source of truth just to make reports look cleaner.

## 5. Transformation Order Can Change Results

### 5.1. Stripping Grouping Separators Before Shape Validation

Wrong:

~~~text
input    = "12.34"
replace "." -> ""
output   = "1234"   (a plausible-looking value)
~~~

Right:

~~~text
input = "12.34"
check grammar "groups of three digits" -> FAIL_AMOUNT_FORMAT
stop; preserve original and evidence
~~~

### 5.2. Casting Before Verification

If SQL executes `amount_raw::numeric` on an invalid string, **a single bad row can crash the entire query**. Classify and validate in a CTE first and only cast in a thoroughly verified branch, or use safe parsing features appropriate for your database version.

### 5.3. Deduplicating Before Normalization

Two differently formatted payloads:

~~~text
R01: order_id=" 00042 ", amount="1.250.000", currency=" vnd "
R07: order_id="00042",   amount="1250000",   currency="VND"
~~~

Comparing raw strings prior to contracted normalization may treat them as **two orders**. After normalization and semantic verification, they can be recognized as **an identical replay**, preventing double publication.

Conversely, **over-normalization** (stripping leading zeros, removing meaningful characters) can mistakenly merge two distinct real-world entities. Proper ordering **cannot rescue a flawed normalization rule**; a contract is required.

### 5.4. Filling Defaults Before Measuring Missingness

If `country_raw = NULL` and the pipeline immediately fills `"VN"`, required-field completeness metrics will miss the defect. Always **measure missingness on raw**, and only afterwards apply fallbacks if approved by business logic and recorded with `imputed_flag`.

Never count an inferred value as **confirmed by the source**.

### 5.5. Joining Reference Tables Before Confirming Key Uniqueness

If the country alias catalog has two rows for the same `alias_text`, the join will multiply one order into two rows. Thereafter `COUNT(*)` and `SUM(amount)` are both wrong.

Verify **catalog uniqueness/validity before joining**; if a mapping is ambiguous, mark it **UNKNOWN/CONFLICT** rather than picking one row with `LIMIT 1`.

### 5.6. Fixing Errors with Later-Arriving Records

If two raw rows share an `order_id` with different amounts, picking the row with the largest `ingested_at` may accept an **old replay arriving late**. Only select a newer record when there is an **authoritative version/sequence**, a tie-breaking policy, and change evidence.

### 5.7. Summing Amounts After a 1:N Join

Order O01 has three line items. Joining order with items and summing `order.amount` triple-counts the order. In reconciliation, **set the right grain and cardinality** rather than trying to fix it with `SUM(DISTINCT amount)`, because distinct orders can share identical amounts.

## 6. Practice Dataset: Twelve Rows, One Source Contract

The illustrative source `PORTAL_VN` emits **one current order per `(source_system, order_id)` key**. Amounts are integer VND; country is the registration country mapped via an approved catalog; timestamps must follow `YYYY-MM-DDTHH:MM:SS+07:00`. All raw IDs are strictly for traceability.

| raw_id | order_id_raw | amount_raw | currency_raw | country_raw | Issue / Expectation |
|---|---|---|---|---|---|
| R01 | `" 00042 "` | `"1.250.000"` | `" vnd "` | Viet Nam | Valid after normalization |
| R02 | `"00043"` | `"200.000"` | VND | VN | Individually valid, awaiting key check |
| R03 | `"00044"` | `"-40.000"` | VND | Vietnam | Invalid SALE grammar / negative |
| R04 | `"00045"` | `"12.34"` | VND | VN | Invalid thousands grouping |
| R05 | `"00046"` | `"100.000"` | VND | XX | Unapproved country alias |
| R06 | `"00047"` | `"100.000"` | VND | VN | Non-existent date Feb 30 |
| R07 | `"00042"` | `"1250000"` | VND | VN | Normalized replay matching R01 |
| R08 | `"00043"` | `"201.000"` | VND | VN | Same key as R02, different amount |
| R09 | `"00048"` | `"150.000"` | USD | VN | Out-of-contract currency |
| R10 | `"   "` | `"150.000"` | VND | VN | Missing order ID |
| R11 | `"00050"` | `"50.000"` | VND | Việt Nam | Valid; approved alias |
| R12 | `"00051"` | `"300.000"` | VND | VN | Valid |

The corresponding `event_at_raw` timestamps are:

~~~text
R01 2026-12-09T09:00:00+07:00
R02 2026-12-09T09:05:00+07:00
R03 2026-12-09T09:10:00+07:00
R04 2026-12-09T09:15:00+07:00
R05 2026-12-09T09:20:00+07:00
R06 2026-02-30T09:00:00+07:00  <-- non-existent date
R07 2026-12-09T09:00:00+07:00
R08 2026-12-09T09:05:00+07:00
R09 2026-12-09T09:30:00+07:00
R10 2026-12-09T09:35:00+07:00
R11 2026-12-09T09:40:00+07:00
R12 2026-12-09T10:00:00+07:00
~~~

### 6.1. Expected Results

After applying **ordered rules**, the results fall into groups:

| Final Disposition | raw_id | Row Count |
|---|---|---:|
| `ACCEPT` | R01, R11, R12 | **3** |
| `SKIP_IDENTICAL_REPLAY` | R07 | **1** |
| `HOLD_CONFLICT` | R02, R08 | **2** |
| `REJECT` with specific error codes | R03, R04, R05, R06, R09, R10 | **6** |
| **Total** | | **12** |

Total publishable amount in the example:

\[
1.250.000+50.000+300.000
=1.600.000\text{ VND}.
\]

Do not add R02 or R08 to the total while the conflict remains unresolved. R07 is a verified identical-content replay, so it must not be added a second time either.

**Having 3 ACCEPT rows does not mean the pipeline is "100% clean."** Only 3/12 raw rows are publishable; the remaining 9 rows have specific dispositions, among which an identical replay can be an acceptable operational occurrence. Separate risk categories and denominators before labeling quality.

## 7. PostgreSQL: Creating Raw Data and Alias Catalogs

The examples run on PostgreSQL using **temporary tables**, suitable for practice environments. In production systems, raw data should live in an immutable zone with retention and access controls.

~~~sql
CREATE TEMP TABLE dq_raw_orders (
    raw_id TEXT PRIMARY KEY,
    source_system TEXT NOT NULL,
    order_id_raw TEXT,
    amount_raw TEXT,
    currency_raw TEXT,
    country_raw TEXT,
    event_at_raw TEXT
);

CREATE TEMP TABLE dq_country_alias (
    alias_text TEXT PRIMARY KEY,
    canonical_country TEXT NOT NULL
);

INSERT INTO dq_country_alias VALUES
    ('VN', 'VN'),
    ('Viet Nam', 'VN'),
    ('Vietnam', 'VN'),
    ('Việt Nam', 'VN');

INSERT INTO dq_raw_orders VALUES
 ('R01','PORTAL_VN',' 00042 ','1.250.000',' vnd ',
  'Viet Nam','2026-12-09T09:00:00+07:00'),
 ('R02','PORTAL_VN','00043','200.000','VND',
  'VN','2026-12-09T09:05:00+07:00'),
 ('R03','PORTAL_VN','00044','-40.000','VND',
  'Vietnam','2026-12-09T09:10:00+07:00'),
 ('R04','PORTAL_VN','00045','12.34','VND',
  'VN','2026-12-09T09:15:00+07:00'),
 ('R05','PORTAL_VN','00046','100.000','VND',
  'XX','2026-12-09T09:20:00+07:00'),
 ('R06','PORTAL_VN','00047','100.000','VND',
  'VN','2026-02-30T09:00:00+07:00'),
 ('R07','PORTAL_VN','00042','1250000','VND',
  'VN','2026-12-09T09:00:00+07:00'),
 ('R08','PORTAL_VN','00043','201.000','VND',
  'VN','2026-12-09T09:05:00+07:00'),
 ('R09','PORTAL_VN','00048','150.000','USD',
  'VN','2026-12-09T09:30:00+07:00'),
 ('R10','PORTAL_VN','   ','150.000','VND',
  'VN','2026-12-09T09:35:00+07:00'),
 ('R11','PORTAL_VN','00050','50.000','VND',
  'Việt Nam','2026-12-09T09:40:00+07:00'),
 ('R12','PORTAL_VN','00051','300.000','VND',
  'VN','2026-12-09T10:00:00+07:00');
~~~

In this dataset, country aliases are written **exactly as the source is allowed to send them**. The illustrative SQL only runs `BTRIM` on whitespace; if a system sends Unicode strings in NFD form, a Unicode NFC step must be performed per contract at ingestion/standardization and versioned. Do not assume PostgreSQL `UPPER()` is fully equivalent to Unicode casefolding across all locales.

### 7.1. Data Profiling Before Fixing

~~~sql
SELECT
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
        WHERE order_id_raw IS NULL
           OR BTRIM(order_id_raw) = ''
    ) AS raw_missing_order_id,
    COUNT(*) FILTER (
        WHERE amount_raw IS NULL
           OR BTRIM(amount_raw) = ''
    ) AS raw_missing_amount,
    COUNT(*) FILTER (
        WHERE currency_raw IS NULL
           OR BTRIM(currency_raw) = ''
    ) AS raw_missing_currency,
    COUNT(*) FILTER (
        WHERE country_raw IS NULL
           OR BTRIM(country_raw) = ''
    ) AS raw_missing_country,
    COUNT(*) FILTER (
        WHERE event_at_raw IS NULL
           OR BTRIM(event_at_raw) = ''
    ) AS raw_missing_event_time
FROM dq_raw_orders;
~~~

Result: `raw_rows = 12`, `raw_missing_order_id = 1` (R10), other missing counts equal **0**. However, **zero missing amounts** does not mean amounts are valid: R03/R04 still must undergo syntax checks.

Before any reference join, verify that `dq_country_alias` does not have two different active mappings. `PRIMARY KEY(alias_text)` in the example prevents a physical duplicate alias; in a versioned reference table, you must also check for **non-overlapping effective periods**.

## 8. PostgreSQL: Safe Parsing and Ordered Error Classification

### 8.1. Avoid Direct Casting on Untrusted Strings

Example **that must not be run on untrusted raw data**:

~~~sql
-- Wrong order: REPLACE hides "12.34".
SELECT REPLACE(amount_raw, '.', '')::numeric
FROM dq_raw_orders;
~~~

The statement above turns R04 into 1234 and risks failing when strings contain non-numeric characters. Grammar must be verified first, casting only valid values.

### 8.2. Validating the VND Monetary Pattern

In the example, amounts take only two forms:

- Continuous digits: `"1250000"`.
- Standard dot thousands grouping: `"1.250.000"`.

Illustrative PostgreSQL regex:

~~~sql
SELECT raw_id, amount_raw,
       BTRIM(amount_raw) ~
           '^([0-9]{1,3}([.][0-9]{3})+|[0-9]+)$'
           AS amount_shape_ok
FROM dq_raw_orders
ORDER BY raw_id;
~~~

The regex requires **one or more groups of three digits** if dots are present. Hence R04 `"12.34"` is rejected. The regex does not check **positive amount**, product limits, or factual accuracy against receipts; those are separate rules run after parsing.

### 8.3. Calendar Validation Before Timestamp Conversion

The date `2026-02-30` has valid ISO shape but **does not exist**. In PostgreSQL SQL, `::timestamptz` may throw an error on invalid calendar strings. A safe approach for **the example's fixed +07:00 format** is:

1. Check the regular expression for exact character positions.
2. Extract numeric components **only when the shape passes**.
3. Compute the maximum days of the month, including leap years.
4. Check hours 0–23 and minutes/seconds 0–59.
5. Cast only when every condition passes.

The approach below is **not a universal timestamp parser**: it only implements the `PORTAL_VN` source contract with the `+07:00` offset. For multiple timezones and DST, use a strict IANA-zone-aware parser in Java/a dedicated service, or input validation capabilities appropriate for your PostgreSQL version.

### 8.4. Creating the Validated Standardization View

~~~sql
CREATE TEMP VIEW dq_cleaning_evaluated AS
WITH surface AS (
    SELECT
        raw_id,
        source_system,
        NULLIF(BTRIM(order_id_raw), '') AS order_id,
        NULLIF(BTRIM(amount_raw), '') AS amount_text,
        UPPER(NULLIF(BTRIM(currency_raw), '')) AS currency_code,
        NULLIF(BTRIM(country_raw), '') AS country_text,
        NULLIF(BTRIM(event_at_raw), '') AS event_time_text
    FROM dq_raw_orders
),
shape_checks AS (
    SELECT
        s.*,
        COALESCE(
          amount_text ~
            '^([0-9]{1,3}([.][0-9]{3})+|[0-9]+)$',
          FALSE
        ) AS amount_shape_ok,
        COALESCE(
          event_time_text ~
            '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}[+]07:00$',
          FALSE
        ) AS time_shape_ok
    FROM surface AS s
),
parts AS (
    SELECT
        x.*,
        CASE WHEN time_shape_ok
             THEN SUBSTRING(event_time_text, 1, 4)::integer
        END AS yr,
        CASE WHEN time_shape_ok
             THEN SUBSTRING(event_time_text, 6, 2)::integer
        END AS mon,
        CASE WHEN time_shape_ok
             THEN SUBSTRING(event_time_text, 9, 2)::integer
        END AS dy,
        CASE WHEN time_shape_ok
             THEN SUBSTRING(event_time_text, 12, 2)::integer
        END AS hr,
        CASE WHEN time_shape_ok
             THEN SUBSTRING(event_time_text, 15, 2)::integer
        END AS mi,
        CASE WHEN time_shape_ok
             THEN SUBSTRING(event_time_text, 18, 2)::integer
        END AS sec
    FROM shape_checks AS x
),
calendar_days AS (
    SELECT
        p.*,
        CASE
          WHEN mon IN (1,3,5,7,8,10,12) THEN 31
          WHEN mon IN (4,6,9,11) THEN 30
          WHEN mon = 2 THEN
            CASE
              WHEN MOD(yr, 400) = 0
                OR (MOD(yr, 4) = 0 AND MOD(yr, 100) <> 0)
                THEN 29
              ELSE 28
            END
          ELSE 0
        END AS days_in_month
    FROM parts AS p
),
safe_parsed AS (
    SELECT
        d.*,
        CASE WHEN amount_shape_ok
             THEN REPLACE(amount_text, '.', '')::numeric
        END AS amount_minor,
        CASE
          WHEN time_shape_ok
           AND yr BETWEEN 1 AND 9999
           AND mon BETWEEN 1 AND 12
           AND dy BETWEEN 1 AND days_in_month
           AND hr BETWEEN 0 AND 23
           AND mi BETWEEN 0 AND 59
           AND sec BETWEEN 0 AND 59
          THEN event_time_text::timestamptz
        END AS event_at
    FROM calendar_days AS d
)
SELECT
    p.raw_id,
    p.source_system,
    p.order_id,
    p.amount_minor,
    p.currency_code,
    m.canonical_country AS country_code,
    p.event_at,
    CASE
      WHEN p.source_system IS DISTINCT FROM 'PORTAL_VN'
        THEN 'FAIL_UNKNOWN_SOURCE_CONTRACT'
      WHEN p.order_id IS NULL
        THEN 'FAIL_MISSING_ORDER_ID'
      WHEN p.currency_code IS DISTINCT FROM 'VND'
        THEN 'FAIL_CURRENCY'
      WHEN p.amount_text IS NULL
        THEN 'FAIL_MISSING_AMOUNT'
      WHEN NOT p.amount_shape_ok
        THEN 'FAIL_AMOUNT_FORMAT'
      WHEN p.amount_minor <= 0
        THEN 'FAIL_AMOUNT_DOMAIN'
      WHEN p.country_text IS NULL
        THEN 'FAIL_MISSING_COUNTRY'
      WHEN m.canonical_country IS NULL
        THEN 'FAIL_COUNTRY_UNMAPPED'
      WHEN p.event_time_text IS NULL
        THEN 'FAIL_MISSING_EVENT_TIME'
      WHEN p.event_at IS NULL
        THEN 'FAIL_TIMESTAMP'
      ELSE 'READY_FOR_DEDUP'
    END AS stage_result
FROM safe_parsed AS p
LEFT JOIN dq_country_alias AS m
  ON m.alias_text = p.country_text;
~~~

**Why does this query not crash on R06?** The timestamp value is cast inside the `CASE` only after validating shape, month/leap-year/day, and hours. R06 has Feb 30, so the cast branch is skipped; `event_at` is NULL and `stage_result = FAIL_TIMESTAMP`.

Implementation notes:

- The SQL rule only accepts the `+07:00` offset and whole seconds from `00` to `59`; if a source supports fractional seconds, other offsets, or IANA timezones, **extend the contract and parser**.
- `UPPER()` in the example applies to ASCII currency codes. Do not indiscriminately `UPPER` all source IDs.
- `BTRIM` strips default spaces from both ends **without losing leading zeros**.
- `LEFT JOIN` ensures unmapped countries **still produce a row to report the error**.
- `source_system` must be checked against the contract; if a source other than `PORTAL_VN` arrives, reject it or route it to that source's parser rather than treating it as same-locale data.
- The view surfaces **one prioritized reason code**; in production, also store **independent error flags** if you need to know when a row violates multiple rules simultaneously.

### 8.5. Viewing Results and Row Counts per Error Code

~~~sql
SELECT
    raw_id, order_id, amount_minor, currency_code,
    country_code, event_at, stage_result
FROM dq_cleaning_evaluated
ORDER BY raw_id;
~~~

~~~sql
SELECT stage_result, COUNT(*) AS affected_rows
FROM dq_cleaning_evaluated
GROUP BY stage_result
ORDER BY stage_result;
~~~

Expected result: `READY_FOR_DEDUP = 6`; the other six rows have errors:

- R03, R04 → `FAIL_AMOUNT_FORMAT`.
- R05 → `FAIL_COUNTRY_UNMAPPED`.
- R06 → `FAIL_TIMESTAMP`.
- R09 → `FAIL_CURRENCY`.
- R10 → `FAIL_MISSING_ORDER_ID`.

R01, R02, R07, R08, R11, and R12 **have only passed parsing and validation**. They are not yet declared eligible for publication because the business key and payload check still remains.

## 9. PostgreSQL: Deduplicating and Holding Conflicts Instead of Random Selection

### 9.1. Why Deduplicate After Parsing?

R01 and R07 have different raw strings yet share the same:

~~~text
source_system = PORTAL_VN
order_id      = 00042
amount_minor  = 1250000
currency      = VND
country_code  = VN
event_at      = 2026-12-09T02:00:00Z
~~~

These are **two representations of the same normalized payload** under the lesson contract. One copy can be treated as an identical replay; the other serves as the representative published **once**.

R02/R08 share `order_id=00043`, `event_at`, country, and currency, but differ in amount: **200,000 vs. 201,000 VND**. They are a **content conflict**; you must not pick R08 just because it appeared later.

### 9.2. Creating the Decision View After Key Checks

~~~sql
CREATE TEMP VIEW dq_order_disposition AS
WITH valid_rows AS (
    SELECT *
    FROM dq_cleaning_evaluated
    WHERE stage_result = 'READY_FOR_DEDUP'
),
by_business_key AS (
    SELECT
        source_system, order_id,
        COUNT(*) AS copies,
        COUNT(DISTINCT (
            amount_minor, currency_code, country_code, event_at
        )) AS distinct_payload_versions
    FROM valid_rows
    GROUP BY source_system, order_id
),
numbered AS (
    SELECT
        v.*,
        ROW_NUMBER() OVER (
            PARTITION BY source_system, order_id
            ORDER BY raw_id
        ) AS occurrence
    FROM valid_rows AS v
)
SELECT
    n.*,
    g.copies,
    g.distinct_payload_versions,
    CASE
      WHEN g.distinct_payload_versions > 1
        THEN 'HOLD_CONFLICT'
      WHEN n.occurrence > 1
        THEN 'SKIP_IDENTICAL_REPLAY'
      ELSE 'ACCEPT'
    END AS disposition
FROM numbered AS n
JOIN by_business_key AS g
  ON g.source_system = n.source_system
 AND g.order_id = n.order_id;
~~~

**Design note:** `ROW_NUMBER()` is used to pick a representative **only after proving all payloads in the group are equal**. For groups with multiple payload versions, every row receives `HOLD_CONFLICT`, with no automatic "winner."

When reconciling replays across batches, business keys must be checked against the **target table snapshot and processing history**. The example only illustrates intra-batch dedup; it does not automatically prevent an event from being re-ingested in the next batch.

### 9.3. Viewing Dispositions

~~~sql
SELECT
    raw_id, order_id, amount_minor,
    copies, distinct_payload_versions, disposition
FROM dq_order_disposition
ORDER BY raw_id;
~~~

Result:

| raw_id | order_id | amount_minor | disposition |
|---|---|---:|---|
| R01 | 00042 | 1250000 | ACCEPT |
| R02 | 00043 | 200000 | HOLD_CONFLICT |
| R07 | 00042 | 1250000 | SKIP_IDENTICAL_REPLAY |
| R08 | 00043 | 201000 | HOLD_CONFLICT |
| R11 | 00050 | 50000 | ACCEPT |
| R12 | 00051 | 300000 | ACCEPT |

**Do not treat an identical replay as a lost record or a record to delete from raw.** Raw retains both R01 and R07, while the production table holds only one order `00042`.

## 10. PostgreSQL: Verifying Results Before Publication

### 10.1. Conservation Count Across All Raw Rows

Use `LEFT JOIN` from the **raw set** to the evaluation views so rejected rows are never lost.

~~~sql
WITH final_decisions AS (
    SELECT
        r.raw_id,
        CASE
          WHEN e.stage_result <> 'READY_FOR_DEDUP'
            THEN 'REJECT'
          ELSE d.disposition
        END AS final_disposition
    FROM dq_raw_orders AS r
    JOIN dq_cleaning_evaluated AS e
      ON e.raw_id = r.raw_id
    LEFT JOIN dq_order_disposition AS d
      ON d.raw_id = r.raw_id
)
SELECT
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
        WHERE final_disposition = 'ACCEPT'
    ) AS accepted,
    COUNT(*) FILTER (
        WHERE final_disposition = 'REJECT'
    ) AS rejected,
    COUNT(*) FILTER (
        WHERE final_disposition = 'HOLD_CONFLICT'
    ) AS held,
    COUNT(*) FILTER (
        WHERE final_disposition = 'SKIP_IDENTICAL_REPLAY'
    ) AS replay_skipped,
    COUNT(*) FILTER (
        WHERE final_disposition IS NULL
    ) AS unresolved
FROM final_decisions;
~~~

Expected result:

~~~text
raw_rows       = 12
accepted       = 3
rejected       = 6
held           = 2
replay_skipped = 1
unresolved     = 0
~~~

Conservation check:

\[
12=3+6+2+1.
\]

**Limitation:** The query assumes each raw ID has exactly one row in `dq_cleaning_evaluated` and at most one row in `dq_order_disposition`. In production, verify **key uniqueness at each stage** and compare `COUNT(*)` before/after joins so an unexpected many-to-many `JOIN` does not distort the numbers.

### 10.2. Verifying Published Total Amount

~~~sql
SELECT
    COUNT(*) AS published_orders,
    SUM(amount_minor) AS published_amount_vnd
FROM dq_order_disposition
WHERE disposition = 'ACCEPT';
~~~

Result: **3 orders**, total amount **1,600,000 VND**. Amounts are stored as integer VND `NUMERIC`, so addition is exact within DBMS limits; do not convert to `float` before comparing with the source.

**Do not compare 1,600,000 against the sum of all raw amounts** because raw contains parse errors, replays, and conflicts. Segment groups clearly and reconcile against the authoritative source for the **publishable order set**.

### 10.3. Checking Business Keys at the Output

~~~sql
SELECT
    source_system, order_id, COUNT(*) AS copies
FROM dq_order_disposition
WHERE disposition = 'ACCEPT'
GROUP BY source_system, order_id
HAVING COUNT(*) > 1;
~~~

Expected: **zero rows**. If any appear, block publication because deduplication or a join violated grain.

### 10.4. Do Not Use Remaining-Row PASS Rate as a Source-Wide Assessment

Publishing only the accepted table and computing `COUNT(valid)/COUNT(*)` can yield **100%** because all failing rows were excluded. That figure only shows the **target-layer guardrail** is working, not the **quality of the source**.

Dashboards should simultaneously display:

- Raw rows and expected source IDs.
- Row-level dispositions: accepted, reject, replay, hold.
- Accepted unique business keys.
- Error counts by reason code, error age, and source breakdown.
- Amount delta between the accepted set and expected documents/manifests.
- Unpublished record count and SLO breach timestamps.

## 11. Java 17: Implementing the Ordered Cleaning Pipeline

The following Java example uses immutable types (`record`), parses `VND` per the confirmed grammar, and uses `OffsetDateTime` with strict calendar checks. Each row receives the **result of the first failing step**; only `READY_FOR_DEDUP` rows are grouped by key.

### 11.1. Complete Illustrative Code

~~~java
import java.math.BigInteger;
import java.text.Normalizer;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

public final class OrderedCleaningPipeline {
    private static final Pattern VND_AMOUNT = Pattern.compile(
        "(?:[0-9]{1,3}(?:[.][0-9]{3})+|[0-9]+)"
    );
    private static final Pattern VIETNAM_OFFSET_TIME = Pattern.compile(
        "[0-9]{4}-[0-9]{2}-[0-9]{2}T"
            + "[0-9]{2}:[0-9]{2}:[0-9]{2}[+]07:00"
    );
    private static final Map<String, String> COUNTRY_MAP = Map.of(
        "VN", "VN",
        "Viet Nam", "VN",
        "Vietnam", "VN",
        "Việt Nam", "VN"
    );

    record Raw(
        String rawId,
        String sourceSystem,
        String orderIdRaw,
        String amountRaw,
        String currencyRaw,
        String countryRaw,
        String eventAtRaw
    ) {}

    record Clean(
        String sourceSystem,
        String orderId,
        BigInteger amountMinor,
        String currency,
        String countryCode,
        Instant eventAt
    ) {}

    record Key(String sourceSystem, String orderId) {}

    record Parsed(Raw raw, Clean clean, String stageStatus) {}

    record Decision(
        String rawId,
        String disposition,
        String reason
    ) {}

    // Only ASCII space is stripped from the two ends,
    // matching the specified source contract and SQL BTRIM.
    static String trimOuterAsciiSpace(String value) {
        if (value == null) return null;
        int start = 0;
        int end = value.length();
        while (start < end && value.charAt(start) == ' ') {
            start++;
        }
        while (end > start && value.charAt(end - 1) == ' ') {
            end--;
        }
        return value.substring(start, end);
    }

    static String required(String value) {
        String normalized = trimOuterAsciiSpace(value);
        return normalized == null || normalized.isEmpty()
            ? null : normalized;
    }

    static Parsed fail(Raw raw, String code) {
        return new Parsed(raw, null, code);
    }

    static Parsed parse(Raw raw) {
        // 1. Source contract and required business key.
        if (!"PORTAL_VN".equals(raw.sourceSystem())) {
            return fail(raw, "FAIL_UNKNOWN_SOURCE_CONTRACT");
        }
        String orderId = required(raw.orderIdRaw());
        if (orderId == null) {
            return fail(raw, "FAIL_MISSING_ORDER_ID");
        }

        // 2. Currency representation and domain.
        String currency = required(raw.currencyRaw());
        if (currency != null) {
            currency = currency.toUpperCase(Locale.ROOT);
        }
        if (!"VND".equals(currency)) {
            return fail(raw, "FAIL_CURRENCY");
        }

        // 3. Validate amount grammar BEFORE stripping separators.
        String amountText = required(raw.amountRaw());
        if (amountText == null) {
            return fail(raw, "FAIL_MISSING_AMOUNT");
        }
        if (!VND_AMOUNT.matcher(amountText).matches()) {
            return fail(raw, "FAIL_AMOUNT_FORMAT");
        }
        BigInteger amount = new BigInteger(
            amountText.replace(".", "")
        );
        if (amount.signum() <= 0) {
            return fail(raw, "FAIL_AMOUNT_DOMAIN");
        }

        // 4. Normalize only the approved textual field.
        String country = required(raw.countryRaw());
        if (country == null) {
            return fail(raw, "FAIL_MISSING_COUNTRY");
        }
        country = Normalizer.normalize(
            country, Normalizer.Form.NFC
        );
        String countryCode = COUNTRY_MAP.get(country);
        if (countryCode == null) {
            return fail(raw, "FAIL_COUNTRY_UNMAPPED");
        }

        // 5. Strict offset-aware timestamp parsing.
        String timestampText = required(raw.eventAtRaw());
        if (timestampText == null) {
            return fail(raw, "FAIL_MISSING_EVENT_TIME");
        }
        if (!VIETNAM_OFFSET_TIME.matcher(
                timestampText).matches()) {
            return fail(raw, "FAIL_TIMESTAMP");
        }

        final OffsetDateTime eventTime;
        try {
            eventTime = OffsetDateTime.parse(
                timestampText,
                DateTimeFormatter.ISO_OFFSET_DATE_TIME
            );
        } catch (DateTimeParseException ex) {
            return fail(raw, "FAIL_TIMESTAMP");
        }
        if (!eventTime.getOffset().equals(
                ZoneOffset.ofHours(7))) {
            return fail(raw, "FAIL_TIMESTAMP");
        }

        Clean clean = new Clean(
            raw.sourceSystem(),
            orderId,
            amount,
            currency,
            countryCode,
            eventTime.toInstant()
        );
        return new Parsed(raw, clean, "READY_FOR_DEDUP");
    }

    static Map<String, Decision> decide(
        List<Raw> rawRows
    ) {
        Map<String, Decision> result = new LinkedHashMap<>();
        Map<Key, List<Parsed>> groups = new HashMap<>();
        Set<String> rawIdsSeen = new HashSet<>();

        // 6. Parse/validate all rows before identity resolution.
        for (Raw raw : rawRows) {
            if (raw.rawId() == null
                    || !rawIdsSeen.add(raw.rawId())) {
                throw new IllegalArgumentException(
                    "Duplicate raw ID: " + raw.rawId());
            }
            Parsed parsed = parse(raw);
            if (!"READY_FOR_DEDUP".equals(parsed.stageStatus())) {
                result.put(raw.rawId(), new Decision(
                    raw.rawId(), "REJECT", parsed.stageStatus()
                ));
                continue;
            }
            Clean c = parsed.clean();
            Key key = new Key(c.sourceSystem(), c.orderId());
            groups.computeIfAbsent(
                key, ignored -> new ArrayList<>()
            ).add(parsed);
        }

        // 7. Same normalized payload => identical replay.
        // Conflicting payloads => hold ALL records in the group.
        for (List<Parsed> group : groups.values()) {
            group.sort(Comparator.comparing(
                p -> p.raw().rawId()
            ));
            Clean first = group.get(0).clean();
            boolean samePayload = group.stream().allMatch(
                p -> p.clean().equals(first)
            );

            if (!samePayload) {
                for (Parsed p : group) {
                    result.put(p.raw().rawId(), new Decision(
                        p.raw().rawId(),
                        "HOLD_CONFLICT",
                        "CONFLICTING_NORMALIZED_PAYLOAD"
                    ));
                }
            } else {
                for (int i = 0; i < group.size(); i++) {
                    Parsed p = group.get(i);
                    result.put(p.raw().rawId(), new Decision(
                        p.raw().rawId(),
                        i == 0 ? "ACCEPT"
                               : "SKIP_IDENTICAL_REPLAY",
                        i == 0 ? "VALID_UNIQUE_ORDER"
                               : "IDENTICAL_REPLAY"
                    ));
                }
            }
        }

        return result;
    }

    public static void main(String[] args) {
        String base = "2026-12-09T";
        List<Raw> raw = List.of(
            new Raw("R01","PORTAL_VN"," 00042 ",
                "1.250.000"," vnd ","Viet Nam",
                base + "09:00:00+07:00"),
            new Raw("R02","PORTAL_VN","00043",
                "200.000","VND","VN",
                base + "09:05:00+07:00"),
            new Raw("R03","PORTAL_VN","00044",
                "-40.000","VND","Vietnam",
                base + "09:10:00+07:00"),
            new Raw("R04","PORTAL_VN","00045",
                "12.34","VND","VN",
                base + "09:15:00+07:00"),
            new Raw("R05","PORTAL_VN","00046",
                "100.000","VND","XX",
                base + "09:20:00+07:00"),
            new Raw("R06","PORTAL_VN","00047",
                "100.000","VND","VN",
                "2026-02-30T09:00:00+07:00"),
            new Raw("R07","PORTAL_VN","00042",
                "1250000","VND","VN",
                base + "09:00:00+07:00"),
            new Raw("R08","PORTAL_VN","00043",
                "201.000","VND","VN",
                base + "09:05:00+07:00"),
            new Raw("R09","PORTAL_VN","00048",
                "150.000","USD","VN",
                base + "09:30:00+07:00"),
            new Raw("R10","PORTAL_VN","   ",
                "150.000","VND","VN",
                base + "09:35:00+07:00"),
            new Raw("R11","PORTAL_VN","00050",
                "50.000","VND","Việt Nam",
                base + "09:40:00+07:00"),
            new Raw("R12","PORTAL_VN","00051",
                "300.000","VND","VN",
                base + "10:00:00+07:00")
        );

        Map<String, Decision> decided = decide(raw);
        long accepted = 0;
        long rejected = 0;
        long held = 0;
        long replay = 0;
        BigInteger publishedAmount = BigInteger.ZERO;

        for (Raw row : raw) {
            Decision d = decided.get(row.rawId());
            System.out.println(
                row.rawId() + " => "
                    + d.disposition() + " / " + d.reason()
            );
            switch (d.disposition()) {
                case "ACCEPT" -> {
                    accepted++;
                    publishedAmount = publishedAmount.add(
                        parse(row).clean().amountMinor()
                    );
                }
                case "REJECT" -> rejected++;
                case "HOLD_CONFLICT" -> held++;
                case "SKIP_IDENTICAL_REPLAY" -> replay++;
                default -> throw new IllegalStateException(
                    "Unexpected disposition"
                );
            }
        }

        System.out.printf(
            "raw=%d accepted=%d rejected=%d held=%d replay=%d%n",
            raw.size(), accepted, rejected, held, replay
        );
        System.out.println(
            "published_amount_vnd=" + publishedAmount
        );
    }
}
~~~

### 11.2. Expected Output

~~~text
R01 => ACCEPT / VALID_UNIQUE_ORDER
R02 => HOLD_CONFLICT / CONFLICTING_NORMALIZED_PAYLOAD
R03 => REJECT / FAIL_AMOUNT_FORMAT
R04 => REJECT / FAIL_AMOUNT_FORMAT
R05 => REJECT / FAIL_COUNTRY_UNMAPPED
R06 => REJECT / FAIL_TIMESTAMP
R07 => SKIP_IDENTICAL_REPLAY / IDENTICAL_REPLAY
R08 => HOLD_CONFLICT / CONFLICTING_NORMALIZED_PAYLOAD
R09 => REJECT / FAIL_CURRENCY
R10 => REJECT / FAIL_MISSING_ORDER_ID
R11 => ACCEPT / VALID_UNIQUE_ORDER
R12 => ACCEPT / VALID_UNIQUE_ORDER
raw=12 accepted=3 rejected=6 held=2 replay=1
published_amount_vnd=1600000
~~~

### 11.3. Intentional Choices in Java

- Each check validates and returns the **earliest reason code** according to the published order.
- `BigInteger` stores integer monetary amounts rather than using `double` and comparing equality.
- `OffsetDateTime.parse` validates the calendar; `2026-02-30` is rejected rather than silently rolling into March.
- Order IDs are **strings**, preserving `00042` rather than converting to integer 42.
- Country mapping uses an **approved** catalog; unapproved lookalike names are not auto-verified.
- `record Clean` enables typed comparison of normalized payloads (including source, order, currency, country, amount, and instant) instead of arbitrary string concatenation.
- Conflicts **hold all related records** for investigation. Picking the first record happens only after proving **identical normalized payloads** within the evaluation scope.

### 11.4. Production Limitations

- The example assumes **one source**, **one currency**, **one event type SALE**, and **one timestamp format**. Real systems need a dispatcher by source/schema version and distinct contracts.
- `HashMap` holds the entire batch in RAM. Large datasets must be partitioned by **business key**, maintain state/checkpoints, and reconcile against data published in earlier batches.
- The example amount grammar accepts arbitrarily many digits. Production needs **value/length limits**, target type bounds, business thresholds, and protection against oversized payloads.
- `rawId` must be unique within a batch. Different `rawId` values do not guarantee different logical events.
- For IANA timezones with DST, parsing an offset alone is insufficient; you must verify **valid zone/offset at the local time** and handle non-existent/ambiguous hours.
- Unicode NFC is applied to country text, whereas the SQL example assumes aliases arrive pre-normalized from the source. Keep Java, SQL, and mapping specs aligned so two implementations do not diverge.
- The contract uses `ACCEPT` as an **intra-batch** outcome; actual publication still requires **source reconciliation, database constraints, and publication transactions**.

## 12. Proving Determinism, Idempotency, and Reproducibility

### 12.1. Deterministic Transformation

A transformation is deterministic when **the same raw data, rule version, reference version, and semantic environment** yield the same result.

Example:

~~~text
clean(
  raw_record,
  rule_version="v1",
  country_alias_version="2026-12-01",
  source_contract="PORTAL_VN-v1"
) -> same normalized fields and disposition
~~~

Factors that cause unexpected result drift:

- Using current time `now()` as `event_at`.
- Querying a **live-updated** alias table without pinning a version.
- `ROW_NUMBER` without a deterministic ordering.
- Relying on differing server default timezones.
- Picking a "winner" by arrival order without an event version.
- Normalizing based on per-machine default locales.

**Store `rule_version`, `reference_version`, `source_snapshot_id`, and `run_id`** to reproduce anomalies.

### 12.2. Intra-Batch and Cross-Batch Idempotency

Distinguish two levels:

1. **Idempotent transform:** re-running the same input produces the same normalized record and disposition.
2. **Idempotent publish:** re-running the job does not insert a duplicate business order or double-count amounts.

Even if the Java function produces identical output, if the publish step runs:

~~~sql
-- Illustrating a bug in a system lacking a business UNIQUE constraint:
INSERT INTO orders_mart (...)
SELECT ...
FROM cleaned_orders;
~~~

every backfill can inflate record counts. You need a unique constraint on the business key and a controlled `UPSERT`/merge strategy. `ON CONFLICT DO NOTHING` is safe only when the new payload is **truly identical** or policy allows skipping; conflicting payloads must raise **CONFLICTING_PAYLOAD** and reconcile against the authoritative source.

### 12.3. What Must Idempotency Tests Verify?

On a fixed batch:

- Run the pipeline once; record the snapshot and hashes/counts.
- Re-run with the **exact same input and versions**.
- Compare **accepted business keys**, amounts, countries, timestamps, reject counts, and error codes.
- Check the target table: **no increase in order count or total amount**.
- Verify quarantine records do not multiply unboundedly; store `(run_id, raw_id, rule_id)` or an appropriate audit key.
- Test both same-payload replays and different-payload retries to verify **SKIP vs HOLD** behaviors.

Do not rely on a hash alone to "prove" two records represent the same entity if payload serialization is ambiguous or collision risks exist. Store the business identity and versioned normalized record.

## 13. Verifying Data After Every Stage, Not Only at the End

A pipeline should have **assertions** and metrics at each boundary:

| Stage | Technical Checks | Quality Checks |
|---|---|---|
| RAW | No duplicate raw IDs in batch; manifest row count met | Required source/event IDs and raw payload present |
| Surface | Output preserves keys and original values | No leading zeros lost; normalization matches contract |
| Parse | No cast exceptions; rejects malformed shapes | Real calendar dates/times, valid amounts |
| Reference | At most one active mapping per alias | Approved mappings, none missing or ambiguous |
| Cross-field | Values have appropriate types | Constraints between amount/currency/status |
| Dedup | Every key gets one disposition, no row multiplication | Identical replays distinguished from conflicts |
| Publication | Business key UNIQUE enforced; atomic transactions | Order counts, total amounts, and expected source reconciled |
| Quarantine | Reason codes and traceable sources present | No error records dropped; backlog age tracked |

### 13.1. Stage Counts and Row Conservation

At every step, distinguish:

- **Rows entering stage.**
- **Rows passing stage.**
- **Rows failing stage.**
- **Rows pending/unknown stage.**

If a step **neither creates nor multiplies rows by design**, you can assert:

\[
N_{\mathrm{in}}=
N_{\mathrm{pass}}+N_{\mathrm{fail}}+N_{\mathrm{pending}}.
\]

If a step intentionally splits one order into multiple line items, conservation must be expressed in terms of **logical units or source–target mappings**, rather than blindly requiring equal physical row counts.

### 13.2. Per-Rule Failure Counts and Failed Row Counts Are Different Measures

A single raw row can simultaneously have:

- Missing `order_id`.
- Invalid amount.
- Unmapped country.
- Invalid timestamp.

If the system records **all failures**, total `rule_violation_count` can **exceed the number of `REJECT` rows**, since one row can have multiple errors. If the system stores only the **first reason**, the sum of reason codes equals the reject row count, **but omits remaining errors**.

Decide explicitly:

- `first_fail_code`: drives prioritized remediation action.
- `all_rule_failures`: supports profiling and upstream fixes.
- `disposition`: final pipeline decision.

### 13.3. Data Quality SLIs Across the Whole Source and the Evaluated Subset

Let:

- \(R\): number of raw records received.
- \(E\): number of expected source IDs from a finalized manifest.
- \(A\): number of published records.
- \(Q\): number of REJECT records.
- \(H\): number of HOLD records.
- \(D\): number of valid replay records not published.
- \(U\): number of expected IDs not yet appearing in raw/target.

Useful metrics:

\[
\operatorname{RawRequiredKeyRate}
=\frac{\text{raw rows with required key}}{R}.
\]

\[
\operatorname{AcceptedRecordRate}
=\frac{A}{R}
\quad\text{(state explicitly whether replays are in the denominator)}.
\]

\[
\operatorname{PublishedBusinessCoverage}
=\frac{\text{expected business keys published}}
{\text{authoritative expected business keys}}.
\]

Do not equate `AcceptedRecordRate` with `PublishedBusinessCoverage`, because a source may have multiple delivery attempts per order. Nor should A/R be called **accuracy**: passing rules does not prove an amount matches real-world source documents.

### 13.4. Handling Zero Denominators or Missing Manifests

- If `R = 0`: `AcceptedRecordRate` is **undefined**; do not default it to 100%.
- If a source has no manifest when orders are expected: status **UNKNOWN_SOURCE_NOT_READY**.
- If a reference catalog is not yet finalized: do not immediately treat unmapped records as permanent errors; use **PENDING_REFERENCE** during a grace period, then adjudicate after the deadline.
- If a record stays in HOLD past SLA: trigger alerts on **error age** and downstream reporting impact.

## 14. Re-testing After Fixing a Rule or Catalog

### 14.1. Controlled Replay Process

Suppose a new mapping adds alias `"XX"` for a specific country. Do not overwrite `dq_raw_orders.country_raw` with the new code; instead:

1. Record **evidence and approval** for the new alias.
2. Publish `country_alias_version=v2`.
3. Select affected raw IDs (R05 and others across batches) evaluated under the old version.
4. Recompute from the **same raw** with version v2.
5. Compare before/after results: reason codes, accepted counts, amounts, uniqueness, and references.
6. Verify no new business key conflicts arise against already published orders.
7. Update the mart via **transactions/idempotency**, record `correction_run_id`, and notify stakeholders according to impact.

**Do not assume XX is valid or map it to VN on your own.** Update only when backed by a governed reference source.

### 14.2. New Rules Can Raise or Lower PASS Rates

If an old rule allowed `"12.34"` and a new rule blocks it, rejections will rise—this can represent **improved control**, not spontaneous degradation of source quality. When comparing trends, store **`rule_version`** and separate:

- Changes in input quality.
- Changes in evaluation rules.
- Changes in reference catalogs or normalization.
- Changes in cutoffs and late-arriving data ratios.

Do not compare two rates across two versions as if they measured the exact same contract.

### 14.3. "Fixing One Error" Can Expose Another

Suppose after R05 gets a valid mapping, its order ID collides with an order already in the mart. You must re-run **dedup + reconciliation**, rather than just updating the country and publishing immediately.

Any change that enlarges the `READY_FOR_DEDUP` set requires **re-evaluating downstream steps**.

## 15. Monitoring, SLOs, and Exception Handling

### 15.1. Stage-Level and Source-Level Dashboards

| Metric | Scope / Denominator | Meaning |
|---|---|---|
| `raw_received_rows` | Raw batch/window | Total data received |
| `expected_source_events` | Source manifest | Independent expected set |
| `missing_required_key_rows` | Raw rows | Missing keys prior to cleaning |
| `amount_format_fail_count` | Rows subject to amount rule | Grammar/locale violations |
| `timestamp_invalid_count` | Rows subject to time rule | Invalid calendars/offsets |
| `reference_unmapped_count` | Rows requiring mapping | Aliases lacking evidence |
| `cross_field_fail_count` | Parsed rows | Domain/semantic violations |
| `business_conflict_keys` | Business key groups | Single key with conflicting payloads |
| `replay_skipped_rows` | Delivery attempts | Identical resends |
| `accepted_business_keys` | Order grain | Publishable order count |
| `published_amount_vnd` | Accepted VND orders | Total amount of permitted set |
| `quarantine_age_p95` | Unresolved errors | Defect remediation latency |
| `mapping_version`, `rule_version` | Run metadata | Reproducibility |
| `publish_latency_p95` | Published events | Speed of delivery to consumers |
| `overdue_not_published` | Mature source IDs | Prevents hiding missing data under p95 |

**Do not use `raw_id` as a high-cardinality metric label.** Keep raw IDs in protected exception/trace tables, and aggregate metrics by source, tenant, error type, stage, and date.

### 15.2. Sample SLO Policy

An illustrative policy might require:

- **100% of published records** have safely parsed amounts, approved country mappings, valid timestamps, and conflict-free business keys.
- **0 published records** belong to unresolved `HOLD_CONFLICT` groups.
- **At least 99.9% of mature source IDs** reach `ACCEPT` or a contract-valid disposition within the committed window.
- **0 material financial records** have amounts auto-repaired by guesswork.
- Backlog age for `severity=HIGH` errors stays within the owner-approved threshold.

These are **illustrative targets**. Production usage requires defining the denominator by **event ID**, **delivery attempt**, or **business order**, how valid replays are handled, finality deadlines, and severity levels.

### 15.3. When to Block Publication?

Consider hard gates for:

- Unparseable monetary amounts or conflicts across records sharing a business key.
- Out-of-contract currencies or conversions missing authoritative exchange rates.
- Unverified critical IDs or risks of merging distinct entities.
- Too many unverified records leaving reports with insufficient coverage.
- Cleaning logic causing abnormal jumps or drops in record counts or total amounts.
- Inability to identify the rule/reference version used to produce published figures.

For non-critical display defects with an approved degradation plan, some pipelines may `WARN` and still publish. **Policies must be risk-based**, not a uniform reaction across all fields.

### 15.4. Investigation Workflow

1. Identify **source contract, schema version, grain, and cutoff**.
2. Inspect **raw payload and traces**; do not rely solely on cleaned tables as evidence.
3. Locate the **first failing stage** and all associated rule violations.
4. Distinguish **source data errors**, parser bugs, reference defects, identity issues, and measurement errors.
5. Verify against an **independent authoritative source** for critical fields like amounts/identifiers.
6. Choose remediation: request source fix, approve rule/reference update, quarantine, hold, or idempotent replay.
7. Recompute **downstream stages**, verifying conservation, uniqueness, and total amounts.
8. Record before/after versions, affected IDs, owner, and publication/restatement history.
9. Monitor against **recurrence** using alerts and regression tests.

## 16. Common Pitfalls in Designing Cleaning Pipelines

| Mistake | Harm | Right Approach |
|---|---|---|
| Only keeping the clean table, dropping raw | Cannot trace back or re-verify | Store immutable raw and lineage |
| Converting `order_id` to integer | Loses `00042` and risks merging identities | Keep IDs as strings within namespace |
| Stripping thousands separators before regex | `"12.34"` becomes `1234` | Validate grammar before parsing |
| Lenient date parsing | Feb 30 gets "corrected" to another month | Enforce strict calendar checks |
| Using `NOW()` instead of event time | Fake low latency, wrong business period | Keep original event time and offset/zone |
| Defaulting unmapped countries to VN | Hides reference errors and alters real countries | Quarantine or mark pending reference |
| Joining aliases without uniqueness checks | Multiplies rows and total amounts | Versioned registry with overlap checks |
| Deduplicating by technical row ID | Retries generate new IDs and go undetected | Deduplicate by business/event identity |
| Picking latest-arriving payload on conflict | Late replay can overwrite valid record | Use source version or HOLD |
| `DISTINCT *` to eliminate duplicates | Masks root causes and drops info | Compare typed payloads, keep evidence |
| `ON CONFLICT DO NOTHING` everywhere | Ignores unapproved amount changes | Distinguish identical replays vs. conflicts |
| Measuring quality only on accepted table | Shows 100% after dropping failures | Measure raw, manifest, rejects/hold |
| Dropping failed rows from SLO denominator | Hides backlog | Measure on mature expected source IDs |
| Skipping validation for speed | Accuracy/validity degrade | Optimize algorithms, keep hard gates |
| Machine-dependent Unicode/locale normalization | SQL and Java diverge | Contracts, versions, and cross-runtime tests |
| Changing rules without versioning | Cannot explain trends or past reports | Store version/cutoff/snapshot |
| Summing amounts after 1:N joins | Fan-out inflates totals | Aggregate at business grain |
| Auto-fixing all errors without owners | Unapproved distortions | Classify severity/disposition and accountability |

## 17. Practice Exercises with Solutions

### Exercise A — Why Does Order Matter?

A VND source sends:

~~~text
amount_raw = "12.34"
currency_raw = "VND"
~~~

Pipeline A runs `REPLACE('.', '')`, then `CAST`, and checks for positive amount. Pipeline B validates a three-digit thousands-group regex first, then parses.

**Questions:**

1. What value does Pipeline A produce?
2. What outcome does Pipeline B return?
3. Can we assert the true value is 1,234 VND or 12.34 VND?
4. What rule must be added so the source can safely send different formats?

**Answers:**

1. Pipeline A produces **1234** and risks treating it as valid.
2. Pipeline B returns **FAIL_AMOUNT_FORMAT** because `"12.34"` does not match the lesson's VND grammar.
3. **No.** The data is ambiguous; never guess monetary values without documents/contracts.
4. A dispatcher/parser keyed by **source + currency + schema version + approved locale**, with explicit target types/scales, tests, and quarantine when indistinguishable.

### Exercise B — Computing Row Counts After Each Stage

Using the twelve raw rows in Section 6:

- Six rows are rejected at required/format/reference/time steps.
- Six rows reach `READY_FOR_DEDUP`.
- Group `00042` has two identical normalized payloads.
- Group `00043` has two payloads with different amounts.
- Keys `00050` and `00051` are valid singletons.

**Questions:**

1. How many raw rows and how many publishable rows are there?
2. How many rows are REJECT, replay skipped, and hold conflict?
3. Verify the conservation equation.
4. What is the total VND amount of ACCEPT orders?
5. Does the `ACCEPT/raw rows` ratio represent source completeness?

**Answers:**

1. **12 raw, 3 ACCEPT**.
2. **6 REJECT, 1 SKIP_IDENTICAL_REPLAY, 2 HOLD_CONFLICT**.
3. **12 = 3 + 6 + 1 + 2**.
4. **1,600,000 VND**.
5. **No.** Raw contains delivery attempts and replays. Completeness must use expected business/event IDs from an authoritative source; accepted/raw is only a raw-row disposition metric.

### Exercise C — Replay or Conflict?

Records after parsing:

~~~text
A: source=PORTAL_VN, order_id=00042, amount=1250000,
   currency=VND, country=VN, event_at=02:00:00Z
B: source=PORTAL_VN, order_id=00042, amount=1250000,
   currency=VND, country=VN, event_at=02:00:00Z
C: source=PORTAL_VN, order_id=00042, amount=1260000,
   currency=VND, country=VN, event_at=02:00:00Z
~~~

**Question:** If only A and B exist, how should they be handled? If C is added, can A still be published? If an authoritative source version proves C is a valid correction, what must be done?

**Answers:**

- A and B are an **identical replay** based on verified payloads: publish one representative and retain both raw records in history.
- Once C arrives, the business key group has **conflicting payloads**; under the lesson contract, **HOLD the entire group** rather than choosing A or C.
- If the owner and authoritative source confirm C is a **valid newer version**, process according to new-version rules, store the amendment/retraction event, and **reconcile/recompute KPIs** instead of using an unverified "last arrival wins."

### Exercise D — Non-Existent Timestamp

The source sends `2026-02-30T09:00:00+07:00`.

**Questions:**

1. Can an ISO shape regex pass this?
2. Does that date exist?
3. Why is `::timestamptz` before calendar validation risky?
4. Should we replace it with 02/28 or 03/02 so the pipeline doesn't fail?

**Answer:** The shape **may be valid**, but Feb 30 **does not exist**. Direct casting can throw an exception and crash the batch. Do not auto-change it to another date; classify as `FAIL_TIMESTAMP`, preserve raw, request source/document verification, and correct only through an evidenced process.

### Exercise E — Canonicalization Is Not Identity Resolution

Two source IDs `"00042"` and `"42"` are confirmed by the source contract to be **two distinct orders**. A cleaning step converts both to integer 42 and concludes "duplicate."

**Question:** Which step is wrong and what consequences could it cause?

**Answer:** The **ID standardization** step is wrong: stripping leading zeros violated the contract and created a collision. Deduplication then merges two distinct orders, corrupting completeness, accuracy, uniqueness, and total amounts. Keep original IDs as strings, restore the data, and assess downstream impact.

### Exercise F — Differences Between SQL and Java

The illustrative SQL only applies `BTRIM` to country strings, whereas Java applies Unicode NFC to country before catalog lookup.

**Questions:**

1. Can the two implementations produce different results?
2. What must be done to prove equivalence?
3. Should all source IDs be replaced with Unicode-normalized forms?

**Answers:**

1. **Yes**, if the source sends country strings in NFD form that differ from NFC-stored aliases.
2. Specify **Unicode normalization in the contract**, run it before mapping in both implementations or guarantee upstream normalization, and build **golden test vectors** covering NFC/NFD, whitespace, casing, and unapproved aliases.
3. **No.** Source IDs can be character/byte-sensitive; normalize only per field-level contract and version.

### Exercise G — False-Green SLO

In one day, the accepted table has 9,900 records and all pass every rule. However, the source manifest expects 10,000 events, and 100 events are quarantined or have not yet arrived.

**Question:** Can we report `DQ pass = 100%` for the entire source? What metrics are needed?

**Answer:** **No.** 100% describes only the **published subset**, not the whole source. You need at least **coverage 9,900/10,000 = 99%** (assuming one accepted row per expected event and no replays), unpublished count, error causes/ages, timeliness SLO, and reconciliation figures. Never substitute the accepted set for the manifest denominator.

## 18. Pre-Operation Checklist

- [ ] Every source has a confirmed **schema, grain, key, currency/unit, locale, timezone, status, and source contract**.
- [ ] RAW is kept **immutable**, with raw ID, manifest/cutoff, source reference, and proper access controls.
- [ ] Surface normalization is **per-field**, never stripping leading zeros or meaningful ID characters.
- [ ] Parsers check **grammar before casting**; timestamps enforce strict calendar and offset validation.
- [ ] Never auto-fill missing/invalid values with defaults that mask quality issues.
- [ ] Reference mappings have **owner, APPROVED/VERIFIED status, validity period, and version**, with no duplicates/overlaps.
- [ ] **Cross-field rules** run after values have trustworthy types and references.
- [ ] Deduplication uses approved **business/event identity**, not raw row IDs or fuzzy names.
- [ ] Identical replays are separated from **conflicting payloads**, never auto-selecting the latest arrival.
- [ ] `REJECT`/`HOLD`/`PENDING`/`UNKNOWN` carry reason codes and lineage; never silently delete records.
- [ ] **Row conservation** and grain-accurate reconciliation are verified across all stages.
- [ ] Total amounts are computed with **exact types** per currency on the accepted set.
- [ ] Expected source IDs that have not arrived are tracked via **manifest**, never excluded from SLOs.
- [ ] `rule_version`, `reference_version`, `snapshot_id`, `run_id` are reproducible.
- [ ] Pipeline is **deterministic** for fixed inputs and **idempotent** on retries/backfills.
- [ ] Regression/golden tests exist for locales, Unicode, NULLs, leap years, retries, conflicts, join fan-out, and numeric boundaries.
- [ ] SLOs/alerts are segmented by source, stage, error type, and business impact, especially **critical monetary/ID fields**.
- [ ] When fixing a rule, re-run **downstream stages**, rather than just patching the output.
- [ ] Reconcile against **authoritative sources**, monitoring **completeness, validity, accuracy, consistency, uniqueness, and timeliness** together.

## Key Takeaways

- **A cleaning pipeline is an ordered contract**, not an arbitrary collection of `TRIM`, `UPPER`, and `CAST` calls.
- **Preserving raw data, checking shape before parsing, checking domain/reference before identity, and separating replays from conflicts before publication** form the core path to explainable results.
- **A plausible-looking value after transformation is not guaranteed to be true.** Never cast IDs to integers, guess locales/amounts, alter invalid calendar dates, or map countries without evidence.
- Prove **row conservation, proper grain, valid totals, determinism, idempotency, and reproducibility**; the quality of the accepted table cannot substitute for the quality of the whole source.
- PostgreSQL and Java 17 help implement controlled pipelines, but trustworthy data requires **rule owners, authoritative sources, versioning, audits, pipeline monitoring, and coordination across all six DATA_QUALITY dimensions**.
