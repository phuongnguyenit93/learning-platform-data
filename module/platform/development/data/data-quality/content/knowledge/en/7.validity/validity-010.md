# Distinguishing Readable Data from Business-Accepted Data

> **Chapter:** Validity  
> **Module:** DATA_QUALITY  
> **Objective:** Understand why a **readable/parseable** record is not necessarily **business-accepted**; separate parsing, schema checks, domain checks, semantic rules, and evidence verification. Learners will practice data profiling, setting metrics with accurate denominators, classifying records, and monitoring pipelines in SQL/Java.

## 1. Introduction: Parse Succeeded Yet the Order Is Still Wrong

A pipeline ingests an order event from JSON:

```json
{
  "order_id": "O102",
  "source_system": "WEB_A",
  "order_status": "PAID",
  "total_amount_minor": -500,
  "currency_code": "VND",
  "occurred_on": "2026-12-10"
}
```

This JSON is **syntactically valid**. A JSON parser reads every key cleanly; `-500` is even a valid integer. Yet if the business contract mandates **order snapshot totals must be non-negative**, the record still **cannot be accepted** for publishing. A negative figure might be a valid refund adjustment **in a different record type**, but that does not make it valid in this order-total field.

Another example: `order_status = "PAID"` is in the allowed code set and `total_amount_minor = 100000` is non-negative, yet the payment source indicates the transaction was only **authorized**, not **captured**. The record can pass **type and domain** checks while still **contradicting business rules**.

Therefore, separate:

1. **Readable / Parseable:** Data can be decoded, tokenized into fields, and converted into expected types per agreed formats.
2. **Structurally / Domain Valid:** Do fields, types, bounds, and codes satisfy the data contract?
3. **Business Accepted:** Do values match the **entity type, lifecycle state, cross-field relationships, timing, version, and confirmed exceptions**?

These are three **distinct** verification levels. Readability is merely a **prerequisite for content-based checks**—never a guarantee of validity, accuracy, or readiness to publish.

## 2. What Does "Readable" Mean?

Depending on pipeline layer, "readable" carries multiple meanings. To avoid ambiguity, define the levels:

| Level | What Does the System Verify? | Passing Example | Failing Example |
| --- | --- | --- | --- |
| **Transport Decoding** | Bytes and framing/encoding can be decoded. | Valid UTF-8 payload, untruncated file. | Byte sequence fails declared encoding decode. |
| **Syntactic Parsing** | Content conforms to chosen JSON/CSV/XML/Avro format. | Balanced JSON braces, commas, quotes. | Missing closing `}`; broken CSV quoting for dialect. |
| **Structural Mapping** | Payload maps onto known fields/schema. | `total_amount_minor` is a readable integer. | Renamed column breaks mapping; number fails parse. |
| **Typed Parsing** | Input strings convert into internal types under strict rules. | `"2026-12-10"` → real calendar date. | `"2026-02-30"` matches shape yet is not a valid calendar date. |
| **Business Validity** | Rules for semantics, entity, and context are satisfied. | `PAID` order carries verified payment evidence per policy. | Status absent from effective code set; invalid state transition. |

**Never use a single `is_valid` boolean across all levels.** A parser may record `parse_status = PARSED`, domain validation `domain_result = FAIL`, and reconciliation `business_result = INSUFFICIENT_DATA`. These answer different questions without contradiction.

### 2.1. Format-Like Syntax Does Not Prove Type Convertibility

For example, `"2026-02-30"` matches `YYYY-MM-DD` yet February 30 does not exist. Regex validates **shape**, not real calendars. Similarly:

- `"1e3"` may parse to 1,000 in one numeric library yet violate a **decimal-integer money contract** forbidding scientific notation.
- `"12,500"` can mean twelve thousand five hundred or twelve point five depending on locale; never strip commas blindly to guess.
- `"true"` may parse to boolean if the contract allows strings; if the contract mandates a JSON boolean `true`, a string still **violates the schema**.
- `"unknown@example.com"` matches email syntax yet proves neither mailbox existence nor contact consent.
- `"000123"` parses to `123`, yet converting **corrupts the identifier** if leading zeros are significant.

Always retain **raw value, schema, encoding, locale, parser version, and normalization rules**. Never mutate inputs arbitrarily just to inflate parse success rates.

### 2.2. When Do Parse Failures and Validity Failures Overlap?

If source data sends `amount = "abc"`, numeric parsing fails. You cannot apply `amount >= 0` to decide whether it is negative or non-negative; that is a **field-level readability failure**, and numeric comparison **lacks typed data to evaluate**.

If the contract mandates `amount` **must be an integer**, the record also violates the **data-type rule**. Store both findings separately:

- `AMOUNT_INTEGER_TYPE = FAIL` (unconvertible to required type).
- `AMOUNT_NON_NEGATIVE = INSUFFICIENT_DATA` (no integer available to compare).

A pipeline may reject the record immediately at type conversion while still distinguishing a **technical/schema parse rejection** from a **confirmed business violation**.

## 3. "Business Accepted" Is a Context-Dependent Decision

A record is accepted when it satisfies **applicable requirements** for a specified purpose with sufficient evidence at decision time. Acceptance into **raw** storage does not mean acceptance into **curated** tables, financial reports, or operational workflows.

Rules can depend on:

- **Entity / Grain:** order snapshot, order line, payment event, or refund entry?
- **Source / Tenant / Market:** `SETTLED` may be accepted from one source and unrecognized in another.
- **Version and Effective Dates:** `RETURNED` may be valid starting on a specific date without retroactive effect unless policy states otherwise.
- **Business State:** `shipped_at` is mandatory only once the order is actually handed to the carrier per definition.
- **Cross-Column Relations:** if `customer_type = REGISTERED`, `customer_id` is mandatory.
- **Cross-Record / Cross-Table Relations:** does `PAID` require a matching payment event? Are keys unique within the snapshot?
- **Evidence and Watermarks:** has the reconciliation table caught up to the required watermark?

### 3.1. Example: Identical Readable Values Accepted Differently

| Readable Value | Context | Reasonable Outcome |
| --- | --- | --- |
| `-500` | `orders.total_amount_minor`, contract forbids negative totals | **Violates** non-negative order total rule. |
| `-500` | `refund_adjustments.adjustment_minor`, contract allows signed adjustments | **Potentially valid** under dedicated adjustment rules. |
| `customer_id = NULL` | `REGISTERED` customer, ID required | **Violates conditional completeness**. |
| `customer_id = NULL` | `GUEST` customer, policy permits no account | **Not applicable** for registered-account ID rule. |
| `customer_id = NULL` | Unknown `customer_type` | **Insufficient basis** to evaluate conditional rule. |
| `order_status = RETURNED` | Current code-set version approves the code | **Potentially valid** at effective date. |
| `order_status = RETURNED` | Code set confirmed complete and disallows code on transaction date | **Violates** allowed-set rule. |
| `order_status = RETURNED` | Code table not yet synchronized | **Insufficient evidence** to reject code. |

Never declare **business rules** solely from observed data. Rare codes are not automatically errors, and frequent codes are not automatically valid.

### 3.2. Acceptance Does Not Prove Factual Truth

A record with `currency_code = VND`, `amount = 200000`, `status = PAID` can pass **schema, domain, and every deployed rule**, yet still be **inaccurate** if the source submitted the wrong amount. Accuracy requires reconciliation against trusted source documents with aligned semantics.

Likewise, a batch of individually valid records can still **miss 10% of expected orders** or contain duplicate keys—dataset-level completeness/uniqueness failures. Every "accepted" claim must state **acceptance scope, rule list, and applicability conditions**.

## 4. Evaluation States That Must Stay Separate

For every record/check, separate **parseability**, **rule outcome**, and **execution status**.

| Field | Sample Values | Meaning |
| --- | --- | --- |
| `parse_status` | `PARSED`, `PARSE_ERROR` | Did record/field decode and cast to expected structure and types? |
| `rule_outcome` | `PASS`, `FAIL`, `INSUFFICIENT_DATA`, `NOT_APPLICABLE` | Verdict of an **individual rule**. |
| `execution_status` | `SUCCEEDED`, `TIMED_OUT`, `SKIPPED` | Did the engine execute the check as planned? |
| `acceptance_decision` | `ACCEPTED`, `REJECTED`, `PENDING_REVIEW` | Routing verdict into a **specific data tier** per aggregation policy. |

For a concise lesson summary label, you can use:

- **`UNREADABLE`**: Required component could not be parsed for further checks.
- **`REJECTED`**: Confirmed violation of a mandatory rule, including missing schema-mandatory fields.
- **`UNDETERMINED`**: Insufficient evidence to confirm acceptance or rejection.
- **`ACCEPTED`**: Mandatory rules **had sufficient evidence and all passed** within the declared scope/tier.

This is an **illustrative composite labeling policy**, not universal terminology required across all systems. Raw tiers may ingest and retain `UNREADABLE` records for investigation while curated tiers mark them `REJECTED`. Always store **per-rule details** alongside any summary label.

### 4.1. When Should `FAIL` Be Withheld?

Consider a rule checking that `PAID` orders have a `CAPTURED` payment transaction: if the payment gateway feed has not yet caught up to the order's timestamp, not finding a transaction **does not** prove a business defect. Emit `INSUFFICIENT_DATA` with reason `REFERENCE_WATERMARK_BEHIND`; an overdue feed can separately `FAIL` an **independent timeliness rule**.

Conversely, once reference data is complete and semantically aligned yet the required transaction is still missing, the rule can emit `FAIL`.

A **field-required** rule can `FAIL` immediately on `NULL`, while a **range check on that field** returns `INSUFFICIENT_DATA`. Neither is every `NULL` a `FAIL`, nor is every `NULL` merely `INSUFFICIENT_DATA`.

## 5. Running Example: Validating Orders at Ingestion

Assume source `WEB_A` sends order snapshots with:

| Field | Semantics | Readability / Type Check | Illustrative Business Check |
| --- | --- | --- | --- |
| `order_id` | Source order ID | Readable text preserving leading zeros | Non-empty; unique key in snapshot. |
| `source_system` | Source identifier | Readable text | Must match a contracted source. |
| `total_amount_minor` | Order total in minor units | Parse decimal integer within published type bounds | Non-negative; reconcile with finance source if checking accuracy. |
| `currency_code` | Order currency | Readable text | Allowed for source/market at order date. |
| `order_status` | Business state | Readable text | In effective code set; valid state transition. |
| `customer_type` | `REGISTERED` or `GUEST` | Readable text | In allowed domain; discriminator for customer ID rule. |
| `customer_id` | Account ID | Readable text if present | Mandatory when `customer_type = REGISTERED`. |
| `occurred_on` | Order business date | Parse real calendar date, not regex alone | Selects code-table version; extra date bounds if defined. |

These assumptions are **purely an illustrative contract**. Never apply `total_amount_minor >= 0` blindly to refund tables, nor apply `WEB_A`'s code set to other sources.

### 5.1. Sample Scenarios

| Order | Illustrative Input | Readable / Parseable? | Verdict Under Assumed Business Rules |
| --- | --- | --- | --- |
| O101 | `total_amount_minor = "125000"`, `status = PAID` | **Yes** | Eligible to pass if all mandatory rules and reconciliations succeed. |
| O102 | `total_amount_minor = "-500"` | **Yes** | **`FAIL`** non-negative total rule. |
| O103 | `total_amount_minor = "abc"` | **Unparseable as number** | **`PARSE_ERROR`**; range rule cannot evaluate. |
| O104 | `occurred_on = "2026-02-30"` | **Unparseable calendar date** | **`PARSE_ERROR`** at date conversion. |
| O105 | `customer_type = REGISTERED`, `customer_id = NULL` | **Record readable** | **`FAIL`** conditional completeness rule. |
| O106 | `customer_type = GUEST`, `customer_id = NULL` | **Yes** | **`NOT_APPLICABLE`** for registered-customer ID rule. |
| O107 | `order_status = RETURNED`; code table unsynced | **Yes** | **`INSUFFICIENT_DATA`** for membership rule. |
| O108 | `order_status = RETURNED`; code table complete, disallowed on date | **Yes** | **`FAIL`** membership rule. |

Specifically, O103 and O104 **must never be silently dropped** prior to measuring source completeness. If ingestion receives 10,000 rows yet drops 500 unparseable rows before reporting, metrics on the remaining 9,500 look artificially clean.

## 6. Multi-Layer Evaluation Flow

```mermaid
flowchart TD
    A["Raw payload + source + timestamp"] --> B{"Decodable/parseable and type-convertible?"}
    B -->|No| C["Log PARSE_ERROR, retain raw and reason"]
    B -->|Yes| D{"Schema and required-field rules pass?"}
    D -->|No| E["FAIL schema/completeness rule"]
    D -->|Yes| F{"Domain, range, and allowed codes valid?"}
    F -->|No, trusted reference| G["FAIL validity rule"]
    F -->|Insufficient evidence| H["INSUFFICIENT_DATA"]
    F -->|Yes| I{"Business/context rules have enough evidence?"}
    I -->|Confirmed violation| J["FAIL business rule"]
    I -->|Insufficient evidence| H
    I -->|Passed| K["PASS within confirmed scope"]
    C --> L["Quarantine/reparse per contract"]
    E --> L
    G --> L
    J --> L
    H --> M["Await source, watermark, or owner confirmation"]
    M --> F
    K --> N["Proceed to uniqueness, source completeness, accuracy, freshness"]
```

### 6.1. Avoiding Cross-Layer Fallacies

- **Successful parse** does not prove required fields exist or codes belong to the code set.
- **Valid schema** does not prove valid state transitions or real payment events.
- **Zero observed counterexamples** does not prove a missing batch is clean; check expected vs. observed counts and watermarks.
- **Readable without reconciliation source** is neither `PASS` nor definitively `FAIL`.
- **Out-of-scope for one rule** does not exempt a record from all other rules.

In real pipelines, multiple business rules execute **in parallel**: `amount`, `currency_code`, `status`, and `customer_id` can all fail on one record. The flowchart shows the **composite gate decision**, while the findings store must retain **all individual rule outcomes** so secondary errors are never masked.

## 7. Data Profiling to Catch Parseability vs. Acceptance Divergence

Profiling must preserve at least two denominators:

1. **Received set from source**: includes unreadable payloads; measures parse success and technical coverage.
2. **Successfully parsed set**: evaluates rules requiring typed values.

For conditional business rules, further split **out-of-scope**, **insufficient evidence**, and **decided**.

| Question | Measurement | Why Important? |
| --- | --- | --- |
| How many records arrived? | `received_rows` vs. manifest `expected_rows` | Reveal missing batches or source drops. |
| How many parsed cleanly? | `parsed_rows / received_rows` | Catch format shifts, type errors, schema drift. |
| How many readable values fail domains? | `FAIL` counts on domain/range/code rules | Separate business defects from parser errors. |
| How many fields lack rule resolution? | `INSUFFICIENT_DATA` and `reason_code` | Prevent missing evidence from counting as PASS. |
| Are new codes appearing? | Unknown code frequencies by source and version | Catch code-set changes or broken mappings. |
| Are there negatives or out-of-range values? | `MIN`, `MAX`, `COUNT(*) FILTER (...)` | Catch contracted range violations. |
| Does quality vary by source? | Rates by `source_system`, date, tenant | Keep averages from hiding failing partitions. |

### 7.1. Misleading KPI Scenario

A batch expects 10,000 orders and receives 9,800 records:

- 100 records are **unparseable**.
- 9,700 records **parsed cleanly**.
- Among the 9,700 parsed records: 9,000 `ACCEPTED`, 400 `REJECTED`, 300 `UNDETERMINED`.

Report all figures:

```text
arrival_coverage  = 9,800 / 10,000 = 98.00%
parse_success_rate = 9,700 / 9,800 ≈ 98.98%
acceptance_decision_coverage = (9,000 + 400) / 9,700 ≈ 96.91%
accepted_among_decided = 9,000 / (9,000 + 400) ≈ 95.74%
confirmed_reject_rate_on_parsed = 400 / 9,700 ≈ 4.12%
```

Never report only "95.74% of data passed" while implying it covers all 10,000 orders: **200 orders never arrived**, **100 records failed parsing**, and **300 records remain undetermined**.

For post-parse composite decisions over the 9,700 parsed records, scenario bounds on **rejection rate** are:

```text
lower_reject_bound = 400 / 9,700 ≈ 4.12%
upper_reject_bound = (400 + 300) / 9,700 ≈ 7.22%
```

This is a conservative scenario range over parsed records, **not** a statistical confidence interval, and **excludes** the 100 parse failures and 200 missing records. If any undetermined case later proves out-of-scope for a rule, recompute that rule's denominator.

## 8. PostgreSQL SQL: Separating Parse, Validity, and Business Outcomes

In real pipelines, **avoid forcing SQL validity checks to parse every malformed raw field**. Let ingestion/Java handle safe type conversion, keep raw payloads, and populate a typed staging table with an explicit parse status.

Assume table `parsed_orders` holds **one row per raw input record**, including parse failures, with illustrative columns:

```text
parsed_orders(
    batch_id text,
    raw_row_id text,
    parse_status text,          -- PARSED or PARSE_ERROR
    source_system text,
    order_id text,
    total_amount_minor bigint,
    order_status text,
    customer_type text,
    customer_id text,
    occurred_on date,
    code_set_version text
)

ref_status_codes(
    source_system text, code_set_version text, code text,
    valid_from date, valid_to date
)

dq_reference_readiness(
    batch_id text, source_system text, code_set_version text,
    is_ready boolean
)
```

`raw_row_id` is a **technical ingestion ID**, keeping unparseable records traceable even without an `order_id`. Reference and readiness tables need governed keys/scopes; each `(batch_id, source_system, code_set_version)` must have **at most one** readiness flag tied to an actually reconciled effective code set.

### 8.1. Profiling Without Losing Parse Failures

```sql
SELECT
    COUNT(*) AS received_rows,
    COUNT(*) FILTER (
        WHERE parse_status = 'PARSED'
    ) AS parsed_rows,
    COUNT(*) FILTER (
        WHERE parse_status = 'PARSE_ERROR'
    ) AS parse_error_rows,
    COUNT(*) FILTER (
        WHERE parse_status = 'PARSED'
          AND (order_id IS NULL OR BTRIM(order_id) = '')
    ) AS parsed_but_missing_order_id,
    COUNT(*) FILTER (
        WHERE parse_status = 'PARSED'
          AND total_amount_minor < 0
    ) AS parsed_but_negative_amount_rows
FROM parsed_orders
WHERE batch_id = :batch_id;
```

This query never assumes `PARSE_ERROR` rows can be checked for numeric range; when unparseable, the range rule itself is **not evaluable**. If `parse_status` has unexpected values or `NULL`, monitor **pipeline state integrity** so rows never vanish from counts.

**Note:** `:batch_id` and `:...` parameters in these SQL snippets are passed by the application/driver; PostgreSQL does not define them automatically.

### 8.2. Record-Level Classification with a Reference-Readiness Guard

Assume the contract confirms: `order_id` and `total_amount_minor` are required; order total is non-negative; registered customers require `customer_id`; status must belong to the code table matching `source_system`, `code_set_version`, and `occurred_on`. After persisting individual rule outcomes, an **illustrative composite decision** can be computed:

```sql
WITH assessed AS (
    SELECT
        o.batch_id,
        o.raw_row_id,
        o.order_id,
        CASE
            WHEN o.parse_status <> 'PARSED'
              OR o.parse_status IS NULL
                THEN 'UNREADABLE'
            WHEN o.order_id IS NULL OR BTRIM(o.order_id) = ''
                THEN 'REJECTED'
            WHEN o.total_amount_minor IS NULL
                THEN 'REJECTED'
            WHEN o.total_amount_minor < 0
                THEN 'REJECTED'
            WHEN o.order_status IS NULL OR BTRIM(o.order_status) = ''
                THEN 'REJECTED'
            WHEN o.customer_type IS NOT NULL
             AND o.customer_type NOT IN ('REGISTERED', 'GUEST')
                THEN 'REJECTED'
            WHEN o.customer_type IS NULL
                THEN 'UNDETERMINED'
            WHEN o.customer_type = 'REGISTERED'
             AND (o.customer_id IS NULL OR BTRIM(o.customer_id) = '')
                THEN 'REJECTED'
            WHEN o.source_system IS NULL
              OR o.code_set_version IS NULL
              OR o.occurred_on IS NULL
                THEN 'UNDETERMINED'
            WHEN r.is_ready IS DISTINCT FROM TRUE
                THEN 'UNDETERMINED'
            WHEN NOT EXISTS (
                SELECT 1
                FROM ref_status_codes AS c
                WHERE c.source_system = o.source_system
                  AND c.code_set_version = o.code_set_version
                  AND c.code = o.order_status
                  AND o.occurred_on >= c.valid_from
                  AND (
                      c.valid_to IS NULL
                      OR o.occurred_on < c.valid_to
                  )
            ) THEN 'REJECTED'
            ELSE 'ACCEPTED'
        END AS decision
    FROM parsed_orders AS o
    LEFT JOIN dq_reference_readiness AS r
      ON r.batch_id = o.batch_id
     AND r.source_system = o.source_system
     AND r.code_set_version = o.code_set_version
    WHERE o.batch_id = :batch_id
)
SELECT batch_id, raw_row_id, order_id, decision
FROM assessed
ORDER BY raw_row_id;
```

**Limitations to keep in mind:**

1. The query applies **precedence ordering** to emit a single composite label. Once one confirmed failure matches, it outputs `REJECTED` even if later rules lack evidence; persist **per-rule outcomes** whenever investigating multiple errors on the same record.
2. Never treat missing `code_set_version` or an unsynced code table as a **bad code**. Here `UNDETERMINED` awaits evidence; if `code_set_version` is required by contract, track an **independent completeness rule** failing on it.
3. `is_ready = true` is trustworthy only when verified against manifests/code sets **for the exact source, version, and time window**. Mere presence of rows in a reference table does not prove completeness.
4. `LEFT JOIN` can **multiply rows** if readiness keys duplicate. Add unique constraints and validate reference tables before consuming results.
5. `occurred_on` is already a `date` built by the parse layer. **Never** coerce a bad date string into a fake date to pass rules.
6. `ACCEPTED` here covers **only the rules listed in the query**—it does not prove payment capture or overall dataset accuracy, uniqueness, or batch completeness.

### 8.3. Monitoring Two-Tier Rates with SQL

```sql
WITH sample AS (
    SELECT
        COUNT(*) AS received_rows,
        COUNT(*) FILTER (WHERE parse_status = 'PARSED') AS parsed_rows,
        COUNT(*) FILTER (WHERE parse_status = 'PARSE_ERROR')
            AS parse_error_rows
    FROM parsed_orders
    WHERE batch_id = :batch_id
)
SELECT
    received_rows,
    parsed_rows,
    parse_error_rows,
    ROUND(
        parsed_rows::numeric / NULLIF(received_rows, 0), 4
    ) AS parse_success_rate
FROM sample;
```

To measure `ACCEPTED/REJECTED/UNDETERMINED` shares, materialize `dq_record_decisions` keyed by `run_id + raw_row_id + acceptance_policy_version` from Section 8.2, ensuring one decision per record per version in a batch:

```sql
SELECT
    COUNT(*) AS records_with_decision,
    COUNT(*) FILTER (WHERE decision = 'UNREADABLE') AS unreadable,
    COUNT(*) FILTER (WHERE decision = 'REJECTED') AS rejected,
    COUNT(*) FILTER (WHERE decision = 'UNDETERMINED') AS undetermined,
    COUNT(*) FILTER (WHERE decision = 'ACCEPTED') AS accepted,
    ROUND(
        COUNT(*) FILTER (WHERE decision = 'ACCEPTED')::numeric
        / NULLIF(
            COUNT(*) FILTER (
                WHERE decision IN ('ACCEPTED', 'REJECTED')
            ), 0
        ), 4
    ) AS accepted_among_decided
FROM dq_record_decisions
WHERE run_id = :run_id;
```

`accepted_among_decided` **is not** the acceptance rate across the entire source. Reconcile `received_rows` against the input manifest and check for `raw_row_id`s **missing a decision**. `COUNT(*)` on the result table never proves every record was evaluated: records could drop prior to persistence.

### 8.4. Checking State Transitions: Valid Code, Invalid Sequence

Consider an event log `order_status_events` with `source_system, order_id, event_seq, order_status`. A code may belong to the **allowed code set** while violating workflow order relative to the prior state. Under an *illustrative model*:

```text
CREATED -> PAID
CREATED -> CANCELLED
PAID    -> SHIPPED
```

A preliminary check:

```sql
WITH ordered_events AS (
    SELECT
        source_system,
        order_id,
        event_seq,
        order_status,
        LAG(order_status) OVER (
            PARTITION BY source_system, order_id
            ORDER BY event_seq
        ) AS previous_status
    FROM order_status_events
)
SELECT
    source_system, order_id, event_seq,
    previous_status, order_status,
    CASE
        WHEN previous_status IS NULL THEN 'INSUFFICIENT_DATA'
        WHEN previous_status = 'CREATED'
         AND order_status IN ('PAID', 'CANCELLED') THEN 'PASS'
        WHEN previous_status = 'PAID'
         AND order_status = 'SHIPPED' THEN 'PASS'
        ELSE 'FAIL'
    END AS transition_result
FROM ordered_events;
```

This query is **purely illustrative**. It assumes `event_seq` uniquely orders events, initial events are never missing, and exactly these three transitions are approved. Real pipelines must handle retries, late events, cancellations/refunds, duplicate versions, missing initial events, and broader workflow branches. If `previous_status IS NULL` due to incomplete history, never mark sequence as passing or failing. Run transition rules only after verifying sequences, sources, and policies.

## 9. Java 17: Separating Parseable from Business-Accepted

The Java 17 class below takes **raw fields** of an order, validates `total_amount_minor` as a decimal integer without exponents fitting in `long`, and checks business domains and conditional customer IDs. `approvedStatusCodes` is passed by the caller **only after completeness is confirmed**:

```java
import java.util.Objects;
import java.util.Set;
import java.util.regex.Pattern;

public final class OrderIntakeAssessment {
    public enum Decision {
        UNREADABLE, REJECTED, UNDETERMINED, ACCEPTED
    }

    public record RawOrder(
        String rawRowId,
        String orderId,
        String sourceSystem,
        String rawAmountMinor,
        String orderStatus,
        String customerType,
        String customerId
    ) {}

    public record Assessment(
        Decision decision,
        String reasonCode,
        Long parsedAmountMinor
    ) {}

    // Matches illustrative contract: decimal integer, minus sign allowed.
    private static final Pattern DECIMAL_INTEGER =
        Pattern.compile("-?[0-9]+");

    public static Assessment assess(
        RawOrder order,
        Set<String> approvedStatusCodes,
        boolean referenceReady
    ) {
        Objects.requireNonNull(order, "order");
        Objects.requireNonNull(approvedStatusCodes, "approvedStatusCodes");

        // Parsing: missing amount differs from unparseable text.
        if (blank(order.rawAmountMinor())) {
            return new Assessment(
                Decision.REJECTED, "REQUIRED_AMOUNT_MISSING", null
            );
        }
        if (!DECIMAL_INTEGER.matcher(order.rawAmountMinor()).matches()) {
            return new Assessment(
                Decision.UNREADABLE, "AMOUNT_NOT_DECIMAL_INTEGER", null
            );
        }

        long amount;
        try {
            amount = Long.parseLong(order.rawAmountMinor());
        } catch (NumberFormatException e) {
            return new Assessment(
                Decision.UNREADABLE, "AMOUNT_OUT_OF_LONG_RANGE", null
            );
        }

        if (blank(order.orderId())) {
            return new Assessment(
                Decision.REJECTED, "REQUIRED_ORDER_ID_MISSING", amount
            );
        }
        if (amount < 0L) {
            return new Assessment(
                Decision.REJECTED, "NEGATIVE_ORDER_AMOUNT", amount
            );
        }
        if (blank(order.orderStatus())) {
            return new Assessment(
                Decision.REJECTED, "REQUIRED_ORDER_STATUS_MISSING", amount
            );
        }
        if (order.customerType() != null
                && !Set.of("REGISTERED", "GUEST")
                    .contains(order.customerType())) {
            return new Assessment(
                Decision.REJECTED, "CUSTOMER_TYPE_NOT_ALLOWED", amount
            );
        }
        if (order.customerType() == null) {
            return new Assessment(
                Decision.UNDETERMINED, "CUSTOMER_TYPE_UNKNOWN", amount
            );
        }
        if ("REGISTERED".equals(order.customerType())
                && blank(order.customerId())) {
            return new Assessment(
                Decision.REJECTED, "REGISTERED_CUSTOMER_ID_MISSING", amount
            );
        }
        if (blank(order.sourceSystem()) || !referenceReady) {
            return new Assessment(
                Decision.UNDETERMINED, "STATUS_REFERENCE_NOT_READY", amount
            );
        }
        if (!approvedStatusCodes.contains(order.orderStatus())) {
            return new Assessment(
                Decision.REJECTED, "STATUS_CODE_NOT_APPROVED", amount
            );
        }
        return new Assessment(
            Decision.ACCEPTED, "CHECKED_RULES_PASSED", amount
        );
    }

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }
}
```

**Limitations of this Java example:**

- `approvedStatusCodes` is pre-selected by the caller for **source, version, and effective date**; `referenceReady` requires manifest/watermark evidence. Without evidence, never default it to `true` or flag absent codes as wrong.
- This returns a **first-failing composite verdict**. Production systems should return a **list of per-rule results** so an order missing `customer_id` and carrying a bad status does not hide one error.
- `RawOrder` omits transaction date; versioned lookup in production requires `occurred_on`, strict **calendar parsing** via `LocalDate.parse`, and passing the date into code-set lookup.
- Only integer strings like `"-123"` or `"123"` are accepted. If whitespace or `+` signs are permitted, define explicit normalization/version rules; never silently trim or shift locales.
- `Long.parseLong` fails on overflow; that is a conversion error for the **chosen target type**, not proof the source is wrong if the contract permits larger values—adjust target type/rules rather than truncating.
- Single-record checks cannot validate uniqueness, source-wide completeness, invoice accuracy, cross-table contradictions, or SLA; those require dataset SQL, reference sources, and pipeline monitoring.

### 9.1. Practicing Test Cases

| Input | Expected | Reason |
| --- | --- | --- |
| `rawAmountMinor = "125000"`, approved status, required fields present | `ACCEPTED` | All rules in this example pass. |
| `rawAmountMinor = "-1"` | `REJECTED` | Parseable, yet negative total. |
| `rawAmountMinor = "abc"` | `UNREADABLE` | Not a decimal integer per contract. |
| `rawAmountMinor = "1e3"` | `UNREADABLE` | Scientific notation disallowed by example contract. |
| `rawAmountMinor = null` | `REJECTED` | Required amount missing, distinct from unparseable `'abc'`. |
| `orderId = ""` with valid amount | `REJECTED` | Required order ID missing. |
| `customerType = REGISTERED`, `customerId = null` | `REJECTED` | Conditional customer-ID requirement. |
| `customerType = GUEST`, `customerId = null`, other rules pass | `ACCEPTED` | Exempt from customer ID per scope; other rules still apply. |
| Code set not verified ready | `UNDETERMINED` | Insufficient evidence for membership. |
| Code absent from verified-complete set | `REJECTED` | Outside approved code set in scope. |

### 9.2. Adding Strict Calendar Date Parsing

Never rely on regex alone for dates. Java:

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;

public class StrictDateExample {
    static LocalDate parseEventDate(String raw) {
        try {
            return LocalDate.parse(raw, DateTimeFormatter.ISO_LOCAL_DATE);
        } catch (DateTimeParseException ex) {
            throw new IllegalArgumentException(
                "INVALID_CALENDAR_DATE: " + raw, ex
            );
        }
    }
}
```

`2026-02-30` is not a valid calendar date, so never "adjust" it into March and pass the record. On parse failure, record the error code and retain the raw value securely for upstream correction.

## 10. Root-Cause Classification and Pipeline Handling

| Finding Type | Readable? | Required Evidence | Appropriate Response |
| --- | --- | --- | --- |
| Malformed JSON/CSV or unparseable numeric type | No at that layer | Raw payload, schema, parser version | Record `PARSE_ERROR`, quarantine, check format/source; never count as range `PASS`. |
| Missing required field | Record may be readable | Field contract, applicability scope | `FAIL` completeness rule; fix source / quarantine. |
| Value outside confirmed range | Yes | Bounds, unit, rule version, context | `FAIL` validity rule; never clamp to bounds to "fix" data. |
| Code absent from verified-complete code set | Yes | Code set, version, source, effective window | `FAIL`, reconcile with producer and update under approval if policy changed. |
| Code absent while code set unsynced | Yes | Reference manifest/watermark | `INSUFFICIENT_DATA`, retry/recheck, monitor readiness. |
| Status in code set yet invalid workflow sequence | Yes | Complete event history, order, valid transitions | `FAIL` workflow rule once evidence suffices. |
| Payment unverified due to lagging feed | Yes | `as_of` timestamp, watermark, SLA | `INSUFFICIENT_DATA` on reconciliation rule; `FAIL` SLA rule if overdue. |
| Record never arrived | No payload to parse | Manifest / expected key list | Batch-level completeness/freshness rule; never count as `PASS`. |

**Handling principles:** Retain raw input, `parse_status`, `run_id`, `raw_row_id`, `rule_id`, version, `reason_code`, evidence source, timestamps, impact, and owner. When quarantining, enforce source remediation or **idempotent** replay. Never exclude unreadable records from denominators and present the remainder as the full source.

### 10.1. Evidence for a Single Evaluation Result

```yaml
run_id: "dq-20261210-1000"
batch_id: "orders-20261210-10"
raw_row_id: "ingest-raw-00428"
source_system: "WEB_A"
parse_status: "PARSED"
rule_id: "ORDER_AMOUNT_NON_NEGATIVE"
rule_version: "1.0"
rule_outcome: "FAIL"
reason_code: "NEGATIVE_ORDER_AMOUNT"
observed_value: "-500"
unit: "minor_currency_unit"
evaluated_at: "2026-12-10T10:00:00+07:00"
execution_status: "SUCCEEDED"
owner: "order-data-producer"
```

This is an **illustrative format**, not a mandatory schema. In real systems, avoid logging personal data or sensitive raw payloads unnecessarily; store raw material under security and access policies.

### 10.2. Monitoring False Positives and False Negatives

An overly strict rule causes **false positives**:

- Allowing only `total_amount_minor > 0` when zero-value orders are valid by policy.
- Rejecting `RETURNED` because the local code table is on an outdated version.
- Forbidding negative numbers on **all** adjustment types, including signed refunds.

An overly loose rule causes **false negatives**:

- Requiring only successful parse without domain/exception checks.
- Automatically admitting any new status code observed in data.
- Checking `NOT IN` without catching `NULL` under SQL three-valued logic.
- Checking only loaded rows without catching lost sources/batches.

When an independently labeled ground-truth dataset exists, compute `TP/FP/FN/TN` and **precision/recall**, restricted strictly to **labeled, in-scope records**. Report unlabeled counts and check coverage; never pass alert precision off as overall data accuracy.

## 11. Hands-on Exercises

### Exercise 1 — Distinguishing Readable vs. Valid

Under a contract where `total_amount_minor` is a **decimal integer** order total, required and non-negative:

| Raw Value | Type-Convertible? | Conclusion |
| --- | --- | --- |
| `"25000"` | Yes | `PASS` type/range; other rules still needed. |
| `"-1"` | Yes | `FAIL` range; non-negativity violated. |
| `"0"` | Yes | `PASS` range if zero is allowed. |
| `"abc"` | No | `PARSE_ERROR`; range cannot be evaluated. |
| `"1e3"` | No under example contract | `PARSE_ERROR`, even though other numeric parsers understand it. |
| `NULL` | No value | `FAIL` required-field rule; range cannot be evaluated. |
| `"999999999999999999999"` | No in `long` | `PARSE_ERROR` for target type; check whether source schema permits larger numbers. |

**Question:** If the target type changes from `long` to `BigInteger`, can the last value be read? **Yes**, with the right parser, yet you must still assess type contracts, business bounds, and target storage capacity. Changing type alters **parseability**, not automatically business validity.

### Exercise 2 — Code Sets and Effective Timing

Source `WEB_A` adds `RETURNED` effective **2026-12-01**. Evaluate:

1. Order on 2026-11-30 carrying `RETURNED`; code table confirmed complete, non-retroactive.
2. Order on 2026-12-01 carrying `RETURNED`; matching contract version.
3. Order on 2026-12-05 carrying `RETURNED`; local reference table not yet synced.

**Answer:** (1) `FAIL` code-set rule; (2) `PASS` if other conditions hold; (3) `INSUFFICIENT_DATA` for membership, awaiting evidence. All three read the string `RETURNED` cleanly.

### Exercise 3 — Computing Metrics with Accurate Denominators

A batch manifest expects **5,000** records. The system receives **4,900**, of which 50 fail parsing. Among the **4,850** parsed records: `ACCEPTED = 4,500`, `REJECTED = 200`, `UNDETERMINED = 150`.

Compute: arrival coverage, parse success rate, acceptance decision coverage, acceptance rate among decided, and confirmed reject rate among parsed.

**Answer:**

```text
arrival_coverage  = 4,900 / 5,000 = 98.00%
parse_success_rate = 4,850 / 4,900 ≈ 98.98%
decision_coverage = (4,500 + 200) / 4,850 ≈ 96.91%
accepted_among_decided = 4,500 / 4,700 ≈ 95.74%
confirmed_reject_rate_on_parsed = 200 / 4,850 ≈ 4.12%
```

You cannot claim "95.74% of all 5,000 records are business-accepted": 100 never arrived, 50 failed parsing, and 150 await evidence.

### Exercise 4 — SQL/Java Implementation and Catching Design Bugs

1. Add independent `ORDER_STATUS_REQUIRED` and `ORDER_STATUS_ALLOWED_SET` rules. Test `NULL` and unknown statuses when the code table is ready vs. unready.
2. Add `occurred_on` to Java's `RawOrder` and parse strictly with `LocalDate.parse`; test `2026-02-28` and `2026-02-30`.
3. Enforce `customer_type = REGISTERED ⇒ customer_id` mandatory; keep `GUEST` out of scope for the customer-ID rule.
4. Add tests ensuring **one record can produce multiple findings** rather than returning only the first cause. Attach `rule_id` and `reason_code` per rule.
5. Simulate a batch containing only unparseable JSON: confirm the dashboard reports `parse_success_rate = 0%` and **does not** report "100% of parsed orders passed."
6. Create a `PAID` record whose payment source lacks a sufficient watermark. Emit `INSUFFICIENT_DATA` rather than `PASS` or `FAIL` on the reconciliation rule.

### Exercise 5 — True/False Statements

| Statement | True/False | Explanation |
| --- | --- | --- |
| "Valid JSON syntax means data is valid for the business." | **False** | It can still violate schema, ranges, code sets, or semantics. |
| "A negative number can parse cleanly as an integer." | **True** | Parseability does not prove acceptance for the field in question. |
| "Date regex `YYYY-MM-DD` guarantees a real calendar date." | **False** | `2026-02-30` matches the shape yet is not a valid date. |
| "An unfamiliar code in an unsynced code set is always a definite business error." | **False** | A complete reference source is required to conclude failure. |
| "`NULL` in a required field can be a completeness `FAIL`." | **True** | Not every `NULL` is merely waiting. |
| "Raw landing may store failing records for debugging while curated rejects them." | **True** | Acceptance depends on **tier and intended use**. |
| "Seeing no failing records in curated tables proves ingestion lost no records." | **False** | Requires manifest, input counts, and rejected cohorts. |
| "The same code can be accepted differently across sources and dates." | **True** | Depends on version/effective window and confirmed policies. |

## 12. Key Takeaways

- **Readability** covers decoding, syntax, and type conversion; **business acceptance** requires satisfying **domain, semantic, scope, temporal, and evidence** rules. Never conflate the two.
- Store **parse failures**, **schema/completeness/validity violations**, **insufficient-evidence cases**, and **execution status** separately. Never equate missing reference data with bad records, or clean parsing with acceptance.
- **Parse rate**, **ingest coverage**, **accepted among decided**, and **decision coverage** have distinct denominators; clean numbers over loaded subsets never prove whole-source completeness.
- Combine **data profiling, SQL/Java, versioned code sets, boundary tests, watermark-checked reference tables, quarantine, replay, and pipeline monitoring**. Even after data is readable and passes validity rules, still check accuracy, consistency, uniqueness, completeness, and timeliness for the intended use.
