# Handling Missing Keys, Reused Keys, and Keys That Change Over Time

## Lesson Objectives

In the **DATA_QUALITY** module, **uniqueness** is not merely running `COUNT(DISTINCT id)` or placing a `UNIQUE` constraint on one column. In real-world data, identifiers can be **missing**, **reused for a different entity**, or **changed while the entity remains the same**. In such cases, a naive deduplication query can wrongly merge two customers, split one customer's history in two, or discard a valid event.

This lesson in the **Uniqueness** chapter guides rule design and handling of those scenarios based on **data grain, key scope, effective time, identity registries, and source evidence**. Checks connect to all six quality dimensions—**completeness, validity, accuracy, consistency, uniqueness, timeliness**—using profiling, SQL, Java, and quality gates to protect pipelines.

After completing this lesson, learners can:

1. Distinguish **event IDs**, **business keys**, **version keys**, and **stable entity identifiers**.
2. Detect `NULL`/blank keys, retry-caused key duplicates, reused keys, and key-allocation conflicts.
3. Manage mapping history with **half-open effective intervals** so one code can validly belong to two entities during **two different periods**, while never belonging to two entities simultaneously.
4. Preserve history when a customer transitions from an old key to a new key without breaking foreign keys or aggregations.
5. Write PostgreSQL and Java 17+ checks that clearly classify **verified**, **missing key**, **unmapped**, **ambiguous**, and **identity mismatch**.
6. Configure metrics, quality gates, quarantine, and safe remediation/replay workflows.

## 1. First Ask: "Unique by What?"

No single key type works across all data layers.

| Identifier Type | Example | Correct Uniqueness Scope | What to Avoid |
| --- | --- | --- | --- |
| **Event ID** | `event_id=E012` | Each source event within the defined namespace | A retried event logged twice is not two new transactions. |
| **Business key** | `customer_code=C300` | By source, tenant, and effective-time policy | Never assume a code belongs to the same person forever. |
| **Version key** | `(customer_id, version)` | One change version of an entity | Multiple versions of the same customer in CDC are not automatically duplicate errors. |
| **Stable internal identity** | `identity_id=P5` | One entity per authoritative registry | Do not use a mutable business code as a permanent entity key. |
| **Composite key** | `(source_system, tenant_id, external_key)` | Declared code space | Two tenants can validly both use `C100`. |
| **Technical surrogate key** | `customer_sk=...` | One row or one dimension version, depending on model | An SCD2 row's surrogate is not necessarily the stable ID of the entire entity. |

**Grain** answers "what does each row represent?":

- In a raw event log: one **receipt** may repeat due to retries; the true event grain is one **`event_id`**.
- In a change history: one row is one **version**, so multiple rows can share `customer_code`.
- In a current customer table: each `identity_id` may have one row, while `external_key` is a current attribute.
- In a key-assignment mapping table: one row is a **time interval allocating a key to an entity**.

Do not place `UNIQUE(external_key)` on a history table and treat every later appearance as an error. Conversely, if a current table has two entities occupying the same key during the **same effective interval**, that can be a severe conflict.

### 1.1. Four Easily Confused Scenarios

| Scenario | Illustration | Conclusion |
| --- | --- | --- |
| **Missing key** | Order has `customer_code=NULL` or whitespace only | Cannot verify linkage by this code; requires missing-key handling policy. |
| **Same-event retry** | `E012` appears twice with identical business payload | One extra **receipt**, not necessarily two customers. |
| **Time-reused key** | `C300` belongs to P3 until 12/05, to P4 from 12/08 | Can be valid given a revocation policy and **non-overlapping** intervals. |
| **Key change for same entity** | P5 uses `C400` until 12/04, then `C401` | Must keep both historical aliases pointing to P5; do not create two people just because the code changed. |

There is another case: `C500` is simultaneously assigned to P6 and P7. This is a **concurrent active mapping conflict**, which must never be resolved by `MIN(identity_id)` or arbitrarily keeping the earlier row.

## 2. Missing Keys: Do Not Fabricate Identities Without Evidence

### 2.1. Distinguishing Types of "Missing"

A key can be missing in several forms:

- SQL `NULL`;
- empty string `''` or whitespace only;
- placeholders `'N/A'`, `'UNKNOWN'`, `'0000'` if the contract confirms they are not real codes;
- parseable ID that **does not belong to the current namespace**;
- business key present yet missing a **reference entity identifier** to verify mapping;
- event ID present yet missing business key, or vice versa.

Do not assume every `'0'` or `'UNKNOWN'` is blank if it could be a valid code in the source system. Normalization rules must be **versioned** and approved by the data owner.

### 2.2. Why Can `COUNT(DISTINCT key)` Be Misleading?

PostgreSQL `COUNT(DISTINCT external_key)` **does not count `NULL`**. Meanwhile, `GROUP BY external_key` groups `NULL` values into one group. Two keyless rows do not become the same entity simply because they land in the same NULL group.

Example:

~~~sql
WITH sample(customer_code) AS (
    VALUES ('C100'), ('C100'), (NULL), (NULL), ('')
)
SELECT
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT customer_code) AS distinct_nonnull_values,
    COUNT(*) FILTER (
        WHERE customer_code IS NULL
           OR BTRIM(customer_code) = ''
    ) AS missing_key_rows
FROM sample;
~~~

The result is **5 rows**, **2 non-`NULL` distinct values** (including `C100` and empty string), and **3 missing-key rows** under this lesson's policy. If empty strings are normalized to `NULL`, the count of distinct valid codes drops to **1**.

A formula with clear semantics:

\[
\text{missing\_key\_pct}
=100\times
\frac{\text{eligible rows missing the required key}}
{\text{eligible rows requiring a key}}.
\]

The denominator is not necessarily the entire table by default. For example, guest shoppers may be allowed to lack a CRM code at cart creation, whereas paid orders must have a customer identifier or an approved alternative identifier type.

### 2.3. Strategies for Handling Missing Keys

1. **Quarantine/hold:** if the key is mandatory for ledger posting, joins, or billing.
2. **Use namespaced provisional identifiers:** when business flows allow temporary entities. Must tag `provisional=true`, issuer, expiration, and reconciliation rules; provisional IDs must not masquerade as verified IDs.
3. **Request enrichment from source:** if the authoritative source knows the key yet the payload omitted it.
4. **Map via independent evidence:** only when a reliable `identity_id` exists from a registry/identity service; never guess "two people with the same name are one."
5. **Track unverified status:** `MISSING_KEY` differs from `NO_ACTIVE_ASSIGNMENT` (key exists, yet no mapping found).

**Never use row sequence numbers, ingestion timestamps, or hashes of names/emails as proof of entity identity.** They may help track a technical record, yet do not prove records belong to the same person; emails/phones can change, be reused, and contain sensitive information.

## 3. Reused Keys: One Code Can Validly Have Two Owners at Different Times

Suppose `(source=CRM, tenant=A, external_key=C300)` has history:

| Identity | `valid_from` UTC | `valid_to` UTC | Meaning |
| --- | --- | --- | --- |
| P3 | 2026-11-01 | 2026-12-05 | C300 belongs to P3 during this interval. |
| — | 2026-12-05 | 2026-12-08 | Code is unassigned. |
| P4 | 2026-12-08 | open-ended | C300 is reissued to P4. |

Use **half-open** intervals \([valid\_from, valid\_to)\): effective at the start of the interval, no longer effective at the exact end timestamp.

\[
\operatorname{active}(k,t)
\iff k.valid\_from\leq t
\land(k.valid\_to=\mathrm{NULL}\ \lor\ t<k.valid\_to).
\]

This condition prevents two adjacent intervals from both containing the handoff timestamp. **A reused code is not automatically an error** if the contract allows it and history does not overlap. However, past transactions must remain linked to the old identity.

### 3.1. Three Minimum Rules for a Registry

- **No overlap:** the same `(source, tenant, external_key)` must not have two assignments with intersecting effective intervals.
- **Authoritative and time-bounded:** an assignment must have a stable `identity_id` and clear `valid_from`/`valid_to`, or an unconfirmed status.
- **No reuse before code quarantine expires:** if the business requires a *cooldown/embargo period*, measure the gap between release and reissue.

Note: a code once assigned to multiple identities **does not prove an error**. Only when intervals **overlap**, transfer evidence is missing, or an event at that point maps to the wrong identity is there a problem.

### 3.2. Risk of Joining by Code Alone

An event carrying `C300` on **12/03** must link to **P3**. Another event carrying `C300` on **12/09** must link to **P4**. Joining both to the current table without an effective-date condition links both to P4: P3's history is lost or P4's revenue report is falsely inflated.

**Match events by effective business time, not ingestion time.** A 12/03 event arriving in the pipeline on 12/10 still belongs to P3's historical interval, not P4's. If source timestamps are untrusted, mark `UNKNOWN_EVIDENCE` and re-verify.

## 4. Changing Keys: The Same Entity Can Have Multiple Codes Over Time

Unlike code reuse, a **key change** means a single identity continues to exist while adopting a new business alias:

| Identity | Key | Effective Interval |
| --- | --- | --- |
| P5 | `C400` | 11/01 to before 12/04 |
| P5 | `C401` | From 12/04 onward |

A data warehouse must preserve all three pieces of information:

1. **`identity_id=P5`**: identifies the same customer along the timeline.
2. **`external_key`**: code published by the source system during that period.
3. **Effective interval**: tracks when each code was valid and which source authorized the change.

Do not simply run:

~~~sql
-- Anti-pattern: mutating codes directly across all historical facts
-- without a mapping table and audit trail destroys historical context.
UPDATE some_order_fact
SET external_customer_code = 'C401'
WHERE external_customer_code = 'C400';
~~~

The exercise does not run that `UPDATE` because the table does not exist; it is a **design anti-pattern**. Rewriting all history can erase old invoice codes, break links to source documents, or cause replays to yield results different from earlier runs.

### 4.1. SCD Type 2 and Identity Bridges

A system typically separates:

- **Identity registry/bridge:** relation `(source, tenant, external_key, valid_from, valid_to) → identity_id`.
- **Current dimension:** latest attributes of the identity.
- **Historical/SCD Type 2 dimension:** attribute versions, each with its own `customer_sk`.
- **Fact:** retains the original event code and, once verified, links to `identity_id` plus the point-in-time dimension version key.

Do not equate a dimension version's `customer_sk` with the stable identity. SCD2 can generate multiple surrogate row keys for **the same P5**. For cross-time reporting, group by the governed entity identity and preserve historical transactions per business logic.

### 4.2. Common Mistakes When Keys Change

- Merging two identities because they held the same code at different times without checking time intervals.
- Splitting P5 into two people because C400 and C401 differ.
- Deleting all historical facts carrying C400 once C400 expires.
- Using phone number/email as permanent identity.
- Silently rewriting old codes to new codes in raw data without preserving `original_key` and versioned mappings.
- Failing to check downstream references, producing orphans after a key change.

## 5. PostgreSQL Practice: Simulating All Three Issues

The SQL statements below execute **sequentially in one PostgreSQL session**, using temporary tables so learners can practice without writing to production. All timestamps are in UTC, and all data is synthetic.

### 5.1. Creating Key Assignment History

~~~sql
CREATE TEMP TABLE key_assignments (
    assignment_id bigint PRIMARY KEY,
    source_system text NOT NULL,
    tenant_id     text NOT NULL,
    external_key  text NOT NULL,
    identity_id   text NOT NULL,
    valid_from    timestamptz NOT NULL,
    valid_to      timestamptz,
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);

INSERT INTO key_assignments
    (assignment_id, source_system, tenant_id,
     external_key, identity_id, valid_from, valid_to)
VALUES
    (1, 'CRM', 'A', 'C100', 'P1',
     '2026-11-01 00:00+00', NULL),
    (2, 'CRM', 'B', 'C100', 'P8',
     '2026-11-01 00:00+00', NULL),
    (3, 'CRM', 'A', 'C200', 'P2',
     '2026-11-01 00:00+00', NULL),
    (4, 'CRM', 'A', 'C300', 'P3',
     '2026-11-01 00:00+00', '2026-12-05 00:00+00'),
    (5, 'CRM', 'A', 'C300', 'P4',
     '2026-12-08 00:00+00', NULL),
    (6, 'CRM', 'A', 'C400', 'P5',
     '2026-11-01 00:00+00', '2026-12-04 00:00+00'),
    (7, 'CRM', 'A', 'C401', 'P5',
     '2026-12-04 00:00+00', NULL),
    (8, 'CRM', 'A', 'C500', 'P6',
     '2026-11-01 00:00+00', NULL),
    (9, 'CRM', 'A', 'C500', 'P7',
     '2026-12-01 00:00+00', NULL);
~~~

The registry has **9 assignments**. C300 is assigned sequentially to P3 then P4; C400/C401 are two consecutive aliases for P5; C100 is used independently in tenants A and B. **The two C500 assignments (P6/P7) intentionally overlap** to test registry quality checks. This is **illustrative erroneous data**; production systems must prevent such concurrent assignments.

### 5.2. Creating 16 Source Event Receipts

An event has a stable `event_id` across retries. `person_ref` in the sample is a stable identifier **provided by an authoritative identity system** to verify mapping (not inferred from name/phone). One event lacks `person_ref` to illustrate the unverified state.

~~~sql
CREATE TEMP TABLE raw_customer_events (
    ingest_row_id bigint PRIMARY KEY,
    source_system text NOT NULL,
    tenant_id     text NOT NULL,
    event_id      text,
    external_key  text,
    person_ref    text,
    observed_at   timestamptz NOT NULL,
    ingested_at   timestamptz NOT NULL
);

INSERT INTO raw_customer_events
    (ingest_row_id, source_system, tenant_id, event_id,
     external_key, person_ref, observed_at, ingested_at)
VALUES
    (1,  'CRM','A','E001','C100','P1',
     '2026-12-02 08:00+00','2026-12-02 08:02+00'),
    (2,  'CRM','B','E002','C100','P8',
     '2026-12-02 08:05+00','2026-12-02 08:06+00'),
    (3,  'CRM','A','E003',NULL,'P10',
     '2026-12-02 08:10+00','2026-12-02 08:11+00'),
    (4,  'CRM','A','E004','   ','P11',
     '2026-12-02 08:12+00','2026-12-02 08:13+00'),
    (5,  'CRM','A','E005','C300','P3',
     '2026-12-03 09:00+00','2026-12-10 09:05+00'),
    (6,  'CRM','A','E006','C300','P4',
     '2026-12-09 09:00+00','2026-12-09 09:02+00'),
    (7,  'CRM','A','E007','C400','P5',
     '2026-12-03 10:00+00','2026-12-03 10:02+00'),
    (8,  'CRM','A','E008','C401','P5',
     '2026-12-05 10:00+00','2026-12-05 10:02+00'),
    (9,  'CRM','A','E009','C400','P5',
     '2026-12-06 10:00+00','2026-12-06 10:02+00'),
    (10, 'CRM','A','E010','C500','P6',
     '2026-12-03 10:00+00','2026-12-03 10:02+00'),
    (11, 'CRM','A','E011','C999','P12',
     '2026-12-09 10:00+00','2026-12-09 10:02+00'),
    (12, 'CRM','A','E012','C200','P2',
     '2026-12-09 10:30+00','2026-12-09 10:31+00'),
    (13, 'CRM','A','E012','C200','P2',
     '2026-12-09 10:30+00','2026-12-09 10:33+00'),
    (14, 'CRM','A','E013','C300','P3',
     '2026-12-09 11:00+00','2026-12-09 11:02+00'),
    (15, 'CRM','A','E014','C200',NULL,
     '2026-12-10 10:00+00','2026-12-10 10:02+00'),
    (16, 'CRM','A','E015','C100','P9',
     '2026-12-10 10:30+00','2026-12-10 10:32+00');
~~~

Notable cases:

- **E001 and E002:** same `C100` across tenants A and B; mapping to P1/P8 is valid.
- **E003–E004:** missing business key (`NULL` or whitespace only).
- **E005:** historical event on 12/03 arriving very late on 12/10; must link C300 to **P3**, not the current P4.
- **E006:** C300 on 12/09 links to P4 per reissue history.
- **E007 and E008:** P5 validly transitions C400 → C401.
- **E009:** still uses C400 after that key expired.
- **E010:** C500 is concurrently assigned to P6 and P7; do not pick one row by chance.
- **E011:** C999 has no active assignment in the registry.
- **E012:** same `event_id` arrives twice; identical business payload, second receipt is a retry.
- **E013:** still sends C300/P3 on 12/09, when C300 belonged to P4.
- **E014:** has C200 yet lacks `person_ref`, so input identity cannot be verified.
- **E015:** C100/A belongs to P1, yet the event references P9.

### 5.3. Checking Event Duplicates Without Wrongly Merging Customers

~~~sql
CREATE TEMP VIEW normalized_intake AS
SELECT
    r.*,
    NULLIF(BTRIM(event_id), '') AS event_key,
    NULLIF(UPPER(BTRIM(external_key)), '') AS key_norm,
    ROW_NUMBER() OVER (
        PARTITION BY
            source_system, tenant_id, NULLIF(BTRIM(event_id), '')
        ORDER BY ingested_at, ingest_row_id
    ) AS occurrence_no
FROM raw_customer_events r;

-- In the sample, event_id is always present. For blank event_ids in
-- real data: never collapse all NULLs into one event.
CREATE TEMP VIEW canonical_events AS
SELECT *
FROM normalized_intake
WHERE event_key IS NULL OR occurrence_no = 1;

SELECT
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
        WHERE event_key IS NOT NULL AND occurrence_no > 1
    ) AS duplicate_retry_rows,
    COUNT(*) FILTER (WHERE event_key IS NULL) AS missing_event_id_rows
FROM normalized_intake;
~~~

Result: **16 physical rows**, **1 duplicate receipt** (E012 row 13), **0 missing-event-ID receipts**; leaving **15 canonical events**. `event_id` is the event key within `(source_system, tenant_id)`, not the customer key; multiple events for the same C300 over time are not retries of each other.

Only drop retries safely when **business payloads across receipts of the same event ID truly match**. Check:

~~~sql
SELECT
    source_system, tenant_id, event_key,
    COUNT(*) AS received_copies,
    COUNT(DISTINCT ROW(
        key_norm, person_ref, observed_at
    )) AS distinct_business_payloads
FROM normalized_intake
WHERE event_key IS NOT NULL
GROUP BY source_system, tenant_id, event_key
HAVING COUNT(*) > 1;
~~~

E012 has `received_copies=2`, `distinct_business_payloads=1`. If the same event ID has **differing payloads**, record `EVENT_ID_PAYLOAD_CONFLICT` and keep evidence; do not silently pick the earliest `ingested_at` and drop the rest. In the example, canonical selects the first receipt to illustrate a safe retry.

## 6. Detecting Unsafe Key Reassignment

### 6.1. Checking Overlapping Effective Intervals

For two assignments A and B sharing `(source, tenant, key)`, half-open intervals intersect when:

\[
A.from < B.to \quad \text{and}\quad B.from < A.to,
\]

with `valid_to=NULL` interpreted as having no end bound.

~~~sql
SELECT
    a.source_system,
    a.tenant_id,
    a.external_key,
    a.assignment_id AS first_assignment_id,
    a.identity_id AS first_identity,
    b.assignment_id AS second_assignment_id,
    b.identity_id AS second_identity
FROM key_assignments a
JOIN key_assignments b
  ON a.assignment_id < b.assignment_id
 AND a.source_system = b.source_system
 AND a.tenant_id = b.tenant_id
 AND a.external_key = b.external_key
 AND a.valid_from < COALESCE(
        b.valid_to, 'infinity'::timestamptz
     )
 AND b.valid_from < COALESCE(
        a.valid_to, 'infinity'::timestamptz
     )
ORDER BY a.external_key, a.assignment_id;
~~~

Result: **1 conflict pair** between assignments **8 and 9**, sharing `CRM/A/C500` concurrently belonging to P6/P7. Conversely, `C300` is assigned to P3/P4 in **two non-intersecting intervals**, so it is not flagged for overlap.

A query counting only `COUNT(DISTINCT identity_id)>1` on the same key flags both **C300 and C500**; it **fails to distinguish valid temporal reuse from concurrent key assignment**.

If the registry runs on PostgreSQL with GiST exclusion constraint support, overlaps can be blocked at the data layer:

~~~sql
-- Illustrative migration design; DO NOT run on the sample registry
-- which intentionally holds conflicting C500 (the command will fail).
-- The btree_gist extension may require extension-creation privileges.
-- CREATE EXTENSION IF NOT EXISTS btree_gist;
--
-- ALTER TABLE key_assignments
-- ADD CONSTRAINT one_identity_per_key_interval
-- EXCLUDE USING gist (
--   source_system WITH =,
--   tenant_id WITH =,
--   external_key WITH =,
--   tstzrange(valid_from, valid_to, '[)') WITH &&
-- );
~~~

The exclusion constraint even prevents two assignments of the same identity from accidentally overlapping intervals. In production, also handle concurrent transactions, code-issuing authorization, gap/cooldown checks if applicable, and historical data migration before enabling the constraint.

### 6.2. Do Not Treat Every Reuse as a Conflict

~~~sql
SELECT
    source_system, tenant_id, external_key,
    COUNT(DISTINCT identity_id) AS historical_owners
FROM key_assignments
GROUP BY source_system, tenant_id, external_key
HAVING COUNT(DISTINCT identity_id) > 1
ORDER BY external_key;
~~~

This query returns both `C300` and `C500`; it is a list of **histories to inspect**, not proof of erroneous assignment. Only an **effective-interval intersection** check reveals whether overlap exists. If policy prohibits reuse **permanently**, then C300 must also be considered a contract violation—but that is a **different business rule**.

## 7. Resolving Each Event Against the Registry at the Right Point in Time

### 7.1. Mapping by Event Time, Not Ingest Time

~~~sql
CREATE TEMP VIEW resolved_events AS
SELECT
    e.ingest_row_id,
    e.source_system,
    e.tenant_id,
    e.event_key,
    e.key_norm,
    e.person_ref,
    e.observed_at,
    e.ingested_at,
    m.active_assignments,
    m.registered_identity,
    CASE
        WHEN e.event_key IS NULL
            THEN 'MISSING_EVENT_ID'
        WHEN e.key_norm IS NULL
            THEN 'MISSING_KEY'
        WHEN m.active_assignments = 0
            THEN 'NO_ACTIVE_ASSIGNMENT'
        WHEN m.active_assignments > 1
            THEN 'AMBIGUOUS_ACTIVE_KEY'
        WHEN e.person_ref IS NULL
            THEN 'IDENTITY_UNVERIFIED'
        WHEN e.person_ref IS DISTINCT FROM m.registered_identity
            THEN 'IDENTITY_MISMATCH'
        ELSE 'VERIFIED_MATCH'
    END AS resolution_status
FROM canonical_events e
CROSS JOIN LATERAL (
    SELECT
        COUNT(*) AS active_assignments,
        MIN(k.identity_id) AS registered_identity
    FROM key_assignments k
    WHERE k.source_system = e.source_system
      AND k.tenant_id = e.tenant_id
      AND k.external_key = e.key_norm
      AND e.observed_at >= k.valid_from
      AND (
          k.valid_to IS NULL OR e.observed_at < k.valid_to
      )
) m;
~~~

`MIN(identity_id)` may serve as a **representative value only after verifying exactly one assignment exists**. When `active_assignments>1`, the outcome must be `AMBIGUOUS_ACTIVE_KEY`; never use MIN to pick a winner.

In systems with retroactive events, versions separated from `observed_at`, or commit-time processing, use the timestamp/sequence **designated by the contract as the key's effective time**. `observed_at` in the example is assumed trustworthy and represents business time.

### 7.2. Reading Classification Results

~~~sql
SELECT
    ingest_row_id,
    event_key,
    tenant_id,
    key_norm,
    person_ref,
    registered_identity,
    active_assignments,
    resolution_status
FROM resolved_events
ORDER BY ingest_row_id;

SELECT resolution_status, COUNT(*) AS events
FROM resolved_events
GROUP BY resolution_status
ORDER BY resolution_status;
~~~

Expected results:

| Status | Canonical Events | Representative Rows |
| --- | ---: | --- |
| `VERIFIED_MATCH` | **7** | E001, E002, E005, E006, E007, E008, E012 |
| `MISSING_KEY` | **2** | E003, E004 |
| `NO_ACTIVE_ASSIGNMENT` | **2** | E009, E011 |
| `AMBIGUOUS_ACTIVE_KEY` | **1** | E010 |
| `IDENTITY_MISMATCH` | **2** | E013, E015 |
| `IDENTITY_UNVERIFIED` | **1** | E014 |
| **Total canonical** | **15** | One E012 retry was removed from the canonical set. |

Important details:

- E005 arrived late on **12/10**, yet its `observed_at` is **12/03**, so it maps properly to **P3**.
- E006 shares key C300, yet its `observed_at` is **12/09**, mapping to **P4**.
- E007 and E008 carry **two codes C400/C401** yet both map to **P5**.
- E009 used C400 after expiration; do not arbitrarily rewrite it to C401 without transition evidence in the source contract.
- E010 has two active assignments; investigate the registry before proceeding.
- E014 lacks `person_ref`; the registry identifies an identity for C200, yet **it cannot be verified against the identity the event intended**.
- E013 and E015 are cases of **conflicting identity evidence** under an authoritative source model.

Not every non-passing status is a "duplicate key." `MISSING_KEY` belongs to completeness, `NO_ACTIVE_ASSIGNMENT` can stem from referential errors or sync lag, `IDENTITY_MISMATCH` is an identity consistency/accuracy issue, and `AMBIGUOUS_ACTIVE_KEY` is a registry uniqueness violation.

## 8. Metrics to Report Together

~~~sql
WITH s AS (
    SELECT
        COUNT(*) AS checked_canonical_events,
        COUNT(*) FILTER (
            WHERE active_assignments = 1
        ) AS uniquely_mapped_events,
        COUNT(*) FILTER (
            WHERE resolution_status = 'VERIFIED_MATCH'
        ) AS verified_matches,
        COUNT(*) FILTER (
            WHERE resolution_status = 'IDENTITY_MISMATCH'
        ) AS identity_mismatches,
        COUNT(*) FILTER (
            WHERE resolution_status = 'MISSING_KEY'
        ) AS missing_key_events,
        COUNT(*) FILTER (
            WHERE resolution_status = 'AMBIGUOUS_ACTIVE_KEY'
        ) AS ambiguous_events
    FROM resolved_events
)
SELECT
    *,
    verified_matches + identity_mismatches AS comparable_events,
    ROUND(
        100.0 * uniquely_mapped_events
              / NULLIF(checked_canonical_events, 0), 2
    ) AS unique_mapping_coverage_pct,
    ROUND(
        100.0 * verified_matches
              / NULLIF(verified_matches + identity_mismatches, 0), 2
    ) AS verified_identity_match_pct,
    ROUND(
        100.0 * verified_matches
              / NULLIF(checked_canonical_events, 0), 2
    ) AS confirmed_match_over_canonical_pct
FROM s;
~~~

Results for the sample:

| Metric | Value | Interpretation |
| --- | ---: | --- |
| `raw_received_rows` | **16** | Includes retry events. |
| `canonical_events` | **15** | After dropping one identical-payload E012 copy. |
| `duplicate_retry_rows` | **1** | 1/16 = **6.25%** duplicate receipts. |
| `missing_key_events` | **2** | 2/15 ≈ **13.33%** canonical events missing business key. |
| `uniquely_mapped_events` | **10** | Exactly one effective assignment (including one event missing `person_ref` and two mismatches). |
| `unique_mapping_coverage_pct` | **66.67%** | 10/15 mapped to **one** assignment. Does not yet prove event identity matches. |
| `comparable_events` | **9** | Have both `person_ref` and one assignment to compare true/false. |
| `verified_matches` | **7** | Matched registry at the right point in time. |
| `identity_mismatches` | **2** | Confirmed event identity does not match registry. |
| `verified_identity_match_pct` | **77.78%** | 7/9 **over the comparable subset**. |
| `confirmed_match_over_canonical_pct` | **46.67%** | 7/15 verified match; must not be called overall accuracy rate. |
| `ambiguous_events` | **1** | E010 belongs to an overlapping registry group. |

**Do not sum failure counts across multiple rules as erroneous row counts.** One event can both lack a key and arrive late; one registry can both overlap and have orphan records. Report affected canonical event counts, conflicting key groups, and overlapping assignment counts **separately**.

Ratios with a denominator of 0 must be represented as `NULL` or `NO_DATA`, accompanied by checking whether data ought to have existed. When aggregating across tenants/sources, sum **numerators and denominators over disjoint scopes** before dividing; do not average percentages across tenants of different sizes.

## 9. Preserving Fact History When Business Keys Change

For example, P5 transitions from C400 to C401. Two transactions on two different dates may need to appear together under identity P5 in customer-lifetime reporting while still preserving the code shown on the original documents.

~~~sql
WITH order_facts(
    fact_id, source_system, tenant_id, external_key,
    occurred_at, amount_vnd
) AS (
    VALUES
      (101, 'CRM'::text, 'A'::text, 'C400'::text,
       TIMESTAMPTZ '2026-12-03 12:00+00', 10000::numeric),
      (102, 'CRM', 'A', 'C401',
       TIMESTAMPTZ '2026-12-05 12:00+00', 20000::numeric)
),
resolved_facts AS (
    SELECT
        f.fact_id,
        f.external_key AS original_customer_key,
        f.amount_vnd,
        k.identity_id
    FROM order_facts f
    JOIN key_assignments k
      ON k.source_system = f.source_system
     AND k.tenant_id = f.tenant_id
     AND k.external_key = f.external_key
     AND f.occurred_at >= k.valid_from
     AND (k.valid_to IS NULL OR f.occurred_at < k.valid_to)
)
SELECT
    identity_id,
    COUNT(*) AS transactions,
    SUM(amount_vnd) AS amount_vnd
FROM resolved_facts
GROUP BY identity_id;
~~~

Result: **P5 has 2 transactions totaling 30,000 VND**. Grouping directly by `external_key` splits the two transactions into C400 and C401. Joining facts to mappings **without time bounds** on reused group C300 or conflicting group C500 can **multiply rows or attach the wrong identity**.

In production, add reconciliation: every eligible fact must find **exactly one** mapping; any fact finding 0 or multiple mappings must be reported separately. A plain `INNER JOIN` can silently hide unmatched facts.

### 9.1. Preserving Referential Integrity and Lineage

When codes change, downstream systems may continue sending old keys. Therefore:

- Retain `original_external_key` and `source_system/tenant` in raw/audit zones.
- Store mappings with `valid_from/valid_to`, version, change reason, and confirming person/source.
- Use `identity_id` for entity linking once verified; use point-in-time `customer_sk` when historical dimensions are needed.
- Notify producers/consumers of key transitions per the data contract and define compatibility windows.
- Run anti-join checks to find facts lacking a valid assignment at event time.
- Reconcile row counts, key counts, and monetary totals before and after mapping; never let a 1:N JOIN inflate revenue reports.

## 10. Java 17+ Point-in-Time Checking by Effective Interval

SQL suits profiling and large-scale overlap checks. Java is useful for validating events at ingestion or when services need real-time decisions. The example uses **Java 17+** standard libraries; assume the assignment list comes from an approved registry snapshot.

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public class TemporalIdentityResolver {
    enum Status {
        VERIFIED_MATCH,
        MISSING_EVENT_ID,
        MISSING_KEY,
        NO_ACTIVE_ASSIGNMENT,
        AMBIGUOUS_ACTIVE_KEY,
        IDENTITY_UNVERIFIED,
        IDENTITY_MISMATCH,
        UNKNOWN_EVIDENCE
    }

    record Assignment(
        String source, String tenant, String key,
        String identity, Instant validFrom, Instant validTo
    ) {}

    record Event(
        String eventId, String source, String tenant,
        String externalKey, String personRef, Instant observedAt
    ) {}

    record Decision(Status status, String resolvedIdentity) {}

    static String normalizeKey(String raw) {
        if (raw == null || raw.isBlank()) return null;
        return raw.strip().toUpperCase(Locale.ROOT);
    }

    static Decision resolve(Event event, List<Assignment> registry) {
        if (event == null || registry == null
                || event.source() == null || event.tenant() == null
                || event.observedAt() == null) {
            return new Decision(Status.UNKNOWN_EVIDENCE, null);
        }
        if (event.eventId() == null || event.eventId().isBlank()) {
            return new Decision(Status.MISSING_EVENT_ID, null);
        }

        String key = normalizeKey(event.externalKey());
        if (key == null) {
            return new Decision(Status.MISSING_KEY, null);
        }

        List<Assignment> active = new ArrayList<>();
        for (Assignment a : registry) {
            if (!Objects.equals(event.source(), a.source())
                    || !Objects.equals(event.tenant(), a.tenant())
                    || !Objects.equals(key, a.key())) {
                continue;
            }
            if (a.validFrom() == null) {
                return new Decision(Status.UNKNOWN_EVIDENCE, null);
            }
            if (!event.observedAt().isBefore(a.validFrom())
                    && (a.validTo() == null
                        || event.observedAt().isBefore(a.validTo()))) {
                active.add(a);
            }
        }

        if (active.isEmpty()) {
            return new Decision(Status.NO_ACTIVE_ASSIGNMENT, null);
        }
        if (active.size() > 1) {
            return new Decision(Status.AMBIGUOUS_ACTIVE_KEY, null);
        }
        String identity = active.get(0).identity();
        if (identity == null || identity.isBlank()) {
            return new Decision(Status.UNKNOWN_EVIDENCE, null);
        }
        if (event.personRef() == null || event.personRef().isBlank()) {
            return new Decision(Status.IDENTITY_UNVERIFIED, identity);
        }
        if (!identity.equals(event.personRef())) {
            return new Decision(Status.IDENTITY_MISMATCH, identity);
        }
        return new Decision(Status.VERIFIED_MATCH, identity);
    }

    public static void main(String[] args) {
        Instant nov = Instant.parse("2026-11-01T00:00:00Z");
        Instant endOld = Instant.parse("2026-12-05T00:00:00Z");
        Instant startNew = Instant.parse("2026-12-08T00:00:00Z");

        List<Assignment> registry = List.of(
            new Assignment("CRM", "A", "C300", "P3",
                nov, endOld),
            new Assignment("CRM", "A", "C300", "P4",
                startNew, null)
        );

        Event historical = new Event(
            "E005", "CRM", "A", "C300", "P3",
            Instant.parse("2026-12-03T09:00:00Z")
        );
        Event afterReuse = new Event(
            "E006", "CRM", "A", "C300", "P4",
            Instant.parse("2026-12-09T09:00:00Z")
        );
        Event wrongPerson = new Event(
            "E013", "CRM", "A", "C300", "P3",
            Instant.parse("2026-12-09T11:00:00Z")
        );

        System.out.println(resolve(historical, registry));
        // VERIFIED_MATCH / P3
        System.out.println(resolve(afterReuse, registry));
        // VERIFIED_MATCH / P4
        System.out.println(resolve(wrongPerson, registry));
        // IDENTITY_MISMATCH / P4
    }
}
~~~

The Java example illustrates **resolving a single event that already has complete metadata**, without yet handling retries, missing-manifest events, source-timezone effectiveness, concurrent transaction logic, or stale registry caches. In production, track `registry_snapshot_id`, `rule_version`, assignment-list completeness, and **ensure lookups never arbitrarily select one mapping when multiple results exist**.

Without an authoritative `person_ref`, do not turn a single mapping match into "proven the event belongs to the right person." You may use the mapping-proposed identity for restricted provisional handling, while keeping `IDENTITY_UNVERIFIED` until evidence suffices.

## 11. Quality Gate: Blocking Bad Identities Before Publication

An illustrative policy for customer data used in payments:

| Rule | Severity | Decision |
| --- | --- | --- |
| `MISSING_EVENT_ID` or duplicate event ID with conflicting payload | **BLOCK** | Must not blindly deduplicate or create a new business event. |
| `MISSING_KEY` when customer code is required | **BLOCK** | Quarantine; require source correction or authoritative identity. |
| `AMBIGUOUS_ACTIVE_KEY` / overlapping registry intervals | **BLOCK** | Do not misattach identity; isolate conflicting key. |
| `IDENTITY_MISMATCH` | **BLOCK** | Reconcile identity system and source event. |
| `NO_ACTIVE_ASSIGNMENT` | **HOLD** before SLA, **BLOCK** after SLA | May be unsynced mapping or obsolete code; investigate. |
| `IDENTITY_UNVERIFIED` | **HOLD** if consumer requires attestation, **BLOCK** past deadline | Do not assign `VERIFIED_MATCH` without evidence. |
| Retry of same event/payload | WARN or operational metric | Allow idempotent dedup; keep monitoring retry frequency. |
| Late-arriving event with accurate historical mapping | WARN / separate SLA evaluation | Do not bind to current identity merely due to late arrival. |

In the sample set, there is **C500 registry overlap** as well as `MISSING_KEY`, `AMBIGUOUS_ACTIVE_KEY`, and `IDENTITY_MISMATCH` events; hence a gate requiring verified identity for **all** records before publishing the entire batch will **BLOCK**. Even though **7/15 canonical events** matched, that is insufficient to declare the whole set ready for financial reporting.

Row-level gates can quarantine failing events, yet **partial publish** is appropriate only when consumers accept incomplete data and have manifests, accepted/quarantined counts, identity coverage, registry version, and a clear replay plan.

### 11.1. Fields to Persist

| Result Field | Meaning |
| --- | --- |
| `event_id`, `ingest_row_id` | Distinguishes business event from technical receipt. |
| `source_system`, `tenant_id`, `external_key_raw`, `normalized_key` | Namespace and normalization audit trail. |
| `identity_id`, `assignment_id` | Verified entity linkage result, if available. |
| `observed_at`, `ingested_at`, `registry_snapshot_id` | Business time, ingestion time, and mapping version. |
| `resolution_status`, `rule_code`, `severity` | Outcome classification and reason. |
| `policy_version`, `evaluation_run_id`, `as_of` | Reproducibility and auditing of decisions. |
| `recheck_due_at`, `quarantine_ref` | Re-verification schedule and error evidence. |

Customer identifying data can be sensitive: never place customer codes or personal information in time-series metric labels; use only `source_system`, tenant, partition, status, and rule code, keeping details in access-controlled storage.

## 12. Monitoring and Detecting Key Anomalies

Data can change its code-issuing mechanism after an application update. Therefore, in addition to per-event checks, profile by **source, tenant, partition, schema version, and time**.

| Metric | Formula / Unit | Signal Requiring Investigation |
| --- | --- | --- |
| `missing_key_pct` | Rows missing key / rows requiring key | Producer dropped ID field or substituted placeholders. |
| `duplicate_retry_rows` | Excess receipts sharing event ID/payload | Retry spike; consumer lost idempotency. |
| `payload_conflict_count` | Event IDs with multiple business payloads | Improper event ID reuse or unversioned event edits. |
| `registry_overlap_pairs` | Assignment pairs sharing namespace/key with intersecting intervals | Code issuer created overlap or non-atomic history update. |
| `no_active_assignment_pct` | Canonical events without point-in-time mapping / canonical events | Mapping lag or obsolete code. |
| `identity_mismatch_pct` | Mismatches / events with exactly one mapping and `person_ref` | Source sent wrong identity or registry error. |
| `key_reuse_count` | Codes assigned to multiple identities over time | Evaluate reuse/cooldown policy; **not automatically an error**. |
| `key_change_count` | Identities holding multiple distinct aliases over time | Track code transitions and downstream orphans. |
| `mapping_resolution_latency` | Time from detecting missing mapping to resolution | Monitor SLA and registry sync health. |
| `verified_match_coverage_pct` | VERIFIED_MATCH / canonical eligible events | Coverage of proven entity linkage. |

**Anomaly detection is not an error conclusion.** For instance, a system migration may validly cause many identities to change codes; confirm an error per contract only when overlapping mappings or unresolvable orphans appear. If retry rates spike suddenly, still check whether event IDs and payloads truly match before removing anything.

Never average percentages across groups of differing sizes; to obtain a system-wide rate, sum numerators and denominators over disjoint scopes before dividing.

### 12.1. Safe Investigation and Recovery

1. **Scope:** identify affected events, sources, tenants, namespaces, times, identities, and downstream tables.
2. **Preserve evidence:** raw events, event IDs, payloads, timestamps, assignment history, registry snapshot, rule version, and pre-fix outcomes.
3. **Differentiate root causes:** missing producer code, retry, policy-compliant key reuse, overlapping assignment error, delayed key-change mapping, out-of-order arrival, or wrong source identity.
4. **Fix at the authoritative system:** repair the registry or producer; do not update identities by matching names or picking MIN/MAX just to pass a gate.
5. **Preserve history:** fix mapping versions with explicit effective dates and an audit trail; ensure historical facts are not shifted to a new identity merely because an external key was reused.
6. **Idempotent replay:** use event IDs and source versions; prevent old events from overwriting new mappings; handle identical-payload retries.
7. **Reconcile again:** pre/post event counts, accepted/quarantined counts, reference keys, registry overlaps, total records, and downstream report totals.
8. **Issue a new decision:** rerun the quality gate on the new snapshot, linked to the prior evaluation; if republishing, perform controlled data versioning.

Never silently rewrite history and overwrite past quality gate statuses. Historical outcomes must remain reproducible against the exact registry snapshot used at that time.

## 13. Practice Exercises

Using `key_assignments`, `raw_customer_events`, `normalized_intake`, `canonical_events`, and `resolved_events` from this lesson:

1. **Key classification:** distinguish event ID, business key, identity ID, and surrogate key. Why is the same C100 in tenants A and B not a duplicate error?
2. **Missing keys:** compute the count of `NULL`/blank rows. Why is `COUNT(DISTINCT external_key)` insufficient to measure missing rows?
3. **Retries:** prove E012 has two receipts yet only one canonical event. Modify the second receipt's payload and explain why it is no longer eligible for silent deduplication.
4. **Temporal reuse:** verify C300/P3 on 12/03 and C300/P4 on 12/09 are both valid; explain why E013 on 12/09 is wrong.
5. **Late event:** E005 was received only on 12/10. If joined to the current mapping instead of history by `observed_at`, to whom would it be wrongly attached?
6. **Key changes:** query P5's two transactions across C400/C401. If grouped by `external_key`, how does the reported row count change?
7. **Overlaps:** run the overlapping-intervals query; explain why C500 fails while C300 passes. If the contract permanently bans reuse, how does the conclusion for C300 change?
8. **Metrics:** compute canonical events, `verified_match_pct`, mapping coverage, and unverified event counts. Distinguish `7/9` from `7/15`.
9. **Java:** run `TemporalIdentityResolver`; add a C300 event on 12/06 when the code is unassigned and a missing-key event.
10. **Quality gate:** design handling for E003, E009, E010, and E014 with deadline conditions; describe quarantine, evidence enrichment, and re-verification.
11. **Preventing mis-merges:** a vendor proposes using hashed email as a stable identity. List the issues when emails change/are reused and the personal-data controls required.
12. **Production hardening:** propose constraints, concurrent-assignment tests, mapping SLAs, and a way to measure orphan facts after a bulk key migration.

### Quick Check Answers

The sample set has **16 receipts**, **15 canonical events**, and **1 excess retry**. Among the canonical events: **7 VERIFIED_MATCH**, **2 MISSING_KEY**, **2 NO_ACTIVE_ASSIGNMENT**, **1 AMBIGUOUS_ACTIVE_KEY**, **2 IDENTITY_MISMATCH**, and **1 IDENTITY_UNVERIFIED**. The one-to-one mapping rate is **10/15 = 66.67%**; the match rate on comparable events is **7/9 = 77.78%**, while verified matches over all canonical events is **7/15 = 46.67%**. The registry has **1 overlapping interval pair** on C500. C300 has **two owners across disjoint intervals**, C400/C401 are **two codes for the same P5**, and C100 across two tenants does not conflict in namespace.

## Key Takeaways

**Uniqueness depends on grain, namespace, and effective time.** Missing keys must not be treated as known identities; retries of the same event ID differ from two distinct entities; business codes can be validly reused over time if intervals do not overlap; and an entity can change keys without becoming a new entity. Manage mapping history as **`(source, tenant, key, valid_from, valid_to) → identity_id`**, reconcile by business effective time, retain evidence, and separate **VERIFIED / UNKNOWN / CONFLICT**. Combine SQL, Java, profiling, quality gates, quarantine, and idempotent replays to prevent erroneous merges and splits before data is published.
