# Evaluating Reference Data Freshness and Trustworthiness

## 1. A "Well-Formatted" Reconciliation Source Can Still Lead to Wrong Conclusions

Suppose a revenue pipeline receives orders from `WEB` and `PARTNER`. Operations wants to verify `gross_amount` on each order against an invoice table `verified_invoices` published by Finance. Both datasets have all required columns, parseable numeric values, and a JOIN returns rows. Yet that **does not prove the reconciliation is trustworthy**:

- The newly downloaded invoice list may contain only **70%** of the current period's invoices.
- A fully loaded version may **not yet be approved by the data owner**.
- An invoice may have been adjusted after the reference table snapshot was taken.
- The JOIN may match the **wrong version** of an invoice or multiply rows due to overlapping validity intervals.
- The reference table may have been **copied from the very orders table** under test: both sides match, yet provide no independent evidence of accuracy.

In the **DATA_QUALITY** module, **accuracy** requires data to reflect the true real-world entity, event, or value based on appropriate evidence. **Reference data** is one such evidence source; however, the **freshness** and **trustworthiness** of the reference source itself must be evaluated before use.

Key takeaway:

> **A fresh reference is not automatically right; an approved reference is not automatically up to date; and a successful reconciliation does not automatically prove accuracy if the two sides are not independent or do not share the same semantics.**

This lesson belongs to the **Accuracy** chapter, yet connects to all five remaining dimensions: **completeness** of the reference set, **validity** of schema and code domains, **consistency** of mappings, **uniqueness** of effective records, and **timeliness** of updates. Each dimension addresses a prerequisite for using a reference as accuracy evidence.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish **reference data age**, **watermark**, **business effective time**, and **version publication time**.
2. Evaluate trustworthiness through **source authority, lineage, reconciliation independence, approval, integrity, and coverage**.
3. Select the exact **as-of** reference record for a transaction and pin `reference_version` per run.
4. Classify outcomes into `PASS`, `FAIL`, `NOT_APPLICABLE`, and `NOT_EVALUATED` alongside reference source reason codes.
5. Write PostgreSQL SQL and Java 17 code to validate releases, freshness, effective-time lookups, and value comparisons.
6. Compute reference readiness, lookup/audit coverage, and accuracy rate metrics, integrating them into quality gates, quarantine, and pipeline alerts.

## 2. Freshness Is Not a Single Number

A system typically involves at least **four timestamps** for a reference dataset:

| Timestamp | Meaning | Question to Answer |
|---|---|---|
| `valid_from` / `valid_to` | **Business validity** of a value/relationship. | Which code, price, or invoice applied at transaction time? |
| `source_watermark` | The point through which the source confirms changes are covered, per defined pipeline semantics. | Up to what time are events fully reflected? |
| `fetched_at` | When the checking system retrieved the reference data. | When was the copy synced? |
| `published_at` / `approved_at` | When the reference release was published/approved for use. | Is this release permitted to serve consumers yet? |

Example: on Dec 10 at 11:00, a snapshot is loaded at 10:05 with `source_watermark = 10:00` and approved at 10:15. If the reference SLA is at most 2 hours behind watermark, it is **fresh enough** for many current checks. However, an order occurring at **10:30** is not guaranteed to be covered by a snapshot committed only through 10:00.

For an order from last month, a reference release published yesterday may contain the right validity history; the "latest" release is not necessarily the only choice. What matters is **the right validity interval, sufficient evidence, and a pinned version for reconciliation**.

### 2.1. Lag Relative to Watermark

Given evaluation time `evaluated_at` and source watermark `source_watermark`:

\[
\mathrm{ReferenceAge}
= \mathrm{evaluated\_at}-\mathrm{source\_watermark}
\]

An illustrative **training** policy is `0 <= ReferenceAge <= 2 hours`. Also check for future source timestamps: a negative age can indicate clock skew, differing watermark definitions, or sync issues, and must never be treated as "super fresh."

**Do not confuse** `evaluated_at - fetched_at` with `evaluated_at - source_watermark`. A job reloading a stale table at 10:59 cannot turn data that actually stopped at 07:00 into data current as of 10:59.

Watermarks also depend on the source contract: some systems log "events received up to T" rather than **guaranteeing completeness of all events before T**. Measuring coverage accurately requires confirming semantics, late-arrival behavior, and the source's reconciliation/manifest mechanism.

### 2.2. Two Modes of Using a Reference Release

- **Near-real-time reconciliation:** typically requires a watermark close to `evaluated_at`, an approved release, and coverage of the event time. If the reference is too stale, pause accuracy conclusions rather than flagging source data as wrong.
- **Reproducing a historical audit:** prioritizes the exact reference release, rules, and time conditions **used in the original evaluation**. That snapshot no longer being fresh relative to today does not diminish its reproducibility value. If you want to apply current data to re-evaluate history, create a separate **re-evaluate** run.

## 3. What Makes Up Reference Trustworthiness?

A source can update on time yet contain wrong content; another source can have well-audited content yet update slowly. Do not lump both into one "good reference" label.

| Criterion | How to Verify | Risk if Omitted |
|---|---|---|
| **Authority** | Who owns and has authority to confirm values? Is there an approval workflow? | Using draft tables or sources lacking legal/business accountability. |
| **Provenance / lineage** | Originating system, processing steps, version ID, snapshot time, checksum. | Unable to trace why values changed. |
| **Reconciliation independence** | Is the reference confirmed by documents/processes independent from the data under test? | Two tables generated from the same defect produce a "false match." |
| **Integrity** | Verify checksum/signature per process; schema and format match. | Corrupted download, tampering, or wrong version received. |
| **Coverage** | Matching manifest/partitions, expected row counts, source/period scope, clear watermark semantics. | JOIN misses an invoice and falsely blames the order. |
| **Uniqueness and valid time** | No duplicate keys or overlapping validity intervals for the same key within a version. | JOIN multiplies rows, picks the wrong value, or miscounts errors. |
| **Freshness and readiness** | Watermark SLA, publication time, release status, and load progress. | Evaluating against an outdated or incomplete reference. |
| **Semantic alignment** | Same currency, taxes/fees, transaction type, point in time, and rounding rules. | Comparing two numbers with different meanings and concluding mismatch. |

### Four Mandatory Questions Before Calling a Reference Source "Authoritative"

1. **Who confirms it?** `verified_invoices` must truly be documents verified by Finance, not merely named that way. An owner and a correction process are required.
2. **How independently was the data created?** If `verified_amount` is simply copied from `staging_orders.claimed_amount`, equality has zero value for proving accuracy.
3. **Which subjects are covered?** All orders? Only invoiced orders? Only an audit sample? You cannot extrapolate the accuracy rate of the whole source from a biased subset.
4. **Is the evidence timely and semantically aligned?** An adjusted invoice may have multiple versions; pre-tax amount differs from net receivable after shipping fees.

**Checksums are necessary but not sufficient.** They indicate the dataset matches the expected transfer signature, not that the numbers inside reflect reality. Likewise, an "approved" flag does not replace checking coverage or freshness.

## 4. Data Model: Separating Releases, Reference Records, and Reconciliation Results

Consider a pipeline receiving:

**Input table `staging_orders`**

| Field | Meaning |
|---|---|
| `batch_id`, `ingest_row_id` | One ingested row, traceable even for duplicate rows. |
| `source_system` | Order source: WEB, POS, PARTNER. |
| `order_id`, `invoice_id` | Declared business keys of the order and document. |
| `claimed_gross_amount` | Gross amount before adjustments per contract, type `numeric(18,2)`. |
| `currency_code` | Currency code of the compared amount. |
| `event_at` | Business timestamp, type `timestamptz`. |

**Reference release table `dq_ref_release`**

```text
dq_ref_release(
    dataset_id              text,
    reference_version       text,
    source_id               text,
    source_watermark        timestamptz,
    fetched_at              timestamptz,
    published_at            timestamptz,
    approved_at             timestamptz,
    status                  text,     -- APPROVED / DRAFT / REVOKED
    checksum_valid          boolean,
    completeness_confirmed  boolean,
    provenance_verified     boolean
)
UNIQUE(dataset_id, reference_version)
```

**Reference record table `ref_verified_invoices`**

```text
ref_verified_invoices(
    reference_version    text,
    invoice_id           text,
    verified_amount      numeric(18,2),
    currency_code        text,
    valid_from           timestamptz,
    valid_to             timestamptz,  -- NULL if no end date yet
    verification_state   text          -- VERIFIED / PENDING / REVOKED
)
```

**Meaning:** each `reference_version` identifies a frozen snapshot. Within one version, an `invoice_id` may have **only one effective record at any point in time**. An adjusted invoice creates validity history or a new release version per policy; never silently mutate approved data.

**Result table `dq_accuracy_results`** should store `run_id`, `ingest_row_id`, `rule_id`, `rule_version`, `reference_version`, `outcome`, `reason_code`, `checked_at`, and a reference to raw. Per rule, there is **only one final result** per `(run_id, ingest_row_id, rule_id, rule_version)`; retries are logged in a separate execution history.

### 4.1. Valid Time and Recorded Time

Business validity intervals should be half-open:

\[
\mathrm{valid\_from}\leq\mathrm{event\_at}
<\mathrm{valid\_to}
\]

If `valid_to IS NULL`, the record is valid indefinitely into the future, **within the scope provided by the release**. Using half-open `[from, to)` avoids matching two records simultaneously at a period boundary.

Do not confuse `event_at` with `fetched_at`; a June transaction can be reconciled using a snapshot fetched in July, yet must select **the value valid in June**. If you need to know "what did operators know back in June?", you need both **valid time** and **recorded/publication time** (*bitemporal* thinking), not just an `updated_at` column.

## 5. Quality Gate for References Before Evaluating Accuracy

Do not run the reconciliation JOIN first and only later discover the catalog was incomplete. Use a two-tier workflow:

1. **Preflight reference release:** correct version, approved, valid lineage and checksum, sufficient scope per manifest, no duplicate/overlapping validity, watermark meets policy.
2. **Per-order reconciliation:** evaluate accuracy only on rows with clear applicability, ready reference source, and an exact unique matching document at `event_at`.

```mermaid
flowchart TD
    A["Select run, rule version, and reference_version"] --> B["Check release: authority, checksum, coverage, watermark"]
    B --> C{"Reference ready and policy-compliant?"}
    C -->|No| D["NOT_EVALUATED / incident REF_UNAVAILABLE"]
    C -->|Yes| E["Lookup invoice by key and event_at"]
    E --> F{"Exactly one valid record?"}
    F -->|No| G["NOT_EVALUATED / missing or conflicting reference"]
    F -->|Yes| H{"Verified and same money semantics?"}
    H -->|No| I["NOT_EVALUATED or FAIL on separate rule"]
    H -->|Yes| J["Compare amount against tolerance"]
    J -->|Match| K["PASS accuracy"]
    J -->|Mismatch| L["FAIL accuracy + evidence"]
    D --> M["Metrics, coverage, quality gate"]
    G --> M
    I --> M
    K --> M
    L --> M
```

### Distinguishing Missing Reference from Bad Source Data

If an order finds no invoice:

- Under a policy **requiring every order to have an invoice**, a separate **linked-document completeness** rule can return `FAIL` once the release has proven full coverage of the expected set.
- Under the **amount comparison** rule, without an invoice you **cannot conclude whether the amount is right or wrong**: record `NOT_EVALUATED / INVOICE_NOT_FOUND` and lower accuracy coverage.
- If the snapshot was partially loaded or the watermark has not covered the event yet, concluding "invoice does not exist" is **unfounded**. Log a reference/coverage error rather than labeling the transaction bad.

A low-quality reconciliation source can inflate both **false positives** and **false negatives**. Separating statuses is crucial so dashboards do not display "100% accuracy" after dropping every unreconciled row.

## 6. PostgreSQL: Checking Whether a Release Qualifies

Suppose `dq_ref_release` has a unique row for `('verified_invoices', :reference_version)`. The job supplies bind parameters `:reference_version` and `:evaluated_at` (`timestamptz`), and the illustrative freshness threshold is **2 hours**.

```sql
SELECT
    dataset_id,
    reference_version,
    source_watermark,
    fetched_at,
    published_at,
    approved_at,
    status,
    checksum_valid,
    completeness_confirmed,
    provenance_verified,
    EXTRACT(EPOCH FROM
        (CAST(:evaluated_at AS timestamptz) - source_watermark)
    ) AS reference_age_seconds,
    CASE
        WHEN status <> 'APPROVED'
             OR approved_at IS NULL
             OR approved_at > CAST(:evaluated_at AS timestamptz)
             OR checksum_valid IS DISTINCT FROM TRUE
             OR completeness_confirmed IS DISTINCT FROM TRUE
             OR provenance_verified IS DISTINCT FROM TRUE
            THEN 'NOT_READY'
        WHEN source_watermark IS NULL
             OR published_at IS NULL
             OR published_at > CAST(:evaluated_at AS timestamptz)
             OR fetched_at IS NULL
            THEN 'NOT_READY'
        WHEN source_watermark > CAST(:evaluated_at AS timestamptz)
             OR CAST(:evaluated_at AS timestamptz)
                - source_watermark > INTERVAL '2 hours'
            THEN 'STALE_OR_INVALID_WATERMARK'
        ELSE 'READY'
    END AS reference_gate
FROM dq_ref_release
WHERE dataset_id = 'verified_invoices'
  AND reference_version = :reference_version;
```

**Note:** this query returns zero rows if the version does not exist; the orchestrator must treat that as `REF_RELEASE_MISSING`, not pass. A `completeness_confirmed` flag is meaningful only if backed by **manifest evidence or volume reconciliation**; the release must also be checked for duplicate keys, source scope, and validity intervals at the data level.

Do not set `READY` based solely on hours elapsed. In **reproduce historical audit** mode, apply a freshness policy relative to the **historical evaluation timestamp** or waive the "fresh relative to now" requirement with approval; data integrity and period validity must still hold.

### 6.1. Checking Duplicate Keys and Validity Intervals

Two simultaneously effective records for one `invoice_id` cause the reconciliation JOIN to multiply rows or pick values arbitrarily. You can detect overlapping intervals with distinct `valid_from` values:

```sql
SELECT
    a.invoice_id,
    a.valid_from AS a_from,
    a.valid_to AS a_to,
    b.valid_from AS b_from,
    b.valid_to AS b_to
FROM ref_verified_invoices AS a
JOIN ref_verified_invoices AS b
  ON a.reference_version = b.reference_version
 AND a.invoice_id = b.invoice_id
 AND a.valid_from < b.valid_from
 AND a.valid_from < COALESCE(
     b.valid_to, 'infinity'::timestamptz)
 AND b.valid_from < COALESCE(
     a.valid_to, 'infinity'::timestamptz)
WHERE a.reference_version = :reference_version;
```

Also enforce a **unique constraint on `(reference_version, invoice_id, valid_from)`** to block rows starting at the exact same timestamp (the pair query above intentionally skips that case), and check that `valid_from` is non-null and `valid_to > valid_from` when `valid_to` is present. In PostgreSQL, an exclusion constraint / range type can prevent overlaps at write time; preflight queries act as an additional safeguard.

Beyond uniqueness, reconcile `expected_count` and `loaded_count` from an authenticated manifest, checking source codes and daily partitions. **Duplicate rows must not count as increased coverage**; multiple reference records for the same key are a defect of the reference release, not proof of multiple valid invoices.

## 7. PostgreSQL: Versioned and Event-Time Reconciliation

The following example produces **one accuracy outcome per ingested record**. It pins `:reference_version`, picks the reference record effective at `event_at`, and separates comparison failures from missing comparison preconditions.

Assumptions:

- `claimed_gross_amount` and `verified_amount` both describe **gross amount normalized with the same taxes/fees and currency** per contract.
- The approved discrepancy tolerance is **0.01 currency unit**, using `numeric` instead of float.
- `reference_version` has been checked for uniqueness/non-overlap; the query still counts matching records to avoid arbitrary picks.
- `dq_ref_release` has at most one row per `(dataset_id, reference_version)`.
- This check follows a **near-real-time** policy, requiring snapshots no older than **2 hours** relative to `:evaluated_at` and watermarks covering order timestamps.

```sql
WITH population AS (
    SELECT
        batch_id, ingest_row_id, source_system, order_id,
        invoice_id, claimed_gross_amount, currency_code, event_at
    FROM staging_orders
    WHERE batch_id = :batch_id
),
evaluated AS (
    SELECT
        o.*,
        r.reference_version AS available_ref_version,
        r.source_watermark,
        r.status AS release_status,
        r.approved_at,
        r.published_at,
        r.checksum_valid,
        r.completeness_confirmed,
        r.provenance_verified,
        m.match_count,
        m.verified_amount,
        m.ref_currency,
        m.verification_state
    FROM population AS o
    LEFT JOIN dq_ref_release AS r
      ON r.dataset_id = 'verified_invoices'
     AND r.reference_version = :reference_version
    LEFT JOIN LATERAL (
        SELECT
            COUNT(*) AS match_count,
            MAX(v.verified_amount) AS verified_amount,
            MAX(v.currency_code) AS ref_currency,
            MAX(v.verification_state) AS verification_state
        FROM ref_verified_invoices AS v
        WHERE v.reference_version = :reference_version
          AND v.invoice_id = o.invoice_id
          AND o.event_at >= v.valid_from
          AND (v.valid_to IS NULL OR o.event_at < v.valid_to)
    ) AS m ON TRUE
),
classified AS (
    SELECT e.*,
        CASE
            WHEN available_ref_version IS NULL
                THEN 'REF_RELEASE_MISSING'
            WHEN release_status IS DISTINCT FROM 'APPROVED'
                 OR approved_at IS NULL
                 OR approved_at > CAST(:evaluated_at AS timestamptz)
                 OR published_at IS NULL
                 OR published_at > CAST(:evaluated_at AS timestamptz)
                 OR checksum_valid IS DISTINCT FROM TRUE
                 OR completeness_confirmed IS DISTINCT FROM TRUE
                 OR provenance_verified IS DISTINCT FROM TRUE
                THEN 'REF_NOT_TRUSTED_OR_NOT_READY'
            WHEN source_watermark IS NULL
                 OR source_watermark > CAST(:evaluated_at AS timestamptz)
                 OR CAST(:evaluated_at AS timestamptz)
                    - source_watermark > INTERVAL '2 hours'
                THEN 'REF_STALE_OR_INVALID_WATERMARK'
            WHEN NULLIF(BTRIM(invoice_id), '') IS NULL
                THEN 'INPUT_INVOICE_ID_MISSING'
            WHEN event_at IS NULL
                THEN 'INPUT_EVENT_TIME_MISSING'
            WHEN source_watermark < event_at
                THEN 'REF_EVENT_NOT_COVERED'
            WHEN claimed_gross_amount IS NULL OR currency_code IS NULL
                THEN 'INPUT_AMOUNT_OR_CURRENCY_MISSING'
            WHEN match_count = 0
                THEN 'REF_INVOICE_NOT_FOUND'
            WHEN match_count > 1
                THEN 'REF_AMBIGUOUS_VERSION'
            WHEN verification_state IS DISTINCT FROM 'VERIFIED'
                 OR verified_amount IS NULL OR ref_currency IS NULL
                THEN 'REF_INVOICE_NOT_VERIFIED'
            WHEN currency_code <> ref_currency
                THEN 'CURRENCY_MISMATCH'
            WHEN ABS(claimed_gross_amount - verified_amount) > 0.01
                THEN 'AMOUNT_MISMATCH'
            ELSE 'OK'
        END AS reason_code
    FROM evaluated AS e
)
SELECT
    batch_id, ingest_row_id, source_system, order_id,
    :reference_version AS reference_version,
    CASE
        WHEN reason_code = 'OK' THEN 'PASS'
        WHEN reason_code IN ('CURRENCY_MISMATCH', 'AMOUNT_MISMATCH')
            THEN 'FAIL'
        ELSE 'NOT_EVALUATED'
    END AS accuracy_outcome,
    reason_code
FROM classified
ORDER BY ingest_row_id;
```

**Explanation of key choices:**

1. Starting from `population` and using `LEFT JOIN` ensures orders missing an invoice, reference release, or timestamp **do not disappear**. A plain `INNER JOIN` on the invoice table drops unverified cases from the denominator, inflating match rates.
2. `LEFT JOIN LATERAL` returns **the count of matching reference records**; `MAX(...)` is merely an aggregate to keep one output row. When `match_count > 1`, the query returns `REF_AMBIGUOUS_VERSION` and **never uses MAX to pick a true invoice**.
3. `REF_INVOICE_NOT_FOUND` here means **amount accuracy is not yet evaluated**. If the contract mandates an invoice for every order, add a separate rule scoring `FAIL` for missing documents after confirming scope/manifest.
4. Compare `claimed_gross_amount` against `verified_amount` only when the document is **verified**, shares the same currency and semantics, and belongs to an accepted release. If currency conversion is needed, use a dedicated rule/reference for exchange rates with effective date, source, and rounding policy.
5. `CURRENCY_MISMATCH` and `AMOUNT_MISMATCH` are **FAIL** outcomes on trustworthy evidence; `REF_STALE_OR_INVALID_WATERMARK`, `REF_AMBIGUOUS_VERSION`, and `REF_NOT_TRUSTED_OR_NOT_READY` are **NOT_EVALUATED**, not proof that the order is wrong.
6. If multiple orders share an `invoice_id` due to retries or multiple business lines, check uniqueness/grain on the order side separately; never infer duplicate references from duplication in the transaction table.

### On the Scope of This Policy

The illustrative query fixes a **2-hour** SLA and reference version via `:reference_version`. A real environment needs a rule catalog with `rule_version`, typed parameters, eligible sources/transaction types, effective dates, release statuses, and approvers. When performing a **historical audit**, replace the freshness check per historical policy, **without erasing the trace of that policy change**.

## 8. Java 17: Resolver Using an Immutable Snapshot

A Java application should likewise receive the exact **reference release pinned for the run**, rather than calling "fetch latest invoice" per order. The code below illustrates a near-real-time policy check using `Duration` and `BigDecimal`, taking invoices belonging to the same `reference_version`.

```java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class InvoiceAccuracyValidator {
    public enum Status {
        PASS, FAIL, NOT_EVALUATED
    }

    public record Order(
        String rowKey, String invoiceId, BigDecimal claimedAmount,
        String currency, Instant eventAt
    ) {}

    public record Release(
        String referenceVersion,
        boolean approved,
        boolean checksumValid,
        boolean complete,
        boolean provenanceVerified,
        Instant sourceWatermark
    ) {}

    public record Invoice(
        String invoiceId, Instant validFrom, Instant validTo,
        BigDecimal verifiedAmount, String currency,
        boolean verified
    ) {
        boolean appliesAt(Instant eventAt) {
            return eventAt != null && validFrom != null
                && !eventAt.isBefore(validFrom)
                && (validTo == null || eventAt.isBefore(validTo));
        }
    }

    public record Result(
        String rowKey, Status status, String reasonCode
    ) {}

    public static Result evaluate(
        Order order,
        Release release,
        Map<String, List<Invoice>> invoicesById,
        Instant evaluatedAt,
        Duration maxAge
    ) {
        Objects.requireNonNull(order);
        Objects.requireNonNull(invoicesById);
        Objects.requireNonNull(evaluatedAt);
        Objects.requireNonNull(maxAge);
        if (maxAge.isNegative()) {
            throw new IllegalArgumentException("Negative freshness SLA");
        }

        if (release == null || !release.approved()
                || !release.checksumValid() || !release.complete()
                || !release.provenanceVerified()
                || release.sourceWatermark() == null) {
            return new Result(order.rowKey(), Status.NOT_EVALUATED,
                "REF_NOT_READY");
        }

        Duration referenceAge = Duration.between(
            release.sourceWatermark(), evaluatedAt);
        if (referenceAge.isNegative()
                || referenceAge.compareTo(maxAge) > 0) {
            return new Result(order.rowKey(), Status.NOT_EVALUATED,
                "REF_STALE_OR_INVALID_WATERMARK");
        }

        if (order.invoiceId() == null || order.invoiceId().isBlank()
                || order.eventAt() == null
                || order.claimedAmount() == null
                || order.currency() == null) {
            return new Result(order.rowKey(), Status.NOT_EVALUATED,
                "INPUT_PRECONDITION_MISSING");
        }
        if (order.eventAt().isAfter(release.sourceWatermark())) {
            return new Result(order.rowKey(), Status.NOT_EVALUATED,
                "EVENT_NOT_COVERED");
        }

        List<Invoice> matches = invoicesById.getOrDefault(
            order.invoiceId(), List.of()
        ).stream()
         .filter(v -> v.appliesAt(order.eventAt()))
         .toList();

        if (matches.isEmpty()) {
            return new Result(order.rowKey(), Status.NOT_EVALUATED,
                "REF_INVOICE_NOT_FOUND");
        }
        if (matches.size() != 1) {
            return new Result(order.rowKey(), Status.NOT_EVALUATED,
                "REF_AMBIGUOUS_VERSION");
        }

        Invoice ref = matches.get(0);
        if (!ref.verified() || ref.verifiedAmount() == null
                || ref.currency() == null) {
            return new Result(order.rowKey(), Status.NOT_EVALUATED,
                "REF_INVOICE_NOT_VERIFIED");
        }
        if (!Objects.equals(order.currency(), ref.currency())) {
            return new Result(order.rowKey(), Status.FAIL,
                "CURRENCY_MISMATCH");
        }

        BigDecimal delta = order.claimedAmount()
            .subtract(ref.verifiedAmount()).abs();
        if (delta.compareTo(new BigDecimal("0.01")) > 0) {
            return new Result(order.rowKey(), Status.FAIL,
                "AMOUNT_MISMATCH");
        }
        return new Result(order.rowKey(), Status.PASS, "OK");
    }
}
```

**Deployment prerequisites:** `invoicesById` must be built from **a single `reference_version`** and remain immutable at runtime. One approach is using `Map.copyOf` with `List.copyOf`, while guarding the load process against concurrent edits; never pass a Map holding records from multiple versions into the same evaluator.

The code assumes `Release.approved` was already computed from **release status, `approved_at`, `published_at`, and valid approval authority**. In production, validate these timestamps in a dedicated preflight step; if missing, return `NOT_EVALUATED`. Scoping this out avoids duplicating release certification logic per record, but **preflight must never be skipped**.

Just like SQL, if the reference snapshot is incomplete, Java must not flag every unfound invoice as `FAIL`. And if the amount originates from the same non-independent source, `PASS` only indicates two matching values, not sufficient basis to assert accuracy.

## 9. Freshness, Coverage, and Accuracy Metrics Must Be Reported Together

Do not build a dashboard showing only "percentage of data matching reference." To make results meaningful, track at a minimum:

| Metric | Numerator / Measurement | Denominator / Scope | Question |
|---|---|---|---|
| **Reference age** | `evaluated_at - source_watermark` | Time unit, per release | How current are the changes reflected by the reference? |
| **Release readiness** | Versions passing checksum, approval, completeness, provenance, and freshness policy | Required releases | Is the reference permitted to support conclusions? |
| **Reference lookup coverage** | Records with exactly one effective reference document | Eligible records needing reconciliation | Is reference evidence sufficient? |
| **Accuracy evaluation coverage** | Rows with `PASS` or `FAIL` on the accuracy rule | Expected rows to evaluate | How much data has a trustworthy conclusion? |
| **Accuracy pass rate among evaluated** | Accuracy `PASS` rows | Accuracy `PASS + FAIL` rows | Among records with sufficient evidence, what is the match rate? |
| **Accuracy failure rate among evaluated** | Accuracy `FAIL` rows | Accuracy `PASS + FAIL` rows | How many verified reconciliations failed? |
| **Reference anomaly rate** | Duplicate/overlapping reference keys, missing values, or unverified records | In-scope reference keys/records | Is the reference trustworthy enough as ground truth? |
| **Batch/source presence** | Received batches/partitions | Batches/partitions per manifest, schedule, or SLA | Was input data lost before reconciliation? |

For eligible populations:

\[
\mathrm{AccuracyPassRate}(\%) =
100\times\frac{\#\mathrm{PASS}}
{\#\mathrm{PASS}+\#\mathrm{FAIL}}
\]

\[
\mathrm{AccuracyCoverage}(\%) =
100\times\frac{\#\mathrm{PASS}+\#\mathrm{FAIL}}
{\#\mathrm{ExpectedEligible}}
\]

**Do not turn `NOT_EVALUATED` into `PASS`.** If the accuracy rate denominator is 0, report `N/A` and the corresponding incident/coverage gap. A dataset with a `100%` match rate on **2 out of 1,000** rows cannot be advertised as "100% accuracy across all 1,000 rows."

### SQL Aggregating Stored Results

Suppose `dq_accuracy_results` stores each final accuracy rule outcome by `run_id`, `ingest_row_id`, and `rule_version`; `dq_expected_accuracy` stores one row **for every subject within the required reconciliation scope**, even if no result exists yet. Both tables must have unique keys at their respective grains.

```sql
WITH expected AS (
    SELECT ingest_row_id
    FROM dq_expected_accuracy
    WHERE run_id = :run_id
),
outcomes AS (
    SELECT ingest_row_id, outcome, reason_code
    FROM dq_accuracy_results
    WHERE run_id = :run_id
      AND rule_version = :rule_version
),
joined AS (
    SELECT
        e.ingest_row_id,
        o.outcome,
        o.reason_code
    FROM expected AS e
    LEFT JOIN outcomes AS o
      ON o.ingest_row_id = e.ingest_row_id
)
SELECT
    COUNT(*) AS expected_eligible,
    COUNT(*) FILTER (WHERE outcome = 'PASS') AS passed,
    COUNT(*) FILTER (WHERE outcome = 'FAIL') AS failed,
    COUNT(*) FILTER (
        WHERE outcome IS NULL OR outcome = 'NOT_EVALUATED'
    ) AS missing_or_not_evaluated,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE outcome = 'PASS')
        / NULLIF(
            COUNT(*) FILTER (WHERE outcome IN ('PASS', 'FAIL')), 0
        ), 2
    ) AS accuracy_pass_rate_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE outcome IN ('PASS', 'FAIL')
        ) / NULLIF(COUNT(*), 0), 2
    ) AS accuracy_coverage_pct
FROM joined;
```

If `NOT_APPLICABLE` appears in the expected set, that signals **the expected set was not properly resolved** or applicability conditions changed; report it separately rather than treating it as pass. When a batch has 0 rows, the query returns `NULL` for rates due to `NULLIF`; reconcile against the manifest to detect missing batches.

To analyze bias, slice by source, region, product, period, and transaction type. A source with fewer reference invoices can have **low coverage** even if the match rate on reconciled orders is very high. Comparing two sources by accuracy pass rate alone can lead to wrong decisions.

## 10. How Defective Reference Data Alters Conclusions

| Scenario | Freshness / Trust State | Reasonable Reconciliation Outcome |
|---|---|---|
| Audited invoice, right version/validity, amount and currency match. | Qualifying reference. | `PASS` |
| Audited invoice, right version/validity, amount differs beyond tolerance. | Qualifying reference. | `FAIL / AMOUNT_MISMATCH` |
| Order has `invoice_id` but release missed partitions during load. | Insufficient coverage. | `NOT_EVALUATED / REF_NOT_READY` |
| Catalog has two overlapping effective rows for the same invoice. | Non-unique. | `NOT_EVALUATED / REF_AMBIGUOUS_VERSION` |
| Snapshot loaded today yet watermark stopped yesterday. | Too stale for current SLA. | `NOT_EVALUATED / REF_STALE` (under realtime policy). |
| Unapproved document, PENDING status. | Insufficient authority. | `NOT_EVALUATED / REF_NOT_VERIFIED` |
| `claimed_gross_amount` matches data copied directly from the order itself. | No independent evidence. | Do not certify accuracy; check provenance and redesign reconciliation. |
| June order re-reconciled using the right historical release version. | Not fresh as of today, yet valid for reproduce mode. | Evaluable under historical policy; record mode and reference version. |

**Distinguish two error types:** an accuracy rule `FAIL` says **there is trustworthy evidence showing the source value does not match**. `NOT_EVALUATED` says **there is insufficient evidence to conclude**. Both can block data publication per policy, yet **must never be mixed into source-data error statistics**.

## 11. Anomaly Investigation, Error Handling, and Pipeline Monitoring

A well-operated pipeline should record events at each layer:

```mermaid
flowchart LR
    A["Ingest raw order + metadata"] --> B["Check completeness/validity"]
    C["Ingest reference release"] --> D["Preflight: approval, checksum, coverage, watermark"]
    B --> E["Select as-of by event_at"]
    D --> E
    E --> F["Evaluate amount accuracy"]
    F -->|PASS| G["Curated + lineage"]
    F -->|FAIL| H["Quarantine/reconcile with owner"]
    F -->|NOT_EVALUATED| I["Reference incident or missing input"]
    H --> J["Fix with evidence + idempotent replay"]
    I --> J
    J --> E
    G --> K["Metrics + monitoring"]
    H --> K
    I --> K
```

### Anomalies to Monitor

- **Rising `reference_age_seconds`** or a stagnant watermark while `fetched_at` stays fresh: the pipeline may simply be reloading an old snapshot.
- **Lookup coverage drops for one source/region:** possibly missing partitions, changed invoice keys, or a partner not yet sending invoices; do not rush to conclude transaction amounts are wrong.
- **Rising overlapping effective records:** the release contains historical versions whose validity intervals were not properly closed.
- **Accuracy mismatches rise right after a reference version change:** review the amount formula, invoice adjustments, tolerance, and temporal rules.
- **`NOT_EVALUATED` rises while `FAIL` drops:** quality metrics may look better simply due to missing evidence, so always monitor coverage.
- **Inputs stop arriving:** any rate computed over an empty set is uninformative; alert on batch presence/freshness of serving tables.

An incident should include `run_id`, `batch_id`, `ingest_row_id`, `source_system`, `rule_id`, `rule_version`, `reference_version`, `source_watermark`, `event_at`, `reason_code`, owner, and a pointer to the raw record. For sensitive invoice details, use IDs or access-controlled evidence paths; do not push full personal financial details onto open dashboards.

### Response Workflow

1. **Confirm the release**: right version? approved by right owner? valid checksum/manifest/effective keys? watermark reflects true scope?
2. **Confirm semantics**: same `invoice_id`, same currency, same amount type, same timestamp, and rounding policy?
3. **Isolate the incident**: transaction source defect, reference release defect, mapping/JOIN defect, or check job defect?
4. **Fix at the right place**: fix upstream or publish a new reference release; never silently mutate approved audit data.
5. **Idempotent replay**: reprocess by explicit run/version, avoiding duplicate invoices or rows; preserve before/after results.
6. **Keep monitoring**: reference freshness, lookup coverage, accuracy coverage, pass/fail rates, impacted row counts, and publication timestamps.

When a quality gate decides whether to block data, severity depends on **transaction value and type**, not solely mismatch rate. A small discrepancy in a high-value transaction or on financial reporting data may require mandatory reconciliation.

## 12. Practice Exercise: Certifying the Reference Source Before Concluding Accuracy

Suppose a batch has 8 orders, all within the **mandatory invoice reconciliation** scope. Reconciliation policy requires tolerance of at most `0.01 VND`, amounts are gross amounts sharing the same definition across both sources, and the reference release has been independently confirmed by Finance.

**Release `ref-v7` details:**

- `evaluated_at = 2026-12-10 11:00:00+00`.
- `source_watermark = 2026-12-10 10:00:00+00`.
- `approved_at` and `published_at` are both before `evaluated_at`; checksum, completeness, and provenance are confirmed.
- Freshness SLA ≤ **2 hours**; all events in the table below satisfy `event_at ≤ source_watermark`.

| Row | invoice_id | claimed_gross_amount | currency | Reference State at `event_at` |
|---|---|---:|---|---|
| `r1` | `A` | 100.00 | VND | Exactly one `VERIFIED` invoice, 100.00 VND. |
| `r2` | `B` | 150.00 | VND | Exactly one `VERIFIED` invoice, 140.00 VND. |
| `r3` | `C` | 50.00 | VND | Exactly one `VERIFIED` invoice, 50.00 USD. |
| `r4` | `D` | 80.00 | VND | No effective invoice found. |
| `r5` | `E` | 70.00 | VND | **Two** overlapping effective invoice versions. |
| `r6` | `F` | 20.00 | VND | One invoice, but `verification_state = PENDING`. |
| `r7` | Blank | 30.00 | VND | Cannot identify the document to reconcile. |
| `r8` | `G` | 0.00 | VND | Exactly one `VERIFIED` invoice, 0.00 VND. |

**Questions:**

1. Compute the reference age of `ref-v7`. Why does a snapshot loaded at 10:59 with `source_watermark = 07:00` **fail** the 2-hour SLA at 11:00?
2. Assign `PASS`, `FAIL`, or `NOT_EVALUATED` and one `reason_code` for all eight rows. Do not arbitrarily pick one of the two invoices for `r5`.
3. Compute **accuracy pass rate among evaluated**, **accuracy failure rate among evaluated**, **accuracy coverage** across the eight orders, and the **observed record error rate** of the accuracy rule.
4. If the system has no row in `dq_ref_release` for `ref-v7`, how must the quality gate respond? Why can't you conclude `0%` of records have errors simply because reconciliation didn't run?
5. A team replaces `verified_amount` with values copied directly from `claimed_gross_amount`. Both tables will match 100%; explain why there is still **insufficient basis to certify accuracy**.
6. Write SQL checking non-overlapping validity by `(reference_version, invoice_id)`, and list other uniqueness/validity conditions required before release.
7. Compare `reproduce` of June data against `re-evaluate` using an adjusted December invoice release. Which metadata must be stored to explain differences?
8. Suppose invoices exist for only 20% of orders under an approved sampling policy. Properly define `expected eligible` and **audit coverage**; do not extrapolate the sample match rate to all transactions without an appropriate sampling design.

### Reference Answers

**Reference age:** `11:00 − 10:00 = 1 hour`, meeting the 2-hour max SLA. If the watermark stopped at 07:00, reference age is **4 hours** even though `fetched_at` is 10:59; this release fails the realtime policy.

| Row | Outcome | Reason Code |
|---|---|---|
| `r1` | `PASS` | `OK` |
| `r2` | `FAIL` | `AMOUNT_MISMATCH` |
| `r3` | `FAIL` | `CURRENCY_MISMATCH` |
| `r4` | `NOT_EVALUATED` | `REF_INVOICE_NOT_FOUND` |
| `r5` | `NOT_EVALUATED` | `REF_AMBIGUOUS_VERSION` |
| `r6` | `NOT_EVALUATED` | `REF_INVOICE_NOT_VERIFIED` |
| `r7` | `NOT_EVALUATED` | `INPUT_INVOICE_ID_MISSING` |
| `r8` | `PASS` | `OK` |

Thus there are **2 PASS**, **2 FAIL**, **4 NOT_EVALUATED**. Among evaluated rows with sufficient evidence: `accuracy pass rate = 2/4 = 50%`, `accuracy failure rate = 2/4 = 50%`. **Accuracy coverage = 4/8 = 50%**; **observed record error rate of the accuracy rule = 2/8 = 25%**. Do not treat the four unevaluated rows as valid, and do not advertise 50% as the accuracy rate of **all** eight orders.

If `ref-v7` does not exist or is unapproved, return `NOT_EVALUATED` for dependent rows and open a reference release incident; **do not certify quality**. If the reference was copied from source data, replace it with independent evidence or explicitly disclose the comparison's limitations. For sampling, the `expected eligible` denominator comprises rows covered by the reconciliation policy; audit coverage must be measured against the sampling target, while extrapolating overall accuracy requires a representative sampling design and separate statistical methodology.

## 13. Checklist Before Using a Reference as Accuracy Evidence

1. **Authoritative source:** owner, approval workflow, independent evidence, and correction history verified.
2. **Fixed versions:** lock `reference_version`, `rule_version`, `run_id`, and configuration for reproducibility.
3. **Semantically sound freshness:** do not rely on fetch time alone; check source watermark, age, SLA, and coverage at `event_at`.
4. **Right effective period:** as-of lookup, half-open intervals, no overlapping or duplicate reference keys.
5. **Complete and intact reference:** checksum, manifest, source scope, primary keys, approval state, and verified documents.
6. **Aligned comparison semantics:** currency, taxes/fees, amount type, invoice version, and tolerance agreed beforehand.
7. **Four explicit statuses:** separate `PASS`, `FAIL`, `NOT_APPLICABLE`, and `NOT_EVALUATED`; log reason codes by incident category.
8. **Disclose coverage:** accuracy pass/fail rate, lookup coverage, expected eligible, reference readiness, and batch/source presence with numerators/denominators.
9. **Monitoring and remediation:** alert on stale releases, missing/duplicate references, rising discrepancies; quarantine, assign owners, and run idempotent replays.
10. **Preserve historical audit trail:** distinguish `reproduce` from `re-evaluate`; when references are revised, publish a new version and retain before/after results.

**Key takeaway:** Reference data serves as **accuracy measurement evidence** only when it is **fresh enough for the intended use, valid at the right effective time, backed by trustworthy provenance and authority, complete in scope, unambiguous in keys, and semantically aligned with the checked data**. Measuring reference freshness, trustworthiness, and coverage alongside reconciliation rates keeps **DATA_QUALITY** systems from drawing false conclusions and controls SQL/Java pipelines with reproducible evidence.
