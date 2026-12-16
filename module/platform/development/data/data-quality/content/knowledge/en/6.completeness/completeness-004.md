# Measuring Completeness at Field Level and Record Level

**Chapter:** Completeness  
**Module:** `DATA_QUALITY`

A table with 100% non-empty `order_id` values **does not mean** the system received all orders. Conversely, receiving 1,000/1,000 expected source events **does not mean** every event contains all fields required by the business. When assessing **completeness**, we must distinguish what is expected to be present, whether expectation sits at the **field level**, **data-row level**, or **record-population level**, and which source supplies that expectation.

In `DATA_QUALITY`, the goal is not merely format checking, but evaluating whether data is **complete enough for a specific decision**. This lesson uses an order-event stream scenario, practices data profiling in SQL/Java, and designs pipeline monitoring and missing-data handling.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **field-level completeness**, **per-record attribute completeness**, and **record-count completeness against source expectations**.
2. Define when a field is **required**, **not applicable**, or **missing context**, and compute appropriate numerators and denominators.
3. Compute field completeness, row completeness, and record coverage without confusing physical rows with business entities.
4. Use SQL to profile missing fields and **anti-join** expected records against received records; use Java to check per-event completeness.
5. Spot traps involving `NULL`, empty strings, duplicate keys, late arrivals, cutoff snapshots, and record quarantine.
6. Integrate findings into rules, metrics, alerts, and auditable backfill workflows.

## 1. Three Distinct Questions About Completeness

| Level | Primary Question | Example | Required Basis |
| --- | --- | --- | --- |
| **Field / attribute completeness** | Among records **required to carry field X**, how many actually have a value for X? | Share of registered-customer orders having `customer_id`. | Business rules on required fields and applicability conditions. |
| **Row completeness** | Does each record contain **all fields required for itself**? | An order has `order_id`, `currency`, and customer ID if registered. | Set of required fields, conditional branches, and missing-context handling. |
| **Record/population coverage** | Did the system receive all **records/events that should have appeared**? | Source published 1,000 events; how many IDs from that list reached the target? | Manifest, ID/sequence list, or reconciliation basis from an authoritative source. |

Some references use "record completeness" to mean **a record having all fields**, while others mean **no missing records in the population**. Therefore, this lesson explicitly uses **row completeness (attributes complete within a row)** and **record coverage (all expected records received)** to prevent a single metric name from carrying two meanings.

### Simple Example: 100% Value Completeness Yet Missing Data

Suppose a source has 100 orders to transfer to analytics. The target receives **90 orders**, and all 90 have a non-empty `order_id`.

- **`order_id` field completeness on received data:** 90/90 = **100%**.
- **Record coverage against source list:** 90/100 = **90%**, assuming those 90 keys in target belong to the 100 expected keys.

There is no contradiction: the two metrics use **different denominators** and answer **different questions**. A `COUNT(*)` query on the target table cannot catch the 10 orders that **never arrived** without source expectations.

## 2. Define "Complete" Before Measuring

### 2.1. "Having a Value" Does Not Always Mean "Usable"

Missing-data analysis may require recognizing multiple forms:

| Value | Potential Issue | Assessment Approach |
| --- | --- | --- |
| `NULL` | No value present. | Usually missing if field is required. |
| Empty string `''` or whitespace-only | Column appears populated yet carries no content. | Can count as missing for text fields per contract. |
| `'UNKNOWN'`, `'N/A'`, `'-'` | Source-agreed sentinel tokens. | Count as missing only when contract confirms they signify unknown/N/A; do not arbitrarily group all strings. |
| Number `0`, date `1970-01-01` | Could be valid value or placeholder. | Do not assume missing without business confirmation. |
| Customer ID `'C-117'` | Field has value yet may not match a real customer. | **Completeness passes** on presence, but needs separate **validity/accuracy** rules. |
| Absent record | No fields exist to check. | Needs **record coverage** and expected source info. |

**Do not equate completeness with correctness.** A non-empty yet malformed email is a **validity** issue; a well-formatted customer ID pointing to the wrong person is an **accuracy/consistency** issue; a fully populated event arriving past deadline is a **timeliness** issue. **Uniqueness** and **completeness** also interact: a replayed event does not increase the count of distinct logical events delivered.

### 2.2. Mandatory Status Depends on Context

Suppose the contract states:

- `customer_type = 'REGISTERED'`: `customer_id` is **required**.
- `customer_type = 'GUEST'`: `customer_id` is **not required**; absence does not violate this rule.
- `customer_type` missing or outside both values: **context unclear** to decide whether `customer_id` is mandatory; needs a separate context-check rule.

| Event | `customer_type` | `customer_id` | `customer_id` Completeness Result |
| --- | --- | --- | --- |
| E01 | `REGISTERED` | `C-17` | **PASS** |
| E02 | `REGISTERED` | `NULL` | **FAIL** |
| E03 | `GUEST` | `NULL` | **NOT_APPLICABLE** |
| E04 | `NULL` | `NULL` | **UNKNOWN_CONTEXT**, not PASS or N/A |

Counts of **NOT_APPLICABLE**, **UNKNOWN_CONTEXT**, and **EXEMPTED** records (approved exemptions, if supported) should be reported separately. Never count exempted records as carrying real values.

### 2.3. Pin Time, Grain, and Business Key

In a raw event ingestion table, one row may represent **one physical ingestion attempt**, whereas retries carrying the same `event_id` represent **one logical event**. To measure customer ID presence across **logical events**, first verify ID stability, rule out payload conflicts, and handle duplicates per contract. To measure transmission errors, you might use the **ingestion attempt** grain instead.

Every metric must state:

- **Entity:** order, line item, version, or logical event?
- **Key:** e.g., `(tenant_id, source_system, event_id)`; can it be reused across sources?
- **Window:** based on `event_at` or `ingested_at`, timezone, inclusive/exclusive bounds?
- **As-of:** observed up to what point? Are late arrivals after cutoff re-measured?
- **Mandatory rules:** which record types require each field?
- **Data layer:** raw table, deduplicated canonical table, or user-facing table?

Without specifying these elements, comparing rates across two days or two sources easily yields wrong conclusions.

## 3. Field-Level Completeness Metrics

Let \(A_f\) be the set of **in-scope entities where field \(f\) is required**, and \(V_f\) be the subset of \(A_f\) having a value **present per agreed standard**:

\[
\operatorname{FieldCompleteness}(f)
=\frac{|V_f|}{|A_f|}\times100\%, \qquad |A_f|>0.
\]

**The denominator is not always total rows.** For `customer_id`, if only `REGISTERED` requires it, the denominator is context-valid `REGISTERED` events—never add `GUEST` just to inflate the rate.

Example: out of **940 expected logical events that arrived**:

- **840** `REGISTERED` events and **100** `GUEST` events.
- **28** `REGISTERED` events missing `customer_id`.
- **10** events missing `currency` (assumed required for both event types in this example).

Then:

\[
\operatorname{FieldCompleteness}(\texttt{customer\_id})
=\frac{840-28}{840}\times100\%
\approx96.67\%.
\]

\[
\operatorname{FieldCompleteness}(\texttt{currency})
=\frac{940-10}{940}\times100\%
\approx98.94\%.
\]

These two rates **do not** reveal how many records contain both fields simultaneously. Measuring that requires checking **row by row**.

### Fields Typically Requiring Individual Profiling

| Field Group | Examples | Questions to Clarify |
| --- | --- | --- |
| Business keys | `tenant_id`, `source_system`, `event_id` | If one component is missing, can the event be identified? |
| Key attributes | `customer_id`, `currency`, `amount` | Mandatory for which business types? Is `0` valid? |
| Timestamps | `event_at`, `ingested_at` | Does missing timestamp prevent measuring latency or cutoff? |
| References | `payment_id`, `order_id` | Are certain event types allowed to omit them? |
| Optional data | `note`, `campaign_code` | Is absence actually an error or simply low feature adoption? |

When a field has zero eligible entities in the period (\(|A_f|=0\)), the metric is **undetermined/not applicable**; never auto-publish 100%.

## 4. Row-Level Completeness: All Required Fields Must Be Present

For each event \(i\), let \(R_i\) be the set of fields **required under that event's context**. Define:

\[
\operatorname{RowComplete}(i)
=\begin{cases}
1 & \text{when every } f\in R_i \text{ has a value},\\
0 & \text{when any required field is missing}.
\end{cases}
\]

If \(R_i\) cannot be determined because `customer_type` is broken, emit a separate **UNKNOWN_CONTEXT** status rather than forcing `PASS`. When measuring row completeness across the group with known context:

\[
\operatorname{RowCompleteness}
=\frac{\text{records with all required fields present}}
{\text{eligible records with determined context}}\times100\%.
\]

Also publish the count/share of **insufficient context** over all observed records.

### Why Can't You Average Two Field Rates?

Suppose 100 records have two required fields `A` and `B`, each **90%** complete:

- If the **10 records missing A** are the exact same **10 records missing B**, **90/100 records** have both.
- If **10 records miss A** and **10 different records miss B**, only **80/100 records** have both.

Thus, **90% per field cannot prove 90% row completeness**. You must inspect the intersection of failures by record key. Averaging field rates can also mask failures on a critical field.

### Continuing the 940-Event Example

Suppose all **10 cases missing `currency`** belong to `REGISTERED`, and **6 of them** overlap with the **28 events missing `customer_id`**. All other required fields across the 940 events are present:

- Events missing at least one of the two fields: \(28+10-6=32\).
- Events **complete across all conditional rules**: \(940-32=908\).
- **Row completeness**: \(908/940\approx96.60\%\).

If a report only states "`customer_id` is 96.67% and `currency` is 98.94%" without row-level measurement, consumers do not know **how many events are immediately usable**.

## 5. Record-Population Completeness: Comparing Expected vs. Received

To know **which records** are missing, define the expected population:

- \(E\): set of **expected logical keys** published by an authoritative source.
- \(R\): set of **logical keys observed at target** before the cutoff.
- \(E\cap R\): expected keys that arrived.
- \(E\setminus R\): keys **missing at target**.
- \(R\setminus E\): keys received yet **not in the expected set under the same definition** (investigate rather than assuming all are errors).

Once \(E\) is confirmed complete, unique, and stable for the measurement scope:

\[
\operatorname{RecordCoverage}
=\frac{|E\cap R|}{|E|}\times100\%,\qquad |E|>0.
\]

### Example: List of 1,000 Expected Events

Tenant `A`'s `WEB` source publishes **1,000 distinct logical event IDs** occurring in one day. Before cutoff:

- Target records **970 distinct logical keys** in the relevant observed set.
- Of these, **940 keys** belong to the 1,000 expected IDs.
- **30 keys** are not in the expected list.
- Raw stream has **50 duplicate ingestions** from retries, making physical ingestion rows total **1,020**.

Summary:

| Quantity | Value | Interpretation |
| --- | ---: | --- |
| `|E|` | **1,000** | Logical events committed by source. |
| `|E∩R|` | **940** | Expected logical events present at target. |
| `|E\R|` | **60** | Source-expected events missing at target. |
| `|R\E|` | **30** | Target events outside expected list. |
| `|R|` | **970** | Distinct logical keys observed. |
| Physical ingestions | **1,020** | Includes 50 retry rows, **not** 1,020 logical events. |

\[
\operatorname{RecordCoverage} = \frac{940}{1\,000}\times100\% = \boxed{94\%}.
\]

Reporting \(1{,}020/1{,}000=102\%\) or \(970/1{,}000=97\%\) as completeness is wrong: **retransmitted rows** and **unexpected keys** cannot compensate for the 60 missing expected events.

### 5.1. When Are 30 "Unexpected" Keys Not Errors?

This can happen due to differences between event time and ingestion time, an unupdated manifest, tenant/source scope changes, test transactions, or unstable event IDs. Measure `unexpected_count` separately and investigate the source contract instead of deleting them immediately.

**Prerequisite:** the source list is reliable and finalized on time. If the source only publishes a **total count of 1,000** without IDs, you can detect a volume discrepancy but **cannot tell which 60 IDs are missing**, nor rule out missing and extra records canceling each other out.

### 5.2. Late Arrivals and As-Of

An event generated at **23:58 on Nov 01** and ingested at **00:03 on Nov 02** still belongs to the **Nov 01 `event_at`** period if it arrives before cutoff. With a 06:00 Nov 02 cutoff, an event arriving after 06:00 **does not count as present at that as-of**, even if later backfilled cleanly.

After backfill, you can report:

- **Coverage at original as-of:** 94%.
- **Recovered coverage at new as-of:** e.g., 98% after receiving 40 additional expected IDs.
- **Original-period timeliness:** late events must remain logged as timeliness breaches; backfill does not turn a late event into an on-time event.

That is why completeness and timeliness are **related yet non-interchangeable**.

## 6. SQL: Measuring Record-Population Completeness via Key Reconciliation

Assume PostgreSQL has two tables:

~~~text
expected_event_manifest(
    tenant_id TEXT,
    source_system TEXT,
    event_id TEXT,
    event_at TIMESTAMPTZ,
    published_at TIMESTAMPTZ
)

raw_event_ingest(
    ingest_id BIGINT,
    tenant_id TEXT,
    source_system TEXT,
    event_id TEXT,
    customer_type TEXT,
    customer_id TEXT,
    currency TEXT,
    event_at TIMESTAMPTZ,
    ingested_at TIMESTAMPTZ
)
~~~

**Assumptions:** per contract, the logical event key is `(tenant_id, source_system, event_id)` and is not reused across reconciled periods. `expected_event_manifest` holds source-committed events finalized by `as_of`; if the manifest changes, store versions. Scope is `tenant=A`, `source=WEB` events occurring on 2026-11-01 in UTC+07, counting only target ingestions with `ingested_at` no later than 06:00 on 2026-11-02.

### 6.1. Counting Expected, Present, and Missing

~~~sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-11-01 00:00:00+07' AS window_start,
        TIMESTAMPTZ '2026-11-02 00:00:00+07' AS window_end,
        TIMESTAMPTZ '2026-11-02 06:00:00+07' AS as_of
),
expected AS (
    -- Valid keys; missing keys in manifest must be checked separately.
    SELECT DISTINCT m.tenant_id, m.source_system, m.event_id
    FROM expected_event_manifest AS m
    CROSS JOIN params AS p
    WHERE m.tenant_id = 'A'
      AND m.source_system = 'WEB'
      AND m.event_at >= p.window_start
      AND m.event_at < p.window_end
      AND m.published_at <= p.as_of
      AND m.event_id IS NOT NULL AND BTRIM(m.event_id) <> ''
),
received AS (
    SELECT DISTINCT r.tenant_id, r.source_system, r.event_id
    FROM raw_event_ingest AS r
    CROSS JOIN params AS p
    WHERE r.tenant_id = 'A'
      AND r.source_system = 'WEB'
      AND r.ingested_at <= p.as_of
      AND r.event_id IS NOT NULL AND BTRIM(r.event_id) <> ''
),
coverage AS (
    SELECT
        e.tenant_id, e.source_system, e.event_id,
        CASE WHEN r.event_id IS NOT NULL THEN 1 ELSE 0 END AS arrived
    FROM expected AS e
    LEFT JOIN received AS r
      ON r.tenant_id = e.tenant_id
     AND r.source_system = e.source_system
     AND r.event_id = e.event_id
)
SELECT
    COUNT(*) AS expected_events,
    COALESCE(SUM(arrived), 0) AS received_expected_events,
    COUNT(*) - COALESCE(SUM(arrived), 0) AS missing_expected_events,
    ROUND(
        100.0 * SUM(arrived) / NULLIF(COUNT(*), 0), 2
    ) AS record_coverage_pct
FROM coverage;
~~~

**Why does the query use `DISTINCT`?** To count **logical event IDs** rather than duplicate source publications or target retries. However, `DISTINCT` does not fix data bugs: a separate check must flag **duplicate manifest keys, blank IDs, and same-ID conflicting payloads** and save evidence. Bad rows must not vanish silently from quality reports.

**Why not filter `raw_event_ingest.event_at` in the `received` CTE?** When reconciling an event **already present in the expected ID set**, you want to find that ID across all ingestions up to `as_of`, even if the target record's timestamp drifted. Timestamp errors are logged by a separate rule. This relies on `event_id` being stable in the identifier namespace; if IDs repeat daily, include the source-confirmed date/key component.

The query returns **NULL** when there are zero expected events; never turn `NULL` into 100%. A period with an empty manifest may mean the source failed to publish or encountered an error, not necessarily "zero events expected".

### 6.2. Listing Missing Events for Remediation

Reuse the **three CTEs `params`, `expected`, `received`** from above and replace `coverage` and `SELECT` with:

~~~sql
SELECT e.tenant_id, e.source_system, e.event_id
FROM expected AS e
WHERE NOT EXISTS (
    SELECT 1
    FROM received AS r
    WHERE r.tenant_id = e.tenant_id
      AND r.source_system = e.source_system
      AND r.event_id = e.event_id
)
ORDER BY e.event_id;
~~~

This is the **anti-join** finding \(E\setminus R\). This list lets you request replay of **the exact missing events**, inspect queues/dead-letter queues, and verify post-backfill results. When the source only provides totals without IDs, an exact record-level anti-join is impossible.

### 6.3. Counting Excess Ingestions and Missing Keys in Raw

So coverage rates do not mask idempotency errors and missing keys:

~~~sql
WITH scoped AS (
    SELECT r.*
    FROM raw_event_ingest AS r
    WHERE r.tenant_id = 'A'
      AND r.source_system = 'WEB'
      AND r.ingested_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND r.ingested_at <  TIMESTAMPTZ '2026-11-02 06:00:00+07'
),
invalid_keys AS (
    SELECT COUNT(*) AS missing_event_id_rows
    FROM scoped
    WHERE event_id IS NULL OR BTRIM(event_id) = ''
),
repeated_keys AS (
    SELECT COALESCE(SUM(copies - 1), 0) AS extra_received_copies
    FROM (
        SELECT COUNT(*) AS copies
        FROM scoped
        WHERE event_id IS NOT NULL AND BTRIM(event_id) <> ''
        GROUP BY tenant_id, source_system, event_id
        HAVING COUNT(*) > 1
    ) AS groups_with_copies
)
SELECT i.missing_event_id_rows, d.extra_received_copies
FROM invalid_keys AS i
CROSS JOIN repeated_keys AS d;
~~~

These results are **fundamentally different** from coverage:

- `missing_event_id_rows` counts ingestion attempts lacking a required key component.
- `extra_received_copies` counts **excess rows** beyond one copy per valid key in the chosen ingestion window. These are replay candidates; inspect payloads for conflicts.
- To reproduce the 50 excess rows in the **full illustrative dataset**, use the exact matching observed set and window; **never compare counts from two different scopes** as if they shared a denominator.

For multi-tenant/multi-source raw tables, include the full identifier namespace in grouping rather than `event_id` alone if different sources can emit the same ID.

## 7. SQL: Measuring Field and Row Completeness on Normalized Events

Suppose normalization produced `canonical_event`, **one row per valid logical event key** after checking duplicates/conflicts, with columns:

~~~text
tenant_id TEXT
source_system TEXT
event_id TEXT
customer_type TEXT
customer_id TEXT
currency TEXT
available_at TIMESTAMPTZ
~~~

To measure **expected events ready as of `as_of`**, reuse `expected` as defined earlier and join to `canonical_event`:

~~~sql
WITH expected AS (
    SELECT DISTINCT m.tenant_id, m.source_system, m.event_id
    FROM expected_event_manifest AS m
    WHERE m.tenant_id = 'A'
      AND m.source_system = 'WEB'
      AND m.event_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND m.event_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
      AND m.published_at <= TIMESTAMPTZ '2026-11-02 06:00:00+07'
      AND m.event_id IS NOT NULL AND BTRIM(m.event_id) <> ''
),
scoped AS (
    SELECT c.*
    FROM canonical_event AS c
    INNER JOIN expected AS e
      ON e.tenant_id = c.tenant_id
     AND e.source_system = c.source_system
     AND e.event_id = c.event_id
    WHERE c.available_at <= TIMESTAMPTZ '2026-11-02 06:00:00+07'
),
flags AS (
    SELECT
        customer_type,
        NULLIF(BTRIM(customer_id), '') IS NOT NULL AS has_customer_id,
        NULLIF(BTRIM(currency), '') IS NOT NULL AS has_currency
    FROM scoped
),
counts AS (
    SELECT
        COUNT(*) AS examined_events,
        COUNT(*) FILTER (
            WHERE customer_type = 'REGISTERED'
        ) AS registered_events,
        COUNT(*) FILTER (
            WHERE customer_type = 'GUEST'
        ) AS guest_events,
        COUNT(*) FILTER (
            WHERE customer_type IS NULL
               OR customer_type NOT IN ('REGISTERED', 'GUEST')
        ) AS unknown_context_events,
        COUNT(*) FILTER (
            WHERE customer_type = 'REGISTERED' AND has_customer_id
        ) AS registered_with_customer_id,
        COUNT(*) FILTER (WHERE has_currency) AS with_currency,
        COUNT(*) FILTER (
            WHERE customer_type IN ('REGISTERED', 'GUEST')
              AND has_currency
              AND (customer_type = 'GUEST' OR has_customer_id)
        ) AS complete_rows,
        COUNT(*) FILTER (
            WHERE customer_type IN ('REGISTERED', 'GUEST')
        ) AS known_context_rows
    FROM flags
)
SELECT
    examined_events,
    registered_events,
    guest_events,
    unknown_context_events,
    registered_with_customer_id,
    with_currency,
    complete_rows,
    ROUND(
        100.0 * registered_with_customer_id
        / NULLIF(registered_events, 0), 2
    ) AS customer_id_field_pct,
    ROUND(
        100.0 * with_currency / NULLIF(examined_events, 0), 2
    ) AS currency_field_pct,
    ROUND(
        100.0 * complete_rows / NULLIF(known_context_rows, 0), 2
    ) AS row_completeness_pct
FROM counts;
~~~

**How to read this:**

- `customer_id_field_pct` uses **`registered_events`** as denominator, excluding `guest_events`.
- `currency_field_pct` uses all `examined_events` because currency is assumed required for all these events; if the contract includes event types without currency, adjust the applicability condition.
- `row_completeness_pct` is the share of events having **both currency and required customer_id** among known-customer-type rows; `unknown_context_events` must be reported separately, never silently treated as PASS.
- `canonical_event` must guarantee **one row per logical key**. If normalization drops/quarantines failing rows, `examined_events` may be **lower** than raw events received. Report quarantine counts and compare within the same layer when evaluating the pipeline.
- This example checks only **two illustrative fields**. Real row completeness must cover **every field required for the intended use**, including `event_id`, `event_at`, and relevant business attributes.

**Arithmetic cross-check:** with the dataset above assuming all events entered `canonical_event`, `registered_events=840`, `guest_events=100`, `registered_with_customer_id=812`, `with_currency=930`, and `complete_rows=908`. Results are **96.67%**, **98.94%**, and **96.60%**.

## 8. Java: Evaluating Context-Aware Field Completeness on One Record

At the ingestion boundary, Java can log per-field states and why a record lacks enough data for downstream use. Java 17+ example:

~~~java
enum FieldState {
    PRESENT, MISSING, NOT_APPLICABLE, UNKNOWN_CONTEXT
}

record OrderEvent(
        String eventId,
        String customerType,
        String customerId,
        String currency) {}

record CompletenessCheck(
        FieldState customerIdState,
        FieldState currencyState,
        boolean contextKnown,
        boolean rowComplete) {}

final class CompletenessRules {
    private static boolean present(String value) {
        return value != null && !value.isBlank();
    }

    static CompletenessCheck evaluate(OrderEvent event) {
        if (event == null) {
            return new CompletenessCheck(
                    FieldState.UNKNOWN_CONTEXT,
                    FieldState.UNKNOWN_CONTEXT,
                    false, false);
        }

        FieldState currencyState = present(event.currency())
                ? FieldState.PRESENT : FieldState.MISSING;

        boolean registered = "REGISTERED".equals(event.customerType());
        boolean guest = "GUEST".equals(event.customerType());
        boolean knownType = registered || guest;

        FieldState customerState;
        if (!knownType) {
            customerState = FieldState.UNKNOWN_CONTEXT;
        } else if (guest) {
            customerState = FieldState.NOT_APPLICABLE;
        } else {
            customerState = present(event.customerId())
                    ? FieldState.PRESENT : FieldState.MISSING;
        }

        // Assume eventId and other fields are checked by separate rules.
        boolean rowComplete = knownType
                && currencyState == FieldState.PRESENT
                && customerState != FieldState.MISSING;

        return new CompletenessCheck(
                customerState, currencyState, knownType, rowComplete);
    }
}
~~~

This function determines **whether the record contains the two illustrative fields given customer type**. It does not measure population coverage, check key correctness, deduplicate retries, or verify currency accuracy. Production pipelines must log `rule_id`, `version`, `run_id`, `source`, reference keys, states, and windowed metrics.

**Note on `eventId`:** since this illustrates `customer_id` and `currency`, the method does not fail missing `eventId`. If `rowComplete` is used to certify an **entire record**, include every actually required field (including `eventId`) in `rowComplete` or name it clearly as `selectedFieldsComplete`. Never use this snippet to let keyless records enter transaction tables.

### Required Test Cases

| Case | Input | Expected Outcome |
| --- | --- | --- |
| T1 | REGISTERED, non-empty ID, non-empty currency. | Both fields present; complete on illustrated fields. |
| T2 | REGISTERED, empty ID, non-empty currency. | ID MISSING, `rowComplete = false`. |
| T3 | GUEST, empty ID, non-empty currency. | ID NOT_APPLICABLE, `rowComplete = true` for these two fields. |
| T4 | Out-of-domain `customer_type`, non-empty currency. | ID UNKNOWN_CONTEXT, `rowComplete = false`. |
| T5 | REGISTERED, non-empty ID, blank currency. | Currency MISSING, `rowComplete = false`. |
| T6 | NULL event. | UNKNOWN_CONTEXT, insufficient basis to certify completeness. |

SQL and Java must align on **empty-value detection, applicability conditions, exceptions, and scope**. One program treating `'   '` as "present" while another treats it as missing produces conflicting dashboards.

## 9. Pipeline Completeness and Remediation Actions

Completeness must be monitored across **both arrived rows and expected unarrived rows**. Control points can be separated:

~~~mermaid
flowchart TD
    A[Manifest / expected source event list] --> D[Reconcile E and R]
    B[Ingested event stream] --> C[Check keys, required fields, and retries]
    C --> D
    C --> E{Record has all required fields?}
    E -->|Yes| F[Normalize and write to canonical set]
    E -->|No| G[Log error, quarantine, or remediate]
    D --> H{Missing expected IDs?}
    H -->|Yes| I[Reconcile source/queue and request backfill]
    H -->|No| J[Monitor coverage and cutoff time]
    G --> K[Fix source, recheck]
    I --> K
    K --> C
    F --> L[Measure metrics by group, alert, and report]
    J --> L
~~~

### 9.1. When a Field Is Missing

1. Attach a specific error code like `COM-CUSTOMER-ID-01`, logging field name, applicability scope, source, and record reference.
2. Assign severity by **intended use**. For instance, missing customer ID may block customer reconciliation, while an optional note requires no action.
3. Preserve raw data; **do not auto-replace with `'UNKNOWN'`, `0`, or default strings** unless permitted by contract.
4. If the field is required for critical business flows, **quarantine the record or block publishing the affected slice**; for minor errors, alert and run controlled remediation.
5. Fix the root cause at source/mapping, rerun checks, and track error rates after remediation.

### 9.2. When an Expected Record Is Completely Missing

You cannot quarantine a record that **was never received**. The proper response is generating the missing key list \(E\setminus R\), checking source logs, message brokers, dead-letter queues, and batch schedules, then requesting **replay/backfill** of the missing IDs.

Replays must ensure **idempotency**: the same event must never count twice or create duplicate business transactions. After recovery, re-measure coverage at the new `as_of`, while retaining the on-time metric of the original `as_of` to reflect true latency.

### 9.3. Metrics Recommended on Dashboards

| Metric | Denominator | Watch Out For |
| --- | --- | --- |
| Field completeness by column and applicability | Entities required to carry that field. | Sudden spikes in N/A or unknown inflating rates artificially. |
| Row completeness | Records with known context obligated to satisfy fields. | Artificially inflated if incomplete rows are quarantined before measuring. |
| Record coverage | Expected source ID/entity list. | Incomplete/unfinalized manifest; duplicate keys. |
| Missing expected record count | Expected IDs absent from received set. | Missing reconciliation source or mismatched cutoffs. |
| Missing-key rate and duplicate count | Physical ingestions or logical entities per rule. | Retries must not count toward completeness. |
| Quarantined / unknown-context rows | Raw inputs received in the period. | Downstream PASS rate rises because bad data was filtered out. |
| Late-arrival rate and backlog | Eligible logical events. | Completeness can recover, whereas timeliness cannot. |

Break down by **tenant, source system, `event_type`, schema version, hour, and consumption point**. A 99.5% overall completeness rate can hide a single partner at 70%; reports should show **both counts and rates** per segment.

### 9.4. Store Metadata for Comparison and Audit

Each measurement run should persist at least `run_id`, `rule_id`, `rule_version`, `dataset`, `layer`, `grain`, `key_definition`, `scope_filter`, `window_start`, `window_end`, `as_of`, `numerator`, `denominator`, `unknown_count`, `not_applicable_count`, `quarantine_count`, manifest source, and evidence links. If definitions change, never compare two percentages as if they were the same metric.

## 10. Common Pitfalls When Measuring Completeness

| Design Pitfall | Consequence | Fix |
| --- | --- | --- |
| Running `COUNT(*)` on target and concluding all records arrived. | Misses IDs that never arrived. | Reconcile expected source set with target set. |
| Counting every raw row as a logical event. | Retries push coverage above 100% or mask missing IDs. | Deduplicate by business key and compare payloads/IDs before counting. |
| Using total row count as denominator for conditional fields. | Guest orders skew `customer_id` rates. | Compute separately over applicable entities. |
| Counting empty strings/spaces as complete. | Unusable fields count as passing. | Define empty values per data type and contract. |
| Treating arbitrary sentinel tokens as missing. | May drop valid business values. | Confirm value dictionaries and meanings with source owners. |
| Averaging per-field rates to represent row completeness. | Fails to capture overlap of missing fields. | Evaluate all conditions **per record**. |
| Dropping timestamp-error rows before measuring and reporting 100%. | Denominator shrinks, errors vanish from reports. | Measure timestamp failures at ingestion and report UNKNOWN group. |
| Omitting quarantined records from all reports. | Downstream looks healthy while data is missing. | Log quarantine counts; separate input/accepted/served coverage. |
| Using end-of-day counts to claim on-time delivery. | Backfill masks late arrivals. | Retain original `as_of` and actual arrival latency. |
| Claiming exactly N IDs missing when source only provides total count. | Missing/extra cancellations go unseen. | Use ID manifests or report clearly as count variance only. |
| Comparing periods with different source scopes. | Metrics shift due to scope change, not data quality. | Store and compare across identical scope/keys/rules/cutoffs. |

## 11. Case Study Exercise

A source publishes a list of **1,500 expected logical events** for one day. At cutoff:

- Target contains **1,490 distinct logical keys**, of which **1,455 belong to the expected list** and **35 do not**.
- Raw layer has **45 extra duplicate ingestions** from retries of already-arrived keys.
- Among the 1,455 expected events received, **1,300 are `REGISTERED`** and **155 are `GUEST`**.
- **39** `REGISTERED` events lack `customer_id`.
- **25** events lack `currency`; **8 of these** overlap with the 39 events missing `customer_id`. Assume all 25 are `REGISTERED`, all other required fields are present, and customer context is resolved.
- After cutoff, the source replays **30 previously missing expected IDs** without introducing new unexpected IDs.

**Questions**

1. Compute **record coverage** at cutoff, missing expected IDs, and unexpected IDs; explain why the 45 extra ingestions do not improve coverage.
2. Compute **field completeness** of `customer_id` and `currency` using appropriate denominators.
3. Compute **row completeness** across the two illustrative fields per context rules; do not sum error counts if groups overlap.
4. Once the 30 additional expected IDs arrive, what is the new coverage? Should the historical metric at the old `as_of` be modified?
5. An operations team proposes measuring only a table from which all `currency`-missing rows were deleted. Why does that produce an artificially inflated result?
6. If the source manifest has not been fully verified, how should completeness be reported?

### Suggested Answers

1. Original coverage = \(1{,}455/1{,}500=\mathbf{97\%}\); **45 expected IDs missing**; **35 unexpected IDs**. Target has **1,490 distinct logical keys**, yet only 1,455 match expectations. The **45 extra ingestions** are likely retries and add no new expected IDs.
2. `customer_id` is required only for the 1,300 `REGISTERED`: \((1{,}300-39)/1{,}300=\mathbf{97\%}\). `currency` is required for all 1,455: \((1{,}455-25)/1{,}455\approx\mathbf{98.28\%}\).
3. Rows missing at least one of the two fields: \(39+25-8=56\). Rows complete on both per context: \(1{,}455-56=1{,}399\), giving row completeness \(1{,}399/1{,}455\approx\mathbf{96.15\%}\).
4. Now \(1{,}455+30=1{,}485\) expected IDs arrived, new coverage \(1{,}485/1{,}500=\mathbf{99\%}\), with **15 IDs missing**. Record under the **new `as_of`** and preserve the 97% figure at the old `as_of`; late data does not make delayed events on-time.
5. Removing the 25 rows missing `currency` before measuring strips **the exact violating records** from the denominator, artificially inflating the rate over remaining rows. Report received rows, errors, quarantined counts, and consistent measurement definitions.
6. Set status to **PROVISIONAL/NEEDS_VALIDATION**, clearly documenting the expected source, manifest verification status, scope/`as_of`, and limitations. Claim "complete records" per contract only after the source set is verified; if only totals exist, report it as **count reconciliation**, not ID-level coverage.

## Takeaways

- **Field completeness** asks whether a required field holds a value; **row completeness** asks whether one row holds **all required fields**; **record coverage** asks whether all **expected entities/events** arrived.
- Every rate must specify **entity, applicability condition, numerator, denominator, grain, key, period, and `as_of`**. Without a valid denominator, completeness cannot be concluded.
- `NULL`, empty strings, missing-context rows, replayed events, and records that never reached target are **different situations**.
- **Completeness does not replace validity, accuracy, consistency, uniqueness, or timeliness**; having a value does not ensure correctness, and arriving after deadline may miss business usability.
- **SQL** supports profiling and manifest anti-joins; **Java** supports context-aware required-field checks; pipelines must retain failing data, backfill idempotently, reconcile sources, and monitor by group.
- In `DATA_QUALITY`, metrics create value when they tell users **which data is complete enough for its intended use, where gaps lie, who owns remediation, and how recovery is proven**.
