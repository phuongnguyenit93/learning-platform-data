# Consistency of Identifiers and Entity Representations

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **source identifier**, **business key**, **canonical ID**, and **surrogate key**.
2. Explain when two records represent **the same entity**, when they merely share a name/attribute, and when evidence is insufficient to conclude.
3. Design consistency rules for **namespaces, formats, data types, character representations, ID mappings, and effective periods** across systems.
4. Distinguish **consistency** from **completeness, validity, accuracy, uniqueness, and timeliness**; avoid masking defects through arbitrary normalization or ID merging.
5. Write **PostgreSQL** queries to check one-to-many mappings, overlapping effective periods, orphan keys, attribute conflicts, and entity resolution rates.
6. Implement a simple checker in **Java 17**; store results with evidence, rule version, and remediation plans.
7. Build monitoring metrics, alerts, and remediation workflows when entities are rekeyed, merged, split, or synced late.

## 1. Why Does the Same Entity Have Multiple Representations?

In the **DATA_QUALITY** module, data quality is more than correct types or formats. Six dimensions must be controlled: **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. For **consistency**, a common issue is that the same customer, product, or order is represented by different IDs and attributes across systems.

For example, a company has three applications:

| System | Displayed ID | Entity Name | Role |
|---|---|---|---|
| CRM | `C-001` | Công ty Sao Mai | Customer relationship management |
| Billing | `00042` | CTY SAO MAI | Invoicing |
| Support | `X-7` | Sao Mai Co. | Support intake |

The three IDs **might** refer to the same customer, yet similarity between names **is not enough to prove** that. Evidence is required from verified keys, identity resolution processes, legal entity records, or owner-approved mappings.

Suppose a verified identity registry confirms:

~~~text
(CRM,     C-001) -> U1001
(BILLING, 00042) -> U1001
(SUPPORT, X-7)   -> pending verification
~~~

From this:

- The first two verified source IDs can link to **canonical customer `U1001`**.
- Support ID `X-7` **must not be automatically merged** into U1001 while awaiting verification.
- If CRM's `country_code` is `VN` while Billing records `US`, the difference must be evaluated under **the same attribute definition** and effective time.
- You must not conclude the data has **duplicate customers** simply because one customer has two IDs across **two systems**. That can be a completely valid many-source-IDs → one-canonical-entity relationship.

The key question is not "do two strings look alike?", but **"are two systems referring to the exact same entity, at the right time, with the same semantics?"**

## 2. Foundational Identifier Concepts

| Term | Definition | Example | Risk If Confused |
|---|---|---|---|
| **Source ID** | ID managed independently by one system | `CRM/C-001` | Treating `C-001` as a global ID causes ID collisions |
| **Namespace** | Scope within which an ID has meaning and guaranteed uniqueness | `CRM`, `BILLING` | Identical strings from two sources get wrongly merged |
| **Natural/business key** | Business attributes used to identify an entity within a defined scope | Document number per branch and year | Unstable key or not genuinely unique |
| **Canonical ID** | Centrally governed ID representing an identity-resolved entity | `U1001` | Mapping two distinct entities into one |
| **Surrogate key** | Technical key generated in a data warehouse, not necessarily reflecting real-world identity | `customer_sk = 98712` | Equating surrogates from two tables/versions wrongly |
| **Alias/crosswalk** | Evidenced relationship between a source ID and a canonical ID | `(BILLING,00042) -> U1001` | Missing, ambiguous, or expired mapping |
| **Grain** | Unit a single row represents | One row/current customer; one row/event | False duplicate alerts when table stores history |
| **Identity resolution** | Process determining whether IDs refer to the same entity | Verifying CRM and Billing share the same legal entity | Merging solely on name or email |
| **Attribute representation** | How an entity's attribute is expressed | `VN` vs `Vietnam`; abbreviations | Treating format differences as value differences or vice versa |

### 2.1. A Source ID Only Has Meaning Within Its Namespace

Suppose two sources both have `customer_id = '123'`:

~~~text
(CRM, 123)      -> Công ty Sao Mai
(BILLING, 123)  -> Công ty Ánh Dương
~~~

There is no basis to merge these two customers. A minimal composite key in a cross-source table is usually **`(source_system, source_customer_id)`**; depending on the contract, tenant, legal entity, region, date, or entity type may also be required.

**Do not arbitrarily append date or tenant to a key to hide real duplicates.** Keys must derive from the source's identity contract.

### 2.2. Canonical IDs Are Not Necessarily Immutable Forever

A canonical ID may remain stable long-term, yet real-world events occur:

- **Merge:** two profiles are discovered to be the same legal entity; merging may repoint aliases to one canonical ID.
- **Split:** one profile is found to have wrongly merged two entities; it must be split and affected history corrected.
- **Rekey:** a source system changes how it issues IDs while the underlying entity identity stays unchanged.
- **Reuse:** a source reuses an ID after deleting an entity; here source ID alone **is insufficient without time/version**.
- **SCD type 2:** a data warehouse stores multiple attribute versions of the same entity; not all rows sharing a canonical ID can be treated as invalid duplicates.

Therefore, store **effective periods**, mapping versions, change reasons, and approval records rather than keeping only a static alias table.

## 3. How Does Consistency Differ from Other Quality Dimensions?

| Dimension | Primary Question | Example |
|---|---|---|
| **Completeness** | Are required IDs or records present? | `source_customer_id` is NULL; source event absent at target |
| **Validity** | Does the ID follow published domain/format/conventions? | CRM ID must match pattern `C-[0-9]{3}` |
| **Accuracy** | Is the identity or attribute true to reality? | CRM → legal entity mapping proven by verification records |
| **Consistency** | Do systems and representations obey committed relationships? | Billing ID maps to the right canonical ID; matching `country_code` by definition |
| **Uniqueness** | Do more records appear than the grain allows? | Two current rows share `(source, source_id)` |
| **Timeliness** | Do mappings/updates arrive and take effect on time? | New ID not synced within 10 minutes |

For example, a `source_customer_id` formatted as `C-001` is syntactically valid, yet mapped to the **wrong legal entity**. That is a mapping **accuracy** error, which can also trigger a **consistency mismatch** when joining data. Never assert a mapping is accurate merely because the ID format is valid.

Conversely, two records sharing `canonical_customer_id` may be two independent events or two valid aliases, **not a uniqueness defect** if the grain does not restrict to one row per canonical ID.

**Two systems can be consistent yet both wrong.** If both CRM and Billing pull a wrong address from a shared source, comparing the two systems will match, yet accuracy against the real-world address still fails.

## 4. Six Layers of Control for Identifier and Representation Consistency

A trustworthy solution should check multiple layers:

1. **ID presence and namespace:** distinguish NULL, empty string, placeholders, and expired IDs.
2. **Representation contract:** type, character set, length, delimiters, casing, and leading zeros.
3. **Identity mapping:** which canonical ID does the source ID belong to, and is it approved?
4. **Validity window and single-valuedness:** at a given time, is there exactly one valid mapping or multiple conflicting ones?
5. **References and attributes:** does the canonical ID exist; do semantically equivalent attributes match?
6. **Lifecycle and synchronization:** are rekeys, merges, splits, and updates reflected at the right version/cutoff?

~~~mermaid
flowchart LR
    A["Source event/profile"] --> B["Check source ID & namespace"]
    B --> C["Check format/type & placeholders"]
    C --> D["Lookup alias mapping by effective time"]
    D --> E{"0, 1, or >1 VERIFIED mappings?"}
    E -->|"0"| F["UNKNOWN / pending verification"]
    E -->|">1"| G["AMBIGUOUS: inspect crosswalk"]
    E -->|"1"| H["Verify canonical ID & attributes"]
    H --> I["PASS / FAIL / UNKNOWN"]
    F --> J["Monitor, reconcile, versioned fix"]
    G --> J
    I --> J
~~~

### 4.1. Applicability Rules and UNKNOWN Status

A rule comparing `customer_country_code` against the canonical registry is only meaningful when:

- **The canonical customer** has been accurately identified.
- Both fields describe **the same type of country**, e.g., *country of legal registration*, rather than one side being *shipping country*.
- Values belong to **the same effective point in time**.
- The canonical registry is trustworthy and ready.

If the mapping is unverified, attribute comparison should return **UNKNOWN**, not PASS, nor should differing countries automatically become FAIL for **the same customer** when it is not yet known whether they refer to the same customer.

Four statuses can be used:

| Status | Meaning | Typical Action |
|---|---|---|
| **PASS** | Proven that mapping and attribute satisfy the rule | Publish per policy |
| **FAIL** | Evidence of violation on an identified entity | Investigate, fix/quarantine by risk |
| **UNKNOWN** | No trustworthy mapping or missing reference data | Await verification, track backlog, hard gate if CDE |
| **NOT_APPLICABLE** | Identified entity falls outside applicability conditions | Report separately, do not count as PASS |

**Evidence results** and **operational decisions** should be separated. For instance, `UNKNOWN` data serving settlement may be placed on **HOLD_PUBLISH**, even though it cannot yet be proven erroneous.

## 5. Representation Normalization: How Much Similarity Is Reasonable?

### 5.1. Common Variants

| Field | Representation A | Representation B | Can Be Treated as Equivalent? |
|---|---|---|---|
| Source ID | `C-001` | `c-001` | **Only if** the source contract specifies case-insensitive IDs |
| ID with leading zeros | `00042` | `42` | **Do not automatically equate** |
| ID with whitespace | `C-001` | ` C-001 ` | Can normalize if leading/trailing whitespace is non-significant |
| Unicode | Precomposed accented characters | Base character + combining mark | Can normalize text to NFC when policy allows |
| Legal name | `Công ty Sao Mai` | `CTY SAO MAI` | May be the same name, yet **does not prove same legal entity** |
| Country | `VN` | `Viet Nam` | Can map via a governed country reference list |
| Timestamp | `2026-12-09T10:00:00+07:00` | `2026-12-09T03:00:00Z` | **Same instant** when parsed properly |

In particular, **an ID is an identifier string, not an arithmetic number by default**. Casting `'00042'` to integer `42` can destroy information and mis-join entities. Customer IDs are not objects for addition, subtraction, or rounding.

### 5.2. Safe Normalization Must Be Field-Specific

A dedicated **canonicalization function** can be defined per namespace, with clear versioning and input preconditions:

~~~text
raw_source_id       : " C-001 "
source              : CRM
normalization_rule  : CRM-ID-v2
normalized_source_id: "C-001"
normalization_notes : only ASCII outer whitespace trimmed by contract
~~~

Do not apply that same function to Billing if Billing treats whitespace inside IDs as significant. Do not blindly strip hyphens, leading zeros, or Vietnamese diacritics just to match more entities.

**Two steps to separate:**

1. **Representation canonicalization:** rule-based transformation preserving semantics per contract.
2. **Identity resolution:** deciding whether two source IDs belong to the same entity based on evidence.

Uppercasing names and stripping whitespace **is insufficient to confirm identity**. Fuzzy matching or similarity scoring should only generate **verification candidates**, complete with confidence scores, evidence sources, and a review workflow.

### 5.3. Unicode, Locale, and Multilingual Data

Person/organization names may include diacritics, Unicode spaces, homoglyphs, NFC/NFD forms, or locale-dependent casing rules. You must:

- Deliberately choose a **Unicode normalization form** for name fields; never blindly apply it to source IDs if the contract requires byte/character sensitivity.
- Never infer two identical names belong to one entity, as multiple customers can share a name.
- Never strip diacritics or lowercase using a default locale and treat the result as a **unique identity key**.
- Store both raw values and transformed versions to detect when normalization causes distinct IDs to **collide**.

## 6. Designing a Canonical ID Mapping Table with Effective Periods

Suppose the system manages a **crosswalk** table from `(source_system, source_customer_id)` to `canonical_customer_id`.

| source_system | source_customer_id | canonical_customer_id | valid_from | valid_to | mapping_status |
|---|---|---|---|---|---|
| CRM | C-001 | U1001 | 01/01/2026 | — | VERIFIED |
| BILLING | 00042 | U1001 | 01/01/2026 | — | VERIFIED |
| CRM | C-002 | U1002 | 01/01/2026 | — | VERIFIED |
| BILLING | 00043 | U1002 | 01/01/2026 | — | VERIFIED |
| SUPPORT | X-7 | U1001 | 01/01/2026 | — | DRAFT |

Here **DRAFT has no authority to resolve identity**. A system may store draft mappings for analysis, yet only **VERIFIED/APPROVED** statuses serve as evidence in mandatory rules.

### 6.1. Effective Interval Rules

For example, using half-open interval **[valid_from, valid_to)**:

- `valid_from <= event_at`.
- `event_at < valid_to` if `valid_to` is present.
- `valid_to IS NULL` means **open-ended / no end timestamp yet**.
- `valid_to > valid_from` for every bounded mapping.

An alias may have multiple **non-overlapping** rows over time if the entity is re-identified by workflow. However, there must never be **two simultaneously effective VERIFIED mappings** for one alias if the contract requires single-valued mapping.

### 6.2. Why Not Join All Historical Events Using Current Mappings?

If `C-001` was linked to U1001 and later corrected to U1003 on 01/10, an event on 01/09 is not necessarily interpreted under the current mapping. Depending on policy:

- **Business-effective perspective:** lookup mapping at `event_at`.
- **As-known-to-system perspective:** lookup mapping at `recorded_at` or a snapshot version.
- **Historical restatement perspective:** merge/split decisions may apply retroactively, requiring storage of old results alongside new versions.

For deep auditing, **bitemporal modeling** combining **valid time** and **system/recorded time** may be needed. `valid_from`/`valid_to` alone cannot reconstruct "what did the system know at time T" if mappings are updated in place without change history.

### 6.3. Merges and Splits Require Impact Assessment

When U1001 and U1003 are merged, distinct customer counts may drop even without losing any events. When an erroneously merged canonical ID is split, customer counts may rise. Metrics such as:

- `COUNT(DISTINCT canonical_customer_id)` per period.
- Order/transaction count per canonical customer.
- Revenue or risk per customer.

can all shift solely because **mappings were updated**, not due to new orders. Consequently, record **mapping version, affected IDs, and reporting partitions needing recomputation**, especially for financial and sensitive data.

## 7. End-to-End Example: Two Sources, One Canonical Registry

The canonical registry has two customers:

| canonical_customer_id | legal_name | country_code (registration country) |
|---|---|---|
| U1001 | Công ty Sao Mai | VN |
| U1002 | Công ty Trúc | VN |

Given the alias table from Section 6 and seven events:

| event_id | Source / source_customer_id | Source country_code | Expected Result |
|---|---|---|---|
| E1 | CRM / C-001 | VN | PASS, resolved U1001 |
| E2 | BILLING / 00042 | VN | PASS, resolved U1001 |
| E3 | CRM / C-002 | VN | PASS, resolved U1002 |
| E4 | BILLING / 00043 | US | **FAIL_COUNTRY_MISMATCH** with U1002 |
| E5 | BILLING / 999 | VN | **UNKNOWN_MAPPING_MISSING** |
| E6 | SUPPORT / X-7 | VN | **UNKNOWN_MAPPING_NOT_VERIFIED** |
| E7 | CRM / c-001 | VN | **UNKNOWN_MAPPING_MISSING** if CRM is case-sensitive |

Assume both sides measure **country of legal registration** at the same time. If one side measures shipping country and the other legal registration country, `VN` vs `US` **is not yet a consistency error**; those are two distinct attributes needing proper naming/definition.

### 7.1. Conclusions That Must Not Be Drawn

- E1 and E2 sharing U1001 **does not mean duplicate events**: `event_id` differs, `source_system` differs.
- E5 lacking a mapping **does not prove** the customer does not exist in reality.
- E6 having a name similar to U1001 **does not permit** treating a DRAFT mapping as VERIFIED.
- E7 having `c-001` must not auto-match `C-001` if the CRM namespace is case-sensitive.
- E4 is an attribute inconsistency against the registry **assuming shared semantics**; determining which source reflects reality requires an **accuracy check** against authoritative legal records.

### 7.2. Ratios on the Example Dataset

Out of **7 events** total:

- **4** events have exactly one VERIFIED mapping (`E1..E4`).
- **3** events cannot be identity-resolved in an accepted state (`E5,E6,E7`).
- Among the 4 resolved events, **3 PASS** the attribute comparison and **1 FAILs**.

Rates across different denominators:

\[
\text{Identity resolution coverage}
=\frac{4}{7}\approx57.14\%.
\]

\[
\text{Attribute pass among evaluated}
=\frac{3}{4}=75\%.
\]

\[
\text{Conservative verified-and-consistent}
=\frac{3}{7}\approx42.86\%.
\]

The three ratios answer **three different questions**. Publish **PASS, FAIL, UNKNOWN** counts and unverified mapping counts separately so 75% is never misunderstood as "75% of all events are trustworthy."

## 8. PostgreSQL: Creating the Test Dataset

The example below uses **PostgreSQL** and temporary tables for standalone practice. In real environments, proper access controls, standard data constraints, and governed mapping history are required.

~~~sql
CREATE TEMP TABLE canonical_customer_registry (
    canonical_customer_id TEXT PRIMARY KEY,
    legal_name TEXT NOT NULL,
    country_code TEXT NOT NULL
);

CREATE TEMP TABLE customer_alias_map (
    alias_id BIGINT PRIMARY KEY,
    source_system TEXT NOT NULL,
    source_customer_id TEXT NOT NULL,
    canonical_customer_id TEXT NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    mapping_status TEXT NOT NULL,
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);

CREATE TEMP TABLE source_customer_events (
    event_id TEXT PRIMARY KEY,
    source_system TEXT NOT NULL,
    source_customer_id TEXT,
    event_at TIMESTAMPTZ NOT NULL,
    customer_country_code TEXT,
    display_name TEXT
);

INSERT INTO canonical_customer_registry VALUES
    ('U1001', 'Công ty Sao Mai', 'VN'),
    ('U1002', 'Công ty Trúc', 'VN');

INSERT INTO customer_alias_map VALUES
    (1, 'CRM',     'C-001', 'U1001',
        '2026-01-01 00:00:00+07', NULL, 'VERIFIED'),
    (2, 'BILLING', '00042', 'U1001',
        '2026-01-01 00:00:00+07', NULL, 'VERIFIED'),
    (3, 'CRM',     'C-002', 'U1002',
        '2026-01-01 00:00:00+07', NULL, 'VERIFIED'),
    (4, 'BILLING', '00043', 'U1002',
        '2026-01-01 00:00:00+07', NULL, 'VERIFIED'),
    (5, 'SUPPORT', 'X-7',   'U1001',
        '2026-01-01 00:00:00+07', NULL, 'DRAFT');

INSERT INTO source_customer_events VALUES
    ('E1', 'CRM',     'C-001',
        '2026-12-09 09:00:00+07', 'VN', 'Công ty Sao Mai'),
    ('E2', 'BILLING', '00042',
        '2026-12-09 09:01:00+07', 'VN', 'CTY SAO MAI'),
    ('E3', 'CRM',     'C-002',
        '2026-12-09 09:02:00+07', 'VN', 'Công ty Trúc'),
    ('E4', 'BILLING', '00043',
        '2026-12-09 09:03:00+07', 'US', 'Công ty Trúc'),
    ('E5', 'BILLING', '999',
        '2026-12-09 09:04:00+07', 'VN', 'Khách chưa xác minh'),
    ('E6', 'SUPPORT', 'X-7',
        '2026-12-09 09:05:00+07', 'VN', 'Sao Mai Co.'),
    ('E7', 'CRM',     'c-001',
        '2026-12-09 09:06:00+07', 'VN', 'Công ty Sao Mai');
~~~

In the examples, timestamps use `timestamptz` and events fall within the same business date under `Asia/Ho_Chi_Minh`. Do not use `event_at::date` under the server's default timezone if accurate business dates are required.

**The temp tables omit foreign keys in the illustration** so orphan cases can be tested. In production, combine key constraints with consistency checks; note that FKs alone do not prevent overlapping effective intervals.

## 9. PostgreSQL: Checking Crosswalk Table Integrity

Before joining source data, validate the mapping table itself. If the crosswalk is flawed, all attribute-comparison metrics will be wrong.

### 9.1. Missing Keys, Invalid Statuses, and Invalid Intervals

~~~sql
SELECT
    COUNT(*) AS total_alias_rows,
    COUNT(*) FILTER (
        WHERE BTRIM(source_system) = ''
           OR BTRIM(source_customer_id) = ''
           OR BTRIM(canonical_customer_id) = ''
    ) AS blank_key_rows,
    COUNT(*) FILTER (
        WHERE mapping_status NOT IN ('VERIFIED','DRAFT','REJECTED')
    ) AS invalid_status_rows,
    COUNT(*) FILTER (
        WHERE valid_to IS NOT NULL AND valid_to <= valid_from
    ) AS invalid_period_rows
FROM customer_alias_map;
~~~

In the generated dataset, error counts are expected to be **0**. The table uses `NOT NULL` and `CHECK` to prevent some errors, yet integration pipelines still need to measure raw source defect rates before loading into curated tables.

### 9.2. An Alias Having Two Overlapping VERIFIED Mappings

~~~sql
SELECT
    a.source_system,
    a.source_customer_id,
    a.alias_id AS first_mapping_id,
    b.alias_id AS second_mapping_id,
    a.canonical_customer_id AS first_canonical,
    b.canonical_customer_id AS second_canonical
FROM customer_alias_map AS a
JOIN customer_alias_map AS b
  ON b.source_system = a.source_system
 AND b.source_customer_id = a.source_customer_id
 AND b.alias_id > a.alias_id
 AND a.mapping_status = 'VERIFIED'
 AND b.mapping_status = 'VERIFIED'
 AND a.valid_from < COALESCE(
       b.valid_to, 'infinity'::timestamptz)
 AND b.valid_from < COALESCE(
       a.valid_to, 'infinity'::timestamptz)
ORDER BY a.source_system, a.source_customer_id;
~~~

This detects **any pair of intersecting intervals** under the **[from,to)** convention, even when both mappings point to the same canonical ID. Expected result on the example: **0 rows**.

Why check even when both point to the same ID? Because multiple simultaneously active VERIFIED mappings for an alias can still cause joins to **multiply records** and skew metrics. Enforce non-overlapping versions or define explicit precedence if the contract differs.

In high-write systems, use appropriate exclusion constraints, atomic update transactions, and write concurrency guards; periodic query checks alone **do not prevent race conditions**.

### 9.3. Orphan Canonical IDs

~~~sql
SELECT
    m.alias_id,
    m.source_system,
    m.source_customer_id,
    m.canonical_customer_id
FROM customer_alias_map AS m
LEFT JOIN canonical_customer_registry AS c
    ON c.canonical_customer_id = m.canonical_customer_id
WHERE m.mapping_status = 'VERIFIED'
  AND c.canonical_customer_id IS NULL
ORDER BY m.alias_id;
~~~

Expected result: **0 rows**. A VERIFIED mapping pointing to a canonical ID absent from the registry is a **referential consistency** error, and must not pass merely because a non-null string ID exists.

If the canonical registry loads slowly and is not yet finalized, check outcomes may be **temporarily UNKNOWN** within the recognized sync window; past deadline, evidence is insufficient to publish data for critical operations.

### 9.4. Do Not Treat Multiple Aliases per Canonical as Duplicate Errors

~~~sql
SELECT
    canonical_customer_id,
    COUNT(*) AS verified_alias_rows,
    COUNT(DISTINCT source_system) AS source_count
FROM customer_alias_map
WHERE mapping_status = 'VERIFIED'
GROUP BY canonical_customer_id
ORDER BY canonical_customer_id;
~~~

For U1001 and U1002, each canonical entity has **two VERIFIED aliases across two sources**. This is the **expected relationship**, not a uniqueness defect. If the rule states one customer has only **one current row** in `canonical_customer_registry`, verify that on the registry table itself at that grain.

## 10. PostgreSQL: Reconciling Source Events with Canonical Identities

Queries must preserve events **without a mapping**, and prevent an event with multiple valid mappings from fanning out into multiple rows and artificially inflating PASS counts.

### 10.1. Resolving Mapping by Event Time Without Join Fan-Out

~~~sql
WITH scoped AS (
    SELECT *
    FROM source_customer_events
    WHERE event_at >= TIMESTAMPTZ '2026-12-09 00:00:00+07'
      AND event_at <  TIMESTAMPTZ '2026-12-10 00:00:00+07'
),
mapping_checks AS (
    SELECT
        e.event_id,
        e.source_system,
        e.source_customer_id,
        e.event_at,
        e.customer_country_code,
        COUNT(m.alias_id) FILTER (
            WHERE m.mapping_status = 'VERIFIED'
        ) AS verified_mapping_count,
        COUNT(m.alias_id) FILTER (
            WHERE m.mapping_status <> 'VERIFIED'
        ) AS unverified_mapping_count,
        MIN(m.canonical_customer_id) FILTER (
            WHERE m.mapping_status = 'VERIFIED'
        ) AS resolved_canonical_id
    FROM scoped AS e
    LEFT JOIN customer_alias_map AS m
      ON m.source_system = e.source_system
     AND m.source_customer_id = e.source_customer_id
     AND e.event_at >= m.valid_from
     AND (m.valid_to IS NULL OR e.event_at < m.valid_to)
    GROUP BY e.event_id, e.source_system,
             e.source_customer_id, e.event_at,
             e.customer_country_code
),
evaluated AS (
    SELECT
        x.*,
        c.country_code AS canonical_country_code,
        CASE
          WHEN x.source_customer_id IS NULL
            OR BTRIM(x.source_customer_id) = ''
            THEN 'UNKNOWN_SOURCE_ID_MISSING'
          WHEN x.verified_mapping_count > 1
            THEN 'UNKNOWN_MAPPING_AMBIGUOUS'
          WHEN x.verified_mapping_count = 0
           AND x.unverified_mapping_count > 0
            THEN 'UNKNOWN_MAPPING_NOT_VERIFIED'
          WHEN x.verified_mapping_count = 0
            THEN 'UNKNOWN_MAPPING_MISSING'
          WHEN c.canonical_customer_id IS NULL
            THEN 'FAIL_CANONICAL_REFERENCE_MISSING'
          WHEN x.customer_country_code IS NULL
            OR BTRIM(x.customer_country_code) = ''
            THEN 'UNKNOWN_COUNTRY_MISSING'
          WHEN x.customer_country_code
                 IS DISTINCT FROM c.country_code
            THEN 'FAIL_COUNTRY_MISMATCH'
          ELSE 'PASS'
        END AS result_code
    FROM mapping_checks AS x
    LEFT JOIN canonical_customer_registry AS c
      ON c.canonical_customer_id = x.resolved_canonical_id
)
SELECT
    event_id, source_system, source_customer_id,
    resolved_canonical_id, customer_country_code,
    canonical_country_code, verified_mapping_count,
    result_code
FROM evaluated
ORDER BY event_id;
~~~

**Expected Results:**

| ID | Resolved canonical ID | result_code |
|---|---|---|
| E1 | U1001 | PASS |
| E2 | U1001 | PASS |
| E3 | U1002 | PASS |
| E4 | U1002 | FAIL_COUNTRY_MISMATCH |
| E5 | NULL | UNKNOWN_MAPPING_MISSING |
| E6 | NULL | UNKNOWN_MAPPING_NOT_VERIFIED |
| E7 | NULL | UNKNOWN_MAPPING_MISSING |

Intentional design choices:

- `LEFT JOIN` from events ensures E5–E7 **do not vanish** from the denominator.
- `COUNT(...)` counts active **VERIFIED** mappings; if two exist, the status is **AMBIGUOUS** rather than picking one ID. `MIN(canonical_customer_id)` is only used as a scalar carrier to lookup the registry **when VERIFIED count equals 1**; multi-mapping cases are classified prior to country comparison so `MIN` is never treated as a resolved identity.
- DRAFT mappings indicate a candidate exists, **not proof** that two IDs share a customer.
- E7 uses lowercase `c-001`; exact string matching per the CRM contract avoids auto-merging with `C-001`.
- `country_code` is compared only after the canonical ID is verified; if either side is missing, emit the corresponding UNKNOWN status instead of defaulting to a country failure.
- A canonical registry holding a wrong country value can still cause a false PASS. Country **accuracy** requires independent business evidence.

### 10.2. Consistency Rate and Identity Resolution Rate

Reusing CTEs `scoped`, `mapping_checks`, `evaluated` from Section 10.1, replace the final `SELECT` with:

~~~sql
SELECT
    COUNT(*) AS event_rows,
    COUNT(*) FILTER (
        WHERE verified_mapping_count = 1
    ) AS identity_resolved_events,
    COUNT(*) FILTER (
        WHERE result_code = 'PASS'
    ) AS passed_events,
    COUNT(*) FILTER (
        WHERE result_code LIKE 'FAIL%'
    ) AS failed_events,
    COUNT(*) FILTER (
        WHERE result_code LIKE 'UNKNOWN%'
    ) AS unknown_events,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE verified_mapping_count = 1
        ) / NULLIF(COUNT(*), 0), 2
    ) AS identity_resolution_coverage_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE result_code = 'PASS'
        ) / NULLIF(COUNT(*) FILTER (
            WHERE result_code = 'PASS'
               OR result_code LIKE 'FAIL%'
        ), 0), 2
    ) AS pass_among_evaluated_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE result_code = 'PASS'
        ) / NULLIF(COUNT(*), 0), 2
    ) AS conservative_verified_and_consistent_pct
FROM evaluated;
~~~

Sample output:

~~~text
event_rows                               = 7
identity_resolved_events                 = 4
passed_events                            = 3
failed_events                            = 1
unknown_events                           = 3
identity_resolution_coverage_pct         = 57.14
pass_among_evaluated_pct                 = 75.00
conservative_verified_and_consistent_pct = 42.86
~~~

Note: `identity_resolved_events` counts events with exactly one VERIFIED mapping, **even if the canonical reference is orphaned**. For a stricter SLI of **identity usable/resolved**, require the canonical ID to exist as well; a `canonical_reference_present` flag can be added to the CTE to compute it. In the example dataset there are no orphan references, so both concepts yield the same count.

**Never call 75% the quality rate of the entire dataset.** 75% uses a denominator of **only the four evaluated events**. The three UNKNOWN events must remain visible on the dashboard with a resolution deadline.

### 10.3. Monitoring by Source and Group

Using the same `evaluated` CTE, replace the `SELECT`:

~~~sql
SELECT
    source_system,
    COUNT(*) AS total_events,
    COUNT(*) FILTER (
        WHERE result_code = 'PASS'
    ) AS passed,
    COUNT(*) FILTER (
        WHERE result_code LIKE 'FAIL%'
    ) AS failed,
    COUNT(*) FILTER (
        WHERE result_code LIKE 'UNKNOWN%'
    ) AS unknown,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE result_code = 'PASS'
        ) / NULLIF(COUNT(*), 0), 2
    ) AS conservative_pass_pct
FROM evaluated
GROUP BY source_system
ORDER BY source_system;
~~~

From the example data: CRM has E1, E3 PASS, E7 UNKNOWN; Billing has E2 PASS, E4 FAIL, E5 UNKNOWN; Support has only E6 UNKNOWN. Only compare rates across sources when accounting for **volume, mapping maturity, onboarding status, and risk level**. A new source with all mappings awaiting review should be managed separately rather than silently excluded from committed SLO denominators.

### 10.4. Extracting Exception Lists for Controlled Remediation

Using `evaluated`:

~~~sql
SELECT
    event_id, source_system, source_customer_id, event_at,
    resolved_canonical_id, customer_country_code,
    canonical_country_code, result_code
FROM evaluated
WHERE result_code <> 'PASS'
ORDER BY source_system, event_id;
~~~

In production pipelines, export **traceability keys** and reason codes with proper access control; avoid pushing customer names, addresses, identity documents, or phone numbers into open alert logs.

## 11. Checking Consistency of Names, Addresses, and Related Attributes

Identity resolution and attribute consistency are related steps, yet not identical.

### 11.1. Comparing Names After Identifying the Entity

For the same canonical ID:

~~~text
CRM     : "Công ty Sao Mai"
Billing : "CTY SAO MAI"
Registry: "Công ty Sao Mai"
~~~

The names clearly differ in representation, yet cannot yet be concluded **contrary to reality**. Clarify:

- Is one field the **legal name** and the other a **display name** or abbreviation?
- Is there an approved abbreviation catalog?
- Must diacritics, capitalization, or legal suffixes be preserved?
- Do both records share the same **effective date**?

If the rule is "both systems must have the same **ISO country code**," then `VN` and `Viet Nam` require a catalog mapping. If the rule is "both systems must have the same **verified legal name**," comparing strings solely after stripping diacritics can produce **false positives** or **false negatives**.

### 11.2. Reference Catalogs Must Be Versioned

Example `country_code`:

~~~text
reference_type: REGISTERED_COUNTRY
reference_version: 2026-v1
code: VN
display_name_vi: Việt Nam
display_name_en: Viet Nam
effective_from: ...
effective_to: ...
~~~

Do not directly compare `display_name_vi` with `display_name_en` to judge consistency. Both strings are **two display forms** of the same catalog code. When publishing metrics, record the version to reproduce mapping behavior.

### 11.3. Attributes That Should Not Serve as Sole Identity Keys

- Names, phone numbers, emails, or addresses **can change**, be shared, or suffer typos.
- One customer may have multiple phones/emails; multiple people may share a hotline number.
- Legal ID numbers can be sensitive, accessible only with appropriate permissions; they may also be duplicated or fake in poor-quality data.
- Similarity algorithms produce **confidence scores**, never automatically turning candidates into verified canonical IDs.

**Privacy-preserving design:** use issued IDs and authorized reconciliation workflows; restrict read access, encrypt or tokenize where appropriate; never leak sensitive PII in error log examples or open dashboards.

## 12. Java 17: Evaluating Effective Mappings and Attributes

The snippet below illustrates an **event-level rule evaluator**. It does not guess identity from names. Each alias must have exactly one active VERIFIED mapping at event time; only then is country compared against the registry.

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class IdentityConsistency {
    enum Status { PASS, FAIL, UNKNOWN }

    record AliasKey(String source, String sourceId) {
        AliasKey {
            if (source == null || source.isBlank()
                    || sourceId == null || sourceId.isBlank()) {
                throw new IllegalArgumentException("Missing alias key");
            }
        }
    }

    record Mapping(
            AliasKey key,
            String canonicalId,
            Instant validFrom,
            Instant validTo,
            boolean verified
    ) {
        Mapping {
            Objects.requireNonNull(key, "key");
            Objects.requireNonNull(canonicalId, "canonicalId");
            Objects.requireNonNull(validFrom, "validFrom");
            if (validTo != null && !validTo.isAfter(validFrom)) {
                throw new IllegalArgumentException(
                        "validTo must be after validFrom");
            }
        }

        boolean activeAt(Instant when) {
            return !when.isBefore(validFrom)
                && (validTo == null || when.isBefore(validTo));
        }
    }

    record Event(
            String eventId,
            String source,
            String sourceId,
            Instant eventAt,
            String registeredCountry
    ) {}

    record Check(
            Status status,
            String reasonCode,
            String canonicalId
    ) {}

    static Check evaluate(
            Event event,
            List<Mapping> mappings,
            Map<String, String> canonicalCountries
    ) {
        Objects.requireNonNull(event, "event");
        Objects.requireNonNull(event.eventAt(), "eventAt");

        if (event.source() == null || event.source().isBlank()
                || event.sourceId() == null
                || event.sourceId().isBlank()) {
            return new Check(
                    Status.UNKNOWN, "MISSING_SOURCE_ID", null);
        }

        AliasKey key = new AliasKey(
                event.source(), event.sourceId());

        List<Mapping> active = mappings.stream()
                .filter(m -> m.key().equals(key))
                .filter(m -> m.activeAt(event.eventAt()))
                .toList();

        List<Mapping> verified = active.stream()
                .filter(Mapping::verified)
                .toList();

        if (verified.size() > 1) {
            return new Check(
                    Status.UNKNOWN, "AMBIGUOUS_MAPPING", null);
        }
        if (verified.isEmpty()) {
            String reason = active.isEmpty()
                    ? "MISSING_MAPPING" : "MAPPING_NOT_VERIFIED";
            return new Check(Status.UNKNOWN, reason, null);
        }

        String canonicalId = verified.get(0).canonicalId();
        if (!canonicalCountries.containsKey(canonicalId)) {
            return new Check(Status.FAIL,
                    "CANONICAL_REFERENCE_MISSING", canonicalId);
        }
        if (event.registeredCountry() == null
                || event.registeredCountry().isBlank()) {
            return new Check(Status.UNKNOWN,
                    "COUNTRY_MISSING", canonicalId);
        }
        if (!event.registeredCountry().equals(
                canonicalCountries.get(canonicalId))) {
            return new Check(Status.FAIL,
                    "COUNTRY_MISMATCH", canonicalId);
        }
        return new Check(Status.PASS, "CONSISTENT", canonicalId);
    }

    public static void main(String[] args) {
        Instant start = Instant.parse("2025-12-31T17:00:00Z");
        Instant eventTime = Instant.parse("2026-12-09T02:00:00Z");

        List<Mapping> mappings = List.of(
            new Mapping(new AliasKey("CRM", "C-001"),
                    "U1001", start, null, true),
            new Mapping(new AliasKey("BILLING", "00042"),
                    "U1001", start, null, true),
            new Mapping(new AliasKey("BILLING", "00043"),
                    "U1002", start, null, true),
            new Mapping(new AliasKey("SUPPORT", "X-7"),
                    "U1001", start, null, false)
        );
        Map<String, String> countries = Map.of(
                "U1001", "VN", "U1002", "VN");

        List<Event> events = List.of(
            new Event("E1", "CRM", "C-001",
                    eventTime, "VN"),
            new Event("E4", "BILLING", "00043",
                    eventTime, "US"),
            new Event("E5", "BILLING", "999",
                    eventTime, "VN"),
            new Event("E6", "SUPPORT", "X-7",
                    eventTime, "VN"),
            new Event("E7", "CRM", "c-001",
                    eventTime, "VN")
        );
        for (Event event : events) {
            System.out.println(event.eventId() + " => "
                    + evaluate(event, mappings, countries));
        }
    }
}
~~~

**Expected Outcomes per Event:**

~~~text
E1 => PASS, CONSISTENT, U1001
E4 => FAIL, COUNTRY_MISMATCH, U1002
E5 => UNKNOWN, MISSING_MAPPING
E6 => UNKNOWN, MAPPING_NOT_VERIFIED
E7 => UNKNOWN, MISSING_MAPPING
~~~

This output **interprets the fields of the `Check` record**; the actual Java record printout has the form `Check[status=..., reasonCode=..., canonicalId=...]`.

**Explicit Limitations:**

- The code linearly scans the mapping list, suitable for a small lesson; large systems should index by `AliasKey`, version, and effective interval.
- ID comparison **is case-sensitive and preserves leading zeros**; if a contract specifies a different normalization rule, build a separate versioned and tested normalization step.
- If multiple VERIFIED mappings are active, country comparison returns UNKNOWN; simultaneously this is a **FAIL on the crosswalk quality rule** that must be recorded separately.
- The code assumes `canonicalCountries` is reliable at event time; real applications must use a registry **with effective periods**, rather than current attributes for historical events.
- Same-entity equivalence cannot be proven by matching names; identity resolution evidence is required.
- Every production result needs `rule_id`, `mapping_version`, `event_id`, `observed_at`, `severity`, `evidence_ref`, and disposition for traceability.

## 13. Pitfalls When Measuring and Normalizing Consistency

### 13.1. Merging IDs by Name and Email Instead of Approved Mappings

Two people sharing a name or using a shared support email can be merged into one customer. Erroneous auto-merging corrupts distinct customer counts, revenue, and data access permissions. Use similarity **to suggest verification**, never as sufficient evidence on its own.

### 13.2. Casting Source IDs to Numbers

Turning `'00042'` into `42` strips leading zeros. If the source treats the two strings as distinct, you just created a **collision**. Keep IDs as strings and apply normalization per contract.

### 13.3. Checking Only `COUNT(DISTINCT canonical_id)`

Two sources sharing a canonical ID is normal; sharing an ID does not indicate **invalid duplicate records**. To check uniqueness, specify the grain: one mapping per current source ID, one current-state row per canonical ID, or one occurrence per event ID?

### 13.4. Using `INNER JOIN` and Declaring 100% Consistency

Joining only events with VERIFIED mappings makes E5/E6/E7 **vanish**, and the PASS rate over the remainder fails to reflect pipeline resolution capability. Always report **mapping coverage, UNKNOWN, and FAIL** side by side.

### 13.5. Joining a Crosswalk with Overlapping Effective Intervals

An event matching two VERIFIED mappings produces **two rows** on a direct join. Downstream `COUNT(*)` or `SUM(amount)` will inflate event counts and revenue totals. Check overlaps beforehand, or aggregate mapping counts per event to flag `AMBIGUOUS_MAPPING`.

### 13.6. Using Current Canonical Attributes to Judge Past Data Wrong

A customer once registered in country A and later moved to B. If the current registry only shows B, comparing historical events against B creates **false mismatches**. You need an attribute source **by effective time** and rules for handling changes.

### 13.7. Treating Casing Differences as Errors Across All Sources

One source may define IDs as case-sensitive, another as case-insensitive. Applying `UPPER()` to all keys without a contract can **merge two distinct entities**.

### 13.8. Confusing Mapping Freshness with Consistency

A mapping not updated within 10 minutes may lack eligibility for attribute checks. The issue is **sync timeliness**, requiring update SLAs and re-evaluation past deadline—never mark an unapproved candidate mapping as PASS just to clear alerts.

### 13.9. Replacing NULLs with a Shared `"UNKNOWN"` Entity ID

If every record missing a customer gets `canonical_customer_id = 'UNKNOWN'`, the system lumps **thousands of unrelated entities** into one fake entity. You may use an **unresolved** label for bucket display, never as a canonical ID implying the same person/customer.

### 13.10. Fixing Mappings Without Tracking Published Reports

Editing a crosswalk affects **historical joins and metrics**, particularly customer revenue attribution and access controls. Recompute affected partitions, retain snapshots, and announce the revised version.

## 14. Designing Metrics, SLOs, and Alerts

A minimal metric catalog should include:

| Metric | Interpretation | Suggested Breakdown |
|---|---|---|
| `expected_source_ids` | Expected source IDs from manifest/registry | Date, system, tenant |
| `resolved_source_ids` | IDs with exactly one valid VERIFIED mapping at measurement time | Source, mapping age, version |
| `identity_resolution_coverage` | `resolved / expected` by logical key | Source × date × group |
| `unverified_mapping_count` | Mappings in DRAFT/pending approval | Owner, backlog age |
| `ambiguous_mapping_count` | Source IDs with multiple overlapping VERIFIED mappings | Source, effective period |
| `missing_canonical_reference_count` | VERIFIED mappings pointing to non-existent canonical IDs | Mapping version |
| `attribute_consistency_pass_rate` | PASS/(PASS+FAIL) among evaluated entities | Attribute, source, effective date |
| `unknown_attribute_count` | Missing canonical source, attribute, or unresolved ID | Reason code |
| `source_id_format_failures` | IDs violating format/namespace | Source, parser version |
| `merge_split_reconciliation_changes` | Entities/metrics modified by merge/split | Period, owner, version |
| `mapping_update_latency` | Time to update mapping after source ID change | Source system, batch |
| `unmapped_event_age_p95` | Age of events lacking an approved mapping | Source, severity |

### 14.1. Illustrative SLO and Hard Gate

An illustrative SLO can be set:

> Over a 30-day window, **at least 99.9% of eligible source IDs** must have exactly **one VERIFIED mapping** to an existing canonical customer before a 15-minute cutoff after event receipt.

This SLO must clarify:

- Whether timing is measured from `event_at`, `ingested_at`, or `mapping_approved_at`.
- That the denominator comes from **the expected source ID list**, not just successfully mapped IDs.
- Handling of cancelled IDs, test data, newly created mappings, and sources missing manifests.
- `PROVISIONAL / FINAL / CORRECTED` statuses, sync deadlines, and owners.
- That the measurement is **identity coverage**, not a proxy for **profile accuracy**.

For financial operations or sensitive personal data, add a **hard gate**: do not publish or act on a canonical ID if identity is not yet verified, even if the overall SLO is currently met.

### 14.2. Alerting by Root Cause Instead of One Overall Rate

- **Missing mappings:** new IDs lack aliases after a source schema change.
- **Ambiguous mappings:** same alias has two active canonical IDs.
- **Drop in one source:** connector changed namespace, turning most IDs UNKNOWN.
- **Spike in country discrepancies:** definition change or country-code ETL mapping change.
- **Merge/split spike:** identity resolution changes impacting historical reports.
- **SLO breach in a small source only:** global metric passes because large sources dominate; add guardrails per critical segment.

A source with **0 records** in a period is not necessarily 100% consistent. If the source was expected to be active yet lacks a manifest/heartbeat, mark **UNKNOWN_SOURCE_NOT_READY**; if there genuinely were no eligible entities, a zero-denominator rate is **NO_DATA**.

## 15. Operations: Handling Consistency Incidents with Clear Ownership

### 15.1. Investigation Workflow

1. **Verify scope:** which source, namespace, entity type, time window, and snapshot.
2. **Inspect inputs:** NULL/blank source IDs, malformed formats, dropped rows, leading zeros, casing, and possible schema changes.
3. **Inspect mappings:** existence, VERIFIED status, validity at event time, overlaps, and canonical references.
4. **Check semantic alignment of attributes:** registered country vs registered country, legal address vs legal address, same effective period.
5. **Assess evidence sources:** master records, mapping approval trails, merge/split events, and update history.
6. **Isolate downstream impact:** customer reports, entity counts, transactions, access permissions, and potentially affected partitions.
7. **Remediate by risk:** quarantine or hold publish, ask owner to approve mapping, fix the true source; never auto-merge customers by name.
8. **Replay and verify:** recompute affected keys, verify uniqueness/coverage/timeliness, store before/after versions, and close the incident with evidence.

### 15.2. Traceable Rule Result Template

~~~text
rule_id: DQ-CONSISTENCY-ID-01
rule_version: 2
source_system: BILLING
source_customer_id: 00043
event_id: E4
event_at: 2026-12-09T09:03:00+07:00
mapping_version: 2026-12-09-v1
canonical_customer_id: U1002
attribute_name: REGISTERED_COUNTRY
source_value: US
canonical_value: VN
evaluation_result: FAIL
reason_code: COUNTRY_MISMATCH
observed_at: 2026-12-10T02:00:00+07:00
severity: HIGH
disposition: HOLD_PUBLISH
owner: Customer Master Data Owner
~~~

The values and severity above are **illustrative**. In real systems, store references to records instead of writing sensitive data into unprotected logs.

### 15.3. Do Not Let Consistency Fixes Degrade Other Dimensions

- **Rekeying:** must not lose source keys and break event joins (completeness).
- **Alias merging:** must not wrongly collapse distinct customers (accuracy, uniqueness).
- **Quarantine:** unverified records must not disappear from coverage denominators.
- **Backfilling:** prevent replays from creating duplicate event records.
- **Pending mappings:** track backlog age and sync SLA (timeliness).
- **Attribute corrections:** must use authoritative sources, never alter merely to make two records "look alike."

## 16. Practice Exercises

### Scenario A — Identity Resolution and Attribute Comparison

Use the 7 events and crosswalk from Section 7.

**Questions:**

1. Are E1 and E2 duplicate events simply because both resolve to U1001?
2. What is the result for E4 when comparing registered country against U1002?
3. Do E5 and E7 share the same UNKNOWN reason? Can `c-001` be normalized to `C-001` to auto-PASS?
4. Why cannot E6 use the DRAFT mapping even though its display name resembles Sao Mai?
5. Compute the verified-mapping coverage, PASS rate among evaluated, and conservative PASS across all events.
6. If Billing's name is `CTY SAO MAI` and CRM's is `Công ty Sao Mai`, is that enough to prove mapping accuracy?

**Answers:**

1. **No.** Two different event IDs representing one canonical customer are permitted by the event grain.
2. **FAIL_COUNTRY_MISMATCH** under the shared `registered_country` rule, because Billing's `US` differs from canonical `VN`.
3. Both yield **UNKNOWN_MAPPING_MISSING** in the sample data itself, yet require different investigations: E5 lacks an alias; E7 differs in case from an existing alias. **Do not auto-change casing** unless the CRM contract permits it.
4. A DRAFT mapping is a candidate lacking approval and trustworthy evidence.
5. Verified mapping coverage **4/7 ≈ 57.14%**; PASS among evaluated **3/4 = 75%**; conservative PASS **3/7 ≈ 42.86%**.
6. **No.** Name similarity is only a candidate signal; mappings require authoritative identity evidence.

### Scenario B — Overlapping Effective Periods

Given mappings for the same alias `(CRM,C-009)`:

~~~text
A: -> U2001, valid_from = 2026-01-01, valid_to = 2026-10-01
B: -> U2002, valid_from = 2026-09-15, valid_to = NULL
~~~

Both mappings are VERIFIED.

**Questions:**

1. How many valid mappings does an event on 01/09/2026 have?
2. How many valid mappings does an event on 20/09/2026 have?
3. Under the half-open interval convention, which mapping does an event on 01/10/2026 belong to?
4. If the transaction table is joined directly with the crosswalk on 20/09, what can happen when computing `SUM(amount)`?
5. What is the appropriate handling before publishing?

**Answers:**

1. On 01/09, only mapping **A** is effective.
2. On 20/09, **two** VERIFIED mappings are simultaneously effective → **AMBIGUOUS**.
3. On 01/10, mapping A has expired (exclusive end boundary), so only mapping **B** remains effective.
4. The event may multiply into two rows, artificially inflating total amounts/counts.
5. Block use of ambiguous mappings, investigate rekey/merge/split cause, have the owner issue versioned interval fixes, and reconcile downstream.

### Scenario C — Computing Pipeline Metrics

In a period, the manifest expects 10,000 eligible source IDs. At cutoff:

~~~text
Exactly one VERIFIED mapping to existing canonical : 9,850
Overlapping VERIFIED mappings                      :    20
Unmapped                                           :   100
Unverified DRAFT mappings                          :    30
Total                                              : 10,000
~~~

Among the 9,850 resolved IDs, registered country checks produce 9,800 PASS, 30 FAIL, and 20 UNKNOWN due to missing attributes.

**Tasks:**

1. What is the identity resolution coverage?
2. What is the attribute pass rate among evaluated?
3. What is the verified PASS rate for both ID and attribute across **all source IDs**?
4. Can the SLO be reported as met merely because attribute pass among evaluated is high?
5. If the canonical registry is not yet final, can the 9,850 resolved IDs be officially declared accurate?

**Answers:**

- Identity resolution coverage = **9,850/10,000 = 98.5%**.
- Attribute pass among evaluated = **9,800/(9,800+30) ≈ 99.69%**.
- Overall verified PASS = **9,800/10,000 = 98%**.
- **No.** 150 IDs remain unresolved and 20 resolved IDs lack attributes; UNKNOWN/AMBIGUOUS buckets and SLO conditions must be reported.
- If the canonical source is not yet final, status should be **PROVISIONAL / UNKNOWN**, requiring verification of snapshot/registry and mapping version before publishing.

### Scenario D — Normalization and Business Semantics

A source system has two IDs **`00042`** and **`42`** belonging to two different customers. An ETL job casts both IDs to integers.

**Question:** Which dimensions are affected and what is the remediation?

**Answer:** This is a **lossy transformation destroying key distinctiveness**, creating downstream identity/consistency, uniqueness, and accuracy defects. Keep source IDs as strings, restore raw data, audit how many records collided, fix the transformation under contract, re-reconcile mappings, and issue versioned reports. Never infer two source IDs are identical merely because their numeric values match.

## 17. Implementation Checklist

- [ ] Clearly define **grain, namespace, source keys, and canonical IDs** for each entity type.
- [ ] Do not compare IDs across namespaces using string equality without mapping evidence.
- [ ] Maintain a **VERIFIED crosswalk**, owner, approval evidence, and DRAFT mapping policy.
- [ ] Include **valid_from/valid_to**, versions, and plans for merge, split, rekey, and reuse.
- [ ] Check that **an alias does not have multiple overlapping VERIFIED mappings** if the contract requires single-valuedness.
- [ ] Check that **the canonical reference exists**, not merely that the canonical ID string is non-NULL.
- [ ] Normalize IDs **per source**, without stripping leading zeros, hyphens, or changing case arbitrarily.
- [ ] If handling Unicode/locale, document rules and preserve raw values for traceability.
- [ ] Never use fuzzy name/email matching as sole identity proof.
- [ ] Compare attributes by **same semantics, same effective time, and same reference catalog version**.
- [ ] Count all **PASS, FAIL, UNKNOWN, NOT_APPLICABLE**, mapping coverage, and source denominators.
- [ ] Never let `INNER JOIN` drop unmapped IDs and produce a false PASS rate.
- [ ] Verify **cardinality and fan-out** on joins before computing counts/totals.
- [ ] Set SLOs/alerts by **source, date, critical segment, mapping age, and impact**.
- [ ] Maintain processes for **source fixes, approved mapping updates, idempotent backfills, and historical recomputation**.
- [ ] Never confuse **consistency with accuracy/uniqueness/completeness/timeliness**.
- [ ] Store check results with **rule version, mapping version, cutoff, and evidence reference**, respecting privacy.

## Key Takeaways

- **Identifiers carry meaning by namespace and grain**; two different IDs can refer to the same entity, while identical IDs in two sources can refer to two distinct entities.
- **Canonical IDs and verified crosswalks** enable cross-system consistency, yet require managing effective intervals, versioning, and merge/split/rekey events.
- **Representation normalization is not identity verification**: never strip leading zeros, alter casing, or merge by name just to boost match rates.
- When checking attributes, ensure **same entity, same semantics, and same point in time**; missing/ambiguous mappings yield UNKNOWN, while only evidenced violations yield FAIL.
- SQL and Java support checking, reconciliation, and monitoring; a reliable DATA_QUALITY system also requires **authoritative sources, ownership, explicit outcome states, reproducibility, and traceable remediation**.
