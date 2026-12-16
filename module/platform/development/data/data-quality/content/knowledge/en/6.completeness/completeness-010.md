# Choosing to Keep Missing, Impute, or Exclude Data with Justification

## Learning Objectives

Upon completing this lesson, learners can:

1. Distinguish **true missing data**, **not applicable**, **not yet recorded**, **invalid values**, and **insufficient evidence to confirm**.
2. Measure missingness across **entities, applicability conditions, sources, segments, time, and downstream consumers** instead of merely counting `NULL`s.
3. Decide whether to **preserve missingness**, **enrich from trusted evidence**, **impute under controlled rules**, or **exclude from a specific usage scope** based on business impact—never merely to inflate completeness percentages.
4. Record **provenance of supplemented values, certainty levels, rule versions, and remediation states**, preserving reconciliation against raw data.
5. Practice **SQL/PostgreSQL** to profile missingness and select verified sources; use **Java 17** to implement decision policies without silently overwriting raw values.
6. Design metrics and pipeline monitoring to track **raw quality**, **post-treatment quality**, and **usable data coverage**.

**Context:** The **DATA_QUALITY** module assesses data across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. Learners practice data profiling, rules and metrics, anomaly detection, failed-record handling, and pipeline monitoring in SQL/Java. In the **Completeness** chapter, the challenge is not merely "is the column empty?"—it is **when data is missing, what justified handling avoids creating data that looks complete yet is false**.

## 1. Not Every Blank Cell Is the Same Error

Consider an order system with these rows:

| Order | Delivery Method | Status | Shipping Address | Is Address Required Right Now? |
| --- | --- | --- | --- | --- |
| O-101 | `SHIP` | `READY_TO_SHIP` | `NULL` | **Yes**, must be resolved before generating shipping label |
| O-102 | `PICKUP` | `PAID` | `NULL` | **No**, customer collects in store |
| O-103 | `SHIP` | `DRAFT` | `NULL` | **Not yet required** if workflow permits saving drafts |
| O-104 | `SHIP` | `READY_TO_SHIP` | `"   "` | **Yes**; whitespace-only string still counts as missing per rule |
| O-105 | `SHIP` | `READY_TO_SHIP` | `"123 A Street"` | Populated, yet **does not prove address is accurate** |
| O-106 | `NULL` | `PAID` | `NULL` | **Undetermined** applicability due to missing delivery method |

Counting `shipping_address IS NULL` across every row conflates three different situations: **required missing**, **not applicable**, and **insufficient context to conclude**. Replacing every `NULL` with `"Not provided"` removes blanks from reports, yet shipments still cannot go out.

Distinguish at least five states:

| State | Meaning | Example | Typically Appropriate Action |
| --- | --- | --- | --- |
| `OBSERVED` | Observed value present | Saved address | Proceed to validity/accuracy checks as needed |
| `MISSING_REQUIRED` | Absent when required by business | Ready-to-ship order lacks address | Enrich from verified evidence; otherwise block/quarantine shipping step |
| `NOT_APPLICABLE` | Attribute does not apply to this entity | Store-pickup order | Intentionally leave blank; do not count as error |
| `NOT_YET_REQUIRED` | Milestone requiring data not yet reached | Order still in draft | Keep temporarily missing; recheck before mandatory milestone |
| `UNKNOWN_APPLICABILITY` | Missing condition needed to decide mandatory status | Delivery method unknown | Investigate control field/rule before concluding |

A system may also use `WITHHELD` (restricted by privacy/sharing policy), `PENDING_EXTERNAL_SOURCE` (awaiting source response), or `NOT_COLLECTED_BY_DESIGN`. Each state must carry its own definition rather than overloading `NULL` for every meaning.

**Core principle:** *Completeness must be evaluated in context.* A blank address on a pickup order follows the workflow cleanly; a blank address on a ready-to-ship order is an operational risk.

## 2. Representation-Level vs. Business-Level Missingness

Data can express missingness in multiple ways:

- True database `NULL`.
- Empty string `''`, spaces-only string, tabs, Unicode whitespace characters.
- Placeholder values like `N/A`, `UNKNOWN`, `-`, `9999-12-31`, `-1`, `0`; **treat these as missing only if the data contract specifies them**.
- Missing JSON fields, missing child rows, absent target records, or records dropped by joins/filters.
- Populated yet unusable values: wrong units, bad format, undecodable text, or pointing to a nonexistent reference code.

For example, amount `0` may be **completely valid** on a free order; converting `0` to `NULL` corrupts data. Conversely, `"0000000000"` in a phone field may be a dummy value bypassing form validation; that touches **validity/accuracy**, and must not be "fixed" by inventing a phone number.

During profiling, preserve all four:

1. **Raw value** and original data type.
2. **Normalized value** per rule version.
3. **Missingness flag** with explicit definition.
4. **Context** indicating whether the field is required, optional, or not applicable.

Tracking only post-normalization values hides input bugs like `"   "` or `" N/A "`, making it impossible to trace which connector produced them.

## 3. Missingness Mechanisms and Inference Risks

In statistical analysis, three common assumptions about how data goes missing are:

| Concept | Brief Interpretation | Illustrative Assumption |
| --- | --- | --- |
| **MCAR** (*Missing Completely At Random*) | Probability of missingness depends on neither the missing value nor any variables in the data | An independent random transmission glitch drops some responses |
| **MAR** (*Missing At Random*) | Conditioned on observed variables, missingness no longer depends on the missing value itself | Income missingness varies across recorded age brackets |
| **MNAR** (*Missing Not At Random*) | Missingness still depends on the unobserved value itself or unexplained factors | Very high-income respondents answer income questions less often |

These are **assumptions about the missingness mechanism**, not labels you can prove solely by inspecting `NULL` frequencies. Real datasets often mix mechanisms: sync bugs, privacy rules, channel behavior, late events, or user behavior.

**Why does this matter?** If high-income users under-report income, filling missing entries with **the mean of respondents** distorts the distribution. If failed payment orders commonly lack `payment_id`, deleting rows missing IDs before computing failure rates introduces **selection bias**.

A sound investigation:

1. Measures missingness rates by source, app version, channel, region, status, customer segment, and time window.
2. Checks whether missingness enters at the **source**, **transformation**, **join**, or **write** step.
3. Compares occurrence vs. availability timestamps; a "not yet present" value may arrive cleanly in a later batch.
4. Examines relationships between missingness flags and observed variables without assuming MCAR.
5. Documents unknowns and runs **sensitivity analysis** when statistical estimation is needed.

Correlation between a missing flag and another variable cannot prove MAR/MNAR by itself; it merely highlights **groups with uneven missingness risk**.

## 4. Decision Matrix: Keep Missing, Enrich, or Exclude?

| Strategy | When to Consider | Benefits | Risks / Mandatory Conditions |
| --- | --- | --- | --- |
| **Intentionally keep missing** | Field not applicable, not yet due, user withheld, or no trusted evidence | Faithful to source data, avoids fabricated values | Must persist missing state and guard downstream steps needing the field |
| **Enrich from authoritative source** | Verified evidence matching exact entity, attribute, time, and usage rights | Improves operational usability with confirmed values | Reference source can be wrong, lag, or mismatch effective time |
| **Derive via approved business rule** | Value is a deterministic function of real data and a clear formula | Automated and reproducible | Bad inputs yield bad derived values; must persist rule and provenance |
| **Statistical imputation** | Analytics/ML accepts estimated values with validated methodology | Lets algorithms/models utilize more observations | Adds bias, shrinks variance, creates false precision; never replaces transaction evidence |
| **Exclude from a specific calculation/flow** | Record lacks eligibility for that task or requires quarantine | Protects high-risk decisions | Analytical sample may be biased; post-filter rates do not reflect full input |
| **Delete record from storage** | Approved retention policy, valid deletion request, or confirmed worthless scratch record | Reduces unnecessary data, meets compliance | Breaks audit/lineage and violates retention rules; never delete merely to boost quality scores |

Distinguish **"exclude from a usage flow"** from **"delete raw data"**. Quarantining an addressless order out of the shipping-label queue does not mean deleting the order from the transaction store. Usually, retain raw data and status flags for later investigation or enrichment.

### An Illustrative Decision Tree

```mermaid
flowchart TD
    A["Detect missing or unusable value"] --> B{"Does field apply at this stage?"}
    B -->|"Not applicable"| C["Keep blank: NOT_APPLICABLE"]
    B -->|"Undetermined"| D["UNKNOWN_APPLICABILITY: gather context"]
    B -->|"Applicable"| E{"Has mandatory milestone passed?"}
    E -->|"Not yet"| F["Keep missing with flag + recheck trigger"]
    E -->|"Yes"| G{"Verified evidence for exact entity & time?"}
    G -->|"Yes, unique, confirmed"| H["Populate derived effective value + provenance"]
    G -->|"None or conflicting"| I{"Can consumer tolerate missingness?"}
    I -->|"Yes"| J["Keep missing + display caveats"]
    I -->|"No"| K["Quarantine/block risky step + request verification"]
    H --> L["Re-check validity and accuracy"]
    J --> M["Monitor missing rates and backlog"]
    K --> M
```

Do not enforce one branch for an entire table. The same `shipping_address` column can be **validly blank** on pickup orders, **temporarily blank** on drafts, **enriched via verified confirmation** on pending shipments, and **quarantined from shipping** where evidence is lacking.

## 5. Policy for Justified Keeping-Missing

**Keeping data missing** is a valid quality decision when backed by clear business rationale—never passive neglect.

### 5.1. When Is Keeping Missing Correct?

- Attribute is **not applicable**: `refund_reason` does not apply to unrefunded transactions.
- Attribute has not reached its **mandatory milestone**: `DRAFT` orders may not yet require an address.
- Information is legitimately **unprovided** or **restricted from sharing**: never guess personal data.
- Insufficient evidence to populate: it is more accurate to record **unknown** than fabricate a concrete value.
- Certain analytical rules handle missingness natively via explicit missing flags and validated statistical methods.

### 5.2. Keeping Missing Without Dropping Accountability

A missingness record should capture `missing_reason` and `next_action` whenever possible:

```json
{
  "record_key": "O-103",
  "field": "shipping_address",
  "missing_state": "NOT_YET_REQUIRED",
  "reason": "ORDER_IS_DRAFT",
  "required_at": "BEFORE_READY_TO_SHIP",
  "source_snapshot": "orders-20261210-1200",
  "rule_version": "shipping-address-2.0",
  "next_action": "RECHECK_ON_STATE_CHANGE"
}
```

In production implementations, `required_at` may be a business milestone rather than a clock timestamp; do not invent date/time deadlines unstated by the contract. Once the order transitions to `READY_TO_SHIP`, re-evaluate the rule; if still absent, status switches to `MISSING_REQUIRED` and may trigger quarantine.

Keeping missing does **not** mean completeness passed. For orders within the address-required scope, every remaining missing address still counts in the numerator of raw/unresolved missingness metrics.

## 6. Supplementing Data From Trusted Evidence

**Enriching from an authoritative source** is strong when independent, valid evidence exists. Yet distinguish:

1. **Retrieving an entity-verified value:** order `O-101` has a dedicated shipping-address confirmation record for that specific order.
2. **Deriving via deterministic rules:** line-item merchandise total = sum of quantity × unit price, given known tax/promo rules and inputs.
3. **Copying a near match:** copying the customer's default profile address onto an order lacking one. That is **not evidence** the customer chose that address for this order.
4. **Estimating:** filling mode/median or model predictions. That is **estimated data**, not verified truth.

### 6.1. Minimum Conditions for Confirmed Enrichment

- **Exact entity:** match `order_id`, `payment_id`, or sufficiently strong key; never match solely on customer name.
- **Exact attribute and semantics:** order's shipping address, not billing address.
- **Exact timing:** evidence valid when needed, and **present before cutoff** when reconstructing historical snapshots.
- **Independent and authoritative:** governed confirmation source, not a circular copy of the missing field.
- **Unambiguous:** exactly one eligible value, or an approved reconciliation rule.
- **Permitted usage:** privacy and intended-use policies allow processing.
- **Traceable:** store evidence ID, version, cutoff, rule, and confirming actor/system.

If two sources supply conflicting addresses without resolution, set status to **`AMBIGUOUS_EVIDENCE`**—never pick `MAX`, latest row, or an arbitrary address just to boost completeness.

### 6.2. Maintain Two Layers: Raw and Effective

Never overwrite without audit trails:

| Field | Example | Explanation |
| --- | --- | --- |
| `shipping_address_raw` | `NULL` | Original value exactly as sent by source |
| `shipping_address_effective` | Value from order's dedicated confirmation | Value used downstream for shipping after verification |
| `value_origin` | `VERIFIED_ORDER_CONFIRMATION` | Provenance and confidence tier |
| `evidence_id` | `ADDR-CONF-89` | Access-controlled evidence key |
| `decision_code` | `ENRICH_FROM_CONFIRMED_SOURCE` | Decision rule applied |
| `rule_version` | `shipping-address-2.0` | Logic version used to select |
| `as_of` | Snapshot timestamp | Enables reproducibility |
| `corrected_at` | Timestamp enrichment applied | Separates missing time from resolution time |

If law or contract allows modifying source data, updates still require **audit logs and history**. For financial, healthcare, or settled transaction data, never silently "fill blanks" without business owner approval.

## 7. Statistical Imputation: Useful Yet Never Creates Ground Truth

Imputation can support **analytics or model training**, yet never equates to recovering true values.

| Method | Example | Advantages | Key Limitations |
| --- | --- | --- | --- |
| **Labeled constant** | `UNKNOWN` as an explicit analytical category | Reproducible, does not invent a real address | Masks missingness if stored directly in raw field |
| **Mode** | Fill most common product category | Simple for categorical data | Over-concentrates dominant category, skews distribution |
| **Mean/median** | Estimate a numeric attribute | Easy to implement; median resists outliers | Shrinks variance and weakens correlations across variables |
| **Group-conditioned** | Median `delivery_time` per shipping route | Matches context better than global fill | Small groups, misclassification, seasonal shifts |
| **Predictive model / multiple imputation** | Estimate missing values using auxiliary features | Can preserve structure and quantify uncertainty | Sensitive to missingness assumptions and model fit; needs sensitivity checks |

**Never use imputation for transaction records.** For example, filling `payment_amount` with the mean of prior orders to balance accounts is wrong when the goal is verifying actual collected cash. Model-predicted values are valid only when **the downstream task permits estimates**, carries explicit flags, and uses a validated method.

To prevent leakage in analytics/ML:

1. Define **prediction time** and use only information known at that moment.
2. Fit imputation parameters (mean/median/mode) **on the training split**, applying identical parameters to validation/test; never compute global means across the full dataset before testing.
3. Persist `imputation_method`, version, input features, parameter group, and `was_imputed` flag.
4. Compare distributions, model outcomes, and fairness across observed vs. missing segments; consider MNAR sensitivity analysis.
5. Report **pre-imputation** missing rates and **imputed-value** shares separately; never treat imputed entries as true observations.

### Never Fill Constants Merely to Satisfy `NOT NULL`

Setting `birth_date='1900-01-01'` or `income=0` when birth date/income is unknown lets schema checks pass while corrupting downstream analytics. If legacy systems require sentinel constants, establish a **data contract** and distinguishing flags, and exclude sentinels from downstream calculations as real values.

## 8. Exclude From Use, Quarantine, or Delete: Three Distinct Actions

### 8.1. Exclude From a Calculation

When computing average delivery duration, rows missing `delivered_at` or `created_at` cannot yield duration. You may exclude them **solely from the duration calculation**, provided you:

- Disclose excluded row count and reason.
- Compare excluded vs. retained groups to surface selection bias.
- Preserve records in the source store and quality checks.
- Never use post-filter metrics to claim all orders delivered on time.

For example, undelivered orders naturally lack `delivered_at`, so averaging duration over **delivered** orders aligns with "completion time of delivered orders", yet cannot replace "on-time delivery rate of all committed orders".

### 8.2. Quarantine From a Risky Business Step

A `READY_TO_SHIP` order missing an address can be **quarantined** out of the shipping-label queue. The record stays in the system with reason `REQUIRED_ADDRESS_MISSING` and an assigned remediation owner; once a verified address arrives, rerun controls before releasing it.

Note: **quarantine does not fix underlying raw data quality**. If a dashboard counts only orders inside the shipping queue, address missingness may drop merely because bad rows moved to a separate queue. Maintain reporting over the **entire input population** alongside the **operationally eligible population**.

### 8.3. Deleting a Record

Deletion may fit retention policies, valid data-subject erasure requests, or verified disposable scratch records. However, **a missing field is insufficient reason to delete a transaction**. Deletion destroys audit trails, breaks foreign keys, and skews reporting denominators.

Any deletion decision must verify:

- Applicable legal/contractual rules and retention periods.
- Record role in settled transactions, downstream consumers, and audit logs.
- Data owner approval.
- Whether replacement records, safe snapshots, or tombstones/lineage are required.
- Impact on denominators and published metrics; whether recalculation and `REVISED` tagging are needed.

Never run `DELETE WHERE important_column IS NULL` as an unclassified "cleanup" step.

## 9. SQL/PostgreSQL: Measuring Contextual Missingness

Assume `staging_orders` stores one row per order in a snapshot:

```text
staging_orders(
    order_row_id BIGINT PRIMARY KEY,
    order_id TEXT,
    customer_id TEXT,
    source_system TEXT,
    delivery_method TEXT,
    order_status TEXT,
    shipping_address TEXT,
    order_at TIMESTAMPTZ,
    available_at TIMESTAMPTZ,
    snapshot_id TEXT
)
```

Illustrative conventions:

- `delivery_method` takes `SHIP` or `PICKUP`.
- For `SHIP` orders, address is **required** when `order_status IN ('PAID', 'READY_TO_SHIP')`.
- `SHIP` orders in `DRAFT` may omit address until status advances.
- `PICKUP` orders do not need a shipping address.
- Only `NULL` or spaces-only strings count as **missing address**; other placeholders require explicit rules. A non-blank address **does not prove accuracy**.

### 9.1. Classify First, Then Compute Rates

```sql
-- PostgreSQL. Evaluated on an existing immutable snapshot.
WITH scoped AS (
    SELECT
        order_row_id, order_id, source_system,
        delivery_method, order_status, shipping_address
    FROM staging_orders
    WHERE snapshot_id = 'orders-20261210-1200'
),
classified AS (
    SELECT s.*,
        CASE
            WHEN delivery_method IS NULL
              OR BTRIM(delivery_method) = ''
              OR order_status IS NULL
              OR BTRIM(order_status) = ''
                THEN 'UNKNOWN_APPLICABILITY'
            WHEN delivery_method = 'PICKUP'
                THEN 'NOT_APPLICABLE'
            WHEN delivery_method = 'SHIP'
              AND order_status = 'DRAFT'
                THEN 'NOT_YET_REQUIRED'
            WHEN delivery_method = 'SHIP'
              AND order_status IN ('PAID', 'READY_TO_SHIP')
              AND (shipping_address IS NULL
                OR BTRIM(shipping_address) = '')
                THEN 'MISSING_REQUIRED'
            WHEN delivery_method = 'SHIP'
              AND order_status IN ('PAID', 'READY_TO_SHIP')
                THEN 'OBSERVED'
            ELSE 'UNKNOWN_APPLICABILITY'
        END AS completeness_state
    FROM scoped AS s
),
aggregated AS (
    SELECT
        source_system,
        COUNT(*) AS total_rows,
        COUNT(*) FILTER (
            WHERE completeness_state = 'MISSING_REQUIRED'
        ) AS missing_required,
        COUNT(*) FILTER (
            WHERE completeness_state = 'OBSERVED'
        ) AS observed_required,
        COUNT(*) FILTER (
            WHERE completeness_state = 'NOT_APPLICABLE'
        ) AS not_applicable,
        COUNT(*) FILTER (
            WHERE completeness_state = 'NOT_YET_REQUIRED'
        ) AS not_yet_required,
        COUNT(*) FILTER (
            WHERE completeness_state = 'UNKNOWN_APPLICABILITY'
        ) AS unknown_applicability
    FROM classified
    GROUP BY source_system
)
SELECT *,
       ROUND(
           100.0 * missing_required
           / NULLIF(missing_required + observed_required, 0),
           2
       ) AS missing_pct_on_required_orders
FROM aggregated
ORDER BY source_system;
```

**How to read:** `missing_pct_on_required_orders` evaluates across orders **with confirmed applicability and past the mandatory milestone**. It excludes `PICKUP`, `DRAFT`, and unresolved cases from the denominator while reporting all their counts separately. If zero orders fall in the required set, the rate is `NULL`—**never** assume 0% missing.

If `delivery_method='DROP_SHIP'` or another unmapped status appears, this illustrative query classifies it as `UNKNOWN_APPLICABILITY`. Production systems should separate **domain validity** checks to distinguish "unknown code" from "missing value" rather than auto-declaring not applicable.

When working over event windows rather than snapshot IDs, add `order_at >= start AND order_at < end`, bound `available_at <= as_of`, and use history tracking if records update in place. Filtering only on current state to measure historical data introduces bias.

### 9.2. Profiling Recurring Missingness Shapes by Source

```sql
WITH profiled AS (
    SELECT
        source_system,
        order_status,
        CASE
            WHEN shipping_address IS NULL THEN 'NULL_VALUE'
            WHEN BTRIM(shipping_address) = '' THEN 'BLANK_TEXT'
            WHEN UPPER(BTRIM(shipping_address)) IN (
                'N/A', 'UNKNOWN'
            ) THEN 'PLACEHOLDER_REVIEW'
            ELSE 'NONBLANK_TEXT'
        END AS address_shape
    FROM staging_orders
    WHERE snapshot_id = 'orders-20261210-1200'
)
SELECT
    source_system, order_status, address_shape,
    COUNT(*) AS row_count
FROM profiled
GROUP BY source_system, order_status, address_shape
ORDER BY source_system, order_status, row_count DESC;
```

This query **only profiles representations** without auto-classifying every placeholder as missing. `'UNKNOWN'` might be permitted in some flows and forbidden in others. Profiling guides explicit mapping and rule versioning per source.

## 10. SQL: Enriching From Order-Specific Confirmations Without Copying Customer Profiles

Assume a table storing **address confirmation evidence per individual order**:

```text
order_address_confirmations(
    reference_id TEXT PRIMARY KEY,
    order_id TEXT,
    confirmed_address TEXT,
    confirmed_at TIMESTAMPTZ,
    recorded_at TIMESTAMPTZ,
    approval_status TEXT
)
```

Assume `approval_status='APPROVED'` means evidence was verified through an approved workflow and authorized for shipping. Verify `order_id` is globally unique; if unique only per source, join on `source_system` as well. Never substitute `customer_default_address` for `order_address_confirmation` without evidence the customer selected that address for this order.

Goal: produce an **effective value in query output** while preserving raw `shipping_address`:

```sql
WITH params AS (
    SELECT TIMESTAMPTZ '2026-12-10 12:00:00+07' AS as_of
),
source_orders AS (
    SELECT o.*
    FROM staging_orders AS o
    WHERE o.snapshot_id = 'orders-20261210-1200'
),
confirmed AS (
    SELECT
        o.order_row_id,
        o.order_id,
        o.shipping_address AS shipping_address_raw,
        COUNT(c.reference_id) AS confirmed_count,
        MAX(c.reference_id) AS candidate_reference_id,
        MAX(c.confirmed_address) AS candidate_address
    FROM source_orders AS o
    CROSS JOIN params AS p
    LEFT JOIN order_address_confirmations AS c
      ON c.order_id = o.order_id
     AND c.approval_status = 'APPROVED'
     AND c.confirmed_at <= p.as_of
     AND c.recorded_at <= p.as_of
     AND c.confirmed_address IS NOT NULL
     AND BTRIM(c.confirmed_address) <> ''
    GROUP BY o.order_row_id, o.order_id, o.shipping_address
)
SELECT
    order_row_id,
    order_id,
    shipping_address_raw,
    CASE
        WHEN shipping_address_raw IS NOT NULL
         AND BTRIM(shipping_address_raw) <> ''
            THEN shipping_address_raw
        WHEN confirmed_count = 1
            THEN candidate_address
        ELSE NULL
    END AS shipping_address_effective,
    CASE
        WHEN shipping_address_raw IS NOT NULL
         AND BTRIM(shipping_address_raw) <> ''
            THEN 'KEEP_OBSERVED'
        WHEN confirmed_count = 1
            THEN 'ENRICH_FROM_VERIFIED_ORDER_CONFIRMATION'
        WHEN confirmed_count > 1
            THEN 'AMBIGUOUS_EVIDENCE'
        ELSE 'KEEP_MISSING_NO_TRUSTED_EVIDENCE'
    END AS decision_code,
    CASE WHEN confirmed_count = 1
        THEN candidate_reference_id END AS evidence_id,
    confirmed_count
FROM confirmed
ORDER BY order_row_id;
```

**Why is `COUNT(c.reference_id)` critical?** If two valid confirmations exist for one order, never let `MAX(confirmed_address)` pick arbitrarily. `MAX` in the CTE supplies values **only when exactly one candidate exists**. Multiple candidates must flag `AMBIGUOUS_EVIDENCE` and trigger investigation of versioning or revocation rules.

This query is **not yet a complete shipping policy** because:

- You must restrict enrichment to orders **eligible to require an address**. Here observed values are preserved unconditionally, whereas a production pipeline checks `delivery_method` and `order_status` before using `effective`.
- A confirmation recorded before cutoff might **no longer be valid at shipping time**; production needs validity windows/revocation or business latest-confirmation policy.
- Non-blank yet wrong `shipping_address_raw` must not be silently overwritten from a second source: that is a **consistency/accuracy** conflict needing explicit resolution rules.
- `order_row_id` must be unique in the snapshot, and results should store `rule_version`, `snapshot_id`, `as_of`, and evidence for reproducibility.
- Addresses are **personal data**; never log raw addresses into error tables or dashboards. Store results in access-controlled storage.

### Safety Principles When Running `UPDATE`

In practice exercises, prefer `SELECT` generating **derived outputs**. If operational tables must be updated, enforce approval controls, key constraints, idempotency, before/after audit logging, and concurrency checks. Never run bulk `UPDATE ... SET shipping_address = COALESCE(shipping_address, default_address)` without verifying semantics, subject identity, and effective time of `default_address`.

## 11. Java 17+: Modeling Justified Decisions

A control component can return **action** and **reason** separately from the effective value. The Java 17+ example below uses only **order-specific address evidence** approved before cutoff; multiple valid evidences trigger conflict review rather than random selection.

```java
import java.time.Instant;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;

public class MissingAddressPolicy {
    enum Action {
        NOT_APPLICABLE, KEEP_PENDING,
        KEEP_OBSERVED, ENRICH_VERIFIED,
        QUARANTINE, REVIEW_CONTEXT, REVIEW_CONFLICT
    }

    record Order(
        String orderId,
        String deliveryMethod,
        String status,
        String rawAddress
    ) {}

    record AddressEvidence(
        String evidenceId,
        String orderId,
        String address,
        Instant confirmedAt,
        Instant recordedAt,
        boolean approved
    ) {}

    record Decision(
        Action action,
        String reasonCode,
        String evidenceId
    ) {}

    static boolean missing(String value) {
        return value == null || value.isBlank();
    }

    static Decision decide(
        Order order,
        List<AddressEvidence> evidences,
        Instant asOf
    ) {
        Objects.requireNonNull(order);
        Objects.requireNonNull(evidences);
        Objects.requireNonNull(asOf);

        if (missing(order.deliveryMethod()) || missing(order.status())) {
            return new Decision(
                Action.REVIEW_CONTEXT, "UNKNOWN_APPLICABILITY", null
            );
        }
        if ("PICKUP".equals(order.deliveryMethod())) {
            return new Decision(
                Action.NOT_APPLICABLE, "NO_DELIVERY_ADDRESS_NEEDED", null
            );
        }
        if (!"SHIP".equals(order.deliveryMethod())) {
            return new Decision(
                Action.REVIEW_CONTEXT, "UNKNOWN_DELIVERY_METHOD", null
            );
        }
        if ("DRAFT".equals(order.status())) {
            return new Decision(
                Action.KEEP_PENDING, "NOT_YET_REQUIRED", null
            );
        }
        if (!"PAID".equals(order.status())
                && !"READY_TO_SHIP".equals(order.status())) {
            return new Decision(
                Action.REVIEW_CONTEXT, "UNMAPPED_ORDER_STATUS", null
            );
        }
        if (!missing(order.rawAddress())) {
            return new Decision(
                Action.KEEP_OBSERVED, "RAW_ADDRESS_PRESENT", null
            );
        }

        List<AddressEvidence> accepted = evidences.stream()
            .filter(Objects::nonNull)
            .filter(e -> e.approved()
                && Objects.equals(e.orderId(), order.orderId())
                && !missing(e.address())
                && e.confirmedAt() != null
                && e.recordedAt() != null
                && !e.confirmedAt().isAfter(asOf)
                && !e.recordedAt().isAfter(asOf))
            .sorted(Comparator.comparing(AddressEvidence::evidenceId))
            .toList();

        if (accepted.size() == 1) {
            return new Decision(
                Action.ENRICH_VERIFIED,
                "VERIFIED_ORDER_CONFIRMATION",
                accepted.get(0).evidenceId()
            );
        }
        if (accepted.size() > 1) {
            return new Decision(
                Action.REVIEW_CONFLICT, "AMBIGUOUS_EVIDENCE", null
            );
        }
        return new Decision(
            Action.QUARANTINE, "REQUIRED_ADDRESS_MISSING", null
        );
    }

    public static void main(String[] args) {
        Order order = new Order("O-101", "SHIP", "READY_TO_SHIP", null);
        Instant asOf = Instant.parse("2026-12-10T05:00:00Z");
        Decision decision = decide(order, List.of(), asOf);
        System.out.println(decision.action()); // QUARANTINE
        System.out.println(decision.reasonCode());
    }
}
```

Here, a non-blank address returns only `KEEP_OBSERVED`; **it does not prove accuracy, deliverability, or customer confirmation**. Returning `ENRICH_VERIFIED` also **does not auto-update the address**: an authorized operational component fetches the evidence by `evidenceId`, verifies applicability, and writes audited results. `Decision` intentionally **omits the raw address** to prevent PII leakage in logs.

At high volume, never scan the entire `evidences` list per order. Query by key, use ID/version indexes/caches, or execute controlled joins. Where validity windows or revocations exist, candidate filters must check active status and point-in-time version selection rules.

## 12. Tracking Raw Quality, Post-Treatment Quality, and Usable Coverage

After handling missingness, retain **three distinct metric families**:

| Metric | Numerator / Denominator | Question |
| --- | --- | --- |
| **Raw required-missing rate** | Required rows missing in raw snapshot / rows in required set | How complete was data sent by the source? |
| **Verified enrichment rate** | Rows enriched from valid evidence / raw required-missing rows | How much did we recover with verified proof? |
| **Residual missing rate** | Rows still missing post-enrichment / **same original required set** | After treatment, how much backlog remains from the original set? |
| **Unverified imputation share** | Estimated values / values entering analysis | How much data is not direct observation/confirmation? |
| **Operational eligibility rate** | Rows cleared to proceed / rows needing that business step | How much data reached downstream tasks? |
| **Quarantine backlog** | Held failing cases by age and impact | Is the unresolved backlog growing or shrinking? |
| **Exclusion rate** | Rows excluded from an analysis / total target population | How much data did the analytical output leave out? |

Once data is enriched, re-run **validity, consistency, and accuracy** checks as required—filling a blank never automatically satisfies all six dimensions. Separately label **verified**, **rule-derived**, and **imputed** values so consumers know confidence levels.

### Illustrative Example on Denominators

Suppose a batch has **1,200 orders**:

- **800** `SHIP` orders have reached an address-required state, of which **80** lack an address.
- **400** `PICKUP` orders; **250** lack an address yet are **not applicable**, excluded from shipping-address failures.
- Among the 80 required-missing orders, **20** are enriched using **order-specific, eligible address confirmations**.
- **60** remain missing: **40** `READY_TO_SHIP` orders are quarantined from label generation, and **20** `PAID` orders remain pending buyer input per assumed policy.

Then:

\[
\text{Raw missing rate}=\frac{80}{800}=10\%.
\]

\[
\text{Verified enrichment rate}=\frac{20}{80}=25\%.
\]

\[
\text{Residual missing rate}=\frac{60}{800}=7.5\%.
\]

**Quarantining 40 orders does not lower the raw missing rate.** Inspecting only the 760 orders remaining in an operational stream post-quarantine and enrichment shows missingness of \(20/760 \approx 2.63\%\), yet that uses a **different denominator** and must never be compared directly against the original 10% as proof all errors were fixed. Reports must show both the 40 quarantined and 20 pending orders.

Groups in this example are assumed **non-overlapping**; in real data, one order may span multiple runs or change status across snapshots. Metrics must pin `run_id`/`snapshot_id` and unique order keys before summing.

## 13. Operationalizing Missingness Handling in Pipelines

A practical workflow can operate as:

```mermaid
flowchart TD
    A["Input snapshot/batch + profiling"] --> B["Check contextual requirements"]
    B --> C["Persist missing_state and evidence"]
    C --> D{"Treatment policy"}
    D -->|"Not applicable / not due"| E["Keep missing with flag and recheck trigger"]
    D -->|"Verified source exists"| F["Enrich derived value, retain raw and provenance"]
    D -->|"Required missing, high risk"| G["Quarantine/block business step"]
    D -->|"Analysis permits estimation"| H["Separate imputation + flag"]
    F --> I["Re-check validity/accuracy"]
    E --> J["Metrics and dashboard"]
    G --> J
    H --> J
    I --> J
    J --> K["Fix source, backfill, re-evaluate"]
```

Key operational requirements:

1. **Versioned rules and owners:** who approves making an address mandatory, which enrichment sources are allowed, and when to quarantine.
2. **Lineage and idempotency:** job retries must not create duplicate corrections or double-count errors; key on `(snapshot_id, record_key, rule_version, decision_version)`.
3. **Controlled re-evaluation:** when late evidence arrives, write a new version and update downstream without silently altering closed figures.
4. **Sensitive data governance:** never embed raw addresses, phone numbers, incomes, or PII in error logs; store evidence in access-controlled tables.
5. **Risk-based alerting:** an addressless order awaiting shipping label outweighs an optional description; tie thresholds to SLAs and business impact.
6. **Keep failed sets visible:** even when excluded from a calculation or operational queue, preserve input-set reporting and open backlog metrics.

### Separating Remediation States From Quality Outcomes

A record can hold `quality_outcome=FAIL` alongside `remediation_state=WAITING_FOR_CUSTOMER`. Once supplemented cleanly, a fresh evaluation can produce `quality_outcome=PASS` and `remediation_state=RESOLVED`. Do not erase the old `FAIL` outcome; it accurately describes the prior snapshot and measures time-to-detect and time-to-resolve.

Conversely, if supporting evidence is uncertain, outcome may be `INDETERMINATE` and remediation `NEEDS_REVIEW`. Never equate "treatment executed" with "complete and accurate data".

## 14. Common Pitfalls

| Pitfall | Consequence | Safeguard |
| --- | --- | --- |
| Using `COUNT(column)` as total rows | `NULL` vanishes from denominator | Use `COUNT(*)` and `COUNT(*) FILTER` over explicit scope |
| Counting `NULL` across all entities | Non-applicable records flagged missing | Define mandatory conditions first |
| Replacing `NULL` with `0` or fake dates | Raises non-null rate while corrupting semantics | Keep missing or use contracted sentinels with flags |
| Filling default address from customer profile | Risks shipping to wrong address | Use only order-specific, point-in-time confirmations |
| Filling mean/mode to "fix" transactions | Turns estimates into fake financial figures | Impute only when task permits, with provenance |
| Deleting all missing rows | Destroys history and biases analytical samples | Quarantine or exclude by usage; never delete without basis |
| Reporting "quality improved" after filtering errors | Rates rise solely from shrinking denominator | Publish raw, post-treatment, and exclusion rates separately |
| Using current reference for old snapshots | Leaks future information, breaks reproducibility | Use as-of valid evidence and versions |
| Failing to track missing/conflicting references | Wrong joins or arbitrary picks | Emit `NO_REFERENCE`/`AMBIGUOUS_EVIDENCE` states |
| Overwriting raw values | Cannot audit what changed or why | Retain raw + effective + evidence + version |
| Skipping checks after enrichment | Value present yet invalid/inaccurate | Rerun validity, accuracy, and consistency checks |
| Ignoring late-arriving events | Initially missing, later arrives without updating report | Store cutoffs, versions, and re-evaluation triggers |
| Complete-case analysis without reporting coverage | Misjudges high-missingness customer/order segments | Disclose exclusion rate and bias checks |

## 15. Case Study Exercise

An e-commerce company holds end-of-day snapshot order data. You own the data quality policy for `shipping_address`, `coupon_code`, and `payment_amount_vnd`.

Initial facts:

- `shipping_address` is blank on some home-delivery orders and many store-pickup orders.
- `coupon_code` is blank on most orders not using a promo code.
- `payment_amount_vnd` is blank on some unpaid orders and a few orders marked `PAID`.
- The customer system holds `default_address`, yet an order may ship to someone else.
- The payment system stores confirmed/reconciled payment events, though data can arrive late.

**Practice questions:**

1. Build a `required_when` matrix per attribute by order status and transaction type. Specify when `NULL` is **not applicable**, **not yet due**, **required missing**, or **unverifiable**.
2. Should `default_address` fill `shipping_address` on `READY_TO_SHIP` orders? If not, what evidence justifies using a specific address?
3. Should blank `coupon_code` be filled with `"NONE"`? Explain when doing so serves solely as an **analytical label** and how to retain raw values.
4. `payment_amount_vnd` on a `PAID` order is missing while similar orders have median 200,000 VND. Can 200,000 VND be filled as collected revenue? Propose the proper reconciliation source.
5. If a batch has 800 delivery orders past the address milestone with 80 missing, 20 enriched via order-specific evidence, 40 quarantined, and 20 pending, compute **raw missing rate**, **verified enrichment rate**, and **residual missing rate**, and explain why quarantine does not make input data less missing.
6. Design a minimal check record containing `rule_id`, `rule_version`, `record_key`, `missing_state`, `decision_code`, `evidence_id`, `as_of`, and `remediation_state`; specify where sensitive addresses are stored.
7. Suppose missing `payment_id` concentrates in failed transactions. How does deleting all ID-less rows before computing failure rates introduce bias? How would you report coverage and sensitivity analysis?

**Self-check hints:** Never auto-fill customer default addresses onto orders without proof the customer selected that address for the order. Blank `coupon_code` can mean "not applicable" on non-coupon orders; if emitting `"NONE"`, place it in a derived field and preserve raw. Collected revenue must rely on authoritative payment events at the same cutoff, never a median. For Question 5: **10%**, **25%**, and **7.5%**, while the 40 quarantined orders remain part of the raw snapshot's missing set.

## Checklist for Justified Decision-Making

- [ ] Defined grain, window, snapshot, and **mandatory business conditions**.
- [ ] Distinguished `NULL`, blank, placeholder, missing row, not applicable, and missing context.
- [ ] Profiled missingness rates across sources, channels, time, key segments, and impact.
- [ ] Examined missingness assumptions; never treated MCAR/MAR/MNAR as proven without basis.
- [ ] Evaluated keeping missing, verifying/enriching, imputing, quarantining, and excluding from usage.
- [ ] Never fabricated values to satisfy `NOT NULL` or beautify dashboards.
- [ ] For enrichment, guaranteed exact entity, semantics, timing, source, usage rights, and evidence uniqueness.
- [ ] Preserved `raw` and `effective`, provenance, `rule_version`, `as_of`, and change history.
- [ ] Restricted imputation to permitted tasks, with flags and bias/leakage checks.
- [ ] Ensured quarantine or usage exclusion **never equals deleting raw records** or claiming improved raw quality.
- [ ] Reported raw, residual, verified enrichment, imputed share, exclusion, and quarantine backlog metrics separately.
- [ ] Re-ran validity/accuracy/consistency checks after treatment.
- [ ] Assigned owners, SLAs, alerts, and auditable backfill/retry procedures.

## Takeaways

**Keeping missing**, **enriching**, and **excluding** can all be valid choices—but only when aligned with **intended use, mandatory status, evidence, and business impact**. A `NULL` is often more honest than a guessed number or string. Justified enrichment preserves **authoritative source, timing, version, and history**; analytical exclusion or quarantine preserves **input denominators and open backlogs**. In **DATA_QUALITY**, the goal is trustworthy data for decisions, not simply raising non-blank cell percentages.
