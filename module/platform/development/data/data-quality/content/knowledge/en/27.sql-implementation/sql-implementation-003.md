# Detecting Key Duplicates with GROUP BY and HAVING

An orders table has **18 rows**, yet the source actually sent **14 distinct identified events**. Among them, three events were redelivered intact due to retries; one event was redelivered **with a different payload**; and two pairs of events with different IDs describe the same business transaction. If you only run:

```sql
SELECT order_id, COUNT(*)
FROM raw_orders
GROUP BY order_id
HAVING COUNT(*) > 1;
```

you will see multiple “duplicate” groups, without knowing which group is a **normal retry**, which is a **conflict that cannot be arbitrarily resolved**, and which truly violates the rule that **each business transaction appears only once**. Deleting all duplicate rows, applying `DISTINCT` indiscriminately, or keeping the newest row can erase source lineage, corrupt monetary amounts, and make the pipeline look “passing” even though the root cause has not been handled.

This lesson, **“Detecting Key Duplicates with GROUP BY and HAVING”**, belongs to the **SQL Implementation** chapter of the **DATA_QUALITY** module. The module scope evaluates **completeness, validity, accuracy, consistency, uniqueness, and timeliness** through data profiling, rules/metrics, anomaly detection, defective-data handling, and pipeline controls with SQL/Java. In this lesson, **uniqueness** is checked using PostgreSQL 15+ according to the proper **business grain and source identity**, while connecting the results to completeness, accuracy, consumer readiness, quarantine, and audit evidence.

> **Core principle:** `GROUP BY ... HAVING COUNT(*) > 1` is an operation that detects **groups with multiple rows for the chosen key**. It **does not by itself answer** whether those rows represent the same event, the same entity, harmless retries, valid updates, or duplicated transactions. Key definitions, population, namespace, time scope, payload/version semantics, and usage consequences must be finalized **before** deciding to delete, keep, or quarantine.

The data, thresholds, and numbers in this lesson are hypothetical fixtures for learning purposes. Table-creation SQL should only be run in an **authorized test database/schema**, never directly on production.

## 1. Learning Objectives

Upon completing this lesson, learners can:

1. Distinguish **physical duplicate row**, **delivery retry**, **source event-ID conflict**, **business-key duplicate**, **entity match**, and **legitimate correction/version**.
2. Define grain, namespace, source window, tenant, event kind, status, and **the time scope of uniqueness**.
3. Write `GROUP BY`/`HAVING` queries to find keys with multiple rows, and count **duplicate groups, affected rows/events, and excess rows above one**.
4. Use `COUNT(*)`, `COUNT(DISTINCT ...)`, `FILTER`, `ARRAY_AGG`, `STRING_AGG`, and `MIN/MAX` with accurate semantics.
5. Avoid confusing `WHERE` with `HAVING`, `NULL` with blank keys, normalization with deduplication, or row count with business-event count.
6. Design a two-stage workflow: **check event identity + hash/payload first**, then **check uniqueness by business key** on conflict-free canonical events.
7. Avoid arbitrarily picking `ROW_NUMBER()=1` when two facts conflict and no source-authoritative policy exists.
8. Build a PostgreSQL fixture with **15 expected events, 18 attempts, 14 event IDs, 3 identical retries, 1 event-ID conflict, and 2 duplicate business-key groups**, leading to **9 accepted + 5 quarantined**.
9. Verify `manifest→observed event keys→decision→accepted facts`, reconcile exact keys/values, and preserve provenance.
10. Describe idempotency, global uniqueness, cross-window/late events, CDC corrections, concurrent writes, indexes, and group-by cost.
11. Write Java 17+ code to group by identity/business grain, detect payload conflicts, compute statistics, and assert fixture numbers.
12. Design tests/monitors/alerts, assess consumer-specific risk, and complete 20 worked practice exercises.

## 2. “Duplicate” Is a Key-Dependent Conclusion

The same table can be viewed across multiple grains:

| Grain | Example key | What does a duplicate mean? |
|---|---|---|
| **Delivery attempt** | `tenant,source,delivery_id` | One attempt ID was sent/recorded repeatedly against the contract |
| **Source event identity** | `tenant,source,event_id` | One event has multiple attempts; may be a benign retry or a conflict |
| **Business event** | `tenant,source,order_id,event_kind` | Multiple distinct event IDs describe SALE_CONFIRMED for one order |
| **Entity** | `tenant,customer_id` | One customer can have many orders, which is completely valid |
| **Correction/version** | `tenant,source,event_id,source_version` | Different versions may be valid history |
| **Fact publication** | `snapshot,tenant,source,event_id` | One accepted event generates multiple facts in one revision |
| **Cross-window ledger** | `tenant,source,order_id,event_kind` across windows | Violates a global business invariant, if the contract applies across time |

For example, **two events E007 and E013** have `order_id='O007'`, `event_kind='SALE_CONFIRMED'`, but have **two different event IDs** and different amounts. This is a **conflicting duplicate business group**, not two retries of one event ID.

Conversely, **D002/R002** have the same source event ID E002, the same business identity, and the same payload: this can be an **at-least-once delivery retry** that the sink must process idempotently, not two transactions whose amounts should be summed twice.

### 2.1. Define the grain before writing SQL

The fixture uses:

```text
raw attempt identity:
  source_snapshot_id + tenant_id + source_system + delivery_id

source event identity:
  source_snapshot_id + tenant_id + source_system + event_id

business uniqueness:
  source_snapshot_id + tenant_id + source_system
  + normalized_order_id + event_kind

consumer accepted fact identity:
  source_snapshot_id + tenant_id + source_system + event_id

consumer accepted business uniqueness:
  source_snapshot_id + tenant_id + source_system
  + normalized_order_id + event_kind
```

**Source snapshot** is used to isolate the exercise. If the contract requires uniqueness **across snapshots/days**, do not include snapshot in the final business key when checking the global ledger. Conversely, when an event is allowed to have multiple revisions, **version/effective-time semantics** must be added before calling every repetition an error.

### 2.2. Composite keys must be sufficient and non-redundant

- Omitting `tenant_id`: the same order ID across two tenants is wrongly merged.
- Omitting `source_system` when each source has its own namespace: may create false duplicates; however, cross-source integration may require a different **canonical global identity**.
- Omitting `event_kind`: CREATED and CANCELLED for the same order are treated as one.
- Adding `delivery_id` to the business key: will **hide all duplicate transaction errors** because each retry has its own delivery ID.
- Adding `event_id` to the business key: E007/E013 fall into two different groups and the duplicate goes undetected.
- Adding `amount_minor` to define “duplicate”: two transactions with the same business key but **different amounts** will not be flagged, even though they are the most dangerous case.

**The key used for detection and the attributes used to reconcile content are two different sets.**

## 3. Types of Duplicates to Distinguish in Data Quality

| Type | Signal | What should be done? |
|---|---|---|
| **Identical delivery retry** | Same event ID + same fingerprint and typed payload, multiple delivery IDs | Keep audit attempts; process effect once |
| **Same-ID different-payload conflict** | Same event ID but different hash/typed payload without a correction protocol | **BLOCK/QUARANTINE** the identity, do not auto-pick |
| **Business-key duplicate** | Two distinct stable event IDs with the same business grain | **QUARANTINE/triage** per policy; do not sum both |
| **Exact physical row repeat** | Evaluated columns are identical | Review delivery semantics; row metadata usually differs |
| **Legitimate lifecycle event** | Same order, different event kind or contract-compliant version | Do not misclassify as duplicate |
| **Authorized correction** | Source version increases, valid supersedes, authoritative ordering | Apply version policy, preserve history |
| **Entity near-duplicate** | Two customers with similar name/address | Evidence-based entity matching, not just `GROUP BY` |
| **Ingestion artifact** | Fan-out join multiplies rows | Fix join/reference cardinality; do not blame source |
| **Republished fact** | Same event across multiple publication revisions | Pin revision; do not double count |
| **Missing business key** | Order ID NULL/blank | Requiredness error, do not treat all NULLs as one entity |

**A group with `COUNT(*)=2` is not enough to know whether to pick `MIN`, `MAX`, `ROW_NUMBER`, or block the whole group.** Making a selection requires an **authoritative source** confirming the new revision is valid, or business rules for duplicate handling.

## 4. Fixture: 15 Source Expected, 18 Attempts, 14 Event IDs

Source `ORDER_API` for tenant `T1` commits to sending 15 unique source events within a UTC window. The raw receiver retains **all delivery attempts**, without deleting retries before building evidence.

```text
source_snapshot_id      source-W0-v1
tenant                  T1
source                  ORDER_API
source_window           [2026-12-10T10:00:00Z,
                         2026-12-10T10:10:00Z)
source_receipt_cutoff   2026-12-10T10:16:00Z
verified manifest       expected unique source event IDs = 15
expected partitions     P0=8, P1=7
observed unique IDs     P0=8, P1=6 (total 14)
delivery attempts       18
extra attempts          4
identical benign retries 3: E002, E004, E012
same-ID payload conflict 1: E009
business duplicate groups 2: O007, O010
business-ambiguous events 4: E007,E013,E010,E014
stable accepted events  9
quarantined events      5
```

Table of source unique event IDs:

| Event ID | Order ID | Partition | Amount VND minor | Notes |
|---|---|---|---:|---|
| E001 | O001 | P0 | 1,000 | Valid |
| E002 | O002 | P0 | 2,000 | One extra identical retry |
| E003 | O003 | P0 | 3,000 | Valid |
| E004 | O004 | P0 | 4,000 | One extra identical retry |
| E005 | O005 | P0 | 5,000 | Valid |
| E006 | O006 | P0 | 6,000 | Valid |
| E007 | **O007** | P0 | 7,000 | Duplicate business key with E013 |
| E008 | O008 | P0 | 8,000 | Valid |
| E009 | O009 | P1 | **9,000** | Retry with same ID but amount **9,500** |
| E010 | **O010** | P1 | 10,000 | Duplicate business key with E014 |
| E011 | O011 | P1 | 11,000 | Valid |
| E012 | O012 | P1 | 12,000 | One extra identical retry |
| E013 | **O007** | P1 | 13,000 | Business duplicate of E007 |
| E014 | **O010** | P1 | 14,000 | Business duplicate of E010 |

**All 14 events have `event_kind='SALE_CONFIRMED'` and `currency='VND'`.** E009 has two payloads within the same event version 1, **not treated as a versioned correction**. E007/E013 and E010/E014 have no supersedes link; nor should the record with the larger `amount_minor` be chosen by default.

### 4.1. Breakdown of the 18 attempts

```text
first delivery attempts:
  D001 ... D014                 14

additional deliveries:
  R002 = identical payload of E002
  R004 = identical payload of E004
  R009 = same event E009, amount 9500 vs 9000
         and different payload fingerprint
  R012 = identical payload of E012

total: 14 + 4 = 18
distinct source event IDs: 14
```

If you use `COUNT(*)` on the attempts table to measure source completeness, you get **18/15=120%** — wrong because the denominator is **unique source event IDs**, not delivery attempts.

### 4.2. Numbers that must remain consistent

| Count unit | Result |
|---|---:|
| Attempts | **18** |
| Distinct source event IDs | **14** |
| Extra attempts above first deliveries | **4** |
| Event IDs with ≥2 attempts | **4** |
| Benign retry event IDs | **3** |
| Conflicting event IDs | **1** |
| Distinct raw business keys (including conflicting E009) | **12** |
| Stable event IDs after excluding conflict | **13** |
| Business keys of stable events | **11** |
| Duplicated business keys | **2** |
| Stable events in duplicate groups | **4** |
| Excess stable events above “one ID/one business key” | **2** |
| Accepted distinct events | **9** |
| Quarantined distinct events | **5** |
| Accepted fact keys | **9** |
| Accepted amount total | **52,000 VND** |
| Expected unique source events | **15** |
| Missing source event count | **1** |
| Accepted/observed unique | **9/14 ≈ 64.2857%** |
| Accepted/expected unique | **9/15 = 60%** |

This lesson intentionally quarantines **both events of each business-ambiguous group**. This conservative rule is appropriate when there is no authoritative correction source. A domain with a validated correction/void policy may choose differently, but must version, reconcile, and store evidence.

## 5. Basic GROUP BY/HAVING Pattern

Standard template:

```sql
SELECT
  business_key,
  COUNT(*) AS rows_in_group
FROM some_table
WHERE <population_filter>
GROUP BY business_key
HAVING COUNT(*) > 1;
```

What to read line by line:

- `FROM` selects **which grain the table contains**: attempts or unique events?
- `WHERE` filters **individual rows before grouping**.
- `GROUP BY` chooses **the exact uniqueness key**.
- `COUNT(*)` counts rows **within each group**.
- `HAVING` filters **groups after aggregation**.
- `ORDER BY`/`LIMIT` only determine ordering/display, never changing the duplicate definition.

### 5.1. Why can an initial query trigger false alarms?

```sql
SELECT
    tenant_id,source_system,order_id,event_kind,
    COUNT(*) AS attempts
FROM dqdup_attempt
WHERE source_snapshot_id='source-W0-v1'
GROUP BY tenant_id,source_system,order_id,event_kind
HAVING COUNT(*)>1
ORDER BY order_id;
```

On the attempts table, the keys **O002, O004, O007, O009, O010, O012** all have `COUNT(*)=2`: **six groups**. However:

- O002/O004/O012 are benign retries.
- O009 has the same event ID but a payload conflict.
- O007/O010 are two business duplicates from **distinct event IDs**.

Therefore, that SQL query detects **groups with multiple attempts per business key**, not “six severe duplicate transactions”.

### 5.2. COUNT(DISTINCT event_id) helps separate the two grains

```sql
SELECT
    tenant_id,source_system,
    order_id,event_kind,
    COUNT(*) AS delivery_attempts,
    COUNT(DISTINCT event_id) AS distinct_event_ids,
    ARRAY_AGG(DISTINCT event_id ORDER BY event_id)
      AS event_ids
FROM dqdup_attempt
WHERE source_snapshot_id='source-W0-v1'
GROUP BY
    tenant_id,source_system,order_id,event_kind
HAVING COUNT(DISTINCT event_id)>1
ORDER BY order_id;
```

Expected only **O007 and O010**:

```text
O007  attempts=2  distinct_event_ids=2  {E007,E013}
O010  attempts=2  distinct_event_ids=2  {E010,E014}
```

These are **candidate business duplicates**. You still must check **same-ID conflict E009** at a separate identity layer; `COUNT(DISTINCT event_id)>1` **does not detect** the E009 conflict because both attempts share the same event ID.

## 6. WHERE and HAVING Are Not Arbitrarily Interchangeable

SQL evaluates logic in this order:

```text
FROM / JOIN
   ↓
WHERE — filters rows before grouping
   ↓
GROUP BY — forms groups
   ↓
HAVING — filters groups by aggregate
   ↓
SELECT
   ↓
ORDER BY / LIMIT
```

Correct example to find groups with more than one **distinct** source event ID of `SALE_CONFIRMED`:

```sql
SELECT
    tenant_id,source_system,order_id,event_kind,
    COUNT(DISTINCT event_id) AS unique_events
FROM dqdup_attempt
WHERE source_snapshot_id='source-W0-v1'
  AND event_kind='SALE_CONFIRMED'
GROUP BY tenant_id,source_system,order_id,event_kind
HAVING COUNT(DISTINCT event_id)>1;
```

**`WHERE`** restricts source/snapshot/event kind **before** grouping; **`HAVING`** checks `COUNT(DISTINCT event_id)>1` **after** grouping.

### 6.1. Pitfall: filtering too early with WHERE hides duplicates

```sql
-- Incorrect if you need to verify whether an order was duplicated
-- across both status kinds, because WHERE already removed
-- rows that are not SALE_CONFIRMED.
WHERE event_kind='SALE_CONFIRMED'
```

Another business policy might require **one SALE_CONFIRMED per order**, in which case this filter is right. But if the policy is “no duplicate order reference across the entire source”, the filter hides events of other kinds. **The conclusion depends on the contract, not the syntax.**

### 6.2. Pitfall: HAVING COUNT(*) > 1 over a DISTINCT SELECT?

```sql
WITH distinct_event AS (
  SELECT DISTINCT
      tenant_id,source_system,event_id,
      order_id,event_kind
  FROM dqdup_attempt
  WHERE source_snapshot_id='source-W0-v1'
)
SELECT
    tenant_id,source_system,order_id,event_kind,
    COUNT(*) AS unique_event_rows
FROM distinct_event
GROUP BY tenant_id,source_system,order_id,event_kind
HAVING COUNT(*)>1;
```

This query returns the fixture's two business groups, but **does not check same-ID/different-payload conflict**, because `DISTINCT` only over the selected columns can **silently drop amount/hash differences**. The proper workflow must verify **every attempt of the same event ID is identical** before picking a representative.

## 7. Three Different Counts: Groups, Affected Events, Excess Rows

With `GROUP BY key HAVING COUNT(*)>1`, there are at least three metrics:

1. **`duplicate_group_count`:** number of business keys with multiple events.
2. **`affected_event_count`:** number of distinct events belonging to those groups.
3. **`excess_event_count`:** sum of `COUNT(*)−1` across each duplicate group (only the count above one event/key).

For O007 and O010, each group has 2 events:

\[
duplicate\_group\_count = 2
\]

\[
affected\_event\_count = 2+2=4
\]

\[
excess\_event\_count = (2-1)+(2-1)=2.
\]

**Do not call excess=2 “two events to delete”.** When two events conflict without an authoritative source, **all four events are affected and need quarantine**.

### 7.1. Which rate is right?

Across **13 stable source events** after excluding the E009 conflict, there are **11 business-key groups**:

\[
duplicate\_group\_rate=\frac{2}{11}\approx18.1818\%.
\]

\[
affected\_stable\_event\_rate=\frac{4}{13}\approx30.7692\%.
\]

\[
excess\_stable\_event\_rate=\frac{2}{13}\approx15.3846\%.
\]

All three are valid for their respective denominators, **but they express different things**. Do not arbitrarily add 4 business-ambiguous events and 1 ID-conflicted event and divide by 18 attempts to call it “business duplicate rate”.

### 7.2. Retry share is a different metric

\[
extra\_attempts=18-14=4;
\]

\[
extra\_attempt\_share=\frac{4}{18}\approx22.2222\%.
\]

Among these are 3 benign retry attempts and 1 conflicting attempt. **Extra attempts** differ from **duplicate business events** and from **missing source events**.

## 8. NULL, Blank, and Undefined Business Keys

SQL `GROUP BY order_id` typically places `NULL` rows into a single group. If 100 records lack `order_id`, the query:

```sql
SELECT order_id,COUNT(*)
FROM raw_data
GROUP BY order_id
HAVING COUNT(*)>1;
```

can return **one NULL group with 100 rows**. That represents **100 events missing a business key**, not proof that all 100 events are **one duplicated transaction**.

### 8.1. Check requiredness before finding duplicates

```sql
SELECT
    COUNT(*) FILTER (
      WHERE order_id IS NULL
    ) AS sql_null_key,
    COUNT(*) FILTER (
      WHERE order_id IS NOT NULL
        AND BTRIM(order_id)=''
    ) AS blank_key,
    COUNT(*) FILTER (
      WHERE NULLIF(BTRIM(order_id),'') IS NULL
    ) AS semantic_missing_key
FROM dqdup_attempt
WHERE source_snapshot_id='source-W0-v1';
```

The fixture has **0** because all order IDs are valid. In production, quarantine `MISSING_BUSINESS_KEY` before computing uniqueness on normalized keys.

### 8.2. Normalization can cause collisions

For instance, `' O007 '` and `'O007'` may be the same order if the source contract specifies trimming ASCII spaces. However:

- `LOWER(order_id)` can merge two genuinely distinct IDs if the source is **case-sensitive**.
- Stripping accents or applying Unicode normalization can cause wrong merges.
- `COALESCE(order_id,'UNKNOWN')` merges records missing an ID into one fake key.
- Default `BTRIM` in PostgreSQL does not replace a complete Unicode normalization policy.

**Normalization must be versioned**, keeping the raw key, normalized key, and rule/collation version for RCA. Duplicate keys must be grounded in the business contract, not arbitrary heuristics.

### 8.3. COUNT(DISTINCT) and NULL

`COUNT(DISTINCT order_id)` ignores `NULL` for a single expression. Do not use it alone to measure completeness or claim there are no missing keys. For composite business keys, check requiredness of each component first and do not let aggregates over nullable tuples mislead you.

## 9. Exact Duplicate Is Not Entity Matching

Two event IDs sharing the same:

```text
tenant/source/order_id/event_kind
```

are an **exact business-key duplicate** under this lesson's contract. Yet two customers named:

```text
"Nguyễn Văn A" and "Nguyen Van A"
```

are only a **candidate entity match**. Entity matching requires normalization, token similarity, reference evidence, thresholds, and human review; `GROUP BY name` does not prove two people are the same person.

**Do not use SQL deduplication to merge customers or merchants merely because names, emails, or phone numbers look similar**, unless an authoritative key or an approved entity-resolution process exists.

## 10. Quality Specification of the Fixture

### 10.1. Input contract

```yaml
source_contract:
  dataset: order_event_attempts
  snapshot: source-W0-v1
  tenant: T1
  source: ORDER_API
  source_event_id_grain: tenant+source+event_id
  delivery_id_grain: tenant+source+delivery_id
  business_grain: tenant+source+order_id+event_kind
  event_kind: SALE_CONFIRMED
  amount_unit: VND minor
  source_version: 1
  manifest:
    expected_unique_source_events: 15
    expected_partitions: {P0: 8, P1: 7}
    closed_verified: true
    source_cutoff_utc: 2026-12-10T10:16:00Z
  retry_policy:
    same_event_same_fingerprint_and_typed_payload: benign
    same_event_conflicting_payload_without_revision: BLOCK
  business_duplicate_policy:
    distinct_event_ids_same_business_key: quarantine_all
    authorized_correction_without_proof: not_allowed
```

This is a **learning example**, not a legal SLA. If the business truly permits multiple `SALE_CONFIRMED` events for the same order (e.g., partial fulfillment), **the key must change** to include installment/line/event subtype, rather than trying to “fix” the issue with `DISTINCT`.

### 10.2. Output contract

```text
source receipt:
  expected unique = 15
  observed unique = 14
  source gap = 1 by manifest count

identity validation:
  benign retry IDs = 3
  conflicting IDs = 1 (E009)

business uniqueness among stable identities:
  stable events = 13
  business groups = 11
  duplicate groups = 2
  ambiguous affected events = 4

decisions:
  accepted = 9
  quarantine = 5 (1 conflict + 4 ambiguous)
  raw→decision key parity = PASS

accepted fact candidate:
  events = 9
  sum amount_minor VND = 52000
  accepted→fact key/value parity = PASS

Finance full-settlement readiness:
  BLOCK because source gap and unresolved duplicates/conflict
```

**An accepted fact parity PASS result** only proves the **9 accepted events** were materialized correctly; it does not prove all 15 expected events are complete or that the source has no remaining defects.

## 11. PostgreSQL 15+: Schema for Manifest and Attempts

The SQL statements from here onward only use **tables prefixed with `dqdup_*` in a test environment**. Run them in order from DDL to seed, profiling, decisions, fact, and reconciliation. Do not run these write statements on production.

### 11.1. Independent expected manifest

```sql
CREATE TABLE dqdup_manifest (
    source_snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    part_id TEXT NOT NULL,
    expected_unique BIGINT NOT NULL,
    manifest_closed BOOLEAN NOT NULL,
    manifest_verified BOOLEAN NOT NULL,
    source_cutoff TIMESTAMPTZ NOT NULL,
    manifest_ref TEXT NOT NULL,
    PRIMARY KEY (
      source_snapshot_id,tenant_id,source_system,part_id
    ),
    CHECK (expected_unique>=0)
);
```

**The manifest** serves as evidence of the expected number of unique event IDs per partition. It **does not contain the full expected ID set** in this fixture. Thus we know missing count=1 in P1, but **cannot deduce exactly which event ID has not arrived**.

### 11.2. Table of all delivery attempts

```sql
CREATE TABLE dqdup_attempt (
    source_snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    delivery_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    part_id TEXT NOT NULL,
    order_id TEXT,
    event_kind TEXT,
    event_version INTEGER NOT NULL,
    amount_minor NUMERIC(20,0),
    currency_code TEXT,
    event_at TIMESTAMPTZ,
    received_at TIMESTAMPTZ NOT NULL,
    payload_fingerprint TEXT NOT NULL,
    PRIMARY KEY (
      source_snapshot_id,tenant_id,source_system,delivery_id
    ),
    CHECK (event_version>0),
    CHECK (BTRIM(delivery_id)<>''),
    CHECK (BTRIM(event_id)<>'')
);
```

Why is `event_id NOT NULL` while `order_id` is nullable? This table assumes the receiver already extracted the **source event identity** from the delivery envelope; keeping `order_id` nullable allows detecting missing business keys. If `event_id` is actually missing, the message must be retained in a **landing/quarantine envelope keyed by delivery_id** with reason `MISSING_EVENT_ID`; never silently drop it because it fails to insert into a keyed stage table.

**Fingerprint** represents the payload digest; the fixture uses labels like `hash-E009-v1`, rather than a cryptographic hash computed from raw bytes. Production requires a real checksum/fingerprint, typed-field comparison, and a correction protocol to avoid false confidence or serialization collisions/drift.

### 11.3. Decisions and accepted facts

```sql
CREATE TABLE dqdup_decision (
    source_snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    disposition TEXT NOT NULL,
    reason_code TEXT,
    rule_version TEXT NOT NULL,
    decided_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
      source_snapshot_id,tenant_id,source_system,event_id
    ),
    CHECK (
      disposition IN ('ACCEPTED','QUARANTINED')
    ),
    CHECK (
      (disposition='ACCEPTED' AND reason_code IS NULL)
      OR
      (disposition='QUARANTINED' AND reason_code IS NOT NULL)
    )
);

CREATE TABLE dqdup_fact (
    source_snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    event_kind TEXT NOT NULL,
    amount_minor NUMERIC(20,0) NOT NULL,
    currency_code TEXT NOT NULL,
    publication_revision BIGINT NOT NULL,
    PRIMARY KEY (
      source_snapshot_id,tenant_id,source_system,event_id
    ),
    UNIQUE (
      source_snapshot_id,tenant_id,source_system,
      order_id,event_kind
    ),
    CHECK (publication_revision>0),
    CHECK (BTRIM(order_id)<>''),
    CHECK (BTRIM(event_kind)<>'')
);
```

The unique constraint on accepted `order_id,event_kind` acts as **defense in depth for the fixture and snapshot**, but **does not replace full-stream uniqueness**. If two snapshots with the same business key are published at two different times, each snapshot can still satisfy local uniqueness; a separate **global/consumer ledger** is required.

## 12. PostgreSQL: Seed Manifest with 15 Expected Unique Events

```sql
INSERT INTO dqdup_manifest (
    source_snapshot_id,tenant_id,source_system,
    part_id,expected_unique,
    manifest_closed,manifest_verified,
    source_cutoff,manifest_ref
)
VALUES
('source-W0-v1','T1','ORDER_API',
 'P0',8,TRUE,TRUE,
 '2026-12-10T10:16:00Z','manifest-W0-v1'),
('source-W0-v1','T1','ORDER_API',
 'P1',7,TRUE,TRUE,
 '2026-12-10T10:16:00Z','manifest-W0-v1');
```

Each partition manifest is verified. If the manifest is not yet verified, do not conclude FINAL completeness from the number 15 in the demo; the proper status is `UNKNOWN_MANIFEST` until authoritative evidence arrives.

## 13. PostgreSQL: Seed 14 First Delivery Attempts

```sql
INSERT INTO dqdup_attempt (
    source_snapshot_id,tenant_id,source_system,
    delivery_id,event_id,part_id,order_id,
    event_kind,event_version,amount_minor,
    currency_code,event_at,received_at,
    payload_fingerprint
)
SELECT
    'source-W0-v1','T1','ORDER_API',
    'D'||LPAD(i::TEXT,3,'0'),
    'E'||LPAD(i::TEXT,3,'0'),
    CASE WHEN i<=8 THEN 'P0' ELSE 'P1' END,
    CASE
      WHEN i=13 THEN 'O007'
      WHEN i=14 THEN 'O010'
      ELSE 'O'||LPAD(i::TEXT,3,'0')
    END,
    'SALE_CONFIRMED',
    1,
    (i*1000)::NUMERIC(20,0),
    'VND',
    TIMESTAMPTZ '2026-12-10T10:00:00Z'
      + i*INTERVAL '20 seconds',
    TIMESTAMPTZ '2026-12-10T10:12:00Z'
      + i*INTERVAL '1 second',
    'hash-E'||LPAD(i::TEXT,3,'0')||'-v1'
FROM GENERATE_SERIES(1,14) AS g(i);
```

After inserting these 14 rows, there are 14 distinct `event_id` values and **12 distinct business groups** (O007 and O010 each have two events). Both event timestamps and received timestamps fall within the assumed window/cutoff; the source snapshot is treated as immutable.

### 13.1. Do not collapse E007/E013 using `ORDER BY received_at`

E013 has the same `order_id='O007'` but amount 13,000, whereas E007 has amount 7,000. The fact that E013 was received later does not prove it supersedes E007. If the source sends a valid correction, it must include **source_event_version, supersedes identity, effective order, and authorization**, never inferred from ingest timestamp.

## 14. PostgreSQL: Seed 3 Benign Retries and 1 Conflict

```sql
INSERT INTO dqdup_attempt (
    source_snapshot_id,tenant_id,source_system,
    delivery_id,event_id,part_id,order_id,
    event_kind,event_version,amount_minor,
    currency_code,event_at,received_at,
    payload_fingerprint
)
SELECT
    source_snapshot_id,tenant_id,source_system,
    'R'||SUBSTRING(event_id FROM 2),
    event_id,part_id,order_id,
    event_kind,event_version,
    CASE
      WHEN event_id='E009'
        THEN 9500::NUMERIC(20,0)
      ELSE amount_minor
    END,
    currency_code,event_at,
    TIMESTAMPTZ '2026-12-10T10:13:00Z'
      + SUBSTRING(event_id FROM 2)::INT
        * INTERVAL '1 second',
    CASE
      WHEN event_id='E009'
        THEN 'hash-E009-v2'
      ELSE payload_fingerprint
    END
FROM dqdup_attempt
WHERE source_snapshot_id='source-W0-v1'
  AND delivery_id IN ('D002','D004','D009','D012');
```

Resulting **18 attempts**:

- E002: D002/R002, same order/amount/currency/version/hash.
- E004: D004/R004, same payload.
- E012: D012/R012, same payload.
- E009: D009=9,000 VND/hash v1; R009=9,500 VND/hash v2 **within the same event_version 1**.

**Do not treat `hash-E009-v2` as a valid correction merely because the label contains “v2”**. A fingerprint name is not the source of truth for source revisions; `event_version` is still 1 and a supersedes protocol is absent. E009 must be blocked as `PAYLOAD_CONFLICT`.

### 14.1. Quick check on attempts and unique source event identities

```sql
SELECT
    COUNT(*) AS delivery_attempts,
    COUNT(DISTINCT (
      tenant_id,source_system,event_id
    )) AS source_event_ids,
    COUNT(*)-
      COUNT(DISTINCT (
        tenant_id,source_system,event_id
      )) AS extra_attempts
FROM dqdup_attempt
WHERE source_snapshot_id='source-W0-v1'
  AND received_at<=
    TIMESTAMPTZ '2026-12-10T10:16:00Z';
```

Expected:

```text
delivery_attempts = 18
source_event_ids  = 14
extra_attempts    = 4
```

In the fixture, `tenant_id,source_system,event_id` are all non-null, so `COUNT(DISTINCT (tuple))` is semantically valid. In production with nullable keys, **check requiredness first**; never use distinct counts as source truth for rows missing identity.

## 15. Layer 1: GROUP BY event_id Checking Same Identity

A `HAVING COUNT(*)>1` query on source identity finds event IDs with multiple attempts:

```sql
SELECT
    tenant_id,source_system,event_id,
    COUNT(*) AS attempts,
    COUNT(DISTINCT payload_fingerprint)
      AS fingerprints,
    COUNT(DISTINCT (
      part_id,order_id,event_kind,
      event_version,amount_minor,currency_code,event_at
    )) AS typed_payload_variants,
    ARRAY_AGG(delivery_id ORDER BY received_at,delivery_id)
      AS delivery_ids,
    MIN(received_at) AS first_received_at,
    MAX(received_at) AS last_received_at
FROM dqdup_attempt
WHERE source_snapshot_id='source-W0-v1'
GROUP BY tenant_id,source_system,event_id
HAVING COUNT(*)>1
ORDER BY event_id;
```

Expected:

| Event ID | Attempts | Fingerprints | Typed variants | Type |
|---|---:|---:|---:|---|
| E002 | 2 | 1 | 1 | Benign retry |
| E004 | 2 | 1 | 1 | Benign retry |
| E009 | 2 | **2** | **2** | **PAYLOAD_CONFLICT** |
| E012 | 2 | 1 | 1 | Benign retry |

### 15.1. Why check both fingerprint and typed payload?

- Different hashes may reflect different serialization or fields; investigate.
- Identical hashes **are not absolute proof** if canonicalization or cryptography lacks sufficient assurance.
- The typed payload must include relevant authoritative fields: order ID, kind, version, amount, currency, event time, and reference version if any.
- Transport metadata such as `received_at` or `delivery_id` **are allowed to differ** across retries and are not part of semantic payload equality.
- If the source has a correction protocol, different versions can be **valid history**, though not within a single immutable identity/version.

**A rule that “only compares payload_hash” is insufficient to evaluate business conditions; a rule that “only compares amount” is also insufficient.**

### 15.2. Classifying retry vs conflict using HAVING FILTER

```sql
WITH event_groups AS (
    SELECT
      tenant_id,source_system,event_id,
      COUNT(*) AS attempts,
      COUNT(DISTINCT payload_fingerprint)
        AS fingerprints,
      COUNT(DISTINCT (
        part_id,order_id,event_kind,
        event_version,amount_minor,currency_code,event_at
      )) AS typed_versions
    FROM dqdup_attempt
    WHERE source_snapshot_id='source-W0-v1'
    GROUP BY tenant_id,source_system,event_id
)
SELECT
  COUNT(*) FILTER (
    WHERE attempts>1
      AND fingerprints=1
      AND typed_versions=1
  ) AS benign_retry_event_ids,
  COUNT(*) FILTER (
    WHERE fingerprints>1 OR typed_versions>1
  ) AS conflicting_event_ids,
  SUM(attempts-1) AS extra_attempts
FROM event_groups;
```

Expected **3 benign event IDs, 1 conflict event ID, 4 extra attempts**.

**Do not lump all extra attempts into “source business duplicate”**. The receiver needs to retain delivery ACK/retry evidence to verify idempotent processing.

## 16. Creating a Conflict-Checked Canonical Event Profile View

An event-level profile keeps **one row per event ID**, without **silently accepting** conflicting versions. Representative values are only used for **non-conflicting** events. For conflicting events, the `MIN(...)` columns in the view are **auxiliary values for classification**, never to be published.

```sql
CREATE VIEW dqdup_event_profile AS
WITH g AS (
  SELECT
    source_snapshot_id,tenant_id,source_system,event_id,
    MIN(part_id) AS part_id,
    MIN(order_id) AS order_id,
    MIN(event_kind) AS event_kind,
    MIN(amount_minor) AS amount_minor,
    MIN(currency_code) AS currency_code,
    MIN(event_version) AS event_version,
    COUNT(*) AS attempts,
    COUNT(DISTINCT part_id) AS partitions_seen,
    COUNT(DISTINCT payload_fingerprint) AS fingerprints,
    COUNT(DISTINCT (
      order_id,event_kind,event_version,
      amount_minor,currency_code,event_at
    )) AS typed_payloads
  FROM dqdup_attempt
  WHERE source_snapshot_id='source-W0-v1'
  GROUP BY
    source_snapshot_id,tenant_id,
    source_system,event_id
)
SELECT
  g.*,
  NULLIF(BTRIM(order_id),'') AS order_key,
  (
    partitions_seen>1
    OR fingerprints>1
    OR typed_payloads>1
  ) AS identity_conflict
FROM g;
```

All events have `attempts≥1`; E009 has `identity_conflict=TRUE`. If the event key is missing, upstream landing/quarantine must hold the message and block canonicalization; the fixture table already assumes non-null event IDs.

### 16.1. Inspect the view

```sql
SELECT
  event_id,order_key,attempts,
  fingerprints,typed_payloads,
  identity_conflict
FROM dqdup_event_profile
ORDER BY event_id;
```

The result has **14 rows**. E002/E004/E012 have attempts=2, fingerprints=1, typed_payloads=1, conflict=FALSE. E009 has attempts=2, fingerprints=2, typed_payloads=2, conflict=TRUE. The remaining ten events have attempts=1.

### 16.2. Why not use SELECT DISTINCT on all columns?

`SELECT DISTINCT *` on delivery attempts still retains D002/R002 because `delivery_id`/`received_at` differ. If you drop those columns and apply DISTINCT on event ID **and amount**, E009 still produces two rows. If you apply DISTINCT **only on event ID**, E009 looks “clean” while **hiding the payload conflict**.

The proper order is: **count/check all attempts → classify same-ID conflicts → canonicalize only non-conflicting events**.

## 17. Layer 2: GROUP BY Business Key on Stable Events

Only **non-conflicting** event IDs with complete business keys are passed into business-key uniqueness checking:

```sql
CREATE VIEW dqdup_business_profile AS
SELECT
    source_snapshot_id,tenant_id,source_system,
    order_key,event_kind,
    COUNT(*) AS distinct_event_ids,
    ARRAY_AGG(event_id ORDER BY event_id)
      AS event_ids,
    MIN(amount_minor) AS min_amount_minor,
    MAX(amount_minor) AS max_amount_minor
FROM dqdup_event_profile
WHERE NOT identity_conflict
  AND order_key IS NOT NULL
  AND event_kind IS NOT NULL
GROUP BY
    source_snapshot_id,tenant_id,source_system,
    order_key,event_kind;
```

**One row in `dqdup_event_profile` = one distinct source event ID.** Therefore `COUNT(*)` in `dqdup_business_profile` counts **distinct stable event IDs**, not delivery attempts.

### 17.1. HAVING finds groups with ≥2 stable IDs

```sql
SELECT
    tenant_id,source_system,order_key,event_kind,
    COUNT(*) AS distinct_event_ids,
    ARRAY_AGG(event_id ORDER BY event_id)
      AS event_ids,
    MIN(amount_minor) AS min_amount,
    MAX(amount_minor) AS max_amount
FROM dqdup_event_profile
WHERE source_snapshot_id='source-W0-v1'
  AND NOT identity_conflict
  AND order_key IS NOT NULL
  AND event_kind IS NOT NULL
GROUP BY
    tenant_id,source_system,order_key,event_kind
HAVING COUNT(*)>1
ORDER BY order_key;
```

Expected:

```text
O007  2  {E007,E013}  min=7000   max=13000
O010  2  {E010,E014}  min=10000  max=14000
```

**These two groups have different amounts**, so they must not be called “exact duplicate payloads” or auto-merged without source authority.

### 17.2. Finding groups with value conflicts

```sql
SELECT
    order_key,event_kind,
    COUNT(*) AS events,
    COUNT(DISTINCT amount_minor)
      AS amount_variants,
    MIN(amount_minor) AS min_amount,
    MAX(amount_minor) AS max_amount
FROM dqdup_event_profile
WHERE source_snapshot_id='source-W0-v1'
  AND NOT identity_conflict
  AND order_key IS NOT NULL
  AND event_kind IS NOT NULL
GROUP BY order_key,event_kind
HAVING COUNT(*)>1
   AND COUNT(DISTINCT amount_minor)>1
ORDER BY order_key;
```

Expected **O007/O010**. If two events duplicate a business key **with the same amount**, they can still be business duplicates; **having the same amount does not prove two transactions are one**. The rule `HAVING COUNT(*)>1` remains primary; payload comparison only indicates the degree of conflict.

## 18. SQL: Computing Exact Duplicate Metrics from the Business Profile

```sql
SELECT
    COUNT(*) AS stable_business_groups,
    SUM(distinct_event_ids)
      AS stable_event_ids,
    COUNT(*) FILTER (
      WHERE distinct_event_ids>1
    ) AS duplicate_groups,
    COALESCE(
      SUM(distinct_event_ids) FILTER (
        WHERE distinct_event_ids>1
      ),0
    ) AS affected_events,
    COALESCE(
      SUM(distinct_event_ids-1) FILTER (
        WHERE distinct_event_ids>1
      ),0
    ) AS excess_events
FROM dqdup_business_profile
WHERE source_snapshot_id='source-W0-v1';
```

Expected:

```text
stable_business_groups = 11
stable_event_ids       = 13
duplicate_groups       = 2
affected_events        = 4
excess_events          = 2
```

### 18.1. Do not divide by denominators of a different grain

A quality scorecard should report:

```text
business_dup_group_rate      = 2/11  = 18.1818%
affected_stable_event_rate   = 4/13  = 30.7692%
excess_stable_event_rate     = 2/13  = 15.3846%
conflicted_event_rate        = 1/14  = 7.1429%
extra_attempt_share          = 4/18  = 22.2222%
```

Do not divide `duplicate_groups/18 attempts` and compare it against a target designed over `event IDs`; the units differ. If a rule applies only to `SALE_CONFIRMED`, the denominator must be the event count in that exact scope, not mixed with CANCELLED/REFUND.

### 18.2. Do not sum disjoint rates into a total failure count

The sets **business duplicate affected events** and **event-ID conflicted events** do not overlap in the fixture because we excluded conflicts first. However, in real sources, one event can both conflict and belong to a business-duplicate group on one of its attempts. **Do not assume `sum(metric counts)` = unique failed events**; use `COUNT(DISTINCT event_id)` over event failure evidence, or an event–rule association across all violations.

## 19. SQL: Producing One Classification Row per Source Event ID

We assign reasons in priority order:

1. `PAYLOAD_CONFLICT` for same event ID / different typed payload or hash.
2. `MISSING_BUSINESS_KEY` if order/event kind is incomplete.
3. `AMBIGUOUS_BUSINESS_DUPLICATE` if the group has more than one stable event ID.
4. `UNKNOWN_BUSINESS_PROFILE` if a group should exist but the join misses.
5. `ACCEPTED` if there are no errors.

```sql
CREATE VIEW dqdup_classified AS
SELECT
    p.source_snapshot_id,
    p.tenant_id,
    p.source_system,
    p.event_id,
    p.part_id,
    p.order_key,
    p.event_kind,
    p.amount_minor,
    p.currency_code,
    p.attempts,
    p.identity_conflict,
    COALESCE(b.distinct_event_ids,0)
      AS stable_business_group_size,
    CASE
      WHEN p.identity_conflict
        THEN 'PAYLOAD_CONFLICT'
      WHEN p.order_key IS NULL
        OR p.event_kind IS NULL
        THEN 'MISSING_BUSINESS_KEY'
      WHEN b.distinct_event_ids IS NULL
        THEN 'UNKNOWN_BUSINESS_PROFILE'
      WHEN b.distinct_event_ids>1
        THEN 'AMBIGUOUS_BUSINESS_DUPLICATE'
      ELSE NULL
    END AS primary_reason
FROM dqdup_event_profile p
LEFT JOIN dqdup_business_profile b
  ON b.source_snapshot_id=p.source_snapshot_id
 AND b.tenant_id=p.tenant_id
 AND b.source_system=p.source_system
 AND b.order_key=p.order_key
 AND b.event_kind=p.event_kind;
```

**Do not default to ACCEPTED when `b` unexpectedly fails to match.** `UNKNOWN_BUSINESS_PROFILE` must fail-closed in production; this reason code acts as a guard to catch bugs in the quality evaluator.

### 19.1. Classification results

```sql
SELECT
    COALESCE(primary_reason,'ACCEPTED') AS outcome,
    COUNT(*) AS distinct_source_event_ids
FROM dqdup_classified
GROUP BY 1
ORDER BY 1;
```

Expected:

```text
ACCEPTED                        9
AMBIGUOUS_BUSINESS_DUPLICATE    4
PAYLOAD_CONFLICT                1
TOTAL                          14
```

**O007 and O010 each quarantine both events.** E009 is quarantined for an event identity conflict, rather than arbitrarily keeping amount 9,000 or 9,500.

### 19.2. Listing the 9 accepted event IDs

```sql
SELECT
    event_id,order_key,amount_minor
FROM dqdup_classified
WHERE primary_reason IS NULL
ORDER BY event_id;
```

Expected:

```text
E001 O001  1000
E002 O002  2000
E003 O003  3000
E004 O004  4000
E005 O005  5000
E006 O006  6000
E008 O008  8000
E011 O011 11000
E012 O012 12000
```

Sum \(1+2+3+4+5+6+8+11+12=52\) thousand VND minor.

## 20. SQL: Preserving All Affected Keys and Reasons

### 20.1. Finding events needing review by business group

```sql
SELECT
    c.order_key,c.event_kind,
    c.event_id,c.amount_minor,
    c.primary_reason,
    b.event_ids AS affected_event_set
FROM dqdup_classified c
JOIN dqdup_business_profile b
  ON b.source_snapshot_id=c.source_snapshot_id
 AND b.tenant_id=c.tenant_id
 AND b.source_system=c.source_system
 AND b.order_key=c.order_key
 AND b.event_kind=c.event_kind
WHERE b.distinct_event_ids>1
ORDER BY c.order_key,c.event_id;
```

Expected E007/E013 and E010/E014, together with **each group's full set of event IDs**. When filing an RCA ticket, include the group key, count, min/max amount, source hash evidence, and owner in the case without copying raw payloads uncontrollably.

### 20.2. Finding conflicting attempts directly from raw

```sql
SELECT
    event_id,delivery_id,order_id,
    amount_minor,event_version,
    payload_fingerprint,received_at
FROM dqdup_attempt
WHERE source_snapshot_id='source-W0-v1'
  AND event_id IN (
    SELECT event_id
    FROM dqdup_event_profile
    WHERE identity_conflict
  )
ORDER BY event_id,received_at,delivery_id;
```

Expected D009 and R009 with **amount 9000 vs 9500**. **Do not** delete D009 from raw evidence when R009 is detected; both are evidence the source producer must explain.

### 20.3. Primary reason is not necessarily enough for all defects

If production allows an event to have both `MISSING_BUSINESS_KEY` and `INVALID_AMOUNT`, the `primary_reason` view only holds the highest-priority reason. Maintain an additional table `(snapshot,event_id,rule_id,rule_version,details,evidence_ref)` to store **all violations**, and a separate decision table to emit **one disposition per event**. Never sum rule-violation counts as unique failed events.

## 21. SQL: Recording Decisions and Preserving Source Events

```sql
INSERT INTO dqdup_decision (
    source_snapshot_id,tenant_id,source_system,
    event_id,disposition,reason_code,
    rule_version,decided_at
)
SELECT
    source_snapshot_id,tenant_id,source_system,
    event_id,
    CASE
      WHEN primary_reason IS NULL
        THEN 'ACCEPTED'
      ELSE 'QUARANTINED'
    END,
    primary_reason,
    'dq-unique-v1',
    TIMESTAMPTZ '2026-12-10T10:18:00Z'
FROM dqdup_classified;
```

In the demo, run this insert **only once**. Production requires source/run/version/evidence identities and idempotent write semantics; never use `ON CONFLICT DO NOTHING` to mask a `same-run ID / different source payload`.

### 21.1. Verify decision counts

```sql
SELECT
    COUNT(*) AS decision_events,
    COUNT(*) FILTER (
      WHERE disposition='ACCEPTED'
    ) AS accepted,
    COUNT(*) FILTER (
      WHERE disposition='QUARANTINED'
    ) AS quarantined,
    COUNT(*) FILTER (
      WHERE reason_code='PAYLOAD_CONFLICT'
    ) AS id_conflicts,
    COUNT(*) FILTER (
      WHERE reason_code='AMBIGUOUS_BUSINESS_DUPLICATE'
    ) AS business_ambiguous
FROM dqdup_decision
WHERE source_snapshot_id='source-W0-v1';
```

Expected:

```text
decision_events  = 14
accepted         = 9
quarantined      = 5
id_conflicts     = 1
business_ambiguous = 4
```

**Having decided 14/14 observed events** does not mean the source delivered all 15 expected events.

### 21.2. Raw event key→decision key parity

```sql
WITH raw_ids AS (
  SELECT
    source_snapshot_id,tenant_id,
    source_system,event_id
  FROM dqdup_event_profile
),
decision_ids AS (
  SELECT
    source_snapshot_id,tenant_id,
    source_system,event_id
  FROM dqdup_decision
),
diff AS (
  SELECT CASE
      WHEN r.event_id IS NULL
        THEN 'DECISION_WITHOUT_RAW'
      WHEN d.event_id IS NULL
        THEN 'RAW_WITHOUT_DECISION'
      ELSE 'MATCH'
    END AS result
  FROM raw_ids r
  FULL OUTER JOIN decision_ids d
    ON d.source_snapshot_id=r.source_snapshot_id
   AND d.tenant_id=r.tenant_id
   AND d.source_system=r.source_system
   AND d.event_id=r.event_id
)
SELECT result,COUNT(*) AS event_ids
FROM diff GROUP BY result ORDER BY result;
```

Expected only **MATCH=14**. Checking `COUNT(decision)=COUNT(raw)` is insufficient because one missing key and one extra key can cancel each other out.

## 22. SQL: Accepted-Only Facts with Two Uniqueness Constraints

The fixture **fact** table must have one row per accepted source event and one row per business key in scope. Attempting to insert both E007 and E013 into fact triggers the unique business key constraint to stop certain failure modes, but **does not guarantee provenance**, so a quality gate must run beforehand.

```sql
INSERT INTO dqdup_fact (
    source_snapshot_id,tenant_id,source_system,
    event_id,order_id,event_kind,
    amount_minor,currency_code,publication_revision
)
SELECT
    c.source_snapshot_id,c.tenant_id,
    c.source_system,c.event_id,
    c.order_key,c.event_kind,
    c.amount_minor,c.currency_code,1
FROM dqdup_classified c
JOIN dqdup_decision d
  ON d.source_snapshot_id=c.source_snapshot_id
 AND d.tenant_id=c.tenant_id
 AND d.source_system=c.source_system
 AND d.event_id=c.event_id
WHERE d.disposition='ACCEPTED'
  AND c.primary_reason IS NULL;
```

Expected **9 fact candidate rows**, no duplicate business key. In production, transaction/outbox/revision/consumer ACL control publication; **having rows in the fact table does not mean Finance is allowed to settle**.

### 22.1. Check duplicate business keys directly on fact

```sql
SELECT
    tenant_id,source_system,
    order_id,event_kind,
    COUNT(*) AS fact_rows
FROM dqdup_fact
WHERE source_snapshot_id='source-W0-v1'
GROUP BY tenant_id,source_system,order_id,event_kind
HAVING COUNT(*)>1;
```

Expected **zero rows**. The unique constraint prevented this defect **within the snapshot**, yet the query remains useful when auditing systems/warehouses lacking constraints or reconciling across layers.

### 22.2. Check count and total by currency

```sql
SELECT
    currency_code,
    COUNT(*) AS accepted_fact_events,
    SUM(amount_minor) AS amount_minor_total
FROM dqdup_fact
WHERE source_snapshot_id='source-W0-v1'
GROUP BY currency_code;
```

Expected:

```text
VND   9   52000
```

This is the **sum of the 9 accepted facts**, not the authoritative total of the 15 source expected events. One quarantined event E009 has two amounts; raw attempts cannot be summed for settlement.

## 23. SQL: Accepted→Fact Exact Key/Value Reconciliation

`COUNT(*)` and `SUM(amount)` can still match even when keys differ or errors offset each other. Use a full outer comparison on the **same approved snapshot/revision**:

```sql
WITH accepted AS (
  SELECT
    c.source_snapshot_id,
    c.tenant_id,c.source_system,
    c.event_id,c.order_key AS order_id,
    c.event_kind,c.amount_minor,
    c.currency_code
  FROM dqdup_classified c
  JOIN dqdup_decision d
    ON d.source_snapshot_id=c.source_snapshot_id
   AND d.tenant_id=c.tenant_id
   AND d.source_system=c.source_system
   AND d.event_id=c.event_id
  WHERE d.disposition='ACCEPTED'
    AND c.primary_reason IS NULL
),
facts AS (
  SELECT
    source_snapshot_id,tenant_id,source_system,
    event_id,order_id,event_kind,
    amount_minor,currency_code
  FROM dqdup_fact
),
diff AS (
  SELECT
    COALESCE(a.event_id,f.event_id) AS event_id,
    CASE
      WHEN a.event_id IS NULL
        THEN 'EXTRA_FACT_KEY'
      WHEN f.event_id IS NULL
        THEN 'MISSING_FACT_KEY'
      WHEN a.order_id IS DISTINCT FROM f.order_id
        OR a.event_kind IS DISTINCT FROM f.event_kind
        OR a.amount_minor IS DISTINCT FROM f.amount_minor
        OR a.currency_code IS DISTINCT FROM f.currency_code
        THEN 'VALUE_OR_BUSINESS_KEY_MISMATCH'
      ELSE 'MATCH'
    END AS parity_result
  FROM accepted a
  FULL OUTER JOIN facts f
    ON a.source_snapshot_id=f.source_snapshot_id
   AND a.tenant_id=f.tenant_id
   AND a.source_system=f.source_system
   AND a.event_id=f.event_id
)
SELECT parity_result,COUNT(*) AS event_ids
FROM diff
GROUP BY parity_result
ORDER BY parity_result;
```

Expected **MATCH=9**, with zero missing/extra/value mismatches. `IS DISTINCT FROM` detects cases where one side is nullable, unlike `<>` which evaluates to UNKNOWN. Because accepted facts require non-null business keys and amounts, requiredness gates must run before comparison.

### 23.1. Do not drop event ID from the parity join

If you join accepted and facts only on `order_id`, a row with a swapped source event ID but the same business key could **falsely match**. Parity must verify **event identity** first and then compare business key/amount/currency, never joining solely on the business identifier.

## 24. SQL: Source Completeness Independent of Duplicates

The verified source manifest expects:

```text
P0 expected unique source event IDs = 8
P1 expected unique source event IDs = 7
GLOBAL = 15
```

Raw attempts contain multiple retries, yet distinct event IDs are:

```text
P0 observed unique = 8
P1 observed unique = 6
GLOBAL = 14
```

### 24.1. Manifest→observed per partition

```sql
WITH observed AS (
  SELECT
    source_snapshot_id,tenant_id,source_system,
    part_id,
    COUNT(*) AS observed_unique_event_ids
  FROM dqdup_event_profile
  GROUP BY
    source_snapshot_id,tenant_id,source_system,part_id
)
SELECT
    m.part_id,m.expected_unique,
    COALESCE(o.observed_unique_event_ids,0)
      AS observed_unique,
    m.expected_unique-
      COALESCE(o.observed_unique_event_ids,0)
      AS missing_count,
    CASE
      WHEN m.manifest_closed AND m.manifest_verified
        THEN COALESCE(o.observed_unique_event_ids,0)::NUMERIC
          / NULLIF(m.expected_unique,0)
      ELSE NULL
    END AS receipt_coverage,
    CASE
      WHEN NOT m.manifest_closed OR NOT m.manifest_verified
        THEN 'UNKNOWN_MANIFEST'
      WHEN m.expected_unique=0
        THEN 'ZERO_EXPECTED_REQUIRES_POLICY'
      WHEN m.expected_unique<>
        COALESCE(o.observed_unique_event_ids,0)
        THEN 'BLOCK_SOURCE_GAP_OR_EXTRA'
      ELSE 'PASS_COUNT'
    END AS source_gate
FROM dqdup_manifest m
LEFT JOIN observed o
  ON o.source_snapshot_id=m.source_snapshot_id
 AND o.tenant_id=m.tenant_id
 AND o.source_system=m.source_system
 AND o.part_id=m.part_id
WHERE m.source_snapshot_id='source-W0-v1'
ORDER BY m.part_id;
```

Expected:

```text
P0 expected 8, observed 8, gap 0, 100%, PASS_COUNT
P1 expected 7, observed 6, gap 1, 85.7143%, BLOCK
```

Global `14/15≈93.3333%`, not yet passing Finance full-source. **Do not equate source missing count=1 with duplicate excess=2**: they are distinct population/identity issues. Never delete two duplicate events to make raw count match expected count.

### 24.2. Partition missing from both manifest and raw

The `LEFT JOIN` catches partitions **present in the verified manifest**, but does not automatically detect a partition **the source should have declared yet omitted from the manifest**. Production requires a source inventory independent of the manifest and bidirectional reconciliation `required partitions↔manifest↔raw`. If expected=0 and observed=0, `0/0` must not default to 100%; it requires `EMPTY_VALID` backed by evidence/policy.

### 24.3. Do not fabricate a missing ID

The manifest here only provides **expected count P1=7**. We have 6 observed IDs in P1 without knowing the seventh ID. Never synthesize E015 or estimate amount/quality for an unreceived event.

## 25. SQL: Keeping Metrics and Evidence with the Right Denominator

A dashboard should separate:

| Metric | Numerator | Denominator | Result |
|---|---|---:|---|
| Source receipt coverage | 14 observed IDs | 15 verified expected IDs | **93.3333%** |
| Duplicate attempt share | 4 extra attempts | 18 attempts | **22.2222%** |
| Benign retry event IDs | 3 | 14 observed IDs | **21.4286%** |
| Conflicting event ID rate | 1 | 14 observed IDs | **7.1429%** |
| Duplicate business group rate | 2 | 11 stable business groups | **18.1818%** |
| Affected stable event rate | 4 | 13 stable events | **30.7692%** |
| Excess stable event rate | 2 | 13 stable events | **15.3846%** |
| Decision coverage | 14 decision IDs | 14 observed event IDs | **100%** |
| Quarantine unique-event rate | 5 | 14 observed event IDs | **35.7143%** |
| Accepted share of observed | 9 | 14 observed event IDs | **64.2857%** |
| Accepted share of expected | 9 | 15 expected source IDs | **60%** |
| Accepted→fact parity | 9 matching keys | 9 accepted | **PASS** |

**Do not call benign retries “duplicate data to delete” if the receiver is already idempotent**. However, retry rates should still be monitored because a sudden spike can signal source or connectivity issues.

### 25.1. Do not count failed rows by number of rule violations

If E009 both has a conflicting payload and belongs to a duplicate group on an attempt, a rule engine might emit **two violation records for one event**. Quarantine unique rate must still count `COUNT(DISTINCT event_id)`, not sum two rule-violation occurrences.

### 25.2. Versioned metric manifest

```yaml
metric:
  id: dq.business_duplicate_affected_rate
  version: v1
  dataset: order_event_attempts
  source_snapshot: source-W0-v1
  tenant: T1
  source: ORDER_API
  source_window_utc: "[10:00Z,10:10Z)"
  event_identity: tenant+source+event_id
  business_key:
    - tenant
    - source
    - normalized_order_id
    - event_kind
  source_profile: only identity-nonconflicting events
  numerator: stable events in business key groups of size > 1
  denominator: all stable events with valid business keys
  value: 4/13
  measurement_status: FINAL
  rule_version: dq-unique-v1
  evidence_ref: restricted://dq/duplicate-W0-v1
```

**The denominator excludes E009** because its identity is inconsistent; report a **separate conflict metric** so errors are not hidden. If the dashboard omits the excluded scope, a 4/13 rate is easily misread as “only four events have problems”.

## 26. ROW_NUMBER: Investigation Aid, Not a Verdict

`ROW_NUMBER() OVER (PARTITION BY ... ORDER BY ...)` is useful for inspecting first/second attempts:

```sql
SELECT
    event_id,delivery_id,received_at,
    amount_minor,payload_fingerprint,
    ROW_NUMBER() OVER (
      PARTITION BY
        source_snapshot_id,tenant_id,source_system,event_id
      ORDER BY received_at,delivery_id
    ) AS arrival_rank
FROM dqdup_attempt
WHERE source_snapshot_id='source-W0-v1'
ORDER BY event_id,arrival_rank;
```

For E009, D009 gets rank 1 and R009 gets rank 2. **Rank 1 does not mean correct**. If an order ID is shared across distinct event IDs, `ROW_NUMBER() PARTITION BY order_id` will **keep one and drop one** despite different amounts; that is an unauthorized business action.

### 26.1. When is selecting a canonical winner allowed?

Only when an **authoritative policy** exists, for example:

- The source sends `correction_version` with a verified monotonic sequence.
- Each correction records `supersedes_event_id`/revision link and effective time.
- The producer confirms valid correction/cancel semantics.
- The Data Owner approves a deterministic tie-break rule.
- Full lineage of old and new versions is retained.
- Affected facts are restated with versioning and consumer notification.
- Conflicting, reordered, or missing versions still fail-closed.

Then `ROW_NUMBER ORDER BY source_version DESC, authoritative_sequence DESC` can be **one part** of the implementation. Never substitute `ORDER BY received_at DESC` when late delivery or clock skew does not indicate which version is authoritative.

## 27. DISTINCT and ON CONFLICT Are Not Defect-Removal Tools

### 27.1. SELECT DISTINCT can hide the exact place to inspect

```sql
SELECT DISTINCT
    tenant_id,source_system,order_id,event_kind
FROM dqdup_attempt
WHERE source_snapshot_id='source-W0-v1';
```

This returns **12 business-key groups**, but loses **group member counts, payload variants, and event IDs**. Writing this result into facts merges O007/O010 without knowing which amount is right. **Projection DISTINCT** suits a set of labels/candidates, not an authoritative deduplication decision.

### 27.2. INSERT ... ON CONFLICT DO NOTHING

A sink running:

```sql
INSERT INTO some_fact (...)
VALUES (...)
ON CONFLICT DO NOTHING;
```

may avoid unique-constraint exceptions, yet it does not prove new data matches existing data. If a new event carries a different amount when the business key already exists, `DO NOTHING` **swallows the conflict**, making the source think delivery succeeded. You need **checksum/evidence comparison, explicit conflict status, incidents**, and a transaction/revision policy.

### 27.3. DELETE duplicate rows by arbitrary ranking

```sql
-- Never apply on real data:
-- DELETE all rows where ROW_NUMBER() > 1
```

This action is **irreversible without a raw archive/audit**; it can easily delete the higher-authority event and break replay. Design should favor **immutable attempts + versioned decisions + accepted-only projections**.

## 28. Timeliness, CDC, and Cross-Batch Duplicates

### 28.1. Window uniqueness vs global uniqueness

Suppose O007 appears in W0 and repeats in W1. The query:

```sql
GROUP BY source_snapshot_id,tenant_id,order_id
HAVING COUNT(*)>1
```

may show **zero duplicate groups** because each snapshot has one O007. If the business contract requires only one SALE_CONFIRMED **across all history**, it must be checked against a **global canonical ledger** or indexed state with appropriate retention, not merely per batch.

### 28.2. Late events

A late event whose event time belongs to W0 but arrives during W1:

- Measure **on-time receipt** against the W0 cutoff; do not rewrite SLA history.
- Assign the event to the proper business window under the event-time policy.
- Check uniqueness against the **existing global key ledger**, not only “new rows”.
- On conflict, quarantine and open an incident; never publish a duplicate.
- On an approved correction, create a revision, invalidate derived metrics, and restate if needed.

### 28.3. Is a CDC update a duplicate or a version?

The same `order_id` across INSERT/UPDATE/DELETE can represent the **normal lifecycle** of an entity. If the grain is **CDC change events**, the key may be `source_transaction_id + log_sequence`; multiple records for one order are valid.

If the grain is **current order snapshot**, materialize the latest **approved** state using source-authoritative ordering. If the grain is **SALE_CONFIRMED event**, the business invariant may be one confirmation per order. **Do not apply a snapshot table's GROUP BY to a change log and conclude every update is a duplicate.**

### 28.4. Replayed source corrections

When a source issues a correction:

```text
old event ID / version / amount
  → correction link, authorized sequence
  → invalidate affected prior decisions
  → rerun exact identity + business key gates
  → compare accepted facts
  → publish revision if consumer approves
  → retain original audit/incident history
```

A valid correction may shrink a duplicate group, yet **does not alter historical observation results at cutoff**. Report **on-time vs eventual correctness** separately.

## 29. Concurrent Writes and Database Constraints

An error-prone pattern:

```text
Worker A: SELECT COUNT(*) WHERE business_key=K → 0
Worker B: SELECT COUNT(*) WHERE business_key=K → 0
Worker A: INSERT fact(K)  → success
Worker B: INSERT fact(K)  → success without a constraint
```

Both workers “already checked” yet both create duplicates. Therefore, **a pre-insert SELECT check does not replace a unique constraint/transaction**.

### 29.1. Coordinating two layers

1. **Quality gate**: check source identity, manifest, normalized business group, and authorization.
2. **Database constraint**: enforce unique accepted business keys within the scope/ledger.
3. **Transaction/retry protocol**: atomic publish, explicit conflict handling, idempotent run keys.
4. **Audit**: every rejected write records `reason_code + source evidence`, never silently dropped.

### 29.2. Scope of UNIQUE matters critically

The `dqdup_fact` fixture has `UNIQUE(snapshot,tenant,source,order_id,event_kind)`. If the contract requires global uniqueness across all snapshots, you need a **registry table** keyed by `(tenant,source,order_id,event_kind)` excluding snapshot, or an equivalent design with authority/version semantics. Do not add global uniqueness mechanically if partial shipments or legitimate repeated events are allowed.

### 29.3. PostgreSQL NULLs in UNIQUE

A default PostgreSQL unique constraint allows multiple `NULL` values in nullable columns. PostgreSQL 15+ supports `UNIQUE NULLS NOT DISTINCT`, but that **does not make a missing key a valid business identity**. For accepted facts, required keys should have explicit `NOT NULL`/nonblank rules.

## 30. Indexes and Performance of GROUP BY/HAVING

A query over hundreds of millions of attempts can incur:

- full scans reading raw data;
- sorting or hash aggregation on event ID and business key;
- memory for distinct/aggregation state;
- spilling to temp disk;
- network shuffles when running distributed;
- skew from “hot” keys or all `NULL`s collapsing together;
- cardinality misestimation and join fan-out;
- repeated scans if each rule runs separately.

### 30.1. Indexing for the access pattern

Example index for lookups by source snapshot and event identity:

```sql
CREATE INDEX dqdup_attempt_event_lookup_idx
ON dqdup_attempt (
  source_snapshot_id,tenant_id,source_system,event_id
);
```

Indexes help certain lookup/grouping patterns, yet **do not guarantee the planner will use an index** when scanning an entire snapshot; each index adds write overhead and storage. If business-key lookups are frequent, consider an index on normalized keys under the **source normalization policy**:

```sql
CREATE INDEX dqdup_attempt_business_lookup_idx
ON dqdup_attempt (
  source_snapshot_id,tenant_id,source_system,
  order_id,event_kind
);
```

In the fixture, order IDs are already canonical; in real systems, consistent normalization, expression/generated columns, and benchmarking are required. Do not index every key variant unnecessarily.

### 30.2. Using EXPLAIN properly

```sql
EXPLAIN (
    ANALYZE,
    BUFFERS,
    VERBOSE
)
SELECT
    tenant_id,source_system,order_id,event_kind,
    COUNT(DISTINCT event_id) AS event_ids
FROM dqdup_attempt
WHERE source_snapshot_id='source-W0-v1'
GROUP BY tenant_id,source_system,order_id,event_kind
HAVING COUNT(DISTINCT event_id)>1;
```

`EXPLAIN ANALYZE` **actually executes the SELECT**; on production, choose an authorized window/system and never run `EXPLAIN ANALYZE` on DML as if only viewing a plan. Inspect `Seq Scan/Index Scan, actual rows, HashAggregate/Sort, temp read/write, Buffers, Execution Time, parallel workers`. Do not extrapolate runtime directly from an 18-row fixture to 100 million events.

### 30.3. Fused profiling

You can compute **attempts/unique IDs/conflict counts** in a single pass by source identity, then compute **business group counts** over the materialized canonical event profile. No need for each rule to scan raw attempts 10 times. However, if materializing a profile, retain **source snapshot, hash/typed evidence, rule version, and as-of** so cached data never goes stale.

### 30.4. Exact vs approximate

HyperLogLog/sketches can help alert on cardinality drift, but **do not prove there are no duplicate business keys**. One double-counted transaction can fall well within HLL error bounds. For settlement/security/critical uniqueness, use exact key ledgers/constraints/reconciliation; sampling does not replace a full-scope hard gate.

## 31. Java 17+: Simulating Two-Layer Identity and Business Key

The pure in-memory Java code below verifies the fixture by **source event identity first, business key second**, without a SQL database or publication layer. Goal: carry the same contract into an application without confusing attempts with source events.

It performs the following:

- Generates 14 first deliveries and 4 additional deliveries.
- Distinguishes same-event identical retries from payload conflicts.
- Evaluates only stable event identities for business duplicates.
- Quarantines **E009** and all of **E007/E013/E010/E014**.
- Accepts the remaining 9 events, totaling 52,000 VND.
- Verifies the source manifest of 15 expected vs 14 observed and asserts all counts.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;

public final class DuplicateKeyQualityGate {

    record EventId(
        String snapshot, String tenant,
        String source, String eventId
    ) {}

    record BusinessKey(
        String snapshot, String tenant,
        String source, String orderId,
        String eventKind
    ) {}

    record Payload(
        String partition, String orderId,
        String eventKind, int eventVersion,
        long amountMinor, String currency
    ) {}

    record Attempt(
        String snapshot, String tenant,
        String source, String deliveryId,
        String eventId, String partition,
        String orderId, String eventKind,
        int eventVersion, long amountMinor,
        String currency, String fingerprint
    ) {
        EventId id() {
            return new EventId(
                snapshot,tenant,source,eventId
            );
        }
        Payload payload() {
            return new Payload(
                partition,orderId,eventKind,
                eventVersion,amountMinor,currency
            );
        }
    }

    record EventProfile(
        EventId id,
        Attempt representative,
        int attempts,
        boolean identityConflict
    ) {}

    record Decision(
        EventId id, String disposition,
        String reason, long amountMinor
    ) {}

    static void check(
        boolean condition, String message
    ) {
        if (!condition)
            throw new AssertionError(message);
    }

    static String code(
        String prefix, int n
    ) {
        return prefix + String.format(
            Locale.ROOT,"%03d",n
        );
    }

    static String normalizedOrder(
        String raw
    ) {
        if (raw == null) return null;
        String value = raw.strip();
        return value.isEmpty() ? null : value;
    }

    static List<Attempt> fixture() {
        List<Attempt> all=new ArrayList<>();

        for (int i=1;i<=14;i++) {
            String event=code("E",i);
            String order =
                i==13 ? "O007" :
                i==14 ? "O010" :
                code("O",i);

            all.add(new Attempt(
                "source-W0-v1","T1","ORDER_API",
                code("D",i),event,
                i<=8?"P0":"P1",
                order,"SALE_CONFIRMED",1,
                i*1000L,"VND",
                "hash-"+event+"-v1"
            ));
        }

        for (int i : new int[]{2,4,9,12}) {
            String event=code("E",i);
            Attempt first=all.stream().filter(
                a -> a.eventId().equals(event)
                  && a.deliveryId().startsWith("D")
            ).findFirst().orElseThrow();

            all.add(new Attempt(
                first.snapshot(),first.tenant(),
                first.source(),code("R",i),
                first.eventId(),first.partition(),
                first.orderId(),first.eventKind(),
                first.eventVersion(),
                i==9 ? 9500L : first.amountMinor(),
                first.currency(),
                i==9 ? "hash-E009-v2" :
                        first.fingerprint()
            ));
        }

        return all;
    }

    static List<EventProfile> profile(
        List<Attempt> attempts
    ) {
        Map<EventId,List<Attempt>> byId =
            new HashMap<>();
        for (Attempt a : attempts) {
            check(a.eventId()!=null &&
                  !a.eventId().isBlank(),
                  "Missing source event ID: quarantine"
            );
            byId.computeIfAbsent(
                a.id(),ignored -> new ArrayList<>()
            ).add(a);
        }

        List<EventProfile> profiles =
            new ArrayList<>();

        for (var entry : byId.entrySet()) {
            List<Attempt> events=entry.getValue();
            events.sort(Comparator.comparing(
                Attempt::deliveryId
            ));

            Set<String> hashes=new HashSet<>();
            Set<Payload> typed=new HashSet<>();

            for (Attempt attempt : events) {
                hashes.add(attempt.fingerprint());
                typed.add(attempt.payload());
            }

            boolean conflict=
                hashes.size()>1 || typed.size()>1;

            // Representative values are publishable ONLY
            // for conflict-free event identities.
            profiles.add(new EventProfile(
                entry.getKey(),events.get(0),
                events.size(),conflict
            ));
        }

        profiles.sort(Comparator.comparing(
            p -> p.id().eventId()
        ));
        return profiles;
    }

    static List<Decision> decide(
        List<EventProfile> profiles
    ) {
        Map<BusinessKey,List<EventProfile>>
            businessGroups=new HashMap<>();

        for (EventProfile p : profiles) {
            if (p.identityConflict())
                continue;

            Attempt a=p.representative();
            String order=normalizedOrder(a.orderId());
            if (order==null || a.eventKind()==null)
                continue;

            BusinessKey key=new BusinessKey(
                a.snapshot(),a.tenant(),a.source(),
                order,a.eventKind()
            );
            businessGroups.computeIfAbsent(
                key,unused -> new ArrayList<>()
            ).add(p);
        }

        List<Decision> decisions=new ArrayList<>();
        for (EventProfile p : profiles) {
            Attempt a=p.representative();
            String order=normalizedOrder(a.orderId());

            String reason=null;
            if (p.identityConflict()) {
                reason="PAYLOAD_CONFLICT";
            } else if (order==null ||
                       a.eventKind()==null) {
                reason="MISSING_BUSINESS_KEY";
            } else {
                BusinessKey key=new BusinessKey(
                    a.snapshot(),a.tenant(),
                    a.source(),order,a.eventKind()
                );
                List<EventProfile> group=
                    businessGroups.get(key);
                if (group==null) {
                    reason="UNKNOWN_BUSINESS_PROFILE";
                } else if (group.size()>1) {
                    reason="AMBIGUOUS_BUSINESS_DUPLICATE";
                }
            }

            decisions.add(new Decision(
                p.id(),
                reason==null?"ACCEPTED":"QUARANTINED",
                reason,
                a.amountMinor()
            ));
        }

        return decisions;
    }

    public static void main(String[] args) {
        List<Attempt> attempts=fixture();

        check(attempts.size()==18,
            "18 delivery attempts");

        List<EventProfile> profiles=profile(
            attempts
        );
        check(profiles.size()==14,
            "14 distinct source event IDs");

        long extra=profiles.stream()
            .mapToLong(p -> p.attempts()-1)
            .sum();
        check(extra==4,"4 extra attempts");

        long benignRetryIds=profiles.stream()
            .filter(p -> p.attempts()>1
              && !p.identityConflict())
            .count();
        long conflictIds=profiles.stream()
            .filter(EventProfile::identityConflict)
            .count();

        check(benignRetryIds==3,
            "3 benign retry event identities");
        check(conflictIds==1,
            "one conflicting event identity");

        Map<BusinessKey,Integer> sizes=
            new HashMap<>();
        long stableEvents=0;
        for (EventProfile p : profiles) {
            if (p.identityConflict()) continue;
            stableEvents++;

            Attempt a=p.representative();
            BusinessKey k=new BusinessKey(
                a.snapshot(),a.tenant(),
                a.source(),
                normalizedOrder(a.orderId()),
                a.eventKind()
            );
            sizes.merge(k,1,Integer::sum);
        }

        check(stableEvents==13,
            "13 stable identity events");
        check(sizes.size()==11,
            "11 stable business-key groups");

        long dupGroups=sizes.values().stream()
            .filter(n -> n>1).count();
        long affected=sizes.values().stream()
            .filter(n -> n>1)
            .mapToLong(Integer::longValue).sum();
        long excess=sizes.values().stream()
            .filter(n -> n>1)
            .mapToLong(n -> n-1).sum();

        check(dupGroups==2,"2 duplicate groups");
        check(affected==4,"4 ambiguous events");
        check(excess==2,"2 excess stable events");

        List<Decision> decisions=decide(profiles);
        long accepted=decisions.stream().filter(
            d -> d.disposition().equals("ACCEPTED")
        ).count();
        long quarantined=decisions.stream().filter(
            d -> d.disposition().equals("QUARANTINED")
        ).count();

        check(accepted==9,"9 accepted events");
        check(quarantined==5,
            "5 quarantined events");

        Map<String,String> reasonById =
            new TreeMap<>();
        long acceptedAmount=0;
        List<String> acceptedIds=new ArrayList<>();

        for (Decision d : decisions) {
            if (d.reason()!=null) {
                reasonById.put(
                    d.id().eventId(),d.reason()
                );
            } else {
                acceptedIds.add(d.id().eventId());
                acceptedAmount=Math.addExact(
                    acceptedAmount,d.amountMinor()
                );
            }
        }

        check(acceptedIds.equals(List.of(
            "E001","E002","E003","E004",
            "E005","E006","E008","E011","E012"
        )), "accepted identities");
        check(acceptedAmount==52000,
            "accepted amount VND minor 52000");

        check(Objects.equals(
            reasonById.get("E009"),
            "PAYLOAD_CONFLICT"
        ),"same-ID changed payload must be blocked");

        for (String id : List.of(
            "E007","E010","E013","E014"
        )) {
            check(Objects.equals(
                reasonById.get(id),
                "AMBIGUOUS_BUSINESS_DUPLICATE"
            ), "ambiguous business group: "+id);
        }

        int manifestExpected=15;
        check(manifestExpected-profiles.size()==1,
            "source manifest gap 1 by count");

        System.out.println(
            "attempts="+attempts.size()+
            ", eventIDs="+profiles.size()+
            ", benignRetryIDs="+benignRetryIds+
            ", conflicts="+conflictIds
        );
        System.out.println(
            "business groups="+sizes.size()+
            ", duplicateGroups="+dupGroups+
            ", affected="+affected+
            ", excess="+excess
        );
        System.out.println(
            "accepted="+accepted+
            ", quarantined="+quarantined+
            ", acceptedAmountVND="+acceptedAmount
        );
        System.out.println(
            "PASS: two-stage identity/business "
            + "duplicate controls"
        );
    }
}
```

### 31.1. What does the Java code not do?

- Does not connect to PostgreSQL or fetch live data; uses an input fixture.
- Does not verify manifest authority/ID lists or source watermarks.
- Does not handle a missing `event_id` from the transport envelope; it asserts to force the caller to quarantine.
- Does not approve source corrections/row winners for conflicting events.
- Does not execute accepted→fact database transactions or consumer publication.
- Does not check privacy/access/financial accuracy/referential integrity outside duplicate rules.
- Java's `String.strip()` and PostgreSQL's `BTRIM()` can differ on Unicode whitespace; the ASCII fixture is easy to check, whereas production must pin a normalization policy.
- `long` amounts in the fixture are VND minor units; production needs overflow/currency-scale checks and exact decimal rules.

**The Java checker proves the layered logic**; it does not replace storage-level unique constraints or source-authoritative correction workflows.

## 32. Error Handling, Quarantine, and Recovery Mechanisms

### 32.1. For benign retries

```text
D002 and R002
  same identity + same typed payload + same fingerprint
        ↓
  one canonical source event in quality decision
        ↓
  one accepted fact effect
        ↓
  both delivery envelopes retained in audit
```

Do not delete retry logs if they are still needed for replay, incidents, audits, and delivery ACK reconciliation.

### 32.2. For same-ID payload conflicts

```text
D009 amount=9000 / fingerprint-v1
R009 amount=9500 / fingerprint-v2
same event_version=1, no approved supersedes
        ↓
PAYLOAD_CONFLICT
        ↓
quarantine E009 + all attempt evidence
        ↓
source owner verifies authoritative correction
        ↓
approved new version / deterministic replay
        ↓
revalidate event, business uniqueness, fact parity
```

**Do not auto-choose R009** merely because it arrived later, and do not copy `9500` into accepted facts without approval.

### 32.3. For business-key ambiguity

```text
O007 → E007 (7000) and E013 (13000)
O010 → E010 (10000) and E014 (14000)
        ↓
two business groups violate 1 event per key
        ↓
quarantine both events in each group
        ↓
Data Owner + source producer investigate
        ↓
  authoritative cancel/supersedes/version proof?
        ├── YES: governed correction, replay, restate
        └── NO: remain quarantined
```

**Do not use “take the largest amount” as a business policy**. That corrected data satisfies uniqueness must be re-proven with exact keys.

### 32.4. When the source still has unresolved defects

At the same time:

- source manifest coverage is only **14/15**;
- E009 has a conflict;
- O007/O010 have business ambiguity;
- nine accepted facts reconcile cleanly.

The data product provider can prepare an **accepted-only preview** for permitted consumers, but **Finance settlement requiring full-source/zero ambiguity must BLOCK**. Consumer-specific waivers have their own scope/purpose, approvers, expiry, and hard gates; they do not erase the source breach.

## 33. Ownership-Based Monitoring and Alerting

| Metric | Owner/route | Response |
|---|---|---|
| `source_expected_vs_observed_unique` | Source Owner | Missing source/partition incident |
| `extra_attempts` and retry share | Producer/Platform | Check retry storm/idempotency |
| `same_event_payload_conflicts` | Source Owner/Steward | **BLOCK identity**, verify correction |
| `duplicate_business_groups` | Data Owner/Domain Steward | Business-grain incident, triage |
| `affected_unique_events` | Data Steward | Track user impact |
| `excess_events` | Steward/Platform | Capacity/duplicate trend, never use as row count to delete |
| `missing_or_blank_business_keys` | Source Producer | Requiredness incident |
| `unexpected_partitions` | Source Owner/Custodian | Inventory mismatch |
| `decision_coverage` | Data Product Owner | Unevaluated raw events |
| `accepted_fact_key_value_diff` | Data Custodian/Consumer Owner | **BLOCK** publication |
| `quarantine_age` | Steward/Incident Owner | Escalation/reprocess |
| `rule_version_drift` | Governance Steward | Incompatible evidence/rules |
| `metric_collector_health` | Platform On-call | **MISSING_MEASUREMENT** must not PASS |
| `late_duplicate_after_publication` | Source/Consumer Owners | Restate/ACK/cache invalidate |

### 33.1. Snapshot/as-of and FINAL metrics

Every observation must store:

```text
source_snapshot_id
tenant/source/event_kind/cohort/window
source_manifest_ref and verification status
business_key_definition/version
normalization/version/collation
rule and reference versions
as_of / source cutoff / finality
attempt_count, source_event_count
identity_conflict_count
duplicate_business_group_count
affected_event_id_count
accepted/quarantined counts
evidence_ref / accountable owner
```

If the collector has not run or the source snapshot is not finalized, the metric should not be FINAL. **Zero duplicate alerts** can mean the monitor failed, not that the data has been proven unique.

## 34. GROUP BY/HAVING and Correctness Test Matrix

| ID | Condition | Expected result |
|---|---|---|
| U01 | 14 first deliveries | 14 attempts, 14 IDs |
| U02 | Add R002, R004, R009, R012 | 18 attempts |
| U03 | Same-ID additional attempts | Extra attempts=4 |
| U04 | E002 identical retry | Benign |
| U05 | E004 identical retry | Benign |
| U06 | E012 identical retry | Benign |
| U07 | E009 9000 vs 9500, same version | PAYLOAD_CONFLICT |
| U08 | Same hash but different typed payload | Conflict |
| U09 | Different hash but same typed payload | Investigate/block per strict contract |
| U10 | Group by attempt order key COUNT(*)>1 | 6 candidate groups |
| U11 | Group by business key COUNT(DISTINCT event_id)>1 | O007, O010 |
| U12 | GROUP BY event ID HAVING COUNT(*)>1 | E002, E004, E009, E012 |
| U13 | E007/E013 same order/key | Business duplicate |
| U14 | E010/E014 same order/key | Business duplicate |
| U15 | E007/E013 amounts 7000/13000 | No automatic winner |
| U16 | E010/E014 amounts 10000/14000 | Quarantine both |
| U17 | Stable events after E009 exclusion | 13 |
| U18 | Stable business groups | 11 |
| U19 | Duplicate business groups | 2 |
| U20 | Business duplicate affected IDs | 4 |
| U21 | Excess stable events | 2 |
| U22 | Duplicate group rate | 2/11 |
| U23 | Affected event rate | 4/13 |
| U24 | Extra attempt share | 4/18 |
| U25 | Expected source unique 15, observed 14 | Missing count 1 |
| U26 | P0 expected 8, observed 8 | PASS_COUNT |
| U27 | P1 expected 7, observed 6 | BLOCK_SOURCE_GAP |
| U28 | Manifest unverified | UNKNOWN_MANIFEST |
| U29 | Manifest expected 0/observed 0 | EMPTY_VALID needs policy |
| U30 | Manifest expected count with no key inventory | Cannot invent missing ID |
| U31 | Nullable order_id with 100 NULLs | MISSING_KEY, not one business entity |
| U32 | `order_id='   '` | MISSING_BUSINESS_KEY after normalization |
| U33 | Case-sensitive key lowercased without permission | Normalization contract violation |
| U34 | Wrongly omit tenant from GROUP BY | Potential false duplicates |
| U35 | Wrongly include delivery_id in business key | False negatives |
| U36 | Wrongly include amount in business key | O007/O010 false negatives |
| U37 | Group by source snapshot only when global uniqueness required | Cross-window miss |
| U38 | Authorized correction with valid supersedes | History/revision policy, not automatic duplicate |
| U39 | Source CDC updates under event-grain contract | Valid separate versions if defined |
| U40 | ROW_NUMBER newest receipt only | Not authoritative correction |
| U41 | DISTINCT event_id projection before conflict check | E009 conflict hidden |
| U42 | ON CONFLICT DO NOTHING on changed payload | Silent data loss; reject |
| U43 | Business group stable key profile LEFT JOIN missing unexpectedly | UNKNOWN/BLOCK |
| U44 | Decisions 9 accepted + 5 quarantined | 14 distinct source IDs |
| U45 | Accepted IDs exact list | E001..E006, E008, E011, E012 |
| U46 | Accepted VND amount total | 52000 |
| U47 | Accepted→fact exact key/value diff | 0 |
| U48 | Fact loses E001, gains E013 | FULL OUTER mismatch |
| U49 | Fact amount changed but count same | Value mismatch |
| U50 | Fact two events same order key in one snapshot | UNIQUE constraint blocks |
| U51 | Global ledger absent but each snapshot unique | Cross-snapshot duplicate possible |
| U52 | Concurrent SELECT then INSERT without constraint | Race; reject architecture |
| U53 | Null business ID in accepted fact | NOT NULL/business required gate |
| U54 | 2 rule violations on same event | Unique failed-event count not 2 |
| U55 | Quarantine E009 evidence includes both deliveries | Preserved |
| U56 | Late source event after cutoff | Historical breach kept |
| U57 | Key normalization rule changes | Reprofile/version, don't reuse cache |
| U58 | Collector doesn't run | MISSING_MEASUREMENT |
| U59 | HLL near expected distinct | Does not prove exact uniqueness |
| U60 | Security incident despite duplicate counts low | Non-waivable BLOCK |
| U61 | Source with zero duplicates but source missing | Source still BLOCK |
| U62 | Fact keys match but Finance full source required | Finance still BLOCK |
| U63 | Data product preview accepted-only approved | Purpose/scope/expiry controls |
| U64 | Join with reference fan-out | Detect join cardinality rather than blame raw |
| U65 | Extra unexpected partition | Inventory incident |
| U66 | Duplicate group has two amount currencies | Block and investigate, no sum mixing |
| U67 | Repeated order ID but different event kind | Legitimate if contract says so |
| U68 | Same order from different source namespaces | Must decide cross-source canonical key policy |
| U69 | Same source version, different payload fingerprint | Conflict unless authoritative correction |
| U70 | Raw duplicate deletes before audit | Unacceptable evidence loss |

When testing, you must verify **event IDs, group keys, reason codes, exact counts, source cutoff, and amount parity**, not merely whether SQL executes without errors. A passing test execution can simultaneously **prove the dataset violates uniqueness**, causing consumer readiness to BLOCK.

## 35. Worked Practice Exercises

### 35.1. Exercise A — Detecting raw groups with multiple attempts

There are 18 attempts. Which business keys appear when running `GROUP BY order_id HAVING COUNT(*)>1` directly on attempts?

**Answer A:** **O002, O004, O007, O009, O010, O012** (6 groups, 2 attempts each). These are not yet 6 business duplicate groups: O002/O004/O012 are retries, O009 is an identity conflict, and O007/O010 are business duplicates.

### 35.2. Exercise B — Distinguishing source event identity from business identity

For E007 and E013 sharing O007, there are two different `event_id` values. For D002/R002 sharing E002, there are two different `delivery_id` values.

**Answer B:** E007/E013 are **two source events with the same business key**; D002/R002 are **two attempts for the same source event identity**. `COUNT(DISTINCT event_id)` is 2 for O007 and 1 for O002. Do not use `COUNT(*)` on attempts to treat both as equivalent.

### 35.3. Exercise C — Calculating extra attempts

There are 18 deliveries and 14 distinct event IDs.

**Answer C:** `extra_attempts=18−14=4`; extra-attempt share `4/18=22.2222%`. Only three retries are identical; one E009 attempt causes a **payload conflict**, so do not call all four benign.

### 35.4. Exercise D — Writing HAVING on source identity

We want to find event IDs delivered ≥2 times without mixing tenants or sources.

**Answer D:**

```sql
SELECT
  tenant_id,source_system,event_id,
  COUNT(*) AS attempts
FROM dqdup_attempt
WHERE source_snapshot_id='source-W0-v1'
GROUP BY tenant_id,source_system,event_id
HAVING COUNT(*)>=2;
```

Expected E002, E004, E009, E012. Typed payload/hash must be checked within each group to classify them.

### 35.5. Exercise E — When is COUNT(DISTINCT event_id)>1?

Order group O010 has E010/E014, one delivery per event. Order group O004 has D004/R004 for the same event E004.

**Answer E:** O010 has `COUNT(*)=2, COUNT(DISTINCT event_id)=2` → business duplicate; O004 has `COUNT(*)=2, COUNT(DISTINCT event_id)=1` → delivery retry. Concluding O004 is benign requires verifying the same hash and typed payload.

### 35.6. Exercise F — Why can't we pick the newest row for E009?

D009 has amount 9,000 and R009 has amount 9,500, with the same event ID and version 1 but different hashes.

**Answer F:** This is a **same-ID payload conflict**. `MAX(received_at)` only tells us R009 arrived later, not that R009 is right. Quarantine the entire event identity and preserve both attempts; a source-authoritative correction/supersedes protocol is required.

### 35.7. Exercise G — Computing business duplicate metrics

There are 13 stable events forming 11 business keys. Two keys have two events each.

**Answer G:** `duplicate_group_count=2`, affected events **4**, excess events **2**. Rates: `2/11≈18.1818%`, `4/13≈30.7692%`, `2/13≈15.3846%`. **Affected does not equal excess**.

### 35.8. Exercise H — Why not delete “excess=2”?

O007 has amounts 7,000/13,000; O010 has 10,000/14,000. The query computes excess=2.

**Answer H:** “Excess” only counts **the number of events above one per group**; it does not indicate **which record is correct**. When amounts conflict without an authoritative version, quarantine **all 4 events** of the two groups rather than deleting two rows with `ROW_NUMBER`.

### 35.9. Exercise I — Composite key missing tenant

Tenants A and B both have `order_id` O007 with event kind `SALE_CONFIRMED`, yet they are two distinct orders.

**Answer I:** `GROUP BY order_id,event_kind` produces a false duplicate. Use `GROUP BY tenant_id,source_system,normalized_order_id,event_kind` when namespaces are per source. If deduplicating across sources, define a separate **global canonical order ID**.

### 35.10. Exercise J — Composite key including amount unnecessarily

E007/O007/7000 and E013/O007/13000.

**Answer J:** `GROUP BY order_id,event_kind,amount_minor HAVING COUNT(*)>1` **fails to detect** the O007 business duplicate because the amounts differ. `amount_minor` is an attribute for **conflict reconciliation**, not part of the fixture's unique business key definition.

### 35.11. Exercise K — NULL keys

A real table has 100 events with NULL `order_id`. `GROUP BY order_id HAVING COUNT(*)>1` returns one NULL group of 100.

**Answer K:** Those are **100 events missing a business key**, not one transaction repeated 100 times. Report `missing_key_count=100` and quarantine for requiredness; never `COALESCE(order_id,'UNKNOWN')` and merge them.

### 35.12. Exercise L — COUNT(*) vs COUNT(DISTINCT)

O002 has two delivery attempts of one event; O007 has two events E007/E013.

**Answer L:** O002: attempts=2, distinct IDs=1. O007: attempts=2, distinct IDs=2. This is a quick diagnostic before payload-conflict/authorization checks; it does not replace full validation.

### 35.13. Exercise M — Source completeness and duplicates are distinct

Verified manifest expects 15 unique IDs, raw observed 14; there are 2 duplicate business groups and 4 extra attempts.

**Answer M:** Source receipt is `14/15=93.3333%`, **missing one ID by count**. Do not add the 4 retries to observed to get 18, do not subtract 2 excess to adjust source expected, and do not fabricate the missing ID.

### 35.14. Exercise N — Decision coverage

After evaluation, 9 are accepted and 5 are quarantined, out of 14 raw observed.

**Answer N:** Decision coverage is `(9+5)/14=100%`. Source completeness remains `14/15=93.3333%`. Having **decisions for 14/14 observed IDs** does not prove the source delivered everything expected.

### 35.15. Exercise O — Accepted amount

Accepted IDs are E001, E002, E003, E004, E005, E006, E008, E011, E012; amount = `i×1000` VND minor.

**Answer O:** `1000+2000+3000+4000+5000+6000+8000+11000+12000=52000 VND`. Do not include D009/R009, E007/E013, or E010/E014; they are quarantined. The accepted total **is not the settlement total of the 15 expected source events**.

### 35.16. Exercise P — Fact COUNT matches but keys are wrong

Accepted has nine event keys. Fact also has nine rows, yet is missing E001 and includes the quarantined E013.

**Answer P:** `COUNT` matches, yet **E001 is missing and E013 is extra**. A `FULL OUTER JOIN` on the exact source event key catches this; **BLOCK**. Never verify only total sums or aggregate counts.

### 35.17. Exercise Q — Cross-day duplicates

O012 appears in W0 and W1, with only one event per snapshot. The contract requires one SALE_CONFIRMED per order across all history.

**Answer Q:** Per-day `GROUP BY snapshot,order_id` **misses this**. A global business ledger/unique registry or exact cross-window check is required, handling late arrivals and authorized corrections. Scope must be specified in the contract.

### 35.18. Exercise R — Concurrent deduplication

Two workers simultaneously run `SELECT NOT EXISTS` before inserting, both see no existing order key, and both insert.

**Answer R:** This is a TOCTOU race; use a DB unique constraint on the accepted business-key scope with transaction conflict handling and quality evidence. Pre-check queries alone cannot prevent duplicate effects.

### 35.19. Exercise S — Approximate distinct vs critical uniqueness

An HLL estimate yields 12 distinct business keys near raw, while E007/E013 share O007.

**Answer S:** Approximate cardinality has estimation error; it cannot prove **zero duplicates on a critical transaction**. Use exact business-key grouping/indexes/constraints and accepted→fact parity before settlement; HLL is only for trend/drift monitoring.

### 35.20. Exercise T — Designing an auditable rule

A team proposes: “remove duplicates with DISTINCT, report accepted=12 because only 12 order IDs remain.”

**Answer T:** Wrong because **12 raw business keys include conflicting E009**, and fewer rows from DISTINCT does not prove valid events. You need:
- verified manifest expected 15 / observed 14;
- source event identity/hash/payload conflict detection;
- business grouping on the 13 stable events;
- quarantine of E009 + the four events of O007/O010;
- only 9 accepted, 9/9 unique fact parity, sum 52,000;
- source/version/rule/as-of evidence and an owner/correction workflow.
Never mark Finance full-settlement READY while the source gap and duplicates/conflict remain unresolved.

## 36. SQL Duplicate Quality Gate Runbook

1. **Define population:** source snapshot, tenant, source, window, cutoff, event kind.
2. **Lock business grain:** which namespace owns event ID; how many confirmations per order; correction semantics.
3. **Read verified source manifest:** expected unique event IDs and partition inventory.
4. **Keep raw attempts immutable:** delivery ID, event ID, typed payload, hash, timestamps, source version.
5. **Profile key requiredness:** NULL/blank/sentinel checks and normalization rules before uniqueness.
6. **Detect identity-level multi-attempt events:** `GROUP BY tenant,source,event_id HAVING COUNT(*)>1`.
7. **Reconcile hashes/typed payloads:** benign retry vs same-ID conflict; never silently choose.
8. **Canonicalize stable event IDs:** retain one event row while tracing all delivery attempts.
9. **Group business keys:** `GROUP BY tenant,source,order_id,event_kind HAVING COUNT(*)>1` on the stable event grain.
10. **Compute all three duplicate metrics:** groups, affected event IDs, and excess events with their own denominators.
11. **Quarantine conflicts/ambiguity:** event IDs + reason + evidence, routed to source owner and Data Steward.
12. **Record one decision per event:** accepted or quarantined, pinning source/rule versions.
13. **Reconcile raw event ID→decision ID:** full outer key difference, not just counts.
14. **Materialize accepted-only facts:** PK on event ID + unique business grain at the proper scope.
15. **Reconcile accepted→fact:** full outer keys, amount/currency/status, and revision parity.
16. **Assess source completeness:** verified manifest P0/P1; receipt is 14/15, not 18/15.
17. **Determine consumer readiness:** Finance BLOCK when source gap or critical duplicates are unresolved; preview only if approved.
18. **Notify and remediate:** source producer explains conflicts, domain owner resolves business duplicates, versioned source corrections issued.
19. **Revalidate affected windows:** global ledger, late events, reference/normalization changes, restatements.
20. **Persist results:** immutable observation by as-of, source manifest, rule version, evidence refs, ticket/consumer ACK.
21. **Monitor the monitor:** missing measurement must not PASS; watch retry storms, new conflicts, skew, and p95 gate latency.
22. **Regression test:** all 70 test cases listed, especially 2 distinct IDs / 1 business key, same-ID different payload, NULL keys, and concurrent inserts.

### 36.1. Fixture summary report

```text
Dataset                  orders / T1 / ORDER_API
Source snapshot          source-W0-v1
Manifest                 CLOSED, VERIFIED
Expected source IDs      15 = P0(8) + P1(7)
Observed source IDs      14 = P0(8) + P1(6)
Source missing by count   1
Source receipt           93.3333%

Raw delivery attempts    18
Extra attempts            4
Benign retry identities   3 (E002,E004,E012)
ID conflicts              1 (E009: 9000 vs 9500)

Stable identities        13
Stable business groups   11
Duplicate business keys   2 (O007,O010)
Ambiguous affected IDs    4
Excess stable events      2

Decisions:
  accepted                9
  quarantined             5
    PAYLOAD_CONFLICT      1 (E009)
    BUSINESS_DUPLICATE    4 (E007,E010,E013,E014)
  decision coverage      14/14 = 100%

Accepted fact:
  unique event keys       9
  unique business keys    9
  sum VND minor           52000
  key/value/currency diff 0

Readiness:
  accepted projection parity PASS
  full-source Finance settlement BLOCK
  source gap and conflict/ambiguity remain open
```

## 37. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Right approach |
|---|---|---|
| Using `GROUP BY order_id` without tenant/source | False duplicates across namespaces | Full business grain |
| Confusing attempt count with event ID count | Retries counted as transactions | Two-stage identity check |
| `HAVING COUNT(*)>1` on raw attempts as business duplicate | Falsely reports 6 groups | `COUNT(DISTINCT event_id)` and stable events |
| Using `DISTINCT event_id` before hash check | Hides E009 changed payload | Hash + typed payload conflict preflight |
| Putting amount into the business key | Misses O007/O010 duplicates | Amount is a comparison attribute |
| Omitting event kind from key | Valid lifecycle treated as duplicate | Include event semantics in key |
| Adding `delivery_id` to business key | Fails to detect any duplicates | Attempt ID differs from business ID |
| Letting `NULL`/blank keys into GROUP BY | Many missing keys merge into one entity | Requiredness before uniqueness |
| `COALESCE(order_id,'UNKNOWN')` | Merges false business entities | Quarantine missing keys |
| Arbitrary LOWER/trim | Canonicalization false positives | Source normalization contract |
| Choosing `MIN/MAX(amount)` as winner | Corrupted monetary data | Authority/version/correction proof |
| Choosing newest received row | Late arrival does not mean correct | Source authoritative sequence |
| Deleting rows by ROW_NUMBER | Evidence loss | Immutable raw + decisions |
| `ON CONFLICT DO NOTHING` hiding value mismatch | Silent data loss | Explicit conflict + audit |
| Dropping conflicting events from metrics silently | Artificially clean rate | Separate conflict denominator |
| Treating excess events as rows to delete | Deletes records without knowing which is right | Count affected vs excess separately |
| Dividing duplicate groups by attempts | Wrong grain/metric | Separate 2/11, 4/13, 4/18 |
| Grouping only within each batch when invariant is global | Misses cross-window duplicates | Global ledger/retained keys |
| Treating CDC updates on same order as duplicates | False quarantine | Version/effective event semantics |
| Reference join fan-out blamed on source | Wrong RCA | Source vs transformation attribution |
| Using approximate distinct for settlement | False negative risk | Exact key checks/constraints |
| Indexing every column blindly | Write amplification | Benchmark real index plans |
| SELECT then INSERT without constraint | Concurrency duplicates | Transaction + unique index |
| Unique constraint includes snapshot when global needed | False PASS across snapshots | Global unique registry |
| Checking fact count equals accepted count | Missing/extra keys cancel out | Full outer key/value parity |
| Fact parity PASS implies source is complete | Hides 1 missing source ID | Verify manifest separately |
| Fabricating missing ID from manifest count | Falsified evidence | Missing count only |
| Using actual source count as expected | Completeness becomes 100% automatically | Independent verified manifest |
| Quarantining business conflicts yet publishing one of pair | Bypasses hard gate | Quarantine both without authority |
| Updating historical result after correction | Hides on-time breach | Immutable as-of observations |
| Changing rule key definition while keeping metric ID | Invalid trend comparison | Version metric/grain |
| Collector down, no duplicates seen | False green dashboard | MISSING_MEASUREMENT |
| Storing only aggregates without event IDs | Cannot investigate or fix | Restricted per-event evidence |
| Counting missing source events as “business duplicates” | Mixes dimensions | Separate completeness/uniqueness |
| SQL succeeds so consumer is READY | Ignores quality outcomes | Consumer-specific hard gates |

## 38. Key Takeaways

**Detecting key duplicates with `GROUP BY` and `HAVING`** is only accurate when **grain, namespace, population, and version/correction policies are properly defined**. Start by checking **source event identity** on `(tenant,source,event_id)` to separate **benign retries** from **same-ID payload conflicts**; then pass only **stable event IDs** into business-key `GROUP BY` and `HAVING COUNT(*)>1`. Measure **duplicate groups**, **distinct affected events**, **excess events**, and **retry attempts** separately; never collapse four distinct meanings into a single rate.

The fixture demonstrates **15 expected unique source events, 18 delivery attempts, and 14 observed event IDs**. There are **three benign retries**, **one E009 payload conflict**, and **two duplicated business keys O007/O010 affecting four distinct events**. Without valid corrections, the decisions are **9 accepted / 5 quarantined**; accepted-only facts have **9 keys, 52,000 VND, and exact parity with 0 mismatches**. Even so, **source receipt is only 14/15≈93.3333%** and unresolved conflicts remain, so **Finance full settlement stays BLOCK**.

**Never use `DISTINCT`, `ROW_NUMBER`, `MIN/MAX`, or `ON CONFLICT DO NOTHING` to unilaterally pick a winner when source authority and business semantics have not been verified.** A trustworthy Data Quality system preserves raw attempts, retains audit trails, quarantines ambiguity, reconciles exact keys/values, enforces concurrency and global scope, applies source-authoritative revisions, and grants consumer access only when the corresponding quality gates genuinely pass.
