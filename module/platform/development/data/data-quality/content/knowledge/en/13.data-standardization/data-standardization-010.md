# Handling Missing and Imputed Values in the Cleaning Step

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **missing**, **unknown**, **not applicable**, **redacted**, **invalid**, and **genuinely zero** values.
2. Explain why `NULL`, empty strings, whitespace, `N/A`, `UNKNOWN`, `0`, `-1`, and default dates must not be treated as automatically equivalent.
3. Design **replacement policies per field and source contract**, separating display formatting from business-value inference.
4. Preserve **original raw values**, missingness categories, replacement rules, rule versions, imputation flags, and reconciliation evidence so cleaning remains verifiable.
5. Write **PostgreSQL** queries to profile missing data, validate formats prior to casting, conditionally substitute values, quarantine faulty records, and measure the impact of each substitution.
6. Write **Java 17** code implementing the same policies with safe types, preserving identifiers and exact monetary amounts.
7. Assess imputation effects on **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, and build metrics/SLOs, tests, and exception workflows.

## 1. Why a "Populated" Value Is Not Necessarily Good Data

In the **DATA_QUALITY** module, quality means more than every cell containing a value. If a pipeline blindly fills missing monetary amounts with `0`, records pass `NOT NULL` checks while corrupting total revenue. If it fills every blank customer ID with `UNKNOWN`, thousands of distinct customers collapse into **one fake customer**.

Consider two orders:

~~~text
Order A: order_id="O101", amount_vnd="0"
Order B: order_id="O102", amount_vnd=NULL
~~~

Order A **has a provided monetary value of 0**, which can be valid if the contract allows free orders. Order B **has no amount provided**. They are not semantically equivalent:

- `0` can be **evidence** of a free order.
- `NULL` may mean the source didn't collect it, data hasn't arrived yet, a mapping failed, or access controls redacted it.
- Replacing `NULL` with `0` and deleting the source flag makes it impossible to distinguish "free order" from "order with unverified amount."
- Replacing every `NULL` with `"N/A"` creates only a **non-empty string**, not proof that business rules are satisfied.

**Core message:** good cleaning does not blindly fill every field; it **chooses the action matching the meaning of the absence, confidence level, and business risk**, then measures and records the impact.

### 1.1. All Six DATA_QUALITY Dimensions Are Affected

| Dimension | If Missingness Is Handled Wrong | Required Control |
|---|---|---|
| **Completeness** | 100% post-default metrics mask initial missing rates | Measure raw completeness and source–target coverage |
| **Validity** | `"N/A"` cast into numeric fields or invalid dates | Classify placeholders; parse strictly |
| **Accuracy** | Filling `amount=0` without receipt evidence | Infer only when backed by evidence or contract |
| **Consistency** | One source uses `NULL` as N/A, another as unknown | Semantic mapping per source/schema version |
| **Uniqueness** | Every customer lacking an ID receives `"UNKNOWN"` | Never fill required IDs with a shared dummy key |
| **Timeliness** | Records waiting past SLA for references marked complete | Track pending states and exception age |

A field can become **non-NULL** without raising actual **accuracy or completeness**. Separate **having a displayable value** from **having a source-verified value**.

## 2. Properly Classifying Conditions Commonly Lumped Together as "Missing"

### 2.1. Seven Distinct Conditions

| Condition | Example | What to Understand | Suitable Action |
|---|---|---|---|
| **SQL NULL** | `customer_id IS NULL` | Database has no value in this cell; reason unknown | Check required rules, source, and cause |
| **Empty/blank** | `""`, `"   "` | String treated as missing under contract | Normalize to NULL with audit trail |
| **Sentinel/placeholder** | `"N/A"`, `"UNKNOWN"`, `"-1"` | Special convention defined by source or data entry | Interpret only when confirmed by contract |
| **UNKNOWN** | Unverified country | Value ought to exist yet lacks evidence | PENDING/HOLD; never guess |
| **NOT_APPLICABLE** | `return_reason` on a never-returned order | Attribute has no meaning in this case | Exclude from applicable completeness violations |
| **REDACTED / WITHHELD** | ID masked due to access permissions | Data may exist yet is restricted | Respect permissions; never attempt recovery |
| **INVALID / PARSE_FAILED** | `"12.34"` under dot-thousands grammar | Input string exists yet cannot convert safely | Keep raw, raise error; do not treat as missing |

**Values that must never be auto-classified:**

- `"0"` can be a **valid monetary amount**, a **valid promo code**, or a source-defined sentinel. Always check field name and contract.
- `-1` can be a **valid measurement** (e.g., temperature) yet an "unknown" code in another source.
- `"UNKNOWN"` could be an **official display label** in a system, not necessarily bad data.
- `1970-01-01` or `1900-01-01` are sometimes default dates, yet can also be real dates. Never convert to NULL without confirmation.
- Data **that never reached the pipeline** does not show up as rows with NULLs; only manifest/expected-source reconciliation catches it.

### 2.2. Distinguishing "Absent Field" from "Field Set to NULL"

In JSON or structured events, two payloads differ:

~~~json
{"order_id": "O101"}
{"order_id": "O101", "discount_vnd": null}
~~~

Some sources treat both as "no discount"; others distinguish **field omitted** from **confirmed unknown value**. Pipelines should preserve `field_present` or an equivalent state whenever business logic cares.

For partial updates, an omitted field can mean **keep existing value**, whereas a field present with `NULL` means **clear the value**. Blindly `COALESCE`-ing or merging both cases corrupts updates.

### 2.3. Missing Values vs. Missing Records

- **Field-level missing:** an order row exists yet lacks `customer_id`.
- **Record-level missing:** source expects 1,000 orders yet target receives 980; 20 orders do not appear as rows with NULLs.

You cannot detect 20 dropped orders via `COUNT(*) FILTER (WHERE customer_id IS NULL)`. You need manifests, source keys, or expected ID lists and source–target reconciliation.

## 3. Missing Values Must Not Be Treated Identically Across Fields

### 3.1. Policy by Field Business Role

| Field | What May Substitute? | What to Avoid | Illustrative Action |
|---|---|---|---|
| Mandatory `order_id` | **Never invent dummy IDs** | `UNKNOWN`, random UUID passed off as source order | REJECT/HOLD, query source |
| Mandatory `customer_id` | Resolve only via evidenced crosswalk | Merging all NULLs into one dummy customer | HOLD/REJECT |
| Mandatory `gross_amount_vnd` | Never infer 0 when missing | Fabricating revenue via defaults | REJECT/HOLD |
| `discount_vnd` | 0 **only if source defines NULL = no discount** | Applying same default across all sources | Versioned, flagged default |
| Optional `channel_code` | Display label "CHƯA XÁC ĐỊNH" | Overwriting NULL with WEB/POS when unknown | Keep fact NULL, display fallback |
| Optional `promo_code` | NULL when contract defines blank/N/A = no promo | Treating valid code `"0"` as missing | Keep string `"0"` |
| Registered `country_code` | Versioned mapping from approved aliases | Guessing country from IP/preference | UNKNOWN/HOLD |
| Mandatory `event_at` | Never replace with `NOW()` when true event time is needed | Corrupting latency/snapshots | REJECT/HOLD; keep ingest time separate |

**Policies must bind to `source_system`, `schema_version`, and applicability conditions.** One source uses NULL discount for "no discount"; another uses NULL for "discount not yet calculated." Two sources cannot share a 0 default when semantics differ.

### 3.2. Fields That Should Rarely Be Guessed

Exercise extreme caution with:

- **Customer IDs, account numbers, document IDs, and foreign keys**.
- **Monetary amounts, taxes, exchange rates, balances, and payment obligations**.
- **Event occurrence timestamps** or legally binding milestones.
- **Approval states, permissions, and certifications**.
- Sensitive attributes and fields driving decisions about individuals.

For these fields, substituting means, modes, or `UNKNOWN` just to satisfy a schema is usually **inappropriate**. If temporary estimates are required, clearly separate **estimate/provisional** from **verified** and review risk policies.

### 3.3. Display Fields Can Be More Flexible Than Fact Fields

An application may render:

~~~text
channel_code          = NULL
channel_display       = "CHƯA XÁC ĐỊNH"
channel_display_filled= true
~~~

That is a **presentation-layer fallback**, not proof that the real channel has code `"CHƯA XÁC ĐỊNH"`. Never use this label as a join key, authoritative business grouping, or channel-KPI source without an explicit policy.

## 4. Proper Cleaning and Replacement Order

A recommended pipeline:

~~~mermaid
flowchart LR
    A["Immutable RAW + source/manifest"] --> B["Profile & classify missingness per contract"]
    B --> C["Surface normalize, preserving raw values"]
    C --> D["Validate shape, then parse strictly"]
    D --> E["Check required/domain/cross-field rules"]
    E --> F{"Approved replacement rule?"}
    F -->|Yes| G["Conditional replacement + provenance"]
    F -->|No| H["REJECT / HOLD / UNKNOWN"]
    G --> I["Re-evaluate downstream rules"]
    I --> J["Reconcile, check uniqueness & publish"]
    H --> K["Quarantine + SLA remediation + audit"]
~~~

### Step 1 — Keep Raw and Measure Missingness Before Filling

Record `raw_record_id`, `source_system`, `ingested_at`, `schema_version`, original payload or immutable reference, and `source_snapshot_id`. Count NULLs, blanks, and sentinels **before** any `COALESCE`.

If records never arrived, raw rows alone are insufficient: reconcile `expected_event_id` via manifest.

### Step 2 — Per-Field Surface Normalization

Alter only contract-approved representations:

- `"  O101  "` → `"O101"` if leading/trailing ASCII spaces carry no meaning.
- `" web "` → `"WEB"` if channels are case-insensitive.
- `""`, `"   "` → NULL if empty strings count as unprovided.
- `" N/A "` → **specific state** if explicitly defined for that field/source.

**Never strip leading zeros** from IDs, decimal separators, thousands separators, or all Unicode accents simply to boost parse rates.

### Step 3 — Validate Format and Parse Before Substituting

A monetary string `"12.34"` failing thousands grouping `"12.345"` must receive `INVALID_FORMAT`, rather than being treated as NULL and filled with an average.

For timestamps, `2026-02-30` fails calendar validity despite matching ISO shape; never replace it with today's date. Separate **missing input** from **invalid input** so remediation workflows do not mix them up.

### Step 4 — Verify Which Replacements the Contract Permits

Base decisions on:

1. Field type, source, entity, and business state.
2. Missingness category and evidenced cause.
3. Whether the replacement value is **deterministically implied by the contract** or merely an estimate.
4. Whether replacement affects **total money, keys, FKs, timestamps, or permissions**.
5. Whether owner sign-off or a pre-publish hard gate is required.

When lacking evidence, keep `UNKNOWN` or `HOLD` instead of guessing.

### Step 5 — Flag and Record Provenance

A replaced value should store at minimum:

~~~text
field_name: discount_vnd
original_raw_value: NULL
clean_value: 0
missing_kind: SOURCE_NULL
replacement_method: CONTRACT_DEFAULT
replacement_rule_id: DQ-DISCOUNT-DEFAULT-01
rule_version: v1
source_contract: PORTAL_VN-v1
is_replaced: true
confidence: CONTRACT_CONFIRMED
observed_at: 2026-12-10T02:00:00Z
~~~

For UI display fallbacks:

~~~text
field_name: channel_code
clean_value: NULL
display_value: CHƯA XÁC ĐỊNH
display_fallback_applied: true
replacement_method: PRESENTATION_ONLY
~~~

Store the **necessary level of detail** under access controls and retention policies; never dump sensitive data into public logs.

### Step 6 — Re-check After Substitution

A row receiving a default value can impact:

- `gross - discount`, totals, and reports.
- Consistency between status and other fields.
- Join keys, uniqueness, or parent–child relationships.
- Domain rules, SLO thresholds, and timestamps.
- PASS/UNKNOWN classifications on downstream rules.

Never mark an entire row `PASS` immediately after `COALESCE` finishes. **Re-run related rules on the resulting value** while retaining the original source status.

## 5. Replacement Values Have Different Trust Levels

### 5.1. Contractual Default — Value Defined by the Source

Suppose `PORTAL_VN` specifies:

> On `SALE` orders, absent or NULL `discount_vnd` means **no discount**, equivalent to 0 VND.

Within this contract, you may set `discount_vnd = 0` with `discount_defaulted=true`. **Never generalize** to another payment system that uses NULL to mean "discount calculation pending."

### 5.2. Mapping from an Approved Catalog or Authoritative Source

For instance, `country_raw = "Viet Nam"` → `country_code = "VN"` via an approved catalog. This is **reference standardization**, not guessing by similar spelling.

Conditions:

- An alias has no conflicting active mappings.
- Owner, version, and `valid_from/valid_to` exist if applicable.
- Never replace `"XX"` with VN merely because most records are Vietnamese.

### 5.3. Inherited Values via Evidenced Relationships

Suppose an order line item lacks `currency`, yet the contract states **every line item always shares the verified order header's currency**. Inheriting from the header is valid when:

- Item→header FK matches true identity.
- Header holds a verified currency.
- Source confirms line items cannot use a separate currency.
- Effective windows and versions align.

If items can settle in multiple currencies, inheritance is **unsafe**.

### 5.4. Statistical Imputation — Estimated Values

Replacing missing age with a median or model prediction is **statistical estimation**, not an authoritative source value. Useful for analytical modeling under policy, it requires:

- Proper train/validation splits preventing **data leakage**.
- Analysis of missingness rates and non-random missingness risk.
- Imputed flags, model versions, sample cohorts, and error bounds.
- Testing impacts on distributions, subgroups, and downstream decisions.
- Never injecting estimates into financial/legal records as factual truth.

**Imputation does not magically restore "missing reality."** Often the soundest policy is keeping NULL and computing aggregates over eligible records alongside coverage metrics.

### 5.5. Display Fallback — Presentation Tier Only

For example, displaying "CHƯA XÁC ĐỊNH" when channel code is unknown. Substitution happens **at the presentation layer**, keeping the fact column NULL. This is typically far safer than assigning `WEB` or `POS` arbitrarily.

## 6. Sample Dataset: 12 Orders from One Source

Suppose `PORTAL_VN` emits a table with **one row per current `SALE` order**. We evaluate a batch with no duplicate business keys; production still requires cross-batch uniqueness checks.

Illustrative contract:

- `order_id` and `customer_id`: **required**, strings; never fabricate IDs.
- `gross_vnd_raw`: required; integer VND formatted as `"250000"` or dot thousands `"250.000"`; **0 is valid** for free orders.
- `discount_vnd_raw`: source defines **NULL/blank = no discount**, i.e., 0 VND; non-null values must be non-negative integers **not exceeding gross**.
- `channel_raw`: optional; `NULL`, blank, and `"N/A"` mean **channel not provided**. Only `WEB`, `APP`, `POS` are recognized; missing channels display "CHƯA XÁC ĐỊNH" while `channel_code` stays NULL.
- `promo_raw`: optional; blank and `"N/A"` mean **no promo code**; `"0"` is a **valid string code**, never treated as numeric zero or missing.
- Outer ASCII spaces may be stripped per contract; never strip leading zeros or alter customer IDs.

### 6.1. Input Data

| raw_id | order_id | customer_id | gross_vnd_raw | discount_vnd_raw | channel_raw | promo_raw |
|---|---|---|---|---|---|---|
| R01 | `" O101 "` | C01 | `"100000"` | `"0"` | `" WEB "` | NULL |
| R02 | O102 | C02 | `"250.000"` | NULL | APP | `" N/A "` |
| R03 | O103 | NULL | `"50000"` | `"0"` | WEB | NULL |
| R04 | `"   "` | C04 | `"40000"` | NULL | WEB | NULL |
| R05 | O105 | C05 | NULL | `"0"` | WEB | NULL |
| R06 | O106 | C06 | `"12.34"` | `"0"` | WEB | NULL |
| R07 | O107 | C07 | `"0"` | `"0"` | `""` | NULL |
| R08 | O108 | C08 | `"80000"` | `"-1000"` | POS | NULL |
| R09 | O109 | C09 | `"90000"` | `"100000"` | WEB | NULL |
| R10 | O110 | C10 | `"120000"` | `"10000"` | `" N/A "` | SPRING |
| R11 | O111 | C11 | `"300000"` | NULL | POS | `"   "` |
| R12 | O112 | C12 | `"200000"` | `"10000"` | WEB | `"0"` |

Here `raw_id` is the **technical row receipt ID**, not the business order ID. `promo_raw` in R12 contains `"0"`; there is no basis to treat it as missing because the contract confirms it is a valid code.

### 6.2. Expected Classification Before Writing SQL

| raw_id | Outcome | Reason or Handling |
|---|---|---|
| R01 | **ACCEPT** | Trim order ID and channel; source-provided discount 0 |
| R02 | **ACCEPT** | Gross 250,000 VND; discount NULL → 0 per contract; promo N/A → no code |
| R03 | **REJECT_MISSING_CUSTOMER_ID** | Never assign dummy customer |
| R04 | **REJECT_MISSING_ORDER_ID** | Blank string is missing mandatory key |
| R05 | **REJECT_MISSING_GROSS** | Never default gross to 0 |
| R06 | **REJECT_GROSS_FORMAT** | `12.34` fails thousands grouping |
| R07 | **ACCEPT** | Genuine gross 0; missing channel gets display fallback only |
| R08 | **REJECT_DISCOUNT_FORMAT** | Negative sign violates source grammar |
| R09 | **REJECT_DISCOUNT_GT_GROSS** | Discount exceeds gross |
| R10 | **ACCEPT** | Channel N/A → code NULL, display fallback |
| R11 | **ACCEPT** | Discount NULL → 0; blank promo → no code |
| R12 | **ACCEPT** | Preserve promo code `"0"` as valid string |

There are **6 ACCEPT and 6 REJECT**. Among the six accepted rows:

- **2** fill `discount=0` per contract (**R02, R11**).
- **2** use fallback channel labels (**R07, R10**).
- **1** has `gross=0` **genuinely supplied by the source** (**R07**).
- **1** has valid `promo_code="0"` (**R12**).

### 6.3. Monetary Reconciliation on the Publishable Subset

| raw_id | Gross VND | Discount VND | Net VND |
|---|---:|---:|---:|
| R01 | 100,000 | 0 | 100,000 |
| R02 | 250,000 | 0 (per contract) | 250,000 |
| R07 | 0 | 0 | 0 |
| R10 | 120,000 | 10,000 | 110,000 |
| R11 | 300,000 | 0 (per contract) | 300,000 |
| R12 | 200,000 | 10,000 | 190,000 |
| **Total** | **970,000** | **20,000** | **950,000** |

Exclude R03–R06 and R08–R09 from published totals. **Never claim 950,000 VND is the "real-world true total" merely because arithmetic adds up**: revenue accuracy still requires reconciliation against receipts and authoritative sources.

## 7. PostgreSQL: Creating Raw Tables and Profiling Missingness

Examples use **PostgreSQL** temporary tables. Rows intentionally retain NULLs, blanks, sentinels, and bad inputs for testing. Table names belong strictly to this exercise; do not write external config files.

### 7.1. Populating Data

~~~sql
CREATE TEMP TABLE dq_missing_raw_orders (
    raw_id TEXT PRIMARY KEY,
    order_id_raw TEXT,
    customer_id_raw TEXT,
    gross_vnd_raw TEXT,
    discount_vnd_raw TEXT,
    channel_raw TEXT,
    promo_raw TEXT
);

INSERT INTO dq_missing_raw_orders VALUES
 ('R01',' O101 ','C01','100000','0',' WEB ',NULL),
 ('R02','O102','C02','250.000',NULL,'APP',' N/A '),
 ('R03','O103',NULL,'50000','0','WEB',NULL),
 ('R04','   ','C04','40000',NULL,'WEB',NULL),
 ('R05','O105','C05',NULL,'0','WEB',NULL),
 ('R06','O106','C06','12.34','0','WEB',NULL),
 ('R07','O107','C07','0','0','',NULL),
 ('R08','O108','C08','80000','-1000','POS',NULL),
 ('R09','O109','C09','90000','100000','WEB',NULL),
 ('R10','O110','C10','120000','10000',' N/A ','SPRING'),
 ('R11','O111','C11','300000',NULL,'POS','   '),
 ('R12','O112','C12','200000','10000','WEB','0');
~~~

### 7.2. Measuring Missingness on RAW Prior to Any Replacement

~~~sql
SELECT
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
        WHERE order_id_raw IS NULL
           OR BTRIM(order_id_raw) = ''
    ) AS missing_order_id_rows,
    COUNT(*) FILTER (
        WHERE customer_id_raw IS NULL
           OR BTRIM(customer_id_raw) = ''
    ) AS missing_customer_id_rows,
    COUNT(*) FILTER (
        WHERE gross_vnd_raw IS NULL
           OR BTRIM(gross_vnd_raw) = ''
    ) AS missing_gross_rows,
    COUNT(*) FILTER (
        WHERE discount_vnd_raw IS NULL
           OR BTRIM(discount_vnd_raw) = ''
    ) AS missing_discount_rows,
    COUNT(*) FILTER (
        WHERE channel_raw IS NULL
           OR BTRIM(channel_raw) = ''
           OR UPPER(BTRIM(channel_raw)) = 'N/A'
    ) AS unspecified_channel_rows,
    COUNT(*) FILTER (
        WHERE promo_raw IS NULL
           OR BTRIM(promo_raw) = ''
           OR UPPER(BTRIM(promo_raw)) = 'N/A'
    ) AS no_promo_code_rows
FROM dq_missing_raw_orders;
~~~

Result:

~~~text
raw_rows                = 12
missing_order_id_rows   = 1
missing_customer_id_rows= 1
missing_gross_rows      = 1
missing_discount_rows   = 3
unspecified_channel_rows= 2
no_promo_code_rows      = 10
~~~

Three rows lack discount **on RAW**: R02, R04, and R11. Yet R04 **is rejected for missing order ID**, leaving **two** contract-defaulted discount values **in the ACCEPT set**. That illustrates why **denominators and measurement scopes** must be explicit.

Likewise, `no_promo_code_rows=10` does not mean "10 missing errors": the contract specifies no promo code is a **valid optional state**, not a mandatory requirement on every order.

### 7.3. Profiling by Source and Segment

Production raw tables should include `source_system`, `tenant_id`, `schema_version`, `ingested_at`, `event_at`, and `snapshot_id`. When segmenting, never compare NULL rates across sources having **different missingness definitions** without factoring in each source's contract.

**Never blindly use `COUNT(non_null_column)` as the total denominator.** `COUNT(column)` skips NULLs yet still counts empty strings and sentinels. `COUNT(*)` always counts rows.

## 8. PostgreSQL: Safe Normalization, Parsing, and Conditional Replacement

### 8.1. Example VND Monetary Grammar

The contract accepts:

~~~text
"0"       -> 0
"100000"  -> 100000
"250.000" -> 250000
"12.34"   -> INVALID
"-1000"   -> INVALID
"100,50"  -> INVALID
~~~

Validate regex before removing thousands separators:

~~~sql
SELECT
    raw_id,
    gross_vnd_raw,
    COALESCE(
        BTRIM(gross_vnd_raw) ~
          '^([0-9]{1,3}([.][0-9]{3})+|[0-9]+)$',
        FALSE
    ) AS gross_shape_ok
FROM dq_missing_raw_orders
ORDER BY raw_id;
~~~

**Never** run `REPLACE(gross_vnd_raw,'.','')::numeric` across raw inputs hoping everything converts. `12.34` would become 1234 despite violating source formatting.

### 8.2. Creating the Cleaning View with Traceability Flags

~~~sql
CREATE TEMP VIEW dq_missing_clean_evaluated AS
WITH surface AS (
    SELECT
        r.raw_id,
        NULLIF(BTRIM(r.order_id_raw), '') AS order_id,
        NULLIF(BTRIM(r.customer_id_raw), '') AS customer_id,
        NULLIF(BTRIM(r.gross_vnd_raw), '') AS gross_text,
        NULLIF(BTRIM(r.discount_vnd_raw), '') AS discount_text,
        CASE
          WHEN r.channel_raw IS NULL
            OR BTRIM(r.channel_raw) = ''
            OR UPPER(BTRIM(r.channel_raw)) = 'N/A'
            THEN NULL
          ELSE UPPER(BTRIM(r.channel_raw))
        END AS channel_code,
        CASE
          WHEN r.promo_raw IS NULL
            OR BTRIM(r.promo_raw) = ''
            OR UPPER(BTRIM(r.promo_raw)) = 'N/A'
            THEN NULL
          ELSE BTRIM(r.promo_raw)
        END AS promo_code
    FROM dq_missing_raw_orders AS r
),
shape AS (
    SELECT
        s.*,
        COALESCE(
          gross_text ~
            '^([0-9]{1,3}([.][0-9]{3})+|[0-9]+)$',
          FALSE
        ) AS gross_shape_ok,
        COALESCE(
          discount_text ~
            '^([0-9]{1,3}([.][0-9]{3})+|[0-9]+)$',
          FALSE
        ) AS discount_shape_ok
    FROM surface AS s
),
typed AS (
    SELECT
        x.*,
        CASE
          WHEN gross_shape_ok
            THEN REPLACE(gross_text, '.', '')::numeric
        END AS gross_vnd,
        CASE
          WHEN discount_text IS NULL
            THEN 0::numeric
          WHEN discount_shape_ok
            THEN REPLACE(discount_text, '.', '')::numeric
        END AS discount_vnd,
        (discount_text IS NULL)
            AS discount_defaulted_from_contract
    FROM shape AS x
),
decided AS (
    SELECT
        t.*,
        CASE
          WHEN order_id IS NULL
            THEN 'REJECT_MISSING_ORDER_ID'
          WHEN customer_id IS NULL
            THEN 'REJECT_MISSING_CUSTOMER_ID'
          WHEN gross_text IS NULL
            THEN 'REJECT_MISSING_GROSS'
          WHEN NOT gross_shape_ok
            THEN 'REJECT_GROSS_FORMAT'
          WHEN discount_text IS NOT NULL
            AND NOT discount_shape_ok
            THEN 'REJECT_DISCOUNT_FORMAT'
          WHEN gross_vnd < 0
            THEN 'REJECT_GROSS_DOMAIN'
          WHEN discount_vnd > gross_vnd
            THEN 'REJECT_DISCOUNT_GT_GROSS'
          WHEN channel_code IS NOT NULL
           AND channel_code NOT IN ('WEB', 'APP', 'POS')
            THEN 'REJECT_CHANNEL_VALUE'
          ELSE 'ACCEPT'
        END AS disposition
    FROM typed AS t
)
SELECT
    raw_id,
    order_id,
    customer_id,
    gross_vnd,
    discount_vnd,
    CASE
      WHEN disposition = 'ACCEPT'
        THEN gross_vnd - discount_vnd
    END AS net_vnd,
    channel_code,
    COALESCE(
        channel_code, 'CHƯA_XÁC_ĐỊNH'
    ) AS channel_display,
    (channel_code IS NULL)
        AS channel_display_fallback,
    discount_defaulted_from_contract,
    promo_code,
    disposition
FROM decided;
~~~

**Why is this SQL safer than `COALESCE(raw_amount,0)`?**

- `gross_text` is mandatory: missing gross produces **REJECT**, never auto-filling 0.
- `discount_text` defaults to 0 **solely because this source's contract states NULL/blank means no discount**.
- Regex validates format before `REPLACE(...)::numeric`, preventing `12.34` from becoming a valid amount.
- `channel_code` stays NULL when missing; `channel_display` is strictly a fallback label.
- `promo_code="0"` stays the string `"0"`, never converted to NULL.
- Every row preserves `raw_id`, disposition, and `discount_defaulted_from_contract` for raw reconciliation.

**Limitation note:** this parser targets **one source and one integer VND grammar**. Production needs amount caps, string-length bounds, source/currency checks, proper types, concurrency handling, contract versions, and raw references. `numeric` avoids binary floating-point rounding like `double`, yet `numeric` alone does not prove real-world monetary accuracy.

### 8.3. Viewing Results

~~~sql
SELECT
    raw_id, order_id, customer_id,
    gross_vnd, discount_vnd, net_vnd,
    channel_code, channel_display,
    channel_display_fallback,
    discount_defaulted_from_contract,
    promo_code, disposition
FROM dq_missing_clean_evaluated
ORDER BY raw_id;
~~~

Main results:

~~~text
R01 ACCEPT
R02 ACCEPT, discount_defaulted_from_contract=true
R03 REJECT_MISSING_CUSTOMER_ID
R04 REJECT_MISSING_ORDER_ID
R05 REJECT_MISSING_GROSS
R06 REJECT_GROSS_FORMAT
R07 ACCEPT, gross_vnd=0, channel_display_fallback=true
R08 REJECT_DISCOUNT_FORMAT
R09 REJECT_DISCOUNT_GT_GROSS
R10 ACCEPT, channel_display_fallback=true
R11 ACCEPT, discount_defaulted_from_contract=true
R12 ACCEPT, promo_code="0"
~~~

### 8.4. First-Fail Alone Can Mask Co-Occurring Failures

Although R04 has both a missing order ID and NULL discount, the example's `disposition` is `REJECT_MISSING_ORDER_ID`; meanwhile `discount_defaulted_from_contract=true` was still set because contract interpretation ran before the final decision.

That **does not mean R04 was accepted or a zero discount was published**. In production, store separately:

- `raw_missing_flags`: missingness observed at the source.
- `per_rule_results`: PASS/FAIL/UNKNOWN per rule.
- `clean_candidate`: standardized candidate with provenance flags.
- `final_disposition`: whether the record is publishable.

If you want to avoid generating candidate defaults for rows failing hard gates, apply defaults only after required checks pass. Either way, **published default counts** must be computed on `ACCEPT`, never across all attempted candidates.

## 9. PostgreSQL: Verifying Counts, Amounts, and Replacement Lineage

### 9.1. Counting by Disposition Without Dropping Failed Rows

~~~sql
SELECT
    COUNT(*) AS evaluated_rows,
    COUNT(*) FILTER (
        WHERE disposition = 'ACCEPT'
    ) AS accepted_rows,
    COUNT(*) FILTER (
        WHERE disposition <> 'ACCEPT'
    ) AS rejected_rows,
    COUNT(*) FILTER (
        WHERE disposition = 'ACCEPT'
          AND discount_defaulted_from_contract
    ) AS accepted_discount_defaults,
    COUNT(*) FILTER (
        WHERE disposition = 'ACCEPT'
          AND channel_display_fallback
    ) AS accepted_channel_fallbacks
FROM dq_missing_clean_evaluated;
~~~

Result:

~~~text
evaluated_rows           = 12
accepted_rows            = 6
rejected_rows            = 6
accepted_discount_defaults = 2
accepted_channel_fallbacks = 2
~~~

Verify that `raw_id` is never multiplied inside the view. If an ambiguous reference join turns one raw row into two evaluated rows, `COUNT(*)` exceeds 12 and distorts results. Always check row conservation and `raw_id` uniqueness at every stage.

### 9.2. Publishable Total Amounts

~~~sql
SELECT
    COUNT(*) AS published_orders,
    SUM(gross_vnd) AS published_gross_vnd,
    SUM(discount_vnd) AS published_discount_vnd,
    SUM(net_vnd) AS published_net_vnd
FROM dq_missing_clean_evaluated
WHERE disposition = 'ACCEPT';
~~~

Expected output:

~~~text
published_orders       = 6
published_gross_vnd    = 970000
published_discount_vnd = 20000
published_net_vnd      = 950000
~~~

**Never add `gross_vnd` from `REJECT` rows** into publishable totals. Some rejected rows still have parseable amounts while missing IDs, so they cannot be treated as valid orders.

### 9.3. Measuring Before–After Missingness with Proper Denominators

~~~sql
SELECT
    COUNT(*) AS accepted,
    COUNT(*) FILTER (
      WHERE discount_defaulted_from_contract
    ) AS replaced_discount,
    ROUND(
      100.0 * COUNT(*) FILTER (
        WHERE discount_defaulted_from_contract
      ) / NULLIF(COUNT(*), 0), 2
    ) AS discount_default_share_pct,
    COUNT(*) FILTER (
      WHERE channel_code IS NULL
    ) AS channel_actually_unknown,
    COUNT(*) FILTER (
      WHERE channel_display_fallback
    ) AS channel_label_fallback_rows
FROM dq_missing_clean_evaluated
WHERE disposition = 'ACCEPT';
~~~

Result: accepted = **6**, `replaced_discount=2`, discount default share **33.33%**; `channel_actually_unknown=2`, label fallback **2**.

Never claim `discount completeness = 100%` while omitting the **2 contract-defaulted values**. Report both `original_discount_provided_rate` and `discount_usable_rate`. Here, 4/6 accepted rows have source-provided discounts (including `0`) and 2/6 are filled per contract.

### 9.4. Tracing Errors Back for Upstream Remediation

~~~sql
SELECT
    e.raw_id,
    e.disposition,
    r.order_id_raw,
    r.customer_id_raw,
    r.gross_vnd_raw,
    r.discount_vnd_raw,
    r.channel_raw
FROM dq_missing_clean_evaluated AS e
JOIN dq_missing_raw_orders AS r
  ON r.raw_id = e.raw_id
WHERE e.disposition <> 'ACCEPT'
ORDER BY e.raw_id;
~~~

In production, restrict access and mask personal data per policy. Emit reason codes, raw references, and owners to exception tables rather than printing sensitive values in open logs.

### 9.5. Checking Uniqueness on the Accepted Subset

~~~sql
SELECT
    order_id,
    COUNT(*) AS copies
FROM dq_missing_clean_evaluated
WHERE disposition = 'ACCEPT'
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

Expected here: **zero rows**. If duplicates exist, never run `DISTINCT`: separate **identical replays** from **conflicting payloads**, then resolve via versions/business evidence. Handling missing values never replaces uniqueness checks.

## 10. Java 17: Implementing Traceable Replacement Policies

This Java 17 example processes the exact 12 raw rows above. It retains IDs as **`String`**, money as **`BigInteger`** (integer VND), defaults discount only when permitted by contract, and keeps `channelCode` NULL when unknown.

### 10.1. Complete Program

~~~java
import java.math.BigInteger;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Pattern;

public final class MissingValueCleaning {
    private static final Pattern MONEY = Pattern.compile(
        "(?:[0-9]{1,3}(?:[.][0-9]{3})+|[0-9]+)"
    );
    private static final String UNKNOWN_CHANNEL_LABEL =
        "CHƯA_XÁC_ĐỊNH";

    record Raw(
        String rawId,
        String orderIdRaw,
        String customerIdRaw,
        String grossRaw,
        String discountRaw,
        String channelRaw,
        String promoRaw
    ) {}

    record Clean(
        String orderId,
        String customerId,
        BigInteger grossVnd,
        BigInteger discountVnd,
        BigInteger netVnd,
        String channelCode,
        String channelDisplay,
        boolean channelDisplayFallback,
        boolean discountDefaultedFromContract,
        String promoCode
    ) {}

    record Result(
        String rawId,
        String disposition,
        Clean cleaned
    ) {}

    // Match the example's contract: strip only outer ASCII spaces.
    static String normalizedText(String input) {
        if (input == null) return null;
        int left = 0;
        int right = input.length();
        while (left < right && input.charAt(left) == ' ') {
            left++;
        }
        while (right > left && input.charAt(right - 1) == ' ') {
            right--;
        }
        if (left == right) return null;
        return input.substring(left, right);
    }

    static boolean moneyShapeOk(String value) {
        return value != null && MONEY.matcher(value).matches();
    }

    static BigInteger parseMoney(String value) {
        if (!moneyShapeOk(value)) {
            throw new IllegalArgumentException(
                "Invalid money grammar");
        }
        return new BigInteger(value.replace(".", ""));
    }

    static Result reject(Raw raw, String code) {
        return new Result(raw.rawId(), code, null);
    }

    static Result evaluate(Raw raw) {
        // 1. Required business identifiers: never invent IDs.
        String orderId = normalizedText(raw.orderIdRaw());
        String customerId = normalizedText(raw.customerIdRaw());
        if (orderId == null) {
            return reject(raw, "REJECT_MISSING_ORDER_ID");
        }
        if (customerId == null) {
            return reject(raw, "REJECT_MISSING_CUSTOMER_ID");
        }

        // 2. Required gross amount: NULL is NOT an order for 0 VND.
        String grossText = normalizedText(raw.grossRaw());
        if (grossText == null) {
            return reject(raw, "REJECT_MISSING_GROSS");
        }
        if (!moneyShapeOk(grossText)) {
            return reject(raw, "REJECT_GROSS_FORMAT");
        }

        // 3. Discount has a SOURCE-CONTRACT default, not a guess.
        String discountText = normalizedText(raw.discountRaw());
        boolean discountDefaulted = discountText == null;
        if (!discountDefaulted && !moneyShapeOk(discountText)) {
            return reject(raw, "REJECT_DISCOUNT_FORMAT");
        }

        BigInteger gross = parseMoney(grossText);
        BigInteger discount = discountDefaulted
            ? BigInteger.ZERO : parseMoney(discountText);

        if (gross.signum() < 0) {
            return reject(raw, "REJECT_GROSS_DOMAIN");
        }
        if (discount.compareTo(gross) > 0) {
            return reject(raw, "REJECT_DISCOUNT_GT_GROSS");
        }

        // 4. Channel fallback changes only the DISPLAY label.
        String channel = normalizedText(raw.channelRaw());
        if (channel != null) {
            channel = channel.toUpperCase(Locale.ROOT);
            if (channel.equals("N/A")) {
                channel = null;
            }
        }
        if (channel != null
            && !Set.of("WEB", "APP", "POS").contains(channel)) {
            return reject(raw, "REJECT_CHANNEL_VALUE");
        }
        boolean channelFallback = channel == null;
        String display = channelFallback
            ? UNKNOWN_CHANNEL_LABEL : channel;

        // 5. Optional promo code: "0" remains a valid String.
        String promo = normalizedText(raw.promoRaw());
        if (promo != null && promo.equalsIgnoreCase("N/A")) {
            promo = null;
        }

        return new Result(
            raw.rawId(),
            "ACCEPT",
            new Clean(
                orderId, customerId,
                gross, discount, gross.subtract(discount),
                channel, display, channelFallback,
                discountDefaulted, promo
            )
        );
    }

    public static void main(String[] args) {
        List<Raw> rows = List.of(
            new Raw("R01"," O101 ","C01",
                "100000","0"," WEB ",null),
            new Raw("R02","O102","C02",
                "250.000",null,"APP"," N/A "),
            new Raw("R03","O103",null,
                "50000","0","WEB",null),
            new Raw("R04","   ","C04",
                "40000",null,"WEB",null),
            new Raw("R05","O105","C05",
                null,"0","WEB",null),
            new Raw("R06","O106","C06",
                "12.34","0","WEB",null),
            new Raw("R07","O107","C07",
                "0","0","",null),
            new Raw("R08","O108","C08",
                "80000","-1000","POS",null),
            new Raw("R09","O109","C09",
                "90000","100000","WEB",null),
            new Raw("R10","O110","C10",
                "120000","10000"," N/A ","SPRING"),
            new Raw("R11","O111","C11",
                "300000",null,"POS","   "),
            new Raw("R12","O112","C12",
                "200000","10000","WEB","0")
        );

        Set<String> seenRawIds = new HashSet<>();
        int accepted = 0;
        int rejected = 0;
        int replacedDiscount = 0;
        int channelFallbacks = 0;
        BigInteger totalGross = BigInteger.ZERO;
        BigInteger totalDiscount = BigInteger.ZERO;
        BigInteger totalNet = BigInteger.ZERO;

        for (Raw row : rows) {
            if (row.rawId() == null
                || !seenRawIds.add(row.rawId())) {
                throw new IllegalArgumentException(
                    "Missing or duplicate raw ID: " + row.rawId());
            }

            Result result = evaluate(row);
            System.out.println(
                result.rawId() + " => " + result.disposition());

            if (!result.disposition().equals("ACCEPT")) {
                rejected++;
                continue;
            }
            accepted++;
            Clean value = result.cleaned();
            totalGross = totalGross.add(value.grossVnd());
            totalDiscount = totalDiscount.add(
                value.discountVnd());
            totalNet = totalNet.add(value.netVnd());

            if (value.discountDefaultedFromContract()) {
                replacedDiscount++;
            }
            if (value.channelDisplayFallback()) {
                channelFallbacks++;
            }
        }

        System.out.printf(
            "raw=%d accepted=%d rejected=%d%n",
            rows.size(), accepted, rejected
        );
        System.out.printf(
            "discount_defaulted=%d channel_fallback=%d%n",
            replacedDiscount, channelFallbacks
        );
        System.out.println("gross_vnd=" + totalGross);
        System.out.println("discount_vnd=" + totalDiscount);
        System.out.println("net_vnd=" + totalNet);
    }
}
~~~

### 10.2. Expected Output

~~~text
R01 => ACCEPT
R02 => ACCEPT
R03 => REJECT_MISSING_CUSTOMER_ID
R04 => REJECT_MISSING_ORDER_ID
R05 => REJECT_MISSING_GROSS
R06 => REJECT_GROSS_FORMAT
R07 => ACCEPT
R08 => REJECT_DISCOUNT_FORMAT
R09 => REJECT_DISCOUNT_GT_GROSS
R10 => ACCEPT
R11 => ACCEPT
R12 => ACCEPT
raw=12 accepted=6 rejected=6
discount_defaulted=2 channel_fallback=2
gross_vnd=970000
discount_vnd=20000
net_vnd=950000
~~~

### 10.3. Key Properties

- `0` is a **valid** monetary value when the contract allows it, never dropped by `isEmpty()` or missingness checks.
- `grossRaw=null` is rejected; the program **never defaults gross=0**.
- `discountRaw=null` becomes `BigInteger.ZERO` strictly per explicit contract, flagged with `discountDefaultedFromContract`.
- `channelCode=null` is preserved inside `Clean`; `"CHƯA_XÁC_ĐỊNH"` sits solely in `channelDisplay`.
- `promoCode="0"` remains a string code rather than converting to numeric or NULL.
- `BigInteger` computes integer VND sums without floating-point rounding errors.
- `Raw`, `Clean`, and `Result` are immutable records, separating inputs, outputs, and dispositions.
- `HashSet` catches duplicate technical `rawId`s within the batch; business keys still require separate unique constraints/reconciliation.

**Limitations of the example:** it processes a small in-memory batch without concurrent writes, source manifests, or `PENDING` states. Production needs source/tenant/time scoping, snapshot/rule versions, historical published business keys, formal locale/format parsers, and cross-layer checks. This demonstrates business logic rather than replacing a transactional idempotent system.

## 11. Statistical Properties of Missing Data and Imputation Risks

In large analytical tables, some missing values lack deterministic contract defaults. **Statistical imputation** may be used, provided bias risks are understood.

### 11.1. MCAR, MAR, and MNAR

| Mechanism | Approximate Explanation | Example | Note |
|---|---|---|---|
| **MCAR** — Missing Completely At Random | Missingness probability is independent of both observed and unobserved values | Random collection glitch dropping a subset of samples independently of data | Strong assumption, hard to prove |
| **MAR** — Missing At Random | Conditioned on observed variables, missingness no longer depends on the missing value | One observed device group omits a field at a higher rate than another | Include related observed variables in the model |
| **MNAR** — Missing Not At Random | Missingness still depends on the unobserved value or unmodeled mechanism | Sensitive values systematically withheld | Simple mean imputation causes severe bias |

You cannot inspect a few columns and conclusively declare MCAR/MAR/MNAR. Investigate collection mechanisms, run sensitivity analyses, and check correlated variables.

### 11.2. Statistical Options and Limitations

| Option | When Helpful | Limitation |
|---|---|---|
| Keep NULL, compute only over valid observations | Metrics publishable with transparent coverage | Selection bias risk if missingness is systematic |
| Mean/median/mode imputation | Prototyping, analytical baselines | Artificially shrinks variance, distorts distributions and correlations |
| Group-based or time-based fill | Groups follow consistent rules and history | Masks intra-group differences/volatility |
| Forward-fill | Time-series signals whose prior state stays valid | Fails on rapidly changing states or long gaps |
| Interpolation | Near-continuous series with verified conditions | Unsuited for IDs, discrete events, or transactions |
| Predictive modeling | Sufficient training data and suitable missingness mechanism | Model error, leakage, bias, drift |
| Multiple imputation | Statistical inference needing uncertainty bounds | Requires strict procedures and assumptions |

**Never use means/medians to fabricate monetary amounts, IDs, permissions, or legal timestamps as if verified.** Whenever analytics uses estimated values, attach `estimate_flag`, method/version, uncertainty bounds where appropriate, and a **PROVISIONAL** label.

### 11.3. Avoiding Data Leakage

When predicting missing values from ML features:

1. Split **train/validation/test** properly before fitting imputation statistics.
2. Fit imputers **on train only**, applying learned parameters to validation/test.
3. For time-ordered data, **never use future observations** to impute past records unless retroactive processing is explicitly permitted.
4. Never use the target or leaked variables to predict missingness.
5. Evaluate errors per subgroup and missingness tier, not just overall accuracy.

A model scoring well on imputed data while skewing one customer segment still creates major business risk.

## 12. When Can Substituted Values Participate in KPIs?

### 12.1. Define Trust Statuses

A numeric field post-cleaning may carry:

~~~text
status = SOURCE_PROVIDED
status = CONTRACT_DEFAULT
status = REFERENCE_DERIVED
status = STATISTICALLY_ESTIMATED
status = UNKNOWN
status = INVALID
status = NOT_APPLICABLE
~~~

These statuses **do not carry equal trustworthiness**.

For instance, transaction revenue KPIs may allow `SOURCE_PROVIDED` and `CONTRACT_DEFAULT` discounts if the owner confirms both carry exact business meaning. Yet you cannot add `STATISTICALLY_ESTIMATED` into actual revenue without explicit policies permitting estimates.

### 12.2. Formulas and Denominators Must Be Explicit

Suppose among the six `ACCEPT` orders, four have source-provided discounts and two have contract defaults:

\[
\operatorname{RawDiscountProvidedRate}
=\frac{4}{6}
\approx 66.67\%.
\]

\[
\operatorname{ContractDefaultShare}
=\frac{2}{6}
\approx 33.33\%.
\]

\[
\operatorname{UsableDiscountRate}
=\frac{6}{6}
=100\%
\quad\text{(under the applicable contract only)}.
\]

These three ratios describe **three distinct facts**. They do not prove the source genuinely recorded 100% of discounts. Dashboards must display **source-provided share, contract-derived share, and unresolved share** clearly.

### 12.3. Never Confuse Clean-Row Rate with Full Source Completeness

For example, 6/6 accepted rows have valid gross amounts, yet raw has **one missing gross row** and the batch has **six `REJECT` rows**. Reporting "gross completeness 100%" without stating it covers only accepted rows is misleading.

Report:

- Raw missing rate over all **received rows**.
- Usable value rate over **eligible scope**.
- Accepted/rejected/pending rates over **raw rows**.
- Coverage against **expected source IDs** when manifests exist.
- Imputed rates by **method and source**.

## 13. SQL NULL and Three-Valued Logic When Handling Missingness

### 13.1. NULL Does Not Compare via Equals

In PostgreSQL:

~~~sql
SELECT
    NULL = NULL AS equality_unknown,
    NULL IS NULL AS is_missing,
    NULL IS DISTINCT FROM NULL AS both_absent_not_distinct;
~~~

`NULL = NULL` returns **NULL/UNKNOWN**, not TRUE. `IS NULL` tests missingness; `IS DISTINCT FROM` performs null-safe comparison to detect changes.

Never write `WHERE amount <> NULL`; that predicate never matches rows as intended. Use `IS NOT NULL` to check presence, while still checking blanks, sentinels, and shape/domain.

### 13.2. Right and Wrong Uses of COALESCE

Valid when **used strictly for display**:

~~~sql
SELECT
    channel_code,
    COALESCE(
        channel_code, 'CHƯA_XÁC_ĐỊNH'
    ) AS display_label
FROM dq_missing_clean_evaluated;
~~~

Valid under an **explicit contract** for discount, with provenance flag:

~~~sql
SELECT
    discount_vnd,
    discount_defaulted_from_contract
FROM dq_missing_clean_evaluated
WHERE disposition = 'ACCEPT';
~~~

High risk when applied unconditionally:

~~~sql
-- DO NOT run on missing source monetary fields.
SELECT COALESCE(
    gross_vnd_raw::numeric, 0
)
FROM dq_missing_raw_orders;
~~~

That query both risks **throwing cast errors on malformed strings** and turns missing gross into 0 without evidence.

### 13.3. NULLIF and Sentinels Must Match Each Source

~~~sql
SELECT
    NULLIF(BTRIM('   '), '') AS blank_as_null,
    NULLIF(BTRIM('0'), '') AS zero_stays_text;
~~~

`blank_as_null` is NULL; `zero_stays_text` stays `"0"`.

If a source defines `N/A` as not applicable on `promo_raw` yet uses it as a **valid label** in another description column, never run a database-wide "convert all N/A to NULL" function. For `REDACTED`, preserve access protections instead of blaming data missingness on errors.

### 13.4. Never Use NULL-Safe Equality to Assert Shared Identity

`IS NOT DISTINCT FROM` compares two NULLs during reconciliation, yet **two customers both having NULL `customer_id` does not prove they are the same person**. During dedup or joins, use only trusted business keys within their namespaces; rows lacking IDs require dedicated states.

## 14. Verification and Regression Testing

### 14.1. Minimum Golden Test Suite

| Test Case | Input | Expected Outcome |
|---|---|---|
| Genuine zero | Gross `"0"` | Not flagged missing |
| Missing gross | Gross NULL | REJECT_MISSING_GROSS |
| Missing customer | Customer `"  "` | REJECT_MISSING_CUSTOMER_ID |
| Contract-defaulted discount | `discount_raw=NULL` | 0, `defaulted=true` |
| Genuine zero discount | `discount_raw="0"` | 0, `defaulted=false` |
| Bad discount format | `"-1000"` | REJECT_DISCOUNT_FORMAT |
| Bad thousands group | `"12.34"` | REJECT_GROSS_FORMAT |
| Discount > gross | 100000 vs. gross 90000 | REJECT_DISCOUNT_GT_GROSS |
| Empty channel | `""` | `channel_code=NULL`, fallback label |
| Channel N/A | `" N/A "` | `channel_code=NULL`, fallback label |
| Unknown channel | `"KIOSK"` | REJECT_CHANNEL_VALUE if outside domain |
| Promo code `0` | `promo_raw="0"` | Keep string `"0"` |
| No promo | `promo_raw="N/A"` | NULL per this field's contract |
| Duplicate raw ID | Two rows sharing `raw_id` | Catch input uniqueness defect |
| Re-run same batch | Same inputs + versions | Identical dispositions and total amounts |
| Re-ingest to target | Same business keys | No unintended increase in order counts/totals |

**These cases test the illustrative spec.** Whenever another source's contract differs, adjust expected results and version explicitly.

### 14.2. Reconciling SQL and Java

Both implementations must match on:

- Leading/trailing ASCII space `BTRIM` rules.
- Monetary regex, handling of zero, and thousands grouping.
- Exact integer monetary types.
- Interpretation of channel `N/A` and promo `N/A`.
- Priority order of error codes.
- `discount_defaulted` and channel fallback flags.
- Raw and accepted denominators.

For example, Java `String.strip()` (Unicode whitespace) differs from PostgreSQL's default `BTRIM()`. This lesson specifies **ASCII spaces** explicitly to avoid divergence; in production, also test tabs, non-breaking spaces, Unicode normalization forms, and locales.

### 14.3. Determinism and Idempotency

A result is reproducible when:

~~~text
result = clean(
  immutable_raw,
  source_contract_version,
  cleaning_rule_version,
  reference_snapshot,
  processing_cutoff
)
~~~

yields the exact same values and disposition whenever all inputs above stay constant.

Also test **idempotent publication**: re-running jobs must never insert or double-count ACCEPT orders. Use UNIQUE business keys and transactions, yet never use `ON CONFLICT DO NOTHING` to swallow conflicting payloads; separate identical replays from conflicting updates per contract.

## 15. Quality Monitoring and SLOs for Missing Data

### 15.1. Metric Catalog

| Metric | Grain / Denominator | Meaning |
|---|---|---|
| `raw_missing_required_key_rate` | Raw rows | Required IDs missing prior to cleaning |
| `raw_gross_missing_rate` | Eligible raw rows | Unprovided gross amounts |
| `invalid_gross_format_count` | Rows with gross text | Unparseable inputs |
| `contract_default_discount_rate` | Accepted orders | Share of discounts defaulted to 0 per contract |
| `source_provided_discount_rate` | Accepted orders | Share of discounts provided by source |
| `channel_unknown_rate` | Accepted orders | Actual unknown channel share |
| `display_fallback_count` | Displayed rows | Presentation labels substituted |
| `missing_promo_not_applicable_count` | Promo-policy orders | No promo is a valid state |
| `rejected_required_field_count` | Raw rows | Blocked due to missing critical fields |
| `pending_reference_age_p95` | Pending records | Age of items awaiting verification |
| `imputation_by_method` | Replaced rows/fields | Separates contractual/statistical/reference |
| `accepted_business_coverage` | Expected business keys | Target order completeness |
| `published_amount_reconciliation_delta` | Currency / period | Monetary variance vs. receipts |
| `late_corrected_count` | Mature source IDs | Records fixed/published late |

Segment metrics by **source, tenant, business date, field, schema version, rule version, and criticality tier**. Avoid raw IDs as high-cardinality metric labels; keep them in access-controlled exception/audit tables.

### 15.2. Illustrative SLOs (Not Universal Thresholds)

An organization might specify for finalized order data:

- **0 published orders** missing `order_id`, `customer_id`, or verified gross amount.
- **100% of contract-defaulted discounts** record `source_contract_version` and `discount_defaulted=true`.
- **100% of unknown channels** keep fact NULL, limiting fallback labels to presentation.
- **≥99.9% of expected business orders** reach an official disposition before deadline; overdue pending items alert.
- **0 material monetary values** filled with unapproved estimates.

SLOs must specify **expected source denominator**, maturity cutoff, `PROVISIONAL/FINAL/CORRECTED` state, and separate unverified sets. A dataset with zero rows **does not pass at 100%**; check whether expected feeds actually ran.

### 15.3. When to Block Publication?

Enforce hard gates or require sign-off when:

- **Business keys** are missing or conflicting.
- Amounts, taxes, exchange rates, or financially material fields are missing.
- Substituted values lack **rules/evidence/versions**.
- Missing rates spike due to upstream schema shifts.
- Access-restricted sensitive fields are being guessed by the pipeline.
- Imputation distorts key distributions/metrics without validation.
- Outputs fail to reconcile with raw/manifests and authoritative sources.

Do not block every report over a missing non-critical UI label; severity and gating depend on Critical Data Elements (CDEs) and business impact.

## 16. Investigation Workflow When Missing Rates Spike

1. **Verify the signal:** which source, field, raw vs. clean, row count, period, snapshot, cutoff, and rule version.
2. **Classify the missingness:** NULL, blank, sentinel, redacted, not applicable, parse failure, or unarrived records.
3. **Check upstream changes:** schemas, APIs, CDC, batch windows, mappers, permissions, timestamps, and locales.
4. **Assess impact:** how many rows became REJECT/HOLD; which monetary KPIs, coverage metrics, joins, or SLAs are affected.
5. **Check the contract:** does the source truly permit defaulting, and is that policy still active?
6. **Gather evidence:** receipts, master data, crosswalk versions, and edit logs; never fix based purely on majority prevalence.
7. **Pick remediation:** fix upstream, update owner-approved contract, patch parser, quarantine, or await reference with a deadline.
8. **Controlled backfill:** replay from immutable raw with versions, prevent duplicates, and re-run downstream rules.
9. **Post-fix reconciliation:** raw/accepted/reject counts, amounts, business keys, timeliness, and per-dimension metrics.
10. **Record audit:** affected IDs, actions, owner, timestamps, decisions, before/after versions, and contacts as needed.

### 16.1. When "Fixing Missingness" Creates New Bugs

- Filling `customer_id="UNKNOWN"` links multiple orders to **one fake customer**.
- Filling gross 0 skews total revenue and free-order rates.
- Filling `event_at=NOW()` distorts latency and event-time partitioning.
- Filling channel WEB by mode skews channel attribution.
- Filling missing country with VN corrupts legal or tax records.
- Forward-filling expired approval states authorizes disallowed actions.
- Extending grace periods indefinitely hides overdue exceptions.

Approved fixes must re-evaluate **validity, consistency, uniqueness, referential integrity, accuracy, and timeliness** in scope, rather than just verifying the column turned non-NULL.

## 17. Common Practical Mistakes

| Mistake | Consequence | Right Approach |
|---|---|---|
| `COALESCE(amount,0)` everywhere | Missing money becomes real 0 | Default only under contract, keep flag |
| Converting every `"0"` to NULL | Loses real zeros and valid string codes | Classify per field/source |
| Using `N/A` uniformly across tables | Mixes unknown with not applicable | State/mapping per contract |
| `TRIM` IDs then `CAST` integer | Drops leading zeros, causes collisions | Keep business IDs as strings |
| Filling dates with `NOW()` | Fabricates business timestamps | Keep missing and separate timestamp kinds |
| Guessing country from IP | Wrong legal registration country | Authoritative mapping only |
| Writing unknown labels into fact columns | Breaks joins/KPIs | Keep fact NULL, separate display fallback |
| Measuring completeness only post-default | Masks source defects and transforms | Report raw + clean quality metrics |
| Treating parse-failed fields as missing | Erases distinction between format bugs and missingness | Track `INVALID_FORMAT` separately |
| Treating statistical imputation as fact | Fake accuracy, compressed variance | Flag `ESTIMATED`, track uncertainty |
| Imputing sensitive groups by global mode | Introduces subgroup bias | Analyze bias/sensitivity |
| Using future features to impute | Data leakage | Fit on train strictly at event time |
| `SELECT DISTINCT` after defaulting IDs | Hides merged identities | Never arbitrarily fill keys |
| `ON CONFLICT DO NOTHING` regardless of payload | Swallows conflicting events | Separate replays from conflicts |
| Omitting rule/reference versions | Results unreproducible | Keep snapshots + provenance |
| No expected source baseline | Misses dropped records | Manifests, heartbeats, and cutoffs |
| 100% dashboards from accepted rows | Hides rejected rows | Report dispositions over raw |

## 18. Practice Exercises with Solutions

### Exercise A — NULL and Zero Differ

A source emits:

~~~text
order=O01, gross="0", discount="0"
order=O02, gross=NULL, discount="0"
order=O03, gross="200000", discount=NULL
~~~

The contract permits gross 0 for free orders; discount NULL means no discount.

**Question:** Which record must be rejected? Which receives 0, and why?

**Answer:** O01 has genuine gross 0 and is valid if other fields pass. O02 lacks mandatory gross → **REJECT/HOLD**, never default to 0. O03 receives discount 0 **per contract**, with `discount_defaulted=true` while keeping raw NULL.

### Exercise B — Computing Metrics Correctly

Use the 12 raw rows in Section 6.

**Tasks:**

1. How many raw, ACCEPT, and REJECT rows?
2. How many raw rows have NULL discount?
3. How many accepted rows receive a defaulted discount?
4. How many accepted rows have NULL channel code yet show a fallback label?
5. Compute accepted default share and total gross/discount/net.

**Answers:**

1. **12 raw, 6 ACCEPT, 6 REJECT**.
2. **3 raw rows** (R02, R04, R11).
3. **2 accepted rows** (R02, R11).
4. **2** (R07, R10).
5. Default share = **2/6 = 33.33%**; gross **970,000 VND**, discount **20,000 VND**, net **950,000 VND**.

### Exercise C — Placeholders Differ by Field

~~~text
channel_raw = " N/A "
promo_raw   = " N/A "
order_id    = " 00042 "
promo_raw_2 = "0"
~~~

**Question:** Should all of these convert to one uniform `NULL`? Should `order_id` cast to 42?

**Answer:** No. Under the lesson contract, `N/A` in channel means **channel not provided**, whereas in promo it means **no promo code**—identical string yet different status semantics. `promo_raw_2="0"` is a valid code and must be kept. `order_id` trims outer spaces while preserving `"00042"`; casting to integer 42 destroys identity information.

### Exercise D — Does Operation Order Matter?

Two pipelines handle `gross_raw="12.34"`.

- Pipeline A: strip dots, cast to numeric, then check non-negative.
- Pipeline B: validate VND grammar first, then cast if valid.

**Question:** Which pipeline matches the lesson contract and why?

**Answer:** Pipeline B is right, because `12.34` has invalid thousands grouping and yields **REJECT_GROSS_FORMAT**. Pipeline A turns an invalid string into 1234, corrupting accuracy and hiding source errors.

### Exercise E — Missing Due to Unarrived Records

A finalized source manifest lists 1,000 order IDs; raw ingestion receives 980 IDs, among which 20 rows lack customer IDs.

**Question:** Can `COUNT(customer_id IS NULL)` detect all 40 problems? What should be reported?

**Answer:** No. **20 orders never arrived** (no rows with NULLs exist for them), and **20 received rows lack customer IDs**. Report **received coverage = 980/1,000 = 98%**, raw missing customer = **20/980 ≈ 2.04%**, plus ID/snapshot investigation statuses. Never combine them into "40 records missing customer ID," because the 20 unarrived records' contents are unknown.

### Exercise F — Statistical Imputation and Temporal Sources

A demand-forecasting model uses the full-year 2026 median to impute missing values in January 2026, then evaluates performance as a **January point-in-time** prediction.

**Question:** What is the risk and how do you fix it?

**Answer:** The full-year median leaks **future** information relative to the prediction timestamp (**data leakage**). Fit imputer parameters strictly on past/training data available at that cutoff, apply to evaluation sets, version it, and report bias/uncertainty.

### Exercise G — Can You "Fix" Using Modal Values?

90% of orders come from WEB and 10% from POS/APP. 50 orders lack channel. A rule assigns every NULL channel to WEB.

**Question:** Does 100% non-NULL post-default prove accuracy? What is a better alternative?

**Answer:** No. Mode assignment **erases the unknown state** and misclassifies some of those 50 orders, inflating WEB share. Keep `channel_code=NULL`, show a presentation fallback label, monitor `unknown_channel_rate`, and fix upstream. If analytical models estimate it, flag **ESTIMATED** and evaluate subgroup impact rather than disguising it as a verified code.

### Exercise H — Managing Contract Changes

Source `PORTAL_VN` initially used NULL discount = no discount. After an API update, NULL means **discount calculation pending**.

**Question:** Can you keep running `COALESCE(discount,0)`? What must change?

**Answer:** **No.** The new contract changed semantics. Release a new source contract version, update rules so NULL yields `PENDING_DISCOUNT`/HOLD per risk, preserve timestamps, verify cutoffs, add regression tests, and re-evaluate affected periods. Never run one old rule across two incompatible schema versions.

## 19. Pre-Operation Checklist

- [ ] Established **per-field contracts by source/schema version**: required/optional, units, namespaces, missingness types, and sentinel meanings.
- [ ] Kept immutable raw, source references, manifests, cutoffs, `raw_id`, `ingested_at`, and proper access controls.
- [ ] Profiled NULLs, blanks, and placeholders **before** any defaults or imputation.
- [ ] Separated `UNKNOWN`, `NOT_APPLICABLE`, `REDACTED`, `INVALID`, and genuine zeros.
- [ ] Validated shapes and domains prior to parsing; never treated parse failures as missing values.
- [ ] Prohibited guessing required IDs, gross amounts, event times, or permissions.
- [ ] Tagged every substitution with `replacement_method`, `rule_version`, `is_replaced`, evidence, and owner.
- [ ] Applied contract defaults only for **matching source, state, and version**.
- [ ] Kept presentation labels separate from fact values; never treated `"CHƯA_XÁC_ĐỊNH"` as an identity.
- [ ] Preserved leading zeros in IDs and avoided treating string `"0"` as missing.
- [ ] Flagged predicted/estimated values with errors, methods, and usage limits.
- [ ] Tested for leakage, bias, correlations, distributions, and subgroup impacts when using statistical imputation.
- [ ] Re-ran cross-field/domain/reference/uniqueness checks and total amount checks post-replacement.
- [ ] Enforced row conservation and semantically accurate `ACCEPT`, `REJECT`, `HOLD`, `PENDING`, `UNKNOWN` dispositions.
- [ ] Reported KPIs strictly per clear policies covering `SOURCE_PROVIDED`, `CONTRACT_DEFAULT`, and `ESTIMATED`.
- [ ] Reconciled source–target via manifests rather than reporting rates solely on accepted rows.
- [ ] Tracked metrics for accepted substitutions alongside raw missing rates prior to substitution.
- [ ] Enforced idempotent publication; resolved conflicting payloads instead of ignoring all `ON CONFLICT`s.
- [ ] Maintained SQL–Java regression parity for NULLs, blanks, sentinels, zeros, Unicode, and monetary edges.
- [ ] Configured SLOs/alerts by source, field, subgroup, and pending/quarantine age.
- [ ] Preserved version history and re-evaluated affected periods when contracts/rules change.
- [ ] Controlled **completeness, validity, accuracy, consistency, uniqueness, and timeliness** simultaneously.

## Key Takeaways

- **Missingness has no single meaning**: NULL, blank, sentinel, not applicable, redacted, parse-failed, and unarrived records are distinct conditions.
- **Not every cell needs filling.** For critical IDs, amounts, and timestamps, retaining a traceable missing state is far safer than fabricating a "plausible-looking value."
- **Substitute only under an approved contract or method**, preserving raw, method, replacement flag, rule version, and evidence. A display label does not equate to a verified fact.
- **Measure quality before and after cleaning with clear denominators**; an accepted table full of non-NULL values does not prove source completeness or factual accuracy.
- PostgreSQL and Java 17 help standardize and verify, yet trustworthy pipelines also require **sources of truth, provenance, reconciliation, idempotency, SLOs, and monitoring across all six DATA_QUALITY dimensions**.
