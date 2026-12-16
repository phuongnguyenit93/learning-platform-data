# Handling Missing, Conflicting, and Time-Varying Attributes

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **entity matching**, **identity resolution**, and **attribute survivorship**; avoid treating two matched records as proof that all their attributes are accurate.
2. Classify attributes as **missing, unknown, not applicable, redacted, invalid, conflicting**, and **validly changed over time**.
3. Design canonical value selection policies **per attribute** based on authoritative source, verification status, effective time, and evidence; avoid blindly using "latest wins".
4. Understand the two time axes—**valid time** (when a value is true in reality) and **record/knowledge time** (when the system learns it)—as well as the difference between **as-of queries** and **restated historical views**.
5. Write **PostgreSQL** queries evaluating attribute records over time, detecting conflicts among multiple verified values, producing `RESOLVED` / `HOLD_CONFLICT` / `UNKNOWN_NO_VERIFIED_VALUE` outcomes, and recording source lineage.
6. Implement the equivalent resolver in **Java 17**, preserving raw values, using `Instant`, `record`, and deterministic selection.
7. Design metrics, SLAs/SLOs, merge/split handling, history corrections, late arrivals, and impact checks across **completeness, validity, accuracy, consistency, uniqueness, and timeliness** within the **DATA_QUALITY** module.

## 1. The Problem: Recognized as "Same Customer" Yet Data Still Disagrees

In the **Entity Matching** chapter, the problem does not stop at finding two records likely referring to the same person, customer, or organization. After verifying identity, we typically must build a **golden record**—a trusted consolidated representation for an entity. This step is hazardous without attribute-level policies.

Suppose three systems share the same business customer:

| Source | Source ID | Name | Phone number | Billing address |
|---|---|---|---|---|
| CRM | `C-007` | Công ty Hoa Sen | `0901002004` | 15 Lê Lợi, Q.1 |
| Billing | `B-041` | Công ty Hoa Sen | Not provided | 12 Lê Lợi, Q.1 |
| Support | `S-099` | Not provided | `0901002003` | Not provided |

After an independently verified matching process, all three source IDs map to `GLOBAL-100`. However:

- CRM's phone number was **verified** and changed on Dec 08.
- Support's phone number is **unverified** and may still be the old number.
- Two billing addresses from CRM and Billing are **both marked verified** yet differ.
- A blank field from Support **does not mean** the known value from CRM should be erased.
- An old value and a new value may both be **correct at different points in time**.

Arbitrarily choosing `MAX(updated_at)`, `FIRST_VALUE`, or `COALESCE` can leave the golden record holding **wrong values, unaccountable sources, or overwritten history**.

> Core rule: **Entity matching** decides which records refer to the same object; **attribute survivorship** decides which value is trustworthy **for one attribute, at one point in time, under which evidence**. Both decisions need audit trails and can be reconsidered independently.

## 2. Glossary and Boundaries of Responsibility

| Term | Meaning | Implementation note |
|---|---|---|
| **Source record** | Row/record supplied by a source system | Never mutate raw data when building golden records |
| **Source entity ID** | Entity ID within one source's namespace | `(CRM,C-007)` differs from `(BILLING,C-007)` without verification |
| **Canonical ID** | Governed canonical identifier after identity resolution | One canonical entity can hold multiple source aliases |
| **Candidate pair** | Pair of records likely representing the same entity | Candidate **is not yet** an approved match |
| **Verified link** | Source→canonical mapping with sufficient evidence per policy | May change if a false merge is later discovered |
| **Attribute assertion** | A source's claim about an attribute, value, validity, and evidence | `CRM says phone=X starting 08/12` |
| **Golden value** | Selected/evaluated value at the attribute level | Not every field is necessarily RESOLVED |
| **Provenance/lineage** | Source, assertion ID, rule, and timestamp producing a value | Mandatory for investigating/correcting history |
| **Survivorship** | Rules for keeping/choosing values when multiple sources have data | Needs **per-field** policy, not one global source ranking |
| **Conflict** | Multiple trusted candidates that cannot both be true per contract | May require HOLD and re-checking identity |
| **Valid time** | Time when an attribute holds in the business world | Distinct from ingestion time |
| **Knowledge time** | Time when the system received/verified the assertion | Used to reproduce "what was known at cutoff" |

### 2.1. Identity confidence differs from attribute confidence

Pair `(CRM,C-007)` and `(BILLING,B-041)` may be confirmed as the same entity via tax ID and authoritative documents. **Match confidence** can be high, yet that **does not automatically make Billing's or CRM's address right**.

Conversely, two records with similar names and addresses do not suffice to auto-merge. **Attribute similarity** is evidence for matching, not authority to overwrite identity. In finance or personal data, false-positive match risk can be especially severe.

### 2.2. Match first, consolidate later; yet do not ignore reverse feedback

Typical workflow:

~~~mermaid
flowchart LR
    A["Raw source records"] --> B["Verified candidate standardization"]
    B --> C["Blocking + candidate matching"]
    C --> D{"Verified same entity?"}
    D -->|Not yet| E["Review / keep IDs separate"]
    D -->|Yes| F["Map aliases → canonical ID"]
    F --> G["Gather attribute assertions"]
    G --> H["Evaluate validity + trust per field"]
    H --> I{"Trusted conflict?"}
    I -->|Yes| J["HOLD, investigate, potentially reopen match"]
    I -->|No| K["Golden attribute + provenance"]
    K --> L["Store history, quality metrics, publish"]
~~~

When encountering an **unexplainable conflict** (e.g., two verified ID numbers belonging to two different individuals), **reopen the identity resolution decision**. Never force consolidation by picking one value just to make the golden record look tidy.

## 3. Missing Attributes: Not Equivalent to Negative Values

### 3.1. States to distinguish

| State | Example | Interpretation |
|---|---|---|
| `NOT_PROVIDED` | Support record omits `industry_code` | No assertion made about this field |
| `SOURCE_NULL` | `country_code = NULL` | Field present without value; cause may be unknown |
| `UNKNOWN` | Source knows a website is needed but unverified | Lacks qualifying evidence |
| `NOT_APPLICABLE` | Guardian name not applicable | Not a completeness violation if excluded by policy |
| `REDACTED` | Document ID masked by access controls | Must not infer from elsewhere to bypass controls |
| `INVALID` | Malformed email or out-of-domain phone | Value exists yet unusable as verified |
| `EXPLICIT_CLEAR` | User requested deleting phone number | **Intentional deletion event**, distinct from omitting field |
| `STALE` | Old phone number still sitting in Support | May once have been right, no longer valid |
| `CONFLICT` | Two billing addresses with contradicting evidence | No single canonical value trusted enough to pick |

**Never blindly equate** `NULL`, `""`, `"N/A"`, `"UNKNOWN"`, and `0`. One source may use `"N/A"` to mean not applicable; another uses it as a not-yet-collected placeholder. Contracts are needed per field/source/schema version.

### 3.2. "Missing" in an update and "request to delete" are two different events

Example profile update API:

~~~json
{"customer_id": "C-007", "phone": "0901002004"}
{"customer_id": "C-007"}
{"customer_id": "C-007", "phone": null}
~~~

If the PATCH contract specifies:

- First payload: **set new phone**.
- Second payload: **no change to phone**.
- Third payload: **intentionally clear phone**.

then `COALESCE(new.phone, old.phone)` breaks the third case. If another API defines `null` as "unknown", the logic also differs. Persist `field_present` and `operation` (`SET`, `CLEAR`, `NO_OP`) when needed.

### 3.3. Lacking data does not mean guessing

With `website=NULL`, you cannot synthesize a website from the company name and call it verified. With `tax_id=NULL`, assigning `UNKNOWN` to multiple organizations causes false merges. With conflicting addresses, "keep the latest" is a **business decision requiring evidence**, not a universal cleaning strategy.

In many cases, the most accurate golden record is:

~~~text
website.value = NULL
website.status = UNKNOWN_NO_VERIFIED_VALUE
website.reason = NO_VERIFIED_ASSERTION
~~~

rather than a plausible-looking string that lacks trust.

## 4. Attribute Conflicts: Classify Before Resolving

### 4.1. Not every two differing strings are contradictions

| Situation | Example | Must verify |
|---|---|---|
| Different spelling | `"CTY HOA SEN"` and `"Công ty Hoa Sen"` | Is there an approved name mapping? |
| Different phone format | `"+84901002003"` and `"0901002003"` | Same number per telecom/format rules? |
| Different effective period | Old phone until Dec 08; new phone from Dec 08 | Do the values overlap at query time? |
| Different usage purpose | `billing_address` and `shipping_address` | Are they truly the same attribute? |
| Different trust level | CRM verified; Support unverified | Which source is verified for this field? |
| Different scope | Trade name and legal name | Should be separated into two attributes |
| True contradiction | Two VERIFIED `billing_address` values active simultaneously | Investigate rather than auto-selecting |
| Suspected false merge | Differing VERIFIED Tax IDs that are mutually exclusive | Re-examine canonical identity |

A matching system should standardize by **contract**, not merely apply `LOWER(TRIM(...))` across all fields. In particular, IDs and tax IDs must preserve leading zeros, meaningful punctuation, and source namespaces.

### 4.2. Three levels of conflict

1. **Representation conflict:** differing representations reducible to the same value under approved standardization.
2. **Value conflict:** genuinely different values for the same attribute type, scope, and timestamp.
3. **Identity conflict:** evidence suggests merged records may not belong to the same entity.

All three cannot be handled by one `ORDER BY updated_at DESC LIMIT 1`.

### 4.3. Source priority policies must be per-field

A source trusted for **tax ID** is not necessarily most trusted for **contact phone**. Illustrative policy:

| Attribute | Preferred evidence/source | When two VERIFIED values disagree |
|---|---|---|
| `tax_id` | Verified legal filing with effective period | HOLD and revisit match if conflict is fundamental |
| `legal_name` | Legal registration or approved dossier | Check name change and effective date |
| `phone` | Number verified via contact flow | Pick only when verification evidence and validity are clear |
| `billing_address` | Billing/CRM dossier per approved data governance | HOLD if no evidence-backed tie-break rule exists |
| `email` | Verified email by contact purpose | Separate transactional, billing, and support emails |
| `industry_code` | Verified catalog/registry code | Do not let Support self-assigned values overwrite |

This table is **illustrative only**; the organization needs data owners to confirm authoritative sources, evidence, and scope. Never turn "CRM always wins" into a blanket rule across all fields.

## 5. Safe Survivorship Rules

An auditable decision sequence:

1. **Confirm identity:** admit assertions into canonical scope only when alias mappings are verified for the evaluated time.
2. **Define attribute contract:** type, namespace, semantics, required/optional, whether multiple valid values are allowed.
3. **Pick as-of time:** is the assertion effective at the queried business timestamp?
4. **Pick knowledge cutoff:** was the assertion known and verified by the system prior to the observation cutoff?
5. **Filter untrusted statuses:** `UNVERIFIED`, `INVALID`, `REDACTED`, blanks, or unauthorized sources may remain as evidence without being canonical candidates.
6. **Versioned standardization:** standardize only values allowed by the contract.
7. **Compare all simultaneously effective VERIFIED candidates:** if one value agrees → `RESOLVED`; if multiple conflicting values → `HOLD_CONFLICT` lacking an arbitration rule.
8. **If no candidates exist:** `UNKNOWN_NO_VERIFIED_VALUE` or `NOT_APPLICABLE` per contract.
9. **Record provenance:** assertion IDs, sources, proof/version, valid time, knowledge time, rule version.
10. **Re-check and publish:** never neglect accuracy, referential integrity, uniqueness, missing sources, and timeliness.

For **multi-valued fields** (e.g., multiple contact emails), forcing a single value is not always necessary. Define the *grain* as either one primary email or a set of contact methods, or attach `purpose`/`is_primary` and effective intervals.

### 5.1. Priority rules must not hide conflicts

A policy may explicitly state that **legal registration** overrides self-reported data for `legal_name`. Evidenced priority is valid there, yet **superseded values and reasons** should still be logged.

In this lab, we adopt a **conservative** policy:

- All simultaneously effective `VERIFIED` assertions carry equal weight **for the purpose of conflict detection**.
- An `UNVERIFIED` source can never override a `VERIFIED` source.
- Two matching `VERIFIED` values constitute consistent evidence.
- Two differing `VERIFIED` values for the same attribute result in **HOLD**, never "latest arrival wins".
- Without any `VERIFIED` value, outcome is **UNKNOWN**.

This is an illustrative policy teaching cautious handling, not a universal matching algorithm.

### 5.2. When is recency allowed?

Recency can pick a **representative provenance assertion** when multiple VERIFIED assertions **already agree on value**, or select the valid version under a verified **authoritative effective-date/sequence**.

Never use `MAX(observed_at)` to pick between two conflicting values merely because one source reported later: the real-world correction may have happened earlier and arrived late; observed time does not replace valid time.

## 6. Two Time Axes: Valid Time and Knowledge Time

### 6.1. Two distinct historical questions

- **"What was the right value on Dec 06, 2026, according to what the system knew on that exact day?"**  
  Use `valid_as_of=06/12` and `known_as_of=06/12`.
- **"What was the right value on Dec 06, 2026, according to evidence available by Dec 10, 2026?"**  
  Use `valid_as_of=06/12` and `known_as_of=10/12`.

Both queries can return **different** results without logical contradiction. That is the difference between **as-was-known** and a **restated historical view**.

### 6.2. Late-arriving source example

Billing verified `billing_address="12 Lê Lợi, Q.1"` effective Dec 01, observed Dec 02. CRM verified `billing_address="15 Lê Lợi, Q.1"` effective **Dec 05**, yet the system received it only on **Dec 07**.

| Value | Valid from | Known from | Status when querying valid Dec 06, known Dec 06 |
|---|---|---|---|
| 12 Lê Lợi, Q.1 | 01/12 | 02/12 | Present in evidence set |
| 15 Lê Lợi, Q.1 | 05/12 | 07/12 | **Not yet known** |

Therefore:

- Querying Dec 06 using only evidence available on Dec 06 → **RESOLVED 12 Lê Lợi** per observations at that time.
- Querying Dec 06 using evidence received through Dec 10 → **HOLD_CONFLICT**, because two VERIFIED addresses are concurrently effective from Dec 05.
- Querying Dec 10 using evidence through Dec 10 → **HOLD_CONFLICT**.

**Do not erase the result published on Dec 06** if the system requires auditability. Issue a **CORRECTED/RESTATED** revision while retaining the earlier evaluation and explaining the late-arriving evidence.

### 6.3. Half-open valid intervals

In practice, each assertion carries:

~~~text
valid_from <= valid_as_of
AND (valid_to IS NULL OR valid_as_of < valid_to)
~~~

That is the interval **[valid_from, valid_to)**: inclusive start, exclusive end. Two phone versions can abut cleanly at Dec 08 without overlapping:

~~~text
0901002003: [2026-12-01, 2026-12-08)
0901002004: [2026-12-08, infinity)
~~~

On Dec 07 the old number applies; from Dec 08 onward the new number applies. If both old and new numbers are **VERIFIED and concurrently effective**, never silently discard one by ingestion time.

### 6.4. Bitemporal is more than adding two columns

For full historical reconstruction, many systems need both:

- **Business/valid time:** when the fact is asserted true in reality.
- **System/transaction time:** when that version of information was recorded/confirmed in the system, with `recorded_from` / `recorded_to`.

In the SQL example, `observed_at` represents **when an assertion was first known**, and we **do not update/delete old assertions**. That teaching model suffices to demonstrate two cutoffs, yet is **not a complete bitemporal design** supporting retracting an assertion or changing verification states. In production, preserve retraction/correction events and record-time intervals or an append-only event log with clear semantics.

### 6.5. SCD Type 2 and conflict states

A historical golden attribute can be modeled as:

~~~text
canonical_id   attribute     value         status     valid_from   valid_to
GLOBAL-100     phone         0901002003    RESOLVED   2026-12-01   2026-12-08
GLOBAL-100     phone         0901002004    RESOLVED   2026-12-08   NULL
GLOBAL-100     billing_addr  NULL          CONFLICT   2026-12-05   NULL
~~~

This is an example **aggregated output state**, not raw assertion data. Never emit an arbitrary address as RESOLVED simply to satisfy `NOT NULL`.

If you need to inspect "what evidence was known on Dec 06", a plain valid-time SCD2 golden table is **not enough**; you also need knowledge/system-time versions and run/cutoff references.

## 7. Sample Dataset: One Canonical ID, Three Sources, 16 Assertions

Suppose three source IDs have been verified by identity resolution for the same business customer:

~~~text
(CRM, C-007)       -> GLOBAL-100
(BILLING, B-041)   -> GLOBAL-100
(SUPPORT, S-099)   -> GLOBAL-100
~~~

The example policy admits as golden candidates only assertions with `evidence_status=VERIFIED`, non-empty values, active valid time, and observed prior to `known_as_of`.

### 7.1. Assertion data

| ID | Source | Attribute | Value | Status | Valid | Known from |
|---|---|---|---|---|---|---|
| A01 | CRM | legal_name | Công ty Hoa Sen | VERIFIED | 01/12 → ∞ | 01/12 |
| A02 | Billing | legal_name | Công ty Hoa Sen | VERIFIED | 01/12 → ∞ | 02/12 |
| A03 | CRM | phone | 0901002003 | VERIFIED | 01/12 → 08/12 | 01/12 |
| A04 | CRM | phone | 0901002004 | VERIFIED | 08/12 → ∞ | 09/12 |
| A05 | Support | phone | 0901002003 | UNVERIFIED | 09/12 → ∞ | 09/12 |
| A06 | Billing | billing_address | 12 Lê Lợi, Q.1 | VERIFIED | 01/12 → ∞ | 02/12 |
| A07 | CRM | billing_address | 15 Lê Lợi, Q.1 | VERIFIED | 05/12 → ∞ | 07/12 |
| A08 | CRM | country_code | VN | VERIFIED | 01/12 → ∞ | 01/12 |
| A09 | Support | country_code | NULL | UNVERIFIED | 09/12 → ∞ | 09/12 |
| A10 | CRM | email | contact@hoasen.vn | VERIFIED | 01/12 → ∞ | 02/12 |
| A11 | Support | email | support@hoasen.vn | UNVERIFIED | 09/12 → ∞ | 09/12 |
| A12 | CRM | tax_id | 0312345678 | VERIFIED | 01/12 → ∞ | 01/12 |
| A13 | Billing | tax_id | 0312345678 | VERIFIED | 01/12 → ∞ | 02/12 |
| A14 | Support | industry_code | NULL | UNVERIFIED | 09/12 → ∞ | 09/12 |
| A15 | CRM | industry_code | RETAIL | VERIFIED | 01/12 → ∞ | 01/12 |
| A16 | Support | website | NULL | UNVERIFIED | 09/12 → ∞ | 09/12 |

All dates are in **December 2026**; timestamps in SQL use **UTC 00:00:00Z** to avoid ambiguity. This synthetic dataset is for learning only; IDs/phones/addresses are illustrative and do not refer to any real person.

### 7.2. List of 8 tracked attributes

~~~text
legal_name, phone, billing_address, country_code,
email, tax_id, industry_code, website
~~~

At `valid_as_of=2026-12-10T12:00:00Z`, `known_as_of=2026-12-10T12:00:00Z`:

| Attribute | Outcome | Value/basis |
|---|---|---|
| legal_name | RESOLVED | Công ty Hoa Sen (A01, A02 both verified) |
| phone | RESOLVED | 0901002004 (A04 VERIFIED; A03 expired; A05 UNVERIFIED) |
| billing_address | **HOLD_CONFLICT** | A06 and A07 both VERIFIED, concurrently effective, differing values |
| country_code | RESOLVED | VN (A08; A09 lacks verified value) |
| email | RESOLVED | contact@hoasen.vn (A10 VERIFIED; A11 UNVERIFIED) |
| tax_id | RESOLVED | 0312345678 (A12, A13 agree) |
| industry_code | RESOLVED | RETAIL (A15; A14 has no value) |
| website | **UNKNOWN_NO_VERIFIED_VALUE** | A16 NULL, unverified |

In total: **6/8 attributes RESOLVED**, **1/8 HOLD_CONFLICT**, **1/8 UNKNOWN**. Illustrative rates are **75%**, **12.5%**, and **12.5%**.

**Do not treat 75% as entity matching precision.** It is the attribute resolution rate over eight fields of **one canonical entity** at one cutoff—it does not measure correct/incorrect match pairs and does not represent all customers.

### 7.3. Example of changes over time

- At `valid_as_of=2026-12-03`, CRM's old phone A03 is effective; A04 has not begun. Only address A06 is known. Result: **phone=0901002003** and **billing_address=12 Lê Lợi**.
- At `valid_as_of=2026-12-10`, CRM's phone A04 is effective, so phone=**0901002004**, even though Support just reported an unverified old number.
- At `valid_as_of=2026-12-06` with `known_as_of=2026-12-06`, A07 has not arrived yet → address is **12 Lê Lợi** based on knowledge at that time.
- At `valid_as_of=2026-12-06` with `known_as_of=2026-12-10`, A07 has appeared and is concurrently effective → **HOLD_CONFLICT** for the restated historical address.

No single `updated_at` column can answer all four questions accurately.

## 8. PostgreSQL: Creating Alias and Assertion Tables for Practice

Examples use **PostgreSQL** and `TEMP TABLE`s. Source aliases are assumed verified within the example scope; real systems need crosswalk tables with `match_status`, versions, evidence, effective intervals, and unmerge support.

### 8.1. Matched alias list

~~~sql
CREATE TEMP TABLE dq_entity_aliases (
    source_system TEXT NOT NULL,
    source_entity_id TEXT NOT NULL,
    canonical_id TEXT NOT NULL,
    PRIMARY KEY (source_system, source_entity_id)
);

INSERT INTO dq_entity_aliases VALUES
    ('CRM', 'C-007', 'GLOBAL-100'),
    ('BILLING', 'B-041', 'GLOBAL-100'),
    ('SUPPORT', 'S-099', 'GLOBAL-100');
~~~

`PRIMARY KEY (source_system,source_entity_id)` in a snapshot prevents a current alias from pointing to two canonical IDs. Yet if aliases can be reassigned over time, historical tables must prevent **conflicting mappings with overlapping effective intervals**, rather than relying solely on a PK on source ID.

### 8.2. Assertion data

~~~sql
CREATE TEMP TABLE dq_entity_assertions (
    assertion_id TEXT PRIMARY KEY,
    source_system TEXT NOT NULL,
    source_entity_id TEXT NOT NULL,
    attribute_name TEXT NOT NULL,
    raw_value TEXT,
    evidence_status TEXT NOT NULL CHECK (
        evidence_status IN (
            'VERIFIED', 'UNVERIFIED', 'REDACTED'
        )
    ),
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    observed_at TIMESTAMPTZ NOT NULL,
    CHECK (
        valid_to IS NULL OR valid_to > valid_from
    )
);

INSERT INTO dq_entity_assertions
    (assertion_id, source_system, source_entity_id,
     attribute_name, raw_value, evidence_status,
     valid_from, valid_to, observed_at)
VALUES
 ('A01','CRM','C-007','legal_name',
  'Công ty Hoa Sen','VERIFIED',
  '2026-12-01 00:00+00',NULL,'2026-12-01 00:00+00'),
 ('A02','BILLING','B-041','legal_name',
  'Công ty Hoa Sen','VERIFIED',
  '2026-12-01 00:00+00',NULL,'2026-12-02 00:00+00'),
 ('A03','CRM','C-007','phone',
  '0901002003','VERIFIED',
  '2026-12-01 00:00+00',
  '2026-12-08 00:00+00',
  '2026-12-01 00:00+00'),
 ('A04','CRM','C-007','phone',
  '0901002004','VERIFIED',
  '2026-12-08 00:00+00',NULL,'2026-12-09 00:00+00'),
 ('A05','SUPPORT','S-099','phone',
  '0901002003','UNVERIFIED',
  '2026-12-09 00:00+00',NULL,'2026-12-09 00:00+00'),
 ('A06','BILLING','B-041','billing_address',
  '12 Lê Lợi, Q.1','VERIFIED',
  '2026-12-01 00:00+00',NULL,'2026-12-02 00:00+00'),
 ('A07','CRM','C-007','billing_address',
  '15 Lê Lợi, Q.1','VERIFIED',
  '2026-12-05 00:00+00',NULL,'2026-12-07 00:00+00'),
 ('A08','CRM','C-007','country_code',
  'VN','VERIFIED',
  '2026-12-01 00:00+00',NULL,'2026-12-01 00:00+00'),
 ('A09','SUPPORT','S-099','country_code',
  NULL,'UNVERIFIED',
  '2026-12-09 00:00+00',NULL,'2026-12-09 00:00+00'),
 ('A10','CRM','C-007','email',
  'contact@hoasen.vn','VERIFIED',
  '2026-12-01 00:00+00',NULL,'2026-12-02 00:00+00'),
 ('A11','SUPPORT','S-099','email',
  'support@hoasen.vn','UNVERIFIED',
  '2026-12-09 00:00+00',NULL,'2026-12-09 00:00+00'),
 ('A12','CRM','C-007','tax_id',
  '0312345678','VERIFIED',
  '2026-12-01 00:00+00',NULL,'2026-12-01 00:00+00'),
 ('A13','BILLING','B-041','tax_id',
  '0312345678','VERIFIED',
  '2026-12-01 00:00+00',NULL,'2026-12-02 00:00+00'),
 ('A14','SUPPORT','S-099','industry_code',
  NULL,'UNVERIFIED',
  '2026-12-09 00:00+00',NULL,'2026-12-09 00:00+00'),
 ('A15','CRM','C-007','industry_code',
  'RETAIL','VERIFIED',
  '2026-12-01 00:00+00',NULL,'2026-12-01 00:00+00'),
 ('A16','SUPPORT','S-099','website',
  NULL,'UNVERIFIED',
  '2026-12-09 00:00+00',NULL,'2026-12-09 00:00+00');
~~~

The table holds **16 assertions**: 15 are within effective intervals on Dec 10; A03 is an expired phone version. Among the 15 active ones, **10 are VERIFIED** and **5 are UNVERIFIED**. A VERIFIED assertion still being effective **does not mean** it will be selected: A06 and A07 are both VERIFIED and conflict.

### 8.3. Preflight for keys, timestamps, and statuses

~~~sql
-- Alias keys must be complete and unmultiplied.
SELECT source_system, source_entity_id, COUNT(*) AS copies
FROM dq_entity_aliases
GROUP BY source_system, source_entity_id
HAVING COUNT(*) > 1;

-- An assertion must have source ID, field, valid time, and
-- valid observed time. Table CHECK above blocks valid_to <= valid_from.
SELECT assertion_id, source_system, source_entity_id,
       attribute_name, evidence_status,
       valid_from, valid_to, observed_at
FROM dq_entity_assertions
WHERE source_system = ''
   OR source_entity_id = ''
   OR attribute_name = '';

-- Assertions lacking a verified alias at the snapshot.
SELECT a.assertion_id, a.source_system, a.source_entity_id
FROM dq_entity_assertions AS a
LEFT JOIN dq_entity_aliases AS m
  ON m.source_system = a.source_system
 AND m.source_entity_id = a.source_entity_id
WHERE m.canonical_id IS NULL;
~~~

On the sample data, these defect-detection queries **return zero rows**. In production, check **alias verification status** and valid/system time of mappings, not just physical existence. Unmapped assertions must never be defaulted to an `UNKNOWN` canonical ID.

## 9. PostgreSQL: Per-Attribute Decisions at As-Of and Cutoff

### 9.1. Create conservative golden-evaluation view

This is the core logic. The view covers all eight fields requiring measurement, including `website` which **has no verified assertion**, ensuring measurements never accidentally omit missing fields.

~~~sql
CREATE TEMP VIEW dq_entity_golden_evaluated AS
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-12-10 12:00:00+00'
            AS valid_as_of,
        TIMESTAMPTZ '2026-12-10 12:00:00+00'
            AS known_as_of
),
expected_fields(attribute_name) AS (
    VALUES
      ('legal_name'),
      ('phone'),
      ('billing_address'),
      ('country_code'),
      ('email'),
      ('tax_id'),
      ('industry_code'),
      ('website')
),
entity_fields AS (
    SELECT DISTINCT
        m.canonical_id, f.attribute_name
    FROM dq_entity_aliases AS m
    CROSS JOIN expected_fields AS f
),
verified_candidates AS (
    SELECT
        m.canonical_id,
        a.attribute_name,
        BTRIM(a.raw_value) AS normalized_value,
        a.assertion_id,
        a.source_system,
        a.observed_at,
        a.valid_from,
        a.valid_to
    FROM dq_entity_assertions AS a
    JOIN dq_entity_aliases AS m
      ON m.source_system = a.source_system
     AND m.source_entity_id = a.source_entity_id
    CROSS JOIN params AS p
    WHERE a.evidence_status = 'VERIFIED'
      AND a.raw_value IS NOT NULL
      AND BTRIM(a.raw_value) <> ''
      AND a.valid_from <= p.valid_as_of
      AND (
          a.valid_to IS NULL
          OR p.valid_as_of < a.valid_to
      )
      AND a.observed_at <= p.known_as_of
),
candidate_stats AS (
    SELECT
        canonical_id,
        attribute_name,
        COUNT(*) AS verified_assertions,
        COUNT(DISTINCT normalized_value)
            AS distinct_verified_values,
        MIN(normalized_value) AS one_value_if_unique
    FROM verified_candidates
    GROUP BY canonical_id, attribute_name
)
SELECT
    e.canonical_id,
    e.attribute_name,
    COALESCE(s.verified_assertions, 0)
        AS verified_assertions,
    COALESCE(s.distinct_verified_values, 0)
        AS distinct_verified_values,
    CASE
      WHEN s.distinct_verified_values IS NULL
        THEN 'UNKNOWN_NO_VERIFIED_VALUE'
      WHEN s.distinct_verified_values > 1
        THEN 'HOLD_CONFLICT'
      ELSE 'RESOLVED'
    END AS resolution_status,
    CASE
      WHEN s.distinct_verified_values = 1
        THEN s.one_value_if_unique
    END AS golden_value
FROM entity_fields AS e
LEFT JOIN candidate_stats AS s
  ON s.canonical_id = e.canonical_id
 AND s.attribute_name = e.attribute_name;
~~~

**Explicit assumption:** `BTRIM` here trims **leading/trailing whitespace** only as permitted by the attribute contract. The view **does not** standardize phone numbers, addresses, or names per domain rules; sample values are pre-aligned to source representations. Production needs **per-field/source/version** standardization functions storing raw + normalized, without forcing similar values together.

### 9.2. Inspect results

~~~sql
SELECT
    canonical_id,
    attribute_name,
    verified_assertions,
    distinct_verified_values,
    resolution_status,
    golden_value
FROM dq_entity_golden_evaluated
ORDER BY attribute_name;
~~~

Expected:

~~~text
billing_address: HOLD_CONFLICT, NULL, 2 verified candidates
country_code:    RESOLVED, VN
email:           RESOLVED, contact@hoasen.vn
industry_code:   RESOLVED, RETAIL
legal_name:      RESOLVED, Công ty Hoa Sen
phone:           RESOLVED, 0901002004
tax_id:          RESOLVED, 0312345678
website:         UNKNOWN_NO_VERIFIED_VALUE, NULL
~~~

Do not use `MIN(normalized_value)` to **pick a value from a conflicting group**: the view returns `one_value_if_unique` only when `COUNT(DISTINCT)=1`. When two different verified addresses exist, `golden_value` **must be NULL** and `resolution_status=HOLD_CONFLICT`.

### 9.3. Metrics on resolved attributes

~~~sql
SELECT
    canonical_id,
    COUNT(*) AS tracked_attributes,
    COUNT(*) FILTER (
        WHERE resolution_status = 'RESOLVED'
    ) AS resolved_attributes,
    COUNT(*) FILTER (
        WHERE resolution_status = 'HOLD_CONFLICT'
    ) AS conflicted_attributes,
    COUNT(*) FILTER (
        WHERE resolution_status = 'UNKNOWN_NO_VERIFIED_VALUE'
    ) AS unknown_attributes,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE resolution_status = 'RESOLVED'
        ) / NULLIF(COUNT(*), 0), 2
    ) AS attribute_resolved_pct
FROM dq_entity_golden_evaluated
GROUP BY canonical_id;
~~~

Result: `tracked=8`, `resolved=6`, `conflicted=1`, `unknown=1`, `attribute_resolved_pct=75.00`.

**Denominator trap:** building the field list solely from attributes observed in sources makes `website` disappear and inflates the RESOLVED rate. Use a **contract-defined tracked/required field list** with explicit `NOT_APPLICABLE` handling instead of counting only populated fields.

### 9.4. Tracing conflicting assertions

~~~sql
WITH params AS (
    SELECT
      TIMESTAMPTZ '2026-12-10 12:00:00+00'
        AS valid_as_of,
      TIMESTAMPTZ '2026-12-10 12:00:00+00'
        AS known_as_of
)
SELECT
    a.assertion_id, a.source_system,
    a.source_entity_id, m.canonical_id,
    a.attribute_name, a.raw_value,
    a.evidence_status, a.valid_from, a.valid_to,
    a.observed_at
FROM dq_entity_assertions AS a
JOIN dq_entity_aliases AS m
  ON m.source_system = a.source_system
 AND m.source_entity_id = a.source_entity_id
CROSS JOIN params AS p
WHERE m.canonical_id = 'GLOBAL-100'
  AND a.attribute_name = 'billing_address'
  AND a.evidence_status = 'VERIFIED'
  AND a.valid_from <= p.valid_as_of
  AND (a.valid_to IS NULL
       OR p.valid_as_of < a.valid_to)
  AND a.observed_at <= p.known_as_of
ORDER BY a.assertion_id;
~~~

Returns **A06, A07**, both currently VERIFIED. When resolving, contact the owner and check: do both systems actually refer to the same `billing_address` semantic, did one expire without closing its interval, or was the initial canonical merge wrong?

### 9.5. Unverified sources must not override VERIFIED sources

~~~sql
SELECT
    assertion_id,
    source_system,
    raw_value,
    evidence_status,
    valid_from,
    valid_to
FROM dq_entity_assertions
WHERE attribute_name = 'phone'
ORDER BY assertion_id;
~~~

- A03 is an old VERIFIED number **expired** by Dec 10.
- A04 is a new VERIFIED number, **currently effective**.
- A05 is an old UNVERIFIED number; even though it **arrived recently**, it must not override A04.

If Support later supplies **VERIFIED evidence** for the old number effective at the same time, conservative policy flags **CONFLICT** rather than silently replacing A04.

## 10. PostgreSQL: Two Historical Queries for the Same Date

### 10.1. Inspecting address evidence at valid time Dec 06

The query below varies both cutoffs to compare **as-was-known** against **restated history**. Create two parameter rows with `VALUES`:

~~~sql
WITH cutoffs(label, valid_as_of, known_as_of) AS (
    VALUES
      ('AS_WAS_KNOWN',
       TIMESTAMPTZ '2026-12-06 12:00:00+00',
       TIMESTAMPTZ '2026-12-06 12:00:00+00'),
      ('RESTATED_ON_DEC10',
       TIMESTAMPTZ '2026-12-06 12:00:00+00',
       TIMESTAMPTZ '2026-12-10 12:00:00+00')
),
eligible AS (
    SELECT
        p.label,
        BTRIM(a.raw_value) AS value_text
    FROM cutoffs AS p
    JOIN dq_entity_assertions AS a
      ON a.attribute_name = 'billing_address'
     AND a.evidence_status = 'VERIFIED'
     AND a.raw_value IS NOT NULL
     AND a.valid_from <= p.valid_as_of
     AND (a.valid_to IS NULL
          OR p.valid_as_of < a.valid_to)
     AND a.observed_at <= p.known_as_of
    JOIN dq_entity_aliases AS m
      ON m.source_system = a.source_system
     AND m.source_entity_id = a.source_entity_id
    WHERE m.canonical_id = 'GLOBAL-100'
)
SELECT
    label,
    COUNT(DISTINCT value_text) AS distinct_values,
    CASE
      WHEN COUNT(DISTINCT value_text) > 1
        THEN 'HOLD_CONFLICT'
      WHEN COUNT(DISTINCT value_text) = 1
        THEN 'RESOLVED'
      ELSE 'UNKNOWN_NO_VERIFIED_VALUE'
    END AS result,
    CASE
      WHEN COUNT(DISTINCT value_text) = 1
        THEN MIN(value_text)
    END AS golden_value
FROM eligible
GROUP BY label
ORDER BY label;
~~~

Results:

~~~text
AS_WAS_KNOWN:    distinct_values=1, RESOLVED,
                 golden_value="12 Lê Lợi, Q.1"
RESTATED_ON_DEC10: distinct_values=2, HOLD_CONFLICT,
                   golden_value=NULL
~~~

**Important query note:** because `eligible` has rows in **both branches** of the sample data, `GROUP BY label` returns both branches. In real systems, a branch with **0 candidates** disappears if you start from `eligible`. `LEFT JOIN` from `cutoffs` or the expected field list to return `UNKNOWN` instead of dropping missing cases.

### 10.2. Inspecting phone before and after change date

~~~sql
WITH days(label, as_of_at) AS (
    VALUES
      ('BEFORE_CHANGE',
       TIMESTAMPTZ '2026-12-07 12:00:00+00'),
      ('AFTER_CHANGE',
       TIMESTAMPTZ '2026-12-10 12:00:00+00')
)
SELECT
    d.label,
    a.assertion_id,
    a.raw_value AS phone_value
FROM days AS d
JOIN dq_entity_assertions AS a
  ON a.attribute_name = 'phone'
 AND a.source_system = 'CRM'
 AND a.evidence_status = 'VERIFIED'
 AND a.valid_from <= d.as_of_at
 AND (a.valid_to IS NULL OR d.as_of_at < a.valid_to)
 AND a.observed_at <=
     TIMESTAMPTZ '2026-12-10 12:00:00+00'
ORDER BY d.label, a.assertion_id;
~~~

Expected: `BEFORE_CHANGE → A03/0901002003`; `AFTER_CHANGE → A04/0901002004`. The query intentionally fixes `known_as_of=10/12` for **both** to evaluate history using current knowledge.

If asked "what was known on Dec 08 at noon?", assertion A04 was only observed on Dec 09, so the system **did not yet know the new number**, even though A04's `valid_from` is Dec 08. Properly distinguishing both time axes is essential when interpreting audit reports.

## 11. Storing Golden Records with Provenance and Status Instead of Values Alone

### 11.1. Recommended schema pattern

A data product can govern information field by field:

~~~text
canonical_id
attribute_name
value_text
resolution_status
valid_from
valid_to
known_from
known_to
source_assertion_ids
source_systems
evidence_policy_version
normalization_version
matching_model_version
run_id
snapshot_id
resolved_at
resolved_by / owner
reason_code
~~~

In a **bitemporal** design, `known_from/known_to` must be managed consistently via a transaction log or append-only mechanism. Never take `updated_at` and pretend it is both "valid from" and "recorded from".

### 11.2. Do not collapse all attributes into one "winning source record"

If CRM has a trusted phone while Billing has a trusted tax ID, the golden record can pick **each field from a different source** per contract. Every field must keep its own source, evidence, and effective conditions.

**Never store just `golden_record.source_system='CRM'`** when attributes actually originate from different sources. Field-level provenance is vital for conflict investigation.

### 11.3. Alerting when an already-published value transitions to HOLD

Suppose address `12 Lê Lợi` was published on Dec 06. On Dec 07 an assertion arrives from CRM stating a different address was also valid from Dec 05. The pipeline must not silently flip the old value to NULL without notification.

A safe approach:

1. Preserve the old published snapshot.
2. Create a new `HOLD_CONFLICT` evaluation with `first_seen_at`, `effective_from`, and the list of conflicting assertions.
3. Classify downstream consumers: some tolerate a **last-known** value flagged `STALE/PROVISIONAL`; others **must block** because billing/legal compliance is affected.
4. Decide publication/alerts per policy and owner.
5. Once resolved, record a correction event, new version, and **reconcile impacted reports**.

Never hide a conflict by displaying the old value as if **still VERIFIED without dispute**.

## 12. Java 17: Temporal and Provenance-Aware Attribute Resolution

The Java 17 example below uses the exact same 16 assertions, three aliases, and eight fields. It **performs no fuzzy matching**; identity `GLOBAL-100` is already confirmed upstream. The program resolves **attributes of the same canonical entity** under a conservative policy.

### 12.1. Complete code

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class TemporalAttributeResolver {

    enum Evidence { VERIFIED, UNVERIFIED, REDACTED }
    enum State {
        RESOLVED, HOLD_CONFLICT, UNKNOWN_NO_VERIFIED_VALUE
    }

    record SourceKey(String system, String sourceId) {}

    record Assertion(
        String id,
        SourceKey source,
        String attribute,
        String rawValue,
        Evidence evidence,
        Instant validFrom,
        Instant validTo,
        Instant observedAt
    ) {}

    record Outcome(
        State state,
        String value,
        List<String> evidenceIds
    ) {}

    private static Instant instant(String text) {
        return Instant.parse(text);
    }

    private static Assertion a(
        String id, String system, String localId,
        String attribute, String value, Evidence evidence,
        String validFrom, String validTo, String observedAt
    ) {
        return new Assertion(
            id, new SourceKey(system, localId), attribute,
            value, evidence, instant(validFrom),
            validTo == null ? null : instant(validTo),
            instant(observedAt)
        );
    }

    // The example permits only removing outer ASCII spaces.
    private static String normalized(String raw) {
        if (raw == null) return null;
        int start = 0;
        int end = raw.length();
        while (start < end && raw.charAt(start) == ' ') {
            start++;
        }
        while (end > start && raw.charAt(end - 1) == ' ') {
            end--;
        }
        return start == end ? null : raw.substring(start, end);
    }

    private static boolean validAt(Assertion a, Instant at) {
        return !a.validFrom().isAfter(at)
            && (a.validTo() == null || at.isBefore(a.validTo()));
    }

    static Map<String, Outcome> resolve(
        String canonicalId,
        List<String> expectedFields,
        Map<SourceKey, String> verifiedAliases,
        List<Assertion> assertions,
        Instant validAsOf,
        Instant knownAsOf
    ) {
        Set<String> expected = new HashSet<>(expectedFields);
        if (expected.size() != expectedFields.size()) {
            throw new IllegalArgumentException(
                "Duplicated expected attribute name");
        }

        // Field -> normalized value -> assertions backing that value.
        Map<String, Map<String, List<Assertion>>> byField =
            new HashMap<>();
        Set<String> assertionIds = new HashSet<>();

        for (Assertion item : assertions) {
            if (item.id() == null || !assertionIds.add(item.id())) {
                throw new IllegalArgumentException(
                    "Duplicate or missing assertion id");
            }
            if (item.validTo() != null &&
                !item.validTo().isAfter(item.validFrom())) {
                throw new IllegalArgumentException(
                    "Invalid valid interval: " + item.id());
            }

            String mapped = verifiedAliases.get(item.source());
            if (mapped == null) {
                throw new IllegalArgumentException(
                    "Unmapped alias in input: " + item.source());
            }
            if (!mapped.equals(canonicalId)
                || !expected.contains(item.attribute())
                || item.observedAt().isAfter(knownAsOf)
                || !validAt(item, validAsOf)
                || item.evidence() != Evidence.VERIFIED) {
                continue;
            }
            String candidate = normalized(item.rawValue());
            if (candidate == null) continue;

            byField
                .computeIfAbsent(
                    item.attribute(), k -> new HashMap<>())
                .computeIfAbsent(
                    candidate, k -> new ArrayList<>())
                .add(item);
        }

        Map<String, Outcome> answer = new LinkedHashMap<>();
        for (String field : expectedFields) {
            Map<String, List<Assertion>> values =
                byField.getOrDefault(field, Map.of());

            if (values.isEmpty()) {
                answer.put(field, new Outcome(
                    State.UNKNOWN_NO_VERIFIED_VALUE,
                    null,
                    List.of()
                ));
                continue;
            }

            List<String> evidence = values.values().stream()
                .flatMap(List::stream)
                .map(Assertion::id)
                .sorted()
                .toList();

            if (values.size() > 1) {
                // No arbitrary winner among conflicting VERIFIED values.
                answer.put(field, new Outcome(
                    State.HOLD_CONFLICT, null, evidence
                ));
                continue;
            }

            // All verified candidates have the SAME value.
            // Choose value without preferring a source merely by recency.
            String oneValue = values.keySet().iterator().next();
            answer.put(field, new Outcome(
                State.RESOLVED, oneValue, evidence
            ));
        }
        return answer;
    }

    private static void print(
        String label, Map<String, Outcome> evaluated
    ) {
        long resolved = evaluated.values().stream()
            .filter(o -> o.state() == State.RESOLVED).count();
        long conflicted = evaluated.values().stream()
            .filter(o -> o.state() == State.HOLD_CONFLICT).count();
        long unknown = evaluated.values().stream()
            .filter(o ->
                o.state() == State.UNKNOWN_NO_VERIFIED_VALUE
            ).count();

        System.out.println(label);
        for (var entry : evaluated.entrySet()) {
            System.out.println(
                entry.getKey() + " => " +
                entry.getValue().state() + " / " +
                entry.getValue().value() + " / " +
                entry.getValue().evidenceIds());
        }
        System.out.printf(
            "tracked=%d resolved=%d conflict=%d unknown=%d%n",
            evaluated.size(), resolved, conflicted, unknown
        );
    }

    public static void main(String[] args) {
        String d01 = "2026-12-01T00:00:00Z";
        String d02 = "2026-12-02T00:00:00Z";
        String d05 = "2026-12-05T00:00:00Z";
        String d07 = "2026-12-07T00:00:00Z";
        String d08 = "2026-12-08T00:00:00Z";
        String d09 = "2026-12-09T00:00:00Z";

        Map<SourceKey, String> aliases = Map.of(
            new SourceKey("CRM","C-007"), "GLOBAL-100",
            new SourceKey("BILLING","B-041"), "GLOBAL-100",
            new SourceKey("SUPPORT","S-099"), "GLOBAL-100"
        );

        List<String> fields = List.of(
            "legal_name", "phone", "billing_address",
            "country_code", "email", "tax_id",
            "industry_code", "website"
        );

        List<Assertion> rows = List.of(
            a("A01","CRM","C-007","legal_name",
              "Công ty Hoa Sen", Evidence.VERIFIED,
              d01,null,d01),
            a("A02","BILLING","B-041","legal_name",
              "Công ty Hoa Sen", Evidence.VERIFIED,
              d01,null,d02),
            a("A03","CRM","C-007","phone",
              "0901002003", Evidence.VERIFIED,
              d01,d08,d01),
            a("A04","CRM","C-007","phone",
              "0901002004", Evidence.VERIFIED,
              d08,null,d09),
            a("A05","SUPPORT","S-099","phone",
              "0901002003", Evidence.UNVERIFIED,
              d09,null,d09),
            a("A06","BILLING","B-041","billing_address",
              "12 Lê Lợi, Q.1", Evidence.VERIFIED,
              d01,null,d02),
            a("A07","CRM","C-007","billing_address",
              "15 Lê Lợi, Q.1", Evidence.VERIFIED,
              d05,null,d07),
            a("A08","CRM","C-007","country_code",
              "VN", Evidence.VERIFIED,
              d01,null,d01),
            a("A09","SUPPORT","S-099","country_code",
              null, Evidence.UNVERIFIED,
              d09,null,d09),
            a("A10","CRM","C-007","email",
              "contact@hoasen.vn", Evidence.VERIFIED,
              d01,null,d02),
            a("A11","SUPPORT","S-099","email",
              "support@hoasen.vn", Evidence.UNVERIFIED,
              d09,null,d09),
            a("A12","CRM","C-007","tax_id",
              "0312345678", Evidence.VERIFIED,
              d01,null,d01),
            a("A13","BILLING","B-041","tax_id",
              "0312345678", Evidence.VERIFIED,
              d01,null,d02),
            a("A14","SUPPORT","S-099","industry_code",
              null, Evidence.UNVERIFIED,
              d09,null,d09),
            a("A15","CRM","C-007","industry_code",
              "RETAIL", Evidence.VERIFIED,
              d01,null,d01),
            a("A16","SUPPORT","S-099","website",
              null, Evidence.UNVERIFIED,
              d09,null,d09)
        );

        String entity = "GLOBAL-100";
        Instant current = instant("2026-12-10T12:00:00Z");
        print("CURRENT", resolve(
            entity, fields, aliases, rows, current, current
        ));

        Instant validPast = instant("2026-12-06T12:00:00Z");
        print("AS_WAS_KNOWN", resolve(
            entity, fields, aliases, rows,
            validPast, validPast
        ));
        print("RESTATED_ON_DEC10", resolve(
            entity, fields, aliases, rows,
            validPast, current
        ));
    }
}
~~~

### 12.2. Key outputs

At the current snapshot:

~~~text
CURRENT
legal_name => RESOLVED / Công ty Hoa Sen / [A01, A02]
phone => RESOLVED / 0901002004 / [A04]
billing_address => HOLD_CONFLICT / null / [A06, A07]
country_code => RESOLVED / VN / [A08]
email => RESOLVED / contact@hoasen.vn / [A10]
tax_id => RESOLVED / 0312345678 / [A12, A13]
industry_code => RESOLVED / RETAIL / [A15]
website => UNKNOWN_NO_VERIFIED_VALUE / null / []
tracked=8 resolved=6 conflict=1 unknown=1
~~~

For `AS_WAS_KNOWN` at valid/known Dec 06: `phone=0901002003` (A03) and `billing_address=12 Lê Lợi, Q.1` (A06). For `RESTATED_ON_DEC10` at valid Dec 06 yet known Dec 10, `billing_address=HOLD_CONFLICT` (A06, A07).

In code, `evidenceIds` is sorted ascending by ID for traceability. When multiple VERIFIED assertions **agree on value**, the algorithm does not pick one source as the "sole source" but preserves all supporting evidence.

### 12.3. Limitations of the example

- No fuzzy matching or self-verification of aliases: the three-source→canonical mapping is an **approved input**. Judging mapping correctness is a separate workflow.
- `Evidence.VERIFIED` in the example is a **static status**. Production may need verification status history, evidence revocation, access controls, and record-time versioning.
- `normalized()` only trims leading/trailing ASCII spaces. Email, phone, address, name, and tax ID need rules **per attribute/source/version**; never blindly strip diacritics, fold case, or drop leading zeros.
- The program loads all assertions into RAM. Large datasets require SQL/stream processing partitioned by canonical ID and attribute, snapshots/checkpoints, and late-update handling.
- `valid_from`/`valid_to` in the example are already trustworthy. If a source provides only `updated_at` without effective time, use **UNKNOWN_VALID_TIME** or an explicit inference policy—never assume `updated_at` equals effective time.
- `RESOLVED` proves **absence of conflict within the observed VERIFIED assertions**, not that the attribute is real-world ground truth; accuracy needs independent authoritative sources and periodic checks.
- For multi-valued fields, model element sets/relationships rather than forcing a single value.
- Transitions from RESOLVED to CONFLICT require **alerts, hold/publish policies, and auditing**, not merely mutating an in-memory value.

## 13. Organizing Change History and Handling Merge/Split

### 13.1. Append-only assertion log and projection

A common architecture:

~~~text
Source events / immutable raw
    -> Identity links (verified, versioned)
    -> Attribute assertions (value, validity, knowledge)
    -> Attribute resolver by canonical + field + as-of + cutoff
    -> Golden attribute projection / history
    -> Consumers and monitoring
~~~

**Raw should never be edited** whenever a golden attribute changes. When errors are discovered, emit correction/retraction events and rebuild projections against the new snapshot.

### 13.2. Late-arriving evidence

If assertion A07 arrives on Dec 07 yet is effective from Dec 05, the system must:

1. Record `observed_at=07/12`, `valid_from=05/12`.
2. Identify snapshots/partitions from Dec 05 onward that may be affected.
3. Re-evaluate **impacted attributes**, not merely update one current golden row.
4. Retain previously published versions and issue a **CORRECTED/RESTATED** version when policy requires.
5. Check whether downstream already used the old address to issue invoices/deliveries and handle per business responsibility.
6. Measure `late_evidence_count`, `correction_lag`, and impacted counts to monitor timeliness.

### 13.3. False merges and unmerging

Suppose two distinct customers are wrongly matched into `GLOBAL-100`. Picking `tax_id` from one source could misattribute all of the other customer's orders/invoices.

Safe procedure when a false merge is detected:

- **Preserve all source IDs**, original links, and raw assertions.
- Lock or restrict high-risk golden record usage.
- Investigate match evidence and canonical entity boundaries.
- Create a versioned **unmerge/split decision** with effective time, reviewer, and handling conditions.
- Reassign source aliases and assertions to appropriate canonical IDs per evidence.
- Recompute downstream FKs, customer segments, KPIs, permissions, and impacted reports.
- Persist identity-graph change history and false-merge metrics for auditing.

Never delete old links without trace; equally, never assign all assertions to a new canonical entity until identity is resolved.

### 13.4. True merge when identities coincide

When two canonical IDs genuinely refer to the same object, merge the **identity graph** and re-run attribute survivorship from original assertions. Never treat an already-aggregated golden record as the "raw truth" for the new entity while losing hidden conflicts and provenance.

### 13.5. Tax IDs and sensitive keys

In some business models, tax IDs provide strong evidence for legal entities, yet **scope and stability depend on laws and industry regulations**. Before using tax IDs to auto-merge, establish policies for branches, legal-entity changes, mistyped tax IDs, regions, time, and sensitive data. Never treat matching raw IDs across two namespaces as automatic verification without source checks.

## 14. Controlling False Positives, False Negatives, and Attribute Quality

### 14.1. Matching errors differ from survivorship errors

| Issue | Example | Metric / countermeasure |
|---|---|---|
| **False merge** | Two distinct entities merged | Match precision, high-risk review, unmerge audit |
| **False split** | One entity has two canonical IDs | Identity recall/completeness, duplicate cluster review |
| **Wrong value winner** | Picked old address despite newer effective evidence | Attribute accuracy and override audit |
| **Unresolved conflict** | Two VERIFIED addresses concurrently effective | Conflict rate, age, severity |
| **Missing verified attribute** | No verified website | Coverage by field and segment |
| **Incorrect temporal version** | Old phone chosen for Dec 10 | Temporal as-of tests |
| **Late correction** | Dec 05 evidence arriving Dec 07 | Correction lag, snapshot restatement |
| **Stale publication** | Downstream still using old phone | Freshness, propagation latency |

A match model can raise recall at the cost of more false merges; choose thresholds by risk. Never use an `overall DQ score` to mask a wrong merge involving legal data or access permissions.

### 14.2. Three verification layers

1. **Identity layer:** alias mapping, namespace, effective time, false merge/split, confidence/reviewer.
2. **Attribute layer:** field semantics, valid values, missingness state, conflict, source evidence, valid/knowledge time.
3. **Publication layer:** golden value, `RESOLVED/HOLD/UNKNOWN` status, correction history, downstream impact.

A golden record with **every column populated** does not necessarily pass all three layers. A value with clear provenance is also not guaranteed accurate: verify against authoritative records.

## 15. Metrics, SLOs, and Measurement Denominators

### 15.1. Suggested metrics

| Metric | Unit and denominator | Meaning |
|---|---|---|
| `verified_alias_coverage` | Source IDs in expected population | Share with verified mapping |
| `unmatched_source_records` | Source records | Records not yet mapped to canonical |
| `attribute_resolved_rate` | `canonical_id × tracked_attribute × snapshot` | Share of fields with a sufficiently trusted single value |
| `attribute_conflict_rate` | Tracked field set | Fields with disagreeing VERIFIED candidates |
| `attribute_unknown_rate` | Tracked field set | Fields lacking any VERIFIED value |
| `verified_assertion_coverage` | Eligible assertions | Level of verified evidence |
| `conflict_age_p95` | Open conflicts | Backlog age requiring investigation |
| `late_assertion_count` | Assertions per window | Data arriving past valid time/cutoff |
| `temporal_overlap_count` | Field/source/entity groups | Same-source versions abnormally overlapping in effective time |
| `golden_restatement_count` | Golden attribute versions | Count of historical revisions |
| `unmerge_count` | Canonical decisions | Risk indicator for false merges |
| `downstream_stale_count` | Consumer targets | Publications not yet receiving corrections |
| `field_provenance_coverage` | RESOLVED values | Share carrying assertion IDs/rule version |
| `source_manifest_gap` | Expected IDs | Missing source records, not just missing fields |

Slice by `attribute_name`, `source_system`, tenant, business date, rule version, risk level, and canonical group (aggregated). **Never attach customer IDs or personal data as metric labels** on general dashboards; keep trace lookup behind access control.

### 15.2. Illustrative formulas

Let \(F\) be the set of `(canonical_id, attribute_name)` pairs **within the snapshot's contract**; \(R\), \(C\), \(U\) are the mutually disjoint sets of RESOLVED, CONFLICT, and UNKNOWN states:

\[
|F|=|R|+|C|+|U|
\]

\[
\operatorname{ResolvedRate}=\frac{|R|}{|F|},
\quad
\operatorname{ConflictRate}=\frac{|C|}{|F|},
\quad
\operatorname{UnknownRate}=\frac{|U|}{|F|}.
\]

For this lab:

\[
|F|=8,\quad |R|=6,\quad |C|=1,\quad |U|=1.
\]

Thus `ResolvedRate=75%`, `ConflictRate=12.5%`, `UnknownRate=12.5%`.

**Valid only when** all applicable fields are included in \(F\). If a field is NOT_APPLICABLE per policy, report it separately and exclude it from the denominator **with justification**; never omit a field merely because a source did not send it.

If \(F=0\), report `NO_EVALUABLE_FIELDS` or `NO_DATA` rather than defaulting to 100%.

### 15.3. Illustrative SLOs

An organization might specify:

- **100% of RESOLVED golden values** carry assertion IDs, sources, rule version, valid time, and cutoff.
- **0 unresolved VERIFIED conflicts** silently collapsed into a single value for legal/critical attributes.
- **≥99.5% of required fields** RESOLVED on the final snapshot, across approved critical data elements.
- `HIGH` conflicts assigned to owners within SLA; corrections impacting billing/permissions trigger immediate alerts.
- **100% of unmerges** carry audit trails and lists of consumers needing updates.

Thresholds are **illustrative only**. Confirm usage purpose, error impact, grace periods, and source capabilities before operating. For access rights or financial transactions, hard gates may be needed **even at tiny conflict rates**.

### 15.4. Timeliness when attributes change

Distinguish:

- `valid_from`: when the value becomes effective.
- `observed_at`: when the system learns the assertion.
- `resolved_at`: when the resolver completes.
- `published_at`: when consumers can access the new version.
- `corrected_at`: when a published version is amended.

`observed_at - valid_from` reflects ingestion lag **provided both timestamps have reliable semantics and synchronized clocks**. It does not replace E2E latency to users; `published_at - valid_from` shows delay to the serving point. Never fake lower latency by setting `valid_from=now()`.

## 16. Pitfalls to Avoid

| Mistake | Why is it dangerous? | Proper replacement |
|---|---|---|
| `COALESCE(CRM.phone,BILLING.phone)` for every field | First source may be stale or unverified | Survivorship by field/evidence/valid time |
| Using `MAX(updated_at)` to pick golden value | Late-arriving timestamp does not mean newly effective | Pin valid time and knowledge cutoff |
| NULL from one source overwrites VERIFIED another | Omitting a field is not a deletion request | Separate NO_OP/UNKNOWN/EXPLICIT_CLEAR |
| Filling all missing values with `UNKNOWN` | Can falsely match identities/join keys | Keep status and never use sentinel as ID |
| `DISTINCT` after joining multiple aliases | Hides duplicate mappings or conflicting temporal links | Check mapping grain and overlap |
| Picking an address via `MIN(value)` | Lexicographical order has no business meaning | HOLD or evidence-backed authoritative policy |
| Picking latest source for tax ID | May be a typo or replay | Verify legal evidence and effective period |
| Lowercasing all emails/IDs | Can alter semantics and create collisions | Field/source-specific standardization |
| Treating differing phones as two customers | Phones change over time and can be shared | Multi-evidence matching, not single-field |
| Treating matching phone as guaranteed same customer | Phone numbers can be reassigned | Multi-source and temporal identity evidence |
| Omitting effective dates when joining SCD2 | One fact joins multiple versions | As-of join and overlap checks |
| Using valid time as ingestion time | Cannot reproduce as-was-known | Maintain both time axes |
| Overwriting history upon receiving corrections | Loses past cutoff reports | Versioned restatement + audit |
| Publishing conflicts labeled as VERIFIED | Fake accuracy | HOLD_CONFLICT and expose confidence level |
| Measuring only populated fields | Unknown fields vanish, inflated rates | Expected field universe from contract |
| Watching global matching accuracy only | Critical false merges get hidden | Guardrails per CDE and cohort |
| Auto-merging on fuzzy name similarity | Easily merges two distinct legal entities | Candidates + verification/review |
| Lacking an unmerge procedure | Fixing a bad match is costly and unauditable | Versioned identity graph, lineage |
| Ignoring downstream impact | Corrections fail to reach billing/reports | Impact analysis + propagation SLO |

## 17. Incident Playbook for Missing or Conflicting Attributes

1. **Lock scope:** canonical ID, source aliases, attribute, snapshot, `valid_as_of`, and `known_as_of`.
2. **Verify mapping:** do the source IDs truly represent the same object? Are there false merges/splits or overlapping aliases?
3. **Categorize issue:** missing/unknown, invalid, unverified, expired, true conflict, or valid change over time.
4. **Gather evidence:** assertion IDs, raw references, sources, `evidence_status`, valid interval, record/knowledge time, reference version.
5. **Check field semantics:** billing vs. shipping, legal vs. display name, contact vs. invoice email, primary vs. secondary phone.
6. **Check authoritative policy:** is there a designated authoritative source for this field, at this time, with which documentary proof?
7. **If unadjudicated:** HOLD or `UNKNOWN` with reason; never pick a value just because an API demands non-NULL.
8. **If wrong identity found:** reopen matching, consider unmerging, rather than patching a single column.
9. **Versioned update:** correction/retraction event, rule version, valid/knowledge time, and owner decision.
10. **Recompute downstream:** FKs, analytics, billing, permissions, segmentation, data products, and impacted snapshots.
11. **Re-measure and reconcile:** conflict rate, unknown rate, attribute accuracy, coverage, time-to-resolution, and publication lag.
12. **Preserve history:** before/after states, approver, timestamp, impact, and consumer notifications.

### 17.1. Sample exception record

~~~text
rule_id: DQ-ENTITY-ATTRIBUTE-CONFLICT-01
rule_version: v1
canonical_id: GLOBAL-100
attribute_name: billing_address
valid_as_of: 2026-12-10T12:00:00Z
known_as_of: 2026-12-10T12:00:00Z
candidate_assertions: [A06, A07]
verified_candidate_count: 2
distinct_verified_values: 2
resolution_status: HOLD_CONFLICT
reason_code: VERIFIED_VALUES_DISAGREE
owner: Customer Master Data Owner
disposition: HOLD_AND_REVIEW
downstream_impact: BILLING_ADDRESS
~~~

With real data, avoid writing addresses/IDs/phones into unrestricted operational logs. Raw evidence access requires appropriate auditing.

## 18. Practice Exercises with Solutions

### Exercise A — Should a missing attribute overwrite?

CRM verified `country_code=VN`; Support later sends `country_code=NULL` with no explicit deletion operation.

**Question:** should golden country become NULL under "latest record"? If Support uses PATCH with `field_present=false`, does the logic differ?

**Answer:** **No.** Support's unverified NULL does not overwrite CRM VERIFIED. With PATCH `field_present=false`, it is even clearer: usually **do not update the attribute**, not delete. Only a valid `EXPLICIT_CLEAR` event per contract and source permissions may clear an active value; require version, timestamp, and evidence.

### Exercise B — Phone number changing over time

CRM has A03 `0901002003` VERIFIED effective `[01/12,08/12)`, A04 `0901002004` VERIFIED `[08/12,∞)`; Support has an old UNVERIFIED number from 09/12.

**Questions:**

1. On Dec 07, given evidence known through Dec 10, which phone is right?
2. On Dec 10, which phone is RESOLVED?
3. Should Support's number be used as the latest?
4. If both A03 and A04 were VERIFIED and overlapped due to a mistyped `valid_to`, what should happen?

**Answers:** (1) **0901002003**. (2) **0901002004**. (3) No; Support is UNVERIFIED and reports an old number. (4) Detect the overlap, mark `HOLD_CONFLICT` across overlapping timestamps, investigate change history, and fix valid intervals with an audit trail; never pick by ingestion order.

### Exercise C — Late-discovered address conflict

Billing A06 `12 Lê Lợi, Q.1` VERIFIED from 01/12, observed 02/12. CRM A07 `15 Lê Lợi, Q.1` VERIFIED from 05/12, observed 07/12.

**Question:** evaluate `billing_address` at **valid_as_of 06/12** for `known_as_of=06/12` and `known_as_of=10/12`.

**Answer:** (1) **RESOLVED 12 Lê Lợi** per what the system knew on Dec 06. (2) **HOLD_CONFLICT** using evidence through Dec 10, since A07 was effective from Dec 05. Never silently overwrite past historical results; issue a corrected/restated revision.

### Exercise D — Counting golden attribute metrics

A canonical entity has 8 tracked fields: 6 RESOLVED, 1 CONFLICT, 1 UNKNOWN.

**Question:** what are the resolved, conflict, and unknown rates? Can `75%` be called the match precision of the entity matching model? If `website` is dropped from the field list for lacking data, how is the rate distorted?

**Answer:** RESOLVED = **6/8 = 75%**, CONFLICT = **1/8 = 12.5%**, UNKNOWN = **1/8 = 12.5%**. This is an **attribute** rate within one golden record, not pairwise match accuracy. Dropping the empty `website` field turns it into **6/7 ≈ 85.71%**, falsely inflating quality by removing failing fields from the denominator.

### Exercise E — Two sources with the same tax ID

CRM and Billing both report `tax_id="0312345678"`, both VERIFIED and concurrently effective. Each source has a distinct assertion ID.

**Question:** is this an erroneous duplicate? What does the golden field need for traceability?

**Answer:** These are **two consistent assertions with the same value**, not an erroneous duplicate at assertion grain; golden `tax_id` can be RESOLVED to one value. Retain **both A12 and A13** as provenance, along with verification status, valid interval, and policy version.

### Exercise F — Suspected false merge

Two sources map to `GLOBAL-100`, yet one has VERIFIED `tax_id` `0312345678` and the other has VERIFIED `0700000999`, and the owner confirms two tax IDs cannot belong to the same legal entity concurrently.

**Question:** should we pick the more recently updated tax ID and keep the old canonical entity?

**Answer:** **No.** This likely signals an identity resolution error; `HOLD` and **reopen matching**, inspect legal evidence, source namespaces, effective periods, and consider split/unmerge. Picking one tax ID risks attributing orders or access rights to the wrong legal entity.

### Exercise G — SQL dropping the UNKNOWN field

A query starts from `SELECT attribute_name FROM assertions WHERE evidence_status='VERIFIED'` and computes the RESOLVED field rate. `website` has no VERIFIED assertion and disappears.

**Question:** what is wrong, and how do you fix it?

**Answer:** **The denominator includes only evidenced fields**, omitting expected fields. Build an **expected field universe** from the contract and `LEFT JOIN` to candidate stats; absent candidates must yield `UNKNOWN_NO_VERIFIED_VALUE` or justified `NOT_APPLICABLE`. Also measure source record coverage so ingestion gaps are not hidden.

### Exercise H — Overwritten history

On Dec 06, golden address published `12 Lê Lợi`. On Dec 07, a new assertion effective Dec 05 arrives and conflicts with the published value. The pipeline overwrites Dec 06 history to NULL with no version or audit.

**Question:** what is the error and how should it be handled?

**Answer:** The pipeline destroys **as-was-known reproducibility**, conflating when known with when true. Keep the old snapshot, create a **RESTATED/HOLD_CONFLICT** evaluation with valid/known cutoffs and provenance, notify downstream if billing is affected, and store a correction event.

### Exercise I — How to use confidence thresholds?

A matching model scores CRM–Billing 0.94 (0–1 scale), yet policy mandates manual review when data carries legal impact. An engineer auto-merges because 0.94 is "very high" and applies Billing across all fields.

**Question:** identify the two process errors.

**Answer:** (1) Bypassed **identity verification policy**: model scores do not replace mandatory review. (2) **Consolidated attributes without field/evidence/time rules**: even for a valid merge, Billing is not authoritative for every field. Keep as candidate/review, then apply field-level survivorship only after verified match.

## 19. Golden Tests and Implementation Checklist

### 19.1. Regression test suite

| Test | Scenario | Expected outcome |
|---|---|---|
| No verified candidate | Website NULL and UNVERIFIED | UNKNOWN, do not auto-fill |
| Same verified value | Two assertions with identical legal_name | RESOLVED, keep both evidence IDs |
| Conflict verified | Disagreeing Billing/CRM addresses | HOLD_CONFLICT, golden=NULL |
| Unverified is newer | Old Support phone observed 09/12 | Does not beat VERIFIED CRM phone |
| Past valid time | Query phone at 07/12 | Old number |
| Current valid time | Query phone at 10/12 | New number |
| As-was-known | Address at valid 06/12, known 06/12 | RESOLVED Billing address |
| Restated | Address at valid 06/12, known 10/12 | HOLD_CONFLICT |
| Half-open boundary | `valid_to=08/12`, new `valid_from=08/12` | No overlap on 08/12 |
| Missing alias | Assertion source ID unmatched | UNKNOWN/MAPPING_ERROR, no auto-merge |
| Alias conflict | One alias pointing to two canonicals concurrently | HOLD_IDENTITY_CONFLICT |
| Explicit clear | `SET` and `CLEAR` distinct from `NOT_PROVIDED` | Never swallow intentional deletions |
| Provenance | Field RESOLVED from two sources | Retain all assertion IDs and rule version |
| Late correction | Past-effective evidence arrives late | Versioned restatement and impact |
| False merge | Tax IDs cannot belong to same legal entity | Review/unmerge rather than picking one |
| Rerun | Same data, contract, cutoffs, versions | Identical state/value/evidence |

### 19.2. Checklist

- [ ] Separated **candidate matching, verified identity links, and attribute survivorship**.
- [ ] Source keys carry proper **namespace, status, valid time, and provenance**.
- [ ] Never merge entities purely on similar names/phones; critical IDs have verification policies.
- [ ] Defined **which fields are single-valued, multi-valued, required, optional, and NOT_APPLICABLE**.
- [ ] Classified **missing/null/unknown/redacted/invalid/explicit clear** prior to processing.
- [ ] Never assign shared `UNKNOWN` as a business ID or fabricate unverified attributes.
- [ ] Implemented **field-specific normalization**; kept raw, source, and rule version.
- [ ] Survivorship driven by **evidence, authoritative source, valid time, scope**, not one `updated_at` across all fields.
- [ ] Explicit **RESOLVED/HOLD_CONFLICT/UNKNOWN** decisions; never pick arbitrarily from verified conflicts.
- [ ] As-of queries support **valid_as_of and known_as_of** per use case.
- [ ] Half-open `[from,to)` intervals with explicit overlap/gap handling.
- [ ] History of **retractions/corrections** when sources amend or withdraw assertions.
- [ ] Golden fields carry assertion IDs, policy/model version, snapshot, owner, and status.
- [ ] System supports **merge/split/unmerge**, recovery, and downstream impact analysis.
- [ ] Metrics use **expected fields** from contract, not populated fields alone.
- [ ] Measure match precision/recall, attribute coverage/conflict, and temporal corrections separately.
- [ ] Guardrails for legal, financial, access-control, and personal data fields.
- [ ] Track latency from **effective time until consumers receive corrections**.
- [ ] Golden tests cover missingness, conflicts, overlaps, cutoffs, late evidence, and reruns.
- [ ] Reconcile **completeness, validity, accuracy, consistency, uniqueness, and timeliness** together.

## Key Takeaways

- **Matching the right entity does not make every attribute accurate.** Identity resolution and survivorship are two separate decisions, both requiring evidence and versioning.
- **Missing, cleared, not applicable, unverified, and conflicting attributes are distinct states.** Never use NULLs/placeholders or latest-record rules to mask them.
- **Every field needs its own rules** for authoritative sources, standardization, evidence, valid time, and handling disagreeing verified values.
- **Valid time differs from knowledge time.** Late-arriving assertions can alter how history is interpreted; preserve both as-was-known and restated snapshots.
- PostgreSQL and Java 17 help detect and evaluate per field and over time, yet trustworthy golden records also require **provenance, conflict review, unmerging, downstream checks, SLOs, and monitoring across all six DATA_QUALITY dimensions**.
