# Defining What Must Be Unique and Its Scope of Application

**Chapter:** Uniqueness  
**Module:** `DATA_QUALITY`

A payment transaction is delivered through a message broker three times because the consumer acknowledges slowly. Three **receipts** really happened, but in business terms there is only **one logical transaction**; treating every raw row with a duplicate `event_id` as three erroneous transactions may cause the system to erase retry audit trails. Conversely, if the same `event_id` appears with **two different amounts**, arbitrarily picking the last row can conceal a serious error.

To evaluate **uniqueness**, the first question is not "how many duplicate rows are there?" but rather: **which entity must appear once, within what scope, at what point in time, and by which identity-determining key?** An order code may be unique within a tenant but not across the entire platform. An order may have multiple historical versions yet must have only one current record. An event may be redelivered multiple times yet must not trigger duplicate payment processing.

In the `DATA_QUALITY` module, uniqueness evaluation sits alongside **completeness, validity, accuracy, consistency, and timeliness**. This lesson moves from defining grain and business keys, choosing rule scope, data profiling, and SQL/Java to handling erroneous records and pipeline monitoring.

## Learning Objectives

After completing this lesson, learners can:

1. Distinguish **physical records, logical business entities, data versions, and current records**.
2. Identify an appropriate **identifying key** and uniqueness scope: system-wide, tenant, source, order, time, status, or version.
3. Distinguish **identical retries**, **content conflicts on the same key**, **two real entities with identical attributes**, and **near duplicates requiring verification**.
4. Design numerators, denominators, and uniqueness metrics without hiding missing-key errors or calculating duplication at the wrong grain.
5. Write PostgreSQL SQL to check duplicate keys, preserve version information, and apply appropriate `UNIQUE`/partial unique constraints.
6. Write Java for a classifier of new events, safe replays, and identity conflicts; understand the limits of in-process memory.
7. Choose quarantine, reconciliation, idempotent reload, and source/context-based monitoring actions.

## 1. "One Thing" at Which Level? Start with Grain

**Grain** is the level of detail that **one row** of a dataset represents. Checking uniqueness requires clearly defining what one row corresponds to.

| Dataset | One Row Represents | Uniqueness Expectation | Is a Duplicate-Looking Row Always Wrong? |
| --- | --- | --- | --- |
| `raw_event_ingest` | One **physical message receipt**. | `ingest_id` unique; `event_id` **may repeat due to retries**. | No: redelivery of the same event can be valid at the transport layer. |
| `canonical_payment_events` | One **logical payment event**. | One row per business event key. | May be an error if the key duplicates, especially when payloads conflict. |
| `orders_current` | One **current order**. | One row per `(tenant_id, order_id)`. | Two rows with the same current key is a violation. |
| `orders_history` | One **version of an order**. | One row per `(tenant_id, order_id, version)`. | Multiple versions for the same order is **by design**. |
| `order_lines` | One **line item of an order**. | `(tenant_id, order_id, line_no)`. | An order having multiple line items is normal. |
| `customer_contacts` | One **contact method linked to a customer**. | Depends on the contract, e.g., `(customer_id, contact_type, normalized_value)`. | Two customers may share an email/phone; do not auto-merge customers. |

### Example: Same Order Key, Multiple Meanings

~~~text
orders_history
tenant_id | order_id | version | status
A         | O-1001   | 1       | CREATED
A         | O-1001   | 2       | CONFIRMED
A         | O-1001   | 3       | PAID

orders_current
tenant_id | order_id | status
A         | O-1001   | PAID
~~~

Three rows in `orders_history` **do not violate uniqueness** if the key is `(tenant_id, order_id, version)`; they describe three points in time of one order. Conversely, if `orders_current` has **two** rows for A/O-1001, investigation is required because the expectation in the current table is **one current state**.

**Never use `SELECT DISTINCT *` to "fix" a dataset whose grain is not yet understood.** Two rows identical across all fields may be two receipts that must be kept for traceability; two rows differing only in timestamp may be the same retry event; two rows with the same customer name may be two different people.

## 2. Uniqueness Scope: Global, Grouped, and Temporal

A key has no inherent uniqueness outside the **identity space** guaranteed by the key-issuing source.

### 2.1. Global or by Tenant/Source?

| Rule | Example Key | When Appropriate |
| --- | --- | --- |
| **System-wide unique** | `global_transaction_uuid` | Only when the ID-issuing service **guarantees no repeats across all tenants/sources**. |
| **Unique per tenant** | `(tenant_id, order_id)` | Each tenant has its own order counter; IDs may repeat between tenant A and B. |
| **Unique per tenant and source** | `(tenant_id, source_system, event_id)` | Each connector/producer issues its own event IDs; an event ID may appear in another source. |
| **Unique within an order** | `(tenant_id, order_id, line_no)` | `line_no=1` is reused across every order. |
| **Unique per version** | `(tenant_id, order_id, version)` | The same order has multiple valid historical states. |
| **Only one active record** | `(tenant_id, order_id)` where `is_current=true` | Multiple historical rows, yet only one current row is allowed. |

**Do not blindly add `source_system` to every key.** If the same **logical order** is synced across OMS and ERP, adding `source_system` can cause the same order to be treated as two valid entities in the canonical table. Source belongs in the key only when the **identity contract** confirms IDs are issued independently per source.

### 2.2. Time Scope

A promotion code `PROMO10` may be **reused in another campaign** if the contract allows it. A current order, however, must not "forget" its uniqueness simply because the validation step partitions data by ingestion month.

Three distinct options:

1. **Lifecycle-wide unique:** a logical key must not be reissued after the entity ends; check across the full appropriate time span.
2. **Unique within a defined set/version:** for example, a SKU is unique within a warehouse at a **closing-date snapshot**.
3. **No overlapping effective intervals:** an entity may have multiple versions over time, but **two versions must not be simultaneously effective at the same point in time**.

Choosing a "per-day" scope merely because data is partitioned by day does **not** mean the business contract allows duplicate keys across two days. If a table is partitioned by `ingested_at`, an event redelivered the next day can escape a same-day-only duplicate check query.

### 2.3. Rule Applicability Conditions

For example, a customer contacts table specifies **only one active default contact** per `(tenant_id, customer_id, contact_type)`. Non-default or expired contacts are not subject to **that specific rule**, though they remain subject to other ID/data checks.

| Data Row | Subject to the "One Active Default Contact" Rule? |
| --- | --- |
| `is_active=true, is_primary=true` | **Yes**: must be unique by customer + contact type key. |
| `is_active=true, is_primary=false` | **Not applicable** to this rule; multiple rows may exist. |
| `is_active=false` | **Not applicable** to the current rule; history is preserved. |
| `is_active=NULL` or missing `contact_type` | **UNKNOWN_CONTEXT**; do not exclude from the denominator and declare a pass. |

**Not applicable** differs from **exempted/waived**. If two active primary contacts are an error temporarily permitted by an authorized owner, that is a violation with a **waiver**, not a true PASS for uniqueness.

## 3. Technical Keys, Business Keys, and Identifying Data

### 3.1. Technical Keys Do Not Replace Business Keys

Suppose:

~~~text
ingest_id | tenant_id | payment_id | amount_vnd
10001     | A         | PAY-07     | 500000
10002     | A         | PAY-07     | 500000
10003     | A         | PAY-07     | 750000
~~~

`ingest_id` is always distinct, so a unique constraint on `ingest_id` **passes**. However, by `(tenant_id, payment_id)` there are **three occurrences**. The first two rows may be retries, while the third has the same ID but a different amount: an **identity/payload conflict** requiring investigation.

A **surrogate key** like `id BIGSERIAL` is useful for storage and traceability, but it does not by itself ensure **a business entity exists only once**. Both the **physical key** and the **business/event key** should be explicitly recorded in the validation contract.

### 3.2. Identical Attributes Do Not Prove the Same Entity

- Two people with the same name and date of birth **are not necessarily the same person**.
- Two accounts sharing an email may be valid business behavior (family account, shared address) or a contract violation—this must be verified.
- Two orders with the same `amount`, `customer_id`, and close `created_at` can still be two real transactions.
- Two rows with identical payloads but **different event IDs** may be two distinct meaningful events or the result of a producer generating new IDs on retry. Source behavior and idempotency mechanisms must be verified.

Do not turn "equal email" or "same amount within 5 minutes" into an **automatic customer delete/merge** command without an identity resolution policy and business evidence.

### 3.3. Key Normalization and NULL Handling

| Issue | Risk | Handling Approach |
| --- | --- | --- |
| `NULL` or empty string in a key component | Unknown identity; hard to conclude whether rows duplicate. | Tag **INVALID_KEY / UNKNOWN_IDENTITY** before computing uniqueness of valid keys. |
| Leading/trailing whitespace | `'O-1001'` and `' O-1001'` differ as raw strings. | Trim only if the contract permits; store raw + normalized. |
| Case sensitivity | `abc` and `ABC` may be the same code or two different codes. | Determine case-sensitive/case-insensitive per source; do not blindly `LOWER` payment codes. |
| Unicode | Composed and decomposed characters may look identical. | Lock down Unicode normalization if needed; check collisions after normalization. |
| Source-generated IDs | `event_id=7` repeats across multiple sources. | Include namespace/producer in the key when the source guarantees uniqueness that way. |
| Reused keys | Old ID reissued to a new event. | Verify lifecycle and namespace; do not "count DISTINCT" to mask violations. |

In SQL, `COUNT(DISTINCT event_id)` **ignores NULL**. In addition, PostgreSQL's default `UNIQUE` constraint permits multiple `NULL` values under the semantics **NULLs are distinct**. Therefore, reliable identification requires **key completeness checks** and `NOT NULL` constraints when the contract demands them. PostgreSQL 15+ also offers `UNIQUE NULLS NOT DISTINCT`, but that is a specific constraint option and **does not replace** the requirement that mandatory identifying fields be present.

## 4. Distinguishing Redelivered Copies from Invalid Business Duplicates

In CDC, Kafka, queue, or webhook systems, repeated receipts can occur under **at-least-once** delivery. Therefore, two evaluation layers are needed:

1. **Raw/transport layer:** record every receipt with `ingest_id` and metadata; measure `replay_rate`, redelivery counts, and missing event ID errors.
2. **Canonical/consumption layer:** each business event has only one **confirmed representative**, producing no duplicate side effects.

### 4.1. Four Cases When Encountering the Same Business Key

| Situation | Interpretation | Action |
| --- | --- | --- |
| Key never seen before, valid payload | **New logical event**. | Insert into canonical store within a transaction having a unique constraint. |
| Key already seen, **identical** canonical payload | **Idempotent replay** acceptable in raw. | Record retry count; do not duplicate business state/charge money again. |
| Key already seen, **different** canonical payload | **PAYLOAD_CONFLICT** or contract allows revisioned updates (must be confirmed). | Quarantine, investigate source; do not arbitrarily apply `last arrival wins`. |
| Missing key or unidentifiable namespace | **INVALID_KEY/UNKNOWN_CONTEXT**. | Check key completeness/validity; do not merge all NULLs into one entity. |

An `event_id` may represent **an immutable message** or **an entity changing across versions**. If the event is immutable, the same ID with a different payload is an error. If it is an upsert record, the key must include **version/revision** and ordering rules; the same single policy must not be used for both types.

### 4.2. Why "Exact Match" Still Requires Evidence

A raw JSON string may have a different key order yet the same meaning. Conversely, two payloads with the same hash-generated fingerprint still carry a theoretical risk of collision. When using `payload_digest`:

- Lock down how the **canonical payload** is constructed (which transport metadata is stripped, field ordering, numeric types, timestamps, Unicode, default fields).
- Record `canonicalization_version` and a digest algorithm with an appropriate risk profile.
- If digests match, it may be used as a replay signal per policy; for critical workflows, compare actual canonical payloads or store references for investigation.
- If digests **differ** for the same key, do not silently pick one row.

In the SQL examples below, **validated canonical JSONB** is used to group payload values, avoiding mistaking hash equality for absolute proof. Sensitive data should be stored with access controls and **not** exposed as raw payloads on dashboards.

## 5. End-to-End Example: Receipts vs. Logical Events

Suppose a window contains **10,000 physical receipts**:

- **300 receipts** lack the complete key `(tenant_id, source_system, event_id)`.
- **9,700 receipts** have valid keys.
- The valid-key receipts represent **9,400 distinct logical event keys**.
- Among the **9,400 key groups**, **9,150 groups were received only once** and **250 groups were received multiple times**.
- The total row count across the 250 multi-receipt groups is **550**, so the number of excess receipts beyond one representative per group is **550 − 250 = 300**.
- Among the 250 multi-receipt groups, after reliable canonical content comparison, **220 groups are purely identical redeliveries** and **30 groups have at least two different payloads**.

| Metric | Value | Interpretation |
| --- | ---: | --- |
| Total physical receipts | 10,000 | Not the number of business events. |
| Receipts missing key | 300 | Logical identity cannot yet be determined. |
| Keyed receipts | 9,700 | Can be grouped properly by key. |
| Distinct logical keys | 9,400 | Set of identified key groups. |
| Single-receipt groups | 9,150 | No replay observed in the window. |
| Multi-receipt groups | 250 | Payload inspection needed to classify. |
| Excess raw rows beyond distinct keys | 300 | Reflects redelivery volume, not 300 business errors. |
| Identical-content replay groups | 220 | Can be handled idempotently without creating new transactions. |
| Conflicting-payload groups | 30 | Require quarantine/source reconciliation. |

**Rate of conflicting-payload groups among valid key groups**:

\[
\operatorname{ConflictGroupRate}
=\frac{30}{9\,400}\times100\%
\approx0.319\%.
\]

**Rate of groups with non-conflicting identity and content within the identified set** (assuming all payloads are readable):

\[
\frac{9\,150+220}{9\,400}\times100\%
=\frac{9\,370}{9\,400}\times100\%
\approx99.68\%.
\]

**Missing-key receipt rate**:

\[
\frac{300}{10\,000}\times100\%=3.00\%.
\]

Do not take `9,400/10,000 = 94%` and call it the "business uniqueness rate": the denominator includes **300 missing-key rows** and **valid retries**. Also do not call 99.68% **"all source events received"**: determining completeness requires a list/manifest of **expected** events, including events that never arrived.

### Window and Grouping Scope Issues

If event IDs can be redelivered after 24 hours, a 15-minute ingestion window **is insufficient** to claim an event has never appeared before. Lifecycle-wide idempotency control requires querying a **durable store of processed keys** across the entire identity scope, rather than grouping only within the current batch.

In `DATA_QUALITY`, measuring uniqueness **per batch** is useful for profiling and alerting; enforcing uniqueness **in production** additionally requires storage mechanisms, transactions, and appropriate retention policies.

## 6. PostgreSQL SQL: Profiling Logical Event Keys

Suppose the raw table is created with the following structure:

~~~text
raw_event_ingest(
    ingest_id BIGINT PRIMARY KEY,
    tenant_id TEXT,
    source_system TEXT,
    event_id TEXT,
    event_type TEXT,
    canonical_payload JSONB,
    canonicalization_version TEXT,
    event_at TIMESTAMPTZ,
    ingested_at TIMESTAMPTZ NOT NULL
)
~~~

**Assumptions used in this lesson:** each `ingest_id` is one receipt. The `canonical_payload` column is produced by a well-contracted normalization pipeline; to prove a replay is **identical**, the normalization versions of receipts sharing the same key must be compatible. The queries check the `ingested_at` window **[2026-11-01 00:00, 2026-11-02 00:00), UTC+07**. Results speak only for that window and do not prove uniqueness across all time.

### 6.1. Finding Duplicate Key Groups and Classifying by Payload

~~~sql
WITH scoped AS (
    SELECT
        ingest_id, tenant_id, source_system, event_id,
        canonical_payload, canonicalization_version,
        ingested_at
    FROM raw_event_ingest
    WHERE ingested_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND ingested_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
),
valid_keys AS (
    SELECT *
    FROM scoped
    WHERE tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
      AND source_system IS NOT NULL AND BTRIM(source_system) <> ''
      AND event_id IS NOT NULL AND BTRIM(event_id) <> ''
),
per_key AS (
    SELECT
        tenant_id, source_system, event_id,
        COUNT(*) AS physical_receipts,
        COUNT(DISTINCT canonical_payload) AS payload_variants,
        COUNT(DISTINCT canonicalization_version)
            AS canonicalization_versions,
        COUNT(*) FILTER (
            WHERE canonical_payload IS NULL
               OR canonicalization_version IS NULL
        ) AS incomplete_payload_rows,
        MIN(ingested_at) AS first_ingested_at,
        MAX(ingested_at) AS last_ingested_at
    FROM valid_keys
    GROUP BY tenant_id, source_system, event_id
),
classified AS (
    SELECT *,
        CASE
            WHEN incomplete_payload_rows > 0
              OR canonicalization_versions <> 1
                THEN 'UNVERIFIABLE_PAYLOAD'
            WHEN physical_receipts = 1
                THEN 'SINGLE_RECEIPT'
            WHEN payload_variants = 1
                THEN 'IDENTICAL_REPLAY'
            ELSE 'PAYLOAD_CONFLICT'
        END AS duplication_state
    FROM per_key
)
SELECT
    tenant_id, source_system, event_id,
    physical_receipts,
    physical_receipts - 1 AS extra_receipts_in_window,
    payload_variants,
    duplication_state,
    first_ingested_at,
    last_ingested_at
FROM classified
WHERE physical_receipts > 1
   OR duplication_state = 'UNVERIFIABLE_PAYLOAD'
ORDER BY physical_receipts DESC, tenant_id, source_system, event_id;
~~~

**Why not lump every `COUNT(*) > 1` group into a business error?**

- `IDENTICAL_REPLAY` indicates **multiple receipts of the same logical event according to compared canonical data**. It is needed to measure retry traffic and verify **idempotent processing**, but does not inherently create multiple transactions.
- `PAYLOAD_CONFLICT` indicates **the same key with different content**, requiring verification of whether the event ID is immutable and which scope the variants belong to.
- `UNVERIFIABLE_PAYLOAD` means **missing payload or inconsistent normalization version**, providing insufficient grounds to call it a safe replay.
- `COUNT(DISTINCT canonical_payload)` in PostgreSQL excludes `NULL`; therefore the query **counts missing payloads separately**, avoiding the conclusion that all records match merely because only one non-NULL payload exists.
- `canonicalization_versions <> 1` detects receipts with the same key that were compared under different normalization rules. A differing version does not necessarily mean a bad payload; controlled re-normalization/re-evaluation is needed.

**Limitation:** JSONB follows PostgreSQL's normalization and comparison rules. If important fields were dropped or rounded incorrectly before JSONB storage, the comparison cannot recover the ground truth. Retain **access-controlled raw payloads** and `canonicalization_version` to investigate data sources.

### 6.2. Aggregating Metrics by Source Without Double-Counting Rows

Reuse the `scoped`, `valid_keys`, `per_key`, and `classified` CTEs from the previous section, replacing the final `SELECT` with:

~~~sql
SELECT
    tenant_id,
    source_system,
    COUNT(*) AS distinct_logical_keys,
    SUM(physical_receipts) AS physical_receipts_with_valid_key,
    SUM(physical_receipts - 1) AS extra_physical_receipts,
    COUNT(*) FILTER (
        WHERE duplication_state = 'SINGLE_RECEIPT'
    ) AS single_receipt_keys,
    COUNT(*) FILTER (
        WHERE duplication_state = 'IDENTICAL_REPLAY'
    ) AS identical_replay_keys,
    COUNT(*) FILTER (
        WHERE duplication_state = 'PAYLOAD_CONFLICT'
    ) AS conflict_keys,
    COUNT(*) FILTER (
        WHERE duplication_state = 'UNVERIFIABLE_PAYLOAD'
    ) AS unverified_keys,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE duplication_state = 'PAYLOAD_CONFLICT'
        ) / NULLIF(COUNT(*), 0), 4
    ) AS conflict_group_pct
FROM classified
GROUP BY tenant_id, source_system
ORDER BY conflict_keys DESC, distinct_logical_keys DESC;
~~~

These quantities have a **logical-key-group grain**, except for `physical_receipts_with_valid_key` and `extra_physical_receipts`. **Do not** take the sum of `conflict_keys` and claim it is the number of conflicting raw rows: one group may contain 2, 5, or 50 receipts.

For complete reporting, supplement with the **missing-key receipt count**, measured directly from `scoped`:

~~~sql
SELECT
    COUNT(*) AS observed_receipts,
    COUNT(*) FILTER (
        WHERE tenant_id IS NULL OR BTRIM(tenant_id) = ''
           OR source_system IS NULL OR BTRIM(source_system) = ''
           OR event_id IS NULL OR BTRIM(event_id) = ''
    ) AS invalid_key_receipts
FROM raw_event_ingest
WHERE ingested_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
  AND ingested_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07';
~~~

If `invalid_key_receipts` is large, do not report `conflict_group_pct` of keyed rows and conclude that the entire input satisfies uniqueness. A source missing IDs can make data appear **duplicate-free** simply because keys are insufficient for classification.

### 6.3. Finding Duplicate Keys in a Current-Record Table

Suppose `orders_current` must have **one row per `(tenant_id, order_id)`**. Find violations:

~~~sql
SELECT
    tenant_id, order_id,
    COUNT(*) AS active_rows
FROM orders_current
WHERE is_current = TRUE
GROUP BY tenant_id, order_id
HAVING COUNT(*) > 1
ORDER BY active_rows DESC, tenant_id, order_id;
~~~

**This is a profiling query.** It does not prove keys are valid if `tenant_id` or `order_id` is NULL; required fields and blank values must be checked separately. If `orders_current` genuinely holds only current records, the `is_current` flag is unnecessary; use the actual schema to avoid grain contradictions.

### 6.4. Multiple Historical Versions That Must Not Overlap in Validity

Suppose `orders_history` has `valid_from TIMESTAMPTZ`, `valid_to TIMESTAMPTZ` (NULL means no end date yet), and `version`. The rule is **no two effective intervals overlap** for the same order, using **[valid_from, valid_to)** intervals:

~~~sql
SELECT
    a.tenant_id, a.order_id,
    a.version AS version_a,
    b.version AS version_b,
    a.valid_from AS a_from, a.valid_to AS a_to,
    b.valid_from AS b_from, b.valid_to AS b_to
FROM orders_history AS a
JOIN orders_history AS b
  ON b.tenant_id = a.tenant_id
 AND b.order_id = a.order_id
 AND b.version > a.version
WHERE a.valid_from IS NOT NULL
  AND b.valid_from IS NOT NULL
  AND (a.valid_to IS NULL OR a.valid_from < a.valid_to)
  AND (b.valid_to IS NULL OR b.valid_from < b.valid_to)
  AND tstzrange(a.valid_from, a.valid_to, '[)')
      && tstzrange(b.valid_from, b.valid_to, '[)');
~~~

**Explanation:** `&&` tests whether two time ranges **have an intersection**. Two versions sharing a boundary `valid_to = valid_from` **do not overlap** under the `[)` convention. `b.version > a.version` lists each pair only once and assumes `version` is unique per order; if versions duplicate, version-key violations must be detected **first**. Rows with invalid intervals must have a **separate rule**; this query excludes them rather than awarding a PASS.

Do not use `ROW_NUMBER() = 1` to automatically resolve two conflicting current records without knowing which version is actually effective.

## 7. From Batch Checks to Write-Time Data Constraints

SQL profiling can find duplicate rows **after they are written**, but it does not prevent two processes from inserting the same key simultaneously. Distinguish:

- **Detection** (using `GROUP BY / HAVING COUNT(*) > 1`, payload comparison, and metrics).
- **Prevention** (using grain-appropriate unique constraints, transactions, and idempotency).
- **Conflict resolution** (requires source contracts and handling policies, not a simple `DISTINCT`).

### 7.1. Constraint Examples on Canonical Tables

In PostgreSQL, if the canonical table stores **one logical event per namespace** and key components are confirmed **NOT NULL**:

~~~sql
CREATE TABLE canonical_events (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    canonical_payload JSONB NOT NULL,
    first_ingested_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, source_system, event_id)
);
~~~

The composite primary key prevents **two rows with the same key in the canonical table**. Raw ingest can still retain multiple receipts with distinct `ingest_id` values for auditing.

A historical table allowing multiple versions but only one currently effective row can use a **partial unique index**:

~~~sql
-- Assume tenant_id and order_id already have NOT NULL constraints.
CREATE UNIQUE INDEX uq_order_one_current
ON orders_history (tenant_id, order_id)
WHERE is_current = TRUE;
~~~

This index **only prevents two `is_current=TRUE` rows for the same order**; it does not prevent duplicate `version` values or overlapping `valid_from/valid_to` ranges across two non-current rows. Those rules require separate checks or constraints.

**Implementation note:** The DDL above is a design example only; do not run it on a production database in this exercise. If duplicates already exist, creating a unique index will fail; profiling, data verification, and a migration plan are required. For **partitioned tables**, uniqueness constraints in PostgreSQL have restrictions involving partition keys; an index unique only within each partition does not guarantee **all-time uniqueness** if the contract issues IDs globally.

### 7.2. Preventing Duplicate Side Effects with Idempotency

For payment events, what must be guaranteed is not only "one canonical row" but also **not charging money or posting to the ledger twice**. Apply:

1. A stable **idempotency key** confirmed by the source per tenant and business scope.
2. A **durable processed-key table** with a unique constraint.
3. Recording the key and **business outcome** in a single transaction or a protocol ensuring no duplicate side effects.
4. When receiving the same key and the **same valid payload**, return the prior processing result or skip new side effects while incrementing the replay count.
5. When the same key has a **different payload**, record `PAYLOAD_CONFLICT` and handle the incident; **do not** blindly use `ON CONFLICT DO UPDATE` to overwrite the amount.

Two processes simultaneously running `SELECT COUNT(*)` to see if a key exists, both observing 0, and both executing `INSERT` is a **race condition**. Uniqueness constraints must be enforced **right at the storage/transaction boundary**; periodic profiling queries cannot replace them.

### 7.3. `INSERT ... ON CONFLICT` Does Not Resolve Business Semantics Alone

An `ON CONFLICT DO NOTHING` statement only prevents inserting a duplicate-key row into the target table. It **does not prove the new payload matches the existing record**. The ingest pipeline must still retain input identity, compare contents, and raise an alert if the same ID carries different data.

If the system allows modifying an entity across versions, use **revision/version and state-transition conditions**; do not arbitrarily apply "last arrival wins" to immutable events.

## 8. Java 17+: Classifying New Events, Replays, and Conflicts

The Java code demonstrates checking **one logical event by `(tenant_id, source_system, event_id)`** and classifying three outcomes: new, identical replay, and same-ID conflict. `payloadDigest` is assumed to be generated by a trusted normalizer; it is an **illustrative matching signal**, not absolute proof for handling money.

~~~java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

enum UniquenessState {
    NEW_LOGICAL_EVENT,
    IDEMPOTENT_REPLAY,
    PAYLOAD_CONFLICT,
    INVALID_KEY,
    MISSING_FINGERPRINT
}

record EventKey(
        String tenantId,
        String sourceSystem,
        String eventId) {}

record EventReceipt(
        String tenantId,
        String sourceSystem,
        String eventId,
        String payloadDigest) {}

record UniquenessDecision(
        UniquenessState state,
        EventKey businessKey,
        String reasonCode) {}

final class InMemoryDedupeExample {
    // For single-process illustration only, NOT a
    // durable production idempotency store.
    private final Map<EventKey, String> firstDigest =
            new ConcurrentHashMap<>();

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }

    UniquenessDecision evaluate(EventReceipt input) {
        if (input == null
                || blank(input.tenantId())
                || blank(input.sourceSystem())
                || blank(input.eventId())) {
            return new UniquenessDecision(
                    UniquenessState.INVALID_KEY,
                    null, "BUSINESS_IDENTITY_UNKNOWN");
        }

        EventKey key = new EventKey(
                input.tenantId(),
                input.sourceSystem(),
                input.eventId());

        if (blank(input.payloadDigest())) {
            return new UniquenessDecision(
                    UniquenessState.MISSING_FINGERPRINT,
                    key, "PAYLOAD_NOT_COMPARABLE");
        }

        String previous = firstDigest.putIfAbsent(
                key, input.payloadDigest());

        if (previous == null) {
            return new UniquenessDecision(
                    UniquenessState.NEW_LOGICAL_EVENT,
                    key, "FIRST_SEEN");
        }
        if (previous.equals(input.payloadDigest())) {
            return new UniquenessDecision(
                    UniquenessState.IDEMPOTENT_REPLAY,
                    key, "SAME_FINGERPRINT");
        }
        return new UniquenessDecision(
                UniquenessState.PAYLOAD_CONFLICT,
                key, "SAME_KEY_DIFFERENT_PAYLOAD");
    }
}
~~~

**Reading the code's limitations accurately:**

- `ConcurrentHashMap.putIfAbsent` prevents simple races when the same process receives a key concurrently, but this map is **lost on process restart** and **not shared across instances**. It does not protect downstream transactions or side effects.
- Equal `payloadDigest` is **a policy condition used to infer replay**, assuming identical canonicalization and a trusted digest. Critical systems require payload verification, conflict handling, and retention of original evidence.
- The code does not implicitly trim or lowercase IDs: `"O-1"` and `" O-1"` differ. If the contract allows key normalization, implement it in a **versioned** layer and check for collisions after normalization.
- Returning `INVALID_KEY` or `MISSING_FINGERPRINT` separates missing data from uniqueness violations; do not coerce them into replay or PASS.
- This Java example illustrates an **immutable event** stream. For order states with multiple valid revisions, use `(tenant, order, revision)` keys and dedicated ordering/update rules.

### 8.1. Test Matrix

| Case | Input and Prior State | Expected Result |
| --- | --- | --- |
| T1 | `(A,WEB,E-1)` not yet seen, digest `H1` | `NEW_LOGICAL_EVENT` |
| T2 | `(A,WEB,E-1)` received again with digest `H1` | `IDEMPOTENT_REPLAY` |
| T3 | `(A,WEB,E-1)` received again with digest `H2` | `PAYLOAD_CONFLICT` |
| T4 | `(B,WEB,E-1)` with `H2` | `NEW_LOGICAL_EVENT` because tenant differs |
| T5 | `(A,POS,E-1)` with `H2` | `NEW_LOGICAL_EVENT` if event IDs are issued independently per source |
| T6 | Missing tenant or event ID | `INVALID_KEY` |
| T7 | Key present but missing digest | `MISSING_FINGERPRINT` |
| T8 | Two threads concurrently insert the same key, same digest | At most one NEW result within **one instance**; the other is REPLAY |
| T9 | Two different instances concurrently receive the same key | Requires durable **storage/transaction**; in-memory map does not guarantee this |
| T10 | Same ID, different payload due to normalization schema version change | Cannot auto-conclude replay or error; check contract/version |

In real tests, also cover **restarts**, multi-day replays, out-of-order data, keys containing Unicode, quarantined rows replayed later, and transaction failures between key recording and business action execution.

## 9. Exact Uniqueness vs. Near-Duplicate Detection

**Exact duplicates** and **near duplicates/entity resolution** are two distinct problems:

| Type | Example | Conclusion That Can Be Drawn |
| --- | --- | --- |
| Duplicate **business key** | `(tenant=A, order_id=O-7)` appears as two current rows | Evidence of violating the "one current row" rule; needs investigation. |
| Duplicate **payload, same immutable ID** | Same `event_id` and canonical content | Candidate idempotent replay; must verify downstream processing. |
| Duplicate **payload, different ID** | Two orders with identical content fields | May be two real orders or producer re-issuing IDs; do not auto-delete. |
| Duplicate **email/phone** | Two customers declare the same email | Insufficient proof that two customers are one; check contract and usage rights. |
| **Near** duplicate | `Nguyễn Văn A` and `Nguyen Van A` | Only a duplicate **candidate**, not identity confirmation. |

If an organization applies entity matching via `normalized_name + date_of_birth`, it must analyze false positives/false negatives, protect personal data, and require **verification before merging**. A high fuzzy score does not replace an authoritative business key; do not use an arbitrary similarity threshold as a rule to delete users.

For sensitive data, limit placing names, emails, phone numbers, or full payloads into quality logs. Prefer safe references, violation codes, and access-controlled evidence stores.

## 10. Metrics, Thresholds, and Operational Actions

### 10.1. Defining Metrics in the Right Units

| Metric | Numerator / Denominator | Accompanying Notes |
| --- | --- | --- |
| **Invalid-key receipt rate** | Receipts missing key tuple / total receipts. | Measures **key completeness/validity** prior to uniqueness. |
| **Repeated-key group rate** | Key groups with more than one receipt / total valid key groups. | Measures repetition within the **observation window** only; does not prove business duplication. |
| **Extra physical receipt rate** | Excess raw rows beyond one/key / keyed receipts. | Identifies retry traffic, not duplicate transactions. |
| **Conflicting-key group rate** | Key groups with multiple conflicting payloads / total comparable valid key groups. | Report `UNVERIFIABLE_PAYLOAD` groups separately. |
| **Canonical unique-key violation count** | Keys in the canonical table having more than one effective row. | Denominator based on valid canonical keys and current scope. |
| **Duplicate business-effect count** | Business operations whose side effects executed more than once for the same idempotency key. | Requires downstream evidence; do not infer solely from raw retries. |
| **Identity resolution review backlog** | Near-duplicate pairs awaiting verification. | Do not treat as confirmed duplicate customers. |

### 10.2. Severity and Actions by Intended Use

| Result | Illustrative Action |
| --- | --- |
| `NEW_LOGICAL_EVENT` | Store one canonical record with a unique key; route through remaining quality rules. |
| `IDEMPOTENT_REPLAY` | Store receipt evidence, increment replay metric; **do not execute business side effects a second time**. |
| `PAYLOAD_CONFLICT` | **Quarantine** and alert by risk level; check source, transaction, and schema version. |
| `INVALID_KEY` | Retain raw data; route to key completeness/validity error handling. |
| `UNVERIFIABLE_PAYLOAD` | Do not assume replay is safe; require payload/version verification. |
| Two `is_current=true` records for the same order | Retain rows and history; investigate update ordering and current constraints. |
| Near-duplicate group | Enqueue for review; **do not auto-merge/delete**. |
| `CHECK_ERROR` when idempotency/registry store fails | Keep unverified status; bounded retry or block high-risk consumption; do not assign PASS. |

Severity must follow **business impact**. Duplicate audit events without side effects may only require transport optimization; duplicating a ledger entry or charge is a critical risk. Even a few errors overall may warrant immediate alerting if financial or access-control data is involved.

### 10.3. Monitoring by Source and Controlling Scope

Dashboards should slice by **tenant, source_system, event type, producer version, schema version, timestamp, and partition**:

- Raw row counts, valid keys, distinct key groups, identical replays, payload conflicts, and missing-key data.
- Conflict rate in **small slices** to catch a faulty connector even when the overall rate is low.
- Canonical records rejected by unique constraints, idempotency store latency, and transaction errors.
- Confirmed duplicate side effects, quarantine status, backlog age, and post-remediation outcomes.
- Volume of source events **expected to arrive**, because a source that stops sending can show a 0% duplicate rate while failing completeness.
- Multi-day redeliveries and **cross-partition** duplicate rates, avoiding false passes from inspecting each partition in isolation.

Do not impose a single industry-wide default threshold for repeated-key group rate. Acceptable retry traffic depends on distributed architecture, whereas **payload conflicts** or **duplicate business effects** in payment flows may demand much stricter policies.

## 11. Error Handling and Safe Recovery

When a group is detected with the same key but conflicting content:

1. **Preserve all original receipts** (raw reference, `ingest_id`, producer ID, event time, ingest time, canonicalization version, payload digest).
2. **Check the identity contract:** is the ID immutable, is any namespace missing, is the source allowed to reuse IDs, or is this a revisioned update rather than a different event?
3. **Reconcile with the authoritative source:** determine the true payload/document, ledger posting status, and any downstream side effects that already occurred.
4. **Separate safe replays from conflicts:** do not route conflicts into the idempotent branch just because they share `event_id`.
5. **Fix the root cause:** producer issuing duplicate IDs, consumer applying twice, wrong tenant mapping, unversioned canonicalization change, or lost transaction on write.
6. **Controlled reload:** use the right key, upsert by revision if the contract permits, unique constraints, and transactions; avoid overwriting a newer event with an older one.
7. **Verify recovery:** compare logical key counts, canonical record counts, downstream side effects, and remaining conflict groups; log unblock approval and monitor for recurrence.

~~~mermaid
flowchart TD
    A[Receive data, store raw receipt] --> B[Check key and namespace]
    B --> C{Identity complete?}
    C -->|No| D[INVALID_KEY: check completeness/validity]
    C -->|Yes| E[Lookup durable idempotency store]
    E --> F{Key exists?}
    F -->|No| G[Atomic insert key + canonical data]
    F -->|Yes| H[Compare payload and contract/revision]
    H -->|Identical and immutable contract| I[IDEMPOTENT_REPLAY: do not reprocess]
    H -->|Different / unverified| J[PAYLOAD_CONFLICT: quarantine and investigate]
    G --> K[Monitor logical event count and business effects]
    I --> K
    D --> L[Fix source or metadata]
    J --> L
    L --> M[Idempotent reload + reconciliation]
    M --> K
~~~

Simplified diagram. In a distributed system, **atomic insert** and **business side effects** may span multiple services; appropriate transaction/outbox/inbox or idempotent API mechanisms are required. "Processed exactly once" cannot be achieved by a single `SELECT DISTINCT`.

## 12. Common Design Mistakes

| Mistake | Why It Is Dangerous | How to Fix |
| --- | --- | --- |
| Checking uniqueness on `ingest_id` and concluding no business duplicates. | Each retry has a different ingest ID yet the same business event. | Define physical IDs and business keys separately. |
| Using global `event_id` when each source issues its own IDs. | False duplicate alerts across valid sources. | Verify namespace; use composite key matching the contract. |
| Adding `source_system` to the canonical order key even when the same order spans multiple systems. | Fails to detect duplication of the same logical order. | Identify the authoritative ID source and identity mapping. |
| Checking each `ingested_at` partition independently. | Cross-partition retries go undetected. | Durable key store or lifecycle-spanning queries. |
| Treating every `COUNT(*)>1` as a duplicate transaction. | Harmless retries are handled like financial incidents. | Compare payloads, idempotency, and side effects. |
| Using `DISTINCT *` to delete identical raw rows. | Loses retry evidence, ordering, timing, and source provenance. | Preserve raw; build canonical via an explicit policy. |
| Arbitrarily picking `ROW_NUMBER()=1` when payloads differ for the same key. | Picks the wrong "truth"; hides conflicts. | Quarantine and inspect revision/authoritative source. |
| Using `COUNT(DISTINCT event_id)` without reporting NULLs. | Missing keys vanish from the denominator. | Report invalid-key count separately before measuring uniqueness. |
| Assuming email/phone is always unique per person. | Wrongly merges people or rejects valid records. | Confirm identification rules and applicability conditions. |
| Using a `SELECT` query before `INSERT` as a duplicate guard. | Race conditions among concurrent workers. | Unique constraints and transactions at storage. |
| `ON CONFLICT DO NOTHING` while ignoring differing payloads. | Same-ID events with different amounts are hidden. | Compare content/revision and log conflicts. |
| Treating a per-partition unique index as all-time uniqueness. | Fails to prevent cross-partition duplicates when IDs are globally scoped. | Design lifecycle-wide keys or a global deduplication store. |
| Comparing fingerprints from different versions for replay detection. | Canonicalization changes look like errors or merge incorrectly. | Versioned canonical payloads and regression tests. |
| Reporting 0% duplicates when the source stops sending data. | Source data loss looks clean on the dashboard. | Monitor manifests, NO_DATA, and completeness in parallel. |

## 13. Practice Exercises

### Scenario A: Identifying Keys and Grain

A multi-tenant platform has the following datasets:

| Dataset | Suggested Key | Information |
| --- | --- | --- |
| `raw_event_ingest` | `ingest_id` | An event is retried multiple times. |
| `canonical_payment_events` | `(tenant_id, producer_id, event_id)` | Producer guarantees unique event IDs within its own namespace. |
| `orders_current` | `(tenant_id, order_id)` | One current order per tenant. |
| `orders_history` | `(tenant_id, order_id, version)` | Retains all change versions. |
| `order_lines` | `(tenant_id, order_id, line_no)` | Each order has multiple line items. |

**Questions:**

1. Which datasets **allow** the same `order_id` to appear in multiple rows? Which dataset must have one current record per order?
2. Why can `event_id` alone not serve as the unique key when event IDs can repeat across producers?
3. If the same `event_id` with the same content is received three times, how many **receipts** and how many **logical events** are there under an immutable contract?
4. If the third receipt has a different amount from the first two, what is the safe action?
5. An `orders_history` version 2 record has effective interval [10:00, 11:00), version 3 has [11:00, 12:00). Do the two intervals overlap? What if version 3 starts at 10:59?

### Scenario B: Computing Metrics

In a window there are **2,000 physical receipts**:

- **100 receipts** are missing a business key component.
- **1,900 receipts** have valid keys, representing **1,750 distinct logical keys**.
- **1,650 groups** have only one receipt.
- **100 groups** have multiple receipts, totaling **250 receipts**.
- Among the 100 multi-receipt groups, **85 groups are identical-payload replays** and **15 groups have different payloads**. Assume payloads are comparable and consistently normalized.

**Questions:**

1. Compute the excess raw rows beyond one representative per key, and the **missing-key receipt rate**.
2. Compute the **multi-receipt group rate**, **payload-conflict group rate** over valid keys, and **non-conflicting group rate** from the given facts.
3. Can we conclude the platform received all source events solely because there are 1,750 distinct keys? What else is needed?
4. If the 15 payload-conflict groups are concentrated in a single connector with 50 keys, what is that connector's conflict rate and how should it be reported?
5. If a replay from yesterday arrives in today's window, is a query scanning only today sufficient to guarantee idempotency?

### Suggested Answers

1. Excess rows = \(1,900-1,750=\mathbf{150}\), matching \(250-100\) from the multi-receipt groups. Missing-key rate = \(100/2,000=\mathbf{5\%}\).
2. Multi-receipt group rate = \(100/1,750\approx\mathbf{5.71\%}\). Conflict group rate = \(15/1,750\approx\mathbf{0.86\%}\). Non-conflicting group rate = \((1,650+85)/1,750=1,735/1,750\approx\mathbf{99.14\%}\). These rates use **identified logical keys** as the denominator, not total receipts.
3. **No.** A manifest/sequence or reconciliation basis against the **expected** event set is required to know if any IDs never arrived; uniqueness and completeness are two distinct dimensions.
4. That connector has \(15/50=\mathbf{30\%}\) conflict groups, far higher than the system-wide ~0.86%. The dashboard must report **counts and rates by source**, along with severity and records requiring investigation.
5. **No.** A logical event may replay across days or partitions. A **durable idempotency store/unique key** across the confirmed lifecycle scope and transactions protecting side effects are required.

**Additional answers for Scenario A:** `orders_history` and `order_lines` have multiple rows sharing an order ID due to differing version/line numbers; `orders_current` has only one current row. Producers issue IDs per namespace, so `producer_id` must be included. Three receipts with the same key and payload correspond to **one logical event**; differing payloads require quarantine and investigation. Intervals [10:00,11:00) and [11:00,12:00) do **not** overlap; if version 3 starts at 10:59, the two intervals **overlap by one minute**.

## Key Takeaways

- **Define the entity before checking uniqueness:** a raw row, an immutable event, a current entity, and a historical version are different grains.
- A business key is unique only within a **well-founded scope**: tenant, producer/source, order, status, version, or time. Storage partitioning does not automatically alter the identity contract.
- **Missing keys**, **identical retries**, **same key with different payload**, **duplicate current records**, and **suspected near duplicates** require distinct statuses and actions.
- SQL `GROUP BY` and `COUNT` aid profiling, but **UNIQUE constraints + transactions + idempotency** prevent duplicates under concurrent writes; `DISTINCT` does not resolve business conflicts.
- Report numerators and denominators at the **correct grain**, preserving missing-key counts, replay counts, conflict-group counts, and per-source breakdowns; **never equate a 0% duplicate rate with 100% completeness**.
- In `DATA_QUALITY`, uniqueness must be coordinated with **completeness, validity, accuracy, consistency, and timeliness**, pipeline monitoring, error-record handling, and source reconciliation to ensure data can be trusted in use.
