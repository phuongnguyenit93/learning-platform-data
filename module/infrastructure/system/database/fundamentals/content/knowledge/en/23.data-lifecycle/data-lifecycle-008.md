# Reconciling and Cleaning Data Without Losing Business Meaning

> **Chapter:** Data Lifecycle  
> **Scope:** DATABASE_FUNDAMENTALS — building a foundation in database management systems, relational and non-relational models, table structure, keys, and integrity constraints; learners understand normalization, basic SQL, transactions, concurrency, indexing, and principles for choosing, connecting, and operating data warehouses.

## 1. Why Must Data Reconciliation and Cleaning Be Done Carefully?

A sales system may record the same transaction in multiple places: the application creates the order, the payment gateway confirms funds, the warehouse updates stock issue, and the general ledger books the accounting entry. These systems can update at different times and use different representations.

For example, an order is created at 10:00, the payment gateway sends confirmation at 10:02, yet the settlement file is only downloaded at end of day. In the meantime, the order status may still be `PAYMENT_PENDING`. If a cleanup job treats every pending order as erroneous and switches it to `CANCELED`, the system could cancel a successfully paid order.

Other common mistakes include:

- A customer appears twice due to Vietnamese diacritic or whitespace variations, yet they are actually two distinct people with similar names.
- A transaction is sent multiple times due to network retries; identical records could be technical retries or genuine repeat payments.
- Order totals differ from payment totals because of fees, discounts, taxes, refunds, or rounding rules.
- A record lacks a province code due to legacy data, yet lacks sufficient evidence to infer the right code.
- Late-arriving data causes intraday reports to diverge temporarily even though no system error occurred.
- Two sources both supply addresses: one is newer, while the other is officially verified; picking the latest record is not always right.
- A normalization step strips leading zeros from customer codes, altering the identifier.
- A record is physically deleted while an audit and reconciliation trail still requires preserving it.

**Reconciliation** is the process of comparing data between sources or business stages to identify matches, discrepancies, and root causes. **Data cleaning** is detecting, classifying, and resolving data quality issues according to explainable and verifiable rules.

The goal is not to force every row to look alike. The goal is to bring data to a trustworthy state while preserving business meaning, provenance, history, and legitimate business differences.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish reconciliation, quality checks, standardization, and data correction.
2. Identify data sources, matching keys, and business invariants.
3. Distinguish genuine discrepancies from late-arriving data, intermediate states, and valid differences.
4. Build profiling and error-classification workflows before modifying data.
5. Standardize formats without altering identifiers or meaning.
6. Detect duplicate records and resolve entities under controlled criteria.
7. Handle NULL, missing, empty, and default values per business contracts.
8. Design staging, quarantine, audit trails, and canonical data tables.
9. Use SQL to detect discrepancies, produce reconciliation reports, and record safe corrections.
10. Ensure workflows are repeatable, recoverable, and avoid creating duplicate effects.

## 2. Distinguishing Reconciliation from Cleaning

The two activities often go together, yet answer different questions.

| Activity | Primary Question | Example |
|---|---|---|
| Reconciliation | Do two sources reflect the same events or the same total? | Comparing payment provider vs. orders |
| Profiling | What shape and quality does the current data have? | Counting NULLs, out-of-domain values, status distributions |
| Validation | Do records satisfy defined rules? | Non-negative amounts, valid currency codes |
| Standardization | What unified representation format can values be cast into? | Trimming whitespace, uppercasing country codes |
| Deduplication | Do any records represent the same entity or event? | Detecting duplicate customer profiles |
| Correction | Is there enough evidence to fix a wrong value? | Fixing province code from a verified source |
| Enrichment | Can missing info be supplemented from a trusted source? | Adding region code from a standard catalog |
| Quarantine | Which records need inspection before entering canonical data? | Transactions missing a matching key |

Do not use one massive UPDATE to perform all of these at once. First determine the issue type, confidence level, and corresponding handling rule.

## 3. Identify Data Sources and Each Source's Authority

Reconciliation is meaningful only when you know what is being compared. Two systems may both store a field named `amount` yet define it differently: one holds pre-tax subtotal, the other holds net funds settled after fees.

Before writing SQL, document source metadata:

| Attribute | Question to Answer |
|---|---|
| Source owner | Which system or organization creates the data? |
| Business definition | Does one row represent an event, state, or balance? |
| Source key | Within what scope is the ID unique? |
| Timestamps | Event time, recorded time, or file receipt time? |
| Units | VND, USD, quantity, grams, or another unit? |
| Statuses | Which statuses are valid and how do they transition? |
| Completeness | Can data arrive late, go missing, or be re-sent? |
| Authority | Which source is authoritative for each specific field? |
| Correction mechanism | Does the source send updates, reversals, or correction events? |

### 3.1. No Single Source Is Always Right for Every Field

For example:
- The order system is authoritative for order items and price at placement time.
- The payment gateway is authoritative for authorize/capture/refund outcomes.
- The general ledger is authoritative for posted accounting entries.
- The warehouse system is authoritative for actual quantities issued/received.

If order status is `PAID` yet no successful capture exists, check status definitions and business workflows. Never assume one table is always authoritative for all columns.

### 3.2. Source of Truth Can Vary by Field and Point in Time

One system may be authoritative for the current address, yet historical records must keep the address effective when a contract was signed. A newer source must not overwrite historical data when business rules require snapshots.

Specify:
- Which field comes from which source.
- When a source record becomes effective.
- Which source takes priority on conflict.
- Whether both raw and standardized values must be retained.

## 4. Defining Keys and Reconciliation Scope

To compare two datasets, define how to identify the same object or event.

### 4.1. Surrogate Keys and Business Keys

- **Surrogate key:** system-generated ID, such as `order_id`.
- **Business key:** meaningful code in the workflow, such as a payment provider's transaction ID.
- **Composite key:** combination of fields, such as `(provider_code, provider_transaction_id)`.
- **Correlation ID:** identifier linking events across multiple services; may not be a unique key on a record.

For instance, transaction code `TX-100` might appear across two different payment gateways. The matching key should include the provider:

~~~sql
UNIQUE (provider_code, provider_transaction_id)
~~~

Using only `provider_transaction_id` could wrongly match two transactions from different providers.

### 4.2. Keys Must Have Clear Scope and Lifetime

A code might be unique within one day, one store, one tenant, or one source system. Document uniqueness scope explicitly.

Never drop leading zeros from string codes. Codes `000123` and `123` can be two distinct identifiers even though both can be parsed as integers.

### 4.3. Reconciling by Composite Keys

Suppose a system stores payments:

~~~sql
CREATE TABLE provider_payments (
    provider_code TEXT NOT NULL,
    provider_transaction_id TEXT NOT NULL,
    order_id BIGINT,
    amount NUMERIC(18, 2) NOT NULL,
    currency_code CHAR(3) NOT NULL,
    provider_status TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    imported_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (provider_code, provider_transaction_id)
);
~~~

The composite primary key prevents loading the same source transaction twice under the same identifier. If the provider recycles IDs, include additional scope such as merchant account or environment.

## 5. Data Quality Dimensions

Data quality is not just "no NULLs." A good dataset must be evaluated across multiple dimensions.

| Quality Dimension | Meaning | Example Check |
|---|---|---|
| Accuracy | Values reflect real/business facts | Amount matches source voucher |
| Completeness | Required fields are present | No missing order_id |
| Consistency | Sources/rules do not contradict | Line-item sum matches order total |
| Validity | Values belong to valid domains/formats | Valid currency code |
| Uniqueness | No duplicates per defined key | One record per provider transaction |
| Timeliness | Data arrives within expected deadlines | Settlement file arrives before cutoff |
| Referential integrity | Referenced relationships exist | payment.order_id has matching order |

A record can be format-valid yet business-invalid—for instance, a valid shipping date that precedes the order date. Conversely, missing an optional field is not necessarily an error.

## 6. Profiling Before Editing

Profiling measures existing data before deciding on actions. Never start by running UPDATEs on whatever looks unusual.

### 6.1. Counting Rows and NULLs

~~~sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(order_id) AS rows_with_order_id,
    COUNT(*) FILTER (WHERE amount IS NULL) AS missing_amount,
    COUNT(*) FILTER (WHERE currency_code IS NULL) AS missing_currency
FROM staging_orders;
~~~

`FILTER` syntax is PostgreSQL-specific. Other DBMSs can use `SUM(CASE WHEN ... THEN 1 ELSE 0 END)`.

### 6.2. Inspecting Value Distributions

~~~sql
SELECT status, COUNT(*) AS row_count
FROM staging_orders
GROUP BY status
ORDER BY row_count DESC;
~~~

Distributions uncover strange statuses, inconsistent casing, or new values not yet handled by the system.

### 6.3. Checking Domains and Constraints

~~~sql
SELECT *
FROM staging_orders
WHERE amount < 0
   OR currency_code NOT IN ('VND', 'USD', 'EUR')
   OR order_id IS NULL;
~~~

This query is illustrative. If refunds are represented as negative amounts, `amount < 0` may be valid in a ledger table. Rules must derive from the table's own definition rather than being copied blindly from another table.

### 6.4. Checking Periodic Completeness

~~~sql
SELECT
    date_trunc('day', imported_at) AS import_day,
    COUNT(*) AS imported_rows
FROM staging_orders
GROUP BY 1
ORDER BY 1;
~~~

An unusual drop in row count may indicate missing files, source changes, or reporting period shifts. Do not conclude data was lost solely from a count chart.

### 6.5. Recording Baselines

Save profiling results per batch/run:
- Total row count.
- Valid row count.
- Quarantined row count.
- Distinct key count.
- Total amount by currency.
- Status distribution.
- Latest data timestamp.
- Row count changed compared to previous run.

Baselines reveal quality shifts over time and verify whether a cleanup pass improved data or merely reduced row counts.

## 7. Classifying Discrepancies Before Handling

Not every difference is an error. A reconciliation system should assign countable, investigable reason codes.

| Classification Code | Situation | Handling Direction |
|---|---|---|
| MATCHED | Both sources match per rules | Record reconciliation outcome |
| SOURCE_ONLY | Present in source A, absent in B | Wait for arrival or investigate omission |
| TARGET_ONLY | Present in B, unseen in A | Check source, period, and scope |
| AMOUNT_MISMATCH | Amounts differ | Check fees, taxes, refunds, rounding |
| CURRENCY_MISMATCH | Currencies differ | Check conversion and currency codes |
| STATUS_PENDING | Transaction not yet finalized | Wait within valid window |
| DUPLICATE_CANDIDATE | Multiple records may be duplicates | Review by keys and evidence |
| INVALID_FORMAT | Fails format checks | Standardize if safe, or quarantine |
| REFERENTIAL_GAP | Missing referenced record | Wait, enrich, or investigate |
| BUSINESS_CONFLICT | Sources contradict on business terms | Apply authority rule or review |

Classification codes must be stable for trend reporting. Avoid storing only an `error = true` flag, as it reveals neither root cause nor remediation path.

## 8. Control Totals and Row-Level Reconciliation

Two complementary levels of verification exist.

### 8.1. Control Totals

Compare total row counts, monetary sums, transaction counts by status, or total quantities per period.

Example:

~~~sql
SELECT
    currency_code,
    COUNT(*) AS payment_count,
    SUM(amount) AS gross_amount
FROM provider_payments
WHERE occurred_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
  AND occurred_at <  TIMESTAMPTZ '2027-01-01 00:00:00+07'
GROUP BY currency_code
ORDER BY currency_code;
~~~

Aggregate separately by currency; never sum VND directly with USD. Align periods, timezone cutoffs, included statuses, and refund/chargeback handling.

### 8.2. Row-Level Reconciliation

Equal total amounts do not prove individual transactions match. One transaction missing 100,000 and another over by 100,000 still produce identical totals.

Compare by key, checking:
- Present in both sources?
- Exactly one record per source?
- Do amount/currency/status match?
- Is the timestamp within the valid window?
- Are there related reversals or adjustments?

### 8.3. Bidirectional Reconciliation

Check both directions:
- Records in source missing from target.
- Records in target without a matching source.

Checking only one direction misses extra records or ungrounded entries.

## 9. SQL Examples for Reconciling Orders and Payments

Suppose `orders` and `provider_payments` tables exist with necessary columns.

~~~sql
SELECT
    o.order_id,
    o.amount AS order_amount,
    p.amount AS provider_amount,
    o.currency_code AS order_currency,
    p.currency_code AS provider_currency,
    p.provider_status,
    CASE
        WHEN p.provider_transaction_id IS NULL THEN 'ORDER_ONLY'
        WHEN o.currency_code <> p.currency_code THEN 'CURRENCY_MISMATCH'
        WHEN o.amount <> p.amount THEN 'AMOUNT_MISMATCH'
        WHEN p.provider_status NOT IN ('CAPTURED', 'SETTLED') THEN 'STATUS_PENDING'
        ELSE 'MATCHED'
    END AS reconciliation_status
FROM orders AS o
LEFT JOIN provider_payments AS p
  ON p.order_id = o.order_id;
~~~

This is a simple example requiring adjustment if:
- An order has multiple payments.
- Partial payments exist.
- Multiple captures/refunds occur.
- One provider transaction splits across multiple orders.
- Provider amounts are net after fees.
- `SETTLED` arrives after `CAPTURED`.

Never JOIN directly on `order_id` when the actual relationship is one-to-many and compare rows as if one-to-one. Aggregate or model the right cardinality first.

### 9.1. Avoiding Row Multiplication from One-to-Many JOINs

If an order has three payment events, a direct JOIN produces three rows for the same order. Summing `order.amount` after joining can triple the order total.

Pre-aggregate payments by order and currency:

~~~sql
WITH payment_totals AS (
    SELECT
        order_id,
        currency_code,
        SUM(amount) FILTER (
            WHERE provider_status IN ('CAPTURED', 'SETTLED')
        ) AS captured_total,
        COUNT(*) FILTER (
            WHERE provider_status IN ('CAPTURED', 'SETTLED')
        ) AS captured_count
    FROM provider_payments
    GROUP BY order_id, currency_code
)
SELECT
    o.order_id,
    o.amount AS order_amount,
    p.captured_total,
    p.captured_count,
    o.currency_code,
    p.currency_code AS payment_currency
FROM orders AS o
LEFT JOIN payment_totals AS p
  ON p.order_id = o.order_id
 AND p.currency_code = o.currency_code;
~~~

If one order involves multiple currencies, handle it with explicit business modeling rather than forcing it into one total.

To also detect payments lacking an order, use the pre-aggregated set and compare bidirectionally. The example below classifies presence of orders and payments; separate rules remain necessary to compare amount, currency, and status:

~~~sql
WITH payment_totals AS (
    SELECT
        order_id,
        currency_code,
        SUM(amount) FILTER (
            WHERE provider_status IN ('CAPTURED', 'SETTLED')
        ) AS captured_total
    FROM provider_payments
    GROUP BY order_id, currency_code
)
SELECT
    COALESCE(o.order_id, p.order_id) AS order_id,
    o.amount AS order_amount,
    p.captured_total,
    CASE
        WHEN o.order_id IS NULL THEN 'PAYMENT_ONLY'
        WHEN p.order_id IS NULL THEN 'ORDER_ONLY'
        ELSE 'PRESENT_IN_BOTH'
    END AS presence_status
FROM orders AS o
FULL OUTER JOIN payment_totals AS p
  ON p.order_id = o.order_id
 AND p.currency_code = o.currency_code;
~~~

If a payment has no `order_id` assigned yet, or an order spans multiple currencies, add explicit rules for NULL keys or multi-row orders. `FULL OUTER JOIN` only reveals both sides; it does not resolve matching business logic by itself.

## 10. Reconciling Amounts, Fees, and Tolerances

Comparing monetary figures requires understanding each number's definition.

For example:
- Line-item subtotal.
- Discount.
- Tax.
- Shipping fee.
- Payment gateway fee.
- Amount paid by customer.
- Amount settled by provider.
- Amount booked in ledger.

These quantities can legitimately differ. Write out the business equations:

~~~text
customer_payable =
    merchandise_subtotal
  - discount
  + tax
  + shipping_fee

provider_settlement =
    captured_amount
  - provider_fee
  - refund_amount
  - chargeback_amount
~~~

Two numbers should be compared directly only when they share the exact same definition and currency.

### 10.1. Use NUMERIC for Financial Values

Never convert money to floats for reconciliation. Use decimal types with agreed precision/scale and matching currency.

### 10.2. Tolerances Must Be Justified

Some systems require tolerances for rounding or currency conversion. Tolerances must:
- Be defined by business policy.
- Be scoped by currency or unit of measure.
- Have documented rationale and rule versions.
- Not conceal abnormal discrepancies.

Never use a generic condition like `ABS(a-b) < 1000` across all currencies and transactions.

### 10.3. Rounding at the Right Level

Rounding can occur per line item, per invoice, or per period total, yielding different results. Reconciliation must apply the exact rounding policy of the system producing the compared figure.

## 11. Time-Based Reconciliation and Late-Arriving Data

Distributed data does not necessarily arrive in business chronological order.

A payment may:
1. Occur at 23:59.
2. Be confirmed by the provider seconds later.
3. Have its webhook retried.
4. Arrive in a settlement file the next morning.
5. Be booked in the general ledger on the next business day.

### 11.1. Distinguish Event Time and Ingestion Time

- **Event time:** when the event actually occurred per source.
- **Ingestion time:** when the system received the data.
- **Processing time:** when the job processed the data.
- **Business date:** accounting/business date per timezone and cutoff rules.

Store these timestamps separately when needed. Never treat import time as a proxy for transaction time.

### 11.2. Cutoffs and Grace Periods

Every workflow must specify:
- Timezone defining the period.
- Cutoff timestamp.
- Grace period waiting for late-arriving data.
- When a mismatch transitions from pending to exception.
- How records arriving after period close are handled.

A transaction absent at cutoff may merely be `PENDING_SOURCE`, not yet `MISSING_PERMANENTLY`.

### 11.3. Late-Arriving Data and Backfills

When data arrives late:
- Record the actual receipt timestamp.
- Attribute to the right business period if rules require.
- Create an adjustment or run a versioned reconciliation pass.
- Preserve prior reconciliation results.
- Never silently alter already-published reports.

## 12. Standardizing Representation Without Changing Identity

Standardization helps unify data formatting, yet can corrupt data if misapplied.

### 12.1. Trimming Whitespace

For names or addresses, leading/trailing whitespace typically carries no meaning:

~~~sql
SELECT
    raw_name,
    BTRIM(raw_name) AS normalized_name
FROM staging_customers;
~~~

However, for passwords, signatures, tokens, or opaque strings, never trim automatically if contracts require preserving exact bytes/characters.

### 12.2. Casing

Currency codes and country codes can be uppercased if standards define them that way. Personal and organization names should not be blindly uppercased, as official capitalization would be lost.

~~~sql
SELECT UPPER(BTRIM(currency_code))
FROM staging_payments;
~~~

### 12.3. Unicode and Vietnamese Diacritics

Two visually identical strings can have different Unicode encodings—such as precomposed characters versus base characters plus combining marks.

When string comparison is needed:
- Choose an appropriate normalization form at the application layer.
- Use collations suited to comparison goals.
- Retain original values for display or auditing.
- Never treat two similar names as the same person solely from text comparison.

### 12.4. Leading Zeros

Postal codes, customer codes, bank accounts, area codes, and document numbers are string identifiers. Never cast them to integers merely because they consist of digits.

For example, `001245` may differ from `1245`. Converting to an integer strips leading zeros and makes exact recovery uncertain.

### 12.5. Standardizing Addresses and Phone Numbers

You can maintain canonical columns for standardized forms while keeping raw values:
- `phone_raw`
- `phone_normalized`
- `country_code`
- `normalization_rule_version`

Never prepend a country code when the country is unknown; never guess digits to fix a short number.

## 13. Detecting Duplicates and Resolving Entities

Two similar rows are not necessarily copies. Distinguish duplicate events from duplicate entities.

### 13.1. Duplicate Events

A payment webhook is delivered three times with the same event ID. This may be retries of one event. Use a source unique key to block duplicate ingestion.

~~~sql
CREATE UNIQUE INDEX uq_provider_event
ON provider_events (provider_code, provider_event_id);
~~~

If the provider supplies no stable event ID, design an idempotency key per source contract; never match purely by approximate timestamps without analysis.

### 13.2. Duplicate Entities

Two customer profiles sharing a phone number could be:
- The same person.
- Relatives sharing a number.
- A corporate switchboard number.
- A recycled phone number.
- A data entry error.

Therefore, never delete a profile simply because one field matches.

### 13.3. Exact Duplicates by Business Key

~~~sql
SELECT
    provider_code,
    provider_transaction_id,
    COUNT(*) AS copies
FROM staging_provider_payments
GROUP BY provider_code, provider_transaction_id
HAVING COUNT(*) > 1;
~~~

This query finds duplicates on the chosen key. It does not prove rows are completely identical or safe to delete.

### 13.4. Candidate Matching and Fuzzy Matching

When no shared key exists, generate candidates using:
- Normalized name.
- Email.
- Phone number.
- Birth date.
- Address.
- Secondary identifiers.

Signals vary in reliability. Matching an apartment building address does not prove two profiles belong to the same person. Fuzzy matching should produce candidates for review rather than auto-merging every match.

### 13.5. Selecting the Canonical Record (Survivorship)

Once two profiles are confirmed as the same entity, apply survivorship rules per field:
- Authoritative source for that field.
- Verified status.
- Effective timestamp.
- Completeness.
- Change history.
- Legal/business retention rules.

Never apply a blanket "most recently updated record wins" rule to every field. Newer data might be a typo or come from a less trustworthy source.

## 14. NULL, Missing, Empty, and Not Applicable Values

Reconciliation frequently encounters absent data. Understand the distinct states:

| State | Example | Possible Meaning |
|---|---|---|
| SQL NULL | phone IS NULL | Unknown, absent, or not applicable per contract |
| Missing | API omits key | No update or source did not supply |
| Empty string | phone = empty string | Empty string present, possibly invalid or valid |
| Unknown code | region_code = unknown code | Value present yet outside catalog |
| Not applicable | Customer type has no tax ID | Field does not apply |
| Redacted | Value masked per policy | Data exists yet cannot be displayed |

Do not collapse all these states into NULL. If distinguishing unknown from not applicable is necessary, add a status/reason or model them explicitly.

### 14.1. Never Impute Missing Values with the Most Common Value

Filling in the most frequent province, current date, or zero to "complete" data creates artificial completeness while destroying accuracy. Enrich only from verified sources or approved business rules.

### 14.2. Use Defaults Only When Semantically Accurate

Defaulting `FALSE` for a marketing opt-in flag can legitimately represent default opt-out. Defaulting `CURRENT_TIMESTAMP` makes sense for record creation time. Yet never use defaults to hide missing mandatory fields omitted by a source.

## 15. Staging, Canonical Data, and Quarantine

A safe architecture typically separates three layers:

1. **Raw/staging:** stores received data near verbatim, along with source, batch, and receipt time.
2. **Canonical/curated:** validated, standardized data mapped into a unified model.
3. **Quarantine:** records not yet eligible or requiring review.

~~~mermaid
flowchart TD
    A[Source systems / files / APIs] --> B[Raw landing / staging]
    B --> C[Profiling and validation]
    C -->|Valid and understood| D[Canonical data]
    C -->|Invalid or ambiguous| E[Quarantine]
    D --> F[Reconciliation]
    E --> G[Review and evidence]
    G -->|Approved correction| D
    F --> H[Reconciliation result and audit]
~~~

### 15.1. Retain Raw Data

The raw layer should keep:
- Source system.
- Source record ID.
- Batch/file ID.
- Payload or original fields per policy.
- Ingestion timestamp.
- Source schema/version.
- Checksum if applicable.

Keeping raw data enables re-running workflows under updated rules and explaining why canonical values differ from source values.

### 15.2. Quarantine Is Not a Trash Bin

Quarantine is a managed holding area with statuses and owners. Each record needs:
- Reason code.
- Detection timestamp.
- Batch/run ID.
- Review status.
- Assigned handler.
- Evidence.
- Decision to retain, fix, reject, or request source resend.

Do not purge quarantine records on a short schedule if they remain evidence for an unresolved issue; apply suitable retention policies.

### 15.3. Canonical Does Not Have to Overwrite Raw

Keep both raw and normalized values whenever standardization can alter interpretation. For instance, display name and search-normalized name can live in two separate columns.

## 16. Controlled Data Correction

Every data edit must answer:
- Which value was wrong?
- What evidence confirms the right value?
- Who or what logic decided?
- Which rule applied?
- Which downstream reports or systems are affected?
- Can the prior value be restored?

### 16.1. Do Not Edit Source Systems Without Authority

If an error stems from a source system, fix it at the source to prevent recurrence. A data warehouse should not silently mutate data and make source-to-target discrepancies unexplainable.

### 16.2. Record Before/After and Reason

Illustrative audit table:

~~~sql
CREATE TABLE data_correction_audit (
    correction_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    entity_type TEXT NOT NULL,
    entity_key TEXT NOT NULL,
    field_name TEXT NOT NULL,
    old_value JSONB,
    new_value JSONB,
    reason_code TEXT NOT NULL,
    evidence_ref TEXT,
    changed_by TEXT NOT NULL,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    rule_version TEXT
);
~~~

Not every system needs JSONB for all fields; dedicated audit tables or event logs can be used. Control sensitive data inside before/after payloads.

### 16.3. Correction Differs from Deletion

When a record is confirmed as a duplicate, you can:
- Mark it superseded/merged.
- Link the duplicate to the canonical record.
- Preserve history and provenance.
- Exclude the old record from business queries.

Physically delete only when retention, legal, and dependency policies permit. For ledgers or audit events, reversal/adjustment entries are normally required instead of deleting old entries.

## 17. Idempotency and Safe Reruns

An ETL/reconciliation job may retry due to timeouts or worker restarts. If a rerun applies corrections twice or double-adds amounts, data becomes corrupted.

**Idempotency** means applying the same request or batch multiple times causes no unintended additional business side effects.

### 17.1. Idempotency Keys

Use stable identifiers for:
- Source events.
- Import batches.
- Reconciliation runs.
- Correction requests.

Example:

~~~sql
CREATE TABLE imported_batches (
    source_code TEXT NOT NULL,
    batch_id TEXT NOT NULL,
    file_checksum TEXT NOT NULL,
    imported_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (source_code, batch_id)
);
~~~

When receiving a batch with the same ID, compare checksums:
- Same ID and same checksum: treat as a retry of identical content.
- Same ID yet different checksum: raise a conflict; never overwrite silently.
- New ID yet identical content: apply source rules to tell a new batch from a resend.

### 17.2. Upserts Must Be Conditional

`INSERT ... ON CONFLICT DO UPDATE` is useful, yet not a license to overwrite every column. Update only fields where the source is authoritative and the incoming version is newer per clear rules.

Never allow an older replayed file to overwrite a newer order status.

### 17.3. Corrections Need Their Own Idempotency

Each correction should carry a `correction_request_id` or unique key over entity, field, rule, and version. Re-running the same correction must never generate duplicate adjustments.

## 18. Transactions, Locks, and Consistency During Cleaning

A cleaning batch may update multiple related rows. Avoid half-completed states.

### 18.1. Use Transactions for Logical Units of Work

~~~sql
BEGIN;

-- Verify and record the approved correction.
-- Update the canonical record conditioned on its current state still matching.
-- Write the audit record in the same transaction.

COMMIT;
~~~

If any step fails, ROLLBACK so data is never partially updated.

### 18.2. Guarded Updates

Never update solely by ID without verifying current state:

~~~sql
UPDATE orders
SET reconciliation_status = 'MATCHED',
    reconciled_at = CURRENT_TIMESTAMP
WHERE order_id = 1001
  AND reconciliation_status = 'PENDING';
~~~

The application must check affected row counts. If 0, the status may have changed, the record may not exist, or preconditions may no longer hold. Re-read and classify rather than blindly retrying.

### 18.3. Concurrent Workers

If two workers process the same batch or entity:
- Use unique constraints to guard idempotency keys.
- Use row locks or appropriate work-claiming mechanisms.
- Handle deadlocks with bounded retries.
- Never hold transactions open while waiting for human review.
- Use optimistic versioning when concurrent modification detection is needed.

### 18.4. Never Turn One Transaction into an Unbounded Batch

Huge transactions hold locks long, bloat WAL and tables, and degrade applications. Chunk by partitions, key ranges, or batch IDs, with progress checkpoints and resumability.

## 19. Reconciliation Runs, Statuses, and History

Reconciliation should be an identifiable, versioned process rather than an ad-hoc query.

Example runs table:

~~~sql
CREATE TABLE reconciliation_runs (
    run_id UUID PRIMARY KEY,
    source_a TEXT NOT NULL,
    source_b TEXT NOT NULL,
    business_period DATE NOT NULL,
    rule_version TEXT NOT NULL,
    started_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ,
    run_status TEXT NOT NULL,
    matched_count BIGINT,
    exception_count BIGINT,
    notes TEXT
);
~~~

Each result should reference `run_id` and record:
- Matching key.
- Result code.
- Values from source A/B.
- Discrepancy if any.
- Rule version.
- Evaluation timestamp.
- Follow-up handling status.

### 19.1. Do Not Overwrite Old Run Results

If rules change, re-run under a new `rule_version`. Retain prior results to explain why identical data was classified differently across runs.

### 19.2. Exception Lifecycle

An exception may progress through:
OPEN → INVESTIGATING → WAITING_SOURCE → APPROVED_CORRECTION → RESOLVED

Exact state names depend on the organization. What matters is clear state semantics and controlled transitions.

Never auto-close an exception simply because the next run stopped seeing it; source data might have been filtered out or the reconciliation window might have shifted.

## 20. Protecting Sensitive Data During Cleaning

Poor-quality data sometimes contains personal info, account numbers, or payment details. Profiling and quarantine must respect access controls.

Principles:
- Display only needed columns to reviewers.
- Mask/tokenize sensitive data whenever possible.
- Never log full personal payloads into error logs.
- Restrict access to raw/quarantine zones.
- Encrypt data at rest and in transit per policy.
- Audit access and exports.
- Apply retention and deletion per legal/business requirements.

Never use a CSV dump containing all customer data as a default debugging tool. Create minimal, masked samples.

## 21. Measuring Reconciliation and Cleaning Effectiveness

Do not measure success solely by rows fixed or reduced exception counts. Exceptions can drop artificially by ignoring data, wrong rounding, or bad entity merges.

Useful metrics:

| Metric | Interpretation |
|---|---|
| Match rate | Percentage of records matching under published rules |
| Exception rate | Percentage of records requiring investigation |
| Duplicate candidate rate | Percentage of records suspected as duplicates |
| Confirmed duplicate rate | Percentage of verified duplicates |
| Quarantine aging | Time records sit in quarantine |
| Late arrival rate | Percentage of data arriving past cutoff |
| Correction rate | Percentage of records requiring correction |
| Reopen rate | Percentage of closed exceptions that reopen |
| False merge rate | Percentage of wrongly merged entities |
| Data loss indicator | Count of records/values no longer traceable |

Always preserve denominators, measurement periods, and metric definitions. A 99% match rate is poor if the remaining 1% holds all high-value transactions or sensitive records.

## 22. End-to-End Workflow Example for a Payment Batch

Suppose a daily settlement file arrives from a provider.

### Step 1: Raw Ingestion

- Save file/payload by batch ID.
- Compute checksum.
- Record source code, receipt timestamp, schema version.
- Never modify raw contents.

### Step 2: Batch Checks

- Valid file format?
- Required headers/columns present?
- Correct data period?
- Duplicate checksum or batch ID?
- Row count and control totals available?

### Step 3: Load Staging

Load every row into staging, preserving raw values and source line numbers. Log parse errors per row rather than losing visibility over the entire file.

### Step 4: Profiling and Validation

- Missing provider transaction ID?
- Out-of-catalog currency?
- Parseable timestamp?
- Valid amount scale?
- Status in valid set?
- Duplicate source keys?

### Step 5: Classification

- Valid: proceed to reconciliation.
- Pending/late: wait within grace period.
- Invalid: quarantine.
- Duplicate candidate: check event ID and checksum.
- Conflict: route to review per source authority.

### Step 6: Reconciliation

- Match provider keys against internal payments.
- Compare amount/currency per definitions.
- Compare statuses and timestamps.
- Compare control totals by currency/period.
- Create exceptions for unmatched items or mismatches.

### Step 7: Approved Correction

- Save evidence and reason.
- Create correction request with idempotency key.
- Update canonical record using guarded conditions.
- Write audit in the same transaction.
- Never delete raw records.

### Step 8: Close Run and Report

- Record matched/exception/quarantine counts.
- Record rule version and cutoff timestamp.
- Preserve run results.
- Export exception lists to assigned owners.
- Monitor late arrivals and aging exceptions.

## 23. Common Mistakes

**"Equal totals mean the data matches."** No. Missing transactions and extra transactions can cancel out. Reconcile both control totals and individual keys.

**"Any record missing from the other source is an error."** No. It may be late-arriving data, a different period, a different scope, or an unemitted event.

**"Duplicate rows mean one can just be deleted."** No. Distinguish retry events, duplicate entities, and legitimate identical transactions.

**"The newest record is always right."** No. Authority and effective time matter more than simple update timestamps.

**"String normalization is harmless."** No. Trimming, uppercasing, Unicode normalization, or stripping leading zeros can alter codes/identifiers.

**"Fill missing data with the most frequent value."** No. That creates fake accuracy. Enrich only from approved sources or rules.

**"All NULLs mean the same thing."** No. Unknown, not applicable, redacted, missing, and empty may need differentiation.

**"Small amount differences can be ignored."** Only when tolerances are defined by currency, formula, and rounding rules. Never invent arbitrary global thresholds.

**"Edit raw data directly so reports look cleaner."** No. Keep raw intact and create traceable canonical/correction layers.

**"Re-running a batch yields identical results so idempotency isn't needed."** Retries can create duplicates or re-apply adjustments. Use keys and processing state.

**"A successful UPDATE means the fix worked."** No. Check affected row counts, preconditions, audits, and post-update outcomes.

**"Deleting duplicates is enough; no history is needed."** No. Keep links between original records, canonical records, evidence, and merge decisions.

**"Quarantine is a place to dump broken rows."** No. It needs owners, reasons, lifecycles, retention, and resolution workflows.

**"Bigger transactions are safer."** No. Huge transactions hold locks and hurt systems; use small batches, checkpoints, and resumability.

**"Lowering the exception rate is always an improvement."** Not if false matches, false merges, or data loss increase. Track accuracy, false merges, and auditability together.

## 24. Practice Exercises

### Exercise 1. Bidirectional Reconciliation

Source A has 1,000 payments; source B has 998 payments. Can we conclude B is missing exactly two transactions?

*Answer:* Not yet. B could have extra records, one source could have duplicates, or periods/scopes could differ. Match keys in both directions and check for duplicates.

### Exercise 2. Matching Totals

Two systems show equal total revenue, yet one transaction of 100,000 is missing and another is over by 100,000. Which check detects this?

*Answer:* Row-level reconciliation by business key; control totals alone cannot detect offsetting errors.

### Exercise 3. Multiple Payments on One Order

An order has one authorization, two captures, and one refund. Why can joining `orders` directly to payment events and summing `order.amount` be wrong?

*Answer:* The one-to-many relationship multiplies order rows. Pre-aggregate payment events by event type and currency before comparing.

### Exercise 4. Codes with Leading Zeros

Customer code `001245` was cast to integer `1245`. Can the original code be recovered with certainty?

*Answer:* No, leading zeros are lost and multiple original representations could produce that integer. Store identifiers as strings per contract.

### Exercise 5. Customers Sharing a Phone Number

Two profiles share the same phone number. Should they be automatically merged?

*Answer:* No. Numbers can be shared or recycled. Multiple signals, authority rules, and risk-appropriate review are required.

### Exercise 6. Late-Arriving Data

A payment confirmation webhook arrives 10 minutes past cutoff. Should the transaction immediately be marked missing permanently at cutoff?

*Answer:* Not if SLAs/grace periods allow late arrivals. Classify as pending/late, wait per rules, and only then escalate to an exception.

### Exercise 7. Name Normalization

Should all customer names be uppercased for standardization?

*Answer:* Not by default. Maintain a separate normalized search key; preserve the original display name and official capitalization.

### Exercise 8. NULL vs. Missing

One PATCH omits `address`, while another sends `address = null`. Should both requests produce the same UPDATE?

*Answer:* Not necessarily. Omitted usually leaves existing data untouched; explicit null may request clearing per API contract.

### Exercise 9. Quarantine

A row lacks a currency code. Should it default to VND because 95% of source data is VND?

*Answer:* No. Frequency is not proof for a specific row. Quarantine or enrich from a trusted source.

### Exercise 10. Tolerance

A payment differs from order amount by 500 units. Is it acceptable if a general tolerance is 1,000?

*Answer:* Only if rules are approved for that currency, fee, rounding, and transaction type. Never use unjustified blanket thresholds.

### Exercise 11. Batch Retries

A batch processes twice due to a worker timeout. What mechanism prevents double writes?

*Answer:* Batch ID/idempotency keys, unique constraints, and processing state; matching ID/checksum must be recognized as a retry rather than a new load.

### Exercise 12. Correction Audit

A staff member edits `amount` while saving only the new value. What information is missing?

*Answer:* Old value, reason code, evidence, actor, timestamp, source, rule version, and correction request ID.

### Exercise 13. Source of Truth

CRM updates a customer's address today, yet a contract signed last month must keep the address effective on the signing date. Which source and timestamp should be used?

*Answer:* Retain the snapshot/value effective at contract signing; CRM's current address does not retroactively replace historical records.

### Exercise 14. Deduplication

Two events have identical payloads yet different event IDs. Can we be sure they are duplicates?

*Answer:* No. They could be two valid events with identical contents. Understand event ID semantics and source behavior.

### Exercise 15. Guarded Update

An UPDATE conditioned on `status = PENDING` affects 0 rows. What should you do?

*Answer:* Read the current state and classify as conflict, no-op, or already processed; do not blindly repeat the update.

### Exercise 16. Data Quality Metrics

Match rate rises from 96% to 99%, yet false merges increase. Can we conclude quality improved?

*Answer:* No. Higher match rate may stem from overly loose matching. Track false merges, accuracy, exception reopens, and auditability.

### Exercise 17. Raw vs. Canonical

A source sends names with leading/trailing spaces. Should the raw value be edited in place?

*Answer:* No. Keep the raw value; store a separate normalized value with rule version and traceability.

### Exercise 18. Periodic Reconciliation

A transaction occurs at 23:59 Vietnam time yet appears in the next day's UTC provider settlement. Why do daily reports diverge?

*Answer:* Both sides use different timezones/cutoffs. Define business date, event time, settlement date, and period timezone clearly.

### Exercise 19. Duplicate Ledger Entry

An accounting entry was posted by mistake. Should the old ledger row be DELETEd?

*Answer:* Usually a reversal/adjustment linked to the original entry is needed to preserve the audit trail, per accounting and system rules.

### Exercise 20. Workflow Design

Outline steps to process a provider file containing valid rows, duplicate rows, rows missing keys, and amount mismatches.

*Suggested answer:* Save raw and batch metadata; validate/profile; detect duplicates by source key; quarantine rows missing keys; reconcile valid rows by key, currency, amount, and status; raise exceptions for mismatches; apply corrections only with evidence/approval; write audits and run idempotently.

## 25. Reconciliation and Cleaning Operations Checklist

- [ ] Defined sources, scopes, periods, and field-level authority.
- [ ] Matching keys have clear uniqueness scope.
- [ ] Separated event time, ingestion time, processing time, and business date.
- [ ] Profiled data before modifying anything.
- [ ] Included both control totals and row-level matching.
- [ ] JOINs use proper cardinality; no one-to-many row multiplication.
- [ ] Amounts compared under identical currency, scale, and rounding rules.
- [ ] Late-arriving data has cutoffs/grace periods.
- [ ] Discrepancies classified with reason codes.
- [ ] Raw data retained per retention policy.
- [ ] Canonical values trace back to source and rule version.
- [ ] Standardization does not alter identifiers or original display values.
- [ ] Duplicate candidates verified before merging.
- [ ] Missing, NULL, empty, and not applicable distinguished.
- [ ] Records lacking sufficient evidence quarantined.
- [ ] Corrections include before/after, reason, evidence, and accountable actor.
- [ ] Idempotency keys and unique constraints prevent duplicate processing.
- [ ] Updates are conditional and check affected row counts.
- [ ] Transactions and batch sizes match system load.
- [ ] Reconciliation runs store period, cutoff, rule version, and outcomes.
- [ ] Track false merges, reopens, late arrivals, and data loss indicators.
- [ ] Sensitive data masked with restricted access.
- [ ] Workflow exists to review and resolve open exceptions.

## 26. Key Takeaways

- **Reconciliation** compares data across sources or business stages; **cleaning** detects and handles quality issues using explainable rules.
- Define **source of truth by field, scope, and point in time**; no single source is right for every attribute.
- Reconciliation requires both **control totals** and **row-level matching**. Matching totals do not prove individual transactions agree.
- Choose **business keys** with clear scope; never strip leading zeros or mutate identifiers during standardization.
- Distinguish **late data, pending, mismatch, duplicate, and invalid** before acting.
- Profiling and validation must precede UPDATEs; maintain baselines to measure quality shifts.
- Standardization only changes formatting when safe; retain raw values, canonical values, and rule versions for traceability.
- **Duplicate candidates are not confirmed duplicates**; never merge people or delete events based on a single matching field.
- **NULL, missing, empty, not applicable, and redacted** carry distinct meanings; never guess missing values.
- Use staging, canonical, and quarantine layers to separate raw data, verified data, and data needing review.
- Corrections need evidence, reasons, before/after values, and audit trails; ledgers usually use reversals/adjustments rather than deleting history.
- Workflows need **idempotency, transactions, guarded updates, and unique constraints** for safe reruns.
- Track match rate alongside false merges, exception aging, late arrivals, and data loss indicators.

Effective data reconciliation and cleaning do not force every source into one uniform outcome. They clarify what each source reports, which differences are valid, which discrepancies require action, and what evidence supports every edit. When raw data, rules, history, and accountability are preserved, canonical data can be trusted for operations and decision-making.
