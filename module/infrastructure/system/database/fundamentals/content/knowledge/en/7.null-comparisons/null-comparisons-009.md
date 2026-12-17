# Designing Data to Distinguish Unknown, Not Applicable, and Not Provided

> **Chapter:** NULL and Comparisons  
> **Module:** `DATABASE_FUNDAMENTALS` — covers database management systems, relational and non-relational models, keys, integrity constraints, SQL, transactions, indexes, integration, and data operations.  
> **Running problem:** An online store receives invoice requests and needs to distinguish corporate tax codes that are *known*, *undetermined*, *not provided*, and *not applicable*.

A database can store an empty cell using the SQL value `NULL`. Yet an “empty cell” cannot answer **why** data is absent. For example, a corporate tax code on an invoice request might be blank because the customer did not enter it, staff looked it up but could not determine it, or the request is for an individual and therefore needs no company information at all.

These three cases require different handling:

- **Unknown:** the information is meaningful, yet currently cannot be determined; verification may be needed.
- **Not provided:** the information is meaningful, yet has not been received from the source responsible for supplying it; follow-up may be needed.
- **Not applicable:** the information has no meaning in that case; providing it should not be requested.

SQL `NULL` does not by itself encode all three meanings. Data design must express the difference through **explicit structure, rules, or states**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the semantic limitations of `NULL` in SQL and why you should not default it to 0, an empty string, or a business state.
2. Consistently define the states **unknown**, **not applicable**, and **not provided** according to a system's data contract.
3. Design **value + status** columns or alternative models to avoid ambiguity.
4. Use `NOT NULL`, `CHECK`, `IS NULL`, `CASE`, `COUNT`, and `FILTER` to protect data and query according to exact meaning.
5. Explain SQL's three-valued logic, including the difference between `= NULL` and `IS NULL`, and its effects on `WHERE`, `JOIN`, and result sets.
6. Distinguish an **absent property** from a **property with JSON `null` value** when exchanging data via APIs.
7. Design updates, data ingestion, and statistical reports without losing the reason data is absent.
8. Identify when provenance, history, verification level, and data-protection policies must be preserved.

## 2. Three Business States That Must Be Defined Clearly

Before choosing SQL types, the development team needs to **agree on the semantics** of each state.

| State | Definition in the Example | Situation | Possible Action Needed |
|---|---|---|---|
| **Unknown** — `unknown` | The field applies; the system or operator tried to determine it yet has no reliable value. | Corporate tax code pending verification through an authoritative source. | Check/reconcile; record source and review timestamp. |
| **Not provided** — `not_provided` | The field applies, yet the system has not received a value from the supplying source. | Customer selected a business invoice request yet left tax code blank. | Request completion when workflow requires; do not infer a value. |
| **Not applicable** — `not_applicable` | By business rules, the field has no meaning for this case. | Personal invoice request does not use the **corporate** tax code field in the lesson model. | Skip requesting it; do not count as missing data. |
| **Known** — `known` | A value has been recorded meeting system criteria. | Tax code received as a string. | Can be used if additional required checks pass. |

**Important naming note:** These are **conventions for the example problem**, not mandatory definitions for every industry. The team must define the boundary between `unknown` and `not_provided`. If there is zero evidence of any lookup having occurred, do not falsely claim “tried to verify, still unknown”. If a customer did not send a value, do not infer that they **refused** to provide it or intended to hide it.

“Known” also **differs** from “officially verified”. If the application needs verification with an agency or partner, add a **verification** workflow/state rather than using `known` to implicitly promise that the information is always accurate.

### An Example with Four Requests

The hypothetical store receives four invoice requests:

| Request | Request Type | Corporate Tax Code | State |
|---|---|---|---|
| `R101` | Business | `0301234567` | `known` |
| `R102` | Business | Undetermined after lookup step | `unknown` |
| `R103` | Business | Customer has not entered | `not_provided` |
| `R104` | Personal | Does not use this field | `not_applicable` |

The last three rows **all lack a tax code to store in the value column**, yet should not be handled alike. In the example, the rule “personal requests do not need a corporate tax code” is a scope decision of this lesson; do not use this example to draw legal conclusions about real-world invoicing or tax obligations for individuals.

## 3. What Can SQL `NULL` Express and What Can It Not Express?

In the SQL relational model, `NULL` typically represents **a missing or undetermined value**; depending on domain and convention, it can appear in fields that are not applicable or not provided.

Example:

```sql
CREATE TABLE incomplete_requests (
    request_id BIGINT PRIMARY KEY,
    company_tax_code TEXT
);

INSERT INTO incomplete_requests (request_id, company_tax_code)
VALUES
    (101, '0301234567'),
    (102, NULL),
    (103, NULL),
    (104, NULL);
```

The database knows rows `102`, `103`, and `104` all have `company_tax_code IS NULL`. Yet **no data** in the schema above tells which row needs verification, which needs asking the customer, and which is not applicable.

**You cannot deduce the reason for `NULL` solely from the `TEXT` type or from `NULL` itself.** Even if the reason can be derived from another table (such as invoice kind), state the derivation rule explicitly and keep related data consistent.

### `NULL` Differs from Placeholder Substitute Values

| Storage Approach | Risk When Used for Absent Data |
|---|---|
| `NULL` | Carries no reason for absence, yet accurately expresses that there is no value to use. |
| `''` (empty string) | Still a string; can pass checks based solely on `IS NOT NULL`. |
| `'N/A'` | An ordinary string, which may be treated as a valid code or skew statistics. |
| `'UNKNOWN'` in a code column | Mixes real identifiers with dummy codes, breaking type/value contracts. |
| `'0000000000'` | Looks like a real code; prone to collisions and accidental dispatch to partner systems. |
| `0` in monetary/quantity columns | Turns “unknown” into “zero value”, distorting aggregations. |
| `DATE '1900-01-01'` in date columns | Easily mistaken for a real date, skewing age, duration, and statistics. |

Choosing a **sentinel value** makes sense only when it is an official part of a specified data domain, cannot be confused with real values, and every integrated component knows that convention. For most business fields, a more controllable approach is a properly typed value paired with a separate state.

## 4. Primary Design Pattern: Nullable Value + Required State

A clear implementation stores **two independent pieces of information with compatibility constraints**:

1. `company_tax_code`: the actual value, using `TEXT` since codes are identifiers and not used for arithmetic.
2. `company_tax_code_state`: the reason/status of whether a value is present or absent.

```mermaid
flowchart TD
    A["Does the request use a corporate tax code?"] -->|No| NA["not_applicable<br/>value = NULL"]
    A -->|Yes| B{"Is a storable value already present?"}
    B -->|Yes| K["known<br/>value = real code"]
    B -->|No| C{"Has the source supplied<br/>the value yet?"}
    C -->|"Not supplied"| NP["not_provided<br/>value = NULL"]
    C -->|"Tried verifying<br/>but undetermined"| U["unknown<br/>value = NULL"]
```

The diagram shows **an illustrative classification rule**, without implying the application can always know “tried verifying” solely from a payload. If there is not enough information to classify, the system needs to ask explicitly or use another workflow state such as `unclassified` in a real model; do not mislabel as `unknown` or `not_provided` out of convenience.

### 4.1. Creating a Constrained PostgreSQL Schema

The following snippet is intended for a **test database** and can run standalone:

```sql
CREATE TABLE invoice_requests (
    request_id BIGINT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    invoice_kind TEXT NOT NULL
        CHECK (invoice_kind IN ('personal', 'business')),

    company_tax_code TEXT,
    company_tax_code_state TEXT NOT NULL
        CHECK (company_tax_code_state IN (
            'known', 'unknown', 'not_provided', 'not_applicable'
        )),

    state_recorded_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT ck_invoice_tax_code_consistency CHECK (
        (
            invoice_kind = 'personal'
            AND company_tax_code_state = 'not_applicable'
            AND company_tax_code IS NULL
        )
        OR
        (
            invoice_kind = 'business'
            AND (
                (
                    company_tax_code_state = 'known'
                    AND company_tax_code IS NOT NULL
                    AND char_length(btrim(company_tax_code)) BETWEEN 1 AND 40
                    AND company_tax_code = btrim(company_tax_code)
                )
                OR
                (
                    company_tax_code_state IN ('unknown', 'not_provided')
                    AND company_tax_code IS NULL
                )
            )
        )
    )
);
```

Check conditions in the example are chosen to ensure:

- If `invoice_kind = 'personal'`, the required state is `not_applicable` and the value must be `NULL`.
- If `invoice_kind = 'business'` and state is `known`, there must be a non-empty, non-whitespace-only code within the illustrative length bounds.
- If `invoice_kind = 'business'` with `unknown` or `not_provided`, the code column must be `NULL`.
- A record cannot simultaneously hold a real code and be labeled “not provided”.

The `1..40` length is merely an **illustrative bound**, not a real tax-code validation rule set. If country/issuer validation is needed, build a dedicated validation function.

Here, `NOT NULL` is used on both `invoice_kind` and `company_tax_code_state` to prevent `CHECK` constraints from falling into `UNKNOWN` due to missing states.

### 4.2. Loading Sample Data

```sql
INSERT INTO invoice_requests
    (request_id, customer_id, invoice_kind,
     company_tax_code, company_tax_code_state)
VALUES
    (101, 'C101', 'business', '0301234567', 'known'),
    (102, 'C102', 'business', NULL, 'unknown'),
    (103, 'C103', 'business', NULL, 'not_provided'),
    (104, 'C104', 'personal', NULL, 'not_applicable');
```

After loading, querying both columns clearly shows the reasons:

```sql
SELECT
    request_id,
    invoice_kind,
    company_tax_code,
    company_tax_code_state
FROM invoice_requests
ORDER BY request_id;
```

| request_id | invoice_kind | company_tax_code | company_tax_code_state |
|---|---|---|---|
| 101 | business | 0301234567 | known |
| 102 | business | `NULL` | unknown |
| 103 | business | `NULL` | not_provided |
| 104 | personal | `NULL` | not_applicable |

These results are determined by stored data itself, not by guessing from a blank cell.

## 5. Business Rules and Data Lifecycle

In the example, **known data** is not necessarily **verified data**. An additional `verification_state` or verification log may be needed alongside `company_tax_code_state` if the code must be verified before issuing an invoice.

A reasonable set of operational rules:

| Current State | Event | Expected State | Explanation |
|---|---|---|---|
| `not_provided` | Customer submits code valid per input rules | `known` | Value received. |
| `not_provided` | Customer has not submitted yet, staff tries lookup, no reliable value found | `unknown` | Investigation occurred, yet still unknown. |
| `unknown` | Storable value received | `known` | Value is no longer missing. |
| `known` | Old value discovered wrong and right code undetermined | `unknown` | State can revert to missing value. |
| `business / not_provided` | Change request type to `personal` | `not_applicable` | Applicability of the field changed. |

**There is no strict linear progression** among states. State updates must accompany value updates and business conditions, not just swapping a label string.

Example when `R103` receives a code supplied by the customer:

```sql
BEGIN;

UPDATE invoice_requests
SET company_tax_code = '0317654321',
    company_tax_code_state = 'known',
    state_recorded_at = now()
WHERE request_id = 103
  AND invoice_kind = 'business'
  AND company_tax_code_state = 'not_provided'
RETURNING request_id, company_tax_code, company_tax_code_state;

-- Application must verify that exactly one row was updated.
-- If transition conditions are not met, ROLLBACK.
-- If business requires, write an audit event in the same transaction.

COMMIT;
```

Because `UPDATE` writes both **value** and **state** inside the same transaction, readers never see an intermediate committed state like “known yet code still NULL”. The `WHERE` condition also avoids unintended updates if the request was modified by another transaction.

When workflows are complex or data must be explained to customers, you can also keep **information source**, **recorded timestamp**, **modifier**, and **state-transition log**, while controlling access to personal data. History should be retained under an appropriate retention policy, not kept indefinitely by default.

## 6. A Single `NULL` Value Does Not Let Queries Deduce the Reason for Absence

Consider:

```sql
SELECT request_id
FROM invoice_requests
WHERE company_tax_code IS NULL
ORDER BY request_id;
```

The result is `102`, `103`, `104`. The query is right when the question is **“which rows lack a real code?”**, yet wrong when the goal is **“which business requests need reminding the customer to supply a code?”**.

Querying by intent:

```sql
-- Need to remind customer to provide:
SELECT request_id
FROM invoice_requests
WHERE invoice_kind = 'business'
  AND company_tax_code_state = 'not_provided';

-- Currently need checking/verification:
SELECT request_id
FROM invoice_requests
WHERE invoice_kind = 'business'
  AND company_tax_code_state = 'unknown';

-- Do not require corporate code field:
SELECT request_id
FROM invoice_requests
WHERE company_tax_code_state = 'not_applicable';
```

The three results are `103`, `102`, and `104`, respectively. **An `IS NULL` condition cannot replace a state model**, even though it is completely appropriate for checking physical value absence.

### 6.1. Display Labels Only, Do Not Turn Labels into Codes

```sql
SELECT
    request_id,
    CASE company_tax_code_state
        WHEN 'known'          THEN company_tax_code
        WHEN 'unknown'        THEN '(đang xác minh)'
        WHEN 'not_provided'   THEN '(chưa được cung cấp)'
        WHEN 'not_applicable' THEN '(không áp dụng)'
    END AS display_tax_code
FROM invoice_requests
ORDER BY request_id;
```

`display_tax_code` is a string for **human-readable UIs or reports**. Do not write strings like `'(chưa được cung cấp)'` back into the `company_tax_code` column, as they would be mistaken for real codes when exporting data or integrating with external systems.

### 6.2. `COALESCE` Can Hide the Reason for Absence

```sql
SELECT
    request_id,
    COALESCE(company_tax_code, 'N/A') AS tax_code_display
FROM invoice_requests
ORDER BY request_id;
```

This statement replaces all three `NULL`s with the same `'N/A'` string. That may be convenient on a simple screen, yet **does not solve the business problem** and erases differences in the displayed output.

Likewise, `COALESCE(amount, 0)` is appropriate only when aggregation rules specify that “missing” can be interpreted as 0. For an undetermined refund amount, automatically turning `NULL` into 0 causes wrong reports.

## 7. Three-Valued Logic: TRUE, FALSE, and UNKNOWN

SQL uses **three-valued logic** when `NULL` appears in many comparisons: `TRUE`, `FALSE`, and `UNKNOWN` (query results typically display as `NULL`).

```sql
SELECT
    NULL::TEXT = NULL::TEXT  AS equality_result,
    NULL::TEXT <> 'ABC'     AS inequality_result,
    NULL::TEXT IS NULL      AS is_null_result;
-- equality_result   = NULL/UNKNOWN
-- inequality_result = NULL/UNKNOWN
-- is_null_result    = TRUE
```

Even when both operands are `NULL`, `NULL = NULL` **does not return TRUE**. The `=` operator is not the way to test for missing values.

### 7.1. Logical Results to Remember

| SQL Logical Expression | Result |
|---|---|
| `NOT UNKNOWN` | `UNKNOWN` |
| `TRUE AND UNKNOWN` | `UNKNOWN` |
| `FALSE AND UNKNOWN` | `FALSE` |
| `TRUE OR UNKNOWN` | `TRUE` |
| `FALSE OR UNKNOWN` | `UNKNOWN` |
| `UNKNOWN AND UNKNOWN` | `UNKNOWN` |

When `WHERE` filters a set of rows, **only rows with TRUE conditions** are kept. `FALSE` or `UNKNOWN` conditions do not pass the filter. Therefore the first statement below fails to find rows with missing codes:

```sql
-- Wrong way to ask "no code":
SELECT request_id
FROM invoice_requests
WHERE company_tax_code = NULL;

-- Right way to check absent value:
SELECT request_id
FROM invoice_requests
WHERE company_tax_code IS NULL;
```

### 7.2. NULL-Safe Comparisons in PostgreSQL

PostgreSQL supports `IS DISTINCT FROM` and `IS NOT DISTINCT FROM` to compare while accounting for `NULL`:

```sql
SELECT
    NULL::TEXT IS DISTINCT FROM NULL::TEXT AS different_missing,
    'ABC'::TEXT IS DISTINCT FROM NULL::TEXT AS different_present,
    NULL::TEXT IS NOT DISTINCT FROM NULL::TEXT AS both_missing;
-- FALSE, TRUE, TRUE.
```

These operators are useful when **comparing potentially missing values** and wanting deterministic TRUE/FALSE outcomes. Yet `NULL` for `not_provided` and `NULL` for `not_applicable` are still treated as “equally missing” in the **value column**. To distinguish *meaning*, inspect the **status column**.

## 8. SQL Constraints: `CHECK` and `NOT NULL` Solve Different Tasks

In SQL, `CHECK` ordinarily rejects a row when the expression is **FALSE**; an `UNKNOWN` expression caused by `NULL` may **be accepted**.

Example:

```sql
CREATE TEMP TABLE demo_quantity (
    quantity INTEGER CHECK (quantity > 0)
);

INSERT INTO demo_quantity (quantity) VALUES (NULL);
-- PostgreSQL accepts it because CHECK(quantity > 0) is UNKNOWN.
```

If business logic forbids missing quantity, both are required:

```sql
CREATE TEMP TABLE demo_quantity_required (
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);
```

In `invoice_requests`, we use `company_tax_code_state TEXT NOT NULL` to guarantee the state always has a value, plus `CHECK` to coordinate **validity of the value–state pair**.

### 8.1. Intentionally Rejected Cases

The following statements are **error examples**; do not run them inside the same transaction where you want to keep other data unless using an appropriate `SAVEPOINT`:

```sql
-- Error: business yet states 'known' with no value.
INSERT INTO invoice_requests
    (request_id, customer_id, invoice_kind,
     company_tax_code, company_tax_code_state)
VALUES (201, 'C201', 'business', NULL, 'known');

-- Error: personal yet labeled 'not_provided' instead of 'not_applicable'.
INSERT INTO invoice_requests
    (request_id, customer_id, invoice_kind,
     company_tax_code, company_tax_code_state)
VALUES (202, 'C202', 'personal', NULL, 'not_provided');

-- Error: business states 'unknown' yet supplies a real code.
INSERT INTO invoice_requests
    (request_id, customer_id, invoice_kind,
     company_tax_code, company_tax_code_state)
VALUES (203, 'C203', 'business', '0300000000', 'unknown');
```

Invalid records are rejected by **consistency constraints**, not merely by choosing the `TEXT` type.

### 8.2. `UNIQUE` and `NULL` Are Not “One Unique Empty Value”

In PostgreSQL, a standard `UNIQUE` constraint allows **multiple rows with `NULL`** in the unique column. For example, two customers who have not provided an email can both have `email = NULL` without violating `UNIQUE(email)`. This is usually reasonable: not knowing two people's emails does not mean they have the same email.

If business rules require different `NULL` handling in a unique index, design it explicitly; recent PostgreSQL versions support `NULLS NOT DISTINCT`. Do not replace `NULL` with a shared dummy email to “force uniqueness”, as that creates wrong data.

## 9. Counting and Computing Rates Without Mixing the Three States

The question “how many records already have a tax code?” can be answered with `COUNT(company_tax_code)`, because `COUNT(column)` ignores `NULL`s. Yet the question “what percentage of records are still missing information?” requires **defining the denominator**.

```sql
SELECT
    COUNT(*) AS all_requests,
    COUNT(company_tax_code) AS rows_with_value,
    COUNT(*) FILTER (
        WHERE company_tax_code_state = 'unknown'
    ) AS unknown_requests,
    COUNT(*) FILTER (
        WHERE company_tax_code_state = 'not_provided'
    ) AS not_provided_requests,
    COUNT(*) FILTER (
        WHERE company_tax_code_state = 'not_applicable'
    ) AS not_applicable_requests
FROM invoice_requests;
```

With the **initial four rows**, the result is:

| all_requests | rows_with_value | unknown_requests | not_provided_requests | not_applicable_requests |
|---:|---:|---:|---:|---:|
| 4 | 1 | 1 | 1 | 1 |

**Note:** After running the `UPDATE R103` example in Section 5, counts will change. Use the original data when comparing against the illustrative result tables.

### 9.1. Choosing the Right Denominator

If you want to measure the **percentage of business requests that already have a code**, exclude `not_applicable` personal requests from the denominator:

```sql
WITH counts AS (
    SELECT
        COUNT(*) FILTER (
            WHERE invoice_kind = 'business'
        ) AS business_total,
        COUNT(*) FILTER (
            WHERE invoice_kind = 'business'
              AND company_tax_code_state = 'known'
        ) AS business_known
    FROM invoice_requests
)
SELECT
    business_known,
    business_total,
    ROUND(
        100.0 * business_known / NULLIF(business_total, 0),
        2
    ) AS known_percent
FROM counts;
```

With original data: `business_known = 1`, `business_total = 3`, `known_percent = 33.33` (%). If we took `1 / 4` and reported 25%, we would include a **not applicable** case in the denominator and underestimate data completeness of business requests.

`NULLIF(business_total, 0)` prevents division by zero when there are no business requests. In that case the rate result is `NULL` (no denominator to compute), **not defaulted to 0%**.

### 9.2. Missing Data Can Skew Analysis

Suppose a system wants to compute customers' average age. If some customers did not supply a birth date, averaging over those **with a birth date** reflects only **the provided subset**, not necessarily all customers. Clearly report **the count with data, count missing, and reasons for absence** if known.

Similarly, unreconciled revenue must not be automatically counted as 0, and pending payments must not automatically be treated as collected. In a data warehouse, classification rules and KPI definitions should be stored consistently with business sources.

## 10. No Record Differs from a Record with `NULL`

Another common confusion: **no row existing in a table** can mean something different from **an existing row whose attribute has not been provided**.

In the dataset:

- `R103` is an **existing invoice request** that has not received a corporate tax code yet.
- `R105` **does not yet have a request row** in `invoice_requests`.

`R105` is not necessarily `not_provided`: the user might **not have created the request yet** and has not reached the code-entry step. The system must not treat the absence of the entire record as a confirmed state unless the business contract defines it so.

Example query distinguishing both situations, using an expected requests list in a CTE:

```sql
WITH expected_requests(request_id) AS (
    VALUES (103::BIGINT), (105::BIGINT)
)
SELECT
    e.request_id,
    CASE
        WHEN r.request_id IS NULL THEN 'no_request_record'
        ELSE r.company_tax_code_state
    END AS request_state
FROM expected_requests AS e
LEFT JOIN invoice_requests AS r
    ON r.request_id = e.request_id
ORDER BY e.request_id;
```

With original data: `103 → not_provided`, `105 → no_request_record`.

**To check whether a row exists**, after `LEFT JOIN` inspect a non-nullable primary key column from the right table, such as `r.request_id IS NULL`. Checking `r.company_tax_code IS NULL` fails to distinguish a real row missing a code from no joined record at all.

### 10.1. Avoiding the `NOT IN` Trap When the List Contains `NULL`

```sql
SELECT 3 NOT IN (1, NULL::INTEGER) AS result;
-- result = NULL/UNKNOWN, not TRUE.
```

If a subquery contains `NULL`, `NOT IN` can produce unwanted results due to three-valued logic. When finding records **that do not exist** in another table, `NOT EXISTS` usually expresses intent more clearly:

```sql
WITH expected_requests(request_id) AS (
    VALUES (103::BIGINT), (105::BIGINT)
)
SELECT e.request_id
FROM expected_requests AS e
WHERE NOT EXISTS (
    SELECT 1
    FROM invoice_requests AS r
    WHERE r.request_id = e.request_id
);
-- Returns only 105.
```

However, **no request** and **no code provided in a request** remain two distinct questions.

## 11. APIs and JSON: Missing Key Differs from Key Carrying `null`

At the API boundary, there is another distinction: **field absent** vs. **field present with value `null`**.

```json
{
  "requestId": 103,
  "invoiceKind": "business"
}
```

The JSON above **lacks the `companyTaxCode` key**. In the JSON below, the key is present yet its value is `null`:

```json
{
  "requestId": 103,
  "invoiceKind": "business",
  "companyTaxCode": null
}
```

**Neither alone suffices to deduce `unknown`, `not_provided`, or `not_applicable`** unless the API specifies explicit rules. Do not infer “the user intentionally withheld it” merely because the field carries `null`.

### 11.1. Defining the Update Contract

For example, a partial-update (`PATCH`) API may specify:

| Payload | Meaning in the Example Contract |
|---|---|
| `{}` | Do not change code data or state. |
| `{"companyTaxCode":"0317654321","companyTaxCodeState":"known"}` | Save real value and known state. |
| `{"companyTaxCode":null,"companyTaxCodeState":"not_provided"}` | Record that the source has not provided a value. |
| `{"companyTaxCode":null,"companyTaxCodeState":"unknown"}` | Record that the field applies yet remains undetermined. |
| `{"companyTaxCode":null,"companyTaxCodeState":"not_applicable"}` | Valid only if the request type does not use this field. |

This is **an API contract we define**, not default semantics of every `PATCH` endpoint. A system may choose JSON Merge Patch, JSON Patch, or a custom format; each has different rules for absent fields and `null`.

If the API requires updating two fields in sync, **reject payloads sending only one of the two fields** rather than guessing a new state. For full-record replacement (`PUT`), missing-value policies must also be specified explicitly.

### 11.2. PostgreSQL `JSONB` Also Distinguishes Both Forms When Tested Properly

```sql
SELECT
    '{}'::JSONB ? 'companyTaxCode'
        AS absent_has_key,
    '{"companyTaxCode":null}'::JSONB ? 'companyTaxCode'
        AS explicit_null_has_key,
    ('{}'::JSONB -> 'companyTaxCode') IS NULL
        AS absent_returns_sql_null,
    ('{"companyTaxCode":null}'::JSONB -> 'companyTaxCode')
        = 'null'::JSONB AS explicit_json_null;
```

Respective results: `FALSE`, `TRUE`, `TRUE`, `TRUE`.

Explanation:

- The `?` operator on a JSONB object checks **whether the key exists**.
- `->` extracts a JSONB value: an absent key returns **SQL `NULL`**, whereas a key with JSON `null` returns **JSONB value `null`**.
- `->>` converts the result to text and can return **SQL `NULL`** in both cases, so it is insufficient on its own to distinguish them.

**Semi-structured data does not eliminate the need for absence conventions.** When mapping JSON into relational tables or data warehouses, decide which distinctions to preserve, which cases to merge, and document transformation rules.

## 12. What Other Data Modeling Patterns Exist?

**Value + state** is suitable when an attribute both holds a value and needs absence classification. Yet it is not always the best approach.

| Option | Idea | Suitable When | Risks to Manage |
|---|---|---|---|
| **Value column + state column** | `company_tax_code` and `company_tax_code_state` | One field has a few clear absence types and needs state queries | Two columns can contradict each other without `CHECK` or validation. |
| **Subtype tables by business type** | Create business-info table only for business requests | Attribute differences across entity types are large | A missing row in the subtype table still needs an unambiguous meaning rule. |
| **Event/history table** | Record who requested, who supplied, lookup attempts, and outcomes | Need workflow auditability, multiple sources, complex state transitions | Current state must be derived from events; storage and privacy costs. |
| **Reference status table** | `missing_reason_code` as FK to a reasons catalog | Reasons are managed with metadata, multilingual display | Reason must match value type and business rules. |
| **Optional column without state** | A `NULL` column with clear contextual rules | There is only **one** interpretation of missing data | Insufficient when users must distinguish multiple reasons. |

### 12.1. When Is `NULL` Alone Enough?

If a `middle_name` column can be absent and **no workflow cares about the reason**, `NULL` may suffice. Adding four states to every column makes the system hard to understand and costly to maintain without adding value.

**Add states only when the distinction leads to different decisions, handling, auditing, or reporting.** In the invoice problem, this helps because “remind customer to supply” and “not applicable” are clearly two separate business flows.

### 12.2. When to Use Subtype Tables?

Suppose the system has two invoice request types, with many fields applying only to businesses. You can split:

- `invoice_requests`: common information.
- `business_invoice_details`: details specific to business requests.
- `business_tax_code_events`: history of supplying/verifying corporate code.

However, **the absence of a `business_invoice_details` row** must still be explained by an explicit rule: not created yet, not applicable, or sync error? If a missing row has no single meaning, ambiguity remains even after table normalization.

### 12.3. Do Not Create a Generic Record-Wide Missing State Column for Every Field

A customer record might lack email because not provided, lack birth date because unknown, and lack corporate code because not applicable. A single generic `record_missing_state` column cannot express **each attribute**. Place state at the right granularity: **attribute**, **entity**, or **process**, depending on what needs explaining.

## 13. Designing Data Ingestion and Reconciliation Across Systems

Suppose data flows through:

```mermaid
flowchart LR
    A["Form/API<br/>field absent, null, value"] --> B["Staging<br/>keep raw + source"]
    B --> C["Classify meaning<br/>and validate domain"]
    C --> D[("Operational Database<br/>value + state")]
    D --> E["ETL/ELT<br/>mapping rules"]
    E --> F[("Data Warehouse<br/>metrics + missing reason")]
```

A safe pipeline can execute:

1. **Preserve raw input and provenance** where business/security permits: source, timestamp, schema version, marker for absent key vs. JSON `null`.
2. **Determine applicability** from business conditions, such as request type.
3. **If applicable**, distinguish “not received from source” from “attempted verification yet undetermined” based on **evidenced events**.
4. **If a value is present**, validate format, domain, verification rules, and record the appropriate state.
5. **Write value + state consistently** inside a single transaction.
6. **Reconcile** record counts/state counts when loading to the data warehouse; do not silently collapse all three states into a single `'N/A'` string or 0.

When source data lacks enough information to know the reason for absence, do not “guess” a state. Consider adding an `unclassified` state, **but only if the business truly needs it and the schema is designed to accept it**. The lesson's SQL example limits values to the four stated states, so the system must ensure a classification step occurs before writing.

### 13.1. Distinguishing “Not Provided” from “Customer Declined to Provide”

Avoid inferring **intent** from missing data. “Not provided” might result from a hidden form field, network failure, unsubmitted source, or the customer preferring not to share. If you need to know whether the customer **declined** or **withdrew consent**, have a **separately recorded and valid event**, complying with privacy requirements. Do not merge “no value” with “declined” under an arbitrary label.

### 13.2. External Systems Have Different NULL Conventions

Some systems may:

- Omit absent properties altogether.
- Send empty strings `""`.
- Send JSON `null`.
- Send strings `"N/A"` or `"unknown"`.
- Send numeric `0` per legacy convention.

Do not apply the same `NULLIF(raw, '')` across every source if representations carry different meanings. Each integration stream needs its own **data contract**, mapper, and quality checks; unrecognized cases should be routed to error reporting or a classification queue.

## 14. Efficient Queries and Indexes for Missing Data

If the application frequently searches for pending business requests, a PostgreSQL partial index can be used:

```sql
CREATE INDEX idx_invoice_requests_followup
ON invoice_requests (state_recorded_at, request_id)
WHERE invoice_kind = 'business'
  AND company_tax_code_state IN ('unknown', 'not_provided');
```

Corresponding query:

```sql
SELECT
    request_id,
    company_tax_code_state,
    state_recorded_at
FROM invoice_requests
WHERE invoice_kind = 'business'
  AND company_tax_code_state IN ('unknown', 'not_provided')
ORDER BY state_recorded_at, request_id
LIMIT 100;
```

A partial index is useful **if there is enough data and the query shape matches**. On small tables, PostgreSQL may scan the table faster. In real applications, use `EXPLAIN (ANALYZE, BUFFERS)` in an appropriate environment to measure real cost.

Do not create indexes or partition tables for every state merely because they exist. More importantly, **specify the right filter condition**: `IS NULL` tests only the value, whereas `company_tax_code_state IN (...)` finds exactly the requests needing follow-up.

### Transactions and Concurrency

If a worker verifies a tax code while the customer changes the invoice request type, two operations can race. Use transactions, conditional updates / appropriate locking, and database constraints. For instance, `WHERE invoice_kind = 'business'` during an update prevents writing a corporate code onto a request that just switched to personal.

Depending on isolation level, the application must also handle **0 rows updated** or transaction retries. No data type or `CHECK` alone guarantees an entire multi-step workflow without proper concurrency design.

## 15. Testing Edge Cases and Invariants

Every value + state model should have a **suite of valid and invalid cases** before hitting production data.

| Request Type | Value | State | Expected Outcome |
|---|---|---|---|
| business | `'0301234567'` | `known` | Valid per example schema |
| business | `NULL` | `unknown` | Valid |
| business | `NULL` | `not_provided` | Valid |
| personal | `NULL` | `not_applicable` | Valid |
| business | `NULL` | `known` | **Rejected** |
| business | `'0301234567'` | `not_provided` | **Rejected** |
| business | `'   '` | `known` | **Rejected** |
| personal | `NULL` | `unknown` | **Rejected** |
| business | `NULL` | `not_applicable` | **Rejected** |
| business | `NULL` | `NULL` | **Rejected** by `NOT NULL` |

These tests protect **data invariants** at the database. Outside the database, add workflow tests: non-existent request, late-arriving data, duplicate events, replica synchronization, and access permissions.

### Example Business Test Questions

- Customer switches from business to personal request: does the system change state to `not_applicable` and clear/adjust corporate-only values per policy?
- Staff checked yet could not determine the code: is there a documented reason or evidence source to record `unknown`?
- `PATCH` API omits the code field: does it preserve the value–state pair?
- ETL receives string `"N/A"` from a partner: does it know whether that means *not applicable* or merely *not yet available* per the source contract?
- Does the “corporate data completeness rate” report exclude `not_applicable` personal requests from the denominator?
- Can a transaction ever leave `company_tax_code_state = 'known'` while `company_tax_code IS NULL`?

## 16. Common Mistakes

| Wrong Design or Query | Consequence | Remedy |
|---|---|---|
| Storing all missing cases as one `NULL` and trying to guess the reason later | Cannot separate business workflows | Define and store state, or build a model where the reason can be reliably derived. |
| Writing `'N/A'` into the real code column | Dummy code gets exported as real data | Properly typed value; separate state. |
| Using `company_tax_code = NULL` | Fails to find missing rows as expected | Use `IS NULL` to test for value absence. |
| Using `IS NULL` to find users needing reminders | Also picks up `not_applicable` and `unknown` | Filter by state and business type. |
| Writing only `CHECK(quantity > 0)` without `NOT NULL` | Allows `quantity = NULL` | Add `NOT NULL` if required. |
| Using `COALESCE(amount, 0)` to overwrite source data | Missing data gets treated as zero | Substitute only when business rules allow. |
| Calculating completion rate including `not_applicable` cases | Wrong denominator, artificially low KPI | Define the applicable set and populated set properly. |
| Treating missing JSON key as customer refusal | Misattributes intent/provenance | Define contract, store observed actions. |
| Skipping constraints between state and value | A `known` row can still be `NULL` | Use `CHECK` and update both columns in one transaction. |
| Treating absence of a record as `not_provided` | Confuses “request not created” with “created yet missing field” | Specify and query row existence separately. |

## 17. Applied Exercises with Answers

### Exercise 1 — Classifying Scenarios

Three customers respectively: (A) chose a business invoice yet has not entered a code; (B) submitted documents, processing staff attempted verification yet could not determine a reliable code; (C) chose personal type which does not use the corporate code field in the system. Assign the three states.

**Answer:** A = `not_provided`, B = `unknown`, C = `not_applicable`. The classification reason must come from **evidenced events**, not solely from `NULL`.

### Exercise 2 — Can One Column Suffice?

A table has only `company_tax_code TEXT NULL`, storing `NULL` for all three cases in Exercise 1. Can you query specifically those who need reminding to provide a code using `IS NULL`?

**Answer:** No. `IS NULL` only knows the value is missing and will include unverified and not-applicable rows. You need an extra state or related info sufficient to derive it deterministically.

### Exercise 3 — Distinguishing Comparisons

In PostgreSQL, what are the results of `NULL::INTEGER = 5` and `NULL::INTEGER IS NULL`?

**Answer:** The first expression is `UNKNOWN` (displayed as `NULL` in SQL output); the second is `TRUE`.

### Exercise 4 — Why Is `CHECK` Insufficient?

Does `age INTEGER CHECK(age >= 0)` allow inserting `NULL`? How do you forbid absence?

**Answer:** It can accept `NULL` because the comparison becomes `UNKNOWN` and `CHECK` does not reject it. Add `NOT NULL` if age is required.

### Exercise 5 — Checking Request Type

Would a row with `invoice_kind = 'personal'`, `company_tax_code = NULL`, and `company_tax_code_state = 'not_provided'` be accepted in the lesson's schema?

**Answer:** No. The lesson rule specifies the corporate field is **not applicable** to personal requests, so the state must be `not_applicable`.

### Exercise 6 — Data Completeness Reporting

There are 10 requests: 4 personal, 6 business. Among the 6 business requests, 3 have codes, 2 are not provided, and 1 is undetermined. What is the percentage of business requests that have a code?

**Answer:** `3 / 6 = 50%`. Do not use `3 / 10 = 30%` because the four personal requests are not targets requiring a corporate tax code.

### Exercise 7 — JSON Missing Key

Do payloads `{}` and `{"companyTaxCode":null}` always mean “customer refused to provide the code”?

**Answer:** No. The first JSON lacks the key, while the second has the key with `null`; interpreting intent depends on the API contract. Never infer refusal without evidence.

### Exercise 8 — `LEFT JOIN` and Missing Values

After a `LEFT JOIN` from an expected requests list to `invoice_requests`, should you check `r.request_id IS NULL` or `r.company_tax_code IS NULL` to know **no request record exists**?

**Answer:** `r.request_id IS NULL`, because it is the non-nullable primary key of the joined table. `company_tax_code` can be `NULL` even on a valid existing row.

### Exercise 9 — Updating Two Columns

A customer in state `not_provided` submits a valid code. Why is it dangerous to change `company_tax_code_state` to `known` first and wait for another worker to update the code later?

**Answer:** It can create a contradictory temporary state or sync error. Update both value and state in the same transaction, using a `CHECK` constraint to block inconsistent committed data.

### Exercise 10 — Scaling to a Data Warehouse

When ETL converts all three missing states into the string `"N/A"` in a reporting warehouse, what is the consequence?

**Answer:** Loses the reason for absence, skews grouping and KPI denominators, and makes it impossible to tell which cases need follow-up vs. which are not applicable. Keep separate state codes or map to a well-defined state dimension.

## 18. Pre-Implementation Design Checklist

For every attribute that can be missing, answer:

1. **Does the attribute apply to every record?** If not, what condition determines `not_applicable`?
2. **When applicable yet missing, do we need to distinguish unknown from not provided?** Do the two situations lead to different actions?
3. **Is there evidence to classify?** If not, what is the workflow for handling “unclassified”?
4. **Are value and state tightly constrained together?** Can `known` exist with `NULL`, or `not_applicable` with a value?
5. **Are `NULL`, empty string, 0, JSON `null`, and absent fields interpreted consistently?**
6. **Do queries and statistics filter states properly?** Does `COUNT(column)` match the intended denominator?
7. **Which transactions modify the data?** Are concurrent updates handled safely?
8. **Do APIs/CSVs/ETL preserve necessary distinctions?** If not, is data-meaning loss clearly documented?
9. **Are there provenance, verification, or privacy requirements?** Who may view and edit missing reasons?
10. **Are there valid and invalid test suites for every state?** Are missing-record and late-data cases tested?

## 19. Core Takeaways

**`NULL` in SQL indicates that a value is absent, yet does not tell the story of why it is absent.** In data design, **unknown**, **not provided**, and **not applicable** are distinct business states whenever they lead to different handling or calculations.

A good model ensures **compatible values and states**, distinguishes **no record** from **existing record missing an attribute**, understands SQL's three-valued logic, and preserves accurate meaning when flowing through APIs, JSON, ETL, or data warehouses.

In **DATABASE_FUNDAMENTALS**, this is the foundation for designing **value domains, keys, and integrity constraints**, writing accurate SQL queries, avoiding concurrency anomalies, and building trustworthy analytical metrics. Ask “*why is it missing, does it apply, and who needs to act next?*” before deciding to rely solely on a `NULL` cell.
