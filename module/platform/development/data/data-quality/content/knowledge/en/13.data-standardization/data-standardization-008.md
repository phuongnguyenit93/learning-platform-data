# Standardizing Code Sets and Mapping Synonymous Values

In a data platform, the exact same order status may arrive as `PAID`, `paid`, `da_thanh_toan`, `P`, or `10` depending on the source system. Aggregating directly on raw strings causes reports to treat them as **separate values**. Conversely, mechanically merging every similar-looking code can turn `DONE` into `PAID` even when another source uses `DONE` to mean **delivered**.

That is why **code-set standardization** and **synonym/value mapping** must rest on **governed semantics**, rather than uppercasing, trimming whitespace, or string substitution alone.

Within the **DATA_QUALITY** module, this lesson in the **Data Standardization** chapter teaches how to design canonical code catalogs, separate representational normalization from semantic mapping, structure mapping tables with **source scopes and effective periods**, detect unknown codes or conflicting mappings, measure coverage, and implement practices in **PostgreSQL/Java 17**. Done well, data becomes easier to evaluate for **completeness, validity, accuracy, consistency, uniqueness, and timeliness** while preserving raw evidence for investigation.

> **Foundational principle:** a value lacking a trustworthy mapping must be recorded as **unresolved**, never assigned an arbitrary canonical code just to make dashboards look nicer.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **source codes**, **canonical codes**, **display labels**, and **synonyms/aliases**.
2. Separate **representational normalization** from **semantic mapping**, understanding limits of lowercasing, trimming, Unicode normalization, and fuzzy matching.
3. Design a **canonical code catalog** and `source-to-canonical mapping` table with scope keys, owners, approval status, versions, and effective windows.
4. Classify inputs into `MAPPED`, `UNMAPPED`, `AMBIGUOUS`, `MISSING_RAW`, and `INACTIVE_MAPPING`.
5. Write PostgreSQL SQL detecting overlapping active mappings, resolving each record **without arbitrarily picking `MIN`/`MAX`**, and computing rates with clear denominators.
6. Implement the same logic in Java 17 retaining `raw_value`, `normalized_alias`, `canonical_code`, `mapping_id`, `rule_version`, and `reason_code`.
7. Build workflows for catalog updates, cutovers, unknown code triage, versioned replays/backfills, and monitoring without silently altering history.

## 2. Four Concepts That Must Not Be Conflated

| Concept | Meaning | Example |
|---|---|---|
| **Raw/source value** | Exact value sent by the source | `" PAID "`, `"P"`, `"10"` |
| **Normalized alias** | String cleaned per **published representation rules** | `" PAID "` → `"paid"` |
| **Canonical code** | Vendor-independent standard business code | `PAID` |
| **Display label** | User-facing text in a target language/locale | `"Đã thanh toán"` |

Relationship:

~~~mermaid
flowchart LR
    A["Raw value + source/context"] --> B["Versioned normalizer"]
    B --> C["Normalized alias"]
    C --> D["Mapping by source, attribute, time"]
    D --> E{"Exactly one active mapping?"}
    E -- "Yes" --> F["Canonical code + mapping_id"]
    E -- "No" --> G["UNKNOWN / REVIEW + reason"]
    F --> H["Standardized data table / metrics"]
    G --> I["Quarantine, triage, update catalog"]
~~~

**Identical spelling does not mean identical business meaning.** `"10"` may mean **paid** in POS, yet **processing** in another system. Mapping requires at least **`source_system` and `attribute_name`**, and sometimes `tenant_id`, `country`, `channel`, `workflow_version`, or `product_type`.

**Multiple aliases for one meaning is normal:** `"paid"`, `"da_thanh_toan"`, and `"P"` can all map to `PAID` when contracts confirm they are synonymous in their respective contexts. However, **one alias in the same context and effective period mapping to two different meanings** is ambiguity or a governance defect—never resolve it by picking one row at random.

### 2.1. Canonical Codes Differ from Display Labels

Display labels can evolve when copywriting changes or new languages are added:

| Stable Canonical Code | vi Label | en Label |
|---|---|---|
| `NEW` | Mới tạo | Created |
| `PAID` | Đã thanh toán | Paid |
| `SHIPPED` | Đã bàn giao vận chuyển | Shipped |
| `CANCELLED` | Đã hủy | Cancelled |

If UI copy changes `"Đã bàn giao vận chuyển"` to `"Đang vận chuyển"`, the canonical code **must not automatically change**. Only when business semantics truly change do you introduce a **definition version**, migration plan, and compatibility checks—not by editing display labels.

## 3. Designing the Right Canonical Code Set

A solid canonical code set requires clear **business definitions**, not merely a list of abbreviations.

### 3.1. Example Canonical Catalog for `order_status`

| `canonical_code` | Illustrative Definition | Must Not Be Conflated With |
|---|---|---|
| **NEW** | Order created, payment not yet confirmed | Paid |
| **PAID** | Payment confirmed per system contract | Settled with partner, if those are distinct milestones |
| **SHIPPED** | Handed over to shipping carrier | Delivered successfully to recipient |
| **CANCELLED** | Order cancelled per workflow | Refunded, if a separate refund workflow exists |

This code set is **illustrative**. Real businesses may need `DELIVERED`, `RETURNED`, `REFUNDED`, `SETTLED`, `PARTIALLY_SHIPPED`, etc. One canonical code should never merge distinct business milestones merely to keep fewer chart categories.

### 3.2. Governance Attributes Belonging in a Catalog

A catalog may contain:

| Field | Role |
|---|---|
| `attribute_name`, `canonical_code` | Identifies the code within a business domain |
| `semantic_definition` | Describes conditions when the code holds |
| `display_label_vi/en` | Presentation only; never used as keys |
| `code_set_version` | Version of code set and definitions |
| `introduced_at`, `deprecated_at` | Code lifecycle timestamps |
| `owner`, `approval_status` | Accountable team and sign-off status |
| `successor_code`, `migration_note` | Aids code transitions without auto-inferring conversions |

When deprecating a canonical code, ensure **historical data remains interpretable** under earlier catalog versions. Never delete codes from reference tables while published history still references them.

## 4. Two Transformation Layers: Representation and Semantics

### 4.1. Layer A: Representation Normalization

Permitted operations **when approved by contract**:

- **Trim** leading/trailing spaces.
- **Collapse** consecutive whitespace into one space.
- Convert casing under agreed locale/Unicode rules.
- Apply **Unicode NFC** so equivalent character encodings unify.
- Normalize separators like `_`, `-`, spaces **only when explicitly defined as equivalent**.
- Enforce storage types deliberately—e.g., code `"10"` remains a **string**, never an integer.

Examples:

| Raw | Permitted Representation Step | Normalized Alias |
|---|---|---|
| `" PAID "` | Trim + lower-case | `"paid"` |
| `"  new "` | Trim + lower-case | `"new"` |
| `"  In   Transit  "` | Collapse whitespace + lower-case | `"in transit"` |
| `"0010"` | Preserve verbatim as leading-zero ID | `"0010"` |
| `"Đã thanh toán"` | NFC + policy casefold | Governed Unicode alias |
| `"Đa thanh toán"` | **Never** auto-strip diacritics to merge | Investigate if unmapped |

**Never strip Vietnamese diacritics by default.** `ma`, `má`, `mã` are distinct words. Even in names, stripping accents merges distinct entities. In PostgreSQL, `lower()` and Unicode comparisons depend on database collation; when SQL and Java must agree, maintain **shared Unicode test suites and normalizer versions**.

### 4.2. Layer B: Semantic Mapping

Once representation is stable, resolve the governed relation:

\[
(\text{source},\text{attribute},\text{context},\text{alias},\text{valid time})
\longrightarrow\text{canonical code}
\]

Examples:

| `source_system` | Normalized Alias | `canonical_code` | Reason |
|---|---|---|---|
| WEB | `paid` | PAID | WEB defines it as payment confirmation |
| WEB | `da_thanh_toan` | PAID | Slug alias carrying identical meaning in WEB |
| ERP | `p` | PAID | Per ERP docs while this code was active |
| POS | `10` | PAID | POS defines `10` as paid status |
| WEB | `dang_giao` | SHIPPED | Under WEB contract, means handed over to carrier |
| WEB | `da_giao` | **Unmapped** | Likely means delivered; not synonymous with SHIPPED |

Representation normalization is a **syntactic** string transform. Semantic mapping is an **evidenced, authorized business decision**. Never use regex heuristics or fuzzy similarity to silently assume two codes mean the same thing.

### 4.3. Never Auto-Default to `OTHER` or `UNKNOWN`

If `"99"` is absent from the mapping table, at least three explanations exist:

1. The source added a new code without notice.
2. The source sent corrupt data or an invalid code.
3. The code is real, yet the DATA_QUALITY catalog is outdated.

Mapping everything missing to `OTHER` masks all three. Only if business rules **explicitly define a canonical `OTHER` code** should an **approved mapping rule** emit it; never treat `OTHER` as a catch-all bin for unknowns.

Separate `canonical_code = NULL` with `resolution_status = UNMAPPED` for unresolved inputs. That is **distinct** from `canonical_code = 'UNKNOWN'` when `UNKNOWN` is an explicitly defined catalog code.

## 5. Mapping Contracts Require Scope and Effective Time

A mapping row must be more than `raw_value → canonical_code`. Example contract fields:

| Field | Example | Meaning |
|---|---|---|
| `mapping_id` | `ERP-P-v1` | Rule identifier |
| `source_system` | `ERP` | Does not leak into WEB/POS |
| `attribute_name` | `order_status` | Prevents confusing status `P` with payment method `P` |
| `tenant/channel/context` | Domain-dependent | Added whenever meaning varies by context |
| `alias_norm` | `p` | Output of versioned normalizer |
| `canonical_code` | `PAID` | Foreign key to catalog |
| `valid_from`, `valid_to` | `[Dec 01, Dec 08)` | Applicable business-date window |
| `approved_at`, `approval_status` | `APPROVED` | Proves official authorization |
| `published_at` | When mapping went live | Reproduces mapping snapshot as-of a point in time |
| `mapping_version`, `normalization_version` | `v1` | Enables comparison and replay |
| `owner`, `evidence_ref`, `change_reason` | Data steward, source contract | Explains why the alias carries that meaning |

### 5.1. Effective Windows Differ from Publication Time

Suppose ERP mapped `P → PAID` **before Dec 08**, then switched to `PY → PAID` starting **Dec 08**.

| ERP Alias | Canonical | `valid_from` | `valid_to` |
|---|---|---|---|
| `p` | PAID | Dec 01 | Dec 08 (exclusive) |
| `py` | PAID | Dec 08 | NULL (open-ended) |

An ERP record from **Dec 07** with `P` maps to PAID. A record from **Dec 09** still sending `P` **has no active mapping**, so flag `INACTIVE_MAPPING` and inspect source/migration. Never reuse expired mappings across all dates.

Meanwhile, a mapping **published on Dec 10 with `valid_from` Dec 01** can retroactively re-evaluate data, yet **must not appear in a simulated Dec 09 snapshot** when it did not yet exist in the system. Reproducing history requires both **valid time** and **system/published time**.

### 5.2. An Active Alias Must Resolve Uniquely

For a given `source_system`, `attribute_name`, `alias_norm`, and context, at any timestamp there must never be:

- Two active `APPROVED` mappings pointing to **two different canonical codes**; or
- Two overlapping `APPROVED` mapping rows with identical targets, preventing unique **`mapping_id`** selection.

Both must be caught by governance rules. If business rules genuinely map one alias to multiple standard labels, define a **multi-label mapping** separate from this lesson's **single-value mapping**, ensuring downstream consumers handle cardinality properly.

## 6. End-to-End Dataset: 15 Statuses from WEB, ERP, and POS

Suppose we standardize `order_status` into **NEW, PAID, SHIPPED, CANCELLED**. Business dates are already resolved in the event timezone.

### 6.1. Governed Aliases

| Source | `alias_norm` | Canonical | Effective Window |
|---|---|---|---|
| WEB | `new` | NEW | From Dec 01 |
| WEB | `da_thanh_toan` | PAID | From Dec 01 |
| WEB | `paid` | PAID | From Dec 01 |
| WEB | `dang_giao` | SHIPPED | From Dec 01 |
| WEB | `da_huy` | CANCELLED | From Dec 01 |
| ERP | `n` | NEW | From Dec 01 |
| ERP | `p` | PAID | **[Dec 01, Dec 08)** |
| ERP | `py` | PAID | From Dec 08 |
| ERP | `s` | SHIPPED | From Dec 01 |
| ERP | `x` | CANCELLED | From Dec 01 |
| ERP | `done` | PAID | From Dec 01, **conflicting** |
| ERP | `done` | SHIPPED | From Dec 01, **conflicting** |
| POS | `00` | NEW | From Dec 01 |
| POS | `10` | PAID | From Dec 01 |
| POS | `90` | CANCELLED | From Dec 01 |

The two `ERP/done` rows are intentionally **both marked APPROVED in this flawed dataset to practice detection**. A proper mapping publishing gate should block both rows from coexisting as active rules.

### 6.2. Fifteen Observations to Standardize

| ID | Source | Raw Status | `business_date` | Resolution | Canonical |
|---|---|---|---|---|---|
| **R01** | WEB | `" new "` | Dec 09 | MAPPED | NEW |
| **R02** | WEB | `"da_thanh_toan"` | Dec 09 | MAPPED | PAID |
| **R03** | ERP | `"P"` | **Dec 07** | MAPPED | PAID |
| **R04** | ERP | `"S"` | Dec 09 | MAPPED | SHIPPED |
| **R05** | POS | `"10"` | Dec 09 | MAPPED | PAID |
| **R06** | WEB | `"dang_giao"` | Dec 09 | MAPPED | SHIPPED |
| **R07** | ERP | `"X"` | Dec 09 | MAPPED | CANCELLED |
| **R08** | WEB | `"da_huy"` | Dec 09 | MAPPED | CANCELLED |
| **R09** | POS | `"99"` | Dec 09 | **UNMAPPED** | NULL |
| **R10** | ERP | `"DONE"` | Dec 09 | **AMBIGUOUS** | NULL |
| **R11** | WEB | `"  "` | Dec 09 | **MISSING_RAW** | NULL |
| **R12** | ERP | `"P"` | **Dec 09** | **INACTIVE_MAPPING** | NULL |
| **R13** | WEB | `"PAID"` | Dec 09 | MAPPED | PAID |
| **R14** | WEB | `"da_giao"` | Dec 09 | **UNMAPPED** | NULL |
| **R15** | ERP | `"PY"` | Dec 09 | MAPPED | PAID |

**Key manual verifications:**

- R01 and R13 differ from existing aliases only in **casing/whitespace**; the normalizer handles them.
- R03 and R12 share raw `P` yet have **different business dates**. R03 matches an active mapping; R12 must not fall back to the expired rule.
- R10 reflects a **contradiction inside mapping rules**, not permission to randomly pick PAID or SHIPPED.
- R11 lacks meaningful input for the normalizer: this is a **completeness/required-value FAIL**; canonical assignment halts and logs missing input.
- R14 `da_giao` does not mean `dang_giao`. It likely requires canonical **DELIVERED**, absent from the sample catalog.

### 6.3. Profiling and KPI Results

| Metric | Value | Formula |
|---|---:|---|
| Total applicable observations | **15** | Input row count |
| Observations with raw after trim | **14** | 15 − 1 MISSING_RAW |
| Uniquely mapped | **10** | MAPPED rows |
| Lacking alias | **2** | R09 and R14 |
| Ambiguous mapping | **1** | R10 |
| Alias exists yet expired | **1** | R12 |
| Missing raw | **1** | R11 |
| **Raw-value availability** | **93.33%** | 14/15 |
| **Mapping success on eligible raw** | **71.43%** | 10/14 |
| **End-to-end canonical coverage** | **66.67%** | 10/15 |
| **Unresolved among non-empty raw** | **28.57%** | (2+1+1)/14 |

Never label this `standardization_accuracy = 71.43%` without **ground-truth/reference data verifying the 10 mappings are semantically right**. This rate measures **coverage/resolution success**, not accuracy.

A mapping can **match 100% lexically** yet be semantically wrong—such as mapping `da_giao` to SHIPPED. That inflates coverage while **lowering accuracy**. In DATA_QUALITY, good metrics measure **completion** and **semantic trustworthiness** separately.

## 7. Standardization Workflow and Outcome Classification

A processing flow may include:

~~~mermaid
flowchart TD
    A["Raw input + source + attribute + business_date"] --> B{"Meaningful raw present?"}
    B -- "No" --> M["MISSING_RAW + completeness finding"]
    B -- "Yes" --> C["Normalizer per policy/version"]
    C --> D["Lookup mapping for source/attribute/context"]
    D --> E["Filter APPROVED + valid time + snapshot"]
    E --> F{"Active mapping count?"}
    F -- "0; alias never existed" --> U["UNMAPPED + review"]
    F -- "0; alias existed before" --> X["INACTIVE_MAPPING + review"]
    F -- ">1" --> V["AMBIGUOUS + governance incident"]
    F -- "1" --> G["Verify canonical in catalog"]
    G --> H["MAPPED + canonical + mapping_id"]
    M --> Z["Store raw/normalized/result/lineage"]
    U --> Z
    X --> Z
    V --> Z
    H --> Z
    Z --> I["Metrics, quarantine & mapping improvements"]
~~~

**Two shortcuts to avoid:**

1. Never `COALESCE(canonical_code,'OTHER')` unless an approved business rule explicitly defines `OTHER`.
2. Never pick `MIN(canonical_code)`, `MAX(updated_at)`, or `LIMIT 1` when multiple active mappings match. That is **arbitrary selection**, not semantic resolution.

Store `resolution_status` independently of `dq_outcome`: R11 has `resolution_status=MISSING_RAW` and `completeness_outcome=FAIL`; R09 has `resolution_status=UNMAPPED` and `canonical_resolution_outcome=UNKNOWN`. This prevents misclassifying every rule gap as a **confirmed source business error**.

## 8. PostgreSQL: Illustrative Catalog and Mapping Tables

The SQL below creates **TEMP tables within one PostgreSQL session**. Do not apply directly to production; the dataset intentionally includes **two conflicting mappings** to demonstrate pre-publication detection.

Here `business_date` is a **`DATE` in `Asia/Ho_Chi_Minh` already aligned by source and pipeline**. All effective windows are `[valid_from,valid_to)`. Illustrative aliases use ASCII characters so SQL `lower()` avoids cross-environment Unicode casing differences. Production Vietnamese accented data must test NFC/collation per contract.

~~~sql
CREATE TEMP TABLE dq_demo_canonical_codes (
    attribute_name TEXT NOT NULL,
    canonical_code TEXT NOT NULL,
    meaning_vi TEXT NOT NULL,
    PRIMARY KEY (attribute_name, canonical_code)
);

INSERT INTO dq_demo_canonical_codes
    (attribute_name,canonical_code,meaning_vi)
VALUES
('order_status','NEW','Mới tạo'),
('order_status','PAID','Đã xác nhận thanh toán'),
('order_status','SHIPPED','Đã bàn giao vận chuyển'),
('order_status','CANCELLED','Đã hủy');

CREATE TEMP TABLE dq_demo_alias_maps (
    mapping_id TEXT PRIMARY KEY,
    source_system TEXT NOT NULL,
    attribute_name TEXT NOT NULL,
    alias_norm TEXT NOT NULL,
    canonical_code TEXT NOT NULL,
    valid_from DATE NOT NULL,
    valid_to DATE,
    approval_status TEXT NOT NULL DEFAULT 'APPROVED',
    CHECK (valid_to IS NULL OR valid_to > valid_from),
    CHECK (approval_status IN ('APPROVED','DRAFT','REVOKED')),
    FOREIGN KEY (attribute_name, canonical_code)
        REFERENCES dq_demo_canonical_codes
            (attribute_name, canonical_code)
);

INSERT INTO dq_demo_alias_maps
    (mapping_id,source_system,attribute_name,
     alias_norm,canonical_code,valid_from,valid_to)
VALUES
('M01','WEB','order_status','new','NEW','2026-12-01',NULL),
('M02','WEB','order_status','da_thanh_toan','PAID','2026-12-01',NULL),
('M03','WEB','order_status','paid','PAID','2026-12-01',NULL),
('M04','WEB','order_status','dang_giao','SHIPPED','2026-12-01',NULL),
('M05','WEB','order_status','da_huy','CANCELLED','2026-12-01',NULL),

('M06','ERP','order_status','n','NEW','2026-12-01',NULL),
('M07','ERP','order_status','p','PAID','2026-12-01','2026-12-08'),
('M08','ERP','order_status','py','PAID','2026-12-08',NULL),
('M09','ERP','order_status','s','SHIPPED','2026-12-01',NULL),
('M10','ERP','order_status','x','CANCELLED','2026-12-01',NULL),
('M11','ERP','order_status','done','PAID','2026-12-01',NULL),
('M12','ERP','order_status','done','SHIPPED','2026-12-01',NULL),

('M13','POS','order_status','00','NEW','2026-12-01',NULL),
('M14','POS','order_status','10','PAID','2026-12-01',NULL),
('M15','POS','order_status','90','CANCELLED','2026-12-01',NULL);

CREATE TEMP TABLE dq_demo_status_events (
    record_id TEXT PRIMARY KEY,
    source_system TEXT NOT NULL,
    raw_status TEXT,
    business_date DATE NOT NULL
);

INSERT INTO dq_demo_status_events
    (record_id,source_system,raw_status,business_date)
VALUES
('R01','WEB',' new ','2026-12-09'),
('R02','WEB','da_thanh_toan','2026-12-09'),
('R03','ERP','P','2026-12-07'),
('R04','ERP','S','2026-12-09'),
('R05','POS','10','2026-12-09'),
('R06','WEB','dang_giao','2026-12-09'),
('R07','ERP','X','2026-12-09'),
('R08','WEB','da_huy','2026-12-09'),
('R09','POS','99','2026-12-09'),
('R10','ERP','DONE','2026-12-09'),
('R11','WEB','  ','2026-12-09'),
('R12','ERP','P','2026-12-09'),
('R13','WEB','PAID','2026-12-09'),
('R14','WEB','da_giao','2026-12-09'),
('R15','ERP','PY','2026-12-09');
~~~

**The catalog enforces validity constraints, not semantic accuracy.** Foreign keys ensure mappings point only to declared canonical codes; they do not prove `"done"` truly means PAID or SHIPPED. Semantic mapping approval requires **business owners and source evidence**.

## 9. PostgreSQL: Resolving Each Record Without Random Selection

This approach uses `LEFT JOIN LATERAL` aggregating over scoped mappings. Every input record produces **one result row**, even when aliases are unmapped, expired, or ambiguous.

Rules:

1. Trim, collapse consecutive spaces, and lowercase.
2. Count all `APPROVED` mappings defined for the alias in that source/attribute scope.
3. Count `APPROVED` mappings **active on `business_date`**.
4. Return a canonical code only when **active mappings equal exactly one**.

~~~sql
CREATE TEMP VIEW dq_demo_resolution AS
WITH normalized AS (
    SELECT
        r.*,
        CASE
            WHEN NULLIF(btrim(raw_status), '') IS NULL THEN NULL
            ELSE lower(
                regexp_replace(
                    btrim(raw_status), '[[:space:]]+', ' ', 'g'
                )
            )
        END AS alias_norm
    FROM dq_demo_status_events AS r
),
resolved AS (
    SELECT
        n.*,
        m.approved_definitions,
        m.active_mappings,
        m.only_canonical_candidate,
        m.only_mapping_candidate
    FROM normalized AS n
    LEFT JOIN LATERAL (
        SELECT
            COUNT(*) FILTER (
                WHERE approval_status = 'APPROVED'
            ) AS approved_definitions,
            COUNT(*) FILTER (
                WHERE approval_status = 'APPROVED'
                  AND n.business_date >= valid_from
                  AND (valid_to IS NULL
                       OR n.business_date < valid_to)
            ) AS active_mappings,
            MIN(canonical_code) FILTER (
                WHERE approval_status = 'APPROVED'
                  AND n.business_date >= valid_from
                  AND (valid_to IS NULL
                       OR n.business_date < valid_to)
            ) AS only_canonical_candidate,
            MIN(mapping_id) FILTER (
                WHERE approval_status = 'APPROVED'
                  AND n.business_date >= valid_from
                  AND (valid_to IS NULL
                       OR n.business_date < valid_to)
            ) AS only_mapping_candidate
        FROM dq_demo_alias_maps AS a
        WHERE a.source_system = n.source_system
          AND a.attribute_name = 'order_status'
          AND a.alias_norm = n.alias_norm
    ) AS m ON TRUE
)
SELECT
    record_id, source_system, raw_status, alias_norm,
    business_date, approved_definitions, active_mappings,
    CASE WHEN active_mappings = 1
         THEN only_canonical_candidate
         ELSE NULL
    END AS canonical_code,
    CASE WHEN active_mappings = 1
         THEN only_mapping_candidate
         ELSE NULL
    END AS mapping_id,
    CASE
        WHEN alias_norm IS NULL THEN 'MISSING_RAW'
        WHEN active_mappings > 1 THEN 'AMBIGUOUS'
        WHEN active_mappings = 1 THEN 'MAPPED'
        WHEN approved_definitions > 0 THEN 'INACTIVE_MAPPING'
        ELSE 'UNMAPPED'
    END AS resolution_status
FROM resolved;

SELECT
    record_id, alias_norm,
    active_mappings, canonical_code, mapping_id,
    resolution_status
FROM dq_demo_resolution
ORDER BY record_id;
~~~

Expected output:

| record_id | alias_norm | active_mappings | canonical_code | mapping_id | resolution_status |
|---|---|---:|---|---|---|
| R01 | new | 1 | NEW | M01 | MAPPED |
| R02 | da_thanh_toan | 1 | PAID | M02 | MAPPED |
| R03 | p | 1 | PAID | M07 | MAPPED |
| R04 | s | 1 | SHIPPED | M09 | MAPPED |
| R05 | 10 | 1 | PAID | M14 | MAPPED |
| R06 | dang_giao | 1 | SHIPPED | M04 | MAPPED |
| R07 | x | 1 | CANCELLED | M10 | MAPPED |
| R08 | da_huy | 1 | CANCELLED | M05 | MAPPED |
| R09 | 99 | 0 | NULL | NULL | UNMAPPED |
| R10 | done | **2** | NULL | NULL | AMBIGUOUS |
| R11 | NULL | 0 | NULL | NULL | MISSING_RAW |
| R12 | p | **0** | NULL | NULL | INACTIVE_MAPPING |
| R13 | paid | 1 | PAID | M03 | MAPPED |
| R14 | da_giao | 0 | NULL | NULL | UNMAPPED |
| R15 | py | 1 | PAID | M08 | MAPPED |

**Why is `MIN(canonical_code)` safe here?** `MIN` extracts the value **only after** checking `active_mappings = 1`, meaning the group holds **one** valid row. When two active rows exist, `CASE` strictly emits NULL. Calling `MIN` without checking the count would turn R10 into PAID and mask the mapping conflict.

**Why isn't R12 `UNMAPPED`?** The rule table holds an approved definition for `p`, yet the old mapping expired on Dec 08 while the business date is Dec 09. It is **`INACTIVE_MAPPING`**, a clear signal that the source missed the cutover.

**Scope limitation:** the sample SQL evaluates `business_date` against the mapping catalog as a **single runtime snapshot**. Production reproducibility also requires filtering mappings by **`published_at <= evaluated_at`** and snapshot/version, not just effective dates. If a source changes alias meanings intra-day, use `timestamptz` with minute/second bounds.

### 9.1. KPI Query

Using the `dq_demo_resolution` view just created:

~~~sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (
        WHERE alias_norm IS NOT NULL
    ) AS raw_eligible_rows,
    COUNT(*) FILTER (
        WHERE resolution_status = 'MAPPED'
    ) AS mapped_rows,
    COUNT(*) FILTER (
        WHERE resolution_status = 'UNMAPPED'
    ) AS unmapped_rows,
    COUNT(*) FILTER (
        WHERE resolution_status = 'AMBIGUOUS'
    ) AS ambiguous_rows,
    COUNT(*) FILTER (
        WHERE resolution_status = 'INACTIVE_MAPPING'
    ) AS inactive_rows,
    COUNT(*) FILTER (
        WHERE resolution_status = 'MISSING_RAW'
    ) AS missing_raw_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE alias_norm IS NOT NULL
        ) / NULLIF(COUNT(*), 0), 2
    ) AS raw_availability_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE resolution_status = 'MAPPED'
        ) / NULLIF(COUNT(*) FILTER (
            WHERE alias_norm IS NOT NULL
        ), 0), 2
    ) AS mapping_success_on_eligible_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE resolution_status = 'MAPPED'
        ) / NULLIF(COUNT(*), 0), 2
    ) AS end_to_end_coverage_pct
FROM dq_demo_resolution;
~~~

Result:

| total_rows | raw_eligible_rows | mapped_rows | unmapped_rows | ambiguous_rows | inactive_rows | missing_raw_rows | raw_availability_pct | mapping_success_on_eligible_pct | end_to_end_coverage_pct |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 15 | 14 | 10 | 2 | 1 | 1 | 1 | 93.33 | 71.43 | 66.67 |

**Never hide unmapped rows by dropping them from the denominator.** Mapping success on eligible raw is 10/14, while **end-to-end coverage across all inputs** is 10/15. Both metrics matter for diagnosing whether issues stem from **missing raw** or **missing/bad mappings**.

## 10. PostgreSQL: Detecting and Preventing Mapping Conflicts

A mapping table may hold **multiple rows for one alias** provided they apply across **non-overlapping windows**. What must be caught are two `APPROVED` rows sharing `(source_system,attribute_name,alias_norm)` with **overlapping effective periods**.

~~~sql
SELECT
    a.source_system, a.attribute_name, a.alias_norm,
    a.mapping_id AS left_mapping_id,
    a.canonical_code AS left_code,
    b.mapping_id AS right_mapping_id,
    b.canonical_code AS right_code,
    daterange(a.valid_from, a.valid_to, '[)')
      * daterange(b.valid_from, b.valid_to, '[)')
        AS overlapping_effective_dates
FROM dq_demo_alias_maps AS a
JOIN dq_demo_alias_maps AS b
  ON a.source_system = b.source_system
 AND a.attribute_name = b.attribute_name
 AND a.alias_norm = b.alias_norm
 AND a.mapping_id < b.mapping_id
 AND a.approval_status = 'APPROVED'
 AND b.approval_status = 'APPROVED'
 AND daterange(a.valid_from, a.valid_to, '[)')
       && daterange(b.valid_from, b.valid_to, '[)')
ORDER BY a.source_system, a.alias_norm;
~~~

The query surfaces pair **M11/M12** for `ERP/order_status/done`, pointing to `PAID` and `SHIPPED`, overlapping across `[2026-12-01, +∞)` under half-open upper bounds.

### 10.1. Preventing Conflicts Upon Mapping Approval

On a **cleaned** mapping table, enforce an exclusion constraint using `btree_gist` for `TEXT` equality inside GiST:

~~~sql
-- Illustrative: do not run on the demo table while M11/M12 still conflict.
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE dq_protected_alias_maps (
    mapping_id TEXT PRIMARY KEY,
    source_system TEXT NOT NULL,
    attribute_name TEXT NOT NULL,
    alias_norm TEXT NOT NULL,
    canonical_code TEXT NOT NULL,
    valid_from DATE NOT NULL,
    valid_to DATE,
    approval_status TEXT NOT NULL,
    CHECK (valid_to IS NULL OR valid_to > valid_from),
    CHECK (approval_status IN ('APPROVED','DRAFT','REVOKED')),
    EXCLUDE USING gist (
        source_system WITH =,
        attribute_name WITH =,
        alias_norm WITH =,
        daterange(valid_from, valid_to, '[)') WITH &&
    ) WHERE (approval_status = 'APPROVED')
);
~~~

**Meaning:** within any `(source_system, attribute_name, alias_norm)`, two `APPROVED` rules **cannot overlap in effective time**, even if they point to the same canonical code. `DRAFT` rules may be saved for review, yet remain excluded from production resolution until approved.

Never apply this exact constraint mechanically if mappings depend on **tenant, channel, country, `workflow_version`, or product type**. Include every dimension determining **meaning** in the constraint key and represent scopes cleanly; otherwise the constraint either **blocks valid mappings or misses real conflicts**.

### 10.2. Catalog and Schema Checks

Prior to approving a mapping:

- `canonical_code` must exist in the catalog for the **exact attribute/domain**.
- Is the code **deprecated**? If so, is it allowed for this period?
- Does the source contract define that alias?
- Does the alias conflict with another active mapping in the same scope?
- Are `valid_from/to` bounds valid?
- Does the canonicalization policy collapse **two semantically distinct raw strings into one alias**?
- Will the change alter previously published reports?

**Database constraints protect rule structure; data stewards verify meaning.** Both complement each other and neither replaces the other.

## 11. Java 17: Identical Explainable Standardization Logic

This Java 17 snippet stores the mapping list, filters by **source/attribute + effective date**, counts active matches, and only then picks the code. It runs on the exact **15 observations** and mappings from Section 6.

Java uses `Normalizer.Form.NFC`, `Locale.ROOT`, and Unicode whitespace regex. On ASCII aliases, results match PostgreSQL; in production, run **conformance tests** for accented Vietnamese across both runtimes.

~~~java
import java.text.Normalizer;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public final class CanonicalCodeMapping {
    enum State {
        MAPPED, UNMAPPED, AMBIGUOUS,
        MISSING_RAW, INACTIVE_MAPPING
    }

    record Observation(
        String id, String source, String raw,
        LocalDate businessDate
    ) {}

    record AliasMapping(
        String id, String source, String attribute,
        String alias, String canonical,
        LocalDate from, LocalDate toExclusive,
        boolean approved
    ) {}

    record Resolution(
        State state, String normalizedAlias,
        String canonical, String mappingId
    ) {}

    static final LocalDate FROM =
        LocalDate.of(2026, 12, 1);
    static final LocalDate CUTOVER =
        LocalDate.of(2026, 12, 8);
    static final LocalDate D07 =
        LocalDate.of(2026, 12, 7);
    static final LocalDate D09 =
        LocalDate.of(2026, 12, 9);

    static final Set<String> CANONICAL = Set.of(
        "NEW", "PAID", "SHIPPED", "CANCELLED"
    );

    static String normalize(String raw) {
        if (raw == null) return null;
        String nfc = Normalizer.normalize(
            raw, Normalizer.Form.NFC);
        String clean = nfc.strip()
            .replaceAll("(?U)\\s+", " ")
            .toLowerCase(Locale.ROOT);
        return clean.isEmpty() ? null : clean;
    }

    static AliasMapping map(
        String id, String source, String alias,
        String code, LocalDate from, LocalDate to
    ) {
        return new AliasMapping(
            id, source, "order_status", alias,
            code, from, to, true);
    }

    static Observation event(
        String id, String source, String raw,
        LocalDate date
    ) {
        return new Observation(id, source, raw, date);
    }

    static boolean active(
        AliasMapping mapping, LocalDate at
    ) {
        return !at.isBefore(mapping.from())
            && (mapping.toExclusive() == null
                || at.isBefore(mapping.toExclusive()));
    }

    static Resolution resolve(
        Observation obs, List<AliasMapping> mappings
    ) {
        String alias = normalize(obs.raw());
        if (alias == null) {
            return new Resolution(
                State.MISSING_RAW, null, null, null);
        }

        List<AliasMapping> defined = mappings.stream()
            .filter(AliasMapping::approved)
            .filter(m -> m.source().equals(obs.source()))
            .filter(m -> m.attribute().equals("order_status"))
            .filter(m -> m.alias().equals(alias))
            .toList();

        List<AliasMapping> eligible = defined.stream()
            .filter(m -> active(m, obs.businessDate()))
            .toList();

        if (eligible.size() > 1) {
            return new Resolution(
                State.AMBIGUOUS, alias, null, null);
        }
        if (eligible.isEmpty()) {
            State state = defined.isEmpty()
                ? State.UNMAPPED : State.INACTIVE_MAPPING;
            return new Resolution(state, alias, null, null);
        }

        AliasMapping chosen = eligible.get(0);
        if (!CANONICAL.contains(chosen.canonical())) {
            throw new IllegalStateException(
                "Mapping references invalid canonical code: "
                + chosen.id());
        }
        return new Resolution(
            State.MAPPED, alias,
            chosen.canonical(), chosen.id());
    }

    public static void main(String[] args) {
        List<AliasMapping> mappings = List.of(
            map("M01","WEB","new","NEW",FROM,null),
            map("M02","WEB","da_thanh_toan","PAID",FROM,null),
            map("M03","WEB","paid","PAID",FROM,null),
            map("M04","WEB","dang_giao","SHIPPED",FROM,null),
            map("M05","WEB","da_huy","CANCELLED",FROM,null),

            map("M06","ERP","n","NEW",FROM,null),
            map("M07","ERP","p","PAID",FROM,CUTOVER),
            map("M08","ERP","py","PAID",CUTOVER,null),
            map("M09","ERP","s","SHIPPED",FROM,null),
            map("M10","ERP","x","CANCELLED",FROM,null),
            map("M11","ERP","done","PAID",FROM,null),
            map("M12","ERP","done","SHIPPED",FROM,null),

            map("M13","POS","00","NEW",FROM,null),
            map("M14","POS","10","PAID",FROM,null),
            map("M15","POS","90","CANCELLED",FROM,null)
        );

        List<Observation> input = List.of(
            event("R01","WEB"," new ",D09),
            event("R02","WEB","da_thanh_toan",D09),
            event("R03","ERP","P",D07),
            event("R04","ERP","S",D09),
            event("R05","POS","10",D09),
            event("R06","WEB","dang_giao",D09),
            event("R07","ERP","X",D09),
            event("R08","WEB","da_huy",D09),
            event("R09","POS","99",D09),
            event("R10","ERP","DONE",D09),
            event("R11","WEB","  ",D09),
            event("R12","ERP","P",D09),
            event("R13","WEB","PAID",D09),
            event("R14","WEB","da_giao",D09),
            event("R15","ERP","PY",D09)
        );

        Map<State, Integer> counts = new EnumMap<>(State.class);
        int rawEligible = 0;
        for (Observation obs : input) {
            Resolution result = resolve(obs, mappings);
            counts.merge(result.state(), 1, Integer::sum);
            if (result.normalizedAlias() != null) rawEligible++;
            System.out.printf(
                "%s alias=%s status=%s canonical=%s mapping=%s%n",
                obs.id(), result.normalizedAlias(),
                result.state(), result.canonical(), result.mappingId());
        }

        int mapped = counts.getOrDefault(State.MAPPED, 0);
        double rawAvailability =
            100.0 * rawEligible / input.size();
        double mappingCoverage = rawEligible == 0
            ? Double.NaN : 100.0 * mapped / rawEligible;
        double endToEnd = 100.0 * mapped / input.size();

        System.out.printf(Locale.ROOT,
            "total=%d raw_eligible=%d mapped=%d "
            + "unmapped=%d ambiguous=%d inactive=%d missing=%d%n",
            input.size(), rawEligible, mapped,
            counts.getOrDefault(State.UNMAPPED, 0),
            counts.getOrDefault(State.AMBIGUOUS, 0),
            counts.getOrDefault(State.INACTIVE_MAPPING, 0),
            counts.getOrDefault(State.MISSING_RAW, 0));
        System.out.printf(Locale.ROOT,
            "raw_availability=%.2f%% "
            + "mapping_coverage=%.2f%% end_to_end=%.2f%%%n",
            rawAvailability, mappingCoverage, endToEnd);
    }
}
~~~

Summary output:

~~~text
R01 alias=new status=MAPPED canonical=NEW mapping=M01
R03 alias=p status=MAPPED canonical=PAID mapping=M07
R09 alias=99 status=UNMAPPED canonical=null mapping=null
R10 alias=done status=AMBIGUOUS canonical=null mapping=null
R11 alias=null status=MISSING_RAW canonical=null mapping=null
R12 alias=p status=INACTIVE_MAPPING canonical=null mapping=null
R13 alias=paid status=MAPPED canonical=PAID mapping=M03
R14 alias=da_giao status=UNMAPPED canonical=null mapping=null
R15 alias=py status=MAPPED canonical=PAID mapping=M08
total=15 raw_eligible=14 mapped=10 unmapped=2 ambiguous=1 inactive=1 missing=1
raw_availability=93.33% mapping_coverage=71.43% end_to_end=66.67%
~~~

### 11.1. Limitations and Production Extensions

- The example uses `LocalDate` because effective windows follow **business dates**. If a source rotates codes at 13:30, use `Instant`/`OffsetDateTime` with half-open timestamp intervals.
- Java and PostgreSQL can diverge on **Unicode lowercasing**, diacritic normalization, `NBSP`, or special whitespace. Maintain **golden test vectors** and an approved normalizer rather than trusting `lower()` to match across runtimes.
- The demo scans all mappings in a list; production should **validate the catalog before publishing** and index by `(source,attribute,alias)` instead of scanning every rule per event.
- `published_at` and approval history are omitted in the sample code: production must fetch the **exact mapping snapshot present at `evaluated_at`**. A rule added tomorrow must not rewrite yesterday's results automatically.
- Never conflate `null`, empty strings, whitespace-only strings, and codes like `"0"`: they carry distinct meanings. Here `"  "` is missing raw, whereas POS `"00"` is a valid code.
- `MAPPED` means **a rule matched and applied**, not proof that upstream business logic was always accurate. Accuracy requires independent reference verification when needed.
- If downstream jobs run while the catalog can be updated concurrently, **pin `mapping_version`** at the run level so one batch is never split across two rule sets.

## 12. Evaluating Mapping Quality Differs from Chasing Coverage

Standardization projects often chase "fewer NULLs." Yet **fewer NULLs does not equal higher accuracy**.

| Scenario | Coverage Shift | Semantic Risk |
|---|---|---|
| Adding source-confirmed alias `da_thanh_toan → PAID` | Increases | Low when scoped and time-bounded properly |
| Auto-assigning unknown codes to `PAID` | Jumps sharply | Very high; masks upstream bugs |
| Merging `da_giao → SHIPPED` | Increases | Conflates delivered with handed-to-carrier |
| Picking one mapping randomly for `done` | Increases | Hides governance conflicts |
| Changing ERP `p` to `py` without time bounds | May rise or fall | Corrupts history before/after cutover |
| Blocking conflicting mappings at publish | May drop coverage briefly | Protects semantic correctness |
| Retaining `UNMAPPED` for steward triage | Does not rise artificially | Preserves provenance and auditability |

Therefore track **two metrics**:

- **Resolution coverage:** share of records resolved by an active rule.
- **Semantic mapping accuracy:** within a sample reconciled against **trusted evidence**, share of mappings reflecting true business reality.

For example, if data stewards sample all 10 MAPPED rows and prove 9 are right while 1 is semantically wrong due to an inaccurate rule, then **verified semantic accuracy = 9/10 = 90% among 10 verified rows**, while **end-to-end coverage stays 10/15 = 66.67%**. This is an **illustrative scenario showing the math**, not a claim about the exercise dataset itself.

Coverage can climb while accuracy drops; disclose **sample size, sampling method, reference source, and confidence intervals** when performing statistical evaluations.

## 13. Change Management: Adding Aliases, Changing Codes, and Replaying History

Safe change deployment should cover:

1. **Data profiling:** group raw by `source_system, attribute_name, business_date`; measure top values, NULLs, long tail, frequencies, and drift.
2. **Propose mapping:** source team or data steward documents meaning, applicability scope, and evidence.
3. **Collision analysis:** does the alias have another active mapping? Does a new normalizer collapse distinct raw values?
4. **Semantic verification:** is the source code truly synonymous with the canonical across the entire scope?
5. **Approval:** owner signs off; store `mapping_id/version`, `valid_from/to`, `published_at`, and rationale.
6. **Testing:** golden cases, time boundaries, empty aliases, unknowns, conflicts, and replay dry runs.
7. **Versioned publication:** never mutate rules mid-run across records in the same batch.
8. **Controlled backfill:** assess impact on published data/reports and store a new result version.
9. **Monitoring:** coverage, unmapped/ambiguous/inactive rates, invalid canonical references, and catalog update lag.
10. **Periodic review:** retire unused aliases **without breaking interpretability of historical data**.

### 13.1. Backfills and Retroactive Corrections

Suppose at `evaluated_at` Dec 09, R14 lacked a mapping and recorded `UNMAPPED`. On Dec 11, the source confirms `da_giao` actually means **DELIVERED**, and the catalog adds DELIVERED with an approved mapping.

Never silently overwrite the Dec 09 record with DELIVERED **as if `UNMAPPED` never happened**. Instead:

- Keep the v1 mapping snapshot and results.
- Publish catalog/mapping v2 with `published_at`, valid window, and approval.
- Reprocess affected records under the new version.
- Record `result_version`, `supersedes_result_id`, `reason_code`, changed row count, and owner.

**Business effective date** and **system knowledge date** are two independent time axes. Omitting system time causes historical reports re-run later to yield unexplainable discrepancies.

### 13.2. Deprecation Does Not Mean Deleting Old Data

When ERP switches from `P` to `PY`, distinguish:

- Mapping `P` **no longer applies to new records from Dec 08 onward**.
- Mapping `P` **still interprets old records from Dec 07**.
- `P` arriving on Dec 09 signals **the source hasn't cut over to the new code set** or stamped the wrong event date.
- If the source replays/backfills events **genuinely belonging to Dec 07**, still evaluate them using the record's business date against the old mapping.

Never overwrite all `P` values with `PY` in the raw layer; keep raw untouched and map in versioned views/canonical layers.

## 14. Data Profiling and Monitoring Source Code Anomalies

Alongside general KPIs, monitor domain-specific signals:

| Metric | Suggested Definition | Notes |
|---|---|---|
| **Raw availability** | Meaningful raw rows / all applicable rows | Measures attribute completeness |
| **Mapping coverage** | MAPPED / evaluable raw rows | Measures alias table coverage |
| **Unmapped distinct count** | Distinct `alias_norm` lacking mappings, by source | Distinct from unmapped row count |
| **Unmapped frequency** | Unmapped rows by source and date | One new code can carry massive traffic |
| **Ambiguous mapping count** | Rows hitting >1 active mapping | Critical rule-governance failure |
| **Overlapping approved-rule pairs** | Overlapping same-scope mapping pairs | Measures catalog integrity |
| **Inactive mapping rate** | Rows hitting expired historical aliases / non-empty raw rows | Signals unsynchronized cutovers |
| **Canonical domain validity** | MAPPED codes existing in catalog for attribute / total MAPPED | Detects broken mapping–catalog references |
| **Mapping publication lag** | Time from source introducing code to mapping approval | Ties to reference-data timeliness |
| **Top unknown share** | Frequency of top unknown code / total unknown rows | Prioritizes high-impact sources |
| **Mapping semantic error rate** | Errors in verified sample / verified mappings | Requires ground truth, not rule match counts |
| **Normalizer collision count** | Normalized aliases absorbing distinct raw codes | Warns of overly aggressive normalization |

Query to pinpoint high-frequency unknown codes using Section 9's view:

~~~sql
SELECT
    source_system, alias_norm, resolution_status,
    COUNT(*) AS affected_rows
FROM dq_demo_resolution
WHERE resolution_status IN (
    'UNMAPPED', 'AMBIGUOUS', 'INACTIVE_MAPPING'
)
GROUP BY source_system, alias_norm, resolution_status
ORDER BY affected_rows DESC, source_system, alias_norm;
~~~

In the sample dataset, R09, R10, R12, and R14 each have **1 row**. In real production data, a single new alias `"99"` appearing 100,000 times takes priority over dozens of one-off unknown aliases, even if distinct alias counts look similar.

**Never monitor only aggregate totals:** if overall mapping coverage holds at 99% while one source swaps codes and drops to 60%, big sources can hide the incident. Segment by **source, attribute, tenant, schema/code-set version, `business_date`, `mapping_version`, and cohort**.

### 14.1. Thresholds and Severity

Data owners may set thresholds such as:

- **CRITICAL:** one alias has two simultaneously active `APPROVED` mappings to different meanings in settlement or payment pipelines.
- **HIGH:** a source emits a new code across major traffic, causing canonical NULLs and incomplete dashboards.
- **WARNING:** deprecated codes continue appearing post-cutover without external impact.
- **UNKNOWN:** missing raw or missing source/context, insufficient data to evaluate.

These are **illustrative severity tiers**, not fixed numbers. High-risk pipelines may quarantine immediately on ambiguous mappings; analytical warehouses may keep raw with unresolved flags to avoid stalling independent metrics.

## 15. Full Traceability Without Overwriting Raw

A standardized record should store:

| Field | Purpose |
|---|---|
| `record_id, source_system, attribute_name` | Identity and scope |
| `raw_value` or `raw_value_ref` | Preserves source evidence |
| `normalized_alias` | Post-representation-normalization string |
| `canonical_code` | Canonical value if resolvable |
| `mapping_id`, `mapping_version` | Which rule produced the result |
| `normalization_version`, `code_set_version` | Normalization method and code set |
| `business_date/event_at` | Timestamp used to pick mapping |
| `mapping_snapshot_id`, `evaluated_at` | Which mappings were known at evaluation time |
| `resolution_status`, `reason_code` | MAPPED/UNMAPPED/AMBIGUOUS/... |
| `owner`, `review_status`, `resolution_ref` | Assignee and remediation decision |
| `source_lineage_ref`, `result_version` | Traceability and reproducibility |

For personal data, never write raw sensitive values to public logs; use access-controlled references. While order statuses here are non-sensitive, this discipline is vital when mapping **gender, nationality, addresses, medical records, or legal attributes**.

**Never execute:**

~~~sql
-- EXAMPLE TO AVOID:
-- UPDATE orders SET raw_status = canonical_code;
~~~

in place of standardization. Overwriting raw erases upstream defect evidence and makes backfills under new policies unverifiable.

Separate **raw/bronze** and **canonical/silver** (or equivalent layers). A record with NULL canonical must still retain raw, keys, and `reason_code` so operators know **why it remained unstandardized**.

## 16. Cases Requiring Review Instead of Auto-Mapping

| Scenario | Right Decision |
|---|---|
| Same-source/context alias maps to two canonicals | AMBIGUOUS; block rule publish or review |
| New alias absent from catalog | UNMAPPED; gather evidence and await approval |
| Expired alias still emitted by source | INACTIVE_MAPPING; inspect event date, code-set migration, and SLA |
| Raw is NULL/blank | MISSING_RAW; track under separate completeness rules |
| Raw text looks close to an old alias | Surface fuzzy candidate for review, **never auto-accept** |
| Alias meaning depends on contract type | Add `contract_type` to context; never map globally |
| Source changes alias meaning over time | Time-bound mappings by valid time and govern published time |
| Catalog edits label while keeping meaning | Update display label, never change canonical ID arbitrarily |
| Two genuinely synonymous raw codes in same scope | Many aliases → one canonical is permitted |
| Valid mapping yet event carries wrong business value | `MAPPED` records can still fail accuracy/consistency |

Many projects call dictionary lookups **data cleansing**. Ensure the process **never introduces semantic distortions**, preserves lineage, and **refuses to force ambiguous values into clean buckets**.

## 17. Practice Exercise

A logistics platform wants to standardize shipment statuses into:

- `REGISTERED`: shipment registered.
- `IN_TRANSIT`: shipment in transit.
- `DELIVERED`: delivered to recipient.
- `RETURNED`: returned to sender.

Two sources `SRC_A` and `SRC_B` send aliases:

| Source | Alias | Canonical | Effective Window |
|---|---|---|---|
| SRC_A | `reg` | REGISTERED | From Dec 01 |
| SRC_A | `moving` | IN_TRANSIT | From Dec 01 |
| SRC_A | `del` | DELIVERED | **[Dec 01, Dec 10)** |
| SRC_A | `delivered` | DELIVERED | From Dec 10 |
| SRC_B | `01` | REGISTERED | From Dec 01 |
| SRC_B | `02` | IN_TRANSIT | From Dec 01 |
| SRC_B | `03` | DELIVERED | From Dec 01 |
| SRC_B | `done` | DELIVERED | From Dec 01 |
| SRC_B | `done` | RETURNED | From Dec 01 |

Both `SRC_B/done` rows are `APPROVED` solely to illustrate a **mapping conflict**.

| Event | Source | Raw | `business_date` |
|---|---|---|---|
| T1 | SRC_A | `" REG "` | Dec 09 |
| T2 | SRC_A | `"moving"` | Dec 09 |
| T3 | SRC_B | `"02"` | Dec 09 |
| T4 | SRC_B | `"DONE"` | Dec 09 |
| T5 | SRC_B | `"99"` | Dec 09 |
| T6 | SRC_A | `""` | Dec 09 |
| T7 | SRC_A | `"del"` | Dec 09 |
| T8 | SRC_A | `"DEL"` | **Dec 11** |
| T9 | SRC_B | `"03"` | Dec 09 |

**Questions**

1. Assign `MAPPED`, `UNMAPPED`, `AMBIGUOUS`, `MISSING_RAW`, or `INACTIVE_MAPPING` to T1–T9; state canonical codes where determinable.
2. Compute raw-value availability, mapping coverage on eligible raw, and end-to-end canonical coverage.
3. Why can't T8 use the old `SRC_A/del → DELIVERED` mapping?
4. Why shouldn't `MIN(canonical_code)` pick a result for T4?
5. If the source confirms `done` means RETURNED only when `parcel_type=RETURN`, what must change in the mapping key?
6. Write SQL to detect aliases having two overlapping `APPROVED` mappings.
7. When a new unapproved alias appears, should you emit `OTHER`, `NULL`, or guess the nearest code?
8. Name two KPIs separating mapping coverage from semantic accuracy.
9. List at least **eight metadata fields** needed to audit and replay a standardization result.
10. If on Dec 12 alias `"99"` is approved with `valid_from` Dec 01, should you overwrite Dec 09's finalized results without creating a new version?

### Suggested Answers

1. **T1 MAPPED REGISTERED**; **T2 MAPPED IN_TRANSIT**; **T3 MAPPED IN_TRANSIT**; **T4 AMBIGUOUS**; **T5 UNMAPPED**; **T6 MISSING_RAW**; **T7 MAPPED DELIVERED**; **T8 INACTIVE_MAPPING**; **T9 MAPPED DELIVERED**.
2. Total **9**, with raw **8**, MAPPED **5**. Raw availability = **8/9 ≈ 88.89%**; mapping coverage on raw = **5/8 = 62.50%**; end-to-end = **5/9 ≈ 55.56%**.
3. Mapping `del` has `valid_to = Dec 10` (exclusive bound), while T8 has `business_date` Dec 11; the rule expired and must not be extended arbitrarily.
4. T4 matches two active mappings (`DELIVERED` and `RETURNED`); `MIN` picks alphabetically rather than by business truth.
5. Add `parcel_type` or the authoritative context attribute to the mapping business key, alongside effective periods; approve the rules separately before applying.
6. Illustrative PostgreSQL idea:

~~~sql
SELECT
    a.source_system, a.attribute_name, a.alias_norm,
    a.mapping_id, b.mapping_id
FROM alias_mapping AS a
JOIN alias_mapping AS b
  ON a.source_system = b.source_system
 AND a.attribute_name = b.attribute_name
 AND a.alias_norm = b.alias_norm
 AND a.mapping_id < b.mapping_id
 AND a.approval_status = 'APPROVED'
 AND b.approval_status = 'APPROVED'
 AND daterange(a.valid_from, a.valid_to, '[)')
       && daterange(b.valid_from, b.valid_to, '[)');
~~~

7. Return **canonical NULL and resolution `UNMAPPED`**, keeping raw/lineage for triage; never auto-pick `OTHER` or fuzzy matches without a contract.
8. **Resolution/mapping coverage** measures valid rule coverage; **verified semantic accuracy** measures correctness on a sample checked against business evidence, stating sample size and method.
9. Examples: `record_id`, `source_system`, `attribute_name`, `raw_value`, `normalized_alias`, `canonical_code`, `mapping_id`, `mapping_version`, `normalization_version`, `business_date`, `evaluated_at`, `mapping_snapshot_id`, `resolution_status`, `reason_code`, `owner`, `result_version`.
10. **No.** Keep the Dec 09 snapshot and results; reprocess using the new mapping version, recording `published_at`, `result_version`, and **`RESTATED`** status if approved.

## 18. Implementation Checklist

- [ ] Clearly defined **canonical codes**, semantics, and owners per attribute.
- [ ] Separated **raw / normalized alias / canonical code / display label**.
- [ ] Included **source, tenant, workflow, channel, and context** matching mapping grain.
- [ ] Locked down policies for **trim, whitespace, Unicode NFC, lowercasing, diacritics, and zero-padding** with versions.
- [ ] Verified **valid time and published/system time** using half-open bounds.
- [ ] Blocked **overlapping `APPROVED` mappings in the same scope**.
- [ ] Explicitly handled `MISSING_RAW`, `UNMAPPED`, `AMBIGUOUS`, and `INACTIVE_MAPPING`.
- [ ] Stored **raw, canonical, `mapping_id`, `rule_version`, snapshot, reason**, and coverage metrics.
- [ ] Tested SQL/Java with **golden cases**, Unicode, blanks, leading-zero codes, and cutovers.
- [ ] Built quarantine/review, rollback, versioned replay, and data steward ownership.
- [ ] Monitored **coverage, mapping conflicts, source drift, and semantic accuracy** independently.

## 19. Key Takeaways

- **Standardizing spelling** handles representation; **mapping synonyms** is a **business semantic decision**.
- A canonical code set needs **definitions, owners, and versions**; display labels must never serve as identifier keys.
- Mappings require **source, attribute, context, and effective windows**; one alias can mean different things across two sources.
- Multiple aliases mapping to one canonical code is normal; **one alias in the same context and time having two `APPROVED` mappings** must trigger review.
- **Unknown, expired, and missing-raw codes** require separate states. Never dump everything into `OTHER` or pick an arbitrary code.
- PostgreSQL and Java must assign a canonical code only when **exactly one mapping is eligible**, preserving raw and lineage for investigation.
- Publish **coverage with clear denominators**, never equating coverage with **business semantic accuracy**.
- Any mapping change affecting history requires `valid_from/to`, `published_at`, versioning, and controlled backfill/restatement workflows.

In **DATA_QUALITY**, code-set standardization and synonym mapping align multiple systems under a shared vocabulary **without erasing each source's identity and evidence**. By designing semantically sound canonical catalogs, constraining mappings by source/context/time, handling unknowns transparently, and monitoring versioned SQL/Java runs, pipelines improve **completeness, validity, accuracy, consistency, uniqueness, and timeliness** rather than merely prettifying strings.
