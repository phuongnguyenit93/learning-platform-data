# Selecting Trusted Reconciliation Sources and Reference Data

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish between **subject data**, **comparison sources**, **reference data**, and **validation evidence**; explain why there is no single "source of truth" valid for all cases.
- Select a comparison source based on **attribute, scope, point in time, granularity, and purpose of use**, instead of blindly trusting a table named `master` or whichever source has the most rows.
- Evaluate trustworthiness across governance authority, independence, coverage, accuracy, traceability, version history, timeliness, and access permissions.
- Design joins, matching rules, and reconciliation outcomes to distinguish **true discrepancies** from missing authoritative sources, expired references, or ambiguous mappings.
- Practice reconciling values against time-effective reference data in SQL, express equivalent rules in Java, and propose monitoring metrics.

**Context:** The **DATA_QUALITY** module evaluates data quality across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. Data profiling and format checks only show what data looks like or whether it satisfies local constraints. To know whether a value is **business-accurate**, we usually must reconcile it against authoritative, context-appropriate evidence. Choosing the wrong comparison source can make a SQL/Java rule execute cleanly yet produce the wrong quality conclusion.

## 1. Why Identify the Comparison Source Before Measuring?

Suppose order data stores:

```text
order_line_id = OL-101
product_id = P-42
order_at = 2026-01-14 09:00:00+07
listed_unit_price_vnd = 120000
```

The current pricing system says product `P-42` has a listed price of **135,000 VND**. Should we conclude the order is off by 15,000 VND?

**Not yet.** If the approved price history shows the price was 120,000 VND on Jan 14 and only increased to 135,000 VND on Jan 15, the order data was completely accurate at order placement time. Conversely, if the 120,000 VND price only appears in an unapproved copy table, it lacks authority as evidence.

To verify, five questions must be answered:

1. **Which claim is being checked?** "Listed price before promotions at order time matches the approved price list," or "amount actually paid by the customer matches the payment transaction"? Those are two different claims.
2. **Which entity?** An order line (`order_line_id`), an order (`order_id`), or a payment (`transaction_id`)?
3. **At what point in time?** When the customer placed the order, when they paid, when refunded, or right now?
4. **Compared against whom?** Approved price catalog, settled payment log, or a manually exported Excel spreadsheet?
5. **How much difference counts as wrong?** Exact to the dong, or subject to rounding rules, taxes, FX rates, or promotions?

Crucially, **purpose of use dictates the reference source**, not table names or familiarity. An official price table can verify **listed price**, but cannot itself confirm **net captured amount** after discounts, refunds, or payment adjustments.

## 2. Four Frequently Confused Data Roles

| Role | Meaning | Example | Key Considerations |
| --- | --- | --- | --- |
| **Subject data** | Record/attribute whose quality is being evaluated | `orders.listed_unit_price_vnd` | Must know the field's semantics, key, and timestamp |
| **Comparison source** | System, record set, or dataset used to verify a claim | Pricing service, payment system, delivery records | A source may be trustworthy for one attribute yet untrustworthy for another |
| **Reference data** | Governed set of values/rules used to classify or constrain valid values | Country codes, standard statuses, product catalog, effective price table | Has scope, versions, and validity intervals; does not by itself prove real-world accuracy |
| **Validation evidence** | Independent audit trail or inspectable artifact proving a conclusion | Settled transaction record, approved voucher, signed/ID-tracked change history | Helps verify the quality of the reference source itself, avoiding circular trust |

Related terms:

- **System of record:** the system designated to manage official records for an entity or attribute. It can still suffer data-entry errors, sync bugs, or delayed updates.
- **Golden record:** a record consolidated by rule from multiple sources, common in Master Data Management (MDM). It is the **output of a processing pipeline**, not automatically independent or error-free evidence.
- **Ground truth:** values with sufficiently strong factual basis for the case under review, e.g., confirmed payment-provider transactions for "was money collected?". In many domains, ground truth has error bars, latency, or gaps; document confidence rather than treating every comparison value as absolute truth.
- **Data contract:** agreement on schema, field semantics, keys, rules, refresh schedule, and ownership between producer and consumer. A clear contract reduces errors, though it does not replace empirical verification.

### Example Authoritative Sources by Attribute

| Claim to Verify | Primary Comparison Source | Secondary Source to Clarify Disagreements |
| --- | --- | --- |
| Product code was sellable when order was placed | Governed product catalog with effective history | Launch/delist approvals, catalog change log |
| Product's listed price at order time | Approved price table effective at `order_at` | Price-release log, confirmation from pricing system |
| Net collected amount on an order | Confirmed/reconciled payment transactions, properly accounting for refunds and types | Receipts, statements, or payment processor data |
| Delivery status | Milestones originating from the carrier | Delivery slips, parcel scan logs, recipient confirmation |
| Customer's current contact address | Customer data verified under business policy | Update history, latest verification; must respect usage permissions |

There need not be one single source for the entire orders table. A more reliable approach defines the **authoritative source per claim/attribute**, along with applicability conditions.

## 3. Criteria for Selecting a Trusted Comparison Source

Evaluate candidates against the table below before incorporating them into quality rules:

| Criterion | Verification Questions | Risk Signals |
| --- | --- | --- |
| **Authority & accountability** | Who creates, approves, and fixes the data? Is this the governed source for the target attribute? | Unowned copy tables, personal files used instead of source systems |
| **Independence** | Was this source derived directly from the subject data? Is there independent evidence? | Two tables generated from one upstream column, matching even when wrong |
| **Semantic & grain alignment** | Do keys, units, currencies, statuses, grain, and formulas match? | Comparing `net_paid` with `gross_amount`, or line price with order total |
| **Coverage** | Which products, regions, customers, transaction types, and periods are covered? | Only active products included; missing discontinued items or history |
| **Verifiable accuracy** | Are there approval logs, sample reconciliations, or transaction evidence to verify values? | Unreconciled source with no independent checks |
| **History & temporal validity** | Are `valid_from`, `valid_to`, recorded timestamps, and versions preserved to reproduce past runs? | Overwrites keeping only current values, erasing history |
| **Timeliness** | How long after an event is the source updated? Does that meet evaluation deadlines? | Authoritative source updates end-of-day while used to gate real-time transactions |
| **Traceability & change control** | Are provenance, record IDs, rule versions, approvers, and edit logs tracked? | Unknown why values changed; cannot reproduce past evaluations |
| **Permissions & safe use** | Which data can be accessed in which environment, and how may comparison outputs be stored? | Dumping sensitive data into logs, uncontrolled copies, or out-of-scope usage |
| **Operational readiness** | Are APIs, snapshot tables, SLAs, error handling, and replay mechanisms available? | Frequent outages, silent schema changes, no owner for discrepancies |

### Decision Approach

You can score each criterion 0–3 (*0: unmet, 1: weak, 2: conditionally met, 3: clear evidence*) and weight by risk. However, an average score **must never mask disqualifying flaws**: a source with no accountable owner, lacking usage permission, or missing required history can be unsuitable even if all other criteria score high.

Example for "verify listed price **at order placement**":

| Candidate | Strengths | Limitations | Conclusion |
| --- | --- | --- | --- |
| Current price table in sales app | Fast, easy to connect | Lacks change history | **Insufficient** for historical orders |
| Price table with versions, effective intervals, approval log | Semantically aligned, point-in-time traceable | Must check overlapping intervals and release lag | **Preferred**, after validating quality of the price table itself |
| End-of-day revenue summary file | Easy to obtain, appears to match totals | Net collected price reflects discounts/refunds and may derive from orders | **Wrong purpose** for listed price |

If no candidate meets requirements, record **unverifiable** and raise a gap to add evidence. Never promote questionable data to "ground truth" just to publish a quality percentage.

## 4. Independence: Avoiding Circular Verification

Suppose a pipeline copies `customer_phone` from the application to the data warehouse. Reconciling the warehouse value back against the application only checks **copy consistency**. Both places can hold the exact same wrong phone number and still return `MATCH`.

```mermaid
flowchart TD
    A["App: User-Entered Phone Number"] --> B["Transaction Table"]
    B --> C["Data Warehouse"]
    B <-->|"Technical Match"| C
    D["Independent, Authorized Verification Evidence"] --> E["Accuracy Check"]
    B --> E
```

Distinguish two questions:

1. **Was data transferred faithfully?** Compare source-to-target, row counts, checksums/keys, and versions. That checks **consistency / transfer integrity**.
2. **Does data match the real world?** Requires proper independent evidence: confirmed transactions, approved documents, or verification callbacks. That checks **accuracy**.

Nor should external sources be assumed infallible. Address verification services, code catalogs, or partner files can have latency and coverage gaps. Document the source, version, usage rules, and evidence collection timestamp. When two authoritative sources disagree, follow an agreed precedence order; if unresolved, return **disputed/undetermined** rather than picking arbitrarily.

## 5. Semantics, Keys, and Time Are Prerequisites

### 5.1. Locking Grain and Matching Keys

*Grain* is what **one row represents**. Before a `JOIN`, know whether a row corresponds to a product, a price version, an order line, or a transaction.

- For historical prices, the key is typically **`product_id` + effective interval**, possibly plus market, sales channel, currency, or pricing tier.
- For payments, distinguish **`order_id`**, **`payment_id`**, and **`transaction_id`**. One order can have multiple captures, refunds, cancellations, or retries.
- For customers, governed identity-resolution rules are needed; matching name or phone number alone is insufficient to auto-merge identities.

Key normalization steps (`TRIM`, case folding, encoding, ID mapping) require explicit rules and versioning. Never strip characters arbitrarily or use fuzzy matching to join financial transactions: a false match creates an illusory "accurate" result. When using fuzzy matching, persist confidence scores, false-match rates, and route uncertain cases to manual verification.

### 5.2. Distinguishing Time Dimensions

| Timestamp | Meaning | Role in Reconciliation |
| --- | --- | --- |
| **Event time** | When the real event occurred, e.g., order placement | Selects which rule or price table applies to the event |
| **Valid time** | Interval during which a reference value is business-effective | Queries the right historical price record |
| **Recorded / ingestion time** | When the system recorded or received the data | Shows whether the source was available at evaluation time |
| **Evaluation time** | Cutoff instant and data version used to run the check | Enables reproducibility and separates initial checks from reruns |

Example price table:

| `product_id` | `valid_from` | `valid_to` | `list_price_vnd` | Status |
| --- | --- | --- | ---: | --- |
| `P-42` | 2026-01-01 00:00 +07 | 2026-01-15 00:00 +07 | 120,000 | Approved |
| `P-42` | 2026-01-15 00:00 +07 | No end date | 135,000 | Approved |

Standardize effective intervals as **`[valid_from, valid_to)`**: inclusive start, exclusive end. Thus the price at `2026-01-14 09:00+07` is 120,000 VND; at `2026-01-15 00:00+07` it is 135,000 VND. Adjacent intervals do not overlap.

If a price record is recorded on Jan 17 with **retroactive effect** from Jan 14, reconciliations run on Jan 16 and Jan 18 can differ. To explain this, store both business effective time and system recorded time, along with reference ID/version. For strict auditability, implement **bitemporal** history.

### 5.3. Standardizing Units and Metric Semantics

Before comparing values, align on:

- Units: VND/USD, grams/kg, seconds/milliseconds, timezones.
- Calculation method: pre/post-tax, pre/post-discount, gross vs. net, whether cancellations/refunds are included.
- Rounding and tolerance rules: use exact decimals for money; apply numeric tolerances only where business policy allows.
- Data scope: sales channel, country, product, transaction status, settled vs. pending records.

Never mask semantic mismatches by widening tolerances arbitrarily. If one source holds listed price and the other holds net collected amount, fix the **comparison definition** before discussing discrepancy rates.

## 6. Reference Source Quality Must Also Be Evaluated

A reference source can miss keys, duplicate rows, have two simultaneously active prices, update late, or contain unapproved entries. Reliable downstream checks require profiling upstream reference data first.

Minimum profiling checks include:

1. **Completeness:** rate of records missing keys, units, effective timestamps, value fields, and approval status.
2. **Validity:** `valid_to > valid_from` when bounded; values within permitted business domains; units and schema matching contracts.
3. **Uniqueness / non-ambiguity:** for any business key and point in time, **at most one approved, effective reference record**, unless business deliberately permits multiple tiers with an extra discriminating key.
4. **Coverage:** count/share of entities in subject data having a matching reference record in the period; state the denominator clearly.
5. **Timeliness:** lag from approval or effective start until the price record is usable in the pipeline.
6. **Traceability & change control:** version history, provenance, approver, abnormal change rates, and ability to restore prior versions.

Use **distinct statuses** when the reference source has issues:

| Outcome | Meaning | Handling Direction |
| --- | --- | --- |
| `MATCH` | Exactly one matching reference and values match | Record verification success |
| `VALUE_MISMATCH` | Exactly one matching reference but values differ | Investigate subject data or reference source; do not auto-blame either side |
| `NO_REFERENCE` | No effective reference record found | Investigate coverage, keys, timestamps, and lag |
| `AMBIGUOUS_REFERENCE` | More than one reference matches the join predicate | Fix selection logic or overlapping reference intervals |
| `INCOMPLETE_INPUT` | Missing required input fields to compare | Handle completeness/validity errors upstream |
| `REFERENCE_NOT_READY` | Reference source known not yet updated up to evaluation time | Defer or re-evaluate per SLA; do not report mismatch |
| `UNVERIFIED` | Insufficient trustworthy evidence or unresolved conflict | Quarantine conclusion, route to data owner for verification |

In reporting, never count `NO_REFERENCE` or `UNVERIFIED` as `MATCH`, nor automatically label all such cases as **bad business data**. They are distinct problems requiring separate metrics.

## 7. SQL Practice: Point-in-Time Historical Price Reconciliation

Assume PostgreSQL with these two tables:

```text
staging_order_lines
  source_row_id BIGINT PRIMARY KEY,
  order_line_id TEXT, product_id TEXT,
  order_at TIMESTAMPTZ,
  listed_unit_price_vnd NUMERIC(18, 0),
  ingested_at TIMESTAMPTZ

product_price_reference
  reference_id TEXT PRIMARY KEY,
  product_id TEXT,
  valid_from TIMESTAMPTZ,
  valid_to TIMESTAMPTZ NULL,
  list_price_vnd NUMERIC(18, 0),
  approval_status TEXT,
  recorded_at TIMESTAMPTZ
```

Example business rules: each order line has **one product**, `listed_unit_price_vnd` is the **pre-promotion, pre-tax listed price at order placement**, in VND. `product_price_reference` holds approved price versions with effective intervals `[valid_from, valid_to)`. Assume `product_id` is already a canonical unique ID with no channel/region price differences; if those exist in practice, add them to the `JOIN`.

To make an evaluation run reproducible, use a fixed `evaluation_cutoff` instead of relying directly on `NOW()`:

```sql
-- PostgreSQL. Each source_row_id is a distinct physical record.
-- Reference table must be profiled separately before interpreting mismatches.
WITH params AS (
    SELECT TIMESTAMPTZ '2026-01-18 12:00:00+07' AS evaluation_cutoff
),
matched AS (
    SELECT
        o.source_row_id,
        o.order_line_id,
        o.product_id,
        o.order_at,
        o.listed_unit_price_vnd,
        COUNT(r.reference_id) AS reference_count,
        MAX(r.list_price_vnd) AS reference_price_vnd,
        MAX(r.reference_id) AS reference_id
    FROM staging_order_lines AS o
    CROSS JOIN params AS p
    LEFT JOIN product_price_reference AS r
      ON r.product_id = o.product_id
     AND r.approval_status = 'APPROVED'
     AND r.recorded_at <= p.evaluation_cutoff
     AND r.valid_from <= o.order_at
     AND (r.valid_to IS NULL OR o.order_at < r.valid_to)
    WHERE o.ingested_at <= p.evaluation_cutoff
    GROUP BY
        o.source_row_id, o.order_line_id, o.product_id,
        o.order_at, o.listed_unit_price_vnd
)
SELECT
    source_row_id,
    order_line_id,
    product_id,
    reference_count,
    CASE WHEN reference_count = 1 THEN reference_id END
        AS matched_reference_id,
    CASE WHEN reference_count = 1 THEN reference_price_vnd END
        AS matched_reference_price_vnd,
    CASE
        WHEN product_id IS NULL OR BTRIM(product_id) = ''
          OR order_at IS NULL OR listed_unit_price_vnd IS NULL
            THEN 'INCOMPLETE_INPUT'
        WHEN reference_count = 0
            THEN 'NO_REFERENCE'
        WHEN reference_count > 1
            THEN 'AMBIGUOUS_REFERENCE'
        WHEN reference_price_vnd IS NULL
            THEN 'UNVERIFIED'
        WHEN listed_unit_price_vnd <> reference_price_vnd
            THEN 'VALUE_MISMATCH'
        ELSE 'MATCH'
    END AS check_result
FROM matched
ORDER BY source_row_id;
```

**Explanation of key points:**

- `LEFT JOIN` retains rows without a matching reference price. Using `INNER JOIN` drops missing-source cases from the evaluated sample, making quality rates look better than reality.
- `valid_from <= order_at` and `order_at < valid_to` select the exact price **in effect at order placement**. Comparing against current prices triggers false discrepancies on historical orders.
- `recorded_at <= evaluation_cutoff` restricts to reference versions present in the system before the evaluation run. Together with a fixed cutoff, this aids reproducibility; to reproduce after retroactive edits, persist the checked snapshot/version or full record-time history.
- `reference_count = 0` means **no authoritative price matched the selection predicate**, not necessarily that the order price is wrong. Causes include coverage gaps, sync lag, key errors, or timestamp issues.
- `reference_count > 1` indicates an ambiguous lookup; never take `MAX` as "the right price." The `MAX(...)` aggregates in the CTE are only surfaced when `reference_count = 1`.
- `source_row_id` is a technical key preserving each physical input row. Check **duplicate `order_line_id`s** per business rules via a separate query; do not pre-aggregate duplicates away and lose the error signal.
- `NUMERIC(18, 0)` and `<>` fit the example rule comparing **integer VND prices**. If your system uses fractional prices, foreign currencies, or rounding rules, agree on representation and tolerance before reconciling.

To detect multiple approved price records with **overlapping effective intervals** for the same product:

```sql
SELECT a.product_id,
       a.reference_id AS first_reference_id,
       b.reference_id AS second_reference_id
FROM product_price_reference AS a
JOIN product_price_reference AS b
  ON a.product_id = b.product_id
 AND a.reference_id < b.reference_id
 AND a.valid_from < COALESCE(b.valid_to, 'infinity'::timestamptz)
 AND b.valid_from < COALESCE(a.valid_to, 'infinity'::timestamptz)
WHERE a.approval_status = 'APPROVED'
  AND b.approval_status = 'APPROVED';
```

This query assumes each `reference_id` is unique and intervals have non-null `valid_from` with `valid_to > valid_from`. Check those conditions **separately**, because rows with `NULL` timestamps or inverted intervals may not appear in the join. When products have distinct valid prices per channel/region, include those dimensions in the key to avoid false overlap alerts.

**Note on retroactive revisions:** If revisions to a price are stored as multiple rows, the query must also select the **active record version as of recorded-time**. If data lacks enough metadata to pick a single version uniquely, return `AMBIGUOUS_REFERENCE` and fix the reference table design; never silently suppress old rows with `DISTINCT`.

## 8. Illustrating Equivalent Rules in Java

In a Java pipeline, reference selection can be encapsulated into a component with explicit outcomes. This Java 17+ example uses `BigDecimal` to avoid binary floating-point money comparison bugs; the reference list is assumed loaded from a governed source:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Objects;

public class PriceReferenceCheck {
    record OrderLine(String productId, Instant orderAt,
                     BigDecimal listedPriceVnd) {}

    record PriceReference(String referenceId, String productId,
                          Instant validFrom, Instant validTo,
                          Instant recordedAt, boolean approved,
                          BigDecimal listPriceVnd) {}

    enum Result {
        MATCH, VALUE_MISMATCH, NO_REFERENCE,
        AMBIGUOUS_REFERENCE, INCOMPLETE_INPUT, UNVERIFIED
    }

    static Result evaluate(OrderLine line,
                           List<PriceReference> referenceRows,
                           Instant evaluationCutoff) {
        Objects.requireNonNull(line);
        Objects.requireNonNull(referenceRows);
        Objects.requireNonNull(evaluationCutoff);

        if (line.productId() == null || line.productId().isBlank()
                || line.orderAt() == null || line.listedPriceVnd() == null) {
            return Result.INCOMPLETE_INPUT;
        }

        List<PriceReference> candidates = referenceRows.stream()
            .filter(Objects::nonNull)
            .filter(r -> r.approved()
                && Objects.equals(r.productId(), line.productId())
                && r.recordedAt() != null
                && !r.recordedAt().isAfter(evaluationCutoff)
                && r.validFrom() != null
                && !line.orderAt().isBefore(r.validFrom())
                && (r.validTo() == null
                    || line.orderAt().isBefore(r.validTo())))
            .toList();

        if (candidates.isEmpty()) return Result.NO_REFERENCE;
        if (candidates.size() > 1) return Result.AMBIGUOUS_REFERENCE;

        BigDecimal expected = candidates.get(0).listPriceVnd();
        if (expected == null) return Result.UNVERIFIED;
        return line.listedPriceVnd().compareTo(expected) == 0
            ? Result.MATCH : Result.VALUE_MISMATCH;
    }
}
```

This code models **only a single listed-price rule**; it does not replace ID normalization, invalid-interval validation, record-time snapshot selection, authoritative source validation, or payment reconciliation. At millions-of-rows scale, do not load all references into memory and linearly scan per row: use indexed lookup structures, key/version caches, or database joins. For reference latency violating SLA, represent `REFERENCE_NOT_READY` at the orchestration layer instead of prematurely concluding `NO_REFERENCE`/`VALUE_MISMATCH`.

## 9. Designing Quality and Reconciliation Trustworthiness Metrics

Two ratios look similar yet answer different questions:

\[
\text{Coverage} = \frac{\text{Records with exactly 1 valid matching reference}}{\text{Total records within reconciliation scope}} \times 100\%
\]

\[
\text{Match rate} = \frac{\text{Records with MATCH}}{\text{Records with exactly 1 valid, comparable reference}} \times 100\%
\]

Suppose a batch has 1,000 rows: 900 rows find exactly one complete reference; of those, 882 match and 18 differ. 70 rows have no reference, 20 match multiple versions, and 10 miss input fields (mutually exclusive categories in this example). Then:

- **Coverage = 900 / 1,000 = 90%.**
- **Match rate = 882 / 900 = 98%.**
- **Overall batch `VALUE_MISMATCH` rate = 18 / 1,000 = 1.8%.**
- **100 rows could not be verified by this rule**, and must be tracked separately by reason.

Never report "98% of data is accurate" without disclosing that only 90% of the dataset had valid references. Also, `MATCH` proves agreement with the **chosen source**, not automatically that the source reflects real-world truth.

To evaluate the quality of the check itself, also monitor:

| Metric Group | Example | Question Answered |
| --- | --- | --- |
| Reference quality | Duplicate key rate, overlapping intervals, missing critical fields | Is the authoritative source clean enough to rely on? |
| Coverage | Coverage by channel, region, product, date/hour | Which segments lack verification evidence? |
| Discrepancy | Match rate, `VALUE_MISMATCH` count, absolute monetary variance | How many differences are found and how severe? |
| Latency | p95 time from approval to availability, `REFERENCE_NOT_READY` count | Is evidence available on time? |
| Match quality | Ambiguous/unmatched rate, false-conclusion rate in sample audits | Does matching logic cause false alarms or misses? |
| Traceability | Share of results logging `rule_version`, `reference_id`, cutoff, and source | Can conclusions be reproduced when challenged? |

A sudden jump in `MATCH` rate is not always good news: the pipeline might have accidentally dropped `NO_REFERENCE` rows, leaving only easy-to-join records. Always track **denominators and status distributions**, not just one aggregate percentage.

## 10. Handling Disagreements and Operating Reconciliation in Pipelines

```mermaid
flowchart TD
    A["Lock Claim, Keys, Time & SLA"] --> B["Select Authoritative Source & Evidence"]
    B --> C{"Source Eligible?"}
    C -->|No| U["UNVERIFIED / REFERENCE_NOT_READY"]
    C -->|Yes| D["Normalize & Reconcile by Version"]
    D --> E{"Outcome"}
    E -->|Match| P["MATCH: Persist Audit Trail"]
    E -->|Mismatch| M["VALUE_MISMATCH: Investigate"]
    E -->|Missing / Ambiguous| R["NO_REFERENCE / AMBIGUOUS_REFERENCE"]
    M --> F["Verify Evidence, Fix Right Source"]
    R --> F
    U --> F
    F --> G["Controlled Rerun, Measure Impact"]
```

### 10.1. Never Automatically Pick a Winner on Mismatch

`VALUE_MISMATCH` only states that **two values disagree** under the defined rule. The subject data might be wrong; or the reference table might be stale or erroneous. A sound triage workflow:

1. Persist `subject_record_id`, rule name and version, `reference_id`, event time, cutoff, both compared values, and outcome code.
2. Inspect failing samples by business impact: monetary value, customer/order count, critical segments, whether downstream actions already fired.
3. Re-verify semantics, units, join keys, timezones, and source history before assigning root cause.
4. Rely on vouchers, approval logs, or source owners to decide whether to fix subject data, fix reference data, fix matching logic, or grant a time-bound exception.
5. Rerun evaluation on corrected data; check downstream impacts and preserve adjustment history. For backfills or event replays, use idempotency keys to avoid duplicate records or actions.

### 10.2. Separate "Quarantine for Handling" from "Halting the Entire Pipeline"

Not every comparison-source error warrants stopping services. Policies may define:

- **Block / quarantine:** high-value payment data disagreeing with settled transactions where continuing risks mispayments.
- **Run with warning:** non-critical analytics attribute temporarily lacking reference, provided downstream sees quality flags and reports do not claim verified accuracy.
- **Wait and retry:** batch-updated reference not yet past SLA; mark `REFERENCE_NOT_READY`, then re-evaluate on schedule.
- **Route to review queue:** multiple sources hold evidence yet disagree; require an accountable owner to adjudicate and record the decision.

Handling depends on business impact, reversibility of actions, and data deadlines. Avoid "making it match" by blindly overwriting subject data from an unproven reference.

### 10.3. Persisting Audit Trails for Reproducibility

A minimal check result record should store:

```json
{
  "subject_record_id": "OL-101",
  "rule_id": "ORDER_LIST_PRICE_AS_OF",
  "rule_version": "1.0",
  "evaluation_cutoff": "2026-01-18T05:00:00Z",
  "event_time": "2026-01-14T02:00:00Z",
  "reference_source": "approved_product_price_history",
  "reference_id": "P42-PRICE-V1",
  "reference_version": "2026-01-01",
  "check_result": "MATCH"
}
```

This is an **illustrative format**, not a mandatory schema. For strict audits, persist snapshot version IDs or content hashes of the reference and pipeline run IDs; for sensitive data, log only policy-approved reference IDs/values rather than raw personal fields. Result traceability must answer: **checked against which source, when, at which version, and why was this concluded?**

## 11. Practical Scenario: Selecting Sources to Verify Transaction Data

A system has three sources:

- **A — `order_service`:** records order amount and `PAID` status; updates immediately on user action, potentially recording status before final payment processor confirmation.
- **B — `payment_ledger`:** stores capture/refund events with transaction IDs, settled statuses, and occurrence timestamps; has bounded lag per reconciliation SLA.
- **C — `daily_sales_export`:** end-of-day CSV report generated from `order_service` for dashboards; has no independent payment evidence.

Task: evaluate the claim **"net collected amount of each order as of cutoff time T is accurate."**

**Selection analysis:**

1. Source A shows **what the order system expects**, yet A's values are the very subject being audited.
2. Source C is derived from A, so it only tests report-export consistency; it is not independent evidence of collected funds.
3. Source B is the primary candidate for net collected value **once all confirmed payment events are processed**, including refunds and cancellations per business rules; specify `as-of T`, recorded time, and SLA so pending settlements are not misclassified as errors.

If `payment_ledger` contains multiple events per order, never join raw ledger rows directly to order rows and sum. First check duplicate `transaction_id` / event replays, filter valid transaction types, and aggregate to **one row per `order_id` at T**. Only then reconcile against source A's net amount. Unsettled amounts should be marked **insufficient basis**, not defaulted to 0.

### Practice Exercises

1. Using the price table in Section 5, determine the reference price for `P-42` on Jan 14 and Jan 16, 2026. Explain why using the current price table for Jan 14 orders causes false conclusions.
2. If the price table gains an additional approved version effective Jan 10 to Jan 20 for `P-42` in the same scope, what should the SQL return? Explain why randomly picking one row is wrong.
3. If 100 of 1,000 order lines have no reference price at their respective timestamps, list at least three distinct causes and how to distinguish them with data.
4. Design the `rule_id`, business key, timestamps, reference, and stored result fields needed to reproduce the same audit six months later.
5. Give one **consistency** check and one **accuracy** check for `net_paid_vnd`; explain the independence requirement for evidence.

**Self-Check Hints:** For Exercise 1, the answers are **120,000 VND** and **135,000 VND** by effective interval. Exercise 2 must return **`AMBIGUOUS_REFERENCE`**, unless the data model explicitly defines a discriminating key or valid version precedence rule. Exercise 3 causes include missing historical pricing, wrong `product_id` mapping, unapproved reference rows, late updates, or uncovered regions/channels; classify before calling order prices wrong.

## 12. Checklist Before Operationalizing a Reconciliation Rule

- [ ] Clearly defined the quality claim, risk level, and business decision depending on the result.
- [ ] Defined *grain*, join keys, attributes, units, timezones, and value semantics.
- [ ] Specified primary comparison source, supplementary evidence sources, owners, and applicability scope.
- [ ] Verified independence, coverage, correctness, and usage permissions of the comparison source.
- [ ] Established rules for temporal validity, versioning, cutoffs, and retroactive corrections.
- [ ] Profiled the reference source: missing keys, duplicates, invalid values, and overlapping intervals.
- [ ] Classified `MATCH`, `VALUE_MISMATCH`, `NO_REFERENCE`, `AMBIGUOUS_REFERENCE`, and insufficient-basis states separately.
- [ ] Published complete denominators for match rate, coverage, latency, and exception counts.
- [ ] Persisted record IDs, reference IDs, rule versions, and timestamps for reproducibility.
- [ ] Assigned owners, SLAs, bad-record handling, rerun conditions, and impact-based alerts.

## Key Takeaways

A trustworthy comparison source must match on **authority, claim, entity, point in time, and traceability**. A `JOIN` yielding matches only proves two datasets agree under stated conditions; proving **accuracy** requires sufficiently independent, fit-for-purpose evidence. In **DATA_QUALITY**, selecting and evaluating reference sources is the prerequisite before using SQL/Java to define rules, measure metrics, detect anomalies, and handle bad records; when a source is not yet trustworthy enough, the most accurate outcome is sometimes **"unverifiable."**
