# Distinguishing Validity, Accuracy, and Completeness

In **DATA_QUALITY**, data can be entered in the correct format and still disagree with reality; it can also be completely accurate in filled fields while missing mandatory information. Therefore, data quality checks must separate at least three questions: **is the required data present, does the data follow rules, and does the data reflect reality?**

This lesson in the **Foundation** chapter helps distinguish three quality dimensions that are often mistakenly merged when designing rules, writing SQL/Java checks, and monitoring pipelines.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Define and recognize **completeness**, **validity**, and **accuracy** at the field or record level.
2. Identify the evidence required to evaluate each dimension and know when the outcome must be **inconclusive**.
3. Compute each dimension's rate with the proper denominator, preventing missing values from skewing validity or accuracy rates.
4. Write sample checks in SQL/Java and propose how to handle violating records in a pipeline.

## 2. Three Quality Dimensions Answer Three Different Questions

| Quality Dimension | Core Question | What Evidence Is Checked? | Error Example |
|---|---|---|---|
| **Completeness** | Is the **required** information present? | Mandatory field list; business conditions making a field required | Home-delivery order missing shipping address |
| **Validity** | Does the value **follow defined rules**? | Data types, domains, formats, cross-field relationships, business rules | Date Feb 30; negative product quantity when rule requires positive numbers |
| **Accuracy** | Does the value **match reality or a trusted reference source**? | Cross-checking receipts, real events, verified data sources, or confirmation workflows | Original invoice price is 120,000 VND but system stores 150,000 VND |

### 2.1. Completeness: Is the Necessary Information Present?

Completeness measures the presence of **required data in the right context**. Distinguish:

- **Physical missingness:** value is NULL, empty string, or whitespace-only.
- **Semantic missingness:** value has characters but is a placeholder such as "unknown", "N/A", or "0000000000", if business rules treat those as unprovided.
- **Conditional requirement:** shipping address may be required when fulfillment method is home delivery, but not required when the customer picks up in store.

Do not automatically treat **0**, **false**, or every "N/A" string as missing. They can be valid values in another column. Rules defining "missing" must be tied to each field and business context.

### 2.2. Validity: Does It Meet the Rules?

Validity is compliance with an **executable set of rules**. For example:

- Format: order ID must match a specified pattern.
- Domain: order status belongs to {NEW, PAID, SHIPPED, CANCELLED}.
- Type and bounds: date must exist on the calendar; item quantity greater than 0.
- Cross-column relationships: actual delivery date is not earlier than order creation date, if disallowed by the workflow.
- Conditional rules: SHIPPED orders must have a carrier handover timestamp.

An email address passing a regular expression **only proves it matches the chosen check pattern**. It does not prove the mailbox exists, the customer owns it, or it can receive mail. Overly loose rules let errors slip through; overly strict rules cause false positives.

### 2.3. Accuracy: Does It Reflect Reality?

Accuracy evaluates agreement between a stored value and **business reality at the time of assessment**. For example, a birth date value can be a valid calendar date yet differ from the date on verified identity documents.

To check accuracy, specify:

1. What the **reference source** is, why it is trusted, and who owns it.
2. **Effective time**: current data is not necessarily identical to what was true last month.
3. **Matching method**: exact match, controlled normalization, or comparison within an allowed tolerance for measurements.
4. **Status when evidence is lacking**: **UNKNOWN / unverified** rather than assuming true or false.

For example, a stored selling price can be valid under the rule "non-negative price," yet inaccurate if it differs from the confirmed transaction price. Without a trusted reference source, accuracy cannot yet be measured, even if the record is complete and valid.

## 3. One Dataset, Three Evaluation Outcomes

Suppose a customer management system **requires an email for all four customers**. A verified-email table is treated as a trusted reference source **at the same evaluation time**.

| Customer | Email in System | Verified Email | Completeness | Structural Validity | Accuracy vs. Reference |
|---|---|---|---|---|---|
| C01 | an@example.com | an.moi@example.com | Pass | Pass | **Fail** |
| C02 | binh.example.com | binh@example.com | Pass | **Fail** | **Fail** |
| C03 | NULL | chi@example.com | **Fail** | Not evaluated | Not yet evaluable |
| C04 | dung@example.com | dung@example.com | Pass | Pass | Pass |

Observations:

- **C01:** information is present and matches the email pattern, but does not match the verified email. This is a classic example of **valid but inaccurate**.
- **C02:** data is present so it still counts as complete; however, it lacks the @ character and differs from the reference source. **One record can violate multiple dimensions simultaneously**.
- **C03:** missing a mandatory field. Do not turn a format/reconciliation check on an absent value into a conclusion that "the email contradicts reality."
- **C04:** passes all three dimensions under the stated rules and reference source.

**Note on independence:** a customer's real phone number might be entered in international +84 format yet fail an internal rule requiring it to start with 0. The value may reflect the real phone number yet be **invalid under current storage rules**. Review rules/standardization before altering data.

## 4. Defining Metrics and Denominators

The same dataset can yield different percentages if different denominators are chosen. One clear set of conventions is:

| Metric | Numerator | Denominator | Example Result |
|---|---|---|---|
| **Completeness** | Records with required email present | All in-scope records required to have email | 3/4 = **75%** |
| **Validity on present data** | Non-missing emails passing format rule | Records with non-missing email | 2/3 ≈ **66.67%** |
| **Accuracy on reconcilable data** | Non-missing emails matching reference | Records with non-missing email **and** a trusted reference | 1/3 ≈ **33.33%** |

This is a **measurement convention for the exercise**, not a mandatory denominator for every organization. A system might compute the rate of "records both present and valid" over all inputs (here 2/4 = 50%). When using that approach, give the metric a different name or explicitly state its definition. If the denominator is 0, report **N/A / insufficient conditions to compute**, never force the rate to 100% or 0%.

Completeness can also be computed per required cell, per column, or per record; choose the **unit of measurement** before aggregating. Accuracy metrics typically apply to the subset with verification evidence and should be reported alongside **reference coverage** to avoid over-concluding from too small a sample.

## 5. SQL Practice: Separating Checks Before Aggregating

The following example runs on **PostgreSQL**. Using the simulated data from Section 3, treat NULL and whitespace-only emails as missing. Three check columns take values TRUE, FALSE, or NULL (not evaluated):

~~~sql
WITH customers (customer_id, email) AS (
    VALUES
        ('C01', 'an@example.com'),
        ('C02', 'binh.example.com'),
        ('C03', NULL::text),
        ('C04', 'dung@example.com')
),
verified_email (customer_id, expected_email) AS (
    VALUES
        ('C01', 'an.moi@example.com'),
        ('C02', 'binh@example.com'),
        ('C03', 'chi@example.com'),
        ('C04', 'dung@example.com')
),
normalized AS (
    SELECT
        c.customer_id,
        NULLIF(BTRIM(c.email), '') AS email_value,
        v.expected_email
    FROM customers AS c
    LEFT JOIN verified_email AS v USING (customer_id)
),
checks AS (
    SELECT
        customer_id,
        email_value IS NOT NULL AS is_complete,
        CASE
            WHEN email_value IS NULL THEN NULL
            ELSE email_value ~*
                '^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}$'
        END AS is_valid,
        CASE
            WHEN email_value IS NULL OR expected_email IS NULL THEN NULL
            ELSE email_value = expected_email
        END AS is_accurate
    FROM normalized
)
SELECT
    COUNT(*) AS total_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE is_complete)
        / NULLIF(COUNT(*), 0), 2
    ) AS completeness_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE is_valid IS TRUE)
        / NULLIF(COUNT(*) FILTER (WHERE is_complete), 0), 2
    ) AS validity_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE is_accurate IS TRUE)
        / NULLIF(COUNT(*) FILTER (WHERE is_accurate IS NOT NULL), 0), 2
    ) AS accuracy_pct
FROM checks;
~~~

Expected output:

| total_rows | completeness_pct | validity_pct | accuracy_pct |
|---:|---:|---:|---:|
| 4 | 75.00 | 66.67 | 33.33 |

Key decisions in the query:

- **BTRIM + NULLIF** separates whitespace-only strings from actually entered data.
- **LEFT JOIN** retains customers without a reference; lacking a reference is not automatically treated as inaccurate.
- **CASE ... THEN NULL** preserves the unevaluated state for checks requiring an input value or reference.
- **FILTER** lets the three metrics have distinct numerators and denominators; **NULLIF(..., 0)** avoids division by zero.
- The regex above is only an **illustrative rule** and cannot replace email address verification or a complete email validator per product requirements.

When moving to production data, add rule IDs, rule versions, reconciliation timestamps, business-conditional requirements, and row counts per outcome category. When comparing rates across days, keep definitions and denominators consistent.

## 6. Java Practice: Keeping "Not Evaluated" and "Failed" Separate

At the Java processing layer, the three checks can share the same input yet be evaluated separately. Example with Java 17:

~~~java
import java.util.regex.Pattern;

public class EmailQuality {
    private static final Pattern SIMPLE_EMAIL = Pattern.compile(
        "^[A-Z0-9._%+-]+@[A-Z0-9.-]+\\.[A-Z]{2,}$",
        Pattern.CASE_INSENSITIVE
    );

    // null in valid/accurate means "not yet evaluable".
    public record Result(
        boolean complete,
        Boolean valid,
        Boolean accurate
    ) {}

    public static Result assess(String email, String verifiedEmail) {
        String value = email == null ? null : email.strip();
        boolean complete = value != null && !value.isEmpty();

        Boolean valid = complete
            ? SIMPLE_EMAIL.matcher(value).matches()
            : null;

        Boolean accurate = complete && verifiedEmail != null
            ? value.equals(verifiedEmail)
            : null;

        return new Result(complete, valid, accurate);
    }
}
~~~

For instance, **assess("an@example.com", "an.moi@example.com")** returns: complete = true, valid = true, accurate = false. **assess("   ", "chi@example.com")** returns: complete = false, valid = null, accurate = null.

In larger systems, replace **nullable Booleans** with explicit outcome types such as PASS, FAIL, NOT_APPLICABLE, UNKNOWN alongside reason codes; avoid letting an aggregation step interpret NULL as failure. SQL and Java must share the same normalization and matching policy. Automatically lowercasing, stripping diacritics, or dropping characters can alter data meaning if not approved by the business.

## 7. Integrating Checks into a Data Pipeline

A quality control flow can be deployed in sequence:

1. **Profiling:** compute NULLs, empty strings, value distributions, data types, and reference-linkable rates; identify mandatory fields per segment.
2. **Rule definition:** document applicability conditions, validity expressions, reconciliation sources, effective timestamps, and severity priorities per violation.
3. **Score each dimension separately:** record check outcomes by record ID and rule ID. One row can simultaneously lack field A and have invalid format in field B.
4. **Route handling:** missing-mandatory data goes to an enrichment queue; invalid data goes to a standardization/review queue; suspected inaccurate data needs verification with the owner or authoritative source. Never automatically "overwrite to match reference" without proving the reference is still current.
5. **Monitoring and feedback:** track rates, denominators, reference coverage, error categories, and trends per run; alert when breaching thresholds agreed with data owners.

An error-event table might contain: **run_id, record_id, rule_id, dimension, outcome, reason, checked_at, reference_version**. If data contains emails or personal details, error records should mask values before entering logs or dashboards.

Timeliness, consistency, and uniqueness are also important quality dimensions of DATA_QUALITY, but **do not replace** the three checks in this lesson. For example, a late record can still be complete, valid, and accurate while still violating timeliness requirements.

## 8. Common Misinterpretation Errors

| Hasty Conclusion | Problem | Proper Approach |
|---|---|---|
| "Passed regex so the data is right" | Regex only checks representation pattern | Separate validity from accuracy verification |
| "Has a value so it is complete" | Value may be a placeholder, or other mandatory fields may be missing | Define missingness by context and measure within scope |
| "No reference source means wrong" | Insufficient evidence to assess accuracy | Record UNKNOWN and track reconciliation coverage |
| "Missing records are also format errors" | Risks double-counting and skewing denominators | Report completeness and validity independently |
| "100% valid means good quality" | Data can still be inaccurate, missing, or late | Combine dimensions with business objectives |
| "Authoritative source is always right" | Reference sources can also be stale or buggy | Control versioning, effective timestamps, and provenance |

## 9. Self-Check Exercise

For the situations below, classify **completeness / validity / accuracy**, and state what information is missing to conclude:

1. A home-delivery order has shipping address as NULL.
2. Date of birth is entered as **2027-02-30** in a mandatory field.
3. Order total is stored as **150,000 VND** (system only requires non-negative numbers), while the reconciled invoice for that exact order states **120,000 VND**.
4. An in-store pickup order has shipping address as NULL; the rule only requires an address for home delivery.

**Suggested Answers**

1. **Incomplete**. There is no address data to evaluate format or accuracy.
2. **Presently complete, invalid** because the calendar date does not exist. Cannot conclude real-world accuracy from a calendar check alone.
3. **Complete, valid, inaccurate** provided the reconciled invoice is a trusted source at the right version/timestamp.
4. **No completeness violation** because address is not applicable in the in-store pickup context; address checks should record NOT_APPLICABLE rather than flagging an error.

## 10. Key Takeaways

**Completeness** is about the presence of required information. **Validity** is about rule compliance. **Accuracy** is about matching verifiable truth. The three dimensions are related but do not imply one another.

When designing any measurement, always specify **measurement target, applicable rules, evidence source, denominator, evaluation time, and handling of inconclusive states**. This forms the foundation for building data quality control systems that can be explained, monitored, and improved across SQL/Java and pipeline runs.
