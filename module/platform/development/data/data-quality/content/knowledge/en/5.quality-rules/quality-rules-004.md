# Separating Structural, Representation, and Business Errors

In **DATA_QUALITY**, a message like “invalid record” is usually too vague to help operators resolve issues. A single amount field can suffer from three distinct problems: **the field is absent from the payload**, **the value is a string that cannot be parsed as a number**, or **the parsed value violates a business rule**. Each category requires different rules, handling, and owners.

This lesson in the **Quality Rules** chapter shows how to design a three-layer check pipeline—**structure → representation → business**—implement checks in PostgreSQL and Java 17, and persist outcomes to assess data quality across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. Separating error layers makes data profiling more accurate, stops errors from propagating downstream, and shortens investigation time.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish **structural (schema) errors**, **representation (encoding/parsing) errors**, and **business (semantic) errors**.
2. Classify defects against a **data contract** and identify cases requiring additional classification such as missing data, factual inaccuracy, or duplicate keys.
3. Design rules in conditional order, ensuring **data is never cast before verification**.
4. Record **PASS, FAIL, UNKNOWN, and NOT_APPLICABLE** at the proper layer to avoid miscounting defects or skewing denominators.
5. Write PostgreSQL and Java examples to detect layer-specific errors and route records appropriately.
6. Establish monitoring metrics, remediation principles, evidence-retention policies, and classification exercises.

## 2. Three check layers answer three questions

| Layer | Question | Typical examples | Action needed |
|---|---|---|---|
| **Structure** | Does the record have the shape, fields, and data types required by the **input contract**? | Missing mandatory key; field requires JSON string but arrived as JSON number; payload is not an object | Check schema, version, fields/types; retain raw record unprocessed |
| **Representation** | Is the present content **encoded/written in a parseable, normalizable form** per convention? | Numeric string contains letter O instead of digit 0; non-existent calendar date; encoding corruption; unsupported separator | Verify grammar, parser, charset, locale, unit, and normalization policy |
| **Business** | Do the interpreted values **satisfy domain rules and cross-field relationships**? | Negative amount; PAID order missing customer ID; currency outside allowed set; invalid state transition | Check business conditions, reference data, rule version, and owner |

**Evaluation order matters:** parse field contents only after required structure holds; evaluate business rules only after representation is deterministically understood.

However, these layers are **a way to organize rules**, not three independent quality dimensions replacing the classic six. Structural errors can cause missing data; representation errors usually relate to validity; business errors can belong to validity, consistency, or accuracy depending on evidence. Passing all three internal check layers does not imply **accuracy**.

## 3. Starting from a concrete data contract

Suppose the system receives order events as **JSON objects**. To clearly illustrate the three layers, input contract **version 1** defines:

| Field | Structurally required? | JSON type | Representation convention | Business rule |
|---|---|---|---|---|
| **order_id** | Yes | string | Starts with O-, followed by at least 3 digits | Must be unique within the defined transaction scope |
| **amount_vnd** | Yes | string | String integer of up to 15 digits; optional leading minus sign | Parsed value **>= 0** |
| **currency** | Yes | string | Exactly 3 uppercase ASCII letters A–Z | This stream accepts only **VND** |
| **status** | Yes | string | Uppercase letters A–Z only | Must be in **PAID, PENDING, CANCELLED** |
| **customer_id** | No | string or JSON null | Allowed to be absent | **Must have a value** when status = PAID |

**Contract design note:** `amount_vnd` is defined as a **JSON string** even though it represents an integer. This is common in APIs or staging feeds that preserve raw representation. If a real system expects a **JSON number**, a string payload becomes a structural error. Error classification always depends on the **contract**, not personal preference of rule authors.

Similarly, in this example `customer_id` is **schematically optional** yet **conditionally mandatory by business rules**. If the contract changed to “every event must have a non-null `customer_id`,” the same omission would classify under structure or completeness. What matters is locking down conventions before computing metrics.

Example record passing all defined rules:

~~~json
{
  "order_id": "O-101",
  "amount_vnd": "120000",
  "currency": "VND",
  "status": "PAID",
  "customer_id": "C01"
}
~~~

## 4. Structure layer: validating shape and schema contract

**Structural errors** occur when the system **lacks the required components to interpret the data**. For JSON objects, checks can include:

- Payload is an object rather than an array, string, or null.
- Mandatory keys **order_id, amount_vnd, currency, status** are present.
- Each key's JSON type matches the contract: **string**, not number, boolean, object, or array.
- Optional attributes, if present, match their specified types, including JSON null handling.
- Received schema version is supported by the pipeline; extra fields are either forbidden or permitted to be ignored.

Example **completely missing the `amount_vnd` key**:

~~~json
{
  "order_id": "O-102",
  "currency": "VND",
  "status": "PAID",
  "customer_id": "C02"
}
~~~

Example **wrong JSON type**: amount is a number instead of a string under contract V1.

~~~json
{
  "order_id": "O-103",
  "amount_vnd": 120000,
  "currency": "VND",
  "status": "PAID",
  "customer_id": "C03"
}
~~~

Neither event above **enters representation or business checks for `amount_vnd`**. Never label a missing field as “negative amount” or force-cast a value and report that all rules passed.

**Distinguish two counts:** omitting a **mandatory key** per schema is a structural violation; a present key with a **null/empty value** may be a **completeness** violation or conditional business error depending on the contract. Do not treat them as identical when root causes and fixes differ.

### 4.1. Potentially confusing cases

**Extra fields:** an unlisted field might be allowed for extensibility or rejected under a strict schema. Define this policy explicitly.

**Renamed fields:** a source emitting `amount` instead of `amount_vnd` triggers a missing mandatory field. Negotiate schema versions; never guess and auto-map without an approved mapping.

**Empty string values:** valid JSON string type, yet invalid representation or missing semantics. Classification depends on content mandatory rules; do not lump it into missing **key** errors.

**Duplicated events:** each payload may satisfy the schema, yet the collection contains duplicates. This is a dataset-level uniqueness failure, not a JSON shape error.

## 5. Representation layer: verifying parseability and normalization

Once structure passes, verify that **character strings can be interpreted deterministically**. Under the sample contract:

- `order_id` must match **O-** followed by at least three ASCII digits.
- `amount_vnd` must match **-?[0-9]{1,15}**; syntax permits a minus sign, while rejecting negative numbers is a **business rule**.
- `currency` must contain exactly three uppercase A–Z letters.
- `status` must consist only of uppercase A–Z letters.

Example with all keys present and valid JSON types, yet an unparseable amount string:

~~~json
{
  "order_id": "O-104",
  "amount_vnd": "12O000",
  "currency": "VND",
  "status": "PAID",
  "customer_id": "C04"
}
~~~

The middle character is the **letter O** rather than the **digit 0**. This is a **representation error**. Never silently replace O with 0 because there is no proof the true value was 120000.

### 5.1. Representation does not equal business compliance

Common examples:

| Data | Representation question | Business question |
|---|---|---|
| amount_vnd = "-500" | Can the string parse into an integer? **Yes** | Is a negative amount allowed? **No**, per contract |
| currency = "USD" | Does it match three uppercase letters? **Yes** | Does a VND-only stream accept USD? **No** |
| amount_vnd = "1,200" | Does it match the chosen integer grammar? **No** | If commas are permitted by contract, determine whether they denote thousands or decimals |
| Date = "2026-02-30" | Looks ISO-like, but does a calendar parser accept it as valid? **No** | Cannot apply age or payment-deadline rules yet |
| Phone = "+849..." | Parses under an approved standard? | Does it actually belong to the customer? Needs verification source |

**Regex checks only string shape**, not whether a value makes sense or matches reality. For **dates/times**, use strict parsers (e.g., Java `DateTimeFormatter` with `ResolverStyle.STRICT`, or equivalent calendar APIs) to reject impossible dates; date regex is only a preliminary check. For amounts, clarify **units**, **locale**, separators, and numeric type bounds before casting.

### 5.2. Normalization: when is automatic cleanup allowed?

A normalization step can be **safe** within an approved contract—for instance, trimming leading/trailing spaces on codes defined without whitespace, or uppercasing currency codes when a provider accepts lowercase.

Conversely, turning **1,200** into **1200** can be wrong if the source uses comma decimals to mean **1.2**. Similarly, auto-fixing phone numbers, shifting time zones, or swapping lookalike characters can alter meaning.

The pipeline should retain three audit artifacts:

1. **raw_value:** original value for traceability.
2. **normalized_value:** value after the defined transformation.
3. **normalization_rule_id/version:** which rule transformed it, why, and whether information was lost.

Pass `normalized_value` into business evaluation only when the transformation is verified and permitted. Otherwise, record a representation error for the source to fix.

## 6. Business layer: validating domain semantics

After successful parsing, **business errors** violate domain constraints:

- **Negative** amount on a stream accepting only `amount_vnd >= 0`.
- Currency **USD**, though validly represented, is outside the allowed set **{VND}**.
- Status **REFUNDED** is a valid uppercase string yet outside this contract's **PAID / PENDING / CANCELLED** enum.
- A **PAID** event lacks a real `customer_id`.
- Duplicate `order_id` across records within a **uniqueness** scope; this requires inspecting multiple records.
- Stored total mismatches reconciliation documents; this requires a **trusted reference source** and pertains to **accuracy**.

Example negative amount:

~~~json
{
  "order_id": "O-105",
  "amount_vnd": "-500",
  "currency": "VND",
  "status": "PAID",
  "customer_id": "C05"
}
~~~

The string `"-500"` **matches integer grammar**, yet after conversion to `-500` it **violates the invariant `amount_vnd >= 0`**. Labeling it a representation error routes the ticket to the wrong team (the parser owners).

Example conditionally missing data:

~~~json
{
  "order_id": "O-107",
  "amount_vnd": "120000",
  "currency": "VND",
  "status": "PAID",
  "customer_id": null
}
~~~

`customer_id` is optional and `null` is allowed by schema, so it **passes structure**. However, a `PAID` event requires a customer ID, so it **fails conditional completeness at the business layer**.

**Do not equate business-rule violations with factual inaccuracy:** a valid, policy-compliant product price can still disagree with the real invoice; assessing accuracy requires documents or independent verification. Conversely, a rare outlier in a distribution is not automatically a business error.

## 7. Sample dataset: one batch, three error layers

The eight JSON events below each carry a pipeline-assigned `event_id` for traceability; `event_id` is pipeline metadata, outside the payload contract:

| event_id | Difference from valid event | First layer detecting an issue |
|---|---|---|
| **R1** | O-101, amount "120000", VND, PAID, customer C01 | **PASS** |
| **R2** | Missing key `amount_vnd` | **STRUCTURE** |
| **R3** | `amount_vnd` is JSON number 120000 | **STRUCTURE** |
| **R4** | `amount_vnd` is string "12O000" | **REPRESENTATION** |
| **R5** | `amount_vnd` is string "-500" | **BUSINESS** |
| **R6** | currency = "USD" | **BUSINESS** |
| **R7** | status = "PAID", customer_id = null | **BUSINESS** |
| **R8** | status = "REFUNDED" outside allowed enum | **BUSINESS** |

In this example:

- **6/8** records pass structure checks; **2/8** fail.
- Out of **6** records structurally eligible for representation checks, **5/6** pass; **1/6** fails representation.
- Out of **5** records eligible for business checks, **1/5** passes; **4/5** fail business rules.
- **1/8** records pass **all three layers**. This is the end-to-end pipeline pass rate under example conventions; it does not replace granular quality metrics.

The changing denominators **are intentional**. Never report “business pass rate is 1/8 = 12.5%” and claim business rules were evaluated on all eight events: three events **lacked eligible data** for those checks.

### 7.1. A single record can hold multiple violations

A payload with both a negative amount and currency USD can record **two business failures** if fields parsed independently. But with `amount_vnd = "12O000"`, the `amount >= 0` check **cannot be evaluated**. When reporting:

- **primary_stage:** the first failing layer, used for routing remediation.
- **rule_outcomes:** detailed per-rule outcomes; checks depending on failed fields can be **UNKNOWN / SKIPPED_DEPENDENCY**.
- **reason_code:** specific cause, avoiding generic labels like “INVALID.”

Never emit a “negative amount” error for an unparseable string; likewise, never assume downstream skipped rules implicitly PASSED.

## 8. Designing a rule catalog and dependency graph

A rule set should be documented as a verifiable contract:

| Rule ID | Layer | PASS condition | Dependency |
|---|---|---|---|
| **STR-001** | Structure | Payload is a JSON object with all four required keys | Payload present |
| **STR-002** | Structure | Four required fields are strings; optional `customer_id` is string/null | STR-001 |
| **REP-001** | Representation | `order_id` matches O- followed by at least three digits | STR-002, field `order_id` |
| **REP-002** | Representation | `amount_vnd` matches string integer up to 15 digits, optional minus | STR-002, field `amount_vnd` |
| **REP-003** | Representation | `currency` is three uppercase letters; `status` is uppercase letters | STR-002, respective fields |
| **BUS-001** | Business | Parsed amount >= 0 | REP-002 |
| **BUS-002** | Business | `currency = VND` | REP-003 |
| **BUS-003** | Business | `status` in PAID/PENDING/CANCELLED | REP-003 |
| **BUS-004** | Business | If `status = PAID`, `customer_id` is populated | BUS-003, `customer_id` |
| **BUS-005** | Business, multi-record | `order_id` is unique within defined scope | REP-001 and comparison key set |

Each rule also needs **owner, severity, action, expected input version, rule_version**, and applicability conditions. In particular, BUS-005 must specify **uniqueness scope**: within a batch, a day, or across all history. An `order_id` appearing once per day can still be duplicated **globally**.

You do not need every field to pass before evaluating **independent** fields: for example, if `amount` fails to parse while `currency` has the right type, `currency` format checks can still run. For an overall “all-layers pass” KPI, define consistent aggregation rules and separate root failures from skipped checks.

## 9. PostgreSQL practice: layered JSON validation

The self-contained **PostgreSQL** example below illustrates layered checks. Structure uses `jsonb_typeof` and key-existence operators; representation uses the regex patterns defined above; business casts values **only after** representation passes.

To make casting to **bigint** safe in this illustration, REP-002 restricts strings to 1–15 digits with an optional minus sign, well within `bigint` bounds. Real systems handling larger numbers must verify length/bounds and choose an appropriate numeric type before casting.

~~~sql
WITH raw_events (event_id, payload) AS (
    VALUES
        ('R1', '{"order_id":"O-101","amount_vnd":"120000",
                  "currency":"VND","status":"PAID","customer_id":"C01"}'::jsonb),
        ('R2', '{"order_id":"O-102",
                  "currency":"VND","status":"PAID","customer_id":"C02"}'::jsonb),
        ('R3', '{"order_id":"O-103","amount_vnd":120000,
                  "currency":"VND","status":"PAID","customer_id":"C03"}'::jsonb),
        ('R4', '{"order_id":"O-104","amount_vnd":"12O000",
                  "currency":"VND","status":"PAID","customer_id":"C04"}'::jsonb),
        ('R5', '{"order_id":"O-105","amount_vnd":"-500",
                  "currency":"VND","status":"PAID","customer_id":"C05"}'::jsonb),
        ('R6', '{"order_id":"O-106","amount_vnd":"120000",
                  "currency":"USD","status":"PAID","customer_id":"C06"}'::jsonb),
        ('R7', '{"order_id":"O-107","amount_vnd":"120000",
                  "currency":"VND","status":"PAID","customer_id":null}'::jsonb),
        ('R8', '{"order_id":"O-108","amount_vnd":"120000",
                  "currency":"VND","status":"REFUNDED","customer_id":"C08"}'::jsonb)
),
structural AS (
    SELECT
        event_id, payload,
        CASE WHEN jsonb_typeof(payload) = 'object' THEN
            payload ?& ARRAY['order_id', 'amount_vnd', 'currency', 'status']
            AND jsonb_typeof(payload -> 'order_id') = 'string'
            AND jsonb_typeof(payload -> 'amount_vnd') = 'string'
            AND jsonb_typeof(payload -> 'currency') = 'string'
            AND jsonb_typeof(payload -> 'status') = 'string'
            AND (
                NOT (payload ? 'customer_id')
                OR jsonb_typeof(payload -> 'customer_id')
                    IN ('string', 'null')
            )
        ELSE FALSE END AS structure_ok
    FROM raw_events
),
represented AS (
    SELECT
        *,
        CASE WHEN structure_ok IS TRUE THEN
            ((payload ->> 'order_id') ~ '^O-[0-9]{3,}$')
            AND ((payload ->> 'amount_vnd') ~ '^-?[0-9]{1,15}$')
            AND ((payload ->> 'currency') ~ '^[A-Z]{3}$')
            AND ((payload ->> 'status') ~ '^[A-Z]+$')
        ELSE NULL END AS representation_ok
    FROM structural
),
business AS (
    SELECT
        *,
        CASE WHEN representation_ok IS TRUE THEN
            ((payload ->> 'amount_vnd')::bigint >= 0)
            AND ((payload ->> 'currency') = 'VND')
            AND ((payload ->> 'status')
                IN ('PAID', 'PENDING', 'CANCELLED'))
            AND (
                (payload ->> 'status') <> 'PAID'
                OR NULLIF(BTRIM(payload ->> 'customer_id'), '') IS NOT NULL
            )
        ELSE NULL END AS business_ok
    FROM represented
)
SELECT
    event_id,
    structure_ok,
    representation_ok,
    business_ok,
    CASE
        WHEN structure_ok IS FALSE THEN 'STRUCTURE'
        WHEN representation_ok IS FALSE THEN 'REPRESENTATION'
        WHEN business_ok IS FALSE THEN 'BUSINESS'
        WHEN business_ok IS TRUE THEN 'PASS'
        ELSE 'UNKNOWN'
    END AS primary_stage
FROM business
ORDER BY event_id;
~~~

Expected output:

| event_id | structure_ok | representation_ok | business_ok | primary_stage |
|---|---|---|---|---|
| R1 | true | true | true | PASS |
| R2 | false | NULL | NULL | STRUCTURE |
| R3 | false | NULL | NULL | STRUCTURE |
| R4 | true | false | NULL | REPRESENTATION |
| R5 | true | true | false | BUSINESS |
| R6 | true | true | false | BUSINESS |
| R7 | true | true | false | BUSINESS |
| R8 | true | true | false | BUSINESS |

In this output, **NULL in `representation_ok` or `business_ok` means “not run because prerequisite failed,”** not evidence of passing or failing that layer. Per-layer metrics must exclude ineligible rows from that layer's denominator.

### 9.1. Aggregating counts and rates with accurate denominators

Keep the CTEs up through **business** from the query above and replace the final `SELECT` with:

~~~sql
SELECT
    COUNT(*) AS total_events,
    COUNT(*) FILTER (WHERE structure_ok IS TRUE) AS structure_pass,
    COUNT(*) FILTER (WHERE structure_ok IS FALSE) AS structure_fail,

    COUNT(*) FILTER (WHERE representation_ok IS NOT NULL)
        AS representation_eligible,
    COUNT(*) FILTER (WHERE representation_ok IS TRUE)
        AS representation_pass,
    COUNT(*) FILTER (WHERE representation_ok IS FALSE)
        AS representation_fail,

    COUNT(*) FILTER (WHERE business_ok IS NOT NULL)
        AS business_eligible,
    COUNT(*) FILTER (WHERE business_ok IS TRUE)
        AS business_pass,
    COUNT(*) FILTER (WHERE business_ok IS FALSE)
        AS business_fail,

    ROUND(100.0 * COUNT(*) FILTER (WHERE business_ok IS TRUE)
        / NULLIF(COUNT(*), 0), 2) AS end_to_end_pass_pct
FROM business;
~~~

Output: **total_events = 8, structure_pass = 6, structure_fail = 2, representation_eligible = 6, representation_pass = 5, representation_fail = 1, business_eligible = 5, business_pass = 1, business_fail = 4, end_to_end_pass_pct = 12.50**.

From these counts we compute:

| Metric | Numerator / denominator | Value |
|---|---|---:|
| Structure pass rate | 6 / 8 | **75.00%** |
| Representation pass rate **on eligible data** | 5 / 6 | **83.33%** |
| Business pass rate **on eligible data** | 1 / 5 | **20.00%** |
| End-to-end accepted event rate | 1 / 8 | **12.50%** |

**Never average the three layer rates** to synthesize an end-to-end rate: denominators differ and layers are dependent. Additionally, production systems must separately report **UNKNOWN** caused by missing reference data rather than relying only on `NULL` for dependency skips.

## 10. Java 17 practice: preserving error layers and reasons

Java can enforce the same contract on unparsed types before conversion. The example below uses `Map<String, Object>` representing a decoded JSON payload. Each returned record carries **stage** and **reason** so operators know where to act.

~~~java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

public final class LayeredOrderValidation {
    enum Stage { PASS, STRUCTURE, REPRESENTATION, BUSINESS }
    record Result(Stage stage, String reason) {}

    private static final List<String> REQUIRED =
        List.of("order_id", "amount_vnd", "currency", "status");

    private static final Pattern ORDER_ID =
        Pattern.compile("O-[0-9]{3,}");
    private static final Pattern AMOUNT =
        Pattern.compile("-?[0-9]{1,15}");
    private static final Pattern CURRENCY =
        Pattern.compile("[A-Z]{3}");
    private static final Pattern STATUS_FORMAT =
        Pattern.compile("[A-Z]+");

    static Result assess(Map<String, Object> payload) {
        if (payload == null) {
            return new Result(Stage.STRUCTURE, "NOT_OBJECT");
        }

        // Structure: mandatory keys must be strings.
        for (String key : REQUIRED) {
            if (!payload.containsKey(key)) {
                return new Result(Stage.STRUCTURE,
                    "MISSING_KEY:" + key);
            }
            if (!(payload.get(key) instanceof String)) {
                return new Result(Stage.STRUCTURE,
                    "WRONG_TYPE:" + key);
            }
        }

        Object customerRaw = payload.get("customer_id");
        if (customerRaw != null && !(customerRaw instanceof String)) {
            return new Result(Stage.STRUCTURE,
                "WRONG_TYPE:customer_id");
        }

        String orderId = (String) payload.get("order_id");
        String amountRaw = (String) payload.get("amount_vnd");
        String currency = (String) payload.get("currency");
        String status = (String) payload.get("status");

        // Representation: check only after structure passes.
        if (!ORDER_ID.matcher(orderId).matches()) {
            return new Result(Stage.REPRESENTATION,
                "INVALID_ORDER_ID_FORMAT");
        }
        if (!AMOUNT.matcher(amountRaw).matches()) {
            return new Result(Stage.REPRESENTATION,
                "UNPARSEABLE_AMOUNT");
        }
        if (!CURRENCY.matcher(currency).matches()
                || !STATUS_FORMAT.matcher(status).matches()) {
            return new Result(Stage.REPRESENTATION,
                "INVALID_CODE_FORMAT");
        }

        // The 15-digit bound above prevents parseLong overflow.
        long amount = Long.parseLong(amountRaw);

        // Business: check parsed values and field relationships.
        if (amount < 0) {
            return new Result(Stage.BUSINESS, "NEGATIVE_AMOUNT");
        }
        if (!currency.equals("VND")) {
            return new Result(Stage.BUSINESS, "UNSUPPORTED_CURRENCY");
        }
        if (!Set.of("PAID", "PENDING", "CANCELLED").contains(status)) {
            return new Result(Stage.BUSINESS, "UNKNOWN_STATUS");
        }
        if (status.equals("PAID")
                && (!(customerRaw instanceof String customer)
                    || customer.isBlank())) {
            return new Result(Stage.BUSINESS,
                "PAID_ORDER_MISSING_CUSTOMER");
        }

        return new Result(Stage.PASS, "OK");
    }

    public static void main(String[] args) {
        Map<String, Object> valid = Map.of(
            "order_id", "O-101",
            "amount_vnd", "120000",
            "currency", "VND",
            "status", "PAID",
            "customer_id", "C01"
        );
        Map<String, Object> wrongRepresentation = Map.of(
            "order_id", "O-104",
            "amount_vnd", "12O000",
            "currency", "VND",
            "status", "PAID",
            "customer_id", "C04"
        );
        Map<String, Object> wrongBusiness = Map.of(
            "order_id", "O-105",
            "amount_vnd", "-500",
            "currency", "VND",
            "status", "PAID",
            "customer_id", "C05"
        );

        // HashMap allows null values for optional fields.
        Map<String, Object> missingCustomer = new HashMap<>(Map.of(
            "order_id", "O-107",
            "amount_vnd", "120000",
            "currency", "VND",
            "status", "PAID"
        ));
        missingCustomer.put("customer_id", null);

        System.out.println(assess(valid));
        System.out.println(assess(wrongRepresentation));
        System.out.println(assess(wrongBusiness));
        System.out.println(assess(missingCustomer));
    }
}
~~~

Expected output:

~~~text
Result[stage=PASS, reason=OK]
Result[stage=REPRESENTATION, reason=UNPARSEABLE_AMOUNT]
Result[stage=BUSINESS, reason=NEGATIVE_AMOUNT]
Result[stage=BUSINESS, reason=PAID_ORDER_MISSING_CUSTOMER]
~~~

The Java example returns the **first error** to simplify routing. In production systems, return a list of `RuleResult` items to record multiple independent violations while preserving `SKIPPED_DEPENDENCY` for unevaluatable checks. Duplicate detection and document reconciliation belong in **multi-record / multi-source** stages after reliable parsing.

Ensure the JSON parser preserves the distinction between **number** and **string**; do not coerce all fields to String prior to structural checks, as that loses original JSON type violations.

## 11. Layered error handling in pipelines

A handling architecture can look like:

~~~mermaid
flowchart TD
    A["Raw event: retain original payload and metadata"] --> B{"Structure matches contract?"}
    B -- "No" --> S["Schema quarantine: supply missing keys, fix types"]
    B -- "Yes" --> C{"Representation parseable?"}
    C -- "No" --> P["Parse quarantine: check format, encoding, locale"]
    C -- "Yes" --> D["Build typed/normalized record"]
    D --> E{"Passes business rules?"}
    E -- "No" --> N["Business review: reconcile and decide fix/exclude"]
    E -- "Yes" --> F["Accept, run multi-record/multi-source checks"]
    S --> R["Persist rule_result and reason code"]
    P --> R
    N --> R
    F --> R
    R --> M["Aggregate metrics, monitor, feed back to source"]
~~~

| Error layer | Priority action | Likely owners | Auto-fix allowed? |
|---|---|---|---|
| **Structure** | Preserve raw event, verify schema version, check producer/connector | Source or API-contract team | Only with approved mapping/version migration |
| **Representation** | Preserve raw value, verify parser/locale/encoding; normalize per policy | Integration team, data engineers | Possibly, if deterministic and audited |
| **Business** | Reconcile against business rules, documents, related fields, effective dates | Data owners or business ops | Never alter real values just to pass a rule |

Unaccepted records can route to **quarantine / dead-letter queues** while creating audit records for tracking. You do not always have to halt **the entire** pipeline: stopping depends on severity, transactionality, and consumer contracts.

**Safety example:** a payment order with an unparseable amount must not enter real-money processing; quarantine it with a reason code. **Continue example:** an analytics event missing an optional field can be accepted with an explicit missing status if the contract permits.

After fixing, execute **controlled replay** from the original event using event IDs / idempotency keys to avoid duplicate transactions, and record the version of corrected data. Avoid re-ingesting failed events in ways that artificially inflate duplicate metrics.

## 12. Recording check results for traceability and metrics

An audit check record can include:

| Field | Purpose |
|---|---|
| **run_id, event_id, source_system, schema_version** | Identify the run, event, and source contract |
| **rule_id, rule_version, layer** | Check layer, condition ID, and version |
| **outcome, reason_code** | PASS/FAIL/UNKNOWN/NOT_APPLICABLE/SKIPPED_DEPENDENCY and rationale |
| **raw_value_ref, normalized_value_ref** | References to raw/normalized values without exposing sensitive data |
| **event_at, ingested_at, evaluated_at** | Timestamps for lineage and temporal rules |
| **reference_version, evidence_ref** | Reference data version used in business reconciliation |
| **severity, owner, action, fixed_version** | Severity, assignee, remediation plan, and fixed version |

Monitor at least four metric groups:

1. **Structure failure rate:** structural-error records / total records obligated to follow the schema.
2. **Representation failure rate:** representation-error records / records structurally eligible for representation checks.
3. **Business failure rate:** business-error records / parsed records eligible for business checks.
4. **End-to-end accepted rate:** events passing all mandatory checks / total events in scope.

Report **sample size and coverage** for each layer. On a low-volume source, 50% might be one failure out of two records; on a high-volume source, 0.1% can represent thousands of defective records.

For operations dashboards, group by **source_system, schema_version, rule_id, service, business date, and period-finalization status**. A sudden jump in STR-002 after a source release points to an **integration contract error**; a jump in REP-002 after a locale change points to **number representation**; a jump in BUS-001 after pricing changes needs business and rule-version verification.

**Time caveat:** the same event-time window can continue receiving late arrivals; when publishing FINAL metrics, store **window_start/end, evaluated_at, timezone, source_snapshot_id**. Never compare two different snapshots and claim quality worsened without controlling for arrival completeness.

## 13. Common misclassifications

| Hasty conclusion | Problem | Proper classification/measurement |
|---|---|---|
| “Unparseable, so amount is negative” | No number exists to compare | Representation error; negative-amount check **cannot be evaluated** |
| “Missing field means parser error” | Parsers cannot parse non-existent fields | Check schema presence and completeness first |
| “Value is a numeric string, so business rules pass” | Numbers can be negative, stale, wrong unit, or factually false | Parse first, then apply business rules and reference checks |
| “All fields present means accurate record” | Presence does not prove agreement with invoices | Measure completeness separately; accuracy needs authoritative sources |
| “Regex validates real calendar dates” | `2026-02-30` matches digits yet never exists | Use a date parser with strict calendar validation |
| “Rule didn't run means PASS” | Upstream input may have failed earlier | Record SKIPPED_DEPENDENCY/UNKNOWN |
| “Every record individually passes, so no duplicates” | Uniqueness is a dataset-level property | Match keys across defined history scope |
| “Normalizing every string cleans data” | Normalization can alter meaning | Apply only verified mappings and preserve raw |

In legacy systems, **representation errors** and **business errors** often hide behind a single “invalid value” label. Improving data quality requires splitting them into distinct error codes; otherwise, overall error rates cannot tell whether to fix the producer, the parser, or business logic.

## 14. Classification and rule-design exercises

Using the JSON contract from Section 3, for each scenario identify the **first failing layer**, cite the violated rule, and state whether `amount_vnd` rules can still be evaluated.

1. Payload is a JSON array wrapping one order instead of a JSON object.
2. Payload is an object missing the `currency` key.
3. `amount_vnd` is `"1.200.000"`, while the contract permits only digits and a minus sign.
4. `amount_vnd` is `"-900"`, `currency = "VND"`, `status = "PAID"`, `customer_id = "C99"`.
5. `currency = "EUR"` and `amount_vnd = "1000"`; all other fields conform.
6. `status = "PAID"`, `customer_id` is `""` (empty string), `amount_vnd = "1000"`.
7. Two individually valid records share `order_id = "O-200"` across two different days; the contract requires global uniqueness of `order_id`.
8. `amount_vnd = "120000"`, yet the verified invoice for the same transaction records **150000**; all domain/format checks pass.
9. A record has `amount_vnd = "12O000"` and `currency = "EUR"`. Should both errors be reported? Which rules cannot be evaluated?

### Suggested answers

1. **STRUCTURE:** wrong container type; child fields cannot be parsed unless container handling matches contract.
2. **STRUCTURE:** missing mandatory key `currency`. `amount` could be parsed independently if valid, yet the record overall fails schema.
3. **REPRESENTATION:** string violates integer grammar; do not assume dots are thousands separators unless the contract specifies so.
4. **BUSINESS:** parses to a negative number, violating `amount_vnd >= 0`.
5. **BUSINESS:** `EUR` is a valid three-letter representation yet outside the permitted currency set.
6. **BUSINESS:** `PAID` requires a customer ID; an optional key present with an empty string does not break schema structure.
7. **BUSINESS at dataset scope / uniqueness:** must check across all history, not a single day.
8. **Accuracy failure** upon authoritative reconciliation; this is an evidence-based business check undetectable by schema or regex.
9. **Two independent signals can be emitted:** REP-002 FAIL because amount fails to parse; BUS-002 FAIL because `EUR` is outside allowed currencies after `currency` passes representation. **BUS-001 on negative/non-negative value** must record UNKNOWN/SKIPPED_DEPENDENCY because amount was not parsed. If reporting a single `primary_stage`, prioritize REPRESENTATION and retain the currency violation in detailed rule outcomes.

## 15. Key takeaways

- **Structure** checks whether data **has the contract-defined shape and types**.
- **Representation** checks whether data **can be decoded, parsed, or normalized reliably**.
- **Business** checks whether interpreted values **obey domain constraints and cross-field relationships**.
- Rules **dependent on earlier layers** must be marked unevaluatable when prerequisites fail. Count errors per layer using **explicit denominators**, keeping reasons and rule versions.
- **Data quality** also encompasses accuracy against external evidence, cross-source consistency, dataset uniqueness, and timeliness. Layering checks enables accurate measurement and accountable remediation.

In `DATA_QUALITY`, a strong pipeline not only rejects bad data but also **explains where it failed, why, who must fix it, and how**. Designing structure → representation → business rules alongside profiling and SQL/Java monitoring lays the groundwork for isolating bad records and reproducibly improving data quality.
