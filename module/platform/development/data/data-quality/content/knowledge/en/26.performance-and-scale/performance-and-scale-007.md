# Optimizing Uniqueness Checks and Matching at Scale

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **exact uniqueness checks by business key** from **entity matching across variant records**, and control *false positive/false negative* errors at each stage.
2. Define **grain**, tenant, time window, source version, NULL values, normalization rules, and the data contract before optimizing performance.
3. Estimate the cost of **sorting, hash aggregation, index lookups, network shuffle, and quadratic pairwise comparison**, and identify CPU, memory, I/O, skew, and spill bottlenecks.
4. Use **PostgreSQL** for profiling, checking duplicate raw/canonical keys, and identifying duplicate groups and conflicting records without masking data emissions.
5. Select **unique indexes, partial indexes, composite indexes, hash/sort grouping, partitioning, and incremental state** based on correctness, verification scope, and cost rather than forcing one technique onto all data.
6. Build a **blocking/candidate generation → feature comparison → decision/review → entity linking** pipeline for large-scale matching, with recall checks and hot-block limits.
7. Understand why **Bloom filters, HyperLogLog, and hash fingerprints are filters or estimators** rather than replacements for exact duplicate verification when decisions have high impact.
8. Design multi-pass matching across email, phone, and token/canonical name; deduplicate candidate pairs; prevent cross-tenant matching; and avoid transitive auto-merging into a single entity.
9. Integrate **Java 17** into the pipeline for streaming processing, key-based hashing/mapping, bucketed external sort, evidence formatting, and reproducible threshold/decision evaluation.
10. Track metrics for **duplicate keys, candidate ratio, labeled recall/precision, processing rate, P95/P99, spill, max-block size, and check coverage** without trading correctness for throughput.

**Context:** An independent lesson in the **Performance and Scale** chapter, **DATA_QUALITY** module. The module evaluates quality across six dimensions—**completeness, validity, accuracy, consistency, uniqueness, and timeliness**—combining data profiling, rule/metric definition, anomaly detection, error-record handling, and pipeline monitoring with **SQL/Java**. The focus here is not merely running `GROUP BY` faster, but **checking the right target and observation frame**, then reducing algorithmic cost **without producing false PASS results or automatically merging two different customers**.

> **Two invariants:** (1) If the contract requires **each logical key to appear exactly once in the finalized dataset**, the uniqueness check must produce an **exact result or explicitly state incomplete evaluation**. (2) When matching two records using uncertain features, **candidates and scores are not proof of the same entity**; an *auto-link* result must satisfy evidence, threshold, and approval policies.

**Practice Scope:** All PostgreSQL/Java datasets in this lesson are **synthetic fixtures**, not real customer records. Counts, costs, thresholds, and timings are illustrative only and must not be treated as server/DB benchmarks or ready-to-use organizational entity-resolution policies.

## 1. Why do uniqueness checks and matching become expensive at scale?

A table with a few thousand rows can be checked with:

```sql
SELECT tenant_id,order_id,source_version_id,COUNT(*)
FROM some_staging_table
GROUP BY tenant_id,order_id,source_version_id
HAVING COUNT(*)>1;
```

When a table has hundreds of millions of rows across multiple tenants, partitions, CDC updates, and retries, the query may require:

- Reading most of the table or many object files.
- Redistributing rows with the same key to a single worker (*shuffle*).
- Building a hash table or sorting by key.
- Spilling intermediate data to disk when exceeding `work_mem`/memory budgets.
- Waiting on a hot partition with millions of rows sharing an empty or `"unknown"` value.
- Checking new records against historical state, not just rows within the current batch.

Entity matching is even harder: comparing every pair among $N$ records produces

\[
\binom{N}{2}=\frac{N(N-1)}{2}.
\]

pairs. With **10,000,000 records**, that is **49,999,995,000,000** pairs (nearly 50 trillion). Merely iterating over every pair far exceeds the budget of most ordinary pipelines; it requires **candidate generation/blocking, an index/search strategy, and verification of each candidate pair**.

### 1.1. A fast but wrong query is not an optimization

```text
SELECT DISTINCT order_id ...
```

may return the expected number of keys, yet it **erases retry traces** and **hides two different payloads sharing the same key**. Using `COUNT(DISTINCT order_id)` to measure the expected source or using `SUM(DISTINCT amount)` to fix inflated revenue can both produce a **false PASS**.

### 1.2. Correctness comes before speed

Order of priority:

1. Define **business identity + namespace + version + window**.
2. Define the **source-of-truth/expected manifest** and the finalized set.
3. Define **canonicalization semantics** and missing-value handling.
4. Establish an **exact/verifiable** check as the baseline.
5. Only then choose indexes, partitioning, incremental state, blocking, or approximate filters.
6. Compare the optimized result against the baseline using fixtures, mutation tests, and designed sampling.
7. Publish **coverage, cost, and uncertainty levels**—never turn an incomplete check into a PASS.

## 2. Three problems often lumped together as “dedup”

| Problem | Input and grain | Question | Acceptable output |
| --- | --- | --- | --- |
| **Exact uniqueness** | E.g., `(tenant_id,order_id,source_version_id)` | Does a logical key appear in multiple rows within the same scope? | Exact duplicate groups/extra rows; FAIL or COMPLETE PASS |
| **Canonical uniqueness** | Keys after contract-approved normalization | Are there duplicate keys after `trim/case/Unicode`? | Exact comparison on **canonical key**, along with raw variants and transform version |
| **Entity matching / record linkage** | Two or more records referring to the same person/company? | Same entity despite differences in name/phone/email? | Candidates, feature evidence, score/policy, AUTO_LINK/REVIEW/NO_LINK |

**You cannot use a unique index on `email_normalized` to conclude two customers are the same person**: an email may be a shared/family address or may have been reassigned. Conversely, **one entity** may have many order IDs and still satisfy the uniqueness contract at order grain.

### 2.1. Grain and namespace must be explicit

Suppose the same `order_id=O-100` appears as:

- TENANT-A, O-100, version V1;
- TENANT-B, O-100, version V1;
- TENANT-A, O-100, version V2.

These are **three valid, distinct source keys** if the contract is `(tenant,order,version)`. If the final table wants one current row per order, the grain is **different**: `(tenant,order)` with a winning-version rule and CDC audit. You cannot arbitrarily substitute `DISTINCT order_id` for the contract.

### 2.2. Event types that easily create false duplicates

```text
producer retry of same delivery attempt
broker at-least-once redelivery
CDC UPDATE with new source version
backfill of an already published partition
sink commit replay after checkpoint recovery
legitimate many-to-one source mapping
valid shared phone/email across two people
```

Each situation requires a different solution: **idempotent ingestion**, **temporal/versioned state**, **business key validation**, or **matching review**. Blindly “deduplicating” with a single operation can destroy valid history.

## 3. Algorithmic cost and data shape

### 3.1. Exact checks: hash, sort, and index

Given $N$ rows and $K$ distinct keys:

| Approach | Typical work | State size | Notes |
| --- | --- | --- | --- |
| Hash aggregate | Expected $O(N)$ with suitable distribution/hash | $O(K)$ plus metadata | Can spill; vulnerable to hot keys/skew |
| Sort + scan groups | $O(N\log N)$ in the standard comparison model | In-memory sort or external runs | Streaming groups after sort use memory proportional to max group |
| B-tree index probe per new row | Roughly $O(\log N)$ per probe with a suitable index | Index on disk/cache | Random I/O, contention, write amplification |
| Unique index/constraint | Enforced on write within one scope | Index + locking/MVCC | Reduces race risk, but must match exact grain/partition |
| Incremental key state | Proportional to new records + affected keys | State of currently effective keys | Safe only when CDC/retractions/idempotency are correct |

These complexities are **models**, not timing guarantees: network, I/O, serialization, key width, concurrent writes, collation, and skew can dominate.

### 3.2. Matching: from all pairs to candidate pairs

Let $C$ be the number of candidate pairs after blocking:

\[
\text{Pair reduction rate}
=1-\frac{C}{N(N-1)/2}.
\]

If a tenant-isolation policy applies, a fairer denominator is **permitted same-tenant pairs**, not all cross-tenant pairs that are disallowed from comparison. Even when $C\ll N^2$, a single block containing 100,000 records still generates

\[
\binom{100,000}{2}=4,999,950,000
\]

pairs. **Counting block sizes before a self-join** is an essential operational control.

### 3.3. Throughput must not be measured independently of quality

```text
rows/sec ↑ while missing expected records -> failed
candidate pairs/sec ↑ while precision is too low -> review overload
pair reduction ↑ while candidate recall ↓ -> missed true matches
fast index lookup while missing source partitions -> false PASS
fast hash-only decision with wrong collision/NULL semantics -> false merge
```

A solid approach must report **correctness + coverage + latency + cost + resource headroom**.

## 4. Multi-layer uniqueness and matching architecture

```mermaid
flowchart TD
    A["Trusted source manifest + immutable raw capture"] --> B["Schema/NULL/tenant/version precheck"]
    B --> C["Versioned canonicalization"]
    C --> D["Exact uniqueness and key conflict audit"]
    D --> E["Safe final sink / quarantine failures"]
    C --> F["Blocking keys and index / candidate generation"]
    F --> G["Candidate pairs with distinct pair identity"]
    G --> H["Exact features + optional fuzzy evidence"]
    H --> I{"Match decision policy"}
    I -->|"Strong verified evidence"| J["Approved link; versioned cluster"]
    I -->|"Ambiguous"| K["Manual review queue"]
    I -->|"Insufficient"| L["No link or unresolved"]
    E --> M["DQ metrics, lineage and release gates"]
    J --> M
    K --> M
    L --> M
```

**The two branches have different decision authority:** Exact uniqueness may BLOCK final publication if a contract-critical key is duplicated. Entity matching typically only produces **candidate links or review items**—it must not automatically rewrite business identities or silently merge master records without authorization.

### 4.1. Preserve raw values and provenance

```text
raw_key
canonical_key
canonicalization_version
source_event_id / source_version
delivery_attempt / ingestion_run
rule_id and evaluation run
conflict fields / sanitized evidence refs
decision type and reviewer
```

Never keep only the canonical value and discard the raw one; otherwise it becomes difficult to explain why two keys were grouped together, especially if the normalization rule changes or has a bug.

## 5. Fixture A: 15 delivery rows and 14 eligible keys

The exercise simulates **15 received source rows** across two tenants. There is **one NULL key** that must be flagged as `INVALID_KEY`; the remaining **14 rows** have complete `tenant_id, external_order_id, source_version_id` for uniqueness checks.

| Row | Tenant | Raw order ID | Version | Amount cents | Meaning |
| --- | --- | --- | --- | ---: | --- |
| 1 | A | `O-100` | V1 | 10,000 | First delivery |
| 2 | A | `O-100` | V1 | 10,000 | Retry, exact key and content duplicate |
| 3 | A | `O-101` | V1 | 20,000 | Valid |
| 4 | A | `O-102` | V1 | 15,000 | Valid |
| 5 | B | `O-100` | V1 | 9,000 | Different tenant, valid |
| 6 | A | `O-103` | V1 | 7,000 | Valid |
| 7 | A | `O-104` | V1 | 8,000 | First source value |
| 8 | A | `O-104` | V1 | **8,200** | Duplicate key with **amount conflict** |
| 9 | A | `O-105` | V1 | 6,000 | Valid |
| 10 | A | `O-105` | **V2** | 6,500 | Different version, valid at versioned grain |
| 11 | A | `O-106` | V1 | 4,000 | Valid |
| 12 | A | `O-107` | V1 | 5,000 | Clean raw key |
| 13 | A | ` O-107 ` | V1 | 5,000 | Duplicate **only after TRIM** |
| 14 | A | `O-108` | V1 | 3,000 | Valid |
| 15 | A | **NULL** | V1 | 1,234 | **Invalid key**, do not group NULL into one order |

When checking the **raw exact key** on the 14 eligible rows:

```text
raw exact duplicate groups = 2  [A/O-100/V1, A/O-104/V1]
raw exact extra rows       = 2
raw distinct exact keys    = 12
ineligible NULL-key rows   = 1
```

When applying the normalization rule checking `TRIM(order_id)`:

```text
canonical duplicate groups = 3
canonical extra rows       = 3
canonical distinct keys    = 11
eligible rows              = 14
invalid key rows           = 1
```

**Both answers are correct, but they refer to two different contracts.** A raw exact duplicate group may share the same payload (O-100) or have a **content conflict** (O-104). Group `O-107` only emerges after canonicalization and requires storing both raw variants.

### 5.1. Common pitfalls to avoid

- **Row 5** is not a duplicate of row 1 because the tenant differs.
- **Row 10** is not a duplicate of row 9 when version is part of the key.
- **Row 8** must not pick `MAX(amount)`/`MIN(amount)` as the “correct record” without an authoritative source/version rule.
- **Row 15** must not be treated as a valid order with a NULL key; if 10,000 rows have NULL, `GROUP BY NULL` creates a **false hot bucket**.
- **Row 13** may be canonicalized via `TRIM`, but the raw variant, rule version, and impact on every consumer must be preserved.

## 6. Define the key before optimizing

### 6.1. A data product can have multiple uniqueness layers

| Layer | Example key | Rule |
| --- | --- | --- |
| Ingestion delivery | `source_topic,partition,offset` | One event log identity |
| Source event | `tenant,source_event_id` | Event retry idempotency |
| Versioned order | `tenant,order_id,source_version` | One immutable source order version |
| Current order state | `tenant,order_id` | One current winner after CDC apply |
| Published batch row | `run_id,tenant,order_id` | One aggregated order/run |
| Matching candidate pair | `tenant,min(entity_a,entity_b),max(...)` | Avoid processing both directions twice |
| Entity cluster member | `cluster_version,entity_id` | Never assume transitive matches are verified |

You cannot use one fixed index for every layer. **The business rule** determines the key, and the optimization tool must serve that exact key.

### 6.2. Independent expected source

If the manifest states there should be 1 million distinct order keys, while actual staging only has 950,000 unique rows, `GROUP BY HAVING COUNT(*)>1` may PASS **uniqueness** while **completeness** still FAILS. Conversely, 1 million output rows could be **999,999 keys + one duplicate** while simultaneously missing one expected key. You must check:

```text
expected_set − actual_set (missing)
actual_set − expected_set (unexpected)
actual multiplicity per expected key (duplicate)
content/version fidelity per key
```

**Optimizing uniqueness must not sacrifice completeness and accuracy reconciliation** in the DATA_QUALITY module.

## 7. Semantically sound, versioned, testable key normalization

### 7.1. “Normalization” does not mean “strip every character”

Operations that can be valid **when approved by the business owner**:

- Stripping leading/trailing spaces on an order ID if the source guarantees they carry no meaning.
- Lowercasing/folding the email domain/local part per an authoritative policy; **never assume all emails are uniformly case-insensitive**.
- Normalizing Unicode to a chosen form (NFC/NFKC) after testing impact.
- Normalizing phone numbers via a region-aware library/method with validation capability.
- Preserving spaces in personal names where appropriate; do not “strip all diacritics” as a mandatory identification step.

Operations that can **collapse two distinct entities into the same key**: stripping Vietnamese diacritics, stripping `+` subaddress tags from email addresses, stripping leading zeros from identifiers, or automatically removing dots from all email addresses. Every canonicalization algorithm must have a **version, scope/locale, test corpus, and collision-review policy**.

### 7.2. Matching keys and identity keys are not the same

```text
raw order ID:
  " O-107 "

canonical order key trim-v1:
  "O-107"

raw customer name:
  "Nguyễn Văn An"

matching feature (transliteration/token name):
  "nguyen van an"

authoritative entity ID:
  NOT DERIVED solely from name feature
```

Normalizing a name to build a **blocking key** can erase important distinctions. Never use a normalized name as an **identity primary key**. A person may change their name, many people share the same name, and phones/emails can also be shared.

### 7.3. NULL, empty strings, and placeholders

`NULL`, `''`, `'N/A'`, `'unknown'`, and `'0000000000'` should not by default be treated as the same **real identity value**. For exact NOT NULL keys:

```text
NULL-key row -> INVALID_KEY / QUARANTINE
empty/whitespace-only -> INVALID_KEY after canonicalization
placeholder token -> invalid/unknown according to contract
valid canonical key -> eligible exact uniqueness
```

Putting all NULLs into a single matching block causes pair counts to explode. When records lack sufficient features, **route them to unresolved/no candidate** rather than using a shared `"UNKNOWN"` key to merge them.

## 8. PostgreSQL: ingestion schema and independent expected source

The SQL below uses **PostgreSQL** in a sandbox database, run in order. Do not run illustrative delete/DDL commands against production data. All datasets are **synthetic**.

### 8.1. Emissions table intentionally non-unique on business key

```sql
CREATE TABLE dq_scale_raw_emissions (
    row_id             BIGINT PRIMARY KEY,
    ingestion_run_id   TEXT NOT NULL,
    tenant_id          TEXT NOT NULL,
    raw_order_id       TEXT,
    source_version_id  TEXT NOT NULL,
    amount_cents       BIGINT NOT NULL,
    received_at        TIMESTAMPTZ NOT NULL,
    source_event_ref   TEXT NOT NULL,
    payload_marker     TEXT NOT NULL,
    CHECK (amount_cents>=0)
);
```

The **emissions** table must accept retries and conflicts for investigation. `payload_marker` is a **simple content marker** in the fixture, **not a real SHA-256 hash**. Production should record immutable raw object refs, trustworthy digests, attempt IDs, and provenance. Do not collapse emissions via a unique key on capture if doing so hides faulty source deliveries; the final *settled* table can enforce uniqueness separately.

### 8.2. Independent manifest at canonical grain

```sql
CREATE TABLE dq_scale_expected_keys (
    manifest_version    TEXT NOT NULL,
    tenant_id           TEXT NOT NULL,
    canonical_order_id  TEXT NOT NULL,
    source_version_id   TEXT NOT NULL,
    expected_ref        TEXT NOT NULL,
    PRIMARY KEY (
        manifest_version,
        tenant_id,canonical_order_id,source_version_id
    )
);
```

An **independent source** is critical. If `expected_keys` is built using `SELECT DISTINCT` from the very staging table under test, every missing record is excluded from the denominator, and every unexpected key is automatically accepted. In the fixture, we declare expected keys from a separate business-known list.

### 8.3. Insert 15 rows intentionally containing duplicates and NULL

```sql
INSERT INTO dq_scale_raw_emissions (
    row_id,ingestion_run_id,
    tenant_id,raw_order_id,source_version_id,
    amount_cents,received_at,
    source_event_ref,payload_marker
) VALUES
(1,'LOAD-1','TENANT-A','O-100','V1',10000,
 TIMESTAMPTZ '2026-12-10 01:00:00+00',
 'evt-001','P-O100-10000'),
(2,'LOAD-1','TENANT-A','O-100','V1',10000,
 TIMESTAMPTZ '2026-12-10 01:01:00+00',
 'evt-001-retry','P-O100-10000'),
(3,'LOAD-1','TENANT-A','O-101','V1',20000,
 TIMESTAMPTZ '2026-12-10 01:02:00+00',
 'evt-003','P-O101-20000'),
(4,'LOAD-1','TENANT-A','O-102','V1',15000,
 TIMESTAMPTZ '2026-12-10 01:03:00+00',
 'evt-004','P-O102-15000'),
(5,'LOAD-1','TENANT-B','O-100','V1',9000,
 TIMESTAMPTZ '2026-12-10 01:04:00+00',
 'evt-005','P-B-O100-9000'),
(6,'LOAD-1','TENANT-A','O-103','V1',7000,
 TIMESTAMPTZ '2026-12-10 01:05:00+00',
 'evt-006','P-O103-7000'),
(7,'LOAD-1','TENANT-A','O-104','V1',8000,
 TIMESTAMPTZ '2026-12-10 01:06:00+00',
 'evt-007','P-O104-8000'),
(8,'LOAD-1','TENANT-A','O-104','V1',8200,
 TIMESTAMPTZ '2026-12-10 01:07:00+00',
 'evt-008','P-O104-8200'),
(9,'LOAD-1','TENANT-A','O-105','V1',6000,
 TIMESTAMPTZ '2026-12-10 01:08:00+00',
 'evt-009','P-O105-V1-6000'),
(10,'LOAD-1','TENANT-A','O-105','V2',6500,
 TIMESTAMPTZ '2026-12-10 01:09:00+00',
 'evt-010','P-O105-V2-6500'),
(11,'LOAD-1','TENANT-A','O-106','V1',4000,
 TIMESTAMPTZ '2026-12-10 01:10:00+00',
 'evt-011','P-O106-4000'),
(12,'LOAD-1','TENANT-A','O-107','V1',5000,
 TIMESTAMPTZ '2026-12-10 01:11:00+00',
 'evt-012','P-O107-5000'),
(13,'LOAD-1','TENANT-A',' O-107 ','V1',5000,
 TIMESTAMPTZ '2026-12-10 01:12:00+00',
 'evt-013','P-O107-5000'),
(14,'LOAD-1','TENANT-A','O-108','V1',3000,
 TIMESTAMPTZ '2026-12-10 01:13:00+00',
 'evt-014','P-O108-3000'),
(15,'LOAD-1','TENANT-A',NULL,'V1',1234,
 TIMESTAMPTZ '2026-12-10 01:14:00+00',
 'evt-015','P-NULL-1234');
```

### 8.4. Declare 11 canonical expected keys

```sql
INSERT INTO dq_scale_expected_keys (
    manifest_version,tenant_id,
    canonical_order_id,source_version_id,expected_ref
) VALUES
('M-1','TENANT-A','O-100','V1','expected:A/O100/V1'),
('M-1','TENANT-A','O-101','V1','expected:A/O101/V1'),
('M-1','TENANT-A','O-102','V1','expected:A/O102/V1'),
('M-1','TENANT-B','O-100','V1','expected:B/O100/V1'),
('M-1','TENANT-A','O-103','V1','expected:A/O103/V1'),
('M-1','TENANT-A','O-104','V1','expected:A/O104/V1'),
('M-1','TENANT-A','O-105','V1','expected:A/O105/V1'),
('M-1','TENANT-A','O-105','V2','expected:A/O105/V2'),
('M-1','TENANT-A','O-106','V1','expected:A/O106/V1'),
('M-1','TENANT-A','O-107','V1','expected:A/O107/V1'),
('M-1','TENANT-A','O-108','V1','expected:A/O108/V1');
```

In a real system, the manifest must carry **producer authority, completeness/cutoff, signature/version, and source snapshots**. The `M-1` label and references above are purely educational data and do not by themselves prove source quality.

## 9. PostgreSQL: precheck, canonicalization, and exact groups

### 9.1. Do not collapse NULL into a valid duplicate group

```sql
SELECT
    COUNT(*) AS received_rows,
    COUNT(*) FILTER (
        WHERE raw_order_id IS NULL
           OR BTRIM(raw_order_id)=''
    ) AS invalid_order_id_rows,
    COUNT(*) FILTER (
        WHERE raw_order_id IS NOT NULL
          AND BTRIM(raw_order_id)<>''
    ) AS eligible_rows
FROM dq_scale_raw_emissions
WHERE ingestion_run_id='LOAD-1';
```

**Expected:** `received=15`, `invalid=1`, `eligible=14`. If the source manifest expects 15 **business orders**, having an invalid key blocks certifying full uniqueness/completeness; do not report “PASS because the 14 valid keys have no issues” when even the valid subset still contains duplicates.

### 9.2. Canonical view version trim-v1

```sql
CREATE VIEW dq_scale_canonical_emissions AS
SELECT
    row_id,ingestion_run_id,
    tenant_id,raw_order_id,
    NULLIF(BTRIM(raw_order_id),'')
        AS canonical_order_id,
    'trim-v1'::text AS canonicalization_version,
    source_version_id,
    amount_cents,received_at,
    source_event_ref,payload_marker
FROM dq_scale_raw_emissions;
```

**This lesson's contract only trims leading/trailing whitespace.** Do not automatically lowercase all order IDs or strip punctuation/hyphens. Whenever a canonicalization rule changes, create a **new version** and recompute impact rather than silently mutating published keys.

### 9.3. Duplicate groups by raw exact identity

```sql
SELECT
    tenant_id,raw_order_id,source_version_id,
    COUNT(*) AS row_n,
    COUNT(*)-1 AS extra_rows,
    ARRAY_AGG(row_id ORDER BY row_id) AS row_ids,
    COUNT(DISTINCT amount_cents) AS distinct_amounts
FROM dq_scale_raw_emissions
WHERE ingestion_run_id='LOAD-1'
  AND raw_order_id IS NOT NULL
  AND BTRIM(raw_order_id)<>''
GROUP BY tenant_id,raw_order_id,source_version_id
HAVING COUNT(*)>1
ORDER BY tenant_id,raw_order_id;
```

**Expected:**

| Key | Rows | Extra | Amount variants | Signal |
| --- | ---: | ---: | ---: | --- |
| TENANT-A/O-100/V1 | 2 | 1 | 1 | Exact duplicate |
| TENANT-A/O-104/V1 | 2 | 1 | **2** | Conflict, do not silent-dedup |

### 9.4. Groups by canonical identity

```sql
SELECT
    tenant_id,canonical_order_id,
    source_version_id,
    COUNT(*) AS row_n,
    COUNT(*)-1 AS extra_rows,
    COUNT(DISTINCT raw_order_id) AS raw_spellings_n,
    COUNT(DISTINCT amount_cents) AS amount_variants_n,
    ARRAY_AGG(
        row_id ORDER BY row_id
    ) AS row_ids
FROM dq_scale_canonical_emissions
WHERE ingestion_run_id='LOAD-1'
  AND canonical_order_id IS NOT NULL
GROUP BY
    tenant_id,canonical_order_id,source_version_id
HAVING COUNT(*)>1
ORDER BY tenant_id,canonical_order_id;
```

**Expected:** exactly three groups—`O-100`, `O-104`, `O-107`—for TENANT-A; **2 rows and 1 extra each**. For O-107, `raw_spellings_n=2`; O-104 has `amount_variants_n=2`. Those numbers represent **different kinds of deduplication evidence**, not three orders to delete arbitrarily.

### 9.5. Distinct counts and duplicate rate with the right denominator

```sql
WITH valid AS (
    SELECT *
    FROM dq_scale_canonical_emissions
    WHERE ingestion_run_id='LOAD-1'
      AND canonical_order_id IS NOT NULL
),
groups AS (
    SELECT
        tenant_id,canonical_order_id,
        source_version_id,COUNT(*) AS n
    FROM valid
    GROUP BY
        tenant_id,canonical_order_id,source_version_id
)
SELECT
    (SELECT COUNT(*) FROM valid) AS eligible_n,
    COUNT(*) AS distinct_canonical_key_n,
    COUNT(*) FILTER (WHERE n>1)
        AS duplicate_key_group_n,
    COALESCE(
        SUM(n-1) FILTER (WHERE n>1),0
    ) AS extra_row_n,
    ROUND(
        100.0 * COALESCE(
            SUM(n-1) FILTER (WHERE n>1),0
        ) / NULLIF((SELECT COUNT(*) FROM valid),0),2
    ) AS extra_row_share_pct
FROM groups;
```

**Expected:** `eligible=14`; `distinct canonical keys=11`; `duplicate groups=3`; `extra rows=3`; `extra row share=3/14≈21.43%`. The **duplicate-group share across 11 keys** is `3/11≈27.27%`, distinct from 3/14; every metric requires an explicit denominator and grain.

## 10. PostgreSQL: identifying conflicts, retries, and canonical variants

### 10.1. Do not use `MIN(amount_cents)` as the “true value”

```sql
SELECT
    tenant_id,canonical_order_id,
    source_version_id,
    COUNT(*) AS row_n,
    COUNT(DISTINCT amount_cents) AS amount_variants_n,
    COUNT(DISTINCT payload_marker) AS content_markers_n,
    ARRAY_AGG(
        row_id ORDER BY row_id
    ) AS evidence_row_ids
FROM dq_scale_canonical_emissions
WHERE canonical_order_id IS NOT NULL
GROUP BY
    tenant_id,canonical_order_id,source_version_id
HAVING COUNT(*)>1
ORDER BY canonical_order_id;
```

Result:

```text
O-100  rows=2  amount_variants=1  content_markers=1
O-104  rows=2  amount_variants=2  content_markers=2
O-107  rows=2  amount_variants=1  content_markers=1
```

**O-104** must be tagged `CONFLICTING_VALUES_SAME_KEY` for source/version investigation; **O-100** may be an identical delivery retry, though event ID/source evidence is needed to confirm; **O-107** is a canonical collision caused by raw spelling.

### 10.2. Detecting multiple raw spellings for one canonical key

```sql
SELECT
    tenant_id,canonical_order_id,
    source_version_id,
    ARRAY_AGG(
        DISTINCT raw_order_id
    ) AS raw_spellings,
    COUNT(DISTINCT raw_order_id)
        AS raw_spelling_n
FROM dq_scale_canonical_emissions
WHERE canonical_order_id IS NOT NULL
GROUP BY
    tenant_id,canonical_order_id,source_version_id
HAVING COUNT(DISTINCT raw_order_id)>1;
```

**Expected:** TENANT-A/O-107/V1 has `"O-107"` and `" O-107 "`. Attach `normalization_rule_version=trim-v1` to the finding so it remains reproducible later.

### 10.3. Source/version precedence instead of an arbitrary winner

When two rows share `(tenant,order,version)` with different payload amounts, do not run:

```sql
-- ANTI-PATTERN: hides business content conflicts.
SELECT tenant_id,canonical_order_id,
       MAX(amount_cents)
FROM dq_scale_canonical_emissions
GROUP BY tenant_id,canonical_order_id;
```

That query also **drops `source_version_id`**, wrongly collapsing V1/V2 of O-105. The system must apply **approved source order/version precedence, event idempotency, a trusted corrected version, or conflict investigation**. A final table may hold one current winner **after** the decision is recorded as evidence, while the raw emission ledger must remain subject to retention.

## 11. SQL manifest reconciliation and coverage to avoid “PASS because no errors seen”

### 11.1. Expected → actual canonical keys

```sql
WITH actual AS (
    SELECT DISTINCT
        tenant_id,canonical_order_id,
        source_version_id
    FROM dq_scale_canonical_emissions
    WHERE ingestion_run_id='LOAD-1'
      AND canonical_order_id IS NOT NULL
)
SELECT
    e.tenant_id,e.canonical_order_id,
    e.source_version_id
FROM dq_scale_expected_keys AS e
LEFT JOIN actual AS a
  ON a.tenant_id=e.tenant_id
 AND a.canonical_order_id=e.canonical_order_id
 AND a.source_version_id=e.source_version_id
WHERE e.manifest_version='M-1'
  AND a.canonical_order_id IS NULL
ORDER BY e.tenant_id,e.canonical_order_id;
```

**Expected:** 0 missing keys in the fixture. This **does not mean uniqueness PASSES**: there are still three canonical duplicate groups and one invalid-key row requiring handling.

### 11.2. Actual → expected canonical keys

```sql
WITH actual AS (
    SELECT DISTINCT
        tenant_id,canonical_order_id,
        source_version_id
    FROM dq_scale_canonical_emissions
    WHERE ingestion_run_id='LOAD-1'
      AND canonical_order_id IS NOT NULL
)
SELECT
    a.tenant_id,a.canonical_order_id,
    a.source_version_id
FROM actual AS a
LEFT JOIN dq_scale_expected_keys AS e
  ON e.manifest_version='M-1'
 AND e.tenant_id=a.tenant_id
 AND e.canonical_order_id=a.canonical_order_id
 AND e.source_version_id=a.source_version_id
WHERE e.canonical_order_id IS NULL
ORDER BY a.tenant_id,a.canonical_order_id;
```

**Expected:** 0 unexpected keys. This checks **source identity coverage** and does not replace content fidelity verification.

### 11.3. A proper dashboard separates verdicts

```text
Manifest M-1 expected canonical keys:         11
Distinct observed canonical keys:            11
Expected-minus-observed keys:                 0
Observed-minus-expected keys:                 0
Eligible non-null-key emissions:             14
Invalid key emissions:                        1
Canonical duplicated-key groups:              3
Canonical extra emissions:                    3
Conflicting amount groups:                    1
Normalization raw-spelling groups:            1

Source identity coverage in fixture:   COMPLETE
Unique-final-order-grain check:         FAIL
Invalid-key rule:                       FAIL
Release gate (illustrative critical):   BLOCK
```

Do not add `3 duplicate groups + 1 conflict + 1 normalization group` into 5 distinct affected logical orders, because conflict and normalization are **subclassifications of the groups already counted**.

## 12. Choosing execution plans and indexes purposefully

### 12.1. Read `EXPLAIN` instead of assuming an index is always faster

Example:

```sql
EXPLAIN (ANALYZE,BUFFERS,VERBOSE)
SELECT
    tenant_id,
    BTRIM(raw_order_id) AS canonical_order_id,
    source_version_id,
    COUNT(*) AS n
FROM dq_scale_raw_emissions
WHERE ingestion_run_id='LOAD-1'
  AND raw_order_id IS NOT NULL
  AND BTRIM(raw_order_id)<>''
GROUP BY
    tenant_id,BTRIM(raw_order_id),source_version_id
HAVING COUNT(*)>1;
```

**In a small sandbox, the resulting plan may be `Seq Scan + HashAggregate` and still be optimal.** Do not invent millisecond timings or claim PostgreSQL must pick a particular operator. In production, record **server/version, table size, distribution, indexes, `work_mem`, cache warm/cold state, concurrency, plan, and latency**.

Metrics to observe:

| Metric / plan node | What to learn |
| --- | --- |
| `Seq Scan` / `Index Scan` / `Index Only Scan` | Is it scanning the full table or filtering effectively? |
| `HashAggregate` | Number of groups, memory, batches/spill |
| `Sort` / `GroupAggregate` | Sort method, disk spill, order keys |
| `Buffers: shared hit/read` | Cache hits and actual I/O |
| `temp read/written` | Disk spill due to memory pressure |
| `rows estimated vs actual` | Whether cardinality statistics are skewed |
| Parallel workers | Coordination cost and skew, not just core count |
| Query runtime at steady load | P95/P99 and contention overhead |

`EXPLAIN ANALYZE` **executes the query** and can incur substantial I/O. Run it only in **approved environments/data slices**, avoiding arbitrary execution against production tables under load. For write statements, use a transaction sandbox or an approved measurement method.

### 12.2. Controlled expression index for canonical keys

```sql
CREATE INDEX dq_scale_idx_trim_key_v1
ON dq_scale_raw_emissions (
    tenant_id,
    (BTRIM(raw_order_id)),
    source_version_id
)
WHERE raw_order_id IS NOT NULL
  AND BTRIM(raw_order_id)<>'';
```

This index helps **lookups filtering by tenant/key/version**, but does not guarantee a full `GROUP BY` will always beat a Seq Scan. Query expressions/predicates must match the index; statistics, selectivity, cache, and data volume govern the planner's choice. Indexes carry **write, VACUUM, bloat, and storage costs**, especially on write-heavy streams.

A safer pattern for multi-step canonicalization is to **persist the computed canonical key/version from a governed service**, build a composite index on the canonical column, and retain the raw key. When the algorithm changes, backfill by **`canonicalization_version`** rather than silently updating the same column without lineage.

### 12.3. Indexes for ingestion runs and audit windows

```sql
CREATE INDEX dq_scale_idx_ingestion_run_key
ON dq_scale_raw_emissions (
    ingestion_run_id,tenant_id,
    source_version_id,raw_order_id
);

CREATE INDEX dq_scale_idx_received_at
ON dq_scale_raw_emissions (received_at);
```

Create **only indexes serving real access patterns**. An index on `received_at` helps certain time filters, but does not guarantee key predicates will use it; separate indexes on many columns can slow batch loads. For very large tables, consider **BRIN** on time columns correlated with physical storage order if verified in practice, though it does not replace B-tree key lookups.

### 12.4. Refresh statistics before forcing a plan

When estimated distinct keys diverge sharply from actuals, improve estimates by:

- Running approved statistics updates after large ingests.
- Raising the statistics target **selectively** for critical key columns when needed.
- Using extended statistics for correlated columns where PostgreSQL supports them.
- Inspecting partition-level stats, NULL fractions, and hot-key histograms.
- Re-measuring the workload on the same data distribution after the update.

Do not force `enable_seqscan=off` or raise `work_mem` indefinitely just for a “fast-looking” plan; concurrency and aggregate memory impact can be worse.

## 13. Unique constraints and final sink: catch early without losing evidence

### 13.1. Staging retains every emission; the final table enforces grain

```sql
CREATE TABLE dq_scale_final_order_versions (
    tenant_id          TEXT NOT NULL,
    canonical_order_id TEXT NOT NULL,
    source_version_id  TEXT NOT NULL,
    amount_cents       BIGINT NOT NULL,
    canonical_rule     TEXT NOT NULL,
    source_row_id      BIGINT NOT NULL,
    approved_at        TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        tenant_id,canonical_order_id,source_version_id
    )
);
```

The primary key on the final table prevents **two final rows for the same logical version key**. It **cannot determine who is right** in O-104 and does not distinguish a delivery retry from a conflicting payload. Using `ON CONFLICT DO NOTHING` on raw errors can silently discard the second record; **compare content/hash/source version before calling something idempotent**.

### 13.2. Produce candidates only when there is no conflict in scope

```sql
WITH grouped AS (
    SELECT
        tenant_id,canonical_order_id,
        source_version_id,
        COUNT(*) AS emission_n,
        COUNT(DISTINCT amount_cents) AS amount_n,
        COUNT(DISTINCT payload_marker)
            AS payload_n,
        MIN(row_id) AS example_row_id,
        MIN(amount_cents) AS one_amount
    FROM dq_scale_canonical_emissions
    WHERE ingestion_run_id='LOAD-1'
      AND canonical_order_id IS NOT NULL
    GROUP BY tenant_id,canonical_order_id,source_version_id
)
SELECT
    tenant_id,canonical_order_id,
    source_version_id,one_amount,
    example_row_id
FROM grouped
WHERE emission_n=1
  AND amount_n=1
  AND payload_n=1
ORDER BY tenant_id,canonical_order_id,source_version_id;
```

**Expected:** 8 groups (11 canonical groups minus three groups with duplicates). These are only **provisional candidates**; if business policy accepts identical exact retries with sufficient source evidence, O-100/O-107 may be handled via separate idempotent settlement, while O-104 still requires conflict investigation. **Do not** claim those 8 candidates constitute the entire publishable final batch.

### 13.3. The sink must also guard against same-key races

Two ingestion workers may both check `NOT EXISTS` and then both insert. An app-only check suffers a **time-of-check/time-of-use race**; database unique constraints, transaction isolation, and idempotent writes/compare-on-conflict protect against it. A unique key registry may be used if partitioning does not support direct global uniqueness, provided it is updated atomically with the transaction/coordination boundary.

### 13.4. Do not pick the winner by “latest arrival”

`MAX(received_at)` / last-write-wins is valid only when **explicitly permitted** by contract and when tie-breaking/source version is defined. A retry arriving later does not mean fresher business data. CDC requires authoritative version/offset ordering, out-of-order handling, and tombstone support.

## 14. Incremental uniqueness: check new records against all relevant state

### 14.1. Two mandatory checks

Given new batch $B_t$ and previously active key set $S_{t-1}$:

\[
\text{duplicates within batch}
=\text{keys appearing } >1 \text{ in } B_t
\]

\[
\text{cross-batch collisions}
=\operatorname{keys}(B_t)\cap S_{t-1}.
\]

**Checking only within a microbatch** misses duplicates between today's batch and yesterday's. At the same time, not every key appearing in history is an error if the contract permits a **new source version** or order state update; state key and validity window semantics must be defined.

### 14.2. Illustrative state store

```sql
CREATE TABLE dq_scale_active_key_registry (
    tenant_id            TEXT NOT NULL,
    canonical_order_id   TEXT NOT NULL,
    source_version_id    TEXT NOT NULL,
    active_source_ref    TEXT NOT NULL,
    canonical_rule       TEXT NOT NULL,
    last_confirmed_at    TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        tenant_id,canonical_order_id,source_version_id
    )
);
```

Overlap query:

```sql
WITH incoming AS (
    SELECT DISTINCT
        tenant_id,canonical_order_id,
        source_version_id
    FROM dq_scale_canonical_emissions
    WHERE ingestion_run_id='LOAD-1'
      AND canonical_order_id IS NOT NULL
)
SELECT
    i.tenant_id,i.canonical_order_id,
    i.source_version_id,
    r.active_source_ref
FROM incoming AS i
JOIN dq_scale_active_key_registry AS r
  ON r.tenant_id=i.tenant_id
 AND r.canonical_order_id=i.canonical_order_id
 AND r.source_version_id=i.source_version_id;
```

**The fixture registry is empty** unless seeded separately, so the query returns 0 rows initially. In production, the registry must contain state checkpointed/committed atomically with the final sink, otherwise crash gaps occur. When overlapping rows appear, distinguish **duplicate event retry**, **same-version conflict**, and **legitimate reprocess replay** using lineage/idempotency policy.

### 14.3. CDC updates, deletes, and replay

```text
source order O-105 V1 amount=6000
source order O-105 V2 amount=6500
```

Both versions are **valid** in a versioned data product. In a current-state table, apply V2 replacing V1 **according to verified source ordering**, without counting “the same order ID twice” as a current duplicate. On CDC DELETE/tombstone, remove/close active state per ordering and retention contracts; do not run ad-hoc `DELETE` statements to hide findings in the raw ledger.

### 14.4. Three-step transaction and commit ordering

A consistent design requires:

1. **Validate the source envelope** and compute the canonical key using the approved version.
2. **Compare/claim the key** in the database/state store atomically with the final record or transactional outbox.
3. **Commit the checkpoint** only after the write/evidence is durable; retries reuse the same event idempotency key.

Committing the checkpoint before writing the final sink risks **data loss** on crash. Writing the final sink before the checkpoint without idempotency risks **data duplication** on retry. No broker configuration flag alone guarantees end-to-end exactly-once semantics; end-to-end properties depend on all sink and state side effects.

### 14.5. Key-state TTL does not follow business retention automatically

If a source can replay/backfill up to 90 days back while the key registry retains only 7 days, collisions from day 8 onward slip through. Retaining state forever increases storage and privacy/retention obligations. **Replay horizon, watermarks, deletion rules, source version semantics, and state TTL** must be aligned; when history is insufficient to verify, report **`UNVERIFIED_HISTORY_SCOPE`**, not PASS.

## 15. Partitioning: faster when scope aligns, wrong when keys span partitions

### 15.1. Daily partitioning does not guarantee global uniqueness

Suppose a table is partitioned by `source_day`, yet the key contract requires `(tenant_id,order_id)` to be **unique across the entire year**. A unique index per day proves only **per-day uniqueness**. The same order across two different days slips through without a cross-partition index, state table, or registry.

**In PostgreSQL, unique/primary-key constraints on partitioned tables impose rules on the partition key**: you cannot treat per-child unique indexes as a global unique constraint if the uniqueness key excludes the partition key. Choose a partition strategy aligned with the key or maintain a **global key registry/coordination mechanism**.

### 15.2. Partition pruning must match query predicates

Partitioning by `tenant_id`/`business_day` reduces scanned partitions when queries supply exact filters. If a query only filters `WHERE order_id='O-100'` without tenant or day, the planner may have to scan many partitions. **Too many tiny partitions** inflate metadata/planning overhead; **partitions that are too large** hurt pruning and parallelism.

### 15.3. Hash partitioning by key vs range partitioning by time

| Strategy | Useful for | Risk |
| --- | --- | --- |
| Hash by tenant+logical key | Co-locating matching keys for grouping/indexing | Key hotspots and rebalancing |
| Range by event date | Time-window scans, expiry | Cross-day duplicates need global checks |
| Hybrid tenant/hash + date | Isolation and pruning | Increased complexity and index maintenance |
| File partitioning by source system | Ingest parallelism | Cross-source entity matching is not co-located |

No single strategy fits both **exact uniqueness** and **fuzzy entity matching**: blocking keys on email/phone have very different distributions from order IDs.

## 16. Skew, hot keys, and memory

### 16.1. Why can a single “unknown” key stall an entire cluster?

Suppose 10 million customer records have 2 million missing phones. Creating a blocking key `phone='UNKNOWN'` puts 2 million records into one block, generating:

\[
\frac{2,000,000\times 1,999,999}{2}
=1,999,999,000,000
\]

pairs—nearly 2 trillion pairs from **one missing value**. You cannot treat this block by adding RAM/cores and calling it optimization.

**Solution:** do not build blocking keys from NULL/placeholders, enforce minimum-evidence rules, use multiple independent passes, and monitor coverage. For legitimate hot blocks (common names, common email domains), split using additional reliable features or cap candidates with recall evaluation.

### 16.2. Salting optimizes distribution, not skipped comparisons

Salting a hash splits a hot key across multiple reducers, but for exact uniqueness, if replicas of **the same logical key** land in different salt buckets **without a final merge**, duplicates are missed. A two-phase design:

```text
Phase 1: local partial aggregates per salted bucket
Phase 2: global combine by ORIGINAL full logical key
Phase 3: exact duplicate verdict and evidence
```

For matching pair generation, splitting a block into shards and comparing only **within each shard** drops all pairs spanning different shards. Completeness requires a **cross-shard pair schedule** or alternative blocking passes with verified recall; never produce wrong results in the name of “performance optimization”.

### 16.3. Pre-aggregation can reduce network shuffle

If 1 million emissions contain many retries on the same key, each worker can locally pre-aggregate into `(key, count, content conflict summaries)` before shuffling summaries. Retain:

```text
original key and canonical version
total emission count
content-hash/fingerprint variants
source event/attempt provenance references
sample evidence records (bounded)
conflict flags and missingness
```

Never pre-aggregate via `SELECT DISTINCT key` dropping **counts and content evidence**, because reducing network traffic at the cost of losing defect detection defeats the purpose.

## 17. Bloom filter, hash fingerprint, HyperLogLog: use in the right place

### 17.1. Bloom filter

A Bloom filter supports **membership testing** against a key set, typically yielding:

- **Definitely not present** under correct implementation and maintenance assumptions.
- **Possibly present**, which may be a **false positive**.
- Key deletion requires specialized variants/solutions; stale filters cause false negatives.

Therefore:

```text
Bloom says ABSENT -> skip expensive exact lookup
  only if filter is complete/current for required scope

Bloom says MAYBE PRESENT -> exact key lookup
  before declaring duplicate/denying record
```

If the filter is **incomplete**, even `ABSENT` is unsafe for global uniqueness. Never use Bloom `MAYBE` as a final duplicate verdict, especially when downstream side effects occur.

### 17.2. Fingerprints/hashes are not absolute identity keys

A fast hash used for bucketing or preliminary comparison **can collide**. SHA-256 has an extremely low collision probability in many contexts and is useful for integrity, but concluding two **business identities** are identical still requires matching **canonical key/tenant/version** and provenance policies; identical payload bytes do not mean two customers are the same person.

Never use `hash(canonical_name)` as a unique entity PK. If a hash collision occurs or canonicalization collapses two distinct values, `ON CONFLICT DO NOTHING` will silently drop a record.

### 17.3. HyperLogLog and cardinality sketches

HyperLogLog **estimates distinct key counts** with bounded error; it is suitable for dashboard profiling or choosing execution strategies. It **does not identify specific duplicate groups**, and `estimated_distinct ≈ N` does not prove exact uniqueness PASSES. Critical quality gates require exact grouping/index/key-state validation, or an **`UNVERIFIED`** verdict when budgets are insufficient.

### 17.4. Sampling can detect trends but cannot prove absence of duplicates

A 1% sample can expose skew or duplicate hotspots, but **seeing zero duplicates in a sample does not prove zero duplicates across the dataset**. When sampling to estimate duplicate rates, specify the sampling frame, unit, selection probabilities, stratification, confidence bounds, and **missed rare critical keys**.

## 18. Fixture B: matching eight customer profiles with safe blocking

Unlike unique `order_id` checks, customer matching must identify **profiles that may belong to the same person** despite differences in diacritics, casing, or phone formatting. A shared phone or email is **not by default proof of identity**.

### 18.1. Eight synthetic profiles

| ID | Tenant | Display name | Email | Phone | Region |
| --- | --- | --- | --- | --- | --- |
| **C001** | A | Nguyễn Văn An | an.nguyen@example.com | 0901 123 456 | HCM |
| **C002** | A | Nguyen Van An | AN.NGUYEN@EXAMPLE.COM | +84 901 123 456 | HCM |
| **C003** | A | Nguyễn Văn Ân | NULL | 0901123456 | HCM |
| **C004** | A | Trần Thị Bình | binh@example.com | 090 222 3333 | HCM |
| **C005** | A | Tran Thi Binh | BINH@EXAMPLE.COM | +84 90 222 3333 | HCM |
| **C006** | A | Trần Bình | NULL | 0902223333 | HCM |
| **C007** | **B** | Nguyen Van An | AN.NGUYEN@EXAMPLE.COM | +84 901 123 456 | HCM |
| **C008** | A | Lê Hoa | hoa@example.com | 0903334444 | HN |

In the fixture:

- **C001 ↔ C002:** Same canonical email and same canonical phone; **gold label MATCH** under the assumption of independent business verification.
- **C004 ↔ C005:** Similarly, **gold label MATCH**.
- **C001/C002 ↔ C003** and **C004/C005 ↔ C006:** Share only a phone number, possibly a shared/family phone—**do not auto-link**; in the synthetic evaluation label set these may be marked `NON_MATCH` to test that the algorithm does not merge them.
- **C007** shares email/phone with C001 but belongs to a **different tenant** and must not produce cross-tenant candidates when matching scope is tenant-bounded.
- **C008** shares no blocking key with other tenant-A profiles and produces no candidate pairs in either evaluated pass.

**Gold labels in this lesson are test assumptions**, not evidence about real people. Production labels require annotation guidelines, authoritative sources, reviewer agreement, access controls, and validity periods.

### 18.2. Phone/email normalization specific to this example

```text
C001/C002/C003 normalized_phone = +84901123456
C004/C005/C006 normalized_phone = +84902223333
C007 normalized_phone = +84901123456 (TENANT-B)
C008 normalized_phone = +84903334444

C001/C002 normalized_email = an.nguyen@example.com
C004/C005 normalized_email = binh@example.com
C007 normalized_email = an.nguyen@example.com (TENANT-B)
C008 normalized_email = hoa@example.com
```

**Important limitation:** Names, emails, and phones here were normalized **and manually verified for this fixture**—they are not a SQL formula valid across all countries/providers. Phone parsing requires region/country parsing with format, extension, and invalid-number checks; email normalization requires IDN domains, case policies, and provider semantics. Never strip `+` tags or dots in local-parts universally, or rewrite every `0`-prefixed phone to `+84` without knowing the country.

### 18.3. Expected candidate pairs

With 8 profiles, comparing all pairs yields:

\[
\binom{8}{2}=28 \text{ pairs}.
\]

By tenant, A has 7 profiles and B has 1:

\[
\binom{7}{2}+\binom{1}{2}=21 \text{ permitted pairs}.
\]

Blocking by **same tenant + same normalized email OR same normalized phone** produces **6 distinct pairs**:

| Pair | Blocking reason | Initial assessment |
| --- | --- | --- |
| C001–C002 | Email + phone | Strong candidate, requires link policy |
| C001–C003 | Phone only | REVIEW / no auto-merge |
| C002–C003 | Phone only | REVIEW / no auto-merge |
| C004–C005 | Email + phone | Strong candidate, requires link policy |
| C004–C006 | Phone only | REVIEW / no auto-merge |
| C005–C006 | Phone only | REVIEW / no auto-merge |

Pair reduction:

\[
1-\frac{6}{28}\approx 78.57\%
\quad\text{(relative to all 8 profiles)};
\]
\[
1-\frac{6}{21}\approx 71.43\%
\quad\text{(relative to permitted same-tenant pairs)}.
\]

**Do not claim “100% recall in the real world” from these six pairs.** In the small gold set there are two true matches and both appear in the candidates; that is merely **2/2 = 100% candidate recall on that exact fixture label set**. A customer who changed both phone and email can still be missed by this blocking setup.

## 19. PostgreSQL: entity snapshot schema with normalized features

### 19.1. Why store normalized features while keeping raw values?

In production, multiple versions may coexist:

```text
entity_record_id + source_record_version
raw_name/email/phone reference
email_norm + normalization_rule_version
phone_norm + country/phone_parser_version
name_match_key + transliteration_version
matching_as_of / source_snapshot
classification/tenant/consent governance
```

The fixture creates one version per record without modeling a PII access layer. **This is synthetic data**; do not use it as a template for storing plaintext production PII.

### 19.2. Create the eight-record table

```sql
CREATE TABLE dq_scale_entity_records (
    record_id            TEXT PRIMARY KEY,
    tenant_id            TEXT NOT NULL,
    display_name         TEXT NOT NULL,
    email_raw            TEXT,
    phone_raw            TEXT,
    region_code          TEXT NOT NULL,
    email_norm           TEXT,
    phone_norm           TEXT,
    name_match_key       TEXT NOT NULL,
    normalization_version TEXT NOT NULL,
    source_record_version TEXT NOT NULL
);

INSERT INTO dq_scale_entity_records (
    record_id,tenant_id,display_name,
    email_raw,phone_raw,region_code,
    email_norm,phone_norm,name_match_key,
    normalization_version,source_record_version
) VALUES
(
    'C001','TENANT-A','Nguyễn Văn An',
    'an.nguyen@example.com','0901 123 456','HCM',
    'an.nguyen@example.com','+84901123456',
    'nguyen van an','demo-norm-v1','S1'
),
(
    'C002','TENANT-A','Nguyen Van An',
    'AN.NGUYEN@EXAMPLE.COM','+84 901 123 456','HCM',
    'an.nguyen@example.com','+84901123456',
    'nguyen van an','demo-norm-v1','S1'
),
(
    'C003','TENANT-A','Nguyễn Văn Ân',
    NULL,'0901123456','HCM',
    NULL,'+84901123456',
    'nguyen van an','demo-norm-v1','S1'
),
(
    'C004','TENANT-A','Trần Thị Bình',
    'binh@example.com','090 222 3333','HCM',
    'binh@example.com','+84902223333',
    'tran thi binh','demo-norm-v1','S1'
),
(
    'C005','TENANT-A','Tran Thi Binh',
    'BINH@EXAMPLE.COM','+84 90 222 3333','HCM',
    'binh@example.com','+84902223333',
    'tran thi binh','demo-norm-v1','S1'
),
(
    'C006','TENANT-A','Trần Bình',
    NULL,'0902223333','HCM',
    NULL,'+84902223333',
    'tran binh','demo-norm-v1','S1'
),
(
    'C007','TENANT-B','Nguyen Van An',
    'AN.NGUYEN@EXAMPLE.COM','+84 901 123 456','HCM',
    'an.nguyen@example.com','+84901123456',
    'nguyen van an','demo-norm-v1','S1'
),
(
    'C008','TENANT-A','Lê Hoa',
    'hoa@example.com','0903334444','HN',
    'hoa@example.com','+84903334444',
    'le hoa','demo-norm-v1','S1'
);
```

**No automatic SQL normalizer is applied here** because phone/email semantics vary by locale and provider. Notice how C003 shares `name_match_key` with C001 after diacritic stripping, illustrating a **canonical feature collision** rather than proof of the same person.

### 19.3. Indexes by tenant + blocking feature

```sql
CREATE INDEX dq_scale_entity_email_block_idx
ON dq_scale_entity_records (
    tenant_id,email_norm,record_id
)
WHERE email_norm IS NOT NULL;

CREATE INDEX dq_scale_entity_phone_block_idx
ON dq_scale_entity_records (
    tenant_id,phone_norm,record_id
)
WHERE phone_norm IS NOT NULL;
```

Do not index on `email domain` alone and self-join millions of `gmail.com` users in one block. Feature indexes help pair lookup when selective, though lookup strategy, statistics, storage, and ingestion update overhead must still be evaluated.

## 20. PostgreSQL: multi-pass blocking and candidate-pair deduplication

### 20.1. Build non-null, tenant-scoped blocking keys

```sql
CREATE VIEW dq_scale_entity_block_keys AS
SELECT
    tenant_id,record_id,
    'EMAIL'::text AS block_kind,
    email_norm AS block_value
FROM dq_scale_entity_records
WHERE email_norm IS NOT NULL
  AND email_norm<>''
UNION ALL
SELECT
    tenant_id,record_id,
    'PHONE'::text AS block_kind,
    phone_norm AS block_value
FROM dq_scale_entity_records
WHERE phone_norm IS NOT NULL
  AND phone_norm<>'';
```

In the fixture, strong pairs appear in both email and phone passes. Retain the **evidence type** while counting only **one candidate pair** during aggregation.

### 20.2. Inspect block distribution before self-joining

```sql
SELECT
    tenant_id,block_kind,block_value,
    COUNT(*) AS block_size,
    (
        COUNT(*)*(COUNT(*)-1)/2
    ) AS potential_pairs
FROM dq_scale_entity_block_keys
GROUP BY tenant_id,block_kind,block_value
HAVING COUNT(*)>1
ORDER BY potential_pairs DESC,tenant_id,block_kind;
```

**Expected:** TENANT-A's two phone blocks each have size **3**, yielding **3 pairs** each; TENANT-A's two email blocks each have size **2**, yielding **1 pair** each. Total candidate-pair **occurrences** across passes are **3+3+1+1=8**, collapsing to **6 distinct pairs** after deduplication.

In production, replace `block_value` with **protected metadata/authorized tokens** instead of exposing raw emails/phones on wide dashboards; measure max block size, P95/P99, count of oversized blocks, and pairwise cost before running the join.

### 20.3. Generate per-block pair evidence

```sql
CREATE VIEW dq_scale_candidate_evidence AS
SELECT
    a.tenant_id,
    a.record_id AS left_id,
    b.record_id AS right_id,
    a.block_kind,
    a.block_value
FROM dq_scale_entity_block_keys AS a
JOIN dq_scale_entity_block_keys AS b
  ON b.tenant_id=a.tenant_id
 AND b.block_kind=a.block_kind
 AND b.block_value=a.block_value
 AND b.record_id>a.record_id;
```

**The comparator** `b.record_id>a.record_id` enforces a unique canonical ID ordering to prevent emitting both (A,B) and (B,A) in the same pass. Stable record IDs are required; do not rely on row positions or offsets that shift after repartitioning.

### 20.4. Consolidate by pair identity

```sql
CREATE VIEW dq_scale_candidate_pairs AS
SELECT
    tenant_id,left_id,right_id,
    COUNT(*) AS blocking_pass_hits,
    ARRAY_AGG(
        block_kind ORDER BY block_kind
    ) AS block_reasons
FROM dq_scale_candidate_evidence
GROUP BY tenant_id,left_id,right_id;
```

Now verify:

```sql
SELECT
    COUNT(*) AS unique_candidate_pairs,
    SUM(blocking_pass_hits) AS total_pass_hits,
    COUNT(*) FILTER (
        WHERE blocking_pass_hits=2
    ) AS pairs_found_by_both_passes
FROM dq_scale_candidate_pairs;
```

**Expected:** `unique_candidate_pairs=6`, `total_pass_hits=8`, `pairs_found_by_both_passes=2` (C001–C002, C004–C005).

### 20.5. Inspect pair list and tenant isolation

```sql
SELECT
    tenant_id,left_id,right_id,
    blocking_pass_hits,block_reasons
FROM dq_scale_candidate_pairs
ORDER BY tenant_id,left_id,right_id;
```

Expect the six pairs listed in Section 18.3, **excluding C007**. Self-joining on `phone_norm` while forgetting tenant would let C007 create out-of-scope pairs. Where cross-tenant matching is explicitly allowed in another use case, enforce dedicated **authorization/consent/contract scope** rather than silently dropping the tenant predicate.

### 20.6. The cost of overly aggressive blocking

A record whose email and phone both changed may share no block with its older profile even when name/address carry evidence. Evaluate **candidate recall against an independent ground truth**, consider additional passes (name tokens + postcode, verified address, phonetic key, etc.), and **measure hot-block cost**. Never declare “0 candidates ⇒ definitely different people”.

## 21. Feature comparison and two-stage decisions

### 21.1. Distinguish heuristic scores from calibrated probabilities

An illustrative fixture-only scoring scheme:

```text
normalized email equal and non-null: +5
normalized phone equal and non-null: +3
region equal:                       +1
name-match-key equal:               +1
```

Maximum total is 10. **A score of 10 does not mean a 100% probability of the same person.** Without calibration and independent ground truth, do not label pairs “98.3% confidence” merely from adding heuristic weights.

### 21.2. SQL feature matrix for candidate pairs

```sql
CREATE VIEW dq_scale_scored_candidates AS
SELECT
    p.tenant_id,p.left_id,p.right_id,
    p.block_reasons,
    (
        a.email_norm IS NOT NULL
        AND a.email_norm=b.email_norm
    ) AS same_email,
    (
        a.phone_norm IS NOT NULL
        AND a.phone_norm=b.phone_norm
    ) AS same_phone,
    (a.region_code=b.region_code) AS same_region,
    (
        a.name_match_key=b.name_match_key
    ) AS same_name_key,
    (
        CASE WHEN a.email_norm IS NOT NULL
               AND a.email_norm=b.email_norm
             THEN 5 ELSE 0 END
        + CASE WHEN a.phone_norm IS NOT NULL
                AND a.phone_norm=b.phone_norm
               THEN 3 ELSE 0 END
        + CASE WHEN a.region_code=b.region_code
               THEN 1 ELSE 0 END
        + CASE WHEN a.name_match_key=b.name_match_key
               THEN 1 ELSE 0 END
    ) AS demo_score
FROM dq_scale_candidate_pairs AS p
JOIN dq_scale_entity_records AS a
  ON a.tenant_id=p.tenant_id
 AND a.record_id=p.left_id
JOIN dq_scale_entity_records AS b
  ON b.tenant_id=p.tenant_id
 AND b.record_id=p.right_id;
```

### 21.3. Conservative decision logic

```sql
SELECT
    left_id,right_id,
    same_email,same_phone,
    same_name_key,demo_score,
    CASE
        WHEN same_email AND same_phone
            THEN 'STRONG_CANDIDATE_APPROVAL_REQUIRED'
        ELSE 'MANUAL_REVIEW_NO_AUTO_MERGE'
    END AS decision
FROM dq_scale_scored_candidates
ORDER BY left_id,right_id;
```

**Expected:**

| Pair | Email same | Phone same | Name key same | Score | Recommendation |
| --- | --- | --- | --- | ---: | --- |
| C001–C002 | true | true | true | **10** | Strong candidate |
| C001–C003 | false | true | true | 5 | Review |
| C002–C003 | false | true | true | 5 | Review |
| C004–C005 | true | true | true | **10** | Strong candidate |
| C004–C006 | false | true | false | 4 | Review |
| C005–C006 | false | true | false | 4 | Review |

Phone-only pairs **must not auto-link**, even when some share the same name key after diacritic stripping. Even **strong candidates** cannot be labeled “merged” before checking policies on shared emails/phones, authority, reviewers, or stable IDs. In the fixture, once the two strong pairs are independently verified against gold labels, they can be marked `LINK_VERIFIED` per the illustrative workflow.

### 21.4. Why exact email/phone matches are still sometimes insufficient

Emails may be shared by support teams, phone numbers may be recycled across subscribers, and family contact numbers may be entered on multiple profiles. In banking, healthcare, or sensitive master data, **strong matching evidence does not automatically replace authoritative identifier verification**. Understand the **entity type and cost of a false merge**, not just the score threshold.

## 22. Entity graph: similar edges are not necessarily transitive

### 22.1. The transitive closure trap

Suppose:

```text
A ~ B: same verified email/phone
B ~ C: same phone (review only)

Do not infer:
  A == C
```

A union-find algorithm connecting all edges above a low score threshold can cause **indirect false merges**: a single shared phone number chains multiple households or businesses into one cluster.

### 22.2. Two data layers that should stay separate

| Layer | Contents | Publishable as official identity? |
| --- | --- | --- |
| Candidate graph | Pairs + features + score + evidence | **No** |
| Verified link graph | Policy/reviewer-approved pairs, versioned decisions | Only per business/authority rules |
| Cluster proposal | Connected components / suggested sets | Never automatically becomes master ID |
| Approved entity cluster | Stable ID, conflict checks, temporal validity | Yes, if governed properly |

Where false-merge risk is high, a cluster requires **pairwise consistency** or hard constraints (different authoritative national IDs, different tenants, incompatible age/birth dates, etc.), plus stored **negative/`cannot-link` links**. Never treat union-find alone as proof of shared real-world identity.

### 22.3. Cluster versioning and unlinking

When an edge is found to have been approved wrongly, the system may need to **split the cluster**. Retain:

```text
source record IDs/versions
candidate edge IDs and block provenance
feature/normalization/model versions
reviewer/decision time and rationale
must-link / cannot-link policies
cluster_version and supersedes reference
consumer lineage and invalidation status
```

Overwriting `master_id` on each record without history makes it nearly impossible to recover reports or decisions affected by a false merge.

## 23. Measuring blocking recall, candidate precision, and auto-link precision

### 23.1. Ground truth must be independent of the algorithm

An evaluation system must separate:

```text
candidate generated?        -> blocking stage
pair similarity features?   -> comparison stage
algorithm recommendation?   -> decision stage
human/authoritative label?  -> independent ground truth
final approved link?        -> governed production action
```

If gold labels are constructed by **taking high-scoring pairs themselves** as `MATCH` and then evaluating the model against them, precision/recall suffer from **circular evaluation**. In this fixture, we independently stipulate that **only C001–C002 and C004–C005 belong to the same entity**, while all other **same-tenant pairs** are `NON_MATCH`; this is a **synthetic label set** for testing the algorithm, not evidence about real people.

### 23.2. Create gold labels for all 21 permitted pairs

```sql
CREATE TABLE dq_scale_gold_pairs (
    tenant_id    TEXT NOT NULL,
    left_id      TEXT NOT NULL,
    right_id     TEXT NOT NULL,
    gold_label   TEXT NOT NULL
        CHECK (gold_label IN ('MATCH','NON_MATCH')),
    label_ref    TEXT NOT NULL,
    PRIMARY KEY (tenant_id,left_id,right_id),
    CHECK (left_id<right_id)
);

-- Predefined labels created by the synthetic fixture
-- designer, not derived from candidates/scores.
INSERT INTO dq_scale_gold_pairs (
    tenant_id,left_id,right_id,gold_label,label_ref
)
SELECT
    a.tenant_id,a.record_id,b.record_id,
    CASE
        WHEN (
            a.record_id='C001'
            AND b.record_id='C002'
        ) OR (
            a.record_id='C004'
            AND b.record_id='C005'
        ) THEN 'MATCH'
        ELSE 'NON_MATCH'
    END,
    'synthetic:gold-v1/' ||
        a.record_id || '-' || b.record_id
FROM dq_scale_entity_records AS a
JOIN dq_scale_entity_records AS b
  ON b.tenant_id=a.tenant_id
 AND b.record_id>a.record_id;
```

**Expected:** 21 labeled same-tenant pairs, **2 MATCH** and **19 NON_MATCH**. No cross-tenant pairs appear in the oracle because that is the fixture's **scope rule**. In production, gold labels may require blinded review, conflict adjudication, a sampling frame, inter-rater agreement, and temporal validity.

### 23.3. Candidate-generation metrics

```sql
WITH totals AS (
    SELECT
        COUNT(*) AS allowed_pairs,
        COUNT(*) FILTER (
            WHERE gold_label='MATCH'
        ) AS true_matches
    FROM dq_scale_gold_pairs
),
candidate_labels AS (
    SELECT
        COUNT(*) AS candidates,
        COUNT(*) FILTER (
            WHERE g.gold_label='MATCH'
        ) AS true_matches_captured
    FROM dq_scale_candidate_pairs AS p
    JOIN dq_scale_gold_pairs AS g
      ON g.tenant_id=p.tenant_id
     AND g.left_id=p.left_id
     AND g.right_id=p.right_id
)
SELECT
    t.allowed_pairs,c.candidates,
    t.true_matches,c.true_matches_captured,
    ROUND(
        100.0*c.true_matches_captured
        / NULLIF(t.true_matches,0),2
    ) AS candidate_recall_pct,
    ROUND(
        100.0*c.true_matches_captured
        / NULLIF(c.candidates,0),2
    ) AS candidate_precision_pct,
    ROUND(
        100.0*(t.allowed_pairs-c.candidates)
        / NULLIF(t.allowed_pairs,0),2
    ) AS pair_reduction_pct
FROM totals AS t CROSS JOIN candidate_labels AS c;
```

**Expected:** `allowed_pairs=21`, `candidates=6`, `true_matches=2`, `captured=2`, **candidate recall=100%**, **candidate precision≈33.33%**, **pair reduction≈71.43%**—**solely within the gold-labeled 8-profile fixture**.

**Do not confuse candidate precision with auto-link accuracy.** Candidate precision of 33.33% simply reports how many **pairs forwarded for evaluation** are positive by label; a good pipeline intentionally generates more candidates than true matches to preserve recall, then filters via scoring and review.

### 23.4. Auto-link proposal precision prior to approval

```sql
WITH proposed AS (
    SELECT
        s.tenant_id,s.left_id,s.right_id
    FROM dq_scale_scored_candidates AS s
    WHERE s.same_email AND s.same_phone
)
SELECT
    COUNT(*) AS strong_proposals,
    COUNT(*) FILTER (
        WHERE g.gold_label='MATCH'
    ) AS gold_true_proposals,
    COUNT(*) FILTER (
        WHERE g.gold_label='NON_MATCH'
    ) AS gold_false_proposals
FROM proposed AS p
JOIN dq_scale_gold_pairs AS g
  ON g.tenant_id=p.tenant_id
 AND g.left_id=p.left_id
 AND g.right_id=p.right_id;
```

**Expected:** 2 strong proposals, **2 true**, **0 false** on the fixture. This is not yet “verified auto-merge” in production; proper link policies, consent/authority, review, or assurance gates are required. With only two examples, you cannot extrapolate precision ≈ 100% onto 100 million real records.

### 23.5. What if every same-phone pair were auto-linked?

In the fixture, **6 pairs** share the same phone, yet **only two are `MATCH` per the gold labels**. An auto-link rule on `same_phone=true` yields **4 false positives** and `2/6 ≈ 33.33%` precision, even though candidate recall remains 100%. **False merges** usually carry far higher cost than an extra review task.

### 23.6. Recall must also measure ungenerated pairs

Reviewing only **generated pairs** and measuring recall inside that subset blinds you to false negatives outside the candidate set. You need:

- A gold sample drawn from the **full population** or pairs collected under a controlled sampling design.
- Known-positive pairs missed due to changed email/phone.
- Hard negatives: shared phone/email, similar names, households, reused contact info.
- Tenant/locale/source strata and temporal drift checks.
- Recall bounds/uncertainty grounded in verified labels.

Without sufficient gold coverage, report **candidate recall unknown outside reviewed frame** rather than claiming 100% simply because pairs inside blocks look reasonable.

## 24. Bounding pair counts and multi-stage optimization

### 24.1. Pre-computing the block-size budget

```sql
WITH blocks AS (
    SELECT
        tenant_id,block_kind,block_value,
        COUNT(*)::numeric AS n
    FROM dq_scale_entity_block_keys
    GROUP BY tenant_id,block_kind,block_value
)
SELECT
    tenant_id,block_kind,
    COUNT(*) AS block_n,
    MAX(n) AS max_block_size,
    SUM(n*(n-1)/2) AS pair_occurrences_before_dedup
FROM blocks
GROUP BY tenant_id,block_kind
ORDER BY tenant_id,block_kind;
```

This measures pair work **per pass before deduplication**. When the same pair appears in two passes, `SUM` counts it twice, whereas distinct candidates after union are fewer; this summary forecasts work and shuffle volume.

### 24.2. When a block is too hot

Never simply run:

```sql
-- ANTI-PATTERN if coverage/review tracking is omitted:
WHERE block_size<=1000;
```

and declare all dropped pairs **`NO_MATCH`**. For blocks exceeding budget:

1. Record `BLOCK_OVER_BUDGET` along with item counts and potential pair counts.
2. Check whether the key is **NULL/placeholder/generic shared value**; if so, exclude that key from blocking per contract.
3. Add reliable refinement criteria: region + phonetic name + verified age band, without using protected/sensitive attributes contrary to policy.
4. Add independent passes to preserve recall for groups omitted from large blocks.
5. Consider ANN/LSH/vector retrieval when appropriate, with measured recall, tenant isolation, index versioning, and exact candidate verification.
6. Route hard blocks to sampling/manual review with status **`UNASSESSED`**, never auto-negative.

### 24.3. Commonly used techniques and verification requirements

| Technique | Benefit | Risk requiring testing |
| --- | --- | --- |
| Exact block by normalized email | Precise candidate reduction | Shared/reused email; changed email missed |
| Phone block | Captures formatting differences | Family/business shared phone; hot NULLs |
| Multiple blocking passes | Increases candidate recall | Duplicate pair work, hot blocks |
| Sorted neighborhood | Compares records close on sort key | No recall guarantee outside window |
| MinHash/LSH | Candidate retrieval for tokens/sets | Approximate misses/collisions |
| ANN embedding retrieval | Near-semantic name/address retrieval | Drift, fairness, privacy, uncalibrated similarity |
| Exact verified identifiers | Strong match/no-match constraints | Authority/version/reassignment/errors |
| Incremental index | Avoids full recomputation | Stale index, deletes/retractions, watermarks |
| Human review | Blocks hard auto false merges | Throughput, bias, and disagreement |

No technique exempts you from **verifying scope, gold labels, rollback/unlinking, and evidence trace**.

### 24.4. Comparing cost across the pipeline

Total cost can be decomposed as:

\[
T_{\text{pipeline}}=
T_{\text{ingest/canonicalize}}
+T_{\text{index/block}}
+T_{\text{candidate pairs}}
+T_{\text{compare}}
+T_{\text{review}}
+T_{\text{publish}}.
\]

A method that lowers $T_{\text{compare}}$ while dumping a million junk candidates into $T_{\text{review}}$ is **not end-to-end optimal**. Measure **total cost per verified match**, human workload, and error harm—not just CPU seconds.

## 25. Sensitive data governance during matching

### 25.1. Hashing emails/phones does not automatically anonymize data

Emails and phone numbers have low entropy/predictable value spaces; unsalted hashes are vulnerable to dictionary attacks. Even with keyed HMAC/tokenization, matching tokens across datasets **still enable linkage**, making them identifiable in context. Require:

- Data classification and an established lawful purpose for matching.
- Tenant isolation/consent/scope enforcement before candidate generation.
- HMAC/keyed tokenization with proper key management when appropriate.
- Avoiding sharing raw values or block keys with workers that do not need them.
- Defined retention windows for raw/normalized features, candidate pairs, and review evidence.
- Auditing exports, manual reviews, and merges/unlinks.

**Do not** use one organization-wide hash to link across tenants when policy forbids it, even if the hash hides plaintext directly.

### 25.2. Blocking keys can leak PII in logs

Do not log:

```text
block_value=an.nguyen@example.com
block_value=+84901123456
candidate_pair=C001,C002 with raw identity data
```

in general monitoring channels. Instead log aggregates:

```text
block_kind=EMAIL
tenant_scope=authorized_aggregate
block_size_bucket=2-5
candidate_pair_n=...
elapsed_seconds=...
normalization_version=demo-norm-v1
```

Record-level evidence belongs in a restricted store with TTL/ACL and deletion policies; even internal IDs can link back to individuals via registries.

### 25.3. False-merge risk and rollback mechanisms

A false positive can:

- Merge the histories of two distinct customers into one account.
- Send reports or notifications to the wrong person.
- Mix customer eligibility, balances, or fraud flags.
- Distort distinct-customer KPIs.
- Make cluster splitting hard once downstream products materialize.

Policy should require **two-person review** for high-impact changes where appropriate, negative/`cannot-link` constraints, a versioned entity graph, a downstream invalidation plan, and auditing. **Entity matching** accuracy belongs to **accuracy/consistency/uniqueness**, not merely a “percentage similarity calculation”.

## 26. Verifying optimizations with benchmarks and rollout plans

### 26.1. A meaningful benchmark holds data and contract constant

Pin:

```text
input snapshot and expected manifest
tenant/namespace/version distribution
canonicalization and matching rules
hardware, storage and network budget
DB/Java/runtime/library versions
indexes, partitions, cache warm/cold
concurrent ingestion and query load
query parameters and evaluation cutoff
gold labels and required quality gates
```

Compare:

- Baseline **exact** (e.g., full group audit).
- Candidate optimized approach (index/incremental/blocking).
- Row-level/finding-level result equality within the exact scope.
- Pair-generation recall on labels, false positives, review volume.
- Wall-clock, CPU, I/O, temp spill, peak memory, network bytes.
- Repeated runs, P50/P95/P99, variance, and warm/cold behavior.

Measuring a single query on a 15-row fixture table **cannot project throughput at 100 million rows**.

### 26.2. Same latency can hide different coverage

One pipeline taking 1 minute may verify 100% of the snapshot; another taking 30 seconds may skip 10% of cold partitions. Record:

```text
evaluation_scope_start/end
expected_partitions
observed/verified partitions
number of records/keys assessed
number failed/unassessed/skipped
exact vs sampled or estimated
as_of / watermark
timeliness SLO and freshness
```

**Shorter runtime does not mean better quality** unless datasets and rules evaluated are equivalent.

### 26.3. Canaries and dual-runs

When changing from full group scan to incremental state or changing blocking:

1. Pin the source snapshot and canonicalization version.
2. Run old and new paths in parallel over **a labeled/expected window**.
3. Diff exact duplicate key sets/counts, conflict cases, and missing partitions.
4. Diff candidate pairs/approved links; measure recall loss and new false-merge risks.
5. Define approved threshold and rollback criteria.
6. Roll out scope gradually while monitoring skew, latency, and coverage.
7. Record versioned findings and decision audits—never overwrite history.

### 26.4. Never report vague gains

Example of a proper benchmark report:

```text
Input: 10M versioned records, snapshot S-v3
Baseline: full exact grouping, 100% partitions assessed
Optimized: incremental + global key state
Correctness: exact duplicate/conflict key sets equal
Performance: measured P95 wall time and resource usage
Constraints: replay horizon 90d, no unassessed partitions
Known gaps: NONE within benchmark scope
```

Replace every `measured` placeholder with **real measurements from a grounded benchmark**; never fabricate P95, core counts, or speedups in illustrative examples. If key state expired before the replay horizon, do not declare equal correctness even if latency targets pass.

## 27. Java 17+: bounded uniqueness checks and candidate-pair generation

The following example uses pure **JDK 17** with no DB drivers or external libraries. It constructs the **15 emissions** from Fixture A and **8 entity records** from Fixture B, then:

1. Counts **invalid keys, duplicate groups, extra rows, value conflicts, and canonical spelling variants**.
2. Compares canonical logical keys against the **independent manifest**.
3. Builds **same-tenant, non-null** email/phone blocking keys.
4. Generates each pair once ordered by `left_id<right_id`, merging evidence across passes.
5. Evaluates exact fixture features and classifies `STRONG_CANDIDATE` vs `REVIEW`.
6. Evaluates against the **predeclared synthetic gold positives**.
7. Throws an assertion error if results deviate from expected values.

**None of this code merges users, deletes records, or sends data externally.** The demo holds groups in memory because the dataset is tiny; real streaming scale requires external sort/state stores and bounded candidate budgets as described in Section 28.

### 27.1. Complete Java code

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class LargeScaleUniquenessMatchingDemo {
    record Emission(
        int rowId,
        String tenant,
        String rawOrderId,
        String version,
        long amountCents
    ) {}

    record OrderKey(
        String tenant,
        String orderId,
        String version
    ) {}

    record UniquenessSummary(
        int receivedRows,
        int eligibleRows,
        int invalidKeyRows,
        int distinctKeys,
        int duplicateGroups,
        int extraRows,
        int conflictingAmountGroups,
        int rawSpellingVariantGroups,
        boolean expectedKeysMatch
    ) {}

    record Entity(
        String id,
        String tenant,
        String emailNorm,
        String phoneNorm,
        String nameMatchKey,
        String region
    ) {}

    record BlockKey(
        String tenant,
        String kind,
        String value
    ) {}

    record PairKey(
        String tenant,
        String leftId,
        String rightId
    ) {
        PairKey {
            if (leftId.compareTo(rightId)>=0) {
                throw new IllegalArgumentException(
                    "Canonical pair requires left < right"
                );
            }
        }
    }

    record PairFeatures(
        boolean sameEmail,
        boolean samePhone,
        boolean sameRegion,
        boolean sameName,
        int score
    ) {
        boolean strongCandidate() {
            return sameEmail && samePhone;
        }
    }

    record MatchingSummary(
        long allGlobalPairs,
        long allowedSameTenantPairs,
        int blockingPassHits,
        int distinctCandidatePairs,
        int truePositiveGoldPairs,
        int capturedTruePositivePairs,
        int strongCandidatePairs,
        int strongCandidateTruePositives,
        int reviewPairs
    ) {}

    static String trimSpaces(String raw) {
        if (raw==null) {
            return null;
        }
        // Align with PostgreSQL BTRIM(raw_order_id)
        // for this fixture: remove ASCII SPACE U+0020
        // only; keep other characters unchanged.
        int start=0;
        int end=raw.length();
        while (start<end && raw.charAt(start)==' ') {
            start++;
        }
        while (end>start && raw.charAt(end-1)==' ') {
            end--;
        }
        return start==end
            ? null : raw.substring(start,end);
    }

    static List<Emission> rawFixture() {
        return List.of(
            new Emission(1,"TENANT-A","O-100","V1",10000),
            new Emission(2,"TENANT-A","O-100","V1",10000),
            new Emission(3,"TENANT-A","O-101","V1",20000),
            new Emission(4,"TENANT-A","O-102","V1",15000),
            new Emission(5,"TENANT-B","O-100","V1",9000),
            new Emission(6,"TENANT-A","O-103","V1",7000),
            new Emission(7,"TENANT-A","O-104","V1",8000),
            new Emission(8,"TENANT-A","O-104","V1",8200),
            new Emission(9,"TENANT-A","O-105","V1",6000),
            new Emission(10,"TENANT-A","O-105","V2",6500),
            new Emission(11,"TENANT-A","O-106","V1",4000),
            new Emission(12,"TENANT-A","O-107","V1",5000),
            new Emission(13,"TENANT-A"," O-107 ","V1",5000),
            new Emission(14,"TENANT-A","O-108","V1",3000),
            new Emission(15,"TENANT-A",null,"V1",1234)
        );
    }

    static Set<OrderKey> expectedManifest() {
        // Independent synthetic manifest. Never derive
        // expected keys from incoming emissions!
        return Set.of(
            new OrderKey("TENANT-A","O-100","V1"),
            new OrderKey("TENANT-A","O-101","V1"),
            new OrderKey("TENANT-A","O-102","V1"),
            new OrderKey("TENANT-B","O-100","V1"),
            new OrderKey("TENANT-A","O-103","V1"),
            new OrderKey("TENANT-A","O-104","V1"),
            new OrderKey("TENANT-A","O-105","V1"),
            new OrderKey("TENANT-A","O-105","V2"),
            new OrderKey("TENANT-A","O-106","V1"),
            new OrderKey("TENANT-A","O-107","V1"),
            new OrderKey("TENANT-A","O-108","V1")
        );
    }

    static UniquenessSummary audit(
        List<Emission> rows,
        Set<OrderKey> expected,
        boolean canonical
    ) {
        Map<OrderKey,List<Emission>> groups =
            new LinkedHashMap<>();
        int invalid=0;

        for (Emission row : rows) {
            String normalized=trimSpaces(row.rawOrderId());
            if (normalized==null) {
                invalid++;
                continue;
            }
            String keyText = canonical
                ? normalized : row.rawOrderId();
            OrderKey key = new OrderKey(
                row.tenant(),keyText,row.version()
            );
            groups.computeIfAbsent(
                key,k -> new ArrayList<>()
            ).add(row);
        }

        int duplicateGroups=0;
        int extraRows=0;
        int amountConflicts=0;
        int spellingVariants=0;
        for (List<Emission> group : groups.values()) {
            if (group.size()>1) {
                duplicateGroups++;
                extraRows += group.size()-1;
                Set<Long> amounts = new HashSet<>();
                Set<String> spellings = new HashSet<>();
                for (Emission row : group) {
                    amounts.add(row.amountCents());
                    spellings.add(row.rawOrderId());
                }
                if (amounts.size()>1) amountConflicts++;
                if (spellings.size()>1) spellingVariants++;
            }
        }

        Set<OrderKey> actual=groups.keySet();
        boolean allExpected = canonical
            && actual.equals(expected);
        return new UniquenessSummary(
            rows.size(),rows.size()-invalid,
            invalid,groups.size(),duplicateGroups,
            extraRows,amountConflicts,
            spellingVariants,allExpected
        );
    }

    static List<Entity> entityFixture() {
        // Normalized features are approved synthetic
        // fixtures, NOT universal phone/email parsers.
        return List.of(
            new Entity(
                "C001","TENANT-A",
                "an.nguyen@example.com","+84901123456",
                "nguyen van an","HCM"
            ),
            new Entity(
                "C002","TENANT-A",
                "an.nguyen@example.com","+84901123456",
                "nguyen van an","HCM"
            ),
            new Entity(
                "C003","TENANT-A",
                null,"+84901123456",
                "nguyen van an","HCM"
            ),
            new Entity(
                "C004","TENANT-A",
                "binh@example.com","+84902223333",
                "tran thi binh","HCM"
            ),
            new Entity(
                "C005","TENANT-A",
                "binh@example.com","+84902223333",
                "tran thi binh","HCM"
            ),
            new Entity(
                "C006","TENANT-A",
                null,"+84902223333",
                "tran binh","HCM"
            ),
            new Entity(
                "C007","TENANT-B",
                "an.nguyen@example.com","+84901123456",
                "nguyen van an","HCM"
            ),
            new Entity(
                "C008","TENANT-A",
                "hoa@example.com","+84903334444",
                "le hoa","HN"
            )
        );
    }

    static PairKey pair(Entity a,Entity b) {
        if (!a.tenant().equals(b.tenant())
                || a.id().equals(b.id())) {
            throw new IllegalArgumentException(
                "Pair must be distinct and same-tenant"
            );
        }
        return a.id().compareTo(b.id())<0
            ? new PairKey(a.tenant(),a.id(),b.id())
            : new PairKey(a.tenant(),b.id(),a.id());
    }

    static Map<PairKey,Set<String>> candidates(
        List<Entity> entities,
        long maxPairsPerBlock
    ) {
        Map<BlockKey,List<Entity>> blocks =
            new HashMap<>();
        for (Entity e : entities) {
            if (e.emailNorm()!=null
                    && !e.emailNorm().isBlank()) {
                blocks.computeIfAbsent(
                    new BlockKey(
                        e.tenant(),"EMAIL",e.emailNorm()
                    ),k -> new ArrayList<>()
                ).add(e);
            }
            if (e.phoneNorm()!=null
                    && !e.phoneNorm().isBlank()) {
                blocks.computeIfAbsent(
                    new BlockKey(
                        e.tenant(),"PHONE",e.phoneNorm()
                    ),k -> new ArrayList<>()
                ).add(e);
            }
        }

        Map<PairKey,Set<String>> result =
            new LinkedHashMap<>();
        for (var entry : blocks.entrySet()) {
            List<Entity> group=entry.getValue();
            long n=group.size();
            long pairs=n*(n-1)/2;
            if (pairs>maxPairsPerBlock) {
                // Do not silently drop. Production
                // must record UNASSESSED_HOT_BLOCK and
                // schedule alternative candidate passes.
                throw new IllegalStateException(
                    "BLOCK_OVER_BUDGET: "
                    + entry.getKey().kind()
                );
            }
            for (int i=0;i<group.size();i++) {
                for (int j=i+1;j<group.size();j++) {
                    PairKey key=pair(
                        group.get(i),group.get(j)
                    );
                    result.computeIfAbsent(
                        key,k -> new LinkedHashSet<>()
                    ).add(entry.getKey().kind());
                }
            }
        }
        return result;
    }

    static PairFeatures features(Entity a,Entity b) {
        boolean sameEmail = a.emailNorm()!=null
            && a.emailNorm().equals(b.emailNorm());
        boolean samePhone = a.phoneNorm()!=null
            && a.phoneNorm().equals(b.phoneNorm());
        boolean sameRegion = a.region().equals(b.region());
        boolean sameName = a.nameMatchKey()
            .equals(b.nameMatchKey());
        int score = (sameEmail?5:0)
            + (samePhone?3:0)
            + (sameRegion?1:0)
            + (sameName?1:0);
        return new PairFeatures(
            sameEmail,samePhone,
            sameRegion,sameName,score
        );
    }

    static long choose2(long n) {
        return n*(n-1)/2;
    }

    static MatchingSummary evaluateMatching(
        List<Entity> entities,
        Map<PairKey,Set<String>> candidates,
        Set<PairKey> positiveGold
    ) {
        Map<String,Long> tenantSizes = new HashMap<>();
        Map<String,Entity> byId = new HashMap<>();
        for (Entity e : entities) {
            tenantSizes.merge(
                e.tenant(),1L,Long::sum
            );
            if (byId.putIfAbsent(e.id(),e)!=null) {
                throw new IllegalArgumentException(
                    "Duplicate record ID"
                );
            }
        }

        long allowedPairs=0;
        for (long n : tenantSizes.values()) {
            allowedPairs += choose2(n);
        }

        int passHits=0,capturedPos=0;
        int strong=0,strongTrue=0,review=0;
        for (var entry : candidates.entrySet()) {
            PairKey key=entry.getKey();
            passHits+=entry.getValue().size();
            if (positiveGold.contains(key)) capturedPos++;
            Entity a=byId.get(key.leftId());
            Entity b=byId.get(key.rightId());
            PairFeatures f=features(a,b);
            if (f.strongCandidate()) {
                strong++;
                if (positiveGold.contains(key)) strongTrue++;
            } else {
                review++;
            }
            System.out.printf(
                "%s-%s score=%d reasons=%s "
                    + "decision=%s%n",
                key.leftId(),key.rightId(),
                f.score(),entry.getValue(),
                f.strongCandidate()
                    ? "STRONG_CANDIDATE"
                    : "REVIEW"
            );
        }
        return new MatchingSummary(
            choose2(entities.size()),allowedPairs,
            passHits,candidates.size(),
            positiveGold.size(),capturedPos,
            strong,strongTrue,review
        );
    }

    static Set<PairKey> goldPositives() {
        // Independent synthetic labels for this fixture.
        return Set.of(
            new PairKey("TENANT-A","C001","C002"),
            new PairKey("TENANT-A","C004","C005")
        );
    }

    static void expect(
        String label,long observed,long expected
    ) {
        if (observed!=expected) {
            throw new AssertionError(
                label + ": expected=" + expected
                    + " observed=" + observed
            );
        }
    }

    static void expectTrue(
        String label,boolean actual
    ) {
        if (!actual) {
            throw new AssertionError(label);
        }
    }

    public static void main(String[] args) {
        List<Emission> rows=rawFixture();
        Set<OrderKey> expected=expectedManifest();

        UniquenessSummary raw=audit(rows,expected,false);
        UniquenessSummary normalized=
            audit(rows,expected,true);

        expect("received",raw.receivedRows(),15);
        expect("eligible",raw.eligibleRows(),14);
        expect("invalid",raw.invalidKeyRows(),1);
        expect("raw exact distinct",raw.distinctKeys(),12);
        expect("raw duplicate groups",raw.duplicateGroups(),2);
        expect("raw extra rows",raw.extraRows(),2);
        expect("canonical distinct",normalized.distinctKeys(),11);
        expect(
            "canonical duplicates",normalized.duplicateGroups(),3
        );
        expect("canonical extra",normalized.extraRows(),3);
        expect(
            "amount conflicts",
            normalized.conflictingAmountGroups(),1
        );
        expect(
            "raw spelling variants",
            normalized.rawSpellingVariantGroups(),1
        );
        expectTrue(
            "manifest coverage",normalized.expectedKeysMatch()
        );
        System.out.println(
            "exact: eligible=14 distinct=12 "
                + "duplicates=2 extra=2 invalid=1"
        );
        System.out.println(
            "canonical: eligible=14 distinct=11 "
                + "duplicates=3 extra=3 conflicts=1 "
                + "spelling_variants=1 manifest_match=true"
        );

        List<Entity> entityRecords=entityFixture();
        Map<PairKey,Set<String>> pairs =
            candidates(entityRecords,1000);
        MatchingSummary summary=evaluateMatching(
            entityRecords,pairs,goldPositives()
        );

        expect("global pairs",summary.allGlobalPairs(),28);
        expect(
            "same-tenant possible",
            summary.allowedSameTenantPairs(),21
        );
        expect(
            "blocking hits",summary.blockingPassHits(),8
        );
        expect(
            "unique candidate pairs",
            summary.distinctCandidatePairs(),6
        );
        expect(
            "gold positives",summary.truePositiveGoldPairs(),2
        );
        expect(
            "captured positives",
            summary.capturedTruePositivePairs(),2
        );
        expect(
            "strong pairs",summary.strongCandidatePairs(),2
        );
        expect(
            "strong true",
            summary.strongCandidateTruePositives(),2
        );
        expect("review pairs",summary.reviewPairs(),4);

        System.out.println(
            "matching: global_pairs=28 allowed_pairs=21"
                + " pass_hits=8 candidates=6"
                + " gold_positives=2 captured=2"
                + " strong=2 review=4"
        );
    }
}
```

### 27.2. Expected summary output

```text
exact: eligible=14 distinct=12 duplicates=2 extra=2 invalid=1
canonical: eligible=14 distinct=11 duplicates=3 extra=3
           conflicts=1 spelling_variants=1 manifest_match=true

Candidate pairs (order of map iteration not guaranteed):
  C001-C002  score=10  STRONG_CANDIDATE
  C001-C003  score=5   REVIEW
  C002-C003  score=5   REVIEW
  C004-C005  score=10  STRONG_CANDIDATE
  C004-C006  score=4   REVIEW
  C005-C006  score=4   REVIEW

matching: global_pairs=28 allowed_pairs=21
          pass_hits=8 candidates=6
          gold_positives=2 captured=2 strong=2 review=4
```

Java `HashMap` does not guarantee print order of pairs or `Set` order of reasons; **do not compare raw output strings verbatim** to test the fixture—assert pair sets, counts, and decision fields instead.

### 27.3. Gaps between the demo and a large-scale production system

| Demo | Needed for production |
| --- | --- |
| Builds 15/8 records in memory | Stream/file ingestion, immutable source snapshots, manifests |
| Unbounded in-memory `Map<Key,List<Row>>` | External sort, bounded accumulators/state store |
| Manually normalized phone/email fixture | Approved parser/version, test corpus, invalid formats |
| Fixture gold matches | Independent labeled evaluation across population |
| Heuristic score | Calibration, per-use-case thresholds, review/approval |
| Throws on hot block | Resumable tasks/alternate blocking, coverage metrics |
| No distributed source | Partition ownership, shuffle metrics, retries |
| Does not execute output merges | Governed cluster versions, cannot-link, rollback |
| No identity-provider checks | Tenant authorization, privacy boundaries, encryption |
| No SQL driver | Transactional final sink, idempotency/lineage/audit |

**Do not conclude from a tiny example that holding all raw rows in a map scales to hundreds of millions of rows.** The next section covers bounded-memory processing.

## 28. Java 17 at scale: external sort, group streaming, and checkpoints

### 28.1. Why does `Map<Key,List<Row>>` scale poorly in memory?

In the Java demo, every item sits inside a `List<Emission>` inside a `Map`. Across tens of millions of records, memory includes object headers, hash buckets, strings, lists, GC overhead, and duplicate object references; total memory can vastly exceed raw payload bytes. Increasing heap alone does not solve skew or cross-worker state consistency.

### 28.2. Streaming sorted-groups design

A viable architecture:

1. Read records sequentially from the raw source via a bounded parser.
2. Compute canonical keys and write to **spillable sorted runs** ordered by `(tenant,canonical_key,version,source_event_id)`; store references rather than holding raw payload bytes on heap.
3. Run external merge sort or use an index scan **already sorted by key**.
4. For each key, maintain an accumulator:
   - total `count`;
   - `first observed amount` and `conflict flag`;
   - distinct raw spelling variants count (if exactness is required, use a bounded set or spillable structure);
   - bounded evidence refs/sample;
   - source version/rule id.
5. When the key changes, **flush finding/evidence** and reset the accumulator.
6. Reconcile sorted expected manifest keys against sorted actual keys via a **merge join**.
7. Checkpoint source/sort segments and finding transaction IDs so retries stay idempotent.

While scanning groups, memory depends on **a single key's accumulator**, not all rows. Still, if one key has millions of **distinct content variants**, keeping all variants in RAM overflows; use bounded samples plus an exact spillable variant audit when conclusive classification is needed.

### 28.3. Uniqueness pseudocode for ordered group processing

```java
// Illustrative streaming pattern: sorted iterator supplied
// by external sort / index; no external I/O in snippet.
OrderKey currentKey = null;
long count = 0;
Long firstAmount = null;
boolean amountConflict = false;

for (Emission row : sortedCanonicalRows) {
    OrderKey key = canonicalKeyOf(row);
    if (!key.equals(currentKey)) {
        if (currentKey != null) {
            emitGroupSummary(
                currentKey,count,amountConflict
            );
        }
        currentKey = key;
        count = 0;
        firstAmount = null;
        amountConflict = false;
    }
    count++;
    if (firstAmount == null) {
        firstAmount = row.amountCents();
    } else if (firstAmount != row.amountCents()) {
        amountConflict = true;
    }
}
if (currentKey != null) {
    emitGroupSummary(currentKey,count,amountConflict);
}
```

**This is illustrative pseudocode, not standalone compilable code** because `sortedCanonicalRows`, `canonicalKeyOf`, and `emitGroupSummary` must be supplied by the pipeline. Inputs must be **correctly and completely sorted**, with NULL keys handled separately. Missing one sorted segment/partition leaves the algorithm fast yet ineligible for PASS. Long counters require overflow protection and source completeness tracking.

### 28.4. Evidence and memory budgets

For each duplicated key, retain:

```text
tenant,logical key,source version
first_seen_at,last_seen_at
total_emission_count
distinct content variants summary
sample of evidence row IDs (bounded)
full evidence ref to spillable store
rule and normalization version
run/checkpoint/partition coverage
```

Keeping only two sample rows and saying “verified two emissions” when count is 5,000 misrepresents check scope. Retain the **exact count**, bounded samples, and references for full drill-down within retention.

### 28.5. Checkpoints should track logical progress with integrity

Do not store merely “processed 4 million rows” and assume resume is safe: store **source object/version, partition/offset, sort run digest, canonical rule version, last committed key, and outbox/finding commit status**. On retry, avoid re-emitting the same finding as multiple separate findings. Define an idempotency key such as `(evaluation_run_id,rule_id,tenant,canonical_key,version)`.

## 29. Monitoring dashboard for correctness and resources

### 29.1. Do not track only rows/sec

| Metric | Grain/unit | Meaning |
| --- | --- | --- |
| `source_rows_expected` | Manifest/snapshot rows | Authoritative source denominator |
| `source_rows_observed` | Emissions in scope | Completeness and capture check |
| `non_null_eligible_rows` | Records | Eligible for exact uniqueness |
| `invalid_key_rows` | Records | NULL/blank/bad canonical keys |
| `distinct_logical_key_n` | Canonical keys/versions | Count of checked keys |
| `duplicate_key_group_n` | Distinct logical groups | Groups with multiplicity > 1 |
| `extra_emission_rows_n` | Emission rows | Total excess rows above one row/key |
| `content_conflict_group_n` | Distinct groups | Same key with differing amount/source content |
| `normalization_collision_group_n` | Distinct groups | Multiple raw forms yielding same canonical key |
| `source_identity_missing_n` | Expected key set | Expected source keys not seen |
| `source_identity_unexpected_n` | Actual key set | Keys outside manifest |
| `evaluation_coverage_pct` | Expected partitions/files/rules | Share of scope conclusively verified |
| `candidate_pair_n` | Unique pairs per stage | Matching workload after dedup |
| `blocking_pass_hit_n` | Pair occurrences | Can exceed `candidate_pair_n` |
| `max_block_size` | Records per block | Skew/hot-bucket indicator |
| `pair_reduction_pct` | Comparison population | Note global vs same-tenant denominator |
| `candidate_recall_pct` | Independently labeled true links | Matching coverage on gold frame |
| `auto_link_precision_pct` | Verified proposals | False-merge risk within labeled scope |
| `manual_review_backlog_n` | Candidate pairs | Human reviewer workload |
| `throughput_records_per_sec` | Rows/sec | Capacity, not quality PASS |
| `shuffle_bytes_n` | Bytes/network | Network cost |
| `sort_spill_bytes_n` | Bytes/temp | Memory/I/O pressure |
| `query_p95_seconds` | Evaluation runs | Tail latency |
| `index_state_freshness_seconds` | State snapshot | Stale incremental index |

**Never use raw emails, phones, or customer IDs as metric labels.** For small groups, even per-tenant aggregates can be sensitive; apply access controls and small-cell suppression per policy.

### 29.2. Dashboard formulas require exact denominators

Extra-row share in the fixture:

\[
\text{extra-emission share}=\frac{3}{14}\approx 21.43\%.
\]

Duplicated canonical-group share:

\[
\text{duplicate-group share}=\frac{3}{11}\approx 27.27\%.
\]

Same-tenant candidate pair reduction:

\[
\text{pair reduction}=\frac{21-6}{21}\approx 71.43\%.
\]

**None** of these numbers equals the rate of real customers falsely merged. Measuring real false-merge rates requires audited decisions and independent identity evidence.

### 29.3. Five states that must not be collapsed into 0/1

```text
PASS_EXACT_FULL_SCOPE
FAIL_EXACT_CONTRACT
UNASSESSED_SOURCE_OR_PARTITION
EVALUATION_ERROR
APPROXIMATE_ONLY_NOT_RELEASE_GRADE
```

An HLL estimate or a clean sample must never display `PASS_EXACT_FULL_SCOPE`. If the incremental state index is **stale or unknown**, never infer “0 duplicates”—fail closed on critical publish gates.

### 29.4. Higher latency does not automatically mean a worse algorithm

Investigate:

- Did total input rows or distinct keys change?
- Did hot keys or NULL/placeholder rates rise?
- Were more partitions or cross-tenant sources mixed in?
- Did canonicalization v2 increase key collisions?
- Did DB statistics, index bloat, cache, or disk throughput change?
- Did concurrent producers, retries, or sink conflicts increase?
- Are gold samples/reviewers using the same sampling frame?
- Is there a downstream manual-review queue backlog?

Looking only at query P95 without data distribution and coverage lets an optimization “succeed” simply by skipping the hardest partition.

## 30. Diagnostic runbook for performance or correctness incidents

### 30.1. When exact uniqueness scan is too slow

1. Pin **`run_id`, snapshot/version, manifest, key contract, canonical rule**, and source row count.
2. Verify **expected partitions/files** are all present without ingestion lag.
3. Run an approved plan inspection; inspect `Seq Scan/HashAggregate/Sort`, temp spill, actual rows, buffer reads, and I/O.
4. Profile key distribution: cardinality, NULL rate, max key frequency, and skew.
5. Test indexes/partition pruning/local pre-aggregation on the same snapshot so outputs remain comparable.
6. Diff exact group sets/counts against the baseline; do not inspect runtime alone.
7. Select the plan based on **end-to-end throughput, memory, concurrency, and index write cost**.
8. Save benchmark evidence and fallback/rollback criteria; promote only when correctness matches across the tested scope.

### 30.2. When candidate pairs explode

1. Query block sizes before self-joining and compute $\sum n_b(n_b-1)/2$.
2. Identify whether hot keys are NULL/placeholders, generic emails, shared phones, or overly common names.
3. Check whether normalization v1/v2 recently collapsed too many raw forms.
4. Add justified blocking passes/secondary keys and verify candidate recall on an independent gold frame.
5. If temporarily capping blocks, log **unassessed pairs/blocks** and recall impact; never auto-mark `NO_MATCH`.
6. Route low-score pairs with insufficient evidence to review/unknown—no forced merges.
7. Monitor candidate workload and reviewer SLA separately.

### 30.3. When a false entity merge is discovered

1. **Halt propagation** of the suspect cluster version per policy.
2. Preserve source record versions, candidate edges, feature/model/normalization versions, and approval history.
3. Inspect root evidence of every edge in the cluster, especially shared-phone or shared-name edges.
4. Identify impacted derived data products, master IDs, reports/permissions, and consumers.
5. Add `CANNOT_LINK` constraints where evidenced and approved; create a **cluster correction version**.
6. Rebuild/invalidate downstream outputs with confirmation—never silently overwrite history.
7. Add regression hard negatives to gold evaluation and test thresholds/cluster logic.
8. Keep status unknown when an edge remains unverified.

### 30.4. When a new record collides with the history registry

```text
Incoming key = tenant/order/version
  -> exact active/history lookup
  -> same event idempotency key?
       yes + same content: dedupe retry with evidence
       yes + conflicting content: integrity conflict
       no + approved new version: apply CDC policy
       no + same version: investigate duplicate/conflict
       state unavailable: cannot certify global uniqueness
```

Do not treat every **same-key** event as a business error: it could be a delivery retry, approved replay, or CDC update. Conversely, do not treat **every retry** as benign: same event ID with different payload signals an integrity violation.

### 30.5. When a partition was skipped

If 100 partitions are expected, only 99 are read, and those 99 have zero duplicates:

```text
Partition coverage: 99/100 (99%)
Exact uniqueness for 99 read partitions: may PASS locally
Global full-scope uniqueness: UNASSESSED / NOT VERIFIED
Required critical release gate: BLOCK or wait by policy
```

If the missing partition shares duplicate keys with the other 99, local checks still produce a false PASS. Never apply `COALESCE(missing_partitions,0)` in monitoring.

### 30.6. When an error comes from the normalizer

For example, a new rule stripping punctuation/hyphens merges `O-A1` and `OA1` into one canonical key:

- Pin raw inputs alongside old and new canonical versions.
- Diff distinct keys, collision groups, and changes in duplicate verdicts.
- Review collision cases with the business owner—never pick a winner arbitrarily.
- Hold onto the old approved key state until full-scope re-evaluation completes.
- Migrate indexes/registries and downstream lineage under a migration plan.
- Never claim quality improved simply because distinct key count dropped.

## 31. Regression testing: both performance and correctness

### 31.1. Baseline fixtures require intentional mutations

| Mutation | What a buggy optimization does | What the check must catch |
| --- | --- | --- |
| Missing expected key + extra unexpected key | Row count still matches | Two-way identity set difference |
| Duplicate 0-amount row | Total amount stays unchanged | Key multiplicity |
| Same key with conflicting amount | Arbitrary winner | Content conflict |
| Tenant-B with same order ID | False cross-tenant duplicate | Composite namespace key |
| V1/V2 with same order ID | False current-state duplicate | Versioned vs current-grain policy |
| Raw ` O-107 ` vs `O-107` | Misses canonical collision | Versioned canonical key |
| NULL key burst | Hot group and false identity | Invalid-key handling |
| Shared phone across family | False auto-merge | Independent positive evidence |
| Missing blocking pass | Candidate recall drops | Gold coverage comparison |
| Splitting hot block with random salt | Cross-shard pairs missed | Candidate pair coverage test |
| Stale index after delete/CDC | Phantom duplicates/missed matches | State freshness and retractions |
| Retry after crash | Duplicate rows/finding counts | Idempotency/commit tests |
| Partial partition scan | False global PASS | Manifest partition coverage |
| Changed score threshold | Unreviewed false merges | Hard negatives + approval gate |
| HLL estimate close to row count | False exact PASS | Exact or unassessed requirement |

### 31.2. Negative and positive controls

A test suite containing only defective data can let an engine **FAIL every run** while still passing tests. Include both:

**Positive clean controls:** one unique tenant/key/version per record; valid CDC update V2; two distinct customers sharing a phone who must **not** auto-merge; complete valid source manifest.

**Negative controls:** exact duplicate with identical amount; exact duplicate with conflicting amount; canonical collision; unauthorized cross-tenant candidates; missing source partition; stale incremental registry; hot-block overflow.

**Property-based tests:** changing arrival order does not alter exact verdicts on the same finalized snapshot; partitioning then merging does not alter distinct/duplicate groups; candidate pair sets never contain self-pairs or mirrored duplicates; zero cross-tenant candidates exist.

## 32. Matrix of 90 test cases

These tests verify **outcomes and coverage**, not just query execution time. With real data, every test case needs **source snapshot, manifest, rule/model version, expected verdict, responsible owner, and evidence ref**.

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| T01 | Fixture LOAD-1 has 15 emissions | 15 received rows, do not assume 15 distinct orders |
| T02 | Row 15 missing order ID | 1 `INVALID_KEY`, excluded from valid groups and reported separately |
| T03 | 14 emissions have valid canonical keys | `eligible=14` |
| T04 | Group by raw exact identity | 2 duplicate groups: O-100 and O-104 (A/V1) |
| T05 | Raw exact duplicate groups each have size 2 | 2 extra rows |
| T06 | B/O-100/V1 and A/O-100/V1 | Not duplicates because tenant differs |
| T07 | A/O-105/V1 and A/O-105/V2 | Not duplicates at versioned grain |
| T08 | A/O-104/V1 amounts 8k and 8.2k | Conflict group, do not pick MIN/MAX |
| T09 | A/O-100/V1 identical content marker | Idempotent retry candidate, still audit attempts |
| T10 | Raw ` O-107 ` and `O-107` | Canonical collision under trim-v1 |
| T11 | Canonical duplicate groups | 3 groups, not 2 |
| T12 | Canonical extra rows | 3 rows |
| T13 | Canonical distinct key count | 11 keys |
| T14 | Raw distinct eligible key count | 12 keys |
| T15 | Canonical extra row share | 3/14 ≈ 21.43% |
| T16 | Canonical duplicate group share | 3/11 ≈ 27.27% |
| T17 | Manifest M-1 has 11 expected keys | Independent expected-set inventory |
| T18 | Expected→actual canonical sets | 0 missing in fixture |
| T19 | Actual→expected canonical sets | 0 unexpected in fixture |
| T20 | Expected coverage complete but duplicates remain | Uniqueness FAIL, not PASS |
| T21 | Missing expected key plus unexpected replacement | Two-way anti-join FAIL despite equal counts |
| T22 | Duplicate with amount=0 | Multiplicity FAIL even though sum stays constant |
| T23 | Two valid orders with identical amounts | `SUM(DISTINCT amount)` must not be used to cure duplication |
| T24 | All raw order IDs NULL | Invalid-key surge, never create a single source entity |
| T25 | Empty/whitespace-only key | `INVALID_KEY` after canonicalization |
| T26 | Placeholder `UNKNOWN` used as blocking key | Hot-block detection, no pair explosion |
| T27 | Unicode/case normalization rule changes version | Diff collisions, do not silently migrate |
| T28 | Email contains `+tag` | Do not automatically strip tags for all providers |
| T29 | Phone lacks country/region | Do not apply arbitrary international prefix conversion |
| T30 | Final sink uniqueness index at same grain | Never write two final rows for same key |
| T31 | Same key with differing payload and `ON CONFLICT DO NOTHING` | Reject silent conflict, log finding |
| T32 | Two workers concurrently insert same key | Atomic constraint/idempotency prevents race |
| T33 | Key registry history empty while legacy data exists | Cannot certify global uniqueness |
| T34 | Incoming batch locally unique, overlaps history | Cross-batch collision detected |
| T35 | Permitted CDC V2 updates V1 | Current/versioned semantics honored |
| T36 | CDC tombstone arrives late/out of order | Apply source ordering and retractions |
| T37 | Checkpoint committed before sink write, then crash | Test detects data-loss risk |
| T38 | Sink write before checkpoint, retry | Idempotent retry prevents duplication |
| T39 | Daily partition unique while key repeats another day | Global check fails, no false PASS |
| T40 | Salted hot key split without final combine | Negative test catches missed duplicates |
| T41 | Local partial aggregate drops original emission count | Evidence/extra-row metric FAILS |
| T42 | External sort omits a segment | Coverage gate prevents exact PASS |
| T43 | Index-only scan plan assumed without measuring | Record actual plan, do not claim measured speedup |
| T44 | Index adds write overhead | Compare end-to-end workloads and storage |
| T45 | HashAggregate spills to temp | Track spill/I/O budget; not a semantic failure |
| T46 | Sample shows zero duplicates | Cannot declare exact uniqueness PASS |
| T47 | HyperLogLog distinct ≈ row count | Approximate only, not release-grade proof |
| T48 | Bloom `MAYBE_PRESENT` | Exact lookup required before duplicate verdict |
| T49 | Stale/incomplete Bloom filter | No safe global `ABSENT` conclusion |
| T50 | Hash collision for two business keys | Exact key comparison prevents false duplicate |
| T51 | Eight entity records total | 28 global possible pairs |
| T52 | Seven A + one B entities | 21 permitted same-tenant pairs |
| T53 | Email block A C001/C002 | One pair from email pass |
| T54 | Email block A C004/C005 | One pair from email pass |
| T55 | Phone block A C001/C002/C003 | Three pair hits |
| T56 | Phone block A C004/C005/C006 | Three pair hits |
| T57 | `UNION ALL` two passes | 8 candidate pass hits |
| T58 | Dedup by canonical pair identity | 6 distinct candidate pairs |
| T59 | One pair in both passes | Pair counted once, both reasons retained |
| T60 | C007 has same contacts but TENANT-B | Zero cross-tenant candidates |
| T61 | C008 has unique email+phone block | Zero candidates in fixture passes |
| T62 | Mirrored candidate pair (B,A) | Canonical ordering eliminates duplicate |
| T63 | Self-link candidate pair A,A | Never generated |
| T64 | Phone-only C001/C003 | `REVIEW`, not auto-merge |
| T65 | Phone-only C004/C006 | `REVIEW`, not auto-merge |
| T66 | Same email+phone C001/C002 | Strong candidate, still approval required |
| T67 | Same email+phone C004/C005 | Strong candidate, still approval required |
| T68 | Demo score 10 | Not a calibrated 100% identity probability |
| T69 | Demo score 5 shared phone/name feature | Not sufficient for auto-merge |
| T70 | Name stripped of accents collapses to same match key | Feature collision, not authoritative ID |
| T71 | Six candidate pairs vs 21 permitted | Pair reduction ≈ 71.43% |
| T72 | Six candidate pairs vs 28 global | Pair reduction ≈ 78.57%, different denominator |
| T73 | Synthetic gold has two true matches | Candidate recall 2/2 in this fixture |
| T74 | Two positives among six candidates | Candidate precision 2/6 ≈ 33.33% |
| T75 | Two strong proposals, both gold positive | 2/2 on small fixture, no production guarantee |
| T76 | Auto-merge all phone-only pairs | Four false positives in gold fixture |
| T77 | Gold labels only from generated candidates | Recall outside candidate set unknown |
| T78 | Email and phone both changed on same real customer | Blocking may miss; add independently evaluated pass |
| T79 | 100k records in a single block | ~4,999,950,000 pairs, hot-block warning |
| T80 | Two million NULL phones mapped to one key | ~1,999,999,000,000 possible pairs, reject |
| T81 | Hot block exceeds pair budget | `UNASSESSED`/`BLOCK_OVER_BUDGET`, not `NO_MATCH` |
| T82 | Random salt splits block into two shards | Cross-shard pairs must not be silently dropped |
| T83 | Candidate graph A~B, B~C weak | Do not infer A=C |
| T84 | False merge discovered after publication | Versioned unlink/cluster correction and downstream audit |
| T85 | Identical cross-tenant HMAC token | Zero unauthorized cross-tenant matching |
| T86 | Raw email/phone used as public metric label | Privacy/data-minimization control FAILS |
| T87 | Incremental index older than required replay horizon | History coverage unknown; critical gate BLOCKS |
| T88 | 99/100 expected partitions checked, zero duplicates | Full-scope exact PASS prohibited |
| T89 | Faster new plan skips a partition | Benchmark fails correctness/coverage equivalence |
| T90 | Candidate volume drops while gold recall drops | Optimization rejected or risk-reviewed; not “pure improvement” |

### 32.1. Four priority mutation tests

**Mutation A — total count matches but set differs:** Delete A/O-101/V1 and add A/O-999/V1. Distinct key count stays unchanged, yet **expected-minus-actual and actual-minus-expected** must detect it.

**Mutation B — conflict on the same key:** Change O-104 row 8 from 8,200 to 8,000 cents. Duplicate groups remain **3**, while amount-conflict groups drop from 1 to 0; tests must verify **both metrics separately** and never infer “no duplicates remain”.

**Mutation C — pair broken by blocking:** Change C002's email/phone to new contacts while retaining gold `MATCH` with C001. The email/phone pass misses the true pair; **candidate recall drops**, forcing a blocking strategy review.

**Mutation D — more pairs causing false merges:** Raise/broaden policy to auto-link all same-phone pairs. The fixture produces **6 auto-pairs but only 2 gold `MATCH`es**; tests must catch the 4 false positives, especially before union-find/cluster publication.

## 33. Practice Exercises

### 33.1. Part A — grain, correctness, and duplicates

1. Why can checking duplicates with `COUNT(DISTINCT order_id)` miss defects in a data product with tenants and source versions?
2. Out of Fixture A's 15 raw emissions, how many rows are eligible for exact uniqueness? Why must row 15 be recorded separately?
3. Count raw exact duplicate groups, extra rows, and distinct exact keys in Fixture A.
4. After `trim-v1` canonicalization, count duplicate groups, extra rows, distinct canonical keys, and groups with raw spelling variants.
5. Two rows of O-104/V1 have amounts 8,000 and 8,200 cents. Why is picking `MAX(amount)` as winner dangerous?
6. Are O-105/V1 and O-105/V2 duplicates? Examine **versioned table** and **current-state table** separately.
7. Compute extra emissions over eligible rows and duplicate groups over canonical distinct keys, explaining both denominators.
8. A batch has 1,000 expected keys and 1,000 output rows, yet one expected key is missing and another key is duplicated. Why can we not call overall quality PASS?

### 33.2. Part B — SQL and exact optimization

9. Write SQL to find canonical duplicate keys and row counts per group from `dq_scale_canonical_emissions`.
10. Write SQL to find duplicate groups having **two or more amount variants**.
11. Write SQL to count invalid-key records prior to canonicalization (NULL/whitespace-only).
12. Write the expected→actual anti-join on `(tenant,canonical_order_id,source_version_id)` for manifest M-1.
13. Write the actual→expected anti-join and explain what 0 returned rows proves.
14. Why should a unique index sit on the final settled table rather than dropping every duplicate during raw ingestion?
15. List pros and cons of indexing `(tenant,canonical_order_id,source_version_id)` when a workload is 90% writes and only 10% audits.
16. Suppose a table is partitioned by day, yet business keys must be unique across an entire year. Is a unique index per partition enough? Propose two safeguards.
17. In an incremental pipeline, what steps detect **within-batch duplicates** and **historical collisions**?
18. Explain why committing a checkpoint before writing the sink, or writing the sink before committing the checkpoint without idempotency, both risk corruption.

### 33.3. Part C — matching and blocking

19. Compute all pairs across 8 records and permitted pairs if restricted to same-tenant comparison.
20. List tenant-A phone-block groups with size > 1 in Fixture B and the pair count in each group.
21. How many pass hits do tenant-A's two email blocks generate? What is total pass hits from email + phone?
22. List the six deduplicated candidate pairs without crossing into TENANT-B.
23. Compute pair reduction using the all-8-records denominator and the same-tenant-pairs denominator; why do the two percentages differ?
24. Why must C001–C003 not auto-link even though they share phone and accent-stripped `name_match_key`?
25. Write SQL producing `dq_scale_candidate_pairs` from `dq_scale_candidate_evidence` without double-counting pairs seen in two blocking passes.
26. With scoring +5 email, +3 phone, +1 region, +1 name key, compute scores for C001–C002, C001–C003, and C004–C006.
27. The fixture has two gold `MATCH`es. Compute candidate recall, candidate precision, and strong-proposal precision, stating limitations of each ratio.
28. Why can candidate recall not be evaluated by labeling only pairs **already** surfaced by blocking?

### 33.4. Part D — performance, skew, and probabilities

29. Compute pairwise comparisons for 10 million profiles using all-pairs; why is this impractical?
30. A block has 100,000 records. How many pairs does it generate? Should you simply increase heap size to process it?
31. A phone block holds 2,000,000 rows with `'UNKNOWN'`. Why is this a canonicalization/blocking defect rather than merely an infrastructure issue?
32. Contrast `HashAggregate`, `Sort/GroupAggregate`, and index lookup across CPU, memory, I/O, and distribution.
33. A cluster salts the same logical key across four workers. If each worker only groups locally, can it report uniqueness PASS? What step is required?
34. A Bloom filter returns `MAYBE_PRESENT`, or HLL estimates distinct ≈ N. Can either certify a critical uniqueness PASS?
35. A benchmark scans 99/100 expected partitions and runs 30% faster than baseline. Can it claim a successful optimization?
36. If the key registry retains 7 days while source replay horizon is 90 days, what risk arises for cross-batch duplicates?

### 33.5. Part E — operations, safety, and decisions

37. Pair C001–C002 matches email and phone without verified identity source confirmation. Write an appropriate decision state and next steps.
38. A cluster contains verified A~B and weak shared-phone B~C. Can A/B/C be merged? Why or why not?
39. A team reports “95% pair reduction” after dropping all blocks above 1,000 records. What metrics/evidence are missing?
40. Propose a concise **DQ pipeline optimization report** covering correctness coverage, exact duplicate findings, candidate metrics, latency/resource metrics, owners, and unverified items.

## 34. Answers and Solution Guide

### 34.1. Part A — questions 1–8

1. `COUNT(DISTINCT order_id)` collapses **TENANT-A/O-100** and **TENANT-B/O-100** into one, or collapses **V1/V2** into one when version belongs to the grain. Checking only total distinct counts also misses `COUNT(*) > COUNT(DISTINCT full_key)`. Use the full composite namespace/version key and grouping.
2. **14/15 eligible** because row 15 has `raw_order_id=NULL`; it is `INVALID_KEY`, not an order keyed `"NULL"`. If multiple invalid rows exist, never count them as a single duplicated business order.
3. Two raw exact duplicate groups—**A/O-100/V1** and **A/O-104/V1**—each of size 2 ⇒ **2 extra rows**; raw distinct eligible keys = **12**.
4. After `trim-v1`, three groups—**O-100/O-104/O-107**—each of size 2 ⇒ **3 extra rows**, distinct canonical keys = **11**; one group (`O-107`) has **two raw spellings**.
5. Neither source's authority nor which timestamp/event constitutes a valid correction is known. `MAX=8200` or `MIN=8000` is purely numeric selection that fails to resolve a business content conflict. Authoritative producer/ledger/version evidence and review are required.
6. In a **versioned table** keyed `(tenant,order,source_version)`, V1 and V2 are **two valid records**. In a **current-state table** permitting one active `(tenant,order)`, CDC ordering/policy picks the current winner while preserving V1 history.
7. Extra-emission share `3/14 ≈ 21.43%`. Duplicate-group share `3/11 ≈ 27.27%`. The first denominator is **eligible emission rows**; the second is **distinct logical canonical keys**—never conflate the two rates.
8. Missing + duplicate can offset counts so output row count equals expected count while identity coverage FAILS. Require **expected→actual, actual→expected, per-key multiplicity, and content fidelity**; missing source/partition evidence yields a full-scope verdict of **`UNVERIFIED`/`FAIL` per rule**, not PASS.

### 34.2. Part B — questions 9–18

9. Query canonical groups:

```sql
SELECT
    tenant_id,canonical_order_id,
    source_version_id,
    COUNT(*) AS row_n
FROM dq_scale_canonical_emissions
WHERE ingestion_run_id='LOAD-1'
  AND canonical_order_id IS NOT NULL
GROUP BY tenant_id,canonical_order_id,source_version_id
HAVING COUNT(*)>1
ORDER BY tenant_id,canonical_order_id;
```

**Expected:** A/O-100/V1, A/O-104/V1, A/O-107/V1; each with `row_n=2`.

10. Query conflicts:

```sql
SELECT
    tenant_id,canonical_order_id,source_version_id,
    COUNT(DISTINCT amount_cents) AS amount_variants
FROM dq_scale_canonical_emissions
WHERE canonical_order_id IS NOT NULL
GROUP BY tenant_id,canonical_order_id,source_version_id
HAVING COUNT(*)>1
   AND COUNT(DISTINCT amount_cents)>1;
```

**Expected:** one group, A/O-104/V1, with 2 variants. If two emissions share the same amount yet differ on other columns (status/customer), inspect **payload content fields/hash/provenance** too.

11. Invalid key precheck:

```sql
SELECT COUNT(*) AS invalid_key_rows
FROM dq_scale_raw_emissions
WHERE ingestion_run_id='LOAD-1'
  AND (
      raw_order_id IS NULL
      OR BTRIM(raw_order_id)=''
  );
```

**Expected:** 1 (row 15).

12. Expected→actual:

```sql
WITH observed AS (
    SELECT DISTINCT
        tenant_id,canonical_order_id,source_version_id
    FROM dq_scale_canonical_emissions
    WHERE ingestion_run_id='LOAD-1'
      AND canonical_order_id IS NOT NULL
)
SELECT
    e.tenant_id,e.canonical_order_id,e.source_version_id
FROM dq_scale_expected_keys AS e
LEFT JOIN observed AS o
  ON o.tenant_id=e.tenant_id
 AND o.canonical_order_id=e.canonical_order_id
 AND o.source_version_id=e.source_version_id
WHERE e.manifest_version='M-1'
  AND o.canonical_order_id IS NULL;
```

**Expected:** 0 missing canonical keys in the fixture. This **only** confirms set coverage against the manifest.

13. Actual→expected:

```sql
WITH observed AS (
    SELECT DISTINCT
        tenant_id,canonical_order_id,source_version_id
    FROM dq_scale_canonical_emissions
    WHERE ingestion_run_id='LOAD-1'
      AND canonical_order_id IS NOT NULL
)
SELECT
    o.tenant_id,o.canonical_order_id,o.source_version_id
FROM observed AS o
LEFT JOIN dq_scale_expected_keys AS e
  ON e.manifest_version='M-1'
 AND e.tenant_id=o.tenant_id
 AND e.canonical_order_id=o.canonical_order_id
 AND e.source_version_id=o.source_version_id
WHERE e.canonical_order_id IS NULL;
```

**Expected:** 0 unexpected keys. Even when both anti-joins return 0, if groups have duplicates, **the release uniqueness gate still FAILS**.

14. Raw emission logs preserve **retries, conflicting payloads, and attempt evidence**. The final settled table enforces a unique composite key to prevent duplicate final rows, but must use **idempotency + compare-on-conflict** rather than swallowing errors with `DO NOTHING`. Retention/privacy policies apply to raw evidence.
15. A composite index speeds tenant/key/version lookups and audits, yet every insert/update updates the B-tree, causing **write amplification, page splits, WAL traffic, cache pressure, and bloat**. Under 90% writes, benchmark total ingest+audit cost and consider partial indexes or indexing settled state rather than multiple raw indexes. No fixed threshold is universally optimal.
16. **Not enough** when uniqueness spans days under daily partitioning. Either (a) pick a partition/key layout co-locating matching logical keys with grain-aligned constraints, or (b) maintain a **transactional global key registry/coordination layer** alongside the final sink. Test multi-day backfills and CDC.
17. Check duplicates **within the batch**, match incoming keys against **active/history key state covering the full replay horizon**, enforce version/idempotency policy, and commit atomically with sink and checkpoint. Insufficient registry history ⇒ verdict **`unknown`**, never false PASS.
18. Crashing after checkpointing but before writing the sink risks **lost data**; writing the sink before checkpointing without idempotency risks **duplicate writes on retry**. Solve via transactions/outbox/idempotency and compare-on-conflict matching sink semantics rather than relying solely on broker delivery guarantees.

### 34.3. Part C — questions 19–28

19. Total pairs: `8×7/2 = 28`. Tenant A has 7 profiles ⇒ `7×6/2 = 21` pairs; tenant B has 1 profile ⇒ 0. Total **21 permitted pairs** under no cross-tenant matching.
20. Tenant-A's two phone blocks: `+84901123456` holds C001/C002/C003 (3 pairs); `+84902223333` holds C004/C005/C006 (3 pairs). C008 has its own phone; C007 shares phone yet belongs to tenant B so stays out of tenant A's block.
21. Tenant-A emails: C001–C002 and C004–C005 ⇒ **2 hits**. Tenant-A phones: **6 hits**. Total **8 pass hits**, collapsing to **6 distinct pairs**.
22. C001–C002, C001–C003, C002–C003, C004–C005, C004–C006, C005–C006. No C007 (different tenant); no C008 (shares no blocking key).
23. Global reduction `(28−6)/28 ≈ 78.57%`. Same-tenant permitted reduction `(21−6)/21 ≈ 71.43%`. The global denominator includes **7 cross-tenant pairs involving TENANT-B** disallowed by policy, inflating the global reduction percentage.
24. Phones can be shared or reassigned; accent-stripped name match keys can collide across distinct people. Require **independent identity evidence and cannot-link controls**. Score 5 in the fixture routes to **`REVIEW`**.
25. SQL pair merge:

```sql
SELECT
    tenant_id,left_id,right_id,
    COUNT(*) AS blocking_pass_hits,
    ARRAY_AGG(
        block_kind ORDER BY block_kind
    ) AS reasons
FROM dq_scale_candidate_evidence
GROUP BY tenant_id,left_id,right_id
ORDER BY tenant_id,left_id,right_id;
```

**Expected:** six rows, two pairs with 2 hits (email + phone), four pairs with 1 hit. `left_id<right_id` upstream already eliminated mirrored pairs.

26. **C001–C002:** 5+3+1+1 = **10**. **C001–C003:** 0+3+1+1 = **5**. **C004–C006:** 0+3+1+0 = **4**. Scores are heuristics, not calibrated confidence probabilities.
27. Candidate recall `2/2 = 100%` on the **fixture gold frame**. Candidate precision `2/6 ≈ 33.33%`. Strong-proposal precision `2/2 = 100%` across **two positive fixtures**; never generalize this to production precision or assume merges are valid without approval.
28. Because missing-positive pairs **never enter the candidate set**, labeling only generated pairs makes false negatives invisible. Gold pairs/samples must cover the **full candidate universe/independent reference**, including hard contact-change cases and rare groups.

### 34.4. Part D — questions 29–36

29. `10,000,000×9,999,999/2 = 49,999,995,000,000` pairs, nearly **50 trillion**. Comparison compute, data movement, evidence storage, and human review are infeasible without recall-validated blocking, indexing, and filtering.
30. `100,000×99,999/2 = 4,999,950,000` pairs (nearly 5 billion). Increasing heap alone fails against quadratic growth; investigate generic/hot keys, split with reliable features, run multi-pass blocking with recall checks, and explicitly log unassessed blocks if capped.
31. `2,000,000×1,999,999/2 = 1,999,999,000,000` pairs from a **placeholder** carrying zero identifying signal. Exclude `NULL/UNKNOWN` from valid blocking keys, fix normalization/validity rules, and report coverage rather than throwing 100 workers at it.
32. **`HashAggregate`** keeps distinct-key state and can spill; **`Sort/GroupAggregate`** requires sorting or presorted input, may spill, and scans groups linearly; **index lookups** suit selective incremental probes while adding random I/O/write amplification. Measure actual plans, memory/bytes, concurrency, and completeness—no single strategy wins everywhere.
33. Cannot report PASS: replicas of the same logical key can scatter across shards, each seeing count 1. Require a **global merge by original key** or exact coordination; matching blocks also need cross-shard pair comparisons when full coverage is required.
34. No. Bloom `MAYBE_PRESENT` has false positives requiring exact lookups; HLL estimates distinct counts with error margins and cannot pinpoint duplicate keys. Use them only for planning/profiling; critical uniqueness needs exact verification or **`UNVERIFIED`**.
35. No. Skipping an expected partition leaves evaluation coverage at **99%** and cannot prove full-snapshot uniqueness. A 30% speedup on unequal scope is invalid; include the missing partition before evaluating optimization gains.
36. A key seen 30–90 days earlier, once evicted from the registry, gets treated as “new”, letting cross-batch duplicates pass. Keep history/canonical references across the full **replay horizon**, or declare incomplete state coverage rather than global PASS.

### 34.5. Part E — questions 37–40

37. Record `STRONG_CANDIDATE_APPROVAL_REQUIRED` with **email+phone agreement, canonicalization versions, tenant scope, feature evidence, and source versions**, without automatically publishing a master merge. Proceed with authority/shared-contact checks, cluster/`cannot-link` checks, and risk-appropriate approval.
38. No. Shared-phone edge B~C does **not prove identity**, so transitivity from A~B to A~C does not hold. Keep **candidate graphs separate from verified link graphs**, evaluate all-pair constraints/human review, and version cluster lifecycles.
39. Missing: **candidate recall on independent labels**, counts/sizes of dropped blocks, missed true matches, false positives/negatives, manual review load, source/tenant coverage, before/after end-to-end latency/CPU/I/O, and threshold/normalizer versions. “95% reduction” might merely reflect dropping the hardest group.
40. Minimal report template:

```text
Data product: order_version_quality + entity_match_candidates
Evaluation snapshot: S-20261210-demo
Canonicalization: trim-v1 (orders); demo-norm-v1 (entities)
Scope: tenant A/B, manifest M-1, LOAD-1

Exact uniqueness:
  received 15; key-eligible 14; invalid-key 1
  raw exact distinct 12; duplicate groups 2; extra rows 2
  canonical distinct 11; duplicate groups 3; extras 3
  amount-conflict groups 1; raw spelling collision groups 1
  expected-minus-actual keys 0; actual-minus-expected 0
  critical unique-order final release: FAIL / BLOCK

Entity candidate generation:
  8 records; same-tenant permitted pairs 21
  generated pass hits 8; unique candidate pairs 6
  pair reduction vs permitted 71.43%
  fixture true-positive gold links 2
  fixture candidate recall 2/2 (not generalizable)
  strong proposals 2, review pairs 4
  approved production merges: NONE (demo)

Performance:
  run duration/P95/spill/shuffle: NOT MEASURED IN FIXTURE
  memory/state/index versions: TO BE BENCHMARKED
  hot-block and completeness coverage: REQUIRED

Governance:
  raw values remain protected
  no cross-tenant candidate links
  source and feature versions pinned
  no auto merge without review/authority

Owners:
  source/producer steward
  data platform engineering
  DQ rule owner
  identity/matching business owner
  security/privacy reviewer

Before rollout:
  benchmark with authoritative snapshot
  exact-result diff vs baseline
  gold-frame recall/precision by strata
  staging/rollout with rollback and downstream lineage
```

**Never replace `NOT MEASURED` with fabricated P95s or speedups.** Fixture correctness validates test cases, while **real runtime numbers** must come from an approved benchmark.

## 35. Checklist for optimizing uniqueness checks and matching

### 35.1. Define exact scope before optimizing

- [ ] Business owner approves **logical grain**, key fields, tenant namespace, and source version semantics.
- [ ] Distinguish **source delivery identity**, logical record identity, current-state identity, and entity identity.
- [ ] Maintain independent expected manifests/source identities, snapshot/cutoff boundaries, and source inventory completeness checks.
- [ ] Specify **uniqueness scope**: within batch, within partition, cross-batch, or full lifecycle.
- [ ] Never substitute `COUNT(DISTINCT order_id)` or output row counts for manifest identity checks.
- [ ] Check both **expected→actual** and **actual→expected**, plus duplicate groups and content fidelity.
- [ ] Enforce the invariant **one final row per approved logical key** or document why the contract permits multiple rows.
- [ ] Never mix tenant A/B, source systems, or V1/V2 when their namespace or version differs.
- [ ] Classify NULL/blank/placeholder values explicitly instead of turning them into fake business IDs.
- [ ] Make source/rule/normalizer/build/query versions strictly reproducible.
- [ ] Report separate verdicts across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**—never let a uniqueness PASS mask a completeness FAIL.

### 35.2. Exact uniqueness and evidence preservation

- [ ] Maintain an exact baseline algorithm on a representative snapshot and scale.
- [ ] Raw attempt ledgers preserve retry/event IDs, content versions, and provenance per retention policy.
- [ ] Flag duplicate groups with **amount/content variants** separately as `CONFLICT`.
- [ ] When normalization collapses multiple raw spellings, record the canonicalization version and raw variants.
- [ ] Never select arbitrary winners via `MAX(amount)`, `MIN`, latest arrival, or policy-free `DO NOTHING`.
- [ ] Never use `SUM(DISTINCT amount)` to mask duplicates along business identity.
- [ ] Final sink enforces composite unique keys/atomicity at the **exact** required grain.
- [ ] Make every retry idempotent on source event/run/version with compare-on-conflict checks.
- [ ] Handle CDC updates/tombstones/out-of-order events under authoritative source ordering.
- [ ] Align incremental state lifecycle, expiry, and history with the full replay/backfill horizon.
- [ ] If state/manifest/partitions are incomplete, output **`UNASSESSED`**, never “0 duplicates”.
- [ ] Include mutations for NULLs, cross-tenant records, V1/V2 versions, amount conflicts, missing+unexpected sets, and canonical collisions.

### 35.3. SQL execution plans, indexes, and distributed processing

- [ ] Measure **actual** plan, latency, I/O, temp spill, and concurrency instead of guessing from SQL text.
- [ ] Create indexes/partial indexes only for verified access patterns, weighed against write amplification.
- [ ] Filter queries by partition key for pruning, and maintain global uniqueness mechanisms across partitions when needed.
- [ ] Profile distinct-key cardinality, NULL rates, and hot-key frequencies.
- [ ] Choose `HashAggregate` vs `Sort/GroupAggregate` based on memory, spill, key width, and data distribution.
- [ ] Ensure local pre-aggregates preserve **counts, conflicts, and evidence refs**, not merely `DISTINCT key`.
- [ ] Always follow salted exact-key grouping with a global merge to avoid split-key false PASS results.
- [ ] Use external sort/streaming groups with bounded accumulators when in-memory maps do not fit.
- [ ] Stamp candidate indexes and state checkpoints with exact source snapshot and rule versions.
- [ ] Never scale `work_mem`/heap/parallelism unboundedly without checking cluster-wide resource budgets.
- [ ] Compare full-scan vs incremental benchmarks on **identical data, coverage, and required rules**.
- [ ] Provide fallbacks when indexes/caches go stale or partitions fail to load.

### 35.4. Large-scale blocking and entity matching

- [ ] Define explicit **permitted tenant/scope** and authorization boundaries; prevent unapproved cross-tenant linking.
- [ ] Normalize email/phone/name features using reviewed, versioned parsers/locales/providers.
- [ ] Never use raw normalized names, emails, or phones as authoritative person IDs.
- [ ] Exclude NULL/UNKNOWN/placeholder/generic contact values from blocking keys.
- [ ] Inspect block-size distributions (max/P95/P99) and $\sum n_b(n_b-1)/2$ prior to self-joining.
- [ ] Enforce a **canonical pair identity** eliminating mirrored pairs, self-pairs, and cross-pass duplicates.
- [ ] Retain per-pair blocking evidence rather than keeping only total scores.
- [ ] Balance multi-pass blocking pair budgets against measured recall.
- [ ] Label oversized blocks **`UNASSESSED_HOT_BLOCK`** rather than silently outputting `NO_MATCH`.
- [ ] Ensure hot-block salting/sharding does not discard cross-shard candidate pairs.
- [ ] Never treat candidate generation as identity confirmation.
- [ ] Disallow auto-merge on same-phone/same-name alone; test hard negatives and shared contacts.
- [ ] Gate strong proposals behind risk-tiered business approval and authoritative identity evidence.
- [ ] Separate candidate graphs, verified link graphs, cluster proposals, and approved clusters.
- [ ] Maintain `cannot-link` constraints, edge/cluster versioning, and correction/unlink workflows.
- [ ] Source gold labels independently with clear annotation standards and data stratification.
- [ ] Measure candidate recall across the **full labeled frame**, not just generated candidates.
- [ ] Report candidate precision, auto-link precision, and manual review volume separately.
- [ ] Never present heuristic scores as calibrated probabilities.

### 35.5. Operations, security, monitoring, and release gates

- [ ] Enforce data classification, lawful purpose/consent, and retention across raw and candidate features.
- [ ] Exclude raw PII/email/phone values from logs, public metric labels, and exposed block spaces.
- [ ] Prevent cross-tenant inference or token linkage when disallowed by policy.
- [ ] Keep hashes, fingerprints, Bloom filters, and HLL strictly in their supporting roles—never as unproven exact oracles.
- [ ] Distinguish **exact PASS / FAIL / unassessed / evaluation error / approximate-only** in quality gates.
- [ ] Monitor source coverage, invalid keys, duplicate groups, extra rows, conflicts, and normalization drift.
- [ ] Track matching metrics: block sizes, candidates, pair reduction with explicit denominators, and gold-referenced recall/precision.
- [ ] Monitor throughput, P95/P99, I/O, shuffle, spill, memory, index freshness, and manual review backlog.
- [ ] Compare full finding sets and candidate edges—not just aggregate counts—during canary/dual-runs.
- [ ] Assign owners for rollbacks, cluster splits, reprocessing, and consumer notifications.
- [ ] Maintain traceability from false merges back to **approved cluster versions and downstream artifacts**.
- [ ] Use synthetic fixtures for training benchmarks/QA; use governed production sources and security controls for production evidence.
- [ ] Record **`NOT_MEASURED`** rather than inventing unmeasured metrics.
- [ ] Never roll unassessed partitions or label groups into “100% verified” statistics.
- [ ] Require **critical uniqueness FAIL** to BLOCK releases even when latency SLAs pass.

## 36. Key Takeaways

**Optimizing uniqueness checks** never means dropping rows to make queries run faster. It means verifying **how many times each logical key appears within the exact namespace, version, and snapshot**, while preserving differing content under the same key, expected source coverage, and investigation evidence. **Optimizing matching** means reducing **pair comparisons** via blocking, indexes, and multi-pass strategies while maintaining **recall, tenant boundaries, and evidence-backed link decisions**, preventing false merges caused by lookalike names or shared phones.

In Fixture A of the **DATA_QUALITY** module, **15 emissions** include **1 invalid key**; across the **14 key-eligible rows**, there are **2 raw exact duplicate groups**, which become **3 canonical duplicate groups**, **3 extra emissions**, and **11 distinct canonical keys** under `trim-v1`. Because the expected manifest holds all 11 keys, **identity-set completeness passes in this scope** while **critical uniqueness must FAIL**. Group O-104 has **conflicting amount values** that must never be resolved by arbitrarily picking the max or min.

In Fixture B, **8 profiles** form 28 total pairs and **21 permitted same-tenant pairs**, while two email/phone blocking passes emit **6 distinct candidate pairs** (roughly a **71.43%** workload reduction relative to 21). Only **two pairs** qualify as strong proposals agreeing on both email and phone; the **four phone-only pairs** must remain in `REVIEW` without auto-merging. Candidate recall reaches **2/2 on the small synthetic label set**, which is not a guarantee of recall on real-world data.

A trustworthy architecture follows **business grain and expected frame → raw capture/provenance → versioned canonicalization → exact uniqueness/key conflict checks → safe final sink/CDC state → blocking and deduplicated candidate pairs → feature comparison and governed decisions → independent gold evaluation → monitoring/benchmarks over equal coverage**. **Success is never just fewer CPU cycles, less RAM, or fewer pairs; success is lowering cost while preserving correct data, proper permissions, and honest confidence in every verdict.**
