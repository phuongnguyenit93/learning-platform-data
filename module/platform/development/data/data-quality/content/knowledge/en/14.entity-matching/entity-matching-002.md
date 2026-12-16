# Attribute Selection and Data Preparation for Matching

**Chapter:** Entity Matching  
**Module:** `DATA_QUALITY`

A customer may appear in the CRM system under the name **"Nguyễn Văn An"**, in the sales app as **"Nguyen Van An"**, and in the customer care system as **"NGUYỄN  VĂN AN"**. The three rows look similar, but are they **one person**, or different people who share a name? If two rows also share a birth date, the likelihood of a match increases; however, **two people can genuinely share a name and birth date**. If both also share a family phone number, automatically merging them could leak data, corrupt transaction histories, or miscalculate loyalty points.

Conversely, the same customer may change phone numbers, get married and change names, move addresses, or have a birth date mistyped in one system. Requiring every attribute to match identically will miss many cases of the same entity.

**Entity matching / record linkage** finds records that may describe **the same real-world entity**. Before applying similarity algorithms, the most important step is **selecting meaningful attributes** and **preparing the data so that comparisons do not distort identity**.

This lesson belongs to `DATA_QUALITY`: not just format checking, but combining **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, data profiling, rules and metrics, anomaly detection, error record handling, and pipeline monitoring with SQL/Java. The scope of this lesson is **attribute design, standardization, feature engineering, and candidate preparation**; decisions to merge two entities must follow separate policies based on business impact.

## Learning Objectives

After this lesson, learners will be able to:

1. Identify **entity type, record grain, source key, and identity scope** for matching.
2. Select attributes based on **discriminative power, coverage, reliability, temporal stability, cost, and false-merge risk**.
3. Distinguish **missing values**, placeholders, masked/encrypted values, unverified values, and **conflicts between two authoritative values**.
4. Standardize **Vietnamese full names, birth dates, emails, phone numbers, addresses, and identifiers** in a controlled way, preserving raw values and transformation versions.
5. Design **multi-path blocking/candidate generation**, avoiding all-pairs comparison while still monitoring **candidate coverage**.
6. Write PostgreSQL queries to profile attribute quality, find duplicate source keys, generate candidate pairs, and extract matching evidence.
7. Write Java 17+ to produce canonical forms / weak matching keys and compare attributes using **three states: MATCH / DIFFERENT / UNKNOWN**.
8. Correctly interpret **precision, recall, candidate recall, false merge, false split, and review backlog** before publishing results.

## 1. Start from "Which Entity", Not from the Algorithm

### 1.1. Physical record is not synonymous with logical entity

| Object | Example | Grain | Rule to understand |
| --- | --- | --- | --- |
| **Ingestion attempt** | A message delivered twice by a broker. | One row per receipt. | Retries do not create a new customer. |
| **Source-system record** | CRM/customer `C-007` and APP/user `U-109`. | One record per source namespace. | Two different source keys may point to the same person. |
| **Logical entity** | The actual individual customer. | One person or organization per matching objective. | One entity can have multiple source records. |
| **Historical version** | Customer changes address from version V1 to V2. | One version of a record/entity. | Do not merge away history and effective timestamps. |
| **Contact / account** | A family shares a phone number. | One contact point or one account. | **Same contact does not necessarily mean same person**. |
| **Order/transaction** | Two orders with the same amount within one minute. | One business transaction. | Identical attributes do not prove the same transaction. |

Before matching, write a clear one-sentence **identity contract**:

> "Within tenant A, the objective is to identify `PERSON` records from CRM and APP representing **the same individual**, not the same household, phone number, address, or shared account; every link must carry evidence and verification status."

If the objective is **same household** or **same legal entity**, the attribute set and thresholds will **differ**. Do not reuse a generic "duplicate customer" model across non-equivalent entity concepts.

### 1.2. Scope and namespace are part of identity

A `source_record_id = "123"` may be issued independently by CRM and POS. The proper source record key may be:

~~~text
(tenant_id, source_system, source_record_id, source_snapshot_or_version)
~~~

Where the snapshot/version portion is only needed in **historical datasets**; if the table holds current records, grain must be defined separately.

Matching is **not necessarily** permitted across tenants. In many enterprises, it is performed only within the **same tenant** due to governance boundaries and privacy. If business rules permit cross-tenant matching, there must be a legal basis, access control, and an explicit ID contract; **do not silently drop the tenant filter** just to increase candidate counts.

### 1.3. Identity-defining keys vs. inferential attributes

| Signal type | Example | Safe usage |
| --- | --- | --- |
| **Authoritative identifier key** | Global customer ID issued by an identity service, with namespace and guarantees. | Can serve as a strong join key **when** issuance scope, integrity, and reuse policies are verified. |
| **Source record ID** | `CRM:C-007`, `APP:U-109`. | Identifies the record **within the source system**, not necessarily a cross-source entity ID. |
| **Personal attributes** | Full name, birth date, address. | Supporting evidence; matching values **do not prove** the same person. |
| **Contact attributes** | Email, phone. | Can change or be shared; distinguish "syntactically valid" from "verified ownership". |
| **Relational evidence** | Same family account, same delivery address. | Can prove a **relationship**, not by default the same identity. |
| **Counter-evidence** | Two trusted, distinct identifiers under a one-ID-per-person contract. | Can be a strong conflict, though issuance errors, reuse, and source quality still need checking. |

**Core point:** an attribute with high identifying ability inside one system **does not automatically carry** global identification power. For example, a user-verified email only proves control of the email at a point in time; it **does not prove the email permanently belongs to one person**.

## 2. Attribute Selection: Six Questions to Answer

Before choosing fields for matching, evaluate each attribute against these criteria:

| Criterion | Practical question | Risk if ignored |
| --- | --- | --- |
| **Discriminative power** | How many distinct entities share a given value? | Very common values like "Nguyễn Văn An" cause many false positives. |
| **Coverage / completeness** | How many records have non-NULL, non-placeholder, comparable values? | A rule relying on a column missing in over 60% of a source drops many true pairs. |
| **Reliability / provenance** | Was the field verified or self-reported by users? | A syntactically valid but unverified phone number may be misentered. |
| **Temporal stability** | Can the attribute change, and does it carry effective timestamps? | Email, address, and name can change; comparing mismatched points in time causes false negatives. |
| **Standardizability / comparability** | Are there clear formatting rules that preserve meaning? | Stripping name diacritics, coarsening addresses, or lowercasing full emails can cause false merges. |
| **Risk, privacy, and cost** | Does using this data require special authorization, purpose, or compute cost? | Using sensitive identifiers unlawfully or leaking PII via logs/embeddings. |

### 2.1. Discriminative power is not field length

Some long identifiers assigned as defaults, such as `UNKNOWN-0000`, can appear thousands of times with **zero discriminative power**. Conversely, a short identifier uniquely issued by an authoritative registry in a clear namespace can be highly useful.

A preliminary profiling check:

\[
\text{Coverage}(a)=
\frac{\#\text{records with valid, usable }a}
{\#\text{records in scope}}.
\]

For value \(v\) of attribute \(a\):

\[
\operatorname{Frequency}(v)=
\#\{r:r.a=v\}.
\]

Values with high `Frequency` are generally **less discriminative**; however, do not conclude duplicate IDs purely from frequency if the attribute may legitimately be shared (address, family phone).

Example across 10,000 customers:

- Surname `NGUYEN` appears in 3,000 people → low discriminative power alone.
- Birth date `1995-01-01` appears in 25 people → useful but insufficient.
- Full name + birth date co-occur in 3 people → can still be three distinct people; do not auto-merge.
- A registry-verified global ID guaranteed unique → strong evidence if authorization policy and namespace are controlled.

### 2.2. Per-source coverage matters more than a single overall rate

| Attribute | CRM usable values | APP usable values | Assessment |
| --- | ---: | ---: | --- |
| Name | 98% | 91% | Good for hints; handle diacritics/whitespace. |
| Valid birth date | 90% | 56% | Do not require DOB in **every** blocking pass. |
| **Verified** E.164 phone | 42% | 76% | Useful signal, but does not cover all pairs. |
| Parseable email | 70% | 85% | Parseable **differs from** verified ownership. |
| Standardized address | 45% | 25% | Often missing and changing; use as support. |

These are **illustrative numbers**, not benchmarks. Profile actual data by source, tenant, time, schema version, event type, and data segment. If a source never collects birth date, `DOB_MISSING` is a contextual state and cannot be treated as **different DOBs**.

### 2.3. Strong signals may still be insufficient to auto-merge

- **Verified phone** can be recycled when a carrier reassigns a number, or belong to a guardian/family account.
- **Verified email** can be a shared mailbox or change hands.
- **Address** is a location relationship, not an identity.
- **Name + birth date** can collide between two people, especially in large populations.
- **Government/ID numbers** may have input errors, differing formats, or restricted usage rights; if used, legal basis, security policies, and issuing authority reliability must be respected.

In personal data, **false merges** (merging two different people) generally carry heavier consequences than **false splits** (failing to merge two records of the same person). Rules must be designed around real risk rather than maximizing the count of merged pairs.

## 3. Attribute Profile Before Deciding to Use

An evaluation sheet should include at minimum:

| Metadata field | Content to record |
| --- | --- |
| `entity_type / scope` | PERSON, ORGANIZATION, PRODUCT...; tenant and matching objective. |
| `attribute_id` | Canonical attribute name and data source. |
| `raw_field / source_owner` | Source field, supplying service, responsible owner. |
| `semantic_definition` | Is "birth date" official document date or estimated birth year? Is "address" residential or delivery? |
| `input_type / format` | TEXT, DATE, E.164, area code, enum..., units and timezone. |
| `trust_evidence` | Self-declared, email verification, phone verification, registry check. |
| `completeness / validity` | Presence rate and contract-validity pass rate. |
| `cardinality / concentration` | Distinct value count, most common values, group distribution. |
| `temporal_behavior` | Whether value can change, effective-from date, snapshot/as-of. |
| `normalization_rule_version` | Version for handling diacritics, email, phone, date, address... |
| `match_usage` | Blocking / primary comparison / supporting signal / investigation only. |
| `privacy / retention` | Access control, retention period, safe logging, lawful processing basis. |

Not every field needs to become a "score" in a model. One attribute may be useful **solely to exclude pairs from scope**, another only to generate **candidates**, while an attribute issued by an authoritative owner can serve as a **hard constraint**.

### 3.1. Example selection table for PERSON

| Attribute | Discriminative power | Stability | Suggested role | Main risk |
| --- | --- | --- | --- | --- |
| Verified global person ID | Very high **in the right namespace** | Depends on issuance/reuse rules | Strong link, source check | Usage rights, misissued ID, change/reissuance. |
| Full name | Medium, population-dependent | Can change | Weak blocking + similarity | Common names, Vietnamese diacritics, nicknames, word order. |
| Full birth date | Medium | Usually stable, prone to typos | Complements name, separates some pairs | Colliding birth dates, source knows birth year only. |
| Contact email | Can be high when rare | Changes/shared | Candidate pass, supporting evidence | Aliases, reassignment, shared inbox. |
| Verified phone number | Can be high in a period | Changes, reassigned | Candidate pass, additional check | Shared SIM, wrong country code. |
| Address | Medium to low | Often changes | Regional hint, supports review | Multiple people at one address, complex formatting. |
| City/region | Low | Changes | Broad blocking when paired with another signal | Huge blocks, misses customers who moved. |
| Gender/title | Usually low/sensitive | May change or not fit model | Only when needed, with clear basis | Wrong inference, missing data, bias. |

Do not assign fixed system-wide weights solely from a qualitative table. Weights and thresholds must be **evaluated on labeled data for the intended purpose**, monitoring differences by source and cohort.

## 4. Data Preparation: Raw, Canonical, and Weak Candidate Keys

**Do not overwrite raw** during standardization. At least three layers should be kept:

1. **Raw:** exact value supplied by the source, with record ID, source, timestamp, and evidence.
2. **Canonical:** standardized representation with **minimal information loss** per contract.
3. **Matching/blocking key:** **intentionally relaxed** representation for finding candidate pairs; never used as an identifier or canonical value to overwrite sources.

Example:

~~~text
raw_full_name       = "  NGUYỄN   VĂN  ÂN "
display_name        = "NGUYỄN VĂN ÂN"
normalized_name     = "nguyễn văn ân"
weak_name_block_key = "nguyen van an"
normalization_ver   = "ER-NAME-v1"
~~~

The names **"Nguyễn Văn An"** and **"Nguyễn Văn Ân"** may yield **the same weak_name_block_key**. This is a **desired property of blocking** to increase the chance of bringing both rows into consideration, **not a conclusion that the two people share an identity**.

### 4.1. State categories to distinguish

| State | Example | Usage |
| --- | --- | --- |
| `PRESENT_VALID` | Birth date `1994-03-05` parses cleanly, conforms to contract. | Usable as a signal; may still be factually wrong. |
| `MISSING` | `NULL` or field omitted. | Do not compare; measure completeness. |
| `PLACEHOLDER` | `"N/A"`, `"unknown"`, `"0000000000"` per source catalog. | Do not treat identical placeholders as a match. |
| `MASKED` | `"***1234"` or masked email. | Do not use as full-match evidence; handle under dedicated policy. |
| `INVALID_FORMAT` | DOB `2026-02-30` or malformed phone. | Do not coerce into an "equal" string; route to validity checks. |
| `UNVERIFIED` | Syntactically valid email without owner confirmation. | Weaker signal than verified; do not call a definite identifier. |
| `CONFLICTING_SOURCES` | Two authoritative sources record different birth dates. | Do not auto-pick the latest date; send to review. |
| `NOT_APPLICABLE` | Organization unit has no personal birth date. | Exclude from **PERSON DOB rules**; do not count as missing. |

**MISSING does not equal DIFFERENT.** Two records both missing birth dates **are not** two pieces of evidence of matching birth dates. Likewise, two rows containing `"unknown"` must not be treated as match evidence.

### 4.2. Placeholders are a per-source policy

Source A might use `"N/A"` for missing, while Source B uses `"NONE"` as a **valid code name** in another entity type. Placeholder registries should be scoped by **source/field/version**, rather than a single global list sweeping across every attribute.

Specifically: do not blindly strip `0` across all fields. `quantity=0` can be completely valid; `birth_date='0000-00-00'` may be a legacy source marker. The same raw value carries different meaning depending on the **data contract**.

### 4.3. Canonicalization must be testable

A transformation should exhibit:

- **Determinism:** same raw + same policy/version → same output.
- **Idempotency:** re-standardizing canonical output under the same rule causes no further unintended changes.
- **Provenance:** traceable back to raw and rule version.
- **Explicit loss:** if stripping diacritics, reducing precision, or collapsing variants, label it as a **weak/derived key**, never pretend it is lossless.
- **Error state:** missing source/registry/parser → `CHECK_ERROR`, do not auto-pass.
- **Scoping:** output is valid within the proper language, namespace, and entity type.

## 5. Standardizing Vietnamese Full Names Without Erasing Identity

### 5.1. Relatively safe transformations

For a **display name** field used in matching, you can:

1. Preserve `raw_name`.
2. Normalize Unicode to **NFC** when the contract permits.
3. Trim leading/trailing whitespace and collapse multiple spaces into one.
4. Produce `name_comparison_norm` using **locale-aware lowercasing** for case-insensitive comparison.
5. Record `normalization_version`; if the engine's Unicode rules change, results can be reproduced.

Example:

~~~text
Input A: " NGUYỄN   VĂN  AN "
Input B: "Nguyễn Văn An"
Display/canonical: "Nguyễn Văn An" or case-preserved form per policy
Comparison norm:  "nguyễn văn an"
~~~

**For display names, Title Case conversion is not always necessary**: organization names, foreign names, acronyms, and capitalization semantics can be altered. You may keep `display_name` from the source with whitespace/NFC cleanup, and use a separate comparison field.

### 5.2. Diacritic folding should only be a candidate signal

A weak key can be created by stripping combining marks in Unicode NFD, mapping `đ` to `d`, and lowercasing:

~~~text
"Nguyễn Văn An" -> "nguyen van an"
"Nguyễn Văn Ân" -> "nguyen van an"
"Đỗ"           -> "do"
"Do"           -> "do"
~~~

The pairs above **are not necessarily the same person**. Diacritic folding boosts **recall at the candidate retrieval step** but can reduce **precision if used as final match evidence**.

Do not use a diacritic-folded key to replace original names in CRM or write back to customer profiles. When accent-sensitive comparison is needed, preserve the unfolded `name_comparison_norm`.

### 5.3. Name order, nicknames, and honorifics

- Vietnamese names typically follow **surname – middle name – given name**, though not every record follows this pattern.
- Foreign sources may invert name order or send only the given name.
- Prefixes/suffixes such as `Mr.`, `Bà`, `Jr.` can carry interpretive meaning rather than being meaningless noise in all contexts.
- A person may legally change names or use a nickname; different names do not prove different people.
- Two people sharing an identical full name is a real possibility; an exact name match does not prove the same person.

If splitting `family_name/given_name`, use a parser tailored to the **language/region and source data**. A single rule splitting on the first or last space across all global names will fail for many people.

## 6. Standardizing Other Attributes

### 6.1. Birth date: DATE type and precision level

Full birth dates should use `LocalDate` (Java) or `DATE` (PostgreSQL), **not** `TIMESTAMPTZ`. Do not convert `1994-03-05` into `1994-03-04T17:00Z` and compare it as a different day solely because of timezone shifts.

| Input | Handling |
| --- | --- |
| `1994-03-05` in ISO year-month-day | Strictly parse to DATE; still confirm source reliability. |
| `05/03/1994` | Parse only if the source commits to `dd/MM/yyyy`. |
| `03/05/1994` without format | `AMBIGUOUS_FORMAT` if it could be March 5 or May 3. |
| `1994` | Known **birth year**; must not pad `01-01` and call it a full DOB. |
| `2026-02-30` | `INVALID_DATE`; do not roll over to another month. |
| Masked DOB showing year only | Keep `YEAR_ONLY` precision; do not use as an exact full-date match. |

Birth date errors commonly arise from **swapped day/month entry**, defaulting to 01/01, year estimation, or source bugs. A policy may generate **correction suggestions** for review, but must not silently rewrite raw DOB into a "plausible date" and report accuracy as passed.

### 6.2. Email: do not universally apply provider-specific rules

Separate the steps:

1. Preserve `email_raw`.
2. Parse/check format against standards and what the system supports (do not treat a simple regex as a full RFC validator).
3. Standardize the **domain** via IDNA/ASCII and lowercase as appropriate.
4. Keep the **local part** per contract; many systems treat emails case-insensitively, though not every mail server guarantees identical semantics.
5. Do not by default strip dots or `+tag` in the local part: those are **provider-specific rules**, not universal standards.
6. Distinguish `SYNTAX_VALID` from `CONFIRMED_OWNER` and verification timestamp.

Example:

~~~text
Raw:       An.Nguyen+shop@Example.COM
Domain:    example.com
Local:     An.Nguyen+shop
Safe comparison key (illustrative): An.Nguyen+shop@example.com
~~~

A confirmed email may belong to a **shared inbox** or change administrator. Matching on email alone should only be a **candidate signal** or policy-governed evidence, never assumed sufficient to merge profiles.

### 6.3. Phone: use country context and an appropriate library

Inputs:

~~~text
090 123 4567
+84 90 123 4567
0084-90-123-4567
~~~

can be resolved to the same **E.164** number in a Vietnamese context, **provided** number type and source rules confirm it. However:

- Do not simply strip non-digit characters and prepend `+84`; a number may belong to another country or carry an extension.
- Do not infer country code from **server location**.
- Use a maintained library, such as an established phone parsing library with regional metadata, to parse/validate against a justified country hint.
- Record `phone_e164`, `country_hint_source`, `phone_parse_state`, `phone_verified_at`.
- **Structural validity** does not mean the number is active or owned by the person being matched.

Phone numbers can be **reassigned** or shared; if `phone_verified_at` is too old, reduce confidence according to policy.

### 6.4. Address: structural standardization without merging residents

Addresses typically contain multiple components: country, province/city, district, street, house number, unit, postal code, and informal details.

| Field | Suggested transformation | Warning |
| --- | --- | --- |
| `country_code` | ISO country code per contract. | Do not infer from the language of the name. |
| `province/city` | Versioned region codes with effective dates when needed. | Administrative boundaries can change. |
| `street_name` | Standardize Unicode/whitespace and **region-specific** abbreviations. | "St" can have multiple meanings; do not replace globally. |
| `house_no / unit` | Extract components while keeping raw. | Wrong unit can collapse two households into one address. |
| `postal_code` | Standardize by country, preserving leading zeros. | Do not cast to an integer. |
| `geo_coordinates` | Geographic coordinates, precision, and source. | Identical coordinates can be a multi-household apartment building. |

Two people living in the same house **do not mean the same entity**. A person moving houses is also not a **new entity**. Address should act as a supporting signal with effective timestamps when needed.

### 6.5. Sensitive identifiers and confidential data

When authorized to use document IDs, tax IDs, or other identifiers:

- Use only with an approved **lawful purpose, access control, and data protection safeguards**.
- Do not log these values directly in public DQ monitoring tables.
- Do not treat unsalted `SHA-256(value)` as sufficient to protect small-value-space codes from dictionary reversal.
- If secure comparison keys are required, consider **keyed HMAC under governance** or an approved tokenization service, with clear namespace and key rotation rules.
- Manage **key version** and cross-rotation comparison rules; do not treat unequal hashes across rotations as "different people".

Keep raw data and evidence in access-controlled storage, adhering to retention periods and deletion workflows per policy. Do not collect extra PII merely because it might raise algorithmic scores.

## 7. Running Example: Records That Look Similar Without Proving the Same Person

Simulated dataset:

| Record | Tenant / Source | Name | Birth date | Contact | Initial assessment |
| --- | --- | --- | --- | --- | --- |
| R01 | A / CRM | Nguyễn Văn An | 1994-03-05 | Verified phone `+84901234567` | Profile to link. |
| R02 | A / APP | Nguyen Van An | 1994-03-05 | Same verified phone | **Strong candidate**, still needs identity verification policy. |
| R03 | A / POS | Nguyễn Văn An | 1994-03-05 | Different, unverified phone | Name + DOB match, yet **insufficient** to merge. |
| R04 | A / APP | Nguyễn Văn Ân | 1994-03-05 | No phone; unverified email | After diacritic folding may share blocking key with R01, **not the same person under current evidence**. |
| R05 | A / CRM | Trần Minh Châu | None | Shared household email | Shared email is a weak candidate; do not auto-merge. |
| R06 | B / CRM | Nguyễn Văn An | 1994-03-05 | Same name/format | **Outside tenant A scope**, do not match unless policy allows. |

**Correct takeaways:**

- R01/R02 should appear in the **candidate pairs** set.
- R01/R03 may also appear via name + DOB, but must not be assumed a match.
- R01/R04 may appear if using a **weak name key**; keep diacritics intact for comparison and evaluation.
- R05 may link to **a household relationship**, not necessarily the same person.
- R06 must be blocked by **scope/tenant**.

This example intentionally **does not assert which pair is definitely the same person**: obtaining ground truth requires an authoritative person/source confirmation. That is central to preventing a candidate-generation model from turning into a profile-corruption tool.

## 8. Data Model for Profiling and Match Preparation

Suppose we have a source table at a finalized snapshot:

~~~text
raw_people(
    record_id TEXT PRIMARY KEY,          -- Global technical ID within snapshot
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_record_id TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    full_name_raw TEXT,
    birth_date_raw TEXT,
    email_raw TEXT,
    phone_raw TEXT,
    address_raw TEXT,
    country_code TEXT,
    source_updated_at TIMESTAMPTZ,
    ingested_at TIMESTAMPTZ NOT NULL
)
~~~

After standardization, the resulting table may be:

~~~text
prepared_people(
    record_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_record_id TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    prep_version TEXT NOT NULL,
    full_name_display TEXT,
    full_name_norm TEXT,                 -- preserves diacritics, for comparison
    name_block_key TEXT,                 -- diacritic-folded: candidate retrieval ONLY
    birth_date DATE,
    birth_date_state TEXT,               -- PARSED / MISSING / INVALID / ...
    email_contact_key TEXT,
    email_state TEXT,                    -- PARSED / MISSING / INVALID
    email_confirmed BOOLEAN NOT NULL DEFAULT FALSE,
    phone_e164 TEXT,
    phone_state TEXT,                    -- E164_VALID / MISSING / INVALID
    phone_verified BOOLEAN NOT NULL DEFAULT FALSE,
    city_norm TEXT,
    postal_code_norm TEXT,
    prep_at TIMESTAMPTZ NOT NULL
)
~~~

**Required assumption for this lesson's SQL:** `source_snapshot_id = 'ER-SNAP-001'` is the **finalized input set** for the matching run. `prep_version = 'ER-PREP-v1'` is one version of the preparation rules. Each `record_id` represents **one logical record to match**, not each physical retry; if the source contains multiple historical versions, select versions by `as_of`/valid-time first or design historical matching separately.

### 8.1. Ensure zero lineage loss during standardization

`record_id`, `tenant_id`, `source_system`, `source_record_id`, and `source_snapshot_id` must be carried forward intact per contract. Any join that alters namespaces or lacks a record ID must return **CHECK_ERROR/INVALID_CONTEXT**; do not fall back to joining by name just because the source ID is blank.

When standardization rules change, do not overwrite the old version of `prepared_people` and erase all traces: keep snapshots/versions or a reproducible mechanism. A new `name_block_key` can generate **completely different candidate pairs**.

## 9. PostgreSQL SQL: Profiling Attributes Before Matching

### 9.1. Measure completeness and placeholder fields by source

This query helps evaluate **which columns can serve as signals** in the snapshot being prepared:

~~~sql
SELECT
    tenant_id, source_system,
    COUNT(*) AS source_records,
    COUNT(*) FILTER (
        WHERE full_name_raw IS NULL
           OR BTRIM(full_name_raw) = ''
    ) AS missing_name,
    COUNT(*) FILTER (
        WHERE full_name_raw IS NOT NULL
          AND UPPER(BTRIM(full_name_raw)) IN (
              'N/A', 'UNKNOWN', 'KHONG RO'
          )
    ) AS name_placeholders,
    COUNT(*) FILTER (
        WHERE birth_date_raw IS NULL
           OR BTRIM(birth_date_raw) = ''
    ) AS missing_dob,
    COUNT(*) FILTER (
        WHERE email_raw IS NULL OR BTRIM(email_raw) = ''
    ) AS missing_email,
    COUNT(*) FILTER (
        WHERE phone_raw IS NULL OR BTRIM(phone_raw) = ''
    ) AS missing_phone,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE full_name_raw IS NOT NULL
              AND BTRIM(full_name_raw) <> ''
              AND UPPER(BTRIM(full_name_raw)) NOT IN (
                  'N/A', 'UNKNOWN', 'KHONG RO'
              )
        ) / NULLIF(COUNT(*), 0), 2
    ) AS usable_name_pct
FROM raw_people
WHERE source_snapshot_id = 'ER-SNAP-001'
GROUP BY tenant_id, source_system
ORDER BY source_records DESC;
~~~

**Note:**

- The placeholder list above is **illustrative only** and must be confirmed per source/field. Do not automatically treat `"UNKNOWN"` across every entity type as missing.
- `missing_email` only measures raw presence; it does not prove the email is well-formed or verified.
- A present name like `"A"` or one with invalid characters may still lack value for creating a useful feature.
- `COUNT(*)` counts **records in the snapshot**, not unique individuals; if raw has retries, check uniqueness first.

### 9.2. Check source records for duplicate keys within the snapshot

Before entity matching, verify whether each `(tenant_id, source_system, source_record_id)` has **exactly one current record** in the selected snapshot:

~~~sql
SELECT
    tenant_id, source_system, source_record_id,
    COUNT(*) AS rows_in_snapshot
FROM raw_people
WHERE source_snapshot_id = 'ER-SNAP-001'
GROUP BY tenant_id, source_system, source_record_id
HAVING COUNT(*) > 1
ORDER BY rows_in_snapshot DESC, tenant_id, source_system;
~~~

If the table intentionally holds **multiple historical versions**, multiple occurrences of the same source ID may be valid; in that case change the grain to `(source ID, version)` or select the version at `as_of`. Do not arbitrarily use `ROW_NUMBER() = 1` to hide two conflicting versions.

When the same source key has two current rows with different payloads, classify it as a **source conflict/uniqueness issue** before treating them as two entities to match.

### 9.3. Distribution of standardized names and discriminative power

Assuming `prepared_people` has been built with versions:

~~~sql
SELECT
    tenant_id,
    name_block_key,
    COUNT(*) AS records_in_block,
    COUNT(DISTINCT source_system) AS source_count,
    COUNT(DISTINCT full_name_norm) AS distinct_accent_sensitive_names
FROM prepared_people
WHERE source_snapshot_id = 'ER-SNAP-001'
  AND prep_version = 'ER-PREP-v1'
  AND name_block_key IS NOT NULL
  AND BTRIM(name_block_key) <> ''
GROUP BY tenant_id, name_block_key
HAVING COUNT(*) > 1
ORDER BY records_in_block DESC
LIMIT 50;
~~~

A `name_block_key` appearing 5,000 times is an **oversized block** if you JOIN every pair inside the block. Using a weak name during blocking can help, but **5,000 records must never be treated as the same person**. Pair counts grow as \(\frac{n(n-1)}{2}\).

### 9.4. Post-standardization data profiling must include conversion errors

~~~sql
SELECT
    tenant_id, source_system,
    COUNT(*) AS prepared_records,
    COUNT(*) FILTER (
        WHERE birth_date_state = 'PARSED'
    ) AS dob_parsed,
    COUNT(*) FILTER (
        WHERE birth_date_state = 'INVALID'
    ) AS dob_invalid,
    COUNT(*) FILTER (
        WHERE email_state = 'PARSED'
    ) AS email_parsed,
    COUNT(*) FILTER (
        WHERE email_confirmed = TRUE
    ) AS email_confirmed_records,
    COUNT(*) FILTER (
        WHERE phone_state = 'E164_VALID'
    ) AS phones_format_valid,
    COUNT(*) FILTER (
        WHERE phone_state = 'E164_VALID'
          AND phone_verified = TRUE
    ) AS phones_verified
FROM prepared_people
WHERE source_snapshot_id = 'ER-SNAP-001'
  AND prep_version = 'ER-PREP-v1'
GROUP BY tenant_id, source_system
ORDER BY prepared_records DESC;
~~~

**Do not equate a valid E.164 phone with a verified phone**, nor a `PARSED` DOB with one confirmed by an authoritative body. If parsed values are source placeholders like **01/01**, dedicated profiling/source rules are needed.

## 10. Blocking: Reducing Pair Counts While Still Finding Matching People

With \(n\) records, comparing all unordered pairs requires:

\[
\frac{n(n-1)}{2}.
\]

For 1,000,000 records, that is **499,999,500,000 pairs** (nearly 500 billion), which is generally prohibitive. **Blocking/candidate generation** selects a subset of pairs worth inspecting using keys, without asserting they are matches.

### 10.1. Single-path blocking easily misses true pairs

If candidates are only generated when **birth dates match**, every same-person pair missing DOB in one source will **never be considered**. If candidates are only generated when **diacritic-folded names match**, people who changed names or have severe typos are missed.

Therefore, use **multiple independent blocking passes**:

| Pass | Candidate generation condition | What to watch out for |
| --- | --- | --- |
| **A — verified phone** | Same `phone_e164`, contract permits matching within tenant. | Numbers can be shared/reassigned; candidate only. |
| **B — verified email** | Same `email_contact_key`, both confirmed. | Shared mailboxes and aliases require handling; do not auto-merge. |
| **C — weak name + valid DOB** | Same `name_block_key` and `birth_date`. | Common names create large blocks; DOB may be mistyped. |
| **D — name/geography or other source** | E.g., postal code + approximate name, per contract. | Add only if justified; evaluate false positives and cost. |

One pair may appear across **multiple passes**; **deduplicate candidate pairs** by `(scope, left_id, right_id, version)` while preserving the list of candidate-generation reasons.

### 10.2. PostgreSQL SQL: three controlled candidate-generation passes

This code assumes `prepared_people` has passed key checks, has one row per `record_id`, shares snapshot/normalization version, and matching is allowed only **within the same tenant**.

~~~sql
WITH scoped AS (
    SELECT *
    FROM prepared_people
    WHERE source_snapshot_id = 'ER-SNAP-001'
      AND prep_version = 'ER-PREP-v1'
      AND tenant_id IS NOT NULL
      AND BTRIM(tenant_id) <> ''
),
phone_pass AS (
    SELECT
        a.tenant_id, a.record_id AS left_id,
        b.record_id AS right_id,
        'VERIFIED_PHONE' AS blocking_reason
    FROM scoped AS a
    JOIN scoped AS b
      ON b.tenant_id = a.tenant_id
     AND b.record_id > a.record_id
     AND b.phone_e164 = a.phone_e164
    WHERE a.phone_e164 IS NOT NULL
      AND BTRIM(a.phone_e164) <> ''
      AND a.phone_state = 'E164_VALID'
      AND b.phone_state = 'E164_VALID'
      AND a.phone_verified = TRUE
      AND b.phone_verified = TRUE
),
email_pass AS (
    SELECT
        a.tenant_id, a.record_id AS left_id,
        b.record_id AS right_id,
        'CONFIRMED_EMAIL' AS blocking_reason
    FROM scoped AS a
    JOIN scoped AS b
      ON b.tenant_id = a.tenant_id
     AND b.record_id > a.record_id
     AND b.email_contact_key = a.email_contact_key
    WHERE a.email_contact_key IS NOT NULL
      AND BTRIM(a.email_contact_key) <> ''
      AND a.email_state = 'PARSED'
      AND b.email_state = 'PARSED'
      AND a.email_confirmed = TRUE
      AND b.email_confirmed = TRUE
),
name_dob_blocks AS (
    SELECT
        tenant_id, name_block_key, birth_date,
        COUNT(*) AS block_size
    FROM scoped
    WHERE name_block_key IS NOT NULL
      AND BTRIM(name_block_key) <> ''
      AND birth_date IS NOT NULL
      AND birth_date_state = 'PARSED'
    GROUP BY tenant_id, name_block_key, birth_date
    HAVING COUNT(*) BETWEEN 2 AND 100
),
name_dob_pass AS (
    SELECT
        a.tenant_id, a.record_id AS left_id,
        b.record_id AS right_id,
        'WEAK_NAME_AND_DOB' AS blocking_reason
    FROM name_dob_blocks AS blk
    JOIN scoped AS a
      ON a.tenant_id = blk.tenant_id
     AND a.name_block_key = blk.name_block_key
     AND a.birth_date = blk.birth_date
     AND a.birth_date_state = 'PARSED'
    JOIN scoped AS b
      ON b.tenant_id = a.tenant_id
     AND b.name_block_key = a.name_block_key
     AND b.birth_date = a.birth_date
     AND b.birth_date_state = 'PARSED'
     AND b.record_id > a.record_id
),
all_passes AS (
    SELECT * FROM phone_pass
    UNION ALL
    SELECT * FROM email_pass
    UNION ALL
    SELECT * FROM name_dob_pass
)
SELECT
    tenant_id, left_id, right_id,
    STRING_AGG(
        DISTINCT blocking_reason, ', '
        ORDER BY blocking_reason
    ) AS blocking_evidence
FROM all_passes
GROUP BY tenant_id, left_id, right_id
ORDER BY tenant_id, left_id, right_id;
~~~

**Why design it this way?**

1. `b.record_id > a.record_id` generates only **one direction** of each pair and avoids self-comparison. `record_id` is assumed to have a deterministic ordering and be unique over the set. If IDs are not global, a canonical pair key including namespace is required.
2. The `tenant_id` predicate blocks **unauthorized cross-tenant matching** in the example.
3. **Never treat NULL = NULL as matching email/phone/birth date.** Each pass uses only validly prepared values.
4. `UNION ALL` preserves **independent reasons** that generated a pair; `GROUP BY` collapses into one unique candidate pair, while `STRING_AGG(DISTINCT ...)` preserves provenance.
5. `name+dob` blocks exceeding 100 records are **excluded from this pass to cap cost**, **never** treated as "impossible to match". Track excluded block/pair counts and provide **other passes** or supplementary review/routing.
6. Confirmed phones/emails only help find candidates. One number/email can be shared by multiple people; **it is not a merge command**.
7. The output is a candidate set **for a specific snapshot and prep version**. Record both values when storing `entity_match_candidates` for reproducibility.

**Operational limits:** very common phones/emails can also form massive blocks; inspect block sizes across all passes, block placeholders, shared accounts, skew, and cost caps. In production, use indexes/partitioning, join on materialized keys, and alert on truncated blocks; do not silently cap blocks and let recall drop without dashboard visibility.

### 10.3. SQL: find capped name/birth-date blocks

~~~sql
SELECT
    tenant_id, name_block_key, birth_date,
    COUNT(*) AS block_size,
    (COUNT(*)::numeric * (COUNT(*) - 1) / 2)
        AS possible_pair_count
FROM prepared_people
WHERE source_snapshot_id = 'ER-SNAP-001'
  AND prep_version = 'ER-PREP-v1'
  AND name_block_key IS NOT NULL
  AND BTRIM(name_block_key) <> ''
  AND birth_date IS NOT NULL
  AND birth_date_state = 'PARSED'
GROUP BY tenant_id, name_block_key, birth_date
HAVING COUNT(*) > 100
ORDER BY possible_pair_count DESC;
~~~

Report `excluded_block_count`, total capped `possible_pair_count`, and **candidate recall on a labeled set**. A crowded block can be a legitimate common name, duplicated source data, unremoved placeholders, or generated test data; different causes require different fixes.

### 10.4. Fuzzy-name blocking: use caution

PostgreSQL has the `pg_trgm` extension supporting character similarity for text (e.g., `similarity` when enabled). Still, joining all records under a fuzzy condition can be prohibitively expensive and yield many false pairs.

When fuzzy name search is needed:

- Combine with a **discriminative secondary block** (geography, birth year, token, verified source code) first.
- Apply fuzzy comparison **after** narrowing the set.
- Do not use an unvalidated global similarity threshold on Vietnamese/source data.
- Test **names with/without diacritics, nicknames, and similar-looking names of different people**, avoiding using fuzzy scores as identifiers.

## 11. Pair Feature Extraction

**Candidate generation** and **deciding whether two records are the same entity** are separate steps. After blocking, extract attributes that are **comparable and sufficiently trustworthy** to form **pair-level evidence**.

| Feature | When computed? | Value to retain | Interpretation |
| --- | --- | --- | --- |
| `name_exact_accent_sensitive` | Both canonical names non-empty. | MATCH / DIFFERENT / UNKNOWN. | MATCH is insufficient to merge. |
| `name_weak_block_equal` | Both weak keys present. | MATCH / DIFFERENT / UNKNOWN. | Weak signal only; diacritic folding loses information. |
| `name_similarity` | Both names eligible for comparison. | 0–1 score + algorithm/version. | Behavior depends on language, length, and algorithm. |
| `birth_date_equal` | Both DOBs **full** and valid. | MATCH / DIFFERENT / UNKNOWN. | Different DOB may be a typo; require trusted source before ruling out. |
| `email_equal` | Both emails parseable under same rules. | MATCH / DIFFERENT / UNKNOWN. | May be shared/aliased; check verification status. |
| `verified_phone_equal` | Both E.164 phones verified within appropriate effective window. | MATCH / DIFFERENT / UNKNOWN. | Same phone is not always same person; ownership timing matters. |
| `address_relation` | Both addresses standardized with timestamps. | MATCH / DIFFERENT / UNKNOWN. | Same address does not mean same person. |
| `source_authority` | Source/attribute has verification evidence. | Trust level + provenance. | Used to tier evidence, not coerced into a binary score. |
| `known_conflict` | Two verified values incompatible under contract. | Flag + conflict type. | May block auto-link or force mandatory review. |

### 11.1. UNKNOWN differs from DIFFERENT

Example:

~~~text
Record A: DOB = NULL
Record B: DOB = NULL       -> UNKNOWN, not MATCH

Record C: DOB = 1994-03-05
Record D: DOB = NULL       -> UNKNOWN, not DIFFERENT

Record E: DOB = 1994-03-05
Record F: DOB = 1994-03-06 -> DIFFERENT, if both DOBs are full and comparable
~~~

Output `DIFFERENT` only when both sides have **valid comparable values**. Whether `DIFFERENT` suffices to rule out a pair is a **separate business rule**. With self-reported birth dates, a differing date may be a typo rather than absolute proof of different people.

### 11.2. PostgreSQL SQL: comparing candidate features

Suppose candidate generation outputs are stored in `entity_match_candidates` with `tenant_id`, `left_id`, `right_id`, `source_snapshot_id`, `prep_version`, and `blocking_evidence`; each pair is unique within scope.

If the organization has **permitted the `pg_trgm` extension**, the `similarity` function can be created and used. Creating extensions may require DB privileges; do not run DDL on production just for experimentation:

~~~sql
-- Execute only when DBA/policy permits:
-- CREATE EXTENSION IF NOT EXISTS pg_trgm;

SELECT
    c.tenant_id, c.left_id, c.right_id,
    c.blocking_evidence,
    CASE
        WHEN a.full_name_norm IS NULL OR b.full_name_norm IS NULL
            THEN NULL
        ELSE (a.full_name_norm = b.full_name_norm)
    END AS exact_name_equal,
    CASE
        WHEN a.full_name_norm IS NULL OR b.full_name_norm IS NULL
            THEN NULL
        ELSE ROUND(
            similarity(a.full_name_norm, b.full_name_norm)::numeric,
            3
        )
    END AS trigram_name_similarity,
    CASE
        WHEN a.birth_date_state = 'PARSED'
         AND b.birth_date_state = 'PARSED'
         AND a.birth_date IS NOT NULL
         AND b.birth_date IS NOT NULL
            THEN (a.birth_date = b.birth_date)
        ELSE NULL
    END AS full_dob_equal,
    CASE
        WHEN a.email_state = 'PARSED'
         AND b.email_state = 'PARSED'
         AND a.email_contact_key IS NOT NULL
         AND b.email_contact_key IS NOT NULL
            THEN (a.email_contact_key = b.email_contact_key)
        ELSE NULL
    END AS email_equal,
    CASE
        WHEN a.phone_state = 'E164_VALID'
         AND b.phone_state = 'E164_VALID'
         AND a.phone_verified AND b.phone_verified
         AND a.phone_e164 IS NOT NULL
         AND b.phone_e164 IS NOT NULL
            THEN (a.phone_e164 = b.phone_e164)
        ELSE NULL
    END AS verified_phone_equal
FROM entity_match_candidates AS c
JOIN prepared_people AS a
  ON a.record_id = c.left_id
 AND a.tenant_id = c.tenant_id
 AND a.source_snapshot_id = c.source_snapshot_id
 AND a.prep_version = c.prep_version
JOIN prepared_people AS b
  ON b.record_id = c.right_id
 AND b.tenant_id = c.tenant_id
 AND b.source_snapshot_id = c.source_snapshot_id
 AND b.prep_version = c.prep_version
WHERE c.source_snapshot_id = 'ER-SNAP-001'
  AND c.prep_version = 'ER-PREP-v1';
~~~

**Proper interpretation:**

- `NULL` in the resulting feature means **not eligible for comparison**, and must not be wrapped in `COALESCE(feature, FALSE)` if the goal is to keep UNKNOWN distinct.
- `similarity` is a **text similarity score**, not the probability that two records belong to the same person. Do not describe `0.9` as "90% sure same person".
- `email_equal` here compares **standardized values**, not owner verification. `verified_phone_equal` requires both format and verification.
- The JOIN preserves snapshot/version and tenant so features from two different preparation runs are never mixed.
- A candidate pair may have high `name_similarity` yet conflict on DOB or verified ID; review/risk rules are needed rather than auto-merging.

### 11.3. Do not double-count correlated evidence

Raw full name, lowercase name, diacritic-folded name, and trigram score are all derived from **the same name data source**. If a model adds all four as four independent pieces of evidence, the score becomes artificially inflated.

Similarly:

- Email and username may both be generated from the same field.
- CRM phone and APP phone may have been synced from the same upstream source earlier.
- Shipping address and billing address may have been copied from one another.

When evaluating a model, record **lineage and attribute correlation**. Do not assume "4 matching fields" means 4 independent pieces of evidence.

## 12. Java 17+: Preparing Name, Birth Date, and Email

This Java example focuses on **feature preparation**, not making person-merge decisions. It uses `Normalizer` to preserve canonical name forms and create a lossy weak key, `LocalDate` for strict ISO birth date parsing, and illustrates email **domain** standardization without stripping dots/`+tag` or lowercasing the local part.

~~~java
import java.net.IDN;
import java.text.Normalizer;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.Locale;

enum ValueState {
    PRESENT,
    MISSING,
    INVALID,
    UNVERIFIED
}

record TextFeature(
        String canonical,
        String weakBlockKey,
        ValueState state) {}

record DateFeature(
        LocalDate value,
        ValueState state) {}

record EmailFeature(
        String comparisonKey,
        ValueState state) {}

record RawPerson(
        String recordId,
        String tenantId,
        String sourceSystem,
        String sourceRecordId,
        String fullNameRaw,
        String birthDateRaw,
        String emailRaw) {}

record PreparedPerson(
        String recordId,
        String tenantId,
        String sourceSystem,
        String sourceRecordId,
        TextFeature name,
        DateFeature birthDate,
        EmailFeature email,
        String prepVersion) {}

final class PersonFeaturePreparation {
    static final String PREP_VERSION = "ER-PREP-v1";

    private static boolean missing(String value) {
        return value == null || value.isBlank();
    }

    static TextFeature prepareName(String raw) {
        if (missing(raw)) {
            return new TextFeature(null, null, ValueState.MISSING);
        }

        // NFC preserves Vietnamese diacritic distinctions in canonical value.
        String display = Normalizer
                .normalize(raw.strip(), Normalizer.Form.NFC)
                .replaceAll("(?U)\\s+", " ");
        if (display.isBlank()) {
            return new TextFeature(null, null, ValueState.MISSING);
        }

        // Locale.ROOT for illustrative comparison key. Case rules
        // for real multilingual data must be tested/versioned.
        String canonical = display.toLowerCase(Locale.ROOT);

        // Blocking ONLY: stripping diacritics loses the ability
        // to distinguish "An" and "Ân", "Đỗ" and "Do".
        String weak = Normalizer.normalize(
                canonical, Normalizer.Form.NFD)
                .replaceAll("\\p{M}+", "")
                .replace('đ', 'd');

        return new TextFeature(
                canonical, weak, ValueState.PRESENT);
    }

    static DateFeature prepareBirthDate(String raw) {
        if (missing(raw)) {
            return new DateFeature(null, ValueState.MISSING);
        }
        try {
            // Contract requires yyyy-MM-dd, full date.
            LocalDate date = LocalDate.parse(
                    raw.strip(), DateTimeFormatter.ISO_LOCAL_DATE);
            return new DateFeature(date, ValueState.PRESENT);
        } catch (DateTimeParseException e) {
            return new DateFeature(null, ValueState.INVALID);
        }
    }

    static EmailFeature prepareEmail(String raw) {
        if (missing(raw)) {
            return new EmailFeature(null, ValueState.MISSING);
        }

        // Illustrative parser for a simple subset; production
        // requires a library/validator matching the email contract.
        String value = raw.strip();
        int at = value.indexOf('@');
        if (at <= 0 || at != value.lastIndexOf('@')
                || at >= value.length() - 1
                || value.matches(".*\\s+.*")) {
            return new EmailFeature(null, ValueState.INVALID);
        }
        String localPart = value.substring(0, at);
        String rawDomain = value.substring(at + 1);
        try {
            String domain = IDN.toASCII(
                    rawDomain, IDN.USE_STD3_ASCII_RULES)
                    .toLowerCase(Locale.ROOT);
            if (domain.isBlank()) {
                return new EmailFeature(null, ValueState.INVALID);
            }
            // Do not alter localPart, do not strip +tag or dots.
            String key = localPart + "@" + domain;
            return new EmailFeature(key, ValueState.UNVERIFIED);
        } catch (IllegalArgumentException e) {
            return new EmailFeature(null, ValueState.INVALID);
        }
    }

    static PreparedPerson prepare(RawPerson raw) {
        if (raw == null || missing(raw.recordId())
                || missing(raw.tenantId())
                || missing(raw.sourceSystem())
                || missing(raw.sourceRecordId())) {
            throw new IllegalArgumentException(
                    "Missing source identity/namespace");
        }

        return new PreparedPerson(
                raw.recordId(), raw.tenantId(),
                raw.sourceSystem(), raw.sourceRecordId(),
                prepareName(raw.fullNameRaw()),
                prepareBirthDate(raw.birthDateRaw()),
                prepareEmail(raw.emailRaw()),
                PREP_VERSION);
    }
}
~~~

**Explanation:**

1. `recordId` and source namespace are checked **before** preparation; keys are never fabricated from name/email.
2. NFC on canonical names preserves diacritics; **diacritic-folded weakBlockKey is for blocking only**, not for concluding the same person.
3. `LocalDate.parse` handles timezone-independent DATE types. It proves the **date is properly formatted**, not that the birth date is factually accurate.
4. `UNVERIFIED` on email means a comparison key was created in the **illustrative format subset**, but **owner verification has not occurred**. Production needs separate valid-parse state and ownership-verification state.
5. This email parser **does not support the full RFC syntax**, such as complex quoted local parts, and does not verify whether the domain accepts mail. Do not use this code to replace a production email validator.
6. The Java snippet **does not implement E.164 phone parsing by stripping characters**, because country metadata/algorithms are needed; a vetted library must prepare phone numbers and verification state.
7. Placeholders and masked values are not handled here to avoid global assumptions; the ingestion layer must apply **source-specific policy** and emit proper states before calling these functions.
8. The example does not log raw PII. When investigation is required, store references to access-controlled storage and the standardization version.

### 12.1. Java: three-state comparison without turning NULL into match

~~~java
enum Evidence {
    MATCH,
    DIFFERENT,
    UNKNOWN
}

record PairEvidence(
        Evidence canonicalName,
        Evidence weakName,
        Evidence birthDate,
        Evidence email,
        boolean sameTenant) {}

final class PairFeatureComparison {
    static Evidence compareText(String a, String b) {
        if (a == null || b == null) {
            return Evidence.UNKNOWN;
        }
        return a.equals(b)
                ? Evidence.MATCH : Evidence.DIFFERENT;
    }

    static Evidence compareBirthDate(
            DateFeature a, DateFeature b) {
        if (a == null || b == null
                || a.state() != ValueState.PRESENT
                || b.state() != ValueState.PRESENT) {
            return Evidence.UNKNOWN;
        }
        return a.value().equals(b.value())
                ? Evidence.MATCH : Evidence.DIFFERENT;
    }

    static Evidence compareEmail(
            EmailFeature a, EmailFeature b) {
        if (a == null || b == null
                || a.comparisonKey() == null
                || b.comparisonKey() == null) {
            return Evidence.UNKNOWN;
        }
        return compareText(a.comparisonKey(), b.comparisonKey());
    }

    static PairEvidence compare(
            PreparedPerson a, PreparedPerson b) {
        if (a == null || b == null) {
            throw new IllegalArgumentException(
                    "Both prepared records are required");
        }
        boolean sameTenant = a.tenantId().equals(b.tenantId());
        if (!sameTenant) {
            // Illustrative policy: do not match across tenants.
            return new PairEvidence(
                    Evidence.UNKNOWN, Evidence.UNKNOWN,
                    Evidence.UNKNOWN, Evidence.UNKNOWN, false);
        }
        return new PairEvidence(
                compareText(
                        a.name().canonical(), b.name().canonical()),
                compareText(
                        a.name().weakBlockKey(),
                        b.name().weakBlockKey()),
                compareBirthDate(a.birthDate(), b.birthDate()),
                compareEmail(a.email(), b.email()),
                true);
    }
}
~~~

This is an **evidence builder**, not a model making `AUTO_MERGE` decisions. A `PairEvidence` with four MATCH values is still insufficient if the features are highly correlated, lack identity verification, or face counter-evidence from a trusted ID.

### 12.2. Test cases for preparation and comparison

| Case | Input | Expected |
| --- | --- | --- |
| J01 | `" NGUYỄN   VĂN  AN "` | Lowercase canonical name, standardized whitespace. |
| J02 | `"Nguyễn Văn An"` and `"Nguyễn Văn Ân"` | Weak key may match; canonical name **differs**. |
| J03 | `"Đỗ"` and `"Do"` | Weak keys match, must not auto-link. |
| J04 | DOB `1994-03-05` | `PRESENT`, `LocalDate(1994-03-05)`. |
| J05 | DOB `2026-02-30` | `INVALID`, do not alter date. |
| J06 | DOB `05/03/1994` under ISO contract | `INVALID`, do not guess locale. |
| J07 | DOB NULL on both sides | Feature `UNKNOWN`, not MATCH. |
| J08 | Email `An+shop@Example.COM` | Domain becomes `example.com`; preserve local `An+shop`. |
| J09 | Unverified email `An+shop@...` | `UNVERIFIED`, does not prove same owner. |
| J10 | Email with two `@` characters in simple parser | `INVALID`; do not conclude all RFC syntax behaves this way. |
| J11 | Two records in different tenants | `sameTenant=false`, do not compare for merging. |
| J12 | Same name and DOB, different phone | Candidate/review; do not treat as absolute match or non-match. |
| J13 | Same source, two versions of one profile | Determine grain/as-of first; do not match two versions as two new people. |
| J14 | Name input `N/A` per placeholder registry | Must be handled before illustrative Java as MISSING/PLACEHOLDER. |
| J15 | Input standardized with version v1 then run v2 | Store both results/lineage to compare impact, do not silently overwrite. |

## 13. Measuring Candidate Quality and Decision Quality

"Clean" standardization and producing very few candidate pairs **do not prove** a good matching system. Evaluate **false positives, false negatives**, and pairs dropped **before** scoring.

### 13.1. Four basic outcomes

For pairs verified against trusted ground truth:

| | Truly same entity | Truly different entities |
| --- | ---: | ---: |
| **System predicts match** | **TP** — true entity pair. | **FP** — wrongly merged if auto-linked. |
| **System predicts non-match** | **FN** — missed link. | **TN** — properly excluded different pair. |

\[
\operatorname{Precision}=\frac{TP}{TP+FP},
\qquad
\operatorname{Recall}=\frac{TP}{TP+FN}.
\]

\[
F1=\frac{2\cdot Precision\cdot Recall}
{Precision+Recall}
=\frac{2TP}{2TP+FP+FN}.
\]

**Precision** answers: among pairs selected as matches, how many are correct? **Recall** answers: among true pairs in the **evaluated ground truth set**, how many did the system find?

Do not casually use "accuracy" when billions of possible pairs are overwhelmingly non-matches; predicting non-match everywhere achieves very high accuracy while **finding zero true links**.

### 13.2. Separate candidate recall from classification ability

Suppose there are **200 verified same-entity pairs** on a sufficiently representative evaluation set:

1. Blocking produces candidates containing **180** of the 200 true pairs → **candidate recall = 180/200 = 90%**.
2. The decision step marks **180 pairs as match**, consisting of **162 TP** and **18 FP**. It misses **18 true pairs that entered the candidate set**.
3. Because blocking missed **20** true pairs, total end-to-end FN is **20 + 18 = 38**.

| Metric | Calculation | Result |
| --- | --- | --- |
| **Candidate recall** | \(180/200\) | **90.00%** |
| **Recall within positive candidates** | \(162/180\) | **90.00%** |
| **End-to-end precision** | \(162/(162+18)\) | **90.00%** |
| **End-to-end recall** | \(162/200\) | **81.00%** |
| **End-to-end F1** | \(2\cdot162/(2\cdot162+18+38)\) | **85.26%** |

**Two 90% recall figures do not automatically yield 90% end-to-end recall**. Assuming mathematically independent pipeline stages on retained subsets, the combined result is \(0.90\times0.90=0.81\).

Missing pairs dropped by blocking cannot be fixed solely by raising classifier accuracy on the remaining candidate pool. Inspect **true match pairs that never generated a candidate**.

### 13.3. SQL to measure candidate recall on positive-labeled pairs

Suppose `adjudicated_true_links` contains verified **truly same-entity pairs** for the exact tenant, snapshot, and identity definition. `entity_match_candidates` has at most one row per pair.

~~~sql
SELECT
    g.tenant_id,
    COUNT(*) AS confirmed_true_links,
    COUNT(*) FILTER (
        WHERE c.left_id IS NOT NULL
    ) AS true_links_in_candidates,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE c.left_id IS NOT NULL
        ) / NULLIF(COUNT(*), 0), 2
    ) AS candidate_recall_pct
FROM adjudicated_true_links AS g
LEFT JOIN entity_match_candidates AS c
  ON c.tenant_id = g.tenant_id
 AND c.left_id = g.left_id
 AND c.right_id = g.right_id
 AND c.source_snapshot_id = g.source_snapshot_id
 AND c.prep_version = g.prep_version
WHERE g.source_snapshot_id = 'ER-SNAP-001'
  AND g.prep_version = 'ER-PREP-v1'
GROUP BY g.tenant_id;
~~~

**Mandatory condition:** every pair is canonically ordered `left_id < right_id` and ground truth includes **true pairs that did not enter blocking**. If labels are drawn only from already-generated candidates, the query will report a **false 100% candidate recall** because missed pairs are invisible.

### 13.4. SQL to measure precision/recall on an evaluation set

Suppose `pair_ground_truth` holds adjudicated pair labels and `pair_predictions` holds end-to-end outcomes at the same snapshot/version. For pairs **without a prediction**, the illustrative evaluation rule treats them as **predicted non-match**.

~~~sql
WITH assessed AS (
    SELECT
        g.tenant_id,
        g.same_entity AS actual_match,
        COALESCE(p.predicted_match, FALSE) AS predicted_match
    FROM pair_ground_truth AS g
    LEFT JOIN pair_predictions AS p
      ON p.tenant_id = g.tenant_id
     AND p.left_id = g.left_id
     AND p.right_id = g.right_id
     AND p.source_snapshot_id = g.source_snapshot_id
     AND p.prep_version = g.prep_version
    WHERE g.source_snapshot_id = 'ER-SNAP-001'
      AND g.prep_version = 'ER-PREP-v1'
),
confusion AS (
    SELECT
        tenant_id,
        COUNT(*) FILTER (
            WHERE actual_match AND predicted_match
        ) AS tp,
        COUNT(*) FILTER (
            WHERE NOT actual_match AND predicted_match
        ) AS fp,
        COUNT(*) FILTER (
            WHERE actual_match AND NOT predicted_match
        ) AS fn,
        COUNT(*) FILTER (
            WHERE NOT actual_match AND NOT predicted_match
        ) AS tn
    FROM assessed
    GROUP BY tenant_id
)
SELECT
    tenant_id, tp, fp, fn, tn,
    ROUND(100.0 * tp / NULLIF(tp + fp, 0), 2)
        AS precision_pct,
    ROUND(100.0 * tp / NULLIF(tp + fn, 0), 2)
        AS recall_pct,
    ROUND(100.0 * (2 * tp)
          / NULLIF(2 * tp + fp + fn, 0), 2)
        AS f1_pct
FROM confusion
ORDER BY tenant_id;
~~~

**Do not use this query to infer system-wide performance if labels were biasedly sampled** (e.g., labeling only high-score pairs). To estimate accurately, design **representative / weighted stratified sampling**, include pairs outside the candidate set, and evaluate by source cohort, tenant, and time.

For pairs **awaiting human review**, do not silently treat a NULL prediction as non-match in operational reports. The query reflects a **binary evaluation convention on a finalized label set**; real workflows must preserve a distinct **REVIEW_PENDING** state.

### 13.5. Train/test splits must prevent entity leakage

If pairs belonging to the same person appear in both train and test sets, the model may memorize names/IDs and produce results **better than its true generalization ability**. When splitting evaluation sets:

- Split by **entity group / labeled connected component**, not randomly by individual pairs.
- For time-varying problems, add **time-based holdouts** to measure changes in address/phone/name.
- Report results by source and difficult cohorts such as common names, missing DOB, or address changes.
- Use two labelers or an authoritative source for sensitive cases; store decisions and evidence.
- Do not let unauthorized personal data appear in label stores or logs.

## 14. Three-State Processing Workflow: Match, Non-Match, Review

A sound pipeline does not need to merge every high-scoring pair immediately:

~~~mermaid
flowchart TD
    A[Receive records, verify identity scope and provenance] --> B[Profile completeness, validity, source key]
    B --> C[Versioned standardization, preserve raw]
    C --> D[Check name/email/phone/DOB and missingness states]
    D --> E[Multi-path blocking, retain pair generation reasons]
    E --> F[Check candidate recall and oversized blocks]
    F --> G[Compare features: MATCH / DIFFERENT / UNKNOWN]
    G --> H{Evidence and policy sufficiently trusted?}
    H -->|Confirmed strong constraints| I[Controlled linking per policy]
    H -->|Conflict or insufficient| J[HUMAN_REVIEW / HOLD]
    H -->|Sufficient different-entity evidence| K[NON_MATCH within scope]
    J --> L[Record label, investigate source, do not merge raw]
    L --> M[Tune rules, regression test, and re-evaluate]
    I --> N[Preserve lineage and undo/split capability]
    K --> N
    M --> N
    N --> O[Monitor false merges, false splits, drift, and backlog]
~~~

### 14.1. States to maintain in the pipeline

| State | When | What must not be done? |
| --- | --- | --- |
| `OUT_OF_SCOPE` | Different tenant/entity type or outside allowed scope. | Do not compare/merge across permission boundaries. |
| `INVALID_SOURCE_ID` | Missing source record key or namespace. | Do not fabricate an ID from name and treat as verified record. |
| `PREPARED` | Standardized, at least one signal available. | Do not call it "matched". |
| `INSUFFICIENT_FEATURES` | Too many missing/unverified fields. | Do not conclude different people solely from lack of evidence. |
| `CANDIDATE` | Generated by one or more passes. | Do not treat a candidate as a confirmed link. |
| `MATCH_REVIEW` | Same-person signals exist, insufficient evidence for auto-link. | Do not auto-merge sensitive information. |
| `CONFLICT_REVIEW` | Conflicting evidence from trusted sources. | Do not let high score override conflict. |
| `CONFIRMED_LINK` | Checked/approved per policy and evidence. | Do not delete original records or lose lineage. |
| `CONFIRMED_NON_MATCH` | Sufficient grounds confirming different entities. | Do not apply conclusion outside verified scope/version. |
| `CHECK_ERROR` | Registry, snapshot, parser, or review service failed. | Do not assign PASS or auto-merge. |

### 14.2. Linking pairs does not guarantee correct entity clusters

Suppose:

~~~text
A ~ B  (possibly same person)
B ~ C  (possibly same person)
A !~ C (verified evidence of different people)
~~~

Simply taking **connected components** of the matched-pair graph will merge **A, B, C** into one entity despite the A/C conflict. Manage **cluster/entity resolution**, enforce constraints, handle conflicts, and maintain **unmerge** capability. Do not blindly infer transitive relationships from probabilistic predictions or weak signals.

### 14.3. Monitor errors with differing consequences

| Error | Example | Consequence |
| --- | --- | --- |
| **False merge** | Two different customers merged. | Data leak, wrong order/history, wrong loyalty points. |
| **False split** | One customer has two unlinked records. | Inflated customer counts, duplicate outreach, fragmented journey view. |
| **Candidate miss** | Blocking drops same-person pair due to name change. | Classifier never gets a chance to see the pair. |
| **Wrong source mapping** | Source phone numbers assigned to wrong tenant. | Widespread erroneous candidate pairs. |
| **Stale attribute** | Comparing a 2022 phone with current phone. | Difference due to time, not necessarily different people. |
| **Over-normalization** | "Ân" and "An" treated as the same name. | Raises false positives when weak keys are treated as conclusions. |

## 15. Monitoring, Security, and Long-Term Operations

### 15.1. Key metrics

| Metric | Unit and denominator | Purpose |
| --- | --- | --- |
| `attribute_coverage_pct` | Records with valid attribute / records in scope. | Know which features remain usable. |
| `placeholder_rate` | Placeholder values / records or present values. | Detect data that looks present yet is useless. |
| `normalization_error_count` | Standardization failures by source/rule version. | Detect schema or parser changes. |
| `contact_verified_coverage` | Records with verified contact / records in scope. | Avoid equating format validity with verification. |
| `candidate_pairs_count` | Distinct pairs by scope, snapshot, and prep version. | Track cost and abnormal block expansion. |
| `candidate_recall` | True links entering candidates / all representative labeled true links. | Detect blocking dropping real people. |
| `pairs_per_record_p95` | Percentile of candidates per record. | Detect records generating excessive pairs. |
| `oversized_block_count` | Blocks exceeding limit, with at-risk record/pair counts. | Prevent cost caps from hiding low recall. |
| `precision / recall / F1` | On valid labeled set, with sampling design. | Measure decision quality. |
| `false_merge_count` | Confirmed incorrect links. | Control personal/business data risk. |
| `review_pending_count / age` | Pending pairs and backlog age. | Track operational cost and overdue reviews. |
| `link_reversal_count` | Times links had to be unmerged/corrected. | Detect rules causing recurring errors. |
| `NO_DATA / CHECK_ERROR` | Missing source or unable to verify. | Do not report inflated precision from unmeasured data. |

Track metrics by **tenant, source pair, record type, DOB presence/absence, source version, region, time window, and blocking pass type**. A single system-wide rate can mask a new connector producing floods of bad pairs.

### 15.2. Alignment with the six DATA_QUALITY dimensions

| Dimension | Related checks before/after matching |
| --- | --- |
| **Completeness** | Are expected records present? Are name/DOB/contact/namespace present? Are placeholder fields handled? |
| **Validity** | Does DOB parse cleanly, email/phone conform structurally, country/zone match domains? |
| **Accuracy** | Do values reflect the real person/address, and from which verification source? |
| **Consistency** | Do records confirmed as the same person have conflicting attributes, and at what as-of? |
| **Uniqueness** | Is a logical entity split into multiple canonical records or wrongly merged? |
| **Timeliness** | Are contact/address current when needed? Did sources arrive and reviews finish on time? |

**A `CONFIRMED_LINK` outcome does not automatically make all attributes across two sources accurate.** After linking, selecting "golden values" (*survivorship/mastering*) requires per-field rules, authoritative sources, effective time, security, and undo capability.

### 15.3. Preserving evidence and privacy

Each pair should carry metadata:

~~~text
matching_run_id
tenant_id / entity_type / source_snapshot_id
left_record_ref / right_record_ref
prep_version / feature_version / blocking_passes
per_feature_state / verification_evidence_ref
model_or_rule_version / threshold_policy_version
decision_state / reviewer / reviewed_at
evidence_storage_ref / remediation_status
~~~

Do not expose raw names, phone numbers, emails, ID documents, or addresses in ordinary logs or unrestricted dashboards. Tokenize/mask values appropriately, restrict access, and enforce retention. Pairs used for training/evaluation must also be governed as personal data.

### 15.4. When the pipeline changes preparation rules

For example, an upgrade changes `weak_name_block_key` from simple diacritic stripping to a different transliteration. Effects may include:

- More true candidate pairs previously missed.
- Larger popular blocks and \(O(n^2)\) pair costs.
- More false merges if downstream mistakes weak keys for matches.
- Shifted score distributions rendering old thresholds unsuitable.

The change process must include **snapshot comparisons, labeled test runs, cohort-level candidate recall/precision checks, cost measurement, data-permission checks, and a rollback plan**. Never silently rerun and overwrite all active entity links serving users.

## 16. Common Pitfalls

| Pitfall | Why is it dangerous? | Proper handling |
| --- | --- | --- |
| Using email or phone as global person ID. | Contacts can be shared or reassigned. | Use as a signal with provenance, verification, and timestamp. |
| Stripping diacritics and treating names as identical. | "An" and "Ân" or "Đỗ" and "Do" collapse to one key. | Keep canonical with diacritics; weak key for candidates only. |
| Replacing `NULL DOB` with `1900-01-01`. | Creates masses of fake "matching" DOBs. | Keep MISSING separate; do not fabricate dates. |
| Parsing `03/04` birth dates via server locale. | Swapped day/month causes wrong comparisons. | Source format contract, strict parsing. |
| Lowercasing the entire email local part. | May wrongly merge non-equivalent addresses on some systems. | Use provider/source-specific policy; conservative default. |
| Stripping dots/`+tag` on all emails. | Not a universal rule. | Apply only with contract and testing. |
| Stripping characters and inferring phone country code from server. | Wrong country and number. | Parse with region metadata, E.164 standard. |
| Treating same address as same person. | Households/apartments have multiple residents. | Address is a relationship/secondary signal. |
| Merging two records missing the same field. | NULL/placeholder is not match evidence. | Feature UNKNOWN when missing. |
| Comparing full records while ignoring source version/as-of. | Mixes 2022 data with 2026 and calls them different people. | Point-in-time prep and store source/effective time. |
| Blocking by DOB alone. | Missing/wrong DOB keeps true matches out of candidates. | Multi-pass blocking, measure candidate recall. |
| Capping large blocks silently. | Silent drop in recall / false splits. | Report rejected blocks and test on ground truth. |
| Using `INNER JOIN` that drops missing-key records. | Artificially inflated metrics from shrinking denominator. | Count invalid context/completeness separately. |
| Using fuzzy score as calibrated probability. | Similarity score is not same-person probability. | Model calibration and representative label set. |
| Summing multiple fields derived from the same name as independent evidence. | Inflates confidence. | Control correlation and lineage. |
| Sampling labels only from candidate pairs. | Cannot measure true matches dropped by blocking. | Label pairs outside the candidate set as well. |
| Splitting train/test randomly by pair. | Records of the same person leak across splits. | Split by entity/group and time. |
| Clustering via connected components over unverified pairs. | Transitive chaining through one false positive. | Constraint-aware clustering, review, and unmerge. |
| Deleting raw after merge. | Cannot investigate false merges or recover. | Preserve source records and lineage. |
| Logging full PII to dashboards. | Security/privacy exposure risk. | Access control, evidence refs, and retention. |

## 17. Practice Exercises

### Scenario A: attribute selection and candidate generation

A system has the six records from Section 7. The objective is matching **PERSON within the same tenant**. Names have accent-preserving canonical forms and weak keys; DOB is full date or MISSING; phones are parsed to E.164 with a verification flag.

**Tasks:**

1. State the source record key to preserve so `source_record_id` is never conflated across CRM/APP/POS.
2. Why should R01/R02 enter candidates, yet not be auto-confirmed as the same person based solely on phone?
3. Can R01/R04 share the same `weak_name_block_key`? What risk arises if it is used as an `AUTO_MERGE` condition?
4. If R03 shares name and birth date with R01, but has an unverified and different phone, how should DOB/name features be recorded? Is there enough evidence to conclude different people?
5. If R05 lacks a DOB but shares a household email, can R05's missing DOB be treated as a different DOB or matching DOB?
6. If R06 belongs to tenant B, can it be paired with R01 when policy allows only tenant A matching?
7. For a record with `email_raw = "An+shop@Example.COM"`, which part may be safely standardized and which must not be altered?
8. Why should both `normalization_version` and `source_snapshot_id` be kept?

### Scenario B: blocking metrics and match decisions

A sufficiently representative labeled evaluation set has **200 truly same-entity pairs**. Blocking passes retrieve **180** of them. After feature comparison and decisioning, the system predicts **180 match pairs**, consisting of **162 correct** and **18 incorrect**.

**Tasks:**

1. Compute candidate recall.
2. Compute precision, recall **on true pairs that entered candidates**, and **end-to-end** recall.
3. Total end-to-end false negatives? Break down errors between blocking and decisioning.
4. Compute end-to-end F1.
5. If changing the score threshold raises precision on candidates while candidate recall stays unchanged, is end-to-end recall guaranteed to increase?
6. If labels are drawn only from the 180 predicted-match pairs, can system recall and false negatives be estimated? Why?
7. Suppose the 18 FPs mainly come from a very common name; name two **preparation/blocking/evaluation** adjustments before blindly raising the global threshold.
8. How do false merges and false splits affect customers and operations? Which actions require mandatory review?

### Scenario C: data profiling and missingness

A source has **1,000 records**:

| Group | Record count |
| --- | ---: |
| Usable full name | 870 |
| NULL/empty full name | 80 |
| Placeholder name `UNKNOWN` per source contract | 50 |
| Full-date DOB parsed successfully | 650 |
| Missing or year-only DOB | 350 |
| E.164 phone parsed successfully | 700 |
| Among parsed phones, ownership verified | 400 |

**Tasks:**

1. Compute **usable** name coverage and full-date DOB coverage.
2. Compute verified phone coverage over **all records**, and verified rate **among parsed phones**. How do the two denominators differ?
3. If a `name+DOB` rule requires both, can we immediately conclude at least 650 records will be evaluated? Why is the **joint intersection distribution** of both attributes needed?
4. May records with **year-only** birth dates have `01-01` appended to match full-date DOB?
5. Name the three states a DOB comparison feature must distinguish.
6. Propose three metrics to monitor when the source upgrades its phone parser.

### Suggested Answers

**Scenario A:**

1. Keep `(tenant_id, source_system, source_record_id)` and snapshot/version per grain, plus a stable `record_id`; do not rely on name/email as technical keys.
2. Verified phone is a strong signal for generating candidates, yet can be shared, reassigned, or misattributed by the source; confirming a link requires a process with evidence and proper thresholds.
3. **Yes**, they can match because diacritic folding turns "Ân" into "An"; auto-merging on the weak key risks merging **two different people**.
4. Name and DOB are compared by type and valid state; matching name and DOB are two **attribute-level MATCH** pieces of evidence, not confirmation of the same person. An unverified/different phone does not automatically prove different people; retain evidence and review.
5. **No.** Missing DOB produces feature **UNKNOWN**; a shared email is a contact relationship, not proof of the same person.
6. **No**, when scope prohibits cross-tenant matching.
7. Lowercase the **domain** to `example.com`; keep local part `An+shop` under conservative policy without stripping `+shop` or dots.
8. To reproduce results, know which data/algorithm generated candidate pairs, and compare before/after changes.

**Scenario B:**

1. \(180/200=\mathbf{90\%}\).
2. Precision = \(162/180=\mathbf{90\%}\). Recall on **positive candidates** = \(162/180=\mathbf{90\%}\). End-to-end recall = \(162/200=\mathbf{81\%}\).
3. Total **38 FN**, consisting of **20** true pairs **not entering candidates** and **18** true pairs that entered yet were dropped by the classifier.
4. \(F1=2\cdot162/(2\cdot162+18+38)=324/380\approx\mathbf{85.26\%}\).
5. **No.** A higher threshold can raise precision while **reducing recall** within candidates, lowering end-to-end recall. Measure both simultaneously on the labeled set.
6. **No.** Labeling only predicted-match pairs misses all pairs not generated as candidates or not predicted as matches; FN and recall cannot be properly measured.
7. Examples: measure frequency/size of common-name blocks and add blocking passes requiring independent evidence; preserve diacritics when creating features and evaluate by source cohort, plus label pairs outside candidates. Do not use weak name keys as a merge criterion.
8. False merges can leak data or misassign transactions; false splits create duplicate profiles and skew customer counts. Pairs with conflicting evidence, missing data, or financial/privacy impact should enter **review** per policy.

**Scenario C:**

1. Usable name coverage = \(870/1000=\mathbf{87\%}\); full-date DOB = \(650/1000=\mathbf{65\%}\).
2. Verified phone over total records = \(400/1000=\mathbf{40\%}\); over parsed phones = \(400/700\approx\mathbf{57.14\%}\). Always state the denominator when comparing sources.
3. **No.** Name and DOB may not overlap uniformly; the number of records having both ranges from \(\max(0,870+650-1000)=520\) to \(\min(870,650)=650\), before even considering equal-value blocks or pair counts.
4. **No.** That fabricates a full DOB; keep `YEAR_ONLY` with a separate rule.
5. **MATCH**, **DIFFERENT**, **UNKNOWN**; beforehand also record parse states INVALID/MISSING/UNVERIFIED per source.
6. Examples: `phone_verified_coverage`, `phone_parse_invalid_count`, `candidate_recall` by source and prep version; plus block-size p95, feature missingness, and false merges.

## Key Takeaways

- **Entity matching begins with defining what "same entity" means** and the key/namespace of source records; two identical-looking records are not automatically the same person.
- Select attributes based on **discriminative power, coverage, reliability, temporal stability, standardizability, and privacy risk**.
- Keep **raw, canonical, and weak blocking keys** separate. Vietnamese diacritic folding aids candidate retrieval but can collapse "An" with "Ân" and "Đỗ" with "Do"; **never use weak keys as identity**.
- **NULL/placeholder/unverified** is neither MATCH nor DIFFERENT evidence. Email, phone, birth date, and address all have limits, especially when attributes are shared or change.
- **Multi-pass blocking** cuts \(O(n^2)\) comparison cost, but **candidate recall** and excluded blocks must be measured. A pair never entering candidates cannot be rescued by the classifier.
- Use PostgreSQL for profiling, generating candidate pairs, and extracting features; use Java for versioned standardization and multi-state feature comparison. **Similarity score is not a calibrated same-person probability**.
- Track **precision, recall, false merges, false splits, review backlog, coverage, and standardization errors** on a labeled set that includes pairs outside candidates; never report inflated metrics by measuring only easy pairs.
- In `DATA_QUALITY`, matching must honor **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, preserve lineage/PII, route to review when needed, and support **unmerge/reprocess** after errors are found.
