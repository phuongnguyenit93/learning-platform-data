# Duplicate Keys in the Source and Selecting a Representative Record

> **Module:** Database SQL  
> **Chapter:** Upsert and MERGE  
> **Lesson:** Duplicate Keys in the Source and Selecting a Representative Record

In data synchronization pipelines, an incoming batch very frequently contains **multiple records sharing the same business key**: a customer updated several times, a product changing price multiple times in one day, an event redelivered by a partner, or multiple systems supplying conflicting data. When loading that data into a target table via **UPSERT** or **MERGE**, the question is not only "if the key exists, update; otherwise, insert". You must also answer:

**If the source contains multiple rows for the same key, which row is authorized to represent that entity for this update?**

Some DBMSs reject operations where multiple source rows affect a single target row; others process rows in some order without knowing which version is right. Selecting a representative record must follow **explicit business rules**, typically implemented via **ROW_NUMBER() OVER(PARTITION BY ... ORDER BY ...)** before running MERGE/UPSERT.

---

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish per-row surrogate keys, business keys, composite keys, and target UNIQUE/PRIMARY KEY constraints.
- Distinguish **duplicate keys within the source** from **key conflicts between source and target**.
- Categorize source duplicates caused by retries, multiple versions, conflicting payloads, and key normalization bugs.
- Explain why DISTINCT, GROUP BY, MAX, RANK, and DENSE_RANK usually fail to guarantee one representative record.
- Write CTEs with ROW_NUMBER to select **at most one complete row per key** in deterministic order.
- Design precedence rules using version, event time, source authority, ingestion time, and tie-breaker keys.
- Understand how NULLs, collations, case sensitivity, tenants, and late-arriving data affect winner selection.
- Prepare a deduplicated source before PostgreSQL ON CONFLICT, SQL Server MERGE, Oracle MERGE, MySQL ON DUPLICATE KEY UPDATE, SQLite UPSERT, and BigQuery MERGE.
- Protect target tables against older-version overwrites, handle DELETE events, and handle delta payloads.
- Organize staging, quarantine, auditing, reconciliation metrics, idempotency, and concurrency testing.

## 2. Sample Problem: One Product Appearing Multiple Times

Suppose table **su_kien_san_pham** receives events from multiple sources. Key columns:

- **ingest_id**: unique ID of each ingestion row.
- **batch_id**: sync batch identifier.
- **tenant_id** and **ma_san_pham**: two components of the business key.
- **event_version**: version supplied by the source/canonical stream.
- **event_at**: timestamp when the event occurred or took effect.
- **ingested_at**: timestamp when the current system received the event.
- **source_priority**: source precedence rank, if defined.
- **gia**, **trang_thai**: payload attributes to update.
- **operation_type**: event type, such as UPSERT or DELETE.

Example batch:

| ingest_id | tenant | product | version | event_at | priority | price |
|---:|---|---|---:|---|---:|---:|
| 101 | T1 | P01 | 7 | 2026-10-01 09:00 | 10 | 100000 |
| 102 | T1 | P01 | 8 | 2026-10-03 09:00 | 10 | 110000 |
| 103 | T1 | P01 | 8 | 2026-10-03 09:00 | 20 | 120000 |
| 104 | T1 | P02 | 3 | 2026-10-02 10:00 | 10 | 200000 |
| 105 | T1 | P02 | 2 | 2026-10-04 09:00 | 10 | 180000 |
| 106 | T2 | P01 | 2 | 2026-10-03 14:00 | 10 | 900000 |
| 107 | T1 | P03 | 1 | 2026-10-05 08:00 | 10 | 50000 |
| 108 | T1 | P03 | 1 | 2026-10-05 08:00 | 10 | 50000 |

Observations:

1. **T1/P01** has three records; the highest version is 8, yet two rows share version 8 with **differing prices**.
2. **T1/P02** has versions 3 and 2. Version 2 has a later event timestamp, yet if version is the authoritative measure, **v3 still wins**.
3. **T2/P01** does not collide with T1/P01 when tenant is part of the key.
4. **T1/P03** has two identical payloads in the sample, likely a duplicate transmission.

Hypothetical goal: update **san_pham_hien_tai** so it ends with **one row per (tenant_id,ma_san_pham) pair**.

### 2.1. Target Table

~~~sql
CREATE TABLE san_pham_hien_tai (
    tenant_id VARCHAR(20) NOT NULL,
    ma_san_pham VARCHAR(30) NOT NULL,
    gia DECIMAL(14, 2),
    trang_thai VARCHAR(20),
    event_version BIGINT NOT NULL,
    source_priority INTEGER,
    source_ingest_id BIGINT,
    updated_at TIMESTAMP,
    PRIMARY KEY (tenant_id, ma_san_pham)
);
~~~

The target PRIMARY KEY guarantees two rows cannot share the same **key pair**. It does not by itself specify which source record must be chosen.

### 2.2. Staging Table

~~~sql
CREATE TABLE su_kien_san_pham (
    ingest_id BIGINT PRIMARY KEY,
    batch_id VARCHAR(40) NOT NULL,
    tenant_id VARCHAR(20),
    ma_san_pham VARCHAR(30),
    event_version BIGINT,
    event_at TIMESTAMP,
    ingested_at TIMESTAMP NOT NULL,
    source_priority INTEGER NOT NULL,
    gia DECIMAL(14, 2),
    trang_thai VARCHAR(20),
    operation_type VARCHAR(15) NOT NULL
);
~~~

Source rows can have distinct `ingest_id` values while sharing the same business key. When building real staging tables, enforce which fields are accepted from upstream systems and which may be NULL.

## 3. Distinguishing Two Kinds of Conflicts

**Type A — duplicate keys already inside the source.** The batch has 101, 102, 103 all for T1/P01, even if the target table is completely empty.

**Type B — source has one row per key, but that key already exists in the target.** For instance, source sends T1/P01 version 8 while target holds T1/P01 version 7. That is the classic upsert scenario: UPDATE instead of INSERT.

`ON CONFLICT` and `MERGE` mainly decide **INSERT/UPDATE/DELETE relative to target state**. They **do not automatically pick the latest version among multiple competing candidates for the same key inside the source**.

Diagram:

~~~text
Raw source (possibly multiple rows/key)
             |
             v
    Validate & normalize keys
             |
             v
     Detect duplicates & conflicts
             |
             v
    Rank and pick winner
      at most one row/key
             |
             v
       UPSERT or MERGE
          /       \
    in target   not in target
     UPDATE       INSERT
     or SKIP
~~~

## 4. The Business Key Must Match the Target Grain

Having a unique **ingest_id** per raw row does not mean one unique product: P01 appears across three `ingest_id`s.

If the target table has a composite key:

~~~sql
PRIMARY KEY (tenant_id, ma_san_pham)
~~~

then winner selection must group on the exact same columns:

~~~sql
PARTITION BY tenant_id, ma_san_pham
~~~

If you only `PARTITION BY ma_san_pham`, T1/P01 and T2/P01 get lumped into one group, mixing prices and tenants.

Other domains may require **currency, country, channel, price_type, or valid_from**. Before deduplicating, establish **what a single row in the target represents (grain)**.

### 4.1. Current Snapshot vs. History Tables Differ

- **Current-state table:** one row per product; keeping the latest effective version fits.
- **Daily snapshot:** one row per (product, date); never collapse across dates.
- **SCD Type 2/history:** multiple records sharing a business key across non-overlapping validity intervals must all be retained.
- **Event ledger:** every valid event may deserve a row; never drop intermediate events just because you want one winner.

A record counts as a "duplicate" only relative to the key and grain of a **specific target table**.

## 5. Types of Duplicates and Different Handling Strategies

| Duplicate Type | Example | Approach |
|---|---|---|
| Retransmitted same event ID | E123 received twice | Deduplicate by event ID, keep audit |
| Two rows with identical payload | Same code, version, price | Pick one deterministically by ingestion ID |
| Multiple valid versions | v7, v8 for same product | Pick v8 for current-state |
| Late-arriving event | v7 received after v8 | Do not overwrite target backward |
| Two rows, same version, differing payload | v8 price 110000 vs. 120000 | Quarantine or apply approved precedence rule |
| Equal event timestamps | Two updates in same second | Break ties with source sequence/ID |
| Missing key | `tenant_id` NULL | Reject if key is mandatory |
| Differently formatted keys | P01, p01, P01 with spaces | Canonicalize per contract |
| Two sources with different authority | ERP vs. partner | Explicit source authority rule |
| UPSERT and DELETE for same key | v7 UPSERT, v8 DELETE | Winner may be DELETE |
| Multiple rows for different effective periods | October price vs. November price | Needs proper history/as-of target |

**Never blindly apply ROW_NUMBER rn=1 to every duplicate type without investigating why duplicates occurred.**

## 6. Finding Keys Appearing Multiple Times

~~~sql
SELECT
    tenant_id,
    ma_san_pham,
    COUNT(*) AS so_ung_vien
FROM su_kien_san_pham
WHERE batch_id = 'B20261005'
GROUP BY tenant_id, ma_san_pham
HAVING COUNT(*) > 1
ORDER BY so_ung_vien DESC, tenant_id, ma_san_pham;
~~~

On the sample table assuming the same batch:

| Key | Row Count |
|---|---:|
| T1/P01 | 3 |
| T1/P02 | 2 |
| T1/P03 | 2 |

Key T2/P01 has one row.

### 6.1. Duplicate Key and Version

~~~sql
SELECT
    tenant_id,
    ma_san_pham,
    event_version,
    COUNT(*) AS so_dong
FROM su_kien_san_pham
WHERE batch_id = 'B20261005'
GROUP BY tenant_id, ma_san_pham, event_version
HAVING COUNT(*) > 1;
~~~

The sample data has duplicate v8 for T1/P01 and duplicate v1 for T1/P03.

Duplicate keys with **different versions** may be legitimate; two rows with **the same version and differing payloads** may indicate a bug. Those are two separate alert categories.

## 7. Why Can't DISTINCT Pick a Representative Row?

~~~sql
SELECT DISTINCT
    tenant_id, ma_san_pham, event_version, gia
FROM su_kien_san_pham
WHERE batch_id = 'B20261005';
~~~

T1/P01 still retains these combinations:

~~~text
T1 P01 v7 100000
T1 P01 v8 110000
T1 P01 v8 120000
~~~

DISTINCT only eliminates rows **identical across all SELECTed columns**; it knows nothing about "highest version" or "highest priority".

If you select only:

~~~sql
SELECT DISTINCT tenant_id, ma_san_pham
FROM su_kien_san_pham;
~~~

you get one row per key, yet **lose price, status, version, and provenance** needed for UPSERT.

**DISTINCT is not a tool for picking a complete record by priority order.**

## 8. Why Can GROUP BY + MAX Fabricate Phantom Records?

A flawed approach:

~~~sql
SELECT
    tenant_id,
    ma_san_pham,
    MAX(event_version) AS version_moi_nhat,
    MAX(gia) AS gia_lon_nhat
FROM su_kien_san_pham
GROUP BY tenant_id, ma_san_pham;
~~~

Suppose a product has:

~~~text
v7: price 200000
v8: price 100000
~~~

This yields MAX(version)=8 and MAX(gia)=200000. Yet **no source row (v8,200000) ever existed**. You mixed columns from **two different records**.

A representative record must preserve **all attributes from the exact same source row**.

### 8.1. Fetching MAX(time) and Joining Back Can Still Return Multiple Rows

~~~sql
WITH max_time AS (
    SELECT
        tenant_id,
        ma_san_pham,
        MAX(event_at) AS event_at_moi
    FROM su_kien_san_pham
    GROUP BY tenant_id, ma_san_pham
)
SELECT s.*
FROM su_kien_san_pham s
JOIN max_time m
  ON m.tenant_id = s.tenant_id
 AND m.ma_san_pham = s.ma_san_pham
 AND m.event_at_moi = s.event_at;
~~~

If two rows share the latest `event_at`, the JOIN returns **both**. If `event_at` is NULL, equality against NULL also breaks.

## 9. RANK, DENSE_RANK, and ROW_NUMBER

All three window functions assign rankings, yet differ on **ties**.

| Function | When Two Rows Tie on Highest Sort Key | Filtering for 1 |
|---|---|---|
| RANK() | Both receive rank=1 | Can return two rows |
| DENSE_RANK() | Both receive rank=1 | Can return two rows |
| ROW_NUMBER() | One gets rn=1, one gets rn=2 | At most one row |

Example:

~~~sql
RANK() OVER (
    PARTITION BY tenant_id, ma_san_pham
    ORDER BY event_version DESC
)
~~~

T1/P01 has two version 8 rows, so **both get rank=1**. Running MERGE from `rank=1` still leaves duplicate sources.

ROW_NUMBER solves cardinality, yet requires a **deterministic ORDER BY** to avoid arbitrarily picking one of the tied records.

## 10. Core Pattern: ROW_NUMBER and CTE

Suppose the approved policy is:

1. Higher version wins.
2. On version ties, later `event_at` wins.
3. Still tied, higher `source_priority` wins.
4. Still tied, later `ingested_at` wins.
5. Still tied, larger `ingest_id` wins (unique tie-breaker key).

~~~sql
WITH ranked AS (
    SELECT
        s.*,
        ROW_NUMBER() OVER (
            PARTITION BY tenant_id, ma_san_pham
            ORDER BY
                event_version DESC,
                event_at DESC,
                source_priority DESC,
                ingested_at DESC,
                ingest_id DESC
        ) AS rn
    FROM su_kien_san_pham s
    WHERE batch_id = 'B20261005'
      AND tenant_id IS NOT NULL
      AND ma_san_pham IS NOT NULL
)
SELECT
    tenant_id,
    ma_san_pham,
    gia,
    trang_thai,
    event_version,
    source_priority,
    ingest_id
FROM ranked
WHERE rn = 1;
~~~

On the sample data (assuming unlisted attributes do not break order):

| Key | Winner | Reason |
|---|---:|---|
| T1/P01 | 103 | v8 beats v7; equal v8 and time, priority=20 wins |
| T1/P02 | 104 | v3 beats v2 despite v2's later `event_at` |
| T2/P01 | 106 | Different tenant ranked separately |
| T1/P03 | 108 | Equal version/time/priority; larger `ingest_id` breaks tie |

### 10.1. Why Filter rn=1 in an Outer Query?

Window functions evaluate after the `WHERE` clause of the same query block in standard SQL evaluation order. Therefore, you generally cannot write:

~~~sql
SELECT
    ROW_NUMBER() OVER (...) AS rn
FROM su_kien_san_pham
WHERE rn = 1;
~~~

expecting alias `rn` to be usable inside `WHERE`. Wrap in a **CTE or derived table** and filter outside; on systems supporting **QUALIFY**, you can filter window results with dialect syntax.

### 10.2. Ordering Must Uniquely Determine the Winning Row

~~~sql
ORDER BY event_version DESC
~~~

does not distinguish between two version 8 rows. ROW_NUMBER still assigns one row `rn=1`, yet which row wins depends on execution plans, parallelism, indexes, and physical storage order.

Add business-policy criteria plus a **unique tie-breaker** when deterministic breaking is authorized.

### 10.3. Deterministic Does Not Mean Business-Valid

If two rows share the same version yet have **differing prices** and the data contract states each version has one unique payload, using `ingest_id` as a tie-breaker picks one row deterministically **while hiding a severe bug**.

In that case, **quarantine the conflicting key** instead of picking a value arbitrarily.

## 11. Business Rules for Selecting a Representative Record

No single ORDER BY fits every system:

| Goal | Suitable Priority Order |
|---|---|
| Latest state from globally versioned stream | `event_version DESC` |
| CDC from a single database | `source LSN/sequence DESC` |
| Latest business event | `event_at DESC, event_id DESC` |
| Authoritative primary source over secondary source | `source_priority DESC` then version within source |
| Latest approved record | `approved flag, approved_at DESC` |
| Active price by effective date | `valid_from/valid_to` and as-of time |
| Highest price in a set | `gia DESC` if the business rule literally wants max price |
| Equal version with differing payload (invalid) | Quarantine/alert |

### 11.1. Two Different ORDER BY Clauses Have Different Meanings

~~~sql
ORDER BY event_version DESC, source_priority DESC
~~~

prioritizes version first.

~~~sql
ORDER BY source_priority DESC, event_version DESC
~~~

prioritizes source authority first.

In the first order, v9 from a low-priority source beats v8 from a high-priority source. In the second, a high-priority source retains control even at a lower version. Know **whether versions are comparable across sources**.

### 11.2. System-Specific Versions Cannot Be Compared Directly

ERP version 100 and CRM version 12 do not automatically mean ERP is newer when each system increments versions independently. You may need canonical versions, source priority, per-source sequences, or field-level merge rules.

## 12. Event Time Differs from Ingestion Time

- **event_at**: when the business change occurred or took effect.
- **ingested_at**: when the receiving system observed the change.
- **source_sequence/LSN**: position of the change in a source's log.

An older v7 event can arrive late after v8. Always picking the largest `ingested_at` causes **state regression**.

Example:

~~~text
09:00: receive v8 event, price 120000
09:05: receive v7 event, price 100000
~~~

Picking latest by ingestion time selects v7, even though **source version** shows v8 is newer. Choose the right primary ordering criterion.

### 12.1. Timezones and Precision

Two systems send timestamps in different timezones; one offers second precision, another millisecond precision. Normalize instants and precision before ORDER BY. Never sort unnormalized formatted date strings.

### 12.2. NULLs in Ordering

Different DBMSs place NULLs first or last differently. You can explicitly push NULLs to the end:

~~~sql
ORDER BY
    CASE WHEN event_version IS NULL THEN 1 ELSE 0 END,
    event_version DESC,
    ingest_id DESC
~~~

When version is mandatory, rejecting rows missing a version is better than letting them compete for winner.

## 13. Detecting Equal-Version Payload Mismatches

If the event contract mandates **one valid payload per (tenant,product,version)**, two v8 rows with different prices require inspection.

Assuming `gia` is non-NULL:

~~~sql
SELECT
    tenant_id,
    ma_san_pham,
    event_version,
    COUNT(*) AS so_dong,
    MIN(gia) AS gia_min,
    MAX(gia) AS gia_max
FROM su_kien_san_pham
WHERE batch_id = 'B20261005'
GROUP BY tenant_id, ma_san_pham, event_version
HAVING COUNT(*) > 1
   AND MIN(gia) <> MAX(gia);
~~~

T1/P01 v8 is flagged.

**Limitation:** this check inspects **gia** only, ignoring `trang_thai` and NULLs. In production, compare **all meaningful fields** using null-safe equality or canonicalized checksums with full validation.

### 13.1. Distinguish Outcome Categories

- **Invalid:** missing key/version, bad types, policy violations.
- **Duplicate replay:** identical event ID and payload.
- **Superseded:** valid older version that did not win.
- **Business conflict:** same key/version with contradicting attributes.
- **Stale vs target:** batch winner is still older than the version already stored in target.

Never silently discard all `rn>1` rows and label everything "successfully deduplicated".

## 14. CTE Including Candidate Counts

~~~sql
WITH ranked AS (
    SELECT
        s.*,
        COUNT(*) OVER (
            PARTITION BY tenant_id, ma_san_pham
        ) AS so_ung_vien,
        ROW_NUMBER() OVER (
            PARTITION BY tenant_id, ma_san_pham
            ORDER BY event_version DESC,
                     source_priority DESC,
                     ingest_id DESC
        ) AS rn
    FROM su_kien_san_pham s
    WHERE batch_id = 'B20261005'
)
SELECT
    tenant_id, ma_san_pham,
    ingest_id, event_version, gia,
    so_ung_vien
FROM ranked
WHERE rn = 1;
~~~

The `so_ung_vien` column aids auditing: was the winner chosen from 1, 2, 3, or many candidates? Still, `COUNT(*)>1` alone does not prove bad data, since a batch containing multiple valid versions still needs one winner for a current-state target.

### 14.1. Filtering Before vs. After ROW_NUMBER Is Crucial

Suppose:

~~~text
v7: operation_type = UPSERT, status = ACTIVE
v8: operation_type = DELETE
~~~

If you put `WHERE operation_type='UPSERT'` **before** ROW_NUMBER, v8 DELETE is dropped, v7 wins, and the deleted product **resurrects**.

Correct flow for current-state from CDC:

1. Validate both UPSERT and DELETE events.
2. Select the latest event by version/sequence.
3. Inspect the winner's `operation_type`.
4. Apply the corresponding action—either soft delete or hard delete.

## 15. NULL Keys and Key Normalization

In SQL, `PARTITION BY` groups rows with NULLs in key columns into the same partition, whereas UNIQUE indexes and `ON` matching handle NULLs **differently across DBMSs**. MySQL typically permits multiple NULLs in UNIQUE, while equality `=` JOINs never evaluate `NULL = NULL` as TRUE.

When `tenant_id` and `ma_san_pham` are mandatory keys:

~~~sql
WHERE tenant_id IS NOT NULL
  AND ma_san_pham IS NOT NULL
~~~

should filter valid inputs, while keyless rows are logged as rejected/quarantined rather than vanishing silently.

### 15.1. Canonicalization Can Alter Key Meaning

Variants:

~~~text
P01
p01
 P01
P01<space>
~~~

may represent the same code or distinct codes depending on rules. Before applying TRIM/UPPER/LOWER, define **case sensitivity, whitespace, Unicode normalization, and collation**. If target UNIQUE and source PARTITION apply mismatched rules, the system may pick one winner yet still hit duplicate INSERTs or wrongly merge entities.

Best practice: compute a **canonical_business_key** and enforce it consistently across staging, target keys, and MERGE ON.

### 15.2. Never Omit Tenant

If P01 under T1 and T2 are distinct, every layer must share the exact same key:

~~~text
PARTITION BY (tenant_id, ma_san_pham)
staging UNIQUE (batch_id, tenant_id, ma_san_pham)
target UNIQUE (tenant_id, ma_san_pham)
MERGE ON matching tenant_id and ma_san_pham
~~~

Dropping `tenant_id` in any one of those four layers risks cross-tenant data corruption.

## 16. PostgreSQL: ON CONFLICT DO UPDATE with Duplicate Sources

PostgreSQL supports upserts:

~~~sql
INSERT INTO san_pham_hien_tai (
    tenant_id, ma_san_pham, gia, trang_thai,
    event_version, source_priority, source_ingest_id
)
VALUES ('T1', 'P01', 120000, 'ACTIVE', 8, 20, 103)
ON CONFLICT (tenant_id, ma_san_pham)
DO UPDATE SET
    gia = EXCLUDED.gia,
    trang_thai = EXCLUDED.trang_thai,
    event_version = EXCLUDED.event_version,
    source_priority = EXCLUDED.source_priority,
    source_ingest_id = EXCLUDED.source_ingest_id;
~~~

**EXCLUDED** represents the proposed row values when a conflict occurs.

An `INSERT ... SELECT` carrying multiple rows with the same business key into **ON CONFLICT DO UPDATE** is rejected by PostgreSQL with a **cardinality violation**—complaining that a target row cannot be affected a second time in the same command. Do not expect the engine to pick a winner automatically.

### 16.1. Deduplicating Before INSERT SELECT

~~~sql
WITH ranked AS (
    SELECT
        s.*,
        ROW_NUMBER() OVER (
            PARTITION BY tenant_id, ma_san_pham
            ORDER BY event_version DESC,
                     event_at DESC,
                     source_priority DESC,
                     ingested_at DESC,
                     ingest_id DESC
        ) AS rn
    FROM su_kien_san_pham s
    WHERE batch_id = 'B20261005'
      AND tenant_id IS NOT NULL
      AND ma_san_pham IS NOT NULL
)
INSERT INTO san_pham_hien_tai AS t (
    tenant_id, ma_san_pham, gia, trang_thai,
    event_version, source_priority, source_ingest_id
)
SELECT
    tenant_id, ma_san_pham, gia, trang_thai,
    event_version, source_priority, ingest_id
FROM ranked
WHERE rn = 1
ON CONFLICT (tenant_id, ma_san_pham)
DO UPDATE SET
    gia = EXCLUDED.gia,
    trang_thai = EXCLUDED.trang_thai,
    event_version = EXCLUDED.event_version,
    source_priority = EXCLUDED.source_priority,
    source_ingest_id = EXCLUDED.source_ingest_id
WHERE EXCLUDED.event_version > t.event_version;
~~~

There are **two protection layers**:

1. **rn=1**: the source fed to INSERT has at most one row per key.
2. **WHERE EXCLUDED.event_version > t.event_version**: prevents an older batch's winner from overwriting a newer target version.

This version check works when **versions are globally ordered per key** and **equal versions are replays or non-updating conflicts**. If higher `source_priority` should override equal versions, store priority metadata in the target and write the matching rule.

### 16.2. DO NOTHING Is Not a Winner-Selection Algorithm

~~~sql
ON CONFLICT (tenant_id, ma_san_pham)
DO NOTHING
~~~

skips conflicting rows, yet never evaluates "which row has the highest version". When the target lacks a key and the source sends multiple candidates, accepting whichever row arrives first and dropping the rest **is not a reliable policy**. Moreover, DO NOTHING never updates existing records.

### 16.3. The Unique Constraint Must Match

ON CONFLICT requires a matching unique constraint/index. If the target lacks an actual UNIQUE on `(tenant,product)`, the statement cannot enforce one row per current key.

## 17. SQL Server: MERGE Requires a Unique USING Source

SQL Server pattern:

~~~sql
MERGE dbo.san_pham_hien_tai AS t
USING dbo.staging_winner AS s
    ON t.tenant_id = s.tenant_id
   AND t.ma_san_pham = s.ma_san_pham
WHEN MATCHED AND s.event_version > t.event_version THEN
    UPDATE SET
        gia = s.gia,
        trang_thai = s.trang_thai,
        event_version = s.event_version,
        source_priority = s.source_priority,
        source_ingest_id = s.ingest_id
WHEN NOT MATCHED BY TARGET THEN
    INSERT (
        tenant_id, ma_san_pham, gia, trang_thai,
        event_version, source_priority, source_ingest_id
    )
    VALUES (
        s.tenant_id, s.ma_san_pham, s.gia, s.trang_thai,
        s.event_version, s.source_priority, s.ingest_id
    );
~~~

This assumes **staging_winner already has one row per key**.

### 17.1. Multiple Source Rows Matching One Target

SQL Server throws an error when a MERGE with WHEN MATCHED UPDATE or DELETE attempts to **update or delete a single target row multiple times** from multiple source rows.

If the target does not yet contain that key, two source rows sharing the key both evaluate as NOT MATCHED BY TARGET, causing two INSERT attempts and a UNIQUE violation.

Hence, apply ROW_NUMBER and filter `rn=1` before MERGE.

### 17.2. Building the Winner Inside USING

~~~sql
WITH ranked AS (
    SELECT
        s.*,
        ROW_NUMBER() OVER (
            PARTITION BY tenant_id, ma_san_pham
            ORDER BY event_version DESC,
                     source_priority DESC,
                     ingest_id DESC
        ) AS rn
    FROM dbo.su_kien_san_pham s
    WHERE batch_id = 'B20261005'
),
winner AS (
    SELECT *
    FROM ranked
    WHERE rn = 1
)
MERGE dbo.san_pham_hien_tai AS t
USING winner AS s
   ON t.tenant_id = s.tenant_id
  AND t.ma_san_pham = s.ma_san_pham
WHEN MATCHED AND s.event_version > t.event_version THEN
    UPDATE SET
        gia = s.gia,
        trang_thai = s.trang_thai,
        event_version = s.event_version,
        source_priority = s.source_priority,
        source_ingest_id = s.ingest_id
WHEN NOT MATCHED BY TARGET THEN
    INSERT (
        tenant_id, ma_san_pham, gia, trang_thai,
        event_version, source_priority, source_ingest_id
    )
    VALUES (
        s.tenant_id, s.ma_san_pham, s.gia, s.trang_thai,
        s.event_version, s.source_priority, s.ingest_id
    );
~~~

In T-SQL, manage statement-terminating semicolons carefully—both at the end of MERGE and on the statement immediately preceding a CTE. For production, evaluate version specifics, isolation/locking, and concurrency tests before choosing MERGE; some teams prefer separate transactional UPDATE then INSERT for simpler control.

### 17.3. ON Should Only Identify Entities

Wrong intent if writing:

~~~sql
ON t.tenant_id = s.tenant_id
AND t.ma_san_pham = s.ma_san_pham
AND t.trang_thai = 'ACTIVE'
~~~

A target row P01 with status STOP will be treated as NOT MATCHED and MERGE will attempt to INSERT a duplicate P01. Put status/version checks in **WHEN MATCHED AND ...** to control updates, without distorting key identity.

## 18. Oracle Database: MERGE from a Ranked Source

Oracle MERGE:

~~~sql
MERGE INTO san_pham_hien_tai t
USING staging_winner s
ON (
    t.tenant_id = s.tenant_id
    AND t.ma_san_pham = s.ma_san_pham
)
WHEN MATCHED THEN
    UPDATE SET
        t.gia = s.gia,
        t.trang_thai = s.trang_thai,
        t.event_version = s.event_version,
        t.source_priority = s.source_priority,
        t.source_ingest_id = s.ingest_id
    WHERE s.event_version > t.event_version
WHEN NOT MATCHED THEN
    INSERT (
        tenant_id, ma_san_pham, gia, trang_thai,
        event_version, source_priority, source_ingest_id
    )
    VALUES (
        s.tenant_id, s.ma_san_pham, s.gia, s.trang_thai,
        s.event_version, s.source_priority, s.ingest_id
    );
~~~

If source duplicates cause an unstable multi-row match on one target row, Oracle raises **ORA-30926** depending on update type and data. If the target lacks that key and multiple source rows INSERT it, a UNIQUE violation occurs. Never assume a single successful MERGE run proves Oracle automatically selected the right representative.

### 18.1. CTE / Inline View with ROW_NUMBER

~~~sql
MERGE INTO san_pham_hien_tai t
USING (
    SELECT
        tenant_id, ma_san_pham, gia, trang_thai,
        event_version, source_priority, ingest_id
    FROM (
        SELECT
            s.*,
            ROW_NUMBER() OVER (
                PARTITION BY tenant_id, ma_san_pham
                ORDER BY event_version DESC,
                         source_priority DESC,
                         ingest_id DESC
            ) AS rn
        FROM su_kien_san_pham s
        WHERE batch_id = 'B20261005'
    )
    WHERE rn = 1
) s
ON (
    t.tenant_id = s.tenant_id
    AND t.ma_san_pham = s.ma_san_pham
)
WHEN MATCHED THEN
    UPDATE SET
        t.gia = s.gia,
        t.trang_thai = s.trang_thai,
        t.event_version = s.event_version,
        t.source_priority = s.source_priority,
        t.source_ingest_id = s.ingest_id
    WHERE s.event_version > t.event_version
WHEN NOT MATCHED THEN
    INSERT (
        tenant_id, ma_san_pham, gia, trang_thai,
        event_version, source_priority, source_ingest_id
    )
    VALUES (
        s.tenant_id, s.ma_san_pham, s.gia, s.trang_thai,
        s.event_version, s.source_priority, s.ingest_id
    );
~~~

This snippet shortened the sort list compared to section 10; include `event_at`/`ingested_at` per policy when needed.

### 18.2. Do Not Arbitrarily Modify Columns Used in ON

Oracle MERGE restricts updating target columns referenced in the `ON` condition. Changing a business key usually requires a dedicated identity-migration workflow rather than a routine attribute update.

## 19. MySQL: ON DUPLICATE KEY UPDATE Is Not Winner Selection

Single-row example:

~~~sql
INSERT INTO san_pham_hien_tai (
    tenant_id, ma_san_pham, gia, trang_thai,
    event_version, source_priority, source_ingest_id
)
VALUES (
    'T1', 'P01', 120000, 'ACTIVE', 8, 20, 103
)
ON DUPLICATE KEY UPDATE
    gia = 120000,
    trang_thai = 'ACTIVE',
    event_version = 8,
    source_priority = 20,
    source_ingest_id = 103;
~~~

This resolves an INSERT colliding on a UNIQUE/PRIMARY KEY. If **a multi-row INSERT contains multiple source rows sharing a key**, MySQL can execute multiple updates against that key in statement order **without automatically guaranteeing the highest version wins**.

### 19.1. Deduplicating with MySQL 8.0 ROW_NUMBER

~~~sql
SELECT
    tenant_id, ma_san_pham, gia, trang_thai,
    event_version, source_priority, ingest_id
FROM (
    SELECT
        s.*,
        ROW_NUMBER() OVER (
            PARTITION BY tenant_id, ma_san_pham
            ORDER BY event_version DESC,
                     source_priority DESC,
                     ingest_id DESC
        ) AS rn
    FROM su_kien_san_pham s
    WHERE batch_id = 'B20261005'
) AS ranked
WHERE rn = 1;
~~~

Materialize results into `staging_winner` with a UNIQUE key, then run `INSERT ... SELECT ... ON DUPLICATE KEY UPDATE` matching your MySQL version.

### 19.2. VALUES(column) and Alias Syntax

Older MySQL 8.0 examples used `VALUES(column)` inside `ON DUPLICATE KEY UPDATE` to reference proposed values. Newer releases deprecate `VALUES()` in this context in favor of row alias syntax. `INSERT ... SELECT` has additional syntax nuances; never copy examples blindly across versions.

### 19.3. Multiple UNIQUEs on One Table

MySQL `ON DUPLICATE KEY UPDATE` can trigger on **a UNIQUE constraint other than your intended business key**. When targets carry multiple unique constraints, analyze all conflict scenarios—not just `WHERE`/`ON` on product ID.

## 20. SQLite: UPSERT Resolves Conflicts per Proposed Row

~~~sql
INSERT INTO san_pham_hien_tai (
    tenant_id, ma_san_pham, gia, trang_thai,
    event_version, source_priority, source_ingest_id
)
VALUES (
    'T1', 'P01', 120000, 'ACTIVE', 8, 20, 103
)
ON CONFLICT (tenant_id, ma_san_pham)
DO UPDATE SET
    gia = excluded.gia,
    trang_thai = excluded.trang_thai,
    event_version = excluded.event_version,
    source_priority = excluded.source_priority,
    source_ingest_id = excluded.source_ingest_id
WHERE excluded.event_version > san_pham_hien_tai.event_version;
~~~

SQLite applies UPSERT per proposed row according to supported syntax, rather than automatically choosing a representative across duplicate source rows by version.

SQLite 3.25+ supports window functions; older embedded builds on devices may lack `ROW_NUMBER`. When using `INSERT INTO ... SELECT ... ON CONFLICT`, SQLite has parser cases requiring a `WHERE` clause in `SELECT` to avoid `JOIN ... ON` ambiguity; check documentation for your exact version.

### 20.1. Data Types Can Affect ORDER BY

SQLite uses flexible type affinity. If versions are stored as strings, `'10'` and `'9'` sort lexicographically instead of numerically. Cast/normalize versions to valid numeric types before ranking, and reject unparseable strings.

## 21. BigQuery and QUALIFY

BigQuery GoogleSQL lets you filter window results with `QUALIFY`:

~~~sql
SELECT *
FROM project.dataset.su_kien_san_pham
WHERE batch_id = 'B20261005'
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY tenant_id, ma_san_pham
    ORDER BY event_version DESC,
             source_priority DESC,
             ingest_id DESC
) = 1;
~~~

`QUALIFY` is concise, yet **not supported in every DBMS**. PostgreSQL, SQL Server, MySQL, and SQLite commonly use CTEs or derived tables.

In BigQuery `MERGE`, when multiple source rows match a target row for UPDATE/DELETE, BigQuery errors because a target row is affected by multiple sources. Thus a unique source is required there as well.

## 22. Cross-DBMS Semantics Comparison

| Engine / Mechanism | If Source Has Two Rows with Same Target Key | What to Do |
|---|---|---|
| PostgreSQL ON CONFLICT DO UPDATE | Errors when trying to affect the same target row twice | Deduplicate with ROW_NUMBER |
| SQL Server MERGE | Multiple source matches for UPDATE/DELETE error; multiple INSERTs violate UNIQUE | Use USING with one row/key |
| Oracle MERGE | Errors due to unstable source or UNIQUE | MERGE from winner inline view |
| MySQL ON DUPLICATE KEY UPDATE | Can apply multiple updates; does not pick latest version automatically | Select winner first then upsert |
| SQLite ON CONFLICT DO UPDATE | Conflicts resolve per proposed row | Select winner beforehand |
| BigQuery MERGE | Multiple source matches for UPDATE/DELETE error | QUALIFY/ROW_NUMBER beforehand |

Always verify **version, unique indexes, concurrency, and exact statement behavior** on your target engine. A DBMS "not throwing an error" does not prove it chose the row you wanted.

## 23. Batch Winners Can Still Be Older Than the Target

Suppose a batch selects T1/P01 v8, while the target table already holds v9. If upsert blindly overwrites by key, the target **regresses from v9 to v8**.

Enforce a guard:

~~~sql
source.event_version > target.event_version
~~~

in the **DB-side UPDATE branch**, or the `WHERE` of `ON CONFLICT DO UPDATE`, when newer-version-wins policy applies.

### 23.1. Two Layers of Defense

1. **Source:** pick one winner per key within the batch.
2. **Target:** compare winner against stored metadata, applying only if strictly newer.

Skipping either layer causes different bugs:

- No source deduplication → one MERGE touches the same key multiple times.
- No target version check → late batches overwrite newer state.

### 23.2. Equal Versions

If source and target are both v8:

- Treat as replay and **skip UPDATE**.
- If payloads differ, raise an error / quarantine.
- If the contract lets a higher-priority source override equal versions, store `source_priority` in target and encode the explicit comparison rule.

Never tie-break by latest `ingested_at` if `ingested_at` is merely receipt time.

## 24. CDC, Late Events, and Tombstones

In Change Data Capture streams, you can receive:

~~~text
source_seq 200: INSERT P01 price 100000
source_seq 220: UPDATE P01 price 110000
source_seq 240: DELETE P01
~~~

If the target represents **current state**, event seq 240 is the **winner**, even though it carries no price. Never filter `operation_type='UPSERT'` before ROW_NUMBER—doing so makes seq 220 win and resurrects P01.

### 24.1. Soft Delete

Current-state can store:

~~~text
tenant_id, product_id, event_version, is_deleted, deleted_at
~~~

When the winner is DELETE, set `is_deleted=TRUE` and save the applied version/sequence. Late-arriving stale UPSERT events cannot clear the deletion flag if their version is lower.

### 24.2. Hard Delete

If hard DELETE removes **the last applied version from target**, a stale UPSERT sees the key as absent and re-INSERTs it. Retain tombstones/watermarks in a companion table or enforce sequence-based replay guards.

### 24.3. Concurrent Snapshot and CDC

An old snapshot can finish loading after newer CDC events. Comparing by ingestion time instead of source sequence / consistent snapshot boundaries corrupts final state. Design watermarks and handoff boundaries between snapshots and CDC.

## 25. Never Collapse Delta Events Into One Winner

Two types of data:

**Full state events:**

~~~text
P01 v7 -> stock = 10
P01 v8 -> stock = 13
~~~

Picking v8 suffices when storing only current state without full history in that target.

**Delta events:**

~~~text
P01 v7 -> stock = stock + 5
P01 v8 -> stock = stock - 2
~~~

Dropping v7 and applying only v8 gives the wrong balance if v7 was never applied. Deltas require processing **every unapplied event in order**, backed by event IDs and idempotency.

Selecting one representative for current state **cannot replace ordered replay of delta event streams**.

## 26. Multi-Source Inputs May Need Column-Level Winners

Example:

- ERP owns **gia** and **ton_kho**.
- CRM owns **mo_ta**.
- Operations owns **trang_thai**.

Picking a whole CRM row as the sole winner overwrites ERP's price with CRM's stale/NULL price. Instead, define **column-level ownership**, pick the representative per attribute group, and assemble the merged record.

Ask:

**Do we genuinely need one representative row for the entire entity, or separate representatives per field/field group?**

When different sources own different attributes, a single whole-row ROW_NUMBER may be wrong.

## 27. Effective-Dated Keys

If the target is a price history table:

~~~text
tenant_id, ma_san_pham, valid_from, valid_to, gia
~~~

two price records for the same product with non-overlapping validity ranges are **two valid rows**, not duplicates. Deduplicating solely on `(tenant_id,ma_san_pham)` destroys history.

If the goal is **the price active at timestamp `as_of`**, filter the validity interval:

~~~sql
valid_from <= :as_of
AND (valid_to IS NULL OR :as_of < valid_to)
~~~

and verify at most **one price row** exists per business key at `as_of`. This differs from "pick highest version regardless of future effective dates".

### 27.1. Future Versions Are Not Automatically Current

Price v9 takes effect next month, while v8 is active today. A current-as-of-today table must not apply v9 immediately merely because its version number is higher. Distinguish "latest known" vs. "currently effective" for the target.

## 28. Materializing staging_winner with a Unique Constraint

A verifiable pattern is materializing the winner set before merging:

~~~sql
CREATE TABLE staging_winner (
    batch_id VARCHAR(40) NOT NULL,
    tenant_id VARCHAR(20) NOT NULL,
    ma_san_pham VARCHAR(30) NOT NULL,
    event_version BIGINT NOT NULL,
    ingest_id BIGINT NOT NULL,
    gia DECIMAL(14, 2),
    trang_thai VARCHAR(20),
    PRIMARY KEY (batch_id, tenant_id, ma_san_pham)
);
~~~

Workflow:

1. Land raw events in source staging with unique IDs.
2. Validate and log rejections.
3. Detect key/version conflicts.
4. Compute ROW_NUMBER, filter `rn=1`.
5. Write to `staging_winner` with PRIMARY KEY on batch + business key.
6. Audit winner counts, error counts, and rules.
7. MERGE/UPSERT from `staging_winner`.
8. Record results and commit.

### 28.1. Why Does the Winner Key Include batch_id?

Because each batch can have its own P01 winner. The winner table preserves per-batch selection history via `(batch_id,tenant_id,ma_san_pham)`, whereas the current-state target uses `(tenant_id,ma_san_pham)`. Those are two distinct uniqueness scopes.

### 28.2. When Is a CTE Enough?

If the pipeline is simple and consumes winners once, a CTE with ROW_NUMBER suffices. When you need replayability, auditing, pre-write inspection, or multiple downstream steps, a physical winner table provides stronger constraints and traceability.

## 29. Ensuring Repeatability and Idempotency

**Deterministic winner** means identical inputs and policy always pick the same row regardless of physical storage order.

**Idempotent apply** means re-running the same batch causes no additional state changes.

These are two different properties.

### 29.1. Example: Deterministic Winner, Non-Idempotent UPDATE

If MERGE runs:

~~~sql
SET ton_kho = target.ton_kho + source.so_luong
~~~

re-running the batch **adds the quantity again**. Even though the source was deduplicated to one row, the UPDATE itself is not idempotent.

When the source sends full state, assign absolute values guarded by version:

~~~sql
SET ton_kho = source.ton_kho
~~~

When the source sends deltas, track processed event identities with replay-prevention constraints.

### 29.2. Tie-Breakers and Replay

If ties break on `ingest_id` and each retry assigns fresh `ingest_id`s to raw rows, the winner can flip purely due to re-ingestion order. This is safe only when **tied payloads are identical** or policy explicitly favors latest receipt. For conflicting payloads at equal versions, resolve the conflict rather than leaving it to retry luck.

## 30. Two Batches Running Concurrently

Suppose:

~~~text
Batch B1: P01 version 8
Batch B2: P01 version 9
~~~

Both have one winner per key. Yet if B2 commits first, B1 can roll state backward unless the UPDATE branch compares versions.

Moreover, when target lacks P01, two transactions both observe "not present" and attempt INSERT. Thus you need:

- **PRIMARY KEY/UNIQUE** on the target.
- Version guards bound to the write operation.
- Proper transactions, isolation levels, and locking.
- Handling for deadlocks, serialization failures, and duplicate-key races.
- Idempotent bounded retries using the same winner policy.

**MERGE does not automatically make an entire workflow exactly-once across DBMSs.**

### 30.1. Never SELECT First and Decide UPDATE Unconditionally

If the app reads version=7, decides source v8 is newer, and sends an unguarded UPDATE, another transaction could commit v9 in between. Comparisons must execute atomically with the database write or be protected by transactions/locks/version predicates.

## 31. Post-MERGE Reconciliation Metrics

The sample batch has 8 rows spanning 4 business keys:

~~~text
raw_rows = 8
distinct_business_keys = 4
winner_rows = 4
nonwinner_rows = 4
~~~

With zero rejections, `winner_rows = 4`. Yet actual target INSERT/UPDATE count **need not equal 4**, because the target may already hold newer or equal versions.

Track:

| Metric | Meaning |
|---|---|
| raw_rows | Total rows ingested |
| valid_rows | Schema- and rule-valid rows |
| rejected_rows | Rows failing schema/key/contract checks |
| duplicate_event_replays | Redeliveries of the same event |
| business_keys | Distinct entity keys |
| winner_rows | Representative rows selected |
| superseded_rows | Valid rows outranked by a winner |
| conflict_keys | Keys with conflicts needing investigation |
| inserted_keys | Keys newly inserted into target |
| updated_keys | Keys updated in target |
| stale_or_replayed_keys | Winners skipped due to non-newer version |
| deleted_keys | Keys deleted or soft-deleted |
| failed_batches | Failed batches requiring retry/reconciliation |

**Duplicate pair count** and **duplicate key count** are different metrics: one key with three rows forms three candidate pairs, yet remains **one key to process**.

## 32. Performance: Ranking and Large-Scale MERGE

ROW_NUMBER with PARTITION BY/ORDER BY sorts data by key and precedence. For large batches:

- Filter **batch_id and valid rows** early.
- Maintain helpful indexes/clustering on staging where DBMS supports it.
- Avoid dragging wide payload columns through full sorts if memory is tight.
- Inspect execution plans for sort spills to disk.
- Consider partitioned/chunked loading while keeping target version guards intact.
- Never drop tie-breakers just to shave sort cost.
- Check for key skew: one hot business key with millions of events creates a massive partition.

A helpful index for the selection query:

~~~sql
CREATE INDEX idx_su_kien_batch_key_version
ON su_kien_san_pham (
    batch_id, tenant_id, ma_san_pham,
    event_version
);
~~~

This index **does not guarantee** eliminating all sort steps since ORDER BY also includes `event_at`, `source_priority`, `ingested_at`, and `ingest_id`, and planner choices vary. Benchmark on realistic data.

### 32.1. Parallel Batch Processing

You can hash-partition work by business key so all events for a key route to the same shard/worker. Partitioning solely by ingestion time can send P01 to two concurrent workers, requiring version guards and coordination to avoid backward overwrites.

## 33. Common Mistakes Table

| Mistake | Consequence | Fix |
|---|---|---|
| Expecting ON CONFLICT to dedup source | Cardinality error or wrong record | Deduplicate beforehand |
| MERGE with multiple sources matching one target | Error or non-deterministic outcome | Unique winner in USING |
| DISTINCT across entire payload | Still leaves multiple rows/key | Use ROW_NUMBER |
| Per-column MAX | Fabricates combinations absent from source | Keep whole winner row |
| MAX(timestamp) then JOIN | Returns multiple rows on timestamp ties | Unique tie-breaker |
| RANK/DENSE_RANK=1 | Retains multiple tied rows | Use ROW_NUMBER=1 |
| ROW_NUMBER without tie-breaker | Unstable winner | Full deterministic ORDER BY or reject |
| Ranking by ingested_at over version | Late events overwrite newer state | Authoritative version/LSN |
| Numeric version stored as text | `'9'` sorts above `'10'` | Numeric data type |
| PARTITION missing tenant | Mixes data across tenants | Full business key |
| NULL keys entering MERGE | Missed matches or unexpected collisions | Validate / NOT NULL |
| Key normalization mismatched with target | Wrong merges or duplicate INSERTs | Consistent canonical key |
| Picking arbitrarily among conflicting payloads | Masks upstream bugs | Quarantine |
| Filtering DELETE before ranking | Resurrects deleted data | Rank all operations together |
| Collapsing deltas into one event | Drops intermediate changes | Replay in order |
| Applying batch winner v8 over target v9 | Regresses state | Compare target version |
| Updating with +delta on retries | Applies delta multiple times | Idempotency |
| Status filter inside MERGE ON | Existing row becomes NOT MATCHED | Identity only in ON |
| Missing target UNIQUE | Two sessions create duplicate keys | Unique + transactions |
| Discarding losers/rejects silently | Breaks auditability | Staging and metrics |
| Collapsing SCD2 into one current row | Loses history | Match target grain |
| Applying future price as current | Unreleased price goes live early | As-of policy |
| Assuming MERGE prevents all races | Concurrent inserts still contend | Locks/isolation/retries |
| Checking affected rows alone | Hides stale/replay/reject breakdown | Multi-metric reconciliation |

## 34. Recommended Test Suite

| Test Case | Expected Behavior |
|---|---|
| One key, one row | Selects that row |
| One key, three versions | Selects highest version per policy |
| Two rows, equal version, identical payload | One winner; optionally flag replay |
| Two rows, equal version, differing payload | Quarantine or apply approved precedence |
| Equal `event_at` | Deterministic tie-break |
| Later `ingested_at` with older version | Does not pick stale row |
| T1/P01 and T2/P01 | Two separate winners |
| NULL key | Rejected per rule |
| P01, p01, spaced codes | Proper canonicalization |
| RANK=1 | Exposes tied peers |
| MAX(version)+MAX(price) | Caught as fabricating synthetic price |
| Target v9, source v8 | SKIP |
| Target v8, source v8 | No-op or conflict |
| Winner DELETE | Does not resurrect v7 |
| Delta +5 then -2 | No delta dropped |
| Batch re-run | No multiplied effects |
| Two concurrent batches | Final target holds higher version |
| Target with secondary UNIQUE | Conflict properly surfaced |
| Text versions `'9'`, `'10'` | Sorted numerically |
| Future-dated version | Applied per as-of rule |
| SCD2/history target | Historical rows preserved |
| Bad types / negative price | Rejected / constraint enforced |
| Mid-transaction failure | No half-applied batch |
| Duplicate event ID with differing payload | Producer violation detected |
| Skewed hot key with huge event count | No OOM or unhandled error |

## 35. Practice Exercises with Suggested Answers

Use the sample tables from section 2. Exercises are independent unless noted otherwise.

### Exercise 1 — Business Key

Why is `ingest_id` unsuitable as the current-state primary key for products?

<details>
<summary>Answer</summary>

`ingest_id` identifies **each ingestion attempt**. T1/P01 has three `ingest_id`s yet is a single target entity. The business key is **(tenant_id,ma_san_pham)**.

</details>

### Exercise 2 — Counting Duplicate Keys

Write SQL to find keys with more than one row in the batch.

<details>
<summary>Answer</summary>

~~~sql
SELECT tenant_id, ma_san_pham, COUNT(*) AS so_dong
FROM su_kien_san_pham
WHERE batch_id = 'B20261005'
GROUP BY tenant_id, ma_san_pham
HAVING COUNT(*) > 1;
~~~

</details>

### Exercise 3 — Selecting P02

Why does version 3 of T1/P02 beat version 2 even though version 2 has a later `event_at`?

<details>
<summary>Answer</summary>

Because the policy defines **`event_version` as authoritative and prioritized ahead of timestamps**. Winner is `ingest_id` 104, price 200000.

</details>

### Exercise 4 — Two Tenants

Do T1/P01 and T2/P01 belong to the same partition?

<details>
<summary>Answer</summary>

**No**, when partitioning by both `tenant_id` and `ma_san_pham`; they are two separate entities.

</details>

### Exercise 5 — DISTINCT

Why doesn't `DISTINCT tenant_id,ma_san_pham,event_version,gia` guarantee one row for P01?

<details>
<summary>Answer</summary>

Because P01 has multiple differing versions/prices; DISTINCT only collapses rows identical across every SELECTed column.

</details>

### Exercise 6 — Broken MAX Combination

Given P01 v7 price 200000 and v8 price 100000, what does `MAX(version),MAX(gia)` return?

<details>
<summary>Answer</summary>

It returns `(v8,200000)`, a combination **absent from the source**. Use ROW_NUMBER to keep an entire original row intact.

</details>

### Exercise 7 — RANK=1

Two rows tie at the maximum version. How many rows does `RANK=1` keep?

<details>
<summary>Answer</summary>

It keeps **two rows**. RANK keeps the entire tied peer group. Use ROW_NUMBER with a deterministic tie-breaker to get exactly one.

</details>

### Exercise 8 — CTE ROW_NUMBER

Write a CTE selecting one row/key by descending version and `ingest_id`.

<details>
<summary>Answer</summary>

~~~sql
WITH ranked AS (
    SELECT
        s.*,
        ROW_NUMBER() OVER (
            PARTITION BY tenant_id, ma_san_pham
            ORDER BY event_version DESC, ingest_id DESC
        ) AS rn
    FROM su_kien_san_pham s
)
SELECT * FROM ranked WHERE rn = 1;
~~~

Add batch filters, validation, and conflict policies for production.

</details>

### Exercise 9 — Priority Tie-Break

At equal version and `event_at`, does `source_priority=20` or `10` win when higher priority takes precedence?

<details>
<summary>Answer</summary>

Priority **20** wins. For T1/P01 that is `ingest_id` **103** if the contract permits priority-based precedence.

</details>

### Exercise 10 — Does Deterministic Mean Valid?

If two rows with the same version have differing prices, a larger `ingest_id` breaks the tie. Does that prove the winning price is right?

<details>
<summary>Answer</summary>

**No.** A technical tie-breaker merely stabilizes output. If the contract forbids same-version conflicts, quarantine and investigate.

</details>

### Exercise 11 — Scalar Aggregate

Why can computing `MAX(event_at)` and joining back still fail uniqueness?

<details>
<summary>Answer</summary>

Because multiple rows can share the maximum `event_at`; joining returns every matching row. Use a tie-breaker or ROW_NUMBER.

</details>

### Exercise 12 — WHERE rn at Same Level

Can you write `WHERE rn=1` in the same SELECT that defines `ROW_NUMBER() AS rn` in standard SQL?

<details>
<summary>Answer</summary>

Normally **no**. Place the window function inside a CTE or derived table and filter outside; `QUALIFY` exists only in certain DBMSs.

</details>

### Exercise 13 — PostgreSQL

If `INSERT ... SELECT` with `ON CONFLICT DO UPDATE` feeds two source rows sharing a key, does PostgreSQL guarantee picking the highest version?

<details>
<summary>Answer</summary>

**No.** It fails with a cardinality error because one target row is touched twice. Deduplicate the source beforehand.

</details>

### Exercise 14 — Newer Target

The batch winner is v8 while target already holds v9. Under a newer-version-wins policy, what should happen?

<details>
<summary>Answer</summary>

**Do not UPDATE** the target. Enforce the version guard inside the DB-level upsert/merge branch.

</details>

### Exercise 15 — SQL Server MERGE

Why does matching two source rows to one target row under `WHEN MATCHED UPDATE` fail?

<details>
<summary>Answer</summary>

Because SQL Server forbids a single target row from being updated or deleted multiple times by multiple source rows in this case. Supply one winner per key in `USING`.

</details>

### Exercise 16 — Target Absent

Source has two P01 rows; target does not have P01 yet. What error can MERGE hit?

<details>
<summary>Answer</summary>

Both source rows qualify as NOT MATCHED and both attempt INSERT, triggering a **UNIQUE/PRIMARY KEY violation**.

</details>

### Exercise 17 — MySQL

Is `ON DUPLICATE KEY UPDATE` a mechanism for selecting the highest-version source row?

<details>
<summary>Answer</summary>

**No.** It is a write-time unique conflict handler. Pick the winner first, then run version-appropriate upsert syntax.

</details>

### Exercise 18 — SQLite

SQLite processes conflicts per proposed row; should you send multiple versions of the same key and let SQLite decide?

<details>
<summary>Answer</summary>

**No.** You need a winner policy or version guard plus clean staging; the engine cannot invent business freshness rules.

</details>

### Exercise 19 — QUALIFY

What does `QUALIFY ROW_NUMBER ... =1` do in BigQuery?

<details>
<summary>Answer</summary>

It filters window function output to keep one row per partition. This syntax is not available in every DBMS.

</details>

### Exercise 20 — Cross-Source Versions

ERP version=100, CRM version=12. Why shouldn't you assume ERP is newer?

<details>
<summary>Answer</summary>

If each source increments versions independently, the two numbers are **incomparable**. You need source authority, canonical sequences, or an explicit merge policy.

</details>

### Exercise 21 — NULL Key

When `ma_san_pham` is NULL for a mandatory key, what should happen?

<details>
<summary>Answer</summary>

Reject/quarantine or fix per policy before merging. Never rely on NULL as a stable identifier key.

</details>

### Exercise 22 — Tombstone

v7 ACTIVE, v8 DELETE. What is the current-state winner?

<details>
<summary>Answer</summary>

**v8 DELETE**. Filtering out DELETE before ROW_NUMBER wrongly picks v7 and resurrects deleted data.

</details>

### Exercise 23 — Delta

There is a +5 event at v7 and a -2 event at v8, neither applied yet. Is keeping only v8 and updating right?

<details>
<summary>Answer</summary>

**No.** Deltas require applying all unapplied events in order while preventing replays. Keeping only the latest version works solely for full-state events.

</details>

### Exercise 24 — Concurrency

Batches B1 (v8) and B2 (v9) upsert concurrently. What safeguards are needed?

<details>
<summary>Answer</summary>

Target UNIQUE, write-time version comparisons, appropriate transactions/isolation, contention error handling, and idempotent retries so target never regresses to v8.

</details>

### Exercise 25 — Code Normalization

Source has `P01` and `p01`. Should you always `UPPER` to merge them?

<details>
<summary>Answer</summary>

**Not without a contract.** If case-insensitive, canonicalizing is right; if case-sensitive, they are two distinct keys. Stay consistent across target UNIQUE, ON, and collation.

</details>

### Exercise 26 — SCD2

A customer has three valid historical versions. Should you keep only the latest version before writing SCD2?

<details>
<summary>Answer</summary>

**No.** An SCD2 table must retain validity history. One winner per key fits current-state tables, not history tables.

</details>

### Exercise 27 — Future Price

Price v9 takes effect next month, while v8 is active today. What should a current-as-of-today table pick?

<details>
<summary>Answer</summary>

**v8** per today's active interval, not automatically the highest version v9. Use as-of rules and a proper price history model.

</details>

### Exercise 28 — Idempotency

Winner selection is deterministic, yet UPDATE executes `ton_kho=ton_kho+5`. What happens if the batch runs twice?

<details>
<summary>Answer</summary>

Stock increases by **10** instead of 5. Use idempotency keys/event tracking or absolute state snapshots with version guards.

</details>

### Exercise 29 — Row Counts

The sample batch has eight rows and four business keys. With zero rejections, how many winners/non-winners are there?

<details>
<summary>Answer</summary>

**4 winners, 4 non-winners**. Actual target UPDATE/INSERT count may be lower if target already holds newer versions.

</details>

### Exercise 30 — MERGE ON

Why can `ON target.key=source.key AND target.status='ACTIVE'` cause duplicate inserts?

<details>
<summary>Answer</summary>

A target row with matching key and status STOP is treated as unmatched; MERGE tries to INSERT a duplicate key. Put only entity identity in ON, and place status predicates in action branches.

</details>

### Exercise 31 — Whole-Row Winner

Why shouldn't `MAX(version),MAX(price),MAX(status)` be used to build current state?

<details>
<summary>Answer</summary>

Because each MAX can pull from a different row, fabricating a record that never existed in the source. Use ROW_NUMBER to select **one complete row**.

</details>

### Exercise 32 — Pipeline Design

Propose the step order for handling a batch with replays, multiple versions, conflicts, and stale targets.

<details>
<summary>Answer</summary>

1. Land raw rows + event/batch IDs.
2. Validate types, keys, versions, and payloads.
3. Deduplicate replays by event ID.
4. Detect and quarantine same-version conflicts.
5. Apply ROW_NUMBER by full business key and explicit precedence.
6. Store/verify unique `staging_winner`.
7. MERGE/UPSERT only when source is newer than target.
8. Log inserted/updated/skipped/rejected metrics, transactions, and idempotent retries.

</details>

## 36. Pre-MERGE Thought Process for Duplicate-Key Sources

**Step 1 — Define target grain.** Current-state, daily snapshot, or SCD2? What does a single row represent?

**Step 2 — Define the full business key.** Include tenant, currency, channel, or effective date? Can keys be NULL?

**Step 3 — Classify duplicate causes.** Replay, multiple valid versions, same-version conflict, or canonicalization collision?

**Step 4 — State explicit precedence.** In what order do version, LSN, `event_at`, `source_priority`, `ingested_at`, and tie-breakers apply? Are cross-source versions comparable?

**Step 5 — Select or quarantine.** Pick a ROW_NUMBER winner only when policy defines one valid record. If conflicting data violates the contract, raise an error.

**Step 6 — Prove source uniqueness.** CTE `rn=1` or `staging_winner` backed by matching UNIQUE/PRIMARY KEY.

**Step 7 — Apply conditionally.** Match on business key in ON and update only when source is newer, handling DELETE/tombstones properly.

**Step 8 — Transactions and concurrency.** Target unique constraint, locking/isolation, deadlock/serialization retries, and idempotency.

**Step 9 — Reconcile.** Record raw, duplicate, conflict, winner, inserted, updated, stale, deleted, and error counts.

**Step 10 — Test.** Same-key same-version conflicts, multi-tenant, NULLs, late events, newer targets, retries, concurrent batches, and history targets.

## 37. Key Takeaways

1. **UPSERT/MERGE does not automatically solve choosing one representative among multiple same-key rows in the source.**
2. Surrogate keys like `ingest_id` differ from the target entity's business key.
3. **ROW_NUMBER() OVER(PARTITION BY full_business_key ORDER BY precedence...)** is the core pattern for selecting one complete record deterministically.
4. **DISTINCT** removes rows identical on selected columns; **GROUP BY + per-column MAX** mixes fields across rows; **RANK/DENSE_RANK=1** retains tied peers.
5. Ordering must be deterministic and business-meaningful. `ingested_at` is not always the latest event; source version/LSN is more reliable.
6. When versions match yet payloads differ, a technical tie-breaker does not make the chosen row valid. Use conflict rules or quarantine.
7. Key canonicalization, NULLs, collations, and tenants must align across staging, PARTITION, target UNIQUE, and MERGE ON.
8. PostgreSQL ON CONFLICT, SQL Server/Oracle MERGE, MySQL ON DUPLICATE KEY, SQLite UPSERT, and BigQuery MERGE behave differently on duplicate sources.
9. A batch winner can still be **older than the target**; guard with version/precedence checks to prevent regression.
10. Include DELETE/tombstone events in winner selection; never filter them out beforehand and resurrect deleted records.
11. For **deltas**, never drop intermediate unapplied events.
12. Current-state, SCD2, and daily snapshots have different grains; never reuse the same PARTITION BY blindly.
13. Picking a deterministic winner does not ensure idempotency if UPDATE repeatedly adds/subtracts/increments values.
14. Unique constraints, transactions, concurrency control, auditing, and reconciliation are integral to a correct design.
15. The pipeline must **pick the right record, apply only when valid, and explain why non-winners lost**.

### DBMS Reference Documentation

When implementing, consult official documentation for your **exact version**:

- **PostgreSQL Documentation:** INSERT ... ON CONFLICT, EXCLUDED, Window Functions, Unique Constraints, Transaction Isolation.
- **Microsoft Learn — SQL Server:** MERGE (Transact-SQL), ROW_NUMBER, OUTPUT, Unique Indexes, Locking and Isolation.
- **Oracle Database SQL Language Reference:** MERGE, ROW_NUMBER, Analytic Functions, Unique Constraints, ORA-30926.
- **MySQL Reference Manual:** INSERT ... ON DUPLICATE KEY UPDATE, ROW_NUMBER, InnoDB Transactions, Unique Indexes.
- **SQLite Documentation:** UPSERT, Window Functions, ROW_NUMBER, UNIQUE, Transactions.
- **BigQuery GoogleSQL:** MERGE Statement, QUALIFY, ROW_NUMBER, DML.

**Core question:** **"How many candidates does each target key have in the source, why is one row selected, and what mechanism prevents stale versions or replayed events from corrupting valid state?"** Answering those three questions clearly is the foundation for safe, deterministic, and testable handling of duplicate-key sources in UPSERT/MERGE.
